#!/usr/bin/env bats

setup() {
    REPO_ROOT="${BATS_TEST_DIRNAME}/.."
    source "$REPO_ROOT/tests/helpers/common.bash"
    runner="$REPO_ROOT/plugins/essentials/scripts/expert-ask.py"
    local python_bin
    python_bin="$(python3 -c 'import os,sys; print(os.path.dirname(sys.executable))')"
    export HOME="$BATS_TEST_TMPDIR" XDG_STATE_HOME="$BATS_TEST_TMPDIR/state"
    export PATH="$HOME/bin:$python_bin:$PATH" CODEX_THREAD_ID=test
    unset CLAUDE_CODE_SESSION_ID CLAUDE_SESSION_ID CLAUDE_CONFIG_DIR CLAUDECODE EXPERT_ASK_ACTIVE SCENARIO
    mkdir -p "$HOME/bin" "$HOME/.claude"
    for cmd in claude codex; do
        cp "$BATS_TEST_DIRNAME/fixtures/essentials/expert/fake.py" "$HOME/bin/$cmd"
        chmod +x "$HOME/bin/$cmd"
    done
    printf '1\n' > "$HOME/.claude/expert.mode"
    printf 'brief input\n' > "$HOME/brief"
    options=(--effort high --brief "$HOME/brief")
}

teardown() {
    touch "$HOME/release"
}

ask() {
    run "$runner" --model "$1" "${options[@]}"
}

expect() {
    assert_status "$1"
    jq -e --arg state "$2" '.status == $state and has("model") and has("requested_model") and
        has("effort") and has("served") and has("reason")' <<<"${lines[0]}" >/dev/null
    [[ "$output" != *"hidden advice"* ]]
    if [ "$1" != 0 ]; then
        [ "${#lines[@]}" = 1 ]
        [[ "$output" != *"answer containing"* ]]
    fi
}

@test "project hooks stay out while ancestor denies and local asks travel" {
    mkdir -p "$HOME/project/.git" "$HOME/project/.claude" "$HOME/project/sub/.claude"
    cd "$HOME/project/sub"
    printf '%s\n' '{"hooks":{"SessionStart":[]},"permissions":{"allow":["Edit"],"deny":["Read(/private.txt)"]}}' > ../.claude/settings.json
    printf '%s\n' '{"permissions":{"ask":["Read(local.txt)","Read(!private.txt)"]}}' > .claude/settings.local.json
    ask fable
    expect 0 answered
    jq -e '(.argv | contains(["--setting-sources","user","--disallowedTools",
        "Read(/private.txt)","Read(local.txt)"])) and (.brief|contains("CLAUDE.md"))
        and (.argv | join(" ") | test("SessionStart|Edit|!private") | not)' "$HOME/calls"
    for bad in '{' '{"permissions":{"ask":42}}' '{"permissions":{"deny":["--settings"]}}'; do
        printf '%s\n' "$bad" > ../.claude/settings.json
        ask fable
        expect 4 withheld
    done
    mv ../.claude/settings.json ../.claude/old
    ln -s missing ../.claude/settings.json
    ask fable
    expect 4 withheld
    [ "$(wc -l < "$HOME/calls")" -eq 1 ]
}

@test "linked project settings preserve restrictions and broken directory links stop launch" {
    mkdir -p "$HOME/project/.git" "$HOME/shared"
    cd "$HOME/project"
    ln -s ../shared .claude
    printf '%s\n' '{"permissions":{"deny":["Read(linked.txt)"]}}' > "$HOME/rules"
    ln -s ../rules .claude/settings.json
    ask fable
    expect 0 answered
    jq -e '.argv | index("Read(linked.txt)") != null' "$HOME/calls"
    mkdir -p "$HOME/broken/.git"
    cd "$HOME/broken"
    ln -s ../missing .claude
    ask fable
    expect 4 withheld
    [ "$(wc -l < "$HOME/calls")" -eq 1 ]
}

@test "outside a repo the user configuration belongs to the CLI alone" {
    mkdir -p "$HOME/work"
    cd "$HOME/work"
    printf '%s\n' '{"permissions":{"deny":["Read(/user-only.txt)"]}}' > "$HOME/.claude/settings.json"
    ask fable
    expect 0 answered
    jq -e '.argv | index("Read(/user-only.txt)") == null' "$HOME/calls"
}

@test "system refusal events take priority over a later quota error" {
    for scenario in model_refusal_fallback model_refusal_no_fallback; do
        export SCENARIO="$scenario"
        ask fable
        expect 4 withheld
    done
}

@test "malformed model usage returns a single withheld status" {
    export SCENARIO=malformed
    ask fable
    expect 4 withheld
}

@test "UTF-8 advice follows exactly one status even with ASCII output defaults" {
    export SCENARIO=unicode PYTHONIOENCODING=ascii
    ask fable
    expect 0 answered
    [ "${#lines[@]}" = 2 ]
    [ "${lines[1]}" = "réponse" ]
}

@test "Claude accepts a single verified model and uses stdin" {
    for pair in fable:claude-fable-5-2 mythos:claude-mythos-5-2 opus:claude-opus-5-6; do
        ask "${pair%:*}"
        expect 0 answered
        jq -e --arg id "${pair#*:}" '.requested_model == $id and .served == "verified"' <<<"${lines[0]}"
        [[ "$output" == *$'\n\nanswer containing unavailable' ]]
    done
    jq -es 'length == 3 and all(.[]; (.brief | endswith("brief input\n") and contains("only public facts"))
        and .active == "1" and .helper == .argv[2] and
        (.argv | contains(["-p","high","stream-json","--verbose","--strict-mcp-config",
                           "Read,Grep,Glob,WebSearch,WebFetch"])))' "$HOME/calls"
}

@test "progress before a valid result is tolerated but never authorizes fallback" {
    export SCENARIO=progress
    ask fable
    expect 0 answered
    export SCENARIO=progress-quota
    ask fable
    expect 4 withheld
    export SCENARIO=after
    ask fable
    expect 4 withheld
}

@test "both children get agent instructions without the owning pane environment" {
    export AGTERM_SESSION_ID=test AGTERM_PANE_ID=right AGTERM_EXTRA=test
    ask fable
    expect 0 answered
    ask astra
    expect 0 answered
    jq -es 'length == 2 and all(.[]; .pane_vars == [] and
        (.brief | contains("another agent") and contains("language feedback")))' "$HOME/calls"
}

@test "wrong model, partial work, refusal and broken streams never release advice" {
    for scenario in mixed helper wrong provider zero empty error exit broken truncated blank safety refusal partial; do
        export SCENARIO="$scenario"
        ask fable
        expect 4 withheld
    done
    [ "$(wc -l < "$HOME/calls")" -eq 14 ]
}

@test "only confirmed pre-work availability errors allow fallback" {
    for scenario in absent quota login permission; do
        export SCENARIO="$scenario"
        ask mythos
        expect 3 unavailable
    done
    [ "$(wc -l < "$HOME/calls")" -eq 4 ]
}

@test "Astra labels only the final answer and starts outside the repository" {
    ask astra
    expect 0 answered
    [[ "$output" == *$'\nAstra requested, served model unverified\n\nanswer' ]]
    jq -e '.served == "unverified"' <<<"${lines[0]}"
    jq -e --arg dir "$PWD" '.cwd != $dir and (.brief | contains("Do not call any tools"))
        and (.argv | contains(["--ignore-user-config",
        "--ephemeral","--web-search","disabled","read-only","shell_tool","code_mode_host",
        "--no-subagents"]))' "$HOME/calls"
}

@test "Astra withholds a tool call, missing final, failed turn or reroute" {
    for scenario in tool no-final failed mismatch reroute exit no-warning other-warning duplicate; do
        export SCENARIO="$scenario"
        ask astra
        expect 4 withheld
    done
}

@test "missing, invalid and disabled modes prevent every launch" {
    mv "$HOME/.claude/expert.mode" "$HOME/unused"
    for model in fable mythos astra opus; do
        ask "$model"
        expect 5 off
    done
    for mode in 0 bogus; do
        echo "$mode" > "$HOME/.claude/expert.mode"
        ask fable
        expect 5 off
    done
    [ ! -f "$HOME/calls" ]
}

@test "inherited config never redirects another caller and a disabled parent vetoes" {
    export CLAUDE_CONFIG_DIR="$HOME/alternate"
    mkdir "$CLAUDE_CONFIG_DIR"
    echo 0 > "$CLAUDE_CONFIG_DIR/expert.mode"
    export CLAUDECODE=1
    ask astra
    expect 5 off
    [ ! -e "$HOME/calls" ]
    echo auto > "$CLAUDE_CONFIG_DIR/expert.mode"
    ask fable
    expect 0 answered
    jq -e '.config == null' "$HOME/calls"
    unset CODEX_THREAD_ID
    echo 0 > "$HOME/.claude/expert.mode"
    ask mythos
    expect 0 answered
    tail -1 "$HOME/calls" | jq -e --arg dir "$CLAUDE_CONFIG_DIR" '.config == $dir'
}

@test "brief and recursion checks fail before starting a process" {
    : > "$HOME/brief"
    ask fable
    expect 2 invalid
    printf '%24577s' x > "$HOME/brief"
    ask fable
    expect 2 invalid
    echo valid > "$HOME/brief"
    export EXPERT_ASK_ACTIVE=1
    ask fable
    expect 2 invalid
    [ ! -e "$HOME/calls" ]
}

@test "a missing executable is unavailable and does not launch another model" {
    local python
    python="$(python3 -c 'import sys; print(sys.executable)')"
    run env PATH="$HOME/empty" "$python" "$runner" --model fable "${options[@]}"
    expect 3 unavailable
    [ ! -e "$HOME/calls" ]
}

@test "another thread can ask while this one waits" {
    launch "$HOME/first"
    ready "$HOME/started"
    export CODEX_THREAD_ID=another
    ask opus
    expect 0 answered
    touch "$HOME/release"
    wait "$parent"
    [ "$(wc -l < "$HOME/calls")" -eq 2 ]
}

launch() {
    SCENARIO=hold "$runner" --model fable "${options[@]}" > "$1" 2>&1 &
    parent=$!
}

ready() {
    for _ in {1..200}; do
        [ -s "$1" ] && return 0
        sleep 0.03
    done
    return 1
}

@test "simultaneous starts share one lock and a private progress file" {
    launch "$HOME/a"
    first=$parent
    launch "$HOME/b"
    ready "$HOME/started"
    run "$runner" status
    expect 6 busy
    jq -e '.model == "fable" and .elapsed >= 0 and .event_age >= 0' <<<"$output"
    touch "$HOME/release"
    wait "$parent" || [ "$?" = 6 ]
    wait "$first" || [ "$?" = 6 ]
    [ "$(wc -l < "$HOME/calls")" -eq 1 ]
    grep -q '"busy"' "$HOME/a" "$HOME/b"
    run "$runner" status
    expect 0 answered
    jq -e '.tokens == 6' <<<"$output"
    run grep -E 'brief input|hidden advice|answer containing' "$XDG_STATE_HOME"/expert/*/status.json
    assert_status 1
}

@test "a silent child retains the lock after its parent dies" {
    launch "$HOME/output"
    ready "$HOME/started"
    kill -KILL "$parent"
    wait "$parent" || true
    ask astra
    expect 6 busy
    touch "$HOME/release"
    for _ in {1..80}; do
        run "$runner" status
        [ "$status" = 4 ] && break
        sleep 0.03
    done
    expect 4 withheld
    ask fable
    expect 0 answered
}

@test "cancellation and failure release the lock" {
    launch "$HOME/output"
    ready "$HOME/started"
    kill -TERM "$parent"
    wait "$parent" || [ "$?" = 130 ]
    jq -e '.status == "cancelled"' "$HOME/output"
    export SCENARIO=broken
    ask fable
    expect 4 withheld
    unset SCENARIO
    ask fable
    expect 0 answered
}
