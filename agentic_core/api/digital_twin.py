"""
Digital Twin & Simulation API — AI-powered system modelling and scenario testing.

  POST /api/v1/twin/model      — generate a digital twin model for a system
  POST /api/v1/twin/simulate   — run a simulation scenario against a model
  POST /api/v1/twin/optimise   — AI optimisation pass on a model
  GET  /api/v1/twin/models     — list all stored twin models
  GET  /api/v1/twin/models/{id} — retrieve a model
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from agentic_core.config import data_path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from agentic_core.ai.gateway import gateway
from agentic_core.organism.biobus import biobus
from agentic_core.api._ai_provenance import (reply_evidence as _reply_evidence)   # W727

router = APIRouter(prefix="/api/v1/twin", tags=["digital-twin"])

_TWIN_STORE = data_path("digital_twins")
_TWIN_STORE.mkdir(parents=True, exist_ok=True)


def _twin_path(model_id: str) -> Path:
    return _TWIN_STORE / f"{model_id}.json"


def _load_twin(model_id: str) -> dict | None:
    p = _twin_path(model_id)
    return json.loads(p.read_text()) if p.exists() else None


def _save_twin(model: dict) -> None:
    #  W1517 (FU-1914) - WRITTEN WHOLE BY REPLACE: a temporary file in the same folder, flushed and fsynced, then
    #  os.replace (atomic_write_json). write_text emptied the file before writing it, so a kill or a crash mid-write
    #  left the twin truncated; a write that fails now leaves the old twin whole.
    from agentic_core.config import atomic_write_json
    atomic_write_json(_twin_path(model["model_id"]), model)


@router.get("/models")
async def list_models():
    models = []
    for p in sorted(_TWIN_STORE.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            m = json.loads(p.read_text())
            models.append({
                "model_id": m["model_id"],
                "system_name": m.get("system_name", ""),
                "domain": m.get("domain", ""),
                "model_type": m.get("model_type", ""),
                "created_at": m.get("created_at", ""),
            })
        except Exception:
            pass
    return {"models": models, "total": len(models)}


@router.get("/models/{model_id}")
async def get_model(model_id: str):
    m = _load_twin(model_id)
    if not m:
        raise HTTPException(status_code=404, detail=f"Model {model_id} not found.")
    return m


class ModelRequest(BaseModel):
    system_name: str
    system_description: str
    domain: str = "general"
    model_type: str = "process"  # process | biological | economic | physical | organisational
    complexity: str = "standard"  # simple | standard | complex


@router.post("/model")
async def generate_twin_model(req: ModelRequest):
    """
    Generate a digital twin model specification for a real-world system.
    """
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

    biobus.fire_signal("cognitive", "twin.model", f"Digital twin: {req.system_name}", 0.6)
    # W506 (P2.2) - this module kept NO provenance, and §17.5's twin pre-validation invariant holds in
    # form only (/twin/models is empty), so a reader of a twin model could not tell what produced it.
    #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): the system the person describes, of the domain they name
    from agentic_core.ai import data_class as _dc1754
    with _dc1754.by_rule([req.domain], prompt):
        _mr = await gateway.query_meta(prompt, agent="digital_twin_modeller", augment=False, user_text=(chr(10).join(x for x in (req.system_name, req.system_description) if isinstance(x, str) and x.strip()) or None))
    model_spec = _mr.get("output", "")

    model_id = f"twin-{uuid.uuid4().hex[:10]}"
    model = {
        "model_id": model_id,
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
    biobus.record_operation("twin_model", "twin.model", success=True, payload=req.system_name)

    return {"model_id": model_id, "system_name": req.system_name, "model_spec": model_spec,
            "composition": model["composition"]}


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
async def run_simulation(req: SimulateRequest):
    """
    Run a simulation scenario against an existing digital twin model.
    """
    model = _load_twin(req.model_id)
    if not model:
        raise HTTPException(status_code=404, detail=f"Model {req.model_id} not found.")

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
        "## Key Metrics Over Time (table: Metric | Start | Mid | End | Trend)\n"
        "## Emergent Behaviours Observed\n"
        "## Failure Modes Triggered (if any)\n"
        "## Sensitivity Analysis (which parameters had most impact)\n"
        "## Conclusions and Recommendations\n"
    )

    biobus.fire_signal("cognitive", "twin.simulate", f"Simulation: {req.scenario_name}", 0.7)
    #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): a twin model's scenario, of the model's domain
    from agentic_core.ai import data_class as _dc1754
    with _dc1754.by_rule([model.get("domain", "")], prompt):
        _sr = await gateway.query_meta(prompt, agent="digital_twin_simulator", augment=False, user_text=(chr(10).join(x for x in (req.scenario_name, req.scenario_description) if isinstance(x, str) and x.strip()) or None))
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
        "run_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }

    model["simulations"].append({k: v for k, v in simulation.items() if k != "result"})
    _save_twin(model)
    biobus.record_operation("twin_simulate", "twin.simulate", success=True, payload=req.scenario_name)

    return {"simulation_id": sim_id, "model_id": req.model_id, **simulation}


class OptimiseRequest(BaseModel):
    model_id: str
    optimisation_objective: str
    constraints: list[str] = []


@router.post("/optimise")
async def optimise_model(req: OptimiseRequest):
    """
    AI optimisation pass — find best parameter configuration for an objective.
    """
    model = _load_twin(req.model_id)
    if not model:
        raise HTTPException(status_code=404, detail=f"Model {req.model_id} not found.")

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

    biobus.fire_signal("cognitive", "twin.optimise", f"Optimise: {req.optimisation_objective[:60]}", 0.7)
    #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): a twin model's objective, of the model's domain
    from agentic_core.ai import data_class as _dc1754
    with _dc1754.by_rule([model.get("domain", "")], prompt):
        _or_ = await gateway.query_meta(prompt, agent="digital_twin_optimiser", augment=False, user_text=(req.optimisation_objective or None))
    result = _or_.get("output", "")
    biobus.record_operation("twin_optimise", "twin.optimise", success=True, payload=model["system_name"])

    return {
        "optimisation_id": uuid.uuid4().hex[:8],
        "model_id": req.model_id,
        "objective": req.optimisation_objective,
        "result": result,
        "composition": _composition(_or_, "optimisation"),            # W662
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
