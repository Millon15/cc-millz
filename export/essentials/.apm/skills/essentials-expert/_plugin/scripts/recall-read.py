#!/usr/bin/env python3
"""Answers a question from past agent sessions: prepares bounded reading tasks, checks each one, releases the answer.

Usage:
  recall-read.py start [scope options] -- QUESTION
  recall-read.py next --run DIR [--workflow ID] [--without-workflow] [--stopped] [--rest]
  recall-read.py step --run DIR --number SWARM.N   (called inside the workflow, between two groups of readers)
  recall-read.py show --run DIR F12 F40 | --topic WORDS [--page N]
  recall-read.py status --run DIR

Each call prints one JSON line that says what to do now. With "stage":"done" the answer follows that line.
Exit 0, 2 usage, 3 a history or a run cannot be used, 4 masking failed and nothing was given to a reader.
"""

from __future__ import annotations

import argparse
import dataclasses
import fcntl
import hashlib
import importlib.util
import json
import os
import pickle
import re
import secrets
import shlex
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, time, timedelta
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS / "lib"))

import recall_findings as findings  # noqa: E402
import recall_gate as gate  # noqa: E402
import recall_sources as sources  # noqa: E402
import recall_text as text  # noqa: E402
from recall_tasks import LABELS, PHASES, SCHEMAS, TASKS, misfit  # noqa: E402

NO_MESSAGE_TIMES = {"cursor", "antigravity"}  # replies there have no time, so a date question would lose them silently
READER_CAP = 40
FIND_BYTES = 30_000
AT_ONCE = 10  # subagents of one workflow that Claude Code runs side by side
KEPT_FOR_RETRIES = 8  # one reader in eight, for pieces that a first reader did not finish
GROUP_BYTES = (30_000, 48_000)  # the least and the most for one agent, so that ten at once share the work evenly
JOIN_BYTES = 32_000
PICK_BYTES = 120_000
FETCH_BYTES = 100_000
WRITER_BYTES = 140_000
CHECK_BYTES = 60_000
CHECK_STATEMENTS = 8
MOST_EVIDENCE = 140_000  # one statement with more text behind it than one reader can take is removed
MOST_WRONG_QUOTES = 5
MOST_CHOSEN = 120  # about two findings of each fit the writer's text
FOOTER_LINES = 6
ANSWER_BYTES = 4_000
MARGIN = 150
SMALL_LEGEND = 500  # the names and dates of the cited sessions, which only the small answer has
LOOKUP_BYTES = 20_000
WHAT_CHARS, QUOTE_CHARS, TITLE_CHARS = 700, 300, 200
MAX_ATTEMPTS = 6  # counts attempts a usage limit or a cancelled workflow ended, too
TRIES = {"answer": 3}
OTHER_TRIES = 2
DOUBT_SCORE = 1

CITATION = re.compile(r"\[(s\d{3,})\b([^\]\n]*)\]")
CODE_OR_QUOTE = re.compile(r"`[^`\n]*`|\"([^\"\n]*)\"|“([^“”\n]*)”|«([^«»\n]*)»")
PASTED = re.compile(r"<pasted_content>.*?(?:</pasted_content>|\Z)", re.S)
UNCONFIRMED = "[source not confirmed]"
REMOVED_QUOTE = "(quote removed: these words are not at the cited place)"
NUMBERS = re.compile(r"\bF[1-9]\d*\b")
NUMBER_LIST = re.compile(r"\s*\[\s*([FG]\d+(?:[\s,;]+[FG]\d+)*)\s*\]")  # a bracket that holds nothing but numbers


class Stop(Exception):
    def __init__(self, message: str, code: int = 3):
        super().__init__(message)
        self.code = code


class Run:
    """One question: its folder, its state on disk and the batches given to readers.

    `run.json` holds the hash of every file that a later step reads back.
    """

    def __init__(self, folder: Path, state: dict):
        self.folder = folder
        self.state = state
        self._turns: dict[str, list[dict]] = {}
        self._given: dict[str, dict[tuple[str, str], str]] = {}
        self._pieces: dict[str, dict] = {}
        self._book: dict | None = None

    @classmethod
    def load(cls, folder: str) -> Run:
        path = private_folder(Path(folder))
        try:
            state = json.loads(read(path / "run.json"))
        except (OSError, ValueError) as error:
            raise Stop(f"no usable run in {path}: {error}") from error
        if not isinstance(state, dict) or state.get("id") != path.name.removeprefix("recall."):
            raise Stop(f"run.json in {path} belongs to another run")
        return cls(path, state)

    def save(self) -> None:
        write(self.folder / "run.json", json.dumps(self.state, ensure_ascii=False, indent=1))

    def keep(self, name: str, content: str) -> Path:
        write(self.folder / name, content)
        self.state["files"][name] = sha256(content)
        return self.folder / name

    def fetch(self, name: str) -> str:
        try:
            content = read(self.folder / name)
        except (OSError, ValueError) as error:
            raise Stop(f"{name} of this run cannot be read: {error}") from error
        if sha256(content) != self.state["files"].get(name):
            raise Stop(f"{name} of this run changed on disk, start again")
        return content

    @property
    def sessions(self) -> dict[str, dict]:
        return self.state["sessions"]

    def batches(self, *status: str) -> list[dict]:
        return [b for b in self.state["batches"] if b["status"] in status]

    def turns(self, key: str) -> list[dict]:
        if key not in self._turns:
            self._turns[key] = json.loads(self.fetch(f"sessions/{key}.json"))
        return self._turns[key]

    def keep_turns(self, key: str, turns: list[dict]) -> None:
        self.keep(f"sessions/{key}.json", json.dumps(turns, ensure_ascii=False))
        self._turns[key] = turns

    def given(self, batch: dict) -> dict[tuple[str, str], str]:
        """Every place that this batch's reader saw, with the text it saw there."""
        if batch["id"] not in self._given:
            own = self.fetch(f"texts/{batch['id']}.txt")
            seen = [{(p["key"], ref): body for ref, body in text.given_text(own, p).items()} for p in batch["slices"]]
            places = dict.fromkeys(place for shown in seen for place in shown)
            self._given[batch["id"]] = {place: "\n".join(shown[place] for shown in seen if place in shown) for place in places}
        return self._given[batch["id"]]

    def pieces(self, batch: dict) -> dict:
        if batch["id"] not in self._pieces:
            self._pieces[batch["id"]] = text.pieces(self.fetch(f"texts/{batch['id']}.txt"), batch["slices"])
        return self._pieces[batch["id"]]

    def result(self, batch: dict) -> dict:
        return json.loads(self.fetch(f"results/{batch['id']}.json"))

    @property
    def book(self) -> dict:
        """Every finding with its fixed number, and the groups made of them."""
        if self._book is None:
            known = "findings.json" in self.state["files"]
            self._book = json.loads(self.fetch("findings.json")) if known else {"findings": [], "groups": []}
        return self._book

    def keep_book(self, records: list[dict], groups: list[dict]) -> None:
        self._book = {"findings": records, "groups": groups}
        self.keep("findings.json", json.dumps(self._book, ensure_ascii=False, indent=0))

    @property
    def confirmed(self) -> list[dict]:
        return [f for f in self.book["findings"] if not f["reason"]]

    def latest(self, stage: str) -> list[dict]:
        """The batches of a stage that its last step gave out."""
        mine = [b for b in self.state["batches"] if b["stage"] == stage and b["status"] not in ("planned", "waiting")]
        return [b for b in mine if b["pass"] == mine[-1]["pass"]] if mine else []


def sha256(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def write(path: Path, content: str) -> None:
    """Replaces the file as a whole and never writes through a link."""
    refuse_link(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = path.with_name(f".{path.name}.{secrets.token_hex(4)}")
    with os.fdopen(os.open(fresh, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as file:
        file.write(content)
    fresh.replace(path)


def read(path: Path) -> str:
    refuse_link(path)
    return path.read_text(encoding="utf-8")


def refuse_link(path: Path) -> None:
    if path.is_symlink() or path.parent.resolve() != path.parent:
        raise Stop(f"{path} is or goes through a symbolic link")


def private_folder(folder: Path) -> Path:
    if folder.is_symlink() or not folder.is_dir():
        raise Stop(f"no run folder at {folder}")
    path = folder.resolve()
    info = path.stat()
    if info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise Stop(f"{path} is not private to you")
    if git(path, "rev-parse", "--is-inside-work-tree").returncode == 0 and git(path, "check-ignore", "-q", str(path / "run.json")).returncode:
        raise Stop(f"git does not ignore {path}")
    if git(path, "ls-files", "--", str(path)).stdout.strip():
        raise Stop(f"git tracks files in {path}")
    return path


# ---------------------------------------------------------------- where a run lives


def run_folder(question: str) -> Path:
    name = datetime.now().strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(3)
    here = Path.cwd().resolve()
    shared = here / "tmp" / "recall"
    if ignored_by_git(here, shared / name):
        shared.mkdir(parents=True, exist_ok=True)
        (shared / name).mkdir(mode=0o700)
        return shared / name
    base = Path("/private/tmp") if Path("/private/tmp").is_dir() else Path("/tmp")
    return Path(tempfile.mkdtemp(prefix="recall.", dir=base))


def ignored_by_git(here: Path, folder: Path) -> bool:
    if (here / "tmp").is_symlink() or (here / "tmp" / "recall").is_symlink():
        return False
    top = git(here, "rev-parse", "--show-toplevel")
    at_top = top.returncode == 0 and Path(top.stdout.strip()).resolve() == here
    return at_top and git(here, "check-ignore", "-q", str(folder)).returncode == 0


def git(here: Path, *arguments: str) -> subprocess.CompletedProcess:
    # the config of an untrusted repository can name a program for git to run
    guard = ["-c", "core.fsmonitor=false", "-c", "safe.bareRepository=explicit"]
    return subprocess.run(["git", *guard, "-C", str(here), *arguments], capture_output=True, text=True)


# ---------------------------------------------------------------- which sessions are in scope


def start(options: argparse.Namespace) -> dict:
    reports, found = load_all(options)
    if not found:
        return {"stage": "done", "answer": nothing_found(reports, options)}
    run = new_run(options, reports, found)
    if options.small:
        return read_small(run, found, options)
    if options.id or options.command or options.all:
        return plan_reading(run)
    if sum(raw_size(s) for s in found) <= text.BATCH_BYTES:
        return plan_reading(run)
    return find(run, found)


def load_all(options: argparse.Namespace) -> tuple[list[dict], list[sources.Session]]:
    scope = sources.Scope(
        projects=None if options.all_projects or options.id else project_directories(options.project),
        ids=frozenset(options.id),
        exclude_ids=frozenset(filter(None, [os.environ.get("CLAUDE_CODE_SESSION_ID"), *options.exclude])),
    )
    reports, found = [], []
    names = options.source or sources.SOURCES
    for name, (report, sessions) in zip(names, histories(names, scope)):
        kept = [k for k in (in_window(s, options.since, options.until) for s in sessions) if k]
        kept = [s for s in kept if not options.command or runs_command(s, options.command)]
        dated = options.since or options.until
        undated = sum(name in NO_MESSAGE_TIMES or not any(t.at for t in s.turns) for s in sessions) if dated else 0
        reports.append({**dataclasses.asdict(report), "in_scope": len(kept), "undated": undated})
        found += kept
    refuse_ambiguous(options.id, found)
    return reports, sorted(found, key=last_time, reverse=True)


def histories(names: list[str], scope: sources.Scope) -> list[tuple]:
    """Claude's history takes the longest, so a second process reads the others meanwhile. Where none may start, one by one."""
    others = [n for n in names if n != "claude"]
    if len(others) == len(names) or not others:
        return [sources.load(n, scope) for n in names]
    try:
        with history_reader(others, scope) as helper:
            loaded = {"claude": sources.load("claude", scope), **dict(zip(others, pickle.load(helper.stdout)))}
    except (OSError, EOFError, pickle.UnpicklingError):
        loaded = {n: sources.load(n, scope) for n in names}
    return [loaded[n] for n in names]


def history_reader(names: list[str], scope: sources.Scope) -> subprocess.Popen:
    """multiprocessing would import from the current directory first, and that may be an untrusted repository. `-I` never does."""
    command = [sys.executable, "-I", "-B", str(SCRIPTS / "lib" / "recall_histories.py")]
    helper = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        helper.stdin.write(pickle.dumps((names, scope)))
        helper.stdin.close()
    except BrokenPipeError:
        pass  # its output is then empty, and the caller reads the histories itself
    return helper


def project_directories(project: str) -> frozenset[str]:
    return frozenset({os.path.abspath(project), os.path.realpath(project)})


def in_window(session: sources.Session, since: datetime | None, until: datetime | None) -> sources.Session | None:
    if not since and not until:
        return session if session.turns else None
    if session.source in NO_MESSAGE_TIMES:
        return None
    turns = tuple(t for t in session.turns if t.at and inside(moment(t.at), since, until))
    return dataclasses.replace(session, turns=turns) if turns else None


def inside(at: datetime, since: datetime | None, until: datetime | None) -> bool:
    return (not since or at >= since) and (not until or at < until)


def moment(at: str) -> datetime:
    return datetime.fromisoformat(at.replace("Z", "+00:00"))


def runs_command(session: sources.Session, names: list[str]) -> bool:
    used = {t.command for t in session.turns if t.command}
    return any(c == n or c.startswith(f"{n}:") or c.endswith(f":{n}") for c in used for n in names)


def refuse_ambiguous(ids: list[str], found: list[sources.Session]) -> None:
    for wanted in ids:
        matches = [f"{s.source} {s.id}" for s in found if s.id.startswith(wanted)]
        if len(matches) > 1:
            raise Stop(f"{wanted} fits {len(matches)} sessions, use a full id: {', '.join(matches[:5])}")


def last_time(session: sources.Session) -> str:
    return max((t.at for t in session.turns if t.at), default="")


def raw_size(session: sources.Session) -> int:
    return sum(text.byte_size(t.text) + 60 for t in session.turns)


def new_run(options: argparse.Namespace, reports: list[dict], found: list[sources.Session]) -> Run:
    folder = run_folder(options.question)
    titles = text.mask([options.question, *(s.title for s in found), *("\n".join(s.projects) for s in found)])
    question, names, projects = titles[0], titles[1 : len(found) + 1], titles[len(found) + 1 :]
    sessions = {f"s{n:03}": described(f"s{n:03}", s, names[n - 1], projects[n - 1]) for n, s in enumerate(found, 1)}
    run = Run(folder, {
        "id": folder.name.removeprefix("recall."),
        "question": question,
        "stage": "",
        "cap": options.cap,
        "workflow": not options.without_workflow,
        "parent": os.environ.get("CLAUDE_CODE_SESSION_ID", ""),
        "swarm": 0,
        "projects": None if options.all_projects or options.id else sorted(project_directories(options.project)),
        "files": {},
        "since": options.since and options.since.isoformat(),
        "until": options.until and options.until.isoformat(),
        "small": options.small,
        "started": datetime.now().astimezone().isoformat(timespec="seconds"),
        "reports": reports,
        "sessions": sessions,
        "batches": [],
        "room": options.cap,
        "wave": 0,
        "pass": 0,
        "unrecorded": [],
        "faults": [],
    })
    run.save()
    return run


def described(key: str, session: sources.Session, title: str, projects: str) -> dict:
    dates = sorted(t.at for t in session.turns if t.at)
    return {
        "key": key,
        "source": session.source,
        "id": session.id,
        "title": title,
        "projects": projects.split("\n") if projects else [],
        "path": session.path,
        "directories": list(session.projects),
        "snapshot": snapshot(session),
        "completeness": session.completeness,
        "first": text.local_time(dates[0])[:10] if dates else "no date",
        "last": text.local_time(dates[-1])[:10] if dates else "no date",
        "read_to": session.read_to,
        "verdict": "relevant",
        "score": 5,
        "why": "",
    }


def snapshot(session: sources.Session, count: int | None = None) -> dict:
    """What was chosen: the first `count` messages, so that a session may grow but not change."""
    turns = session.turns[:count]
    return {"turns": len(turns), "sha256": sha256(json.dumps([[t.ref, t.role, t.at, t.text] for t in turns]))}


def masked_turns(sessions: list[sources.Session]) -> list[list[dict]]:
    flat = [t for s in sessions for t in s.turns]
    masked = iter(text.mask([t.text for t in flat]))
    return [[{**dataclasses.asdict(t), "text": next(masked)} for t in s.turns] for s in sessions]


# ---------------------------------------------------------------- the steps of a run


def find(run: Run, found: list[sources.Session]) -> dict:
    typed = [dataclasses.replace(s, turns=tuple(t for t in s.turns if t.role == "user") or s.turns[:3]) for s in found]
    previews = [text.preview(meta, turns) for meta, turns in zip(run.sessions.values(), masked_turns(typed))]
    batches = evenly(previews)
    add_batches(run, "find", "f", batches)
    return issue(run, "find", f"Looking through the messages of {counted(len(found), 'session')} with {counted(len(batches), 'finder')}.")


def evenly(previews: list[text.Rendered]) -> list[text.Batch]:
    """As many finders as run side by side, with about the same work each. More only when they would be too full."""
    room = max(FIND_BYTES, sum(p.size for p in previews) // AT_ONCE)
    batches = text.pack(previews, min(room, text.BATCH_BYTES))
    while len(batches) > AT_ONCE and room < text.BATCH_BYTES:
        room += room // 10
        batches = text.pack(previews, min(room, text.BATCH_BYTES))
    return batches


def read_small(run: Run, found: list[sources.Session], options: argparse.Namespace) -> dict:
    """One reader, 150 KB: the sessions that match the words best, whole when they fit."""
    ranking, query = word_ranking(found, f"{options.question} {options.words}")
    order = [s.id for s in ranking.best(query, 12)]
    metas = {m["id"]: m for m in run.sessions.values()}
    chosen, room = [], text.BATCH_BYTES
    for session in sorted((s for s in found if s.id in order), key=lambda s: order.index(s.id)):
        if room < 10_000:
            break
        turns = masked_turns([session])[0]
        meta = metas[session.id]
        item = text.conversation(meta, turns)
        if item.size > min(room, text.BATCH_BYTES // 2):
            shown = text.excerpt(turns, lambda t: ranking._prompt_score(t, query), min(room, text.BATCH_BYTES // 2) - 4_000)
            item = text.conversation({**meta, "completeness": "partial"}, shown)
        if item.size > room or not item.blocks:
            continue
        meta["completeness"] = "partial" if " | partial record" in item.header else meta["completeness"]
        run.keep_turns(meta["key"], turns)
        chosen.append(item)
        room -= item.size
    if not chosen:
        return {"stage": "done", "answer": nothing_found(run.state["reports"], options)}
    drop_unread(run, {item.key for item in chosen}, "matches fewer words")
    add_batches(run, "small", "a", text.pack(chosen))
    return issue(run, "small", f"Reading the {counted(len(chosen), 'best matching session')} with 1 reader.")


def word_ranking(found: list[sources.Session], words: str):
    spec = importlib.util.spec_from_file_location("recall_search", SCRIPTS / "recall-search.py")
    search = importlib.util.module_from_spec(spec)
    sys.modules["recall_search"] = search
    spec.loader.exec_module(search)
    typed = [tuple(t.text for t in s.turns if t.role == "user") or (s.title,) for s in found]
    known = [search.Session(id=s.id, title=s.title, date="", cwd=None, worked_in=frozenset(), prompts=p) for s, p in zip(found, typed)]
    return search.Ranking(known), set(search.tokens(words))


def drop_unread(run: Run, kept: set[str], why: str) -> None:
    for key, meta in run.sessions.items():
        if key not in kept:
            meta.update(verdict="no", why=why)


def plan_reading(run: Run) -> dict:
    kept = sorted((m for m in run.sessions.values() if m["verdict"] != "no"), key=lambda m: (-m["score"], m["key"]))
    if not kept:
        return release_nothing_relevant(run)
    items = [item for item in reload(run, kept) if item.blocks]
    if not items:
        raise Stop("the selected sessions can no longer be read")
    batches = text.pack(items)
    size = sum(b.size for b in batches) // 1000
    add_batches(run, "read", "b", batches)
    cap = run.state["cap"]
    going = next_wave(run, cap - kept_back(cap))
    first = f" The best {cap} readers go first." if len(batches) > cap else ""
    return issue(run, "read", f"Reading {counted(len(items), 'session')} ({size} KB) with {counted(len(batches), 'reader')}, {len(going)} now, ten at a time.{first}")


def kept_back(cap: int) -> int:
    """Whole rounds of ten, so that no round of readers is half empty. What retries do not need goes to waiting sessions."""
    share = cap // KEPT_FOR_RETRIES
    return share if cap < 2 * AT_ONCE else -(-share // AT_ONCE) * AT_ONCE


def next_wave(run: Run, limit: int | None = None) -> list[dict]:
    """Which readers go now: unfinished work first, then the best that wait, within what the user agreed to."""
    room = run.state["room"] if limit is None else limit
    planned = sorted(run.batches("planned"), key=lambda b: not b["depth"] and not b["attempt"])
    waiting = run.batches("waiting") if run.state["wave"] == 1 else []
    candidates = planned + waiting
    chosen = candidates if room is None else candidates[: max(room, 0)]
    for batch in candidates:
        batch["status"] = "waiting"
    for batch in chosen:
        batch["status"] = "planned"
    run.state["wave"] += 1
    return chosen


def reload(run: Run, metas: list[dict]) -> list[text.Rendered]:
    """Reads the kept sessions again, so that a session still growing is read up to a known line."""
    current = unchanged_sessions(run, metas)
    present = [m for m in metas if m["key"] in current]
    for meta in metas:
        if meta["key"] not in current:
            meta.update(verdict="unread", why="moved or changed after it was chosen")
    loaded = [current[m["key"]] for m in present]
    items = []
    for meta, session, turns in zip(present, loaded, masked_turns(loaded)):
        meta.update(read_to=session.read_to, snapshot=snapshot(session))
        run.keep_turns(meta["key"], turns)
        items.append(text.conversation(meta, turns))
    return items


def unchanged_sessions(run: Run, metas: list[dict]) -> dict[str, sources.Session]:
    """The sessions as they are now, without any that moved, left the scope or changed what was already chosen."""
    window = [run.state[name] and datetime.fromisoformat(run.state[name]) for name in ("since", "until")]
    projects = run.state["projects"] and frozenset(run.state["projects"])
    current = {}
    for name in {m["source"] for m in metas}:
        chosen = {m["id"]: m for m in metas if m["source"] == name}
        _, sessions = sources.load(name, sources.Scope(projects=projects, ids=frozenset(chosen)))
        inside_window = [s for s in (in_window(s, *window) for s in sessions) if s and s.id in chosen]
        current.update({chosen[s.id]["key"]: s for s in inside_window if still_chosen(chosen[s.id], s)})
    return current


def still_chosen(meta: dict, session: sources.Session) -> bool:
    same_place = session.path == meta["path"] and set(meta["directories"]) <= set(session.projects)
    return same_place and snapshot(session, meta["snapshot"]["turns"]) == meta["snapshot"]


# ---------------------------------------------------------------- findings


def after_read(run: Run) -> dict:
    take_findings(run)
    going = next_wave(run)
    if going:
        return issue(run, "read", f"{counted(len(run.book['findings']), 'finding')} so far, {counted(len(going), 'more reader')}.")
    return organize(run)


def take_findings(run: Run) -> None:
    """Checks what each reader recorded, numbers it, and plans another reader for the pieces it did not finish."""
    fresh, again, outputs = [], [], []
    for batch in (b for b in run.batches("verified") if b["stage"] == "read" and not b["taken"]):
        batch["taken"] = True
        result = run.result(batch)
        checked, missing = recorded(run, batch, result)
        fresh += [described_finding(run, batch, f) for f in [*checked.confirmed, *checked.unconfirmed]]
        body = run.fetch(f"texts/{batch['id']}.txt")
        if missing and batch["depth"]:
            run.state["unrecorded"] += [[key, ref] for name in missing for key, ref in run.pieces(batch)[name]]
        elif missing:
            again += text.only_pieces(body, batch["slices"], missing, run.sessions)
        if not batch["depth"]:
            outputs += [text.tool_output(run.sessions[x["s"]], x) for x in result["output"]]
    add_batches(run, "read", "r", text.pack(again, text.BATCH_BYTES // 2), depth=1)
    add_batches(run, "read", "t", text.pack(outputs), depth=1, extra=True)
    run.keep_book(findings.number(run.book["findings"], fresh), run.book["groups"])


def recorded(run: Run, batch: dict, result: dict) -> tuple[findings.Checked, list[str]]:
    """The checked findings, and the pieces without a full record. The limit counts the whole result. A piece that does not
    fit goes to another reader. After the last reader, what it lists is kept as far as it fits."""
    others = {name: value for name, value in result.items() if name not in ("pieces", "output")}
    last = batch["depth"] > 0 or batch["stage"] == "small"
    rows, partial = trimmed(result["pieces"], findings.READER_BYTES - text.byte_size(compact({**others, "pieces": []})), last)
    checked = findings.check_reader({"pieces": rows}, run.pieces(batch), lambda key, ref: typed(run, key, ref))
    return checked, list(dict.fromkeys([*checked.again, *(p for p in partial if p in run.pieces(batch))]))


def trimmed(answered: list[dict], room: int, last: bool) -> tuple[list[dict], list[str]]:
    rows, partial = [], []
    for piece in answered:
        kept, comma = list(piece["findings"]), bool(rows)
        cost = lambda: text.byte_size(compact({**piece, "findings": kept})) + comma
        while kept and cost() > room:
            kept.pop()
        if cost() > room:
            partial.append(piece["piece"])
            continue
        short = len(kept) < len(piece["findings"])
        if short or (last and piece["state"] == "more"):
            partial.append(piece["piece"])
            if not last or not kept:
                continue
            piece = {**piece, "state": "findings", "reason": ""}
        rows.append({**piece, "findings": kept})
        room -= text.byte_size(compact(rows[-1])) + comma
    return rows, partial


def described_finding(run: Run, batch: dict, finding: dict) -> dict:
    meta = run.sessions.get(finding["s"], {})
    at = None if finding["reason"] else next((t["at"] for t in run.turns(finding["s"]) if t["ref"] == finding["ref"]), None)
    return {
        **finding,
        "batch": batch["id"],
        "source": meta.get("source", ""),
        "session": meta.get("id", ""),
        "date": text.local_time(at)[:10] if at else "",
    }


def shortened(value: str, limit: int) -> str:
    """Whole words from the start, so that a shortened quote still stands in its message."""
    line = " ".join(value.split())
    return line if len(line) <= limit else line[:limit].rsplit(" ", 1)[0]


def slim(finding: dict) -> dict:
    return {name: finding[name] for name in ("id", "kind", "what", "who", "s", "ref", "date", "quote", "speaker", "reason") if finding[name] or name == "reason"}


def compact(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


# ---------------------------------------------------------------- groups


def organize(run: Run) -> dict:
    """Findings without a group yet go to grouping agents, one kind after the other."""
    if not run.confirmed:
        return release_nothing_found(run)
    known = {k for g in run.book["groups"] for k in g["ids"]}
    loose = sorted((f for f in run.confirmed if f["id"] not in known), key=lambda f: (f["kind"], f["s"]))
    if not loose:
        return choose(run)
    run.state["pass"] += 1
    run.state["regrouped"] = bool(known)
    items = [(f["id"], finding_line(f)) for f in loose]
    least, most = GROUP_BYTES
    even = sum(text.byte_size(line) for _, line in items) // AT_ONCE + WHAT_CHARS
    sheets = sheets_of(items, min(max(even, least), most))
    add_sheets(run, "group", sheets)
    return issue(run, "group", f"{counted(len(run.book['findings']), 'finding')}. Grouping with {counted(len(sheets), 'reader')}.")


def finding_line(f: dict, whole: bool = False) -> str:
    """One line for a grouping agent, shortened, or the whole record for a checking one."""
    what, said = (" ".join(f[name].split()) if whole else preview(f[name], limit) for name, limit in (("what", WHAT_CHARS), ("quote", QUOTE_CHARS)))
    quote = f" | {f['speaker']}: \"{said}\"" if said else ""
    return f"{f['id']} | {f['kind']} | {f['s']} {f['date']} | {preview(f['who'], 60)} | {what}{quote}\n"


def preview(value: str, limit: int) -> str:
    line = shortened(value, limit)
    return line if line == " ".join(value.split()) else f"{line} …"


def sheets_of(items: list[tuple[str, str]], limit: int) -> list[list[tuple[str, str]]]:
    sheets, size = [[]], 0
    for item in items:
        cost = text.byte_size(item[1])
        if sheets[-1] and size + cost > limit:
            sheets.append([])
            size = 0
        sheets[-1].append(item)
        size += cost
    return [s for s in sheets if s]


def add_sheets(run: Run, stage: str, sheets: list[list[tuple[str, str]]]) -> None:
    for sheet in sheets:
        add_task(run, stage, "".join(line for _, line in sheet), ids=[i for i, _ in sheet])


def after_group(run: Run) -> dict:
    index = {f["id"]: f for f in run.confirmed}
    groups = list(run.book["groups"])
    for batch in run.latest("group"):
        if batch["status"] == "verified":
            result = run.result(batch)
            groups += [new_group(run, **g) for g in result["groups"]]
            groups += [new_group(run, title=index[k]["what"], ids=[k], typical=k) for k in [*result["alone"], *forgotten(batch, result)]]
        else:
            run.state["faults"].append(f"{counted(len(batch['ids']), 'finding')} could not be grouped and stand by session.")
            groups += [new_group(run, title=f"Not grouped: session {s}", ids=ids, typical=ids[0]) for s, ids in by_session(index, batch["ids"])]
    run.keep_book(run.book["findings"], groups)
    one_agent_saw_all = len(run.latest("group")) == 1 and not run.state["regrouped"]
    return choose(run) if one_agent_saw_all else join(run)


def forgotten(batch: dict, result: dict) -> list[str]:
    named = {k for g in result["groups"] for k in g["ids"]} | set(result["alone"])
    return [k for k in batch["ids"] if k not in named]


def by_session(index: dict[str, dict], ids: list[str]) -> list[tuple[str, list[str]]]:
    sessions: dict[str, list[str]] = {}
    for key in ids:
        sessions.setdefault(index[key]["s"], []).append(key)
    return list(sessions.items())


def new_group(run: Run, title: str, ids: list[str], typical: str, cost: str = "", reversed: bool = False, contradiction: str = "") -> dict:
    run.state["groups"] = run.state.get("groups", 0) + 1
    typical = typical if typical in ids else next(k for k in ids if k != contradiction or len(ids) == 1)
    return {
        "id": f"G{run.state['groups']}",
        "title": shortened(title, TITLE_CHARS),
        "cost": shortened(cost, 80),
        "reversed": reversed,
        "ids": ids,
        "typical": typical,
        "contradiction": contradiction if contradiction != typical else "",
    }


def cards_of(run: Run, groups: list[dict] | None = None) -> list[dict]:
    cards = findings.cards(run.book["groups"], run.confirmed, [])
    wanted = {g["id"] for g in groups or run.book["groups"]}
    return [c for c in cards if c["id"] in wanted]


def join(run: Run) -> dict:
    """Grouping agents worked apart, each on one kind of finding. Here the groups of one session stand side by side."""
    place = {f["id"]: (f["date"], f["s"], int(f["id"][1:])) for f in run.confirmed}
    ordered = sorted(cards_of(run), key=lambda c: place[c["typical"]])
    sheets = sheets_of([(c["id"], card_line(c)) for c in ordered], JOIN_BYTES)
    run.state["pass"] += 1
    add_sheets(run, "join", sheets)
    return issue(run, "join", f"Joining {counted(len(ordered), 'group')} with {counted(len(sheets), 'reader')}.")


def card_line(card: dict) -> str:
    marks = [
        card["id"],
        counted(card["sessions"], "session"),
        f"typical {card['typical']}",
        f"contradicted by {card['contradiction']}" if card["contradiction"] else "",
        "reversed" if card["reversed"] else "",
        f"cost: {card['cost']}" if card["cost"] else "",
        card["title"],
    ]
    return " | ".join(filter(None, marks)) + "\n"


def after_join(run: Run) -> dict:
    groups = {g["id"]: g for g in run.book["groups"]}
    for batch in run.latest("join"):
        if batch["status"] != "verified":
            run.state["faults"].append("Some groups could not be compared, so one thing can stand in two groups.")
            continue
        for joined in run.result(batch)["groups"]:
            named = [k for k in joined["ids"] if k in batch["ids"]]
            if len(named) > 1:
                made = joined_group(run, joined, [groups.pop(k) for k in named])
                groups[made["id"]] = made
    run.keep_book(run.book["findings"], list(groups.values()))
    return choose(run)


def joined_group(run: Run, joined: dict, members: list[dict]) -> dict:
    named = {m["id"]: m for m in members}
    typical = named.get(joined["typical"], members[0])["typical"]
    against = named[joined["contradiction"]]["typical"] if joined["contradiction"] in named else next((m["contradiction"] for m in members if m["contradiction"]), "")
    return new_group(
        run,
        title=joined["title"],
        cost=joined["cost"],
        reversed=joined["reversed"] or any(m["reversed"] for m in members),
        ids=[k for m in members for k in m["ids"]],
        typical=typical,
        contradiction=against,
    )


def choose(run: Run) -> dict:
    """All findings go to the writer when they fit. Otherwise an agent picks from the cards."""
    order = by_weight(run)
    rows = sum(text.byte_size(compact(slim(f))) + 1 for f in run.confirmed)
    if rows <= FETCH_BYTES and rows + sum(text.byte_size(group_line(g, 1, g["ids"])) for g in run.book["groups"]) <= WRITER_BYTES:
        run.state["picked"] = [c["id"] for c in order]
        return compose(run)
    sheets = card_sheets(order)
    run.state["pass"] += 1
    add_sheets(run, "pick", sheets)
    return issue(run, "pick", f"Choosing from {counted(len(order), 'group')} with {counted(len(sheets), 'reader')}.")


def card_sheets(cards: list[dict]) -> list[list[tuple[str, str]]]:
    return sheets_of([(c["id"], card_line(c)) for c in cards], PICK_BYTES)


def by_weight(run: Run) -> list[dict]:
    return sorted(cards_of(run), key=lambda c: (not c["reversed"], not c["cost"], -c["sessions"]))


def chosen(run: Run, stage: str) -> list[str]:
    """The groups that were named, the first of every page before the second of any, so a cut is fair to all. Without a choice, the weightiest."""
    lists = []
    for batch in run.latest(stage):
        failed = batch["status"] != "verified"
        lists.append(batch["ids"][:MOST_CHOSEN] if failed else [k for k in dict.fromkeys(run.result(batch)["groups"]) if k in batch["ids"]])
        if failed:
            run.state["faults"].append("A choice among the groups failed, so a script chose by reversal, cost and number of sessions.")
    named = in_turns(lists)
    if len(named) > MOST_CHOSEN:
        run.state["faults"].append(f"{counted(len(named) - MOST_CHOSEN, 'chosen group')} did not go to the writer.")
    return named[:MOST_CHOSEN]


def in_turns(lists: list[list[str]]) -> list[str]:
    longest = max(map(len, lists), default=0)
    return list(dict.fromkeys(names[n] for n in range(longest) for names in lists if n < len(names)))


def after_pick(run: Run) -> dict:
    run.state["picked"] = chosen(run, "pick")
    return compose(run)


# ---------------------------------------------------------------- the answer and its check


def compose(run: Run) -> dict:
    """One agent writes from the original findings of the picked groups."""
    groups = {g["id"]: g for g in run.book["groups"]}
    picked = [groups[k] for k in run.state["picked"] if k in groups]
    counts = {c["id"]: c["sessions"] for c in cards_of(run)}
    first = [k for g in picked for k in (g["typical"], g["contradiction"]) if k]
    order = [*first, *in_turns([g["ids"] for g in picked])]
    heads = sum(text.byte_size(group_line(g, counts[g["id"]], g["ids"][:40])) for g in picked)
    room = min(FETCH_BYTES, max(WRITER_BYTES - heads, FETCH_BYTES // 2))
    rows, left_out = findings.fetch(order, [slim(f) for f in run.confirmed], room)
    given = [k for k in dict.fromkeys(order) if k not in set(left_out)]
    shown = [(g, [k for k in g["ids"] if k in set(given)]) for g in picked]
    lines = "".join(group_line(g, counts[g["id"]], ids[:40]) for g, ids in shown if ids)
    run.state["pass"] += 1
    run.state["left_out"] = len(left_out)
    add_task(run, "answer", f"Groups\n{lines}\nFindings\n{rows}", ids=given)
    return issue(run, "answer", "Writing the answer.")


def group_line(group: dict, sessions: int, ids: list[str]) -> str:
    marks = [f"cost: {group['cost']}"] if group["cost"] else []
    marks += ["reversed later"] if group["reversed"] else []
    return " | ".join([group["id"], group["title"], *marks, counted(sessions, "session"), " ".join(ids)]) + "\n"


def check_answer(run: Run, batch: dict, result: dict) -> str | None:
    """Wrong numbers, size or many wrong quotes go back once. A few lines with a wrong quote are corrected alone, after the check."""
    if not result["answer"].strip():
        return "the answer is empty"
    if batch["tries"]:
        return None
    lines = [*result["answer"].split("\n"), *result["conclusions"]]
    foreign = sorted({k for line in lines for k in NUMBERS.findall(line)} - set(batch["ids"]))
    if foreign:
        return f"these numbers are not in the files: {', '.join(foreign[:10])}"
    faults = [f for line in lines for f in quoted_line(run, line)[1]]
    if len(faults) > MOST_WRONG_QUOTES:
        return f"these quotes are not the user's words in the cited findings: {'; '.join(faults[:5])}"
    excess = text.byte_size(result["answer"]) - answer_room(run)
    return f"the answer is {excess} bytes too long: cut at least {excess + MARGIN} bytes, the least important lines first" if excess > 0 else None


def quoted_line(run: Run, line: str) -> tuple[str, list[str]]:
    """Quote marks stay only around words that the user typed at a place the line cites."""
    index = {f["id"]: f for f in run.confirmed}
    cited = [index[k] for k in NUMBERS.findall(line) if k in index]
    faults: list[str] = []

    def judged(found: re.Match) -> str:
        quote = next((g for g in found.groups() if g is not None), None)
        if quote is None or any(f["speaker"] == "user" and holds(typed(run, f["s"], f["ref"]), quote) and holds(place_text(run, f), quote) for f in cited):
            return found[0]
        if not cited or not quote.strip() or any(holds(place_text(run, f), quote) or holds(f["what"], quote) for f in cited):
            return quote
        faults.append(f"\"{quote[:60]}\"")
        return REMOVED_QUOTE

    return CODE_OR_QUOTE.sub(judged, line), faults


def place_text(run: Run, finding: dict) -> str:
    batch = next(b for b in run.state["batches"] if b["id"] == finding["batch"])
    said = run.pieces(batch).get(finding["piece"], {}).get((finding["s"], finding["ref"]), [])
    return "\n".join(f"{text.SPEAKERS.get(role, 'TOOL OUTPUT')}: {body}" for role, body in said)


def statements(run: Run) -> dict[str, str]:
    """Every line of the chat answer and every conclusion that says something, by its number."""
    written = run.latest("answer")[-1]
    result = run.result(written)
    lines = {f"A{n}": line for n, line in enumerate(result["answer"].split("\n"), 1)}
    lines.update({f"C{n}": " ".join(line.split()) for n, line in enumerate(result["conclusions"], 1)})
    given = set(written["ids"])
    said = {n: quoted_line(run, only_given(line, given))[0] for n, line in lines.items() if line.strip()}
    return {n: line for n, line in said.items() if line.strip()}


def only_given(line: str, given: set[str]) -> str:
    """Without the numbers of findings that the writer did not get, and without group numbers, which nobody can look up. A line
    that loses its last number is checked as one."""
    def cited(match: re.Match) -> str:
        kept = [n for n in re.findall(r"[FG]\d+", match[1]) if n in given]
        return f"{match[0][: match[0].index('[')]}[{' '.join(kept)}]" if kept else ""

    return NUMBERS.sub(lambda m: m[0] if m[0] in given else "", NUMBER_LIST.sub(cited, line)).rstrip()


def is_heading(number: str, line: str) -> bool:
    """Only the labels that the task offers skip the check. Every other line of the answer is a statement."""
    return number.startswith("A") and line.strip("#*_: \t").casefold() in LABELS


def after_answer(run: Run) -> dict:
    if run.latest("answer")[-1]["status"] != "verified":
        return stuck(run, "The answer could not be written", "answer")
    approved = set(run.state.get("approved", []))
    open_ones = {n: line for n, line in statements(run).items() if not is_heading(n, line) and sha256(line) not in approved}
    misquoted = wrongly_quoted(run, open_ones)
    open_ones = {n: line for n, line in open_ones.items() if n not in misquoted}
    evidence = {n: checked_against(run, n, line) for n, line in open_ones.items() if NUMBERS.search(line)}
    items = [(n, body) for n, body in evidence.items() if text.byte_size(body) <= MOST_EVIDENCE]  # the others stay unchecked, so they are removed
    sheets = [sheet[k : k + CHECK_STATEMENTS] for sheet in sheets_of(items, CHECK_BYTES) for k in range(0, len(sheet), CHECK_STATEMENTS)]
    sheets = [s for s in [*sheets, *without_number(run, {n: line for n, line in open_ones.items() if n not in evidence})] if s]
    if not sheets:
        return correct(run, statements(run), misquoted)
    run.state["pass"] += 1
    add_sheets(run, "check", sheets)
    return issue(run, "check", f"Checking {counted(len(open_ones), 'statement')} against the original messages with {counted(len(sheets), 'reader')}.")


def wrongly_quoted(run: Run, lines: dict[str, str]) -> dict[str, str]:
    """Before the one correction, these lines need no check: the script already knows that they are wrong."""
    if run.state.get("rewritten"):
        return {}
    why = "the words that stood in quote marks are not the user's words in these messages. Copy the user's words exactly, or tell it without quote marks"
    return {n: why for n, line in lines.items() if REMOVED_QUOTE in line and NUMBERS.search(line)}


def without_number(run: Run, lines: dict[str, str]) -> list[list[tuple[str, str]]]:
    """Statements that name no finding are compared with the titles of all groups. Every page of titles must allow them."""
    if not lines:
        return []
    titles = [(c["id"], f"{c['id']} | {c['title']}\n") for c in by_weight(run)]
    pages = sheets_of(titles, CHECK_BYTES)
    seen = coverage(run)
    read = f"{counted(len(seen.full), 'session')} read in full, {len(seen.part)} in part, {len(seen.unread)} not read"
    head = f"\nThe statements above name no finding. {read}. Titles of what was found"
    sheets = []
    for number, page in enumerate(pages, 1):
        listed = [(n, f"\n===== statement {n} =====\n{line}\n") for n, line in lines.items()]
        last, body = listed[-1]
        sheets.append([*listed[:-1], (last, f"{body}{head}, page {number} of {len(pages)}:\n{''.join(line for _, line in page)}")])
    return sheets


def checked_against(run: Run, number: str, line: str) -> str:
    """One statement with the findings it names and the original message of each."""
    index = {f["id"]: f for f in run.confirmed}
    parts = [f"\n===== statement {number} =====\n{line}\n"]
    for key in dict.fromkeys(NUMBERS.findall(line)):
        found = index[key]
        parts.append(f"\n--- {key}: {finding_line(found, whole=True)}original message [{found['s']} {found['ref']}]\n{place_text(run, found)}\n")
    return "".join(parts)


def after_check(run: Run) -> dict:
    batches = run.latest("check")
    if any(b["status"] != "verified" for b in batches):
        return stuck(run, "The answer could not be checked", "check")
    said = statements(run)
    verdicts = [v for b in batches for v in run.result(b)["verdicts"]]
    refused = {v["n"]: v["why"] for v in verdicts if not v["supported"]}
    run.state.setdefault("approved", []).extend(sha256(said[n]) for n in dict.fromkeys(v["n"] for v in verdicts) if n not in refused)
    correctable = {n: why for n, why in refused.items() if NUMBERS.search(said[n])}
    return correct(run, said, {**correctable, **wrongly_quoted(run, said)})


def correct(run: Run, said: dict[str, str], correctable: dict[str, str]) -> dict:
    items = [(n, f"{checked_against(run, n, said[n])}\nNot supported because: {shortened(why, 600)}\n") for n, why in correctable.items()]
    items = [(n, body) for n, body in items if text.byte_size(body) <= MOST_EVIDENCE]  # the others stay unapproved, so they are removed
    if items and not run.state.get("rewritten"):
        run.state["rewritten"] = True
        return repair(run, items)
    return finish(run)


def repair(run: Run, items: list[tuple[str, str]]) -> dict:
    """Only the refused statements go back, each with the original messages and the reason."""
    run.state["pass"] += 1
    add_sheets(run, "repair", sheets_of(items, CHECK_BYTES))
    return issue(run, "repair", f"Correcting {counted(len(items), 'statement')} that the messages do not support.")


def after_repair(run: Run) -> dict:
    written = run.latest("answer")[-1]
    corrected = {c["n"]: c["line"].strip() for b in run.latest("repair") if b["status"] == "verified" for c in run.result(b)["lines"]}
    if not corrected:
        return finish(run)
    run.state["dropped"] = sum(not line for line in corrected.values())
    result = run.result(written)
    answer = [corrected.get(f"A{n}", line) for n, line in enumerate(result["answer"].split("\n"), 1)]
    conclusions = [corrected.get(f"C{n}", line) for n, line in enumerate(result["conclusions"], 1)]
    run.keep(f"results/{written['id']}.json", json.dumps({"answer": "\n".join(answer), "conclusions": conclusions}))
    return after_answer(run)


def check_repair(run: Run, batch: dict, result: dict) -> str | None:
    if sorted(c["n"] for c in result["lines"]) != sorted(batch["ids"]):
        return f"there must be one line for each of {', '.join(batch['ids'])}"
    said = statements(run)
    for corrected in result["lines"]:
        line, known = corrected["line"].strip(), set(NUMBERS.findall(said[corrected["n"]]))
        named = set(NUMBERS.findall(line))
        if "\n" in line or named - known or (line and not named):
            return f"{corrected['n']} must be one line with finding numbers of its statement, or empty"
    return None


def check_verdicts(run: Run, batch: dict, result: dict) -> str | None:
    judged = sorted(v["n"] for v in result["verdicts"])
    return None if judged == sorted(batch["ids"]) else f"there must be one verdict for each of {', '.join(batch['ids'])}"


def check_partition(run: Run, batch: dict, result: dict) -> str | None:
    """A few forgotten findings stand alone, so every finding is in exactly one group. More than a twentieth goes back."""
    grouped = [{**g, "typical": g["typical"] if g["typical"] in g["ids"] else ""} for g in result["groups"]]
    missing = forgotten(batch, result)
    alone = result["alone"] + (missing if len(missing) * 20 <= len(batch["ids"]) else [])
    fault = findings.partition_fault([*grouped, *({"ids": [k]} for k in alone)], batch["ids"])
    if not fault:
        return None
    named = [k for g in result["groups"] for k in g["ids"]] + result["alone"]
    repeated = [k for k in dict.fromkeys(named) if named.count(k) > 1]
    details = "".join(f"; {what}: {', '.join(keys[:20])}" for what, keys in (("missing", missing), ("more than once", repeated)) if keys)
    return fault + details


def check_join(run: Run, batch: dict, result: dict) -> str | None:
    """A card that nobody named stays as it is. One named both alone and in a group is in the group. So every finding stays
    in exactly one group, and only a card in two groups goes back."""
    named = [k for g in result["groups"] for k in g["ids"] if k in batch["ids"]]
    repeated = [k for k in dict.fromkeys(named) if named.count(k) > 1]
    return f"these cards are in more than one group: {', '.join(repeated[:20])}" if repeated else None


def check_choice(run: Run, batch: dict, result: dict) -> str | None:
    """A few mistyped numbers are ignored and a few too many are cut later. A choice that is mostly wrong or far too large goes back."""
    named = list(dict.fromkeys(result["groups"]))
    known = [k for k in named if k in batch["ids"]]
    if len(named) > MOST_CHOSEN * 3 // 2:
        return f"{len(named)} groups were chosen, at most {MOST_CHOSEN} are allowed"
    return None if len(known) * 2 > len(named) else "most of the chosen numbers are not in the files"


def stuck(run: Run, problem: str, repeat: str) -> dict:
    """The findings are kept. "Continue" repeats only the step that failed: the answer or its check."""
    if run.state.get("stuck") == "told":
        run.state["stuck"] = ""
        if repeat == "check":
            return after_answer(run)
        run.state.update(rewritten=False, dropped=0)
        return compose(run)
    run.state["stuck"] = "new"
    keep_findings_file(run, [])
    run.save()
    return {"run": str(run.folder), "stage": run.state["stage"], "do": "stop", "say": f"{problem}. The findings are in {run.folder}/findings.md. Say \"continue\" to repeat only this step."}


# ---------------------------------------------------------------- giving batches to readers


def add_batches(run: Run, stage: str, prefix: str, batches: list[text.Batch], **more) -> None:
    made = sum(b["id"].startswith(prefix) for b in run.state["batches"])
    run.state["batches"] += [batch_record(stage, f"{prefix}{n:02}", b.text, slices=b.slices, **more) for n, b in enumerate(batches, made + 1)]


def add_task(run: Run, stage: str, content: str, ids: list[str]) -> None:
    """A step after the reading: its text comes from checked findings, not from sessions."""
    name = f"{stage}{len(run.state['batches']) + 1}"
    run.state["batches"].append({**batch_record(stage, name, content), "ids": ids, "pass": run.state["pass"]})


def batch_record(stage: str, name: str, content: str, slices: list | None = None, depth: int = 0, extra: bool = False) -> dict:
    return {
        "id": name, "stage": stage, "pass": 0, "text": content, "slices": slices or [], "ids": [], "status": "planned",
        "attempt": 0, "tries": 0, "feedback": "", "depth": depth, "extra": extra, "taken": False,
    }


def issue(run: Run, stage: str, line: str) -> dict:
    """Gives out the planned batches of one stage. `handed_out` or `step` turns the result into the caller's next action."""
    run.state["stage"] = stage
    for batch in run.batches("planned"):
        if batch["stage"] == stage:
            prepare(run, batch)
    run.save()
    return {"run": str(run.folder), "stage": stage, "do": "read", "say": line}


def prepare(run: Run, batch: dict) -> None:
    """Freezes one attempt: its own files, their hashes and a marker that no other attempt shares."""
    batch["attempt"] += 1
    batch.update(status="issued", parent=run.state["parent"])
    if batch["stage"] == "read" and run.state["room"] is not None:
        run.state["room"] -= 1
    batch["marker"] = f"{run.state['id']}/{batch['id']}/{batch['attempt']}"
    folder = attempt_folder(run, batch)
    content = batch.pop("text", None)
    if content is not None:
        run.keep(f"texts/{batch['id']}.txt", content)
    entries = []
    for number, part in enumerate(text.parts(batch_text(run, batch)), 1):
        path = folder / f"part-{number}.txt"
        write(path, part)
        entries.append({"file": str(path), "lines": part.count("\n"), "sha256": sha256(part)})
    run.keep(manifest_name(batch), json.dumps({"parts": entries}))
    write(folder / "task.md", task_text(run, batch, entries))


def attempt_folder(run: Run, batch: dict) -> Path:
    return run.folder / "batches" / task_name(batch)


def task_name(batch: dict) -> str:
    return f"{batch['id']}.{batch['attempt']}"


def manifest_name(batch: dict) -> str:
    return f"batches/{task_name(batch)}/manifest.json"


def batch_text(run: Run, batch: dict) -> str:
    body = run.fetch(f"texts/{batch['id']}.txt")
    return text.with_piece_marks(body, batch["slices"]) if batch["stage"] in ("read", "small") else body


def task_text(run: Run, batch: dict, entries: list[dict]) -> str:
    files = "\n".join(f"{e['file']} ({e['lines']} lines)" for e in entries)
    task = TASKS[batch["stage"]].replace("ROOM", str(answer_room(run) - MARGIN)).replace("SESSIONS", str(len(coverage(run).full)))
    again = f"\n\nAn earlier attempt was refused: {batch['feedback']}. Avoid that." if batch["feedback"] else ""
    return (
        f"RECALL-ASSIGNMENT {batch['marker']}\n\nRead these files in full, in this order:\n{files}\n\n"
        f"Question about the past sessions: {json.dumps(run.state['question'], ensure_ascii=False)}\n\n{task}{again}"
    )


def handed_out(result: dict) -> dict:
    """What the main conversation does with the batches just given out: one workflow, or ordinary subagents."""
    if result.get("do") != "read":
        return result
    run = Run.load(result["run"])
    if run.state["workflow"]:
        return {**result, "do": "workflow", "scriptPath": str(swarm(run))}
    return {**result, "do": "agents", "agent": "essentials:recall-reader", "prompts": [plain_prompt(run, b) for b in run.batches("issued")]}


def swarm(run: Run) -> Path:
    """The workflow for everything the user agreed to so far. Its number makes calls from an older workflow void."""
    run.state["swarm"] += 1
    script = run.folder / f"swarm-{run.state['swarm']}.js"
    known = {
        "id": run.state["id"],
        "folder": str(run.folder),
        "swarm": run.state["swarm"],
        "steps": not run.state["small"],
        "command": shlex.join(["python3", str(Path(__file__).resolve()), "step", "--run", str(run.folder)]),
        "phases": PHASES,
        "schemas": SCHEMAS,
        "first": tasks(run),
    }
    template = (SCRIPTS / "recall-swarm.js").read_text(encoding="utf-8")
    write(script, template.replace("const RUN = {}", f"const RUN = {json.dumps(known)}", 1))
    run.save()
    return script


def tasks(run: Run) -> dict:
    return {"do": "read", "stage": run.state["stage"], "tasks": [task_name(b) for b in run.batches("issued")]}


def step(run: Run, number: str) -> dict:
    """One step inside a workflow. The same number always gets the same work, and control goes back to the main
    conversation when the part is done or something still has no proven end."""
    name = f"steps/{number}.json"
    if name in run.state["files"]:
        return json.loads(run.fetch(name))
    back = {"do": "hand back", "stage": run.state["stage"], "tasks": []}
    current, _, count = number.partition(".")
    made = sum(kept.startswith(f"steps/{current}.") for kept in run.state["files"])
    if int(current) != run.state["swarm"] or int(count) != made + 1:
        return back
    result = back if run.state["stage"] == "done" else checked(run, seen_attempts(run.batches("issued"), None), False, False)
    given = tasks(run) if result.get("do") == "read" else {**back, "stage": run.state["stage"]}
    run.keep(name, json.dumps(given))
    run.save()
    return given


def plain_prompt(run: Run, batch: dict) -> str:
    folder = attempt_folder(run, batch)
    write(folder / "schema.json", json.dumps(SCHEMAS[batch["stage"]]))
    return (
        f"RECALL-ASSIGNMENT {batch['marker']}\nRead {folder}/task.md and do that task. "
        f"Reply with one JSON object that fits {folder}/schema.json and nothing else."
    )


# ---------------------------------------------------------------- checking what readers returned


@dataclasses.dataclass(frozen=True)
class Outcome:
    state: str  # "verified", "failed", "limit", "not started" or "open": it may still finish
    problem: str = ""
    result: dict | None = None
    limited: bool = False


def advance(run: Run, options: argparse.Namespace) -> dict:
    run.state["parent"] = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    if options.without_workflow:
        run.state["workflow"] = False
    if run.state["stage"] == "done":
        return read_the_rest(run) if options.rest else released(run)
    issued = run.batches("issued")
    if options.rest and not issued and not run.batches("planned"):
        return read_the_rest(run)
    result = checked(run, seen_attempts(issued, options.workflow), workflow_ended(issued, options.workflow), options.stopped)
    if run.state.get("stuck") == "new":
        run.state["stuck"] = "told"
        run.save()
    return result


def checked(run: Run, seen: dict[str, list[gate.Attempt]], ended: bool, stopped: bool) -> dict:
    """Settles every batch that has an end, then says what comes next."""
    issued = run.batches("issued")
    with ThreadPoolExecutor(6) as pool:
        outcomes = list(pool.map(lambda b: judge(run, b, seen.get(b["marker"], []), ended, stopped), issued))
    looked_up = look_up(run, issued, outcomes)
    for batch, outcome in zip(issued, outcomes):
        settle(run, batch, outcome, looked_up.get(batch["id"], []))
    run.save()
    limited = any(o.limited for o in outcomes)
    return still_open(run, limited) if run.batches("issued") else next_step(run, limited and not stopped)


def seen_attempts(issued: list[dict], workflow: str | None) -> dict[str, list[gate.Attempt]]:
    seen: dict[str, list[gate.Attempt]] = {}
    for parent in {b["parent"] for b in issued}:
        if not re.fullmatch(r"[A-Za-z0-9-]+", parent):
            raise Stop("CLAUDE_CODE_SESSION_ID is not set, so no reader can be linked to its batch")
        seen.update(gate.attempts(parent, workflow))
    return seen


def workflow_ended(issued: list[dict], workflow: str | None) -> bool:
    return bool(workflow) and all(gate.workflow_over(parent, workflow) for parent in {b["parent"] for b in issued})


def judge(run: Run, batch: dict, found: list[gate.Attempt], workflow_ended: bool, stopped: bool) -> Outcome:
    """A result counts only from a reader that had this batch as its task, received every line and finished."""
    limited = any(a.state == "limit" for a in found)
    problem = "the reader stopped before it finished"
    for attempt in (a for a in found if a.state == "finished"):
        problem, result = examined(run, batch, attempt)
        if not problem:
            return Outcome("verified", result=result)
    may_finish = any(not a.over for a in found) if found else not workflow_ended
    if may_finish and not stopped:
        return Outcome("open", limited=limited)
    if not found:
        return Outcome("not started")
    return Outcome("limit", limited=True) if limited else Outcome("failed", problem)


def examined(run: Run, batch: dict, attempt: gate.Attempt) -> tuple[str | None, dict]:
    run.fetch(manifest_name(batch))
    if not gate.delivered(attempt, run.folder / manifest_name(batch)):
        return "the reader did not receive every line of its files", {}
    problem = misfit(SCHEMAS[batch["stage"]], attempt.result)
    if problem:
        return f"the result does not have the asked form: {problem}", {}
    result = masked(attempt.result)
    return CHECKS[batch["stage"]](run, batch, result), result


def masked(result: dict) -> dict:
    """A reader's own words go to other readers and to the user, so they are scrubbed like the sources."""
    found: list[str] = []
    each_string(result, lambda s: found.append(s) or s)
    clean = iter(text.mask(found))
    return each_string(result, lambda _: next(clean))


def each_string(value: object, change) -> object:
    if isinstance(value, str):
        return change(value)
    if isinstance(value, dict):
        return {name: each_string(v, change) for name, v in value.items()}
    return [each_string(v, change) for v in value] if isinstance(value, list) else value


def settle(run: Run, batch: dict, outcome: Outcome, looked_up: list[dict]) -> None:
    if outcome.state == "open":
        return
    if outcome.state == "verified":
        run.keep(f"results/{batch['id']}.json", json.dumps({**outcome.result, "output": looked_up}, ensure_ascii=False))
        batch["status"] = "verified"
        return
    if outcome.state != "failed" and batch["stage"] == "read" and run.state["room"] is not None:
        run.state["room"] += 1  # a reader that a limit stopped, or that never began, is not one of the readers agreed to
    if outcome.state == "failed":
        batch["tries"] += 1
        batch["feedback"] = outcome.problem
    exhausted = batch["tries"] >= TRIES.get(batch["stage"], OTHER_TRIES) or batch["attempt"] >= MAX_ATTEMPTS
    batch["status"] = "unread" if exhausted else "planned"


def still_open(run: Run, limited: bool) -> dict:
    """No second swarm while the first may still write: only a finished workflow or the caller's word ends the wait."""
    stage = run.state["stage"]
    done = sum(b["stage"] == stage for b in run.batches("verified"))
    left = len(run.batches("issued", "planned"))
    saved = f"{done} checked and saved, {left} left"
    if limited:
        return {"run": str(run.folder), "stage": stage, "do": "stop", "say": f"A usage limit stopped readers: {saved}. Claude Code may resume them by itself. Say \"continue\" later."}
    return {"run": str(run.folder), "stage": stage, "do": "wait", "say": f"Readers of this run have not ended: {saved}."}


def next_step(run: Run, limited: bool) -> dict:
    stage = run.state["stage"]
    pending = run.batches("planned")
    done = sum(b["stage"] == stage for b in run.batches("verified"))
    if limited:
        run.save()
        return {"run": str(run.folder), "stage": stage, "do": "stop", "say": f"A usage limit stopped the readers: {done} checked and saved, {len(pending)} left. Say \"continue\" later to read only those."}
    if pending and stage != "read":
        return issue(run, stage, f"{counted(len(pending), 'batch', 'batches')} not finished, reading again. {done} already checked.")
    return AFTER[stage](run)


def after_find(run: Run) -> dict:
    finders = [b for b in run.state["batches"] if b["stage"] == "find"]
    results = [run.result(b) for b in finders if b["status"] == "verified"]
    if not results:
        raise Stop(f"no finder returned a usable result; the state of the run is in {run.folder}")
    judged = best_verdicts(v for r in results for v in r["verdicts"])
    unseen = {s["key"] for b in finders if b["status"] != "verified" for s in b["slices"]}
    for key, meta in run.sessions.items():
        verdict = judged.get(key)
        if not verdict or (key in unseen and verdict["verdict"] == "no"):
            verdict = {"verdict": "doubtful", "score": DOUBT_SCORE, "why": "not judged, or only in part"}
        meta.update({name: verdict[name] for name in ("verdict", "score", "why")})
    return plan_reading(run)


def best_verdicts(verdicts) -> dict[str, dict]:
    """A session split between finders keeps its strongest verdict."""
    order = {"no": 0, "doubtful": 1, "relevant": 2}
    judged: dict[str, dict] = {}
    for verdict in sorted(verdicts, key=lambda v: (order[v["verdict"]], v["score"])):
        judged[verdict["s"]] = verdict
    return judged


def check_find(run: Run, batch: dict, result: dict) -> str | None:
    wanted = {s["key"] for s in batch["slices"]}
    judged = [v["s"] for v in result["verdicts"]]
    missing = sorted(wanted - set(judged))
    foreign = sorted(set(judged) - wanted)
    if missing:
        return f"no verdict for {', '.join(missing[:10])}"
    return f"verdicts for sessions that were not in the files: {', '.join(foreign[:10])}" if foreign else None


def check_small(run: Run, batch: dict, result: dict) -> str | None:
    if not result["answer"].strip():
        return "the answer is empty"
    size = text.byte_size(compact(result))
    if size > findings.READER_BYTES:
        return f"the result has {size} bytes, the limit is {findings.READER_BYTES}"
    faults = confirmed(run, result["answer"], run.given(batch))[1]
    first = batch["tries"] == 0  # later, a script removes what is unconfirmed or too long and says so
    return f"these citations or quotes do not match the text: {', '.join(faults[:10])}" if faults and first else None


def accepted(run: Run, batch: dict, result: dict) -> str | None:
    """What a reader recorded is checked piece by piece when it is taken over."""
    return None


CHECKS = {
    "find": check_find, "read": accepted, "group": check_partition, "join": check_join,
    "pick": check_choice, "answer": check_answer, "repair": check_repair, "check": check_verdicts, "small": check_small,
}


def short_id(run: Run, key: str) -> str:
    """The shortest prefix that names one session of this run: Codex ids of one minute share their first 8 characters."""
    wanted, others = run.sessions[key]["id"], [m["id"] for k, m in run.sessions.items() if k != key]
    return next((wanted[:n] for n in range(8, len(wanted)) if not any(o.startswith(wanted[:n]) for o in others)), wanted)


def turn_ended(batch: dict, key: str, ref: str) -> bool:
    """Tool output follows a message, so only the reader who got the end of that message may ask for it."""
    return any(part["key"] == key and ref in part["ended"] for part in batch["slices"])


def confirmed(run: Run, body: str, given: dict[tuple[str, str], str]) -> tuple[str, list[str]]:
    """The text without citations or quotes that the sources do not support, and what was wrong with it."""
    lines, faults, before = [], [], []
    for line in body.split("\n"):
        named = [(key, ref.strip()) for key, ref in CITATION.findall(line)]
        faults += [f"[{key} {ref}]" for key, ref in named if (key, ref) not in given]
        line = CITATION.sub(lambda m: m[0] if (m[1], m[2].strip()) in given else UNCONFIRMED, line)
        lines.append(CODE_OR_QUOTE.sub(lambda m: checked_quote(run, m, named, before, given, faults), line))
        before = named
    return "\n".join(lines), faults


def checked_quote(run: Run, found: re.Match, named: list, before: list, given: dict[tuple[str, str], str], faults: list[str]) -> str:
    """Quote marks stay only around the user's own words; words of others lose the marks, invented ones are removed."""
    quote = next((g for g in found.groups() if g is not None), None)
    support = [c for c in named or before if c in given]
    if quote is None or any(holds(typed(run, *c), quote) and holds(given[c], quote) for c in support):
        return found[0]
    if not named or not quote.strip() or any(holds(given[c], quote) for c in support):
        return quote
    faults.append(f"[{named[0][0]} {named[0][1]}] \"{quote[:60]}\"")
    return REMOVED_QUOTE


def typed(run: Run, key: str, ref: str) -> str:
    return "\n".join(PASTED.sub(" ", t["text"]) for t in run.turns(key) if t["ref"] == ref and t["role"] == "user")


def holds(said: str, quote: str) -> bool:
    """The pieces of the quote, as whole words and in their order."""
    pieces = [p for p in (flat(p).strip(" .,;:!?") for p in re.split(r"\.\.\.|…", quote)) if p]
    rest = flat(said)
    for piece in pieces:
        found = re.search(rf"(?<!\w){re.escape(piece)}(?!\w)", rest)
        if not found:
            return False
        rest = rest[found.end() :]
    return bool(pieces)


def flat(value: str) -> str:
    return re.sub(r"[\s*`_]+", " ", value.replace("’", "'").replace("‘", "'")).strip().lower()


def look_up(run: Run, batches: list[dict], outcomes: list[Outcome]) -> dict[str, list[dict]]:
    """Tool output only at a place that was in the reader's own text and has not changed since, masked, 20 KB for one reader."""
    asked = {b["id"]: [x for x in o.result["lookups"] if turn_ended(b, x["s"], x["ref"])] for b, o in zip(batches, outcomes) if o.result and b["stage"] == "read" and not b["depth"]}
    keys = {x["s"] for wanted in asked.values() for x in wanted}
    current = unchanged_sessions(run, [run.sessions[k] for k in sorted(keys)])
    return {name: tool_outputs(run, wanted, current) for name, wanted in asked.items()}


def tool_outputs(run: Run, wanted: list[dict], current: dict[str, sources.Session]) -> list[dict]:
    output, room = [], LOOKUP_BYTES
    for item in wanted:
        session = current.get(item["s"])
        raw = sources.tool_output(session.source, session.path, session.id, item["ref"]) if session else ""
        shown = text.mask([raw])[0].encode("utf-8")[:room].decode("utf-8", "ignore") if raw else "(no tool output there)"
        output.append({**item, "output": shown})
        room = max(0, room - text.byte_size(shown))
    return output


# ---------------------------------------------------------------- what the user gets


def finish(run: Run) -> dict:
    """Only statements that a second agent found supported are left."""
    approved = set(run.state.get("approved", []))
    said = statements(run)
    kept = {n: line for n, line in said.items() if is_heading(n, line) or sha256(line) in approved}
    removed = len(said) - len(kept) + run.state.get("dropped", 0)
    lines = without_empty_headings([(n, line) for n, line in kept.items() if n.startswith("A")])
    if not lines:
        return stuck(run, "No statement of the answer is supported by the sources", "answer")
    answer = fitted(run, lines, removed)
    if not answer:
        return stuck(run, "The answer has no line that fits the chat", "answer")
    return release(run, answer, [line for n, line in kept.items() if n.startswith("C")])


def without_empty_headings(lines: list[tuple[str, str]]) -> list[str]:
    heads = [is_heading(n, line) for n, line in lines] + [True]
    return [line for at, (_, line) in enumerate(lines) if not (heads[at] and heads[at + 1])]


def after_small(run: Run) -> dict:
    batch = run.latest("small")[-1]
    if batch["status"] != "verified":
        raise Stop(f"the reader failed ({batch['feedback']}); the state of the run is in {run.folder}")
    result = run.result(batch)
    checked, missing = recorded(run, batch, result)
    run.state["unrecorded"] += [[key, ref] for name in missing for key, ref in run.pieces(batch)[name]]
    fresh = [described_finding(run, batch, f) for f in [*checked.confirmed, *checked.unconfirmed]]
    run.keep_book(findings.number([], fresh), [])
    body, faults = confirmed(run, result["answer"], run.given(batch))
    answer = fitted(run, body.strip().split("\n"), len(faults))
    return release(run, answer or f"The answer did not fit the chat. The findings are in the file.\n\n{footer(run)}", [])


def release(run: Run, answer: str, conclusions: list[str]) -> dict:
    keep_findings_file(run, conclusions)
    run.keep("answer.md", text.mask([answer])[0] + "\n")
    run.keep("sessions.md", text.mask([session_list(run)])[0])
    run.state["stage"] = "done"
    run.save()
    return released(run)


def keep_findings_file(run: Run, conclusions: list[str]) -> None:
    book = run.book
    order = {c["id"]: n for n, c in enumerate(by_weight(run))} if book["groups"] else {}
    groups = sorted(book["groups"], key=lambda g: order[g["id"]])
    run.keep("findings.md", text.mask([findings.render_file(book["findings"], groups, conclusions, coverage_lines(run))])[0])


def released(run: Run) -> dict:
    waiting = run.batches("waiting")
    more = {"more": {"readers": len(waiting), "kb": sum(text.byte_size(b.get("text", "")) for b in waiting) // 1000}} if waiting else {}
    return {"run": str(run.folder), "stage": "done", **more, "answer": run.fetch("answer.md")}


def release_nothing_relevant(run: Run) -> dict:
    return release(run, f"No past session answers this. {counted(len(run.sessions), 'session')} searched.\n\n{footer(run)}", [])


def release_nothing_found(run: Run) -> dict:
    unsure = len(run.book["findings"])
    rest = f" {counted(unsure, 'finding')} could not be confirmed and {'stands' if unsure == 1 else 'stand'} in the file." if unsure else ""
    return release(run, f"The past sessions that were read do not answer this.{rest}\n\n{footer(run)}", [])


def answer_room(run: Run) -> int:
    legend = SMALL_LEGEND if run.state["small"] else 0
    return ANSWER_BYTES - text.byte_size(f"{footer(run)}{removal_note(run, 10)}") - legend - MARGIN


def fitted(run: Run, lines: list[str], removed: int) -> str:
    """The answer within its limit. Lines that do not fit are left out from the end, and the answer says so."""
    for kept in range(len(lines), 0, -1):
        if is_heading("A", lines[kept - 1]) or not lines[kept - 1].strip():
            continue
        left_out = sum(bool(line.strip()) for line in lines[kept:])
        note = f"\n(Shortened: the last {counted(left_out, 'line')} did not fit.)" if left_out else ""
        answer = finished_answer(run, "\n".join(lines[:kept]) + note, removed)
        if text.byte_size(answer) <= ANSWER_BYTES:
            return answer
    return ""


def finished_answer(run: Run, body: str, removed: int) -> str:
    keys = list(dict.fromkeys(key for key, _ in CITATION.findall(body)))
    cited = CITATION.sub(lambda m: f"[{short_id(run, m[1])} {m[2].strip()}]", body.strip())
    named = re.sub(r"\bs\d{3,}\b", lambda m: short_id(run, m[0]) if m[0] in run.sessions else m[0], cited)
    legend = f"Sessions cited: {', '.join(dated_name(run, k) for k in keys)}.\n" if keys else ""
    return f"{named}\n\n{legend}{footer(run, set(NUMBERS.findall(body)))}{removal_note(run, removed)}"


def removal_note(run: Run, removed: int) -> str:
    if not removed:
        return ""
    what = ("citation or quote", "citations or quotes") if run.state["small"] else ("statement", "statements")
    return f"\n{counted(removed, *what)} could not be confirmed and {'was' if removed == 1 else 'were'} removed."


def dated_name(run: Run, key: str) -> str:
    meta = run.sessions[key]
    days = meta["first"] if meta["first"] == meta["last"] else f"{meta['first']} to {meta['last']}"
    return f"{meta['source']} {short_id(run, key)} ({days})"


def footer(run: Run, cited: set[str] = frozenset()) -> str:
    limits = coverage_lines(run)
    more = [f"{counted(len(limits) - FOOTER_LINES, 'more limit')} in {run.folder}/findings.md, under Coverage."] if len(limits) > FOOTER_LINES else []
    return "\n".join([*limits[:FOOTER_LINES], *more, *findings_lines(run, cited)])


def findings_lines(run: Run, cited: set[str]) -> list[str]:
    unchecked = ["A script checked places and quotes. No second agent checked these statements."] if run.state["small"] else []
    if not run.book["findings"]:
        return [*unchecked, f"Details: {run.folder}/sessions.md"]
    groups, sure = run.book["groups"], len(run.confirmed)
    left_out = sum(not cited & set(g["ids"]) for g in groups)
    held = counted(sure, "finding") + (f" in {counted(len(groups), 'group')}, {left_out} of them not in this answer" if groups else "")
    unsure = len(run.book["findings"]) - sure
    return [*unchecked, f"{held}" + (f", and {unsure} unconfirmed" if unsure else "") + f": {run.folder}/findings.md"]


def coverage_lines(run: Run) -> list[str]:
    seen = coverage(run)
    ruled_out = sum(m["verdict"] == "no" for m in run.sessions.values())
    lines = [f"Read in full: {counted(len(seen.full), 'session')} of {len(run.sessions)} in scope, {ruled_out} ruled out by titles and typed messages. {tool_output_note(run)}"]
    for label, keys in (("Read in part", seen.part), ("Read, but not fully recorded", seen.unrecorded), ("Not read", seen.unread)):
        if keys:
            lines.append(f"{label}: {listed(run, keys)}.")
    lines += dict.fromkeys(run.state["faults"])
    if run.state.get("left_out"):
        lines.append(f"{counted(run.state['left_out'], 'finding')} of the chosen groups did not fit the text for the writer.")
    lines += [gap for gap in (gap_line(r) for r in run.state["reports"]) if gap]
    growing = [k for k in seen.full + seen.part if run.sessions[k]["last"] == run.state["started"][:10]]
    if growing:
        lines.append("Read up to: " + ", ".join(f"{short_id(run, k)} {run.sessions[k]['read_to']}" for k in growing[:3]) + ".")
    return lines


def tool_output_note(run: Run) -> str:
    places = sum(len(b["slices"]) for b in run.state["batches"] if b["extra"] and b["status"] == "verified")
    asked = f", except {counted(places, 'place')} of tool output that readers asked for" if places else ""
    return f"Tool output and subagent logs were left out{asked}."


@dataclasses.dataclass(frozen=True)
class Coverage:
    full: list[str]
    part: list[str]
    unrecorded: list[str]
    unread: list[str]


def coverage(run: Run) -> Coverage:
    """A session counts as read in full only when a reader got every slice of it and every piece was answered."""
    slices: dict[str, list[bool]] = {}
    unrecorded = {key for key, _ in run.state["unrecorded"]}
    for batch in run.state["batches"]:
        if batch["stage"] not in ("read", "small") or batch["extra"]:
            continue
        good = batch["status"] == "verified" or (batch["stage"] == "small" and batch["status"] == "issued")
        for part in batch["slices"]:
            if batch["depth"]:
                unrecorded |= set() if good else {part["key"]}
            else:
                slices.setdefault(part["key"], []).append(good)
    kept = [k for k, m in run.sessions.items() if m["verdict"] != "no"]
    read_whole = [k for k in kept if all(slices.get(k, [False]))]
    partly = [k for k in kept if any(slices.get(k, [])) and (k not in read_whole or run.sessions[k]["completeness"] == "partial")]
    missed = [k for k in kept if k in unrecorded and k in read_whole and k not in partly]
    full = [k for k in read_whole if k not in partly and k not in missed]
    return Coverage(full, partly, missed, [k for k in kept if not any(slices.get(k, []))])


def listed(run: Run, keys: list[str]) -> str:
    names = ", ".join(f"{run.sessions[k]['source']} {short_id(run, k)}" for k in keys[:5])
    return names + (f" and {len(keys) - 5} more" if len(keys) > 5 else "")


def gap_line(report: dict) -> str:
    skipped = {**report["skipped"], **({"without a time for each message": report["undated"]} if report["undated"] else {})}
    counts = ", ".join(f"{count} {reason}" for reason, count in skipped.items() if count and reason != "headless")
    copies = f"copies differ: {', '.join(i[:8] for i in report['conflicts'][:3])}" if report["conflicts"] else ""
    if report["status"] == "unavailable":
        return f"{report['source']}: not searched, {report['reason']}"
    details = "; ".join(filter(None, [report["reason"].rstrip("."), counts and f"skipped {counts}", copies]))
    return f"{report['source']}: {details}" if details else ""


def nothing_found(reports: list[dict], options: argparse.Namespace) -> str:
    looked = ", ".join(r["source"] for r in reports if r["status"] != "unavailable") or "no history"
    gaps = "\n".join(filter(None, (gap_line(r) for r in reports)))
    return text.mask([f"No past session is in this scope. Searched: {looked}.\n{gaps}".strip()])[0]


def session_list(run: Run) -> str:
    rows = [f"- {m['key']} {m['source']} {m['id']} | {m['first']} to {m['last']} | {m['verdict']} {m['score']} | read up to {m['read_to']} | {m['title'][:100]} | {m['why']}" for m in run.sessions.values()]
    checks = [f"- {b['id']}: {b['status']}, attempt {b['attempt']}" + (f", {b['feedback']}" if b["feedback"] else "") for b in run.state["batches"]]
    return "\n".join([f"# {run.state['question']}", "", "## Sessions", *rows, "", "## Batches", *checks]) + "\n"


def shown(run: Run, options: argparse.Namespace) -> dict:
    try:
        page = findings.show(run.book["findings"], run.book["groups"], options.ids, " ".join(options.topic), options.page)
    except ValueError as error:
        raise Stop(f"{error}. Give numbers such as F12, or --topic with words", 2) from error
    return {"run": str(run.folder), "answer": page}


def read_the_rest(run: Run) -> dict:
    waiting = run.batches("waiting")
    if not waiting and run.state["stage"] == "done":
        return released(run)
    if not waiting:
        raise Stop(f"nothing is left to read; the findings are in {run.folder}")
    for batch in waiting:
        batch["status"] = "planned"
    run.state.update(room=None, wave=2, approved=[], rewritten=False, stuck="")
    return issue(run, "read", f"Reading the rest with {counted(len(waiting), 'reader')}, ten at a time.")


AFTER = {
    "find": after_find, "read": after_read, "group": after_group, "join": after_join,
    "pick": after_pick, "answer": after_answer, "repair": after_repair, "check": after_check, "small": after_small,
}


# ---------------------------------------------------------------- command line


def counted(number: int, one: str, many: str | None = None) -> str:
    return f"{number} {one if number == 1 else many or one + 's'}"


def status(run: Run) -> dict:
    counts = {name: len(run.batches(name)) for name in ("verified", "issued", "planned", "waiting", "unread")}
    return {"run": str(run.folder), "stage": run.state["stage"], "batches": counts, "question": run.state["question"]}


def reader_count(value: str) -> int:
    if not value.isdigit() or int(value) < 1:
        raise argparse.ArgumentTypeError("use a number from 1 up")
    return int(value)


def step_number(value: str) -> str:
    if not re.fullmatch(r"[1-9]\d{0,3}\.[1-9]\d{0,3}", value):
        raise argparse.ArgumentTypeError("use the number of the workflow and of the step, such as 1.2")
    return value


def day(value: str) -> datetime:
    """A local day, or an exact time."""
    today = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
    named = {"today": today, "yesterday": datetime.combine(today.date() - timedelta(days=1), time()).astimezone()}
    if value in named:
        return named[value]
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone()
    except ValueError as error:
        raise argparse.ArgumentTypeError("use YYYY-MM-DD, an ISO time, today or yesterday") from error


def last_day(value: str) -> datetime:
    """The end of that day, so that a range includes its last day."""
    start_of = day(value)
    whole_day = value in ("today", "yesterday") or len(value) == 10
    return datetime.combine(start_of.date() + timedelta(days=1), time()).astimezone() if whole_day else start_of


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False)
    verbs = parser.add_subparsers(dest="verb", required=True)
    begin = verbs.add_parser("start", allow_abbrev=False)
    begin.add_argument("--project", default=os.getcwd(), metavar="DIR")
    begin.add_argument("--all-projects", action="store_true")
    begin.add_argument("--source", action="append", choices=sources.SOURCES)
    begin.add_argument("--since", type=day)
    begin.add_argument("--until", type=last_day)
    begin.add_argument("--id", action="append", default=[], metavar="SESSION")
    begin.add_argument("--exclude", action="append", default=[], metavar="SESSION")
    begin.add_argument("--command", action="append", default=[], type=lambda name: name.lstrip("/"))
    begin.add_argument("--all", action="store_true", help="read every session in scope, without finders")
    begin.add_argument("--small", action="store_true", help="one reader, 150 KB, the best matching sessions")
    begin.add_argument("--words", default="", help="more search words for --small")
    begin.add_argument("--cap", type=reader_count, default=READER_CAP, metavar="N", help="readers before the first answer")
    begin.add_argument("--without-workflow", action="store_true")
    begin.add_argument("question", nargs="+")
    following = verbs.add_parser("next", allow_abbrev=False)
    following.add_argument("--run", required=True)
    following.add_argument("--workflow", metavar="ID")
    following.add_argument("--without-workflow", action="store_true")
    following.add_argument("--stopped", action="store_true", help="the readers were stopped or nothing of this run still works")
    following.add_argument("--rest", action="store_true")
    inside = verbs.add_parser("step", allow_abbrev=False)
    inside.add_argument("--run", required=True)
    inside.add_argument("--number", required=True, type=step_number, metavar="SWARM.N")
    lookup = verbs.add_parser("show", allow_abbrev=False)
    lookup.add_argument("--run", required=True)
    lookup.add_argument("--topic", nargs="+", default=[], metavar="WORDS")
    lookup.add_argument("--page", type=reader_count, default=1, metavar="N")
    lookup.add_argument("ids", nargs="*", metavar="F12")
    verbs.add_parser("status", allow_abbrev=False).add_argument("--run", required=True)
    options = parser.parse_args()
    if options.verb == "start":
        options.question = " ".join(options.question).strip() or parser.error("the question is empty")
    if options.verb == "next" and options.workflow and not re.fullmatch(r"wf_[A-Za-z0-9-]+", options.workflow):
        parser.error("--workflow takes the run id that starts with wf_")
    return options


def perform(options: argparse.Namespace) -> dict:
    if options.verb == "start":
        return handed_out(start(options))
    with one_at_a_time(private_folder(Path(options.run))):
        run = Run.load(options.run)
        if options.verb in ("status", "show"):
            return status(run) if options.verb == "status" else shown(run, options)
        return step(run, options.number) if options.verb == "step" else handed_out(advance(run, options))


@contextmanager
def one_at_a_time(folder: Path):
    path = folder / "lock"
    refuse_link(path)
    with os.fdopen(os.open(path, os.O_RDWR | os.O_CREAT, 0o600), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def main() -> int:
    os.umask(0o077)
    options = arguments()
    try:
        step = perform(options)
    except text.MaskingFailed as error:
        print(f"recall-read: masking failed, so nothing was given to a reader: {error}", file=sys.stderr)
        return 4
    except Stop as error:
        print(f"recall-read: {error}", file=sys.stderr)
        return error.code
    answer = step.pop("answer", None)
    print(json.dumps(step, ensure_ascii=False))
    if answer is not None:
        print(answer.rstrip("\n"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
