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
                "experiment_record")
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
                 "PRINCIPAL_NOT_NAMED", "SEPARATION_OF_DUTIES", "LOOP_STOPPED", "HELD_FOR_PERSON")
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


def digest_of(source_kind: str, need: Dict[str, Any], criteria: List[Any]) -> str:
    """sha256 of the source kind, the need's what, where and evidence (normalised; never its when) and the criteria."""
    body = {"kind": source_kind, "what": _norm(need.get("what")), "where": _norm(need.get("where")),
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
            by_principal: str = "system", principal_id: Optional[str] = None) -> Dict[str, Any]:
    """A new commission in proposed, written under the store's lock after the dedupe is read there. Raises Refused
    (RESOLVED_ALREADY or OPEN_ALREADY) with nothing written. Called in-process by the actors; no route proposes."""
    if source_kind not in SOURCE_KINDS:
        raise ValueError(f"source kind {source_kind!r} is not one of {SOURCE_KINDS}")
    if max_exposure is not None and (isinstance(max_exposure, bool) or not isinstance(max_exposure, int)):
        raise ValueError("max_exposure is an integer")
    from agentic_core.config import store_lock
    criteria = list(criteria or [])
    digest = digest_of(source_kind, need, criteria)
    at = _now()
    with store_lock(_store()):
        d = read_all()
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
        d["commissions"][cid] = rec
        _write(d)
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


def may_see(c: Optional[Dict[str, Any]], user) -> bool:
    """Whether this caller may read this commission: with sign-in off, every one; an administrator, every one; a loop
    principal, the platform's; an entity's owner, that entity's. Everyone else: as an id that names nothing."""
    if not isinstance(c, dict):
        return False
    if _admin(user):
        return True
    from agentic_core.auth.loop_principals import is_loop_principal
    if c.get("scope") == "platform":
        return is_loop_principal(user)
    from agentic_core.api.vsb import entity_for_caller
    return entity_for_caller(c.get("scope"), user if isinstance(user, dict) else None) is not None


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
        return {"authority": _authority_now(c)}
    if to == "in_progress":
        #  W2007 (P7.12) - THE OWNER'S STOP, read now under the store's lock: no work starts while the loop is stopped
        from agentic_core.organism import loop_stop as _ls2007
        if _ls2007.stopped():
            raise Refused("LOOP_STOPPED", ("the loop is stopped by the Owner, so no work starts; only the Owner's "
                                           "command resumes it"))
        if not str(ev.get("job_id") or "").strip():
            raise Refused("NO_JOB", "no job is named, so the work has not started")
        return {"job_id": str(ev["job_id"])[:120]}
    if to == "delivered":
        if not str(ev.get("artefact") or "").strip():
            raise Refused("NO_ARTEFACT", "no artefact is named, so nothing was delivered")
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


def _who(c: Dict[str, Any], to: str, user) -> Dict[str, Any]:
    """The principal making this move, or Refused (403) - a loop principal of another role, or the verifier who
    built it. Checked by account id."""
    from agentic_core.auth.loop_principals import is_loop_principal, loop_role, principal_id
    if not auth_enabled():
        return {"by_principal": "single-user-mode", "principal_id": None, "role": None}
    pid = principal_id(user)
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
