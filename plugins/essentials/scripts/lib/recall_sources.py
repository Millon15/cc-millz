"""Read local dialogue. Callers mask the returned text before display or storage."""

from __future__ import annotations

import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from collections import Counter, defaultdict
from contextlib import closing, contextmanager
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlsplit

try:
    from compression import zstd
except ImportError:
    zstd = None

SOURCES = ("claude", "codex", "opencode", "cursor", "antigravity")
BAD_DATA = (
    OSError,
    ValueError,
    TypeError,
    KeyError,
    AttributeError,
    OverflowError,
    RecursionError,
    EOFError,
    sqlite3.Error,
    subprocess.SubprocessError,
)
if zstd:
    BAD_DATA += (zstd.ZstdError,)


@dataclass(frozen=True)
class Scope:
    projects: frozenset[str] | None
    ids: frozenset[str] = frozenset()
    exclude_ids: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Turn:
    role: str
    text: str
    at: str | None
    ref: str
    command: str | None = None


@dataclass(frozen=True)
class Session:
    source: str
    id: str
    title: str
    projects: tuple[str, ...]
    turns: tuple[Turn, ...]
    completeness: str
    read_to: str
    path: str


@dataclass(frozen=True)
class SourceReport:
    source: str
    status: str
    reason: str
    sessions: int
    skipped: dict[str, int]
    conflicts: tuple[str, ...]


def root(source):
    home = Path.home()
    if source == "claude":
        return Path(os.getenv("CLAUDE_CONFIG_DIR") or home / ".claude") / "projects"
    if source == "codex":
        return Path(os.getenv("CODEX_HOME") or home / ".codex")
    if source == "opencode":
        return Path(os.getenv("XDG_DATA_HOME") or home / ".local/share") / "opencode/opencode.db"
    if source == "cursor":
        return home / ".cursor/projects"
    return home / ".gemini/antigravity-cli/conversation_summaries.db"


def regular(path):
    if not path.is_file() or path.is_symlink():
        return False
    return not any(p.is_symlink() and not system_alias(p) for p in path.parents)


def system_alias(path):
    return (
        sys.platform == "darwin"
        and str(path) in ("/tmp", "/var")
        and path.resolve() == Path("/private") / path.name
    )


def timestamp(value):
    if value is None:
        return None
    try:
        if isinstance(value, (float, int)):
            moment = datetime.fromtimestamp(value / 1000, timezone.utc)
        else:
            moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if moment.tzinfo:
            return moment.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    except BAD_DATA:
        pass
    return None


def content(value):
    if isinstance(value, str):
        return value
    if not isinstance(value, list):
        return ""
    return "\n".join(
        b["text"]
        for b in value
        if isinstance(b, dict)
        and b.get("type") in {"input_text", "output_text", "text"}
        and isinstance(b.get("text"), str)
    )


def turn(role, text, at, ref):
    if not text.strip():
        return None
    if role == "user" and text.lstrip().startswith("Chat from "):
        role = "peer"
    command = re.match(r"^/([\w:.-]+)(?:\s|$)", text) if role == "user" else None
    return Turn(role, text, timestamp(at), ref, command[1] if command else None)


class History:
    def __init__(self, source, scope):
        self.source = source
        self.scope = scope
        self.entries = {}
        self.skipped = Counter()
        self.conflicts = set()
        self.problems = set()

    def problem(self, reason):
        self.problems.add(reason)
        self.skipped[reason] += 1

    def wanted(self, sid):
        return (
            isinstance(sid, str)
            and sid
            and sid not in self.scope.exclude_ids
            and (not self.scope.ids or sid.startswith(tuple(self.scope.ids)))
        )

    def matches(self, projects):
        if self.scope.projects is None:
            return True
        if not projects or any(not isinstance(p, str) or not os.path.isabs(p) for p in projects):
            self.skipped["unknown project"] += 1
            return False
        return not self.scope.projects.isdisjoint(projects)

    def add(self, sid, title, projects, turns, last, path, partial=False):
        if not turns:
            self.skipped["no text"] += 1
            return
        roles = {t.role for t in turns}
        both = "agent" in roles and len(roles) > 1
        state = "partial" if partial else "whole" if both else "one-sided"
        entry = Session(
            self.source,
            sid,
            title if isinstance(title, str) else "",
            tuple(sorted(projects)),
            tuple(turns),
            state,
            last,
            str(path),
        )
        prior = self.entries.get(sid)
        if prior:
            self.skipped["duplicate"] += 1
            if replace(entry, path=prior.path) != prior:
                self.conflicts.add(sid)
                self.problems.add("conflicting copies")
            if len(prior.turns) >= len(turns):
                return
        self.entries[sid] = entry

    def result(self):
        status = "partial" if self.problems else "ok"
        reason = "Limited history: " + ", ".join(sorted(self.problems)) + "." if self.problems else ""
        report = SourceReport(
            self.source, status, reason, len(self.entries), dict(self.skipped), tuple(sorted(self.conflicts))
        )
        return report, list(self.entries.values())


@contextmanager
def stream(path):
    if path.suffix != ".zst":
        with path.open("rb") as lines:
            yield lines
        return
    if zstd:
        with zstd.open(path, "rb") as lines:
            yield lines
        return
    binary = shutil.which("zstd")
    if not binary or not os.path.isabs(binary) or Path(binary).parent.resolve() == Path.cwd().resolve():
        raise LookupError("no decoder")
    with subprocess.Popen(
        [binary, "-dcq", "--", str(path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
    ) as proc:
        try:
            yield proc.stdout
            if proc.stdout.peek(1) == b"" and proc.wait():
                raise ValueError("bad zstd stream")
        finally:
            if proc.poll() is None:
                proc.kill()


def user_text(row):
    item = row.get("attachment") or {}
    if row.get("type") == "attachment":
        if item.get("type") != "queued_command" or item.get("isMeta"):
            return ""
        text = content(item.get("prompt"))
    else:
        text = content(row["message"]["content"])
    origin = (item.get("origin") or row.get("origin") or {}).get("kind")
    if origin not in (None, "human", "peer"):
        return ""
    name = re.search(r"<command-name>/?([^<]+)</command-name>", text)
    if name and text.lstrip().startswith("<command-"):
        args = re.search(r"<command-args>(.*?)</command-args>", text, re.S)
        return "/" + name[1].strip() + (" " + args[1] if args and args[1] else "")
    if text.lstrip().startswith(
        (
            "Base directory for this skill",
            "<local-command-",
            "<bash-stdout>",
            "<bash-stderr>",
            "<system-reminder>",
            "<task-notification>",
            "<command-message>",
        )
    ):
        return ""
    return text


def claude_item(row, ref, tools):
    if any(row.get(k) for k in ("isMeta", "isCompactSummary", "isSidechain")):
        return None, ""
    kind = row.get("type")
    stamp = row.get("timestamp")
    if kind == "assistant":
        return turn("agent", content(row["message"]["content"]), stamp, ref), ""
    if kind not in ("user", "attachment"):
        return None, ""
    result = ""
    blocks = (row.get("message") or {}).get("content")
    if tools and isinstance(blocks, list):
        result = "\n".join(
            content(b.get("content"))
            for b in blocks
            if isinstance(b, dict) and b.get("type") == "tool_result"
        )
    attachment = row.get("attachment") or {}
    origin = attachment.get("origin") or row.get("origin") or {}
    role = "peer" if origin.get("kind") == "peer" else "user"
    return turn(role, user_text(row), stamp or attachment.get("timestamp"), ref), result


def codex_item(row, ref, tools):
    if row.get("type") != "response_item":
        return None, ""
    item = row["payload"]
    if tools and item.get("type") in ("function_call_output", "custom_tool_call_output"):
        return None, content(item.get("output"))
    if item.get("type") != "message" or item.get("role") not in ("user", "assistant"):
        return None, ""
    text = content(item["content"])
    if item["role"] == "user" and text.lstrip().startswith(
        (
            "<environment_context>",
            "# AGENTS.md instructions",
            "<user_instructions>",
            "<permissions instructions>",
            "<turn_aborted>",
            "<subagent_notification>",
            "<user_shell_command>",
            "<recommended_plugins>",
        )
    ):
        return None, ""
    role = "agent" if item["role"] == "assistant" else "user"
    return turn(role, text, row.get("timestamp"), ref), ""


def cursor_time(value):
    stamp = timestamp(value)
    if stamp:
        return stamp
    local = re.fullmatch(r"(.+) \((?:GMT|UTC)([+-])(\d{1,2})(?::(\d{2}))?\)", value)
    if not local:
        return None
    try:
        zone = local[2] + local[3].zfill(2) + (local[4] or "00")
        weekday, date = local[1].split(", ", 1)
        day = "%a" if len(weekday) == 3 else "%A"
        month = "%b" if len(date.split(" ", 1)[0]) == 3 else "%B"
        moment = datetime.strptime(local[1] + zone, f"{day}, {month} %d, %Y, %I:%M %p%z")
        return moment.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    except ValueError:
        return None


def cursor_item(row, ref, tools):
    if row.get("role") not in ("user", "assistant"):
        return None, ""
    role = "agent" if row["role"] == "assistant" else "user"
    text = content(row["message"]["content"])
    at = None
    if role == "user":
        stamp = re.match(r"\s*<timestamp>([^<]*)</timestamp>\s*", text)
        if stamp:
            at = cursor_time(stamp[1].strip())
            text = text[stamp.end() :]
        wrapped = re.fullmatch(r"\s*<user_query>(.*)</user_query>\s*", text, re.S)
        if wrapped:
            text = wrapped[1].strip("\r\n")
    return turn(role, text, at, ref), ""


PASTE = re.compile(r"<pasted_content\b[^>]*>(.*?)</pasted_content\b[^>]*>", re.S)


def split_pastes(message):
    """Keep the source line for every speaker when a prompt surrounds a pasted peer message."""
    if message.role != "user" or "<pasted_content" not in message.text:
        yield message
        return
    pos = 0
    human = []
    for match in PASTE.finditer(message.text):
        human.append(message.text[pos : match.start()])
        pos = match.end()
        if not match[1].lstrip().startswith("Chat from "):
            human.append(f"<pasted_content>{match[1]}</pasted_content>")
            continue
        if before := turn("user", "".join(human), message.at, message.ref):
            yield before
        human.clear()
        yield turn("peer", match[1], message.at, message.ref)
    human.append(message.text[pos:])
    if after := turn("user", "".join(human), message.at, message.ref):
        yield after


ITEMS = {"claude": claude_item, "codex": codex_item, "cursor": cursor_item}


def paths(base, source):
    if source == "codex":
        for folder in ("sessions", "archived_sessions"):
            for pattern in ("rollout-*.jsonl", "rollout-*.jsonl.zst"):
                yield from sorted((base / folder).rglob(pattern))
    elif source == "cursor":
        yield from sorted(base.glob("*/agent-transcripts/**/*.jsonl"))
    else:
        yield from sorted(base.glob("*/*.jsonl"))


def thread_names(base):
    path = base / "session_index.jsonl"
    names = {}
    if not regular(path):
        return names
    try:
        with path.open("rb") as lines:
            for line in lines:
                try:
                    row = json.loads(line)
                    names[row["id"]] = row["thread_name"]
                except BAD_DATA:
                    continue
    except OSError:
        pass
    return names


def cursor_projects(base):
    found = defaultdict(set)
    for path in (base.parent / "chats").glob("*/*/meta.json"):
        if not regular(path):
            continue
        try:
            cwd = json.loads(path.read_bytes()).get("cwd")
            if isinstance(cwd, str) and os.path.isabs(cwd):
                found[path.parent.name].add(cwd)
        except BAD_DATA:
            continue
    return found


@dataclass
class Transcript:
    sid: str
    title: str = ""
    custom: str = ""
    projects: set[str] = field(default_factory=set)
    turns: list[Turn] = field(default_factory=list)
    last: str = ""
    damaged: bool = False
    recognized: bool = False

    def observe(self, row, parse):
        kind = row.get("type")
        if parse is claude_item:
            if row.get("cwd") and isinstance(row["cwd"], str):
                self.projects.add(row["cwd"])
            self.recognized |= kind in ("session-owner", "file-history-snapshot", "cost-state")
            if kind == "custom-title":
                self.custom = row.get("customTitle") or self.custom
            if kind == "ai-title":
                self.title = row.get("aiTitle") or self.title
        self.recognized |= kind in ("user", "assistant", "response_item") or row.get("role") in (
            "user",
            "assistant",
        )
        message, _ = parse(row, self.last, False)
        if message:
            if parse is claude_item:
                self.turns.extend(split_pastes(message))
            else:
                self.turns.append(message)

    def finish(self, history, path):
        if not self.recognized and not self.turns:
            history.problem("unrecognized transcript")
            return
        if history.source == "claude" and not history.matches(self.projects):
            return
        if self.damaged:
            history.problem("malformed rows")
        history.add(
            self.sid, self.custom or self.title, self.projects, self.turns, self.last, path, self.damaged
        )


def identify(history, path, lines, metadata):
    doc = Transcript(path.stem)
    if history.source == "codex":
        header = json.loads(next(lines, b""))
        if header["type"] != "session_meta":
            raise ValueError("missing metadata")
        meta = header["payload"]
        doc.sid = meta["id"]
        if meta["source"] not in ("cli", "vscode"):
            history.skipped["headless"] += 1
            return None
        if meta.get("cwd"):
            doc.projects.add(meta["cwd"])
        doc.title = metadata.get(doc.sid) or meta.get("title", "")
    if not history.wanted(doc.sid):
        return None
    if history.source == "cursor":
        doc.projects = metadata.get(doc.sid, set())
        if len(doc.projects) != 1:
            history.skipped["no metadata"] += 1
            return None
    if history.source != "claude" and not history.matches(doc.projects):
        return None
    return doc


def read_file(history, path, lines, metadata):
    doc = identify(history, path, lines, metadata)
    if not doc:
        return
    parse = ITEMS[history.source]
    for n, line in enumerate(lines, 2 if history.source == "codex" else 1):
        if not line.endswith(b"\n"):
            break
        doc.last = f"L{n}"
        try:
            row = json.loads(line)
            if parse is claude_item and str(row.get("entrypoint")).startswith("sdk"):
                history.skipped["headless"] += 1
                return
            doc.observe(row, parse)
        except BAD_DATA:
            doc.damaged = True
    doc.finish(history, path)


def outside_project(lines, projects):
    """Discard unrelated large files before decoding tool output. Confirm scope again on parsed rows."""
    if projects is None:
        return False
    field = re.compile(rb'"cwd"\s*:\s*("(?:[^"\\]|\\.)*")')
    seen = set()
    for line in lines:
        for match in field.finditer(line):
            raw = match[1]
            if raw not in seen:
                if json.loads(raw) in projects:
                    lines.seek(0)
                    return False
                seen.add(raw)
    lines.seek(0)
    return bool(seen)


def read_files(history, base):
    meta = {}
    if history.source == "cursor":
        meta = cursor_projects(base)
    if history.source == "codex":
        meta = thread_names(base)
    for path in paths(base, history.source):
        if not regular(path):
            history.problem("unsafe file")
            continue
        if history.source == "claude" and not history.wanted(path.stem):
            continue
        try:
            with stream(path) as lines:
                if history.source == "claude" and path.stat().st_size > 1_000_000:
                    if outside_project(lines, history.scope.projects):
                        continue
                read_file(history, path, lines, meta)
        except BAD_DATA:
            history.problem("unreadable transcript")
        except LookupError:
            history.problem("no decoder")


def database(path):
    if not regular(path):
        raise ValueError("unsafe database")
    uri = path.as_uri() + "?mode=ro"
    for suffix in ("-wal", "-shm", "-journal"):
        if Path(str(path) + suffix).is_symlink():
            raise ValueError("unsafe database sidecar")
    # A closed WAL database with no sidecars otherwise needs write access to create them.
    if not Path(str(path) + "-wal").exists() and not Path(str(path) + "-journal").exists():
        with path.open("rb") as handle:
            if handle.read(20)[18:20] == b"\x02\x02":
                uri += "&immutable=1"
    return sqlite3.connect(uri, uri=True, timeout=0.2)


INJECTED = re.compile(
    r"<(system-reminder|ultrawork-mode|skill-instruction|command-instruction)>.*?</\1>", re.S
)


def opencode_items(conn, sid, tools=False):
    rows = conn.execute(
        """
        SELECT m.id, m.time_created, m.data, p.data
        FROM message m JOIN part p ON p.message_id=m.id AND p.session_id=m.session_id
        WHERE m.session_id=? AND (? OR json_extract(p.data, '$.type') = 'text')
        ORDER BY m.time_created, m.id, p.time_created, p.id
    """,
        (sid, int(tools)),
    )
    for mid, at, message, data in rows:
        part = json.loads(data)
        if part.get("synthetic") or part.get("ignored"):
            continue
        if tools and part["type"] == "tool":
            yield None, content((part.get("state") or {}).get("output"))
        if part["type"] != "text":
            continue
        role = json.loads(message)["role"]
        if role in ("user", "assistant"):
            text = part["text"]
            if role == "user" and INJECTED.search(text):
                text = INJECTED.sub("", text).strip()
            yield turn("agent" if role == "assistant" else "user", text, at, "msg:" + mid), ""


def read_opencode(history, conn, path):
    for sid, cwd, title, parent in conn.execute(
        "SELECT id,directory,title,parent_id FROM session ORDER BY id"
    ):
        if parent:
            history.skipped["headless"] += 1
            continue
        projects = {cwd} if cwd else set()
        if not history.wanted(sid) or not history.matches(projects):
            continue
        turns = []
        try:
            for item, _ in opencode_items(conn, sid):
                if not item:
                    continue
                if turns and turns[-1].ref == item.ref:
                    item = replace(item, text=turns.pop().text + "\n" + item.text)
                turns.append(item)
        except BAD_DATA:
            history.problem("unreadable session")
            continue
        history.add(sid, title, projects, turns, turns[-1].ref if turns else "", path)


def workspaces(value):
    projects = set()
    for item in json.loads(value or "[]"):
        uri = urlsplit(item)
        if uri.scheme == "file" and uri.netloc in ("", "localhost"):
            projects.add(unquote(uri.path))
        elif os.path.isabs(item):
            projects.add(item)
    return projects


def read_antigravity(history, conn, path):
    history.problems.add("index excerpts only")
    rows = conn.execute("""
        SELECT conversation_id,title,workspace_uris,parent_conversation_id
        FROM conversation_summaries ORDER BY conversation_id
    """)
    for sid, title, uris, parent in rows:
        if parent or not history.wanted(sid):
            continue
        try:
            projects = workspaces(uris)
        except BAD_DATA:
            projects = set()
        if not history.matches(projects):
            continue
        turns = []
        chunks = conn.execute(
            """
            SELECT chunk_index,user_body,agent_body FROM conversations_fts
            WHERE conversation_id=? ORDER BY chunk_index
        """,
            (sid,),
        )
        for index, user, agent in chunks:
            for role, body in (("user", user), ("agent", agent)):
                if isinstance(body, str) and body.strip():
                    turns.append(turn(role, body, None, f"chunk:{index}:{role}"))
        history.add(sid, title, projects, turns, turns[-1].ref if turns else "", path, True)


def load(source: str, scope: Scope) -> tuple[SourceReport, list[Session]]:
    if source not in SOURCES:
        raise ValueError("unknown history")
    history = History(source, scope)
    try:
        path = root(source).absolute()
        if source in ITEMS:
            if not path.is_dir() or path.is_symlink():
                raise ValueError("missing history")
            if source == "codex" and not any(
                (path / name).is_dir() for name in ("sessions", "archived_sessions")
            ):
                raise ValueError("missing rollout directories")
            read_files(history, path)
        else:
            with closing(database(path)) as conn:
                conn.execute("BEGIN")
                reader = read_opencode if source == "opencode" else read_antigravity
                reader(history, conn, path)
    except BAD_DATA:
        if not history.entries:
            return SourceReport(
                source,
                "unavailable",
                "Missing, unreadable or unsupported history.",
                0,
                dict(history.skipped),
                (),
            ), []
        history.problem("incomplete history")
    return history.result()


def between(items, ref):
    found = False
    results = []
    for message, result in items:
        if message:
            if found and message.ref != ref:
                break
            found = message.ref == ref
        if found and result:
            results.append(result)
    return "\n".join(results)


def tool_output(source: str, path: str, session_id: str, ref: str) -> str:
    if source not in ("claude", "codex", "opencode"):
        return ""
    try:
        file = Path(path)
        base = root(source).absolute()
        if not regular(file) or ".." in file.parts:
            return ""
        if source == "opencode":
            if file != base:
                return ""
            with closing(database(file)) as conn:
                return between(opencode_items(conn, session_id, True), ref)
        relative = file.relative_to(base)
        if source == "claude" and (len(relative.parts) != 2 or file.name != session_id + ".jsonl"):
            return ""
        if source == "codex" and (
            relative.parts[0] not in ("sessions", "archived_sessions")
            or not file.name.startswith("rollout-")
            or not file.name.endswith((".jsonl", ".jsonl.zst"))
        ):
            return ""
        with stream(file) as lines:
            if source == "codex":
                meta = json.loads(next(lines, b""))
                if meta["type"] != "session_meta" or meta["payload"]["id"] != session_id:
                    return ""
            parse = ITEMS[source]
            rows = enumerate(lines, 2 if source == "codex" else 1)
            return between(
                (parse(json.loads(line), f"L{n}", True) for n, line in rows if line.endswith(b"\n")), ref
            )
    except BAD_DATA + (LookupError,):
        return ""
