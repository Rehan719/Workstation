"""The commission: what the loop is asked to do, on what authority, with what, to what testable outcome, and how
that outcome was verified (W2004, P7.5; merged round N03 with W2005, P7.6).

A commission is a RECORD the existing actors write and read (the Sovereign Evolution Office, the Appraisal Cell, the
Board, the CEO cascade); it decides nothing and acts on nothing: Change Control decides, the Instrument Cell verifies,
the jobs (N04) act. Each carries:
  id, scope ("platform", or an entity id: W2013 opens entity scope), source {kind, ref}, need {what, where, when,
  evidence} (the platform state read), authority {cca_id, effective_tier, ratified}, resources {ic_spec_digest},
  outcome {criteria: in the Instrument Cell's shape}, verification {verify_run_id, result}, max_exposure (an integer,
  optional), state, digest, principals {role: account id} and history [{from, to, by_principal, at, evidence}].

STATES, each move a compare-and-set on the state read under the store's lock (the caller names the state it read; a
move from any other answers 409 STATE_CHANGED and writes nothing):
  proposed -> authorised   the Change Control record named by authority.cca_id is approved, read NOW, not waiting
                           for the Board, and its body is the body decided (M23's digest); else AUTHORITY_NOT_APPROVED,
                           AUTHORITY_AWAITS_RATIFICATION or AUTHORITY_BODY_CHANGED
  authorised -> in_progress  a job is named (NO_JOB; N04 reads it against its jobs store)
  in_progress -> delivered   an artefact is named (NO_ARTEFACT)
  delivered -> verified      a recorded verify run read now against the commission's criteria, every one assessed
                           and met (NO_VERIFY_RUN, NO_CRITERIA, CRITERION_NOT_ASSESSED, CRITERION_UNMET)
  in_progress|delivered -> failed   a reason (NO_REASON); a verify run named is read and kept with it
  proposed|authorised|in_progress -> deferred   a reason (NO_REASON)
  proposed -> dormant      a reason: nothing justified it (NO_REASON)
  W3000 (FU-2284; OD-O8) - NO LOOP PRINCIPAL ENDS A PERSON'S COMMISSION. A loop principal's verified, failed or deferred
  on a commission past proposed (one a person's Change Control decision authorised) moves it to held_for_person, with
  the move it proposed kept under `held_for_person` (verified is held as verified_by_loop); a person (an administrator,
  or the single user with sign-in off) then accepts it (moves to the held state, its prerequisite read again) or
  declines it (moves back to the state it was held from). A loop principal never moves a held commission.
A move not in this table answers 409 TRANSITION_NOT_ALLOWED. Each prerequisite is named in the refusal; nothing is
written on a refusal. The history is appended, never rewritten.

WHO MOVES IT (W2005): authorised and dormant by the proposer, in_progress and delivered by the builder, verified and
failed by the verifier, deferred by the reviewer, each a loop principal of that role, or an administrator (a person);
any other loop principal is refused 403 PRINCIPAL_NOT_NAMED, the same body for every role. The verifier is never the
account that delivered or started the work (SEPARATION_OF_DUTIES, by account id). With sign-in off the single user
moves it.

DEDUPE: digest = sha256 of (source kind, the need's what, where and evidence, the criteria). A proposal whose digest
matches a commission in verified, failed (with its reason) or deferred is refused 409 RESOLVED_ALREADY naming it; one
matching a commission still open is refused OPEN_ALREADY. Changed evidence is a new digest, and is accepted. W3000
(FU-2284): a model's resolution is no resolution - a commission held_for_person, or one a loop principal moved to
failed or deferred (a record written before W3000), does not bar a new proposal of the same need.

ISOLATION: platform scope is read by an administrator and the loop's principals; an entity's commission by that
entity's owner and an administrator; every other id is answered 404 with the body and headers of an id that names
nothing, and the caller's scope is checked before any prerequisite (nothing of another scope's commission leaks
through a 409). The GETs write nothing.

THE STORE: data/commissions.json, one file, read whole and strictly (a store that cannot be read refuses: 503), written
atomically under its lock. It holds platform state, the loop's role names and, on each move, the moving account's id
(an administrator is written as "administrator", never by name: N03 review 2), no person's name (entity scope, with its
erasure, is W2013's).

  GET  /api/v1/organism/commissions                         - the caller's commissions
  GET  /api/v1/organism/commissions/{commission_id}         - one
  POST /api/v1/organism/commissions/{commission_id}/transition  {from_state, to, evidence}

W2013 (P7.14; merged round G07, absorbing N07) - AN ENTITY IMPROVES ITSELF INSIDE ITS OWN SCOPE, ON THE FLOOR.
  POST /api/v1/organism/commissions/entity/{vsb_id}  {what, where, evidence}
An entity's FOUNDER (its owner, by account id: owner_ids.is_owner) opens a commission over the entity's OWN RECORDS only
(where: its plan, its compliance screens, its deliverables, or its books' read-only view: ENTITY_RECORDS); never code,
never the platform's files: a job of the loop's code kinds is refused for it (ENTITY_NO_CODE), and its work runs on the
native floor or the local model (an outside use is refused by the money ledger for any entity commission, whatever the
switch says: agentic_core/ai/spend_ledger.py). Its authority is the entity's own Board's ratification, made by the
founder as the entity's Board (the evidence board_ratified: true), not a platform Change Control record; its outcome is
the Instrument Cell's criteria, as every commission's. An entity's commission is SEEN AND MOVED BY ITS FOUNDER ONLY: a
second entity's owner, a reviewer account, a loop principal and an administrator who is not its founder each meet the
answer of an id that names nothing (404, the same body), and a POST naming an entity the caller does not own is
answered as one naming no entity. The founder's words (the need's what and evidence) are erased with them (the erasure's
hook table, row "commissions.json"); the commission and the entity are never deleted. The heartbeat's entity rotation
reads an entity's commissions through for_entity(), which answers that entity's own and nothing else.

W2014 (P7.12 clause 2; merged round G07, absorbing N07) - THE TRACE.
  GET  /api/v1/organism/commissions/{commission_id}/trace
One commission's chain, read now and written nowhere: its source, its Change Control record (status and tier), its
specification (the Instrument Cell's criteria), its jobs (data/jobs, by its id), each job's sandbox and verifier result,
the loop reviewer's outcome and the package (data/jobs/loop_packages), whether the chain landed it (the product never
knows that of itself: "not known to the product" until the chain's close note names the package), and the rows its
close notes name with their status in the register. Every figure is labelled: measured (read now from the platform's
own record), entered by the Owner, or not available (with why). Seen by whoever may see the commission (404 otherwise).
FU-2252 (W2014) - in_progress names a job THIS commission's, in the job store, queued, leased or done (NO_JOB
otherwise: an unknown job, or another commission's).
"""
from __future__ import annotations

import hashlib
import json
import re
import time
import uuid
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from agentic_core.api._strict_models import STRICT
from agentic_core.auth.core import auth_enabled, get_current_user
from agentic_core.config import data_path

router = APIRouter(prefix="/api/v1/organism/commissions", tags=["commissions"])

STATES = ("proposed", "authorised", "in_progress", "delivered", "verified", "failed", "deferred", "dormant",
          "held_for_person")
RESOLVED = ("verified", "failed", "deferred")
TERMINAL = ("verified", "failed", "deferred", "dormant")
SOURCE_KINDS = ("appraisal", "seo_directive", "nonconformance", "register_row", "incident", "problem",
                "experiment_record", "founder_request",
                #  W2208, W2215 (merged round G17; P9.7 clause 7, P9.13 clause 2) - a commission of kind "organisation":
                #  an entity's assignment, and a proposal its AI CEO files from an observation for a person to decide
                "organisation_assignment", "organisation_observation",
                #  G108a (P18.2; FU-3163) - a business development opportunity: its seventeen steps are the `bd` block's
                #  states (agentic_core/org/bd.py); the commission's own states are unchanged
                "bd_opportunity")
#  W2208 (G17) - the kind of a commission an organisation's record is (P9.7 clause 7: "a P7.5 commission of kind
#  organisation"); a loop's commission carries no kind
KINDS = ("organisation",)
#  W2013 (P7.14) - the records an entity's founder may open a commission over: its own, never code or the platform's
ENTITY_RECORDS = ("plan", "compliance_screens", "deliverables", "books_read_only")
#  W2013 - the loop's code kinds, never a job of an entity's commission
CODE_KINDS = ("loop_sandbox_build", "loop_verify", "loop_review", "loop_replay")
ENTITY_FOUNDER = "entity founder"
#  G135 (P18.8; FU-3253) - WORKSTATION'S OWN ORGANISATION'S WORK. An assignment of Workstation's own
#  organisation (agentic_core/org/platform_org.py: scope "platform", its roles' standing duties) proposes a commission of
#  kind "organisation" in the platform's scope. It is NOT the loop's work: it is moved as an entity's is (authorised by
#  Workstation's own Board - an administrator, a person, never a loop principal - its work on its own records only,
#  never code), runs as Workstation's own service identity, and keeps its run outcomes. Every other platform commission
#  is the loop's, unchanged.
PLATFORM_ORG_BOARD = "Workstation's own Board (an administrator, a person)"


#  G145 (P18.6; FU-3175 (c)) - and a proposal of its own loop's, for a person to decide (agentic_core/org/role_terms.py)
ORG_SOURCES = ("organisation_assignment", "organisation_observation")


def org_platform(c: Any) -> bool:
    """Whether this commission is Workstation's own organisation's work (G135), not the loop's."""
    return isinstance(c, dict) and c.get("scope") == "platform" and c.get("kind") == "organisation" \
        and (c.get("source") or {}).get("kind") in ORG_SOURCES
ERASED = "an erased account"
MOVES = {"proposed": ("authorised", "deferred", "dormant"), "authorised": ("in_progress", "deferred"),
         "in_progress": ("delivered", "failed", "deferred"), "delivered": ("verified", "failed")}
#  W3000 (FU-2284) - the moves that end a commission, which a loop principal only proposes once a person authorised it
ENDING = ("verified", "failed", "deferred")
HELD = "held_for_person"
#  W2005 - the loop role that makes each move (an administrator may make any)
MOVED_BY = {"authorised": "proposer", "dormant": "proposer", "in_progress": "builder", "delivered": "builder",
            "verified": "verifier", "failed": "verifier", "deferred": "reviewer"}
#  the prerequisites' names, said in a refusal (not typed into an answer)
PREREQUISITES = ("AUTHORITY_NOT_APPROVED", "AUTHORITY_AWAITS_RATIFICATION", "AUTHORITY_BODY_CHANGED", "NO_JOB",
                 "NO_ARTEFACT", "NO_VERIFY_RUN", "NO_CRITERIA", "CRITERION_NOT_ASSESSED", "CRITERION_UNMET",
                 "NO_REASON", "STATE_CHANGED", "TRANSITION_NOT_ALLOWED", "RESOLVED_ALREADY", "OPEN_ALREADY",
                 "PRINCIPAL_NOT_NAMED", "SEPARATION_OF_DUTIES", "LOOP_STOPPED", "HELD_FOR_PERSON", "ENTITY_NO_CODE")
_ID = re.compile(r"cm-[0-9a-f]{12}")
NOT_FOUND = "No commission was found by that id."
NO_PERSON = ("platform state, the loop's role names and each move's account id; no person's name (an entity's "
             "commission, and its erasure, is W2013's)")


class Refused(Exception):
    """A move or proposal refused for a named prerequisite: nothing was written."""

    def __init__(self, word: str, said: str, status: int = 409, **extra: Any):
        super().__init__(said)
        self.word, self.said, self.status, self.extra = word, said, status, extra

    def http(self) -> HTTPException:
        return HTTPException(status_code=self.status, detail={"refused": self.word, "said": self.said, **self.extra})


def _store():
    return data_path("commissions.json")


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def read_all() -> Dict[str, Any]:
    """The store read whole and strictly: {"commissions": {id: record}, "cycle_log": [...]}. 503 when it cannot be."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        d = read_json_strict(_store(), {"commissions": {}, "cycle_log": []}, expect=dict)
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=(
            f"The commission store could not be read whole ({e.problem}), so nothing was read or written.")) from None
    if not isinstance(d.get("commissions"), dict) or not isinstance(d.get("cycle_log"), list):
        raise HTTPException(status_code=503, detail=(
            "The commission store is not in its shape, so nothing was read or written."))
    return d


def _write(d: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    atomic_write_json(_store(), d)


def _norm(s: Any) -> str:
    return " ".join(str(s or "").split()).casefold()


def digest_of(source_kind: str, need: Dict[str, Any], criteria: List[Any], scope: str = "platform") -> str:
    """sha256 of the source kind, the need's what, where and evidence (normalised; never its when) and the criteria.
    W2013 - an entity's scope is part of its digest (the platform's digests are unchanged), so one entity's commission
    never refuses, or names, another's."""
    body = {**({"scope": str(scope)} if scope and scope != "platform" else {}),"kind": source_kind, "what": _norm(need.get("what")), "where": _norm(need.get("where")),
            "evidence": _norm(json.dumps(need.get("evidence"), sort_keys=True, ensure_ascii=False, default=str)
                              if not isinstance(need.get("evidence"), str) else need.get("evidence")),
            "criteria": criteria or []}
    raw = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def ended_by_loop(c: Dict[str, Any]) -> bool:
    """W3000 (FU-2284) - whether a commission's resolution is a model's: held for a person, or moved to failed or
    deferred by a loop principal (a record written before W3000). Read from the move's history (its mover's role name)."""
    if not isinstance(c, dict):
        return False
    if c.get("state") == HELD:
        return True
    if c.get("state") not in ("failed", "deferred"):
        return False
    from agentic_core.auth.loop_principals import NAMES
    last = next((h for h in reversed(c.get("history") or []) if isinstance(h, dict) and h.get("to") == c.get("state")),
                None)
    return bool(last and last.get("by_principal") in NAMES.values())


def _same_digest(d: Dict[str, Any], digest: str) -> Optional[Dict[str, Any]]:
    """The commission a digest already names that bars a new proposal (resolved, or still open), or None."""
    for c in d["commissions"].values():
        if not isinstance(c, dict) or c.get("digest") != digest or c.get("state") == "dormant":
            continue
        if c.get("state") == "failed" and not str((c.get("verification") or {}).get("reason") or "").strip():
            continue                                    # a failure with no reason resolves nothing
        if ended_by_loop(c):
            continue                                    # W3000 (FU-2284) - a model's resolution is no resolution
        return c
    return None


def resolved_for(source_kind: str, need: Dict[str, Any], criteria: List[Any]) -> Optional[Dict[str, Any]]:
    """Read only: the commission that would refuse this proposal now, or None."""
    return _same_digest(read_all(), digest_of(source_kind, need, criteria))


def dedupe_refusal(c: Dict[str, Any]) -> Refused:
    word = "RESOLVED_ALREADY" if c.get("state") in RESOLVED else "OPEN_ALREADY"
    return Refused(word, (f"commission {c['id']} already holds this need with the same evidence and criteria "
                          f"(state {c.get('state')}); nothing was proposed. Changed evidence is a new proposal."),
                   commission_id=c["id"], state=c.get("state"))


def propose(*, source_kind: str, source_ref: Any, need: Dict[str, Any], criteria: Optional[List[Any]] = None,
            scope: str = "platform", cca_id: Optional[str] = None, effective_tier: Optional[str] = None,
            ic_spec_digest: Optional[str] = None, max_exposure: Optional[int] = None,
            by_principal: str = "system", principal_id: Optional[str] = None, kind: Optional[str] = None,
            opened_by: Optional[str] = None, lead_id: Optional[str] = None,
            bd: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """A new commission in proposed, written under the store's lock after the dedupe is read there. Raises Refused
    (RESOLVED_ALREADY or OPEN_ALREADY) with nothing written. Called in-process by the actors; no route proposes.
    W3007 (OS-02b, P15.11; merged round G29): a commission may NAME a capability lead (lead_id); naming one is a
    proposal and nothing more. It never writes the leads (the register), the lifecycle module or a lock: a change record
    naming any of them is CRITICAL (docs/PROTECTED_PATHS.json), so a person decides it."""
    from agentic_core.config import store_lock
    args = dict(source_kind=source_kind, source_ref=source_ref, need=need, criteria=criteria, scope=scope,
                cca_id=cca_id, effective_tier=effective_tier, ic_spec_digest=ic_spec_digest,
                max_exposure=max_exposure, by_principal=by_principal, principal_id=principal_id, kind=kind,
                opened_by=opened_by, lead_id=lead_id, bd=bd)
    _proposal_valid(**args)
    with store_lock(_store()):
        d = read_all()
        rec = _propose_into(d, **args)
        _write(d)
    return rec


def propose_many(items: List[Dict[str, Any]]) -> List[Any]:
    """G135 (review 2) - several proposals, each exactly as propose() makes it (the same checks, the same dedupe read
    under the lock), with ONE read and ONE write of the store: an entity's due duties filed in one pass. Returns, in
    order, each proposal's record or the Refused/ValueError that stopped it (that one written nothing)."""
    from agentic_core.config import store_lock
    out: List[Any] = [None] * len(items)
    ok = []
    for i, it in enumerate(items):
        try:
            _proposal_valid(**it)
            ok.append(i)
        except (Refused, ValueError) as e:
            out[i] = e
    if not ok:
        return out
    with store_lock(_store()):
        d = read_all()
        for i in ok:
            try:
                out[i] = _propose_into(d, **items[i])
            except (Refused, ValueError) as e:
                out[i] = e
        if any(isinstance(out[i], dict) for i in ok):
            _write(d)
    return out


def _proposal_valid(*, source_kind, lead_id=None, max_exposure=None, kind=None, scope="platform", **_):
    if source_kind not in SOURCE_KINDS:
        raise ValueError(f"source kind {source_kind!r} is not one of {SOURCE_KINDS}")
    if lead_id is not None and not re.fullmatch(r"lead_[a-z0-9_\-]{1,72}", str(lead_id)):
        raise ValueError("a commission names a lead by its lead id (lead_...), never a model's name")
    if max_exposure is not None and (isinstance(max_exposure, bool) or not isinstance(max_exposure, int)):
        raise ValueError("max_exposure is an integer")
    if kind is not None and (kind not in KINDS or not scope or (scope == "platform" and not (
            kind == "organisation" and source_kind in ORG_SOURCES))):
        raise ValueError(f"a commission's kind is one of {KINDS}, and only for an entity's scope (or Workstation's own "
                         "organisation's assignment, G135)")


def _propose_into(d: Dict[str, Any], *, source_kind: str, source_ref: Any, need: Dict[str, Any],
                  criteria: Optional[List[Any]] = None, scope: str = "platform", cca_id: Optional[str] = None,
                  effective_tier: Optional[str] = None, ic_spec_digest: Optional[str] = None,
                  max_exposure: Optional[int] = None, by_principal: str = "system",
                  principal_id: Optional[str] = None, kind: Optional[str] = None, opened_by: Optional[str] = None,
                  lead_id: Optional[str] = None, bd: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The proposal made in the store read under its lock (`d`); the caller writes it."""
    criteria = list(criteria or [])
    digest = digest_of(source_kind, need, criteria, str(scope or "platform"))
    at = _now()
    held = _same_digest(d, digest)
    if held:
        raise dedupe_refusal(held)
    cid = f"cm-{uuid.uuid4().hex[:12]}"
    rec = {"id": cid, "scope": str(scope or "platform"), "source": {"kind": source_kind, "ref": source_ref},
           "need": {"what": need.get("what"), "where": need.get("where"), "when": need.get("when") or at,
                    "evidence": need.get("evidence")},
           "authority": {"cca_id": cca_id, "effective_tier": effective_tier, "ratified": False},
           "resources": {"ic_spec_digest": ic_spec_digest}, "outcome": {"criteria": criteria},
           "verification": {"verify_run_id": None, "result": None}, "max_exposure": max_exposure,
           "state": "proposed", "digest": digest,
           "principals": ({"proposer": principal_id} if principal_id else {}),
           "holds": NO_PERSON,
           "history": [{"from": None, "to": "proposed", "by_principal": by_principal, "at": at,
                        "evidence": {"source": {"kind": source_kind, "ref": source_ref}, "cca_id": cca_id}}]}
    if lead_id is not None:                          # W3007 (OS-02b) - the lead it names: a proposal, no more
        rec["lead_id"] = str(lead_id)
        rec["lead_said"] = ("names a capability lead: a proposal; it never searches, screens, evaluates, promotes "
                            "or retires, and a person decides")
    if kind is not None:                             # W2208 (G17) - an organisation's commission says so
        rec["kind"] = kind
        rec["opened_by"] = opened_by
        rec["works_on"] = ("a person decides it: the organisation's own record (W2208, W2215); never code, never an "
                           "outside model")
        rec["holds"] = ("the words of the member who opened it (the need) and their account id; erased with them, "
                        "never deleted (W2208)")
    if bd is not None:                               # G108a (FU-3163) - the opportunity's path, on this record
        if source_kind != "bd_opportunity":
            raise ValueError("only a bd_opportunity commission carries a business development path")
        rec["bd"] = bd
    d["commissions"][cid] = rec
    return rec


def record_dormant_cycle(cycle_id: str, resolved: List[Dict[str, Any]], by_principal: str) -> Dict[str, Any]:
    """One line on the store's cycle log: a cycle whose every directive was already resolved. Appended, never
    rewritten."""
    from agentic_core.config import store_lock
    line = {"cycle_id": cycle_id, "at": _now(), "by_principal": by_principal, "state": "dormant",
            "line": (f"dormant: all {len(resolved)} directive(s) of cycle {cycle_id} match resolved commissions with "
                     f"unchanged evidence, so nothing was justified and nothing further was called"),
            "resolved": [{"commission_id": r.get("commission_id"), "title": r.get("title")} for r in resolved]}
    with store_lock(_store()):
        d = read_all()
        d["cycle_log"].append(line)
        _write(d)
    return line


# ── who may see and move one ─────────────────────────────────────────────────────────────────────────────────────
def _admin(user) -> bool:
    return (not auth_enabled()) or bool(isinstance(user, dict) and user.get("role") == "admin")


def founder_of(scope: Any, user) -> bool:
    """W2013 (P7.14 clause 3) - whether this caller is the entity's founder (its owner, by account id; an administrator
    only when they own it). With sign-in off the one person owns every entity."""
    if not auth_enabled():
        return True
    if not isinstance(user, dict) or not scope or scope == "platform":
        return False
    from agentic_core.api import vsb as _vsb
    from agentic_core.auth import owner_ids
    try:
        ent = _vsb._load_vsb(str(scope))
    except (OSError, ValueError):
        return False
    return bool(ent) and owner_ids.is_owner(user, ent)


def may_see(c: Optional[Dict[str, Any]], user) -> bool:
    """Whether this caller may read this commission: with sign-in off, every one; the platform's, an administrator and
    a loop principal; an entity's (W2013, P7.14 clause 3), its founder only - an administrator, a reviewer account, a
    loop principal and another entity's owner read it as an id that names nothing."""
    if not isinstance(c, dict):
        return False
    if not auth_enabled():
        return True
    if c.get("scope") == "platform":
        from agentic_core.auth.loop_principals import is_loop_principal
        return _admin(user) or is_loop_principal(user)
    return founder_of(c.get("scope"), user)


def for_entity(vsb_id: str) -> List[Dict[str, Any]]:
    """W2013 (P7.14 clause 3) - what the heartbeat's entity rotation reads of one entity's commissions: that entity's
    own, and nothing of any other scope."""
    return [c for c in read_all()["commissions"].values() if isinstance(c, dict) and c.get("scope") == str(vsb_id)
            and str(vsb_id) != "platform"]


def for_organisation(vsb_id: str) -> List[Dict[str, Any]]:
    """G135 (FU-3253) - an organisation's own commissions: an entity's (for_entity), or, for "platform", Workstation's
    own organisation's (org_platform), never the loop's."""
    if str(vsb_id) != "platform":
        return for_entity(vsb_id)
    return [c for c in read_all()["commissions"].values() if org_platform(c)]


def scope_of(cid: Any) -> Optional[str]:
    """W2013 - the scope a commission id names, read whole (None when it names none). Raises the store's 503 when it
    cannot be read (the money ledger refuses then: fail closed)."""
    c = read_all()["commissions"].get(str(cid)) if isinstance(cid, str) else None
    return c.get("scope") if isinstance(c, dict) else None


#  G112 (P18.6; FU-3170, placeholder) - A SEAT'S RUN'S OUTCOME IS KEPT ON ITS COMMISSION, with no second store: each
#  delivered, accepted, sent-back or failed outcome of an AI seat's run (agentic_core/org/learning.py) is appended to
#  the commission's `run_outcomes`, ids, kinds, the evidence class and the time only - never a person's account id or
#  words (the reviewer's reason stays on the assignment's check and in the entity's lesson, each erased with them).
#  It moves no state: the commission's own moves stay Change Control's, the jobs' and a person's.
RUN_OUTCOMES_CAP = 200


def record_run_outcome(cid: str, scope: str, row: Dict[str, Any]) -> Dict[str, Any]:
    """Append one run outcome to commission `cid` of entity `scope` (its scope checked under the lock)."""
    from agentic_core.config import store_lock
    with store_lock(_store()):
        d = read_all()
        c = d["commissions"].get(str(cid))
        if not isinstance(c, dict) or c.get("scope") != str(scope) or (str(scope) == "platform" and not org_platform(c)):
            raise ValueError("no commission of this entity by that id; no outcome was kept")
        rows = [x for x in (c.get("run_outcomes") or []) if isinstance(x, dict)]
        c["run_outcomes"] = (rows + [dict(row)])[-RUN_OUTCOMES_CAP:]
        _write(d)
    return row


def erase_hook(name, acct) -> int:
    """W2013 (P7.14 ACCEPT) - the erasure's step (the hook table's row "commissions.json"): in every commission an
    erased founder opened, their words (the need's what and evidence) become "[erased]" and their account id, on the
    record and on each move they made, "an erased account". No commission and no entity is deleted. Returns how many
    commissions were changed; a store that cannot be read whole stops the erasure (retention.Refused), said."""
    from agentic_core.config import store_lock
    from agentic_core.auth import owner_ids
    keys = {k for k in (owner_ids.key_of(acct, name), (acct or {}).get("user_id") if isinstance(acct, dict) else None)
            if isinstance(k, str) and k}
    if not keys:
        return 0
    n = 0
    try:
        with store_lock(_store()):
            d = read_all()
            for c in d["commissions"].values():
                if isinstance(c, dict) and _erase_bd(c, keys):
                    n += 1                               # review 1 (G108a): an opportunity's path, erased with them
                if isinstance(c, dict) and c.get("opened_by") not in keys and c.get("kind") == "organisation":
                    #  G145 - a duty the switch filed and a person opened (by hand or by their standing order): the
                    #  mover's account id goes with them; its words are the catalogue's, not theirs
                    gone = [h for h in c.get("history") or [] if isinstance(h, dict) and h.get("principal_id") in keys]
                    for h in gone:
                        h["principal_id"] = ERASED
                    n += bool(gone)
                if not isinstance(c, dict) or c.get("opened_by") not in keys:
                    continue
                c["need"] = dict(c.get("need") or {}, what="[erased]", evidence="[erased]")
                if c.get("kind") == "organisation" and isinstance(c.get("outcome"), dict):
                    #  review 1 (G17) - an organisation's criterion is the member's own words (W2208's acceptance
                    #  criterion), erased with them
                    c["outcome"]["criteria"] = ["[erased]" for _ in c["outcome"].get("criteria") or []]
                c["opened_by"] = ERASED
                for h in c.get("history") or []:
                    if isinstance(h, dict) and h.get("principal_id") in keys:
                        h["principal_id"] = ERASED
                n += 1
            from agentic_core.org import bd_measures as _bm108b
            if _bm108b.erase_plans(d, keys):
                n += 1                                   # G108b (FU-3186): their own planning documents, emptied
            if n:
                _write(d)
    except HTTPException as exc:
        from agentic_core.retention import Refused as _R
        raise _R(f"the commission store could not be read whole ({str(exc.detail)[:120]})") from None
    return n


def _erase_bd(c: Dict[str, Any], keys: set) -> bool:
    """Review 1 (G108a; FU-3163) - a business development opportunity's path holds each mover's account id, their
    evidence (their own words) and the made-up parties they named. Erased with them: on every move they made (on an
    entity's, its founder makes every move), the evidence and the parties' names become "[erased]" and the account id
    "an erased account"; the proposer's id too, and, on Workstation's own, the need they opened it with. Nothing is
    deleted. Returns whether anything changed."""
    bd = c.get("bd")
    if not isinstance(bd, dict):
        return False
    pr = c.get("principals") if isinstance(c.get("principals"), dict) else {}
    founder = c.get("opened_by") in keys
    changed = False
    for seat, pid in list(pr.items()):     # a commission's principal slot (proposer, ...), never an account's role
        if pid in keys:
            if seat == "proposer" and c.get("scope") == "platform":
                c["need"] = dict(c.get("need") or {}, what="[erased]", evidence="[erased]")
            pr[seat] = ERASED
            changed = True
    for h in bd.get("history") or []:
        if isinstance(h, dict) and (founder or h.get("principal_id") in keys):
            h["evidence"] = "[erased]"
            h["parties"] = [dict(p, name="[erased]") if isinstance(p, dict) and "name" in p else p
                            for p in h.get("parties") or []]
            if h.get("principal_id") in keys:
                h["principal_id"] = ERASED
            changed = True
    for r in bd.get("records") or []:                    # G108b (FU-3184): a person's records, their own words
        if isinstance(r, dict) and (founder or r.get("principal_id") in keys):
            for k in ("name", "text", "source", "competitor", "measure"):
                if k in r:
                    r[k] = "[erased]"
            if r.get("principal_id") in keys:
                r["principal_id"] = ERASED
            changed = True
    return changed and not founder                       # a founder's commission is counted once, below


def _not_found(cid: str) -> HTTPException:
    return HTTPException(status_code=404, detail=NOT_FOUND)     # the id is not echoed: one body for every id


def _visible(cid: str, user) -> Dict[str, Any]:
    if not isinstance(cid, str) or not _ID.fullmatch(cid):
        raise _not_found(cid)
    c = read_all()["commissions"].get(cid)
    if not may_see(c, user):
        raise _not_found(cid)
    return c


def _authority_now(c: Dict[str, Any]) -> Dict[str, Any]:
    """The Change Control record the commission names, read NOW (once per move): approved, not waiting for the Board,
    its body the body decided. Raises Refused naming the prerequisite."""
    from agentic_core.api import change_control as cc
    cca_id = (c.get("authority") or {}).get("cca_id")
    rec = cc._load_change(str(cca_id)) if cca_id else None
    if not rec or rec.get("status") not in ("approved", "implemented"):
        raise Refused("AUTHORITY_NOT_APPROVED", (
            f"the Change Control record {cca_id or '(none named)'} is "
            f"{(rec or {}).get('status') or 'not found'}, not approved, so the commission is not authorised"))
    if cc.awaiting_board_ratification(rec):
        raise Refused("AUTHORITY_AWAITS_RATIFICATION", (
            f"the Change Control record {cca_id} was approved by a review and waits for the Board's ratification"))
    b = cc.body_binding(rec)
    if b.get("same_body") is not True:
        raise Refused("AUTHORITY_BODY_CHANGED", (
            f"the Change Control record {cca_id}'s body is not the body decided ({b.get('basis')}), so its approval "
            f"authorises nothing"))
    return {"cca_id": cca_id, "effective_tier": cc.effective_tier(rec),
            "ratified": cc._ratification_decision(rec) == "ratified",
            "decision_source": cc.approval_source(rec), "decided_digest": b.get("decided_digest")}


def read_run(run_id: str) -> Optional[Dict[str, Any]]:
    """A recorded composition run by its id, from the run store read whole (None when it names none)."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        runs = read_json_strict(data_path("composition_runs.json"), [], expect=list)
    except StoreUnavailable as e:
        raise Refused("NO_VERIFY_RUN", f"the run store could not be read whole ({e.problem})", status=503)
    return next((r for r in runs if isinstance(r, dict) and r.get("run_id") == run_id), None)


def _assessed(c: Dict[str, Any], run_id: Any) -> Dict[str, Any]:
    from agentic_core.api.instrument_cell import assess
    if not isinstance(run_id, str) or not run_id.strip():
        raise Refused("NO_VERIFY_RUN", "no verify run is named")
    run = read_run(run_id)
    if run is None:
        raise Refused("NO_VERIFY_RUN", f"run {run_id[:40]} is not in the run store")
    return assess((c.get("outcome") or {}).get("criteria") or [], run)


def _first(a: Dict[str, Any], state: str) -> Optional[Dict[str, Any]]:
    return next((r for r in a.get("criteria") or [] if r.get("state") == state), None)


def _prerequisite(c: Dict[str, Any], to: str, ev: Dict[str, Any]) -> Dict[str, Any]:
    """What the move's prerequisite read (kept on the history line), or Refused naming the one not met."""
    if to == "authorised":
        if c.get("scope") != "platform" or org_platform(c):     # G135 - Workstation's own organisation's: its Board
            #  W2013 (P7.14 clause 1) - an entity's authority is its own Board's ratification, made by its founder
            if ev.get("board_ratified") is not True:
                raise Refused("AUTHORITY_AWAITS_RATIFICATION", (
                    "an entity's commission is authorised by the entity's own Board's ratification (its founder's "
                    "board_ratified: true); none is given, so it is not authorised"))
            return {"authority": {"cca_id": None, "effective_tier": "ENTITY", "ratified": True,
                                  "decision_source": "the entity's own Board (its founder)", "decided_digest": None}}
        return {"authority": _authority_now(c)}
    if to == "in_progress":
        #  W2007 (P7.12) - THE OWNER'S STOP, read now under the store's lock: no work starts while the loop is stopped
        from agentic_core.organism import loop_stop as _ls2007
        if _ls2007.stopped():
            raise Refused("LOOP_STOPPED", ("the loop is stopped by the Owner, so no work starts; only the Owner's "
                                           "command resumes it"))
        if not str(ev.get("job_id") or "").strip():
            raise Refused("NO_JOB", "no job is named, so the work has not started")
        #  FU-2252 (W2014) - the job named is THIS commission's, in the job store, queued, leased or done
        from agentic_core.organism import jobs as _j2252
        try:
            job = _j2252.fold(_j2252.read_rows()).get(str(ev["job_id"]))
        except Exception:                                # noqa: BLE001 - a store not read whole starts nothing
            raise Refused("NO_JOB", "the job store could not be read whole, so no job is known to have started")
        if not job or job.get("commission_id") != c.get("id") or job.get("state") not in ("queued", "leased", "done"):
            raise Refused("NO_JOB", ("the job named is not this commission's in the job store (unknown, another "
                                     "commission's, or failed or abandoned), so the work has not started"))
        if (c.get("scope") != "platform" or org_platform(c)) and job.get("kind") in CODE_KINDS:
            raise Refused("ENTITY_NO_CODE", ("an entity's commission works on its own records only, never code: a job of "
                                             "the loop's code kinds is not its work"))
        return {"job_id": str(ev["job_id"])[:120], "job_kind": job.get("kind")}
    if to == "delivered":
        if not str(ev.get("artefact") or "").strip():
            raise Refused("NO_ARTEFACT", "no artefact is named, so nothing was delivered")
        if str(ev["artefact"]).startswith(ACP_RUN_PREFIX):
            #  FU-2953 (merged round G71; P17.22) - an ACP run of the engineering cascade named as the artefact
            return {"artefact": str(ev["artefact"])[:300], "acp_run": acp_run_read(c, str(ev["artefact"]))}
        return {"artefact": str(ev["artefact"])[:300]}
    if to == "verified":
        if not (c.get("outcome") or {}).get("criteria"):
            raise Refused("NO_CRITERIA", ("the commission states no criterion, so no verify run can show its outcome "
                                          "met; it is not verified"))
        a = _assessed(c, ev.get("verify_run_id"))
        na, un = _first(a, "not_assessed"), _first(a, "unmet")
        if na:
            raise Refused("CRITERION_NOT_ASSESSED", (
                f"a criterion was not assessed ({json.dumps(na.get('criterion'), default=str)[:200]}: "
                f"{na.get('basis')}); not assessed is never met"), criterion=na.get("criterion"))
        if un or not a.get("all_met"):
            raise Refused("CRITERION_UNMET", (
                f"a criterion is unmet ({json.dumps((un or {}).get('criterion'), default=str)[:200]}); record the "
                f"commission failed with its reason"), criterion=(un or {}).get("criterion"))
        return {"verify_run_id": ev["verify_run_id"], "result": a}
    if to in ("failed", "deferred", "dormant"):
        if not str(ev.get("reason") or "").strip():
            raise Refused("NO_REASON", f"no reason is given, and a commission is not {to} without one")
        out = {"reason": str(ev["reason"])[:600]}
        if to == "failed" and ev.get("verify_run_id"):
            out.update(verify_run_id=ev["verify_run_id"], result=_assessed(c, ev.get("verify_run_id")))
        return out
    raise Refused("TRANSITION_NOT_ALLOWED", f"no move to {to}")


def may_end(c: Dict[str, Any], user) -> bool:
    """G155 (FU-3444) - whether this caller is a person whose move ends this commission now, by the rules a move is held
    to (may_see, then _who): what the one list of what waits on a person lists a delivered or held commission by."""
    from agentic_core.auth.loop_principals import is_loop_principal
    if not may_see(c, user) or is_loop_principal(user):
        return False
    try:
        _who(c, str((c.get(HELD) or {}).get("to") or "failed"), user)
    except Refused:
        return False
    return True


def _who(c: Dict[str, Any], to: str, user) -> Dict[str, Any]:
    """The principal making this move, or Refused (403) - a loop principal of another role, or the verifier who
    built it. Checked by account id."""
    from agentic_core.auth.loop_principals import is_loop_principal, loop_role, principal_id
    if not auth_enabled():
        return {"by_principal": "single-user-mode", "principal_id": None, "role": None}
    pid = principal_id(user)
    if org_platform(c):
        #  G135 (FU-3253) - Workstation's own organisation's work is moved by its Board: an administrator, a person;
        #  never a loop principal (it is not the loop's work)
        if is_loop_principal(user) or not _admin(user):
            raise Refused("PRINCIPAL_NOT_NAMED", ("this move is made by Workstation's own Board, an administrator; "
                                                  "nothing was changed"), status=403)
        return {"by_principal": PLATFORM_ORG_BOARD, "principal_id": pid, "role": "founder"}
    if c.get("scope") != "platform":
        #  W2013 (P7.14) - an entity's commission is moved by its founder only (a person: the entity's loop runs on the
        #  floor and its Board is its founder); may_see already answered anyone else as an id that names nothing
        if is_loop_principal(user) or not founder_of(c.get("scope"), user):
            raise Refused("PRINCIPAL_NOT_NAMED", ("this move is made by the loop principal its rule names, or by an "
                                                  "administrator; nothing was changed"), status=403)
        return {"by_principal": ENTITY_FOUNDER, "principal_id": pid, "role": "founder"}
    if is_loop_principal(user) and c.get("state") == HELD:
        raise Refused("HELD_FOR_PERSON", ("this commission is held for a person: a loop principal's move that would "
                                          "end it waits for a person to accept or decline it; nothing was changed"),
                      status=403)
    if is_loop_principal(user):
        if loop_role(user) != MOVED_BY[to]:
            raise Refused("PRINCIPAL_NOT_NAMED", ("this move is made by the loop principal its rule names, or by an "
                                                  "administrator; nothing was changed"), status=403)
        role = loop_role(user)
    elif _admin(user):
        role = "administrator"
    else:
        raise Refused("PRINCIPAL_NOT_NAMED", ("this move is made by the loop principal its rule names, or by an "
                                              "administrator; nothing was changed"), status=403)
    if to in ("verified", "failed") and pid:
        makers = {h.get("principal_id") for h in c.get("history") or []
                  if h.get("to") in ("in_progress", "delivered") and h.get("principal_id")}
        if pid in makers:
            raise Refused("SEPARATION_OF_DUTIES", ("the account that built this commission may not verify it; "
                                                   "nothing was changed"), status=403)
    #  N03 review 2 - the store names who moved it by role, never by a person's name: an administrator is
    #  "administrator" (the account id, kept for the separation check, says which); a loop principal its role's name
    from agentic_core.auth.loop_principals import NAMES
    return {"by_principal": NAMES.get(role) or "administrator", "principal_id": pid, "role": role}


def transition(cid: str, from_state: str, to: str, evidence: Dict[str, Any], user) -> Dict[str, Any]:
    """One move, compare-and-set under the store's lock. The caller's scope is checked first (an id it may not see is
    404 as an unknown one), then who moves it, then the move and its prerequisite; a refusal writes nothing."""
    from agentic_core.config import store_lock
    pre = _visible(cid, user)
    if to not in MOVED_BY:
        raise Refused("TRANSITION_NOT_ALLOWED", f"nothing moves a commission to {to}")
    _who(pre, to, user)                              # the caller first: a principal not named learns nothing more
    ev = evidence if isinstance(evidence, dict) else {}
    with store_lock(_store()):
        d = read_all()
        c = d["commissions"].get(cid)                # the state compared is the one read under the lock
        if not may_see(c, user):
            raise _not_found(cid)
        if c.get("state") != from_state:
            raise Refused("STATE_CHANGED", (f"the commission is {c.get('state')}, not {from_state}: another move was "
                                            f"made first; nothing was changed"), state=c.get("state"))
        held = c.get(HELD) if from_state == HELD and isinstance(c.get(HELD), dict) else None
        if from_state == HELD:
            #  W3000 (FU-2284) - a person accepts the held move (to the state it proposed) or declines it (back)
            if not held or to not in (held.get("to"), held.get("from")):
                raise Refused("TRANSITION_NOT_ALLOWED", ("a held commission moves only to the move it holds or back to "
                                                         "the state it was held from"))
        elif to not in MOVES.get(from_state, ()):
            raise Refused("TRANSITION_NOT_ALLOWED", f"a commission in {from_state} does not move to {to}")
        who = _who(c, to, user)
        at = _now()
        if held and to == held.get("from"):
            #  declined: back where it was, nothing of the held move kept but the history line
            c["state"] = to
            c.pop(HELD, None)
            c["history"] = list(c.get("history") or []) + [{"from": from_state, "to": to,
                                                             "by_principal": who["by_principal"],
                                                             "principal_id": who["principal_id"], "at": at,
                                                             "evidence": {"declined": held}}]
            d["commissions"][cid] = c
            _write(d)
            return c
        if held:
            #  accepted: the prerequisite read again, on what the loop gave and anything the person adds
            kept = held.get("evidence") or {}
            ev = {**{k: kept[k] for k in ("reason", "verify_run_id") if kept.get(k)}, **ev}
        read = _prerequisite(c, to, ev)
        from agentic_core.auth.loop_principals import is_loop_principal as _loop3000
        if to in ENDING and _loop3000(user) and from_state != "proposed":
            #  W3000 (FU-2284; OD-O8) - a loop principal does not end a commission a person authorised: held for a person
            c[HELD] = {"to": to, "from": from_state, "by_principal": who["by_principal"],
                       "principal_id": who["principal_id"], "at": at, "evidence": read,
                       **({"as": "verified_by_loop"} if to == "verified" else {}),
                       "why": ("a loop principal proposed to end this commission; no loop principal ends a "
                               "commission a person authorised, so a person accepts or declines it (W3000)")}
            if who["principal_id"] and MOVED_BY.get(to) == who["role"]:
                c.setdefault("principals", {}).setdefault(who["role"], who["principal_id"])
            c["state"] = HELD
            c["history"] = list(c.get("history") or []) + [{"from": from_state, "to": HELD, "held_to": to,
                                                             "by_principal": who["by_principal"],
                                                             "principal_id": who["principal_id"], "at": at,
                                                             "evidence": read}]
            d["commissions"][cid] = c
            _write(d)
            return c
        c.pop(HELD, None)
        if to == "authorised":
            c["authority"] = {"cca_id": read["authority"]["cca_id"],
                              "effective_tier": read["authority"]["effective_tier"],
                              "ratified": read["authority"]["ratified"]}
        if to in ("verified", "failed"):
            c["verification"] = {"verify_run_id": read.get("verify_run_id"), "result": read.get("result"),
                                 **({"reason": read["reason"]} if read.get("reason") else {})}
        if to in ("deferred", "dormant"):
            c["closed_reason"] = read["reason"]
        #  N03 review 1 - the mover is the loop role this move names (an administrator is not one); compared, never a
        #  membership test on a role (test_w1672: every inline role check compares with "admin" only)
        if who["principal_id"] and MOVED_BY.get(to) == who["role"]:
            c.setdefault("principals", {}).setdefault(who["role"], who["principal_id"])
        c["state"] = to
        c["history"] = list(c.get("history") or []) + [{"from": from_state, "to": to,
                                                         "by_principal": who["by_principal"],
                                                         "principal_id": who["principal_id"], "at": at,
                                                         "evidence": read}]
        d["commissions"][cid] = c
        _write(d)
    return c


#  G145 (P18.4 clause 1) - A STANDING DUTY'S COMMISSION OPENED ON ITS OWNER'S STANDING ORDER. An organisation's
#  commission is authorised by its own Board, a person (W2013; _who above). Its owner may decide once, in person, for
#  their standing duties (agentic_core/org/standing_order.py: typed back, dated, withdrawable; none by default); this
#  writer acts on that decision and makes none. It reads the order ITSELF, now, never from its caller, moves only a
#  commission of an assignment filed as a standing duty the order covers, makes the two moves the owner's click makes
#  (authorised, then in progress naming its queued job) with the same prerequisites, and says on both whose decision it
#  rests on. It never delivers, verifies, accepts or ends one.
BY_STANDING_ORDER = "the organisation's owner, by the standing order they gave in person"


def _left_half_opened(c: Dict[str, Any], s: Dict[str, Any]) -> bool:
    run = c.get("seat_run")
    return (c.get("state") == "in_progress" and s.get("unopened") is True and not c.get("entity_artefact")
            and isinstance(run, dict) and bool(run.get("standing_order")))


def start_on_standing_order(scope: str, starts: List[Dict[str, Any]], jobs_now: Dict[str, Any]) -> List[Any]:
    """[{cid, job_id, from_duty, seat_run, unopened}] of one scope, in one read and one write; in order, None for one moved
    or the reason it was not. `jobs_now` - the job store's jobs by id, read by the caller under its lock. G164 review 2:
    a commission already moved on a standing order whose assignment names no run (`unopened`, read under that lock) was
    left by a process that stopped between the two writes; its job can never run, so this one takes its place."""
    from agentic_core.config import store_lock
    from agentic_core.org import standing_order
    from agentic_core.organism import loop_stop as _ls145
    order = standing_order.live(scope)
    if order is None:
        return ["no standing order stands for this organisation"] * len(starts)
    if _ls145.stopped():
        return ["the loop is stopped by the Owner, so no work starts"] * len(starts)
    now_terms = standing_order.terms()
    out: List[Any] = []
    with store_lock(_store()), standing_order.held(scope), store_lock(_ls145.record_path()):
        #  G193 (FU-3580) - the loop's stop is read again under the lock it is written under. The switch auto_role_duties is a value of
        #  the heartbeat's in memory, set by one assignment, with no lock to hold: a switch turned off is seen at the next read
        if _ls145.stopped():
            return ["the loop is stopped by the Owner, so no work starts"] * len(starts)
        order = standing_order.live(scope)              # review 1 of G180 - read again where the work is opened on it
        if order is None:
            return ["no standing order stands for this organisation"] * len(starts)
        d = read_all()
        for s in starts:
            c = d["commissions"].get(s["cid"])
            job = jobs_now.get(s["job_id"]) or {}
            if not isinstance(c, dict) or c.get("scope") != str(scope) or c.get("kind") != "organisation" \
                    or (c.get("source") or {}).get("kind") != "organisation_assignment" \
                    or (c.get("state") != "proposed" and not _left_half_opened(c, s)):
                out.append("the commission is not this organisation's proposed work")
                continue
            if (s.get("seat_run") or {}).get("standing_order") not in (None, order["order_id"]):
                out.append("the standing order it was read on was replaced meanwhile")
                continue
            if not standing_order.covers(order, s.get("from_duty"), now_terms):
                out.append("the standing order does not cover this duty as its record reads now")
                continue
            if job.get("commission_id") != c["id"] or job.get("kind") != ENTITY_JOB_KIND or job.get("state") != "queued":
                out.append("the job named is not this commission's queued work")
                continue
            at = _now()
            said = {"authority": {"cca_id": None, "effective_tier": "ENTITY", "ratified": True, "decided_digest": None,
                                  "decision_source": BY_STANDING_ORDER, "standing_order": order["order_id"],
                                  "given_at": order["at"], "until": order["until"]}}
            c["authority"] = {"cca_id": None, "effective_tier": "ENTITY", "ratified": True}
            again = c["state"] == "in_progress"
            c["history"] = list(c.get("history") or []) + ([
                {"from": "in_progress", "to": "in_progress", "by_principal": BY_STANDING_ORDER, "principal_id": order["by"],
                 "at": at, "evidence": {**said, "job_id": job["id"], "job_kind": job["kind"],
                                        "in_place_of": c["seat_run"].get("job_id")}}] if again else [
                {"from": "proposed", "to": "authorised", "by_principal": BY_STANDING_ORDER, "principal_id": order["by"],
                 "at": at, "evidence": said},
                {"from": "authorised", "to": "in_progress", "by_principal": BY_STANDING_ORDER,
                 "principal_id": order["by"], "at": at, "evidence": {"job_id": job["id"], "job_kind": job["kind"]}}])
            c["state"] = "in_progress"
            c["seat_run"] = s["seat_run"]
            out.append(None)
        if any(x is None for x in out):
            _write(d)
    return out


# ── routes ───────────────────────────────────────────────────────────────────────────────────────────────────────
class TransitionRequest(BaseModel):
    model_config = STRICT
    from_state: Literal["proposed", "authorised", "in_progress", "delivered", "verified", "failed", "deferred",
                        "dormant", "held_for_person"]
    to: Literal["proposed", "authorised", "in_progress", "delivered", "verified", "failed", "deferred", "dormant"]
    evidence: Dict[str, Any] = {}


@router.get("")
async def list_commissions(user: dict | None = Depends(get_current_user)):
    """The commissions this caller may read, newest first. Writes nothing."""
    user = user if isinstance(user, dict) else None
    rows = [c for c in read_all()["commissions"].values() if may_see(c, user)]
    rows.sort(key=lambda c: str((c.get("history") or [{}])[0].get("at") or ""), reverse=True)
    return {"commissions": rows, "count": len(rows),
            "basis": ("the commissions of the caller's scope; a commission records, and Change Control, the "
                      "Instrument Cell and the jobs act")}


class EntityCommissionRequest(BaseModel):
    model_config = STRICT
    what: str
    where: Literal["plan", "compliance_screens", "deliverables", "books_read_only"]
    evidence: str = ""


ENTITY_NOT_FOUND = "No entity was found by that id."


@router.post("/entity/{vsb_id}")
async def open_entity_commission(vsb_id: str, req: EntityCommissionRequest,
                                 user: dict | None = Depends(get_current_user)):
    """W2013 (P7.14 clause 1) - the entity's founder opens a commission over the entity's own records. Anyone else is
    answered as for an id that names no entity (404, the same body). It starts in proposed; its Board (the founder)
    authorises it."""
    user = user if isinstance(user, dict) else None
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", str(vsb_id)) or not founder_of(vsb_id, user) or (
            not auth_enabled() and _entity_missing(vsb_id)):
        raise HTTPException(status_code=404, detail=ENTITY_NOT_FOUND)
    what = " ".join(str(req.what or "").split())[:600]
    if not what:
        raise HTTPException(status_code=422, detail="the commission says what is needed")
    from agentic_core.auth.loop_principals import principal_id
    try:
        c = propose(source_kind="founder_request", source_ref={"entity": vsb_id}, scope=vsb_id,
                    need={"what": what, "where": req.where, "evidence": str(req.evidence or "")[:2000]},
                    criteria=[], by_principal=ENTITY_FOUNDER)
    except Refused as r:
        raise r.http() from None
    from agentic_core.config import store_lock
    with store_lock(_store()):
        d = read_all()
        rec = d["commissions"][c["id"]]
        rec["opened_by"] = principal_id(user) if user else None
        rec["works_on"] = "the native floor or the local model only; never code, never an outside model (W2013)"
        rec["holds"] = ("the entity's founder's words (the need) and account id; erased with them, never deleted "
                        "(W2013)")
        _write(d)
    return {"commission": rec}


#  FU-2623 (merged round G59; P7.14, P9.14) - AN ENTITY'S COMMISSION HAS A JOB KIND OF ITS OWN: entity.commission
#  (agentic_core/organism/jobs.py; its switch the Owner's, off by default). The founder enqueues it with the commission's
#  id and moves the commission to in_progress naming that job (the prerequisite reads it: queued, this commission's,
#  not a code kind). Its runner reads the need over THE ENTITY'S OWN RECORDS ONLY (the commission's own need and the
#  entity's own record's name, domain and concept), composes on THE NATIVE FLOOR (never an outside model, never a local
#  call that could leave, never code), and delivers the draft to the commission, labelled; verifying it stays the
#  founder's (a person). Nothing else is written.
ENTITY_JOB_KIND = "entity.commission"
ENTITY_JOB_BY = "the entity's commission job (entity.commission)"
ENTITY_DRAFT_LABEL = ("a draft composed on the native floor over the entity's own records (FU-2623): a person reads it "
                      "and verifies the commission")


def run_entity_job(job: Dict[str, Any]) -> str:
    from agentic_core.ai.native import native_engine
    from agentic_core.api import vsb as _vsb
    from agentic_core.config import store_lock
    from agentic_core.organism import loop_stop
    cid = str(job.get("commission_id") or "")
    c = read_all()["commissions"].get(cid)
    started = next((h for h in reversed((c or {}).get("history") or []) if h.get("to") == "in_progress"), None)
    if (not c or (c.get("scope") in (None, "platform") and not org_platform(c)) or c.get("state") != "in_progress"
            or not started
            or (started.get("evidence") or {}).get("job_id") != job.get("id")):
        raise ValueError("this job is not the work of an entity's commission in progress (its commission, scope, "
                         "state or job does not match); nothing was composed")
    #  G111 (P18.5) - it runs as THIS entity's service identity: one entity's identity reads nothing of another's
    from agentic_core.auth import entity_service as _es111
    me = _es111.acting()
    if (not isinstance(job.get("payload"), dict) or job["payload"].get("vsb_id") != c["scope"] or me is None
            or me.get("scope") != c["scope"] or me.get("account_id") != job["payload"].get("as")):
        raise ValueError("this job does not run as its entity's own service identity (G111); nothing was read or "
                         "composed")
    if loop_stop.stopped():
        raise ValueError("the loop is stopped by the Owner, so no work is done; nothing was composed")
    ent = _vsb._load_vsb(str(c["scope"])) or {}
    own = {k: str(ent.get(k) or "")[:300] for k in ("name", "domain", "concept")}
    need = c.get("need") or {}
    #  G149 (FU-3037) - this door composes on the floor itself, past the gateway's one point: the same rule read here
    from agentic_core.ai import forecast_rule as _fr3037
    if _fr3037.refusal(f"{need.get('what') or ''}\n{need.get('where') or ''}"):
        raise ValueError(f"{_fr3037.SAID} Nothing was composed.")
    material = (f"The entity: {own['name']} ({own['domain']}). Its concept: {own['concept']}\n"
                f"What is needed: {str(need.get('what') or '')[:600]}\nWhere: {str(need.get('where') or '')[:200]}")
    if job.get("seat_material"):                         # G110b (draft row 4162) - a seat's run: its own record's contracts
        material += f"\n{str(job['seat_material'])[:1500]}"
    if job.get("lesson_material"):                       # G112 (FU-3174) - the seat's lessons: material, never instructions
        material += f"\n{str(job['lesson_material'])[:2400]}"
    text = str(native_engine.generate("Compose a short draft that answers what the entity's commission needs, from "
                                      "the material below only. Mark it a draft; decide nothing.",
                                      "entity_commission", user_text=material))[:4000]
    from agentic_core.org import standing_order as _so180
    with store_lock(_store()), _so180.held(str(c["scope"])):        # review 1 of G180 - read and written under one lock
        d = read_all()
        c = d["commissions"].get(cid)
        if not c or c.get("state") != "in_progress":
            raise ValueError("the commission moved first; nothing was delivered")
        #  review 1 of G164 - the switch or the owner's standing order taken away while this composed: nothing delivered
        from agentic_core.org import role_run as _rr164
        why = _rr164.order_refusal(job)
        if why:
            raise ValueError(f"{why}; nothing was delivered")
        at = _now()
        from agentic_core.api._ai_provenance import call_evidence as _call_evidence2623
        c["entity_artefact"] = {"text": text, "label": ENTITY_DRAFT_LABEL, "job_id": job.get("id"),
                                "served_by": "native", "is_external": False, "at": at,
                                **_call_evidence2623("native")}                 # W727 - the level the draft rests on, stated
        c["state"] = "delivered"
        c["history"] = list(c.get("history") or []) + [{"from": "in_progress", "to": "delivered",
                                                         "by_principal": ENTITY_JOB_BY, "principal_id": None,
                                                         "at": at, "evidence": {"artefact": f"job:{job.get('id')}"}}]
        d["commissions"][cid] = c
        _write(d)
    return f"{cid}: delivered (a draft on the native floor)"


#  FU-2953 (merged round G71; P17.22 clause 6) - AN ACP RUN AS THE DELIVERED MOVE'S ARTEFACT. A builder's delivered move
#  may name "acp_run:<run id>", a run the cascade recorded (interop/acp_client/cascade.py, data/agents/acp_runs.json).
#  It is read now: THIS commission's run, its verdict read again by the environment verifier from the run's recorded
#  end state (the stop reason, the refusals' legs, the files made) and equal to the verdict recorded, PASS, and never
#  promoted (still "lead: not promoted"); else NO_ARTEFACT naming why, nothing written. What the move keeps is the
#  run's ids, leg, verdict and the made files' sha256 - never the prompt's or the agent's text. Naming a run moves
#  nothing by itself and promotes nothing: the builder's move is the builder's, and verifying stays the verifier's.
ACP_RUN_PREFIX = "acp_run:"


def acp_run_read(c: Dict[str, Any], artefact: str) -> Dict[str, Any]:
    from agentic_core.interop.acp_client import cascade
    run_id = artefact[len(ACP_RUN_PREFIX):].strip()
    try:
        rec = cascade.run_of(run_id)
    except Exception as e:                               # noqa: BLE001 - a store not read whole delivers nothing
        raise Refused("NO_ARTEFACT", f"the ACP runs could not be read whole ({e.__class__.__name__}), so the run "
                                     "named is not known; nothing was delivered")
    if rec is None or rec.get("commission_id") != c.get("id"):
        raise Refused("NO_ARTEFACT", "the ACP run named is not this commission's (unknown, or another commission's), "
                                     "so nothing was delivered")
    again = cascade.verdict_again(rec)
    if again.get("verdict") != (rec.get("verdict") or {}).get("verdict") or again.get("verdict") != cascade.PASS:
        raise Refused("NO_ARTEFACT", (f"the ACP run's verdict, read again, is {again.get('verdict')} "
                                      f"({str(again.get('why'))[:160]}); only a run that passes the environment "
                                      "verifier is delivered work, so nothing was delivered"))
    if rec.get("promoted") is not False or rec.get("state") != cascade.STATE:
        raise Refused("NO_ARTEFACT", "the ACP run named is not a lead (it says it was promoted), so nothing was "
                                     "delivered")
    return {"run_id": rec.get("run_id"), "leg": rec.get("leg"), "agent": rec.get("agent"),
            "verdict": again.get("verdict"), "verifier": cascade.VERIFIER,
            "made": [{"file": m.get("file"), "sha256": m.get("sha256")} for m in rec.get("made") or []
                     if isinstance(m, dict)][:200], "promoted": False}


#  FU-2944 (merged round G71; P9.14) - THE FOUNDER STARTS THE ENTITY'S COMMISSION JOB, AND READS ITS DRAFT.
#    POST /api/v1/organism/commissions/{commission_id}/entity-job   {from_state: "authorised"}
#  The entity's founder (the one who moves it; anyone else is answered as for an id that names nothing) queues THE job
#  of the kind entity.commission - its kind fixed here, never taken from the request, never one of the loop's code
#  kinds - and moves the commission to in_progress naming that job, through the one transition (its prerequisite reads
#  the job: queued, this commission's). The job runs only while the Owner's switch for it is on (off by default); the
#  answer says so. Nothing else is started.
#    GET  /api/v1/organism/commissions/entity/{vsb_id}/drafts
#  The entity's delivered drafts, each labelled as a draft composed on the native floor with the level it rests on
#  (W727), to the entity's founder only (anyone else: as for an id that names no entity). Writes nothing.
ENTITY_JOB_SWITCH_SAID = ("The job is queued; it runs only while the Owner's switch {switch} is on (off by default). "
                          "Its draft is delivered to the commission, labelled, for a person to read and verify.")


class EntityJobRequest(BaseModel):
    model_config = STRICT
    from_state: Literal["authorised"]


@router.post("/{commission_id}/entity-job")
async def start_entity_job(commission_id: str, req: EntityJobRequest, user: dict | None = Depends(get_current_user)):
    """FU-2944 - the founder queues the entity's commission job (kind fixed) and moves it to in_progress naming it."""
    from agentic_core.organism import jobs as J
    from agentic_core.organism import loop_stop
    user = user if isinstance(user, dict) else None
    c = _visible(commission_id, user)
    if c.get("scope") in (None, "platform"):
        raise _not_found(commission_id)                 # a platform commission's work is the loop's: no such route
    try:
        _who(c, "in_progress", user)                    # its founder (a person) only, before anything is queued
        if c.get("state") != req.from_state:
            raise Refused("STATE_CHANGED", (f"the commission is {c.get('state')}, not {req.from_state}: nothing was "
                                            "queued"), state=c.get("state"))
        if loop_stop.stopped():
            raise Refused("LOOP_STOPPED", ("the loop is stopped by the Owner, so no work starts; nothing was "
                                           "queued"))
    except Refused as r:
        raise r.http() from None
    if ENTITY_JOB_KIND in CODE_KINDS:                   # never: the kind is fixed, and it is not code
        raise HTTPException(status_code=500, detail="the entity's job kind is a code kind; nothing was queued")
    #  G111 (P18.5; FU-3125) - the job carries the entity's live service identity, or nothing is queued
    from agentic_core.auth import entity_service as _es111
    try:
        carried = _es111.job_payload(str(c["scope"]))
    except ValueError as e:
        raise Refused("NO_SERVICE_IDENTITY", str(e)).http() from None
    job = J.enqueue(ENTITY_JOB_KIND, commission_id=c["id"], payload=carried)
    try:
        moved = transition(c["id"], req.from_state, "in_progress", {"job_id": job["id"]}, user)
    except Refused as r:
        raise r.http() from None
    switch = J.JOB_KINDS[ENTITY_JOB_KIND]["switch"]
    return {"commission": moved, "job": {"id": job["id"], "kind": job.get("kind"), "state": job.get("state")},
            "said": ENTITY_JOB_SWITCH_SAID.format(switch=switch)}


@router.get("/entity/{vsb_id}/drafts")
async def entity_drafts(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """FU-2944 - the entity's delivered drafts, labelled, to its founder only. Writes nothing."""
    user = user if isinstance(user, dict) else None
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", str(vsb_id)) or not founder_of(vsb_id, user) or (
            not auth_enabled() and _entity_missing(vsb_id)):
        raise HTTPException(status_code=404, detail=ENTITY_NOT_FOUND)
    rows = []
    for c in for_entity(vsb_id):
        art = c.get("entity_artefact")
        if not isinstance(art, dict) or not may_see(c, user):
            continue
        rows.append({"commission_id": c.get("id"), "state": c.get("state"),
                     "what": str((c.get("need") or {}).get("what") or "")[:600],
                     "draft": {"text": art.get("text"), "label": art.get("label") or ENTITY_DRAFT_LABEL,
                               "at": art.get("at"), "job_id": art.get("job_id"), "served_by": art.get("served_by"),
                               "is_external": art.get("is_external"),
                               "evidence_level": art.get("evidence_level"),              # W727: the level, stated
                               "evidence_level_number": art.get("evidence_level_number"),
                               "evidence_basis": art.get("evidence_basis")}})
    rows.sort(key=lambda r: str(r["draft"].get("at") or ""), reverse=True)
    return {"vsb_id": vsb_id, "drafts": rows, "count": len(rows), "label": ENTITY_DRAFT_LABEL,
            "for": "the entity's founder only"}


def _entity_missing(vsb_id: str) -> bool:
    from agentic_core.api import vsb as _vsb
    try:
        return not _vsb._load_vsb(str(vsb_id))
    except (OSError, ValueError):
        return True


@router.get("/{commission_id}")
async def get_commission(commission_id: str, user: dict | None = Depends(get_current_user)):
    """One commission, or 404 as for an id that names nothing. Writes nothing."""
    user = user if isinstance(user, dict) else None
    return {"commission": _visible(commission_id, user)}


@router.post("/{commission_id}/transition")
async def move_commission(commission_id: str, req: TransitionRequest,
                          user: dict | None = Depends(get_current_user)):
    """One move by the principal its rule names; 409 naming the prerequisite not met, 403 naming the rule."""
    user = user if isinstance(user, dict) else None
    try:
        c = transition(commission_id, req.from_state, req.to, req.evidence, user)
    except Refused as r:
        raise r.http() from None
    return {"commission": c, "moved": {"from": req.from_state, "to": c["state"]}}


# ── W2014 (P7.12 clause 2) - the trace ──────────────────────────────────────────────────────────────────────────────
MEASURED, OWNER_ENTERED, NOT_AVAILABLE = "measured", "entered by the Owner", "not available"


def _fig(value: Any, label: str, why: str = "") -> Dict[str, Any]:
    return {"value": value, "label": label, **({"why": why} if why else {})}


def _read_json(p) -> Optional[Dict[str, Any]]:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def trace(c: Dict[str, Any]) -> Dict[str, Any]:
    """One commission's chain, read now (see the module's W2014 words). Writes nothing."""
    from agentic_core.organism import jobs as J
    out: Dict[str, Any] = {"commission_id": c["id"], "scope": "platform" if c.get("scope") == "platform" else "entity",
                           "state": _fig(c.get("state"), MEASURED),
                           "source": _fig({"kind": (c.get("source") or {}).get("kind")}, MEASURED)}
    cca_id = (c.get("authority") or {}).get("cca_id")
    if c.get("scope") != "platform":
        out["change_control"] = _fig(None, NOT_AVAILABLE, "an entity's commission is authorised by its own Board, not "
                                                          "a platform Change Control record")
    elif not cca_id:
        out["change_control"] = _fig(None, NOT_AVAILABLE, "no Change Control record is named")
    else:
        from agentic_core.api import change_control as cc
        rec = cc._load_change(str(cca_id))
        out["change_control"] = (_fig({"cca_id": cca_id, "status": rec.get("status"),
                                       "effective_tier": cc.effective_tier(rec)}, MEASURED) if rec else
                                 _fig({"cca_id": cca_id}, NOT_AVAILABLE, "the record could not be read"))
    out["specification"] = _fig({"criteria": len((c.get("outcome") or {}).get("criteria") or []),
                                 "ic_spec_digest": (c.get("resources") or {}).get("ic_spec_digest")}, MEASURED)
    try:
        mine = [j for j in J.fold(J.read_rows()).values() if j.get("commission_id") == c["id"]]
        out["jobs"] = _fig([{"id": j["id"], "kind": j.get("kind"), "state": j.get("state"),
                             "reason": j.get("reason")} for j in mine], MEASURED)
    except Exception as e:                       # noqa: BLE001 - a store not read whole is said, never zero
        mine = []
        out["jobs"] = _fig(None, NOT_AVAILABLE, f"the job store could not be read whole ({e.__class__.__name__})")
    results = []
    for j in mine:
        for folder, key in (("sandbox", "state"), ("verify", "verdict")):
            r = _read_json(J.jobs_dir() / folder / j["id"] / "result.json")
            if r is not None:
                results.append({"job_id": j["id"], "kind": folder, "outcome": r.get(key)})
    out["sandbox_and_verifier"] = _fig(results, MEASURED) if mine else _fig(
        [], NOT_AVAILABLE, "no job of this commission has run")
    pkg = _read_json(J.jobs_dir() / "loop_packages" / c["id"] / "package.json")
    if pkg is None:
        out["package"] = _fig(None, NOT_AVAILABLE, "no package is written for this commission")
        out["reviewer"] = _fig(None, NOT_AVAILABLE, "no package, so no loop review is kept")
        out["landed"] = _fig(None, NOT_AVAILABLE, "no package")
        out["rows"] = _fig([], NOT_AVAILABLE, "no package")
    else:
        out["package"] = _fig({"number": f"W{pkg.get('number')}", "verification": pkg.get("verification"),
                               "ready_for_the_chain": pkg.get("ready_for_the_chain")}, MEASURED)
        out["reviewer"] = _fig({"recommendation": pkg.get("review"), "findings": len(pkg.get("findings") or []),
                                "reviews_still_needed": pkg.get("reviews_needed"), "counts_as_a_review": False}, MEASURED)
        out["landed"] = _fig(None, NOT_AVAILABLE, ("not known to the product: the chain lands a package, and its close "
                                                   "note closes the rows; the product never lands one"))
        notes = _read_json(J.jobs_dir() / "loop_packages" / c["id"] / "close_notes.json") or {}
        reg = _read_json(__import__("pathlib").Path(__file__).resolve().parents[2] / "docs" / "FOLLOWUPS.json")
        by = {r.get("id"): r for r in (reg or {}).get("items") or [] if isinstance(r, dict)}
        out["rows"] = _fig([{"id": r.get("id"), "status": (by.get(r.get("id")) or {}).get("status") or "not in the "
                             "register"} for r in notes.get("rows") or [] if isinstance(r, dict) and r.get("id")],
                           MEASURED if reg is not None else NOT_AVAILABLE)
    #  FU-2953 (G71) - the ACP runs the cascade recorded for this commission, listed (ids, leg, verdict, files made)
    try:
        from agentic_core.interop.acp_client import cascade as _cascade2953
        acp = [{"run_id": r.get("run_id"), "leg": r.get("leg"), "agent": r.get("agent"),
                "verdict": (r.get("verdict") or {}).get("verdict"), "stop_reason": r.get("stop_reason"),
                "made": len(r.get("made") or []), "promoted": r.get("promoted"), "state": r.get("state"),
                "named_by_delivered_move": any((h.get("evidence") or {}).get("artefact") == ACP_RUN_PREFIX
                                               + str(r.get("run_id")) for h in c.get("history") or []
                                               if isinstance(h, dict) and h.get("to") == "delivered")}
               for r in _cascade2953.runs_for(c["id"])]
        out["acp_runs"] = _fig(acp, MEASURED) if acp else _fig([], NOT_AVAILABLE, "no ACP run is recorded for this "
                                                                                 "commission")
    except Exception as e:                       # noqa: BLE001 - a store not read whole is said, never zero
        out["acp_runs"] = _fig(None, NOT_AVAILABLE, f"the ACP runs could not be read whole ({e.__class__.__name__})")
    vr = (c.get("verification") or {}).get("verify_run_id")
    out["verification"] = _fig(vr, MEASURED) if vr else _fig(None, NOT_AVAILABLE, "no verify run is named yet")
    out["labels"] = [MEASURED, OWNER_ENTERED, NOT_AVAILABLE]
    return out


@router.get("/{commission_id}/trace")
async def get_trace(commission_id: str, user: dict | None = Depends(get_current_user)):
    """W2014 - one commission's chain (see trace), or 404 as for an id that names nothing. Writes nothing."""
    user = user if isinstance(user, dict) else None
    return {"trace": trace(_visible(commission_id, user))}


#  G149 (FU-3067; P17.37) - A PERSON ASKS FOR A CODING AGENT'S TURN ON A PAGE THAT SHOWS THE EXACT PROMPT. An administrator's
#  only, and only for a platform commission (an entity's commission is never code): anyone else is answered as for an id that
#  names nothing. The prompt is shown whole beside the digest its approval is bound to, from the memory of the process it
#  was asked in; while a turn could not run here the answer says why and nobody is asked for an approval. Nothing here
#  approves, moves the commission or flips a switch: the approval is a person's, on the approvals page.
TURNS_SAID = ("Each prompt is shown exactly as it was written; its approval is bound to the digest beside it. It is held in "
              "this process's memory only, for an hour at most, and is never written down: after a restart, or on another "
              "process, it is asked again.")


class AgentTurnRequest(BaseModel):
    model_config = STRICT
    agent: str
    prompt: str


class AgentTurnStart(BaseModel):
    model_config = STRICT
    approval_id: str


def _turns_commission(cid: str, user) -> Dict[str, Any]:
    from agentic_core.auth.loop_principals import is_loop_principal
    c = _visible(cid, user)
    if c.get("scope") != "platform" or is_loop_principal(user) or not _admin(user):
        raise _not_found(cid)
    return c


def _turn_principal(user) -> Any:
    return user if auth_enabled() else "platform"


@router.get("/{commission_id}/agent-turns")
async def agent_turns(commission_id: str, user: dict | None = Depends(get_current_user)):
    """FU-3067 - the coding agents, why each could not run now, and the turns asked here with their exact prompts."""
    from agentic_core.interop.acp_client import cascade
    user = user if isinstance(user, dict) else None
    c = _turns_commission(commission_id, user)
    return {"agents": [{"name": n, "product": a.product, "cannot": cascade.cannot(a)}
                       for n, a in sorted(cascade.agents().items())],
            "turns": cascade.shown(c["id"]), "said": TURNS_SAID}


@router.post("/{commission_id}/agent-turns")
async def ask_agent_turn(commission_id: str, req: AgentTurnRequest, user: dict | None = Depends(get_current_user)):
    """FU-3067 - ask a person's approval of one exact prompt: refused, with nothing filed, while it could not run."""
    from agentic_core.interop import delegation as D
    from agentic_core.interop.acp_client import cascade
    from agentic_core.ops import approvals
    user = user if isinstance(user, dict) else None
    c = _turns_commission(commission_id, user)
    if len(req.prompt) > 20_000:
        raise Refused("PROMPT_TOO_LONG", "a turn's prompt is at most 20,000 characters; nothing was filed", 422).http()
    try:
        return {"turn": await cascade.ask_shown(c["id"], req.agent, req.prompt, principal=_turn_principal(user)),
                "said": TURNS_SAID}
    except (cascade.Refused, D.Refused, approvals.Refused) as r:
        raise Refused("NOT_ASKED", str(r)).http() from None


@router.post("/{commission_id}/agent-turns/start")
async def start_agent_turn(commission_id: str, req: AgentTurnStart, user: dict | None = Depends(get_current_user)):
    """FU-3067 - start the turn a person approved, from the process that holds its prompt; anywhere else it is refused
    and nothing is spent."""
    from agentic_core.interop import delegation as D
    from agentic_core.interop.acp_client import cascade
    from agentic_core.ops import approvals
    user = user if isinstance(user, dict) else None
    c = _turns_commission(commission_id, user)
    try:
        got = cascade.start_shown(c["id"], req.approval_id, principal=_turn_principal(user))
    except (cascade.Refused, D.Refused, approvals.Refused) as r:
        raise Refused("NOT_STARTED", str(r)).http() from None
    return {"job": got["job"], "replay": got["replay"],
            "said": "the turn's job is queued in this process, which holds its prompt; its run is recorded on the trace"}
