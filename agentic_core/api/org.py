"""AN ENTITY'S ORGANISATION VIEW, SERVED (W2203, merged round R02; P9.3 clauses 4-5).

    GET /api/v1/org/{vsb_id}/view     the entity's seats and terms, its AI seats and what each can run, open
                                      assignments by seat, vacancies and service identities (agentic_core/org/view.py)

MEMBERS ONLY (agentic_core/org/membership.py, W2202): the entity's owner and the holders of its appointed fills. Every
other caller - another entity's owner, a person whose fill ended, and an administrator who holds no seat in it - is
answered exactly as for an id that names no entity (404, the same words as GET /api/v1/people/{vsb_id}/seats gives),
never with a 403 that would say the entity exists. Then the hold: with sign-in on the view, which shows the seats of
hold H26, answers only the Owner's review accounts (agentic_core/api/people.py's gate_h26), every other account 423.
With sign-in off it answers the Owner, the single user.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from agentic_core.auth.core import get_current_user

router = APIRouter(prefix="/api/v1/org", tags=["organisation"])


@router.get("/{vsb_id}/view")
async def organisation_view(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """The organisation view, for a member of the entity only (404 to anyone else, as for no entity; then H26)."""
    from agentic_core.api import people
    from agentic_core.config import StoreUnavailable
    from agentic_core.org import membership, view
    u = user if isinstance(user, dict) else None
    vid = str(vsb_id)[:120]
    vsb = membership.entity_record(vid)
    try:
        member = vsb is not None and membership.is_member(u, vid)
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was written.")
    if not member:
        raise HTTPException(status_code=404, detail=people.NOT_YOURS.format(vsb_id=str(vsb_id)[:80]))
    people.gate_h26(u)
    return view.view(vid, vsb, people._viewer(vsb, u))
