"""Render an AskUserQuestion call and translate its webrev submission."""

import json
import re
import sys
import tempfile
import uuid
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "webrev/scripts"))
import webrev

SKIPPED = "[skipped: the user gave no answer to this question]"
MIN_CONTEXT = 80
MAX_ABOUT = 500
CSP = ('<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
       'script-src \'unsafe-inline\'; style-src \'unsafe-inline\'; img-src data:; font-src data:">')
IMAGE_TEXT = """    r.image = (tk, i, opts, env, self) =>
      esc(self.renderInlineAsText(tk[i].children, opts, env)) + ' (' + esc(tk[i].attrGet('src')) + ')';"""
SWAPS = (
    ("const blocking = () => (notes.has('file') ? [] : unanswered());", "const blocking = () => [];"),
    ("text: 'no choice yet, see the file note', deferred: true", "text: 'skipped', deferred: true"),
)


class AskError(ValueError):
    """A problem Claude can correct before asking again."""


@dataclass(frozen=True)
class AskPage:
    html: str
    path: str
    original: dict
    cards: tuple[webrev.AgentNote, ...]
    lines: tuple[str, ...]


@dataclass(frozen=True)
class AskAnswer:
    updated_input: dict
    context: str


def questions_for(tool_input):
    if not isinstance(tool_input, dict):
        raise AskError("Expected an AskUserQuestion input object.")
    questions = tool_input.get("questions")
    if not isinstance(questions, list) or not questions:
        raise AskError("Send a nonempty list of questions.")
    seen = set()
    for item in questions:
        text = item.get("question") if isinstance(item, dict) else None
        if not isinstance(text, str) or not text.strip():
            raise AskError("Each question needs nonempty question text.")
        if text in seen:
            raise AskError("Give each question distinct text so answers cannot overwrite one another.")
        seen.add(text)
    return questions


def context_for(tool_input, question):
    annotations = tool_input.get("annotations", {})
    if not isinstance(annotations, dict):
        raise AskError("Send annotations keyed by question text.")
    entry = annotations.get(question, {})
    if not isinstance(entry, dict) or not isinstance(entry.get("notes", ""), str):
        raise AskError("Use a string for each question's annotations notes.")
    notes = entry.get("notes", "").strip()
    return notes if len(notes) >= MIN_CONTEXT else ""


def missing_context(tool_input: dict) -> list[str]:
    return [q["question"] for q in questions_for(tool_input) if not context_for(tool_input, q["question"])]


def heading(text):
    if not isinstance(text, str):
        raise AskError("Use text for the question header and option labels.")
    return re.sub(r"([^\w\s])", r"\\\1", " ".join(text.split()))


def section_lines(item, notes):
    yield "## " + (heading(item.get("header", "")) or "Question")
    yield ""
    # A block quote contains even an unterminated fenced block. The rule outside it anchors the card.
    for line in (notes or "Claude gave no context").splitlines():
        yield "> " + line
    for option in item["options"]:
        preview = option.get("preview")
        if preview is None:
            continue
        if not isinstance(preview, str):
            raise AskError("Use text for option previews.")
        yield from ("", "### " + heading(option.get("label")), "")
        yield from ("    " + line for line in preview.splitlines())
    yield from ("", "---")


def append_section(lines, item, notes, index):
    options = item.get("options")
    if not isinstance(options, list) or not options or not all(isinstance(o, dict) for o in options):
        raise AskError("Supply a list of options for each question.")
    lines.extend(section_lines(item, notes))
    card = dict(kind="question", text=item["question"], lines=str(len(lines)),
                options=[dict(label=o.get("label"), description=o.get("description", "")) for o in options],
                multi=item.get("multiSelect", False))
    try:
        return webrev.parse_note(f"A{index}", card, len(lines))
    except ValueError as error:
        raise AskError(str(error)) from error


def replace_once(source, marker, replacement):
    if source.count(marker) != 1:
        raise RuntimeError(f"webrev changed. Expected exactly one {marker!r}.")
    return source.replace(marker, replacement)


def render(data):
    script = webrev.SHARED.read_text(encoding="utf-8")
    for original, replacement in SWAPS:
        script = replace_once(script, original, replacement)
    # Use a private template so simultaneous renders never change the vendor module's asset paths.
    template = webrev.TEMPLATE.read_text(encoding="utf-8")
    charset = '<meta charset="utf-8">'
    rules = "    const r = md.renderer.rules;"
    template = replace_once(template, charset, charset + "\n" + CSP)
    template = replace_once(template, rules, rules + "\n" + IMAGE_TEXT)
    template = replace_once(template, "/*__WEBREV_SHARED__*/", script)
    with tempfile.TemporaryDirectory() as directory:
        private = Path(directory) / "page.html"
        private.write_text(template, encoding="utf-8")
        return webrev.fill_template(private, "Ask Claude", "", data)


def build(tool_input: dict, project: str) -> AskPage:
    questions = questions_for(tool_input)
    original = {"questions": deepcopy(questions)}
    if "metadata" in tool_input:
        original["metadata"] = deepcopy(tool_input["metadata"])
    lines, cards = [], []
    for index, item in enumerate(questions, 1):
        notes = context_for(tool_input, item["question"])
        cards.append(append_section(lines, item, notes, index))
        lines.append("")
    nonce = uuid.uuid4().hex
    data = webrev.PageData(f"ask-{nonce}.md", "markdown", "\n".join(lines), nonce,
                           title=f"Questions for {project}", agent_notes=cards)
    return AskPage(render(data), data.path, original, tuple(cards), tuple(lines))


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate field in page result.")
    return fields


def read_result(page, raw):
    if not isinstance(raw, str):
        raise ValueError("Expected a JSON submission.")
    result = json.loads(raw, object_pairs_hook=unique_fields)
    if not isinstance(result, dict) or result.keys() != {"path", "notes", "replies"} or result["path"] != page.path:
        raise ValueError("Submission does not match this page.")
    if not isinstance(result["notes"], list) or not isinstance(result["replies"], list):
        raise ValueError("Expected lists of notes and replies.")
    if len(result["replies"]) != len(page.cards):
        raise ValueError("Expected one reply per card.")
    return result


def comment_target(page, lines):
    if lines is None:
        return page.cards[0].text, None
    span = webrev.NOTE_LINES.fullmatch(lines) if isinstance(lines, str) else None
    if span:
        start, end = int(span[1]), int(span[2] or span[1])
        first = 1
        for card in page.cards:
            if first <= start <= end <= card.lines[0]:
                passage = page.lines[start - 1:end]
                about = "\n".join(line.removeprefix("> ") if line.startswith("> ") else line.removeprefix("    ")
                                  for line in passage)
                if len(about) > MAX_ABOUT:
                    about = about[:MAX_ABOUT - 1] + "…"
                return card.text, about
            first = card.lines[0] + 2
    raise ValueError("Comment is outside a question section.")


def comments_for(page, notes):
    comments = []
    for note in notes:
        if not isinstance(note, dict) or note.keys() != {"lines", "text"}:
            raise ValueError("Expected comment text and location.")
        if not isinstance(note["text"], str) or not note["text"].strip():
            raise ValueError("Empty comment.")
        question, about = comment_target(page, note["lines"])
        comments.append(dict(note, question=question, about=about))
    return comments


def check_selection(card, picks, text, none, skipped):
    if not isinstance(none, bool) or not isinstance(skipped, bool):
        raise ValueError("Expected boolean flags.")
    if not isinstance(text, str) or not isinstance(picks, list) or not all(isinstance(p, str) for p in picks):
        raise ValueError("Expected picks and answer text.")
    labels = {option["label"] for option in card.options}
    if len(set(picks)) != len(picks) or set(picks) - labels:
        raise ValueError("Repeated or unknown option.")
    if skipped:
        if picks or none or text != "skipped":
            raise ValueError("A skipped question cannot have an answer.")
        return
    if not (picks or none or text.strip()) or (none and picks):
        raise ValueError("Missing or conflicting answer.")
    if not card.multi and (none or len(picks) > 1 or (picks and text)):
        raise ValueError("Expected one answer.")


def summary_for(card, reply):
    required = {"id", "lines", "picks", "text"}
    if not isinstance(reply, dict) or not required <= reply.keys() <= required | {"none", "deferred"}:
        raise ValueError("Malformed reply.")
    if reply["id"] != card.id or reply["lines"] != str(card.lines[0]):
        raise ValueError("Reply does not match the question.")
    skipped, none = reply.get("deferred", False), reply.get("none", False)
    check_selection(card, reply["picks"], reply["text"], none, skipped)
    return dict(card=card.id, question=card.text, picks=reply["picks"],
                text="" if skipped else reply["text"], none=none, skipped=skipped)


def answer_text(summary):
    if summary["skipped"]:
        return SKIPPED
    choices = "none of these" if summary["none"] else ", ".join(summary["picks"])
    return "\n".join(filter(None, (choices, summary["text"])))


def annotations_for(comments):
    annotations = {}
    for note in comments:
        about = note["about"]
        scope = "the whole page" if about is None else json.dumps(" ".join(about.split())[:120], ensure_ascii=False)
        annotations.setdefault(note["question"], []).append(f"[about {scope}] {note['text']}")
    return {key: {"notes": "\n".join(entries)} for key, entries in annotations.items()}


def answer(page: AskPage, raw: str) -> AskAnswer:
    result = read_result(page, raw)
    questions = [summary_for(card, reply) for card, reply in zip(page.cards, result["replies"])]
    comments = comments_for(page, result["notes"])
    answers = {q["question"]: answer_text(q) for q in questions}
    updated = dict(page.original, answers=answers, annotations=annotations_for(comments))
    instructions = ("Answer the comments first. A comment is never a choice. 'about' quotes the page, not the user. "
                    "Use the exact picks below. Do not act on a skipped question or do any work that depends "
                    "on it until the user answers. Ask again only what remains open, with updated context.")
    if not comments and all(q["skipped"] for q in questions):
        instructions = "The user submitted no answers or comments. Stop and wait for the user."
    return AskAnswer(updated, instructions + "\n" + json.dumps(dict(questions=questions, comments=comments)))
