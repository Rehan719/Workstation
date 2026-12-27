"""
Resource Fabric — the unified, reconfigurable resource catalogue.

One place to discover, select, reconfigure, and COMBINE every resource of the
Workstation IDBO — across the Synthesis Lab, Design, Development, Delivery,
Build-to-Order, and the Forge. It federates (does not duplicate) the existing
process-intelligence engines, digital resources (reactors/factories/incubators/
labs/twins/generators/simulators), organism biomimetic systems, and the
enterprise/org layer into a single fabric. Selections can be composed into named,
reusable, re-runnable configurations.

  GET  /api/v1/resources                       — list/filter the resource fabric
  GET  /api/v1/resources/{resource_id}         — one resource + its reconfig schema
  POST /api/v1/resources/compose               — combine selected resources into a config
  GET  /api/v1/resources/compositions          — list saved compositions
  GET  /api/v1/resources/compositions/{cid}    — get one composition
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from agentic_core.config import data_path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from agentic_core.api._ai_provenance import (reply_evidence as _reply_evidence,      # W708
                                             no_reply_evidence as _no_reply_evidence,
                                             REFUSAL_GATE as _REFUSAL_GATE)        # W1186

from agentic_core.auth.core import get_current_user, request_owner_id, user_can_access
from agentic_core.auth import owner_ids as _oi2707      # W2707 - a design's owner is its account id


def _fabric_owner(user) -> str:
    """§14 (W324) — the owner id stamped onto user designs (server-side under auth)."""
    return request_owner_id(user if isinstance(user, dict) else None, "default")


def _require_design_access(rec: dict, user, kind: str, rid: str) -> None:
    """§14×§7 (W324) — user DESIGNS (compositions · swarm cascades · their runs) are tenant-scoped:
    previously the whole /api/v1/resources/* surface had zero auth and zero scoping — full
    anonymous CRUD of every tenant's designs under AUTH_ENABLED=true, and update_swarm wrote back
    into other tenants' VSB records. 404 (never 403); unowned legacy records admin-only under
    auth; single-user mode (auth off) unguarded."""
    if not _oi2707.may_reach(user if isinstance(user, dict) else None, rec):      # W2707 - by the account id
        raise HTTPException(status_code=404, detail=f"{kind} {rid} not found.")
from pydantic import BaseModel
from agentic_core.api._strict_models import STRICT     # W1796 (G14)

from agentic_core.vbs.quality import assure_delivery

router = APIRouter(prefix="/api/v1/resources", tags=["resource-fabric"])

_STORE = data_path("resource_compositions.json")

# Usage areas a resource can be selected into.
# synthesis | design | development | delivery | build_to_order | forge | commercialisation | governance | evolution


#  P3.31 clause 1 (round 10) - WHAT A RESOURCE NEEDS BEFORE THE FABRIC CAN START IT, in the registry's own
#  shape. A need is one of six kinds, each checked NOW by agentic_core.api.instrument_cell.needs_check:
#    module      the engine's entry point - the very import the fabric's handler makes - imports
#    completion  an OWNED completion tier answers (the deterministic floor counts, and the check says when
#                it is the floor that satisfies it)
#    config      a parameter without which the handler runs nothing; checked against a configuration
#    package     a third-party package; always OPTIONAL here (its absence narrows what the resource does)
#    model       a served model ABOVE the deterministic floor. `completion` cannot say this: the floor meets
#                it. OPTIONAL unless declared otherwise - the resource still starts on the floor, and what it
#                cannot do there is the need's `why`, which travels to the proposal and the page
#    none        the registration states that nothing is needed, with what was read to conclude it
#  SCOPE, said once: these are what the fabric needs to START the resource - read from the handler's own
#  branch. What the engine needs once started is the engine's, and is not declared here.
#  A registration WITHOUT `needs` declares nothing: it reads "not declared", never "needs nothing". An empty
#  list IS a statement (it needs nothing beyond this process), exactly as an empty parameter table is.
#  EVERY REGISTRATION DECLARES (P3.31 clause 2): one without `needs` is a registry defect, and the Instrument
#  Cell refuses the registry at import, naming it. `_R` itself does not default the field.
def _need_module(module: str, attr: str, why: str) -> Dict[str, Any]:
    return {"kind": "module", "module": module, "attr": attr, "why": why}


def _need_completion(why: str) -> Dict[str, Any]:
    return {"kind": "completion", "why": why}


def _need_config(param: str, why: str) -> Dict[str, Any]:
    return {"kind": "config", "param": param, "why": why}


def _need_package(package: str, why: str) -> Dict[str, Any]:
    return {"kind": "package", "package": package, "optional": True, "why": why}


def _need_model(why: str, optional: bool = True) -> Dict[str, Any]:
    return {"kind": "model", "optional": bool(optional), "why": why}


def _need_none(read: str) -> Dict[str, Any]:
    return {"kind": "none", "read": read, "why": "nothing is needed to start it: " + read}


def _need_science_retrieval(why: str) -> Dict[str, Any]:
    """G40 (W2327, P10.24 cl 3) - the scholarly retrieval setting, read at each check (optional: off, the resource
    still answers, and says retrieval is off)."""
    return {"kind": "science_retrieval", "optional": True, "why": why}


def _need_worker_lock(lib: str, why: str, optional: bool = False) -> Dict[str, Any]:
    """G40 (W3014, P15.16) - a worker environment's lock (locks/worker/<lib>.txt) pinned: a pending one is "not
    installed", never counted as pinned."""
    return {"kind": "worker_lock", "lib": lib, "optional": bool(optional), "why": why}


def _R(rid, name, cls, rtype, desc, caps, params, endpoint, usable_in,
       reusable=True, rerunnable=True, biomimetic=False, methods=("POST",), needs=None) -> Dict[str, Any]:
    return {
        "id": rid, "name": name, "resource_class": cls, "type": rtype, "description": desc,
        "capabilities": caps, "reconfigurable_params": params, "endpoint": endpoint,
        "methods": list(methods), "reusable": reusable, "rerunnable": rerunnable,
        "biomimetic": biomimetic, "usable_in": usable_in,
        **({"needs": list(needs)} if needs is not None else {}),
    }


# ── The unified resource registry (federates real, live resources) ────────────
_REGISTRY: List[Dict[str, Any]] = [
    # Process-Intelligence cognition engines
    _R("bdp", "Business Development Process", "process_intelligence", "engine",
       "8-stage business intelligence: market → value prop → model → GTM → financials → risk.",
       ["market analysis", "business model", "go-to-market", "financial model", "risk"],
       {"challenge": "str", "domain": "str"}, "/api/v1/intelligence/bdp",
       ["synthesis", "design", "commercialisation", "build_to_order", "forge"],
       needs=[_need_module("agentic_core.api.intelligence", "run_intelligence_collected", "the handler collects the engine's staged stream through it"),
              _need_completion("each stage is one completion; on the floor a stage is a scaffold composed from the request")]),
    _R("spi", "Scientific Process Intelligence", "process_intelligence", "engine",
       "8-stage research intelligence: problem → literature → hypothesis → methodology → validation.",
       ["hypothesis generation", "literature synthesis", "methodology", "validation"],
       {"challenge": "str", "domain": "str"}, "/api/v1/intelligence/spi",
       ["synthesis", "design", "development", "forge"],
       needs=[_need_module("agentic_core.api.intelligence", "run_intelligence_collected", "the handler collects the engine's staged stream through it"),
              _need_completion("each stage is one completion; on the floor a stage is a scaffold composed from the request")]),
    _R("apie", "Scholarship & Authorship Intelligence", "process_intelligence", "engine",
       "9-stage authorship: source discovery → argument → draft → evidence → peer review → publication.",
       ["research reports", "papers", "reviews", "citations", "integrity audit"],
       {"topic": "str", "genre": "str", "citation_style": "str", "word_count": "str"},
       "/api/v1/intelligence/authorship", ["synthesis", "design", "development", "forge"],
       needs=[_need_module("agentic_core.api.intelligence", "run_intelligence_collected", "the handler collects the engine's staged stream through it"),
              _need_completion("each stage is one completion; on the floor a stage is a scaffold composed from the request")]),
    _R("ddpie", "Design & Development Intelligence", "process_intelligence", "engine",
       "9-stage engineering: requirements → architecture → API → security → blueprint → tests → devops.",
       ["architecture", "api contract", "security", "test strategy", "devops"],
       {"system": "str", "tech_stack": "str", "scale": "str", "deployment_target": "str"},
       "/api/v1/intelligence/design-dev", ["design", "development", "delivery", "forge", "build_to_order"],
       needs=[_need_module("agentic_core.api.intelligence", "run_intelligence_collected", "the handler collects the engine's staged stream through it"),
              _need_completion("each stage is one completion; on the floor a stage is a scaffold composed from the request")]),
    _R("cognitive_cascade", "Cognitive Lenses + MJM", "process_intelligence", "engine",
       "One prompt headed by 6 cognitive lenses (Inkashaf/Samajh/Soch/Aqal/Hoshiyari/Iman), then MJM, then a synthesis.",
       ["pattern discovery", "comprehension", "reasoning", "anomaly detection", "values alignment"],
       {"problem": "str", "domain": "str"}, "/api/v1/intelligence/solve",
       ["synthesis", "design", "development", "delivery", "governance"], biomimetic=True,
       needs=[_need_module("agentic_core.api.intelligence", "solve_with_cognitive_stack", "the handler calls it"),
              _need_completion("three completions: the lenses as one prompt, the judgement, the synthesis")]),
    _R("mjm", "MJM Meta-Judgement", "process_intelligence", "engine",
       "The MJM Orchestrator (Mushahida → Jaiza → Muaina) — the meta-judgement system operating ABOVE the "
       "cognitive engines: witnessed observation → deep assessment → verified action directives. Reusable "
       "standalone: judges over supplied context, or auto-primes the cognitive cascade first.",
       ["meta-judgement", "witnessed observation", "deep assessment", "verified action directives"],
       {"problem": "str", "domain": "str", "prime": "bool (auto cognitive prime)", "engines": "list (priming engines)"},
       "/api/v1/intelligence/mjm", ["synthesis", "governance", "delivery", "design", "development"], biomimetic=True,
       needs=[_need_module("agentic_core.api.intelligence", "mjm_assess", "the handler calls it"),
              _need_completion("one completion primes the judgement and one makes it")]),
    _R("nexus", "Synthesis Nexus", "process_intelligence", "orchestrator",
       "4-layer chain: the cognitive lenses (one prompt) → MJM (one prompt) → a primary engine (chosen by a "
       "model's reply, else BDP as a stated default) → a synthesis over what ran.",
       ["engine routing (model-decided, else a stated default)", "cross-engine synthesis", "chaining"],
       {"challenge": "str", "domain": "str", "activity": "str"}, "/api/v1/intelligence/nexus",
       ["synthesis", "design", "development", "delivery"], biomimetic=True,
       needs=[_need_module("agentic_core.api.intelligence", "run_intelligence_collected", "the handler collects the engine's staged stream through it"),
              _need_completion("each layer of the chain is a completion"),
              _need_model("only a model's reply chooses the primary engine; on the floor it is BDP by a stated default")]),
    _R("genesis", "Genesis Sovereign Journey", "process_intelligence", "orchestrator",
       "End-to-end Concept → Design → Commercialisation, ending in a living VSB blueprint.",
       ["conceptualisation", "design", "commercialisation", "vsb blueprint"],
       {"problem": "str", "domain": "str", "realm": "str"}, "/api/v1/genesis/journey",
       ["synthesis", "design", "development", "delivery", "commercialisation"], biomimetic=True,
       needs=[_need_module("agentic_core.api.genesis", "genesis_journey", "the handler runs the journey through it, establishing no entity"),
              _need_completion("each phase of the journey is a completion")]),

    # Digital resources (reconfigurable / rerunnable / reusable)
    _R("synthesis_studio", "Synthesis Lab", "digital_resource", "laboratory",
       "Autonomously generates varied content types (reports, decks, sites, apps, models) from instructions + data.",
       ["multi-format content generation", "9-stage BTO cascade", "vsb spawn"],
       {"brief": "str", "output_types": "list", "domain": "str"}, "/api/v1/studio/synthesise",
       ["synthesis", "design", "development", "forge"],
       needs=[_need_module("agentic_core.api.synthesis_studio", "run_lab_cascade", "the handler calls it"),
              _need_completion("each cascade stage is a completion")]),
    _R("reactor", "Reactor · Incubate + Experiment + Studio", "digital_resource", "reactor",
       "The §7 composite Reactor (vision definition): Incubator (parameterised Temperature/Mutation/"
       "Iteration evolution) + Experimentation (what-if scenarios) + Studio (2D analytics & insight over "
       "the REAL evolution fitness) — orchestrated into one run on the native swarm.",
       ["evolution (temperature/mutation/iteration)", "what-if scenarios", "visual analytics & insight"],
       {"subject": "str", "variants": "int 2-5", "temperature": "float 0-1 (diversity)",
        "mutation": "float 0-1", "iterations": "int 1-4", "scenarios": "list (one what-if per line)"},
       "/api/v1/reactor/composite", ["synthesis", "design", "development", "forge", "evolution"],
       needs=[_need_module("agentic_core.api.products", "run_reactor_composite", "the handler calls it"),
              _need_completion("the tournament, the scenarios and the comparison are completions"),
              _need_model("on the floor no variant is scored, so there is no winner and no chart")]),
    _R("factory", "Production Factory", "digital_resource", "factory",
       "Generates production-grade artefacts (business model, spec, marketing plan, pitch, report).",
       ["artefact production", "production-grade output"],
       {"product_type": "str", "brief": "str"}, "/api/v1/factory/produce",
       ["delivery", "build_to_order", "forge", "commercialisation"],
       needs=[_need_module("agentic_core.api.products", "run_factory_produce", "the handler calls it"),
              _need_completion("one completion writes the artefact")]),
    _R("incubator", "Evolution Incubator", "digital_resource", "incubator",
       "The §7 Reactor's generation/evolution loop: each generation produces N variations at a diversity "
       "Temperature, scores + ranks them, and across Iterations the winner is Mutation-evolved into the "
       "next generation — a parameterised Temperature/Mutation/Iteration loop (user design control).",
       ["variation generation", "scoring", "ranking", "parameterised evolution (temperature/mutation/iteration)"],
       {"base_prompt": "str", "variants": "int (2-5)", "temperature": "float 0-1 (diversity)",
        "mutation": "float 0-1 (per-generation change)", "iterations": "int 1-4 (generations)"},
       "/api/v1/incubator/evolve", ["development", "forge", "evolution"],
       needs=[_need_module("agentic_core.api.products", "incubator_evolve", "the handler calls it"),
              _need_completion("each generation is two completions and the summary is one more"),
              _need_model("on the floor the scorer returns no score lines, so no variant is scored and no winner is named")]),
    _R("petri_dish", "Petri Dish", "digital_resource", "petri_dish",
       "The §7 smallest CONTAINED experiment: culture one specimen (idea/hypothesis) in isolation under a "
       "chosen medium over a few passages on the native fabric, then assess viability — QMS-gated. Distinct "
       "from the Reactor (multi-scenario what-ifs) and the Incubator (evolutionary tournament).",
       ["contained culture", "isolation experiment", "viability assessment", "idea incubation"],
       {"specimen": "str", "medium": "str (conditions)", "iterations": "int 1-3 (passages)", "domain": "str"},
       "/api/v1/petri/culture", ["synthesis", "design", "development", "forge", "evolution"],
       needs=[_need_module("agentic_core.api.products", "petri_culture", "the handler calls it"),
              _need_completion("each passage is a completion"),
              _need_model("on the floor viability is not assessable: the floor does not judge it")]),
    _R("experimentation", "Reactor · Experimentation", "digital_resource", "experimentation",
       "The §7 Reactor's what-if engine: describes + compares the outcomes of user-defined scenarios, "
       "ranked against fitness criteria — on the native fabric (in-house), QMS-gated.",
       ["what-if scenarios", "outcomes in words", "scenario comparison", "ranking"],
       {"subject": "str", "scenarios": "list (one what-if per line)", "domain": "str"},
       "/api/v1/reactor/experiment", ["synthesis", "design", "development", "forge", "evolution"],
       needs=[_need_module("agentic_core.api.products", "reactor_experiment", "the handler calls it"),
              _need_completion("each scenario and the comparison are completions"),
              _need_model("on the floor the scenarios are not ranked: the comparison comes back as a generic frame")]),
    _R("studio", "Reactor · Studio", "digital_resource", "studio",
       "The §7 Reactor's Studio: 2D/3D visual analytics & insight over a REAL data series — computes "
       "deterministic stats (count/total/mean/min/max/range) and an in-house insight narrative; renders "
       "bar/line/scatter charts (scatter carries an optional z magnitude). Visualises real data, never faked.",
       ["2d charts", "scatter / z-magnitude", "computed analytics", "insight narrative"],
       {"title": "str", "series": "list of {label,value[,z]}", "chart_type": "bar|line|scatter"},
       "/api/v1/reactor/studio", ["synthesis", "design", "development", "forge", "evolution", "delivery"],
       needs=[_need_module("agentic_core.api.products", "reactor_studio", "the handler calls it"),
              _need_config("series", "with no numeric series configured the handler runs nothing and the "
                                     "resource contributes a prompt stage only")]),
    _R("generator", "Artefact Generator", "digital_resource", "generator",
       "Generates ONE concrete, targeted artefact (code · schema · config · content · model spec) in a "
       "chosen format on the native swarm — distinct from the Factory (multi-section document production) "
       "and the Laboratory (concept→commercialisation cascade). Reconfigurable / rerunnable / reusable.",
       ["code generation", "schema generation", "config/content generation", "format control"],
       {"artefact_type": "str (code|schema|config|content|model_spec)", "spec": "str",
        "format": "str (python|json|yaml|markdown|…)"},
       "/api/v1/generator/produce", ["development", "forge", "delivery", "build_to_order"],
       needs=[_need_module("agentic_core.api.products", "run_generator", "the handler calls it"),
              _need_completion("one completion writes the artefact")]),
    _R("digital_twin", "Digital Twin & Simulator", "digital_resource", "simulator",
       #  W656 (ledger v15 R4.0) - what a composed stage of this resource DOES: it said "Forward-simulates"
       "Writes a scenario narrative for a system from a simulator-persona prompt on the native swarm (state "
       "trajectory · emergent behaviour · stress points · setpoints). In a composition NO simulator or "
       "engine runs and nothing is computed; the twin's own route is not called.",
       ["scenario simulation", "forward modelling", "stress/failure analysis", "setpoint optimisation"],
       {"system": "str", "scenario": "str"}, "/api/v1/twin/simulate", ["design", "development", "delivery", "forge"],   # W324 — a REAL route, not the bare prefix
       needs=[_need_module("agentic_core.ai.native", "orchestrator", "the handler sends one persona prompt to it"),
              _need_completion("one completion writes the narrative")]),

    # Organism biomimetic systems
    _R("gaas_v5", "Constitutional Gate (gaas.v5)", "organism_system", "governance_engine",
       "v16-Omega constitutional interceptor + self-tuning breaker + SHA3-512 UEG audit log.",
       ["pre/post gate", "self-tuning circuit breaker", "tamper-evident audit"],
       {"action_type": "str", "payload": "dict"}, "/api/v1/gaas/intercept",
       ["governance", "delivery", "evolution"], biomimetic=True,
       needs=[_need_module("agentic_core.api.constitutional_gaas", "gaas_intercept", "the handler routes the objective through it")]),
    _R("sovereign_evolution", "Sovereign Evolution Office", "organism_system", "evolution_engine",
       "Autonomous self-improvement curated by the VSB org (CEO→C-Suite→CoE→BTO), routes to Change Control.",
       ["introspection", "org-curated proposals", "transformation roadmap", "governance hand-off"],
       {"focus": "str", "submit_to_change_control": "bool"}, "/api/v1/sovereign-evolution/cycle",
       ["evolution", "governance"], biomimetic=True,
       needs=[_need_module("agentic_core.api.sovereign_evolution", "office_status", "the handler reads the office state through it; no cycle is run")]),
    _R("nervous_system", "Nervous System", "organism_system", "biomimetic",
       "Signal routing, reflex arcs, arousal state — the organism's live event field. When composed, "
       "fires a real cognitive signal for the objective + reads the live arousal.",
       ["signal routing", "reflex arcs", "arousal state"], {},
       "/api/v1/organism/nervous/status", ["governance", "evolution"], biomimetic=True,
       methods=("GET",),
       needs=[_need_module("agentic_core.organism.nervous", "nervous", "the handler fires a signal on it"),
              _need_module("agentic_core.organism.biobus", "biobus", "the handler reads the arousal state from it")]),   # W640 — it declared POST by default; the application serves this path on GET
    _R("immune", "Immune System", "organism_system", "biomimetic",
       "Error-rate ring buffer → live health score + threat level — the organism's defence. When "
       "composed, contributes the genuine current immune reading.",
       ["health score", "threat level", "anomaly detection"], {},
       "/api/v1/organism/self-healing/status", ["governance", "evolution", "delivery"], biomimetic=True, methods=("GET",),
       needs=[_need_module("agentic_core.organism.immune", "immune", "the handler reads its status")]),   # W324 — the immune reading's REAL live route
    _R("self_healing", "Self-Healing Reflex", "organism_system", "biomimetic",
       "Per-provider circuit breakers (CLOSED/OPEN/HALF_OPEN) + healing log — automatic recovery. When "
       "composed, contributes the live breaker/health reading.",
       ["circuit breakers", "auto-recovery", "healing log"], {},
       "/api/v1/organism/self-healing/status", ["governance", "evolution", "delivery"], biomimetic=True, methods=("GET",),
       needs=[_need_module("agentic_core.organism.self_healing", "self_healer", "the handler reads its status")]),
    _R("metabolic", "Metabolic / ATP", "organism_system", "biomimetic",
       "The SIMULATED ATP energy model (a simulator, not a measurement of this platform's energy) + the "
       "composite-health mode (FULL_POWER/NOMINAL/DEGRADED/EMERGENCY) — the organism's metabolism. When "
       "composed, reads the simulated ATP figure + the operating mode.",
       ["atp energy model", "composite health", "operating mode"],
       {"metabolic_load": "float 0-1"}, "/api/v1/organism/status", ["governance", "evolution"], biomimetic=True, methods=("GET",),
       needs=[_need_module("agentic_core.organism.biobus", "biobus", "the handler reads the organism context from it")]),
    _R("circadian", "Circadian Heartbeat", "organism_system", "biomimetic",
       "Time-of-day cycle (ACTIVE_FOCUS/ACTIVE_REST/REST/MAINTENANCE) modulating cognition + metabolism. "
       "When composed, reads the live circadian phase.",
       ["circadian cycle", "peak-focus window", "rhythm modulation"], {},
       "/api/v1/organism/status", ["governance", "evolution"], biomimetic=True, methods=("GET",),
       needs=[_need_module("agentic_core.organism.biobus", "biobus", "the handler reads the organism context from it")]),
    _R("genome", "Genome Registry", "organism_system", "biomimetic",
       "3-layer epigenetic memory encoding VSB DNA and acquired traits.",
       ["DNA encoding", "epigenetic memory", "trait inheritance"], {"trait": "str"},
       "/api/v1/organism/genome", ["design", "delivery", "evolution"], biomimetic=True,
       methods=("GET",),
       needs=[_need_module("agentic_core.organism.genome", "encode_genome", "the handler calls it"),
              _need_completion("one completion is asked for the trait lines"),
              _need_model("the floor declares no trait values, so on the floor nothing is encoded: every axis holds the default and so does the fitness",
                          optional=False)]),   # OWNER RULING 2026-10-12: REQUIRED for the genome alone - with no model served it reads unavailable and is never proposed   # W324 — the genome's REAL route · W640 — and its real method (it declared POST)

    # Enterprise / org layer
    _R("vsb_spawn", "VSB Spawn Pipeline", "enterprise_org", "spawner",
       "Spawns a living VSB IDBO entity via cascade → MJM → GaaS → genome → swarm (SSE).",
       ["vsb instantiation", "genome encoding", "swarm config"],
       {"challenge": "str", "domain": "str", "scope": "str"}, "/api/v1/vsb/spawn",
       ["delivery", "commercialisation", "build_to_order"],
       needs=[_need_none("the fabric's real-resource handler has no branch for this id, so composing it starts no engine")]),
    _R("genesis_establish", "Establish Enterprise IDBO", "enterprise_org", "spawner",
       "Turns a Genesis blueprint into a real, persisted, governed, operational VSB IDBO entity.",
       ["living entity generation", "blueprint → enterprise"],
       {"problem": "str", "domain": "str", "concept": "str", "commercialisation": "str"},
       "/api/v1/genesis/establish", ["delivery", "commercialisation"],
       needs=[_need_none("the fabric's real-resource handler has no branch for this id, so composing it starts no engine")]),
    _R("vsb_org_swarm", "AI CEO → C-Suite → CoE", "enterprise_org", "org_swarm",
       "The §5 living-organisation cascade: the AI CEO directs a USER-DESIGNED C-Suite, each officer drives "
       "its Centre of Excellence, and the Business Transformation Office build-to-orders the delivery. "
       "Reconfigure the org structure — which C-Suite officers — via csuite_roles (design control).",
       ["ceo directive", "reconfigurable c-suite", "coe synthesis", "build-to-order"],
       {"mission": "str", "domain": "str",
        "csuite_roles": "e.g. CSO,CFO,CTO,COO,CLO,Forecasting,Policy", "coe_specialisms": "e.g. Pricing,Compliance"},
       "/api/v1/swarm/cascade",
       ["delivery", "build_to_order", "commercialisation", "governance"],
       needs=[_need_module("agentic_core.api.swarm", "cascade_orchestration", "the composition runner calls it for this resource"),
              _need_completion("each officer and each centre of the cascade is a completion")]),
    _R("change_control", "Change Control Agency", "enterprise_org", "governance",
       "Arms-length governance: LOW auto-approved when healthy; MEDIUM/HIGH reviewed (a model marker, else the organism-health rule — said so, and with auth on applied only for an admin requester); CRITICAL held for an explicit admin decision.",
       ["change submission", "tiered review", "governed implementation"],
       {"title": "str", "change_type": "str", "description": "str"}, "/api/v1/cca/submit",
       ["governance", "evolution", "delivery"],
       needs=[_need_module("agentic_core.api.change_control", "_determine_tier", "the handler classifies the objective with it"),
              _need_module("agentic_core.organism.immune", "immune", "the handler reads the threat level from it"),
              _need_module("agentic_core.organism.biobus", "biobus", "the handler reads the measured organism health from it")]),
    _R("capital_fund", "Capital Fund", "enterprise_org", "treasury",
       "Virtual capital allocation + marketplace for the VSB ecosystem (virtual WST only — real-money "
       "rails gated). When composed, reads the live treasury (available/allocated/utilisation/health).",
       ["capital allocation", "portfolio", "marketplace"], {"amount": "float", "recipient": "str"},
       "/api/v1/fund/allocate", ["delivery", "commercialisation"],
       needs=[_need_module("agentic_core.api.capital_fund", "fund_status", "the handler reads the virtual treasury through it"),
              _need_module("agentic_core.api.capital_fund", "fund_portfolio", "the handler reads the allocations through it")]),
    _R("products_catalogue", "Products Catalogue", "enterprise_org", "catalogue",
       "The real product catalogue (the owned SDK/product set). When composed, returns the genuine "
       "catalogue ranked by relevance to the objective (deterministic token match — never fabricated).",
       ["product catalogue", "relevance match", "tiers"], {}, "/api/v1/catalog/products",
       ["commercialisation", "delivery", "build_to_order"], methods=("GET",),
       needs=[_need_module("agentic_core.catalog.api", "served_products", "the handler ranks its rows")]),
    _R("build_to_order", "Build-to-Order", "enterprise_org", "bto",
       "Bespoke Build-to-Order: assemble a real blueprint integrating chosen catalogue products + "
       "platform components (entity/organism/VSB/C-Suite). When composed, builds the genuine blueprint.",
       ["bespoke assembly", "product integration", "blueprint"],
       {"entity_name": "str", "product_resources": "list (catalog slugs)", "components": "list (vsb,csuite,…)"},
       "/api/v1/bto/configure", ["build_to_order", "delivery", "commercialisation"],
       needs=[_need_module("agentic_core.catalog.bto", "configure_bto", "the handler assembles the blueprint with it"),
              _need_module("agentic_core.catalog.api", "served_products", "the handler takes its default products from it")]),
    _R("compliance", "Unified Compliance Engine", "process_intelligence", "engine",
       "Sharia/Halal · UK Legal (London) · Regulatory · EHS · Ethical · Constitutional — one federated check.",
       ["halal/sharia", "uk legal", "regulatory", "ehs", "ethical", "constitutional"],
       {"subject": "str", "domain": "str", "jurisdiction": "str"}, "/api/v1/compliance/check",
       ["synthesis", "design", "development", "delivery", "commercialisation", "governance", "forge", "build_to_order"],
       needs=[_need_module("agentic_core.api.compliance", "check", "the handler calls it")]),

    # Native AI fabric — Workstation's OWN AI resources (in-house-first, no external dependency)
    _R("native_orchestrator", "Native AI Orchestrator", "ai_native", "orchestrator",
       "In-house-first completion over OWNED resources: native structured-reasoning floor · local "
       "Ollama model when present · external accelerants opt-in only. Every result reports served_by.",
       ["in-house completion", "graceful degradation", "provenance (served_by)", "model preference (auto/native/local)"],
       {"prompt": "str", "agent": "str", "prefer_external": "bool", "model": "str (auto|native|local)"},
       "/api/v1/native-ai/complete",
       ["synthesis", "design", "development", "delivery", "governance", "forge"],
       needs=[_need_module("agentic_core.ai.native", "orchestrator", "the handler calls orchestrator.complete"),
              _need_completion("one completion is the whole of what this resource does")]),
    _R("native_ensemble", "Native AI Model Ensemble", "ai_native", "ensemble",
       "Run a prompt across MULTIPLE owned models in parallel, then synthesise a consensus — owned "
       "orchestration as a composable resource. Defaults to all discovered local models + the native floor; "
       "every member reports which owned resource served it.",
       ["multi-model ensemble", "parallel", "consensus synthesis", "owned-model provenance"],
       {"prompt": "str", "models": "list (tier ids; empty = all owned)", "synthesize": "bool"},
       "/api/v1/native-ai/ensemble",
       ["synthesis", "design", "development", "delivery", "governance", "forge"],
       needs=[_need_module("agentic_core.ai.native", "orchestrator", "the handler calls orchestrator.ensemble"),
              _need_completion("each member of the ensemble is a completion")]),
    _R("native_swarm", "Native AI Swarm", "ai_native", "swarm",
       "A bespoke, RECONFIGURABLE agent-cascade run on Workstation's OWN resources — define stages "
       "(role + instruction); each stage completes in-house-first and feeds the next. Define once, "
       "reuse and re-run as a living resource (full user design control).",
       ["bespoke cascade", "reconfigurable stages", "in-house provenance", "reusable", "rerunnable"],
       {"agent": "str", "context": "str", "stages": "list[{role,instruction}]"},
       "/api/v1/resources/swarm/run",
       ["synthesis", "design", "development", "delivery", "governance", "forge", "build_to_order"],
       needs=[_need_module("agentic_core.ai.native", "orchestrator", "the handler calls orchestrator.swarm"),
              _need_completion("each stage of the cascade is a completion")]),

    #  W2008 (P7.8) - THE LOOP'S SANDBOX, kind "sandbox" (not "factory"): a worker-only build in a temporary copy of
    #  the tree, run ONLY by a job of kind loop_sandbox_build through the job queue (agentic_core/organism/jobs.py);
    #  the fabric's handler refuses to compose it, and its availability reads the worker setting and the machine role
    #  (agentic_core/api/instrument_cell.py). Its endpoint is the job queue's read, where its jobs are listed.
    _R("sandbox", "Loop Sandbox (worker only)", "digital_resource", "sandbox",
       "The evolution loop's builder hands: copies the tree at a commit, applies a candidate to the commission's "
       "declared and unprotected files only, runs only its fixed command table, returns the diff and hashes, and "
       "removes its copy. Never commits, pushes or promotes; never on the release machine.",
       ["sandboxed build for the loop's jobs"], {}, "/api/v1/organism/jobs", ["development"], methods=("GET",),
       needs=[_need_none("the fabric starts nothing for it (its handler refuses to compose it): only a "
                         "loop_sandbox_build job runs it, on a worker")]),

    #  G86 (FU-2851, FU-2881, FU-2999; P17.11, P17.16, P17.22) - WHAT A PROTOCOL JOB RUNS, one registration for each of
    #  the three kinds a runner now serves (agentic_core/interop/admit.py RUNS names each kind's). The one admission
    #  order's capability and appraisal steps read them, at admission and again before every side effect. The fabric
    #  starts none of them (its handler has no branch): only an admitted job does, under a person's delegation, its
    #  switch the Owner's and off. Their endpoint is the job queue's read, where their jobs are listed.
    _R("protocol_a2a_task", "A2A task (a peer's, a person admitted)", "digital_resource", "protocol_run",
       "A task an outside peer proposed and a person approved, run by the job a2a.task: its material fenced, a model "
       "reached only through the gateway (which refuses peer material), the task answered with what was done.",
       ["run a peer's admitted A2A task"], {}, "/api/v1/organism/jobs", ["development"], methods=("GET",),
       needs=[_need_none("the fabric starts nothing for it: only an admitted a2a.task job runs it "
                         "(interop/a2a/tasks.py run_job)")]),
    _R("protocol_agui_run", "AG-UI run (a peer's, under its delegation)", "digital_resource", "protocol_run",
       "A run an outside frontend started under a person's delegation, run by the job agui.run: its events written to "
       "the peer's own run log, a model reached only through the gateway (which refuses peer material).",
       ["run a peer's admitted AG-UI run"], {}, "/api/v1/organism/jobs", ["development"], methods=("GET",),
       needs=[_need_none("the fabric starts nothing for it: only an admitted agui.run job runs it "
                         "(interop/agui/remote.py run_job)")]),
    _R("protocol_acp_turn", "ACP turn (a coding agent in its box)", "digital_resource", "protocol_run",
       "One prompt to a coding agent over ACP for a commission in progress, run by the job acp.turn under a person's "
       "delegation for that exact prompt; the agent's asks answered by policy or a person, its run never promoted.",
       ["run an admitted ACP turn"], {}, "/api/v1/organism/jobs", ["development"], methods=("GET",),
       needs=[_need_none("the fabric starts nothing for it: only an admitted acp.turn job runs it "
                         "(interop/acp_client/cascade.py run_job)")]),

    #  G16 (BM-04 W3105, P16.6) - THE MIGRATION FILE READERS: each reader of the file source is a registration (its
    #  contract, limits and outcome vocabulary), and the fabric starts none of them: its handler has no branch for
    #  them. A reader runs only under a customer's migration mandate, through the file source
    #  (agentic_core/migration/sources/files.py), after the deterministic screens (no antivirus engine). Their data
    #  class is customer_import (never sent to any model), so no MCP surface lists them (mcp/exclusions.py).
    _R("migration_reader_delimited", "Migration reader: CSV and TSV", "migration", "file_reader",
       "CSV and TSV files: stdlib csv, the charset read from the first 64 KiB, a header by names, a ragged row kept with its disposition, a cell beginning with a formula character kept as text and never evaluated. Outcomes: inspected, empty (only when read whole), not inspected (with the reason and the limit), "
       "quarantined; deterministic screens; no antivirus engine.",
       ["read a customer's CSV and TSV file under a mandate"], {}, "/api/v1/migrations/{mandate_id}/files",
       ["delivery"],
       needs=[_need_none("the fabric's real-resource handler has no branch for this id, so composing it starts no "
                         "engine: a migration reader runs only under a mandate, through the file source")]),
    _R("migration_reader_xlsx", "Migration reader: XLSX", "migration", "file_reader",
       "XLSX workbooks after the ZIP screen: openpyxl read-only, values only; a formula with no cached value is not read and never evaluated; sheet, row and column caps. Outcomes: inspected, empty (only when read whole), not inspected (with the reason and the limit), "
       "quarantined; deterministic screens; no antivirus engine.",
       ["read a customer's XLSX file under a mandate"], {}, "/api/v1/migrations/{mandate_id}/files",
       ["delivery"],
       needs=[_need_none("the fabric's real-resource handler has no branch for this id, so composing it starts no "
                         "engine: a migration reader runs only under a mandate, through the file source")]),
    _R("migration_reader_json", "Migration reader: JSON and JSON Lines", "migration", "file_reader",
       "JSON and JSON Lines: depth counted on the bytes before the parser runs (at most 64), strings at most 1 MB. Outcomes: inspected, empty (only when read whole), not inspected (with the reason and the limit), "
       "quarantined; deterministic screens; no antivirus engine.",
       ["read a customer's JSON and JSON Lines file under a mandate"], {}, "/api/v1/migrations/{mandate_id}/files",
       ["delivery"],
       needs=[_need_none("the fabric's real-resource handler has no branch for this id, so composing it starts no "
                         "engine: a migration reader runs only under a mandate, through the file source")]),
    _R("migration_reader_xml", "Migration reader: XML", "migration", "file_reader",
       "XML only through defusedxml: no document type, entity or external reference; depth at most 64. Outcomes: inspected, empty (only when read whole), not inspected (with the reason and the limit), "
       "quarantined; deterministic screens; no antivirus engine.",
       ["read a customer's XML file under a mandate"], {}, "/api/v1/migrations/{mandate_id}/files",
       ["delivery"],
       needs=[_need_none("the fabric's real-resource handler has no branch for this id, so composing it starts no "
                         "engine: a migration reader runs only under a mandate, through the file source")]),
    _R("migration_reader_email", "Migration reader: EML and MBOX", "migration", "file_reader",
       "EML and MBOX: headers, the first text body, and attachments listed as attachments (read only when asked, bounded). Outcomes: inspected, empty (only when read whole), not inspected (with the reason and the limit), "
       "quarantined; deterministic screens; no antivirus engine.",
       ["read a customer's EML and MBOX file under a mandate"], {}, "/api/v1/migrations/{mandate_id}/files",
       ["delivery"],
       needs=[_need_none("the fabric's real-resource handler has no branch for this id, so composing it starts no "
                         "engine: a migration reader runs only under a mandate, through the file source")]),
    _R("migration_reader_calendar", "Migration reader: ICS and VCF", "migration", "file_reader",
       "ICS calendars and VCF contacts: a line parser, no library; nesting and property caps. Outcomes: inspected, empty (only when read whole), not inspected (with the reason and the limit), "
       "quarantined; deterministic screens; no antivirus engine.",
       ["read a customer's ICS and VCF file under a mandate"], {}, "/api/v1/migrations/{mandate_id}/files",
       ["delivery"],
       needs=[_need_none("the fabric's real-resource handler has no branch for this id, so composing it starts no "
                         "engine: a migration reader runs only under a mandate, through the file source")]),
    _R("migration_reader_pdf", "Migration reader: PDF", "migration", "file_reader",
       "PDF text through pypdf, after the screen counted every flate stream; pages capped. Outcomes: inspected, empty (only when read whole), not inspected (with the reason and the limit), "
       "quarantined; deterministic screens; no antivirus engine.",
       ["read a customer's PDF file under a mandate"], {}, "/api/v1/migrations/{mandate_id}/files",
       ["delivery"],
       needs=[_need_none("the fabric's real-resource handler has no branch for this id, so composing it starts no "
                         "engine: a migration reader runs only under a mandate, through the file source")]),
    _R("migration_reader_docx", "Migration reader: DOCX", "migration", "file_reader",
       "DOCX text through python-docx, after the ZIP screen. Outcomes: inspected, empty (only when read whole), not inspected (with the reason and the limit), "
       "quarantined; deterministic screens; no antivirus engine.",
       ["read a customer's DOCX file under a mandate"], {}, "/api/v1/migrations/{mandate_id}/files",
       ["delivery"],
       needs=[_need_none("the fabric's real-resource handler has no branch for this id, so composing it starts no "
                         "engine: a migration reader runs only under a mandate, through the file source")]),
    _R("migration_reader_zip", "Migration reader: ZIP", "migration", "file_reader",
       "ZIP archives: members, total uncompressed size, ratio and nesting counted before a member is read; unsafe paths and links refused; each member read by its own reader. Outcomes: inspected, empty (only when read whole), not inspected (with the reason and the limit), "
       "quarantined; deterministic screens; no antivirus engine.",
       ["read a customer's ZIP file under a mandate"], {}, "/api/v1/migrations/{mandate_id}/files",
       ["delivery"],
       needs=[_need_none("the fabric's real-resource handler has no branch for this id, so composing it starts no "
                         "engine: a migration reader runs only under a mandate, through the file source")]),
    #  G24 (BM-14, W3115 in part): the SQLite source (agentic_core/migration/sources/sql.py), customer_import like
    #  the file readers: started by no handler branch, off every MCP surface
    _R("migration_reader_sqlite", "Migration reader: SQLite", "migration", "file_reader",
       "SQLite databases, read only (uri mode=ro, immutable) through the standard library: no stored code runs (views, triggers and virtual tables not read, generated columns not selected), nothing attached, no extension loaded, no free SQL; rows, columns, bytes and time bounded. Outcomes: inspected, empty (only when read whole), not inspected (with the reason and the limit), "
       "quarantined; deterministic screens; no antivirus engine.",
       ["read a customer's SQLite file under a mandate"], {}, "/api/v1/migrations/{mandate_id}/files",
       ["delivery"],
       needs=[_need_none("the fabric's real-resource handler has no branch for this id, so composing it starts no "
                         "engine: a migration reader runs only under a mandate, through the file source")]),

    #  G40 (SC15 W2327, P10.24 cl 3; OS-05 W3014, P15.16) - THE SCIENCE ENGINES AND THE ENGINE PACKS as fabric resources
    #  the Instrument Cell composes (its contracts derived from these rows). Each runs, when composed, for the person
    #  composing, in their own records with no entity (never anyone else's, never the library), through its own module:
    #  screened first (G05, failing closed), its computations in a contained child under the sandbox's block with the
    #  network none, a pack's primary engine only through ext_runner. A review is a person's recorded workflow: the fabric
    #  has no branch for it. With retrieval off, the enquiry's and verify's availability says so (a declared need).
    _R("science_enquiry", "Science: enquiry (a verified literature list)", "digital_resource", "engine",
       "An enquiry in its quick mode: the question screened, the scholarly providers searched through the one egress gate (retrieval is off by default, and then nothing is searched and it says so), the records deduplicated and kept in the person's own Science store, each reference shown only at the level it was verified to.",
       ["verified literature list", "literature search", "enquiry"], {}, "/api/v1/science/enquiry", ["synthesis", "design", "development"],
       needs=[_need_science_retrieval("an enquiry searches the scholarly providers; with retrieval off it searches "
                                      "nothing and keeps an answer that says so")]),
    _R("science_verify", "Science: verify a reference", "digital_resource", "engine",
       "A reference verified level by level (identity, bibliographic, availability, fidelity, support, statistics, current validity), each said as words with its date and basis, never a grade; nothing kept.",
       ["reference verification", "verify reference", "citation check"], {"reference": "json"}, "/api/v1/science/verify",
       ["synthesis", "design", "development", "governance"],
       needs=[_need_config("reference", "the reference to verify (doi, pmid, title, venue, year)"),
              _need_science_retrieval("level A (identity) looks the reference up at a provider; with retrieval off "
                                      "it reads 'not checked'")]),
    _R("science_review", "Science: a recorded review", "digital_resource", "engine",
       "A narrative, scoping or rapid review run as a recorded, versioned workflow with a frozen protocol and named screeners; called systematic only when its workflow was. A person screens: the fabric has no branch for it.",
       ["literature review", "narrative review", "scoping review"], {}, "/api/v1/science/reviews", ["synthesis", "design"],
       needs=[_need_none("the fabric's real-resource handler has no branch for this id, so composing it starts no "
                         "engine: a review runs only through its own routes, where a person screens")]),
    _R("science_statistics", "Science: a statistics run", "digital_resource", "engine",
       "One declared statistics method (SciPy) on the person's entered data, its assumptions checked and said, computed in a contained child with its manifest kept.",
       ["statistics", "statistical test", "meta-analysis"], {"method": "str", "args": "json", "data": "json"},
       "/api/v1/science/runs", ["synthesis", "design", "development"],
       needs=[_need_config("method", "one of the declared statistics methods (runs.STATS_CALLS)")]),
    _R("science_modelling", "Science: a model run", "digital_resource", "engine",
       "One declared model (equations in the restricted grammar, units checked first) solved in a contained child with its manifest kept; never eval or exec.",
       ["modelling", "ode model", "simulation of a declared model"], {"model": "json", "t_span": "json"},
       "/api/v1/science/runs", ["synthesis", "design", "development"],
       needs=[_need_config("model", "a declared model (science/model.py's shape)"),
              _need_config("t_span", "the span: two numbers")]),
    _R("science_engine_discrete_event", "Engine pack: discrete-event (SimPy)", "digital_resource", "engine",
       "A named discrete-event case run by SimPy in its own worker environment, only through its adapter (ext_runner, the network none); no incumbent, so nothing runs while SimPy is not installed. The answer carries the case's assumptions, units and limits.",
       ["discrete-event simulation", "queue simulation"], {"case": "str (a discrete_event case)", "engine": "str (primary)"},
       "/api/v1/science/runs", ["synthesis", "design", "development"],
       needs=[_need_worker_lock("simpy", "SimPy is the pack's only engine; it runs only in its own pinned worker "
                                         "environment")]),
    _R("science_engine_optimisation", "Engine pack: optimisation (OR-Tools; scipy.optimize the incumbent)",
       "digital_resource", "engine",
       "A named linear programme solved by scipy.optimize (the incumbent) in the run's contained child, or by OR-Tools in its own worker environment through its adapter once installed. The answer carries the case's assumptions, units and limits.",
       ["optimisation", "linear programme"], {"case": "str (an optimisation case)", "engine": "str (primary|incumbent)"},
       "/api/v1/science/runs", ["synthesis", "design", "development"],
       needs=[_need_worker_lock("ortools", "OR-Tools, the pack's primary engine; without it the incumbent "
                                           "scipy.optimize answers", optional=True)]),
    _R("science_engine_symbolic", "Engine pack: symbolic (the grammar's own algebra)", "digital_resource", "engine",
       "A named symbolic case on SC09's restricted grammar (differentiation and folding on its own trees; nothing evaluated from text) in the run's contained child. SymPy is not wired (FU-604, FU-2688). The answer carries the case's assumptions, units and limits.",
       ["symbolic algebra", "differentiation"], {"case": "str (a symbolic case)", "engine": "str (incumbent)"},
       "/api/v1/science/runs", ["synthesis", "design", "development"],
       needs=[_need_none("the grammar's own algebra runs in the science run's contained child; SymPy is not wired "
                         "(FU-604 keeps live code from importing it; FU-2688)")]),

    # Workstation's OWN omnimedia output factory — surfaced into the fabric so the swarm/delivery
    # pipeline can render deliverables across formats (agentic_core.omnimedia).
    _R("omnimedia", "Omnimedia Output Factory", "output_media", "generator",
       # §7 (W495, FU-123, S4.3) — this hard-coded "10 LIVE ... pdf · docx · pptx · xlsx" and put
       # "png/svg" among the not-yet-produced, which is BOTH the wrong count and the two groups the
       # wrong way round: the served /output-formats reports 8 live (md, html, slides, txt, json,
       # video-html, svg, png) and lists pptx/pdf/docx/xlsx/mp4/mp3 as catalogue targets. Worse, the
       # live set is DEPENDENCY-CONDITIONAL — pdf/docx/pptx/xlsx/png appear only when fpdf2,
       # python-docx, python-pptx, openpyxl and Pillow are importable — so no static list can be true
       # across deployments. The description states the MECHANISM and _live_formats_sentence() appends
       # this deployment's actual set at request time.
       "Workstation's own output factory — deterministic in-house renders via /export?format=. The live "
       "set depends on which optional renderers this deployment has installed, so it is read from "
       "/api/v1/deliverables/output-formats rather than listed here; catalogue targets are named there "
       "too and are never faked.",
       ["multi-format output", "document", "presentation", "spreadsheet", "self-playing video (HTML)"],
       {"deliverable_id": "str", "format": "str"}, "/api/v1/deliverables/output-formats",
       ["synthesis", "delivery", "commercialisation", "forge"], methods=("GET",),
       needs=[_need_module("agentic_core.api.deliverables", "output_formats", "the handler reads the live format list from it"),
              _need_package("fpdf", "PDF is among the live formats only when it is installed"),
              _need_package("docx", "Word is among the live formats only when it is installed"),
              _need_package("pptx", "PowerPoint is among the live formats only when it is installed"),
              _need_package("openpyxl", "Excel is among the live formats only when it is installed")]),

    # Workstation's OWN multi-instance federation mesh — surfaced into the fabric so VSBs can
    # federate (peer discovery, reputation-weighted BFT consensus, health) (agentic_core.mesh).
    _R("federation_mesh", "Federation Mesh", "federation", "mesh",
       #  W3300 (AP-01) - treaty negotiation is not built (agentic_core/mesh/negotiation and treaty are empty)
       "Workstation's own federation mesh, single instance (federation simulated): peer discovery (simulated "
       "peers, honestly flagged), reputation-weighted BFT consensus (2/3+1) and health/heartbeat. Treaty "
       "negotiation, the ledger, the aggregator and federation are not built (their packages are empty); the "
       "status read says which.",
       ["peer discovery", "BFT consensus", "reputation/health"],
       {}, "/api/v1/mesh/status", ["governance", "delivery", "evolution"],
       biomimetic=True, methods=("GET",),
       needs=[_need_module("agentic_core.api.mesh", "mesh_status", "the handler reads the mesh posture through it")]),

    # Workstation's OWN mega-project synthesis — redone honestly on the native fabric (the original
    # returned fabricated figures); surfaced so the swarm/delivery can produce planning
    # documents for large concepts (agentic_core.mega_project).
    _R("mega_project", "Mega-Project Synthesiser", "process_intelligence", "synthesiser",
       "Planning documents for a large-scale concept (business plan · market · feasibility · "
       "capital plan · roadmap · risks), produced on the native fabric, for the person planning it: "
       "no invented figure and no valuation, and never for investors.",
       ["business plan", "feasibility", "capital plan", "roadmap", "risk"],
       {"concept": "str", "domain": "str"}, "/api/v1/mega-project/synthesise",
       ["synthesis", "commercialisation", "delivery", "forge"],
       needs=[_need_module("agentic_core.api.mega_project", "synthesise", "the handler calls it"),
              _need_completion("one completion writes the deliverables")]),

    # Workstation's OWN adaptive resource optimiser — surfaced so the swarm/delivery can verify,
    # schedule, assemble and allocate resources (agentic_core.optimizer). Single-node simulated capacity.
    _R("resource_optimizer", "Adaptive Resource Optimiser", "digital_resource", "optimizer",
       "Verify a resource request (RAL) → cost-aware schedule → assemble a dynamic pool → "
       "tiered-fair allocate. Real engine logic; capacity is a simulated single-node baseline.",
       ["resource verification", "scheduling", "dynamic assembly", "tiered allocation"],
       {"domain": "str", "requirements": "dict", "tier": "str"}, "/api/v1/optimizer/allocate",
       ["delivery", "forge", "governance", "evolution"],
       needs=[_need_module("agentic_core.api.optimizer", "allocate", "the handler calls it"),
              _need_module("agentic_core.optimizer.engine", "AdaptiveResourceOptimizer", "the allocation builds the engine from it")]),

    # Workstation's OWN collective-intelligence truth consensus — surfaced so the swarm/mesh can
    # agree on ground truth (agentic_core.collective). Operates only on submitted claims.
    _R("truth_consensus", "Collective Truth Consensus", "process_intelligence", "consensus",
       "Reputation-weighted confidence aggregation over a set of claims — accepts a claim when the "
       "weighted consensus clears the threshold. For cross-swarm / cross-VSB agreement on ground truth.",
       ["consensus", "reputation weighting", "calibration"],
       {"claims": "list[{claim,confidence,reputation}]", "threshold": "float"},
       "/api/v1/collective/consensus", ["governance", "evolution", "delivery"], biomimetic=True,
       needs=[_need_module("agentic_core.api.collective", "consensus", "the handler calls it"),
              _need_config("claims", "with no claims configured the handler runs nothing and the resource "
                                     "contributes a prompt stage only")]),
]

# ── THE DOMAIN FORMS (OWNER RULINGS 2026-10-12) ──────────────────────────────────────────────────────────────
#  Each form on a domain page is a registered resource, and the autonomous runner may call it - THROUGH THE
#  FORM'S OWN ROUTE HANDLER, with the form's own request model. There is no second path: whatever the handler
#  refuses, withholds or gates for a person it refuses, withholds or gates for a composition.
#  `material` names the fields that are a PERSON'S OWN (a document, a piece of work, observations): a stage may
#  carry them only from the parameters the person gave the run. Nothing here composes one.
#  W1186 - `result_key` names the field of a form's answer its page shows (the page's resultKey): a composition's
#  output for the form is that text, and test_w1186 holds the two equal.
_FORMS: List[Dict[str, Any]] = [
    {
        "id": "form_law_analyse",
        "name": "Legal document analysis",
        "domain": "law",
        "module": "agentic_core.api.law",
        "handler": "analyse_document",
        "model": "AnalyseRequest",
        "endpoint": "/api/v1/law/analyse",
        "result_key": "analysis",
        "fields": {
            "document_text": "str",
            "document_type": "str (default 'contract')",
            "jurisdiction": "str (default 'England & Wales')",
            "analysis_focus": "str (default 'general')",
            "realm": "str (default '')"
        },
        "required": [
            "document_text"
        ],
        "material": [
            "document_text"
        ]
    },
    {
        "id": "form_law_research",
        "name": "Legal research outline",
        "domain": "law",
        "module": "agentic_core.api.law",
        "handler": "legal_research",
        "model": "ResearchRequest",
        "endpoint": "/api/v1/law/research",
        "result_key": "analysis",
        "fields": {
            "question": "str",
            "jurisdiction": "str (default 'England & Wales')",
            "area_of_law": "str (default 'general')",
            "context": "str (default '')",
            "realm": "str (default '')"
        },
        "required": [
            "question"
        ],
        "material": [
            "question",
            "context"
        ]
    },
    {
        "id": "form_law_generate",
        "name": "Legal document draft",
        "domain": "law",
        "module": "agentic_core.api.law",
        "handler": "generate_document",
        "model": "GenerateRequest",
        "endpoint": "/api/v1/law/generate",
        "result_key": "document",
        "fields": {
            "template_id": "str",
            "parties": "dict (default {})",
            "custom_instructions": "str (default '')",
            "jurisdiction": "str (default 'England & Wales')",
            "realm": "str (default '')"
        },
        "required": [
            "template_id"
        ],
        "material": []
    },
    {
        "id": "form_edu_curriculum",
        "name": "Curriculum outline",
        "domain": "education",
        "module": "agentic_core.api.education",
        "handler": "design_curriculum",
        "model": "CurriculumRequest",
        "endpoint": "/api/v1/education/curriculum",
        "result_key": "curriculum",
        "fields": {
            "subject": "str",
            "level": "str",
            "duration_weeks": "int (default 12)",
            "framework": "str (default 'bloom')",
            "learning_objectives_count": "int (default 6)",
            "realm": "str (default '')"
        },
        "required": [
            "subject",
            "level"
        ],
        "material": []
    },
    {
        "id": "form_edu_lesson_plan",
        "name": "Lesson plan",
        "domain": "education",
        "module": "agentic_core.api.education",
        "handler": "generate_lesson_plan",
        "model": "LessonPlanRequest",
        "endpoint": "/api/v1/education/lesson-plan",
        "result_key": "lesson_plan",
        "fields": {
            "subject": "str",
            "topic": "str",
            "level": "str",
            "duration_minutes": "int (default 60)",
            "class_size": "int (default 30)",
            "special_needs": "str (default '')",
            "prior_knowledge": "str (default '')",
            "realm": "str (default '')"
        },
        "required": [
            "subject",
            "topic",
            "level"
        ],
        "material": [
            "special_needs",
            "prior_knowledge"
        ]
    },
    {
        "id": "form_edu_feedback",
        "name": "Feedback on a piece of work",
        "domain": "education",
        "module": "agentic_core.api.education",
        "handler": "marking_feedback",
        "model": "FeedbackRequest",
        "endpoint": "/api/v1/education/feedback",
        "result_key": "feedback",
        "fields": {
            "student_work": "str",
            "task": "str (default '')",
            "level": "str (default '')",
            "rubric": "str (default '')",
            "subject": "str (default 'general')",
            "tone": "str (default 'constructive')",
            "realm": "str (default '')"
        },
        "required": [
            "student_work"
        ],
        "material": [
            "student_work"
        ]
    },
    {
        "id": "form_edu_assessment",
        "name": "Assessment",
        "domain": "education",
        "module": "agentic_core.api.education",
        "handler": "create_assessment",
        "model": "AssessmentRequest",
        "endpoint": "/api/v1/education/assessment",
        "result_key": "assessment",
        "fields": {
            "subject": "str",
            "topic": "str",
            "level": "str",
            "assessment_type": "str (default 'quiz')",
            "learning_objectives": "list (default [])",
            "realm": "str (default '')"
        },
        "required": [
            "subject",
            "topic",
            "level"
        ],
        "material": []
    },
    {
        "id": "form_care_plan",
        "name": "Care plan organiser",
        "domain": "care",
        "module": "agentic_core.api.care",
        "handler": "generate_care_plan",
        "model": "CarePlanRequest",
        "endpoint": "/api/v1/care/care-plan",
        "result_key": "care_plan",
        "fields": {
            "patient_profile": "dict (default {})",
            "care_needs": "list (default [])",
            "setting": "str (default 'community')",
            "duration_weeks": "int (default 4)",
            "care_model": "str (default 'person_centred')",
            "realm": "str (default '')"
        },
        "required": [],
        "material": [
            "patient_profile"
        ]
    },
    {
        "id": "form_care_risk_assess",
        "name": "Risk assessment",
        "domain": "care",
        "module": "agentic_core.api.care",
        "handler": "risk_assessment",
        "model": "RiskAssessRequest",
        "endpoint": "/api/v1/care/risk-assess",
        "result_key": "assessment",
        "fields": {
            "tool": "str (default 'news2')",
            "patient_data": "dict (default {})",
            "clinical_context": "str (default '')",
            "realm": "str (default '')"
        },
        "required": [],
        "material": [
            "patient_data",
            "clinical_context"
        ]
    },
    {
        "id": "form_care_safeguarding",
        "name": "Safeguarding process guidance",
        "domain": "care",
        "module": "agentic_core.api.care",
        "handler": "safeguarding_triage",
        "model": "SafeguardingRequest",
        "endpoint": "/api/v1/care/safeguarding",
        "result_key": "guidance",
        "fields": {
            "concern": "str",
            "setting": "str (default 'community')",
            "person_context": "str (default '')",
            "jurisdiction": "str (default 'England (Care Act 2014)')",
            "realm": "str (default '')",
            "concern_about": "str ('an adult' or 'a child or young person'; asked of the person, never assumed)"
        },
        "required": [
            "concern",
            "concern_about"
        ],
        "material": [
            "concern",
            "person_context"
        ]
    },
    {
        "id": "form_care_handover",
        "name": "Handover",
        "domain": "care",
        "module": "agentic_core.api.care",
        "handler": "generate_handover",
        "model": "HandoverRequest",
        "endpoint": "/api/v1/care/handover",
        "result_key": "handover",
        "fields": {
            "patient_summary": "str",
            "current_situation": "str",
            "background": "str (default '')",
            "assessment": "str (default '')",
            "recommendation": "str (default '')",
            "handover_type": "str (default 'sbar')",
            "realm": "str (default '')"
        },
        "required": [
            "patient_summary",
            "current_situation"
        ],
        "material": [
            "patient_summary",
            "background"
        ]
    },
    {
        "id": "form_sci_synthesise",
        "name": "Research synthesis outline",
        "domain": "science",
        "module": "agentic_core.api.science",
        "handler": "synthesise_research",
        "model": "SynthesiseRequest",
        "endpoint": "/api/v1/science/synthesise",
        "result_key": "report",
        "fields": {
            "research_question": "str",
            "domain": "str (default 'general')",
            "methodology": "str (default 'systematic_review')",
            "depth": "str (default 'standard')",
            "realm": "str (default '')"
        },
        "required": [
            "research_question"
        ],
        "material": []
    },
    {
        "id": "form_sci_hypothesis",
        "name": "Hypotheses",
        "domain": "science",
        "module": "agentic_core.api.science",
        "handler": "generate_hypotheses",
        "model": "HypothesisRequest",
        "endpoint": "/api/v1/science/hypothesis",
        "result_key": "hypotheses_text",
        "fields": {
            "research_question": "str",
            "domain": "str (default 'general')",
            "background_context": "str (default '')",
            "num_hypotheses": "int (default 3)",
            "realm": "str (default '')"
        },
        "required": [
            "research_question"
        ],
        "material": [
            "background_context"
        ]
    },
    {
        "id": "form_sci_experiment",
        "name": "Experiment design",
        "domain": "science",
        "module": "agentic_core.api.science",
        "handler": "experiment_design",
        "model": "ExperimentDesignRequest",
        "endpoint": "/api/v1/science/experiment-design",
        "result_key": "design",
        "fields": {
            "hypothesis": "str",
            "domain": "str (default 'general')",
            "methodology": "str (default 'experimental')",
            "constraints": "str (default '')",
            "sample_size_hint": "str (default '')",
            "realm": "str (default '')"
        },
        "required": [
            "hypothesis"
        ],
        "material": []
    },
    {
        "id": "form_sci_literature",
        "name": "Literature review outline",
        "domain": "science",
        "module": "agentic_core.api.science",
        "handler": "literature_review_outline",
        "model": "LiteratureRequest",
        "endpoint": "/api/v1/science/literature",
        "result_key": "outline",
        "fields": {
            "research_question": "str",
            "domain": "str (default 'general')",
            "scope_years": "int (default 10)",
            "include_grey_literature": "bool (default False)",
            "realm": "str (default '')"
        },
        "required": [
            "research_question"
        ],
        "material": []
    },
    {
        "id": "form_emp_cv",
        "name": "CV",
        "domain": "employment",
        "module": "agentic_core.api.employment",
        "handler": "tailor_cv",
        "model": "CVRequest",
        "endpoint": "/api/v1/employment/cv",
        "result_key": "cv",
        "fields": {
            "target_role": "str",
            "experience": "str",
            "skills": "List (default [])",
            "seniority": "str (default 'mid')",
            "realm": "str (default '')"
        },
        "required": [
            "target_role",
            "experience"
        ],
        "material": [
            "experience"
        ]
    },
    {
        "id": "form_emp_cover_letter",
        "name": "Cover letter",
        "domain": "employment",
        "module": "agentic_core.api.employment",
        "handler": "cover_letter",
        "model": "CoverLetterRequest",
        "endpoint": "/api/v1/employment/cover-letter",
        "result_key": "cover_letter",
        "fields": {
            "target_role": "str",
            "company": "str (default '')",
            "highlights": "str (default '')",
            "tone": "str (default 'professional')",
            "realm": "str (default '')"
        },
        "required": [
            "target_role"
        ],
        "material": []
    },
    {
        "id": "form_emp_interview",
        "name": "Interview preparation",
        "domain": "employment",
        "module": "agentic_core.api.employment",
        "handler": "interview_prep",
        "model": "InterviewPrepRequest",
        "endpoint": "/api/v1/employment/interview-prep",
        "result_key": "prep",
        "fields": {
            "target_role": "str",
            "seniority": "str (default 'mid')",
            "competencies": "List (default [])",
            "realm": "str (default '')"
        },
        "required": [
            "target_role"
        ],
        "material": []
    },
    {
        "id": "form_emp_career_path",
        "name": "Career path",
        "domain": "employment",
        "module": "agentic_core.api.employment",
        "handler": "career_path",
        "model": "CareerPathRequest",
        "endpoint": "/api/v1/employment/career-path",
        "result_key": "roadmap",
        "fields": {
            "current_role": "str",
            "target_role": "str",
            "experience_years": "int (default 3)",
            "constraints": "str (default '')",
            "realm": "str (default '')"
        },
        "required": [
            "current_role",
            "target_role"
        ],
        "material": []
    },
    {
        "id": "form_emp_salary",
        "name": "Salary negotiation",
        "domain": "employment",
        "module": "agentic_core.api.employment",
        "handler": "salary_negotiation",
        "model": "SalaryNegotiationRequest",
        "endpoint": "/api/v1/employment/salary-negotiation",
        "result_key": "plan",
        "fields": {
            "target_role": "str",
            "location": "str (default '')",
            "seniority": "str (default 'mid')",
            "experience_years": "int (default 3)",
            "current_salary": "str (default '')",
            "offered_salary": "str (default '')",
            "leverage": "str (default '')",
            "realm": "str (default '')"
        },
        "required": [
            "target_role"
        ],
        "material": []
    },
    {
        "id": "form_emp_application",
        "name": "Application support",
        "domain": "employment",
        "module": "agentic_core.api.employment",
        "handler": "application_support",
        "model": "ApplicationRequest",
        "endpoint": "/api/v1/employment/application",
        "result_key": "statement",
        "fields": {
            "target_role": "str",
            "person_spec": "str (default '')",
            "experience": "str (default '')",
            "questions": "List (default [])",
            "word_limit": "int (default 0)",
            "organisation": "str (default '')",
            "realm": "str (default '')"
        },
        "required": [
            "target_role"
        ],
        "material": [
            "experience"
        ]
    },
    {
        "id": "form_rel_fiqh_research",
        "name": "Jurisprudence research",
        "domain": "religion",
        "module": "agentic_core.api.religion",
        "handler": "fatwa_research",
        "model": "FatwaResearchRequest",
        "endpoint": "/api/v1/religion/fatwa-research",
        "result_key": "research",
        "fields": {
            "question": "str",
            "madhab": "str (default 'hanafi')",
            "context": "str (default '')",
            "language": "str (default 'english')",
            "realm": "str (default '')"
        },
        "required": [
            "question"
        ],
        "material": [
            "question",
            "context"
        ]
    },
    {
        "id": "form_rel_hadith",
        "name": "Hadith study",
        "domain": "religion",
        "module": "agentic_core.api.religion",
        "handler": "hadith_study",
        "model": "HadithStudyRequest",
        "endpoint": "/api/v1/religion/hadith-study",
        "result_key": "study",
        "fields": {
            "hadith": "str",
            "focus": "str (default 'authentication')",
            "madhab": "str (default '')",
            "realm": "str (default '')"
        },
        "required": [
            "hadith"
        ],
        "material": []
    },
    {
        "id": "form_rel_halal",
        "name": "Halal pre-assessment",
        "domain": "religion",
        "module": "agentic_core.api.religion",
        "handler": "halal_pre_assessment",
        "model": "HalalReviewRequest",
        "endpoint": "/api/v1/religion/halal-review",
        "result_key": "assessment",
        "fields": {
            "product_name": "str",
            "product_description": "str",
            "ingredients": "list (default [])",
            "manufacturing_process": "str (default '')",
            "target_markets": "list (default [])",
            "realm": "str (default '')"
        },
        "required": [
            "product_name",
            "product_description"
        ],
        "material": [
            "product_description"
        ]
    },
    {
        "id": "form_rel_tafsir",
        "name": "A passage of the Qur'an by its numbers, with no commentary written",
        "domain": "religion",
        "module": "agentic_core.api.religion",
        "handler": "quran_tafsir",
        "model": "QuranTafsirRequest",
        "endpoint": "/api/v1/religion/quran-tafsir",
        "result_key": "tafsir",
        "fields": {
            "surah": "int",
            "ayah_start": "int",
            "ayah_end": "int (default 0)",
            "tafsir_approach": "str (default 'classical')",
            "realm": "str (default '')"
        },
        "required": [
            "surah",
            "ayah_start"
        ],
        "material": []
    }
]
_FORM_BY_ID = {f["id"]: f for f in _FORMS}
_REGISTRY.extend(
    _R(f["id"], f["name"], "domain_form", "form",
       f"The {f['domain']} form at {f['endpoint']}, called through its own handler.",
       [f["name"].lower(), f"{f['domain']} form"], dict(f["fields"]), f["endpoint"], ["domain_working", "composition"],
       needs=[_need_module(f["module"], f["handler"], "the form's own route handler - a composition calls the same "
                                                      "function the form's page does"),
              _need_completion("one completion composes the answer; on the floor it is a frame over the request, "
                               "and the answer says so")])
    for f in _FORMS)


#  W1186 - WHAT SERVED A DOMAIN FORM, AS THE FORM'S OWN PROVENANCE SAYS IT. A form answers through
#  ai_text, whose provenance names ONE server as a string, says whether it was external, states its own evidence
#  level (W698), carries the answer's tier of review (W688) and, when the floor served it, the floor's note of
#  what it did not do (W627). _intel_served reads the engines' shape, a count map with its call counts. Read as
#  one, the string raised ('str' object has no attribute 'keys'), so a composition reported every form that
#  answered as failed, its output lost.
_FORM_EVIDENCE_KEYS = ("evidence_level", "evidence_level_number", "evidence_basis")
#  the provenance's own word for an answer no call served (the Law route's routed answers, the child concern)
_FORM_NO_SERVER = "none"
_FORM_NO_LEVEL_STATED = {
    "evidence_level": None, "evidence_level_number": None,
    "evidence_basis": ("NOT STATED: the form's answer names what served it and states no evidence level, so none "
                       "is said here")}


def _form_evidence(prov: Dict[str, Any], served: Optional[str]) -> Dict[str, Any]:
    """W1186 - the evidence level a form's row says: the provenance's own statement. When it states none, the
    refusal gate's for an answer the gate gave, the no-reply statement for one nothing served (no server named,
    or the provenance's own word for none), and for a named server that states none, that none is stated -
    never a level assumed."""
    if all(k in prov for k in _FORM_EVIDENCE_KEYS):
        return {k: prov[k] for k in _FORM_EVIDENCE_KEYS}
    if served == _REFUSAL_GATE:
        return _reply_evidence(_REFUSAL_GATE)
    if served is None or served == _FORM_NO_SERVER:
        return _no_reply_evidence()
    return dict(_FORM_NO_LEVEL_STATED)


#  W1730 (FU-1826, P3.32) - WHAT A FORM ROW LEAVES OUT OF THE ANSWER'S PROVENANCE, said on the row. The row carries
#  what served the answer (served_by, is_external, the evidence), its tier (review), the floor's note and how much
#  material was read; each field below is left out, by name, and the form's own page shows it (reasons per field in
#  W1730's notes: a run row is a summary kept in a capped history, and these are the form's own detail)
_FORM_LEFT_OUT_FIELDS = ("quality_assurance", "served_identity", "language_requested", "language_delivered",
                         "language_basis", "profile_applied", "profile_state", "profile_basis", "model_tokens",
                         "context_material")
_FORM_LEFT_OUT = ("This row leaves out the rest of the answer's provenance: the form's own quality assurance "
                  "(quality_assurance), the model and build that served it (served_identity), the language verdict "
                  "(language_requested, language_delivered, language_basis), the profile verdict (profile_applied, "
                  "profile_state, profile_basis), the model's token count (model_tokens) and the context material's "
                  "figure (context_material). The form's own page shows them.")


def _form_served(prov: Any, out: Any = None) -> Dict[str, Any]:
    """W1186 - the row's statement of what served a form. served_by is the provenance's own string ("none" when
    it says no call served it), or None when it names nothing; is_external is the provenance's; the evidence is
    _form_evidence's; no count is said, since the provenance states none. An engines' count map, should a form's
    provenance carry one, is read by the engines' own reader. The tier and the floor's note ride the row when the
    answer carries them: the floor's note is the answer's own (`out`, the note its page shows) before its
    provenance's, as DomainTool reads them."""
    prov = prov if isinstance(prov, dict) else {}
    out = out if isinstance(out, dict) else {}
    carried = {"review": prov.get("review"), "floor_note": out.get("floor_note") or prov.get("floor_note"),
               "provenance_left_out": _FORM_LEFT_OUT}                          # W1730 (FU-1826)
    sb = prov.get("served_by")
    if isinstance(sb, dict):
        return {**_intel_served(prov), **carried}
    served = sb if isinstance(sb, str) and sb else None
    return {**_form_evidence(prov, served), "served_by": served, "is_external": prov.get("is_external"), **carried}


async def _run_form(form: Dict[str, Any], cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Call a form's own handler with its own request model. A refusal is returned AS a refusal - the form's own,
    and (W1186) the platform's constitutional gate's. W1186 - an answer says what served it from its own
    provenance (_form_served), never from the engines' reader."""
    import importlib
    from fastapi import HTTPException as _HE
    from pydantic import ValidationError as _VE
    mod = importlib.import_module(form["module"])
    model, handler = getattr(mod, form["model"]), getattr(mod, form["handler"])
    given = {k: v for k, v in (cfg or {}).items() if k in form["fields"]}
    missing = [k for k in form["required"] if given.get(k) in (None, "")]
    if missing:
        return {"resource": form["id"], "ran": form["endpoint"], "refused": True, "status": 422,
                "detail": ("NOT RUN: this form needs " + ", ".join(missing) + " from the person who started the run"
                           + (" - " + ", ".join(m for m in missing if m in form["material"]) + " is a person's own material, "
                              "and a composition does not write one" if any(m in form["material"] for m in missing) else "")
                           + "."),
                "output": None}
    try:
        req = model(**given)
    except _VE as e:
        return {"resource": form["id"], "ran": form["endpoint"], "refused": True, "status": 422,
                "detail": "NOT RUN: the form's own request model refused these parameters: " + str(e)[:300], "output": None}
    try:
        out = await handler(req)
    except _HE as e:
        return {"resource": form["id"], "ran": form["endpoint"], "refused": True, "status": e.status_code,
                "detail": e.detail if isinstance(e.detail, str) else json.dumps(e.detail)[:400], "output": None}
    out = out if isinstance(out, dict) else {}
    prov = out.get("ai_provenance") or {}
    #  W1186 - THE OUTPUT IS THE FORM'S OWN TEXT: the field its page shows. The first long string of the answer was
    #  taken, and for four forms it was another field (a framework's basis, a score's summary, the floor's note, a
    #  source's name)
    text = out.get(form["result_key"])
    text = text if isinstance(text, str) else ""
    served = _form_served(prov, out)
    #  W1186 (its review) - A REFUSAL BY THE PLATFORM'S CONSTITUTIONAL GATE IS RETURNED AS A REFUSAL. The gate's
    #  faith-ruling screen reads each form's own words, and its refusal comes back as the form's text. It is
    #  recognised as religion._scholar_gated recognises it, by what the gate itself writes: nothing is offered as
    #  the form's output, the gate's text is the reason, and the row keeps what served it and the gate's evidence
    #  G184 (W3543) - and the study notes form's own: no AI writes commentary on a verse, so it hands a composition nothing
    if prov.get("served_by") == _REFUSAL_GATE or text.startswith("[CONSTITUTIONAL REFUSAL]") or out.get("refused") is True:
        return {"resource": form["id"], "ran": form["endpoint"], "refused": True, "detail": text,
                "output": None, **served}
    return {"resource": form["id"], "ran": form["endpoint"], "refused": False,
            "withheld": list(out.get("sections_withheld") or []),
            "review_note": out.get("review_note"), "disclaimer": out.get("disclaimer"),
            **served, "material": prov.get("material"), "output": (text or "")[:600]}


_BY_ID = {r["id"]: r for r in _REGISTRY}

#  W2901 (MCP-A01, P14.1; the integrated MCP design of 6 Dec 2026, section 3b) - WHAT EACH CONTRACT CARRIES BESIDE WHAT
#  IS DERIVED. One row for every registration (all 67): its contract_version, pinned by hand and keyed to the schema
#  digest (instrument_cell.schema_digest): a change to inputs, required, yields or persists needs a new version here,
#  and scripts/fabric_contracts.py --check refuses the same version over a changed digest; its data_class; and its
#  trust_class (platform, reference or outside: every registration here is the platform's own).
#  THE RULE FOR data_class (the critique, section 5): set only from the handler's declared stores and, for a form, its
#  domain (data_class.KEPT_IN_DOMAINS names the class a kept domain's material is; any other form carries what a
#  person typed into it, person_entered). Anything else is "not_declared": no registration below declares by class
#  the stores its handler reads or writes, so none is guessed. A reviewer reads each row against that rule.
#  G20 (FU-2689, P12.1 clause 1) - THE 42 ROWS THAT WERE "not_declared" ARE DECLARED, each from what its handler
#  reads, writes or sends (resource_fabric's composition handler and the route it names), with that sentence in
#  _CLASS_BASIS2689 below. Where the material cannot be told apart, the stricter class is declared, never a laxer one
#  (compliance: religious_content). A form's class is still its domain's; a call declares its class again at run time
#  by the one rule (data_class.domain_class and the religious-content screen), so a kept domain's material is kept.
#  instrument_cell.lab_field_defects refuses a registration whose class is not one of data_class.CLASSES.
_NOT_DECLARED_CLASS = "not_declared"
_CONTRACT: Dict[str, Dict[str, Any]] = {
    "bdp": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "spi": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "apie": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "ddpie": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "cognitive_cascade": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "mjm": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "nexus": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "genesis": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "synthesis_studio": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "reactor": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "factory": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "incubator": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "petri_dish": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "experimentation": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "studio": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "generator": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "digital_twin": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "gaas_v5": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "sovereign_evolution": {"contract_version": 1, "data_class": "platform_metadata", "trust_class": "platform"},
    "nervous_system": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "immune": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "self_healing": {"contract_version": 1, "data_class": "platform_metadata", "trust_class": "platform"},
    "metabolic": {"contract_version": 1, "data_class": "platform_metadata", "trust_class": "platform"},
    "circadian": {"contract_version": 1, "data_class": "platform_metadata", "trust_class": "platform"},
    "genome": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "vsb_spawn": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "genesis_establish": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "vsb_org_swarm": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "change_control": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "capital_fund": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "products_catalogue": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "build_to_order": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "compliance": {"contract_version": 1, "data_class": "religious_content", "trust_class": "platform"},
    "native_orchestrator": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "native_ensemble": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "native_swarm": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "sandbox": {"contract_version": 1, "data_class": "repository_text", "trust_class": "platform"},
    "omnimedia": {"contract_version": 1, "data_class": "platform_metadata", "trust_class": "platform"},
    "federation_mesh": {"contract_version": 1, "data_class": "platform_metadata", "trust_class": "platform"},
    "mega_project": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "resource_optimizer": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "truth_consensus": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    #  G86 - what each protocol job carries: a peer's material (barred), and an ACP turn's repository text only
    "protocol_a2a_task": {"contract_version": 1, "data_class": "peer_material", "trust_class": "platform"},
    "protocol_agui_run": {"contract_version": 1, "data_class": "peer_material", "trust_class": "platform"},
    "protocol_acp_turn": {"contract_version": 1, "data_class": "repository_text", "trust_class": "platform"},
    #  G16 (BM-04) - a customer's imported records: customer_import (barred: never sent to any model)
    "migration_reader_delimited": {"contract_version": 1, "data_class": "customer_import", "trust_class": "platform"},
    "migration_reader_xlsx": {"contract_version": 1, "data_class": "customer_import", "trust_class": "platform"},
    "migration_reader_json": {"contract_version": 1, "data_class": "customer_import", "trust_class": "platform"},
    "migration_reader_xml": {"contract_version": 1, "data_class": "customer_import", "trust_class": "platform"},
    "migration_reader_email": {"contract_version": 1, "data_class": "customer_import", "trust_class": "platform"},
    "migration_reader_calendar": {"contract_version": 1, "data_class": "customer_import", "trust_class": "platform"},
    "migration_reader_pdf": {"contract_version": 1, "data_class": "customer_import", "trust_class": "platform"},
    "migration_reader_docx": {"contract_version": 1, "data_class": "customer_import", "trust_class": "platform"},
    "migration_reader_zip": {"contract_version": 1, "data_class": "customer_import", "trust_class": "platform"},
    #  G24 (BM-14, W3115 in part) - the SQLite source: a customer's imported records too
    "migration_reader_sqlite": {"contract_version": 1, "data_class": "customer_import", "trust_class": "platform"},
    #  G40 (W2327, W3014) - the Science engines and the engine packs: the composer's own question, data and cases
    "science_enquiry": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "science_verify": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "science_review": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "science_statistics": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "science_modelling": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "science_engine_discrete_event": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "science_engine_optimisation": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
    "science_engine_symbolic": {"contract_version": 1, "data_class": "person_entered", "trust_class": "platform"},
}

_CLASS_BASIS2689: Dict[str, str] = {
    "bdp": "the handler sends the person's challenge (or the run's objective) to the engine's stages",
    "spi": "the handler sends the person's challenge (or the run's objective) to the engine's stages",
    "apie": "the handler sends the person's topic (or the run's objective) to the engine's stages",
    "ddpie": "the handler sends the person's system description (or the run's objective) to the engine's stages",
    "cognitive_cascade": "the handler sends the person's problem (the run's objective) through the lenses",
    "mjm": "the handler judges the person's problem (the run's objective) with the context supplied",
    "nexus": "the handler chains the engines over the person's challenge (or the run's objective)",
    "genesis": "the journey reads the person's problem and saves its record of the person's venture",
    "synthesis_studio": "the laboratory cascade composes from the person's brief (the run's objective)",
    "reactor": "the composite runs over the person's subject (or the run's objective)",
    "factory": "the factory produces from the person's brief (or the run's objective)",
    "incubator": "the incubator evolves the person's base prompt (or the run's objective)",
    "petri_dish": "the culture is of the person's specimen (or the run's objective)",
    "experimentation": "the scenarios are the person's (or are made from the run's objective)",
    "studio": 'the series and title charted are the ones the person supplied',
    "generator": "the artefact is generated from the person's spec (or the run's objective)",
    "digital_twin": "the scenario narrative is written from the person's system and scenario",
    "gaas_v5": "the gate reads the run's objective as its payload and proposed output",
    "sovereign_evolution": "composed, it reads the office's status only: counts, its last cycle's time and its fixed functions; no person's words",
    "nervous_system": "it fires a signal carrying the run's objective (its first 120 characters)",
    "immune": ("it reads the immune system's counts and its hot endpoint, whose label can carry what a person named "
               "(a non-conformance's entity id as typed: qms.<id>) or a local model's name: the stricter class "
               "(review 1 of G20), never platform_metadata"),
    "self_healing": "it reads the breakers' states, the overall health and the thresholds: no person's words",
    "metabolic": 'it reads the simulated energy figure, the mode and the composite health',
    "circadian": 'it reads the circadian phase',
    "genome": "it encodes and saves a genome from the run's objective (the person's words)",
    "vsb_spawn": "it spawns an entity from the person's challenge and domain",
    "genesis_establish": "it establishes an entity from the person's problem, concept and plan",
    "vsb_org_swarm": "the organisation cascade runs over the person's mission and files the entity's records",
    "change_control": "it classifies the run's objective (the person's words) as a change",
    "capital_fund": "it reads the composer's own portfolio (their allocations) beside the fund's totals",
    "products_catalogue": "it matches the run's objective (the person's words) against the catalogue",
    "build_to_order": "it builds a blueprint named from the person's entity name (or the run's objective)",
    "compliance": "its federated check always runs the Sharia and Halal frameworks over the person's subject: the stricter class, religious content, is declared, since the material cannot be told apart",
    "native_orchestrator": "the completion is of the person's prompt (or the run's objective); the call declares the class again by the one rule at run time",
    "native_ensemble": "every member completes the person's prompt",
    "native_swarm": "the stages complete the person's context and the design's instructions",
    "sandbox": "the loop's sandbox copies the tracked tree at a commit and applies a candidate to it",
    "protocol_a2a_task": "the task's message is what an outside peer sent",
    "protocol_agui_run": "the run's newest user message is what an outside peer sent",
    "protocol_acp_turn": "the prompt is about the repository's copy, and its class must be repository_text",
    "omnimedia": 'it reads the output formats this deployment can render',
    "federation_mesh": "it reads the mesh's status: operational, consensus and health",
    "mega_project": "the deliverables are synthesised from the person's concept (or the run's objective)",
    "resource_optimizer": 'it allocates against the requirements the person supplied',
    "truth_consensus": 'the consensus is over the claims the person supplied',
}

#  G40 (W2327, W3014) - the Science registrations' data class, each read from what its branch sends or keeps
_CLASS_BASIS_SCIENCE: Dict[str, str] = {
    "science_enquiry": "the enquiry searches for the person's question (the run's objective) and keeps it in their store",
    "science_verify": "it verifies the reference the person supplied",
    "science_review": "a review's protocol and decisions are the person's",
    "science_statistics": "the method runs on the data the person entered",
    "science_modelling": "the model and its parameters are the ones the person declared",
    "science_engine_discrete_event": "a named case of the platform's table, run for the person composing, kept in their store",
    "science_engine_optimisation": "a named case of the platform's table, run for the person composing, kept in their store",
    "science_engine_symbolic": "a named case of the platform's table, run for the person composing, kept in their store",
}


def _form_data_class(domain: str) -> str:
    """A form's data class, from its domain alone: the kept class KEPT_IN_DOMAINS names, else person_entered."""
    from agentic_core.ai import data_class as _dc2901
    return _dc2901.KEPT_IN_DOMAINS.get(str(domain).lower(), "person_entered")


_CONTRACT.update({f["id"]: {"contract_version": 1, "data_class": _form_data_class(f["domain"]),
                           "trust_class": "platform"} for f in _FORMS})
#  W2901 - the side-effect class is DERIVED from persists (instrument_cell.SIDE_EFFECT_OF_PERSISTS); a registration
#  whose records are a person's or an entity's own is raised here, with what was read. Raised, never lowered.
_SIDE_EFFECT_RAISED: Dict[str, tuple] = {
    "genesis": ("S3", "the journey saves its own record of the person's venture on every run (_FACILITY_PERSISTS)"),
    "vsb_org_swarm": ("S3", "the org cascade files the tiers' identity and development records of an entity on every "
                            "run (_FACILITY_PERSISTS)"),
    #  G86 - read from each protocol job's own runner, which writes though a composition of it starts nothing
    "protocol_a2a_task": ("S2", "its job writes the task's record and its artifact, which its peer reads"),
    "protocol_agui_run": ("S2", "its job writes the events of the peer's own run, which that peer reads"),
    "protocol_acp_turn": ("S2", "its job lets an agent write in its work folder and records the run"),
    #  G40 (W2327, W3014) - each keeps its record in the composer's own Science store
    "science_enquiry": ("S3", "the enquiry is kept in the composer's own Science store (_FACILITY_PERSISTS)"),
    "science_statistics": ("S3", "the run is kept with its manifest in the composer's own Science store"),
    "science_modelling": ("S3", "the run is kept with its manifest in the composer's own Science store"),
    "science_engine_discrete_event": ("S3", "the run is kept with its manifest in the composer's own Science store"),
    "science_engine_optimisation": ("S3", "the run is kept with its manifest in the composer's own Science store"),
    "science_engine_symbolic": ("S3", "the run is kept with its manifest in the composer's own Science store"),
}


#  W2500 (O01, P12.1; merged round G09) - WHAT A RESOURCE NEEDS TO RUN, HOW REPEATABLE IT IS AND HOW IT IS CHECKED.
#  Every registration carries five fields, set here from what the registry already declares and nothing guessed:
#    hardware      {cpu, gpu: "none" | "optional" | "required", memory_floor_mb, memory_basis}: no registration places
#                  work on a GPU (none is "required"; no NVIDIA resource is registered), and no resource's memory has
#                  been measured on its own, so the floor is null with that basis
#    determinism   "deterministic" | "seeded" | "nondeterministic", with a sentence why, read from its declared needs:
#                  a completion or a model in its needs makes its text vary by what served it
#    licence_ref   a PERMITTED_USE row id, or "not checked": the platform's own engines are not licence rows
#    data_class    the W2901 contract's class (data_class.py's classes, or "not_declared")
#    verification  the Instrument Cell criterion kinds a run of it can be assessed on (instrument_cell.CRITERION_KINDS)
#  instrument_cell.registry_defects refuses a registration without any of them; availability reads `hardware`.
LAB_FIELDS = ("hardware", "determinism", "licence_ref", "data_class", "verification")
GPU_WORDS = ("none", "optional", "required")
DETERMINISM_WORDS = ("deterministic", "seeded", "nondeterministic")
LICENCE_NOT_CHECKED = "not checked"
_MEMORY_NOT_MEASURED = "not measured: no run of this resource has had its own memory measured"
#  every fabric run is recorded with its outcome, what served it, its duration and its calls; a QMS gate is read only
#  where the run's record carries the gate's verdict (a composition run does, a single resource's run does not)
_VERIFIED_ON = ("resource_outcome", "served_by", "duration", "calls")


def _determinism2500(r: Dict[str, Any]) -> Dict[str, str]:
    kinds = {n.get("kind") for n in (r.get("needs") or []) if isinstance(n, dict)}
    if kinds & {"completion", "model"}:
        return {"determinism": "nondeterministic",
                "determinism_why": ("its declared needs name a completion: a served model's text is not fixed for a "
                                    "request, so two runs may differ (the deterministic floor alone repeats)")}
    return {"determinism": "deterministic",
            "determinism_why": ("its declared needs name no completion and no model: it reads, computes or records "
                                "from its inputs, and the same inputs and stores give the same answer")}


def lab_fields(r: Dict[str, Any]) -> Dict[str, Any]:
    """The five W2500 fields of one registration (the guard reads every one)."""
    det = _determinism2500(r)
    return {"hardware": {"cpu": True, "gpu": "none", "memory_floor_mb": None, "memory_basis": _MEMORY_NOT_MEASURED},
            "determinism": det["determinism"], "determinism_why": det["determinism_why"],
            "licence_ref": LICENCE_NOT_CHECKED,
            "data_class": (_CONTRACT.get(r["id"]) or {}).get("data_class") or _NOT_DECLARED_CLASS,
            "verification": list(_VERIFIED_ON)}


for _r2500 in _REGISTRY:
    _r2500.update(lab_fields(_r2500))


def _load_compositions() -> List[Dict[str, Any]]:
    """FOR READING ONLY. Tolerant: a store that cannot be read is shown as empty to a list or a lookup.
    NO WRITER MAY USE THIS (W728): a writer handed [] for a store that failed to read once would write back
    a file holding only its own row. Writers use `_compositions_for_write` inside `_compositions_lock`."""
    if _STORE.exists():
        try:
            return json.loads(_STORE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return []
    return []


def _compositions_lock():
    from agentic_core.config import store_lock
    return store_lock(_STORE)


def _compositions_for_write() -> List[Dict[str, Any]]:
    """The saved compositions, WHOLE, or a 503 - never an empty list for a store that could not be read."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        return read_json_strict(_STORE, list, expect=list)
    except StoreUnavailable as exc:
        raise HTTPException(status_code=503, detail=(
            f"The saved compositions could not be read ({exc}), so nothing was written. The store is left "
            f"exactly as it is.")) from None


def _save_compositions(rows: List[Dict[str, Any]]) -> None:
    from agentic_core.config import atomic_write_json
    _STORE.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(_STORE, rows)


#  W915 (FU-609 part 2) - THE LIFECYCLE IS ON A SAVED COMPOSITION, where W914's census put it: no registered
#  resource keeps anything between calls, and a saved composition is the one fabric object with a life of its own.
#  Its state is DERIVED ON EACH READ and never stored. It comes from the composition's own declared expiry and
#  from the runs of it that the history keeps. A state those cannot settle is "not known", never "provisioned".
#  The clock is this module's own attribute, so a test moves it without moving the process's clock (W900).
_RUN_HISTORY_KEEPS = 100        # composition_runs.json keeps the last 100 runs (the run route writes _cr[-100:])
_lifecycle_clock = time.time


def _utc_stamp(epoch: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def _expiry_epoch(stamp: Any) -> Optional[float]:
    """A stored expiry as epoch seconds, or None when it cannot be read."""
    import calendar
    try:
        return float(calendar.timegm(time.strptime(str(stamp), "%Y-%m-%dT%H:%M:%SZ")))
    except (TypeError, ValueError, OverflowError):
        return None


def _parse_expiry(text: str) -> str:
    """A declared expiry as a UTC stamp in the future, or a 422 that says what to give. Nothing is saved on a 422."""
    from datetime import datetime, timezone
    raw = (text or "").strip()
    try:
        when = datetime.fromisoformat(raw[:-1] + "+00:00" if raw.endswith(("Z", "z")) else raw)
    except ValueError:
        raise HTTPException(status_code=422, detail=(
            f"expires_at {raw!r} cannot be read as a time. Give an ISO-8601 time with its zone, for example "
            f"2026-11-14T08:00:00Z. Nothing was saved.")) from None
    if when.tzinfo is None:
        raise HTTPException(status_code=422, detail=(
            f"expires_at {raw!r} names no time zone, so when it falls cannot be known. Give it with its zone, "
            f"for example {raw}Z for UTC. Nothing was saved."))
    epoch = when.astimezone(timezone.utc).timestamp()
    if epoch <= _lifecycle_clock():
        raise HTTPException(status_code=422, detail=(
            f"expires_at {raw!r} has already passed, so the composition could never run. Give a later time, or "
            f"leave expires_at out for a composition that does not expire. Nothing was saved."))
    return _utc_stamp(epoch)


_LIFECYCLE_BASIS = (
    "Derived on this read and never stored, from the composition's own declared expiry and from the runs of it "
    "that the history keeps. expired: its declared expires_at has passed, and a run of it is refused before "
    "anything runs (renew it with a later expires_at, or retire it). operating: the history keeps at least one run "
    "of it. provisioned: saved, and the history, which covers its whole life, keeps no run of it. A state the "
    "stores cannot settle is 'not known'. A simulation (POST /api/v1/resources/compose/simulate) stores nothing, "
    "so no saved composition is ever 'requested'. Retiring (DELETE) removes the design from the store and keeps "
    "the rows of its runs, so no saved composition reads 'retired'. The beat records an expiry once, on the first "
    "beat after it passes, as the service identity (expiry_recorded); a run is refused at the expiry whether or not "
    "that record has been written yet. A change to the expiry is kept in the composition's own lifecycle_events.")


def _composition_lifecycle(comp: Dict[str, Any], runs: Optional[List[Any]],
                           runs_why: Optional[str]) -> Dict[str, Any]:
    """One saved composition's lifecycle state, derived now. `runs` is the run history as read (None when it
    could not be read as a list), and `runs_why` is the reason it was not read whole."""
    now = _lifecycle_clock()
    declared = comp.get("expires_at")
    exp = _expiry_epoch(declared) if declared else None
    unreadable_expiry = bool(declared) and exp is None
    expired = bool(exp is not None and now >= exp)
    kept: Optional[List[Dict[str, Any]]] = None
    if isinstance(runs, list) and not runs_why:
        kept = [r for r in runs if isinstance(r, dict) and r.get("composition_id") == comp.get("id")
                and not r.get("refused")]
    #  the history keeps the last 100 runs: it covers this composition's whole life only while it has never
    #  filled, or when its oldest kept run is no newer than the composition itself
    _oldest = runs[0].get("created_at") if kept is not None and runs and isinstance(runs[0], dict) else None
    covers_life = kept is not None and (
        len(runs) < _RUN_HISTORY_KEEPS or str(_oldest or "~") <= str(comp.get("created_at") or ""))
    why = None
    if unreadable_expiry:
        state = "not known"
        why = (f"its declared expiry {declared!r} cannot be read, so whether it has passed is not known. A run is "
               f"refused until it is renewed with a readable expires_at.")
    elif expired:
        state = "expired"
    elif kept is None:
        state = "not known"
        why = f"the run history could not be read ({runs_why or 'it does not hold a list'})"
    elif kept:                                         # the history keeps a run of it
        state = "operating"
    elif covers_life:
        state = "provisioned"
    else:
        state = "not known"
        why = (f"the run history keeps the last {_RUN_HISTORY_KEEPS} runs and its oldest is newer than this "
               f"composition, so whether it ran before then cannot be read")
    return {"state": state, "runnable": not (expired or unreadable_expiry),
            "expires_at": declared or None, "expired": None if unreadable_expiry else expired,
            "runs_kept": len(kept) if kept is not None else None,
            "last_run_at": max((str(r.get("created_at") or "") for r in kept), default=None) if kept else None,
            "not_known_because": why, "read_at": _utc_stamp(now), "basis": _LIFECYCLE_BASIS,
            #  W916 (FU-609 part 3) - the beat's record of this expiry, once it has written one
            "expiry_recorded": comp.get("expiry_recorded") if isinstance(comp.get("expiry_recorded"), dict) else None}


def _composition_runs_read() -> tuple:
    """The run history for lifecycle reads: (rows or None, the reason it was not read whole)."""
    from agentic_core.config import read_json_reported
    runs, why = read_json_reported(data_path("composition_runs.json"), [])
    return (runs if isinstance(runs, list) else None), (why if isinstance(runs, list) else
                                                       (why or "the run history does not hold a list"))

#  W1762 (P3.30) - EVERY RUN THAT STARTS LEAVES A ROW. The run route writes a "started" row (under the store's lock,
#  W1734's) before its pipeline runs, and completes that same row in place when the pipeline returns. A run whose
#  process ends before it returns leaves the started row; once the run's own bound has passed (twice each stage's
#  timeout, the owned model's outer bound where it may serve, times its stages and composed resources), every reader
#  says it started and did not finish. No other past row is rewritten.
RUN_STARTED = "started"
RUN_RUNNING = "started: still running"
RUN_NOT_FINISHED = "started, not finished: the process ended before it returned"
RUN_FINISHED = "finished"
RUN_REFUSED = "refused before anything ran"
#  W1762 review 1 - a run that raised or was cancelled while its process went on: its own started row says how it
#  ended, in place, so it is never read as one whose process ended
RUN_ENDED_STATE = "ended"
RUN_ENDED = "started, did not finish: the run raised or was cancelled before it returned, and its process went on"
import asyncio as _aio1762, contextvars as _cv1762, functools as _ft1762   # noqa: E401,E402
_RUN_OPEN1762 = _cv1762.ContextVar("_run_open1762", default=None)   # the run ids this request has started
_LOCAL_OUTER_S = 200.0           # the orchestrator's outer bound on an owned-model stage (W353)


def _run_bound_s(timeout: Any, stages: int, resources: int) -> float:
    import os as _os1762
    per = float(timeout or 0) or 12.0
    if _os1762.getenv("AI_DISABLE_LOCAL", "").lower() not in ("1", "true", "yes"):
        per = max(per, _LOCAL_OUTER_S)
    return round(2 * per * max(1, int(stages) + int(resources)), 3)


def run_state(r: Dict[str, Any], now: Optional[float] = None) -> str:
    """W1762 - a composition run row's state, in words: finished, refused, still running, or started and not finished
    (a started row older than its own bound: its process ended before it returned)."""
    if r.get("refused"):
        return RUN_REFUSED
    if r.get("state") == RUN_ENDED_STATE:          # review 1 - it raised or was cancelled; its process went on
        return RUN_ENDED
    if r.get("state") != RUN_STARTED:
        return RUN_FINISHED
    import calendar as _cal1762
    began = r.get("started_s")                  # the exact start; the stamp below is to the second
    if not isinstance(began, (int, float)) or isinstance(began, bool):
        try:
            began = _cal1762.timegm(time.strptime(str(r.get("started_at")), "%Y-%m-%dT%H:%M:%SZ"))   # a UTC stamp
        except (ValueError, OverflowError):
            return RUN_NOT_FINISHED
    return RUN_NOT_FINISHED if (now or time.time()) - began > float(r.get("bound_s") or 0) else RUN_RUNNING


def _start_run_row(row: Dict[str, Any]) -> Dict[str, Any]:
    """W1762 - write the started row; what was written is said, never assumed."""
    try:
        from agentic_core.config import atomic_write_json, read_json_strict, store_lock
        _st = data_path("composition_runs.json")
        with store_lock(_st):
            runs = read_json_strict(_st, list, expect=list)
            runs.append(row)
            atomic_write_json(_st, runs[-_RUN_HISTORY_KEEPS:])
        _held = _RUN_OPEN1762.get()
        if isinstance(_held, list):
            _held.append(row.get("run_id"))
        return {"persisted": True}
    except Exception as e:                       # noqa: BLE001
        return {"persisted": False, "reason": f"{e.__class__.__name__}: {str(e)[:120]}"}


def _finish_run_row(row: Dict[str, Any]) -> None:
    """W1762 - complete this run's own started row in place (its started_at kept); append when the history no longer
    holds it (the cap dropped it, or it was never written). Raises as the write it replaces did."""
    from agentic_core import config as _cfg, made_files
    from agentic_core.config import atomic_write_json, store_lock
    _st = data_path("composition_runs.json")
    with store_lock(_st):
        made_files.refuse_ended()                     # FU-9911 - under the lock their erasure takes: nothing comes back after it
        runs = _cfg.read_json_strict(_st, list, expect=list)
        at = next((i for i, r in enumerate(runs) if isinstance(r, dict) and r.get("run_id") == row.get("run_id")
                   and r.get("state") == RUN_STARTED), None)
        if at is None:
            runs.append(row)
        else:
            runs[at] = {**row, "started_at": runs[at].get("started_at"), "started_s": runs[at].get("started_s")}
        atomic_write_json(_st, runs[-_RUN_HISTORY_KEEPS:])
    _held = _RUN_OPEN1762.get()
    if isinstance(_held, list) and row.get("run_id") in _held:
        _held.remove(row.get("run_id"))


def _end_run_row(run_id: Any, exc: BaseException) -> None:
    """W1762 review 1 - a run that raised or was cancelled while its process went on: its own started row is marked
    ended in place, saying how (no other row is touched). Best effort: the caller re-raises whatever happens here."""
    how = "cancelled" if isinstance(exc, _aio1762.CancelledError) else f"raised {exc.__class__.__name__}"
    try:
        from agentic_core.config import atomic_write_json, read_json_strict, store_lock
        _st = data_path("composition_runs.json")
        with store_lock(_st):
            runs = read_json_strict(_st, list, expect=list)
            at = next((i for i, r in enumerate(runs) if isinstance(r, dict) and r.get("run_id") == run_id
                       and r.get("state") == RUN_STARTED), None)
            if at is None:
                return
            runs[at] = {**runs[at], "state": RUN_ENDED_STATE, "ended": how,
                        "ended_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
            atomic_write_json(_st, runs[-_RUN_HISTORY_KEEPS:])
    except Exception:                            # noqa: BLE001 - the run's own exception is what propagates
        pass


def _ends_its_row1762(fn):
    """W1762 review 1 - around the run route (beneath its W847 span): a run that raises or is cancelled after its
    started row is written marks that row ended, saying how, and the exception is re-raised unchanged. A process that
    ends (SystemExit, a kill) runs none of this, so its row stays started and is read as not finished."""
    @_ft1762.wraps(fn)
    async def _inner(*a, **k):
        held: list = []
        tok = _RUN_OPEN1762.set(held)
        try:
            return await fn(*a, **k)
        except (Exception, _aio1762.CancelledError) as exc:
            for rid in list(held):
                _end_run_row(rid, exc)
            raise
        finally:
            _RUN_OPEN1762.reset(tok)
    return _inner


def _lifecycle_counts(comps: List[Dict[str, Any]]) -> Dict[str, int]:
    """How many saved compositions are in each lifecycle state, derived on this read."""
    runs, why = _composition_runs_read()
    out: Dict[str, int] = {}
    for c in comps:
        s = _composition_lifecycle(c, runs, why)["state"]
        out[s] = out.get(s, 0) + 1
    return dict(sorted(out.items()))


_LIFECYCLE_EVENTS_KEPT = 50     # a composition keeps the last 50 events of its own lifecycle


def record_expired_compositions(by: str) -> List[str]:
    """W916 (FU-609 part 3) - AN EXPIRY IS HONOURED ON THE BEAT, AND RECORDED ONCE. A run of an expired composition
    is refused at its run (W915). This writes the fact on the composition itself: when it expired, when the beat
    saw it, and who recorded it. It also goes into the tamper-evident trail, so the page and the trail say when an
    ephemeral composition ended without anyone having to try to run it. It runs nothing and deletes nothing. An
    expiry that cannot be read is left alone: the lifecycle already says it is not known, and its run is refused.
    Returns the ids recorded on this call. A store that cannot be read raises, and the beat records the failure."""
    now = _lifecycle_clock()
    recorded: List[str] = []
    with _compositions_lock():
        rows = _compositions_for_write()
        for c in rows:
            exp = _expiry_epoch(c.get("expires_at")) if c.get("expires_at") else None
            if exp is None or now < exp:
                continue
            if isinstance(c.get("expiry_recorded"), dict) and c["expiry_recorded"].get("expired_at") == c.get("expires_at"):
                continue                                         # recorded once, never twice
            rec = {"expired_at": c["expires_at"], "recorded_at": _utc_stamp(now), "recorded_by": by}
            c["expiry_recorded"] = rec
            c["lifecycle_events"] = (list(c.get("lifecycle_events") or [])
                                     + [{"event": "expired", **rec}])[-_LIFECYCLE_EVENTS_KEPT:]
            recorded.append(c["id"])
        if recorded:
            _save_compositions(rows)                     # W916 - the record is kept on the composition
    if recorded:
        try:
            from agentic_core.gaas.v5 import UEGLogger
            for _cid in recorded:
                UEGLogger().log({"type": "resource_fabric.composition.expired", "composition_id": _cid,
                                 "recorded_by": by})
        except Exception:
            pass
    return recorded


async def _omnimedia_live_sentence() -> str:
    try:
        from agentic_core.api.deliverables import output_formats as _of
        f = await _of()
        live = f.get("live_ids") or []
        cat = f.get("catalogue_not_yet_produced") or []
        return (f" Live in this deployment ({len(live)}): {' · '.join(live)}."
                + (f" Catalogue targets not yet produced: {' · '.join(cat)}." if cat else ""))
    except Exception:
        return " The live format list could not be read from /api/v1/deliverables/output-formats."


@router.get("")
async def list_resources(resource_class: Optional[str] = None, usable_in: Optional[str] = None):
    """List the resource fabric, optionally filtered by class and/or usage area."""
    items = _REGISTRY
    # W495 (FU-123, S4.3) — omnimedia's description named a format list that disagreed with the served
    # one; it is completed here from the endpoint that decides it, per request.
    _live_note = await _omnimedia_live_sentence()
    items = [({**r, "description": r["description"] + _live_note} if r.get("id") == "omnimedia" else r)
             for r in items]
    #  W641 (FU-674) - EVERY LISTED RESOURCE SAYS WHETHER THE FABRIC RUNS ITS ENGINE. Two registered spawners
    #  were listed, selectable and described like any other while composing either ran nothing. The state and
    #  its reason are read per request from the Instrument Cell; when that cannot answer, the field says NOT
    #  CHECKED rather than being left off (an absent field would read as "nothing to report").
    def _runs(rid: str) -> Dict[str, Any]:
        try:
            from agentic_core.api.instrument_cell import availability as _availability
            _a = _availability(rid)
            #  ledger v17 R4.2 - read from what the handler DOES, not from a branch existing
            return {"fabric_runs_engine": _a["runs_engine"],
                    "fabric_runs_basis": _a["runs_engine_basis"],
                    "fabric_handler_kind": _a["handler_kind"],
                    #  ledger v17 (FU-957) - the registry row prints `endpoint`; whether that door is retired
                    #  is said on the same row
                    "endpoint_retired": _a["endpoint_retired"],
                    "endpoint_retired_basis": _a["endpoint_retired_basis"]}
        except Exception as _exc:
            return {"fabric_runs_engine": None,
                    "fabric_runs_basis": f"NOT CHECKED - the availability check could not run ({_exc.__class__.__name__})",
                    "endpoint_retired": None,
                    "endpoint_retired_basis": f"NOT CHECKED - the availability check could not run ({_exc.__class__.__name__})"}
    items = [{**r, **_runs(r["id"])} for r in items]
    if resource_class:
        items = [r for r in items if r["resource_class"] == resource_class]
    if usable_in:
        items = [r for r in items if usable_in in r["usable_in"]]
    classes: Dict[str, int] = {}
    for r in _REGISTRY:
        classes[r["resource_class"]] = classes.get(r["resource_class"], 0) + 1
    return {
        "resources": items,
        "total": len(items),
        "classes": classes,
        "usage_areas": ["synthesis", "design", "development", "delivery",
                        "build_to_order", "forge", "commercialisation", "governance", "evolution"],
    }


#  W914 (FU-609 part 1) - MEASURED FIRST, as the row asks: which fabric resources keep any state between calls,
#  because a lifecycle on a handler that keeps nothing would be a label. Read on each request from the module's own
#  classifications (what each handler does when read, and what each facility run persists), never typed. It is
#  declared before GET /{resource_id}, which would otherwise take "state-census" for a resource id.
@router.get("/state-census")
async def state_census():
    """Which fabric resources keep anything between calls, counted from each one's own declaration."""
    from agentic_core.config import read_json_reported
    by_class: Dict[str, List[str]] = {}
    for _r in _REGISTRY:
        _rid = _r["id"]
        _kind = _resource_kind(_rid)
        _cls = (f"facility_run:{_FACILITY_PERSISTS.get(_rid, ('not_declared',))[0]}" if _kind == "facility_run"
                else _kind)
        by_class.setdefault(_cls, []).append(_rid)
    counts = {k: len(v) for k, v in sorted(by_class.items())}
    comps = _load_compositions()
    runs, runs_why = read_json_reported(data_path("composition_runs.json"), [])
    run_rows = len(runs) if isinstance(runs, list) else None
    reads_only = sum(counts.get(k, 0) for k in ("status_read", "query", "blueprint", "narrative"))
    undeclared = sorted(by_class.get("facility_run:not_declared", []))
    return {
        "resources": len(_REGISTRY),
        "by_class": {k: sorted(v) for k, v in sorted(by_class.items())},
        "counts": counts,
        "reads_that_change_live_state": dict(sorted(_READ_SIDE_EFFECTS.items())),
        "undeclared_facility_runs": undeclared,
        "objects_that_keep_state_between_calls": [
            {"object": "saved composition", "store": "resource_compositions.json", "count": len(comps),
             "verbs": ["define (POST /api/v1/resources/compose)", "update", "retire"],
             #  W915 (FU-609 part 2) - each saved composition's state, derived on this read
             "by_state": _lifecycle_counts(comps),
             "lifecycle": ("each composition's state is derived on each read and served with it at GET "
                           "/api/v1/resources/compositions; " + _LIFECYCLE_BASIS)},
            {"object": "composition run row", "store": "composition_runs.json", "count": run_rows,
             "unreadable": runs_why},
        ],
        "conclusion": (
            f"Of {len(_REGISTRY)} registered resources, {reads_only} only read, assess, specify or narrate what is "
            f"already there and persist nothing; {counts.get('facility_run:nothing', 0)} facility runs persist "
            f"nothing; {counts.get('facility_run:records', 0)} write a record of each run into a store their engine "
            f"owns; and {counts.get('facility_run:side_effect', 0)} changes live state and writes no store. "
            + (f"{len(undeclared)} facility run(s) declare nothing and are not counted: {', '.join(undeclared)}. "
               if undeclared else "")
            + "None is provisioned: each is called once per composition run, and nothing of it remains between "
              f"calls but the records its runs wrote. The only fabric objects with a life of their own are saved "
              f"compositions ({len(comps)} saved) and the rows of their runs. A lifecycle with provisioned, "
              "operating, expired and retired states belongs on a saved composition; on a resource it would be a "
              "label."),
        "basis": ("each resource's class is _resource_kind (what its handler does when read: a status read, a query, "
                  "a blueprint, a narrative or a facility run), and a facility run's is what it declares it persists "
                  "(_FACILITY_PERSISTS, W835). The handlers are dispatched per run by _run_real_resource_handler, "
                  "which keeps no instance between calls. Reads that advance the ATP simulator are listed under "
                  "reads_that_change_live_state."),
    }


@router.get("/compositions")
async def list_compositions(user: dict | None = Depends(get_current_user)):
    _u = user if isinstance(user, dict) else None
    _runs, _runs_why = _composition_runs_read()                          # W915 (FU-609 part 2)
    return {"compositions": [{**c, "lifecycle": _composition_lifecycle(c, _runs, _runs_why)}
                             for c in _load_compositions()
                             if _oi2707.may_reach(_u, c, "owner_id", _STORE)]}   # §14 (W324); W2707


@router.get("/compositions/runs")
async def list_composition_runs(limit: int = 20, user: dict | None = Depends(get_current_user)):
    """§7 (W274) — composition run HISTORY: every run that starts persists (compact, capped, atomic; W1762: from
    the moment it starts, each with its state) so
    'rerunnable, reusable' includes the evidence of past runs, not just the design. (Declared
    before /compositions/{cid} so the static path wins over the dynamic id lookup.)
    §14 (W324): tenant-scoped under auth."""
    from agentic_core.config import read_json_reported
    _u = user if isinstance(user, dict) else None
    _all, _why = read_json_reported(data_path("composition_runs.json"), [])
    rows = [r for r in (_all if isinstance(_all, list) else [])
            if _oi2707.may_reach(_u, r)]                                  # W2707 - by the account id
    _now1762 = time.time()
    return {"runs": [{**r, "state_said": run_state(r, _now1762)}          # W1762 - each run with its state
                     for r in reversed(rows[-max(1, min(int(limit), 100)):])],
            # W577 (FU-298) — this listing IS the evidence that past runs happened ("rerunnable,
            # reusable includes the evidence of past runs"). A short list is a weaker claim than it
            # looks: it reads as the full record of what has run.
            "store_incomplete": _why,
            "listing_is_incomplete": bool(_why),
            "listing_basis": ("the runs this store could not be read whole are MISSING from this "
                              "listing, so more may have run than appear here"
                              if _why else
                              "every run that started that you can access in the persisted history, each with its "
                              "state: finished, refused before anything ran, still running, started and not "
                              "finished (its process ended before it returned), or started and ended before it "
                              "returned (it raised or was cancelled, and says which)")}


@router.get("/compositions/{cid}")
async def get_composition(cid: str, user: dict | None = Depends(get_current_user)):
    for c in _load_compositions():
        if c["id"] == cid:
            _require_design_access(c, user, "Composition", cid)
            return {**c, "lifecycle": _composition_lifecycle(c, *_composition_runs_read())}   # W915 (FU-609)
    raise HTTPException(status_code=404, detail=f"Composition {cid} not found.")


class UpdateCompositionRequest(BaseModel):
    model_config = STRICT   # W1796 (G14): an edit refuses a field it does not take, by name - see _strict_models
    name: Optional[str] = None
    usage_area: Optional[str] = None
    resource_ids: Optional[List[str]] = None
    config: Optional[Dict[str, Dict[str, Any]]] = None
    #  W915 (FU-609 part 2) - renew the expiry with a later time, or clear it so the composition does not expire
    expires_at: Optional[str] = None
    clear_expiry: bool = False


@router.put("/compositions/{cid}")
async def update_composition(cid: str, req: UpdateCompositionRequest,
                             user: dict | None = Depends(get_current_user)):
    """§7 (W273) — a saved composition is a LIVING design, not frozen at commit: reconfigure its
    name/usage-area/resources/params in place. The edit is RE-MODELLED + RE-SIMULATED (so
    commit_ready reflects the CURRENT design), the version bumps, identity (id + created_at) is
    preserved, and the reconfiguration is UEG-logged."""
    rows = _compositions_for_write()
    comp = next((c for c in rows if c["id"] == cid), None)
    if not comp:
        raise HTTPException(status_code=404, detail=f"Composition {cid} not found.")
    _require_design_access(comp, user, "Composition", cid)   # §14 (W324)
    #  W915 (FU-609 part 2) - an expiry is read before the re-simulation, so a bad one is refused before any work
    if req.clear_expiry and req.expires_at:
        raise HTTPException(status_code=422, detail=(
            "give a new expires_at or clear_expiry, not both. Nothing was saved."))
    _expiry_new = _parse_expiry(req.expires_at) if req.expires_at is not None else None
    rids = req.resource_ids if req.resource_ids is not None else [r["id"] for r in comp.get("resources", [])]
    unknown = [rid for rid in rids if composable(rid) is None]          # G72 (FU-2680): an admitted tool too
    if unknown:
        raise HTTPException(status_code=400, detail=f"Unknown resource ids: {unknown}")
    if not rids:
        raise HTTPException(status_code=400, detail="A composition needs at least one resource.")
    name = req.name or comp["name"]
    usage_area = req.usage_area or comp.get("usage_area", "general")
    # carry forward the existing per-resource config; explicit req.config overrides per resource
    cfg: Dict[str, Dict[str, Any]] = {r["id"]: dict(r.get("config") or {}) for r in comp.get("resources", [])}
    for k, v in (req.config or {}).items():
        cfg.setdefault(k, {}).update(v or {})
    resolved, model, qa, commit_ready = await _simulate_configuration(name, rids, usage_area, cfg)
    #  W728 - the simulation above awaits, so the rows read before it may be stale by now. The write reads
    #  the store again, whole, inside the lock, and changes THAT row; a composition removed meanwhile is not
    #  brought back.
    with _compositions_lock():
        rows = _compositions_for_write()
        comp = next((c for c in rows if c["id"] == cid), None)
        if not comp:
            raise HTTPException(status_code=404, detail=(
                f"Composition {cid} was removed while it was being re-simulated. Nothing was written."))
        comp.update({
            "name": name, "usage_area": usage_area, "resources": resolved, "model": model,
            "quality_assurance": qa, "commit_ready": commit_ready,
            "version": int(comp.get("version", 1)) + 1,
            "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        })
        _expiry_before = comp.get("expires_at")
        if _expiry_new:                                           # W915 (FU-609 part 2) - renewed
            comp["expires_at"] = _expiry_new
        elif req.clear_expiry:                                    # W915 - no longer expires
            comp.pop("expires_at", None)
        if comp.get("expires_at") != _expiry_before:             # W916 (FU-609 part 3) - its own history
            comp.pop("expiry_recorded", None)                     # W916 - a change closes the beat's record
            _event = {"event": ("expiry cleared" if not comp.get("expires_at") else
                                "renewed" if _expiry_before else "expiry declared"),
                      "at": _utc_stamp(_lifecycle_clock()), "by": _fabric_owner(user),
                      "expires_at": comp.get("expires_at"), "previous_expiry": _expiry_before}
            comp["lifecycle_events"] = (list(comp.get("lifecycle_events") or []) + [_event])[-_LIFECYCLE_EVENTS_KEPT:]
        _save_compositions(rows)
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({"type": "resource_fabric.composition.reconfigured", "composition_id": cid,
                         "version": comp["version"], "resources": rids, "commit_ready": commit_ready,
                         "expires_at": comp.get("expires_at")})                  # W915 (FU-609 part 2)
    except Exception:
        pass
    return comp


@router.delete("/compositions/{cid}")
async def delete_composition(cid: str, user: dict | None = Depends(get_current_user), confirm: Optional[str] = None):
    """§7 (W273) — complete the composition lifecycle: retire a saved design (UEG-logged). W1797 (G14): retiring it
    cannot be undone, so it needs the design's name typed back (`confirm`; its id when it has no name)."""
    rows = _compositions_for_write()
    target = next((c for c in rows if c["id"] == cid), None)
    if not target:
        raise HTTPException(status_code=404, detail=f"Composition {cid} not found.")
    _require_design_access(target, user, "Composition", cid)   # §14 (W324)
    from agentic_core.api._irreversible import typed_back as _tb1797
    _tb1797(confirm, str(target.get("name") or cid), "the design's name")       # W1797 - after whose it is
    with _compositions_lock():                                   # W728 - whole read, inside the lock
        keep = [c for c in _compositions_for_write() if c["id"] != cid]
        _save_compositions(keep)
    from agentic_core.auth import one_delete                       # G193 (FU-3552)
    journal = one_delete.journal("design", cid, user)
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({"type": "resource_fabric.composition.deleted", "composition_id": cid})
    except Exception:
        pass
    return {"deleted": cid, "remaining": len(keep), "journal": journal}


class RunCompositionRequest(BaseModel):
    objective: str = ""
    prefer_external: bool = False
    timeout: float = 12.0
    # W273 — per-RUN parameterisation: {resource_id: {param: value}} applied over the saved config
    # for THIS run only (the saved design is untouched); reaches the REAL engines via the same
    # placeholder-filtered path as saved params.
    params: Optional[Dict[str, Dict[str, Any]]] = None
    # (retained for API stability; runs are warn-not-block since the gate calibration — see the
    # run handler's honesty block)
    force: bool = False
    # W274 — bind this run to a living-plan objective: on a QMS-passed run a review is written back
    # onto the objective and planned→in_progress advances (never auto-done — W266 semantics).
    objective_id: Optional[str] = None
    scope: str = "workstation"
    # P3.31 - the kept specification this run comes from. Found and digest-checked before anything
    # runs; the run's record then says which proposed resources were executed and which were not.
    specification_id: Optional[str] = None
    specification_digest: Optional[str] = None


def _csv(v) -> list:
    return [s.strip() for s in str(v or "").replace(";", ",").replace("\n", ",").split(",") if s.strip()]


def _intel_served(prov) -> dict:
    """W479 (FU-121) — an intelligence-engine run composed into the fabric reports what served its calls,
    the same comma-joined form every other resource here uses ('native' = the structured floor). None
    when no call ran (every call failed) — never a silent 'native'."""
    if not isinstance(prov, dict):
        return {**_no_reply_evidence(), "served_by": None, "is_external": False}
    keys = sorted((prov.get("served_by") or {}).keys())
    return {**_reply_evidence(), "served_by": ",".join(keys) or None, "is_external": bool(prov.get("any_external")),
            # (refutation 2) the per-server COUNTS too: a mostly-floor run must not read as a model run
            "served_by_map": dict(prov.get("served_by") or {}),
            "calls": prov.get("calls", 0),
            "floor_calls": prov.get("floor_calls", 0), "failed_calls": prov.get("failed_calls", 0)}


def _cfg_num(v, default, cast=int):
    """Coerce a composed-config value to a number, tolerating the registry placeholder strings that
    compose() merges in for un-overridden params (e.g. 'int 1-3 (passages)') → fall back to default."""
    try:
        return cast(v)
    except (TypeError, ValueError):
        return default


def _stage_admit(rid: str, agent: str) -> tuple:
    """W2909 - the stage's pre-gate, through the gateway's admit: (the stage's refused result, None) when refused,
    (None, the ticket its one orchestrator run is admitted under) when cleared."""
    from agentic_core.ai.gateway import admit
    halt, ticket = admit(agent)
    if not halt:
        return None, ticket
    return _stage_refused(rid, halt), None


def _stage_refused(rid: str, halt: Dict[str, Any]) -> Dict[str, Any]:
    return {"resource": rid, "governance_checkpoint": halt,
            "error": f"constitutional refusal: {str(halt.get('refused_reason') or 'refused by the policy gate')[:120]}"}


def _stage_pre_gate(rid: str, agent: str) -> Optional[Dict[str, Any]]:
    """W651 (FU-683) - a stage that reaches the orchestrator directly runs the gate a gateway call would.
    None when allowed. When refused: the stage's result, carrying the halt record - an `error`, so the fabric
    reports the stage as not run rather than as a stage that produced an empty output.
    W2909 - a stage that runs the orchestrator takes _stage_admit's ticket instead; this answers the question alone.
    W3007 (OS-02b, P15.10; merged round G29) - its first question is the entity's licence scope (_stage_scope)."""
    return _stage_scope(rid, {}) or _stage_admit(rid, agent)[0]


def _stage_scope(rid: str, cfg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """W3007 (OS-02b, P15.10; merged round G29) - THE ENTITY'S LICENCE SCOPE, the stage's first question. A model stage
    of a run carrying an entity (the run's chain, server-side: run_cost.chain) is refused when what would serve it -
    the model the stage asks for, else the floor or the local model serving now - is not of a commercial-use licence
    class; the refusal names the class, never the model (agentic_core/capability_scope.py). The platform's own runs are
    not scoped. None when the stage may run."""
    from agentic_core import capability_scope as _cs3007
    return _cs3007.entity_stage_refusal(rid, _cs3007.run_vsb(), (cfg or {}).get("model"))


def _withhold_trace(res: Dict[str, Any]) -> Dict[str, Any]:
    """W2900 - a run whose output the gate never checked keeps no stage's text either: each stage's output says
    the refusal's sentence, so neither the response nor the stored run hands on what was never checked."""
    if isinstance(res, dict) and res.get("trusted") is False:
        from agentic_core.ai.gateway import GATE_UNAVAILABLE
        for t in (res.get("trace") or []):
            if isinstance(t, dict) and "output" in t:
                t["output"] = f"[CONSTITUTIONAL REFUSAL] {GATE_UNAVAILABLE}"
    return res


def _stage_checkpoint(agent: str, output) -> Dict[str, Any]:
    """...and the checkpoint such a completion carries, recorded as the console's is."""
    from agentic_core.ai.gateway import console_post_gate
    return console_post_gate(agent, str(output or ""))


#  W815 (FU-911) - WHAT A COMPOSED RESOURCE RUNS, where that is not its declared endpoint. Each run already says what
#  ran (its "ran" field), while the registration a composer reads before composing still named another route: one
#  declared a write and only read status, another declared a read and encoded and saved. This table, beside the
#  handler, puts the run's own words on the registration; a guard derives the set from the handler's "ran" values,
#  so a resource whose handler drifts from its endpoint without saying so is caught.
RUNS_INSTEAD: Dict[str, Dict[str, str]] = {
    "sovereign_evolution": {"runs": "/api/v1/sovereign-evolution/status",
                            "basis": ("a bounded reading of the office's last cycle and roadmap; composing it runs no "
                                      "self-improvement cycle")},
    "genome": {"runs": "/api/v1/organism/genome/encode",
               "basis": "encodes a genome for the objective and saves it; the declared route only reads one"},
    "capital_fund": {"runs": "/api/v1/fund/status",
                     "basis": "reads the fund's status and portfolio; composing it allocates nothing"},
    "change_control": {"runs": "/api/v1/cca/submit (assess · not persisted)",
                       "basis": "classifies the change and reads the organism gate; no change record is filed"},
    "immune": {"runs": "organism.immune.status() (in-process)",
               "basis": "the immune system's own reading; the declared route is the self-healing system's"},
    "nervous_system": {"runs": "/api/v1/organism/nervous/stimulate",
                       "basis": ("fires one real nervous signal and reads the organism back; the declared route "
                                 "only reads")},
    "synthesis_studio": {"runs": "run_lab_cascade (the laboratory cascade; no entity is saved)",
                         "basis": ("the laboratory cascade as a function; the declared Studio route is retired and "
                                   "is not called")},
    "digital_twin": {"runs": "orchestrator.complete with a simulator persona",
                     "basis": "a completion with a simulator persona; /api/v1/twin/simulate is NOT called"},
}
for _rid815, _ri815 in RUNS_INSTEAD.items():
    if _rid815 in _BY_ID:
        _BY_ID[_rid815]["runs_instead"] = _ri815["runs"]
        _BY_ID[_rid815]["runs_instead_basis"] = _ri815["basis"]


#  W2904 (MCP-A04, merged round G10; P14.5) - THE ONE FABRIC ADAPTER for outbound MCP. A registration of the class
#  mcp_tool is GENERATED (mcp_registrations) only for a row agentic_core/mcp/perimeter.py admits now, so with no row
#  admitted (this tree: docs/PERMITTED_USE.json, admission false) there is none and the registry keeps its 67. A stage
#  of one runs through the handler's one branch below, which calls the perimeter (admission, side-effect class,
#  approval, ceilings, durable intent, a contained child with the network none) and nothing else; its result is data,
#  marked untrusted, handed to no model here.
MCP_TOOL_PREFIX = "mcp_tool:"
RUNS_INSTEAD_MCP = {"runs": "agentic_core/mcp/perimeter.py call() (one contained server process per call)",
                    "basis": ("an admitted MCP server's tool, run by the outbound client under the sandbox's block with "
                              "the network none; its answer is untrusted data, never a model's input here")}


def mcp_registrations() -> List[Dict[str, Any]]:
    """The mcp_tool registrations of the rows admitted now ([] while none is)."""
    from agentic_core.mcp import perimeter as _p2904
    out = []
    for row, tool in _p2904.admitted_tools():
        props = (tool.get("input_schema") or {}).get("properties") or {}
        out.append({"id": f"{MCP_TOOL_PREFIX}{row['id']}.{tool['name']}", "name": f"{row['id']}.{tool['name']}",
                    "resource_class": "mcp_tool", "description": (tool.get("pinned_description") or {}).get("text"),
                    "reconfigurable_params": {k: f"{(v or {}).get('type')}" for k, v in props.items()},
                    "runs_instead": RUNS_INSTEAD_MCP["runs"], "runs_instead_basis": RUNS_INSTEAD_MCP["basis"],
                    "contract": {"contract_version": 1, "side_effect_class": tool.get("side_effect_class"),
                                 "data_class": _NOT_DECLARED_CLASS, "trust_class": row.get("trust_class"),
                                 "namespace": f"workstation.mcp_tool.{row['id']}.{tool['name']}"},
                    #  merged round G72 (FU-2680) - what composing reads of a registration, as a registry row has it
                    "type": "mcp_tool", "endpoint": RUNS_INSTEAD_MCP["runs"], "capabilities": ["mcp_tool"],
                    "biomimetic": False, "usable_in": _MCP_USABLE_IN})
    return out


#  merged round G72 (FU-2680, P14.13) - AN ADMITTED MCP TOOL IS COMPOSABLE. A saved composition's ids were checked
#  against the static registry (_BY_ID) only, which never holds a generated registration. composable() reads the static
#  registry, then the mcp_tool registrations GENERATED NOW (mcp_registrations: only the rows the perimeter admits at this
#  read), so compose, the preview and an edit accept an admitted tool and refuse one not admitted now; and a saved
#  composition's run reads admission again before anything runs (mcp_withdrawn), refusing the run (409, nothing run)
#  when a tool it holds is no longer admitted. Each stage still runs through the perimeter only (_mcp_stage), which reads
#  admission a third time at the call. _REGISTRY keeps its count: a generated registration is never written into it.
_MCP_USABLE_IN = sorted({a for r in _REGISTRY for a in r.get("usable_in") or []})


def composable(rid: Any) -> Optional[Dict[str, Any]]:
    """The registration a composition may hold under `rid`, read now: the static registry's, or an mcp_tool
    registration of a row the perimeter admits now; None otherwise."""
    if not isinstance(rid, str):
        return None
    if rid in _BY_ID:
        return _BY_ID[rid]
    if rid.startswith(MCP_TOOL_PREFIX):
        return next((r for r in mcp_registrations() if r["id"] == rid), None)
    return None


def mcp_withdrawn(resource_ids: List[str]) -> List[Dict[str, Any]]:
    """FU-2680 - each mcp_tool id of `resource_ids` whose row the perimeter does not admit NOW: {resource, step, why}."""
    from agentic_core.mcp import perimeter as _p2680
    out = []
    for rid in resource_ids:
        if isinstance(rid, str) and rid.startswith(MCP_TOOL_PREFIX):
            row_id, _, tool = rid[len(MCP_TOOL_PREFIX):].partition(".")
            adm = _p2680.admission(row_id)
            pinned = [t.get("name") for t in ((adm.get("row") or {}).get("tools") or [])]
            if not adm["admitted"]:
                out.append({"resource": rid, "step": adm["step"], "why": str(adm["why"])[:200]})
            elif tool not in pinned:
                out.append({"resource": rid, "step": "tool", "why": "the row pins no tool by that name"})
    return out


#  W3012 (OS-04a, P15.13; merged round G09) - THE ONE WORKER ADAPTER: a library added for the platform runs in its own
#  pinned environment (locks/worker/, the one set: integration I4) and its own contained process, over a JSON boundary
#  (agentic_core/lab/ext_runner.py), never imported here. Only a PINNED environment with an adapter is registered, so
#  _REGISTRY keeps its 67 and none is registered while every pin is pending (nothing is fetched to pin one).
EXT_WORKER_PREFIX = "ext_worker:"
RUNS_INSTEAD_EXT = {"runs": "agentic_core/lab/ext_runner.py run() (one contained process per call, the network none)",
                    "basis": ("a worker environment's library runs in its own process behind the sandbox's block; "
                              "the fabric sends one JSON request and reads one JSON answer")}


def ext_registrations() -> List[Dict[str, Any]]:
    """The worker-environment registrations of the pinned locks with an adapter ([] while none is pinned)."""
    from agentic_core.lab import ext_runner as _x3012
    out = []
    for head in _x3012.locks():
        if head["status"] != "pinned" or not head.get("adapter"):
            continue
        out.append({"id": f"{EXT_WORKER_PREFIX}{head['lib']}", "name": head["lib"], "resource_class": "worker",
                    "description": f"{head['lib']} in its own worker environment ({head['file']})",
                    "reconfigurable_params": {"request": "json"}, "runs_instead": RUNS_INSTEAD_EXT["runs"],
                    "runs_instead_basis": RUNS_INSTEAD_EXT["basis"],
                    "contract": {"contract_version": 1, "side_effect_class": "S0", "data_class": _NOT_DECLARED_CLASS,
                                 "trust_class": "reference", "namespace": f"workstation.worker.{head['lib']}"}})
    return out


async def _ext_stage(rid: str, cfg: Dict[str, Any]) -> Dict[str, Any]:
    import asyncio as _aio3012
    from agentic_core.lab import ext_runner as _x3012
    lib = rid[len(EXT_WORKER_PREFIX):]
    req = cfg.get("request") if isinstance(cfg.get("request"), dict) else {}
    try:
        got = await _aio3012.to_thread(_x3012.run, lib, req)
    except _x3012.Refused as e:
        return {"resource": rid, "ran": RUNS_INSTEAD_EXT["runs"], "refused": True, "error": str(e)}
    return {"resource": rid, "ran": RUNS_INSTEAD_EXT["runs"], **got}


#  W2110 (P8.9 clause 1; merged round G59) - THE TYPED RECOVERY ACTIONS ARE FABRIC RESOURCES, "ops_action:<id>", one for
#  each declaration of agentic_core/ops/actions.py TYPED, run only by this module's one runner and, in it, only inside
#  agentic_core/ops/run.py's run (its checks, its approval and its rollback): composed, or called from anywhere else, the
#  branch refuses and starts nothing. They are listed here, not in _REGISTRY (which keeps its count): a composition
#  never offers them.
OPS_ACTION_PREFIX = "ops_action:"
RUNS_INSTEAD_OPS = {"runs": "agentic_core/ops/run.py run() (W2111's gate, then the effect, its check and its rollback)",
                    "basis": ("a typed recovery action: its target, arguments and preconditions checked, a person's "
                              "standing approval read by agentic_core/ops/approvals.py, its rollback recorded")}


def ops_action_registrations() -> List[Dict[str, Any]]:
    """The typed recovery actions as fabric resources (the allowlist: nothing else is one)."""
    from agentic_core.ops import actions as _act2110
    out = []
    for d in _act2110.registrations():
        out.append({"id": f"{OPS_ACTION_PREFIX}{d['action_id']}", "name": d["action_id"],
                    "resource_class": "recovery_action", "description": d["effect"],
                    "reconfigurable_params": {k: str(v) for k, v in d["args"].items()},
                    "runs_instead": RUNS_INSTEAD_OPS["runs"], "runs_instead_basis": RUNS_INSTEAD_OPS["basis"],
                    "declaration": d,
                    "contract": {"contract_version": 1, "side_effect_class": "S1", "data_class": "platform_metadata",
                                 "trust_class": "platform", "namespace": f"workstation.ops_action.{d['action_id']}"}})
    return out


#  G40 (SC15 W2327, P10.24 cl 3; OS-05 W3014, P15.16) - THE SCIENCE BRANCH: each engine run for the person composing
#  (the account the request layer resolved; with sign-in on and no composer, nothing of anyone's is run), in their own
#  records with no entity, through its own module (screened first; contained; a pack's primary only via ext_runner).
SCIENCE_RAN = "agentic_core/science (enquiry.run, verify.reference or runs.start) for the person composing"
SCIENCE_PACKS = {"science_engine_discrete_event": "discrete_event", "science_engine_optimisation": "optimisation",
                 "science_engine_symbolic": "symbolic"}


async def _science_stage(rid: str, cfg: Dict[str, Any], objective: str) -> Optional[Dict[str, Any]]:
    import asyncio as _aio40
    #  W673's contract for a declared config need (as the series and claims handlers keep it): a stage given NONE of
    #  the parameters its registration declares it requires runs nothing (None: no row), never a refusal dressed as a
    #  run; one given some of them reaches its module, which refuses what is missing and says which
    params = [n["param"] for n in (_BY_ID.get(rid) or {}).get("needs") or [] if n.get("kind") == "config"]
    if params and all(cfg.get(p) in (None, "", [], {}) for p in params):
        return None
    from agentic_core.auth.core import auth_enabled as _ae40
    who = _composer1752()
    if _ae40() and not who:
        return {"resource": rid, "ran": SCIENCE_RAN, "refused": True,
                "error": "no person is composing: a Science engine runs only for the person composing, in their own "
                         "records"}

    def go() -> Dict[str, Any]:
        from agentic_core.auth.owner_ids import account_id_of as _aid40
        from agentic_core.science import engines, enquiry, runs, verify
        owner = _aid40(who) if who else None
        q = str(objective or "").strip()[:2000] or "a composed Science stage"
        if rid == "science_enquiry":
            got = enquiry.run(who, None, q, "quick")
            return {"state": got.get("state"), "said": got.get("said") or got.get("manifest_said"),
                    "enquiry_id": got.get("id"), "kept": got.get("kept")}
        if rid == "science_verify":
            ref = cfg.get("reference")
            if not isinstance(ref, dict):
                raise ValueError("verify takes the reference to verify")
            got = verify.reference(ref)
            return {"levels": [{k: x.get(k) for k in ("level", "outcome", "said")} for x in got.get("levels") or []]}
        if rid == "science_statistics":
            req = {"kind": "stats", "question": q, "method": cfg.get("method"), "args": cfg.get("args") or {},
                   **({"data": cfg["data"]} if isinstance(cfg.get("data"), dict) else {})}
        elif rid == "science_modelling":
            req = {"kind": "model", "question": q, "model": cfg.get("model"), "t_span": cfg.get("t_span")}
        else:
            pack = SCIENCE_PACKS[rid]
            first = next(c["id"] for c in engines.table()["cases"] if c["pack"] == pack)
            req = {"kind": "engine", "question": q, "pack": pack, "case": cfg.get("case") or first,
                   "engine": cfg.get("engine") or ("primary" if pack == "discrete_event" else "incumbent")}
        rec = runs.start(owner, None, req)
        return {"run_id": rec["id"], "outcome": rec["outcome"], "why": rec["why"],
                "assumptions": rec.get("assumptions")}
    try:
        got = await _aio40.to_thread(go)
    except (ValueError, LookupError) as e:          # the modules' Refused are ValueErrors: said, nothing kept
        return {"resource": rid, "ran": SCIENCE_RAN, "refused": True, "error": str(e)[:300]}
    return {"resource": rid, "ran": SCIENCE_RAN, **got}


async def _mcp_stage(rid: str, cfg: Dict[str, Any]) -> Dict[str, Any]:
    """One mcp_tool stage, through the perimeter only (W2904)."""
    import asyncio as _aio2904
    from agentic_core.mcp import perimeter as _p2904
    row_id, _, tool = rid[len(MCP_TOOL_PREFIX):].partition(".")
    who = _composer1752()
    try:
        from agentic_core.auth.owner_ids import account_id_of as _aid2904
        principal = _aid2904(who) if who else None
        got = await _aio2904.to_thread(_p2904.call, row_id, tool, dict(cfg or {}), principal=principal,
                                       executor=who or "mcp.perimeter")
    except _p2904.Refused as e:
        return {"resource": rid, "ran": RUNS_INSTEAD_MCP["runs"], "refused": True,
                "error": f"refused at {e.step}: {str(e.why)[:200]}"}
    return {"resource": rid, "ran": RUNS_INSTEAD_MCP["runs"], **got,
            "output": None if got.get("queued") else "\n".join(got.get("texts") or [])[:600]}


def _composer1752() -> Optional[Dict[str, Any]]:
    """W1751, W1752 (FU-2035, FU-2044, FU-2045) - THE PERSON COMPOSING, as the server read their sign-in. The handlers
    below run in process and are handed no caller; with sign-in on, the account the request layer resolved from the
    bearer token (_ai_provenance.request_user, set once per request by app_mvp's middleware, never from a field a
    request carries) is read from the accounts store here, so the fund resource reads that person's own portfolio and
    the gate requisition is recorded as theirs and trips their breaker only. None with sign-in off, or for a run that
    holds no request (the heartbeat's), or when the account cannot be read: then nothing of anyone's is read for it."""
    try:
        from agentic_core.auth.core import auth_enabled, _get_user
        from agentic_core.api._ai_provenance import request_user
        if not auth_enabled():
            return None
        name = request_user()
        u = _get_user(name) if name else None
        return dict(u, username=name) if isinstance(u, dict) else None
    except Exception:                    # noqa: BLE001 - an unread account is no account: nothing is read for it
        return None


async def _run_real_resource_handler(rid: str, config: dict, objective: str, domain: str) -> Optional[Dict[str, Any]]:
    """§7 deep integration — invoke a composed resource's REAL endpoint logic (not a prompt approximation),
    built from the user's reconfigured params, so a committed composition runs the ACTUAL engines/resources.
    Returns a compact result dict, or None when the resource has no inline real handler. Best-effort +
    isolated (one resource's failure never blocks the others or the run)."""
    # W273 — un-overridden params still carry the registry's declared type-placeholder STRINGS
    # (e.g. "str (standard|rich|minimal)"); numeric coercion tolerated them but string params leaked
    # them into REAL engine runs as literal values. Drop any value equal to its declared placeholder
    # here — the one choke point every real run passes through.
    _declared = (_BY_ID.get(rid) or {}).get("reconfigurable_params") or {}
    cfg = {k: v for k, v in (config or {}).items() if v != _declared.get(k)}
    _scope3007 = _stage_scope(rid, cfg)       # W3007 (OS-02b, P15.10) - an entity's model stage, licence-scoped first
    if _scope3007:
        return _scope3007
    try:
        if rid.startswith(MCP_TOOL_PREFIX):  # W2904 - the one MCP branch: the perimeter decides everything
            return await _mcp_stage(rid, cfg)
        if rid.startswith(EXT_WORKER_PREFIX):  # W3012 - the one worker branch: ext_runner, one contained process a call
            return await _ext_stage(rid, cfg)
        if rid.startswith(OPS_ACTION_PREFIX):  # W2110 - a typed recovery action: only inside ops/run.py's run
            from agentic_core.ops import run as _run2110
            return await _run2110.stage(rid, cfg)
        if rid in ("science_enquiry", "science_verify", "science_statistics", "science_modelling",
                   "science_engine_discrete_event", "science_engine_optimisation", "science_engine_symbolic"):
            return await _science_stage(rid, cfg, objective)   # G40 (W2327, W3014) - the one Science branch
        if rid == "sandbox":              # W2008 - never composed: only a loop_sandbox_build job runs it
            return {"error": "the loop's sandbox is run only by a job of kind loop_sandbox_build, never by a composition"}
        if rid in _FORM_BY_ID:            # a domain form: its own handler, its own request model, its own refusals
            return await _run_form(_FORM_BY_ID[rid], cfg)
        if rid == "petri_dish":
            from agentic_core.api.products import petri_culture, PetriRequest
            r = await petri_culture(PetriRequest(specimen=str(cfg.get("specimen") or objective), domain=domain,
                                                 medium=str(cfg.get("medium") or "standard"),
                                                 iterations=_cfg_num(cfg.get("iterations"), 1, int)))
            # W494 (FU-109) — the fabric row dropped the verdict's basis and its provenance, so a
            # composition showed a bare viable=true with nothing saying the floor composed it.
            # W494 (refutation) — the first version passed ai_provenance["served_by"] through RAW, which
            # is a per-server COUNT MAP, while every other row here emits the comma-joined STRING (and
            # the map separately under served_by_map) because that is what the page's provenance badge
            # reads. A map rendered into that badge prints "in-house · [object Object]". It also sent
            # `any_external`, and the badge reads `is_external`. _intel_served() is the one helper that
            # produces the contract, so the row uses it instead of hand-building a near-copy.
            return {"resource": "petri_dish", "ran": "/api/v1/petri/culture", "viable": r.viable,
                    "viable_basis": r.viable_basis,
                    **_intel_served(r.ai_provenance),
                    "passages": r.passages, "output": (r.culture or "")[:600]}
        if rid == "mjm":
            from agentic_core.api.intelligence import mjm_assess, MJMRequest
            r = await mjm_assess(MJMRequest(problem=objective, domain=domain, engines=_csv(cfg.get("engines"))))
            return {"resource": "mjm", "ran": "/api/v1/intelligence/mjm",
                    "cognitive_primed": r["cognitive_primed"], "prime_failed": bool(r.get("prime_failed")),
                    "status": r.get("status"), "output": (r["assessment"] or "")[:600],
                    **_intel_served(r.get("provenance"))}
        if rid == "cognitive_cascade":
            from agentic_core.api.intelligence import solve_with_cognitive_stack, SolveRequest
            r = await solve_with_cognitive_stack(SolveRequest(problem=objective, domain=domain,
                                                              engines=_csv(cfg.get("engines"))))
            return {"resource": "cognitive_cascade", "ran": "/api/v1/intelligence/solve",
                    "engines_used": r.get("engines_used"), "status": r.get("status"),
                    "output": (r.get("synthesis") or "")[:600],
                    **_intel_served(r.get("provenance"))}
        if rid == "experimentation":
            from agentic_core.api.products import reactor_experiment, ExperimentRequest
            scen = _csv(cfg.get("scenarios")) or [f"Pursue: {objective}", f"Defer: {objective}"]
            r = await reactor_experiment(ExperimentRequest(
                subject=str(cfg.get("subject") or objective), domain=domain, scenarios=scen,
                fitness_criteria=str(cfg.get("fitness_criteria") or "impact, feasibility, risk, opportunity")))
            return {"resource": "experimentation", "ran": "/api/v1/reactor/experiment",
                    "scenarios_run": r.scenarios_run, "output": (r.comparison or "")[:600]}
        if rid == "incubator":
            from agentic_core.api.products import incubator_evolve, EvolveTournamentRequest
            r = await incubator_evolve(EvolveTournamentRequest(
                name=str(cfg.get("name") or objective)[:80], base_prompt=str(cfg.get("base_prompt") or objective),
                domain=domain, variants=_cfg_num(cfg.get("variants"), 3, int),
                temperature=_cfg_num(cfg.get("temperature"), 0.7, float),
                mutation=_cfg_num(cfg.get("mutation"), 0.5, float), iterations=_cfg_num(cfg.get("iterations"), 1, int)))
            return {"resource": "incubator", "ran": "/api/v1/incubator/evolve",
                    "generations_run": r.generations_run, "winner": r.winner.response[:300] if r.winner else None,
                    "output": (r.analysis or "")[:400]}
        # §6↔§7 — the OWNED native AI resources run their REAL logic when composed, reporting which owned
        #   resource actually served (ollama local model / native deterministic floor / opt-in external).
        if rid in ("bdp", "spi", "apie", "ddpie"):
            # all four headline PI engines run their REAL staged pipeline (collected from the SSE stream),
            # honouring the user's reconfigured rigor/focus — not a generic prompt stage.
            from agentic_core.api.intelligence import run_intelligence_collected
            _ep = {"apie": "authorship", "ddpie": "design-dev"}.get(rid, rid)
            r = await run_intelligence_collected(str(cfg.get("challenge") or objective), domain, rid,
                                                 rigor=str(cfg.get("rigor") or "standard"),
                                                 focus=str(cfg.get("focus") or ""))
            return {"resource": rid, "ran": f"/api/v1/intelligence/{_ep}",
                    "stages": r.get("stages"), "output": (r.get("analysis") or "")[:600],
                    **_intel_served(r.get("provenance"))}
        if rid == "nexus":
            # the §7 Synthesis Nexus runs its 4-layer chain (the cognitive lenses as one prompt → MJM →
            #   the primary engine, chosen by a model or else a disclosed default → synthesis), collected.
            from agentic_core.api.intelligence import run_intelligence_collected
            r = await run_intelligence_collected(str(cfg.get("challenge") or objective), domain, "nexus",
                                                 focus=str(cfg.get("activity") or "auto"))
            return {"resource": "nexus", "ran": "/api/v1/intelligence/nexus",
                    "stages": r.get("stages"), "output": (r.get("analysis") or "")[:600],
                    **_intel_served(r.get("provenance"))}
        if rid == "genesis":
            # the §4 Genesis Concept→Commercialisation journey runs its REAL cascade (cognitive · MJM ·
            #   research · model/rank · design · operations · commercialisation · gaas gate), bounded:
            #   establish=False so it produces the blueprint WITHOUT spawning a living VSB per run.
            from agentic_core.api.genesis import genesis_journey, JourneyRequest
            #  W694 - `user=None`, said. Called with no caller, the handler's `user` parameter was the framework's
            #  dependency marker, not nobody; both of its uses happen to check for a dict, so nothing went wrong -
            #  by luck of those two checks, not by this call.
            j = await genesis_journey(JourneyRequest(problem=str(cfg.get("problem") or objective), domain=domain,
                                                     realm=str(cfg.get("realm") or "enterprise"), establish=False),
                                      user=None)
            prov = j.get("ai_provenance") or {}
            # W479 (refutation 3) — what served it, from the journey: None when nothing did (never a default
            # 'native'); the calls, the failed ones and the external flag, so the learning loop records it truly
            # (refutation 4) the body only — the journey text this resource outputs — for what served it AND for the
            # success count, so the two can never disagree (a run whose body failed is never a success)
            from agentic_core.api.genesis import JOURNEY_BODY_AGENTS, body_served_by as _bsb
            _served = _bsb(prov)
            _sba = prov.get("served_by_agent") or {}
            _body_calls = [a for a in JOURNEY_BODY_AGENTS if a in _sba]
            sb = ",".join(sorted(_served.keys())) or None
            comm = j.get("phase_3_commercialisation")
            out = comm if isinstance(comm, str) else (j.get("phase_2_design_development") if isinstance(j.get("phase_2_design_development"), str) else "")
            return {**_reply_evidence(sb), "resource": "genesis", "ran": "/api/v1/genesis/journey", "served_by": sb,
                    "served_by_map": _served, "is_external": bool(prov.get("any_external")),
                    "calls": len(_body_calls),
                    "failed_calls": sum(1 for a in _body_calls if _sba.get(a) == "failed"),
                    "stages_verified": j.get("stages_verified"), "engines_used": j.get("engines_used"),
                    "status": j.get("status"), "output": (str(out) or "Concept→Commercialisation journey complete")[:600]}
        if rid == "genome":
            from agentic_core.organism.genome import encode_genome, EncodeRequest
            g = await encode_genome(EncodeRequest(entity_name=str(cfg.get("entity_name") or objective)[:80],
                                                  domain=domain, description=str(objective)[:500]))
            # §4.5 class (W433) — `max(...)` took the FIRST maximal axis in insertion order, and
            # genome.py fills every missing axis with 0.5 in a fixed order, so a freshly-encoded
            # genome with no differentiation always crowned the same axis. `default` never fired.
            _traits = (g.get("traits") or {})
            _tv = max(_traits.values()) if _traits else None
            _tied = sorted(k for k, v in _traits.items() if v == _tv) if _traits else []
            top = _tied[0] if len(_tied) == 1 else None
            return {**_reply_evidence(g.get('served_by')), "resource": "genome", "ran": "/api/v1/organism/genome/encode",
                    "genome_id": g.get("genome_id"), "fitness": g.get("fitness_score"),
                    "dominant_trait": top,
                    "dominant_trait_tied": _tied if len(_tied) > 1 else [],
                    # W433 — the VECTOR travels with the label. A caller checking "was a real trait
                    # vector produced?" was previously forced to use `dominant_trait` as a proxy,
                    # which is exactly what made the arbitrary pick load-bearing. Note honestly:
                    # under the deterministic native floor the encoder fills every axis with 0.5, so
                    # all ten tie and there is genuinely no dominant trait to name.
                    "traits": _traits,
                    #  W672 (ledger v16 R4.3) - the engine says whether it encoded anything, where the fitness
                    #  figure came from and what served it; this handler dropped all of it, so a vector of ten
                    #  defaults and a default fitness reached the page under the green chip. Carried from the
                    #  engine's own record, never retyped here. `outcome` is unchanged: the engine did run.
                    "encoded": g.get("encoded"),
                    "fitness_provenance": g.get("fitness_provenance"),
                    "encoding_note": g.get("encoding_note"),
                    "served_by": g.get("served_by"), "is_external": bool(g.get("is_external")),
                    "output": (str(g.get("expression") or "") or f"genome {g.get('genome_id')}")[:400]}
        # §8 organism systems — when composed, each runs its REAL engine/reading (the living biomimetic
        #   substrate the composition runs ON), not a prompt approximation: constitutional gate · live
        #   immune/self-healing health · ATP metabolism · circadian phase · a real nervous signal · the
        #   Sovereign-Evolution office state. Readings are bounded + side-effect-free (gaas logs to the UEG,
        #   which is the genuine, appropriate behaviour of a governance gate).
        if rid == "gaas_v5":
            from agentic_core.api.constitutional_gaas import gaas_intercept, InterceptRequest
            #  W1752 (FU-2044, FU-2045) - the requisition is the composing person's: recorded as theirs, and a trip
            #  halts only their own breaker; none composing (sign-in off, the heartbeat) is the platform's, as before
            res = await gaas_intercept(InterceptRequest(
                action_type=str(cfg.get("action_type") or "fabric.composition"),
                payload={"objective": objective, "domain": domain}, proposed_output=objective[:500]),
                user=_composer1752())
            keep = {k: res.get(k) for k in ("status", "allowed", "decision", "verdict", "ueg_hash", "escalated")
                    if isinstance(res, dict) and k in res}
            return {"resource": "gaas_v5", "ran": "/api/v1/gaas/intercept", **keep,
                    "output": (json.dumps(res, default=str)[:500] if isinstance(res, dict) else str(res)[:500])}
        if rid == "nervous_system":
            from agentic_core.organism.nervous import nervous
            from agentic_core.organism.biobus import biobus
            nervous.fire("cognitive", "fabric.composition", str(objective)[:120], 0.6)   # a REAL signal fires
            ctx = biobus.organism_context(0.3)
            ner = ctx.get("nervous") or {}
            return {"resource": "nervous_system", "ran": "/api/v1/organism/nervous/stimulate",
                    "signal_fired": True, "arousal": ner.get("arousal") or ner.get("state"),
                    "output": json.dumps(ner, default=str)[:400] or "nervous signal fired"}
        if rid == "immune":
            from agentic_core.organism.immune import immune
            st = immune.status()
            return {"resource": "immune", "ran": "organism.immune.status() (in-process)",   # W324 — honest label
                    "health": st.get("health"), "threat_level": st.get("threat_level"),
                    "output": json.dumps({k: st.get(k) for k in ("health", "threat_level", "errors_in_window", "review_flags_in_window", "hot_endpoint")}, default=str)[:400]}
        if rid == "self_healing":
            from agentic_core.organism.self_healing import self_healer
            st = self_healer.status()
            return {"resource": "self_healing", "ran": "/api/v1/organism/self-healing/status",
                    "overall_health": st.get("overall_health"), "open_circuits": st.get("open_circuits"),
                    "health_basis": st.get("health_basis"),     # W473 — None health is 'nothing measured', said
                    "output": json.dumps({k: st.get(k) for k in ("overall_health", "open_circuits", "thresholds")}, default=str)[:400]}
        if rid == "metabolic":
            from agentic_core.organism.biobus import biobus
            ctx = biobus.organism_context(_cfg_num(cfg.get("metabolic_load"), 0.3, float))
            return {"resource": "metabolic", "ran": "/api/v1/organism/status",
                    "composite_health": ctx.get("composite_health"), "mode": ctx.get("mode"),
                    "metabolic": ctx.get("metabolic"),
                    "output": json.dumps({"metabolic": ctx.get("metabolic"), "mode": ctx.get("mode"),
                                          "composite_health": ctx.get("composite_health")}, default=str)[:400]}
        if rid == "circadian":
            from agentic_core.organism.biobus import biobus
            ctx = biobus.organism_context(0.3)
            circ = ctx.get("circadian") or {}
            return {"resource": "circadian", "ran": "/api/v1/organism/status",
                    "cycle": circ.get("cycle"), "is_peak_focus": circ.get("is_peak_focus"),
                    "output": json.dumps(circ, default=str)[:400] or "circadian phase read"}
        if rid == "sovereign_evolution":
            # the REAL Sovereign-Evolution Office state (last cycle / roadmap) — a bounded reading, NOT a
            #   full self-improvement cycle (which would proliferate proposals on every composition run).
            from agentic_core.api.sovereign_evolution import office_status
            st = await office_status()
            return {"resource": "sovereign_evolution", "ran": "/api/v1/sovereign-evolution/status",
                    "last_cycle": st.get("last_cycle") if isinstance(st, dict) else None,
                    "output": (json.dumps(st, default=str)[:500] if isinstance(st, dict) else str(st)[:500])}
        # Enterprise/org layer — when composed, each runs its REAL engine/reading (bounded, no state
        #   proliferation): live treasury · the genuine tiered-governance verdict for the objective · the
        #   real Products Catalogue (matched to the objective) · a real Build-to-Order blueprint.
        if rid == "capital_fund":
            #  W1751 (FU-2035) - THE FUND'S TOTALS, AND THE PORTFOLIO ONLY AS THE PERSON COMPOSING. The portfolio was read
            #  as no account, so by_domain summed every allocation's domain word, whoever asked for it, into what a
            #  composition returned. With sign-in on it is read as the composer (W1701's own scope: their allocations
            #  only), and not at all for a run that holds no person; with sign-in off, as before (one person's fund).
            from agentic_core.api.capital_fund import fund_status, fund_portfolio
            from agentic_core.auth.core import auth_enabled as _signed1751
            _by1751 = _composer1752()
            s = await fund_status(user=_by1751)
            p = (await fund_portfolio(user=_by1751)) if (_by1751 is not None or not _signed1751()) else None
            _fig1751 = {"available": s.get("available"), "allocated": s.get("allocated"),
                        "utilisation_pct": s.get("utilisation_pct")}
            if p is not None:
                _fig1751["by_domain"] = p.get("by_domain")
            return {"resource": "capital_fund", "ran": "/api/v1/fund/status",
                    "total_capital": s.get("total_capital"), "available": s.get("available"),
                    "allocated": s.get("allocated"), "utilisation_pct": s.get("utilisation_pct"),
                    "fund_health": s.get("fund_health"),
                    "allocation_count": p.get("allocation_count") if p is not None else None,
                    **({"portfolio_basis": ("the fund's figures are the whole fund's; the allocations counted and "
                                            "summed by domain are yours only, as the server read your sign-in"
                                            if _by1751 is not None else
                                            "the fund's figures are the whole fund's; no person composed this run, so "
                                            "no allocation is counted or summed for it")} if _signed1751() else {}),
                    "output": json.dumps(_fig1751, default=str)[:400]}
        if rid == "change_control":
            # the REAL tiered-governance verdict for the objective (classification + the live organism gate),
            #   WITHOUT persisting a change record (no proliferation on every composition run).
            from agentic_core.api.change_control import _determine_tier
            from agentic_core.organism.immune import immune
            from agentic_core.organism.biobus import biobus
            tier = _determine_tier(str(cfg.get("change_type") or "feature"), str(objective))
            # W494 (refutation) — this is a SECOND writer of the very verdict change_control.py was
            # fixed for, and it was left reading the BLENDED composite with a 1.0 default: the blend is
            # held up by a defaulted self-healing term and an only-rising simulator, so its floor is
            # the pass mark and this row granted "auto-approved" while measured health was 0.0. It
            # decides on the measured score, with a third state when nothing was measured.
            _ctx_cc = biobus.organism_context(0.3) or {}
            health = _ctx_cc.get("composite_health_measured_only")
            threat = immune.status().get("threat_level", "NOMINAL")
            _decidable = health is not None
            #  W3000 review 1 (F2; OD-O1) - this row said "auto-approved" for a healthy LOW change and "queued for AI
            #  review" for the rest: Change Control approves nothing automatically now, and a review only recommends.
            #  Every tier waits for a person; the LOW-tier rule's view is a recommendation
            verdict = ("blocked (human escalation)" if tier == "CRITICAL"
                       else "not assessable (nothing measured)" if not _decidable
                       else "held for a person (the LOW-tier rule recommends approval)" if (
                           tier == "LOW" and float(health) >= 0.6 and threat in ("NOMINAL", "ELEVATED"))
                       else "held for a person (a review only recommends)")
            return {"resource": "change_control", "ran": "/api/v1/cca/submit (assess · not persisted)",
                    "impact_tier": tier, "verdict": verdict,
                    # W494 (refutation) — float(None) raises on the not-assessable path, and the key was
                    # named for a figure that is now explicitly the MEASURED part of the composite
                    "organism_health_measured_only": (None if health is None else round(float(health), 3)),
                    "organism_health_measured_weight": _ctx_cc.get("composite_health_measured_weight"),
                    "organism_health_basis": _ctx_cc.get("composite_health_basis"),
                    "immune_threat": threat,
                    "output": (f"Governance: tier {tier} → {verdict} (measured organism health "
                               f"{'not measured' if health is None else round(float(health), 3)} over "
                               f"{float(_ctx_cc.get('composite_health_measured_weight') or 0):.0%} of the "
                               f"composite's weight, immune {threat}).")}
        if rid == "products_catalogue":
            from agentic_core.catalog.api import list_products, served_products
            ps = served_products()                           # W470 — never rank a legacy archive as a match
            obj_tokens = {w for w in str(objective).lower().replace(",", " ").split() if len(w) > 3}
            def _score(p):
                hay = (str(p.get("name", "")) + " " + str(p.get("category", "")) + " "
                       + " ".join(p.get("features", []) or [])).lower()
                return sum(1 for t in obj_tokens if t in hay)
            ranked = sorted(ps, key=_score, reverse=True)
            top = [{"slug": p["slug"], "name": p["name"], "tier": p.get("tier"), "match": _score(p)}
                   for p in ranked[:5]]
            return {"resource": "products_catalogue", "ran": "/api/v1/catalog/products",
                    "total_products": len(ps), "registered_directories": len(list_products()), "top_matches": top,
                    "output": json.dumps(top, default=str)[:400]}
        if rid == "build_to_order":
            from agentic_core.catalog.bto import configure_bto, BTOConfigureRequest
            from agentic_core.catalog.api import served_products
            slugs = _csv(cfg.get("product_resources")) or [p["slug"] for p in served_products()[:2]]   # W470
            comps = _csv(cfg.get("components")) or ["vsb", "csuite"]
            bp = await configure_bto(BTOConfigureRequest(
                entity_name=str(cfg.get("entity_name") or objective)[:80],
                product_resources=slugs, components=comps))
            return {"resource": "build_to_order", "ran": "/api/v1/bto/configure",
                    "blueprint_id": bp.get("blueprint_id"), "resource_count": bp.get("resource_count"),
                    "component_count": bp.get("component_count"),
                    "output": json.dumps({"resource_count": bp.get("resource_count"),
                                          "component_count": bp.get("component_count"),
                                          "components": list((bp.get("components") or {}).keys())},
                                         default=str)[:400]}
        # The last prompt-only registry resources — each now runs its REAL engine/reading when composed
        #   (bounded, side-effect-free), completing the "every composed resource runs its genuine logic"
        #   claim across the whole catalogue.
        if rid == "compliance":
            from agentic_core.api.compliance import check as compliance_check, ComplianceCheck
            r = await compliance_check(ComplianceCheck(
                subject=str(cfg.get("subject") or objective), domain=domain,
                jurisdiction=str(cfg.get("jurisdiction") or "UK / London")))
            verdicts = r.get("verdicts") or []
            return {"resource": "compliance", "ran": "/api/v1/compliance/check",
                    "overall": r.get("overall") or r.get("status"),
                    "frameworks_checked": len(verdicts),
                    "output": json.dumps({"overall": r.get("overall") or r.get("status"),
                                          "verdicts": [{v.get("framework", "?"): v.get("status")} for v in verdicts]},
                                         default=str)[:500]}
        if rid == "truth_consensus":
            # real reputation-weighted consensus over the USER-CONFIGURED claims — honestly skips
            #   (→ generic stage) when no claims are configured, like the studio's no-series skip.
            raw = cfg.get("claims")
            # §7 (W495, FU-123, S4.9) - every claim was given a CONSTANT confidence=0.8 and
            # reputation=0.8, and the resource's DECLARED shape (a list of {claim, confidence,
            # reputation}) was split as bare CSV with the supplied figures discarded. The verdict
            # therefore never depended on the claims: at the default 0.85 threshold nothing can be
            # accepted, and at 0.8 or below everything is. The declared shape is honoured when it is
            # given, and where only text is supplied the run says the confidence was NOT supplied and
            # reports the consensus as not assessable rather than as a verdict over measured claims.
            _parsed, _text_only = [], 0
            _items = raw if isinstance(raw, list) else _csv(raw)
            for _x in _items:
                if isinstance(_x, dict) and str(_x.get("claim") or "").strip():
                    _parsed.append({"claim": str(_x["claim"]).strip(),
                                    "confidence": float(_x.get("confidence", 0.8) or 0.8),
                                    "reputation": float(_x.get("reputation", 0.8) or 0.8),
                                    "supplied": True})
                elif str(_x).strip():
                    _text_only += 1
                    _parsed.append({"claim": str(_x).strip(), "confidence": 0.8, "reputation": 0.8,
                                    "supplied": False})
            if not _parsed:
                return None
            from agentic_core.api.collective import consensus as consensus_ep, ConsensusRequest, Claim
            _thr = _cfg_num(cfg.get("threshold"), 0.85, float)
            r = await consensus_ep(ConsensusRequest(
                claims=[Claim(claim=_c["claim"], confidence=_c["confidence"],
                              reputation=_c["reputation"]) for _c in _parsed[:8]],
                threshold=_thr))
            # a run where NO claim carried a supplied confidence is decided entirely by the threshold
            # against a constant, which is not an assessment of the claims
            _assessable = any(_c["supplied"] for _c in _parsed[:8])
            _basis = ("reputation-weighted consensus over the confidences supplied with the claims"
                      if _assessable else
                      f"NOT ASSESSABLE - no claim carried a confidence, so each was given the constant "
                      f"0.8 and the outcome is decided by the threshold ({_thr}) against that constant, "
                      f"not by the claims. Supply claims as {{claim, confidence, reputation}} to have "
                      f"them weighed.")
            return {"resource": "truth_consensus", "ran": "/api/v1/collective/consensus",
                    "claims": r.get("claims"),
                    "accepted": (r.get("accepted") if _assessable else None),
                    "accepted_measured": _assessable,
                    "claims_with_supplied_confidence": sum(1 for _c in _parsed[:8] if _c["supplied"]),
                    "consensus_basis": _basis,
                    "method": r.get("method"),
                    "output": json.dumps(
                        {"accepted": (r.get("accepted") if _assessable else "not assessable"),
                         "of": r.get("claims"), "threshold": r.get("threshold"),
                         "basis": _basis}, default=str)[:600]}
        if rid == "mega_project":
            from agentic_core.api.mega_project import synthesise as mega_synthesise, SynthesiseRequest as MegaReq
            r = await mega_synthesise(MegaReq(concept=str(cfg.get("concept") or objective), domain=domain))
            #  W836 - the engine returns its text as "deliverable"; reading other keys filed a JSON dump as the output
            out = r.get("deliverable") or {k: v for k, v in r.items() if k != "posture"}
            return {"resource": "mega_project", "ran": "/api/v1/mega-project/synthesise",
                    "synthesis_id": r.get("synthesis_id"),
                    "output": (out if isinstance(out, str) else json.dumps(out, default=str))[:600]}
        if rid == "omnimedia":
            # live output-formats reading — the REAL producible formats vs the honest not-yet catalogue.
            from agentic_core.api.deliverables import output_formats
            r = await output_formats()
            live = r.get("live") or r.get("formats") or []
            catalogue = r.get("catalogue_not_yet_produced") or []
            return {"resource": "omnimedia", "ran": "/api/v1/deliverables/output-formats",
                    "live_formats": live, "catalogue_not_yet_produced": catalogue,
                    "output": json.dumps({"live": live, "not_yet_produced": catalogue}, default=str)[:500]}
        if rid == "federation_mesh":
            # live mesh status — real consensus/health classes; peers honestly flagged simulated
            #   in a single-node deployment.
            from agentic_core.api.mesh import mesh_status
            r = await mesh_status()
            return {"resource": "federation_mesh", "ran": "/api/v1/mesh/status",
                    "operational": r.get("operational"), "node_id": r.get("node_id"),
                    "output": json.dumps({k: r.get(k) for k in ("operational", "consensus", "health", "posture")},
                                         default=str)[:500]}
        if rid == "native_orchestrator":
            from agentic_core.ai.gateway import run_admitted
            _agent651 = str(cfg.get("agent") or "fabric-composition")
            _halt651, _tk2909 = _stage_admit("native_orchestrator", _agent651)      # W651 (FU-683); W2909
            if _halt651:
                return _halt651
            from agentic_core.ai import data_class as _dc899
            #  W1242c - nothing is declared when the religious-content screen flags the stage's prompt or the run's
            #  objective, so the stage is served on the platform, and its row says why
            from agentic_core.religious_domain.subject_screen import class_unless_religious as _cur1242c
            #  W1682 - (FU-1947) by the one rule, whole: the run's domain by its name or its own words, then the
            #  religious-content, children's-stage and care-and-health screens over the prompt, the objective and it
            _cls1242c = _cur1242c("person_entered", cfg.get("prompt"), objective, domain=(domain or ""))
            with _dc899.declared(_cls1242c["data_class"]):    # W899 (FU-610) - what a person typed or saved in a design
                res = await run_admitted(_tk2909, "complete", str(cfg.get("prompt") or objective),
                                                  agent=str(cfg.get("agent") or "fabric-composition"),
                                                  prefer_external=bool(cfg.get("prefer_external", False)),
                                                  prefer=str(cfg.get("model") or "auto"),
                                                  #  W641 - the run's objective is the person's; a saved
                                                  #  design prompt is not passed off as theirs
                                                  user_text=(objective or None))
            return {**_reply_evidence(res.get('served_by')), "resource": "native_orchestrator", "ran": "/api/v1/native-ai/complete",
                    "governance_checkpoint": _stage_checkpoint(_agent651, res.get("output")),
                    "served_by": res.get("served_by"), "is_external": res.get("is_external"),
                    "output": (res.get("output") or "")[:600],
                    #  W1507 - a stage that asked for an external model says where the in-house model stood
                    **({"prefer_external": res["prefer_external"]} if res.get("prefer_external") else {}),
                    **({"kept_in": _cls1242c["kept_in"]} if _cls1242c["kept_in"] else {})}   # W1242c - why it stayed
        if rid == "native_ensemble":
            from agentic_core.ai.gateway import run_admitted
            #  W836 - the gates its siblings run: the declared /native-ai/ensemble route gates, and so does the
            #  native_orchestrator stage above (W651); this branch reached the orchestrator with neither
            _halt836, _tk2909 = _stage_admit("native_ensemble", "fabric-ensemble")      # W2909 - admitted
            if _halt836:
                return _halt836
            res = await run_admitted(_tk2909, "ensemble", str(cfg.get("prompt") or objective),
                                              agent="fabric-ensemble", models=_csv(cfg.get("models")) or None,
                                              synthesize=bool(cfg.get("synthesize", True)),
                                              user_text=(objective or None))      # W836 - the person's words
            members = res.get("members") or []
            # synthesis when >1 member produced; else fall back to the single member's output
            out = (res.get("synthesis") or {}).get("output") or ""
            if not out:
                out = next((m.get("output", "") for m in members if m.get("output")), "")
            return {**_reply_evidence(), "resource": "native_ensemble", "ran": "/api/v1/native-ai/ensemble",
                    "governance_checkpoint": _stage_checkpoint("fabric-ensemble", out),        # W836
                    "models_run": res.get("models_run"), "members": len(members),
                    "served_by": ",".join(sorted({str(m.get("served_by")) for m in members if m.get("served_by")})),
                    "output": out[:600]}
        # §7 musculoskeletal facilities — each runs its REAL engine when composed, now driven by the
        #   OWNED native swarm (§6). Reactor + Factory previously streamed via the legacy external-first
        #   cascade; their shared native-driven runners are reused here so a composition runs the genuine
        #   engine with in-house provenance.
        if rid == "reactor":
            # the §7 composite Reactor = Incubator (evolution) + Experimentation (what-if) + Studio
            #   (analytics over the real fitness) — the vision's definition, run as one on the swarm.
            from agentic_core.api.products import run_reactor_composite
            r = await run_reactor_composite(
                subject=str(cfg.get("subject") or objective), domain=domain,
                variants=_cfg_num(cfg.get("variants"), 3, int),
                temperature=_cfg_num(cfg.get("temperature"), 0.7, float),
                mutation=_cfg_num(cfg.get("mutation"), 0.5, float),
                iterations=_cfg_num(cfg.get("iterations"), 1, int),
                scenarios=_csv(cfg.get("scenarios")) or None)
            return {**_reply_evidence(r['served_by']), "resource": "reactor", "ran": "/api/v1/reactor/composite", "served_by": r["served_by"],
                    "sub_facilities": r["sub_facilities"], "generations_run": r["evolution"]["generations_run"],
                    "scenarios_run": r["experimentation"]["scenarios_run"],
                    "studio_dimensions": (r["studio"] or {}).get("dimensions"),
                    # W495 (FU-127, S8.0) — the composite says how many variants were SCORED and, when
                    # none was, why there is no chart and no winner. This row dropped both, so the card
                    # showed "N generations" beside nothing and the absence read as a rendering gap.
                    "variants_scored": r["evolution"]["variants_scored"],
                    "evolution_scored": r["evolution"]["scored"],
                    "studio_basis": r.get("studio_basis") or "",
                    "output": (r["evolution"]["winner"] or r["experimentation"]["comparison"] or "")[:600]}
        if rid == "factory":
            from agentic_core.api.products import run_factory_produce
            prod = await run_factory_produce(name=str(cfg.get("name") or objective)[:80],
                                             product_type=str(cfg.get("product_type") or "business_model"),
                                             domain=domain, description=str(cfg.get("brief") or objective)[:500],
                                             prefer=str(cfg.get("model") or "auto"))
            if prod.get("refused") and prod.get("trusted") is not False:          # W2909 - the gate refused it
                return _stage_refused("factory", prod.get("governance_checkpoint") or {})
            return {**_reply_evidence(prod['served_by']), "resource": "factory",
                    "ran": "/api/v1/factory/produce", "served_by": prod["served_by"],
                    "governance_checkpoint": prod.get("governance_checkpoint"),            # W2909
                    "is_external": prod["is_external"], "product_type": str(cfg.get("product_type") or "business_model"),
                    "output": (prod["output"] or "")[:600]}
        if rid == "resource_optimizer":
            from agentic_core.api.optimizer import allocate, AllocateRequest
            req_map = cfg.get("requirements")
            if not isinstance(req_map, dict) or not req_map:
                req_map = {"CPU": 4, "RAM": 1024}
            r = await allocate(AllocateRequest(domain=domain, requirements=req_map,
                                               tier=str(cfg.get("tier") or "standard")))
            # W492 (FU-183/S4.21) — the allocation's own qualifiers reach the composition surface: which
            # domain it actually applied to, whether the tier was a declared one, and that the share is
            # computed rather than held. They used to survive only inside the truncated `output` blob.
            _alloc = r.get("allocation") or {}
            # W492 (refutation) - a QUEUED result has NO allocation at all, and this handler returned
            # normally, so the W491 outcome layer stamped it "produced ... ran its engine and produced
            # this output". A request that was not executed produced nothing: it is reported as an error
            # outcome so every counter and every surface says so.
            if not _alloc:
                return {"resource": "resource_optimizer", "ran": "/api/v1/optimizer/allocate",
                        "error": (f"not executed: {r.get('status')}"
                                  + (f" - {r.get('queue_basis') or r.get('reason') or ''}" if
                                     (r.get('queue_basis') or r.get('reason')) else "")),
                        "posture": r.get("posture"),
                        "tier_requested": r.get("tier_requested"), "tier_applied": r.get("tier_applied"),
                        "tier_recognised": r.get("tier_recognised"),
                        "allocation_status": r.get("status"),
                        "output": (json.dumps({k: v for k, v in r.items() if k not in ("note",)})[:600])}
            return {"resource": "resource_optimizer", "ran": "/api/v1/optimizer/allocate",
                    "posture": r.get("posture"), "simulated_capacity": r.get("simulated_capacity"),
                    "allocated_domain": _alloc.get("domain"),
                    "tier_requested": _alloc.get("tier_requested") or r.get("tier_requested"),
                    "tier_applied": _alloc.get("tier_applied") or r.get("tier_applied"),
                    "tier_recognised": (_alloc.get("tier_recognised") if _alloc
                                        else r.get("tier_recognised")),
                    "allocation_status": _alloc.get("status") or r.get("status"),
                    "output": (json.dumps({k: v for k, v in r.items() if k not in ("note",)})[:600])}
        if rid == "digital_twin":
            # the §7 Simulator: forward-simulate a system under a scenario on the native swarm — genuine
            #   in-house cognition (no fabricated telemetry; honestly a model-driven simulation narrative).
            from agentic_core.ai.gateway import run_admitted
            system = str(cfg.get("system") or objective)[:200]
            scenario = str(cfg.get("scenario") or "baseline operation")[:200]
            prompt = (f"You are a digital-twin simulator. System under twin: {system} (domain {domain}). "
                      f"Forward-simulate the scenario: {scenario}.\n## State Trajectory (t0→tN)\n"
                      "## Emergent Behaviour\n## Stress / Failure Points\n## Recommended Setpoints")
            _halt651, _tk2909 = _stage_admit("digital_twin", "digital-twin")      # W651 (FU-683); W2909
            if _halt651:
                return _halt651
            res = await run_admitted(_tk2909, "complete", prompt, agent="digital-twin",
                                              prefer=str(cfg.get("model") or "auto"),
                                              user_text=(objective or None))   # W651 (FU-675)
            #  W645 (FU-644) - no "ran": the twin's own route is not called here, so it is not named as run
            return {**_reply_evidence(res.get('served_by')), "resource": "digital_twin", "served_by": res.get("served_by"),
                    "governance_checkpoint": _stage_checkpoint("digital-twin", res.get("output")),
                    "invoked": "orchestrator.complete with a simulator persona - /api/v1/twin/simulate was NOT called",
                    "is_external": bool(res.get("is_external")), "scenario": scenario,
                    "output": (res.get("output") or "")[:600]}
        if rid == "generator":
            # the §7 Generator: produce ONE targeted artefact in a chosen format on the native swarm.
            from agentic_core.api.products import run_generator
            #  W1195b - the Generator's own refusal (an explicit ask for a reserved document in its words) is this
            #  stage's, whole, with its status, and nothing is offered as output. Uncaught, it was the handler's
            #  error, cut at 160 characters and counted as raised. A composition's run reads the same words (its
            #  usage area, which is this stage's domain, among them) before any stage is built, so this is met by
            #  an in-process call: the swarm cascade's fabric requisition, or a caller of this handler
            try:
                g = await run_generator(artefact_type=str(cfg.get("artefact_type") or "content"),
                                        spec=str(cfg.get("spec") or objective), domain=domain,
                                        fmt=str(cfg.get("format") or "markdown"),
                                        prefer=str(cfg.get("model") or "auto"))
            except HTTPException as _e1195b:
                return {"resource": "generator", "ran": "/api/v1/generator/produce", "refused": True,
                        "status": _e1195b.status_code, "detail": _e1195b.detail, "output": None}
            if g.get("refused") and g.get("trusted") is not False:                # W2909 - the gate refused it
                return _stage_refused("generator", g.get("governance_checkpoint") or {})
            return {**_reply_evidence(g['served_by']), "resource": "generator", "ran": "/api/v1/generator/produce",
                    "governance_checkpoint": g.get("governance_checkpoint"),               # W2909
                    "artefact_type": g["artefact_type"], "format": g["format"],
                    "served_by": g["served_by"], "is_external": g["is_external"],
                    "output": (g["output"] or "")[:600]}
        if rid == "synthesis_studio":
            # the §7 Laboratory: run the genuine concept→commercialisation cascade (compose-mode — no VSB
            #   spawn), on the native swarm. max_stages bounds how many of the 9 stages run.
            from agentic_core.api.synthesis_studio import run_lab_cascade
            r = await run_lab_cascade(challenge=str(cfg.get("brief") or objective),
                                      realm=str(cfg.get("realm") or "enterprise"), domain=domain,
                                      solution_name=str(cfg.get("solution_name") or ""),
                                      max_stages=_cfg_num(cfg.get("max_stages"), 3, int))
            sb = ",".join(sorted(r["served_by"].keys())) or "native"
            out = r["stages"].get("solution_concept") or next(iter(r["stages"].values()), "")
            #  W672 - this named the Studio's HTTP route as what ran. What ran is the function above, which
            #  composes the stages and saves no entity; the route is retired and was never called from here.
            return {**_reply_evidence(sb), "resource": "synthesis_studio", "ran": "run_lab_cascade (the laboratory cascade; no entity is saved)",
                    "stages_run": r["stages_run"], "served_by": sb, "output": (out or "")[:600]}
        if rid == "studio":
            # the §7 Studio: deterministic 2D/3D analytics + insight over a REAL configured data series.
            #   Honestly skips (returns None → generic stage) when no numeric series is configured.
            series = cfg.get("series")
            if not isinstance(series, list) or not series:
                return None
            from agentic_core.api.products import reactor_studio, StudioRequest, StudioPoint
            pts = []
            for p in series:
                if isinstance(p, dict) and p.get("label") is not None and p.get("value") is not None:
                    pts.append(StudioPoint(label=str(p["label"]), value=float(p["value"]),
                                           z=(float(p["z"]) if p.get("z") is not None else None)))
            if not pts:
                return None
            r = await reactor_studio(StudioRequest(title=str(cfg.get("title") or objective)[:120], domain=domain,
                                                   chart_type=str(cfg.get("chart_type") or "bar"), series=pts))
            return {"resource": "studio", "ran": "/api/v1/reactor/studio", "dimensions": r.dimensions,
                    "analytics": r.analytics, "output": (r.insight or json.dumps(r.analytics))[:600]}
        if rid == "native_swarm":
            from agentic_core.ai.gateway import run_admitted
            raw = cfg.get("stages")
            if isinstance(raw, str) and raw.strip():
                stages = [{"role": "stage", "instruction": s.strip()} for s in raw.splitlines() if s.strip()]
            elif isinstance(raw, list) and raw:
                stages = [s if isinstance(s, dict) else {"role": "stage", "instruction": str(s)} for s in raw]
            else:
                stages = [{"role": "synthesist", "instruction": f"Advance the objective: {objective}"}]
            #  W674 (P3.31 clause 6) - the ceiling on a composed swarm's OWN stages: a single composition
            #  stage could carry any number of them. Not run, and said so - an `error`, as a refused gate is.
            from agentic_core.api.instrument_cell import MAX_STAGES as _cap673, MAX_STAGES_BASIS as _capb673
            if len(stages) > _cap673:
                return {"resource": "native_swarm",
                        "error": (f"stage ceiling: this swarm is configured with {len(stages)} stages and a run "
                                  f"attempts at most {_cap673} ({_capb673}); nothing was run")}
            _agent651 = str(cfg.get("agent") or "fabric-swarm")
            _halt651, _tk2909 = _stage_admit("native_swarm", _agent651)      # W651 (FU-683); W2909
            if _halt651:
                return _halt651
            res = await run_admitted(_tk2909, "swarm", str(cfg.get("agent") or "fabric-swarm"), stages,
                                           context=str(cfg.get("context") or objective),
                                           user_text=(objective or None))
            # W509 (FU-009) — third site of the same credit: stage one stood for the whole nested
            # cascade, and this return feeds the fabric_resource outcome row that routing reads.
            _sb = [str(t.get("served_by")) for t in (res.get("trace") or []) if t.get("served_by")]
            return {**_reply_evidence(), "resource": "native_swarm", "ran": "/api/v1/resources/swarm/run",
                    "governance_checkpoint": _stage_checkpoint(_agent651, res.get("final")),
                    "stages_run": len(stages), "served_by": (_sb[0] if _sb else "native"),
                    "served_by_all": sorted(set(_sb)) or None,
                    "output": (res.get("final") or "")[:600]}
    except Exception as e:
        return {"resource": rid, "error": str(e)[:160]}
    return None


# W491 (FU-159) — a requisition must say WHAT HAPPENED, not merely which route shares the logic. Two facts
# hold for every handler above: it is called IN-PROCESS (no HTTP request is made), and eight of the twelve
# tree-eligible ones only READ platform state already there — they execute no facility for the mission.
# Classified from what each handler does when read (a read returns existing state; a query scores existing
# records against the objective; a run executes an engine and yields a new output), never from its name.
_STATUS_READ_RESOURCES = frozenset({
    "immune", "self_healing", "metabolic", "circadian", "sovereign_evolution",
    "capital_fund", "federation_mesh", "omnimedia",
})
_QUERY_RESOURCES = frozenset({"products_catalogue", "change_control"})
# W491 (refutation) — build_to_order was classified facility_run because facility_run is the DEFAULT, and a
# default is not a reading. Its handler calls configure_bto, whose own note says it "provisions, activates
# and integrates" nothing: it composes a DESIGN BLUEPRINT from the catalogue. That is a fourth thing.
_BLUEPRINT_RESOURCES = frozenset({"build_to_order"})
#  W645 (FU-644, ledger v14 R4) - A FIFTH THING: A PERSONA PROMPT. The composed Digital Twin handler sends one
#  prompt ("You are a digital-twin simulator ... forward-simulate the scenario") to the orchestrator. It was
#  classed facility_run by default and its row said it "ran its engine" and named /api/v1/twin/simulate, a
#  route this handler never calls. What it produces is a narrative a model (or the floor) wrote for a persona.
_NARRATIVE_RESOURCES = frozenset({"digital_twin"})
# Reads that are not free: biobus.organism_context() calls _update_atp(), so reading the organism context
# ADVANCES the ATP simulator. The reading is still a reading, and the cost is said rather than hidden.
_READ_SIDE_EFFECTS = {
    "metabolic": "reading the organism context advances the ATP simulator (the read is not free)",
    "circadian": "reading the organism context advances the ATP simulator (the read is not free)",
    #  W694 - four handlers read the organism context. Two are reads and are above. The nervous system is an
    #  ENGINE RUN and says this cost in its own declaration below (what a facility run persists); listing it
    #  here too overrode that fuller sentence. Change control is a QUERY, which otherwise reads "nothing was
    #  persisted" - so its cost is said here. The guard reads the handler's own source for every branch that
    #  makes the call and requires the cost to be said in one of the two places.
    "change_control": "reading the organism context advances the ATP simulator (the read is not free)",
}
#  P3.31 clause 2 - WHAT A FACILITY RUN PERSISTS, declared only where the engine's own function was read. The
#  word is the contract's: "records" (it writes a record), "side_effect" (it changes live state and writes no
#  store), "nothing". A facility run that is NOT in this table reads "not_declared" in its contract: nobody has
#  read what its engine writes, and that is said rather than defaulted to "nothing".
_ENGINE_WRITES_NO_STORE = ("its engine function writes no store of its own; what the completion layer keeps "
                           "about each call is not declared here")
_NOTHING_STARTS = "the fabric has no handler for it, so composing it starts no engine and nothing is written"
_SCIENCE_RUN_KEPT = ("it keeps the run with its manifest in the composer's own Science store (science/runs.py); a "
                     "refused, held or not-admitted run keeps nothing")
_FACILITY_PERSISTS = {
    "genome": ("records", "it saves a genome record on every run, including a run that encoded nothing"),
    "gaas_v5": ("records", "the gate writes each interception to the UEG audit log, as its own route states"),
    "nervous_system": ("side_effect", "it fires a nervous signal into the live event field and reads the organism "
                                      "context, which advances the ATP simulator; this handler writes no store"),
    "factory": ("nothing", _ENGINE_WRITES_NO_STORE),
    "generator": ("nothing", _ENGINE_WRITES_NO_STORE),
    "incubator": ("nothing", _ENGINE_WRITES_NO_STORE),
    "vsb_spawn": ("nothing", _NOTHING_STARTS),
    "sandbox": ("nothing", "the fabric's handler refuses it and starts nothing: a loop_sandbox_build job runs it, and "
                           "keeps its specification and result with the job (W2008)"),
    "genesis_establish": ("nothing", _NOTHING_STARTS),
    #  G86 - composing starts nothing; the job's own runner is what writes, and what it writes is raised above
    "protocol_a2a_task": ("nothing", _NOTHING_STARTS),
    "protocol_agui_run": ("nothing", _NOTHING_STARTS),
    "protocol_acp_turn": ("nothing", _NOTHING_STARTS),
    "migration_reader_delimited": ("nothing", _NOTHING_STARTS),
    "migration_reader_xlsx": ("nothing", _NOTHING_STARTS),
    "migration_reader_json": ("nothing", _NOTHING_STARTS),
    "migration_reader_xml": ("nothing", _NOTHING_STARTS),
    "migration_reader_email": ("nothing", _NOTHING_STARTS),
    "migration_reader_calendar": ("nothing", _NOTHING_STARTS),
    "migration_reader_pdf": ("nothing", _NOTHING_STARTS),
    "migration_reader_docx": ("nothing", _NOTHING_STARTS),
    "migration_reader_zip": ("nothing", _NOTHING_STARTS),
    "migration_reader_sqlite": ("nothing", _NOTHING_STARTS),         # G24 (BM-14, W3115 in part)
    #  G40 (W2327, W3014) - what each Science branch keeps (science/enquiry.py, runs.py, verify.py read)
    "science_enquiry": ("records", ("it keeps the enquiry and the retrieval's records in the composer's own Science "
                                    "store (one hold of that file's lock); a held or refused screen keeps nothing")),
    "science_verify": ("nothing", ("it computes the levels and keeps nothing; a level A lookup goes only through the "
                                   "scholarly egress gate, which counts the request")),
    "science_review": ("nothing", _NOTHING_STARTS),
    "science_statistics": ("records", _SCIENCE_RUN_KEPT),
    "science_modelling": ("records", _SCIENCE_RUN_KEPT),
    "science_engine_discrete_event": ("records", _SCIENCE_RUN_KEPT),
    "science_engine_optimisation": ("records", _SCIENCE_RUN_KEPT),
    "science_engine_symbolic": ("records", _SCIENCE_RUN_KEPT),
}
#  W835 (FU-910) - THE OTHER FORTY-SIX, each declared from its engine function as read, from this module's dispatch
#  down to the writes its domain helpers make. What the completion layer keeps (the gateway, the orchestrator, the
#  outcome store, the work budget, and the shared AI wrapper's own quality and audit bookkeeping) stays outside the
#  declaration, as _ENGINE_WRITES_NO_STORE says. A resource that both writes and changes live state is "records",
#  and its sentence names the rest.
_QMS_SEALS = ("its own QMS gate seals a quality record in the document-control registry and logs the compliance "
              "screen to the UEG audit log on every run, including a floor-served run the gate could not assess; it "
              "also fires a QMS signal")
_CHECKPOINTED = ("its engine is the completion layer itself; this handler chains each completed run's governance "
                 "checkpoint to the UEG audit log (a refused pre-gate is logged as a halt) and writes no store of its own")
_SCHOLAR_QUEUED = ("whenever a model composes it - not the floor, and not a refusal by the constitutional gate - the "
                   "composed text is queued for a named scholar's review, unless that exact text is already queued or "
                   "the tool's queue is full; on the floor, and on a refusal, nothing is written")
_FACILITY_PERSISTS.update({
    #  intelligence engines and route functions: one or more completion calls, no write of their own
    "bdp": ("nothing", _ENGINE_WRITES_NO_STORE),
    "spi": ("nothing", _ENGINE_WRITES_NO_STORE),
    "apie": ("nothing", _ENGINE_WRITES_NO_STORE),
    "ddpie": ("nothing", _ENGINE_WRITES_NO_STORE),
    "nexus": ("nothing", _ENGINE_WRITES_NO_STORE),
    "mjm": ("nothing", _ENGINE_WRITES_NO_STORE),
    "cognitive_cascade": ("nothing", _ENGINE_WRITES_NO_STORE),
    "mega_project": ("nothing", _ENGINE_WRITES_NO_STORE),
    "synthesis_studio": ("nothing", _ENGINE_WRITES_NO_STORE + "; composed here it runs the lab cascade, which saves "
                                                              "no entity"),
    "native_ensemble": ("records", _CHECKPOINTED),          # W836 - it runs the gates now, so it writes the checkpoint
    "resource_optimizer": ("nothing", ("it builds a fresh optimiser for each call and holds the pool, the computed share "
                                       "and any queued task on that instance, which is discarded with the response; it "
                                       "makes no completion call and writes nothing")),
    "compliance": ("nothing", ("a deterministic screen: its rules and its halal, UK-legal, ethical and gaas.v5 checks "
                               "compute verdicts and write nothing; the certificate store is only read, and it makes "
                               "no completion call")),
    #  product engines that call the QMS gate themselves
    "petri_dish": ("records", _QMS_SEALS),
    "experimentation": ("records", _QMS_SEALS),
    "studio": ("records", "with a configured series, " + _QMS_SEALS + "; with none, the handler declines and nothing "
                                                                      "runs"),
    "reactor": ("records", ("its experimentation stage seals a QMS quality record and logs the compliance screen to "
                            "the UEG audit log on every run, and its studio stage does the same when a variant was "
                            "scored; its incubator stage writes nothing")),
    "genesis": ("records", ("the journey saves its own record on every run, including one the floor served throughout "
                            "or the screen blocked; it logs the gate's checkpoint and the compliance screen to the UEG "
                            "audit log, seals a QMS quality record, and stores a bill of materials only when a model "
                            "served the develop stage; composed here, it establishes nothing")),
    "native_orchestrator": ("records", _CHECKPOINTED),
    "native_swarm": ("records", _CHECKPOINTED + "; a run over the stage ceiling is refused before anything runs"),
    "truth_consensus": ("records", ("with claims configured, it appends each consensus cycle's results to the VSB UEG "
                                    "audit log, including a cycle that accepted nothing; with none, the handler "
                                    "declines and nothing runs")),
    "vsb_org_swarm": ("records", ("the org cascade files its run record, a proposed-catalogue row, the tiers' identity "
                                  "and development records and four document-control artefacts on every run, seals a "
                                  "QMS quality record and logs its governance gate, compliance screen and provenance to "
                                  "the UEG ledgers; it also fires live signals, spends ATP, and may requisition fabric "
                                  "resources that write their own")),
    #  the religion forms: a model's composition is queued for a named scholar
    "form_rel_fiqh_research": ("records", _SCHOLAR_QUEUED),
    "form_rel_hadith": ("records", _SCHOLAR_QUEUED),
    "form_rel_halal": ("records", _SCHOLAR_QUEUED),
    "form_rel_tafsir": ("records", ("it caches the sourced Arabic of each ayah not fetched before; it composes nothing and "
                                    "queues nothing (G184: no AI writes commentary on a verse)")),
})
#  the other twenty-one domain forms: each calls its form's own route function, which makes one completion call
#  through the shared AI wrapper and writes nothing of its own
_FACILITY_PERSISTS.update({_rid: ("nothing", _ENGINE_WRITES_NO_STORE) for _rid in (
    "form_law_analyse", "form_law_research", "form_law_generate",
    "form_edu_curriculum", "form_edu_lesson_plan", "form_edu_feedback", "form_edu_assessment",
    "form_care_plan", "form_care_risk_assess", "form_care_safeguarding", "form_care_handover",
    "form_sci_synthesise", "form_sci_hypothesis", "form_sci_experiment", "form_sci_literature",
    "form_emp_cv", "form_emp_cover_letter", "form_emp_interview", "form_emp_career_path", "form_emp_salary",
    "form_emp_application")})
#  W835 (FU-910) - A RESOURCE OF ANOTHER KIND WHOSE HANDLER WRITES NONETHELESS. A narrative persists nothing by its
#  kind's sentence; the digital twin's handler chains the console's governance checkpoint, as the two native handlers
#  above do, so its contract says that instead of the kind's default.
_OTHER_KIND_PERSISTS = {
    "digital_twin": ("records", ("it writes a scenario narrative from a persona prompt, and no simulator runs; this "
                                 "handler chains each completed run's governance checkpoint to the UEG audit log (a "
                                 "refused pre-gate is logged as a halt)")),
}

_KIND_PHRASE = {
    "status_read": "read platform state that was already there — no facility ran for this mission",
    "query": "assessed against records and live state already there — nothing was produced or persisted",
    "blueprint": "composed a design blueprint from the catalogue — nothing was provisioned or activated",
    "narrative": "wrote a scenario narrative from a persona prompt — no simulator or engine ran, nothing was computed",
    "facility_run": "ran its engine and produced this output",
}


def _resource_kind(rid: str) -> str:
    """status_read | query | blueprint | facility_run. Decided from what each handler DOES when read, and
    never from its name. facility_run is the fall-through, so a resource landing there by default rather
    than by reading is a defect — see _BLUEPRINT_RESOURCES for the one that did."""
    if rid in _STATUS_READ_RESOURCES:
        return "status_read"
    if rid in _QUERY_RESOURCES:
        return "query"
    if rid in _BLUEPRINT_RESOURCES:
        return "blueprint"
    if rid in _NARRATIVE_RESOURCES:
        return "narrative"
    return "facility_run"


_OUTCOME_PHRASE = {
    "produced": "ran its engine and produced this output",
    "read": "read platform state that was already there — no facility ran for this mission",
    "assessed": "assessed against records and live state already there — nothing was produced or persisted",
    "raised": "attempted, then raised before producing anything — it neither ran nor read",
    "no_calls_ran": "attempted, and every call it makes failed — it produced nothing",
    "refused": "refused by the form's own rules — nothing was produced; the form's reason is in `detail`",
    "withheld": "ran, and everything it composed was withheld — nothing is offered as its output",
    "specified": "composed a design blueprint from the catalogue — nothing was provisioned or activated",
    "narrated": "wrote a scenario narrative from a persona prompt — no simulator or engine ran, nothing was computed",
    #  W1730 (FU-1829, P3.32) - a form's answer no call served has a word of its own: it is not an engine run, so
    #  no counter of "produced" counts it, and the phrase is the one W1186's review wrote (it never says one ran)
    "not_composed": "answered by the form's own route: nothing was composed and no call served it",
}
#  W1186 (its review) - two form rows whose shared phrases would be false, stamped in _run_real_resource: a form
#  the platform's constitutional gate refused was not refused by the form's own rules, and a form's answer that no
#  call served (its provenance's word "none") ran no engine
_GATE_REFUSED_PHRASE = ("refused by the platform's constitutional gate before any resource was asked — nothing was "
                        "composed; the gate's reason is in `detail`")
_FORM_NOT_COMPOSED_PHRASE = _OUTCOME_PHRASE["not_composed"]       # W1730 - one wording, the outcome's own
#  W1195b - a resource that is not a form, refused by its own route's rules (the Generator's reading of a reserved
#  document asked for): it was not refused by "the form's own rules"
_ROUTE_REFUSED_PHRASE = ("refused by its own route's rules before anything was composed — nothing was produced; "
                         "the route's reason is in `detail`")
_OUTCOME_FOR_KIND = {"status_read": "read", "query": "assessed", "blueprint": "specified", "narrative": "narrated",
                     "facility_run": "produced"}


#  ledger v17 R4.1 - what a real resource reports about its own calls, copied onto its stored run row
_RUN_ROW_PROVENANCE = ("served_by", "served_by_map", "is_external", "calls", "failed_calls", "floor_calls",
                       "encoded", "encoding_note", "fitness_provenance")


def _resource_outcome(rid: str, r: Dict[str, Any]) -> str:
    """W491 (refutation) — `kind` says what a resource IS; it cannot say what HAPPENED. Every counter
    built on `kind` alone therefore reported a resource that RAISED as a read or as a run: the handler
    swallows exceptions into {"error": ...}, and a resource whose every call failed carries no error key
    at all. The outcome is decided here, from this run, and it is what the counters count.
    produced | read | assessed | raised | no_calls_ran."""
    if r.get("error"):
        return "raised"
    if r.get("refused"):
        return "refused"
    if rid in _FORM_BY_ID and not str(r.get("output") or "").strip():
        return "withheld"
    #  W1186 (its review) - a form whose every section the floor withheld returns the floor's marker as its text
    #  (form_rel_hadith on the floor): the marker is no output, and the withheld list says so
    if rid in _FORM_BY_ID and r.get("withheld"):
        from agentic_core.ai.native.engine import _MARKER as _floor_marker1186
        if str(r.get("output") or "").strip() == _floor_marker1186.strip():
            return "withheld"
    #  W1730 (FU-1829) - A FORM'S ANSWER NO CALL SERVED is "not_composed", never "produced". Keyed on the row's
    #  served_by "none" (_FORM_NO_SERVER): it is the provenance's own word, _form_served copies it onto every form
    #  row and every stored run row keeps served_by (_RUN_ROW_PROVENANCE), while `composed` is not carried onto the
    #  row; the routes that say "none" (the Law research route's routed answers, the child concern) say composed
    #  False beside it. Decided per run: a stored row keeps the word it was written with (nothing is rewritten).
    if rid in _FORM_BY_ID and r.get("served_by") == _FORM_NO_SERVER:
        return "not_composed"
    calls, failed = r.get("calls") or 0, r.get("failed_calls") or 0
    if calls and failed >= calls:
        return "no_calls_ran"
    return _OUTCOME_FOR_KIND.get(_resource_kind(rid), "produced")


async def _run_real_resource(rid: str, config: dict, objective: str, domain: str) -> Optional[Dict[str, Any]]:
    """The one choke point a REAL resource run passes through. Delegates to the handler, then stamps both
    halves of the truth: `kind` + `kind_phrase` (what this resource IS), `outcome` + `outcome_phrase`
    (what happened THIS run — an attempt that raised is neither a run nor a read), `endpoint` (the route
    serving the same logic — a reference, since the handler is called in-process, never evidence of a
    call) and `invocation`. The old `ran` key is not re-emitted: it read as proof of a facility run that
    no surface could back for a status read."""
    r = await _run_real_resource_handler(rid, config, objective, domain)
    if not isinstance(r, dict):
        return r
    #  W2900 - a stage whose output the policy gate never checked hands on no output: the refusal's sentence
    from agentic_core.ai.gateway import withhold_unchecked
    withhold_unchecked(r, r.get("governance_checkpoint"))
    kind = _resource_kind(rid)
    outcome = _resource_outcome(rid, r)
    r["kind"] = kind
    r["outcome"] = outcome
    r["outcome_phrase"] = _OUTCOME_PHRASE[outcome]
    #  ledger v17 R4.1 - an engine that RAN AND ENCODED NOTHING did not "produce this output": the stored row
    #  said so for a genome of ten defaults. The outcome word is unchanged (W672: the engine did run).
    if outcome == "produced" and r.get("encoded") is False:
        r["outcome_phrase"] = ("ran its engine, which encoded nothing: every value it returned is a default, "
                               "not an analysis of this objective")
    # kind_phrase describes the resource; on a failed attempt it must not describe an output
    r["kind_phrase"] = (_OUTCOME_PHRASE[outcome] if outcome in ("raised", "no_calls_ran", "refused", "withheld",
                                                                "not_composed")      # W1730 - no engine is named
                        else _KIND_PHRASE[kind])
    #  W1186 (its review) - as an engine that encoded nothing is not said to have produced its output, a form the
    #  constitutional gate refused is not said to be refused by its own rules, and a form's answer no call served
    #  is not said to have run an engine. W1730 (FU-1829) gave that answer its own word, "not_composed" (above),
    #  with the page's count and chip
    if outcome == "refused" and r.get("served_by") == _REFUSAL_GATE:
        r["outcome_phrase"] = r["kind_phrase"] = _GATE_REFUSED_PHRASE
    elif outcome == "refused" and rid not in _FORM_BY_ID:        # W1195b - a route's own refusal, never a form's
        r["outcome_phrase"] = r["kind_phrase"] = _ROUTE_REFUSED_PHRASE
    r["invocation"] = "in_process"
    if rid in _READ_SIDE_EFFECTS:
        r["side_effect"] = _READ_SIDE_EFFECTS[rid]
    if "ran" in r:
        r["endpoint"] = r.pop("ran")
    return r


# ── Assembly specifications (P3.31): a proposal a person chose to KEEP ─────────────────────────────
#  A specification is what the Instrument Cell proposed for stated requirements at the moment it was kept:
#  the objective, the requirements, the acceptance criteria, the proposed resources by id, the selection
#  rule and what was left uncovered, with who kept it, when, and a digest of the content. Kept HERE, in the
#  fabric's own store style (strict read, the store lock, the atomic write) - the cell computes, the fabric
#  keeps, and the cell still writes nothing.
#  IMMUTABLE: nothing below changes a kept record. There is no update route and no update function; a
#  changed specification is kept as the NEXT VERSION, which names the one it supersedes. Whether a record
#  has been superseded is computed when it is read and never written onto it.
#  NO RUNNER HERE: a specification is run through POST /compositions/{cid}/run, like everything else.
#  (Declared before /{resource_id} so the static /specifications paths win over the dynamic lookup.)
#  A DECLARED POLICY, NOT A MEASUREMENT: past this many kept specifications a new one is REFUSED. None is
#  ever discarded to make room - a run may name any of them.
_SPEC_CAP = 500


def _spec_store():
    return data_path("assembly_specifications.json")


def _spec_lock():
    from agentic_core.config import store_lock
    return store_lock(_spec_store())


def _load_specifications() -> List[Dict[str, Any]]:
    """The kept specifications, WHOLE, or StoreUnavailable - never an empty list for a store that could not
    be read (a writer handed [] would write back a file holding only the new one)."""
    from agentic_core.config import read_json_strict
    return read_json_strict(_spec_store(), list, expect=list)


def _specifications_or_503() -> List[Dict[str, Any]]:
    from agentic_core.config import StoreUnavailable
    try:
        return _load_specifications()
    except StoreUnavailable as e:
        raise HTTPException(
            status_code=503,
            detail=(f"The kept specifications could not be read: {e}. Nothing was written and nothing was "
                    f"run. This is a store problem, not a problem with the request."),
        ) from e


def _find_specification(sid) -> Optional[Dict[str, Any]]:
    """One kept record by id, or None. Raises StoreUnavailable when the store cannot be read whole."""
    return next((s for s in _load_specifications() if s.get("id") == sid), None)


def _specification_view(rec: Dict[str, Any], rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """A kept record as it is, plus what is COMPUTED about it at this read: what superseded it, and whether
    its content still has the digest it was kept under."""
    from agentic_core.api import instrument_cell as _ic
    later = next((s.get("id") for s in rows if s.get("supersedes") == rec.get("id")), None)
    now = _ic.specification_digest(rec)
    return {**rec, "superseded_by": later, "is_latest": later is None,
            "digest_recomputed": now, "digest_ok": now == rec.get("digest"),
            "immutable_basis": ("a kept specification is never changed. Keeping a changed one makes the next "
                                "version, which names this one as the one it supersedes")}


def _specification_for_run(sid, digest, user) -> Optional[Dict[str, Any]]:
    """The specification a run names, or None when it names none. Every refusal here is made BEFORE anything
    runs, and says so."""
    if not sid:
        if digest:
            raise HTTPException(status_code=422, detail=(
                "a specification digest was given without a specification id. Nothing was run."))
        return None
    rec = next((s for s in _specifications_or_503() if s.get("id") == sid), None)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"Specification {sid} not found. Nothing was run.")
    if not _oi2707.may_reach(user if isinstance(user, dict) else None, rec, "owner_id", _spec_store()):   # W2707
        raise HTTPException(status_code=404, detail=f"Specification {sid} not found. Nothing was run.")
    from agentic_core.api import instrument_cell as _ic
    if _ic.specification_digest(rec) != rec.get("digest"):
        raise HTTPException(status_code=409, detail=(
            f"the record of specification {sid} no longer has the digest it was kept under, so it is not the "
            f"specification that was kept. Nothing was run."))
    if digest and digest != rec.get("digest"):
        raise HTTPException(status_code=409, detail=(
            f"specification {sid} has the digest {rec.get('digest')} and this run names {digest}. A kept "
            f"specification never changes, so the digest named is of something else. Nothing was run."))
    return rec


def _specification_link(spec: Dict[str, Any], now: List[Dict[str, Any]], composed: List[str],
                        real_runs: List[Dict[str, Any]], org_cascade, refused: Optional[str] = None) -> Dict[str, Any]:
    """PROPOSED VERSUS EXECUTED for one run, computed from the run's own rows - never typed.

    executed              a proposed resource the fabric attempted on this run, with the outcome word the
                          fabric already recorded for it (a raised attempt is listed here AS raised, with the
                          stand-in that was tried for it, when one was)
    not_attempted         a proposed resource with no attempt on this run, and why: refused (the run was
                          refused before anything ran) | not_composed (the composition that was run does not
                          hold it) | unavailable (read so before the run started) | no_handler_ran
    not_in_specification  every attempt on this run that the specification did not propose - a resource the
                          composition holds beside it, or a stand-in
    A stand-in's row is never counted as its original, here or anywhere."""
    proposed = [p.get("id") for p in (spec.get("proposed") or []) if isinstance(p, dict)]
    now_by = {x["id"]: x for x in now}
    rows = [x for x in real_runs if isinstance(x, dict)]
    own = {x.get("resource"): x for x in rows if not x.get("alternative_for")}

    def _org_row() -> Dict[str, Any]:
        #  the organisation cascade is run by the runner itself and files no resource row
        return {"outcome": None if org_cascade else "raised",
                "outcome_phrase": ("run by the composition runner itself as the organisation cascade; the "
                                   "fabric records no outcome word for it" if org_cascade
                                   else _OUTCOME_PHRASE["raised"])}

    executed: List[Dict[str, Any]] = []
    not_attempted: List[Dict[str, Any]] = []
    for rid in proposed:
        chk = now_by.get(rid) or {}
        row = own.get(rid)
        if row is None and rid == "vsb_org_swarm" and rid in composed and not refused:
            row = _org_row()
        if refused:
            not_attempted.append({"resource": rid, "why": "refused", "basis": refused})
        elif rid not in composed:
            not_attempted.append({"resource": rid, "why": "not_composed",
                                  "basis": "the composition that was run does not hold it"})
        elif row is not None:
            executed.append({"resource": rid, "outcome": row.get("outcome"),
                             "outcome_phrase": row.get("outcome_phrase"), "error": row.get("error"),
                             "available_at_run": chk.get("available"),
                             **({"stand_in": row["alternative"]} if row.get("alternative") else {})})
        elif chk.get("available") is False:
            not_attempted.append({"resource": rid, "why": "unavailable", "basis": chk.get("because")})
        else:
            not_attempted.append({"resource": rid, "why": "no_handler_ran",
                                  "basis": ("it was composed, and its handler returned nothing on this run: it "
                                            "contributed a prompt stage only (a handler declines when what it "
                                            "requires is not configured)")})
    extra = [{"resource": x.get("resource"), "outcome": x.get("outcome"),
              "composed": x.get("resource") in composed,
              **({"alternative_for": x["alternative_for"]} if x.get("alternative_for") else {})}
             for x in rows if x.get("alternative_for") or x.get("resource") not in proposed]
    if "vsb_org_swarm" in composed and "vsb_org_swarm" not in proposed and not refused:
        extra.append({"resource": "vsb_org_swarm", "outcome": _org_row()["outcome"], "composed": True})
    unavailable = [{"id": x["id"], "because": x["because"]} for x in now if not x["available"]]
    stand_ins = [x for x in extra if x.get("alternative_for")]
    return {"specification_id": spec.get("id"), "specification_digest": spec.get("digest"),
            "version": spec.get("version"), "lineage": spec.get("lineage"), "proposed": proposed,
            "refused": bool(refused),
            "executed": executed, "not_attempted": not_attempted, "not_in_specification": extra,
            "unavailable_at_run": unavailable,
            "registration_changed": [x["id"] for x in now if x.get("registration_changed")],
            "basis": (f"{len(proposed)} resource(s) proposed; {len(executed)} attempted on this run, "
                      f"{len(not_attempted)} not attempted, and {len(extra)} attempt(s) the specification did "
                      f"not propose. {len(unavailable)} proposed resource(s) read unavailable before the run "
                      f"started. "
                      + (f"{len(stand_ins)} of the attempts not proposed is a stand-in the runner tried once "
                         f"for a failed status read - the only alternative the fabric has, and it is listed as "
                         f"a stand-in, never as its original"
                         if stand_ins else "Nothing was put in the place of any proposed resource")
                      + ". Computed from this run's own resource rows and the composition that was run")}


class SaveSpecificationRequest(BaseModel):
    objective: str
    required_capabilities: List[str] = []
    acceptance_criteria: List[Any] = []
    usage_area: Optional[str] = None
    max_stages: Optional[int] = None
    # the id of the kept specification this one replaces as the next version of the same line
    supersedes: Optional[str] = None


@router.post("/specifications")
async def save_specification(req: SaveSpecificationRequest, request: Request,
                             user: dict | None = Depends(get_current_user)):
    """KEEP a proposal. The cell recomputes the proposal at this call and that is what is kept; nothing is
    run. The same content kept again writes nothing; a changed one is a new version (`supersedes`)."""
    from agentic_core.api import instrument_cell as _ic
    if not str(req.objective or "").strip():
        raise HTTPException(status_code=422, detail="an objective is required. Nothing was kept.")
    limit = _ic.MAX_STAGES if req.max_stages is None else req.max_stages
    if not 1 <= limit <= _ic.MAX_STAGES:
        raise HTTPException(status_code=422, detail=(
            f"max_stages must be between 1 and {_ic.MAX_STAGES} ({_ic.MAX_STAGES_BASIS}). Nothing was kept."))
    if not [c for c in req.required_capabilities if str(c or "").strip()]:
        raise HTTPException(status_code=422, detail=(
            "a specification keeps a proposal, and a proposal needs stated requirements: send "
            "required_capabilities. Nothing was kept."))
    content = _ic.specification_content(req.objective, req.required_capabilities, req.acceptance_criteria,
                                        req.usage_area, limit, request.app)
    if not content["proposed"]:
        raise HTTPException(status_code=422, detail=(
            "no available resource covers what was stated, so there is no proposal to keep. Nothing was kept."))
    if len(content["proposed"]) > limit:
        raise HTTPException(status_code=422, detail=(
            f"covering these requirements takes {len(content['proposed'])} resources and the limit is {limit}. "
            f"Nothing was kept."))
    digest = _ic.specification_digest(content)
    owner = _fabric_owner(user)
    _note = "a kept specification: the proposal as the cell computed it at this call. Nothing was run"
    with _spec_lock():
        rows = _specifications_or_503()
        prev = None
        if req.supersedes:
            prev = next((s for s in rows if s.get("id") == req.supersedes), None)
            if prev is None:
                raise HTTPException(status_code=404, detail=(
                    f"Specification {req.supersedes} not found. Nothing was kept."))
            _require_design_access(prev, user, "Specification", req.supersedes)
            later = next((s for s in rows if s.get("supersedes") == prev["id"]), None)
            if later is not None:
                raise HTTPException(status_code=409, detail=(
                    f"specification {prev['id']} is already superseded by {later.get('id')}; the next version "
                    f"supersedes that one. Nothing was kept."))
            if prev.get("digest") == digest:
                raise HTTPException(status_code=409, detail=(
                    f"nothing differs from specification {prev['id']} (the digest is the same), so there is no "
                    f"new version to keep. Nothing was kept."))
        else:
            same = next((s for s in rows if s.get("digest") == digest and s.get("owner_id") == owner and (
                not _oi2707._signed_in() or _oi2707.is_mine(user if isinstance(user, dict) else None, s, "owner_id",
                                                            _spec_store()))), None)   # W2707 review 1 - by the id
            if same is not None:
                return {**_specification_view(same, rows), "saved": False, "already_saved": True, "ran": False,
                        "what_this_is": ("this content is already kept under this id: nothing new was written "
                                         "and nothing was run")}
        if len(rows) >= _SPEC_CAP:
            raise HTTPException(status_code=409, detail=(
                f"{len(rows)} specifications are kept and the declared limit is {_SPEC_CAP}. None is discarded "
                f"to make room, because a run may name any of them. Nothing was kept."))
        sid = f"spec-{uuid.uuid4().hex[:10]}"
        rec = {"id": sid, "kind": "assembly_specification",
               "lineage": (prev.get("lineage") or prev["id"]) if prev else sid,
               "version": (int(prev.get("version") or 1) + 1) if prev else 1,
               "supersedes": prev["id"] if prev else None,
               "digest": digest, **content,
               "owner_id": owner, "saved_by": owner,
               "saved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        _oi2707.stamp(rec, "owner_id", user if isinstance(user, dict) else None)   # W2707 - its maker's account id
        rows.append(rec)
        from agentic_core.config import atomic_write_json
        atomic_write_json(_spec_store(), rows)
    return {**_specification_view(rec, rows), "saved": True, "already_saved": False, "ran": False,
            "what_this_is": _note}


@router.get("/specifications")
async def list_specifications(user: dict | None = Depends(get_current_user)):
    _u = user if isinstance(user, dict) else None
    rows = _specifications_or_503()
    mine = [s for s in rows if _oi2707.may_reach(_u, s, "owner_id", _spec_store())]      # W2707
    return {"specifications": [_specification_view(s, rows) for s in reversed(mine)], "total": len(mine),
            "limit": _SPEC_CAP,
            "basis": ("every kept specification you can access, newest first. Each version is its own record; "
                      "`superseded_by` and `digest_ok` are computed at this read")}


@router.get("/specifications/{sid}")
async def get_specification(sid: str, request: Request, user: dict | None = Depends(get_current_user)):
    """One kept specification, its line of versions, and what is true of its resources NOW."""
    from agentic_core.api import instrument_cell as _ic
    _u = user if isinstance(user, dict) else None
    rows = _specifications_or_503()
    rec = next((s for s in rows if s.get("id") == sid), None)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"Specification {sid} not found.")
    _require_design_access(rec, user, "Specification", sid)
    line = sorted((s for s in rows if s.get("lineage") == rec.get("lineage")),
                  key=lambda s: int(s.get("version") or 0))
    now = _ic.recheck(rec, request.app)
    proposed = [p.get("id") for p in (rec.get("proposed") or []) if isinstance(p, dict)]
    comps = []
    for c in _load_compositions():
        if not _oi2707.may_reach(_u, c, "owner_id", _STORE):                     # W2707
            continue
        held = [r.get("id") for r in c.get("resources", [])]
        comps.append({"id": c.get("id"), "name": c.get("name"), "version": c.get("version", 1),
                      "missing": [i for i in proposed if i not in held],
                      "extra": [i for i in held if i not in proposed]})
    return {**_specification_view(rec, rows),
            "versions": [{"id": s.get("id"), "version": s.get("version"), "digest": s.get("digest"),
                          "supersedes": s.get("supersedes"), "saved_by": s.get("saved_by"),
                          "saved_at": s.get("saved_at")} for s in line],
            "availability_now": now,
            "unavailable_now": [{"id": x["id"], "because": x["because"]} for x in now if not x["available"]],
            "replay": {"route": "/api/v1/resources/compositions/{cid}/run",
                       "send": {"specification_id": rec.get("id"), "specification_digest": rec.get("digest")},
                       "compositions": comps,
                       #  W762 (FU-903) - a replay is NOT a reproduction, and says so where it is offered
                       "is_reproduction": False,
                       "reproduction_basis": ("a specification keeps the objective, the criteria and the "
                                              "resources by id. It holds no configuration and no run "
                                              "parameters: a run from it uses each composition's "
                                              "configuration as it is NOW and the parameters sent with "
                                              "that run, so its output is not a reproduction of anything"),
                       "basis": ("a specification is run again through the composition run route, naming it. "
                                 "The run attempts what the COMPOSITION holds; `missing` and `extra` say how "
                                 "each saved composition differs from what was proposed, and the run's record "
                                 "says which proposed resources were attempted. A proposed resource that is "
                                 "unavailable now is reported and nothing is put in its place; a declared "
                                 "equivalent is tried by the runner only for a status read that fails, once")}}


from agentic_core.api.operational_excellence import spans_run    # W847 (FU-1121)


@router.post("/compositions/{cid}/run")
@spans_run("composition_run")      # W847 (FU-1121) - the stages' runs inside are held
@_ends_its_row1762                 # W1762 review 1 - a run that raises says so on its own started row
async def run_composition(cid: str, req: RunCompositionRequest,
                          user: dict | None = Depends(get_current_user)):
    """Run a saved configuration end-to-end on Workstation's OWN native swarm (§6): each composed resource
    becomes a pipeline stage (the org-cascade resource is a §5 stage), the user's reconfigured parameters
    feed in, each stage completes in-house-first and feeds the next, and the combined run is QMS-gated +
    document-controlled (§10/§8). Resources with a real endpoint (Petri/Incubator/Reactor/MJM/Cascade) ALSO
    execute their genuine logic — so a committed composition runs the ACTUAL engines, fully rerunnable (§7)."""
    comp = next((c for c in _load_compositions() if c["id"] == cid), None)
    if not comp:
        raise HTTPException(status_code=404, detail=f"Composition {cid} not found.")
    _require_design_access(comp, user, "Composition", cid)   # §14 (W324)
    #  W915 (FU-609 part 2) - A COMPOSITION'S DECLARED EXPIRY IS HONOURED BEFORE ANYTHING RUNS. Its state is read
    #  from its own record now, so the refusal does not wait on any beat.
    _life = _composition_lifecycle(comp, [], None)
    if not _life["runnable"]:
        raise HTTPException(status_code=409, detail=(
            (f"This composition expired at {comp.get('expires_at')}, its declared expiry, so nothing was run. "
             if _life["expired"] else f"This composition cannot run: {_life['not_known_because']} Nothing was run. ")
            + f"Renew it with PUT /api/v1/resources/compositions/{cid} and a later expires_at, or retire it."))
    #  W640 (P3.31) — THE CEILING IS ENFORCED BEFORE ANYTHING RUNS. A run had a per-call timeout and no bound
    #  on how many resources it would attempt.
    from agentic_core.api.instrument_cell import MAX_STAGES as _max_stages, MAX_STAGES_BASIS as _max_basis
    if len(comp.get("resources", [])) > _max_stages:
        raise HTTPException(status_code=422, detail=(
            f"this composition holds {len(comp.get('resources', []))} resources and a run attempts at most "
            f"{_max_stages} ({_max_basis}). Nothing was run."))
    # W273 — the simulation verdict is HONEST at run time, never silent and never a hard wall:
    # both signals (the declared-usage-area check and the §10 QMS simulation — each honest but
    # conservative against real composition practice: the catalogue's declared areas are narrower
    # than legitimate use, and the QMS verdict is noisy on the native floor) surface as explicit
    # warnings on the run response (commit_ready · usage_area_supported · quality_warning) with the
    # PUT reconfigure path to fix the design. A creative run is never blocked on a noisy signal.
    commit_ready = comp.get("commit_ready", True)          # W475 — tri-state (None: the gate could not assess)
    _area_ok = bool((comp.get("model") or {}).get("usage_area_supported_by_all", True))

    #  P3.31 - A RUN MAY NAME THE SPECIFICATION IT CAME FROM. It is found, and its digest checked, BEFORE
    #  anything runs; and its proposed resources are read against availability NOW, so a resource that has
    #  become unavailable since it was kept is reported on the run rather than discovered by its absence.
    #  Nothing is put in its place here: the stand-in rule further down is untouched and is the only one.
    _spec = _specification_for_run(req.specification_id, req.specification_digest, user)
    _spec_now: List[Dict[str, Any]] = []
    if _spec is not None:
        from agentic_core.api import instrument_cell as _spec_cell
        _spec_now = _spec_cell.recheck(_spec)
    _spec_composed = [r["id"] for r in comp.get("resources", [])]

    #  W810 (FU-900) - a composition saved with a spawner before this round is refused at its run, as at compose
    _refuse_spawners([x.get("id") for x in comp.get("resources", [])])
    #  merged round G72 (FU-2680) - an MCP tool's admission is read again at the run, before anything runs: a tool whose
    #  row is no longer admitted (withdrawn, quarantined, suspended, the switch off) refuses the run, naming the step
    _withdrawn2680 = mcp_withdrawn([x.get("id") for x in comp.get("resources", [])])
    if _withdrawn2680:
        raise HTTPException(status_code=409, detail=(
            "this composition holds an MCP tool that is not admitted now ("
            + "; ".join(f"{w['resource']}: refused at {w['step']}" for w in _withdrawn2680)
            + "), so nothing was run. Its admission is the Owner's; edit the composition to remove it, or run it once "
              "the row is admitted again."))

    def _eff_cfg(r: Dict[str, Any]) -> Dict[str, Any]:
        # W273 — the effective config for THIS run: saved design params + per-run overrides.
        cfg = dict(r.get("config") or {})
        if req.params:
            cfg.update(req.params.get(r["id"]) or {})
        return cfg

    #  W1195b (P5.18 clause 4, its ACCEPT) - A COMPOSITION'S WORDS, READ FOR AN EXPLICIT ASK TO PREPARE A RESERVED
    #  DOCUMENT BEFORE ANY STAGE IS BUILT. What reaches a composer below: the objective (or, with none, the default
    #  objective made of the name and the usage area), the usage area again as every real resource's domain and the
    #  org cascade's, and each resource's settings that differ from the declared placeholders, as "name=value" in
    #  its stage. The Generator's own stage would read its words only after them. An ask W1195's screen reads is
    #  refused here with 409, before anything runs, is composed or is recorded
    from agentic_core.legal import specialist as _sp1195b
    _words1195b = ([("the objective", req.objective)] if req.objective else
                   [("the composition's name", comp.get("name"))])
    _words1195b.append(("the composition's usage area", comp.get("usage_area")))
    for _r1195b in comp.get("resources", []):
        _decl1195b = (_BY_ID.get(_r1195b["id"]) or {}).get("reconfigurable_params") or {}
        for _k, _v in _eff_cfg(_r1195b).items():
            if _v != _decl1195b.get(_k):
                _words1195b += [(f"the {_r1195b['id']} resource's {_k} setting", str(_v)),
                                (f"the name of a setting of the {_r1195b['id']} resource", str(_k))]
    _sp1195b.refuse_reserved(cid, _words1195b, "composition", act="run", kept="run or composed")

    stages: List[Dict[str, str]] = []
    for r in comp.get("resources", []):
        base = _BY_ID.get(r["id"], {})
        caps = ", ".join(base.get("capabilities", [])) or base.get("type", r.get("resource_class", ""))
        # the user-SET params are those whose value differs from the declared type placeholder
        configured = {k: v for k, v in _eff_cfg(r).items()
                      if v != base.get("reconfigurable_params", {}).get(k)}
        cfg_txt = "; ".join(f"{k}={v}" for k, v in configured.items())
        if r["id"] == "vsb_org_swarm":
            # §5 fine-resolution: run the living organisation with the USER-DESIGNED C-Suite (§7 design
            # control over the §5 org structure), on the native swarm — the Chief→Build-to-Order tiers.
            roles = configured.get("csuite_roles") or "CSO, CFO, CTO, COO, CLO"
            coes = configured.get("coe_specialisms")
            instruction = (
                f"You are the §5 living organisation. Run the org cascade for the objective: the AI CEO "
                f"directs the user-designed C-Suite ({roles}); each named officer drives its Centre of "
                f"Excellence" + (f" (specialisms: {coes})" if coes else "") + "; and the Business "
                f"Transformation Office build-to-orders the delivery. Provide:\n"
                "## AI CEO Directive\n## C-Suite Plans (one section per officer)\n"
                "## Centres of Excellence\n## Build-to-Order Delivery")
        else:
            instruction = (f"As the «{r['name']}» resource ({base.get('type', r.get('resource_class', ''))}), "
                           f"apply your capabilities ({caps}) to advance the objective."
                           + (f" Configured parameters: {cfg_txt}." if cfg_txt else "")
                           + " Build on the prior stage's output; be specific and actionable.")
        stages.append({"role": r["name"], "instruction": instruction})
    if not stages:
        raise HTTPException(status_code=400, detail="Composition has no resources to run.")
    _needs_at_run = _per_run_needs([(r["id"], _eff_cfg(r)) for r in comp.get("resources", [])])   # W763 (FU-899)

    objective = req.objective or f"Execute the '{comp['name']}' configuration for {comp.get('usage_area', 'synthesis')}."
    # W618 (FU-495, M2 v8 R4.1) — THE USER'S OBJECTIVE IS IN EVERY STAGE'S OWN INSTRUCTION. It reached the swarm
    # only as `context`, which the orchestrator renders "Prior context:" - the label for a previous stage's output -
    # so no stage read it, and a run with an objective returned the same output as one without. Labelled
    # "Objective:", which every stage's subject and terms read. A defaulted objective is the platform's sentence and
    # is not added under the user's label.
    if req.objective:
        for _st in stages:
            _st["instruction"] += f"\nObjective: {req.objective}"
    from agentic_core.ai.gateway import run_admitted          # W2909 - the run is admitted by the gateway
    #  W1210 (FU-1847) - the run's duration is read from perf_counter, a monotonic clock (host_observation.py's
    #  precedent: on Windows before Python 3.13 monotonic() ticks in ~15.6 ms steps), so a wall clock set back or
    #  forward during the run neither stores a negative duration nor books the jump as work. Stamps stay on the
    #  wall clock: created_at is still time.strftime over time.gmtime().
    _t0 = time.perf_counter()
    #  W3007 (OS-02b, P15.10; merged round G29) - AN ENTITY'S COMPOSITION IS LICENCE-SCOPED before anything runs: the
    #  run's own cascade reaches a model, so what would serve it now must be of a commercial-use licence class (the
    #  class is named, never the model); each model stage is scoped again where it runs (_stage_scope)
    if comp.get("vsb_id"):
        from agentic_core import capability_scope as _cs3007
        _ref3007 = _cs3007.entity_stage_refusal("native_swarm", comp.get("vsb_id"))
        if _ref3007:
            return {"composition_id": cid, "refused": True, "vsb_id": comp.get("vsb_id"),
                    "final": f"[LICENCE SCOPE] {_ref3007['licence_scope']['basis']}",
                    "licence_scope": _ref3007["licence_scope"], "capability_digest": _capability_digest3007()}
    #  W627 (FU-531) - a composition run passes the same constitutional pre-gate and checkpoint as /swarm
    from agentic_core.ai.gateway import admit, console_post_gate, withhold_unchecked
    _halt, _tk2909 = admit("composition-run")
    if _halt:
        _refused_spec = (_specification_link(
            _spec, _spec_now, _spec_composed, [], None,
            refused=f"the run was refused before anything ran: {_halt.get('refused_reason')}")
            if _spec is not None else None)
        #  W762 (FU-902) - A REFUSED RUN IS RECORDED. A replay of a kept specification that was refused left no
        #  trace that it was asked; the history now holds it, marked refused, with nothing attempted.
        try:
            from agentic_core.config import atomic_write_json, read_json_strict, store_lock
            _cr_store = data_path("composition_runs.json")
            with store_lock(_cr_store):
                _cr = read_json_strict(_cr_store, list, expect=list)
                _cr.append({"run_id": f"run-refused-{uuid.uuid4().hex[:10]}", "composition_id": cid,
                            "name": comp["name"], "owner_id": comp.get("owner_id"),
                            **_oi2707.carried_keys(comp),             # W2707 - the design's account
                            "version": comp.get("version", 1), "objective": objective[:200],
                            "refused": True, "refused_reason": _halt.get("refused_reason"),
                            "composed": _spec_composed, "real_resources": [], "attempted": [],
                            "specification": _refused_spec,
                            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
                atomic_write_json(_cr_store, _cr[-100:])
            _refused_record = {"persisted": True}
        except Exception as _exc:
            _refused_record = {"persisted": False, "reason": f"{_exc.__class__.__name__}: {str(_exc)[:120]}"}
        return {"composition_id": cid, "refused": True, "run_record": _refused_record,
                #  P3.31 - a refused run from a specification says that NOTHING proposed was attempted
                **({"specification": _refused_spec} if _spec is not None else {}),
                "final": f"[CONSTITUTIONAL REFUSAL] {_halt.get('refused_reason')}", "governance_checkpoint": _halt}
    #  W2501 (O01, P12.2) - WHOSE RUN AND WHAT IT COST: the owner is the signed-in principal (server-side, never the
    #  request body; with sign-in off the design's own owner), the entity the composition's own record names. The meter
    #  starts here; the chain (run_cost.run_for) names owner and entity to admission and to the fair-use ceiling below.
    from agentic_core.molecular import run_cost as _rc2501
    #  review 2 - the owner the run's seconds are booked to (record_outcome below), never a second figure: a design
    #  that names no owner is booked as the fabric books it (_fabric_owner), so the cost never says a booking not made
    _own2501 = (_fabric_owner(user) if isinstance(user, dict) else None) or comp.get("owner_id") or _fabric_owner(user)
    _vsb2501 = comp.get("vsb_id") or None
    _meter2501 = _rc2501.Meter(_own2501, _vsb2501)
    #  W1762 (P3.30) - THE RUN IS RECORDED BEFORE IT RUNS: its started row, completed in place when the pipeline returns
    run_id = f"cr-{uuid.uuid4().hex[:8]}"
    _now1762 = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    _started1762 = _start_run_row({
        "run_id": run_id, "composition_id": cid, "name": comp["name"], "owner_id": comp.get("owner_id"),
        **_oi2707.carried_keys(comp),                                         # W2707 - the design's account
        "version": comp.get("version", 1), "objective": objective[:200], "state": RUN_STARTED,
        "capability_digest": _capability_digest3007(),          # W3007 (OS-02b) - the capability set in force
        "started_at": _now1762, "created_at": _now1762, "started_s": round(time.time(), 3),
        "bound_s": _run_bound_s(req.timeout, len(stages), len(comp.get("resources") or [])),
        "bound_basis": ("twice each stage's timeout (the owned model's outer bound where it may serve) times the "
                        "run's stages and composed resources: a started row older than this has not finished")})
    from agentic_core.ai import data_class as _dc899
    #  W1242c - the stages carry the objective and their own instructions (the resources' configured parameters among
    #  them): nothing is declared when the religious-content screen flags any of them, so no stage leaves the platform
    from agentic_core.religious_domain.subject_screen import class_unless_religious as _cur1242c
    #  W1682 - (FU-1947) by the one rule, whole: the composition's usage area, which it hands on as its stages' domain,
    #  read by its name or its own words, then the three screens over the objective, the stages and it
    _cls1242c = _cur1242c("person_entered", objective,
                          *[f"{s.get('role')}: {s.get('instruction')}" for s in stages],
                          domain=(comp.get("usage_area") or ""))
    #  G149 review 1 (FU-3037) - a resource's settings are a person's words too: read by the forecast-figure rule
    from agentic_core.ai import forecast_rule as _fr3037
    with _dc899.declared(_cls1242c["data_class"]), _rc2501.run_for(_own2501, _vsb2501), _fr3037.asking(
            *(w for said, w in _words1195b if said.endswith(" setting"))):   # W899; W2501 - the chain
        res = await run_admitted(_tk2909, "swarm", "composition-run", stages, context=objective,
                                       prefer_external=req.prefer_external, timeout=req.timeout,
                                       user_text=(req.objective or None))   # W640 - the objective the person typed
    if _cls1242c["kept_in"]:
        res["kept_in"] = _cls1242c["kept_in"]          # W1242c - why no call of it left the platform
    _gov_checkpoint = console_post_gate("composition-run", str(res.get("final") or ""))
    _withhold_trace(withhold_unchecked(res, _gov_checkpoint, "final"))        # W2900 - nothing unchecked is kept
    # §10/§8 — the combined run is gated by the living QMS + document-controlled under the QMS
    qa = await assure_delivery(res.get("final", ""), [r["name"] for r in comp["resources"]],
                               label="composition_run",
                               served_by=[t.get("served_by") for t in (res.get("trace") or [])] or None)
    try:
        from agentic_core.api.operational_excellence import record_outcome
        # W509 (FU-009) — stage ONE's server stood for the whole cascade. model_health() scores a model on
        # this row and the orchestrator ROUTES on that score, so a floor stage at position two was
        # improving the record of whatever ran first. `served_by` keeps its single-value meaning for those
        # readers; every server that took part is recorded beside it.
        _all = [str(t.get("served_by")) for t in (res.get("trace") or []) if t.get("served_by")]
        served = _all[0] if _all else "native"
        record_outcome("composition_run", f"composition:{comp['name']}", served_by=served,
                       served_by_all=_all or None,
                       is_external=bool(res.get("any_external")),
                       duration_ms=int((time.perf_counter() - _t0) * 1000),
                       # W495 (FU-125, S7.3) — a non-empty trace is not a quality verdict
                       success=bool(res.get("trace")),
                       quality_gate=(res.get("quality") or {}).get("qms_gate_passed"), ref=cid,
                       # W829 (FU-1119) - the caller it checked design access with: the run's seconds are that
                       # entity's own, as the fabric swarm run's are (W743). The facility rows nested inside this
                       # run name no owner, so the nest is booked to the entity once.
                       owner_id=_own2501)              # W2501 review 2 - the owner its cost names
    except Exception:
        pass
    try:
        from agentic_core.organism.biobus import biobus
        biobus.fire_signal("motor", "resource_fabric.composition.run",
                           f"{comp['name']}: {len(stages)} stages", 0.6)
    except Exception:
        pass

    # §7→§5→§6→§8 END-TO-END: when the configuration includes the living-organisation resource, ALSO run the
    # REAL Chief→Build-to-Order cascade (fine-resolution §5: AI CEO → user-designed C-Suite → CoEs → BTO →
    # Build-to-Order, with the living management systems, arms-length appraisals, constitutional governance,
    # §8 homeostatic posture and §6 in-house provenance) for the objective — so the §7 fabric delivers the
    # genuine §5 machinery, not just a prompt stage. Additive (keeps the swarm trace) + best-effort.
    org_cascade = None
    org_r = next((r for r in comp.get("resources", []) if r["id"] == "vsb_org_swarm"), None)
    if org_r:
        try:
            from agentic_core.api.swarm import cascade_orchestration, CascadeRequest, cascade_for as _for1752
            # §5/§7 (W495, FU-123, S4.8) — this used the RAW effective config, so the registry's own
            # example placeholder ("e.g. CSO,CFO,CTO,COO,CLO,Forecasting,Policy") was parsed as the
            # user's design: the "e.g. CSO" fragment was silently discarded and the remaining six were
            # reported as "C-Suite engaged (your design)" for a user who had set nothing. The mechanism
            # that drops a value equal to its declared placeholder already exists in this file (W273,
            # `_run_real_resource_handler`) and in the stage-summary loop above; the cascade path was the
            # one that did not use it. A design nobody entered is not the user's design.
            _declared_org = (_BY_ID.get(org_r["id"]) or {}).get("reconfigurable_params") or {}
            cfg = {k: v for k, v in _eff_cfg(org_r).items() if v != _declared_org.get(k)}
            def _csv(v): return [s.strip() for s in str(v).replace(";", ",").split(",") if s.strip()]
            with _for1752(user):  # W1752 (FU-2044) - the ledger's event is the signed-in person's
                casc = await cascade_orchestration(CascadeRequest(
                    mission=objective, domain=(comp.get("usage_area") or "general"),
                    csuite_roles=_csv(cfg.get("csuite_roles", "")),
                    coe_specialisms=_csv(cfg.get("coe_specialisms", "")),
                ))
            org_cascade = {
                "ran": "real §5 Chief→Build-to-Order cascade",
                "run_id": casc.get("run_id"),
                "withheld": casc.get("withheld"),
                "org_hierarchy": casc.get("org_hierarchy"),
                "csuite_engaged": (casc.get("csuite_roster") or {}).get("engaged"),
                # W495 (FU-123, S4.8) — the page headed this "your design"; it is the cascade's own
                # default unless the user actually set csuite_roles.
                "csuite_designed_by": ("the composition's csuite_roles" if cfg.get("csuite_roles")
                                       else "the cascade's default roster — no C-Suite was configured"),
                "coe_designed_by": ("the composition's coe_specialisms" if cfg.get("coe_specialisms")
                                    else "the cascade's default specialisms — none was configured"),
                # W491 (refutation) — this sent the cascade dict's internal KEYS, which a page renders as
                # chips: after this round's rename that printed a chip reading "operated_basis" (a prose
                # sentence) as a management system. Send the two real lists instead.
                "management_systems_operated": list(((casc.get("management_systems") or {})
                                                     .get("operated_this_run")) or []),
                "management_systems_catalogue": list(((casc.get("management_systems") or {})
                                                      .get("catalogue")) or []),
                "appraisals": list((casc.get("appraisals") or {}).keys()),
                "quality": casc.get("quality"),
                "biomimetic": casc.get("biomimetic"),
                "homeostasis": casc.get("homeostasis"),
                "governance": (casc.get("governance") or {}).get("status") if isinstance(casc.get("governance"), dict) else casc.get("governance"),
                "ai_provenance": casc.get("ai_provenance"),
                "ueg_hash": casc.get("ueg_hash"),
            }
        except Exception:
            org_cascade = None

    # §7 deep integration: for each composed resource with a REAL endpoint, ALSO execute its genuine logic
    # (the actual Petri culture / Incubator evolution / Reactor experiment / MJM judgement / Cognitive solve)
    # built from the user's reconfigured params — so the composition runs the real engines, not only prompt
    # stages. Additive + isolated (best-effort per resource; the org-cascade resource is handled above).
    domain = comp.get("usage_area") or "general"
    real_runs: list = []
    #  W2905 (P14.7) - the MCP stages this run holds, read by the perimeter's ceiling (at most six a run)
    from agentic_core.mcp import ceilings as _ceil2905
    _ceil2905.RUN_STAGES.set(sum(1 for _r2905 in comp.get("resources", [])
                                 if str(_r2905.get("id", "")).startswith(MCP_TOOL_PREFIX)))
    for r in comp.get("resources", []):
        if r["id"] == "vsb_org_swarm":
            continue
        _r0 = time.perf_counter()
        rr = await _run_real_resource(r["id"], _eff_cfg(r), objective, domain)
        if rr is not None:
            rr["duration_ms"] = int((time.perf_counter() - _r0) * 1000)
            real_runs.append(rr)
            #  W640 (P3.31 clause 6; OWNER ruled 2026-10-10: "yes, once, for resources that only read or
            #  compose; never for one that writes") — ONE DECLARED ALTERNATIVE, ONCE. Only a STATUS READ
            #  qualifies: it is the one kind the registry itself establishes as interchangeable (the same
            #  declared endpoint) and the one that persists nothing. The attempt is recorded on the resource
            #  that failed AND as its own row, so neither the history nor a counter can read the stand-in as
            #  the original having run. A stand-in that fails is not itself replaced.
            if rr.get("outcome") in ("raised", "no_calls_ran") and rr.get("kind") == "status_read" \
                    and r["id"] not in _READ_SIDE_EFFECTS:
                from agentic_core.api.instrument_cell import equivalents as _equivalents
                _in_run = {x["id"] for x in comp.get("resources", [])}
                _alts = [a for a in _equivalents(r["id"]) if a not in _in_run and a not in _READ_SIDE_EFFECTS]
                if _alts:
                    _a0 = time.perf_counter()
                    #  W810 (FU-898) - THE STAND-IN'S OWN CONFIGURATION: it held none in this composition, so it runs
                    #  with what composing it would give it - its registered parameters and any per-run override for
                    #  it. An empty one was harmless only while every possible stand-in took none.
                    _alt_cfg = {**((_BY_ID.get(_alts[0]) or {}).get("reconfigurable_params") or {}),
                                **(((req.params or {}).get(_alts[0])) or {})}
                    _alt = await _run_real_resource(_alts[0], _alt_cfg, objective, domain)
                    if _alt is not None:
                        _alt["duration_ms"] = int((time.perf_counter() - _a0) * 1000)
                        _alt["alternative_for"] = r["id"]
                        #  P3.31 (round 9) - THE LABEL TRAVELS WITH THE ROW. `alternative_for` is a field a
                        #  reader must know to look for; this is the sentence, and it is on the row in the
                        #  response, in the saved record and wherever either is drawn.
                        _alt["stand_in_label"] = (
                            f"STAND-IN: {_alts[0]} is not a resource this composition holds. The fabric "
                            f"tried it once in place of {r['id']}, which {rr.get('outcome_phrase')}")
                        real_runs.append(_alt)
                    rr["alternative"] = {
                        "tried": _alts[0], "attempts": 1,
                        "outcome": (_alt or {}).get("outcome") or "returned nothing",
                        "because": f"{r['id']} {rr.get('outcome_phrase')}",
                        "basis": ("a declared equivalent (the same endpoint, a status read) was tried once, "
                                  "as the Owner ruled on 2026-10-10; nothing further is tried")}
                else:
                    rr["alternative"] = {"tried": None, "attempts": 0,
                                         "basis": "no declared equivalent outside this composition; nothing was tried"}

    #  P3.31 (round 9) - WHAT STOOD IN FOR WHAT, STATED ONCE AT THE TOP OF THE RUN. Computed from the rows,
    #  never typed beside them: a run with no stand-in says so in words rather than by an absent field.
    _stand_ins = [{"for": x.get("alternative_for"), "resource": x.get("resource"), "outcome": x.get("outcome"),
                   "label": x.get("stand_in_label")} for x in real_runs if x.get("alternative_for")]
    _failed_reads = [x for x in real_runs if x.get("alternative")]
    _stand_ins_basis = (
        (f"{len(_stand_ins)} of the {len(real_runs)} resource row(s) of this run is a stand-in the fabric tried "
         f"once in place of a status read that failed; it was not composed. A stand-in is tried only for a "
         f"status read, never for a resource that runs an engine or writes, and never a second time")
        if _stand_ins else
        (f"no stand-in ran. {len(_failed_reads)} status read(s) failed and for each the row says what, if "
         f"anything, was tried in its place" if _failed_reads else
         "no stand-in ran: no status read failed on this run"))
    # §7×§6 (W274) — per-resource outcomes feed the learning/selection loop: every REAL facility
    # run this composition executed accrues its own operational-excellence row (fabric:<resource>),
    # so measured facility performance is queryable alongside agents and models.
    try:
        from agentic_core.api.operational_excellence import record_outcome as _ro
        for rr in real_runs:
            # W479 (FU-121 refutation 2) — a run is a success only when it raised nothing and, for a resource
            # that reports its calls, at least one call ran; what served it and whether it was external
            # come from the run, never 'real-engine' / False by default.
            _calls, _failed = rr.get("calls") or 0, rr.get("failed_calls") or 0
            _ok = not rr.get("error") and not (_calls and _failed >= _calls)
            #  W1730 review 1 (FU-1829) - a form's answer no call served produced nothing: its fabric row is never
            #  booked as produced output (operational excellence's produced_rate and the horizon membrane read it)
            _ok = _ok and rr.get("outcome") != "not_composed"
            #  W829 (FU-1119) - no owner here: the composition_run row books this nest to its entity
            _ro("fabric_resource", f"fabric:{rr['resource']}",
                served_by=str(rr.get("served_by") or ("real-engine" if _ok and not _calls else "none")),
                is_external=bool(rr.get("is_external")),
                served_by_all=rr.get("served_by_all"),
                duration_ms=rr.get("duration_ms", 0), success=_ok, ref=cid)
    except Exception:
        pass

    #  P3.31 - PROPOSED VERSUS EXECUTED, computed once from this run's own rows; None when the run names
    #  no specification (an absent link is said, not left off)
    _spec_link = (_specification_link(_spec, _spec_now, _spec_composed, real_runs, org_cascade)
                  if _spec is not None else None)
    #  W1762 - run_id was given when the run started (its started row)
    # §7×§5 (W274) — a composition run can DELIVER a living-plan objective: on a QMS-passed run a
    # review writes back onto the bound objective and planned→in_progress advances (never auto-done).
    plan_binding = None
    if req.objective_id:
        plan_binding = {"objective_id": req.objective_id, "scope": req.scope, "advanced": False}
        try:
            from agentic_core.api.business_plan import _load as _bp_load, _save as _bp_save, caller_may_reach as _bp_reach
            #  W1097 (FU-1274) - the objective is read from a scope the caller may reach, or it is answered as one not
            #  found and nothing is written: a person's run wrote a review onto another person's entity's plan, named
            #  by the scope and objective id in its body
            fresh = _bp_load(req.scope) if _bp_reach(user, req.scope) else {"objectives": []}
            tgt = next((o for o in fresh.get("objectives", []) if o.get("id") == req.objective_id), None)
            if tgt is None:
                plan_binding["result"] = "objective_not_found"
            elif qa["quality"].get("qms_gate_passed") is None:
                plan_binding["result"] = "qms_not_assessable_no_advance"   # W449 — no evidence, no advance
            elif not qa["quality"].get("qms_gate_passed"):
                plan_binding["result"] = "qms_failed_no_advance"    # a failed gate never advances the plan
            else:
                tgt.setdefault("reviews", []).append({
                    "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    "status": "in_progress" if tgt.get("status") == "planned" else tgt.get("status"),
                    "note": (f"§7 composition run {run_id} ('{comp['name']}') delivered against this "
                             f"objective — QMS gate passed."),
                    # W491 (refutation) — a bare id list read as "these delivered the objective"; the
                    # note now records what each one actually did, on the record the plan page renders.
                    "composition_run": {"run_id": run_id, "composition_id": cid,
                                        "real_resources": [
                                            {"resource": x["resource"],
                                             "outcome": x.get("outcome") or _resource_outcome(x["resource"], x),
                                             #  P3.31 (round 9) - a stand-in is not listed on the plan
                                             #  as a resource that delivered the objective
                                             **({"alternative_for": x["alternative_for"]}
                                                if x.get("alternative_for") else {})}
                                            for x in real_runs]},
                })
                if tgt.get("status") == "planned":
                    tgt["status"] = "in_progress"
                _bp_save(fresh)
                plan_binding.update({"advanced": True, "result": "review_written",
                                     "status": tgt.get("status")})
        except Exception as exc:
            plan_binding["result"] = f"error: {exc}"[:120]

    # §7 (W274) — the run itself PERSISTS (compact + capped + atomic): design id/version, what ran,
    # provenance, the QMS verdict, and any plan binding — queryable at GET /compositions/runs.
    try:
        from agentic_core import config as _cfg1734
        from agentic_core.config import StoreUnavailable, atomic_write_json, store_lock
        _served: Dict[str, int] = {}
        for t in (res.get("trace") or []):
            _served[t.get("served_by", "native")] = _served.get(t.get("served_by", "native"), 0) + 1
        _cr_store = data_path("composition_runs.json")
        _cr_row1734 = {**_reply_evidence(_served), 
            "run_id": run_id, "composition_id": cid, "name": comp["name"],
            "owner_id": comp.get("owner_id"),   # §14 (W324) — runs inherit the design's tenant
            **_oi2707.carried_keys(comp),       # W2707 - and its account
            "version": comp.get("version", 1), "objective": objective[:200],
            "commit_ready": commit_ready, "usage_area_supported": _area_ok,
            "run_params_applied": sorted((req.params or {}).keys()),
            #  P3.31 (round 9) - WHAT WAS COMPOSED, kept with the run: the composition can be edited or
            #  deleted afterwards, and "attempted versus not attempted" is a statement about THIS run.
            "composed": [r["id"] for r in comp.get("resources", [])],
            "stand_ins": _stand_ins, "stand_ins_basis": _stand_ins_basis,
            "specification": _spec_link,                                   # P3.31
            "needs_unmet_at_run": [x["resource"] for x in _needs_at_run["unmet"]],     # W763 (FU-899)
            # W491 (refutation) — this filed a resource whose handler RAISED as kind "facility_run" and
            # dropped the error, so the history read it as a facility that ran. The outcome and the error
            # are what happened; the kind stays as what the resource is.
            "real_resources": [{"resource": x["resource"], "endpoint": x.get("endpoint"),
                                "kind": x.get("kind") or _resource_kind(x["resource"]),
                                "outcome": x.get("outcome") or _resource_outcome(x["resource"], x),
                                "outcome_phrase": x.get("outcome_phrase"),
                                "error": x.get("error"),
                                #  ledger v17 R4.1 - `served_by_basis` below says each real resource's calls
                                #  "are on that resource's row"; the row held none of them. Kept when the
                                #  resource reported them, absent when it did not (never defaulted).
                                **{k: x[k] for k in _RUN_ROW_PROVENANCE if k in x},
                                #  W640 - a stand-in is filed AS a stand-in, and the failure it stood in for
                                #  carries what was tried: the history can never read one as the other
                                **({"alternative": x["alternative"]} if x.get("alternative") else {}),
                                **({"alternative_for": x["alternative_for"]} if x.get("alternative_for") else {}),
                                **({"stand_in_label": x["stand_in_label"]} if x.get("stand_in_label") else {}),
                                "duration_ms": x.get("duration_ms")} for x in real_runs],
            "org_cascade_run_id": (org_cascade or {}).get("run_id"),
            "served_by": _served,
            #  ledger v17 R4.1 - read from the prompt trace AND from each real resource's own row
            "any_external": bool(res.get("any_external")) or any(bool(x.get("is_external")) for x in real_runs),
            "any_external_basis": "true when the prompt trace or any real resource's row reports an external call",
            "served_by_basis": ("counts the stages of this composition's own prompt trace, by what served each. "
                                "The calls each REAL resource made are NOT in this figure: they are on that "
                                "resource's row in real_resources"),
            "qms_gate_passed": qa["quality"].get("qms_gate_passed"),
            #  W838 (FU-746) - WHAT WAS HASHED: the gate seals this run's quality record in the document-control
            #  registry, and its hash was not kept on the run
            "quality_record_hash": qa["quality"].get("quality_record_hash"),
            "plan_binding": plan_binding,
            "duration_ms": int((time.perf_counter() - _t0) * 1000),
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        #  W1734 (FU-1850, P3.30) - THE HISTORY APPEND HOLDS THE STORE'S LOCK across its read and its write, as the
        #  refused-run path above does: two runs finishing together, in two threads or two processes, each read the
        #  history and wrote it back, and one row was dropped. The read stays strict (W472: refused, never replaced)
        #  W1762 (P3.30) - the row completes this run's own started row, in place, under the same lock
        _cr_row1734["state"] = RUN_FINISHED
        _cr_row1734["cost"] = _meter2501.cost()          # W2501 (P12.2) - cpu, memory, gpu said; owner and entity named
        _finish_run_row(_cr_row1734)
        run_record = {"persisted": True, "started_row": _started1762}
    except Exception as _exc:
        # W472 — the run happened; whether its record was filed is said, never assumed
        run_record = {"persisted": False, "reason": (str(_exc) if _exc.__class__.__name__ == "StoreUnavailable"
                                                     else f"{_exc.__class__.__name__}: {str(_exc)[:120]}")}

    return {"run_id": run_id, "plan_binding": plan_binding, "run_record": run_record,
            "composition_id": cid, "name": comp["name"], "usage_area": comp.get("usage_area"),
            "objective": objective, "posture": "in-house-first", "quality_assurance": qa,
            "governance_checkpoint": _gov_checkpoint,
            "needs_at_run": _needs_at_run,                                          # W763 (FU-899)
            # W273 — run-time honesty: the design's simulation verdicts (explicit warning when
            # either failed — never silent, never a hard wall) + which resources got per-run overrides.
            "commit_ready": commit_ready, "usage_area_supported": _area_ok,
            "quality_warning": ("The gate could not assess this design's pre-run simulation (floor/template-served): "
                                "commit at your judgement — nothing here certifies it." if commit_ready is None else
                                None if commit_ready else
                                "This design's pre-run simulation did not pass the §10 quality bar"
                                + ("" if _area_ok else " (usage area not declared by every composed resource)")
                                + " — review quality_assurance and consider reconfiguring (PUT /compositions/{cid})."),
            "run_params_applied": sorted((req.params or {}).keys()),
            "stand_ins": _stand_ins, "stand_ins_basis": _stand_ins_basis,      # P3.31 (round 9)
            "specification": _spec_link,
            "org_cascade": org_cascade, "real_resource_runs": real_runs, **res}


# ── Native swarm cascades — first-class reconfigurable resources (user design control) ──
# A swarm cascade is an ordered list of {role, instruction} stages run in-house-first on
# Workstation's OWN resources. Users DEFINE a bespoke cascade (reconfigure the stages), it is
# SAVED as a reusable resource, and can be RE-RUN on demand — the result reports served_by per
# stage so it is provably running on owned resources. (Declared before /{resource_id} so the
# static /swarm* paths win over the dynamic resource lookup.)
_SWARM_STORE = data_path("swarm_cascades.json")


def _load_swarms() -> List[Dict[str, Any]]:
    """The saved cascades, WHOLE, or StoreUnavailable. W507 (FU-008).

    This used to answer `[]` for a store that could not be read, so an unreadable store and an empty one were
    the same answer - and `define` would then write a file holding only the new cascade, discarding every
    saved one. A reader that cannot tell "none" from "I could not look" hands its caller a fact it does not
    have (the W472 class).
    """
    from agentic_core.config import read_json_strict
    return read_json_strict(_SWARM_STORE, list, expect=list)


def _swarms_or_503() -> List[Dict[str, Any]]:
    """The saved cascades, or a 503 that says why. W507 (FU-008).

    `_load_swarms` became strict in this round, which is right — a store that cannot be read must not be
    reported as empty. But a strict reader whose callers do not handle it turns a corrupt store into an
    unhandled 500 with a traceback, which tells the caller nothing and looks like a platform fault rather
    than an unreadable file. Every MUTATING path and every single-item read goes through here.

    503, not 500: the request was well formed and the platform cannot serve it right now. The detail names
    the store and states that nothing was written, because the first question after a failed write is
    whether it half-happened.
    """
    from agentic_core.config import StoreUnavailable
    try:
        return _load_swarms()
    except StoreUnavailable as e:
        raise HTTPException(
            status_code=503,
            detail=(f"The saved swarm cascades could not be read: {e}. Nothing was written, and no cascade "
                    f"was changed or removed. This is a store problem, not a problem with the request."),
        ) from e


def _swarm_lock():
    """The one lock every read-modify-write on the cascade store takes. W507 (FU-008).

    `atomic_write_json` makes each WRITE whole; it does not make a read-modify-write pair atomic. Two
    concurrent defines both read N rows and both write N+1, and one cascade is lost.
    """
    from agentic_core.config import store_lock
    return store_lock(_SWARM_STORE)


#  W576 (FU-316) — THE CAP IS NAMED, so the writer and the reader agree on it. It was the
#  literal 200 here and nowhere else, and the list route counted what remained and called it
#  the total, with nothing saying the oldest cascades had already been discarded.
_SWARM_CAP = 200


def _save_swarms(rows: List[Dict[str, Any]]) -> None:
    from agentic_core import made_files
    made_files.refuse_ended()                         # FU-9911 - erased while this ran: nothing of theirs comes back
    from agentic_core.config import atomic_write_json
    atomic_write_json(_SWARM_STORE, rows[-_SWARM_CAP:])


def _living_vsb_grounding(vsb_id: str) -> str:
    """The LIVING VSB's CURRENT state — name/domain/stage/status, mission, the Chief, and the plan's
    open objectives — so a per-VSB cascade always runs against TODAY, never the frozen establish-time
    snapshot (§7×§5 fine resolution, W267)."""
    try:
        from agentic_core.api.vsb import _load_vsb
        v = _load_vsb(vsb_id)
        if not v:
            return ""
        chief = ((v.get("board") or {}).get("chief") or {}).get("title", "")
        objs: List[str] = []
        try:
            from agentic_core.api.business_plan import _load as _bp_load
            scope = v.get("business_plan_scope") or vsb_id
            objs = [str(o.get("title")) for o in (_bp_load(scope).get("objectives") or [])
                    if o.get("status") in ("planned", "in_progress")][:4]
        except Exception:
            pass
        return ("LIVE VSB state (today, not the establish-time snapshot): "
                f"{v.get('name')} — domain {v.get('domain')}, stage {v.get('stage')}, status {v.get('status')}. "
                f"Mission: {str(v.get('challenge', ''))[:160]}."
                + (f" Chief: {chief}." if chief else "")
                + (f" Open objectives: {', '.join(o for o in objs if o)}." if objs else ""))
    except Exception:
        return ""


#  W670 (ledger v16 R4.5) - THE FOUR STAGES EVERY ESTABLISHED ENTITY IS GIVEN, in one place. Genesis attaches
#  exactly these, and a listing says so by COMPARING a cascade's stages with them when it is read - a stored
#  flag would go stale the moment the owner edits a stage.
PLATFORM_DELIVERY_STAGES = (
    {"role": "ai-ceo", "instruction": "Frame the objective and set the directive for the C-Suite."},
    {"role": "c-suite", "instruction": "Break the directive into specialist workstreams (finance, technical, market, legal/compliance)."},
    {"role": "centre-of-excellence", "instruction": "Produce the specialist deliverable for the highest-priority workstream."},
    {"role": "build-to-order", "instruction": "Integrate the workstreams into a Build-to-Order delivery plan."},
)


def _template_fields(c: dict) -> dict:
    """Two NEW keys for a listed cascade, computed from its stages now. `template` is "platform-default" when
    the stages are the platform's four word for word with no model chosen, and None otherwise."""
    _mine = [(s.get("role"), s.get("instruction"), s.get("model")) for s in (c.get("stages") or [])
             if isinstance(s, dict)]
    same = _mine == [(s["role"], s["instruction"], None) for s in PLATFORM_DELIVERY_STAGES]
    return {"template": "platform-default" if same else None,
            "template_basis": ("the platform's standard four delivery stages, word for word - the same for every "
                               "enterprise; only the context differs. Not composed for this solution" if same else
                               "its stages differ from the platform's standard four, so somebody set them")}


def _capability_digest3007() -> Optional[str]:
    """W3007 (OS-02b) - the incumbents digest in force now (agentic_core/capability_scope.py), None when not read."""
    try:
        from agentic_core import capability_scope as _cs3007
        return _cs3007.capability_digest()
    except Exception:                                       # noqa: BLE001 - a digest not read is said as None
        return None


def register_swarm(name: str, stages: List[Dict[str, str]], context: str = "",
                   usage_area: str = "synthesis", vsb_id: str | None = None,
                   org: List[str] | None = None,
                   owner_id: str | None = None) -> Dict[str, Any]:
    """Persist a bespoke native swarm cascade as a reusable, re-runnable fabric resource and
    return it. Shared by the /swarm/define endpoint and by Genesis (which gives every established
    VSB its OWN cascade) — one path, so per-VSB swarms run through the same owned-resource runner."""
    cascade = {
        "id": f"swarm-{uuid.uuid4().hex[:8]}",
        "owner_id": owner_id,   # §14 (W324) — the owning tenant (None = platform/legacy, admin-only under auth)
        **_oi2707.binding(owner_id),   # W2707 - bound to the account holding that name now
        "name": name,
        "kind": "ai_native_swarm",
        #  W645 (FU-645, ledger v14 R4) - THE STAGE'S REQUESTED MODEL IS SAVED WITH IT. The wire contract has
        #  carried `model` since W509 and the engine has honoured it since W282; this rebuild kept two keys, so
        #  the choice died at save, and a run of the saved cascade reported requests_not_honoured: [] - true
        #  only because nothing had been asked by the time it ran. Unset stays absent ("auto").
        "stages": [{"role": s.get("role", ""), "instruction": s.get("instruction", ""),
                    **({"model": str(s["model"])} if s.get("model") else {})} for s in stages],
        "context": context,
        "usage_area": usage_area,
        "posture": "in-house-first",
        "reusable": True,
        "rerunnable": True,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        #  W3007 (OS-02b, P15.10; merged round G29) - the capability set in force when the cascade was made (the
        #  register's incumbents digest): an entity's stage records cite it, so its history says which capability set
        #  produced it after any later promotion or retirement. Each run carries the digest in force at its own run.
        "capability_digest": _capability_digest3007(),
    }
    if vsb_id:
        cascade["vsb_id"] = vsb_id
    if org:
        cascade["org"] = org
    # W507 (FU-008) - read, append and write as ONE operation. Unserialised, two concurrent defines both
    # read N rows and both wrote N+1, losing a cascade.
    with _swarm_lock():
        rows = _swarms_or_503()
        rows.append(cascade)
        _save_swarms(rows)
    try:
        from agentic_core.organism.biobus import biobus
        biobus.fire_signal("motor", "resource_fabric.swarm.register",
                           f"{name}: {len(cascade['stages'])} stages", 0.5)
    except Exception:
        pass
    return cascade


class SwarmStageSpec(BaseModel):
    role: str
    instruction: str
    # W509 (FU-009) — the OWNED resource this stage asks for: "auto" (in-house-first), "native" (the
    # deterministic floor), "local", or "ollama:<name>". The engine has honoured stage["model"] since
    # W282 and this contract dropped it, so every caller's choice died between the wire and the engine.
    # Unset stays "auto": the field is additive and no existing caller changes behaviour.
    model: Optional[str] = None


class DefineSwarmRequest(BaseModel):
    name: str
    stages: List[SwarmStageSpec]
    context: str = ""
    usage_area: str = "synthesis"
    vsb_id: Optional[str] = None          # bind the cascade to a VSB (its own delivery org)
    org: Optional[List[str]] = None       # the org tiers this cascade embodies (§5 design control)


class UpdateSwarmRequest(BaseModel):
    model_config = STRICT   # W1796 (G14): an edit refuses a field it does not take, by name - see _strict_models
    name: Optional[str] = None
    stages: Optional[List[SwarmStageSpec]] = None
    context: Optional[str] = None
    org: Optional[List[str]] = None


class RunSwarmRequest(BaseModel):
    swarm_id: Optional[str] = None        # run a SAVED cascade …
    stages: List[SwarmStageSpec] = []     # … or an ad-hoc one
    context: str = ""
    agent: str = "fabric-swarm"
    prefer_external: bool = False
    timeout: float = 12.0


@router.post("/swarm/define")
async def define_swarm(req: DefineSwarmRequest, user: dict | None = Depends(get_current_user)):
    """Define + save a bespoke, reusable, re-runnable native swarm cascade (user design control) —
    optionally bound to a VSB as its own delivery org (vsb_id + org tiers).
    §14 (W324): owner-stamped; binding to a VSB requires ACCESS to that VSB (previously any caller
    could bind a cascade to another tenant's entity and update_swarm would write into it)."""
    # W460 (P1.12) — a cascade with no stage (or a blank role/instruction) was saved and then failed at
    # run time with "Provide stages or a saved swarm_id"; refuse it at definition, as update_swarm does.
    # (register_swarm itself is left alone: Genesis calls it with a generated org.)
    if not req.stages or any(not (s.role or "").strip() or not (s.instruction or "").strip() for s in req.stages):
        raise HTTPException(status_code=400, detail="A cascade needs at least one stage, each with a role and an instruction.")
    if req.vsb_id:
        from agentic_core.api.vsb import _require_vsb_access
        _require_vsb_access(req.vsb_id, user if isinstance(user, dict) else None)
    return register_swarm(req.name, [s.model_dump() for s in req.stages],
                          context=req.context, usage_area=req.usage_area,
                          vsb_id=req.vsb_id, org=req.org, owner_id=_fabric_owner(user))


@router.put("/swarm/{sid}")
async def update_swarm(sid: str, req: UpdateSwarmRequest,
                       user: dict | None = Depends(get_current_user)):
    """§7 user design control (W267) — RECONFIGURE a saved swarm cascade, including a VSB's own
    delivery org: edit the name/stages/context/org tiers. `id`, `vsb_id` and `created_at` are
    preserved; POST /swarm/run re-reads the saved stages, so re-runs pick the edits up automatically.
    UEG-logged; the owning VSB entity's native_swarm summary stays in sync."""
    # W507 (FU-008) — the find, the authorisation, the validation, the mutation and the write are ONE
    # locked operation. Unserialised, an edit racing a define read N rows and wrote back a list that never
    # saw the other's cascade, losing it; and authorising outside the lock would authorise against a row
    # another writer could replace before the write.
    #
    # THE VSB WRITE-BACK AND THE UEG LOG STAY OUTSIDE IT, deliberately: both take other stores' locks, and
    # holding the swarm lock across them would establish a swarm->vsb order that any path taking them the
    # other way round would deadlock against. Only the read-modify-write needs serialising.
    with _swarm_lock():
        rows = _swarms_or_503()
        c = next((r for r in rows if r["id"] == sid), None)
        if c is None:
            raise HTTPException(status_code=404, detail=f"Swarm cascade {sid} not found.")
        # §14 (W324) — cascade mutations are owner-scoped; this also guards the VSB
        # write-back below (binding was validated at define time — W324).
        _require_design_access(c, user, "Swarm cascade", sid)
        if req.stages is not None and (not req.stages or any(
                not (s.role or "").strip() or not (s.instruction or "").strip() for s in req.stages)):
            # W460 (refuter) — define refused a blank role/instruction; PUT let a saved cascade be edited into one
            raise HTTPException(status_code=400, detail="A cascade needs at least one stage, each with a role and an instruction.")
        if req.name is not None:
            c["name"] = req.name
        if req.stages is not None:
            c["stages"] = [{"role": s.role, "instruction": s.instruction,
                            **({"model": str(s.model)} if s.model else {})} for s in req.stages]   # W645 (FU-645)
        if req.context is not None:
            c["context"] = req.context
        if req.org is not None:
            c["org"] = req.org
        c["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        _save_swarms(rows)

    # keep the owning VSB entity's native_swarm summary honest with the edited cascade
    if c.get("vsb_id"):
        try:
            from agentic_core.api.vsb import _load_vsb, _save_vsb
            ent = _load_vsb(c["vsb_id"])
            if ent and (ent.get("native_swarm") or {}).get("cascade_id") == sid:
                ent["native_swarm"].update({
                    "name": c["name"], "org": c.get("org", ent["native_swarm"].get("org")),
                    "stages": [s["role"] for s in c["stages"]],
                    "reconfigured_at": c["updated_at"],
                })
                _save_vsb(ent)
        except Exception:
            pass
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({"type": "resource_fabric.swarm.reconfigured", "swarm_id": sid,
                         "vsb_id": c.get("vsb_id"), "stages": len(c["stages"]),
                         "org": c.get("org")})
    except Exception:
        pass
    return c


@router.get("/swarm")
async def list_swarms(vsb_id: Optional[str] = None,
                      user: dict | None = Depends(get_current_user)):
    _u = user if isinstance(user, dict) else None
    # W507 (FU-008) - a store that cannot be read is SAID, never shown as an empty list. An empty
    # list reads as "you have no saved cascades", which is a different statement and the one a user
    # would act on. Payload form rather than a 503 here so the designer can render the reason.
    from agentic_core.config import StoreUnavailable
    try:
        _all = _load_swarms()
    except StoreUnavailable as e:
        # W576 — the same keys as the branch below, so a caller indexing `truncated` here does
        # not get undefined. It is None, not False: the store could not be read, so whether it
        # is at its cap is NOT KNOWN, which is a different answer from "no".
        return {"cascades": [], "total": 0, "unavailable": str(e),
                "truncated": None, "total_basis": ("the store could not be read, so nothing is "
                                                   "listed and no count is possible"),
                "note": ("the saved cascades could not be read whole, so none are listed and nothing is "
                         "written to the store until it can be read - this is not a statement that you "
                         "have none")}
    rows = [c for c in _all if _oi2707.may_reach(_u, c, "owner_id", _SWARM_STORE)]   # §14 (W324); W2707
    if vsb_id:
        rows = [c for c in rows if c.get("vsb_id") == vsb_id]
    # W576 (FU-316) — AN EVICTION THAT REACHES THE READER. The store keeps only the newest
    # _SWARM_CAP cascades; sitting exactly ON the cap is the signal that older ones have
    # already been dropped, so this count is of what REMAINS and not of every cascade saved.
    # The unreadable-store branch above already says its own absence out loud; a truncated
    # store said nothing at all, and a count over it reads as complete.
    _at_cap = len(_all) >= _SWARM_CAP
    rows = [dict(c, **_template_fields(c)) for c in rows]          # W670 (R4.5) - copies; the store is not rewritten
    return {"cascades": rows, "total": len(rows), "truncated": _at_cap,
            "unavailable": None, "note": None,
            "total_basis": (
                f"the {len(rows)} cascade(s) visible to this caller. The store keeps only the "
                f"newest {_SWARM_CAP} and is AT that cap, so older cascades have been dropped "
                f"and this is not a count of every cascade saved" if _at_cap else
                f"every cascade held that this caller may see: {len(rows)} of {len(_all)}, "
                f"under a {_SWARM_CAP}-row cap, so none has been dropped")}


@router.get("/swarm/{sid}")
async def get_swarm(sid: str, user: dict | None = Depends(get_current_user)):
    for c in _swarms_or_503():
        if c["id"] == sid:
            _require_design_access(c, user, "Swarm cascade", sid)
            return dict(c, **_template_fields(c))          # W670 (R4.5)
    raise HTTPException(status_code=404, detail=f"Swarm cascade {sid} not found.")


@router.delete("/swarm/{sid}")
async def delete_swarm(sid: str, user: dict | None = Depends(get_current_user), confirm: Optional[str] = None):
    """§7 (W345) — complete the cascade lifecycle: saved cascades could never be retired from
    anywhere (the audit's secondary finding). Owner-scoped; UEG-logged; a VSB-bound cascade also
    clears the entity's native_swarm pointer so the record stays honest."""
    # W507 (FU-008) - the whole find-check-filter-write runs under one lock, so a delete racing a define
    # cannot write back a list that never saw the other's row. The access check stays INSIDE it: checking
    # outside would authorise against a row another writer could replace before the write.
    with _swarm_lock():
        rows = _swarms_or_503()
        target = next((c for c in rows if c["id"] == sid), None)
        if not target:
            raise HTTPException(status_code=404, detail=f"Swarm cascade {sid} not found.")
        _require_design_access(target, user, "Swarm cascade", sid)
        #  W1797 (G14): retiring a cascade cannot be undone: its name typed back (its id when it has none)
        from agentic_core.api._irreversible import typed_back as _tb1797
        _tb1797(confirm, str(target.get("name") or sid), "the cascade's name")
        keep = [c for c in rows if c["id"] != sid]
        _save_swarms(keep)
    from agentic_core.auth import one_delete                       # G193 (FU-3552)
    journal = one_delete.journal("cascade", sid, user)
    if target.get("vsb_id"):
        try:
            from agentic_core.api.vsb import _load_vsb, _save_vsb
            ent = _load_vsb(target["vsb_id"])
            if ent and (ent.get("native_swarm") or {}).get("cascade_id") == sid:
                ent["native_swarm"] = {**ent["native_swarm"], "retired": True,
                                       "retired_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
                _save_vsb(ent)
        except Exception:
            pass
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({"type": "resource_fabric.swarm.retired", "swarm_id": sid,
                         "vsb_id": target.get("vsb_id")})
    except Exception:
        pass
    return {"deleted": sid, "remaining": len(keep), "journal": journal}


#  W1242c (its review; the Owner's ruling 4 of 2026-11-27) - THE DOMAINS WHOSE ENTITY'S CASCADE DECLARES NOTHING, each
#  with why: those Genesis keeps on the platform, with the two names the AI CEO also reads (W1239). Education is here
#  whatever an education journey may later be ticked for: a cascade's run carries no person's confirmation
#  W1508 - the table is the one per-domain rule's view (ai/data_class.kept_in_domains)
from agentic_core.ai import data_class as _dc1508
_KEPT_DOMAINS1242C = _dc1508.kept_in_domains()


@router.post("/swarm/run")
@spans_run("swarm_run")            # W847 (FU-1121) - the stages' model attempts inside are held
async def run_swarm(req: RunSwarmRequest, user: dict | None = Depends(get_current_user)):
    """Run a swarm cascade (saved via swarm_id, or ad-hoc stages) on Workstation's OWN resources.
    Returns the per-stage trace with served_by + whether any external accelerant was used."""
    stages = [s.model_dump() for s in req.stages]
    context = req.context
    name = "ad-hoc"
    run_vsb_id = None
    grounded_live = False
    if req.swarm_id:
        saved = next((c for c in _swarms_or_503() if c["id"] == req.swarm_id), None)
        if not saved:
            raise HTTPException(status_code=404, detail=f"Swarm cascade {req.swarm_id} not found.")
        _require_design_access(saved, user, "Swarm cascade", req.swarm_id)   # §14 (W324)
        stages = saved["stages"]
        context = req.context or saved.get("context", "")
        name = saved["name"]
        run_vsb_id = saved.get("vsb_id")
        if run_vsb_id:
            # W452 (P1.4) — the entity's own delivery swarm honours its Mode 3 review gates
            from agentic_core.api.vsb import _load_vsb as _gate_load, _refuse_gated
            _gated_vsb = _gate_load(run_vsb_id)
            if _gated_vsb:
                _refuse_gated(_gated_vsb, "swarm run")
        # §7×§5 (W267) — a VSB-bound cascade runs against the LIVING VSB: its CURRENT stage/mission/
        # Chief/open objectives are prepended, so re-runs reflect today, not the establish snapshot.
        if run_vsb_id:
            live = _living_vsb_grounding(run_vsb_id)
            if live:
                context = f"{live}\n\n{context}".strip()
                grounded_live = True
    if not stages:
        raise HTTPException(status_code=400, detail=(f"Saved cascade {req.swarm_id} has no stages." if req.swarm_id
                                                     else "Provide stages or a saved swarm_id to run."))
    #  P3.31 clause 6 (round 9) - THE CEILING IS ENFORCED ON THIS RUN ROUTE TOO, BEFORE ANYTHING RUNS. It was
    #  enforced where a saved COMPOSITION runs and nowhere else, so the same number of stages sent here - as
    #  a saved cascade or typed ad hoc - ran without a bound. Checked after the access and gate checks above
    #  (a caller who may not run this cascade is told that, not its length) and before the constitutional
    #  pre-gate, the model and the ledger: a refused run asks nothing and records nothing.
    from agentic_core.api.instrument_cell import MAX_STAGES as _max_stages, MAX_STAGES_BASIS as _max_basis
    if len(stages) > _max_stages:
        raise HTTPException(status_code=422, detail=(
            f"this cascade holds {len(stages)} stages and a run attempts at most {_max_stages} "
            f"({_max_basis}). Nothing was run."))
    #  W1744 (M18; FU-1906 part b) - AN ASK FOR A RESERVED DOCUMENT IS ANSWERED WITH WHERE HELP IS, before anything runs: the request's
    #  context and each stage's instruction (not the living entity's grounding the run adds)
    from agentic_core.legal import specialist as _sp1744
    _help1744 = _sp1744.reserved_help(("the context", req.context),
                                      *[("a stage's instruction", (s or {}).get("instruction")) for s in stages
                                        if isinstance(s, dict)])
    if _help1744:
        return _sp1744.reserved_help_answer(_help1744, "final", run_id=None, swarm_id=req.swarm_id, trace=[])
    from agentic_core.ai.gateway import run_admitted          # W2909 - the run is admitted by the gateway
    _t0 = time.perf_counter()
    #  W2501 (O01, P12.2) - whose run (the signed-in principal; the saved cascade's own entity) and what it cost
    from agentic_core.molecular import run_cost as _rc2501
    #  review 2 - the owner record_outcome books the run to below (with sign-in off the single user's), so the cost
    #  never says "owner not named, the platform's total alone" of a run booked to an owner
    _own2501 = _fabric_owner(user)
    _meter2501 = _rc2501.Meter(_own2501, run_vsb_id)
    # W509 (FU-009) — the run's own identity, minted BEFORE the run so the outcome row, the ledger entry
    # and the response all cite the same one. Without it a cascade run could not be referred to at all.
    swarm_run_id = f"sr-{uuid.uuid4().hex[:8]}"
    #  W3007 (OS-02b, P15.10; merged round G29) - AN ENTITY'S CASCADE IS LICENCE-SCOPED: what would serve it now, and
    #  each model a stage asks for, must be of a commercial-use licence class, else nothing runs (the class is named,
    #  never the model). The platform's own cascades (no entity) are not scoped.
    _cap3007 = _capability_digest3007()
    if run_vsb_id:
        from agentic_core import capability_scope as _cs3007
        for _st3007 in ([{}] + [s for s in stages if isinstance(s, dict) and s.get("model")]):
            _ref3007 = _cs3007.entity_stage_refusal("native_swarm", run_vsb_id, _st3007.get("model"))
            if _ref3007:
                return {"run_id": swarm_run_id, "swarm_id": req.swarm_id, "vsb_id": run_vsb_id, "refused": True,
                        "trace": [], "final": f"[LICENCE SCOPE] {_ref3007['licence_scope']['basis']}",
                        "licence_scope": _ref3007["licence_scope"], "capability_digest": _cap3007}
    #  W627 (FU-531) - a saved cascade passes the same constitutional pre-gate and checkpoint as /swarm
    from agentic_core.ai.gateway import admit, console_post_gate, withhold_unchecked
    _halt, _tk2909 = admit(req.agent)
    if _halt:
        return {"run_id": swarm_run_id, "swarm_id": req.swarm_id, "refused": True, "trace": [],
                "final": f"[CONSTITUTIONAL REFUSAL] {_halt.get('refused_reason')}", "governance_checkpoint": _halt}
    #  P3.30 (ledger v16 R4.17) - WHOSE WORDS. `context` may by now hold a saved cascade's own text and the
    #  living entity's grounding, which the person did not type, so it is not passed as theirs (the engine's
    #  own rule, W640). What they typed for THIS run is `req.context`, and that is what the floor is told is
    #  theirs; with none typed it is told nothing was said.
    from agentic_core.ai import data_class as _dc899
    #  W1242c - the stages carry the context (a saved cascade's own text and the entity's grounding among it) and their
    #  own instructions: nothing is declared when the religious-content screen flags any of them, and the answer says why
    from agentic_core.religious_domain.subject_screen import class_unless_religious as _cur1242c
    #  W1682 - (FU-1947) by the one rule, whole (domain=""): the three screens over the context and the stages; the
    #  entity a saved cascade is bound to is read below
    _cls1242c = _cur1242c("person_entered", context,
                          *[f"{s.get('role')}: {s.get('instruction')}" for s in stages], domain="")
    #  W1242c (its review; the Owner's ruling 4 of 2026-11-27: religion and care stay on the platform, and so does
    #  children's education) - A CASCADE BOUND TO AN ENTITY RUNS THAT ENTITY'S WORK. Genesis gives every entity one,
    #  with its mission and domain as the context, and kept a religion, care or education journey on the platform by
    #  its domain alone, which no word screen reads. So nothing is declared when the bound entity's domain is one of
    #  those, or its record could not be read, and the answer says why (as the AI CEO reads an entity's domain, W1239)
    if run_vsb_id and _cls1242c["data_class"]:
        try:
            from agentic_core.api.vsb import _load_vsb as _dom_load1242c
            _v1242c = _dom_load1242c(run_vsb_id)
            _dom1242c = str(_v1242c.get("domain") or "").strip().lower() if isinstance(_v1242c, dict) else None
        except Exception:                          # noqa: BLE001 - a record not read is not known to be clear
            _dom1242c = None
        #  W1682 - (FU-1947) the entity's domain is free text past the six: read by the one rule (kept_in), by its
        #  whole name or its own words, so an entity of "care services" is kept as one of "care" is (its words are in
        #  the live grounding the context carries, which the screens above have read)
        _why1242c = (_dc899.kept_in(_dom1242c) if _dom1242c is not None else
                     "the record of the entity it belongs to could not be read, so it is kept on the platform")
        if _why1242c:
            _cls1242c = {"data_class": None,
                         "kept_in": ("nothing was declared, so no call of this request was sent outside the platform: "
                                     + (f"the cascade belongs to an entity of the {_dom1242c} domain, and {_why1242c}"
                                        if _dom1242c else _why1242c)
                                     + ". It was served on the platform; nothing was refused")}
    #  W1508 - a cascade kept on the platform keeps every call made inside it there (data_class.kept_here): a domain
    #  tool or a laboratory a stage runs declares by its own domain, and is not sent out of a kept cascade by it
    with _dc899.declared(_cls1242c["data_class"]), _dc899.kept_here(_cls1242c["kept_in"]), \
            _rc2501.run_for(_own2501, run_vsb_id):  # W899 (FU-610) - what the saved swarm's stages carry; W2501 - its chain
        res = await run_admitted(_tk2909, "swarm", req.agent, stages, context=context,
                                       prefer_external=req.prefer_external, timeout=req.timeout,
                                       user_text=((req.context or "").strip() or None))
    if _cls1242c["kept_in"]:
        res["kept_in"] = _cls1242c["kept_in"]          # W1242c - why no call of it left the platform
    res["governance_checkpoint"] = console_post_gate(req.agent, str(res.get("final") or ""))
    _withhold_trace(withhold_unchecked(res, res["governance_checkpoint"], "final"))   # W2900
    _ms = int((time.perf_counter() - _t0) * 1000)
    _cost2501 = _meter2501.cost()                    # W2501 (P12.2) - kept on the ledger entry and the answer
    # W509 (FU-009) — what genuinely served each stage, and what each stage ASKED for. A stage whose
    # request was not honoured is visible here rather than silently served by something else.
    _servers = [str(t.get("served_by")) for t in (res.get("trace") or []) if t.get("served_by")]
    _unhonoured = [{**_reply_evidence(t.get('served_by')), "step": t.get("step"), "requested": t.get("requested_model"),
                    "served_by": t.get("served_by")}
                   for t in (res.get("trace") or [])
                   if t.get("requested_model") and t.get("requested_model") != t.get("served_by")]
    # operational-excellence learning loop: record the real outcome of this run (VSB-attributed)
    try:
        from agentic_core.api.operational_excellence import record_outcome
        record_outcome("swarm_run", f"swarm:{name}", served_by=(_servers[0] if _servers else "native"),
                       served_by_all=_servers or None, run_id=swarm_run_id,
                       is_external=bool(res.get("any_external")),
                       duration_ms=_ms,
                       success=bool(res.get("trace")),
                       quality_gate=(res.get("quality") or {}).get("qms_gate_passed"),
                       owner_id=_own2501,     # S18.6 (W743) - the entity's budget, under its owner (W2501: its cost's)
                       ref=req.swarm_id, vsb_id=run_vsb_id)
    except Exception:
        pass
    # W509 (FU-009) — the run joins the tamper-evident trail, as define/update/retire already do. A run
    # that changes nothing is still a governed action: it spends metabolic ATP and it routes future work
    # through what it records. Best-effort, and its failure is reported on the response rather than
    # swallowed into a claim that the run was logged.
    ledger = {"logged": False, "why": "not attempted"}
    try:
        from agentic_core.gaas.v5 import UEGLogger
        _e = UEGLogger().log({**_reply_evidence(), "type": "resource_fabric.swarm.run", "run_id": swarm_run_id,
                              "swarm_id": req.swarm_id, "name": name, "vsb_id": run_vsb_id,
                              "stages": len(stages), "served_by": sorted(set(_servers)),
                              "any_external": bool(res.get("any_external")), "duration_ms": _ms,
                              "cost": _cost2501, "capability_digest": _cap3007})
        # UEGLogger.log returns the new root HASH (a string), not an event dict
        ledger = {"logged": True, "ueg_hash": _e if isinstance(_e, str) else None}
    except Exception as e:                                   # noqa: BLE001 — said, never implied
        ledger = {"logged": False, "why": f"{e.__class__.__name__}: {e}"}
    return {"run_id": swarm_run_id, "name": name, "swarm_id": req.swarm_id, "vsb_id": run_vsb_id,
            "grounded_in_live_vsb": grounded_live, "posture": "in-house-first",
            "served_by_all": sorted(set(_servers)) or None,
            "requests_not_honoured": _unhonoured,
            "duration_ms": _ms, "audit": ledger, "cost": _cost2501, "capability_digest": _cap3007, **res}


@router.get("/{resource_id}")
async def get_resource(resource_id: str):
    r = _BY_ID.get(resource_id)
    if not r:
        raise HTTPException(status_code=404, detail=f"Resource {resource_id} not found.")
    return r


def _per_run_needs(pairs: List[tuple]) -> Dict[str, Any]:
    """W763 (FU-899) - each resource's DECLARED needs checked against the configuration THIS preview or run uses.
    A need was checked only when the cell proposed; a composition previewed or run directly was never read against
    it. Reported, never a wall: `unmet` names each resource whose need does not hold with what it was given."""
    from agentic_core.api.instrument_cell import needs_check
    rows = []
    for rid, cfg in pairs:
        if rid not in _BY_ID:
            continue
        try:
            n = needs_check(rid, dict(cfg or {}))
            rows.append({"resource": rid, "state": n.get("state"), "basis": n.get("basis")})
        except Exception as exc:                          # noqa: BLE001 - said, never guessed
            rows.append({"resource": rid, "state": "not_checked", "basis": f"the check failed ({type(exc).__name__})"})
    unmet = [r for r in rows if r["state"] == "unmet"]
    return {"checked": rows, "unmet": unmet, "all_met": not unmet and all(r["state"] == "met" for r in rows),
            "basis": ("each resource's declared needs, read at this call against the configuration this "
                      "preview or run uses (saved parameters plus this call's overrides). A resource whose need "
                      "is unmet is still attempted; this says it was given what it needs or that it was not")}


class ComposeRequest(BaseModel):
    name: str
    resource_ids: List[str]
    usage_area: str = "synthesis"
    config: Dict[str, Dict[str, Any]] = {}   # per-resource param overrides {id: {param: value}}
    #  W915 (FU-609 part 2) - an ephemeral composition declares when it expires (ISO-8601 with its zone)
    expires_at: Optional[str] = None


def _model_configuration(resource_ids: List[str], usage_area: str,
                         config: Dict[str, Dict[str, Any]]) -> tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """MODEL a proposed configuration (no save): resolve the resources with their reconfigured params,
    and derive the pipeline, combined capabilities, class/biomimetic mix, shared usage areas, the params
    still needing values, and any usage-area incompatibilities. The §7 'modelling … before commit'."""
    resolved: List[Dict[str, Any]] = []
    classes: Dict[str, int] = {}
    caps: List[str] = []
    biomimetic = 0
    unset: Dict[str, List[str]] = {}
    shared_areas: Optional[set] = None
    incompatibilities: List[Dict[str, str]] = []
    for rid in resource_ids:
        base = composable(rid)                           # G72 (FU-2680): the static registry, or an admitted tool now
        if base is None:
            raise HTTPException(status_code=400, detail=f"Unknown resource ids: {[rid]}")
        overrides = config.get(rid, {})
        merged = {**base["reconfigurable_params"], **overrides}
        resolved.append({"id": rid, "name": base["name"], "resource_class": base["resource_class"],
                         "endpoint": base["endpoint"], "config": merged})
        classes[base["resource_class"]] = classes.get(base["resource_class"], 0) + 1
        caps.extend(base["capabilities"])
        if base["biomimetic"]:
            biomimetic += 1
        still = [k for k in base["reconfigurable_params"] if k not in overrides]
        if still:
            unset[rid] = still
        areas = set(base["usable_in"])
        shared_areas = areas if shared_areas is None else (shared_areas & areas)
        if usage_area not in base["usable_in"]:
            incompatibilities.append({"id": rid, "name": base["name"],
                                      "reason": f"does not support usage area '{usage_area}'"})
    #  W641 (FU-670, FU-674) - WHAT THE FABRIC WILL ACTUALLY RUN. A resource can be registered and selectable
    #  with no branch in the real-resource handler; composing it adds a prompt stage and runs no engine, and
    #  nothing on the preview said so. Read from the Instrument Cell's availability, at this call.
    _not_run: List[Dict[str, str]] = []
    try:
        from agentic_core.api.instrument_cell import availability as _availability
        for _r in resolved:
            _av = _availability(_r["id"])
            if _av["state"] != "available":
                _not_run.append({"id": _r["id"], "name": _r["name"], "state": _av["state"], "reason": _av["reason"]})
            elif _r["id"] in _NARRATIVE_RESOURCES:
                #  W656 (R4.0) - a narrative resource HAS a handler, so it reads 'available'; its engine still
                #  does not run, and the preview said nothing before the run
                _not_run.append({"id": _r["id"], "name": _r["name"], "state": "narrated",
                                 "reason": "a persona prompt writes a scenario narrative; no simulator or "
                                           "engine runs and nothing is computed"})
        _not_run_basis = ("read from the fabric's real-resource handler at this call; a resource listed here "
                          "contributes a prompt stage and its engine is not run")
    except Exception as _exc:        # the preview still answers; it says it could not check
        _not_run_basis = f"NOT CHECKED - the availability check could not run ({_exc.__class__.__name__})"
    model = {
        "engines_not_run_by_fabric": _not_run,
        "engines_not_run_basis": _not_run_basis,
        "pipeline": [r["name"] for r in resolved],
        "combined_capabilities": sorted(set(caps)),
        "resource_classes": classes,
        "biomimetic_resources": biomimetic,
        "shared_usage_areas": sorted(shared_areas or []),
        "usage_area": usage_area,
        "usage_area_supported_by_all": len(incompatibilities) == 0,
        "incompatibilities": incompatibilities,
        "unset_params": unset,
    }
    # §7→§8 — the living organism's CURRENT state beside this configuration (read-only). Best-effort, fail-soft.
    #  W1209 (FU-1842) - HOW THIS COMPOSITION RUNS, NOT WHETHER IT 'FITS'. This was homeostasis.project(len(resolved)):
    #  the resource count against the grant for four parallel nodes, drawn 'over capacity' in amber for five
    #  resources. But a composition's stages run one after another (the orchestrator assesses them with a request of
    #  1 and awaits each) and its real resources one at a time (the run's loop awaits each); no concurrency limit caps
    #  or refuses that sequence (MAX_STAGES bounds only how many resources a run attempts). No two stages or real
    #  resources run at once. Of the composable resources, only the org cascade runs work at once under a grant of its
    #  own (its C-Suite officer pairs), projected here from the formula the cascade runs on (swarm.cascade_demand) and
    #  the roles the run would read. The model ensemble asks its up-to-five members in parallel inside its one stage,
    #  and no grant governs that.
    #  Read-only throughout (W742): snapshot() and assess(read_only=True) advance no ATP and fire no signal.
    try:
        from agentic_core.ai.native.homeostasis import homeostasis
        from agentic_core.api.instrument_cell import MAX_STAGES as _max1209
        _snap1209 = homeostasis.snapshot()
        _cascade1209 = None
        _org1209 = next((r for r in resolved if r["id"] == "vsb_org_swarm"), None)
        if _org1209 is not None:
            from agentic_core.api.swarm import cascade_demand
            #  W495 (FU-123) - a value equal to its declared placeholder is not the user's design, as the run reads it
            _declared1209 = (_BY_ID.get("vsb_org_swarm") or {}).get("reconfigurable_params") or {}
            _set1209 = {k: v for k, v in (_org1209.get("config") or {}).items() if v != _declared1209.get(k)}

            def _csv1209(v):
                return [s.strip() for s in str(v).replace(";", ",").split(",") if s.strip()]
            _roles, _demand, _requested = cascade_demand(_csv1209(_set1209.get("csuite_roles", "")),
                                                         _csv1209(_set1209.get("coe_specialisms", "")))
            _grant = homeostasis.assess(demand_nodes=_demand, requested_parallel=_requested, read_only=True)
            _granted = max(1, int(_grant.get("max_parallel", 1)))
            _held = bool((_grant.get("work_budget") or {}).get("holds"))
            _cascade1209 = {
                "requested_parallel": _requested,
                "demand_nodes": _demand,
                "granted_parallel": _granted,
                "held_by_work_budget": _held,
                "basis": (f"granted now, read without advancing anything: the org cascade asks for {_requested} "
                          f"C-Suite officer pair(s) at once, one per role ({', '.join(_roles)}; at most 4), for a "
                          f"demand of {_demand} nodes, and the controller grants {_granted}"
                          + ("; the platform's work budget holds, so its officers run one pair at a time" if _held
                             else "")
                          + ". The grant is read again when the run starts and can differ by then (the immune "
                            "posture, the platform's work budget, the circadian cycle)"),
            }
        model["organism_capacity"] = {
            "projected_posture": _snap1209.get("posture"),
            "organism": _snap1209.get("organism"),
            "work_budget": _snap1209.get("work_budget"),
            "stage_concurrency": 1,
            "stage_concurrency_basis": (
                "a composition's stages run one after another, and its real resources one at a time; for "
                "concurrency nothing caps or refuses that sequence (only the declared ceiling of "
                f"{_max1209} stages bounds how many resources a run attempts), and a held work budget changes "
                "nothing about it. Of its resources, only the org cascade runs work at once under a concurrency "
                "grant of its own (its C-Suite officer pairs); the model ensemble asks its members in parallel "
                "inside its one stage, and no grant governs that"),
            "cascade": _cascade1209,
        }
    except Exception:
        model["organism_capacity"] = None
    return resolved, model


async def _simulate_configuration(name: str, resource_ids: List[str], usage_area: str,
                                  config: Dict[str, Dict[str, Any]], *, preview: bool = False):
    """MODEL + SIMULATE a configuration before commit (§7): the config plan is gated by the living QMS
    (held to the §10 bar, recorded within the §8 organism). W449: the plan text is a deterministic
    TEMPLATE built from the resource names it is then measured against, so the gate records it "not
    assessable" (served_by="template") rather than "pass". commit_ready iff the gate did not FAIL
    (a not-assessable verdict neither blocks nor certifies) AND every selected resource supports the
    chosen usage area.

    W1197 (FU-1841) - preview=True is the preview's own call (POST /compose/simulate): the gate's verdict, the
    compliance screen and the bar are computed and nothing is recorded (assure_delivery's record=False). POST
    /compose and PUT /compositions/{cid} call it as a save, and gate and seal the same text."""
    resolved, model = _model_configuration(resource_ids, usage_area, config)
    n = len(resolved)
    plan_text = (f"Configuration '{name}' for usage area '{usage_area}', composing {n} resources: "
                 + ", ".join(model["pipeline"]) + ". Combined capabilities: "
                 + ", ".join(model["combined_capabilities"][:24]) + ".") if n else ""
    qa = await assure_delivery(plan_text, [r["name"] for r in resolved], label="composition",
                               served_by="template", record=not preview)
    if preview:     # W1197 (FU-1841) - the preview names the doors that do seal this text
        _q1197 = qa["quality"]
        _q1197["document_control_basis"] = (str(_q1197.get("document_control_basis") or "not recorded")
                                            + "; POST /compose and PUT /compositions/{cid} gate and seal the same text")
    # W475 (ledger v4 R4.2) — tri-state: True (gate passed, areas supported) · False (gate failed or an area
    # unsupported) · None (the gate could NOT assess — a template/floor-served simulation is not 'ready').
    _gate = qa["quality"].get("qms_gate_passed")
    if _gate is False or not model["usage_area_supported_by_all"]:
        commit_ready = False
    elif _gate is None:
        commit_ready = None
    else:
        commit_ready = True
    return resolved, model, qa, commit_ready


#  W810 (FU-900) - A SPAWNER IS NOT A STAGE. Two registered spawners (a VSB spawn pipeline and Genesis's establish)
#  were selectable and composable, and the listing said the fabric runs no engine for them: composing one ran a
#  prompt stage under its name and created nothing. Refused at every door a composition passes, naming the door that
#  does establish an entity.
def _refuse_spawners(resource_ids: List[str]) -> None:
    _sp = [rid for rid in resource_ids if (_BY_ID.get(rid) or {}).get("type") == "spawner"]
    if _sp:
        raise HTTPException(status_code=422, detail=(
            f"{', '.join(_sp)} {'establishes' if len(_sp) == 1 else 'establish'} an entity, and the fabric does not "
            f"start one: composed, a spawner ran a prompt stage under its name and created nothing. Nothing was "
            f"modelled, saved or run. Establish an entity through Genesis (/genesis)."))


@router.post("/compose/simulate")
async def simulate_composition(req: ComposeRequest):
    """§7 — MODEL + SIMULATE a configuration BEFORE commit. Returns the modelled structure + a living-QMS
    simulation (gate + §10 bar + §8 organism) + commit-readiness. Nothing is saved, and nothing is recorded
    (W1197, FU-1841): the gate's verdict and the compliance screen are computed, and no quality record is sealed,
    no event logged, no signal fired and nothing filed with the immune system. POST /compose and PUT
    /compositions/{cid} gate and seal the same text."""
    unknown = [rid for rid in req.resource_ids if composable(rid) is None]   # G72 (FU-2680): an admitted tool too
    if unknown:
        raise HTTPException(status_code=400, detail=f"Unknown resource ids: {unknown}")
    if not req.resource_ids:
        raise HTTPException(status_code=400, detail="Select at least one resource to model.")
    _refuse_spawners(req.resource_ids)          # W810 (FU-900)
    resolved, model, qa, commit_ready = await _simulate_configuration(
        req.name or "(unnamed)", req.resource_ids, req.usage_area, req.config, preview=True)   # W1197 (FU-1841)
    return {"name": req.name, "usage_area": req.usage_area, "resources": resolved,
            "model": model, "simulation": qa, "commit_ready": commit_ready, "saved": False,
            "needs_with_this_configuration": _per_run_needs(                       # W763 (FU-899)
                [(rid, {**((composable(rid) or {}).get("reconfigurable_params") or {}), **(req.config.get(rid) or {})})
                 for rid in req.resource_ids]),
            "note": ("Modelled before commit (§7) — not saved, and nothing recorded: the gate's verdict and the "
                     "compliance screen were computed, and no quality record was sealed, no event logged, no "
                     "signal fired and nothing filed with the immune system; POST /compose and PUT "
                     "/compositions/{cid} gate and seal the same text. NOTHING WAS RUN: no resource was "
                     "executed or "
                     "dry-run; this is a static reading of the selection plus a quality gate over a one-"
                     "sentence description of it. Adjust the design, then compose.")}


@router.post("/compose")
async def compose(req: ComposeRequest, user: dict | None = Depends(get_current_user)):
    """Combine selected resources into a named, reusable, re-runnable configuration — modelled +
    QMS-gated, and document-controlled under the QMS on commit (the saved config carries its model +
    quality record)."""
    unknown = [rid for rid in req.resource_ids if composable(rid) is None]   # G72 (FU-2680): an admitted tool too
    if unknown:
        raise HTTPException(status_code=400, detail=f"Unknown resource ids: {unknown}")
    _refuse_spawners(req.resource_ids)          # W810 (FU-900)
    _expires = _parse_expiry(req.expires_at) if req.expires_at is not None else None   # W915 (FU-609 part 2)

    resolved, model, qa, commit_ready = await _simulate_configuration(
        req.name, req.resource_ids, req.usage_area, req.config)

    composition = {
        "id": f"comp-{uuid.uuid4().hex[:8]}",
        "owner_id": _fabric_owner(user),   # §14 (W324) — server-stamped ownership
        **_oi2707.binding(_fabric_owner(user), user),   # W2707 - bound to the maker's account id
        "name": req.name,
        "usage_area": req.usage_area,
        "resources": resolved,
        "model": model,
        "quality_assurance": qa,
        "commit_ready": commit_ready,
        "reusable": True,
        "rerunnable": True,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        **({"expires_at": _expires} if _expires else {}),        # W915 (FU-609 part 2)
    }
    with _compositions_lock():                                   # W728 - whole read, inside the lock
        rows = _compositions_for_write()
        rows.append(composition)
        _save_compositions(rows)

    try:
        from agentic_core.organism.biobus import biobus
        biobus.fire_signal("motor", "resource_fabric.compose",
                           f"{req.name}: {len(resolved)} resources", 0.6)
    except Exception:
        pass

    return composition
