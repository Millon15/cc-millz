# 🪧 agterm-lanes

    /plugin install agterm-lanes@cc-millz

Run more than two Claude Code sessions at once and the sidebar becomes a wall of identical panes. This plugin makes every lane label itself.

⚠️ **Requires** the [agterm](https://agterm.com/) terminal (macOS) — outside it every hook is a silent no-op.

## Core ideas

- **Claude already knows what the session is about** — it auto-titles every conversation. The lane just types a bare `/rename`, reads the new title back, and mirrors it. No extra model call, no cost, no latency.
- **Fires on the first `Stop` *or* the first question** — a turn that asks you something never ends, so it emits no `Stop`. Without the second trigger a session can sit unnamed forever on one unanswered question.
- **Never types into a dialog.** On the question path a prompt is on screen and a Return would answer it, so that path only adopts the auto-title.
- **Status belongs to agterm, role belongs to the name.** The lane never writes agent status: agterm's own Claude adapter does, alone, so the glyph keeps the turn state (active / blocked / completed). Role shows as the emoji and the colour of the sidebar name.
- **A reboot brings the pair back** — each Claude or Codex pane arms a record with its live session id, and agterm's `app.launched` hook restarts every armed pane that came back as a bare shell.
- **One name per pane, and yours wins.** The claim is keyed on the agterm pane, not on Claude's session id, and a `/rename <name>` you typed is adopted as-is instead of regenerated. Headless `claude -p` children (ralphex, revmux, anything `--print` started from a Bash tool) inherit the pane's `AGTERM_*` — every hook refuses them, so they can no longer rename, re-tint or re-pin the pane the interactive Claude owns.

## Components

| Component | Trigger | Description |
|-----------|---------|-------------|
| hook | `Stop`, `PreToolUse` | 🪧 `agterm-lane.sh` — names the lane once from Claude's session title, then applies a role emoji, pane tint and name colour inferred from it |
| hook | `SessionStart` | 📌 `agterm-pair.sh arm` — records this pane's live session id, cwd and resume command in `~/.local/state/agterm-lanes/pairs/<session>.json` |
| hook | `SessionEnd` | 🧹 `agterm-pair.sh disarm` — a deliberate exit (`/exit`, `/clear`, logout) drops the pane from its record |
| script | `on app.launched` | ♻️ `agterm-pair.sh resurrect` — after a reboot, restarts each armed pane that came back as a plain shell |

## ♻️ Reboot recovery

- **A relaunch needs nothing.** In agterm's Live sessions mode the zmx daemons survive an app update or crash, and both panes reattach to the same processes.
- **A reboot loses the agents.** zmx recreates each daemon from its captured command, and `restore-denylist.conf` turns `claude` and `codex` into plain shells. Restore pins never fire in Live mode.
- **`resurrect` checks every fact per pane** before it runs `agtermctl session restart --pane-id … --command <launcher>`: the pane was armed before the current boot, so its agent went down with the machine; the pane is zmx-backed, sits at a shell, and its leader started in this boot; the transcript still exists. Each pane is handled once per boot, so an armed shell after a plain relaunch is listed, never killed. A pane still running its agent is left alone; any other refusal goes to `~/.local/state/agterm-lanes/resurrect.log` and one `agtermctl notify`.
- **Codex panes** are armed by a Codex `SessionStart` hook that runs `agterm-pair.sh arm` (a stable shim that finds this plugin's install path works best). The launcher keeps the pane's own Codex flags, so a peer-chat peer comes back with `--no-daemon`, its `--add-dir` topic grant and its `-c` environment.
- **Wire the resurrector** in `~/.config/agterm/hooks.conf`, with your tool paths on `PATH`, since hooks run under the app's GUI environment:

      on app.launched PATH="/opt/homebrew/bin:$PATH" bash <path to agterm-pair.sh or its shim> resurrect

- **Workers never arm**: a `claude -p` or `codex exec` started inside a pane inherits its `AGTERM_*`, so `arm` requires the hook's own agent to be the pane's foreground program.

## Roles

A decision table — `bug` 🐛, `deploy` 🚀, `review` 🔍, `test` 🧪, `refactor` 🧹, `config` 🔧, `data` 📊, `docs` 📝, everything else 💬. Each role also sets a pane background tint and a sidebar name colour (`session tint <colour> --on name`). Edit `role_style()` in `scripts/agterm-lane.sh` to taste.

## Tuning

Environment variables: `LANE_TYPE_RENAME` (`0` disables keystroke injection entirely), `LANE_IDLE_MIN_MS`, `LANE_TITLE_WAIT_S`, `LANE_TYPE_RETRIES`, `AGTERM_LANE_STATE_DIR`, `AGTERMCTL`.

> **Agent status comes from agterm, not from this plugin.** Run agterm's **Help > Install Agent Status Hooks** once: it writes five Claude entries to `~/.claude/settings.json` (`UserPromptSubmit` and `PostToolUse` → `active --blink`, `Stop` → `completed --auto-reset`, `Notification` permission prompt and `PermissionRequest` → `blocked`). Up to v0.2.0 this plugin shipped its own status hooks; with both installed every status fired twice.

To re-name a lane that has already claimed its name, delete `~/.claude/agterm-lanes/lane-<AGTERM_SESSION_ID>` (the pane id, `agtermctl tree --json`) — and drop the role emoji from its name, since a lane already wearing one counts as named.

---

Part of [cc-millz](../../README.md).
