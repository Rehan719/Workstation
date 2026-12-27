"""EACH IVVA JOB'S TIME LIMIT, SET FROM WHAT WAS MEASURED (G153, P18.17; FU-3435). The one place.

agentic_core/organism/jobs.py reads each IVVA kind's seconds here and types none. A limit is never chosen: it is the
slowest measured run of that kind's own work under the release machine's caps, times MARGIN, rounded up to a whole
ROUND_TO seconds. The figures are kept whole in RECORDS, written by the capacity check's own command with --jobs
(docs/DEPLOYMENT.md has it; its job_figures); a guard holds MEASURED equal to the slowest of those records' own figures, so neither changes without the other.

THE FIGURES ARE THE MACHINE'S THAT MEASURED THEM (a round's, busy with other work; its load is in the record), never the
release machine's. IVVA's jobs run by the Owner's command on a development machine, which gives them more than a
quarter of one CPU, so a figure taken under the caps is the slower side. A job past its limit ends "seconds", said.
"""
from __future__ import annotations

import math
from typing import Any, Dict

#  G153 review - each kept run of --jobs, the latest last: a kind's figure is its slowest over all of them, so a quicker run
#  later never lowers a limit under a time that was really seen
RECORDS = ("docs/capacity_2026-12-26_g153.json", "docs/capacity_2026-12-26_g153r.json",
           "docs/capacity_2026-12-26_w3494.json",        # the merged tree, with G138's model_coverage check
           "docs/capacity_2026-12-26_w3503.json")        # and with G120's calibration_currency check
RECORD = RECORDS[-1]
MARGIN = 2.0                             # stated: a machine busier than the one measured, a register that grows
ROUND_TO = 60

#  kind -> the slowest measured seconds of its work, and which work that was
MEASURED: Dict[str, Dict[str, Any]] = {
    "ivva.check": {"seconds": 352.3, "of": "supply_chain_dependency_audit, with the read-only copy a re-verification makes"},
    "ivva.request": {"seconds": 1.5, "of": "a packet of the most files a request may carry"},
    "ivva.ingest": {"seconds": 0.1, "of": "one sealed record"},
    "ivva.entity_check": {"seconds": 2.4, "of": "entity_repository_tests"},
    "ivva.cadence": {"seconds": 0.3, "of": "every registered check filed"},
}


def limit_from(seconds: float) -> int:
    """A measured figure's limit: MARGIN times it, up to the next whole ROUND_TO seconds (at least one)."""
    return max(1, math.ceil(float(seconds) * MARGIN / ROUND_TO)) * ROUND_TO


def seconds(kind: str) -> int:
    return limit_from(MEASURED[kind]["seconds"])
