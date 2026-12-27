# 🧰 essentials

    /plugin install essentials@cc-millz

General-purpose personal skills and everyday commands. Install at user scope — nothing here is project-specific.

## Components

| Component | Trigger | Description |
|-----------|---------|-------------|
| command | `/e15` | 🧒 Re-explain the topic currently under discussion as if to a 15-year-old — simpler language, same facts |
| command | `/tldr` | ✂️ Re-render what was just said as conclusions + actionable items only — user-invoked only, no new analysis, max 7 bullets per section |
| command | `/recall` | 🔎 Ask what happened in past agent sessions: a swarm of subagents reads the conversations and you get a short checked answer and a file with every finding. `--switch` reopens a past Claude session in this agterm pane, `--report` lists sessions |
| agent | `recall-reader` | 📖 Reads the text files `/recall` assigns to it. It has the Read tool only and runs on Sonnet |
| agent | `recall-coordinator` | 🚦 Runs the `/recall` script between two groups of readers and passes on the names of the next ones |
| command | `/unpack` | 🧩 Two-step answer — list the themes in a question, answer them by number, then offer up to four provocative messages to send next; Claude also starts it itself on multi-part questions and before replying to a colleague |
| skill | `essentials:concise-writing` | 🪒 The compression procedure — the "does the reader lose a FACT?" test, merge-repeats-upward, the annotation two-bucket rule, a hard stop condition |
| skill | `essentials:q-sql` | 🗃️ SQL over CSV/TSV/command output/sqlite with harelba's `q` — the flag ladder its defaults get wrong (`-H -d , -O`), `-A` when the schema is unknown, `--as-text` for identifier columns, stdin as `-`, joins across files, `.qsql` cache side-files, when to use DuckDB or qsv instead |
| skill | `essentials:qsv` | 🧹 CSV toolkit beside q-sql with dathere's `qsv` (Homebrew build, no Polars, so SQL stays with q) — sniff/stats/frequency before any transform, the command matrix (select, search, sort, dedup, join, safenames, luau, schema, validate, to sqlite/xlsx, excel), input rules, the side files stats/index/schema leave behind |
| skill | `essentials:code-style` | 🎨 Personal code taste — declarative orchestrators with small intent-named helpers (SLAP), flat control flow, no narrating comments, typed value objects, fail-fast; decoded DRY/YAGNI/KISS/SOLID principles plus a patterns-to-reach-for menu |

## 🔎 /recall

- 🔁 **Changed in 0.11.0**: `/recall <question>` now reads and answers. To reopen a session use `/recall --switch <description>`, which works as the default did in 0.10.0. `--report` is unchanged.
- 🐝 **How it reads.** Finders judge every session in scope by its title and your messages. Readers then go through the whole conversation of each session that fits, ten at a time, 150 KB each, and record what they find piece by piece. A piece that a reader did not finish goes to a second one. Other subagents only say which findings belong together, one writes the answer from the original findings, and others compare every statement with the messages behind it. Above 40 readers the best 40 go first, and you are asked about the rest.
- 🗂️ **What you get.** An answer of at most 4,000 bytes, where each statement names its findings, such as [F12], and `findings.md` with all of them: what happened, who, when, where, and a quote where the words matter. Ask Claude for F12 or for a topic. It looks that up with `recall-read.py show` in pages of 10 KB and does not load the file.
- 📚 **Which histories.** Claude, Codex, OpenCode, Cursor's command-line conversations, and excerpts from Antigravity's search index. Compressed Codex files need Python 3.14 or the `zstd` program. The answer names what was skipped.
- 📍 **Scope.** This project and all dates, unless you say "in all projects", "yesterday", "Claude only" or name a session id.
- ✅ **Checks.** A script confirms that every reader received every line of its text and finished. It checks the place, the quote and the speaker of every finding, and what fails stands apart as "Unconfirmed" and is never used. A statement that its messages do not support goes back once and is then removed. A finding is still a reader's reading of the text, and the file does not promise to be complete.
- 🔒 **Privacy.** Known secret patterns are masked before a subagent sees the text; if masking fails, the run stops. Tool output and subagent logs are left out. Findings stay in `tmp/recall/` when git ignores it, else in a private temporary folder. Nothing deletes them for you.
- 🎯 **Limits.** The answer holds the main points, not everything: a question over many sessions can have hundreds of findings, so important ones may stand only in `findings.md`. A finding can also be missed. The first answer reads at most 40 readers' worth of text and took 4 to 12 minutes in tests.
- 💸 **Cost.** Conversation text is about 1 token per 4 bytes, plus about 35,000 tokens for each subagent. One workflow runs every step up to the answer, so your conversation gets only a few KB. Without workflows `/recall` uses ordinary subagents, costs more of your context and says so.
- 🔑 **Permission.** Inside the workflow a subagent runs `recall-read.py step`. Outside auto mode Claude Code asks you to allow it, and asks again for `recall-read.py next` when a workflow has finished. If `step` is refused, `/recall` still works, with one workflow for each step. If `next` is refused, there is no answer until you allow it.
- 🪶 `/recall --small <question>` is one reader with at most 150 KB of the best matching sessions. A script checks its places and quotes, and no second subagent checks its statements. `/peer-chat:design` uses it.
- 🪟 Switching needs [agterm-lanes](../agterm-lanes/README.md) 0.6.0 or newer and agterm's Live sessions mode. Without them `--switch` prints the `claude --resume` line.
- 🏷️ If another plugin also has a `recall` command, type `/essentials:recall`.
