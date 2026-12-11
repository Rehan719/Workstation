"""W2801 (V02; P13.1, the precondition of P13.5's gate B) - THE SANDBOX-ONLY REQUEST LOG.

The final audit's gate B asks which routes a run EXERCISED. An assessor's own list (surfaces_exercised) is a claim;
the sandbox's server ran uvicorn with --no-access-log, so nothing observed it. This is the observation: one pure ASGI
layer that appends, per HTTP request, {route, method, status, at} to one file, and nothing else (no path with its
ids filled in, no query, no body, no header, no person).

IT EXISTS ONLY IN A TESTER SANDBOX. mount(app) adds the layer only when auth.testers.in_tester_sandbox() holds at
the moment the app is built: the tester-sandbox variable (testers.SANDBOX_VARIABLE) names a sandbox folder (its SANDBOX.json says so, it is not
torn down, it is not the platform's tree nor inside it, and this process's data roots lie inside it). With the
variable unset the app is built exactly as before: no layer is added, nothing is read per request, nothing is written.

WHERE IT WRITES. REQUEST_LOG inside that sandbox folder (scripts/tester_sandbox.py's R/box/), which is beside the code
copy and never inside it, so the assessor reading the code reads no log, and one sandbox per run ties the log to the
run. The folder is checked again at every write: a sandbox sealed (torn down) since, or a log path that would fall
outside the folder or inside the running code, is written nothing. A failure to log is never a failure to serve."""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

REQUEST_LOG = "request_log.jsonl"
FIELDS = ("route", "method", "status", "at")
NO_ROUTE = "(no route)"
_LOCK = threading.Lock()


def log_path() -> Optional[Path]:
    """The log's path inside the current sandbox folder, or None when this process is not in one (or the path would
    leave the folder or land inside the running code)."""
    try:
        from agentic_core.auth import testers
        folder = testers._sandbox_folder(())
    except Exception:                       # noqa: BLE001 - any doubt is no sandbox
        return None
    if folder is None:
        return None
    p = Path(os.path.realpath(folder / REQUEST_LOG))
    code = Path(os.path.realpath(Path(__file__).resolve().parents[1]))
    if p.parent != folder or code == p or code in p.parents:
        return None
    return p


def _template(scope: Dict[str, Any]) -> str:
    """The route template the router matched (scope['route'], set by the router as it routed), else the first route
    of the app that matches the request fully, else NO_ROUTE. Never the filled-in path."""
    route = scope.get("route")
    path = getattr(route, "path", None) or getattr(route, "path_format", None)
    if isinstance(path, str) and path:
        return path
    try:
        from starlette.routing import Match
        app = scope.get("app")
        for r in getattr(app, "routes", None) or []:
            matched, _ = r.matches(scope)
            if matched == Match.FULL:
                return getattr(r, "path", None) or NO_ROUTE
    except Exception:                       # noqa: BLE001 - an unmatched request is logged as such
        pass
    return NO_ROUTE


def write(entry: Dict[str, Any]) -> bool:
    """Appends one entry, only the FIELDS, to the sandbox's log. Never raises; False when nothing was written."""
    p = log_path()
    if p is None:
        return False
    line = json.dumps({k: entry.get(k) for k in FIELDS}, ensure_ascii=False, sort_keys=True) + "\n"
    try:
        with _LOCK:
            with open(p, "a", encoding="utf-8", newline="\n") as fh:
                fh.write(line)
        return True
    except OSError:
        return False


class RequestLogMiddleware:
    """One line per HTTP request: the route template, the method, the status sent (500 when the app raised before
    sending one) and the time. Observes and decides nothing."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            return await self.app(scope, receive, send)
        seen: Dict[str, Any] = {}

        async def _send(message):
            if message.get("type") == "http.response.start" and "status" not in seen:
                seen["status"] = message.get("status")
            await send(message)
        try:
            await self.app(scope, receive, _send)
        except Exception:
            seen.setdefault("status", 500)
            raise
        finally:
            try:
                write({"route": _template(scope), "method": scope.get("method"), "status": seen.get("status"),
                       "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
            except Exception:               # noqa: BLE001 - a failure to log is never a failure to serve
                pass


def mount(app) -> bool:
    """Adds the layer when, and only when, this process is in a tester sandbox. Returns whether it was added."""
    try:
        from agentic_core.auth import testers
        here = testers.in_tester_sandbox()
    except Exception:                       # noqa: BLE001 - any doubt is no sandbox
        here = False
    if not here:
        return False
    app.add_middleware(RequestLogMiddleware)
    return True


def read(folder: Path) -> List[Dict[str, Any]]:
    """The entries a sandbox's log holds (the box folder given), each with only the FIELDS; a line that is not one
    is skipped. [] when there is no log."""
    p = Path(folder) / REQUEST_LOG
    if not p.is_file():
        return []
    out = []
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and set(row) == set(FIELDS):
            out.append(row)
    return out
