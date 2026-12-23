#!/usr/bin/env bats
# tests/test-unslop-kit-head.bats: the contract of the writing skill, of the
# personal chat layout on top of it and of the SessionStart hook that loads both.

load helpers/common

setup() {
	setup_tmp
	KIT="${BATS_TEST_DIRNAME}/../plugins/unslop-kit"
	SKILL="${KIT}/skills/unslop/SKILL.md"
	LAYOUT="${KIT}/skills/unslop-formatting/SKILL.md"
	HOOK="${KIT}/scripts/session-start-unslop.sh"
	HEAD_RULES="$(sed -n '/^3\. \*\*Agent pushback and tradeoffs\*\*/,/^4\. /p' "${LAYOUT}" | tr -s '[:space:]' ' ')"
	export CLAUDE_CONFIG_DIR="${TMP}/config"
	mkdir -p "${CLAUDE_CONFIG_DIR}"
	unset UNSLOP_HOOK CLAUDE_CODE_ENTRYPOINT
}

teardown() { teardown_tmp; }

directive() { UNSLOP_HOOK=force bash "${HOOK}" </dev/null | jq -r '.hookSpecificOutput.additionalContext'; }

@test "the layout puts Agent pushback and Tradeoffs after the TL;DR in that order" {
	assert_contains "$(tr -s '[:space:]' ' ' <"${LAYOUT}")" '**TL;DR**: a bold lead-in'
	assert_contains "${HEAD_RULES}" 'below the TL;DR in that order'
	assert_contains "${HEAD_RULES}" '**Agent pushback.**'
	assert_contains "${HEAD_RULES}" '**Tradeoffs.**'
}

@test "the layout requires the objection check on design or recommendation turns" {
	assert_contains "${HEAD_RULES}" 'On a design or recommendation turn'
	assert_contains "${HEAD_RULES}" 'what specific objection could change the decision?'
	assert_contains "${HEAD_RULES}" 'The check is mandatory'
}

@test "the layout omits empty headings and none lines" {
	assert_contains "${HEAD_RULES}" 'no heading and no "none" line'
	assert_contains "${HEAD_RULES}" 'a status, lookup or done report gets neither'
}

@test "the layout reopens an agreed decision only on invalidating new evidence" {
	assert_contains "${HEAD_RULES}" 'only on new evidence that invalidates the decision'
	assert_contains "${HEAD_RULES}" 'before acting'
}

@test "every cited rule number and shape keeps its id" {
	local wording
	wording="$(sed -n '/^## Pass 1/,/^## Pass 2/p' "${SKILL}")"
	for n in 3 5 7 8 9 10 11 12 13 14 15 16 17 18 19 20 22 23 24 25 26 27 28 29 30 31 32 33; do
		grep -qE "^${n}\. \*\*" <<<"${wording}" || { echo "rule ${n} is missing"; return 1; }
	done
	for shape in 'branch rail' 'state rail' 'sequence rail' 'box map' 'bar:' 'edge list'; do
		grep -qF "${shape}" "${SKILL}" || { echo "shape ${shape} is missing"; return 1; }
	done
	grep -q '^## Drawing the visual$' "${SKILL}"
}

@test "every body paragraph needs a captioned visual, and a large report opens with a map" {
	local flat check
	flat="$(tr -s '[:space:]' ' ' <"${LAYOUT}")"
	check="${flat##*## Send-check}"
	assert_contains "${flat}" 'at least one visual: an italic caption'
	assert_contains "${flat}" 'A large report opens with one annotated map'
	assert_contains "${check}" 'a captioned ASCII visual in a fence'
	assert_contains "${check}" 'A large report opens with its map'
}

@test "measured numbers go to easel, with a hand-drawn fallback" {
	local flat check
	flat="$(tr -s '[:space:]' ' ' <"${LAYOUT}")"
	check="${flat##*## Send-check}"
	assert_contains "${flat}" '2 or more measured numbers on one scale is an easel chart instead when `mcp__easel__chart` is available'
	assert_contains "${flat}" 'on any other refusal draw the bar by hand'
	assert_contains "${flat}" 'get a table only when exact lookup matters'
	assert_contains "${check}" 'or an easel chart its caption names'
	! grep -qi 'easel' "${SKILL}"
}

@test "both skills stay small and ship both license notices" {
	[ "$(wc -c <"${SKILL}")" -le 6500 ]
	[ "$(wc -c <"${LAYOUT}")" -le 4000 ]
	grep -q 'Copyright (c) 2026 Lauren Tan' "${KIT}/skills/unslop/THIRD_PARTY_LICENSES.md"
	grep -q 'Copyright (c) 2026 Umputun' "${KIT}/skills/unslop/THIRD_PARTY_LICENSES.md"
}

@test "the personal layout stays out of the shared writing skill" {
	for own in 'TL;DR' 'Agent pushback' 'English Coach' 'figure-paragraph' '120 columns' 'chat repl'; do
		! grep -qiF "${own}" "${SKILL}" || { echo "unslop carries layout: ${own}"; return 1; }
	done
}

@test "the layout loads the writing skill first" {
	assert_contains "$(tr -s '[:space:]' ' ' <"${LAYOUT}")" '`Skill(skill="unslop-kit:unslop")` call of yours, make that call now'
}

@test "the hook asks for both Skill calls in at most 1,200 bytes" {
	run directive
	assert_status 0
	[ "$(grep -o 'Skill(skill=' <<<"${output}" | wc -l)" -eq 2 ]
	assert_contains "${output}" 'Skill(skill="unslop-kit:unslop")'
	assert_contains "${output}" 'Skill(skill="unslop-kit:unslop-formatting")'
	assert_contains "$(tr -s '[:space:]' ' ' <<<"${output}")" 'TL;DR, then Agent pushback and Tradeoffs when they have content'
	[ "$(wc -c <<<"${output}")" -le 1200 ]
}

@test "the hook is silent without the opt-in and in headless sessions" {
	[ -z "$(bash "${HOOK}" </dev/null)" ]
	echo 1 >"${CLAUDE_CONFIG_DIR}/unslop-kit.mode"
	[ -n "$(bash "${HOOK}" </dev/null)" ]
	[ -z "$(CLAUDE_CODE_ENTRYPOINT=sdk-cli bash "${HOOK}" </dev/null)" ]
}
