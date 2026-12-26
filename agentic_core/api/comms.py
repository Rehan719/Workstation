"""AN ENTITY'S CHANNELS AND MESSAGES, SERVED (W2204, merged round R03; P9.4 clauses 1-10).

    GET  /api/v1/org/{vsb_id}/channels                                    the caller's channels in the entity
    POST /api/v1/org/{vsb_id}/channels                                    make one {kind, title, members, posters}
    POST /api/v1/org/{vsb_id}/channels/{channel_id}/archive               read-only from now (never deleted)
    GET  /api/v1/org/{vsb_id}/channels/{channel_id}/messages?since_seq&limit   catch-up by sequence, oldest first
    POST /api/v1/org/{vsb_id}/channels/{channel_id}/messages              post {body, idempotency_key, reply_to,
                                                                          needs_ack, links}
    PUT  /api/v1/org/{vsb_id}/channels/{channel_id}/messages/{message_id} the author edits (a version appended)
    POST /api/v1/org/{vsb_id}/channels/{channel_id}/messages/{message_id}/remove   the author or the owner, asked first
    GET  /api/v1/org/{vsb_id}/channels/{channel_id}/messages/{message_id}/versions the channel's readers
    POST /api/v1/org/{vsb_id}/channels/{channel_id}/messages/{message_id}/ack      only where the author asked
    PUT  /api/v1/org/{vsb_id}/channels/{channel_id}/read {seq}            the caller's own read marker
    GET  /api/v1/org/{vsb_id}/channels/{channel_id}/marks                 the caller's own markers, to the caller
    GET  /api/v1/org/{vsb_id}/channels/stream                             new messages of the caller's channels (SSE)
    GET  /api/v1/org/{vsb_id}/messages/export                             every message the caller wrote here
    POST /api/v1/org/{vsb_id}/channels/{channel_id}/repair {confirm_last} a person in it, the last number typed
                                                                          back: a lost head written again (FU-3025)
    GET  /api/v1/org/{vsb_id}/between/{other}?since_seq&limit             the channel shared with another entity, and
    POST /api/v1/org/{vsb_id}/between/{other} {body, idempotency_key}     a message into it (FU-2987; held, H67)
    POST /api/v1/org/{vsb_id}/between/{other}/{message_id}/remove {confirm_seq}   its author takes their own message
                                                                          out of it, asked first (FU-3068)
    POST /api/v1/org/{vsb_id}/between/{other}/repair {confirm_last}       a member of either who has written in it, the
                                                                          last number typed back (FU-3068; G164)
    POST /api/v1/org/{vsb_id}/between/{other}/ask {operation}             one S0 read of the other entity as an A2A task,
                                                                          under an agreement naming it (G44a; held, H67)

IN THIS ORDER, before anything is read or written: sign-in off answers 423 (SIGNED_OUT: nothing is kept for a person
then); a child's account 403 (child mode's floor refuses it first; CHILD_NEVER says it again); a caller who is not a
member of the entity now (agentic_core/org/comms.py's Here, read from W2202's members()) - another entity's owner, a
person whose seat ended, an administrator holding no seat - is answered NOT_FOUND, exactly as an id that names nothing
(the same status, body and headers: never a 403 saying it exists); then the hold (HOLD_ID, "organisation channels and
messages"): with sign-in on only the Owner's review accounts are answered, every other account 423 with HELD. Then a
channel, a message or a version that the caller does not read now is NOT_FOUND too. The export asks no membership: a
person's own words are theirs to take after their seat ends.

THE STREAM (the agent hub's pattern, agentic_core/api/agent_hub.py; one process, as the release machine runs one
server): a message stored is handed to the open streams of the channel's readers. At every delivery batch (one per
message stored) the entity's members are read ONCE (Here), the users store ONCE and the holds register ONCE, and each
open stream of the entity is judged against them: a stream whose sign-in ended (agentic_core/auth/held_sign_in.py),
whose account is no longer a member, or for whose account the hold no longer opens (review 2: judged from the same
users-store read, as revocation is, and counted as no new use) is ended with an "access ended" event saying why; while
a stream is sent nothing it is judged the same way at each keep-alive (_CHECK_S). A stream whose queue fills is sent
one "gap" event and fetches what it missed by sequence. A reader's own "delivered up to" moves only after the
connection took a frame, over the frames taken without a hole (review 2: never at the post, so a frame dropped from a
full queue is never claimed), written once for every reader whose frames were taken meanwhile (_TAKEN).
No heartbeat payload beyond a comment line, and no presence: nothing tells anyone who is connected.
"""
from __future__ import annotations

import asyncio
import json
import re
from typing import Any, AsyncIterator, Dict, List, Optional, Set, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from agentic_core.interop.agui.adapter import respond as agui_respond   # W3313 (G21): the one adapter call
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from agentic_core.auth import held_sign_in
from agentic_core.auth.core import get_current_user
from agentic_core.org import comms

router = APIRouter(prefix="/api/v1/org", tags=["organisation"])

HOLD_ID = comms.HOLD_ID
HELD = ("Held: an organisation's channels and messages are built and held from the public until the solicitor's view, "
        "a store whose cost does not grow with each channel, and the Owner's dated release. They are open only to the "
        "Owner's review accounts (hold H44), and this account is not one of them. Nothing was read or written.")
SIGNED_OUT = ("Sign-in is off, so nothing is kept here: channels and messages are kept only for a signed-in person. "
              "Nothing was read or written.")
CHILD_NEVER = ("This is a child's account: an organisation's channels and messages are never opened to a child's "
               "account. Nothing was read or written.")
#  review 2: one sentence, true for every case it answers - an id that names nothing, an entity or channel the caller
#  does not read, and a message the caller reads but may not change (another member's, to edit or remove)
NOT_FOUND = "Nothing of that id is open to you for this, so nothing was read or changed."
SIGN_IN = "Sign in to read or write messages. Nothing was read or written."
INTER_ENTITY = ("A channel here is this entity's alone: its members are members of this entity only (the Owner's "
                "question HQ12). Two entities share a channel only while an agreement both owners made names it, and "
                "that channel is held (H67). Nothing was written.")
ACCESS_ENDED = ("The stream has ended: this account is no longer a member of the entity, so the entity's channels "
                "are not sent to it. Nothing more will be sent.")
HOLD_ENDED = ("The stream has ended: the hold on an organisation's channels and messages no longer opens for this "
              "account. Nothing more will be sent.")
STORE_ENDED = ("The stream has ended: the entity's members could not be read, so nothing is sent until they can be. "
               "Open it again later and fetch what was missed with since_seq.")
GAP = "some messages were not sent to this stream while it was slow: fetch them with since_seq"
_CHECK_S = 15.0                    # how often, at most, a stream sent nothing is judged again (its keep-alive)
_QUEUE = 256
_STREAMS: list = []                # the open streams of this process: each its account, entity and queue (_Sub)
#  review 2 - frames the connections took and whose markers are not yet written: (entity, channel) -> account -> seqs
_TAKEN: Dict[Tuple[str, str], Dict[str, List[int]]] = {}
_WRITING: Set[Tuple[str, str]] = set()     # the (entity, channel) pairs whose markers are being written now


class _Sub:
    """One open stream: whose (account id and the sign-in it was opened with), which entity, and its queue."""

    def __init__(self, vsb_id: str, me: str, user: Dict[str, Any], held: Optional[dict]):
        self.vsb_id, self.me, self.user, self.held = vsb_id, me, user, held
        self.queue: asyncio.Queue = asyncio.Queue(maxsize=_QUEUE)
        self.ended: Optional[str] = None
        self.dropped = False


class ChannelIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: str = Field(..., min_length=1, max_length=40)
    title: str = Field("", max_length=comms.TITLE_CAP)
    members: List[str] = Field(default_factory=list, max_length=comms.NAMED_CAP,
                               description="seat ids held by appointed people, or \"owner\"")
    posters: List[str] = Field(default_factory=list, max_length=comms.NAMED_CAP)


class LinkIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: str = Field(..., max_length=20)
    id: str = Field(..., min_length=1, max_length=120)


class MessageIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    body: str = Field(..., min_length=1, max_length=comms.BODY_CAP)
    idempotency_key: str = Field(..., min_length=1, max_length=comms.KEY_CAP)
    reply_to: Optional[str] = Field(None, max_length=40)
    needs_ack: bool = False
    links: List[LinkIn] = Field(default_factory=list, max_length=comms.LINKS_CAP)


class EditIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    body: str = Field(..., min_length=1, max_length=comms.BODY_CAP)


class RemoveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    #  review of G144: a number itself; `true` was read as 1, so it took message 1 with nothing typed back
    confirm_seq: StrictInt = Field(..., description="the message's own number, typed back")


class RepairIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm_last: Optional[StrictInt] = Field(None, ge=0, description="the last message number the repair takes, typed back")


class BetweenIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    body: str = Field(..., min_length=1, max_length=comms.BODY_CAP)
    idempotency_key: str = Field(..., min_length=1, max_length=comms.KEY_CAP)


class ReadIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    seq: int = Field(..., ge=0)


def _signed_in() -> bool:
    from agentic_core.auth.core import auth_enabled
    return auth_enabled()


def _refused(e: comms.Refused) -> HTTPException:
    if isinstance(e, comms.NotYours):
        return HTTPException(status_code=404, detail=NOT_FOUND)
    return HTTPException(status_code=e.status, detail=e.detail)


def _caller(user) -> Dict[str, Any]:
    """The signed-in person, before the entity is read: 423 with sign-in off, 401 with no person, 403 a child."""
    if not _signed_in():
        raise HTTPException(status_code=423, detail=SIGNED_OUT)
    u = user if isinstance(user, dict) else None
    if not u or not u.get("username") or not u.get("user_id"):
        raise HTTPException(status_code=401, detail=SIGN_IN)
    from agentic_core.auth import core as _core
    if _core.is_child_account(u):
        raise HTTPException(status_code=403, detail=CHILD_NEVER)
    return u


def _hold(u: Dict[str, Any]) -> None:
    from agentic_core import holds
    if not holds.is_open("H44", u):
        raise HTTPException(status_code=423, detail=HELD)


def _gate(vsb_id: str, user, hold=None) -> tuple:
    """(entity id, caller, caller's account id, Here) for a member of the entity, the hold open; else the refusal.
    `hold` is the hold asked in its place (default H44's)."""
    _held = hold or _hold
    u = _caller(user)
    vid = str(vsb_id)[:120]
    try:
        here = comms.Here(vid)
    except comms.Refused as e:
        #  W2204 review 1 - the members cannot be read: the owner and an account the entity's channels already name
        #  are told it is broken (503); anyone else is answered exactly as for an id that names nothing
        if e.status == 503 and not comms.known_here(vid, u):
            raise HTTPException(status_code=404, detail=NOT_FOUND)
        _held(u)
        raise _refused(e)
    me = str(u["user_id"])
    if here.vsb is None or me not in here.ids:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    _held(u)
    return vid, u, me, here


def _channel(vid: str, channel_id: str, me: str, here) -> Dict[str, Any]:
    try:
        return comms.find_channel(vid, str(channel_id)[:40], me, here)
    except comms.Refused as e:
        raise _refused(e)


def _run(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except comms.Refused as e:
        raise _refused(e)


@router.get("/{vsb_id}/channels")
def channels_list(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """The caller's channels in this entity (members only; see the module's words)."""
    vid, u, me, here = _gate(vsb_id, user if isinstance(user, dict) else None)
    out = []
    made_with = _meetings_by_channel(vid, me, here)
    for c in _run(comms.read_channels, vid):
        if me in comms.readers(c, here):
            try:
                marks = comms.marks_of(vid, c, me)
            except comms.Refused as e:
                #  FU-3068 - one channel whose record cannot be read no longer refuses the whole list: it is listed as
                #  not read, in the refusal's own words, with no number guessed, and the others are listed beside it
                if e.status != 503:
                    raise _refused(e)
                out.append({**comms.channel_shown(c, here, me, {}, None), "may_post": False, "not_read": e.detail,
                            #  the Owner's ruling of 26 Dec 2026 ("Yes, only people in it"): each of its readers
                            "may_repair": True})
                continue
            row = comms.channel_shown(c, here, me, {me: {"read": marks["read_up_to"],
                                                         "delivered": marks["delivered_up_to"]}},
                                      marks["last_seq"])
            told = comms.repaired_shown(comms.open_log(vid, c["channel_id"]).last_repair(), vid)
            if told:                                    # G164 (FU-3068) - its readers are told it was repaired
                row["repaired"] = told
            if c["channel_id"] in made_with:            # FU-2279 - the meeting it was made with, for its reader only
                row["meeting"] = made_with[c["channel_id"]]
            out.append(row)
    return {"vsb_id": vid, "channels": out, "not_encrypted": comms.NOT_ENCRYPTED, "who_reads": comms.WHO_READS}


def _meetings_by_channel(vid: str, me: str, here) -> Dict[str, Dict[str, Any]]:
    """FU-2279 (merged round G59; P9.7 clause 8) - each meeting's chat channel, keyed by its id, with the meeting it was
    made with (its id, title, start and state), only where this caller reads THAT MEETING now (its own rule,
    org/meetings.readers): a channel reader who is not the meeting's reader is told nothing of it. A meetings store that
    cannot be read names no meeting (the channel is listed as before)."""
    from agentic_core.org import meetings
    try:
        rows = meetings._read(vid)["meetings"]
    except Exception:                                   # noqa: BLE001 - nothing named rather than a guess
        return {}
    out: Dict[str, Dict[str, Any]] = {}
    for m in rows:
        ch = m.get("channel_id")
        if isinstance(ch, str) and ch and me in meetings.readers(m, here):
            out[ch] = {"meeting_id": m.get("meeting_id"), "title": str(m.get("title") or "")[:200],
                       "starts_at": m.get("starts_at"), "state": m.get("state")}
    return out


@router.post("/{vsb_id}/channels")
def channel_make(vsb_id: str, body: ChannelIn, user: dict | None = Depends(get_current_user)):
    """A member makes a direct, group, team or project channel naming its members by seat; the owner a board or an
    announcements channel. An inter-entity channel is not built."""
    vid, u, me, here = _gate(vsb_id, user if isinstance(user, dict) else None)
    if body.kind.strip().lower().replace("-", "_") in ("inter_entity", "interentity", "between_entities"):
        raise HTTPException(status_code=422, detail=INTER_ENTITY)
    c = _run(comms.create_channel, vid, me, here, body.kind, body.title, list(body.members), list(body.posters))
    return comms.channel_shown(c, here, me, {}, 0)


@router.post("/{vsb_id}/channels/{channel_id}/archive")
def channel_archive(vsb_id: str, channel_id: str, user: dict | None = Depends(get_current_user)):
    """The owner or the channel's maker makes it read-only. A channel is never deleted."""
    vid, u, me, here = _gate(vsb_id, user if isinstance(user, dict) else None)
    _channel(vid, channel_id, me, here)
    c = _run(comms.archive_channel, vid, str(channel_id), me, here)
    return comms.channel_shown(c, here, me, {}, None)


@router.post("/{vsb_id}/channels/{channel_id}/repair")
def channel_repair(vsb_id: str, channel_id: str, body: RepairIn, user: dict | None = Depends(get_current_user)):
    """G82 (FU-3025), G164 (FU-3068; the Owner's ruling of 26 Dec 2026, "Yes, only people in it") - a person in the
    channel, by their own act: a channel whose record of its last message was lost is given one written from the messages
    present, the last number typed back (409 says it until then). Nothing is dropped; the others in it are told."""
    vid, u, me, here = _gate(vsb_id, user if isinstance(user, dict) else None)
    c = _channel(vid, channel_id, me, here)
    _in_person(u)
    took = _run(comms.repair_channel, vid, c["channel_id"], me, here, body.confirm_last)
    _tell_repaired(vid, str(c.get("title") or c.get("kind") or "")[:80], comms.readers(c, here) - {me}, here)
    return {"channel_id": c["channel_id"], "repaired": True, "took": took, "told": TOLD}


TOLD = "The others in the channel are told here that it was repaired, by whom and when."


def _in_person(u: Dict[str, Any]) -> None:
    """A repair is a person's own act at their session: never an issued key's, a machine's or a service identity's."""
    from agentic_core.auth import owner_ids, testers
    why = owner_ids.person_refusal(u) or (None if testers.counts_as_decision(u) else testers.NOT_A_DECISION)
    if why:                                             # review 1 of G164 - nor an AI tester's account
        raise HTTPException(status_code=403, detail=why)


def _tell_repaired(vid: str, channel: str, others: Set[str], here) -> None:
    """The kind "channel_repaired" to those in the channel only, where each switched it on (every one of them reads it on
    the channel itself, whatever they switched on). A notice that cannot be stored never undoes the repair."""
    from agentic_core import notifications
    from agentic_core.config import StoreUnavailable
    ent = str((here.vsb or {}).get("name") or vid)[:80]
    for a in sorted(others):
        try:
            notifications.emit(a, "channel_repaired", {"entity": ent, "channel": channel}, f"/messages?entity={vid}")
        except (notifications.Refused, StoreUnavailable):
            continue


@router.get("/{vsb_id}/channels/{channel_id}/messages")
def messages_read(vsb_id: str, channel_id: str, since_seq: int = Query(0, ge=0),
                  limit: int = Query(comms.PAGE_DEFAULT, ge=1, le=comms.PAGE_MAX),
                  user: dict | None = Depends(get_current_user)):
    """The channel's messages after since_seq, oldest first (catch-up after a dropped stream)."""
    vid, u, me, here = _gate(vsb_id, user if isinstance(user, dict) else None)
    c = _channel(vid, channel_id, me, here)
    got, last, more, marks = _run(comms.page, vid, c, me, int(since_seq), int(limit))
    return {"channel_id": c["channel_id"], "messages": [comms.message_shown(m, vid, u, me, here) for m in got],
            "last_seq": last, "more": more, "yours": comms.marks_of(vid, c, me)}


async def _deliver(vid: str, c: Dict[str, Any], m: Dict[str, Any], here, accounts: Dict[str, Any],
                   table: Optional[Set[str]]) -> None:
    """Hand a stored message to the open streams of its readers, judging every open stream of the entity against
    the one membership read (here), the one users-store read (accounts) and the one register read (table) of this
    batch."""
    readers = comms.readers(c, here)
    frames: Dict[str, str] = {}        # W2204 review 1 - one rendering per reader, however many streams they hold
    for s in [s for s in list(_STREAMS) if s.vsb_id == vid]:
        why = _ended_why(s, here, accounts, table)
        if why:
            _end(s, why)
            continue
        if s.me not in readers:
            continue
        if s.me not in frames:
            shown = await asyncio.to_thread(comms.message_shown, m, vid, s.user, s.me, here)
            frames[s.me] = json.dumps({"event": "message", "message": shown})
        try:
            s.queue.put_nowait((c["channel_id"], m["seq"], frames[s.me]))
        except asyncio.QueueFull:
            s.dropped = True           # never claimed delivered: its reader's marker stops below it


def _hold_opens(s: _Sub, accounts: Dict[str, Any], table: Optional[Set[str]]) -> bool:
    """W2204 review 2 - whether the hold still opens for the stream's account, judged as holds.is_open judges it
    (sign-in on, the register's row opening for review accounts, the account held under that name with that id, not
    revoked, its guardian's access kept, a kind the Owner's command made) from this batch's one read of the users store
    and of the register; no new use is counted (the stream's opening counted it). A register not read: closed."""
    from agentic_core import holds
    from agentic_core.auth import core as _core
    if HOLD_ID in holds.NEVER_OPENS or not table or HOLD_ID not in table or not _core.auth_enabled():
        return False
    acct = accounts.get(s.user.get("username")) if isinstance(accounts, dict) else None
    if not isinstance(acct, dict) or acct.get("user_id") != s.user.get("user_id") or _core.access_revoked(acct):
        return False
    if _core.guardian_refusal(acct, lambda name: accounts.get(name)):
        return False
    return _core._review_kind_of(acct) is not None


def _register() -> Set[str]:
    """The holds the register opens for review accounts (built), read once for a batch; a register that cannot be read
    opens none (holds.review_opened then names no hold id, as holds.is_open opens nothing)."""
    from agentic_core import holds
    return set(holds.review_opened())


def _ended_why(s: _Sub, here, accounts: Dict[str, Any], table: Optional[Set[str]]) -> Optional[str]:
    why = held_sign_in.ended(s.held, accounts)
    if why:
        return f"The stream has ended. {why}"
    if s.me not in here.ids:
        return ACCESS_ENDED
    if not _hold_opens(s, accounts, table):
        return HOLD_ENDED
    return None


async def _taken(s: _Sub, channel_id: str, seq: int) -> None:
    """W2204 review 2 - the connection took this frame: its reader's "delivered up to" may move over it. Frames taken
    while a write for the same channel is under way join the next write, so readers' markers are written together
    (one write per channel at a time, not one per stream). A store that cannot be written leaves the markers where
    they were: they then claim less, never more."""
    key = (s.vsb_id, channel_id)
    _TAKEN.setdefault(key, {}).setdefault(s.me, []).append(seq)
    if key in _WRITING:
        return
    _WRITING.add(key)
    try:
        while _TAKEN.get(key):
            taken = _TAKEN.pop(key)
            #  shielded: a connection closed while its frames' markers are written does not stop the write
            await asyncio.shield(asyncio.to_thread(_mark, s.vsb_id, channel_id, taken))
    finally:
        _WRITING.discard(key)


def _mark(vid: str, channel_id: str, taken: Dict[str, List[int]]) -> int:
    try:
        return comms.mark_delivered(vid, channel_id, taken)
    except comms.Refused:
        return 0                       # an unreadable store: the markers stay where they were (they claim less)


def _end(s: _Sub, why: str) -> None:
    try:
        _STREAMS.remove(s)
    except ValueError:
        pass
    if s.ended is None:
        s.ended = why
    try:
        s.queue.put_nowait(None)
    except asyncio.QueueFull:
        pass                       # its generator reads s.ended at its next read or keep-alive


def _batch(vid: str):
    """One delivery batch's reads: the users store, the entity's members and the holds register, once each."""
    from agentic_core.auth import core as _core
    accounts = _core._load_users()
    accounts = accounts if isinstance(accounts, dict) else {}
    return comms.Here(vid, accounts), accounts, _register()


def _announce(vid: str, c: Dict[str, Any], me: str, here) -> int:
    """W2205 (merged round R04) - an announcement posted: the kind "announcement_posted" emitted to the channel's
    readers (not its author); only those who switched the kind on receive it. The facts are the entity's and the
    channel's titles, never the message's words."""
    from agentic_core import notifications
    ent = str((here.vsb or {}).get("name") or vid)[:80]
    n = 0
    for a in sorted(comms.readers(c, here) - {me}):
        try:
            if notifications.emit(a, "announcement_posted", {"entity": ent, "channel": str(c.get("title") or "")[:80]},
                                  f"/messages?entity={vid}"):
                n += 1
        except notifications.Refused:
            continue
    return n


MENTION = re.compile(r"(?<![A-Za-z0-9_])@([a-z][a-z0-9_-]{1,47})\b")


def _mention(vid: str, c: Dict[str, Any], m: Dict[str, Any], me: str, here) -> int:
    """FU-2277 (merged round G59; P9.5 clause 2) - the notice kind "mention": a message that names a seat (@<seat id>,
    or @owner) emits it to the person who holds that seat now, only when they read the channel and are not its author.
    The facts are the entity's and the channel's titles, never the message's words; only those who switched the kind on
    receive it."""
    from agentic_core import notifications
    ent = str((here.vsb or {}).get("name") or vid)[:80]
    readers = comms.readers(c, here)
    named = {here.account_for_seat(s) for s in MENTION.findall(str(m.get("body") or ""))[:20]}
    n = 0
    for a in sorted(x for x in named if x and x in readers and x != me):
        try:
            if notifications.emit(a, "mention", {"entity": ent, "channel": str(c.get("title") or "")[:80]},
                                  f"/messages?entity={vid}"):
                n += 1
        except notifications.Refused:
            continue
    return n


@router.post("/{vsb_id}/channels/{channel_id}/messages")
async def message_post(vsb_id: str, channel_id: str, body: MessageIn, user: dict | None = Depends(get_current_user)):
    """Store one message, the author stamped by the server; a repeat of its key within a day returns the first."""
    vid, u, me, here = await asyncio.to_thread(_gate, vsb_id, user if isinstance(user, dict) else None)
    c = await asyncio.to_thread(_channel, vid, channel_id, me, here)
    try:
        m, new = await asyncio.to_thread(comms.post, vid, c, me, here, body.body, body.idempotency_key,
                                         body.reply_to, body.needs_ack, [x.model_dump() for x in body.links])
    except comms.Refused as e:
        raise _refused(e)
    if new:
        try:
            batch_here, accounts, table = await asyncio.to_thread(_batch, vid)
        except comms.Refused:
            #  the members cannot be read now: the message is stored, and every open stream of the entity is ended
            #  (fail closed) with the sentence saying so; its readers fetch it by since_seq
            for s in [s for s in list(_STREAMS) if s.vsb_id == vid]:
                _end(s, STORE_ENDED)
        else:
            await _deliver(vid, c, m, batch_here, accounts, table)
        if c.get("kind") == "announcements":            # W2205 - the notice of it, to those who asked for one
            await asyncio.to_thread(_announce, vid, c, me, here)
        await asyncio.to_thread(_mention, vid, c, m, me, here)   # FU-2277 - a seat named in it, told
    out = comms.message_shown(m, vid, u, me, here)
    return {"message": out, "said": None if new else comms.ALREADY}


@router.put("/{vsb_id}/channels/{channel_id}/messages/{message_id}")
def message_edit(vsb_id: str, channel_id: str, message_id: str, body: EditIn,
                 user: dict | None = Depends(get_current_user)):
    """The author edits; the earlier versions are kept for the channel's readers."""
    vid, u, me, here = _gate(vsb_id, user if isinstance(user, dict) else None)
    c = _channel(vid, channel_id, me, here)
    m = _run(comms.edit, vid, c, str(message_id)[:40], me, body.body)
    return {"message": comms.message_shown(m, vid, u, me, here)}


@router.post("/{vsb_id}/channels/{channel_id}/messages/{message_id}/remove")
def message_remove(vsb_id: str, channel_id: str, message_id: str, body: RemoveIn,
                   user: dict | None = Depends(get_current_user)):
    """The author, or the entity's owner, takes the message out of the current view, its number typed back."""
    vid, u, me, here = _gate(vsb_id, user if isinstance(user, dict) else None)
    c = _channel(vid, channel_id, me, here)
    m = _run(comms.remove, vid, c, str(message_id)[:40], me, here, body.confirm_seq)
    return {"message": comms.message_shown(m, vid, u, me, here)}


@router.get("/{vsb_id}/channels/{channel_id}/messages/{message_id}/versions")
def message_versions(vsb_id: str, channel_id: str, message_id: str, user: dict | None = Depends(get_current_user)):
    """Every version of a message, to the channel's readers (kept after a removal, until the author's erasure)."""
    vid, u, me, here = _gate(vsb_id, user if isinstance(user, dict) else None)
    c = _channel(vid, channel_id, me, here)
    return {"message_id": str(message_id)[:40], "versions": _run(comms.versions, vid, c, str(message_id)[:40])}


@router.post("/{vsb_id}/channels/{channel_id}/messages/{message_id}/ack")
def message_ack(vsb_id: str, channel_id: str, message_id: str, user: dict | None = Depends(get_current_user)):
    """A reader acknowledges a message whose author asked for it; only the author sees who did."""
    vid, u, me, here = _gate(vsb_id, user if isinstance(user, dict) else None)
    c = _channel(vid, channel_id, me, here)
    m = _run(comms.acknowledge, vid, c, str(message_id)[:40], me, here)
    return {"message": comms.message_shown(m, vid, u, me, here)}


@router.put("/{vsb_id}/channels/{channel_id}/read")
def channel_read_marker(vsb_id: str, channel_id: str, body: ReadIn, user: dict | None = Depends(get_current_user)):
    """The caller's own read marker (never shown to anyone else)."""
    vid, u, me, here = _gate(vsb_id, user if isinstance(user, dict) else None)
    c = _channel(vid, channel_id, me, here)
    return {"channel_id": c["channel_id"], "yours": _run(comms.mark_read, vid, c, me, int(body.seq))}


@router.get("/{vsb_id}/channels/{channel_id}/marks")
def channel_marks(vsb_id: str, channel_id: str, user: dict | None = Depends(get_current_user)):
    """The caller's own read and delivered markers, to the caller only."""
    vid, u, me, here = _gate(vsb_id, user if isinstance(user, dict) else None)
    c = _channel(vid, channel_id, me, here)
    return {"channel_id": c["channel_id"], "yours": _run(comms.marks_of, vid, c, me)}


@router.get("/{vsb_id}/messages/export")
def messages_export(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """Every message the caller wrote in this entity's channels, with its versions: their own words."""
    u = _caller(user if isinstance(user, dict) else None)
    _hold(u)
    vid = str(vsb_id)[:120]
    from agentic_core.org import membership
    try:
        mine = comms.export_mine(vid, str(u["user_id"])) if membership.entity_record(vid) is not None else []
    except comms.Refused as e:
        #  W2204 review 1 - a store that cannot be read is said (503) to an account the entity's stores already name;
        #  anyone else is answered as for an entity that names nothing (an empty export), never told it exists
        if e.status == 503 and not comms.known_here(vid, u):
            mine = []
        else:
            raise _refused(e)
    return {"messages": mine, "basis": "every message this account wrote in this entity's channels, with its versions"}


@router.get("/{vsb_id}/channels/stream")
async def channels_stream(vsb_id: str, user: dict | None = Depends(get_current_user),
                          token: Optional[str] = Depends(held_sign_in.bearer),
                          request: Request = None) -> StreamingResponse:
    """New messages of the caller's channels in this entity, as they are stored (Server-Sent Events, one process)."""
    vid, u, me, here = await asyncio.to_thread(_gate, vsb_id, user if isinstance(user, dict) else None)
    held = await asyncio.to_thread(held_sign_in.held, token if isinstance(token, str) else None, u)
    s = _Sub(vid, me, u, held)
    _STREAMS.append(s)

    def judged() -> Optional[str]:
        from agentic_core.auth import core as _core
        accounts = _core._load_users()
        accounts = accounts if isinstance(accounts, dict) else {}
        try:
            return _ended_why(s, comms.Here(vid, accounts), accounts, _register())
        except comms.Refused:
            return STORE_ENDED

    async def frames() -> AsyncIterator[str]:
        try:
            while s.ended is None:
                try:
                    raw = await asyncio.wait_for(s.queue.get(), timeout=_CHECK_S)
                except asyncio.TimeoutError:
                    why = await asyncio.to_thread(judged)
                    if why:
                        _end(s, why)
                        break
                    yield ": keep-alive\n\n"
                    continue
                if raw is None or s.ended is not None:
                    break
                if s.dropped:
                    s.dropped = False
                    yield "data: " + json.dumps({"event": "gap", "note": GAP}) + "\n\n"
                channel_id, seq, frame = raw
                yield f"data: {frame}\n\n"
                #  the connection took the frame (it asked for the next): only now is it delivered (review 2)
                await _taken(s, channel_id, seq)
            yield "data: " + json.dumps({"event": "access ended", "note": s.ended or ACCESS_ENDED}) + "\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            try:
                _STREAMS.remove(s)
            except ValueError:
                pass

    return agui_respond(request, frames(), route="/api/v1/org/{vsb_id}/channels/stream", user=user, feed=True)


#  ══ W2206 (merged round G17 (R09); P9.6) - AN AI IN A CHANNEL: A LABELLED DRAFTER THAT CHANGES NOTHING ═══════════════
#  agentic_core/org/ai_participant.py. The channels' gate first, then the channel's own readers. A member adds or
#  removes an AI role (shown as AI, never as a person, never a member); a reader asks it about named messages of THIS
#  channel; the draft comes back to the asker alone, labelled, with the ids it read and the call envelope; the asker
#  sends it into the channel by their own act (or discards it). The AI holds no tool and writes no consent, seat state,
#  approval, decision, acknowledgement or membership.
class AiRoleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role_key: str = Field(..., max_length=40)


class AiAskIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message_ids: List[str] = Field(..., min_length=1, max_length=20)
    task: str = Field(..., min_length=1, max_length=400)


def _ai(fn, *a, **kw):
    from agentic_core.org import ai_participant as aip
    try:
        return fn(*a, **kw)
    except aip.NotYours:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    except aip.Refused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)
    except comms.Refused as e:
        raise _refused(e)


@router.get("/{vsb_id}/channels/{channel_id}/ai")
def channel_ai(vsb_id: str, channel_id: str, user: dict | None = Depends(get_current_user)):
    """The channel's AI roles (AI, never people) and the caller's own drafts."""
    from agentic_core.org import ai_participant as aip
    vid, u, me, here = _gate(vsb_id, user if isinstance(user, dict) else None)
    c = _channel(vid, channel_id, me, here)
    return {"channel_id": c["channel_id"], "roles": [aip.role_shown(r) for r in _ai(aip.active, vid, c["channel_id"])],
            "your_drafts": _ai(aip.mine, vid, c["channel_id"], me), "label": aip.AI_LABEL,
            "role_keys": aip.ROLE_KEYS}


@router.post("/{vsb_id}/channels/{channel_id}/ai")
def channel_ai_add(vsb_id: str, channel_id: str, body: AiRoleIn, user: dict | None = Depends(get_current_user)):
    """A member adds an AI role to the channel."""
    from agentic_core.org import ai_participant as aip
    vid, u, me, here = _gate(vsb_id, user if isinstance(user, dict) else None)
    c = _channel(vid, channel_id, me, here)
    return aip.role_shown(_ai(aip.add_role, vid, c, me, body.role_key))


@router.post("/{vsb_id}/channels/{channel_id}/ai/{role_id}/remove")
def channel_ai_remove(vsb_id: str, channel_id: str, role_id: str, user: dict | None = Depends(get_current_user)):
    """Any reader of the channel removes an AI role in one act (kept as a record)."""
    from agentic_core.org import ai_participant as aip
    vid, u, me, here = _gate(vsb_id, user if isinstance(user, dict) else None)
    c = _channel(vid, channel_id, me, here)
    r = _ai(aip.remove_role, vid, c, me, str(role_id)[:20])
    return {"role_id": r["role_id"], "removed": True}


@router.post("/{vsb_id}/channels/{channel_id}/ai/ask")
async def channel_ai_ask(vsb_id: str, channel_id: str, body: AiAskIn, user: dict | None = Depends(get_current_user)):
    """The AI drafts from the named messages of this channel only: a draft for the asker, labelled."""
    from agentic_core.org import ai_participant as aip
    vid, u, me, here = await asyncio.to_thread(_gate, vsb_id, user if isinstance(user, dict) else None)
    c = await asyncio.to_thread(_channel, vid, channel_id, me, here)
    try:
        d = await aip.ask(vid, c, me, here, [str(x)[:40] for x in body.message_ids], body.task)
    except aip.NotYours:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    except aip.Refused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)
    except comms.Refused as e:
        raise _refused(e)
    return aip.draft_shown(d)


@router.post("/{vsb_id}/channels/{channel_id}/ai/drafts/{draft_id}/send")
async def channel_ai_send(vsb_id: str, channel_id: str, draft_id: str, user: dict | None = Depends(get_current_user)):
    """The asker sends their draft into the channel by their own act: one message, authored by the AI, labelled; handed
    to the open streams of the channel's readers as any message is."""
    from agentic_core.org import ai_participant as aip
    from agentic_core.org.meetings import is_ai
    vid, u, me, here = await asyncio.to_thread(_gate, vsb_id, user if isinstance(user, dict) else None)
    c = await asyncio.to_thread(_channel, vid, channel_id, me, here)
    if is_ai(u):                                        # review 1 (G17) - a draft is sent by a person's own act only
        raise HTTPException(status_code=403, detail=aip.AI_NEVER_SENDS)
    m = await asyncio.to_thread(_ai, aip.send, vid, c, me, here, str(draft_id)[:20])
    try:
        batch_here, accounts, table = await asyncio.to_thread(_batch, vid)
    except comms.Refused:
        for s in [s for s in list(_STREAMS) if s.vsb_id == vid]:
            _end(s, STORE_ENDED)
    else:
        await _deliver(vid, c, m, batch_here, accounts, table)
    return {"message": comms.message_shown(m, vid, u, me, here)}


@router.post("/{vsb_id}/channels/{channel_id}/ai/drafts/{draft_id}/discard")
def channel_ai_discard(vsb_id: str, channel_id: str, draft_id: str, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import ai_participant as aip
    vid, u, me, here = _gate(vsb_id, user if isinstance(user, dict) else None)
    c = _channel(vid, channel_id, me, here)
    return aip.draft_shown(_ai(aip.discard, vid, c, me, str(draft_id)[:20]))


# ── G42 (W3331, AP-32, P17.31; FU-2734) - TWO ENTITIES' OWN CHANNEL: THE GATE BEFORE THE A2A CARRIER ────────────────────
#  agentic_core/org/comms.py between_post / between_read carry it (the entity lane, the agreement, QEP never crosses).
#  The gate is here, with the other channels' gates: sign-in on (nothing is kept with it off), never a child's account,
#  and the hold H67 open for this account.
#  G82 (FU-2987; P9.4 clause 6) - SERVED: GET and POST /api/v1/org/{vsb_id}/between/{other}, in _gate's order with H67
#  in H44's place (sign-in off 423, nobody 401, a child 403, not a member of vsb_id now NOT_FOUND, the hold 423), and
#  then the other id: unless an agreement in force between the two names a2a.message, whatever the id is (another
#  entity's, one that names nothing, the caller's own, or no id at all) it is answered NOT_FOUND, one same answer, before
#  the body is looked at. Only then the carrier, whose refusals (the lane's switch off, QEP content) are said as they are.
BETWEEN_HELD = ("Held: two entities' own channel is built and held (hold H67) until the Owner's dated release; it "
                "is not open to this account. Nothing was read or written.")
BETWEEN_SIGNED_OUT = "Sign-in is off, so nothing is kept here. Nothing was read or written."


def between_gate(user: Any) -> None:
    """Refused (comms.Refused: 423 or 403) unless sign-in is on, the account is no child's, and H67 opens for it."""
    from agentic_core import holds
    from agentic_core.auth import core
    if not core.auth_enabled():
        raise comms.Refused(423, BETWEEN_SIGNED_OUT)
    if not isinstance(user, dict) or core.is_child_account(user):
        raise comms.Refused(403, CHILD_NEVER)
    if not holds.is_open("H67", user):
        raise comms.Refused(423, BETWEEN_HELD)


def between_post(src: str, dst: str, user: Any, body: Any, key: Any, data_class: str = "person_entered"):
    """The gate, then org/comms.py between_post: (the message as its author sees it, is_new)."""
    between_gate(user)
    return comms.between_post(src, dst, user, body, key, data_class)


def between_read(vsb_id: str, other: str, user: Any, since_seq: int = 0, limit: int = comms.PAGE_DEFAULT):
    """The gate, then org/comms.py between_read: the pair channel's messages after since_seq, oldest first."""
    between_gate(user)
    return comms.between_read(vsb_id, other, user, since_seq, limit)


def between_remove(src: str, dst: str, user: Any, message_id: Any, confirm_seq: Any):
    """The gate, then org/comms.py between_remove: the author's own message out of the pair's channel."""
    between_gate(user)
    return comms.between_remove(src, dst, user, message_id, confirm_seq)


def _hold_between(u: Dict[str, Any]) -> None:
    try:
        between_gate(u)
    except comms.Refused as e:
        raise _refused(e)


def _pair(vsb_id: str, other: str, user) -> tuple:
    """(entity id, the other entity's id, caller) once this member may use the pair's channel; else the refusal."""
    from agentic_core.mcp import federation
    vid, u, _me, _here = _gate(vsb_id, user if isinstance(user, dict) else None, hold=_hold_between)
    oid = str(other)[:120]
    if federation.message_allows(vid, oid) is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return vid, oid, u


@router.get("/{vsb_id}/between/{other}")
def between_messages(vsb_id: str, other: str, since_seq: int = Query(0, ge=0),
                     limit: int = Query(comms.PAGE_DEFAULT, ge=1, le=comms.PAGE_MAX),
                     user: dict | None = Depends(get_current_user)):
    """The channel this entity shares with another, oldest first, each message fenced as material (see above)."""
    vid, oid, u = _pair(vsb_id, other, user)
    got = _run(between_read, vid, oid, u, int(since_seq), int(limit))
    return {"vsb_id": vid, "other": oid, "messages": got, "more": len(got) == int(limit),
            "fence": comms.BETWEEN_FENCE, "not_encrypted": comms.NOT_ENCRYPTED,
            "repaired": comms.between_repaired(vid, oid)}


@router.post("/{vsb_id}/between/{other}")
def between_message(vsb_id: str, other: str, body: BetweenIn, user: dict | None = Depends(get_current_user)):
    """A member's message into the channel this entity shares with another (see above)."""
    vid, oid, u = _pair(vsb_id, other, user)
    m, new = _run(between_post, vid, oid, u, body.body, body.idempotency_key)
    return {"message": m, "said": None if new else comms.ALREADY}


@router.post("/{vsb_id}/between/{other}/{message_id}/remove")
def between_message_remove(vsb_id: str, other: str, message_id: str, body: RemoveIn,
                           user: dict | None = Depends(get_current_user)):
    """FU-3068 - the author takes their own message out of the channel two entities share, its number typed back; anyone
    else's message, and an id that names none, is NOT_FOUND."""
    vid, oid, u = _pair(vsb_id, other, user)
    return {"message": _run(between_remove, vid, oid, u, str(message_id)[:40], body.confirm_seq)}


def between_repair(src: str, dst: str, user: Any, confirm_last: Optional[int]):
    """The gate, then org/comms.py between_repair: (what it took, the others who have written in it)."""
    between_gate(user)
    return comms.between_repair(src, dst, user, confirm_last)


@router.post("/{vsb_id}/between/{other}/repair")
def between_channel_repair(vsb_id: str, other: str, body: RepairIn, user: dict | None = Depends(get_current_user)):
    """G164 (FU-3068; the Owner's ruling of 26 Dec 2026, "Yes, only people in it") - the channel two entities share, its
    record lost, written again from the messages present by a member of either who has written in it, the last number
    typed back (409 says it until then); 403 for a member who has written nothing. The others who wrote in it are told."""
    vid, oid, u = _pair(vsb_id, other, user)
    _in_person(u)
    took, others = _run(between_repair, vid, oid, u, body.confirm_last)
    for mine, its in ((vid, oid), (oid, vid)):
        try:
            here = comms.Here(mine)
        except comms.Refused:                           # its members cannot be read: they read it on the channel itself
            continue
        _tell_repaired(mine, f"shared with {its}", others & here.ids, here)
    return {"vsb_id": vid, "other": oid, "repaired": True, "took": took, "told": TOLD}


class BetweenAsk(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation: str = Field(..., max_length=40)


@router.post("/{vsb_id}/between/{other}/ask")
def between_ask(vsb_id: str, other: str, body: BetweenAsk, user: dict | None = Depends(get_current_user)):
    """G44a (P17.35 workflow C): a member asks another entity for one S0 read ("entity.overview" or "entity.cascades")
    as an A2A task, in this instance only (interop/a2a/entities.py send, through the one admission order's entity lane).
    Gated as the pair's channel is (_gate, H67); unless an agreement in force names exactly this asker, this provider
    and this operation, the other id is answered NOT_FOUND whatever it is. A refusal past that is said as it is."""
    from agentic_core.interop.a2a import entities
    from agentic_core.mcp import federation
    vid, u, _me, _here = _gate(vsb_id, user if isinstance(user, dict) else None, hold=_hold_between)
    oid = str(other)[:120]
    if federation.standing(vid, oid, body.operation) is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    task = entities.send(vid, oid, body.operation, principal=u)
    if task["status"]["state"] != "TASK_STATE_COMPLETED":
        raise HTTPException(status_code=409, detail=task["status"]["message"]["parts"][0]["text"][:400])
    return {"vsb_id": vid, "other": oid, "task": task}
