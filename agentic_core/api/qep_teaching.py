"""Live teaching sessions, held (merged round G52: W1916, P6.8 clauses 1 and 3; W1917, P6.8 clause 2). One mount line
in agentic_core/app_mvp.py. Every answer comes from religious_domain/teaching_sessions.py and the live core
(agentic_core/live/); this module only asks them. Every route asks teaching_sessions.caller FIRST (the circle's gate:
sign-in off 423, a child's account 403, H28; then the live sessions' hold H15: 423 with what opens it).

  GET  /api/v1/qep/teaching                                     the caller's sessions and the held state
  POST /api/v1/qep/teaching                                     the circle's teacher schedules a session
  GET  /api/v1/qep/teaching/{teaching_id}                       one of the caller's sessions (another's: 404)
  POST /api/v1/qep/teaching/{teaching_id}/cancel                the teacher cancels it (kept, never deleted)
  GET  /api/v1/qep/teaching/{teaching_id}/live                  the room as counts
  POST /api/v1/qep/teaching/{teaching_id}/live/join             join (the teacher first); ?room=breakout: the breakout
  POST /api/v1/qep/teaching/{teaching_id}/live/signal           a signal to a peer (host candidates only)
  GET  /api/v1/qep/teaching/{teaching_id}/live/signals          the caller's signals
  POST /api/v1/qep/teaching/{teaching_id}/live/leave            leave
  POST /api/v1/qep/teaching/{teaching_id}/live/connectivity     one pair's outcome, counted
  POST /api/v1/qep/teaching/{teaching_id}/live/lines            a chat line or a caption, typed by a person
  GET  /api/v1/qep/teaching/{teaching_id}/live/lines            the lines after ?since=N
  GET  /api/v1/qep/teaching/{teaching_id}/live/materials        the session's shared materials
  POST /api/v1/qep/teaching/{teaching_id}/live/materials        the teacher shares a reference in the session's scope
  GET  /api/v1/qep/teaching/{teaching_id}/live/breakouts        the caller's breakout, if put in one
  POST /api/v1/qep/teaching/{teaching_id}/live/breakouts        the teacher splits the room (never mixing scopes)
  POST /api/v1/qep/teaching/{teaching_id}/live/breakouts/end    the teacher ends the split
  GET  /api/v1/qep/teaching/{teaching_id}/records               the session's MADE-UP records (held)
  POST /api/v1/qep/teaching/{teaching_id}/records/capture       held for every account (423)
  POST /api/v1/qep/teaching/{teaching_id}/records/transcribe    held for every account (423) until the recording policy's
                                                                 dated record; then made-up recordings, review accounts only
and the screen share and whiteboard of the shared live core (agentic_core/live/share_routes.py), mounted under
/teaching/{teaching_id}/live behind the same gate. ?room=breakout on signal, signals, leave and connectivity, and on
the screen and whiteboard routes, works in the caller's breakout room. Nothing here deletes anything.
"""
from __future__ import annotations

from typing import List, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from agentic_core.auth.core import get_current_user
from agentic_core.live import breakout as _bo
from agentic_core.live import captions as _cap
from agentic_core.live import rooms as _rooms
from agentic_core.live import share_routes as _share
from agentic_core.live import whiteboard as _wb
from agentic_core.religious_domain import teaching_sessions as _ts
from agentic_core.religious_domain.roles import RoledRoute as _RoledRoute

router = APIRouter(prefix="/api/v1/qep", tags=["qep"], route_class=_RoledRoute)
_ASKS = [Depends(get_current_user)]
_T = "/teaching/{teaching_id}"
Room = Literal["main", "breakout"]


def _do(fn, *args, **kw):
    try:
        return fn(*args, **kw)
    except (_ts.Refusal, _rooms.Refused) as r:
        raise HTTPException(status_code=r.status, detail=r.detail)


def _who(user) -> dict:
    return _do(_ts.caller, user if isinstance(user, dict) else None)


def _room(user, teaching_id: str, room: str = "main"):
    who = _who(user)
    return who, _do(_ts.room_of, who, str(teaching_id)[:20], room == "breakout")


class ScheduleIn(BaseModel):
    model_config = {"extra": "forbid"}
    kind: str = Field(..., max_length=12)
    learners: List[str] = Field(..., max_length=_rooms.MESH_CAP)
    starts_at: str = Field(..., max_length=20)
    minutes: int = Field(...)
    title: str = Field(..., min_length=1, max_length=200)


class SignalIn(BaseModel):
    model_config = {"extra": "forbid"}
    to_peer: str = Field(..., max_length=20)
    kind: str = Field(..., max_length=12)
    payload: str = Field("", max_length=16000)


class OutcomeIn(BaseModel):
    model_config = {"extra": "forbid"}
    outcome: str = Field(..., max_length=12)


class LineIn(BaseModel):
    model_config = {"extra": "forbid"}
    kind: str = Field(..., max_length=10)
    text: str = Field(..., min_length=1, max_length=_cap.LINE_CAP)


class MaterialIn(BaseModel):
    model_config = {"extra": "forbid"}
    kind: str = Field(..., max_length=12)
    ref: str = Field(..., min_length=1, max_length=40)


class SplitIn(BaseModel):
    model_config = {"extra": "forbid"}
    groups: List[List[str]] = Field(..., max_length=_rooms.MESH_CAP)


@router.get("/teaching", dependencies=_ASKS)
async def teaching_mine(user: dict | None = Depends(get_current_user)):
    """W1916 - the caller's own teaching sessions (as teacher or learner) and the held state (H15)."""
    return _do(_ts.mine, _who(user))


@router.post("/teaching", dependencies=_ASKS)
async def teaching_schedule(body: ScheduleIn, user: dict | None = Depends(get_current_user)):
    """W1916 - the circle's named teacher schedules a one-to-one or group session with learners of their own circle."""
    return _do(_ts.schedule, _who(user), body.kind, body.learners, body.starts_at, body.minutes, body.title)


@router.get(_T, dependencies=_ASKS)
async def teaching_read(teaching_id: str, user: dict | None = Depends(get_current_user)):
    """W1916 - one of the caller's sessions; any other id is answered as none."""
    return _do(_ts.read, _who(user), str(teaching_id)[:20])


@router.post(_T + "/cancel", dependencies=_ASKS)
async def teaching_cancel(teaching_id: str, user: dict | None = Depends(get_current_user)):
    """W1916 - the teacher cancels a session (kept as cancelled; nothing is deleted)."""
    return _do(_ts.cancel, _who(user), str(teaching_id)[:20])


@router.get(_T + "/live", dependencies=_ASKS)
async def teaching_live(teaching_id: str, user: dict | None = Depends(get_current_user)):
    """W1916 - the room as counts: how many joined, the mesh cap, the relay's answer (none is hosted)."""
    who, (k, me, leads, s) = _room(user, teaching_id)
    return {**_rooms.state(k), "ice_servers": list(_rooms.ICE_SERVERS), "host_candidates_only": True,
            "screen_share": _share.screen.SAID, "said": _ts.SAID}


@router.post(_T + "/live/join", dependencies=_ASKS)
async def teaching_join(teaching_id: str, room: Room = "main", user: dict | None = Depends(get_current_user)):
    """W1916 - join the session's room (a learner once the teacher is in); room=breakout: the caller's breakout."""
    who = _who(user)
    if room == "breakout":
        k, me, leads, s = _do(_ts.room_of, who, str(teaching_id)[:20])
        _do(_ts._may_join, s, who)
        from agentic_core.auth import core as _core
        return _do(_bo.join, k, me, child=bool(_core.is_child_account(who)))
    return _do(_ts.join, who, str(teaching_id)[:20])


@router.post(_T + "/live/signal", dependencies=_ASKS)
async def teaching_signal(teaching_id: str, body: SignalIn, room: Room = "main",
                          user: dict | None = Depends(get_current_user)):
    """W1916 - a signal to a peer of the same room: host candidates only, nothing else is passed."""
    who, (k, me, leads, s) = _room(user, teaching_id, room)
    return _do(_rooms.signal, k, me, body.to_peer, body.kind, body.payload)


@router.get(_T + "/live/signals", dependencies=_ASKS)
async def teaching_signals(teaching_id: str, room: Room = "main", user: dict | None = Depends(get_current_user)):
    """W1916 - the signals queued for the caller, taken as read."""
    who, (k, me, leads, s) = _room(user, teaching_id, room)
    return _do(_rooms.take, k, me)


@router.post(_T + "/live/leave", dependencies=_ASKS)
async def teaching_leave(teaching_id: str, room: Room = "main", user: dict | None = Depends(get_current_user)):
    """W1916 - leave the room (never refused for a standing that has ended: review 1, G52)."""
    who = _who(user)
    k, me, leads, s = _do(_ts.room_of, who, str(teaching_id)[:20], room == "breakout", standing=False)
    return {"left": bool(_rooms.leave(k, me).get("left"))}


@router.post(_T + "/live/connectivity", dependencies=_ASKS)
async def teaching_connectivity(teaching_id: str, body: OutcomeIn, room: Room = "main",
                                user: dict | None = Depends(get_current_user)):
    """W1916 - one pair's outcome, counted with no person named."""
    who, (k, me, leads, s) = _room(user, teaching_id, room)
    return _do(_rooms.report, k, me, body.outcome)


@router.post(_T + "/live/lines", dependencies=_ASKS)
async def teaching_say(teaching_id: str, body: LineIn, room: Room = "main",
                       user: dict | None = Depends(get_current_user)):
    """W1916, W1917 - a chat line or a caption typed by a person in the room, labelled by role and not verified."""
    who, (k, me, leads, s) = _room(user, teaching_id, room)
    return _do(_cap.say, k, me, body.kind, body.text, None, _ts.typed_by(s, who))


@router.get(_T + "/live/lines", dependencies=_ASKS)
async def teaching_lines(teaching_id: str, since: int = 0, room: Room = "main",
                         user: dict | None = Depends(get_current_user)):
    """W1916, W1917 - the room's typed lines after `since`, to its people only."""
    who, (k, me, leads, s) = _room(user, teaching_id, room)
    return _do(_cap.read, k, me, max(0, since))


@router.get(_T + "/live/materials", dependencies=_ASKS)
async def teaching_materials(teaching_id: str, user: dict | None = Depends(get_current_user)):
    """W1917 - the session's shared materials, to its people in the room only."""
    who, (k, me, leads, s) = _room(user, teaching_id)
    return {"materials": _do(_wb.materials, k, me)}


@router.post(_T + "/live/materials", dependencies=_ASKS)
async def teaching_share(teaching_id: str, body: MaterialIn, user: dict | None = Depends(get_current_user)):
    """W1917 - the teacher shares a passage id or an assignment of the session's own circle; nothing else."""
    who, (k, me, leads, s) = _room(user, teaching_id)
    shown = _do(_ts.material, who, s["id"], body.model_dump())
    return _do(_wb.share_material, k, me, shown)


@router.get(_T + "/live/breakouts", dependencies=_ASKS)
async def teaching_breakout_mine(teaching_id: str, user: dict | None = Depends(get_current_user)):
    """W1917 - the breakout the caller was put in, if any."""
    who, (k, me, leads, s) = _room(user, teaching_id)
    return _do(_bo.mine, k, me)


@router.post(_T + "/live/breakouts", dependencies=_ASKS)
async def teaching_breakout_split(teaching_id: str, body: SplitIn, user: dict | None = Depends(get_current_user)):
    """W1917 - the teacher splits a group session's room into breakouts that never mix circles or institutions."""
    who, (k, me, leads, s) = _room(user, teaching_id)
    if not leads or s.get("kind") != "group":
        raise HTTPException(status_code=403, detail=_ts.NOT_A_TEACHER)
    return _do(_bo.split, k, me, body.groups)


@router.post(_T + "/live/breakouts/end", dependencies=_ASKS)
async def teaching_breakout_end(teaching_id: str, user: dict | None = Depends(get_current_user)):
    """W1917 - the teacher ends the split; everyone is back in the session's room."""
    who, (k, me, leads, s) = _room(user, teaching_id)
    if not leads:
        raise HTTPException(status_code=403, detail=_ts.NOT_A_TEACHER)
    return _do(_bo.end, k, me)


@router.get(_T + "/records", dependencies=_ASKS)
async def teaching_records(teaching_id: str, user: dict | None = Depends(get_current_user)):
    """W1916 (clause 3) - the session's records: made-up items only, held."""
    return _do(_ts.records, _who(user), str(teaching_id)[:20])


@router.post(_T + "/records/capture", dependencies=_ASKS)
async def teaching_capture(teaching_id: str, user: dict | None = Depends(get_current_user)):
    """W1916 (clause 3) - recording is held for every account: no recording policy is approved."""
    return _do(_ts.capture, _who(user), str(teaching_id)[:20])


@router.post(_T + "/records/transcribe", dependencies=_ASKS)
def teaching_transcribe(teaching_id: str, user: dict | None = Depends(get_current_user)):
    """W1916 (clause 3) - held for every account until the recording policy's dated record (G158, FU-2895): then the
    session's made-up recordings, for a review account only. Plain def: an engine's run never blocks the server."""
    return _do(_ts.transcribe, _who(user), str(teaching_id)[:20])


def _shared(request: Request, user) -> _share.Room:
    """The gate of the shared screen and whiteboard routes: the same chain, then the session's room (or breakout)."""
    room = request.query_params.get("room", "main")
    if room not in ("main", "breakout"):
        raise HTTPException(status_code=422, detail="room is main or breakout")
    who, (k, me, leads, s) = _room(user, request.path_params.get("teaching_id", ""), room)
    return _share.Room(key=k, account=me, leads=leads, role=_ts.typed_by(s, who))


_share.mount(router, _T + "/live", _shared)
