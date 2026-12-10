#!/bin/bash
#
# prompt-submit-skill-eval.sh - skill-eval UserPromptSubmit hook for Claude Code and Codex
#
# Prints the skill-activation instruction worded for one agent. Static: it reads no stdin,
# no project file and no network. Claude Code and Codex both accept a hook that leaves its
# stdin payload unread (Codex ignores the broken pipe, hooks/src/engine/command_runner.rs).
#
# usage:  prompt-submit-skill-eval.sh <claude|codex|rule>
# stdout: claude, codex -> {"hookSpecificOutput":{"hookEventName":"UserPromptSubmit",
#                           "additionalContext":"<text/<agent>.md>"}}
#         rule          -> the bytes of text/rule.md, for agents with no per-prompt hook
# exit:   0 printed · 2 missing or unknown argument

set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

usage() {
	echo "usage: prompt-submit-skill-eval.sh <claude|codex|rule>" >&2
	exit 2
}

json_string() {
	local s="$1"
	s="${s//\\/\\\\}"
	s="${s//\"/\\\"}"
	s="${s//$'\t'/\\t}"
	s="${s//$'\r'/\\r}"
	s="${s//$'\n'/\\n}"
	printf '"%s"' "$s"
}

print_hook_output() {
	local text
	text="$(cat "${root}/text/$1.md")"
	printf '{"hookSpecificOutput":{"hookEventName":"UserPromptSubmit","additionalContext":%s}}\n' \
		"$(json_string "$text")"
}

[ "$#" -eq 1 ] || usage

case "$1" in
claude | codex) print_hook_output "$1" ;;
rule) cat "${root}/text/rule.md" ;;
*) usage ;;
esac
