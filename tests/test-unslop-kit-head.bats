#!/usr/bin/env bats

load helpers/common

setup() {
	KIT="${BATS_TEST_DIRNAME}/../plugins/unslop-kit"
	SKILL="${KIT}/skills/unslop-formatting/SKILL.md"
	HOOK="${KIT}/scripts/session-start-unslop.sh"
	HEAD_RULES="$(sed -n '/^### Agent pushback and tradeoffs$/,/^### /p' "${SKILL}" | tr -s '[:space:]' ' ')"
}

@test "Pass 3 puts Agent pushback and Tradeoffs after the TL;DR in that order" {
	run grep -E '^[0-9]+\. TL;DR.*Agent pushback.*Tradeoffs' "${SKILL}"
	assert_status 0
	assert_contains "${HEAD_RULES}" '**Agent pushback.**'
	assert_contains "${HEAD_RULES}" '**Tradeoffs.**'
}

@test "Pass 3 requires the objection check on design or recommendation turns" {
	assert_contains "${HEAD_RULES}" 'On a design or recommendation turn'
	assert_contains "${HEAD_RULES}" 'what specific objection could change the decision?'
	assert_contains "${HEAD_RULES}" 'The check is mandatory'
}

@test "Pass 3 omits empty headings and none lines" {
	assert_contains "${HEAD_RULES}" 'no heading and no "none" line'
	assert_contains "${HEAD_RULES}" 'A status, lookup or done report gets neither heading'
}

@test "Pass 3 reopens an agreed decision only on invalidating new evidence" {
	assert_contains "${HEAD_RULES}" 'only on new evidence that invalidates the decision'
	assert_contains "${HEAD_RULES}" 'before acting'
}

@test "SessionStart names both conditional headings after the TL;DR" {
	assert_contains "$(tr -s '[:space:]' ' ' <"${HOOK}")" \
		'TL;DR, then Agent pushback and Tradeoffs when they have content, then per paragraph'
}
