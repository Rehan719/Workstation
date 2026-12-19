"""AN ORGANISATION MEETING JOINED LIVE BY ITS INVITEES (W2213, merged round G17 (R08); P9.8 clauses 2 and 7, on the
domain-neutral live core agentic_core/live/rooms.py, seam 22).

Served by agentic_core/api/org.py (/api/v1/org/{vsb_id}/meetings/{meeting_id}/live...): the organisation's channels'
gate first (sign-in off 423, a CHILD'S ACCOUNT 403 - so no child is ever in an organisation's room - a caller who is not
a member now answered as for an id that names nothing, the hold H44), then the meeting's own readers (its organiser and
invitees; a board meeting the Board's: anyone else, a member not invited among them, is answered as for no meeting, so a
non-invitee cannot join, signal or read), then the live sessions' hold (H15, "live sessions; their recording and
transcription store": it opens for the Owner's review accounts only, and stays held for everyone else).

A meeting that is cancelled is not joined. Audio first, video optional: the page asks the browser for audio, and for
video only when the person turns it on; media goes browser to browser on the platform's own network, with host
candidates only (the live core refuses any other) and no relay (RELAY_EMPTY). The room's key is ("org-meeting",
"{vsb_id}/{meeting_id}"). Peers are opaque ids: no answer names an account. The connectivity counts of each session are
written to the meeting's record store (agentic_core/org/meeting_store.py record_session) as counts, no person named.
Screen share and the whiteboard (FU-2718, merged round G52): W1917 built them once, on the live core
(agentic_core/live/screen.py, whiteboard.py), with one set of routes (agentic_core/live/share_routes.py); the
organisation's meeting reuses them behind this same gate chain (api/org.py mounts them with shared() below), host
candidates only and no relay, and the page reuses W1917's own components. Each room carries its entity's scope, so the
core refuses a join from any other entity (rooms.MIXED).
"""
from __future__ import annotations

from typing import Any, Dict

from agentic_core.live import rooms

DOMAIN = "org-meeting"
SCREEN_SHARE = ("screen share and the whiteboard: the people in this meeting only, browser to browser on the platform's own "
                "network (host candidates only, no relay); nothing is recorded")
CANCELLED = "This meeting was cancelled, so it is not joined. Nothing was joined."


def key(vsb_id: str, meeting_id: str):
    return (DOMAIN, f"{vsb_id}/{meeting_id}")


def scope(vsb_id: str) -> str:
    return f"entity:{vsb_id}"


def shared(request: Any, user: Any):
    """FU-2718 (G52) - the gate of the screen share and whiteboard routes (agentic_core/live/share_routes.py): the
    organisation's channels' gate, the meeting's own readers and the live sessions' hold H15 (api/org.py _live), then
    the meeting's room. The organiser leads (a new whiteboard page); no text check beyond the core's."""
    from agentic_core.api import org as _org
    from agentic_core.live.share_routes import Room
    p = request.path_params
    vid, u, me, here, m = _org._live(p.get("vsb_id"), p.get("meeting_id"), user)
    return Room(key=key(vid, m["meeting_id"]), account=me, leads=me == m.get("organiser"))


def join(vsb_id: str, m: Dict[str, Any], me: str, user: Any) -> Dict[str, Any]:
    from agentic_core.auth import core as _core
    from agentic_core.org.meetings import is_ai
    if m.get("state") == "cancelled":
        raise rooms.Refused(409, CANCELLED)
    out = rooms.join(key(vsb_id, m["meeting_id"]), me, kind="ai" if is_ai(user) else "person",
                     child=bool(isinstance(user, dict) and _core.is_child_account(user)), scope=scope(vsb_id))
    return {**out, "audio_first": True, "video": "optional: the person turns it on", "screen_share": SCREEN_SHARE}


def signal(vsb_id: str, meeting_id: str, me: str, to_peer: str, kind: str, payload: str) -> Dict[str, Any]:
    return rooms.signal(key(vsb_id, meeting_id), me, to_peer, kind, payload)


def take(vsb_id: str, meeting_id: str, me: str) -> Dict[str, Any]:
    return rooms.take(key(vsb_id, meeting_id), me)


def leave(vsb_id: str, meeting_id: str, me: str) -> Dict[str, Any]:
    from agentic_core.org import meeting_store
    out = rooms.leave(key(vsb_id, meeting_id), me)
    if out.get("left"):
        meeting_store.record_session(vsb_id, meeting_id, out["session_id"], out["counts"])
    return {"left": bool(out.get("left"))}


def report(vsb_id: str, meeting_id: str, me: str, outcome: str) -> Dict[str, Any]:
    from agentic_core.org import meeting_store
    out = rooms.report(key(vsb_id, meeting_id), me, outcome)
    meeting_store.record_session(vsb_id, meeting_id, out["session_id"], out["counts"])
    return out


def state(vsb_id: str, meeting_id: str) -> Dict[str, Any]:
    return {**rooms.state(key(vsb_id, meeting_id)), "ice_servers": list(rooms.ICE_SERVERS),
            "host_candidates_only": True, "screen_share": SCREEN_SHARE}
