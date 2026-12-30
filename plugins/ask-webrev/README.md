# ❓ ask-webrev

    /plugin install ask-webrev@cc-millz

Claude's questions open as a page over your agterm session instead of the built-in dialog. Each question comes with the context you need to answer it. You can comment on any part of that context, answer only some of the questions, or answer none.

There is no command to run. Once the plugin is installed, every `AskUserQuestion` call goes through the page.

When the `hub` CLI is available in agterm, the hook registers the open page and its questions.
Answer in the terminal if registration fails.

## What you see

- 📖 **Context first.** One section per question: what Claude is working on, what it found, why it asks now, and what each option leads to.
- 🗳 **The question as a card.** The same options Claude sent, with nothing selected in advance. You can type your own answer instead.
- 💬 **Comments anywhere.** Click a paragraph, a heading, a list item, a table row or a line of code and write. Press `f` to comment on the whole page.
- ⏭ **Skipping is allowed.** Submit always works. A question you leave empty comes back to Claude as skipped.

If you comment and skip, Claude is told to answer your comments first and then ask again only what is still open. A comment never counts as a choice.

## How it works

| Component | Event | What it does |
|-----------|-------|--------------|
| hook | `SessionStart` | 🧾 Tells Claude to send context with every question |
| hook | `PreToolUse` on `AskUserQuestion` | 🪝 Opens the page, waits for you, returns your answers as the tool's result |

- 🔁 **A question without context is refused once.** Claude is told what to add and is expected to ask again. If the retry in the same turn has no context either, the page opens and says "Claude gave no context".
- 📐 **Claude gets exact answers.** Next to the readable result it receives the chosen labels as a list, so two options with commas in their names cannot be confused.
- 📦 **The page is umputun's [webrev](https://github.com/umputun/agterm/tree/master/cookbook/annotate-document)** (MIT). A copy ships with the plugin. When a page is built, two lines of its script are changed so that Submit accepts open questions, and remote loading is switched off. The copied files stay as published.
- 🔒 **Nothing on the page loads from the network.** An image in Claude's context shows as its description and address, because fetching it could send data out.

## When something goes wrong

| Case | Result |
|------|--------|
| The page cannot open, for example because another page is already open over the session | The built-in dialog opens |
| You close the page without submitting | Claude is told that nothing was chosen, and to stop and wait |
| You press `Esc` in Claude | The page closes and the question is declined |
| No answer for 12 hours (time the Mac sleeps may not count) | The page closes and the built-in dialog opens |
| The hook is killed with `SIGKILL` | The page can stay open. Submitting it does nothing, so close it by hand |

The hook closes only its own page: it compares the page ID first. agterm closes whatever is open at that moment, so a page that replaces ours in the instant between the check and the close can be closed too.

## Where the built-in dialog stays

- Outside agterm, and in Claude Code background jobs.
- In a session started with `ASK_WEBREV=0`.
- In a session that runs [`/autopilot`](../autopilot/README.md). There the autopilot plugin refuses the question, so neither a page nor a dialog opens.
- Claude can still ask in plain text. A hook cannot catch that.

## Good to know

- **The page opens in the session that asked.** It does not pull you there from another one. The sidebar marks the waiting session as blocked.
- **Submit before you change the theme.** A theme change reloads the page and drops comments you have not sent.
- **Do not combine it with agterm's own Claude question hook.** Both would answer the same call.
- **Questions take a little longer to appear**, because Claude writes the context first.

## Requirements

- agterm 0.38.1 or later (macOS)
- Python 3.9 or later, standard library only
- Claude Code

---

Part of [cc-millz](../../README.md).
