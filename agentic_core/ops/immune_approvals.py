"""THE OWNER APPROVES THE DAY'S HELD IMMUNE DEFENCES WITH ONE COMMAND (FU-2476; P7.6, the Owner's decision C1 of
2026-12-11; merged round G59).

The immune reflex only proposes: each LOW or MEDIUM defensive reconfiguration it files is HELD for a person
(agentic_core/api/change_control.py engage_immune_defence; nothing is applied). This is the Owner's one command, at the
Owner's own terminal:

    python -m agentic_core.ops.immune_approvals list [YYYY-MM-DD]          the UK day's held list (read only)
    python -m agentic_core.ops.immune_approvals approve-day [YYYY-MM-DD]   approve that list, each by its id

approve-day shows each held defence (its id, its threat, its lever and value, every character outside printable ASCII
escaped), then the list's digest (sha256 of its ids, in order): the Owner types the digest back, and each defence on the
list, and only those, is approved under the Owner's name ("the Owner at the console"; who typed it is not verified by
the application, as for every console decision) and applied by the one write path, its prior value captured for its
revert. A defence filed after the list was shown is not on it and stays held.
It refuses, as W2111's console does (agentic_core/ops/approvals.py console_refusal): with sign-in on (the Owner, an
administrator, then approves each on Change Control's decision page, and its implement step applies it: G59's review
1), inside a contained process or a loop principal's request, inside an
agent session, or without stdin, stdout and stderr on one terminal. No route, reflex, model or loop calls it.
"""
from __future__ import annotations

import hashlib
import sys
import time
from typing import Any, Dict, List, Optional

SOURCE = "owner_console_day_list"
SAID = "approved in the Owner's day list at the console; who typed it is not verified by the application"


class Refused(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _today() -> str:
    from agentic_core.ops.alerts import uk_day
    return uk_day(time.time())


def held(day: Optional[str] = None) -> List[Dict[str, Any]]:
    from agentic_core.api import change_control as CC
    return CC.held_immune_defences(day or _today())


def list_digest(rows: List[Dict[str, Any]]) -> str:
    return hashlib.sha256("\n".join(str(c.get("cca_id")) for c in rows).encode("utf-8")).hexdigest()


def view(rows: List[Dict[str, Any]], day: str) -> str:
    from agentic_core.ops.approvals import escaped
    if not rows:
        return f"No immune defence is held for {day}."
    lines = [f"Held immune defences for {day} ({len(rows)}):"]
    for c in rows:
        r = c.get("reconfiguration") or {}
        lines.append(escaped(f"  {c.get('cca_id')}  threat {c.get('immune_threat_at_submit')}  "
                             f"{r.get('section')}.{r.get('key')} = {r.get('value')!r}  ({c.get('impact_tier')}, filed "
                             f"{c.get('submitted_at')})"))
    lines.append(f"List sha256: {list_digest(rows)}")
    return "\n".join(lines)


def _refusal(env: Optional[Dict[str, str]] = None, isatty: Any = None, ttyname: Any = None) -> Optional[str]:
    from agentic_core.auth.core import auth_enabled
    from agentic_core.ops import approvals
    if auth_enabled():
        return ("refused: with sign-in on, a person decides each held defence on Change Control's decision page; the "
                "console's day list is for sign-in off")
    return approvals.console_refusal(env=env, isatty=isatty, ttyname=ttyname)


def approve_day(day: str, typed: str, *, shown: List[str], env: Optional[Dict[str, str]] = None,
                isatty: Any = None, ttyname: Any = None) -> Dict[str, Any]:
    """Approve the day's held list the Owner was shown (its ids, in order), when the digest typed back is that list's.
    Each is approved under the Owner's name and applied; a defence not on the shown list stays held."""
    why = _refusal(env, isatty, ttyname)
    if why:
        raise Refused(why)
    from agentic_core.api import change_control as CC
    now_rows = {c["cca_id"]: c for c in held(day)}
    rows = [now_rows[i] for i in shown if i in now_rows]
    if not shown or len(rows) != len(shown):
        raise Refused("refused: the list changed since it was shown (a defence on it is no longer held); nothing was "
                      "approved")
    if str(typed or "").strip().lower() != list_digest(rows):
        raise Refused("refused: the digest typed back is not the list's; nothing was approved")
    from agentic_core.ops.approvals import CONSOLE, CONSOLE_APPROVER_ID
    out = []
    for c0 in rows:
        cid = c0["cca_id"]
        ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        def decide(c: Dict[str, Any], _ts: str = ts) -> None:
            if c.get("status") != "submitted" or not c.get("held_for_person"):
                raise Refused(f"refused: {cid} was decided first; nothing more was approved")
            c.update(status="approved", decision="approved", decision_source=SOURCE, reviewed_at=_ts,
                     decided_by=CONSOLE_APPROVER_ID, by_verified=False, held_for_person=False,
                     review_result=(f"Approved by {CONSOLE} in the day list of {day}: {SAID}. The defence: "
                                    f"{str(c.get('rationale') or '')[:300]}"))
            c.setdefault("audit_trail", []).append({"event": "approved", "ts": _ts, "by": CONSOLE,
                                                    "decided_by": CONSOLE_APPROVER_ID, "by_verified": False,
                                                    "decision_source": SOURCE, "day_list": list_digest(rows),
                                                    "said": SAID})
            CC.stamp_decision_digest(c)
        fresh = CC._update_change(cid, decide)
        CC._log_decision_on(cid, {"type": "cca.change_approved", **CC._decision_fields(fresh), "decision": "approved",
                                  "decision_source": SOURCE,
                                  "decided_by": CONSOLE_APPROVER_ID, "by": CONSOLE, "by_verified": False})
        out.append(CC.apply_held_immune_defence(cid))
    return {"day": day, "approved": [c["cca_id"] for c in rows], "applied": out, "said": SAID}


def main(argv: Optional[List[str]] = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if not a or a[0] not in ("list", "approve-day") or len(a) > 2:
        sys.stderr.write("usage: python -m agentic_core.ops.immune_approvals list|approve-day [YYYY-MM-DD]\n")
        return 2
    day = a[1] if len(a) == 2 else _today()
    rows = held(day)
    print(view(rows, day))
    if a[0] == "list" or not rows:
        return 0
    try:
        why = _refusal()
        if why:
            raise Refused(why)
        typed = input("Type the list's sha256 back to approve every defence on it: ").strip()
        got = approve_day(day, typed, shown=[c["cca_id"] for c in rows])
        print(f"Approved {len(got['approved'])}: {', '.join(got['approved'])}. {SAID}.")
        return 0
    except Refused as r:
        sys.stderr.write(r.reason + "\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
