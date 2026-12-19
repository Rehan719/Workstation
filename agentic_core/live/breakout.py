"""BREAKOUT ROOMS OF A LIVE ROOM (merged round G52: W1917, P6.8 clause 2).

The room's leader (the caller's domain decides who leads: a teaching session's teacher) splits the people of a room into
groups; each group meets in its own room, keyed (domain, "{id}#{breakout id}"), on the same live core.
  * Every person in a group is in the parent room now, at most once across the groups; at most MESH_CAP groups.
  * NEVER MIXED: every person in a group carries the parent room's own scope (its circle and institution, or its
    entity), so a breakout never mixes circles, institutions or entities; the breakout room keeps that scope, and the
    core refuses a join from any other (rooms.MIXED).
  * THE CHILDREN'S SAFEGUARD holds in every group as in every room (rooms.safeguard: a group with a child needs two
    adults and a recording, and none is approved), so no split leaves a child alone with an adult.
  * A person joins only the breakout they were put in; anyone else is answered as for a room they are not in.
  * The split ends when its leader ends it or the parent room closes; nothing is written to a store.
PROCESS MEMORY: _SPLITS (agentic_core/retention.py PROCESS_MEMORY names it).
"""
from __future__ import annotations

import threading
import uuid
from typing import Any, Dict, List, Optional, Tuple

from agentic_core.live import rooms

SAID = "Each group meets in its own room, browser to browser, inside this session's own circle and institution only."
BAD_SPLIT = ("A split names groups of the people in this room now (their peer ids), each person at most once, at most "
             f"{rooms.MESH_CAP} groups. Nothing was split.")
MIXED = ("A breakout never mixes circles, institutions or entities: someone named is not of this room's own scope. "
         "Nothing was split.")
NOT_PUT = "You were not put in a breakout of this room, so nothing was joined."
NO_SPLIT = "This room has no breakouts now. Nothing was changed."

_LOCK = threading.Lock()
_SPLITS: Dict[Tuple[str, str], Dict[str, Any]] = {}


def _me(key: Tuple[str, str], account: str) -> str:
    pid = rooms.peer_of(key, account)
    if not pid:
        raise rooms.Refused(404, rooms.NOT_IN_ROOM)
    return pid


def room_key(key: Tuple[str, str], breakout_id: str) -> Tuple[str, str]:
    return (key[0], f"{key[1]}#{breakout_id}")


def split(key: Tuple[str, str], account: str, groups: Any) -> Dict[str, Any]:
    """The leader's split (the domain checked the leader): {breakouts: [{breakout_id, peers}]}."""
    _me(key, account)
    people = {m["peer_id"]: m for m in rooms.members(key)}
    scope = rooms.scope_of(key)
    if (not isinstance(groups, list) or not 1 <= len(groups) <= rooms.MESH_CAP
            or not all(isinstance(g, list) and g and all(isinstance(p, str) for p in g) for g in groups)):
        raise rooms.Refused(422, BAD_SPLIT)
    named = [p for g in groups for p in g]
    if len(named) != len(set(named)) or not set(named) <= set(people):
        raise rooms.Refused(422, BAD_SPLIT)
    for g in groups:
        if any(people[p]["scope"] != scope for p in g):
            raise rooms.Refused(403, MIXED)
        why = rooms.safeguard([people[p] for p in g], False)
        if why:
            raise rooms.Refused(403, why)
    out = {f"bo-{uuid.uuid4().hex[:8]}": list(g) for g in groups}
    with _LOCK:
        old = _SPLITS.get(key)
        _SPLITS[key] = {"groups": out, "scope": scope}
    _end_rooms(key, old)
    return {"breakouts": [{"breakout_id": b, "peers": sorted(g)} for b, g in out.items()], "said": SAID}


def mine(key: Tuple[str, str], account: str) -> Dict[str, Any]:
    me = _me(key, account)
    with _LOCK:
        s = _SPLITS.get(key)
        b = next((b for b, g in (s or {}).get("groups", {}).items() if me in g), None)
        groups = len((s or {}).get("groups", {}))
    return {"breakout_id": b, "groups": groups, "said": SAID}


def assigned(key: Tuple[str, str], account: str) -> Optional[Tuple[str, str]]:
    """The breakout room this person was put in, or None."""
    me = rooms.peer_of(key, account)
    with _LOCK:
        s = _SPLITS.get(key)
        b = next((b for b, g in (s or {}).get("groups", {}).items() if me and me in g), None)
    return room_key(key, b) if b else None


def join(key: Tuple[str, str], account: str, *, kind: str = "person", child: bool = False) -> Dict[str, Any]:
    bk = assigned(key, account)
    if bk is None:
        raise rooms.Refused(404, NOT_PUT)
    return {**rooms.join(bk, account, kind=kind, child=child, scope=rooms.scope_of(key) or ""), "said": SAID}


def end(key: Tuple[str, str], account: str) -> Dict[str, Any]:
    _me(key, account)
    with _LOCK:
        s = _SPLITS.pop(key, None)
    if s is None:
        raise rooms.Refused(409, NO_SPLIT)
    _end_rooms(key, s)
    return {"ended": True, "groups": len(s["groups"])}


def _end_rooms(key: Tuple[str, str], s: Optional[Dict[str, Any]]) -> None:
    """Review 1 (G52): a split's breakout rooms end with it (their people out, their lines, board and screen with
    them). Only the split was dropped, so a breakout room outlived its end and its parent's close, kept its typed lines
    in this process, and its people could not even leave it (answered as for no breakout)."""
    for b in (s or {}).get("groups", {}):
        rooms.close(room_key(key, b))


def _closed(key: Tuple[str, str]) -> None:
    with _LOCK:
        s = _SPLITS.pop(key, None)
    _end_rooms(key, s)


rooms.on_close(_closed)
