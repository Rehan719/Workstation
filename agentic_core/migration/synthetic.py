"""THE SYNTHETIC MARKER (W3129, BM-01; P16.2): a source is synthetic only when the fixture maker made it.

A request's own `synthetic: true` is never read. The fixture maker (make_source, run as
`python -m agentic_core.migration.synthetic make`, or called by a test) writes a marker file for a new source id,
signed by HMAC-SHA256 under a per-install key kept in the data root (data_path("migrations", ".marker_key"),
untracked, made on first use, 0600 where the system allows). is_synthetic() reads the marker at every call and checks
its signature. It guards against accidents (a real file named synthetic by a request), not against a determined
operator of the machine, who could sign a marker with the key on the disk: said plainly here and in the notes.

No route imports make_source (a guard reads every module under agentic_core): only this command and the tests make a
marker. Nothing here reads or writes a customer's record; a marker carries a source id, the instant and the
signature only."""
from __future__ import annotations

import datetime
import hashlib
import hmac
import json
import os
import re
import secrets
import sys
from typing import Any, Dict, Optional

SOURCE_ID = re.compile(r"^syn-[0-9a-f]{16}\Z")
KEY_FILE = ".marker_key"


def _dir():
    from agentic_core.migration import mandate
    return mandate.root() / "synthetic"


def _key() -> bytes:
    """This install's marker key (made once, kept in the data root, never in the repository)."""
    from agentic_core.config import store_lock
    from agentic_core.migration import mandate
    p = mandate.root() / KEY_FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        if not p.exists():
            fd = os.open(str(p), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", encoding="ascii") as f:
                f.write(secrets.token_hex(32))
        raw = p.read_text(encoding="ascii").strip()
    if not re.fullmatch(r"[0-9a-f]{64}", raw):
        raise ValueError("the marker key is not 64 hex characters; no source is read as synthetic")
    return bytes.fromhex(raw)


def _sign(source_id: str, made_at: str) -> str:
    return hmac.new(_key(), f"{source_id}|{made_at}".encode("utf-8"), hashlib.sha256).hexdigest()


def make_source(kind: str = "file", note: str = "made-up records for a test") -> Dict[str, Any]:
    """THE FIXTURE MAKER: a new synthetic source id and its signed marker. Returns {source_id, kind, made_at}."""
    sid = "syn-" + secrets.token_hex(8)
    made_at = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rec = {"source_id": sid, "kind": str(kind)[:40], "note": str(note)[:120], "made_at": made_at,
           "made_by": "the fixture maker (agentic_core.migration.synthetic)", "signature": _sign(sid, made_at)}
    from agentic_core.config import atomic_write_json
    d = _dir()
    d.mkdir(parents=True, exist_ok=True)
    atomic_write_json(d / f"{sid}.json", rec)
    return {"source_id": sid, "kind": rec["kind"], "made_at": made_at}


def is_synthetic(source_id: Any) -> bool:
    """Whether this install's fixture maker made this source: its id checked before any path join, its marker read
    now and its signature checked. Anything else (no marker, a marker not signed by this install's key) is not."""
    if not isinstance(source_id, str) or not SOURCE_ID.match(source_id):
        return False
    p = _dir() / f"{source_id}.json"
    try:
        rec = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None
        if not isinstance(rec, dict) or rec.get("source_id") != source_id:
            return False
        return hmac.compare_digest(str(rec.get("signature") or ""), _sign(source_id, str(rec.get("made_at") or "")))
    except (OSError, ValueError):
        return False


def main(argv: Optional[list] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] != ["make"]:
        print("usage: python -m agentic_core.migration.synthetic make [kind]")
        return 2
    print(json.dumps(make_source(args[1] if len(args) > 1 else "file")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
