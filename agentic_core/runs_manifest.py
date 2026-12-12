"""W2503 (O02, P12.4; merged round G09) - THE RUN RECORD'S FIELDS, in one place. The lab (agentic_core/lab/) writes
every trial with them; SC10 adds the science fields (P10) beside these, never a second manifest.

A trial is kept whatever happened to it: pass, fail, error, timeout or stopped, each with its seed. A case that was
not run is "not run", never a pass. Every record says whether the real data root was the same before and after."""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

OUTCOMES = ("pass", "fail", "error", "timeout", "stopped", "not run")
NONDETERMINISM = ("deterministic", "seeded", "nondeterministic")

#  the fields every trial carries (the guard reads each)
TRIAL_FIELDS = ("experiment", "arm", "commit_or_setting", "seed", "trial", "outcome", "why", "measures",
                "verifier", "verifier_digest", "drive", "drive_digest", "started_at", "ended_at")
#  the fields every run record carries
RUN_FIELDS = ("run_id", "kind", "experiment", "definition_digest", "register_digest", "owner", "data",
              "nondeterminism", "trials", "arms", "data_root_digest_before", "data_root_digest_after",
              "data_root_unchanged", "stopped", "started_at", "ended_at", "calibrated", "calibrated_why")


def stamp(at: Optional[float] = None) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(at if at is not None else time.time()))


def trial(experiment: str, arm: str, setting: str, seed: Any, n: int, outcome: str, why: str,
          measures: Optional[Dict[str, Any]] = None, *, verifier: str = "", verifier_digest: str = "",
          drive: str = "", drive_digest: str = "", started_at: Optional[str] = None) -> Dict[str, Any]:
    if outcome not in OUTCOMES:
        raise ValueError(f"a trial's outcome is one of {OUTCOMES}, not {outcome!r}")
    return {"experiment": experiment, "arm": arm, "commit_or_setting": setting, "seed": seed, "trial": n,
            "outcome": outcome, "why": str(why)[:400], "measures": dict(measures or {}),
            "verifier": verifier, "verifier_digest": verifier_digest, "drive": drive, "drive_digest": drive_digest,
            "started_at": started_at or stamp(), "ended_at": stamp()}


def defects(record: Dict[str, Any]) -> List[str]:
    """What a run record lacks; empty when whole."""
    out = [f"the record has no {f}" for f in RUN_FIELDS if f not in record]
    for i, t in enumerate(record.get("trials") or []):
        out += [f"trial {i} has no {f}" for f in TRIAL_FIELDS if f not in t]
        if t.get("outcome") not in OUTCOMES:
            out.append(f"trial {i} has the outcome {t.get('outcome')!r}")
    if record.get("data") != "synthetic":
        out.append("the record's data is not synthetic")
    return out
