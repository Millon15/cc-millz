"""Verify the page and hook answer without a running terminal."""

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/ask-webrev/scripts"))
import ask_page as ask

STORE, FIELDS = "Which store?", "Which fields?"


def fixture():
    return dict(
        questions=[
            dict(question=STORE, header="Storage", options=[dict(label="JSON"), dict(label="SQL")]),
            dict(question=FIELDS, header="Include", multiSelect=True,
                 options=[dict(label="A, B", preview="~~~\n</script>"), dict(label="C")]),
        ],
        annotations={STORE: dict(notes="X" * 80 + "\r\n~~~py\nincomplete"), FIELDS: dict(notes="Y" * 80 + "\n<div>")},
        answers={STORE: "SQL"}, metadata={"source": "test"},
    )


def payload(page):
    return json.loads(re.search(r'id="doc-data">(.*?)</script>', page.html, re.S)[1])


class PageTests(unittest.TestCase):
    def test_question_limit_belongs_to_claude(self):
        questions = [dict(fixture()["questions"][0], question=f"Q{i}?") for i in range(5)]
        annotations = {item["question"]: dict(notes="x" * 80) for item in questions}
        tool = dict(questions=questions, annotations=annotations)
        self.assertEqual(ask.missing_context(tool), [])
        self.assertEqual(len(ask.build(tool, "demo").cards), 5)

    def test_threshold_and_fallback(self):
        tool = fixture()
        tool["annotations"] = {STORE: dict(notes=" " + "a" * 79), FIELDS: dict(notes="b" * 80)}
        self.assertEqual(ask.missing_context(tool), [STORE])
        self.assertEqual(payload(ask.build(tool, "demo"))["source"].count("Claude gave no context"), 1)
        del tool["annotations"]
        self.assertEqual(ask.missing_context(tool), [STORE, FIELDS])

    def test_malformed_calls(self):
        question = fixture()["questions"][0]
        for tool in [None, {}, {"questions": []}, {"questions": [question] * 2}, {"questions": [None]},
                     {"questions": [dict(question, question=" ")]}, {"questions": [dict(question, options=[{}])]},
                     {"questions": [dict(question, multiSelect=1)]}, dict(fixture(), annotations={FIELDS: []}),
                     {"questions": [dict(question, options=[dict(label="A", preview=3)])]},
                     {"questions": [dict(question, options=[dict(label="A")] * 2)]}]:
            with self.subTest(tool=tool), self.assertRaises(ask.AskError):
                ask.build(tool, "test")

    def test_sections_and_card_anchors(self):
        doc = payload(ask.build(fixture(), "demo"))
        lines = doc["source"].splitlines()
        self.assertEqual(doc["title"], "Questions for demo")
        self.assertIn("> ~~~py", lines)
        self.assertIn("> <div>", lines)
        self.assertIn("    </script>", lines)
        self.assertEqual([n["id"] for n in doc["agent_notes"]], ["A1", "A2"])
        for card in doc["agent_notes"]:
            self.assertEqual(lines[card["lines"][0] - 1], "---")
            self.assertNotIn("preview", card["options"][0])
            self.assertFalse(any(o.get("checked") for o in card["options"]))

    def test_placeholders_and_images_are_data(self):
        tool = fixture()
        marker = ask.SWAPS[0][0] + "__WEBREV_DATA__</script><script>oops"
        tool["annotations"][STORE]["notes"] = marker + "![x](/private/example.png)"
        with patch.object(ask.webrev, "picture_data", side_effect=AssertionError):
            page = ask.build(tool, "__WEBREV_DATA__</title>")
        self.assertEqual(payload(page)["pictures"], {})
        self.assertIn(marker, payload(page)["source"])
        self.assertNotIn("</script><script>oops", page.html)

    def test_network_policy_precedes_the_document_and_images_become_text(self):
        page = ask.build(fixture(), "demo")
        self.assertIn('<meta charset="utf-8">\n<meta http-equiv="Content-Security-Policy" '
                      'content="default-src \'none\'; script-src \'unsafe-inline\'; style-src \'unsafe-inline\'; '
                      'img-src data:; font-src data:">', page.html)
        self.assertLess(page.html.index(ask.CSP), page.html.index("<script"))
        self.assertEqual(page.html.count(ask.IMAGE_TEXT), 1)

    def test_template_drift_refuses_to_render(self):
        template = ask.webrev.TEMPLATE.read_text()
        charset = '<meta charset="utf-8">'
        with tempfile.TemporaryDirectory() as tmp:
            private = Path(tmp) / "template.html"
            for changed in (template.replace(charset, ""), template + charset):
                private.write_text(changed)
                with patch.object(ask.webrev, "TEMPLATE", private), self.assertRaises(RuntimeError):
                    ask.build(fixture(), "demo")

    def test_patch_is_private_and_exact(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tempfile, "tempdir", tmp):
            page = ask.build(fixture(), "demo")
            self.assertEqual(list(Path(tmp).iterdir()), [])
        original = ask.webrev.SHARED.read_text()
        for before, after in ask.SWAPS:
            self.assertEqual(original.count(before), 1)
            self.assertNotIn(before, page.html)
            self.assertEqual(page.html.count(after), 1)
            with tempfile.TemporaryDirectory() as tmp:
                script = Path(tmp) / "shared.js"
                for changed in [original + before, original.replace(before, "")]:
                    script.write_text(changed)
                    with patch.object(ask.webrev, "SHARED", script), self.assertRaises(RuntimeError):
                        ask.build(fixture(), "demo")


class AnswerTests(unittest.TestCase):
    def setUp(self):
        self.tool = fixture()
        self.page = ask.build(self.tool, "demo")
        self.lines = [str(c.lines[0]) for c in self.page.cards]
        self.replies = [dict(id=c.id, lines=str(c.lines[0]), picks=[], text="skipped", deferred=True)
                        for c in self.page.cards]

    def result(self, notes=None):
        raw = dict(path=self.page.path, notes=notes or [], replies=self.replies)
        answer = ask.answer(self.page, json.dumps(raw))
        instructions, context = answer.context.split("\n", 1)
        return answer.updated_input, instructions, json.loads(context)

    def test_all_skipped_stops_and_discards_model_answers(self):
        updated, instructions, context = self.result()
        self.assertIn("Stop and wait", instructions)
        self.assertEqual(updated, dict(questions=self.tool["questions"], metadata=self.tool["metadata"],
                                       answers={STORE: ask.SKIPPED, FIELDS: ask.SKIPPED}, annotations={}))
        for q in context["questions"]:
            self.assertTrue(q["skipped"])
            self.assertEqual(q["text"], "")

    def test_comments_route_to_section_or_whole_page(self):
        second = int(self.lines[0]) + 2
        notes = [dict(lines=None, text="Why?"), dict(lines="1", text="What changed?"),
                 dict(lines=f"{second}-{second + 2}", text="Why not drop it?")]
        updated, instructions, context = self.result(notes)
        self.assertIn("Answer the comments first", instructions)
        self.assertIn("Do not act on a skipped question or do any work that depends on it until the user answers",
                      instructions)
        self.assertEqual(updated["answers"][FIELDS], ask.SKIPPED)
        self.assertEqual(updated["annotations"][STORE]["notes"],
                         '[about the whole page] Why?\n[about "## Storage"] What changed?')
        self.assertIn("Why not drop it?", updated["annotations"][FIELDS]["notes"])
        passages = [None, "## Storage", "## Include\n\n" + "Y" * 80]
        self.assertEqual(context["comments"], [dict(n, question=q, about=a)
                                               for n, q, a in zip(notes, [STORE, STORE, FIELDS], passages)])

    def test_only_long_passages_are_truncated_and_comments_are_never_cut(self):
        comment = "why? " * 200
        for size in (500, 501):
            passage = "z" * size
            self.tool["annotations"][STORE]["notes"] = passage
            self.page = ask.build(self.tool, "demo")
            for card, reply in zip(self.page.cards, self.replies):
                reply["lines"] = str(card.lines[0])
            updated, _, context = self.result([dict(lines="3", text=comment)])
            self.assertEqual(context["comments"][0]["about"], passage if size == 500 else passage[:499] + "…")
            self.assertEqual(context["comments"][0]["text"], comment)
            self.assertIn(comment, updated["annotations"][STORE]["notes"])

    def test_annotations_quote_one_line_of_the_passage(self):
        lines = self.page.lines
        code = str(lines.index("    </script>") + 1)
        updated, _, context = self.result([dict(lines=code, text="why?")])
        self.assertEqual(context["comments"][0]["about"], "</script>")
        self.assertEqual(updated["annotations"][FIELDS]["notes"], '[about "</script>"] why?')
        passage = 'first "quote"\n' + "z" * 160
        self.tool["annotations"][STORE]["notes"] = passage
        self.page = ask.build(self.tool, "demo")
        for card, reply in zip(self.page.cards, self.replies):
            reply["lines"] = str(card.lines[0])
        updated, _, context = self.result([dict(lines="3-4", text="why?")])
        self.assertEqual(context["comments"][0]["about"], passage)
        quote = json.dumps(passage.replace("\n", " ")[:120])
        self.assertEqual(updated["annotations"][STORE]["notes"], f"[about {quote}] why?")

    def test_partial_answer(self):
        self.replies[0].update(picks=["JSON"], text="", deferred=False)
        updated, _, context = self.result()
        self.assertEqual(updated["answers"], {STORE: "JSON", FIELDS: ask.SKIPPED})
        self.assertTrue(context["questions"][1]["skipped"])

    def test_typed_and_multi(self):
        self.replies[0].update(text="skipped", deferred=False)
        self.replies[1].update(picks=["A, B", "C"], text="plus D", deferred=False)
        updated, _, context = self.result()
        self.assertFalse(context["questions"][0]["skipped"])
        self.assertEqual(updated["answers"][STORE], "skipped")
        self.assertEqual(updated["answers"][FIELDS], "A, B, C\nplus D")
        self.assertEqual(context["questions"][1], dict(card="A2", question=FIELDS, picks=["A, B", "C"],
                                                        text="plus D", none=False, skipped=False))

    def test_none_is_an_answer(self):
        self.replies[1].update(none=True, text="", deferred=False)
        updated, _, context = self.result()
        self.assertEqual(updated["answers"][FIELDS], "none of these")
        self.assertTrue(context["questions"][1]["none"])
        self.assertFalse(context["questions"][1]["skipped"])

    def test_bad_comments(self):
        for lines in ["0", "1-999", "1-" + self.lines[1], "2-1", "bad", 1, []]:
            with self.subTest(lines=lines), self.assertRaises(ValueError):
                self.result([dict(lines=lines, text="why")])

    def test_bad_replies(self):
        for change in [dict(none=1), dict(deferred="true"), dict(id="A2"), dict(lines=None), dict(text=""),
                       dict(picks=["SQL"]), dict(extra=True), dict(picks=[{}]), dict(text=1),
                       dict(deferred=False, text="", picks=["bad"]), dict(deferred=False, text="", none=True),
                       dict(deferred=False, text="", picks=["SQL", "JSON"]), dict(deferred=False, text=""),
                       dict(deferred=False, text="other", picks=["JSON"])]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.replies[0] = dict(dict(id="A1", lines=self.lines[0], picks=[], text="skipped", deferred=True), **change)
                self.result()

    def test_wrong_page_and_malformed_json(self):
        other = ask.build(self.tool, "demo")
        for raw in ["{}", "broken", "[]", '{"path":1,"path":2}', json.dumps(dict(path=self.page.path, notes=[], replies=[])),
                    json.dumps(dict(path=other.path, notes=[], replies=self.replies))]:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                ask.answer(self.page, raw)


if __name__ == "__main__":
    unittest.main()
