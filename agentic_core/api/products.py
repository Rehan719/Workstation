"""
Products API — Reactor, Factory, Incubator, and Intelligence.

These endpoints replace simulated/hardcoded pages with real AI execution:

  POST /api/v1/reactor/run        — SSE stream of a domain AI simulation
  POST /api/v1/factory/produce    — generate a production artifact (AI)
  POST /api/v1/incubator/evolve   — prompt tournament: N variations → scored → ranked
  GET  /api/v1/intelligence/insights   — portfolio-derived insights (no random)
  GET  /api/v1/intelligence/forecasts  — the stored 90-day forecast for the portfolio (composes nothing: W1712)
  POST /api/v1/intelligence/forecasts  — compose the forecast (AI-written) and store it
"""
from __future__ import annotations

import json
import time
import uuid
from typing import AsyncIterator, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from agentic_core.interop.agui.adapter import respond as agui_respond   # W3313 (G21): the one adapter call
from agentic_core.auth.core import get_current_user, request_owner_id, user_can_access   # F04 (W1974)
from agentic_core.api._ai_provenance import reply_evidence as _reply_evidence   # W698: the level travels with the record
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from agentic_core.ai.figures_rule import SAID_TO_THE_MODEL as _FIGURES   # G155 (FU-3443): no invented figure
from agentic_core.ai.gateway import gateway
from agentic_core.config import data_path
from agentic_core.vbs.quality import assure_delivery

router = APIRouter(tags=["products"])

# ── Domain simulation prompts ─────────────────────────────────────────────────

_REACTOR_DOMAIN_PROMPTS: dict[str, str] = {
    "religion":    "You are simulating a Religious Knowledge Processing system. Model how Islamic jurisprudence, interfaith dialogue, and community governance data flows through the reactor. Describe validation steps, consensus checks, and output artefacts.",
    "science":     "You are simulating a Scientific Hypothesis Reactor. Model how experimental data enters, passes through AI analysis nodes, statistical validation, and emerges as a research finding. Be specific about data schemas and processing steps.",
    "education":   "You are simulating an Adaptive Learning Reactor. Model how learner data enters, passes through curriculum adaptation, knowledge graph enrichment, and produces a personalised learning path artefact.",
    "law":         "You are simulating a Legal Document Processing Reactor. Model how a legal brief enters, passes through clause extraction, precedent matching, risk scoring, and produces a legal analysis report.",
    "care":        "You are simulating a Healthcare Pathway Reactor. Model how patient intake data flows through triage, diagnosis support, treatment recommendation, and produces a care plan artefact.",
    "employment":  "You are simulating a Workforce Matching Reactor. Model how job requirements and candidate profiles flow through skills matching, cultural fit scoring, and produce a ranked shortlist artefact.",
    "technology":  "You are simulating a Technology Product Reactor. Model how user requirements flow through feature extraction, architecture design, API contract generation, and produce a technical specification artefact.",
    "general":     "You are simulating a General-Purpose AI Processing Reactor. Model how input data flows through ingestion, analysis, synthesis, and quality validation nodes to produce a structured output artefact.",
}

_FACTORY_PRODUCT_PROMPTS: dict[str, str] = {
    "business_model":     "Generate a complete Business Model Canvas for the described production line. Include: Value Proposition, Customer Segments, Channels, Revenue Streams, Cost Structure, Key Activities, Key Resources, Key Partnerships, and Unfair Advantage. Be specific: named strategies. " + _FIGURES,
    "technical_spec":     "Generate a complete Technical Specification document. Include: System Architecture, API Contracts (key endpoints with request/response schemas), Data Models, Infrastructure Requirements, Security Considerations, and a 30-day implementation roadmap.",
    "marketing_plan":     "Generate a complete Marketing and Go-to-Market plan. Include: Target Personas (3 detailed profiles), Messaging Matrix, Channel Strategy, Content Calendar outline, Launch Sequence, and what to measure over 90 days, with the targets the person must set. " + _FIGURES,
    "pitch_deck":         "Generate a complete outline of a presentation for customers and partners (10 slides). For each slide provide: title, key message, 2-3 bullet points, and what visual/data to include. Cover: Problem, Solution, Who It Is For, Product Demo, How It Works, Business Model, Evidence So Far, Team, Next Steps. It is not a document for investors. " + _FIGURES,
    "research_report":    "Generate a comprehensive Research Report. Include: Executive Summary, Background & Context, Methodology, Key Findings (5-7 findings with evidence), Analysis, Recommendations (prioritised), and Next Steps. Be rigorous and cite reasoning.",
    "operational_plan":   "Generate a complete Operational Plan. Include: Process Flow (step-by-step), Resource Requirements (people, tools, and each cost the person must fill in), KPIs and SLAs, Risk Register (top 5 risks with mitigations), Quality Assurance Protocol, and 90-day milestone roadmap. " + _FIGURES,
}


# ── native-swarm streaming helper (§6) ────────────────────────────────────────

def _chunk_for_stream(text: str, size: int = 96) -> list[str]:
    """Split a completed native-swarm output into word-boundary chunks so a caller keeps an SSE
    streaming shape. The owned native floor / local models return a full completion (not token-by-
    token), so chunking here is honest — the work is genuinely served in-house, just framed as a
    stream for the UI. Never splits mid-word."""
    words = (text or "").split(" ")
    chunks, cur = [], ""
    for w in words:
        if cur and len(cur) + len(w) + 1 > size:
            chunks.append(cur + " ")
            cur = w
        else:
            cur = (cur + " " + w) if cur else w
    if cur:
        chunks.append(cur)
    return chunks


# ── Reactor ───────────────────────────────────────────────────────────────────

class ReactorRunRequest(BaseModel):
    domain: str = "general"
    params: dict = {}
    label: str = "Simulation Run"
    model: str = "auto"   # §6 user design control: auto | native | local | ollama:<name>


def _reactor_prompt(domain: str, params: dict, label: str) -> str:
    return (
        f"Domain: {domain.upper()} | Label: {label}\n"
        f"Active parameters: {json.dumps(params) if params else 'default configuration'}\n\n"
        "Run the reactor simulation now. Output a detailed step-by-step simulation trace with:\n"
        "1. INIT — describe what data/requests enter the reactor\n"
        "2. PROCESS — describe each processing node (what it does, what it produces)\n"
        "3. VALIDATE — describe quality checks and validation gates\n"
        "4. OUTPUT — describe the final artefact produced\n"
        # W495 (FU-127, S8.7) - this used to ask the model to report a duration, a data volume and a
        # quality figure for the run (the exact phrase is not quoted here: a guard forbids it in this
        # file, and a comment carrying it would keep the old request alive). Nothing
        # executes here: no data enters, no node runs and no gate is applied, so any figure a model put
        # under [METRICS] was invented, and the page coloured it emerald as measured output. The section
        # now asks what WOULD be measured and how - which is a real answer to a design question.
        "5. METRICS - name the metrics a real implementation of this pipeline would report and HOW each "
        "would be measured. State no values: nothing has executed, so there is nothing to measure yet.\n\n"
        "Format each section with [INIT], [PROCESS], [VALIDATE], [OUTPUT], [METRICS] headers. Be specific and technical."
    )


def _gate2909(res: dict) -> dict:
    """W2909 - what the gate decided, carried on a product's reply: its checkpoint always, and `refused` / `trusted`
    when it refused the call or could not check the output (the output is then the refusal's sentence)."""
    out = {"governance_checkpoint": res.get("governance_checkpoint")}
    if res.get("refused"):
        out["refused"] = True
    if res.get("trusted") is False:
        out["trusted"] = False
    return out


async def run_reactor_sim(domain: str = "general", params: Optional[dict] = None,
                          label: str = "Simulation Run", prefer: str = "auto") -> dict:
    """Run a domain-reactor simulation on Workstation's OWN native swarm (§6) and return the genuine
    output with provenance. Shared by the SSE endpoint and the §7 resource-fabric composition
    dispatch, so a composed Reactor runs the ACTUAL engine — driven by the native swarm, not the
    legacy external-first cascade."""
    from agentic_core.ai import gateway as _w2909_gateway
    prompt = _reactor_prompt(domain, params or {}, label)
    #  W2909 - through the gate: refused (nothing runs) or withheld (the gate could not check it) says so
    #  G149 (FU-3037) - the run's label and parameters are what a person typed: read by the forecast-figure rule
    from agentic_core.ai import forecast_rule as _fr3037
    with _fr3037.asking(label, *(f"{k} {v}" for k, v in (params or {}).items())):
        res = await _w2909_gateway.governed("complete", "reactor", prompt, prefer=prefer)
    return {**_reply_evidence(res.get('served_by', 'native')), "output": res.get("output", "") or "", "served_by": res.get("served_by", "native"),
            "is_external": bool(res.get("is_external")), "run_id": uuid.uuid4().hex[:12], **_gate2909(res)}


def _why_stayed3544(made: dict) -> str:
    """FU-3774 - the last frame's own reason, when the answer has one (reply_evidence): a stream dropped it."""
    return f', "kept_on_platform": {json.dumps(made["kept_on_platform"])}' if made.get("kept_on_platform") else ""


@router.post("/api/v1/reactor/run")
async def reactor_run(req: ReactorRunRequest, request: Request = None,
                      user: dict | None = Depends(get_current_user)) -> StreamingResponse:
    """
    Stream a real AI simulation of a domain reactor — driven by the OWNED native swarm (§6).
    SSE events:
      {"token": "..."}
      {"done": true, "run_id": "...", "duration_ms": N, "served_by": "...", "is_external": bool}
      {"error": "..."}
    """
    #  W1744 (M18; FU-1906 part b) - THE SCREEN AT THIS DOOR, before anything is composed or stored
    from agentic_core.legal import specialist as _sp1744
    _sp1744.refuse_at_door("this simulation", "reactor_run", ("the label", req.label), ("the domain", req.domain),
                           ("the settings", req.params))
    start = time.perf_counter()

    async def stream() -> AsyncIterator[str]:
        try:
            sim = await run_reactor_sim(req.domain, req.params, req.label, prefer=req.model)
            for chunk in _chunk_for_stream(sim["output"]):
                safe = chunk.replace("\n", "\\n")
                yield f'data: {{"token": {json.dumps(safe)}}}\n\n'
            duration_ms = int((time.perf_counter() - start) * 1000)
            yield (f'data: {{"done": true, "run_id": "{sim["run_id"]}", "duration_ms": {duration_ms}, '
                   f'"served_by": {json.dumps(sim["served_by"])}, "is_external": {json.dumps(sim["is_external"])}{_why_stayed3544(sim)}}}\n\n')
        except Exception as exc:
            yield f'data: {{"error": {json.dumps(str(exc))}}}\n\n'

    return agui_respond(request, stream(), route="/api/v1/reactor/run", user=user)


# ── Factory ───────────────────────────────────────────────────────────────────

class ProductionRequest(BaseModel):
    name: str
    product_type: str = "business_model"
    domain: str = "general"
    description: str = ""
    project_id: Optional[str] = None
    model: str = "auto"   # §6 user design control: auto | native | local | ollama:<name>


def _factory_prompt(name: str, product_type: str, domain: str, description: str) -> str:
    stage_prompt = _FACTORY_PRODUCT_PROMPTS.get(
        product_type.lower().replace(" ", "_"), _FACTORY_PRODUCT_PROMPTS["business_model"])
    return (
        f"{stage_prompt}\n\n"
        f"Production Line: {name}\n"
        f"Domain: {domain}\n"
        + (f"Description: {description}\n" if description else "")
        + "\nProduce the complete document now."
    )


async def run_factory_produce(name: str, product_type: str = "business_model", domain: str = "general",
                              description: str = "", prefer: str = "auto") -> dict:
    """Produce a real artefact on Workstation's OWN native swarm (§6) and return it with provenance.
    Shared by the SSE endpoint and the §7 fabric composition dispatch, so a composed Factory runs the
    ACTUAL production engine — driven by the native swarm, not the legacy external-first cascade."""
    from agentic_core.ai import gateway as _w2909_gateway
    prompt = _factory_prompt(name, product_type, domain, description)
    #  W2909 - through the gate
    res = await _w2909_gateway.governed("complete", "factory", prompt, prefer=prefer,
                                      user_text=(chr(10).join(x for x in (name, description) if isinstance(x, str) and x.strip()) or None))   # W641
    return {**_reply_evidence(res.get('served_by', 'native')), "output": res.get("output", "") or "", "served_by": res.get("served_by", "native"),
            "is_external": bool(res.get("is_external")), "run_id": uuid.uuid4().hex[:12], **_gate2909(res)}


@router.post("/api/v1/factory/produce")
async def factory_produce(req: ProductionRequest, user: dict | None = Depends(get_current_user),
                          request: Request = None) -> StreamingResponse:
    """
    Stream production of a real AI-generated artefact — driven by the OWNED native swarm (§6).
    SSE format same as reactor/run (done event carries served_by / is_external provenance).
    """
    #  W1744 (M18; FU-1906 part b) - THE SCREEN AT THIS DOOR, before anything is composed or stored
    from agentic_core.legal import specialist as _sp1744
    _sp1744.refuse_at_door("this product", "factory", ("the name", req.name), ("the product type", req.product_type),
                           ("the domain", req.domain), ("the description", req.description))
    #  F04 (W1974) - THE PROJECT IS THE CALLER'S OWN: read through projects.api.project_for_caller (the one helper, as
    #  GET /api/v1/projects/{project_id} reads it) before the stream starts: another person's project is answered 404
    #  exactly as an id that names no project, nothing is composed, and nothing is written onto it
    _user1974 = user if isinstance(user, dict) else None
    if req.project_id:
        from agentic_core.projects.api import project_for_caller as _pfc1974
        _pfc1974(req.project_id, _user1974)
    start = time.perf_counter()

    async def stream() -> AsyncIterator[str]:
        try:
            prod = await run_factory_produce(req.name, req.product_type, req.domain, req.description,
                                             prefer=req.model)
            accumulated = prod["output"]
            for chunk in _chunk_for_stream(accumulated):
                safe = chunk.replace("\n", "\\n")
                yield f'data: {{"token": {json.dumps(safe)}}}\n\n'

            # Optionally store as project deliverable (W2909 - never a refusal, nor output the gate never checked)
            if req.project_id and not prod.get("refused"):
                try:
                    from agentic_core.projects.api import _save, _save_output, project_for_caller
                    project = project_for_caller(req.project_id, _user1974)              # F04 (W1974)
                    _save_output(project, accumulated, served_by=prod.get("served_by"),   # W635 (FU-585)
                                 is_external=bool(prod.get("is_external")))
                    _save(project)
                except Exception:
                    pass

            duration_ms = int((time.perf_counter() - start) * 1000)
            output_id = uuid.uuid4().hex
            yield (f'data: {{"done": true, "run_id": "{prod["run_id"]}", "output_id": "{output_id}", '
                   f'"duration_ms": {duration_ms}, "served_by": {json.dumps(prod["served_by"])}, '
                   f'"is_external": {json.dumps(prod["is_external"])}{_why_stayed3544(prod)}}}\n\n')
        except Exception as exc:
            yield f'data: {{"error": {json.dumps(str(exc))}}}\n\n'

    return agui_respond(request, stream(), route="/api/v1/factory/produce", user=user)


# ── Generator ─────────────────────────────────────────────────────────────────
# The §7 Generator facility: produce ONE concrete, targeted artefact in a chosen format on the OWNED
# native swarm (§6). Distinct from the Factory (multi-section document production) and the Laboratory
# (concept→commercialisation cascade) — a single artefact (code · schema · config · content · model
# spec), reconfigurable + rerunnable + reusable.

_GENERATOR_TEMPLATES: dict[str, str] = {
    "code":       "Generate a single, complete, runnable {format} code module. Include only the code "
                  "(with brief inline comments). No prose before or after.",
    "schema":     "Generate a single, complete {format} data schema (well-formed, validating). Output "
                  "only the schema.",
    "config":     "Generate a single, complete {format} configuration artefact with sensible, documented "
                  "values. Output only the config.",
    "content":    "Generate a single, complete {format} content artefact — well-structured and ready to "
                  "use. Output only the artefact.",
    "model_spec": "Generate a single, complete {format} model/architecture specification (inputs, "
                  "structure, parameters, evaluation). Output only the specification.",
}


class GeneratorRequest(BaseModel):
    artefact_type: str = "content"   # code | schema | config | content | model_spec
    spec: str
    domain: str = "general"
    format: str = "markdown"         # e.g. python | json | yaml | markdown | typescript
    model: str = "auto"              # §6 user design control: auto | native | local | ollama:<name>


from agentic_core.ai import data_class as _dc1508      # W1508 - the one per-domain rule


#  W1508 - THE GENERATOR DECLARES WHAT IT CARRIES, by the one per-domain rule (ai/data_class.declares_by_domain): its
#  domain, then the religious-content screen over the specification, the artefact type and the format. It declared
#  nothing, so a fabric composition's Generator stage took the composition's class, a care generator's included; it now
#  stays on the platform by its domain, and says why (kept_in).
@_dc1508.declares_by_domain(lambda a: (a.get("domain"), (a.get("spec"), a.get("artefact_type"), a.get("fmt"))))
async def run_generator(artefact_type: str, spec: str, domain: str = "general",
                        fmt: str = "markdown", prefer: str = "auto") -> dict:
    """Generate one targeted artefact on the OWNED native swarm (§6), returning it with provenance.
    Shared by the live endpoint and the §7 fabric composition dispatch, so a composed Generator runs
    the genuine generation engine — never a generic prompt stage."""
    #  W1195b (P5.18 clause 4, its ACCEPT) - THE GENERATOR'S WORDS, READ FOR AN EXPLICIT ASK TO PREPARE A RESERVED
    #  DOCUMENT. The specification, the artefact type, the format and the domain all reach the prompt below, and the
    #  route and a fabric composition's Generator stage both come here. Each is read on its own, then all together
    #  (the specification first), so an ask split across them is read too. An ask W1195's screen reads is refused
    #  with 409 before anything is composed; a request it does not read is composed as before, not cleared
    from agentic_core.legal import specialist as _sp1195b
    _sp1195b.refuse_reserved(artefact_type, (("the specification", spec), ("the artefact type", artefact_type),
                                             ("the format", fmt), ("the domain", domain),
                                             ("the specification, artefact type, format and domain read together",
                                              " ".join(str(x or "") for x in (spec, artefact_type, fmt, domain)))),
                             "generator")
    from agentic_core.ai import gateway as _w2909_gateway
    tmpl = _GENERATOR_TEMPLATES.get(artefact_type.lower().strip(), _GENERATOR_TEMPLATES["content"])
    prompt = (f"You are an artefact generator. {tmpl.format(format=fmt)}\n\n"
              f"Artefact type: {artefact_type} | Target format: {fmt} | Domain: {domain}\n"
              f"Specification:\n{spec}"
              #  G165's second review - a document may not make a figure up; a program's or a schema's own numbers are its own
              + ("\n\n" + _FIGURES if tmpl is _GENERATOR_TEMPLATES["content"] else ""))
    res = await _w2909_gateway.governed("complete", "generator", prompt, prefer=prefer,     # W2909 - through the gate
                                      user_text=(spec or None))   # W641 - the specification typed
    return {**_reply_evidence(res.get('served_by', 'native')), "artefact_type": artefact_type, "format": fmt, "output": res.get("output", "") or "",
            "served_by": res.get("served_by", "native"), "is_external": bool(res.get("is_external")),
            "run_id": uuid.uuid4().hex[:12], **_gate2909(res)}


@router.post("/api/v1/generator/produce")
async def generator_produce(req: GeneratorRequest):
    """Generate one targeted artefact (code/schema/config/content/model_spec) in a chosen format on
    Workstation's OWN native swarm (§6). Reconfigurable + rerunnable; reports owned-resource provenance."""
    return await run_generator(req.artefact_type, req.spec, req.domain, req.format, prefer=req.model)


# ── Incubator / Evolution Engine ──────────────────────────────────────────────

class EvolveTournamentRequest(BaseModel):
    name: str
    base_prompt: str
    domain: str = "general"
    variants: int = 3   # how many prompt variations to evaluate (capped at 5)
    fitness_criteria: str = "relevance, clarity, commercial value, originality"
    # §7 Reactor — parameterised generation/evolution loop (with user design control):
    temperature: float = 0.7   # variant diversity/creativity: 0 = conservative refinements, 1 = bold divergent
    mutation: float = 0.5      # how much each generation mutates the prior winner (0 = refine, 1 = reimagine)
    iterations: int = 1        # number of evolution generations (capped at 4)


class TournamentVariant(BaseModel):
    variant_id: str
    # §7 (W495, FU-127, S8.0) - `rank` and `fitness_score` were HARD-CODED when the scorer produced no
    # VARIANT_N|SCORE lines, which is every run on the deterministic floor: 0.95, 0.90, 0.85 by list
    # position, with the same strength and weakness sentence on every variant, over three responses that
    # were byte-identical. A ranking of copies is not a tournament, and a score nothing computed is not
    # a fitness. All three are three-state now, and `scored` says which.
    rank: Optional[int] = None
    fitness_score: Optional[float] = None
    response: str
    strengths: Optional[str] = None
    weaknesses: Optional[str] = None
    scored: bool = False
    score_basis: str = ""


class TournamentResult(BaseModel):
    tournament_id: str
    name: str
    variants_evaluated: int
    # §7 (W495, FU-127, S8.0) — there is no winner when nothing scored the variants. `winner` used to be
    # leaderboard[0], i.e. the FIRST variant by list position, relabelled "Variant 1" after the sort — so
    # a page showed "Winner V1 · 95%" for a run in which no variant was evaluated and all three variants
    # were the same text.
    winner: Optional[TournamentVariant] = None
    winner_basis: str = ""
    scored: bool = False
    leaderboard: list[TournamentVariant]
    analysis: str
    # W495 (FU-127, S8.0) — the tournament was the one §7 engine whose result named no serving resource,
    # so a page could not say who produced the variants or (when it happens) scored them. Every sibling
    # engine in this module already carries this shape.
    ai_provenance: dict = {}
    completed_at: float
    generations_run: int = 1   # §7 Reactor — Temperature/Mutation/Iteration generations actually run


async def _tournament_generation(base_prompt: str, domain: str, n: int, fitness_criteria: str,
                                 temperature: float, tournament_id: str, gen: int,
                                 record=None) -> list[TournamentVariant]:
    """One generation of the evolution tournament: generate N variants at the given diversity
    `temperature`, score them, and return the ranked leaderboard. Pure per-generation step."""
    variations_prompt = (
        f"You are an AI Prompt Evolution Engine (generation {gen}).\n"
        f"Base task: {base_prompt}\nDomain: {domain}\n\n"
        f"Diversity temperature: {temperature:.2f} — 0.0 means conservative, tightly-refined variations; "
        f"1.0 means bold, divergent, exploratory angles. Calibrate the spread accordingly.\n"
        f"Generate exactly {n} distinct variations of a response to this task. "
        f"Each variation should take a noticeably different angle, tone, or approach. "
        f"Label each with VARIANT_1:, VARIANT_2:, etc. and provide a complete, substantive response for each.\n\n"
        f"Produce all {n} variants now.\n\n" + _FIGURES                                   # G165's second review
    )
    _var_meta = await gateway.query_meta(variations_prompt, agent="incubator", augment=False,
                                         user_text=(base_prompt or None))   # W641
    raw_variations = _var_meta.get("output", "") or ""
    if record is not None:
        record(_var_meta)

    score_prompt = (
        f"You are a Fitness Evaluator for an AI Evolution Engine.\n"
        f"Fitness criteria: {fitness_criteria}\n\n"
        f"Here are {n} variants to evaluate:\n{raw_variations}\n\n"
        f"For each variant (VARIANT_1 through VARIANT_{n}) provide:\n"
        f"- SCORE: a float 0.0–1.0\n"
        f"- STRENGTHS: one sentence\n"
        f"- WEAKNESSES: one sentence\n"
        f"Format: VARIANT_N|SCORE|STRENGTHS|WEAKNESSES (one line per variant)\n\n"
        f"Then add a final line: WINNER|VARIANT_N|one sentence explaining why\n\n"
        f"Provide ONLY the formatted lines, no other text."
    )
    _score_meta = await gateway.query_meta(score_prompt, agent="incubator", augment=False,
                                           user_text=(base_prompt or None))   # W641
    scores_raw = _score_meta.get("output", "") or ""
    if record is not None:
        record(_score_meta)

    leaderboard: list[TournamentVariant] = []
    lines = [l.strip() for l in scores_raw.splitlines() if l.strip() and "|" in l]

    variant_texts: dict[int, str] = {}
    current = None
    for line in raw_variations.splitlines():
        for i in range(1, n + 1):
            if line.strip().upper().startswith(f"VARIANT_{i}"):
                current = i
                variant_texts[i] = line.partition(":")[2].strip()
                break
        else:
            if current is not None:
                variant_texts[current] = variant_texts.get(current, "") + " " + line.strip()

    for line in lines:
        parts = line.split("|")
        if len(parts) >= 4 and parts[0].upper().startswith("VARIANT_"):
            try:
                idx = int(parts[0].upper().replace("VARIANT_", "").strip())
                score = float(parts[1].strip())
                leaderboard.append(TournamentVariant(
                    variant_id=f"v-{tournament_id}-g{gen}-{idx}",
                    rank=idx,
                    fitness_score=min(max(score, 0.0), 1.0),
                    response=variant_texts.get(idx, "")[:800],
                    strengths=parts[2].strip(),
                    weaknesses=parts[3].strip(),
                    scored=True,
                    score_basis="scored by the serving resource, which returned VARIANT|SCORE lines",
                ))
            except (ValueError, IndexError):
                pass

    if not leaderboard:
        # §7 (W495, FU-127, S8.0) - NOTHING SCORED THESE. The previous fallback invented
        # 0.95 / 0.90 / 0.85 by list position and gave every variant the same strength and weakness
        # sentence, over responses that on the floor are the SAME text. The variants are returned
        # unscored and unranked, each saying why, so no surface can draw a leaderboard from them.
        _identical = len({(variant_texts.get(i) or raw_variations[:400])[:400]
                          for i in range(1, n + 1)}) <= 1 and n > 1
        _basis = ("NOT SCORED - the serving resource returned no VARIANT|SCORE lines, so no variant was "
                  "evaluated. "
                  + ("All variants came back as the same text, so there is nothing to rank either. "
                     if _identical else "")
                  + "A fitness figure here would be a number nothing computed.")
        for i in range(1, n + 1):
            leaderboard.append(TournamentVariant(
                variant_id=f"v-{tournament_id}-g{gen}-{i}",
                rank=None,
                fitness_score=None,
                response=variant_texts.get(i, raw_variations[:400]),
                strengths=None,
                weaknesses=None,
                scored=False,
                score_basis=_basis,
            ))
        return leaderboard

    # only a scored leaderboard is ordered and ranked: sorting on None would crash, and ranking
    # unscored variants would re-introduce the position-as-fitness defect
    leaderboard.sort(key=lambda v: (v.fitness_score if v.fitness_score is not None else -1.0),
                     reverse=True)
    for rank, v in enumerate(leaderboard, 1):
        v.rank = rank
    return leaderboard


@router.post("/api/v1/incubator/evolve", response_model=TournamentResult)
async def incubator_evolve(req: EvolveTournamentRequest) -> TournamentResult:
    """Run the §7 Reactor's parameterised generation/evolution loop: each generation produces N variations
    at the given `temperature` (diversity), scores + ranks them; across `iterations` generations the winner
    is `mutation`-evolved into the next generation's base. Returns the final leaderboard + analysis."""
    #  W1744 (M18; FU-1906 part b) - THE SCREEN AT THIS DOOR, before anything is composed or stored
    from agentic_core.legal import specialist as _sp1744
    _sp1744.refuse_at_door("this tournament", "incubator", ("the name", req.name), ("the base prompt", req.base_prompt),
                           ("the domain", req.domain), ("the fitness criteria", req.fitness_criteria))
    n = min(max(req.variants, 2), 5)
    gens = min(max(req.iterations, 1), 4)          # cap the evolution loop
    temperature = min(max(req.temperature, 0.0), 1.0)
    mutation = min(max(req.mutation, 0.0), 1.0)
    tournament_id = uuid.uuid4().hex[:10]
    prov: dict = {"posture": "in-house-first", "served_by": {}, "any_external": False, **_reply_evidence()}

    def _record(meta: dict) -> None:
        sb = meta.get("served_by", "native")
        prov["served_by"][sb] = prov["served_by"].get(sb, 0) + 1
        prov["any_external"] = prov["any_external"] or bool(meta.get("is_external"))

    #  G149 review 1 (FU-3037) - the fields beside the first are the person's words too: read by the forecast-figure rule
    from agentic_core.ai import forecast_rule as _fr3037
    base = req.base_prompt
    leaderboard: list[TournamentVariant] = []
    winner: TournamentVariant | None = None
    for gen in range(1, gens + 1):
        with _fr3037.asking(req.fitness_criteria, req.domain):
            leaderboard = await _tournament_generation(base, req.domain, n, req.fitness_criteria,
                                                       temperature, tournament_id, gen, record=_record)
        # W495 (FU-127, S8.0) - a winner exists only where a score does. leaderboard[0] on an unscored
        # run is the first variant by list position, which is the defect rather than the winner.
        _scored_rows = [v for v in leaderboard if v.scored and v.fitness_score is not None]
        winner = _scored_rows[0] if _scored_rows else None
        # Mutation: the next generation evolves the winning approach (mutation rate shapes how far).
        # W495 — with nothing scored there is no winning approach to evolve, and interpolating an unscored
        # variant's None strengths/weaknesses would put the word "None" into the next generation's prompt.
        if gen < gens and winner is None:
            base = (f"No variant was scored in the previous generation, so no winning approach was "
                    f"identified. Produce a fresh attempt at the original task: {req.base_prompt}")
        elif gen < gens:
            base = (f"Evolve and improve this winning approach with mutation rate {mutation:.2f} "
                    f"(0 = refine carefully, 1 = reimagine boldly), keeping its strengths "
                    f"('{winner.strengths}') and fixing its weaknesses ('{winner.weaknesses}'):\n"
                    f"{winner.response[:600]}\n\nOriginal task: {req.base_prompt}")

    # W495 (FU-127, S8.0) — the prompt used to ask "what makes the winner strongest" on every run,
    # including the runs where nothing scored a variant. Asking that question of an unscored tournament
    # is how a summary comes back describing a winner that was never chosen.
    if winner is None:
        analysis_prompt = (
            f"Summarise in 3 sentences this '{req.name}' evolution tournament (ran {gens} generation(s) at "
            f"temperature {temperature:.2f}, mutation {mutation:.2f}). IMPORTANT: no variant was scored, so "
            f"there is NO winner — do not name one or describe one as strongest. Say what was produced and "
            f"what would have to happen for a fitness score to exist. Domain: {req.domain}.\n\n" + _FIGURES
        )
    else:
        analysis_prompt = (
            f"Summarise in 3 sentences this '{req.name}' evolution tournament (ran {gens} generation(s) at "
            f"temperature {temperature:.2f}, mutation {mutation:.2f}): what makes the winner strongest, and what "
            f"should the next generation improve? Domain: {req.domain}.\n\n" + _FIGURES
        )
    _an_meta = await gateway.query_meta(analysis_prompt, agent="incubator", augment=False,
                                        user_text=(req.base_prompt or None))   # W641
    analysis = _an_meta.get("output", "") or ""
    _record(_an_meta)

    return TournamentResult(
        tournament_id=tournament_id,
        name=req.name,
        variants_evaluated=n,
        winner=winner,
        scored=bool(winner is not None),
        winner_basis=(
            "the highest fitness score returned by the serving resource" if winner is not None else
            "NO WINNER — the serving resource scored no variant, so none was evaluated and none is "
            "ranked. On the deterministic floor the scorer emits no VARIANT|SCORE lines and the variants "
            "come back as the same text."),
        leaderboard=leaderboard,
        analysis=analysis,
        ai_provenance=prov,
        completed_at=time.time(),
        generations_run=gens,
    )


# ── §7 Reactor — Experimentation ("what-if" scenarios) ───────────────────────
class ExperimentRequest(BaseModel):
    subject: str
    domain: str = "general"
    scenarios: list[str] = []   # the "what-if" scenarios to project + compare (capped at 6)
    fitness_criteria: str = "impact, feasibility, risk, opportunity"


class ScenarioOutcome(BaseModel):
    scenario: str
    outcome: str
    served_by: str


class ExperimentResult(BaseModel):
    experiment_id: str
    subject: str
    domain: str
    scenarios_run: int
    outcomes: list[ScenarioOutcome]
    comparison: str
    # §7 (W497, FU-219) — whether the comparison actually ordered the scenarios, and how that was decided
    ranked: bool = False
    ranking_basis: str = ""
    ai_provenance: dict
    quality_assurance: dict
    completed_at: float


@router.post("/api/v1/reactor/experiment", response_model=ExperimentResult)
async def reactor_experiment(req: ExperimentRequest) -> ExperimentResult:
    """The §7 Reactor's Experimentation engine: project the outcome of each user-defined WHAT-IF scenario
    against the subject, then compare + rank them — on Workstation's OWN fabric (in-house provenance),
    QMS-gated + document-controlled (§10/§8)."""
    scenarios = [s.strip() for s in req.scenarios if s and s.strip()][:6]
    if not scenarios:
        raise HTTPException(status_code=400, detail="Provide at least one 'what-if' scenario.")
    #  W1744 (M18; FU-1906 part b) - THE SCREEN AT THIS DOOR, before anything is composed or stored
    from agentic_core.legal import specialist as _sp1744
    _sp1744.refuse_at_door("this experiment", "experiment", ("the subject", req.subject), ("the domain", req.domain),
                           ("the fitness criteria", req.fitness_criteria), *[("a scenario", s) for s in scenarios])
    eid = uuid.uuid4().hex[:10]
    prov: dict = {"posture": "in-house-first", "served_by": {}, "any_external": False, **_reply_evidence()}

    def _record(meta: dict) -> str:
        sb = meta.get("served_by", "native")
        prov["served_by"][sb] = prov["served_by"].get(sb, 0) + 1
        prov["any_external"] = prov["any_external"] or bool(meta.get("is_external"))
        return sb

    #  G149 review 1 (FU-3037) - the fields beside the first are the person's words too: read by the forecast-figure rule
    from agentic_core.ai import forecast_rule as _fr3037
    outcomes: list[ScenarioOutcome] = []
    for sc in scenarios:
        with _fr3037.asking(sc, req.domain, req.fitness_criteria):
            meta = await gateway.query_meta(
                f"You are the §7 Reactor's Experimentation engine. Subject: {req.subject} (domain: {req.domain}).\n"
                f"WHAT-IF scenario: {sc}\n\nSay in words what could follow under this scenario, and what it depends on:\n"
                "## What Could Follow\n## Key Risks\n## Opportunities\n## Net Assessment (one line)\n\n" + _FIGURES,
                agent="reactor-experiment", augment=False, user_text=(req.subject or None))   # W641
        outcomes.append(ScenarioOutcome(scenario=sc, outcome=(meta.get("output", "") or "")[:1200],
                                        served_by=_record(meta)))

    with _fr3037.asking(req.fitness_criteria):
        comp_meta = await gateway.query_meta(
            f"Compare these what-if scenario outcomes for «{req.subject}». Rank them best→worst against: "
            f"{req.fitness_criteria}. Provide:\n## Ranking\n## Key Differences\n## Recommendation\n\n"
            + "\n\n".join(f"SCENARIO: {o.scenario}\n{o.outcome[:500]}" for o in outcomes),
            agent="reactor-experiment", augment=False, user_text=(req.subject or None))   # W641
    comparison = comp_meta.get("output", "") or ""
    _record(comp_meta)
    # §7 (W497, FU-219, class C1) — the fabric panel called this run "ranked". The prompt ASKS for a
    # ranking; on the deterministic floor the "## Ranking" section comes back as the floor's own
    # scaffold ("Generate >=3 distinct variants of the approach."), so nothing was ranked and the panel
    # claimed it had been. A ranking exists when the comparison names the scenarios in an order; that is
    # checkable, so it is checked rather than assumed from the heading being present.
    _named = [o.scenario for o in outcomes if o.scenario and o.scenario[:40].lower() in comparison.lower()]
    _ranked = len(_named) >= 2
    _rank_basis = (f"the comparison names {len(_named)} of {len(outcomes)} scenario(s), so they are put "
                   f"in an order" if _ranked else
                   f"NOT RANKED — the comparison names {len(_named)} of {len(outcomes)} scenario(s), so "
                   f"nothing here orders them. The section heading was requested in the prompt; on the "
                   f"deterministic floor it comes back as a generic frame, not a ranking.")

    combined = comparison + "\n" + "\n".join(o.outcome for o in outcomes)
    qa = await assure_delivery(combined, [o.scenario for o in outcomes], label="experiment",
                               served_by=prov["served_by"])

    return ExperimentResult(
        experiment_id=eid, subject=req.subject, domain=req.domain, scenarios_run=len(scenarios),
        outcomes=outcomes, comparison=comparison, ai_provenance=prov, quality_assurance=qa,
        ranked=_ranked, ranking_basis=_rank_basis,
        completed_at=time.time(),
    )


# ── §7 Petri dish — a small CONTAINED culture: grow one specimen in isolation, then assess viability ──
class PetriRequest(BaseModel):
    specimen: str                  # the idea / hypothesis / concept to culture
    domain: str = "general"
    medium: str = "standard"       # the conditions/environment to culture it in
    iterations: int = 1            # culture passages (1-3)


class PetriResult(BaseModel):
    culture_id: str
    specimen: str
    domain: str
    medium: str
    passages: int
    culture: str
    # §7 · §15.6 (W494, FU-109) — three-state: True, False, or None for "not assessable". The verdict
    # was a bool computed as "the words 'not viable' are absent from the tail", which the deterministic
    # floor never writes, so every floor-served culture came back viable=True. A specimen of
    # "sell ice to penguins, financed with riba loans" was returned VIABLE.
    viable: bool | None
    viable_basis: str
    ai_provenance: dict
    quality_assurance: dict
    cultured_at: float


@router.post("/api/v1/petri/culture", response_model=PetriResult)
async def petri_culture(req: PetriRequest) -> PetriResult:
    """§7 Petri dish — a small, CONTAINED experimentation space: culture one specimen (idea/hypothesis) in
    isolation under the chosen medium, growing it over a few passages on Workstation's OWN fabric, then
    assess viability — QMS-gated + recorded in the §8 organism. The smallest contained experiment, distinct
    from the Reactor's multi-scenario what-ifs and the Incubator's evolutionary tournament."""
    if not req.specimen.strip():
        raise HTTPException(status_code=400, detail="Provide a specimen (idea/hypothesis) to culture.")
    #  W1744 (M18; FU-1906 part b) - THE SCREEN AT THIS DOOR, before anything is composed or stored
    from agentic_core.legal import specialist as _sp1744
    _sp1744.refuse_at_door("this culture", "petri", ("the specimen", req.specimen), ("the domain", req.domain),
                           ("the medium", req.medium))
    passages = max(1, min(3, int(req.iterations)))
    cid = uuid.uuid4().hex[:10]
    prov: dict = {"posture": "in-house-first", "served_by": {}, "any_external": False, **_reply_evidence()}

    def _record(meta: dict) -> None:
        sb = meta.get("served_by", "native")
        prov["served_by"][sb] = prov["served_by"].get(sb, 0) + 1
        prov["any_external"] = prov["any_external"] or bool(meta.get("is_external"))

    #  G149 review 1 (FU-3037) - the fields beside the first are the person's words too: read by the forecast-figure rule
    from agentic_core.ai import forecast_rule as _fr3037
    culture = req.specimen
    for p in range(passages):
        with _fr3037.asking(req.medium, req.domain):
            meta = await gateway.query_meta(
                f"You are the §7 Petri dish — a contained culture. Culture this specimen in ISOLATION under the "
                f"medium «{req.medium}» (domain: {req.domain}), passage {p + 1}/{passages}.\n\nSpecimen: {culture[:900]}\n\n"
                "Grow it — what it develops into under these conditions:\n"
                "## Growth (how it develops)\n## Nutrients Required (what it needs to thrive)\n"
                "## Contamination Risks (what could spoil it)\n## Viability (VIABLE or NOT-VIABLE — one line, justified)",
                agent="petri-culture", augment=False, user_text=(req.specimen or None))   # W641
        culture = (meta.get("output", "") or "").strip() or culture
        _record(meta)

    # §7 · §15.6 (W494, FU-109) — a verdict read off the ABSENCE of two phrases cannot come out false
    # when the writer never produces them. It now requires the model to state VIABLE explicitly, and
    # where no resource assessed the culture at all the verdict is None — not assessable — rather than
    # the optimistic default. An affirmative marker can be absent; an absent marker is not a pass.
    tail = culture.lower()[-400:]
    _says_not = ("not-viable" in tail) or ("not viable" in tail)
    _says_yes = ("viable" in tail) and not _says_not
    _floor_served = not any(k for k in (prov.get("served_by") or {}) if k not in ("native", "template"))
    if _says_not:
        viable, viable_basis = False, "the culture states NOT-VIABLE"
    elif _floor_served:
        viable = None
        viable_basis = ("NOT ASSESSABLE — the culture was composed by the deterministic floor, which "
                        "does not judge viability. The old verdict was 'the words \"not viable\" are "
                        "absent', which the floor never writes, so it could only ever say viable.")
    elif _says_yes:
        viable, viable_basis = True, "the culture states VIABLE"
    else:
        viable = None
        viable_basis = "NOT ASSESSABLE — the culture states neither VIABLE nor NOT-VIABLE"
    qa = await assure_delivery(culture, ["Growth", "Nutrients Required", "Contamination Risks", "Viability"], label="petri",
                               served_by=prov["served_by"])
    return PetriResult(culture_id=cid, specimen=req.specimen, domain=req.domain, medium=req.medium,
                       passages=passages, culture=culture, viable=viable, viable_basis=viable_basis,
                       ai_provenance=prov,
                       quality_assurance=qa, cultured_at=time.time())


# ── §7 Reactor — Studio (2D/3D visual analytics & insight) ───────────────────
class StudioPoint(BaseModel):
    label: str
    value: float
    z: Optional[float] = None   # optional 3rd dimension (magnitude) for scatter — honest 2D + magnitude


class StudioRequest(BaseModel):
    title: str
    domain: str = "general"
    chart_type: str = "bar"     # bar | line | scatter
    series: list[StudioPoint] = []
    insight: bool = True


class StudioResult(BaseModel):
    title: str
    domain: str
    chart_type: str
    dimensions: int             # 2, or 3 when any point carries a z magnitude
    series: list[StudioPoint]
    analytics: dict             # deterministic stats computed from the REAL series (no fabrication)
    insight: str
    ai_provenance: dict
    quality_assurance: dict
    generated_at: float


@router.post("/api/v1/reactor/studio", response_model=StudioResult)
async def reactor_studio(req: StudioRequest) -> StudioResult:
    """The §7 Reactor's Studio: 2D/3D visual analytics & insight over a REAL data series. Computes
    deterministic statistics (count/total/mean/min/max/range) from the provided values — never invents
    numbers — and an in-house insight narrative interpreting them; the chart is rendered client-side
    (bar/line/scatter; scatter carries an optional z magnitude). QMS-gated + document-controlled."""
    pts = [p for p in req.series if p.label and p.label.strip()]
    if not pts:
        raise HTTPException(status_code=400, detail="Provide at least one data point (label + value).")
    #  W1744 (M18; FU-1906 part b) - THE SCREEN AT THIS DOOR, before anything is composed or stored
    from agentic_core.legal import specialist as _sp1744
    _sp1744.refuse_at_door("this chart", "reactor_studio", ("the title", req.title), ("the domain", req.domain),
                           *[("a point's label", p.label) for p in pts])
    chart_type = req.chart_type if req.chart_type in ("bar", "line", "scatter") else "bar"
    values = [p.value for p in pts]
    total = round(sum(values), 4)
    mean = round(total / len(values), 4)
    # §4.5 class (W433) — `max(pts, key=...)` returns the FIRST maximal point in the caller's list
    # order, so a tie named an arbitrary winner and the SAME data reordered named a different one.
    # Reproduced live: [Q1=240, Q2=180, Q3=240] reported max "Q1"; the same three reordered reported
    # "Q3". With an all-zero series (which this page manufactures itself — its parseSeries coerces
    # any unparseable field to 0) BOTH min and max reported "North". That label is printed to the
    # user as the top performer AND injected into the insight prompt below, which asks the model for
    # a "Recommended Action" — so an arbitrary pick seeded a recommendation.
    _vmax = max(values)
    _vmin = min(values)
    _maxes = [p for p in pts if p.value == _vmax]
    _mins = [p for p in pts if p.value == _vmin]
    pmax, pmin = _maxes[0], _mins[0]
    dimensions = 3 if any(p.z is not None for p in pts) else 2
    analytics = {
        "count": len(pts), "total": total, "mean": mean,
        # `tied_with` is empty in the ordinary case, so a real winner still reads as a winner.
        "min": {"label": pmin.label, "value": _vmin, "tied_with": [p.label for p in _mins[1:]]},
        "max": {"label": pmax.label, "value": _vmax, "tied_with": [p.label for p in _maxes[1:]]},
        "range": round(_vmax - _vmin, 4),
    }
    # What the narrative is told. A tie must not be handed to the model as a single named leader,
    # or the disclosure in the payload is undone by the prose next to it.
    _max_stat = (f"max {_vmax} (tied across {', '.join(p.label for p in _maxes)})"
                 if len(_maxes) > 1 else f"max {pmax.label} ({_vmax})")
    _min_stat = (f"min {_vmin} (tied across {', '.join(p.label for p in _mins)})"
                 if len(_mins) > 1 else f"min {pmin.label} ({_vmin})")

    prov: dict = {"posture": "in-house-first", "served_by": {}, "any_external": False, **_reply_evidence()}
    insight = ""
    if req.insight:
        meta = await gateway.query_meta(
            f"You are the §7 Reactor's Studio analyst. Title: {req.title} (domain: {req.domain}, {dimensions}D "
            f"{chart_type} chart). Interpret ONLY these real data points (do not invent any numbers):\n"
            + "; ".join(f"{p.label}={p.value}" + (f"/z{p.z}" if p.z is not None else "") for p in pts)
            + f"\nStats: total {total}, mean {mean}, {_max_stat}, {_min_stat}.\n\n"
            "## Insight (3-4 sentences)\n## Notable Pattern\n## Recommended Action",
            agent="reactor-studio", augment=False, user_text=(req.title or None))   # W641
        insight = meta.get("output", "") or ""
        sb = meta.get("served_by", "native")
        prov["served_by"][sb] = prov["served_by"].get(sb, 0) + 1
        prov["any_external"] = bool(meta.get("is_external"))

    qa = await assure_delivery(insight or f"{req.title}: {analytics}", [p.label for p in pts], label="studio",
                               served_by=prov["served_by"])

    return StudioResult(
        title=req.title, domain=req.domain, chart_type=chart_type, dimensions=dimensions,
        series=pts, analytics=analytics, insight=insight, ai_provenance=prov,
        quality_assurance=qa, generated_at=time.time(),
    )


# ── Intelligence (replaces missing v320 endpoints) ───────────────────────────

@router.get("/api/v1/intelligence/insights")
async def intelligence_insights(user: dict | None = Depends(get_current_user)) -> dict:
    """
    Portfolio-derived insights — computed from real project data, no randoms.
    Replaces the missing /api/v320/intelligence/insights that caused 404s.
    """
    try:
        from agentic_core.projects.api import _all_projects
        #  W2707 review 1 - the projects this caller may reach (their own; an administrator every one; sign-in off
        #  every one), as GET /api/v1/projects lists them: every person's were counted and their realms named
        from agentic_core.auth import owner_ids as _oi2707r1
        _u2707r1 = user if isinstance(user, dict) else None
        projects = [p for p in _all_projects() if _oi2707r1.may_reach(_u2707r1, p)]
        by_stage = {"concept": 0, "prototype": 0, "commercialise": 0}
        by_realm: dict[str, int] = {}
        total_outputs = 0
        for p in projects:
            by_stage[p.stage] = by_stage.get(p.stage, 0) + 1
            by_realm[p.realm] = by_realm.get(p.realm, 0) + 1
            total_outputs += len(p.outputs)

        # §4.5 class (W433) — `max(by_realm, key=...)` returns the FIRST maximal key in insertion
        # order over INTEGER project counts, so two realms with one project each named whichever was
        # created first as the portfolio leader. With a handful of projects a tie is the normal case,
        # not the edge case, and "Top realm: X" is a bare superlative with no count behind it.
        _rmax = max(by_realm.values()) if by_realm else 0
        _rtop = sorted(r for r, n in by_realm.items() if n == _rmax)
        top_realm = (_rtop[0] if len(_rtop) == 1 else
                     " and ".join(_rtop) if by_realm else "none")
        _realm_phrase = ("no projects yet" if not by_realm else
                         f"Top realm: {top_realm} ({_rmax} project{'' if _rmax == 1 else 's'})"
                         if len(_rtop) == 1 else
                         f"{len(_rtop)} realms tied at the top — {top_realm} "
                         f"({_rmax} project{'' if _rmax == 1 else 's'} each)")
        # W506 (FU-164) - the statuses actually present, so a title can name them instead of calling
        # every project "active". Counted from the records, never assumed.
        _by_status: dict[str, int] = {}   # builtin generic: Dict is not imported in this module
        for _p in projects:
            #  holds Project MODELS, not dicts - the loop above reads p.stage the same way.
            _st = str(getattr(_p, "status", None) or "unknown")
            _by_status[_st] = _by_status.get(_st, 0) + 1
        by_status_phrase = ", ".join(f"{n} {st}" for st, n in sorted(_by_status.items()))
        insights = []
        if projects:
            insights.append({
                "id": "i-1",
                "type": "Portfolio",
                # W506 (FU-164, sweep S13.9) - "active" counted EVERY project whatever its status, and
                # the live statuses are idle and done. The title now says what was counted.
                "title": (f"{len(projects)} project(s) across {len(by_realm)} realm(s)"
                          + (f" - {by_status_phrase}" if by_status_phrase else "")),
                "detail": f"{_realm_phrase}. {total_outputs} deliverables generated.",
                "score": min(1.0, 0.5 + len(projects) * 0.05),
                # W521 - the basis narrowed the population to a status, over len(projects), which
                # counts every project whatever its status. The title had that same word removed
                # for this reason in W506; the basis beside it kept it for fifteen rounds.
                "score_basis": ("salience weight: 0.5 rising 0.05 per project of any status (capped "
                                "at 1.0) "
                                "— it scales with portfolio size, it does not measure the portfolio"),
            })
        if by_stage["concept"] > 0:
            insights.append({
                "id": "i-2",
                "type": "Opportunity",
                # W506 (FU-164, sweep S13.9) - "ready to run" was the concept STAGE and nothing else;
                # no check established that a run could start. The title names the stage.
                "title": f"{by_stage['concept']} project(s) at the concept stage",
                "detail": "Run the AI workflow to generate a Concept Document and advance to prototype.",
                "score": 0.82,
                "score_basis": "salience weight: a fixed constant for this insight type, not a measurement",
            })
        if by_stage["prototype"] > 0:
            insights.append({
                "id": "i-3",
                "type": "Advancement",
                # W521 (FU-164, sweep S13.9) - the THIRD of C10's three claims, left behind when W506
                # fixed the other two. The old title asserted a readiness for commercialisation that was
                # derived from the prototype STAGE and nothing else: measured, no such check exists - there
                # is no gate, score or approval a prototype passes, so the title asserted a test that never
                # ran. Same defect as the readiness claim W506 removed from the insight above it, and the
                # replaced wording is recorded in the commit rather than repeated here where a guard reads.
                # The title names the stage.
                "title": f"{by_stage['prototype']} project(s) at the prototype stage",
                "detail": ("Propose advancement via GovernanceHub to unlock the Commercialise stage. "
                           "No eligibility check has been performed - this counts the stage, not readiness."),
                "score": 0.91,
                "score_basis": "salience weight: a fixed constant for this insight type, not a measurement",
            })
        if not insights:
            insights.append({
                "id": "i-0",
                "type": "Onboarding",
                "title": "No projects yet — create your first project to unlock insights",
                "detail": "Navigate to Projects and create an Enterprise project to begin.",
                "score": 0.5,
                "score_basis": "salience weight: a fixed constant for this insight type, not a measurement",
            })
        # W576 — the sibling returns of this function carry the SAME keys. The crash branch
        # below could not know a project count, and `None` says that; `0` would be a measured
        # zero it never measured.
        return {"insights": insights, "computed_at": time.time(), "total_projects": len(projects),
                "error": None,
                "score_meaning": ("every insight's `score` is a SALIENCE WEIGHT used to order the list; "
                                  "three of the four are fixed constants per insight type and the fourth "
                                  "scales with the project count. None of them measures the subject the "
                                  "insight names.")}
    except Exception as exc:
        # W576 (FU-323) — A CRASH MUST NOT RENDER AS AN EMPTY PORTFOLIO. This returned
        # `insights: []` plus an `error` key that NO READER READ: the sole consumer
        # (pages/coe/KnowledgeHub.tsx) takes `data.insights` only, and an empty list renders
        # "Create projects to generate portfolio insights". So a store read failing, or a project
        # record missing a field, was shown to the founder as the statement that they have no
        # projects — a failure presented as a measured zero, on a reached page.
        #
        # THE FAILURE IS CARRIED IN `insights` ITSELF, not only beside it. A reader that takes the
        # list and nothing else still tells the truth, which is the only version of this fix that
        # cannot be undone by a consumer who never learns about the second key. `error` stays for
        # callers that do look, and the page renders it too.
        return {
            "insights": [{
                "id": "i-err",
                "type": "Unavailable",
                "title": "Portfolio insights could not be computed",
                "detail": (f"The computation failed, so this is NOT a statement that you have no "
                           f"projects or no deliverables — nothing was counted. Reason: {exc}"),
                "score": 1.0,
                "score_basis": ("salience weight: fixed, so the failure sorts to the top. It measures "
                                "nothing about the portfolio, which is the point"),
            }],
            "error": str(exc),
            "computed_at": time.time(),
            # NOT KNOWN rather than absent: nothing was counted, and a reader indexing these
            # on this branch would otherwise get undefined (FU-334's class, in this round's
            # own new branch).
            "total_projects": None,
            "score_meaning": ("no insight was produced, so no score was assigned and there is "
                              "nothing here for a score to mean"),
        }


#  W1712 (FU-1871, FU-1905) - A READ COMPOSES NOTHING AND WRITES NOTHING. The GET ran a model and rewrote its cache
#  whenever the cache was an hour old, so a link followed from another site, or a reader, spent work and wrote. The GET
#  now answers the stored forecast, or says none has been composed and that a POST composes one; the POST (a new
#  method on the same path; nothing in the pages calls the route, so nothing breaks) composes it and stores it whole.
FORECAST_NONE = ("No forecast has been composed: a GET composes nothing. POST /api/v1/intelligence/forecasts composes "
                 "one from the portfolio and stores it.")


def _forecast_path():
    return data_path("forecasts_cache.json")


#  F04 (W1974) - A FORECAST IS ITS COMPOSER'S. The POST read every person's projects (_all_projects, no owner) into the
#  model's prompt and kept one forecast for everyone, which the GET answered to every signed-in account. Now the POST
#  reads only the projects the caller may reach (user_can_access, as GET /api/v1/projects lists them), its model call is
#  kept under the caller's name, and the forecast is kept under its composer (by_owner, keyed by request_owner_id); the
#  GET answers the caller's own forecast, or none. A forecast kept before this round (one forecast, no composer) is the
#  administrator's only under sign-in, kept, never deleted; sign-in off is one person. The erasure removes a person's.
def _forecast_store() -> dict:
    """Review 2 of W1974 - the forecasts kept, read whole (W472's strict read) or refused 503, never read as empty: the
    store holds every composer's forecast, so a write over an unreadable file would drop the other people's."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        return read_json_strict(_forecast_path(), {}, expect=dict)
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=(
            f"{e}; the forecasts kept could not be read whole, so none is answered or composed. Fix or restore the "
            "file; it is never replaced.")) from e


def _forecasts_held() -> dict:
    """{composer: forecast} as kept; a forecast kept before W1974 (no composer) under the key None. A store that
    cannot be read whole is refused (503, _forecast_store), never answered as no forecast."""
    held = _forecast_store()
    if isinstance(held.get("forecast"), str):                    # one forecast, kept before W1974: no composer
        return {None: held}
    by = held.get("by_owner")
    out = {k: v for k, v in by.items() if isinstance(v, dict)} if isinstance(by, dict) else {}
    old = held.get("kept_before_w1974")                           # the one forecast kept before, moved aside, kept
    if isinstance(old, dict) and isinstance(old.get("forecast"), str):
        out[None] = old
    return out


def _forecast_key(user, by: dict) -> str:
    """Review 2 of W2707 - the key the caller's forecast is kept under: their name, unless the forecast kept under it
    was composed by another account (an earlier account's, its name since given to someone new: the migration's rule
    over the name and the forecast's generated_at, auth/owner_ids.py); then the name with a digest of the caller's
    account id (owner_ids.name_keyed_suffix), so the earlier person's forecast is neither answered to them nor written
    over. While the stores cannot be read whole: 503."""
    name = request_owner_id(user, "default")
    from agentic_core.auth.core import auth_enabled
    if not auth_enabled() or not isinstance(user, dict):
        return name
    from agentic_core.auth import owner_ids as _oi
    uid = _oi.account_id_of(user)
    if not uid:
        return name
    if name + _oi.acct_key(uid) in by:
        return name + _oi.acct_key(uid)
    kept = by.get(name)
    try:
        return name + _oi.name_keyed_suffix(name, uid, kept, kept.get("generated_at") if isinstance(kept, dict)
                                            else None)
    except _oi.Unread:
        raise HTTPException(status_code=503, detail=(
            "The users store or the names' history could not be read whole, so whose the kept forecast is was not "
            "decided: none is answered or composed.")) from None


def _forecast_for(user) -> dict | None:
    """The caller's own kept forecast; with none, a forecast kept before W1974 for a caller who may reach an unowned
    record (an administrator; sign-in off, the one person)."""
    held = _forecasts_held()
    own = held.get(_forecast_key(user, held))                   # review 2 of W2707 - the account's, not the name's
    if own is None and None in held and user_can_access(user, None):
        own = held[None]
    return own


def erase_forecasts(name: str, uid=None) -> int:
    """F04 (W1974) - the erasure: the forecast the person composed, removed (1), else 0. A forecast kept before W1974
    names no composer and is kept."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    path = _forecast_path()
    if not path.exists():
        return 0
    with store_lock(path):
        held = read_json_strict(path, {}, expect=dict)
        by = held.get("by_owner") if isinstance(held.get("by_owner"), dict) else None
        if not by:
            return 0
        #  review 2 of W2707 - by the account's id: the forecast under the name only when that account composed it
        #  (an earlier account's, under a name since given to this person, is kept), and the one under its own key
        from agentic_core.auth import owner_ids as _oi
        gone = []
        if name in by:
            kept = by[name]
            when = kept.get("generated_at") if isinstance(kept, dict) else None
            if not uid or not _oi.name_keyed_suffix(name, uid, kept, when):
                gone.append(name)
        if uid and name + _oi.acct_key(uid) in by:
            gone.append(name + _oi.acct_key(uid))
        for k in gone:
            del by[k]
        if gone:
            atomic_write_json(path, held)
        return len(gone)


@router.get("/api/v1/intelligence/forecasts")
async def intelligence_forecasts(user: dict | None = Depends(get_current_user)) -> dict:
    """The stored 90-day portfolio forecast (W1712: composed by the POST; this read runs no model and writes nothing).
    F04 (W1974): the caller's own forecast only."""
    stored = _forecast_for(user if isinstance(user, dict) else None)
    if not isinstance(stored, dict) or not isinstance(stored.get("forecast"), str):
        return {"forecast": None, "composed": False, "basis": FORECAST_NONE}
    return {**stored, "composed": True, "basis": ("the forecast as it was stored when POST "
                                                  "/api/v1/intelligence/forecasts composed it; this read composes "
                                                  "nothing")}


@router.post("/api/v1/intelligence/forecasts")
async def compose_intelligence_forecast(user: dict | None = Depends(get_current_user)) -> dict:
    """AI-written 90-day portfolio forecast, composed and stored (W1712: the GET reads it).
    Replaces the missing /api/v320/intelligence/forecasts that caused 404s.
    F04 (W1974): composed from the caller's own projects only, and kept as the caller's."""
    from agentic_core.config import atomic_write_json, store_lock
    user = user if isinstance(user, dict) else None
    _forecast_store()               # review 2 of W1974 - an unreadable store is refused before anything is composed
    projects = []
    try:
        from agentic_core.projects.api import _all_projects
        from agentic_core.auth import owner_ids as _oi2707          # W2707 - a project's owner is its account id
        projects = [p for p in _all_projects() if _oi2707.may_reach(user, p)]      # F04 (W1974)
        from agentic_core.ai import words_owner as _wo186     # G186 review 1 - an administrator reaches every project
        _wo186.reads_anothers(user, lambda: all(_oi2707.is_mine(user, p) for p in projects), "the projects reached")
        summary = f"{len(projects)} projects: " + ", ".join(
            f"{p.title} ({p.stage})" for p in projects[:5]
        )
    except Exception:
        summary = "no projects yet"

    prompt = (
        "You are a strategic AI advisor writing a concise 90-day forecast for a portfolio.\n"
        f"Current portfolio: {summary}\n\n"
        "Write a 90-day forecast with exactly 3 sections:\n"
        "1. MOMENTUM (what is building): 2-3 sentences\n"
        "2. RISKS (what to watch): 2-3 sentences\n"
        "3. RECOMMENDED ACTIONS (top 3 priorities): numbered list\n\n"
        "Be specific to the portfolio state. If no projects exist, write a getting-started forecast. "
        #  G149 (FU-3037) - the platform gives no forecast figure (forecast_rule.RULE), in its own prompt as in an answer
        "Words only: state no forecast figure (no sum of money, count, rate, percentage or probability)."
    )
    # W506 (P2.2) - the forecast says what wrote it. FU-164 (S8.11) is the same claim on the export side:
    # a dropped served_by leaves the page with no provenance chip and the file with no header.
    _fr = await gateway.query_meta(prompt, agent="intelligence", augment=False,
                                   owner_id=(user.get("username") if user else None))      # F04 (W1974)
    forecast_text = _fr.get("output", "")

    result = {**_reply_evidence(_fr.get('served_by')), 
        "forecast": forecast_text,
        "served_by": _fr.get("served_by"),
        "is_external": bool(_fr.get("is_external")),
        "generated_at": time.time(),
        "portfolio_size": len(projects),
    }
    path = _forecast_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(path):                              # W1712 - written whole, never torn
        held = _forecast_store()        # review 2 of W1974 - read whole under the lock, or refused: never written over
        if isinstance(held.get("forecast"), str):       # F04 (W1974) - the one forecast kept before: kept, no composer
            held = {"by_owner": {}, "kept_before_w1974": held}
        _by = held.setdefault("by_owner", {})
        _by[_forecast_key(user, _by)] = result          # review 2 of W2707 - the account's key, never an earlier one's
        atomic_write_json(path, held)
    return {**result, "composed": True}


# ── Reactor (composite) ─────────────────────────────────────────────────────────
# The §7 Reactor as the vision defines it: a Reactor = Incubator (parameterised Temperature/Mutation/
# Iteration evolution) + Experimentation (what-if scenarios) + Studio (2D/3D analytics & insight). This
# orchestrates the three REAL sub-engines into one run on the OWNED native swarm; the Studio visualises
# the genuine per-variant fitness scores produced by the Incubator (never fabricated numbers).

class ReactorCompositeRequest(BaseModel):
    subject: str
    domain: str = "general"
    # Incubator — generation/evolution loop
    variants: int = 3
    temperature: float = 0.7
    mutation: float = 0.5
    iterations: int = 1
    # Experimentation — what-if scenarios
    scenarios: list[str] = []
    fitness_criteria: str = "impact, feasibility, risk, opportunity"


async def run_reactor_composite(subject: str, domain: str = "general", variants: int = 3,
                                temperature: float = 0.7, mutation: float = 0.5, iterations: int = 1,
                                scenarios: Optional[list] = None,
                                fitness_criteria: str = "impact, feasibility, risk, opportunity") -> dict:
    """Run the composite Reactor (Incubator + Experimentation + Studio) as one orchestrated run on the
    native swarm. Shared by the live endpoint and the §7 fabric composition dispatch."""
    subject = (subject or "").strip() or "the subject"
    # 1 — Incubator: evolve variants over Temperature / Mutation / Iteration
    evo = await incubator_evolve(EvolveTournamentRequest(
        name=subject[:80], base_prompt=subject, domain=domain, variants=variants,
        temperature=temperature, mutation=mutation, iterations=iterations))
    # 2 — Experimentation: project + compare what-if scenarios
    scen = [s for s in (scenarios or []) if s and str(s).strip()] or [
        f"Pursue: {subject}", f"Defer: {subject}", f"Pivot: {subject}"]
    exp = await reactor_experiment(ExperimentRequest(
        subject=subject, domain=domain, scenarios=scen, fitness_criteria=fitness_criteria))
    # 3 — Studio: 2D analytics + insight over the REAL evolution fitness leaderboard (genuine data)
    # §7 (W495, FU-127, S8.0) — the comment above calls this "the REAL evolution fitness leaderboard
    # (genuine data)". Those figures were HARD-CODED (0.95 / 0.90 / 0.85 by list position) on every
    # floor-served run, so the chart plotted list ORDER as measured fitness. Only SCORED variants are
    # plotted; an unscored tournament produces no chart and says why. (It would also now raise:
    # float(None), once the invented fallback was removed.)
    _scored_variants = [v for v in (evo.leaderboard or []) if v.scored and v.fitness_score is not None]
    pts = [StudioPoint(label=(v.variant_id or f"rank{v.rank}")[:24], value=round(float(v.fitness_score), 4))
           for v in _scored_variants]
    _chart_basis = ("" if pts else
                    f"NO CHART — none of the {len(evo.leaderboard or [])} variant(s) was scored, so there "
                    f"is no fitness to plot. " + (evo.winner_basis or ""))
    studio = None
    if pts:
        studio = await reactor_studio(StudioRequest(
            title=f"{subject[:60]} — variant fitness", domain=domain, chart_type="bar", series=pts, insight=True))
    served: set = set()
    for prov in (getattr(exp, "ai_provenance", None),
                 getattr(studio, "ai_provenance", None) if studio else None):
        if isinstance(prov, dict):
            served.update((prov.get("served_by") or {}).keys())
    return {**_reply_evidence(), 
        "reactor": "composite",
        "subject": subject,
        "served_by": ",".join(sorted(s for s in served if s)) or "native",
        "sub_facilities": ["incubator", "experimentation", "studio"],
        "evolution": {"generations_run": evo.generations_run, "variants_evaluated": evo.variants_evaluated,
                      "winner": (evo.winner.response[:300] if evo.winner else None),
                      "winner_fitness": (evo.winner.fitness_score if evo.winner else None),
                      # W495 (FU-127, S8.0) — the composite reported a winner_fitness and said nothing
                      # about whether anything had scored it
                      "scored": bool(evo.winner is not None),
                      "winner_basis": evo.winner_basis,
                      "variants_scored": len(_scored_variants),
                      "analysis": (evo.analysis or "")[:300]},
        "experimentation": {"scenarios_run": exp.scenarios_run, "comparison": (exp.comparison or "")[:300]},
        "studio": ({"dimensions": studio.dimensions, "analytics": studio.analytics,
                    "insight": (studio.insight or "")[:300]} if studio else None),
        # W495 (FU-127, S8.0) - why there is no chart, when there is none
        "studio_basis": _chart_basis,
        "run_id": uuid.uuid4().hex[:12],
    }


@router.post("/api/v1/reactor/composite")
async def reactor_composite(req: ReactorCompositeRequest):
    """The §7 Reactor = Incubator (Temperature/Mutation/Iteration evolution) + Experimentation (what-if
    scenarios) + Studio (2D analytics & insight over the real evolution fitness) — one orchestrated run
    on Workstation's OWN native swarm. Reconfigurable · rerunnable · reusable."""
    #  W1744 (M18; FU-1906 part b) - THE SCREEN AT THIS DOOR, before anything is composed or stored
    from agentic_core.legal import specialist as _sp1744
    _sp1744.refuse_at_door("this composite run", "composite", ("the subject", req.subject), ("the domain", req.domain),
                           ("the fitness criteria", req.fitness_criteria), *[("a scenario", s) for s in req.scenarios])
    return await run_reactor_composite(
        req.subject, domain=req.domain, variants=req.variants, temperature=req.temperature,
        mutation=req.mutation, iterations=req.iterations, scenarios=req.scenarios,
        fitness_criteria=req.fitness_criteria)
