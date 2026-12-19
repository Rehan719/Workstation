"""W3328 (AP-29, P17.28; merged round G35) - THE TRUSTED SURFACE'S SIGNING ROUTE: POST /api/v1/interop/ap2/mandates/sign.

The only path that signs a person's open AP2 mandate (interop/ap2/mandates.sign_open, which refuses every caller that
does not hold SURFACE, held here alone). The body is {claims, approval_id}: the unsigned claims the person approved
with ap2.mandate.sign (HIGH; its args carry the claims and their digest), and the approval's id. With sign-in on the
signer is the signed-in person (never an agent, a model, a peer or a review account); with it off, the platform (the
one person at the console). The page that shows the mandate and asks for the decision is AP-30's (P17.29,
TrustedPayment.tsx, a deterministic page, never A2UI). In simulation only (synthetic, XTS). On the reviewer's floor
(auth/core.py REVIEWER_REFUSED)."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request

from agentic_core.auth.core import get_current_user

router = APIRouter(prefix="/api/v1/interop/ap2", tags=["interop"])
READ_ONLY: tuple = ()


@router.post("/mandates/sign")
async def sign_mandate(request: Request, user: Optional[dict] = Depends(get_current_user)) -> dict:
    from agentic_core.api.agent_commerce import principal_of
    from agentic_core.config import StoreUnavailable
    from agentic_core.interop.ap2 import mandates
    from agentic_core.interop.commerce import types
    try:
        b = types.body(await request.body(), ("claims", "approval_id"))
    except types.Refused as e:
        raise HTTPException(status_code=e.status, detail=str(e)) from None
    principal = principal_of(user)
    try:
        token = mandates.sign_open(b.get("claims"), principal=principal, approval_id=b.get("approval_id"),
                                   surface=mandates.SURFACE)
    except mandates.Refused as e:
        raise HTTPException(status_code=e.status, detail=str(e)) from None
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"Not signed: {e}.") from None
    return {"mandate": token, "mode": mandates.MODE, "signed_by": "the person, on the trusted surface",
            "said": "simulation only: stand-in test roots; no real money"}
