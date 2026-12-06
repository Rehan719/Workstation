"""THE OWNER'S STOP OF THE LOOP (W2007, P7.12 clauses 1 and 3; merged round N04 with W2006).

One act stops the evolution loop: every loop job is held (agentic_core/organism/jobs.py claims no loop kind), a job
already running fails "stopped by the Owner" at its next checkpoint, every development use of an outside model is
refused in money (agentic_core/ai/spend_ledger.py reserve: "the loop is stopped") and no commission moves to
in_progress (agentic_core/api/commissions.py: LOOP_STOPPED). An answer to a person (runtime_answer_for_a_person) is
not the loop's and is unaffected.

THE RECORD is scope "loop" of the platform's ONE suspension record, the file agentic_core/ops/mode.py reads for ATS
(organism_suspension.json, scopes "ats" and "loop": seam 8, A01 made it with "loop" unused). This module writes the
"loop" scope only, under the record's own lock, and keeps every other scope as it found it:
  {"stopped": bool, "by": who, "at": UTC instant, "reason": why, "via": "route" | "command",
   "last_stop_at": the latest stop's instant, carried through a resume, "previous": {stopped, by, at, via}}
"by" is an administrator's ACCOUNT ID (never a name: the record is shared) when the route stopped it, or "the
machine's command" (python -m agentic_core.organism.loop_stop).

READING IS STRICT AND FAILS CLOSED. No record, or a "loop" scope never written, reads RUNNING (the loop's own switch,
auto_loop, is off by default anyway). A record that cannot be read whole, or whose "loop" scope is not in its shape,
reads STOPPED with the reason. A record that ATS's stop wrote afresh over an unreadable one (it says replaced_unreadable)
with no "loop" scope written since reads STOPPED too: what the loop's scope said before is not known, and only the
Owner's command resumes it.

WHO TURNS IT. Off: the Owner (the command) or an administrator (POST /api/v1/organism/loop/stop, mounted behind
require_admin). On again: ONLY the Owner's command (resume), typed on the machine; there is no resume route, so no
model, no loop principal and no administrator's session can restart what the Owner stopped.

    python -m agentic_core.organism.loop_stop stop [reason...]
    python -m agentic_core.organism.loop_stop resume          (asks for the word resume to be typed again)
    python -m agentic_core.organism.loop_stop show

  GET  /api/v1/organism/loop        the loop's state (stopped or running), who, when and why
  POST /api/v1/organism/loop/stop   {reason} - the stop; an administrator's
(both in agentic_core/api/heartbeat.py's organism router, mounted behind require_admin: this module imports nothing of
the web layer or of sign-in at its import, so the command runs without either)
"""
from __future__ import annotations

import datetime as _dt
import json
import sys
from typing import Any, Dict, Optional

SCOPE = "loop"
MACHINE = "the machine's command (python -m agentic_core.organism.loop_stop)"
STOPPED_REASON = "stopped by the Owner"          # a running job's failure reason at its next checkpoint
LEDGER_REFUSAL = "the loop is stopped"            # the money ledger's refusal of a development use
#  the use classes of docs/PERMITTED_USE.json that are the loop's: every development use, and the replay of a made-up
#  calibration set (the loop_replay job's); runtime_answer_for_a_person and research_summary are a person's, not the loop's
LOOP_USE_PREFIX = "development_"
LOOP_USES = ("replay_calibration",)
RESUME_WORD = "resume"
USAGE = "usage: python -m agentic_core.organism.loop_stop stop [reason...] | resume | show"
NO_RESUME_ROUTE = ("No route resumes the loop: only the Owner's command on the machine does "
                   "(python -m agentic_core.organism.loop_stop resume).")


def record_path():
    """The ONE suspension record (ATS's file): never a second one."""
    from agentic_core.ops.mode import record_path as _rp
    return _rp()


def _now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def is_loop_use(use_class: Any) -> bool:
    u = str(use_class or "")
    return u.startswith(LOOP_USE_PREFIX) or u in LOOP_USES


def _stopped_closed(source: str, reason: str) -> Dict[str, Any]:
    return {"scope": SCOPE, "stopped": True, "by": None, "at": None, "reason": reason, "via": None,
            "source": source, "basis": f"read STOPPED, failing closed: {reason}"}


def read() -> Dict[str, Any]:
    """The loop's state as the record gives it (see the module's note): never raises."""
    from agentic_core.config import read_json_strict
    try:
        d = read_json_strict(record_path(), missing=lambda: None, expect=dict)
    except Exception as e:                       # noqa: BLE001 - every unreadable record reads STOPPED, with why
        return _stopped_closed("unreadable", f"the suspension record could not be read whole "
                                             f"({e.__class__.__name__}: {str(e)[:160]})")
    if d is None:
        return {"scope": SCOPE, "stopped": False, "by": None, "at": None, "reason": None, "via": None,
                "source": "default", "basis": "no suspension record exists, so the loop is not stopped"}
    scopes = d.get("scopes")
    if not isinstance(scopes, dict):
        return _stopped_closed("malformed", "the suspension record's scopes are not a mapping")
    loop = scopes.get(SCOPE)
    if loop is None or loop == {}:
        if isinstance(d.get("replaced_unreadable"), dict):
            return _stopped_closed("replaced", "the suspension record was written afresh after it could not be read "
                                               "(its old bytes are kept beside it), and the loop's scope has not been "
                                               "written since, so what it said is not known; the Owner's command "
                                               "resumes it")
        return {"scope": SCOPE, "stopped": False, "by": None, "at": None, "reason": None, "via": None,
                "source": "default", "basis": "the loop has never been stopped, so it is not stopped"}
    if not isinstance(loop, dict) or not isinstance(loop.get("stopped"), bool):
        return _stopped_closed("malformed", "the suspension record's loop scope does not say stopped true or false")
    s = loop["stopped"]
    return {"scope": SCOPE, "stopped": s, "by": loop.get("by"), "at": loop.get("at"), "reason": loop.get("reason"),
            "via": loop.get("via"), "last_stop_at": loop.get("last_stop_at"), "source": "record",
            "basis": (f"stopped by {loop.get('by')} at {loop.get('at')}" if s else
                      f"resumed by {loop.get('by')} at {loop.get('at')}")}


def refuses_use(use_class: Any) -> bool:
    """Whether the money ledger refuses this use now: a use of the loop's while the loop is stopped (read now)."""
    return is_loop_use(use_class) and stopped()


def stopped() -> bool:
    """Read NOW, at every use (never cached for a job's life): True when the loop is stopped or the record says
    nothing that can be trusted."""
    return bool(read()["stopped"])


def _write(stop: bool, by: str, reason: str, via: str) -> Dict[str, Any]:
    """The loop scope written under the record's lock, every other scope kept. Raises StoreUnavailable (nothing
    written over a record that cannot be read whole), OSError or TimeoutError."""
    from agentic_core.config import StoreUnavailable, atomic_write_json, read_json_strict, store_lock
    from agentic_core.ops import mode as _mode
    p = record_path()
    with store_lock(p):
        d = read_json_strict(p, missing=_mode._fresh, expect=dict)
        if not isinstance(d.get("scopes"), dict):
            raise StoreUnavailable(p, "its scopes are not a mapping")
        prev = d["scopes"].get(SCOPE) if isinstance(d["scopes"].get(SCOPE), dict) else None
        at = _now_iso()
        entry = {"stopped": stop, "by": by, "at": at, "reason": reason, "via": via,
                 "last_stop_at": at if stop else (prev or {}).get("last_stop_at"),
                 "previous": ({k: prev.get(k) for k in ("stopped", "by", "at", "via")} if prev else None)}
        d["scopes"].setdefault("ats", None)
        d["scopes"][SCOPE] = entry
        atomic_write_json(p, d)
        return entry


def stop(by: str, reason: str = "", via: str = "route") -> Dict[str, Any]:
    """Stop the loop now: no approval, nothing read but this record. {"stopped", "written", ...}; a record that cannot
    be read whole already reads STOPPED and is not written over (ATS's scope in it is kept as it is)."""
    from agentic_core.config import StoreUnavailable
    reason = str(reason or "").strip()[:500] or "no reason was given"
    try:
        e = _write(True, str(by or "")[:200] or "not named", reason, via)
    except StoreUnavailable as e:
        return {"stopped": True, "written": False, "reason": reason,
                "basis": (f"the suspension record could not be read whole ({e.problem}), so the loop already reads "
                          "STOPPED (failing closed); nothing was written over it, so ATS's scope in it is untouched. "
                          "This stop lasts only while the record stays unreadable: run it again once it is repaired")}
    except (OSError, TimeoutError) as e:
        return {"stopped": False, "written": False, "reason": reason,
                "basis": (f"NOT STOPPED: the suspension record could not be written ({e.__class__.__name__}). "
                          "Nothing was written. Run the stop again.")}
    return {"stopped": True, "written": True, "by": e["by"], "at": e["at"], "reason": e["reason"], "via": via,
            "basis": ("the loop is stopped: no loop job starts, a running one stops at its next checkpoint, no "
                      "development call is admitted and no commission moves to in_progress. " + NO_RESUME_ROUTE)}


def resume(reason: str = "") -> Dict[str, Any]:
    """The Owner's command only (no route calls this)."""
    from agentic_core.config import StoreUnavailable
    try:
        e = _write(False, MACHINE, str(reason or "").strip()[:500] or "resumed by the Owner", "command")
    except (StoreUnavailable, OSError, TimeoutError) as e:
        return {"resumed": False, "basis": f"NOT RESUMED: the suspension record could not be read or written "
                                           f"({e.__class__.__name__}); the loop reads stopped"}
    return {"resumed": True, "at": e["at"], "basis": "the loop is no longer stopped; its own switches still decide "
                                                     "whether any loop job runs (auto_loop is off by default)"}


def account_said(user: Any) -> str:
    """Who stopped it, as the shared record keeps it: the signed-in administrator's ACCOUNT ID, never a name (the
    route's caller passes the account it resolved; with sign-in off there is one person, the Owner)."""
    from agentic_core.auth.core import auth_enabled
    if auth_enabled() and isinstance(user, dict):
        uid = user.get("user_id")
        return f"account:{uid}" if uid else "an administrator whose account carries no id"
    return "the administrator (sign-in is off)"


def main(argv: Optional[list] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] not in ("stop", "resume", "show"):
        print(USAGE, file=sys.stderr)
        return 2
    if args[0] == "show":
        print(json.dumps(read(), indent=1, sort_keys=True))
        return 0
    if args[0] == "stop":
        out = stop(MACHINE, " ".join(args[1:]), via="command")
        print(json.dumps(out, indent=1, sort_keys=True))
        return 0 if out["stopped"] else 1
    if len(args) != 1:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        typed = input(f"Type {RESUME_WORD} to let the loop run again (its own switches still decide): ")
    except (EOFError, KeyboardInterrupt):
        typed = None
    if typed != RESUME_WORD:
        print("refused: the word was not typed again, so nothing was changed", file=sys.stderr)
        return 1
    out = resume()
    print(json.dumps(out, indent=1, sort_keys=True))
    return 0 if out["resumed"] else 1


if __name__ == "__main__":
    sys.exit(main())
