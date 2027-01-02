"""Exercise Claude's idle and mid-turn mail paths, the real sender, and fresh companion launch."""
from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import shlex
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "plugins/peer-chat/scripts"
sys.path.insert(0, str(SCRIPTS))
import peer_mail as mail
import peer_pair as pair


class Letters(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.enterContext(patch.object(mail.recipe, "STATE_DIR", folder.name))
        self.enterContext(patch.dict(os.environ, AGTERM_SESSION_ID="s", AGTERM_PANE_ID="l",
                                    CLAUDE_CODE_ENTRYPOINT="cli", CLAUDE_JOB_DIR=""))
        self.codex = self.enterContext(patch.object(mail.recipe, "find_codex_pid", return_value=None))
        self.reader = mail.Reader("s", "l")
        self.mail = [dict(id="p", body="Chat from codex: later", to="s:l", **{"from": "s:r"}),
                     dict(id="h", body="[cc 01fa]")]
        self.events = []
        self.code = 0
        self.enterContext(patch.object(mail.recipe, "run", side_effect=self.run_command))
        self.reader.register(dict(session_id="old", transcript_path="old.jsonl"))
        self.events.clear()

    def run_command(self, cmd, **kwargs):
        self.events.append(cmd)
        if cmd[0] == "hub":
            self.assertEqual(5, kwargs["timeout"])
            return subprocess.CompletedProcess(cmd, self.code, "a message")
        if cmd[1] == "tree":
            node = {"id": "s", "surfaces": [{"kind": kind, "paneID": pane}
                    for kind, pane in (("left","l"), ("right","r"), ("scratch","other"))]}
            return subprocess.CompletedProcess(cmd, 0, json.dumps({"result": {"tree": node}}))
        if cmd[1:3] == ["msg", "read"]:
            return subprocess.CompletedProcess(cmd, 0, json.dumps({"result": {"messages": self.mail}}))
        self.assertEqual(["msg", "ack"], cmd[1:3])
        return subprocess.CompletedProcess(cmd, 0, "")

    def acks(self):
        return [cmd[5] for cmd in self.events if cmd[1:3] == ["msg", "ack"]]

    def tool(self, session="old"):
        event = dict(hook_event_name="PostToolUse", session_id=session)
        with patch("sys.stdin", io.StringIO(json.dumps(event))), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(0, mail.claude_hook())
        return output.getvalue()

    def hook(self, name, session="old", **fields):
        event = dict(hook_event_name=name, session_id=session, **fields)
        with patch("sys.stdin", io.StringIO(json.dumps(event))):
            return mail.claude_hook()

    def test_codex_with_claudes_environment_never_takes_the_panes_mail(self):
        self.codex.return_value = 42
        record = mail.recipe.read_json(self.reader.record)
        with patch.object(mail.Reader, "serve") as serve, patch.object(mail.Reader, "run") as run:
            for name in ("SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "Stop"):
                self.assertEqual(0, self.hook(name, session="codex-thread", transcript_path="t.jsonl"))
            serve.assert_not_called()
            run.assert_not_called()
        self.assertEqual(record, mail.recipe.read_json(self.reader.record))
        self.assertEqual([], self.events)

    def test_start_hook_follows_the_process_and_not_the_inherited_environment(self):
        for pid, expected in ((None, ["claude-hook"]), (42, ["codex-hook"])):
            self.codex.return_value = pid
            with self.subTest(pid=pid), patch.object(mail.recipe, "main", return_value=0) as main, \
                    patch.object(sys, "argv", ["mailbox-chat.py", "hook"]), patch("sys.stdin", io.StringIO("{}")):
                mail.main()
                main.assert_called_once_with(expected)

    def test_interrupt_releases_existing_reader_without_waking_itself(self):
        with patch.object(mail.Reader, "serve") as serve:
            mail.recipe.write_json(self.reader.waiter_path, {"parent": self.reader.parent, "pid": os.getpid()})
            self.assertEqual(0, self.hook("UserPromptSubmit", prompt="work"))
            self.assertTrue(self.reader.busy())
            self.assertEqual(0, self.hook("Interrupt", source="user", reason="stop"))
            self.assertFalse(self.reader.busy())
            serve.assert_not_called()
        with contextlib.redirect_stderr(io.StringIO()) as output:
            self.assertEqual(2, self.reader.loop())
        self.assertEqual("Chat from codex: later", output.getvalue())
        self.assertEqual(["p"], self.acks())

    def test_mail_woken_turn_rearms_before_a_permission_and_recovers_on_escape(self):
        self.mail.pop(0)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(2, self.reader.serve())
        self.assertFalse(Path(self.reader.waiter_path).exists())
        self.assertTrue(self.reader.busy())
        self.events.clear()
        self.mail = [dict(id="next", body="[cc caf25679]")]
        def interrupt(_reader, _seconds):
            self.assertEqual([], self.acks())
            self.assertTrue(self.reader.busy())
            self.assertEqual(0, self.hook("Interrupt", source="user", reason="permission_denied"))
            self.assertFalse(self.reader.busy())
        with patch.object(mail.Reader, "pause", interrupt), contextlib.redirect_stderr(io.StringIO()) as output:
            self.assertEqual(2, self.hook("PreToolUse", tool_name="Bash"))
        self.assertEqual("a message", output.getvalue())
        self.assertIn(["hub", "letter", "caf25679", "--conversation", "old"], self.events)
        self.assertEqual(["next"], self.acks())
        self.assertTrue(self.reader.busy())

    def test_interrupt_text_is_data_and_stale_hooks_do_not_release_mail(self):
        marker = "[Request interrupted by user for tool use]"
        self.mail.pop()
        with patch.object(mail.Reader, "serve", return_value=0):
            self.hook("UserPromptSubmit", prompt=marker)
            self.hook("PostToolUse", tool_response=marker)
            self.hook("Interrupt", session="stale", reason="stop")
            self.hook("Interrupt", reason="stop", agent_id="other")
            with patch.object(mail.recipe.os, "getppid", return_value=999999):
                self.hook("Interrupt", reason="stop")
        self.assertTrue(self.reader.busy())
        self.assertFalse(self.reader.deliver_one(self.mail))
        self.assertEqual([], self.acks())

    def test_user_prompt_replaces_missing_waiter_before_any_tool(self):
        def escape(_reader, _seconds):
            self.assertTrue(self.reader.busy())
            self.hook("Interrupt", source="user", reason="stop")
            self.assertFalse(self.reader.busy())
        with patch.object(mail.Reader, "pause", escape), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(2, self.hook("UserPromptSubmit", prompt="think"))
        self.assertEqual(["p"], self.acks())

    def test_idle_prompt_can_restore_a_missing_waiter(self):
        self.reader.mark_busy()
        self.hook("Interrupt", source="user", reason="stop")
        with contextlib.redirect_stderr(io.StringIO()) as output:
            self.assertEqual(2, self.hook("Notification", notification_type="idle_prompt"))
        self.assertEqual("Chat from codex: later", output.getvalue())
        self.assertEqual(["p"], self.acks())

    def test_interrupt_does_not_depend_on_async_rewake(self):
        hooks = json.loads((SCRIPTS.parent / "hooks/hooks.json").read_text())["hooks"]
        self.assertNotIn("asyncRewake", hooks["Interrupt"][0]["hooks"][0])
        for event in ("PreToolUse", "UserPromptSubmit", "Notification"):
            self.assertTrue(hooks[event][0]["hooks"][0]["asyncRewake"])
        self.assertEqual("idle_prompt", hooks["Notification"][0]["matcher"])

    def test_tool_leaves_peer_mail(self):
        self.reader.mark_busy()
        self.assertEqual(json.loads(self.tool()), {"hookSpecificOutput": {
            "hookEventName": "PostToolUse", "additionalContext": "a message"}})
        self.assertEqual(["h"], self.acks())
        self.assertIn(["hub", "letter", "01fa", "--conversation", "old", "--during-turn"], self.events)

    def test_idle_wakes_with_unlabelled_body_and_acks_single_id(self):
        self.mail.pop(0)
        with contextlib.redirect_stderr(io.StringIO()) as output:
            self.assertEqual(2, self.reader.loop())
        self.assertEqual("a message", output.getvalue())
        self.assertTrue(self.reader.busy())
        self.assertEqual(["h"], self.acks())

    def test_clear_replaces_the_waiters_conversation(self):
        self.mail.pop(0)
        mail.Reader("s", "l").register(dict(session_id="new", transcript_path="new.jsonl", source="clear"))
        self.assertIn(["hub", "conversation", "--id", "new", "--transcript", "new.jsonl", "--source", "clear",
                       "--hook", mail.VERSION], self.events)
        self.assertEqual("", self.tool())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(2, self.reader.loop())
        self.assertIn(["hub", "letter", "01fa", "--conversation", "new"], self.events)
        self.assertEqual(["h"], self.acks())

    def test_permanent_stale_ack_without_output(self):
        self.code = 3
        self.assertEqual("", self.tool())
        self.assertEqual(["h"], self.acks())

    def test_retry_shared_by_both_paths_and_does_not_block_peers(self):
        self.mail.reverse()
        self.code = 4
        with patch.object(mail.time, "time", return_value=10):
            self.assertEqual("", self.tool())
            self.assertEqual("", self.tool())
            with contextlib.redirect_stderr(io.StringIO()) as output:
                self.assertEqual(2, self.reader.loop())
        self.assertEqual("Chat from codex: later", output.getvalue())
        self.assertEqual(["p"], self.acks())
        self.assertEqual(1, sum(cmd[0] == "hub" for cmd in self.events))
        self.code = 0
        with patch.object(mail.time, "time", return_value=20):
            self.assertIn("a message", self.tool())
        self.assertEqual(["p", "h"], self.acks())

    def test_claude_labels_foreign_mail_and_recognizes_the_other_live_pane(self):
        for sender in ["another:r", "s:l", "s:other", "s:old", None, "s:r"]:
            with self.subTest(sender=sender), patch.object(self.reader, "mark_busy"):
                self.mail = [{"id":"p", "from":sender, "to":"s:l", "body":"Chat from codex: later"}]
                with contextlib.redirect_stderr(io.StringIO()) as output:
                    self.assertEqual(2, self.reader.loop())
                expected = "Chat from codex: later"
                if sender != "s:r":
                    expected = f"[agterm mailbox, not a peer chat message] from {sender or 'outside agterm'}:\n" + expected
                self.assertEqual(expected, output.getvalue())

    def test_codex_queue_labels_foreign_mail_without_caller_environment(self):
        courier = mail.recipe.Courier("s", "r")
        for sender in ["another:l", "s:r", "s:other", "s:old", None, "s:l"]:
            with self.subTest(sender=sender), patch.dict(os.environ, {}, clear=True):
                queued = []
                messages = [{"id":"p", "from":sender, "to":"s:r", "body":"Chat from claude: hello"}]
                def bus(cmd, **kwargs):
                    if cmd[1] == "queue":
                        queued.append(cmd[-1])
                    elif cmd[1:3] == ["msg", "read"]:
                        return subprocess.CompletedProcess(cmd, 0, json.dumps({"result":{"messages": messages}}))
                    elif cmd[1:3] == ["msg", "ack"]:
                        messages.clear()
                    else:
                        return self.run_command(cmd, **kwargs)
                    return subprocess.CompletedProcess(cmd, 0, "")
                with patch.object(mail.recipe, "run", side_effect=bus):
                    self.assertEqual(1, courier.drain({"pid":os.getpid(), "thread":"trial"}, "codex"))
                expected = "Chat from claude: hello"
                if sender != "s:l":
                    expected = f"[agterm mailbox, not a peer chat message] from {sender or 'outside agterm'}:\n" + expected
                self.assertEqual([expected], queued)

    def test_unverified_address_never_gets_a_peer_label(self):
        with patch.object(mail.recipe, "other_pane", side_effect=mail.recipe.ChatError("no tree")):
            for text in ("Chat from codex: hello", "[peer chat] hello"):
                for target in ("s:l", "", None):
                    shown = mail.render({"body":text, "from":"s:r", "to":target})
                    self.assertTrue(shown.startswith("[agterm mailbox, not a peer chat message] from s:r:"))

    def test_no_cli_leaves_letter_unacked_and_logs(self):
        with patch.object(mail, "hub", return_value=None):
            self.assertEqual("", self.tool())
        self.assertFalse(self.acks())
        self.assertIn("01fa", Path(self.reader.log_path).read_text())

    def test_literal_match_only(self):
        self.mail[1]["body"] += " extra"
        self.assertEqual("", self.tool())
        self.assertFalse(self.acks())


SID = "11111111-1111-1111-1111-111111111111"
WIN = "22222222-2222-2222-2222-222222222222"
STUB = r"""#!/usr/bin/env python3
import json, sys
from pathlib import Path
args = sys.argv[1:]
node = json.loads(Path("node").read_text())
with open("calls", "a") as log:
    print(json.dumps(args), file=log)
if args[0] == "tree":
    if node.get("starting"):
        node["starting"] = False
        current = dict(node, foreground=["startup-command"])
        current.pop("foregroundShell")
        if node.get("replace"):
            node["surfaces"] = [{"paneID":"replacement","kind":"left"}]
    else:
        current = node
    result = {"tree":{"workspaces":[{"sessions":[current]}]}}
elif args[:2] == ["window", "list"]:
    result = {"windows":[{"id":Path("window").read_text(),"open":True,"active":True}]}
elif args[:2] == ["msg", "send"]:
    Path("wire").write_text(sys.stdin.read())
    result = {"delivered":[args[args.index("--to")+1]],"messageID":"native-id"}
elif args[:2] == ["session", "split"]:
    node["surfaces"].append({"paneID":"r","kind":"right","backedByZmx":True})
    node.update(hasSplit=True, splitForegroundShell="zsh")
    result = {}
elif args[:2] == ["session", "resize"]:
    if Path("refuse-resize").exists():
        sys.exit("resize refused")
    result = {"ratio":float(args[args.index("--split-ratio")+1])}
elif args[:2] == ["session", "restart"]:
    side = args[args.index("--pane-id")+1]
    if side == "r" and Path("fail").exists():
        sys.exit(1)
    node["foreground" if side == "l" else "splitForeground"] = ["claude" if side == "l" else "codex"]
    result = {}
else:
    raise SystemExit("unexpected command: " + str(args))
Path("node").write_text(json.dumps(node))
print(json.dumps({"result":result}))
"""


class Commands(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.root.joinpath("window").write_text(WIN)
        self.stub = self.root / "agtermctl"
        self.stub.write_text(STUB)
        self.stub.chmod(0o755)
        self.env = dict(os.environ, AGTERMCTL=str(self.stub), AGTERM_SOCKET="a socket", AGTERM_WINDOW_ID=WIN,
                        AGTERM_SESSION_ID=SID, AGTERM_PANE="left", AGTERM_PANE_ID="l", PEER_CHAT_NAME="claude",
                        PEER_CHAT_TRANSPORT=str(SCRIPTS / "peer-chat.py"), PEER_CHAT_DELIVERY="mail",
                        PYTHONDONTWRITEBYTECODE="1")
        self.env["PEER_CHAT_PEER_WIDTH"] = ""
        self.node = dict(id=SID, parent="p", cwd=str(self.root), realized=True, backedByZmx=True,
                         foregroundShell="zsh", surfaces=[dict(kind="left", paneID="l", backedByZmx=True)])

    def calls(self):
        return [json.loads(line) for line in self.root.joinpath("calls").read_text().splitlines()]

    def command(self, script, *args, stdin="", status=0):
        self.root.joinpath("node").write_text(json.dumps(self.node))
        result = subprocess.run([str(SCRIPTS / script), *args], input=stdin, capture_output=True,
                                cwd=self.root, text=True, env=self.env, timeout=10)
        self.assertEqual(result.returncode, status, (result.stdout, result.stderr))
        return result

    def pair(self, *extra, status=0):
        return self.command("peer-chat-pair.sh", "--session", SID, "--window", WIN, "--cwd", str(self.root),
                            "--topic", "native", "--left", "claude:opus", "--right", "codex:custom", *extra, status=status)

    def test_reject_non_companions_or_wrong_directory_before_writes(self):
        for field, value in (("parent", None), ("hasSplit", True),
                             ("realized", False), ("backedByZmx", False), ("cwd", "/")):
            old = self.node.copy()
            self.node[field] = value
            self.assertIn("error", json.loads(self.pair(status=2).stdout))
            self.node = old
        self.assertTrue(all(args[0] == "tree" for args in self.calls()))

    def launch_pair(self, *extra, ids=("claude-id", "codex-id"), status=0):
        self.root.joinpath("node").write_text(json.dumps(self.node))
        args = ["--session", SID, "--window", WIN, "--cwd", str(self.root), "--topic", "t", *extra]
        with patch.dict(os.environ, self.env), patch.object(mail.recipe, "AGTERMCTL", str(self.stub)), \
                patch.object(mail.recipe, "STATE_DIR", str(self.root)), contextlib.chdir(self.root), \
                contextlib.redirect_stdout(io.StringIO()) as output, contextlib.redirect_stderr(io.StringIO()) as err, \
                patch.object(pair, "registration", side_effect=ids):
            self.assertEqual(status, pair.main(args), (output.getvalue(), err.getvalue()))
        return json.loads(output.getvalue()), err.getvalue()

    def launches(self):
        return [shlex.split(cmd[cmd.index("--command")+1]) for cmd in self.calls() if "--command" in cmd][-2:]

    def test_left_shell_finishes_startup_before_split(self):
        self.node["starting"] = True
        result, _ = self.launch_pair()
        self.assertEqual("started", result["state"])
        self.assertEqual("l", result["left"]["pane_id"])
        self.assertEqual(["tree", "tree", "session"], [cmd[0] for cmd in self.calls()[:3]])
        self.assertEqual(["split", "resize", "restart", "restart"],
                         [cmd[1] for cmd in self.calls() if cmd[0] == "session"])

    def test_top_level_opt_in_requires_and_accepts_only_a_root(self):
        self.launch_pair("--top-level", status=2)
        self.assertEqual(["tree"], [cmd[0] for cmd in self.calls()])
        del self.node["parent"]
        result, _ = self.launch_pair("--top-level")
        self.assertEqual("started", result["state"])
        self.assertEqual(["split", "resize", "restart", "restart"],
                         [cmd[1] for cmd in self.calls() if cmd[0] == "session"])

    def test_busy_left_times_out_without_writes(self):
        self.node.pop("foregroundShell")
        self.node["foreground"] = ["vim"]
        with patch.object(pair, "time") as clock:
            clock.monotonic.side_effect = [0, 0, 9.9, 10]
            result, _ = self.launch_pair(status=2)
        self.assertIn("idle shell", result["error"])
        self.assertEqual(["tree", "tree"], [cmd[0] for cmd in self.calls()])

    def test_replacement_during_left_startup_is_refused(self):
        self.node.update(starting=True, replace=True)
        result, _ = self.launch_pair(status=2)
        self.assertIn("left pane changed", result["error"])
        self.assertEqual(["tree", "tree"], [cmd[0] for cmd in self.calls()])

    def test_success_needs_both_receivers(self):
        result, _ = self.launch_pair(ids=["claude-id", None, "claude-id", "codex-id"])
        self.assertEqual({"state":"started", "session":SID,
                          "left":{"harness":"claude","pane_id":"l","registered":True,"resumed":False},
                          "right":{"harness":"codex","pane_id":"r","registered":True,"resumed":False}}, result)

    def test_resume_uses_saved_ids_in_new_panes(self):
        self.root.joinpath("codex-old.json").write_text('{"session":"gone","pid":0,"thread":"codex-id"}')
        result, _ = self.launch_pair("--left-resume", "claude-id", "--right-resume-pane", "old")
        left, right = self.launches()
        self.assertEqual(["--resume", "claude-id"], left[-2:])
        self.assertIn("--no-daemon", right)
        self.assertIn("AGTERM_PANE_ID=r", right)
        self.assertEqual(["resume", "codex-id", "Reply READY and wait for peer mail. Do not start any task."],
                         right[-3:])
        self.assertTrue(result["left"]["resumed"])
        self.assertTrue(result["right"]["resumed"])

    def test_missing_or_invalid_record_starts_fresh_codex(self):
        for record in (None, "bad", "{}", '{"thread":123}', '{"thread":"--last"}', '{"thread":"a/b"}'):
            with self.subTest(record=record):
                if record:
                    self.root.joinpath("codex-old.json").write_text(record)
                result, _ = self.launch_pair("--left-resume", "claude-id", "--right-resume-pane", "old")
                self.assertTrue(result["left"]["resumed"])
                self.assertFalse(result["right"]["resumed"])
                self.assertIn("READY", self.launches()[1][-1])

    def test_resume_rejects_invalid_selectors_before_split(self):
        for option in ("--left-resume", "--right-resume-pane"):
            for value in ("../old", "x" * 129, "--last", ""):
                with self.subTest(option=option, value=value):
                    self.pair(f"{option}={value}", status=2)
        self.assertFalse(self.root.joinpath("calls").exists())

    def test_wrong_conversation_never_confirms_resume(self):
        self.root.joinpath("codex-old.json").write_text('{"thread":"codex-id"}')
        for side, ids in (("left", ("other", "codex-id")), ("right", ("claude-id", "other"))):
            with self.subTest(side=side):
                result, _ = self.launch_pair("--left-resume", "claude-id", "--right-resume-pane", "old",
                                             ids=ids * 2, status=1)
                self.assertIn(side, result["error"])
                for name in ("left", "right"):
                    self.assertEqual(name != side, result[name]["registered"])
                    self.assertEqual(name != side, result[name]["resumed"])

    def test_width_uses_target_project_and_environment(self):
        self.root.joinpath(".peer-chat.json").write_text('{"peer_width":41}')
        for env, expected in (("", "0.59"), ("28", "0.72")):
            with self.subTest(width=env):
                self.env["PEER_CHAT_PEER_WIDTH"] = env
                self.root.joinpath("fail").touch()
                self.pair(status=1)
                resize = [cmd for cmd in self.calls() if cmd[1] == "resize"][-1]
                self.assertEqual(["--split-ratio", expected], resize[2:4])

    def test_resize_refusal_only_warns(self):
        self.root.joinpath("refuse-resize").touch()
        result, warning = self.launch_pair()
        self.assertEqual("started", result["state"])
        self.assertIn("resize refused", warning)

    def test_partial_launch_reports_both_ids_without_typing(self):
        self.root.joinpath("fail").touch()
        reply = json.loads(self.pair(status=1).stdout)
        self.assertIn("error", reply)
        self.assertEqual(("l","r"), (reply["left"]["pane_id"],reply["right"]["pane_id"]))
        calls = self.calls()
        self.assertTrue(all("a socket" in args and WIN in args for args in calls))
        self.assertEqual(["split","resize","restart","restart"], [cmd[1] for cmd in calls if cmd[0]=="session"])
        resize = next(cmd for cmd in calls if cmd[1] == "resize")
        self.assertEqual(["--split-ratio", "0.68"], resize[2:4])
        left, right = self.launches()
        self.assertIn("opus", left)
        self.assertFalse(any(arg.startswith("PEER_CHAT_NAME=") for arg in left))
        self.assertIn("PEER_CHAT_NAME=codex custom", right)
        self.assertIn("--no-daemon", right)
        self.assertIn("READY", right[-1])

    def test_timeout_preserves_the_registered_side(self):
        self.root.joinpath("node").write_text(json.dumps(self.node))
        args = ["--session", SID, "--window", WIN, "--cwd", str(self.root), "--topic", "t"]
        with patch.dict(os.environ, self.env), patch.object(mail.recipe, "AGTERMCTL", str(self.stub)), \
                contextlib.chdir(self.root), contextlib.redirect_stdout(io.StringIO()) as output, \
                patch.object(pair, "registration", side_effect=lambda sid, pid, agent: pid == "l"), \
                patch.object(pair, "time") as clock:
            clock.monotonic.side_effect = [0, 0, 1, 1, 2, 62]
            self.assertEqual(1, pair.main(args))
        result = json.loads(output.getvalue())
        self.assertTrue(result["left"]["registered"])
        self.assertFalse(result["right"]["registered"])

    def test_unregistered_reader_gets_no_mail_and_no_claim(self):
        self.node.update(hasSplit=True, foreground=["claude"], splitForeground=["codex"])
        self.node["surfaces"].append(dict(kind="right", paneID="r"))
        reply = self.command("peer-chat.py", "--slug", "new", "--stdin", stdin="❓ Run it?", status=2)
        self.assertIn("restart this agent", reply.stderr)
        state = json.loads(self.root.joinpath("tmp/peer-chat/new/state.json").read_text())
        self.assertEqual({}, state["messages"])
        self.assertEqual([], state["asks"])
        self.assertFalse(self.root.joinpath("wire").exists())

    def registered_send(self, *args, status=0):
        self.root.joinpath("node").write_text(json.dumps(self.node))
        path = str(SCRIPTS / "peer-chat-paste.py")
        with patch.dict(os.environ, self.env), patch.object(mail.recipe, "AGTERMCTL", str(self.stub)), \
                contextlib.chdir(self.root), contextlib.redirect_stdout(io.StringIO()) as output, \
                contextlib.redirect_stderr(io.StringIO()) as error, patch.object(mail, "registration", return_value="cid"), \
                patch("sys.argv", [path, *args]), patch("sys.stdin", io.StringIO("❓ Run it?")):
            script = runpy.run_path(path)
            self.assertEqual(status, script["main"](), error.getvalue())
        return output.getvalue()

    def test_mail_arms_timer_and_same_key_never_sends_again(self):
        self.node.update(hasSplit=True, foreground=["claude"], splitForeground=["codex"])
        self.node["surfaces"].append(dict(kind="right", paneID="r"))
        args = ("peer-chat.py", "--slug", "fresh", "--to", "peer", "--stdin", "--key", "same",
                "--blocking", "--deadline", "10m", "--wake", "2m", "--grace", "1m")
        result = json.loads(self.registered_send(*args[1:]))
        self.assertEqual("native-id", result["notification"])
        store = json.loads(self.root.joinpath("tmp/peer-chat/fresh/state.json").read_text())
        self.assertEqual("armed", store["timers"]["left-001"]["phase"])
        record = store["messages"][result["message_id"]]
        self.assertEqual(record["wire"], self.root.joinpath("wire").read_text())
        self.assertEqual("submit_sent", record["state"])
        self.assertIn("#left-001", record["wire"])
        self.registered_send(*args[1:], status=2)
        from peer_chat_state import Store, observe
        evidence = self.root / "received.txt"
        evidence.write_text("Receiver saw the question #left-001 in hook context.\n")
        receipt = observe(Store(self.root / "tmp/peer-chat/fresh/state.json"), result["message_id"],
                          "acknowledged", actor=store["participants"]["right"]["agent_id"], evidence=evidence)
        self.assertEqual("acknowledged", receipt["state"])
        self.assertEqual(1, sum(cmd[:2]==["msg","send"] for cmd in self.calls()))
        self.assertFalse(any(cmd[:2]==["session","type"] for cmd in self.calls()))


if __name__ == "__main__":
    unittest.main()
