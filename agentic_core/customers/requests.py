"""AN ENTITY'S REQUEST QUEUE (merged round G56: W1926, P6.15 clause 1; FU-2835).

A customer's request is opened against one of the entity's own customers and moves along NEXT (open, in progress,
answered, closed), one step at a time; each move is a second record on its history and nothing recorded is changed or
removed. The queue is the requests not closed, oldest first. A request is looked up only in its entity's own file
(records.py): a second entity's request id names nothing here. Closing a request makes no rating: a rating is only what
the customer gave (ratings.py)."""
from __future__ import annotations

import uuid
from typing import Any, Dict, List

from agentic_core.config import store_lock
from agentic_core.customers import records as _rc
from agentic_core.customers.records import CustomerRefused

STATES = ("open", "in_progress", "answered", "closed")
NEXT = {"open": ("in_progress", "answered", "closed"), "in_progress": ("answered", "closed"),
        "answered": ("closed", "in_progress"), "closed": ()}


def request_of(doc: Dict[str, Any], request_id: Any) -> Dict[str, Any]:
    r = doc["requests"].get(request_id) if isinstance(request_id, str) and _rc._ID.fullmatch(request_id) else None
    if not isinstance(r, dict):
        raise CustomerRefused("No such request of this entity.", 404)
    return r


def open_request(vsb_id: str, customer_id: Any, what: Any, who: str) -> Dict[str, Any]:
    at = _rc.now()
    rec = {"request_id": "rq-" + uuid.uuid4().hex[:12], "vsb_id": vsb_id, "customer_id": customer_id,
           "what": _rc.text(what, "what"), "state": "open", "opened_at": at, "recorded_by": str(who or "")[:120],
           "history": [{"state": "open", "at": at, "by": str(who or "")[:120]}], "rating": None}
    with store_lock(_rc.path(vsb_id)):
        doc = _rc.read(vsb_id)
        _rc.customer_of(doc, customer_id)
        if len(doc["requests"]) >= _rc.REQUESTS_MOST:
            raise CustomerRefused(f"This entity holds {_rc.REQUESTS_MOST} requests, the most it keeps.", 409)
        #  the order it was opened in, so two requests opened in the same second keep their order in the queue
        rec["seq"] = 1 + max((int(r.get("seq") or 0) for r in doc["requests"].values()), default=0)
        doc["requests"][rec["request_id"]] = rec
        _rc.write(vsb_id, doc)
    return rec


def move(vsb_id: str, request_id: Any, to: Any, who: str, note: Any = None) -> Dict[str, Any]:
    if to not in STATES:
        raise CustomerRefused(f"A request's state is one of {', '.join(STATES)}.", field="to")
    step = {"state": to, "at": _rc.now(), "by": str(who or "")[:120],
            "note": _rc.text(note, "note", need=False)}
    with store_lock(_rc.path(vsb_id)):
        doc = _rc.read(vsb_id)
        r = request_of(doc, request_id)
        if to not in NEXT[r["state"]]:
            allowed = ", ".join(NEXT[r["state"]]) or "none (it is closed)"
            raise CustomerRefused(f"A request that is {r['state']} moves next to {allowed}, not to '{to}'.", 409, "to")
        r["history"].append(step)
        r["state"] = to
        _rc.write(vsb_id, doc)
    return r


def _order(r: Dict[str, Any]):
    return (str(r.get("opened_at")), int(r.get("seq") or 0), str(r.get("request_id")))


def queue_of(doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    return sorted((r for r in doc["requests"].values() if r.get("state") != "closed"), key=_order)


def requests_of(doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    return sorted(doc["requests"].values(), key=_order)
