"""Use agterm's mailbox recipe and share one Claude reader with the optional hub CLI."""
from __future__ import annotations

import fcntl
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
LETTER = re.compile(r"\[cc ([0-9a-f]{4,16})\]")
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


def hub(*args):
    try:
        return recipe.run(["hub", *args], timeout=5)
    except (OSError, subprocess.TimeoutExpired, UnicodeError):
        return None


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

    def register(self, event):
        source = event.get("source", "startup")
        conversation = event["session_id"]
        with self.delivery() as previous:
            retry = previous.get("retry", 0) if previous.get("conversation") == conversation else 0
            recipe.write_json(self.record, dict(session=self.sid, conversation=conversation,
                                                pid=self.parent, retry=retry))
            if event.get("transcript_path"):
                hub("conversation", "--id", conversation, "--transcript", event["transcript_path"],
                    "--source", source)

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

    def letter(self, mid, reg):
        if reg.get("retry", 0) > time.time():
            return None
        result = hub("letter", mid, "--conversation", reg["conversation"])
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
                text = self.letter(match[1], reg) if match else render(message)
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


def claude_hook():
    sid = os.getenv("AGTERM_SESSION_ID")
    pane = os.getenv("AGTERM_PANE_ID")
    if not sid or not pane or os.getenv("CLAUDE_CODE_ENTRYPOINT") != "cli" or os.getenv("CLAUDE_JOB_DIR"):
        return 0
    event = recipe.hook_event()
    name = event.get("hook_event_name")
    if event.get("agent_id") or not event.get("session_id"):
        return 0
    reader = Reader(sid, pane)
    try:
        conversation = event["session_id"]
        if name == "PostToolUse":
            return reader.after_tool(conversation)
        if name == "Interrupt":
            return reader.interrupt(conversation)
        if name == "SessionStart":
            reader.register(event)
        if name in ("SessionStart", "Stop"):
            return reader.run(name, event.get("source", ""))
        if name == "UserPromptSubmit":
            reader.run(name, "")
        if name in ("UserPromptSubmit", "PreToolUse") or (
                name == "Notification" and event.get("notification_type") == "idle_prompt"):
            return reader.ensure_waiter(conversation)
    except (OSError, recipe.ChatError, KeyError, ValueError, subprocess.SubprocessError) as error:
        reader.log(str(error))
    return 0


def main():
    args = sys.argv[1:]
    if args == ["hook"]:
        args = ["claude-hook" if os.getenv("CLAUDE_CODE_ENTRYPOINT") == "cli" else "codex-hook"]
    # Codex startup launches a detached 'deliver' process. Use this adapter there too.
    recipe.__file__ = str(Path(__file__).with_name("mailbox-chat.py"))
    recipe.claude_hook = claude_hook
    return recipe.main(args)
