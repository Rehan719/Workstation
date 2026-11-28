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

Stores (all under data_path, the platform store conventions):
    agent_messages/{timestamp}_{sender_id}.json
    agent_registry/{agent_id}.json
    handoffs/{timestamp}_{from_agent}.json
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import uuid
from pathlib import Path
from typing import Any, AsyncIterator, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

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
_MAX_MESSAGE_FILES = 5000
_MAX_HANDOFF_FILES = 2000
_SWEEP_EVERY = 100
_post_counter = 0

# ── In-process fan-out bus ────────────────────────────────────────────────────
_SSE_CLIENTS: list[asyncio.Queue] = []


async def _broadcast(payload: dict, owner: str | None) -> int:
    """Push a dict to every connected SSE queue whose subscriber may read it; returns how
    many clients actually received it. A full (slow) client's queue is marked dropped — the
    client gets a one-time 'gap' event on its next drain instead of silently missing history.
    W1694 - `owner` is the owner of the hub record the event carries (_hub_owner), and each
    queue holds who subscribed (hub_reader): a subscriber is sent the event only when it may
    read that record (_may_read), so a second person's stream carries none of the first
    person's messages, registrations or work-orders. With sign-in off, every subscriber."""
    serialised = json.dumps(payload, default=str)
    delivered = 0
    #  W1694 review 1 - each subscriber is judged by its account as the accounts store holds it at this event, never by
    #  the copy taken when it subscribed: a stream whose account was removed, revoked or had every sign-in ended since
    #  is ended (_reader_now, _end_stream), and an account whose role changed is judged by its role now
    accounts = _accounts_now() if (_SSE_CLIENTS and auth_enabled()) else {}
    for q in list(_SSE_CLIENTS):
        reader = getattr(q, "hub_reader", None)
        if auth_enabled():
            reader = _reader_now(reader, accounts)
            if reader is None:
                _end_stream(q)
                continue
        if not _may_read(reader, owner):
            continue
        try:
            q.put_nowait(serialised)
            delivered += 1
        except asyncio.QueueFull:
            setattr(q, "dropped_events", True)
    return delivered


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


def _may_read(user, owner: str | None) -> bool:
    """W1694 (FU-1994 part 1) - may this caller read, be streamed or move a hub record whose owner is `owner`? The
    platform's rule, user_can_access: with sign-in off every record is the one person's; with it on an administrator
    reads every record and a person their own. Under sign-in a caller with no account reads none (every hub op asks for
    one, _require_hub_user)."""
    if not auth_enabled():
        return True
    return isinstance(user, dict) and user_can_access(user, owner)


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


def _end_stream(q) -> None:
    """W1694 review 1 - a stream whose account is not as it was is taken off the bus and told that it ended."""
    try:
        _SSE_CLIENTS.remove(q)
    except ValueError:
        pass
    setattr(q, "hub_ended", True)
    try:
        q.put_nowait(_STREAM_ENDED)
    except asyncio.QueueFull:
        pass                        # its generator reads hub_ended at its next read or heartbeat


def _require_hub_user(user: dict | None, action: str) -> str:
    """W443 — the hub is the channel where instructions for the platform's agents
    travel; under auth every op requires an authenticated principal. Single-user
    mode (auth off) has no tenant boundary and acts as 'local'."""
    if not auth_enabled():
        return "local"
    if not isinstance(user, dict) or not user.get("username"):
        raise HTTPException(status_code=401, detail=f"Authentication required to {action} on the agent hub.")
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


def _load_all_messages(channel: Optional[str] = None, limit: int = 100, user: dict | None = None) -> list[dict]:
    """Load messages from disk, newest-first, with optional channel filter. W1694 - only the messages `user` may read
    (_may_read on the server-stamped posted_by), so the limit counts the caller's own."""
    files = sorted(_MSG_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    results: list[dict] = []
    for f in files:
        if len(results) >= limit:
            break
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue  # corrupt or partially written file — skip
        if channel and data.get("channel") != channel:
            continue
        if not isinstance(data, dict) or not _may_read(user, _hub_owner(data.get("posted_by", "local"))):
            continue          # W1694 - another person's message is not listed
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


def _sweep_dir(directory: Path, keep: int) -> None:
    """Keep the newest `keep` files in a hub store (unbounded growth guard). W443 refuter
    catch: the sweep originally covered messages only and its counter advanced only on plain
    posts — registrations and handoffs also write files and now advance it too, and the
    handoff letterbox has its own cap."""
    try:
        files = sorted(directory.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        for old in files[keep:]:
            old.unlink(missing_ok=True)
    except OSError:
        pass


def _count_write_and_maybe_sweep() -> None:
    global _post_counter
    _post_counter += 1
    if _post_counter % _SWEEP_EVERY == 0:
        _sweep_dir(_MSG_DIR, _MAX_MESSAGE_FILES)
        _sweep_dir(_HANDOFF_DIR, _MAX_HANDOFF_FILES)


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
    nobody was listening; nothing on the platform consumes hub messages by itself."""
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
    reg_path = _REG_DIR / f"{msg.sender_id}.json"
    if reg_path.exists():
        try:
            with store_lock(reg_path):
                rec = read_json_strict(reg_path, None, expect=dict)          # W472 — a registration it cannot read whole is left alone
                #  W1694 - only the caller's own registration is touched: a sender_id is a label any caller may write,
                #  and another person's registration is theirs to change
                if isinstance(rec, dict) and _may_read(user, _owner_for_access(rec)):
                    rec["last_active"] = msg.timestamp
                    atomic_write_json(reg_path, rec)
        except (OSError, TimeoutError, StoreUnavailable):
            pass  # non-fatal; the message itself is already persisted, and an unreadable registration is not rewritten

    delivered = await _broadcast({"event": "message", "data": msg.model_dump()}, _hub_owner(principal))   # W1694

    # W443 — organism telemetry stays honest: a motor signal means communication, and
    # communication requires a receiver. A message nobody received fires nothing (the
    # old code counted letters in a dead letterbox as "organism thinking"). The source
    # carries hub provenance so it can never masquerade as an organic signal.
    if delivered > 0:
        biobus.fire_signal("motor", f"hub:{msg.sender_id}",
                           f"[{msg.channel}] {msg.content[:80]}", 0.4)

    _count_write_and_maybe_sweep()
    return {**msg.model_dump(), "delivered_to_live_subscribers": delivered}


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
    for r in _load_all_messages(channel=channel, limit=limit, user=user):     # W1694 - the caller's own
        try:
            out.append(HubMessage(**r))
        except Exception:
            continue
    return out


@router.get("/stream")
async def stream_messages(
    channel: Optional[str] = Query(default=None),
    user: dict | None = Depends(get_current_user),
) -> StreamingResponse:
    """Server-Sent Events stream of new hub messages (single-process scope).

    Semantics are AT-MOST-ONCE: a client whose queue backs up (256 pending) has
    events dropped and receives one `{"event": "gap"}` marker on its next drain
    so it knows history was missed. A 15s heartbeat keeps proxies alive."""
    _require_hub_user(user, "subscribe to the stream")
    client_queue: asyncio.Queue = asyncio.Queue(maxsize=256)
    #  W1694 - who subscribed: _broadcast sends this queue only the events of records this subscriber may read
    setattr(client_queue, "hub_reader", user)
    _SSE_CLIENTS.append(client_queue)

    async def event_generator() -> AsyncIterator[str]:
        try:
            while True:
                try:
                    raw = await asyncio.wait_for(client_queue.get(), timeout=15.0)
                    if raw is _STREAM_ENDED or getattr(client_queue, "hub_ended", False):
                        yield _ENDED_FRAME          # W1694 review 1 - its account is not as it was (_end_stream)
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
                        yield _ENDED_FRAME
                        return
                    yield ": heartbeat\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            try:
                _SSE_CLIENTS.remove(client_queue)
            except ValueError:
                pass

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


# ── Agent registry ────────────────────────────────────────────────────────────

@router.post("/agents/register", response_model=AgentRecord, status_code=201)
async def register_agent(req: RegisterAgentRequest,
                         user: dict | None = Depends(get_current_user)) -> AgentRecord:
    """Register an agent session. Re-registration refreshes the record (genuinely
    idempotent now — the old bespoke writer raised on overwrite on Windows, so the
    docstring's 'idempotent' claim 500'd exactly where the platform runs)."""
    principal = _require_hub_user(user, "register an agent")
    _safe_id(req.agent_id, "agent_id")

    record = AgentRecord(
        agent_id=req.agent_id,
        role=req.role,
        capability_tags=[t[:80] for t in req.capability_tags],
        registered_by=principal,
    )
    reg_path = _REG_DIR / f"{req.agent_id}.json"
    with store_lock(reg_path):
        try:
            prev = read_json_strict(reg_path, None, expect=dict)               # W472 — never overwrite what cannot be read whole
        except StoreUnavailable as e:
            raise HTTPException(status_code=503, detail=f"{e}; the registration is unchanged")
        if isinstance(prev, dict):
            # W443 refuter catch: without this, an authenticated tenant could OVERWRITE another
            # user's registration (re-stamping registered_by) and then pass the deregister gate —
            # the "registrant or admin only" claim was circumventable via overwrite-then-delete.
            if auth_enabled() and not user_can_access(user, _owner_for_access(prev)):
                raise HTTPException(status_code=409, detail=(
                    f"Agent id '{req.agent_id}' is registered by another user."))
            if prev.get("registered_at"):
                record.registered_at = prev["registered_at"]   # a refresh, not a rebirth
        atomic_write_json(reg_path, record.model_dump())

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
    _count_write_and_maybe_sweep()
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
        if not isinstance(r, dict) or not _may_read(user, _owner_for_access(r)):
            continue          # W1694 - another person's registration is not listed (the roster is PLATFORM_WIDE)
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
    }


@router.delete("/agents/{agent_id}", status_code=200)
async def deregister_agent(agent_id: str,
                           user: dict | None = Depends(get_current_user)) -> dict:
    """Remove an agent from the registry (registrant or admin only under auth)."""
    principal = _require_hub_user(user, "deregister an agent")
    _safe_id(agent_id, "agent_id")
    reg_path = _REG_DIR / f"{agent_id}.json"
    if not reg_path.exists():
        raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' is not registered.")
    try:
        rec = read_json_strict(reg_path, None, expect=dict) or {"agent_id": agent_id}   # W472 — an unreadable registration is not deleted
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}; the registration was not removed")
    if auth_enabled() and not user_can_access(user, _owner_for_access(rec)):
        raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' is not registered.")
    reg_path.unlink(missing_ok=True)
    await _broadcast({"event": "agent_left", "data": rec}, _owner_for_access(rec))   # W1694
    return {"status": "deregistered", "agent_id": agent_id, "by": principal}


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
    delivered = await _broadcast({"event": "handoff_created", "data": {
        **notification_msg.model_dump(), "handoff_id": handoff_id,
    }}, _hub_owner(principal))   # W1694
    _count_write_and_maybe_sweep()

    return {
        "status": "recorded",
        "handoff_id": handoff_id,
        "message_id": notification_msg.id,
        "channel": "engineering",
        "delivered_to_live_subscribers": delivered,
        "note": ("Work-order recorded and visible at GET /hub/handoffs. No executor is "
                 "subscribed to the hub — nothing will run this automatically."),
    }


@router.get("/handoffs")
async def list_handoffs(limit: int = Query(default=50, ge=1, le=200),
                        user: dict | None = Depends(get_current_user)) -> dict:
    """The work-order letterbox, newest-first — the listing the original design
    promised and never built (handoffs were write-only files nobody could see)."""
    _require_hub_user(user, "list handoffs")
    files = sorted(_HANDOFF_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    #  W1694 - with sign-in off, or for an administrator, every work-order, as before; a person is listed their own, and
    #  total_on_disk counts their own: another person's is neither listed nor counted
    everyone = _may_read(user, None)
    rows: list[dict] = []
    held = 0
    for f in (files[:limit] if everyone else files):
        try:
            rec = json.loads(f.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if not everyone:
            if not isinstance(rec, dict) or not _may_read(user, _hub_owner(rec.get("filed_by"))):
                continue
            held += 1
            if len(rows) >= limit:
                continue
        rows.append(rec)
    return {"handoffs": rows, "total_on_disk": len(files) if everyone else held,
            "note": "records only — no executor is subscribed; statuses move via POST /hub/handoffs/{id}/status"}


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
            if not isinstance(rec, dict) or not _may_read(user, _hub_owner(rec.get("filed_by"))):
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
