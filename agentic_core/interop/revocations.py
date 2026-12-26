"""G94 (merged round; beside P17.12) - A PEER'S REVOCATION IS DURABLE: the append-only record beside the one ledger.

THE DEFECT IT CLOSES. A peer was revoked by a mark on its own record (revoked_at, in data_path("mcp", "grants.json")).
Whoever put an older copy of that file back, or took the mark out of it, had the revoked peer admitted again.

THE RECORD: data/interop/peer_revocations.jsonl, one JSON line per revocation, only ever appended to (one write of
whole lines, fsync'd, under its own store_lock): {n, peer, key (null: the whole peer), pub (the sha256 of the key's
public bytes, null for a whole peer), at, prev, h}. h is the sha256 of the line's other fields and prev the line
before it, so a line changed, taken out of the middle, put in or re-ordered is seen. It is written BEFORE the ledger's
own mark (peers._mutate; the erasure's step, mcp/grants.erase_person): a crash between the two leaves the peer refused.

READ WITH EVERY PEER RECORD (peers.rows, peers._mutate): overlay() marks revoked whatever this record names, whatever
the ledger says: the peer by its id, a key by its id, and a key by its public bytes (so a revoked key pasted back
under another peer or key id stays refused). The ledger's own marks still count: either one refuses. keep() also
writes down every mark it finds in the ledger that is not here yet (one made before this round), at the next write.

FAIL CLOSED. A record that is not whole (emptied, a line that does not parse, a broken chain, an unfinished last line, a
link or a folder in its place, one that cannot be read or looked for) raises StoreUnavailable, and then no peer is
current: nobody is admitted and nothing is sent until the Owner repairs it. An act that only narrows (a peer or a key
revoked, a peer suspended, an erasure) is still made meanwhile (damaged()): it is marked in the ledger, the damaged
record is left as it is, and the ledger's next write after the repair appends the revocation here. No restore puts an older
copy back (ops/snapshots.py NEVER_RESTORED).

BOTH FILES PUT BACK TOGETHER, or both cut (G149, FU-3074): the chain has no secret in it, so its length and last hash are
witnessed off the data disk (interop/witness.py): in the running process's memory always, and in a folder on another disk
when the operator names one. WHAT IT DOES NOT HOLD, said plainly: with no such folder, a rollback made while the platform
was stopped is not seen; a restore of the whole machine that puts the witness back too is not either. Only the peers' and their keys' revocations are here; a grant's, a
delegation's, an agreement's, a stop and a peer's held state are kept by ledger_ends.py (G99, FU-3056).

It holds ids, digests and instants: no person, account, label, address or key. Nothing here listens, connects,
approves or reaches a model, and nothing takes a revocation back."""
from __future__ import annotations

import hashlib
import json
import os
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

STORE = ("interop", "peer_revocations.jsonl")
FIELDS = ("n", "peer", "key", "pub", "at", "prev", "h")
FIRST = "0" * 64
_HEX = re.compile(r"^[0-9a-f]{64}\Z")


def store_path():
    from agentic_core.config import data_path
    return data_path(*STORE)


def _broken(why: str):
    from agentic_core.config import StoreUnavailable
    return StoreUnavailable(STORE[-1], f"{why}; no peer is current until it is repaired")


def _hash(row: Dict[str, Any]) -> str:
    raw = json.dumps({k: row[k] for k in FIELDS if k != "h"}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def key_digest(public_key: Any) -> Optional[str]:
    """The sha256 of a key's public bytes, read from its "ed25519:<base64>" form (None: not that form)."""
    import base64
    from agentic_core.interop.peers import PUBLIC_PREFIX
    s = str(public_key or "")
    if not s.startswith(PUBLIC_PREFIX):
        return None
    try:
        #  the bytes, never the text: two spellings of one key are one key
        return hashlib.sha256(base64.b64decode(s[len(PUBLIC_PREFIX):], validate=True)).hexdigest()
    except ValueError:
        return None


def read() -> List[Dict[str, Any]]:
    """Every line, the chain checked ([] when there is no record), held to what was last read of them (G149, FU-3074:
    interop/witness.py). StoreUnavailable when it is not whole, or is older than its witness."""
    from agentic_core.interop import witness
    try:
        return witness.chained(store_path(), _read_lines)
    except witness.Broken as e:
        raise _broken(str(e)) from None


def _read_lines() -> List[Dict[str, Any]]:
    p = store_path()
    try:
        os.lstat(p)
    except FileNotFoundError:
        return []
    except OSError:                                  # a folder that may not be looked into is not "no record"
        raise _broken("it could not be looked for") from None
    if p.is_symlink() or not p.is_file():
        raise _broken("it is not a plain file")
    try:
        raw = p.read_bytes()
    except OSError:
        raise _broken("it could not be read") from None
    if not raw:                                      # G99 fix run: it is only ever made with its first line in it
        raise _broken("it is empty")
    if not raw.endswith(b"\n"):
        raise _broken("its last line is unfinished")
    out: List[Dict[str, Any]] = []
    prev = FIRST
    for i, line in enumerate(raw[:-1].split(b"\n"), 1):
        try:
            r = json.loads(line.decode("utf-8"))
        except (ValueError, RecursionError):
            raise _broken(f"line {i} is not read") from None
        if not isinstance(r, dict) or set(r) != set(FIELDS) or r["n"] != i or r["prev"] != prev \
                or not isinstance(r["peer"], str) or not isinstance(r["at"], str) or r["h"] != _hash(r) \
                or (r["key"] is not None and not isinstance(r["key"], str)) \
                or (r["pub"] is not None and not _HEX.match(str(r["pub"]))):
            raise _broken(f"line {i} breaks the chain")
        prev = r["h"]
        out.append(r)
    return out


def damaged() -> bool:
    """Whether the record is there and not whole (no record at all is not damage): asked only by an act that narrows."""
    from agentic_core.config import StoreUnavailable
    try:
        read()
    except StoreUnavailable:
        return True
    return False


class Marks:
    """What the record names, for one read of the ledger: whole peers, key ids and public keys, each with its time."""

    def __init__(self, lines: Iterable[Dict[str, Any]]) -> None:
        self.peers: Dict[str, str] = {}
        self.keys: Dict[Tuple[str, str], str] = {}
        self.pubs: Dict[str, str] = {}
        for r in lines:
            if r["key"] is None:
                self.peers.setdefault(r["peer"], r["at"])
            else:
                self.keys.setdefault((r["peer"], r["key"]), r["at"])
            if r["pub"] is not None:
                self.pubs.setdefault(r["pub"], r["at"])

    def key_at(self, peer: Any, k: Dict[str, Any]) -> Optional[str]:
        return self.keys.get((str(peer), str(k.get("key_id")))) or self.pubs.get(key_digest(k.get("public_key")) or "")


def marks() -> Marks:
    return Marks(read())


def overlay(rec: Dict[str, Any], m: Marks) -> Dict[str, Any]:
    """The peer record with every revocation the record names put on it (in place; the ledger's own marks are kept)."""
    at = m.peers.get(str(rec.get("id")))
    if at and not rec.get("revoked_at"):
        rec["revoked_at"] = at
    for k in rec.get("keys") or []:
        if isinstance(k, dict) and not k.get("revoked_at"):
            kat = at or m.key_at(rec.get("id"), k)
            if kat:
                k["revoked_at"] = kat
    return rec


def _missing(recs: Iterable[Any], m: Marks) -> List[Dict[str, Any]]:
    from agentic_core.interop.peers import KIND
    out: List[Dict[str, Any]] = []
    for r in recs:
        if not isinstance(r, dict) or r.get("kind") != KIND:
            continue
        pid = str(r.get("id"))
        whole = r.get("revoked_at")
        if whole and pid not in m.peers:
            out.append({"peer": pid, "key": None, "pub": None, "at": str(whole)})
        for k in r.get("keys") or []:
            if isinstance(k, dict) and (k.get("revoked_at") or whole) and (pid, str(k.get("key_id"))) not in m.keys:
                out.append({"peer": pid, "key": str(k.get("key_id")), "pub": key_digest(k.get("public_key")),
                            "at": str(k.get("revoked_at") or whole)})
    return out


def keep(ledger: Iterable[Any]) -> int:
    """Append every revocation the ledger's peers carry that the record does not hold yet (called by the ledger's
    writers BEFORE they write it). How many lines were appended; StoreUnavailable (nothing written) when the record is
    not whole or cannot be written."""
    from agentic_core.config import store_lock
    recs = list(ledger)
    if not _missing(recs, marks()):
        return 0
    p = store_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        lines = read()
        new = _missing(recs, Marks(lines))
        prev = lines[-1]["h"] if lines else FIRST
        out = b""
        for i, e in enumerate(new, len(lines) + 1):
            row = {"n": i, **e, "prev": prev}
            row["h"] = prev = _hash(row)
            out += json.dumps(row, sort_keys=True, separators=(",", ":")).encode("utf-8") + b"\n"
        if not out:
            return 0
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
    read()                                           # G149 (FU-3074) - read back, so its witnesses move on with it
    return len(new)
