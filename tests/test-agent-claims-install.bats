#!/usr/bin/env bats
#
# tests/test-agent-claims-install.bats
#
# plugins/agent-claims/scripts/install.sh: which version ends up at the fixed path, and what a failure leaves there.

setup() {
    REPO_ROOT="$(cd "${BATS_TEST_DIRNAME}/.." && pwd)"
    source "${REPO_ROOT}/tests/helpers/common.bash"
    PLUGIN="${REPO_ROOT}/plugins/agent-claims"
    export AGENT_CLAIMS_BIN_DIR="${BATS_TEST_TMPDIR}/bin dir"
    TARGET="${AGENT_CLAIMS_BIN_DIR}/agent-claims"
}

# plugin_copy <version>: a plugin scripts directory whose agent-claims reports that version.
plugin_copy() {
    local dir="${BATS_TEST_TMPDIR}/plugin-$1"
    mkdir -p "${dir}"
    cp "${PLUGIN}/scripts/install.sh" "${dir}/install.sh"
    sed "s/^VERSION = .*/VERSION = \"$1\"/" "${PLUGIN}/scripts/agent-claims" >"${dir}/agent-claims"
    printf '%s\n' "${dir}"
}

install_version() {
    local dir
    dir="$(plugin_copy "$1")"
    shift
    run bash "${dir}/install.sh" "$@"
}

assert_installed() {
    [ "$("${TARGET}" --version)" = "agent-claims $1" ]
}

@test "version: the script reports the version of plugin.json" {
    run "${PLUGIN}/scripts/agent-claims" --version
    assert_status 0
    [ "${output}" = "agent-claims $(jq -r .version "${PLUGIN}/.claude-plugin/plugin.json")" ]
}

@test "hooks: the plugin registers its updater and no claim hook" {
    run jq -r '[.hooks | to_entries[] | .key as $event | .value[].hooks[] | "\($event) \(.command)"] | join("\n")' \
        "${PLUGIN}/hooks/hooks.json"
    assert_status 0
    [ "${output}" = 'SessionStart bash "${CLAUDE_PLUGIN_ROOT}/scripts/install.sh" --quiet' ]
}

@test "install: a fresh install creates the directory and a script that runs" {
    install_version 1.0.0
    assert_status 0
    [[ "${output}" == *"installed 1.0.0 at ${TARGET}"* ]]
    assert_installed 1.0.0
}

@test "install: an upgrade replaces an older copy" {
    install_version 1.9.0
    install_version 1.10.0
    assert_status 0
    assert_installed 1.10.0
}

@test "install: the installed version is left alone" {
    install_version 1.0.0
    printf '# marker\n' >>"${TARGET}"
    install_version 1.0.0
    assert_status 0
    [[ "${output}" == *"already installed"* ]]
    grep -q '^# marker$' "${TARGET}"
}

@test "install: an older copy never replaces a newer one" {
    install_version 1.10.0
    install_version 1.9.0
    assert_status 0
    assert_installed 1.10.0
}

@test "install: --force installs an older copy" {
    install_version 1.10.0
    install_version 1.9.0 --force
    assert_status 0
    assert_installed 1.9.0
}

@test "install: a target that does not run is replaced" {
    mkdir -p "${AGENT_CLAIMS_BIN_DIR}"
    printf 'broken(\n' >"${TARGET}"
    chmod +x "${TARGET}"
    install_version 1.0.0
    assert_status 0
    assert_installed 1.0.0
}

@test "install: --quiet prints nothing on success" {
    install_version 1.0.0 --quiet
    assert_status 0
    [ -z "${output}" ]
    install_version 1.0.0 --quiet
    assert_status 0
    [ -z "${output}" ]
}

@test "install: an unknown flag is a usage error" {
    install_version 1.0.0 --check
    assert_status 2
    [ ! -e "${TARGET}" ]
}

@test "failure: a source that does not run leaves no target on a first install" {
    local dir
    dir="$(plugin_copy 1.0.0)"
    printf 'broken(\n' >>"${dir}/agent-claims"
    run bash "${dir}/install.sh" --quiet
    assert_status 1
    [[ "${output}" == *'nothing was replaced'* ]]
    [ ! -e "${TARGET}" ]
}

@test "failure: a source that does not run leaves the previous copy" {
    local dir
    install_version 1.0.0
    dir="$(plugin_copy 2.0.0)"
    printf 'broken(\n' >>"${dir}/agent-claims"
    run bash "${dir}/install.sh"
    assert_status 1
    assert_installed 1.0.0
}

@test "failure: a copy that cannot be written leaves the previous one" {
    install_version 1.0.0
    mkdir "${AGENT_CLAIMS_BIN_DIR}/.agent-claims.staged"
    chmod 555 "${AGENT_CLAIMS_BIN_DIR}/.agent-claims.staged"
    install_version 2.0.0
    chmod 755 "${AGENT_CLAIMS_BIN_DIR}/.agent-claims.staged"
    assert_status 1
    assert_installed 1.0.0
}

@test "failure: a directory at the target path is refused" {
    mkdir -p "${TARGET}"
    install_version 1.0.0
    assert_status 1
    [[ "${output}" == *'is a directory'* ]]
}

# The older installer pauses after its version check, long enough for the newer one to finish if nothing held it back.
@test "race: an older installer that checked first does not overwrite a newer one" {
    local older newer
    older="$(plugin_copy 1.0.0)"
    newer="$(plugin_copy 2.0.0)"
    sed -i.orig 's/^	replace_target "\$offered"$/	: >"$bin_dir\/checked"; sleep 1; &/' "${older}/install.sh"
    grep -q 'sleep 1' "${older}/install.sh"
    bash "${older}/install.sh" 3>&- &
    while [ ! -e "${AGENT_CLAIMS_BIN_DIR}/checked" ]; do sleep 0.02; done
    bash "${newer}/install.sh"
    wait
    assert_installed 2.0.0
}

# The hook runs in the project directory, so a cloned repo must not supply a module the installer imports.
@test "security: an fcntl.py in the current directory is not imported" {
    local dir
    dir="$(plugin_copy 1.0.0)"
    mkdir "${BATS_TEST_TMPDIR}/project" "${BATS_TEST_TMPDIR}/py"
    ln -s /usr/bin/python3 "${BATS_TEST_TMPDIR}/py/python3"
    printf 'open("%s/imported", "w")\nLOCK_EX = 2\ndef flock(*args): pass\n' "${BATS_TEST_TMPDIR}" \
        >"${BATS_TEST_TMPDIR}/project/fcntl.py"
    cd "${BATS_TEST_TMPDIR}/project"
    PATH="${BATS_TEST_TMPDIR}/py:${PATH}" run bash "${dir}/install.sh"
    assert_status 0
    assert_installed 1.0.0
    [ ! -e "${BATS_TEST_TMPDIR}/imported" ]
}
