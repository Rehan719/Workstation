"""W3306 (AP-07, P17.7; merged round G26) - A2A's JSON-RPC 2.0 BINDING: one path, the method in the body.

parse(request, body) reads one JSON-RPC request (types.loads: bounded) into a Call, and runs nothing. It is a PARSER,
never a handler: @admitted's wrapper (agentic_core/interop/admit.py) calls it after the peer's signature is verified,
then admits the Call's operation through the one admission order, and only then hands the Call to the server's one
dispatcher (server.py). So authorisation happens after parsing (P17.8's B-3): with JSON-RPC every method posts to one
path, and the path says nothing of what is asked.

A2A 1.0's method names on the wire (WIRE) are mapped to this platform's operation names, the names a peer's listed
methods, its approved trust and a delegation's scope use (message/send, message/stream, tasks/get, tasks/list,
tasks/cancel; G32 adds tasks/resubscribe and push/set). A method this binding knows but does not serve (NOT_SERVED:
reading or deleting a push configuration, and the extended card, which is P17.43's) is answered UnsupportedOperation; any other name is MethodNotFound. Neither ever
executes anything. A batch and a notification (no id) are refused: one call a request, each answered.

THE VERSION: the A2A-Version header names a version the compatibility register accepts (versions.negotiate: 1.0 or
1.0.1); a missing or lower version is refused (no downgrade: a request without it would be read as 0.3).

Nothing here listens, connects, stores or reaches a model."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from agentic_core.interop.a2a import types as T

BINDING = "JSONRPC"
VERSION_HEADER = "a2a-version"
WIRE = {"SendMessage": "message/send", "SendStreamingMessage": "message/stream", "GetTask": "tasks/get",
        "ListTasks": "tasks/list", "CancelTask": "tasks/cancel",
        #  G32 (W3309, P17.10): resubscribe (the stream resumed after a Last-Event-ID) and a push configuration (off
        #  unless A2A_PUSH is exactly "true": push_not_supported otherwise)
        "SubscribeToTask": "tasks/resubscribe", "CreateTaskPushNotificationConfig": "push/set"}
NOT_SERVED = ("GetTaskPushNotificationConfig", "ListTaskPushNotificationConfig", "DeleteTaskPushNotificationConfig",
              "GetExtendedAgentCard")
ENTITY_KEY = "ws_entity"
TRACE_KEY = "ws_trace"


@dataclass
class Call:
    """One request as a binding read it: its operation (this platform's name), its params normalised, the entity it
    names, its idempotency key and digest; or the error that stopped the reading (nothing then runs)."""
    binding: str
    operation: Optional[str] = None
    rpc_id: Any = None
    params: Dict[str, Any] = field(default_factory=dict)
    entity: Optional[str] = None
    client_key: Optional[str] = None
    digest: Optional[str] = None
    error: Optional[T.Invalid] = None
    #  G32 (W3309): the Last-Event-ID a resubscribe names (the SSE header): the events after it are answered
    last_event_id: Optional[int] = None

    def refusal(self, status: int, code: str, text: str, retry_after: Optional[int] = None):
        """The binding's answer for a refusal (an HTTP status, an A2A or JSON-RPC code, a fixed text)."""
        from starlette.responses import JSONResponse
        headers = {"Retry-After": str(retry_after)} if retry_after else None
        num = T.ERRORS.get(code, T.ERRORS["refused"])
        if self.binding == BINDING:
            return JSONResponse({"jsonrpc": "2.0", "id": self.rpc_id, "error": {"code": num, "message": text}},
                                status_code=status, headers=headers)
        return JSONResponse({"error": {"code": num, "message": text}}, status_code=status, headers=headers)

    def error_answer(self, e: T.Invalid):
        """A protocol error (parse, params, method, task not found, not cancelable): JSON-RPC answers it with 200 and
        its code; HTTP+JSON with the status the error names (task not found: 404)."""
        if self.binding == BINDING and e.status in (400, 404):
            return self.refusal(200, e.code, e.text)
        return self.refusal(e.status, e.code, e.text)

    def result(self, value: Any):
        from starlette.responses import JSONResponse
        if self.binding == BINDING:
            return JSONResponse({"jsonrpc": "2.0", "id": self.rpc_id, "result": value})
        return JSONResponse(value)


def version_refusal(headers: Any) -> Optional[T.Invalid]:
    """None when the A2A-Version header names a version the register accepts; else VersionNotSupported."""
    from agentic_core.interop import versions
    v = None
    for k, x in headers.items():
        if str(k).lower() == VERSION_HEADER:
            v = str(x).strip()
    if not v:
        return T.Invalid("version_not_supported", "the A2A-Version header names 1.0 (no lower version is read)")
    if not versions.negotiate(T.NAMESPACE, v).get("ok"):
        return T.Invalid("version_not_supported", "that A2A version is not accepted here (no downgrade)")
    return None


def _entity_of(message: Dict[str, Any]) -> Optional[str]:
    md = message.get("metadata") or {}
    ent = md.get(ENTITY_KEY)
    if ent is None:
        return None
    from agentic_core.interop.delegation import ENTITY
    if not isinstance(ent, str) or not ENTITY.match(ent):
        raise T.Invalid("invalid_params", "ws_entity names an entity id")
    return ent


def fill(call: Call) -> Call:
    """The entity, the key and the digest of a Call whose params are read (both bindings)."""
    if call.operation in ("message/send", "message/stream"):
        msg = call.params["message"]
        call.entity = _entity_of(msg)
        call.client_key = msg["messageId"]
        #  the digest a person's approval is bound to: the message as read (known fields only) and its entity
        call.digest = T.digest({"message": msg, "entity": call.entity})
    elif call.operation in ("tasks/get", "tasks/cancel"):
        call.digest = T.digest({"operation": call.operation, "id": call.params["id"]})
    elif call.operation == "tasks/resubscribe":
        call.digest = T.digest({"operation": call.operation, "id": call.params["id"], "after": call.last_event_id})
    else:
        call.digest = T.digest({"operation": call.operation, "params": call.params})
    return call


def params_for(operation: str, params: Any) -> Dict[str, Any]:
    if operation in ("message/send", "message/stream"):
        return T.send_params(params)
    if operation in ("tasks/get", "tasks/cancel", "tasks/resubscribe"):
        return T.task_params(params)
    if operation == "push/set":
        return T.push_params(params)
    return T.list_params(params)


def parse(incoming: Any, body: bytes) -> Call:
    """A parser (never a handler: it runs nothing). One JSON-RPC request read into a Call, or a Call holding the
    error that stopped it."""
    call = Call(BINDING)
    try:
        env = T.loads(body)
        if isinstance(env, list):
            raise T.Invalid("invalid_request", "a batch is not served: one call a request")
        if not isinstance(env, dict) or env.get("jsonrpc") != "2.0":
            raise T.Invalid("invalid_request", "a JSON-RPC 2.0 request is an object naming jsonrpc 2.0")
        rid = env.get("id")
        if isinstance(rid, bool) or not (isinstance(rid, int) or (isinstance(rid, str) and 1 <= len(rid) <= 128)):
            raise T.Invalid("invalid_request", "every call names its id (a string or a whole number): a notification "
                                               "is not served")
        call.rpc_id = rid
        bad = version_refusal(dict(getattr(incoming, "headers", {}) or {}))
        if bad is not None:
            raise bad
        method = env.get("method")
        if not isinstance(method, str):
            raise T.Invalid("invalid_request", "a call names its method")
        if method in NOT_SERVED:
            raise T.Invalid("unsupported_operation", "that method is not served here")
        if method not in WIRE:
            raise T.Invalid("method_not_found", "no such method")
        call.operation = WIRE[method]
        if call.operation == "tasks/resubscribe":
            from agentic_core.interop.a2a import stream as ST
            call.last_event_id = ST.last_event_id(dict(getattr(incoming, "headers", {}) or {}))
        call.params = params_for(call.operation, env.get("params"))
        fill(call)
    except T.Invalid as e:
        call.error = e
    return call
