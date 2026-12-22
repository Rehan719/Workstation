"""MOVEMENTS BETWEEN QEP'S TRUST AND THE WORKSTATION (merged round G70: FU-2921, P6.11; holds H18, H25).

The Owner's ruling of 2026-11-29 (about 13:10 UTC): QEP is "its own entity treat it as a trust separate to and nested in
Workstation with its own accounting". Money moves between the two only as an APPROVED, PURPOSE-NAMED grant or charge:

1. A GRANT (the Workstation to the trust, booked to one purpose): in QEP's own ledger Dr held:<purpose> / Cr
   granted:<purpose>; in the Workstation's host books (ledger.QEP_HOST_ID) Dr qep_trust_grant / Cr cash.
   A CHARGE (the trust to the Workstation, a spend of one purpose): in QEP's own ledger Dr charged:<purpose> / Cr
   held:<purpose> (refused when the purpose holds less); in the host books Dr cash / Cr qep_trust_charge.
2. PROPOSED, THEN APPROVED BY A PERSON. The Owner (the administrator signed in, or the Owner with sign-in off) proposes;
   nothing moves. Only a person's approval (a loop principal, a machine name or an API key is refused:
   qep_trust.person_of) posts it. Nothing in the tree calls approve() but its route. A decision stands.
3. POSTED IN BOTH BOOKS, EACH NAMING THE OTHER'S. The trust's posting carries the host posting's id ("ref"); the host
   posting's memo names the movement and the trust's posting id. The host books are their own ledger: they take only
   these two sources and accounts, and no entity's ledger takes them (ledger._apply_posting), so nothing is
   co-mingled. QEP's own ledger still takes nothing but its own chart and sources (qep_trust._post).
4. VIRTUAL WST ONLY. No real money is read, held or paid; REAL_MONEY_ENABLED is not read here and H25 is not touched.
5. FAILS CLOSED. The trust's ledger lock is held throughout; the host posting is made before the trust's file is
   written, and if writing the trust's file fails the host posting is answered by its contra posting, so neither book
   holds half a movement. A host ledger that cannot be read whole refuses the movement.

The host books start empty: no balance is checked on the Workstation's side (its virtual cash may stand below zero
after a grant, said in the answer); FU-3200 asks the Owner whether a grant should draw on stated host funds.
"""
from __future__ import annotations

import uuid
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict

from agentic_core.auth.core import get_current_user
from agentic_core.config import StoreUnavailable, atomic_write_json, store_lock
from agentic_core.economy import ledger as _lg
from agentic_core.economy import qep_trust as _qt

HOST_ID = _lg.QEP_HOST_ID
#  kind -> (trust debit kind, trust credit kind, trust source, host debit, host credit, host source)
LEGS = {
    "grant": ("held", "granted", "trust_grant", "qep_trust_grant", "cash", "host_grant_to_qep"),
    "charge": ("charged", "held", "trust_charge", "cash", "qep_trust_charge", "host_charge_from_qep"),
}
SAID = ("A grant from the Workstation to QEP's trust, or a charge the trust pays the Workstation, is proposed by the "
        "Owner and moves nothing until a person approves it; it is then posted in both books, QEP's own ledger and the "
        "Workstation's host books, each naming the other's, booked to one purpose and never co-mingled. Virtual WST only.")
HOST_UNREAD = ("The Workstation's host books could not be read whole, so nothing was posted in either book.")
HOST_BELOW_ZERO = ("The Workstation's host books start empty and no host balance is checked: their virtual cash may "
                   "stand below zero after a grant.")


class MovementRefused(ValueError):
    def __init__(self, why: str, status: int = 422, field: Optional[str] = None):
        super().__init__(why)
        self.status = status
        self.field = field


def _find(doc: Dict[str, Any], movement_id: Any) -> Dict[str, Any]:
    mv = next((m for m in doc["movements"] if isinstance(movement_id, str) and m.get("movement_id") == movement_id),
              None)
    if mv is None:
        raise _qt.TrustRefused(f"No movement '{str(movement_id)[:40]}' is held.", 404)
    if mv.get("state") != "proposed":
        raise _qt.TrustRefused(f"This movement is {mv.get('state')} already; a decision stands as it was made.", 409)
    return mv


def propose(given: Any, who: str) -> Dict[str, Any]:
    if not isinstance(given, dict) or set(given) - {"kind", "purpose", "amount_wst", "what_for"}:
        raise _qt.TrustRefused("A movement is {kind, purpose, amount_wst, what_for}: a grant or a charge, the purpose it "
                               "is booked to, how much, and what it is for.")
    kind = given.get("kind")
    if kind not in _qt.MOVEMENT_KINDS:
        raise _qt.TrustRefused("A movement is a grant (the Workstation to the trust) or a charge (the trust to the "
                               "Workstation).", field="kind")
    purpose = _qt._purpose(given.get("purpose"))
    amount = _qt._amount(given.get("amount_wst"))
    what_for = given.get("what_for")
    if not isinstance(what_for, str) or not what_for.strip() or len(what_for) > _qt.WHAT_FOR_MOST:
        raise _qt.TrustRefused(f"What the movement is for is said in words (at most {_qt.WHAT_FOR_MOST} characters).",
                               field="what_for")
    mv = {"movement_id": "tm-" + uuid.uuid4().hex[:12], "kind": kind, "purpose": purpose, "amount_wst": amount,
          "what_for": _qt._no_person_named(what_for.strip()), "state": "proposed", "proposed_by": who,
          "proposed_at": _qt._now(), "decided_by": None, "decided_at": None, "trust_posting_id": None,
          "host_posting_id": None}
    with store_lock(_qt.ledger_path()):
        doc = _qt._read()
        if len(doc["movements"]) >= _qt.MOVEMENTS_MOST:
            raise _qt.TrustRefused(f"QEP's ledger holds {_qt.MOVEMENTS_MOST} movements, the most it keeps.", 409)
        doc["movements"].append(mv)
        atomic_write_json(_qt.ledger_path(), doc)
    return {k: mv[k] for k in _qt.MOVEMENT_FIELDS}


def approve(movement_id: Any, who: str) -> Dict[str, Any]:
    """A person's approval, and only then the two postings, each naming the other's."""
    if not isinstance(who, str) or not who.strip():
        raise _qt.TrustRefused("A movement is approved by a person, named. Nothing was posted.", 403)
    with store_lock(_qt.ledger_path()):
        doc = _qt._read()
        mv = _find(doc, movement_id)
        t_dr, t_cr, t_src, h_dr, h_cr, h_src = LEGS[mv["kind"]]
        p = mv["purpose"]
        #  the trust's side first, in memory only: a draw below a purpose's held money is refused before anything moves
        tp = _qt._post(doc, f"{t_dr}:{p}", f"{t_cr}:{p}", mv["amount_wst"], t_src)
        host = _lg.VirtualLedger(HOST_ID)
        if host.load_error:
            raise _qt.TrustRefused(HOST_UNREAD, 503)
        memo = f"QEP trust {mv['kind']} {mv['movement_id']} (trust posting {tp['posting_id']}), purpose {p}"
        try:
            hp = host.post(h_dr, h_cr, mv["amount_wst"], memo=memo, source=h_src)
        except (_lg.LedgerUnavailable, _lg.LedgerWriteRefused, _lg.PostingRefused, ValueError) as e:
            raise _qt.TrustRefused(f"{HOST_UNREAD} ({type(e).__name__})", 503) from None
        tp["ref"] = hp["posting_id"]
        mv.update(state="approved", decided_by=who, decided_at=tp["at"], trust_posting_id=tp["posting_id"],
                  host_posting_id=hp["posting_id"])
        try:
            atomic_write_json(_qt.ledger_path(), doc)
        except Exception:
            #  the trust's book could not be written: the host posting is answered by its contra, so neither book
            #  holds half a movement
            host.post(h_cr, h_dr, mv["amount_wst"], memo=f"contra of {hp['posting_id']}: {memo} was not written",
                      source=h_src)
            raise
    return {**{k: mv[k] for k in _qt.MOVEMENT_FIELDS}, "host_books": HOST_ID,
            **({"host_said": HOST_BELOW_ZERO} if mv["kind"] == "grant" else {})}


def decline(movement_id: Any, who: str) -> Dict[str, Any]:
    with store_lock(_qt.ledger_path()):
        doc = _qt._read()
        mv = _find(doc, movement_id)
        mv.update(state="declined", decided_by=who, decided_at=_qt._now())
        atomic_write_json(_qt.ledger_path(), doc)
    return {k: mv[k] for k in _qt.MOVEMENT_FIELDS}


def host_view() -> Dict[str, Any]:
    """The host books' postings, for the Owner: each names the movement and the trust's posting."""
    host = _lg.VirtualLedger(HOST_ID)
    if host.load_error:
        raise _qt.TrustRefused(HOST_UNREAD, 503)
    posts = [x for x in host._data.get("postings", []) if x.get("source") in _lg.QEP_HOST_SOURCES]
    return {"host_books": HOST_ID, "postings": posts[-200:], "balances": host.chart_balances(), "said": SAID,
            "currency": _qt.VIRTUAL}


# ── routes ────────────────────────────────────────────────────────────────────────────────────────────────────────
from agentic_core.religious_domain.roles import RoledRoute as _RoledRoute  # noqa: E402 - W1772: each answer's role
router = APIRouter(prefix="/api/v1/qep/trust/movements", tags=["qep-trust"], route_class=_RoledRoute)


class MovementIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: str
    purpose: str
    amount_wst: float
    what_for: str


@router.get("")
async def movements_view(user: dict | None = Depends(get_current_user)):
    """G70 (FU-2921) - the movements and the host books' postings, the Owner's alone; held (H18)."""
    _qt.require_giving_open(user)
    try:
        _qt.person_of(user, admin=True)
        return {"movements": _qt.ledger_view()["movements"], **host_view()}
    except (StoreUnavailable, _qt.TrustRefused) as e:
        raise _qt.http(e) from None


@router.post("")
async def movements_propose(req: MovementIn, user: dict | None = Depends(get_current_user)):
    """G70 (FU-2921) - the Owner proposes a grant or a charge: nothing moves until a person approves it; held (H18)."""
    _qt.require_giving_open(user)
    try:
        who = _qt.person_of(user, admin=True)
        return {"movement": propose(req.model_dump(), who), "said": SAID}
    except (StoreUnavailable, _qt.TrustRefused) as e:
        raise _qt.http(e) from None


@router.post("/{movement_id}/approve")
async def movements_approve(movement_id: str, user: dict | None = Depends(get_current_user)):
    """G70 (FU-2921) - a person's approval of one movement, posted in both books; held (H18)."""
    _qt.require_giving_open(user)
    try:
        who = _qt.person_of(user, admin=True)
        return {"movement": approve(movement_id, who), "said": SAID}
    except (StoreUnavailable, _qt.TrustRefused) as e:
        raise _qt.http(e) from None


@router.post("/{movement_id}/decline")
async def movements_decline(movement_id: str, user: dict | None = Depends(get_current_user)):
    """G70 (FU-2921) - a person declines one movement; nothing moves; held (H18)."""
    _qt.require_giving_open(user)
    try:
        who = _qt.person_of(user, admin=True)
        return {"movement": decline(movement_id, who), "said": SAID}
    except (StoreUnavailable, _qt.TrustRefused) as e:
        raise _qt.http(e) from None
