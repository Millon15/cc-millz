from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from peer_launch import Failure, RESUME_ID, peer_width, read_profile, split_ratio
from peer_mail import recipe, registration


def agent(value):
    harness, _, model = value.partition(":")
    if harness not in ("claude", "codex") or (":" in value and not re.fullmatch(r"[\w./-]+", model)):
        raise argparse.ArgumentTypeError("expected claude[:model] or codex[:model]")
    return harness, model


def resume_id(value):
    if not RESUME_ID.fullmatch(value):
        raise argparse.ArgumentTypeError("expected a session or pane ID")
    return value


def saved_thread(pane):
    if not pane:
        return None
    record = recipe.read_json(os.path.join(recipe.STATE_DIR, f"codex-{pane}.json"))
    thread = record and record.get("thread")
    return thread if isinstance(thread, str) and RESUME_ID.fullmatch(thread) else None


def options(argv):
    parser = argparse.ArgumentParser(prog="peer-chat-pair.sh", allow_abbrev=False)
    for key in ("session", "window", "cwd", "topic"):
        parser.add_argument("--" + key, required=True)
    parser.add_argument("--left", type=agent, default="claude")
    parser.add_argument("--right", type=agent, default="codex")
    parser.add_argument("--left-resume", type=resume_id, metavar="SESSION")
    parser.add_argument("--right-resume-pane", type=resume_id, metavar="PANE")
    parser.add_argument("--top-level", action="store_true")
    args = parser.parse_args(argv)
    if args.left[0] != "claude" or args.right[0] != "codex":
        parser.error("the pair command needs a Claude lead and a Codex peer")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", args.topic):
        parser.error("expected a topic slug")
    if not Path(args.cwd).is_dir() or not args.window or args.window == "active":
        parser.error("supply the project's directory and a specific window")
    return args


def launch_line(args, side, pane, resume, harness, model=""):
    context = dict(AGTERM_ENABLED="1", AGTERM_WINDOW_ID=args.window, AGTERM_SESSION_ID=args.session,
                   AGTERM_PANE=side, AGTERM_PANE_ID=pane)
    if getattr(args, "topic", None):
        context["PEER_CHAT_SLUG"] = args.topic
    if getattr(args, "config_dir", None):
        key = "CLAUDE_CONFIG_DIR" if harness == "claude" else "CODEX_HOME"
        context[key] = str(Path(args.config_dir).resolve())
    if os.environ.get("AGTERM_SOCKET"):
        context["AGTERM_SOCKET"] = os.environ["AGTERM_SOCKET"]
    if side == "right" and harness == "codex":
        context["PEER_CHAT_NAME"] = " ".join(filter(None, (harness, model)))
    argv = [os.environ.get(f"PEER_CHAT_{harness.upper()}_COMMAND") or harness]
    if model:
        argv += ["--model", model]
    if harness == "codex":
        argv.append("--no-daemon")
        for key, value in context.items():
            argv += ["-c", f"shell_environment_policy.set.{key}={json.dumps(value)}"]
        if resume:
            argv += ["resume", resume]
        argv.append("Reply READY and wait for peer mail. Do not start any task.")
    else:
        plugin = os.environ.get("PEER_CHAT_PAIR_PLUGIN_DIR")
        if plugin:
            argv.extend(["--plugin-dir", plugin])
        if resume:
            argv.extend(["--resume", resume])
    return shlex.join(["env", "-u", "PEER_CHAT_NAME", *(f"{k}={v}" for k, v in context.items()), *argv])


def pane_id(node, side):
    return next((p.get("paneID") for p in node["surfaces"] if p.get("kind") == side), None)


def idle(node, side):
    key = "foreground" if side == "left" else "splitForeground"
    return bool(node.get(key + "Shell")) and not node.get(key)


def wait_for(probe, timeout, error):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        result = probe()
        if result:
            return result
        time.sleep(0.1)
    raise RuntimeError(error)


class Pair:
    def __init__(self, args):
        self.args = args
        self.started = False
        self.resume = {"left": args.left_resume, "right": saved_thread(args.right_resume_pane)}
        self.result = dict(state="error", session=args.session)
        for side in ("left", "right"):
            self.result[side] = dict(harness=getattr(args, side)[0], pane_id=None, registered=False, resumed=False)

    def node(self):
        tree = recipe.agtermctl("tree", "--json", "--window", self.args.window)
        node = recipe.find_node(tree, self.args.session)
        kind = "top-level session" if self.args.top_level else "companion"
        if (not node or not node.get("realized") or not node.get("backedByZmx")
                or node.get("remoteHost") or bool(node.get("parent")) == self.args.top_level):
            raise ValueError(f"expected a realized Live {kind} in the requested window")
        if not node.get("cwd") or Path(node["cwd"]).resolve() != Path(self.args.cwd).resolve():
            raise ValueError("the session's directory changed")
        for side in ("left", "right"):
            saved = self.result[side]["pane_id"]
            if saved and saved != pane_id(node, side):
                raise ValueError(f"the {side} pane changed")
        return node

    def control(self, *args):
        return recipe.agtermctl("session", *args, "--window", self.args.window,
                                "--target", self.args.session, "--json")

    def left_ready(self):
        node = self.node()
        left = pane_id(node, "left")
        if not left or len(node["surfaces"]) != 1 or node.get("hasSplit"):
            raise ValueError("expected a fresh session with one idle shell")
        self.result["left"]["pane_id"] = left
        return idle(node, "left")

    def split_ready(self):
        node = self.node()
        return pane_id(node, "right") if idle(node, "right") else None

    def resize(self):
        try:
            _, profile = read_profile(self.args.cwd)
            width, _ = peer_width(profile)
            self.control("resize", "--split-ratio", split_ratio(width))
        except (Failure, ValueError, OSError, RuntimeError, subprocess.SubprocessError) as error:
            print(f"peer-chat-pair: could not resize the split: {error}", file=sys.stderr)

    def launch(self, side):
        node = self.node()
        pane = self.result[side]["pane_id"]
        if not idle(node, side):
            raise ValueError(f"the {side} pane became busy")
        if side == "right" and Path(node.get("splitCwd") or node["cwd"]).resolve() != Path(self.args.cwd).resolve():
            raise ValueError("wrong split directory")
        command = launch_line(self.args, side, pane, self.resume[side], *getattr(self.args, side))
        self.control("restart", "--pane-id", pane, "--command", command)

    def read_registrations(self):
        self.node()
        mismatch = []
        for side, expected in self.resume.items():
            entry = self.result[side]
            pane = entry["pane_id"]
            actual = pane and registration(self.args.session, pane, entry["harness"])
            entry["registered"] = bool(actual) and (not expected or actual == expected)
            entry["resumed"] = bool(expected) and entry["registered"]
            if actual and not entry["registered"]:
                mismatch.append(side)
        return mismatch

    def ready(self):
        mismatch = self.read_registrations()
        if mismatch:
            raise RuntimeError(f"unexpected conversation registered on {', '.join(mismatch)}")
        return self.result["left"]["registered"] and self.result["right"]["registered"]

    def start(self):
        wait_for(self.left_ready, 10, "expected a fresh session with one idle shell")
        self.started = True
        self.control("split", "on")
        self.result["right"]["pane_id"] = wait_for(self.split_ready, 10, "split shell did not start")
        self.resize()
        self.launch("left")
        self.launch("right")
        wait_for(self.ready, 60, "registration timed out, check both agents' startup and hook prompts")
        self.result["state"] = "started"


def restore_options(argv):
    parser = argparse.ArgumentParser(prog="peer-chat-pair.sh restore", allow_abbrev=False)
    for option in ("session", "window", "pane-id", "conversation"):
        parser.add_argument("--" + option, type=resume_id, required=True)
    parser.add_argument("--harness", choices=("claude", "codex"), required=True)
    parser.add_argument("--cwd", required=True)
    parser.add_argument("--config-dir")
    return parser.parse_args(argv)


class Restore:
    def __init__(self, args):
        self.args = args
        self.started = False
        self.result = dict(state="refused", session=args.session, pane_id=args.pane_id,
                           harness=args.harness, conversation=args.conversation,
                           registered=False, transcript=None)
        prefix = "codex" if args.harness == "codex" else "conversation"
        self.record = Path(recipe.STATE_DIR) / f"{prefix}-{args.pane_id}.json"

    def shell(self):
        tree = recipe.agtermctl("tree", "--json", "--window", self.args.window)
        node = recipe.find_node(tree, self.args.session)
        if not node or node.get("remoteHost") or not node.get("realized"):
            raise ValueError("expected a realized local session in the requested window")
        target = next((p for p in node["surfaces"] if p.get("paneID") == self.args.pane_id), {})
        side = target.get("kind")
        if side not in ("left", "right") or not target.get("backedByZmx"):
            raise ValueError("expected a Live primary or split pane")
        if not idle(node, side):
            program = node.get("foreground" if side == "left" else "splitForeground")
            name = Path(program[0]).name if program else "unknown program"
            raise ValueError(f"expected a plain shell, found {name}")
        return side

    def fingerprint(self):
        try:
            info = self.record.stat()
            return info.st_ino, info.st_mtime_ns
        except FileNotFoundError:
            return None

    def transcript(self, record):
        args = self.args
        path = record.get("transcript")
        if path:
            file = Path(path.removesuffix(".zst"))
            if file.is_file():
                return str(file)
        codex = args.harness == "codex"
        key, default = ("CODEX_HOME", ".codex") if codex else ("CLAUDE_CONFIG_DIR", ".claude")
        root = Path(args.config_dir or os.getenv(key) or Path.home() / default)
        pattern = "sessions/*/*/*/rollout-*-" if codex else "projects/*/"
        found = list(root.glob(f"{pattern}{args.conversation}.jsonl"))
        return str(found[0]) if len(found) == 1 and found[0].is_file() else None

    def ready(self):
        args = self.args
        current = self.fingerprint()
        if not current or current == self.before:
            return False
        record = recipe.read_json(self.record)
        actual = registration(args.session, args.pane_id, args.harness)
        if not record or not actual or current != self.fingerprint():
            return False
        if actual != args.conversation:
            raise RuntimeError("unexpected conversation registered after restart")
        self.result.update(state="restored", registered=True, transcript=self.transcript(record))
        return True

    def start(self):
        args = self.args
        if args.window == "active" or args.session == "active":
            raise ValueError("supply a specific session and window")
        for folder in [args.cwd, args.config_dir]:
            if folder is not None and (not folder or not Path(folder).is_dir()):
                raise ValueError(f"missing directory: {folder}")
        cwd = shlex.quote(str(Path(args.cwd).resolve()))
        side = self.shell()
        line = launch_line(args, side, args.pane_id, args.conversation, args.harness)
        command = f"cd {cwd} && {line}"
        if len(command.encode()) > 4096 or re.search(r"[\x00-\x1f\x7f]", command):
            raise ValueError("restart needs a single command of at most 4096 bytes")
        self.before = self.fingerprint()
        self.started = True
        self.result["state"] = "error"
        recipe.agtermctl("session", "restart", "--pane-id", args.pane_id, "--command", command,
                         "--window", args.window, "--target", args.session, "--json")
        wait_for(self.ready, 60, "new registration not confirmed, check the pane before retrying")


def main(argv):
    if argv[:1] == ["restore"]:
        restore = Restore(restore_options(argv[1:]))
        try:
            restore.start()
        except (ValueError, OSError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
            print(json.dumps(dict(restore.result, error=str(error))))
            return 1 if restore.started else 2
        print(json.dumps(restore.result))
        return 0
    pair = Pair(options(argv))
    try:
        pair.start()
    except (ValueError, OSError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
        pair.result["error"] = str(error)
        if pair.started:
            try:
                pair.read_registrations()
            except (ValueError, OSError, KeyError, RuntimeError, subprocess.SubprocessError):
                for side in ("left", "right"):
                    pair.result[side].update(registered=False, resumed=False)
        print(json.dumps(pair.result))
        return 1 if pair.started else 2
    print(json.dumps(pair.result))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
