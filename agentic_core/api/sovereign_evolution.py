"""
Sovereign Evolution Office — autonomous, VSB-curated self-improvement.

Workstation is an IDBO owned and run by a Virtual Sovereign Business: an AI CEO
delegating to a specialised C-Suite, which tasks the Centres of Excellence (CoE)
and the Business Transformation Office (BTO). This module makes the organism's
own evolution processes — self-improvement, self-maintenance, self-development
(advancement) and self-correction — *autonomous and curated by that same org*.

One cycle:
    1. Introspect   — the organism observes itself (projects, immune, resources, routes)
    2. CEO triage   — the AI CEO frames prioritised improvement directives across the
                      four self-* functions and assigns each to a C-Suite owner
    3. C-Suite      — the assigned executives evaluate their directives (verdict + effort)
    4. CoE + BTO    — quality-gate the verdicts and sequence them into a Now/Next/Later
                      transformation roadmap, flagging items for the Change Control Agency

Builds on the existing introspection/proposal engine (api/v191/evolution.py) and the
VSB org cascade (api/swarm.py); it does not replace them.

  GET  /api/v1/sovereign-evolution/status   — office status, self-* functions, org tiers
  POST /api/v1/sovereign-evolution/cycle    — run one autonomous curated cycle
  GET  /api/v1/sovereign-evolution/roadmap  — the latest curated transformation roadmap
"""
from __future__ import annotations

import json
import re
import time
import uuid
from pathlib import Path
from agentic_core.config import data_path
from typing import Any, Dict, List

from fastapi import APIRouter
from pydantic import BaseModel

from agentic_core.ai.gateway import gateway
from agentic_core.api._ai_provenance import call_evidence as _call_evidence   # W727

router = APIRouter(prefix="/api/v1/sovereign-evolution", tags=["sovereign-evolution"])

_ROADMAP = data_path("sovereign_evolution_roadmap.json")

_SELF_FUNCTIONS = {
    "improvement": "Self-improvement — optimise what already works (UX, performance, cost)",
    "maintenance": "Self-maintenance — health, self-healing, dependency and debt hygiene",
    "development": "Self-development — advancement, new capabilities, strategic growth",
    "correction":  "Self-correction — detect and fix errors, bugs, regressions, gaps",
}

# C-Suite owners the CEO can delegate to (mirrors api/swarm.py _AGENTS).
_CSUITE = {
    "CTO": "Chief Technology Officer — architecture, performance, resilience, AI/ML",
    "COO": "Chief Operating Officer — process, operational efficiency, scaling, hygiene",
    "CFO": "Chief Financial Officer — recorded costs, resource allocation; no money forecast",
    "CLO": "Chief Legal Officer — compliance, governance, risk mitigation",
}


def _load_roadmap() -> Dict[str, Any]:
    if _ROADMAP.exists():
        try:
            return json.loads(_ROADMAP.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {}


def _previous_cycle() -> Dict[str, Any]:
    """W828 (FU-907) - the last cycle's directives, and the status NOW of what it submitted to Change Control."""
    prev = _load_roadmap()
    if not prev:
        if _ROADMAP.exists():
            return {"read": False, "created_at": None, "directives": [], "submissions": [],
                    "basis": ("the previous roadmap exists and could not be read, so this cycle does not know "
                              "what the last one did")}
        return {"read": True, "created_at": None, "directives": [], "submissions": [],
                "basis": "no previous cycle is recorded: this is the first"}
    subs = []
    try:
        from agentic_core.api import change_control as _cc828
        for s in prev.get("change_control_submissions") or []:
            if isinstance(s, dict) and s.get("cca_id"):
                c = _cc828._load_change(str(s["cca_id"])) or {}
                subs.append({"cca_id": s["cca_id"], "title": s.get("title"), "status_then": s.get("status"),
                             "status_now": c.get("status") or "not found"})
    except Exception as e:                           # noqa: BLE001 - said, never a silent empty list
        subs = [{"error": f"the submissions' status could not be read ({type(e).__name__}: {str(e)[:160]})"}]
    dirs = [{"title": d.get("title"), "function": d.get("function"), "priority": d.get("priority")}
            for d in (prev.get("ceo_directives") or []) if isinstance(d, dict)]
    return {"read": True, "created_at": prev.get("created_at"), "directives": dirs, "submissions": subs,
            "basis": (f"the previous cycle ({prev.get('created_at')}) issued {len(dirs)} directive(s) and submitted "
                      f"{len([s for s in subs if s.get('cca_id')])} to Change Control; each submission's status is "
                      f"read as it is now")}


def _save_roadmap(data: Dict[str, Any]) -> None:
    #  W1517 (FU-1915) - WRITTEN WHOLE BY REPLACE (atomic_write_json: a temporary file in the same folder, flushed
    #  and fsynced, then os.replace). Each cycle's roadmap supersedes the last whole, by design; write_text emptied
    #  the file first, so a kill mid-write left no roadmap at all. A write that fails now leaves the last one whole.
    from agentic_core.config import atomic_write_json
    atomic_write_json(_ROADMAP, data)


def _introspect() -> Dict[str, Any]:
    """The organism observes its own state (sensory layer of the cycle)."""
    state: Dict[str, Any] = {}
    try:
        from agentic_core.projects.api import _all_projects
        projects = _all_projects()
        stages: Dict[str, int] = {}
        for p in projects:
            stage = getattr(p, "stage", "unknown")
            stages[stage] = stages.get(stage, 0) + 1
        state["projects"] = {"total": len(projects), "by_stage": stages}
    except Exception:
        state["projects"] = {"total": 0}
    try:
        from agentic_core.organism.immune import immune
        state["immune"] = immune.status()
    except Exception:
        pass
    try:
        from agentic_core.organism.self_healing import self_healer
        state["self_healing"] = self_healer.status()
    except Exception:
        pass
    try:
        #  W746 - the one host observation. A figure it could not read leaves the block out, as a failed read
        #  always did here, so the page shows a dash rather than a 0 or "None%".
        from agentic_core.organism.host_observation import observe as _observe_host
        _h = _observe_host()["host"]
        if _h["cpu_percent"] is not None and _h["memory_percent"] is not None:
            state["resources"] = {
                "cpu_percent": _h["cpu_percent"],
                "memory_percent": _h["memory_percent"],
                "cpu_window_seconds": _h["cpu_window_seconds"],
                "scope": "host",
            }
    except Exception:
        pass
    return state


def _state_text(state: Dict[str, Any]) -> str:
    lines = []
    proj = state.get("projects", {})
    lines.append(f"Projects: {proj.get('total', 0)} total, by stage {proj.get('by_stage', {})}")
    if "immune" in state:
        imm = state["immune"]
        lines.append(f"Immune: health {imm.get('health')}, threat {imm.get('threat_level')}, "
                     f"errors_in_window {imm.get('errors_in_window')}")
    if "self_healing" in state:
        lines.append(f"Self-healing: {state['self_healing']}")
    if "resources" in state:
        r = state["resources"]
        lines.append(f"Host machine (every program on it, not this platform alone): CPU {r.get('cpu_percent')}% "
                     f"over the last {r.get('cpu_window_seconds')} s, memory {r.get('memory_percent')}%")
    return "\n".join(lines)


# W506 (P2.2) — this module kept NO provenance at all, and P2.2 names SovereignEvolution among the
# surfaces that must carry a badge. `_PROV` accumulates what served each call of a cycle so the
# response can report it; it is reset per cycle by `_prov_reset`.
_PROV: dict = {"served_by": {}, "any_external": False}


def _prov_reset() -> None:
    _PROV["served_by"], _PROV["any_external"] = {}, False


def _prov_snapshot() -> dict:
    """What served this cycle. An EMPTY map means no call was made - which is not the same as the
    floor serving it, so a reader must be able to tell those apart."""
    return {"served_by": dict(_PROV["served_by"]), "any_external": _PROV["any_external"],
            #  W727 - an empty map means no call was made: no level, said as that; otherwise the level of replies
            **_call_evidence(asked=bool(_PROV["served_by"])),
            "calls": sum(_PROV["served_by"].values()),
            "basis": ("counted per call as the cycle ran; an empty map means no AI call was made, "
                      "which is not the same as the deterministic floor serving one")}


async def _q_meta(prompt: str, agent: str, user_text: str | None = None) -> tuple:
    """W506 (P2.2) - the PROVENANCE form. `query` returns bare text, so every caller of this helper
    dropped which resource served it. P2.2 requires that no bare text-only gateway call remains in
    agentic_core/api. `augment=False` is STATED rather than inherited: a repo-wide guard requires it at
    every call site, because W489 found 29 callers that had inherited recall and prepended another
    request's content as analysis of their own subject.
    """
    try:
        #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): the platform's state and what the person typed
        from agentic_core.ai import data_class as _dc1754
        with _dc1754.by_rule(["platform operations"], prompt, user_text):
            r = await gateway.query_meta(prompt, agent=agent, augment=False, user_text=user_text)   # W651 (FU-675)
        _served = r.get("served_by") or "unknown"
        _PROV["served_by"][_served] = _PROV["served_by"].get(_served, 0) + 1
        if r.get("is_external"):
            _PROV["any_external"] = True
        return r.get("output", ""), _served, bool(r.get("is_external"))
    except Exception as e:
        return f"[AI unavailable: {e}]", None, False


async def _q(prompt: str, agent: str, user_text: str | None = None) -> str:
    """Text only. Delegates to `_q_meta`, so a call is counted even when the caller ignores it."""
    try:
        return (await _q_meta(prompt, agent, user_text=user_text))[0]
    except Exception as e:
        return f"[{agent} unavailable: {e}]"


def _parse_directives(raw: str) -> List[Dict[str, str]]:
    directives = []
    for line in raw.splitlines():
        line = line.strip()
        if "|" not in line or line.upper().startswith("DIRECTIVE |"):
            continue
        parts = [p.strip() for p in line.split("|")]
        # Expect: FUNCTION | OWNER | PRIORITY | TITLE | RATIONALE  (5 fields, optional leading label)
        if len(parts) >= 5 and parts[0].lower() in _SELF_FUNCTIONS:
            fn, owner, prio, title, rationale = parts[0], parts[1], parts[2], parts[3], " ".join(parts[4:])
        elif len(parts) >= 6 and parts[1].lower() in _SELF_FUNCTIONS:
            fn, owner, prio, title, rationale = parts[1], parts[2], parts[3], parts[4], " ".join(parts[5:])
        else:
            continue
        owner_u = owner.upper()
        directives.append({
            "id": f"dir-{uuid.uuid4().hex[:8]}",
            "function": fn.lower(),
            "owner": owner_u if owner_u in _CSUITE else "CTO",
            "priority": prio.upper() if prio.upper() in ("P1", "P2", "P3") else "P2",
            "title": title,
            "rationale": rationale,
            **_lead_of(title, rationale),               # W3007 (OS-02b, P15.11) - a roadmap item may name a lead
        })
    return directives


#  W3007 (OS-02b, P15.11; merged round G29) - THE ORGANISATION CHAIN PROPOSES; A PERSON DECIDES. A roadmap item may
#  name a capability lead (lead_...) in its words; the cycle then files ONE PROPOSAL ROW for it (state proposed, its gap
#  the directive itself, proposed_by the directive's C-Suite role) through capability_lifecycle.propose. A proposal is
#  never a search, a screen passed, an evaluation, a promotion or a retirement: it moves no lead's state, and only a
#  person decides (capability.promote, P15.9). Nothing here writes the register, the lifecycle module or a lock.
_LEAD_IN_WORDS = re.compile(r"\b(lead_[a-z0-9_\-]{1,72})\b")


def _lead_of(*words: str) -> Dict[str, str]:
    for w in words:
        m = _LEAD_IN_WORDS.search(str(w or ""))
        if m:
            return {"lead_id": m.group(1)}
    return {}


def file_lead_proposals(cycle_id: str, directives: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """One proposal row per directive that names a lead (an AI role's proposal; never a decision). Each answer says
    what was filed or why not; nothing else is written."""
    from agentic_core import capability_lifecycle as _cl3007
    out: List[Dict[str, Any]] = []
    for d in directives:
        if not d.get("lead_id"):
            continue
        try:
            row = _cl3007.propose(lead_id=d["lead_id"], gap_ref=f"seo_directive:{cycle_id}#{d['id']}",
                                  proposed_by=str(d.get("owner") or "CTO"),
                                  source={"kind": "seo_directive", "cycle_id": cycle_id, "directive_id": d["id"]})
            out.append({"directive_id": d["id"], "lead_id": d["lead_id"], "proposal": "filed",
                        "state": "proposed", "said": row["said"]})
        except _cl3007.Refused as r:
            out.append({"directive_id": d["id"], "lead_id": d["lead_id"], "proposal": "refused", "why": str(r)})
    return out


#  W2004 (P7.5, merged round N03) - EACH DIRECTIVE THE CYCLE SUBMITS IS A COMMISSION (api/commissions.py), and a
#  directive whose need was already resolved (a commission verified, failed with its reason or deferred, on the same
#  evidence) is not proposed again. A cycle whose every directive is resolved is DORMANT: one line on the commission
#  store's cycle log, and nothing further is called (no C-Suite, no BTO, no Change Control).
SEO_PRINCIPAL = "sovereign-evolution-office"


def directive_need(d: Dict[str, Any]) -> Dict[str, Any]:
    """A directive's need, as its commission keeps it: what (its title), where (its function and owner) and the
    evidence (the observation its rationale names)."""
    return {"what": d.get("title"), "where": f"{d.get('function')} ({d.get('owner')})", "evidence": d.get("rationale")}


def _model_answered(served) -> bool:
    """W2005 - whether a model wrote the reply (not the deterministic floor, not a failed call)."""
    if not served:
        return False
    try:
        from agentic_core.ai.gateway import ModelGateway as _MG
        return not bool(_MG._is_floor(str(served)))
    except Exception:                                   # noqa: BLE001 - not known is read as a model (fail closed)
        return True


def _commissions_now(ids: List[str]) -> Dict[str, Any]:
    """The roadmap's commissions as the store holds them now (read only)."""
    from agentic_core.api import commissions as _cm
    try:
        held = _cm.read_all()["commissions"]
    except Exception as e:                              # noqa: BLE001 - said, never an empty list
        return {"read": False, "rows": [], "basis": f"the commission store could not be read ({str(getattr(e, 'detail', e))[:160]})"}
    rows = [{"commission_id": i, "state": (held.get(i) or {}).get("state") or "not found",
             "what": ((held.get(i) or {}).get("need") or {}).get("what"),
             "cca_id": ((held.get(i) or {}).get("authority") or {}).get("cca_id")} for i in ids]
    return {"read": True, "rows": rows, "basis": "each commission this cycle proposed, read from the commission store now"}


class CycleRequest(BaseModel):
    focus: str = ""            # optional steer, e.g. "frontend latency"
    submit_to_change_control: bool = False


@router.get("/status")
async def office_status():
    roadmap = _load_roadmap()
    return {
        "office": "Sovereign Evolution Office",
        "owner": "IDBO Virtual Sovereign Business",
        "org_tiers": ["AI CEO", "C-Suite (CTO/COO/CFO/CLO)", "Centres of Excellence", "Business Transformation Office"],
        "self_functions": _SELF_FUNCTIONS,
        "governance": "Change Control Agency (/api/v1/cca)",
        "last_cycle": roadmap.get("created_at"),
        "roadmap_items": len(roadmap.get("directives", [])),
    }


@router.post("/cycle")
async def run_cycle(req: CycleRequest):
    """
    Run one autonomous self-improvement cycle, curated by the VSB org.
    Introspect → CEO triage → C-Suite verdicts → CoE/BTO roadmap.
    """
    #  W1975 (F05) - the reserved screen at this door, on the person's words, before anything is composed
    from agentic_core.legal import specialist as _sp1975
    _sp1975.refuse_at_door("this cycle", "platform", ("the focus", req.focus))
    cycle_id = uuid.uuid4().hex[:10]
    start = time.perf_counter()

    # 1. Introspection (sensory)
    state = _introspect()
    state_text = _state_text(state)
    #  W828 (FU-907) - WHAT THE PREVIOUS CYCLE DID, read before the triage and recorded on this roadmap
    previous_cycle = _previous_cycle()
    _prior828 = ""
    if previous_cycle.get("created_at"):
        _prior828 = (f"Previous cycle ({previous_cycle['created_at']}) directives: "
                     + ("; ".join(f"{d.get('function')} {d.get('priority')} {d.get('title')}"
                                  for d in previous_cycle["directives"]) or "none")
                     + ". Its Change Control submissions now: "
                     + ("; ".join(f"{s.get('title')} - {s.get('status_now')}"
                                  for s in previous_cycle["submissions"] if s.get("cca_id")) or "none")
                     + ".\n")
        from agentic_core.ai import persons_mark as _pm181
        _pm181.leave_off(_prior828)         # OWNER RULING 2026-12-27 - an earlier request's cycle: not sent outside

    # 2. CEO triage — frame prioritised directives across the four self-* functions
    ceo_prompt = (
        "You are the AI CEO of the Virtual Sovereign Business that owns and curates Workstation "
        "(an Intelligent Digital Biomimetic Organism). Observe the organism's self-reported state "
        "and issue prioritised improvement directives across the four self-* functions:\n"
        "  improvement (optimise what works), maintenance (health/self-healing/debt),\n"
        "  development (advancement/new capability), correction (errors/bugs/gaps).\n\n"
        f"Organism state:\n{state_text}\n"
        + _prior828
        + (f"CEO focus this cycle: {req.focus}\n" if req.focus else "")
        + "\nOutput 4-6 directives, ONE PER LINE, exactly as:\n"
        "FUNCTION | OWNER | PRIORITY | TITLE | RATIONALE\n"
        "FUNCTION = improvement|maintenance|development|correction\n"
        "OWNER = CTO|COO|CFO|CLO (the C-Suite officer best suited)\n"
        "PRIORITY = P1|P2|P3\n"
        "TITLE = max 9 words. RATIONALE = what observation triggered it. No other text."
    )
    _served_before2005 = dict(_PROV["served_by"])
    ceo_raw = await _q(ceo_prompt, "sovereign_evo_ceo", user_text=(req.focus or None))
    directives = _parse_directives(ceo_raw)
    #  W2005 - whether a model answered the triage (what served it, counted as the call ran): its filings say so
    _model_wrote2005 = any(_model_answered(s) for s, n in _PROV["served_by"].items()
                           if n > _served_before2005.get(s, 0))
    if not directives:
        # §8 (W496, FU-120) - the rationale said so honestly and nothing else did: the response still
        # reported curated_by ["AI CEO", "C-Suite", "CoE", "BTO"] and items_proceeding 1, and the page
        # rendered it as the CEO's directive. A directive nobody issued is marked AS a default, and
        # every count and label downstream reads that mark.
        directives = [{
            "id": f"dir-{uuid.uuid4().hex[:8]}", "function": "maintenance", "owner": "COO",
            "priority": "P2", "title": "Routine organism health review",
            "rationale": "No parseable CEO directives; defaulting to a maintenance sweep.",
            "source": "default",
            "source_basis": ("NOT ISSUED BY THE AI CEO - the CEO call returned no line this parser "
                             "could read, so this is the platform's maintenance default"),
        }]

    #  W2004 (P7.5) - A RESOLVED PROPOSAL IS NOT PROPOSED AGAIN; a cycle with nothing justified is dormant
    from agentic_core.api import commissions as _cm2004
    resolved2004 = []
    for d in directives:
        held = _cm2004.resolved_for("seo_directive", directive_need(d), [])
        if held and held.get("state") in _cm2004.RESOLVED:
            d["resolved_already"] = {"commission_id": held["id"], "state": held["state"]}
            resolved2004.append({"title": d["title"], "commission_id": held["id"], "state": held["state"]})
    if directives and len(resolved2004) == len(directives):
        line = _cm2004.record_dormant_cycle(cycle_id, resolved2004, SEO_PRINCIPAL)
        roadmap = {"cycle_id": cycle_id, "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                   "duration_ms": int((time.perf_counter() - start) * 1000), "introspection": state,
                   "ceo_directives": directives, "previous_cycle": previous_cycle, "bto_roadmap": "",
                   "curated_by": ["AI CEO"], "items_proceeding": 0, "items_rejected": 0, "items_unevaluated": 0,
                   "state": "dormant", "dormant": line, "resolved_already": resolved2004, "commission_ids": [],
                   "change_control_submissions": [],
                   "items_basis": ("every directive matched a resolved commission with unchanged evidence, so none "
                                   "was evaluated, sequenced or submitted"),
                   "curated_by_basis": "the CEO call issued the directives; nothing further was called (dormant)"}
        _save_roadmap(roadmap)
        roadmap["commissions"] = _commissions_now([])          # the answer reads them as the roadmap route does
        return roadmap
    directives = [d for d in directives if not d.get("resolved_already")]

    # 3. C-Suite delegation — assigned executives evaluate their directives
    directive_text = "\n".join(
        f"- [{d['owner']} | {d['function']} | {d['priority']}] {d['title']} — {d['rationale']}"
        for d in directives
    )
    csuite_prompt = (
        "You are the C-Suite of the VSB. The CEO has delegated these improvement directives to "
        "their named owners. Each owner returns a crisp executive verdict.\n\n"
        f"{directive_text}\n\n"
        "Output ONE LINE PER directive, exactly as:\n"
        "TITLE | VERDICT | EFFORT | EXECUTION_NOTE\n"
        "VERDICT = proceed|defer|reject. EFFORT = S|M|L. EXECUTION_NOTE = one sentence. No other text."
    )
    csuite_raw = await _q(csuite_prompt, "sovereign_evo_csuite", user_text=(req.focus or None))

    # Merge verdicts back onto directives (best-effort title match)
    verdicts: Dict[str, Dict[str, str]] = {}
    for line in csuite_raw.splitlines():
        if "|" not in line:
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) >= 4:
            verdicts[parts[0].lower()] = {"verdict": parts[1].lower(), "effort": parts[2].upper(), "note": parts[3]}
    for d in directives:
        v = verdicts.get(d["title"].lower())
        if not v:  # fuzzy: first verdict whose title is a prefix
            for k, vv in verdicts.items():
                if k[:12] and k[:12] in d["title"].lower():
                    v = vv
                    break
        # §8 (W496, FU-120) - `.get("verdict", "proceed")` made "no C-Suite line matched this
        # directive" indistinguishable from "the C-Suite said proceed", and the count of items
        # proceeding was then a count of directives nobody had evaluated. A missing verdict is
        # None with its basis, and it does not vote.
        d["verdict"] = (v or {}).get("verdict") if v else None
        d["verdict_source"] = "csuite" if v else "default: no C-Suite verdict was parsed for this directive"
        d["effort"] = (v or {}).get("effort") if v else None
        d["execution_note"] = (v or {}).get("note", "") if v else ""

    # 4. CoE quality gate + BTO sequencing into a transformation roadmap
    # §8 (W496, FU-120) - "not reject" counted every directive with no verdict at all as proceeding.
    # The three states are counted apart: a directive the C-Suite passed, one it rejected, and one it
    # never evaluated. Only an EVALUATED proceed is sequenced as a decision; an unevaluated directive
    # is still passed to the BTO (the work may be real) but is named as unevaluated.
    proceed = [d for d in directives if d.get("verdict") == "proceed"]
    rejected = [d for d in directives if d.get("verdict") == "reject"]
    unevaluated = [d for d in directives if d.get("verdict") is None]
    bto_input = "\n".join(
        f"- [{d['owner']} | {d['function']} | {d['priority']} | effort {d['effort'] or 'not sized'}] "
        f"{d['title']}" + ("" if d.get("verdict") else "  (NO C-SUITE VERDICT - not evaluated)")
        for d in (proceed + unevaluated)
    )
    bto_prompt = (
        "You are the Centres of Excellence (quality/standards) and the Business Transformation "
        "Office (sequencing) of the VSB. Given the CEO directives and C-Suite verdicts below, "
        "quality-gate them and sequence them into a transformation roadmap.\n\n"
        f"{bto_input}\n\n"
        "## CoE Quality Gate (standards and risks to honour — 2-3 bullets)\n"
        "## Transformation Roadmap\n"
        "  - NOW (this cycle): items\n  - NEXT: items\n  - LATER: items\n"
        "## Governance (which items must go to the Change Control Agency, and why)"
    )
    bto_roadmap = await _q(bto_prompt, "sovereign_evo_bto", user_text=(req.focus or None))

    roadmap = {
        "cycle_id": cycle_id,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "duration_ms": int((time.perf_counter() - start) * 1000),
        "introspection": state,
        "ceo_directives": directives,
        "previous_cycle": previous_cycle,          # W828 (FU-907)
        "bto_roadmap": bto_roadmap,
        # §8 (W496, FU-120) - the four curators were a literal on every cycle, including the cycles
        # where the CEO issued nothing this parser could read and no C-Suite verdict was returned. The
        # list now names only the tiers that produced something, and the basis says what the others did.
        "curated_by": (["AI CEO"] if any(d.get("source") != "default" for d in directives) else [])
                      + (["C-Suite"] if any(d.get("verdict") is not None for d in directives) else [])
                      + ["CoE", "BTO"],
        "curated_by_basis": (
            ("the CEO call returned directives this parser could read; "
             if any(d.get("source") != "default" for d in directives) else
             "the CEO call returned no directive this parser could read, so the maintenance default "
             "stood in; ")
            + (f"{sum(1 for d in directives if d.get('verdict') is not None)} of {len(directives)} "
               f"directive(s) carry a parsed C-Suite verdict; ")
            + "the CoE and BTO sections are the text those two prompts returned"),
        "items_proceeding": len(proceed),
        "items_rejected": len(rejected),
        "items_unevaluated": len(unevaluated),
        "items_basis": (f"{len(proceed)} directive(s) carry a parsed 'proceed', {len(rejected)} a "
                        f"'reject', and {len(unevaluated)} were never evaluated - an unevaluated "
                        f"directive is not a decision to proceed"),
        "resolved_already": resolved2004,                # W2004 - left out of this cycle: resolved before
        "commission_ids": [],
        #  W3007 (OS-02b, P15.11) - an AI role's proposal row per directive naming a lead: proposed, never decided
        "capability_proposals": file_lead_proposals(cycle_id, proceed + unevaluated),
    }

    # 5. Optional governance hand-off to the Change Control Agency (real integration)
    submitted = []
    if req.submit_to_change_control:
        try:
            from agentic_core.api import change_control as cca
            for d in proceed:
                if d["priority"] == "P1" or d["function"] == "correction":
                    #  W2004 - a need a commission already holds (resolved or open) is not filed again
                    _held2004 = _cm2004.resolved_for("seo_directive", directive_need(d), [])
                    if _held2004:
                        submitted.append({"title": d["title"], "cca_id": None, "commission_id": _held2004["id"],
                                          "not_filed": (f"commission {_held2004['id']} already holds this need "
                                                        f"({_held2004.get('state')})")})
                        continue
                    change = await cca.submit_change(cca.SubmitChangeRequest(
                        title=d["title"],
                        change_type="code_change" if d["function"] == "correction" else "config_minor",
                        description=f"[Sovereign Evolution · {d['function']} · owner {d['owner']}] {d['rationale']}",
                        rationale=d.get("execution_note", ""),
                        affected_systems=[d["owner"]],
                        submitted_by=SEO_PRINCIPAL,
                        #  W2005 - a directive a model issued is decided only by a person. N03 review 1: read over
                        #  every call of the cycle so far (the C-Suite's note is the rationale filed), not the triage's
                        model_written=bool(_model_wrote2005 or any(_model_answered(s) for s in _PROV["served_by"])),
                    ))
                    _sub2004 = {
                        "title": d["title"],
                        "cca_id": change.get("cca_id") if isinstance(change, dict) else None,
                        "impact_tier": change.get("impact_tier") if isinstance(change, dict) else None,
                        "status": change.get("status") if isinstance(change, dict) else None,
                    }
                    #  W2004 - the directive's commission, in proposed with its Change Control id
                    try:
                        _c2004 = _cm2004.propose(
                            source_kind="seo_directive", source_ref={"cycle_id": cycle_id, "directive_id": d["id"]},
                            need=directive_need(d), criteria=[], cca_id=_sub2004["cca_id"],
                            effective_tier=_sub2004["impact_tier"], by_principal=SEO_PRINCIPAL)
                        _sub2004["commission_id"] = _c2004["id"]
                        roadmap["commission_ids"].append(_c2004["id"])
                    except _cm2004.Refused as _r2004:
                        _sub2004["commission_refused"] = _r2004.said
                    submitted.append(_sub2004)
        except Exception as e:
            submitted.append({"error": str(e)})
    # W506 (P2.4/FU-187, sweep S13.5) - AN EMPTY LIST IS NOT AN ANSWER. The hand-off rule selects only a P1
    # or a self-correction, and on the floor the single directive is a defaulted P2 maintenance item - so a
    # user who ticked the box saw an empty list with no reason, which reads as a failure rather than as a
    # rule that matched nothing. The rule is NOT widened (routing every maintenance item into the Owner's
    # governance queue would bury it); it is stated.
    _eligible = [d for d in proceed if d["priority"] == "P1" or d["function"] == "correction"]
    _prios = sorted({str(d.get("priority")) for d in proceed})
    _funcs = sorted({str(d.get("function")) for d in proceed})
    roadmap["change_control_submissions"] = submitted
    roadmap["change_control_handoff"] = {
        "requested": bool(req.submit_to_change_control),
        "directives_considered": len(proceed),
        "met_the_rule": len(_eligible),
        "submitted": len([x for x in submitted if x.get("cca_id")]),
        "rule": ("a directive is handed to Change Control automatically only when its priority is P1 or its "
                 "function is correction - a maintenance or development item at P2/P3 is recorded on the "
                 "roadmap and not queued, so the Owner's governance queue stays readable"),
        "priorities_present": _prios,
        "functions_present": _funcs,
        "why_nothing_was_submitted": (
            None if not req.submit_to_change_control or _eligible else
            (f"nothing was submitted: {len(proceed)} directive(s) were considered and none met the rule. "
             f"Priorities present: {', '.join(_prios) or 'none'}; functions present: "
             f"{', '.join(_funcs) or 'none'}. This is the rule matching nothing, not a submission "
             f"failing.")),
        "why_not_requested": (None if req.submit_to_change_control else
                              "the run did not ask for a Change Control hand-off"),
    }

    _save_roadmap(roadmap)

    # Biomimetic signal: the organism evolved itself
    try:
        from agentic_core.organism.biobus import biobus
        biobus.fire_signal("cognitive", "sovereign_evolution.cycle",
                           f"{len(directives)} directives curated", 0.8)
    except Exception:
        pass

    roadmap["commissions"] = _commissions_now(roadmap["commission_ids"])     # W2004 - read now, not saved
    return roadmap


@router.get("/roadmap")
async def current_roadmap():
    roadmap = _load_roadmap()
    if not roadmap:
        return {"roadmap": None, "message": "No cycle has run yet. POST /cycle to generate one."}
    #  W2004 (P7.5) - the roadmap reads its commissions: the state each holds now (a read; nothing is written)
    if isinstance(roadmap.get("commission_ids"), list):
        roadmap["commissions"] = _commissions_now([str(i) for i in roadmap["commission_ids"]])
    return roadmap
