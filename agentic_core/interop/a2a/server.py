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
answers as server-sent events: the task's state now, then the stream ends (the event writer and resubscribe are
AP-14's and AP-10's). Every answer is checked against the vendored A2A schema as the request was (types.
vendored_refusal): while the schema is pending (the Owner's sitting (1)), every method answers that it is pending.

Nothing here connects outward, approves, pays, publishes or changes a person's records. Nothing a peer sends is
echoed back or reaches a model."""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List

from agentic_core.interop.a2a import http_json as H
from agentic_core.interop.a2a import jsonrpc as J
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
    """message/stream: as message/send, answered as server-sent events (the task's state now; then the stream ends)."""
    from starlette.responses import Response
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
    if not isinstance(v, dict):
        return v
    payload = ({"jsonrpc": "2.0", "id": call.rpc_id, "result": {"task": v}} if call.binding == J.BINDING
               else {"task": v})
    return Response("data: " + json.dumps(payload, separators=(",", ":")) + "\n\n", media_type="text/event-stream",
                    headers={"Cache-Control": "no-store"})


@admitted("A2A", "tasks/get")
async def rpc_get(call, identity, admission=None):
    """tasks/get: the caller's own task; another's, or none, is the unknown-task answer."""
    rec = TK.get(identity["peer_id"], call.params["id"])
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
    v = _task_answer(call, rec)
    return v if not isinstance(v, dict) else call.result(v)


METHODS = {"message/send": rpc_send, "message/stream": rpc_stream, "tasks/get": rpc_get, "tasks/list": rpc_list,
           "tasks/cancel": rpc_cancel}


async def dispatch(call: Any, identity: Dict[str, Any], admission: Any):
    """THE ONE DISPATCHER of both bindings: authorisation after parsing, then the method's own handler."""
    from agentic_core.interop import peer_auth
    owner = None
    if call.operation in ("tasks/get", "tasks/cancel"):
        with TK._locked() as d:
            t = next((x for x in d["tasks"] if x.get("id") == call.params.get("id")), None)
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
            Route(BASE + "/tasks", peer_checked(_rest("tasks/list")), methods=["GET"])]
