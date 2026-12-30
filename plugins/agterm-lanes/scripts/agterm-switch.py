"""Resolve a Claude conversation and focus or replace a verified local Live pane."""

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

ENV = os.environ
ROOT = Path(ENV.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
STATE = Path(ENV.get("AGTERM_LANES_STATE") or Path(ENV.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "agterm-lanes")
UUID = re.compile(r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}")


class Process(NamedTuple):
    parent: int
    group: int
    terminal_group: int
    started: str
    name: str

    def in_foreground(self):
        return self.group == self.terminal_group


class Pane(NamedTuple):
    window: str
    session: str
    token: str
    side: str
    split: bool

    def address(self):
        return ("--window", self.window, "--target", self.session)


def finish(reason, status=3, action="refuse", done=False, resume=None, finder=None):
    print(json.dumps(dict(action=action, done=done, reason=reason, resume=resume, finder=finder)))
    sys.exit(status)


def command(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True, timeout=15,
                          env={**ENV, "TZ": "UTC", "LC_ALL": "C"}).stdout


def ctl(*args):
    return command(ENV["AGTERMCTL"], *args, "--socket", ENV["AGTERM_SOCKET"])


def read_ctl(*args):
    return json.loads(ctl(*args, "--json"))["result"]


def quoted(path):
    if not path.is_absolute() or not path.is_dir() or re.search(r"[\x00-\x1f\x7f\\]", str(path)):
        finish("Expected an existing absolute directory safe for the login shell")
    return shlex.quote(str(path))


def resume_command(sid):
    """A restarted pane gets a clean login shell, which would resume on the default profile."""
    profile = ENV.get("CLAUDE_CONFIG_DIR")
    prefix = f"CLAUDE_CONFIG_DIR={quoted(Path(profile))} " if profile else ""
    return f"{prefix}claude --resume {sid}"


def transcript(target):
    matches = list((ROOT / "projects").glob("*/" + target + ".jsonl"))
    if len(matches) != 1 or matches[0].is_symlink() or not matches[0].is_file():
        finish("Expected exactly one local transcript")
    return matches[0]


def metadata(target):
    path = transcript(target)
    directories, titles = set(), {}
    entrypoint = None
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if row.get("type") in ("ai-title", "custom-title"):
                titles[row["type"]] = row.get("customTitle") or row.get("aiTitle")
            cwd = row.get("cwd")
            if cwd and re.sub("[^a-zA-Z0-9]", "-", cwd) == path.parent.name:
                directories.add(cwd)
            if row.get("type") == "user" and not row.get("isSidechain"):
                entrypoint = entrypoint or row.get("entrypoint")
    if entrypoint != "cli" or len(directories) != 1:
        finish("Need an interactive transcript with one unambiguous project directory")
    title = titles.get("custom-title") or titles.get("ai-title") or ""
    label = " ".join(re.findall(r"[A-Za-z0-9]+", title)[:5])[:60] or "Claude " + target[:8]
    return quoted(Path(directories.pop())), label


def processes():
    table = {}
    for line in command("ps", "-ax", "-o", "pid=,ppid=,pgid=,tpgid=,lstart=,comm=").splitlines():
        fields = line.split(None, 9)
        if len(fields) == 10:
            pid, parent, group, terminal_group = map(int, fields[:4])
            table[pid] = Process(parent, group, terminal_group, " ".join(fields[4:9]), Path(fields[9]).name)
    return table


def ancestors(pid, table):
    chain = []
    while pid in table and pid not in chain:
        chain.append(pid)
        pid = table[pid].parent
    return chain


def registered(sid, records, table):
    live = []
    for record in records:
        if record["sessionId"] != sid:
            continue
        pid = record["pid"]
        if pid not in table:
            continue
        if table[pid].started != " ".join(record["procStart"].split()):
            continue
        live.append(record)
    return live


def interactive(record):
    return record.get("kind") == "interactive" and record.get("entrypoint") == "cli"


def locate(window, session, token):
    result = read_ctl("tree", "--window", window)
    for workspace in result.get("tree", result)["workspaces"]:
        for node in workspace["sessions"]:
            if node["id"] != session or node.get("remoteHost"):
                continue
            for surface in node.get("surfaces", []):
                side = surface["id"].split(":")[-1]
                if side in ("left", "right") and surface.get("paneID") == token and surface.get("backedByZmx"):
                    return Pane(window, session, token, side, bool(node.get("hasSplit")))
    return None


def owns(pane, pid, table, entries):
    """Process facts, not the pane's program name: a launcher such as clausona is what agterm sees there."""
    if not pane or not table[pid].in_foreground():
        return False
    leaders = [item.get("leaderPID") for item in entries
               if item.get("sessionID") == pane.session and item.get("pane") == pane.side]
    return len(leaders) == 1 and leaders[0] in ancestors(pid, table)


def finder_command(sid, records, table, entries):
    matches = registered(sid, records, table)
    if len(matches) != 1 or not interactive(matches[0]):
        finish("Cannot verify interactive finder")
    finder = matches[0]
    pid = finder["pid"]
    chain = ancestors(os.getpid(), table)
    if str(pid) != ENV.get("CLAUDE_PID") or pid not in chain:
        finish("Caller is not a child of the finder")
    if any(table[parent].name == "claude" for parent in chain[:chain.index(pid)]):
        finish("Nested Claude cannot replace the finder")
    pane = locate(ENV["AGTERM_WINDOW_ID"], ENV["AGTERM_SESSION_ID"], ENV["AGTERM_PANE_ID"])
    if not owns(pane, pid, table, entries):
        finish("Finder does not own this local Live pane")
    return f"cd {quoted(Path(finder['cwd']))} && {resume_command(sid)}"


def paired_tokens(target):
    for path in (STATE / "pairs").glob("*.json"):
        for record in json.loads(path.read_text()).values():
            if record.get("harness") == "claude" and record.get("sessionId") == target:
                yield path.stem, record["paneId"]


def open_pane(target, live, table, entries):
    if not live:
        return None
    if len(live) == 1 and interactive(live[0]):
        result = read_ctl("window", "list")
        windows = result["windows"] if isinstance(result, dict) else result
        for session, token in paired_tokens(target):
            for window in windows:
                if window.get("open"):
                    pane = locate(window["id"], session, token)
                    if owns(pane, live[0]["pid"], table, entries):
                        return pane
    finish("Target running without a verified pane", 4)


def destination(target):
    inventory = read_ctl("zmx", "list")["zmx"]
    if inventory.get("inventoryComplete") is not True:
        finish("Incomplete Live pane inventory")
    entries = inventory["entries"]
    records = [json.loads(path.read_text()) for path in (ROOT / "sessions").glob("*.json")]
    table = processes()
    finder = finder_command(ENV["CLAUDE_CODE_SESSION_ID"], records, table, entries)
    live = registered(target, records, table)
    return finder, open_pane(target, live, table, entries)


def focus(pane):
    try:
        ctl("window", "select", pane.window)
        ctl("session", "select", *pane.address())
        if pane.split:
            ctl("session", "focus", pane.side, *pane.address())
    except (OSError, ValueError, subprocess.SubprocessError):
        finish("Focus outcome unknown. The target is open. Do not resume it again", 5, "focus")


def restart(line):
    try:
        ctl("session", "restart", "--window", ENV["AGTERM_WINDOW_ID"], "--target", ENV["AGTERM_SESSION_ID"],
            "--pane-id", ENV["AGTERM_PANE_ID"], "--command", line)
    except (OSError, ValueError, subprocess.SubprocessError):
        finish("Restart outcome unknown. Inspect the pane before any retry", 5, "switch")


def parse(args):
    check = args[:1] == ["--check"]
    if len(args) != 1 + int(check) or not UUID.fullmatch(args[-1]):
        finish("Usage: agterm-switch.sh [--check] <session-id>", 2)
    target = args[-1].lower()
    sid = ENV.get("CLAUDE_CODE_SESSION_ID", "")
    if not UUID.fullmatch(sid) or target == sid.lower() or not ENV.get("AGTERM_SOCKET"):
        finish("Need a different target and a local Claude finder in agterm")
    return target, check


def main(args):
    target, check = parse(args)
    cwd, label = metadata(target)
    resume = f"cd {cwd} && {resume_command(target)}"
    lane = quoted(Path(__file__).resolve().parent) + "/agterm-lane.sh"
    line = f"cd {cwd} && sh {lane} --resumed {shlex.quote(label)} && {resume_command(target)}"
    if len(line.encode()) > 4096:
        finish("Restart command exceeds agterm's limit")
    finder, pane = destination(target)
    if not check and pane:
        focus(pane)
    elif not check:
        restart(line)
    finish("Checked" if check else "Accepted", 0, "focus" if pane else "switch", not check, resume, finder)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (OSError, KeyError, TypeError, ValueError, AttributeError, subprocess.SubprocessError) as error:
        finish(f"Cannot verify switch ({type(error).__name__})")
