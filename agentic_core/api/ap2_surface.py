"""W3328 (AP-29, P17.28; merged round G35) - THE TRUSTED SURFACE'S SIGNING ROUTE: POST /api/v1/interop/ap2/mandates/sign.

The only path that signs a person's open AP2 mandate (interop/ap2/mandates.sign_open, which refuses every caller that
does not hold SURFACE, held here alone). The body is {claims, approval_id}: the unsigned claims the person approved
with ap2.mandate.sign (HIGH; its args carry the claims and their digest), and the approval's id. With sign-in on the
signer is the signed-in person (never an agent, a model, a peer or a review account); with it off, the platform (the
one person at the console). The page that shows the mandate and asks for the decision is AP-30's (P17.29,
TrustedPayment.tsx, a deterministic page, never A2UI). In simulation only (synthetic, XTS). On the reviewer's floor
(auth/core.py REVIEWER_REFUSED).

W3329 (AP-30, P17.29; merged round G36) - THE TRUSTED SURFACE'S OTHER TWO ROUTES, for the page /payments/trusted
(TrustedPayment.tsx, a deterministic page, never A2UI):
  GET  /api/v1/interop/ap2/surface           the caller's own requests (interop/ap2/flows.surface: fixed vocabulary plus
                                             ids, amounts in minor units, the digests), whether the decision is taken on
                                             the page (sign-in on, through Change Control's review route) or at the
                                             Owner's console (sign-in off: the page decides nothing);
  POST /api/v1/interop/ap2/surface/requests  {claims}: a person asks to sign their own open mandate, which files
                                             ap2.mandate.sign with Change Control (a request, never a decision).
  POST /api/v1/interop/ap2/surface/flows     G44a (FU-2969): {approval_id, idempotency_key, present?, cart?, payment?}:
                                             the person's flow over their own mandate, kept when it was signed
                                             (flows.complete_kept): simulation only (synthetic, XTS), charged once.
The caller is the signed-in person, or the platform with sign-in off; never read from the body. Signing and the flow are
recorded as the person's own act ("signed_by", "present"), so an API key, a script's credential, does neither (G44a
review 2): the platform's one rule of who is a person (owner_ids.person_refusal), read before any id is."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request

from agentic_core.auth.core import get_current_user

router = APIRouter(prefix="/api/v1/interop/ap2", tags=["interop"])
#  the read-only routes (GET), declared for scripts/reviewer_money_census.py; every other route here is on the floor
READ_ONLY: tuple = (("GET", "/api/v1/interop/ap2/surface"),)


def _in_person(user: Optional[dict]) -> None:
    from agentic_core.auth import owner_ids
    why = owner_ids.person_refusal(user)
    if why:
        raise HTTPException(status_code=403, detail=why)


@router.post("/mandates/sign")
async def sign_mandate(request: Request, user: Optional[dict] = Depends(get_current_user)) -> dict:
    from agentic_core.api.agent_commerce import principal_of
    from agentic_core.config import StoreUnavailable
    from agentic_core.interop.ap2 import flows, mandates
    from agentic_core.interop.commerce import types
    try:
        b = types.body(await request.body(), ("claims", "approval_id"))
    except types.Refused as e:
        raise HTTPException(status_code=e.status, detail=str(e)) from None
    _in_person(user)
    principal = principal_of(user)
    try:
        token = mandates.sign_open(b.get("claims"), principal=principal, approval_id=b.get("approval_id"),
                                   surface=mandates.SURFACE)
    except mandates.Refused as e:
        raise HTTPException(status_code=e.status, detail=str(e)) from None
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"Not signed: {e}.") from None
    kept = True
    try:
        flows.keep_signed(b.get("approval_id"), b.get("claims"), token)
    except StoreUnavailable:                            # signed and handed over; not kept, and said so
        kept = False
    return {"mandate": token, "kept": kept, "mode": mandates.MODE, "signed_by": "the person, on the trusted surface",
            "said": "simulation only: stand-in test roots; no real money"}


@router.get("/surface")
async def surface(user: Optional[dict] = Depends(get_current_user)) -> dict:
    from agentic_core.api.agent_commerce import principal_of
    from agentic_core.interop.ap2 import flows
    try:
        return flows.surface(principal_of(user))
    except flows.Refused as e:
        raise HTTPException(status_code=e.status, detail=str(e)) from None


@router.post("/surface/requests")
async def request_mandate(request: Request, user: Optional[dict] = Depends(get_current_user)) -> dict:
    from agentic_core.api.agent_commerce import principal_of
    from agentic_core.config import StoreUnavailable
    from agentic_core.interop.ap2 import flows
    from agentic_core.interop.commerce import types
    try:
        b = types.body(await request.body(), ("claims",))
    except types.Refused as e:
        raise HTTPException(status_code=e.status, detail=str(e)) from None
    principal = principal_of(user)
    filed_by = str(user.get("username")) if isinstance(user, dict) and user.get("username") else None
    try:
        return await flows.request(b.get("claims"), principal=principal, filed_by=filed_by)
    except flows.Refused as e:
        raise HTTPException(status_code=e.status, detail=str(e)) from None
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"Not filed: {e}.") from None


@router.post("/surface/flows")
async def run_flow(request: Request, user: Optional[dict] = Depends(get_current_user)) -> dict:
    from agentic_core.api.agent_commerce import principal_of
    from agentic_core.config import StoreUnavailable
    from agentic_core.interop.ap2 import flows
    from agentic_core.interop.commerce import checkout, types
    try:
        b = types.body(await request.body(), ("approval_id", "idempotency_key", "present", "cart", "payment"))
    except types.Refused as e:
        raise HTTPException(status_code=e.status, detail=str(e)) from None
    _in_person(user)
    try:
        return flows.complete_kept(b.get("approval_id"), principal=principal_of(user),
                                   idempotency_key=b.get("idempotency_key"), present=b.get("present", True),
                                   cart=b.get("cart"), payment=b.get("payment"))
    except (flows.Refused, checkout.Refused) as e:
        raise HTTPException(status_code=e.status, detail=str(e)) from None
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"Not completed: {e}. Nothing was charged.") from None
