"""W3306 (AP-07, P17.7; merged round G26) - A2A's HTTP+JSON BINDING: the operation in the path.

The routes (server.routes(), under the listener's /interop/v1/a2a):
  POST /message:send        message/send     body: SendMessageRequest
  POST /message:stream      message/stream   body: SendMessageRequest (answered as server-sent events)
  GET  /tasks/{id}          tasks/get        query: historyLength
  GET  /tasks               tasks/list       query: contextId, status, pageSize, pageToken
  POST /tasks/{id}:cancel   tasks/cancel     body: {} or {metadata}

parser(operation) gives the parser @admitted calls for one route: it reads the request into the same Call the JSON-RPC
binding makes (jsonrpc.Call), so ONE DISPATCHER (server.py) serves both bindings and every check is the same. A
parser is never a handler: it runs nothing. The A2A-Version header is required as in the JSON-RPC binding. gRPC is not
built (the register's row says so).

Nothing here listens, connects, stores or reaches a model."""
from __future__ import annotations

import urllib.parse
from typing import Any, Callable, Dict

from agentic_core.interop.a2a import jsonrpc as J
from agentic_core.interop.a2a import types as T

BINDING = "HTTP+JSON"
QUERY_KEYS = {"tasks/get": ("historyLength",), "tasks/list": ("contextId", "status", "pageSize", "pageToken")}


def _query(incoming: Any, operation: str) -> Dict[str, Any]:
    raw = str(getattr(getattr(incoming, "url", None), "query", "") or "")
    if len(raw) > 1024:
        raise T.Invalid("invalid_request", "the query is too long")
    pairs = urllib.parse.parse_qsl(raw, keep_blank_values=True, max_num_fields=8)
    out: Dict[str, Any] = {}
    for k, v in pairs:
        if k not in QUERY_KEYS.get(operation, ()):
            continue                                     # an unknown query member is ignored (never read)
        if k in out:
            raise T.Invalid("invalid_request", "a query names one member twice")
        if k in ("historyLength", "pageSize"):
            if not v.isdigit() or len(v) > 4:
                raise T.Invalid("invalid_params", f"{k} is a whole number")
            out[k] = int(v)
        else:
            out[k] = v
    return out


def parser(operation: str) -> Callable[[Any, bytes], J.Call]:
    """The parser of one HTTP+JSON route (never a handler: it runs nothing)."""
    def parse(incoming: Any, body: bytes) -> J.Call:
        call = J.Call(BINDING, operation=operation)
        try:
            bad = J.version_refusal(dict(getattr(incoming, "headers", {}) or {}))
            if bad is not None:
                raise bad
            if operation in ("message/send", "message/stream"):
                params: Any = T.loads(body)
            elif operation == "tasks/resubscribe":
                from agentic_core.interop.a2a import stream as ST
                if body.strip():
                    raise T.Invalid("invalid_request", "a resubscribe carries no body")
                params = {"id": (getattr(incoming, "path_params", {}) or {}).get("task_id")}
                call.last_event_id = ST.last_event_id(dict(getattr(incoming, "headers", {}) or {}))
            elif operation == "push/set":
                params = T.loads(body)
                if not isinstance(params, dict):
                    raise T.Invalid("invalid_params", "the body is an object")
                params = {"taskId": (getattr(incoming, "path_params", {}) or {}).get("task_id"),
                          "pushNotificationConfig": params.get("pushNotificationConfig", params)}
            elif operation == "tasks/cancel":
                params = T.loads(body) if body.strip() else {}
                if not isinstance(params, dict):
                    raise T.Invalid("invalid_params", "the body is an object")
                params = {"id": (getattr(incoming, "path_params", {}) or {}).get("task_id"),
                          **({"metadata": params["metadata"]} if params.get("metadata") is not None else {})}
            elif operation == "tasks/get":
                if body:
                    raise T.Invalid("invalid_request", "a GET carries no body")
                params = {"id": (getattr(incoming, "path_params", {}) or {}).get("task_id"),
                          **_query(incoming, operation)}
            else:
                if body:
                    raise T.Invalid("invalid_request", "a GET carries no body")
                params = _query(incoming, operation)
            call.params = J.params_for(operation, params)
            J.fill(call)
        except T.Invalid as e:
            call.error = e
        return call
    parse.__name__ = "parse_" + operation.replace("/", "_")
    return parse
