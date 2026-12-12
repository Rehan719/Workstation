"""Autonomous technical support, told truthfully (P3.18).

The archived version of this surface slept a tier-shaped latency and returned a formatted string
announcing a simulated resolution of whatever was asked, with a confidence of 0.96 and success=True
always. Nothing here sleeps, nothing reports a
confidence, and nothing resolves itself.

THE ROUTES AND WHAT EACH REFUSES TO CLAIM:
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
  GET  /api/v1/support/tickets  W2100 (P8.1): the caller's own tickets, newest first, each with its state, its history
                                and its words; bounded, saying how many more are not shown. Writes nothing.
  POST /api/v1/support/reopen   W2100: the caller's own ticket reopened with their words; the verdict back to
                                unconfirmed, the earlier one kept in the history.

NO SUPPORT TEAM STANDS BEHIND THIS (W2100; AUTONOMOUS_SUPPORT_REVIEW.md section 4, invariant 4: a system that cannot
escalate must say so). SUPPORT_STAFFING is "none": nobody stands behind support. W2104 (merged round A03) - an
escalated or reopened ticket raises an operations alert by its id (agentic_core/ops/alerts.py, the rule
support_escalated) while ATS is running, so it is listed in the operator's operations alerts (GET /api/v1/ops/alerts,
and the notification centre for an operator who switched the kind on); while ATS is stopped (mode OFF) no alert is
raised, and the sentence says so (review 1 of A03). The page reads the sentence from these answers and shows it under the
ask box and beside every escalated or reopened ticket.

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
#  W2100 (P8.1) - AND IT NAMES A PLACE THAT EXISTS. It said a human reviewer picks this up; no reviewer, team or
#  notification exists. Until the operator's inbox is built (W2104), the sentence says what is true.
SUPPORT_STAFFING = "none"
#  W2104 (merged round A03) - the operations alerts are built: the sentence names them, true whether ATS runs or is
#  stopped (review 1 of A03)
NO_SUPPORT_TEAM = ("This is recorded for the platform's operator to read. While ATS is running it is also listed in "
                   "the operator's operations alerts; while ATS is stopped it is not. There is no support team.")
_ESCALATION = NO_SUPPORT_TEAM
#  W2100 - the caller's own tickets listed at most this many, newest first; the rest are counted, never dropped silently
TICKETS_SHOWN = 50
HISTORY_SHOWN = 20
MESSAGES_SHOWN = 10
UNKNOWN_TICKET = "no ticket {ticket_id}"
#  review 2 of A01 - an answered ticket's next step: confirm it, or reopen it with your words (recorded, nobody notified)
REOPEN_STEP = ("confirm whether this resolved it, or reopen it under Your tickets with what still fails; a reopened "
               "ticket is recorded for the platform's operator to read, and listed in the operator's operations "
               "alerts while ATS is running; there is no support team")


def _to_inbox(ticket_id: str) -> None:
    """W2104 (merged round A03, P8.5) - an escalated or reopened ticket raises an operations alert naming its id only
    (never its words); none while ATS is stopped (the sentence says so); a failure never stops the answer, and is
    logged by its kind."""
    import logging
    try:
        from agentic_core.ops import alerts
        alerts.raise_event("support.escalated", ticket_id)
        __import__("agentic_core.ops.intake", fromlist=["note"]).note("ticket", "support", "ticket_escalated", ref=ticket_id)  # W2107
    except Exception as exc:                     # noqa: BLE001 - logged, never raised into the person's answer
        logging.getLogger("agentic_core.api.support").warning("support: the operations alert was not raised (%s)",
                                                              type(exc).__name__)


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
    #  W2100 - one of the asker's own entities, when the question is about it: another's or an unknown id is refused
    #  as an unknown entity, before anything is written
    vsb_id: Optional[str] = Field(None, max_length=200)


class ConfirmRequest(BaseModel):
    ticket_id: str
    resolved: bool
    by: str = ""
    #  W2100 - the state the person read; given, a ticket no longer in it is refused 409 with the state it is in
    expect: Optional[str] = None


class ReopenRequest(BaseModel):
    """W2100 - the caller's own ticket, reopened with their words."""
    ticket_id: str = Field(..., min_length=1, max_length=100)
    words: str = Field(..., min_length=1, max_length=2000)
    expect: Optional[str] = None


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
    #  W2100 (P8.1) - an entity named is one the asker may read (the Cockpit's own read, entity_for_caller); another's
    #  and an unknown id are one answer, the unknown entity's, and nothing is written
    _vsb = str(req.vsb_id or "").strip() or None
    if _vsb is not None:
        from agentic_core.api.vsb import entity_for_caller
        if entity_for_caller(_vsb, user if isinstance(user, dict) else None) is None:
            raise HTTPException(status_code=404, detail=f"VSB {_vsb} not found.")
    t = tickets.create_ticket(_uid, req.query, req.tier, vsb_id=_vsb)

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

    #  review 2 of A01 - "reply" named a conversation nobody is on the other end of: the way back is the reopen, and
    #  the person is told before they use it that nobody is notified
    next_step = _ESCALATION if failed else REOPEN_STEP
    rec = tickets.record_answer(t["id"], text if not failed else "", prov.get("served_by"),
                                bool(prov.get("is_external")), failed, latency_ms, next_step)
    if failed:
        _to_inbox(t["id"])                       # W2104 - an escalated ticket raises an operations alert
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
        #  W2100 - the ticket's state, and who stands behind support: nobody (said on every answer, read by the page)
        "state": rec.get("state"),
        "state_words": tickets.STATE_WORDS.get(rec.get("state")),
        "vsb_id": rec.get("vsb_id"),
        "staffing": SUPPORT_STAFFING,
        "staffing_sentence": NO_SUPPORT_TEAM,
    }


@router.post("/confirm")
async def support_confirm(req: ConfirmRequest,
                          user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """Record a confirmation — the only writer of `resolved`. W1698 - with sign-in on, the signed-in account
    confirmed it (_who): a source the request names is kept as a label only; and the ticket is the caller's own, or
    the caller an administrator: another person's ticket is answered as an id that names none, and nothing changes."""
    if auth_enabled():
        _asked = tickets.get(req.ticket_id)
        if not (isinstance(_asked, dict) and __import__("agentic_core.auth.owner_ids", fromlist=["may_reach"]).may_reach(
                user if isinstance(user, dict) else None, _asked, "user_id")):   # W2707 - by the account id
            raise HTTPException(status_code=404, detail=f"no ticket {req.ticket_id}")
    _by, _actor, _claimed, _verified = _who(user, req.by)
    try:
        rec = tickets.confirm(req.ticket_id, req.resolved, _by,
                              tickets.ANY if req.expect is None else req.expect)    # W2100 - compare-and-set
    except KeyError:
        raise HTTPException(status_code=404, detail=f"no ticket {req.ticket_id}")
    except tickets.StaleTransition as e:
        raise HTTPException(status_code=409, detail={"refused": str(e), "state": e.current})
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

def _mine(user) -> Optional[str]:
    """W2100 - whose tickets a caller lists and reopens: with sign-in on, the signed-in account's own (an administrator's
    too: the platform-wide views are P8.7's, not this route's); with it off, every ticket is the one person's (None)."""
    if not auth_enabled():
        return None
    #  a call naming no account owns nothing here ("" is no ticket's owner): never every ticket
    return str((user.get("username") if isinstance(user, dict) else "") or "")


def _said_by(by: Any, me: Optional[str]) -> Any:
    """W2100 (review 1) - a move's actor as the owner may read it: themselves as "you", the platform and a process by
    their own label, and any other account (an administrator's confirmation) as "an administrator", never by name."""
    if not isinstance(by, str) or not by.startswith("user:"):
        return by
    return "you" if (me is None or by == f"user:{me}") else "an administrator"


def _move_view(h: Dict[str, Any], me: Optional[str]) -> Dict[str, Any]:
    """One move as the owner reads it: every actor named through _said_by, the earlier verdict's included."""
    out = {k: h.get(k) for k in ("state", "at", "derived") if k in h}
    out["by"] = _said_by(h.get("by"), me)
    ec = h.get("earlier_confirmation")
    if isinstance(ec, dict):
        out["earlier_confirmation"] = {"confirmed": ec.get("confirmed"), "confirmed_at": ec.get("confirmed_at"),
                                       "confirmed_by": _said_by(ec.get("confirmed_by"), me)}
    return out


def _ticket_view(r: Dict[str, Any], now: float, me: Optional[str]) -> Dict[str, Any]:
    state = tickets.state_of(r, now)
    a = r.get("answer") if isinstance(r.get("answer"), dict) else None
    hist = tickets.history_of(r)
    msgs = r.get("messages") if isinstance(r.get("messages"), list) else []
    return {
        "ticket_id": r.get("id"), "state": state, "state_words": tickets.STATE_WORDS.get(state),
        "stored_state": r.get("state") if r.get("state") in tickets.STATES else None,
        "query": r.get("query"), "created_at": r.get("created_at"), "answered_at": r.get("answered_at"),
        "answer": ((a.get("text") or None) if a and not a.get("failed") else
                   (r.get("answer") if isinstance(r.get("answer"), str) and r.get("answer") else None)),
        "provenance_basis": a.get("provenance_basis") if a else None,
        "next_step": r.get("next_step"), "confirmed": r.get("confirmed"), "vsb_id": r.get("vsb_id"),
        "escalated": state == tickets.ESCALATED,
        "history": [_move_view(h, me) for h in hist[-HISTORY_SHOWN:] if isinstance(h, dict)],
        "history_not_shown": max(0, len(hist) - HISTORY_SHOWN),
        "messages": [{"words": m.get("words"), "at": m.get("at")} for m in msgs[-MESSAGES_SHOWN:]
                     if isinstance(m, dict)],
        "messages_not_shown": max(0, len(msgs) - MESSAGES_SHOWN),
        "may_reopen": state != tickets.OPEN,
    }


@router.get("/tickets")
def support_tickets(user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2100 (P8.1) - the caller's own tickets, newest first, at most TICKETS_SHOWN, saying how many more are not shown.
    Reads the store and writes nothing (a ticket the read path reads as closed_unconfirmed is shown so, not written).
    With sign-in on another person's ticket is never listed; with it off every ticket is the one person's."""
    from agentic_core.config import StoreUnavailable
    me = _mine(user)
    try:
        rows = tickets.owned(me)
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"The support tickets could not be read ({e}); none is shown.")
    now = tickets._now()
    shown = [_ticket_view(r, now, me) for r in rows[:TICKETS_SHOWN]]
    more = max(0, len(rows) - TICKETS_SHOWN)
    return {
        "tickets": shown, "shown": len(shown), "more_not_shown": more,
        "listed_basis": ((f"your {len(shown)} newest ticket(s); {more} more not shown" if more else
                          f"your {len(shown)} ticket(s)")
                         + ("" if auth_enabled() else "; sign-in is off, so every ticket on this machine is the one "
                                                      "person's")),
        "states": {k: tickets.STATE_WORDS[k] for k in tickets.STATES},
        "unconfirmed_close_days": tickets.close_days(),
        "unconfirmed_close_basis": (f"a ticket answered and not confirmed for {tickets.close_days()} days is closed "
                                    f"without a confirmation: that is not resolved, and it is on neither side of the "
                                    f"resolution rate (the server's setting)"),
        "staffing": SUPPORT_STAFFING,
        "staffing_sentence": NO_SUPPORT_TEAM,
    }


@router.post("/reopen")
async def support_reopen(req: ReopenRequest, user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2100 (P8.1) - reopen the caller's own ticket with their words: kept as a message, state reopened, the verdict
    back to unconfirmed (the earlier confirmation kept in the history). With sign-in on another person's ticket is
    answered exactly as an unknown id (404, the same body), and nothing is written."""
    me = _mine(user)
    unknown = HTTPException(status_code=404, detail=UNKNOWN_TICKET.format(ticket_id=req.ticket_id))
    found = tickets.get(req.ticket_id)
    if not isinstance(found, dict) or (me is not None and tickets.owner_of(found) != me):
        raise unknown
    _by, _actor, _claimed, _verified = _who(user, "")
    try:
        rec = tickets.reopen(req.ticket_id, req.words, _by, tickets.ANY if req.expect is None else req.expect)
    except KeyError:
        raise unknown
    except tickets.StaleTransition as e:
        raise HTTPException(status_code=409, detail={"refused": str(e), "state": e.current})
    except tickets.RefusedTransition as e:
        raise HTTPException(status_code=409, detail={"refused": str(e), "state": tickets.state_of(found)})
    _to_inbox(rec["id"])                         # W2104 - a reopened ticket raises an operations alert
    _ledger = await _attest_and_log("reopened", {"ticket_id": rec["id"], "state": rec["state"]}, _actor,
                                    verified=_verified, claimed=_claimed)
    return {"ticket_id": rec["id"], "state": rec["state"], "state_words": tickets.STATE_WORDS.get(rec["state"]),
            "confirmed": rec["confirmed"], "history_entries": len(rec.get("history") or []), "ledger": _ledger,
            "staffing": SUPPORT_STAFFING, "staffing_sentence": NO_SUPPORT_TEAM,
            "basis": ("your words are kept on the ticket and it is reopened; the earlier verdict stays in its history. "
                      + NO_SUPPORT_TEAM)}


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
    #  review 2 of G08 (FU-2644) - an administrator's "every rating" holds a customer business's only under a grant
    _recent = (__import__("agentic_core.auth.owner_ids", fromlist=["listed_rows"]).listed_rows(
                   user, satisfaction.ratings(limit=1 << 30, subject=subject))[:20] if _everyone else
               [r for r in satisfaction.ratings(limit=1 << 30, subject=subject)
                if __import__("agentic_core.auth.owner_ids", fromlist=["may_reach"]).may_name(user, _rater(r), __import__("agentic_core.auth.owner_ids", fromlist=["may_reach"]).made_at_any(r))][:20])   # W2707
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


#  ═══ G18 (merged round: A07 W2113, A09 W2116 + W2117; P8.12 clause 5, P8.15) - AN ENTITY'S SUPPORT IS ITS OWN ═══════
#  The entity owner's Support panel on the Cockpit (OpsEntitySupport.tsx) and the support page's knowledge search.
#    GET  /api/v1/support/knowledge?q=&vsb_id=            active, unexpired known errors in the caller's scope only (the
#                                                         platform's; an entity's for its owner); each marked untrusted
#    GET  /api/v1/support/entity/{vsb_id}                 the owner's panel: the entity's tickets, incidents, the probes
#                                                         that cover its services, its known errors, its consents and
#                                                         who read under them, its fix offers and actions
#    POST /api/v1/support/entity/{vsb_id}/consent         {incident_id, days}: a dated consent for ONE incident (at most
#                                                         30 days, 14 by default); every read under it is logged
#    POST /api/v1/support/entity/{vsb_id}/consent/{consent_id}/withdraw
#    POST /api/v1/support/entity/{vsb_id}/actions/{action_id}/run      an entity action, run by a person
#    POST /api/v1/support/entity/{vsb_id}/approvals       {action_id, for_account, days}: the owner's own approval
#    POST /api/v1/support/entity/{vsb_id}/approvals/{approval_id}/withdraw   the owner withdraws that approval
#    POST /api/v1/support/entity/{vsb_id}/fixes/{offer_id}/{move}      accept, decline or apply an offered fix
#  Anyone but the entity's owner (another owner, a member, a reviewer, an administrator, a loop principal) is answered
#  exactly as an entity id naming nothing (404, the same body). Each is held with what ATS can see (hold H40, as the
#  ops routes: with sign-in on, open for the Owner's review accounts only).
ENTITY_PROBES: tuple = ()          # (probe id, service id) pairs that watch an entity's own service: none yet


class ConsentRequest(BaseModel):
    model_config = __import__("agentic_core.api._strict_models", fromlist=["STRICT"]).STRICT
    incident_id: str = Field(..., max_length=40)
    days: Optional[int] = None


class EntityApprovalRequest(BaseModel):
    model_config = __import__("agentic_core.api._strict_models", fromlist=["STRICT"]).STRICT
    action_id: str = Field(..., max_length=60)
    for_account: str = Field(..., max_length=120)
    days: int = 7


def _held2116(user: Any) -> None:
    from agentic_core.api.ops import _reads_held
    _reads_held(user)


def _said2116(r: Exception) -> HTTPException:
    return HTTPException(status_code=getattr(r, "status", 503), detail=getattr(r, "detail", str(r)))


def _me2116(user: Any) -> Any:
    return user if isinstance(user, dict) else None


def _owner2116(vsb_id: str, user: Any) -> None:
    from agentic_core.ops import scope
    try:
        scope.owner_entity(_me2116(user), vsb_id)
    except scope.NotFound as r:
        raise _said2116(r) from None


@router.get("/knowledge")
def support_knowledge(q: str = "", vsb_id: Optional[str] = None,
                      user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2113 (P8.12 clause 5) - knowledge search over active, in-scope records only. Reads."""
    _held2116(user)
    from agentic_core.ops import knowledge, scope
    try:
        return knowledge.search(q[:200], _me2116(user), vsb_id=vsb_id)
    except (knowledge.Refused, scope.NotFound) as r:
        raise _said2116(r) from None


@router.get("/entity/{vsb_id}")
def support_entity(vsb_id: str, user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2116 (P8.15 clause 1) - the entity owner's Support panel. Reads; writes nothing."""
    _held2116(user)
    _owner2116(vsb_id, user)
    from agentic_core.ops import actions, federation, incidents, knowledge
    from agentic_core.config import StoreUnavailable
    try:
        mine = [r for r in tickets.owned(None) if r.get("vsb_id") == vsb_id]
        incs = [incidents.shown(i) for i in incidents.read_doc()["incidents"] if i.get("vsb_id") == vsb_id]
        probs = [p for p in incidents.read_doc()["problems"] if p.get("vsb_id") == vsb_id]
        services = sorted({i["service"] for i in incs} | {f"compliance:vsb:{vsb_id}"})
        #  the readiness probes (agentic_core/ops/probes.py) watch the platform's services; none is an entity's yet
        covering = [{"probe": pid, "service": sid} for pid, sid in ENTITY_PROBES if sid in services]
        out = {"vsb_id": vsb_id,
               "tickets": [_ticket_view(r, tickets._now(), None) for r in mine[:TICKETS_SHOWN]],
               "incidents": incs[-50:][::-1], "problems": probs[-50:][::-1], "services": services,
               "probes": covering,
               "probes_said": (None if covering else "no probe covers this entity's services yet: its compliance "
                                                     "screen's regressions open its incidents (the heartbeat's "
                                                     "rotation)"),
               "knowledge": knowledge.for_entity(vsb_id), "consent": federation.for_entity(vsb_id),
               "actions": actions.for_entity(vsb_id),
               "basis": ("your entity's support is yours: the platform sees your incidents as counts only, unless you "
                         "consent for one incident, and every read under a consent is listed here"),
               "staffing": SUPPORT_STAFFING, "staffing_sentence": NO_SUPPORT_TEAM}
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"The entity's support could not be read ({e}); none is shown.")
    except (incidents.Refused, knowledge.Refused, federation.Refused, actions.Refused) as r:
        raise _said2116(r) from None
    return out


@router.post("/entity/{vsb_id}/consent")
def support_entity_consent(vsb_id: str, req: ConsentRequest,
                           user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2117 (P8.15 clause 3) - the owner's dated consent for one incident."""
    _held2116(user)
    from agentic_core.ops import federation, incidents, scope
    try:
        return federation.grant(_me2116(user), vsb_id, req.incident_id, req.days)
    except (federation.Refused, scope.NotFound, incidents.Refused) as r:
        raise _said2116(r) from None


@router.post("/entity/{vsb_id}/consent/{consent_id}/withdraw")
def support_entity_consent_withdraw(vsb_id: str, consent_id: str,
                                    user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2117 - the owner withdraws a consent; the incident is a count again at once."""
    _held2116(user)
    from agentic_core.ops import federation, scope
    try:
        return federation.withdraw(_me2116(user), vsb_id, consent_id)
    except (federation.Refused, scope.NotFound) as r:
        raise _said2116(r) from None


@router.post("/entity/{vsb_id}/actions/{action_id}/run")
def support_entity_action(vsb_id: str, action_id: str,
                          user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2116 (P8.15 clause 2) - one of the entity's own actions, run by a person."""
    _held2116(user)
    from agentic_core.ops import actions, scope
    try:
        return actions.run(_me2116(user), vsb_id, action_id)
    except (actions.Refused, scope.NotFound) as r:
        raise _said2116(r) from None


@router.post("/entity/{vsb_id}/approvals")
def support_entity_approval(vsb_id: str, req: EntityApprovalRequest,
                            user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2116 - the owner's own dated standing approval for one person to run one entity action."""
    _held2116(user)
    from agentic_core.ops import actions, scope
    try:
        return actions.approve(_me2116(user), vsb_id, req.action_id, req.for_account, req.days)
    except (actions.Refused, scope.NotFound) as r:
        raise _said2116(r) from None


@router.post("/entity/{vsb_id}/approvals/{approval_id}/withdraw")
def support_entity_approval_withdraw(vsb_id: str, approval_id: str,
                                     user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """Review 1 of G18 (W2116) - the owner withdraws their own standing approval at once (it was withdrawable in the
    store with no door to it, so an approval lived to its expiry)."""
    _held2116(user)
    from agentic_core.ops import actions, scope
    try:
        return actions.withdraw_approval(_me2116(user), vsb_id, approval_id)
    except (actions.Refused, scope.NotFound) as r:
        raise _said2116(r) from None


@router.post("/entity/{vsb_id}/fixes/{offer_id}/{move}")
def support_entity_fix(vsb_id: str, offer_id: str, move: str,
                       user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2117 (P8.15 clause 4) - the owner accepts, declines or applies a fix offered to their entity."""
    _held2116(user)
    _owner2116(vsb_id, user)
    from agentic_core.ops import actions, scope
    fn = {"accept": actions.accept, "decline": actions.decline, "apply": actions.apply}.get(move)
    try:
        o = next((x for x in actions._read()["offers"] if x.get("id") == offer_id), None)
        if fn is None or o is None or o.get("vsb_id") != vsb_id:
            raise scope.NotFound(scope.NOT_FOUND_RECORD.format(kind="offer", rid=offer_id[:40]))
        return fn(_me2116(user), offer_id)
    except (actions.Refused, scope.NotFound) as r:
        raise _said2116(r) from None
