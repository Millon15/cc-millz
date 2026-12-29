#!/usr/bin/env bash
# Points ~/.claude/settings.json at this plugin's statusline script.
#
# Runs on every SessionStart because CLAUDE_PLUGIN_ROOT carries the plugin
# VERSION — a bump moves the path and would otherwise leave settings.json
# pointing at a cache directory that no longer exists.
#
# A session keeps the version it started with, and every session shares this
# setting. An older version therefore never replaces a newer one without --force.
set -eu

quiet=0
force=0
for arg in "$@"; do
	case "$arg" in
	--quiet) quiet=1 ;;
	--force) force=1 ;;
	*)
		printf 'usage: install.sh [--quiet] [--force]\n' >&2
		exit 2
		;;
	esac
done

say() {
	[ "$quiet" = "1" ] && return 0
	printf '%s\n' "$1"
}

# Prints nothing unless the root holds a statusline plugin that can still render
statusline_version() {
	[ -f "$1/scripts/statusline.sh" ] || return 0
	jq -r 'select(.name == "statusline") | .version // empty' "$1/.claude-plugin/plugin.json" 2>/dev/null || true
}

root_of_command() {
	local path="${1#bash \"}"
	path="${path%\"}"
	printf '%s' "${path%/scripts/statusline.sh}"
}

command_in_settings() { jq -r '.statusLine.command // ""' "$settings" 2>/dev/null || printf ''; }

# Sessions often start together. Without the lock an older installer could decide
# before a newer one writes, then overwrite it. The kernel drops the lock when its
# holder exits, so a killed installer never blocks the next one.
run_locked() {
	STATUSLINE_INSTALL_LOCKED=1 exec perl -MFcntl=:flock -e '
		$^F = 255; # the lock must survive exec
		my $path = shift;
		$SIG{ALRM} = sub { print STDERR "statusline: $path is held, nothing changed\n"; exit 1 };
		open(my $lock, ">>", $path) or die "statusline: cannot open $path: $!\n";
		alarm 10;
		flock($lock, LOCK_EX) or die "statusline: cannot lock $path: $!\n";
		alarm 0;
		exec @ARGV or die "statusline: cannot start $ARGV[0]: $!\n";
	' "$HOME/.claude/statusline-install.lock" bash "$0" "$@"
}

is_newer() { [ "$1" != "$2" ] && [ "$(printf '%s\n%s\n' "$1" "$2" | sort -V | tail -n 1)" = "$1" ]; }

plugin_root="${CLAUDE_PLUGIN_ROOT:-}"
[ -n "$plugin_root" ] || plugin_root=$(cd "$(dirname "$0")/.." && pwd)

script="$plugin_root/scripts/statusline.sh"
settings="$HOME/.claude/settings.json"
backup="$HOME/.claude/statusline-previous.json"
desired="bash \"$script\""

[ -f "$script" ] || {
	printf 'statusline: script missing at %s\n' "$script" >&2
	exit 1
}
chmod +x "$script" 2>/dev/null || true

command -v jq >/dev/null 2>&1 || {
	printf 'statusline: jq is required\n' >&2
	exit 1
}

[ "$(command_in_settings)" = "$desired" ] && {
	say "statusline: already pointed at $script"
	exit 0
}

[ -n "${STATUSLINE_INSTALL_LOCKED:-}" ] || ! command -v perl >/dev/null 2>&1 || run_locked "$@"

[ -f "$settings" ] || printf '{}\n' >"$settings"
current=$(command_in_settings)
current_version=$(statusline_version "$(root_of_command "$current")")
[ "$force" = 0 ] && [ -n "$current_version" ] && is_newer "$current_version" "$(statusline_version "$plugin_root")" && {
	say "statusline: kept the newer $current_version, use --force to replace it"
	exit 0
}

# Preserve whatever was there before we ever touched it, exactly once
[ -f "$backup" ] || [ -z "$current" ] || {
	jq '{statusLine: .statusLine}' "$settings" >"$backup" 2>/dev/null || true
	say "statusline: previous config saved to $backup"
}

tmp=$(mktemp "${settings}.statusline.XXXXXX")
jq --arg cmd "$desired" '.statusLine = {"type": "command", "command": $cmd}' "$settings" >"$tmp"
mv "$tmp" "$settings"
say "statusline: installed -> $script"
