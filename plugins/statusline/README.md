# 📟 statusline

    /plugin install statusline@cc-millz

Two-line Claude Code status line. Self-installs into `~/.claude/settings.json` on every session start, so a version bump re-points it automatically.

```
acme ❯ cd:PROJ-412 ❯ sd:PROJ-380(api·worker·admin) ❯ [Opus 5 1M High] ❯ 340k·34%
@work ❯ sk:2·3.7k mcp:1(8)·2.2k ❯ 5h:4%·57m ❯ wk:28%·1d17h ❯ fable:22% ❯ €44/20 ❯ $1.23 ❯ b4f0635c-…
```

## Segments

| Segment | Meaning |
| --- | --- |
| `acme` | directory basename |
| `cd:KEY` | branch of the repo holding the cwd, reduced to its ticket key |
| `⎇rebase` `⚔1` `✗2` `?3` `↑2 ↓1` `⇡` | in-progress operation · conflicts · tracked edits · untracked · ahead/behind · no upstream |
| `sd:KEY(repo·repo)` | nested repos currently off trunk, grouped by ticket key; hidden when there are none |
| `[Opus 5 1M High]` | model, context window, effort, `Fast` when active |
| `340k·34%` | context tokens used and the share of the auto-compact window; after a resume or fork, the remembered share until the first reply |
| `@work` | session profile or custom config directory name |
| `sk:2·3.7k` | skills loaded this session and their measured token weight |
| `mcp:1(8)·2.2k` | MCP servers exercised, tool schemas fetched, estimated weight |
| `5h:4%·57m` `wk:28%·1d17h` | rolling quota windows with time to reset, shown only when the API reports each window |
| `fable:22%` | per-model weekly caps |
| `€44/20` | extra-usage spend against its cap, in its own currency |
| `$1.23` | session cost |
| `b4f0635c-…` | session id |

## Account

The status line matches the session's config directory to a `claude:` entry in
`~/.clausona/profiles.json`. Without a match, a directory like `.claude-work` gives
`@work`. The default login has no label without a matching profile.

A red `@work≠side` means the work profile is signed in as side. The status line
compares email addresses and, when both are available, organization names.
It ignores case and surrounding whitespace. If the signed-in email and organization
do not identify exactly one profile, the warning shows the part before `@` in the
email address. Missing account state leaves the profile label white.

If the registry or account state is damaged or half-written, the status line keeps the
last account it read for that config directory. A readable registry without the profile
removes the label.

## Colors

One rule per meaning:

| Situation | Color |
| --- | --- |
| Protected branch (`master`, `main`, `release`) | red — bold in `cd:`, plain in `sd:` |
| Caution branch (`stage`, `staging`) | yellow |
| Feature branch | blue |
| Conflicts, tracked edits, in-progress operation | red |
| Untracked, unpushed, no upstream | yellow |
| Account label | bright white by default, red when the login differs from the registered profile |
| Ladders (context tokens, quota %) | grey → light grey → yellow → red, same steps for both |
| Chrome (separators, parens, session id) | dim grey; every `·` sits one shade below its own segment |

## Declaring nested repos

`sd:` reads a plain list of repo paths relative to the project root — one per
line, `#` comments allowed. First match wins:

1. `$STATUSLINE_REPOS_FILE`
2. `<project>/.claude/statusline-repos.txt`
3. `<project>/.rulesync/statusline-repos.txt`

No file means no `sd:` segment, which is the right default outside a monorepo.

## Settings

| Variable | Default | Effect |
| --- | --- | --- |
| `CLAUDE_CONFIG_DIR` | unset | selects credentials, account state, settings, transcript fallback and usage cache |
| `CLAUDE_USAGE_TTL` | 45 | seconds to cache quota after success or wait before retrying a failed request |
| `CLAUDE_DIRTY_TTL` | 60 | seconds before repos are rescanned |
| `CLAUDE_MCP_TOKENS_PER_TOOL` | 280 | tokens assumed per MCP tool schema |
| `STATUSLINE_REPOS_FILE` | — | explicit path to the nested-repo list |

## Install

Enabling the plugin is enough — a `SessionStart` hook writes
`statusLine` into `~/.claude/settings.json` and re-points it after every version
bump. Any previous `statusLine` is saved once to
`~/.claude/statusline-previous.json`; `scripts/uninstall.sh` restores it.

A session keeps the plugin version it started with, and all sessions share this setting.
The hook therefore never replaces a newer version with an older one. To go back on
purpose, run the older version's `scripts/install.sh --force`. Installers that start at the
same moment take turns through a lock, which needs `perl`. Without `perl` they still
work, but an older one can win that race.

## Requirements

`bash`, `jq`, `git`, `awk`. Quota, spend and per-model caps require `curl` and
Claude Code credentials in the macOS Keychain or the config directory's
`.credentials.json`. A custom directory never borrows the default Keychain login.
If a refresh finds no credentials, the status line drops cached usage on the next render.

With `CLAUDE_CONFIG_DIR` unset, Claude Code uses the default Keychain service and
`~/.claude.json`. Setting the variable even to `$HOME/.claude` selects
`$CLAUDE_CONFIG_DIR/.claude.json` and a Keychain service derived from the exact
path using `shasum` or `sha256sum`. A trailing slash changes the service and
usage cache but still matches the same clausona profile.

## Costs

| Path | Time | Forks |
| --- | --- | --- |
| Unchanged render (line cache hit) | ~41 ms | 5 |
| Changed render | ~101 ms | 11 |
| Render that starts a repo rescan (≤ once per `CLAUDE_DIRTY_TTL`) | ~106 ms | — |

Claude Code cancels a render when a newer one starts, so slow work runs in a background
process that outlives the render. One refresh runs at a time per cache. A quota refresh is
stopped after 10 seconds, a repo or transcript scan after 30. A lock left by a killed
process expires 5 seconds after that limit. While the account state is unreadable, no quota
refresh starts, so one login's cache never receives another's numbers. The render shows the
previous value until the new one lands. With no previous value, the render that started the
refresh waits up to half a second for it.

The status line caches four kinds of data:

- **Usage** is cached per user, config directory, account and organization. The status line
  reads account and organization IDs from Claude Code's account state and falls back to
  email and organization name. Switching logins in the same directory selects the new
  login's cache immediately. After a failed request, sessions sharing that cache keep
  showing the last successful reading, if any, and wait `CLAUDE_USAGE_TTL` seconds before retrying.
- **Rendered line** uses a fingerprint of the same login details, the clausona registry,
  the payload, every `.git/HEAD`, the transcript size and both cache mtimes. Only consulted
  while the repo and quota caches are themselves live, so it cannot mask a due refresh.
- **Repo state** — keyed on the concatenated `.git/HEAD` values, so a checkout
  invalidates instantly while file counts age out on the TTL. Repos are scanned
  concurrently.
- **Transcript facts** — a byte offset; only bytes appended since the last
  render are parsed. More than 2 MB of new transcript is parsed in the background.

---

Part of [cc-millz](../../README.md).
