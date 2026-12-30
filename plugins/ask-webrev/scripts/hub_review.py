"""Register an already open webrev page without changing the terminal's wait or result."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

DOC_DATA = '<script type="application/json" id="doc-data">'


def register(page: Path, page_id: str, pane: str = "session") -> None:
    if not all(os.getenv(k) for k in ("AGTERM_SOCKET", "AGTERM_WINDOW_ID", "AGTERM_SESSION_ID", "AGTERM_PANE_ID")):
        return
    command = shutil.which("hub")
    if not command:
        return
    try:
        content = page.read_text(encoding="utf-8")
        data, _ = json.JSONDecoder().raw_decode(content, content.index(DOC_DATA) + len(DOC_DATA))
        title = data.get("title") or Path(data["path"]).name
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json") as cards:
            json.dump(data["agent_notes"], cards, ensure_ascii=False)
            cards.flush()
            result = subprocess.run([command, "page", "--html", str(page), "--cards", cards.name,
                                     "--overlay-page", page_id, "--overlay-pane", pane, "--title", title],
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, timeout=5)
        if result.returncode == 0:
            return
    except (OSError, ValueError, TypeError, KeyError, subprocess.TimeoutExpired):
        pass
    print("webrev: could not register this review, answer in its terminal", file=sys.stderr)
