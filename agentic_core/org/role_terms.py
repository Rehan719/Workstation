"""A ROLE'S TERMS - HOW OFTEN ITS DUTY COMES ROUND AND HOW ITS MANDATE READS - AND EACH ROLE PROPOSAL AS A COMMISSION
(G145, P18.6; row FU-3175 (c) and (d)).

G112's loop proposed a role's STATE only. Its outcomes also say two other things, and here each is a PROPOSAL a person
decides, on the same path as a state (the design store's proposal; the Change Control record it needs; the owner's act
at their own session), for an entity and for Workstation's own organisation alike:

    CADENCE   a seat whose drafts were all accepted over the window, with none sent back, may be asked less often: its
              duty's period one step longer (daily, weekly, monthly). The duty's words, criterion and reviewer stay.
    MANDATE   a seat whose drafts were sent back more than once, but not mostly, may have a remit that reads unclearly: a
              person writes the new wording (the proposal writes none). It is how the remit READS in the seat's own
              composition, material and never an instruction: what the seat may do, may never do, reads or spends is the
              catalogue's, and no wording changes it.

Kept where the scope's role changes are kept: an entity's in the design store under its id (key "terms"), Workstation's
in its roster's changes (ops "cadence" and "mandate"). The catalogue itself is never written.

A PROPOSAL IS A COMMISSION (commission_for): each filed role proposal is proposed in the one commission store as kind
"organisation", source "organisation_observation", in its scope, for a person to decide. Nothing works on it. When the
owner applies the proposal, or acts on the role another way, the same person's act settles its commission.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

_log = logging.getLogger("agentic_core.org.role_terms")

PLATFORM = "platform"
CADENCES = ("daily", "weekly", "monthly")
MANDATE_CAP = 300
MIN_RETURNED = 2
CADENCE_WHY = ("asked {every}, its work over the last {days} days was accepted {n} of {n} times and never sent back: a "
               "person may want to read it less often")
MANDATE_WHY = ("its work over the last {days} days was sent back {bad} of {n} times, not mostly: its remit may read "
               "unclearly, and a person may reword it (its lessons say what was missing)")
BAD_CADENCE = "A duty's period is daily, weekly or monthly, and not the one it has now. Nothing was written."
BAD_MANDATE = f"A mandate's wording is 20 to {MANDATE_CAP} characters. Nothing was written."
NOT_THE_TEXT = ("Record {cca} does not hold this wording: the record a person approved states the mandate in its own "
                "description, word for word. Nothing was written.")


def now(scope: str) -> Dict[str, Dict[str, str]]:
    """{"cadence": {duty key: period}, "mandate": {seat id: wording}} as decided for this scope; the catalogue's own
    where nothing was."""
    out: Dict[str, Dict[str, str]] = {"cadence": {}, "mandate": {}}
    if scope == PLATFORM:
        from agentic_core.api import people
        for c in people._roster_changes():
            if c.get("op") == "cadence" and c.get("value") in CADENCES and c.get("duty_key"):
                out["cadence"][str(c["duty_key"])] = c["value"]
            elif c.get("op") == "mandate" and c.get("value"):
                out["mandate"][str(c.get("seat_id"))] = str(c["value"])
        return out
    from agentic_core.org import design
    kept = (design._store().get(str(scope)) or {}).get("terms") or {}
    for k in out:
        if isinstance(kept.get(k), dict):
            out[k] = {str(a): str(b) for a, b in kept[k].items() if k != "cadence" or b in CADENCES}
    return out


def words(text: Any) -> str:
    return " ".join(str(text or "").split())


def _duty(seat_id: str, duty_key: Any, catalogue=None) -> Optional[Dict[str, Any]]:
    from agentic_core.org import design, role_duties
    seat = next((s for s in (catalogue or design.catalogue_now()) if s.get("seat_id") == seat_id), None)
    rows = role_duties.recurring(seat) if seat else []
    return next((d for d in rows if d["key"] == duty_key), None)


def problem(scope: str, seat_id: str, what: str, value: Any, duty_key: Any, record: Dict[str, Any]) -> Optional[str]:
    """Why this change of terms is not one, or is not the one the approved record states; None when it is."""
    if what == "cadence":
        d = _duty(seat_id, duty_key)
        if d is None or value not in CADENCES or now(scope)["cadence"].get(d["key"], d["every"]) == value:
            return BAD_CADENCE
        return None
    text = words(value)
    if not 20 <= len(text) <= MANDATE_CAP:
        return BAD_MANDATE
    if text not in words(record.get("description")):
        return NOT_THE_TEXT.format(cca=record.get("cca_id"))
    return None


def findings(scope: str, states: Dict[str, Optional[str]], by_seat: Dict[str, Dict[str, int]], days: int,
             by: str) -> List[Dict[str, Any]]:
    """The changes of terms the window's outcomes call for (proposals; nothing applied). Active seats only; never one
    whose work was mostly sent back (that is its state's proposal)."""
    from agentic_core.org import design, learning, role_duties
    terms, out = now(scope), []
    for seat in design.catalogue_now():
        sid = seat["seat_id"]
        n = by_seat.get(sid)
        if not n or states.get(sid) != "active" or seat.get("tier") in ("board", "ivva", "ivva_seat"):
            continue
        bad, decided = n["returned"] + n["failed"], n["accepted"] + n["returned"] + n["failed"]
        base = {"seat_id": sid, "source": "role_observation", "by": by,
                "evidence": {"window_days": days, "accepted": n["accepted"], "returned": n["returned"],
                             "failed": n["failed"], "not_independently_verified": n["not_independently_verified"]}}
        if decided < learning.MIN_DECIDED:
            continue
        if bad == 0:
            for d in role_duties.recurring(seat):
                every = terms["cadence"].get(d["key"], d["every"])
                if every != CADENCES[-1]:
                    to = CADENCES[CADENCES.index(every) + 1]
                    out.append({**base, "propose": f"cadence:{to}", "duty_key": d["key"],
                                "why": CADENCE_WHY.format(every=every, days=days, n=decided)})
        elif n["returned"] >= MIN_RETURNED and bad * 2 <= decided:
            out.append({**base, "propose": "mandate", "why": MANDATE_WHY.format(days=days, bad=bad, n=decided)})
    return out


# ── a role proposal as a commission ────────────────────────────────────────────────────────────────────────────────
def commission_for(scope: str, p: Dict[str, Any]) -> Optional[str]:
    """The proposal proposed as a commission of its scope; its id, or None (said in the log; the proposal stands)."""
    from agentic_core.api import commissions as cm
    try:
        c = cm.propose(source_kind="organisation_observation", scope=scope, kind="organisation", criteria=[],
                       source_ref={"entity": scope, "proposal": p["proposal_id"]}, by_principal=str(p.get("by") or
                                                                                                    "the re-read"),
                       need={"what": f"Decide a role change: {p['seat_id']} to {p['propose']}", "where": "organisation",
                             "evidence": p["proposal_id"]})
        return c["id"]
    except Exception as e:                              # noqa: BLE001 - said; nothing is decided by it either way
        _log.warning("G145 proposal %s filed with no commission (%s)", p.get("proposal_id"), type(e).__name__)
        return None


def settle(p: Dict[str, Any], user: Any, applied: bool) -> None:
    """The person's act on the proposal, kept on its commission: authorised when applied, deferred when they acted on
    the role another way. The commission store checks the person again; one that has moved is left as it is."""
    from agentic_core.api import commissions as cm
    cid = p.get("commission_id")
    if not cid:
        return
    try:
        if applied:
            cm.transition(cid, "proposed", "authorised", {"board_ratified": True}, user)
        else:
            cm.transition(cid, "proposed", "deferred", {"reason": "the owner acted on this role another way"}, user)
    except Exception as e:                              # noqa: BLE001 - said; the role's change stands on its record
        _log.warning("G145 commission %s not settled (%s)", cid, type(e).__name__)
