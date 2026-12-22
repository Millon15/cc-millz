#!/bin/bash
#
# session-start-unslop.sh - unslop-kit SessionStart hook
#
# Asks Claude to load the one writing skill, `unslop-kit:unslop`, before its
# first reply. Fires on every SessionStart source (startup, resume, clear,
# compact): compaction drops loaded skills, so the directive comes back with it.
# The directive stays under 1,200 bytes, because it is paid for in every session.
#
# stdin:  SessionStart payload (JSON), drained and ignored.
# stdout: { "hookSpecificOutput": { "hookEventName": "SessionStart",
#                                   "additionalContext": "<directive>" } }
# env:    OPT-IN. Mode = $UNSLOP_HOOK if set, else the first line of
#         ~/.claude/unslop-kit.mode (CLAUDE_CONFIG_DIR-aware), else 0.
#         0/absent = silent (the default: installing the plugin must never
#         pollute a session uninvited). 1 = fire in interactive sessions only:
#         headless/SDK runs (CLAUDE_CODE_ENTRYPOINT sdk-*, as in `claude -p`)
#         stay silent, the contract formats human-facing text, not agent
#         plumbing. force = fire everywhere (A/B tests). The marker file is the
#         durable per-user opt-in: a settings.json {"env":{...}} block does NOT
#         reach hook processes, and declaring UNSLOP_HOOK there even strips an
#         inherited shell export from the hook env (observed on 2.1.235).
# exit:   0 always. A hook must never block session start.
# deps:   jq
#
# Portability: `read -r -d ''` instead of `$(cat <<'EOF' … )` because bash 3.2
# (macOS) mis-parses an apostrophe inside a heredoc nested in $( ).
#
set -euo pipefail

cat >/dev/null || true

mode="${UNSLOP_HOOK:-}"
mode_file="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/unslop-kit.mode"
if [ -z "$mode" ] && [ -r "$mode_file" ]; then
	IFS= read -r mode <"$mode_file" || true
fi
case "$mode" in
force) ;;
1) case "${CLAUDE_CODE_ENTRYPOINT:-}" in sdk*) exit 0 ;; esac ;;
*) exit 0 ;;
esac

IFS= read -r -d '' directive <<'DIRECTIVE' || true
<EXTREMELY-IMPORTANT>
unslop-kit is ON for this session. Before your first reply, and again after any compaction (it drops loaded skills),
call `Skill(skill="unslop-kit:unslop")`. Reading its file is not a substitute, and no second writing skill is needed.

- Chat replies take all three passes: wording, precision, layout. The layout is an English Coach block first when one is
  active, then TL;DR, then Agent pushback and Tradeoffs when they have content, then figure-paragraphs, hard-wrapped at
  120 columns.
- Every other prose you produce takes passes 1 and 2 before it leaves you: commit messages, PR titles and descriptions,
  code comments, docs, Slack, Jira and Linear bodies, handoffs, plans.

Finish with the skill's send-check.
</EXTREMELY-IMPORTANT>
DIRECTIVE

jq -nc --arg ctx "$directive" '{
  hookSpecificOutput: {
    hookEventName: "SessionStart",
    additionalContext: $ctx
  }
}'
