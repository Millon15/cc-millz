#!/usr/bin/env bats

setup() {
    source "$BATS_TEST_DIRNAME/helpers/common.bash"
    setup_tmp
    SCRIPT="$BATS_TEST_DIRNAME/../plugins/statusline/scripts/statusline.sh"
    unset CLAUDE_CONFIG_DIR
    export HOME="$TMP/home" TMPDIR="$TMP" USER=statusline-test CLAUDE_USAGE_TTL=300
    WORK="$HOME/.claude"
    SIDE="$HOME/.claude-side"
    mkdir -p "$WORK" "$SIDE" "$HOME/.clausona"
    stub_keychain
    stub_usage
}

teardown() { teardown_tmp; }

service() {
    printf 'Claude Code-credentials-'
    printf '%s' "$1" | shasum -a 256 | cut -c1-8
}

stub_keychain() {
    EXPLICIT=$(service "$WORK")
    SECOND=$(service "$SIDE")
    SLASH=$(service "$SIDE/")
    export EXPLICIT SECOND SLASH
    stub security '
        echo "$3" >>"$TMP/services"
        if [[ $# != 6 || $1 != find-generic-password || $2 != -s || $4 != -a || $5 != "$USER" || $6 != -w ]]; then
            touch "$TMP/unexpected"
            exit 1
        fi
        case "$3" in
            "Claude Code-credentials") name=${TEST_LOGIN:-work} ;;
            "$EXPLICIT") name=explicit ;;
            "$SECOND") name=side ;;
            "$SLASH") name=slash ;;
            *) exit 1 ;;
        esac
        printf "{\"claudeAiOauth\":{\"accessToken\":\"%s\"}}" "$name"'
}

stub_usage() {
    stub curl '
        echo request >>"$TMP/requests"
        [ ! -f "$TMP/refuse" ] || exit 22
        while (( $# )); do
            case "$1" in
                "Authorization: Bearer "*) name=${1##* } ;;
                -o) shift; dest=$1 ;;
            esac
            shift
        done
        case "$name" in
            work)     windows="{\"five_hour\":{\"utilization\":6},\"seven_day\":{\"utilization\":29}}" ;;
            side)     windows="{\"five_hour\":null,\"seven_day\":{\"utilization\":94}}" ;;
            explicit) windows="{\"five_hour\":{\"utilization\":0},\"seven_day\":null}" ;;
            slash)    windows="{\"seven_day\":{\"utilization\":73}}" ;;
            *) exit 1 ;;
        esac
        echo "$windows" >"$dest"'
}

register_profiles() {
    jq -n --arg work "$WORK" --arg side "$SIDE" '{
        version: 2, activeProfiles: {claude:"claude:work"}, profiles: {
            "claude:work": {tool:"claude",configDir:$work,email:"dev@example.com",orgName:"Example"},
            "claude:side": {tool:"claude",configDir:$side,email:"dev@example.com",orgName:"Side Org"},
            "codex:other": {tool:"codex",configDir:$work,email:"dev@example.com",orgName:"Personal"}
        }
    }' >"$HOME/.clausona/profiles.json"
}

account() {
    jq -n --arg email "$1" --arg org "$2" \
        '{oauthAccount:{emailAddress:$email,organizationName:$org}}' >"${CLAUDE_CONFIG_DIR:-$HOME}/.claude.json"
}

run_script() {
    run bash "$SCRIPT" <<< "{\"session_id\":\"shared\",\"cwd\":\"$HOME\",\"transcript_path\":\"${TRANSCRIPT:-}\",\"model\":{\"display_name\":\"Opus\"}}"
}

await_refreshes() {
    local tries=200
    while compgen -G "$TMP/*.lock" >/dev/null; do
        tries=$((tries - 1))
        [ "$tries" -gt 0 ]
        sleep 0.05
    done
}

# Quota refreshes run in the background: the second run shows their result
render() {
    run_script
    await_refreshes
    run_script
    [ "$status" -eq 0 ]
    [ ! -e "$TMP/unexpected" ]
    raw="${lines[1]}"
    line=$(printf '%s\n' "$raw" | sed $'s/\e\\[[0-9;]*m//g')
    printf '%s\n' "$line"
}

# bash 3.2 skips errexit for [[ ]], hence the explicit returns
@test "alternating profiles keep their quotas with a shared session id and cache directory" {
    git init -q "$HOME"
    register_profiles
    render
    [[ $line == *"@work ❯ 5h:6%"*"wk:29%"* ]] || return 1
    export CLAUDE_CONFIG_DIR="$SIDE"
    render
    [[ $line == *"@side ❯ wk:94%"* && $line != *5h:* ]] || return 1
    touch -r "$TMP/claude-usage-$USER.json" "$TMP"/claude-usage-"$USER"-*.json
    render
    [[ $line == *"@side ❯ wk:94%"* ]] || return 1
    unset CLAUDE_CONFIG_DIR
    render
    [[ $line == *"@work ❯ 5h:6%"*"wk:29%"* ]] || return 1
}

@test "switching organizations in the same session replaces live quota immediately" {
    git init -q "$HOME"
    register_profiles
    account dev@example.com Example
    render
    [[ $line == *"wk:29%"* ]] || return 1
    render
    [ "$(wc -l <"$TMP/requests")" -eq 1 ]
    export TEST_LOGIN=side
    account dev@example.com "Side Org"
    render
    [[ $line == *"@work≠side ❯ wk:94%"* && $line != *5h:* ]] || return 1
}

@test "a refused refresh keeps this login's quota and retries once per pause" {
    account dev@example.com Example
    render
    [[ $line == *"wk:29%"* ]] || return 1
    touch -t 202001010000 "$TMP"/claude-usage-*.json
    touch "$TMP/refuse"
    render
    render
    [[ $line == *"wk:29%"* ]] || return 1
    [ "$(wc -l <"$TMP/requests")" -eq 2 ]
    touch -t 202001010000 "$TMP"/claude-usage-*.failed
    render
    [[ $line == *"wk:29%"* ]] || return 1
    [ "$(wc -l <"$TMP/requests")" -eq 3 ]
    account dev@example.com "Side Org"
    render
    [[ $line != *wk:* && $line != *5h:* ]] || return 1
    [ "$(wc -l <"$TMP/requests")" -eq 4 ]
}

@test "a torn login keeps the last quota and never refreshes it with another token" {
    account dev@example.com Example
    render
    [[ $line == *"wk:29%"* ]] || return 1
    touch -t 202001010000 "$TMP"/claude-usage-*.json
    export TEST_LOGIN=side
    printf '{' >"$HOME/.claude.json"
    render
    [[ $line == *"wk:29%"* ]] || return 1
    [ "$(wc -l <"$TMP/requests")" -eq 1 ]
}

@test "explicit default has separate credentials and state, and zero utilization is visible" {
    register_profiles
    account dev@example.com Example
    render
    [[ $line == *"wk:29%"* ]] || return 1
    export CLAUDE_CONFIG_DIR="$WORK"
    account dev@example.com "Side Org"
    render
    [[ $line == *"@work≠side ❯ 5h:0%"* && $line != *wk:* ]] || return 1
}

@test "a trailing slash changes the service but keeps the registered profile" {
    SIDE="$HOME/.claude-alt"
    mkdir -p "$SIDE"
    stub_keychain
    register_profiles
    export CLAUDE_CONFIG_DIR="$SIDE"
    render
    [[ $line == *"@side ❯ wk:94%"* ]] || return 1
    export CLAUDE_CONFIG_DIR="$SIDE/"
    render
    [[ $line == *"@side ❯ wk:73%"* ]] || return 1
}

@test "a missing custom login never borrows the default Keychain or credentials file" {
    export CLAUDE_CONFIG_DIR="$HOME/.claude-empty"
    echo '{"claudeAiOauth":{"accessToken":"work"}}' >"$WORK/.credentials.json"
    render
    [ "$(cat "$TMP/services")" = "$(service "$CLAUDE_CONFIG_DIR")" ]
    [[ $line == *"@empty"* && $line != *5h:* && $line != *wk:* ]] || return 1
}

@test "a custom credentials file supplies usage only while signed in" {
    export CLAUDE_CONFIG_DIR="$HOME/.claude-local"
    mkdir -p "$CLAUDE_CONFIG_DIR"
    echo '{"claudeAiOauth":{"accessToken":"side"}}' >"$CLAUDE_CONFIG_DIR/.credentials.json"
    render
    [[ $line == *"@local ❯ wk:94%"* ]] || return 1
    echo '{}' >"$CLAUDE_CONFIG_DIR/.credentials.json"
    export CLAUDE_USAGE_TTL=0
    render
    [[ $line != *wk:* ]] || return 1
}

@test "the account label opens line two in bright white, before and after a skill loads" {
    register_profiles
    render
    [[ $raw == $'\e[0;97m@work\e[0m'* && $line == "@work ❯ 5h:6%"* ]] || return 1
    TRANSCRIPT="$TMP/session.jsonl"
    jq -nc '{type:"assistant",message:{content:[{type:"tool_use",name:"Skill",input:{skill:"demo"}}]}}' >"$TRANSCRIPT"
    render
    [[ $raw == $'\e[0;97m@work\e[0m'* && $line == "@work ❯ sk:1 ❯ 5h:6%"* ]] || return 1
}

@test "the default login without clausona has no slug" {
    render
    [[ $line == *"5h:6%"* && $line != *@* ]] || return 1
}

@test "the same email in another organization names the matching Claude profile in red" {
    register_profiles
    account dev@example.com "Side Org"
    render
    [[ $raw == *$'\e[0;31m@work≠side'* ]] || return 1
}

@test "another email without a matching profile shows only the local part in red" {
    register_profiles
    account guest@example.com Example
    render
    [[ $raw == *$'\e[0;31m@work≠guest'* && $line != *example.com* ]] || return 1
}

@test "a non-Claude profile cannot supply a mismatch label" {
    register_profiles
    account dev@example.com Personal
    render
    [[ $line == *"@work≠dev ❯"* ]] || return 1
}

@test "duplicate profile matches fall back to the email local part" {
    register_profiles
    registry="$HOME/.clausona/profiles.json"
    jq '.profiles["claude:copy"] = (.profiles["claude:side"] | .configDir += "-copy")' "$registry" >"$TMP/copy"
    mv "$TMP/copy" "$registry"
    account dev@example.com "Side Org"
    render
    [[ $line == *"@work≠dev ❯"* ]] || return 1
}

@test "missing state, missing organization and spelling differences cause no warning" {
    register_profiles
    render
    [[ $line == *"@work ❯"* ]] || return 1
    for org in "" " example "; do
        account " DEV@example.com " "$org"
        render
        [[ $line == *"@work ❯"* ]]
    done
}
