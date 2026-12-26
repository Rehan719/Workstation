"""G99 (FU-3056, beside P17.12; W3446) - WHAT ENDED IN THE ONE LEDGER STAYS ENDED: the append-only record beside
mcp/grants.json.

THE DEFECT IT CLOSES. interop/revocations.py (G94) keeps a protocol peer's and its keys' revocation whatever is put over
the ledger. The same ledger holds MCP grants, protocol delegations, agreements, access grants, scoped stops and a peer's
suspended or degraded state, each ended only by a mark on its own record: an older copy of the file put back, or a mark
edited out, brought a revoked grant back, lifted a stop or un-suspended a peer.

THE RECORD: mcp/grants.ends.jsonl, beside the ledger (path(ledger)), one JSON line per act, only ever appended to and
fsync'd BEFORE the ledger says it: {n, kind, id, act, scope, at, prev, h}, chained as revocations.py's is (h the sha256
of the line's other fields, prev the line before it). The acts:
  ended    a record of any kind but a peer carries revoked_at;
  stopped  a stop was made (scope is its own words: all, peer:<id>, protocol:<NAME> or entity:<id>);
  lifted   the Owner lifted it (interop/stop.lift, the one caller that says so);
  held     a peer became suspended or degraded (scope names which);
  freed    a person's move, made by code through interop/peers._mutate, took it out of that state.

HOW IT IS USED. load(p) is the ledger read with the record laid over it: an ended record is revoked, a stop with no
`lifted` line stands (put back when its record is gone, its mark cleared when the ledger alone says it was lifted), a
held peer has its held state. save(p, rows) appends what the rows say and the record does not, then writes the ledger.
Every reader goes through mcp/grants.read() and every writer through load and save, under the ledger's own lock. save
takes a lift or a peer's way out of a held state only for the one id its caller names (lifting=, moving=); any other
such difference is an edit, and is put back. A mark made before this round is written down at the ledger's next write.

FAIL CLOSED. A record that is not whole raises StoreUnavailable: nothing is granted, delegated or admitted, and
stop.py reads as stopped, until the Owner repairs it. No restore puts an older copy back (ops/snapshots.py
NEVER_RESTORED).

BOTH FILES PUT BACK TOGETHER, or both cut (G149, FU-3074): the chain has no secret in it, so its length and last hash are
witnessed off the data disk (interop/witness.py): in the running process's memory always, and in a folder on another disk
when the operator names one. WHAT IT DOES NOT HOLD, said plainly: with no such folder, a rollback made while the platform
was stopped is not seen. A delegation's one use (used_at) is not here.

It holds ids, kinds, a stop's scope and instants: no person, account, label, address or key. Nothing here listens,
connects, approves or reaches a model."""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import pathlib
from typing import Any, Dict, List, Optional

SUFFIX = ".ends.jsonl"                             # beside the ledger: mcp/grants.ends.jsonl
FIELDS = ("n", "kind", "id", "act", "scope", "at", "prev", "h")
ACTS = ("ended", "stopped", "lifted", "held", "freed")
HELD = ("suspended", "degraded")
FIRST = "0" * 64
PUT_BACK = "kept by the append-only record of stops"


def path(ledger: Any) -> pathlib.Path:
    p = pathlib.Path(ledger)
    return p.with_name(p.stem + SUFFIX)


def _kinds():
    from agentic_core.mcp import grants
    return grants.KIND_PEER, grants.KIND_STOP


def _broken(why: str):
    from agentic_core.config import StoreUnavailable
    return StoreUnavailable("grants" + SUFFIX, f"{why}; nothing in the ledger is current until it is repaired")


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _hash(row: Dict[str, Any]) -> str:
    raw = json.dumps({k: row[k] for k in FIELDS if k != "h"}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def lines(ledger: Any) -> List[Dict[str, Any]]:
    """Every line, the chain checked ([] when there is no record), held to what was last read of them (G149, FU-3074:
    interop/witness.py). StoreUnavailable when it is not whole, or is older than its witness."""
    from agentic_core.interop import witness
    try:
        return witness.chained(path(ledger), lambda: _lines(ledger))
    except witness.Broken as e:
        raise _broken(str(e)) from None


def _lines(ledger: Any) -> List[Dict[str, Any]]:
    p = path(ledger)
    if not os.path.lexists(p):
        return []
    if p.is_symlink() or not p.is_file():
        raise _broken("it is not a plain file")
    try:
        raw = p.read_bytes()
    except OSError:
        raise _broken("it could not be read") from None
    if not raw:                                      # review 1: it is only ever made with its first line in it
        raise _broken("it is empty")
    if not raw.endswith(b"\n"):
        raise _broken("its last line is unfinished")
    out: List[Dict[str, Any]] = []
    prev = FIRST
    for i, line in enumerate(raw[:-1].split(b"\n"), 1):
        try:
            r = json.loads(line.decode("utf-8"))
        except ValueError:
            raise _broken(f"line {i} is not read") from None
        if not isinstance(r, dict) or set(r) != set(FIELDS) or r["n"] != i or r["prev"] != prev \
                or r["act"] not in ACTS or not all(isinstance(r[k], str) for k in ("kind", "id", "at")) \
                or not (r["scope"] is None or isinstance(r["scope"], str)) or r["h"] != _hash(r):
            raise _broken(f"line {i} breaks the chain")
        prev = r["h"]
        out.append(r)
    return out


class _Marks:
    """What the record says now: the ended ids, the stops standing and lifted, and each held peer's state."""

    def __init__(self, got: List[Dict[str, Any]]) -> None:
        self.ended: Dict[str, str] = {}
        self.stops: Dict[str, Dict[str, Any]] = {}
        self.lifted: set = set()
        self.held: Dict[str, str] = {}
        for r in got:
            if r["act"] == "ended":
                self.ended.setdefault(r["id"], r["at"])
            elif r["act"] == "stopped":
                self.stops.setdefault(r["id"], r)
            elif r["act"] == "lifted":
                self.lifted.add(r["id"])
            elif r["act"] == "held":
                self.held[r["id"]] = str(r["scope"])
            else:
                self.held.pop(r["id"], None)


def _lay(rows: List[Any], m: _Marks, lifting: Optional[str] = None, moving: Optional[str] = None) -> List[Any]:
    """The rows with the record's marks on them (in place); a standing stop whose record is gone is appended."""
    peer_kind, stop_kind = _kinds()
    seen = set()
    for r in rows:
        if not isinstance(r, dict):
            continue
        kind, rid = str(r.get("kind")), str(r.get("id"))
        if kind == stop_kind:
            seen.add(rid)
            if r.get("lifted_at") and rid in m.stops and rid not in m.lifted and rid != lifting:
                r["lifted_at"], r["lifted_by"] = None, None
            #  what a stop reaches is the record's to say too: a scope narrowed in the ledger is put back
            if rid in m.stops and r.get("scope") != m.stops[rid]["scope"]:
                r.update(_scope(m.stops[rid]["scope"]))
        elif kind == peer_kind:
            if rid in m.held and r.get("state") != m.held[rid] and rid != moving:
                r["state"] = m.held[rid]
        elif not r.get("revoked_at") and rid in m.ended:
            r["revoked_at"] = m.ended[rid]
    for rid, s in m.stops.items():
        if rid not in seen and rid not in m.lifted:
            rows.append({"id": rid, "kind": stop_kind, **_scope(s["scope"]), "made_at": s["at"], "made_by": PUT_BACK,
                         "why": PUT_BACK, "lifted_at": None, "lifted_by": None})
    return rows


def _scope(scope: Any) -> Dict[str, Any]:
    from agentic_core.interop import stop
    sc = stop.parse(scope)
    return {"scope": scope, "kind_of_scope": sc["kind"], "value": sc["value"]}


def overlay(ledger: Any, rows: List[Any]) -> List[Any]:
    """The ledger's rows with the record laid over them (in place); StoreUnavailable when the record is not whole."""
    return _lay(rows, _Marks(lines(ledger)))


def load(ledger: Any) -> List[Any]:
    """The ledger read whole for a writer (under its lock), the record laid over it."""
    from agentic_core.config import read_json_strict
    return overlay(ledger, read_json_strict(ledger, list, expect=list))


def _missing(rows: List[Any], m: _Marks, lifting: Optional[str], moving: Optional[str]) -> List[Dict[str, Any]]:
    peer_kind, stop_kind = _kinds()
    out: List[Dict[str, Any]] = []

    def add(kind: str, rid: str, act: str, at: Any, scope: Optional[str] = None) -> None:
        out.append({"kind": kind, "id": rid, "act": act, "scope": scope, "at": str(at or _now())})
    for r in rows:
        if not isinstance(r, dict):
            continue
        kind, rid = str(r.get("kind")), str(r.get("id"))
        if kind == stop_kind:
            try:
                _scope(r.get("scope"))
            except ValueError:                           # no scope at all: stop.py reads it as it stands
                continue
            if rid not in m.stops:
                add(kind, rid, "stopped", r.get("made_at"), str(r.get("scope")))
            #  a stop never recorded as standing whose lift the ledger already holds was lifted before this round
            if r.get("lifted_at") and rid not in m.lifted and (rid == lifting or rid not in m.stops):
                add(kind, rid, "lifted", r["lifted_at"])
        elif kind == peer_kind:
            state = r.get("state")
            if state in HELD and m.held.get(rid) != state:
                add(kind, rid, "held", None, state)
            elif state not in HELD and rid in m.held and rid == moving:
                add(kind, rid, "freed", None)
        elif r.get("revoked_at") and rid not in m.ended:
            add(kind, rid, "ended", r["revoked_at"])
    return out


def keep(ledger: Any, rows: List[Any], *, lifting: Optional[str] = None, moving: Optional[str] = None) -> int:
    """Append what the rows say ended, stopped, lifted, held or freed that the record does not hold yet, and put back
    what only an edit says. How many lines were appended; StoreUnavailable when the record is not whole."""
    got = lines(ledger)
    m = _Marks(got)
    _lay(rows, m, lifting, moving)
    new = _missing(rows, m, lifting, moving)
    if not new:
        return 0
    prev, out = (got[-1]["h"] if got else FIRST), b""
    for i, e in enumerate(new, len(got) + 1):
        row = {"n": i, **e, "prev": prev}
        row["h"] = prev = _hash(row)
        out += json.dumps(row, sort_keys=True, separators=(",", ":")).encode("utf-8") + b"\n"
    p = path(ledger)
    p.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(str(p), flags, 0o600)
        try:
            if os.write(fd, out) != len(out):
                raise _broken("a line was not written whole")
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError:
        raise _broken("it could not be written") from None
    lines(ledger)                                    # G149 (FU-3074) - read back, so its witnesses move on with it
    return len(new)


def save(ledger: Any, rows: List[Any], *, lifting: Optional[str] = None, moving: Optional[str] = None) -> None:
    """keep(), then the ledger written (a crash between the two leaves the ended ended). Under the ledger's lock."""
    from agentic_core.config import atomic_write_json
    keep(ledger, rows, lifting=lifting, moving=moving)
    atomic_write_json(ledger, rows)
