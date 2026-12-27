# 🚧 agent-claims

    /plugin install agent-claims@cc-millz

Several agents in one checkout overwrite each other's files. This script lets each agent claim the files it edits, and refuses an edit to a file that another live agent has claimed.

⚠️ **Requires** the [agterm](https://agterm.com/) terminal (macOS), Git and Python 3. Outside agterm every hook lets the event through.

⚠️ **Installing the plugin does not turn the guard on.** It only puts the script at `~/.local/bin/agent-claims`. You register the hooks yourself (see Hooks), once per client.

## What it does

- **🚫 Edit guard.** An edit claims its files for the current turn. If another live agent holds one of them, the edit is refused and the agent gets the owner's address, so it can ask.
- **📌 Holds.** `agent-claims hold PATH...` reserves files across turns, or before writing them from the shell. The guard cannot see shell writes.
- **🪪 Session card.** At session start each agent gets a short text: its own agterm address, its peer in the split, and the commands for reading other sessions.
- **👥 Agent list.** `agent-claims ls --agents` lists the agents in every open window with their status and claims.

A claim never blocks anyone after its owner is gone. The script checks the owner's process, its start time and its pane before it refuses an edit.

## Commands

| Command | Description |
|---------|-------------|
| `agent-claims hold PATH... [--note TEXT]` | reserve files until you release them |
| `agent-claims release PATH...` or `release --all` | give them back |
| `agent-claims ls [--json]` | list stored claims |
| `agent-claims ls --agents [--json]` | list agents and what each one holds |
| `agent-claims --hook EVENT` | read a client's hook payload on stdin and answer it |
| `agent-claims --version` | print the installed version |

Exit codes: `0` done, `1` refused or unavailable, `2` wrong usage. Claims are stored in `~/.local/state/agent-claims/claims.sqlite3`.

## Install and update

- **First install.** Run it once by hand before you register any hook:

      bash "$(jq -r '.plugins["agent-claims@cc-millz"][0].installPath' ~/.claude/plugins/installed_plugins.json)/scripts/install.sh"

- **Updates.** The plugin's one hook runs `install.sh --quiet` at Claude's session start and replaces the script when the plugin is newer. An older plugin copy never replaces a newer script.
- **Roll back.** `install.sh --force` installs that copy even when it is older. Update or disable the newer plugin first, or its next session start installs the newer script again.
- **A failed update** changes nothing: the new copy has to run before it takes the old one's place.
- `AGENT_CLAIMS_BIN_DIR` installs somewhere other than `~/.local/bin`.

## Hooks

The script answers Claude Code, Codex, Cursor and Antigravity (`agy`). Register each event once per client. For Claude Code, in `~/.claude/settings.json`:

```json
{
  "hooks": {
    "SessionStart": [{ "hooks": [{ "type": "command", "timeout": 5, "command": "$HOME/.local/bin/agent-claims --hook sessionStart" }] }],
    "UserPromptSubmit": [{ "hooks": [{ "type": "command", "timeout": 5, "command": "$HOME/.local/bin/agent-claims --hook beforeSubmitPrompt" }] }],
    "PreToolUse": [{ "hooks": [{ "type": "command", "timeout": 5, "command": "$HOME/.local/bin/agent-claims --hook preToolUse" }] }],
    "PostToolUse": [{ "hooks": [{ "type": "command", "timeout": 5, "command": "$HOME/.local/bin/agent-claims --hook postToolUse" }] }],
    "Stop": [{ "hooks": [{ "type": "command", "timeout": 5, "command": "$HOME/.local/bin/agent-claims --hook stop" }] }]
  }
}
```

- **Codex** takes the same five events in `~/.codex/hooks.json`.
- **Antigravity** also needs `preModelInvocation`, which delivers the card and mailbox reminders. Set `AGENT_HOOK_AGENT=agy` on its commands if it is not recognised.
- **The plugin registers none of these itself.** A client that already gets them from a shared config would run every check twice.
