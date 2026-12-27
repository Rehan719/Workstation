"""
Forge — executable Digital Resource pipelines.

Makes the IDBO's digital resources — Petri Dish · Incubator · Laboratory ·
Factory · Generator · Simulator · Reactor — accessible, reconfigurable,
re-runnable and reusable as STAGES of an AI-mediated cascade pipeline,
orchestrated through the VSB swarm hierarchy (AI CEO frames the objective →
each resource processes in cascade carrying prior context → CoE/BTO integrate
the multi-type outputs). Produces integrated outputs for Concept →
Commercialisation, and can feed a bespoke VSB IDBO entity.

Builds on the Resource Fabric (/api/v1/resources) and the reactor ecosystem
(agentic_core/reactor/*). Governed by gaas.v5, audited to the UEG.

  GET  /api/v1/forge/resources         — the digital resource stages + reconfigurable params
  POST /api/v1/forge/run               — execute a configured pipeline of selected resources
  GET  /api/v1/forge/runs              — list saved runs (reusable)
  POST /api/v1/forge/runs/{run_id}/rerun — re-run a saved pipeline

F04 (W1974) - A RUN IS ITS MAKER'S. The store kept no owner: with sign-in on, the run list named every person's runs
(name, pipeline, usage area) and a rerun ran any run again under its original objective and answered it whole. Now a
run is stamped with its maker (owner_id, request_owner_id); the list holds only the runs the caller may reach
(user_can_access), and counts only those; a rerun of a run the caller may not reach is answered exactly as an id that
names no run (404, the same sentence), never 403, and runs nothing. A run with no owner (made before this round) is
the administrator's only under sign-in, and kept; sign-in off is one person. The erasure removes a person's runs
(agentic_core/retention.py).
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from agentic_core.config import atomic_write_json, data_path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from agentic_core.auth.core import get_current_user, request_owner_id, user_can_access   # F04 (W1974)
from agentic_core.auth import owner_ids as _oi2707      # W2707 - a run's owner is its account id
from agentic_core.api._ai_provenance import reply_evidence as _reply_evidence   # W698: the level travels with the record
from pydantic import BaseModel

from agentic_core.ai.gateway import gateway
from agentic_core.ai.forecast_rule import NO_FIGURES     # G165 (FU-3443)

router = APIRouter(prefix="/api/v1/forge", tags=["forge-pipelines"])

_STORE = data_path("forge_runs.json")

# The digital resources, each an executable cascade stage (biomimetic + reconfigurable).
_STAGES: Dict[str, Dict[str, Any]] = {
    "petri_dish": {
        "name": "Petri Dish", "biomimetic": "culture in a controlled micro-environment",
        "role": "Small-scale controlled experimentation — test viability/hypothesis cheaply.",
        "params": {"hypothesis": "str"},
        "prompt": ("As a Digital Petri Dish, run a small-scale controlled experiment on the objective. "
                   "Output: ## Experiment Setup\n## Observations\n## Viability Verdict"),
    },
    "incubator": {
        "name": "Incubator", "biomimetic": "nurture & grow under optimal conditions",
        "role": "Iterative development — evolve and rank variants of the concept.",
        "params": {"variations": "int"},
        "prompt": ("As a Digital Incubator, iteratively develop the concept: generate 3 variants, "
                   "evaluate, and rank. Output: ## Variants\n## Evaluation\n## Recommended Variant"),
    },
    "laboratory": {
        "name": "Laboratory", "biomimetic": "deep analysis & synthesis bench",
        "role": "Research synthesis & analysis — rigorous findings from inputs.",
        "params": {"depth": "str"},
        "prompt": ("As a Digital Laboratory, perform rigorous research synthesis on the objective. "
                   "Output: ## Method\n## Findings (evidence-based)\n## Implications"),
    },
    "factory": {
        "name": "Factory", "biomimetic": "production line",
        "role": "Production — generate a production-grade artifact.",
        "params": {"artifact": "str"},
        "prompt": ("As a Digital Factory, produce a production-grade artifact for the objective. "
                   "Output: ## Artifact (complete, structured, ready-to-use)\n## Quality Notes"),
    },
    "generator": {
        "name": "Generator", "biomimetic": "morphogenesis — generate form",
        "role": "Generate a specific output type (doc / site / app scaffold / model).",
        "params": {"output_type": "str"},
        "prompt": ("As a Digital Generator, generate the requested output type for the objective. "
                   "Output: ## Generated Output\n## Usage"),
    },
    "simulator": {
        "name": "Simulator", "biomimetic": "digital-twin scenario modelling",
        "role": "Model & simulate — scenario testing and optimisation via digital twin.",
        "params": {"scenario": "str"},
        "prompt": ("As a Digital Twin Simulator, model the objective and simulate scenarios. "
                   "Output: ## Model\n## Scenario Results\n## Optimisation"),
    },
    "reactor": {
        "name": "Reactor", "biomimetic": "domain processing chamber",
        "role": "Domain-specific processing pipeline.",
        "params": {"domain": "str"},
        "prompt": ("As a Domain Reactor, process the objective through a domain-specific pipeline "
                   "(ingestion → analysis → synthesis → validation). Output: ## Processing Trace\n## Output Artefact"),
    },
}


def _load() -> List[Dict[str, Any]]:
    if _STORE.exists():
        try:
            return json.loads(_STORE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return []
    return []


def _add(run: Dict[str, Any]) -> None:
    """FU-3800 - one run added: read whole or refused, added to and written under the lock an erasure takes."""
    from agentic_core.config import StoreUnavailable, read_json_strict, store_lock
    with store_lock(_STORE):
        try:
            rows = read_json_strict(_STORE, [], expect=list)
        except StoreUnavailable as e:
            raise HTTPException(status_code=503, detail=f"{e}; this run was not kept, and what the store held was left as it was") from e
        _save([*rows, run])


def _save(rows: List[Dict[str, Any]]) -> None:
    from agentic_core import made_files
    made_files.refuse_ended()                         # FU-3826 - erased while this ran: nothing of theirs comes back
    _STORE.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(_STORE, rows[-100:])


#  W1927 (merged round G55; P6.14 clause 2) - EACH FACILITY'S OWN PROCEDURE, INPUTS AND PROVENANCE, OR A STATEMENT THAT
#  IT HAS NONE, read from docs/FORGE_FACILITIES.json whole and strictly: every stage has exactly one row and every row
#  names a stage. A register that does not read whole is said on the answer, never guessed at.
_FACILITIES = Path(__file__).resolve().parents[2] / "docs" / "FORGE_FACILITIES.json"


def facilities() -> Dict[str, Any]:
    """{ok: True, rows: {stage id: row}} or {ok: False, why}."""
    try:
        from agentic_core.config import read_json_strict
        doc = read_json_strict(_FACILITIES, None, dict)
        rows = {r["id"]: r for r in doc["facilities"]}
        if len(rows) != len(doc["facilities"]) or set(rows) != set(_STAGES):
            return {"ok": False, "why": "the facilities register does not name each Forge stage exactly once"}
        for r in rows.values():
            proc = r["procedure"]
            if proc.get("kind") not in ("own", "none") or not r.get("inputs") or not isinstance(r.get("provenance"), dict) \
                    or (proc["kind"] == "none" and not str(proc.get("statement") or "").strip()) \
                    or (proc["kind"] == "own" and not proc.get("steps")):
                return {"ok": False, "why": f"the facilities register's row {r['id']!r} is not whole"}
        return {"ok": True, "rows": rows}
    except Exception as e:                               # noqa: BLE001 - a register not read whole is said
        return {"ok": False, "why": f"the facilities register could not be read whole ({type(e).__name__})"}


@router.get("/resources")
async def forge_resources():
    """The digital resource stages selectable for a pipeline."""
    _fac1927 = facilities()
    return {
        "resources": [{"id": k, "name": v["name"], "role": v["role"],
                       "biomimetic": v["biomimetic"], "params": v["params"],
                       #  W1927 - the facility's own procedure, inputs and provenance, or that it has none
                       "facility": (_fac1927["rows"][k] if _fac1927["ok"] else None)} for k, v in _STAGES.items()],
        "facilities_register": ({"ok": True, "source": "docs/FORGE_FACILITIES.json"} if _fac1927["ok"]
                                else {"ok": False, "why": _fac1927["why"]}),
        #  P3.30 (ledger v16 R4.12) - `params` names keys; the request field that carries them is `config`
        "params_basis": ("`params` lists the keys a stage's configuration may carry. On POST /forge/run each "
                         "stage is {\"type\": <id>, \"config\": {<key>: <value>}} - the request field is "
                         "`config`, and a stage `type` that is not one of the ids above is refused (422)."),
        "usage_areas": ["synthesis", "build_to_order", "forge"],
        "reconfigurable": True, "rerunnable": True, "reusable": True,
    }


class StageConfig(BaseModel):
    type: str
    config: Dict[str, Any] = {}


class ForgeRunRequest(BaseModel):
    objective: str
    domain: str = "enterprise"
    realm: str = "enterprise"
    stages: List[StageConfig] = []          # ordered; empty = a sensible default pipeline
    usage_area: str = "forge"               # synthesis | build_to_order | forge
    name: str = ""


_DEFAULT_PIPELINE = ["petri_dish", "laboratory", "factory"]
#  W805 (FU-823) - the most stages one pipeline runs; a longer one is refused rather than cut
_MAX_STAGES = 7
from agentic_core.ai import data_class as _dc1508      # W1508 - the one per-domain rule


def _forge_carries1508(a: Dict[str, Any]) -> tuple:
    """W1508 - WHAT A FORGE RUN CARRIES: its domain, and the texts it sends (its objective, name, usage area and stage
    configurations). W1508's review: a Reactor stage names a domain of its own (its configuration's "domain"), and its
    prompt asks for that domain's pipeline over the objective, so the run's domain is the first of the run's and its
    stages' that the rule keeps in, else the run's own."""
    req = a["req"]
    doms = [req.domain] + [s.config.get("domain") for s in req.stages if isinstance(s.config, dict)]
    return (next((d for d in doms if _dc1508.kept_in(d)), req.domain),
            (req.objective, req.name, req.usage_area, [s.config for s in req.stages]))


#  W1508 - A FORGE RUN DECLARES WHAT IT CARRIES, by the one per-domain rule (ai/data_class.declares_by_domain): its
#  domain (or a stage's own, _forge_carries1508), then the screens over its objective, name, usage area and stage
#  configurations. It declared nothing, so with the switch on it stayed on the floor and did not say why; a run of a
#  kept domain says why (kept_in).
@_dc1508.declares_by_domain(_forge_carries1508)
async def _execute(req: ForgeRunRequest, owner_id: Optional[str] = None) -> Dict[str, Any]:
    #  W1744 (M18; FU-1906 part b) - THE SCREEN AT THIS DOOR, before anything is composed or stored
    from agentic_core.legal import specialist as _sp1744
    _sp1744.refuse_at_door("this run", "forge", ("the objective", req.objective), ("the name", req.name),
                           ("the domain", req.domain), ("the realm", req.realm), ("the usage area", req.usage_area),
                           *[("a stage's settings", s.config) for s in req.stages])
    #  P3.30 (ledger v16 R4.12) - AN UNKNOWN STAGE IS REFUSED, NOT REPLACED. Unknown types were filtered out,
    #  and when none was left the default three-stage pipeline ran in their place: a caller who asked for a
    #  stage that does not exist received a different pipeline's run with nothing to say so, and a mixed list
    #  ran a silent subset. Refused HERE - the one function both /run and /rerun reach - before any call is
    #  made or any row is stored, with a text detail naming what was unknown and what exists.
    _unknown = [str(s.type) for s in req.stages if s.type not in _STAGES]
    if _unknown:
        raise HTTPException(status_code=422, detail=(
            f"unknown Forge stage type(s): {', '.join(repr(u[:60]) for u in _unknown)}. Nothing was run and "
            f"nothing was stored. The stage types are: {', '.join(sorted(_STAGES))}. Send no stages at all "
            f"to run the default pipeline ({' -> '.join(_DEFAULT_PIPELINE)})."))
    #  W805 (FU-823) - A PIPELINE LONGER THAN A RUN IS REFUSED, NOT CUT. The loop ran the first seven while the
    #  record listed every stage asked for, so a stage that never ran was reported as part of the pipeline.
    if len(req.stages) > _MAX_STAGES:
        raise HTTPException(status_code=422, detail=(
            f"a Forge pipeline runs at most {_MAX_STAGES} stages and this one names {len(req.stages)}, so nothing "
            f"was run and nothing was stored. Send {_MAX_STAGES} or fewer."))
    run_id = f"forge-{uuid.uuid4().hex[:8]}"
    start = time.perf_counter()
    stage_ids = [s.type for s in req.stages] or list(_DEFAULT_PIPELINE)
    _pipeline_source = "requested" if req.stages else "default"
    #  W805 (FU-823) - BY POSITION, not by type: two stages of one type each keep their own configuration
    configs = [s.config for s in req.stages]

    # In-house-first AI with provenance: every stage records which OWNED resource served it.
    provenance: Dict[str, Any] = {"posture": "in-house-first", "served_by": {}, "any_external": False, **_reply_evidence()}

    async def _q_meta(prompt: str, agent: str, user_text: Optional[str] = None) -> tuple:
        """The output and what served it; served_by is None when the call failed (W805, FU-823). Each caller says
        which words the person wrote (W651, FU-675), as every gateway call does."""
        try:
            #  F04 (W1974) - each stage's call is kept under the run's maker (nobody with sign-in off, as before)
            res = await gateway.query_meta(prompt, agent=agent, augment=False, user_text=user_text,
                                           owner_id=owner_id if owner_id and owner_id != "default" else None)
            sb = res.get("served_by", "native")
            provenance["served_by"][sb] = provenance["served_by"].get(sb, 0) + 1
            provenance["any_external"] = provenance["any_external"] or bool(res.get("is_external"))
            return res.get("output", ""), sb
        except Exception as e:
            return f"[{agent} unavailable: {e}]", None

    # 1. AI CEO frames the objective (swarm hierarchy entry)
    #  W979 (FU-399 part 12) - WHAT SERVED THE FRAMING is kept with it, as each stage's has been since W805, so every
    #  call a run makes names what served it: the framing, each stage and the integration (None when the call failed).
    #  The framing and the integration went through _q, which returned the text alone; it had no other caller.
    ceo, ceo_served_by = await _q_meta(
        f"You are the AI CEO of a VSB. Frame this objective for a Forge pipeline that will run these "
        f"digital resources in cascade: {', '.join(_STAGES[s]['name'] for s in stage_ids)}.\n\n"
        f"Objective: {req.objective}\nDomain: {req.domain} | Realm: {req.realm}\n\n"
        "## Framing (what success looks like)\n## Directive to the resource pipeline",
        "forge_ceo", user_text=(req.objective or None))   # W651 (FU-675)

    # 2. Each resource processes in cascade, carrying accumulated context
    context = f"CEO framing: {ceo[:500]}"
    outputs: List[Dict[str, Any]] = []
    for _pos805, sid in enumerate(stage_ids):
        stage = _STAGES[sid]
        cfg = (configs[_pos805] if _pos805 < len(configs) else {}) or {}
        #  W1927 (G55; P6.14 clause 2) - THE SIMULATOR'S OWN PROCEDURE: a stage-2 model in its configuration is worked
        #  out by the platform's own arithmetic (agentic_core/simulation/stage2.py), every figure labelled modelled; no
        #  model is asked, and nothing is committed. A model that cannot be run refuses the run before anything is kept.
        if sid == "simulator" and isinstance(cfg, dict) and cfg.get("model") is not None:
            from agentic_core.simulation import stage2 as _s2_1927
            try:
                import asyncio as _aio_s2r1
                #  review 1 (G55): off the event loop - a run inside MAX_WORK takes seconds
                _rec1927 = await _aio_s2r1.to_thread(_s2_1927.run, cfg["model"])
            except _s2_1927.Refused as _e1927:
                raise HTTPException(status_code=422, detail=(f"the Simulator stage's stage-2 model was not run: "
                                                             f"{_e1927}. Nothing was stored.")) from None
            result = _s2_1927.summary(_rec1927)
            context += f"\n\n## {stage['name']} output\n{result[:400]}"
            outputs.append({"resource": sid, "name": stage["name"], "biomimetic": stage["biomimetic"],
                            "config": cfg, "output": result, "served_by": "stage2", "stage2": _rec1927,
                            "evidence_level": None, "evidence_level_number": None,
                            "evidence_basis": ("MODELLED: the platform's own arithmetic over the model's stated "
                                               "assumptions; no resource was asked, so it is evidence about no "
                                               "model and carries no level"),
                            "level": _s2_1927.LEVEL, "label": _s2_1927.LABEL, "kind": "own_procedure",
                            "kind_basis": ("the Simulator's own procedure: the stage-2 simulation over the model's "
                                           "stated assumptions (docs/FORGE_FACILITIES.json); no model was asked")})
            continue
        prompt = (f"{stage['prompt']}\n\nObjective: {req.objective}\nDomain: {req.domain}\n"
                  + (f"Configuration: {cfg}\n" if cfg else "")
                  + f"Prior pipeline context: {context[-600:]}")
        result, _served805 = await _q_meta(prompt, f"forge_{sid}", user_text=(req.objective or None))
        context += f"\n\n## {stage['name']} output\n{result[:400]}"
        #  W803 (FU-983, ledger v17 R4[5]) - WHAT THE STAGE IS. Each is a prompt asking the serving resource to act as
        #  the facility it is named after; the facility's own engine is not called. The page said so; the body did not.
        outputs.append({"resource": sid, "name": stage["name"], "biomimetic": stage["biomimetic"],
                        "config": cfg, "output": result,
                        #  W805 (FU-823) - what served THIS stage (None when its call failed), and so its level
                        "served_by": _served805, **_reply_evidence(_served805),
                        "kind": "persona_prompt",
                        "kind_basis": (f"a prompt asking the serving resource to act as the {stage['name']}; the "
                                       f"{stage['name']} facility's own engine was not called"
                                       #  W1927 - the Simulator has a procedure of its own, used when given a model
                                       + ("; its own procedure (a stage-2 model in config.model) was not asked for"
                                          if sid == "simulator" else
                                          "; it has no procedure of its own (docs/FORGE_FACILITIES.json)"))})

    # 3. CoE integrates the multi-type outputs (swarm synthesis)
    integration, integration_served_by = await _q_meta(
        "You are the Centre of Excellence integrating a Forge pipeline's outputs into one coherent, "
        f"high-quality deliverable for Concept → Commercialisation.\n\nObjective: {req.objective}\n"
        f"Pipeline: {' → '.join(_STAGES[s]['name'] for s in stage_ids)}\n"
        f"Stage outputs:\n{context[-1500:]}\n\n"
        "## Integrated Deliverable\n## Multi-Type Outputs Produced\n## Path to Commercialisation (next: establish a VSB)" + NO_FIGURES,
        "forge_coe", user_text=(req.objective or None))   # W651 (FU-675); W979 - what served it is kept

    # Governance attestation + audit
    #  W3201 (review; the attestation-only gates) - THE GATE REFUSES. A gate that raised was swallowed and the run
    #  stored as "ungated", and a blocked or halted verdict was only recorded on a run that was then saved. Only
    #  `allowed` goes on; a raised gate is 503 and any other verdict 403 (409 for a flagged output), and nothing is
    #  stored or signalled.
    try:
        from agentic_core.gaas.v5 import UnifiedConstitutionalInterceptorV16Omega, UEGLogger
        gov = UnifiedConstitutionalInterceptorV16Omega("forge-node", UEGLogger())

        async def _attest():
            return f"Forge pipeline {run_id} synthesised under constitutional supervision."
        res = await gov.intercept({"intent": "forge_pipeline", "domain": req.domain}, _attest)
    except Exception as _e3201:
        raise HTTPException(status_code=503, detail={
            "status": "refused", "gate_status": "gate_unavailable", "run_id": None,
            "reason": f"the constitutional gate could not be reached ({type(_e3201).__name__})",
            "note": "The Forge run was not stored; run it again once the gate answers."}) from None
    _st3201 = str(getattr(res, "status", "") or "")
    if _st3201 != "allowed":
        raise HTTPException(status_code=409 if _st3201 == "partial" else 403, detail={
            "status": "refused", "gate_status": _st3201 or "no_verdict", "run_id": None,
            "reason": (f"the constitutional gate answered '{_st3201 or 'no verdict'}'"
                       + (f": {res.reason}" if getattr(res, "reason", None) else "")),
            "note": "The Forge run was not stored: a run the gate did not allow is not kept."})
    # W494 (FU-130) — a bare status string, with nothing saying the pipeline's output was not seen
    from agentic_core.gaas.v5 import intent_gate_result
    governance = intent_gate_result(res.status, res.checkpoint_id, getattr(res, "node", None))
    try:
        from agentic_core.organism.biobus import biobus
        biobus.fire_signal("motor", "forge.run", f"{len(outputs)} stages: {req.objective[:50]}", 0.8)
    except Exception:
        pass

    run = {
        "run_id": run_id,
        "owner_id": owner_id,                                   # F04 (W1974) - the run is its maker's
        **_oi2707.binding(owner_id),                            # W2707 - bound to its maker's account id
        "name": req.name or f"Forge: {req.objective[:50]}",
        "objective": req.objective, "domain": req.domain, "realm": req.realm,
        "usage_area": req.usage_area,
        "pipeline": stage_ids,
        #  P3.30 (R4.12) - whether these stages were asked for or are the default for a request naming none
        "pipeline_source": _pipeline_source,
        "pipeline_basis": ("the stages the request named, in its order" if _pipeline_source == "requested" else
                           "the request named no stage, so the default pipeline ran: "
                           + " -> ".join(_DEFAULT_PIPELINE)),
        "ceo_framing": ceo,
        #  W979 - what served the framing and the integration (None when the call failed); each stage's is on it
        "ceo_served_by": ceo_served_by,
        "stage_outputs": outputs,
        "integrated_deliverable": integration,
        "integration_served_by": integration_served_by,
        "governance": governance,
        "ai_provenance": provenance,
        "reusable": True, "rerunnable": True,
        "duration_ms": int((time.perf_counter() - start) * 1000),
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "next": "POST /api/v1/genesis/establish to commercialise this as a living VSB IDBO entity.",
    }
    _add(run)
    return {k: v for k, v in run.items() if k not in _oi2707.KEYS}      # W2707 - the binding is never answered


@router.post("/run")
async def forge_run(req: ForgeRunRequest, user: dict | None = Depends(get_current_user)):
    """Execute a configured digital-resource pipeline (swarm-orchestrated cascade)."""
    return await _execute(req, owner_id=_maker(user))


def _maker(user) -> str:
    """F04 (W1974) - the owner a run is stamped with: the signed-in person; the caller's default with sign-in off."""
    return request_owner_id(user if isinstance(user, dict) else None, "default")


def _reachable(user) -> List[Dict[str, Any]]:
    """F04 (W1974) - the runs the caller may reach (user_can_access): their own under sign-in, every run for an
    administrator (a run with no owner, made before this round, theirs only); every run with sign-in off."""
    u = user if isinstance(user, dict) else None
    return [r for r in _load() if isinstance(r, dict) and r.get("run_id") and _oi2707.may_reach(u, r, "owner_id", _STORE)]


def erase_person(name: str, uid: Optional[str] = None) -> int:
    """F04 (W1974) - the erasure: every run the person made, removed from forge_runs.json under its lock, from a strict
    read (a store that cannot be read whole is refused, never passed over). Returns the count. W2707 - given the
    person's account id, a run is theirs when it is owned by that id (auth/owner_ids.py), whatever name it shows."""
    from agentic_core.config import read_json_strict, store_lock
    if not _STORE.exists():
        return 0
    with store_lock(_STORE):
        rows = read_json_strict(_STORE, [], expect=list)
        kept = [r for r in rows if not (isinstance(r, dict) and (
            _oi2707.owned_by(r, "owner_id", _STORE) == uid if uid else r.get("owner_id") == name))]
        if len(kept) != len(rows):
            atomic_write_json(_STORE, kept)
        return len(rows) - len(kept)


@router.get("/runs")
async def forge_runs(user: dict | None = Depends(get_current_user)):
    rows = _reachable(user)                                    # F04 (W1974) - the caller's own runs only
    return {"runs": [{"run_id": r["run_id"], "name": r["name"], "pipeline": r["pipeline"],
                      "usage_area": r.get("usage_area"), "created_at": r["created_at"]} for r in rows[-50:]][::-1],
            "total": len(rows)}


@router.post("/runs/{run_id}/rerun")
async def forge_rerun(run_id: str, user: dict | None = Depends(get_current_user)):
    """Re-run a saved pipeline WITH THE PER-STAGE CONFIGURATION IT WAS RUN WITH. W508 (P2.8(4)).

    This used to rebuild the stages as `StageConfig(type=s)` from `r["pipeline"]`, which holds the stage TYPES
    and nothing else — so every per-stage `config` the original run carried was silently dropped and the
    "rerun" executed a DIFFERENT pipeline while reporting itself as a rerun of that one. A stage's config
    reaches its prompt ("Configuration: {cfg}"), so dropping it changes the work.

    The config was never lost: `_execute` stores it on each stage output. It simply was not read back. The
    response now states, per stage, whether a config was carried, so a caller can tell a faithful rerun from
    one whose original had none.
    """
    for r in _reachable(user):                                 # F04 (W1974) - another's run is no run
        if r["run_id"] == run_id:
            from agentic_core.ai import words_owner as _wo186      # G186 review 1 - whose words the run holds
            _wo186.reads_anothers(user, lambda: _oi2707.is_mine(user, r, "owner_id", _STORE), f"the run {run_id}",
                                  r.get("objective"), r.get("name"))
            # the config as RUN, recovered from the stage outputs rather than from the type list
            #  W805 (FU-823) - BY POSITION: keyed by type, two stages of one type took the last one's configuration
            _outs805 = [o for o in (r.get("stage_outputs") or []) if isinstance(o, dict)]
            _cfgs805 = [((_outs805[i].get("config") or {}) if i < len(_outs805)
                         and str(_outs805[i].get("resource")) == str(sid) else {})
                        for i, sid in enumerate(r["pipeline"])]
            saved_cfg = {str(o.get("resource")): (o.get("config") or {}) for o in _outs805}
            stages = [StageConfig(type=sid, config=_cfgs805[i]) for i, sid in enumerate(r["pipeline"])]
            req = ForgeRunRequest(objective=r["objective"], domain=r["domain"], realm=r["realm"],
                                  stages=stages,
                                  usage_area=r.get("usage_area", "forge"), name=f"{r['name']} (rerun)")
            out = await _execute(req, owner_id=_maker(user))
            if isinstance(out, dict):
                carried = {}
                for i, sid in enumerate(r["pipeline"]):
                    carried[sid] = carried.get(sid, False) or bool(_cfgs805[i])
                out["rerun_of"] = run_id
                out["config_carried"] = carried
                #  W805 - exact per position, where the map above (kept for its readers) cannot tell two of a type apart
                out["config_carried_by_position"] = [{"position": i + 1, "stage": sid, "carried": bool(_cfgs805[i])}
                                                     for i, sid in enumerate(r["pipeline"])]
                out["rerun_basis"] = (
                    ("every stage was re-run with the configuration the original carried"
                     if all(carried.values()) else
                     ("the original run carried no per-stage configuration, so there was none to carry"
                      if not any(carried.values()) else
                      "the stages whose original carried a configuration were re-run with it; "
                      f"{sum(1 for v in carried.values() if not v)} stage(s) had none")))
            return out
    raise HTTPException(status_code=404, detail=f"Run {run_id} not found.")
