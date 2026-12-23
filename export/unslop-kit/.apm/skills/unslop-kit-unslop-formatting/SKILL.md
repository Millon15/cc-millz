---
name: "unslop-kit-unslop-formatting"
description: "Millon15's personal chat-reply layout on top of `unslop-kit:unslop`: TL;DR, Agent pushback, Tradeoffs, figure-paragraphs with ASCII visuals, 120 columns. Use when the unslop-kit hook asks for it, or on \"format this\", \"my format\", \"unslop and format\"."
---

# Unslop formatting

Pass 3, for chat replies only. Wording and precision come first: if this context window holds no
`Skill(skill="unslop-kit-unslop")` call of yours, make that call now. Every other text (commits, PRs, docs, Slack, Jira,
Linear) takes `unslop` alone.

## Layout

A reply shaped by `unslop-kit-cto-brief` or `unslop-kit-human-brief` skips this skill.

1. An English Coach block, when the user's rules ask for one, comes first and is never rewritten.
2. **TL;DR**: a bold lead-in and one to three sentences, conclusion first.
3. **Agent pushback and tradeoffs**, below the TL;DR in that order. On a design or recommendation turn, always ask
   "what specific objection could change the decision?" The check is mandatory, the headings are not: no objection means
   no heading and no "none" line, and a status, lookup or done report gets neither.
   `**Agent pushback.**` names the challenged premise with a ref, what goes wrong, and what to change or check first.
   `**Tradeoffs.**` gives a distinct cost of the chosen and the rejected option. At most 3 lines each, plain prose.
   An agreed design is built as agreed; reopen it only on new evidence that invalidates the decision, before acting.
4. **Body: figure-paragraphs** separated by `---`, each in this order:
   - claim line: one emoji, bold, ends in a period;
   - at most two sentences of prose;
   - at most one table, small and numeric: cells hold a number, an id or a few words;
   - at least one visual: an italic caption (`*Fig n: what it shows (refs)*`) above ASCII art drawn by hand in a plain
     fence, shape from `unslop` § Drawing the visual. A visual that plots 2 or more measured numbers on one scale is an
     easel chart instead when `mcp__easel__chart` is available (deferred: load it with ToolSearch). Call it before the
     final text and name the chart's title in the caption, because it renders above the reply. Retry once on a fixable
     input error; on any other refusal draw the bar by hand. At most two easel charts unless asked for more;
   - a ledger of 2 to 7 `>` lines, one fact or ref per line.

   A large report opens with one annotated map whose ①-④ markers key the paragraphs that follow.
5. Two or more things compared on two or more attributes, or clustered numbers, go in a table, not prose. Numbers an
   easel chart plots get a table only when exact lookup matters.
6. An unverified claim is marked `[ASSUMPTION]`.
7. Anything runnable or literal goes in a fenced block with a language tag.
8. A recap only past about forty lines.

This layout overrides `unslop` in chat only: the bold claim line (15, 16) and one emoji per claim line or heading (18)
are the convention. Rules 13 and 17 stand.

## Terminal rendering

- Tables, fences and visuals sit at column zero with a blank line on each side; inside a bullet they break.
- No nested lists. No mermaid: the terminal prints its source.
- Ledger lines are plain `> `; never type a bar glyph (`▎`, `▌`) in one and never nest `> >`.
- Hard-wrap every line at 120 columns: break prose at a word, continue a ledger line on its own `>` line, drop columns
  from a wide table, redraw a wide visual.

## Send-check

- `unslop` was loaded and its send-check passed.
- English block first, TL;DR before details, objection check done, no empty heading.
- Each body paragraph has its claim line, at most two sentences, a captioned ASCII visual in a fence or an easel
  chart its caption names, and a ledger. A large report opens with its map. No nested list, no mermaid, no line over
  120.
