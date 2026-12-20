"""Community: boards, events and Ask a Scholar by people (merged round G51: W1914, P6.7 clause 1; W1915, P6.7 clauses
2-3; row FU-2827). One mount line in agentic_core/app_mvp.py. Every answer comes from religious_domain/community/
(boards.py, events.py, scholar_questions.py); this module only asks them.

  GET  /api/v1/qep/community/legal                                  the terms of use and privacy notice, and their state
  GET  /api/v1/qep/community/boards                                 the boards the caller may read (hold H64)
  GET  /api/v1/qep/community/boards/{board_id}/posts                a board's posts, replies and reactions
  POST /api/v1/qep/community/boards/{board_id}/posts                a post or a peer question (a ruling: Ask a Scholar)
  POST /api/v1/qep/community/posts/{post_id}/replies                a reply
  POST /api/v1/qep/community/posts/{post_id}/reactions              a reaction, given or taken back
  POST /api/v1/qep/community/posts/{post_id}/helpful                the asker marks the reply that helped
  POST /api/v1/qep/community/posts/{post_id}/share                  shared with a person on the platform, by name
  GET  /api/v1/qep/community/shares/mine                            posts shared with the caller
  GET  /api/v1/qep/community/events                                 events of the caller's boards, no address (H65)
  POST /api/v1/qep/community/boards/{board_id}/events               organise an event, the organiser named
  GET  /api/v1/qep/community/events/{community_event_id}            one event: its address only to those who RSVP
  POST /api/v1/qep/community/events/{community_event_id}/rsvp       the caller's own RSVP
  POST /api/v1/qep/community/events/{community_event_id}/cancel     the organiser cancels (kept)
  POST /api/v1/qep/community/scholar/questions                      ask a scholar (hold H14)
  GET  /api/v1/qep/community/scholar/questions/mine                 the caller's questions and their released answers
  GET  /api/v1/qep/community/scholar/answers                        answers released through the gate, the asker unnamed
  GET  /api/v1/qep/community/scholar/queue                          a rostered scholar's queue
  POST /api/v1/qep/community/scholar/questions/{question_id}/answer a rostered scholar writes an answer's version

Every route asks its part's gate first (boards.caller, events.caller, scholar_questions.caller). No route here calls a
model; a reported post goes to G48's moderators through POST /api/v1/qep/moderation/reports.
"""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from agentic_core.auth.core import get_current_user
from agentic_core.religious_domain import community as _c
from agentic_core.religious_domain.community import boards as _bo, events as _ev, scholar_questions as _sq
from agentic_core.religious_domain.roles import RoledRoute as _RoledRoute

router = APIRouter(prefix="/api/v1/qep/community", tags=["qep"], route_class=_RoledRoute)
_ASKS = [Depends(get_current_user)]


def _do(fn, *args):
    try:
        return fn(*args)
    except _c.Refusal as r:
        raise HTTPException(status_code=r.status, detail=r.detail)


def _who(gate, user):
    return _do(gate, user if isinstance(user, dict) else None)


class PostIn(BaseModel):
    model_config = {"extra": "forbid"}
    kind: str = Field("post", min_length=1, max_length=20)
    title: str = Field(..., min_length=1, max_length=120)
    text: str = Field(..., min_length=1, max_length=2000)
    passages: List[str] = Field(default_factory=list, max_length=5)


class ReplyIn(BaseModel):
    model_config = {"extra": "forbid"}
    text: str = Field(..., min_length=1, max_length=2000)
    passages: List[str] = Field(default_factory=list, max_length=5)


class ReactionIn(BaseModel):
    model_config = {"extra": "forbid"}
    reaction: str = Field(..., min_length=1, max_length=20)


class HelpfulIn(BaseModel):
    model_config = {"extra": "forbid"}
    reply_id: str = Field(..., min_length=1, max_length=40)


class ShareIn(BaseModel):
    model_config = {"extra": "forbid"}
    to: str = Field(..., min_length=1, max_length=120)


class EventIn(BaseModel):
    model_config = {"extra": "forbid"}
    title: str = Field(..., min_length=1, max_length=120)
    starts_at: str = Field(..., min_length=1, max_length=20)
    minutes: int
    mode: str = Field(..., min_length=1, max_length=20)
    address: Optional[str] = Field(None, max_length=300)
    note: Optional[str] = Field(None, max_length=1000)


class RsvpIn(BaseModel):
    model_config = {"extra": "forbid"}
    going: bool


class QuestionIn(BaseModel):
    model_config = {"extra": "forbid"}
    text: str = Field(..., min_length=1, max_length=1000)
    passages: List[str] = Field(default_factory=list, max_length=5)
    may_publish: bool = False


class AnswerIn(BaseModel):
    model_config = {"extra": "forbid"}
    text: str = Field(..., min_length=1, max_length=4000)
    passages: List[str] = Field(default_factory=list, max_length=5)


@router.get("/legal", dependencies=_ASKS)
async def qep_community_legal(user: dict | None = Depends(get_current_user)):
    """W1914 - the terms of use and the privacy notice every posting surface links to, with whether they are published;
    nothing here claims a legal duty is met."""
    return {"legal": _c.legal(), "said": _c.LEGAL_UNSIGNED}


# ── boards (hold H64) ─────────────────────────────────────────────────────────────────────────────────────────────
@router.get("/boards", dependencies=_ASKS)
async def qep_community_boards(user: dict | None = Depends(get_current_user)):
    """W1914 - the boards the caller may read: the platform's topics, their circle and their institution."""
    return _do(_bo.listing, _who(_bo.caller, user))


@router.get("/boards/{board_id}/posts", dependencies=_ASKS)
async def qep_community_posts(board_id: str, user: dict | None = Depends(get_current_user)):
    """W1914 - a board's posts with their replies and reactions; a post taken down is shown so, its words held back."""
    return _do(_bo.posts, _who(_bo.caller, user), board_id)


@router.post("/boards/{board_id}/posts", dependencies=_ASKS)
async def qep_community_post(board_id: str, body: PostIn, user: dict | None = Depends(get_current_user)):
    """W1914 - a post or a peer question in the caller's own words; a ruling is asked of a scholar instead."""
    who = _who(_bo.caller, user)
    rec = _do(_bo.post, who, board_id, body.kind, body.title, body.text, body.passages)
    assist = await _bo.to_the_assist(rec, who)
    return {"post": _do(_bo.shown, who, rec), "assist": assist, "legal": _c.legal(), "basis": _bo.SCOPE}


@router.post("/posts/{post_id}/replies", dependencies=_ASKS)
async def qep_community_reply(post_id: str, body: ReplyIn, user: dict | None = Depends(get_current_user)):
    """W1914 - a reply to a post of a board the caller is in."""
    who = _who(_bo.caller, user)
    rec = _do(_bo.reply, who, post_id, body.text, body.passages)
    assist = await _bo.to_the_assist(rec, who)
    return {"reply": _do(_bo.shown, who, rec), "assist": assist, "legal": _c.legal(), "basis": _bo.SCOPE}


@router.post("/posts/{post_id}/reactions", dependencies=_ASKS)
async def qep_community_react(post_id: str, body: ReactionIn, user: dict | None = Depends(get_current_user)):
    """W1914 - a reaction of the fixed list, given or taken back."""
    return _do(_bo.react, _who(_bo.caller, user), post_id, body.reaction)


@router.post("/posts/{post_id}/helpful", dependencies=_ASKS)
async def qep_community_helpful(post_id: str, body: HelpfulIn, user: dict | None = Depends(get_current_user)):
    """W1914 - peer Q&A: the person who asked marks the reply that helped (a peer's answer, never a ruling)."""
    return _do(_bo.helpful, _who(_bo.caller, user), post_id, body.reply_id)


@router.post("/posts/{post_id}/share", dependencies=_ASKS)
async def qep_community_share(post_id: str, body: ShareIn, user: dict | None = Depends(get_current_user)):
    """W1914 - in-platform sharing: with a person who may read the post's board, by their account's name only."""
    return _do(_bo.share, _who(_bo.caller, user), post_id, body.to)


@router.get("/shares/mine", dependencies=_ASKS)
async def qep_community_shares(user: dict | None = Depends(get_current_user)):
    """W1914 - posts shared with the caller, while the caller may still read each one's board."""
    return _do(_bo.shares_mine, _who(_bo.caller, user))


# ── events (hold H65) ─────────────────────────────────────────────────────────────────────────────────────────────
@router.get("/events", dependencies=_ASKS)
async def qep_community_events(user: dict | None = Depends(get_current_user)):
    """W1915 - the events of the caller's boards, the organiser named; never an address."""
    return _do(_ev.listing, _who(_ev.caller, user))


@router.post("/boards/{board_id}/events", dependencies=_ASKS)
async def qep_community_organise(board_id: str, body: EventIn, user: dict | None = Depends(get_current_user)):
    """W1915 - an event on a board the caller is in, online or in person, the caller its named organiser."""
    return _do(_ev.organise, _who(_ev.caller, user), board_id, body.model_dump())


@router.get("/events/{community_event_id}", dependencies=_ASKS)
async def qep_community_event(community_event_id: str, user: dict | None = Depends(get_current_user)):
    """W1915 - one event: an in-person address only to its organiser and to people whose RSVP says going."""
    return _do(_ev.read, _who(_ev.caller, user), community_event_id)


@router.post("/events/{community_event_id}/rsvp", dependencies=_ASKS)
async def qep_community_rsvp(community_event_id: str, body: RsvpIn, user: dict | None = Depends(get_current_user)):
    """W1915 - the caller's own RSVP, going or not going."""
    return _do(_ev.rsvp, _who(_ev.caller, user), community_event_id, body.going)


@router.post("/events/{community_event_id}/cancel", dependencies=_ASKS)
async def qep_community_cancel(community_event_id: str, user: dict | None = Depends(get_current_user)):
    """W1915 - the named organiser cancels the event; it is kept."""
    return _do(_ev.cancel, _who(_ev.caller, user), community_event_id)


# ── Ask a Scholar by people (hold H14) ────────────────────────────────────────────────────────────────────────────
@router.post("/scholar/questions", dependencies=_ASKS)
async def qep_community_ask(body: QuestionIn, user: dict | None = Depends(get_current_user)):
    """W1915 - a question to the rostered scholars, in the caller's own words."""
    return _do(_sq.ask, _who(_sq.caller, user), body.text, body.passages, body.may_publish)


@router.get("/scholar/questions/mine", dependencies=_ASKS)
async def qep_community_my_questions(user: dict | None = Depends(get_current_user)):
    """W1915 - the caller's questions, each with the answer its scholar released through the gate (or that it waits)."""
    return _do(_sq.mine, _who(_sq.caller, user))


@router.get("/scholar/answers", dependencies=_ASKS)
async def qep_community_answers(user: dict | None = Depends(get_current_user)):
    """W1915 - answers released through the gate under the scholar's name, whose askers let them be shown."""
    return _do(_sq.published, _who(_sq.caller, user))


@router.get("/scholar/queue", dependencies=_ASKS)
async def qep_community_scholar_queue(user: dict | None = Depends(get_current_user)):
    """W1915 - a rostered scholar's queue, read from their own plain account; never who asked."""
    return _do(_sq.queue, _who(_sq.caller, user))


@router.post("/scholar/questions/{question_id}/answer", dependencies=_ASKS)
async def qep_community_scholar_answer(question_id: str, body: AnswerIn,
                                       user: dict | None = Depends(get_current_user)):
    """W1915 - a rostered scholar writes a version of an answer, put to the scholar review's gate for their release."""
    return _do(_sq.answer, _who(_sq.caller, user), question_id, body.text, body.passages)
