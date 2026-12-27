"""
Digital Twin & Simulation API — AI-powered system modelling and scenario testing.

  POST /api/v1/twin/model      — generate a digital twin model for a system
  POST /api/v1/twin/simulate   — run a simulation scenario against a model
  POST /api/v1/twin/optimise   — AI optimisation pass on a model
  GET  /api/v1/twin/models     — list the caller's twin models
  GET  /api/v1/twin/models/{id} — retrieve a model
  GET  /api/v1/twin/export     — the caller's own twins, whole, as one file (F03, W1972)

F03 (W1972; W2502's brief, moved from O01 by CONSOLIDATION 2, 4 Dec 2026) - A TWIN IS ITS OWNER'S. The router is
mounted for every signed-in account, and a twin had no owner: the list named every stored twin, a read returned any twin
whole (the person's system description and the model's text), and a scenario or an optimisation loaded any id, the
scenario writing itself back into that twin. Now each route takes the signed-in person (W324's rule, resource_fabric's
_require_design_access): a twin made stamps owner_id (request_owner_id); the list holds only the twins the caller may
reach (user_can_access); a read, a scenario and an optimisation of a twin the caller may not reach answer 404 with the
body of an id that names no twin ("Model {id} not found."), never 403; a twin with no owner (made before this round)
is the administrator's only under sign-in, and kept (nothing is deleted); sign-in off is unguarded, one person. Every
answer and stored twin says its LEVEL ("descriptive": text a model wrote, nothing executable), and the organism's
signal feed carries the twin's id, never the person's words (system, scenario or objective). The erasure removes the
person's own twins (agentic_core/retention.py); GET /export gives them their twins whole.
"""
from __future__ import annotations

import json
import re
import time
import uuid
from pathlib import Path
from agentic_core.config import data_path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from agentic_core.auth.core import get_current_user, request_owner_id, user_can_access   # F03 (W1972)

from agentic_core.ai.gateway import gateway
from agentic_core.organism.biobus import biobus
from agentic_core.api._ai_provenance import (reply_evidence as _reply_evidence)   # W727
from agentic_core.ai.forecast_rule import NO_FIGURES     # G165 (FU-3443)

router = APIRouter(prefix="/api/v1/twin", tags=["digital-twin"])

_TWIN_STORE = data_path("digital_twins")
_TWIN_STORE.mkdir(parents=True, exist_ok=True)


def _twin_path(model_id: str) -> Path:
    return _TWIN_STORE / f"{model_id}.json"


def _load_twin(model_id: str) -> dict | None:
    p = _twin_path(model_id)
    return json.loads(p.read_text()) if p.exists() else None


#  F03 (W1972) - THE LEVEL OF A TWIN, said on every answer and every stored twin. "descriptive": the model, its
#  scenarios and its optimisations are text a model wrote (W662's composition says what served each); nothing in a
#  twin is an executable model, and no figure in one was computed. A later round that runs a declared model adds its
#  own level word beside this one; this word is not changed for it.
LEVEL = "descriptive"
LEVEL_BASIS = ("descriptive: this twin is a description a model wrote, with the scenarios and optimisations written "
               "against it. It is not an executable model: nothing in it was run or computed, so any figure in it was "
               "written, not calculated")
TEMPLATE_LEVEL_BASIS = ("descriptive: this twin is a structural template the transformation cascade wrote from its own "
                        "fixed list and two live readings. It is not an executable model: nothing is simulated")
#  a twin's id as the store makes it (twin- and ten hex characters), or any plain name a stored file may carry; any
#  other text (a path, a dot, a slash) names no twin and is answered as one
_TWIN_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}")


def _twin_owner(user) -> str:
    """F03 (W1972) - the owner id stamped onto a twin a request makes (W324's _fabric_owner): the signed-in person
    under sign-in; the caller-supplied default with it off."""
    return request_owner_id(user if isinstance(user, dict) else None, "default")


def _call_owner(user):
    """F03 (W1972, review 2) - the owner a twin's model call is kept under in the gateway's interaction log and memory
    store: the signed-in person (as the other domain tools pass it), so the erasure that removes their twins also
    reaches what the gateway kept of their system, scenario and objective; nobody (unattributed, as before) with
    sign-in off."""
    return user.get("username") if isinstance(user, dict) else None


def _not_found(model_id) -> HTTPException:
    """The one answer for an id that names no twin AND for another person's twin: the same status and body."""
    return HTTPException(status_code=404, detail=f"Model {model_id} not found.")


def _require_twin_access(model_id, user) -> dict:
    """F03 (W1972) - the twin MODEL_ID when the caller may reach it, else the 404 of an unknown id (never 403): W324's
    rule. With sign-in on, a person reaches their own twins and an administrator every twin; a twin with no owner (made
    before this round) is an administrator's only; with sign-in off every twin is the one person's. A file that cannot
    be read is answered as no twin to anyone but an administrator (sign-in off: the one person), who is told it could
    not be read; it is never removed."""
    user = user if isinstance(user, dict) else None
    if not isinstance(model_id, str) or not _TWIN_ID.fullmatch(model_id):
        raise _not_found(model_id)
    try:
        m = _load_twin(model_id)
    except (OSError, ValueError):
        if user_can_access(user, None):
            raise HTTPException(status_code=503, detail=f"Model {model_id} could not be read.")
        raise _not_found(model_id)
    from agentic_core.auth import owner_ids as _oi2707      # W2707 - a twin's owner is its account id
    if not isinstance(m, dict) or not _oi2707.may_reach(user, m, "owner_id", _twin_path(model_id)):
        raise _not_found(model_id)
    from agentic_core.ai import words_owner as _wo186          # G186 review 1 - whose words the twin holds
    _wo186.reads_anothers(user, lambda: _oi2707.is_mine(user, m, "owner_id", _twin_path(model_id)), f"the twin {model_id}",
                          m.get("system_name"), m.get("system_description"))
    return m


def _leveled(m: dict) -> dict:
    """A twin as it is answered: its level and the level's basis (a twin stored before this round carries none)."""
    basis = TEMPLATE_LEVEL_BASIS if m.get("model_type") == "organisational_template" else LEVEL_BASIS
    from agentic_core.auth.owner_ids import KEYS as _keys2707      # W2707 - the binding is never answered
    return {**{k: v for k, v in m.items() if k not in _keys2707}, "level": m.get("level") or LEVEL,
            "level_basis": m.get("level_basis") or basis}


def _save_twin(model: dict) -> None:
    #  W1517 (FU-1914) - WRITTEN WHOLE BY REPLACE: a temporary file in the same folder, flushed and fsynced, then
    #  os.replace (atomic_write_json). write_text emptied the file before writing it, so a kill or a crash mid-write
    #  left the twin truncated; a write that fails now leaves the old twin whole.
    from agentic_core import made_files
    from agentic_core.auth import owner_ids
    from agentic_core.config import atomic_write_json, store_lock
    with store_lock(_TWIN_STORE):
        made_files.refuse_ended()                     # FU-9911 - under the lock their erasure takes: nothing comes back after it
        atomic_write_json(_twin_path(model["model_id"]), owner_ids.as_it_stands(_twin_path(model["model_id"]), model))


def _own_twins(user, mine_only: bool = False) -> list:
    """F03 (W1972) - every readable twin the caller may reach (user_can_access), newest first. MINE_ONLY (the export,
    review 1): only the twins stamped with the caller's own name under sign-in, so an administrator's export is their
    own twins, not every person's (the erasure is keyed the same way); with sign-in off every twin is the one person's."""
    user = user if isinstance(user, dict) else None
    mine = request_owner_id(user, "") if (mine_only and user is not None) else None
    from agentic_core.auth import owner_ids as _oi2707      # W2707 - by the account id, never the name
    mine_id = _oi2707.account_id_of(user) if mine else None
    out = []
    for p in sorted(_TWIN_STORE.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            m = json.loads(p.read_text())
        except Exception:
            continue
        if isinstance(m, dict) and m.get("model_id") and _oi2707.may_reach(user, m, "owner_id", p) and (
                not mine or (mine_id is not None and _oi2707.owned_by(m, "owner_id", p) == mine_id)):
            out.append(m)
    return out


@router.get("/models")
async def list_models(user: dict | None = Depends(get_current_user)):
    #  F03 (W1972) - only the twins the caller may reach: another person's twin is not named, nor counted
    models = []
    for m in _own_twins(user if isinstance(user, dict) else None):
        try:
            models.append({
                "model_id": m["model_id"],
                "system_name": m.get("system_name", ""),
                "domain": m.get("domain", ""),
                "model_type": m.get("model_type", ""),
                "created_at": m.get("created_at", ""),
                "level": m.get("level") or LEVEL,
            })
        except Exception:
            pass
    return {"models": models, "total": len(models), "level": LEVEL}


@router.get("/models/{model_id}")
async def get_model(model_id: str, user: dict | None = Depends(get_current_user)):
    return _leveled(_require_twin_access(model_id, user if isinstance(user, dict) else None))


EXPORT_SAID = ("Your own digital twins, each whole as it is stored: the system you described, the model's text, and "
               "each scenario run against it with what served it. Each is descriptive: text a model wrote, nothing "
               "computed.")


@router.get("/export")
async def export_twins(user: dict | None = Depends(get_current_user)):
    """F03 (W1972) - the caller's own twins, whole, as one file (the twin store's export; the erasure removes them)."""
    twins = [_leveled(m) for m in _own_twins(user if isinstance(user, dict) else None, mine_only=True)]   # review 1
    return {"format": "workstation-digital-twins", "version": 1,
            "exported_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "twins": twins, "total": len(twins),
            "said": EXPORT_SAID}


class ModelRequest(BaseModel):
    system_name: str
    system_description: str
    domain: str = "general"
    model_type: str = "process"  # process | biological | economic | physical | organisational
    complexity: str = "standard"  # simple | standard | complex


@router.post("/model")
async def generate_twin_model(req: ModelRequest, user: dict | None = Depends(get_current_user)):
    """
    Generate a digital twin model specification for a real-world system.
    """
    #  W1975 (F05) - the reserved screen at this door, on the person's words, before anything is composed
    from agentic_core.legal import specialist as _sp1975
    _sp1975.refuse_at_door("this twin model", "twin", ("the system's name", req.system_name), ("the description", req.system_description), ("the domain", req.domain), ("the model type", req.model_type), ("the complexity", req.complexity))
    complexity_spec = {
        "simple": "Focus on 3-5 key components and the primary feedback loop.",
        "standard": "Model 6-10 components with multiple feedback loops and state variables.",
        "complex": "Model 10+ components, emergent behaviours, stochastic elements, and multi-scale dynamics.",
    }.get(req.complexity, "Model 6-10 components with multiple feedback loops.")

    prompt = (
        f"This is a digital-twin model. "
        f"Design a comprehensive digital twin model.\n\n"
        f"System: {req.system_name}\n"
        f"Description: {req.system_description}\n"
        f"Domain: {req.domain}\n"
        f"Model type: {req.model_type}\n"
        f"Complexity: {req.complexity}\n\n"
        f"{complexity_spec}\n\n"
        "Produce:\n"
        "## System Boundary (what is inside and outside the model)\n"
        "## Components (table: Component | Type | State Variables | Parameters)\n"
        "## Feedback Loops (positive and negative — describe each)\n"
        "## Inputs and Outputs (what enters and leaves the system)\n"
        "## State Variables (what changes over time and how)\n"
        "## Key Equations or Relationships (describe the governing dynamics)\n"
        "## Data Requirements (what data feeds the model, at what frequency)\n"
        "## Simulation Time Step and Duration\n"
        "## Validation Strategy (how to verify the model reflects reality)\n"
        "## Failure Modes (what could go wrong in the real system)\n"
        "## Key Metrics Output (what the simulation measures)\n"
    )

    #  F03 (W1972) - the signal carries the twin's id, never the person's words (their system's name stays in their
    #  own twin)
    model_id = f"twin-{uuid.uuid4().hex[:10]}"
    biobus.fire_signal("cognitive", "twin.model", f"twin {model_id}", 0.6)
    # W506 (P2.2) - this module kept NO provenance, and §17.5's twin pre-validation invariant holds in
    # form only (/twin/models is empty), so a reader of a twin model could not tell what produced it.
    #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): the system the person describes, of the domain they name
    from agentic_core.ai import data_class as _dc1754
    #  G149 review 1 (FU-3037) - the fields beside the first are the person's words too: read by the forecast-figure rule
    from agentic_core.ai import forecast_rule as _fr3037
    with _dc1754.by_rule([req.domain], prompt), _fr3037.asking(req.domain, req.model_type):
        _mr = await gateway.query_meta(prompt, agent="digital_twin_modeller", augment=False, owner_id=_call_owner(user), user_text=(chr(10).join(x for x in (req.system_name, req.system_description) if isinstance(x, str) and x.strip()) or None))
    model_spec = _mr.get("output", "")

    model = {
        "model_id": model_id,
        "owner_id": _twin_owner(user),                                  # F03 (W1972) - the twin is its maker's
        **__import__("agentic_core.auth.owner_ids", fromlist=["binding"]).binding(_twin_owner(user), user),  # W2707
        "level": LEVEL, "level_basis": LEVEL_BASIS,                     # F03 (W1972)
        "system_name": req.system_name,
        "system_description": req.system_description,
        "domain": req.domain,
        "model_type": req.model_type,
        "complexity": req.complexity,
        "model_spec": model_spec,
        "composition": _composition(_mr, "model specification"),      # W662 - stored with the text it describes
        "simulations": [],
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    _save_twin(model)
    biobus.record_operation("twin_model", "twin.model", success=True, payload=f"twin {model_id}")   # F03 (W1972)

    return {"model_id": model_id, "system_name": req.system_name, "model_spec": model_spec,
            "composition": model["composition"], "level": LEVEL, "level_basis": LEVEL_BASIS}


def _composition(res: dict, what: str) -> dict:
    """W662 (ledger v15 FU-716) - WHAT THIS TEXT IS. Every route here asks the gateway for prose under headings
    such as "Key Metrics Over Time" and computes nothing: no state is integrated over time, no objective is
    optimised, no figure in any table is calculated. The answer and the stored row say so, with what served
    the text, so a table a model wrote can never be read as a simulation's output."""
    _by = (res or {}).get("served_by") or "native"
    return {**_reply_evidence(_by), 
        "kind": "narrative",
        "computed": False,
        "served_by": _by,
        "is_external": bool((res or {}).get("is_external")),
        "basis": (f"this {what} is TEXT composed by {_by}. Nothing was computed: no model was integrated over "
                  f"time and no objective was optimised, so any figure or table in it was written, not "
                  f"calculated"),
    }


class SimulateRequest(BaseModel):
    model_id: str
    scenario_name: str
    scenario_description: str
    parameters: dict = {}
    time_horizon: str = "90 days"


@router.post("/simulate")
async def run_simulation(req: SimulateRequest, user: dict | None = Depends(get_current_user)):
    """
    Run a simulation scenario against an existing digital twin model.
    F03 (W1972): only on a twin the caller may reach; another person's is answered as an id that names no twin, and
    nothing is written into it.
    """
    model = _require_twin_access(req.model_id, user if isinstance(user, dict) else None)
    #  W1975 (F05) - the reserved screen at this door, on the person's words, before anything is composed
    from agentic_core.legal import specialist as _sp1975
    _sp1975.refuse_at_door("this simulation", "twin", ("the scenario's name", req.scenario_name), ("the scenario", req.scenario_description), ("the parameters", req.parameters), ("the time horizon", req.time_horizon))

    model_summary = model["model_spec"][:800]
    params_text = json.dumps(req.parameters) if req.parameters else "Default parameters"

    prompt = (
        f"Run this digital-twin scenario.\n\n"
        f"System: {model['system_name']}\n"
        f"Model summary:\n{model_summary}\n\n"
        f"Scenario: {req.scenario_name}\n"
        f"Description: {req.scenario_description}\n"
        f"Parameters: {params_text}\n"
        f"Time horizon: {req.time_horizon}\n\n"
        "Run the simulation and provide:\n"
        "## Simulation Setup (initial conditions, parameters used)\n"
        "## Phase 1: Early Dynamics (first third of time horizon)\n"
        "## Phase 2: Mid-Point State (middle third)\n"
        "## Phase 3: End State (final third)\n"
        "## Key Metrics Over Time (table: Metric | which way it moves and why; a value only where a parameter above gives it)\n"
        "## Emergent Behaviours Observed\n"
        "## Failure Modes Triggered (if any)\n"
        "## Sensitivity Analysis (which parameters had most impact)\n"
        "## Conclusions and Recommendations\n"
        + NO_FIGURES
    )

    biobus.fire_signal("cognitive", "twin.simulate", f"twin {req.model_id}", 0.7)      # F03 (W1972) - the id only
    #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): a twin model's scenario, of the model's domain
    from agentic_core.ai import data_class as _dc1754
    #  G149 review 1 (FU-3037) - the fields beside the first are the person's words too: read by the forecast-figure rule
    from agentic_core.ai import forecast_rule as _fr3037
    with _dc1754.by_rule([model.get("domain", "")], prompt), _fr3037.asking(params_text, req.time_horizon):
        _sr = await gateway.query_meta(prompt, agent="digital_twin_simulator", augment=False, owner_id=_call_owner(user), user_text=(chr(10).join(x for x in (req.scenario_name, req.scenario_description) if isinstance(x, str) and x.strip()) or None))
    simulation_result = _sr.get("output", "")

    sim_id = uuid.uuid4().hex[:8]
    simulation = {
        "simulation_id": sim_id,
        "scenario_name": req.scenario_name,
        "scenario_description": req.scenario_description,
        "parameters": req.parameters,
        "time_horizon": req.time_horizon,
        "result": simulation_result,
        "composition": _composition(_sr, "simulation"),     # W662 - kept on the stored row too (only `result` is dropped)
        "level": LEVEL,                                     # F03 (W1972)
        "run_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }

    model.setdefault("simulations", []).append({k: v for k, v in simulation.items() if k != "result"})   # F03: a template has none
    _save_twin(model)
    biobus.record_operation("twin_simulate", "twin.simulate", success=True, payload=f"twin {req.model_id}")

    return {"simulation_id": sim_id, "model_id": req.model_id, **simulation, "level_basis": LEVEL_BASIS}


class OptimiseRequest(BaseModel):
    model_id: str
    optimisation_objective: str
    constraints: list[str] = []


@router.post("/optimise")
async def optimise_model(req: OptimiseRequest, user: dict | None = Depends(get_current_user)):
    """
    AI optimisation pass — find best parameter configuration for an objective.
    F03 (W1972): only on a twin the caller may reach; another person's is answered as an id that names no twin.
    """
    model = _require_twin_access(req.model_id, user if isinstance(user, dict) else None)
    #  W1975 (F05) - the reserved screen at this door, on the person's words, before anything is composed
    from agentic_core.legal import specialist as _sp1975
    _sp1975.refuse_at_door("this optimisation", "twin", ("the objective", req.optimisation_objective), ("the constraints", req.constraints))

    constraints_text = "\n".join(f"- {c}" for c in req.constraints) if req.constraints else "No hard constraints specified."

    prompt = (
        f"Optimise against this digital twin.\n\n"
        f"System: {model['system_name']}\n"
        f"Model:\n{model['model_spec'][:600]}\n\n"
        f"Optimisation objective: {req.optimisation_objective}\n"
        f"Constraints:\n{constraints_text}\n\n"
        "Provide:\n"
        "## Optimisation Problem Formulation (objective function, decision variables)\n"
        "## Recommended Algorithm (why this approach fits the problem)\n"
        "## Optimal Configuration (recommended parameter values)\n"
        "## Expected Performance Improvement vs Baseline\n"
        "## Trade-offs Made\n"
        "## Sensitivity to Parameter Variation\n"
        "## Validation Approach\n"
        "## Implementation Steps\n"
    )

    biobus.fire_signal("cognitive", "twin.optimise", f"twin {req.model_id}", 0.7)      # F03 (W1972) - the id only
    #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): a twin model's objective, of the model's domain
    from agentic_core.ai import data_class as _dc1754
    #  G149 review 1 (FU-3037) - the fields beside the first are the person's words too: read by the forecast-figure rule
    from agentic_core.ai import forecast_rule as _fr3037
    with _dc1754.by_rule([model.get("domain", "")], prompt), _fr3037.asking(*(req.constraints or [])):
        _or_ = await gateway.query_meta(prompt, agent="digital_twin_optimiser", augment=False, owner_id=_call_owner(user), user_text=(req.optimisation_objective or None))
    result = _or_.get("output", "")
    biobus.record_operation("twin_optimise", "twin.optimise", success=True, payload=f"twin {req.model_id}")

    return {
        "optimisation_id": uuid.uuid4().hex[:8],
        "model_id": req.model_id,
        "objective": req.optimisation_objective,
        "result": result,
        "composition": _composition(_or_, "optimisation"),            # W662
        "level": LEVEL, "level_basis": LEVEL_BASIS,                       # F03 (W1972)
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


#  W1925 (merged round G55; P6.14 clause 1; P12.3 clause 2's "executable model") - A STAGE-2 RUN ON A TWIN. The twin
#  above is "descriptive"; a run of a DECLARED model (agentic_core/simulation/stage2.py: stated assumptions and
#  quantities in the one restricted grammar) is the level "executable model", and every figure it gives is labelled
#  "modelled". With a model_id the run is kept on that twin (its digest, figures and checks; the caller's own twin only,
#  another's answered as an id that names no twin); without one nothing is kept. Nothing is committed: a person decides.
STAGE2_LEVEL_BASIS = ("executable model: worked out by arithmetic from a declared model's stated assumptions; every "
                      "figure is MODELLED, not measured, observed or forecast, and nothing is committed")


class Stage2Request(BaseModel):
    model: dict
    model_id: str | None = None


@router.post("/stage2")
async def run_stage2(req: Stage2Request, user: dict | None = Depends(get_current_user)):
    from agentic_core.simulation import stage2
    twin = _require_twin_access(req.model_id, user if isinstance(user, dict) else None) if req.model_id else None
    import asyncio as _aio_s2r1
    try:
        #  review 1 (G55): off the event loop - a run inside MAX_WORK takes seconds
        rec = await _aio_s2r1.to_thread(stage2.run, req.model)
    except stage2.Refused as e:
        raise HTTPException(status_code=422, detail=f"the stage-2 model was not run: {e}") from None
    if twin is not None:
        twin.setdefault("stage2_runs", []).append({
            "model_digest": rec["model_digest"], "figures": rec["figures"], "checks": rec["checks"],
            "label": rec["label"], "level": stage2.LEVEL,
            "run_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
        twin["stage2_runs"] = twin["stage2_runs"][-20:]
        _save_twin(twin)
        biobus.fire_signal("cognitive", "twin.stage2", f"twin {req.model_id}", 0.5)     # the id only (F03)
    return {**rec, "model_id": req.model_id, "kept_on_twin": twin is not None, "level_basis": STAGE2_LEVEL_BASIS,
            "summary": stage2.summary(rec)}
