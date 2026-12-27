"""
Transformation Orchestration — the whole Transformation run THROUGH the IDBO's own
VSB delivery organisation, end to end, as one verified living workflow:

  Chief (Owner's digital twin)
    → living Business Plan (Aims · Mission · Objectives)
      → Strategy → Board of specialist Directors
        → Action planning (timelined, resourced tasks)
          → AI CEO → integration to living systems (BMS · QMS · DCS · EMS)
            → specialist C-Suite → their Centres of Excellence (CoE)
              → coordinated in the Business Transformation Office (BTO)
                + Change Control (arms-length agency)
                + Build-to-Order · Products Catalogue
                + Biomimetic systems + Digital resources
                  (Engines · Reactors · Incubators · Laboratories · Factories · Generators · Simulators)
              → Chief + VSB structural twin template + one projection (not a simulation)

Every stage federates a REAL existing module (no duplication), fires a biomimetic
nervous signal (responsive), and is constitutionally governed (gaas.v5 → UEG).
The cascade is DETERMINISTIC-first (fast, always works without an AI key). Each stage reports
`verified` in THREE states with a `basis` sentence (W461): true — a real check ran and passed;
false — a real check ran and failed; null — NOT ASSESSABLE, nothing real was checked. W481 adds what
KIND of check ran (`checks`): presence (something the platform always creates exists — CANNOT fail, so
never 'verified'), decision (an arms-length verdict came back), artifact (a write that could fail),
provenance (who served a call), delivery (a DELIVERED outcome was measured), none (nothing checked).
The run is `validated` only when a DELIVERY check verified, no checked stage failed and the gate
returned 'allowed'; with no delivery check it is NOT ASSESSABLE (null), which is what every run
returns today — no stage measures delivery yet. Only a run that verified delivery writes onto the
Owner's living plan. `deep=true`
additionally runs the Chief's cognition on the owned native swarm.

    POST /api/v1/transformation/orchestrate
    GET  /api/v1/transformation/orchestrate/runs
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from agentic_core.config import data_path
from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from agentic_core.auth.core import auth_enabled, get_current_user   # W1075
from pydantic import BaseModel

from agentic_core.api._strict_models import STRICT

from agentic_core.gaas.v5 import UnifiedConstitutionalInterceptorV16Omega, UEGLogger
from agentic_core.api._ai_provenance import (reply_evidence as _reply_evidence)   # W727

router = APIRouter(prefix="/api/v1/transformation", tags=["transformation-orchestration"])

_UEG = UEGLogger()
_GOV = UnifiedConstitutionalInterceptorV16Omega("transformation-orchestration-node", _UEG)
_RUNS = data_path("transformation_runs")


def _fire(signal_type: str, source: str, msg: str, intensity: float = 0.6) -> bool:
    try:
        from agentic_core.organism.biobus import biobus
        biobus.fire_signal(signal_type, source, msg, intensity)
        return True
    except Exception:
        return False


def _save_run(run: Dict[str, Any]) -> None:
    #  W1517 (FU-1917) - WRITTEN WHOLE BY REPLACE (atomic_write_json: a temporary file in the same folder, flushed
    #  and fsynced, then os.replace), so a kill mid-write never leaves a run record half written for the listing to
    #  meet; a write that fails leaves the folder as it was
    from agentic_core import made_files
    made_files.refuse_ended()                         # FU-3826 - erased while this ran: nothing of theirs comes back
    from agentic_core.config import atomic_write_json
    atomic_write_json(_RUNS / f"{run['transformation_id']}.json", run)


def summarise_validation(cascade: List[Dict[str, Any]], governance: Dict[str, Any], signals: int,
                         native_cognition: Any = None) -> Dict[str, Any]:
    """W481 (FU-122) — the run's verdict, as its own function so the rule can be exercised directly:
    a presence check never counts as verified, and only a DELIVERY check can make a run validated."""
    # W481 (FU-122, sweep S1.0 · S2.1 · S6.0) — 'validated' used to follow from presence checks that
    # cannot fail: a Chief the Board always resolves, seven constant directors, three seeded objectives,
    # a health reading that is never None, a filed change request, a written file. The run was certified
    # end-to-end "From Chief To Build-to-Order" while the stages that would show delivery (Action
    # Planning, C-Suite, BTO) were all not assessable. A run is validated only when a DELIVERY check
    # verified something; until one exists the honest answer is 'not assessable', and a run that
    # verified no delivery never writes onto the Owner's living plan.
    assessable_stages = sum(1 for s in cascade if s["verified"] is not None)
    verified_stages = sum(1 for s in cascade if s["verified"] is True)
    failed_stages = sum(1 for s in cascade if s["verified"] is False)
    not_assessable = len(cascade) - assessable_stages
    presence_stages = sum(1 for s in cascade if s.get("checks") == "presence")
    delivery_verified = [s["step"] for s in cascade if s.get("checks") == "delivery" and s["verified"] is True]
    end_to_end = (cascade[0]["tier"].startswith("Chief") and
                  any("Build-to-Order" in (s.get("delegates_to") or "") or
                      s["tier"].startswith("Business Transformation") for s in cascade))
    if failed_stages:
        validated, why = False, f"{failed_stages} stage(s) were checked and did not verify"
    elif governance.get("status") != "allowed":
        validated, why = False, f"governance: {governance.get('status')}"
    elif not delivery_verified:
        validated, why = None, ("no stage checks a DELIVERED outcome — this run verified only presence, a "
                                "governance decision and a written artifact")
    else:
        validated, why = True, f"delivery verified at stage(s) {delivery_verified}, governance allowed"
    _verified_words = "; ".join(f"{s['tier']}: {s['basis']}" for s in cascade if s["verified"] is True) or "nothing"
    validation = {
        "stages": len(cascade), "assessable_stages": assessable_stages,
        "verified_stages": verified_stages, "failed_stages": failed_stages,
        "not_assessable_stages": not_assessable, "presence_stages": presence_stages,
        "delivery_verified_stages": delivery_verified,
        "end_to_end_chief_to_bto": bool(end_to_end),
        "biomimetic_signals_fired": signals,
        "governed": governance.get("status") not in (None, "ungoverned"),
        "validated": validated,                                   # True · False · None (not assessable)
        "validated_basis": why,
        "validated_rule": ("validated only when a DELIVERY check verified a delivered outcome, no checked stage "
                           "failed and governance 'allowed'; presence checks (something the platform always "
                           "creates exists) never count, and a run with no delivery check is NOT ASSESSABLE"),
        "ai_in_house": bool(native_cognition and "error" not in native_cognition
                            and not native_cognition.get("any_external", False)),
        "report": (f"The cascade ran {len(cascade)} stages of the delegation chain. Verified: {_verified_words}. "
                   f"{not_assessable} stage(s) were not assessable — {presence_stages} of them presence checks that "
                   f"cannot fail, {not_assessable - presence_stages} that checked nothing. "
                   + ("Not validated: " + why + "." if validated is not True else "Validated: " + why + ".")
                   + f" {signals} biomimetic signals fired; governance: {governance.get('status')}."),
    }
    return validation


class _NotAssessable(Exception):
    """W481 — raised to skip the outcome record for a run whose verdict is 'not assessable'."""


# ── Request ───────────────────────────────────────────────────────────────────
class OrchestrateRequest(BaseModel):
    model_config = STRICT   # W628 (FU-398): an undeclared field here is a lost instruction - see _strict_models
    objective: str = ""                 # the transformation objective (defaults to the live vision gap)
    scope: str = "workstation"          # business-plan scope (a vsb_id or 'workstation')
    owner_id: str = ""               # W812 (FU-1153) - none named: the plan's own owner, else the configured one
    domain: str = "enterprise"
    deep: bool = False                  # also run the Chief's cognition on Workstation's OWN native AI swarm (in-house, always works)
    # W581 (FU-313) — DECLARED, because an undeclared field is DISCARDED and the caller still gets a 200.
    # These two were being sent here and vanishing, so a transformation could be promised in a number of
    # rounds at a stated confidence and nothing anywhere held the promise. They are threaded to the change
    # the orchestration files under Change Control, which is the record a variance can be read back from.
    committed_rounds: int | None = None
    confidence: float | None = None
    commitment_basis: str = ""


# ── The cascade ───────────────────────────────────────────────────────────────
from agentic_core.api.operational_excellence import spans_run    # W847 (FU-1121)


@router.post("/orchestrate")
@spans_run("transformation")       # W847 (FU-1121) - every run inside it is held
async def orchestrate(req: OrchestrateRequest, user: dict | None = Depends(get_current_user)):
    #  W1075 - WHOSE PLAN IT IS. A run reads its scope's business plan, writes the plan back, files a change and saves
    #  a twin under the scope, and it took no person at all: any caller ran it on another person's entity. The plan's
    #  own routes decide who reaches a scope (business_plan.caller_may_reach), and this is held to the same rule.
    from agentic_core.api.business_plan import _reach_or_404
    _reach_or_404(user, req.scope)
    from agentic_core import help_first as _hf3610     # G190 review 2 - before a run is made: it kept the help as its output
    _hf3610.refuse(("the objective", req.objective))
    _t0 = time.perf_counter()
    signals = 0
    cascade: List[Dict[str, Any]] = []

    def stage(step, tier, delegates_to, action, output, verified, signal_type="motor", basis=None,
              checks="presence"):
        """W461 — `verified` is THREE-state: True (a real check ran and passed), False (a real check ran
        and failed), None (NOT ASSESSABLE — nothing real was checked). It used to be coerced with
        bool(), so a stage that checks nothing could only be reported as verified. `basis` says, in
        words, what the verdict rests on.

        W481 (FU-122, sweep S1.0/S2.1/S6.0) — `checks` says what KIND of check it was, because "verified"
        was being reported for checks that cannot fail on a normal entity: a Chief the Board always
        resolves, seven constant directors, three seeded objectives, a health reading that is never None.
        presence  — something the platform always creates exists (CANNOT fail: never 'verified')
        decision  — an arms-length decision came back (approved / held / rejected)
        artifact  — a write happened and could have failed
        delivery  — a DELIVERED outcome of this transformation was measured
        Only a delivery check can make a run 'validated'."""
        nonlocal signals
        if _fire(signal_type, f"transform.{tier}", action[:80], 0.6):
            signals += 1
        cascade.append({"step": step, "tier": tier, "delegates_to": delegates_to,
                        "action": action, "output": output,
                        "verified": None if verified is None else bool(verified),
                        "checks": checks,          # W481 — presence · decision · artifact · delivery · none
                        "basis": basis, "signal": signal_type})

    # ── live state (drives DYNAMIC behaviour) ──
    realisation: Dict[str, Any] = {}
    try:
        from agentic_core.api.transformation import _realise
        realisation = _realise()
    except Exception:
        pass
    open_pillars = [p for p in realisation.get("pillars", []) if p.get("status") != "realised"]

    plan: Dict[str, Any] = {}
    try:
        from agentic_core.api.business_plan import _load
        plan = _load(req.scope)
    except Exception:
        pass
    objectives = plan.get("objectives", [])
    objective = req.objective or (objectives[0]["title"] if objectives else
                                  "Close the remaining vision→realisation gap and reach launch-ready.")

    # ── 1 · Chief (Owner's digital twin) sets the mandate from the living plan ──
    #  W812 (FU-1153) - the owner the request named, else the plan's own (an entity's plan carries its owner), else
    #  the configured single-user owner; never a name in the code
    from agentic_core.config import single_user_owner as _suo812
    _owner812 = req.owner_id or plan.get("owner") or _suo812()["owner_id"]
    board = {}
    try:
        from agentic_core.api.board import board_for_owner
        board = board_for_owner(_owner812, plan.get("vision", ""))
    except Exception:
        pass
    chief = board.get("chief", {"title": f"Chief — {_owner812}'s charter and instructions (no twin model)"})
    stage(1, "Chief (the Owner's charter)", "Board",
          f"Set the transformation mandate: {objective}",
          {"chief": chief.get("title"),
           "mission": plan.get("mission", ""), "vision": plan.get("vision", ""),
           "aims": plan.get("aims", []), "objective": objective,
           "realisation": realisation.get("overall_realisation")},
          verified=(None if board.get("chief") else False), signal_type="cognitive", checks="presence",
          basis=("presence only: the Owner's Board always resolves a Chief, so this check cannot fail "
                 "— nothing about the mandate is verified" if board.get("chief") else
                 "no Chief could be resolved — the Board lookup returned none (the title shown is a placeholder)"))

    # ── 2 · Strategy → Board of specialist Directors ──
    directors = board.get("directors", [])
    director_themes = [{"director": d.get("title") or d.get("name") or d.get("id"),
                        "theme": objectives[i % len(objectives)]["title"] if objectives else objective}
                       for i, d in enumerate(directors)] or [{"director": "Board", "theme": objective}]
    stage(2, "Board of Directors", "Action Planning",
          f"Deliver strategy via {len(directors)} specialist directors",
          {"directors": director_themes,
           "governance": board.get("governance", "arms-length: Board directs the AI CEO")},
          verified=(None if directors else False), checks="presence",
          basis=(f"presence only: {len(directors)} specialist director(s) exist on the Board (a constant roster) "
                 "— no strategy delivery is verified" if directors else
                 "the Board has no specialist directors"))

    # ── 3 · Action planning — timelined, resourced tasks (ADAPTIVE: gap→tier) ──
    try:
        from agentic_core.api.resource_fabric import _REGISTRY
        registry = list(_REGISTRY)
    except Exception:
        registry = []
    proc_engines = [r["name"] for r in registry if r.get("resource_class") == "process_intelligence"][:6]
    action_items = []
    src = objectives or [{"title": objective}]
    for i, o in enumerate(src):
        action_items.append({
            "objective": o.get("title"),
            "owner_tier": (open_pillars[i % len(open_pillars)]["id"] if open_pillars else "AI CEO"),
            "timeline": o.get("timeline") or f"Q{(i % 4) + 1} 2026",
            "engines": proc_engines[: (i % 3) + 2] or ["Genesis"],
            "status": o.get("status", "planned"),
        })
    stage(3, "Action Planning Office", "AI CEO",
          "Resourced action plan with timelines, routed gap→owning-tier (adaptive)",
          {"tasks": action_items},
          verified=None, checks=("presence" if objectives else "none"),
          basis=(f"presence only: {len(action_items)} task(s) were composed from the plan's objectives, which every "
                 "entity is seeded with — no resourcing or progress is verified" if objectives else
                 "not assessable — one task derived from the request; there are no plan objectives to resource"))

    # ── 4 · AI CEO → integrate the living management systems (BMS·QMS·DCS·EMS) ──
    living_systems = {"QMS": "ISO 9001 quality", "BMS": "business management",
                      "DCS": "document control", "EMS": "ISO 14001 environmental"}
    organism = {}
    try:
        from agentic_core.organism.immune import immune
        organism["immune"] = immune.status()
    except Exception:
        pass
    try:
        from agentic_core.organism.nervous import nervous
        organism["nervous"] = nervous.status()
    except Exception:
        pass
    from agentic_core.organism.immune import HEALTH_SCOPE as _HEALTH_SCOPE_W637
    stage(4, "AI CEO", "C-Suite",
          "Integrate the living systems (BMS·QMS·DCS·EMS) + organism telemetry",
          {"living_systems": living_systems,
           "organism_health": organism.get("immune", {}).get("health"),
           "organism_health_basis": _HEALTH_SCOPE_W637,   # W637 — one sentence, one home (was W635's typed copy)
           "organism_health_observations": (organism.get("immune", {}) or {}).get("observations_in_window"),   # W658
           "organism_health_observed_basis": (organism.get("immune", {}) or {}).get("observed_basis"),
           "arousal": organism.get("nervous", {}).get("arousal_state")},
          verified=(None if (organism.get("immune", {}) or {}).get("health") is not None else False),
          checks="presence",
          basis=("presence only: organism telemetry was read (immune health, nervous arousal); the BMS·QMS·DCS·EMS "
                 "list is a static label and no integration is checked"
                 if (organism.get("immune", {}) or {}).get("health") is not None else
                 "no organism telemetry could be read"))

    # ── 5 · specialist C-Suite → their Centres of Excellence ──
    csuite_to_coe = {
        "CFO": ["Commercial", "Capital"], "CTO": ["Engineering", "Architecture"],
        "COO": ["Operations", "BTO"], "CLO": ["Compliance", "Legal"],
        "CSO": ["Science", "Research"], "CXO": ["Design", "Experience"],
    }
    stage(5, "C-Suite", "Centres of Excellence",
          "Delegate to specialist C-Suite, each driving their CoE",
          {"delegation": csuite_to_coe},
          verified=None, checks="none", basis="not assessable — static delegation map — nothing is checked")

    # ── 6 · BTO + Build-to-Order + Products + Digital Resources + Biomimetics ──
    # Operational delivery resources = the digital resources the Build-to-Order engine assembles.
    operational_delivery_resources = [r["name"] for r in registry if r.get("resource_class") == "digital_resource"] or \
        ["Engine", "Reactor", "Incubator", "Laboratory", "Factory", "Generator", "Simulator"]
    biomimetic = [r["name"] for r in registry if r.get("resource_class") == "organism_system"]
    # Products/Services catalogue = what Build-to-Order actually delivers (the REAL platform catalogue).
    try:
        from agentic_core.catalog.api import served_products   # W470 — what Build-to-Order can deliver
        products_services_catalogue = [
            {"name": p.get("name") or p.get("title") or p.get("slug"), "slug": p.get("slug"),
             "tagline": p.get("tagline") or p.get("description", "")[:120]}
            for p in served_products()
        ]
    except Exception:
        products_services_catalogue = []
    # ── 6 · BTO → Build-to-Order: THE DELIVERY CHECK (W507, P2.8(5) / FU-232) ─────────────────────
    #
    # This stage used to read two lists and check nothing, and said so. That was the ONLY thing stopping a
    # run from ever being validated: `delivery_verified` filters checks == "delivery", no stage declared it,
    # so `validated` was never True and the §5 loop closure below - which advances a driving plan objective
    # planned→in_progress - had never fired in production.
    #
    # It now DELIVERS one artefact through the living-deliverables engine and verifies THE RECORD LANDED,
    # which is a different question from whether the call returned. A run that delivered nothing reports
    # verified=False, which is what makes P2.8(5)'s bar real: a route that exists is not a delivery.
    _delivered, _deliver_basis, _delivery_attempted = None, None, True
    try:
        from agentic_core.api.deliverables import ProduceRequest, _load as _deliv_load, produce as _produce
        _d = await _produce(ProduceRequest(
            type="report",
            title=f"Transformation delivery — {objective[:60]}",
            brief=(f"Build-to-order delivery for the transformation of «{req.scope}». Objective: {objective}. "
                   f"State the delivered outcome and what remains."),
            domain=getattr(req, "domain", None) or "general"))
        _did = (_d or {}).get("id")
        # THE RECORD, not the call's return value: a produce() that answered and persisted nothing has
        # delivered nothing, and that is exactly the case this check exists to catch.
        _landed = bool(_did) and any(r.get("id") == _did for r in (_deliv_load() or []))
        _qms = (((_d or {}).get("quality_assurance") or {}).get("quality") or {}).get("qms_gate_passed")
        # W508 — THE THREE STATES, mapped to what actually happened rather than to a boolean.
        # The first cut set verified=False whenever the QMS gate did not pass, which lumped two different
        # facts together: a delivery that produced NOTHING (a real failure) and a delivery that produced a
        # record nothing assessed (not assessable). Driving it showed the difference immediately — a record
        # landed with a QMS verdict of None and the run reported validated=False, filing a failure against a
        # resource that had in fact delivered. This module's own stage() docstring demands three states, and
        # M-VERIF-10 in the delivery method says the same; applying it to this new code is the point.
        if _landed and _qms is True:
            _delivered = True
            _deliver_basis = (f"DELIVERED and ATTESTED: deliverable {_did} was produced through the §13 "
                              f"living-deliverables engine for this transformation, its record is in the "
                              f"store, and the QMS gate passed")
        elif _landed and _qms is False:
            _delivered = False
            _deliver_basis = (f"delivery RAN and the gate REFUSED it: deliverable {_did} landed and its QMS "
                              f"gate returned False, so the outcome is not attested and is not counted")
        elif _landed:
            _delivered = None
            _deliver_basis = (f"NOT ASSESSABLE: deliverable {_did} landed in the store, so something WAS "
                              f"delivered, but its QMS gate returned {_qms!r} — nothing assessed the outcome. "
                              f"This is not a failed delivery and is not an attested one")
        else:
            _delivered = False
            _deliver_basis = (f"NOTHING WAS DELIVERED: the engine answered but no record landed (id {_did!r}), "
                              f"so whatever the call returned, this transformation delivered nothing")
    except Exception as _de:
        _delivered, _delivery_attempted = None, False
        _deliver_basis = (f"not assessable — the delivery could not be attempted "
                          f"({_de.__class__.__name__}: {_de}); no delivery is claimed either way")

    stage(6, "Business Transformation Office", "Build-to-Order",
          "Coordinate delivery via BTO → Build-to-Order, assembling operational delivery resources and the products/services catalogue, and DELIVER one artefact through the living-deliverables engine",
          {"operational_delivery_resources": operational_delivery_resources,
           "biomimetic_systems": biomimetic,
           "products_services_catalogue": [p["name"] for p in products_services_catalogue],
           "build_to_order": "/api/v1/bto/configure", "products": "/api/v1/catalog/products",
           "delivered": _delivered, "delivery_basis": _deliver_basis},
          verified=_delivered,
          # W508 — `checks` is the KIND of check, `verified` is its OUTCOME, and the first cut confused them:
          # it set checks="none" whenever the outcome was None, so a delivery that RAN and could not attest
          # was recorded as a stage where no check was attempted. That is a nature field reporting an outcome,
          # the W491 class and M-MEAS-03 in the delivery method. The kind is "delivery" whenever a delivery was
          # attempted at all; only the exception path — where it could not be attempted — is "none".
          checks=("none" if _delivery_attempted is False else "delivery"),
          basis=_deliver_basis)

    # ── 7 · Change Control (arms-length governance of the transformation) ──
    cca = {}
    try:
        from agentic_core.api.change_control import submit_change, SubmitChangeRequest
        cca = await submit_change(SubmitChangeRequest(
            title=f"Transformation: {objective[:80]}",
            change_type="config_minor",
            description=f"End-to-end transformation orchestration for scope '{req.scope}'.",
            rationale="Close the vision→realisation gap via the VSB delivery org.",
            affected_systems=["transformation", "business_plan", "board"],
            submitted_by="transformation_orchestrator", vsb_id=req.scope if req.scope != "workstation" else None,
            # W581 (FU-313) — the promise travels with the change. submit_change REFUSES a commitment
            # with no basis, so a default is supplied here naming where it came from rather than letting
            # a caller's figure be stored unexplained; a caller's own basis wins when they give one.
            committed_rounds=req.committed_rounds,
            confidence=req.confidence,
            commitment_basis=(req.commitment_basis.strip()
                              or ("declared by the caller of /transformation/orchestrate for scope "
                                  f"'{req.scope}'; no basis was given with it"
                                  if (req.committed_rounds is not None or req.confidence is not None)
                                  else "")),
        ))
    except Exception as e:
        cca = {"error": str(e)[:120]}
    #  W581 (FU-313) — what this run PROMISED, on the run's own output. A commitment held only on the CCA
    #  record is invisible to whoever reads the orchestration that made it.
    _commitment_echo = None
    if isinstance(cca, dict):
        _commitment_echo = cca.get("commitment")
    stage(7, "Change Control Agency (arms-length)", "Digital Twin",
          "Submit the transformation under arms-length change control",
          # W459 — these read `change_id`/`tier`, which submit_change has never returned (it
          # returns cca_id / impact_tier / status), so stage 7 reported nulls while claiming verified
          # W581 (FU-313) — and WHAT WAS PROMISED, on the run's own output. `commitment` is None when the
          # caller promised nothing, which is different from a promise of zero and is why the basis below
          # says which case it is.
          {"change_id": cca.get("cca_id"), "tier": cca.get("impact_tier"),
           "status": cca.get("status"),
           # W581 (FU-313) — the structured fact only. A prose `commitment_basis` lived here and reached
           # NOBODY: TransformationDashboard renders a stage's step, tier, action, verified, checks and
           # basis, never its `output`. The sentence moved into this stage's `basis` below, which the page
           # does consume; `commitment` stays because the CCA page renders it properly.
           "commitment": _commitment_echo},
          # W481 — filing is not a verdict: an approved decision verifies, a held or rejected one FAILS,
          # and a request still awaiting a decision is not assessable.
          verified=(None if not cca.get("cca_id") or str(cca.get("status") or "").lower() in ("submitted", "pending", "")
                    else str(cca.get("status")).lower() in ("approved", "auto_approved", "implemented")) if cca.get("cca_id") else False,
          checks="decision",
          basis=((("" if not _commitment_echo else
                   (f"{_commitment_echo.get('committed_rounds')} round(s) promised"
                    + (f" at a DECLARED confidence of {_commitment_echo.get('confidence')}"
                       if _commitment_echo.get("confidence_is_declared") else "")
                    + "; the variance is read back at the outcome. "))) +
                 (f"change request {cca.get('cca_id')} was {cca.get('status')}"
                  if str(cca.get("status") or "").lower() not in ("submitted", "pending", "")
                  else f"change request {cca.get('cca_id')} filed and awaiting a decision — not assessable")
                 if cca.get("cca_id") else
                 f"no change request was filed ({cca.get('error') or 'no id returned'})"))

    # ── 8 · Chief + VSB digital-twin model generation & simulation ──
    twin = _generate_vsb_twin(req, chief, director_themes, action_items, organism, realisation,
                              owner=(user if isinstance(user, dict) else None))      # F03 (W1972) - whose twin
    stage(8, "Digital Twin Studio", "Validation",
          "Generate the VSB structural twin model and compute a projection from live state (not a simulation)",
          {"model_id": twin["model_id"], "components": twin["components"],
           "projection": twin["projection"]},
          verified=bool(twin.get("persisted")), signal_type="cognitive", checks="artifact",
          basis=(f"artifact only: twin model {twin['model_id']} was written to the digital-twin store as a structural "
                 "template — nothing about the transformation is verified by the write"
                 if twin.get("persisted") else
                 f"the twin model was generated but NOT persisted ({twin.get('persist_error') or 'unknown error'})"))

    # ── 9 · (deep) the Chief's cognition runs on Workstation's OWN native AI swarm ──
    native_cognition = None
    if req.deep:
        try:
            from agentic_core.ai import gateway as _w2909_gateway
            ctx = (f"Objective: {objective}\nMission: {plan.get('mission', '')}\n"
                   f"Vision: {plan.get('vision', '')}\n"
                   #  W672 (ledger v16 R6.6) - the swarm was told these were the open gaps of the vision
                   f"Pillars with an unmet presence check (API coverage, not delivery): "
                   f"{[p.get('name') or p.get('id') for p in open_pillars][:6]}")
            #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): the objective and the plan, of its scope's entity and domain
            from agentic_core.ai import data_class as _dc1754
            from agentic_core.ai import forecast_rule as _fr3037
            #  G149 (FU-3037) - the objective is the ask: the forecast-figure rule reads it at the one point
            with _dc1754.by_rule([_dc1754.entity_domain(req.scope), req.domain], ctx), _fr3037.asking(objective):
                #  W2909 - the deep swarm goes through the gate (the gaas.v5 interceptor below runs after it, over an
                #  attestation, and never saw the model)
                swarm_res = await _w2909_gateway.governed(
                    "swarm", "transformation",
                    context=ctx,
                    stages=[
                        {"role": "chief-analyst", "instruction": "Analyse the objective against mission/vision and the open gaps."},
                        {"role": "strategist", "instruction": "Design the strategy and the highest-leverage next moves."},
                        {"role": "synthesiser", "instruction": "Synthesise a concise executive recommendation for the AI CEO."},
                    ],
                    timeout=10.0,
                )
            if swarm_res.get("refused") or swarm_res.get("trusted") is False:
                #  W2909 - refused, or not checked: no cognition is reported, and the stage says why
                _why2909 = (swarm_res.get("governance_checkpoint") or {}).get("refused_reason") or "refused by the policy gate"
                native_cognition = {"refused": True, "error": f"constitutional refusal: {_why2909}"[:120],
                                    "governance_checkpoint": swarm_res.get("governance_checkpoint")}
                stage(9, "Native AI Swarm (owned)", "AI CEO",
                      "Run the Chief's cognition on Workstation's OWN native swarm (in-house-first)",
                      {"refused": True, "reason": _why2909}, verified=False, signal_type="cognitive",
                      basis=f"not run: the policy gate refused it ({_why2909})", checks="provenance")
            else:
                native_cognition = {**_reply_evidence(), 
                    "posture": "in-house-first",
                    "stages": swarm_res["stages"],
                    "any_external": swarm_res["any_external"],
                    "served_by": [t["served_by"] for t in swarm_res["trace"]],
                    "trace": [{**_reply_evidence(t['served_by']), "role": t["role"], "served_by": t["served_by"], "output": t["output"][:400]}
                              for t in swarm_res["trace"]],
                    "synthesis": swarm_res["final"][:800],
                }
                _served = native_cognition["served_by"]
                if not swarm_res["trace"]:
                    _v9, _b9 = False, "the swarm returned no stages"
                elif all(s == "native" for s in _served):
                    _v9, _b9 = None, "not assessable — floor-served: the deterministic floor cannot fail this check"
                else:
                    _v9, _b9 = True, f"served by an owned model ({', '.join(sorted(set(_served)))})"
                stage(9, "Native AI Swarm (owned)", "AI CEO",
                      "Run the Chief's cognition on Workstation's OWN native swarm (in-house-first)",
                      {**_reply_evidence(), "served_by": _served, "any_external": native_cognition["any_external"],
                       "synthesis": native_cognition["synthesis"][:200]},
                      verified=_v9, signal_type="cognitive", basis=_b9, checks="provenance")
        except Exception as e:
            native_cognition = {"error": str(e)[:120]}

    # ── constitutional governance over the whole cascade ──
    async def _attest() -> str:
        return "Transformation orchestrated through the VSB delivery org under v16-Omega supervision."
    try:
        gov = await _GOV.intercept({"intent": "transformation_orchestrate", "domain": req.domain}, _attest)
        # W494 (FU-130) — same class: the gate never saw what the delivery org produced
        from agentic_core.gaas.v5 import intent_gate_result
        governance = intent_gate_result(gov.status, gov.checkpoint_id, gov.node)
    except Exception as e:
        governance = {"status": "ungoverned", "error": str(e)[:120]}

    # ── 9 · validation summary ──
    # W461 — a stage that checks nothing is NOT ASSESSABLE and never counts as verified; the run is
    # validated only when every assessable stage verified AND the gate ALLOWED it. The old rule counted
    # constant True stages and accepted any governance status except None/ungoverned/blocked — so a
    # 'halted' or 'partial' run validated, and a validated run writes onto the Owner's living plan.
    validation = summarise_validation(cascade, governance, signals, native_cognition)

    # W508 (P2.10 — the weaving) — THE RUN IS CHECKED AGAINST THE METHOD IT WAS PRODUCED UNDER, from its own
    # artefact. Four method lessons are properties of a cascade's output and are genuinely checkable here: a
    # three-state verdict with a basis on every stage; a check that CANNOT fail never reporting success; a
    # figure whose denominator is what was ASSESSABLE rather than what exists; and an unassessed stage saying
    # why. The rest stay NOT_ASSESSABLE, because a cascade's output cannot show whether a blind was added.
    #
    # This is the learning made operative rather than merely served: the platform applies its own delivery
    # method to its own delivery, and reports where it could not.
    try:
        from agentic_core.api.method import check_cascade as _check_cascade
        _method_check = _check_cascade(cascade, validation)
    except Exception as _mce:                       # noqa: BLE001 — recorded; never silently omitted
        _method_check = {"method_available": False,
                         "why": f"the method check could not run ({_mce.__class__.__name__}: {_mce})",
                         "note": "this run is NOT reported as method-checked"}

    run = {
        "transformation_id": f"tx-{uuid.uuid4().hex[:10]}",
        "scope": req.scope, "objective": objective,
        #  FU-3826 - who asked for the run, for their erasure and their file (none with sign-in off)
        **({"asked_by": user["username"]} if auth_enabled() and isinstance(user, dict) and user.get("username") else {}),
        "realisation_before": realisation.get("overall_realisation"),
        "cascade": cascade, "digital_twin": twin,
        # First-class Build-to-Order outputs (the operational delivery resources assembled + the
        # products/services catalogue the transformation actually delivers).
        "operational_delivery_resources": operational_delivery_resources,
        "products_services_catalogue": products_services_catalogue,
        "native_cognition": native_cognition,
        "governance": governance, "validation": validation,
        # W508 — carried on the run, because a check computed and not reported is rendered nowhere
        "method_check": _method_check,
        #  ledger v17 (FU-949) - two literals stood here beside `responsive`, stored on every run and true
        #  whatever the run did. Nothing computed them and nothing reads them; they are gone. `responsive`
        #  is computed and stays.
        "responsive": signals > 0,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    try:
        _save_run(run)
    except Exception:
        pass
    # §5 loop closure (W266) — a VALIDATED transformation whose mandate CAME FROM the living plan
    # writes its delivery back onto the driving objective (an auditable review + planned→in_progress).
    # An ad-hoc req.objective must NOT touch the plan; never auto-'done' (completion stays the
    # Owner's decision). Best-effort — the transformation never fails on plan I/O.
    try:
        if validation.get("validated") is True and validation.get("delivery_verified_stages") and objectives:
            driving = None
            if not req.objective:
                driving = objectives[0]                      # the mandate was taken from the plan
            else:
                driving = next((o for o in objectives if o.get("title") == req.objective), None)
            if driving is not None:
                from agentic_core.api.business_plan import _load as _bp_load, _save as _bp_save
                fresh = _bp_load(req.scope)
                tgt = next((o for o in fresh.get("objectives", []) if o.get("id") == driving.get("id")), None)
                if tgt is not None:
                    tgt.setdefault("reviews", []).append({
                        "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                        "progress_pct": tgt.get("progress_pct", 0),
                        "status": "in_progress" if tgt.get("status") == "planned" else tgt.get("status"),
                        "note": (f"Transformation delivery {run['transformation_id']} — "
                                 f"{validation.get('verified_stages')}/{validation.get('assessable_stages')} "
                                 f"assessable stages verified, governance {governance.get('status')}"),
                        "transformation": {"transformation_id": run["transformation_id"],
                                           "validated": validation.get("validated"),
                                           "twin_model_id": (twin or {}).get("model_id"),
                                           "governance": governance.get("status")},
                    })
                    if tgt.get("status") == "planned":
                        tgt["status"] = "in_progress"
                    _bp_save(fresh)
                    run["plan_objective_advanced"] = tgt.get("id")
    except Exception as e:
        # W481 — a swallowed write-back hid a NameError for a whole round: the run says it could not write
        run["plan_write_back_error"] = str(e)[:160]
    try:
        if validation.get("validated") is None:
            run["outcome_not_recorded"] = ("not assessable: no delivery check ran, so neither a success "
                                            "nor a failure is filed against this resource")
            raise _NotAssessable()
        from agentic_core.api.operational_excellence import record_outcome
        nc = native_cognition or {}
        record_outcome("transformation", "transformation_orchestrate",
                       served_by=(nc.get("served_by") or ["native"])[0],
                       is_external=bool(nc.get("any_external")),
                       duration_ms=int((time.perf_counter() - _t0) * 1000),
                       # W481 (refutation) — `validated` is three-state: a NOT ASSESSABLE run is not a failure.
                       # Only a run with a verdict is filed; otherwise nothing is claimed either way.
                       # W495 (FU-125, S7.3) — `validated` is this run's verdict, so it is passed as
                       # the gate rather than only as "did it return something"
                       success=bool(validation.get("validated")),
                       quality_gate=validation.get("validated"),
                       ref=run["transformation_id"],
                       vsb_id=req.scope if req.scope != "workstation" else None)
    except _NotAssessable:
        pass
    except Exception:
        pass
    return run


def _generate_vsb_twin(req, chief, directors, action_items, organism, realisation, owner=None) -> Dict[str, Any]:
    """Build a STRUCTURAL template of the VSB delegation chain (deterministic) and compute one
    PROJECTION from live state, then persist it via the digital_twin store.

    W481 (FU-122, sweep S1.1 · S2.2 · S6.1 · S8.1) — this is not a simulation and nothing is trained.
    The old code persisted the arithmetic as a `simulation` with the verdict 'stable-and-improving',
    which is impossible: projected = coverage × (0.5 + 0.5 × health) with health ≤ 1, so the projection
    can never exceed the current figure. It also listed 'Chief (owner twin)' as a component and wrote
    the API-surface-coverage proxy into the model as `vision_realisation`, while the Board page states
    that no twin model is trained."""
    components = ["Chief (the Owner's charter — not a trained twin)", "Board of Directors", "AI CEO", "C-Suite", "CoE",
                  "Business Transformation Office", "Build-to-Order", "Living systems (BMS·QMS·DCS·EMS)",
                  "Change Control", "Biomimetic organism", "Digital resources"]
    health = (organism.get("immune", {}) or {}).get("health", 0.9)
    real = realisation.get("overall_realisation", 1.0) or 1.0
    model_spec = (
        f"# VSB Digital Twin — {req.scope}\n\n"
        f"## System Boundary\nThe VSB delivery organisation, from the Chief ({chief.get('title')}) "
        "down to Build-to-Order, plus its living systems and biomimetic organism.\n\n"
        "## Components\n" + "\n".join(f"- {c}" for c in components) + "\n\n"
        "## Feedback Loops\n- Delegation cascade (Chief→Board→AI CEO→C-Suite→CoE→BTO) — forward drive.\n"
        "- Change Control (arms-length) — negative feedback / governance damping.\n"
        "- Biomimetic homeostasis (immune·nervous·metabolic) — stabilising feedback.\n"
        "- Transformation tick (realisation→alignment) — error-correcting loop.\n\n"
        "## State Variables\n"
        f"- api_surface_coverage = {real} (what /transformation/realisation measures: routes mounted and "
        "stores non-empty \u2014 NOT delivery)\n- organism_health = {health}\n".format(real=real, health=health) +
        f"- open_objectives = {sum(1 for a in action_items if a.get('status') != 'done')}\n\n"
        "## Governing Dynamics\nDelivery rate ∝ organism_health × delegation_depth; "
        "governance refuses changes that reduce realisation or breach the constitution.\n"
    )
    model_id = f"twin-{uuid.uuid4().hex[:10]}"
    model = {
        "model_id": model_id, "system_name": f"VSB {req.scope}",
        "system_description": "Structural template of the VSB delivery organisation (not a trained twin)",
        "domain": req.domain, "model_type": "organisational_template", "trained": False,
        "template_note": "a structural template written by the transformation cascade \u2014 no model is trained "
                         "and nothing is simulated",
        "complexity": "complex",
        #  F03 (W1972) - the twin store is owner-scoped: the template is stamped with the person who ran the cascade
        #  (the digital twin routes answer anyone else as for no twin), says its level, and names the entity it was
        #  written for, so the erasure keeps it with that entity's records (agentic_core/retention.py)
        "owner_id": __import__("agentic_core.api.digital_twin", fromlist=["x"])._twin_owner(owner),
        "entity_scope": req.scope, "level": "descriptive",
        "model_spec": model_spec, "projections": [],
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    # One deterministic PROJECTION. It is arithmetic over two live readings, stated as such.
    projected = round(min(1.0, real * (0.5 + 0.5 * health)), 3)
    projection = {
        "of": "api_surface_coverage",
        "formula": "coverage x (0.5 + 0.5 x immune_health), capped at 1.0",
        "inputs": {"api_surface_coverage": real, "immune_health": round(health, 3)},
        "projected": projected,
        "current": real,
        "compared_with_current": ("equal to the current figure" if projected >= real else
                                  "below the current figure"),
        "note": ("a projection, not a simulation: nothing is modelled over time, and because immune health "
                 "cannot exceed 1.0 this figure can never be above the current one"),
    }
    model["projections"].append(projection)
    # W461 — a persistence failure used to be swallowed while stage 8 reported the twin verified
    persisted, persist_error = False, None
    try:
        from agentic_core.api.digital_twin import _save_twin
        _save_twin(model)
        persisted = True
    except Exception as e:
        persist_error = str(e)[:160]
    return {"model_id": model_id, "components": components, "model_spec": model_spec, "projection": projection,
            "persisted": persisted, "persist_error": persist_error}


@router.get("/orchestrate/runs")
async def orchestrate_runs(user: dict | None = Depends(get_current_user)):
    #  F03 (W1972, review 1) - THE CASCADE'S RUNS ARE THEIR SCOPE'S. The list took no person: with sign-in on, any
    #  signed-in account read every run's scope (another person's entity id), objective (their words) and time. A run is
    #  listed only when the caller may reach its scope (business_plan.caller_may_reach, the rule the run itself is held
    #  to, W1075); a record that cannot be read names no scope, so it is said only to whoever reaches every scope (an
    #  administrator; sign-in off, the one person). The fifty newest are those the caller may reach.
    from agentic_core.api.business_plan import caller_may_reach as _reach1972
    _who1972 = user if isinstance(user, dict) else None
    _all1972 = _reach1972(_who1972, "workstation")
    _seen1972: Dict[str, bool] = {}            # each scope read once per call

    def _mine1972(scope: str) -> bool:
        if scope not in _seen1972:
            _seen1972[scope] = _all1972 or _reach1972(_who1972, scope)
        return _seen1972[scope]
    runs = []
    #  W987 (FU-399 part 19) - A RUN RECORD THAT CANNOT BE READ IS SAID. One that did not parse was skipped in
    #  silence and `total` counted only the others, so the Transformation Dashboard listed fewer runs than were
    #  recorded and nothing said one was missing. Each is named, with what stopped it being read.
    unreadable = []
    if _RUNS.exists():
        for p in sorted(_RUNS.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
            if len(runs) >= 50:
                break
            try:
                r = json.loads(p.read_text(encoding="utf-8"))
                if not _mine1972(str(r.get("scope") or "")):
                    continue
                runs.append({"transformation_id": r["transformation_id"], "scope": r.get("scope"),
                             "objective": r.get("objective"), "validated": r.get("validation", {}).get("validated"),
                             "created_at": r.get("created_at")})
            except Exception as exc:
                if _all1972:
                    unreadable.append({"record": p.name, "error": type(exc).__name__})
    return {"runs": runs, "total": len(runs), "unreadable": len(unreadable), "unreadable_records": unreadable}
