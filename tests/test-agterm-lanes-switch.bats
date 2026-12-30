#!/usr/bin/env bats
# shellcheck disable=SC2016

RULE=──────────────────────────────
DRAFT="https://a.b/c?d=1&e=2 - why's it \$HOME \`id\` \\n empty?"

setup() {
	source "$BATS_TEST_DIRNAME/helpers/common.bash"
	SWITCH="$BATS_TEST_DIRNAME/../plugins/agterm-lanes/scripts/agterm-switch.sh"
	export TMP="$BATS_TEST_TMPDIR" STUB_BIN="$BATS_TEST_TMPDIR/bin"
	export PATH="$STUB_BIN:$PATH" AGTERMCTL="$STUB_BIN/agtermctl" AGTERM_SOCKET="$TMP/socket path"
	export AGTERM_LANES_STATE="$TMP/state" AGTERM_LANE_STATE_DIR="$TMP/labels"
	export AGTERM_SESSION_ID=S1 AGTERM_PANE_ID=P1 AGTERM_WINDOW_ID=W1
	export CLAUDE_CONFIG_DIR="$TMP/config" CLAUDE_PID=101
	export CLAUDE_CODE_SESSION_ID=11111111-1111-1111-1111-111111111111
	export TARGET=22222222-2222-2222-2222-222222222222
	export PROJECT="$TMP/Dev's folder ; echo nope"
	REGISTRY="$CLAUDE_CONFIG_DIR/sessions"
	TRANSCRIPT="$CLAUDE_CONFIG_DIR/projects/$(printf %s "$PROJECT" | LC_ALL=C tr -c 'a-zA-Z0-9' '-')/$TARGET.jsonl"
	mkdir -p "$PROJECT" "$STUB_BIN" "$REGISTRY" "$AGTERM_LANES_STATE/pairs" "$(dirname "$TRANSCRIPT")"
	touch "$TMP/log"
	register 101 "$CLAUDE_CODE_SESSION_ID" cli
	jq -nc --arg cwd "$PROJECT" '{type:"user",entrypoint:"cli",cwd:$cwd,message:{content:"fix export"}}' >"$TRANSCRIPT"
	echo '{"type":"custom-title","customTitle":"Fix export"}' >>"$TRANSCRIPT"
	stub ps 'printf "%s 101 90 0 Fri Dec 25 20:50:36 2026 python\n" "$PPID"
		echo "101 10 101 101 Fri Dec 25 20:45:36 2026 claude"
		echo "202 20 202 202 Fri Dec 25 20:45:36 2026 claude"
		echo "10 1 10 101 Fri Dec 25 20:41:36 2026 zsh"
		echo "20 1 20 202 Fri Dec 25 20:41:36 2026 zsh"'
	stub claude '# knows --prefill
		printf "%s|%s|%s\n" "${CLAUDE_CONFIG_DIR:-default}" "$PWD" "$*" >"$TMP/resumed"'
	stub agtermctl 'case "$*" in
		*"--socket $AGTERM_SOCKET") ;;
		*) exit 9 ;;
	esac
	case "$1 $2" in
		"zmx list") cat "$TMP/zmx" ;;
		"window list") echo "{\"result\":{\"windows\":[{\"id\":\"W1\",\"open\":true},{\"id\":\"W2\",\"open\":true}]}}" ;;
		"tree --window") cat "$TMP/$3" ;;
		"session text") cat "$TMP/screen" ;;
		"surface cursor") cat "$TMP/column" ;;
		"session paste") echo "$*" >>"$TMP/log"; [ "$PASTE_LANDS" = 0 ] || cat >>"$TMP/screen" ;;
		"session select") echo "$*" >>"$TMP/log"; exit "$SELECT_STATUS" ;;
		"session restart") echo "$*" >>"$TMP/log"
			while [ "$1" != --command ]; do shift; done
			printf "%s" "$2" >"$TMP/line"; exit "$RESTART_STATUS" ;;
		*) echo "$*" >>"$TMP/log" ;;
	esac'
	export RESTART_STATUS=0 SELECT_STATUS=0 PASTE_LANDS=1 LANE_DRAFT_WAIT_S=0.3
	printf '%s\n❯ ' "$RULE" >"$TMP/screen"
	echo 2 >"$TMP/column"
	echo '{"result":{"zmx":{"inventoryComplete":true,"entries":[{"sessionID":"S1","pane":"left","leaderPID":10},{"sessionID":"S2","pane":"right","leaderPID":20}]}}}' >"$TMP/zmx"
	echo '{"result":{"tree":{"workspaces":[{"sessions":[{"id":"S1","foreground":["claude"],"surfaces":[{"paneID":"P1","id":"surface:S1:left","backedByZmx":true}]}]}]}}}' >"$TMP/W1"
	echo '{"result":{"tree":{"workspaces":[{"sessions":[{"id":"S2","hasSplit":true,"splitForeground":["claude"],"surfaces":[{"paneID":"P2","id":"surface:S2:right","backedByZmx":true}]}]}]}}}' >"$TMP/W2"
}

register() {
	jq -nc --argjson pid "$1" --arg sid "$2" --arg ep "$3" --arg cwd "$TMP" \
		'{pid:$pid,procStart:"Fri Dec 25 20:45:36 2026",sessionId:$sid,kind:"interactive",entrypoint:$ep,cwd:$cwd}' >"$REGISTRY/$1.json"
}

refused() {
	run bash "$SWITCH" "$2"
	[ "$status" = "$1" ]
	jq -e '.action=="refuse" and .done==false and (.reason|length)>0' <<<"$output"
	[ ! -s "$TMP/log" ]
}

@test "check returns both commands and does not rename, focus or restart" {
	run bash "$SWITCH" --check "$TARGET"
	[ "$status" = 0 ]
	jq -e '.action=="switch" and .done==false and (.resume|endswith(env.TARGET)) and (.finder|endswith(env.CLAUDE_CODE_SESSION_ID))' <<<"$output"
	[ ! -s "$TMP/log" ]
}

@test "a moved project resumes in its matching directory and replaces a claimed label without typing" {
	echo '{"type":"user","cwd":"/old","entrypoint":"cli"}' >>"$TRANSCRIPT"
	mkdir "$AGTERM_LANE_STATE_DIR"
	touch "$AGTERM_LANE_STATE_DIR/lane-S1"
	run bash "$SWITCH" "$TARGET"
	[ "$status" = 0 ]
	grep -F 'session restart --window W1 --target S1 --pane-id P1 --command' "$TMP/log"
	env -u CLAUDE_CONFIG_DIR bash -c "$(cat "$TMP/line")"
	[ "$(cat "$TMP/resumed")" = "$CLAUDE_CONFIG_DIR|$PROJECT|--resume $TARGET" ]
	grep -F 'session rename 🐛 Fix-Export --target S1 --window W1' "$TMP/log"
	[ "$(grep -c 'session type' "$TMP/log")" = 0 ]
}

# clausona shape: zsh (10) > node (100) > claude (101), one process group, and agterm reports node.
wrapped_finder() {
	jq '(.. | objects | select(.id? == "S1") | .foreground) = ["node","/bin/clausona","run","claude:work"]' \
		"$TMP/W1" >"$TMP/wrapped"
	mv "$TMP/wrapped" "$TMP/W1"
	export TERMINAL_GROUP="$1"
	stub ps 'printf "%s 101 90 0 Fri Dec 25 20:50:36 2026 python\n" "$PPID"
		echo "101 100 100 $TERMINAL_GROUP Fri Dec 25 20:45:36 2026 claude"
		echo "100 10 100 $TERMINAL_GROUP Fri Dec 25 20:45:35 2026 node"
		echo "10 1 10 $TERMINAL_GROUP Fri Dec 25 20:41:36 2026 zsh"'
}

@test "a finder started through a launcher can switch and prints its profile in both commands" {
	wrapped_finder 100
	run bash "$SWITCH" --check "$TARGET"
	[ "$status" = 0 ]
	jq -e '.action=="switch" and ([.resume, .finder] | all(contains("CLAUDE_CONFIG_DIR=" + env.CLAUDE_CONFIG_DIR + " claude")))' <<<"$output"
}

@test "a finder that does not hold the terminal cannot be replaced" {
	wrapped_finder 300
	refused 3 "$TARGET"
}

@test "a live target without a verified pair cannot be reopened" {
	register 202 "$TARGET" cli
	refused 4 "$TARGET"
}

open_target() {
	register 202 "$TARGET" cli
	jq -n '{left:{paneId:"P2",sessionId:env.TARGET,harness:"claude"}}' >"$AGTERM_LANES_STATE/pairs/S2.json"
}

@test "a verified split in another window gets focus even after swapping sides" {
	open_target
	run bash "$SWITCH" --check "$TARGET"
	[ "$status" = 0 ]
	jq -e '.action=="focus" and .done==false' <<<"$output"
	[ ! -s "$TMP/log" ]
	run bash "$SWITCH" "$TARGET"
	[ "$status" = 0 ]
	grep -F 'window select W2' "$TMP/log"
	grep -F 'session select --window W2 --target S2' "$TMP/log"
	grep -F 'session focus right --window W2 --target S2' "$TMP/log"
	[ "$(grep -c restart "$TMP/log")" = 0 ]
}

@test "a stale target registration with a reused pid does not block a switch" {
	open_target
	jq '.procStart="Thu Dec 24 01:00:00 2026"' "$REGISTRY/202.json" >"$TMP/old"
	mv "$TMP/old" "$REGISTRY/202.json"
	run bash "$SWITCH" --check "$TARGET"
	[ "$status" = 0 ]
	jq -e '.action=="switch" and .done==false' <<<"$output"
	[ ! -s "$TMP/log" ]
}

@test "session selection failure after window selection reports uncertain focus once" {
	open_target
	export SELECT_STATUS=1
	run bash "$SWITCH" "$TARGET"
	[ "$status" = 5 ]
	jq -e '.action=="focus" and .done==false and (.reason|contains("Do not resume"))' <<<"$output"
	[ "$(grep -c 'window select W2' "$TMP/log")" = 1 ]
	[ "$(grep -c 'session select' "$TMP/log")" = 1 ]
	[ "$(wc -l <"$TMP/log")" -eq 2 ]
}

with_draft() {
	run bash "$SWITCH" "$@" "$TARGET" <<<"$DRAFT"
}

@test "a closed session starts with the draft as one literal argument" {
	stub claude '# knows --prefill
		printf "%s\n" "$@" >"$TMP/args"'
	with_draft --draft
	[ "$status" = 0 ]
	jq -e '.action=="switch" and .draft=="prefilled" and (.resume|contains("--prefill=")) and (.finder|contains("--prefill")|not)' <<<"$output"
	for shell in bash zsh; do
		"$shell" -c "$(cat "$TMP/line")"
		[ "$(cat "$TMP/args")" = "$(printf '%s\n' --resume "$TARGET" "--prefill=$DRAFT")" ]
	done
}

@test "a draft becomes one line without control characters" {
	DRAFT=$'first\r\n\e[201~second\tthird'
	with_draft --check --draft
	jq -e '.draft=="will prefill"' <<<"$output"
	jq -e '.resume|endswith("--prefill='"'"'first [201~second third'"'"'")' <<<"$output"
}

@test "a Claude without the flag still switches and says the draft was left out" {
	stub claude ':'
	with_draft --draft
	[ "$status" = 0 ]
	jq -e '.done and (.draft|startswith("not placed")) and (.resume|contains("prefill")|not)' <<<"$output"
	[ "$(grep -c prefill "$TMP/line")" = 0 ]
}

@test "an open session gets the draft pasted after the focus, never typed" {
	open_target
	with_draft --check --draft
	[ ! -s "$TMP/log" ]
	with_draft --draft
	[ "$status" = 0 ]
	jq -e '.action=="focus" and .done and .draft=="pasted"' <<<"$output"
	tail -1 "$TMP/log" | grep -F 'session paste --window W2 --target S2 --pane-id P2 --stdin'
	[ "$(grep -c 'session type' "$TMP/log")" = 0 ]
}

@test "a dialog or existing text in an open session keeps the draft out" {
	open_target
	echo 9 >"$TMP/column"
	with_draft --draft
	jq -e '.done and .draft=="not pasted: the input box already holds text"' <<<"$output"
	echo 2 >"$TMP/column"
	printf '%s\n  Select model\n  ❯ 5. Haiku\n' "$RULE" >"$TMP/screen"
	with_draft --draft
	jq -e '.done and .draft=="not pasted: the session shows no input box"' <<<"$output"
	[ "$(grep -c 'session paste' "$TMP/log")" = 0 ]
}

@test "a paste that never shows up is reported as unknown" {
	open_target
	export PASTE_LANDS=0
	printf '❯ %s\n[Pasted text #1]\n%s\n❯ ' "$DRAFT" "$RULE" >"$TMP/screen"
	with_draft --draft
	[ "$status" = 0 ]
	jq -e '.done and (.draft|startswith("unknown"))' <<<"$output"
}

@test "refuse malformed, unknown and finder ids" {
	refused 2 "$TARGET;echo"
	refused 3 33333333-3333-3333-3333-333333333333
	refused 3 "$CLAUDE_CODE_SESSION_ID"
}

@test "a scratch or unrelated Claude pane cannot be restarted" {
	export AGTERM_PANE_ID=scratch
	refused 3 "$TARGET"
	export AGTERM_PANE_ID=P2 AGTERM_SESSION_ID=S2 AGTERM_WINDOW_ID=W2
	refused 3 "$TARGET"
}

@test "headless caller or recycled finder PID cannot switch" {
	register 101 "$CLAUDE_CODE_SESSION_ID" sdk-cli
	refused 3 "$TARGET"
	stub ps 'printf "%s 101 90 0 Fri Dec 25 20:50:36 2026 python\n" "$PPID"
		echo "101 10 101 101 Fri Dec 25 20:49:36 2026 claude"
		echo "10 1 10 101 Fri Dec 25 20:41:36 2026 zsh"'
	register 101 "$CLAUDE_CODE_SESSION_ID" cli
	refused 3 "$TARGET"
}

@test "a second transcript or an incomplete inventory prevents replacement" {
	mkdir "$CLAUDE_CONFIG_DIR/projects/copy"
	cp "$TRANSCRIPT" "$CLAUDE_CONFIG_DIR/projects/copy/$TARGET.jsonl"
	refused 3 "$TARGET"
	mv "$CLAUDE_CONFIG_DIR/projects/copy" "$TMP/copy"
	echo '{"result":{"zmx":{"inventoryComplete":false}}}' >"$TMP/zmx"
	refused 3 "$TARGET"
}

@test "missing and ambiguous directory are refused" {
	mv "$PROJECT" "$TMP/elsewhere"
	refused 3 "$TARGET"
	mv "$TMP/elsewhere" "$PROJECT"
	mkdir "$TMP/Dev-s folder ; echo nope"
	jq -nc --arg cwd "$TMP/Dev-s folder ; echo nope" '{cwd:$cwd}' >>"$TRANSCRIPT"
	refused 3 "$TARGET"
}

@test "an uncertain restart returns 5 without another attempt" {
	export RESTART_STATUS=1
	run bash "$SWITCH" "$TARGET"
	[ "$status" = 5 ]
	jq -e '.action=="switch" and .done==false' <<<"$output"
	[ "$(grep -c restart "$TMP/log")" = 1 ]
}
