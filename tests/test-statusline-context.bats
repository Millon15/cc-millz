#!/usr/bin/env bats
# The context segment: tokens come from the measured usage on stdin, because
# used_percentage is a share of the auto-compact window, not of context_window_size.

setup() {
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
    jq -n --arg cwd "${TMP}" --argjson window "$1" \
        '{cwd: $cwd, session_id: "context-test", model: {display_name: "Opus 5.6"}, context_window: $window}' |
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
