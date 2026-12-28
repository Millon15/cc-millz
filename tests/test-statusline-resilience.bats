#!/usr/bin/env bats

setup() {
    source "$BATS_TEST_DIRNAME/helpers/common.bash"
    SCRIPT="$BATS_TEST_DIRNAME/../plugins/statusline/scripts/statusline.sh"
    unset CLAUDE_CONFIG_DIR BLOCK
    export TMP="$BATS_TEST_TMPDIR" USER=resilience CLAUDE_USAGE_TTL=300
    export HOME="$TMP/home" TMPDIR="$TMP" STUB_BIN="$TMP/bin"
    export PATH="$STUB_BIN:$PATH"
    mkdir -p "$STUB_BIN" "$HOME/.clausona" "$HOME/.claude"
    registry="$HOME/.clausona/profiles.json"
    state="$HOME/.claude.json"
    usage="$TMP/claude-usage-$USER.json"
    jq -n --arg cwd "$HOME" '{cwd:$cwd,session_id:"shared",model:{display_name:"Opus"},cost:{total_cost_usd:2}}' >"$TMP/input"
    stub git 'exit 1'
    stub_quota
    register "$HOME/.claude"
}

stub_quota() {
    local gate='
        name=${0##*/}
        echo "$$" >>"$TMP/$name.calls"
        if [[ $name == "$BLOCK" ]]; then
            until [[ -e $TMP/release ]]; do
                (( SECONDS < 5 )) || exit 1
                sleep 0.02
            done
        fi'
    stub security "$gate" '
        echo "{\"claudeAiOauth\":{\"accessToken\":\"test\"}}"'
    stub curl "$gate" '
        while [[ $# -gt 1 && $1 != -o ]]; do shift; done
        [[ $1 == -o ]] || exit 1
        echo "{\"five_hour\":{\"utilization\":42}}" >"$2"'
}

register() {
    jq -n --arg dir "$1" '{version:2,profiles:{
        "claude:work":{tool:"claude",configDir:$dir,email:"dev@example.com",orgName:"Work"},
        "claude:side":{tool:"claude",configDir:($dir+"-side"),email:"dev@example.com",orgName:"Side"}
    }}' >"$registry"
}

login() {
    echo '{"oauthAccount":{"emailAddress":"dev@example.com","organizationName":"Work"}}' >"$state"
}

render() {
    run /bin/bash "$SCRIPT" <"$TMP/input"
    assert_status 0
    assert_contains "${lines[0]}" Opus
    assert_contains "${lines[1]}" '$2.00'
}

await_file() {
    local deadline=$((SECONDS + 5))
    until [[ -s $1 ]]; do
        (( SECONDS < deadline )) || { echo "Timed out waiting for $1"; return 1; }
        sleep 0.02
    done
}

assert_fast_refresh() {
    export BLOCK="$1"
    if [[ $2 == stale ]]; then
        echo '{"five_hour":{"utilization":13}}' >"$usage"
        touch -t 202001010000 "$usage"
    fi
    for _ in 1 2 3; do
        timed_render
        if [[ $2 == stale ]]; then assert_contains "${lines[1]}" '5h:13%'; fi
        await_file "$TMP/$BLOCK.calls"
    done
    touch "$TMP/release"
    await_refresh
    [ "$(wc -l <"$TMP/security.calls")" -eq 1 ]
    [ "$(wc -l <"$TMP/curl.calls")" -eq 1 ]
    render
    assert_contains "${lines[1]}" '5h:42%'
}

timed_render() {
    run /usr/bin/python3 -c '
import subprocess, sys
result = subprocess.run(["/bin/bash", sys.argv[1]], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                        timeout=1, check=True)
sys.stdout.buffer.write(result.stdout)' "$SCRIPT" <"$TMP/input"
    assert_status 0
    assert_contains "${lines[0]}" Opus
    assert_contains "${lines[1]}" @work
}

await_refresh() {
    local deadline=$((SECONDS + 5))
    until [[ -s $usage ]] && jq -e '.five_hour.utilization == 42' "$usage" >/dev/null; do
        (( SECONDS < deadline )) || return 1
        sleep 0.02
    done
}

@test "blocked Keychain allows three subsecond renders and one refresh" {
    assert_fast_refresh security cold
}

@test "blocked curl allows three subsecond renders and one refresh" {
    assert_fast_refresh curl stale
}

assert_label() {
    render
    assert_contains "${lines[1]}" '@work'
    assert_not_contains "${lines[1]}" '≠'
}

check_bad_reads() {
    login
    assert_label
    for file in "$registry" "$state"; do
        mv "$file" "$TMP/good"
        for fragment in '{' ''; do
            printf '%s' "$fragment" >"$file"
            assert_label
        done
        mv "$TMP/good" "$file"
    done
}

@test "the default profile survives torn and empty account files" {
    check_bad_reads
}

@test "a custom profile keeps the registered name instead of the directory fallback" {
    export CLAUDE_CONFIG_DIR="$HOME/.claude-alias"
    mkdir -p "$CLAUDE_CONFIG_DIR"
    state="$CLAUDE_CONFIG_DIR/.claude.json"
    register "$CLAUDE_CONFIG_DIR"
    check_bad_reads
}

warm_caches() {
    mkdir -p "$HOME/.git"
    echo 'ref: refs/heads/main' >"$HOME/.git/HEAD"
    assert_label
    await_file "$usage"
    local slug="${HOME//\//_}"
    await_file "$TMP/claude-git-$USER-${slug// /_}.tsv"
    assert_label
}

@test "an equal-length profile rename within one second updates the cached label" {
    warm_caches
    sed 's/claude:work/claude:team/' "$registry" >"$TMP/new"
    touch -r "$registry" "$TMP/new"
    mv "$TMP/new" "$registry"
    render
    assert_contains "${lines[1]}" '@team'
}

@test "a healthy removal clears the label even for identical stdin and a warm cache" {
    warm_caches
    jq 'del(.profiles["claude:work"])' "$registry" >"$TMP/new"
    mv "$TMP/new" "$registry"
    render
    assert_not_contains "${lines[1]}" '@'
}

@test "a real organization change still shows the matching profile in red" {
    login
    assert_label
    sed 's/Work/Side/' "$state" >"$TMP/new"
    mv "$TMP/new" "$state"
    render
    assert_contains "${lines[1]}" $'\e[0;31m@work≠side'
}

toggle_files() {
    local deadline=$((SECONDS + 15))
    while [[ -d $TMP && ! -e $TMP/stop ]]; do
        (( SECONDS < deadline )) || return 1
        printf '{' >"$registry"
        : >"$state"
        sleep 0.01
        cat "$TMP/profiles" >"$registry"
        login
        sleep 0.01
    done
}

@test "20 concurrent renders keep the account while both files change" {
    login
    assert_label
    cp "$registry" "$TMP/profiles"
    toggle_files &
    writer=$!
    pids=()
    for i in {1..20}; do
        /bin/bash "$SCRIPT" <"$TMP/input" >"$TMP/render.$i" &
        pids+=("$!")
    done
    failures=0
    for pid in "${pids[@]}"; do
        wait "$pid" || failures=$((failures + 1))
    done
    touch "$TMP/stop"
    wait "$writer"
    [ "$failures" -eq 0 ]
    for i in {1..20}; do
        line=$(sed -n '2p' "$TMP/render.$i")
        assert_contains "$line" '@work'
        assert_not_contains "$line" '≠'
        assert_contains "$line" '$2.00'
    done
}

cancel_render() {
    export BLOCK=security
    /usr/bin/python3 -c '
import os, signal, subprocess, sys, time
script, mark, scope = sys.argv[1:]
with subprocess.Popen(["/bin/bash", script], start_new_session=True) as render:
    deadline = time.monotonic() + 3
    while not os.path.exists(mark):
        if render.poll() is not None or time.monotonic() >= deadline:
            raise SystemExit("No attempt mark before render exit or timeout")
        time.sleep(0.005)
    kill = os.killpg if scope == "group" else os.kill
    kill(render.pid, signal.SIGKILL)
    if render.wait() != -signal.SIGKILL:
        raise SystemExit("Render exited before cancellation")
' "$SCRIPT" "$usage.failed" "$1" <"$TMP/input" >"$TMP/output"
    touch "$TMP/release"
    await_refresh
    [ "$(wc -l <"$TMP/curl.calls")" -eq 1 ]
}

@test "cancelling a cold render after the attempt starts leaves its refresh alive" {
    cancel_render process
}

@test "cancelling a cold render's process group leaves its refresh alive" {
    cancel_render group
}

@test "a dead worker's lock expires but the attempt still throttles retries" {
    mkdir "$usage.lock"
    render
    [ ! -e "$TMP/security.calls" ]
    touch -t 202001010000 "$usage.lock"
    touch "$usage.failed"
    render
    [ ! -e "$TMP/security.calls" ]
    touch -t 202001010000 "$usage.failed"
    render
    await_refresh
    [ "$(wc -l <"$TMP/curl.calls")" -eq 1 ]
}

@test "torn settings leave the model, account and cost intact" {
    printf '{' >"$HOME/.claude/settings.json"
    assert_label
}

@test "a torn state file keeps the last quota for this login" {
    login
    assert_label
    await_file "$TMP/claude-usage-$USER+dev%40example.com+Work.json"
    echo '{"five_hour":{"utilization":99}}' >"$usage"
    printf '{' >"$state"
    assert_label
    assert_contains "${lines[1]}" '5h:42%'
}
