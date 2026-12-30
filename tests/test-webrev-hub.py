"""Drive all three review launchers through their public CLIs, with a simulated agterm and hub."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PLUGINS = ROOT / "plugins"
spec = importlib.util.spec_from_file_location("ask_fixture", ROOT / "tests/test-ask-webrev-hook.py")
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)

HUB = """#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
assert sys.argv[1] == "page"
args = dict(zip(sys.argv[2::2], sys.argv[3::2]))
html = Path(args["--html"]).read_text()
assert Path("slot").read_text() == args["--overlay-page"]
assert html == Path("page.html").read_text()
cards = Path(args["--cards"])
assert not (cards.stat().st_mode & 0o077)
args["cards"] = json.loads(cards.read_text())
with open("registered","a") as log:
    print(json.dumps(args), file=log)
sys.exit(int(os.getenv("HUB_EXIT", "0")))
"""


class Review(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir="/tmp", ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.terminal = fixture.FakeAgterm(self.root)
        self.addCleanup(self.terminal.server.close)
        self.terminal.outcomes = [("submitted", "native result")]
        self.env = dict(PATH=str(self.root) + os.pathsep + os.environ["PATH"], HOME=str(self.root),
                        TMPDIR=str(self.root), FAKE_AGTERM=str(self.root), AGTERMCTL=str(self.terminal.cli),
                        AGTERM_SOCKET=str(self.terminal.path), AGTERM_SESSION_ID=fixture.SESSION,
                        AGTERM_PANE_ID="local-pane", AGTERM_WINDOW_ID="W1", CLAUDE_CODE_SESSION_ID="test-run",
                        PYTHONDONTWRITEBYTECODE="1")
        self.hub = self.root / "hub"
        self.hub.write_text(HUB)
        self.hub.chmod(0o700)
        self.file = self.root / "proposal-v1.md"
        self.file.write_text("# Hello\n\nWhat about </script>?\n")

    def launch(self, entry, *args, stdin="", expected=0):
        p = subprocess.run([sys.executable, "-B", PLUGINS / entry, *args], cwd=self.root, env=self.env,
                           text=True, input=stdin, capture_output=True, timeout=12)
        self.assertEqual(p.returncode, expected, p.stderr)
        return p

    def registered(self):
        line, = (self.root / "registered").read_text().splitlines()
        result = json.loads(line)
        self.assertEqual(fixture.PAGE, result["--overlay-page"])
        self.assertFalse(Path(result["--cards"]).exists())
        return result

    def test_review_copies_resolved_questions_and_keeps_the_result(self):
        notes = self.root / "cards.json"
        notes.write_text(json.dumps([dict(kind="question", text="Сейчас?", lines="1-3",
                                          options=[dict(label="Go", recommended=True), dict(label="Later")])]))
        p = self.launch("annotate-document/scripts/webrev.py", "review", self.file, "--pane", "right",
                        "--notes", notes, "--title", "Review of draft")
        self.assertEqual("native result", p.stdout)
        result = self.registered()
        self.assertEqual("right", result["--overlay-pane"])
        self.assertEqual("Review of draft", result["--title"])
        card, = result["cards"]
        self.assertEqual(("A1", [1,3], "Сейчас?", False), (card["id"], card["lines"], card["text"], card["multi"]))
        self.assertTrue(card["options"][0]["recommended"])

    def test_registration_failure_preserves_native_html_review(self):
        self.env["HUB_EXIT"] = "1"
        page = self.file.with_suffix(".html")
        page.write_text("<b>Example</b>")
        p = self.launch("annotate-document/scripts/webrev.py", "review", page, "--render")
        self.assertEqual("native result", p.stdout)
        self.assertEqual([], self.registered()["cards"])
        self.assertIn("could not register", p.stderr)

    def test_no_registration_before_an_overlay_opens(self):
        (self.root / "refuse").touch()
        self.launch("annotate-document/scripts/webrev.py", "review", self.file, expected=1)
        self.assertFalse((self.root / "registered").exists())

    def test_ask_user_question(self):
        self.terminal.submit(A1=dict(picks=["sqlite"], text=""))
        payload = fixture.HookTest().payload()
        p = self.launch("ask-webrev/scripts/ask-webrev.py", "question", stdin=json.dumps(payload))
        self.assertTrue(p.stdout, p.stderr)
        result = self.registered()
        self.assertEqual("session", result["--overlay-pane"])
        self.assertEqual(fixture.QUESTION, result["cards"][0]["text"])
        self.assertEqual("allow", json.loads(p.stdout)["hookSpecificOutput"]["permissionDecision"])

    def test_proposal_registers_only_once_even_after_resume(self):
        value = dict(path=str(self.file), notes=[], replies=[
            dict(id="A1", lines=None, picks=["Revise it with my comments"], text="")])
        self.terminal.outcomes = [("submitted", json.dumps(value))]
        entry = "peer-chat/scripts/peer-chat-review-page.py"
        p = self.launch(entry, "--proposal", self.file, "--sha256", hashlib.sha256(self.file.read_bytes()).hexdigest(),
                        "--topic-dir", self.root, "--pane", "left")
        self.launch(entry, "--wait", json.loads(p.stdout)["record"])
        self.assertEqual("session", self.registered()["--overlay-pane"])
        self.assertEqual("A1", self.registered()["cards"][0]["id"])


if __name__ == "__main__":
    unittest.main()
