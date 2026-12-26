"""G103 (FU-1997, P4.2; the Owner's ruling 6 of 2026-12-23) - THE CHAINED RUN SHEET: what runs next, and nothing else.

The Owner's order: the final audit and its fix round first; then the tester passes, each with its fix round, until two in
a row find nothing serious; then the live pass, on the Owner's own go. This reads where things stand from the register
(docs/FOLLOWUPS.json) and the testers' ledger (docs/TESTER_PASSES.json) and names the ONE stage that is next, who does it
and its commands. It runs nothing, closes nothing and records nothing.

    python scripts/tester_run_sheet.py               the whole sheet, with where it stands
    python scripts/tester_run_sheet.py next --json   the one next stage, for scripts/workflows/tester_run_sheet.js

scripts/workflows/tester_run_sheet.js runs a stage's workflow only when it is the stage this names. The refusals that
hold the order are not here: tester_passes.py begin refuses a pass while the final audit's row is open, and the live gate
opens only on the ledger; this sheet reads the same rules so that it never names a stage they would refuse."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

KIND = "tester-run-sheet"
AUDIT = "scripts/workflows/fidelity_audit_final.js"
ACT = "scripts/workflows/persona_pass.js"
VERIFY = "scripts/workflows/persona_verify.js"
_MAKE = ["python scripts/tester_sandbox.py make --root R --pass {n} --configuration stand-in{more}",
         "python scripts/tester_sandbox.py serve --root R", "python scripts/tester_sandbox.py accounts --root R",
         "python scripts/tester_sandbox.py seed --root R", "python scripts/tester_sandbox.py personas --root R"]
_AFTER = ["python scripts/tester_sandbox.py seal --root R",
          "python scripts/tester_findings.py candidates --root R --act act.json",
          "python scripts/tester_replay.py pass --root R --into NEW --candidates candidates.json --keep-serving"]
#  THE ORDER. by: "agents" (a workflow of AI agents, started by a person), "a person" or "the Owner"
STAGES = (
    {"stage": "final-audit", "by": "agents", "workflows": [AUDIT],
     "what": "the final audit: every slice, calibrated first, in each configuration",
     "commands": ["python scripts/audit_surface_census.py", "python scripts/audit_census_partition.py census.json "
                  "docs/AUDIT_SLICES.json --surfaces", "python scripts/audit_completeness.py run.json COMMIT"]},
    {"stage": "audit-fixes", "by": "a person", "workflows": [],
     "what": "the audit's fix round: each finding's row built and closed; each names its slice, which hands it to the "
             "testers who use that slice", "commands": ["python scripts/tester_slices.py handed"]},
    {"stage": "calibration", "by": "agents", "workflows": [ACT, VERIFY],
     "what": "pass 0: each role tried on planted faults before anything it finds counts",
     "commands": ["python scripts/tester_passes.py begin --pass 0", *[c.format(n=0, more=" --calibration") for c in _MAKE],
                  *_AFTER]},
    {"stage": "tester-pass", "by": "agents", "workflows": [ACT, VERIFY],
     "what": "a tester pass on made-up records: every role, one variant each, then the replay and the verifiers",
     "commands": ["python scripts/tester_passes.py begin --pass {n}", *[c.format(n="{n}", more="") for c in _MAKE], *_AFTER]},
    {"stage": "pass-fixes", "by": "a person", "workflows": [],
     "what": "the pass's fix round: every serious finding's row built and closed before the next pass",
     "commands": ["python scripts/tester_passes.py status"]},
    {"stage": "redeploy", "by": "the Owner", "workflows": [],
     "what": "two passes in a row found nothing serious: the Owner redeploys the live site, and says so",
     "commands": ["python scripts/tester_passes.py redeploy --commit COMMIT --date DATE --said WORDS"]},
    {"stage": "owner-go", "by": "the Owner", "workflows": [],
     "what": "the Owner's own go for the live pass, in their words: no tester's decision is one",
     "commands": ["python scripts/tester_passes.py owner-go --date DATE --said WORDS"]},
    {"stage": "live-pass", "by": "agents", "workflows": [ACT, VERIFY],
     "what": "the live pass: the live roles only, on made-up accounts, behind the live gate",
     "commands": ["python scripts/tester_passes.py live-check --base BASE", "python scripts/tester_live.py personas --base BASE --root R --accounts ACCOUNTS"]},
    {"stage": "live-fixes", "by": "a person", "workflows": [],
     "what": "the live pass's fix round, then the first real people are asked testers.ASK_REAL_PEOPLE's questions",
     "commands": ["python scripts/tester_passes.py report"]},
)


def _open_serious(doc: Dict[str, Any], register: List[Dict[str, Any]]) -> List[str]:
    by_id, by_title = {r.get("id"): r for r in register}, {r.get("title"): r for r in register}
    out = []
    for p in doc.get("passes") or []:
        for s in p.get("serious") or []:
            row = by_id.get(s.get("row_id")) or by_title.get(s.get("row_title"))
            if row is None or row.get("status") != "done":
                out.append(str(s.get("row_title") or s.get("row_id")))
    return out


def next_stage(doc: Dict[str, Any], register: List[Dict[str, Any]], digests: Dict[str, Dict[str, str]]
               ) -> Dict[str, Any]:
    """The one stage that is next, with why. Any doubt names the earlier stage."""
    from scripts import tester_live as tl
    from scripts import tester_passes as tp

    def at(name: str, why: str, n: Optional[int] = None) -> Dict[str, Any]:
        s = next(x for x in STAGES if x["stage"] == name)
        return {"kind": KIND, **s, "why": why, "pass": n,
                "commands": [c.replace("{n}", str(n)) for c in s["commands"]]}

    audit = next((r for r in register if r.get("id") == tp.AUDIT_ROW), None)
    if audit is None or audit.get("status") != "done":
        return at("final-audit", f"{tp.AUDIT_ROW}, the final audit's row, is open")
    waits = [r["id"] for r in register if r.get("status") != "done" and not r.get("owner_gated")
             and tp.AUDIT_MARK[0] in str(r.get("source") or "")
             and tp.AUDIT_MARK[1] in str(r.get("source") or "").lower()]
    if waits:
        return at("audit-fixes", "open rows that arose from the final audit: " + ", ".join(waits))
    live = tl._place(doc)
    if live.get("pass"):
        return at("live-fixes", f"the live pass is recorded ({live['pass'].get('date')})")
    uncal = sorted(k for k, v in tp.calibrated(doc, digests).items() if v is None)
    if uncal:
        return at("calibration", "not calibrated for today's brief, set and harness: " + ", ".join(uncal), 0)
    serious = _open_serious(doc, register)
    if serious:
        return at("pass-fixes", "a serious finding's row is open: " + "; ".join(serious))
    if tp.trailing_dry(doc) < 2:
        n = max([p.get("pass", 0) for p in doc.get("passes") or []] + [0]) + 1
        return at("tester-pass", f"{tp.trailing_dry(doc)} pass(es) in a row with nothing serious, and two are needed", n)
    deploys, gos = live.get("redeploys") or [], live.get("owner_gos") or []
    if not deploys:
        return at("redeploy", "two passes in a row found nothing serious, and no redeploy is recorded")
    if not gos or gos[-1].get("seq", -1) < deploys[-1].get("seq", 0):
        return at("owner-go", "the Owner's go after the redeploy is not recorded")
    return at("live-pass", "the Owner's go is recorded")


def now(repo: Path = REPO) -> Dict[str, Any]:
    from agentic_core import plan_followups as _pf
    from scripts import tester_passes as tp
    register = json.loads((repo / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]
    #  the plan's own gate (every item of Phases 6 to 12 closes first) holds the audit and every pass: said with the stage
    #  G177 - and what the Owner's word carries open and switched off, so it is never read as passed
    return {**next_stage(tp.load(), register, tp.digests_now()), "held_by": _pf.audit_gate_refusals(None, None),
            "carried_open": [c["said"] for c in _pf.audit_gate_carried()]}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("what", nargs="?", choices=("sheet", "next"), default="sheet")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    here = now()
    if a.json:
        print(json.dumps(here, indent=1))
        return 0
    for i, s in enumerate(STAGES, 1):
        if a.what == "next" and s["stage"] != here["stage"]:
            continue
        print(f"{'>>' if s['stage'] == here['stage'] else '  '} {i}. {s['stage']} (by {s['by']}): {s['what']}")
        if s["stage"] == here["stage"]:
            print(f"      why it is next: {here['why']}")
            if here["held_by"]:
                print(f"      it cannot start yet: {len(here['held_by'])} item(s) of Phases 6 to 12 are open: "
                      + "; ".join(x.split(" (", 1)[0] for x in here["held_by"]))
            for c in here["carried_open"]:
                print(f"      {c}")
            for c in here["commands"] + [f"Workflow {w}" for w in here["workflows"]]:
                print(f"      {c}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
