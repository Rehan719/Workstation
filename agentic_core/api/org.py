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


#  ══ G17 (merged round absorbing R05, R08 and R09: W2208, W2209, W2213, W2214, W2215; FU-2275) ══════════════════════════
#  Every route below asks the organisation's channels' gate first (agentic_core/api/comms.py _gate: sign-in off 423, a
#  child's account 403, a caller who is not a member of the entity now answered exactly as an id that names nothing, then
#  the hold H44), then the record's own readers (each answered as for an id that names nothing otherwise). The live
#  routes and a meeting's records then ask the live sessions' hold (H15). No route here deletes anything, and no AI
#  approves, decides, checks or accepts anything.
HELD_LIVE = ("Held: live meetings and their recording and transcription store are built and held from the public until "
             "a recording policy, its review and the Owner's dated release. They are open only to the Owner's review "
             "accounts (hold H15), and this account is not one of them. Nothing was read or written.")


def _g17(fn, *a, **kw):
    """One mapping of the organisation's refusals: an id the caller does not read is the channels' NOT_FOUND."""
    from agentic_core.api import comms as comms_api
    from agentic_core.live import rooms
    from agentic_core.org import (ai_participant, assignments, envelope, knowledge, meeting_store, meetings,
                                  observations)
    nf = (meetings.NotYours, assignments.NotYours, knowledge.NotYours, meeting_store.NotYours, ai_participant.NotYours)
    refused = (meetings.Refused, assignments.Refused, knowledge.Refused, meeting_store.Refused, ai_participant.Refused,
               observations.Refused, envelope.Refused, rooms.Refused)
    try:
        return fn(*a, **kw)
    except nf:
        raise HTTPException(status_code=404, detail=comms_api.NOT_FOUND)
    except refused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)


async def _g17_async(coro_fn, *a, **kw):
    from agentic_core.api import comms as comms_api
    from agentic_core.org import ai_participant, assignments, envelope, knowledge
    try:
        return await coro_fn(*a, **kw)
    except (assignments.NotYours, knowledge.NotYours, ai_participant.NotYours):
        raise HTTPException(status_code=404, detail=comms_api.NOT_FOUND)
    except (assignments.Refused, knowledge.Refused, ai_participant.Refused, envelope.Refused) as e:
        raise HTTPException(status_code=e.status, detail=e.detail)


def _hold_live(u) -> None:
    from agentic_core import holds
    if not holds.is_open("H15", u):
        raise HTTPException(status_code=423, detail=HELD_LIVE)


# ── W2208 - assignments (and FU-2275, a meeting's actions) ────────────────────────────────────────────────────────────
class EvidenceIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    kind: str = _F2207(..., max_length=20)
    id: str = _F2207(..., min_length=1, max_length=120)


class AssignmentFields(_BM2207):
    model_config = _CD2207(extra="forbid")
    objective: str = _F2207(..., min_length=1, max_length=400)
    expected_output: str = _F2207(..., min_length=1, max_length=400)
    acceptance_criterion: str = _F2207(..., min_length=1, max_length=400)
    review_seat: str = _F2207(..., max_length=48)
    owner_word: _Opt2207[str] = _F2207(None, max_length=400)
    cca_id: _Opt2207[str] = _F2207(None, max_length=60)
    ic_spec_digest: _Opt2207[str] = _F2207(None, max_length=64)
    dependencies: _List2207[str] = _F2207(default_factory=list, max_length=10)
    uncertainty: _Opt2207[str] = _F2207(None, max_length=400)
    due: _Opt2207[str] = _F2207(None, max_length=10)


class AssignmentIn(AssignmentFields):
    responsible_seat: str = _F2207(..., max_length=48)
    evidence: _List2207[EvidenceIn] = _F2207(default_factory=list, max_length=10)


class OutputIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    text: str = _F2207(..., min_length=1, max_length=8000)


class CheckIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    met: bool
    note: str = _F2207(..., min_length=1, max_length=400)


class FailIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    error: str = _F2207(..., min_length=1, max_length=400)


def _a_shown(a, vid, me, here):
    from agentic_core.org import assignments
    return _g17(assignments.shown, a, vid, me, here)


@router.get("/{vsb_id}/assignments")
def assignments_list(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """The assignments this caller reads (the owner, its maker, the person responsible, the person reviewing)."""
    from agentic_core.org import assignments
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return {"vsb_id": vid, "assignments": [_a_shown(a, vid, me, here) for a in _g17(assignments.mine, vid, me, here)],
            "draft_label": assignments.AI_DRAFT_LABEL}


@router.post("/{vsb_id}/assignments")
def assignment_make(vsb_id: str, body: AssignmentIn, user: dict | None = Depends(get_current_user)):
    """A member makes an assignment on the owner's word or an approved Change Control record of this entity."""
    from agentic_core.org import assignments
    vid, u, me, here = _meeting_gate(vsb_id, user)
    f = body.model_dump()
    f["evidence"] = [dict(x) for x in f.get("evidence") or []]
    a = _g17(assignments.create, vid, me, here, **f)
    return _a_shown(a, vid, me, here)


@router.get("/{vsb_id}/assignments/{assignment_id}")
def assignment_read(vsb_id: str, assignment_id: str, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import assignments
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return _a_shown(_g17(assignments.find, vid, str(assignment_id)[:20], me, here), vid, me, here)


@router.post("/{vsb_id}/assignments/{assignment_id}/output")
def assignment_output(vsb_id: str, assignment_id: str, body: OutputIn, user: dict | None = Depends(get_current_user)):
    """The person who holds the responsible seat hands in the output."""
    from agentic_core.org import assignments
    vid, u, me, here = _meeting_gate(vsb_id, user)
    _g17(assignments.find, vid, str(assignment_id)[:20], me, here)
    return _a_shown(_g17(assignments.deliver, vid, str(assignment_id), me, here, body.text), vid, me, here)


@router.post("/{vsb_id}/assignments/{assignment_id}/ai-draft")
async def assignment_ai_draft(vsb_id: str, assignment_id: str, user: dict | None = Depends(get_current_user)):
    """An AI seat's output: the organisation's AI drafts it, labelled a draft until the named person checks it."""
    import asyncio
    from agentic_core.org import assignments
    vid, u, me, here = await asyncio.to_thread(_meeting_gate, vsb_id, user)
    a = await _g17_async(assignments.ai_draft, vid, str(assignment_id)[:20], me, here)
    return _a_shown(a, vid, me, here)


@router.post("/{vsb_id}/assignments/{assignment_id}/check")
def assignment_check(vsb_id: str, assignment_id: str, body: CheckIn, user: dict | None = Depends(get_current_user)):
    """The named reviewer's check against the criterion: met accepts it; not met keeps it open. Never an AI's."""
    from agentic_core.org import assignments
    vid, u, me, here = _meeting_gate(vsb_id, user)
    _g17(assignments.find, vid, str(assignment_id)[:20], me, here)
    return _a_shown(_g17(assignments.check, vid, str(assignment_id), me, here, u, body.met, body.note), vid, me, here)


@router.post("/{vsb_id}/assignments/{assignment_id}/failed")
def assignment_failed(vsb_id: str, assignment_id: str, body: FailIn, user: dict | None = Depends(get_current_user)):
    """A failed execution, recorded as failed with its error (never as done)."""
    from agentic_core.org import assignments
    vid, u, me, here = _meeting_gate(vsb_id, user)
    _g17(assignments.find, vid, str(assignment_id)[:20], me, here)
    return _a_shown(_g17(assignments.fail, vid, str(assignment_id), me, here, body.error), vid, me, here)


@router.post("/{vsb_id}/meetings/{meeting_id}/agenda/{item_id}/actions")
def meeting_action(vsb_id: str, meeting_id: str, item_id: str, body: AssignmentFields,
                   user: dict | None = Depends(get_current_user)):
    """FU-2275 - an action on an agenda item: an assignment made with the item's reference and its owner seat."""
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    _g17(meetings.find, vid, str(meeting_id)[:20], me, here)
    a = _g17(meetings.add_action, vid, str(meeting_id), str(item_id)[:20], me, here, body.model_dump())
    return _a_shown(a, vid, me, here)


# ── W2209 - the entity's knowledge ─────────────────────────────────────────────────────────────────────────────────────
class SourceIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    kind: str = _F2207(..., max_length=10)
    id: _Opt2207[str] = _F2207(None, max_length=120)


class RecordIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    kind: str = _F2207(..., max_length=20)
    title: str = _F2207(..., min_length=1, max_length=120)
    body: str = _F2207(..., min_length=1, max_length=20000)
    review_by: str = _F2207(..., max_length=10)
    channel_id: _Opt2207[str] = _F2207(None, max_length=40)
    source: _Opt2207[SourceIn] = None


class VersionIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    body: str = _F2207(..., min_length=1, max_length=20000)


class QuestionIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    question: str = _F2207(..., min_length=1, max_length=400)


@router.get("/{vsb_id}/knowledge")
def knowledge_list(vsb_id: str, q: str = "", user: dict | None = Depends(get_current_user)):
    """The records this caller reads now; with q, the lexical search inside the caller's membership."""
    from agentic_core.org import knowledge
    vid, u, me, here = _meeting_gate(vsb_id, user)
    if q.strip():
        hits = _g17(knowledge.search, vid, me, here, q[:400])
        return {"vsb_id": vid, "q": q[:400], "records": [knowledge.shown(r, here, me, full=False) for r in hits],
                "search": "lexical: whole words of the title and the latest version; no vector index"}
    return {"vsb_id": vid, "records": _g17(knowledge.mine, vid, me, here)}


@router.post("/{vsb_id}/knowledge")
def knowledge_make(vsb_id: str, body: RecordIn, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import knowledge
    vid, u, me, here = _meeting_gate(vsb_id, user)
    r = _g17(knowledge.create, vid, me, here, body.kind, body.title, body.body, body.review_by, body.channel_id,
             body.source.model_dump() if body.source else None)
    return knowledge.shown(r, here, me)


@router.get("/{vsb_id}/knowledge/{record_id}")
def knowledge_read(vsb_id: str, record_id: str, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import knowledge
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return knowledge.shown(_g17(knowledge.find, vid, str(record_id)[:20], me, here), here, me)


@router.put("/{vsb_id}/knowledge/{record_id}")
def knowledge_version(vsb_id: str, record_id: str, body: VersionIn, user: dict | None = Depends(get_current_user)):
    """The author writes a new version; every version is kept."""
    from agentic_core.org import knowledge
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return knowledge.shown(_g17(knowledge.revise, vid, str(record_id)[:20], me, here, body.body), here, me)


@router.post("/{vsb_id}/knowledge/{record_id}/withdraw")
def knowledge_withdraw(vsb_id: str, record_id: str, user: dict | None = Depends(get_current_user)):
    """The author or the owner withdraws a record: out of search and out of every cached answer derived from it."""
    from agentic_core.org import knowledge
    vid, u, me, here = _meeting_gate(vsb_id, user)
    r = _g17(knowledge.withdraw, vid, str(record_id)[:20], me, here)
    return {"record_id": r["record_id"], "state": r["state"]}


@router.post("/{vsb_id}/knowledge-answers")
async def knowledge_answer(vsb_id: str, body: QuestionIn, user: dict | None = Depends(get_current_user)):
    """The organisation's AI answers over the records this caller reads; every sentence says what it rests on."""
    import asyncio
    from agentic_core.org import knowledge
    vid, u, me, here = await asyncio.to_thread(_meeting_gate, vsb_id, user)
    return await _g17_async(knowledge.answer, vid, me, here, body.question)


@router.get("/{vsb_id}/knowledge-answers/{derived_id}")
def knowledge_cached(vsb_id: str, derived_id: str, user: dict | None = Depends(get_current_user)):
    """A cached answer, served only while every record it rests on is active and open to this caller."""
    from agentic_core.org import knowledge
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return _g17(knowledge.cached, vid, str(derived_id)[:20], me, here)


# ── W2213 - a meeting joined live; W2214 - its records, held ─────────────────────────────────────────────────────────
class SignalIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    to_peer: str = _F2207(..., max_length=20)
    kind: str = _F2207(..., max_length=12)
    payload: str = _F2207("", max_length=16000)


class OutcomeIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    outcome: str = _F2207(..., max_length=12)


class ConsentIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    state: str = _F2207(..., max_length=12)


def _live(vsb_id, meeting_id, user):
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    m = _g17(meetings.find, vid, str(meeting_id)[:20], me, here)
    _hold_live(u)
    return vid, u, me, here, m


@router.get("/{vsb_id}/meetings/{meeting_id}/live")
def live_state(vsb_id: str, meeting_id: str, user: dict | None = Depends(get_current_user)):
    """The live room as counts: how many joined, the mesh cap, the relay's answer (none is hosted)."""
    from agentic_core.org import live_meetings
    vid, u, me, here, m = _live(vsb_id, meeting_id, user)
    return live_meetings.state(vid, m["meeting_id"])


@router.post("/{vsb_id}/meetings/{meeting_id}/live/join")
def live_join(vsb_id: str, meeting_id: str, user: dict | None = Depends(get_current_user)):
    """An invitee joins: audio first, video optional, browser to browser, host candidates only, no relay."""
    from agentic_core.org import live_meetings
    vid, u, me, here, m = _live(vsb_id, meeting_id, user)
    return _g17(live_meetings.join, vid, m, me, u)


@router.post("/{vsb_id}/meetings/{meeting_id}/live/signal")
def live_signal(vsb_id: str, meeting_id: str, body: SignalIn, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import live_meetings
    vid, u, me, here, m = _live(vsb_id, meeting_id, user)
    return _g17(live_meetings.signal, vid, m["meeting_id"], me, body.to_peer, body.kind, body.payload)


@router.get("/{vsb_id}/meetings/{meeting_id}/live/signals")
def live_signals(vsb_id: str, meeting_id: str, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import live_meetings
    vid, u, me, here, m = _live(vsb_id, meeting_id, user)
    return _g17(live_meetings.take, vid, m["meeting_id"], me)


@router.post("/{vsb_id}/meetings/{meeting_id}/live/leave")
def live_leave(vsb_id: str, meeting_id: str, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import live_meetings
    vid, u, me, here, m = _live(vsb_id, meeting_id, user)
    return _g17(live_meetings.leave, vid, m["meeting_id"], me)


@router.post("/{vsb_id}/meetings/{meeting_id}/live/connectivity")
def live_connectivity(vsb_id: str, meeting_id: str, body: OutcomeIn, user: dict | None = Depends(get_current_user)):
    """One pair's outcome (connected or failed), counted with no person named."""
    from agentic_core.org import live_meetings
    vid, u, me, here, m = _live(vsb_id, meeting_id, user)
    return _g17(live_meetings.report, vid, m["meeting_id"], me, body.outcome)


@router.get("/{vsb_id}/meetings/{meeting_id}/records")
def records_read(vsb_id: str, meeting_id: str, user: dict | None = Depends(get_current_user)):
    """The meeting's recordings, transcripts and summaries (synthetic only), each with its expiry and consents."""
    from agentic_core.org import meeting_store
    vid, u, me, here, m = _live(vsb_id, meeting_id, user)
    return _g17(meeting_store.records, vid, m["meeting_id"], me, here)


@router.post("/{vsb_id}/meetings/{meeting_id}/records/capture")
def records_capture(vsb_id: str, meeting_id: str, user: dict | None = Depends(get_current_user)):
    """Recording: held for every account (no recording policy is approved)."""
    from agentic_core.org import meeting_store
    _live(vsb_id, meeting_id, user)
    return _g17(meeting_store.capture)


@router.post("/{vsb_id}/meetings/{meeting_id}/records/transcribe")
def records_transcribe(vsb_id: str, meeting_id: str, user: dict | None = Depends(get_current_user)):
    """Transcription: held with capture, for every account."""
    from agentic_core.org import meeting_store
    _live(vsb_id, meeting_id, user)
    return _g17(meeting_store.capture)


@router.post("/{vsb_id}/meetings/{meeting_id}/records/{record_id}/consent")
def records_consent(vsb_id: str, meeting_id: str, record_id: str, body: ConsentIn,
                    user: dict | None = Depends(get_current_user)):
    """A participant's own consent on an item of their part."""
    from agentic_core.org import meeting_store
    vid, u, me, here, m = _live(vsb_id, meeting_id, user)
    it = _g17(meeting_store.consent, vid, m["meeting_id"], str(record_id)[:20], me, body.state)
    return meeting_store.item_shown(it, me, here)


@router.post("/{vsb_id}/meetings/{meeting_id}/records/{record_id}/remove")
def records_remove(vsb_id: str, meeting_id: str, record_id: str, user: dict | None = Depends(get_current_user)):
    """A participant removes their own part (kept as removed; every summary derived from it blanked with it)."""
    from agentic_core.org import meeting_store
    vid, u, me, here, m = _live(vsb_id, meeting_id, user)
    it = _g17(meeting_store.remove_mine, vid, m["meeting_id"], str(record_id)[:20], me)
    return meeting_store.item_shown(it, me, here)


# ── W2215 - the AI CEO's observations ─────────────────────────────────────────────────────────────────────────────────
class ProposeIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    kind: str = _F2207(..., max_length=40)


class ActIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    act: str = _F2207(..., max_length=40)


def _owner_gate(vsb_id, user):
    from agentic_core.api import comms as comms_api
    vid, u, me, here = _meeting_gate(vsb_id, user)
    if me != here.owner_id:
        raise HTTPException(status_code=404, detail=comms_api.NOT_FOUND)
    return vid, u, me, here


@router.get("/{vsb_id}/observations")
def observations_read(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """The AI CEO's observations, in counts, to the entity's owner (who decides a proposal)."""
    from agentic_core.org import observations
    vid, u, me, here = _owner_gate(vsb_id, user)
    return _g17(observations.observe, vid, here)


@router.post("/{vsb_id}/observations/propose")
def observations_propose(vsb_id: str, body: ProposeIn, user: dict | None = Depends(get_current_user)):
    """An observation filed as a commission of kind "organisation", for a person to decide; nothing else changes."""
    from agentic_core.org import observations
    vid, u, me, here = _owner_gate(vsb_id, user)
    return _g17(observations.propose, vid, here, me, body.kind)


@router.post("/{vsb_id}/observations/act")
def observations_act(vsb_id: str, body: ActIn, user: dict | None = Depends(get_current_user)):
    """Any act on a person asked of the AI CEO is refused, with the reason."""
    from agentic_core.org import observations
    _owner_gate(vsb_id, user)
    return _g17(observations.refuse, body.act)
