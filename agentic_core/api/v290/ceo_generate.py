"""
CEO Generate Blueprint — real AI call, structured deliverable.

POST /api/v290/ceo/generate-blueprint
  Returns a blueprint document (AI-generated) plus structured pipeline nodes
  that CreatorStudio renders in the visual canvas.

POST /api/v290/ceo/debug-creation
  Reviews an existing blueprint and suggests AI-driven optimisations.
"""
from __future__ import annotations

import json
import time
import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from typing import Optional

from agentic_core.ai.figures_rule import SAID_TO_THE_MODEL as _FIGURES   # G155 (FU-3443): no invented figure
from agentic_core.ai.gateway import gateway
from agentic_core.auth.core import get_current_user   # F04 (W1974)
from agentic_core.api._ai_provenance import (reply_evidence as _reply_evidence)   # W727

router = APIRouter(prefix="/ceo", tags=["AI Co-Creator"])

# ── Stage-aware system prompts ────────────────────────────────────────────────

# W434 — RETIRED, kept only as the record of what was here. Every entry is a persona string
# ("You are a ..."), which the owned floor's `_role` would take as the caller's identity, and
# the table was never read: `system = _REALM_SYSTEMS.get(...)` was assigned and dropped. Realm
# now reaches the prompt through taxonomy.realm_directive, the same mechanism Genesis uses, so
# there is one definition of what a realm means rather than two that can drift apart.
_RETIRED_REALM_SYSTEMS: dict[str, str] = {
    "technology":  "You are a senior technology architect and product strategist.",
    "enterprise":  "You are a Chief Strategy Officer and enterprise transformation expert.",
    "education":   "You are an expert curriculum designer and EdTech product strategist.",
    "science":     "You are a research scientist and innovation commercialisation expert.",
    "law":         "You are a legal strategist and compliance technology expert.",
    "care":        "You are a healthcare innovator and care-pathway designer.",
    "employment":  "You are a workforce strategist and future-of-work expert.",
    "religion":    "You are a scholar of comparative religion and community design expert.",
    "learning":    "You are a learning scientist and adaptive education technologist.",
    "scholarship": "You are an academic research strategist and knowledge-management expert.",
    "general":     "You are a Chief Strategy Officer and product commercialisation expert.",
}

_STAGE_INSTRUCTIONS: dict[str, str] = {
    "concept": (
        "Generate a comprehensive Concept Blueprint. Include:\n"
        "1. Problem Statement (the specific pain point being solved)\n"
        "2. Solution Architecture (how the product solves it)\n"
        "3. Target Market (who buys it and why now)\n"
        "4. Key Differentiators (why this, not existing solutions)\n"
        "5. Pipeline Components (list 3-5 named functional modules)\n"
        "6. Success Metrics (measurable outcomes for concept validation)\n"
        "Be commercially rigorous and specific."
    ),
    "design": (
        "Generate a Design Blueprint. Include:\n"
        "1. System Architecture Diagram (described in structured text)\n"
        "2. Core Feature Set (MVP scope — 5-7 features)\n"
        "3. User Journey Map (step-by-step)\n"
        "4. Technology Stack (named technologies and APIs)\n"
        "5. Pipeline Components (name each processing/AI node)\n"
        "6. Design Validation Criteria\n"
        "Be specific — name real tools, frameworks, and APIs."
    ),
    "build": (
        "Generate a Build Specification. Include:\n"
        "1. Technical Implementation Plan (30-day sprint breakdown)\n"
        "2. API Contract (key endpoints and data models)\n"
        "3. AI Integration Points (where LLMs plug in)\n"
        "4. Infrastructure Requirements\n"
        "5. Pipeline Components (the named build modules)\n"
        "6. Test Criteria (what 'done' means for each module)\n"
        "Be concrete — every item must be actionable by a developer."
    ),
    "launch": (
        "Generate a Launch Playbook. Include:\n"
        "1. Go-to-Market Strategy (channels, messaging, timing)\n"
        "2. Pricing Model (tiers and what each price rests on)\n"
        "3. Customer Acquisition Plan (first 100 customers)\n"
        "4. Partnerships and Distribution\n"
        "5. Pipeline Components (launch workflow modules)\n"
        "6. 90-Day Launch KPIs\n"
        "Be specific: named channels and timelines. " + _FIGURES + ""
    ),
    "commercialise": (
        "Generate a Commercialisation Playbook. Include:\n"
        "1. Revenue Model (how it earns, and the assumptions the person must fill in)\n"
        "2. Scaling Strategy (from pilot to growth)\n"
        "3. Enterprise Sales Process\n"
        "4. Partnership and Channel Strategy\n"
        "5. Pipeline Components (commercial operations modules)\n"
        "6. Readiness Checklist (what must be in place before each step)\n"
        "Be specific: named strategies. " + _FIGURES + ""
    ),
}


# ── Node extraction helper ────────────────────────────────────────────────────

def _extract_nodes(deliverable_text: str, intent: str) -> list[dict]:
    """
    Parse pipeline components from the deliverable text (looks for numbered
    lists under 'Pipeline Components' heading) and convert to canvas nodes.
    Falls back to intent-derived defaults if parsing finds nothing.
    """
    lines = deliverable_text.splitlines()
    nodes: list[str] = []
    in_pipeline = False
    for line in lines:
        low = line.strip().lower()
        if "pipeline component" in low:
            in_pipeline = True
            continue
        if in_pipeline:
            if line.strip() and (line.strip()[0].isdigit() or line.strip().startswith("-")):
                # Strip leading number/bullet and extract name
                name = line.strip().lstrip("0123456789.-) ").strip()
                if name:
                    nodes.append(name[:40])
            elif line.strip() and line.strip()[0].isalpha() and not in_pipeline:
                break  # hit a new section heading
            elif len(nodes) >= 6:
                break

    source = "extracted"
    if not nodes:
        # W434 — this fallback was SILENT, and the canvas renders it under the comment "Populate
        # canvas with the pipeline nodes from the AI response". Measured: four blueprints across two
        # stages and two realms produced byte-identical node sets, because the deliverable contained
        # no "Pipeline Components" section and every one fell through to here. A template is a
        # reasonable default; presenting it as extracted structure is the defect. Each node now
        # carries its source so the surface can say which it is.
        words = intent.title().split()[:3]
        base = " ".join(words)
        nodes = [
            f"{base} Input",
            f"AI Analysis Engine",
            f"{base} Processor",
            f"Output Synthesiser",
        ]
        source = "template_fallback"

    return [
        {
            "id": f"node-{i+1}",
            "type": "default",
            "label": name,
            "position": {"x": 120 + i * 220, "y": 180},
            "source": source,
        }
        for i, name in enumerate(nodes)
    ]


# ── Request / Response models ─────────────────────────────────────────────────

class BlueprintRequest(BaseModel):
    intent: str
    domain: str = "general"
    realm: str = "general"
    stage: str = "concept"
    project_id: Optional[str] = None


class BlueprintResponse(BaseModel):
    status: str
    blueprint_id: str
    name: str
    stage: str
    realm: str
    domain: str
    deliverable: str          # the produced document — see ai_provenance for WHAT composed it
    nodes: list[dict]         # Structured pipeline nodes for canvas
    #  where the nodes came from, said once for the whole canvas: "extracted" from the document's own pipeline
    #  section, or "template_fallback" - four boxes made from the intent's first words when it has none
    nodes_source: str | None = None
    nodes_basis: str | None = None
    generated_at: float
    # W490 (sweep S12.4, C7) — what served this blueprint. Without it the page showed a success tick
    # over the deterministic floor's own outline and called it a Concept Blueprint.
    ai_provenance: dict | None = None


# ── Endpoints ─────────────────────────────────────────────────────────────────

def _name_of(intent: str, limit: int = 60) -> str:
    """W1038 - a blueprint's name is its intent, whole when it fits. A cut to fit a heading falls between words
    and is marked: the name cut the intent at its sixtieth character, mid-word, and said nothing ("... for one
    str"). Runs of white space are one space, so a name is one line wherever it is a heading."""
    text = " ".join((intent or "").split())
    if len(text) <= limit:
        return text
    head = text[:limit + 1]
    head = head[:head.rfind(" ")] if " " in head else text[:limit]
    return head.rstrip(" ,;:.-—") + "…"


@router.post("/generate-blueprint", response_model=BlueprintResponse)
async def generate_blueprint(req: BlueprintRequest, user: dict | None = Depends(get_current_user)) -> BlueprintResponse:
    """
    AI CEO generates a real blueprint document for the given intent,
    realm, domain, and lifecycle stage.
    Optionally stores the deliverable on an existing project.
    """
    #  W1744 (M18; FU-1906 part b) - THE SCREEN AT THIS DOOR, before anything is composed or stored
    from agentic_core.legal import specialist as _sp1744
    _sp1744.refuse_at_door("this blueprint", "blueprint", ("the intent", req.intent), ("the domain", req.domain))
    #  F04 (W1974) - THE PROJECT IS THE CALLER'S OWN: a project id is read through projects.api.project_for_caller (the
    #  one helper, as GET /api/v1/projects/{project_id} reads it) before anything is composed: another person's project
    #  is answered 404 exactly as an id that names no project, and nothing is written onto it
    if req.project_id:
        from agentic_core.projects.api import project_for_caller
        project_for_caller(req.project_id, user if isinstance(user, dict) else None)
    # §17.1 (W434) — REALM REACHED NOTHING HERE. `system` was assigned from _REALM_SYSTEMS and then
    # never referenced again: the whole persona table was dead code, and the only other mention of
    # the name in this file is a comment. Measured before the fix: the same intent at
    # realm=enterprise and realm=scholarship produced BYTE-IDENTICAL blueprints. This is the exact
    # defect W427 fixed for the Genesis journey, left standing next door — so it takes the same
    # remedy, `taxonomy.realm_directive`, rather than a second parallel mechanism.
    #
    # IMPERATIVE, never persona: engine.py:92 `_role` takes the FIRST "You are|As a" match, and this
    # text is prepended, so a persona sentence here would replace the caller's own role. The old
    # _REALM_SYSTEMS entries are persona strings ("You are a..."), which is a second reason not to
    # simply concatenate them.
    from agentic_core.taxonomy import REALM_LABELS, normalise_realm, realm_directive

    stage_key = req.stage.lower() if req.stage.lower() in _STAGE_INSTRUCTIONS else "concept"
    stage_instr = _STAGE_INSTRUCTIONS[stage_key]
    _realm = normalise_realm(req.realm)

    prompt = (
        f"{realm_directive(_realm)}\n"
        f"Realm: {REALM_LABELS.get(_realm, 'Enterprise')}\n\n"
        f"{stage_instr}\n\n"
        f"Intent / goal: {req.intent}\n"
        f"Domain: {req.domain}  |  Stage: {stage_key}\n\n"
        "Produce the blueprint document now. Be detailed, specific, and commercially complete."
    )

    # W490 (sweep S12.4, C7) — the page showed a success tick over a "Concept Blueprint" that was the
    # floor's own outline, and `gateway.query` had discarded the one field that could say so.
    #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): the intent, of the domain it names
    from agentic_core.ai import data_class as _dc1754
    with _dc1754.by_rule([req.domain], prompt):
        _meta = await gateway.query_meta(prompt, agent="ceo_blueprint", augment=False, user_text=(req.intent or None),
                                         owner_id=user.get("username") if isinstance(user, dict) else None)  # F04 (W1974)
    deliverable = _meta.get("output", "")
    _prov = {**_reply_evidence(_meta.get('served_by', 'native')), "served_by": _meta.get("served_by", "native"), "is_external": bool(_meta.get("is_external"))}

    # Optionally persist as a project deliverable
    if req.project_id:
        try:
            from agentic_core.projects.api import _save, _save_output, project_for_caller
            project = project_for_caller(req.project_id, user if isinstance(user, dict) else None)   # F04 (W1974)
            _save_output(project, deliverable)
            _save(project)
        except Exception:
            pass  # non-fatal — blueprint still returned

    nodes = _extract_nodes(deliverable, req.intent)
    _sources = sorted({str(n.get("source")) for n in nodes})
    _nodes_source = _sources[0] if len(_sources) == 1 else "mixed"
    _nodes_basis = (
        "A TEMPLATE, not this blueprint's pipeline: the document holds no pipeline section, so these boxes were "
        "made from the first words of the intent and two fixed names. Nothing was extracted or designed."
        if _nodes_source == "template_fallback" else
        "taken from the pipeline section of the document above; the boxes are that section's own lines, in order"
        if _nodes_source == "extracted" else f"node sources: {', '.join(_sources)}")

    return BlueprintResponse(
        status="complete",
        blueprint_id=uuid.uuid4().hex,
        name=f"{_name_of(req.intent)} — {stage_key.title()} Blueprint",
        stage=stage_key,
        realm=req.realm,
        domain=req.domain,
        deliverable=deliverable,
        nodes=nodes,
        nodes_source=_nodes_source,
        nodes_basis=_nodes_basis,
        generated_at=time.time(),
        ai_provenance=_prov,
    )


@router.post("/debug-creation")
async def debug_creation(blueprint: dict) -> dict:
    """AI CEO reviews an existing blueprint and suggests optimisations."""
    summary = json.dumps(blueprint, indent=2)[:1200]
    prompt = (
        "You are an AI Chief Technology Officer reviewing a project blueprint.\n"
        "Analyse the following blueprint and provide 3-5 specific, actionable optimisation suggestions.\n"
        "For each suggestion include: which component it applies to, what to change, and why.\n\n"
        f"Blueprint:\n{summary}"
    )
    # W506 (P2.2) - mounted at /api/v290; converted, not retired.
    #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): a blueprint the caller sends
    from agentic_core.ai import data_class as _dc1754
    with _dc1754.by_rule([str((blueprint or {}).get("domain") or "general") if isinstance(blueprint, dict) else "general"], prompt):
        _cr = await gateway.query_meta(prompt, agent="ceo_debug", augment=False)
    analysis = _cr.get("output", "")
    return {
        "analysis": analysis,
        # W413 — "fidelity_score": 0.95 was returned on EVERY call, whatever blueprint was
        # submitted and whatever the review said. It sat beside genuine model analysis, which is
        # what made it read as a grade the review had produced. Nothing scores the analysis.
        "fidelity_score": None,
        "reviewed_at": time.time(),
    }
