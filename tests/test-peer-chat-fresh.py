"""Run the detached build watcher's foreground path with isolated logs and a fake terminal."""

from __future__ import annotations

import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "plugins" / "peer-chat" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import peer_fresh as fresh  # noqa: E402

THREAD = "11111111-2222-3333-4444-555555555555"
CALLER = "caller"
RESUME = "/peer-chat:build /tmp/design.md --slug build"
START = {"type": "event_msg", "payload": {"type": "task_started", "turn_id": "t"}}
COMPACT = {"type": "compacted", "payload": {"message": "", "resume_metadata": {"last_started_turn_id": "t"}}}
ITEM = {
    "type": "event_msg",
    "payload": {
        "type": "item_completed",
        "item": {"type": "ContextCompaction"},
        "turn_id": "t",
        "thread_id": THREAD,
    },
}
END = {"type": "event_msg", "payload": {"type": "task_complete", "turn_id": "t"}}
BOUNDARY = {"type": "system", "subtype": "compact_boundary", "sessionId": THREAD}


def lines(*rows):
    return "".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows)


def turn(text):
    return lines(
        START,
        {
            "type": "event_msg",
            "payload": {
                "type": "item_completed",
                "turn_id": "t",
                "item": {"type": "UserMessage", "content": [{"type": "text", "text": text}]},
            },
        },
        END,
    )


class Evidence(unittest.TestCase):
    def check_codex(self, *rows):
        fresh.confirm(io.BytesIO(lines(*rows).encode()), "codex", THREAD, time.time() + 2)

    def test_manual_turn(self):
        self.check_codex(START, COMPACT, ITEM, END)

    def test_incomplete_wrong_or_automatic_turn_cannot_prove_manual_compaction(self):
        for rows in [
            (START, END),
            (START, COMPACT, END),
            (START, ITEM, END),
            (START, COMPACT, ITEM, dict(END, payload=dict(END["payload"], turn_id="another"))),
            (START, COMPACT, dict(ITEM, payload=dict(ITEM["payload"], thread_id="wrong")), END),
            (START, COMPACT, dict(ITEM, payload=dict(ITEM["payload"], item={"type": "AgentMessage"})), ITEM, END),
            (START, {"type": "response_item", "payload": {"text": lines(COMPACT)}}, ITEM, END),
        ]:
            with self.subTest(rows=rows), self.assertRaises(fresh.Skip):
                self.check_codex(*rows)

    def test_resumed_codex_screens_with_both_prompt_rows(self):
        peer = fresh.adapter["BoundProfile"]("left", "codex", "codex", "", "\n", "P")
        status = f"  GPT high · 872K window · Reply READY · {THREAD}"
        menu = "› /compact  summarize conversation to prevent hitting the context limit"
        for text, expected in [
            (
                "› Ask Codex to do anything\n" + status + "\n  ← for agents · ? for shortcuts",
                "Ask Codex to do anything",
            ),
            (menu + "\n› /compact\n" + status, "/compact"),
            (menu + "\n› /compact my words\n" + status, None),
        ]:
            with self.subTest(text=text):
                self.assertEqual(
                    expected, fresh.adapter["live_prompt_text"](peer, fresh.codex_screen(text, THREAD))
                )

    def test_complete_lines_only(self):
        data = io.BytesIO(lines(START, COMPACT).encode()[:-1])
        self.assertEqual([START], list(fresh.records(data)))
        self.assertEqual(len(lines(START)), data.tell())

    def test_ready_and_just_compacted_threads_are_fresh(self):
        for data in ["", turn(fresh.READY), turn("work") + lines(START, COMPACT, ITEM, END)]:
            self.assertFalse(fresh.needs_compaction(io.BytesIO(data.encode()), "codex", THREAD))
        self.assertTrue(
            fresh.needs_compaction(io.BytesIO((turn("work") + turn(fresh.READY)).encode()), "codex", THREAD)
        )


FAKE = r"""
import json, os, sys
from pathlib import Path

a = sys.argv[1:]
def arg(key):
    return a[a.index(key)+1]

assert arg("--socket") == "stub socket"
mode = os.environ["SCENARIO"]
agent = os.environ["PEER"]
sid = "S"
thread = os.environ["THREAD"]
typed = Path("typed").exists()
sent = Path("sent").exists()
if a[0] == "tree":
    assert arg("--window") == "W"
    pid = "changed" if mode == "replaced" and typed else "P"
    roles = ["right","left"] if mode == "swapped" else ["left","right"]
    node = dict(id=sid, hasSplit=mode!="alone",
        foreground=["claude"], splitForeground=[agent],
        surfaces=[dict(kind=roles[0],paneID="L"),dict(kind=roles[1],paneID=pid)])
    if mode == "swapped":
        node.update(foreground=[agent], splitForeground=["claude"])
    if mode == "resume":
        node["splitForeground"]=["codex","--no-daemon","resume",thread]
    if mode == "overlay": node["paneOverlays"]=["right"]
    if mode == "pending": node["surfaces"][1]["pendingMessages"]=1
    if mode == "unknown": node["splitForeground"]=["vim","codex"]
    print(json.dumps({"result":{"tree":[node]}}))
    sys.exit(0)
assert arg("--target") == sid
peer = arg("--pane-id") == "P"
if peer: assert arg("--window") == "W"
if a[:2] == ["surface","cursor"]:
    if mode == "no-cursor": sys.exit(1)
    print(10 if typed and not sent else 2)
elif a[:2] == ["session","text"]:
    if not peer: print("❯ ")
    elif mode == "dialog": print("› 1. Review hooks\n  2. Trust all and continue")
    elif mode == "draft": print("› half a draft\n\n  ? for shortcuts")
    elif mode == "spinner": print("• Working (14s • esc to interrupt)\n\n› Ask Codex to do anything")
    elif mode == "claude-draft": print("❯ keep my draft\n────────────────")
    elif mode == "claude-dialog": print("❯ 1. Approve\n  2. Exit")
    elif mode == "changed-input" and typed: print("› /compact my draft")
    elif agent == "claude": print("❯ "+("/compact" if typed and not sent else "")+"\n────────────────")
    else:
        if typed and not sent:
            print("› /compact  summarize conversation to prevent hitting the context limit\n\n› /compact")
        else: print("› Ask Codex to do anything")
        print("\n  GPT high · Context 10% used · " + thread)
elif a[:2] == ["session","type"]:
    v=sys.stdin.read() if "--stdin" in a else a[6]
    with open("writes","a") as f:
        print(json.dumps([arg("--pane-id"),v]),file=f)
    if peer and v=="/compact":
        Path("typed").touch()
        if mode=="changed-log":
            with open(os.environ["LOGFILE"],"a") as f: print('{"type":"other"}',file=f)
    elif peer and v=="\n":
        Path("sent").touch()
        if mode=="failed-return": sys.exit(1)
    elif not peer and v=="\n":
        with open("caller-home/projects/p/caller.jsonl","a") as f:
            print('{"type":"system","subtype":"compact_boundary"}',file=f)
        if sent and mode!="timeout":
            with open(os.environ["LOGFILE"],"a") as f: f.write(Path("new-events").read_text())
    print("ok")
else: raise RuntimeError(a)
"""

# Only the test process uses this private directory. The installed reader always uses the OS account.
PYTHON = r"""
import runpy,sys,os
sys.argv=sys.argv[2:]
sys.path.insert(0,os.path.dirname(sys.argv[0]))
import peer_mail
peer_mail.recipe.STATE_DIR=os.path.abspath("mail")
if sys.argv[3]=="finish":
    with open("deadline","w") as log:
        log.write(sys.argv[-1])
runpy.run_path(sys.argv[0],run_name="__main__")
"""


class Watch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.claude = self.root / "caller-home/projects/p"
        self.claude.mkdir(parents=True)
        (self.claude / "caller.jsonl").touch()
        self.rollout = self.root / "sessions/2026/12/30" / f"rollout-2026-12-30T00-00-00-{THREAD}.jsonl"
        self.rollout.parent.mkdir(parents=True)
        (self.root / "mail").mkdir()
        for name, body in [("agtermctl", FAKE), ("python3", PYTHON), ("sleep", "")]:
            path = self.root / name
            path.write_text(f"#!{sys.executable}\n{body}")
            path.chmod(0o755)

    def run_watch(self, mode, agent="codex", peer=True):
        reg = dict(session="S", pid=os.getpid(), conversation=THREAD, thread=THREAD)
        path = self.root / "mail" / ("codex-P.json" if agent == "codex" else "conversation-P.json")
        if mode not in ("resume", "missing"):
            path.write_text(json.dumps(reg))
        if agent == "codex":
            transcript = self.rollout
            old = turn(fresh.READY if mode == "fresh" else "please review")
            transcript.write_text(old + (lines(START) if mode == "busy" else ""))
            new = lines(START, COMPACT, ITEM, END)
        else:
            transcript = self.claude / f"{THREAD}.jsonl"
            transcript.write_text(lines(BOUNDARY, {"type": "assistant", "sessionId": THREAD}))
            new = lines(BOUNDARY)
            if mode == "busy":
                (self.root / "mail/claude-P.busy").touch()
        (self.root / "new-events").write_text(new)
        env = dict(
            PATH=f"{self.root}:{os.environ['PATH']}",
            HOME=str(self.root),
            TMPDIR=str(self.root),
            AGTERM_SESSION_ID="S",
            AGTERM_PANE_ID="L",
            AGTERM_WINDOW_ID="W",
            AGTERM_SOCKET="stub socket",
            CLAUDE_CONFIG_DIR=str(self.root / "caller-home"),
            CLAUDE_CODE_SESSION_ID=CALLER,
            CODEX_HOME=str(self.root),
            PEER_CHAT_FRESH_TIMEOUT="1800",
            PEER=agent,
            SCENARIO=mode,
            THREAD=THREAD,
            LOGFILE=str(transcript),
            PYTHONDONTWRITEBYTECODE="1",
        )
        args = [
            "bash",
            str(SCRIPTS / "peer-chat-fresh.sh"),
            "--foreground",
            "--focus",
            "focus",
            "--resume",
            RESUME,
        ]
        if mode == "timeout":
            env["PEER_CHAT_FRESH_PEER_TIMEOUT"] = "2"
        if mode == "detach":
            args.remove("--foreground")
        result = subprocess.run(
            args + (["--peer"] if peer else []), cwd=self.root, env=env, capture_output=True, text=True, timeout=25
        )
        log_path = self.root / "peer-chat-fresh.caller.log"
        if mode == "detach":
            self.assertEqual("armed", json.loads(result.stdout)["state"])
            until = time.monotonic() + 20
            while time.monotonic() < until:
                if log_path.exists() and "typed resume line" in log_path.read_text():
                    break
                time.sleep(0.05)
        log = log_path.read_text()
        self.assertEqual(0, result.returncode, (log, result.stderr))
        return [json.loads(line) for line in (self.root / "writes").read_text().splitlines()]

    def check(self, mode, status, agent="codex", writes=()):
        result = self.run_watch(mode, agent)
        self.assertEqual(
            [["P", v] for v in writes]
            + [["L", "/compact focus"], ["L", "\n"], ["L", RESUME + " --peer-status " + status], ["L", "\n"]],
            result,
        )

    def test_codex_resume_without_first_prompt(self):
        self.check("resume", "compacted", writes=("/compact", "\n"))

    def test_detached_watcher_keeps_pin_and_flag(self):
        self.check("detach", "compacted", writes=("/compact", "\n"))

    def test_swapped_roles(self):
        self.check("swapped", "compacted", writes=("/compact", "\n"))

    def test_claude_peer(self):
        self.check("ok", "compacted", "claude", ("/compact", "\n"))

    def test_no_peer(self):
        self.check("alone", "no-peer")

    def test_without_flag(self):
        self.assertEqual(
            [["L", "/compact focus"], ["L", "\n"], ["L", RESUME], ["L", "\n"]], self.run_watch("alone", peer=False)
        )

    def test_missing_registration(self):
        self.check("missing", "unregistered")

    def test_fresh_peer(self):
        self.check("fresh", "fresh")

    def test_busy_rollout(self):
        self.check("busy", "busy")

    def test_claude_busy(self):
        self.check("busy", "busy", "claude")

    def test_draft(self):
        self.check("draft", "not-empty")

    def test_dialog(self):
        self.check("dialog", "busy")

    def test_working_with_placeholder(self):
        self.check("spinner", "busy")

    def test_replaced_before_return(self):
        self.check("replaced", "check-input", writes=("/compact",))

    def test_draft_before_return(self):
        self.check("changed-input", "check-input", writes=("/compact",))

    def test_new_turn_before_return(self):
        self.check("changed-log", "check-input", writes=("/compact",))

    def test_peer_budget_starts_at_caller_boundary(self):
        epoch = int(time.time()) + 60
        clock = self.root / "date"
        clock.write_text(
            f"#!/bin/sh\nif test -s caller-home/projects/p/caller.jsonl; then echo {epoch + 90}; else echo {epoch}; fi\n"
        )
        clock.chmod(0o755)
        self.check("budget", "compacted", writes=("/compact", "\n"))
        self.assertEqual(epoch + 90 + 300, int((self.root / "deadline").read_text()))

    def test_missing_completion_uses_separate_peer_timeout(self):
        self.check("timeout", "timeout", writes=("/compact", "\n"))
        self.assertLessEqual(int((self.root / "deadline").read_text()), time.time() + 2)

    def test_failed_return_does_not_retry(self):
        self.check("failed-return", "check-input", writes=("/compact", "\n"))

    def test_pending_mail(self):
        self.check("pending", "pending-mail")

    def test_wrong_program(self):
        self.check("unknown", "unknown-peer")

    def test_overlay(self):
        self.check("overlay", "covered")

    def test_claude_dialog(self):
        self.check("claude-dialog", "busy", "claude")

    def test_claude_draft(self):
        self.check("claude-draft", "not-empty", "claude")

    def test_missing_cursor(self):
        self.check("no-cursor", "unconfirmed")


if __name__ == "__main__":
    unittest.main()
