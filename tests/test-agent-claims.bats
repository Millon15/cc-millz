#!/usr/bin/env bats
# shellcheck disable=SC2030,SC2031

# The two-line scripts that hook files call; each one runs the agent-claims beside it.
wrapper() {
  # shellcheck disable=SC2016
  printf '#!/usr/bin/env bash\nexec "${0%%/*}/agent-claims" --hook "%s"\n' "$2" >"$BATS_TEST_TMPDIR/bin/$1"
  chmod +x "$BATS_TEST_TMPDIR/bin/$1"
}

setup() {
  bats_require_minimum_version 1.5.0
  export AGENT_CLAIMS_DIR="$BATS_TEST_TMPDIR/store"
  export AGTERM_LANES_STATE="$BATS_TEST_TMPDIR/lanes"
  export AGTERM_SOCKET="$BATS_TEST_TMPDIR/agent socket"
  export AGTERM_WINDOW_ID=w1
  export AGTERM_SESSION_ID=session-1
  export AGTERM_PANE_ID=pane-a
  export AGTERMCTL="$BATS_TEST_TMPDIR/agtermctl"
  export AGTERM_TREE="$BATS_TEST_TMPDIR/tree"
  export AGTERM_CALLS="$BATS_TEST_TMPDIR/calls"
  export AGENT_HOOK_AGENT=codex
  export LC_ALL=C
  mkdir -p "$BATS_TEST_TMPDIR/bin" "$AGTERM_LANES_STATE/pairs" "$AGTERM_TREE"
  ln -s "$BATS_TEST_DIRNAME/../plugins/agent-claims/scripts/agent-claims" "$BATS_TEST_TMPDIR/bin/agent-claims"
  wrapper agent-claims-hook.sh "\${1:-}"
  wrapper agterm-card.sh "\${1:-sessionStart}"
  claims="$BATS_TEST_TMPDIR/bin/agent-claims"
  hook="$BATS_TEST_TMPDIR/bin/agent-claims-hook.sh"
  card="$BATS_TEST_TMPDIR/bin/agterm-card.sh"
  repo="$BATS_TEST_TMPDIR/repo"
  git init -qb claim-test "$repo"
  cd "$repo" || return
  printf 'initial\n' >shared.txt
  tree w1 pane-a pane-b pane-c pane-d

  cat >"$AGTERMCTL" <<'STUB'
#!/usr/bin/env bash
set -eu
printf '%s\n' "$*" >> "$AGTERM_CALLS"
case "$1 $2" in
  'tree --json')
    window=w1
    while (( $# )); do
      if [[ $1 == --window ]]; then window=$2; fi
      shift
    done
    cat "$AGTERM_TREE/$window.json"
    ;;
  'window list')
    if [[ -f $AGTERM_TREE/failure ]]; then exit 1; fi
    if [[ -f $AGTERM_TREE/w2.json ]]; then
      printf '%s\n' '{"result":{"windows":[{"id":"w1","open":true},{"id":"w2","open":true}]}}'
    else
      printf '%s\n' '{"result":{"windows":[{"id":"w1","open":true}]}}'
    fi
    ;;
  'zmx list')
    if [[ -f $AGTERM_TREE/zmx.json ]]; then
      cat "$AGTERM_TREE/zmx.json"
    else
      printf '%s\n' '{"result":{"zmx":{"inventoryComplete":true,"entries":[]}}}'
    fi
    ;;
  'msg read') printf '%s\n' '{"result":{"messages":[{"body":"UNTRUSTED-PEER-TEXT"}]}}' ;;
  'session context' | 'session status' | notify*) ;;
  *) exit 91 ;;
esac
STUB
  chmod +x "$AGTERMCTL"
}

tree() {
  local window=$1
  shift
  jq -n --args '
    {result:{tree:{workspaces:[{sessions:[{
      id:"session-1", foreground:["codex"], splitForeground:["claude"],
      context:"working", surfaces:($ARGS.positional | to_entries | map({
        kind: (if .key==0 then "left" else "right" end), paneID:.value, pendingMessages:1
      }))
    }]}]}}}' -- "$@" >"$AGTERM_TREE/$window.json"
}

codex_event() {
  local event=$1 path=$2 turn=$3 thread=${4:-thread-a}
  local event_name=PreToolUse
  case "$event" in
    stop) event_name=Stop ;;
    postToolUse) event_name=PostToolUse ;;
  esac
  jq -n --arg path "$path" --arg turn "$turn" --arg thread "$thread" --arg event "$event_name" --arg cwd "$PWD" '
    {hook_event_name:$event,session_id:$thread,turn_id:$turn,cwd:$cwd,
     tool_name:"apply_patch", tool_input:{command:("*** Begin Patch\n*** Update File: "+$path+"\n*** End Patch")}}' |
    "$hook" "$event"
}

agent_start() {
  jq -n --arg id "$1" --arg cwd "$PWD" '{session_id:$id,cwd:$cwd,hook_event_name:"SessionStart"}' |
    "$card" sessionStart
}

claim_from_other_session() {
  python3 - "$claims" "$@" <<'PY'
import os
import runpy
import subprocess
import sys
from pathlib import Path

script, state, window, visible = sys.argv[1:]
claims = runpy.run_path(script)
requester = claims["address"]()
holder = claims["Address"](requester.socket, "held-session", "held-pane")
holder_key = holder.session, holder.pane
path = claims["edit_paths"](Path.cwd(), ["shared.txt"])
os.environ["AGENT_CLAIMS_DIR"] += f"-{state}-{window}"

def fixture_ps(*args):
    if state == "live":
        return "Thu Jan 1 00:01:40 1970"
    if state == "unreadable":
        raise subprocess.CalledProcessError(1, args, stderr="Permission denied")
    raise subprocess.CalledProcessError(1, args, stderr="")

claims["process_state"].__globals__["ps"] = fixture_ps
process = "" if state == "unknown" else "9:100"
with claims["transaction"]() as db:
    holder_generation = claims["root_for"](db, holder, process=process, window=window)
    requester_generation = claims["root_for"](db, requester, window="w1")
assert claims["claim_paths"](holder, holder_generation, {}, window, path) is None

panes = {holder_key: ({}, {})} if visible == "visible" else {}
conflict = claims["claim_paths"](requester, requester_generation, panes, "w1", path, turn="edit")
with claims["transaction"](write=False) as db:
    row = db.execute("SELECT session,kind FROM claims").fetchone()
print("deny" if conflict else "allow", row["session"], row["kind"])
PY
}

@test "the startup card names the exact pane token and an armed live peer" {
  printf '%s\n' '{"right":{"paneId":"pane-b","harness":"claude","sessionId":"peer","armedAt":1,"launcher":"SECRET"}}' >"$AGTERM_LANES_STATE/pairs/session-1.json"
  jq '.result.tree.workspaces[0].sessions[0].context = ""' "$AGTERM_TREE/w1.json" >"$AGTERM_TREE/empty.json"
  mv "$AGTERM_TREE/empty.json" "$AGTERM_TREE/w1.json"
  run agent_start thread-a
  [ "$status" -eq 0 ]
  card=$(jq -r '.hookSpecificOutput.additionalContext' <<<"$output")
  [[ $card == *'Pane: pane-a (left)'* ]]
  [[ $card == *'Paired peer: session-1:pane-b (claude)'* ]]
  [[ $card != *SECRET* ]]
  [ "$(wc -l <<<"$card")" -le 25 ]
  grep -F 'session context repo@claim-test --target session-1 --window w1' "$AGTERM_CALLS"
}

@test "the card is silent outside agterm and for an unknown pane" {
  AGTERM_PANE_ID='' run agent_start unbound
  [ "$status" -eq 0 ]
  [ -z "$output" ]
  AGTERM_PANE_ID=unknown run agent_start wrong
  [ "$status" -eq 0 ]
  [ -z "$output" ]
  [ ! -d "$AGENT_CLAIMS_DIR" ]
}

@test "the card uses Agy's native SessionStart injection" {
  AGENT_HOOK_AGENT=agy run agent_start conversation-a
  [ "$status" -eq 0 ]
  jq -e '.injectSteps[0].systemMessage.systemMessage | contains("Pane: pane-a")' <<<"$output"
}

@test "two simultaneous holds produce one winner and one handoff" {
  AGTERM_PANE_ID=pane-a "$claims" hold shared.txt >"$BATS_TEST_TMPDIR/a" 2>&1 &
  a=$!
  AGTERM_PANE_ID=pane-b "$claims" hold shared.txt >"$BATS_TEST_TMPDIR/b" 2>&1 &
  b=$!
  a_exit=0
  b_exit=0
  wait "$a" || a_exit=$?
  wait "$b" || b_exit=$?
  [[ "$a_exit:$b_exit" == 0:1 || "$a_exit:$b_exit" == 1:0 ]]
  grep -F 'msg send' "$BATS_TEST_TMPDIR/a" "$BATS_TEST_TMPDIR/b"
  "$claims" ls --json | jq -e 'length == 1'
}

@test "a symlink or dot-dot names the same path and failure reserves none of a batch" {
  mkdir dir
  ln -s "$repo" dir/alias
  "$claims" hold shared.txt
  AGTERM_PANE_ID=pane-b run "$claims" hold new.txt dir/alias/dir/../shared.txt
  [ "$status" -eq 1 ]
  [[ $output == *pane-a* && $output == *claim-test* ]]
  "$claims" ls --json | jq -e 'length == 1 and (.[0].path | endswith("/shared.txt"))'
}

@test "an absent owner can be reclaimed but failure to inspect other windows preserves the claim" {
  "$claims" hold shared.txt
  python3 - "$AGENT_CLAIMS_DIR/claims.sqlite3" "$AGTERM_SOCKET" "$AGTERM_SESSION_ID" "$AGTERM_PANE_ID" <<'PY'
import sqlite3
import sys

with sqlite3.connect(sys.argv[1]) as db:
    db.execute("UPDATE roots SET process='' WHERE socket=? AND session=? AND pane=?", sys.argv[2:])
PY
  tree w1 pane-b
  touch "$AGTERM_TREE/failure"
  AGTERM_PANE_ID=pane-b run "$claims" hold shared.txt
  [ "$status" -eq 1 ]
  [[ $output == *pane-a* ]]
  "$claims" ls --json | jq -e '.[0].pane == "pane-a"'
  printf '%s\n' '{"result":{"tree":{"workspaces":[]}}}' >"$AGTERM_TREE/w2.json"
  mv "$AGTERM_TREE/failure" "$AGTERM_TREE/recovered"
  AGTERM_PANE_ID=pane-b "$claims" hold shared.txt
  "$claims" ls --json | jq -e '.[0].pane == "pane-b"'
  grep -F 'zmx list --json' "$AGTERM_CALLS"
}

@test "an owner in another window keeps the claim" {
  "$claims" hold shared.txt
  tree w1 pane-b
  tree w2 pane-a
  AGTERM_PANE_ID=pane-b run "$claims" hold shared.txt
  [ "$status" -eq 1 ]
  [[ $output == *pane-a* ]]
  grep -F 'tree --json --window w2' "$AGTERM_CALLS"
}

@test "a confirmed live process keeps a hold with a missing or stale window record" {
  run claim_from_other_session live '' hidden
  [ "$status" -eq 0 ]
  [ "$output" = "deny held-session hold" ]
  run claim_from_other_session live w1 hidden
  [ "$status" -eq 0 ]
  [ "$output" = "deny held-session hold" ]
  run ! grep -F 'zmx list' "$AGTERM_CALLS"
}

@test "a departed process can be reclaimed even while its pane remains visible" {
  run claim_from_other_session departed w1 visible
  [ "$status" -eq 0 ]
  [ "$output" = "allow session-1 turn" ]
  [ ! -e "$AGTERM_CALLS" ]
}

@test "a running daemon in a closed window protects a hold without a process fingerprint" {
  printf '%s\n' '{"result":{"zmx":{"inventoryComplete":true,"entries":[{"sessionID":"held-session","pane":"right","state":"claimed","observation":"running","windowState":"closed"}]}}}' >"$AGTERM_TREE/zmx.json"
  run claim_from_other_session unknown '' hidden
  [ "$status" -eq 0 ]
  [ "$output" = "deny held-session hold" ]
  grep -F 'zmx list --json' "$AGTERM_CALLS"
}

@test "an unreadable process and incomplete daemon inventory preserve the claim" {
  printf '%s\n' '{"result":{"zmx":{"inventoryComplete":false,"entries":[]}}}' >"$AGTERM_TREE/zmx.json"
  run claim_from_other_session unreadable w1 hidden
  [ "$status" -eq 0 ]
  [ "$output" = "deny held-session hold" ]
  grep -F 'zmx list --json' "$AGTERM_CALLS"
}

@test "a replacement thread reclaims and an old Stop cannot release the new thread's claim" {
  agent_start old >/dev/null
  codex_event preToolUse shared.txt turn-1 old
  agent_start replacement >/dev/null
  codex_event preToolUse shared.txt turn-2 replacement
  codex_event stop shared.txt turn-2 old
  "$claims" ls --json | jq -e 'length == 1 and .[0].pane == "pane-a"'
  codex_event stop shared.txt turn-2 replacement
  "$claims" ls --json | jq -e 'length == 0'
}

@test "Stop releases only the exact turn and preserves the explicit hold" {
  "$claims" hold explicit.txt --note 'keep across turns'
  codex_event preToolUse shared.txt turn-1
  codex_event preToolUse second.txt turn-2
  codex_event preToolUse second.txt turn-3
  codex_event stop shared.txt turn-1
  codex_event stop second.txt turn-2
  "$claims" ls --json | jq -e '[.[].kind] == ["hold","turn"]'
  codex_event stop second.txt turn-3
  "$claims" ls --json | jq -e 'length == 1 and .[0].note == "keep across turns"'
  "$claims" release --all
  "$claims" ls --json | jq -e 'length == 0'
}

@test "a subagent Stop leaves the root claim alone even with the same session and turn" {
  codex_event preToolUse shared.txt turn-1
  printf '%s\n' '{"hook_event_name":"SubagentStop","session_id":"thread-a","turn_id":"turn-1","agent_id":"child"}' |
    "$hook" stop
  "$claims" ls --json | jq -e 'length == 1'
}

@test "a Codex move checks its destination and acquires neither side on conflict" {
  "$claims" hold destination.txt
  export AGTERM_PANE_ID=pane-b
  jq -n '{hook_event_name:"PreToolUse",session_id:"other",turn_id:"turn",tool_name:"apply_patch",
          tool_input:{command:"*** Begin Patch\n*** Update File: source.txt\n*** Move to: destination.txt\n*** End Patch"}}' |
    "$hook" preToolUse | jq -e '.hookSpecificOutput.permissionDecision == "deny"'
  "$claims" ls --json | jq -e 'length == 1 and (.[0].path|endswith("/destination.txt"))'
}

@test "each CLI receives a native denial and Agy receives neutral PreToolUse and Stop decisions" {
  "$claims" hold shared.txt
  export AGTERM_PANE_ID=pane-b
  claude='{"session_id":"other","tool_name":"Edit","tool_input":{"file_path":"shared.txt"}}'
  cursor='{"conversation_id":"other","tool_name":"Write","tool_input":{"path":"shared.txt"}}'
  agy='{"conversationId":"other","toolCall":{"name":"edit_file","args":{"Path":"shared.txt"}}}'
  export AGENT_HOOK_AGENT=claude
  "$hook" preToolUse <<<"$claude" | jq -e '.hookSpecificOutput.permissionDecision == "deny"'
  export AGENT_HOOK_AGENT=cursor
  "$hook" preToolUse <<<"$cursor" | jq -e '.permission == "deny" and (.agent_message|contains("pane-a"))'
  export AGENT_HOOK_AGENT=agy
  "$hook" preToolUse <<<"$agy" | jq -e '.decision == "deny" and (.reason|contains("Re-read"))'
  "$hook" preToolUse <<<'{"toolCall":{"name":"read_file","args":{"Path":"shared.txt"}}}' |
    jq -e '. == {"decision":"allow"}'
  "$hook" stop <<<'{"conversationId":"other","fullyIdle":true}' | jq -e '. == {"decision":"stop"}'
}

@test "a mailbox check never acknowledges or injects peer text" {
  codex_event preToolUse shared.txt turn-1
  run codex_event postToolUse shared.txt turn-1
  [ "$status" -eq 0 ]
  jq -e '.hookSpecificOutput.additionalContext | contains("unread mail")' <<<"$output"
  [[ $output != *UNTRUSTED-PEER-TEXT* ]]
  run ! grep -F 'msg read' "$AGTERM_CALLS"
  run ! grep -F -- --ack "$AGTERM_CALLS"
}

@test "an in-process Claude subagent claims a file for the root turn" {
  export AGENT_HOOK_AGENT=claude
  agent_start root >/dev/null
  "$hook" preToolUse <<<'{"session_id":"root","agent_id":"child","tool_name":"Edit",
                         "tool_input":{"file_path":"shared.txt"}}'
  AGTERM_PANE_ID=pane-b run "$claims" hold shared.txt
  [ "$status" -eq 1 ]
  "$hook" stop <<<'{"session_id":"root","hook_event_name":"Stop"}'
  "$claims" ls --json | jq -e 'length == 0'
}

@test "Agy releases its claims only at a fully idle Stop" {
  export AGENT_HOOK_AGENT=agy
  "$hook" preToolUse <<<'{"conversationId":"root","rootConversationId":"root",
                         "toolCall":{"name":"edit_file","args":{"Path":"shared.txt"}}}'
  "$hook" stop <<<'{"conversationId":"root","fullyIdle":false}'
  "$claims" ls --json | jq -e 'length == 1'
  "$hook" stop <<<'{"conversationId":"root","fullyIdle":true}'
  "$claims" ls --json | jq -e 'length == 0'
}

@test "Agy delivers a mailbox nudge on PreInvocation and uses a neutral PostToolUse response" {
  export AGENT_HOOK_AGENT=agy
  "$claims" hold shared.txt
  payload='{"conversationId":"root","rootConversationId":"root"}'
  "$hook" postToolUse <<<"$payload" | jq -e '. == {}'
  run ! grep -F 'msg read' "$AGTERM_CALLS"
  run "$hook" preModelInvocation <<<"$payload"
  [ "$status" -eq 0 ]
  jq -e '.injectSteps[0].systemMessage.systemMessage | contains("unread mail")' <<<"$output"
  [[ $output != *UNTRUSTED-PEER-TEXT* ]]
  run ! grep -F -- --ack "$AGTERM_CALLS"
}

@test "two Git worktrees can hold files with the same relative path" {
  git -c user.name=Test -c user.email=test@example.test commit --allow-empty -qm initial
  git worktree add -qb other "$BATS_TEST_TMPDIR/worktree"
  "$claims" hold shared.txt
  cd "$BATS_TEST_TMPDIR/worktree" || return
  AGTERM_PANE_ID=pane-b "$claims" hold shared.txt
  "$claims" ls --json | jq -e 'length == 2 and ([.[].checkout] | unique | length == 2)'
}

@test "a blocked owner escalates but an ordinary handoff stays in the denial" {
  "$claims" hold shared.txt
  AGTERM_PANE_ID=pane-b run codex_event preToolUse shared.txt turn-1 other
  jq -e '.hookSpecificOutput.permissionDecision == "deny"' <<<"$output"
  run ! grep -F 'session status blocked' "$AGTERM_CALLS"
  jq '.result.tree.workspaces[0].sessions[0] += {status:"blocked",statusPane:"left"}' \
    "$AGTERM_TREE/w1.json" >"$AGTERM_TREE/blocked.json"
  mv "$AGTERM_TREE/blocked.json" "$AGTERM_TREE/w1.json"
  AGTERM_PANE_ID=pane-b run codex_event preToolUse shared.txt turn-1 other
  jq -e '.hookSpecificOutput.permissionDecision == "deny"' <<<"$output"
  grep -F 'session status blocked --pane-id pane-b --target session-1' "$AGTERM_CALLS"
  grep -F -- '--title Edit claim needs input' "$AGTERM_CALLS"
}

@test "the agents view joins live pane context with held paths" {
  "$claims" hold shared.txt
  "$claims" ls --agents --json |
    jq -e '.[] | select(.pane == "pane-a") | .context == "working" and .claims[0].kind == "hold"'
}

@test "a second thread in a registered pane still checks other panes' claims" {
  "$claims" hold shared.txt
  export AGTERM_PANE_ID=pane-b
  agent_start parent >/dev/null
  run codex_event preToolUse shared.txt child-turn child
  jq -e '.hookSpecificOutput.permissionDecision == "deny"' <<<"$output"
}

@test "a later root Stop retires abandoned implicit claims" {
  codex_event preToolUse shared.txt interrupted
  codex_event preToolUse next.txt next
  codex_event stop next.txt next
  "$claims" ls --json | jq -e 'length == 0'
}

@test "a CRLF patch keeps the Git path claim even when another path is outside Git" {
  "$claims" hold shared.txt
  export AGTERM_PANE_ID=pane-b
  jq -n --arg outside "$BATS_TEST_TMPDIR/outside.txt" '
    {tool_name:"apply_patch",session_id:"other",turn_id:"new",tool_input:{command:
       ("*** Begin Patch\r\n*** Update File: shared.txt\r\n*** Add File: "+$outside+"\r\n*** End Patch\r\n")}}' |
    "$hook" preToolUse | jq -e '.hookSpecificOutput.permissionDecision == "deny"'
}

@test "case aliases share one key in a case-insensitive Git checkout" {
  git config core.ignorecase true
  "$claims" hold shared.txt
  AGTERM_PANE_ID=pane-b run "$claims" hold SHARED.txt
  [ "$status" -eq 1 ]
  [[ $output == *pane-a* ]]
  "$claims" ls --json | jq -e 'length == 1 and (.[0].path|endswith("/shared.txt"))'
}

@test "bare release is a usage error and preserves an explicit hold" {
  "$claims" hold shared.txt
  run "$claims" release
  [ "$status" -eq 2 ]
  "$claims" ls --json | jq -e 'length == 1'
}

@test "Claude NotebookEdit claims notebook_path" {
  "$claims" hold book.ipynb
  export AGENT_HOOK_AGENT=claude AGTERM_PANE_ID=pane-b
  "$hook" preToolUse <<<'{"session_id":"notebook","tool_name":"NotebookEdit",
                         "tool_input":{"notebook_path":"book.ipynb"}}' |
    jq -e '.hookSpecificOutput.permissionDecision == "deny"'
}

@test "a registered read-only turn clears an interrupted turn on its Stop in Codex and Cursor" {
  for harness in codex cursor; do
    export AGENT_HOOK_AGENT="$harness"
    export AGENT_CLAIMS_DIR="$BATS_TEST_TMPDIR/store-$harness"
    agent_start thread-a >/dev/null
    codex_event preToolUse shared.txt interrupted
    if [[ $harness == codex ]]; then
      prompt='{"session_id":"thread-a","turn_id":"read-only"}'
    else
      prompt='{"conversation_id":"thread-a","generation_id":"read-only","cursor_version":"1"}'
    fi
    run "$hook" beforeSubmitPrompt <<<"$prompt"
    [ "$status" -eq 0 ]
    [ -z "$output" ]
    "$hook" stop <<<"$prompt"
    "$claims" ls --json | jq -e 'length == 0'
  done
}

@test "a delayed Stop from a registered read-only turn preserves a later edit" {
  "$hook" beforeSubmitPrompt <<<'{"session_id":"thread-a","turn_id":"no-edit"}'
  codex_event preToolUse shared.txt next
  codex_event stop ignored.txt no-edit
  "$claims" ls --json | jq -e 'length == 1'
  codex_event stop shared.txt next
  "$claims" ls --json | jq -e 'length == 0'
}

@test "a Stop from a different thread releases only its borrowed claims in the pane" {
  agent_start root >/dev/null
  codex_event preToolUse root.txt same-turn root
  codex_event preToolUse child.txt same-turn child
  codex_event stop child.txt same-turn child
  "$claims" ls --json | jq -e 'length == 1 and (.[0].path | endswith("/root.txt"))'
  codex_event stop root.txt same-turn root
  "$claims" ls --json | jq -e 'length == 0'
}

@test "a missed SessionStart can rebind after the recorded root process has exited" {
  python3 - "$claims" <<'PY'
import os
import runpy
import sys

claims = runpy.run_path(sys.argv[1])
owner = claims["address"]()
transactions = claims["transaction"]
with transactions() as db:
    old_generation = claims["root_for"](db, owner, thread="old", process="9:100", window="w1")

claims["departed_root"].__globals__["process_state"] = lambda process: (
    claims["ProcessState"].DEPARTED if process == "9:100" else claims["ProcessState"].UNKNOWN
)
panes = claims["snapshot"](owner.socket, "w1")
result = claims["claim_edit"]({"cwd": os.getcwd()}, "codex", owner, panes, "w1",
                              "9:200", ["shared.txt"], "new", "next")
assert result is None, result
with transactions(write=False) as db:
    root = claims["root_row"](db, owner)
    record = db.execute("SELECT * FROM claims").fetchone()
    assert root["process"] == "9:200"
    assert root["thread"] == "new"
    assert root["generation"] != old_generation
    assert record["generation"] == root["generation"]
PY
}

@test "a Git timeout allows the edit and logs only diagnostic metadata" {
  cat >"$BATS_TEST_TMPDIR/bin/git" <<'STUB'
#!/usr/bin/env bash
sleep 2
STUB
  chmod +x "$BATS_TEST_TMPDIR/bin/git"
  PATH="$BATS_TEST_TMPDIR/bin:$PATH" run codex_event preToolUse private-filename.txt first
  [ "$status" -eq 0 ]
  [[ $output != *'"deny"'* ]]
  grep -F 'preToolUse git TimeoutExpired' "$AGENT_CLAIMS_DIR/errors.log"
  run ! grep -F private-filename "$AGENT_CLAIMS_DIR/errors.log"
}

@test "the card uses the live peer harness over a stale pair record" {
  printf '%s\n' '{"left":{"paneId":"pane-a","harness":"claude","armedAt":1}}' >"$AGTERM_LANES_STATE/pairs/session-1.json"
  AGTERM_PANE_ID=pane-b run agent_start second
  [ "$status" -eq 0 ]
  [[ $output == *'session-1:pane-a (codex)'* ]]
}

@test "who tolerates an absent store and never migrates a legacy store" {
  run "$claims" who shared.txt
  [ "$status" -eq 0 ]
  [[ $output == *unknown* ]]
  [ ! -e "$AGENT_CLAIMS_DIR/claims.sqlite3" ]
  mkdir -p dir
  "$claims" hold shared.txt dir
  db="$AGENT_CLAIMS_DIR/claims.sqlite3"
  python3 - "$db" <<'PY'
import sqlite3, sys
with sqlite3.connect(sys.argv[1]) as db:
    db.execute("DROP TABLE IF EXISTS purposes")
    db.execute("UPDATE roots SET process=''")
PY
  cp "$db" "$BATS_TEST_TMPDIR/before"
  run "$claims" who shared.txt dir/child.txt other.txt
  [ "$status" -eq 0 ]
  [[ ${lines[0]} == *exact* && ${lines[0]} == *pane-a* && ${lines[0]} == *uncommitted* ]]
  [[ ${lines[1]} == *hint* && ${lines[1]} == *pane-a* ]]
  [[ ${lines[2]} == *unknown* && ${lines[2]} != *pane-a* ]]
  cmp "$db" "$BATS_TEST_TMPDIR/before"
}

@test "the second Claude root prompt reminds once without registering turns" {
  export AGENT_HOOK_AGENT=claude
  agent_start main >/dev/null
  prompt='{"session_id":"main","hook_event_name":"UserPromptSubmit"}'
  run "$hook" beforeSubmitPrompt <<<"$prompt"
  [ -z "$output" ]
  run "$hook" beforeSubmitPrompt <<<'{"session_id":"main","agent_id":"child"}'
  [ -z "$output" ]
  run "$hook" beforeSubmitPrompt <<<"$prompt"
  jq -e '.hookSpecificOutput | .hookEventName == "UserPromptSubmit" and (.additionalContext | contains("purpose"))' <<<"$output"
  run "$hook" beforeSubmitPrompt <<<"$prompt"
  [ -z "$output" ]
}

@test "a split preserves both purposes and all JSON fields through a task change" {
  agent_start first >/dev/null
  "$claims" purpose "First task"
  AGTERM_PANE_ID=pane-b "$claims" purpose "Second task"
  "$claims" purpose "Updated"
  "$claims" ls --agents --json | jq -e '
    all(.[]; has("session") and has("pane") and has("agent") and has("status")
      and has("context") and has("claims") and has("name") and has("role")
      and has("purpose") and has("purposeUpdated"))
    and any(.[]; .pane == "pane-a" and .purpose == "Updated" and (.purposeUpdated | type) == "number")
    and any(.[]; .pane == "pane-b" and .purpose == "Second task")'
  agent_start replacement >/dev/null
  "$claims" ls --agents --json | jq -e '
    any(.[]; .pane == "pane-a" and .purpose == null)
    and any(.[]; .pane == "pane-b" and .purpose == "Second task")'
}

@test "purpose rejects controls and long lines, suppresses reminders and clears explicitly" {
  agent_start main >/dev/null
  printf -v long '%0121d' 0
  for invalid in "$long" $'one\ntwo' $'one\ttwo'; do
    run "$claims" purpose "$invalid"
    [ "$status" -eq 2 ]
  done
  "$claims" purpose "Investigate"
  for turn in first second third; do
    run "$hook" beforeSubmitPrompt <<<"{\"session_id\":\"main\",\"turn_id\":\"$turn\"}"
    [ -z "$output" ]
  done
  "$claims" purpose --clear
  "$claims" ls --agents --json | jq -e 'any(.[]; .pane == "pane-a" and .purpose == null and .purposeUpdated == null)'
}

@test "who distinguishes a confirmed departure from an unreadable owner" {
  "$claims" hold shared.txt
  python3 - "$claims" <<'PY'
import contextlib, io, runpy, sys
from unittest.mock import patch

script = sys.argv[1]
module = runpy.run_path(script)
for state in ("UNKNOWN", "DEPARTED"):
    def invoke(*args):
        output = io.StringIO()
        with patch.object(sys, "argv", [script, *args]), contextlib.redirect_stdout(output):
            assert module["main"]() == 0
        return output.getvalue()
    with patch.dict(module["main"].__globals__, process_state=lambda _: module["ProcessState"][state]):
        assert ("shared.txt" in invoke("ls")) == (state == "UNKNOWN")
        assert "shared.txt" in invoke("ls", "--all")
        result = invoke("who", "shared.txt")
        assert ("owner unknown" if state == "UNKNOWN" else "owner gone") in result, result
PY
}

@test "who isolates paths in sibling worktrees" {
  git -c user.name=Test -c user.email=test@example.test commit --allow-empty -qm initial
  git worktree add -qb other "$BATS_TEST_TMPDIR/worktree"
  "$claims" hold shared.txt
  run "$claims" who "$BATS_TEST_TMPDIR/worktree/shared.txt"
  [ "$status" -eq 0 ]
  [[ $output == *unknown* && $output != *pane-a* ]]
}

@test "both active panes are listed without replacing a custom context" {
  jq '.result.tree.workspaces[0].sessions[0] += {
    name:"Fixture", status:"active",statusPane:"left",activePanes:["left","right"]
  }' "$AGTERM_TREE/w1.json" >"$AGTERM_TREE/active.json"
  mv "$AGTERM_TREE/active.json" "$AGTERM_TREE/w1.json"
  agent_start first >/dev/null
  run ! grep -F "session context" "$AGTERM_CALLS"
  "$claims" ls --agents --json | jq -e '
    [.[] | select(.name == "Fixture" and .status == "active") | .role] | unique == ["left","right"]'
}

@test "a failed claim check bounds the log and a retry acquires the claim" {
  mkdir -p "$AGENT_CLAIMS_DIR"
  printf '%065536d' 0 >"$AGENT_CLAIMS_DIR/errors.log"
  AGTERMCTL=missing-test-command run codex_event preToolUse shared.txt first
  [ "$status" -eq 0 ]
  [[ $output == *"claim check failed"* ]]
  [ "$(wc -c <"$AGENT_CLAIMS_DIR/errors.log")" -le 65536 ]
  grep -F FileNotFoundError "$AGENT_CLAIMS_DIR/errors.log"
  [ ! -e "$AGENT_CLAIMS_DIR/claims.sqlite3" ]
  codex_event preToolUse shared.txt first
  "$claims" ls --json | jq -e 'length == 1 and .[0].kind == "turn"'
}

@test "an unusable store names the command and database path" {
  mkdir -p "$AGENT_CLAIMS_DIR/claims.sqlite3"
  run "$claims" purpose "Task"
  [ "$status" -eq 1 ]
  [[ $output == *purpose* && $output == *"$AGENT_CLAIMS_DIR/claims.sqlite3"* ]]
}

@test "who reports a stored claim and clean path while agterm is down" {
  git add shared.txt
  git -c user.name=Test -c user.email=test@example.test commit -qm initial
  "$claims" hold shared.txt
  touch "$AGTERM_TREE/failure"
  run "$claims" who shared.txt
  [ "$status" -eq 0 ]
  [[ $output == *exact* && $output == *"reachability unknown"* && $output == *clean* ]]
}

@test "a purpose alone makes a scratch pane visible in the table" {
  jq '.result.tree.workspaces[0].sessions[0].surfaces[2].kind="scratch"' "$AGTERM_TREE/w1.json" >"$AGTERM_TREE/scratch.json"
  mv "$AGTERM_TREE/scratch.json" "$AGTERM_TREE/w1.json"
  AGTERM_PANE_ID=pane-c "$claims" purpose "Scratch review"
  run "$claims" ls --agents
  [ "$status" -eq 0 ]
  [[ $output == *"Scratch review"* && $output == *"session-1:pane-c"* ]]
}

@test "idle is distinct from a status owned by the other pane" {
  "$claims" ls --agents --json | jq -e 'all(.[]; .status == "idle")'
  jq '.result.tree.workspaces[0].sessions[0] += {status:"blocked",statusPane:"left"}' \
    "$AGTERM_TREE/w1.json" >"$AGTERM_TREE/blocked.json"
  mv "$AGTERM_TREE/blocked.json" "$AGTERM_TREE/w1.json"
  "$claims" ls --agents --json | jq -e '
    any(.[]; .role == "left" and .status == "blocked")
    and any(.[]; .role == "right" and .status == "unknown")'
}

@test "startup refreshes a repo context from another checkout" {
  jq '.result.tree.workspaces[0].sessions[0].context="otherrepo@feature/x"' \
    "$AGTERM_TREE/w1.json" >"$AGTERM_TREE/old.json"
  mv "$AGTERM_TREE/old.json" "$AGTERM_TREE/w1.json"
  agent_start first >/dev/null
  grep -F 'session context repo@claim-test' "$AGTERM_CALLS"
}

@test "Git discovery refuses implicit bare repositories and permits nested checkouts" {
  git init -q --bare embedded.git
  git init -qb nested nested
  printf 'nested\n' >nested/shared.txt
  run "$claims" who embedded.git/HEAD nested/shared.txt
  [ "$status" -eq 0 ]
  [[ ${lines[0]} == *"git status unavailable"* ]]
  [[ ${lines[1]} == *uncommitted* ]]
}

@test "every Git query disables implicit bare discovery and filesystem monitors" {
  export REAL_GIT
  REAL_GIT=$(command -v git)
  cat >"$BATS_TEST_TMPDIR/bin/git" <<'STUB'
#!/usr/bin/env bash
if [[ $1 != -c || $2 != safe.bareRepository=explicit || $3 != -c || $4 != core.fsmonitor=false ]]; then
  touch "$BATS_TEST_TMPDIR/unguarded"
  exit 1
fi
exec "$REAL_GIT" "$@"
STUB
  chmod +x "$BATS_TEST_TMPDIR/bin/git"
  export PATH="$BATS_TEST_TMPDIR/bin:$PATH"
  agent_start main >/dev/null
  "$claims" hold shared.txt
  run "$claims" who shared.txt
  [ "$status" -eq 0 ]
  [[ $output == *exact* && $output == *uncommitted* ]]
  [ ! -e "$BATS_TEST_TMPDIR/unguarded" ]
}
