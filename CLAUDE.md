# CLAUDE.md

Guidance for Claude Code in this repo.

## Repository Purpose

Millon15 personal Claude Code plugin marketplace — skills, agents, (future) hooks/commands as independent plugins. Structure modeled after umputun/cc-thingz.

## Key Rules

- **README.md stays current** — new plugin/skill/agent/script/config → update README (TOC table + plugin section) same change.
- **README style sacred**: emoji-prefixed titles + main list items, lists over prose, concise per-plugin sections, TOC table with anchor links.
- MIT-licensed. Personal project by Millon15.
- **No machine-specific paths** in shipped plugin content — use `${CLAUDE_PLUGIN_ROOT}` inside skills/hooks (plugin files copied to cache dir on install; relative paths break). Exception: openai-codex plugin cache refs resolved by Glob at runtime, documented in skills.
- **Personal-taste plugins (essentials) default to user scope** — enabling in a project's versioned settings is a deliberate repo-owner decision, never a silent default.
- **Descriptions stay at 300 characters or fewer** for every skill, command and agent (`tests/descriptions.test.ts`): each one is loaded in every session.
- **`export/` follows `plugins/`** — any change under `plugins/` ⇒ `make export` and commit `export/` in the same change. `make hooks` (once per clone) installs `.githooks/pre-commit`, which checks the STAGED snapshot with `scripts/apm-export.sh --check` and refuses a drifting commit; CI runs the same check and fails on drift. Never hand-edit `export/`; a skill that cannot be made portable is listed in `export/report.json` with its reason.

## Conventions

- **Versioning** — per-plugin `version` in `plugins/<name>/.claude-plugin/plugin.json`, independent semver: patch = fix, minor = new component, major = breaking. Bump on ANY change to shipped plugin content, not just `.claude-plugin/` files.
- **Changelog** — bump ⇒ update `CHANGELOG.md` same change; headings `## <plugin> v<version> - YYYY-MM-DD`.
- **Cross-references** — skills referencing skills in same plugin use plugin prefix (e.g. `codex-delegation:codex-delegate`); other plugins by own prefix.
- **Dependency** — codex-delegation requires `codex@openai-codex` (marketplace `openai/codex-plugin-cc`) + `codex` CLI; the `codex-job.sh` adapter probes availability with a reason and stops with install instructions when the companion is absent.
- **`--explain` contract** — every plugin shipping an entry script under `scripts/` resolves project config the same way and prints it on demand. See below; a new plugin MUST match it rather than invent a shape.

### The `--explain` contract

- `scripts/<plugin>.sh --explain` prints ONE JSON object to stdout, exits 0 on success and 2 on an unreadable or unparseable profile, and has NO side effects.
- Config comes from a committed `.<plugin>.json` at the CONSUMING project's root — never `userConfig`, never a prompt: these are team-shared repo facts.
- Shape: `{"plugin":"<name>","profile_file":"<path>|null","values":{…},"sources":{…}}`.
- EVERY key in `values` MUST have the same key in `sources`. A value with no source is a bug.
- A source is one of three words: `profile`, `detected:<signal>` (name the signal), or `default`.
- Detect nothing and have no honest default → exit 2 with a usage message naming the markers looked for. An unmarked directory is a usage error, never a default.
- Suites assert value AND source through `assert_explain_source <json> <key> <expected-source>` in `tests/helpers.bash`.

### Tests

- The test surface is FLAT, at the repo root, NEVER `plugins/<name>/tests/` — a plugin install copies that plugin's directory, so tests and fixtures parked there ship to every user of the plugin.
- `tests/test-<plugin>-<suite>.bats` · `tests/test-<plugin>-<suite>.test.ts` · `tests/fixtures/<plugin>/` · `tests/helpers/`.
- Shared bats helpers in `tests/helpers/common.bash`.
- `make test` runs both discovery sets (`tests/test-*.bats` and `tests/*.test.ts`); CI runs the same two on push and pull request.
- A markdown command has no CLI boundary, so its contract is asserted by grepping the shipped body.

## Structure

- `.claude-plugin/marketplace.json` — Claude marketplace catalog; also lists `pstack`, a git-subdir mirror of cursor/plugins with no directory here
- `.agents/plugins/marketplace.json` — Codex marketplace catalog, one entry per plugin that ships a `.codex-plugin/plugin.json`
- `plugins/agent-claims/` — edit guard, holds and session card for several agents in one checkout (1 script + installer, 1 SessionStart hook that only updates the installed script, macOS + agterm only); it registers no claim hooks, the user's own config does
- `plugins/agterm-lanes/` — self-labelling agterm panes, reboot recovery, the pane switch behind `/recall --switch` and an optional end-of-task offer (5 hook events, macOS + agterm only)
- `plugins/annotate-document/` — umputun's `webrev` review page, vendored verbatim (1 skill + upstream sync script, macOS + agterm only); `scripts/sync-peer-chat-shared.py` copies it into `plugins/peer-chat/scripts/webrev/` and `plugins/ask-webrev/scripts/webrev/`
- `plugins/ask-webrev/` — `AskUserQuestion` calls as a webrev page with context, comments and optional answers (2 hook events, macOS + agterm only, Claude-side only); carries its own webrev copy
- `plugins/autopilot/` — `/autopilot`, a run that asks the user nothing and ends with a webrev page of its decisions (1 command, 2 scripts, 4 hook events, Claude-side only); `plugins/ask-webrev/` reads its `run.json` and stands aside while `state` is `active`
- `plugins/codex-delegation/` — Codex CLI second-tier delegation (3 skills, 1 agent, the `codex-job` adapter); Claude-side only, no Codex manifest
- `plugins/essentials/` — general-purpose personal skills and commands (code-style, concise-writing, q-sql, qsv, expert with its `expert-ask` command and installer, /e15, /recall with its reader scripts, workflow and two agents, /tldr, /unpack); ships copies of two `session-learnings` scripts, kept equal by `scripts/sync-essentials-shared.py`
- `plugins/gws-workspace/` — Google Workspace through the `gws` CLI (1 skill + references)
- `plugins/idea-config/` — JetBrains `.idea/` reading, diagnosis and hand-editing for any IntelliJ-platform IDE (1 skill + references + doctor script)
- `plugins/merge-kit/` — conflict resolution and merge forensics (2 commands + scripts)
- `plugins/peer-chat/` — two coding agents, any harness and model, talking in one agterm split (3 skills + 1 opt-in SessionStart hook + vendored engine + adapter + spawn/install scripts)
- `plugins/peer-chat-bg/` — equal native background peers in Claude Code or Codex, no agterm (3 skills + 1 opt-in SessionStart hook + state helper script); shares `shared/peer-chat/` sources with peer-chat through the two sync scripts
- `plugins/plan/` — `/plan:research` with empirical proof (1 command + 2 agents + headless runner)
- `plugins/phpstorm/` — PhpStorm MCP + Xdebug agent surface (2 skills)
- `plugins/ralphex-revmux/` — revmux as ralphex's external reviewer (1 skill + 1 command + 2 agents + scripts)
- `plugins/revmux-kit/` — revmux project layer bootstrap (1 skill + templates)
- `plugins/security-audit/` — pre-adoption security audit of a repo, MCP server or package (1 command)
- `plugins/session-learnings/` — SessionEnd learning pipeline: queue hook, launchd worker, tool-less extractor, deterministic merger, weekly usage report and proposals, review command, opt-in weekly review agent, coverage-gated session retro (1 hook + 1 command + 2 skills + scripts, macOS)
- `plugins/statusline/` — two-line status line, self-installs into settings.json (1 SessionStart hook + scripts)
- `plugins/toolsmith/` — agent dev-tool lifecycle (4 commands + 2 skills + scripts)
- `plugins/unslop-kit/` — writing kit: a shared writing skill, a personal chat layout, two brief skills (4 skills + 1 SessionStart hook)
- `export/` — generated apm packages, one per plugin, for Codex and other apm targets (`scripts/apm-export.ts`, `tests/apm-export.test.ts`, `.github/workflows/apm-export.yml`)
- `plugins/voice-call/` — full-duplex voice companion pinned to one Claude pane (1 mod + daemon/CLI script + agterm keymap snippet, macOS + agterm only)
- `plugins/video-reader/` — fetch, transcribe and read one video of any length from a URL or file (1 skill + script)

## Local Plugin Development

- Test locally: `claude --plugin-dir plugins/<name>`; `/reload-plugins` in-session picks up file changes.
- Installed copies read from plugin cache — publishing = commit + push, then `/plugin` → Marketplaces → Update marketplace (reliable path; Installed → "Update now" cache can lag).
