"""Use agterm's mailbox recipe and share one Claude reader with the optional hub CLI."""
from __future__ import annotations

import fcntl
import functools
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from contextlib import contextmanager


def load_recipe():
    here = Path(__file__).resolve().parent
    source = here / "vendor/mailbox-chat.py"
    if not source.exists():
        source = here / "peer-mailbox-engine.py"
    spec = importlib.util.spec_from_file_location("mailbox_recipe", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


recipe = load_recipe()
VERSION = "0.28.1"
LETTER = re.compile(r"\[cc ([0-9a-f]{4,16})\]")
TAG = re.compile(r"\[hub feed ([1-9][0-9]*) for ([A-Za-z0-9][A-Za-z0-9._-]{0,127})\]")
AUTOMATIC = ("[hub ", "Chat from ", "[agterm mailbox", "<task-notification", "/reload-plugins")
# The recipe passes labelled mail through unchanged, including on its Codex queue path.
original_render = recipe.render


def from_peer(message):
    # The Codex courier runs outside the reader's shell. Use the bus addresses in both paths.
    session, _, pane = (message.get("to") or "").partition(":")
    sender = message.get("from") or ""
    if not session or not pane or not sender.startswith(session + ":"):
        return False
    try:
        return sender == f"{session}:{recipe.other_pane(session, pane)}"
    except (recipe.ChatError, OSError, ValueError, subprocess.SubprocessError):
        return False


def render(message):
    body = message.get("body", "")
    if not body.startswith(("Chat from ", recipe.LABEL)):
        return original_render(message)
    if from_peer(message):
        return body
    sender = message.get("from") or "outside agterm"
    return f"[agterm mailbox, not a peer chat message] from {sender}:\n{body.rstrip()}"


recipe.render = render


def addressed_text(message, conversation):
    body = message["body"]
    if message.get("from") or not body.startswith("[hub feed "):
        return render(message)
    header, _, text = body.partition("\n")
    tag = TAG.fullmatch(header)
    if not tag or tag[2] != conversation or not text:
        return ""
    return f"[hub feed {tag[1]}]\n{text}"


class Courier(recipe.Courier):
    def __init__(self, sid, pane, transcript=None):
        super().__init__(sid, pane)
        self.transcript = transcript

    def register(self, thread, pid):
        recipe.write_json(self.path, dict(session=self.sid, thread=thread, pid=pid,
                                          hook=VERSION, transcript=self.transcript))

    def drain(self, reg, codex):
        identity = f"{self.sid}:{self.pane}"
        delivered = 0
        while True:
            reply = recipe.agtermctl("msg", "read", "--json", "--as", identity)
            messages = (reply.get("result") or {}).get("messages") or []
            if not messages:
                return delivered
            for message in messages:
                delivered += self.queue(reg, codex, message)
                recipe.agtermctl("msg", "ack", "--as", identity, message["id"])

    def queue(self, reg, codex, message):
        if not recipe.pid_alive(reg.get("pid")):
            raise recipe.ChatError("Codex exited before delivery")
        if not message.get("from") and message["body"].startswith("[hub feed "):
            reg = self.registration()
            if not reg:
                return 0
        text = addressed_text(message, reg["thread"])
        if not text:
            return 0
        result = recipe.run([codex, "queue", "--thread", reg["thread"], "--message", text], timeout=60)
        if result.returncode:
            raise recipe.ChatError(f"codex queue failed: {(result.stderr or result.stdout).strip()}")
        return 1


recipe.Courier = Courier


def hub(*args):
    try:
        return recipe.run(["hub", *args], timeout=5)
    except (OSError, subprocess.TimeoutExpired, UnicodeError):
        return None


def with_option(args, option, *values):
    result = hub(*args, option, *values)
    if result and result.returncode == 2 and (result.stderr or "").strip() == f"Unknown option {option}.":
        return hub(*args)
    return result


def full_script(conversation):
    if os.environ.get("PEER_CHAT_NAME") or not re.fullmatch(r"[0-9A-Za-z-]{8,64}", conversation):
        return None
    home = Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state")
    record = recipe.read_json(home / "autopilot" / conversation / "reader.json")
    if not record or record.get("pid") != os.getppid():
        return None
    if record.get("session") != os.getenv("AGTERM_SESSION_ID") or record.get("pane") != os.getenv("AGTERM_PANE_ID"):
        return None
    path = Path(record.get("script") or "").resolve()
    if path.parts[-2:] != ("scripts", "autopilot.py") or not path.is_file():
        return None
    # The registration may identify a loaded copy, but cannot select arbitrary code to run.
    config = Path(os.getenv("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    cache = (config / "plugins/cache/cc-millz/autopilot").resolve()
    sibling = Path(__file__).resolve().parents[2] / "autopilot"
    if path.parents[2] == cache or path.parents[1] == sibling:
        return path
    return None


def start_full(conversation, text):
    match = re.match(r"\[hub autopilot ([0-9a-zA-Z_-]{1,256})\]", text)
    script = full_script(conversation)
    if not match or not script:
        return None
    env = dict(os.environ, CLAUDE_CODE_SESSION_ID=conversation)
    try:
        result = recipe.run(["/usr/bin/python3", str(script), "hub-start"], timeout=12,
                            stdin=match[1], env=env)
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None
    return result.stdout if result.returncode == 0 else None


def registration(session, pane, harness):
    if harness == "codex":
        reg = recipe.Courier(session, pane).registration()
        return reg and reg["thread"]
    if harness == "claude":
        reg = recipe.read_json(recipe.state_path(f"conversation-{pane}.json"))
        if reg and reg["session"] == session and recipe.pid_alive(reg["pid"]):
            return reg["conversation"]
    return None


def post(session, pane, body):
    if len(body.encode()) > recipe.BODY_LIMIT:
        raise ValueError("mail exceeds 64 KiB, put the long part in a file")
    address = f"{session}:{pane}"
    reply = recipe.agtermctl("msg", "send", "--stdin", "--to", address, "--json", stdin=body)
    result = reply.get("result", {})
    if result.get("delivered") != [address]:
        raise RuntimeError(f"agterm did not confirm delivery to {address}")
    return result.get("messageID")


class Reader(recipe.Waiter):
    def __init__(self, session, pane):
        super().__init__(session, pane)
        self.record = recipe.state_path(f"conversation-{pane}.json")

    @contextmanager
    def delivery(self):
        # The recipe's waiter lock spans the idle wait. Tool hooks only lock the handoff.
        with open(self.record + ".lock", "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield recipe.read_json(self.record) or {}

    def register(self, event, rejoin=False):
        conversation = event["session_id"]
        with self.delivery() as previous:
            same = self.current(previous, conversation)
            if (rejoin and event.get("hook_event_name") in ("Stop", "Notification")
                    and self.current(previous) and previous.get("hook") == VERSION and not same):
                return None
            if rejoin and same and previous.get("hook") == VERSION and previous.get("confirmed"):
                return True
            transcript = event.get("transcript_path") or (previous.get("transcript") if same else None)
            source = "rejoin" if rejoin else event.get("source", "startup")
            reg = dict(session=self.sid, conversation=conversation, pid=self.parent, hook=VERSION,
                       transcript=transcript, retry=previous.get("retry", 0) if same else 0)
            recipe.write_json(self.record, reg)
            if not transcript:
                return False
            result = with_option(["conversation", "--id", conversation, "--transcript", transcript,
                                  "--source", source], "--hook", VERSION)
            if not result or result.returncode:
                return False
            recipe.write_json(self.record, dict(reg, confirmed=True))
            return True

    def prompt(self, event):
        self.mark_busy()
        if not self.register(event, rejoin=True):
            return 0
        prompt = (event.get("prompt") or "").lstrip()
        if not prompt or prompt.startswith(AUTOMATIC):
            return 0
        result = hub("brief", "--conversation", event["session_id"])
        if result and result.returncode == 0 and result.stdout.strip():
            print(json.dumps({"hookSpecificOutput": {
                "hookEventName": "UserPromptSubmit", "additionalContext": result.stdout,
            }}), flush=True)
        return 0

    def current(self, reg, conversation=None):
        return (reg.get("session") == self.sid and reg.get("pid") == self.parent
                and (conversation is None or reg.get("conversation") == conversation))

    def interrupt(self, conversation):
        # Interrupt ignores asyncRewake. Only the waiter may output or acknowledge mail.
        with self.delivery() as reg:
            if self.current(reg, conversation):
                recipe.remove(self.busy_path)
        return 0

    def ensure_waiter(self, conversation):
        if not self.current(recipe.read_json(self.record) or {}, conversation):
            return 0
        waiter = recipe.read_json(self.waiter_path) or {}
        if waiter.get("parent") == self.parent and recipe.pid_alive(waiter.get("pid")):
            return 0
        # A mail wake consumed the previous waiter. The recipe lock still decides who listens.
        return self.serve()

    def letter(self, mid, reg, during_turn):
        if reg.get("retry", 0) > time.time():
            return None
        args = ["letter", mid, "--conversation", reg["conversation"]]
        result = with_option(args, "--during-turn") if during_turn else hub(*args)
        if result and result.returncode == 3:
            return ""
        if result and result.returncode == 0 and result.stdout.strip():
            if not result.stdout.startswith("[hub autopilot "):
                return result.stdout
            task = start_full(reg["conversation"], result.stdout)
            if not task:
                self.log("Full could not start, check the lead's autopilot plugin and the hub")
            return task or ""
        if not result or result.returncode != 4:
            self.log(f"letter {mid} unavailable, retry in 10s")
        reg["retry"] = time.time() + 10
        recipe.write_json(self.record, reg)
        return None

    def deliver_one(self, messages, conversation=None):
        with self.delivery() as reg:
            if not self.current(reg, conversation):
                return False
            if conversation is None and self.busy():
                return False
            for message in messages:
                match = None if message.get("from") else LETTER.fullmatch(message["body"])
                if conversation is not None and not match:
                    continue
                text = (self.letter(match[1], reg, conversation is not None) if match
                        else addressed_text(message, reg["conversation"]))
                if text is None:
                    continue
                if text:
                    self.output(text, conversation)
                self.ack([message])
                if text:
                    return True
            return False

    def output(self, text, conversation):
        if conversation is not None:
            print(json.dumps({"hookSpecificOutput": {
                "hookEventName": "PostToolUse", "additionalContext": text,
            }}), flush=True)
        else:
            sys.stderr.write(text)
            sys.stderr.flush()
            self.mark_busy()

    def loop(self):
        recipe.write_json(self.waiter_path, dict(pid=os.getpid(), parent=self.parent, hook=VERSION))
        retry = 0
        while self.alive():
            try:
                messages = self.peek()
                retry = 0
                if not messages or not self.alive():
                    continue
                if self.deliver_one(messages):
                    return recipe.WAKE
                self.pause(self.BUSY_POLL_SECONDS)
            except recipe.ChatError as error:
                self.log(str(error))
                retry = min(retry * 2 or self.RETRY_SECONDS, self.RETRY_MAX_SECONDS)
                self.pause(retry)
        return 0

    def after_tool(self, conversation):
        reply = recipe.agtermctl("msg", "read", "--as", self.identity(), "--json")
        self.deliver_one(reply["result"]["messages"], conversation)
        return 0


def runs_in_claude():
    """A `codex exec` started by Claude inherits CLAUDE_CODE_ENTRYPOINT, so the process decides."""
    if os.getenv("CLAUDE_CODE_ENTRYPOINT") != "cli":
        return False
    try:
        return recipe.find_codex_pid(os.getppid()) is None
    except (OSError, recipe.ChatError, subprocess.SubprocessError):
        return True


def claude_hook(brief=False):
    sid = os.getenv("AGTERM_SESSION_ID")
    pane = os.getenv("AGTERM_PANE_ID")
    if not sid or not pane or os.getenv("CLAUDE_JOB_DIR") or not runs_in_claude():
        return 0
    event = recipe.hook_event()
    name = event.get("hook_event_name")
    if event.get("agent_id") or not event.get("session_id"):
        return 0
    reader = Reader(sid, pane)
    try:
        conversation = event["session_id"]
        if brief:
            return reader.prompt(event) if name == "UserPromptSubmit" else 0
        if name == "PostToolUse":
            return reader.after_tool(conversation)
        if name == "Interrupt":
            return reader.interrupt(conversation)
        if name == "SessionStart":
            reader.register(event)
            return reader.run(name, event.get("source", ""))
        if name == "UserPromptSubmit":
            reader.run(name, "")
        idle = name == "Notification" and event.get("notification_type") == "idle_prompt"
        if name in ("UserPromptSubmit", "Stop") or idle:
            if reader.register(event, rejoin=True) is None:
                return 0
        if name == "Stop":
            return reader.run(name, "")
        if name in ("UserPromptSubmit", "PreToolUse") or idle:
            return reader.ensure_waiter(conversation)
    except (OSError, recipe.ChatError, KeyError, ValueError, subprocess.SubprocessError) as error:
        reader.log(str(error))
    return 0


def main():
    args = sys.argv[1:]
    if args == ["claude-brief"]:
        return claude_hook(brief=True)
    if args == ["hook"]:
        args = ["claude-hook" if runs_in_claude() else "codex-hook"]
    # Codex startup launches a detached 'deliver' process. Use this adapter there too.
    recipe.__file__ = str(Path(__file__).with_name("mailbox-chat.py"))
    recipe.claude_hook = claude_hook
    if args != ["codex-hook"]:
        return recipe.main(args)
    # Both the recipe's startup checks and our registration need the single stdin event.
    read = recipe.hook_event
    event = read()
    recipe.hook_event = lambda: event
    recipe.Courier = functools.partial(Courier, transcript=event.get("transcript_path"))
    try:
        return recipe.main(args)
    finally:
        recipe.hook_event = read
        recipe.Courier = Courier
