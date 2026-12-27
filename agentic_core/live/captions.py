"""TYPED LINES IN A LIVE ROOM: IN-SESSION CHAT AND CAPTIONS TYPED BY PEOPLE (merged round G52: W1916, P6.8 clause 1's
in-session chat; W1917, P6.8 clause 2's captions typed by people).

  * A line is typed by a PERSON in the room: an AI's peer is refused ("captions are typed by people"), and no route or
    function here takes audio, a recording or a machine's transcript. A caption is a person's words, labelled
    "typed by a person"; nothing transcribes speech (X16's live transcription is held under H15: no engine is called).
  * NOT VERIFIED (G52 review 2, FU-2897, the Owner's standing ruling "go with the recommendation"): every line is the
    typist's own words, labelled with the role of who typed it (the caller's domain names it: "the teacher", "a
    learner") and "not verified", and is never presented as Qur'an text. A verse in a session is shown only from its
    verified source by its id (a shared material); nothing here composes, alters or checks Arabic, and no AI types.
  * A line goes to the people in that room only, carries the opaque peer id of who typed it (never an account), and is
    at most LINE_CAP characters on one line. The caller's domain may refuse a text (text_check).
  * The last KEEP lines of a room are kept in this process while the room is open; they end with the room
    (rooms.on_close), and an erasure takes the person's own lines out (rooms.on_forget). Nothing is written to a store,
    recorded, summarised or sent to a model.
PROCESS MEMORY: _LINES (agentic_core/retention.py PROCESS_MEMORY names it).
"""
from __future__ import annotations

import re
import threading
from collections import deque
from typing import Any, Callable, Dict, List, Optional, Tuple

from agentic_core.live import rooms

KINDS = ("chat", "caption")
LINE_CAP = 500
KEEP = 300
NOT_VERIFIED = "not verified: the typist's own words, never Qur'an text"


def label(role: Optional[str] = None) -> str:
    """The label a typed line carries: who typed it, by role only, and that it is not verified (FU-2897)."""
    return f"typed by {role or 'a person'}; {NOT_VERIFIED}"


LABEL = label()
BY_PEOPLE = "Captions and chat are typed by people only: an AI's seat types nothing here. Nothing was sent."
BAD_LINE = f"A line is one line of 1 to {LINE_CAP} characters, a chat line or a caption. Nothing was sent."
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")

_LOCK = threading.Lock()
_LINES: Dict[Tuple[str, str], Dict[str, Any]] = {}


def say(key: Tuple[str, str], account: str, kind: str, text: Any,
        text_check: Optional[Callable[[str], Optional[str]]] = None, role: Optional[str] = None) -> Dict[str, Any]:
    me = next((m for m in rooms.members(key) if m["account"] == account), None)
    if me is None:
        raise rooms.Refused(404, rooms.NOT_IN_ROOM)
    if me["kind"] != "person":
        raise rooms.Refused(403, BY_PEOPLE)
    if kind not in KINDS or not isinstance(text, str) or not text.strip() or len(text) > LINE_CAP or _CONTROL.search(
            text):
        raise rooms.Refused(422, BAD_LINE)
    if text_check:
        why = text_check(text)
        if why:
            raise rooms.Refused(422, why)
    with _LOCK:
        r = _LINES.setdefault(key, {"seq": 0, "lines": deque(maxlen=KEEP)})
        r["seq"] += 1
        line = {"seq": r["seq"], "kind": kind, "text": text.strip(), "by": me["peer_id"], "author_role": role or "a person",
                "verified": False, "label": label(role)}
        r["lines"].append(line)
        return dict(line)


def read(key: Tuple[str, str], account: str, since: int = 0) -> Dict[str, Any]:
    pid = rooms.peer_of(key, account)
    if not pid:
        raise rooms.Refused(404, rooms.NOT_IN_ROOM)
    with _LOCK:
        r = _LINES.get(key) or {"seq": 0, "lines": []}
        return {"seq": r["seq"], "lines": [dict(x) for x in r["lines"] if x["seq"] > int(since)], "you": pid,
                "label": LABEL}


def typed_by(account: str) -> List[Dict[str, Any]]:
    """The lines this person typed in every room of this process they are in now: what _forget would take (G186 review 2)."""
    with _LOCK:
        keys = list(_LINES)
    out = []
    for key in keys:
        pid = rooms.peer_of(key, account)
        with _LOCK:
            out += [{k: x[k] for k in ("kind", "text", "author_role", "label")} for x in (_LINES.get(key) or {}).get("lines", ())
                    if pid and x["by"] == pid]
    return out


def _forget(key: Tuple[str, str], peer_id: str) -> None:
    with _LOCK:
        r = _LINES.get(key)
        if r:
            r["lines"] = deque((x for x in r["lines"] if x["by"] != peer_id), maxlen=KEEP)


def _closed(key: Tuple[str, str]) -> None:
    with _LOCK:
        _LINES.pop(key, None)


rooms.on_forget(_forget)
rooms.on_close(_closed)
