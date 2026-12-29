#!/usr/bin/env python3
"""The page that ends an autopilot run: two sections, escaped text, held actions first."""

import re
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/autopilot/scripts"))
import report

RUN = dict(schema=1, session="11111111-2222", task="Move the retry limit", cwd="/work/client",
           started_at="2026-01-02T03:04:05Z", state="active", waiting=None)
SUMMARY = dict(request="move the retry limit into the config", outcome="Both callers read the limit from the config.",
               done=["`src/client.py` reads the limit"], proof=["12 tests pass"], open=["The batch job was not run"])


def decided(number, **fields):
    return {"id": f"D{number}", "kind": "decided", "question": f"Question {number}?", "choice": f"Choice {number}",
            "why": f"Reason {number}", "by": "evidence", **fields}


def held(number, **fields):
    return {"id": f"D{number}", "kind": "held", "question": f"Question {number}?", "choice": "Not done",
            "why": "It changes production", "needs": f"Approve step {number}", **fields}


class Outline(HTMLParser):
    """Tags must balance, and the headings and their text are what a reader navigates by."""

    VOID = {"meta"}

    def __init__(self, page):
        super().__init__()
        self.open, self.headings = [], []
        self.feed(page)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag not in self.VOID:
            self.open.append(tag)
        if tag in ("h2", "h3"):
            self.headings.append([tag, ""])

    def handle_endtag(self, tag):
        assert self.open.pop() == tag, f"unbalanced {tag}"

    def handle_data(self, data):
        if self.open and self.open[-1] in ("h2", "h3"):
            self.headings[-1][1] += data


class ReportTest(unittest.TestCase):
    def page(self, *decisions, **summary):
        return report.build(RUN, list(decisions), {**SUMMARY, **summary})

    def headings(self, page, tag):
        return [text for name, text in Outline(page).headings if name == tag]

    def test_two_sections_with_or_without_decisions(self):
        for decisions in ([], [decided(1), held(2)]):
            with self.subTest(len(decisions)):
                page = self.page(*decisions)
                self.assertEqual(self.headings(page, "h2"), ["1. The task", "2. Key decisions and why"])
                self.assertEqual(Outline(page).open, [])

    def test_held_actions_come_first_and_say_what_is_needed(self):
        page = self.page(decided(1), held(2), decided(3), held(4))
        self.assertEqual(self.headings(page, "h3"), ["Question 2?", "Question 4?", "Question 1?", "Question 3?"])
        self.assertIn("Approve step 2", page)
        self.assertIn("2 waiting for you, 2 taken without you.", page)

    def test_a_replaced_decision_is_left_out(self):
        page = self.page(decided(1), decided(2, replaces="D1"))
        self.assertEqual(self.headings(page, "h3"), ["Question 2?"])
        self.assertIn("1 taken without you.", page)

    def test_a_decision_that_replaces_a_held_action_says_so(self):
        page = self.page(held(1), decided(2, replaces="D1", by="peer", views=[dict(who="Peer", said="Go on")]))
        self.assertIn("This was waiting for you before", page)
        self.assertIn("Question 1?", page)
        self.assertNotIn("This was waiting for you before", self.page(decided(1), decided(2, replaces="D1")))

    def test_every_field_is_escaped(self):
        evil = "<script>alert(1)</script>"
        decision = decided(1, question=evil, choice=evil, why=evil, by="peer", undo=evil, evidence=[evil, f"`{evil}`"],
                           views=[dict(who=evil, said=evil)], rejected=[dict(option=evil, why=evil)])
        page = report.build({**RUN, "task": evil, "cwd": evil}, [decision, held(2, needs=evil)],
                            dict(request=evil, outcome=evil, done=[evil], proof=[evil], open=[evil]))
        self.assertNotIn("<script", page)
        self.assertGreaterEqual(page.count("&lt;script&gt;"), 16)

    def test_a_link_cannot_leave_its_attribute(self):
        page = self.page(decided(1, evidence=['https://example.com/a"onclick="x', "javascript:alert(1)"]))
        self.assertIn('<a href="https://example.com/a">', page)
        self.assertEqual(re.findall(r"<a [^>]*onclick", page), [])
        self.assertNotIn('href="javascript', page)

    def test_code_and_addresses_become_markup(self):
        page = self.page(decided(1, why="See https://example.com/pr/7. Then run `make test`."))
        self.assertIn('<a href="https://example.com/pr/7">https://example.com/pr/7</a>. Then', page)
        self.assertIn("<code>make test</code>", page)

    def test_who_settled_it_and_what_they_said(self):
        page = self.page(decided(1, by="expert", views=[dict(who="Fable 5.2, high", said="Prefers the config")]))
        self.assertIn("Settled with the expert", page)
        self.assertIn("Fable 5.2, high: Prefers the config", page)

    def test_an_empty_list_leaves_no_heading(self):
        page = self.page(open=[], done=None)
        self.assertNotIn("Not done or not checked", page)
        self.assertNotIn("What was done", page)

    def test_the_page_loads_nothing(self):
        self.assertEqual(re.findall(r"<(?:link|img|script|iframe)|url\(|@import", self.page(decided(1))), [])


if __name__ == "__main__":
    unittest.main()
