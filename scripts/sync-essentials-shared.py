#!/usr/bin/env python3
"""Bundle the retro coverage check and redactor in standalone essentials installs."""

import argparse
import stat
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "plugins"
FILES = ("sl-redact.sh", "lib/sl_retro.py")


def matches(source, target):
    return (
        target.is_file()
        and source.read_bytes() == target.read_bytes()
        and stat.S_IMODE(source.stat().st_mode) == stat.S_IMODE(target.stat().st_mode)
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    stale = False
    for name in FILES:
        source = ROOT / "session-learnings/scripts" / name
        target = ROOT / "essentials/scripts" / name
        if target.is_symlink() or target.parent.is_symlink():
            sys.exit(f"Refusing symlink at {target} or its parent")
        if matches(source, target):
            continue
        if args.check:
            print(f"Out of sync: {target.relative_to(ROOT.parent)}", file=sys.stderr)
            stale = True
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes())
        target.chmod(stat.S_IMODE(source.stat().st_mode))
    return int(stale)


if __name__ == "__main__":
    sys.exit(main())
