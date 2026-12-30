#!/usr/bin/env bash
# shellcheck disable=SC2329 # write_side, drop_session and claim_side run through with_record_lock
# agterm-pair.sh arm|disarm|resurrect|ls: armed pane records that bring a Claude/Codex split back after a reboot.
#
# Live sessions reattach the same processes after an app relaunch, but a reboot recreates each daemon with its
# captured command, and restore-denylist.conf turns `claude` and `codex` into plain shells. Each agent's
# SessionStart arms its pane here; agterm's `on app.launched` hook runs `resurrect`, which restarts a pane only on
# proof that its agent died with the machine, and lists every other armed shell for a manual resume.
#
#   arm        SessionStart hook (Claude via this plugin, Codex via a stable shim in its own hooks)
#   disarm     Claude SessionEnd hook: a deliberate exit (prompt_input_exit, clear, logout) drops that session
#   resurrect  restart every armed pane that provably came back as a fresh shell
#   ls         print the records
#
# Record: $state/pairs/<agterm-session-id>.json, keys left|right ->
#   {paneId, harness, sessionId, cwd, launcher, topicGrant?, transcript?, armedAt, armedEpoch}
# Hooks stay silent and exit 0.
set -u

# shellcheck source=lib.sh
. "$(dirname "$0")/lib.sh"

state=${AGTERM_LANES_STATE:-${XDG_STATE_HOME:-$HOME/.local/state}/agterm-lanes}
pairs=$state/pairs
socket=${AGTERM_SOCKET:-${AGT_SOCKET:-}}
export AGTERM_SOCKET=$socket

open_windows() {
	ctl window list --json 2>/dev/null | jq -r '.result | (.windows // .)[] | select(.open == true) | .id' 2>/dev/null
}

tree_of() {
	ctl tree --json --window "$1" 2>/dev/null | jq -c '.result // .' 2>/dev/null
}

# Prints {session, side, argv, backed, atShell} for the surface holding pane token $1 in the tree on stdin.
pane_facts() {
	jq -c --arg pane "$1" '
		[.. | objects | select(has("surfaces") and (.surfaces | type) == "array")
		 | . as $s | $s.surfaces[] | select(.paneID == $pane)
		 | (.id | split(":") | last) as $side
		 | {session: $s.id, side: $side, backed: (.backedByZmx == true),
		    argv: (if $side == "right" then $s.splitForeground else $s.foreground end),
		    atShell: (if $side == "right" then ($s.splitForegroundShell != null and $s.splitForeground == null)
		              else ($s.foregroundShell != null and $s.foreground == null) end)}]
		| first // empty'
}

# Prints pane facts plus the window that shows pane token $1, searching this shell's window first.
locate_pane() {
	local window facts
	for window in ${AGTERM_WINDOW_ID:-} $(open_windows); do
		facts=$(tree_of "$window" | pane_facts "$1")
		[ -n "$facts" ] && { jq -c --arg w "$window" '. + {window: $w}' <<<"$facts"; return 0; }
	done
	return 1
}

harness_of() {
	case "${1##*/}" in
	claude) echo claude ;;
	codex) echo codex ;;
	*) return 1 ;;
	esac
}

# The nearest claude or codex above this hook, as "<harness> <its command line>".
own_agent() {
	local p=$PPID line cmd harness
	for _ in 1 2 3 4 5 6 7 8; do
		[ -n "$p" ] && [ "$p" -gt 1 ] 2>/dev/null || return 1
		line=$(ps -o ppid=,command= -p "$p" 2>/dev/null) || return 1
		line=${line#"${line%%[![:space:]]*}"}
		cmd=${line#* }
		harness=$(harness_of "${cmd%% *}") && { printf '%s %s' "$harness" "$cmd"; return 0; }
		p=${line%% *}
	done
	return 1
}

# A worker (`codex exec`, `claude -p`) inherits the pane's AGTERM_* but is not the pane's agent.
pane_agent() {
	local own
	own=$(own_agent) || return 1
	[ "${own%% *}" = "$1" ] || return 1
	case " $(without_draft "${own#* }") " in *" exec "* | *" -p "* | *" --print "*) return 1 ;; esac
}

# The Codex peer launch, reduced to the flags peer-chat-spawn sets: --no-daemon, one --add-dir, --model, and the
# AGTERM_*/PEER_CHAT_* environment both as shell_environment_policy -c entries (shell tools) and as the process env
# (Codex hooks). Anything else on the old argv is dropped.
codex_parts() {
	jq -c '. as $a | reduce range(1; length) as $i ({skip: false, flags: [], env: {}, grant: null};
		if .skip then .skip = false
		else $a[$i] as $w | ($a[$i + 1] // "") as $v
		| if $w == "--no-daemon" then .flags += [$w]
		  elif $w == "--add-dir" then .skip = true
		    | if .grant == null then .grant = $v | .flags += [$w, $v] else . end
		  elif $w == "-m" or $w == "--model" then .skip = true | .flags += [$w, $v]
		  elif $w == "-c" or $w == "--config" then .skip = true
		    | ([$v | capture("^shell_environment_policy\\.set\\.(?<k>AGTERM_ENABLED|AGTERM_SESSION_ID|AGTERM_WINDOW_ID|AGTERM_PANE|AGTERM_PANE_ID|AGTERM_SOCKET|PEER_CHAT_NAME|PEER_CHAT_CLAUDE_COMMAND|PEER_CHAT_CODEX_COMMAND)=(?<j>.*)$")?] | first) as $m
		    | (if $m == null then null else ($m.j | fromjson? // null) end) as $val
		    | if ($val | type) == "string" then .flags += ["-c", $v] | .env[$m.k] = $val else . end
		  elif ($w | IN("-p", "--profile", "-s", "--sandbox", "-a", "--ask-for-approval", "-C", "--cd",
		                "--enable", "--disable", "-i", "--image")) then .skip = true
		  else . end end) | del(.skip)'
}

shell_line() {
	local word line=
	for word in "$@"; do line+=" $(printf '%q' "$word")"; done
	printf '%s' "${line# }"
}

launcher_for() {
	local harness=$1 sid=$2 cwd=$3 parts=$4 word
	local resume=()
	if [ "$harness" = claude ]; then
		resume=(claude --resume "$sid")
	else
		resume=(env)
		while IFS= read -r -d '' word; do resume+=("$word"); done < <(jq -j '.env | to_entries[] | "\(.key)=\(.value)", "\u0000"' <<<"$parts")
		resume+=(codex resume "$sid")
		while IFS= read -r -d '' word; do resume+=("$word"); done < <(jq -j '.flags[] | ., "\u0000"' <<<"$parts")
	fi
	printf 'cd %s && %s' "$(printf '%q' "$cwd")" "$(shell_line "${resume[@]}")"
}

# A hook killed at its timeout leaves its lock behind. No holder runs for a minute, so an older lock has no owner.
release_abandoned() {
	[ -n "$(find "$1" -maxdepth 0 -mmin +1 2>/dev/null)" ] && rmdir "$1" 2>/dev/null
}

# mkdir is atomic, so two panes arming one session at once take turns on its record.
with_record_lock() {
	local lock=$pairs/$1.lock tries=0
	shift
	until mkdir "$lock" 2>/dev/null; do
		release_abandoned "$lock" && continue
		tries=$((tries + 1))
		[ "$tries" -gt 50 ] && return 1
		sleep 0.1
	done
	"$@"
	local status=$?
	rmdir "$lock" 2>/dev/null
	return $status
}

replace_record() {
	local file=$1 tmp
	tmp=$(mktemp "$pairs/.record.XXXXXX")
	cat >"$tmp"
	if jq -e 'length == 0' "$tmp" >/dev/null 2>&1; then
		trash "$tmp" "$file" 2>/dev/null
	else
		mv -f "$tmp" "$file"
	fi
}

write_side() {
	local file=$pairs/$1.json
	{ jq -c --arg side "$2" --argjson entry "$3" '.[$side] = $entry' "$file" 2>/dev/null ||
		jq -nc --arg side "$2" --argjson entry "$3" '{($side): $entry}'; } | replace_record "$file"
}

# Drops a side only while it still belongs to the ended session, so a late SessionEnd keeps a newer arm.
drop_session() {
	local file=$pairs/$1.json
	[ -f "$file" ] || return 0
	jq -e --arg pane "$2" --arg sid "$3" 'any(.[]; .paneId == $pane and .sessionId == $sid)' "$file" >/dev/null || return 0
	jq -c --arg pane "$2" --arg sid "$3" 'with_entries(select(.value.paneId != $pane or .value.sessionId != $sid))' \
		"$file" | replace_record "$file"
}

# Claude Code gives every SessionEnd hook together 1.5 s and ignores a plugin's own timeout there, so disarm opens only
# the records that name its session.
records_naming() {
	grep -lF -- "$1" "$pairs"/*.json 2>/dev/null
}

arm() {
	local payload sid harness facts argv_json cwd transcript parts entry
	payload=$(cat)
	inside_agterm && [ -n "${AGTERM_PANE_ID:-}" ] || return 0
	headless_claude && return 0
	sid=$(session_id_from_stdin <<<"$payload") || return 0
	facts=$(locate_pane "$AGTERM_PANE_ID") || return 0
	argv_json=$(jq -c '.argv // []' <<<"$facts")
	harness=$(harness_of "$(jq -r '.[0] // empty' <<<"$argv_json")") || return 0
	[ -n "${AGTERM_PAIR_SKIP_OWNER_CHECK:-}" ] || pane_agent "$harness" || return 0
	cwd=$(jq -r '.cwd // empty' <<<"$payload")
	cwd=${cwd:-$PWD}
	transcript=$(transcript_path_from_stdin <<<"$payload")
	parts='{"flags":[],"env":{},"grant":null}'
	[ "$harness" = codex ] && parts=$(codex_parts <<<"$argv_json")
	entry=$(jq -nc --arg paneId "$AGTERM_PANE_ID" --arg harness "$harness" --arg sessionId "$sid" --arg cwd "$cwd" \
		--arg launcher "$(launcher_for "$harness" "$sid" "$cwd" "$parts")" --argjson parts "$parts" \
		--arg transcript "$transcript" --arg armedAt "$(date -u +%FT%TZ)" --argjson armedEpoch "$(date +%s)" \
		'{paneId: $paneId, harness: $harness, sessionId: $sessionId, cwd: $cwd, launcher: $launcher,
		  armedAt: $armedAt, armedEpoch: $armedEpoch}
		 + (if $parts.grant == null then {} else {topicGrant: $parts.grant} end)
		 + (if $transcript == "" then {} else {transcript: $transcript} end)')
	mkdir -p "$pairs"
	with_record_lock "$(jq -r .session <<<"$facts")" write_side "$(jq -r .session <<<"$facts")" "$(jq -r .side <<<"$facts")" "$entry"
}

disarm() {
	local payload reason sid file
	payload=$(cat)
	inside_agterm && [ -n "${AGTERM_PANE_ID:-}" ] || return 0
	headless_claude && return 0
	reason=$(jq -r '.reason // empty' <<<"$payload" 2>/dev/null)
	case "$reason" in prompt_input_exit | clear | logout) ;; *) return 0 ;; esac
	sid=$(session_id_from_stdin <<<"$payload") || return 0
	records_naming "$sid" | while IFS= read -r file; do
		with_record_lock "$(basename "$file" .json)" drop_session "$(basename "$file" .json)" "$AGTERM_PANE_ID" "$sid"
	done
}

start_epoch() {
	local started
	started=$(LC_ALL=C ps -o lstart= -p "$1" 2>/dev/null) || return 1
	started=$(printf '%s' "$started" | tr -s ' ')
	[ -n "${started// /}" ] || return 1
	LC_ALL=C date -j -f '%a %b %e %T %Y' "${started% }" +%s 2>/dev/null
}

boot_epoch() {
	[ -n "${AGTERM_PAIR_BOOT_EPOCH:-}" ] && { printf '%s' "$AGTERM_PAIR_BOOT_EPOCH"; return; }
	sysctl -n kern.boottime 2>/dev/null | sed -n 's/^{ sec = \([0-9]*\),.*/\1/p'
}

# Prints why a side may not be restarted, "skip" when there is nothing to do (its agent still runs, or this boot
# already handled it), or nothing when every fact holds: a well-formed record, the pane zmx-backed at a shell, an arm
# from before the current boot (the machine went down with the agent in it), and a pane leader from this boot.
# An armed shell after a relaunch without a reboot has no such proof, so it is listed once per boot, never killed.
refusal() {
	local entry=$1 facts=$2 zmx=$3 boot=$4 transcript grant leader started
	jq -e '(.sessionId | test("^[0-9a-fA-F-]{36}$")) and (.harness | IN("claude", "codex"))
		and (.armedEpoch | type == "number") and (.launcher | length > 0)' <<<"$entry" >/dev/null 2>&1 ||
		{ echo "malformed record"; return; }
	[ "$(jq -r '.handledBoot // 0' <<<"$entry")" != "$boot" ] || { echo skip; return; }
	[ -n "$facts" ] || { echo "pane gone"; return; }
	jq -e '.backed' <<<"$facts" >/dev/null || { echo "pane not zmx-backed"; return; }
	jq -e '.atShell' <<<"$facts" >/dev/null || { echo skip; return; }
	[ "$(jq -r .armedEpoch <<<"$entry")" -lt "$boot" ] || { echo "armed shell with no reboot since the arm"; return; }
	transcript=$(jq -r '.transcript // empty' <<<"$entry")
	[ -n "$transcript" ] && [ -f "$transcript" ] || { echo "transcript missing: ${transcript:-none recorded}"; return; }
	grant=$(jq -r '.topicGrant // empty' <<<"$entry")
	[ -z "$grant" ] || { [ -d "$grant" ] && [ ! -L "$grant" ]; } || { echo "topic grant not a plain directory: $grant"; return; }
	leader=$(jq -r --argjson f "$facts" '.entries[]? | select(.sessionID == $f.session and .pane == $f.side) | .leaderPID // empty' \
		<<<"$zmx" | head -1)
	[ -n "$leader" ] || { echo "no zmx leader for the pane"; return; }
	started=$(start_epoch "$leader") || { echo "leader $leader start time unreadable"; return; }
	[ "$started" -ge "$boot" ] || { echo "pane leader predates this boot"; return; }
}

# Claims a side for this boot: succeeds only while the record still holds this exact arm (pane, session, arm time)
# unhandled, so an arm or disarm that landed after the read is never acted on.
claim_side() {
	local file=$pairs/$1.json entry=$3
	[ -f "$file" ] || return 1
	jq -e --arg side "$2" --argjson e "$entry" --argjson boot "$4" '.[$side] as $now | $now != null
		and $now.paneId == $e.paneId and $now.sessionId == $e.sessionId and $now.armedEpoch == $e.armedEpoch
		and ($now.handledBoot // 0) != $boot' "$file" >/dev/null 2>&1 || return 1
	jq -c --arg side "$2" --argjson boot "$4" '.[$side].handledBoot = $boot' "$file" | replace_record "$file"
}

restart_side() {
	local session=$1 side=$2 entry=$3 trees=$4 zmx=$5 boot=$6 pane facts reason window
	pane=$(jq -r .paneId <<<"$entry")
	facts=$(jq -c '.[]' <<<"$trees" | while IFS= read -r tree; do
		jq -r .tree <<<"$tree" | pane_facts "$pane" | jq -c --arg w "$(jq -r .window <<<"$tree")" '. + {window: $w}'
	done | head -1)
	reason=$(refusal "$entry" "$facts" "$zmx" "$boot")
	[ "$reason" = skip ] && return 0
	with_record_lock "$session" claim_side "$session" "$side" "$entry" "$boot" || return 0
	if [ -z "$reason" ]; then
		window=$(jq -r .window <<<"$facts")
		facts=$(tree_of "$window" | pane_facts "$pane")
		jq -e '.atShell and .backed' <<<"${facts:-null}" >/dev/null 2>&1 || reason="pane changed before restart"
	fi
	if [ -z "$reason" ]; then
		ctl session restart --window "$window" --target "$(jq -r .session <<<"$facts")" --pane-id "$pane" \
			--command "$(jq -r .launcher <<<"$entry")" >/dev/null 2>&1 && return 0
		reason="restart refused"
	fi
	printf '%s %s %s: %s\n' "$(jq -r .harness <<<"$entry")" "$(jq -r .sessionId <<<"$entry")" "$pane" "$reason"
}

# Every open window's tree, once its panes have realized: [{window, tree}].
settled_trees() {
	local tries=0 window trees
	while :; do
		trees=$(for window in $(open_windows); do
			tree_of "$window" | jq -c --arg w "$window" '{window: $w, tree: .}'
		done | jq -sc .)
		jq -e '[.[].tree | .. | objects | select(has("surfaces")) | select(.realized == false)] | length == 0' \
			<<<"$trees" >/dev/null 2>&1 && break
		tries=$((tries + 1))
		[ "$tries" -ge "${AGTERM_PAIR_SETTLE_TRIES:-15}" ] && break
		sleep 2
	done
	printf '%s' "$trees"
}

report_manual() {
	local manual=$1 log=$state/resurrect.log
	[ -n "$manual" ] || return 0
	printf '%s\n%s\n' "$(date -u +%FT%TZ)" "$manual" >>"$log"
	ctl notify "$(printf '%s\n' "$manual" | wc -l | tr -d ' ') pane(s) need a manual resume: $log" --title agterm-lanes \
		>/dev/null 2>&1 || true
}

resurrect() {
	local trees zmx boot file session
	[ -d "$pairs" ] || return 0
	boot=$(boot_epoch)
	[ -n "$boot" ] || { report_manual "every armed pane: boot time unreadable, nothing restarted"; return 0; }
	trees=$(settled_trees)
	zmx=$(ctl zmx list --json 2>/dev/null | jq -c '.result.zmx // empty' 2>/dev/null)
	if ! jq -e '.inventoryComplete == true' <<<"${zmx:-null}" >/dev/null 2>&1; then
		report_manual "every armed pane: zmx inventory incomplete, nothing restarted"
		return 0
	fi
	report_manual "$(for file in "$pairs"/*.json; do
		[ -f "$file" ] || continue
		session=$(basename "$file" .json)
		jq -c 'to_entries[]' "$file" | while IFS= read -r side; do
			restart_side "$session" "$(jq -r .key <<<"$side")" "$(jq -c .value <<<"$side")" "$trees" "$zmx" "$boot"
		done
	done)"
}

list() {
	[ -d "$pairs" ] || return 0
	for file in "$pairs"/*.json; do
		[ -f "$file" ] && jq -c --arg s "$(basename "$file" .json)" '{session: $s} + .' "$file"
	done
	return 0
}

case "${1:-}" in
arm) arm ;;
disarm) disarm ;;
resurrect) resurrect ;;
ls) list ;;
*) [ -t 0 ] || cat >/dev/null ;;
esac
exit 0
