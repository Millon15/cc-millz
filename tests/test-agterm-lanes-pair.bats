#!/usr/bin/env bats
# agterm-pair.sh against a stubbed agtermctl serving per-window fixture trees and a zmx inventory.

setup() {
	REPO_ROOT="$(cd "${BATS_TEST_DIRNAME}/.." && pwd)"
	source "${REPO_ROOT}/tests/helpers/common.bash"
	setup_tmp
	PAIR="$REPO_ROOT/plugins/agterm-lanes/scripts/agterm-pair.sh"
	export AGTERM_LANES_STATE="$TMP/state" AGTERMCTL="$STUB_BIN/agtermctl" AGTERM_SOCKET="$TMP/sock with space"
	export AGTERM_SESSION_ID=S1 AGTERM_WINDOW_ID=W1 AGTERM_PAIR_SETTLE_TRIES=1
	cat >"$STUB_BIN/agtermctl" <<AGTERM
#!/usr/bin/env bash
window=
args=("\$@")
for i in "\${!args[@]}"; do [ "\${args[\$i]}" = --window ] && window=\${args[\$((i + 1))]}; done
case "\$1 \$2" in
"window list") jq -n '{ok: true, result: {windows: [{id: "W1", open: true}, {id: "W2", open: true}, {id: "W3", open: false}]}}' ;;
"tree --json") cat "$TMP/tree-\$window.json" 2>/dev/null || echo '{"ok":true,"result":{"workspaces":[]}}' ;;
"zmx list") cat "$TMP/zmx.json" ;;
*) printf '%s|' "\$@" >> '$TMP/agterm.log'; printf '\n' >> '$TMP/agterm.log' ;;
esac
AGTERM
	chmod +x "$STUB_BIN/agtermctl"
	touch "$TMP/claude.jsonl" "$TMP/codex.jsonl" "$TMP/agterm.log"
	mkdir -p "$TMP/topic"
	SOCK='shell_environment_policy.set.AGTERM_SOCKET="/Users/x/Library/Application Support/agterm/agterm.sock"'
	NAME='shell_environment_policy.set.PEER_CHAT_NAME="codex"'
	CLAUDE_ARGV='["claude","--resume","old"]'
	CODEX_ARGV=$(jq -nc --arg s "$SOCK" --arg n "$NAME" --arg t "$TMP/topic" \
		'["codex","--no-daemon","--add-dir",$t,"-c",$s,"-c",$n,"-c","model=\"x\"","-c","shell_environment_policy.set.PEER_CHAT_SYNTHETIC_TOKEN=\"t\"","--dangerously-bypass-approvals-and-sandbox","--yolo","resume","oldthread","--last"]')
	SID_L=11111111-1111-1111-1111-111111111111
	SID_R=22222222-2222-2222-2222-222222222222
	OLD_LEADER=$$
}

teardown() {
	[ -n "${NEW_LEADER:-}" ] && kill "$NEW_LEADER" 2>/dev/null
	teardown_tmp
}

# tree <window> <left argv json|null> <right argv json|null> <right zmx-backed>
tree() {
	jq -n --argjson lf "$2" --argjson rf "$3" --argjson rb "$4" '{ok: true, result: {workspaces: [{sessions: [{
		id: "S1", realized: true, foreground: $lf, foregroundShell: (if $lf == null then "zsh" else null end),
		splitForeground: $rf, splitForegroundShell: (if $rf == null then "zsh" else null end),
		surfaces: [{id: "surface:S1:left", paneID: "PL", backedByZmx: true},
		           {id: "surface:S1:right", paneID: "PR", backedByZmx: $rb}]}]}]}}' >"$TMP/tree-$1.json"
}

# zmx <left leader pid> <right leader pid>
zmx() {
	jq -n --argjson l "$1" --argjson r "$2" '{ok: true, result: {zmx: {inventoryComplete: true, entries: [
		{sessionID: "S1", pane: "left", leaderPID: $l}, {sessionID: "S1", pane: "right", leaderPID: $r}]}}}' >"$TMP/zmx.json"
}

arm() {
	jq -nc --arg s "$2" --arg tp "$3" --arg cwd "$TMP" '{session_id: $s, transcript_path: $tp, cwd: $cwd}' |
		AGTERM_PANE_ID="$1" AGTERM_PAIR_SKIP_OWNER_CHECK=1 bash "$PAIR" arm
}

record() { jq -r "$1" "$TMP/state/pairs/S1.json"; }

arm_both() {
	tree W1 "$CLAUDE_ARGV" "$CODEX_ARGV" true
	arm PR "$SID_R" "$TMP/codex.jsonl"
	arm PL "$SID_L" "$TMP/claude.jsonl"
}

# The machine booted after the arm, and the pane leader started in that boot.
reboot() {
	sleep 1.1
	export AGTERM_PAIR_BOOT_EPOCH=$(date +%s)
	sleep 300 &
	NEW_LEADER=$!
	tree W1 null null "${1:-true}"
	zmx "$NEW_LEADER" "$NEW_LEADER"
}

echo_bin() {
	printf '#!/bin/sh\nprintf "%%s\\n" "$PWD" "$@"\n' >"$STUB_BIN/$1"
	chmod +x "$STUB_BIN/$1"
	printf '#!/bin/sh\nwhile [ "${1#*=}" != "$1" ]; do echo "$1"; shift; done\nexec "$@"\n' >"$STUB_BIN/env"
	chmod +x "$STUB_BIN/env"
}

@test "a hook whose own agent is not the pane's program does not arm" {
	tree W1 "$CLAUDE_ARGV" "$CODEX_ARGV" true
	jq -nc --arg s "$SID_R" '{session_id: $s}' | AGTERM_PANE_ID=PR bash "$PAIR" arm
	[ ! -f "$TMP/state/pairs/S1.json" ]
}

@test "arm finds a pane in a background window" {
	tree W2 "$CLAUDE_ARGV" "$CODEX_ARGV" true
	arm PL "$SID_L" "$TMP/claude.jsonl"
	[ "$(record .left.sessionId)" = "$SID_L" ]
}

@test "the codex launcher keeps only the peer flags and puts the peer env on the process" {
	arm_both
	[ "$(record .right.topicGrant)" = "$TMP/topic" ]
	echo_bin codex
	run bash -c "$(record .right.launcher)"
	[ "$output" = "$(printf '%s\n' AGTERM_SOCKET="/Users/x/Library/Application Support/agterm/agterm.sock" PEER_CHAT_NAME=codex \
		"$TMP" resume "$SID_R" --no-daemon --add-dir "$TMP/topic" -c "$SOCK" -c "$NAME")" ]
}

@test "the claude launcher resumes the live session" {
	arm_both
	echo_bin claude
	run bash -c "$(record .left.launcher)"
	[ "$output" = "$(printf '%s\n' "$TMP" --resume "$SID_L")" ]
}

@test "a relaunch with the agents still running restarts nothing" {
	arm_both
	zmx "$OLD_LEADER" "$OLD_LEADER"
	bash "$PAIR" resurrect
	[ ! -s "$TMP/agterm.log" ]
}

@test "an armed shell after a relaunch with no reboot is listed once, never restarted" {
	arm_both
	sleep 1.1
	sleep 300 &
	NEW_LEADER=$!
	tree W1 null null true
	zmx "$NEW_LEADER" "$NEW_LEADER"
	export AGTERM_PAIR_BOOT_EPOCH=$(( $(record .left.armedEpoch) - 100 ))
	bash "$PAIR" resurrect
	! grep -q "^session|restart|" "$TMP/agterm.log"
	grep -q "no reboot since the arm" "$TMP/state/resurrect.log"
	: >"$TMP/agterm.log"
	bash "$PAIR" resurrect
	[ ! -s "$TMP/agterm.log" ]
}

@test "a reboot is handled once: a later relaunch in the same boot restarts nothing" {
	arm_both
	reboot
	bash "$PAIR" resurrect
	: >"$TMP/agterm.log"
	bash "$PAIR" resurrect
	[ ! -s "$TMP/agterm.log" ]
}

@test "after a reboot both panes restart by pane id in their window" {
	arm_both
	reboot
	bash "$PAIR" resurrect
	[ "$(grep -c '^session|restart|' "$TMP/agterm.log")" = 2 ]
	grep -q 'window|W1|.*pane-id|PR|' "$TMP/agterm.log"
	grep -q -- "--socket|$TMP/sock with space|" "$TMP/agterm.log"
}

@test "an unbacked pane is listed and notified, never restarted" {
	arm_both
	reboot false
	bash "$PAIR" resurrect
	! grep -q 'pane-id|PR|' "$TMP/agterm.log"
	grep -q '^notify|' "$TMP/agterm.log"
	grep -q 'PR: pane not zmx-backed' "$TMP/state/resurrect.log"
}

@test "a missing transcript refuses that side only" {
	arm_both
	trash "$TMP/claude.jsonl" 2>/dev/null || mv "$TMP/claude.jsonl" "$TMP/gone.jsonl"
	reboot
	bash "$PAIR" resurrect
	grep -q 'pane-id|PR|' "$TMP/agterm.log"
	! grep -q 'pane-id|PL|' "$TMP/agterm.log"
}

@test "a topic grant that became a symlink refuses the codex side" {
	arm_both
	trash "$TMP/topic" 2>/dev/null || mv "$TMP/topic" "$TMP/topic.old"
	mkdir -p "$TMP/elsewhere" && ln -s "$TMP/elsewhere" "$TMP/topic"
	reboot
	bash "$PAIR" resurrect
	! grep -q 'pane-id|PR|' "$TMP/agterm.log"
	grep -q 'topic grant not a plain directory' "$TMP/state/resurrect.log"
}

@test "disarm drops the ended session, ignores other ends and a newer arm in the same pane" {
	arm_both
	echo "{\"reason\":\"other\",\"session_id\":\"$SID_L\"}" | AGTERM_PANE_ID=PL bash "$PAIR" disarm
	[ "$(record 'has("left")')" = true ]
	arm PL 33333333-3333-3333-3333-333333333333 "$TMP/claude.jsonl"
	echo "{\"reason\":\"prompt_input_exit\",\"session_id\":\"$SID_L\"}" | AGTERM_PANE_ID=PL bash "$PAIR" disarm
	[ "$(record .left.sessionId)" = 33333333-3333-3333-3333-333333333333 ]
	echo '{"reason":"clear","session_id":"33333333-3333-3333-3333-333333333333"}' | AGTERM_PANE_ID=PL bash "$PAIR" disarm
	[ "$(record 'keys | join(",")')" = right ]
}

@test "disarm skips a lock on another session's record and takes over an abandoned lock on its own" {
	arm_both
	echo '{"left":{"paneId":"PX","sessionId":"55555555-5555-5555-5555-555555555555"}}' >"$TMP/state/pairs/S2.json"
	mkdir "$TMP/state/pairs/S2.lock" "$TMP/state/pairs/S1.lock"
	touch -t 202001010000 "$TMP/state/pairs/S1.lock"
	SECONDS=0
	echo "{\"reason\":\"prompt_input_exit\",\"session_id\":\"$SID_L\"}" | AGTERM_PANE_ID=PL bash "$PAIR" disarm
	[ "$SECONDS" -lt 3 ]
	[ "$(record 'keys | join(",")')" = right ]
	[ ! -d "$TMP/state/pairs/S1.lock" ]
}

@test "a record re-armed during resurrect is never restarted with the stale launcher" {
	arm_both
	reboot
	cat >"$STUB_BIN/ps" <<PS
#!/bin/sh
case "\$*" in *lstart*)
	jq -c '.left.sessionId = "44444444-4444-4444-4444-444444444444" | .left.armedEpoch += 1000' \
		'$TMP/state/pairs/S1.json' >'$TMP/rearmed.json' && mv -f '$TMP/rearmed.json' '$TMP/state/pairs/S1.json' ;;
esac
exec /bin/ps "\$@"
PS
	chmod +x "$STUB_BIN/ps"
	bash "$PAIR" resurrect
	! grep -q 'pane-id|PL|' "$TMP/agterm.log"
	[ "$(record .left.sessionId)" = 44444444-4444-4444-4444-444444444444 ]
}
