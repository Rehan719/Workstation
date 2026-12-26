"""THE REGISTRY OF IVVA'S CHECKS (G119a, P18.12 clause 3; FU-3200).

Each check is READ-ONLY: it reads the repository at the commit the run measures (a script's own --check mode, or a
tracked file read in this process) and returns what it found; it changes no code, guard, kit, criterion or store. Each
names the IVVA seat that plays it (a seat of G107's catalogue, tier ivva_seat) and the evidence class its findings carry
(E0-E7, scripts/evidence_index.py CLASSES). A check that reads files at a commit is E1 (inspection); G127's capacity
check, which runs a server of its own in a temporary data root under the caps and reads its answers, is E3 (an executed
observation), and writes nothing but that temporary root, removed after it. Nothing here reaches E4 or above, so every
outcome of these checks is "not independently verified" (findings.py).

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
    #  G124 (P18.16, P13.18) - the Outside Review Preparer seat: the questions and the packs are what the registers and
    #  the renders give, and carry no answer, no send, no claim, no name, no host and no pound figure; it sends nothing
    "outside_review": {"what": "the outside-review questions and packs are what the registers and the renders give, "
                               "prepared only (scripts/dossier.py check)", "seat": "ivva_outside_review_preparer",
                       "class": "E1", "script": ("scripts/dossier.py", ("check",))},
    "ivva_acceptance": {"what": "each of IVVA_ACCEPTANCE's 25 tests is owned, its guards existing "
                                "(scripts/assurance_graph.py's own rule)",
                        "seat": "ivva_chief_verification_officer", "class": "E1", "reads": "acceptance_owned"},
    #  G119b (P18.12 part 2; FU-3204) - the check of ONE slice, the one the on-change trigger files for a slice a landed
    #  commit touched: each module and page folder docs/AUDIT_SLICES.json gives the slice is there at the commit
    "slice_inspection": {"what": "one slice of docs/AUDIT_SLICES.json: each module and page folder it names is there "
                                 "at the commit", "seat": "ivva_slice_assessor", "class": "E1",
                         "reads": "slice_inspection", "slice": True},
    #  G127 (P18.17 clause 4; FU-3226) - the capped run re-measured: the capped-run instrument (scripts/
    #  release_caps_measure.py) against a server of its own held to the release machine's caps (agentic_core/ivva/
    #  capacity.py); its figures are this machine's, never the release machine's. An executed observation: E3
    "capacity": {"what": "the plan's reads, the follow-up register's read and the key read routes under the release "
                         "machine's caps (1 GiB, 0.25 of one CPU), the first read together and the ramp, against the "
                         "stated bounds (agentic_core/ivva/capacity.py; this machine, never the release machine)",
                 "seat": "ivva_release_readiness", "class": "E3", "reads": "capacity"},
    #  G127 (G129 merged; P5.2 part; FU-3228..FU-3230) - each entity's cost in units and its fair use, read from the
    #  stores: no pound without a dated source a person recorded, past the allowance the native floor, never billed
    "entity_units": {"what": "each entity's cost this UTC month in units (tokens, model calls by provider class, jobs, "
                             "storage bytes) and its fair use: no pound without a dated source price a person "
                             "recorded; past the allowance its work falls back to the native floor, never billed "
                             "(agentic_core/economy/units.py)",
                     "seat": "ivva_slice_assessor", "class": "E1", "reads": "entity_units"},
    #  G136b (FU-3108; G121's touch census, P18.14 clauses 1-2) - the Regulatory Applicability Analyst's check: the
    #  touch census's own --check (the census facts, the derived rows, the rendered touches, the built agreement and the
    #  findings); each problem it prints is one finding, filed as a row; it signs off and releases nothing
    "touch_census": {"what": "the touch census is what the holds and regulatory registers give: its facts, derived "
                             "rows, rendered touches, built agreement and findings (scripts/touch_census.py --check)",
                     "seat": "ivva_regulatory_analyst", "class": "E1",
                     "script": ("scripts/touch_census.py", ("--check",))},
    #  G138 (FU-3428) - the model coverage matrix recomputed from the records on every change: a typed or stale cell
    #  and a REGRESSION (a cell met in the copy and not met now) are findings; it runs, downloads and promotes nothing
    "model_coverage": {"what": "the model coverage matrix is what the records give, and no cell met before is lost "
                               "(scripts/model_coverage.py --check)", "seat": "ivva_slice_assessor", "class": "E1",
                       "script": ("scripts/model_coverage.py", ("--check",))},
    #  G153 (P18.17; FU-3442) - the four supply-chain checks G126 named for IVVA (scripts/supply_chain_checks.py CHECKS, each
    #  offline), wired: the Supply Chain Verifier's, started by a person, or filed when a landed commit changes a lock
    #  (LOCKS below; worker.on_landing), under the same switch; the cadence leaves them to the lock's change
    "supply_chain_sbom": {"what": "the library register is what the locks give (the SBOM and the licence census, "
                                  "scripts/supply_chain_checks.py --check supply_chain.sbom)",
                          "seat": "ivva_supply_chain_verifier", "class": "E1", "on_lock_change": True,
                          "script": ("scripts/supply_chain_checks.py", ("--check", "supply_chain.sbom"))},
    "supply_chain_dependency_audit": {"what": "the lock is the one the dependency audit read, and every open advisory "
                                              "is recorded with its reason (the kept audit read offline)",
                                      "seat": "ivva_supply_chain_verifier", "class": "E1", "on_lock_change": True,
                                      "script": ("scripts/supply_chain_checks.py",
                                                 ("--check", "supply_chain.dependency_audit"))},
    "supply_chain_image_contents": {"what": "the release image holds what the register lists and nothing else: no answer "
                                            "file, test, archive, fidelity run or secret-shaped file",
                                    "seat": "ivva_supply_chain_verifier", "class": "E1", "on_lock_change": True,
                                    "script": ("scripts/supply_chain_checks.py",
                                               ("--check", "supply_chain.image_contents"))},
    "supply_chain_release_register": {"what": "the release list's advisory items agree with the audit: a fixed advisory "
                                              "is marked, never closed (its status changes only by the Owner's record)",
                                      "seat": "ivva_supply_chain_verifier", "class": "E1", "on_lock_change": True,
                                      "script": ("scripts/supply_chain_checks.py",
                                                 ("--check", "supply_chain.release_register"))},
    #  G120 (P18.13 clause 4) - each passing calibration whose prompt, slices, kit, sandbox recipe or native floor changed
    #  since: a finding asks for a re-calibration, which a person starts. This check calibrates nothing
    "calibration_currency": {"what": "each passing calibration of the audit is current: no input of its fingerprint "
                                     "changed since; one that is not asks for a re-calibration "
                                     "(scripts/audit_calibration.py currency)",
                             "seat": "ivva_evidence_integrity", "class": "E1",
                             "script": ("scripts/audit_calibration.py", ("currency",))},
}
LOCKS = ("package-lock.json", "poetry.lock", "requirements.txt")          # the release's own locks, at the root
SLICE = re.compile(r"[a-z0-9_-]{1,60}")


def registered(check_id: Any) -> bool:
    return isinstance(check_id, str) and check_id in CHECKS


def listing() -> List[Dict[str, Any]]:
    return [{"id": k, "what": v["what"], "seat": v["seat"], "class": v["class"], "of_one_slice": bool(v.get("slice"))}
            for k, v in CHECKS.items()]
