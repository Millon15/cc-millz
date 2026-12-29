"""Build the page that ends an autopilot run: the task, then the decisions."""

from __future__ import annotations

import html
import re

SETTLED_BY = {
    "evidence": "Settled by evidence",
    "rule": "Settled by a rule",
    "peer": "Settled with the peer",
    "expert": "Settled with the expert",
}
INLINE = re.compile(r"`([^`]+)`|(https?://[^\s<>\"'`]+[^\s<>\"'`.,;:!?)\]])")

STYLE = """
:root { --fg: var(--agterm-foreground, CanvasText); --bg: var(--agterm-background, Canvas);
  --hold: var(--agterm-color-3, darkgoldenrod); --link: var(--agterm-color-4, royalblue);
  --soft: color-mix(in srgb, var(--fg) 65%, transparent); --line: color-mix(in srgb, var(--fg) 18%, transparent); }
body { margin: 0; background: var(--bg); color: var(--fg); font: 15px/1.55 -apple-system, system-ui, sans-serif; }
main { max-width: 860px; margin: 0 auto; padding: 32px 28px 64px; }
h1 { font-size: 24px; line-height: 1.3; margin: 0 0 4px; }
h2 { font-size: 19px; margin: 44px 0 14px; padding-top: 18px; border-top: 1px solid var(--line); }
h3 { font-size: 15px; font-weight: 500; line-height: 1.4; margin: 0 0 4px; }
h4 { font-size: 13px; margin: 14px 0 4px; color: var(--soft); }
p { margin: 0 0 8px; }
ul { margin: 0 0 8px; padding-left: 20px; }
li { margin: 3px 0; overflow-wrap: anywhere; }
a { color: var(--link); }
code { font: 13px ui-monospace, Menlo, monospace; background: color-mix(in srgb, var(--fg) 9%, transparent);
  padding: 1px 4px; border-radius: 4px; overflow-wrap: anywhere; }
blockquote { margin: 0 0 12px; padding: 2px 14px; border-left: 3px solid var(--line); white-space: pre-wrap; }
.soft { color: var(--soft); font-size: 13px; }
.outcome { font-size: 17px; }
.decision { margin: 0 0 16px; padding: 16px 18px; border: 1px solid var(--line); border-radius: 8px; }
.held { border-color: var(--hold); }
.held .tag { color: var(--hold); }
.tag { font-size: 13px; color: var(--soft); margin: 0 0 4px; }
.choice { font-size: 16px; font-weight: 600; }
"""


def build(run: dict, decisions: list[dict], summary: dict) -> str:
    shown = in_reading_order(decisions)
    return "\n".join([
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        f"<title>Autopilot: {html.escape(run['task'])}</title>",
        f"<style>{STYLE}</style>",
        "</head>",
        "<body>",
        "<main>",
        f"<h1>{text(run['task'])}</h1>",
        f'<p class="soft">Autopilot, started {text(run["started_at"])} in {text(run["cwd"])}</p>',
        *task_section(summary),
        *decision_section(shown, held_questions(decisions)),
        "</main>",
        "</body>",
        "</html>",
        "",
    ])


def in_reading_order(decisions: list[dict]) -> list[dict]:
    """Held actions first, because only they still need the user; a replaced decision is history."""
    replaced = {decision.get("replaces") for decision in decisions}
    current = [decision for decision in decisions if decision["id"] not in replaced]
    return sorted(current, key=lambda decision: decision["kind"] != "held")


def held_questions(decisions: list[dict]) -> dict[str, str]:
    return {decision["id"]: decision["question"] for decision in decisions if decision["kind"] == "held"}


def task_section(summary: dict) -> list[str]:
    return [
        "<section>",
        "<h2>1. The task</h2>",
        f'<p class="outcome">{text(summary["outcome"])}</p>',
        "<h4>You asked</h4>",
        f"<blockquote>{text(summary['request'])}</blockquote>",
        *bullets("What was done", summary.get("done")),
        *bullets("How it was checked", summary.get("proof")),
        *bullets("Not done or not checked", summary.get("open")),
        "</section>",
    ]


def decision_section(decisions: list[dict], held: dict[str, str]) -> list[str]:
    return [
        "<section>",
        "<h2>2. Key decisions and why</h2>",
        f"<p>{text(count_line(decisions))}</p>",
        *(line for decision in decisions for line in card(decision, held.get(decision.get("replaces")))),
        "</section>",
    ]


def count_line(decisions: list[dict]) -> str:
    held = sum(decision["kind"] == "held" for decision in decisions)
    decided = len(decisions) - held
    if not decisions:
        return "No key decision came up."
    taken = f"{decided} taken without you."
    return f"{held} waiting for you, {taken}" if held else taken


def card(decision: dict, was_held: str | None) -> list[str]:
    held = decision["kind"] == "held"
    return [
        f'<article class="decision{" held" if held else ""}">',
        f'<p class="tag">{text(decision["id"])} · {"Waiting for you" if held else SETTLED_BY[decision["by"]]}</p>',
        f"<h3>{text(decision['question'])}</h3>",
        f'<p class="choice">{text(decision["choice"])}</p>',
        f"<p>{text(decision['why'])}</p>",
        *paragraph("What you need to do", decision.get("needs")),
        *paragraph("This was waiting for you before", was_held),
        *bullets("Who said what", [f"{view['who']}: {view['said']}" for view in decision.get("views") or []]),
        *bullets("Rejected", [f"{item['option']}: {item['why']}" for item in decision.get("rejected") or []]),
        *bullets("Evidence", decision.get("evidence")),
        *paragraph("How to undo it", decision.get("undo")),
        "</article>",
    ]


def paragraph(title: str, value: str | None) -> list[str]:
    return [f"<h4>{title}</h4>", f"<p>{text(value)}</p>"] if value else []


def bullets(title: str, items: list[str] | None) -> list[str]:
    """One item per source line: a review note covers the source lines of the element it was put on."""
    if not items:
        return []
    return [f"<h4>{title}</h4>", "<ul>", *(f"<li>{text(item)}</li>" for item in items), "</ul>"]


def text(value: str) -> str:
    """Escaped text in which only `code` and web addresses become markup."""
    parts, end = [], 0
    for match in INLINE.finditer(value):
        parts += [html.escape(value[end:match.start()]), inline(match)]
        end = match.end()
    return "".join([*parts, html.escape(value[end:])])


def inline(match: re.Match) -> str:
    code, address = match.groups()
    if code:
        return f"<code>{html.escape(code)}</code>"
    return f'<a href="{html.escape(address)}">{html.escape(address)}</a>'
