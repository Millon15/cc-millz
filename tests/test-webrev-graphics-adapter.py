"""The graphics adapter patches the vendored page in memory and never costs the user the review."""

import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.dont_write_bytecode = True
PLUGIN = Path(__file__).resolve().parents[1] / "plugins/annotate-document"
sys.path[:0] = [str(PLUGIN / "scripts/graphics"), str(PLUGIN / "skills/webrev/scripts")]
import webrev
import webrev_graphics as graphics

DIAGRAM = "# Plan\n\n```mermaid\nflowchart TB\n  A --> B\n```\n"
CHART = '# Plan\n\n```chart\n{"form": "bars", "title": "t", "unit": "s", "rows": [["a", 1]]}\n```\n'
WORKER = 'id="fig-worker"'


def page_data(source, kind="markdown"):
    return webrev.PageData("plan.md", kind, source, "nonce", title="Plan")


def build(source, kind="markdown"):
    errors = io.StringIO()
    with contextlib.redirect_stderr(errors):
        page = graphics.build_page(webrev, page_data(source, kind))
    return page, errors.getvalue()


def vendored(source, kind="markdown"):
    return webrev.build_page(page_data(source, kind))


class AdapterTests(unittest.TestCase):
    def test_every_marker_still_matches_the_vendored_page(self):
        template = webrev.TEMPLATE.read_text(encoding="utf-8")
        markers = [marker for marker, _ in graphics.script_patches("")] + [
            graphics.HEAD_END,
            graphics.DOC_DATA,
        ]
        self.assertEqual(
            {marker: template.count(marker) for marker in markers},
            dict.fromkeys(markers, 1),
        )

    def test_every_script_patch_changes_its_marker(self):
        for marker, replacement in graphics.script_patches("// script"):
            self.assertNotEqual(marker, replacement)

    def test_a_diagram_carries_the_library_and_a_chart_does_not(self):
        diagram, diagram_errors = build(DIAGRAM)
        chart, chart_errors = build(CHART)
        self.assertIn(WORKER, diagram)
        self.assertNotIn(WORKER, chart)
        self.assertIn("startFigures();", chart)
        self.assertLess(len(chart), len(vendored(CHART)) + 60_000)
        self.assertEqual((diagram_errors, chart_errors), ("", ""))

    def test_the_worker_document_is_inert_json_with_a_closed_policy(self):
        payload = re.search(WORKER + r">(.*?)</script>", build(DIAGRAM)[0], re.S)[1]
        self.assertNotIn("<", payload)
        document = json.loads(payload)
        self.assertIn("default-src 'none'", document)
        self.assertNotIn("/*__MERMAID__*/", document)

    def test_a_page_without_figures_is_the_vendored_page(self):
        for source, kind in (
            ("# Plan\n\n```text\n+--+\n```\n", "markdown"),
            ("```js\nmermaid\n```\n", "markdown"),
            (DIAGRAM, "text"),
        ):
            self.assertEqual(build(source, kind), (vendored(source, kind), ""))

    def test_a_fence_shown_inside_another_fence_is_not_a_figure(self):
        sample = "```mermaid\nflowchart LR\n```\n"
        for source in (
            f"````text\n{sample}````\n",
            f"~~~text\n{sample}~~~\n",
            "```text\nwrite ```mermaid to start one\n```\n",
            "> ````text\n> ```mermaid\n> ```\n> ````\n",
            "text ```mermaid\n",
        ):
            with self.subTest(source):
                self.assertEqual(graphics.figure_kinds(source), set())

    def test_every_real_figure_fence_is_found(self):
        for source in (
            "~~~~ mermaid title\nx\n~~~~\n",
            "> - item\n>\n>   ```mermaid\n>   x\n>   ```\n",
            "1. ```mermaid\n   x\n   ```\n",
            "```text\nx\n```\r\n\n```mermaid\nx\n```\n",
            "> ```text\n> never closed\n\n```mermaid\nx\n```\n",
            "- ```text\n  never closed\n\n```mermaid\nx\n```\n",
            "    ```\n\n```mermaid\nx\n```\n",
        ):
            with self.subTest(source):
                self.assertEqual(graphics.figure_kinds(source), {"mermaid"})

    def test_the_switch_turns_the_layer_off(self):
        with patch.dict("os.environ", WEBREV_GRAPHICS="off"):
            self.assertEqual(build(DIAGRAM), (vendored(DIAGRAM), ""))

    def test_a_replaced_build_page_does_not_recurse(self):
        with patch.object(
            webrev, "build_page", lambda data: graphics.build_page(webrev, data)
        ):
            self.assertIn("Plan", webrev.build_page(page_data("# Plan\n")))
            self.assertIn(WORKER, webrev.build_page(page_data(DIAGRAM)))

    def test_a_drifted_marker_costs_the_figures_and_not_the_review(self):
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", suffix=".html"
        ) as changed:
            changed.write(
                webrev.TEMPLATE.read_text(encoding="utf-8").replace(
                    "let paging = 0;", "let paging = 1;"
                )
            )
            changed.flush()
            with patch.object(webrev, "TEMPLATE", Path(changed.name)):
                page, errors = build(DIAGRAM)
                self.assertEqual(page, vendored(DIAGRAM))
        self.assertRegex(
            errors, r"^webrev: graphics off: webrev changed, expected exactly one .*\n$"
        )

    def test_a_missing_library_costs_the_figures_and_not_the_review(self):
        with patch.object(graphics, "MERMAID", Path("/nonexistent/mermaid.js")):
            page, errors = build(DIAGRAM)
        self.assertEqual(page, vendored(DIAGRAM))
        self.assertTrue(errors.startswith("webrev: graphics off: "))

    def test_document_text_never_becomes_markup(self):
        page, _ = build(
            DIAGRAM
            + "\n</script><script>alert(1)</script> __WEBREV_TITLE__ /*__MERMAID__*/\n"
        )
        self.assertNotIn("<script>alert(1)", page)
        data = json.loads(re.search(r'id="doc-data">(.*?)</script>', page, re.S)[1])
        self.assertIn("__WEBREV_TITLE__ /*__MERMAID__*/", data["source"])


if __name__ == "__main__":
    unittest.main()
