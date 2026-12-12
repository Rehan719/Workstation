"""W1958 (P6.19; W1958 and W1959 as one round) - CHILD MODE AND THE GUARDIAN'S PAGE, under /api/v1/child-mode.

The child's own screen (home, ask, recording, tell someone) answers only a made-up child's review account in child mode
(agentic_core/auth/child_accounts.child_of); the guardian's page (the consent record, each AI feature's switch, keeping
recordings, withdrawal) answers only that child's guardian, an adult review account; the safeguarding queue answers the
administrator, the Owner's account (the Owner is the named safeguarding lead, W3402). Every other account is refused 403 with the sentence, and with
sign-in off there is no child at all (404). Nothing here grants anything: no account is made or changed but the
guardian's own switches and withdrawal. A child account reaches no route outside this prefix and the children's tools
(core.child_may_call), so no adult it does not know can reach it.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from agentic_core.auth import child_accounts as ca
from agentic_core.auth.core import auth_enabled, get_current_user, require_admin

router = APIRouter(prefix="/api/v1/child-mode", tags=["child-mode"])
RECORDING_MOST = 4 * 1024 * 1024            # a recording larger than this is refused unread
_UNREAD = "The child-mode store could not be read whole, so nothing was shown or changed."


def _refused(exc: Exception, code: int = 403):
    return HTTPException(status_code=code, detail=str(exc))


def _preview(user) -> bool:
    """W3400 (P6.21) - the Owner's local preview looks as one of its made-up people (this process only): the child's
    and the guardian's screens are shown with the made-up child, never an account. Preview off: False."""
    from agentic_core import preview as _pv3400
    return _pv3400.is_preview_person(user)


def _child(user) -> dict:
    if not auth_enabled() and not _preview(user):
        raise HTTPException(status_code=404, detail="With sign-in off there is no child account.")
    if not isinstance(user, dict):
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        return ca.child_of(user)
    except ca.NotChildMode as exc:
        raise _refused(exc) from None
    except (OSError, ValueError):
        raise HTTPException(status_code=503, detail=_UNREAD) from None


def _guardian(user) -> dict:
    if not auth_enabled() and not _preview(user):
        raise HTTPException(status_code=404, detail="With sign-in off there is no child account.")
    if not isinstance(user, dict):
        raise HTTPException(status_code=401, detail="Not authenticated")
    return user


def _run(fn, *a):
    try:
        return fn(*a)
    except ca.NotChildMode as exc:
        raise _refused(exc) from None
    except (OSError, ValueError):
        raise HTTPException(status_code=503, detail=_UNREAD) from None


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)


class TellRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=ca.TELL_MOST)
    page: str = Field("", max_length=ca.PAGE_MOST)


class SwitchRequest(BaseModel):
    on: bool


class WithdrawRequest(BaseModel):
    display_name: str = Field(..., min_length=1, max_length=80)     # typed again, so a withdrawal is meant


@router.get("/home")
async def child_home(user: dict | None = Depends(get_current_user)):
    """The child's own screen: the five tools, the learning features (each labelled, each coming until its round
    lands), tell someone and the urgent routes. No ranking, streaks or nudges."""
    acct = _child(user if isinstance(user, dict) else None)
    return _run(ca.home, acct)


@router.post("/ask")
async def child_ask(req: AskRequest, user: dict | None = Depends(get_current_user)):
    """AI Ask-a-Scholar in child mode: a question about the child's own case goes to a person; nothing typed is kept."""
    acct = _child(user if isinstance(user, dict) else None)
    return _run(ca.ask, acct, req.question)


@router.post("/recording")
async def child_recording(request: Request, user: dict | None = Depends(get_current_user)):
    """Recitation scoring in child mode: the recording is read here, on this machine, and not kept unless the
    guardian switched keeping on."""
    acct = _child(user if isinstance(user, dict) else None)
    if _preview(user):                      # W3400 - in preview the recording stays in the tab: not one byte is read
        from agentic_core import preview as _pv3400
        raise HTTPException(status_code=409, detail=_pv3400.RECORDING_STAYS)
    size = 0
    async for part in request.stream():
        size += len(part)
        if size > RECORDING_MOST:
            raise HTTPException(status_code=413, detail="That recording is too long. Try a shorter one.")
    return _run(ca.recording, acct, size)


@router.post("/tell-someone")
async def child_tell_someone(req: TellRequest, user: dict | None = Depends(get_current_user)):
    """A child's message to the safeguarding lead's queue."""
    acct = _child(user if isinstance(user, dict) else None)
    return _run(ca.tell, acct, req.text, req.page)


@router.get("/guardian")
async def guardian_page(user: dict | None = Depends(get_current_user)):
    """The guardian's page: each child's consent record, what the guardian was told at sign-up, the switches, and the
    Children's Code's fifteen headings (no claim is made that they are met)."""
    return _run(ca.guardian_page, _guardian(user if isinstance(user, dict) else None))


@router.post("/guardian/{child}/feature/{feature}")
async def guardian_switch_feature(child: str, feature: str, req: SwitchRequest,
                                  user: dict | None = Depends(get_current_user)):
    """The guardian switches one AI feature off (or on again) for the child."""
    return _run(ca.set_feature, _guardian(user if isinstance(user, dict) else None), child, feature, req.on)


@router.post("/guardian/{child}/keep-recordings")
async def guardian_switch_keep(child: str, req: SwitchRequest, user: dict | None = Depends(get_current_user)):
    """The guardian switches keeping the child's recordings on or off (off by default)."""
    return _run(ca.set_keep, _guardian(user if isinstance(user, dict) else None), child, req.on)


@router.post("/guardian/{child}/withdraw")
async def guardian_withdraw(child: str, req: WithdrawRequest, user: dict | None = Depends(get_current_user)):
    """The guardian withdraws consent: the child's access ends and its records are erased."""
    g = _guardian(user if isinstance(user, dict) else None)
    kids = {a["username"]: a for a in _run(ca.children_of, g)}
    if child not in kids:
        raise HTTPException(status_code=403, detail="That is not a child of this guardian's account.")
    if req.display_name != kids[child]["child"]["display_name"]:
        raise HTTPException(status_code=422, detail="Type the child's display name exactly to withdraw consent.")
    return _run(ca.withdraw, g, child)


@router.get("/safeguarding")
async def safeguarding_queue(user: dict = Depends(require_admin)):
    """The safeguarding queue, for the administrator: the Owner's account, the Owner being the named lead (W3402)."""
    if not isinstance(user, dict):
        raise HTTPException(status_code=401, detail="Not authenticated")
    return {"lead_named": ca.SAFEGUARDING_LEAD is not None, "messages": _run(ca.queue),
            "said": ca.NO_LEAD_YET if ca.SAFEGUARDING_LEAD is None else ""}
