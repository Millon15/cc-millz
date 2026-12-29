#!/usr/bin/env bats

setup() {
    export HOME="$BATS_TEST_TMPDIR/home"
    unset CLAUDE_PLUGIN_ROOT CLAUDE_CONFIG_DIR STATUSLINE_INSTALL_LOCKED
    SETTINGS="$HOME/.claude/settings.json"
    BACKUP="$HOME/.claude/statusline-previous.json"
    LOCK="$HOME/.claude/statusline-install.lock"
    OLD="$HOME/plugin cache/old"
    NEW="$HOME/plugin cache/new"
    mkdir -p "$HOME/.claude"
    make_plugin "$OLD" 0.3.1
    make_plugin "$NEW" 0.3.2
}

make_plugin() {
    local root="$1" version="$2"
    mkdir -p "$root/scripts" "$root/.claude-plugin"
    cp "$BATS_TEST_DIRNAME/../plugins/statusline/scripts/install.sh" "$root/scripts/"
    touch "$root/scripts/statusline.sh"
    jq -n --arg version "$version" '{name:"statusline", version:$version}' >"$root/.claude-plugin/plugin.json"
}

install_quietly() {
    local root="$1"
    shift
    run env CLAUDE_PLUGIN_ROOT="$root" bash "$root/scripts/install.sh" --quiet "$@"
    [ "$status" -eq 0 ]
    [ -z "$output" ]
}

assert_points_to() {
    jq -e --arg cmd "bash \"$1/scripts/statusline.sh\"" \
        '.statusLine.type == "command" and .statusLine.command == $cmd' "$SETTINGS"
}

@test "an older session leaves the newer settings file untouched" {
    install_quietly "$NEW"
    assert_points_to "$NEW"
    cp "$SETTINGS" "$HOME/before"
    ln "$SETTINGS" "$HOME/original"
    touch -t 200001010000 "$SETTINGS"

    install_quietly "$OLD"

    cmp "$HOME/before" "$SETTINGS"
    [ "$SETTINGS" -ef "$HOME/original" ]
    [ "$SETTINGS" -ot "$HOME/before" ]
    [ ! -e "$BACKUP" ]
}

@test "first install creates settings and the next version upgrades them" {
    install_quietly "$OLD"
    assert_points_to "$OLD"
    [ ! -e "$BACKUP" ]
    install_quietly "$NEW"
    assert_points_to "$NEW"
}

@test "a missing newer renderer does not prevent repair" {
    install_quietly "$NEW"
    mv "$NEW/scripts/statusline.sh" "$NEW/scripts/missing"
    install_quietly "$OLD"
    assert_points_to "$OLD"
}

@test "the same version can move to another cache directory" {
    make_plugin "$OLD" 0.3.2
    install_quietly "$NEW"
    install_quietly "$OLD"
    assert_points_to "$OLD"
}

@test "0.10.0 outranks 0.9.0 in both directions" {
    make_plugin "$OLD" 0.9.0
    make_plugin "$NEW" 0.10.0
    install_quietly "$OLD"
    install_quietly "$NEW"
    assert_points_to "$NEW"
    install_quietly "$OLD"
    assert_points_to "$NEW"
}

@test "a manual downgrade requires --force" {
    install_quietly "$NEW"
    run bash "$OLD/scripts/install.sh"
    [ "$status" -eq 0 ]
    [ "${#lines[@]}" -eq 1 ]
    assert_points_to "$NEW"
    install_quietly "$OLD" --force
    assert_points_to "$OLD"
}

@test "replacing a foreign command saves it once and preserves unrelated settings" {
    echo '{"theme":"dark","statusLine":{"type":"command","command":"other","padding":2}}' >"$SETTINGS"
    install_quietly "$OLD"
    assert_points_to "$OLD"
    jq -e '. == {statusLine:{type:"command",command:"other",padding:2}}' "$BACKUP"
    ln "$BACKUP" "$HOME/first-backup"
    touch -t 200001010000 "$BACKUP"

    install_quietly "$NEW"

    assert_points_to "$NEW"
    jq -e '.theme == "dark"' "$SETTINGS"
    [ "$BACKUP" -ef "$HOME/first-backup" ]
    [ "$BACKUP" -ot "$SETTINGS" ]
}

@test "concurrent installers leave the newest version installed" {
    command -v perl >/dev/null || skip "concurrent installs require Perl"
    make_plugin "$HOME/latest" 0.10.0
    make_plugin "$HOME/middle" 0.9.0
    local root pid failed=0
    local pids=()
    for root in "$NEW" "$HOME/latest" "$OLD" "$HOME/middle"; do
        bash "$root/scripts/install.sh" --quiet &
        pids+=("$!")
    done
    for pid in "${pids[@]}"; do
        wait "$pid" || failed=1
    done

    [ "$failed" -eq 0 ]
    assert_points_to "$HOME/latest"
}

hold_install_lock() {
    perl -MFcntl=:flock -e '
        open(my $lock, ">>", shift) or die $!;
        flock($lock, LOCK_EX) or die $!;
        $| = 1;
        print "held\n";
        sleep 30;
    ' "$LOCK" >"$HOME/held" 3>&- &
    holder=$!
    local tries=100
    until [ -s "$HOME/held" ]; do
        tries=$((tries - 1))
        [ "$tries" -gt 0 ] || return 1
        sleep 0.05
    done
}

@test "a held lock blocks writes and killing the holder allows an immediate retry" {
    command -v perl >/dev/null || skip "lock recovery requires Perl"
    install_quietly "$OLD"
    cp "$SETTINGS" "$HOME/before"
    touch -t 200001010000 "$SETTINGS"
    hold_install_lock

    run bash "$NEW/scripts/install.sh" --quiet
    kill -KILL "$holder"
    wait "$holder" 2>/dev/null || [ "$?" -eq 137 ]
    [ "$status" -eq 1 ]
    cmp "$HOME/before" "$SETTINGS"
    [ "$SETTINGS" -ot "$HOME/before" ]
    [ ! -e "$BACKUP" ]

    install_quietly "$NEW"
    assert_points_to "$NEW"
}
