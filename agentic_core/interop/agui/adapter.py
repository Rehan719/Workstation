"""W3313 (AP-14, P17.14; merged round G21) - THE ONE ADAPTER every streaming route answers through, and the routes
that resume, stop and re-check a run.

respond(incoming, frames, route=..., user=..., entity=...) is the ONE CALL each streaming route makes in place of its
own StreamingResponse (the census: every `text/event-stream` route in agentic_core/, read by an AST walk, calls it;
genesis.py's and synthesis_studio.py's calls landed with AP-16, merged round G31). `frames` is the route's
own answer, the frames it always wrote. Two forms, chosen by the reader:

  * THE PAGES' FORM (no `X-WS-Stream: ag-ui` header: any client that does not ask for AG-UI; since AP-16 every page
    of the app asks for it): the
    route's frames byte for byte, each now carrying `id: N`. Nothing is kept: the run is tied to its connection as it
    always was (a reader that leaves stops it), so no page reads anything new.
  * AG-UI (the header `X-WS-Stream: ag-ui`, sent by the app's lib/agui.ts): the run is opened in the caller's own run log
    (log.py: kept for that owner only), RUN_STARTED first, each frame its events (Projection, G86: FU-2882 - a frame that
    is only text as TEXT_MESSAGE_START/CONTENT/END, a stage's frame inside STEP_STARTED/FINISHED, every other frame a
    CUSTOM "ws.frame"; a frame that is not JSON a CUSTOM "ws.raw", which the client shows as an error, never drops),
    then RUN_FINISHED, or RUN_ERROR when the
    route failed or the run was stopped. Every event carries `id:`. The run is the server's: it keeps running for
    GRACE seconds after its reader leaves, so a reader that comes back with Last-Event-ID (GET .../events) is given
    every event after that id exactly once; then, with no reader back, it is stopped. A stop (POST .../stop) ends it at
    once. A reader that names an id the log does not hold (a gap) is sent the run's STATE_SNAPSHOT first. A run whose
    producer is gone without an ending (the process was killed) is ended RUN_ERROR "interrupted" when next read.

WHY THE PAGES' FORM STAYS (W3498, FU-3064; the second half of merged round G44: decided, not left over). The two forms
differ in what is KEPT, not only in how a frame is spelt. An AG-UI answer writes the run, the person's words among it,
into their run log for up to 30 days and works on for GRACE seconds after its reader leaves; the pages' form keeps
nothing and stops with its reader. A caller that names no form has not asked for either, so it gets the one that keeps
nothing: answering AG-UI whatever the header says would store a person's words because a header was left out, and
refusing would close these routes to a direct reader of the API for no one's gain. No page of the app reads it: every
reader asks for AG-UI (docs/AGUI_CENSUS.json; lib/agui.ts sends the header on every request it makes), so it is no second
client to keep. It is chosen in one place, respond(). test_g44b_fu3064_ holds each of these. If the run log ever stops
keeping words, this reason goes and the form can be retired.

ISOLATION: every route here reads the caller's own run log folder only (log.owner_of), and a run naming an entity is
answered only while the caller may still reach that entity (owner_ids.may); another owner's run id, another entity's
run, and an id that names nothing are one answer, byte for byte: 404 {"detail": "no such run"}.

INTERRUPTS (W3317, P17.17): interrupt() pauses a run on a W2111 agui.interrupt approval filed for a person (MEDIUM,
exact: this run, this reason; single use) and writes the interrupt outcome (RUN_FINISHED outcome {type "interrupt"} naming the
approval). recheck() is the only way on: it reads the approval and, when A PERSON has approved it, claims that exact
decision (approvals.claim_exact: never a model's, a loop's, a machine's or a peer's) and writes CUSTOM "ws.resumed". A
resume message from a page or a peer saying "approved" is no decision: it is a request to re-check.

Nothing here connects outward, decides, approves, pays or publishes."""
from __future__ import annotations

import asyncio
import datetime
import json
import secrets
import time
from typing import Any, AsyncIterator, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from agentic_core.auth.core import get_current_user
from agentic_core.interop.agui import events as E
from agentic_core.interop.agui import log as L

HEADER = "x-ws-stream"
AGUI = "ag-ui"
ANSWER_HEADER = "X-WS-AGUI"
RUN_HEADER = "X-WS-Run-Id"
GRACE = 30.0
POLL = 0.1
KEEPALIVE = 15.0
EXECUTOR = "interop.agui"
APPROVAL_HOURS = 23
UNKNOWN = {"detail": "no such run"}
STOPPED = "the run was stopped"
NO_READER = "no reader came back to the run, so it was stopped"
INTERRUPTED = "the run was interrupted (its server stopped before it ended); its events up to here are kept"
#  the runs this process is producing: run id -> {"task", "owner", "readers", "left_at"} (process memory: counts and
#  ids only, no person's words; retention.PROCESS_MEMORY's row)
_LIVE: Dict[str, Dict[str, Any]] = {}

router = APIRouter(prefix="/api/v1/agui", tags=["agui"])


def wants_agui(incoming: Any) -> bool:
    """Whether the request asks for AG-UI (the header X-WS-Stream: ag-ui); a direct call (no request) does not."""
    try:
        return str(incoming.headers.get(HEADER) or "").strip().lower() == AGUI
    except AttributeError:
        return False


# ── reading a route's own frames ──────────────────────────────────────────────────────────────────────────────────
async def _chunks(frames: Any) -> AsyncIterator[str]:
    try:
        if hasattr(frames, "__aiter__"):
            async for c in frames:
                yield c.decode("utf-8") if isinstance(c, (bytes, bytearray)) else str(c)
        else:
            for c in frames:
                yield c.decode("utf-8") if isinstance(c, (bytes, bytearray)) else str(c)
    finally:
        #  the route's own generator closed with its reader, as it always was (its own finally runs now)
        close = getattr(frames, "aclose", None)
        if close is not None:
            await close()


async def blocks(frames: Any) -> AsyncIterator[Tuple[str, str]]:
    """A route's server-sent frames as (kind, text): ("data", the data lines joined) or ("comment", the block as
    written). A route's last block without its blank line is read too."""
    buf = ""
    chunks = _chunks(frames)
    try:
        async for c in chunks:
            buf += c.replace("\r\n", "\n")
            while "\n\n" in buf:
                block, buf = buf.split("\n\n", 1)
                got = _block(block)
                if got is not None:
                    yield got
        if buf.strip():
            got = _block(buf)
            if got is not None:
                yield got
    finally:
        await chunks.aclose()


def _block(block: str) -> Optional[Tuple[str, str]]:
    data = [(ln[6:] if ln.startswith("data: ") else ln[5:]) if ln.startswith("data:") else None
            for ln in block.split("\n")]
    if any(d is not None for d in data):
        return "data", "\n".join(d for d in data if d is not None)
    if block.strip():
        return "comment", block
    return None


def _frame_event(payload: str) -> Tuple[str, Any]:
    """(the CUSTOM name, its value) for one frame: its JSON as the route wrote it, a model's thinking taken out; a
    frame that is not JSON is ws.raw."""
    try:
        value = json.loads(payload)
    except ValueError:
        return "ws.raw", payload
    return "ws.frame", _without_thinking(value)


def _without_thinking(v: Any, depth: int = 0) -> Any:
    if depth > 32:
        return None
    if isinstance(v, dict):
        return {k: _without_thinking(x, depth + 1) for k, x in v.items()
                if not (isinstance(k, str) and k.lower() in E.THINKING_KEYS)}
    if isinstance(v, list):
        return [_without_thinking(x, depth + 1) for x in v]
    return v


# ── G86 (FU-2882): a route's own frames onto AG-UI's text and steps ───────────────────────────────────────────────
WS_TEXT = "ws_text"
STEP_BEGINS, STEP_ENDS = ("start", "started"), ("complete", "completed", "skipped", "failed")
NO_STEP = ("done", "error")


def text_of(frame: Any) -> Optional[str]:
    """The text of a frame that is ONLY a piece of the answer's text, or None. Two such frames are written by the
    platform's routes: {"token": t} (a line's end written as the two characters \\n, put back here as each page did)
    and {"content": t, "done": false}. A frame that carries anything else is no text frame: nothing it says is lost."""
    if not isinstance(frame, dict):
        return None
    if set(frame) == {"token"} and isinstance(frame["token"], str):
        return frame["token"].replace("\\n", "\n")
    if set(frame) == {"content", "done"} and frame["done"] is False and isinstance(frame["content"], str):
        return frame["content"]
    return None


def step_of(frame: Any) -> Optional[Tuple[str, str]]:
    """(the step's name, "begins", "ends" or "at") for a stage's frame, or None. The name is the frame's stage_key, or its
    stage without its _start or _complete."""
    stage = frame.get("stage") if isinstance(frame, dict) else None
    if not isinstance(stage, str) or not stage or stage in NO_STEP:
        return None
    base, _, last = stage.rpartition("_")
    said = last if base else stage
    how = "begins" if said in STEP_BEGINS else "ends" if said in STEP_ENDS else "at"
    key = frame.get("stage_key")
    if not isinstance(key, str) or not key:
        key = base if base and how != "at" else stage
    return key[:200], how


class Projection:
    """One run's frames as AG-UI events, in the order the route wrote them. At most one message and one step are open at a
    time. A stage's frame that carries text (its `content`) is sent with {"ws_text": the message's id} in that text's
    place and the text itself as that message, so the text is sent once, as text; lib/agui.ts joins the two again."""

    def __init__(self, run_id: str):
        self.run_id, self.n = run_id, 0
        self.message: Optional[str] = None
        self.step: Optional[str] = None

    def _id(self) -> str:
        self.n += 1
        return f"{self.run_id}-m{self.n}"

    def _close_message(self) -> List[Tuple[str, Dict[str, Any]]]:
        mid, self.message = self.message, None
        return [("TEXT_MESSAGE_END", {"messageId": mid})] if mid else []

    def _close_step(self) -> List[Tuple[str, Dict[str, Any]]]:
        name, self.step = self.step, None
        return [("STEP_FINISHED", {"stepName": name})] if name else []

    def events(self, name: str, value: Any) -> List[Tuple[str, Dict[str, Any]]]:
        text = text_of(value) if name == "ws.frame" else None
        if text is not None:
            if not text:
                return []                                # AG-UI's delta is never empty; an empty piece adds nothing
            out = []
            if self.message is None:
                self.message = self._id()
                out.append(("TEXT_MESSAGE_START", {"messageId": self.message, "role": "assistant"}))
            return out + [("TEXT_MESSAGE_CONTENT", {"messageId": self.message, "delta": text})]
        out = self._close_message()
        at = step_of(value) if name == "ws.frame" else None
        if at is None:
            return out + [("CUSTOM", {"name": name, "value": value})]
        key, how = at
        if self.step != key:
            out += self._close_step() + [("STEP_STARTED", {"stepName": key})]
            self.step = key
        body = value.get("content")
        if isinstance(body, str) and body:
            mid = self._id()
            out += [("CUSTOM", {"name": name, "value": {**value, "content": {WS_TEXT: mid}}}),
                    ("TEXT_MESSAGE_START", {"messageId": mid, "role": "assistant"}),
                    ("TEXT_MESSAGE_CONTENT", {"messageId": mid, "delta": body}),
                    ("TEXT_MESSAGE_END", {"messageId": mid})]
        else:
            out.append(("CUSTOM", {"name": name, "value": value}))
        return out + (self._close_step() if how == "ends" else [])

    def ending(self) -> List[Tuple[str, Dict[str, Any]]]:
        """What closes before the run's own ending: the open message, then the open step."""
        return self._close_message() + self._close_step()


# ── the pages' form ───────────────────────────────────────────────────────────────────────────────────────────────
async def _pages_form(frames: Any) -> AsyncIterator[str]:
    """The route's frames as it wrote them, each data frame of a run now preceded by its id (sent as its own piece, so
    the frame itself is the route's bytes); a comment, a keep-alive, as it was."""
    n = 0
    bs = blocks(frames)
    try:
        async for kind, text in bs:
            if kind == "comment":
                yield text + "\n\n"
                continue
            n += 1
            yield f"id: {n}\n"
            yield "".join(f"data: {ln}\n" for ln in text.split("\n")) + "\n"
    finally:
        await bs.aclose()


async def _feed_form(frames: Any) -> AsyncIterator[str]:
    """AG-UI for a live feed (a channel's stream: not a run, nothing kept, nothing to resume): RUN_STARTED, then
    each frame a CUSTOM event, with ids for this connection."""
    rid = "run-" + secrets.token_hex(16)
    yield E.encode(E.make("RUN_STARTED", threadId="thread-" + rid[4:], runId=rid), 1)
    n = 1
    bs = blocks(frames)
    try:
        async for kind, text in bs:
            if kind == "comment":
                yield text + "\n\n"
                continue
            name, value = _frame_event(text)
            n += 1
            yield E.encode(E.make("CUSTOM", name=name, value=value), n)
    finally:
        await bs.aclose()


# ── AG-UI: the run, its producer and its readers ─────────────────────────────────────────────────────────────────
async def _produce(owner: str, run_id: str, thread_id: str, frames: Any) -> None:
    ended = False
    bs = blocks(frames)
    seen = Projection(run_id)
    try:
        async for kind, text in bs:
            if kind == "comment":
                continue
            name, value = _frame_event(text)
            was = (seen.message, seen.step)
            evs = seen.events(name, value)
            try:
                for k, f in evs:
                    E.make(k, **f)                       # the frame's events are written whole or not at all
            except E.Refused:
                seen.message, seen.step = was            # nothing of this frame was written: what was open closes
                evs = seen.ending() + [("CUSTOM", {"name": "ws.raw",
                                                   "value": "a frame that could not be kept was withheld"})]
            for k, f in evs:
                L.append(owner, run_id, k, **f)
        for k, f in seen.ending():
            L.append(owner, run_id, k, **f)
        L.append(owner, run_id, "RUN_FINISHED", threadId=thread_id, runId=run_id, outcome={"type": "success"})
        ended = True
    except L.Full:
        ended = True
    except asyncio.CancelledError:
        why = (_LIVE.get(run_id) or {}).get("why") or STOPPED
        _end(owner, run_id, why, "stopped")
        ended = True
        raise
    except L.Ended:
        ended = True
    except Exception as exc:                            # noqa: BLE001 - the route failed: said as the run's error
        _end(owner, run_id, f"the run failed ({type(exc).__name__})", "failed")
        ended = True
    finally:
        try:
            await bs.aclose()
        except BaseException:                           # noqa: BLE001 - the route's own close; the run is ended
            pass
        if not ended:
            _end(owner, run_id, STOPPED, "stopped")
        _LIVE.pop(run_id, None)


def _end(owner: str, run_id: str, message: str, code: str) -> None:
    try:
        L.append(owner, run_id, "RUN_ERROR", message=message, code=code)
    except (L.Ended, L.Full, L.Unknown):
        pass


def stop(owner: str, run_id: str, why: str = STOPPED) -> bool:
    """End this owner's live run now (its producer cancelled; RUN_ERROR "stopped" written). False when it is not live."""
    live = _LIVE.get(run_id)
    if not live or live.get("owner") != owner:
        return False
    live["why"] = why
    live["task"].cancel()
    return True


async def _grace(run_id: str) -> None:
    await asyncio.sleep(GRACE)
    live = _LIVE.get(run_id)
    if live and live["readers"] <= 0 and time.monotonic() - live["left_at"] >= GRACE - 0.05:
        stop(live["owner"], run_id, NO_READER)


async def read_run(owner: str, run_id: str, after: int = 0) -> AsyncIterator[str]:
    """This owner's run, as server-sent events after id `after`, each exactly once: what the log holds, then what is
    written while the run lives. A gap (an id the log does not hold) is answered with the run's STATE_SNAPSHOT first."""
    held = L.last_id(owner, run_id)
    if after < 0 or after > held:
        snap = {"run": L.status(owner, run_id), "state": L.state(owner, run_id), "ws_gap": True,
                "kept_to": held}
        yield E.encode(E.make("STATE_SNAPSHOT", snapshot=snap), None)
        after = held
    produced_here = L.header(owner, run_id).get("producer") == "process"
    live = _LIVE.get(run_id)
    if live is not None:
        live["readers"] += 1
    offset, last, quiet, st = 0, after, time.monotonic(), "running"
    try:
        while True:
            evs, offset = L.tail(owner, run_id, offset)
            for i, ev in evs:
                st = L.next_status(st, ev)
                if i > last:
                    yield E.encode(ev, i)
                    last, quiet = i, time.monotonic()
            if st != "running":
                return
            if run_id not in _LIVE:
                more, _o = L.tail(owner, run_id, offset)
                if more:
                    continue
                if produced_here:
                    _end(owner, run_id, INTERRUPTED, "interrupted")
                    continue
                return                                   # a run another worker carries (a job): what is kept, sent
            if time.monotonic() - quiet >= KEEPALIVE:
                yield ": keepalive\n\n"
                quiet = time.monotonic()
            await asyncio.sleep(POLL)
    finally:
        live = _LIVE.get(run_id)
        if live is not None:
            live["readers"] -= 1
            live["left_at"] = time.monotonic()
            if live["readers"] <= 0:
                try:
                    asyncio.get_running_loop().create_task(_grace(run_id))
                except RuntimeError:
                    pass


def start(owner: str, frames: Any, *, route: str, entity: Any = None, thread_id: Any = None,
          parent: Any = None, state_keys: Tuple[str, ...] = ()) -> Dict[str, Any]:
    """Open a run in this owner's log and start producing it from `frames` (in this process). Returns its first row."""
    h = L.open_run(owner, route=route, entity=entity, thread_id=thread_id, parent=parent, state_keys=state_keys,
                   producer="process")
    task = asyncio.get_running_loop().create_task(_produce(owner, h["run_id"], h["thread_id"], frames))
    _LIVE[h["run_id"]] = {"task": task, "owner": owner, "readers": 0, "left_at": time.monotonic()}
    task.add_done_callback(lambda t, rid=h["run_id"]: _settled(owner, rid, t, frames))
    return h


def _settled(owner: str, run_id: str, task: Any, frames: Any) -> None:
    """A run's producer has ended: a run stopped before its producer ever ran is ended "stopped" here (its own handler
    never ran), and its route's generator is closed."""
    why = (_LIVE.get(run_id) or {}).get("why") or STOPPED
    _LIVE.pop(run_id, None)
    try:
        if L.status(owner, run_id) == "running":
            _end(owner, run_id, why, "stopped")
    except L.Unknown:
        return
    close = getattr(frames, "aclose", None)
    if close is not None and task.cancelled():
        try:
            asyncio.get_running_loop().create_task(close())
        except RuntimeError:
            pass


def respond(incoming: Any, frames: Any, *, route: str, user: Any = None, entity: Any = None, feed: bool = False,
            headers: Optional[Dict[str, str]] = None):
    """THE ONE CALL of a streaming route (see the module): its frames answered in the reader's form."""
    from starlette.responses import StreamingResponse
    hdrs = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    hdrs.update(headers or {})
    if not wants_agui(incoming):
        #  a live feed in the pages' form is the route's own pieces, as they were (no id: nothing to resume)
        body = frames if feed else _pages_form(frames)
        return StreamingResponse(body, media_type="text/event-stream", headers=hdrs)
    hdrs[ANSWER_HEADER] = "1"
    owner = L.owner_of(user)
    if feed or owner is None:
        return StreamingResponse(_feed_form(frames), media_type="text/event-stream", headers=hdrs)

    async def run_stream() -> AsyncIterator[str]:
        h = start(owner, frames, route=route, entity=entity)
        async for piece in read_run(owner, h["run_id"], 0):
            yield piece

    return StreamingResponse(run_stream(), media_type="text/event-stream", headers=hdrs)


# ── interrupts: a person decides, through W2111 ─────────────────────────────────────────────────────────────────
def _stamp(t: datetime.datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def interrupt_args(run_id: str, reason: str) -> Dict[str, Any]:
    return {"run_id": run_id, "reason_sha256": _sha(reason)}


def _sha(text: str) -> str:
    import hashlib
    return hashlib.sha256(str(text).encode("utf-8")).hexdigest()


async def interrupt(owner: str, run_id: str, reason: str) -> str:
    """Pause this owner's run on a W2111 agui.interrupt approval filed for a person (exact: this run and reason).
    Writes CUSTOM ws.interrupt and the interrupt outcome. Returns the approval's id."""
    from agentic_core.ops import approvals
    L.header(owner, run_id)
    exp = _stamp(datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=APPROVAL_HOURS))
    env = approvals.machine_environment()[0]
    p = approvals.payload_for("agui.interrupt", [run_id], environment=env, expires_at=exp,
                              args=interrupt_args(run_id, reason))
    cid = (await approvals.file_approval(p, None, rationale="an AG-UI run waits: a person decides"))["cca_id"]
    h = L.header(owner, run_id)
    L.append(owner, run_id, "CUSTOM", name="ws.interrupt", value={"approval_id": cid, "reason": str(reason)[:500]})
    L.append(owner, run_id, "RUN_FINISHED", threadId=h["thread_id"], runId=run_id,
             outcome={"type": "interrupt", "interrupts": [{"id": cid, "reason": str(reason)[:500]}]})
    return cid


def _open_interrupt(owner: str, run_id: str) -> Optional[Dict[str, Any]]:
    cur = None
    for _i, ev in L.events(owner, run_id):
        if ev.get("type") == "CUSTOM" and ev.get("name") == "ws.interrupt":
            cur = ev["value"]
        elif ev.get("type") == "CUSTOM" and ev.get("name") == "ws.resumed":
            cur = None
        elif ev.get("type") == "RUN_ERROR":
            cur = None
    return cur


def _approval_status(cca_id: Any) -> Optional[str]:
    from agentic_core.api import change_control as CC
    c = CC._load_change(cca_id) if isinstance(cca_id, str) and CC._valid_cca_id(cca_id) else None
    return c.get("status") if isinstance(c, dict) else None


def recheck(owner: str, run_id: str, *, executor: str = EXECUTOR) -> Dict[str, Any]:
    """The ONLY way a paused run goes on: the run's open interrupt's approval read; when a PERSON has approved it, their
    exact decision claimed (single use) and CUSTOM ws.resumed written; when a person declined it, the run ends. Anything
    a page or a peer sends with the request (an "approved") is not read: it decides nothing."""
    from agentic_core.ops import approvals
    it = _open_interrupt(owner, run_id)
    if it is None:
        return {"resumed": False, "status": L.status(owner, run_id), "why": "the run waits for no decision"}
    cid = it["approval_id"]
    st = _approval_status(cid)
    if st == "rejected":
        _end(owner, run_id, "a person declined the run's interrupt", "declined")
        return {"resumed": False, "status": L.status(owner, run_id), "why": "a person declined it"}
    if st != "approved":
        return {"resumed": False, "status": L.status(owner, run_id),
                "why": "waiting for a person's decision of the run's approval", "approval_id": cid}
    args = interrupt_args(run_id, it.get("reason") or "")
    env = approvals.machine_environment()[0]
    try:
        approvals.claim_exact({"action_id": "agui.interrupt", "targets": [run_id], "args": args,
                               "approval_id": cid,
                               "digest": approvals.execution_digest("agui.interrupt", [run_id], args, env),
                               "executor": executor})
    except approvals.Refused as r:
        return {"resumed": False, "status": L.status(owner, run_id), "why": f"refused: {r.code}: {r.reason}"}
    L.append(owner, run_id, "CUSTOM", name="ws.resumed", value={"approval_id": cid})
    return {"resumed": True, "status": L.status(owner, run_id)}


# ── the routes (the platform's own app; each the caller's own runs only) ─────────────────────────────────────────
def _reach(user: Any, run_id: str) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
    """(owner, first row) of the caller's own run, or (None, None) for anything else (one answer for all)."""
    owner = L.owner_of(user)
    if owner is None:
        return None, None
    try:
        h = L.header(owner, run_id)
    except L.Unknown:
        return None, None
    if h.get("entity") is not None:
        from agentic_core.auth import owner_ids
        if not owner_ids.may(user, h["entity"]):
            return None, None
    return owner, h


def _last_event_id(incoming: Request) -> Tuple[Optional[int], Optional[str]]:
    raw = incoming.headers.get("last-event-id")
    if raw is None or raw == "":
        return 0, None
    if not raw.isdigit() or len(raw) > 9:
        return None, "Last-Event-ID is a run's event id (a whole number)"
    return int(raw), None


@router.get("/runs/{run_id}/events")
async def run_events(run_id: str, request: Request, user: dict | None = Depends(get_current_user)):
    """The caller's own run from after Last-Event-ID (0 when not sent): each event once, then the live run's new ones.
    Another owner's run, another entity's, and an id that names nothing are one 404."""
    from starlette.responses import StreamingResponse
    owner, h = _reach(user, run_id)
    if owner is None:
        return JSONResponse(UNKNOWN, status_code=404)
    after, bad = _last_event_id(request)
    if bad:
        return JSONResponse({"detail": bad}, status_code=422)
    return StreamingResponse(read_run(owner, run_id, after or 0), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", ANSWER_HEADER: "1"})


@router.post("/runs/{run_id}/stop")
async def run_stop(run_id: str, user: dict | None = Depends(get_current_user)):
    """Stop the caller's own live run (a person's stop on the page): RUN_ERROR "stopped" ends it."""
    owner, h = _reach(user, run_id)
    if owner is None:
        return JSONResponse(UNKNOWN, status_code=404)
    task = (_LIVE.get(run_id) or {}).get("task")
    stopped = stop(owner, run_id)
    if stopped:
        if task is not None:
            try:
                await asyncio.wait_for(asyncio.shield(task), timeout=5)
            except (asyncio.CancelledError, asyncio.TimeoutError, Exception):   # noqa: BLE001 - ended either way
                pass
    return {"stopped": stopped, "status": L.status(owner, run_id)}


@router.post("/runs/{run_id}/resume")
async def run_resume(run_id: str, user: dict | None = Depends(get_current_user)):
    """A page's request to go on after an interrupt: a RE-CHECK of the person's decision, never a decision itself (what
    the request carries is not read)."""
    owner, h = _reach(user, run_id)
    if owner is None:
        return JSONResponse(UNKNOWN, status_code=404)
    return recheck(owner, run_id)
