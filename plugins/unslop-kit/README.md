# 🪆 unslop-kit

    /plugin install unslop-kit@cc-millz

My writing contract in one skill. Pass 1 cuts the AI tells from the wording, pass 2 pins every claim to an exact reference and a flat verdict, pass 3 lays a chat reply out my way. An opt-in SessionStart hook loads it, so nothing has to remember to call it. Personal taste, install at user scope.

## Components

| Component | Trigger | Description |
|-----------|---------|-------------|
| skill | `unslop-kit:unslop` | 🧹 All three passes. Wording: numbered rules 3-33 and a self-audit. Precision: exact path:line, PR, commit or link, verdict first, first-person corrections, named uncertainty. Layout, chat replies only: English Coach block, TL;DR, optional Agent pushback and Tradeoffs, then figure-paragraphs (emoji claim line, at most two sentences, a small numeric table, a captioned hand-drawn ASCII visual, a `>` ledger), 120 columns, a send-check |
| skill | `unslop-kit:unslop-formatting` | 🪆 The old name. A short alias that forwards to `unslop-kit:unslop`; it goes away one version after every caller has moved |
| skill | `unslop-kit:human-brief` | 🧑 The shape of a send to a human colleague: ONE paragraph in story order (verdict, cause with one count, change in plain mechanics, proof with units, bad news stated plainly, an ask only when there is one), at most 90 words for a send and 180 for a command's closing paragraph before its report block, a link inside the sentence on every noun the reader may open. No headline, labels or bullets; paths, method names, queries and hedges move to an optional "How to verify" block or the ticket. Runs after the cut (`essentials:concise-writing` keeps every fact; this pass keeps the ones that carry the story) and before the reword; a project outbound skill loads it as its shape step |
| skill | `unslop-kit:cto-brief` | 🎯 The same step for a decider who approves, funds or unblocks: five bullets of at most 12 words in fixed slots (what's decided, why it matters with one number the decider weighs, what you need from them, by when, the risk if it's wrong; an FYI is three, ending "nothing, FYI"), every openable noun linked, no proof block. `--long` (Skill `args`) adds a headline and at most 8 flat facts under "What we know" for a reader who also acts on them, and drops any slot with nothing real behind it instead of filling it. Replaces human-brief in an outbound skill when a decider reads the send; in chat it returns the bullets alone, ready to paste, and the layout pass steps aside |
| hook | `SessionStart` | 🔔 `scripts/session-start-unslop.sh` asks for one Skill call on startup, resume, clear and compact, in at most 1,200 bytes. Strictly OPT-IN: silent unless `~/.claude/unslop-kit.mode` holds `1` or `UNSLOP_HOOK=1` is exported (interactive sessions only; headless and SDK runs, `CLAUDE_CODE_ENTRYPOINT=sdk-*`, stay silent) or `UNSLOP_HOOK=force` (everywhere, for A/B runs). Installing the plugin alone never changes a session |

## How the passes apply

- 🧹 **Wording and precision.** Every text takes them: replies, commits, PR bodies, comments, docs, Slack, Jira and Linear bodies.
- 🪆 **Layout.** Chat replies only, and only when the hook is on or the user asks for the format.
- 🎯 **Conflicts.** The surface's own rules win, then layout, then precision, then wording.
- 🔢 **Rule numbers are stable.** Other skills cite 3-33 and the shape names, so a removed rule leaves a gap.

## Credits

- 🥔 **Wording** comes from [poteto's unslop](https://github.com/cursor/plugins/tree/main/pstack/skills/unslop) (Lauren Tan, MIT).
- 🎯 **Precision** comes from [umputun's writing-style](https://github.com/umputun/cc-thingz) (MIT).
- 📄 Both are edited here, so there is no upstream sync. The full notices ship in `skills/unslop/THIRD_PARTY_LICENSES.md`.

## Reply head

After the TL;DR in an ordinary chat reply, either heading can appear when it has something to say.

- 🗣️ **Agent pushback.** Always check for an objection that could change a design or recommendation.
  If one exists, name the concern, its consequence, and what to change or verify.
- ⚖️ **Tradeoffs.** State a distinct cost that could affect the choice between viable options. If a point fits both headings,
  give it under Agent pushback.

Each section takes up to three lines. Routine status replies omit both.

## Requires

- `jq` on PATH for the hook.

## Opt in

Installing the plugin does nothing by itself. Turn it on per user with the marker file:

    echo 1 > ~/.claude/unslop-kit.mode

`1` covers interactive sessions only; headless/SDK runs are always skipped. Delete the file (or write `0`) to opt out. A `UNSLOP_HOOK` shell export overrides the marker per run. Do NOT use a settings.json `env` block for this: it never reaches hook processes, and declaring `UNSLOP_HOOK` there even strips a shell export from the hook's env (observed 2026-08-20 on CLI 2.1.235).

## Test locally

    UNSLOP_HOOK=force claude --plugin-dir plugins/unslop-kit -p "describe this repo in one paragraph"

Compare with `UNSLOP_HOOK` unset on the same prompt.

---

Part of [cc-millz](../../README.md).
