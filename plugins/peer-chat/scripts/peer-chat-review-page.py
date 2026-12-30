#!/usr/bin/env python3
"""Collect a proposal review in agterm or resume it from its private run record."""

import argparse
import hashlib
import json
import os
import re
import sys
import uuid
from dataclasses import asdict, dataclass, replace
from pathlib import Path

sys.dont_write_bytecode = True
SCRIPTS = Path(__file__).resolve().parent
sys.path[:0] = [str(SCRIPTS / "webrev/scripts"), str(SCRIPTS / "graphics"), str(SCRIPTS)]
import hub_review
import webrev

IMPLEMENT = "Implement it as written"
REVISE = "Revise it with my comments"


class OpenRefused(RuntimeError):
    pass


class UsageError(ValueError):
    pass


@dataclass(frozen=True)
class Review:
    proposal: str
    sha256: str
    cards: list
    page_id: str | None
    raw: str
    lines: int
    session: str
    socket: str
    refused: bool = False

    @property
    def page(self):
        return Path(self.raw).with_suffix(".html")

    @property
    def record(self):
        return self.page.with_suffix(".json")

    def record_bytes(self):
        data = asdict(self)
        return encode(dict(data, checksum=hashlib.sha256(encode(data)).hexdigest()))

    def finish_open(self, **changes):
        updated = replace(self, **changes)
        staged = self.record.with_suffix(".opening")
        create(staged, updated.record_bytes())
        staged.replace(self.record)
        return updated

    @property
    def comments(self):
        number, _, _, version = self.page.stem.split("-")
        return self.page.parent / f"{int(number)+1:02d}-user-comments-{version}.json"


def encode(data):
    return (json.dumps(data, sort_keys=True, indent=2) + "\n").encode()


def create(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proposal", type=Path)
    parser.add_argument("--topic-dir", type=Path)
    parser.add_argument("--pane", choices=("left", "right"))
    parser.add_argument("--sha256")
    parser.add_argument("--cards", type=Path)
    parser.add_argument("--no-open", action="store_true")
    parser.add_argument("--wait", type=Path)
    args = parser.parse_args()
    if args.wait:
        if any(value is not None and value is not False for key, value in vars(args).items() if key != "wait"):
            parser.error("--wait takes only a run record")
    elif not all((args.proposal, args.topic_dir, args.pane, args.sha256)):
        parser.error("provide --proposal, --topic-dir, --pane and --sha256")
    return args


def checked_source(proposal, digest):
    if proposal.is_symlink() or not proposal.is_file():
        raise UsageError(f"expected a regular proposal file: {proposal}")
    data = proposal.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise UsageError(f"SHA-256 mismatch for {proposal}")
    return data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")


def questions(path, source, version):
    decision = dict(kind="question", lines=None, text=f"Your decision on proposal {version}",
                    options=[{"label": IMPLEMENT}, {"label": REVISE}])
    choices = json.loads(path.read_text(encoding="utf-8")) if path else []
    if not isinstance(choices, list):
        raise UsageError("--cards requires a JSON array")
    count = len(webrev.fit_lines(source)) if source else 0
    cards = [webrev.parse_note(f"A{i}", item, count) for i, item in enumerate([decision, *choices], 1)]
    for card in cards[1:]:
        validate_choice(card, source)
    return cards


def validate_choice(card, source):
    if card.kind != "question":
        raise UsageError(f"{card.id}: only questions are allowed")
    texts = [card.text]
    for option in card.options:
        if option.get("checked") or option["label"] not in source:
            raise UsageError(f"{card.id}: options must be unselected and present in the proposal")
        texts.extend([option["label"], option["description"]])
    for text in texts:
        for match in webrev.LINK_REF.finditer(text):
            ref = webrev.MD_ESCAPE.sub(r"\1", match[1] or match[2])
            if Path(webrev.unquote(ref).split("?")[0].split("#")[0]).suffix.lower() in webrev.IMAGE_TYPES:
                raise UsageError(f"{card.id}: picture links are not allowed")


def proposal_page(data):
    try:
        if not (SCRIPTS / "graphics/webrev_graphics.py").is_file():
            raise ImportError("missing graphics/webrev_graphics.py")
        import webrev_graphics
    except Exception as error:
        reason = " ".join(str(error).splitlines())
        print(f"webrev: graphics off: {reason}", file=sys.stderr)
        return webrev.build_page(data)
    return webrev_graphics.build_page(webrev, data)


def write_page(topic, pane, version, data):
    numbers = [int(m[1]) for p in topic.iterdir() if (m := re.match(r"^(\d{2,})-", p.name))]
    number = max(numbers, default=0) + 1
    html = proposal_page(data).encode()
    while True:
        page = topic / f"{number:02d}-{pane}-review-{version}.html"
        try:
            create(page, html)
            return page
        except FileExistsError:
            number += 1


def open_page(page):
    result = webrev.agtermctl("session", "overlay", "open", "--html", str(page), "--chromeless",
                              "--js", "--size-percent", "95", "--follow", "--target",
                              os.environ["AGTERM_SESSION_ID"], "--json")
    if result.returncode:
        raise OpenRefused(webrev.failure_text(result))
    page_id = json.loads(result.stdout)["result"]["pageID"]
    if not isinstance(page_id, str) or not page_id.strip():
        raise RuntimeError("missing page ID, check the session before reopening")
    print(f"page ID {page_id}", file=sys.stderr, flush=True)
    return page_id


def prepare(args):
    topic = args.topic_dir.resolve(strict=True)
    match = re.fullmatch(r"proposal-(v[0-9]+)\.md", args.proposal.name)
    if not match or args.topic_dir.is_symlink() or args.proposal.parent.resolve() != topic:
        raise UsageError("expected proposal-vN.md in the topic directory")
    proposal = topic / args.proposal.name
    source = checked_source(proposal, args.sha256)
    cards = questions(args.cards, source, match[1])
    data = webrev.PageData(str(proposal), "markdown", source, uuid.uuid4().hex,
                           title=f"proposal-{match[1]} review", agent_notes=cards)
    page = write_page(topic, args.pane, match[1], data)
    return data, page


def start(args):
    try:
        data, page = prepare(args)
    except (OSError, ValueError, TypeError) as error:
        raise UsageError(str(error)) from error
    checked_source(Path(data.path), args.sha256)
    run = Review(data.path, args.sha256, [asdict(card) for card in data.agent_notes], None,
                 str(page.with_suffix(".raw")), len(webrev.fit_lines(data.source)),
                 os.getenv("AGTERM_SESSION_ID", ""), webrev.control_socket())
    create(run.record, run.record_bytes())
    print(f"review record {run.record}", file=sys.stderr, flush=True)
    if args.no_open:
        return run
    try:
        opened = run.finish_open(page_id=open_page(page))
        hub_review.register(page, opened.page_id)
        return opened
    except OpenRefused:
        run.finish_open(refused=True)
        raise


def resume(path):
    if path.is_symlink() or not path.is_file():
        raise UsageError("expected a regular review record")
    content = path.read_bytes()
    fields = json.loads(content)
    if not isinstance(fields, dict) or "checksum" not in fields:
        raise UsageError("invalid run record")
    fields.pop("checksum")
    run = Review(**fields)
    if run.record_bytes() != content or run.record != path.resolve():
        raise UsageError("mismatched run record")
    if run.refused:
        raise UsageError("agterm refused this review, no page to resume")
    if not isinstance(run.page_id, str) or not run.page_id:
        raise UsageError("missing page ID, check the session and do not open a second page")
    if not run.cards or Path(run.proposal).parent != run.record.parent:
        raise UsageError("missing page ID or mismatched run record")
    if run.socket != webrev.control_socket() or run.session != os.environ["AGTERM_SESSION_ID"]:
        raise UsageError("review belongs to another agterm socket or session")
    return run


def raw_answer(run, resuming):
    path = Path(run.raw)
    if path.is_symlink():
        raise UsageError("raw answer must not be a symlink")
    if not resuming or not path.exists():
        state, text = webrev.wait_outcome(run.page_id, run.session, os.getenv("AGTERM_PANE", ""))
        if state == "dismissed":
            return None
        if state != "submitted":
            raise RuntimeError(text or state)
        create(path, encode({"page_id": run.page_id, "value": text}))
    raw = json.loads(path.read_bytes())
    if raw["page_id"] != run.page_id or not isinstance(raw["value"], str):
        raise ValueError("raw answer belongs to another page")
    value = json.loads(raw["value"], object_pairs_hook=unique_fields)
    if not isinstance(value, dict):
        raise ValueError("expected a submitted JSON object")
    return value


def unique_fields(items):
    fields = dict(items)
    if len(fields) != len(items):
        raise ValueError("duplicate field in submitted answer")
    return fields


def check_note(note, count):
    if not isinstance(note, dict) or set(note) != {"lines", "text"}:
        raise ValueError("invalid note")
    if not isinstance(note["text"], str) or not note["text"].strip():
        raise ValueError("invalid note text")
    if note["lines"] is not None:
        span = webrev.NOTE_LINES.fullmatch(note["lines"])
        if not span or not 1 <= int(span[1]) <= int(span[2] or span[1]) <= count:
            raise ValueError("invalid note lines")


def check_reply(card, reply, file_note):
    if not isinstance(reply, dict) or set(reply) - {"id", "lines", "picks", "text", "none", "deferred"}:
        raise ValueError("invalid reply")
    lines = card["lines"]
    expected = "-".join(map(str, dict.fromkeys(lines))) if lines else None
    if reply["id"] != card["id"] or reply["lines"] != expected:
        raise ValueError("reply does not match the question")
    picks, text = reply["picks"], reply["text"]
    labels = {opt["label"] for opt in card["options"]}
    if not isinstance(text, str) or not isinstance(picks, list) or len(set(picks)) != len(picks) or set(picks) - labels:
        raise ValueError("invalid answer or unknown option")
    check_selection(card, reply, file_note)
    return dict(id=card["id"], question=card["text"], lines=expected, picks=picks, text=text,
                deferred=reply.get("deferred", False), **({"none": True} if reply.get("none") else {}))


def check_selection(card, reply, file_note):
    none, deferred = reply.get("none", False), reply.get("deferred", False)
    picks, text = reply["picks"], reply["text"]
    if not isinstance(none, bool) or not isinstance(deferred, bool):
        raise ValueError("invalid answer flags")
    if deferred:
        if not file_note or picks or none or text != "no choice yet, see the file note":
            raise ValueError("invalid deferred answer")
        return
    if not (none or picks or text.strip()) or (none and picks):
        raise ValueError("missing or conflicting answers")
    if not card["multi"] and (none or len(picks) > 1 or (picks and text)):
        raise ValueError("expected a single answer")


def validate(run, answer):
    if set(answer) != {"path", "notes", "replies"} or answer["path"] != run.proposal:
        raise ValueError("invalid answer or proposal path")
    notes, replies = answer["notes"], answer["replies"]
    if not isinstance(notes, list) or not isinstance(replies, list) or len(replies) != len(run.cards):
        raise ValueError("expected notes and one reply per question")
    for note in notes:
        check_note(note, run.lines)
    file_note = any(note["lines"] is None for note in notes)
    checked = [check_reply(card, reply, file_note) for card, reply in zip(run.cards, replies)]
    return dict(page_id=run.page_id, sha256=run.sha256, notes=notes, replies=checked)


def recommended(card, reply):
    labels = [option["label"] for option in card["options"] if option.get("recommended")]
    return bool(labels) and labels == reply["picks"] and not reply["text"] and not reply["deferred"]


def report(run, comments=None):
    decision, clean, count = "deferred", False, 0
    if comments:
        first, *choices = comments["replies"]
        if not first["deferred"]:
            decision = "implement" if first["picks"] == [IMPLEMENT] else "revise"
        clean = decision == "implement" and not comments["notes"] and all(
            recommended(card, reply) for card, reply in zip(run.cards[1:], choices))
        count = len(comments["notes"]) + len(choices) + bool(first["text"] and not first["deferred"])
    print(json.dumps(dict(record=str(run.record), page=str(run.page), page_id=run.page_id,
                          comments=str(run.comments) if comments else None, sha256=run.sha256,
                          decision=decision, count=count, clean=clean)))
    return 0


def collect(run, resuming):
    answer = raw_answer(run, resuming)
    if answer is None:
        return fail("dismissed without sending", 3)
    comments = validate(run, answer)
    try:
        create(run.comments, encode(comments))
    except FileExistsError:
        if run.comments.is_symlink() or run.comments.read_bytes() != encode(comments):
            raise ValueError(f"conflicting comments at {run.comments}")
    checked_source(Path(run.proposal), run.sha256)
    return report(run, comments)


def main():
    args = parse_args()
    try:
        if not args.no_open:
            if not os.getenv("AGTERM_SESSION_ID"):
                raise UsageError("not inside agterm")
            if webrev.refuse_shared_codex():
                return 1
            os.environ.pop("CODEX_THREAD_ID", None)
        run = resume(args.wait) if args.wait else start(args)
        return report(run) if args.no_open else collect(run, args.wait is not None)
    except UsageError as error:
        return fail(str(error), 2)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
        return fail(str(error), 1)


def fail(message, code):
    print(f"peer-chat-review-page: {message}", file=sys.stderr)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
