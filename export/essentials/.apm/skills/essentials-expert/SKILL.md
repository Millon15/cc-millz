---
name: "essentials-expert"
description: "Ask one other top model (Fable, Astra, Opus, or Mythos for security) for advice, through the `expert-ask` command. Use when the user says \"ask the expert\", or, where `expert.mode` is `auto`, when two different fixes failed, a costly choice stays tied, or a blocker survives research."
---

Set SKILL_DIR to the absolute directory containing this SKILL.md before running bundled commands. Keep the working directory at the target project; bundled paths are resolved from SKILL_DIR.

# Expert

One expert reads one written brief and gives advice. It cannot edit files, and its advice is never the user's approval.

## 1. Decide whether to ask

The file `expert.mode` in the Claude folder in use says who may start an expert:

| Mode | Who decides |
| --- | --- |
| `0`, or no file | nobody: tell the user that the expert is off |
| `1` | the user, by asking for the expert |
| `auto` | the user, or you when one of the reasons below applies |

Reasons in `auto`:

- Two different fixes for the same problem failed.
- A choice that is expensive to reverse is still tied after you compared the options.
- A technical blocker remains after you searched the code and the documentation.

A configured peer goes first on questions it covers. When the user asks for the expert, skip the peer. The user typing `/autopilot`
allows the expert for that run in mode `1` too, and there the peer still goes first. If you are the peer in someone
else's session, leave the expert to that session.

## 2. Pick the model and the effort

Read [choose-expert.md](references/choose-expert.md) before every question. It holds the fixed model order and the effort for each kind
of question. Open [anthropic-benchmarks.md](references/anthropic-benchmarks.md) or
[openai-benchmarks.md](references/openai-benchmarks.md) only for a number that it does not have.

## 3. Write the brief

Write a file of at most 24 KB in a private temporary or git-ignored folder:

- **Goal**: the result the user wants.
- **Rulings**: the user's decisions and limits, in their own words.
- **Evidence**: what you know, with file paths and lines. Astra cannot open files, so quote what it needs.
- **Tried**: what failed, and how it failed.
- **Question**: exactly one.

Replace every secret, card number and piece of customer data with a placeholder.

## 4. Ask, and let it finish

Once per session, install or update the command, in a call of its own:

```bash
bash "${SKILL_DIR}/_plugin/scripts/expert-install.sh" --quiet
```

No output means that `expert-ask` works by name. If it prints a full path, use that path in every command below. Then ask:

```bash
expert-ask --model fable --effort high --brief <file>
```

Run it in the background, with no timeout, and go on with work that does not depend on the answer. One session runs one expert at a
time. `expert-ask status` shows the model, the effort, the elapsed time, the time since the last event, the current step and the tokens.
A long silence is normal at high effort: let the run end by itself, unless the user asks you to stop it.

If a permission check denies the command, no expert was asked. Tell the user, and do not try another way.

## 5. Act on the status

The first line of the output is a JSON object with the `status`. Only `answered` comes with advice. What each status means for the next
model is in [choose-expert.md](references/choose-expert.md).

1. Check every claim you act on, in the code or in a source.
2. Tell the user in one line: which model, which effort, whether the served model was verified, and what the advice changed. For Astra
   say "Astra requested, served model unverified".
3. Ask the user for every decision that was theirs before the advice.
