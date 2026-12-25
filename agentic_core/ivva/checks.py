"""THE REGISTRY OF IVVA'S CHECKS (G119a, P18.12 clause 3; FU-3200).

Each check is READ-ONLY: it reads the repository at the commit the run measures (a script's own --check mode, or a
tracked file read in this process) and returns what it found; it changes no code, guard, kit, criterion or store. Each
names the IVVA seat that plays it (a seat of G107's catalogue, tier ivva_seat) and the evidence class its findings carry
(E0-E7, scripts/evidence_index.py CLASSES). A check run here reads files at a commit: its class is E1 (inspection), never
higher. Nothing here reaches E4 or above, so every outcome of these checks is "not independently verified" (findings.py).

A name not in CHECKS is refused at the start and again in the runner (FU-3087 ACCEPT 2).

This module is the registry only (read by the server for the agency's record and a person's start). What each check
RUNS lives in agentic_core/ivva/worker.py, the Owner's command on a development machine: the server runs no script.
"""
from __future__ import annotations

import pathlib
import re
from typing import Any, Dict, List

ROOT = pathlib.Path(__file__).resolve().parents[2]


class NotRun(Exception):
    """The check could not run here, and why (said on the run; never a pass, never a finding)."""


#  id -> what it checks, the IVVA seat that plays it, the class of its findings, and how the worker runs it: a
#  repository script in its own read-only check mode ("script": (path, arguments)), or the worker's own reading ("reads")
CHECKS: Dict[str, Dict[str, Any]] = {
    "assurance_graph": {"what": "the assurance graph is current and holds no orphan (scripts/assurance_graph.py "
                                "--check)", "seat": "ivva_evidence_integrity", "class": "E1",
                        "script": ("scripts/assurance_graph.py", ("--check",))},
    "followups_register": {"what": "the follow-up register and both plans agree (scripts/followups.py check)",
                           "seat": "ivva_evidence_integrity", "class": "E1",
                           "script": ("scripts/followups.py", ("check",))},
    "organisation_coverage": {"what": "every function of the coverage matrix is owned and the matrix is current "
                                      "(scripts/organisation_coverage.py --check)", "seat": "ivva_slice_assessor",
                              "class": "E1", "script": ("scripts/organisation_coverage.py", ("--check",))},
    #  G122 (P18.15) - the Release Readiness seat: the readiness render current, and every hold with no evidence above
    #  E1 said in one finding (wave4's draft row 4345: such a hold files a row); IVVA prepares, never releases
    "hold_readiness": {"what": "each hold's readiness pack and the scholar review packs are what the one holds register, "
                               "the two lists and the evidence index give (scripts/hold_readiness.py check)",
                       "seat": "ivva_release_readiness", "class": "E1",
                       "script": ("scripts/hold_readiness.py", ("check",))},
    "holds_below_e1": {"what": "every hold with no evidence above E1, in one finding (scripts/hold_readiness.py "
                               "below-e1)", "seat": "ivva_release_readiness", "class": "E1",
                       "script": ("scripts/hold_readiness.py", ("below-e1",))},
    "ivva_acceptance": {"what": "each of IVVA_ACCEPTANCE's 25 tests is owned, its guards existing "
                                "(scripts/assurance_graph.py's own rule)",
                        "seat": "ivva_chief_verification_officer", "class": "E1", "reads": "acceptance_owned"},
    #  G119b (P18.12 part 2; FU-3204) - the check of ONE slice, the one the on-change trigger files for a slice a landed
    #  commit touched: each module and page folder docs/AUDIT_SLICES.json gives the slice is there at the commit
    "slice_inspection": {"what": "one slice of docs/AUDIT_SLICES.json: each module and page folder it names is there "
                                 "at the commit", "seat": "ivva_slice_assessor", "class": "E1",
                         "reads": "slice_inspection", "slice": True},
}
SLICE = re.compile(r"[a-z0-9_-]{1,60}")


def registered(check_id: Any) -> bool:
    return isinstance(check_id, str) and check_id in CHECKS


def listing() -> List[Dict[str, Any]]:
    return [{"id": k, "what": v["what"], "seat": v["seat"], "class": v["class"], "of_one_slice": bool(v.get("slice"))}
            for k, v in CHECKS.items()]
