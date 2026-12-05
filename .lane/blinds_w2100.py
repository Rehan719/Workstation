"""Round W2100 (merged round A01: W2100 + W2101) - the Python blinds: each reverts one fix; its guard must go red.

Run (from the tree's root):  python .lane/blinds_w2100.py
It drives scripts/round_tools/blinds.py twice: W2100's blinds against -k test_w2100_ and W2101's against -k test_w2101_
(BLINDS below is the group named by W2100_BLINDS_GROUP when blinds.py reads this file). Exit code: the sum of the two
runs' VACUOUS + BAD counts.
"""
import os
import pathlib
import subprocess
import sys

SUP, TK = "agentic_core/api/support.py", "agentic_core/support/tickets.py"
MODE, OPS, FENCE = "agentic_core/ops/mode.py", "agentic_core/api/ops.py", "agentic_core/ops/fence.py"

W2100 = [
    #  L2 - reopen skips the ownership check
    ("reopen skips the ownership check", SUP,
     "    if not isinstance(found, dict) or (me is not None and tickets.owner_of(found) != me):\n        raise unknown",
     "    if not isinstance(found, dict):\n        raise unknown"),
    #  L1/L5 (the guard's L3 leg) - transition() writes confirmed without a confirmation
    ("transition() writes confirmed", TK,
     '        raise RefusedTransition(f"{to} is entered by a confirmation only (confirm()): resolved is never written "\n'
     '                                f"without one")',
     "        _write = functools.partial(_write_confirmation, resolved=(to == CONFIRMED_RESOLVED_STATE), by=by)"),
    #  L5 - closed_unconfirmed counted as unresolved
    ("closed_unconfirmed counted as unresolved", TK,
     '    unresolved = sum(1 for r in rows if r.get("confirmed") is False)',
     '    unresolved = sum(1 for r in rows if r.get("confirmed") is False or (isinstance(r, dict) and '
     'state_of(r) == CLOSED_UNCONFIRMED))'),
    #  L4 - the staffing sentence dropped from the escalation
    ("the staffing sentence dropped", SUP,
     "_ESCALATION = NO_SUPPORT_TEAM\n",
     '_ESCALATION = ("escalated: a human reviewer picks this up. The platform did not answer, so nothing here "\n'
     '               "claims it did")\n'),
    #  L6 - any vsb_id accepted
    ("any vsb_id accepted", SUP,
     "        if entity_for_caller(_vsb, user if isinstance(user, dict) else None) is None:",
     "        if False:"),
]

W2101 = [
    #  L2 - the stop calls Change Control's submit_change
    ("stop calls submit_change", MODE,
     '    reason = str(reason or "").strip()[:500] or "no reason was given"\n',
     '    reason = str(reason or "").strip()[:500] or "no reason was given"\n'
     '    import asyncio as _a\n'
     '    from agentic_core.api.change_control import SubmitChangeRequest, submit_change\n'
     '    _a.run(submit_change(SubmitChangeRequest(title="ATS stop", description=reason)))\n'),
    #  L3 - the ops route accepts a mode
    ("the stop route accepts a mode", OPS,
     '    reason: str = Field("", max_length=500)\n',
     '    reason: str = Field("", max_length=500)\n    mode: str = "OFF"\n'),
    #  L5 - a broken record read as OBSERVE
    ("a broken record reads OBSERVE", MODE,
     '        return _off("unreadable", f"the suspension record could not be read whole ({e.__class__.__name__}: {e})")',
     '        return {"scope": SCOPE, "mode": DEFAULT_MODE, "set_by": None, "at": None, "reason": str(e), '
     '"source": "unreadable", "sentence": "", "basis": ""}'),
    #  L4 - require() dropped between steps
    ("require() only before the first step", MODE,
     "        try:\n            require(at_least)\n",
     "        try:\n            if not ran:\n                require(at_least)\n"),
    #  L6 - reconfigulator removed from the fence list
    ("reconfigulator out of the fence", FENCE,
     '    "agentic_core.change_control.reconfigulator",\n',
     ""),
]

BLINDS = {"W2100": W2100, "W2101": W2101}.get(os.environ.get("W2100_BLINDS_GROUP", ""), W2100 + W2101)

if __name__ == "__main__":
    root = pathlib.Path(__file__).resolve().parents[1]
    bad = 0
    for group, sel in (("W2100", "test_w2100_"), ("W2101", "test_w2101_")):
        print(f"== {group}: {len({'W2100': W2100, 'W2101': W2101}[group])} blind(s) against -k {sel}", flush=True)
        r = subprocess.run([sys.executable, "scripts/round_tools/blinds.py", str(pathlib.Path(__file__).resolve()),
                            "-k", sel], cwd=str(root), env=dict(os.environ, W2100_BLINDS_GROUP=group))
        bad += r.returncode
    print(f"vacuous + bad: {bad}")
    sys.exit(bad)
