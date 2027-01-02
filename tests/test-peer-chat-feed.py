"""Exercise feed delivery and in-place restore without touching a real pane."""
import contextlib
import io
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import call, patch

SCRIPTS = Path(__file__).resolve().parents[1] / "plugins/peer-chat/scripts"
sys.path.insert(0, str(SCRIPTS))
import peer_mail as mail
import peer_pair as pair


def reply(status=0, text="", error=""):
    return subprocess.CompletedProcess([], status, text, error)


def tag(target):
    return {"id": target, "body": f"[hub feed 42 for {target}]\nFrom claude-1\n> words"}


class Fixture(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(ignore_cleanup_errors=True)))
        self.enterContext(patch.object(mail.recipe, "STATE_DIR", str(self.root)))
        self.enterContext(patch.dict(os.environ, AGTERM_SESSION_ID="s", AGTERM_PANE_ID="p",
                                    CLAUDE_CODE_ENTRYPOINT="cli", CLAUDE_JOB_DIR=""))
        self.enterContext(patch.object(mail.recipe, "find_codex_pid", return_value=None))
        self.hub = self.enterContext(patch.object(mail, "hub", return_value=reply()))
        self.reader = mail.Reader("s", "p")
        self.event = dict(session_id="B", transcript_path="B.jsonl")


class Feed(Fixture):
    def test_only_the_matching_idle_reader_sees_the_payload(self):
        self.reader.register(self.event)
        messages = [tag("A"), tag("B")]
        with patch.object(self.reader, "ack") as ack, patch.object(self.reader, "output") as out:
            self.assertFalse(self.reader.deliver_one(messages, "B"))
            self.reader.mark_busy()
            self.assertFalse(self.reader.deliver_one(messages))
            ack.assert_not_called()
            self.reader.interrupt("B")
            self.assertTrue(self.reader.deliver_one(messages))
            self.assertEqual([call([m]) for m in messages], ack.call_args_list)
            out.assert_called_once_with("[hub feed 42]\nFrom claude-1\n> words", None)

    def test_foreign_sender_cannot_label_a_feed_message(self):
        shown = mail.addressed_text(dict(tag("A"), **{"from": "s:other"}), "A")
        self.assertTrue(shown.startswith("[agterm mailbox"))
        self.assertEqual("", mail.addressed_text({"body": "[hub feed broken"}, "B"))

    def test_codex_rechecks_thread_after_read_before_queue(self):
        courier = mail.Courier("s", "p")
        reg = dict(thread="A", pid=os.getpid())
        incoming = {"result": {"messages": [tag("A"), tag("B")]}}
        with patch.object(courier, "registration", return_value=dict(reg, thread="B")), \
                patch.object(mail.recipe, "agtermctl", side_effect=[incoming, {}, {}, {}]) as bus, \
                patch.object(mail.recipe, "run", return_value=reply()) as run:
            self.assertEqual(1, courier.drain(reg, "codex"))
            run.assert_called_once_with(["codex", "queue", "--thread", "B", "--message",
                                         "[hub feed 42]\nFrom claude-1\n> words"], timeout=60)
            self.assertEqual(["A", "B"], [c.args[-1] for c in bus.call_args_list if c.args[1] == "ack"])

    def test_codex_startup_registers_the_version_and_transcript(self):
        recipe = mail.recipe
        with patch.object(sys, "argv", ["mailbox-chat.py", "codex-hook"]), \
                patch.object(recipe, "hook_event", side_effect=[self.event]), \
                patch.object(recipe, "find_codex_pid", return_value=77), \
                patch.object(recipe, "is_codex_exec", return_value=False), \
                patch.object(recipe, "is_codex_daemon", return_value=False), \
                patch.object(recipe, "executable_path", return_value="codex"), \
                patch.object(subprocess, "Popen") as start:
            self.assertEqual(0, mail.main())
            start.assert_called_once()
        self.assertEqual(dict(session="s", pid=77, thread="B", hook=mail.VERSION, transcript="B.jsonl"),
                         mail.recipe.read_json(self.root / "codex-p.json"))

    def test_rejoin_registers_before_brief_and_skips_mail(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.hub.side_effect = [reply(), reply(text="brief")]
            self.reader.prompt(dict(self.event, prompt="go on"))
        self.assertEqual("brief", json.loads(out.getvalue())["hookSpecificOutput"]["additionalContext"])
        self.assertEqual([call("conversation", "--id", "B", "--transcript", "B.jsonl", "--source",
                               "rejoin", "--hook", mail.VERSION), call("brief", "--conversation", "B")],
                         self.hub.call_args_list)
        for prefix in mail.AUTOMATIC:
            self.reader.prompt(dict(self.event, prompt=" " + prefix + "test"))
        self.assertEqual(2, self.hub.call_count)
        self.assertTrue(self.reader.busy())

    def test_synchronous_prompt_hook_does_not_listen(self):
        hooks = json.loads((SCRIPTS.parent / "hooks/hooks.json").read_text())["hooks"]
        sync = [h for h in hooks["UserPromptSubmit"][0]["hooks"] if not h.get("asyncRewake")]
        self.assertEqual(1, len(sync))
        self.assertTrue(sync[0]["command"].endswith(" claude-brief"))
        with patch.object(mail.recipe, "hook_event", return_value=dict(
                self.event, hook_event_name="UserPromptSubmit", prompt="task")), \
                patch.object(mail.Reader, "serve") as serve:
            self.assertEqual(0, mail.claude_hook(brief=True))
            serve.assert_not_called()
            self.assertEqual(2, self.hub.call_count)

    def test_stop_or_idle_repairs_old_version_without_claiming_brief(self):
        for name in ("Stop", "Notification", "UserPromptSubmit"):
            with self.subTest(name=name):
                mail.recipe.write_json(self.reader.record, {"pid": self.reader.parent, "session": "s",
                                                          "conversation": "B", "hook": "0.27.1"})
                event = dict(self.event, hook_event_name=name, notification_type="idle_prompt")
                with patch.object(mail.recipe, "hook_event", return_value=event), \
                        patch.object(mail.Reader, "serve", return_value=0):
                    self.assertEqual(0, mail.claude_hook())
                self.assertEqual(mail.VERSION, mail.recipe.read_json(self.reader.record)["hook"])
                self.assertEqual(["conversation"], [c.args[0] for c in self.hub.call_args_list])
                self.hub.reset_mock()

    def test_a_late_stop_cannot_restore_the_thread_before_clear(self):
        self.reader.register(self.event)
        self.reader.mark_busy()
        for event in ["Notification", "Stop"]:
            with patch.object(mail.recipe, "hook_event", return_value=dict(
                    session_id="A", hook_event_name=event, notification_type="idle_prompt")), \
                    patch.object(mail.Reader, "serve") as serve:
                self.assertEqual(0, mail.claude_hook())
                serve.assert_not_called()
                self.assertTrue(self.reader.busy())
                self.assertEqual("B", mail.recipe.read_json(self.reader.record)["conversation"])

    def test_failed_registration_retries_only_on_next_event(self):
        self.hub.side_effect = [None, reply(), reply(3)]
        event = dict(self.event, prompt="work")
        self.reader.prompt(event)
        self.assertEqual(1, self.hub.call_count)
        self.reader.prompt(event)
        self.assertEqual(["conversation", "conversation", "brief"], [c.args[0] for c in self.hub.call_args_list])

    def test_fallback_only_for_an_unknown_option(self):
        for initial in [None, reply(3), reply(4), reply(2, error="Bad option."), reply(1)]:
            with self.subTest(initial=initial):
                self.hub.reset_mock()
                self.hub.return_value = initial
                self.assertIs(initial, mail.with_option(["letter"], "--during-turn"))
                self.hub.assert_called_once()
        for flag in ["--hook", "--during-turn"]:
            self.hub.side_effect = [reply(2, error=f"Unknown option {flag}.\n"), reply()]
            self.assertEqual(0, mail.with_option(["verb"], flag).returncode)
            self.hub.assert_called_with("verb")

    def test_waiter_announces_its_own_version(self):
        self.reader.register(self.event)
        def peek():
            self.assertEqual(mail.VERSION, mail.recipe.read_json(self.reader.waiter_path)["hook"])
            return [tag("B")]
        with patch.object(self.reader, "peek", peek), patch.object(self.reader, "ack"), \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(2, self.reader.serve())
        self.assertFalse(Path(self.reader.waiter_path).exists())


class Restore(Fixture):
    def setUp(self):
        super().setUp()
        self.node = dict(id="s", realized=True, hasSplit=True, foreground=["claude"], splitForegroundShell="zsh",
                         surfaces=[dict(kind="left", paneID="other"), dict(kind="right", paneID="p", backedByZmx=True)])
        self.commands = []
        self.config = self.root / "my account"
        self.config.mkdir()
        self.log = self.config / "B.jsonl"
        self.record = self.root / "codex-p.json"
        self.entry = dict(session="s", pid=os.getpid(), thread="B", transcript=str(self.log) + ".zst")
        self.enterContext(patch.object(mail.recipe, "agtermctl", self.control))
        self.enterContext(patch.object(mail.recipe, "is_codex_daemon", return_value=False))
        self.enterContext(patch.object(pair.time, "monotonic", side_effect=[0, 1, 61]))

    def control(self, *args):
        if args[0] == "tree":
            return self.node
        self.commands.append(args)
        self.log.touch()
        if self.entry:
            mail.recipe.write_json(self.record, self.entry)
        return {}

    def restore(self, status=0, harness="codex"):
        args = ["restore", "--window", "w", "--session", "s", "--pane-id", "p",
                "--cwd", str(self.root), "--harness", harness, "--conversation", "B",
                "--config-dir", str(self.config)]
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(status, pair.main(args), out.getvalue())
        return json.loads(out.getvalue())

    def command(self):
        self.assertEqual(1, len(self.commands))
        args = self.commands[0]
        self.assertEqual(("session", "restart", "--pane-id", "p", "--command"), args[:5])
        line = shlex.split(args[5])
        self.assertEqual(["cd", str(self.root.resolve()), "&&"], line[:3])
        return line

    def test_codex_in_right_pane_uses_new_uncompressed_log(self):
        result = self.restore()
        self.assertEqual("restored", result["state"])
        self.assertEqual(str(self.log), result["transcript"])
        line = self.command()
        self.assertIn("--no-daemon", line)
        self.assertIn("CODEX_HOME=" + str(self.config.resolve()), line)
        self.assertEqual(["resume", "B"], line[-3:-1])
        self.assertIn("READY", line[-1])

    def test_claude_works_on_the_right_too(self):
        self.record = self.root / "conversation-p.json"
        self.entry.update(conversation="B", transcript=str(self.log))
        self.assertTrue(self.restore(harness="claude")["registered"])
        line = self.command()
        self.assertIn("CLAUDE_CONFIG_DIR=" + str(self.config.resolve()), line)
        self.assertEqual(["--resume", "B"], line[-2:])

    def test_no_live_shell_means_no_restart(self):
        for change in [dict(splitForeground=["vim"]), dict(splitForegroundShell=None),
                       dict(remoteHost="another"), dict(surfaces=[])]:
            with self.subTest(change=change), patch.dict(self.node, change):
                self.assertEqual("refused", self.restore(2)["state"])
                self.assertFalse(self.commands)

    def test_preexisting_matching_record_does_not_confirm_restart(self):
        mail.recipe.write_json(self.record, self.entry)
        self.entry = None
        self.assertFalse(self.restore(1)["registered"])

    def test_replacement_registration_is_an_error(self):
        self.entry["thread"] = "C"
        self.assertEqual("error", self.restore(1)["state"])

    def test_no_response_to_restart_is_uncertain(self):
        with patch.object(mail.recipe, "agtermctl", side_effect=[self.node, mail.recipe.ChatError("timeout")]):
            self.assertEqual("error", self.restore(1)["state"])


if __name__ == "__main__":
    unittest.main()
