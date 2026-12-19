"""W3325 (AP-26, P17.25 clause 5; merged round G35; B-5) - THE REVIEWER'S MONEY CENSUS.

    python scripts/reviewer_money_census.py

Fails (exit 1, naming each) when a POST, PUT, PATCH or DELETE route mounted in the platform's app under
/api/v1/interop/commerce or /api/v1/interop/ap2, or served by a handler in agentic_core/interop/commerce,
agentic_core/interop/ap2, agentic_core/api/agent_commerce.py or agentic_core/api/ap2_surface.py, is neither on the
reviewer's floor (agentic_core/auth/core.py REVIEWER_REFUSED) nor declared read-only (the routers' READ_ONLY); also when
a route declared read-only is a writing method, or a floor row names no mounted route; exits 2 when it found no
route under either prefix (it examined nothing). A review account can never pay, refund, dispute or sign a mandate.
It reads the app's routes only: nothing is called, written or sent."""
from __future__ import annotations

import pathlib
import sys
from typing import Iterable, List, Optional, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[1]
PREFIXES = ("/api/v1/interop/commerce", "/api/v1/interop/ap2")
MODULES = ("agentic_core.interop.commerce", "agentic_core.interop.ap2", "agentic_core.api.agent_commerce",
           "agentic_core.api.ap2_surface")
WRITES = ("POST", "PUT", "PATCH", "DELETE")
NOTHING = "examined nothing: no route under /api/v1/interop/commerce or /api/v1/interop/ap2 was found"


def _ours(path: str, module: str) -> bool:
    return path.startswith(PREFIXES) or any(module == m or module.startswith(m + ".") for m in MODULES)


def problems(routes: Optional[Iterable[Tuple[str, str, str]]] = None) -> List[str]:
    """Each failure as a sentence; [] when the census holds. routes: (method, path, handler module) triples (the app's
    own when None)."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from agentic_core.auth import core
    from agentic_core.api import ap2_surface, agent_commerce
    if routes is None:
        from fastapi.routing import APIRoute
        from agentic_core.app_mvp import app
        routes = [(m, r.path, getattr(r.endpoint, "__module__", "")) for r in app.routes if isinstance(r, APIRoute)
                  for m in (r.methods or ()) if m not in ("HEAD", "OPTIONS")]
    routes = list(routes)
    floor = {(m, p) for _what, rs in core.REVIEWER_REFUSED for m, p in rs}
    read_only = set(agent_commerce.READ_ONLY) | set(ap2_surface.READ_ONLY)
    out = []
    mounted = set()
    for method, path, module in routes:
        if not _ours(path, module):
            continue
        mounted.add((method, path))
        if method in WRITES and (method, path) not in floor:
            out.append(f"{method} {path} writes and is not on the reviewer's floor (REVIEWER_REFUSED)")
        if method not in WRITES and (method, path) not in read_only and (method, path) not in floor:
            out.append(f"{method} {path} is neither on the floor nor declared read-only")
    for method, path in sorted(read_only):
        if method in WRITES:
            out.append(f"{method} {path} is declared read-only but is a writing method")
    if not mounted:
        return [NOTHING]
    for method, path in sorted(floor):
        if path.startswith(PREFIXES) and (method, path) not in mounted:
            out.append(f"{method} {path} is on the floor and names no mounted route")
    return out


def main() -> int:
    p = problems()
    if p == [NOTHING]:
        print("reviewer money census: " + NOTHING)
        return 2
    for line in p:
        print("FAIL: " + line)
    print("reviewer money census: " + ("ok" if not p else f"{len(p)} failure(s)"))
    return 1 if p else 0


if __name__ == "__main__":
    raise SystemExit(main())
