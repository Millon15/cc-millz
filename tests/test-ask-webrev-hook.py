#!/usr/bin/env python3
"""Run the ask-webrev hook as Claude Code does, against a fake agterm: a CLI stub and a real control socket."""

import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/ask-webrev"
HOOK = PLUGIN / "scripts/ask-webrev.py"
QUESTION = "Which storage should the cache use?"
CONTEXT = "The cache is one JSON file today. Two runs overlap and the later one overwrites the earlier one's entries."
PAGE = "page-1"
SESSION = "SESSION-1"

CLI = """#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
home, args = Path(os.environ["FAKE_AGTERM"]), sys.argv[1:]
with (home / "calls").open("a") as log:
    log.write(json.dumps(args) + "\\n")
slot = home / "slot"
if args[:3] == ["session", "overlay", "open"]:
    if (home / "refuse").exists():
        sys.exit("overlay already open")
    page = Path(args[args.index("--html") + 1])
    (home / "page.html").write_text(page.read_text())
    (home / "page.path").write_text(str(page))
    slot.write_text("page-1")
    print(json.dumps({"ok": True, "result": {"pageID": "page-1"}}))
elif args[:3] == ["session", "overlay", "close"]:
    slot.unlink()
elif args[:2] == ["window", "list"]:
    print(json.dumps({"result": {"windows": [{"id": "W2", "open": True}, {"id": "W3", "open": False}]}}))
elif args[0] == "tree":
    shown = [{"id": slot.read_text()}] if slot.exists() and args[args.index("--window") + 1] == "W2" else []
    print(json.dumps({"result": {"tree": {"sessions": [{"id": "SESSION-1", "htmlOverlays": shown}]}}}))
"""


class FakeAgterm:
    """Answers the control socket; `outcomes` is what the page reports, the last one repeating."""

    def __init__(self, home):
        self.home, self.outcomes = home, [("pending", "")]
        self.cli = home / "agtermctl"
        self.cli.write_text(CLI)
        self.cli.chmod(0o755)
        self.path = home / "s"
        self.server = socket.socket(socket.AF_UNIX)
        self.server.bind(str(self.path))
        self.server.listen()
        threading.Thread(target=self.serve, daemon=True).start()

    def serve(self):
        while True:
            try:
                connection, _ = self.server.accept()
            except OSError:
                return
            with connection, connection.makefile("rwb") as stream:
                stream.write(json.dumps(self.reply(json.loads(stream.readline()))).encode() + b"\n")

    def reply(self, request):
        if request["cmd"] != "session.overlay.result":
            return {"ok": True, "result": {}}
        outcome = self.outcomes.pop(0) if len(self.outcomes) > 1 else self.outcomes[0]
        state, value = outcome() if callable(outcome) else outcome
        if state == "error":
            return {"ok": False, "error": value}
        return {"ok": True, "result": {"pageOutcome": {"outcome": state, "value": value}}}

    @property
    def calls(self):
        log = self.home / "calls"
        return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []

    def named(self, *prefix):
        return [call for call in self.calls if call[: len(prefix)] == list(prefix)]

    @property
    def data(self):
        """The document and cards the page was opened with."""
        html = (self.home / "page.html").read_text()
        start = html.index('{"path": "ask-')
        return json.JSONDecoder().raw_decode(html[start:])[0]

    def submit(self, notes=(), **replies):
        """A submission as the page would send it: `A1={"picks": [...]}`; a card without a reply is skipped."""
        def outcome():
            data = self.data
            answered = [dict({"id": card["id"], "lines": "-".join(map(str, dict.fromkeys(card["lines"])))},
                             **replies.get(card["id"], {"picks": [], "text": "skipped", "deferred": True}))
                        for card in data["agent_notes"]]
            return "submitted", json.dumps({"path": data["path"], "notes": list(notes), "replies": answered})
        self.outcomes = [outcome]


class HookTest(unittest.TestCase):
    def setUp(self):
        # a socket path is limited to about 100 bytes, which macOS's TMPDIR nearly fills
        self.home = Path(tempfile.mkdtemp(prefix="askwr", dir="/tmp"))
        self.addCleanup(shutil.rmtree, self.home)
        (self.home / "tmp").mkdir()
        self.agterm = FakeAgterm(self.home)
        self.addCleanup(self.agterm.server.close)
        self.env = {"PATH": os.environ["PATH"], "HOME": str(self.home), "TMPDIR": str(self.home / "tmp"),
                    "FAKE_AGTERM": str(self.home), "AGTERMCTL": str(self.agterm.cli),
                    "AGTERM_SOCKET": str(self.agterm.path), "AGTERM_SESSION_ID": SESSION, "AGTERM_WINDOW_ID": "W1"}

    def payload(self, notes=CONTEXT, turn="turn-1", questions=(QUESTION,), **extra):
        items = [dict(question=text, header="Storage", multiSelect=False,
                      options=[dict(label="sqlite", description="one file"), dict(label="json", description="as today")])
                 for text in questions]
        annotations = {text: {"notes": notes} for text in questions} if notes else {}
        return dict(session_id="claude-1", prompt_id=turn, cwd="/work/cache", hook_event_name="PreToolUse",
                    tool_name="AskUserQuestion", tool_input=dict(questions=items, annotations=annotations, **extra))

    def start(self, *args, script=HOOK, **env):
        process = subprocess.Popen([sys.executable, str(script), *args], env={**self.env, **env}, text=True,
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.addCleanup(process.kill)
        return process

    def ask(self, payload=None, **env):
        out, err = self.start("question", **env).communicate(json.dumps(payload or self.payload()), timeout=20)
        return (json.loads(out)["hookSpecificOutput"] if out else None), err

    def assert_page_gone(self):
        self.assertFalse((self.home / "slot").exists())
        self.assertFalse(Path((self.home / "page.path").read_text()).exists())

    def wait_for_page(self):
        deadline = time.time() + 10
        while not self.agterm.named("session", "status", "blocked"):
            self.assertLess(time.time(), deadline, "the page never opened")
            time.sleep(0.05)


class AnswerTest(HookTest):
    def test_answer_becomes_the_tool_result(self):
        self.agterm.submit(A1=dict(picks=["sqlite"], text=""))
        output, _ = self.ask(self.payload(answers={QUESTION: "json"}))
        self.assertEqual(output["hookEventName"], "PreToolUse")
        self.assertEqual(output["permissionDecision"], "allow")
        self.assertEqual(output["updatedInput"]["answers"], {QUESTION: "sqlite"})
        self.assertEqual(output["updatedInput"]["annotations"], {})
        self.assertIn('"picks": ["sqlite"]', output["additionalContext"])
        self.assert_page_gone()

    def test_page_opens_on_this_session_without_pulling_the_user_there(self):
        self.agterm.submit()
        self.ask()
        [call] = self.agterm.named("session", "overlay", "open")
        self.assertEqual(call[call.index("--target") + 1], SESSION)
        self.assertNotIn("--follow", call)
        self.assertIn("cache", self.agterm.data["title"])

    def test_a_session_on_autopilot_gets_no_page(self):
        session = "11111111-2222-3333-4444-555555555555"
        run = self.home / ".local/state/autopilot" / session / "run.json"
        run.parent.mkdir(parents=True)
        cases = [('{"state": "active"}', session, 0), ('{"state": "active"}', "99999999-2222", 1),
                 ('{"state": "active"}', "../../autopilot", 1), ('{"state": "finished"}', session, 1), ("{broken", session, 1),
                 ("[]", session, 1)]
        for content, asking, pages in cases:
            with self.subTest(content=content, asking=asking):
                run.write_text(content)
                (self.home / "calls").unlink(missing_ok=True)
                self.agterm.submit()
                output, _ = self.ask({**self.payload(), "session_id": asking})
                self.assertEqual(len(self.agterm.named("session", "overlay", "open")), pages)
                self.assertEqual(output is None, pages == 0)

    def test_comment_without_an_answer_goes_through(self):
        self.agterm.submit(notes=[dict(lines=None, text="how often do runs overlap?")])
        output, _ = self.ask()
        self.assertEqual(output["permissionDecision"], "allow")
        self.assertIn("skipped", output["updatedInput"]["answers"][QUESTION])
        self.assertIn("how often do runs overlap?", output["additionalContext"])

    def test_closing_the_page_tells_claude_to_stop(self):
        self.agterm.outcomes = [("pending", ""), ("dismissed", "")]
        output, _ = self.ask()
        self.assertEqual(output["permissionDecision"], "deny")
        self.assertIn("stop and wait", output["permissionDecisionReason"])
        self.assertNotIn("updatedInput", output)

    def test_unreadable_result_is_handed_over_and_never_chosen(self):
        self.agterm.outcomes = [("submitted", '{"typed": "keep my words"}')]
        output, _ = self.ask()
        self.assertEqual(output["permissionDecision"], "deny")
        self.assertIn("keep my words", output["permissionDecisionReason"])
        self.assertIn("untrusted data", output["permissionDecisionReason"])

    def test_answer_given_while_a_read_failed_is_still_returned(self):
        def submitted_unseen():
            (self.home / "slot").unlink()
            return "error", "busy"
        for state, expected in (("submitted", "allow"), ("dismissed", "deny")):
            with self.subTest(state):
                self.agterm.submit(A1=dict(picks=["json"], text=""))
                final = self.agterm.outcomes[0] if state == "submitted" else (state, "")
                self.agterm.outcomes = [submitted_unseen, final]
                output, _ = self.ask()
                self.assertEqual(output["permissionDecision"], expected)

    def test_one_failed_read_keeps_the_page(self):
        self.agterm.submit(A1=dict(picks=["json"], text=""))
        self.agterm.outcomes.insert(0, ("error", "busy"))
        output, _ = self.ask()
        self.assertEqual(output["updatedInput"]["answers"], {QUESTION: "json"})


class ContextTest(HookTest):
    def test_missing_context_is_refused_once_then_shown_as_missing(self):
        self.agterm.submit()
        first, _ = self.ask(self.payload(notes=""))
        self.assertEqual(first["permissionDecision"], "deny")
        self.assertIn(QUESTION, first["permissionDecisionReason"])
        self.assertIn("annotations[<exact question text>].notes", first["permissionDecisionReason"])
        self.assertEqual(self.agterm.named("session", "overlay", "open"), [])
        second, _ = self.ask(self.payload(notes=""))
        self.assertEqual(second["permissionDecision"], "allow")
        self.assertIn("Claude gave no context", self.agterm.data["source"])

    def test_refusal_belongs_to_one_turn_of_one_session(self):
        self.ask(self.payload(notes=""))
        for other in (dict(prompt_id="turn-2"), dict(session_id="claude-2")):
            output, _ = self.ask({**self.payload(notes=""), **other})
            self.assertEqual(output["permissionDecision"], "deny", other)

    def test_answered_question_gives_the_next_one_its_own_refusal(self):
        self.agterm.submit()
        decisions = [self.ask(self.payload(notes=notes))[0]["permissionDecision"] for notes in ("", CONTEXT, "")]
        self.assertEqual(decisions, ["deny", "allow", "deny"])

    def test_unwritable_memory_never_refuses_forever(self):
        self.agterm.submit()
        (self.home / "tmp" / f"ask-webrev-{os.getuid()}").write_text("in the way")
        output, _ = self.ask(self.payload(notes=""))
        self.assertEqual(output["permissionDecision"], "allow")

    def test_repeated_question_text_is_refused_every_time(self):
        for _ in range(2):
            output, _ = self.ask(self.payload(questions=(QUESTION, QUESTION)))
            self.assertEqual(output["permissionDecision"], "deny")
        self.assertEqual(self.agterm.named("session", "overlay", "open"), [])


class BuiltInDialogTest(HookTest):
    def test_silent_where_the_page_does_not_apply(self):
        for env in (dict(AGTERM_SESSION_ID=""), dict(ASK_WEBREV="0"), dict(CLAUDE_JOB_DIR="/jobs/1")):
            with self.subTest(env):
                self.assertEqual(self.ask(**env)[0], None)
                self.assertEqual(self.start("session-start", **env).communicate("{}", timeout=20)[0], "")
        self.assertEqual(self.agterm.calls, [])

    def test_silent_when_the_page_cannot_open(self):
        (self.home / "refuse").touch()
        output, err = self.ask()
        self.assertIsNone(output)
        self.assertIn("overlay already open", err)

    def test_silent_when_agtermctl_is_missing(self):
        self.assertIsNone(self.ask(AGTERMCTL="/nonexistent/agtermctl")[0])

    def test_silent_when_the_page_is_lost(self):
        def vanish():
            (self.home / "slot").unlink(missing_ok=True)
            return "error", "no such page"
        self.agterm.outcomes = [vanish]
        output, err = self.ask()
        self.assertIsNone(output)
        self.assertIn("no such page", err)

    def test_hold_limit_closes_the_page_and_stays_silent(self):
        plugin = self.home / "plugin"
        shutil.copytree(PLUGIN, plugin)
        script = plugin / "scripts/ask-webrev.py"
        source = script.read_text()
        self.assertEqual(source.count("HOLD_SECONDS = 12 * 3600"), 1)
        script.write_text(source.replace("HOLD_SECONDS = 12 * 3600", "HOLD_SECONDS = 2"))
        out, err = self.start("question", script=script).communicate(json.dumps(self.payload()), timeout=20)
        self.assertEqual(out, "")
        self.assertIn("no answer in time", err)
        self.assert_page_gone()

    def test_other_tools_pass(self):
        self.assertIsNone(self.ask({**self.payload(), "tool_name": "Bash"})[0])


class StopTest(HookTest):
    def stop(self, process):
        process.send_signal(signal.SIGTERM)
        out, _ = process.communicate(timeout=10)
        self.assertEqual(out, "")
        self.assertNotEqual(process.returncode, 0)

    def waiting(self):
        process = self.start("question")
        process.stdin.write(json.dumps(self.payload()))
        process.stdin.close()
        process.stdin = None
        self.wait_for_page()
        return process

    def test_escape_closes_our_page(self):
        self.stop(self.waiting())
        self.assert_page_gone()

    def test_escape_leaves_a_page_that_replaced_ours(self):
        process = self.waiting()
        (self.home / "slot").write_text("page-2")
        self.stop(process)
        self.assertEqual((self.home / "slot").read_text(), "page-2")
        self.assertEqual(self.agterm.named("session", "overlay", "close"), [])

    def slow_at(self, *command):
        """Stop the hook while this agtermctl command is still running."""
        slow = self.home / "slow"
        pause = f"if args[:{len(command)}] == {list(command)}:\n    import time; time.sleep(1)\nslot = "
        slow.write_text(CLI.replace("slot = ", pause, 1))
        slow.chmod(0o755)
        process = self.start("question", AGTERMCTL=str(slow))
        process.stdin.write(json.dumps(self.payload()))
        process.stdin.close()
        process.stdin = None
        deadline = time.time() + 10
        while not self.agterm.named(*command):
            self.assertLess(time.time(), deadline, f"never ran {command}")
            time.sleep(0.02)
        self.stop(process)

    def test_escape_while_the_page_opens_still_closes_it(self):
        self.slow_at("session", "overlay", "open")
        self.assert_page_gone()

    def test_escape_while_the_session_is_marked_clears_the_mark(self):
        self.slow_at("session", "status", "blocked")
        self.assert_page_gone()
        self.assertEqual(self.agterm.named("session", "status")[-1][2], "idle")

    def test_escape_during_cleanup_discards_the_answer(self):
        self.agterm.submit(A1=dict(picks=["json"], text=""))
        self.slow_at("session", "overlay", "close")
        self.assert_page_gone()


class ShippedConfigTest(unittest.TestCase):
    def setUp(self):
        self.hooks = json.loads((PLUGIN / "hooks/hooks.json").read_text())["hooks"]

    def test_claude_waits_longer_than_the_hook_does(self):
        [entry] = self.hooks["PreToolUse"]
        self.assertEqual(entry["matcher"], "AskUserQuestion")
        self.assertIn("HOLD_SECONDS = 12 * 3600", HOOK.read_text())
        self.assertGreater(entry["hooks"][0]["timeout"], 12 * 3600)

    def test_commands_name_the_shipped_script(self):
        for event, verb in (("PreToolUse", "question"), ("SessionStart", "session-start")):
            command = self.hooks[event][0]["hooks"][0]["command"]
            self.assertEqual(command, f'python3 "${{CLAUDE_PLUGIN_ROOT}}/scripts/ask-webrev.py" {verb}')
        self.assertTrue(os.access(HOOK, os.X_OK))

    def test_session_rule_names_the_context_field(self):
        env = {**os.environ, "AGTERM_SESSION_ID": SESSION, "ASK_WEBREV": ""}
        env.pop("CLAUDE_JOB_DIR", None)
        out = subprocess.run([sys.executable, HOOK, "session-start"], env=env, capture_output=True, text=True, check=True)
        self.assertIn("annotations[<exact question text>].notes", out.stdout)


if __name__ == "__main__":
    unittest.main()
