"""W1958 (P6.19; W1958 and W1959 as one round) - CHILD MODE AND THE GUARDIAN'S PAGE, under /api/v1/child-mode.

The child's own screen (home, ask, recording, tell someone) answers only a made-up child's review account in child mode
(agentic_core/auth/child_accounts.child_of); the guardian's page (the consent record, each AI feature's switch, keeping
recordings, withdrawal) answers only that child's guardian, an adult review account; the safeguarding queue answers the
safeguarding lead, the Owner's own account (W3402). Every other account is refused 403 with the sentence, and with
sign-in off there is no child at all (404). Nothing here grants anything: no account is made or changed but the
guardian's own switches and withdrawal. A child account reaches no route outside this prefix and the children's tools
(core.child_may_call), so no adult it does not know can reach it.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response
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
    except ca.NotKeptWithoutOptIn as exc:              # G47 review 1 - religious data waits for the opt-in (409)
        raise _refused(exc, 409) from None
    except ca.NoConcern as exc:                        # G155 review 1 (FU-3471)
        raise _refused(exc, 404) from None
    except ca.NoteWanted as exc:
        raise _refused(exc, 422) from None
    except ca.NotRecorded as exc:                      # G162 - an opening that could not be recorded shows nothing
        raise _refused(exc, 503) from None
    except ca.NotNow as exc:
        raise _refused(exc, 409) from None
    except ca.NotChildMode as exc:
        raise _refused(exc) from None
    except (OSError, ValueError):
        raise HTTPException(status_code=503, detail=_UNREAD) from None


async def _off(fn, *a):
    """G167 review 2 - _run off the event loop: a feature's status can hash a speech model's file the first time it is
    asked (seconds), and every other request waited for it."""
    import asyncio
    return await asyncio.to_thread(_run, fn, *a)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)


class TellRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=ca.TELL_MOST)
    page: str = Field("", max_length=ca.PAGE_MOST)


class HardRequest(BaseModel):
    model_config = {"extra": "forbid"}
    words: str


class SwitchRequest(BaseModel):
    on: bool


class WithdrawRequest(BaseModel):
    display_name: str = Field(..., min_length=1, max_length=80)     # typed again, so a withdrawal is meant


@router.get("/home")
async def child_home(user: dict | None = Depends(get_current_user)):
    """The child's own screen: the five tools, the learning features (each labelled, each coming until its round
    lands), tell someone and the urgent routes. No ranking, streaks or nudges."""
    acct = _child(user if isinstance(user, dict) else None)
    return await _off(ca.home, acct)


@router.post("/ask")
async def child_ask(req: AskRequest, user: dict | None = Depends(get_current_user)):
    """AI Ask-a-Scholar in child mode: a question about the child's own case goes to a person; nothing typed is kept."""
    import inspect
    acct = _child(user if isinstance(user, dict) else None)
    out = await _off(ca.ask, acct, req.question)
    if inspect.isawaitable(out):            # G54 (W1955) - the child's form drafts on this platform's own model
        out = await out
    return out


@router.post("/recording")
async def child_recording(request: Request, verse: str | None = None, user: dict | None = Depends(get_current_user)):
    """Recitation scoring in child mode: the recording is read here, on this machine, and not kept unless the
    guardian switched keeping on. W1953 (merged round G53): the child's form scores it as an adult's take is scored,
    for the verse the child names (?verse=s:a), and shows only calibrated rules, in a child's words; with keeping off
    nothing is kept, and with it on the scored recording is kept in the child's own record (G77, FU-2937)."""
    import inspect
    acct = _child(user if isinstance(user, dict) else None)
    if _preview(user):                      # W3400 - in preview the recording stays in the tab: not one byte is read
        from agentic_core import preview as _pv3400
        raise HTTPException(status_code=409, detail=_pv3400.RECORDING_STAYS)
    body = bytearray()
    async for part in request.stream():
        body += part
        if len(body) > RECORDING_MOST:
            raise HTTPException(status_code=413, detail="That recording is too long. Try a shorter one.")
    try:
        out = await _off(ca.recording, acct, bytes(body), verse)
        if inspect.isawaitable(out):        # W1953 - the child's form scores on this machine, in memory
            out = await out
        return out
    finally:
        del body


@router.post("/tell-someone")
async def child_tell_someone(req: TellRequest, user: dict | None = Depends(get_current_user)):
    """A child's message to the safeguarding lead's queue."""
    acct = _child(user if isinstance(user, dict) else None)
    try:
        return await _off(ca.tell, acct, req.text, req.page)
    except HTTPException as e:                         # a message that could not be kept is never left as told
        if e.status_code < 500:
            raise
        raise HTTPException(status_code=503, detail=ca.MAY_NOT_BE_KEPT) from None


#  ── G194 (FU-3594, FU-3561) - the two pages open to anyone, on the child's own screens and in a child's words ──
#  The same stores, bounds and refusals as the open doors (api/data_complaints.py, api/accessibility.py); what a child writes
#  is marked as a child's, and only the safeguarding lead reads it. Never kept: which child.
def _in_a_childs_words(exc: HTTPException) -> HTTPException:
    from agentic_core.auth import child_ways as cw
    return HTTPException(status_code=exc.status_code, detail=cw.refused(exc.status_code), headers=exc.headers)


@router.post("/my-information")
async def child_complains(request: Request, user: dict | None = Depends(get_current_user)):
    """A child says that this platform used something about them wrongly (a complaint about data)."""
    from agentic_core.api import data_complaints as dca
    from agentic_core.auth import child_ways as cw
    _child(user if isinstance(user, dict) else None)
    try:
        made = await dca.keep_one(request, from_a_child=True)
    except HTTPException as exc:
        raise _in_a_childs_words(exc) from None
    about = made["about_the_lead"]                      # the lead is not told of one that is about the lead
    if not about:
        await _put_before_the_lead(made["reference"], ca.WHERE_COMPLAINT)
    readable = await _off(ca.another_reads if about else ca.can_be_read)
    return dca._said({"number": made["reference"], "key": made["key"], **cw.kept(readable, key=True, another=about)})


async def _put_before_the_lead(number: str, where: str) -> None:
    """The line in the safeguarding queue. One that cannot be written is never left as told: the child is told to tell a
    grown-up now."""
    try:
        await _off(ca.a_child_wrote, number, where)
    except (HTTPException, OSError):
        raise HTTPException(status_code=503, detail=ca.MAY_NOT_BE_KEPT) from None


@router.post("/my-information/answer")
async def child_reads_the_answer(request: Request, user: dict | None = Depends(get_current_user)):
    """What happened to it, by the number and the secret code the child was shown."""
    from agentic_core.api import data_complaints as dca
    from agentic_core.auth import child_ways as cw
    _child(user if isinstance(user, dict) else None)
    try:
        found = await dca.read_one(request)
    except HTTPException as exc:
        raise _in_a_childs_words(exc) from None
    return dca._said({"said": cw.stands(found["state"]), "answers": [f"{cw.decided(a['outcome'])} {a['answer']}".strip() for a in found["answers"]]})


@router.post("/hard-to-use")
async def child_says_what_is_hard(req: HardRequest, request: Request, user: dict | None = Depends(get_current_user)):
    """A child says that something is hard to use, or that they need something in another way."""
    from agentic_core.api import accessibility as ax
    from agentic_core.auth import child_ways as cw
    _child(user if isinstance(user, dict) else None)
    try:
        import asyncio
        row = await asyncio.to_thread(ax.keep_one, ax.Report(about=ax.BARRIER, words=req.words), request, True)
    except HTTPException as exc:
        raise _in_a_childs_words(exc) from None
    await _put_before_the_lead(row["id"], ca.WHERE_HARD)
    return {"number": row["id"], **cw.kept(ca.can_be_read(), key=False)}


@router.get("/guardian")
async def guardian_page(user: dict | None = Depends(get_current_user)):
    """The guardian's page: each child's consent record, what the guardian was told at sign-up, the switches, and the
    Children's Code's fifteen headings (no claim is made that they are met)."""
    return await _off(ca.guardian_page, _guardian(user if isinstance(user, dict) else None))


@router.post("/guardian/{child}/feature/{feature}")
async def guardian_switch_feature(child: str, feature: str, req: SwitchRequest,
                                  user: dict | None = Depends(get_current_user)):
    """The guardian switches one AI feature off (or on again) for the child."""
    return await _off(ca.set_feature, _guardian(user if isinstance(user, dict) else None), child, feature, req.on)


@router.post("/guardian/{child}/keep-recordings")
async def guardian_switch_keep(child: str, req: SwitchRequest, user: dict | None = Depends(get_current_user)):
    """The guardian switches keeping the child's recordings on or off (off by default)."""
    return await _off(ca.set_keep, _guardian(user if isinstance(user, dict) else None), child, req.on)


@router.post("/guardian/{child}/withdraw")
async def guardian_withdraw(child: str, req: WithdrawRequest, user: dict | None = Depends(get_current_user)):
    """The guardian withdraws consent: the child's access ends and its records are erased."""
    g = _guardian(user if isinstance(user, dict) else None)
    kids = {a["username"]: a for a in await _off(ca.children_of, g, True)}      # G188 - also while the Owner has to ask again
    if child not in kids:
        raise HTTPException(status_code=403, detail="That is not a child of this guardian's account.")
    if req.display_name != kids[child]["child"]["display_name"]:
        raise HTTPException(status_code=422, detail="Type the child's display name exactly to withdraw consent.")
    return await _off(ca.withdraw, g, child)


#  ── G47 (W1920, P6.10 clause 2; FU-2838, P6.19 clause 1) - THE GUARDIAN'S VIEW AND THE CHILD'S SIGN-IN, held (H17) ──
#  Each route answers the child's own guardian only (child_accounts._own_child: the guardian's account by name and id,
#  H17 asked); another adult, another guardian's child and a child account are refused with one sentence. Nothing here
#  is a score, and nothing is sent outside the app.
class PortionRequest(BaseModel):
    model_config = {"extra": "forbid"}
    surah: int
    from_ayah: int
    to_ayah: int


class LimitsRequest(BaseModel):
    model_config = {"extra": "forbid"}
    sitting_minutes: int
    daily_minutes: int | None = None


class ThemeRequest(BaseModel):
    model_config = {"extra": "forbid"}
    theme: str = Field(..., max_length=10)


@router.get("/guardian/digest")
async def guardian_digest(user: dict | None = Depends(get_current_user)):
    """The in-app digest: the last seven days of each of the guardian's children, as facts. Never emailed or pushed."""
    return await _off(ca.digest, _guardian(user if isinstance(user, dict) else None))


@router.get("/guardian/{child}/view")
async def guardian_view(child: str, user: dict | None = Depends(get_current_user)):
    """The guardian's view of its own child: portions practised and time spent by day, the limits, the theme."""
    return await _off(ca.view, _guardian(user if isinstance(user, dict) else None), child)


@router.post("/guardian/{child}/portions")
async def guardian_note_portion(child: str, req: PortionRequest, user: dict | None = Depends(get_current_user)):
    """The guardian notes a portion the child practised today, with the guardian: a fact, never a mark."""
    return await _off(ca.note_portion, _guardian(user if isinstance(user, dict) else None), child, req.surah, req.from_ayah,
                req.to_ayah)


@router.post("/guardian/{child}/limits")
async def guardian_limits(child: str, req: LimitsRequest, user: dict | None = Depends(get_current_user)):
    """The guardian sets the minutes of a sitting and, if wanted, of a day."""
    return await _off(ca.set_limits, _guardian(user if isinstance(user, dict) else None), child, req.sitting_minutes,
                req.daily_minutes)


@router.post("/guardian/{child}/theme")
async def guardian_theme(child: str, req: ThemeRequest, user: dict | None = Depends(get_current_user)):
    """The guardian chooses child mode's theme (light or dark); the child cannot change it."""
    return await _off(ca.set_theme, _guardian(user if isinstance(user, dict) else None), child, req.theme)


@router.post("/guardian/{child}/code")
async def guardian_code(child: str, user: dict | None = Depends(get_current_user)):
    """The guardian issues a one-time code for its own child: single-use, short-lived, bound to the child."""
    return await _off(ca.issue_code, _guardian(user if isinstance(user, dict) else None), child)


@router.post("/guardian/{child}/hand-over")
async def guardian_hand_over(child: str, user: dict | None = Depends(get_current_user)):
    """The guardian's device session hands this device to its own child: a sitting begins under the limits."""
    from agentic_core.auth import core as _core47
    g = _guardian(user if isinstance(user, dict) else None)
    if _preview(g):
        raise HTTPException(status_code=409, detail="The Owner's preview signs no one in: switch the preview to the "
                                                    "made-up child's view instead.")
    acct = _run(ca.hand_over, g, child)
    pair = _core47.child_pair(acct, "device")
    lim = _run(ca.limits_of, acct["user_id"])
    return {**pair.model_dump(), "said": ca.HAND_OVER_SAID.format(name=acct["child"]["display_name"],
                                                                 minutes=lim["sitting_minutes"])}


@router.get("/safeguarding")
async def safeguarding_queue(response: Response, user: dict = Depends(require_admin)):
    """The safeguarding queue, for the safeguarding lead at their own session (the Owner, W3402). G155 review 1: never a
    key, a job, an AI or another administrator's account; where no account is known as the lead's, an administrator is told
    whether a concern waits and how to name the lead, and is shown none (FU-3479). G162 (FU-3475): what the Safeguarding page draws. When each concern was sent, whether
    it waits, how often it was read and what was done; never its words or who sent it (safeguarding_open shows those)."""
    if not isinstance(user, dict):
        raise HTTPException(status_code=401, detail="Not authenticated")
    response.headers["Cache-Control"] = "no-store"
    if ca.may_be_told(user):
        return {"lead": False, "messages": [], "waits": ca.waits_said() or ca.NONE_WAITS, "cannot": ca.CANNOT,
                "help": ca.help_for_a_child(), "name_a_lead": list(ca.NAME_A_LEAD)}
    if not ca.may_read_queue(user):
        raise HTTPException(status_code=403, detail=ca.QUEUE_LEAD_ONLY)
    try:
        messages, unread = ca.listed(user)
    except OSError:
        raise HTTPException(status_code=503, detail=ca.QUEUE_BROKEN) from None
    return {"lead": True, "messages": messages, "order": ca.ORDER, "cannot": ca.CANNOT,
            "help": ca.help_for_a_child(), "type_this": ca.TYPED, "note_most": ca.NOTE_MOST,
            "unread": unread, **({"unread_said": ca.unread_said(unread)} if unread else {})}


#  the length is checked by the act itself: a field check's refusal repeats what was typed, and a note may name a child
class ConcernNote(BaseModel):
    model_config = {"extra": "forbid"}
    note: str
    typed: str = ""


@router.post("/safeguarding/{concern_id}/open")
async def safeguarding_open(concern_id: str, response: Response, user: dict | None = Depends(get_current_user)):
    """G162 (FU-3475) - one concern, with its words and what was done, to whoever may read the queue. Who opened it and when
    is written down before a word is shown; an opening that cannot be written down shows nothing."""
    response.headers["Cache-Control"] = "no-store"
    return _run(ca.open_concern, user if isinstance(user, dict) else None, concern_id)


@router.post("/safeguarding/{concern_id}/dealt-with")
async def safeguarding_dealt_with(concern_id: str, req: ConcernNote, user: dict | None = Depends(get_current_user)):
    """G155 review 1 (FU-3471) - the safeguarding lead marks one concern dealt with, saying what was done and typing
    the act out (G162). The concern and every note stay in the queue; it leaves the list of what waits, and can be opened
    again."""
    return _run(ca.mark, user if isinstance(user, dict) else None, concern_id, ca.DEALT_WITH, req.note, req.typed)


@router.post("/safeguarding/{concern_id}/reopen")
async def safeguarding_reopen(concern_id: str, req: ConcernNote, user: dict | None = Depends(get_current_user)):
    """G155 review 1 (FU-3471) - the safeguarding lead opens a concern again, saying why; it waits again."""
    return _run(ca.mark, user if isinstance(user, dict) else None, concern_id, ca.REOPENED, req.note)
