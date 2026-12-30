"""Optional peer side of peer-chat-fresh.sh. Only the caller gets a resume line."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import peer_mail as mail  # noqa: E402
from peer_launch import RESUME_ID  # noqa: E402

adapter = runpy.run_path(str(HERE / "peer-chat.py"))
engine = adapter["engine"]
turn_state = runpy.run_path(str(HERE / "peer-chat-paste.py"))["turn_state"]
COMMAND = "/compact"
READY = "Reply READY and wait for peer mail. Do not start any task."


class Skip(Exception):
    pass


def registered(sid, pane, agent, argv):
    if agent == "codex":
        record = mail.recipe.Courier(sid, pane).registration()
        if record:
            return record["thread"], record["pid"]
        # An embedded resume without a prompt may have no SessionStart until its first turn.
        if "resume" in argv:
            args = argv[argv.index("resume") + 1 :]
            if args and re.fullmatch(r"[a-fA-F0-9-]{36}", args[0]):
                return args[0], None
    else:
        record = mail.recipe.read_json(mail.recipe.state_path(f"conversation-{pane}.json"))
        if record and record.get("session") == sid and mail.recipe.pid_alive(record.get("pid")):
            return record["conversation"], record["pid"]
    raise Skip("unregistered")


def identify(session, own, expected=None):
    window = os.environ.get("AGTERM_WINDOW_ID")
    node = engine.find_node(session, window)
    sid = node["id"]
    if sid != os.environ.get("AGTERM_SESSION_ID") or os.getenv("AGTERM_PANE_ID", own) != own:
        raise Skip("wrong-caller")
    if not node.get("hasSplit"):
        raise Skip("no-peer")
    role = adapter["other_pane"](adapter["pane_role"](node, own))
    pane = adapter["pane_id"](node, role)
    if expected and pane != expected:
        raise Skip("changed")
    harness = adapter["detect_harness"](node, role)
    if not harness or pane == own:
        raise Skip("unknown-peer")
    argv = adapter["pane_foreground"](node, role)
    agent, command = harness
    if Path(argv[0]).name != command:
        raise Skip("unknown-peer")
    if node.get("overlay") or role in (node.get("paneOverlays") or []):
        raise Skip("covered")
    if any(s.get("pendingMessages") for s in node["surfaces"] if s.get("paneID") == pane):
        raise Skip("pending-mail")
    conversation, pid = registered(sid, pane, agent, argv)
    if not RESUME_ID.fullmatch(conversation):
        raise Skip("unregistered")
    return dict(session=sid, pane=pane, agent=agent, command=command, conversation=conversation, pid=pid)


def codex_screen(screen, thread):
    # The command menu and the input can both begin with the prompt glyph.
    screen = re.sub(r"(?m)^[›»] /compact  +summarize [^\n]*\n(?=[›»] /compact\s*$)", "\n", screen)
    rows = screen.rstrip().splitlines()
    if len(rows) >= 3 and adapter["CODEX_SHORTCUT_ROW"].fullmatch(rows[-1]):
        if rows[-2].strip().endswith(thread) and rows[-2].startswith("  ") and " · " in rows[-2]:
            rows.insert(-2, "")
    return "\n".join(rows)


def transcript(agent, conversation):
    if agent == "claude":
        home = Path(os.getenv("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
        paths = list(home.glob(f"projects/*/{conversation}.jsonl"))
    else:
        home = Path(os.getenv("CODEX_HOME") or Path.home() / ".codex")
        paths = list(home.glob(f"sessions/*/*/*/rollout-*-{conversation}.jsonl"))
    if len(paths) != 1 or not paths[0].is_file():
        raise Skip("no-record")
    return paths[0]


def records(file):
    while line := file.readline():
        if not line.endswith(b"\n"):
            file.seek(-len(line), 1)
            return
        yield json.loads(line)


def needs_compaction(file, agent, conversation):
    active = False
    fresh_turn = False
    used = False
    for row in records(file):
        if agent == "claude":
            if row.get("sessionId", conversation) != conversation or row.get("isSidechain"):
                continue
            if row.get("type") == "system" and row.get("subtype") == "compact_boundary":
                used = False
            elif (
                row["type"] in ("user", "assistant") and not row.get("isMeta") and not row.get("isCompactSummary")
            ):
                used = True
            continue
        payload = row.get("payload") or {}
        if row["type"] == "session_meta" and payload["id"] != conversation:
            raise Skip("wrong-thread")
        if row["type"] == "compacted":
            used = False
        if row["type"] == "event_msg":
            kind = payload["type"]
            if kind == "task_started":
                active, fresh_turn = True, False
            elif kind == "item_completed" and payload["item"]["type"] == "UserMessage":
                parts = payload["item"].get("content", [])
                fresh_turn = len(parts) == 1 and parts[0].get("text") == READY
                used |= not fresh_turn
            elif kind == "user_message":
                used |= payload.get("message") != READY
            elif kind == "item_completed" and payload["item"]["type"] == "AgentMessage" and not fresh_turn:
                used = True
            elif kind in ("task_complete", "turn_aborted"):
                active = False
    if active:
        raise Skip("busy")
    return used


def confirm(file, agent, conversation, deadline):
    turn = compacted = completed = None
    while time.time() < deadline:
        for row in records(file):
            if agent == "claude":
                if (
                    row.get("type") == "system"
                    and row.get("subtype") == "compact_boundary"
                    and row.get("sessionId", conversation) == conversation
                    and not row.get("isSidechain")
                ):
                    return
                continue
            payload = row.get("payload") or {}
            if row["type"] == "compacted":
                compacted = payload.get("resume_metadata", {}).get("last_started_turn_id", turn)
            if row["type"] != "event_msg":
                continue
            kind = payload["type"]
            if kind == "task_started":
                if turn:
                    raise Skip("unconfirmed")
                turn = payload["turn_id"]
            elif kind == "item_completed":
                if payload["item"]["type"] != "ContextCompaction" or payload.get("thread_id") != conversation:
                    raise Skip("unconfirmed")
                completed = payload["turn_id"]
            elif kind == "task_complete":
                if turn and turn == compacted == completed == payload["turn_id"]:
                    return
                raise Skip("unconfirmed")
            elif kind == "turn_aborted":
                raise Skip("unconfirmed")
        time.sleep(0.5)
    raise Skip("timeout")


def claude_text(screen):
    if turn_state(screen, "claude") != "idle":
        raise Skip("busy")
    text = engine.claude_live_prompt_text(screen)
    if text is None:
        raise Skip("not-empty")
    return text


def probe_suggestion(session, profile, window, write):
    # At column two a suggestion disappears on input, a draft moves one cell to the right.
    write("x")
    time.sleep(0.25)
    try:
        text = claude_text(adapter["bound_text"](session, profile, window))
        if not text.startswith("x") or adapter["bound_cursor"](session, profile, window) != 3:
            raise Skip("check-input")
        write("\x7f")
    except (Skip, RuntimeError, OSError, subprocess.SubprocessError) as error:
        raise Skip("check-input") from error
    if text != "x":
        raise Skip("not-empty")
    time.sleep(0.25)


def prefix_is_ours(text, expected, cursor):
    return (
        text is not None
        and text.startswith(expected)
        and text != expected
        and "\n" not in text
        and expected.isascii()
        and expected.isprintable()
        and cursor == 2 + len(expected)
    )


def verify_line(session, profile, window, action, text, expected):
    if text and engine.composer_has_expected_tail(text, expected, expected):
        if action == "retry" and adapter["bound_cursor"](session, profile, window) <= 2:
            return "changed"
        return "match"
    if action != "typed" or not prefix_is_ours(text, expected, adapter["bound_cursor"](session, profile, window)):
        return "changed"
    adapter["bound_type"](session, profile, "\x7f" * len(expected), window)
    return "restored"


def caller(session, pane, action, expected=""):
    window = os.getenv("AGTERM_WINDOW_ID")
    profile = adapter["BoundProfile"]("", "claude", adapter["harness_command"]("claude"), "", "\n", pane)
    text = claude_text(sys.stdin.read())
    if action in ("typed", "retry"):
        return verify_line(session, profile, window, action, text, expected)
    if not text or re.fullmatch(r"\[⧉[^]]*\]", text):
        return "empty"
    if adapter["bound_cursor"](session, profile, window) != 2:
        return "not-empty"
    if action == "probe":
        probe_suggestion(
            session, profile, window, lambda value: adapter["bound_type"](session, profile, value, window)
        )
        return "empty"
    return "candidate:" + text


class Peer:
    def __init__(self, own, target):
        self.own = own
        self.target = target
        self.sid = target["session"]
        self.window = os.getenv("AGTERM_WINDOW_ID")
        self.agent = target["agent"]
        self.conversation = target["conversation"]
        self.profile = adapter["BoundProfile"]("", self.agent, target["command"], "", "\n", target["pane"])
        self.path = transcript(self.agent, self.conversation)

    def check_target(self):
        current = identify(self.sid, self.own, self.target["pane"])
        if self.target["pid"] is None:
            current["pid"] = None
        if self.target != current:
            raise Skip("changed")
        if self.agent == "claude" and mail.recipe.Waiter(self.sid, self.target["pane"]).busy():
            raise Skip("busy")

    def screen(self, typed_at=None):
        self.check_target()
        screen = adapter["bound_text"](self.sid, self.profile, self.window)
        if turn_state(screen, self.agent) != "idle":
            raise Skip("busy")
        if self.agent == "codex":
            screen = codex_screen(screen, self.conversation)
            footer = re.split(r"^[›»]", screen, flags=re.MULTILINE)[-1]
            ids = re.findall(r"\b[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}\b", footer)
            if (self.target["pid"] is None or ids) and self.conversation not in ids:
                raise Skip("unregistered")
        text = adapter["live_prompt_text"](self.profile, screen)
        cursor = adapter["bound_cursor"](self.sid, self.profile, self.window)
        if typed_at is not None:
            if self.agent == "claude" and prefix_is_ours(text, COMMAND, cursor):
                self.write("\x7f" * len(COMMAND), typed_at)
            if text != COMMAND or cursor != 2 + len(COMMAND):
                raise Skip("input-changed")
        elif cursor != 2 or text is None:
            raise Skip("not-empty")
        elif self.agent == "codex" and not engine.composer_is_empty(self.profile, text):
            raise Skip("not-empty")
        return text

    def write(self, text, stamp):
        self.check_target()
        if stamp != self.stamp():
            raise Skip("changed")
        adapter["bound_type"](self.sid, self.profile, text, self.window)

    def stamp(self):
        stat = self.path.stat()
        return [stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns]

    def wait_for_input(self, stamp):
        initial = self.screen()
        for _ in range(2 if self.agent == "claude" else 1):
            time.sleep(0.5)
            current = self.screen()
            if self.agent == "claude" and current != initial:
                raise Skip("not-empty")
        if self.agent == "claude" and initial:
            probe_suggestion(self.sid, self.profile, self.window, lambda text: self.write(text, stamp))

    def start(self):
        stamp = self.stamp()
        with self.path.open("rb") as file:
            needed = needs_compaction(file, self.agent, self.conversation)
            if file.tell() != stamp[2]:
                raise Skip("changing-record")
        if not needed:
            raise Skip("fresh")
        self.wait_for_input(stamp)
        self.write(COMMAND, stamp)
        time.sleep(1)
        try:
            self.screen(typed_at=stamp)
            self.write("\n", stamp)
        except (Skip, RuntimeError, OSError, subprocess.SubprocessError) as error:
            raise Skip("check-input") from error
        return dict(target=self.target, stamp=stamp)

    def finish(self, stamp, deadline):
        current = self.stamp()
        if current[:2] != stamp[:2] or current[2] < stamp[2]:
            raise Skip("changed")
        with self.path.open("rb") as file:
            file.seek(stamp[2])
            confirm(file, self.agent, self.conversation, deadline)
        while time.time() < deadline:
            try:
                self.screen()
                return "compacted"
            except Skip as error:
                if str(error) not in ("busy", "not-empty"):
                    raise
                time.sleep(0.5)
        raise Skip("timeout")


def run(session, own, phase, state="", deadline="0"):
    if phase == "pin":
        return json.dumps(identify(session, own))
    if not state.startswith("{"):
        return state
    data = json.loads(state)
    if phase == "start":
        return json.dumps(Peer(own, data).start())
    return Peer(own, data["target"]).finish(data["stamp"], int(deadline))


if __name__ == "__main__":
    try:
        handler = caller if sys.argv[3] in ("idle", "probe", "typed", "retry") else run
        print(handler(*sys.argv[1:]))
    except Skip as error:
        print(error)
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        print("unconfirmed")
