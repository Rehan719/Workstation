"""
Business Development Process Intelligence Engine (BDP)
Scientific Process Intelligence Engine (SPI)
Authorship Processes Intelligence Engine (APIE)
Design & Development Processes Intelligence Engine (DDPIE)

Four staged pipelines: each stage is one structured prompt through the in-house gateway, and each
stage event says what served it (the owned model, the deterministic structured floor, or an opt-in
external accelerant). BDP/SPI/APIE/DDPIE do NOT run the cognitive lenses or MJM; the Synthesis Nexus
and /solve do (one gateway call for the six lenses, one for MJM). W479 (FU-121) — the old header
claimed nine engines, MJM and GaaS for all four; there are six lenses, and none of the four ran them.

BDP — Business Development Process (8 stages):
  market analysis → value proposition → go-to-market → revenue model → risk

SPI — Scientific Process Intelligence (8 stages):
  hypothesis → literature → methodology → experiment → analysis → publication

APIE — Authorship Processes Intelligence (9 stages):
  source discovery → argument architecture → outline → draft → evidence weaving →
  peer review simulation → revision intelligence → integrity audit → publication readiness

DDPIE — Design & Development Processes Intelligence (9 stages):
  requirements → architecture → domain modelling → API contract → security →
  implementation blueprint → test strategy → devops pipeline → technical review

  POST /api/v1/intelligence/bdp         — run BDP engine
  POST /api/v1/intelligence/spi         — run SPI engine
  POST /api/v1/intelligence/authorship  — run APIE engine
  POST /api/v1/intelligence/design-dev  — run DDPIE engine
  POST /api/v1/intelligence/solve       — general problem-solving with cognitive stack
  GET  /api/v1/intelligence/status      — engine status and capabilities
"""
from __future__ import annotations

import json
import re
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from agentic_core.interop.agui.adapter import respond as agui_respond   # W3313 (G21): the one adapter call
from agentic_core.auth.core import get_current_user   # W3313 (G21): whose run log
from agentic_core.api._ai_provenance import (reply_evidence as _reply_evidence,      # W709
                                             no_reply_evidence as _no_reply_evidence)
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from agentic_core.ai.figures_rule import SAID_TO_THE_MODEL as _FIGURES   # G155 (FU-3443): no invented figure
from agentic_core.ai.gateway import gateway
from agentic_core.ai.forecast_rule import NO_FIGURES     # G165 (FU-3443)

router = APIRouter(prefix="/api/v1/intelligence", tags=["intelligence-engines"])


# ── BDP Engine stages ─────────────────────────────────────────────────────────

#  Wave 4 batch E landing (W3470; FU-3212) - the Owner's ruling of 22 Nov excludes investor material: no stage, prompt
#  or heading of the bdp engine asks for an investor's document, a raise, a use of funds or a figure "if funded"
_BDP_STAGES = [
    ("market_analysis",    "Market Analysis",          "Analyse the target market, its segments and the competitive landscape"),
    ("value_proposition",  "Value Proposition",        "Define the unique value proposition and differentiation"),
    ("customer_discovery", "Customer Discovery",       "Identify ideal customer profiles and their jobs-to-be-done"),
    ("business_model",     "Business Model Design",    "Design how the business earns, prices and spends, from the figures you state"),
    ("go_to_market",       "Go-to-Market Strategy",    "Build acquisition, distribution, and sales strategy"),
    ("financial_model",    "Financial Modelling",      "List the assumptions you must fill in: revenue, costs, cash and when costs are covered"),
    ("risk_assessment",    "Risk & Resilience",        "Identify and mitigate key business risks"),
    ("executive_summary",  "Executive Summary",        "Synthesise into a complete executive summary"),
]

_BDP_PROMPTS = {
    "market_analysis": (
        "You are the CMO and Chief Strategy Officer of Workstation IDBO. "
        "Deliver a rigorous, complete market analysis:\n\n"
        "Challenge: {challenge}\nDomain: {domain}\nContext: {context}\n\n"
        "## Who Buys And How To Count Them (the published sources a person can look up; no figure)\n"
        "## Market Segmentation (3-5 distinct segments ranked by opportunity)\n"
        "## Competitive Landscape (top 5 competitors: strengths and weaknesses)\n"
        "## Market Trends & Tailwinds (3-5 structural forces favouring this opportunity)\n"
        "## Market Timing (why now — what has changed in the last 2 years)\n"
        "## Barriers to Entry (what protects a well-positioned entrant)\n"
        "## Win Strategy (the 1 asymmetric advantage that makes this winnable)\n"
    ),
    "value_proposition": (
        "You are the Chief Product Officer of Workstation IDBO. "
        "Define a breakthrough value proposition:\n\n"
        "Challenge: {challenge}\nDomain: {domain}\nContext: {context}\n\n"
        "## Core Problem (the painful, expensive, urgent problem being solved)\n"
        "## Unique Solution (what is built and exactly how it solves the problem)\n"
        "## Key Differentiators (3 reasons this is genuinely better than alternatives)\n"
        "## Customer Value by Segment (specific value for each of the 3 key segments)\n"
        "## Proof Points (evidence the solution works — early data, analogies, case studies)\n"
        "## Value Proposition Statement (one sentence: For [who] who [need], [product] is [category] that [benefit]. Unlike [alternative], [product] [key differentiator].)\n"
        "## Jobs-to-be-Done Map (functional, emotional, social jobs this product fulfils)\n"
    ),
    "customer_discovery": (
        "You are the CMO leading customer discovery. Map the customer landscape:\n\n"
        "Challenge: {challenge}\nDomain: {domain}\nContext: {context}\n\n"
        "## Ideal Customer Profile (ICP) — firmographics, psychographics, technographics\n"
        "## Primary Persona (full profile: name, role, goals, frustrations, day-in-life)\n"
        "## Secondary Persona (second most important buyer/user)\n"
        "## Jobs-to-be-Done (functional job, emotional job, social job with specific examples)\n"
        "## Pain Points Hierarchy (ranked by severity and frequency — top 6 pains)\n"
        "## Buyer Journey Map (Awareness → Consideration → Decision → Onboarding → Expansion)\n"
        "## Willingness-to-Pay Questions (what to ask buyers about price, budget cycles and how they decide)\n"
        "## Early Adopter Profile (the precise segment to target in month 1-3)\n"
    ),
    "business_model": (
        "You are the CFO designing the complete business model:\n\n"
        "Challenge: {challenge}\nDomain: {domain}\nContext: {context}\n\n"
        "## Revenue Streams (each way the business earns)\n"
        "## Pricing Strategy (pricing model, tiers, anchoring, freemium/trial logic)\n"
        "## Cost And Income Per Customer (the formula for each, and the figures the person must fill in)\n"
        "## Cost Structure (fixed costs, variable costs, COGS, key cost drivers)\n"
        "## Key Partnerships (3-5 critical partners — what each unlocks)\n"
        "## Key Resources (AI, data, IP, talent — what is essential to deliver value)\n"
        "## Assumptions To Fill In (customers, prices and costs: each the person's stated figure or \"not stated\")\n"
        "## When Costs Are Covered (the formula, worked only on figures the person stated)\n"
    ),
    "go_to_market": (
        "You are the CMO designing the go-to-market strategy:\n\n"
        "Challenge: {challenge}\nDomain: {domain}\nContext: {context}\n\n"
        "## GTM Motion (PLG / SLG / Channel-led / Hybrid — justify for this market)\n"
        "## Beachhead Market (the one segment to win first and why)\n"
        "## Launch Sequence (pre-launch → launch → post-launch — week-by-week for 12 weeks)\n"
        "## Acquisition Channels (ranked by fit, with why)\n"
        "## First 100 Customers Plan (exactly how to acquire the first 100 paying customers)\n"
        "## Content & Thought Leadership Strategy (owned media, SEO, community)\n"
        "## Partnerships & Distribution Leverage (channel partners, integrations, co-selling)\n"
        "## 90-Day Measures (what to measure, and the targets the person must set)\n"
    ),
    "financial_model": (
        "You are the CFO listing what a financial plan needs from the person:\n\n"
        "Challenge: {challenge}\nDomain: {domain}\nContext: {context}\n\n"
        "## Revenue Model Architecture (how revenue scales with customers and usage)\n"
        "## Year 1 Inputs (customers, prices and churn by month: each the person's stated figure or \"not stated\")\n"
        "## Later Years (what would have to be true, in words; no figure)\n"
        "## Cost Breakdown (headcount, infrastructure, sales & marketing, G&A — phased)\n"
        "## Monthly Spending (what each phase spends on; the person's stated figure or \"not stated\")\n"
        "## When Costs Are Covered (the formula, worked only on figures the person stated)\n"
        "## Cash Needs (what each step spends on, and the figures the person must fill in)\n"
        "## Key Assumptions & Sensitivities (top 5 assumptions, and what changes if each is wrong)\n"
    ),
    "risk_assessment": (
        "You are the CLO and COO conducting risk assessment:\n\n"
        "Challenge: {challenge}\nDomain: {domain}\nContext: {context}\n\n"
        "## Top 5 Business Risks (probability × impact matrix with specific mitigations)\n"
        "## Regulatory & Compliance Risks (jurisdiction-specific legal exposure)\n"
        "## Technical & Product Risks (build risk, integration risk, scalability risk)\n"
        "## Market & Competitive Risks (demand risk, competitive response, timing risk)\n"
        "## Team & Execution Risks (key person dependency, capability gaps, culture)\n"
        "## Contingency Plans (trigger conditions and response for each top risk)\n"
        "## Risk Summary (high, medium or low per dimension, and why)\n"
        "## Risk Mitigation Roadmap (priority order and timeline for risk reduction)\n"
    ),
    "executive_summary": (
        "You are the AI CEO synthesising a complete executive summary.\n\n"
        "Challenge: {challenge}\nDomain: {domain}\n"
        "Full analysis: {context}\n\n"
        "## The Opportunity (the problem, why it matters, why now)\n"
        "## The Solution (what it is, how it works, why it's 10x better)\n"
        "## Market (target segment, market timing)\n"
        "## Business Model (how it earns and what it spends on)\n"
        "## Evidence So Far (only what the person stated; else \"not stated\")\n"
        "## Competitive Advantage (the moat — what makes this defensible)\n"
        "## Team (key people, relevant experience, unfair advantages)\n"
        "## Next Steps (the milestones and what each needs)\n"
        "## 12-Month Vision (where this is in 12 months, in words)\n"
    ),
}

_BDP_PROMPTS = {k: v + "\n" + _FIGURES + "\n" for k, v in _BDP_PROMPTS.items()}   # G155 (FU-3443)

# ── SPI Engine stages ─────────────────────────────────────────────────────────

_SPI_STAGES = [
    ("problem_formulation",  "Problem Formulation",     "Precisely define the scientific question and scope"),
    ("literature_synthesis", "Literature Synthesis",    "Synthesise existing knowledge and identify gaps"),
    ("hypothesis_generation","Hypothesis Generation",   "Generate testable hypotheses with null/alternative forms"),
    ("methodology_design",   "Methodology Design",      "Design the optimal research methodology and study design"),
    ("data_strategy",        "Data Strategy",           "Define data collection, quality, and analysis approach"),
    ("validation_plan",      "Validation Plan",         "Design validation, replication, and peer review strategy"),
    ("impact_assessment",    "Impact Assessment",       "Assess scientific, clinical, and societal impact"),
    ("dissemination_plan",   "Dissemination Plan",      "Plan publication, presentation, and knowledge transfer"),
]

_SPI_PROMPTS = {
    "problem_formulation": (
        "Formulate the research problem:\n\n"
        "Research Question: {challenge}\nDomain: {domain}\nContext: {context}\n\n"
        "## Refined Research Question (PICO/SPIDER/FINER format — precise, answerable, novel)\n"
        "## Conceptual Framework (theoretical lens / disciplinary paradigm)\n"
        "## Key Variables & Operational Definitions (independent, dependent, confounding)\n"
        "## Scope & Boundaries (what is in vs out of scope — temporal, geographic, population)\n"
        "## Scientific Significance (why this question matters — contribution to the field)\n"
        "## Practical Significance (real-world applications if answered)\n"
        "## Research Feasibility Assessment (time, resource, ethical feasibility — 1-10 each)\n"
        "## Ontological & Epistemological Stance (positivist/interpretivist/pragmatist — justify)\n"
    ),
    "literature_synthesis": (
        "Conduct a systematic literature synthesis:\n\n"
        "Research Question: {challenge}\nDomain: {domain}\nContext: {context}\n\n"
        "## Foundational Theories & Frameworks (seminal theoretical works underpinning this field)\n"
        "## Key Established Findings (what the evidence robustly shows — with effect sizes where relevant)\n"
        "## Leading Methodological Approaches (dominant research designs in this area)\n"
        "## Current Evidence Gaps (what is genuinely unknown or under-researched)\n"
        "## Contradictions & Contested Areas (where evidence conflicts and why)\n"
        "## Influential Scholars & Schools of Thought (who shapes this field and how)\n"
        "## Emerging Research Directions (what is being published now — frontier topics)\n"
        "## Synthesis Map (how existing evidence clusters and what it collectively suggests)\n"
    ),
    "hypothesis_generation": (
        "Generate rigorous hypotheses:\n\n"
        "Research Question: {challenge}\nDomain: {domain}\nContext: {context}\n\n"
        "## Null Hypothesis H0 (precise, testable, falsifiable)\n"
        "## Alternative Hypothesis H1 (its direction, with rationale)\n"
        "## Secondary Hypotheses (2-3 subsidiary hypotheses to test)\n"
        "## Mechanistic Model (proposed causal mechanism linking variables)\n"
        "## Effect Size (the smallest that would matter, and which earlier study to take it from)\n"
        "## Key Assumptions (5 assumptions that must hold for the hypotheses to be valid)\n"
        "## Feasibility Assessment (technical, ethical, resource feasibility — 1-10 each)\n"
        "## Hypothesis Prioritisation (which to test first and why)\n"
    ),
    "methodology_design": (
        "Design the research methodology:\n\n"
        "Research Question: {challenge}\nDomain: {domain}\nContext: {context}\n\n"
        "## Study Design Selection (RCT/cohort/case-control/systematic review/mixed-methods — justify)\n"
        "## Sample Design (population, sampling strategy, sample size calculation with power analysis)\n"
        "## Inclusion & Exclusion Criteria (precise eligibility with rationale)\n"
        "## Intervention / Exposure Design (what happens to participants — protocol detail)\n"
        "## Control Conditions & Blinding (control group design, blinding strategy)\n"
        "## Data Collection Protocol (instruments, procedures, timing, quality checks)\n"
        "## Timeline & Phases (Gantt-style: phase 1-4 with milestones and deliverables)\n"
        "## Ethical Considerations (consent, data protection, risk minimisation, IRB requirements)\n"
        "## Limitations & Mitigation (design limitations and how to address them)\n"
    ),
    "data_strategy": (
        "Define the data and analysis strategy:\n\n"
        "Research Question: {challenge}\nDomain: {domain}\nContext: {context}\n\n"
        "## Primary Data Sources (where data comes from — with quality and availability assessment)\n"
        "## Secondary Data Sources (existing datasets to leverage)\n"
        "## Measurement Instruments (validated scales, sensors, tools — psychometric properties)\n"
        "## Primary Statistical Analysis Plan (main analysis approach with software)\n"
        "## Secondary Analyses (subgroup analyses, sensitivity analyses, exploratory analyses)\n"
        "## Data Quality Framework (missing data strategy, outlier handling, cleaning protocol)\n"
        "## Bias Mitigation Strategy (selection bias, information bias, confounding — controls)\n"
        "## Data Governance Plan (storage, access control, retention, GDPR compliance)\n"
        "## Reporting Standards (CONSORT/STROBE/PRISMA/etc. — applicable checklist)\n"
    ),
    "validation_plan": (
        "Assess research quality and reproducibility:\n\n"
        "Research Question: {challenge}\nDomain: {domain}\nContext: {context}\n\n"
        "## Internal Validity Assessment (threats: selection, attrition, maturation, instrumentation)\n"
        "## External Validity & Generalisability (population, ecological, temporal validity)\n"
        "## Construct Validity (are instruments measuring what we claim — convergent/discriminant)\n"
        "## Statistical Conclusion Validity (power, multiple comparisons, effect size reporting)\n"
        "## Replication Strategy (pre-registration, open data, materials — reproducibility plan)\n"
        "## Pre-Registration Plan (OSF/ClinicalTrials.gov — what to pre-register and when)\n"
        "## Peer Review Pathway (target reviewers, open vs closed review preference)\n"
        "## Adversarial Collaboration (who might challenge findings and how to pre-empt)\n"
        "## Quality Score (1-10 across all validity dimensions with improvement actions)\n"
    ),
    "impact_assessment": (
        "Assess the research significance:\n\n"
        "Research Question: {challenge}\nDomain: {domain}\nContext: {context}\n\n"
        "## Scientific Contribution (how this advances theory and methodology in the field)\n"
        "## Clinical / Practical Application (direct applications if findings are positive)\n"
        "## Policy Implications (how findings could influence policy — with specific policy levers)\n"
        "## Societal Impact (broader social, economic, cultural implications)\n"
        "## Commercial Potential (IP, spin-out, licensing, industry partnership opportunities)\n"
        "## Ethical Impact (potential harms, dual-use concerns, equity implications)\n"
        "## Impact Timeline (when impacts materialise: 1 year / 5 years / 10 years)\n"
        "## Impact Metrics (Research Excellence Framework / Altmetrics)\n"
        "## Impact Maximisation Actions (3 high-leverage activities to amplify research impact)\n"
        + NO_FIGURES
    ),
    "dissemination_plan": (
        "Plan the research communication and knowledge translation:\n\n"
        "Research Question: {challenge}\nDomain: {domain}\nContext: {context}\n\n"
        "## Primary Publication Target (journal/venue: impact factor, audience, fit, timeline)\n"
        "## Secondary Outlets (3 additional venues for different audiences)\n"
        "## Conference Presentation Strategy (which conferences, abstract deadlines, format)\n"
        "## Open Access Strategy (gold/green/diamond OA — repository, preprint server, licence)\n"
        "## Data Sharing Plan (which data to share, where, with what restrictions)\n"
        "## Non-Academic Dissemination (policy briefs, media, public engagement, social media)\n"
        "## Knowledge Translation to Practice (how findings reach practitioners and services)\n"
        "## Publication Timeline (pre-print → submission → revision → acceptance — month-by-month)\n"
        "## Impact Tracking Plan (how to monitor citations, policy uptake, media coverage)\n"
    ),
}


# ── AI-powered cognitive + MJM helpers ───────────────────────────────────────

# §7 — the cognitive engines as a reconfigurable catalogue: users can select WHICH engines run.
#  W1731 (FU-1950, P3.32) - THE LENS NAMES STAY OUT OF THE TEXT A PERSON READS. Each lens heads the cascade's prompt,
#  and the floor composes its sections from the prompt's headings, so "## INKASHAF (Pattern Discovery & Revelation)"
#  went into the answer itself: a copy, a download or another page kept the name, which the shared renderer only
#  glossed on screen (plainWords.ts, W1257). The heading is now the plain gloss W1257 shows (LENS_GLOSS); the lens's
#  own name is kept where technical details are shown: the catalogue (GET /cognitive-engines) and the selection ids.
#  A served model's words are never edited: only the prompt's headings changed.
_LENS_HEADING = {
    "inkashaf": "Discovery: patterns and connections",
    "samajh": "Understanding: what the problem really is",
    "soch": "Reflection: other ways to see it",
    "aqal": "Reasoning: a logical plan",
    "hoshiyari": "Awareness: risks and blind spots",
    "iman": "Values: what is right to do",
}
_COGNITIVE_LENSES = [
    ("inkashaf",  "INKASHAF (Pattern Discovery & Revelation)",
     "What hidden patterns, structures, and non-obvious connections does this reveal? What is the deep nature of this challenge?"),
    ("samajh",    "SAMAJH (Deep Comprehension & Contextual Understanding)",
     "What is the true meaning, context, and full implication of this problem? What are we really dealing with beneath the surface?"),
    ("soch",      "SOCH (Reflective Thinking & Hypothesis Generation)",
     "What hypotheses, alternative framings, and creative interpretations emerge? What are we not yet considering?"),
    ("aqal",      "AQAL (Logical Reasoning & Strategic Planning)",
     "What is the optimal logical structure for addressing this? What reasoning path leads to the most rigorous outcome?"),
    ("hoshiyari", "HOSHIYARI (Anomaly Detection & Risk Intelligence)",
     "What risks, blind spots, biases, and failure modes must we guard against? What could go wrong that we are not seeing?"),
    ("iman",      "IMAN (Values Alignment & Ethical Conviction)",
     "Does this align with ethical principles, mission, and human flourishing? What values must guide the approach?"),
]


async def _staged_query(prompt: str, agent: str, label: str, said: str | None = None) -> tuple[str, dict]:
    """W479 (FU-121) — ONE gateway call for one pipeline stage, returning (text, provenance).

    Every stage of every engine here goes through this, so every stage event can say what served it:
    provenance = {served_by, is_external, failed}. `served_by == 'native'` is the deterministic
    structured floor (a scaffold composed from the request — not model analysis). augment=False: the
    stage output ships to the user, and cross-request recall injected another request's data into it
    (W477 found a beekeeping journey's text in an unrelated authorship run). A failed call is marked
    failed=True with served_by None — never a green stage.

    (W479 refutation) The gateway does not always raise when it fails: it RETURNS its own fallbacks
    ('[native engine unavailable]', '[POLICY VIOLATION] …') as output. Those, and an empty reply, are
    failures too — never a stage that 'ran', and never fed forward."""
    try:
        #  W640 - `said` is the person's own words for this engine run; every caller names them
        #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): an engine stage's prompt, with the domain it names and the stages before it
        from agentic_core.ai import data_class as _dc1754
        with _dc1754.by_rule(["general"], prompt, said):
            meta = await gateway.query_meta(prompt, agent=agent, augment=False, user_text=(said or None))
    except Exception as e:
        return f"[{label} did not run — {e}]", {**_no_reply_evidence(), "served_by": None, "is_external": False, "failed": True}
    out = meta.get("output") or ""
    if not out.strip() or out.lstrip().startswith(_GATEWAY_FAILURES):
        why = out.strip() or "the gateway returned nothing"
        return f"[{label} did not run — {why}]", {**_no_reply_evidence(), "served_by": None, "is_external": False, "failed": True}
    #  W734 - a stage the floor REFUSED (a request for a religious ruling) is the platform's rule answering:
    #  reply_evidence reads the server and states no level for it, rather than the reply level
    return out, {**_reply_evidence(meta.get("served_by")), "served_by": meta.get("served_by") or "native",
                 "is_external": bool(meta.get("is_external")), "failed": False}


_GATEWAY_FAILURES = ("[native engine unavailable]", "[POLICY VIOLATION]")
_FAILED_TEXT = re.compile(r"^\[[^\]\n]{1,80} did not run — ")   # the text _staged_query returns for a failed call


def _usable(text: str, prov: dict) -> str:
    """(W479 refutation) A failed call's text is never input to another prompt: '' in its place."""
    return "" if (not prov or prov.get("failed")) else text


def _status(provs: list[dict]) -> str:
    """complete (every call ran) · partial (some did not) · failed (none ran)."""
    bad = sum(1 for p in provs if p.get("failed"))
    return "complete" if bad == 0 else ("failed" if bad == len(provs) else "partial")


def _is_floor(prov: dict) -> bool:
    return bool(prov) and not prov.get("failed") and prov.get("served_by") == "native"


def _provenance_summary(provs: list[dict]) -> dict:
    """What served a run's calls: {served_by: {name: count}, floor_calls, failed_calls, model_calls, any_external,
    external_models} — external is recorded PER model (a mixed run is not all-external)."""
    counts: dict = {}
    external: set = set()
    for p in provs:
        if p.get("failed"):
            continue
        k = p.get("served_by") or "native"
        counts[k] = counts.get(k, 0) + 1
        if p.get("is_external"):
            external.add(k)
    failed = sum(1 for p in provs if p.get("failed"))
    floor = counts.get("native", 0)
    return {**_reply_evidence(counts), "served_by": counts, "calls": len(provs), "floor_calls": floor, "failed_calls": failed,
            "model_calls": len(provs) - failed - floor,
            "any_external": bool(external), "external_models": sorted(external)}


def _stage_data(i: int, total: int, prov: dict) -> dict:
    """The data every stage RESULT event carries: its position (the pages key cards by stage_num, never by
    arrival order) and what served it."""
    return {"stage_num": i + 1, "total": total, **prov}


def _run_summary_data(total: int, provs: list[dict]) -> dict:
    s = _provenance_summary(provs)
    return {"stages_total": total, "stages_completed": s["calls"] - s["failed_calls"], **s}


def _run_summary_text(total: int, provs: list[dict]) -> str:
    """The completion line states what happened — never 'complete' over stages that failed or were floor
    scaffolds."""
    s = _provenance_summary(provs)
    ran = s["calls"] - s["failed_calls"]
    parts = [f"{ran} of {total} stages ran."]
    if s["model_calls"]:
        ext = set(s["external_models"])
        models = ", ".join(f"{k} {n}" + (" external, opt-in" if k in ext else " in-house")
                           for k, n in s["served_by"].items() if k != "native")
        parts.append(f"{s['model_calls']} served by a model ({models}).")
    if s["floor_calls"]:
        parts.append(f"{s['floor_calls']} composed by the structured floor: scaffolds built from your request, "
                     "not model analysis.")
    if s["failed_calls"]:
        parts.append(f"{s['failed_calls']} did not run.")
    return " ".join(parts)


def _selected_lenses(engines: list | None) -> list:
    wanted = {str(e).lower() for e in (engines or [])}
    return [e for e in _COGNITIVE_LENSES if (not wanted or e[0] in wanted)] or _COGNITIVE_LENSES


async def _ai_cognitive_prime_meta(problem: str, domain: str, engines: list | None = None) -> tuple[str, dict]:
    """The cognitive lenses (Inkashaf→Samajh→Soch→Aqal→Hoshiyari→Iman) as ONE gateway call whose prompt
    is headed by each selected lens. §7 user design control: `engines` (subset of the lens ids) selects
    WHICH lenses head the prompt; empty = all six. Returns (text, provenance) — W479: it is one call,
    not six engines, and the caller must be able to say so and say what served it."""
    sel = _selected_lenses(engines)
    lenses = "".join(f"## {_LENS_HEADING[_id]}\n{q}\n\n" for _id, _name, q in sel)     # W1731 - the plain gloss
    prompt = (
        f"You are the Cognitive Architecture — {len(sel)} specialised intelligence systems operating in "
        "biological cascade sequence. Analyse the following through each lens:\n\n"
        f"Problem: {problem}\nDomain: {domain}\n\n"
        f"{lenses}"
        "For each engine, provide 3-4 sharp, specific insights. Be concrete and analytical."
    )
    return await _staged_query(prompt, "cognitive_cascade_ai", "Cognitive lenses", said=problem)


async def _ai_cognitive_prime(problem: str, domain: str, engines: list | None = None) -> str:
    """Text-only form of `_ai_cognitive_prime_meta` (the /mjm, /solve and Genesis callers)."""
    return (await _ai_cognitive_prime_meta(problem, domain, engines))[0]


async def _ai_mjm_lifecycle(problem: str, domain: str, cognitive_context: str) -> str:
    """Text-only form of `_ai_mjm_lifecycle_meta`."""
    return (await _ai_mjm_lifecycle_meta(problem, domain, cognitive_context))[0]


async def _ai_mjm_lifecycle_meta(problem: str, domain: str, cognitive_context: str) -> tuple[str, dict]:
    """
    MJM Orchestrator (Mushahida-Jaiza-Muaina) as ONE gateway call, returning (text, provenance).
    Takes the cognitive cascade output as input for deeper meta-assessment.
    (W479 refutation) A failed lens call's text is never judged: the text-only callers (Genesis) pass
    what `_ai_cognitive_prime` returned, so its failure marker is recognised here too.
    """
    if _FAILED_TEXT.match(cognitive_context or ""):
        cognitive_context = ""
    cognitive_context = cognitive_context or "(none: no cognitive analysis was available for this run)"
    prompt = (
        "You are the MJM Orchestrator — the meta-judgement system operating above the cognitive engines. "
        "Process this through the three phases of Mushahida-Jaiza-Muaina:\n\n"
        f"Problem: {problem}\nDomain: {domain}\n"
        f"Cognitive Intelligence Input:\n{cognitive_context[:1200]}\n\n"
        "## MUSHAHIDA (Witnessed Observation — الملاحظة)\n"
        "After witnessing the full cognitive analysis: what is the true nature and essence of this challenge? "
        "What observation, when made clearly, changes how we must approach this?\n\n"
        "## JAIZA (Deep Assessment — التقييم)\n"
        "Having comprehensively assessed all dimensions: what is your authoritative evaluation? "
        "What is the definitive judgement on priority, feasibility, and strategic direction?\n\n"
        "## MUAINA (Verified Action — التحقق)\n"
        "Having observed and assessed: what are the 3-5 verified, confident action directives? "
        "State each with the confidence level (%), the evidence basis, and the first concrete step.\n\n"
        "## MJM SYNTHESIS\n"
        "In 2-3 sentences: the single most important insight from this full MJM lifecycle, "
        "and the overarching direction it prescribes."
    )
    return await _staged_query(prompt, "mjm_orchestrator_ai", "MJM assessment", said=problem)


async def _run_intelligence_stream(
    challenge: str,
    domain: str,
    stages: list,
    prompts: dict,
    engine_name: str,
    cognitive_context: str = "",
    mjm_context: str = "",
    rigor: str = "standard",
    focus: str = "",
):
    """Generic SSE stream for BDP/SPI engines with optional cognitive + MJM context injection.
    §7 user design control: `rigor` (standard|rigorous|exhaustive) and `focus` (lens) genuinely steer the
    analysis — woven into every stage's directives, honored at run time (not decorative)."""
    context_accumulator = ""

    def _ev(stage: str, label: str, content: str, data: dict | None = None) -> str:
        payload: dict = {"stage": stage, "label": label, "content": content}
        if data:
            payload["data"] = data
        return f"data: {json.dumps(payload)}\n\n"

    yield _ev("init", f"{engine_name} Initiated", f"Processing: {challenge[:120]}")

    # W479 (FU-121) — a cognitive_prime event is emitted ONLY when a caller supplied cognitive context.
    # It used to run a stub cascade whose result was discarded and then announce the literal
    # that the cognitive engines were primed, on every run — nothing had been primed.
    if cognitive_context:
        yield _ev("cognitive_prime", "Cognitive context supplied", cognitive_context)

    # §7 reconfiguration — rigor + focus genuinely steer every stage (woven into the shared directives).
    _RIGOR = {
        "standard": "",
        "rigorous": "Apply RIGOROUS analytical depth: justify each claim with evidence/reasoning and weigh counter-arguments.",
        "exhaustive": "Apply EXHAUSTIVE depth: be comprehensive — justify every claim with evidence, weigh "
                      "alternatives and counter-arguments, and surface edge cases and second-order effects.",
    }
    directives = ""
    _rd = _RIGOR.get((rigor or "standard").lower(), "")
    if _rd:
        directives += f"\n\nANALYSIS DIRECTIVE ({rigor}): {_rd}"
    if focus and focus.strip():
        directives += f"\n\nFOCUS LENS: weight the analysis toward — {focus.strip()}"
    yield _ev("config", "Reconfiguration", f"rigor={rigor or 'standard'}" + (f" · focus: {focus.strip()}" if focus and focus.strip() else ""))

    enrichment = directives
    if cognitive_context:
        enrichment += f"\n\nCOGNITIVE INTELLIGENCE:\n{cognitive_context[:600]}"
    if mjm_context:
        enrichment += f"\n\nMJM ASSESSMENT:\n{mjm_context[:400]}"

    provs: list[dict] = []
    for i, (stage_key, stage_label, stage_desc) in enumerate(stages):
        # W576 (FU-369) — THE TEMPLATE CHECK MOVED ABOVE THE START EVENT. A stage with no prompt
        # template used to yield its `_start` and then `continue`, emitting no result, no failure
        # and no reason: a reader watching the stream saw a stage BEGIN and silently never finish,
        # which is indistinguishable from a stream that was cut off. The completion line counted it
        # only inside "N of M stages ran", never naming which did not or why.
        #
        # A stage that cannot run is now never ANNOUNCED as started, and it is announced as skipped
        # with its reason — so every stage this stream opens, it also closes. Not live today: all
        # four engines declare every template they need, which is why the gap was latent and silent.
        prompt_template = prompts.get(stage_key, "")
        if not prompt_template:
            yield _ev(f"{stage_key}_skipped", stage_label,
                      f"skipped: no prompt template is declared for the stage '{stage_key}' on this "
                      f"engine, so it could not run. This is a missing template, not a failed call "
                      f"and not an empty result.")
            continue

        yield _ev(f"{stage_key}_start", stage_label, stage_desc)

        prompt = prompt_template.format(
            challenge=challenge,
            domain=domain,
            context=(context_accumulator[-600:] if context_accumulator else "") + enrichment,
        )

        result, prov = await _staged_query(prompt, f"{engine_name}_{stage_key}", stage_label, said=challenge)
        provs.append(prov)
        if not prov["failed"]:
            context_accumulator += f"\n\n## {stage_label}\n{result[:600]}"
        yield _ev(stage_key, stage_label, result, _stage_data(i, len(stages), prov))

    yield _ev("complete", f"{engine_name} finished", _run_summary_text(len(stages), provs),
              {"engine": engine_name, **_run_summary_data(len(stages), provs)})


def _help_first3610(*pairs) -> None:
    """G190 review 2 (FU-3610) - a run of many stages stops here: every stage said the help over again, some for half a
    minute. The refusal is the help itself, before anything runs (agentic_core/help_first.py)."""
    from agentic_core import help_first
    help_first.refuse(*pairs)


class IntelligenceRequest(BaseModel):
    challenge: str
    domain: str = "enterprise"
    # §7 user design control — genuinely reconfigure the engine's behaviour (honored at run time):
    rigor: str = "standard"   # standard | rigorous | exhaustive — analytical depth/evidence demand
    focus: str = ""           # optional lens the analysis is weighted toward


class MJMRequest(BaseModel):
    problem: str
    domain: str = "general"
    cognitive_context: str = ""     # judge over context you supply…
    prime: bool = True              # …or auto-run a cognitive prime first when none given
    engines: list[str] = []         # which cognitive engines prime the judgement (empty = all)


@router.post("/mjm")
async def mjm_assess(req: MJMRequest):
    """§7 MJM Orchestrator (Mushahida → Jaiza → Muaina) — the meta-judgement system that operates ABOVE the
    cognitive engines: witnessed observation → deep assessment → verified action. Exposed standalone +
    reusable: judges a problem over context you supply, or (default) over its own cognitive prime — so it can
    be composed/rerun like the other §7 engines, not only reached inside /solve."""
    _help_first3610(("the problem", req.problem), ("the context", req.cognitive_context))
    if not req.problem.strip():
        raise HTTPException(status_code=400, detail="Provide a problem to judge.")
    ctx = req.cognitive_context.strip()
    primed = prime_failed = False
    provs: list[dict] = []
    if not ctx and req.prime:
        text, _p = await _ai_cognitive_prime_meta(req.problem, req.domain, req.engines)
        provs.append(_p)
        primed, prime_failed = not _p["failed"], bool(_p["failed"])
        ctx = _usable(text, _p)          # a failed prime is never judged as if it were context
    assessment, _p = await _ai_mjm_lifecycle_meta(req.problem, req.domain, ctx)
    provs.append(_p)
    return {"problem": req.problem, "domain": req.domain,
            "phases": ["Mushahida (witnessed observation)", "Jaiza (deep assessment)", "Muaina (verified action)"],
            "cognitive_primed": primed, "prime_failed": prime_failed, "assessment": assessment,
            # W479 — complete · partial · failed, from what ran; what served each call is stated
            "status": _status(provs),
            "provenance": _provenance_summary(provs)}


class SolveRequest(BaseModel):
    problem: str
    domain: str = "general"
    context: str = ""
    engines: list[str] = []   # §7 — select which cognitive engines run (empty = all six)


@router.get("/cognitive-engines")
async def cognitive_engines_catalogue():
    """§7 — the reconfigurable cognitive-engine catalogue: the lenses users can select for the cascade."""
    return {"engines": [{"id": e[0], "name": e[1], "plain": _LENS_HEADING[e[0]]} for e in _COGNITIVE_LENSES],
            "note": "Select any subset for /solve (or the cascade); empty = all run."}


@router.post("/bdp")
async def business_development_process(req: IntelligenceRequest, request: Request = None, user: dict | None = Depends(get_current_user)):
    """
    Business Development Process Intelligence Engine.
    Full structured BD analysis via agent cascade, streamed as SSE.
    """
    _help_first3610(("the challenge", req.challenge), ("the focus", req.focus))
    return agui_respond(request, _run_intelligence_stream(req.challenge, req.domain, _BDP_STAGES, _BDP_PROMPTS, "BDP",
                                                          rigor=req.rigor, focus=req.focus),
                        route="/api/v1/intelligence/bdp", user=user)


@router.post("/spi")
async def scientific_process_intelligence(req: IntelligenceRequest, request: Request = None, user: dict | None = Depends(get_current_user)):
    """
    Scientific Process Intelligence Engine.
    Full structured research pipeline, streamed as SSE.
    """
    _help_first3610(("the challenge", req.challenge), ("the focus", req.focus))
    return agui_respond(request, _run_intelligence_stream(req.challenge, req.domain, _SPI_STAGES, _SPI_PROMPTS, "SPI",
                                                          rigor=req.rigor, focus=req.focus),
                        route="/api/v1/intelligence/spi", user=user)


@router.post("/solve")
async def solve_with_cognitive_stack(req: SolveRequest):
    """
    Full cognitive stack synthesis. Now returns AI-powered Cognitive cascade + MJM +
    final synthesis — all three layers user-visible with structured sections.
    """
    _help_first3610(("the problem", req.problem), ("the context", req.context))
    cognitive_analysis, _p_cog = await _ai_cognitive_prime_meta(req.problem, req.domain, req.engines)
    mjm_assessment, _p_mjm = await _ai_mjm_lifecycle_meta(req.problem, req.domain,
                                                          _usable(cognitive_analysis, _p_cog))
    _cog_in = _usable(cognitive_analysis, _p_cog) or "(none: the lens call did not run)"
    _mjm_in = _usable(mjm_assessment, _p_mjm) or "(none: the MJM call did not run)"

    synthesis_prompt = (
        "You are the IDBO Synthesis Engine integrating all intelligence layers.\n\n"
        f"Problem: {req.problem}\nDomain: {req.domain}\n"
        + (f"User context: {req.context}\n" if req.context else "")
        + f"\nCognitive lens analysis:\n{_cog_in[:1200]}\n"
        f"\nMJM Assessment (Mushahida-Jaiza-Muaina):\n{_mjm_in[:800]}\n\n"
        "Deliver an integrated synthesis:\n"
        "## Core Insight (the single most important truth revealed by the analysis)\n"
        "## Root Cause Analysis (what is really happening beneath the surface)\n"
        "## Recommended Approach (the optimal path forward — specific, actionable)\n"
        "## Priority Action Steps (5 concrete actions in priority order)\n"
        "## Success Criteria (how we know it worked — measurable outcomes)\n"
        "## Risks & Mitigations (top 3 risks with specific countermeasures)\n"
        "## Synergistic Opportunities (what cross-domain or cross-engine insights open up)"
    )
    synthesis, _p_syn = await _staged_query(synthesis_prompt, "cognitive_solve", "Synthesis", said=req.problem)

    # (W479 refutation) engines_used lists only what RAN: the selected lenses if the lens call ran, MJM if
    # its call ran, the gateway synthesis if it ran; never a call that failed.
    _ran = ([n.split(" (")[0] for (_e, n, _q) in _selected_lenses(req.engines)] if not _p_cog["failed"] else []) \
        + (["MJM"] if not _p_mjm["failed"] else []) + (["AIGateway"] if not _p_syn["failed"] else [])
    _failed = sum(1 for p in (_p_cog, _p_mjm, _p_syn) if p["failed"])   # W490 (refutation) — counted
    return {
        "problem": req.problem,
        "domain": req.domain,
        "cognitive_cascade": cognitive_analysis,
        "mjm_assessment": mjm_assessment,
        "synthesis": synthesis,
        "status": _status([_p_cog, _p_mjm, _p_syn]),
        "engines_used": _ran,
        # W490 (sweep S7.0, C7) — `engines_used` is the LENS SELECTION re-printed, not a record of
        # analysers: the six lens names go into ONE prompt as headings, MJM is a second call and the
        # synthesis a third, and a floor-served call has failed=False — so a run where nothing
        # analysed anything printed eight named engines. The list stays (it says which lenses were
        # asked for) and now travels with what it actually is, plus the honest run sentence this
        # module already writes for the SSE engines and never sent here.
        # (refutation) The first cut asserted "three gateway calls ran in total" as a CONSTANT sentence,
        # which run_summary in the same response contradicts the moment one of them fails. Three are
        # attempted; how many ran is counted from what served them.
        "engines_used_basis": (
            "the lenses you selected, named in the prompt as headings — this run attempts THREE gateway "
            "calls (the lenses as one prompt, MJM, the synthesis), not one call per engine; "
            + (f"{3 - _failed} of the 3 ran" if _failed else "all 3 ran")),
        "calls_attempted": 3,
        "calls_made": 3 - _failed,
        "run_summary": _run_summary_text(3, [_p_cog, _p_mjm, _p_syn]),
        # W479 — three gateway calls (the lenses as one prompt, MJM, the synthesis); what served each.
        "provenance": {"cognitive_cascade": _p_cog, "mjm_assessment": _p_mjm, "synthesis": _p_syn,
                       **_provenance_summary([_p_cog, _p_mjm, _p_syn])},
    }


# ── Synthesis Nexus — cross-engine autonomous chaining ────────────────────────

_ENGINE_MAP = {
    "bdp":     (_BDP_STAGES, _BDP_PROMPTS),
    "spi":     (_SPI_STAGES, _SPI_PROMPTS),
}


async def _collect_stream(gen) -> dict:
    """Consume a PI-engine SSE generator to completion NON-streaming, collecting the per-stage RESULT events
    into one analysis — so a streaming engine can run its REAL staged pipeline inside a fabric composition."""
    # W479 (FU-121) — a RESULT event is one that carries a gateway call's provenance (data.failed is
    # present); every other event (init, config, *_start, routing, complete) is framing. The old name-based
    # filter dropped the Nexus's lens, MJM and synthesis results (all '*_complete') and counted failed
    # stages as run. `stages` now counts the calls that ran; the provenance says what served them.
    sections: list[str] = []
    provs: list[dict] = []
    run_summary = None   # the Nexus's final event carries the whole run's summary (incl. the routing call)
    async for chunk in gen:
        try:
            ev = json.loads(chunk.split("data: ", 1)[1].strip())
        except (IndexError, ValueError):
            continue
        d = ev.get("data") or {}
        if not isinstance(d, dict) or "failed" not in d:
            continue
        if isinstance(d.get("run"), dict):
            run_summary = d["run"]
        provs.append({k: d.get(k) for k in ("served_by", "is_external", "failed")})
        if not d.get("failed"):
            sections.append(f"## {ev.get('label', ev.get('stage', ''))}\n{ev.get('content', '')}")
    s = _provenance_summary(provs)
    return {"stages": s["calls"] - s["failed_calls"], "analysis": "\n\n".join(sections),
            "provenance": run_summary or s}


async def run_intelligence_collected(challenge: str, domain: str, engine_id: str,
                                     rigor: str = "standard", focus: str = "") -> dict:
    """Run a streaming PI engine to completion NON-streaming (BDP/SPI via the shared stream; APIE/DDPIE via
    their own stream functions). Lets the headline PI engines run their REAL staged pipeline when composed."""
    if engine_id in _ENGINE_MAP:
        stages, prompts = _ENGINE_MAP[engine_id]
        res = await _collect_stream(_run_intelligence_stream(challenge, domain, stages, prompts,
                                                             engine_id.upper(), rigor=rigor, focus=focus))
    elif engine_id == "apie":
        res = await _collect_stream(_run_authorship_stream(AuthorshipRequest(topic=challenge, domain=domain, rigor=rigor)))
    elif engine_id == "ddpie":
        res = await _collect_stream(_run_design_dev_stream(DesignDevRequest(system=challenge, domain=domain, rigor=rigor)))
    elif engine_id == "nexus":
        # the Synthesis Nexus 4-layer chain (cognitive cascade → MJM → auto-selected engine → apex
        # synthesis) collected to completion — the autonomous orchestrator runs real, not a prompt.
        res = await _collect_stream(_run_nexus_stream(NexusRequest(challenge=challenge, domain=domain,
                                                                   activity=(focus or "auto"))))
    else:
        return {"engine": engine_id, "error": "unknown engine", "stages": 0, "analysis": ""}
    return {"engine": engine_id.upper(), **res}

_ACTIVITY_ENGINE = {
    "synthesis":   "bdp",
    "research":    "spi",
    "authorship":  "apie",
    "development": "ddpie",
    "auto":        "auto",
}


class NexusRequest(BaseModel):
    challenge: str
    domain: str = "enterprise"
    activity: str = "auto"   # synthesis | research | authorship | development | auto
    engines: list[str] = []  # explicit override: ["bdp", "spi", "apie", "ddpie"]
    # APIE fields (if authorship selected)
    genre: str = "academic paper"
    audience: str = "academic peers"
    citation_style: str = "APA"
    word_count: str = "8000"
    # DDPIE fields (if development selected)
    tech_stack: str = "Python / FastAPI / React / PostgreSQL"
    scale: str = "startup"
    deployment_target: str = "cloud"


_NEXUS_ENGINES = ("bdp", "spi", "apie", "ddpie")


async def _nexus_auto_select(challenge: str, domain: str, cognitive_result: str) -> tuple[str, dict]:
    """Ask the gateway to pick the primary engine; return (engine, decision).

    W479 (FU-121, sweep S4.4) — the old router took the first engine NAME found anywhere in the reply and
    fell back to 'bdp'. The structured floor restates the prompt, whose engine list starts with 'bdp', so
    every floor-served run 'autonomously selected' BDP (a varroa research study, an academic paper). Now
    only a MODEL's reply can decide, and only when its first engine token is unambiguous; otherwise the
    decision says, in words, that nothing decided and BDP is a default."""
    prompt = (
        "You are an intelligence router. Based on the challenge and cognitive analysis below, "
        "select the single most appropriate intelligence engine.\n\n"
        f"Challenge: {challenge}\nDomain: {domain}\n"
        f"Cognitive analysis excerpt: {cognitive_result[:400]}\n\n"
        "Available engines:\n"
        "- bdp: Business Development Process (market analysis, GTM, financial modelling, revenue)\n"
        "- spi: Scientific Process Intelligence (research, experiments, hypotheses, data)\n"
        "- apie: Authorship & Scholarship (writing, papers, academic documents, literature)\n"
        "- ddpie: Design & Development (software, systems, architecture, engineering)\n\n"
        "Respond with ONLY one of: bdp, spi, apie, ddpie"
    )
    reply, prov = await _staged_query(prompt, "nexus_router", "Routing", said=challenge)
    decision = {"decided": False, **prov}
    if prov["failed"]:
        decision["reason"] = "the routing call failed"
    elif _is_floor(prov):
        decision["reason"] = "no model was available to decide (the structured floor served the routing call)"
    else:
        found = re.findall(r"\b(bdp|spi|apie|ddpie)\b", reply.strip().lower())
        if found and len(set(found)) == 1:
            decision.update(decided=True, reason=f"{prov.get('served_by')} chose {found[0].upper()}")
            return found[0], decision
        decision["reason"] = ("the model named no engine" if not found
                              else "the model named more than one engine")
    return "bdp", decision


async def _run_nexus_stream(req: NexusRequest):
    """The Nexus chain — cognitive lenses → MJM → primary engine → synthesis — each layer's calls stamped
    with what served them. W479 (FU-121, sweep S4.5): the counts on the final event are what RAN, not
    literals, and the lenses are described as what they are: one prompt headed by six lenses."""

    def _ev(stage: str, label: str, content: str, data: dict | None = None) -> str:
        payload: dict = {"stage": stage, "label": label, "content": content}
        if data:
            payload["data"] = data
        return f"data: {json.dumps(payload)}\n\n"

    provs: list[dict] = []
    layers_ran = 0
    yield _ev("init", "Nexus Initiated", f"Staged pipeline: {req.challenge[:100]}")

    # ── Layer 1: the cognitive lenses (ONE gateway call headed by each lens) ────────────────────────
    lenses = _selected_lenses(None)
    lens_names = [name.split(" (")[0].title() for _id, name, _q in lenses]
    yield _ev("cognitive_start", "Cognitive Lenses",
              f"One structured prompt headed by {len(lenses)} lenses: " + " → ".join(lens_names))
    cognitive_result, p_cog = await _ai_cognitive_prime_meta(req.challenge, req.domain)
    provs.append(p_cog)
    layers_ran += 0 if p_cog["failed"] else 1
    yield _ev("cognitive_complete", "Cognitive Lenses", cognitive_result,
              {"engines": lens_names, "lenses": len(lenses), "calls": 1, "layer": 1, **p_cog})

    # ── Layer 2: MJM (one gateway call) ─────────────────────────────────────────────────────────────
    yield _ev("mjm_start", "MJM Assessment", "Mushahida-Jaiza-Muaina: one structured prompt over the lens output")
    cog_in = _usable(cognitive_result, p_cog)       # (W479 refutation) a failed call never feeds a prompt
    mjm_result, p_mjm = await _ai_mjm_lifecycle_meta(req.challenge, req.domain, cog_in)
    provs.append(p_mjm)
    layers_ran += 0 if p_mjm["failed"] else 1
    yield _ev("mjm_complete", "MJM Assessment", mjm_result,
              {"phases": ["Mushahida", "Jaiza", "Muaina"], "calls": 1, "layer": 2, **p_mjm})

    # ── Engine selection ────────────────────────────────────────────────────────────────────────────
    asked = (req.engines[0] if req.engines else _ACTIVITY_ENGINE.get(req.activity, "auto")) or "auto"
    asked = str(asked).lower()
    if asked in _NEXUS_ENGINES:
        selected_engine = asked
        decision = {"decided": True, "by": "user", "reason": f"you chose {asked.upper()}"}
    else:
        yield _ev("routing", "Routing", "Asking the gateway which engine fits the challenge")
        selected_engine, decision = await _nexus_auto_select(req.challenge, req.domain, cog_in)
        if asked != "auto":
            decision["reason"] = f"'{asked}' is not an engine; " + decision.get("reason", "")
        decision["by"] = "gateway"
        provs.append({k: decision.get(k) for k in ("served_by", "is_external", "failed")})
    if decision.get("decided"):
        sel_text = f"Primary engine: {selected_engine.upper()} ({decision['reason']})"
    else:
        sel_text = f"Not selected: defaulted to {selected_engine.upper()}, because {decision['reason']}"
    # W511 — the routing call's provenance stays NESTED under `decision`, deliberately, and this comment
    # exists because a first cut hoisted it to the top level and broke the suite.
    #
    # `_collect_stream` classifies an event as a RESULT purely by `"failed" in d`. Putting provenance at this
    # event's top level therefore reclassified a FRAMING event as a result, and the routing call — which line
    # ~847 above already appends to `provs` — was counted TWICE: the run reported 12 calls where 11 ran.
    # So placement here is load-bearing for classification, not cosmetic. The provenance is already counted
    # in the run summary, and a page that wants it reads `decision.served_by`, which is where it lives.
    yield _ev("engine_selected", "Engine Selected" if decision.get("decided") else "Engine not selected",
              sel_text, {"engine": selected_engine, "layer": 3, "decision": decision})

    # ── Layer 3: the primary engine's stages, each enriched by layers 1 and 2 ──────────────────────
    if selected_engine == "apie":
        stages, prompts = _APIE_STAGES, _APIE_PROMPTS
        fmt = dict(topic=req.challenge, domain=req.domain, genre=req.genre, audience=req.audience,
                   citation_style=req.citation_style, word_count=req.word_count)
    elif selected_engine == "ddpie":
        stages, prompts = _DDPIE_STAGES, _DDPIE_PROMPTS
        fmt = dict(system=req.challenge, domain=req.domain, tech_stack=req.tech_stack,
                   scale=req.scale, deployment_target=req.deployment_target)
    else:
        stages, prompts = _ENGINE_MAP[selected_engine]
        fmt = dict(challenge=req.challenge, domain=req.domain)
    enrichment = ""
    if not p_cog["failed"]:
        enrichment += f"\n\nCOGNITIVE INTELLIGENCE:\n{cognitive_result[:500]}"
    if not p_mjm["failed"]:
        enrichment += f"\nMJM ASSESSMENT:\n{mjm_result[:300]}"
    context_accumulator = ""
    stage_provs: list[dict] = []
    for i, (stage_key, stage_label, stage_desc) in enumerate(stages):
        yield _ev(f"{stage_key}_start", stage_label, stage_desc)
        prompt_template = prompts.get(stage_key, "")
        if not prompt_template:
            continue
        prompt = prompt_template.format(
            context=(context_accumulator[-400:] if context_accumulator else "") + enrichment, **fmt)
        result, prov = await _staged_query(prompt, f"nexus_{selected_engine}_{stage_key}", stage_label, said=req.challenge)
        stage_provs.append(prov)
        if not prov["failed"]:
            context_accumulator += f"\n\n## {stage_label}\n{result[:500]}"
        yield _ev(stage_key, stage_label, result, _stage_data(i, len(stages), prov))
    provs.extend(stage_provs)
    layers_ran += 1 if any(not p["failed"] for p in stage_provs) else 0

    # ── Layer 4: the synthesis (one gateway call over layers 1 to 3) ───────────────────────────────
    yield _ev("synthesis_start", "Nexus Synthesis", "One structured prompt over the lens, MJM and engine outputs that ran")
    mjm_in = _usable(mjm_result, p_mjm)
    engine_out = context_accumulator[-1500:]      # (W479 refutation) the engine stages it synthesises
    synthesis_prompt = (
        f"You are the IDBO Synthesis Nexus — the apex intelligence layer.\n\n"
        f"Challenge: {req.challenge}\nDomain: {req.domain}\nEngine: {selected_engine.upper()}\n\n"
        f"Cognitive Cascade ({len(lenses)} lenses):\n{(cog_in or '(none: the lens call did not run)')[:800]}\n\n"
        f"MJM Assessment:\n{(mjm_in or '(none: the MJM call did not run)')[:600]}\n\n"
        f"{selected_engine.upper()} stage outputs:\n{engine_out or '(none: no engine stage ran)'}\n\n"
        "Deliver the Nexus Synthesis:\n"
        "## Cross-Engine Synthesis (what all intelligence layers collectively reveal)\n"
        "## Highest-Leverage Insight (the one finding that changes everything)\n"
        "## Integrated Action Blueprint (concrete next steps drawing on ALL engines)\n"
        "## Emergent Opportunities (what synergistic combinations make possible)\n"
        "## Coherence Assessment (how well the findings align — and where tensions exist)\n"
        "## Sovereign Recommendation (the definitive direction this intelligence prescribes)"
    )
    synthesis, p_syn = await _staged_query(synthesis_prompt, "nexus_synthesis", "Synthesis", said=req.challenge)
    provs.append(p_syn)
    layers_ran += 0 if p_syn["failed"] else 1

    summary = _provenance_summary(provs)
    yield _ev("nexus_complete", "Nexus Synthesis", synthesis, {
        "engine_used": selected_engine,
        "engine_decided": bool(decision.get("decided")),
        "layers_completed": layers_ran,
        "layers_total": 4,
        "cognitive_lenses": 0 if p_cog["failed"] else len(lenses),   # (refutation 2) lenses that ran
        "mjm_phases": 3,
        "layer": 4,
        **p_syn,
        # W511 — REVERTED, and the reason is worth keeping. A first cut spread `**summary` here to make this
        # event's shape match the `complete` event of the other three generators. That BROKE a working
        # contract: `nexus_complete` is itself a RESULT event (it carries `failed` from `**p_syn`), so
        # `_collect_stream` appends its top-level `served_by` to the per-stage `provs` list — and the
        # aggregate is a COUNT MAP, so `_provenance_summary` then did `counts[{...}]` and raised
        # "unhashable type: 'dict'". The other three `complete` events are FRAMING events (no `failed`), which
        # is exactly why they may spread the aggregate and this one may not.
        # `_collect_stream` already reads the aggregate from `run` (line ~705). There was no inconsistency to
        # fix: top-level `served_by` means "what served THIS stage" on every result event, and the run's
        # aggregate is nested. Re-pointing a field's type to satisfy a guard written in the same round is the
        # M-EXEC-04 class, and it cost two suite failures.
        "run": summary,
    })


@router.post("/nexus")
async def synthesis_nexus(req: NexusRequest, request: Request = None, user: dict | None = Depends(get_current_user)):
    """
    Synthesis Nexus — four layers, each passed to the next.
    Layer 1: the cognitive lenses (ONE prompt headed by 6 lenses: Inkashaf/Samajh/Soch/Aqal/Hoshiyari/Iman)
    Layer 2: MJM (ONE prompt: Mushahida/Jaiza/Muaina) over layer 1
    Layer 3: the primary engine (BDP/SPI/APIE/DDPIE), one prompt per stage, given layers 1 and 2
    Layer 4: the synthesis (ONE prompt) over the layers that ran.
    All layers stream as SSE, each stage stamped with what served it. With activity='auto' a MODEL's single
    engine token chooses the engine; otherwise (the structured floor, no token, an ambiguous reply) BDP runs as a
    stated default, never announced as a selection.
    """
    _help_first3610(("the challenge", req.challenge))
    return agui_respond(request, _run_nexus_stream(req), route="/api/v1/intelligence/nexus", user=user)


@router.get("/status")
async def intelligence_status():
    return {
        "engines_available": ["BDP", "SPI", "APIE", "DDPIE", "Solve", "Nexus"],
# W506 (P2.4/FU-228, and P3.12 names this too) - the UltimateCognitiveCascade and MJMOrchestratorV4
# singletons that were constructed at import here are GONE. W479 removed their last caller and left
# the objects behind; nothing in this file read either name afterwards, and the comment at the route
# table below already recorded that these routes call neither. api/cognitive.py keeps its own pair
# and USES them - those are untouched.
        # W479 (refutation) — what these routes actually run. They do not call UltimateCognitiveCascade,
        # MJMOrchestratorV4 or a GaaS gate; the old entry advertised all three.
        "cognitive_stack": {
            "lenses": f"{len(_COGNITIVE_LENSES)} cognitive lenses as ONE gateway prompt (Nexus, /solve, /mjm only)",
            "mjm": "ONE gateway prompt (Mushahida-Jaiza-Muaina) over the lens output (Nexus, /solve, /mjm only)",
            "pipelines": "BDP/SPI/APIE/DDPIE: one gateway prompt per stage; no lenses, MJM or GaaS gate",
            "provenance": "every stage event carries served_by (native = the structured floor) and failed",
        },
        "bdp_stages": len(_BDP_STAGES),
        "spi_stages": len(_SPI_STAGES),
        "apie_stages": 9,
        "ddpie_stages": 9,
        "streaming": "SSE",
    }


# ═══════════════════════════════════════════════════════════════════════════════
# AUTHORSHIP PROCESSES INTELLIGENCE ENGINE (APIE)
# ═══════════════════════════════════════════════════════════════════════════════

_APIE_STAGES = [
    ("source_discovery",        "Source Discovery",           "Map the literature landscape and identify authoritative sources"),
    ("argument_architecture",   "Argument Architecture",      "Build claim hierarchy, evidence chains, and logical structure"),
    ("structural_outline",      "Structural Outline",         "Design section hierarchy, flow, and narrative arc"),
    ("draft_synthesis",         "Draft Synthesis",            "Generate section-by-section draft with evidence integration"),
    ("evidence_weaving",        "Evidence & Citation Weaving","Weave citations, cross-references, and evidence annotations"),
    ("peer_review_simulation",  "Peer Review Simulation",     "Conduct blind academic peer review — identify gaps and weaknesses"),
    ("revision_intelligence",   "Revision Intelligence",      "Generate targeted revision notes and improvement directives"),
    ("integrity_audit",         "Integrity Audit",            "Audit originality, coherence, logical consistency, and academic rigour"),
    ("publication_readiness",   "Publication Readiness",      "Final prep — format compliance, submission checklist, cover letter"),
]

_APIE_PROMPTS = {
    "source_discovery": (
        ""
        "For the following scholarly work, map the authoritative knowledge landscape:\n\n"
        "Topic: {topic}\nDomain: {domain}\nGenre: {genre}\nAudience: {audience}\n\n"
        "Deliver:\n"
        "## Primary Source Categories (tier 1-3 sources by authority)\n"
        "## Key Theoretical Frameworks (foundational scholars and works)\n"
        "## Seminal Works to Cite (10 essential references with annotation)\n"
        "## Knowledge Gaps in Existing Literature (where this work can contribute)\n"
        "## Emerging Debates and Controversies (live academic disputes)\n"
        "## Methodological Precedents (how others have studied this)\n"
        "## Recommended Search Strings (5 Boolean search queries for key databases)\n"
        "## Red-Flag Sources to Avoid (low-credibility sources in this field)\n"
    ),
    "argument_architecture": (
        "Build an argument architecture for:\n\n"
        "Topic: {topic}\nDomain: {domain}\nGenre: {genre}\n\n"
        "Deliver:\n"
        "## Central Thesis Statement (1-2 sentences, falsifiable and precise)\n"
        "## Core Claims Hierarchy (3-5 main claims supporting the thesis)\n"
        "## Evidence Map (which evidence supports which claim)\n"
        "## Logical Structure (deductive/inductive/abductive/mixed — explain choice)\n"
        "## Counter-Arguments to Address (3 strongest objections with rebuttals)\n"
        "## Assumed Knowledge (what readers are assumed to know)\n"
        "## Conceptual Definitions (5 key terms defined with precision)\n"
        "## Rhetorical Strategy (how to persuade this specific audience)\n"
        "## Synthesis Move (how this work advances the field beyond existing literature)\n"
    ),
    "structural_outline": (
        "Design a structure for this work:\n\n"
        "Topic: {topic}\nDomain: {domain}\nGenre: {genre}\n"
        "Word count target: {word_count}\nCitation style: {citation_style}\n\n"
        "Deliver:\n"
        "## Full Section Hierarchy (all sections with sub-sections and estimated word counts)\n"
        "## Introduction Architecture (hook, context, thesis, roadmap — paragraph plan)\n"
        "## Literature Review Structure (thematic or chronological — justify)\n"
        "## Main Body Flow (section-by-section argument progression)\n"
        "## Conclusion Architecture (synthesis, contribution, future work, limitations)\n"
        "## Transitions Strategy (how sections connect and build)\n"
        "## Abstract Template (200-word structure with sentence-by-sentence breakdown)\n"
        "## Visual/Table Requirements (figures, tables, diagrams needed)\n"
    ),
    "draft_synthesis": (
        "Draft the core sections for this work:\n\n"
        "Topic: {topic}\nDomain: {domain}\nGenre: {genre}\nAudience: {audience}\n"
        "Previous analysis: {context}\n\n"
        "Write full draft text for:\n"
        "## Introduction (complete draft — hook, context-setting, thesis statement, scope, roadmap)\n"
        "## Literature Review Opening (positioning in the field, key debates, gaps identified)\n"
        "## First Main Body Section (fully developed argument with evidence integration)\n"
        "## Conclusion Draft (synthesis of argument, contribution statement, future directions)\n\n"
        "Style: Precise academic register, active voice where appropriate, "
        "signal phrases for citations (e.g. 'As [Author] argues...'), no hedging without purpose."
    ),
    "evidence_weaving": (
        "Build the evidence framework for:\n\n"
        "Topic: {topic}\nDomain: {domain}\nCitation style: {citation_style}\n"
        "Previous analysis: {context}\n\n"
        "Deliver:\n"
        "## In-Text Citation Examples (10 model citations in {citation_style} format)\n"
        "## Evidence Integration Patterns (quote/paraphrase/summary — when to use each)\n"
        "## Signal Phrase Bank (20 academic signal phrases categorised by rhetorical purpose)\n"
        "## Statistical Evidence Presentation (how to introduce data, tables, and figures)\n"
        "## Cross-Reference Map (which sections should reference each other)\n"
        "## Reference List Structure ({citation_style} format — 15 model entries)\n"
        "## Annotated Bibliography Draft (8 sources with 60-word annotations)\n"
        "## Academic Integrity Checklist (10-point originality and attribution guide)\n"
    ),
    "peer_review_simulation": (
        "Review this draft as a peer review would, for a {domain} readership. "
        "Conduct a rigorous review of this work:\n\n"
        "Topic: {topic}\nGenre: {genre}\nDomain: {domain}\n"
        "Work summary: {context}\n\n"
        "Deliver a formal peer review:\n"
        "## Overall Assessment (Accept / Major Revisions / Minor Revisions / Reject — with rationale)\n"
        "## Strengths (what this work does exceptionally well — be specific)\n"
        "## Major Concerns (fundamental issues that must be addressed)\n"
        "## Minor Concerns (smaller stylistic or structural issues)\n"
        "## Argument Rigour Evaluation (logical soundness, evidence quality)\n"
        "## Literature Coverage Assessment (key works missing or misrepresented)\n"
        "## Clarity and Writing Quality Feedback\n"
        "## Specific Revision Requests (numbered list of required changes)\n"
        "## Recommendation to Editor with Conditions\n"
    ),
    "revision_intelligence": (
        "Review the responses to the peer critique. "
        "Generate targeted revision intelligence for:\n\n"
        "Topic: {topic}\nDomain: {domain}\nGenre: {genre}\n"
        "Peer review findings: {context}\n\n"
        "Deliver:\n"
        "## Revision Priority Matrix (Must-Do / Should-Do / Can-Do categories)\n"
        "## Point-by-Point Response Plan (addressing each reviewer concern explicitly)\n"
        "## Structural Revisions Required (sections to add, remove, or restructure)\n"
        "## Argument Strengthening Actions (specific claims to reinforce with evidence)\n"
        "## Literature Gaps to Fill (missing citations and sources to integrate)\n"
        "## Sample Revised Paragraphs (3 examples showing before/after revisions)\n"
        "## Author Response Letter Template (professional resubmission cover letter)\n"
        "## Revision Timeline (realistic schedule for completing all changes)\n"
    ),
    "integrity_audit": (
        "Check the academic quality and integrity of this work. "
        "Conduct a rigorous audit for:\n\n"
        "Topic: {topic}\nDomain: {domain}\nGenre: {genre}\n"
        "Full work summary: {context}\n\n"
        "Audit across:\n"
        "## Originality Assessment (contribution to knowledge — what is genuinely new)\n"
        "## Logical Coherence Check (does the argument hold throughout the work)\n"
        "## Evidence Sufficiency Audit (is each major claim adequately evidenced)\n"
        "## Internal Consistency Check (no contradictions between sections)\n"
        "## Academic Rigour Score (1-10 per dimension: argument, evidence, methodology, writing)\n"
        "## Ethical Compliance Check (research ethics, consent, data handling)\n"
        "## Bias Audit (ideological, confirmation, selection bias — identify and assess)\n"
        "## Citation Completeness (all major claims properly attributed)\n"
        "## Overall Quality Score (% publication readiness with grade A-F)\n"
        "## Final 12-Point Checklist before Submission\n"
    ),
    "publication_readiness": (
        "Prepare the submission package. "
        "Produce a complete publication readiness package for:\n\n"
        "Topic: {topic}\nDomain: {domain}\nGenre: {genre}\n"
        "Audience: {audience}\nCitation style: {citation_style}\n"
        "Integrity audit: {context}\n\n"
        "Deliver:\n"
        "## Target Venue Selection (5 journals/publishers ranked by fit, with rationale and impact)\n"
        "## Author Guidelines Summary (typical word limit, format, submission requirements)\n"
        "## Title Optimisation (3 alternative title options with different rhetorical strategies)\n"
        "## Abstract Versions (150-word and 250-word polished versions)\n"
        "## Keywords Strategy (12 optimised keywords for maximum discoverability)\n"
        "## Cover Letter Template (complete, personalised for top venue)\n"
        "## Submission Checklist (24-point final review before submitting)\n"
        "## Open Access Strategy (preprint, institutional repository, CC licence options)\n"
        "## Post-Publication Dissemination Plan (academic networks, social media, press release)\n"
        "## Impact Maximisation Strategy (how to reach the right readers after publication)\n"
    ),
}


def _rigor_directive(rigor: str) -> str:
    """§7 — turn a rigor level into a run-time analysis directive woven into an engine's prompts (honored)."""
    table = {
        "rigorous": "\n\nANALYSIS DIRECTIVE (rigorous): justify each claim with evidence/reasoning and weigh counter-arguments.",
        "exhaustive": "\n\nANALYSIS DIRECTIVE (exhaustive): be comprehensive — justify every claim with evidence, "
                      "weigh alternatives and counter-arguments, and surface edge cases and second-order effects.",
    }
    return table.get((rigor or "standard").lower(), "")


class AuthorshipRequest(BaseModel):
    topic: str
    genre: str = "academic paper"
    domain: str = "science"
    audience: str = "academic peers"
    citation_style: str = "APA"
    word_count: str = "8000"
    rigor: str = "standard"   # §7 — standard | rigorous | exhaustive (honored at run time)


async def _run_authorship_stream(req: AuthorshipRequest):
    context_accumulator = ""

    def _ev(stage: str, label: str, content: str, data: dict | None = None) -> str:
        payload: dict = {"stage": stage, "label": label, "content": content}
        if data:
            payload["data"] = data
        return f"data: {json.dumps(payload)}\n\n"

    yield _ev("init", "APIE Initiated", f"Scholarship & Authorship pipeline: {req.topic[:120]}")
    directive = _rigor_directive(req.rigor)   # §7 — honored in every stage
    if directive:
        yield _ev("config", "Reconfiguration", f"rigor={req.rigor}")

    provs: list[dict] = []   # W479 — what served each stage
    for i, (stage_key, stage_label, stage_desc) in enumerate(_APIE_STAGES):
        yield _ev(f"{stage_key}_start", stage_label, stage_desc)

        prompt_template = _APIE_PROMPTS.get(stage_key, "")
        if not prompt_template:
            continue

        prompt = prompt_template.format(
            topic=req.topic,
            domain=req.domain,
            genre=req.genre,
            audience=req.audience,
            citation_style=req.citation_style,
            word_count=req.word_count,
            context=directive + (context_accumulator[-900:] if context_accumulator else ""),
        )

        result, prov = await _staged_query(prompt, f"apie_{stage_key}", stage_label, said=req.topic)
        provs.append(prov)
        if not prov["failed"]:
            context_accumulator += f"\n\n## {stage_label}\n{result[:700]}"
        yield _ev(stage_key, stage_label, result, _stage_data(i, len(_APIE_STAGES), prov))

    yield _ev("complete", "APIE finished", _run_summary_text(len(_APIE_STAGES), provs), {
        **_run_summary_data(len(_APIE_STAGES), provs),
        "engine": "APIE",
        "genre": req.genre,
        "citation_style": req.citation_style,
    })


@router.post("/authorship")
async def authorship_intelligence_engine(req: AuthorshipRequest, request: Request = None, user: dict | None = Depends(get_current_user)):
    """
    Scholarship & Authorship Processes Intelligence Engine (APIE).
    9-stage pipeline: source discovery → argument → outline → draft →
    evidence weaving → peer review → revision → integrity audit → publication readiness.
    Streamed as SSE.
    """
    #  W1744 (M18; FU-1906 part b) - THE SCREEN AT THIS DOOR, before anything is composed or stored
    from agentic_core.legal import specialist as _sp1744
    _sp1744.refuse_at_door("this paper", "authorship", ("the topic", req.topic), ("the genre", req.genre),
                           ("the domain", req.domain), ("the audience", req.audience))
    return agui_respond(request, _run_authorship_stream(req), route="/api/v1/intelligence/authorship", user=user)


# ═══════════════════════════════════════════════════════════════════════════════
# DESIGN & DEVELOPMENT PROCESSES INTELLIGENCE ENGINE (DDPIE)
# ═══════════════════════════════════════════════════════════════════════════════

_DDPIE_STAGES = [
    ("requirements_intelligence", "Requirements Intelligence",  "Elicit and structure functional/non-functional requirements as user stories"),
    ("architecture_design",       "Architecture Design",        "Design system architecture, component topology, and tech stack"),
    ("domain_modelling",          "Domain Modelling",           "Model entities, relationships, bounded contexts, and data schemas"),
    ("api_contract",              "API Contract Design",        "Specify API contracts, endpoints, and request/response schemas"),
    ("security_architecture",     "Security Architecture",      "Design security posture, threat model, and OWASP compliance"),
    ("implementation_blueprint",  "Implementation Blueprint",   "Break down into modules, estimate effort, and plan sprints"),
    ("test_strategy",             "Test Strategy",              "Design test pyramid, TDD approach, and quality gates"),
    ("devops_pipeline",           "DevOps Pipeline",            "Design CI/CD, containerisation, IaC, and deployment strategy"),
    ("technical_review",          "Technical Review",           "Architecture Decision Records, code review criteria, go/no-go gate"),
]

_DDPIE_PROMPTS = {
    "requirements_intelligence": (
        ""
        "Elicit and structure requirements for the following system:\n\n"
        "Subject: {system}\nDomain: {domain}\nScale: {scale}\nStack: {tech_stack}\n\n"
        "Deliver:\n"
        "## Product Vision Statement (1 paragraph — what it is, for whom, and why it matters)\n"
        "## Functional Requirements (12-15 as user stories: As a [user] I want [action] so that [benefit])\n"
        "## Non-Functional Requirements (performance, security, scalability, reliability, compliance)\n"
        "## Acceptance Criteria (3 critical user stories with Given/When/Then format)\n"
        "## System Boundaries (in scope vs explicitly out of scope)\n"
        "## Stakeholder Map (primary, secondary, and shadow users with needs)\n"
        "## Constraints and Assumptions (technical, business, regulatory)\n"
        "## MoSCoW Priority Matrix (Must/Should/Could/Won't for MVP)\n"
        "## Definition of Done (project-level DoD criteria)\n"
        "## Requirements Traceability Matrix (user need → requirement → acceptance test)\n"
    ),
    "architecture_design": (
        "Design the system architecture for:\n\n"
        "Subject: {system}\nDomain: {domain}\nScale: {scale}\nStack: {tech_stack}\n"
        "Requirements: {context}\n\n"
        "Deliver:\n"
        "## Architecture Pattern Decision (monolith/microservices/event-driven/serverless — with rationale)\n"
        "## Component Topology (all major components, boundaries, and connections described as structured text)\n"
        "## Technology Stack (each layer with specific technology choices and justification)\n"
        "## Data Architecture Overview (storage layer, data flow, caching strategy)\n"
        "## Integration Architecture (external systems, third-party APIs, messaging layer)\n"
        "## Scalability Strategy (horizontal/vertical scaling, bottlenecks, capacity planning)\n"
        "## Resilience Design (circuit breakers, retries, fallbacks, graceful degradation)\n"
        "## Key Architecture Decision Records (3 ADRs: context/options/decision/consequences)\n"
        "## Quality Attribute Scenarios (FURPS+ or ISO 25010 assessment)\n"
        "## Technical Debt Register (known compromises and resolution roadmap)\n"
    ),
    "domain_modelling": (
        "Build the domain model (domain-driven design) for:\n\n"
        "Subject: {system}\nDomain: {domain}\nScale: {scale}\n"
        "Architecture: {context}\n\n"
        "Deliver:\n"
        "## Bounded Contexts (domain partitions — name, responsibility, team ownership)\n"
        "## Ubiquitous Language Glossary (20 core domain terms precisely defined)\n"
        "## Core Aggregates (6 key aggregates with invariants and lifecycle)\n"
        "## Entity Relationship Design (key entities, attributes, relationships, cardinalities)\n"
        "## Value Objects and Enumerations (immutable domain concepts)\n"
        "## Domain Events (key events triggering state changes — event storming output)\n"
        "## Database Schema Design (primary tables/collections with fields, types, indexes)\n"
        "## Data Migration Strategy (schema evolution, versioning, rollback)\n"
        "## CQRS / Event Sourcing Applicability (assess fit for this system's read/write patterns)\n"
        "## Data Governance Model (ownership, lineage, retention, GDPR considerations)\n"
    ),
    "api_contract": (
        "Design the API (OpenAPI) for:\n\n"
        "Subject: {system}\nDomain: {domain}\nStack: {tech_stack}\n"
        "Domain model: {context}\n\n"
        "Deliver:\n"
        "## API Design Philosophy (REST/GraphQL/gRPC/hybrid — justify for this system)\n"
        "## Resource Hierarchy (URL structure and naming conventions)\n"
        "## Core Endpoint Catalogue (20 endpoints: method, path, description, key request/response fields)\n"
        "## Authentication & Authorisation Design (JWT/OAuth2/API keys — flows and token lifecycle)\n"
        "## Error Response Standards (error codes, problem+json format, error taxonomy)\n"
        "## Pagination, Filtering, and Sorting Conventions\n"
        "## API Versioning Strategy (URI vs header versioning — deprecation policy)\n"
        "## Rate Limiting and Throttling Design (tiers, headers, retry-after)\n"
        "## OpenAPI 3.1 Schema Snippet (5 key models as YAML)\n"
        "## Contract Testing Approach (consumer-driven contracts, Pact or equivalent)\n"
        "## API Documentation and Developer Experience Strategy\n"
    ),
    "security_architecture": (
        "Design the security posture (against the OWASP Top 10) for:\n\n"
        "Subject: {system}\nDomain: {domain}\nScale: {scale}\nStack: {tech_stack}\n"
        "API design: {context}\n\n"
        "Deliver:\n"
        "## Threat Model (STRIDE analysis: Spoofing / Tampering / Repudiation / Info Disclosure / DoS / Elevation)\n"
        "## Attack Surface Analysis (external interfaces, data stores, third-party integrations)\n"
        "## OWASP Top 10 Compliance Map (assessment and mitigations for each category)\n"
        "## Authentication Architecture (MFA, session management, token lifecycle, refresh strategy)\n"
        "## Authorisation Model (RBAC/ABAC — permissions matrix for key roles)\n"
        "## Data Protection Design (encryption at rest/transit, PII handling, key management)\n"
        "## Security Testing Strategy (SAST/DAST tools, penetration testing cadence)\n"
        "## Secrets Management Design (how credentials/keys/tokens are stored and rotated)\n"
        "## Compliance Requirements (GDPR, UK GDPR, SOC2, ISO 27001 — applicable standards)\n"
        "## Security Incident Response Plan (detection, containment, recovery, comms)\n"
        "## Security Maturity Score (1-10 per dimension with improvement roadmap)\n"
    ),
    "implementation_blueprint": (
        "Create the implementation blueprint for:\n\n"
        "Subject: {system}\nDomain: {domain}\nScale: {scale}\nStack: {tech_stack}\n"
        "Security architecture: {context}\n\n"
        "Deliver:\n"
        "## Module Breakdown (all implementation modules: name, description, owner, dependencies, effort)\n"
        "## Development Phases (Foundation / Core / Integration / Polish / Launch — what each phase ships)\n"
        "## Sprint Plan (10 sprints, 2-week cadence — deliverables and acceptance criteria per sprint)\n"
        "## Effort Estimation (T-shirt sizing per module: XS/S/M/L/XL, and what makes each uncertain)\n"
        "## Team Structure Recommendation (roles, squad composition, skills required)\n"
        "## Development Environment Setup (local / staging / production environments)\n"
        "## Code Quality Standards (linting, formatting, PR review process, naming conventions)\n"
        "## Technical Risk Register (top 6 implementation risks with probability/impact/mitigation)\n"
        "## MVP Feature Set (minimum viable product — what must ship first)\n"
        "## Definition of Ready + Definition of Done (story-level criteria)\n"
    ),
    "test_strategy": (
        "Design the test strategy (test-driven) for:\n\n"
        "Subject: {system}\nDomain: {domain}\nStack: {tech_stack}\n"
        "Implementation blueprint: {context}\n\n"
        "Deliver:\n"
        "## Test Philosophy (TDD/BDD/ATDD — justify choice for this system)\n"
        "## Test Pyramid Design (unit/integration/contract/e2e — target ratios and reasoning)\n"
        "## Unit Test Strategy (what to test, mocking strategy, coverage targets per module)\n"
        "## Integration Test Strategy (which integrations to test, test doubles vs real systems)\n"
        "## End-to-End Test Scenarios (10 critical user journeys to automate)\n"
        "## Performance Test Plan (load testing, stress testing, and the response times a person must set)\n"
        "## Security Test Plan (SAST tools, DAST schedule, penetration test scope)\n"
        "## Test Data Management (fixtures, factories, anonymisation, environment isolation)\n"
        "## Quality Gates (must pass before merge, before staging, before production)\n"
        "## Testing Tools Recommendation (frameworks per test type with version pinning rationale)\n"
        "## Continuous Testing in CI/CD (which tests run at which pipeline stage)\n"
    ),
    "devops_pipeline": (
        "Design the delivery pipeline and its reliability for:\n\n"
        "Subject: {system}\nDomain: {domain}\nScale: {scale}\nStack: {tech_stack}\n"
        "Deployment target: {deployment_target}\nTest strategy: {context}\n\n"
        "Deliver:\n"
        "## CI/CD Pipeline Architecture (stages, triggers, quality gates per environment)\n"
        "## Containerisation Strategy (Docker, Kubernetes, container registry, image signing policy)\n"
        "## Infrastructure as Code Design (Terraform/Pulumi — module structure and state management)\n"
        "## Environment Strategy (dev/staging/prod — config, secrets, promotion gates)\n"
        "## Deployment Strategy (blue/green / canary / rolling — justify for this system)\n"
        "## Observability Stack (metrics, logging, distributed tracing, alerting — tools and dashboards)\n"
        "## SLA / SLO / SLI Definitions (availability, latency, error rate — each target is yours to set)\n"
        "## On-Call Runbook (escalation path, incident severity levels, war room procedure)\n"
        "## Disaster Recovery Plan (RPO/RTO targets, backup strategy, failover procedure)\n"
        "## Cost Optimisation Strategy (right-sizing, auto-scaling, reserved vs spot instances)\n"
        "## GitOps Workflow (branch strategy, PR gates, automated deploy trigger rules)\n"
        + NO_FIGURES
    ),
    "technical_review": (
        "Review this design as a technical review board would. "
        "Conduct the final technical review for:\n\n"
        "Subject: {system}\nDomain: {domain}\nScale: {scale}\nStack: {tech_stack}\n"
        "Full design summary: {context}\n\n"
        "Deliver:\n"
        "## Architecture Review Summary (strengths and concerns across all design layers)\n"
        "## Architecture Decision Records — Final Set (5 ADRs with full context/options/consequences)\n"
        "## Technical Risk Assessment (probability × impact matrix for top 8 risks)\n"
        "## Code Review Standards Charter (criteria, time expectations, reviewer responsibilities)\n"
        "## Non-Functional Requirements Validation (each NFR: met / partially / not met — with evidence)\n"
        "## Dependency Vulnerability Assessment (key dependencies, update cadence, CVE monitoring)\n"
        "## Scalability Limits (what would force a re-architecture, and how it would be measured)\n"
        "## Operational Readiness Checklist (24-point go-live readiness gate)\n"
        "## Technical Debt (what debt is acceptable now vs what must be paid before launch)\n"
        "## Go / No-Go Decision with Conditions (gate recommendation with specific criteria)\n"
        "## Technical Roadmap — Post-Launch Priorities (next 6 months engineering agenda)\n"
    ),
}


class DesignDevRequest(BaseModel):
    system: str
    domain: str = "enterprise"
    tech_stack: str = "Python / FastAPI / React / PostgreSQL"
    scale: str = "startup"
    deployment_target: str = "cloud"
    rigor: str = "standard"   # §7 — standard | rigorous | exhaustive (honored at run time)


async def _run_design_dev_stream(req: DesignDevRequest):
    context_accumulator = ""

    def _ev(stage: str, label: str, content: str, data: dict | None = None) -> str:
        payload: dict = {"stage": stage, "label": label, "content": content}
        if data:
            payload["data"] = data
        return f"data: {json.dumps(payload)}\n\n"

    yield _ev("init", "DDPIE Initiated", f"Design & Development pipeline: {req.system[:120]}")
    directive = _rigor_directive(req.rigor)   # §7 — honored in every stage
    if directive:
        yield _ev("config", "Reconfiguration", f"rigor={req.rigor}")

    provs: list[dict] = []   # W479 — what served each stage
    for i, (stage_key, stage_label, stage_desc) in enumerate(_DDPIE_STAGES):
        yield _ev(f"{stage_key}_start", stage_label, stage_desc)

        prompt_template = _DDPIE_PROMPTS.get(stage_key, "")
        if not prompt_template:
            continue

        prompt = prompt_template.format(
            system=req.system,
            domain=req.domain,
            tech_stack=req.tech_stack,
            scale=req.scale,
            deployment_target=req.deployment_target,
            context=directive + (context_accumulator[-900:] if context_accumulator else ""),
        )

        result, prov = await _staged_query(prompt, f"ddpie_{stage_key}", stage_label, said=req.system)
        provs.append(prov)
        if not prov["failed"]:
            context_accumulator += f"\n\n## {stage_label}\n{result[:700]}"
        yield _ev(stage_key, stage_label, result, _stage_data(i, len(_DDPIE_STAGES), prov))

    yield _ev("complete", "DDPIE finished", _run_summary_text(len(_DDPIE_STAGES), provs), {
        **_run_summary_data(len(_DDPIE_STAGES), provs),
        "engine": "DDPIE",
        "tech_stack": req.tech_stack,
        "scale": req.scale,
    })


@router.post("/design-dev")
async def design_dev_intelligence_engine(req: DesignDevRequest, request: Request = None, user: dict | None = Depends(get_current_user)):
    """
    Design & Development Processes Intelligence Engine (DDPIE).
    9-stage pipeline: requirements → architecture → domain modelling → API contract →
    security → implementation blueprint → test strategy → devops → technical review.
    Streamed as SSE.
    """
    _help_first3610(("the system", req.system))
    return agui_respond(request, _run_design_dev_stream(req), route="/api/v1/intelligence/design-dev", user=user)
