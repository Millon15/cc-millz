#!/usr/bin/env python3
"""Package canonical shared sources into independently installable peer plugins."""

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = {
    "peer_chat_core.py": ("peer-chat", "peer-chat-bg"),
    "peer_chat_state.py": ("peer-chat", "peer-chat-bg"),
    "session-start-peer.sh": ("peer-chat", "peer-chat-bg"),
}
WEBREV_SOURCE = ROOT / "plugins/annotate-document/skills/webrev"
WEBREV_COPIES = [ROOT / "plugins" / name / "scripts/webrev" for name in ("peer-chat", "ask-webrev")]
WEBREV_SKIPPED = {"SKILL.md"}


def shared_pairs():
    for name, plugins in PACKAGES.items():
        for plugin in plugins:
            yield ROOT / "shared/peer-chat" / name, ROOT / "plugins" / plugin / "scripts" / name


def tree_files(root):
    return {
        path.relative_to(root)
        for path in root.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts and path.name not in WEBREV_SKIPPED
    }


def webrev_pairs():
    names = sorted(tree_files(WEBREV_SOURCE))
    return [(WEBREV_SOURCE / name, dest / name) for dest in WEBREV_COPIES for name in names]


def webrev_leftovers():
    """Copies whose source is gone: reported, never deleted here."""
    names = tree_files(WEBREV_SOURCE)
    return [dest / name for dest in WEBREV_COPIES for name in sorted(tree_files(dest) - names)]


def executable(path):
    return bool(path.stat().st_mode & 0o100)


def matches(source, target):
    return (
        target.exists()
        and target.read_bytes() == source.read_bytes()
        and executable(target) == executable(source)
    )


def copy(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(source.read_bytes())
    target.chmod(0o755 if executable(source) else 0o644)


def report(label, paths):
    if paths:
        print(f"{label}: " + ", ".join(str(path.relative_to(ROOT)) for path in paths), file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    outdated = [pair for pair in [*shared_pairs(), *webrev_pairs()] if not matches(*pair)]
    if not args.check:
        for source, target in outdated:
            copy(source, target)
        outdated = []
    leftovers = webrev_leftovers()
    report("stale shared copies", [target for _, target in outdated])
    report("copies without a source, remove them", leftovers)
    return 1 if outdated or leftovers else 0


if __name__ == "__main__":
    sys.exit(main())
