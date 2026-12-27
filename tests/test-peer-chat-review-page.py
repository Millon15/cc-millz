#!/usr/bin/env python3
"""Exercise the bundled webrev renderer and proposal decisions without opening a real overlay."""

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "plugins/peer-chat/scripts/peer-chat-review-page.py"
spec = importlib.util.spec_from_file_location("review_page", SCRIPT)
review = importlib.util.module_from_spec(spec)
sys.dont_write_bytecode = True
spec.loader.exec_module(review)
SOURCE = "# Proposal\n\nUse local or remote storage.\n\n```html\n</script>\n```\n"
CARD = dict(kind="question", text="Which storage?", lines="3",
            options=[dict(label="local", recommended=True), dict(label="remote")])
DECISION = dict(id="A1", lines=None, picks=["Implement it as written"], text="")
PICK = dict(id="A2", lines="3", picks=["local"], text="")
NOTE = dict(lines="3", text="Why?")


class ReviewPageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.topic = Path(tmp.name).resolve()
        self.proposal = self.topic / "proposal-v2.md"
        self.proposal.write_text(SOURCE)
        self.digest = hashlib.sha256(self.proposal.read_bytes()).hexdigest()
        self.cards = self.topic / "choices.json"
        self.cards.write_text(json.dumps([CARD]))
        self.args = ["--proposal", str(self.proposal), "--topic-dir", str(self.topic),
                     "--pane", "left", "--sha256", self.digest]
        self.env = dict(AGTERM_SESSION_ID="S", AGTERM_SOCKET="/tmp/test.sock", CODEX_THREAD_ID="T")
        self.answer = dict(path=str(self.proposal), notes=[], replies=[DECISION])
        self.guard = self.mock("on_shared_codex", False)
        self.ctl = self.mock("agtermctl", subprocess.CompletedProcess([], 0, '{"result":{"pageID":"P"}}', ""))
        self.wait = self.mock("wait_outcome", None)
        self.wait.side_effect = lambda *_: ("submitted", json.dumps(self.answer))

    def mock(self, name, result):
        p = patch.object(review.webrev, name, return_value=result)
        self.addCleanup(p.stop)
        return p.start()

    def invoke(self, *args, code=0):
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.dict(os.environ, self.env, clear=True), patch.object(sys, "argv", [str(SCRIPT), *args]), \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            actual = review.main()
        self.assertEqual(actual, code, stderr.getvalue())
        if code:
            self.assertFalse(stdout.getvalue())
            return stderr.getvalue()
        return json.loads(stdout.getvalue())

    def start(self, *extra, code=0):
        return self.invoke(*self.args, *extra, code=code)

    def with_choice(self, pick=PICK, code=0):
        self.answer["replies"] = [DECISION, pick]
        return self.start("--cards", str(self.cards), code=code)

    def test_preview_embeds_inert_source_and_questions(self):
        (self.topic / "99-right-data.out").touch()
        output = self.start("--cards", str(self.cards), "--no-open")
        page = Path(output["page"])
        self.assertEqual(page.name, "100-left-review-v2.html")
        self.assertFalse(output["clean"])
        self.assertIsNone(output["comments"])
        html = page.read_text()
        self.assertNotIn(SOURCE, html)
        payload = json.loads(re.search(r'id="doc-data">(.*?)</script>', html)[1])
        self.assertEqual(payload["source"], SOURCE)
        self.assertEqual([card["id"] for card in payload["agent_notes"]], ["A1", "A2"])
        self.assertEqual(payload["pictures"], {})
        self.ctl.assert_not_called()
        self.invoke("--wait", output["record"], code=2)

    def test_chart_proposal_keeps_source_and_loads_only_chart_assets(self):
        source = '# Proposal\n\n```chart\n{"form":"bars","title":"Size","unit":"KB","rows":[["A",3]]}\n```\n'
        self.proposal.write_text(source)
        self.args[-1] = hashlib.sha256(self.proposal.read_bytes()).hexdigest()
        page = Path(self.start("--no-open")["page"]).read_text()
        self.assertIn("const renderChart", page)
        self.assertNotIn('id="fig-worker"', page)
        payload = json.loads(re.search(r'id="doc-data">(.*?)</script>', page)[1])
        self.assertEqual(payload["source"], source)

    def test_clean_implement_and_private_files(self):
        output = self.with_choice()
        self.assertTrue(output["clean"])
        self.assertEqual(output["decision"], "implement")
        self.assertEqual(output["sha256"], self.digest)
        self.assertEqual(output["page_id"], "P")
        record = json.loads(Path(output["record"]).read_text())
        for path in [record["raw"], output["record"], output["page"], output["comments"]]:
            self.assertEqual(stat.S_IMODE(Path(path).stat().st_mode), 0o600)
        comments = json.loads(Path(output["comments"]).read_text())
        self.assertEqual(comments["replies"][1], dict(PICK, question=CARD["text"], deferred=False))
        self.assertEqual(Path(output["comments"]).name, "02-user-comments-v2.json")
        self.assertIn("--js", self.ctl.call_args.args)
        self.assertEqual(self.ctl.call_args.args[-3:], ("--target", "S", "--json"))
        self.wait.assert_called_once_with("P", "S", "")

    def test_only_decision_needed_without_choices(self):
        self.assertTrue(self.start()["clean"])
        for decision in [dict(DECISION, picks=["Revise it with my comments"]),
                         dict(DECISION, picks=[], text="Implement it as written")]:
            self.answer["replies"] = [decision]
            result = self.start()
            self.assertEqual(result["decision"], "revise")
            self.assertFalse(result["clean"])

    def test_notes_free_text_and_alternatives_require_revision(self):
        for alt in [dict(PICK, picks=["remote"]), dict(PICK, text="local", picks=[])]:
            self.assertFalse(self.with_choice(alt)["clean"])
        self.answer["notes"] = [NOTE]
        self.assertFalse(self.with_choice()["clean"])
        self.cards.write_text(json.dumps([dict(CARD, options=[dict(label="local")])]))
        self.answer["notes"] = []
        self.assertFalse(self.with_choice()["clean"])

    def test_multiselect_none_is_retained(self):
        self.cards.write_text(json.dumps([dict(CARD, multi=True)]))
        result = self.with_choice(dict(PICK, picks=[], none=True))
        self.assertFalse(result["clean"])
        self.assertTrue(json.loads(Path(result["comments"]).read_text())["replies"][1]["none"])

    def test_deferral_needs_a_file_note(self):
        self.answer["replies"] = [dict(DECISION, deferred=True, text="no choice yet, see the file note", picks=[])]
        self.start(code=1)
        self.answer["notes"] = [dict(NOTE, lines=None)]
        output = self.start()
        self.assertEqual(output["decision"], "deferred")
        self.assertFalse(output["clean"])

    def test_bad_cards_never_open(self):
        for card in [dict(CARD, kind="remark"), dict(CARD, lines="200"),
                     dict(CARD, options=[dict(label="absent")]),
                     dict(CARD, multi=True, options=[dict(label="local", checked=True)]),
                     dict(CARD, text="[link](file%2Epng)"),
                     dict(CARD, options=[dict(label="local", description="![picture](a.jpg)")])]:
            with self.subTest(card=card):
                self.cards.write_text(json.dumps([card]))
                self.start("--cards", str(self.cards), code=2)
        self.ctl.assert_not_called()

    def test_digest_and_name_checked_before_open(self):
        self.start("--sha256", "f" * 64, code=2)
        self.start("--proposal", str(self.cards), code=2)
        self.ctl.assert_not_called()

    def test_changed_proposal_preserves_feedback_without_approval(self):
        def change(*args):
            self.proposal.write_text("changed")
            return "submitted", json.dumps(self.answer)
        self.wait.side_effect = change
        self.assertIn("mismatch", self.start(code=2))
        self.assertTrue(list(self.topic.glob("*-user-comments-*.json")))

    def test_malformed_answers_fail_before_comments(self):
        for bad in ["{", "{}", "[]", "null", '{"notes":[],"notes":[]}', json.dumps(dict(self.answer, path="another.md")),
                    json.dumps(dict(self.answer, notes=[dict(NOTE, lines="12")])),
                    json.dumps(dict(self.answer, replies=[]))]:
            self.wait.side_effect = None
            self.wait.return_value = ("submitted", bad)
            self.start(code=1)
        self.assertFalse(list(self.topic.glob("*-user-comments-*.json")))

    def test_wrong_or_conflicting_choices_are_refused(self):
        for change in [dict(id="A1"), dict(lines="1"), dict(picks=["other"]), dict(picks=["local", "remote"]),
                       dict(picks=[]), dict(text="but edit"), dict(none=True), dict(deferred=1)]:
            self.with_choice(dict(PICK, **change), code=1)
        self.assertFalse(list(self.topic.glob("*-user-comments-*.json")))

    def test_dismissal_and_failure_are_distinct(self):
        self.wait.side_effect = [("dismissed", ""), ("error", "no such page")]
        self.assertIn("dismissed", self.start(code=3))
        self.assertIn("no such page", self.start(code=1))
        self.ctl.return_value = subprocess.CompletedProcess([], 1, "", "occupied")
        self.assertIn("occupied", self.start(code=1))
        self.assertFalse(list(self.topic.glob("*-user-comments-*.json")))

    def test_kill_during_open_leaves_a_record_and_cannot_relaunch(self):
        def interrupt(*args):
            record = next(self.topic.glob("*-review-*.json"))
            self.assertIn(str(record), sys.stderr.getvalue())
            self.assertIsNone(json.loads(record.read_bytes())["page_id"])
            raise KeyboardInterrupt

        self.ctl.side_effect = interrupt
        with self.assertRaises(KeyboardInterrupt):
            self.start()
        record = next(self.topic.glob("*-review-*.json"))
        self.assertIn("missing page ID", self.invoke("--wait", str(record), code=2))
        self.ctl.assert_called_once()
        self.wait.assert_not_called()

    def test_refusal_marks_the_record_as_closed(self):
        self.ctl.return_value = subprocess.CompletedProcess([], 1, "", "occupied")
        self.start(code=1)
        record = next(self.topic.glob("*-review-*.json"))
        self.assertIn("no page to resume", self.invoke("--wait", str(record), code=2))
        self.ctl.assert_called_once()
        self.wait.assert_not_called()

    def interrupted(self):
        with patch.object(review.webrev, "wait_outcome", side_effect=KeyboardInterrupt), \
                self.assertRaises(KeyboardInterrupt):
            self.start()
        return next(self.topic.glob("*-review-*.json"))

    def test_interrupted_wait_resumes_same_page(self):
        record = self.interrupted()
        self.assertTrue(self.invoke("--wait", str(record))["clean"])
        self.ctl.assert_called_once()
        self.wait.assert_called_once_with("P", "S", "")

    def test_raw_result_replays_after_interruption(self):
        with patch.object(review, "validate", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.start()
        record = next(self.topic.glob("*-review-*.json"))
        result = self.invoke("--wait", str(record))
        self.assertTrue(result["clean"])
        self.assertEqual(result, self.invoke("--wait", str(record)))
        self.wait.assert_called_once()

    def test_wrong_page_record_never_waits(self):
        record = self.interrupted()
        data = json.loads(record.read_text())
        for page_id in [None, "another"]:
            record.write_text(json.dumps(dict(data, page_id=page_id)))
            self.invoke("--wait", str(record), code=2)
        self.wait.assert_not_called()

    def test_shared_codex_is_refused_on_both_routes_before_clearing_thread(self):
        record = self.interrupted()
        self.guard.side_effect = lambda: os.environ["CODEX_THREAD_ID"] == "T"
        self.start(code=1)
        self.invoke("--wait", str(record), code=1)
        self.ctl.assert_called_once()
        self.wait.assert_not_called()

    def test_outside_agterm(self):
        self.env.clear()
        self.assertIn("not inside agterm", self.start(code=2))


if __name__ == "__main__":
    unittest.main()
