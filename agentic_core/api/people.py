"""AN ENTITY'S SEATS AND ITS VIRTUAL PAY RUNS (P5.8 clauses 1 and 2; merged round M11: W1800 and W1801).

OWNER RULING 2026-10-11 (P5.8 clause 1): an entity lists its seats and what fills each - a platform resource, a named
person, or nobody - and a vacant seat is shown vacant. Clause 2: a pay run is a set of postings from the entity's
reserve to an expense account, one line for each seat a person holds (a platform resource is never paid in one; an
unregistered entity may not run one), in virtual WST, held until a person approves it whatever its size, refused when
the balance cannot cover it; the page says the amount leaves the simulation and pays nobody, computes no tax, pension
or statutory figure, and says that a real payroll needs a payroll provider and an accountant.

    GET  /api/v1/people/{vsb_id}/seats                          every seat and what fills it
    PUT  /api/v1/people/{vsb_id}/seats/{seat_id}/fill           a person in a seat (sign-in on), or a fill cleared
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
entered it and when, and says it was entered by a person and not verified. Clearing a fill (kind none) removes the
person's record; the seat then shows what its roster says fills it. Nothing is deleted from the entity.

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

#  the closed sets of keys an answer carries (no score, rank, rating, performance or pay field on a seat; no tax,
#  pension, national insurance, gross, net or statutory field on a run)
SEAT_KEYS = ("seat_id", "title", "mandate", "source", "fill")
FILL_KEYS = {"platform_resource": ("kind", "said"), "none": ("kind", "said"),
             "person": ("kind", "label", "account_id", "entered_by", "entered_at", "verified", "said")}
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


def _entity(vsb_id: str, user) -> Dict[str, Any]:
    """The entity this caller may reach, or 404 in the words an id naming no entity gets (another person's included,
    test_w868's rule); then, with sign-in on, the hold: a review account is answered, every other account 423."""
    from agentic_core import holds
    from agentic_core.api.vsb import entity_for_caller
    u = user if isinstance(user, dict) else None
    vsb = entity_for_caller(str(vsb_id)[:120], u)
    if not isinstance(vsb, dict):
        raise HTTPException(status_code=404, detail=f"No entity '{str(vsb_id)[:80]}' is recorded.")
    if _signed_in() and not holds.is_open("H26", u):
        raise HTTPException(status_code=423, detail=HELD)
    return vsb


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


def _fill(seat: Dict[str, Any], stored: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if isinstance(stored, dict) and stored.get("kind") == "person":
        return {"kind": "person", "label": stored.get("label"), "account_id": stored.get("account_id"),
                "entered_by": stored.get("entered_by"), "entered_at": stored.get("entered_at"), "verified": False,
                "said": NOT_VERIFIED}
    if seat["default"] == "platform_resource":
        return {"kind": "platform_resource", "said": PLATFORM_RESOURCE.format(title=seat["title"])}
    return {"kind": "none", "said": VACANT}


def _seat_answer(seat: Dict[str, Any], stored: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    return {"seat_id": seat["seat_id"], "title": seat["title"], "mandate": seat["mandate"], "source": seat["source"],
            "fill": _fill(seat, stored)}


def seats_now(vsb_id: str, vsb: Dict[str, Any]) -> List[Dict[str, Any]]:
    fills = _read(_seats_path()).get(vsb_id) or {}
    return [_seat_answer(s, fills.get(s["seat_id"])) for s in roster_seats(vsb)]


def _seats_answer(vsb_id: str, seats: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {"vsb_id": vsb_id, "seats": seats, "vacant": sum(1 for s in seats if s["fill"]["kind"] == "none"),
            "basis": SEATS_BASIS, "boundary": BOUNDARY}


@router.get("/{vsb_id}/seats")
async def entity_seats(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """Every seat this entity's rosters hold, and what fills it (a platform resource, a person, or vacant)."""
    u = user if isinstance(user, dict) else None
    vsb = _entity(vsb_id, u)
    return _seats_answer(vsb_id, seats_now(vsb_id, vsb))


def _fill_body(body: Any) -> Dict[str, Any]:
    """The allow-list: kind, label, account_id, and nothing else, each of its shape; refused 422 by the field."""
    if not isinstance(body, dict):
        raise HTTPException(status_code=422, detail="The body must be an object of kind, label and account_id.")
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
    """Put a person in a seat (sign-in on, the entity's owner), or clear a person's fill (kind none)."""
    from agentic_core.auth.core import request_owner_id, review_mark
    from agentic_core.config import store_lock
    u = user if isinstance(user, dict) else None
    vsb = _entity(vsb_id, u)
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
        if want["kind"] == "none":
            fills.pop(seat_id, None)
        else:
            fills[seat_id] = review_mark({
                "kind": "person", "label": want["label"], "account_id": want["account_id"],
                "entered_by": request_owner_id(u, "single-user-mode"), "entered_at": _now(),
                "owner_id": vsb.get("owner_id"), "verified": False})
        if not fills:
            data.pop(vsb_id, None)
        _write(path, data)
    return _seat_answer(seats[seat_id], (data.get(vsb_id) or {}).get(seat_id))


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
    payable = [s for s in seats_now(vsb_id, vsb) if s["fill"]["kind"] == "person"]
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
    _entity(vsb_id, u)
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
