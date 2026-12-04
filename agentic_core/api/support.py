"""Autonomous technical support, told truthfully (P3.18).

The archived version of this surface slept a tier-shaped latency and returned a formatted string
announcing a simulated resolution of whatever was asked, with a confidence of 0.96 and success=True
always. Nothing here sleeps, nothing reports a
confidence, and nothing resolves itself.

THREE ROUTES AND WHAT EACH REFUSES TO CLAIM:
  POST /api/v1/support/ask      answers a question and records WHAT SERVED IT. A failed call is recorded as
                                failed and is never returned as an answer. The latency is the measured
                                duration of the call, because the archived agent's tier difference was a
                                sleep.
  POST /api/v1/support/confirm  the ONLY way `resolved` is ever written. A caller cannot confirm on the
                                platform's behalf without saying who confirmed.
  GET  /api/v1/support/sla      the resolution rate over CONFIRMED records only, three-state when none are
                                confirmed. The archived monitor computed 100% by dividing over invented
                                tickets whose success field was a literal; this one has no numerator unless
                                somebody actually said so.

SUPPORT LOGIC CHANGES GO THROUGH THE EXISTING CHANGE CONTROL AGENCY. There is deliberately no gate, no
approval field and no second governance path in this module: the item's body forbids one, and a governance
path invented here would be exactly the "second governance" it names.
"""
from __future__ import annotations

import time
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from agentic_core.api._ai_provenance import ai_text, person_said
from agentic_core.attestation import attest
from agentic_core.auth.core import auth_enabled, get_current_user, request_owner_id, user_can_access
from agentic_core.support import satisfaction, tickets
from agentic_core.ueg.registry import ueg_ledger
from agentic_core.api._ai_provenance import (failed_call_evidence as _failed_call_evidence)   # W727

router = APIRouter(prefix="/api/v1/support", tags=["autonomous-support"])

#  W1698 (FU-1994 part 2) - WHOSE A TICKET AND A RATING ARE. With sign-in on, a ticket is confirmed by the account that
#  asked it or by an administrator (user_can_access on its user_id); another person's ticket is answered as an id that
#  names none, and nothing is written. GET /satisfaction lists a person the ratings they gave (given_by user:<username>,
#  stamped given_by_verified as the signed-in account since W1698) and an administrator every one; a rating that names
#  no account, or names one unstamped (given before W1698, or with sign-in off), is an administrator's to read. With
#  sign-in off every ticket and rating is the one person's, as before. What every
#  signed-in account reads alike, and why:
PLATFORM_WIDE = {
    "GET /api/v1/support/sla": (
        "the resolution rate over every confirmed ticket, with its counts and its method: the platform's own figure, "
        "a ratio and sums naming no ticket, question or person"),
    "GET /api/v1/support/satisfaction: mean, count, state, scale, subject, distribution, rejected_non_explicit, basis,"
    " method": (
        "the satisfaction figure over every explicit rating, the one the organism's selection reads (agentic_core/"
        "organism/selection.py): a mean, counts, the scale and the method, naming no rating's comment or who gave it"),
}

#  The next step a ticket carries when its answer did not come through. "Not resolved" is never the end of
#  the record — the item's body requires an unresolved ticket to state what happens next.
_ESCALATION = ("escalated: a human reviewer picks this up. The platform did not answer, so nothing here "
               "claims it did")


async def _attest_and_log(event: str, payload: Dict[str, Any], actor: str, *, verified: bool = False,
                          claimed: Optional[str] = None) -> Dict[str, Any]:
    """Attest a ticket event and append it to the UEG — and REPORT a failed append rather than assume it.

    The attestation is P3.15's real one (a keyed MAC over canonical bytes, with a named key source), not a
    literal string standing in for a signature. The honesty rule here is the same one the rest of this
    package is built on: an event that did NOT reach the ledger must not render as one that did, exactly as
    an unconfirmed ticket must not render as a resolved one. So the append is reported three ways — recorded
    with an entry, or not recorded with the reason — and the caller is never left to infer which.

    W1698 (FU-1994 part 2) - `verified`: the actor is the signed-in account the server read (with sign-in on), stamped
    actor_verified in the hashed payload as W1694 stamps POST /api/v1/ueg/log; `claimed`: a source the request named,
    kept beside it as actor_claimed, a label that decides nothing. Neither is written when not verified.
    """
    att = attest(payload)
    try:
        entry = await ueg_ledger.log_event(f"support.{event}", {**payload, "attestation": att}, actor=actor,
                                           **({"actor_verified": True, "actor_claimed": claimed} if verified else {}))
        #  BOTH RETURNS CARRY THE SAME KEYS. A success branch that omitted `basis` would hand every reader
        #  a key that exists only on failure, so the page would read undefined on the normal path and the
        #  one branch a reader most needs to render would be the one it had no field for.
        #  AND THE BASIS READS THE ATTESTATION'S OWN STATE rather than asserting a property of it. This
        #  deployment configures no attestation key, so what gets appended is an unsigned digest: it still
        #  detects alteration, but it establishes no signer. Calling that "re-verifiable" would be a basis
        #  string claiming a guarantee the state does not supply — the defect class this whole item is about.
        return {"attestation": att, "ledger_entry": entry, "recorded": True,
                "basis": (f"appended to the ledger as support.{event}; the attestation is "
                          + ("signed, so it can be recomputed and attributed to its key"
                             if att.get("signed") else
                             f"an UNSIGNED digest ({att.get('key_source')}), so an altered record is "
                             f"detectable but no signer is established"))}
    except Exception as e:                       # noqa: BLE001 — the ledger's state is part of the answer
        return {"attestation": att, "ledger_entry": None, "recorded": False,
                "basis": (f"NOT RECORDED in the ledger ({e.__class__.__name__}: {e}). The attestation above "
                          f"is real and re-verifiable, but nothing was appended, so do not read this event "
                          f"as logged")}


def _who(user, named: str) -> tuple:
    """W1698 (FU-1994 part 2) - WHO SAID IT: (the record's source, the ledger's actor, a claimed source, verified).
    A confirmation and a rating were written under whatever source the request named in `by` - on the ticket or the
    rating, and as the ledger's actor - which is the defect W1694 fixed on POST /api/v1/ueg/log, by another door. With
    sign-in on the signed-in account said it: the record's source is user:<username>, the ledger's actor is the account
    (request_owner_id), stamped actor_verified, and a source the request named is kept beside it as actor_claimed, a
    label that decides nothing (a process that confirms an outcome calls tickets.confirm in code, naming itself). With
    sign-in off (one person) the source the request names, or user:<name>, as before."""
    named = str(named or "").strip()
    if not auth_enabled():
        by = named or f"user:{(user or {}).get('username') or 'anonymous'}"
        return by, by, None, False
    who = request_owner_id(user)
    return f"user:{who}", who, (named or None), True


def _rater(row) -> Optional[str]:
    """W1698 (review 1) - the account a rating names as who gave it (given_by user:<username>), or None: a rating that
    names no account is an administrator's to read (user_can_access). Review 2 - only a rating the server stamped as
    the signed-in account's (given_by_verified, written since W1698 with sign-in on) names one. A rating given before
    W1698, or with sign-in off, carries whatever source its request named, a claim anyone could make, so it is an
    administrator's, as W1694 reads an unstamped event at GET /api/v1/ueg/recent."""
    given = (str(row.get("given_by") or "") if isinstance(row, dict) and row.get("given_by_verified") is True
             else "")
    return (given[len("user:"):] or None) if given.startswith("user:") else None


class AskRequest(BaseModel):
    query: str = Field(min_length=1)
    tier: str = "standard"


class ConfirmRequest(BaseModel):
    ticket_id: str
    resolved: bool
    by: str = ""


class RatingRequest(BaseModel):
    """A rating a PERSON gives about something this platform did.

    `rating` is typed `int` deliberately. A float is what a computed score looks like, and the store
    refuses one; declaring it `int` here makes FastAPI reject a fractional value at the edge with a 422
    rather than letting it reach a refusal deeper in. `subject` names what was rated, never who.
    """
    subject: str = Field(..., min_length=1, max_length=200,
                         description="what was rated - a product, a route, an answer, the platform")
    rating: int = Field(..., description="an integer on the 1-5 scale, given explicitly by a person")
    comment: Optional[str] = Field(None, max_length=2000)
    by: str = Field("", max_length=200, description="who gave it; defaults to the signed-in user")


class PolicyChangeRequest(BaseModel):
    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    rationale: str = ""
    rollback_plan: str = ""


@router.post("/ask")
async def support_ask(req: AskRequest, user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """Answer a support question, recording what served it and how long it really took."""
    #  W1744 (M18; FU-1906 part b) - AN ASK FOR A RESERVED DOCUMENT IS ANSWERED WITH WHERE HELP IS, before anything runs: no ticket is opened
    from agentic_core.legal import specialist as _sp1744
    _help1744 = _sp1744.reserved_help(("the question", req.query))
    if _help1744:
        return _sp1744.reserved_help_answer(
            _help1744, "answer", ticket_id=None, answered=False, provenance=_help1744["provenance"], resolved=None,
            next_step="see where help is, in the answer above", escalated=False, ledger=None)
    _uid = (user or {}).get("username") or "anonymous"
    t = tickets.create_ticket(_uid, req.query, req.tier)

    started = time.monotonic()
    text, prov, failed = "", {}, False
    try:
        #  W1754 (M27; W1508's row) - declares by the one rule (data_class.by_rule): the person's support question
        from agentic_core.ai import data_class as _dc1754
        with _dc1754.by_rule(["platform support"], req.query):
            text, prov = await ai_text(
                f"A user of this platform asks for technical support:\n\n{req.query}\n\n"
                f"Answer plainly. If you do not know, say so and say what would establish it.",
                agent="support_answer", owner_id=_uid, augment=False,
                user_text=person_said(req.query))
        #  An empty completion is NOT an answer. The archived agent returned a formatted string whatever
        #  happened, which is why its success field could be a literal.
        failed = not str(text or "").strip()
    except Exception as e:                       # noqa: BLE001 — recorded as a failure, never as an answer
        failed, text = True, ""
        prov = {**_failed_call_evidence(), "served_by": None, "is_external": False, "error": f"{e.__class__.__name__}: {e}"}
    latency_ms = (time.monotonic() - started) * 1000.0

    next_step = _ESCALATION if failed else "confirm whether this resolved it, or reply with what still fails"
    rec = tickets.record_answer(t["id"], text if not failed else "", prov.get("served_by"),
                                bool(prov.get("is_external")), failed, latency_ms, next_step)
    _ledger = await _attest_and_log("answered", {
        "ticket_id": t["id"], "user_id": _uid, "served_by": prov.get("served_by"),
        "is_external": bool(prov.get("is_external")), "failed": failed,
        "latency_ms": round(latency_ms, 1),
        #  The ANSWER is not attested — its provenance and the ticket's outcome are. Attesting the text
        #  would make the ledger a second copy of the answer, and P3.19's rule against a second store of
        #  numbers has the same root: one place holds a fact, and everything else points at it.
        "resolved": None}, _uid, verified=bool(auth_enabled() and isinstance(user, dict)))   # W1698 - who asked

    return {
        "ticket_id": t["id"],
        #  None rather than "" when the call failed: an absent answer and an empty answer read the same to a
        #  page, and only one of them is a failure.
        "answer": (rec["answer"]["text"] or None) if not failed else None,
        "answered": not failed,
        "provenance": {k: rec["answer"][k] for k in ("served_by", "is_external", "failed",
                                                     "latency_ms", "provenance_basis")},
        "resolved": None,
        "resolved_basis": ("NOT RESOLVED and not unresolved: resolving is recorded only from a confirmation, "
                           "so an answer alone never sets it. Post to /api/v1/support/confirm to record one"),
        "next_step": next_step,
        "escalated": failed,
        "ledger": _ledger,
    }


@router.post("/confirm")
async def support_confirm(req: ConfirmRequest,
                          user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """Record a confirmation — the only writer of `resolved`. W1698 - with sign-in on, the signed-in account
    confirmed it (_who): a source the request names is kept as a label only; and the ticket is the caller's own, or
    the caller an administrator: another person's ticket is answered as an id that names none, and nothing changes."""
    if auth_enabled():
        _asked = tickets.get(req.ticket_id)
        if not (isinstance(_asked, dict) and user_can_access(user if isinstance(user, dict) else None,
                                                             _asked.get("user_id"))):
            raise HTTPException(status_code=404, detail=f"no ticket {req.ticket_id}")
    _by, _actor, _claimed, _verified = _who(user, req.by)
    try:
        rec = tickets.confirm(req.ticket_id, req.resolved, _by)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"no ticket {req.ticket_id}")
    _ledger = await _attest_and_log("confirmed", {
        "ticket_id": rec["id"], "confirmed": rec["confirmed"], "confirmed_by": rec["confirmed_by"]}, _actor,
        verified=_verified, claimed=_claimed)
    out = {"ticket_id": rec["id"], "confirmed": rec["confirmed"], "confirmed_by": rec["confirmed_by"],
           "ledger": _ledger,
           "basis": ("recorded from a confirmation naming its source. Nothing on this platform confirms a "
                     "resolution on a user's behalf")}
    if _verified:                     # W1698 - with sign-in on, said: the account, and what the request named
        out.update({"by_verified": True, "by_claimed": _claimed})
    return out


@router.post("/policy-change")
async def support_policy_change(req: PolicyChangeRequest,
                                user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """File a change to support logic with the EXISTING Change Control Agency, and decide nothing here.

    The item's body requires support logic changes to go through the Change Control Agency rather than a
    second governance path. That rules out two things, not one: this module must not invent an approver,
    AND it must not leave support changes ungoverned, which is what having no filing surface at all would
    do. So this calls the same `submit_change` core the homeostasis regulator, the compliance screen and
    the evolution gate already call, and returns the CCA's own identifier and status untouched.

    `decided` is a constant False with a reason, because the only honest thing this route can say about the
    outcome is that the outcome is not its to report. A filing that rendered as an approval would be the
    second governance path the body forbids, built by accident.
    """
    from agentic_core.api.change_control import SubmitChangeRequest, submit_change
    _by = (user or {}).get("username") or "anonymous"
    #  Not swallowed: the one existing in-process caller wraps this in `except Exception: pass`, which
    #  means a change that was never filed is indistinguishable from one that was. An HTTPException from
    #  the Agency (a reserved title, an unappliable config) is the Agency's answer and belongs to the
    #  caller, so it propagates.
    change = await submit_change(SubmitChangeRequest(
        title=req.title,
        #  code_change is HIGH in the Agency's own tier map (Owner ruling FU-014). The tier is READ from
        #  the record below rather than asserted here, so a change to that map cannot be contradicted by
        #  a figure this module remembers.
        change_type="code_change",
        description=req.description,
        rationale=req.rationale,
        affected_systems=["agentic_core/support"],
        submitted_by=f"support:{_by}",
        rollback_plan=req.rollback_plan,
    ), principal=_by if user else None)
    return {
        "cca_id": change["cca_id"],
        "status": change["status"],
        "impact_tier": change["impact_tier"],
        "decided": False,
        #  NO SUPPORT-SIDE LEDGER ENTRY FOR THIS EVENT, deliberately. The Agency logs its own filing to the
        #  UEG and reports whether that append succeeded, so support re-logging it would put two records of
        #  one filing in the ledger and make a reader ask which is authoritative. The ticket events above
        #  have no other owner, which is why they carry their own. What travels here is the Agency's answer.
        "ledger_logged_by_the_agency": change.get("ueg_logged"),
        "basis": ("filed with the existing Change Control Agency under its own identifier. This module has "
                  "no approver, no gate and no apply path: whether this change happens is read from the "
                  "Agency's record, never from here"),
    }


@router.get("/sla")
async def support_sla(user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """The resolution rate over confirmed records only — None when nothing is confirmed."""
    r = tickets.rate()
    return {
        **r,
        "simulated": False,
        "method": ("confirmed_resolved / (confirmed_resolved + confirmed_unresolved). Tickets with no "
                   "confirmation are excluded from BOTH sides rather than counted as successes, which is "
                   "the difference between this figure and the archived monitor's 100%: that one divided "
                   "over tickets it had invented, against a success field that was an unconditional literal"),
    }
@router.post("/satisfaction")
async def support_record_satisfaction(req: RatingRequest,
                                      user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """Record a user-satisfaction rating. A person says what they think; nothing is inferred.

    §8 names customer/user satisfaction as one of four measures the organism monitors, and P3.27 makes
    selection depend on it. Before this route the platform had NO mechanism: the only honest treatment
    anywhere was `drad.py` holding `user_satisfaction: None` because it had no source.

    EXPLICIT ONLY, by the Owner's ruling of 2026-10-03c option (a): no dwell time, no implicit signal, no
    per-individual preference model and no behavioural aggregate. This route is the only writer, and it
    writes only what a person passed in.
    """
    #  W1698 - with sign-in on, the signed-in account gave it (_who): a source the request names is kept as a label;
    #  review 2 - and the rating is stamped as the account's (given_by_verified), the stamp the listing reads
    _by, _actor, _claimed, _verified = _who(user, req.by)
    try:
        rec = satisfaction.record_rating(req.subject, req.rating, _by, comment=req.comment,
                                         given_by_verified=_verified)
    except (TypeError, ValueError) as exc:
        #  the refusal travels to the caller with its reason. A clamped or coerced rating would read as
        #  one somebody gave, which is the whole thing this clause is against.
        raise HTTPException(status_code=422, detail=str(exc))
    _ledger = await _attest_and_log("satisfaction_rating", {
        "rating_id": rec["id"], "subject": rec["subject"], "rating": rec["rating"],
        "signal": rec["signal"]}, _actor, verified=_verified, claimed=_claimed)
    out = {
        "rating_id": rec["id"], "subject": rec["subject"], "rating": rec["rating"],
        "scale": f'{rec["scale_min"]}-{rec["scale_max"]}', "given_by": rec["given_by"],
        "signal": rec["signal"], "ledger": _ledger,
        "basis": ("recorded from what a person explicitly said, naming its source. Nothing on this "
                  "platform rates its own work on a user's behalf, and nothing is inferred from how "
                  "anyone behaved"),
    }
    if _verified:                     # W1698 - with sign-in on, said: the account, and what the request named
        out.update({"by_verified": True, "by_claimed": _claimed})
    return out


@router.get("/satisfaction")
async def support_satisfaction(subject: Optional[str] = None,
                               user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """The satisfaction figure over explicit ratings only — None with a basis when nobody has rated.

    "Nobody has said anything" and "people are satisfied" are opposite facts. This returns `state:
    not_measured` for the first and never a 0 or a flattering default, which is the same rule as /sla
    above: silence is excluded from both sides rather than counted either way.
    """
    s = satisfaction.summary(subject)
    #  W1698 (review 1) - the figure is every rating's (PLATFORM_WIDE). The ratings listed are, with sign-in on, the
    #  ones a person gave (_rater), and every one to an administrator, with sign-in off or to a call from code that
    #  names no account (user_can_access on a record naming no one); each carries its comment and who gave it
    _everyone = user_can_access(user if isinstance(user, dict) else None, None)
    _recent = (satisfaction.ratings(limit=20, subject=subject) if _everyone else
               [r for r in satisfaction.ratings(limit=1 << 30, subject=subject)
                if user_can_access(user, _rater(r))][:20])
    out = {
        **s,
        "recent": _recent,
        "simulated": False,
        "inferred_from_behaviour": False,
        "method": ("the mean of ratings a person gave explicitly, on a declared 1-5 scale. A rating is "
                   "refused rather than clamped or coerced, silence is not a rating, and NOTHING is "
                   "inferred from how anyone behaved - no dwell time, no implicit signal and no "
                   "behavioural aggregate (Owner's ruling 2026-10-03c, option (a))"),
    }
    if auth_enabled():                # W1698 (review 1) - whose ratings are listed
        out["recent_basis"] = (
            "every rating: an administrator reads them all" if _everyone else
            "the ratings you gave; the figure above is every rating's, and another person's rating is not listed")
    return out
