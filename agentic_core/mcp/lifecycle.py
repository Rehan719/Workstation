"""W2904 (MCP-A04, P14.5; merged round G10) - THE RUNTIME LIFECYCLE of each outbound MCP row, and its circuit.

data_path("mcp", "lifecycle.json"), under store_lock: {rows: {row_id: {state, since, why, by}}, failures: {row_id: n},
events: [...]}. A row's state is "active" (no entry), "quarantined" (its server's live tool listing differed from the
pinned names and digests at a launch), "suspended" (an outcome not known: a call that may or may not have happened,
held for a person to reconcile; or its circuit opened by FAILS_TO_OPEN failures in a row) or "revoked" (a person's).

NEVER SELF-CLEARED: the client, the perimeter and every machine path only ever RESTRICT a row (quarantine, suspend).
Only a person at the platform machine's own console reinstates one:
    python -m agentic_core.mcp.lifecycle reinstate <row_id>
which refuses inside a contained process (contain.contained), inside an agent session or without one terminal
(grants.terminal_refusal, G03's check), and wants the row id typed again. The event says "reinstated at the console;
who typed it is not verified by the application". A reinstated row is still admitted only by its PERMITTED_USE row.

FAILS CLOSED: a store that cannot be read whole reads every row as quarantined. Nothing here is deleted; events are
kept (the newest KEEP_EVENTS). It holds row ids, states, instants and reasons; no person's data."""
from __future__ import annotations

import datetime
import sys
from typing import Any, Dict, List, Optional

STORE = ("mcp", "lifecycle.json")
STATES = ("active", "quarantined", "suspended", "revoked")
RESTRICTED = ("quarantined", "suspended", "revoked")
FAILS_TO_OPEN = 2
KEEP_EVENTS = 500
CONSOLE_SAID = "reinstated at the console; who typed it is not verified by the application"


class Refused(ValueError):
    """A lifecycle act refused; nothing changed."""


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def store_path():
    from agentic_core.config import data_path
    return data_path(*STORE)


def _new() -> Dict[str, Any]:
    return {"rows": {}, "failures": {}, "events": [],
            "about": "W2904: each outbound MCP row's runtime state and circuit; restricted by machines, reinstated "
                     "only by a person at the console"}


def _read() -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    d = read_json_strict(store_path(), _new, expect=dict)
    for k, v in _new().items():
        d.setdefault(k, v)
    return d


def state(row_id: str) -> Dict[str, Any]:
    """{state, why, since}. A store that cannot be read whole: quarantined (fail closed)."""
    try:
        d = _read()
    except Exception as e:                              # noqa: BLE001 - unread is not active
        return {"state": "quarantined", "why": f"the lifecycle store could not be read whole ({e.__class__.__name__})",
                "since": None}
    r = d["rows"].get(str(row_id))
    if not isinstance(r, dict) or r.get("state") not in STATES:
        return {"state": "active", "why": None, "since": None}
    return {"state": r["state"], "why": r.get("why"), "since": r.get("since")}


def _set(row_id: str, new: str, why: str, by: str, only_restrict: bool = True) -> Dict[str, Any]:
    from agentic_core.config import atomic_write_json, store_lock
    p = store_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        d = _read()
        cur = (d["rows"].get(row_id) or {}).get("state", "active")
        if only_restrict and cur == "revoked":
            new = "revoked"                              # a person's revocation is never softened by a machine
        if new != "active":
            d["rows"][row_id] = {"state": new, "why": str(why)[:300], "since": _now(), "by": by}
        else:
            d["rows"].pop(row_id, None)
            d["failures"].pop(row_id, None)
        d["events"].append({"at": _now(), "row": row_id, "from": cur, "to": new, "why": str(why)[:300], "by": by})
        d["events"] = d["events"][-KEEP_EVENTS:]
        atomic_write_json(p, d)
    return state(row_id)


def quarantine(row_id: str, why: str) -> Dict[str, Any]:
    """The live listing differed from the pins: the row is quarantined until a person reinstates it."""
    return _set(str(row_id), "quarantined", why, "mcp.client")


def suspend(row_id: str, why: str) -> Dict[str, Any]:
    """An outcome not known, or the circuit opened: suspended until a person reconciles and reinstates it."""
    return _set(str(row_id), "suspended", why, "mcp.perimeter")


def failed(row_id: str) -> bool:
    """One more failure in a row; True when the circuit opened (the row then suspended)."""
    from agentic_core.config import atomic_write_json, store_lock
    p = store_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        d = _read()
        n = int(d["failures"].get(row_id) or 0) + 1
        d["failures"][row_id] = n
        atomic_write_json(p, d)
    if n >= FAILS_TO_OPEN:
        suspend(row_id, f"its circuit opened: {n} calls failed in a row")
        return True
    return False


def succeeded(row_id: str) -> None:
    from agentic_core.config import atomic_write_json, store_lock
    p = store_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        d = _read()
        if d["failures"].pop(row_id, None) is not None:
            atomic_write_json(p, d)


def console_refusal(env: Optional[Dict[str, str]] = None, isatty=None, ttyname=None) -> Optional[str]:
    """Why a person's console act may not be made here, or None."""
    from agentic_core.sandbox import contain
    from agentic_core.mcp import grants
    if contain.contained(env):
        return "refused: a contained process never reinstates a row"
    why = grants.terminal_refusal(env, isatty, ttyname)
    return why.replace("a grant is", "a reinstatement is") if why else None


def reinstate(row_id: str, typed: str, *, env: Optional[Dict[str, str]] = None, isatty=None,
              ttyname=None) -> Dict[str, Any]:
    """A person at the console reinstates a restricted row (its circuit closed too). Refused: not at one terminal, in
    a contained process or an agent session, the row id not typed again, or the row not restricted."""
    why = console_refusal(env, isatty, ttyname)
    if why:
        raise Refused(why)
    if typed != row_id:
        raise Refused("refused: the row id was not typed again")
    if state(row_id)["state"] not in RESTRICTED:
        raise Refused("refused: the row is not quarantined, suspended or revoked")
    return _set(row_id, "active", CONSOLE_SAID, "the Owner at the console", only_restrict=False)


def revoke(row_id: str, *, env: Optional[Dict[str, str]] = None, isatty=None, ttyname=None) -> Dict[str, Any]:
    """A person at the console revokes a row (never deleted; reinstated only at the console)."""
    why = console_refusal(env, isatty, ttyname)
    if why:
        raise Refused(why)
    return _set(row_id, "revoked", "revoked at the console", "the Owner at the console")


def events(limit: int = 50) -> List[Dict[str, Any]]:
    try:
        return _read()["events"][-limit:]
    except Exception:                                   # noqa: BLE001
        return []


def main(argv: List[str]) -> int:
    if len(argv) != 2 or argv[0] not in ("reinstate", "revoke", "show"):
        sys.stderr.write("usage: python -m agentic_core.mcp.lifecycle reinstate|revoke|show <row_id>\n")
        return 2
    cmd, row = argv
    try:
        if cmd == "show":
            print(state(row))
            return 0
        if cmd == "revoke":
            print(revoke(row))
            return 0
        typed = input(f"Type the row id again to reinstate it ({row}): ")
        print(reinstate(row, typed.strip()))
        return 0
    except Refused as e:
        sys.stderr.write(str(e) + "\n")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
