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

    def screen(self, typed=False):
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
        if typed:
            if text != COMMAND or cursor != 2 + len(COMMAND):
                raise Skip("input-changed")
        elif cursor != 2 or text is None or not engine.composer_is_empty(self.profile, text):
            raise Skip("not-empty")
        elif self.agent == "claude" and text:
            raise Skip("not-empty")

    def write(self, text, stamp):
        self.check_target()
        if stamp != self.stamp():
            raise Skip("changed")
        adapter["bound_type"](self.sid, self.profile, text, self.window)

    def stamp(self):
        stat = self.path.stat()
        return [stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns]

    def start(self):
        stamp = self.stamp()
        with self.path.open("rb") as file:
            needed = needs_compaction(file, self.agent, self.conversation)
            if file.tell() != stamp[2]:
                raise Skip("changing-record")
        if not needed:
            raise Skip("fresh")
        self.screen()
        time.sleep(0.5)
        self.screen()
        self.write(COMMAND, stamp)
        time.sleep(1)
        try:
            self.screen(typed=True)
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
        print(run(*sys.argv[1:]))
    except Skip as error:
        print(error)
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        print("unconfirmed")
