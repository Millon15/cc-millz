# 🛫 autopilot

    /plugin install autopilot@cc-millz

Type `/autopilot` and walk away. Claude finishes the task without asking you anything, settles open questions with another agent, and shows you at the end what it did and what it decided.

## Commands

| Command | What it does |
|---------|--------------|
| `/autopilot` | 🛫 finish the task of this conversation |
| `/autopilot <task>` | 🎯 finish this task |
| `/autopilot off` | 🛬 stop now and show the page for the work so far |

## How a question gets settled

1. 🔎 **Look it up** in the code, the docs or the history.
2. 🧪 **Test it** with a small probe.
3. 🗣️ **Ask the peer**: a second agent attacks Claude's preferred answer, through [peer-chat](../peer-chat/README.md) or [peer-chat-bg](../peer-chat-bg/README.md).
4. 🧠 **Ask the expert** when the two still disagree or the choice is expensive to reverse, through [`essentials:expert`](../essentials/README.md).

With none of them installed, Claude takes the option that is easiest to undo and says that nobody checked it.

## What stays yours

- 🔒 **Autopilot removes questions, not limits.** A production change, a destructive or public action you did not ask for, a login or a payment is not done. It is prepared, held, and listed first on the page.
- 🗳 **Agreement is not approval.** A yes from the peer or the expert never replaces yours.
- 💬 **You can still talk.** A message during the run is a new instruction, and the run goes on.

## The page at the end

- 📋 **Section 1, the task:** what you asked, what was done, how it was checked, what is still open.
- ⚖️ **Section 2, the key decisions:** the choice, the reason, who said what, what was rejected, the evidence and how to undo it.

It opens over your agterm session through [annotate-document](../annotate-document/README.md). Click any decision to leave a note, and submit: Claude treats your notes as instructions. Without agterm the page opens in your browser.

## Full in agterm

A click on Full starts the same run in the lead Claude session. The mail hook checks the click
with the hub for that pane and conversation. The hub dims its recommendation timer only after
the plugin confirms the start. If `/autopilot` is already running, Full keeps its task and decisions.
A peer's message cannot start a run. Finishing the report restores local dialogs even if the hub
cannot receive the update. The ordinary `/autopilot` command works without the hub.

## How it works

| Component | Event | What it does during a run |
|-----------|-------|---------------------------|
| hook | `PreToolUse` on `AskUserQuestion`, `EnterPlanMode` | 🙅 Refuses the question and tells Claude to settle it |
| hook | `PermissionRequest` | ⏸ Refuses instead of leaving a dialog open; Claude holds the action. Only the plugin's own script still gets the normal dialog |
| hook | `Stop` | 🔁 Sends Claude back to work once, unless it waits for a peer or a job |
| hook | `SessionStart` | 🧾 Registers the loaded plugin for Full in agterm. Restores a run on resume or compaction |

- 📁 **State:** `~/.local/state/autopilot/<session id>/`, or under `$XDG_STATE_HOME`. It holds the run, the decisions and the page, and nothing is written into your repository.
- 🤝 **For other plugins:** `run.json` with `"state": "active"` means that the session is on autopilot. [ask-webrev](../ask-webrev/README.md) reads it and opens no page.

## Good to know

- 🚗 **Use auto mode for a run you walk away from.** The hooks never allow anything. In a session that asks before Bash commands, the plugin's own script is pre-approved only for the turn in which you type `/autopilot`. After a peer reply or a background job, its next call opens a dialog, and the run waits there for you. Other commands that need a yes are held.
- ✍️ **Claude can still write a question as plain text.** No hook can catch that.
- 🧹 **`/clear` starts a new session**, and the run does not follow it.

## Requirements

- Claude Code, and `/usr/bin/python3` 3.9 or later, standard library only. The full path keeps a project's own `python3` out of the hooks
- Optional: peer-chat or peer-chat-bg, essentials, annotate-document with agterm

---

Part of [cc-millz](../../README.md).
