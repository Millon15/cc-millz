"""Synthetic reader responses, findings and grouping results."""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/essentials/scripts/lib"))
import recall_findings as rf  # noqa: E402


def encoded(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()


def observation(**changes):
    original = dict(
        kind="decision", what="Retain cache", who="owner", s="s001", ref="L5", quote="keep it", speaker="user"
    )
    return {**original, **changes}


def finding(i=1, **changes):
    row = dict(
        observation(),
        id=f"F{i}",
        reason="",
        batch="b1",
        piece="p1",
        source="claude",
        session="first",
        date="2026-01-01",
    )
    return {**row, **changes}


def answer(*records, key="p1", state="findings", reason=""):
    return dict(piece=key, state=state, reason=reason, findings=list(records))


def group(*ids, name="G1", **changes):
    row = dict(
        id=name,
        ids=list(ids),
        title="Cache policy",
        cost="high",
        reversed=False,
        typical=ids[0] if ids else "",
        contradiction="",
    )
    return {**row, **changes}


class Reader(unittest.TestCase):
    def setUp(self):
        self.shown = {"p1": {("s001", "L5"): [("user", "keep\nit yesterday"), ("agent", "agreed")]}}
        self.typed = lambda s, ref: "keep it yesterday"

    def check(self, *rows):
        return rf.check_reader({"pieces": list(rows)}, self.shown, self.typed)

    def test_user_and_agent_on_the_same_line(self):
        user = observation()
        agent = observation(quote="agreed", speaker="agent", who="assistant")
        checked = self.check(answer(user, agent))
        self.assertEqual(
            [dict(row, piece="p1", reason="", id="") for row in [user, agent]], checked.confirmed
        )
        self.assertFalse(checked.again or checked.unconfirmed)
        self.assertNotIn("id", user)

    def test_place_and_speaker_are_checked_inside_the_assigned_piece(self):
        self.shown["p2"] = {("s001", "L4"): [("user", "keep it")]}
        records = [
            observation(ref="L4"),
            observation(s="s002"),
            observation(quote="agreed"),
            observation(speaker="agent"),
            observation(speaker=""),
            observation(quote="yes"),
            observation(quote="Keep it"),
            observation(quote="it keep"),
        ]
        checked = self.check(answer(*records), answer(key="p2", state="nothing", reason="off topic"))
        self.assertEqual(len(records), len(checked.unconfirmed))
        self.assertTrue(all(item["reason"] for item in checked.unconfirmed))
        self.assertFalse(checked.confirmed or checked.again)

    def test_peer_words_and_pasted_spans_are_not_user_quotes(self):
        self.shown["p1"][("s001", "L5")] = [
            ("user", "<pasted_content>keep it</pasted_content> proceed"),
            ("peer", "old decision"),
        ]
        self.typed = lambda *_: "keep it proceed old decision"
        checked = self.check(
            answer(
                observation(),
                observation(quote="old decision"),
                observation(quote="proceed"),
                observation(quote="old decision", speaker="peer"),
            )
        )
        self.assertEqual(["proceed", "old decision"], [f["quote"] for f in checked.confirmed])
        self.assertEqual(2, len(checked.unconfirmed))

    def test_paste_not_closed_in_piece_and_quote_outside_piece(self):
        self.shown["p1"][("s001", "L5")] = [("user", "before <pasted_content>keep it")]
        self.typed = lambda *_: "before keep it after"
        checked = self.check(answer(observation(), observation(quote="after")))
        self.assertEqual(2, len(checked.unconfirmed))

    def test_quote_must_also_be_in_original_typed_text(self):
        self.typed = lambda *_: "old instruction"
        self.assertEqual(1, len(self.check(answer(observation())).unconfirmed))

    def test_unquoted_claim_needs_a_place(self):
        with_place = observation(speaker="", quote="")
        self.assertEqual(1, len(self.check(answer(with_place)).confirmed))
        self.assertEqual(1, len(self.check(answer(dict(with_place, ref="L9"))).unconfirmed))

    def test_unquoted_user_attribution_needs_typed_words_in_both_sources(self):
        paste = '<pasted_content id="42">old notes</pasted_content>'
        for shown, original, expected in (
            (paste, "elsewhere", False),
            (paste + " keep it", " ", False),
            (paste + " keep it", "keep it", True),
            ("<pasted_content>continued", "elsewhere", False),
        ):
            with self.subTest(shown=shown, original=original):
                self.shown["p1"][("s001", "L5")] = [("user", shown)]
                self.typed = lambda *_, value=original: value
                checked = self.check(answer(observation(quote="")))
                self.assertEqual(expected, bool(checked.confirmed))
                self.assertEqual(not expected, bool(checked.unconfirmed))

    def test_invalid_or_missing_piece_does_not_lose_a_valid_sibling(self):
        self.shown.update(p2={}, p3={}, p4={}, p5={})
        checked = self.check(
            answer(observation()),
            answer(key="p2", state="more"),
            answer(key="p3", state="nothing"),
            answer(key="p4"),
            answer(key="p4"),
        )
        self.assertEqual({"p2", "p3", "p4", "p5"}, set(checked.again))
        self.assertEqual(1, len(checked.confirmed))

    def test_unknown_piece_or_malformed_response(self):
        for value in (
            None,
            [],
            {},
            {"pieces": [None]},
            {"pieces": [answer(key="other")]},
            {"pieces": [answer({"what": "guess"})]},
            {"pieces": [answer(observation(kind="bogus"))]},
            {"pieces": [answer(observation(what=" "))]},
            {"pieces": [answer(observation(quote=1))]},
        ):
            with self.subTest(value=value):
                checked = rf.check_reader(value, self.shown, self.typed)
                self.assertEqual(["p1"], list(checked.again))
                self.assertFalse(checked.confirmed or checked.unconfirmed)

    def test_byte_limit_includes_json_punctuation_and_all_fields(self):
        result = {"pieces": [answer(observation(what="雪"))]}
        item = result["pieces"][0]["findings"][0]
        item["what"] += "x" * (16_000 - len(encoded(result)))
        self.assertEqual(16_000, len(encoded(result)))
        self.assertEqual(1, len(rf.check_reader(result, self.shown, self.typed).confirmed))
        item["what"] += "x"
        self.assertIn("p1", rf.check_reader(result, self.shown, self.typed).again)

    def test_keep_complete_pieces_in_return_order_including_the_exact_limit(self):
        self.shown.update(p2=self.shown["p1"], p3=self.shown["p1"])
        rows = [answer(observation(what="雨" * 2000), key=p) for p in ("p3", "p2", "p1")]
        rows[1]["findings"][0]["what"] += "x" * (16_000 - len(encoded({"pieces": rows[:2]})))
        self.assertEqual(16_000, len(encoded({"pieces": rows[:2]})))
        checked = self.check(*rows)
        self.assertEqual(["p3", "p2"], [item["piece"] for item in checked.confirmed])
        self.assertEqual({"p1": "did not fit"}, checked.again)

    def test_oversized_piece_does_not_drop_later_sibling_or_leak_half_a_piece(self):
        self.shown["p2"] = self.shown["p1"]
        checked = self.check(
            answer(observation(), observation(what="雪" * 6000)), answer(observation(), key="p2")
        )
        self.assertEqual(["p2"], [item["piece"] for item in checked.confirmed])
        self.assertEqual({"p1": "did not fit"}, checked.again)


class Grouping(unittest.TestCase):
    def test_continuation_preserves_prior_ids_and_extra_fields(self):
        known = [finding(9), finding(4)]
        new = [finding(id="", reason="bad place"), finding(id="", extra="value")]
        all_rows = rf.number(known, new)
        self.assertEqual(["F9", "F4", "F10", "F11"], [f["id"] for f in all_rows])
        self.assertEqual("value", all_rows[-1]["extra"])
        self.assertEqual("", new[0]["id"])
        self.assertEqual(known, all_rows[:2])
        with self.assertRaises(ValueError):
            rf.number([finding(), finding()], [])

    def test_partition_rejects_malformed_unknown_missing_and_duplicate_members(self):
        for bad in (
            None,
            [None],
            [{}],
            [group()],
            [group("F1")],
            [group("F1", "F2", "F1")],
            [group("F1"), group("F1", "F2")],
            [group("F1", "F3")],
            [group("F1", "F2", typical="F3")],
            [group("F1", "F2", contradiction="F1")],
            [dict(ids=[{}])],
        ):
            with self.subTest(groups=bad):
                self.assertTrue(rf.partition_fault(bad, ["F1", "F2"]))
        self.assertEqual("", rf.partition_fault([group("F2", "F1")], ["F1", "F2"]))
        self.assertEqual("", rf.partition_fault([], []))

    def test_reversal_across_groups_survives_selection(self):
        rows = [
            finding(),
            finding(2, kind="correction", what="Drop cache", quote="drop it", session="second"),
        ]
        groups = [group("F1", reversed=True), group("F2", name="G2", title="Later ruling")]
        cards = rf.cards(groups, rows, [])
        self.assertTrue(cards[0]["reversed"])
        self.assertEqual(["F1", "F2"], [c["typical"] for c in cards])
        body, omitted = rf.fetch([c["typical"] for c in cards], rows)
        self.assertEqual(rows, list(map(json.loads, body.splitlines())))
        self.assertEqual([], omitted)
        self.assertIn("Later ruling", rf.render_file(rows, groups, ["F2 replaced F1"], []))

    def test_counts_sessions_not_lines_and_excludes_quarantine(self):
        rows = [finding(), finding(2), finding(3, source="codex"), finding(4, reason="unknown")]
        groups = [group("F1", "F2", "F3", contradiction="F3")]
        (card,) = rf.cards(groups, rows, [])
        self.assertEqual((2, "F3"), (card["sessions"], card["contradiction"]))
        with self.assertRaises(ValueError):
            rf.cards([group("F1", "F2", "F3", "F4")], rows, [])

    def test_thousands_of_distinct_costly_groups(self):
        rows = [finding(i) for i in range(1, 5001)]
        groups = [
            group(f"F{i}", name=f"G{i}", title=f"Failure {i} 雪", cost="critical") for i in range(1, 5001)
        ]
        cards = rf.cards(groups, rows, [])
        pages = rf.pages(cards)
        self.assertGreater(len(pages), 1)
        self.assertTrue(all(len(encoded(page)) <= 120000 for page in pages))
        self.assertEqual(cards, [card for page in pages for card in page])
        self.assertEqual(5000, len({c["id"] for c in cards}))

    def test_one_huge_group_has_a_short_card_and_a_bounded_fetch(self):
        rows = [finding(i) for i in range(1, 5001)]
        ids = [f["id"] for f in rows]
        (card,) = rf.cards([group(*ids, contradiction=ids[-1])], rows, [])
        self.assertLess(len(encoded(card)), 200)
        order = [card["typical"], card["contradiction"], *ids[1:-1]]
        body, omitted = rf.fetch(order, rows)
        self.assertTrue(omitted)
        self.assertLessEqual(len(body.encode()), 100000)
        self.assertEqual(order, [json.loads(line)["id"] for line in body.splitlines()] + omitted)

    def test_array_size_includes_brackets_and_commas(self):
        cards = [{"id": "G1", "title": "雪"}, {"id": "G2", "title": "雨"}]
        limit = len(encoded(cards))
        self.assertEqual([cards], rf.pages(cards, limit))
        self.assertEqual(2, len(rf.pages(cards, limit - 1)))
        for invalid in (0, 1, False, "100"):
            with self.assertRaises(ValueError):
                rf.pages(cards, invalid)
        with self.assertRaises(ValueError):
            rf.pages([None])

    def test_fetch_skips_oversize_and_unconfirmed_records_without_starving_later_picks(self):
        rows = [finding(what="雨" * 300), finding(2, reason="wrong speaker"), finding(3)]
        body, omitted = rf.fetch(["F1", "F2", "F8", "F3"], rows, len(encoded(rows[-1])) + 1)
        self.assertEqual(rows[-1], json.loads(body))
        self.assertEqual(["F1", "F2", "F8"], omitted)


class Lookup(unittest.TestCase):
    def test_filenames_and_citation_brackets_are_literal_in_file_and_lookup(self):
        name = "recall_findings.py"
        rows = [finding(what=f"{name} [F12]")]
        result = rf.render_file(rows, [], ["Keep [F1]"], [])
        self.assertIn("Keep [F1]", result)
        self.assertIn(f"{name} [F12]", result)
        self.assertIn(f"{name} [F12]", rf.show(rows, [], topic=name))

    def test_every_page_of_an_unsupported_record_keeps_the_warning(self):
        rows = [finding(what="雨" * 6000, reason="bad place")]
        for page in (1, 2):
            result = rf.show(rows, [], ["F1"], page=page)
            self.assertIn("unconfirmed", result.casefold())
            self.assertIn("F1", result)
            self.assertLessEqual(len(result.encode()), 10000)

    def test_markup_in_records_cannot_add_a_heading_or_image(self):
        rows = [finding(what="first\n## new heading\n![picture](image)", who="<img>")]
        result = rf.render_file(rows, [], ["[F1] decision"], [])
        self.assertNotIn("\n## new heading", result)
        self.assertNotIn("![picture]", result)
        self.assertNotIn("<img>", result)
        self.assertIn("F1", result)

    def test_empty_readers_still_leave_a_file_with_the_coverage_gap(self):
        result = rf.render_file([], [], [], ["No reader finished."])
        self.assertIn("No reader finished.", result)
        self.assertIn("No conclusions", result)

    def test_missing_answer_and_quarantine_are_visible(self):
        rows = [finding(), finding(2, reason="unsupported quote")]
        body = rf.render_file(rows, [group("F1")], [], ["One unread piece."])
        self.assertIn("incomplete", body.splitlines()[0])
        self.assertIn("No conclusions", body)
        self.assertIn("One unread piece.", body)
        self.assertIn("claude first 2026-01-01 L5", body)
        self.assertIn("## Unconfirmed", body)
        self.assertLess(body.index("F1"), body.index("## Unconfirmed"))
        self.assertGreater(body.index("F2"), body.index("## Unconfirmed"))
        self.assertIn("Unconfirmed", rf.show(rows, [], ["F2"]))

    def test_topic_matches_heading_and_finding_and_preserves_source(self):
        rows = [finding(what="roll_back"), finding(2, what="other")]
        body = rf.show(rows, [group("F1", title="Payment")], topic="PAYMENT roll_back")
        self.assertIn("F1", body)
        self.assertNotIn("F2", body)
        self.assertIn("No matching", rf.show(rows, [], topic="absent"))
        self.assertIn("F2", rf.show(rows, [], ["F2"]))

    def test_multibyte_record_spans_pages_without_loss(self):
        rows = [finding(what="雪" * 4500)]
        first = rf.show(rows, [], ["F1"])
        self.assertTrue(first.startswith("Page 1 of 2"))
        second = rf.show(rows, [], ["F1"], page=2)
        self.assertTrue(all(len(s.encode()) <= 10000 for s in (first, second)))
        self.assertEqual(4500, (first + second).count("雪"))
        with self.assertRaises(ValueError):
            rf.show(rows, [], ["F1"], page=3)

    def test_invalid_lookups(self):
        for bad in (
            {},
            {"ids": ["F1"], "topic": "both"},
            {"ids": ["F2"]},
            {"topic": "x", "page": 0},
            {"topic": "x", "page": True},
            {"topic": "x", "limit": 2},
        ):
            with self.assertRaises(ValueError):
                rf.show([finding()], [], **bad)


if __name__ == "__main__":
    unittest.main()
