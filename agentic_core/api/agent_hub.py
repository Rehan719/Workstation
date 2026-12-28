"""
Agent Collaboration Hub (ACH) — agentic_core/api/agent_hub.py
==============================================================

A file-backed message bus with a real SSE stream (in-process fan-out), an agent
registry, and a work-order letterbox ("handoffs").

W443 truth pass — what this IS and IS NOT:
  • The transport is real: messages persist to disk and fan out to connected SSE
    clients (at-most-once, single-process scope — a slow client's queue drops
    events, and a second uvicorn worker would not see this worker's posts).
  • The bus is honest about occupancy: no platform module consumes hub messages
    today. Posting returns how many live subscribers actually received the
    message; a handoff is recorded as a WORK-ORDER RECORD, not an execution —
    no executor is subscribed, and nothing runs handoffs automatically.
  • Security (W443): every op requires an authenticated user when AUTH is
    enabled; every value used in a filename is validated against a strict id
    rule (no separators of either kind); the acting principal is stamped
    server-side into every stored record — a caller-supplied sender name is a
    LABEL, never an identity.
  • Whose records (W1694, FU-1994 part 1): with sign-in on, a person reads, is
    streamed and moves only their own hub records (a message's posted_by, a
    registration's registered_by, a work-order's filed_by) and an administrator
    every one, by the platform's rule (user_can_access, through _may_read); a
    record made with sign-in off ('local') is an administrator's. With sign-in
    off (one person) every record is theirs, as before. PLATFORM_WIDE names what
    every account reads alike, and why.
  • Per account, with sign-in on (W1703: FU-2016, FU-2017, FU-2018, FU-2021):
    the retention sweep keeps each owner's newest records, so one person's posts
    never remove another person's (_sweep_store); a stream ends, saying why, when
    the sign-in it was opened with ends (agentic_core/auth/held_sign_in.py); a
    post tells a person how many of their own streams received it, and an agent
    id is held per account, so neither answer says another account is there; a
    person's listing reads their own files only (_OwnerIndex), off the event loop.
    With sign-in off every answer is as before.

Stores (all under data_path, the platform store conventions):
    agent_messages/{timestamp}_{sender_id}.json
    agent_registry/{agent_id}.json                (sign-in off, and before W1703)
    agent_registry/{agent_id}@{account key}.json  (W1703: an account's own, sign-in on)
        a registration carries its registrant's account id (W3101: owner_account_id, from auth/owner_ids.py) and is
        removed by being RETIRED in place (retired_at, retired_by): the record is kept, never deleted
    handoffs/{timestamp}_{from_agent}.json
    agent_hub_retention.json, beside them         (W1703: what each sweep removed, per owner)
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import threading
import uuid
from pathlib import Path
from typing import Any, AsyncIterator, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from agentic_core.interop.agui.adapter import respond as agui_respond   # W3313 (G21): the one adapter call
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from agentic_core.auth import held_sign_in
from agentic_core.auth.core import auth_enabled, get_current_user, user_can_access
from agentic_core.config import StoreUnavailable, atomic_write_json, data_path, read_json_strict, store_lock
from agentic_core.organism.biobus import biobus

_MSG_DIR = Path((os.getenv("ACH_MESSAGES_DIR") or str(data_path("agent_messages"))))
_REG_DIR = Path((os.getenv("ACH_REGISTRY_DIR") or str(data_path("agent_registry"))))
_HANDOFF_DIR = Path((os.getenv("ACH_HANDOFFS_DIR") or str(data_path("handoffs"))))

for _d in (_MSG_DIR, _REG_DIR, _HANDOFF_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# Retention: message files accumulate one per post; the sweep keeps the newest N so an
# unattended deployment cannot grow without bound (checked every _SWEEP_EVERY posts).
#  W1703 (FU-2016) - THE RULE: EACH OWNER'S NEWEST N RECORDS ARE KEPT, never the store's newest N. A record's owner is the
#  principal the server stamped on it (a message's posted_by, a work-order's filed_by), and each owner's records are
#  counted on their own: each account's, an administrator's as theirs; the records made with sign-in off (stamped
#  'local', or on no one) as one owner's; and the files the hub cannot read, which cannot be told whose they are, as
#  another's. So no account's writes, however many, remove another owner's records; a sweep removes only what is past
#  an owner's own N. What it removes is recorded per owner beside the stores (_RETENTION_FILE) and said in that owner's
#  work-order listing (its retention key), and to an administrator for every owner.
_MAX_MESSAGE_FILES = 5000
_MAX_HANDOFF_FILES = 2000
_SWEEP_EVERY = 100
_post_counter = 0
_RETENTION_FILE = "agent_hub_retention.json"

# ── In-process fan-out bus ────────────────────────────────────────────────────
_SSE_CLIENTS: list[asyncio.Queue] = []
#  W1703 (FU-2017) - how often, at most, an open stream that is sent nothing has the sign-in it was opened with judged
#  again (its heartbeat): a stream whose sign-in ended is ended at its next event or at its next tick, whichever first
_STREAM_CHECK_S = 15.0


async def _broadcast(payload: dict, owner: str | None) -> list:
    """Push a dict to every connected SSE queue whose subscriber may read it; returns the
    subscribers that actually received it (their accounts as they stand now; None with sign-in
    off), one per stream. A full (slow) client's queue is marked dropped — the
    client gets a one-time 'gap' event on its next drain instead of silently missing history.
    W1694 - `owner` is the owner of the hub record the event carries (_hub_owner), and each
    queue holds who subscribed (hub_reader): a subscriber is sent the event only when it may
    read that record (_may_read), so a second person's stream carries none of the first
    person's messages, registrations or work-orders. With sign-in off, every subscriber.
    W1703 - what a poster is told of these is _told (FU-2018); the motor signal counts them all."""
    serialised = json.dumps(payload, default=str)
    reached: list = []
    #  W1694 review 1 - each subscriber is judged by its account as the accounts store holds it at this event, never by
    #  the copy taken when it subscribed: a stream whose account was removed, revoked or had every sign-in ended since
    #  is ended (_reader_now, _end_stream), and an account whose role changed is judged by its role now
    #  W1703 (FU-2017) - and first by the sign-in it was opened with (_stream_now): an access token past its expiry, a
    #  sign-in ended (a replayed refresh token ends its chain) and a revoked API key end it, saying which
    accounts = _accounts_now() if (_SSE_CLIENTS and auth_enabled()) else {}
    for q in list(_SSE_CLIENTS):
        reader = getattr(q, "hub_reader", None)
        if auth_enabled():
            reader, why = _stream_now(q, accounts)
            if reader is None:
                _end_stream(q, why)
                continue
        if not _may_read(reader, owner):
            continue
        try:
            q.put_nowait(serialised)
            reached.append(reader)
        except asyncio.QueueFull:
            setattr(q, "dropped_events", True)
    return reached


def _told(reached: list, user) -> int:
    """W1703 (FU-2018) - how many of the streams a post reached its poster is told of. With sign-in off, every one (one
    person). With it on, an administrator is told every stream that received it (an administrator reads every record),
    and a person only their own: the streams their account opened. Another account's stream, an administrator's among
    them, is never counted to a person, so the count tells no one that anyone else is subscribed now."""
    if _may_read(user, None):
        return len(reached)
    return sum(1 for r in reached if isinstance(r, dict) and isinstance(user, dict)
               and r.get("username") == user.get("username") and r.get("user_id") == user.get("user_id"))


#  W1752 (FU-2038) - WHOSE A LISTING IS, SAID. With sign-in on, a person is listed their own records of the hub only
#  (W1694), and the hub panel said an empty list of theirs as nothing being there ("no messages", "no work-orders
#  filed", "none registered") over a hub that may hold other accounts' records. Each listing now says whose it is, in
#  these words, and the page says an empty list in them; with sign-in off nothing is added.
HUB_LISTED_YOURS = ("your own {what} only: other accounts' {what} are not shown to you, so an empty list says that you "
                    "have none, not that the hub holds none")
HUB_LISTED_ALL = "every account's {what}: an administrator reads every record"


def _listed_basis(user, what: str) -> dict:
    """W1752 - {"<what>_basis": sentence} with sign-in on, saying whose the listing of `what` is; {} with it off."""
    if not auth_enabled():
        return {}
    said = HUB_LISTED_ALL if _may_read(user, None) else HUB_LISTED_YOURS
    return {f"{what.replace(' ', '_').replace('-', '_')}_basis": said.format(what=what)}


def _told_basis(user) -> dict:
    """W1703 (FU-2018) - with sign-in on, the answer says whose streams the count is: nothing is added with it off."""
    if not auth_enabled():
        return {}
    return {"delivered_basis": ("every open stream that received it, any account's: an administrator reads every record"
                                if _may_read(user, None) else
                                "the streams your own account opened that received it; another account's stream is "
                                "never counted to you, so this says nothing about who else is subscribed")}


# ── Identity / filename safety (W443) ─────────────────────────────────────────
# Every value that becomes part of a filename MUST pass this rule: 1-64 chars of
# [A-Za-z0-9_.-], no leading dot. This excludes both separator kinds ('/' and '\\')
# and relative-path tokens, so an id can never address a path outside its store.
_ID_RE = re.compile(r"(?!\.)[A-Za-z0-9_.\-]{1,64}$")


def _safe_id(value: str, field: str) -> str:
    if not isinstance(value, str) or not _ID_RE.fullmatch(value):
        raise HTTPException(status_code=422, detail=(
            f"{field} must be 1-64 characters of letters, digits, '_', '-' or '.' "
            "(no leading dot, no path separators)."))
    return value


def _owner_for_access(record: dict) -> str | None:
    """W443 refuter catch: records stamped 'local' (created while auth was OFF) must map to the
    platform's legacy-record convention — admin-only under auth — not to a claimable username
    literally called 'local'."""
    return _hub_owner(record.get("registered_by"))


def _hub_owner(name) -> str | None:
    """W1694 - the owner of a hub record from the principal the server stamped on it (a message's posted_by, a
    registration's registered_by, a work-order's filed_by): a record stamped 'local' (made with sign-in off) or naming no
    one is the platform's legacy record, an administrator's under sign-in, never a claimable username."""
    return None if name in (None, "", "local") else str(name)


def _may_read(user, owner: str | None, made_at=None) -> bool:
    """W1694 (FU-1994 part 1) - may this caller read, be streamed or move a hub record whose owner is `owner`? The
    platform's rule, user_can_access: with sign-in off every record is the one person's; with it on an administrator
    reads every record and a person their own. Under sign-in a caller with no account reads none (every hub op asks for
    one, _require_hub_user).
    Review 2 of W2707 - a KEPT record's stamp is a name, so it is read with the time the record was made (made_at: its
    own stated time, or its file's last write) by auth/owner_ids.py's rule: an account given a name removed before the
    names' history was kept (W1711), made after the record, is not its owner. An event sent now (made_at None) is the
    name's holder's now, as before."""
    if not auth_enabled():
        return True
    if not (isinstance(user, dict) and user_can_access(user, owner)):
        return False
    if made_at is None or owner is None:
        return True
    if isinstance(made_at, int) and not isinstance(made_at, bool) and made_at > 10 ** 14:
        made_at = made_at / 1e9                     # the index keeps a file's last write in nanoseconds
    from agentic_core.auth import owner_ids as _oi
    return _oi.may_name(user, owner, made_at)


#  W3101 (FN3) - WHO MAY DEREGISTER AN AGENT IS DECIDED BY THE ACCOUNT ID, NEVER THE NAME. The removal compared the
#  record's registered_by with the caller's name (user_can_access over a name, no time) and then unlinked the file, so
#  an account given a name removed before the names' history was kept (W1711) could remove the earlier person's agent
#  wherever a route handed it that file. The rule is now auth/owner_ids.py's (W2703, W2707): a registration bound to
#  its registrant's account id (owner_account_id, stamped at registration) is that account's; one made before W3101 is
#  read by the migration's rule over its registered_by and the time it states (registered_at; else its file's last
#  write), never the time of the request. An administrator reaches every one; a record stamped 'local' is an
#  administrator's. Removal RETIRES the record in place (retired_at, retired_by), as the platform retires a specialist
#  (entity_specialists.retire): nothing is deleted.
def _registrant_may(user, rec, path=None) -> bool:
    """W3101 - may this caller remove (retire) this registration: its registrant's account, by the account id, or an
    administrator. With sign-in off, the one person's install: every registration is theirs."""
    if not auth_enabled():
        return True
    if not isinstance(rec, dict) or not isinstance(user, dict):    # review 1 - no person on the call reaches none
        return False
    from agentic_core.auth import owner_ids as _oi
    probe = {"owner_id": _owner_for_access(rec), "registered_at": rec.get("registered_at"), **_oi.carried_keys(rec)}
    return _oi.may_reach(user, probe, path=path)


def _retired(rec) -> bool:
    """W3101 - a registration removed by its registrant or an administrator: kept, marked retired, listed to no one,
    answered as no registration, and opened again by its own account's next registration of the id."""
    return isinstance(rec, dict) and bool(rec.get("retired_at"))


#  W1694 review 1 - A STREAM IS READ BY THE ACCOUNT THAT OPENED IT, AS THAT ACCOUNT STANDS. The queue keeps who
#  subscribed, and the account can change while the stream is open; W1672's one-step revoke refuses every token the
#  account held, and a stream opened before it was still sent events.
_STREAM_ENDED = object()            # put on a subscriber's queue to end its stream
_ENDED_FRAME = ('data: {"event": "ended", "note": "the account that opened this stream was removed, its access was '
                'revoked or its sign-ins were ended since, so the stream has ended; sign in again to subscribe"}\n\n')


def _accounts_now() -> dict:
    """W1694 review 1 - the accounts store as it is now, read once per event (an unreadable store reads as none, so
    every stream is ended rather than judged by an old copy)."""
    from agentic_core.auth import core as _core
    accounts = _core._load_users()
    return accounts if isinstance(accounts, dict) else {}


def _reader_now(reader, accounts: dict):
    """W1694 review 1 - the account that opened a stream, as the accounts store holds it now, or None when it is no
    longer that account as it was: removed, or another account under its name; its access revoked; or every sign-in
    it held ended since (a password change, or the revoke). A stream is judged by the account's role now."""
    from agentic_core.auth import core as _core
    if not isinstance(reader, dict) or not isinstance(accounts, dict):
        return None
    now = accounts.get(reader.get("username"))
    if not isinstance(now, dict) or now.get("user_id") != reader.get("user_id"):
        return None                 # removed, or another account under its name
    if _core.access_revoked(now) or _core._token_gen(now) != _core._token_gen(reader):
        return None                 # its access revoked, or every sign-in it held ended since it subscribed
    return now


def _stream_now(q, accounts: dict):
    """W1703 (FU-2017) - (the account a stream reads as now, None) while it may go on, or (None, why it ended). The
    sign-in it was opened with is judged first (held_sign_in.ended: a token's expiry, its chain and generation, a key's
    revocation), then its account as it stands (_reader_now, W1694). A stream opened by an in-process call that passed
    no credential holds none, and is judged by its account alone, as W1694 built it; the route always passes one.
    W1703 review 1 - and by what the floor gives its account now: an account that became a reviewer's since is refused
    this route by get_current_user (W1672's list, read from core), so its open stream ends too, in core's words."""
    why = held_sign_in.ended(getattr(q, "hub_sign_in", None), accounts)
    if why:
        return None, f"The stream has ended. {why}"
    reader = _reader_now(getattr(q, "hub_reader", None), accounts)
    refused = _refused_to_a_reviewer(reader)
    if refused:
        return None, f"The stream has ended. {refused}"
    return reader, None


def _refused_to_a_reviewer(reader) -> str | None:
    """W1703 review 1 - core's sentence when the floor refuses a reviewer's account the stream (W1672's
    _REVIEWER_REFUSED_AT), else None. An account whose role became the reviewer's after it subscribed was still fed."""
    from agentic_core.auth import core as _core
    what = _core._REVIEWER_REFUSED_AT.get(("GET", "/api/v1/hub/stream"))
    return _core.REVIEWER_REFUSAL.format(what=what) if what and _core.is_reviewer(reader) else None


def _ended_frame(q) -> str:
    """W1703 (FU-2017) - the frame a stream closes with, saying why: the sign-in's own sentence when that is what ended,
    W1694's sentence when the account is not as it was."""
    why = getattr(q, "hub_ended_why", None)
    if not why:
        return _ENDED_FRAME
    return "data: " + json.dumps({"event": "ended", "note": why}) + "\n\n"


def _end_stream(q, why: str | None = None) -> None:
    """W1694 review 1 - a stream whose account is not as it was is taken off the bus and told that it ended. W1703 -
    and one whose sign-in ended, told why (`why`, sent as the ended frame's note)."""
    try:
        _SSE_CLIENTS.remove(q)
    except ValueError:
        pass
    if why and not getattr(q, "hub_ended", False):
        setattr(q, "hub_ended_why", why)
    setattr(q, "hub_ended", True)
    try:
        q.put_nowait(_STREAM_ENDED)
    except asyncio.QueueFull:
        pass                        # its generator reads hub_ended at its next read or heartbeat


#  W1703 review 1 - the answer to an account under the name the hub writes on the records made with sign-in off
SIGN_IN_OFF_NAME_REFUSED = ("An account named 'local' cannot use the agent hub: 'local' is the name the hub writes on "
                            "the records made while sign-in was off, which are an administrator's, so this account's "
                            "records could not be told from those. Nothing was read or written.")


def _require_hub_user(user: dict | None, action: str) -> str:
    """W443 — the hub is the channel where instructions for the platform's agents
    travel; under auth every op requires an authenticated principal. Single-user
    mode (auth off) has no tenant boundary and acts as 'local'.
    W1703 review 1 - with sign-in on, an account named 'local' (no rule refuses the name at sign-up) is refused every
    hub op, whatever its role: its records would be stamped as the ones made with sign-in off are, read as an
    administrator's, and counted with them by the retention sweep, so its posts would remove them (_sweep_store)."""
    if not auth_enabled():
        return "local"
    if not isinstance(user, dict) or not user.get("username"):
        raise HTTPException(status_code=401, detail=f"Authentication required to {action} on the agent hub.")
    if _hub_owner(user["username"]) is None:
        raise HTTPException(status_code=403, detail=SIGN_IN_OFF_NAME_REFUSED)
    return str(user["username"])


# ── Pydantic models ───────────────────────────────────────────────────────────

SenderRole = Literal["STRATEGY", "ENGINEERING", "CEO", "USER", "DOMAIN_EXPERT"]
Channel = Literal["general", "engineering", "qep", "enterprise", "governance"]


class MessageMetadata(BaseModel):
    """Optional contextual tags attached to a message."""
    project_id: Optional[str] = None
    task: Optional[str] = Field(default=None, max_length=200)
    action: Optional[str] = Field(default=None, max_length=100)

    model_config = {"extra": "allow"}  # forward-compat: extra keys are kept


class HubMessage(BaseModel):
    """Full message record — stored to disk and streamed to clients.

    W443: the old `read_by` field advertised per-agent read tracking that no code
    ever wrote (always []) — deleted until an acknowledgement op exists.
    `posted_by` is the server-stamped principal; `sender_id` is a caller label."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str = Field(default_factory=lambda: _iso_now())
    sender_id: str
    sender_role: SenderRole
    posted_by: str = "local"
    channel: Channel = "general"
    content: str
    reply_to: Optional[str] = None
    metadata: MessageMetadata = Field(default_factory=MessageMetadata)


class PostMessageRequest(BaseModel):
    sender_id: str = Field(max_length=64)
    sender_role: SenderRole
    content: str = Field(min_length=1, max_length=16000)
    channel: Channel = "general"
    reply_to: Optional[str] = Field(default=None, max_length=64)
    metadata: Optional[MessageMetadata] = None


class AgentRecord(BaseModel):
    agent_id: str
    role: SenderRole
    capability_tags: list[str] = Field(default_factory=list)
    registered_by: str = "local"
    registered_at: str = Field(default_factory=lambda: _iso_now())
    last_active: str = Field(default_factory=lambda: _iso_now())


class RegisterAgentRequest(BaseModel):
    agent_id: str = Field(max_length=64)
    role: SenderRole
    capability_tags: list[str] = Field(default_factory=list, max_length=50)


class HandoffRequest(BaseModel):
    """Body for POST /hub/claude-code-handoff — a structured work-order RECORD.

    W443: the old docstring claimed 'Claude Code should execute' these and that an
    'SSE listener is notified' — no such executor or listener exists anywhere in
    the platform. A handoff is a record a human or agent may later pick up via
    GET /hub/handoffs; its status moves only when someone calls the status op."""
    from_agent: str = Field(max_length=64)
    to_agent: str = Field(default="claude-code", max_length=64)
    project_id: Optional[str] = Field(default=None, max_length=100)
    task_title: str = Field(min_length=1, max_length=200)
    task_description: str = Field(min_length=1, max_length=20000)
    acceptance_criteria: list[str] = Field(default_factory=list, max_length=50)
    priority: Literal["low", "normal", "high", "critical"] = "normal"
    related_files: list[str] = Field(default_factory=list, max_length=50)
    metadata: Optional[dict] = None


class HandoffStatusRequest(BaseModel):
    status: Literal["in_progress", "done"]
    note: str = Field(default="", max_length=2000)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _iso_now() -> str:
    import datetime
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _msg_path(timestamp_str: str, sender_id: str) -> Path:
    safe_ts = timestamp_str.replace(":", "-").replace(".", "-")
    return _MSG_DIR / f"{safe_ts}_{sender_id}.json"


class _OwnerIndex:
    """W1703 (FU-2021, FU-2016) - WHOSE EACH FILE IN A HUB STORE IS, kept in this process's memory beside the store. A
    record's owner is the principal the server stamped on it when it was written (a message's posted_by, a work-order's
    filed_by) and its channel is set when it is written; no op changes either. So a file is read once to learn them,
    and again only when its size, its modification time or its inode is not what was read (a work-order's status move
    rewrites the file whole, a new inode). Every listing and every sweep reads the directory's entries (names and stat,
    no file's words) and the files new or changed since, so a person's listing reads their own files and no other
    person's, and the sweep counts each owner's files without reading the store. With several workers each keeps its
    own index of the same files; what it holds is the files' own unchanging stamps, so each answers alike."""

    def __init__(self, field: str):
        self.field = field
        self._lock = threading.Lock()
        self._seen: dict = {}            # str(directory) -> {file name: (signature, readable, stamp, channel)}
        self.reads = 0                   # files read to learn their owner, since the process started

    def files(self, directory: Path) -> list:
        """(modification time in ns, file name, size, inode) of each .json file in the store, newest first - a tie in
        time broken by the name, which begins with the time the record was written - read from the directory alone; a
        file gone between the listing and its stat is left out."""
        out = []
        try:
            with os.scandir(directory) as it:
                for e in it:
                    name = e.name
                    if not name.endswith(".json"):
                        continue
                    try:
                        if not e.is_file():
                            continue
                        st = e.stat()
                    except OSError:
                        continue
                    out.append((st.st_mtime_ns, name, st.st_size, st.st_ino))
        except OSError:
            return []
        out.sort(reverse=True)
        return out

    def entries(self, directory: Path) -> list:
        """(file name, modification time in ns, readable, the owner's stamp, the channel) of each .json file, newest
        first: a file is read only when it is new to the index or changed since it was read."""
        listed = self.files(directory)
        key = str(directory)
        out = []
        with self._lock:
            known = self._seen.get(key, {})
            now: dict = {}
            for mtime, name, size, ino in listed:
                sig = (mtime, size, ino)
                held = known.get(name)
                if held is None or held[0] != sig:
                    held = (sig, *self._learn(directory / name))
                now[name] = held
                out.append((name, mtime, held[1], held[2], held[3]))
            self._seen[key] = now          # a file no longer in the store is no longer held
        return out

    def _learn(self, path: Path) -> tuple:
        self.reads += 1
        try:
            rec = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            return False, None, None
        if not isinstance(rec, dict):
            return False, None, None
        return True, rec.get(self.field, "local"), rec.get("channel")


_MESSAGES_INDEX = _OwnerIndex("posted_by")
_HANDOFFS_INDEX = _OwnerIndex("filed_by")


def _load_all_messages(channel: Optional[str] = None, limit: int = 100, user: dict | None = None) -> list[dict]:
    """Load messages from disk, newest-first, with optional channel filter. W1694 - only the messages `user` may read
    (_may_read on the server-stamped posted_by), so the limit counts the caller's own.
    W1703 (FU-2021) - a caller who reads every record (sign-in off, or an administrator) reads the store newest first
    until the limit, as before; a person's own messages are found in _MESSAGES_INDEX, which knows each file's owner and
    channel, and only theirs are read (each read again here, so a file changed since it was indexed is judged as it
    is). list_messages runs this off the event loop."""
    results: list[dict] = []
    if _may_read(user, None):
        from agentic_core.auth import owner_ids as _oi2644
        _m2644: dict = {}
        for _mtime, name, _size, _ino in _MESSAGES_INDEX.files(_MSG_DIR):
            if len(results) >= limit:
                break
            try:
                data = json.loads((_MSG_DIR / name).read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue  # corrupt or partially written file — skip
            if not isinstance(data, dict) or (channel and data.get("channel") != channel):
                continue
            if not _oi2644.listed(user, data, _m2644):
                continue      # review 2 of G08 (FU-2644) - a customer business's message, without a current grant
            results.append(data)
        return results
    for name, _mtime, readable, stamp, ch in _MESSAGES_INDEX.entries(_MSG_DIR):
        if len(results) >= limit:
            break
        if not readable or (channel and ch != channel) or not _may_read(user, _hub_owner(stamp), _mtime):
            continue          # W1694 - another person's message is not listed (W1703 - and not read; W2707 r2 - by id)
        try:
            data = json.loads((_MSG_DIR / name).read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if not isinstance(data, dict) or (channel and data.get("channel") != channel) \
                or not _may_read(user, _hub_owner(data.get("posted_by", "local")), data.get("timestamp") or _mtime):
            continue
        results.append(data)
    return results


def _load_all_agents() -> list[dict]:
    records: list[dict] = []
    for f in _REG_DIR.glob("*.json"):
        try:
            records.append(json.loads(f.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, OSError):
            continue
    return records


def _owner_group(readable: bool, stamp) -> tuple:
    """W1703 (FU-2016) - whose a record is, for retention: an account's own, the records made with sign-in off (one
    owner), or the files that cannot be read (another)."""
    if not readable:
        return ("unreadable",)
    owner = _hub_owner(stamp)
    return ("made_with_sign_in_off",) if owner is None else ("account", owner)


def _sweep_store(directory: Path, keep: int, index: _OwnerIndex) -> dict:
    """Keep the newest `keep` files in a hub store (unbounded growth guard). W443 refuter
    catch: the sweep originally covered messages only and its counter advanced only on plain
    posts — registrations and handoffs also write files and now advance it too, and the
    handoff letterbox has its own cap.
    W1703 (FU-2016) - the newest `keep` OF EACH OWNER, by the rule set out above _MAX_MESSAGE_FILES: each file is
    counted with its owner's (the index knows whose it is) and only what is past an owner's own `keep` is removed.
    Answers how many of each owner's files it removed.
    W1703 review 1 - only the files this sweep removed are counted: one already gone (another worker's sweep, or an
    overlapping one in this process, removed it first) is not counted twice."""
    groups: dict = {}
    for name, _mtime, readable, stamp, _ch in index.entries(directory):       # newest first
        groups.setdefault(_owner_group(readable, stamp), []).append(name)
    removed: dict = {}
    for group, names in groups.items():
        for old in names[keep:]:
            try:
                (directory / old).unlink()
            except OSError:                                  # FileNotFoundError among them: not removed by this sweep
                continue
            removed[group] = removed.get(group, 0) + 1
    return removed


def _retention_path() -> Path:
    return _MSG_DIR.parent / _RETENTION_FILE


def _count(v) -> int:
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else 0


def _record_removed(removed: dict) -> None:
    """W1703 (FU-2016) - what a sweep removed, added to each owner's count beside the stores with when it was removed,
    so the owner can be told (_retention_said). Read and written whole under the record's lock; a record that cannot be
    read whole is left as it is (W472), and the removal is logged instead."""
    path, at = _retention_path(), _iso_now()
    try:
        with store_lock(path):
            rec = read_json_strict(path, dict, expect=dict)
            for kind, by_group in removed.items():
                for group, n in by_group.items():
                    slot = rec.setdefault("accounts", {}).setdefault(group[1], {}) if group[0] == "account" \
                        else rec.setdefault(group[0], {})
                    slot[kind] = _count(slot.get(kind)) + n
                    slot["last_removed_at"] = at
            atomic_write_json(path, rec)
    except Exception as exc:                                   # noqa: BLE001 - never into the write that swept
        import logging
        logging.getLogger("agent_hub").warning("the hub's retention removed %s, and its record was not written (%s)",
                                               {k: {"/".join(g): n for g, n in v.items()} for k, v in removed.items()},
                                               exc)


def _retention_said(user) -> dict:
    """W1703 (FU-2016) - the retention rule and what it has removed, said in the work-order listing with sign-in on:
    of the caller's own records, or, for an administrator, of every owner's."""
    rule = (f"each owner keeps their newest {_MAX_MESSAGE_FILES} messages and newest {_MAX_HANDOFF_FILES} work-orders: "
            "the oldest past that are removed, and another account's writes never remove yours")
    try:
        rec = read_json_strict(_retention_path(), dict, expect=dict)
    except StoreUnavailable as e:
        return {"rule": rule, "removed": None, "removed_basis": f"the record of what was removed could not be read ({e})"}
    if _may_read(user, None):
        return {"rule": rule, "removed": rec, "removed_basis": "every owner's, as each sweep recorded it"}
    accounts = rec.get("accounts") if isinstance(rec.get("accounts"), dict) else {}
    mine = accounts.get(str((user or {}).get("username")))
    mine = mine if isinstance(mine, dict) else {}
    return {"rule": rule, "removed": {"messages": _count(mine.get("messages")),
                                      "work_orders": _count(mine.get("work_orders")),
                                      "last_removed_at": mine.get("last_removed_at")},
            "removed_basis": "of your own records, as each sweep recorded it"}


def _sweep_hub() -> dict:
    """W1703 (FU-2016) - both stores swept, each owner's newest kept, and what was removed recorded per owner. Run off
    the event loop; nothing it meets is raised into the write that set it off."""
    removed: dict = {}
    for kind, directory, keep, index in (("messages", _MSG_DIR, _MAX_MESSAGE_FILES, _MESSAGES_INDEX),
                                         ("work_orders", _HANDOFF_DIR, _MAX_HANDOFF_FILES, _HANDOFFS_INDEX)):
        try:
            removed[kind] = _sweep_store(directory, keep, index)
        except Exception:                                      # noqa: BLE001 - a store that fails is left as it is
            removed[kind] = {}
    if any(removed.values()):
        _record_removed(removed)
    return removed


async def _count_write_and_maybe_sweep() -> None:
    global _post_counter
    _post_counter += 1
    if _post_counter % _SWEEP_EVERY == 0:
        await asyncio.to_thread(_sweep_hub)            # W1703 - each owner's newest kept, off the event loop


# ── Agent registry, per account (W1703) ──────────────────────────────────────

def _account_key(user) -> str:
    """W1703 (FU-2018) - the part of a registration's file name that says whose it is: a hash of the account's name, so
    any name makes a safe file name and no name is written into one."""
    return hashlib.sha256(str((user or {}).get("username")).encode("utf-8")).hexdigest()[:24]


def _is_own(rec, user) -> bool:
    """W1703 (FU-2018) - is a registration the caller's own: it names them, or, for an administrator, it was made with
    sign-in off (an administrator's, by the platform's rule). With sign-in off every registration is the one person's."""
    if not auth_enabled():
        return True
    if not isinstance(rec, dict) or not isinstance(user, dict):
        return False
    owner = _owner_for_access(rec)
    if owner is None:
        return _may_read(user, None)
    #  review 2 of W2707 - and its registrant's account made it (an earlier account's, under a name since given to
    #  someone new, is not theirs: owner_ids.is_mine over the name and when it was first registered)
    from agentic_core.auth import owner_ids as _oi
    #  W3101 review 1 - and a registration bound to an account id is that account's alone (the binding is read here
    #  too, so listing, the heartbeat, a refresh and the file chosen agree with the removal)
    return owner == user.get("username") and _oi.is_mine(user, {"owner_id": owner,
                                                                  "created_at": rec.get("registered_at"),
                                                                  **_oi.carried_keys(rec)})


def _registration_path(agent_id: str, user) -> Path:
    """W1703 (FU-2018) - AGENT IDS ARE HELD PER ACCOUNT. With sign-in off the registry is one namespace, as before
    ({agent_id}.json). With it on, a registration is written in its registrant's own name ({agent_id}@{account
    key}.json), so one account's registration of an id never stops, answers or touches another account's of the same
    id, and registering or removing one says nothing about whether anyone else holds it: W1694's 409 ("registered by
    another user") told a second person an id was held. A registration in the one namespace (made with sign-in off, or
    before this round) stays its owner's and is used as theirs (_is_own); one that cannot be read cannot be told whose
    and is no one's own here. Answers the caller's own registration's file, which may not exist yet."""
    plain = _REG_DIR / f"{agent_id}.json"
    if not auth_enabled():
        return plain
    mine = _REG_DIR / f"{agent_id}@{_account_key(user)}.json"
    #  review 2 of W2707 - the file under the name's key is the caller's only when their account made it; else theirs is
    #  kept beside it under their account id's digest (the earlier account's is kept, untouched)
    try:
        from agentic_core.auth import owner_ids as _oi
        _uid = _oi.account_id_of(user)
        if _uid and mine.exists():
            _own = _REG_DIR / f"{agent_id}@{_account_key(user)}{_oi.acct_key(_uid)}.json"
            _prev = read_json_strict(mine, None, expect=dict)
            if _own.exists() or not _is_own(_prev, user):
                return _own
    except StoreUnavailable:
        pass                                        # not read whole: the writer refuses it (W472), as before
    if mine.exists() or not plain.exists():
        return mine
    try:
        rec = read_json_strict(plain, None, expect=dict)
    except StoreUnavailable:
        return mine
    return plain if _is_own(rec, user) else mine


def _registrations_of_path(path: Path) -> dict:
    """W3101 review 1 - one registration file read tolerantly ({} when it cannot be read)."""
    try:
        rec = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return rec if isinstance(rec, dict) else {}


def _registrations_of(agent_id: str) -> list:
    """W1703 (FU-2018) - every registration of an id, whoever's (an administrator's removal reads them): its file in the
    one namespace and each account's own, each read tolerantly (None when it cannot be read)."""
    paths = ([_REG_DIR / f"{agent_id}.json"] if (_REG_DIR / f"{agent_id}.json").exists() else []) + sorted(
        _REG_DIR.glob(f"{agent_id}@*.json"))
    out = []
    for p in paths:
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            rec = None
        out.append((p, rec if isinstance(rec, dict) else None))
    return out


# ── Router ────────────────────────────────────────────────────────────────────

router = APIRouter(prefix="/hub", tags=["Agent Collaboration Hub"])

#  W1694 (FU-1994 part 1) - WHAT EVERY SIGNED-IN ACCOUNT READS ALIKE ON THE HUB, and why it names no person. Every other
#  thing the hub holds is a person's record, read, streamed and moved by its owner and an administrator only (_may_read).
PLATFORM_WIDE = {
    "GET /api/v1/hub/agents: platform_roster": (
        "the swarm's role definitions (agentic_core/api/swarm.py, _AGENTS), which the platform's code defines: they are "
        "no person's record and name no person"),
}


# ── Messages ──────────────────────────────────────────────────────────────────

@router.post("/message", status_code=201)
async def post_message(req: PostMessageRequest,
                       user: dict | None = Depends(get_current_user)) -> dict:
    """Post a message onto the hub: persisted, then fanned out to live SSE clients.

    The response reports `delivered_to_live_subscribers` — the number of connected
    stream clients that actually received it. Zero means the message is stored but
    nobody was listening; nothing on the platform consumes hub messages by itself.
    W1703 (FU-2018) - with sign-in on, a person is told how many of their own streams
    received it and an administrator how many of every account's (delivered_basis
    says which), so no person learns from it that another account is subscribed."""
    principal = _require_hub_user(user, "post a message")
    _safe_id(req.sender_id, "sender_id")

    msg = HubMessage(
        sender_id=req.sender_id,
        sender_role=req.sender_role,
        posted_by=principal,
        content=req.content,
        channel=req.channel,
        reply_to=req.reply_to,
        metadata=req.metadata or MessageMetadata(),
    )
    atomic_write_json(_msg_path(msg.timestamp, msg.sender_id), msg.model_dump())

    # touch the sender's registry record (last_active) if registered — under the store
    # lock, with the platform's atomic writer (the old bespoke rename silently failed
    # on Windows every time, freezing last_active at registration forever)
    reg_path = _registration_path(msg.sender_id, user)          # W1703 - the caller's own registration of that id
    if reg_path.exists():
        try:
            with store_lock(reg_path):
                rec = read_json_strict(reg_path, None, expect=dict)          # W472 — a registration it cannot read whole is left alone
                #  W1694 - only the caller's own registration is touched: a sender_id is a label any caller may write,
                #  and another person's registration is theirs to change
                if isinstance(rec, dict) and _is_own(rec, user) and not _retired(rec):    # W3101
                    rec["last_active"] = msg.timestamp
                    atomic_write_json(reg_path, rec)
        except (OSError, TimeoutError, StoreUnavailable):
            pass  # non-fatal; the message itself is already persisted, and an unreadable registration is not rewritten

    reached = await _broadcast({"event": "message", "data": msg.model_dump()}, _hub_owner(principal))   # W1694

    # W443 — organism telemetry stays honest: a motor signal means communication, and
    # communication requires a receiver. A message nobody received fires nothing (the
    # old code counted letters in a dead letterbox as "organism thinking"). The source
    # carries hub provenance so it can never masquerade as an organic signal.
    if reached:
        biobus.fire_signal("motor", f"hub:{msg.sender_id}",
                           f"[{msg.channel}] {msg.content[:80]}", 0.4)

    await _count_write_and_maybe_sweep()
    #  W1703 (FU-2018) - the poster is told of their own streams only (an administrator of every one), and whose they are
    return {**msg.model_dump(), "delivered_to_live_subscribers": _told(reached, user), **_told_basis(user)}


@router.get("/messages", response_model=list[HubMessage])
async def list_messages(
    channel: Optional[str] = Query(default=None, description="Filter by channel name"),
    limit: int = Query(default=50, ge=1, le=500),
    user: dict | None = Depends(get_current_user),
) -> list[HubMessage]:
    """Return recent messages, newest-first. A stored row that no longer validates
    against the schema is skipped like a corrupt file, never a 500 for the listing."""
    _require_hub_user(user, "read messages")
    out: list[HubMessage] = []
    #  W1694 - the caller's own; W1703 (FU-2021) - read off the event loop, a person's from their own files only
    rows = await asyncio.to_thread(_load_all_messages, channel, limit, user)
    for r in rows:
        try:
            out.append(HubMessage(**r))
        except Exception:
            continue
    return out


@router.get("/stream")
async def stream_messages(
    channel: Optional[str] = Query(default=None),
    user: dict | None = Depends(get_current_user),
    token: Optional[str] = Depends(held_sign_in.bearer),
    request: Request = None,
) -> StreamingResponse:
    """Server-Sent Events stream of new hub messages (single-process scope).

    Semantics are AT-MOST-ONCE: a client whose queue backs up (256 pending) has
    events dropped and receives one `{"event": "gap"}` marker on its next drain
    so it knows history was missed. A 15s heartbeat keeps proxies alive.
    W1703 (FU-2017) - with sign-in on the stream holds the sign-in it was opened with
    (the bearer: an access token's claims, an API key's id) and ends when that sign-in
    ends: judged at each event and at each heartbeat (_STREAM_CHECK_S), it closes with
    an {"event": "ended"} frame whose note says why."""
    _require_hub_user(user, "subscribe to the stream")
    client_queue: asyncio.Queue = asyncio.Queue(maxsize=256)
    #  W1694 - who subscribed: _broadcast sends this queue only the events of records this subscriber may read
    setattr(client_queue, "hub_reader", user)
    if auth_enabled():
        #  W1703 (FU-2017) - and what it was opened with (an API key is found by its stored hash, off the event loop)
        setattr(client_queue, "hub_sign_in", await asyncio.to_thread(
            held_sign_in.held, token if isinstance(token, str) else None, user))
    _SSE_CLIENTS.append(client_queue)

    async def event_generator() -> AsyncIterator[str]:
        try:
            while True:
                try:
                    raw = await asyncio.wait_for(client_queue.get(), timeout=_STREAM_CHECK_S)
                    if raw is _STREAM_ENDED or getattr(client_queue, "hub_ended", False):
                        yield _ended_frame(client_queue)   # W1694 review 1 - its account is not as it was; W1703 - or its sign-in ended
                        return
                    if getattr(client_queue, "dropped_events", False):
                        setattr(client_queue, "dropped_events", False)
                        yield 'data: {"event": "gap", "note": "events were dropped while this client was slow"}\n\n'
                    payload = json.loads(raw)
                    if channel:
                        msg_channel = payload.get("data", {}).get("channel")
                        if msg_channel and msg_channel != channel:
                            continue
                    yield f"data: {raw}\n\n"
                except asyncio.TimeoutError:
                    if getattr(client_queue, "hub_ended", False):     # W1694 review 1 - ended while the queue was full
                        yield _ended_frame(client_queue)
                        return
                    if auth_enabled():
                        #  W1703 (FU-2017) - at each heartbeat the sign-in and the account are judged as they stand now,
                        #  so a stream sent nothing still ends within _STREAM_CHECK_S of its sign-in's end
                        _reader, why = _stream_now(client_queue, _accounts_now())
                        if _reader is None:
                            _end_stream(client_queue, why)
                            yield _ended_frame(client_queue)
                            return
                    yield ": heartbeat\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            try:
                _SSE_CLIENTS.remove(client_queue)
            except ValueError:
                pass

    return agui_respond(request, event_generator(), route="/api/v1/hub/stream", user=user, feed=True,
                        headers={"Connection": "keep-alive"})


# ── Agent registry ────────────────────────────────────────────────────────────

@router.post("/agents/register", response_model=AgentRecord, status_code=201)
async def register_agent(req: RegisterAgentRequest,
                         user: dict | None = Depends(get_current_user)) -> AgentRecord:
    """Register an agent session. Re-registration refreshes the record (genuinely
    idempotent now — the old bespoke writer raised on overwrite on Windows, so the
    docstring's 'idempotent' claim 500'd exactly where the platform runs).
    W1703 (FU-2018) - with sign-in on, an agent id is held per account (_registration_path):
    the caller's registration is their own, whoever else holds the same id, and is
    refreshed by them alone; nothing here says whether anyone else holds it."""
    principal = _require_hub_user(user, "register an agent")
    _safe_id(req.agent_id, "agent_id")

    record = AgentRecord(
        agent_id=req.agent_id,
        role=req.role,
        capability_tags=[t[:80] for t in req.capability_tags],
        registered_by=principal,
    )
    reg_path = _registration_path(req.agent_id, user)          # W1703 - the caller's own
    with store_lock(reg_path):
        try:
            prev = read_json_strict(reg_path, None, expect=dict)               # W472 — never overwrite what cannot be read whole
        except StoreUnavailable as e:
            raise HTTPException(status_code=503, detail=f"{e}; the registration is unchanged")
        if isinstance(prev, dict):
            # W443 refuter catch: without this, an authenticated tenant could OVERWRITE another
            # user's registration (re-stamping registered_by) and then pass the deregister gate —
            # the "registrant or admin only" claim was circumventable via overwrite-then-delete.
            # W1703 - the file is the caller's own, so another's is never here; a registration that stopped being
            # theirs between the two reads (another administrator's write) is left as it is, said in words that name
            # no one and say nothing of anyone else's
            if auth_enabled() and not _is_own(prev, user):
                raise HTTPException(status_code=409, detail=(
                    f"Agent id '{req.agent_id}' changed while it was being registered, and nothing was written: "
                    "register it again."))
            if prev.get("registered_at") and not _retired(prev):
                record.registered_at = prev["registered_at"]   # a refresh, not a rebirth
        kept = record.model_dump()
        #  W3101 - the registration carries its registrant's account id (the owner check reads it, never the name): a
        #  refresh keeps the binding it has; a new registration, or one opened again after it was retired, is bound to
        #  the signed-in account. A retired registration opened again keeps the record it was, whole, under
        #  retired_before (nothing is deleted). Nothing is added with sign-in off; the answer is the model's as before.
        from agentic_core.auth import owner_ids as _oi
        if isinstance(prev, dict) and not _retired(prev) and _oi.ENTITY_ACCOUNT in prev:
            kept.update(_oi.carried_keys(prev))
        elif auth_enabled() and _hub_owner(principal) is not None:
            kept.update(_oi.binding(principal, user))
        if _retired(prev):
            kept["retired_before"] = list(prev.get("retired_before") or []) + [
                {k: v for k, v in prev.items() if k != "retired_before"}]
        elif isinstance(prev, dict) and prev.get("retired_before"):
            kept["retired_before"] = prev["retired_before"]
        atomic_write_json(reg_path, kept)

    system_msg = HubMessage(
        sender_id="hub-system",
        sender_role="STRATEGY",
        posted_by=principal,
        content=f"Agent '{req.agent_id}' ({req.role}) joined the hub. Tags: {record.capability_tags}",
        channel="general",
        metadata=MessageMetadata(action="agent_registered"),
    )
    atomic_write_json(_msg_path(system_msg.timestamp, system_msg.sender_id), system_msg.model_dump())
    await _broadcast({"event": "agent_registered", "data": record.model_dump()}, _hub_owner(principal))   # W1694
    await _count_write_and_maybe_sweep()
    return record


@router.get("/agents")
async def list_agents(user: dict | None = Depends(get_current_user)) -> dict:
    """The hub's participants, honestly split: `registered` are external agent
    sessions that registered themselves (empty until one does); `platform_roster`
    is the swarm's live cast — real platform constructs, listed here so the hub
    reflects who actually exists rather than an empty room narrating a community."""
    _require_hub_user(user, "list agents")
    roster: list[dict] = []
    try:
        from agentic_core.api.swarm import _AGENTS as _SWARM_AGENTS
        roster = [{"id": k, **v, "source": "swarm roster (role definitions a cascade can prompt as - not running agents)"}
                  for k, v in _SWARM_AGENTS.items()]
    except Exception:
        roster = []
    registered = []
    for r in _load_all_agents():
        if not isinstance(r, dict) or _retired(r) or not _registrant_may(user, r):
            continue          # W1694 - another person's registration is not listed (the roster is PLATFORM_WIDE);
            #                   W3101 - nor a retired one, anyone's; review 1 - read by the account id it is bound to
        try:
            registered.append(AgentRecord(**r).model_dump())
        except Exception:
            continue
    return {
        "registered": registered,
        "platform_roster": roster,
        "note": ("`registered` lists external agent sessions that called /hub/agents/register; "
                 "`platform_roster` is the swarm's list of role definitions, not running agents. Registration gates nothing "
                 "by itself — it is a presence record."),
        **_listed_basis(user, "registrations"),           # W1752 (FU-2038)
    }


@router.delete("/agents/{agent_id}", status_code=200)
async def deregister_agent(agent_id: str,
                           registered_by: Optional[str] = Query(default=None, max_length=200, description=(
                               "An administrator's choice of whose registration of the id to remove, when more than "
                               "one account holds it (W1703). A person's own is removed whatever it names.")),
                           user: dict | None = Depends(get_current_user)) -> dict:
    """Remove an agent from the registry (registrant or admin only under auth): W3101 - by the registrant's account
    id, and the registration is RETIRED in place (kept, never deleted); a retired one is answered as no registration.
    W1703 (FU-2018) - with sign-in on, a person removes their own registration of the id, and an id they hold none of
    is answered as one no one holds, in the same words, whoever else holds it. An administrator removes their own, or
    else the one registration of the id another account holds; when several accounts hold it, `registered_by` says
    whose, and without it the answer names them (an administrator reads every registration)."""
    principal = _require_hub_user(user, "deregister an agent")
    _safe_id(agent_id, "agent_id")
    reg_path = _registration_path(agent_id, user)              # W1703 - the caller's own
    #  W3101 review 1 - an administrator's own registration of the id that is retired is as none: another account's
    #  live one is then found as before (it was 404 while the retired file stood)
    if auth_enabled() and _may_read(user, None) and (registered_by is not None or not reg_path.exists()
                                                     or _retired(_registrations_of_path(reg_path))):
        held = [(p, r) for p, r in _registrations_of(agent_id) if not _retired(r) and (     # W3101 - retired: none
                registered_by is None or (isinstance(r, dict) and str(r.get("registered_by")) == registered_by))]
        if len(held) > 1:
            raise HTTPException(status_code=409, detail=(
                f"Agent id '{agent_id}' is registered by {len(held)} accounts ("
                + ", ".join(sorted(str((r or {}).get("registered_by") or "a registration that cannot be read")
                                   for _p, r in held))
                + "): name whose to remove with registered_by. Nothing was removed."))
        if held:
            reg_path = held[0][0]
        elif registered_by is not None:
            raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' is not registered.")
    if not reg_path.exists():
        raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' is not registered.")
    try:
        rec = read_json_strict(reg_path, None, expect=dict) or {"agent_id": agent_id}   # W472 — an unreadable registration is not deleted
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}; the registration was not removed")
    #  W3101 (FN3) - the registrant's account, by its id (never the name alone), or an administrator; another account's
    #  registration, and a retired one, are answered exactly as an id no one holds
    if _retired(rec) or not _registrant_may(user, rec, reg_path):
        raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' is not registered.")
    with store_lock(reg_path):
        try:
            now = read_json_strict(reg_path, None, expect=dict)
        except StoreUnavailable as e:
            raise HTTPException(status_code=503, detail=f"{e}; the registration was not removed")
        if not isinstance(now, dict) or _retired(now) or not _registrant_may(user, now, reg_path):
            raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' is not registered.")
        atomic_write_json(reg_path, {**now, "retired_at": _iso_now(), "retired_by": principal})    # kept, never deleted
    await _broadcast({"event": "agent_left", "data": rec}, _owner_for_access(rec))   # W1694
    return {"status": "deregistered", "agent_id": agent_id, "by": principal}


# ── merged round G58 (FU-2315): the erasure reaches the agent registry ─────────────────────────────────────────────
#  A deregistered agent is RETIRED in place (W3101), so a removed person's registrations stayed with their name for
#  good. The one erasure journal's hook row "agent_registry" (agentic_core/auth/erase_person.py HOOKS) runs this: every
#  registration, live or retired, whose binding or migration rule (the account that held registered_by's name when it
#  was registered, _registrant_may's rule) makes it the erased account's is DE-NAMED - registered_by becomes "an erased
#  account", its account binding is taken out, and a live one is retired by "an erased account" - and every
#  retired_by naming the erased account (by the same rule over retired_at) becomes "an erased account". Each file is
#  read whole under its own store lock first (one that cannot be read stops the erasure there, said); no file is
#  deleted. The file's name holds a hash of the name, never the name.
ERASED = "an erased account"


def erase_hook(name, acct) -> int:
    """FU-2315 - the erased account's registrations de-named and retired, and its name as a retirer taken out."""
    from agentic_core.auth import owner_ids as _oi
    uid = _oi.person_id(name, acct)
    if not uid or not _REG_DIR.exists():
        return 0
    n = 0
    for f in sorted(_REG_DIR.glob("*.json")):
        with store_lock(f):
            try:
                rec = read_json_strict(f, None, expect=dict)
            except StoreUnavailable as e:
                from agentic_core.retention import Refused as _Refused
                raise _Refused(f"an agent registration could not be read whole ({e.problem})") from None
            if not isinstance(rec, dict):
                continue
            changed = False
            probe = {"owner_id": _owner_for_access(rec), "registered_at": rec.get("registered_at"),
                     **_oi.carried_keys(rec)}
            if _oi.owned_by(probe, "owner_id", f) == uid and rec.get("registered_by") != ERASED:
                for k in _oi.KEYS:
                    rec.pop(k, None)
                rec["registered_by"] = ERASED
                if rec.get("capability_tags"):
                    rec["capability_tags"] = []          # FU-3826 - words the person typed of their agent
                if not _retired(rec):
                    rec["retired_at"], rec["retired_by"] = _iso_now(), ERASED
                changed = True
            rb = rec.get("retired_by")
            if isinstance(rb, str) and rb not in ("", ERASED, "local"):
                try:
                    if _oi.account_for_name(rb, rec.get("retired_at"))[0] == uid:
                        rec["retired_by"] = ERASED
                        changed = True
                except Exception:                    # noqa: BLE001 - not decided: kept as it is
                    pass
            if changed:
                atomic_write_json(f, rec)
                n += 1
    return n


# ── Work-order letterbox ("handoffs") ─────────────────────────────────────────

@router.post("/claude-code-handoff", status_code=201)
async def create_handoff(req: HandoffRequest,
                         user: dict | None = Depends(get_current_user)) -> dict:
    """Record a structured work-order. W443 — honest semantics: this WRITES A
    RECORD. No executor is subscribed; nothing on the platform reads, polls or
    runs handoffs automatically. The record is visible at GET /hub/handoffs and
    its status moves only when someone calls POST /hub/handoffs/{id}/status.
    Any future consumer must treat task_description as untrusted data behind an
    Owner approval gate — never auto-fed to a model or an executing session."""
    principal = _require_hub_user(user, "file a handoff")
    _safe_id(req.from_agent, "from_agent")
    _safe_id(req.to_agent, "to_agent")

    handoff_id = str(uuid.uuid4())
    now_str = _iso_now()
    safe_ts = now_str.replace(":", "-").replace(".", "-")
    handoff_path = _HANDOFF_DIR / f"{safe_ts}_{req.from_agent}.json"

    handoff_record = {
        "handoff_id": handoff_id,
        "created_at": now_str,
        "filed_by": principal,
        "from_agent": req.from_agent,
        "to_agent": req.to_agent,
        "project_id": req.project_id,
        "task_title": req.task_title,
        "task_description": req.task_description,
        "acceptance_criteria": req.acceptance_criteria,
        "priority": req.priority,
        "related_files": req.related_files,
        "metadata": req.metadata or {},
        "status": "recorded",
        "status_note": "no executor is subscribed — this is a work-order record; nothing runs it automatically",
        "status_history": [{"status": "recorded", "at": now_str, "by": principal}],
    }
    atomic_write_json(handoff_path, handoff_record)

    notification_msg = HubMessage(
        sender_id=req.from_agent,
        sender_role="STRATEGY",
        posted_by=principal,
        content=(f"HANDOFF [{req.priority.upper()}]: {req.task_title}\n"
                 f"{req.task_description[:300]}"
                 + ("..." if len(req.task_description) > 300 else "")),
        channel="engineering",
        metadata=MessageMetadata(
            project_id=req.project_id,
            task=req.task_title,
            action="handoff_created",
            **{"handoff_id": handoff_id},
        ),
    )
    atomic_write_json(_msg_path(notification_msg.timestamp, notification_msg.sender_id),
                      notification_msg.model_dump())
    reached = await _broadcast({"event": "handoff_created", "data": {
        **notification_msg.model_dump(), "handoff_id": handoff_id,
    }}, _hub_owner(principal))   # W1694
    await _count_write_and_maybe_sweep()

    return {
        "status": "recorded",
        "handoff_id": handoff_id,
        "message_id": notification_msg.id,
        "channel": "engineering",
        "delivered_to_live_subscribers": _told(reached, user),     # W1703 (FU-2018) - a person's own streams only
        **_told_basis(user),
        "note": ("Work-order recorded and visible at GET /hub/handoffs. No executor is "
                 "subscribed to the hub — nothing will run this automatically."),
    }


@router.get("/handoffs")
async def list_handoffs(limit: int = Query(default=50, ge=1, le=200),
                        user: dict | None = Depends(get_current_user)) -> dict:
    """The work-order letterbox, newest-first — the listing the original design
    promised and never built (handoffs were write-only files nobody could see).
    W1703 - read off the event loop, a person's from their own files only (FU-2021); with
    sign-in on it says the retention rule and what it removed of the caller's (FU-2016)."""
    _require_hub_user(user, "list handoffs")
    return await asyncio.to_thread(_handoffs_listing, limit, user)


def _oi2644_customers() -> bool:
    """Review 2 of G08 (FU-2644) - whether any customer business is recorded (owner_ids.customers_exist): until one is,
    an administrator's work-order listing reads as it did (the newest `limit` files), since no row can be left out."""
    from agentic_core.auth import owner_ids as _oi2644
    return _oi2644.customers_exist()


def _handoffs_listing(limit: int, user) -> dict:
    """W1703 (FU-2021) - GET /hub/handoffs's answer, run off the event loop: every work-order newest first for a caller
    who reads every record, and a person's own found in _HANDOFFS_INDEX, only theirs read."""
    #  W1694 - with sign-in off, or for an administrator, every work-order, as before; a person is listed their own, and
    #  total_on_disk counts their own: another person's is neither listed nor counted
    everyone = _may_read(user, None)
    rows: list[dict] = []
    if everyone and not _oi2644_customers():
        files = _HANDOFFS_INDEX.files(_HANDOFF_DIR)
        for _mtime, name, _size, _ino in files[:limit]:
            try:
                rec = json.loads((_HANDOFF_DIR / name).read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            rows.append(rec)
        held = len(files)
    elif everyone:
        #  review 2 of G08 (FU-2644) - once a customer business exists, its work-order only under a current grant
        #  (owner_ids.listed): neither listed nor counted in total_on_disk otherwise, so every file is judged
        from agentic_core.auth import owner_ids as _oi2644
        _m2644: dict = {}
        files = _HANDOFFS_INDEX.files(_HANDOFF_DIR)
        held = 0
        for _mtime, name, _size, _ino in files:
            try:
                rec = json.loads((_HANDOFF_DIR / name).read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                rec = None                   # counted as before (whose it is cannot be read), never listed
            if rec is not None and not _oi2644.listed(user, rec, _m2644):
                continue
            held += 1
            if rec is not None and len(rows) < limit and held <= limit:
                rows.append(rec)
    else:
        _t2707 = {}                                  # review 2 of W2707 - each file's last write, by name
        own = [name for name, _mtime, readable, stamp, _ch in _HANDOFFS_INDEX.entries(_HANDOFF_DIR)
               if readable and _may_read(user, _hub_owner(stamp), _t2707.setdefault(name, _mtime))]
        for name in own:
            if len(rows) >= limit:
                break
            try:
                rec = json.loads((_HANDOFF_DIR / name).read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            if not isinstance(rec, dict) or not _may_read(user, _hub_owner(rec.get("filed_by")),
                                                          rec.get("created_at") or _t2707.get(name)):
                continue
            rows.append(rec)
        held = len(own)
    out = {"handoffs": rows, "total_on_disk": held,
           "note": "records only — no executor is subscribed; statuses move via POST /hub/handoffs/{id}/status",
           #  W1752 (FU-2038, FU-2021) - whose each listing is (GET /hub/messages answers a list, which carries no key,
           #  so the work-order listing says the messages' too), and how much this listing read
           **_listed_basis(user, "work-orders"), **_listed_basis(user, "messages")}
    if auth_enabled():
        out["read_basis"] = ("every work-order file, newest first, up to the limit: an administrator reads every record"
                             if everyone else
                             f"your own work-orders only, found through the store's owner index ({held} held), the "
                             f"newest up to the limit read; no other account's file was read")
    if auth_enabled():
        out["retention"] = _retention_said(user)          # W1703 (FU-2016) - what the sweep removed, and its rule
    return out


#  G110b (P18.4; draft row 4165) - A WORK-ORDER BECOMES AN ASSIGNMENT ON THE ONE PATH, never work run by the hub. The entity's
#  owner files a work-order they may read as an assignment of their entity (agentic_core/api/org.py
#  /{vsb_id}/hub-handoffs/assign); the work-order then carries the link, and its status is its assignment's: the status
#  op refuses to move it (no side door marks hub work done outside the path). Nothing here runs, composes or enqueues.
FILED_AS_ASSIGNMENT = ("filed as an assignment of an entity: its work runs only on the one path (a person opens the "
                       "assignment), and its state is the assignment's")


def _handoff_file(handoff_id: str, user) -> Path | None:
    _safe_id(handoff_id, "handoff_id")
    for f in _HANDOFF_DIR.glob("*.json"):
        try:
            rec = json.loads(f.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if isinstance(rec, dict) and rec.get("handoff_id") == handoff_id:
            owner = _hub_owner(rec.get("filed_by"))
            if not _may_read(user, owner, rec.get("created_at") or f.stat().st_mtime):
                return None                      # another person's work-order is one that does not exist
            #  G110b review 1 - an administrator reads every work-order, but files only their own as an assignment: one
            #  another person filed (or a legacy record of sign-in off) is, to this op, one that does not exist
            #  PR 500 (W3101 H1): the filer is read by account id from the name the record carries, at the time it was
            #  made (auth/owner_ids.py), never by comparing the name by hand
            from agentic_core.auth.owner_ids import account_for_name, account_id_of
            _filer = account_for_name(owner, rec.get("created_at") or f.stat().st_mtime)[0] if owner else None
            if auth_enabled() and (_filer is None or not isinstance(user, dict) or _filer != account_id_of(user)):
                return None
            return f
    return None


def handoff_for(handoff_id: str, user) -> dict | None:
    """The caller's own work-order, or None (unknown, or another person's, whoever may read it)."""
    _require_hub_user(user, "file a handoff as an assignment")     # G110b review 1 - before anything is written
    try:
        f = _handoff_file(handoff_id, user)
    except HTTPException:
        return None
    return read_json_strict(f, None, expect=dict) if f is not None else None


def link_assignment(handoff_id: str, user, vsb_id: str, assignment_id: str) -> dict:
    f = _handoff_file(handoff_id, user)
    if f is None:
        raise HTTPException(status_code=404, detail="No work-order was found by that id.")
    principal = _require_hub_user(user, "file a handoff as an assignment")
    with store_lock(f):
        rec = read_json_strict(f, None, expect=dict)
        rec["assignment"] = {"vsb_id": vsb_id, "assignment_id": assignment_id, "at": _iso_now()}
        rec["status_note"] = FILED_AS_ASSIGNMENT
        rec.setdefault("status_history", []).append({"status": rec.get("status"), "at": _iso_now(), "by": principal,
                                                     "note": f"filed as assignment {assignment_id}"})
        atomic_write_json(f, rec)
    return rec


@router.post("/handoffs/{handoff_id}/status")
async def update_handoff_status(handoff_id: str, req: HandoffStatusRequest,
                                user: dict | None = Depends(get_current_user)) -> dict:
    """Move a work-order's status (in_progress | done) — the op the original file
    format referenced ('Claude Code updates this field') without providing any way
    to do it. Stamped and history-tracked."""
    principal = _require_hub_user(user, "update a handoff")
    _safe_id(handoff_id, "handoff_id")
    # W577 (FU-298) — the scan SKIPPED a file it could not read and then answered 404, so a handoff
    # that exists and is unreadable was reported as a handoff that does not exist. The skipped files
    # are counted, and the 404 below becomes a 503 naming them: "not found" is a claim about the
    # whole directory, and a directory with an unread file in it cannot support that claim.
    _unreadable: list[str] = []
    for f in _HANDOFF_DIR.glob("*.json"):
        try:
            rec = json.loads(f.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as _e:
            _unreadable.append(f"{f.name} ({_e.__class__.__name__})")
            continue
        if rec.get("handoff_id") == handoff_id:
            if not isinstance(rec, dict) or not _may_read(user, _hub_owner(rec.get("filed_by")),
                                                          rec.get("created_at") or f.stat().st_mtime):
                continue          # W1694 - another person's work-order is answered as one that does not exist
            now = _iso_now()
            # re-read INSIDE the lock — the scan's read is only a locator, never the write base
            # (a concurrent status update would otherwise be lost to read-modify-write)
            with store_lock(f):
                # W577 (FU-395) — this is a WRITE BASE, and it was read tolerantly. A tolerant read
                # recovers the store's first complete JSON value and DISCARDS everything after it, so
                # the atomic_write_json below persisted the prefix and the remainder — a handoff's
                # whole status_history — was gone with no error and a success response. A writer reads
                # strictly and refuses; the record is not lost and the caller is told which it was.
                try:
                    rec = read_json_strict(f, None, expect=dict)
                except StoreUnavailable as _e:
                    raise HTTPException(
                        status_code=503,
                        detail=f"{_e}; the handoff's status was NOT changed and nothing recorded "
                               f"on it was overwritten") from None
                if not isinstance(rec, dict) or rec.get("handoff_id") != handoff_id:
                    continue
                if rec.get("assignment"):        # G110b - its work is an assignment's: the hub moves nothing
                    raise HTTPException(status_code=409, detail=(
                        f"This work-order was {FILED_AS_ASSIGNMENT}. Its status was not changed."))
                rec["status"] = req.status
                #  W1066 - the default note names who moved it. It credited an executor, and none is subscribed: a
                #  person moved it (the panel says so). With sign-in off that is this deployment's single operator,
                #  not a verified person
                _who = ("the operator of this single-user deployment" if principal == "local" else principal)
                rec["status_note"] = req.note or (f"claimed by {_who}" if req.status == "in_progress"
                                                  else f"marked done by {_who}")
                rec.setdefault("status_history", []).append(
                    {"status": req.status, "at": now, "by": principal, "note": req.note})
                atomic_write_json(f, rec)
            await _broadcast({"event": "handoff_status", "data": {
                "handoff_id": handoff_id, "status": req.status, "by": principal}},
                _hub_owner(rec.get("filed_by")))   # W1694 - the work-order's owner, whoever moved it
            return {"handoff_id": handoff_id, "status": req.status, "by": principal}
    if _unreadable:
        #  W1694 - a file that cannot be read cannot be told whose it is, and its name carries an agent label: the names
        #  are said to an administrator (or with sign-in off), the count to everyone
        _named = f": {', '.join(_unreadable[:5])}" if _may_read(user, None) else ""
        raise HTTPException(
            status_code=503,
            detail=f"No handoff with id '{handoff_id}' was found among the handoffs that could be "
                   f"read, and {len(_unreadable)} could NOT be read, so it may be one of them"
                   f"{_named}")
    raise HTTPException(status_code=404, detail=f"No handoff with id '{handoff_id}'.")
