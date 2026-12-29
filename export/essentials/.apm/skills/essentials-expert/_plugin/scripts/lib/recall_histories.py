"""Reads histories in a process of its own. Started with `python -I`, so no code of the current directory can run."""

import pickle
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import recall_sources

    names, scope = pickle.load(sys.stdin.buffer)
    pickle.dump([recall_sources.load(name, scope) for name in names], sys.stdout.buffer)
