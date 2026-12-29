#!/usr/bin/env python3
import json
import os
import sys
import time
from pathlib import Path

args = sys.argv[1:]
root = Path(os.environ["HOME"])
scenario = os.getenv("SCENARIO")
model = args[args.index("--model") + 1]
record = dict(argv=args, cwd=os.getcwd(), brief=sys.stdin.read(),
              pane_vars=[key for key in os.environ if key.startswith("AGTERM_")],
              helper=os.getenv("ANTHROPIC_DEFAULT_HAIKU_MODEL"),
              active=os.getenv("EXPERT_ASK_ACTIVE"), config=os.getenv("CLAUDE_CONFIG_DIR"))
with (root / "calls").open("a") as calls:
    print(json.dumps(record), file=calls)
print("hidden advice", file=sys.stderr)


def emit(kind, **fields):
    print(json.dumps(dict(type=kind, **fields)), flush=True)


def astra():
    emit("thread.started")
    warning = ("Code Mode is unavailable because code-mode host is disabled. "
               "Code mode will fail closed; enable `features.code_mode_host` and install `codex-code-mode-host`.")
    if scenario == "other-warning":
        warning = "other warning"
    if scenario != "no-warning":
        emit("item.completed", item=dict(type="error", severity="warning", message=warning))
    if scenario == "duplicate":
        emit("item.completed", item=dict(type="error", severity="warning", message=warning))
    emit("turn.started")
    emit("item.completed", item=dict(type="agent_message", text="hidden advice", phase="commentary"))
    if scenario == "reroute":
        emit("item.completed", item=dict(type="error", message="model rerouted: other"))
    if scenario == "tool":
        emit("item.started", item=dict(type="command_execution"))
    if scenario == "mismatch":
        print("server reported model other while requested model was " + model, file=sys.stderr)
    if scenario != "no-final":
        emit("item.completed", item=dict(type="agent_message", text="answer", phase="final_answer"))
    if scenario == "failed":
        emit("turn.failed", error=dict(message="hidden advice"))
    emit("turn.completed", usage=dict(input_tokens=2, output_tokens=4))


def quota():
    if scenario in ("refusal", "partial"):
        reason = "refusal" if scenario == "refusal" else "tool_use"
        emit("assistant", message=dict(model=model, stop_reason=reason, content=[]))
    emit("result", subtype="success", is_error=True, terminal_reason="api_error",
         api_error_status={"absent": 404, "login": 401, "permission": 403}.get(scenario, 429), modelUsage={},
         usage=dict(output_tokens=0), result="hidden advice")
    sys.exit(1)


def claude():
    emit("system", subtype="init", model=model)
    if scenario in ("model_refusal_fallback", "model_refusal_no_fallback"):
        emit("system", subtype=scenario)
        quota()
    if scenario in ("progress", "progress-quota"):
        for kind in ("auth_status", "tool_progress", "tool_use_summary", "new_progress"):
            emit(kind, text="hidden advice")
    if scenario == "progress-quota":
        quota()
    if scenario in ("absent", "quota", "refusal", "partial", "login", "permission"):
        quota()
    emit("rate_limit_event", rate_limit_info=dict(status="allowed"))
    emit("assistant", message=dict(model=model, content=[dict(type="text", text="hidden advice")]))
    if scenario == "hold":
        (root / "started").write_text(str(os.getpid()))
        while not (root / "release").exists():
            time.sleep(0.02)
    entry = dict(provider="firstParty", canonicalModel=model, outputTokens=4)
    usage = {model: entry}
    if scenario == "malformed":
        usage[model] = None
    if scenario == "mixed":
        usage["other"] = dict(entry, canonicalModel="other")
    if scenario == "helper":
        usage["claude-haiku-5-5"] = dict(entry, canonicalModel="claude-haiku-5-5")
    if scenario == "wrong":
        entry["canonicalModel"] = "other"
    if scenario == "provider":
        entry["provider"] = "other"
    if scenario == "zero":
        entry["outputTokens"] = 0
    if scenario == "broken":
        print("{")
    if scenario == "truncated":
        return
    answer = "réponse" if scenario == "unicode" else "answer containing unavailable"
    emit("result", subtype="success", is_error=scenario == "error",
         safety_stops=int(scenario == "safety"), stop_reason="end_turn",
         terminal_reason="completed", modelUsage={} if scenario == "empty" else usage,
         usage=dict(input_tokens=2, output_tokens=4),
         result=" " if scenario == "blank" else answer)
    if scenario == "after":
        emit("tool_progress")


if model.startswith("gpt-"):
    astra()
else:
    claude()
if scenario == "exit":
    sys.exit(1)
