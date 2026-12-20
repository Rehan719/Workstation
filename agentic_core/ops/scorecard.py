"""THE SCORECARD COMES FROM RECORDS (W2112, P8.11 clause 3; merged round G18, absorbing A07).

compute() is computed ON READ from ATS's own records and written nowhere: the incidents store, the verifications, the
alerts, the standing-approval record, the support tickets and the service census. EVERY FIGURE HAS ITS DENOMINATOR
("n"), or reads "not measured" with why; no target figure is written anywhere in ATS (target_scan() is the guard's: a
planted figure such as ninety-six point seven, or any percent figure, in an ATS file turns it red).

Kept apart, never counted: made-up records (an incident, verification or alert marked made up; every drill and
rehearsal record, which live only in a sandbox) and the Owner's review accounts' tickets (each counted apart by number
only). An entity's incidents, problems and verifications are NOT in the platform's figures: they are the entities'
counts (federation.counts: by service kind and failure class, below 5 said "fewer than 5"), and a platform figure that
also held them would let a suppressed count be worked out by difference (review 2 of G18).

THE FIGURES
  times (seconds, the median with its n): to acknowledge (opened to the first person's move), to diagnose (opened to
    diagnosed), to restore (opened to the recovered fact), to confirm (opened to resolved). To detect: not measured (no
    record holds when a fault began, only when it was seen).
  verified_resolutions    resolved incidents whose closure verification reads PASS, over resolved incidents
  autonomous_resolutions  resolved incidents whose execution no person moved, over resolved incidents
  human_interventions     a person's moves, over incidents
  recurrences             recurrences recorded in a problem's watch, over problems that entered a watch
  remediation_failures    circuits the retry-storm breaker opened, over the actions' runs and circuits recorded
  rollback_successes      rollbacks that succeeded, over the rollbacks that ran (agentic_core/ops/run.py records each
                          typed action's rollback, FU-2719); "not measured" while none has run
  alerts                  delivered alerts over generated alerts; each rule's false-alert rate as alerts.py states it
  owner_minutes           not measured: an approval record holds when it was filed and decided, not the minutes a
                          person spent
  coverage                services with a health contract, over the services in the census
  tickets                 confirmed resolved over confirmed tickets (the support rate's own population)
"""
from __future__ import annotations

import pathlib
import re
import statistics
from typing import Any, Dict, Iterable, List, Optional

ROOT = pathlib.Path(__file__).resolve().parents[2]
NOT_MEASURED = "not measured"
#  a target figure: a decimal from 50 to 99 with a non-zero fractional part, or any figure with a percent sign
TARGET = re.compile(r"(?<![\w.])[5-9]\d\.\d*[1-9]\d*(?![\d.])|(?<![\w.%])\d+(?:\.\d+)?\s?%(?![sdif(])")
#  the files the scan reads: every ATS module, its routes, its pages and its data
SCAN = ("agentic_core/ops/*.py", "agentic_core/api/ops.py", "docs/OPS_*.json", "scripts/ops_drill.py",
        "apps/workstation-superapp/src/pages/ops/*.tsx", "apps/workstation-superapp/src/components/enterprise/"
                                                         "OpsEntitySupport.tsx")


def target_scan(root: pathlib.Path = ROOT, patterns: Iterable[str] = SCAN) -> List[str]:
    """Every target figure written in an ATS file, as "path:line: text"; [] when none."""
    out = []
    for pat in patterns:
        for p in sorted(root.glob(pat)):
            if p.name.endswith((".test.tsx", ".fixture.json")):
                continue
            for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                m = TARGET.search(line)
                if m:
                    out.append(f"{p.relative_to(root).as_posix()}:{n}: {m.group(0)}")
    return out


def _fig(num: Optional[int], den: Optional[int], said: str = "", why: str = "") -> Dict[str, Any]:
    if den is None:
        return {"value": None, "n": None, "said": NOT_MEASURED + (f": {why}" if why else "")}
    if den == 0:
        return {"value": None, "n": 0, "said": NOT_MEASURED + ": none to count (the denominator is 0)"}
    return {"count": num, "n": den, "said": said or f"{num} of {den}"}


def _median(xs: List[float], what: str) -> Dict[str, Any]:
    if not xs:
        return {"value": None, "n": 0, "said": f"{NOT_MEASURED}: no incident has reached {what}"}
    return {"value": round(statistics.median(xs), 1), "n": len(xs), "unit": "seconds",
            "said": f"the median of {len(xs)} incident(s), in seconds"}


def _secs(a: Any, b: Any) -> Optional[float]:
    from agentic_core.ops.incidents import _epoch
    x, y = _epoch(a), _epoch(b)
    return (y - x) if x is not None and y is not None and y >= x else None


def compute() -> Dict[str, Any]:
    from agentic_core.ops import federation, incidents, verify
    doc = incidents.read_doc()
    every = doc["incidents"]
    #  review 1 of G18 (P8.15) - every figure is the platform's own: an entity's incidents, problems and verifications
    #  are federation's counts only (below), never in a total, a median's n or a denominator, which would give a
    #  suppressed count by difference with the platform's listing
    plat = federation.platform_only(every)
    incs = [i for i in plat if not i.get("made_up")]
    apart = {"made_up_incidents": len(plat) - len(incs)}
    times: Dict[str, List[float]] = {"acknowledge": [], "diagnose": [], "restore": [], "confirm": []}
    for i in incs:
        tr = i.get("transitions") or []
        first_person = next((t["at"] for t in tr if t.get("person")), None)
        diag = next((t["at"] for t in tr if t.get("to") == "diagnosed"), None)
        rec = ((i.get("facts") or {}).get("recovered") or {}).get("at")
        conf = ((i.get("facts") or {}).get("confirmed") or {}).get("at")
        for k, at in (("acknowledge", first_person), ("diagnose", diag), ("restore", rec), ("confirm", conf)):
            s = _secs(i.get("opened_at"), at) if at else None
            if s is not None:
                times[k].append(s)
    resolved = [i for i in incs if i["state"] == "resolved"]
    vall = federation.platform_only(verify.results())
    vres = [r for r in vall if not r.get("made_up")]
    apart["made_up_verifications"] = len(vall) - len(vres)
    passed = {r["subject_id"] for r in vres if r["subject"] == "closure" and r["outcome"] == "PASS"}
    auto = [i for i in resolved if any(t.get("to") == "executing" and not t.get("person")
                                       for t in i.get("transitions") or [])]
    person_moves = sum(1 for i in incs for t in i.get("transitions") or [] if t.get("person"))
    probs = [p for p in federation.platform_only(doc["problems"]) if not p.get("made_up")]
    watched = [p for p in probs if any(t.get("to") == "deployed_recurrence_watch" for t in p.get("transitions") or [])]
    out: Dict[str, Any] = {
        "times": {"detect": {"value": None, "n": None, "said": NOT_MEASURED + ": no record holds when a fault began, "
                                                                            "only when it was seen"},
                  **{k: _median(v, k) for k, v in times.items()}},
        "verified_resolutions": _fig(sum(1 for i in resolved if i["id"] in passed), len(resolved)),
        "autonomous_resolutions": _fig(len(auto), len(resolved)),
        "human_interventions": _fig(person_moves, len(incs), f"{person_moves} move(s) by a person over {len(incs)} "
                                                             "incident(s)"),
        "recurrences": _fig(sum(len(p.get("recurrences") or []) for p in watched), len(watched)),
        "rollback_successes": _rollbacks(),
        "owner_minutes": _fig(None, None, why=("an approval record holds when it was filed and decided, not the "
                                               "minutes a person spent")),
    }
    try:
        from agentic_core.ops import approvals
        a = approvals._read()
        circuits = len(a.get("circuits") or {})
        out["remediation_failures"] = _fig(circuits, len(a.get("runs") or []) + circuits,
                                           f"{circuits} circuit(s) opened by the retry-storm breaker")
    except Exception as exc:                            # noqa: BLE001 - an unread record is said
        out["remediation_failures"] = _fig(None, None, why=f"the standing-approval record could not be read "
                                                           f"({type(exc).__name__})")
    try:
        from agentic_core.ops import alerts
        al = alerts.read_doc()["alerts"]
        real = [x for x in al if not x.get("synthetic_record")]
        apart["made_up_alerts"] = len(al) - len(real)
        out["alerts"] = {"delivered": _fig(sum(1 for x in real if x.get("delivered_at")), len(real)),
                         "false_alert_rates": [alerts.false_alert_rate(real, r) for r in
                                               sorted({x.get("rule") for x in real if x.get("rule")})]}
    except Exception as exc:                            # noqa: BLE001
        out["alerts"] = _fig(None, None, why=f"the alerts could not be read ({type(exc).__name__})")
    try:
        from agentic_core.ops import inventory
        svc = inventory.services()["services"]
        has = [s for s in svc if (s.get("operations") or {}).get("health_contract") not in (None, "none yet")]
        out["coverage"] = _fig(len(has), len(svc), f"{len(has)} of {len(svc)} services have a health contract")
    except Exception as exc:                            # noqa: BLE001
        out["coverage"] = _fig(None, None, why=f"the census could not be read ({type(exc).__name__})")
    out["tickets"], apart["review_account_tickets"] = _tickets()
    out["entities"] = federation.counts(every)
    out["kept_apart"] = apart
    out["basis"] = ("computed now from ATS's records and written nowhere; every figure with its denominator or "
                    "\"not measured\"; made-up records, drills, rehearsals and review accounts' tickets are never "
                    "counted; no target figure is set anywhere")
    return out


def _rollbacks() -> Dict[str, Any]:
    """FU-2719 (merged round G59) - the typed actions' rollbacks from their record: succeeded over ran."""
    try:
        from agentic_core.ops import run
        c = run.rollback_counts()
    except Exception as exc:                            # noqa: BLE001 - an unread record is said
        return _fig(None, None, why=f"the recovery runs record could not be read ({type(exc).__name__})")
    if not c["ran"]:
        return _fig(None, None, why="no typed action's rollback has run yet")
    return _fig(c["succeeded"], c["ran"], f"{c['succeeded']} of {c['ran']} rollback(s) succeeded")


def _tickets():
    from agentic_core.ops.brief import _is_review_owner
    from agentic_core.support import tickets
    try:
        rows = tickets.listing(limit=100000)
    except Exception as exc:                            # noqa: BLE001
        return _fig(None, None, why=f"the tickets could not be read ({type(exc).__name__})"), 0
    review = [r for r in rows if _is_review_owner(tickets.owner_of(r))]
    real = [r for r in rows if r not in review]
    conf = [r for r in real if r.get("confirmed") in (True, False)]
    return _fig(sum(1 for r in conf if r.get("confirmed") is True), len(conf),
                f"{sum(1 for r in conf if r.get('confirmed') is True)} of {len(conf)} confirmed tickets were "
                "confirmed resolved (a person's confirmation; ATS's verification never closes a ticket)"), len(review)
