"""THE WHITEBOARD AND SHARED MATERIALS OF A LIVE ROOM (merged round G52: W1917, P6.8 clause 2; the whiteboard reused by
an organisation's meetings, FU-2718).

A room's whiteboard is drawn by the people in that room and read by them only: it never leaves the room's scope.
  * ITEMS: a stroke (2 to POINTS_CAP points, each a pair of numbers from 0 to 1, a colour from COLOURS, a width from 1
    to 8) or a line of text (1 to TEXT_CAP characters, one line, no control characters) placed at a point. Anything
    else is refused and nothing is drawn. The caller's domain may refuse a text too (text_check; the Quran platform
    passes none since FU-2897's ruling). A text item is the
    writer's own words: it carries the writer's role and "not verified" (captions.label; FU-2897, the Owner's standing
    ruling) and is never presented as Qur'an text - a verse is shown only from its verified source as a material.
  * Each item carries the opaque peer id of who drew it, never an account. A board holds at most ITEM_CAP items over
    at most PAGES_CAP pages; a new page is the caller's domain's to allow (a teaching session's teacher).
  * SHARED MATERIALS: a reference the caller's domain has resolved inside the room's own scope (resolve: the teaching
    session's own circle and the named sources only), listed to the room's people only. Nothing is fetched here.
  * Nothing here is recorded, sent to a model or written to a store. The board ends with the room (rooms.on_close); an
    erasure takes the person's own items out (rooms.on_forget).
PROCESS MEMORY: _BOARDS (agentic_core/retention.py PROCESS_MEMORY names it).
"""
from __future__ import annotations

import json
import math
import re
import threading
from typing import Any, Callable, Dict, List, Optional, Tuple

from agentic_core.live import captions, rooms

COLOURS = ("ink", "accent", "highlight", "vital")
POINTS_CAP = 400
TEXT_CAP = 200
ITEM_CAP = 2000
PAGES_CAP = 20
MATERIALS_CAP = 40
SAID = ("This whiteboard is drawn and read by the people in this room only; it is not recorded, not sent to a model, "
        "and it ends when the room closes.")
BAD_ITEM = ("A whiteboard item is a stroke (2 to {p} points, each two numbers from 0 to 1, a colour and a width from 1 "
            "to 8) or one line of text (1 to {t} characters) at a point. Nothing was drawn.").format(p=POINTS_CAP,
                                                                                                    t=TEXT_CAP)
FULL = f"This whiteboard holds at most {ITEM_CAP} items; start a new page. Nothing was drawn."
PAGES_FULL = f"This whiteboard holds at most {PAGES_CAP} pages. No page was added."
MATERIALS_FULL = f"This room lists at most {MATERIALS_CAP} shared materials. Nothing was shared."
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")

_LOCK = threading.Lock()
_BOARDS: Dict[Tuple[str, str], Dict[str, Any]] = {}


def _me(key: Tuple[str, str], account: str) -> str:
    pid = rooms.peer_of(key, account)
    if not pid:
        raise rooms.Refused(404, rooms.NOT_IN_ROOM)
    return pid


def _board(key: Tuple[str, str]) -> Dict[str, Any]:
    b = _BOARDS.get(key)
    if b is None:
        b = {"pages": [[]], "seq": 0, "materials": []}
        _BOARDS[key] = b
    return b


def _unit(v: Any) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)) or not 0 <= v <= 1:
        raise rooms.Refused(422, BAD_ITEM)
    return round(float(v), 4)


def _point(p: Any) -> List[float]:
    if not isinstance(p, (list, tuple)) or len(p) != 2:
        raise rooms.Refused(422, BAD_ITEM)
    return [_unit(p[0]), _unit(p[1])]


def clean(item: Any, text_check: Optional[Callable[[str], Optional[str]]] = None,
          role: Optional[str] = None) -> Dict[str, Any]:
    """The item as kept, or a refusal: only the fields named above, each checked."""
    if not isinstance(item, dict):
        raise rooms.Refused(422, BAD_ITEM)
    kind = item.get("kind")
    if kind == "stroke" and set(item) <= {"kind", "points", "colour", "width"}:
        pts = item.get("points")
        if not isinstance(pts, list) or not 2 <= len(pts) <= POINTS_CAP:
            raise rooms.Refused(422, BAD_ITEM)
        w = item.get("width", 2)
        if item.get("colour", "ink") not in COLOURS or isinstance(w, bool) or not isinstance(w, int) or not 1 <= w <= 8:
            raise rooms.Refused(422, BAD_ITEM)
        return {"kind": "stroke", "points": [_point(p) for p in pts], "colour": item.get("colour", "ink"), "width": w}
    if kind == "text" and set(item) <= {"kind", "text", "at", "colour"}:
        t = item.get("text")
        if not isinstance(t, str) or not t.strip() or len(t) > TEXT_CAP or _CONTROL.search(t):
            raise rooms.Refused(422, BAD_ITEM)
        if item.get("colour", "ink") not in COLOURS:
            raise rooms.Refused(422, BAD_ITEM)
        if text_check:
            why = text_check(t)
            if why:
                raise rooms.Refused(422, why)
        return {"kind": "text", "text": t.strip(), "at": _point(item.get("at")), "colour": item.get("colour", "ink"),
                "author_role": role or "a person", "verified": False, "label": captions.label(role)}
    raise rooms.Refused(422, BAD_ITEM)


def draw(key: Tuple[str, str], account: str, item: Any,
         text_check: Optional[Callable[[str], Optional[str]]] = None, role: Optional[str] = None) -> Dict[str, Any]:
    me = _me(key, account)
    kept = clean(item, text_check, role)
    with _LOCK:
        b = _board(key)
        if sum(len(p) for p in b["pages"]) >= ITEM_CAP:
            raise rooms.Refused(409, FULL)
        b["seq"] += 1
        kept.update({"seq": b["seq"], "by": me})
        b["pages"][-1].append(kept)
        return {"drawn": True, "seq": b["seq"], "page": len(b["pages"])}


def new_page(key: Tuple[str, str], account: str) -> Dict[str, Any]:
    _me(key, account)
    with _LOCK:
        b = _board(key)
        if len(b["pages"]) >= PAGES_CAP:
            raise rooms.Refused(409, PAGES_FULL)
        b["pages"].append([])
        b["seq"] += 1
        return {"page": len(b["pages"]), "seq": b["seq"]}


def read(key: Tuple[str, str], account: str, since: int = 0) -> Dict[str, Any]:
    """The current page's items after `since` (0: the whole page), the page's number and the board's sequence."""
    _me(key, account)
    with _LOCK:
        b = _BOARDS.get(key) or {"pages": [[]], "seq": 0, "materials": []}
        page = b["pages"][-1]
        return {"page": len(b["pages"]), "seq": b["seq"], "items": [dict(i) for i in page if i["seq"] > int(since)],
                "colours": list(COLOURS), "said": SAID}


def share_material(key: Tuple[str, str], account: str, shown: Dict[str, Any]) -> Dict[str, Any]:
    """A material the caller's domain has already resolved inside the room's scope, listed for the room."""
    me = _me(key, account)
    with _LOCK:
        b = _board(key)
        if len(b["materials"]) >= MATERIALS_CAP:
            raise rooms.Refused(409, MATERIALS_FULL)
        b["seq"] += 1
        m = {**shown, "seq": b["seq"], "by": me}
        b["materials"].append(m)
        return dict(m)


def materials(key: Tuple[str, str], account: str) -> List[Dict[str, Any]]:
    _me(key, account)
    with _LOCK:
        return [dict(m) for m in (_BOARDS.get(key) or {}).get("materials", [])]


def drawn_by(account: str) -> List[Dict[str, Any]]:
    """What this person drew, wrote or shared on every board of this process they are at now: what _forget would take
    (G186 review 2)."""
    with _LOCK:
        keys = list(_BOARDS)
    out = []
    for key in keys:
        pid = rooms.peer_of(key, account)
        with _LOCK:
            b = _BOARDS.get(key) or {}
            out += [{k: v for k, v in x.items() if k not in ("by", "seq")} for part in [*b.get("pages", ()), b.get("materials", ())]
                    for x in part if pid and x.get("by") == pid]
    return json.loads(json.dumps(out))


def _forget(key: Tuple[str, str], peer_id: str) -> None:
    with _LOCK:
        b = _BOARDS.get(key)
        if b:
            b["pages"] = [[i for i in p if i.get("by") != peer_id] for p in b["pages"]]
            b["materials"] = [m for m in b["materials"] if m.get("by") != peer_id]


def _closed(key: Tuple[str, str]) -> None:
    with _LOCK:
        _BOARDS.pop(key, None)


rooms.on_forget(_forget)
rooms.on_close(_closed)
