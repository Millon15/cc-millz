# cc-millz

Things that make [Claude Code](https://claude.ai/code) even better — my personal marketplace of independent plugins, by [Millon15](https://github.com/Millon15).

> Structure inspired by [umputun/cc-thingz](https://github.com/umputun/cc-thingz).

This is an unapologetically opinionated set: every plugin here is something I actually use. Even if you don't need my particular toolbox, it may give you ideas for building your own.

Provenance: several of these plugins were generalized out of a private codebase before landing here. Extracted from a private monorepo.

---

> ## 🌟 [Other people's plugins I actually use →](RECOMMENDED.md)
>
> Six third-party marketplaces worth a `/plugin marketplace add`: design dialogue, TUI diff annotation, autonomous execution, Codex, engineering skills, PhpStorm.
>
> Deliberately **not** re-exported here — install them upstream and keep their updates.

---

## 🔌 Plugins

| Plugin | Description |
|--------|-------------|
| [🚧 agent-claims](plugins/agent-claims/README.md) | Keeps agents in one checkout from overwriting each other: an edit to a file another live agterm agent has claimed is refused, `hold` reserves files, `who` shows recorded claims, `ls --agents` shows what each agent is working on. Installs one script; you register the hooks |
| [🪧 agterm-lanes](plugins/agterm-lanes/README.md) | Self-labelling panes, reboot recovery, switching a pane to the session `/recall --switch` found, and an opt-in prompt to close a finished task |
| [📝 annotate-document](plugins/annotate-document/README.md) | Review any plan, document, HTML page or draft over your agterm session, with an optional copy in the hub: click a line to leave a note, answer the agent's questions on cards, submit. Mermaid diagrams and charts are drawn between the paragraphs. umputun's annotate-document recipe, its files vendored unmodified and pinned by sha256 |
| [❓ ask-webrev](plugins/ask-webrev/README.md) | Claude Code questions open as a review page over your agterm session and can appear in the hub: context for each question that you can comment on, the options as cards, and any question can stay unanswered. Built on umputun's webrev page |
| [🛫 autopilot](plugins/autopilot/README.md) | `/autopilot` or the hub's Full button starts a run that finishes the current task without asking you: open questions go to a peer agent or the expert, what needs your approval is held, and a page at the end shows the task and every key decision with its reason |
| [🤖 codex-delegation](plugins/codex-delegation/README.md) | Codex CLI as a second-tier workforce under Claude's orchestration, through tracked jobs with one record per run |
| [🧰 essentials](plugins/essentials/README.md) | General-purpose personal skills — code-style, concise-writing, q-sql, qsv, expert, `/e15`, `/tldr`, `/unpack`, and `/recall`, which answers a question from your past agent sessions with a swarm of subagents, or reopens one of them |
| [📄 gws-workspace](plugins/gws-workspace/README.md) | Google Workspace from an agent through the `gws` CLI — Docs, Sheets, Slides, Tasks, Drive, the `+read`/`+write` helpers, and the finding that a highlighted Docs comment is a browser-UI path only. Extracted from a private monorepo. |
| [🧩 idea-config](plugins/idea-config/README.md) | Read, diagnose and hand-edit a JetBrains `.idea/` for any IntelliJ-platform IDE — VCS mappings for nested repos, source roots and package prefixes, run configs, debugger servers and path mappings, SDKs; a read-only doctor finds stale paths, unmapped repos and a running IDE that would overwrite disk edits. Extracted from a private monorepo. |
| [🔀 merge-kit](plugins/merge-kit/README.md) | Conflict resolution and merge forensics for any repo — profile-driven, forge read from `origin`, nothing silently reverted. Extracted from a private monorepo. |
| [🔬 plan](plugins/plan/README.md) | `/plan:research` answers a question with empirical proof: a read-only researcher, falsifiable hypotheses, a proover that writes runnable artifacts under `tmp/a/<slug>/` and tries to disprove each claim; every proof carries a `proof.json` contract and `plan-research.sh --verify` re-runs it with an exit code a "fixed" claim can quote; Codex receives a thin native-agent adapter over the unchanged research/proof pipeline; the script still runs headless via Claude and verifies contracts in either host. Extracted from a private monorepo |
| [🗣️ peer-chat](plugins/peer-chat/README.md) | Two coding agents talk as equals in one agterm split, using agterm mailboxes, an optional hub feed, a launcher for top-level pairs and companions, single-pane restore and a build watcher that can compact both panes: Claude + Codex, two Claudes or two Codexes, any model on either side. Either agent opens the other pane itself (codex on its configured model by default, a Claude peer when Codex cannot start) when a call is better for an adversary. One skill for every harness, no fixed roles, messages of any length, an enforced ask ledger, proofs over agreed readings. umputun's two-agent-chat engine, vendored behind a pane-identity adapter, plus the spawn step. Codex peers default to embedded mode (`--no-daemon`); the shared local daemon is opt-in. `/peer-chat:design` agrees on an immutable, versioned proposal with the peer and hands the approved revision to `/peer-chat:build`, which implements it through cross-review and QA. An opt-in SessionStart hook (`echo agterm > ~/.claude/peer-chat.mode`) starts every interactive agterm session in peer mode: a tiered directive only, the pane opens on the first send |
| [🗣️ peer-chat-bg](plugins/peer-chat-bg/README.md) | Equal native background peers in Claude Code or Codex, without agterm. Shared ask machinery and build protocol, durable receipts, accepted lanes and frozen cross-review targets. Native same-runtime peers; no cross-harness bridge. `/peer-chat-bg:design` and `/peer-chat-bg:build` mirror the pane pair. The same opt-in hook with `echo bg > ~/.claude/peer-chat.mode` |
| [🐘 phpstorm](plugins/phpstorm/README.md) | PhpStorm MCP for inspections, rename refactoring and a live Xdebug loop (code search stays on `rg`), plus a doctor that tells three identical-looking debug misconfigurations apart. Extracted from a private monorepo. |
| [🔁 ralphex-revmux](plugins/ralphex-revmux/README.md) | revmux as ralphex's external reviewer — preflight, one-round-per-iteration glue, two-stage runner, post-run reporter + optimizer |
| [🧰 revmux-kit](plugins/revmux-kit/README.md) | revmux project layer — xhigh-safe config, profile.md template, `sol-*` / `fable-*` rosters |
| [🛡 security-audit](plugins/security-audit/README.md) | Pre-adoption audit of a repo, package, MCP server or raw script — nine adaptive phases, verdict banner, every tool optional |
| [🎓 session-learnings](plugins/session-learnings/README.md) | Learn from finished sessions: a SessionEnd hook queues the transcript, a launchd worker asks a tool-less `claude -p` for candidate lessons, a deterministic merger keeps only lessons backed by a human turn or a successful Bash run as draft cards Claude never loads, a ledger scores repeat sightings and applications from draft to candidate, a `recall` skill surfaces candidates only, and `/session-learnings:review` writes a skill only after your approval. A weekly usage report (skills, commands, scripts, knowledge-path reads) becomes proposals walked in the same review, and an opt-in weekly agent opens that review in agterm. A `retro` skill reads past Claude and Codex sessions in full through coverage-gated subagents into an id'd fix list. macOS |
| [🧭 skill-eval](plugins/skill-eval/README.md) | A UserPromptSubmit hook that makes the agent check its skills before every prompt and load each relevant one in full: `Skill(<name>)` in Claude Code, a full SKILL.md read in Codex, and a plain-text rule for agents with no prompt hook |
| [📟 statusline](plugins/statusline/README.md) | Two lines show git scopes, context, loaded skills and MCP, the active profile and its quota and spend |
| [🛠 toolsmith](plugins/toolsmith/README.md) | Author, review, retire and explain agent dev tools in any layout — the directories come from a layout adapter, the reuse search runs first, companion skills are soft. Extracted from a private monorepo. |
| [🪆 unslop-kit](plugins/unslop-kit/README.md) | My writing kit: unslop (AI tells cut by numbered rules, exact references) for any text, unslop-formatting (my personal chat-reply layout) on top of it, human-brief (one paragraph for a colleague) and cto-brief (five bullets for a decider; `--long` adds a headline and flat facts), loaded by an opt-in SessionStart hook |
| [📞 voice-call](plugins/voice-call/README.md) | Full-duplex voice companion pinned by hotkey to one Claude Code pane in agterm: OpenAI GPT-Live (Realtime fallback) summarizes each turn aloud, answers from the session's full transcript, and forwards your spoken instructions through Claude's own prompt queue; every other session stays silent |
| [🎬 video-reader](plugins/video-reader/README.md) | Fetch, transcribe and read one video of any length from any yt-dlp site or a local file: original-language captions or local whisper.cpp, seek-sampled frames in indexed contact sheets, chapters, dense windows for follow-ups; no limits by default, no cookies, nothing leaves the machine. Extracted from a private monorepo. |
| [🥔 pstack](https://github.com/cursor/plugins/tree/main/pstack) (mirror) | poteto's pstack, mirrored via `git-subdir` from `cursor/plugins` because upstream ships no Claude Code marketplace — 44 skills + 2 agents, Cursor-authored (model panels and `~/.cursor/rules` do not apply); unslop-kit's wording rules started from its `unslop` skill |

Each plugin is independent: install only what you want, in any combination.

## 📦 Install

Add the marketplace, then install the plugins you want:

    /plugin marketplace add Millon15/cc-millz

    /plugin install essentials@cc-millz
    /plugin install codex-delegation@cc-millz

- **Test locally**: run `claude --plugin-dir plugins/codex-delegation`, and use `/reload-plugins` in-session to pick up file changes.
- **Or advertise them in a repo's versioned `.claude/settings.json`.** Pinning a plugin there does NOT install it: on the next session Claude Code reports it as not installed and prints the `claude plugin install` line for you to run. The one automatic install path is a plugin's own `dependencies` field, which installs the plugins it names alongside it:

```json
{
  "extraKnownMarketplaces": {
    "cc-millz": { "source": { "source": "github", "repo": "Millon15/cc-millz" } }
  },
  "enabledPlugins": { "codex-delegation@cc-millz": true }
}
```

## 🔄 Updating

- `/plugin` → **Marketplaces** → **Update marketplace** — the reliable path; pulls the latest catalog from the repository immediately.
- `/plugin` → **Installed** → **Update now** — uses a local cache that can be stale; treat it as a fallback after updating the marketplace.
- **Enable auto-update**: `/plugin` → Marketplaces → Enable auto-update refreshes the marketplace catalog on each session start.

## 📤 APM export

Every plugin's portable skills, re-shaped as a self-contained [apm](https://github.com/microsoft/apm) package under `export/<plugin>/`, so Codex, Claude Code and any other apm target install them without this marketplace. `plugins/` stays the authoring source and is untouched.

    apm install Millon15/cc-millz/export/idea-config#<commit>     # in a project; add --target claude,codex on a bare one

- **Generated**: `make export` (`scripts/apm-export.sh`, Bun 1.4.2) rewrites every plugin into `export/`; `scripts/apm-export.sh --check` fails on drift and CI runs it on every push and PR. Change a plugin ⇒ `make export` and commit `export/` in the same change.
- **Pre-commit gate**: `make hooks` once per clone points `core.hooksPath` at the tracked `.githooks/`; its `pre-commit` materialises the staged index with `git checkout-index` and runs that snapshot's `--check`, so a commit whose `export/` lags its `plugins/` is refused before CI sees it. It never regenerates or stages anything, and it chains the original `.git/hooks/pre-commit` when one exists. Needs `bun` and `trash`.
- **Neutrality gate**: the same `.githooks/` run `scripts/lint-neutral.sh` on staged hunks (`pre-commit`), the commit message (`commit-msg`) and the pushed history (`pre-push`). Its denylist is private and stays out of the repo: `$LINT_NEUTRAL_DENYLIST`, else `~/.config/lint-neutral/denylist.txt`; a clone without one skips the gate with one stderr line. Exit 1 lists each hit as `<location>\t<tier>\t<word>`.
- **Skill names**: `<plugin>-<skill>` (`merge-kit-resolve`, `essentials-code-style`), or the bare name when it equals the plugin (`idea-config`, `video-reader`).
- **Scripts travel inside the skill**: copied under `_plugin/`; the exported SKILL.md sets `SKILL_DIR` and calls `${SKILL_DIR}/_plugin/scripts/…`; script bytes and executable bits are kept as they are.
- **Commands**: a slash command becomes a Codex entry-point skill of the same name, body embedded.
- **Skipped, with a reason each**: anything that needs Claude's installed-plugin registry, `${CLAUDE_PLUGIN_ROOT}` at runtime, a registered agent, or this repo's layout. `export/report.json` lists every included and skipped item per plugin; twelve plugins export nothing yet (agent-claims, agterm-lanes, ask-webrev, autopilot, codex-delegation, peer-chat, peer-chat-bg, plan, ralphex-revmux, statusline, toolsmith, voice-call) and get no `export/` directory, only report rows.
- **Stale output**: the script moves removed files to the Trash (`trash` CLI), never `rm`.
- **Tests**: `tests/apm-export.test.ts`, run by `make test-ts`.

## 🧭 Conventions

### The `--explain` contract

Every plugin that ships an entry script under `scripts/` resolves its project configuration the same way, and prints that resolution on demand. One shape, so the fifth plugin matches the first four without archaeology.

- **Invocation** — `scripts/<plugin>.sh --explain`. Read-only: it resolves, prints and exits, and touches nothing.
- **Profile** — a committed `.<plugin>.json` at the consuming project's root. Team-shared repo facts belong in version control, so nothing is prompted per user.
- **Exit codes** — `0` when the resolution succeeded, `2` when a profile exists but cannot be read or parsed. A malformed profile is never a silent fall-through to auto-detection.

Output is a single JSON object on stdout:

```json
{
  "plugin": "merge-kit",
  "profile_file": ".merge-kit.json",
  "values":  { "test_cmd": "npm test", "forge": "gh" },
  "sources": { "test_cmd": "profile",  "forge": "detected:origin-url" }
}
```

- `profile_file` is the resolved path, or `null` when no profile was found.
- Every key in `values` has the same key in `sources`. A value with no source is a bug.
- A source is one of three words: `profile` when the committed file supplied it, `detected:<signal>` when the tool worked it out and from what, `default` when neither applied and the tool fell back.
- When a tool can detect nothing and has no honest default, it exits with a usage message naming the markers it looked for. An unmarked directory is a usage error, not a default.

Tests assert both halves through the shared helper, `assert_explain_source <json> <key> <expected-source>`, so a value that is right for the wrong reason still fails.

## 🧪 Tests

The whole test surface is flat, at the repo root. A plugin install copies that plugin's directory out of the marketplace clone, so tests and fixtures parked under `plugins/<name>/` would be downloaded by every user of the plugin. At the root they stay in the repo and out of the install.

    tests/test-<plugin>-<suite>.bats     shell and command surfaces
    tests/test-<plugin>-<suite>.test.ts  TypeScript, run under bun test
    tests/test-<plugin>-mod.test.tsx     a mod's native suite, staged by scripts/test-mod.sh for claude plugin test
    tests/fixtures/<plugin>/             fixtures, one directory per plugin
    tests/helpers/                       shared bats helpers

- `tests/helpers/common.bash` carries temp-directory setup and teardown, stub executables on `PATH`, git fixtures, and `assert_explain_source`.
- `make test` discovers and runs every suite of both kinds. `make test-bats`, `make test-ts` and `make test-mods` run one kind; `test-mods` skips when the `claude` CLI is absent.
- CI runs the same two discovery sets on every push and pull request.
