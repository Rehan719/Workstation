"""THE NOTIFICATION CENTRE, SERVED (W2205, merged round R04; P9.5 clauses 3-5).

    GET  /api/v1/notifications                 the caller's own notices, newest first (this fetch delivers them)
    GET  /api/v1/notifications/count           the caller's own unread count (the header's bell)
    PUT  /api/v1/notifications/{notice_id}/read     the caller's own notice, read
    POST /api/v1/notifications/{notice_id}/ack      the caller's own notice, acknowledged (kinds that ask only)
    GET  /api/v1/notifications/preferences     the caller's own switches, quiet period and digest
    PUT  /api/v1/notifications/preferences     changed (every kind is off until the person switches it on)

IN THIS ORDER, before anything is read or written: sign-in off answers 423 (SIGNED_OUT: nothing is kept for a person
then); no person 401; a child's account 403 (CHILD_NEVER: a child receives no notice); the hold (HOLD_ID, "the
notification centre"): only the accounts it opens for (the Owner's review accounts, the administrator signed in), every
other account 423 with HELD. Then the caller's own file only: a notice id that is not in it - another person's, or one
that names nothing - is answered NOT_FOUND, the same status, body and headers. An administrator reads only their own.
Nothing here sends anything outside the platform (agentic_core/notifications.py: in-app only).
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from agentic_core import notifications as nt
from agentic_core.auth.core import get_current_user

router = APIRouter(prefix="/api/v1/notifications", tags=["notifications"])

HOLD_ID = nt.HOLD_ID
HELD = ("Held: the notification centre is built and held from the public until every kind's wording has been reviewed and the Owner's dated release. It is open "
        "only to the accounts the hold opens for (hold H45), and this account is not one of them. Nothing was read or "
        "written.")
SIGNED_OUT = ("Sign-in is off, so nothing is kept here: notices are kept only for a signed-in person. Nothing was read "
              "or written.")
CHILD_NEVER = "This is a child's account: a child's account receives no notice. Nothing was read or written."
SIGN_IN = "Sign in to read your notices. Nothing was read or written."
NOT_FOUND = "No notice of yours has that id, so nothing was read or changed."
IN_APP_ONLY = ("Notices are shown here, in the platform, only: nothing is sent by e-mail, push, text message or any "
               "outside service.")


class QuietIn(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    from_: str = Field(..., alias="from", max_length=5)
    to: str = Field(..., max_length=5)
    timezone: str = Field(..., max_length=60)


class DigestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    on: bool
    time: Optional[str] = Field(None, max_length=5)
    kinds: List[str] = Field(default_factory=list, max_length=60)
    timezone: Optional[str] = Field(None, max_length=60)


class PreferencesIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kinds: Optional[Dict[str, bool]] = None
    quiet: Optional[QuietIn] = None
    clear_quiet: bool = False
    digest: Optional[DigestIn] = None


def _signed_in() -> bool:
    from agentic_core.auth.core import auth_enabled
    return auth_enabled()


def _gate(user) -> str:
    """The caller's account id, every check passed; else the refusal (see the module's words)."""
    if not _signed_in():
        raise HTTPException(status_code=423, detail=SIGNED_OUT)
    u = user if isinstance(user, dict) else None
    if not u or not u.get("username") or not u.get("user_id"):
        raise HTTPException(status_code=401, detail=SIGN_IN)
    from agentic_core.auth import core as _core
    if _core.is_child_account(u):
        raise HTTPException(status_code=403, detail=CHILD_NEVER)
    from agentic_core import holds
    if not holds.is_open("H45", u):
        raise HTTPException(status_code=423, detail=HELD)
    from agentic_core.auth import owner_ids
    me = owner_ids.account_id_of(u)
    if not me:
        raise HTTPException(status_code=401, detail=SIGN_IN)
    return me


def _run(fn, *a):
    try:
        return fn(*a)
    except nt.NotYours:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    except nt.Refused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)


@router.get("")
def notices_list(user: dict | None = Depends(get_current_user)):
    """The caller's own notices, newest first; this fetch is what delivers them."""
    me = _gate(user)
    return {"notices": _run(nt.fetch, me), "in_app_only": IN_APP_ONLY}


@router.get("/count")
def notices_count(user: dict | None = Depends(get_current_user)):
    """The caller's own unread count (0: the bell draws no dot)."""
    me = _gate(user)
    return {"unread": _run(nt.count_unread, me)}


@router.get("/preferences")
def preferences_read(user: dict | None = Depends(get_current_user)):
    me = _gate(user)
    return {**_run(nt.get_preferences, me), "in_app_only": IN_APP_ONLY}


@router.put("/preferences")
def preferences_write(body: PreferencesIn, user: dict | None = Depends(get_current_user)):
    """The caller's own switches (merged per kind), quiet period and digest."""
    me = _gate(user)
    change: Dict[str, Any] = {}
    if body.kinds is not None:
        change["kinds"] = dict(body.kinds)
    if body.clear_quiet:
        change["quiet"] = None
    elif body.quiet is not None:
        change["quiet"] = {"from": body.quiet.from_, "to": body.quiet.to, "timezone": body.quiet.timezone}
    if body.digest is not None:
        change["digest"] = {k: v for k, v in body.digest.model_dump().items() if v is not None}
    return {**_run(nt.set_preferences, me, change), "in_app_only": IN_APP_ONLY}


@router.put("/{notice_id}/read")
def notice_read(notice_id: str, user: dict | None = Depends(get_current_user)):
    me = _gate(user)
    return _run(nt.mark_read, me, str(notice_id)[:40])


@router.post("/{notice_id}/ack")
def notice_ack(notice_id: str, user: dict | None = Depends(get_current_user)):
    me = _gate(user)
    return _run(nt.acknowledge, me, str(notice_id)[:40])
