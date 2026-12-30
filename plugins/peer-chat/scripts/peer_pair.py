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
    args = parser.parse_args(argv)
    if args.left[0] != "claude" or args.right[0] != "codex":
        parser.error("the pair command needs a Claude lead and a Codex peer")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", args.topic):
        parser.error("expected a topic slug")
    if not Path(args.cwd).is_dir() or not args.window or args.window == "active":
        parser.error("supply the project's directory and a specific window")
    return args


def launch_line(args, side, pane, resume):
    harness, model = getattr(args, side)
    context = dict(AGTERM_ENABLED="1", AGTERM_WINDOW_ID=args.window, AGTERM_SESSION_ID=args.session,
                   AGTERM_PANE=side, AGTERM_PANE_ID=pane, PEER_CHAT_SLUG=args.topic)
    if os.environ.get("AGTERM_SOCKET"):
        context["AGTERM_SOCKET"] = os.environ["AGTERM_SOCKET"]
    if side == "right":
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
        if not node or not node.get("parent") or not node.get("realized") or not node.get("backedByZmx"):
            raise ValueError("expected a realized Live companion in the requested window")
        if not node.get("cwd") or Path(node["cwd"]).resolve() != Path(self.args.cwd).resolve():
            raise ValueError("the companion's directory changed")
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
            raise ValueError("expected a fresh companion with one idle shell")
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
        command = launch_line(self.args, side, pane, self.resume[side])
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
        wait_for(self.left_ready, 10, "expected a fresh companion with one idle shell")
        self.started = True
        self.control("split", "on")
        self.result["right"]["pane_id"] = wait_for(self.split_ready, 10, "split shell did not start")
        self.resize()
        self.launch("left")
        self.launch("right")
        wait_for(self.ready, 60, "registration timed out, check both agents' startup and hook prompts")
        self.result["state"] = "started"


def main(argv):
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
