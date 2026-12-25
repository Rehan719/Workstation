"""THE ORGANISATION LEARNS: OUTCOMES, ROLE OBSERVATIONS, GROWTH RE-READS, LESSONS KEPT (G112, P18.6; rows FU-3170..
FU-3175, placeholders).

No second loop. Phase 7 already holds the shadow runs, replay, review and stop (agentic_core/sandbox/*, the commission
store's moves, agentic_core/organism/loop_stop.py); G110a/b's path runs a seat's work (agentic_core/org/role_run.py).
This module only reads that path's results and hands them to the places that already decide:

OUTCOMES (FU-3170) - each delivered, accepted, sent-back or failed draft of an AI seat's run is recorded as an outcome
    AGAINST ITS SEAT, on its commission (agentic_core/api/commissions.py record_run_outcome: no second store), with
    its evidence class. An outcome is INDEPENDENTLY VERIFIED only when IVVA recorded evidence for its commission at E2
    or above (P18.12; the index's classes, docs/assurance/EVIDENCE_INDEX.json). IVVA's evidence reader is a SOFT
    dependency (G119a): read when present (agentic_core/ivva/evidence.py records_for), and until then every outcome
    reads "not independently verified", saying why. A person's acceptance is a person's check (an assertion, E0),
    never independent verification.
THE AI CEO'S ROLE OBSERVATIONS (FU-3171) - agentic_core/org/observations.py counts by seat: duties overdue, sent back,
    failed, accepted and not independently verified, and the latent roles whose condition is met. Counts of work, never
    a person. role_findings reads the outcomes of a stated window and PROPOSES a role change (never applies one)
    through G109's re-read (agentic_core/org/design.py reread): a seat whose work was mostly sent back or failed is
    proposed latent until a person reviews its mandate; a pooled seat whose work was accepted, with none returned, is
    proposed active.
GROWTH RE-READS (FU-3172) - the AI CEO's scheduled observation (the job kind organisation_observation, its switch the
    Owner's and off) re-reads each designed entity on its run: proposals only. No new job kind.
GOVERNED ROLE EVOLUTION (FU-3173) - a proposal is applied only by the entity's owner's act (design.act, proposal_id)
    with the entity's approved Change Control record of its tier (vsb_evolution) naming the change, decided by a
    person (a record approved by a model, a rule or a machine is refused, as G109 review 1 refuses it); a machine, a
    loop principal or a service identity applies nothing.
LESSONS KEPT (FU-3174) - a returned draft's reason becomes a lesson of the entity (agentic_core/org/knowledge.py
    keep_lesson), read by the seat's next run as material and cited (role_run.run_job), never another entity's.

Nothing here changes code, connects outward, spends, decides or applies; no person's name, address, account id or
model id is written into an outcome or an observation.
"""
from __future__ import annotations

import datetime
import logging
import time
from typing import Any, Dict, List, Optional

_log = logging.getLogger("agentic_core.org.learning")

OUTCOME_KINDS = ("delivered", "accepted", "returned", "failed")
WINDOW_DAYS = 28
MIN_DECIDED = 3                     # outcomes a seat needs in the window before a role change is proposed from them
NOT_VERIFIED = "not independently verified"
IVVA_CLASSES = ("E2", "E3", "E4", "E5", "E6", "E7")
IVVA_MODULE = "agentic_core.ivva.evidence"
#  G112 review 2 - G119a (P18.12 part 1) builds IVVA's agency, runs, checks, findings and sealed-return ingest (by
#  digest), but no reader of evidence by commission: the reader named here is still to be built (FU-3175 (b)), so the
#  reason says that, true before and after G119a lands, never "G119a has not landed".
IVVA_ABSENT = ("IVVA's evidence reader by commission (agentic_core/ivva/evidence.py records_for) is not present here "
               "(P18.12; G119a builds the agency, not this reader: FU-3175), so no outcome is independently verified")
IVVA_NONE = "IVVA recorded no evidence at E2 or above for this commission"
CLASS_OF = {
    "delivered": (None, "a draft: nobody has checked it yet"),
    "accepted": ("E0", "the named person's recorded check against the criterion: an assertion (E0)"),
    "returned": ("E0", "the named person's recorded check against the criterion: an assertion (E0)"),
    "failed": (None, "the run failed: there is no draft to check"),
}
BY = "the AI CEO (role observations: counts of work, never a person)"
LATENT_WHY = ("its work over the last {days} days was sent back or failed {bad} of {n} times: a person reviews its "
              "mandate before it runs again")
ACTIVE_WHY = ("pooled, its work over the last {days} days was accepted {good} of {n} times and never sent back: it may "
              "warrant a seat of its own")


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# ── independent verification: IVVA's evidence, a soft dependency ──────────────────────────────────────────────────
def _ivva_reader():
    import importlib
    try:
        mod = importlib.import_module(IVVA_MODULE)
    except ImportError:
        return None
    return getattr(mod, "records_for", None)


def independent(commission_id: Any) -> Dict[str, Any]:
    """Whether IVVA recorded evidence for this commission at E2 or above, read now; else "not independently verified"
    with why. An entry counts only in the evidence index's shape: a class of E2 or above and its sha256."""
    reader = _ivva_reader()
    if reader is None:
        return {"verified": False, "said": NOT_VERIFIED, "basis": IVVA_ABSENT}
    try:
        recs = list(reader("commission", str(commission_id or "")) or [])
    except Exception as e:                              # noqa: BLE001 - not read is not verified, said
        return {"verified": False, "said": NOT_VERIFIED,
                "basis": f"IVVA's evidence could not be read ({type(e).__name__})"}
    good = [r for r in recs if isinstance(r, dict) and r.get("class") in IVVA_CLASSES
            and len(str(r.get("sha256") or "")) == 64]
    if not good:
        return {"verified": False, "said": NOT_VERIFIED, "basis": IVVA_NONE}
    return {"verified": True, "said": f"independently verified by IVVA ({', '.join(sorted({r['class'] for r in good}))})",
            "evidence": [{"id": r.get("id"), "class": r["class"], "sha256": r["sha256"]} for r in good][:5]}


# ── outcomes (FU-3170) ────────────────────────────────────────────────────────────────────────────────────────────
def is_role_run(a: Dict[str, Any]) -> bool:
    """An AI seat's run: its draft carries the run's provenance (role_run.run_job)."""
    out = a.get("output") if isinstance(a.get("output"), dict) else {}
    prov = out.get("provenance") if isinstance(out.get("provenance"), dict) else {}
    return a.get("holder") == "ai" and bool(prov.get("job_id")) and bool(a.get("commission_id"))


def _row(kind: str, a: Dict[str, Any], **extra) -> Dict[str, Any]:
    out = a.get("output") if isinstance(a.get("output"), dict) else {}
    prov = out.get("provenance") if isinstance(out.get("provenance"), dict) else {}
    cls, basis = CLASS_OF[kind]
    return {"kind": kind, "seat_id": prov.get("seat_id") or a.get("responsible_seat"),
            "assignment_id": a.get("assignment_id"), "job_id": prov.get("job_id") or extra.pop("job_id", None),
            "at": _now(), "evidence_level": prov.get("evidence_level"), "evidence_class": cls, "class_basis": basis,
            **({"from_duty": True} if isinstance(a.get("from_duty"), dict) else {}), **extra}


def record(vid: str, a: Dict[str, Any], kind: str, **extra) -> Optional[Dict[str, Any]]:
    """One outcome kept on the assignment's commission. Said in the log, never silent, when it cannot be kept."""
    from agentic_core.api import commissions as cm
    if kind not in OUTCOME_KINDS:
        raise ValueError(f"an outcome is one of {', '.join(OUTCOME_KINDS)}")
    row = _row(kind, a, **extra)
    try:
        return cm.record_run_outcome(str(a.get("commission_id")), vid, row)
    except Exception as e:                              # noqa: BLE001 - said; the assignment's own record stands
        _log.warning("G112 outcome not kept on %s (%s)", a.get("commission_id"), type(e).__name__)
        return None


def on_check(vid: str, a: Dict[str, Any], me: str, met: bool, note: str) -> Optional[Dict[str, Any]]:
    """The named person's check of a seat's draft: accepted, or returned with a lesson kept from their reason."""
    if not is_role_run(a):
        return None
    lesson = None
    if not met:
        from agentic_core.org import knowledge
        seat = (a.get("output") or {}).get("seat") or a.get("responsible_seat")
        try:
            lesson = knowledge.keep_lesson(vid, me, seat, a["assignment_id"], a.get("commission_id"), note)
        except Exception as e:                          # noqa: BLE001 - said; the check stands
            _log.warning("G112 lesson not kept for %s (%s)", a.get("assignment_id"), type(e).__name__)
    return record(vid, a, "accepted" if met else "returned",
                  lesson_id=(lesson or {}).get("record_id"),
                  by="the named reviewer, a person")


def on_delivered(vid: str, a: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    return record(vid, a, "delivered") if is_role_run(a) else None


def on_run_failed(vid: str, a: Dict[str, Any], job: Dict[str, Any], error: BaseException) -> Optional[Dict[str, Any]]:
    """A seat's run that failed while it ran: kept as failed, with its error's kind and the platform's words (no
    person's)."""
    if not isinstance(a.get("run"), dict) or not a.get("commission_id"):
        return None
    return record(vid, {**a, "responsible_seat": a["run"].get("seat_id") or a.get("responsible_seat")}, "failed",
                  job_id=job.get("id"), error=f"{type(error).__name__}: {str(error)[:200]}")


def outcomes(vid: str, window_days: Optional[int] = None, today: Optional[str] = None) -> List[Dict[str, Any]]:
    """Every outcome of THIS entity's commissions (newest last), each with its commission and whether it is
    independently verified (read now); within the last `window_days` when given."""
    from agentic_core.api import commissions as cm
    since = None
    if window_days:
        day = datetime.date.fromisoformat(today) if today else datetime.date.today()
        since = (day - datetime.timedelta(days=int(window_days))).isoformat()
    out: List[Dict[str, Any]] = []
    for c in cm.for_organisation(vid):                  # G135 - Workstation's own organisation's too
        for o in c.get("run_outcomes") or []:
            if not isinstance(o, dict) or o.get("kind") not in OUTCOME_KINDS:
                continue
            if since and str(o.get("at") or "")[:10] < since:
                continue
            out.append({**o, "commission_id": c.get("id"), "independent": independent(c.get("id"))})
    return sorted(out, key=lambda o: str(o.get("at") or ""))


def of_assignment(vid: str, aid: str) -> List[Dict[str, Any]]:
    return [o for o in outcomes(vid) if o.get("assignment_id") == aid]


def by_seat(vid: str, window_days: int = WINDOW_DAYS, today: Optional[str] = None) -> Dict[str, Dict[str, int]]:
    """Counts of outcomes by seat over the window: never by person."""
    rows: Dict[str, Dict[str, int]] = {}
    for o in outcomes(vid, window_days, today):
        r = rows.setdefault(str(o.get("seat_id")), {k: 0 for k in OUTCOME_KINDS + ("not_independently_verified",)})
        r[o["kind"]] += 1
        if not o["independent"]["verified"] and o["kind"] in ("accepted", "returned"):
            r["not_independently_verified"] += 1
    return rows


# ── role observations' proposals (FU-3171, FU-3173) ───────────────────────────────────────────────────────────────
def role_findings(vsb: Dict[str, Any], window_days: int = WINDOW_DAYS,
                  today: Optional[str] = None) -> List[Dict[str, Any]]:
    """The role changes the outcomes of the window call for, as G109's re-read files them (proposals; nothing
    applied). Only for a designed entity; only from its own commissions."""
    from agentic_core.org import design
    if not design.designed(vsb):
        return []
    vid = str(vsb.get("vsb_id") or "")
    states = {r["seat_id"]: r["state"] for r in (design.current(vsb) or {}).get("roles") or []}
    found: List[Dict[str, Any]] = []
    for seat, n in sorted(by_seat(vid, window_days, today).items()):
        decided = n["accepted"] + n["returned"] + n["failed"]
        bad = n["returned"] + n["failed"]
        evidence = {"window_days": window_days, "accepted": n["accepted"], "returned": n["returned"],
                    "failed": n["failed"], "not_independently_verified": n["not_independently_verified"]}
        if decided < MIN_DECIDED or seat not in states:
            continue
        if states[seat] in (design.ACTIVE, design.POOLED) and bad * 2 > decided:
            found.append({"seat_id": seat, "propose": design.LATENT, "source": "role_observation", "by": BY,
                          "why": LATENT_WHY.format(days=window_days, bad=bad, n=decided), "evidence": evidence})
        elif states[seat] == design.POOLED and n["accepted"] >= MIN_DECIDED and bad == 0:
            found.append({"seat_id": seat, "propose": design.ACTIVE, "source": "role_observation", "by": BY,
                          "why": ACTIVE_WHY.format(days=window_days, good=n["accepted"], n=decided),
                          "evidence": evidence})
    return found


def growth(vid: str, change: str = "the AI CEO's scheduled observation") -> int:
    """FU-3172 - the growth re-read on the AI CEO's scheduled run: G109's re-read (with the role findings above),
    proposals only. Returns how many were filed."""
    from agentic_core.api import vsb as _vsb
    from agentic_core.org import design
    v = _vsb._load_vsb(vid)
    if not isinstance(v, dict) or not design.designed(v):
        return 0
    return len(design.reread(v, change))
