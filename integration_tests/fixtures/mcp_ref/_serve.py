"""W2904 (MCP-A04, merged round G10) - the synthetic reference MCP servers' one loop (standard library only).

Each reference server is a stand-in for an outside MCP server, run only by the platform's outbound client through its
fixed launcher (agentic_core/mcp/_launch.py) under the sandbox's block with the network none, and only in tests: no
row of docs/MCP_SERVERS.json is admitted (docs/PERMITTED_USE.json mcp_reference_synthetic, admission false). They
read nothing of a person's and reach no model. Frames are one JSON-RPC 2.0 object a line on stdin and stdout."""
import json
import sys


def _write(obj):
    sys.stdout.write(json.dumps(obj, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def serve(tools, call, other=None):
    """tools(): the tools/list answer's list; call(name, arguments): a tools/call result object. other(method, params,
    task): an answer's result for any other method (G23: tasks/get, tasks/result), or None for "Method not found"; a
    tools/call carrying params.task hands it to call as call(name, arguments, task) when other is given."""
    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            msg = json.loads(raw)
        except ValueError:
            _write({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
            continue
        if not isinstance(msg, dict) or "id" not in msg:
            continue
        mid, method = msg.get("id"), msg.get("method")
        params = msg.get("params") if isinstance(msg.get("params"), dict) else {}
        if method == "tools/list":
            _write({"jsonrpc": "2.0", "id": mid, "result": {"tools": tools()}})
        elif method == "tools/call":
            if other is not None:
                res = call(params.get("name"), params.get("arguments") or {}, params.get("task"))
            else:
                res = call(params.get("name"), params.get("arguments") or {})
            _write({"jsonrpc": "2.0", "id": mid, "result": res})
        elif other is not None and method != "tools/list":
            res = other(method, params)
            if res is None:
                _write({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "Method not found"}})
            else:
                _write({"jsonrpc": "2.0", "id": mid, "result": res})
        else:
            _write({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "Method not found"}})


def text(t, error=False):
    return {"content": [{"type": "text", "text": t}], "isError": bool(error)}
