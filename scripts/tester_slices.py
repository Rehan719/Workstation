"""G103 (FU-1997, P4.2; the Owner's ruling 5 of 2026-12-23) - WHICH TESTER ROLES USE WHICH AUDIT SLICE, both ways.

docs/AUDIT_SLICES.json names, on each of the final audit's slices, the tester roles that use it (tester_roles). From it:
  * an open finding of the final audit in a slice is handed to that slice's roles for their next pass (handed): read from
    docs/FOLLOWUPS.json, where the audit's records round names the slice in the row as its gate does,
    "finding <run id> <slice>#<index>", or in words, "slice: <slice>";
  * a tester's finding points back to the slice whose modules serve the route it was found on (slices_of_route).
What is handed over is never part of a brief's digest: a finding is not a change of role, so it voids no calibration.

    python scripts/tester_slices.py            the map, and what is wrong with it (exit 1 when anything is)
    python scripts/tester_slices.py handed     what each role would be handed today"""
from __future__ import annotations

import json
import re
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

SLICES = REPO / "docs" / "AUDIT_SLICES.json"
REGISTER = REPO / "docs" / "FOLLOWUPS.json"
FIELD = "tester_roles"


def slices(path: Path = SLICES) -> List[Dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8"))["slices"]


def slices_of(role_id: str, held: Optional[List[Dict[str, Any]]] = None) -> List[str]:
    return [s["id"] for s in (slices() if held is None else held) if role_id in (s.get(FIELD) or [])]


def problems(held: Optional[List[Dict[str, Any]]] = None) -> List[str]:
    """What is wrong with the map: a slice no role uses, a role that is not one, a role named twice or in no slice."""
    from agentic_core.auth import testers
    held = slices() if held is None else held
    out = []
    for s in held:
        named = s.get(FIELD)
        if not isinstance(named, list) or not named:
            out.append(f"slice {s['id']} names no tester role")
            continue
        out += [f"slice {s['id']} names {n!r}, which is no tester role" for n in named if n not in testers.ROLE_IDS]
        if len(set(named)) != len(named):
            out.append(f"slice {s['id']} names a role twice")
    return out + [f"no slice names the role {r}" for r in testers.ROLE_IDS if not slices_of(r, held)]


def slices_named_by(row: Dict[str, Any], held: Optional[List[Dict[str, Any]]] = None) -> List[str]:
    """The slices a register row says its finding is in."""
    said = " ".join(str(row.get(k) or "") for k in ("source", "note", "title"))
    return [s["id"] for s in (slices() if held is None else held)
            if re.search(r"(?<![\w-])" + re.escape(s["id"]) + r"#\d+", said)
            or re.search(r"\bslice:? " + re.escape(s["id"]) + r"(?![\w-])", said)]


def handed(role_id: str, register: Optional[List[Dict[str, Any]]] = None,
           held: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    """The final audit's open findings in the slices this role uses: the row, its title and its slices."""
    from scripts.tester_passes import AUDIT_MARK
    held = slices() if held is None else held
    if register is None:
        register = json.loads(REGISTER.read_text(encoding="utf-8"))["items"]
    mine = set(slices_of(role_id, held))
    out = []
    for r in register:
        src = str(r.get("source") or "")
        if r.get("status") == "done" or AUDIT_MARK[0] not in src or AUDIT_MARK[1] not in src.lower():
            continue
        named = [s for s in slices_named_by(r, held) if s in mine]
        if named:
            out.append({"row": r["id"], "title": r.get("title"), "slices": named})
    return out


@lru_cache(maxsize=1)
def _modules_by_path() -> Dict[str, List[str]]:
    from fastapi.routing import APIRoute
    from agentic_core.app_mvp import app
    out: Dict[str, List[str]] = {}
    for r in app.routes:
        if isinstance(r, APIRoute):
            out.setdefault(r.path, [])
            if r.endpoint.__module__ not in out[r.path]:
                out[r.path].append(r.endpoint.__module__)
    return out


def slices_of_route(template: str) -> List[str]:
    """The slices whose modules serve this route; none for a page, a prompt or a route no slice names."""
    path = str(template or "").strip()
    path = path.split(" ", 1)[1] if re.match(r"^(GET|POST|PUT|PATCH|DELETE) ", path) else path
    if not path.startswith("/"):
        return []
    mods = _modules_by_path().get(path, [])
    return [s["id"] for s in slices() if any(m in (s.get("modules") or []) for m in mods)]


def main(argv: Optional[List[str]] = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    from agentic_core.auth import testers
    if argv[:1] == ["handed"]:
        for r in testers.ROLE_IDS:
            got = handed(r)
            print(f"{r}: " + ("; ".join(f"{h['row']} ({', '.join(h['slices'])})" for h in got) or "nothing"))
        return 0
    for s in slices():
        print(f"{s['id']}: {', '.join(s.get(FIELD) or []) or 'NO ROLE'}")
    wrong = problems()
    for w in wrong:
        print("WRONG: " + w)
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
