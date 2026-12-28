#!/usr/bin/env bats
# The context segment: tokens come from the measured usage on stdin, because
# used_percentage is a share of the auto-compact window, not of context_window_size.

setup() {
    unset CLAUDE_CONFIG_DIR
    REPO_ROOT="$(cd "${BATS_TEST_DIRNAME}/.." && pwd)"
    source "${REPO_ROOT}/tests/helpers/common.bash"
    setup_tmp
    SCRIPT="${REPO_ROOT}/plugins/statusline/scripts/statusline.sh"
    export HOME="${TMP}/home" TMPDIR="${TMP}" USER="statusline-test"
    mkdir -p "${HOME}/.claude"
    printf '#!/usr/bin/env bash\nexit 1\n' >"${STUB_BIN}/security"
    printf '#!/usr/bin/env bash\nexit 1\n' >"${STUB_BIN}/curl"
    chmod +x "${STUB_BIN}/security" "${STUB_BIN}/curl"
}

teardown() { teardown_tmp; }

render_line1() {
    jq -n --arg cwd "${TMP}" --argjson window "$1" --arg session "${2:-context-test}" \
        '{cwd: $cwd, session_id: $session, model: {display_name: "Opus 5.6"}, context_window: $window}' |
        bash "${SCRIPT}" | head -1 | sed $'s/\e\\[[0-9;]*m//g'
}

@test "auto-compact window below the model window: measured tokens, percentage as sent" {
    run render_line1 '{"context_window_size": 1000000, "used_percentage": 72, "current_usage":
        {"input_tokens": 2, "output_tokens": 1090, "cache_creation_input_tokens": 476, "cache_read_input_tokens": 289266}}'
    [ "$status" -eq 0 ]
    [[ "$output" == *"[Opus 5.6 1M]"*"290k·72%" ]]
}

@test "usage without a percentage: share derived from the model window" {
    run render_line1 '{"context_window_size": 1000000, "current_usage": {"input_tokens": 250000}}'
    [ "$status" -eq 0 ]
    [[ "$output" == *"250k·25%" ]]
}

@test "percentage without usage: tokens estimated from the model window" {
    run render_line1 '{"context_window_size": 200000, "used_percentage": 50}'
    [ "$status" -eq 0 ]
    [[ "$output" == *"100k·50%" ]]
}

@test "no usage before the first turn: no context segment" {
    run render_line1 '{"context_window_size": 1000000, "total_input_tokens": 0, "current_usage": null, "used_percentage": null}'
    [ "$status" -eq 0 ]
    [[ "$output" == *"[Opus 5.6 1M]" ]]
}

usage() {
    jq -nc --argjson tokens "$1" --argjson pct "$2" \
        '{context_window_size: 1000000, used_percentage: $pct, current_usage: {input_tokens: $tokens}}'
}

readonly NO_USAGE='{"context_window_size": 1000000, "current_usage": null, "used_percentage": null}'

@test "resumed session: model-window share is replaced by the session's last share" {
    render_line1 "$(usage 370446 88)"
    run render_line1 "$(usage 370446 37)"
    [[ "$output" == *"370k·88%" ]]
}

@test "forked session: share is derived from the window last seen for the model" {
    render_line1 "$(usage 122101 31)" parent
    run render_line1 "$(usage 289744 29)" fork
    [[ "$output" == *"290k·72%" ]]
    run render_line1 "$(usage 289744 29)" fork
    [[ "$output" == *"290k·72%" ]]
}

@test "forked session: the share sent after its first reply is used as is" {
    render_line1 "$(usage 122101 31)" parent
    render_line1 "$(usage 289744 29)" fork
    run render_line1 "$(usage 300000 71)" fork
    [[ "$output" == *"300k·71%" ]]
}

@test "window raised to the model window: a reply on that scale is trusted and remembered" {
    render_line1 "$(usage 122101 31)" parent
    render_line1 "$NO_USAGE" fresh
    run render_line1 "$(usage 200000 20)" fresh
    [[ "$output" == *"200k·20%" ]]
    run render_line1 "$(usage 200000 20)" fork
    [[ "$output" == *"200k·20%" ]]
}

@test "resumed session with nothing remembered: share as sent" {
    run render_line1 "$(usage 289744 29)"
    [[ "$output" == *"290k·29%" ]]
}

@test "resumed past the remembered window: share as sent, never above 100%" {
    render_line1 "$(usage 122101 31)" parent
    run render_line1 "$(usage 450000 45)" fork
    [[ "$output" == *"450k·45%" ]]
}

await_refreshes() {
    local tries=200
    while compgen -G "${TMP}/*.lock" >/dev/null; do
        tries=$((tries - 1))
        [ "${tries}" -gt 0 ]
        sleep 0.05
    done
}

@test "large transcript: its background scan replaces the line cached without skills" {
    export CLAUDE_USAGE_TTL=300
    mkdir -p "${HOME}/.git"
    echo 'ref: refs/heads/main' >"${HOME}/.git/HEAD"
    echo '{}' >"${TMP}/claude-usage-${USER}.json"
    stub git 'exit 1'
    transcript="${TMP}/big.jsonl"
    payload=$(jq -nc --arg cwd "${HOME}" --arg file "${transcript}" \
        '{cwd: $cwd, session_id: "big", transcript_path: $file, model: {display_name: "Opus"}}')
    bash "${SCRIPT}" <<<"${payload}" >/dev/null
    await_refreshes

    jq -nc 'range(9000) | {type: "assistant", message: {content: [{type: "text", text: ("x" * 300)}]}}' >"${transcript}"
    jq -nc '{type: "assistant", message: {content: [{type: "tool_use", name: "Skill", input: {skill: "demo"}}]}}' >>"${transcript}"
    bash "${SCRIPT}" <<<"${payload}" >"${TMP}/first"
    run grep -q 'sk:1' "${TMP}/first"
    [ "${status}" -eq 1 ]
    await_refreshes
    bash "${SCRIPT}" <<<"${payload}" >"${TMP}/second"
    grep -q 'sk:1' "${TMP}/second"
}

@test "a damaged transcript offset is rescanned from the start" {
    transcript="${TMP}/log.jsonl"
    jq -nc '{type: "assistant", message: {content: [{type: "tool_use", name: "Skill", input: {skill: "demo"}}]}}' >"${transcript}"
    payload=$(jq -nc --arg cwd "${TMP}" --arg file "${transcript}" \
        '{cwd: $cwd, session_id: "log", transcript_path: $file, model: {display_name: "Opus"}}')
    for offset in '1+' 08 99999999999999999999 999999; do
        printf '%s\n' "${offset}" >"${TMP}/claude-ctxload-v3-${USER}-log.jsonl.txt"
        run bash "${SCRIPT}" <<<"${payload}"
        [ "${status}" -eq 0 ]
        grep -q 'sk:1' <<<"${output}"
        run grep -q 'error' <<<"${output}"
        [ "${status}" -eq 1 ]
    done
}
