"""
AI Agent Swarm Orchestration — CEO delegates to specialised AI agents.

The AI CEO receives a task and autonomously delegates sub-tasks to the
appropriate C-Suite or domain agent, collects results, and synthesises
a unified response.

  POST /api/v1/swarm/delegate    — CEO delegates task to agent swarm
  POST /api/v1/swarm/cascade     — multi-level cascade (CEO → C-Suite → CoE)
  GET  /api/v1/swarm/agents      — list available agents and their capabilities
  GET  /api/v1/swarm/runs        — list recent swarm runs
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from agentic_core.config import data_path

from fastapi import APIRouter, HTTPException, Depends
from agentic_core.api._ai_provenance import reply_evidence as _reply_evidence   # W698: the level travels with the record
from agentic_core.api.operational_excellence import spans_run    # W847 (FU-1121)
# W505 (P2.6) - owner scoping on the cascade: a scope naming a VSB must belong to the principal.
from agentic_core.auth.core import get_current_user, request_owner_id
from pydantic import BaseModel

from agentic_core.ai.gateway import gateway
from agentic_core.organism.biobus import biobus
from agentic_core.vbs.quality import assure_delivery, gate_word

#  W676 - whether a quality-gate pass alone records a delivery's simulated tariff as revenue. False by the
#  Owner's ruling of 2026-10-12; the recording code below is kept, and True restores it exactly.
DELIVERY_EARNS_ON_GATE_PASS = False

router = APIRouter(prefix="/api/v1/swarm", tags=["agent-swarm"])

_RUNS_STORE = data_path("swarm_runs.json")


def _load_runs() -> list[dict]:
    """W1094 (FU-1273) - the delegations kept, read whole or refused (StoreUnavailable): a store that cannot be
    read is never taken for none."""
    from agentic_core.config import read_json_strict
    return [r for r in read_json_strict(_RUNS_STORE, [], expect=list) if isinstance(r, dict)][-50:]  # keep last 50


def _save_run(run: dict) -> None:
    """W1094 (FU-1273) - one delegation appended atomically, under the store's lock. A store that cannot be read
    whole is refused (StoreUnavailable), so what it held is never written over (W472)."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    with store_lock(_RUNS_STORE):
        runs = read_json_strict(_RUNS_STORE, [], expect=list)
        runs.append(run)
        atomic_write_json(_RUNS_STORE, runs[-50:])


# W491 (refutation) — the per-run agent bound, named once so the run card reports it instead of
# silently truncating the caller's list.
_MAX_AGENTS_PER_RUN = 4

_AGENTS: dict[str, dict] = {
    "CEO":      {"role": "Chief Executive Officer",   "expertise": "Strategic vision, decision-making, stakeholder alignment, final synthesis"},
    "CFO":      {"role": "Chief Financial Officer",   "expertise": "Financial modelling, budgeting, funding strategy, unit economics, risk"},
    "CTO":      {"role": "Chief Technology Officer",  "expertise": "Architecture, technology selection, build vs buy, technical roadmap, AI/ML"},
    "CMO":      {"role": "Chief Marketing Officer",   "expertise": "Brand, messaging, GTM strategy, demand generation, customer acquisition"},
    "COO":      {"role": "Chief Operating Officer",   "expertise": "Process design, operational efficiency, scaling, supply chain, KPIs"},
    "CLO":      {"role": "Chief Legal Officer",       "expertise": "Contracts, compliance, IP, regulatory, employment law, risk mitigation"},
    # Full specialist C-Suite per WHOLE_VISION §5 (each officer drives its own Centre of Excellence)
    "CSO":      {"role": "Chief Strategy Officer",    "expertise": "Strategy, competitive positioning, growth options, partnerships, market entry"},
    "CPO":      {"role": "Chief Product Officer",     "expertise": "Product vision, roadmap, UX, discovery, prioritisation, lifecycle"},
    "CIO":      {"role": "Chief Information Officer",  "expertise": "Information systems, data governance, security posture, knowledge management"},
    "Forecasting": {"role": "Chief Forecasting Officer", "expertise": "Demand/financial forecasting, scenario modelling, sensitivity analysis, planning assumptions"},
    "Policy":   {"role": "Chief Policy Officer",      "expertise": "Policy, ethics, regulatory strategy, standards, public affairs, governance alignment"},
    "science":  {"role": "Chief Science Officer",     "expertise": "Research methodology, evidence synthesis, R&D strategy, academic partnerships"},
    "care":     {"role": "Chief Care Officer",        "expertise": "Healthcare pathways, patient safety, clinical governance, NICE compliance"},
    "education":{"role": "Chief Learning Officer",    "expertise": "Curriculum design, pedagogy, learning outcomes, EdTech, accreditation"},
    "law":      {"role": "Legal Domain Expert",       "expertise": "Contract law, dispute resolution, legal document generation, jurisdiction advice"},
    #  W659 (ledger v15 FU-709) - the role advertised "Islamic jurisprudence". No AI on this platform gives a
    #  religious ruling; what the role may do is say so and point to people who can.
    "religion": {"role": "Faith-Community Affairs Advisor", "expertise": "Faith-community needs, interfaith relations, pointing to qualified scholars and certified bodies; gives NO religious ruling"},
}


@router.get("/agents")
async def list_agents():
    """Return all available AI agents with their capabilities."""
    return {
        "agents": [
            {"id": k, **v} for k, v in _AGENTS.items()
        ],
        "total": len(_AGENTS),
    }


@router.get("/runs")
async def list_runs(user: dict | None = Depends(get_current_user)):
    """Return the last 50 swarm orchestration runs. W1094 (FU-1273) - with sign-in on, a person's own; an
    administrator's are every one, and a run kept before W1094 names nobody, so it is an administrator's."""
    from agentic_core.auth.core import user_can_access
    from agentic_core.config import StoreUnavailable
    if user is not None and not isinstance(user, dict):
        user = None
    try:
        runs = _load_runs()
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=(
            f"{e}; the delegations kept could not be read, so none is listed")) from e
    runs = [r for r in runs if __import__("agentic_core.auth.owner_ids", fromlist=["may_reach"]).may_reach(user, r)]       # W2707 - by the account id
    return {"runs": list(reversed(runs)), "total": len(runs)}


class DelegateRequest(BaseModel):
    task: str
    agent_ids: list[str] = []  # empty = CEO chooses
    context: str = ""
    realm: str = "enterprise"
    domain: str = "general"


@router.post("/delegate")
async def delegate_task(req: DelegateRequest, user: dict | None = Depends(get_current_user)):
    """
    CEO receives task, decides which agents to engage, collects their responses,
    and synthesises a unified executive response.
    """
    #  W659 - a request for a religious ruling is refused at this door as it is at the engines', before anything runs
    from agentic_core.religious_domain.composed_text import refuse_faith_ruling
    refuse_faith_ruling(f"{req.task} {req.context}", "delegation")
    #  W1744 (M18; FU-1906 part b) - AN ASK FOR A RESERVED DOCUMENT IS ANSWERED WITH WHERE HELP IS, before anything runs: no run is kept
    from agentic_core.legal import specialist as _sp1744
    _help1744 = _sp1744.reserved_help(("the task", req.task), ("the context", req.context))
    if _help1744:
        return _sp1744.reserved_help_answer(_help1744, "ceo_synthesis", run_id=None, task=req.task,
                                            agents_engaged=[], agent_responses={})
    run_id = uuid.uuid4().hex[:10]
    start = time.perf_counter()
    #  W1094 (FU-1273) - the person this delegation is kept for: with sign-in on, the one signed in
    from agentic_core.auth.core import auth_enabled as _auth1094
    _owner1094 = user.get("username") if (_auth1094() and isinstance(user, dict)) else None

    biobus.fire_signal("cognitive", "swarm.delegate", f"CEO delegation: {req.task[:80]}", 0.7)

    # §5×§6 (W282) — /delegate joins the W268+ standard the cascade set: every call records
    # provenance + a real operational-excellence row, the synthesis is QMS-gated, and the run
    # registers its honest cognitive demand with the homeostatic controller.
    provenance: dict = {"posture": "in-house-first", "served_by": {}, "any_external": False, **_reply_evidence()}

    @spans_run("ai_call")          # W847 (FU-1121) - the model attempt inside is held
    async def _dq(prompt: str, agent: str) -> str:
        _t0 = time.perf_counter()
        #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): the delegated task, of the domain it names
        from agentic_core.ai import data_class as _dc1754
        with _dc1754.by_rule([req.domain], prompt):
            res = await gateway.query_meta(prompt, agent=agent, augment=False, owner_id=_owner1094,   # W1094
                                           user_text=(req.task or None))   # W640 - the person's own words
        sb = res.get("served_by", "native")
        provenance["served_by"][sb] = provenance["served_by"].get(sb, 0) + 1
        provenance["any_external"] = provenance["any_external"] or bool(res.get("is_external"))
        try:
            from agentic_core.api.operational_excellence import record_outcome
            record_outcome("ai_call", f"agent:{agent}", served_by=sb,
                           is_external=bool(res.get("is_external")),
                           duration_ms=int((time.perf_counter() - _t0) * 1000),
                           # W495 (FU-125, S7.3) - no quality gate assesses a single AI call, so
                           # this records that it PRODUCED output and claims no verdict
                           success=bool((res.get("output") or "").strip()),
                           quality_gate=None, ref=run_id)
        except Exception:
            pass
        return res.get("output", "")

    try:
        from agentic_core.ai.native.homeostasis import homeostasis
        #  W2501 (P12.2, FU-2139) - a delegation runs for its signed-in person and no entity
        homeo = homeostasis.assess(demand_nodes=2 + min(4, len(req.agent_ids or []) or 3),
                                   requested_parallel=1, owner_id=request_owner_id(user, None) or None)
    except Exception:
        homeo = None

    # Step 1: CEO decides which agents to engage (if not specified)
    agent_ids = req.agent_ids
    routing_source = "caller" if agent_ids else "router"   # W491 — who chose these agents
    if not agent_ids:
        routing_prompt = (
            f"You are the AI CEO. A task has been received:\n\"{req.task}\"\n"
            f"Domain: {req.domain}\nRealm: {req.realm}\n\n"
            f"Available agents: {', '.join(_AGENTS.keys())}\n\n"
            "Decide which 2-4 agents are best suited to address this task. "
            "Output ONLY a comma-separated list of agent IDs from the available list. No other text."
        )
        routing = await _dq(routing_prompt, "ceo_router")
        # W491 (sweep S11.11, C10) — THE ROUTER COULD NOT SELECT A C-SUITE ROLE. This lowercased each
        # returned id and tested it against the _AGENTS keys; eleven of the sixteen are capitalised
        # ('CEO'…'CIO', 'Forecasting', 'Policy'), so a router correctly answering "CFO, CTO" matched
        # nothing and the hard-coded fallback ran — while the run card named those two as the CEO's
        # choice. (Measured, not assumed: the five lower-case domain keys — science, care, education,
        # law, religion — DID match, so a domain answer routed correctly. The round's first version of
        # this comment claimed the fallback ran on EVERY run; its own refutation disproved that.)
        # Folded lookup, and the selection's source is recorded so the card can say who chose.
        _fold = {k.lower(): k for k in _AGENTS}
        agent_ids = [_fold[a] for a in (x.strip().lower() for x in routing.split(",")) if a in _fold]
        routing_source = "router" if agent_ids else "fallback"
        if not agent_ids:
            agent_ids = ["CFO", "CTO"]  # the default set, when the router names nothing usable

    # Step 2: Each agent processes the task (bounded — the bound is reported, never silent)
    agent_responses: dict[str, str] = {}
    for aid in agent_ids[:_MAX_AGENTS_PER_RUN]:   # the cap is named, and reported on the run card
        agent_info = _AGENTS.get(aid, _AGENTS.get(aid.upper(), {"role": aid, "expertise": "general expertise"}))
        agent_prompt = (
            f"You are the {agent_info['role']} of a Virtual Sovereign Business.\n"
            f"Your expertise: {agent_info['expertise']}\n\n"
            f"Task: {req.task}\n"
            f"Domain: {req.domain}\nRealm: {req.realm}\n"
            + (f"Context: {req.context}\n" if req.context else "")
            + "\nProvide your expert analysis and recommendations from your functional perspective. "
            "Be specific, actionable, and concise (aim for 200-400 words)."
        )
        response = await _dq(agent_prompt, f"swarm_{aid.lower()}")
        agent_responses[aid] = response

    # Step 3: CEO synthesises all responses
    synthesis_input = "\n\n".join(
        f"[{aid} — {_AGENTS.get(aid, {}).get('role', aid)}]\n{resp}"
        for aid, resp in agent_responses.items()
    )
    synthesis_prompt = (
        f"You are the AI CEO. Your {len(agent_responses)} specialist agents have reported on:\n"
        f'"{req.task}"\n\n'
        f"Agent Reports:\n{synthesis_input}\n\n"
        "Synthesise these into a unified CEO executive response:\n"
        "## Executive Decision\n"
        "## Key Insights from the C-Suite\n"
        "## Recommended Course of Action (prioritised)\n"
        "## Next Steps (numbered, owner assigned to role)\n"
        "## Risks and Mitigations\n\n"
        "Be decisive. Resolve any conflicting advice between agents."
    )
    synthesis = await _dq(synthesis_prompt, "ceo_synthesis")

    # §10 (W282) — the delegate synthesis is held to the same real QMS gate as the cascade.
    try:
        _qa = await assure_delivery(synthesis, ["Executive Decision", "Recommended Course of Action",
                                                "Next Steps"], label="delegate",
                                    served_by=provenance["served_by"])
        _quality = {k: _qa["quality"].get(k) for k in ("qms_gate_passed", "qms_basis", "delivery_coverage",
                                                       "qms_non_conformance_rate", "stub_found")}
    except Exception:
        _quality = {}

    run = {
        "run_id": run_id,
        "owner_id": _owner1094,
        "task": req.task,
        "domain": req.domain,
        "realm": req.realm,
        # W491 (refutation) — `agents_engaged: agent_ids` reported the caller's WHOLE list while the loop
        # above runs `agent_ids[:4]`: a caller passing twelve got a card naming twelve engaged agents when
        # four ran. What ran is what the responses were collected from.
        "agents_engaged": list(agent_responses.keys()),
        "agents_requested": list(agent_ids),
        "agents_not_run": [a for a in agent_ids if a not in agent_responses],
        "agents_engaged_basis": (f"{len(agent_responses)} of {len(agent_ids)} requested agent(s) ran; this "
                                 f"endpoint runs at most {_MAX_AGENTS_PER_RUN} per run"),
        # W491 (sweep S11.11, C10) — caller | router | fallback. The card named the default set as the
        # CEO's choice for every run whose router answered with a C-Suite role.
        "routing_source": routing_source,
        "agent_responses": agent_responses,
        "ceo_synthesis": synthesis,
        # §5×§6 (W282) — delegate now proves it runs on the owned fabric like the cascade.
        "ai_provenance": provenance,
        "quality": _quality,
        "homeostasis": homeo,
        "duration_ms": int((time.perf_counter() - start) * 1000),
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    from agentic_core.config import StoreUnavailable as _SU1094
    try:
        _save_run({k: v for k, v in run.items() if k != "agent_responses"})  # save compact version
        run["persistence"] = {"persisted": True}
    except _SU1094 as _e1094:
        #  W1094 (FU-1273) - said, never a silent loss and never a replaced store
        run["persistence"] = {"persisted": False, "reason": (
            f"{_e1094}; this delegation was not kept, and what the store held was left as it was")}
    biobus.record_operation("swarm_delegate", "swarm.delegate", success=True, payload=f"{len(agent_ids)} agents, {run['duration_ms']}ms")

    return run


class CascadeRequest(BaseModel):
    mission: str
    realm: str = "enterprise"
    domain: str = "general"
    coe_specialisms: list[str] = []
    # User design control of the org structure (§5): which specialist C-Suite officers to engage — each
    # drives its own CoE. Empty = a balanced default set. Choose from the _AGENTS C-Suite keys.
    csuite_roles: list[str] = []
    # §5 (W280) — the cascade SEES the living Business Plan: `scope` selects which plan (a vsb_id or
    # 'workstation') grounds the Chief/CEO tiers; an optional `objective_id` binds the run to one
    # objective — a QMS-PASSED run writes a review back and advances planned→in_progress (never
    # auto-done — W266 semantics).
    scope: str = "workstation"
    objective_id: str | None = None


#  ledger v17 R3.1 - True: an item the cascade did not propose is refused at curation (the marketplace's own
#  listing route is the door for an owner-authored offering). False: it is published, labelled as authored by
#  the curator and never as curated from the cascade. The Owner's to choose; True is the conservative one.
CURATE_ONLY_PROPOSED_ITEMS = True


#  W1093 (FU-1271) - A CASCADE RUN FOR AN ENTITY IS ITS OWNER'S. Its proposed offerings were curated by whoever named
#  the run, with the sales attributed to whatever entity the request named, and its run and its proposed catalogue
#  were listed to every signed-in person. A run for an entity is now read, listed and curated only by a person whose
#  entity it is (an administrator reads every one), and the others are answered as for a run that does not exist.
def _run_is_theirs(scope, user) -> bool:
    """Whether a cascade run's records are this person's. A run for the platform, or one that names no scope, is
    anyone's, as accepting a delivery reads it; a run for an entity is its owner's, and an administrator's when the
    entity has no owner or is not found (user_can_access). A scope of None is a run that is not found, so whose it
    is cannot be said: an administrator's. With sign-in off every run is the one person's."""
    from agentic_core.auth.core import user_can_access
    if scope is not None and str(scope) in ("", "workstation"):
        return True
    owner = None
    s = str(scope or "")
    if s and not any(c in s for c in ("/", "\\", "..")):
        try:
            from agentic_core.api.vsb import _load_vsb
            vsb = _load_vsb(s)
        except (OSError, ValueError):
            vsb = None
        if isinstance(vsb, dict):          # W2703 - an entity's owner is its account id
            from agentic_core.auth import owner_ids as _oi2703
            return _oi2703.may(user, vsb)
    #  review 2 of G08 (FU-2644) - a scope whose record cannot be read: a customer business's only under a grant
    from agentic_core.auth import owner_ids as _oi2644
    return user_can_access(user, owner) and _oi2644.listed(user, s)


def _run_scopes() -> tuple:
    """Each persisted cascade run's scope by its id, read tolerantly, and why the history was not read whole (None
    when it was): a run it does not hold is not found."""
    from agentic_core.config import read_json_reported
    rows, why = read_json_reported(data_path("org_cascade_runs.json"), [])
    return ({r.get("run_id"): str(r.get("business_plan_scope") or "")
             for r in (rows if isinstance(rows, list) else []) if isinstance(r, dict)}, why)


def _scoped(user) -> bool:
    """Whether a listing of runs is narrowed for this person: with sign-in on, for anyone but an administrator."""
    from agentic_core.auth.core import auth_enabled
    return auth_enabled() and isinstance(user, dict) and user.get("role") != "admin"


def _may_decide(scope, user) -> bool:
    """W1096 (FU-1272) - whether this person decides a cascade run's proposed catalogue, curating or declining it, as
    the one list names them (W1092): a run for an entity, its owner (W1093); a run for the platform, or one not found,
    an administrator; with sign-in off, the one person using this machine."""
    from agentic_core.auth.core import user_can_access
    if scope is not None and str(scope) in ("", "workstation"):
        return user_can_access(user, None)
    return _run_is_theirs(scope, user)


class CurateProposalRequest(BaseModel):
    item: str                       # the proposed item name to commercialise
    description: str = ""
    price_wst: float = 0.0
    vsb_id: str = ""                # attribute sales to this entity's economy (W293)
    curator: str = "owner"


@router.post("/catalogue/proposed/{run_id}/curate")
async def curate_proposed_item(run_id: str, req: CurateProposalRequest,
                               user: dict | None = Depends(get_current_user)):
    """§12×§13 (W294) — a cascade-PROPOSED offering is CURATED into the live marketplace by a
    deliberate human act (the cascade proposes, the Owner/user curates — never automatic): the
    listing text is §11-screened first (a FAIL blocks publication with the verdicts — user-authored
    commercial content is exactly where the screen must have teeth), then a real marketplace
    listing is created, VSB-attributed so sales feed the entity's economy (W293). Closes the
    §5→§13→§12 loop: delivery org proposes → curation publishes → sales fund the organism."""
    from agentic_core.config import StoreUnavailable as _SU, data_path as _dp, read_json_strict as _rjs, atomic_write_json as _awj
    store = _dp("proposed_catalogue.json")
    try:
        rows = _rjs(store, list, expect=list)                      # W472 (FU-053) — refused, never replaced
    except _SU as e:
        raise HTTPException(status_code=503, detail=f"{e}; nothing was curated")
    prop = next((p for p in rows if p.get("run_id") == run_id), None)
    if user is not None and not isinstance(user, dict):
        user = None
    from agentic_core.auth.core import request_owner_id
    #  W1093 (FU-1271) - a run for an entity proposed its offerings for that entity: a person whose entity it is not
    #  is answered as for a run that does not exist, so whether it exists is never said
    #  W1096 (FU-1272) - and a run for the platform, or one not found, is an administrator's to curate, as the one list
    #  names it
    if not prop or not _may_decide(_run_scopes()[0].get(run_id), user):
        raise HTTPException(status_code=404, detail=f"No proposed catalogue for run {run_id}.")
    from agentic_core.api.compliance import screen_compliance
    screen = screen_compliance(f"{req.item}. {req.description}")
    # W483 — an ESCALATION blocks curation exactly as the FAIL it replaced did. Curation publishes to
    # the marketplace, and a severe-harm or extractive term the lexicon cannot interpret is precisely
    # the case for a person to decide. The refusal says which it is, so the curator is not told a
    # keyword match is a violation.
    _esc = sorted({f"{v['framework']}:{d}" for v in (screen.get("verdicts") or [])
                   for d in (v.get("escalate") or [])})
    if screen["overall"] == "fail" or _esc:
        raise HTTPException(status_code=409, detail={
            "error": ("curation_blocked_by_compliance" if screen["overall"] == "fail"
                      else "curation_held_for_human_review"),
            "escalations": _esc,
            "note": (None if screen["overall"] == "fail" else
                     "a §11 word list matched a severe-harm or extractive term; it cannot read the "
                     "term's object, so this is held for a person to judge, not refused as a violation"),
            "verdicts": screen["verdicts"]})
    #  ledger v17 R3.1 - THE ITEM MUST BE ONE THE CASCADE PROPOSED. The handler checked that the run existed and
    #  nothing else, so any typed string was published as "Curated from cascade <id>" - from a floor-served
    #  cascade whose row says its bullets "are NOT filed as offerings" - and the row was flipped to "curated".
    _proposed = [str(i).strip() for i in (prop.get("items") or []) if str(i).strip()]
    _is_proposed = req.item.strip().lower() in {i.lower() for i in _proposed}
    if not _is_proposed and CURATE_ONLY_PROPOSED_ITEMS:
        raise HTTPException(status_code=409, detail={
            "error": "item_not_proposed_by_this_cascade",
            "proposal_status": prop.get("status"), "proposed_items": _proposed,
            "note": (f"cascade {run_id} "
                     + ("proposed nothing: " + str(prop.get("items_basis") or "its row holds no items")
                        if not _proposed else f"proposed {len(_proposed)} item(s) and this is not one of them")
                     + ". Nothing was published. An offering of your own is listed at POST "
                       "/api/v1/marketplace/listings, where it is not described as curated from a cascade")})
    from agentic_core.api.marketplace import CreateListingRequest, create_listing
    listing = await create_listing(CreateListingRequest(
        name=req.item[:80], description=req.description or (
            f"Curated from cascade {run_id}" if _is_proposed else
            f"Authored by the curator; cascade {run_id} did not propose it"),
        author=req.curator, category="Product", price_wst=max(0.0, float(req.price_wst)),
        creator_id=req.curator, vsb_id=req.vsb_id), user)   # W1093 (FU-1271): W311's check reads the curator
    prop.setdefault("curated" if _is_proposed else "owner_authored", []).append({
        "item": req.item, "listing_id": listing.get("id"),
        "by": request_owner_id(user, req.curator),   # W1093 (FU-1271) - with sign-in on, the person signed in
        "compliance_overall": screen["overall"],
        "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    if _is_proposed:                       # a row whose cascade proposed nothing is never called curated
        prop["status"] = "curated"
    _awj(store, rows)
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({"type": "catalogue.curated", "run_id": run_id, "item": req.item[:80],
                         "listing_id": listing.get("id"), "vsb_id": req.vsb_id,
                         "compliance": screen["overall"]})
    except Exception:
        pass
    return {"run_id": run_id, "listing": listing, "compliance": screen["overall"],
            "proposed_by_cascade": _is_proposed,
            "note": ("Curated by a deliberate act — the cascade proposes, never auto-publishes." if _is_proposed else
                     "Published as the curator's own offering: this cascade did not propose it.")}


class DeclineProposalRequest(BaseModel):
    reason: str = ""


@router.post("/catalogue/proposed/{run_id}/decline")
async def decline_proposed_catalogue(run_id: str, req: DeclineProposalRequest = DeclineProposalRequest(),
                                     user: dict | None = Depends(get_current_user)):
    """W1096 (FU-1272) - a person decides NOT to curate what a cascade proposed. Nothing recorded that decision, so a
    proposed catalogue stayed proposed, and on the one list, until one of its offerings was curated. The row is now
    held as declined, with who, when and why, and waits on nobody. The person who decides it declines it (as the one
    list names them: a run for an entity, its owner; for the platform, an administrator); anyone else is answered as
    for a run that does not exist. A row that is not proposed is not declined."""
    from agentic_core.auth.core import request_owner_id
    from agentic_core.config import (StoreUnavailable as _SU, atomic_write_json as _awj, data_path as _dp,
                                     read_json_strict as _rjs, store_lock as _lock)
    if user is not None and not isinstance(user, dict):
        user = None
    store = _dp("proposed_catalogue.json")
    with _lock(store):
        try:
            rows = _rjs(store, list, expect=list)
        except _SU as e:
            raise HTTPException(status_code=503, detail=f"{e}; nothing was declined")
        prop = next((p for p in rows if isinstance(p, dict) and p.get("run_id") == run_id), None)
        if not prop or not _may_decide(_run_scopes()[0].get(run_id), user):
            raise HTTPException(status_code=404, detail=f"No proposed catalogue for run {run_id}.")
        if prop.get("status") != "proposed":
            raise HTTPException(status_code=409, detail=(
                f"cascade {run_id}'s catalogue is {prop.get('status')}, not proposed, so there is nothing to decline"))
        prop["status"] = "declined"
        prop["declined"] = {"by": request_owner_id(user, "the operator of this single-user deployment"),
                            "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "reason": req.reason[:300]}
        _awj(store, rows)
    return {"run_id": run_id, "status": "declined", "declined": prop["declined"],
            "note": "Nothing was published, and the catalogue no longer waits on anyone."}


@router.get("/catalogue/proposed")
async def proposed_catalogue(limit: int = 10, user: dict | None = Depends(get_current_user)):
    """§5 (W282) — the offerings the org cascade has PROPOSED (parsed + persisted per run; the
    cascade proposes, the Owner curates into the real shipped-product catalog)."""
    from agentic_core.config import data_path as _dp, read_json_reported as _rjr
    rows, _why = _rjr(_dp("proposed_catalogue.json"), [])
    rows = rows if isinstance(rows, list) else []
    #  W1093 (FU-1271) - a cascade run for an entity proposed for that entity: listed only for a person whose it is
    if user is not None and not isinstance(user, dict):
        user = None
    _scopes, _runs_why = _run_scopes()
    rows = [r for r in rows if isinstance(r, dict) and _run_is_theirs(_scopes.get(r.get("run_id")), user)]
    if _runs_why and _scoped(user):
        _why = _why or (f"the cascade run history could not be read whole ({_runs_why}), so a proposal whose run "
                        f"it does not hold is listed only for an administrator")
    return {"proposed": list(reversed(rows[-max(1, min(int(limit), 50)):])),
            # W577 (FU-298) — a short list of what the cascade PROPOSED reads as the cascade having
            # proposed less. The Owner curates from this list, so an absence here is an offering that
            # silently never reaches curation.
            "store_incomplete": _why,
            "listing_is_incomplete": bool(_why),
            "listing_basis": ("the proposals this store could not be read whole are MISSING from this "
                              "list, so the cascade proposed at least these and possibly more"
                              if _why else ("every proposal the cascade has persisted for the platform or for an "
                                            "entity of yours" if _scoped(user) else
                                            "every proposal the cascade has persisted"))}


@router.get("/cascade/runs")
async def cascade_runs(limit: int = 10, user: dict | None = Depends(get_current_user)):
    """§5 (W268) — the persisted org-cascade run history (appraisals · Development Actions · measured
    quality · governance · provenance), newest first. The appraisal/development record survives the
    response, so the next cycle can be judged against it."""
    from agentic_core.config import data_path, read_json_reported
    rows, _why = read_json_reported(data_path("org_cascade_runs.json"), [])
    rows = rows if isinstance(rows, list) else []
    #  W1093 (FU-1271) - a run for an entity is its owner's: listed and counted only for them
    if user is not None and not isinstance(user, dict):
        user = None
    rows = [r for r in rows if isinstance(r, dict) and _run_is_theirs(str(r.get("business_plan_scope") or ""), user)]
    return {"runs": _with_acceptance(list(reversed(rows[-max(1, min(limit, 50)):]))), "total": len(rows),
            # W577 (FU-298) — `total` is the figure a reader takes as "how many cascades have run".
            "store_incomplete": _why,
            "total_is_incomplete": bool(_why),
            "total_basis": ("the runs this store could not be read whole are MISSING from this total, "
                            "so at least this many have run and possibly more"
                            if _why else ("every run persisted in the cascade history for the platform or for an "
                                          "entity of yours" if _scoped(user) else
                                          "every run persisted in the cascade history"))}


#  W851 (FU-1049) - A PERSON ACCEPTS A DELIVERY: who, when and which version, recorded once. What acceptance earns
#  follows the recommendation the Owner's standing instruction adopts: only an accepted contract's agreed amount is
#  earned (through the contract's own settlement), and a constant never is - so acceptance alone earns nothing.
_ACCEPTANCES_STORE = data_path("delivery_acceptances.json")
_ACCEPTANCE_EARNS = ("acceptance records that a person accepted this version of this delivery. By itself it earns "
                     "nothing: only an accepted contract's agreed amount is earned, through the contract's own "
                     "settlement, and a constant never is (FU-1049, the recommendation followed)")


def _acceptances() -> list:
    from agentic_core.config import read_json_strict
    rows = read_json_strict(_ACCEPTANCES_STORE, [], expect=list)
    return [r for r in rows if isinstance(r, dict)]


def _with_acceptance(runs: list) -> list:
    try:
        by_run = {a.get("run_id"): a for a in _acceptances()}
    except Exception as _e851:                       # noqa: BLE001 - said, never read as "nobody accepted"
        return [{**r, "acceptance": None,
                 "acceptance_basis": f"the acceptance record could not be read ({type(_e851).__name__})"} for r in runs]
    return [{**r, "acceptance": by_run.get(r.get("run_id"))} for r in runs]


class AcceptDeliveryRequest(BaseModel):
    delivery_sha256: str


@router.post("/cascade/runs/{run_id}/accept")
async def accept_delivery(run_id: str, req: AcceptDeliveryRequest,
                          user: dict | None = Depends(get_current_user)):
    """W851 (FU-1049) - accept THIS version of an entity's delivery. The entity's owner when sign-in is on; with
    sign-in off, whoever operates this single-user deployment, said to be unverified. Recorded once."""
    from agentic_core.config import read_json_strict, atomic_write_json, store_lock
    from agentic_core.auth.core import auth_enabled
    run = next((r for r in read_json_strict(data_path("org_cascade_runs.json"), [], expect=list)
                if isinstance(r, dict) and r.get("run_id") == run_id), None)
    if run is None:
        raise HTTPException(status_code=404, detail=f"no cascade run {run_id}")
    scope = str(run.get("business_plan_scope") or "")
    if not scope or scope == "workstation":
        raise HTTPException(status_code=409, detail=(
            "this run was scoped to the platform itself, not delivered to an entity, so there is nothing to accept"))
    if not _run_is_theirs(scope, user):               # F04 (W1974) - another's run answers as no run, naming nothing
        raise HTTPException(status_code=404, detail=f"no cascade run {run_id}")
    from agentic_core.api.economy import _require_economy_access
    _require_economy_access(scope, user)              # the entity's owner, under sign-in; 404 for anyone else
    if not run.get("delivery_sha256"):
        raise HTTPException(status_code=409, detail=(
            "this run recorded no version of its delivery (it ran before versions were kept), so an acceptance "
            "could not say which version was accepted"))
    if req.delivery_sha256 != run["delivery_sha256"]:
        raise HTTPException(status_code=409, detail=(
            "that is not the version this run delivered, so nothing was accepted"))
    signed = auth_enabled() and isinstance(user, dict) and user.get("username")
    with store_lock(_ACCEPTANCES_STORE):
        rows = _acceptances()
        prior = next((a for a in rows if a.get("run_id") == run_id), None)
        if prior:
            raise HTTPException(status_code=409, detail=(
                f"this delivery was already accepted by {prior.get('accepted_by')} at {prior.get('at')}"))
        rec = {"run_id": run_id, "scope": scope, "delivery_sha256": run["delivery_sha256"],
               "accepted_by": str(user["username"]) if signed else "the operator of this single-user deployment",
               "accepted_by_verified": bool(signed),
               "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "earned_wst": None, "earns_basis": _ACCEPTANCE_EARNS}
        rows.append(rec)
        atomic_write_json(_ACCEPTANCES_STORE, rows)
    return {"accepted": True, **rec}


#  W1209 (FU-1842) - THE CASCADE'S DEMAND AND ITS REQUEST, SAID ONCE: the roles it engages (known C-Suite officers
#  only, the CEO being the apex; when none is recognised, the default five), the honest demand of W278 (3 apex tiers +
#  an officer and its CoE per role + the optional CoEs + BTO, build and catalogue + 6 appraisals) and the parallelism
#  it asks the controller for (one officer pair per role, at most 4). cascade_orchestration runs on it, and the
#  fabric's preview projects the cascade's grant from it, so the preview cannot project a formula the run does not use.
_DEFAULT_CSUITE = ["CSO", "CFO", "CTO", "COO", "CLO"]

#  W1752 (FU-2044) - WHOSE CASCADE A ROUTE RUNS IN CODE. An entity's repository cascade (vsb.run_repo_cascade), a
#  contract delivery (economy.deliver_contract) and a composition's org cascade (resource_fabric.run_composition) call
#  cascade_orchestration holding the signed-in person, and pass no user (W829: a call from code is read as nobody, so
#  no access check is skipped or widened). Each now names that person for the ledger write only, through this context
#  variable, set around the call by cascade_for(user): a value no HTTP request can set, and a call the test doubles
#  that stand in for cascade_orchestration(req) take unchanged. The event is stamped as that person's (actor_verified),
#  read back to them and to an administrator; a cascade that holds no person says "in-process, no account".
import contextlib as _ctx1752
import contextvars as _cv1752
_CASCADE_FOR1752: "_cv1752.ContextVar[Optional[dict]]" = _cv1752.ContextVar("w1752_cascade_for", default=None)


def _auth1752() -> bool:
    from agentic_core.auth.core import auth_enabled
    return auth_enabled()
NO_ACCOUNT1752 = "in-process, no account"


@_ctx1752.contextmanager
def cascade_for(user):
    """W1752 - name `user` (a signed-in person's record, or anything else for none) as whose cascade the calls inside
    this block write to the provenance ledger."""
    tok = _CASCADE_FOR1752.set(user if isinstance(user, dict) else None)
    try:
        yield
    finally:
        _CASCADE_FOR1752.reset(tok)


def cascade_demand(csuite_roles, coe_specialisms) -> tuple:
    """(roles, demand_nodes, requested_parallel) for a cascade asked for these C-Suite roles and CoE specialisms."""
    roles = ([r for r in (csuite_roles or _DEFAULT_CSUITE) if r in _AGENTS and r != "CEO"] or list(_DEFAULT_CSUITE))[:9]
    demand = 3 + 2 * len(roles) + len((coe_specialisms or [])[:3]) + 3 + 6
    return roles, demand, min(4, len(roles))


def _entity_work2501(fn):
    """W2501 (P12.2, FU-2168) - a cascade scoped to an entity is that entity's work for the fair-use ceiling from its
    first call (economy.usage.entity_work), not only where its run is recorded. A scope the cascade refuses runs
    nothing, so the mark reaches no call."""
    import functools

    @functools.wraps(fn)
    async def _inner(req, *a, **k):
        from agentic_core.economy import usage as _u2501
        _scope = getattr(req, "scope", None)
        with _u2501.entity_work(_scope if _scope and _scope != "workstation" else None):
            return await fn(req, *a, **k)
    return _inner


@router.post("/cascade")
@_entity_work2501
async def cascade_orchestration(req: CascadeRequest,
                               user: dict | None = Depends(get_current_user)):
    """
    Full VSB org cascade, apex → operational delivery, every tier run on Workstation's OWN native
    fabric with proven in-house provenance:
      Chief of the Board (the founder's standing charter and last instructions — no twin model is
      trained; §17.4 Mode 2 is planned, P3.4) → Board of Directors → AI CEO → C-Suite →
      Centres of Excellence → Business Transformation Office → Build-to-Order (operational delivery
      resources) → Products/Services catalogue.
    """
    #  W659 (ledger v15) - a mission that asks for a religious ruling is refused before anything runs: the roster
    #  carried a jurisprudence role and nothing between the request and the tiers asked what was being asked.
    from agentic_core.religious_domain.composed_text import refuse_faith_ruling as _refuse_ruling659
    _refuse_ruling659(req.mission, "mission")
    #  W1744 (M18; FU-1906 part b) - AN ASK FOR A RESERVED DOCUMENT IS ANSWERED WITH WHERE HELP IS, before anything runs: a route's
    #  call only (an in-code cascade passes no user, W829, and carries an entity's own mission)
    if user is None or isinstance(user, dict):
        from agentic_core.legal import specialist as _sp1744
        _help1744 = _sp1744.reserved_help(("the mission", req.mission))
        if _help1744:
            return _sp1744.reserved_help_answer(_help1744, "final", run_id=None, mission=req.mission)
    run_id = uuid.uuid4().hex[:10]
    start = time.perf_counter()
    # W452 (P1.4) — a cascade scoped to a VSB consults its Mode 3 review gates before a single
    # tier runs: a pending or rejected human review is a 409 with the gate named.
    #  W829 (FU-1118) - an INTERNAL call (a VSB's repository cascade, a contract delivery, a composition's org
    #  cascade) passes no user, so `user` is FastAPI's Depends marker, not a person: it is read as nobody, as
    #  _require_vsb_access reads it. Under sign-in the scope check below called .get on the marker and raised; the
    #  outer route has already checked access.
    if user is not None and not isinstance(user, dict):
        user = None
    _gated_vsb = None             # W829 (FU-1118) - read again below: whose work the tier calls are
    if req.scope and req.scope != "workstation":
        from agentic_core.api.vsb import _load_vsb as _gate_load, _refuse_gated
        _gated_vsb = _gate_load(req.scope)
        if _gated_vsb:
            _refuse_gated(_gated_vsb, "cascade")
            # W505 (P2.6) — OWNER SCOPING. The gate above refuses a VSB whose human review is pending; it
            # says nothing about WHOSE VSB this is. A cascade writes objectives into this scope's living
            # business plan and records revenue and cost against it, so a client-supplied scope let an
            # authenticated caller drive another tenant's plan and ledger. Inert in single-user mode, where
            # there is no principal to compare against.
            #  W1075 - refused as NOT FOUND, naming nobody: the 403 named the entity's owner to whoever asked, and an
            #  administrator was refused another person's entity although user_can_access lets them reach it
            from agentic_core.api.vsb import names_anothers_entity
            if names_anothers_entity(req.scope, user):
                raise HTTPException(status_code=404, detail=(
                    f"No entity {req.scope} was found, so no cascade was run for it."))

    #  W829 (FU-1118) - WHOSE WORK THE TIER CALLS ARE, for the work budget (S18.6). A cascade scoped to a VSB is that
    #  entity's work, so its tier calls are booked to the VSB under its registered owner, whoever called: a VSB's own
    #  repository cascade and a contract delivery call this holding no user, and under sign-in the check above runs
    #  a scoped cascade only for its owner. An unscoped cascade, or a VSB with no registered owner, books to the
    #  caller when one is known, else to the platform total alone (W743: an owner is never guessed). The memory
    #  layer still receives the caller's identity.
    _book_vsb829 = req.scope if _gated_vsb else None
    _book_owner829 = (_gated_vsb.get("owner_id") or None) if _gated_vsb else None

    biobus.fire_signal("cognitive", "swarm.cascade", f"CEO cascade: {req.mission[:80]}", 0.8)

    # §8→§6 (W278): the cascade's cognitive demand is reported HONESTLY (3 apex tiers + officer+CoE
    # per selected role + optional CoEs + BTO/build/catalogue + 6 appraisals ≈ 22 calls, not 8), and
    # the homeostatic posture is BEHAVIORAL, not advisory: under granted headroom the C-Suite
    # officer+CoE pairs run CONCURRENTLY (bounded by the granted parallelism); under a protective
    # posture (granted 1) the run stays fully sequential — the organism's state genuinely shapes
    # how the organisation works. Fail-closed (W742): a controller that cannot answer grants 1, as below.
    #  W1209 (FU-1842) - the roles, the demand and the request from cascade_demand, which the fabric preview reads too
    _sel_probe, _honest_demand, _requested1209 = cascade_demand(req.csuite_roles, req.coe_specialisms)
    try:
        from agentic_core.ai.native.homeostasis import homeostasis
        #  W2501 (P12.2, FU-2139) - the cascade's chain: the entity it is scoped to, under its registered owner
        homeo = homeostasis.assess(demand_nodes=_honest_demand, requested_parallel=_requested1209,
                                   owner_id=_book_owner829 or request_owner_id(user, None) or None,
                                   vsb_id=_book_vsb829)
    except Exception:
        homeo = None
    _granted = max(1, int((homeo or {}).get("max_parallel", 1)))
    homeostasis_adaptation = {"demand_nodes_reported": _honest_demand,
                              "granted_parallel": _granted,
                              "csuite_concurrent": _granted > 1}

    # In-house-first AI with provenance — the whole CEO→C-Suite→CoE cascade records which OWNED
    # resource served each tier (proves the org cascade runs on Workstation's own fabric).
    provenance: dict = {"posture": "in-house-first", "served_by": {}, "any_external": False, **_reply_evidence()}

    # §5 DEVELOP (W269) — the PREVIOUS cycle's Development Actions are APPLIED this cycle: each tier's
    # prompt carries the development action its managing tier set last run (persisted by the appraisal
    # pass below), closing the "each tier manages, appraises and DEVELOPS the tier below" loop
    # cycle-over-cycle. Development Actions previously had zero consumers.
    from agentic_core.config import StoreUnavailable, atomic_write_json, data_path, read_json_strict, store_lock
    _DEV_STORE = data_path("tier_development.json")
    _tier_stores_error: str | None = None
    _persistence: dict = {}                                  # W472 — every store this run files, and whether it did
    try:
        _prior_dev: dict = read_json_strict(_DEV_STORE, dict, expect=dict)    # W472 (FU-053)
    except StoreUnavailable as _e:
        _prior_dev, _tier_stores_error = {}, str(_e)
    development_applied: dict = {}

    # §5 (W281) — persistent tier IDENTITY: each tier accumulates a record across cascades (runs
    # served + its manager's last appraisal), so officers/CoEs/BTO are no longer re-prompted from
    # scratch — "lead and develop their specialised resources" holds OVER TIME. Deterministic
    # accumulation of real run data; no extra AI calls.
    _IDENT_STORE = data_path("tier_identity.json")
    try:
        _tier_ident: dict = read_json_strict(_IDENT_STORE, dict, expect=dict)   # W472 (FU-053)
    except StoreUnavailable as _e:
        _tier_ident, _tier_stores_error = {}, (_tier_stores_error or str(_e))
    tier_identity_applied: dict = {}

    def _dev_for(appraisal_key: str, manager_label: str) -> str:
        rec = _prior_dev.get(appraisal_key) or {}
        action = str(rec.get("action") or "").strip()
        dev_txt = ""
        if action:
            development_applied[appraisal_key] = rec.get("run_id")
            dev_txt = (f"\n\nDEVELOPMENT ACTION from your managing tier ({manager_label}), set after the "
                       f"previous cycle's appraisal — apply it in this response:\n{action[:500]}")
        ident = _tier_ident.get(appraisal_key) or {}
        id_txt = ""
        if ident.get("runs"):
            tier_identity_applied[appraisal_key] = ident["runs"]
            id_txt = (f"\n\nYOUR TIER IDENTITY (persistent — you have served {ident['runs']} cascade "
                      f"runs; your managing tier's last appraisal of your work): "
                      f"{str(ident.get('last_appraisal', ''))[:220]}")
        return dev_txt + id_txt

    _served_by_agent: dict = {}

    @spans_run("ai_call")          # W847 (FU-1121) - the model attempt inside is held
    async def _q(prompt: str, agent: str) -> str:
        _qt0 = time.perf_counter()
        # §17.5 invariant 1 (W343, FU-276) — the caller's identity reaches the memory layer, or what
        # they asked for is stored where even they cannot recall it. `user` is in scope here by
        # closure from cascade_orchestration; the identical call in _dq() threads the person delegate_task()
        # reads (W1094), so a delegation's exchange is kept where its person can recall it too.
        _owner_id = user.get("username") if isinstance(user, dict) else None
        #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): the cascade's mission and tiers, of its scope's entity and domain
        from agentic_core.ai import data_class as _dc1754
        with _dc1754.by_rule([_dc1754.entity_domain(req.scope), req.domain], prompt):
            res = await gateway.query_meta(prompt, agent=agent, augment=False, owner_id=_owner_id,
                                           user_text=(req.mission or None))   # W640 - the person's own words
        sb = res.get("served_by", "native")
        provenance["served_by"][sb] = provenance["served_by"].get(sb, 0) + 1
        provenance["any_external"] = provenance["any_external"] or bool(res.get("is_external"))
        _served_by_agent[agent] = sb      # W615 — who served EACH tier, so a floor tier's text is not filed as content
        # §5 (W268) — every tier call accrues a REAL operational-excellence row, so appraisals (and
        # the learning loop) judge against measured outcomes, not just same-run prose. Best-effort.
        try:
            from agentic_core.api.operational_excellence import record_outcome
            record_outcome("ai_call", f"agent:{agent}", served_by=sb,
                           is_external=bool(res.get("is_external")),
                           duration_ms=int((time.perf_counter() - _qt0) * 1000),
                           owner_id=(_book_owner829 or _owner_id),     # S18.6 (W743); the VSB's, W829
                           vsb_id=_book_vsb829,                         # W829 (FU-1118) - the scope's VSB
                           # W495 (FU-125, S7.3) - no quality gate assesses a single AI call, so
                           # this records that it PRODUCED output and claims no verdict
                           success=bool((res.get("output") or "").strip()),
                           quality_gate=None, ref=run_id)
        except Exception:
            pass
        return res.get("output", "")

    # Tier 0a: Chief of the Board of Directors (the Owner's digital twin) — the founding mandate
    # §5 (W280) — the Chief OWNS the living Business Plan and now actually SEES it: the scoped
    # plan's REAL objectives (and the bound objective, when given) ground the apex tiers. Honest:
    # read from the plan store; an unreadable plan yields no context, never an invented one.
    _plan_ctx = ""
    try:
        from agentic_core.api.business_plan import _load as _bp_load
        _objs = (_bp_load(req.scope) or {}).get("objectives", [])
        if _objs:
            _by: dict = {}
            for _o in _objs:
                _by[_o.get("status", "?")] = _by.get(_o.get("status", "?"), 0) + 1
            _open = [o for o in _objs if o.get("status") in ("planned", "in_progress")][:5]
            _lines = "\n".join(f"- [{o.get('status')}] {o.get('title')} (KPI: {o.get('kpi', '—')})"
                               for o in _open)
            _bound = (next((o for o in _objs if o.get("id") == req.objective_id), None)
                      if req.objective_id else None)
            _plan_ctx = (f"\nTHE LIVING BUSINESS PLAN you own (scope '{req.scope}', objectives by "
                         f"status {_by}) — its open objectives:\n{_lines}\n"
                         + (f"THIS RUN DELIVERS objective {_bound.get('id')}: {_bound.get('title')} "
                            f"(KPI: {_bound.get('kpi', '—')})\n" if _bound else "")
                         + "Direct the organisation to ADVANCE this plan — cite objectives where relevant.\n")
    except Exception:
        _plan_ctx = ""

    # §5 (W281) — the cascade's Chief reasons AS the founder's lived record, not a generic twin.
    try:
        from agentic_core.api.board import founder_profile as _founder_profile
        _founder_ctx = _founder_profile(req.scope)      # W661 (ledger v15 FU-708) - this entity's Chief, this entity's record
    except Exception:
        _founder_ctx = ""
    chief_prompt = (
        f"You are the Chief of the Board of Directors — the founder's standing charter (no trained "
        f"model of them exists) and the apex of "
        f"this VSB's governance. A mission has been raised.\n"
        #  W631 (FU-554) - the mission travels as a LABELLED field on its own line, so the floor reads it as the
        #  subject; an unlabelled quoted line left the Chief level composed over an empty request
        f"Mission: {req.mission}\n"
        f"Domain: {req.domain}\nRealm: {req.realm}\n{_founder_ctx}{_plan_ctx}\n"
        "You own the living Business Plan and deliver it via Strategy and a living Roadmap. Set the "
        "Founding Mandate the Board and whole organisation must serve:\n"
        "## Intent & Values (why this matters; the non-negotiable principles — ethical, beneficent)\n"
        "## Strategic North Star (the outcome that defines success)\n"
        "## Strategy (how we will win — the approach the Board turns into action)\n"
        "## Living Roadmap (time-phased milestones — now / next / later, each with the outcome it lands)\n"
        "## Boundaries (what we will NOT do)\n"
        "## Mandate to the Board (what you direct the Board to govern, action-plan, and approve)\n"
        "Speak with founder-level conviction and care."
    )
    chief_mandate = await _q(chief_prompt, "cascade_chief")

    # Tier 0b: Board of Directors — governance resolution on the Chief's mandate
    board_prompt = (
        "You are the Board of Directors of this VSB. The Chief of the Board (the founder's standing "
        "charter, not a trained twin) "
        f"has issued this Founding Mandate:\n\n{chief_mandate[:600]}\n\n"
        f"Mission: {req.mission}\nDomain: {req.domain}\n\n"
        "Receive the Chief's strategy and deliver it through Action Planning with timelines, resourced "
        "tasks and project management, then delegate to the AI CEO:\n"
        "## Resolution (approve / approve-with-conditions, with reasons)\n"
        "## Governance Guardrails (risk, compliance, ethics the executive must honour)\n"
        "## Action Plan (the resolution turned into delivery: numbered tasks, each with an owner-role, a "
        "timeline, and the resource it needs — i.e. real project management)\n"
        "## Authority Delegated to the AI CEO (scope + accountabilities)\n"
        "## Board-level Success Criteria"
    )
    board_resolution = await _q(board_prompt + _dev_for("chief_appraises_board", "Chief of the Board"), "cascade_board")

    # Tier 1: AI CEO — executes under the Board's resolution
    ceo_prompt = (
        f"You are the AI CEO of a VSB, accountable to the Board. The Board has resolved:\n\n"
        f"{board_resolution[:600]}\n\n"
        f"Mission: {req.mission}\nDomain: {req.domain}\nRealm: {req.realm}\n{_plan_ctx}\n"   # W631 (FU-555)
        "Issue a CEO Mission Directive that honours the Board's guardrails:\n"
        "## Mission Statement (what we are achieving and why)\n"
        "## Strategic Priorities (top 3)\n"
        "## C-Suite Assignments (which executive owns which priority)\n"
        "## Success Metrics (3 measurable outcomes)\n"
        "## Timeline\n"
        "Be decisive and inspiring. This directive will cascade to your entire executive team."
    )
    ceo_directive = await _q(ceo_prompt + _dev_for("board_appraises_ceo", "Board of Directors"), "cascade_ceo")

    # Level 2: the specialist C-Suite (§5) — user-reconfigurable (req.csuite_roles); each officer leads
    # AND develops its own Centre of Excellence (the §5 "each drives their CoE" linkage). Empty selection
    # → a balanced default set; only known C-Suite roles are engaged (CEO is the apex, not in the set).
    _CSUITE_POOL = ["CSO", "CFO", "CTO", "CPO", "COO", "CIO", "CLO", "Forecasting", "Policy"]
    selected = _sel_probe[:9]
    #  W660 (ledger v15 FU-715) - WHAT WAS ASKED FOR AND DID NOT RUN, WITH THE REASON. A role outside the fixed
    #  officers was filtered away above and the answer named only the ones that ran; and when NONE was
    #  recognised the default set ran with nothing saying the request had been replaced.
    _roles_requested = [str(r) for r in (req.csuite_roles or [])]
    _roles_not_run = [{"role": r, "why": ("the CEO is the apex of the cascade and is not engaged as a C-Suite officer"
                                          if r == "CEO" else
                                          "not one of the officers this cascade can engage" if r not in _AGENTS else
                                          "beyond the nine officers one cascade engages")}
                      for r in _roles_requested if r not in selected]
    _roles_defaulted = bool(_roles_requested) and not any(r in selected for r in _roles_requested)
    csuite_responses: dict[str, str] = {}
    coe_responses: dict[str, str] = {}

    async def _run_officer(role: str) -> tuple:
        agent_info = _AGENTS[role]
        prompt = (
            f"You are the {agent_info['role']}. Your CEO has issued the following directive:\n\n"
            f"{ceo_directive[:600]}\n\n"
            f"Mission: {req.mission}\nDomain: {req.domain}\n\n"
            "Provide your functional plan (150-250 words):\n"
            "## Your Workstream\n"
            "## Key Actions (numbered, this month)\n"
            "## Resources Required\n"
            "## Metrics You Own\n"
            "## Your Centre of Excellence (the specialist team/capability you stand up and develop)"
        )
        cs = await _q(prompt + _dev_for("ceo_appraises_csuite", "AI CEO"), f"cascade_{role.lower()}")
        # That officer DRIVES its CoE — specialist functional + operational delivery for its workstream.
        coe_prompt = (
            f"You are the Head of the Centre of Excellence reporting to the {agent_info['role']} "
            f"({agent_info['expertise']}). Your officer's plan:\n{cs[:400]}\n\n"
            f"Mission: {req.mission}\nDomain: {req.domain}\n\n"
            "Deliver your CoE contribution (100-150 words):\n"
            "## Specialist Capability Applied\n## Operational Delivery (what your team produces)\n"
            "## Standards & Best Practice Enforced"
        )
        coe = await _q(coe_prompt + _dev_for("csuite_appraises_coe", "your C-Suite officer"), f"cascade_coe_{role.lower()}")
        return role, cs, coe

    if _granted > 1:
        # §8 headroom granted → the officer+CoE pairs run CONCURRENTLY, bounded by the grant.
        import asyncio as _aio
        _sem = _aio.Semaphore(_granted)

        async def _bounded(role: str) -> tuple:
            async with _sem:
                return await _run_officer(role)
        for role, cs, coe in await _aio.gather(*[_bounded(r) for r in selected]):
            csuite_responses[role] = cs
            coe_responses[f"{role} CoE"] = coe
    else:
        # protective posture → fully sequential (the organism's state shapes the org's tempo)
        for role in selected:
            _r, cs, coe = await _run_officer(role)
            csuite_responses[role] = cs
            coe_responses[f"{role} CoE"] = coe
    # Optional additional domain CoEs the user explicitly requested (beyond the per-officer CoEs).
    for specialism in (req.coe_specialisms or [])[:3]:
        prompt = (
            f"You are the Head of the {specialism.title()} Centre of Excellence (CoE). "
            f"The C-Suite has initiated this mission:\n\"{req.mission}\"\n\n"
            "Provide your CoE contribution (100-150 words):\n"
            "## CoE Expertise Applied\n## Specialist Support Offered\n## Standards and Best Practice Input"
        )
        coe_responses[specialism] = await _q(prompt, f"cascade_coe_{specialism}")

    # Tier 4: Business Transformation Office — turns strategy + CoE input into a transformation programme
    bto_prompt = (
        "You are the Business Transformation Office (BTO) of this VSB. The CEO directive and the Centres "
        f"of Excellence have shaped the approach for this mission:\n\"{req.mission}\"\n\n"
        f"CEO directive (extract):\n{ceo_directive[:400]}\n\n"
        "Define the Transformation Programme that converts strategy into delivery:\n"
        "## Workstreams (the transformation initiatives, sequenced)\n"
        "## Operating Model Changes (capabilities, processes, roles to stand up)\n"
        "## Delivery Roadmap (phases with milestones)\n"
        "## Dependencies & Risks\n"
        "## Handover to Build-to-Order (what the delivery engine must produce)"
    )
    bto_programme = await _q(bto_prompt + _dev_for("ceo_appraises_bto", "AI CEO"), "cascade_bto")

    # ── §5×§7 (W272) — the BTO REQUISITIONS the Resource Fabric for real: the deterministic W263
    # word-overlap matcher (no AI, no guessing — the match reason IS the overlap) over the mission +
    # the BTO's own programme selects up to TWO light, bounded, side-effect-free resources, and their REAL
    # handlers are invoked in-process as part of this cascade. W491 (FU-159): what comes back is NOT all of
    # one kind — eight of the twelve eligible resources only read platform state that was already there, so
    # each requisition carries the `kind` the fabric choke point stamped, and the reads are handed to
    # Build-to-Order as conditions to plan around, never as work done for this mission. Fail-soft: a
    # resource error never breaks the cascade.
    fabric_requisitions: list = []
    try:
        import re as _re2
        from agentic_core.api.resource_fabric import (_BY_ID as _FABRIC_BY_ID, _run_real_resource,
                                                      _OUTCOME_PHRASE as _FAB_OUTCOME_PHRASE)
        _OUTCOME_RAISED = _FAB_OUTCOME_PHRASE["raised"]
        from agentic_core.ai.native.orchestrator import NativeOrchestrator as _NO
        _low = f" {req.mission.lower()} {bto_programme.lower()[:2000]} "
        _scored = []
        for _rid in _NO._TREE_FABRIC_ALLOWED:
            _r = _FABRIC_BY_ID.get(_rid)
            if not _r:
                continue
            _words: set = set()
            for _cap in (_r.get("capabilities") or []):
                _words.update(_re2.findall(r"[a-z]{5,}", str(_cap).lower()))
            _words.update(_re2.findall(r"[a-z]{5,}", str(_r.get("name", "")).lower()))
            _hits = sum(1 for _w in _words if _w in _low)
            if _hits >= 2:
                _scored.append((_hits, _rid))
        # W491 (refutation) — a requisition whose handler RAISED used to be dropped here entirely, so the
        # summary's "requisitioned" count covered only the survivors while its basis claimed to cover the
        # resources this cascade requisitioned, and a cascade where both selected resources raised told the
        # managing tiers "none matched" — positively false, and fed into the appraisal chain. Every selected
        # resource is now recorded with the outcome it had.
        for _hits, _rid in sorted(_scored, reverse=True)[:2]:
            try:
                _fr = await _run_real_resource(_rid, {}, req.mission, req.domain)
            except Exception as _fe:
                _fr = {"resource": _rid, "error": f"{type(_fe).__name__}: {str(_fe)[:140]}",
                       "outcome": "raised", "outcome_phrase": _OUTCOME_RAISED, "kind": None}
            if not _fr:
                _fr = {"resource": _rid, "error": "the handler returned nothing",
                       "outcome": "raised", "outcome_phrase": _OUTCOME_RAISED, "kind": None}
            fabric_requisitions.append({
                "resource": _rid, "kind": _fr.get("kind"), "kind_phrase": _fr.get("kind_phrase"),
                "outcome": _fr.get("outcome"), "outcome_phrase": _fr.get("outcome_phrase"),
                "error": _fr.get("error"), "side_effect": _fr.get("side_effect"),
                "endpoint": _fr.get("endpoint"), "invocation": _fr.get("invocation"),
                "match_hits": _hits, "output": str(_fr.get("output", ""))[:400],
            })
    except Exception:
        pass
    _fabric_ctx = ""
    if fabric_requisitions:
        # W491 (refutation) — these split on `kind` (what a resource IS), so a requisition that RAISED
        # was handed to Build-to-Order as a read. They split on `outcome` (what happened).
        _ran = [f for f in fabric_requisitions if f.get("outcome") == "produced"]
        _read = [f for f in fabric_requisitions
                 if f.get("outcome") in ("read", "assessed", "specified")]
        _failed = [f for f in fabric_requisitions
                   if f.get("outcome") in ("raised", "no_calls_ran") or f.get("error")]
        _declined = [f for f in fabric_requisitions if f.get("outcome") in ("refused", "withheld")]
        _lines: list = []
        if _declined:
            #  a form that refused, or whose answer was withheld, gave NOTHING to assemble - and the plan must
            #  not write what the form declined to
            _lines.append("Forms that REFUSED or WITHHELD their answer - there is nothing from them to assemble, "
                          "and you must not write what they declined to: "
                          + "; ".join(f"{f.get('resource')} ({f.get('outcome')})" for f in _declined))
        if _ran:
            _lines.append("Facilities that RAN for this mission — real outputs, assemble your plan FROM "
                          "them and cite them:")
            _lines += [f"- [fabric:{f['resource']} · {f['endpoint']}] {f['output'][:280]}" for f in _ran]
        if _read:
            _lines.append("Platform state READ — already there before this mission; treat as conditions "
                          "to plan around, NOT as work performed for it:")
            _lines += [f"- [fabric:{f['resource']} · {f['kind_phrase']}] {f['output'][:280]}" for f in _read]
        if _failed:
            _lines.append("Requisitioned and FAILED — no output exists for these; do not cite them "
                          "and do not assume the capability was exercised:")
            _lines += [f"- [fabric:{f['resource']} — {f.get('outcome_phrase') or 'failed'}]" for f in _failed]
        _fabric_ctx = "\nResource-Fabric requisitions:\n" + "\n".join(_lines) + "\n"

    # Tier 5: Build-to-Order — operational delivery: assemble delivery resources + a work breakdown
    build_prompt = (
        "You are the Build-to-Order (BTO) operational delivery engine of this VSB. You receive this "
        f"transformation programme:\n\n{bto_programme[:500]}\n\n"
        f"Mission: {req.mission}\nDomain: {req.domain}\n{_fabric_ctx}\n"
        "Produce the Operational Delivery Plan:\n"
        "## Operational Delivery Resources (the engines/reactors/factories/labs/teams + digital "
        "resources to assemble from the Resource Fabric, and how they combine)\n"
        "## Work Breakdown (build order, owners, sequence)\n"
        "## Quality Gates & Acceptance Criteria\n"
        "## Go-Live & Operations (how it runs once delivered)"
    )
    build_to_order = await _q(build_prompt + _dev_for("bto_appraises_build", "Business Transformation Office"), "cascade_build_to_order")

    # Products / Services catalogue — what Build-to-Order will actually deliver to customers
    catalogue_prompt = (
        "You are the Build-to-Order delivery engine compiling the customer-facing Products & Services "
        f"Catalogue for this venture.\nMission: {req.mission}\nDomain: {req.domain}\n\n"
        "List 4-8 concrete products/services this VSB will deliver. For EACH item give:\n"
        "- Name\n- One-line description (the value to the customer)\n- Type (product | service)\n"
        "- Primary delivery resource(s) that produce it\n"
        "Be specific and realistic to the mission and domain; do not invent metrics or guarantees."
    )
    products_services_catalogue = await _q(catalogue_prompt, "cascade_catalogue")

    # §5 (W282) — the Products/Services catalogue LANDS instead of terminating in prose: item names
    # are parsed deterministically and persisted as PROPOSED offerings (`proposed_catalogue.json`,
    # queryable at GET /swarm/catalogue/proposed). The cascade PROPOSES — publishing into the real
    # shipped-product catalog stays a deliberate curation decision, never automatic. Honest:
    # unparseable output persists as raw text with zero items.
    catalogue_items: list = []
    try:
        import re as _re4
        for _m in _re4.finditer(r"(?:^|\n)\s*(?:[-*•]|\d+[.)])\s*(?:\*\*)?\s*(?:Name:?\s*)?"
                                r"([A-Z][^\n|*:]{2,70})", products_services_catalogue):
            _nm = _m.group(1).strip().rstrip(":").strip()
            if _nm and not _nm.lower().startswith(("one-line", "type (", "primary", "be specific", "list ")):
                catalogue_items.append(_nm)
        catalogue_items = list(dict.fromkeys(catalogue_items))[:8]
        #  W615 (FU-490, M1 v8 R3.3) — A FLOOR-SERVED CATALOGUE PROPOSES NOTHING. The bullet regex ran over
        #  whatever served the tier, so the floor's generic "Next steps" were filed as proposed offerings a
        #  curator could price and publish. The floor composes headings over the request; it does not design
        #  an offering. The raw text is still kept, and the record says why it carries no items.
        from agentic_core.vbs.quality import floor_served as _floor615
        _cat_floor = _floor615(_served_by_agent.get("cascade_catalogue"))
        if _cat_floor:
            catalogue_items = []
        _cat_store = data_path("proposed_catalogue.json")
        _cat = read_json_strict(_cat_store, list, expect=list)      # W472 (FU-053) — refused, never replaced
        _cat.append({"run_id": run_id, "mission": req.mission[:160], "domain": req.domain,
                     "status": ("not_proposed_floor_served" if _cat_floor else "proposed"),
                     "items": catalogue_items,
                     "items_basis": (("the deterministic floor served the catalogue tier, so its bullets are "
                                      "generic steps and are NOT filed as offerings") if _cat_floor else
                                     "item names parsed from the served model's catalogue"),
                     "raw": products_services_catalogue[:2000],
                     "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
        atomic_write_json(_cat_store, _cat[-50:])
        _persistence["proposed_catalogue"] = {"persisted": True}
    except Exception as _pe:
        # W472 (refutation) — what did not get filed is SAID; a swallowed NameError used to file nothing silently
        _persistence["proposed_catalogue"] = {"persisted": False,
                                              "reason": (str(_pe) if _pe.__class__.__name__ == "StoreUnavailable"
                                                         else f"{_pe.__class__.__name__}: {str(_pe)[:120]}")}

    # ── §10 Solution-Quality Bar + the living QMS gate — run BEFORE the appraisal pass (W268) so the
    # appraising tiers judge against this run's REAL measured outcomes, not just same-run prose.
    #  W851 (FU-1049) - the VERSION of what this run delivered: the hash of the very text the gate reads, so an
    #  acceptance names the version it accepted and a later text cannot inherit it
    _delivered851 = f"{build_to_order}\n{products_services_catalogue}"
    import hashlib as _hl851
    delivery_sha256 = _hl851.sha256(_delivered851.encode("utf-8")).hexdigest()
    _qa = await assure_delivery(
        _delivered851,
        ["Operational Delivery Resources", "Work Breakdown", "Quality Gates", "Go-Live"],
        label="cascade", served_by=provenance["served_by"])
    quality: dict = _qa["quality"]
    #  W633 (FU-566) - on a not-assessable gate the proxies read as passes ('stub_found: false',
    #  'substantive_length: true', coverage 1.0) over floor scaffolds. They are withheld, with the reason
    if quality.get("qms_gate_passed") is None:
        quality = {**quality, "stub_found": None, "substantive_length": None, "delivery_coverage": None,
                   "proxies_basis": ("NOT ASSESSED - the gate is not assessable on floor-served text, so the stub, "
                                     "length and coverage proxies are withheld rather than read as passes")}
    biomimetic: dict = _qa["biomimetic"]

    # §5 (W268) — the MEASURED outcomes block every appraisal is grounded in: the real QMS gate,
    # coverage, the stateful non-conformance rate, provenance, and the tiers' accrued operational
    # stats. Nothing here is generated — every figure is read from the systems that measured it.
    try:
        from agentic_core.api.operational_excellence import _load as _ops_load
        _ops_rows = [r for r in _ops_load() if str(r.get("resource", "")).startswith("agent:cascade_")][-50:]
        _ops_ok = sum(1 for r in _ops_rows if r.get("success"))
        _ops_stats = {"recent_tier_calls": len(_ops_rows),
                      "success_rate": round(_ops_ok / len(_ops_rows), 3) if _ops_rows else None}
    except Exception:
        _ops_stats = {}
    try:
        from agentic_core.api.resource_fabric import _BY_ID as _FB
        _fabric_catalogue_n = len(_FB)
    except Exception:
        _fabric_catalogue_n = 0
    # §5×§6 (W275) — measured QUALITY feeds the learning loop: the run's REAL QMS verdict is
    # recorded against the model(s) that served this cascade most, so routing positively selects
    # models whose work passes the gate — not merely models that return non-empty text.
    # (W433 corrected "the model that predominantly served" — on a tie, none did.)
    try:
        from agentic_core.api.operational_excellence import record_outcome as _rq
        if provenance.get("served_by"):
            # §4.5 class (W433) — this was `max(..., key=count)[0]`, which returns the FIRST maximal
            # entry in dict order. On a tie ({ollama: 3, native: 3}) one model was arbitrarily
            # credited or blamed for the WHOLE cascade's QMS verdict — and unlike the other sites in
            # this class, that is not merely displayed: the outcome feeds model_health(), whose
            # success_rate `orchestrator._reorder_by_health()` uses to ORDER model selection and to
            # deprioritise a model below the native floor. An arbitrary attribution moved routing.
            #
            # When several models served equally, none PREDOMINATED — the comment above claimed one
            # did. The verdict is theirs jointly, so it is recorded against each of them rather than
            # against whichever the dict happened to list first. With a clear leader this reduces to
            # exactly the previous behaviour.
            _counts = provenance["served_by"]
            _top_n = max(_counts.values())
            _top_models = sorted(m for m, n in _counts.items() if n == _top_n)
            # W449 — a NOT-ASSESSABLE verdict is not a model outcome: no learning-loop row is written
            # for it (a floor run used to be recorded as a model FAILURE, feeding _reorder_by_health).
            for _m in _top_models:
                if quality.get("qms_gate_passed") is None:
                    break   # not assessable: no model is credited or blamed
                _rq("model_quality", "cascade_qms_verdict", served_by=_m,
                    is_external=bool(provenance.get("any_external")),
                    success=bool(quality.get("qms_gate_passed")), ref=run_id)
    except Exception:
        pass
    measured_block = (
        "Measured outcomes for THIS run (judge against these — do not merely restate the text):\n"
        f"- QMS structure gate (declared sections present, no stub marker found; the content was not "
        f"read): {gate_word(quality.get('qms_gate_passed'))}\n"
        f"- Delivery coverage: {quality.get('delivery_coverage')}\n"
        # W489 (sweep S9.4, C3) — this line sits under "Measured outcomes for THIS run" and is neither
        # this run's nor this entity's: one QMS store serves every entity and tenant on the platform.
        f"- QMS non-conformance rate (NOT this run — platform-wide, all-time, every entity): "
        f"{quality.get('qms_non_conformance_rate') if quality.get('qms_non_conformance_rate') is not None else 'not measured (0 gates run)'}\n"
        f"- Stub/placeholder content detected: {quality.get('stub_found')}\n"
        f"- Served in-house: {not provenance['any_external']} (by: {provenance['served_by']})\n"
        + (f"- Recent cascade-tier call success rate: {_ops_stats.get('success_rate')} "
           f"over {_ops_stats.get('recent_tier_calls')} calls\n" if _ops_stats.get("recent_tier_calls") else "")
        # §5×§7 (W272) — the managing tiers see the LIVE fabric, not prose about it: what the BTO
        # actually requisitioned this run, split by what each one did (W491), against the real catalogue size.
        + (f"- Fabric resources requisitioned this cascade: "
           f"{[f['resource'] + ' (' + str(f.get('outcome') or 'outcome not recorded') + ')' for f in fabric_requisitions]}\n"
           if fabric_requisitions else
           "- Fabric resources requisitioned this cascade: none matched the mission\n")
        + (f"- Resource-Fabric catalogue size: {_fabric_catalogue_n}\n" if _fabric_catalogue_n else "")
    )

    # ── §5: each tier MANAGES, APPRAISES and DEVELOPS the tier below (arms-length). After the top-down
    # delegation, a bounded upward appraisal pass — each managing tier appraises the tier below's output
    # GROUNDED IN THE MEASURED OUTCOMES ABOVE and sets a development action (continual improvement),
    # without lower tiers instructing higher ones.
    appraisals: dict = {}
    for key, manager, below_label, below_text in (
        ("chief_appraises_board", "Chief of the Board", "the Board's action plan", board_resolution),
        ("board_appraises_ceo", "Board of Directors", "the AI CEO's directive", ceo_directive),
        ("ceo_appraises_csuite", "AI CEO", "the C-Suite's functional plans",
         "\n".join(f"- {r}: {t[:160]}" for r, t in csuite_responses.items())),
        # W269 — the two previously-missing edges: every produced tier now has an appraising manager
        ("csuite_appraises_coe", "specialist C-Suite (each officer, for the CoE it drives)",
         "the Centres of Excellence's contributions",
         "\n".join(f"- {r}: {t[:160]}" for r, t in coe_responses.items())),
        ("ceo_appraises_bto", "AI CEO", "the Business Transformation Office's transformation programme",
         bto_programme),
        ("bto_appraises_build", "Business Transformation Office", "Build-to-Order's delivery plan", build_to_order),
    ):
        appraisals[key] = await _q(
            f"You are the {manager}. Arms-length, you MANAGE, APPRAISE and DEVELOP the tier directly below "
            f"you.\n\n{measured_block}\nAppraise {below_label}:\n\n{str(below_text)[:600]}\n\n"
            "## Appraisal (strengths · gaps · risks — cite the measured outcomes where relevant)\n"
            "## Development Action (how you will develop and improve that tier next cycle)\n"
            "Be specific and constructive.", f"appraise_{key}")

    # §5 DEVELOP (W269) — persist each appraisal's Development Action so the NEXT cycle applies it
    # (the injection at the top of this function). Extraction is honest: the '## Development Action'
    # section when present, else the full appraisal text (bounded) — never fabricated.
    #  W1761 (FU-1851, P5.10) - THE TIER STORES UNDER THEIR LOCKS. Both stores were read when the cascade began and
    #  written back whole here, after every awaited tier call, so two cascades overlapping in one process each wrote
    #  the copy it read and the one that wrote last lost the other's update. This cascade's own changes are collected
    #  by key (no lock is held across an await), then each store is read again strictly under its lock, the changes
    #  are applied to that fresh copy by key (a tier identity's run count is added to what is there now) and it is
    #  written, all inside the one critical section. A store that cannot be read whole is not written, as before.
    _dev_changes1761: dict = {}
    _ident_changes1761: dict = {}
    try:
        import re as _re
        for _k, _text in appraisals.items():
            _parts = _re.split(r"##\s*Development Action[^\n]*\n?", str(_text), maxsplit=1, flags=_re.I)
            _action = (_parts[1] if len(_parts) > 1 else str(_text)).strip()[:600]
            #  W615 (FU-489, M1 v8 R3.2) — a floor-served appraisal's "Development Action" is the floor's own
            #  boilerplate, identical on every tier, and storing it made the Board count "6 tier edges under
            #  continual improvement". It is not stored as a development action; who served it travels with
            #  every stored one, so the Board can count only what a model wrote.
            from agentic_core.vbs.quality import floor_served as _floor615
            _dev_sb = _served_by_agent.get(f"appraise_{_k}")
            if _action and not _floor615(_dev_sb):
                _dev_changes1761[_k] = {**_reply_evidence(_dev_sb), "action": _action, "run_id": run_id,
                                        "served_by": _dev_sb, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
            # §5 (W281) — accumulate the tier's persistent identity from this run's REAL appraisal (the run count is
            # added under the lock, to the count the store holds then: W1761)
            _ident_changes1761[_k] = {"last_appraisal": str(_text)[:300],
                                      "last_run_id": run_id,
                                      "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        if _tier_stores_error:
            # W472 — a tier store that could not be read whole is not written back over
            development_applied["not_persisted"] = _tier_stores_error
            tier_identity_applied["not_persisted"] = _tier_stores_error
        else:
            #  W1761 review 1 - each store says its own outcome: the two are written one after the other (never
            #  nested), so one may land while the other is refused, and a store that was written is not said unwritten
            try:
                with store_lock(_DEV_STORE):                                       # W1761 (FU-1851)
                    _fresh_dev = read_json_strict(_DEV_STORE, dict, expect=dict)
                    _fresh_dev.update(_dev_changes1761)
                    atomic_write_json(_DEV_STORE, _fresh_dev)
            except (StoreUnavailable, OSError) as _e1761:                          # TimeoutError is an OSError
                #  read again under the lock and found unreadable (or the lock not had): nothing is written over it
                development_applied["not_persisted"] = str(_e1761)
            try:
                with store_lock(_IDENT_STORE):                                     # W1761 (FU-1851)
                    _fresh_ident = read_json_strict(_IDENT_STORE, dict, expect=dict)
                    for _k, _chg in _ident_changes1761.items():
                        _was = _fresh_ident.get(_k) if isinstance(_fresh_ident.get(_k), dict) else {}
                        try:
                            _runs = int(_was.get("runs", 0) or 0)
                        except (TypeError, ValueError):
                            #  a count that is not a number is not overwritten with a guess: nothing is written
                            raise StoreUnavailable(_IDENT_STORE, f"the run count of {_k} is not a number") from None
                        _fresh_ident[_k] = {"runs": _runs + 1, **_chg}
                    atomic_write_json(_IDENT_STORE, _fresh_ident)
            except (StoreUnavailable, OSError) as _e1761:
                tier_identity_applied["not_persisted"] = str(_e1761)
    except Exception:
        pass

    # ── §5: the AI CEO INTEGRATES the living management systems — ALL FOUR now COMPUTE over this
    # run (W270): DCMS commits real SHA3-512 versioned artifacts; QMS ran the real stateful gate
    # (above, before the appraisals); BMS computes unit economics and EMS carbon over the run's OWN
    # measured telemetry (tier artifacts produced × a duration-derived energy ESTIMATE — the $/Wh and
    # kgCO2/Wh rates are the registry catalogue's declared simulated constants, honestly labelled).
    # W491 (sweep S11.8, C10) — `integrated` WAS the registry catalogue: a comprehension over a static
    # constant, assigned before anything computed. It listed all five ids every run — including qms on a
    # floor-served delivery where the gate deliberately does not run (quality.py: gate_passed is None),
    # and backbone, which the cascade never touches at all — and the chip read "mgmt: bms·qms·ems·dcms·
    # backbone (integrated)". A catalogue of what exists is not a record of what operated. The list is
    # now built from what actually produced a value, at the end of this block.
    management_systems: dict = {"operated_this_run": [], "document_control": {}, "catalogue": []}
    try:
        from agentic_core.vbs.registry import dcms, CATALOGUE as _VBS_CAT
        management_systems["catalogue"] = [s["id"] for s in _VBS_CAT]
        for aid, content in (
            ("ceo_directive", {"tier": "AI CEO", "text": ceo_directive[:4000]}),
            ("board_action_plan", {"tier": "Board of Directors", "text": board_resolution[:4000]}),
            ("bto_programme", {"tier": "Business Transformation Office", "text": bto_programme[:4000]}),
            ("build_to_order", {"tier": "Build-to-Order", "text": build_to_order[:4000]}),
        ):
            management_systems["document_control"][aid] = await dcms.commit_artifact(f"{run_id}:{aid}", content, "AI CEO")
    except Exception as exc:
        management_systems["error"] = str(exc)
    try:
        from agentic_core.vbs.registry import bms, ems
        _insights = len(management_systems.get("document_control", {})) + len(appraisals)
        _energy_wh = round(max(0.1, (time.perf_counter() - start) / 60.0), 3)   # duration-derived ESTIMATE
        _unit = await bms.calculate_unit_economics(_insights, _energy_wh)
        _roi = _unit.get("roi")
        management_systems["bms"] = {
            "cost_per_insight_usd": round(float(_unit.get("cost_per_insight", 0.0)), 6),
            # W440: roi is None when no energy cost exists (float(None) here would be the W437
            # validate-handler class — the engine's honesty crashing its consumer)
            "roi": round(float(_roi), 3) if _roi is not None else None,
            "roi_basis": _unit.get("roi_basis"), "status": _unit.get("status"),
            # W494 (FU-103) — the chip printed `status` beside a $/insight figure with the caveat only
            # in a hover title, while its EMS sibling carried "(sim)" on the face of the chip
            "status_measured": _unit.get("status_measured"),
            "status_basis": _unit.get("status_basis"),
            "unit_cost_target": _unit.get("unit_cost_target"),
            "target_comparison_on_simulated_inputs": _unit.get("target_comparison_on_simulated_inputs"),
            "insights_count": _insights, "energy_wh_estimate": _energy_wh,
            "caveat": "energy is a duration-derived estimate; $/Wh is the catalogue's simulated constant",
        }
        # W489 (sweep S11.7, C3) — this block sat under "Measured outcomes for THIS run" and reported
        # a fixed 0.85 as an efficiency GAIN and the process-lifetime CO2 accumulator as the run's own.
        _ems = await ems.measure(_energy_wh)
        management_systems["ems"] = {
            "co2_kg_this_run": _ems["co2_kg_this_run"],
            "process_total_co2_kg": _ems["process_total_co2_kg"],
            "efficiency_gain_constant": _ems["efficiency_gain_constant"],
            "efficiency_measured": False,
            "energy_wh_estimate": _energy_wh,
            "caveat": _ems["basis"],
        }
    except Exception:
        pass
    # W491 — what actually produced a value for THIS run, in the order the reader meets it. `qms` is
    # listed only when the gate returned a verdict: on floor-served content it returns None, and a gate
    # that could not run is not an operated system.
    _operated = []
    if management_systems.get("document_control"):
        _operated.append("dcms")
    if management_systems.get("bms"):
        _operated.append("bms")
    if management_systems.get("ems"):
        _operated.append("ems")
    if (quality or {}).get("qms_gate_passed") is not None:
        _operated.append("qms")
    management_systems["operated_this_run"] = _operated
    management_systems["operated_basis"] = (
        "systems that produced a value for this run; the catalogue lists what exists. qms appears only "
        "when its gate returned a verdict (it does not run on floor-served content), and backbone is "
        "never exercised by this cascade.")

    # ── §5: Change Control — arms-length constitutional governance over the WHOLE delivery (gaas.v5).
    governance: dict = {"status": "ungoverned", "arms_length": True}
    try:
        from agentic_core.gaas.v5 import UnifiedConstitutionalInterceptorV16Omega, UEGLogger
        _gov_engine = UnifiedConstitutionalInterceptorV16Omega("org-cascade-node", UEGLogger())

        # W505 (FU-006) — THE DELIVERY, not a sentence about it. This action used to return a fixed
        # attestation string, so the interceptor's post gate screened 96 characters of the platform's own
        # boilerplate while five tiers of delivered content went past unread. W494 labelled that gap
        # (`content_screened: false`); this closes it by handing the gate what was actually produced.
        _tiers = [("Chief", chief_mandate), ("Board of Directors", board_resolution), ("AI CEO", ceo_directive)]
        _tiers += [(f"C-Suite: {_r}", _t) for _r, _t in csuite_responses.items()]
        _tiers += [(f"CoE: {_r}", _t) for _r, _t in coe_responses.items()]
        _tiers += [("Business Transformation Office", bto_programme), ("Build-to-Order", build_to_order)]
        _tiers = tuple(_tiers)
        _delivered = "\n\n".join(f"## {name}\n{str(text or '')}" for name, text in _tiers)

        async def _deliver() -> str:
            return _delivered
        _gov = await _gov_engine.intercept({"intent": "org_cascade", "domain": req.domain}, _deliver)
        from agentic_core.gaas.v5 import intent_gate_result
        # the interceptor's post gate read `_delivered`; `partial` is its verdict that the content matched a
        # prohibited pattern. The delivery is NOT discarded - a transformation programme discussing a database
        # migration must not be deleted by its own audit trail - it is named, and the interceptor chains it.
        _post_ok = _gov.status != "partial"
        # W613 (FU-493, M1 v8 R3.7) — THE CONTENT FIELDS GO IN THROUGH THE HELPER, NOT AFTER IT. W593 made
        # intent_gate_result derive its scope sentence from the FINAL `content_screened`, and this emitter then
        # set `content_screened: True` with `.update()` AFTER the call, so the tooltip still read "The
        # delivery's content was NOT screened" beside nine screened tiers. Passing them as `extra` lets the
        # helper derive the sentence from what was actually screened.
        governance = intent_gate_result(_gov.status, _gov.checkpoint_id, _gov.node, arms_length=True, **{
            "screened": "intent + domain + the delivered content of every tier",
            "content_screened": True,
            "content_chars": len(_delivered),
            "tiers_screened": [name for name, _ in _tiers],
            "content_compliant": _post_ok,
            # the ACTUAL violations, not the fixed warning sentence: the interceptor carries them now
            # (before this they were logged to the ledger and dropped from the result).
            "content_violations": list(getattr(_gov, "violations", None) or []),
            "content_screen_basis": ("the gaas.v5 post gate is a deterministic pattern screen over the "
                                     "delivered text. A clean result means no listed pattern matched - it is "
                                     "not a judgement that the delivery is correct or constitutional."),
        })
    except Exception as exc:
        governance = {"status": "ungoverned", "arms_length": True, "error": str(exc)}

    # ── §6: seal the full org delivery into the UEG hash-chained provenance ledger (verifiable in-house).
    #  W1705 - WHOSE CASCADE IT IS. The event carries the mission: a cascade run for a signed-in account over this route
    #  is written under it (account_to_stamp), stamped actor_verified, the AI CEO kept as actor_process, so GET
    #  /api/v1/ueg/recent lists it back to that person and an administrator only. A cascade another route runs in code
    #  (a VSB's repository cascade, a contract delivery, a composition's org cascade) passes no user (W829), so it holds
    #  no account and its event is written as before, stamped on none: an administrator's to read.
    ueg_hash = None
    try:
        from agentic_core.ueg.registry import ueg_ledger
        from agentic_core.api.ueg import account_to_stamp
        #  W1752 (FU-2044) - a cascade a route runs in code is stamped on the person that route holds (cascade_for)
        _for1705 = account_to_stamp(user if isinstance(user, dict) else _CASCADE_FOR1752.get())
        ueg_hash = await ueg_ledger.log_event("org_cascade", {**_reply_evidence(provenance['served_by']), 
            "run_id": run_id, "mission": req.mission[:200], "domain": req.domain,
            "tiers": ["chief", "board", "ceo", "csuite", "coe", "bto", "build_to_order"],
            "served_by": provenance["served_by"], "any_external": provenance["any_external"],
            "governance": governance.get("status"),
            "document_control": list(management_systems.get("document_control", {}).keys()),
            "appraisals": list(appraisals.keys()),
            "qms_gate_passed": quality.get("qms_gate_passed"),
            "delivery_coverage": quality.get("delivery_coverage"),
            "compliance_overall": (quality.get("compliance") or {}).get("overall"),   # §11 (W287)
            "fabric_requisitioned": [f["resource"] for f in fabric_requisitions],
        }, **({"actor": _for1705, "actor_verified": True, "actor_process": "AI CEO"} if _for1705
              else {"actor": "AI CEO", **({"actor_process": NO_ACCOUNT1752} if _auth1752() else {})}))
    except Exception:
        pass

    duration_ms = int((time.perf_counter() - start) * 1000)
    biobus.record_operation("swarm_cascade", "swarm.cascade", success=True, payload=f"Chief+Board+CEO+{len(csuite_responses)} CSuite+{len(coe_responses)} CoE+BTO+BuildToOrder, {duration_ms}ms")

    # §5 (W280) — a cascade bound to a plan objective DELIVERS it: on a QMS-passed run a review
    # writes back onto the objective (with the run id + what the BTO requisitioned) and
    # planned→in_progress advances; a failed gate NEVER advances (W266 semantics — never auto-done).
    plan_binding = None
    if req.objective_id:
        plan_binding = {"objective_id": req.objective_id, "scope": req.scope, "advanced": False}
        try:
            from agentic_core.api.business_plan import _load as _bp_load2, _save as _bp_save2
            _fresh = _bp_load2(req.scope)
            _tgt = next((o for o in _fresh.get("objectives", []) if o.get("id") == req.objective_id), None)
            if _tgt is None:
                plan_binding["result"] = "objective_not_found"
            elif quality.get("qms_gate_passed") is None:
                plan_binding["result"] = "qms_not_assessable_no_advance"   # W449 — no evidence, no advance
            elif not quality.get("qms_gate_passed"):
                plan_binding["result"] = "qms_failed_no_advance"
            else:
                _tgt.setdefault("reviews", []).append({
                    "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    "status": "in_progress" if _tgt.get("status") == "planned" else _tgt.get("status"),
                    "note": f"§5 org cascade {run_id} delivered against this objective — QMS gate passed.",
                    "org_cascade_run": {"run_id": run_id,
                                        "fabric_requisitions": [f["resource"] for f in fabric_requisitions]},
                })
                if _tgt.get("status") == "planned":
                    _tgt["status"] = "in_progress"
                _bp_save2(_fresh)
                plan_binding.update({"advanced": True, "result": "review_written",
                                     "status": _tgt.get("status")})
        except Exception as exc:
            plan_binding["result"] = f"error: {exc}"[:120]

    # §12×§5 (W293) — a QMS-PASSED, VSB-scoped delivery EARNS: the declared simulated tariff is
    # recorded as the entity's revenue (consumed by its next autonomous cycle), and the W271 BMS
    # estimate is recorded as the run's cost side — the delivery org's real work now funds the
    # economic organism (virtual WST; honest simulation constants, never real money). Best-effort.
    economic_event = None
    #  W676 (OWNER RULING 2026-10-12) - NOTHING EARNS ON A STRUCTURE PASS. The gate checks that declared sections
    #  are present and that no stub marker was found; it does not read the content. Recording a tariff as the
    #  entity's revenue on that verdict let headings earn. A delivery earns when a PERSON ACCEPTS it, and no
    #  acceptance route exists yet - so nothing is recorded, and the answer says that rather than staying silent.
    if req.scope != "workstation" and quality.get("qms_gate_passed") is True and not DELIVERY_EARNS_ON_GATE_PASS:
        economic_event = {"revenue_recorded": False, "revenue_wst": None, "cost_wst": None,
                          "earns_on": "a person's acceptance of this delivery",
                          #  W851 (FU-1049) - the acceptance route exists; what acceptance earns is said beside it
                          "basis": ("no revenue or cost was recorded for this delivery: the quality gate passed on "
                                    "structure (declared sections present, no stub marker), and a delivery earns "
                                    "only when a person accepts it. The entity's owner accepts it at "
                                    f"POST /api/v1/swarm/cascade/runs/{run_id}/accept, "
                                    "naming the version (delivery_sha256); acceptance by itself earns nothing - only "
                                    "an accepted contract's agreed amount is earned, through the contract's own "
                                    "settlement, and a constant never is. Virtual WST only.")}
    if req.scope != "workstation" and quality.get("qms_gate_passed") is True and DELIVERY_EARNS_ON_GATE_PASS:   # W449 — never on None
        _rev, _cost = None, None
        try:
            from agentic_core.economy.revenue import SIM_DELIVERY_TARIFF_WST, record_event
            _rev = record_event(req.scope, "revenue", SIM_DELIVERY_TARIFF_WST, "cascade_delivery",
                                ref=run_id, note="QMS-passed org-cascade delivery (simulated tariff)")
            _bms = (management_systems.get("bms") or {})
            _cost = round(float(_bms.get("cost_per_insight_usd") or 0.0)
                          * int(_bms.get("insights_count") or 0), 6)
            if _cost > 0:
                record_event(req.scope, "cost", _cost, "cascade_delivery_cost", ref=run_id,
                             note="BMS unit-economics estimate for this run (simulated constants)")
            economic_event = {"revenue_wst": _rev["amount_wst"], "cost_wst": _cost,
                              "basis": "simulated tariff + BMS estimate — virtual WST only"}
        except Exception as exc:
            # W467 (refutation) — the revenue store now REFUSES when it cannot be read whole; the delivery's tariff (or
            # its cost) is then not recognised — said in the response and on the UEG, never silently dropped
            why = f"{type(exc).__name__}: {str(exc)[:160]}"
            failed = "cost" if _rev else "revenue"
            economic_event = {"recognition_failed": why, "failed": failed, "revenue_recorded": bool(_rev),
                              "revenue_wst": (_rev or {}).get("amount_wst", 250.0), "cost_wst": _cost,
                              "basis": "simulated tariff — virtual WST only"}
            try:
                from agentic_core.gaas.v5 import UEGLogger
                UEGLogger().log({"type": "economy.recognition_failed", "source": "cascade_delivery", "run_id": run_id,
                                 "vsb_id": req.scope, "failed": failed,
                                 "amount_wst": _cost if _rev else 250.0, "cost_wst": _cost,
                                 "revenue_recorded": bool(_rev),
                                 "error": why, "disclaimer": "Virtual/simulated WST — no real funds moved."})
            except Exception:
                pass

    # §5 (W268) — PERSIST the cascade run (previously only /delegate persisted; cascade runs — with
    # their appraisals and Development Actions — evaporated at response time). Compact + capped + atomic;
    # a non-colliding store (swarm_cascades.json holds fabric cascade DEFINITIONS, not runs).
    try:
        _runs_store = data_path("org_cascade_runs.json")
        _runs = read_json_strict(_runs_store, list, expect=list)    # W472 (FU-053) — refused, never replaced
        _runs.append({**_reply_evidence(provenance['served_by']), 
            "run_id": run_id, "mission": req.mission[:200], "domain": req.domain,
            "delivery_sha256": delivery_sha256,          # W851 (FU-1049) - the version a person may accept
            "csuite_engaged": selected, "appraisals": appraisals,
            "csuite_requested": _roles_requested, "csuite_not_run": _roles_not_run,       # W660 (FU-715)
            "quality": {**{k: quality.get(k) for k in ("qms_gate_passed", "qms_basis", "delivery_coverage",
                                                       "qms_non_conformance_rate", "stub_found",
                                                       "proxies_basis")},   # W633 (FU-566): the record says why
                        # §11 (W287) — the persisted run record carries the compliance verdict
                        "compliance_overall": (quality.get("compliance") or {}).get("overall")},
            "governance": governance.get("status"), "ueg_hash": ueg_hash,
            "served_by": provenance["served_by"], "any_external": provenance["any_external"],
            "fabric_requisitions": [{"resource": f["resource"], "kind": f.get("kind"),
                                     "outcome": f.get("outcome"), "error": f.get("error"),
                                     "endpoint": f.get("endpoint"),
                                     "match_hits": f["match_hits"]} for f in fabric_requisitions],
            "plan_binding": plan_binding, "business_plan_scope": req.scope,
            "duration_ms": duration_ms,
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        })
        atomic_write_json(_runs_store, _runs[-100:])
        _persistence["org_cascade_runs"] = {"persisted": True}
    except Exception as _pe:
        _persistence["org_cascade_runs"] = {"persisted": False,
                                            "reason": (str(_pe) if _pe.__class__.__name__ == "StoreUnavailable"
                                                       else f"{_pe.__class__.__name__}: {str(_pe)[:120]}")}

    return {
        "run_id": run_id,
        "mission": req.mission,
        "delivery_sha256": delivery_sha256,                   # W851 (FU-1049) - the version a person may accept
        "persistence": _persistence,                          # W472 — which stores took this run's record
        # §5 (W280) — which living plan grounded the apex tiers + the objective this run delivered.
        "business_plan_scope": req.scope,
        "plan_binding": plan_binding,
        # §12 (W293) — what this delivery EARNED for the entity's economy (simulated tariff; null
        # for workstation-scoped or gate-failed runs — a failed gate earns nothing).
        "economic_event": economic_event,
        # Full org hierarchy, apex → operational delivery, every tier run in-house (see ai_provenance).
        "org_hierarchy": [
            "Chief of the Board of Directors", "Board of Directors", "AI CEO", "C-Suite",
            "Centres of Excellence", "Business Transformation Office", "Build-to-Order",
        ],
        "level_0_chief_of_board": chief_mandate,
        "level_0b_board_resolution": board_resolution,
        "level_1_ceo_directive": ceo_directive,
        "level_2_csuite": csuite_responses,
        "level_3_coe": coe_responses,
        # §5 — the engaged specialist C-Suite (each drives its own CoE) + the full pool for user
        # design-control reconfiguration (pass csuite_roles to choose which officers run).
        "csuite_roster": {"engaged": selected, "available": _CSUITE_POOL, "each_drives_coe": True,
                          #  W660 (FU-715) - the request, and what of it did not run
                          "requested": _roles_requested, "not_run": _roles_not_run,
                          "defaulted": _roles_defaulted,
                          "basis": (("NONE of the roles asked for could be engaged, so the default set ran in "
                                     "their place" if _roles_defaulted else
                                     f"{len(_roles_not_run)} role(s) asked for did not run - see not_run"
                                     if _roles_not_run else
                                     "every role asked for ran" if _roles_requested else
                                     "no role was asked for; the default set ran")
                                    + ". A cascade engages officers from `available`; a custom CoE specialism "
                                      "is honoured, a custom officer is not.")},
        # §5 — each tier manages, APPRAISES and DEVELOPS the tier below (arms-length upward appraisal).
        "appraisals": appraisals,
        # §5 DEVELOP (W269) — which tiers were GIVEN the PREVIOUS cycle's Development Action in their prompt
        # (key → the run_id that set it); empty on a first run. W818 (FU-909): given, which is all the key shows
        "development_applied": development_applied,
        #  W818 (FU-909) - what the field records. It was read as an outcome ("applied"); it is an injection, and
        #  nothing compares a tier's response with the action it was given
        "development_applied_basis": (
            "each listed tier was given, in its prompt, the development action its managing tier set after the "
            "previous cycle's appraisal (key -> the run that set it). That it was given is recorded; whether the "
            "tier's response acted on it is NOT assessed"
            if any(k != "not_persisted" for k in development_applied) else None),
        # §5 (W281) — persistent tier identity: which tiers carried their accumulated record into
        # this run (edge → runs served so far); empty on a first run.
        "tier_identity_applied": tier_identity_applied,
        # §10 Solution-Quality Bar + the living-QMS quality gate over the operational delivery.
        "quality": quality,
        # §8 — the biomimetic living-organism substrate the cascade runs within (live immune + circadian).
        "biomimetic": biomimetic,
        # §8→§6 — the homeostatic posture this heavy cascade ran under (and the ATP it expended).
        "homeostasis": homeo,
        # §8 (W278) — how the posture BEHAVIORALLY shaped this run: honest demand reported,
        # granted parallelism, and whether the C-Suite actually ran concurrently.
        "homeostasis_adaptation": homeostasis_adaptation,
        "level_4_business_transformation_office": bto_programme,
        # §5×§7 (W272) — the fabric resources the BTO requisitioned this cascade (real in-process handler
        # outputs, deterministic word-overlap match — empty when nothing genuinely matched). W491: each
        # carries the `kind` that says what it did, and the counters below cover the same population, so
        # no surface has to infer a facility run from a resource merely having been requisitioned.
        "fabric_requisitions": fabric_requisitions,
        # W491 (refutation) — these counted by `kind`, which is what a resource IS, so a requisition that
        # RAISED was counted as a read or a run. They count by `outcome` now, over every resource this
        # cascade selected and invoked, failures included.
        "fabric_requisitions_summary": {
            "requisitioned": len(fabric_requisitions),
            "facilities_ran": sum(1 for f in fabric_requisitions if f.get("outcome") == "produced"),
            "state_read": sum(1 for f in fabric_requisitions
                              if f.get("outcome") in ("read", "assessed")),
            "blueprints_drafted": sum(1 for f in fabric_requisitions if f.get("outcome") == "specified"),
            "failed": sum(1 for f in fabric_requisitions
                          if f.get("outcome") in ("raised", "no_calls_ran")),
            "refused": sum(1 for f in fabric_requisitions if f.get("outcome") == "refused"),
            "withheld": sum(1 for f in fabric_requisitions if f.get("outcome") == "withheld"),
            "outcome_not_recorded": sum(1 for f in fabric_requisitions if not f.get("outcome")),
            "basis": ("counted by what each resource DID on this run, over every resource this cascade "
                      "selected and invoked — an attempt that raised is neither a run nor a read. Every "
                      "handler is invoked in-process; no HTTP call is made"),
        },
        "level_5_build_to_order": build_to_order,
        "products_services_catalogue": products_services_catalogue,
        # §5 (W282) — the parsed, persisted PROPOSED offerings (empty when honestly unparseable).
        "catalogue_items_proposed": catalogue_items,
        # §5: the living management systems the AI CEO integrates (with real DCMS document-control proof).
        "management_systems": management_systems,
        # §5: arms-length Change-Control / constitutional governance over the whole delivery.
        "governance": governance,
        # §6: verifiable hash-chained provenance for the entire org delivery (sealed into the UEG ledger).
        "ueg_hash": ueg_hash,
        "ai_provenance": provenance,
        "duration_ms": duration_ms,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
