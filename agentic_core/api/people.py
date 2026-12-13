"""AN ENTITY'S SEATS AND ITS VIRTUAL PAY RUNS (P5.8 clauses 1 and 2; merged round M11: W1800 and W1801).

OWNER RULING 2026-10-11 (P5.8 clause 1): an entity lists its seats and what fills each - a platform resource, a named
person, or nobody - and a vacant seat is shown vacant. Clause 2: a pay run is a set of postings from the entity's
reserve to an expense account, one line for each seat a person holds (a platform resource is never paid in one; an
unregistered entity may not run one), in virtual WST, held until a person approves it whatever its size, refused when
the balance cannot cover it; the page says the amount leaves the simulation and pays nobody, computes no tax, pension
or statutory figure, and says that a real payroll needs a payroll provider and an accountant.

    GET  /api/v1/people/{vsb_id}/seats                          every seat and what fills it
    PUT  /api/v1/people/{vsb_id}/seats/{seat_id}/fill           a person in a seat (sign-in on), or a fill ended
    PUT  /api/v1/people/{vsb_id}/seats/{seat_id}/fill/state     the owner suspends, resumes or ends a fill (W2202)
    POST /api/v1/people/{vsb_id}/seats/{seat_id}/leave          the holder leaves their own seat (W2202)
    GET  /api/v1/people/{vsb_id}/pay-runs                       the entity's pay runs and what can be paid
    POST /api/v1/people/{vsb_id}/pay-runs                       compose a run: held at Change Control, posts nothing
    POST /api/v1/people/{vsb_id}/pay-runs/{run_id}/release      after a person's approval: posts exactly its lines

THE SEATS ARE DERIVED, never typed: read at request time from the entity's own rosters - its Board (the chief and the
directors its record holds), A.8's executive board where its record carries one, and the delivery cascade's roles
(the CEO and the cascade's default C-Suite, agentic_core/api/swarm.py). A role the platform's agents play (the Board
and the cascade) is a platform resource, named as one (decision 16: it advises; every act is the founder's); the
executive board's divisions are played by no one and are shown vacant. No founder types a seat title (question 2).

A PERSON IN A SEAT is a display label and, where the person holds an account, its account id; nothing else about them
is kept (question 1, and the Owner's ruling: a seat holds a label and an account id only). The body is an allow-list:
any other field is refused 422 by its name, and a label is letters of any script, spaces, hyphens, apostrophes and
full stops that end a word only, so no contact detail, date or reference number can ride in it. Until sign-in is on, NO record of a real person other
than the Owner is kept: with sign-in off a person fill is refused 409 and nothing is written. A fill records who
entered it and when, and says it was entered by a person and not verified. Ending a fill (kind none, W2202) keeps it
as the seat's history; the seat then shows what its roster says fills it. Nothing is deleted from the entity.

A PAY RUN (W1801): lines of {seat_id, amount_wst}, one per seat a person holds, each amount entered by the person
composing it (virtual WST, never computed from anything). A line for a platform resource or a vacant seat is refused
naming the seat; an unregistered entity is refused 409; a total the reserve fund cannot cover is refused 409 and the
books are not touched. A composed run is held at Change Control (the economy's gate, class "pay_run", no threshold)
and posts nothing. Released once a person's explicit decision approves it (Change Control's own checks, the
submitter's refusal included) and the release is asked: cover is checked again under the ledger's lock, then exactly
the run's lines post, Dr pay_run / Cr reserve_fund, each memo carrying the run id and "virtual WST: leaves the
simulation and pays nobody". A run is claimed before it posts (released once; a second release posts nothing); a
rejected run posts nothing. No tax, pension, national insurance, gross, net or statutory figure is computed or keyed.
Nothing here imports a payment rail: no real money moves (REAL_MONEY_ENABLED stays off; P4.6).

HELD FROM THE PUBLIC (H26, docs/HOLDS_REGISTER.json; the Owner's ruling of 28 Nov 2026 ~20:45 and ~22:20 UK): with
sign-in on, these routes answer only the Owner's review accounts (agentic_core/holds.py is_open); every other account,
an administrator's included, is answered 423 with the hold's sentence. With sign-in off (the Owner's own install) they
answer the Owner. Another person's entity is answered exactly as an id that names no entity (404), before the hold.

A REVIEWER MOVES NO MONEY (W1672's rule; the M11 base fix): composing a pay run and releasing one are acts of
agentic_core/auth/core.py's REVIEWER_REFUSED, so an account of the reviewer role - a reviewer's review account included,
for which H26 opens - is refused both (403, the floor's own sentence) before the route runs; it still reads the seats
and the runs, and fills its own entity's seats (no money). The Owner's own review accounts (role user) compose as
the entity's owner, and a run they compose is still held for an administrator's explicit decision at Change Control.

A SEAT'S STATES AND MEMBERSHIP (W2202, merged round R02; P9.3 clauses 1-3). A person's fill is appointed, suspended or
ended. The entity's owner suspends, resumes or ends it (PUT .../fill/state {to, reason_kind}, reason_kind one of "by the
owner", "by the person", "term ended"); the holder leaves by their own act (POST .../seats/{seat_id}/leave). Every change
is a dated fact on the fill (appointed, suspended, resumed, ended; on; by the owner or by the holder, a role and never a
name), and an ended fill is kept as the seat's history, never removed: putting another person in a seat, or ending a
fill, ends the one there. A fill kept before W2202 is read as appointed, with no facts. Erasure
(agentic_core/retention.py's _erase_seats) still takes a person's label and account id, from history too. The entity's
members are read from these fills at every call (agentic_core/org/membership.py): its owner and every account holding an
appointed fill in a seat its rosters hold now. A member who is not the owner reads the seats (the holder sees their own
fill's facts; the owner sees every seat's history); only the owner changes a seat, a reviewer's account never changes a
state (REVIEWER_REFUSED), and a suspended or ended seat is paid in no run. The Owner's question HQ2 (an engagement kind,
start, review-by and end dates and the owner's dated attestation on a fill) is not answered, so a fill carries none of
them: it stays a display label and an account id, with its state.
"""
from __future__ import annotations

import math
import re
import time
import unicodedata
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, Depends, HTTPException

from agentic_core.auth.core import get_current_user

router = APIRouter(prefix="/api/v1/people", tags=["people"])

HOLD_ID = "H26"
HELD = ("Held from the public: an entity's seats and its virtual pay runs are built and ON for the Owner's review "
        "accounts only (hold H26 of the holds register); nothing here is released to the public, and this account "
        "is not one of those.")
BOUNDARY = ("No record of a real person other than the Owner is kept before sign-in is on. With sign-in off a seat is "
            "never filled by a person: it shows what its roster says fills it, or vacant. With sign-in on the entity's "
            "owner may put a person in a seat as a display label and, where the person holds an account, its account "
            "id, and nothing else about them.")
PERSON_REFUSED_SIGNED_OUT = ("A person was not put in this seat, and nothing was written: sign-in is off, and until it "
                             "is on no record of a real person other than the Owner is kept.")
PLATFORM_RESOURCE = "Workstation's AI {title}, a platform resource: it advises; every act is the founder's."
VACANT = "vacant"
NOT_VERIFIED = "entered by a person, not verified"
SEATS_BASIS = ("Each seat is read from this entity's own rosters when it is asked for, never typed: its Board (the "
               "chief and directors its record holds), its executive board where its record carries one, and the "
               "delivery cascade's roles. The Board and the cascade are played by the platform's agents; the executive "
               "board's divisions are played by no one and are shown vacant. A seat says only what fills it: nothing "
               "here measures, ranks or pays a person.")
PAYS_NOBODY = ("Virtual WST only: a pay run's amount leaves the simulation and pays nobody; no real money moves.")
NOTHING_COMPUTED = ("Nothing here computes a tax, pension, national insurance or other statutory figure: each line's "
                    "amount is the figure the person composing the run entered.")
REAL_PAYROLL = "A real payroll needs a payroll provider and an accountant; this is not one."
APPROVER_SIGNED_OUT = ("With sign-in off, whoever sends the decision in Change Control is recorded as its approver; no "
                       "account is checked.")
POSTING_MEMO = "pay run {run_id}, seat {seat_id}: virtual WST: leaves the simulation and pays nobody"
#  W2202 (P9.3 clauses 1-3) - a fill's states, the reasons an owner records, and the sentences the answers carry
APPOINTED, SUSPENDED, ENDED = "appointed", "suspended", "ended"
STATES = (APPOINTED, SUSPENDED, ENDED)
REASON_KINDS = ("by the owner", "by the person", "term ended")
#  the fact each move writes: (from, to) -> fact
MOVES = {(APPOINTED, SUSPENDED): "suspended", (SUSPENDED, APPOINTED): "resumed", (APPOINTED, ENDED): "ended",
         (SUSPENDED, ENDED): "ended"}
STATE_FIELDS = ("to", "reason_kind")
HISTORY_NOT_SHOWN = None          # a seat's history is the owner's to read (and a holder's own fill's facts)
NO_PERSON_HOLDS = "No person holds seat '{seat_id}' now, so its fill has no state to change. Nothing was written."
NOT_YOURS = "No entity '{vsb_id}' is recorded."
LEFT = "You left this seat: it is kept as the seat's history, ended by the person."

#  the closed sets of keys an answer carries (no score, rank, rating, performance or pay field on a seat; no tax,
#  pension, national insurance, gross, net or statutory field on a run)
SEAT_KEYS = ("seat_id", "title", "mandate", "source", "fill", "past")
FILL_KEYS = {"platform_resource": ("kind", "said"), "none": ("kind", "said"),
             "person": ("kind", "label", "account_id", "entered_by", "entered_at", "verified", "said", "state",
                        "history")}
PAST_KEYS = ("label", "account_id", "entered_by", "entered_at", "state", "history")
FACT_KEYS = ("fact", "on", "by", "reason_kind")
SEATS_ANSWER_KEYS = ("vsb_id", "seats", "vacant", "basis", "boundary")
LINE_KEYS = ("seat_id", "title", "label", "amount_wst")
RUN_KEYS = ("run_id", "vsb_id", "lines", "total_wst", "currency", "status", "cca_id", "composed_by", "composed_at",
            "postings", "released_at", "note", "real_money_moved")
RUNS_ANSWER_KEYS = ("vsb_id", "runs", "payable_seats", "said", "approver")
FILL_FIELDS = ("kind", "label", "account_id")
#  review 1 - a full stop only ends a word ("J. Smith"), so no address or domain ("a.b.example.com") rides in a label
#  review 2 - a letter is a letter of any script (unicodedata's L categories, with the marks that follow one): the
#  ASCII-only pattern refused every name written in Arabic, Cyrillic, Greek, Devanagari or Chinese script, every accented
#  name (José, Zoë, Nguyễn) and O'Neill typed with a curly apostrophe. Digits of every script (Nd), symbols (@, ＠) and
#  invisible characters stay refused.
_LABEL_MAX = 80
_LABEL_JOINERS = (" ", "-", "'", "\u2019")
_ZW_JOINERS = ("\u200c", "\u200d")             # Persian and Indic scripts join or part letters with these


def _is_letter(ch: str) -> bool:
    return unicodedata.category(ch)[0] in ("L", "M")


def _label_ok(label: str) -> bool:
    """A display label: a letter first, then letters (any script, with their marks), spaces, hyphens, apostrophes,
    a zero-width joiner between two letters, and full stops that end a word; at most 80."""
    if not label or len(label) > _LABEL_MAX or unicodedata.category(label[0])[0] != "L":
        return False
    for i, ch in enumerate(label):
        nxt = label[i + 1] if i + 1 < len(label) else ""
        if _is_letter(ch) or ch in _LABEL_JOINERS:
            continue
        if ch in _ZW_JOINERS and _is_letter(label[i - 1]) and nxt and _is_letter(nxt):
            continue
        if ch == "." and _is_letter(label[i - 1]) and not (nxt and _is_letter(nxt)):
            continue
        return False
    return True
#  review 1 - an account id is the shape every account is given (str(uuid.uuid4()), agentic_core/auth), and no other:
#  a looser shape took a phone number, an NI number, a date or an address without its @ as an "account id"
_ACCOUNT_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")
_SEAT_ID = re.compile(r"[a-z][a-z0-9_]{0,47}")
_RUN_ID = re.compile(r"run-[0-9a-f]{12}")
_MAX_LINE_WST = 1_000_000_000.0
#  review 2 - a claim older than this is a release that stopped (a crash, a killed worker) between its claim and its
#  record: a release asked again then finishes it, posting nothing its books already hold
_CLAIM_STALE_S = 120.0


def _seats_path():
    from agentic_core.config import data_path
    return data_path("people", "seats.json")


def _runs_path():
    from agentic_core.config import data_path
    return data_path("people", "pay_runs.json")


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _signed_in() -> bool:
    from agentic_core.auth.core import auth_enabled
    return auth_enabled()


def _entity(vsb_id: str, user, members_read: bool = False) -> Dict[str, Any]:
    """The entity this caller may reach, or 404 in the words an id naming no entity gets (another person's included,
    test_w868's rule); then, with sign-in on, the hold: a review account is answered, every other account 423.
    W2202 - members_read: a member of the entity who is not its owner (an account holding an appointed fill,
    agentic_core/org/membership.py) reaches it too, for the seats' read only."""
    from agentic_core.api.vsb import entity_for_caller
    u = user if isinstance(user, dict) else None
    vsb = entity_for_caller(str(vsb_id)[:120], u)
    if not isinstance(vsb, dict) and members_read and u is not None:
        vsb = _as_member(str(vsb_id)[:120], u)
    if not isinstance(vsb, dict):
        raise HTTPException(status_code=404, detail=NOT_YOURS.format(vsb_id=str(vsb_id)[:80]))
    gate_h26(u)
    return vsb


def gate_h26(user) -> None:
    """H26: with sign-in on, a review account is answered and every other account 423 (the hold's sentence). W2203's
    organisation view asks it too, after its own membership check."""
    from agentic_core import holds
    u = user if isinstance(user, dict) else None
    if _signed_in() and not holds.is_open("H26", u):
        raise HTTPException(status_code=423, detail=HELD)


def _as_member(vsb_id: str, u: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """W2202 - the entity record, when this signed-in caller is one of its members now; else None."""
    from agentic_core.config import StoreUnavailable
    from agentic_core.org import membership
    try:
        if not membership.is_member(u, vsb_id):
            return None
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was written.")
    return membership.entity_record(vsb_id)


def _owner_only(vsb: Dict[str, Any], u) -> None:
    """W2202 - a seat or a membership changes only by the entity's owner: with sign-in on, any other caller who reached
    this far is answered as for an id that names no entity (404, the same words; never a 403 telling them it exists)."""
    #  W2703 - the owner is the account the entity is bound to (owner_ids.is_owner: its id, never the name); an
    #  administrator who is not the owner is answered as for no entity here too (the reads keep their rule)
    from agentic_core.auth import owner_ids as _oi2703
    if _signed_in() and not (isinstance(u, dict) and _oi2703.is_owner(u, vsb)):
        raise HTTPException(status_code=404, detail=NOT_YOURS.format(vsb_id=str(vsb.get("vsb_id"))[:80]))


def _viewer(vsb: Dict[str, Any], u) -> Dict[str, Any]:
    """Who is reading: the owner (sign-in off is the owner) and the caller's account id, for whose facts are shown."""
    from agentic_core.auth import owner_ids as _oi2703      # W2703 - the owner by account id
    owner = (not _signed_in()) or (isinstance(u, dict) and _oi2703.is_owner(u, vsb))
    return {"owner": owner, "account_id": (u or {}).get("user_id") if isinstance(u, dict) else None}


def _read(path) -> Dict[str, Any]:
    """A store read whole, or 503 with nothing written (an unreadable store is never read as empty)."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        return read_json_strict(path, dict, expect=dict)
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was written.")


def _write(path, data: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    try:
        atomic_write_json(path, data)
    except Exception as e:                              # noqa: BLE001 - said, never silent
        raise HTTPException(status_code=503, detail=(
            f"{path.name} could not be written ({type(e).__name__}); nothing was changed."))


def roster_seats(vsb: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The seats this entity's own rosters hold, read now: (seat_id, title, mandate, source, default kind)."""
    from agentic_core.api import board as _board
    from agentic_core.api import swarm as _swarm
    out: List[Dict[str, Any]] = []
    b = vsb.get("board") if isinstance(vsb.get("board"), dict) else {}
    chief = b.get("chief") if isinstance(b.get("chief"), dict) else None
    if chief and chief.get("title"):
        standing = next((d for d in _board._BOARD if d.get("id") == "chief"), {})
        #  the title's head, as the roster has it ("Chief of the Board"); the rest of the stored title describes the
        #  founder's charter and names the founder, which a seat's title does not repeat
        out.append({"seat_id": "chief", "title": str(chief["title"]).split(" — ")[0].strip(),
                    "mandate": str(standing.get("mandate") or ""),
                    "source": "board", "default": "platform_resource"})
    for d in b.get("directors") or []:
        if isinstance(d, dict) and d.get("id") and d.get("title"):
            out.append({"seat_id": str(d["id"]), "title": str(d["title"]), "mandate": str(d.get("mandate") or ""),
                        "source": "board", "default": "platform_resource"})
    for x in b.get("executive_board") or []:
        if isinstance(x, dict) and x.get("id") and x.get("division"):
            out.append({"seat_id": str(x["id"]), "title": f"{x['division']} division",
                        "mandate": str(x.get("mandate") or ""), "source": "executive_board", "default": "none"})
    for key in ["CEO"] + [k for k in _swarm._DEFAULT_CSUITE if k != "CEO"]:
        a = _swarm._AGENTS.get(key)
        if isinstance(a, dict) and a.get("role"):
            out.append({"seat_id": f"cascade_{key.lower()}", "title": str(a["role"]),
                        "mandate": str(a.get("expertise") or ""), "source": "cascade", "default": "platform_resource"})
    return out


def state_of(stored: Any) -> Optional[str]:
    """W2202 - a stored fill's state: a person's fill kept before W2202 carries none and is read as appointed; a record
    that is not a person's fill has none."""
    if not isinstance(stored, dict) or stored.get("kind") != "person":
        return None
    s = stored.get("state")
    return s if s in STATES else APPOINTED


def _facts(stored: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [{k: f.get(k) for k in FACT_KEYS} for f in (stored.get("history") or []) if isinstance(f, dict)]


def _fact(fact: str, by: str, reason_kind: Optional[str] = None) -> Dict[str, Any]:
    return {"fact": fact, "on": _now(), "by": by, "reason_kind": reason_kind}


def _past_of(stored: Any) -> List[Dict[str, Any]]:
    """The seat's ended fills, oldest first: those kept on the record, then the record itself once it is ended."""
    if not isinstance(stored, dict):
        return []
    past = [p for p in (stored.get("past") or []) if isinstance(p, dict)]
    if state_of(stored) == ENDED:
        past = past + [stored]
    return [{"label": p.get("label"), "account_id": p.get("account_id"), "entered_by": p.get("entered_by"),
             "entered_at": p.get("entered_at"), "state": ENDED, "history": _facts(p)} for p in past]


def _fill(seat: Dict[str, Any], stored: Optional[Dict[str, Any]], viewer: Optional[Dict[str, Any]] = None
          ) -> Dict[str, Any]:
    if state_of(stored) in (APPOINTED, SUSPENDED):
        v = viewer or {"owner": True, "account_id": None}
        mine = bool(v.get("account_id")) and stored.get("account_id") == v.get("account_id")
        see = bool(v.get("owner")) or mine        # review 1 - another person's fill: its label and state only
        return {"kind": "person", "label": stored.get("label"),
                "account_id": stored.get("account_id") if see else None,
                "entered_by": stored.get("entered_by") if see else None,
                "entered_at": stored.get("entered_at") if see else None, "verified": False,
                "said": NOT_VERIFIED, "state": state_of(stored),
                "history": _facts(stored) if see else HISTORY_NOT_SHOWN}
    if seat["default"] == "platform_resource":
        return {"kind": "platform_resource", "said": PLATFORM_RESOURCE.format(title=seat["title"])}
    return {"kind": "none", "said": VACANT}


def _seat_answer(seat: Dict[str, Any], stored: Optional[Dict[str, Any]],
                 viewer: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    v = viewer or {"owner": True, "account_id": None}
    return {"seat_id": seat["seat_id"], "title": seat["title"], "mandate": seat["mandate"], "source": seat["source"],
            "fill": _fill(seat, stored, v), "past": _past_of(stored) if v.get("owner") else HISTORY_NOT_SHOWN}


def seats_now(vsb_id: str, vsb: Dict[str, Any], viewer: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    fills = _read(_seats_path()).get(vsb_id) or {}
    return [_seat_answer(s, fills.get(s["seat_id"]), viewer) for s in roster_seats(vsb)]


def _seats_answer(vsb_id: str, seats: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {"vsb_id": vsb_id, "seats": seats, "vacant": sum(1 for s in seats if s["fill"]["kind"] == "none"),
            "basis": SEATS_BASIS, "boundary": BOUNDARY}


@router.get("/{vsb_id}/seats")
async def entity_seats(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """Every seat this entity's rosters hold, and what fills it (a platform resource, a person, or vacant)."""
    u = user if isinstance(user, dict) else None
    vsb = _entity(vsb_id, u, members_read=True)        # W2202 - a member reads the seats too
    return _seats_answer(vsb_id, seats_now(vsb_id, vsb, _viewer(vsb, u)))


def _fill_body(body: Any, caller: str = "route") -> Dict[str, Any]:
    """The allow-list: kind, label, account_id, and nothing else, each of its shape; refused 422 by the field.
    BM-11 (W3112, G38): with the caller migration/, a pay, performance or credential field is refused by its own rule
    first (migration_field_refusal), whatever the allow-list would say."""
    if not isinstance(body, dict):
        raise HTTPException(status_code=422, detail="The body must be an object of kind, label and account_id.")
    why = migration_field_refusal(body, caller)
    if why:
        raise HTTPException(status_code=422, detail=why)
    for k in body:
        if k not in FILL_FIELDS:
            raise HTTPException(status_code=422, detail=(
                f"Field '{str(k)[:40]}' is not kept: a seat holds a display label and an account id only, and "
                f"nothing else about a person."))
    kind = body.get("kind")
    if kind not in ("person", "none"):
        raise HTTPException(status_code=422, detail=(
            "Field 'kind' must be 'person' or 'none': a platform resource fills a seat only as its roster says."))
    if kind == "none":
        if body.get("label") not in (None, "") or body.get("account_id") not in (None, ""):
            raise HTTPException(status_code=422, detail="Field 'label' is not taken when a fill is cleared.")
        return {"kind": "none"}
    label = body.get("label")
    if isinstance(label, str):
        label = unicodedata.normalize("NFC", label).strip()
    if not isinstance(label, str) or not _label_ok(label):
        raise HTTPException(status_code=422, detail=(
            "Field 'label' must be a display label of letters (of any script), spaces, hyphens, apostrophes and "
            "full stops that end a word (at most 80): no contact detail, date or reference number is kept."))
    acct = body.get("account_id")
    if acct in (None, ""):
        acct = None
    elif not isinstance(acct, str) or not _ACCOUNT_ID.fullmatch(acct):
        raise HTTPException(status_code=422, detail=(
            "Field 'account_id' must be an account id as the platform gives one (a lower-case UUID), or left out: "
            "no contact detail, date or reference number is kept."))
    return {"kind": "person", "label": " ".join(label.split()), "account_id": acct}


@router.put("/{vsb_id}/seats/{seat_id}/fill")
async def fill_seat(vsb_id: str, seat_id: str, body: Any = Body(None),
                    user: dict | None = Depends(get_current_user)):
    """Put a person in a seat (sign-in on, the entity's owner), or end a person's fill (kind none): W2202 - an ended
    fill, and one another person replaces, is kept as the seat's history, never removed."""
    from agentic_core.auth.core import REVIEWER_REFUSAL, _REVIEWER_REFUSED_AT, is_reviewer, request_owner_id, review_mark
    from agentic_core.config import store_lock
    u = user if isinstance(user, dict) else None
    vsb = _entity(vsb_id, u)
    _owner_only(vsb, u)
    seats = {s["seat_id"]: s for s in roster_seats(vsb)}
    if not _SEAT_ID.fullmatch(str(seat_id)) or seat_id not in seats:
        raise HTTPException(status_code=404, detail=f"Entity '{vsb_id}' has no seat '{str(seat_id)[:48]}'.")
    want = _fill_body(body)
    if want["kind"] == "person" and not _signed_in():
        raise HTTPException(status_code=409, detail=PERSON_REFUSED_SIGNED_OUT)
    path = _seats_path()
    with store_lock(path):
        data = _read(path)
        fills = data.setdefault(vsb_id, {})
        held = fills.get(seat_id)
        if state_of(held) in (APPOINTED, SUSPENDED) and is_reviewer(u):
            #  review 1 - ending or replacing a person's fill changes its state, which is never a reviewer's act (the
            #  state route's own floor sentence, REVIEWER_REFUSED); a reviewer still fills an empty seat of its entity
            raise HTTPException(status_code=403, detail=REVIEWER_REFUSAL.format(
                what=_REVIEWER_REFUSED_AT[("PUT", "/api/v1/people/{vsb_id}/seats/{seat_id}/fill/state")]))
        if state_of(held) in (APPOINTED, SUSPENDED):           # the fill there ends, and is kept
            held["state"] = ENDED
            held.setdefault("history", []).append(_fact("ended", "owner", "by the owner"))
        if want["kind"] == "person":
            past = [p for p in ((held or {}).get("past") or []) if isinstance(p, dict)] if isinstance(held, dict) else []
            if state_of(held) == ENDED:
                past.append({k: v for k, v in held.items() if k != "past"})
            fills[seat_id] = review_mark({
                "kind": "person", "label": want["label"], "account_id": want["account_id"],
                "entered_by": request_owner_id(u, "single-user-mode"), "entered_at": _now(),
                "owner_id": vsb.get("owner_id"), "verified": False, "state": APPOINTED,
                "history": [_fact("appointed", "owner")], "past": past})
        if not fills:
            data.pop(vsb_id, None)
        _write(path, data)
    return _seat_answer(seats[seat_id], (data.get(vsb_id) or {}).get(seat_id), _viewer(vsb, u))


def _state_body(body: Any) -> Dict[str, str]:
    """W2202 - {to, reason_kind} and nothing else, each from its closed list; refused 422 by the field."""
    if not isinstance(body, dict):
        raise HTTPException(status_code=422, detail="The body must be an object of to and reason_kind.")
    for k in body:
        if k not in STATE_FIELDS:
            raise HTTPException(status_code=422, detail=(
                f"Field '{str(k)[:40]}' is not taken: a fill's state changes with to and reason_kind only."))
    if body.get("to") not in STATES:
        raise HTTPException(status_code=422, detail=f"Field 'to' must be one of {', '.join(STATES)}.")
    if body.get("reason_kind") not in REASON_KINDS:
        raise HTTPException(status_code=422, detail=(
            f"Field 'reason_kind' must be one of: {'; '.join(REASON_KINDS)}."))
    return {"to": body["to"], "reason_kind": body["reason_kind"]}


def _move(vsb_id: str, seat_id: str, to: str, by: str, reason_kind: str, holder: Optional[str] = None
          ) -> Dict[str, Any]:
    """One state change of the fill in this seat, under the store's lock: the fact written, the record kept. With
    holder, only that account's own fill moves (the leave); else 409 when no person holds it or the move is not one."""
    from agentic_core.config import store_lock
    path = _seats_path()
    with store_lock(path):
        data = _read(path)
        held = (data.get(vsb_id) or {}).get(seat_id)
        now = state_of(held)
        if holder is not None and (now not in (APPOINTED, SUSPENDED) or held.get("account_id") != holder):
            raise HTTPException(status_code=404, detail=NOT_YOURS.format(vsb_id=str(vsb_id)[:80]))
        if now not in (APPOINTED, SUSPENDED):
            raise HTTPException(status_code=409, detail=NO_PERSON_HOLDS.format(seat_id=seat_id))
        fact = MOVES.get((now, to))
        if fact is None:
            raise HTTPException(status_code=409, detail=(
                f"The fill in seat '{seat_id}' is {now}, and cannot be moved to {to}. Nothing was written."))
        held["state"] = to
        held.setdefault("history", []).append(_fact(fact, by, reason_kind))
        _write(path, data)
        return held


@router.put("/{vsb_id}/seats/{seat_id}/fill/state")
async def fill_state(vsb_id: str, seat_id: str, body: Any = Body(None), user: dict | None = Depends(get_current_user)):
    """W2202 - the entity's owner suspends, resumes or ends a person's fill, with the reason's kind; the fact is dated
    and kept, and nothing is removed. A reviewer's account is refused this (REVIEWER_REFUSED)."""
    u = user if isinstance(user, dict) else None
    vsb = _entity(vsb_id, u)
    _owner_only(vsb, u)
    seats = {s["seat_id"]: s for s in roster_seats(vsb)}
    if not _SEAT_ID.fullmatch(str(seat_id)) or seat_id not in seats:
        raise HTTPException(status_code=404, detail=f"Entity '{vsb_id}' has no seat '{str(seat_id)[:48]}'.")
    want = _state_body(body)
    held = _move(vsb_id, seat_id, want["to"], "owner", want["reason_kind"])
    return _seat_answer(seats[seat_id], held, _viewer(vsb, u))


@router.post("/{vsb_id}/seats/{seat_id}/leave")
async def leave_seat(vsb_id: str, seat_id: str, user: dict | None = Depends(get_current_user)):
    """W2202 - the holder of an appointed or suspended fill leaves it by their own act: the fill ends ("by the
    person"), kept as the seat's history. Anyone else, an ended holder replaying the call included, is answered as for
    an id that names no entity (404); then the hold (H26)."""
    from agentic_core.org import membership
    u = user if isinstance(user, dict) else None
    me = (u or {}).get("user_id") if _signed_in() and isinstance(u, dict) else None
    vsb = membership.entity_record(str(vsb_id)[:120]) if me else None
    seats = {s["seat_id"]: s for s in roster_seats(vsb)} if isinstance(vsb, dict) else {}
    held = (_read(_seats_path()).get(str(vsb_id)) or {}).get(str(seat_id)) if seats else None
    if (not me or str(seat_id) not in seats or state_of(held) not in (APPOINTED, SUSPENDED)
            or held.get("account_id") != me):
        raise HTTPException(status_code=404, detail=NOT_YOURS.format(vsb_id=str(vsb_id)[:80]))
    gate_h26(u)
    moved = _move(str(vsb_id), str(seat_id), ENDED, "holder", "by the person", holder=me)
    return {"seat": _seat_answer(seats[str(seat_id)], moved, {"owner": False, "account_id": me}), "said": LEFT}


def _registered(vsb_id: str) -> bool:
    from agentic_core.config import StoreUnavailable
    from agentic_core.economy.living_vsbs import is_registered
    try:
        return is_registered(vsb_id)
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Whether this entity is registered is not known.")


def _reserve(vsb_id: str) -> float:
    from agentic_core.economy.ledger import LedgerUnavailable, VirtualLedger
    try:
        return round(float(VirtualLedger(vsb_id).chart_balances().get("reserve_fund", 0.0)), 2)
    except LedgerUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{vsb_id}'s ledger could not be read whole ({e}); nothing moved.")


def _run_answer(run: Dict[str, Any]) -> Dict[str, Any]:
    return {k: run.get(k) for k in RUN_KEYS if k != "real_money_moved"} | {"real_money_moved": False}


def _said() -> List[str]:
    return [PAYS_NOBODY, NOTHING_COMPUTED, REAL_PAYROLL]


@router.get("/{vsb_id}/pay-runs")
async def pay_runs(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """The entity's pay runs, newest first, and the seats a person holds (the only seats a run can pay)."""
    u = user if isinstance(user, dict) else None
    vsb = _entity(vsb_id, u)
    runs = [r for r in (_read(_runs_path()).get(vsb_id) or {}).values() if isinstance(r, dict)]
    runs.sort(key=lambda r: str(r.get("composed_at") or ""), reverse=True)
    #  W2202 - a suspended or ended seat is paid in no run: only a fill in state appointed is payable
    payable = [s for s in seats_now(vsb_id, vsb) if s["fill"]["kind"] == "person" and s["fill"]["state"] == APPOINTED]
    return {"vsb_id": vsb_id, "runs": [_run_answer(r) for r in runs], "payable_seats": payable, "said": _said(),
            "approver": None if _signed_in() else APPROVER_SIGNED_OUT}


def _lines(body: Any, seats: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not isinstance(body, dict) or set(body) != {"lines"} or not isinstance(body.get("lines"), list):
        raise HTTPException(status_code=422, detail=(
            "The body must be {lines: [{seat_id, amount_wst}]} and nothing else: no tax, pension or other figure "
            "is taken."))
    if not body["lines"]:
        raise HTTPException(status_code=422, detail="A pay run needs at least one line.")
    out, seen = [], set()
    for ln in body["lines"]:
        if not isinstance(ln, dict) or set(ln) != {"seat_id", "amount_wst"}:
            raise HTTPException(status_code=422, detail="Each line is {seat_id, amount_wst} and nothing else.")
        sid, amt = ln["seat_id"], ln["amount_wst"]
        if not isinstance(sid, str) or sid not in seats:
            raise HTTPException(status_code=404, detail=f"This entity has no seat '{str(sid)[:48]}'.")
        if sid in seen:
            raise HTTPException(status_code=422, detail=f"Seat '{sid}' has more than one line: one line for each seat.")
        seen.add(sid)
        fill = seats[sid]["fill"]
        if fill["kind"] == "person" and fill.get("state") != APPOINTED:      # W2202 - suspended: paid in no run
            raise HTTPException(status_code=409, detail=(
                f"Seat '{sid}' is held by a person whose fill is {fill.get('state')}, so it is paid in no run: only an "
                f"appointed fill is paid. Nothing was composed."))
        if fill["kind"] != "person":
            raise HTTPException(status_code=409, detail=(
                f"Seat '{sid}' is not held by a person ({'a platform resource' if fill['kind'] == 'platform_resource' else 'vacant'}), "
                f"so it is paid in no run: a pay run has one line for each seat a person holds. Nothing was composed."))
        #  review 1 - an integer too large for a float is refused here, never a 500 (OverflowError)
        if isinstance(amt, bool) or not isinstance(amt, (int, float)) or (isinstance(amt, int) and abs(amt) > _MAX_LINE_WST) \
                or not math.isfinite(float(amt)) \
                or round(float(amt), 2) < 0.01 or float(amt) > _MAX_LINE_WST or round(float(amt), 2) != float(amt):
            raise HTTPException(status_code=422, detail=(
                f"Seat '{sid}': amount_wst must be a positive figure of at most two decimal places, entered by the "
                f"person composing the run."))
        out.append({"seat_id": sid, "title": seats[sid]["title"], "label": fill["label"],
                    "amount_wst": round(float(amt), 2)})
    return out


def _new_run(vsb_id: str, lines: List[Dict[str, Any]], total: float, who: str, cca_id: str, owner) -> Dict[str, Any]:
    from agentic_core.auth.core import review_mark
    return review_mark({"run_id": f"run-{uuid.uuid4().hex[:12]}", "vsb_id": vsb_id, "lines": lines,
                        "total_wst": total, "currency": "WST", "status": "held", "cca_id": cca_id,
                        "composed_by": who, "composed_at": _now(), "postings": [], "released_at": None,
                        "note": "", "owner_id": owner})


@router.post("/{vsb_id}/pay-runs")
async def compose_pay_run(vsb_id: str, body: Any = Body(None), user: dict | None = Depends(get_current_user)):
    """Compose a virtual pay run: refused when the reserve cannot cover it; held at Change Control; posts nothing."""
    from agentic_core.api import change_control as _cca
    from agentic_core.auth.core import request_owner_id
    from agentic_core.config import store_lock
    from agentic_core.economy import governance as _gov
    u = user if isinstance(user, dict) else None
    vsb = _entity(vsb_id, u)
    _owner_only(vsb, u)              # W2703 - a pay run is composed by the entity's owner only, as a seat is changed
    from agentic_core.api.vsb import refuse_restricted as _rr3111
    _rr3111(vsb, "pay run")          # BM-10 (W3111, G38) - a restricted customer business pays nobody
    seats = {s["seat_id"]: s for s in seats_now(vsb_id, vsb)}
    lines = _lines(body, seats)
    if not _registered(vsb_id):
        raise HTTPException(status_code=409, detail=(
            f"Entity '{vsb_id}' is not a registered living entity, so it may not run a pay run. Nothing was composed."))
    total = round(sum(x["amount_wst"] for x in lines), 2)
    reserve = _reserve(vsb_id)
    if reserve + 0.005 < total:
        raise HTTPException(status_code=409, detail=(
            f"The reserve fund holds {reserve} WST and this pay run totals {total} WST, so it cannot cover it. "
            f"Nothing was composed and the books are unchanged."))
    who = request_owner_id(u, "single-user-mode")
    run = _new_run(vsb_id, lines, total, who, "", vsb.get("owner_id"))
    rid = run["run_id"]
    held, consumed = _gov._materiality_gate(vsb_id, total, source=_gov.PAY_RUN_SOURCE_PREFIX + rid, counterparty=rid)
    if consumed:                                         # a fresh run id has no approval: never spent on compose
        _gov._restore_consumed_approval(consumed, vsb_id=vsb_id, reason="a pay run is never posted on compose")
        raise HTTPException(status_code=503, detail="The governed path released a run that was just composed; nothing posted.")
    cca_id = (held or {}).get("cca_id")
    if not cca_id:
        raise HTTPException(status_code=503, detail=(
            "The governed path could not file a hold for this pay run, and a run is never kept without one. "
            "Nothing was composed."))
    asked = {"run_id": rid, "lines": [{"seat_id": x["seat_id"], "amount_wst": x["amount_wst"]} for x in lines],
             "total_wst": total, "composed_by": who, "composed_at": run["composed_at"]}

    def _note(fresh: dict) -> None:
        if fresh.get("status") == "submitted":
            fresh["pay_run_request"] = asked
    try:
        _cca._update_change(cca_id, _note)
    except Exception:                                     # noqa: BLE001 - the hold's own description names the run
        pass
    run["cca_id"] = cca_id
    run["note"] = (f"Held at Change Control ({cca_id}) for a person's explicit decision, whatever its size. Nothing "
                   f"was posted; once approved, ask for its release.")
    path = _runs_path()
    with store_lock(path):
        data = _read(path)
        data.setdefault(vsb_id, {})[rid] = run
        _write(path, data)
    return _run_answer(run)


def _set_run(vsb_id: str, rid: str, change) -> Dict[str, Any]:
    from agentic_core.config import store_lock
    path = _runs_path()
    with store_lock(path):
        data = _read(path)
        run = (data.get(vsb_id) or {}).get(rid)
        if not isinstance(run, dict):
            raise HTTPException(status_code=404, detail=f"No pay run '{rid}' is recorded for this entity.")
        change(run)
        _write(path, data)
        return run


class _Cover(Exception):
    pass


def _posted_already(data: Dict[str, Any], run_id: str) -> List[str]:
    """The postings the books already hold for this run (its memo names it; source pay_run)."""
    head = POSTING_MEMO.split("{seat_id}")[0].format(run_id=run_id)
    return [p.get("posting_id") for p in (data.get("postings") or [])
            if isinstance(p, dict) and p.get("source") == "pay_run" and str(p.get("memo") or "").startswith(head)]


def _post_lines(vsb_id: str, run: Dict[str, Any]) -> List[str]:
    """Exactly the run's lines, Dr pay_run / Cr reserve_fund, under the ledger's lock, cover checked again there; a
    reserve that fell below the total posts nothing (the books are saved only when every line is in).
    Review 2 - once only, under the same lock: books that already hold this run's postings (a release that posted and
    then stopped before its record was marked) are answered with those postings, and nothing is posted again."""
    from agentic_core.economy.ledger import VirtualLedger
    led = VirtualLedger(vsb_id)
    ids = []
    with led._locked():
        done = _posted_already(led._data, run["run_id"])
        if done:
            return done
        have = round(float((led._data.get("accounts") or {}).get("reserve_fund", 0.0)), 2)
        if have + 0.005 < float(run["total_wst"]):
            raise _Cover(have)
        for ln in run["lines"]:
            p = led.post("pay_run", "reserve_fund", ln["amount_wst"], save=False, source="pay_run",
                         memo=POSTING_MEMO.format(run_id=run["run_id"], seat_id=ln["seat_id"]))
            ids.append(p["posting_id"])
    return ids


@router.post("/{vsb_id}/pay-runs/{run_id}/release")
async def release_pay_run(vsb_id: str, run_id: str, user: dict | None = Depends(get_current_user)):
    """Release a held run once a person approved it at Change Control: posts exactly its lines, once."""
    from agentic_core.economy import governance as _gov
    from agentic_core.economy.ledger import LedgerUnavailable, LedgerWriteRefused
    u = user if isinstance(user, dict) else None
    vsb = _entity(vsb_id, u)
    _owner_only(vsb, u)              # W2703 - a pay run is released by the entity's owner only, as a seat is changed
    from agentic_core.api.vsb import refuse_restricted as _rr3111
    _rr3111(vsb, "pay run")          # BM-10 (W3111, G38) - a restricted customer business pays nobody
    rid = str(run_id)
    if not _RUN_ID.fullmatch(rid):
        raise HTTPException(status_code=404, detail=f"No pay run '{rid[:40]}' is recorded for this entity.")
    #  review 1 - the run's status is read, the gate asked and the run claimed under ONE hold of the pay runs store's
    #  lock. A release that read "held" before another claimed it used to ask the gate as well: the approval was
    #  spent already, so the gate filed a fresh hold for a run being paid (a decision asked of the Owner for nothing)
    #  and the caller was told "still held". Now the second release waits, reads "releasing" or "released" and is
    #  refused with nothing filed and nothing posted.
    from agentic_core.config import store_lock
    path = _runs_path()
    with store_lock(path):
        data = _read(path)
        run = (data.get(vsb_id) or {}).get(rid)
        if not isinstance(run, dict):
            raise HTTPException(status_code=404, detail=f"No pay run '{rid}' is recorded for this entity.")
        total = float(run["total_wst"])
        claim = run.get("claim") if isinstance(run.get("claim"), dict) else None
        #  review 2 - a release that stopped between its claim and its record (a crash, a killed worker, a record that
        #  could not be marked) left the run "releasing" for ever, its approval spent: once the claim is stale, a
        #  release asked again resumes it with the approval it spent (posting once: _post_lines reads the books first)
        resume = (run.get("status") == "releasing" and claim is not None and claim.get("cca_id")
                  and time.time() - float(claim.get("at") or 0) > _CLAIM_STALE_S)
        if run.get("status") != "held" and not resume:
            raise HTTPException(status_code=409, detail=(
                f"Pay run '{rid}' is {run.get('status')}, not held: nothing was posted. A run posts once, and a "
                f"rejected run never." + (" A release that stopped part way is finished by a release asked again "
                                         "once two minutes have passed." if run.get("status") == "releasing" else "")))
        if not resume:                     # W2202 - a line whose seat is no longer appointed now is paid by no release
            now_seats = {s["seat_id"]: s["fill"] for s in seats_now(vsb_id, vsb)}

            def _not_paid(ln):
                #  review 1 - the fill the line was composed for: appointed now, its label the line's, and entered no
                #  later than the run (a seat ended and given to another person since is paid by no release of it)
                f = now_seats.get(ln.get("seat_id")) or {}
                return (f.get("state") != APPOINTED or f.get("label") != ln.get("label")
                        or str(f.get("entered_at") or "") > str(run.get("composed_at") or ""))
            off = [ln["seat_id"] for ln in run.get("lines") or [] if _not_paid(ln)]
            if off:
                raise HTTPException(status_code=409, detail=(
                    f"Pay run '{rid}' has a line for a seat no longer held, appointed, by the person it was composed "
                    f"for ({', '.join(off)}): a suspended or ended seat is paid in no run, so nothing was posted and "
                    f"the run stays held."))
        if resume:
            held, consumed = None, {k: claim.get(k) for k in ("cca_id", "consume_id", "gate")}
        else:
            held, consumed = _gov._materiality_gate(vsb_id, total, source=_gov.PAY_RUN_SOURCE_PREFIX + rid,
                                                    counterparty=rid)
        if held is not None:
            rejected = held.get("status") == "rejected_by_change_control"
            run["note"] = ("Change Control rejected this pay run: nothing was posted, and it never will be." if rejected
                           else f"Still held at Change Control ({held.get('cca_id')}): nothing was posted. It is "
                                f"released only after a person's explicit decision approves it.")
            if rejected:
                run["status"] = "rejected"
            _write(path, data)
            return _run_answer(run)
        if not consumed or not consumed.get("cca_id"):
            raise HTTPException(status_code=503, detail=(
                "The governed path returned neither a hold nor an approval for this pay run, so nothing was posted."))

        def _give_back(reason: str) -> str:
            r = _gov._restore_consumed_approval(consumed, vsb_id=vsb_id, reason=reason)
            return (f"the approval {consumed['cca_id']} was given back" if r == "restored" else
                    f"the approval {consumed['cca_id']} was not given back ({r})")

        #  the run's claim (the W465 pattern): released once
        run["status"] = "releasing"
        run["note"] = f"Being released against {consumed['cca_id']}."
        run["claim"] = {"cca_id": consumed.get("cca_id"), "consume_id": consumed.get("consume_id"),
                        "gate": consumed.get("gate") if isinstance(consumed.get("gate"), dict) else None,
                        "at": time.time()}
        try:
            _write(path, data)
        except HTTPException:
            _give_back("the pay runs store could not be written")
            raise

    def _unclaim(note: str):
        def _f(r: dict) -> None:
            if r.get("status") == "releasing":
                r["status"], r["note"] = "held", note
                r.pop("claim", None)
        try:
            _set_run(vsb_id, rid, _f)
        except HTTPException:
            pass

    try:
        ids = _post_lines(vsb_id, run)
    except _Cover as c:
        note = (f"The reserve fund holds {c.args[0]} WST, which no longer covers this run's {total} WST: nothing was "
                f"posted; " + _give_back("the reserve no longer covers the run") + ".")
        _unclaim(note)
        raise HTTPException(status_code=409, detail=note)
    except (LedgerUnavailable, LedgerWriteRefused, ValueError, OSError) as e:     # review 2 - a refused save too
        note = f"The ledger could not be written ({type(e).__name__}): nothing was posted; " + _give_back("the ledger refused") + "."
        _unclaim(note)
        raise HTTPException(status_code=503, detail=note)
    _gov._mark_action_ran(consumed, vsb_id, "pay run posted")

    def _done(r: dict) -> None:
        r["status"], r["postings"], r["released_at"] = "released", ids, _now()
        r.pop("claim", None)
        r["note"] = (f"Released against Change Control record {consumed['cca_id']}: {len(ids)} postings, Dr pay_run / "
                     f"Cr reserve_fund, each labelled virtual. It pays nobody.")
    try:
        return _run_answer(_set_run(vsb_id, rid, _done))
    except HTTPException as e:
        raise HTTPException(status_code=503, detail=(
            f"The run's {len(ids)} postings were made ({', '.join(ids)}), and its record could not be marked "
            f"released ({e.detail}); it stays claimed, so no release posts it again, and a release asked again once "
            f"two minutes have passed marks it released with those postings."))


# ══ BM-11 (W3112, merged round G38; P16.14) - PEOPLE IMPORTED BY A MIGRATION, AND NO PAY INTO WST ═══════════════════
#  An established business's people arrive through this writer only (migration/assimilate.py calls it, caller
#  "migration"): a display label and the role AS STATED by the source, under the entity's customer business, keyed by
#  the crosswalk's Workstation id (an upsert: a rerun writes the same record). An imported person holds no account, so
#  they are no member (agentic_core/org/membership.py reads appointed fills of accounts only) until a person appoints an
#  account to a seat. REFUSED BY FIELD (migration_field_refusal), naming the field and never its value:
#    * a PAY field (salary, pay, rate, wage and their spellings): pay history arrives only as GBP finance records
#      (BM-12, migration/finance.py), never as a virtual WST pay run - and nothing under agentic_core/migration/ calls a
#      pay-run function of this module (PAY_RUN_FUNCTIONS; a static guard in test_g38_migration5.py);
#    * a PERFORMANCE field (a score, rating, appraisal, ranking): no performance is imported or inferred;
#    * a PASSWORD or CREDENTIAL field or value (migration/crosswalk.secret_refusal): never imported.
#  The store: data_path("people", "imported.json") = {vsb_id: {ws_id: record}}; written whole by replace under its lock.
IMPORTED_FIELDS = ("label", "role_as_stated")
IMPORTED_STORE = ("people", "imported.json")
PAY_WORDS = ("salary", "salaries", "salaried", "pay", "paid", "payroll", "payrate", "payslip", "wage", "wages", "rate",
             "rates", "hourly", "remuneration", "compensation", "bonus", "bonuses", "stipend", "earnings", "overtime",
             "commission", "gross", "net")
PERFORMANCE_WORDS = ("performance", "rating", "ratings", "rated", "appraisal", "appraisals", "score", "scores",
                     "ranking", "rank", "kpi", "grade", "review", "reviews", "productivity")
PAY_RUN_FUNCTIONS = ("compose_pay_run", "release_pay_run", "pay_runs", "_post_lines", "_new_run", "_set_run", "_lines",
                     "_posted_already", "_run_answer")
ROLE_MOST = 80
PAY_REFUSED = ("a pay field is never imported into the people or seat writers ({name}): pay history arrives only as GBP "
               "finance records (BM-12), never as a virtual WST pay run; nothing was written")
PERFORMANCE_REFUSED = "no performance score or inference is imported ({name}); nothing was written"


def _field_words(name: str) -> List[str]:
    w = re.sub(r"([a-z])([A-Z])", r"\1_\2", str(name))
    parts = [x for x in re.split(r"[^a-z0-9]+", w.lower()) if x]
    return parts + [a + b for a, b in zip(parts, parts[1:])]


def migration_field_refusal(values: Any, caller: str = "migration") -> Optional[str]:
    """Why a record the caller migration/ hands the people or seat writers is refused (a pay, performance or credential
    field, at any depth), or None. Another caller is answered None here (its own allow-list holds)."""
    if caller != "migration":
        return None
    from agentic_core.migration.crosswalk import secret_refusal

    def walk(v: Any) -> Optional[str]:
        if isinstance(v, dict):
            for k, x in v.items():
                words = _field_words(str(k))
                if any(w in PAY_WORDS for w in words):
                    return PAY_REFUSED.format(name=str(k)[:40])
                if any(w in PERFORMANCE_WORDS for w in words):
                    return PERFORMANCE_REFUSED.format(name=str(k)[:40])
                why = walk(x)
                if why:
                    return why
        elif isinstance(v, list):
            for x in v:
                why = walk(x)
                if why:
                    return why
        return None
    why = walk(values)
    if why:
        return why
    sec = secret_refusal(values)
    return f"{sec}; nothing was written" if sec else None


def _imported_path():
    from agentic_core.config import data_path
    return data_path(*IMPORTED_STORE)


def import_person(vsb_id: str, ws_id: str, values: Dict[str, Any], *, caller: str, mandate_id: str,
                  source_ref: str) -> Dict[str, Any]:
    """Write one imported person (an upsert by ws_id). Raises ValueError naming the refused field."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    if caller != "migration":
        raise ValueError("this writer is the migration's: a person is added to an entity through its seats")
    why = migration_field_refusal(values, caller)
    if why:
        raise ValueError(why)
    extra = sorted(set(values) - set(IMPORTED_FIELDS))
    if extra:
        raise ValueError(f"Field '{str(extra[0])[:40]}' is not kept: an imported person is a display label and a role "
                         f"as stated; nothing was written")
    label = unicodedata.normalize("NFC", str(values.get("label") or "")).strip()
    if not _label_ok(label):
        raise ValueError("an imported person's label is a display label of letters (no contact detail, date or "
                         "reference number); nothing was written")
    role = " ".join(str(values.get("role_as_stated") or "").split())[:ROLE_MOST]
    path = _imported_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(path):
        data = read_json_strict(path, dict, expect=dict)
        held = (data.get(vsb_id) or {}).get(ws_id)
        rec = {"ws_id": ws_id, "vsb_id": vsb_id, "label": " ".join(label.split()), "role_as_stated": role or None,
               "imported": True, "source_ref": source_ref, "mandate_id": mandate_id,
               "imported_at": (held or {}).get("imported_at") or _now(),
               "member": False, "member_basis": ("an imported person holds no account, so is no member until a person "
                                                 "appoints an account to a seat"),
               "verified": False, "role_basis": "as stated by the source; never verified by the platform"}
        data.setdefault(vsb_id, {})[ws_id] = rec
        atomic_write_json(path, data)
    return rec


def imported_people(vsb_id: str) -> List[Dict[str, Any]]:
    from agentic_core.config import read_json_strict
    held = read_json_strict(_imported_path(), dict, expect=dict).get(vsb_id) or {}
    return [dict(v) for v in held.values() if isinstance(v, dict)]


def tombstone_imported(vsb_id: str, ws_ids: List[str], tomb: Dict[str, Any]) -> int:
    """One data subject's erasure (migration/assimilate.py's row of the one journal): the label and the role replaced by
    the tombstone; the record kept in its place."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    path = _imported_path()
    if not path.exists():
        return 0
    n = 0
    with store_lock(path):
        data = read_json_strict(path, dict, expect=dict)
        for w in ws_ids:
            r = (data.get(vsb_id) or {}).get(w)
            if isinstance(r, dict) and not r.get("erased"):
                r.update({"label": None, "role_as_stated": None, "erased": True, "tombstone": dict(tomb)})
                n += 1
        if n:
            atomic_write_json(path, data)
    return n

