#!/usr/bin/env bash
set -eu
here=$(cd "$(dirname "$0")" && pwd)
# shellcheck source=lib.sh
. "$here/lib.sh"
export AGTERMCTL
exec python3 -I -B "$here/agterm-switch.py" "$@"
