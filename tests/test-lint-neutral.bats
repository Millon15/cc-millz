#!/usr/bin/env bats
#
# tests/test-lint-neutral.bats
#
# CLI-surface tests for scripts/lint-neutral.sh against throwaway git repos.
# The real denylist is private and never enters this repo, so the suite reads
# tests/fixtures/lint-neutral/denylist.txt: fake tier-1 names and the real
# tier-2 tooling words.
#
# Run via: bats tests/test-lint-neutral.bats

setup() {
    REPO_ROOT="$(cd "${BATS_TEST_DIRNAME}/.." && pwd)"
    SCRIPT="${REPO_ROOT}/scripts/lint-neutral.sh"
    # shellcheck source=helpers/common.bash
    source "${REPO_ROOT}/tests/helpers/common.bash"
    setup_tmp
    export LINT_NEUTRAL_DENYLIST="${REPO_ROOT}/tests/fixtures/lint-neutral/denylist.txt"
    REPO="${TMP}/repo"
    # One line naming risky calls across ecosystems. Tier 2 bans tooling, never
    # languages or libraries, so every word here must pass in every mode.
    LANGUAGE_LINE="php curl_exec, guzzle, symfony, laravel, node child_process, python subprocess, go os/exec"
    make_repo "${REPO}"
}

teardown() {
    teardown_tmp
}

make_repo() {
    mkdir -p "$1" "${TMP}/no-hooks"
    git -C "$1" init -q
    git -C "$1" config user.email t@example.invalid
    git -C "$1" config user.name t
    git -C "$1" config commit.gpgsign false
    git -C "$1" config core.hooksPath "${TMP}/no-hooks"
}

stage() {
    local path="$1" content="$2"
    mkdir -p "${REPO}/$(dirname "${path}")"
    printf '%s\n' "${content}" >"${REPO}/${path}"
    git -C "${REPO}" add -- "${path}"
}

commit_all() {
    git -C "${REPO}" commit -q -m "${1:-commit}"
}

@test "lint-neutral: no mode prints usage and exits 2" {
    run "${SCRIPT}" --repo "${REPO}"
    assert_status 2
    assert_contains "${output}" "--staged"
}

@test "lint-neutral: tier-1 word in a root file fails --staged with path, line and word" {
    stage notes.md $'first line\nmentions AcmeCorp here'
    run "${SCRIPT}" --staged --repo "${REPO}"
    assert_status 1
    assert_contains "${output}" $'notes.md:2\ttier1\tAcmeCorp'
}

@test "lint-neutral: tier-1 ticket key fails --staged" {
    stage plugins/merge-kit/README.md "see ACME-227 for context"
    run "${SCRIPT}" --staged --repo "${REPO}"
    assert_status 1
    assert_contains "${output}" $'tier1\tACME-227'
}

@test "lint-neutral: tier-2 tooling word inside the default allowed dir passes" {
    stage plugins/phpstorm/README.md "PhpStorm inspections run through composer scripts"
    run "${SCRIPT}" --staged --repo "${REPO}"
    assert_status 0
}

@test "lint-neutral: tier-2 tooling word inside an --allow-dir passes" {
    stage plugins/static-kit/README.md "runs phpstan then phpunit"
    run "${SCRIPT}" --staged --repo "${REPO}" --allow-dir plugins/static-kit/
    assert_status 0
}

@test "lint-neutral: the same tooling word outside the allowed dir fails as tier2" {
    stage plugins/merge-kit/commands/resolve.md "run the phpstan pass first"
    run "${SCRIPT}" --staged --repo "${REPO}"
    assert_status 1
    assert_contains "${output}" $'plugins/merge-kit/commands/resolve.md:1\ttier2\tphpstan'
}

@test "lint-neutral: root README, CHANGELOG and marketplace.json are tier-1 only" {
    stage README.md "phpstorm plugin: PhpStorm MCP with a live Xdebug loop"
    stage CHANGELOG.md "## phpstorm v0.2.0"
    stage .claude-plugin/marketplace.json '{"description":"PhpStorm MCP"}'
    run "${SCRIPT}" --staged --repo "${REPO}"
    assert_status 0
}

@test "lint-neutral: an untouched legacy tier-1 line does not fail a hunk-scoped run" {
    stage legacy.md $'old text naming AcmeCorp\nsecond line'
    commit_all "legacy"
    stage legacy.md $'old text naming AcmeCorp\nsecond line\na clean added line'
    run "${SCRIPT}" --staged --repo "${REPO}"
    assert_status 0
}

@test "lint-neutral: an EDITED legacy line carrying a tier-1 word is a hit" {
    stage legacy.md $'intro\nold text naming AcmeCorp'
    commit_all "legacy"
    stage legacy.md $'intro\nnew text naming AcmeCorp'
    run "${SCRIPT}" --staged --repo "${REPO}"
    assert_status 1
    assert_contains "${output}" $'legacy.md:2\ttier1\tAcmeCorp'
}

@test "lint-neutral: clean staged input exits 0 and says so on stderr" {
    stage plugins/merge-kit/README.md "resolves conflicts in any language"
    run "${SCRIPT}" --staged --repo "${REPO}"
    assert_status 0
    assert_contains "${output}" "clean (staged mode)"
}

@test "lint-neutral: --history over a repo carrying tooling vocabulary PASSES" {
    stage plugins/essentials/skills/x/SKILL.md "phpstan and phpunit under composer, PhpStorm inspections"
    commit_all "essentials: tooling words"
    run "${SCRIPT}" --history --repo "${REPO}"
    assert_status 0
}

@test "lint-neutral: the same tooling words staged under plugins/merge-kit/ FAIL" {
    stage plugins/merge-kit/README.md "phpstan and phpunit after composer install, PhpStorm inspections"
    run "${SCRIPT}" --staged --repo "${REPO}"
    assert_status 1
    assert_contains "${output}" $'tier2\tphpstan'
    assert_contains "${output}" $'tier2\tphpunit'
    assert_contains "${output}" $'tier2\tcomposer install'
    assert_contains "${output}" $'tier2\tPhpStorm'
}

@test "lint-neutral: composer is tier 2 only in its PHP shapes; a TUI prompt composer passes" {
    stage plugins/peer-chat/README.md "types a line into the other agent's composer; the composer and caret checks run first"
    run "${SCRIPT}" --staged --repo "${REPO}"
    assert_status 0
    stage plugins/peer-chat/README.md $'composer.json\ncomposer require x\nvendor via composer/vendor'
    run "${SCRIPT}" --staged --repo "${REPO}"
    assert_status 1
    assert_contains "${output}" $'README.md:1\ttier2\tcomposer.json'
    assert_contains "${output}" $'README.md:2\ttier2\tcomposer require'
    assert_contains "${output}" $'README.md:3\ttier2\tcomposer/vendor'
}

@test "lint-neutral: language and library names pass staged under any plugin" {
    stage plugins/security-audit/commands/audit.md "${LANGUAGE_LINE}"
    run "${SCRIPT}" --staged --repo "${REPO}"
    assert_status 0
}

@test "lint-neutral: language and library names pass --message" {
    printf '%s\n' "security-audit 0.1.0: ${LANGUAGE_LINE}" >"${TMP}/msg"
    run "${SCRIPT}" --message "${TMP}/msg" --repo "${REPO}"
    assert_status 0
}

@test "lint-neutral: language and library names pass --history" {
    stage plugins/security-audit/commands/audit.md "${LANGUAGE_LINE}"
    commit_all "audit: ${LANGUAGE_LINE}"
    run "${SCRIPT}" --history --repo "${REPO}"
    assert_status 0
}

@test "lint-neutral: --message reads a file, tier-1 only" {
    printf 'phpstorm 0.2.0: add setup-xdebug\n\nported from the AcmeCorp monorepo\n' >"${TMP}/msg"
    run "${SCRIPT}" --message "${TMP}/msg" --repo "${REPO}"
    assert_status 1
    assert_contains "${output}" $'message:3\ttier1\tAcmeCorp'
    assert_not_contains "${output}" "tier2"
}

@test "lint-neutral: a clean --message exits 0" {
    printf 'merge-kit 0.1.0: profile-driven resolve\n' >"${TMP}/msg"
    run "${SCRIPT}" --message "${TMP}/msg" --repo "${REPO}"
    assert_status 0
}

@test "lint-neutral: --message without a readable file exits 2" {
    run "${SCRIPT}" --message "${TMP}/missing" --repo "${REPO}"
    assert_status 2
}

@test "lint-neutral: --history fails on a tier-1 word in an earlier commit's blob" {
    stage doc.md "built for Globex"
    commit_all "first"
    stage doc.md "built for everyone"
    commit_all "scrubbed head"
    run "${SCRIPT}" --repo "${REPO}" --history
    assert_status 1
    assert_contains "${output}" $':doc.md:1\ttier1\tGlobex'
}

@test "lint-neutral: --history fails on a tier-1 word in an earlier commit message" {
    stage doc.md "clean"
    commit_all "first, out of the initech workspace"
    stage doc.md "still clean"
    commit_all "second"
    run "${SCRIPT}" --repo "${REPO}" --history
    assert_status 1
    assert_contains "${output}" $':message:1\ttier1\tinitech'
}

@test "lint-neutral: --history on a clean repo exits 0" {
    stage doc.md "clean"
    commit_all "first"
    run "${SCRIPT}" --repo "${REPO}" --history
    assert_status 0
}

@test "lint-neutral: no --repo scans the current working directory" {
    stage notes.md "mentions AcmeCorp here"
    commit_all "dirty"
    run bash -c "cd '${REPO}' && '${SCRIPT}' --history"
    assert_status 1
    assert_contains "${output}" $':notes.md:1\ttier1\tAcmeCorp'
}

@test "lint-neutral: --history <range> scans only the commits in the range" {
    stage doc.md "built for Globex"
    commit_all "dirty root"
    local root
    root="$(git -C "${REPO}" rev-parse HEAD)"
    stage doc.md "built for everyone"
    commit_all "clean tip"

    run "${SCRIPT}" --repo "${REPO}" --history "${root}..HEAD"
    assert_status 0

    run "${SCRIPT}" --repo "${REPO}" --history
    assert_status 1
    assert_contains "${output}" $'tier1\tGlobex'
}

@test "lint-neutral: a missing denylist exits 2 and names the path" {
    LINT_NEUTRAL_DENYLIST="${TMP}/absent.txt" run "${SCRIPT}" --staged --repo "${REPO}"
    assert_status 2
    assert_contains "${output}" "denylist not found: ${TMP}/absent.txt"
}

@test "lint-neutral: --if-denylist passes a clone with no denylist and says the gate skipped" {
    stage notes.md "mentions AcmeCorp here"
    LINT_NEUTRAL_DENYLIST="${TMP}/absent.txt" run "${SCRIPT}" --if-denylist --staged --repo "${REPO}"
    assert_status 0
    assert_contains "${output}" "gate skipped"
}

@test "lint-neutral: --if-denylist still blocks when the denylist exists" {
    stage notes.md "mentions AcmeCorp here"
    run "${SCRIPT}" --if-denylist --staged --repo "${REPO}"
    assert_status 1
}

@test "lint-neutral: the default denylist path is under XDG_CONFIG_HOME" {
    mkdir -p "${TMP}/config/lint-neutral"
    command cp "${LINT_NEUTRAL_DENYLIST}" "${TMP}/config/lint-neutral/denylist.txt"
    stage notes.md "mentions AcmeCorp here"
    run env -u LINT_NEUTRAL_DENYLIST XDG_CONFIG_HOME="${TMP}/config" "${SCRIPT}" --staged --repo "${REPO}"
    assert_status 1
    assert_contains "${output}" $'notes.md:1\ttier1\tAcmeCorp'
}
