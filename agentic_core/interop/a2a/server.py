"""W3307 (AP-08, P17.8; merged round G26) - THE A2A SERVER, on G13's listener app, OFF.

routes() is EMPTY unless A2A_LISTEN is exactly "true" (a protected setting, among contain.SWITCHES, off at launch:
OD-P3, decision C13; switched on only by the Owner, P17.37). listener_app.build_app() takes these routes only then,
so with the switch off every A2A path on the listener is 404. The listener itself never starts while sign-in is off
(OD-P2a, decision C7) and binds the loopback (127.0.0.1 or ::1) by default.

EVERY ROUTE: listener_app.peer_checked (the Ed25519 request signature, whatever AUTH_ENABLED says: unsigned -> 401),
then @admitted with the binding's parser (agentic_core/interop/admit.py: the body read and bounded first, then THE ONE
ADMISSION ORDER with the operation the body names: the scoped stop, the listener's switch, the peer on the Owner's
list, its trust scoped by a person to this protocol and operation, the entity in its listed scope, the data class),
then the ONE DISPATCHER (dispatch): peer_auth.authorize_peer(identity, operation, entity, task_owner) after parsing
(B-3: a credential listing only tasks/get calling message/send over JSON-RPC -> 403; an entity in the body outside the
caller's scope -> 403; another caller's task -> the unknown-task answer), then the method handler (rpc_*), itself
@admitted: it runs only with the admission of its own operation for the peer presenting, revalidated as it runs.

THE METHODS: message/send and message/stream PROPOSE a task (tasks.intake: it waits for a person's decision); tasks/get
and tasks/list read the caller's own tasks; tasks/cancel ends the caller's own (its N04 job cancelled). message/stream
answers as server-sent events, each with its id, from the task's event log (G32, W3309: stream.py); tasks/resubscribe
answers the events after the caller's Last-Event-ID; push/set records a push configuration (A2A_PUSH, off; the peer
row's own loopback endpoint only: push.py), and the push receiver is mounted only while A2A_PUSH is "true" too. Every answer is checked against the vendored A2A schema as the request was (types.
vendored_refusal): while the schema is pending (the Owner's sitting (1)), every method answers that it is pending.

Nothing here connects outward, approves, pays, publishes or changes a person's records. Nothing a peer sends is
echoed back or reaches a model."""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List

from agentic_core.interop.a2a import http_json as H
from agentic_core.interop.a2a import jsonrpc as J
from agentic_core.interop.a2a import push as PU
from agentic_core.interop.a2a import stream as ST
from agentic_core.interop.a2a import tasks as TK
from agentic_core.interop.a2a import types as T
from agentic_core.interop.admit import admitted

SWITCH = "A2A_LISTEN"
BASE = "/interop/v1/a2a"


def _schema_refusal(call: Any, defname: str, value: Any):
    why = T.vendored_refusal(defname, value)
    if why is None:
        return None
    if why.startswith("refused: not a "):
        return call.refusal(400, "invalid_params", why)      # the value is not what the vendored schema says
    return call.refusal(503, "unsupported_operation", why)   # the schema itself is pending, missing or not the register's


def _task_answer(call: Any, rec: Dict[str, Any]):
    v = TK.view(rec)
    bad = _schema_refusal(call, "Task", v)
    if bad is not None:
        return bad
    return v


@admitted("A2A", "message/send")
async def rpc_send(call, identity, admission=None):
    """message/send: a task proposed, waiting for a person (or the first task, for a duplicate)."""
    bad = _schema_refusal(call, "Message", call.params["message"])
    if bad is not None:
        return bad
    try:
        rec, made = TK.intake(identity["peer_id"], call)
        if made:
            rec = await TK.file_for_a_person(rec["id"])
    except TK.Refused as r:
        return call.refusal(r.status, r.code, r.text) if r.status not in (400, 404) else \
            call.error_answer(T.Invalid(r.code, r.text, r.status))
    v = _task_answer(call, rec)
    return v if not isinstance(v, dict) else call.result({"task": v})


@admitted("A2A", "message/stream")
async def rpc_stream(call, identity, admission=None):
    """message/stream: as message/send, answered as server-sent events, each with its id (G32, W3309: the task's event
    log, stream.py); the stream ends at the log's end, and tasks/resubscribe resumes after the last id held."""
    bad = _schema_refusal(call, "Message", call.params["message"])
    if bad is not None:
        return bad
    try:
        rec, made = TK.intake(identity["peer_id"], call)
        if made:
            rec = await TK.file_for_a_person(rec["id"])
    except TK.Refused as r:
        return call.refusal(r.status, r.code, r.text) if r.status not in (400, 404) else \
            call.error_answer(T.Invalid(r.code, r.text, r.status))
    return _events(call, rec["id"], None)


def _events(call: Any, task_id: str, after: Any):
    """The task's events after `after` as server-sent events (every payload checked against the vendored schema)."""
    from starlette.responses import Response
    rec = ST.observe(task_id)
    if rec is None:
        return call.error_answer(T.Invalid(TK.UNKNOWN.code, TK.UNKNOWN.text, 404))
    try:
        evs = ST.events_after(rec, after)
    except ST.Refused as r:
        return call.refusal(r.status, r.code, r.text) if r.status != 400 else \
            call.error_answer(T.Invalid(r.code, r.text, r.status))
    why = ST.schema_refusal(rec, evs)
    if why is not None:
        return call.refusal(400 if why.startswith("refused: not a ") else 503,
                            "invalid_params" if why.startswith("refused: not a ") else "unsupported_operation", why)
    return Response(ST.sse(rec, evs, jsonrpc_id=call.rpc_id, jsonrpc=call.binding == J.BINDING),
                    media_type="text/event-stream", headers={"Cache-Control": "no-store"})


@admitted("A2A", "tasks/resubscribe")
async def rpc_resubscribe(call, identity, admission=None):
    """tasks/resubscribe (SubscribeToTask): the caller's own task's events AFTER the Last-Event-ID it names: exactly
    what it missed, no event twice (P17.10 ACCEPT 3)."""
    rec = TK.get(identity["peer_id"], call.params["id"])
    return _events(call, rec["id"], call.last_event_id)


@admitted("A2A", "push/set")
async def rpc_push_set(call, identity, admission=None):
    """push/set (CreateTaskPushNotificationConfig): only while A2A_PUSH is exactly "true", only for the caller's own
    task, only to the peer row's own loopback endpoint (push.configure); the key is answered once."""
    try:
        out = PU.configure(identity["peer_id"], call.params["taskId"], call.params["pushNotificationConfig"]["url"])
    except PU.Refused as r:
        return call.refusal(r.status, r.code, r.text) if r.status != 400 else \
            call.error_answer(T.Invalid(r.code, r.text, r.status))
    bad = _schema_refusal(call, "TaskPushNotificationConfig", out)
    if bad is not None:
        return bad
    return call.result(out)


@admitted("A2A", "tasks/get")
async def rpc_get(call, identity, admission=None):
    """tasks/get: the caller's own task; another's, or none, is the unknown-task answer."""
    rec = TK.get(identity["peer_id"], call.params["id"])
    rec = ST.observe(rec["id"]) or rec
    v = _task_answer(call, rec)
    return v if not isinstance(v, dict) else call.result(v)


@admitted("A2A", "tasks/list")
async def rpc_list(call, identity, admission=None):
    """tasks/list: the caller's own tasks only."""
    out = TK.listing(identity["peer_id"], call.params)
    for t in out["tasks"]:
        bad = _schema_refusal(call, "Task", t)
        if bad is not None:
            return bad
    return call.result(out)


@admitted("A2A", "tasks/cancel")
async def rpc_cancel(call, identity, admission=None):
    """tasks/cancel: the caller's own task ended (its N04 job cancelled, its delegation revoked)."""
    try:
        rec = TK.cancel(identity["peer_id"], call.params["id"])
    except TK.Refused as r:
        return call.error_answer(T.Invalid(r.code, r.text, r.status))
    rec = ST.observe(rec["id"]) or rec
    v = _task_answer(call, rec)
    return v if not isinstance(v, dict) else call.result(v)


METHODS = {"message/send": rpc_send, "message/stream": rpc_stream, "tasks/get": rpc_get, "tasks/list": rpc_list,
           "tasks/cancel": rpc_cancel, "tasks/resubscribe": rpc_resubscribe, "push/set": rpc_push_set}


async def dispatch(call: Any, identity: Dict[str, Any], admission: Any):
    """THE ONE DISPATCHER of both bindings: authorisation after parsing, then the method's own handler."""
    from agentic_core.interop import peer_auth
    owner = None
    if call.operation in ("tasks/get", "tasks/cancel", "tasks/resubscribe", "push/set"):
        tid = call.params.get("taskId") if call.operation == "push/set" else call.params.get("id")
        with TK._locked() as d:
            t = next((x for x in d["tasks"] if x.get("id") == tid), None)
        owner = t.get("peer") if t else None
        if owner is None:
            return call.error_answer(T.Invalid(TK.UNKNOWN.code, TK.UNKNOWN.text, 404))
    why = peer_auth.authorize_peer(identity, call.operation, call.entity, owner)
    if why is not None:
        if why[0] == 404:
            return call.error_answer(T.Invalid(TK.UNKNOWN.code, TK.UNKNOWN.text, 404))
        return call.refusal(why[0], "refused", why[1])
    handler = METHODS.get(call.operation)
    if handler is None:                                  # the parsers name only METHODS; never run anything else
        return call.error_answer(T.Invalid("method_not_found", "no such method", 404))
    try:
        return await handler(call, identity, admission=admission)
    except TK.Refused as r:
        return call.error_answer(T.Invalid(r.code, r.text, r.status))


@admitted("A2A", J.parse)
async def jsonrpc_route(request, identity, body, admission=None, call=None):
    """POST /interop/v1/a2a/rpc: the JSON-RPC binding (every method on one path)."""
    return await dispatch(call, identity, admission)


def _rest(operation: str):
    @admitted("A2A", H.parser(operation))
    async def rest_route(request, identity, body, admission=None, call=None):
        """One HTTP+JSON route (the operation in the path)."""
        return await dispatch(call, identity, admission)
    rest_route.__name__ = "rest_" + operation.replace("/", "_")
    return rest_route


@admitted("A2A", PU.RECEIVE)
async def push_route(request, identity, body, admission=None):
    """POST /interop/v1/a2a/push: a peer's push to this platform (G32, W3309), mounted only while A2A_LISTEN and
    A2A_PUSH are both exactly "true". Behind the peer signature and the one admission order; then the caller's
    authorisation, then the push's own signature, time and nonce (an unsigned or replayed push: 401). What it carries
    is kept on the peer's row as peer_material, fenced: never an instruction, never to a model."""
    from starlette.responses import JSONResponse
    from agentic_core.interop import peer_auth, peers
    why = peer_auth.authorize_peer(identity, PU.RECEIVE)
    if why is not None:
        return JSONResponse({"detail": why[1]}, status_code=why[0])
    bad = PU.switch_refusal() or PU.inbound_refusal(identity["peer_id"], body, dict(request.headers))
    if bad is not None:
        return JSONResponse({"detail": bad}, status_code=401 if bad == PU.UNSIGNED else 403)
    try:
        T.loads(body)
    except T.Invalid as e:
        return JSONResponse({"detail": e.text}, status_code=400)
    peers.record_metadata(identity["peer_id"], "answer", bytes(body).decode("utf-8", "replace"))
    return JSONResponse({"received": True, "data_class": "peer_material"})


def routes(environ: Any = None) -> List[Any]:
    """The A2A routes for the listener app: NONE unless A2A_LISTEN is exactly "true"."""
    env = os.environ if environ is None else environ
    if str(env.get(SWITCH) or "") != "true":
        return []
    from starlette.routing import Route
    from agentic_core.interop.listener_app import peer_checked
    return [Route(BASE + "/rpc", peer_checked(jsonrpc_route), methods=["POST"]),
            Route(BASE + "/message:send", peer_checked(_rest("message/send")), methods=["POST"]),
            Route(BASE + "/message:stream", peer_checked(_rest("message/stream")), methods=["POST"]),
            Route(BASE + "/tasks/{task_id}:cancel", peer_checked(_rest("tasks/cancel")), methods=["POST"]),
            Route(BASE + "/tasks/{task_id}", peer_checked(_rest("tasks/get")), methods=["GET"]),
            Route(BASE + "/tasks", peer_checked(_rest("tasks/list")), methods=["GET"]),
            Route(BASE + "/tasks/{task_id}:subscribe", peer_checked(_rest("tasks/resubscribe")), methods=["POST"]),
            Route(BASE + "/tasks/{task_id}/pushNotificationConfigs", peer_checked(_rest("push/set")),
                  methods=["POST"])] + \
        ([Route(BASE + "/push", peer_checked(push_route), methods=["POST"])]
         if str(env.get(PU.SWITCH) or "") == "true" else [])
