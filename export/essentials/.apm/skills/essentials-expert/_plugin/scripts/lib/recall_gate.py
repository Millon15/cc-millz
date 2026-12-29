"""Decides which reader got which batch, whether every line reached it, and whether it finished."""

from __future__ import annotations

import dataclasses
import json
import os
import re
import subprocess
import sys
from pathlib import Path

GATE = Path(__file__).resolve().parent / "sl_retro.py"
MARKER = re.compile(r"^\s*RECALL-ASSIGNMENT (\S+)\s*$", re.M)
USAGE_LIMIT = re.compile(r"hit your .*limit|usage limit|limit reached", re.I)
CLOCK_SLACK_SECONDS = 5


@dataclasses.dataclass(frozen=True)
class Attempt:
    transcript: Path
    result: dict | None
    state: str  # "finished", "limit" or "stopped"
    over: bool  # nothing can still write to this transcript


def attempts(parent: str, workflow: str | None) -> dict[str, list[Attempt]]:
    """Every reader of this session, by the marker in the task that Claude Code itself recorded."""
    found: dict[str, list[Attempt]] = {}
    for transcript in _transcripts(parent, workflow):
        rows = _rows(transcript)
        marker = _assigned_marker(rows)
        if marker:
            found.setdefault(marker, []).append(_attempt(transcript, rows))
    return found


def delivered(attempt: Attempt, manifest: Path) -> bool:
    """True when the reader's own Read results hold every line of the batch. Proves delivery, not understanding."""
    command = [sys.executable, str(GATE), "coverage", "--manifest", str(manifest), "--transcript", str(attempt.transcript)]
    return subprocess.run(command, capture_output=True).returncode == 0


def workflow_over(parent: str, workflow: str) -> bool:
    """Claude Code writes a record when a workflow ends. A record older than the last write belongs to an earlier start."""
    ended = [p.stat().st_mtime for p in _config().glob(f"projects/*/{parent}/workflows/{workflow}.json")]
    writes = [p.stat().st_mtime for p in _config().glob(f"projects/*/{parent}/subagents/workflows/{workflow}/*.jsonl")]
    return bool(ended) and max(ended) + CLOCK_SLACK_SECONDS >= max(writes, default=0)


def _config() -> Path:
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def _transcripts(parent: str, workflow: str | None) -> list[Path]:
    config = _config()
    base = f"projects/*/{parent}/subagents"
    pattern = f"{base}/workflows/{workflow or '*'}/agent-*.jsonl"
    plain = [] if workflow else config.glob(f"{base}/agent-*.jsonl")
    return sorted([*config.glob(pattern), *plain])


def _rows(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8", errors="replace") as lines:
        for line in lines:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict):
                rows.append(row)
    return rows


def _assigned_marker(rows: list[dict]) -> str | None:
    """Only the task counts: a marker quoted inside a file the reader opened comes after its first answer."""
    markers = set()
    for row in rows:
        if row.get("type") == "assistant":
            break
        if row.get("type") == "user":
            markers.update(MARKER.findall(_text(row)))
    return markers.pop() if len(markers) == 1 else None


def _attempt(transcript: Path, rows: list[dict]) -> Attempt:
    in_workflow = transcript.parent.parent.name == "workflows"
    result = _journal_result(transcript) if in_workflow else _final_json(rows)
    if isinstance(result, dict):
        return Attempt(transcript, result, "finished", True)
    errors = [_text(r) for r in rows if r.get("isApiErrorMessage")]
    state = "limit" if errors and USAGE_LIMIT.search(errors[-1]) else "stopped"
    return Attempt(transcript, None, state, _in_ended_workflow(transcript) if in_workflow else _ended_turn(rows, errors))


def _in_ended_workflow(transcript: Path) -> bool:
    folder = transcript.parent
    return workflow_over(folder.parents[2].name, folder.name)


def _ended_turn(rows: list[dict], errors: list[str]) -> bool:
    answers = [r for r in rows if r.get("type") == "assistant"]
    return bool(errors) or bool(answers and (answers[-1].get("message") or {}).get("stop_reason") == "end_turn")


def _journal_result(transcript: Path) -> dict | None:
    journal = transcript.with_name("journal.jsonl")
    agent = transcript.stem.removeprefix("agent-")
    rows = _rows(journal) if journal.is_file() else []
    results = [r.get("result") for r in rows if r.get("type") == "result" and r.get("agentId") == agent]
    return results[-1] if results else None


def _final_json(rows: list[dict]) -> dict | None:
    answers = [r for r in rows if r.get("type") == "assistant"]
    if not answers or (answers[-1].get("message") or {}).get("stop_reason") != "end_turn":
        return None
    text = _text(answers[-1])
    try:
        return json.loads(text[text.index("{") : text.rindex("}") + 1])
    except ValueError:
        return None


def _text(row: dict) -> str:
    content = (row.get("message") or {}).get("content")
    if isinstance(content, str):
        return content
    blocks = content if isinstance(content, list) else []
    return "\n".join(str(b.get("text", "")) for b in blocks if isinstance(b, dict) and b.get("type") == "text")
