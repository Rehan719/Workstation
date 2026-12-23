"""The routes of an entity's customers (merged round G56: W1926, P6.15), mounted once in app_mvp.py under the entity
routes' prefix, so each sits under /api/v1/vsb/{vsb_id}/customers. Each is the entity's owner's or an
administrator's (_require_vsb_access: another person meets the 404 of an id that names nothing); a write is a person's
(a loop principal, a machine name or an API key is refused 403). A customer or request id is looked up only in the
entity named in the path: a second entity reads none of the first's."""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict

from agentic_core.auth.core import get_current_user
from agentic_core.config import StoreUnavailable
from agentic_core.customers import ratings as _rt
from agentic_core.customers import records as _rc
from agentic_core.customers import requests as _rq

router = APIRouter()
UNNAMED = "the Owner (sign-in off)"


def _entity(vsb_id: str, user) -> None:
    from agentic_core.api.vsb import _require_vsb_access
    _require_vsb_access(vsb_id, user if isinstance(user, dict) else None)


def _person(user) -> str:
    from agentic_core.auth import owner_ids as _oi
    from agentic_core.auth.core import auth_enabled
    u = user if isinstance(user, dict) else None
    why = _oi.person_refusal(u)
    if why:
        raise HTTPException(status_code=403, detail=why)
    return (_oi.account_id_of(u) if auth_enabled() else None) or UNNAMED


def _http(e: Exception) -> HTTPException:
    if isinstance(e, _rc.CustomerRefused):
        return HTTPException(status_code=e.status, detail=({"field": e.field, "message": str(e)} if e.field
                                                           else str(e)))
    return HTTPException(status_code=503, detail=f"{e}. Nothing was shown or written rather than a guess.")


class RequestOpen(BaseModel):
    model_config = ConfigDict(extra="forbid")
    what: str = ""


class RequestMove(BaseModel):
    model_config = ConfigDict(extra="forbid")
    to: str = ""
    note: Optional[str] = None


@router.get("/{vsb_id}/customers")
async def entity_customers(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """W1926 - this entity's own customers (made-up parties), its request queue and the ratings customers gave."""
    _entity(vsb_id, user)
    try:
        return _rc.listing(vsb_id)
    except (_rc.CustomerRefused, StoreUnavailable) as e:
        raise _http(e) from None


@router.post("/{vsb_id}/customers")
async def add_customer(vsb_id: str, body: Dict[str, Any], user: dict | None = Depends(get_current_user)):
    """W1926 - a made-up customer of this entity (made_up: true, or refused)."""
    _entity(vsb_id, user)
    who = _person(user)
    try:
        return {"customer": _rc.add(vsb_id, body, who), "said": _rc.SAID}
    except (_rc.CustomerRefused, StoreUnavailable) as e:
        raise _http(e) from None


@router.post("/{vsb_id}/customers/{customer_id}/erase")
async def erase_customer(vsb_id: str, customer_id: str, confirm: Optional[str] = None,
                         user: dict | None = Depends(get_current_user)):
    """FU-2922 (merged round G71) - one customer's record erased: their name, note and words blanked and a tombstone
    left; asked by the customer's name typed back (confirm, W1797). Nothing is deleted."""
    _entity(vsb_id, user)
    who = _person(user)
    try:
        got = _rc.erase_customer(vsb_id, customer_id, confirm, who)
    except (_rc.CustomerRefused, StoreUnavailable) as e:
        raise _http(e) from None
    return {**got, "erased": True, "said": ("The customer's name, note and words were blanked; the record keeps its "
                                            "place, and the scores they gave stay counted. Nothing was deleted.")}


@router.get("/{vsb_id}/customers/requests")
async def customer_requests(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """W1926 - this entity's requests, and the queue: those not closed, oldest first."""
    _entity(vsb_id, user)
    try:
        doc = _rc.read(vsb_id)
        return {"vsb_id": vsb_id, "requests": _rq.requests_of(doc), "queue": _rq.queue_of(doc),
                "ratings": _rt.summary_of(doc), "said": _rc.SAID}
    except (_rc.CustomerRefused, StoreUnavailable) as e:
        raise _http(e) from None


@router.post("/{vsb_id}/customers/{customer_id}/requests")
async def open_customer_request(vsb_id: str, customer_id: str, req: RequestOpen,
                                user: dict | None = Depends(get_current_user)):
    """W1926 - a request from one of this entity's own customers, opened in its queue."""
    _entity(vsb_id, user)
    who = _person(user)
    try:
        return {"request": _rq.open_request(vsb_id, customer_id, req.what, who), "said": _rc.SAID}
    except (_rc.CustomerRefused, StoreUnavailable) as e:
        raise _http(e) from None


@router.post("/{vsb_id}/customers/requests/{request_id}/move")
async def move_customer_request(vsb_id: str, request_id: str, req: RequestMove,
                                user: dict | None = Depends(get_current_user)):
    """W1926 - one step of a request (open, in progress, answered, closed); closing it makes no rating."""
    _entity(vsb_id, user)
    who = _person(user)
    try:
        return {"request": _rq.move(vsb_id, request_id, req.to, who, req.note), "said": _rc.SAID}
    except (_rc.CustomerRefused, StoreUnavailable) as e:
        raise _http(e) from None


@router.post("/{vsb_id}/customers/requests/{request_id}/rating")
async def give_customer_rating(vsb_id: str, request_id: str, body: Dict[str, Any],
                               user: dict | None = Depends(get_current_user)):
    """W1926 - the rating the customer gave (1 to 5, the date and how they gave it), recorded as given; never
    inferred."""
    _entity(vsb_id, user)
    who = _person(user)
    try:
        return {"request": _rt.give(vsb_id, request_id, body, who), "said": _rt.NEVER_INFERRED}
    except (_rc.CustomerRefused, StoreUnavailable) as e:
        raise _http(e) from None
