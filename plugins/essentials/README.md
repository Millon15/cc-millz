# 🧰 essentials

    /plugin install essentials@cc-millz

General-purpose personal skills and everyday commands. Install at user scope — nothing here is project-specific.

## Components

| Component | Trigger | Description |
|-----------|---------|-------------|
| command | `/e15` | 🧒 Re-explain the topic currently under discussion as if to a 15-year-old — simpler language, same facts |
| command | `/tldr` | ✂️ Re-render what was just said as conclusions + actionable items only — user-invoked only, no new analysis, max 7 bullets per section |
| command | `/recall` | 🔎 Find a past Claude session from a vague description and switch to it: searches what you typed in every project, then this agterm pane becomes that conversation when one match is clear, or you pick from up to three. `/recall --report` only reports: full session UUIDs, models, timelines, dialog-vs-headless-worker split, `claude --resume` line |
| command | `/unpack` | 🧩 Two-step answer — list the themes in a question, answer them by number, then offer up to four provocative messages to send next; Claude also starts it itself on multi-part questions and before replying to a colleague |
| skill | `essentials:concise-writing` | 🪒 The compression procedure — the "does the reader lose a FACT?" test, merge-repeats-upward, the annotation two-bucket rule, a hard stop condition |
| skill | `essentials:q-sql` | 🗃️ SQL over CSV/TSV/command output/sqlite with harelba's `q` — the flag ladder its defaults get wrong (`-H -d , -O`), `-A` when the schema is unknown, `--as-text` for identifier columns, stdin as `-`, joins across files, `.qsql` cache side-files, when to use DuckDB or qsv instead |
| skill | `essentials:qsv` | 🧹 CSV toolkit beside q-sql with dathere's `qsv` (Homebrew build, no Polars, so SQL stays with q) — sniff/stats/frequency before any transform, the command matrix (select, search, sort, dedup, join, safenames, luau, schema, validate, to sqlite/xlsx, excel), input rules, the side files stats/index/schema leave behind |
| skill | `essentials:code-style` | 🎨 Personal code taste — declarative orchestrators with small intent-named helpers (SLAP), flat control flow, no narrating comments, typed value objects, fail-fast; decoded DRY/YAGNI/KISS/SOLID principles plus a patterns-to-reach-for menu |

## 🔎 /recall

- 🔁 **Changed in 0.10.0**: `/recall <description>` now switches to the session it finds. The report it used to print is `/recall --report <description>`.
- 🗣️ Plain words work too: "find and resume the session where we fixed the export check". Asking only to find a session gives the report.
- 🪟 Switching needs [agterm-lanes](../agterm-lanes/README.md) 0.6.0 or newer and agterm's Live sessions mode. Without them `/recall` prints the `claude --resume` line.
- 🔒 `scripts/recall-search.py` reads `~/.claude/projects` locally and keeps no index. Excerpts of up to 25 sessions go into Claude's context.
- 🙈 It searches what you typed and the session titles, not Claude's replies, and only Claude Code sessions.

---

Part of [cc-millz](../../README.md).
