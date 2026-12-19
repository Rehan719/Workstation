"""SCREEN SHARE IN A LIVE ROOM (merged round G52: W1917, P6.8 clause 2; reused by an organisation's meetings, FU-2718).

A person in a room shares their screen with the people in that room only. The screen is a media track the sharer's
browser adds to the peer connections it already has (getDisplayMedia, then a fresh offer through the room's signals):
it goes browser to browser on the platform's own network with host candidates only, exactly as the room's audio does
(rooms.signal refuses any other candidate), and no media server, relay, STUN or TURN server is ever named. This module
keeps only WHO is sharing (an opaque peer id), one at a time per room, so the others' pages know to show it:
  * only a person in the room starts or stops a share (anyone else is answered as for a room they are not in);
  * one share at a time: a second is refused while the first runs, and said;
  * a share stops when its sharer leaves, and everything ends with the room (rooms.on_close).
PROCESS MEMORY: _SHARING (agentic_core/retention.py PROCESS_MEMORY names it); nothing is written to a store, and the
screen's pixels never reach this process.
"""
from __future__ import annotations

import threading
from typing import Any, Dict, Optional, Tuple

from agentic_core.live import rooms

SAID = ("Your screen goes browser to browser to the people in this room only, on the platform's own network (host "
        "candidates only); it is never recorded, never sent to a server and never read by a machine.")
ONE_AT_A_TIME = "Someone in this room is sharing their screen now: one share at a time. Nothing was started."
NOT_YOURS = "You are not sharing your screen in this room, so nothing was stopped."

_LOCK = threading.Lock()
_SHARING: Dict[Tuple[str, str], str] = {}


def _me(key: Tuple[str, str], account: str) -> str:
    pid = rooms.peer_of(key, account)
    if not pid:
        raise rooms.Refused(404, rooms.NOT_IN_ROOM)
    return pid


def state(key: Tuple[str, str], account: str) -> Dict[str, Any]:
    me = _me(key, account)
    with _LOCK:
        who: Optional[str] = _SHARING.get(key)
    return {"sharing": who, "yours": who == me, "said": SAID, "relay": rooms.RELAY_EMPTY,
            "ice_servers": list(rooms.ICE_SERVERS), "host_candidates_only": True}


def start(key: Tuple[str, str], account: str) -> Dict[str, Any]:
    me = _me(key, account)
    with _LOCK:
        who = _SHARING.get(key)
        if who and who != me:
            raise rooms.Refused(409, ONE_AT_A_TIME)
        _SHARING[key] = me
    return state(key, account)


def stop(key: Tuple[str, str], account: str) -> Dict[str, Any]:
    me = _me(key, account)
    with _LOCK:
        if _SHARING.get(key) != me:
            raise rooms.Refused(409, NOT_YOURS)
        _SHARING.pop(key, None)
    return state(key, account)


def _left(key: Tuple[str, str], peer_id: str) -> None:
    with _LOCK:
        if _SHARING.get(key) == peer_id:
            _SHARING.pop(key, None)


def _closed(key: Tuple[str, str]) -> None:
    with _LOCK:
        _SHARING.pop(key, None)


rooms.on_leave(_left)
rooms.on_close(_closed)
