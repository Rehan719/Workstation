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



#  ══ W2207 (merged round R04; P9.7) - AN ENTITY'S MEETINGS (agentic_core/org/meetings.py) ══════════════════════════════
#  /api/v1/org/{vsb_id}/meetings...: the channels' gate first (agentic_core/api/comms.py _gate: sign-in off 423, a child
#  403, a caller who is not a member of the entity now answered exactly as an id that names nothing, then the hold the
#  organisation's channels and messages are held by, since a meeting's chat is one of its channels); then a meeting the
#  caller does not read (not its organiser or an invitee; a board meeting: not on the Board) is answered the same way.
#  No field marks a meeting's decision: a proposed decision is filed through Change Control and its state is that
#  record's; minutes are a person's adoption of a draft, never an AI's.
from typing import List as _List2207, Optional as _Opt2207       # noqa: E402

from pydantic import BaseModel as _BM2207, ConfigDict as _CD2207, Field as _F2207   # noqa: E402


class MeetingIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    title: str = _F2207(..., min_length=1, max_length=120)
    kind: str = _F2207("ordinary", max_length=20)
    starts_at: str = _F2207(..., max_length=25)
    minutes_length: int = _F2207(60, ge=5, le=600)
    invitees: _List2207[str] = _F2207(default_factory=list, max_length=50,
                                      description="seat ids held by appointed people, or \"owner\"")
    note_taker: _Opt2207[str] = _F2207(None, max_length=48)


class MeetingChangeIn(_BM2207):
    model_config = _CD2207(extra="forbid")          # no "decided" (or any other) field: refused 422
    title: _Opt2207[str] = _F2207(None, min_length=1, max_length=120)
    starts_at: _Opt2207[str] = _F2207(None, max_length=25)
    minutes_length: _Opt2207[int] = _F2207(None, ge=5, le=600)
    state: _Opt2207[str] = _F2207(None, max_length=20)


class RsvpIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    answer: str = _F2207(..., max_length=20)


class AgendaLinkIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    kind: str = _F2207(..., max_length=20)
    id: str = _F2207(..., min_length=1, max_length=120)


class AgendaItemIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    title: str = _F2207(..., min_length=1, max_length=120)
    links: _List2207[AgendaLinkIn] = _F2207(default_factory=list, max_length=10)
    owner_seat: _Opt2207[str] = _F2207(None, max_length=48)


class NotesIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    text: str = _F2207(..., min_length=1, max_length=8000)


class AdoptIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    draft_id: str = _F2207(..., max_length=20)
    text: _Opt2207[str] = _F2207(None, max_length=20000)


class DecisionIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    title: str = _F2207(..., min_length=1, max_length=120)
    change_type: str = _F2207(..., max_length=40)
    description: str = _F2207(..., min_length=1, max_length=4000)


def _meet(fn, *a, **kw):
    from agentic_core.api import comms as comms_api
    from agentic_core.org import meetings
    try:
        return fn(*a, **kw)
    except meetings.NotYours:
        raise HTTPException(status_code=404, detail=comms_api.NOT_FOUND)
    except meetings.Refused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)


def _meeting_gate(vsb_id: str, user):
    from agentic_core.api import comms as comms_api
    return comms_api._gate(vsb_id, user if isinstance(user, dict) else None)


@router.get("/{vsb_id}/meetings")
def meetings_list(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """The caller's meetings in this entity (its organiser, an invitee, or on its Board for a board meeting)."""
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return {"vsb_id": vid, "meetings": _meet(meetings.mine, vid, me, here), "draft_label": meetings.DRAFT_LABEL}


@router.post("/{vsb_id}/meetings")
def meeting_make(vsb_id: str, body: MeetingIn, user: dict | None = Depends(get_current_user)):
    """A member calls a meeting naming invitees by seat (a board meeting: the owner, the Board invited); its chat is
    a channel made with it."""
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    m = _meet(meetings.create, vid, me, here, body.title, body.kind, body.starts_at, body.minutes_length,
              list(body.invitees), body.note_taker)
    return meetings.shown(m, vid, me, here)


@router.get("/{vsb_id}/meetings/{meeting_id}")
def meeting_read(vsb_id: str, meeting_id: str, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    m = _meet(meetings.find, vid, str(meeting_id)[:20], me, here)
    return meetings.shown(m, vid, me, here)


@router.put("/{vsb_id}/meetings/{meeting_id}")
def meeting_change(vsb_id: str, meeting_id: str, body: MeetingChangeIn, user: dict | None = Depends(get_current_user)):
    """The organiser changes the title, start, length or state (held, cancelled); there is no other field."""
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    _meet(meetings.find, vid, str(meeting_id)[:20], me, here)
    fields = {k: v for k, v in body.model_dump().items() if v is not None}
    m = _meet(meetings.change, vid, str(meeting_id), me, here, fields)
    return meetings.shown(m, vid, me, here)


@router.put("/{vsb_id}/meetings/{meeting_id}/rsvp")
def meeting_rsvp(vsb_id: str, meeting_id: str, body: RsvpIn, user: dict | None = Depends(get_current_user)):
    """The caller's own answer (going, not going); the organiser sees counts only."""
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    _meet(meetings.find, vid, str(meeting_id)[:20], me, here)
    m = _meet(meetings.rsvp, vid, str(meeting_id), me, here, body.answer)
    return meetings.shown(m, vid, me, here)


@router.post("/{vsb_id}/meetings/{meeting_id}/joined")
def meeting_joined(vsb_id: str, meeting_id: str, user: dict | None = Depends(get_current_user)):
    """The caller's own "I joined" (no time kept); the organiser sees a count only."""
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    _meet(meetings.find, vid, str(meeting_id)[:20], me, here)
    m = _meet(meetings.joined, vid, str(meeting_id), me, here)
    return meetings.shown(m, vid, me, here)


@router.post("/{vsb_id}/meetings/{meeting_id}/agenda")
def meeting_agenda_add(vsb_id: str, meeting_id: str, body: AgendaItemIn, user: dict | None = Depends(get_current_user)):
    """The organiser adds an agenda item; its links render only where the reader may read the target."""
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    _meet(meetings.find, vid, str(meeting_id)[:20], me, here)
    _meet(meetings.add_item, vid, str(meeting_id), me, here, body.title,
          [lk.model_dump() for lk in body.links], body.owner_seat)
    return meetings.shown(_meet(meetings.find, vid, str(meeting_id), me, here), vid, me, here)


@router.put("/{vsb_id}/meetings/{meeting_id}/agenda/{item_id}/notes")
def meeting_notes(vsb_id: str, meeting_id: str, item_id: str, body: NotesIn,
                  user: dict | None = Depends(get_current_user)):
    """The named note-taker types an item's notes: a version appended, every version kept."""
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    _meet(meetings.find, vid, str(meeting_id)[:20], me, here)
    return _meet(meetings.type_notes, vid, str(meeting_id), str(item_id)[:20], me, here, body.text)


@router.post("/{vsb_id}/meetings/{meeting_id}/draft-minutes")
def meeting_draft(vsb_id: str, meeting_id: str, user: dict | None = Depends(get_current_user)):
    """An AI draft of the minutes, made by the platform's own engine from the typed notes only, labelled a draft."""
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return _meet(meetings.draft, vid, str(meeting_id)[:20], me, here)


@router.post("/{vsb_id}/meetings/{meeting_id}/minutes/adopt")
def meeting_adopt(vsb_id: str, meeting_id: str, body: AdoptIn, user: dict | None = Depends(get_current_user)):
    """The organiser or the note-taker adopts minutes from a draft (editing them if they wish); an AI never does."""
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    _meet(meetings.find, vid, str(meeting_id)[:20], me, here)
    return _meet(meetings.adopt, vid, str(meeting_id), me, here, u, body.draft_id, body.text)


@router.post("/{vsb_id}/meetings/{meeting_id}/agenda/{item_id}/decisions")
async def meeting_decision(vsb_id: str, meeting_id: str, item_id: str, body: DecisionIn,
                           user: dict | None = Depends(get_current_user)):
    """A proposed decision is FILED through Change Control with the entity's id and the item's reference; the answer is
    the record's live state, or "not filed: {reason}" in Change Control's words."""
    from agentic_core.api import comms as comms_api
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    _meet(meetings.find, vid, str(meeting_id)[:20], me, here)
    try:
        return await meetings.propose(vid, str(meeting_id), str(item_id)[:20], me, here, u, body.title,
                                      body.change_type, body.description)
    except meetings.NotYours:
        raise HTTPException(status_code=404, detail=comms_api.NOT_FOUND)
    except meetings.Refused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)
