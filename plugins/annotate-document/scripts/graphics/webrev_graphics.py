"""Add diagrams and charts to a webrev page without editing the vendored webrev files."""

import json
import os
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
MERMAID = HERE / "vendor/mermaid-11.17.2.min.js"
FIGURE_KINDS = {"mermaid", "chart"}
FENCE = re.compile(
    r"(?P<prefix>[ >]*(?:(?:[-*+]|\d{1,9}[.)])[ >]+)*)(?P<run>`{3,}(?=[^`]*$)|~{3,})(?P<info>.*)"
)

HEAD_END = "</head>"
DOC_DATA = '<script type="application/json" id="doc-data">'
SCRIPT_START = "  let paging = 0;"
FENCE_RULE = "r.fence = (tk, i) => codeHTML(tk[i].content, tk[i].map[0] + 2, tk[i].info.trim().split(/\\s+/)[0]);"
KEY_OF = "  const keyOf = (el) => el.dataset.ls + '-' + el.dataset.le;"
LAYOUT_RECT = "      const rect = el.getBoundingClientRect();"
WALK_STOPS = "(!el.classList.contains('agent-note') ? [el] : off ? [] : cardStops(el))"
FOLLOW_PAGE = "setCur(blocks.find(inView) || blocks.findLast("
PAGE_EDGE = "setCur(blocks[dir > 0 ? blocks.length - 1 : 0]);"
HOME_END = "setCur(blocks[end ? blocks.length - 1 : 0], false);"
RESTORED = "  for (const k of notes.keys()) renderNote(k);"


def closes(fence, opened):
    return (
        not fence["info"].strip()
        and not fence["prefix"].strip(" >")
        and fence["run"].startswith(opened["run"])
    )


def is_outside(fence, opened):
    """Tell whether a fence starts left of the open one, so the quote or list holding that one has ended."""
    return position(fence) < position(opened)


def position(fence):
    return fence["prefix"].count(">"), len(fence["prefix"])


def figure_kinds(source):
    """Return the figure kinds source opens a fence for, leaving out samples inside other fences."""
    kinds = set()
    opened = None
    for line in source.splitlines():
        fence = FENCE.fullmatch(line.expandtabs(4))
        if not fence:
            continue
        if opened and closes(fence, opened):
            opened = None
        elif not opened or is_outside(fence, opened):
            opened = fence
            kinds.update(FIGURE_KINDS.intersection(fence["info"].split()[:1]))
    return kinds


def script_patches(script):
    return (
        (SCRIPT_START, f"{SCRIPT_START}\n{script}"),
        (
            FENCE_RULE,
            FENCE_RULE.replace("codeHTML(", "figureHTML(tk[i], codeHTML(", 1)[:-1]
            + ");",
        ),
        (KEY_OF, f"  arrangeMaps();\n{KEY_OF}"),
        (
            LAYOUT_RECT,
            f"      band.hidden = g.hidden = isFolded(el);\n      if (g.hidden) continue;\n{LAYOUT_RECT}",
        ),
        (WALK_STOPS, WALK_STOPS.replace("? [el] :", "? (isFolded(el) ? [] : [el]) :")),
        (FOLLOW_PAGE, FOLLOW_PAGE.replace("blocks", "shownBlocks()")),
        (PAGE_EDGE, "setCur(shownBlocks().at(dir > 0 ? -1 : 0));"),
        (HOME_END, "setCur(shownBlocks().at(end ? -1 : 0), false);"),
        (RESTORED, f"{RESTORED}\n  startFigures();"),
    )


def replace_once(source, marker, replacement):
    if source.count(marker) != 1:
        raise RuntimeError(f"webrev changed, expected exactly one {marker.strip()!r}")
    return source.replace(marker, replacement)


def inline_asset(path, closing_tag):
    text = path.read_text(encoding="utf-8")
    if closing_tag in text.lower():
        raise RuntimeError(f"{path.name} contains {closing_tag} and cannot be inlined")
    return text


def worker_element():
    """Return the diagram frame's document as inert JSON: the page alone decides when to load it."""
    library = inline_asset(MERMAID, "</script")
    document = replace_once(
        (HERE / "worker.html").read_text(encoding="utf-8"), "/*__MERMAID__*/", library
    )
    payload = json.dumps(document).replace("<", "\\u003c")
    return f'<script type="application/json" id="fig-worker">{payload}</script>\n'


def patched_template(template, with_mermaid):
    script = "\n".join(
        inline_asset(HERE / name, "</script") for name in ("chart.js", "figures.js")
    )
    style = "\n".join(
        inline_asset(HERE / name, "</style") for name in ("figures.css", "chart.css")
    )
    for marker, replacement in script_patches(script):
        template = replace_once(template, marker, replacement)
    template = replace_once(template, HEAD_END, f"<style>\n{style}</style>\n{HEAD_END}")
    return replace_once(
        template, DOC_DATA, (worker_element() if with_mermaid else "") + DOC_DATA
    )


def figure_page(webrev, data, kinds):
    template = patched_template(
        webrev.TEMPLATE.read_text(encoding="utf-8"), "mermaid" in kinds
    )
    # one file, no directory: Codex's sandbox refuses rmdir
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".html") as private:
        private.write(template)
        private.flush()
        return webrev.fill_template(
            Path(private.name), data.title or Path(data.path).name, data.style, data
        )


def plain_page(webrev, data):
    return webrev.fill_template(
        webrev.TEMPLATE, data.title or Path(data.path).name, data.style, data
    )


def build_page(webrev, data) -> str:
    """Return the review page for data, with its figures drawn when it has any."""
    kinds = figure_kinds(data.source) if data.kind == "markdown" else set()
    if not kinds or os.environ.get("WEBREV_GRAPHICS") == "off":
        return plain_page(webrev, data)
    try:
        return figure_page(webrev, data, kinds)
    except (OSError, RuntimeError, UnicodeError) as error:
        print(f"webrev: graphics off: {error}", file=sys.stderr)
        return plain_page(webrev, data)
