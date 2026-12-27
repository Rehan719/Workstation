"""
Evolution Engine — AI-generated system improvement proposals.

The IDBO can observe its own state (projects, immune health, biometrics) and
propose improvements to itself. Users vote to accept or reject proposals.

  GET  /api/v191/evolution/proposals         — list current proposals
  POST /api/v191/evolution/proposals/generate — ask AI to generate new proposals
  POST /api/v191/evolution/proposals/{id}/approve
  POST /api/v191/evolution/proposals/{id}/reject
  GET  /api/v191/evolution/history           — approved/rejected log
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from agentic_core.config import data_path

from fastapi import APIRouter, Depends, HTTPException
from agentic_core.auth.core import get_current_user, require_admin   # W1096 (FU-1272)
from pydantic import BaseModel

from agentic_core.ai.gateway import gateway
from agentic_core.api._ai_provenance import (reply_evidence as _reply_evidence)   # W727

router = APIRouter(prefix="/evolution", tags=["evolution"])

_STORE = data_path("evolution_proposals.json")


def _load() -> list[dict]:
    """W1096 (FU-1272) - the proposals, read whole or refused. A store that could not be read was taken for none:
    the list said nothing was pending, a decision said a proposal was not found, and the next generation wrote its
    proposals over the store, replacing what it held (W472). It is said as that now, with why."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        rows = read_json_strict(_STORE, [], expect=list)
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=(
            f"{e}; the evolution proposals could not be read, so none is listed, decided or added")) from e
    return [p for p in rows if isinstance(p, dict)]


def _change(change) -> None:
    """FU-3800 - the proposals read, changed and written under the lock an erasure takes; nothing is written when the
    account that asked has ended."""
    from agentic_core import made_files
    from agentic_core.config import store_lock
    with store_lock(_STORE):
        made_files.refuse_ended()
        rows = _load()
        if change(rows) is not False:
            _save(rows)


def _decide(proposal_id: str, **said) -> bool:
    """One proposal's decision, put on the row as it stands now: one erased meanwhile is not written back."""
    found: list[dict] = []

    def change(rows):
        found.extend(p for p in rows if p["id"] == proposal_id)
        for p in found:
            p.update(said)
        return bool(found)
    _change(change)
    return bool(found)


def _save(proposals: list[dict]) -> None:
    from agentic_core.config import atomic_write_json
    atomic_write_json(_STORE, proposals)


def _mirror_cca_outcomes(proposals: list[dict]) -> list[dict]:
    """Arms-length reconciliation: a proposal routed to Change Control mirrors ITS CCA's outcome
    (approved/implemented → approved; rejected → rejected) — the fragment can no longer diverge from
    the governed decision.
    W1975 (F05) - in memory only: a read writes nothing (P5.10 clause 1), so the outcome is mirrored into the answer
    each time it is read and the store is left as it was; the governed decision is Change Control's own record."""
    for p in proposals:
        if p.get("status") == "under_change_control" and p.get("cca_id"):
            try:
                from agentic_core.api.change_control import _load_change, awaiting_board_ratification
                c = _load_change(p["cca_id"]) or {}
                if awaiting_board_ratification(c):
                    continue   # W464 (FU-012) — not approved until the Board ratifies it
                if c.get("status") in ("approved", "implemented"):
                    p["status"] = "approved"
                    p["resolved_at"] = c.get("implemented_at") or c.get("reviewed_at")
                elif c.get("status") == "rejected":
                    p["status"] = "rejected"
                    p["resolved_at"] = c.get("reviewed_at")
            except Exception:
                pass
    return proposals


#  W3104 (merged round G08; FU-2185's fourth reading) - A PROPOSAL MADE WITH A PERSON'S OWN CONTEXT is that person's:
#  it carries their account id (maker_account_id) and is listed only to them (and an administrator, by may_record), so
#  one account's words never reach another's list. A proposal made from the platform's reading alone names no account.
#  The platform's reading counts projects and names none, a customer business's projects left out.
def _listed3104(user, p: dict) -> bool:
    from agentic_core.auth import owner_ids as _oi3104
    maker = p.get("maker_account_id")
    return maker is None or _oi3104.may_record(user if isinstance(user, dict) else None, maker)


@router.get("/proposals")
async def get_proposals(status: str = "pending", user: dict | None = Depends(get_current_user)):
    """Return proposals filtered by status (pending | under_change_control | approved | rejected | all).
    Proposals routed to Change Control mirror their CCA's governed outcome."""
    proposals = [p for p in _mirror_cca_outcomes(_load()) if _listed3104(user, p)]   # W3104 - FU-2185
    if status != "all":
        proposals = [p for p in proposals if p.get("status") == status]
    return proposals


class GenerateRequest(BaseModel):
    context: str = ""


@router.post("/proposals/generate")
async def generate_proposals(req: GenerateRequest, user: dict | None = Depends(get_current_user)):
    """
    Observe system state and generate AI improvement proposals.
    """
    #  W1975 (F05) - the reserved screen at this door, on the person's words, before anything is composed
    from agentic_core.legal import specialist as _sp1975
    _sp1975.refuse_at_door("these proposals", "platform", ("the context", req.context))
    _load()   # W1096 (FU-1272) - a store that cannot be read is refused before any model runs
    system_context = ""
    try:
        from agentic_core.projects.api import _all_projects
        from agentic_core.auth import owner_ids as _oi3104
        #  W3104 (FU-2185) - the platform's reading: counts only, naming no account, a customer business's left out
        projects = [p for p in _all_projects() if _oi3104.customer_entity_of(p) is None]
        stages: dict[str, int] = {}
        for p in projects:
            stages[p.stage] = stages.get(p.stage, 0) + 1
        system_context += f"Projects: {len(projects)} total — {stages}\n"
    except Exception:
        system_context += "Projects: unavailable\n"

    try:
        from agentic_core.organism.immune import immune
        imm = immune.status()
        system_context += (
            f"Immune health: {imm['health']} ({imm['threat_level']}), "
            f"errors in window: {imm['errors_in_window']}\n"
            f"({imm.get('observed_basis') or 'calls observed: not reported'})\n"      # W658
        )
    except Exception:
        system_context += "Immune: unavailable\n"

    try:
        #  W746 - the one host observation, in words that say WHICH machine and over what window
        from agentic_core.organism.host_observation import prompt_line as _host_line
        system_context += _host_line() + "\n"
    except Exception:
        pass

    if req.context:
        system_context += f"User context: {req.context}\n"

    prompt = (
        "You are the Evolution Engine of an Intelligent Digital Biomimetic Organism (IDBO) "
        "called Workstation. Your role is to observe the system's state and propose "
        "concrete, actionable improvements.\n\n"
        f"Current system state:\n{system_context}\n"
        "Generate exactly 4 improvement proposals. For each, provide:\n"
        "PROPOSAL_N | TYPE | TITLE | DESCRIPTION | IMPACT | RATIONALE\n\n"
        "Where:\n"
        "  TYPE: UX_OPTIMIZATION | PERFORMANCE | RESILIENCE | FEATURE | PROCESS\n"
        "  IMPACT: High | Medium | Low\n"
        "  TITLE: max 10 words\n"
        "  DESCRIPTION: 1-2 sentences, specific and actionable\n"
        "  RATIONALE: why now, what observation triggered this\n\n"
        "Output only the 4 PROPOSAL lines, no other text."
    )

    # W506 (P2.2) - a LEGACY namespace, but a MOUNTED one (/api/v191), so it is converted rather than
    # retired: removing a mounted route is an API-surface change and P2.4's bar requires that to be
    # stated explicitly by the round that does it.
    #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): the platform's state and the person's context
    from agentic_core.ai import data_class as _dc1754
    with _dc1754.by_rule(["platform operations"], prompt):
        #  W3104 follow-up (FU-276) - the person's own context is kept under the person: owner_id threads the signed-in
        #  person (as the other domain tools pass it), so their erasure reaches what the gateway kept; nobody with sign-in off
        _er = await gateway.query_meta(prompt, agent="evolution_engine", augment=False, user_text=(req.context or None),
                                       owner_id=(user.get("username") if isinstance(user, dict) else None))
    raw = _er.get("output", "")

    new_proposals = []

    for line in raw.splitlines():
        line = line.strip()
        if not line.upper().startswith("PROPOSAL_"):
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) < 6:
            continue
        try:
            proposal = {
                "id": f"ep-{uuid.uuid4().hex[:8]}",
                "type": parts[1].upper().replace(" ", "_"),
                "title": parts[2],
                "description": parts[3],
                "impact": parts[4].capitalize(),
                "rationale": parts[5],
                "status": "pending",
                "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
            if req.context:                      # W3104 (FU-2185) - a person's own context makes the proposal theirs
                from agentic_core.auth import owner_ids as _oi3104m
                proposal["maker_account_id"] = _oi3104m.maker_of(user if isinstance(user, dict) else None)
            new_proposals.append(proposal)
        except Exception:
            continue

    _served = _er.get("served_by")
    if not new_proposals:
        #  ledger v17 R4.0 / R6.1 - a canned proposal used to be filed here, with a type, an impact and a
        #  rationale nothing produced, counted as `generated: 1` and approvable into Change Control. Nothing
        #  parsed, so nothing is proposed and NOTHING IS STORED; the answer says so and shows what came back.
        return {**_reply_evidence(_served), "generated": 0, "proposals": [], "served_by": _served,
                "basis": ("the serving resource returned no line in the PROPOSAL_ format this route parses, so "
                          "nothing was proposed and nothing was stored"),
                "raw": raw[:200]}
    for _p in new_proposals:
        _p["served_by"] = _served                  # which resource wrote this proposal, on the row itself
    _change(lambda rows: rows.extend(new_proposals))
    return {**_reply_evidence(_served), "generated": len(new_proposals), "proposals": new_proposals, "served_by": _served}


#  ledger v17 R4.0 / R6.1 - the default this module filed until that round, kept ONLY so a row of it that is
#  already in a store can be recognised: such a row is not a proposal anything generated.
_REMOVED_DEFAULT = ("Review AI provider failover strategy", "System observation triggered this review.")


def _is_removed_default(p: dict) -> bool:
    return (p.get("title"), p.get("rationale")) == _REMOVED_DEFAULT and not p.get("served_by")


#  W1096 (FU-1272) - a proposal is to change the platform itself, so deciding it is an administrator's, as sovereign
#  evolution's decisions are (W505); with sign-in off, the one person's using this machine
@router.post("/proposals/{proposal_id}/approve")
async def approve_proposal(proposal_id: str, user: dict = Depends(require_admin)):
    """Approving a self-modification proposal now files a REAL Change Control request and holds the
    proposal `under_change_control` — the arms-length chain (LOW auto-approve when healthy;
    MEDIUM/HIGH AI review; CRITICAL blocked; HIGH/CRITICAL twin pre-validation) decides, not this
    fragment. Previously this endpoint self-approved outside all governance."""
    proposals = _load()
    for p in proposals:
        if p["id"] == proposal_id:
            if p.get("status") == "under_change_control" and p.get("cca_id"):
                return {"status": "under_change_control", "proposal_id": proposal_id,
                        "cca_id": p["cca_id"], "note": "Already with the Change Control Agency."}
            if p.get("status") in ("approved", "rejected"):
                return {"status": p["status"], "proposal_id": proposal_id, "cca_id": p.get("cca_id"),
                        "note": "Already resolved — no duplicate Change Control request filed."}
            if _is_removed_default(p):
                raise HTTPException(status_code=409, detail=(
                    f"Proposal {proposal_id} is the default this route used to file when no proposal parsed: "
                    f"its title, type, impact and rationale were written by nothing. It is not filed with "
                    f"Change Control. Reject it, or generate again."))
            from agentic_core.api.change_control import submit_change, SubmitChangeRequest
            impact = str(p.get("impact", "Medium")).lower()
            change_type = {"high": "platform_upgrade", "medium": "capability_add",
                           "low": "config_minor"}.get(impact, "capability_add")
            cca = await submit_change(SubmitChangeRequest(
                title=f"[evolution] {p.get('title', proposal_id)}"[:120],
                change_type=change_type,
                description=str(p.get("description", ""))[:800],
                rationale=str(p.get("rationale", "Evolution-engine proposal (v191 fragment)"))[:400],
                affected_systems=["evolution"], submitted_by="evolution:v191",
                rollback_plan="Proposal only — no action taken until governed implementation."))
            p["status"] = "approved" if cca.get("status") == "approved" else "under_change_control"
            p["cca_id"] = cca.get("cca_id")
            p["resolved_at"] = (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                                if p["status"] == "approved" else None)
            if not _decide(proposal_id, status=p["status"], cca_id=p["cca_id"], resolved_at=p["resolved_at"]):
                #  FU-3800 - its maker was erased while the change was filed: the change just filed loses their words too
                from agentic_core.person_rows import change_words
                change_words(str(p["cca_id"]))
                p["title"] = None
            return {"status": p["status"], "proposal_id": proposal_id, "title": p.get("title"),
                    "cca_id": p["cca_id"], "impact_tier": cca.get("impact_tier"),
                    "governance": "arms-length via the Change Control Agency"}
    raise HTTPException(status_code=404, detail=f"Proposal {proposal_id} not found.")


@router.post("/proposals/{proposal_id}/reject")
async def reject_proposal(proposal_id: str, user: dict = Depends(require_admin)):   # W1096 (FU-1272)
    if _decide(proposal_id, status="rejected", resolved_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())):
        return {"status": "rejected", "proposal_id": proposal_id}
    raise HTTPException(status_code=404, detail=f"Proposal {proposal_id} not found.")


@router.get("/history")
async def evolution_history(user: dict | None = Depends(get_current_user)):
    proposals = [p for p in _mirror_cca_outcomes(_load()) if _listed3104(user, p)]   # W1975 (F05); W3104 (FU-2185)
    resolved = [p for p in proposals if p.get("status") in ("approved", "rejected")]
    return {
        "resolved": resolved,
        "total_approved": sum(1 for p in resolved if p["status"] == "approved"),
        "total_rejected": sum(1 for p in resolved if p["status"] == "rejected"),
    }
