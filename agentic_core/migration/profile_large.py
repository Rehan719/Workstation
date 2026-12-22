"""FAST PROFILING OF LARGE FILES IN ITS OWN ENVIRONMENT, THROUGH THE PROCESS (BM-27, W3128; merged round G60; P16.38).

An embedded analytical database (DuckDB) profiles a large STAGED file, read only, in its own hash-pinned worker
environment (locks/worker/duckdb.txt) behind ext_runner's subprocess boundary: never imported into the product's
process (the worker lock names the module duckdb, so ext_runner's finder refuses it) and never in the product's lock,
which stays byte-identical (clause 1). The adapter the environment runs is agentic_core/lab/workers/duckdb_worker.py.

IT READS STAGED FILES ONLY, AND NEVER WRITES A ZONE (clause 2). profile() takes a mandate's upload by its id and
profiles it only when, read now: the caller is the mandate's representative, a person, under a current mandate naming
"read"; the upload is in the raw zone (it passed the screens, or a person released it); its bytes are the bytes that
landed and were screened (sha256); it is one of PROFILE_KINDS. The worker is handed a COPY of those bytes in its own
fresh work folder (ext_runner's inputs) and a plain file name, never a path: the zones are not named to it, the
sandbox block denies it the data root, and it writes only in its own work folder, which is removed when it ends. The
answer is a profile by column (name, type, count, null share, distinct estimate) and never a value of a record.

A LEAD UNTIL A PERSON PROMOTES IT (clause 3), through the continual update process: lead_library_duckdb, its licence
(MIT, permissive, from memory: the Owner's search records it), an offline evaluation and a person's promotion
(capability.promote). profile() is refused before anything is started while WORKER_DUCKDB is off (a protected setting,
among contain.SWITCHES), the lock is pending or the lead is not promoted (service.worker_refusal, read at every call).

Nothing here calls a model, sets a switch, writes a zone, deletes anything or reaches the network."""
from __future__ import annotations

import hashlib
from typing import Any, Dict, Optional

from agentic_core.adapters import service as SV
from agentic_core.migration import mandate as M

WORKER = "duckdb"
PROFILE_KINDS = {".csv": "csv", ".tsv": "csv", ".jsonl": "json"}
INPUT = {"csv": "staged.csv", "json": "staged.jsonl"}
PROFILE_KEYS = ("column", "type", "count", "null_share", "distinct_estimate")


class Refused(ValueError):
    def __init__(self, why: str, status: int = 422):
        super().__init__(why)
        self.status = status


def staged_refusal(mandate_id: str, item_id: Any) -> Optional[str]:
    """Why this upload may not be profiled now, or None: staged (raw, screened or released), its screened bytes."""
    from agentic_core.migration import staging as ST
    it = ST._read(mandate_id)["items"].get(item_id) if isinstance(item_id, str) else None
    if not isinstance(it, dict):
        return "no such upload"
    if it.get("erased"):
        return "the upload is erased"
    if it.get("zone") != "raw":
        return "only a staged file (past the screens, or released by a person) is profiled"
    if it.get("verdict") != "pass" and not isinstance(it.get("release"), dict):
        return "the upload neither passed the screens nor was released by a person"
    if str(it.get("ext") or "").lower() not in PROFILE_KINDS:
        return f"only {', '.join(PROFILE_KINDS)} files are profiled"
    p = M.zone_path(mandate_id, "raw", "files", item_id, it["file"])
    if not p.is_file() or ST._sha256(p) != it.get("sha256"):
        return "the upload's bytes are not the bytes that landed and were screened (sha256)"
    return None


def profile(mandate_id: str, item_id: str, *, by: Any, seconds: float = 120.0) -> Dict[str, Any]:
    """One staged file's profile by column, from the tool's own environment."""
    from agentic_core.migration import staging as ST
    from agentic_core.migration.spec import person_refusal
    rec = M.current(mandate_id) if M.valid_id(mandate_id) else None
    if rec is None or not M.is_representative(by, rec):
        raise Refused("no such mandate", 404)
    why = person_refusal(by)
    if why:
        raise Refused(why, 403)
    chk = M.check(mandate_id, "read")
    if not chk["allowed"]:
        raise Refused(f"the mandate does not allow this now: {chk['why']}", 409)
    why = staged_refusal(mandate_id, item_id)
    if why:
        raise Refused(why, 409)
    why = SV.worker_refusal(SV.WORKERS[WORKER])
    if why:
        raise Refused(why, 403)
    it = ST._read(mandate_id)["items"][item_id]
    data = M.zone_path(mandate_id, "raw", "files", item_id, it["file"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != it.get("sha256"):
        raise Refused("the upload's bytes changed after the screens", 409)
    kind = PROFILE_KINDS[str(it["ext"]).lower()]
    name = INPUT[kind]
    from agentic_core.lab import ext_runner as X
    try:
        out = X.run(WORKER, {"op": "profile", "file": name, "kind": kind}, seconds=seconds, inputs={name: data})
    except X.Refused as e:
        raise Refused(str(e), 403) from None
    res = out.get("result") if isinstance(out, dict) else None
    cols = (res or {}).get("columns") if isinstance(res, dict) else None
    if out.get("outcome") == "answered" and (not isinstance(cols, list) or not all(
            isinstance(c, dict) and tuple(c) == PROFILE_KEYS for c in cols)):
        raise Refused("the worker's answer is not a profile by column", 502)
    return {"item": item_id, "outcome": out.get("outcome"), "columns": cols if out.get("outcome") == "answered"
            else None, "why": out.get("why"), "network": out.get("network"), "lock_status": out.get("lock_status")}
