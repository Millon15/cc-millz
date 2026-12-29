#!/usr/bin/env bash
# expert-install.sh [--quiet] [--force]: copy expert-ask.py to ~/.local/bin/expert-ask and verify that it runs.
#
# A copy, because the plugin's cache path changes with every version and agents need a fixed command.
# --force installs this copy over a newer one. Exit 1 leaves the previous copy as it was.
set -u

here=$(cd "$(dirname "$0")" && pwd)
source_script=$here/expert-ask.py
bin_dir=${EXPERT_ASK_BIN_DIR:-$HOME/.local/bin}
target=$bin_dir/expert-ask
staged=$bin_dir/.expert-ask.staged
lock=$bin_dir/.expert-ask.lock
quiet=0
force=0

say() { [ "$quiet" = 1 ] || printf 'expert-ask: %s\n' "$1"; }

die() {
	printf 'expert-ask: %s\n' "$1" >&2
	exit "${2:-1}"
}

parse_flags() {
	local flag
	for flag in "$@"; do
		case $flag in
		--quiet) quiet=1 ;;
		--force) force=1 ;;
		*) die 'usage: expert-install.sh [--quiet] [--force]' 2 ;;
		esac
	done
}

version_of() {
	local reply
	reply=$(python3 "$1" --version 2>/dev/null </dev/null) || return 1
	[[ $reply =~ ^expert-ask\ ([0-9]+\.[0-9]+\.[0-9]+)$ ]] || return 1
	printf '%s\n' "${BASH_REMATCH[1]}"
}

# macOS has no flock command. The lock belongs to descriptor 9, so it outlives this python3 and ends with the script.
take_lock() {
	exec 9>>"$lock" || return 1
	python3 -I -c 'import fcntl; fcntl.flock(9, fcntl.LOCK_EX)'
}

is_newer() { [ "$1" != "$2" ] && [ "$(printf '%s\n%s\n' "$1" "$2" | sort -V | tail -n 1)" = "$1" ]; }

keeps_installed() {
	local installed=$1 offered=$2
	[ "$force" = 0 ] && [ -x "$target" ] && [ -n "$installed" ] || return 1
	[ "$installed" = "$offered" ] || is_newer "$installed" "$offered"
}

replace_target() {
	local offered=$1
	cp "$source_script" "$staged" || die "cannot write $staged"
	chmod 755 "$staged" || die "cannot make $staged executable"
	[ "$(version_of "$staged")" = "$offered" ] || die "the copy in $staged does not run; nothing was replaced"
	mv -f "$staged" "$target" || die "cannot replace $target"
}

# Printed with --quiet too: the caller needs this path to run the command.
name_path_when_unreachable() {
	[ "$(command -v expert-ask)" -ef "$target" ] || printf 'expert-ask: call it as %s\n' "$target"
}

main() {
	local offered installed
	parse_flags "$@"
	command -v python3 >/dev/null 2>&1 || die 'python3 is required'
	offered=$(version_of "$source_script") || die "$source_script does not run; nothing was replaced"
	mkdir -p "$bin_dir" || die "cannot create $bin_dir"
	[ ! -d "$target" ] || die "$target is a directory"
	take_lock || die "cannot lock $lock"
	installed=$(version_of "$target") || installed=
	if keeps_installed "$installed" "$offered"; then
		say "$installed is already installed at $target"
	else
		replace_target "$offered"
		say "installed $offered at $target"
	fi
	name_path_when_unreachable
}

main "$@"
