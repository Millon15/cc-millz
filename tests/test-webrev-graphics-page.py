"""Drive the built page in WebKit, the engine of agterm's overlay, with a stub agterm bridge.

Needs macOS with swiftc and a process that may start a GUI app, so it skips elsewhere and in the Codex sandbox.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/fixtures/webrev-graphics"
PLUGIN = ROOT / "plugins/annotate-document"
sys.path[:0] = [str(PLUGIN / "scripts/graphics"), str(PLUGIN / "skills/webrev/scripts")]
import webrev
import webrev_graphics as graphics

SCENARIOS = {
    "anchors": (
        "anchors.md",
        "anchors-notes.json",
        ("anchors-annotate.js", "anchors-submit.js"),
    ),
    "keyboard": ("gallery.md", None, ("keyboard.js",)),
    "expanded": ("gallery.md", None, ("expanded.js",)),
    "caption-notes": ("gallery.md", None, ("caption-notes.js",)),
    "hostile": ("hostile.md", None, ("hostile.js",)),
}
CAN_RUN = (
    sys.platform == "darwin"
    and shutil.which("swiftc")
    and not os.environ.get("CODEX_SANDBOX")
)


def write_page(folder, name, document, notes):
    source = (FIXTURES / document).read_text(encoding="utf-8")
    cards = webrev.load_notes(FIXTURES / notes, source) if notes else []
    data = webrev.PageData(
        document, "markdown", source, f"nonce-{name}", title=document, agent_notes=cards
    )
    page = folder / f"{name}.html"
    page.write_text(graphics.build_page(webrev, data), encoding="utf-8")
    return page


def run_scenario(folder, runner, name):
    document, notes, steps = SCENARIOS[name]
    prelude = (FIXTURES / "prelude.js").read_text(encoding="utf-8")
    scripts = []
    for step in steps:
        script = folder / f"{name}-{step}"
        script.write_text(
            prelude + (FIXTURES / step).read_text(encoding="utf-8"), encoding="utf-8"
        )
        scripts.append(str(script))
    page = write_page(folder, name, document, notes)
    done = subprocess.run(
        [str(runner), str(page), str(folder / f"{name}.png"), *scripts],
        capture_output=True,
        text=True,
        timeout=60,
    )
    return [json.loads(line) for line in done.stdout.splitlines()]


@unittest.skipUnless(CAN_RUN, "needs macOS, swiftc and a GUI side")
class PageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        folder = Path(cls.temporary.name)
        runner = folder / "page_runner"
        subprocess.run(
            ["swiftc", str(FIXTURES / "page_runner.swift"), "-o", str(runner)],
            check=True,
            capture_output=True,
        )
        with ThreadPoolExecutor() as pool:
            results = pool.map(
                lambda name: run_scenario(folder, runner, name), SCENARIOS
            )
        cls.results = dict(zip(SCENARIOS, results))

    def test_notes_and_cards_keep_their_lines_over_a_reload(self):
        first, second = self.results["anchors"]
        self.assertEqual(
            (first["state"], first["alt"]), ("ready", "Fig 1: three steps")
        )
        self.assertTrue(first["openForCard"])
        self.assertTrue(first["staysOpen"])
        self.assertEqual(first["notes"], ["10-10", "14-14"])
        self.assertEqual(
            second["notes"],
            [["10-10", "note on the figure"], ["14-14", "note on line 14"]],
        )
        self.assertEqual(second["noteAfterFig"], "10-10")
        self.assertIn("agent-note", second["cardAfterRow13"])
        self.assertEqual(
            second["result"]["notes"],
            [
                {"lines": "10", "text": "note on the figure"},
                {"lines": "14", "text": "note on line 14"},
            ],
        )
        self.assertEqual(
            [(r["lines"], r["picks"]) for r in second["result"]["replies"]],
            [("13", ["yes"])],
        )

    def test_every_kind_draws_and_plain_code_stays_code(self):
        [result] = self.results["keyboard"]
        self.assertEqual(
            {state.rsplit(":", 1)[1] for state in result["states"]},
            {"ready"},
            result["errors"],
        )
        self.assertEqual(len(result["states"]), 11)
        self.assertEqual(result["ascii"], 1)

    def test_keys_skip_folded_rows_and_never_lose_an_editor(self):
        [result] = self.results["keyboard"]
        self.assertEqual(
            [result[k] for k in ("end", "k1", "k2", "j", "home", "pageDown")],
            ["102", "100", "95", "100", "1", "102"],
        )
        self.assertEqual(result["noteOn"], ["102-102"])
        self.assertEqual(result["walked"], "1 3 5 7 16 18 26 28 38 39 40 41 42 44 50")
        self.assertEqual(result["openEnd"], "105")
        self.assertTrue(result["draftStays"])
        self.assertTrue(result["foldedBack"])
        self.assertEqual(result["curAfterFold"], "102")

    def test_a_numbered_map_has_its_list_beside_it(self):
        [result] = self.results["expanded"]
        self.assertTrue(result["sideBySide"])
        self.assertEqual(result["gutterOverlaps"], 0)
        self.assertEqual(result["details"], 5)

    def test_the_expanded_view_keeps_keys_from_the_review(self):
        [result] = self.results["expanded"]
        self.assertEqual((result["zoomed"], result["sentWhileOpen"]), (1.25, 0))
        self.assertTrue(result["closed"] and result["focusBack"])
        self.assertFalse(result["sheetInert"] or result["enterOnButtonOpensNote"])
        self.assertEqual(
            result["pair"],
            ["Fig 1: a save before the fix", "Fig 2: a save after the fix"],
        )

    def test_notes_on_captions_and_details_keep_the_expanded_view(self):
        [result] = self.results["caption-notes"]
        self.assertEqual(
            result["pair"],
            ["Fig 1: a save before the fix", "Fig 2: a save after the fix"],
        )
        self.assertEqual((result["details"], result["notesInDetails"], result["notes"]), (5, 0, 2))

    def test_zoom_and_pan_start_no_note(self):
        [result] = self.results["expanded"]
        self.assertTrue(result["pannable"] and result["noEditorFromButtons"])
        self.assertEqual(result["panned"], [250, 240])
        self.assertFalse(result["dragOpensNote"])

    def test_bad_figures_show_their_source_and_hostile_text_stays_text(self):
        [result] = self.results["hostile"]
        self.assertEqual(result["states"], ["error"] * 4 + ["ready"])
        self.assertEqual(result["open"], [True] * 4 + [False])
        self.assertEqual(result["openAfterClick"], result["open"])
        self.assertEqual(
            (result["pwned"], result["sent"], result["frames"], result["liveMarkup"]),
            (None, 0, 0, 0),
        )


if __name__ == "__main__":
    unittest.main()
