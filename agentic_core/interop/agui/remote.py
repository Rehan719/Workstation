"""W3317 (AP-18, P17.17; merged round G21) - THE AG-UI REMOTE LISTENER, for an outside frontend: built, and OFF.

routes() is EMPTY unless AGUI_LISTEN is exactly "true" (a protected setting, among contain.SWITCHES, off at launch:
OD-P3, decision C13; only the Owner switches it on, P17.37). G13's listener app takes these routes only then, so with
the switch off every AG-UI path on the listener is 404. The listener never starts while sign-in is off (OD-P2a,
decision C7) and, with AGUI_LISTEN on, binds ONLY a loopback address (127.0.0.1 or ::1; listener_app.start_refusal:
no terminal choice widens it for AG-UI).

EVERY ROUTE: listener_app.peer_checked (the Ed25519 request signature, whatever AUTH_ENABLED says: unsigned -> 401),
then @admitted with this binding's parser (the body read and bounded first, then THE ONE ADMISSION ORDER with the
operation, entity, key and digest the request names), then peer_auth.authorize_peer, then the handler.

THE OPERATIONS
  agui.run      POST /interop/v1/agui/run: a run THE PEER STARTS UNDER ITS DELEGATION ONLY (x-ws-delegation: a
                person's root, or a narrowing of it, bound to this exact run's digest; admit's delegation step), the
                single-use delegation taken and the N04 job agui.run enqueued (its switch auto_agui_run the
                Owner's, off). The same request again is the same run, not a second one. The run is the PEER'S: kept in its own folder of the run log (log.peer_owner), never an
                account's. Answered with the run's events so far.
  agui.events   GET /interop/v1/agui/runs/{run_id}/events: the peer's OWN run from after Last-Event-ID; another
                peer's run, or none, is one answer, byte for byte (404 "no such run").
  agui.resume   POST /interop/v1/agui/runs/{run_id}/resume: a RE-CHECK (adapter.recheck): the run goes on only when a
                PERSON has decided its W2111 agui.interrupt approval; the peer's own "approved" decides nothing.

THE INBOUND FIELDS (S-3), read by parse_run before anything is admitted:
  tools            client-declared tools are REFUSED (400): a tool runs only as this platform declares it;
  messages         ONLY THE NEWEST user message is taken (its text, at most MESSAGE_CAP); every earlier message
                   (an assistant's or a tool's turn the client could make up) is ignored: the earlier turns come
                   from the server's own log of the thread (MESSAGES_SNAPSHOT);
  context, forwardedProps   DROPPED (never kept, never read, never sent on);
  state            never accepted: the server is authoritative;
  and what is taken is peer_material: kept in the peer's run, never echoed to another, never to a model.

THE RUNNER (G86, FU-2881): run_job(), the agui.run kind's in agentic_core/organism/jobs.py, leased only while the Owner's
switch is on. The run is found by the job its log names; its admission is read again (admit's replay of the very key
and digest) and every event is written through log.append inside admit.run: the peer's trust, the chain, the stop and
the registration the run runs (admit.RUNS: protocol_agui_run) are read before each. The job's limits are inside its
delegation's ceilings (delegation.carried). The model step is A2A's (a2a/tasks.ask_gateway): only through the gateway,
which refuses peer material, so the run then says in the platform's own fixed words that no model was asked
(TEXT_MESSAGE_*) and ends RUN_ERROR. TOOLS is empty: this platform declares no tool for a peer's run, so no TOOL_CALL is
written. An answer made from peer material is peer material, withheld until the Owner rules what class it carries.

Nothing here connects outward, approves, pays, publishes or changes a person's records."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from agentic_core.interop.admit import admitted
from agentic_core.interop.agui import adapter as AD
from agentic_core.interop.agui import events as E
from agentic_core.interop.agui import log as L

SWITCH = "AGUI_LISTEN"
BASE = "/interop/v1/agui"
NAMESPACE = "AG_UI"
RUN = "agui.run"
EVENTS = "agui.events"
RESUME = "agui.resume"
JOB_KIND = "agui.run"
MESSAGE_CAP = 16 * 1024
TOOLS_REFUSED = "refused: client-declared tools are never taken (S-3): a tool runs only as this platform declares it"
QUEUED = "the run waits for its job (agui.run), which runs only while the Owner's switch is on; nothing has run"
#  G86 (FU-2881) - the runner's own words; the tools this platform declares for a peer's run (none)
TOOLS: tuple = ()
NOT_ASKED = ("This run was approved by a person and carried out. Its material comes from outside this platform, and no "
             "model on this platform was asked to read it, so there is no answer.")
UNANSWERED = "the run ended without an answer: no model was asked to read material from outside this platform"
WITHHELD = "the run ended without an answer: an answer made from a peer's material never leaves this platform"
STOPPED = "the run was stopped by this platform before it ended"
JOB_ENDED = "the run's job ended without it"
OPEN_WAIT = 5.0
OPEN_POLL = 0.05
INPUT_KEYS = ("threadId", "runId", "state", "messages", "tools", "context", "forwardedProps", "resume", "ws_entity")


@dataclass
class Call:
    """One request as this binding read it (the shape admit's parser form takes)."""
    operation: Optional[str] = None
    params: Dict[str, Any] = field(default_factory=dict)
    entity: Optional[str] = None
    client_key: Optional[str] = None
    digest: Optional[str] = None
    job_kind: Optional[str] = None
    error: Optional[Dict[str, Any]] = None

    def refusal(self, status: int, code: str, text: str, retry_after: Optional[int] = None):
        from starlette.responses import JSONResponse
        headers = {"Retry-After": str(retry_after)} if retry_after else None
        return JSONResponse({"detail": text, "code": code}, status_code=status, headers=headers)

    def error_answer(self, e: Dict[str, Any]):
        return self.refusal(int(e.get("status", 400)), str(e.get("code", "invalid")), str(e.get("text", "invalid")))


def _bad(op: str, text: str, status: int = 400, code: str = "invalid_params") -> Call:
    return Call(operation=op, error={"status": status, "code": code, "text": text})


def _once(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    out = dict(pairs)
    if len(out) != len(pairs):                      # G44b's review 1: a member named twice is no JSON a peer may send
        raise ValueError("a member named twice")
    return out


def _json(body: bytes) -> Any:
    try:
        return json.loads(body.decode("utf-8"), parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)),
                          object_pairs_hook=_once)
    except (UnicodeDecodeError, ValueError):
        return None


def newest_user_message(messages: Any) -> Optional[Dict[str, Any]]:
    """The newest message of role "user" (its id and its text), or None. Every other message is ignored."""
    if not isinstance(messages, list):
        return None
    for m in reversed(messages):
        if isinstance(m, dict) and m.get("role") == "user":
            text = m.get("content")
            if isinstance(text, list):                    # content parts: the text parts only
                text = "".join(p.get("text", "") for p in text if isinstance(p, dict) and p.get("type") == "text")
            if not isinstance(text, str) or not text.strip():
                return None
            mid = m.get("id") if isinstance(m.get("id"), str) and E.ID.match(m.get("id")) else None
            return {"id": mid, "role": "user", "content": text[:MESSAGE_CAP]}
    return None


def run_digest(thread_id: str, message: Dict[str, Any], entity: Optional[str]) -> str:
    """The sha256 a person's delegation for this run is bound to: the thread, the newest user message as taken, the
    entity (RFC 8785 JSON, W2111's digest)."""
    from agentic_core.ops import approvals
    return approvals.digest({"threadId": thread_id, "message": {"role": "user", "content": message["content"]},
                             "entity": entity})


def parse_run(incoming: Any, body: bytes) -> Call:
    """RunAgentInput read (S-3): tools refused; only the newest user message taken; context and forwardedProps
    dropped; state never accepted. Runs nothing."""
    d = _json(body)
    if not isinstance(d, dict):
        return _bad(RUN, "the body is a JSON object (RunAgentInput)")
    if d.get("tools"):
        return _bad(RUN, TOOLS_REFUSED, 400, "tools_refused")
    tid = d.get("threadId")
    if not isinstance(tid, str) or not E.ID.match(tid):
        return _bad(RUN, "threadId is an id")
    msg = newest_user_message(d.get("messages"))
    if msg is None:
        return _bad(RUN, "a run takes the newest user message, and there is none")
    ent = d.get("ws_entity")
    if ent is not None:
        from agentic_core.interop.delegation import ENTITY
        if not isinstance(ent, str) or not ENTITY.match(ent):
            return _bad(RUN, "ws_entity names an entity id")
    rid = d.get("runId")
    key = rid if isinstance(rid, str) and E.ID.match(rid) else (msg.get("id") or None)
    params = {"threadId": tid, "message": msg,
              "ignored": max(0, len(d.get("messages") or []) - 1) if isinstance(d.get("messages"), list) else 0,
              "dropped": sorted(k for k in ("context", "forwardedProps", "state") if k in d)}
    return Call(operation=RUN, params=params, entity=ent, client_key=key, digest=run_digest(tid, msg, ent),
                job_kind=JOB_KIND)


def _path_run_id(incoming: Any) -> Optional[str]:
    rid = (getattr(incoming, "path_params", None) or {}).get("run_id")
    return rid if isinstance(rid, str) else None


def parse_events(incoming: Any, body: bytes) -> Call:
    raw = incoming.headers.get("last-event-id")
    after = 0
    if raw not in (None, ""):
        if not str(raw).isdigit() or len(str(raw)) > 9:
            return _bad(EVENTS, "Last-Event-ID is a run's event id (a whole number)", 422)
        after = int(raw)
    from agentic_core.interop.admit import body_digest
    return Call(operation=EVENTS, params={"run_id": _path_run_id(incoming), "after": after},
                digest=body_digest(body or b""))


def parse_resume(incoming: Any, body: bytes) -> Call:
    """The body is never read as a decision (whatever it says): only bounded, as every body is."""
    from agentic_core.interop.admit import body_digest
    return Call(operation=RESUME, params={"run_id": _path_run_id(incoming)}, digest=body_digest(body or b""))


def _unknown():
    from starlette.responses import JSONResponse
    return JSONResponse(AD.UNKNOWN, status_code=404)


def _authorized(identity: Dict[str, Any], call: Call):
    from agentic_core.interop import peer_auth
    why = peer_auth.authorize_peer(identity, call.operation, call.entity)
    if why is None:
        return None
    if why[0] == 404:
        return _unknown()
    return call.refusal(why[0], "refused", why[1])


def history(owner: str, thread_id: str) -> List[Dict[str, Any]]:
    """The thread's earlier turns FROM THE SERVER'S OWN LOG: each earlier run's taken user message, in order (nothing a
    client sent as an earlier turn is ever read)."""
    out: List[Dict[str, Any]] = []
    for h in L.runs(owner):
        if h.get("thread_id") != thread_id:
            continue
        for _i, ev in L.events(owner, h["run_id"]):
            if ev.get("type") == "MESSAGES_SNAPSHOT" and ev.get("messages"):
                out.append(dict(ev["messages"][-1]))
                break
    return out


@admitted(NAMESPACE, parse_run)
async def run_route(request, identity, body, admission=None, call=None):
    """POST /interop/v1/agui/run: a run under the peer's delegation (admitted: the delegation taken, the job queued)."""
    from starlette.responses import StreamingResponse
    bad = _authorized(identity, call)
    if bad is not None:
        return bad
    owner = L.peer_owner(identity["peer_id"])
    job = getattr(admission, "job", None)
    #  G86: the same request again (admit's replay) is the same run, never a second one
    h = (run_of_job(owner, job) if getattr(admission, "replay", False) else None) or _open(owner, call, job)
    return StreamingResponse(AD.read_run(owner, h["run_id"], 0), media_type="text/event-stream",
                             headers={"Cache-Control": "no-store", AD.ANSWER_HEADER: "1", AD.RUN_HEADER: h["run_id"]})


def _open(owner: str, call: Call, job: Any) -> Dict[str, Any]:
    """The admitted run opened in the peer's log: the thread's earlier turns, the message taken, the job it waits for."""
    earlier = history(owner, call.params["threadId"])
    h = L.open_run(owner, route=BASE + "/run", entity=call.entity, thread_id=call.params["threadId"],
                   data_class="peer_material", producer="job")
    msg = {k: v for k, v in call.params["message"].items() if v is not None}
    L.append(owner, h["run_id"], "MESSAGES_SNAPSHOT", messages=earlier + [msg])
    L.append(owner, h["run_id"], "CUSTOM", name="ws.queued",
             value={"job": job, "why": QUEUED, "client_key": call.client_key,
                    "ignored_messages": call.params["ignored"], "dropped": call.params["dropped"]})
    return h


@admitted(NAMESPACE, parse_events)
async def events_route(request, identity, body, admission=None, call=None):
    """GET /interop/v1/agui/runs/{run_id}/events: the peer's own run after Last-Event-ID; anything else 404."""
    from starlette.responses import StreamingResponse
    bad = _authorized(identity, call)
    if bad is not None:
        return bad
    owner = L.peer_owner(identity["peer_id"])
    try:
        L.header(owner, call.params["run_id"])
    except L.Unknown:
        return _unknown()
    settle(owner, call.params["run_id"])
    return StreamingResponse(AD.read_run(owner, call.params["run_id"], call.params["after"]),
                             media_type="text/event-stream", headers={"Cache-Control": "no-store",
                                                                      AD.ANSWER_HEADER: "1"})


@admitted(NAMESPACE, parse_resume)
async def resume_route(request, identity, body, admission=None, call=None):
    """POST /interop/v1/agui/runs/{run_id}/resume: a re-check of a person's decision; the peer's word decides
    nothing."""
    from starlette.responses import JSONResponse
    bad = _authorized(identity, call)
    if bad is not None:
        return bad
    owner = L.peer_owner(identity["peer_id"])
    try:
        L.header(owner, call.params["run_id"])
    except L.Unknown:
        return _unknown()
    return JSONResponse(AD.recheck(owner, call.params["run_id"], executor="interop.agui.remote"))


# ── G86 (FU-2881): the agui.run job's runner ────────────────────────────────────────────────────────────────────────
def queued(owner: str, run_id: str) -> Dict[str, Any]:
    """What the run's log says of its job (its ws.queued event's value), or {}."""
    return next((dict(ev["value"]) for _i, ev in L.events(owner, run_id)
                 if ev.get("type") == "CUSTOM" and ev.get("name") == "ws.queued"), {})


def run_of_job(owner: str, job_id: Any) -> Optional[Dict[str, Any]]:
    """The first row of the run that names this job in its log (with its ws.queued value as "queued"), or None."""
    if not job_id:
        return None
    for h in L.runs(owner):
        try:
            q = queued(owner, h["run_id"])
        except L.Unknown:
            continue
        if q.get("job") == job_id:
            return {**h, "queued": q}
    return None


def settle(owner: str, run_id: str) -> None:
    """A run whose job ended without writing its ending (cancelled, abandoned, its process killed) is ended here."""
    from agentic_core.organism import jobs
    if L.status(owner, run_id) != "running":
        return
    jid = queued(owner, run_id).get("job")
    j = jobs.fold(jobs.read_rows()).get(jid) if jid else None
    if j is not None and j["state"] not in ("queued", "leased"):
        AD._end(owner, run_id, JOB_ENDED, "job_ended")


def undeclared(kind: str, fields: Dict[str, Any]) -> bool:
    """Whether this event is a tool call this platform does not declare for a peer's run (TOOLS; there is none)."""
    return kind.startswith("TOOL_CALL") and fields.get("toolCallName") not in TOOLS


async def _opened(owner: str, job_id: str) -> Dict[str, Any]:
    """The job's run. The route opens it just after its admission enqueued the job, so it is waited for, briefly."""
    import asyncio
    import time
    t0 = time.monotonic()
    while True:
        h = run_of_job(owner, job_id)
        if h is not None:
            return h
        if time.monotonic() - t0 >= OPEN_WAIT:
            raise L.Unknown("no run names this job")
        await asyncio.sleep(OPEN_POLL)


def _readmitted(peer_id: str, job: Dict[str, Any], owner: str, h: Dict[str, Any]) -> tuple:
    """The run's admission read again: the act rebuilt from the run's own log (its digest recomputed from the message as
    taken), admitted by replay only. An act that is not the one admitted is refused by its digest or its job."""
    from agentic_core.interop import admit as ADM
    msg = next((ev["messages"][-1] for _i, ev in L.events(owner, h["run_id"])
                if ev.get("type") == "MESSAGES_SNAPSHOT" and ev.get("messages")), None)
    if msg is None:
        raise ADM.Refused("revalidation", "the run holds no message")
    adm = ADM.admit({"protocol": NAMESPACE, "operation": RUN, "ingress": "listener", "peer_id": peer_id,
                     "data_class": "peer_material", "payload_digest": run_digest(h["thread_id"], msg, h.get("entity")),
                     "entity": h.get("entity"), "delegation_id": job["commission_id"],
                     "client_key": h["queued"].get("client_key"), "job_kind": JOB_KIND})
    if isinstance(adm, ADM.Refused):
        raise adm
    if not adm.replay or adm.job != job["id"]:
        raise ADM.Refused("revalidation", "the run's admission is not this job's")
    return adm, msg


async def run_job(job: Dict[str, Any], check: Any) -> str:
    """The agui.run runner (see the module): one admitted run, every event through log.append inside admit.run. Whatever
    fails, the run's ending is written (an ending only narrows), and the failure is the job's."""
    from agentic_core.ai import data_class as dc
    from agentic_core.interop import admit as ADM, delegation as D
    from agentic_core.interop.a2a import tasks as TK
    peer_id = next((str(r.get("holder")) for r in D.rows() if r.get("id") == job.get("commission_id")), "")
    owner = L.peer_owner(peer_id)
    h = await _opened(owner, job["id"])
    rid = h["run_id"]
    try:
        check()
        D.carried(job)
        if L.status(owner, rid) != "running":
            raise L.Ended("the run has ended or waits for a person")
        adm, msg = _readmitted(peer_id, job, owner, h)

        def write(kind: str, **fields: Any) -> None:
            check()
            if undeclared(kind, fields):
                raise PermissionError(TOOLS_REFUSED)
            ADM.run(adm, lambda: L.append(owner, rid, kind, **fields), presented_peer=peer_id)

        def say(text: str, part: str = "-answer") -> None:
            mid = rid + part
            write("TEXT_MESSAGE_START", messageId=mid, role="assistant")
            write("TEXT_MESSAGE_CONTENT", messageId=mid, delta=text)
            write("TEXT_MESSAGE_END", messageId=mid)

        #  G190 (FU-3610) - help first, for the person behind the peer (agentic_core/help_first.py): the platform's own
        #  reviewed words, nothing made from the peer's; where they say it plainly, nothing else is asked or answered
        from agentic_core import help_first
        helped, only = help_first.beside_text(str(msg.get("content") or ""))
        if helped:
            say(helped, "-help")
        if only:
            write("RUN_FINISHED", threadId=h["thread_id"], runId=rid, outcome={"type": "success"})
            return f"{rid}: answered"
        check(tool_calls=1)
        out = await TK.ask_gateway(adm, str(msg.get("content") or ""), JOB_KIND)
        check(tool_calls=1)
        if not out["ran"]:
            say(NOT_ASKED)
            write("RUN_ERROR", message=UNANSWERED, code="not_answered")
            raise PermissionError(str(out["why"])[:200])
        answer = str((out.get("out") or {}).get("output") or "")
        if not answer or not dc.preflight(f"peer:{peer_id}", TK.ANSWER_CLASS).get("send"):
            write("RUN_ERROR", message=WITHHELD, code="withheld")
            raise PermissionError(TK.KEPT_ANSWER)
        say(answer)
        write("RUN_FINISHED", threadId=h["thread_id"], runId=rid, outcome={"type": "success"})
        return f"{rid}: answered"
    except BaseException as e:
        #  a refusal, a stop, a limit or the process ending: the run's ending is written, if it has none
        #  (in fixed words: why the platform stopped it is the job's reason, never the peer's to read)
        AD._end(owner, rid, f"refused at {e.step}" if isinstance(e, ADM.Refused) else STOPPED, "stopped")
        raise


def routes(environ: Any = None) -> List[Any]:
    """The AG-UI routes for the listener app: NONE unless AGUI_LISTEN is exactly "true"."""
    env = os.environ if environ is None else environ
    if str(env.get(SWITCH) or "") != "true":
        return []
    from starlette.routing import Route
    from agentic_core.interop.listener_app import peer_checked
    return [Route(BASE + "/run", peer_checked(run_route), methods=["POST"]),
            Route(BASE + "/runs/{run_id}/events", peer_checked(events_route), methods=["GET"]),
            Route(BASE + "/runs/{run_id}/resume", peer_checked(resume_route), methods=["POST"])]
