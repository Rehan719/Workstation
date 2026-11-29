"""WHAT A LAW FETCH LEAVES BEHIND: A ROW SAYING WHAT WAS READ, AND WHEN (plan item P5.20, clause 1; W1807).

The Owner's ruling of 2026-10-13: "nothing fetched is stored beyond the request except a row saying what was read
and when". This is that row, and the only thing the guidance and judgment readers keep: the kind of thing read, the
publisher's address it was read at, and the time. Never the text, never a part of it, never who asked or why. A
person's question is never here: only the address of the passage fetched.
"""
import json
import time
from pathlib import Path
from typing import Any, Dict, List

KINDS = ("guidance", "judgment")
KEPT = ("kind", "address", "read_at")
SAID = ("a row saying what was read and when (the kind, the publisher's address and the time) is kept; nothing of "
        "the text is kept, and nothing of who asked")


def _file() -> Path:
    from agentic_core.config import data_path
    return Path(data_path("law_reads", "reads.jsonl"))


def record(kind: str, address: str) -> Dict[str, Any]:
    """Keep one row: what was read and when. Nothing else is written."""
    if kind not in KINDS:
        raise ValueError(f"a read row is one of {list(KINDS)}")
    row = {"kind": kind, "address": str(address)[:400], "read_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    path = _file()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row


def rows(limit: int = 200) -> List[Dict[str, Any]]:
    """The rows kept, newest last (read for the guard and the Owner; no route lists them)."""
    try:
        lines = _file().read_text(encoding="utf-8").splitlines()[-max(1, int(limit)):]
    except OSError:
        return []
    return [json.loads(x) for x in lines if x.strip()]
