"""
Projects API — the core entity that binds the MVP spine together.

Every AI workflow in Workstation runs inside a Project. A Project has:
  - A subject kind (science, religion, education, law, care, employment — taxonomy DOMAINS — plus the
    legacy extras 'technology' and 'general'). W505: this field is called `realm` for compatibility with
    stored projects, and it has never held a taxonomy realm; the real realm axis is `taxonomy_realm`.
  - A domain/type (saas, research, content, service, product, policy, curriculum)
  - A lifecycle stage: concept → prototype → commercialise
  - A set of AI-generated outputs linked to synthesis download URLs

Endpoints
---------
POST   /projects/                  create project
GET    /projects/                  list all projects
GET    /projects/{id}              get single project
PATCH  /projects/{id}              update title / description
DELETE /projects/{id}              delete project + outputs
POST   /projects/{id}/run          run AI workflow → SSE stream of tokens
POST   /projects/{id}/advance      advance stage (concept→prototype→commercialise)
GET    /projects/{id}/outputs      list generated outputs for a project
"""

from __future__ import annotations

import json
import os
import re
import time
import uuid
from pathlib import Path
from agentic_core.config import atomic_write_json, data_path       # W1517: atomic_write_json
from typing import AsyncIterator, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from agentic_core.interop.agui.adapter import respond as agui_respond   # W3313 (G21): the one adapter call
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, PrivateAttr

from agentic_core.auth.core import get_current_user, request_owner_id, user_can_access
from agentic_core.ai.figures_rule import SAID_TO_THE_MODEL as _FIGURES   # G155 (FU-3443): no invented figure
from agentic_core.auth import owner_ids as _oi2707      # W2707 - a project's owner is its account id

from agentic_core.ai.gateway import gateway
from agentic_core.organism.biobus import biobus

router = APIRouter(prefix="/projects", tags=["projects"])

# ── Persistence ───────────────────────────────────────────────────────────────
_STORE = Path((os.getenv("PROJECTS_DIR") or str(data_path("projects"))))
_STORE.mkdir(parents=True, exist_ok=True)

Stage = Literal["concept", "prototype", "commercialise"]
STAGE_ORDER: list[Stage] = ["concept", "prototype", "commercialise"]

# W505 (P2.5) — THE AXES, VALIDATED AGAINST THE TAXONOMY. Measured: every key below is a DOMAIN
# (six are exactly taxonomy.DOMAINS) or one of two extras in neither axis; NONE is a taxonomy REALM
# ('enterprise', 'learning', 'developing', 'scholarship'). This field has never held a realm. It is not
# renamed — stored projects hold these values and are readers of it (W495) — but it is now validated
# against what it actually holds, and the real realm axis is ADDED beside it (see `realm` below).
_SUBJECT_KINDS: tuple[str, ...] = ("technology", "general")   # in neither taxonomy axis, kept for stored rows


def _valid_subject(value: str) -> tuple[str, str]:
    """Normalise this API's `realm` field and say WHICH AXIS the value came from.

    W505 (P2.5) — this field receives two different axes depending on how the user arrived, and both are
    legitimate today:
      * ProjectsHub's picker sends a CANONICAL REALM (its options are CANON_REALMS; W321 corrected that
        list because "domains were listed as realms").
      * A domain hub's StartProjectCTA navigates with realm=care / law / education / science — a DOMAIN.
    An earlier version of this validated against DOMAINS alone, which would have rejected every
    picker-created project's realm and silently replaced it with "general" — the very defect this item is
    about, one layer over, and invisible because the fallback is itself a valid value.

    Returns (value, source). Nothing is rejected that the product can currently send; what changes is that
    the stored row now SAYS which axis its value belongs to instead of leaving a reader to guess."""
    from agentic_core.taxonomy import DOMAINS, REALMS
    v = str(value or "").strip().lower()
    if v in DOMAINS:
        return v, "taxonomy domain"
    if v in REALMS:
        return v, "taxonomy realm"
    if v in _SUBJECT_KINDS:
        return v, "legacy value, in neither taxonomy axis"
    return "general", f"unrecognised ({v or 'empty'}) — fell back to 'general'"


REALM_PROMPTS: dict[str, str] = {
    "technology":  "Frame this for technology: the product and its architecture.",
    "science":     "Frame this for science: the research and its route to use.",
    "religion":    "Frame this for a faith community's project: its organisation and community design. Give no religious ruling and compose no scripture.",
    "education":   "Frame this for education: the curriculum and how people learn.",
    "law":         "Frame this for law and policy: information, never legal advice.",
    "care":        "Frame this for care: the service and its care pathway, never clinical advice.",
    "employment":  "Frame this for work and careers: the workforce and career development.",
    "general":     "Frame this for an enterprise: its strategy and its product.",
}

STAGE_PROMPTS: dict[Stage, str] = {
    "concept": (
        "Generate a detailed Concept Document for the following project. "
        "Include: executive summary, problem statement, proposed solution, "
        "target market, key differentiators, and initial risk assessment. "
        "Be specific, actionable, and commercially rigorous."
    ),
    "prototype": (
        "Generate a Prototype Specification for the following project. "
        "Include: core feature set (MVP scope), technical architecture overview, "
        "user journey map, success metrics, and a 30-day build plan. "
        "Be concrete — name actual technologies, APIs, and workflows."
    ),
    "commercialise": (
        "Generate a Commercialisation Playbook for the following project. "
        "Include: go-to-market strategy, pricing model, customer acquisition channels, "
        "the assumptions the person must fill in (customers, prices, costs), partnership opportunities, and launch checklist. "
        "Be specific: timelines and named channels. " + _FIGURES
    ),
}


# ── Models ────────────────────────────────────────────────────────────────────

class ProjectOutput(BaseModel):
    output_id: str
    stage: Stage
    created_at: float
    download_url: str
    preview: str  # first 400 chars of the generated text
    # §13 (W495, FU-131, S12.6) - the run's done frame already reports served_by and is_external, and
    # this record dropped both: the saved preview, the downloaded .txt and the exported .md all carried
    # no provenance, so a deterministic-floor scaffold read as an "AI deliverable". Provenance travels
    # with the output, not beside it.
    served_by: Optional[str] = None
    is_external: bool = False
    provenance_basis: str = ""


class Project(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    # W364 — the owner this project belongs to. Stamped SERVER-side on create; legacy projects
    # written before ownership existed carry None and are admin-only (never leaked to a tenant).
    owner_id: Optional[str] = None
    #  W2707 - WHOSE IT IS, BY THE ACCOUNT'S ID (auth/owner_ids.py): owner_id stays the owner's name, for display; the
    #  id it is bound to (null: no account's, the administrator's only), why and when. Kept on the file, never answered.
    owner_account_id: Optional[str] = Field(default=None, exclude=True)
    owner_account_basis: Optional[str] = Field(default=None, exclude=True)
    owner_account_bound_at: Optional[str] = Field(default=None, exclude=True)
    title: str
    description: str
    realm: str = "general"          # W505: a DOMAIN or a legacy value — see _valid_subject
    domain: str = "product"
    taxonomy_realm: str = "enterprise"      # W505 (P2.5) — the taxonomy's realm axis
    realm_source: str = ""                  # W505 — which axis `realm` came from, said not guessed
    stage: Stage = "concept"
    status: Literal["idle", "running", "done", "error"] = "idle"
    created_at: float = Field(default_factory=time.time)
    updated_at: float = Field(default_factory=time.time)
    outputs: list[ProjectOutput] = Field(default_factory=list)
    #  THE WORDS A PERSON FIRST WROTE, kept once at creation with the time. No edit writes these two fields.
    #  A project made before they existed carries neither, and is never back-filled from its current
    #  description: that would present an edited text as the first one.
    first_description: Optional[str] = None
    first_description_at: Optional[float] = None
    #  W867 (FU-1043) - WHETHER THIS PROJECT WAITS ON A PERSON. Derived on each read from the proposals pending for
    #  it - the one place this application records a decision a person owes - and never written to its file (_save
    #  leaves it out), so it cannot outlive the proposal it was read from.
    waiting_on_person: Optional[dict] = None
    #  BM-11 (W3112, merged round G38; FU-2642) - THE CUSTOMER BUSINESS a project imported by a migration belongs to
    #  (owner_ids.CUSTOMER_STORES["projects"] names this field, so an administrator reaches it only under a grant), and
    #  where it came from {mandate_id, ws_id, source_ref}. A project made here carries neither.
    vsb_id: Optional[str] = None
    imported: Optional[dict] = None
    _kept: bool = PrivateAttr(default=False)     # FU-3826 - it has a file: one gone since is never written back


class CreateProjectRequest(BaseModel):
    title: str
    description: str
    realm: str = "general"          # W505: a DOMAIN or a legacy value — see _valid_subject
    domain: str = "product"
    # W505 (P2.5) — the taxonomy's realm axis, ADDED rather than written over `realm` above. It changes
    # the DEPTH and REGISTER of what is generated (taxonomy.realm_directive), which no project generation
    # consulted before. Validated by normalise_realm, so an unknown value becomes the canonical default
    # instead of being stored as a realm that does not exist.
    taxonomy_realm: str = "enterprise"


class UpdateProjectRequest(BaseModel):
    #  A field this record does not hold is REFUSED with its name. It was accepted and dropped, so an edit of
    #  "status" answered 200 and changed nothing.
    model_config = ConfigDict(extra="forbid")
    title: Optional[str] = None
    description: Optional[str] = None


# ── Storage helpers ───────────────────────────────────────────────────────────

def _path(project_id: str) -> Path:
    return _STORE / f"{project_id}.json"


def _load(project_id: str) -> Project:
    p = _path(project_id)
    if not p.exists():
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
    project = Project(**json.loads(p.read_text()))
    project._kept = True
    return project


def _load_scoped(project_id: str, user: dict | None) -> Project:
    """W364 — load a project the caller is entitled to. A project owned by someone else is
    indistinguishable from one that does not exist (404-never-403), so the store cannot be probed
    for other tenants' ids. Auth-off single-user mode is unguarded by design."""
    project = _load(project_id)
    if not _oi2707.may_reach(user, project):                  # W2707 - by the account id, never the name
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
    from agentic_core.ai import words_owner as _wo186         # G186 review 1 - whose words the project holds
    _wo186.reads_anothers(user, lambda: _oi2707.is_mine(user, project), f"the project {project_id}", project.title,
                          project.description)
    return project


def project_for_caller(project_id: str, user: dict | None) -> Project:
    """F04 (W1974) - THE ONE HELPER a route that takes a project id in its body reads it through: the project within the
    caller's own, exactly as GET /api/v1/projects/{project_id} reads it (_load_scoped): another person's project is
    answered as an id that names no project (404, the same sentence), never 403; an id of any other shape than a
    project's names none. POST /api/v290/ceo/generate-blueprint and POST /api/v1/factory/produce call it before
    anything is composed or written."""
    if not isinstance(project_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", project_id):
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found")
    return _load_scoped(project_id, user)


GONE186 = "the project was deleted while this ran, so nothing was kept"


def _owner_now(project: Project) -> None:
    """FU-3826 - whose the project is now, read from its file: a run begun before a give-back held the old account."""
    now = _oi2707.as_it_stands(_path(project.id), {})
    for k, v in now.items():
        setattr(project, k, v)


def _save(project: Project) -> None:
    from agentic_core.config import store_lock
    with store_lock(_STORE):                         # the lock an erasure, a deletion and a give-back take
        if project._kept and not _path(project.id).exists():
            raise RuntimeError(GONE186)
        _owner_now(project)
        project.updated_at = time.time()
        #  W1517 (FU-1919) - WRITTEN WHOLE BY REPLACE (atomic_write_json: a temporary file in the same folder, flushed and
        #  fsynced, then os.replace), as the model's own JSON gives the record; write_text emptied the file first, so a
        #  kill or a crash mid-write left the project truncated. A write that fails leaves the old record whole.
        record = json.loads(project.model_dump_json(exclude={"waiting_on_person"}))   # W867: derived
        record.update(_oi2707.keys_of(project))      # W2707 - the binding is kept on the file (never in an answer)
        atomic_write_json(_path(project.id), record)
        project._kept = True


def _projects_read() -> tuple[list[Project], int]:
    """Every project record, newest first, and how many could not be read (W1087): a skipped record is counted,
    so the one list of what waits on a person says a project it could not read rather than nothing waiting."""
    projects, unread = [], 0
    for f in sorted(_STORE.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            projects.append(Project(**json.loads(f.read_text())))
        except Exception:
            unread += 1
    return projects, unread


def _all_projects() -> list[Project]:
    return _projects_read()[0]


# ── Output persistence (reuses synthesis download dir) ───────────────────────
_OUTPUTS_DIR = Path((os.getenv("SYNTHESIS_OUTPUT_DIR") or str(data_path("synthesis_outputs"))))
_OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)


def _save_output(project: Project, text: str,
                 served_by: str | None = None, is_external: bool = False) -> ProjectOutput:
    output_id = uuid.uuid4().hex
    # W495 (FU-131, S12.6) - the file on disk is what a Download hands the user, so the label goes INTO
    # it (the W490 rule: provenance travels with the output, and a browser-side helper cannot reach a
    # file served straight off disk).
    _basis = ("composed by the deterministic in-house floor - not model-generated analysis"
              if (served_by or "native") == "native" and not is_external else
              f"generated by {served_by}" + (" (external provider)" if is_external else " (in-house model)")
              if served_by else "provenance not recorded for this output")
    out_path = _OUTPUTS_DIR / f"{output_id}.txt"
    #  G186 step 4, review 1 - a project deleted, or erased with its owner, while its document was being written: no
    #  document is left behind it, and the project is not written back
    if not _path(project.id).exists():
        raise RuntimeError("the project was deleted while its document was being written, so nothing was kept")
    _owner_now(project)
    from agentic_core import made_files as _mf186      # G186 step 4 (FU-3824) - whose it is, kept before the text is
    _mf186.record(output_id, out_path.name, project.owner_id, _oi2707.keys_of(project), kind="project",
                  project_id=project.id, title=project.title)
    out_path.write_text(f"_[{_basis}]_\n\n{text}", encoding="utf-8")
    output = ProjectOutput(
        output_id=output_id,
        stage=project.stage,
        created_at=time.time(),
        download_url=f"/api/v1/synthesis/download/{output_id}",
        preview=text[:400],
        served_by=served_by,
        is_external=is_external,
        provenance_basis=_basis,
    )
    project.outputs.append(output)
    return output


# ── Governance proposals (models + helpers — routes registered BEFORE /{project_id}) ──

_PROPOSALS_DIR = Path((os.getenv("PROPOSALS_DIR") or str(data_path("proposals"))))
_PROPOSALS_DIR.mkdir(parents=True, exist_ok=True)


class Proposal(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    project_id: str
    project_title: str
    from_stage: Stage
    to_stage: Stage
    status: Literal["pending", "approved", "rejected"] = "pending"
    votes_for: int = 0
    votes_against: int = 0
    created_at: float = Field(default_factory=time.time)
    #  W678 (OWNER RULING 2026-10-12) - when the project this proposal is about was DELETED while it was pending.
    #  It stayed "pending" for ever with nothing to say why it could never be approved.
    project_deleted_at: Optional[float] = None
    #  review 1 of G14 (W1798): who decided the proposal and when (the decision card says the vote is recorded as theirs)
    decided_by: Optional[str] = None
    decided_at: Optional[float] = None
    _kept: bool = PrivateAttr(default=False)     # FU-3826 - it was read from its file, as a project's says
    #  G186 step 4 (FU-3824) - whose it is: its project's owner, so that it can be erased and carried with their records and
    #  is theirs still once the project is deleted. The binding is kept on the file, never answered (as a project's is)
    owner_id: Optional[str] = None
    owner_account_id: Optional[str] = Field(default=None, exclude=True)
    owner_account_basis: Optional[str] = Field(default=None, exclude=True)
    owner_account_bound_at: Optional[str] = Field(default=None, exclude=True)


#  review 1 of G14 (W1798): what an AI acting is told when it tries to vote on a proposal
AI_NEVER_VOTES = ("A proposal is decided only by a person: an AI (the loop's principals, an AI tester's account) never "
                  "approves or rejects one. Nothing was recorded.")


#  W678 (OWNER RULING 2026-10-12) - A GOVERNANCE PROPOSAL IS THE ONLY DOOR THAT MOVES A STAGE. The direct route
#  answers 410 and names the door; its code is kept below this switch, not removed.
DIRECT_ADVANCE_RETIRED = True


def _save_proposal(p: Proposal) -> None:
    #  W1517 (FU-1919) - written whole by replace, as a project's record is
    from agentic_core.config import store_lock
    with store_lock(_PROPOSALS_DIR):                  # FU-3826 - its owner as it stands now; one erased since stays erased
        try:
            atomic_write_json(_PROPOSALS_DIR / f"{p.id}.json", _oi2707.as_it_stands(
                _PROPOSALS_DIR / f"{p.id}.json", {**json.loads(p.model_dump_json()), **_oi2707.keys_of(p)}, kept=p._kept))
        except _oi2707.Gone:
            raise HTTPException(status_code=404, detail="Proposal not found") from None
        p._kept = True


def _read_proposal(f: Path) -> Proposal:
    p = Proposal(**json.loads(f.read_text()))
    p._kept = True
    return p


def _load_proposal(proposal_id: str) -> Proposal:
    f = _PROPOSALS_DIR / f"{proposal_id}.json"
    if not f.exists():
        raise HTTPException(status_code=404, detail="Proposal not found")
    return _read_proposal(f)


def _proposals_read() -> tuple[list[Proposal], int]:
    """Every proposal record, newest first, and how many could not be read (W867): a skipped record is counted."""
    out, unread = [], 0
    for f in sorted(_PROPOSALS_DIR.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            out.append(_read_proposal(f))
        except Exception:
            unread += 1
    return out, unread


def _whose186(proposal: Proposal, project: "Project | None"):
    """G186 step 4 - what a proposal's reader is judged by: its project; once that is gone, the owner the proposal itself
    names; None (an administrator's alone) for one of an earlier version, which names nobody."""
    return project if project is not None else proposal if proposal.owner_id else None


def _all_proposals() -> list[Proposal]:
    return _proposals_read()[0]


def _waiting_on_person(project: "Project", read: tuple[list[Proposal], int] | None = None) -> dict:
    """W867 (FU-1043) - whether this project waits on a person's decision, from the proposals pending for it. A
    proposal raised from a stage the project has left is still pending, and is said so: approving it is refused, so
    a person's rejection is what closes it. When a record could not be read, a pending one may be among them, and
    that is said rather than answered as nothing waiting."""
    proposals, unread = read if read is not None else _proposals_read()
    pending = [p for p in proposals
               if p.status == "pending" and p.project_id == project.id and p.project_deleted_at is None]
    unread_said = (f" {unread} proposal record(s) could not be read, so another pending one may not be shown."
                   if unread else "")
    where = "the Governance Hub's proposals"
    if pending:
        on = []
        for p in pending:
            what = f"a decision on the proposal to move it from '{p.from_stage}' to '{p.to_stage}'"
            if p.from_stage != project.stage:
                what += (f"; the project is now at '{project.stage}', so approving it is refused and rejecting "
                         f"it closes it")
            on.append({"proposal_id": p.id, "what": what, "since": p.created_at})
        return {"waiting": True, "on": on, "where": where,
                "basis": "read now from the proposals pending for this project; never stored." + unread_said}
    if unread:
        return {"waiting": None, "on": [], "where": where,
                "basis": (f"{unread} proposal record(s) could not be read, so whether one of them is pending for "
                          f"this project is not known.")}
    return {"waiting": False, "on": [], "where": where, "basis": "no proposal for this project is pending."}


def _with_waiting(project: "Project", read: tuple[list[Proposal], int] | None = None) -> "Project":
    project.waiting_on_person = _waiting_on_person(project, read)
    return project


# ── Static-path routes MUST come before /{project_id} ─────────────────────────

@router.get("/stats/summary")
async def project_stats(user: dict | None = Depends(get_current_user)) -> dict:
    """Aggregated portfolio metrics derived from the projects on disk the caller may see. W883 (FU-1061) - with
    sign-in on they are the caller's own: these figures counted every person's portfolio."""
    if user is not None and not isinstance(user, dict):
        user = None
    projects = [p for p in _all_projects() if _oi2707.may_reach(user, p)]      # W2707 - by the account id
    from agentic_core.auth.core import tester_labels as _tl1900, testers_counted as _tc1900
    _testers1900 = _tc1900(_tl1900(projects))          # W1900 (the tester-record key) - testers' projects among those counted, said
    by_stage: dict[str, int] = {"concept": 0, "prototype": 0, "commercialise": 0}
    by_realm: dict[str, int] = {}
    total_outputs = 0
    for p in projects:
        by_stage[p.stage] = by_stage.get(p.stage, 0) + 1
        by_realm[p.realm] = by_realm.get(p.realm, 0) + 1
        total_outputs += len(p.outputs)
    #  W746 - the one host observation. A figure it could not read was 0.0 here, which the Home page printed as
    #  an idle machine; it is None now, with its reason.
    from agentic_core.organism.host_observation import observe as _observe_host
    _host = _observe_host()["host"]
    cpu, mem = _host["cpu_percent"], _host["memory_percent"]

    total = len(projects)

    return {
        **_testers1900,
        "total_projects": total,
        "by_stage": by_stage,
        "by_realm": by_realm,
        "total_outputs": total_outputs,
        "active": sum(1 for p in projects if p.status == "running"),
        "complete": sum(1 for p in projects if p.stage == "commercialise"),
        "cpu_percent": None if cpu is None else round(cpu, 1),
        "memory_percent": None if mem is None else round(mem, 1),
        "cpu_window_seconds": _host["cpu_window_seconds"],
        "host_basis": f"{_host['cpu_basis']} | {_host['memory_basis']}",
        #  W642 (FU-655, ledger v14 R5) - this was min(1, 0.70 + 0.02 x the number of projects): a formula
        #  over a COUNT, returned as a health figure. Nothing measures swarm health here. The key stays so a
        #  reader of it gets a statement rather than a KeyError, and the statement is that it is not measured.
        "swarm_health": None,
        "swarm_health_basis": "not measured: no instrument here observes the swarm's health",
    }


@router.get("/governance/proposals", response_model=list[Proposal])
async def list_proposals(user: dict | None = Depends(get_current_user)) -> list[Proposal]:
    """W883 (FU-1061) - the proposals on projects the caller may see. With sign-in on this listed every person's
    proposals, and with them their project ids. A proposal whose project is gone has no owner to match, so it is
    shown only to whoever may see unowned records."""
    if user is not None and not isinstance(user, dict):
        user = None
    owners = {p.id: p for p in _all_projects()}           # W2707 - a project's owner is its account id
    return [pr for pr in _all_proposals() if _oi2707.may_reach(user, _whose186(pr, owners.get(pr.project_id)))]


@router.post("/governance/proposals/{proposal_id}/vote", response_model=Proposal)
async def vote_proposal(proposal_id: str, approve: bool = True,
                        user: dict | None = Depends(get_current_user)) -> Proposal:
    if user is not None and not isinstance(user, dict):
        user = None
    proposal = _load_proposal(proposal_id)
    #  W883 (FU-1061) - a proposal is decided only by someone who may see its project. Any signed-in person could
    #  approve another person's proposal, and so advance their project. Not found, never forbidden (W364).
    try:
        _owner883 = _load(proposal.project_id)              # W2707 - the project itself: its owner's account id
    except HTTPException:
        _owner883 = _whose186(proposal, None)
    if not _oi2707.may_reach(user, _owner883):
        raise HTTPException(status_code=404, detail="Proposal not found")   # F04 (W1974) - as an unknown id's, word for word
    if proposal.status != "pending":
        raise HTTPException(status_code=400, detail=f"Proposal already {proposal.status}.")
    #  review 1 of G14 (W1798): a vote is a person's own; an AI acting never casts one, and nothing is recorded
    from agentic_core.org.meetings import is_ai as _is_ai_g14r1
    if _is_ai_g14r1(user):
        raise HTTPException(status_code=403, detail=AI_NEVER_VOTES)
    from agentic_core.auth.core import auth_enabled as _ae_g14r1
    proposal.decided_by = (str(user.get("username")) if (_ae_g14r1() and isinstance(user, dict) and user.get("username"))
                           else "not identified (single-user mode: sign-in is off)")
    proposal.decided_at = time.time()
    # §5 (W495, FU-131, S10.1) — this approved first and applied blindly. The proposal RECORDS the
    # stage it was raised from, and nothing checked it, so approving a stale concept->prototype proposal
    # after the project had reached commercialise moved the stage BACKWARD while the page said "stage
    # advanced". And `except Exception: pass` meant approving a proposal whose project had been DELETED
    # returned 200 "approved" with nothing advanced. A decision must not be recorded as taken when the
    # thing it decides cannot be done: both cases now refuse, and nothing is written.
    if approve:
        try:
            project = _load(proposal.project_id)
        except HTTPException:
            raise HTTPException(status_code=404, detail=(
                f"The project this proposal refers to ({proposal.project_id}) no longer exists, so the "
                f"stage cannot advance. Nothing was approved."))
        if project.stage != proposal.from_stage:
            raise HTTPException(status_code=409, detail=(
                f"This proposal was raised from '{proposal.from_stage}' and the project is now at "
                f"'{project.stage}'. Approving it would set the stage to '{proposal.to_stage}'"
                + (" — backwards." if STAGE_ORDER.index(proposal.to_stage) < STAGE_ORDER.index(project.stage)
                   else " — from a stage it has left.")
                + " Nothing was approved; raise a new proposal from the current stage."))
        project.stage = proposal.to_stage
        project.status = "idle"
        _save(project)          # a save that fails must surface, never be swallowed
        proposal.votes_for += 1
        proposal.status = "approved"
    else:
        proposal.votes_against += 1
        proposal.status = "rejected"
    _save_proposal(proposal)
    return proposal


# ── CRUD endpoints ────────────────────────────────────────────────────────────

@router.post("/", response_model=Project, status_code=201)
async def create_project(req: CreateProjectRequest,
                         user: dict | None = Depends(get_current_user)) -> Project:
    # W505 (P2.5) — the two axes, resolved ONCE. `realm` may carry either a taxonomy domain or a
    # canonical realm depending on the entry path (the picker sends a realm, a domain hub's CTA sends a
    # domain), so the axis is determined first and the canonical realm is seeded from it when that is what
    # arrived — otherwise from the request's own `taxonomy_realm`.
    from agentic_core.taxonomy import REALMS as _REALMS, normalise_realm as _norm
    _subject = _valid_subject(req.realm)
    _tax_realm = _norm(_subject[0] if _subject[0] in _REALMS else req.taxonomy_realm)
    project = Project(
        owner_id=request_owner_id(user),   # W364 — server-stamped; a client cannot claim an owner
        title=req.title,
        description=req.description,
        first_description=req.description,
        first_description_at=time.time(),
        # W505 (P2.5) — validated against the taxonomy, and the row says which axis the value is from.
        # When `realm` IS a canonical realm (the picker's path), it also seeds `taxonomy_realm`, so a
        # picker-created project carries the realm the user chose rather than the field's default.
        realm=_subject[0],
        realm_source=_subject[1],
        taxonomy_realm=_tax_realm,
        domain=req.domain.lower(),
    )
    _oi2707.bind_model(project, "owner_id", user)        # W2707 - bound to the maker's account id on save
    _save(project)
    biobus.fire_signal("sensory", "projects.create",
                       f"New project: {req.title} [{req.realm}/{req.domain}]", 0.5)
    return _with_waiting(project)                             # W867 (FU-1043)


@router.get("/", response_model=list[Project])
async def list_projects(user: dict | None = Depends(get_current_user)) -> list[Project]:
    # W364 — a tenant sees only their own projects (auth-off returns everything, unchanged)
    _read867 = _proposals_read()                      # W867 (FU-1043) - read once for the whole list
    from agentic_core.auth.core import labelled_models as _lm1900       # W1900 (the tester-record key) - a tester's said as one
    return _lm1900([_with_waiting(p, _read867) for p in _all_projects() if _oi2707.may_reach(user, p)])   # W2707


@router.get("/{project_id}", response_model=Project)
async def get_project(project_id: str, user: dict | None = Depends(get_current_user)) -> Project:
    return _with_waiting(_load_scoped(project_id, user))      # W867 (FU-1043)


@router.patch("/{project_id}", response_model=Project)
async def update_project(project_id: str, req: UpdateProjectRequest,
                         user: dict | None = Depends(get_current_user)) -> Project:
    project = _load_scoped(project_id, user)
    if req.title is not None:
        project.title = req.title
    if req.description is not None:
        project.description = req.description
    _save(project)
    return _with_waiting(project)                             # W867 (FU-1043) - an edit says it too


@router.delete("/{project_id}", status_code=204)
async def delete_project(project_id: str, confirm_title: str | None = None,
                         user: dict | None = Depends(get_current_user)) -> None:
    # W364 — deletion is destructive and was previously unscoped: any signed-in user could
    # permanently delete another user's project. Scoped now (404 when not the caller's).
    project = _load_scoped(project_id, user)
    #  W971 (P5.14 clause 6) - an act that cannot be undone is not performed on a general yes: the project's title,
    #  typed back, is what deletes it. Asked only of the caller who may delete it, so the store cannot be probed.
    if confirm_title != project.title:
        raise HTTPException(status_code=409, detail=(
            "Not deleted: deleting a project cannot be undone, so it needs the project's title typed back exactly "
            "(confirm_title), and it was not."))
    from agentic_core.config import store_lock
    with store_lock(_STORE):
        _path(project_id).unlink(missing_ok=True)
    from agentic_core.auth import one_delete                       # G193 (FU-3552)
    one_delete.journal("project", project_id, user)
    #  W678 - a proposal still pending for this project is told so, with the time. Nothing else about it changes:
    #  approving it already refuses (the project is gone), and now the record says why.
    for _p in _all_proposals():
        if _p.project_id == project_id and _p.status == "pending" and _p.project_deleted_at is None:
            _p.project_deleted_at = time.time()
            try:
                _save_proposal(_p)
            except HTTPException:                        # erased meanwhile: nothing is left to tell
                pass


# ── AI Run endpoint (SSE streaming) ──────────────────────────────────────────

@router.post("/{project_id}/run")
async def run_project(project_id: str,
                      user: dict | None = Depends(get_current_user), request: Request = None) -> StreamingResponse:
    """
    Stream AI-generated content for this project's current stage.
    SSE format:
      data: {"token": "..."}          — incremental token
      data: {"done": true, "output_id": "...", "download_url": "..."}  — final
      data: {"error": "..."}          — on failure
    """
    project = _load_scoped(project_id, user)
    if project.status == "running":
        raise HTTPException(status_code=409, detail="Project is already running")
    #  review 1 of G38 - a project assimilated from a customer business (BM-11) holds the customer's own words (the
    #  customer_import class): they never reach a model, so nothing of it is composed (before it is marked running)
    if project.imported:
        from agentic_core.ai.data_class import CUSTOMER_IMPORT_REFUSED
        raise HTTPException(status_code=409, detail=CUSTOMER_IMPORT_REFUSED)
    #  W1744 (M18; FU-1906 part b) - THE SCREEN AT THIS DOOR, before anything is composed or stored (before the project is marked running)
    from agentic_core.legal import specialist as _sp1744
    _sp1744.refuse_at_door("this project", "project", ("the project's title", project.title),
                           ("the project's description", project.description), ("the project's domain", project.domain))

    project.status = "running"
    _save(project)

    system_prompt = REALM_PROMPTS.get(project.realm, REALM_PROMPTS["general"])
    stage_instruction = STAGE_PROMPTS[project.stage]
    # W505 (P2.5) — the realm axis DOES something now. taxonomy.py says "realm changes the DEPTH and
    # REGISTER of what is generated", and no project generation consulted it: the prompt named
    # `project.realm` (a domain) and nothing else. The directive is prepended so the axis is real.
    from agentic_core.taxonomy import normalise_realm as _nr, realm_directive as _rd
    _realm = _nr(getattr(project, "taxonomy_realm", "") or "enterprise")
    full_prompt = (
        f"{_rd(_realm)}\n\n"
        f"{stage_instruction}\n\n"
        f"Project title: {project.title}\n"
        f"Project description: {project.description}\n"
        f"Subject: {project.realm} · Domain: {project.domain} · Realm: {_realm}\n\n"
        f"Produce a comprehensive, professional document now."
    )

    async def event_stream() -> AsyncIterator[str]:
        accumulated = ""
        completed = False
        biobus.fire_signal("cognitive", "projects.run", f"{project.title} [{project.stage}]", 0.6)
        try:
            fin: dict = {}
            # W451 — stream_meta: the done frame discloses who served it and whether the profile shaped it
            # P2.2 (W511) — stated, not inherited: the prompt is already composed from this project's
            # own record, so no cross-request recall is wanted here.
            # §17.5 invariant 1 (W343, FU-276) — the caller's identity reaches the memory layer, or what they asked for is stored where even they cannot recall it.
            _owner_id = user.get("username") if isinstance(user, dict) else None
            #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): the project, of its subject and domain
            from agentic_core.ai import data_class as _dc1754
            with _dc1754.by_rule([project.realm, project.domain], full_prompt):
                async for ev in gateway.stream_meta(full_prompt, agent="projects", augment=False, owner_id=_owner_id,
                                                    user_text=(chr(10).join(x for x in (   # W651 (FU-675)
                                                        project.title, project.description) if x) or None)):
                    if "token" in ev:
                        accumulated += ev["token"]
                        safe = ev["token"].replace("\n", "\\n")
                        yield f'data: {{"token": {json.dumps(safe)}}}\n\n'
                    elif ev.get("done"):
                        fin = ev
            if fin.get("guardrail_passed") is False:
                accumulated = fin.get("output") or accumulated   # persist the replacement, never the violation

            # Persist and close out
            output = _save_output(project, accumulated,
                                  served_by=fin.get("served_by"),
                                  is_external=bool(fin.get("is_external")))
            project.status = "done"
            _save(project)
            completed = True
            biobus.record_operation("project_run", "projects.run", success=True, payload=f"{project.title}")
            why_stayed = (fin.get("data_class") or {}).get("kept_on_platform")
            yield (
                f'data: {{"done": true, "output_id": "{output.output_id}", '
                f'"download_url": "{output.download_url}", '
                f'"served_by": {json.dumps(fin.get("served_by"))}, "is_external": {json.dumps(bool(fin.get("is_external")))}, '
                #  FU-3774 - the reply's own reason, when it stayed (and nothing when it did not): the frame said what
                #  served it and not why
                + (f'"kept_on_platform": {json.dumps(why_stayed)}, ' if why_stayed else "") +
                f'"profile_applied": {json.dumps(bool(fin.get("profile_applied")))}, '
                f'"model_tokens": {json.dumps(fin.get("model_tokens"))}, '        # W776 (FU-1105)
                f'"model_tokens_basis": {json.dumps(fin.get("model_tokens_basis"))}, '
                f'"preview": {json.dumps(output.preview)}}}\n\n'
            )
        except Exception as exc:
            project.status = "error"
            if _path(project.id).exists():                # never written back once it is deleted or erased (G186)
                _save(project)
            biobus.record_operation("project_run", "projects.run", success=False)
            yield f'data: {{"error": {json.dumps(str(exc))}}}\n\n'
        finally:
            # Client disconnected before stream finished — reset so user can retry
            if not completed:
                try:
                    stale = _load(project_id)
                    if stale.status == "running":
                        stale.status = "idle"
                        _save(stale)
                except Exception:
                    pass

    return agui_respond(request, event_stream(), route="/api/v1/projects/{project_id}/run", user=user)


# ── Stage advancement ─────────────────────────────────────────────────────────

@router.post("/{project_id}/advance", response_model=Project)
async def advance_stage(project_id: str,
                        user: dict | None = Depends(get_current_user)) -> Project:
    """
    Advance the project's lifecycle stage: concept → prototype → commercialise.
    Guard: at least one output must exist at the current stage before advancing.
    """
    project = _load_scoped(project_id, user)
    if DIRECT_ADVANCE_RETIRED:
        raise HTTPException(status_code=410, detail=(
            f"Advancing a stage directly is retired, so '{project.title}' was NOT advanced. A stage moves only "
            f"when a governance proposal is approved: raise one with POST /api/v1/projects/{project.id}/propose-advance "
            f"and decide it in the Governance Hub."))
    current_idx = STAGE_ORDER.index(project.stage)

    if current_idx >= len(STAGE_ORDER) - 1:
        raise HTTPException(
            status_code=400,
            detail="Project is already at the final stage (commercialise).",
        )

    has_output_at_stage = any(o.stage == project.stage for o in project.outputs)
    if not has_output_at_stage:
        raise HTTPException(
            status_code=422,
            detail=f"Run the AI workflow at least once in the '{project.stage}' stage before advancing.",
        )

    #  ledger v17 (FU-965) - a proposal to advance this project was pending, this route advanced the stage
    #  anyway, and the proposal stayed pending. While one is pending the decision belongs to it.
    _pending965 = next((p for p in _all_proposals()
                        if p.status == "pending" and p.project_id == project.id), None)
    if _pending965 is not None:
        raise HTTPException(status_code=409, detail=(
            f"A governance proposal to advance this project from '{_pending965.from_stage}' to "
            f"'{_pending965.to_stage}' is pending ({_pending965.id}), so the stage was NOT advanced here. "
            f"Approve or reject that proposal in the Governance Hub; the stage moves when it is approved."))

    prev_stage = project.stage
    project.stage = STAGE_ORDER[current_idx + 1]
    project.status = "idle"
    _save(project)
    biobus.fire_signal(
        "motor", "projects.advance",
        f"{project.title}: {prev_stage} → {project.stage}",
        0.7,
    )
    return project


# ── Outputs list ──────────────────────────────────────────────────────────────

@router.get("/{project_id}/outputs", response_model=list[ProjectOutput])
async def list_outputs(project_id: str,
                       user: dict | None = Depends(get_current_user)) -> list[ProjectOutput]:
    project = _load_scoped(project_id, user)
    return list(reversed(project.outputs))


# ── Governance propose-advance (per-project, needs project_id) ────────────────

@router.post("/{project_id}/propose-advance", response_model=Proposal, status_code=201)
async def propose_advance(project_id: str,
                          user: dict | None = Depends(get_current_user)) -> Proposal:
    """
    Create a governance proposal to advance this project's stage.
    The stage does NOT advance until the proposal is approved via GovernanceHub.
    """
    project = _load_scoped(project_id, user)
    current_idx = STAGE_ORDER.index(project.stage)
    if current_idx >= len(STAGE_ORDER) - 1:
        raise HTTPException(status_code=400, detail="Already at final stage.")
    has_output = any(o.stage == project.stage for o in project.outputs)
    if not has_output:
        raise HTTPException(
            status_code=422,
            detail=f"Run the AI workflow at the '{project.stage}' stage before requesting advancement.",
        )
    # §5 (W495, FU-131, S10.1) — clicking Propose Advance twice created two pending proposals for the
    # same step, which is how a STALE proposal came to exist: advance by other means, then approve the
    # leftover and the stage moves backward. One pending proposal per project and from_stage.
    for _p in _all_proposals():
        if (_p.status == "pending" and _p.project_id == project.id
                and _p.from_stage == project.stage):
            raise HTTPException(status_code=409, detail=(
                f"A pending proposal to advance this project from '{project.stage}' already exists "
                f"({_p.id}). Approve or reject that one rather than raising a second."))
    proposal = Proposal(
        project_id=project.id,
        project_title=project.title,
        from_stage=project.stage,
        to_stage=STAGE_ORDER[current_idx + 1],
        owner_id=project.owner_id,                     # G186 step 4 - the project's owner, whoever proposed it
        **_oi2707.keys_of(project),
    )
    _save_proposal(proposal)
    return proposal


# ══ BM-11 (W3112, merged round G38; P16.14; FU-2642) - PROJECTS IMPORTED BY A MIGRATION ═════════════════════════════
#  An established business's projects arrive through this writer only (migration/assimilate.py): its title and
#  description as stated, the mandate's representative as its owner (bound to their account id), the customer business
#  it belongs to (vsb_id) and where it came from (imported). Its first description is the imported text, with its
#  original time. Nothing is generated for it and no model is asked. An upsert by its Workstation id.
def imported_project_id(ws_id: str) -> str:
    import hashlib
    return "imp" + hashlib.sha256(str(ws_id).encode("utf-8")).hexdigest()[:29]


def import_project(user: dict | None, vsb_id: str, ws_id: str, title: str, description: str, *, mandate_id: str,
                   source_ref: str) -> Project:
    from agentic_core.auth.core import request_owner_id
    pid = imported_project_id(ws_id)
    if _path(pid).exists():
        return _load(pid)
    t = " ".join(str(title or "").split())[:200]
    d = str(description or "")[:20000]
    if not t:
        raise ValueError("an imported project has a title; nothing was written")
    now = time.time()
    project = Project(id=pid, owner_id=request_owner_id(user), title=t, description=d, first_description=d,
                      first_description_at=now, vsb_id=vsb_id,
                      imported={"mandate_id": mandate_id, "ws_id": ws_id, "source_ref": source_ref})
    _oi2707.bind_model(project, "owner_id", user)
    _save(project)
    return project

