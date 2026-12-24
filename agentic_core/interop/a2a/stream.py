"""W3309 (AP-10, P17.10; merged round G32) - A2A STREAMING WITH EVENT IDS, AND RESUBSCRIBE.

THE EVENT LOG (folded into AP-14's writer: merged round G73, FU-2853). Each task a peer proposed (interop/a2a/tasks.py)
has its events written through AG-UI's one event writer (interop/agui/log.py append, built by events.make): the task's
own run in that durable log, under the peer's folder (log.peer_owner: "p-" and a digest of the peer's id, never the id),
opened at the task's first event (the run's id kept in the task's record as event_run). Each A2A event is one CUSTOM
event "ws.a2a" whose value is {"n": 1, 2, 3 ... (monotonically increasing, never reused: the stream's id), "kind":
"task" | "status" | "artifact", "state", "artifact_id", "at"}. observe() appends: the first event is the task as
proposed; a later one is written when the task's A2A state (tasks.state_of: its record and its N04 job) differs from
the last one logged, and one for each artifact this platform put on the task that the log has not yet named; a
terminal state also ends the run (RUN_FINISHED). An event is written ONCE, with what was true when it was written, so a
replay answers the same bytes every time. The log's bounds, retention and sweep are AP-14's (10,000 events or 16 MB a
run, KEEP_DAYS from its start): past a bound the writer ends the run and writes nothing more (the stream answers what
was kept); once the run is no longer kept (swept, or past its period), a resubscribe is refused (never answered with a
gap: "no loss"). The task store keeps only the cursor (event_next, event_state, event_artifacts, event_run): no second
log.

THE STREAM. message/stream answers every event of the task, each as one server-sent event carrying its id ("id: n").
tasks/resubscribe (A2A 1.0's SubscribeToTask) answers the events AFTER the Last-Event-ID the caller names (the SSE
header), so a caller whose stream dropped after event k is answered exactly k+1 onward: no loss and no duplicate
(P17.10 ACCEPT 3). Every task waits for a person first (decision C6), so a stream answers the log as it stands and
ends; the caller resubscribes for what came after. The writer and the durable log are AP-14's (P17.14); this module
keeps only the A2A shape of each event and the stream's ids.

THE CLIENT'S SIDE. parse() reads a peer's answer of server-sent events, bounded (at most EVENTS_CAP events; each data
line read by types.loads); an event the stream did not finish (no blank line after it: the stream was cut) is NOT
taken, so the caller resumes from the last whole event it holds. What a peer streams is peer_material: kept, fenced,
never an instruction, never to a model.

Nothing here listens, connects, approves or reaches a model."""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Tuple

from agentic_core.interop.a2a import types as T

EVENTS_CAP = 256
LAST_EVENT_HEADER = "last-event-id"
GONE = "refused: the events after that id are no longer kept, so the stream cannot be resumed without a gap"
KINDS = ("task", "status", "artifact")
#  the vendored schema's name for each event's payload (types.DEFS)
DEF_OF = {"task": "Task", "status": "TaskStatusUpdateEvent", "artifact": "TaskArtifactUpdateEvent"}


class Refused(Exception):
    def __init__(self, status: int, code: str, text: str) -> None:
        super().__init__(text)
        self.status, self.code, self.text = status, code, text


def last_event_id(headers: Any) -> Optional[int]:
    """The Last-Event-ID a caller names (a whole number), None when it names none; T.Invalid for anything else."""
    v = None
    for k, x in (headers or {}).items():
        if str(k).lower() == LAST_EVENT_HEADER:
            v = str(x).strip()
    if v in (None, ""):
        return None
    if not v.isdigit() or len(v) > 9:
        raise T.Invalid("invalid_params", "Last-Event-ID is the id of an event this stream gave")
    return int(v)


CUSTOM_NAME = "ws.a2a"


def _owner(rec: Dict[str, Any]) -> str:
    from agentic_core.interop.agui import log as L
    return L.peer_owner(str(rec.get("peer")))


def _append(rec: Dict[str, Any], kind: str, **kw: Any) -> bool:
    """One A2A event written through AP-14's writer (the task's run opened at its first event). False when the run's
    log has ended or is full: nothing more is written for the task (the stream answers what was kept)."""
    from agentic_core.interop.a2a import tasks as TK
    from agentic_core.interop.agui import log as L
    if rec.get("event_closed"):
        return False
    owner = _owner(rec)
    if not rec.get("event_run"):
        h = L.open_run(owner, route="a2a.task", entity=rec.get("entity"), data_class="peer_material",
                       producer="a2a.stream")
        rec["event_run"], rec["event_thread"] = h["run_id"], h["thread_id"]
    n = int(rec.get("event_next") or 1)
    value = {"n": n, "kind": kind, "at": TK._stamp(TK._now()), **kw}
    try:
        L.append(owner, rec["event_run"], "CUSTOM", name=CUSTOM_NAME, value=value)
    except (L.Full, L.Ended, L.Unknown):
        rec["event_closed"] = True
        return False
    rec["event_next"] = n + 1
    if kind != "artifact" and kw.get("state") in T.TERMINAL:
        try:
            L.append(owner, rec["event_run"], "RUN_FINISHED", threadId=rec.get("event_thread"), runId=rec["event_run"],
                     outcome={"type": "success"})
        except (L.Full, L.Ended, L.Unknown):
            pass
        rec["event_closed"] = True
    return True


def _note(rec: Dict[str, Any]) -> bool:
    """Append what the log has not yet said of this record; True when anything was appended."""
    from agentic_core.interop.a2a import tasks as TK
    before = int(rec.get("event_next") or 1)
    st = TK.state_of(rec)
    named = list(rec.get("event_artifacts") or [])
    if before == 1:
        if _append(rec, "task", state=st):
            rec["event_state"] = st
    for a in rec.get("artifacts") or []:
        aid = a.get("artifactId") if isinstance(a, dict) else None
        if aid and aid not in named and _append(rec, "artifact", artifact_id=aid):
            named.append(aid)
    if before != 1 and st != rec.get("event_state"):
        if _append(rec, "status", state=st):
            rec["event_state"] = st
    rec["event_artifacts"] = named
    return int(rec.get("event_next") or 1) != before or bool(rec.get("event_closed"))


def logged(rec: Dict[str, Any]) -> Optional[List[Dict[str, Any]]]:
    """The task's A2A events as AP-14's log holds them, in order; None when its run is no longer kept."""
    from agentic_core.interop.agui import log as L
    if not rec.get("event_run"):
        return []
    try:
        evs = L.events(_owner(rec), rec["event_run"])
    except L.Unknown:
        return None
    return [dict(ev["value"]) for _i, ev in evs
            if ev.get("type") == "CUSTOM" and ev.get("name") == CUSTOM_NAME and isinstance(ev.get("value"), dict)]


def observe(task_id: Any) -> Optional[Dict[str, Any]]:
    """The task's log brought up to date (under the task store's lock); the record, or None for no such task."""
    from agentic_core.interop.a2a import tasks as TK
    with TK._locked() as d:
        rec = next((t for t in d["tasks"] if t.get("id") == task_id), None)
        if rec is None:
            return None
        if _note(rec):
            TK._save(d, rec)
        return dict(rec)


def payload(rec: Dict[str, Any], ev: Dict[str, Any]) -> Dict[str, Any]:
    """One event's StreamResponse, from what the event recorded (never the peer's own message: never echoed)."""
    status = {"state": ev.get("state"), "timestamp": ev.get("at")}
    if ev["kind"] == "task":
        return {"task": {"id": rec["id"], "contextId": rec["context_id"], "status": status, "artifacts": []}}
    if ev["kind"] == "status":
        #  no "final" member (G93, FU-2852): A2A 1.0 has none and its schema refuses it; a terminal state says the end
        return {"statusUpdate": {"taskId": rec["id"], "contextId": rec["context_id"], "status": status}}
    art = next((a for a in rec.get("artifacts") or [] if isinstance(a, dict) and
                a.get("artifactId") == ev.get("artifact_id")), None)
    return {"artifactUpdate": {"taskId": rec["id"], "contextId": rec["context_id"],
                               "artifact": art or {"artifactId": ev.get("artifact_id"), "parts": [{"text": ""}]}}}


def events_after(rec: Dict[str, Any], after: Optional[int]) -> List[Dict[str, Any]]:
    """The events after `after` (all for None), read from AP-14's log; Refused when one of them is no longer kept
    (never a gap)."""
    a = 0 if after is None else after
    if a >= int(rec.get("event_next") or 1):
        raise Refused(400, "invalid_params", "Last-Event-ID names no event of this stream")
    ev = logged(rec)
    if ev is None:
        raise Refused(410, "refused", GONE)
    first = ev[0]["n"] if ev else int(rec.get("event_next") or 1)
    if a + 1 < first:
        raise Refused(410, "refused", GONE)
    return [e for e in ev if e["n"] > a]


def schema_refusal(rec: Dict[str, Any], events: List[Dict[str, Any]]) -> Optional[str]:
    """Each event's payload checked against the vendored schema (types.vendored_refusal), as every answer is."""
    for e in events:
        p = payload(rec, e)
        why = T.vendored_refusal(DEF_OF[e["kind"]], next(iter(p.values())))
        if why is not None:
            return why
    return None


def sse(rec: Dict[str, Any], events: List[Dict[str, Any]], *, jsonrpc_id: Any = None, jsonrpc: bool = False) -> str:
    """The events as server-sent events, each with its id."""
    out = []
    for e in events:
        p = payload(rec, e)
        body = {"jsonrpc": "2.0", "id": jsonrpc_id, "result": p} if jsonrpc else p
        out.append(f"id: {e['n']}\ndata: " + json.dumps(body, separators=(",", ":")) + "\n\n")
    return "".join(out)


# ── the client's side ──────────────────────────────────────────────────────────────────────────────────────────────
def parse(raw: Any) -> Tuple[List[Dict[str, Any]], bool]:
    """A peer's server-sent events read, bounded: ([{"id": n or None, "data": value}], cut). An event the stream did
    not finish is not taken (cut is True): the caller resumes from the last whole event it holds."""
    if not isinstance(raw, (bytes, bytearray)):
        raise T.Invalid("parse", "not a stream of events")
    try:
        text = bytes(raw).decode("utf-8")
    except UnicodeDecodeError:
        raise T.Invalid("parse", "the stream is not UTF-8") from None
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    blocks = text.split("\n\n")
    tail = blocks.pop() if blocks else ""
    cut = tail.strip() != ""
    out: List[Dict[str, Any]] = []
    for b in blocks:
        if not b.strip():
            continue
        if len(out) >= EVENTS_CAP:
            raise T.Invalid("invalid_request", f"a stream holds at most {EVENTS_CAP} events")
        eid: Optional[int] = None
        data: List[str] = []
        for line in b.split("\n"):
            if line.startswith(":"):
                continue
            name, _, value = line.partition(":")
            value = value[1:] if value.startswith(" ") else value
            if name == "id":
                if not value.isdigit() or len(value) > 9:
                    raise T.Invalid("invalid_request", "an event's id is a whole number")
                eid = int(value)
            elif name == "data":
                data.append(value)
        if not data:
            continue
        out.append({"id": eid, "data": T.loads("\n".join(data).encode("utf-8"))})
    ids = [e["id"] for e in out if e["id"] is not None]
    if ids != sorted(set(ids)):
        raise T.Invalid("invalid_request", "a stream's event ids only increase")
    return out, cut


def resume_from(events: List[Dict[str, Any]]) -> Optional[int]:
    """The Last-Event-ID to resubscribe with: the id of the last whole event held (None: none held)."""
    ids = [e["id"] for e in events if e.get("id") is not None]
    return ids[-1] if ids else None
