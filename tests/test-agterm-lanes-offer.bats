#!/usr/bin/env bats

setup() {
	source "$BATS_TEST_DIRNAME/helpers/common.bash"
	setup_tmp
	PLUGIN="$BATS_TEST_DIRNAME/../plugins/agterm-lanes"
	OFFER="$PLUGIN/scripts/agterm-offer.sh"
	export LANE_OFFER=1 LANE_OFFER_POLL_S=0.01 LANE_OFFER_SETTLE_S=0
	export AGTERM_LANES_STATE="$TMP/state" AGTERM_LANE_STATE_DIR="$TMP/names"
	export AGTERMCTL="$STUB_BIN/agtermctl" AGTERM_SOCKET="$TMP/socket with spaces"
	export AGTERM_SESSION_ID=S1 AGTERM_WINDOW_ID=W1 AGTERM_PANE_ID=P1 AGTERM_PANE=left
	export CLAUDE_CODE_SESSION_ID=11111111-2222-3333-4444-555555555555
	unset PEER_CHAT_NAME
	export MARK="$AGTERM_LANES_STATE/offers/P1.json"
	CLOSE='{"result":"answered","id":"close"}'
	LOG="$TMP/calls"
	touch "$LOG"
	stub ps 'echo "claude --resume example"'
	stub_agterm
	tree '.'
}

teardown() { teardown_tmp; }

tree() {
	jq -n '[
		{id:"S1",name:"Docs",title:"✳ Fix typo",foreground:["claude"],activePanes:[],
		 hasSplit:true,splitForeground:["codex"],surfaces:[
		   {id:"surface:S1:left",kind:"left",paneID:"P1"},
		   {id:"surface:S1:right",kind:"right",paneID:"P2"}]},
		{id:"S2",name:"Logs",parent:"S1",foregroundShell:"zsh",activePanes:[],
		 surfaces:[{id:"surface:S2:left",kind:"left",paneID:"P3"}]},
		{id:"S3",name:"Other",foreground:["sleep","600"],status:"active"}
	] | '"$1"' | {ok:true,result:{tree:{workspaces:[{sessions:.}]}}}' >"$TMP/tree"
}

stub_agterm() {
	cat >"$AGTERMCTL" <<'STUB'
#!/usr/bin/env bash
printf '%s\n' "$*" >>"$TMP/calls"
case " $* " in *" --socket $AGTERM_SOCKET "*) ;; *) exit 1 ;; esac
case "$1 $2" in
"tree "*) cat "$TMP/tree" ;;
"ask open")
	printf '%s\n' "$@" >"$TMP/dialog"
	echo '{"id":"owned"}' ;;
"ask result")
	[ "$3" = owned ] || exit 1
	[ ! -f "$TMP/change" ] || cp "$TMP/change" "$TMP/tree"
	[ ! -f "$TMP/newer" ] || cp "$TMP/newer" "$MARK"
	cat "$TMP/result" ;;
"ask cancel"|"session close"|"session hud"|"session rename"|"session tint"|"session background") echo ok ;;
*) exit 1 ;;
esac
STUB
	chmod +x "$AGTERMCTL"
}

mark() {
	run bash "$OFFER" done 'Fix "quotes" & $HOME'
	[ "$status" -eq 0 ]
	[ "${#lines[@]}" -eq 1 ]
	TOKEN=$(jq -er '.token | select(length > 0)' "$MARK")
}

claim() {
	mark
	jq '.phase="claimed"' "$MARK" >"$TMP/claim"
	cat "$TMP/claim" >"$MARK"
}

worker() {
	echo "${1:-$CLOSE}" >"$TMP/result"
	run bash "$OFFER" worker "$TOKEN" </dev/null
	[ "$status" -eq 0 ]
}

no_call() {
	run grep -q "$1" "$LOG"
	[ "$status" -eq 1 ]
}

no_close() { no_call '^session close '; }

@test "hook commands match the offer lifecycle" {
	run jq -r '.hooks | to_entries[] | .key as $event | .value[].hooks[].command |
		select(contains("agterm-offer.sh")) | $event + " " + (split(" ") | last)' "$PLUGIN/hooks/hooks.json"
	[ "$(echo "$output" | sort)" = $'SessionEnd withdraw\nSessionStart brief\nStop offer\nUserPromptSubmit withdraw' ]
}

@test "disabled by default, even at session start" {
	unset LANE_OFFER
	run bash "$OFFER" brief </dev/null
	[ "$status" -eq 0 ]
	[ -z "$output" ]
	run bash "$OFFER" done finished
	[ "$status" -eq 1 ]
	[ ! -e "$MARK" ]
	[ ! -s "$LOG" ]
}

@test "brief explains done and a blank summary is a usage error" {
	run bash "$OFFER" brief </dev/null
	[ "$status" -eq 0 ]
	[[ "$output" == *agterm-offer.sh*done* ]]
	run bash "$OFFER" done "   "
	[ "$status" -eq 2 ]
	[ ! -e "$MARK" ]
}

@test "peer, scratch, headless and unidentified callers cannot mark" {
	for setting in PEER_CHAT_NAME=peer AGTERM_PANE=scratch AGTERM_SESSION_ID= AGTERM_PANE_ID= CLAUDE_CODE_SESSION_ID=; do
		run env "$setting" bash "$OFFER" done finished </dev/null
		[ "$status" -eq 1 ]
		[ "${#lines[@]}" -eq 1 ]
	done
	stub ps 'echo "claude -p task"'
	run bash "$OFFER" done finished
	[ "$status" -eq 1 ]
	[ ! -e "$MARK" ]
}

@test "a private mark preserves literal text and suppresses the first rename keystrokes" {
	mark
	[ "$(stat -c %a "$MARK" 2>/dev/null || stat -f %Lp "$MARK")" = 600 ]
	jq -e '.phase=="marked" and .claudeSession==env.CLAUDE_CODE_SESSION_ID and .what=="Fix \"quotes\" & $HOME"' "$MARK"
	run env LANE_TYPE_RENAME=1 sh "$PLUGIN/scripts/agterm-lane.sh" </dev/null
	grep -q '^session rename ' "$LOG"
	no_call '^session type '
}

@test "withdraw before Stop disarms the offer" {
	mark
	unset CLAUDE_CODE_SESSION_ID
	echo '{"session_id":"11111111-2222-3333-4444-555555555555"}' | bash "$OFFER" withdraw
	[ ! -e "$MARK" ]
	run bash "$OFFER" offer </dev/null
	[ "$status" -eq 0 ]
	[ -z "$output" ]
	[ ! -s "$LOG" ]
}

@test "withdraw cancels only the stored ask" {
	claim
	jq '.askId="owned"' "$MARK" >"$TMP/asked"
	cat "$TMP/asked" >"$MARK"
	tree '.[0].ask={id:"foreign"}'
	run bash "$OFFER" withdraw </dev/null
	[ "$status" -eq 0 ]
	[ ! -e "$MARK" ]
	grep -q '^ask cancel owned ' "$LOG"
	no_call 'foreign'
}

@test "a late SessionEnd withdraws only its own Claude session's mark" {
	mark
	echo '{"hook_event_name":"SessionEnd","session_id":"22222222-2222-2222-2222-222222222222"}' | bash "$OFFER" withdraw
	[ "$(jq -r .token "$MARK")" = "$TOKEN" ]
	echo '{"hook_event_name":"SessionEnd","session_id":"11111111-2222-3333-4444-555555555555"}' | bash "$OFFER" withdraw
	[ ! -e "$MARK" ]
}

@test "an obsolete worker cannot consume the newer offer" {
	claim
	old=$TOKEN
	mark
	[ "$old" != "$TOKEN" ]
	run bash "$OFFER" worker "$old"
	[ "$(jq -r .token "$MARK")" = "$TOKEN" ]
	[ ! -f "$TMP/dialog" ]
	no_close
}

@test "an idle split and companion are named and only explicit Close closes the group once" {
	claim
	worker
	grep -qi 'codex' "$TMP/dialog"
	grep -q 'Logs' "$TMP/dialog"
	grep -Fq 'Fix "quotes" & $HOME' "$TMP/dialog"
	for option in '--default continue' '--cancel continue' '--destructive close' '--timeout 43200' '--target S1' '--no-block'; do
		tr '\n' ' ' <"$TMP/dialog" | grep -Fq -- "$option"
	done
	[ "$(grep -c '^session close ' "$LOG")" -eq 1 ]
	grep '^session close ' "$LOG" | grep -q -- '--undoable'
	grep '^session close ' "$LOG" | grep -q -- '--target S1'
	[ ! -e "$MARK" ]
}

@test "Continue, Escape, cancellation and malformed answers keep the session" {
	for answer in '{"result":"answered","id":"continue"}' '{"result":"escaped"}' '{"result":"cancelled","id":"close"}' '{}'; do
		claim
		worker "$answer"
		[ ! -e "$MARK" ]
		no_close
	done
	[ "$(grep -c '^ask open ' "$LOG")" -eq 4 ]
}

@test "a busy, covered or unreadable group never opens a dialog" {
	for change in '.[0].status="blocked"' '.[0].activePanes=["right"]' '.[1].ask={id:"foreign"}' \
		'.[1].overlay=true' '.[0].surfaces+=[{kind:"scratch",id:"surface:S1:scratch",visible:false,paneID:"P4"}]' \
		'del(.[0].splitForeground)' '.[1].foreground=["sleep","600"] | del(.[1].foregroundShell)'; do
		tree "$change"
		claim
		worker
		[ ! -f "$TMP/dialog" ]
		[ ! -e "$MARK" ]
	done
	no_call '^ask cancel '
	no_close
}

@test "unreadable tree fails closed" {
	claim
	echo 'invalid' >"$TMP/tree"
	worker
	[ ! -f "$TMP/dialog" ]
	no_close
}

@test "replacement between answer and close preserves the new token" {
	claim
	jq '.token="replacement" | .phase="marked"' "$MARK" >"$TMP/newer"
	worker
	grep -q '^ask result owned ' "$LOG"
	[ "$(jq -r .token "$MARK")" = replacement ]
	no_close
}

@test "membership, pane, program and activity changes after opening keep the session" {
	for change in '.[2].parent="S1"' '.[0].surfaces[1].paneID="P4"' '.[0].splitForeground=["claude"]' '.[1].status="blocked"'; do
		tree "$change"
		cp "$TMP/tree" "$TMP/change"
		tree '.'
		claim
		worker
		no_close
	done
	[ "$(grep -c '^session hud open Session kept:' "$LOG")" -eq 4 ]
}

@test "a matching Stop claims once and starts one worker" {
	mark
	stub nohup 'echo "$*" >>"$TMP/workers"'
	echo '{"session_id":"22222222-2222-2222-2222-222222222222"}' | bash "$OFFER" offer
	[ "$(jq -r .phase "$MARK")" = marked ]
	for i in 1 2; do
		echo '{"session_id":"11111111-2222-3333-4444-555555555555"}' | bash "$OFFER" offer
	done
	[ "$(jq -r .phase "$MARK")" = claimed ]
	for i in {1..20}; do
		[ ! -s "$TMP/workers" ] || break
		sleep 0.02
	done
	[ "$(cat "$TMP/workers")" = "bash $OFFER worker $TOKEN" ]
}

@test "a headless SessionStart leaves the parent's offer alone" {
	mark
	stub ps 'echo "claude -p child"'
	run bash "$OFFER" brief </dev/null
	[ -z "$output" ]
	[ "$(jq -r .token "$MARK")" = "$TOKEN" ]
}

@test "an unreadable offering pane cannot authorize Close" {
	tree 'del(.[0].foreground)'
	claim
	worker
	[ ! -f "$TMP/dialog" ]
	no_close
}

@test "Claude in a split cannot offer to close a Codex primary" {
	tree '.[0].foreground=["codex"] | .[0].splitForeground=["claude"] |
		.[0].surfaces[0].paneID="P2" | .[0].surfaces[1].paneID="P1"'
	export AGTERM_PANE=right
	claim
	worker
	[ ! -f "$TMP/dialog" ]
	no_close
}

@test "a dialog that cannot list the whole group stays closed" {
	tree '. + [range(4;12) | {id:tostring,parent:"S1",name:"Page",content:"page"}]'
	claim
	worker
	[ ! -f "$TMP/dialog" ]
	no_close
}
