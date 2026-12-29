#!/usr/bin/env python3
"""Rank past Claude Code sessions by the messages the user typed and the stored titles.

Usage: recall-search.py [--limit N] [--project DIR] -- TERM...

Prints {"scanned": n, "candidates": [{id, title, date, cwd, resume, excerpts}]}, best first.
Exit 0 (also without candidates), 2 usage, 3 when no transcript has the known format.
"""

from __future__ import annotations

import argparse
import collections
import dataclasses
import json
import math
import os
import re
import shlex
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

MAX_CANDIDATES = 25
EXCERPTS = 5
EXCERPT_CHARS = 260
SCORED_CHARS = 1500
TITLE_WEIGHT = 3
STEM_CHARS = 7
SATURATION = 1.2
LENGTH_WEIGHT = 0.75

CWD_FIELD = re.compile(r'"cwd":"((?:[^"\\]|\\.)*)"')
COMMAND_NAME = re.compile(r"<command-name>/?([^<]*)</command-name>")
COMMAND_ARGS = re.compile(r"<command-args>(.*?)</command-args>", re.S)
RECALL_COMMANDS = {"recall", "essentials:recall"}
UNSAFE_IN_SHELL = re.compile(r"[\x00-\x1f\x7f\\]")
SESSION_ID = re.compile(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")


@dataclasses.dataclass(frozen=True)
class Session:
    id: str
    title: str
    date: str
    cwd: str | None
    worked_in: frozenset[str]
    prompts: tuple[str, ...]


@dataclasses.dataclass(frozen=True)
class Scan:
    recognised: bool
    session: Session | None


class TranscriptReader:
    """Collects what one transcript says about itself, entry by entry."""

    def __init__(self, path: Path):
        self.path = path
        self.entrypoint = None
        self.ai_title = ""
        self.custom_title = ""
        self.date = ""
        self.cwds = {}
        self.prompts = []
        self.last_prompt_is_search = False

    def read(self) -> Scan:
        with self.path.open(encoding="utf-8", errors="replace") as lines:
            for line in lines:
                self._read_line(line)
        return Scan(recognised=self.entrypoint is not None, session=self._session())

    def _read_line(self, line: str) -> None:
        if not self._is_relevant(line):
            return
        try:
            entry = json.loads(line)
        except ValueError:
            return
        if isinstance(entry, dict):
            self._note_cwd(entry)
            self._read_entry(entry)

    def _is_relevant(self, line: str) -> bool:
        return (
            '"type":"user"' in line
            or '-title"' in line
            or ('"name":"Skill"' in line and 'recall"' in line)
            or any(raw not in self.cwds for raw in CWD_FIELD.findall(line))
        )

    def _note_cwd(self, entry: dict) -> None:
        cwd = entry.get("cwd")
        if isinstance(cwd, str):
            self.cwds[json.dumps(cwd, ensure_ascii=False)[1:-1]] = cwd

    def _read_entry(self, entry: dict) -> None:
        kind = entry.get("type")
        if kind == "ai-title":
            self.ai_title = one_line(entry.get("aiTitle")) or self.ai_title
        elif kind == "custom-title":
            self.custom_title = one_line(entry.get("customTitle")) or self.custom_title
        elif kind == "assistant" and starts_recall(entry):
            self._forget_search_request()
        elif kind == "user":
            self._read_user(entry)

    def _read_user(self, entry: dict) -> None:
        self.entrypoint = self.entrypoint or entry.get("entrypoint")
        if entry.get("isMeta") or entry.get("isSidechain") or entry.get("isCompactSummary"):
            return
        text = message_text(entry)
        if not text:
            return
        self.last_prompt_is_search = is_recall_command(text)
        prompt = typed_part(text)
        if prompt and not self.last_prompt_is_search:
            self.prompts.append(prompt)
            self.date = str(entry.get("timestamp") or self.date)[:10]

    def _forget_search_request(self) -> None:
        """A plain-words search request would otherwise outrank the session it asked for."""
        if self.prompts and not self.last_prompt_is_search:
            self.prompts.pop()
        self.last_prompt_is_search = True

    def _session(self) -> Session | None:
        if not self.prompts or str(self.entrypoint).startswith("sdk"):
            return None
        return Session(
            id=self.path.stem,
            title=self.custom_title or self.ai_title,
            date=self.date,
            cwd=resume_directory(self.path.parent.name, set(self.cwds.values())),
            worked_in=frozenset(self.cwds.values()),
            prompts=tuple(self.prompts),
        )


class Ranking:
    """BM25 over typed messages, with the title counted several times."""

    def __init__(self, sessions: list[Session]):
        self.sessions = sessions
        self.counts = {s.id: collections.Counter(tokens(searchable_text(s))) for s in sessions}
        self.lengths = {sid: sum(counts.values()) for sid, counts in self.counts.items()}
        self.average = sum(self.lengths.values()) / max(len(sessions), 1) or 1
        self.frequency = collections.Counter(t for counts in self.counts.values() for t in counts)

    def best(self, query: set[str], limit: int) -> list[Session]:
        scored = [(self._score(s, query), s) for s in self.sessions]
        matching = [pair for pair in scored if pair[0] > 0]
        matching.sort(key=lambda pair: (-pair[0], pair[1].id))
        return [session for _, session in matching[:limit]]

    def excerpts(self, session: Session, query: set[str]) -> list[str]:
        by_relevance = sorted(session.prompts, key=lambda p: -self._prompt_score(p, query))
        chosen = dict.fromkeys([session.prompts[0], *by_relevance[:EXCERPTS]])
        return [prompt[:EXCERPT_CHARS] for prompt in chosen]

    def _score(self, session: Session, query: set[str]) -> float:
        counts = self.counts[session.id]
        length = 1 - LENGTH_WEIGHT + LENGTH_WEIGHT * self.lengths[session.id] / self.average
        return sum(
            self._rarity(t) * counts[t] * (SATURATION + 1) / (counts[t] + SATURATION * length)
            for t in query
        )

    def _prompt_score(self, prompt: str, query: set[str]) -> float:
        matched = set(tokens(prompt[:SCORED_CHARS])) & query
        return sum(self._rarity(t) for t in matched) / (1 + len(prompt) / 2000)

    def _rarity(self, token: str) -> float:
        seen = self.frequency[token]
        return math.log(1 + (len(self.sessions) - seen + 0.5) / (seen + 0.5))


def one_line(value: object) -> str:
    return " ".join(value.split()) if isinstance(value, str) else ""


def tokens(text: str) -> list[str]:
    return [word[:STEM_CHARS] for word in re.findall(r"[^\W_]{3,}", text.lower())]


def searchable_text(session: Session) -> str:
    return " ".join([session.title] * TITLE_WEIGHT + [p[:SCORED_CHARS] for p in session.prompts])


def message_content(entry: dict) -> object:
    message = entry.get("message")
    return message.get("content") if isinstance(message, dict) else None


def content_blocks(entry: dict) -> list[dict]:
    content = message_content(entry)
    return [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []


def message_text(entry: dict) -> str:
    content = message_content(entry)
    if isinstance(content, str):
        return content
    return " ".join(str(b.get("text", "")) for b in content_blocks(entry) if b.get("type") == "text")


def typed_part(text: str) -> str:
    """The arguments of a slash command, or the message itself unless Claude Code generated it."""
    arguments = COMMAND_ARGS.search(text)
    if arguments:
        return one_line(arguments.group(1))
    return "" if text.lstrip().startswith("<") else one_line(text)


def is_recall_command(text: str) -> bool:
    name = COMMAND_NAME.search(text)
    return bool(name) and name.group(1).strip() in RECALL_COMMANDS


def starts_recall(entry: dict) -> bool:
    inputs = (b.get("input") for b in content_blocks(entry) if b.get("name") == "Skill")
    return any(isinstance(i, dict) and i.get("skill") in RECALL_COMMANDS for i in inputs)


def project_folder(directory: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]", "-", directory)


def resume_directory(folder: str, cwds: set[str]) -> str | None:
    """`claude --resume` finds a session only from the directory its project folder is named after."""
    matching = [cwd for cwd in cwds if project_folder(cwd) == folder]
    if len(matching) != 1:
        return None
    directory = matching[0]
    usable = os.path.isabs(directory) and os.path.isdir(directory) and not UNSAFE_IN_SHELL.search(directory)
    return directory if usable else None


def resume_command(session: Session) -> str | None:
    if session.cwd is None:
        return None
    return f"cd {shlex.quote(session.cwd)} && claude --resume {session.id}"


def scan(path: Path) -> Scan:
    try:
        return TranscriptReader(path).read()
    except OSError:
        return Scan(recognised=False, session=None)


def is_transcript(path: Path) -> bool:
    return bool(SESSION_ID.fullmatch(path.stem)) and path.is_file() and not path.is_symlink()


def transcripts(directories: set[str]) -> list[Path]:
    config = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude").absolute()
    folders = {project_folder(d) for d in directories} or {"*"}
    finder = os.environ.get("CLAUDE_CODE_SESSION_ID")
    found = {p for folder in folders for p in (config / "projects").glob(f"{folder}/*.jsonl")}
    return [p for p in sorted(found) if p.stem != finder and is_transcript(p)]


def project_directories(project: str | None) -> set[str]:
    return {os.path.abspath(project), os.path.realpath(project)} if project else set()


def in_scope(session: Session, directories: set[str]) -> bool:
    """Different directories can share one project folder: `a-b` and `a/b` both become `a-b`."""
    return not directories or not directories.isdisjoint(session.worked_in)


def scan_all(paths: list[Path]) -> list[Scan]:
    # worker processes import modules from the current directory first, and that may be an untrusted repository
    os.chdir(Path(__file__).resolve().parent)
    with ProcessPoolExecutor() as pool:
        return list(pool.map(scan, paths, chunksize=8))


def candidate(session: Session, excerpts: list[str]) -> dict:
    return {
        "id": session.id,
        "title": session.title,
        "date": session.date,
        "cwd": session.cwd,
        "resume": resume_command(session),
        "excerpts": excerpts,
    }


def search(sessions: list[Session], query: set[str], limit: int) -> dict:
    ranking = Ranking(sessions)
    best = ranking.best(query, limit)
    return {
        "scanned": len(sessions),
        "candidates": [candidate(s, ranking.excerpts(s, query)) for s in best],
    }


def candidate_limit(value: str) -> int:
    limit = int(value)
    if not 1 <= limit <= MAX_CANDIDATES:
        raise argparse.ArgumentTypeError(f"must be between 1 and {MAX_CANDIDATES}")
    return limit


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Rank past Claude Code sessions by what the user typed.")
    parser.add_argument("--limit", type=candidate_limit, default=MAX_CANDIDATES)
    parser.add_argument("--project", metavar="DIR", help="search only the sessions of this directory")
    parser.add_argument("terms", nargs="+", metavar="TERM")
    parsed = parser.parse_args()
    parsed.query = set(tokens(" ".join(parsed.terms)))
    if not parsed.query:
        parser.error("no search term has 3 or more letters or digits")
    return parsed


def main() -> int:
    options = arguments()
    directories = project_directories(options.project)
    scans = scan_all(transcripts(directories))
    if scans and not any(s.recognised for s in scans):
        print("recall-search: no transcript has the format this script knows; Claude Code may have changed it", file=sys.stderr)
        return 3
    sessions = [s.session for s in scans if s.session and in_scope(s.session, directories)]
    print(json.dumps(search(sessions, options.query, options.limit), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
