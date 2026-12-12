"""THE ACCESS GRANT ROUTES (W3104, merged round G08; P16.33). Every act is a signed-in person's
(agentic_core/auth/access_grants.py says who may make each, and why no machine can):

  POST /api/v1/access-grants/requests              an administrator asks a customer for access (up to 7 days)
  POST /api/v1/access-grants/{id}/consent          the customer (the entity's owner) consents or declines
  POST /api/v1/access-grants/break-glass           an administrator's emergency access: read only, up to 4 hours,
                                                   the customer alerted, the Board's review afterwards
  POST /api/v1/access-grants/{id}/revoke           the customer, or the grantee, ends a grant now
  GET  /api/v1/access-grants/entity/{vsb_id}       the customer's own view: every grant and every access logged
  GET  /api/v1/access-grants/mine                  an administrator's own grants and the reviews waiting
No route amends, widens or extends a grant. The Board ratifies or refuses an emergency access on the Board's own path
(review 1 of G08: POST /api/v1/board/ratifications/access/{id}, agentic_core/api/board.py), never here."""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException

from agentic_core.auth.core import get_current_user

router = APIRouter(prefix="/api/v1/access-grants", tags=["Access grants (P16.33)"])


def _call(fn, *a):
    from agentic_core.auth import access_grants as AG
    try:
        return fn(*a)
    except AG.Refused as e:
        raise HTTPException(status_code=e.status, detail=str(e)) from None


def _body(body: Any, *keys: str) -> Dict[str, Any]:
    if not isinstance(body, dict) or set(body) - set(keys):
        raise HTTPException(status_code=422, detail=f"the request names only: {', '.join(keys)}")
    return body


@router.post("/requests")
async def ask(body: Dict[str, Any], user: dict | None = Depends(get_current_user)) -> dict:
    from agentic_core.auth import access_grants as AG
    b = _body(body, "entity", "record_kinds", "op", "purpose", "reason", "days")
    return AG.shown(_call(AG.request, user, b.get("entity"), b.get("record_kinds"), b.get("op"), b.get("purpose"),
                          b.get("reason"), b.get("days")))


@router.post("/{grant_id}/consent")
async def consent(grant_id: str, body: Dict[str, Any], user: dict | None = Depends(get_current_user)) -> dict:
    from agentic_core.auth import access_grants as AG
    b = _body(body, "consent")
    if b.get("consent") not in ("yes", "no"):
        raise HTTPException(status_code=422, detail="consent is yes or no")
    return AG.shown(_call(AG.consent, user, grant_id, b["consent"] == "yes"))


@router.post("/break-glass")
async def emergency(body: Dict[str, Any], user: dict | None = Depends(get_current_user)) -> dict:
    from agentic_core.auth import access_grants as AG
    b = _body(body, "entity", "record_kinds", "purpose", "reason", "hours")
    return AG.shown(_call(AG.break_glass, user, b.get("entity"), b.get("record_kinds"), b.get("purpose"),
                          b.get("reason"), b.get("hours")))


@router.post("/{grant_id}/revoke")
async def revoke(grant_id: str, user: dict | None = Depends(get_current_user)) -> dict:
    from agentic_core.auth import access_grants as AG
    return AG.shown(_call(AG.revoke, user, grant_id))


@router.get("/entity/{vsb_id}")
async def customer_view(vsb_id: str, user: dict | None = Depends(get_current_user)) -> dict:
    from agentic_core.auth import access_grants as AG
    return _call(AG.view, user, vsb_id)


@router.get("/mine")
async def mine(user: dict | None = Depends(get_current_user)) -> dict:
    from agentic_core.auth import access_grants as AG
    return _call(AG.mine, user)
