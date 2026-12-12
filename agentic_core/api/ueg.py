"""
UEG Provenance API — Workstation's OWN tamper-evident audit ledger, exposed.

The in-house AI fabric records its workflow-tree runs to a real hash-chained SHA3-512 ledger - a linear chain
(each event carries its parent's hash), not a Merkle tree -
(agentic_core/ueg). This surface lets you VERIFY the chain's integrity (every event's parent_hash must
equal the prior event's hash) and read recent events — verifiable provenance for the AI's actions.
"""
from __future__ import annotations

import json
import os
import threading
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from agentic_core.auth.core import auth_enabled, get_current_user, request_owner_id, user_can_access
from agentic_core.ueg.registry import ueg_ledger

router = APIRouter(prefix="/api/v1/ueg", tags=["ueg-provenance"])

#  W1694 (FU-1994 part 1) - WHOSE EVENT IT IS. With sign-in on, POST /log records the signed-in account as the event's
#  actor and stamps it actor_verified; GET /recent answers a person with the events stamped as theirs and an
#  administrator with every event (user_can_access). An event no signed-in account was stamped on - one written before
#  its writer stamped the account, or with sign-in off, or by a run that holds no account - names no owner, and is an
#  administrator's. With sign-in off every event is the one person's, as before.
#  W1705 - THE RUNS THAT WRITE A PERSON'S WORDS STAMP THEM AS THEIRS. The native tree run (its goal), the org cascade
#  (its mission) and the statistical check (its metric) write each event under the signed-in account they ran for
#  (account_to_stamp), stamped actor_verified, their own label kept as actor_process; support has stamped its events
#  since W1698. A cascade another route runs in code holds no account, and its event is stamped on none.
#  What every signed-in account reads alike, and why:
PLATFORM_WIDE = {
    "GET /api/v1/ueg/verify": (
        "the chain's integrity: whether every entry's hash recomputes and its parent links hold, how many entries there "
        "are, the head's hash and the tail anchor's state; it carries no event's type, actor or data"),
    "GET /api/v1/ueg/recent: merkle_root": "the chain's head, a hash that names no person and carries no words",
}


def account_to_stamp(user) -> str | None:
    """W1705 - the account a ledger event written for this request is stamped on: with sign-in on, the signed-in
    account as the server read it (request_owner_id), never a name the request carries; None with sign-in off, or for a
    call from code that holds no account (FastAPI's Depends marker, or None) - an event stamped on none is an
    administrator's to read."""
    if auth_enabled() and isinstance(user, dict) and user.get("username"):
        return request_owner_id(user)
    return None


def _writer(payload: dict) -> str | None:
    """W1694 - who wrote a ledger event, as the server stamped it (POST /log with sign-in on), or None: an actor no
    signed-in account was stamped on is a label, never an owner."""
    if isinstance(payload, dict) and payload.get("actor_verified") is True and payload.get("actor"):
        return str(payload.get("actor"))
    return None


def _theirs2707(user, payload) -> bool:
    """Review 2 of W2707 - an event is a person's when the account holding its stamped actor's name now WROTE it: the
    chain keeps the name (a sealed event cannot carry a field added later), so it is read with the event's own time by
    auth/owner_ids.py's rule (may_name): an account given a name removed before the names' history was kept (W1711),
    made after the event, is not its writer and is not answered it."""
    if not user_can_access(user, _writer(payload)):
        return False
    t = payload.get("timestamp") if isinstance(payload, dict) else None
    if isinstance(t, int) and not isinstance(t, bool) and t > 10 ** 14:
        t = t / 1e9                                   # the chain stamps nanoseconds (time.time_ns)
    from agentic_core.auth import owner_ids as _oi
    return _oi.may_name(user, _writer(payload), t)


class _StampedLines:
    """W1703 (FU-2021) - WHERE EACH ACCOUNT'S EVENTS ARE IN THE PROVENANCE CHAIN, kept in this process's memory. The
    chain is append-only, one event a line (VSBUEGLogger.log_event), so this reads only the bytes written since it last
    read, and keeps, for each account an event was stamped on (_writer: actor_verified, the server's stamp), where its
    lines begin. A person's listing then reads their own lines and no one else's, where it parsed every line of the
    chain on every call. A file that is not the one read (another inode, or shorter than what was read) is read again
    from its start, and a line still being written is read the next time; the listing judges each line again as it
    reads it (_writer), so a line changed in place is never listed as anyone's it is not.
    W1703 review 1 - and a chain rewritten in place (the same inode, truncated and written again as long or longer) is
    not the one read either: the last line read is looked at again on each call (_as_read), and when it is not where
    and what it was the chain is read again from its start."""

    def __init__(self):
        self._lock = threading.Lock()
        self._file = None                     # (path, inode) of the chain read
        self._read_to = 0                     # bytes of it read
        self._at: Dict[str, List[int]] = {}   # account -> where each of its stamped lines begins
        self.lines_parsed = 0                 # lines parsed to index them, since the process started
        self._tail = None                     # (where the last line read begins, its bytes), None before any is read

    def _as_read(self, path: str) -> bool:
        """W1703 review 1 - whether the last line read is still where it was, byte for byte."""
        if self._tail is None:
            return True
        off, raw = self._tail
        try:
            with open(path, "rb") as f:
                f.seek(off)
                return f.read(len(raw)) == raw
        except OSError:
            return False

    def lines(self, path: str, who: Any, want: int) -> List[str]:
        """The newest `want` lines of the chain stamped as `who`'s, oldest first, as readlines gives them."""
        if not isinstance(who, str) or not who:
            return []
        with self._lock:
            st = os.stat(path)
            if self._file != (path, st.st_ino) or st.st_size < self._read_to or not self._as_read(path):
                self._file, self._read_to, self._at, self._tail = (path, st.st_ino), 0, {}, None
            if st.st_size > self._read_to:
                with open(path, "rb") as f:
                    f.seek(self._read_to)
                    pos = self._read_to
                    while pos < st.st_size:
                        raw = f.readline()
                        if not raw.endswith(b"\n"):
                            break                     # a line still being written: read the next time
                        self.lines_parsed += 1
                        try:
                            w = _writer(json.loads(raw).get("payload"))
                        except (ValueError, AttributeError):
                            w = None
                        if w:
                            self._at.setdefault(w, []).append(pos)
                        self._tail = (pos, raw)
                        pos += len(raw)
                    self._read_to = pos
            at = self._at.get(who, [])[-want:] if want > 0 else []
        out: List[str] = []
        with open(path, "rb") as f:
            for off in at:
                f.seek(off)
                out.append(f.readline().decode("utf-8", errors="replace"))
        return out


_STAMPED = _StampedLines()


@router.get("/verify")
async def verify_chain():
    """Verify the whole audit chain's cryptographic integrity. §13 (W327): every entry's content
    hash is RECOMPUTED (payload mutation is caught, not just broken parent links) and the tail is
    checked against the sibling anchor (truncation/rollback is caught) — with the per-entry
    verdict detail returned, never a bare constant."""
    detail = ueg_ledger.verify_chain_detail()
    return {"chain_valid": bool(detail.get("valid")), "detail": detail,
            "merkle_root": ueg_ledger.merkle_root,
            "merkle_root_basis": "the hash of the most recent event - the head of a linear chain. The key keeps its historical name; no Merkle tree is built (W807, FU-851)",
            "algo": "sha3_512", "log_path": ueg_ledger.log_path, "real": True}


@router.get("/recent")
def recent_events(limit: int = 10, user: dict | None = Depends(get_current_user)):
    """Most-recent ledger events (event type · actor · timestamp · hash). Real, from the chain file.
    W1694 - with sign-in on, a person is answered with the events they wrote and an administrator with every event;
    with sign-in off, every event, as before.
    W1703 (FU-2021) - a plain function, so the server runs it off the event loop; a person's events are read from their
    own lines of the chain only (_STAMPED), not from every line."""
    path = ueg_ledger.log_path
    want = max(1, min(limit, 200))
    #  W1694 - a caller who may read a record naming no one (sign-in off, or an administrator) reads every event
    everyone = user_can_access(user, None)
    #  review 2 of G08 (FU-2644) - an administrator's "every event" holds a customer business's event only under a
    #  current grant (owner_ids.listed): read newest first, so the limit counts the events listed
    from agentic_core.auth import owner_ids as _oi2644
    _memo2644: dict = {}
    events: List[Dict[str, Any]] = []
    lines: List[str] = []
    if os.path.exists(path):
        try:
            if everyone:
                with open(path, "r", encoding="utf-8") as f:
                    lines = f.readlines()
            else:                     # W1703 - the caller's own lines, the newest `want`, each judged again below
                lines = _STAMPED.lines(path, (user or {}).get("username"), want)
            for line in reversed(lines):
                if len(events) >= want:
                    break
                try:
                    entry = json.loads(line)
                    p = entry.get("payload", {})
                    if not everyone and not _theirs2707(user, p):
                        continue      # W1694 - another person's event, or one stamped on no account
                    if everyone and not _oi2644.listed(user, entry, _memo2644):
                        continue      # review 2 of G08 - a customer business's event, without a current grant
                    ev = {"event_type": p.get("event_type"), "actor": p.get("actor"),
                          "timestamp": p.get("timestamp"), "hash": entry.get("hash"),
                          "data": p.get("data")}
                    for _k in ("actor_verified", "actor_claimed", "actor_process"):    # W1694, W1705 - when carried
                        if _k in p:
                            ev[_k] = p[_k]
                    events.append(ev)
                except json.JSONDecodeError:
                    continue
        except OSError:
            pass
    #  newest first: both walks above read the newest first (review 2 of G08)
    out = {"events": events, "count": len(events), "merkle_root": ueg_ledger.merkle_root,
           "merkle_root_basis": "the hash of the most recent event - the head of a linear chain. The key keeps its historical name; no Merkle tree is built (W807, FU-851)"}
    if auth_enabled():
        out["events_basis"] = ("every event: an administrator reads the whole ledger" if everyone else
                               "the events you wrote, and the runs you asked for (a tree run, an org cascade, a "
                               "statistical check, a support request), as the server stamped them; the head is the "
                               "whole chain's")
        if not everyone:                     # W1752 (FU-2021) - how much a person's listing read
            out["read_basis"] = (f"{len(lines)} line(s) of the chain were read for you: your own newest, found through "
                                 f"the index of the lines stamped on each account; no other account's line was read")
    return out


class UEGLog(BaseModel):
    event_type: str
    data: Dict[str, Any] = {}
    actor: str = "user"


@router.post("/log")
async def log_event(req: UEGLog, user: dict | None = Depends(get_current_user)):
    """Append a custom event to the owned provenance chain (real SHA3-512 hash-chained write).

    W1694 (FU-1994 part 1) - WHO WROTE IT. With sign-in on, the event's actor is the signed-in account
    (request_owner_id), stamped actor_verified in the hashed payload. An actor the request names is KEPT, as
    actor_claimed beside it, never as who wrote it: the hub's rule since W443 is that a caller-supplied name is a label,
    never an identity, and an event may name the agent or process a person wrote it for; refusing it would refuse every
    caller that names one. It decides nothing: GET /recent reads whose an event is from the stamp only. With sign-in off
    (one person) the actor the request names is recorded, as before."""
    if not auth_enabled():
        h = await ueg_ledger.log_event(req.event_type, req.data, actor=req.actor)
        return {"hash": h, "algo": "sha3_512", "chain_valid": ueg_ledger.verify_chain()}
    if not isinstance(user, dict) or not user.get("username"):
        raise HTTPException(status_code=401, detail=(
            "Sign in to write to the provenance ledger: an event records who wrote it. Nothing was written."))
    who = request_owner_id(user)
    claimed = req.actor if "actor" in req.model_fields_set else None
    h = await ueg_ledger.log_event(req.event_type, req.data, actor=who, actor_verified=True, actor_claimed=claimed)
    return {"hash": h, "algo": "sha3_512", "chain_valid": ueg_ledger.verify_chain(), "actor": who,
            "actor_verified": True, "actor_claimed": claimed}
