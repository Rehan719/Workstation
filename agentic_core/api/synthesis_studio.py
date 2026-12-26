"""
Human Synthesis Studio — End-to-end Concept to Commercialisation cascade.

This is the flagship BTO (Business Transformation Office) workflow:

  User describes a challenge →
  AI CEO initiates cascade →
  Multi-agent swarm synthesises:
    1. Challenge analysis + opportunity mapping
    2. Solution concept design
    3. VSB entity structure (AI CEO + C-Suite + CoE + BTO)
    4. Business Model Canvas
    5. QMS / BMS / DCS framework
    6. Go-to-market + commercialisation strategy
    7. Regulatory / legal / compliance map
    8. Digital twin simulation design
    9. Launch roadmap
  → Delivers complete VSB entity package as a spawned project

  POST /api/v1/studio/synthesise      — full cascade (SSE streaming)
  POST /api/v1/studio/vsb/spawn       — RETIRED (Owner ruling 2026-10-11): answers 410 and creates nothing.
                                        Genesis is the one door that establishes an enterprise. The code is kept.
  GET  /api/v1/studio/vsb/{entity_id} — retrieve spawned VSB entity
  GET  /api/v1/studio/vsb             — list all VSB entities
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from agentic_core.config import data_path
from typing import AsyncIterator

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from agentic_core.interop.agui.adapter import respond as agui_respond   # W3315 (AP-16, G31): the one adapter call

from agentic_core.auth.core import get_current_user
from pydantic import BaseModel

from agentic_core.ai.figures_rule import SAID_TO_THE_MODEL as _FIGURES   # G155 (FU-3443): no invented figure
from agentic_core.ai.gateway import gateway
from agentic_core.organism.biobus import biobus
from agentic_core.api._ai_provenance import (reply_evidence as _reply_evidence)   # W727

router = APIRouter(prefix="/api/v1/studio", tags=["synthesis-studio"])

_VSB_STORE = data_path("vsb_entities")
_VSB_STORE.mkdir(parents=True, exist_ok=True)


# ── VSB Entity model ──────────────────────────────────────────────────────────

def _vsb_path(entity_id: str) -> Path:
    return _VSB_STORE / f"{entity_id}.json"


def _load_vsb(entity_id: str) -> dict | None:
    p = _vsb_path(entity_id)
    if p.exists():
        try:
            d = json.loads(p.read_text())
        except Exception:
            return None
        if isinstance(d, dict):
            from agentic_core.api.vsb import _remember
            _remember(d)                             # G82 (FU-2927) - what this writer read, for the locked merge
        return d
    return None


def _save_vsb(entity: dict) -> None:
    #  G82 (FU-2927) - the entity store's ONE writer (vsb._save_vsb): the owner's binding, the reviewer's mark, the
    #  file's lock across its read and its write, and the merge with what another writer wrote meanwhile. This module
    #  wrote the whole record with no lock.
    from agentic_core.api import vsb as _vsb2927
    _vsb2927._save_vsb(entity, _vsb_path(entity["entity_id"]))


def _listed_mtime(p) -> float:
    """PR 471 - a record listed and then removed (or replaced) before its time is read is sorted last, not a
    FileNotFoundError for the whole list; its read below passes over it. The writer's temporary files
    (".<name>.<random>.tmp") never match "*.json", so a listing never sees one."""
    try:
        return p.stat().st_mtime
    except OSError:
        return 0.0


def _list_vsb() -> list[dict]:
    entities = []
    for p in sorted(_VSB_STORE.glob("*.json"), key=_listed_mtime, reverse=True):
        try:
            entities.append(json.loads(p.read_text()))
        except Exception:
            pass
    return entities


# ── Cascade synthesis ─────────────────────────────────────────────────────────

_CASCADE_STAGES = [
    ("challenge_analysis",     "CHALLENGE ANALYSIS",     "Analysing the challenge and mapping opportunity space"),
    ("solution_concept",       "SOLUTION CONCEPT",       "Designing the most effective solution concept"),
    ("vsb_structure",          "VSB ENTITY STRUCTURE",   "Designing AI CEO, C-Suite, CoE, and BTO structure"),
    ("business_model",         "BUSINESS MODEL",         "Building Business Model Canvas and revenue architecture"),
    ("management_systems",     "MANAGEMENT SYSTEMS",     "Designing QMS, BMS, DCS, and EMS frameworks"),
    ("regulatory_map",         "REGULATORY MAP",         "Mapping legal, regulatory, and compliance requirements"),
    ("go_to_market",           "GO-TO-MARKET",           "Designing commercialisation and launch strategy"),
    ("digital_twin",           "DIGITAL TWIN",           "Designing digital twin simulation model"),
    ("launch_roadmap",         "LAUNCH ROADMAP",         "Building 90-day launch roadmap with milestones"),
]

_STAGE_PROMPTS: dict[str, str] = {
    "challenge_analysis": (
        "You are the AI CEO of a Virtual Sovereign Business. "
        "Conduct a rigorous analysis of the following challenge.\n\n"
        "CHALLENGE: {challenge}\nDOMAIN: {domain}\nREALM: {realm}\n\n"
        "Deliver:\n"
        "## Challenge Definition (precise problem statement)\n"
        "## Root Cause Analysis (5 Whys or Fishbone)\n"
        "## Opportunity Mapping (what value can be created)\n"
        "## Affected Stakeholders (who benefits and how)\n"
        "## Who Buys And How To Count Them (the published sources a person can look up; no figure)\n"
        "## Urgency and Impact Score (1-10 each with rationale)\n"
        "## Solution Feasibility Assessment\n"
    ),
    "solution_concept": (
        "Building on the challenge analysis, design the optimal solution concept.\n\n"
        "CHALLENGE: {challenge}\nDOMAIN: {domain}\n\n"
        "Deliver:\n"
        "## Core Solution Concept (what it is in one paragraph)\n"
        "## Key Innovation (what makes this different/better)\n"
        "## Product/Service Definition (what the customer receives)\n"
        "## Technology Stack Recommendation\n"
        "## IP and Differentiation Strategy\n"
        "## Proof of Concept Design (minimal experiment to validate)\n"
        "## Success Metrics (how we know it works)\n"
    ),
    "vsb_structure": (
        "Design the Virtual Sovereign Business (VSB) entity structure for this solution.\n\n"
        "CHALLENGE: {challenge}\nSOLUTION: {solution_name}\nDOMAIN: {domain}\n\n"
        "Deliver:\n"
        "## AI CEO Role and Decision Authority\n"
        "## C-Suite Structure (CFO, CTO, CMO, COO, CLO — roles and responsibilities)\n"
        "## Centres of Excellence (CoE) — which specialisms are needed\n"
        "## Business Transformation Office (BTO) — transformation workstreams\n"
        "## AI Agent Swarm Design (which agents, what they do, how they cascade)\n"
        "## Governance Structure (decision rights, escalation paths)\n"
        "## Resource Requirements (AI tools, human oversight, external expertise)\n"
    ),
    "business_model": (
        "Design the complete business model for this VSB entity.\n\n"
        "CHALLENGE: {challenge}\nSOLUTION: {solution_name}\nDOMAIN: {domain}\n\n"
        "Complete Business Model Canvas:\n"
        "## Value Proposition (what pain do we solve, what gain do we create)\n"
        "## Customer Segments (who are the early adopters, early majority)\n"
        "## Channels (how we reach and serve customers)\n"
        "## Customer Relationships (how we acquire, retain, grow)\n"
        "## Revenue Streams (pricing model and how each stream earns)\n"
        "## Key Resources (AI, IP, data, partnerships)\n"
        "## Key Activities (what must the VSB execute excellently)\n"
        "## Key Partnerships (who we need in the ecosystem)\n"
        "## Cost Structure (fixed vs variable)\n"
        "## Assumptions To Fill In (customers, prices and costs: each the person's stated figure or \"not stated\")\n"
    ),
    "management_systems": (
        "Design the integrated management systems for this VSB entity.\n\n"
        "SOLUTION: {solution_name}\nDOMAIN: {domain}\n\n"
        "Deliver:\n"
        "## Quality Management System (QMS) — a framework outline, its headings modelled on ISO 9001's\n"
        "   - Quality policy, objectives, KPIs\n"
        "   - Document control procedures\n"
        "   - Non-conformance and corrective action process\n"
        "   - Internal audit schedule\n"
        "## Business Management System (BMS)\n"
        "   - Balanced Scorecard (financial, customer, process, learning perspectives)\n"
        "   - OKR framework (3 objectives with key results)\n"
        "## Document Control System (DCS)\n"
        "   - Document taxonomy and naming convention\n"
        "   - Version control and approval workflow\n"
        "## Environmental Management System (EMS) — environmental considerations\n"
        "## AI Governance Framework\n"
    ),
    "regulatory_map": (
        "Map the regulatory, legal, and compliance landscape for this solution.\n\n"
        "CHALLENGE: {challenge}\nSOLUTION: {solution_name}\nDOMAIN: {domain}\nREALM: {realm}\n\n"
        "Deliver:\n"
        "## Applicable Legislation and Regulations (jurisdiction-specific)\n"
        "## Licensing and Permits Required\n"
        "## Data Protection and Privacy Compliance (GDPR/UK GDPR/other)\n"
        "## Health and Safety Requirements\n"
        "## Industry-Specific Standards and Accreditations\n"
        "## Ethical Compliance Requirements (AI ethics, fairness, transparency)\n"
        "## Intellectual Property Protection Strategy\n"
        "## Regulatory Risk Register (top 5 risks with mitigations)\n"
        "## Compliance Timeline and Action Plan\n"
    ),
    "go_to_market": (
        "Design the go-to-market and commercialisation strategy.\n\n"
        "SOLUTION: {solution_name}\nDOMAIN: {domain}\nREALM: {realm}\n\n"
        "Deliver:\n"
        "## Market Entry Strategy (beachhead market, expansion path)\n"
        "## Ideal Customer Profile (ICP) — 3 detailed personas\n"
        "## Value Proposition Messaging (headline, tagline, elevator pitch)\n"
        "## Sales Strategy (channels, sales motion, pricing)\n"
        "## Marketing Strategy (content, digital, partnerships, events)\n"
        "## Partnerships and Distribution Strategy\n"
        "## Launch Campaign Design (pre-launch, launch, post-launch)\n"
        "## 90-Day Measures (what to measure, and the targets the person must set)\n"
        "## Customer Success and Retention Strategy\n"
    ),
    "digital_twin": (
        "Design a digital twin simulation model for this solution.\n\n"
        "CHALLENGE: {challenge}\nSOLUTION: {solution_name}\nDOMAIN: {domain}\n\n"
        "Deliver:\n"
        "## Digital Twin Architecture (what systems/processes are modelled)\n"
        "## Data Inputs (what real-world data feeds the model)\n"
        "## Model Components (agents, environments, feedback loops)\n"
        "## Simulation Scenarios (3-5 key scenarios to test)\n"
        "## Validation Methodology (how we know the model is accurate)\n"
        "## Key Outputs and Metrics (what the simulation measures)\n"
        "## Integration with Physical Systems\n"
        "## AI/ML Models Required\n"
        "## Failure Mode Analysis (what the twin helps us anticipate)\n"
    ),
    "launch_roadmap": (
        "Build the 90-day launch roadmap for this VSB entity.\n\n"
        "SOLUTION: {solution_name}\nDOMAIN: {domain}\n\n"
        "Deliver:\n"
        "## Phase 1: Foundation (Days 1-30)\n"
        "   - Legal entity establishment steps\n"
        "   - Core team/AI agent configuration\n"
        "   - Management systems setup\n"
        "   - MVP development milestones\n"
        "## Phase 2: Validation (Days 31-60)\n"
        "   - Beta customer acquisition\n"
        "   - Product/market fit validation\n"
        "   - Regulatory clearances\n"
        "   - The first sale: what it needs\n"
        "## Phase 3: Launch (Days 61-90)\n"
        "   - Public launch activities\n"
        "   - Scale-up plan\n"
        ""
        "   - What the next year depends on\n"
        "## Critical Path (dependencies and blockers)\n"
        "## What Launching Spends On (each item's cost: the person's stated figure or \"not stated\")\n"
        "## Decision Gates (go/no-go criteria at each phase)\n"
    ),
}


_STAGE_PROMPTS = {k: v + "\n" + _FIGURES + "\n" for k, v in _STAGE_PROMPTS.items()}   # G155 (FU-3443)

from agentic_core.ai import data_class as _dc1508      # W1508 - the one per-domain rule


#  W1508 - THE LABORATORY'S CASCADE DECLARES WHAT IT CARRIES, by the one per-domain rule (ai/data_class.declares_by_domain):
#  its domain, then the religious-content screen over the challenge and the solution's name. The fabric runs it as a
#  composition's laboratory, inside the composition's class: a religion or care laboratory now stays on the platform
#  whatever that class is, and says why (kept_in).
@_dc1508.declares_by_domain(lambda a: (a.get("domain"), (a.get("challenge"), a.get("solution_name"))))
async def run_lab_cascade(challenge: str, realm: str = "enterprise", domain: str = "general",
                          solution_name: str = "", max_stages: int = 3) -> dict:
    """Run the §7 Laboratory's concept→commercialisation cascade NON-streaming and WITHOUT spawning a
    VSB/project (compose-mode), on the OWNED native swarm (§6). Shared by the §7 fabric composition
    dispatch so a composed Laboratory runs its genuine multi-stage engine — rerunnable + reusable
    without proliferating entities. `max_stages` bounds how many of the 9 cascade stages run (the live
    /synthesise endpoint runs the full cascade + spawns; this runs a configurable prefix)."""
    solution_name = solution_name or f"{domain.title()} Solution"
    stages = _CASCADE_STAGES if not max_stages else _CASCADE_STAGES[:max(1, min(max_stages, len(_CASCADE_STAGES)))]
    results: dict[str, str] = {}
    served: dict[str, int] = {}
    for stage_key, _stage_label, _stage_desc in stages:
        prompt = _STAGE_PROMPTS[stage_key].format(
            challenge=challenge, domain=domain, realm=realm, solution_name=solution_name,
            solution=results.get("solution_concept", "")[:200])
        meta = await gateway.query_meta(prompt, agent=f"studio_{stage_key}", augment=False,
                                        user_text=(challenge or None))   # W640
        results[stage_key] = meta.get("output", "") or ""
        sb = meta.get("served_by", "native")
        served[sb] = served.get(sb, 0) + 1
    return {**_reply_evidence(), "stages": results, "stages_run": len(stages), "served_by": served}


class SynthesiseRequest(BaseModel):
    challenge: str
    parent_vsb: str = ""     # P3.26 cl.(1) — "" means NO PARENT; an unresolvable id is refused
    realm: str = "enterprise"
    domain: str = "general"
    solution_name: str = ""
    context: str = ""


#  W672 (OWNER RULING 2026-10-11) - THIS ROUTE IS RETIRED WITH THE STUDIO SPAWN. It composed nine stages and
#  then saved an entity: a second door to an enterprise, called by no page. The refusal is raised in the
#  handler, BEFORE the stream is opened - inside the generator the status would already be 200 and the
#  refusal could not be received. The code below is kept; False restores the door exactly as it was. The
#  fabric's laboratory cascade is `run_lab_cascade`, a function that saves no entity, and is not retired.
STUDIO_SYNTHESISE_RETIRED = True
STUDIO_SYNTHESISE_RETIRED_REASON = (
    "This door is retired (Owner ruling 2026-10-11): one door establishes an enterprise, and it is Genesis. "
    "Nothing was composed and nothing was created. Establish through the Genesis page (/genesis), or POST "
    "/api/v1/genesis/establish. This route's code is kept and the retirement is reversible.")


@router.post("/synthesise")
async def synthesise(req: SynthesiseRequest, request: Request,
                     user: dict | None = Depends(get_current_user)) -> StreamingResponse:
    """
    Full concept-to-commercialisation synthesis cascade (SSE streaming).
    Runs 9 AI stages, streaming results as they complete.
    """
    if STUDIO_SYNTHESISE_RETIRED:      # read at call time; refused before anything is composed or stored
        from fastapi import HTTPException
        raise HTTPException(status_code=410, detail=STUDIO_SYNTHESISE_RETIRED_REASON)
    solution_name = req.solution_name or f"{req.domain.title()} Solution"
    # W505 (P2.6) — the run is recorded against the PRINCIPAL where there is one, as /vsb/spawn already
    # does. This route had no dependency at all, so nothing tied a synthesis to whoever asked for it.
    #  W753 (FU-1048) - this route names no owner: with sign-in off the entity carries the configured single-user
    #  owner, never the old label; with it on, the signed-in person, as before
    from agentic_core.auth.core import entity_owner_stamp as _eos753
    _own753 = _eos753(user, "")
    owner_id = _own753["owner_id"]
    synthesis_id = uuid.uuid4().hex[:12]
    start = time.perf_counter()
    results: dict[str, str] = {}
    provenance: dict[str, dict] = {}     # W627 (FU-529) - who served each stage, kept for the durable record

    async def stream() -> AsyncIterator[str]:
        # Announce start
        biobus.fire_signal("cognitive", "studio.synthesise", f"BTO cascade initiated: {req.challenge[:80]}", 0.9)
        yield f'data: {json.dumps({"stage": "init", "synthesis_id": synthesis_id, "total_stages": len(_CASCADE_STAGES), "challenge": req.challenge})}\n\n'

        for i, (stage_key, stage_label, stage_desc) in enumerate(_CASCADE_STAGES):
            yield f'data: {json.dumps({"stage": "start", "stage_key": stage_key, "stage_label": stage_label, "description": stage_desc, "stage_num": i + 1})}\n\n'

            prompt_template = _STAGE_PROMPTS[stage_key]
            prompt = prompt_template.format(
                challenge=req.challenge,
                domain=req.domain,
                realm=req.realm,
                solution_name=solution_name,
                solution=results.get("solution_concept", "")[:200],
            )

            # W506 (P2.2) - an SSE engine carries provenance on EVERY stage event, which the item names
            # explicitly; a reader watching the stream must not have to wait for the final record.
            # §17.5 invariant 1 (W343, FU-276) — the caller's identity reaches the memory layer, or what they asked for is stored where even they cannot recall it.
            _owner_id = user.get("username") if isinstance(user, dict) else None
            _st = await gateway.query_meta(prompt, agent=f"studio_{stage_key}", augment=False, owner_id=_owner_id,
                                           user_text=(req.challenge or None))   # W640
            stage_content = _st.get("output", "")
            results[stage_key] = stage_content
            _stage_served = _st.get("served_by")
            _stage_ext = bool(_st.get("is_external"))
            provenance[stage_key] = {**_reply_evidence(_stage_served), "served_by": _stage_served, "is_external": _stage_ext}

            #  W627 (FU-529) - the provenance computed above now RIDES the event, as the comment says it must
            yield f'data: {json.dumps({**_reply_evidence(_stage_served), "stage": "complete", "stage_key": stage_key, "stage_label": stage_label, "content": stage_content, "stage_num": i + 1, "served_by": _stage_served, "is_external": _stage_ext})}\n\n'

        # Spawn the VSB entity
        entity_id = f"vsb-{synthesis_id[:8]}"
        entity = {
            "entity_id": entity_id,
            # W505 (P2.6) - a studio-born VSB had NO owner_id, while a /vsb/spawn-born one has had one since
            # §17.5. Every owner check on a VSB reads this field, so an unowned entity was reachable by
            # anyone once auth was on - including by the cascade scope check added this round.
            "owner_id": owner_id,
            "owner_stamped": True, "owner_stamp_basis": _own753["owner_stamp_basis"],   # W753 (FU-1048)
            "synthesis_id": synthesis_id,
            "challenge": req.challenge,
            "solution_name": solution_name,
            "realm": req.realm,
            "domain": req.domain,
            "status": "active",
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "stages": results,
            "duration_seconds": round(time.perf_counter() - start, 1),
        }
        #  W627 (FU-529) - the durable record says who wrote its stages. Saved as an 'active' VSB with no
        #  provenance, nine floor scaffolds read as a synthesised enterprise.
        _served = [p.get("served_by") for p in provenance.values()]
        _floor = sum(1 for s in _served if s in ("native", None))
        entity["ai_provenance"] = {
            "stages": provenance,
            "floor_composed_stages": _floor, "total_stages": len(_served),
            "basis": (f"{_floor} of {len(_served)} stage(s) were composed by the native floor - structured "
                      f"scaffolds from the challenge's labelled fields, not model analysis; content pending "
                      f"the owned model" if _floor else
                      f"every stage was served by a model ({', '.join(sorted({str(s) for s in _served}))})"),
        }
        if _served and _floor == len(_served):
            entity["status_basis"] = ("active as a record; every stage is a floor scaffold, so nothing here "
                                      "was synthesised by a model yet")
        # §3.3 invariant — the cascade-born VSB also carries Board + Chief + living economy + plan.
        #  G62b (FU-2089's pattern) - the roster entry enrich makes is undone if the entity is not saved
        from agentic_core.api.vsb import roster_had as _had62b_of, roster_undone_unsaved as _undo62b
        _had62b, _saved62b = _had62b_of(entity_id), False
        try:
            try:
                from agentic_core.api.vsb import enrich_vsb_entity
                enrich_vsb_entity(entity, owner_id=owner_id, problem=req.challenge, domain=req.domain,
                                  parent_vsb=getattr(req, 'parent_vsb', '') or '')
            except Exception:
                pass
            _save_vsb(entity)
            _saved62b = True
        finally:
            _undo62b(entity_id, _had62b, _saved62b)
        biobus.record_operation("bto_cascade", "studio.synthesise", success=True, payload=f"{entity_id} [{req.domain}]")
        biobus.fire_signal("motor", "studio.vsb_launch", f"VSB entity created: {entity_id} — {solution_name}", 0.9)

        # Also create a project for lifecycle tracking
        try:
            from agentic_core.projects.api import _save
            from agentic_core.projects.api import Project
            project = Project(
                id=synthesis_id,
                title=f"[VSB] {solution_name}",
                description=req.challenge[:500],
                realm=req.realm,
                domain=req.domain,
                stage="prototype",
                status="idle",
                outputs=[],
                created_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                updated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            )
            _save(project)
        except Exception:
            pass

        duration_ms = int((time.perf_counter() - start) * 1000)
        yield f'data: {json.dumps({"stage": "done", "synthesis_id": synthesis_id, "entity_id": entity_id, "solution_name": solution_name, "duration_ms": duration_ms, "stages_completed": len(_CASCADE_STAGES), "entity_status": entity.get("status"), "status_basis": entity.get("status_basis"), "first_screen": (entity.get("first_screen") or {}).get("overall")})}\n\n'

    #  W3315 (AP-16, G31) - answered through the one adapter (the route stays retired: 410 above, before anything runs)
    return agui_respond(request, stream(), route="/api/v1/studio/synthesise", user=user)


# ── VSB Entity management ─────────────────────────────────────────────────────

#  P3.30 r5 (Owner ruling 2026-10-11) - ONE DOOR ESTABLISHES AN ENTERPRISE, AND IT IS GENESIS.
#  This route was a second door no page called: it registered a living entity with a board, an economy and a
#  plan from one model call, with none of the journey's evidence, gates or naming. It is RETIRED AS A
#  REVERSIBLE MOVE. A single route cannot be moved to _archive/ without taking its module, and this module
#  still serves the cascade and the entity reads, so the retirement is one constant: while it is True the
#  route answers 410 before anything is composed or stored, and every line of the handler below is kept.
#  Setting it to False restores the door exactly as it was; the tests that guard the kept code do that.
STUDIO_SPAWN_RETIRED = True
STUDIO_SPAWN_RETIRED_REASON = (
    "This door is retired (Owner ruling 2026-10-11): one door establishes an enterprise, and it is Genesis. "
    "Nothing was created. Establish through the Genesis page (/genesis), or POST /api/v1/genesis/establish. "
    "This route's code is kept and the retirement is reversible.")


class SpawnRequest(BaseModel):
    project_id: str
    parent_vsb: str = ""     # P3.26 cl.(1) — a parent VSB, distinct from project_id which is a PROJECT
    solution_name: str
    challenge: str = ""
    realm: str = "enterprise"
    domain: str = "general"


@router.post("/vsb/spawn")
async def spawn_vsb_entity(req: SpawnRequest, user: dict | None = Depends(get_current_user)):
    """
    Spawn a VSB entity from an existing project.
    Generates a compact VSB structure without the full cascade.
    """
    #  W1744 (M18) - retired: if this route is ever restored, the reserved screen (refuse_at_door) comes first
    if STUDIO_SPAWN_RETIRED:           # P3.30 r5 - read at call time; refused before anything is composed
        from fastapi import HTTPException
        raise HTTPException(status_code=410, detail=STUDIO_SPAWN_RETIRED_REASON)
    entity_id = f"vsb-{uuid.uuid4().hex[:8]}"

    prompt = (
        f"Design a compact Virtual Sovereign Business (VSB) entity for the following.\n\n"
        f"Project: {req.solution_name}\n"
        f"Challenge addressed: {req.challenge or 'Not specified'}\n"
        f"Realm: {req.realm}\nDomain: {req.domain}\n\n"
        "Provide:\n"
        "## AI CEO Mission Statement (2 sentences)\n"
        "## C-Suite (CFO / CTO / CMO / COO — one-line role each)\n"
        "## Primary CoE (top 2 Centres of Excellence needed)\n"
        "## First 3 BTO Workstreams\n"
        "## Entity Operating Principles (5 principles)\n"
        "## 30-Day Priority Actions (numbered list of 5)"
    )

    # §17.5 invariant 1 (W343, FU-276) — the caller's identity reaches the memory layer, or what they asked for is stored where even they cannot recall it.
    _owner_id = user.get("username") if isinstance(user, dict) else None
    _vs = await gateway.query_meta(prompt, agent="vsb_spawner", augment=False, owner_id=_owner_id,   # W651 (FU-675)
                                   user_text=(chr(10).join(x for x in (req.solution_name, req.challenge) if x) or None))
    structure = _vs.get("output", "")

    entity = {
        "entity_id": entity_id,
        "project_id": req.project_id,
        "solution_name": req.solution_name,
        "challenge": req.challenge,
        "realm": req.realm,
        "domain": req.domain,
        "status": "active",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "structure": structure,
        "type": "spawned",
    }
    # §3.3 invariant — every generated VSB carries Board + Chief + living economy + plan (no path
    # may produce a governance-orphaned entity). §17.5 — owner stamped server-side when auth enabled.
    from agentic_core.api.vsb import enrich_vsb_entity
    from agentic_core.auth.core import entity_owner_stamp
    _own753 = entity_owner_stamp(user, "")          # W753 (FU-1048) - the configured owner while sign-in is off
    owner = _own753["owner_id"]
    entity.update(_own753)
    #  G62b (FU-2089's pattern) - the roster entry enrich makes is undone if the entity is not saved
    from agentic_core.api.vsb import roster_had as _had62b_of, roster_undone_unsaved as _undo62b
    _had62b, _saved62b = _had62b_of(entity_id), False
    try:
        enrich_vsb_entity(entity, owner_id=owner, problem=req.challenge or req.solution_name,
                          domain=req.domain, parent_vsb=getattr(req, 'parent_vsb', '') or '')
        #  W667 (ledger v16 R2.3) - the literal "active" above survived whenever the screen did not fail, and the
        #  organism then counted the entity as operating whatever the heartbeat was doing. The status is derived
        #  from the same facts as at the other two doors; the literal is only what the derivation starts from.
        from agentic_core.api.vsb import _rederive as _rederive667
        _rederive667(entity)
        _save_vsb(entity)
        _saved62b = True
    finally:
        _undo62b(entity_id, _had62b, _saved62b)

    return {"entity_id": entity_id, "solution_name": req.solution_name, "structure": structure,
            "status": "spawned", "has_board": "board" in entity,
            #  W663 (FU-690) - what the entity's own record says, beside the fact that it was spawned
            "entity_status": entity.get("status"), "status_basis": entity.get("status_basis"),
            "first_screen": (entity.get("first_screen") or {}).get("overall"),
            "economy": entity.get("economy"), "living": entity.get("living")}


@router.get("/vsb")
async def list_vsb_entities(user: dict | None = Depends(get_current_user)):
    """List the VSB entities this caller may read."""
    #  W1075 - every entity, whoever's, was listed to every caller; with sign-in off every entity is the caller's
    from agentic_core.auth import owner_ids as _oi2703     # W2703 - an entity's owner is its account id
    _u = user if isinstance(user, dict) else None
    entities = [e for e in _list_vsb() if _oi2703.may(_u, e)]
    return {
        "entities": [
            {
                "entity_id": e.get("entity_id") or e.get("vsb_id", ""),
                "solution_name": e.get("solution_name", e.get("name", "")),
                "domain": e.get("domain", ""),
                "realm": e.get("realm", ""),
                "status": e.get("status", ""),
                "created_at": e.get("created_at", ""),
                "type": e.get("type", "synthesised"),
            }
            for e in entities
        ],
        "total": len(entities),
    }


@router.get("/vsb/{entity_id}")
async def get_vsb_entity(entity_id: str, user: dict | None = Depends(get_current_user)):
    """Retrieve a full VSB entity by ID."""
    entity = _load_vsb(entity_id)
    #  W1075 - another person's entity is answered as one that does not exist: it was returned whole to any caller
    from agentic_core.auth import owner_ids as _oi2703     # W2703 - an entity's owner is its account id
    if entity and not _oi2703.may(user if isinstance(user, dict) else None, entity):
        entity = None
    if not entity:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail=f"VSB entity {entity_id} not found.")
    return entity
