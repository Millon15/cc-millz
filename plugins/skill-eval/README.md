# 🧭 skill-eval

    /plugin install skill-eval@cc-millz

A UserPromptSubmit hook that makes the agent check its skills before every prompt and load each relevant one in
full. One plugin serves Claude Code and Codex, each with wording its own runtime can act on, and ships the same
instruction as plain text for agents that have no per-prompt hook.

## Components

| Component | Trigger | Description |
|-----------|---------|-------------|
| hook | `UserPromptSubmit` (Claude Code) | 🔔 `hooks/hooks.json` runs `scripts/prompt-submit-skill-eval.sh claude`: "call `Skill(<name>)` for every relevant skill in one batch, then do the task" |
| hook | `UserPromptSubmit` (Codex) | 🔔 `.codex-plugin/plugin.json` points at `hooks/codex-hooks.json`, which runs the script with `codex`: "open each relevant SKILL.md at its listed path and read it in full". Codex asks once to trust the hook |
| script | `scripts/prompt-submit-skill-eval.sh <claude\|codex\|rule>` | 📜 `claude` and `codex` print one `hookSpecificOutput` JSON object with the text as `additionalContext`; `rule` prints the bytes of `text/rule.md`; any other argument exits 2. Static: no stdin, no file reads beyond its own text, no network |
| text | `text/rule.md` | 📄 The same instruction for Cursor, OpenCode, Antigravity and any agent with no per-prompt hook: copy it into an always-applied rule |

## Why two wordings

- 🧩 **Claude Code** loads a skill through the `Skill` tool, so the Claude text names that call.
- 📖 **Codex** has no `Skill` tool: it lists skills with their paths and reads the file, so the Codex text names the
  read. Codex runs plugin hooks with `CLAUDE_PLUGIN_ROOT` set, so both hook files share one command shape.
- 📄 **Rule-only agents** get no per-prompt context, so the instruction lives in an always-applied rule instead.
