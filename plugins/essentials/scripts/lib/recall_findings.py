"""Validate, organize and present masked observations without accessing the run folder."""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Callable

Shown = dict[tuple[str, str], list[tuple[str, str]]]
Finding = dict
Card = dict
READER_BYTES = 16_000
KINDS = {"decision", "correction", "failure", "delay", "gap", "fix"}
SPEAKERS = {"user", "agent", "peer", ""}
FIELDS = {"kind", "what", "who", "s", "ref", "quote", "speaker"}
PASTE = re.compile(r"<pasted_content\b[^>]*>.*?(?:</pasted_content\b[^>]*>|\Z)", re.S)


@dataclass
class Checked:
    confirmed: list[Finding] = field(default_factory=list)
    unconfirmed: list[Finding] = field(default_factory=list)
    again: dict[str, str] = field(default_factory=dict)


def _compact(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _size(text: str) -> int:
    return len(text.encode("utf-8"))


def _answers(result: dict, pieces: dict[str, Shown]) -> dict[str, list[dict]]:
    if not isinstance(result, dict) or result.keys() != {"pieces"} or not isinstance(result["pieces"], list):
        raise ValueError("Invalid reader result")
    answers = defaultdict(list)
    for row in result["pieces"]:
        key = row.get("piece") if isinstance(row, dict) else None
        if not isinstance(key, str) or key not in pieces:
            raise ValueError("Unexpected piece in reader result")
        answers[key].append(row)
    return answers


def _valid_shape(item: Finding) -> bool:
    return (
        isinstance(item, dict)
        and item.keys() == FIELDS
        and all(isinstance(value, str) for value in item.values())
        and item["kind"] in KINDS
        and item["speaker"] in SPEAKERS
        and bool(item["what"].strip())
        and bool(item["who"].strip())
    )


def _piece_fault(rows: list[dict]) -> str:
    if len(rows) != 1:
        return "Duplicate answer" if rows else "Missing answer"
    row = rows[0]
    reason, items = row.get("reason"), row.get("findings")
    if (
        row.keys() != {"piece", "reason", "state", "findings"}
        or not isinstance(reason, str)
        or not isinstance(items, list)
    ):
        return "Invalid piece result"
    if row.get("state") == "nothing":
        return "" if reason.strip() and not items else "Expected a reason and no findings"
    if row.get("state") == "more":
        return "More findings than fit"
    if row.get("state") != "findings" or not items or not all(map(_valid_shape, items)):
        return "Expected a nonempty list of valid findings"
    return ""


def _quoted(text: str, quote: str) -> bool:
    """Only wrapping may differ. A fragment of a longer word is not an exact quote."""
    needle = " ".join(quote.split())
    if not needle:
        return False
    left = r"(?<!\w)" if re.match(r"\w", needle) else ""
    right = r"(?!\w)" if re.search(r"\w$", needle) else ""
    return bool(re.search(left + re.escape(needle) + right, " ".join(text.split())))


def _source_fault(item: Finding, shown: Shown, typed: Callable[[str, str], str]) -> str:
    place = item["s"], item["ref"]
    spans = shown.get(place)
    if not spans:
        return "Reference outside this piece"
    speaker, quote = item["speaker"], item["quote"]
    if not speaker:
        return "Missing quote speaker" if quote else ""
    texts = [text for role, text in spans if role == speaker]
    if not texts:
        return "Speaker absent at this reference"
    if speaker == "user":
        texts = [fragment for text in texts for fragment in PASTE.split(text)]
        original = typed(*place) or ""
        if not original.strip() or not any(text.strip() for text in texts):
            return "No typed words from the user at this place"
    if not quote:
        return ""
    if not any(_quoted(text, quote) for text in texts):
        return "Quote absent from the speaker's text in this piece"
    if speaker == "user" and not _quoted(original, quote):
        return "Quote absent from the user's own words"
    return ""


def _fit(answers, checked):
    """Charge the complete JSON envelope and separators, admitting only whole pieces."""
    used = _size(_compact({"pieces": []}))
    comma = 0
    for key, rows in answers.items():
        problem = _piece_fault(rows)
        if problem:
            checked.again[key] = problem
            continue
        try:
            cost = _size(_compact(rows[0])) + comma
        except (TypeError, ValueError, RecursionError):
            checked.again[key] = "Invalid piece encoding"
            continue
        if used + cost > READER_BYTES:
            checked.again[key] = "did not fit"
            continue
        used += cost
        comma = 1
        yield key, rows[0]["findings"]


def check_reader(result: dict, pieces: dict[str, Shown], typed: Callable[[str, str], str]) -> Checked:
    """Retry incomplete pieces. Keep unsupported claims separate from structural failures."""
    try:
        answers = _answers(result, pieces)
    except ValueError:
        return Checked(again=dict.fromkeys(pieces, "Invalid reader result"))
    checked = Checked(again={key: "Missing answer" for key in pieces if key not in answers})
    for key, items in _fit(answers, checked):
        for item in items:
            reason = _source_fault(item, pieces[key], typed)
            bucket = checked.unconfirmed if reason else checked.confirmed
            bucket.append(dict(item, piece=key, id="", reason=reason))
    return checked


def number(known: list[Finding], new: list[Finding]) -> list[Finding]:
    """Append to the run's existing numbering even if its display order changed."""
    ids = [item["id"] for item in known]
    if len(set(ids)) != len(ids) or any(not re.fullmatch(r"F[1-9][0-9]*", key) for key in ids):
        raise ValueError("Invalid existing finding numbers")
    start = max((int(key[1:]) for key in ids), default=0) + 1
    return [*known, *(dict(item, id=f"F{i}") for i, item in enumerate(new, start))]


def partition_fault(groups: list[dict], ids: list[str]) -> str:
    """Check the membership returned by a grouping task, before assigning group numbers."""
    if not isinstance(ids, list) or not all(isinstance(key, str) and key for key in ids):
        return "Invalid expected IDs"
    if not isinstance(groups, list) or len(set(ids)) != len(ids):
        return "Expected a list of groups and distinct IDs"
    counts = Counter()
    for group in groups:
        members = group.get("ids") if isinstance(group, dict) else None
        if not isinstance(members, list) or not members or not all(isinstance(k, str) for k in members):
            return "Invalid or empty group"
        for name in ("typical", "contradiction"):
            if group.get(name, "") != "" and group[name] not in members:
                return f"{name} must belong to its group"
        if group.get("typical") and group["typical"] == group.get("contradiction"):
            return "Example and contradiction must differ"
        counts.update(members)
    expected = set(ids)
    if counts.keys() - expected:
        return "Unknown finding ID"
    if expected - counts.keys():
        return "Missing finding ID"
    return "Repeated finding ID" if any(n != 1 for n in counts.values()) else ""


def _session(item):
    return (item.get("source"), item.get("session") or item["s"])


def _confirmed(findings):
    return {item["id"]: item for item in findings if not item.get("reason")}


def cards(groups, findings, sessions) -> list[Card]:
    """Keep membership in groups, never in the selector's cards."""
    index = _confirmed(findings)
    problem = partition_fault(groups, list(index))
    if problem:
        raise ValueError(problem)
    result = []
    for group in groups:
        members = group["ids"]
        distinct = {_session(index[k]) for k in members}
        example = group.get("typical") or next((k for k in members if k != group.get("contradiction")), "")
        result.append(
            dict(
                id=group["id"],
                title=group["title"],
                cost=group["cost"],
                reversed=group["reversed"],
                sessions=len(distinct),
                typical=example,
                contradiction=group.get("contradiction", ""),
            )
        )
    return result


def _budget(limit):
    if type(limit) is not int or limit <= 0:
        raise ValueError("Expected a positive byte limit")


def pages(cards, limit=120_000) -> list[list[Card]]:
    _budget(limit)
    if not isinstance(cards, list):
        raise ValueError("Expected a list of cards")
    result, current, used = [], [], 2
    for card in cards:
        if not isinstance(card, dict) or not card.get("id"):
            raise ValueError("Invalid card")
        try:
            size = _size(_compact(card))
        except (TypeError, RecursionError) as error:
            raise ValueError("Invalid card") from error
        if size + 2 > limit:
            raise ValueError("One card exceeds the page limit")
        if current and used + 1 + size > limit:
            result.append(current)
            current, used = [], 2
        used += size + bool(current)
        current.append(card)
    if current:
        result.append(current)
    return result


def fetch(ids, findings, limit=100_000) -> tuple[str, list[str]]:
    """A large record never blocks a later pick that fits."""
    _budget(limit)
    index = _confirmed(findings)
    lines, omitted = [], []
    for key in dict.fromkeys(ids):
        row = _compact(index[key]) + "\n" if key in index else ""
        size = _size(row)
        if not row or size > limit:
            omitted.append(key)
            continue
        lines.append(row)
        limit -= size
    return "".join(lines), omitted


def _inline(value: str) -> str:
    plain = " ".join(value.splitlines()).strip()
    plain = re.sub(r"^#(?=#|\s|$)", "&#35;", plain)
    plain = re.sub(r"<(?=[A-Za-z!/?])", "&lt;", plain)
    return plain.replace("![", "&#33;[")


def _record(item: Finding) -> str:
    who = _inline(item["who"])
    place = " ".join(
        _inline(x)
        for x in (item.get("source"), item.get("session") or item["s"], item.get("date"), item["ref"])
        if x
    )
    fields = [f"{item['id']} ({item['kind']})", f"{who} · {_inline(item['what'])}", place]
    if item.get("reason"):
        fields.insert(1, f"Unconfirmed · {_inline(item['reason'])}")
    if item.get("quote"):
        fields.append(f"{item['speaker']} “{_inline(item['quote'])}”")
    return " · ".join(fields)


def _heading(group: dict, members: list[Finding]) -> str:
    count = len({_session(f) for f in members})
    fields = [group["id"], _inline(group["title"]), f"{count} session" + ("s" if count != 1 else "")]
    if group.get("cost"):
        fields.append(_inline(group["cost"]))
    if group.get("reversed"):
        fields.append("reversed")
    if group.get("typical"):
        fields.append(f"example {group['typical']}")
    if group.get("contradiction"):
        fields.append(f"counterexample {group['contradiction']}")
    return " · ".join(fields)


def _sections(findings, groups):
    remaining = _confirmed(findings)
    for group in groups:
        members = [remaining.pop(key) for key in group["ids"] if key in remaining]
        if members:
            yield _heading(group, members), members
    if remaining:
        yield "Ungrouped", list(remaining.values())
    quarantined = [f for f in findings if f.get("reason")]
    if quarantined:
        yield "Unconfirmed", quarantined


def render_file(findings, groups, conclusions, notes) -> str:
    lines = [
        "This file records what the readers found. It may be incomplete.",
        "",
        "## Conclusions",
        "",
        *(_inline(line) for line in conclusions or ["No conclusions are available."]),
    ]
    if notes:
        lines.extend(["", "## Coverage", "", *map(_inline, notes)])
    for heading, members in _sections(findings, groups):
        lines.extend(["", f"## {heading}", ""])
        lines.extend("- " + _record(item) for item in members)
    return "\n".join(lines) + "\n"


def _matches(findings, groups, ids, topic):
    if ids:
        index = {f["id"]: f for f in findings}
        for key in dict.fromkeys(ids):
            if key not in index:
                raise ValueError("Unknown finding ID")
            yield index[key]
        return
    words = topic.casefold().split()
    for heading, members in _sections(findings, groups):
        for item in members:
            searchable = (heading + " " + _record(item)).casefold()
            if all(word in searchable for word in words):
                yield item


def _chunks(item: Finding, room: int):
    data = _record(item).encode("utf-8")
    label = "unconfirmed, continued" if item.get("reason") else "continued"
    continuation = f"{item['id']} ({label}) "
    start = 0
    while start < len(data):
        prefix = continuation if start else ""
        available = room - _size(prefix)
        if available < 1:
            raise ValueError("Page too small for a continuation")
        chunk = data[start : start + available].decode("utf-8", "ignore")
        if not chunk:
            raise ValueError("Page too small for a character")
        yield prefix + chunk
        start += _size(chunk)


def _page_text(records, room):
    current, used = [], 0
    for row in records:
        for part in _chunks(row, room):
            size = _size(part)
            if current and used + 1 + size > room:
                yield "\n".join(current)
                current, used = [], 0
            used += size + bool(current)
            current.append(part)
    if current:
        yield "\n".join(current)


def show(findings, groups, ids=(), topic="", page=1, limit=10_000) -> str:
    """Return one numbered lookup page. Split oversize entries only on UTF-8 boundaries."""
    _budget(limit)
    if type(page) is not int or page < 1:
        raise ValueError("Expected a positive page number")
    if not isinstance(ids, (list, tuple)) or not all(isinstance(key, str) for key in ids):
        raise ValueError("Expected finding IDs")
    if not isinstance(topic, str) or bool(ids) == bool(topic.strip()):
        raise ValueError("Choose either finding IDs or a topic")
    room = limit - 32
    if room < 4:
        raise ValueError("Page too small for the header")
    selected, count = "", 0
    records = _matches(findings, groups, ids, topic)
    for count, body in enumerate(_page_text(records, room), 1):
        if count == page:
            selected = body
    if not count and page == 1:
        return "No matching findings."
    if page > count:
        raise ValueError(f"Only {count} pages available")
    return f"Page {page} of {count}\n{selected}"
