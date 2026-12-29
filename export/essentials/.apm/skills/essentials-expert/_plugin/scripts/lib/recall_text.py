"""Turns past sessions into masked, bounded text files that a reader can cite."""

from __future__ import annotations

import dataclasses
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

BATCH_BYTES = 145_000  # a reader gets 150 KB with its task text
PART_BYTES = 40_000  # one Read call returns at most 25,000 tokens
CHUNK_BYTES = 8_000
LINE_CHARS = 1_000
PREVIEW_CHARS = 300
PIECES = 8  # a reader answers for each one
PIECE_LEAST = 3_000

REDACT = Path(__file__).resolve().parents[1] / "sl-redact.sh"
MASK_WORKERS = 6
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f\x85\u2028\u2029]")
PASTE_OPEN, PASTE_CLOSE = "<pasted_content>", "</pasted_content>"
SPEAKERS = {"user": "USER", "agent": "AGENT", "peer": "OTHER AGENT"}


class MaskingFailed(Exception):
    pass


@dataclasses.dataclass(frozen=True)
class Block:
    """A message, or one piece of a long one. `ends` marks the piece after which nothing of that place is left."""

    ref: str
    text: str
    ends: bool = True
    role: str = ""


@dataclasses.dataclass(frozen=True)
class Rendered:
    """One session as a header and the blocks a reader sees, each block tied to its place in the history."""

    key: str
    header: str
    blocks: tuple[Block, ...]

    @property
    def size(self) -> int:
        return byte_size(self.header) + sum(byte_size(b.text) for b in self.blocks)


@dataclasses.dataclass
class Batch:
    text: str = ""
    size: int = 0
    slices: list[dict] = dataclasses.field(default_factory=list)

    def add(self, item: Rendered, blocks: list[Block], continues: bool, continued: bool) -> None:
        marks = ["(continues from the previous reader's text)\n"] if continues else []
        tail = ["(this session goes on in the next reader's text)\n"] if continued else []
        added = "".join([item.header, *marks, *(b.text for b in blocks), *tail])
        head = len(self.text)
        start = head + len(item.header) + sum(map(len, marks))
        self.text += added
        self.size += byte_size(added)
        given = {"head": head, "start": start, "blocks": [[b.ref, len(b.text), b.role] for b in blocks], "ended": [b.ref for b in blocks if b.ends]}
        self.slices.append({"key": item.key, **given, "from": blocks[0].ref, "to": blocks[-1].ref, "continues": continues, "continued": continued})


@dataclasses.dataclass(frozen=True)
class Place:
    """One block of a batch: its slice, its number there, and where its text stands."""

    part: dict
    number: int
    start: int
    end: int

    @property
    def ref(self) -> str:
        return self.part["blocks"][self.number][0]

    @property
    def role(self) -> str:
        return self.part["blocks"][self.number][2]


def places(slices: list[dict]) -> list[Place]:
    found = []
    for part in slices:
        at = part["start"]
        for number, (_, length, _) in enumerate(part["blocks"]):
            found.append(Place(part, number, at, at + length))
            at += length
    return found


def _said(batch: str, place: Place) -> str:
    """The text of a block without the line that names speaker and time."""
    return batch[place.start : place.end].split("\n", 2)[2]


def given_text(batch: str, part: dict) -> dict[str, str]:
    """What one slice of a batch really showed, by place."""
    shown: dict[str, str] = {}
    for place in places([part]):
        shown[place.ref] = shown.get(place.ref, "") + _said(batch, place)
    return shown


def piece_places(slices: list[dict]) -> dict[str, list[Place]]:
    """The batch in about eight parts of one size, cut between messages or between the parts of a long one."""
    found = places(slices)
    size = max(sum(p.end - p.start for p in found) / PIECES, PIECE_LEAST)
    grouped: dict[int, list[Place]] = {}
    done = 0
    for place in found:
        length = place.end - place.start
        grouped.setdefault(int((done + length / 2) / size), []).append(place)
        done += length
    return {f"p{number}": group for number, group in enumerate(grouped.values(), 1)}


def pieces(batch: str, slices: list[dict]) -> dict[str, dict[tuple[str, str], list[tuple[str, str]]]]:
    """For each piece: what was said at each place, and by whom."""
    result = {}
    for name, group in piece_places(slices).items():
        shown: dict[tuple[str, str], list[tuple[str, str]]] = {}
        for place in group:
            shown.setdefault((place.part["key"], place.ref), []).append((place.role, _said(batch, place)))
        result[name] = shown
    return result


def with_piece_marks(batch: str, slices: list[dict]) -> str:
    marked, done = [], 0
    for name, group in piece_places(slices).items():
        first = group[0]
        cut = first.part["head"] if first.number == 0 else first.start
        marked += [batch[done:cut], f"\n##### piece {name} #####\n"]
        done = cut
    return "".join([*marked, batch[done:]])


def only_pieces(batch: str, slices: list[dict], names: list[str], metas: dict[str, dict]) -> list[Rendered]:
    """The named pieces again, as text for another reader."""
    result = []
    for name, group in piece_places(slices).items():
        for key in dict.fromkeys(p.part["key"] for p in group if name in names):
            own = [p for p in group if p.part["key"] == key]
            blocks = tuple(Block(p.ref, batch[p.start : p.end], _ends(p), p.role) for p in own)
            result.append(Rendered(key, session_header(metas[key]), blocks))
    return result


def _ends(place: Place) -> bool:
    later = [ref for ref, _, _ in place.part["blocks"][place.number + 1 :]]
    return place.ref in place.part["ended"] and place.ref not in later


def byte_size(text: str) -> int:
    return len(text.encode("utf-8"))


def mask(texts: list[str]) -> list[str]:
    """Scrubs known secret patterns; any doubt about the result stops the run."""
    groups = [texts[start::MASK_WORKERS] for start in range(MASK_WORKERS)]
    with ThreadPoolExecutor(MASK_WORKERS) as pool:
        masked = list(pool.map(_mask_group, groups))
    result = [""] * len(texts)
    for start, group in enumerate(masked):
        result[start::MASK_WORKERS] = group
    return result


def _mask_group(texts: list[str]) -> list[str]:
    if not texts:
        return []
    lines = "".join(json.dumps(clean(text)) + "\n" for text in texts)
    try:
        run = subprocess.run(["bash", str(REDACT), "--jsonl"], input=lines, capture_output=True, encoding="utf-8")
        masked = [json.loads(line) for line in run.stdout.split("\n") if line]
    except (OSError, ValueError) as error:
        raise MaskingFailed(str(error)) from error
    if run.returncode != 0 or len(masked) != len(texts) or not all(isinstance(text, str) for text in masked):
        raise MaskingFailed(f"sl-redact.sh exit {run.returncode}, {len(masked)} of {len(texts)} texts returned")
    return masked


def clean(text: str) -> str:
    """Keeps every line as one line for the Read tool and for the delivery check."""
    valid = text.encode("utf-8", "replace").decode("utf-8")
    plain = CONTROL.sub(" ", valid.replace("\r\n", "\n").replace("\r", "\n"))
    return plain.replace("<system-reminder", "<system_reminder").replace("</system-reminder", "</system_reminder")


def local_time(at: str | None) -> str:
    if not at:
        return "no date"
    return datetime.fromisoformat(at.replace("Z", "+00:00")).astimezone().strftime("%Y-%m-%d %H:%M")


def session_header(meta: dict) -> str:
    title = " ".join(meta["title"].split())[:160] or "(no title)"
    project = meta["projects"][0] if meta["projects"] else "unknown project"
    label = "" if meta["completeness"] == "whole" else f" | {meta['completeness']} record"
    return f"\n===== {meta['key']} | {meta['source']} | {meta['first']} to {meta['last']} | {title} | {project}{label} =====\n"


def conversation(meta: dict, turns: list[dict]) -> Rendered:
    last = {turn["ref"]: number for number, turn in enumerate(turns)}
    blocks = [block for number, turn in enumerate(turns) for block in _turn_blocks(meta["key"], turn, last[turn["ref"]] == number)]
    return Rendered(meta["key"], session_header(meta), tuple(blocks))


def preview(meta: dict, turns: list[dict]) -> Rendered:
    """What the finder sees: every message the user typed, cropped after masking."""
    typed = [t for t in turns if t["role"] == "user"] or turns[:3]
    blocks = [Block(t["ref"], f"- [{meta['key']} {t['ref']}] {' '.join(t['text'].split())[:PREVIEW_CHARS]}\n") for t in typed]
    return Rendered(meta["key"], session_header(meta), tuple(blocks))


def tool_output(meta: dict, asked: dict) -> Rendered:
    """Output that a reader asked for, as text for another reader."""
    head = f"\n[{meta['key']} {asked['ref']}] tool output, asked for because: {' '.join(asked['why'].split())[:200]}"
    blocks = tuple(Block(asked["ref"], f"{head}\n{chunk}", role="tool") for chunk in _chunks(asked["output"]))
    return Rendered(meta["key"], session_header(meta), blocks)


def _turn_blocks(key: str, turn: dict, last_here: bool) -> list[Block]:
    speaker = SPEAKERS[turn["role"]] + (f" /{turn['command']}" if turn.get("command") else "")
    head = f"\n[{key} {turn['ref']}] {local_time(turn['at'])} {speaker}"
    chunks = _chunks(turn["text"])
    whole = last_here and not turn.get("cropped")
    return [
        Block(turn["ref"], f"{head}{' (continued)' if n else ''}\n{chunk}", whole and n == len(chunks) - 1, turn["role"])
        for n, chunk in enumerate(_reopened(chunks))
    ]


def _reopened(chunks: list[str]) -> list[str]:
    """A chunk that starts inside a paste says so again."""
    result, inside = [], False
    for chunk in chunks:
        result.append(f"{PASTE_OPEN}\n{chunk}" if inside else chunk)
        opened, closed = result[-1].rfind(PASTE_OPEN), result[-1].rfind(PASTE_CLOSE)
        inside = opened > closed
    return result


def _chunks(text: str) -> list[str]:
    chunks, current, size = [], [], 0
    for line in (piece for raw in text.split("\n") for piece in _wrap(raw)):
        if current and size + byte_size(line) + 1 > CHUNK_BYTES:
            chunks.append("\n".join(current) + "\n")
            current, size = [], 0
        current.append(line)
        size += byte_size(line) + 1
    return [*chunks, "\n".join(current) + "\n"]


def _wrap(line: str) -> list[str]:
    pieces, rest = [], line.rstrip()
    while len(rest) > LINE_CHARS:
        cut = rest.rfind(" ", 1, LINE_CHARS)
        cut = cut if cut > 0 else LINE_CHARS
        pieces.append(rest[:cut].rstrip())
        rest = rest[cut:].lstrip()
    return [*pieces, rest]


def pack(items: list[Rendered], capacity: int = BATCH_BYTES) -> list[Batch]:
    """Short sessions share a reader, long ones are split in order. The order of `items` is the priority."""
    batches: list[Batch] = []
    for item in items:
        home = next((b for b in batches if b.size + item.size <= capacity), None)
        if home:
            home.add(item, list(item.blocks), False, False)
            continue
        slices = _split(item, capacity)
        for number, blocks in enumerate(slices):
            batches.append(Batch())
            batches[-1].add(item, blocks, number > 0, number < len(slices) - 1)
    return batches


def _split(item: Rendered, capacity: int) -> list[list[Block]]:
    room = capacity - byte_size(item.header) - 120  # the two continuation marks
    slices, size = [[]], 0
    for block in item.blocks:
        if slices[-1] and size + byte_size(block.text) > room:
            slices.append([])
            size = 0
        slices[-1].append(block)
        size += byte_size(block.text)
    return slices


def parts(text: str) -> list[str]:
    """Splits a batch at line ends into files that one Read call can return."""
    result, current, size = [], [], 0
    for line in text.strip("\n").split("\n"):
        if current and size + byte_size(line) + 1 > PART_BYTES:
            result.append("\n".join(current) + "\n")
            current, size = [], 0
        current.append(line)
        size += byte_size(line) + 1
    return [*result, "\n".join(current) + "\n"]


def excerpt(turns: list[dict], score, capacity: int) -> list[dict]:
    """The best matching turns with the two that follow each, in source order, for a session that does not fit."""
    chosen, size = set(), 0
    for position in sorted(range(len(turns)), key=lambda n: -score(turns[n]["text"])):
        for near in range(position, min(position + 3, len(turns))):
            cost = 0 if near in chosen else byte_size(turns[near]["text"]) + 80
            if not chosen and cost > capacity:
                return [_cropped(turns[near], capacity)]
            if size + cost > capacity:
                return [turns[n] for n in sorted(chosen)]
            chosen.add(near)
            size += cost
    return [turns[n] for n in sorted(chosen)]


def _cropped(turn: dict, capacity: int) -> dict:
    mark = "\n(cropped: this message is longer than the text one reader gets)"
    room = capacity - byte_size(mark) - 80
    return {**turn, "cropped": True, "text": turn["text"].encode("utf-8")[:room].decode("utf-8", "ignore") + mark}
