#!/usr/bin/env bash
#
# scripts/lint-neutral.sh — neutrality gate for this public plugin repo.
#
# Scans for denylisted words and prints every hit as `<location>\t<tier>\t<word>`.
# Exit 0 clean, 1 on any hit, 2 on usage or a missing denylist.
#
# The denylist is private and never enters this repo: it is read from
# $LINT_NEUTRAL_DENYLIST, else ${XDG_CONFIG_HOME:-~/.config}/lint-neutral/denylist.txt.
# One case-insensitive extended regex per line under `[tier1]` / `[tier2]`;
# blank and `#` lines are ignored.
#
#   --staged          added lines of the staged diff; tier 1 everywhere,
#                     tier 2 only under plugins/*/ outside the allowed dirs
#   --message <file>  every line of a commit-message file; tier 1 only
#                     (a message has no path, so the tier-2 scope cannot apply)
#   --history [<range>]
#                     every commit message and every added line reachable from
#                     <range> (e.g. <tip>..HEAD), or from all refs when no
#                     range is given; TIER 1 ONLY, so ecosystem vocabulary
#                     already in the repo never blocks a push
#   --repo <path>     repository to scan (default: .)
#   --allow-dir <p>   extra dir where tier 2 is skipped; repeatable;
#                     plugins/phpstorm is always allowed
#   --if-denylist     exit 0 with one stderr line when the denylist is absent,
#                     so the tracked hooks pass for a clone that has none
#
# Root README.md, CHANGELOG.md and .claude-plugin/marketplace.json sit outside
# plugins/*/ and are therefore tier-1 only in every mode.

set -euo pipefail

DENYLIST="${LINT_NEUTRAL_DENYLIST:-${XDG_CONFIG_HOME:-${HOME}/.config}/lint-neutral/denylist.txt}"
IF_DENYLIST=false

MODE=""
MESSAGE_FILE=""
HISTORY_RANGE=""
REPO="."
ALLOW_DIRS=("plugins/phpstorm")
TIER1_RE=""
TIER2_RE=""
WORK=""
HITS=0

usage() {
	sed -n '3,29p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//' >&2
	exit 2
}

die() {
	printf 'lint-neutral: %s\n' "$*" >&2
	exit 2
}

skip_or_die_without_denylist() {
	[[ "${IF_DENYLIST}" == true ]] || die "denylist not found: ${DENYLIST}"
	printf 'lint-neutral: no denylist at %s, gate skipped\n' "${DENYLIST}" >&2
	exit 0
}

parse_args() {
	while [[ $# -gt 0 ]]; do
		case "$1" in
		--staged) MODE="staged" ;;
		--history)
			MODE="history"
			if [[ -n "${2:-}" && "${2}" != -* ]]; then
				HISTORY_RANGE="$2"
				shift
			fi
			;;
		--message)
			MODE="message"
			MESSAGE_FILE="${2:-}"
			shift
			;;
		--repo)
			REPO="${2:-}"
			shift
			;;
		--allow-dir)
			ALLOW_DIRS+=("${2%/}")
			shift
			;;
		--if-denylist) IF_DENYLIST=true ;;
		-h | --help) usage ;;
		*) die "unknown argument: $1" ;;
		esac
		shift
	done
	[[ -n "${MODE}" ]] || usage
	[[ "${MODE}" != "message" || -f "${MESSAGE_FILE}" ]] || die "--message needs a readable file"
	[[ -d "${REPO}" ]] || die "--repo is not a directory: ${REPO}"
	[[ -f "${DENYLIST}" ]] || skip_or_die_without_denylist
}

load_denylist() {
	local section="" line tier1=() tier2=()
	while IFS= read -r line || [[ -n "${line}" ]]; do
		line="${line%%$'\r'}"
		[[ -z "${line}" || "${line}" == \#* ]] && continue
		case "${line}" in
		'[tier1]') section=1 ;;
		'[tier2]') section=2 ;;
		*)
			[[ "${section}" == 1 ]] && tier1+=("${line}")
			[[ "${section}" == 2 ]] && tier2+=("${line}")
			;;
		esac
	done <"${DENYLIST}"
	[[ ${#tier1[@]} -gt 0 ]] || die "denylist has no [tier1] patterns"
	TIER1_RE="$(join_alternation "${tier1[@]}")"
	TIER2_RE="$(join_alternation "${tier2[@]}")"
}

join_alternation() {
	local IFS='|'
	printf '%s' "$*"
}

git_repo() {
	git -C "${REPO}" "$@"
}

# Every collector appends three parallel line-aligned files under $WORK:
#   loc   printable location (path:line, sha:path:line, sha:message:n)
#   path  repo-relative path, empty for message lines
#   txt   the scanned text
collect_staged() {
	git_repo diff --cached -U0 --no-color --no-ext-diff --no-renames | parse_unified_diff ""
}

collect_message() {
	local n=0 line
	while IFS= read -r line || [[ -n "${line}" ]]; do
		n=$((n + 1))
		append_record "message:${n}" "" "${line}"
	done <"${MESSAGE_FILE}"
}

# No range means every ref; a range narrows both the diff walk and the
# message walk to exactly the commits it names.
history_revs() {
	if [[ -n "${HISTORY_RANGE}" ]]; then
		printf '%s' "${HISTORY_RANGE}"
	else
		printf '%s' "--all"
	fi
}

collect_history() {
	local revs
	revs="$(history_revs)"
	git_repo log "${revs}" -p -U0 --no-color --no-ext-diff --no-renames --format='commit %h' | parse_unified_diff "sha"
	collect_history_messages "${revs}"
}

collect_history_messages() {
	local revs="$1" sha n line
	while IFS= read -r sha; do
		n=0
		while IFS= read -r line; do
			n=$((n + 1))
			append_record "${sha}:message:${n}" "" "${line}"
		done < <(git_repo log -1 --format=%B "${sha}")
	done < <(git_repo rev-list "${revs}" --abbrev-commit --abbrev=7)
}

append_record() {
	printf '%s\n' "$1" >>"${WORK}/loc"
	printf '%s\n' "$2" >>"${WORK}/path"
	printf '%s\n' "$3" >>"${WORK}/txt"
}

# Reads a unified diff on stdin; emits one record per ADDED line. With the
# "sha" prefix mode, `commit <sha>` lines (from --format) key the location.
parse_unified_diff() {
	local prefix_mode="$1"
	awk -v mode="${prefix_mode}" -v locf="${WORK}/loc" -v pathf="${WORK}/path" -v txtf="${WORK}/txt" '
        mode == "sha" && /^commit / { sha = $2; next }
        /^\+\+\+ / { file = substr($0, 7); if ($0 == "+++ /dev/null") file = ""; next }
        /^--- / { next }
        /^@@/ { if (match($0, /\+[0-9]+/)) line = substr($0, RSTART + 1, RLENGTH - 1) + 0; next }
        /^\+/ {
            if (file != "") {
                loc = (mode == "sha" ? sha ":" : "") file ":" line
                print loc >> locf
                print file >> pathf
                print substr($0, 2) >> txtf
            }
            line++
            next
        }
        /^ / { line++ }
    '
}

tier2_applies_to() {
	local path="$1" dir
	[[ "${path}" =~ ^plugins/[^/]+/ ]] || return 1
	for dir in "${ALLOW_DIRS[@]}"; do
		[[ "${path}" == "${dir}" || "${path}" == "${dir}/"* ]] && return 1
	done
	return 0
}

# Copies txt to txt2, blanking every line whose path is outside the tier-2 scope.
build_tier2_view() {
	local path
	: >"${WORK}/txt2"
	paste -d $'\x1f' "${WORK}/path" "${WORK}/txt" | while IFS=$'\x1f' read -r path text; do
		if tier2_applies_to "${path}"; then
			printf '%s\n' "${text}"
		else
			printf '\n'
		fi
	done >"${WORK}/txt2"
}

report_tier() {
	local tier="$1" regex="$2" file="$3" n word loc
	[[ -n "${regex}" && -s "${file}" ]] || return 0
	while IFS=: read -r n word; do
		loc="$(sed -n "${n}p" "${WORK}/loc")"
		printf '%s\ttier%s\t%s\n' "${loc}" "${tier}" "${word}"
		HITS=$((HITS + 1))
	done < <(grep -n -i -o -E -- "${regex}" "${file}" || true)
}

scan() {
	: >"${WORK}/loc"
	: >"${WORK}/path"
	: >"${WORK}/txt"
	"collect_${MODE}"
	report_tier 1 "${TIER1_RE}" "${WORK}/txt"
	[[ "${MODE}" == "staged" ]] || return 0
	build_tier2_view
	report_tier 2 "${TIER2_RE}" "${WORK}/txt2"
}

cleanup() {
	[[ -n "${WORK}" && -d "${WORK}" ]] && trash "${WORK}"
}

main() {
	parse_args "$@"
	load_denylist
	WORK="$(mktemp -d)"
	trap cleanup EXIT
	scan
	if [[ "${HITS}" -gt 0 ]]; then
		printf 'lint-neutral: %d hit(s) in %s mode\n' "${HITS}" "${MODE}" >&2
		exit 1
	fi
	printf 'lint-neutral: clean (%s mode)\n' "${MODE}" >&2
}

main "$@"
