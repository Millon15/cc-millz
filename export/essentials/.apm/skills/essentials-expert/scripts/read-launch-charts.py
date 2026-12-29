#!/usr/bin/env python3
"""Print the chart values of a saved Anthropic or OpenAI launch page as Markdown tables.

Usage: python3 -I read-launch-charts.py anthropic|openai PAGE.html
"""
import html
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

EFFORTS = {"low": "low", "med": "medium", "high": "high", "xhigh": "xhigh", "max": "max"}
ANTHROPIC_LABEL = re.compile(r'aria-label="([^"]*)"|<figcaption[^>]*>(.*?)</figcaption>', re.S)
ANTHROPIC_POINT = re.compile(r"(.+) · (Low|Med|High|Xhigh|Max): (\S+) (\$\S+)")
OPENAI_CHUNK = re.compile(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)')


@dataclass(frozen=True)
class Chart:
    title: str
    table: str


def plain_text(fragment):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def markdown_table(header, rows):
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join("| " + " | ".join(line) + " |" for line in lines)


def effort_table(points):
    models = list(dict.fromkeys(model for model, _ in points))
    rows = [[model, *(points.get((model, effort), "–") for effort in EFFORTS.values())] for model in models]
    return markdown_table(["Model", *EFFORTS.values()], rows)


def anthropic_charts(page):
    title, points = None, {}
    for label, caption in ANTHROPIC_LABEL.findall(page):
        if caption:
            if points:
                yield Chart(title, effort_table(points))
            title, points = re.sub(r"\s*(Score|Accuracy) vs\. cost$", "", plain_text(caption)), {}
        elif point := ANTHROPIC_POINT.fullmatch(plain_text(label)):
            model, effort, score, cost = point.groups()
            points[model, EFFORTS[effort.lower()]] = f"{score} {cost}"
    if points:
        yield Chart(title, effort_table(points))


def openai_specs(page):
    stream = "".join(json.loads(chunk) for chunk in OPENAI_CHUNK.findall(page))
    for match in re.finditer(r'"vegaLiteSpec":', stream):
        yield json.JSONDecoder().raw_decode(stream, match.end())[0]


def openai_title(spec):
    title = spec.get("title")
    text = title.get("text") if isinstance(title, dict) else title
    joined = ", ".join(text) if isinstance(text, list) else text
    return joined or f"Untitled: {spec.get('description', '')}"


def openai_charts(page):
    for spec in openai_specs(page):
        rows = spec.get("data", {}).get("values", [])
        if rows:
            columns = list(rows[0])
            table = markdown_table(columns, [[str(row.get(column, "–")) for column in columns] for row in rows])
            yield Chart(openai_title(spec), table)


READERS = {"anthropic": anthropic_charts, "openai": openai_charts}


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in READERS:
        sys.exit(__doc__)
    charts = list(READERS[sys.argv[1]](Path(sys.argv[2]).read_text()))
    if not charts:
        sys.exit("no charts found: the page layout changed, or the page did not load in full")
    for chart in charts:
        print(f"## {chart.title}\n\n{chart.table}\n")


if __name__ == "__main__":
    main()
