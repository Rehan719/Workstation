"""THE BRIDGE FROM A PROBLEM TO THE LOOP'S COMMISSION STORE (W2113, P8.12 clause 3; merged round G18, absorbing A07).

file(problem_id, user) builds the problem's reproduction package (agentic_core/ops/problems.py: a reproduction and no
code), files a Change Control record of type code_change (HIGH: a person approves it and the Board ratifies a person's
approval; nothing here decides it) and proposes ONE commission of source "problem" in the loop's store
(agentic_core/api/commissions.py propose: its dedupe refuses a second open commission of the same need). The
commission's need carries the package as its evidence; its outcome criteria say what the fix must show (the
reproduction no longer reproduces; the named guards stay green). It starts in proposed: the loop's own states move it,
and ATS writes no code, lands nothing and deploys nothing.

Filed by an administrator's route (POST /api/v1/ops/problems/{problem_id}/commission) or by ATS's own module in
process; a loop principal never files it (the route refuses one by the rule's name). Returns the commission and the
Change Control id.
"""
from __future__ import annotations

import json
from typing import Any, Dict

from agentic_core.ops import problems

CHANGE_TYPE = "code_change"
CRITERIA = (
    {"id": "reproduction_absent", "says": "the package's recipe, run on a fresh made-up data root, no longer "
                                          "reproduces the failure class", "kind": "reproduction"},
    {"id": "guards_green", "says": "every guard the package names stays green", "kind": "guards"},
)


async def file(problem_id: str, filed_by: str) -> Dict[str, Any]:
    from agentic_core.api import change_control as CC
    from agentic_core.api import commissions as CM
    prop = problems.proposal(problem_id, filed_by)
    pkg = prop["package"]
    need = {"what": f"fix {pkg['failure_class']} on {pkg['service']}", "where": pkg["service"],
            "evidence": {"package": pkg}}
    criteria = [dict(c) for c in CRITERIA]
    #  the commission store's dedupe read FIRST, so a refused twin files no Change Control record either
    held = CM._same_digest(CM.read_all(), CM.digest_of("problem", need, criteria))
    if held:
        raise CM.dedupe_refusal(held)
    req = CC.SubmitChangeRequest(
        title=f"ATS: fix {pkg['failure_class']} on {pkg['service']} (problem {pkg['problem']})"[:200],
        change_type=CHANGE_TYPE,
        description=("W2113: a TechnicalImprovementProposal from a problem with a deterministic reproduction. The "
                     "package (a reproduction, no code) is the commission's evidence: "
                     + json.dumps(pkg, sort_keys=True)[:3000]),
        rationale="ATS (W2113): a defect beyond the runbooks becomes a commission with a reproduction",
        affected_systems=list(pkg["services"])[:20],
        rollback_plan="the loop's package is reverted by the chain; nothing is applied from this record",
        submitted_by="ATS (ops.problems)")
    filed = await CC.submit_change(req)
    cca_id = filed.get("cca_id")
    rec = CM.propose(source_kind="problem", source_ref=pkg["problem"], need=need, criteria=criteria, cca_id=cca_id,
                     effective_tier="HIGH", by_principal="ATS (ops.problems)")
    return {"commission": rec["id"], "state": rec["state"], "cca_id": cca_id, "proposal": prop["id"],
            "package": pkg, "said": problems.NO_CODE}
