"""LIVE ROOMS: SIGNALLING ONLY, HOST CANDIDATES ONLY, A STATED MESH CAP, AND THE CHILDREN'S SAFEGUARD (W2213, merged
round G17 (R08); P9.8 clauses 1, 2 and 7; the Owner's ruling MQ15 of 4 Dec 2026: no media relay now).

A ROOM is keyed by (domain, id), given by the caller, whose own gate has already decided the person may join (an
organisation meeting's invitees: agentic_core/org/live_meetings.py). This module adds the rules every room keeps:
  * MESH: at most MESH_CAP people in a room (browser to browser, each to each); the next join is refused, said.
  * NO RELAY: RELAY_EMPTY is the room's answer for a relay; ICE_SERVERS is empty (no STUN, no TURN): a browser gathers
    host candidates only, on the platform's own network.
  * HOST CANDIDATES ONLY: every candidate a browser sends, alone or inside an offer or an answer, must be of type host;
    a server-reflexive, peer-reflexive or relay candidate, or a STUN or TURN address, is refused and nothing is passed.
  * SIGNALS go only from a peer in the room to another peer in the same room, and are taken by the peer they are for
    (drained on read). A peer id is opaque ("pe-..."), so no answer names an account.
  * THE CHILDREN'S SAFEGUARD (the platform's safeguarding rules, as P5.17's circle and child mode keep them): a child is
    never alone with one adult in an unrecorded room. A room with a child in it needs at least two adults AND a
    recording; no recording is approved anywhere (capture is held), so every room refuses a child. An AI is never
    counted as an adult, and never as the adult in the room.
  * CONNECTIVITY: how each pair connected or failed, kept as counts per session, no person named.
  * ONE SCOPE PER ROOM (merged round G52, W1916/W1917): the first join sets the room's scope (the caller's word for what
    the room belongs to: an organisation's entity, a teaching circle and its institution); a join with another scope is
    refused, so a room never mixes circles, institutions or entities. Breakout rooms (breakout.py) keep it too.
  * THE ROOM'S OWN PARTS (G52): the screen share (screen.py), the whiteboard and shared materials (whiteboard.py), the
    typed lines (captions.py) and the breakouts (breakout.py) live beside the room in this process and end with it
    (on_close); an erasure takes the person's own part of each out (on_forget).
PROCESS MEMORY: the rooms live in this process only (_ROOMS; agentic_core/retention.py's PROCESS_MEMORY names it); a
restart ends every room, and nothing of a room is written to a store here.
"""
from __future__ import annotations

import re
import threading
import time
import uuid
from collections import deque
from typing import Any, Callable, Dict, List, Optional, Tuple

MESH_CAP = 6
ICE_SERVERS: List[Dict[str, Any]] = []
RELAY_EMPTY = "no media relay is hosted: meetings work only on the platform's own network"
SIGNAL_KINDS = ("offer", "answer", "candidate", "bye")
OUTCOMES = ("connected", "failed")
PAYLOAD_CAP = 16000
QUEUE_CAP = 200
FULL = "This room holds at most {cap} people (browser to browser, each to each); it is full. Nothing was joined."
SAFEGUARD = ("A child is never alone with one adult in an unrecorded room: a room with a child needs at least two adults "
             "and a recording, and no recording is approved. An AI is never the adult in the room. Nothing was joined.")
NOT_HOST = ("Only host candidates are passed (the platform's own network): {what} is refused, and nothing was sent. "
            "There is no relay and no STUN or TURN server.")
NOT_IN_ROOM = "That peer is not in this room. Nothing was sent."
MIXED = ("A room belongs to one scope only (one entity, or one circle and its institution): this join is from another, "
         "so it is refused. Nothing was joined.")
_CAND = re.compile(r"candidate:\S+\s+\d+\s+\S+\s+\d+\s+\S+\s+\d+\s+typ\s+(\w+)", re.I)
_ANY_CAND = re.compile(r"candidate:", re.I)
_OUTSIDE = re.compile(r"\b(stuns?|turns?):", re.I)

_LOCK = threading.Lock()
_ROOMS: Dict[Tuple[str, str], Dict[str, Any]] = {}
#  G52 - the room's own parts register here: each is called OUTSIDE _LOCK (each part keeps its own lock)
_ON_CLOSE: List[Callable[[Tuple[str, str]], None]] = []
_ON_LEAVE: List[Callable[[Tuple[str, str], str], None]] = []
_ON_FORGET: List[Callable[[Tuple[str, str], str], None]] = []


def on_close(fn: Callable[[Tuple[str, str]], None]) -> None:
    """A room's part ends with the room: fn(key) is called once the last peer has left."""
    if fn not in _ON_CLOSE:
        _ON_CLOSE.append(fn)


def on_leave(fn: Callable[[Tuple[str, str], str], None]) -> None:
    """fn(key, peer_id) is called when a peer leaves (a screen being shared by it stops)."""
    if fn not in _ON_LEAVE:
        _ON_LEAVE.append(fn)


def on_forget(fn: Callable[[Tuple[str, str], str], None]) -> None:
    """fn(key, peer_id) is called before an erased person leaves: their own lines and drawings go with them."""
    if fn not in _ON_FORGET:
        _ON_FORGET.append(fn)


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def _room(key: Tuple[str, str], scope: str = "") -> Dict[str, Any]:
    r = _ROOMS.get(key)
    if r is None:
        r = {"peers": {}, "queues": {}, "session_id": f"ls-{uuid.uuid4().hex[:12]}", "counts": {o: 0 for o in OUTCOMES},
             "recorded": False, "opened_at": time.time(), "scope": str(scope or "")}
        _ROOMS[key] = r
    return r


def safeguard(peers: List[Dict[str, Any]], recorded: bool) -> Optional[str]:
    """SAFEGUARD's sentence when this set of people may not be in a room together, else None."""
    if not any(p.get("child") for p in peers):
        return None
    adults = [p for p in peers if p.get("kind") == "person" and not p.get("child")]
    if len(adults) < 2 or not recorded:
        return SAFEGUARD
    return None


def join(key: Tuple[str, str], account: str, *, kind: str = "person", child: bool = False,
         scope: str = "") -> Dict[str, Any]:
    """Join (or rejoin) a room: {peer_id, session_id, peers (the others' opaque ids), mesh_cap, ice_servers, relay}.
    scope (G52): what the room belongs to; a room's first join sets it and a join from another scope is refused."""
    if kind not in ("person", "ai"):
        raise Refused(422, "a participant is a person or an AI")
    with _LOCK:
        fresh = key not in _ROOMS
        r = _room(key, scope)
        if r["scope"] != str(scope or ""):
            if fresh or not r["peers"]:
                _ROOMS.pop(key, None)
            raise Refused(403, MIXED)
        mine = next((pid for pid, p in r["peers"].items() if p["account"] == account), None)
        if mine is None:
            if len(r["peers"]) >= MESH_CAP:
                raise Refused(409, FULL.format(cap=MESH_CAP))
            new = {"account": account, "kind": kind, "child": bool(child), "scope": r["scope"]}
            why = safeguard(list(r["peers"].values()) + [new], r["recorded"])
            if why:
                if not r["peers"]:
                    _ROOMS.pop(key, None)
                raise Refused(403, why)
            mine = f"pe-{uuid.uuid4().hex[:12]}"
            r["peers"][mine] = new
            r["queues"][mine] = deque(maxlen=QUEUE_CAP)
        return {"peer_id": mine, "session_id": r["session_id"], "peers": sorted(p for p in r["peers"] if p != mine),
                "mesh_cap": MESH_CAP, "ice_servers": list(ICE_SERVERS), "relay": RELAY_EMPTY,
                "host_candidates_only": True}


def peer_of(key: Tuple[str, str], account: str) -> Optional[str]:
    with _LOCK:
        r = _ROOMS.get(key)
        return next((pid for pid, p in (r or {}).get("peers", {}).items() if p["account"] == account), None)


def members(key: Tuple[str, str]) -> List[Dict[str, Any]]:
    """The room's people as its parts read them (G52): each peer's opaque id, kind, child flag and scope. Never shown
    to a caller as it is: an account is named only to the part that asks, inside this process."""
    with _LOCK:
        r = _ROOMS.get(key)
        return [{"peer_id": pid, "account": p["account"], "kind": p["kind"], "child": p["child"],
                 "scope": p.get("scope", "")} for pid, p in (r or {}).get("peers", {}).items()]


def scope_of(key: Tuple[str, str]) -> Optional[str]:
    with _LOCK:
        r = _ROOMS.get(key)
        return None if r is None else r.get("scope", "")


def host_only(payload: str) -> Optional[str]:
    """What in a signal's payload is not a host candidate (a refusal's words), or None."""
    if _OUTSIDE.search(payload):
        return "a STUN or TURN address"
    read = list(_CAND.finditer(payload))
    for m in read:
        if m.group(1).lower() != "host":
            return f"a {m.group(1).lower()} candidate"
    #  review 2 (G17) - EVERY candidate is read: one that cannot be read is refused even beside a host candidate that
    #  can (only a payload with no readable candidate at all was refused, so an unreadable one rode along with a host)
    if len(_ANY_CAND.findall(payload)) > len(read):
        return "a candidate that cannot be read"
    return None


def signal(key: Tuple[str, str], account: str, to_peer: str, kind: str, payload: str) -> Dict[str, Any]:
    if kind not in SIGNAL_KINDS:
        raise Refused(422, f"a signal's kind is one of {', '.join(SIGNAL_KINDS)}; nothing was sent")
    payload = str(payload or "")
    if len(payload) > PAYLOAD_CAP:
        raise Refused(422, f"a signal carries at most {PAYLOAD_CAP} characters; nothing was sent")
    bad = host_only(payload)
    if bad:
        raise Refused(422, NOT_HOST.format(what=bad))
    with _LOCK:
        r = _ROOMS.get(key)
        me = next((pid for pid, p in (r or {}).get("peers", {}).items() if p["account"] == account), None)
        if r is None or me is None or to_peer not in r["peers"] or to_peer == me:
            raise Refused(404, NOT_IN_ROOM)
        r["queues"][to_peer].append({"from": me, "kind": kind, "payload": payload})
    return {"sent": True}


def take(key: Tuple[str, str], account: str) -> Dict[str, Any]:
    with _LOCK:
        r = _ROOMS.get(key)
        me = next((pid for pid, p in (r or {}).get("peers", {}).items() if p["account"] == account), None)
        if r is None or me is None:
            raise Refused(404, NOT_IN_ROOM)
        q = r["queues"][me]
        got = list(q)
        q.clear()
        return {"peer_id": me, "signals": got, "peers": sorted(p for p in r["peers"] if p != me)}


def leave(key: Tuple[str, str], account: str) -> Dict[str, Any]:
    with _LOCK:
        r = _ROOMS.get(key)
        me = next((pid for pid, p in (r or {}).get("peers", {}).items() if p["account"] == account), None)
        if r is None or me is None:
            return {"left": False}
        r["peers"].pop(me, None)
        r["queues"].pop(me, None)
        for q in r["queues"].values():
            q.append({"from": me, "kind": "bye", "payload": ""})
        counts = dict(r["counts"])
        session = r["session_id"]
        closed = not r["peers"]
        if closed:
            _ROOMS.pop(key, None)
    for fn in list(_ON_LEAVE):
        fn(key, me)
    if closed:
        for fn in list(_ON_CLOSE):
            fn(key)
    return {"left": True, "session_id": session, "counts": counts, "peer_id": me}


def close(key: Tuple[str, str]) -> int:
    """Review 1 (G52): end a room whoever is still in it (a breakout whose split ended, or whose parent room closed):
    every peer out, then its parts end (on_leave per peer, on_close once). The number of peers taken out."""
    with _LOCK:
        r = _ROOMS.pop(key, None)
    if r is None:
        return 0
    for pid in list(r["peers"]):
        for fn in list(_ON_LEAVE):
            fn(key, pid)
    for fn in list(_ON_CLOSE):
        fn(key)
    return len(r["peers"])


def report(key: Tuple[str, str], account: str, outcome: str) -> Dict[str, Any]:
    """One pair's outcome, from one of its peers: counted, no person named."""
    if outcome not in OUTCOMES:
        raise Refused(422, f"an outcome is one of {', '.join(OUTCOMES)}; nothing was counted")
    with _LOCK:
        r = _ROOMS.get(key)
        if r is None or not any(p["account"] == account for p in r["peers"].values()):
            raise Refused(404, NOT_IN_ROOM)
        r["counts"][outcome] += 1
        return {"session_id": r["session_id"], "counts": dict(r["counts"])}


def state(key: Tuple[str, str]) -> Dict[str, Any]:
    """The room as counts: how many are in it, the cap, the relay's answer and the connectivity counts."""
    with _LOCK:
        r = _ROOMS.get(key)
        if r is None:
            return {"open": False, "joined": 0, "mesh_cap": MESH_CAP, "relay": RELAY_EMPTY, "counts": None}
        return {"open": True, "joined": len(r["peers"]), "mesh_cap": MESH_CAP, "relay": RELAY_EMPTY,
                "session_id": r["session_id"], "counts": dict(r["counts"])}


def forget(account: str) -> int:
    """The erasure: the person taken out of every open room of this process."""
    n = 0
    with _LOCK:
        keys = [k for k, r in _ROOMS.items() if any(p["account"] == account for p in r["peers"].values())]
    for k in keys:
        pid = peer_of(k, account)
        if pid:
            for fn in list(_ON_FORGET):
                fn(k, pid)
        if leave(k, account).get("left"):
            n += 1
    return n
