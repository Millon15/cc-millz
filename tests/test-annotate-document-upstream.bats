#!/usr/bin/env bats
#
# tests/test-annotate-document-upstream.bats
#
# webrev.py, its assets and its unittest suite are vendored verbatim from umputun/agterm. Running that suite here
# proves the copy works on this Python, and the sha256 column of UPSTREAM.md proves the bytes are the ones it names.
# The suite loads scripts/webrev.py beside itself, so it runs from a temp copy of the skill.

setup() {
    REPO_ROOT="$(cd "${BATS_TEST_DIRNAME}/.." && pwd)"
    # shellcheck source=/dev/null
    source "${REPO_ROOT}/tests/helpers/common.bash"
    setup_tmp
    PLUGIN="${REPO_ROOT}/plugins/annotate-document"
    SKILL="${PLUGIN}/skills/webrev"
    FIXTURE="tests/fixtures/annotate-document/test_webrev.py"
    export PYTHONDONTWRITEBYTECODE=1
    command -v python3 >/dev/null 2>&1 || skip "python3 not installed"
}

teardown() { teardown_tmp; }

pinned_rows() { # one "<local file> <sha256>" line per verbatim file
    awk -F' \\| ' '$3 == "verbatim" {
        sub(/^\| /, "", $1); sub(/ \(repo root\)$/, "", $1); sub(/ \|$/, "", $4); print $1, $4
    }' "${PLUGIN}/UPSTREAM.md"
}

path_of() { # path_of <local file column>
    case "$1" in
        tests/*) printf '%s/%s' "${REPO_ROOT}" "$1" ;;
        *) printf '%s/%s' "${PLUGIN}" "$1" ;;
    esac
}

render_from_a_lone_copy() { # render_from_a_lone_copy <plugin> <webrev.py inside it>
    cp -R "${REPO_ROOT}/plugins/$1" "${TMP}/$1"
    printf '# Plan\n\nKeep the cache.\n' >"${TMP}/plan.md"
    "${TMP}/$1/$2" render "${TMP}/plan.md" "${TMP}/page.html"
}

@test "upstream: the vendored unittest suite passes against the vendored webrev" {
    cp -R "${SKILL}" "${TMP}/webrev"
    cp "${REPO_ROOT}/${FIXTURE}" "${TMP}/webrev/test_webrev.py"
    cd "${TMP}/webrev"
    run python3 test_webrev.py
    cd "${REPO_ROOT}"
    assert_status 0
    assert_contains "${output}" "OK"
    assert_not_contains "${output}" "FAILED"
}

@test "upstream: every verbatim file matches the sha256 UPSTREAM.md pins" {
    rows="$(pinned_rows)"
    [ "$(wc -l <<<"${rows}")" -ge 10 ]
    while read -r file sha; do
        [ "$(shasum -a 256 "$(path_of "${file}")" | cut -d' ' -f1)" = "${sha}" ] || {
            echo "sha256 mismatch: ${file}"
            return 1
        }
    done <<<"${rows}"
}

@test "upstream: every shipped skill file but SKILL.md is pinned" {
    rows="$(pinned_rows)"
    while read -r file; do
        assert_contains "${rows}" "${file} "
    done < <(cd "${PLUGIN}" && find skills -type f ! -name SKILL.md ! -path '*__pycache__*')
}

@test "copy: peer-chat ships the same bytes, except the skill text" {
    run diff -r --exclude=SKILL.md --exclude=__pycache__ "${SKILL}" "${REPO_ROOT}/plugins/peer-chat/scripts/webrev"
    assert_status 0
}

@test "copy: annotate-document alone in an empty directory writes a page" {
    run render_from_a_lone_copy annotate-document skills/webrev/scripts/webrev.py
    assert_status 0
    grep -q "Keep the cache." "${TMP}/page.html"
}

@test "copy: peer-chat alone in an empty directory writes a page" {
    run render_from_a_lone_copy peer-chat scripts/webrev/scripts/webrev.py
    assert_status 0
    grep -q "Keep the cache." "${TMP}/page.html"
}

@test "skill: warns against an existing --output and names nothing the plugin lacks" {
    body="$(cat "${SKILL}/SKILL.md")"
    assert_contains "${body}" 'Never point `--output` at a file that already exists'
    assert_not_contains "${body}" 'CLAUDE_SKILL_DIR'
    assert_not_contains "${body}" 'SessionStart hook'
}

@test "skill: pre-approves only the subcommands it runs, never the internal ones that delete files" {
    allowed="$(grep '^allowed-tools:' "${SKILL}/SKILL.md")"
    for subcommand in review wait result; do
        assert_contains "${allowed}" "webrev.py ${subcommand}:*)"
    done
    assert_not_contains "${allowed}" 'webrev.py:*'
    assert_not_contains "${allowed}" 'codex-wait'
}
