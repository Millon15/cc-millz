#!/usr/bin/env bash
# agterm-offer.sh brief|done|offer|withdraw|worker: ask Continue or Close session when Claude says a task is finished.
#
#   brief          SessionStart hook: withdraw an old offer, tell Claude when to run `done`
#   done <what>    Claude's last act of a finished task: record the offer
#   offer          Stop hook: claim the recorded offer and start the worker
#   withdraw       UserPromptSubmit and SessionEnd hook: drop the offer and cancel its dialog
#   worker <token> the detached dialog itself
#
# Off unless LANE_OFFER=1. Record: offer_file (lib.sh), {token, claudeSession, what, phase: marked|claimed, askId}.
# Deleting the record IS the withdrawal: the worker acts only while the record carries its token.
# Hook verbs stay silent and exit 0.
set -u

# shellcheck source=lib.sh
. "$(dirname "$0")/lib.sh"

poll_s=${LANE_OFFER_POLL_S:-2}
settle_s=${LANE_OFFER_SETTLE_S:-5}
timeout_s=43200
max_message_lines=8
max_failed_polls=3
file=$(offer_file)
lock=$file.lock

enabled() {
	[ "${LANE_OFFER:-0}" = 1 ] && inside_agterm || return 1
	case "${AGTERM_PANE_ID:-}" in '' | *[!0-9A-Za-z-]*) return 1 ;; esac
}

refusal() {
	enabled || { echo "offers are off here (LANE_OFFER=1 inside an agterm pane turns them on)"; return; }
	[ "${AGTERM_PANE:-}" != scratch ] || { echo "a scratch terminal makes no offers"; return; }
	[ -z "${PEER_CHAT_NAME:-}" ] || { echo "a peer-chat peer makes no offers"; return; }
	! headless_claude || echo "a headless run makes no offers"
}

eligible() {
	[ -z "$(refusal)" ]
}

# ------------------------------------------------------------------ record --

lock_is_stale() {
	[ -n "$(find "$lock" -maxdepth 0 -mmin +1 2>/dev/null)" ]
}

# The holder may read a tree and close, so a waiter gives it up to a second.
take_lock() {
	local tries=0
	while ! mkdir "$lock" 2>/dev/null; do
		lock_is_stale && rmdir "$lock" 2>/dev/null && continue
		tries=$((tries + 1))
		[ "$tries" -lt 20 ] || return 1
		sleep 0.05
	done
}

with_lock() {
	local result
	take_lock || return 1
	"$@"
	result=$?
	rmdir "$lock" 2>/dev/null
	return "$result"
}

field() {
	jq -r --arg k "$1" '.[$k] // empty' "$file" 2>/dev/null
}

holds() {
	[ "$(field token)" = "$1" ]
}

write_record() {
	(umask 077 && cat >"$file.tmp.$$") && mv "$file.tmp.$$" "$file"
}

# Runs under the lock, so an update never brings back a record that was withdrawn meanwhile.
update_record() {
	local token=$1 changed
	shift
	holds "$token" || return 1
	changed=$(jq "$@" "$file") || return 1
	printf '%s\n' "$changed" | write_record
}

drop_record() {
	local ask
	ask=$(field askId)
	rm -f "$file"
	[ -z "$ask" ] || ctl ask cancel "$ask" >/dev/null 2>&1
}

drop_own_record() {
	! holds "$1" || drop_record
}

# A lock nobody releases must not keep a withdrawn offer alive.
withdraw_offer() {
	[ -e "$file" ] || return 0
	with_lock drop_record || drop_record
}

replace_record() {
	drop_record
	write_record
}

claim_record() {
	local token=$1
	[ "$(field phase)" = marked ] && update_record "$token" '.phase = "claimed"'
}

# ------------------------------------------------------------------- group --

# Prints {veto, settling, members, lines} for this session with its companions, or nothing when the tree is unreadable.
# `members` is what a close would end, compared before the close; `veto` names why the group is still in use.
# The program of the offering pane may be a wrapper around Claude, so only an unreadable one counts there.
group_facts() {
	ctl tree --json ${AGTERM_WINDOW_ID:+--window "$AGTERM_WINDOW_ID"} 2>/dev/null |
		jq -c --arg session "$AGTERM_SESSION_ID" --arg pane "$AGTERM_PANE_ID" --arg ask "$1" '
		def base: split("/") | last;
		def agent_name:
			(if (.[0] | base | IN("node", "bun")) then .[1] // "" else .[0] end | base) as $program
			| if $program == "claude" and any(.[]; IN("-p", "--print")) then empty
			  elif $program == "codex" and any(.[]; . == "exec") then empty
			  elif ($program | IN("claude", "codex", "cursor-agent", "agy")) then $program
			  else empty end;
		def panes:
			if .content == "page" then []
			else [{role: "left", argv: .foreground, shell: .foregroundShell}]
				+ (if .hasSplit then [{role: "right", argv: .splitForeground, shell: .splitForegroundShell}] else [] end)
			end
			| map(. + {agent: ((.argv // []) | if length > 0 then [agent_name] | first else null end)});
		def has_scratch: .scratch == true or .scratchCwd != null or any(.surfaces[]?; .kind == "scratch");
		def has_overlay:
			.content != "page" and (.overlay == true or ((.paneOverlays // []) + (.hiddenOverlays // []) | length > 0));
		def busy_pane($own):
			first(panes[] | select(.agent == null and .shell == null)
				| if .argv == null then "a pane is unreadable"
				  elif .role != $own then "\(.argv[0] | base) is running"
				  else empty end) // null;
		def codex_leads($own): $own == "right" and any(panes[]; .role == "left" and .agent == "codex");

		[.result.tree.workspaces[]?.sessions[]?] as $all
		| ([$all[] | select(.id == $session)] + [$all[] | select(.parent == $session)]) as $group
		| ([$group[0].surfaces[]? | select(.paneID == $pane) | .kind] | first) as $own
		| def own_role: if .id == $session then $own else null end;
		  def working: (.activePanes // []) as $active
			| if ($active | length) > 0 then $active elif .status == "active" then [.statusPane // "left"] else [] end;
		  def veto:
			own_role as $role
			| if .status == "blocked" then "an agent is waiting for input"
			  elif (working - [$role] | length) > 0 then "an agent is still working"
			  elif .ask != null and .ask.id != $ask then "another question is open"
			  elif has_scratch then "a scratch terminal is open"
			  elif has_overlay then "an overlay is open"
			  elif codex_leads($role) then "Codex is the main agent here"
			  else busy_pane($role) end;
		{
			veto: (if $own == null then "the session is not in the tree"
				else ([$group[] | veto | values] | first) end),
			settling: ($own != null and ($group[0] | working | index($own)) != null),
			members: [$group[] | {id, panes: [.surfaces[]? | {kind, paneID}], foreground, foregroundShell,
				splitForeground, splitForegroundShell}],
			lines: [$group[] | . as $s | [panes[] | .agent // (if .role == ($s | own_role) then "claude" else .shell end)]
				| "- \($s.name | gsub("[[:cntrl:]]"; " "))" + (if length > 0 then " (\(join(", ")))" else "" end)]
		}' 2>/dev/null
}

fact() {
	jq -r --arg k "$2" '.[$k] // empty' <<<"$1"
}

# agterm marks this pane idle from its own Stop hook, which may run after the offer.
settled_facts() {
	local token=$1 deadline facts
	deadline=$((SECONDS + settle_s))
	while holds "$token"; do
		facts=$(group_facts "")
		[ "$(fact "$facts" settling)" = true ] || { printf '%s' "$facts"; return; }
		[ "$SECONDS" -lt "$deadline" ] || return 1
		sleep 0.2
	done
	return 1
}

# Empty facts mean an unreadable tree, which counts as in use.
in_use() {
	[ -n "$1" ] || { echo "agterm's session tree is unreadable"; return; }
	[ "$(fact "$1" settling)" != true ] || { echo "Claude is working again"; return; }
	fact "$1" veto
}

# ------------------------------------------------------------------ dialog --

dialog_message() {
	field what
	echo "Close session ends:"
	jq -r '.lines[]' <<<"$1"
}

open_dialog() {
	ctl ask open "Task finished" --message "$1" --button continue=Continue --button close="Close session" \
		--default continue --cancel continue --destructive close --target "$AGTERM_SESSION_ID" \
		--timeout "$timeout_s" --no-block 2>/dev/null | jq -r '.id // empty' 2>/dev/null
}

# Prints the button id, or nothing for any other end of the dialog.
await_answer() {
	local token=$1 ask=$2 reply failed=0
	while holds "$token"; do
		reply=$(ctl ask result "$ask" 2>/dev/null)
		case "$(jq -r '.result // empty' <<<"$reply" 2>/dev/null)" in
		answered) jq -r '.id' <<<"$reply"; return ;;
		pending) failed=0 ;;
		'') failed=$((failed + 1)); [ "$failed" -lt "$max_failed_polls" ] || return ;;
		*) return ;;
		esac
		sleep "$poll_s"
	done
}

keep_session() {
	ctl session hud open "Session kept: $1" --hide-after 6 --target "$AGTERM_SESSION_ID" >/dev/null 2>&1
}

same_members() {
	[ "$(jq -cS .members <<<"$1")" = "$(jq -cS .members <<<"$2")" ]
}

# Runs under the lock: a prompt that arrives now waits, and one that came earlier already took the token.
close_unless_changed() {
	local token=$1 ask=$2 opened=$3 now reason
	holds "$token" || return 0
	now=$(group_facts "$ask")
	reason=$(in_use "$now")
	[ -n "$reason" ] || same_members "$opened" "$now" || reason="its panes or companions changed"
	[ -z "$reason" ] || { keep_session "$reason"; return 0; }
	ctl session close --undoable --target "$AGTERM_SESSION_ID" >/dev/null 2>&1 || keep_session "agterm refused the close"
}

run_dialog() {
	local token=$1 facts message ask
	facts=$(settled_facts "$token") || return 0
	[ -z "$(in_use "$facts")" ] || return 0
	message=$(dialog_message "$facts")
	[ "$(wc -l <<<"$message")" -le "$max_message_lines" ] || return 0
	holds "$token" || return 0
	ask=$(open_dialog "$message")
	[ -n "$ask" ] || return 0
	with_lock update_record "$token" --arg ask "$ask" '.askId = $ask' ||
		{ ctl ask cancel "$ask" >/dev/null 2>&1; return 0; }
	[ "$(await_answer "$token" "$ask")" = close ] || return 0
	with_lock close_unless_changed "$token" "$ask" "$facts" || keep_session "the last check could not run"
}

# ------------------------------------------------------------------- verbs --

brief() {
	eligible || return 0
	withdraw_offer
	cat <<BRIEF
END-OF-TASK OFFER (agterm). When the user's whole task is finished, run this as your last action, in its own Bash call:
  bash '$(cd "$(dirname "$0")" && pwd)/agterm-offer.sh' done '<what finished, one short line>'
After your reply it asks the user whether to keep or close this session. Run it only when nothing waits on the user, a
peer, a review, CI or a background job. Never run it for a question, a parked run or a blocked stop, or from a subagent.
BRIEF
}

record_done() {
	local what reason
	what=$(printf '%s' "$*" | tr -s '[:cntrl:][:space:]' ' ' | sed 's/^ //; s/ $//' | cut -c1-200)
	[ -n "$what" ] || { echo "usage: agterm-offer.sh done '<what finished>'" >&2; return 2; }
	reason=$(refusal)
	[ -n "$reason" ] || [ -n "${CLAUDE_CODE_SESSION_ID:-}" ] || reason="no Claude session id"
	[ -z "$reason" ] || { echo "no offer: $reason" >&2; return 1; }
	mkdir -p "$(dirname "$file")"
	jq -n --arg token "$(uuidgen)" --arg session "$CLAUDE_CODE_SESSION_ID" --arg what "$what" \
		'{token: $token, claudeSession: $session, what: $what, phase: "marked", askId: null}' |
		with_lock replace_record || { echo "no offer: could not write its record" >&2; return 1; }
	echo "offer recorded: the dialog opens after this turn ends"
}

offer() {
	local session token
	enabled && [ -e "$file" ] || return 0
	session=$(session_id_from_stdin) || session=${CLAUDE_CODE_SESSION_ID:-}
	eligible && [ "$(field claudeSession)" = "$session" ] || return 0
	token=$(field token)
	with_lock claim_record "$token" || return 0
	nohup bash "$0" worker "$token" </dev/null >/dev/null 2>&1 &
}

# A late SessionEnd of an earlier Claude session must not drop the offer of the one that followed it.
ended_elsewhere() {
	jq -e --arg session "$(field claudeSession)" \
		'.hook_event_name == "SessionEnd" and .session_id != $session' >/dev/null 2>&1
}

withdraw() {
	enabled && [ -e "$file" ] && eligible || return 0
	ended_elsewhere || withdraw_offer
}

worker() {
	enabled && [ -n "${1:-}" ] || return 0
	run_dialog "$1"
	with_lock drop_own_record "$1"
}

command -v jq >/dev/null 2>&1 || exit 0
verb=${1:-}
[ "$#" -eq 0 ] || shift
case "$verb" in
done) record_done "$@"; exit ;;
brief | offer | withdraw) "$verb" ;;
worker) worker "$@" ;;
*) echo "usage: agterm-offer.sh brief|done|offer|withdraw|worker" >&2; exit 2 ;;
esac
exit 0
