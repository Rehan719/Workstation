"""W3325, W3326 (AP-26, AP-27; P17.25, P17.26; merged round G35) - THE AGENTIC COMMERCE FACADE'S ROUTES, inside this
instance only (/api/v1/interop/commerce/...).

Every route asks who is calling (the router is mounted behind get_current_user). With sign-in on the caller is the
signed-in person; with it off, the platform (the one person at the console). No route takes "who is acting" from the
body. Every POST here is on the reviewer's floor (auth/core.py REVIEWER_REFUSED: a review account never pays, refunds
or disputes), and scripts/reviewer_money_census.py fails when a POST, PUT or DELETE under /api/v1/interop/commerce or
/api/v1/interop/ap2 is neither there nor declared read-only. Bodies are read strictly (no float, 64 KiB at most).
Nothing here is offered to an outside agent, listens, connects, or moves real money (real is refused in every mode
switch combination: interop/commerce/modes.py)."""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Request

from agentic_core.auth.core import get_current_user

router = APIRouter(prefix="/api/v1/interop/commerce", tags=["interop"])
#  the read-only routes (GET), declared for scripts/reviewer_money_census.py; every other route here is on the floor
READ_ONLY = (("GET", "/api/v1/interop/commerce/checkout_sessions/{checkout_session_id}"),
             ("GET", "/api/v1/interop/commerce/orders/{order_id}"),
             ("GET", "/api/v1/interop/commerce/feed"))


def principal_of(user: Optional[dict]) -> Any:
    from agentic_core.auth.core import auth_enabled
    if auth_enabled():
        if not isinstance(user, dict):
            raise HTTPException(status_code=401, detail="Sign in to use checkout.")
        return user
    return "platform"


def refused(e: Exception) -> HTTPException:
    detail = str(e)
    more = getattr(e, "more", None) or {}
    if more:
        detail = {"detail": detail, **more}
    return HTTPException(status_code=int(getattr(e, "status", 409) or 409), detail=detail)


async def _run(fn, *a, **k):
    from agentic_core.config import StoreUnavailable
    from agentic_core.interop.commerce import checkout, modes, types
    try:
        r = fn(*a, **k)
        if hasattr(r, "__await__"):
            r = await r
        return r
    except (checkout.Refused, types.Refused) as e:
        raise refused(e) from None
    except modes.Refused as e:
        raise HTTPException(status_code=409 if "mode" in str(e) else 422, detail=str(e)) from None
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"Not done: {e}. Nothing was changed.") from None


@router.post("/checkout_sessions")
async def create_session(request: Request, user: Optional[dict] = Depends(get_current_user)) -> dict:
    from agentic_core.interop.commerce import checkout
    return await _run(checkout.create, await request.body(), principal=principal_of(user))


@router.get("/checkout_sessions/{checkout_session_id}")
async def get_session(checkout_session_id: str, user: Optional[dict] = Depends(get_current_user)) -> dict:
    from agentic_core.interop.commerce import checkout
    return await _run(checkout.get, checkout_session_id, principal=principal_of(user))


@router.post("/checkout_sessions/{checkout_session_id}")
async def update_session(checkout_session_id: str, request: Request,
                         user: Optional[dict] = Depends(get_current_user)) -> dict:
    from agentic_core.interop.commerce import checkout
    return await _run(checkout.update, checkout_session_id, await request.body(), principal=principal_of(user))


@router.post("/checkout_sessions/{checkout_session_id}/complete")
async def complete_session(checkout_session_id: str, request: Request,
                           user: Optional[dict] = Depends(get_current_user)) -> dict:
    from agentic_core.interop.commerce import checkout
    return await _run(checkout.complete, checkout_session_id, await request.body(), principal=principal_of(user),
                      user=user)


@router.post("/checkout_sessions/{checkout_session_id}/cancel")
async def cancel_session(checkout_session_id: str, request: Request,
                         user: Optional[dict] = Depends(get_current_user)) -> dict:
    from agentic_core.interop.commerce import checkout
    return await _run(checkout.cancel, checkout_session_id, await request.body(), principal=principal_of(user))


@router.get("/orders/{order_id}")
async def get_order(order_id: str, user: Optional[dict] = Depends(get_current_user)) -> dict:
    from agentic_core.interop.commerce import orders
    return await _run(orders.get, order_id, principal=principal_of(user))


@router.post("/orders/{order_id}/refunds")
async def refund_order(order_id: str, request: Request, user: Optional[dict] = Depends(get_current_user)) -> dict:
    from agentic_core.interop.commerce import refunds
    return await _run(refunds.refund, order_id, await request.body(), principal=principal_of(user))


@router.post("/disputes")
async def open_dispute(request: Request, user: Optional[dict] = Depends(get_current_user)) -> dict:
    from agentic_core.interop.commerce import disputes
    return await _run(disputes.open_dispute, await request.body(), principal=principal_of(user))


@router.post("/disputes/{dispute_id}/state")
async def move_dispute(dispute_id: str, request: Request, user: Optional[dict] = Depends(get_current_user)) -> dict:
    from agentic_core.interop.commerce import disputes
    return await _run(disputes.move, dispute_id, await request.body(), principal=principal_of(user))


@router.get("/feed")
async def product_feed(merchant: str = "", user: Optional[dict] = Depends(get_current_user)) -> dict:
    from agentic_core.interop.commerce import feed
    principal_of(user)
    return await _run(feed.feed, merchant)
