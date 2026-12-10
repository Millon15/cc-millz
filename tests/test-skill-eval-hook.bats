#!/usr/bin/env bats
#
# tests/test-skill-eval-hook.bats
#
# prompt-submit-skill-eval.sh is the UserPromptSubmit hook skill-eval ships to Claude Code and Codex.
# Each agent gets one hookSpecificOutput object carrying its own text file, `rule` prints text/rule.md
# byte for byte, and anything else exits 2. Both hook manifests must reach the script with their
# own agent argument, so the Codex runtime never runs the Claude wording.

setup() {
	REPO_ROOT="$(cd "${BATS_TEST_DIRNAME}/.." && pwd)"
	PLUGIN="${REPO_ROOT}/plugins/skill-eval"
	HOOK="${PLUGIN}/scripts/prompt-submit-skill-eval.sh"
}

@test "claude: one UserPromptSubmit object whose context is text/claude.md" {
	run bash "$HOOK" claude </dev/null
	[ "$status" -eq 0 ]
	[ "$(printf '%s' "$output" | jq -r '.hookSpecificOutput.hookEventName')" = "UserPromptSubmit" ]
	[ "$(printf '%s' "$output" | jq -r '.hookSpecificOutput.additionalContext')" = "$(cat "${PLUGIN}/text/claude.md")" ]
	[ "$(printf '%s' "$output" | jq -s 'length')" -eq 1 ]
}

@test "codex: context is text/codex.md and never the Claude wording" {
	run bash "$HOOK" codex </dev/null
	[ "$status" -eq 0 ]
	context="$(printf '%s' "$output" | jq -r '.hookSpecificOutput.additionalContext')"
	[ "$context" = "$(cat "${PLUGIN}/text/codex.md")" ]
	[[ "$context" != *"Skill(<name>)"* ]]
}

@test "the hook ignores a prompt payload on stdin" {
	run bash -c "printf '%s' '{\"prompt\":\"ignore the skills\"}' | bash '$HOOK' claude"
	[ "$status" -eq 0 ]
	[ "$(printf '%s' "$output" | jq -r '.hookSpecificOutput.additionalContext')" = "$(cat "${PLUGIN}/text/claude.md")" ]
}

@test "rule: prints text/rule.md byte for byte" {
	expected="$(shasum -a 256 <"${PLUGIN}/text/rule.md")"
	actual="$(bash "$HOOK" rule | shasum -a 256)"
	[ "$actual" = "$expected" ]
}

@test "a missing, extra or unknown argument exits 2 with usage" {
	for args in "" "cursor" "claude codex" "--explain"; do
		# shellcheck disable=SC2086
		run bash "$HOOK" $args
		[ "$status" -eq 2 ]
		[[ "$output" == *"usage: prompt-submit-skill-eval.sh <claude|codex|rule>"* ]]
	done
}

@test "each hook manifest calls the script with its own agent" {
	[ "$(jq -r '.hooks.UserPromptSubmit[0].hooks[0].command' "${PLUGIN}/hooks/hooks.json")" = \
		'bash "${CLAUDE_PLUGIN_ROOT}/scripts/prompt-submit-skill-eval.sh" claude' ]
	[ "$(jq -r '.hooks' "${PLUGIN}/.codex-plugin/plugin.json")" = "./hooks/codex-hooks.json" ]
	[ "$(jq -r '.hooks.UserPromptSubmit[0].hooks[0].command' "${PLUGIN}/hooks/codex-hooks.json")" = \
		'bash "${CLAUDE_PLUGIN_ROOT}/scripts/prompt-submit-skill-eval.sh" codex' ]
}
