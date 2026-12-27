"""P5.18 clauses 1 and 2 (W1080, FU-1075) - THE ENTERPRISE'S OWN AGREEMENTS, AS RECORDS THAT SAY ONLY WHAT IS TRUE OF
THEM. NOTHING HERE IS LEGAL ADVICE, and this platform is not a solicitor.

Measured first (W711): the only contract object in the tree was a service contract between two entities of this
platform in virtual units (agentic_core/api/economy.py). No record existed of an agreement with an outside party, of a
party's authority or of an execution.

CLAUSE 1 - PARTIES AS THEY ARE IN LAW. A party is a real person or a registered body, entered by a person with where
and when it was read; this platform checks it against no register. An agreement names its parties only by party
record, so an entity of this platform is never offered as one: an id that names an entity is refused as a party, and
nothing here reads an entity's form. A signatory's authority is recorded as stated and by whom, and the record says
the platform did not verify it.

CLAUSE 2 - AN AGREEMENT RECORD WHOSE STATES ARE KEPT APART. Drafted, reviewed, approved, executed, in force and ended
are six facts, each with who and when, and no answer folds them into one status. An approval is of one exact version,
named by its hash, and a change to the text ends it. "Executed" is a person's entry of the evidence and of which
formalities were met, never a provider's status: a request that carries anything else is refused. An internal service
contract in virtual units is listed apart, never as an agreement.

WHAT THE LAW REQUIRES IS NOT STATED HERE. The rules on execution have not been read at their publisher, so which
formalities an agreement needs is the person's statement, never the platform's.

KEPT ONLY FOR A SIGNED-IN PERSON. A party is a record about a real person or body, and the Owner's ruling of 2026-10-12
builds after sign-in anything that keeps something about a person. With sign-in off every write is refused with that
reason, and nothing is read back. A record is its maker's: another person is answered as though it did not exist, and
an administrator reaches every record.
"""
import hashlib
import re
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict

from agentic_core.auth.core import auth_enabled, get_current_user
from agentic_core.auth import owner_ids as _oi2707      # W2707 - a record's maker by its account id (reads no model)

router = APIRouter(prefix="/api/v1/agreements", tags=["agreements"])

PARTIES, AGREEMENTS = "agreement_parties.json", "agreements.json"
STATES = ("drafted", "reviewed", "approved", "executed", "in_force", "ended")
PARTY_KINDS = ("person", "registered_body")

NOT_LEGAL_ADVICE = "Nothing here is legal advice, and this platform is not a solicitor."
NOT_KEPT = ("Nothing is kept here before sign-in: an agreement record holds its parties, real persons and registered "
            "bodies, and the Owner's ruling of 2026-10-12 builds after sign-in anything that keeps something about a "
            "person. Sign-in is the Owner's switch.")
NO_PERSON = "No signed-in person is on this call, so nothing was kept."
NOT_CHECKED = "This platform did not check it against any register or document."
AUTHORITY_NOT_VERIFIED = "This platform did not verify this authority; it is recorded as stated, by the person named."
#  W1812 (P5.18 clause 8) - THE LAW BASIS OF AN EXECUTION NAMES ITS ROWS. It said the rules on execution had not been
#  read, though three rows of the register were read at their publishers on 2026-11-20. It is built from those rows when
#  it is said: each row's name, page and read date, what each did not read, and a row that is missing, not current or
#  read more than the register's review period ago is said so. No formality is decided for anyone: the formalities
#  shown are the ones the person entered.
EXECUTION_ROWS = ("companies-act-2006-s44", "lpmpa-1989-s1", "hmlr-practice-guide-8")


def law_basis() -> str:
    """W1812 - which formalities the law requires is not decided here; the rows on execution this platform read, from
    the register when asked, with what each did not read."""
    got = _register_rows(EXECUTION_ROWS)
    if not got["rows"]:
        return ("Which formalities the law requires is not decided here for anyone: " + got.get("said", "")
                + " The formalities shown are the ones the person entered.")
    parts = []
    for r in got["rows"]:
        if "page" not in r:
            parts.append(f"{r['id']}: {r.get('said')}")
            continue
        name = (r.get("names") or [r["id"]])[0]
        said = f"{name} ({r.get('page')}, read {r.get('read_on')}"
        if r.get("stands") != "current":
            said += f", held by the register as {r.get('stands')}"
        if not r.get("recently_checked"):
            said += ", NOT RECENTLY CHECKED: " + str(r.get("checked_basis") or "not read within the review period")
        said += f"; not read: {r.get('not_read') or 'nothing is listed as not read'})"
        parts.append(said)
    return ("Which formalities the law requires is not decided here for anyone. This platform read the rules on "
            "execution at their publishers, not a qualified person: " + "; ".join(parts) + ". The formalities shown "
            "are the ones the person entered, and none is said to be enough or to be needed.")
NOT_AN_ENTITY = ("{id} is an entity of this platform. An entity here is a record on this platform, not a person in "
                 "law: it has no incorporation, its form is a template for a profit split, and it is never a party to "
                 "an agreement with an outside party. Enter the party as the person or registered body it is.")
#  W1751 (FU-1973, P5.18) - WHAT A RECORD CONCERNS. An agreement or an asset may name one of its maker's own entities of
#  this platform as what it concerns (concerns_entity): a note of which of the person's enterprises the record is about,
#  never a party (NOT_AN_ENTITY is unchanged: an entity is still refused as a party, owner or possessor) and binding no
#  one. The id is read through W1075's entity_for_caller for the caller, so another person's entity and an id that names
#  none are refused with the same sentence; an administrator may name any entity, as they reach every one.
CONCERNS_NOT_FOUND = ("No entity {id} of yours was found, so nothing was kept. What an agreement or an asset concerns "
                      "is one of your own entities of this platform, named by its id.")
CONCERNS_BASIS = ("The entity of this platform the record concerns, as its maker named it: a note of which of their "
                  "enterprises it is about. It is not a party, binds no one and is not a person in law.")
SERVICE_CONTRACTS_ARE = ("Service contracts between two entities of this platform, priced in virtual units (WST): records "
                         "of this platform's own economy, not agreements with an outside party, and never listed as "
                         "one. Neither side of one is a person in law.")

LIMITS = {"name": 200, "read_from": 300, "registered_on": 200, "registered_number": 60, "title": 200, "text": 200_000,
          "role": 80, "note": 1000, "evidence": 1000, "formality": 200, "basis": 500, "how": 500,
          "capacity": 120, "authority_as_stated": 500, "stated_by": 200}

#  W1085 (P5.18 clauses 3 and 7) - OBLIGATIONS AND DATES FROM THE TEXT, AND A PERSON'S DOCUMENT AS DATA
NOTICE_UNKNOWN = "The notice period is not known: none has been entered from the text."
UNCONFIRMED = "Not confirmed by a person yet."
UNAPPROVED = "Reviewed, and not approved yet: the approval is yours to record."     # G149 (FU-3046)
NO_DATE = "No date is entered for it."
DATE_BASIS = ("A date here is a person's entry from the text: none is computed by this platform, and none is taken from "
              "a model.")
TEXT_KEPT = ("The text is kept whole, as data, on this machine: no instruction in it is followed, and nothing of it is "
             "sent to an outside service.")
LIMITS.update({"what_owed": 500, "clause": 80, "notice": 200})


# ── the store ─────────────────────────────────────────────────────────────────────────────────────────────────

def _path(name: str):
    from agentic_core.config import data_path
    return data_path(name)


def _read(name: str) -> list:
    """A missing store is empty; a store that exists and cannot be read whole is refused, never answered as empty."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        rows = read_json_strict(_path(name), [], expect=list)
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=str(e)) from None
    if not all(isinstance(r, dict) and r.get("id") for r in rows):
        raise HTTPException(status_code=503, detail=f"{name} is not a list of records, so nothing was done.")
    return rows


def _mutate(name: str, change):
    """Read, change and write under the store's lock. `change(rows)` raises HTTPException to refuse, and then nothing
    is written."""
    from agentic_core.config import atomic_write_json, store_lock
    p = _path(name)
    p.parent.mkdir(parents=True, exist_ok=True)
    lock = store_lock(p, timeout=5.0)
    try:
        lock.__enter__()
    except TimeoutError:
        raise HTTPException(status_code=503, detail=(
            "The agreement store is busy: another change is being written, so nothing was done. Retry.")) from None
    try:
        rows = _read(name)
        out = change(rows)
        atomic_write_json(p, rows)
        return out
    finally:
        lock.__exit__(None, None, None)


# ── who is calling ────────────────────────────────────────────────────────────────────────────────────────────

def _person(user) -> str:
    """The signed-in person a write is kept for. With sign-in off, or on a call that holds no person, nothing is."""
    if not auth_enabled():
        raise HTTPException(status_code=403, detail=NOT_KEPT)
    if not isinstance(user, dict) or not user.get("username"):
        raise HTTPException(status_code=403, detail=NO_PERSON)
    return str(user["username"])


def _yours(user, row: dict) -> bool:
    """W1087 - whether a record is this person's own: its maker's. What waits on a person is what is theirs to act
    on: an administrator reaches every record (_reaches), and the obligations on another person's record wait on
    that person. Nobody with sign-in off."""
    return (auth_enabled() and isinstance(user, dict) and bool(user.get("username"))
            and _oi2707.is_mine(user, row, "owner"))


def _reaches(user, row: dict) -> bool:
    """Whether this caller may read or add to a record: its maker, or an administrator. Nobody with sign-in off."""
    if not auth_enabled() or not isinstance(user, dict) or not user.get("username"):
        return False
    #  W2707 - by the account id; W3104 - an administrator through the one helper (a customer entity's record is
    #  refused to an administrator who is not its owner, unless a current grant lets them in)
    return _oi2707.admin_reach(user, row, "record") or _oi2707.is_mine(user, row, "owner")


# ── what a request says ───────────────────────────────────────────────────────────────────────────────────────

class _Asked(BaseModel):
    """A request whose every field is read: a field this route does not take is refused by name, never ignored."""
    model_config = ConfigDict(extra="allow")


def _only(req: _Asked, takes: str) -> None:
    extra = sorted((req.model_extra or {}).keys())
    if extra:
        raise HTTPException(status_code=400, detail=(
            f"{takes} {', '.join(repr(k) for k in extra)} {'is' if len(extra) == 1 else 'are'} not part of it, so "
            f"nothing was kept."))


def _text(value, what: str, key: str, *, required: bool = True) -> Optional[str]:
    s = str(value if value is not None else "").strip()
    if not s:
        if required:
            raise HTTPException(status_code=400, detail=f"{what} is needed, and none was given, so nothing was kept.")
        return None
    if len(s) > LIMITS[key]:
        raise HTTPException(status_code=400, detail=(
            f"{what} is {len(s)} characters, more than the {LIMITS[key]} this record holds, so nothing was kept."))
    return s


def _today() -> date:
    return datetime.now(timezone.utc).date()


def _date(value, what: str) -> str:
    """A date a person entered: written YYYY-MM-DD, and not after today (a day's grace for the time zones ahead)."""
    s = str(value or "").strip()
    d = None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        try:
            d = date.fromisoformat(s)
        except ValueError:
            d = None
    if d is None:
        raise HTTPException(status_code=400, detail=(
            f"{what} must be a date written YYYY-MM-DD; '{s or 'nothing'}' is not one, so nothing was kept."))
    if d > _today() + timedelta(days=1):
        raise HTTPException(status_code=400, detail=(
            f"{what} is {s}, after today; a date that has not come is not recorded as one that has, so nothing was "
            f"kept."))
    return s


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _hash(text: str) -> str:
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


# ── clause 1: parties ─────────────────────────────────────────────────────────────────────────────────────────

class PartyRequest(_Asked):
    kind: str = ""
    name: str = ""
    registered_on: Optional[str] = None
    registered_number: Optional[str] = None
    read_from: str = ""
    read_on: str = ""


def _entity_named(value: Optional[str], user) -> bool:
    """Whether a value a person gave is the id of an entity of this platform that they may reach (another person's
    entity is answered as any unknown id is, so nothing here says it exists)."""
    v = str(value or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,120}", v):      # an id is one word: a name is never read as a path
        return False
    try:
        from agentic_core.api.vsb import entity_for_caller
        return isinstance(entity_for_caller(v, user), dict)
    except HTTPException:
        raise
    except Exception:
        return False


def concerns_entity(value, user) -> Optional[str]:
    """W1751 (FU-1973) - the entity id an agreement or an asset concerns, read for this caller, or None when none was
    named. An id that is not one of the caller's entities (another person's, or one that names none) is refused 404 with
    one sentence for both (entity_for_caller's one answer)."""
    if value is None:
        return None
    v = str(value).strip()
    if not v:
        return None
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,120}", v):
        raise HTTPException(status_code=404, detail=CONCERNS_NOT_FOUND.format(id=f"'{v[:120]}'"))
    from agentic_core.api.vsb import entity_for_caller
    if not isinstance(entity_for_caller(v, user), dict):
        raise HTTPException(status_code=404, detail=CONCERNS_NOT_FOUND.format(id=f"'{v}'"))
    return v


concerns_entity_of = concerns_entity      # a name the list routes' own `concerns_entity` parameter does not hide


def concerns_said(rec: dict) -> dict:
    """W1751 - a record's concerns_entity as an answer gives it: the id and what it is, or None and nothing more."""
    v = rec.get("concerns_entity")
    return {"concerns_entity": v, **({"concerns_basis": CONCERNS_BASIS} if v else {})}


def _public_party(p: dict) -> dict:
    out = {k: p.get(k) for k in ("id", "kind", "name", "registered_on", "registered_number", "read_from", "read_on",
                                 "entered_by", "entered_at")}
    out["checked_by_this_platform"] = False
    out["basis"] = (f"As entered by {p.get('entered_by')}, read from {p.get('read_from')} on {p.get('read_on')}. "
                    f"{NOT_CHECKED}")
    return out


@router.post("/parties")
async def enter_party(req: PartyRequest, user: dict | None = Depends(get_current_user)):
    """Clause 1: a party is a real person or a registered body, entered with where and when it was read."""
    who = _person(user)
    _only(req, "A party is entered by its kind, its name, the register a registered body is on and its number there, "
               "where it was read and when;")
    kind = str(req.kind or "").strip()
    if kind not in PARTY_KINDS:
        raise HTTPException(status_code=400, detail=(
            f"A party is a real person ('person') or a registered body ('registered_body'); "
            f"'{kind or 'nothing'}' is neither, so nothing was kept."))
    name = _text(req.name, "The party's name", "name")
    on = _text(req.registered_on, "The register this body is on", "registered_on", required=kind == "registered_body")
    num = _text(req.registered_number, "Its number on that register", "registered_number",
                required=kind == "registered_body")
    if kind == "person" and (on or num):
        raise HTTPException(status_code=400, detail=(
            "A person is entered by name with where and when it was read; a register and number are a registered "
            "body's, so nothing was kept."))
    for value in (name, num):
        if _entity_named(value, user):
            raise HTTPException(status_code=400, detail=NOT_AN_ENTITY.format(id=f"'{value}'"))
    where = _text(req.read_from, "Where the party's details were read", "read_from")
    when = _date(req.read_on, "The date they were read")
    party = {"id": f"pty-{uuid.uuid4().hex[:10]}", "owner": who, "kind": kind, "name": name, "registered_on": on,
             "registered_number": num, "read_from": where, "read_on": when, "entered_by": who, "entered_at": _now()}
    _oi2707.stamp(party, "owner", user)                       # W2707 - bound to its maker's account id
    _mutate(PARTIES, lambda rows: rows.append(party))
    return {"party": _public_party(party), "not_legal_advice": NOT_LEGAL_ADVICE}


@router.get("/parties")
async def list_parties(user: dict | None = Depends(get_current_user)):
    """The parties this person entered (an administrator: every party)."""
    if not auth_enabled():
        return {"parties": [], "kept": False, "not_kept_because": NOT_KEPT, "not_legal_advice": NOT_LEGAL_ADVICE}
    rows = [_public_party(p) for p in _read(PARTIES) if _reaches(user, p)]
    return {"parties": rows[::-1], "kept": True, "total": len(rows), "not_legal_advice": NOT_LEGAL_ADVICE}


# ── clause 2: agreement records ───────────────────────────────────────────────────────────────────────────────

class AgreementRequest(_Asked):
    title: str = ""
    text: str = ""
    parties: List[Any] = []
    concerns_entity: Optional[str] = None   # W1751 (FU-1973) - one of the maker's own entities, never a party


class TextChange(_Asked):
    text: str = ""
    from_hash: str = ""


class ReviewRequest(_Asked):
    hash: str = ""
    note: Optional[str] = None


class ApprovalRequest(_Asked):
    hash: str = ""
    #  W1975 (F05) - what the approver saw beside the text: the premises record's hash, and each equipment
    #  arrangement's hash by its id; named whenever the agreement holds them, and refused when not the record's
    premises_hash: Optional[str] = None
    arrangements: Optional[Dict[str, str]] = None


class ExecutionRequest(_Asked):
    hash: str = ""
    signed_on: str = ""
    evidence: str = ""
    formalities_met: List[Any] = []


class InForceRequest(_Asked):
    from_date: str = ""
    basis: str = ""


class EndedRequest(_Asked):
    on: str = ""
    how: str = ""


class ObligationRequest(_Asked):
    owed_by: str = ""
    owed_to: str = ""
    what: str = ""
    clause: str = ""
    due_on: Optional[str] = None


class NoticeRequest(_Asked):
    as_stated: str = ""
    clause: str = ""


class ConfirmRequest(_Asked):
    pass


def _any_date(value, what: str) -> str:
    """A date a person entered from the text: written YYYY-MM-DD, past or to come (a date falls due later)."""
    s = str(value or "").strip()
    d = None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        try:
            d = date.fromisoformat(s)
        except ValueError:
            d = None
    if d is None:
        raise HTTPException(status_code=400, detail=(
            f"{what} must be a date written YYYY-MM-DD; '{s or 'nothing'}' is not one, so nothing was kept."))
    return s


def _obligations(a: dict) -> List[dict]:
    out = []
    for o in a.get("obligations") or []:
        out.append({**o,
                    **({} if o.get("confirmed") else {"confirmed_said": UNCONFIRMED}),
                    **({} if o.get("due_on") else {"due_said": NO_DATE})})
    return out


def _notice(a: dict) -> dict:
    n = a.get("notice")
    return {**n, "known": True} if n else {"known": False, "said": NOTICE_UNKNOWN}


def _text_kept(a: dict) -> dict:
    t = str(_current(a).get("text") or "")
    return {"chars": len(t), "of": len(t), "basis": TEXT_KEPT}


class SignatoryRequest(_Asked):
    party_id: str = ""
    name: str = ""
    capacity: str = ""
    authority_as_stated: str = ""
    stated_by: str = ""


def _mine(rows: list, aid: str, user) -> dict:
    a = next((r for r in rows if r.get("id") == aid), None)
    if a is None or not _reaches(user, a):
        raise HTTPException(status_code=404, detail=f"No agreement record {aid} was found.")
    return a


def _version_of(a: dict, h: str) -> Optional[dict]:
    return next((v for v in a.get("versions") or [] if v.get("hash") == h), None)


def _current(a: dict) -> dict:
    return (a.get("versions") or [{}])[-1]


def _facts(a: dict) -> List[dict]:
    """The six facts, apart, in their order. A fact not recorded says so; none is inferred from another."""
    cur = _current(a)
    d = a.get("drafted") or {}
    reviews = [{**r, "of_current_text": r.get("hash") == cur.get("hash")} for r in a.get("reviews") or []]
    ap, ex, inf, end = a.get("approval"), a.get("executed"), a.get("in_force"), a.get("ended")
    return [
        {"state": "drafted", "recorded": True, "by": d.get("by"), "at": d.get("at"), "version": d.get("version"),
         "hash": d.get("hash")},
        {"state": "reviewed", "recorded": bool(reviews), "reviews": reviews,
         **({} if reviews else {"said": "No review is recorded."})},
        {"state": "approved", "recorded": ap is not None, **(ap or {"said": "No approval of the current text is recorded."}),
         "ended_approvals": a.get("approvals_ended") or []},
        {"state": "executed", "recorded": ex is not None,
         **({**ex, "of_current_text": ex.get("hash") == cur.get("hash"), "formalities_the_law_requires": None,
             "law_basis": law_basis()} if ex else {"said": "No execution is recorded."})},
        {"state": "in_force", "recorded": inf is not None, **(inf or {"said": "That it is in force is not recorded."})},
        {"state": "ended", "recorded": end is not None, **(end or {"said": "No end is recorded."})},
    ]


def _parties_of(a: dict, parties: Optional[list]) -> List[dict]:
    by_id = {p["id"]: p for p in parties or []}
    out = []
    for ap in a.get("parties") or []:
        p = by_id.get(ap.get("party_id"))
        out.append({"party_id": ap.get("party_id"), "role": ap.get("role"),
                    "party": _public_party(p) if p else None,
                    **({} if p else {"said": "This party's record is not in the party store."}),
                    "signatories": [{**s, "verified_by_this_platform": False, "basis": AUTHORITY_NOT_VERIFIED}
                                    for s in ap.get("signatories") or []]})
    return out


def _summary(a: dict, parties: Optional[list]) -> dict:
    cur = _current(a)
    return {"id": a.get("id"), "title": a.get("title"), "version": cur.get("version"), "hash": cur.get("hash"),
            "parties": [{"role": p["role"], "name": (p["party"] or {}).get("name")} for p in _parties_of(a, parties)],
            **concerns_said(a),           # W1751 (FU-1973)
            "facts": [{k: f.get(k) for k in ("state", "recorded", "by", "at", "entered_by", "entered_at")
                       if f.get(k) is not None} for f in _facts(a)]}


def _whole(a: dict, parties: Optional[list]) -> dict:
    return {"id": a.get("id"), "title": a.get("title"), "owner": a.get("owner"),
            "parties": _parties_of(a, parties), **concerns_said(a),      # W1751 (FU-1973)
            "versions": [{k: v.get(k) for k in ("version", "hash", "by", "at", "text")} for v in a.get("versions") or []],
            "current": {k: _current(a).get(k) for k in ("version", "hash")},
            "obligations": _obligations(a), "notice": _notice(a), "text_kept": _text_kept(a), "date_basis": DATE_BASIS,
            "premises": _premises(a),   # W1810 (P5.18 clause 5)
            "equipment": _equipment(a),   # W1811 (P5.18 clause 6)
            "facts": _facts(a), "not_legal_advice": NOT_LEGAL_ADVICE}


def _service_contracts(user) -> dict:
    """The internal service contracts this caller may see, listed apart from the agreements, never as one."""
    out = {"what_these_are": SERVICE_CONTRACTS_ARE, "route": "/api/v1/economy/contracts"}
    try:
        from agentic_core.api.economy import _load_contracts, _public_contract, _require_economy_access

        def _can(vid) -> bool:
            try:
                _require_economy_access(vid, user)
                return True
            except HTTPException:
                return False
        rows = [_public_contract(c) for c in _load_contracts() if _can(c.get("client_vsb")) or _can(c.get("provider_vsb"))]
        out.update(contracts=rows[::-1], total=len(rows), unread=None)
    except HTTPException as e:
        out.update(contracts=None, total=None, unread=f"The service-contract store could not be read: {e.detail}")
    return out


@router.post("")
async def draft_agreement(req: AgreementRequest, user: dict | None = Depends(get_current_user)):
    """Clause 2: an agreement record, drafted: its text as version 1 with its hash, and its parties by party record."""
    who = _person(user)
    _only(req, "An agreement is drafted with its title, its text and its parties;")
    concerns = concerns_entity(req.concerns_entity, user)       # W1751 (FU-1973) - before anything is kept
    title = _text(req.title, "The agreement's title", "title")
    text = _text(req.text, "The agreement's text", "text")
    if not isinstance(req.parties, list) or len(req.parties) < 2:
        raise HTTPException(status_code=400, detail=(
            "An agreement names at least two parties, each a party record with its role, so nothing was kept."))
    mine = {p["id"]: p for p in _read(PARTIES) if _reaches(user, p)}
    named = []
    for item in req.parties:
        if not isinstance(item, dict) or set(item) - {"party_id", "role"}:
            raise HTTPException(status_code=400, detail=(
                "Each party of an agreement is named by its party record ('party_id') and its role ('role') only, "
                "so nothing was kept."))
        pid = str(item.get("party_id") or "").strip()
        role = _text(item.get("role"), "Each party's role", "role")
        if pid not in mine:
            if _entity_named(pid, user):
                raise HTTPException(status_code=400, detail=NOT_AN_ENTITY.format(id=f"'{pid}'"))
            raise HTTPException(status_code=400, detail=(
                f"'{pid or 'nothing'}' is not a party record of yours. A party is entered first, as the person or "
                f"registered body it is (POST /api/v1/agreements/parties), so nothing was kept."))
        if pid in {n["party_id"] for n in named}:
            raise HTTPException(status_code=400, detail=(
                f"{mine[pid]['name']} ({pid}) is named twice as a party, so nothing was kept."))
        named.append({"party_id": pid, "role": role, "signatories": []})
    at, h = _now(), _hash(text)
    a = {"id": f"agr-{uuid.uuid4().hex[:10]}", "owner": who, "title": title, "parties": named,
         "versions": [{"version": 1, "hash": h, "text": text, "by": who, "at": at}],
         "drafted": {"by": who, "at": at, "version": 1, "hash": h},
         "reviews": [], "approval": None, "approvals_ended": [], "executed": None, "in_force": None, "ended": None,
         **({"concerns_entity": concerns} if concerns else {})}
    _oi2707.stamp(a, "owner", user)                           # W2707 - bound to its maker's account id
    _mutate(AGREEMENTS, lambda rows: rows.append(a))
    return _whole(a, list(mine.values()))


@router.get("")
async def list_agreements(concerns_entity: Optional[str] = None, user: dict | None = Depends(get_current_user)):
    """This person's agreement records (an administrator: every one), each with its six facts apart; the internal
    service contracts in virtual units listed apart, never as agreements. W1751 - `concerns_entity` lists only the
    records that concern that entity of the caller's (another person's, or none, is refused as at the draft)."""
    contracts = _service_contracts(user)
    if not auth_enabled():
        return {"agreements": [], "kept": False, "not_kept_because": NOT_KEPT,
                "internal_service_contracts": contracts, "not_legal_advice": NOT_LEGAL_ADVICE}
    parties = _read(PARTIES)
    _about = concerns_entity_of(concerns_entity, user) if concerns_entity else None
    rows = [_summary(a, parties) for a in _read(AGREEMENTS) if _reaches(user, a)
            and (_about is None or a.get("concerns_entity") == _about)]
    return {"agreements": rows[::-1], "kept": True, "total": len(rows), "internal_service_contracts": contracts,
            "not_legal_advice": NOT_LEGAL_ADVICE}


@router.get("/{aid}")
async def read_agreement(aid: str, user: dict | None = Depends(get_current_user)):
    if not auth_enabled():
        raise HTTPException(status_code=404, detail=f"No agreement record {aid} was found. {NOT_KEPT}")
    return _whole(_mine(_read(AGREEMENTS), aid, user), _read(PARTIES))


def _fact(aid: str, user, record) -> dict:
    """Record one fact on an agreement this person reaches, under the store's lock; `record(a, who)` refuses or
    changes the record."""
    who = _person(user)

    def _change(rows):
        a = _mine(rows, aid, user)
        record(a, who)
        return a
    a = _mutate(AGREEMENTS, _change)
    return _whole(a, _read(PARTIES))


def _not_after_end(a: dict, what: str) -> None:
    end = a.get("ended")
    if end:
        raise HTTPException(status_code=409, detail=(
            f"This agreement's end is recorded (on {end.get('on')}, entered by {end.get('entered_by')}), so {what} "
            f"was not recorded."))


@router.put("/{aid}/text")
async def change_text(aid: str, req: TextChange, user: dict | None = Depends(get_current_user)):
    """A new version of the text. The approval of the version it replaces is ended, with why; an executed record's
    text is never changed (a variation is a record of its own)."""
    _person(user)
    _only(req, "A change to the text gives the new text and the hash of the version it changes;")
    text = _text(req.text, "The new text", "text")

    def _record(a, who):
        _not_after_end(a, "a change to its text")
        ex = a.get("executed")
        if ex:
            raise HTTPException(status_code=409, detail=(
                f"This agreement's execution is recorded (version {ex.get('version')}, entered by "
                f"{ex.get('entered_by')}). The text of an executed agreement is not changed here: a variation is an "
                f"agreement record of its own. Nothing was changed."))
        cur = _current(a)
        if str(req.from_hash or "").strip() != cur.get("hash"):
            raise HTTPException(status_code=409, detail=(
                f"The text is now version {cur.get('version')} ({cur.get('hash')}), not the version this change was "
                f"made from, so nothing was changed. Read it again and change that."))
        h = _hash(text)
        if h == cur.get("hash"):
            raise HTTPException(status_code=400, detail=(
                f"The text given is version {cur.get('version')} as it stands, so nothing was changed."))
        n, at = int(cur.get("version") or 0) + 1, _now()
        a["versions"].append({"version": n, "hash": h, "text": text, "by": who, "at": at})
        ap = a.get("approval")
        if ap:
            a.setdefault("approvals_ended", []).append({
                **ap, "ended_at": at, "ended_by": who,
                "ended_because": f"the text changed: version {n} ({h}) replaced the approved version {ap.get('version')}"})
            a["approval"] = None
    return _fact(aid, user, _record)


@router.post("/{aid}/review")
async def review(aid: str, req: ReviewRequest, user: dict | None = Depends(get_current_user)):
    """A person's review of the text as it stands, named by its hash."""
    _person(user)
    _only(req, "A review names the hash of the text reviewed, with a note if there is one;")
    note = _text(req.note, "The review's note", "note", required=False)

    def _record(a, who):
        _not_after_end(a, "a review")
        cur = _current(a)
        if str(req.hash or "").strip() != cur.get("hash"):
            raise HTTPException(status_code=409, detail=(
                f"The text is now version {cur.get('version')} ({cur.get('hash')}), not the version named, so no "
                f"review was recorded. A review is of the text as it stands."))
        a.setdefault("reviews", []).append({"by": who, "at": _now(), "version": cur.get("version"),
                                            "hash": cur.get("hash"), "note": note})
    return _fact(aid, user, _record)


def _arrangements_said(named: Dict[str, str]) -> str:
    """W1975 - the arrangements an approval names, or the record holds, each by its id and hash."""
    return "; ".join(f"{k} ({v})" for k, v in sorted(named.items())) if named else "none"


def _end_approval_for_arrangement(a: dict, who: str, at: str, eid: str, h: str, first: bool) -> None:
    """W1975 (F05) - an approval that named the arrangements its approver saw ends, with why, when one is entered or
    changed before the execution is recorded (once executed, the approval is of the signed version: as M32's review
    ruled for the premises record, a later reading is kept with its history and ends nothing)."""
    ap = a.get("approval")
    if not ap or a.get("executed"):
        return
    was = (ap.get("arrangement_hashes") or {}).get(eid)
    if was == h:
        return
    a.setdefault("approvals_ended", []).append({
        **ap, "ended_at": at, "ended_by": who,
        "ended_because": (f"an equipment arrangement ({eid}, {h}) was entered after version {ap.get('version')} of the "
                          f"text was approved" if first else
                          f"the equipment arrangement {eid} changed: its version ({h}) replaced the version approved "
                          f"({was or 'none named'})")})
    a["approval"] = None


@router.post("/{aid}/approve")
async def approve(aid: str, req: ApprovalRequest, user: dict | None = Depends(get_current_user)):
    """An approval of one exact version, named by its hash. A change to the text ends it."""
    _person(user)
    _only(req, "An approval names the hash of the one version approved;")

    def _record(a, who):
        _not_after_end(a, "an approval")
        cur = _current(a)
        if str(req.hash or "").strip() != cur.get("hash"):
            raise HTTPException(status_code=409, detail=(
                f"The text is now version {cur.get('version')} ({cur.get('hash')}), not the version named, so "
                f"nothing was approved. An approval is of one exact version, named by its hash."))
        ap = a.get("approval")
        if ap:
            raise HTTPException(status_code=409, detail=(
                f"Version {ap.get('version')} is already approved, by {ap.get('by')} at {ap.get('at')}, so nothing "
                f"was changed."))
        #  W1975 (F05) - THE APPROVAL NAMES WHAT ITS APPROVER SAW: the premises record's hash and each arrangement's,
        #  each the record's as it stands now, or nothing is approved
        p_now = (a.get("premises") or {}).get("hash")
        if (req.premises_hash or None) != p_now:
            raise HTTPException(status_code=409, detail=(
                (f"The premises record is now version {a['premises'].get('version')} ({p_now}), " if p_now else
                 "No premises record is entered on this agreement, ")
                + (f"not the record named ({req.premises_hash})" if req.premises_hash else "and the approval named none")
                + ", so nothing was approved. An approval names the premises record its approver saw, by its hash."))
        e_now = {str(e.get("id")): e.get("hash") for e in a.get("equipment") or []}
        if dict(req.arrangements or {}) != e_now:
            raise HTTPException(status_code=409, detail=(
                f"The equipment arrangements on this agreement are now {_arrangements_said(e_now)}, not the ones the "
                f"approval named ({_arrangements_said(dict(req.arrangements or {}))}), so nothing was approved. An "
                f"approval names each arrangement its approver saw, by its id and hash."))
        a["approval"] = {"by": who, "at": _now(), "version": cur.get("version"), "hash": cur.get("hash"),
                         #  W1810 - the premises record approved with the text, by its hash: a change to it ends this
                         **({"premises_hash": a["premises"]["hash"]} if a.get("premises") else {}),
                         #  W1975 - and each arrangement, by its hash: a change to one before execution ends this
                         **({"arrangement_hashes": e_now} if e_now else {})}
    return _fact(aid, user, _record)


@router.post("/{aid}/executed")
async def executed(aid: str, req: ExecutionRequest, user: dict | None = Depends(get_current_user)):
    """A person's entry that the agreement was executed: the version signed, when, the evidence of it and which
    formalities were met, as they state them. Never a provider's status."""
    _person(user)
    _only(req, ("An execution is a person's entry of the version signed, the date, the evidence and which formalities "
                "were met, never a provider's status;"))
    when = _date(req.signed_on, "The date it was signed")
    evidence = _text(req.evidence, "The evidence that it was executed", "evidence")
    met = req.formalities_met if isinstance(req.formalities_met, list) else []
    met = [_text(f, "Each formality met", "formality") for f in met]
    if not met or len(met) > 20:
        raise HTTPException(status_code=400, detail=(
            "An execution says which formalities were met, as the person states them (one to twenty), so nothing "
            f"was recorded. {law_basis()}"))

    def _record(a, who):
        _not_after_end(a, "an execution")
        ex = a.get("executed")
        if ex:
            raise HTTPException(status_code=409, detail=(
                f"Its execution is already recorded, entered by {ex.get('entered_by')} at {ex.get('entered_at')}, so "
                f"nothing was changed."))
        v = _version_of(a, str(req.hash or "").strip())
        if v is None:
            raise HTTPException(status_code=400, detail=(
                "No version of this agreement has the hash named, so no execution was recorded. Name the version "
                "that was signed."))
        a["executed"] = {"entered_by": who, "entered_at": _now(), "version": v.get("version"), "hash": v.get("hash"),
                         "signed_on": when, "evidence": evidence, "formalities_met": met}
    return _fact(aid, user, _record)


@router.post("/{aid}/in-force")
async def in_force(aid: str, req: InForceRequest, user: dict | None = Depends(get_current_user)):
    """A person's entry that the agreement is in force, from a date, and on what basis, as they state it."""
    _person(user)
    _only(req, "That it is in force is entered with the date it is in force from and on what basis;")
    when = _date(req.from_date, "The date it is in force from")
    basis = _text(req.basis, "What puts it in force", "basis")

    def _record(a, who):
        _not_after_end(a, "that it is in force")
        inf = a.get("in_force")
        if inf:
            raise HTTPException(status_code=409, detail=(
                f"That it is in force is already recorded, from {inf.get('from')}, entered by {inf.get('entered_by')}, "
                f"so nothing was changed."))
        a["in_force"] = {"entered_by": who, "entered_at": _now(), "from": when, "basis": basis}
    return _fact(aid, user, _record)


@router.post("/{aid}/ended")
async def ended(aid: str, req: EndedRequest, user: dict | None = Depends(get_current_user)):
    """A person's entry that the agreement ended, on a date, and how, as they state it."""
    _person(user)
    _only(req, "An end is entered with the date it ended and how;")
    when = _date(req.on, "The date it ended")
    how = _text(req.how, "How it ended", "how")

    def _record(a, who):
        _not_after_end(a, "another end")
        for fact, key, said in (("executed", "signed_on", "it was signed"), ("in_force", "from", "it is in force from")):
            earlier = (a.get(fact) or {}).get(key)
            if earlier and when < earlier:
                raise HTTPException(status_code=400, detail=(
                    f"The end entered ({when}) is before the date {said} ({earlier}), as recorded, so no end was "
                    f"recorded."))
        a["ended"] = {"entered_by": who, "entered_at": _now(), "on": when, "how": how}
    return _fact(aid, user, _record)


@router.post("/{aid}/signatories")
async def add_signatory(aid: str, req: SignatoryRequest, user: dict | None = Depends(get_current_user)):
    """Clause 1: a signatory for one of the agreement's parties, with their authority as stated and by whom. The
    platform does not verify it, and the record says so."""
    _person(user)
    _only(req, "A signatory is entered with the party they sign for, their name, their capacity, their authority as "
               "stated and who stated it;")
    name = _text(req.name, "The signatory's name", "name")
    capacity = _text(req.capacity, "The capacity they sign in", "capacity")
    authority = _text(req.authority_as_stated, "Their authority, as stated", "authority_as_stated")
    stated_by = _text(req.stated_by, "Who stated that authority", "stated_by")

    def _record(a, who):
        _not_after_end(a, "a signatory")
        pid = str(req.party_id or "").strip()
        slot = next((p for p in a.get("parties") or [] if p.get("party_id") == pid), None)
        if slot is None:
            raise HTTPException(status_code=400, detail=(
                f"'{pid or 'nothing'}' is not a party to this agreement, so no signatory was recorded."))
        slot.setdefault("signatories", []).append({
            "name": name, "capacity": capacity, "authority_as_stated": authority, "stated_by": stated_by,
            "recorded_by": who, "recorded_at": _now()})
    return _fact(aid, user, _record)


@router.post("/{aid}/obligations")
async def add_obligation(aid: str, req: ObligationRequest, user: dict | None = Depends(get_current_user)):
    """Clause 3: an obligation as read from the text - who owes what to whom, under which clause, and when it falls due
    if a person entered a date. It names the clause it was read from, and waits for a person to confirm it."""
    _person(user)
    _only(req, "An obligation is entered with who owes it, to whom, what is owed, the clause it was read from and, if the "
               "text gives one, the date it falls due;")
    what = _text(req.what, "What is owed", "what_owed")
    clause = _text(req.clause, "The clause it was read from", "clause")
    due = _any_date(req.due_on, "The date it falls due") if str(req.due_on or "").strip() else None

    def _record(a, who):
        _not_after_end(a, "an obligation")
        ids = {p.get("party_id") for p in a.get("parties") or []}
        for role, pid in (("owes", req.owed_by), ("is owed", req.owed_to)):
            if str(pid or "").strip() not in ids:
                raise HTTPException(status_code=400, detail=(
                    f"Who {role} it is one of this agreement's parties; '{str(pid or '').strip() or 'nothing'}' is not "
                    f"one, so nothing was kept."))
        if str(req.owed_by).strip() == str(req.owed_to).strip():
            raise HTTPException(status_code=400, detail="A party does not owe an obligation to itself, so nothing was kept.")
        at = _now()
        a.setdefault("obligations", []).append({
            "id": f"obl-{uuid.uuid4().hex[:10]}", "owed_by": str(req.owed_by).strip(), "owed_to": str(req.owed_to).strip(),
            "what": what, "clause": clause, "due_on": due, "entered_by": who, "entered_at": at,
            **({"due_basis": f"entered by {who} at {at} from the text"} if due else {}), "confirmed": None})
    return _fact(aid, user, _record)


@router.post("/{aid}/obligations/{oid}/confirm")
async def confirm_obligation(aid: str, oid: str, req: ConfirmRequest, user: dict | None = Depends(get_current_user)):
    """Clause 3: a person confirms an obligation was read from its clause; the record names who and when."""
    _person(user)
    _only(req, "A confirmation carries nothing but itself;")

    def _record(a, who):
        _not_after_end(a, "a confirmation")
        o = next((x for x in a.get("obligations") or [] if x.get("id") == oid), None)
        if o is None:
            raise HTTPException(status_code=404, detail=f"No obligation {oid} is on this agreement.")
        if o.get("confirmed"):
            raise HTTPException(status_code=409, detail=(
                f"It is already confirmed, by {o['confirmed']['by']} at {o['confirmed']['at']}, so nothing was changed."))
        o["confirmed"] = {"by": who, "at": _now()}
    return _fact(aid, user, _record)


@router.post("/{aid}/notice")
async def enter_notice(aid: str, req: NoticeRequest, user: dict | None = Depends(get_current_user)):
    """Clause 3: the notice period as the text states it and the clause it was read from; an earlier entry is kept.
    With none entered, the record says the notice period is not known."""
    _person(user)
    _only(req, "The notice period is entered as the text states it, with the clause it was read from;")
    as_stated = _text(req.as_stated, "The notice period, as the text states it", "notice")
    clause = _text(req.clause, "The clause it was read from", "clause")

    def _record(a, who):
        _not_after_end(a, "a notice period")
        if a.get("notice"):
            a.setdefault("notice_history", []).append(a["notice"])
        a["notice"] = {"as_stated": as_stated, "clause": clause, "entered_by": who, "entered_at": _now()}
    return _fact(aid, user, _record)


#  W1810 (P5.18 clause 5) - PREMISES: THE RIGHT TO OCCUPY AS THE DOCUMENT STATES IT. A premises record on an agreement
#  holds the kind (licence or lease, or "not stated"), the term, a break, repair, insurance, consent for use and consent
#  for alteration, each as a person entered it from the document, against the clause it was read from, with who and
#  when. Nothing is inferred: a term the person did not enter does not appear, a date is only as the person typed it,
#  and nothing here decides whether an arrangement is a licence or a lease. An approval names the premises record's
#  hash beside the text's, so a change to the premises ends it. The statute on renewal is a row of the register of
#  sources, shown as it was read beside the row of the review under way; this platform states no renewal right.
PREMISES_FIELDS = ("kind", "term", "break", "repair", "insurance", "consent_for_use", "consent_for_alteration")
PREMISES_NAMES = {"kind": "Licence or lease", "term": "The term", "break": "A break", "repair": "Repair",
                  "insurance": "Insurance", "consent_for_use": "Consent for use",
                  "consent_for_alteration": "Consent for alteration"}
PREMISES_KINDS = ("licence", "lease", "not stated")
PREMISES_NONE = "No premises record is entered: nothing about a right to occupy is recorded on this agreement."
PREMISES_NOT_ENTERED = "Not entered from the document."
PREMISES_BASIS = ("Each term is as a person entered it from the document, against the clause it was read from: nothing "
                  "is inferred from another term, no date is computed, and this platform does not decide whether this "
                  "is a licence or a lease.")
RENEWAL_ROWS = ("lta-1954-part-2", "lawcom-business-tenancies-renewal")
NO_RENEWAL_RIGHT = ("This platform states no renewal right for anyone, and does not decide whether the statute applies "
                    "to this agreement. The statute's row and the row of the review under way are shown as they were "
                    "read.")
LIMITS.update({"premises_term": 1000})


def _register_rows(ids) -> dict:
    """W1810 - rows of the register of sources by id, each as it was read, with whether it was read within the
    register's review window; said in words when the register or a row cannot be read."""
    from agentic_core.api.assets import _sources_register
    register, review_days = _sources_register()
    if register is None:
        return {"rows": [], "said": "The register of sources could not be read, so no source is shown."}
    today, rows = _today(), []
    for sid in ids:
        r = register.get(sid)
        if r is None:
            rows.append({"id": sid, "said": "This row is not in the register of sources."})
            continue
        try:
            fresh = (today - date.fromisoformat(str(r.get("read_on")))).days <= review_days
        except ValueError:
            fresh = False
        rows.append({**{k: r.get(k) for k in ("id", "names", "kind", "nation", "page", "read_on", "read_by", "says",
                                             "not_read")},
                     "stands": r.get("status"),   # the register's own marking of the row: current, replaced, ...
                     "recently_checked": fresh,
                     **({} if fresh else {"checked_basis": f"read more than {review_days} days ago, and not since"})})
    return {"rows": rows}


def _premises_hash(fields: dict) -> str:
    import json
    return _hash(json.dumps({k: [fields[k]["as_stated"], fields[k]["clause"]] for k in sorted(fields)},
                            ensure_ascii=False, sort_keys=True))


def _premises(a: dict) -> dict:
    p = a.get("premises")
    if not p:
        return {"recorded": False, "said": PREMISES_NONE, "names": PREMISES_NAMES}
    fields = p.get("fields") or {}
    return {"recorded": True, "version": p.get("version"), "hash": p.get("hash"),
            "terms": {k: fields[k] for k in PREMISES_FIELDS if k in fields},
            "not_entered": [k for k in PREMISES_FIELDS if k not in fields], "not_entered_said": PREMISES_NOT_ENTERED,
            "names": PREMISES_NAMES, "history": a.get("premises_history") or [], "basis": PREMISES_BASIS,
            "renewal": {**_register_rows(RENEWAL_ROWS), "basis": NO_RENEWAL_RIGHT}}


class PremisesRequest(_Asked):
    """Each term is a field of its own name (a break is 'break'), so the terms are read from what was sent."""
    from_hash: Optional[str] = None


def _premises_terms(req: PremisesRequest) -> dict:
    """The terms a request gives, each {as_stated, clause}: a term with no clause is refused, the kind is a licence, a
    lease or 'not stated' as the document states it, and anything else sent is refused by name."""
    given = dict(req.model_extra or {})
    unknown = sorted(k for k in given if k not in PREMISES_FIELDS)
    if unknown:
        raise HTTPException(status_code=400, detail=(
            f"A premises record holds {', '.join(PREMISES_FIELDS)}, each as the document states it with the clause it "
            f"was read from; {', '.join(repr(k) for k in unknown)} {'is' if len(unknown) == 1 else 'are'} not part of "
            f"it, so nothing was kept."))
    if not given:
        raise HTTPException(status_code=400, detail=(
            "No term was given: a premises record holds the terms as the document states them, each with the clause it "
            "was read from, so nothing was kept."))
    out = {}
    for k in PREMISES_FIELDS:
        if k not in given:
            continue
        v = given[k]
        name = PREMISES_NAMES[k]
        if not isinstance(v, dict) or set(v) - {"as_stated", "clause"}:
            raise HTTPException(status_code=400, detail=(
                f"{name} is entered as the document states it ('as_stated') and the clause it was read from "
                f"('clause') only, so nothing was kept."))
        words = _text(v.get("as_stated"), f"{name}, as the document states it", "premises_term")
        clause = _text(v.get("clause"), f"The clause {name.lower()} was read from", "clause")
        if k == "kind":
            words = words.lower()
            if words not in PREMISES_KINDS:
                raise HTTPException(status_code=400, detail=(
                    f"As the document states it, the right to occupy is a licence ('licence'), a lease ('lease') or "
                    f"'not stated'; '{words}' is none of them, so nothing was kept. This platform does not decide "
                    f"which it is."))
        out[k] = {"as_stated": words, "clause": clause}
    return out


def _put_premises(a: dict, who: str, fields: dict, *, first: bool) -> None:
    """Keep the premises record, the earlier one in its history; an approval of the agreement ends, with why, when
    the premises it named are not these."""
    at = _now()
    old = a.get("premises")
    if old:
        a.setdefault("premises_history", []).append(old)
    n = int((old or {}).get("version") or 0) + 1
    h = _premises_hash(fields)
    a["premises"] = {"version": n, "hash": h, "fields": fields, "entered_by": who, "entered_at": at}
    ap = a.get("approval")
    #  M32 review: once the execution is recorded, the approval is of the executed version, whose text is never changed
    #  here; a premises record entered or corrected after that is the person's reading of the signed document, kept
    #  with its history, and does not end the approval the execution followed (the approval keeps the hash it named)
    if ap and ap.get("premises_hash") != h and not a.get("executed"):
        a.setdefault("approvals_ended", []).append({
            **ap, "ended_at": at, "ended_by": who,
            "ended_because": (f"a premises record was entered (version 1, {h}) after version {ap.get('version')} of "
                              f"the text was approved" if first else
                              f"the premises record changed: its version {n} ({h}) replaced the version approved "
                              f"({ap.get('premises_hash')})")})
        a["approval"] = None


@router.post("/{aid}/premises")
async def enter_premises(aid: str, req: PremisesRequest, user: dict | None = Depends(get_current_user)):
    """W1810 (P5.18 clause 5): the right to occupy as the document states it, each term against its clause, with who
    and when. Nothing is inferred and no renewal right is stated."""
    _person(user)
    if req.from_hash is not None:
        raise HTTPException(status_code=400, detail=(
            "A first premises record is entered without a hash; a change to one is sent with PUT and the hash of the "
            "record it changes, so nothing was kept."))
    given = _premises_terms(req)

    def _record(a, who):
        _not_after_end(a, "a premises record")
        p = a.get("premises")
        if p:
            raise HTTPException(status_code=409, detail=(
                f"A premises record is already entered (version {p.get('version')}, {p.get('hash')}); a change is sent "
                f"with PUT and that hash, so nothing was changed."))
        stamp = {"entered_by": who, "entered_at": _now()}
        _put_premises(a, who, {k: {**v, **stamp} for k, v in given.items()}, first=True)
    return _fact(aid, user, _record)


@router.put("/{aid}/premises")
async def change_premises(aid: str, req: PremisesRequest, user: dict | None = Depends(get_current_user)):
    """W1810: a change to the premises record, made from its hash: each term given replaces that term, with who and
    when; the terms not given stay as entered; the record it replaces is kept in its history."""
    _person(user)
    given = _premises_terms(req)

    def _record(a, who):
        _not_after_end(a, "a change to its premises record")
        p = a.get("premises")
        if not p:
            raise HTTPException(status_code=409, detail=(
                "No premises record is entered on this agreement yet; the first one is entered with POST, so nothing "
                "was changed."))
        if str(req.from_hash or "").strip() != p.get("hash"):
            raise HTTPException(status_code=409, detail=(
                f"The premises record is now version {p.get('version')} ({p.get('hash')}), not the version this change "
                f"was made from, so nothing was changed. Read it again and change that."))
        fields = {k: dict(v) for k, v in (p.get("fields") or {}).items()}
        stamp = {"entered_by": who, "entered_at": _now()}
        for k, v in given.items():
            fields[k] = {**v, **stamp}
        if _premises_hash(fields) == p.get("hash"):
            raise HTTPException(status_code=400, detail=(
                f"The terms given are version {p.get('version')} of the premises record as it stands, so nothing was "
                f"changed."))
        _put_premises(a, who, fields, first=False)
    return _fact(aid, user, _record)


#  W1811 (P5.18 clause 6) - EQUIPMENT ARRANGEMENTS AS THE DOCUMENT STATES THEM. An arrangement on an agreement holds
#  its kind (purchase, hire, lease, hire-purchase, a service subscription, or "not stated"), who owns, possesses,
#  maintains and insures the equipment, what is returned and when, each as a person entered it against the clause it
#  was read from, with who and when. The supplier's own label is kept as a label and is never mapped to a treatment.
#  The accounting treatment is never inferred here: it is handed to the entity's money item (P5.9), with the reporting
#  regime as the person states it, beside the FRS 102 review's row as it was read. Where an asset record exists the
#  arrangement names it, and the asset's record names the arrangement; nothing of the asset's six facts changes.
EQUIPMENT_FIELDS = ("kind", "owns", "possesses", "maintains", "insures", "returned", "returned_when")
EQUIPMENT_NAMES = {"kind": "Purchase, hire, lease, hire-purchase or a service subscription", "owns": "Who owns it",
                   "possesses": "Who possesses it", "maintains": "Who maintains it", "insures": "Who insures it",
                   "returned": "What is returned", "returned_when": "When it is returned"}
EQUIPMENT_KINDS = ("purchase", "hire", "lease", "hire-purchase", "service subscription", "not stated")
EQUIPMENT_NONE = "No equipment arrangement is entered on this agreement."
EQUIPMENT_BASIS = ("Each term is as a person entered it from the document, against the clause it was read from: nothing "
                   "is inferred from another term or from the supplier's label, no date is computed, and this platform "
                   "decides no kind for anyone.")
SUPPLIER_LABEL_BASIS = ("The supplier's own name for the arrangement, kept as a label: it is not the kind the document "
                        "states, and no treatment is read from it.")
NO_SUPPLIER_LABEL = "No supplier's label is entered."
HAND_OFF = "not inferred: handed to the entity's money item (P5.9)"
HAND_OFF_BASIS = ("The accounting treatment is not stated here, and never inferred from the kind or the supplier's label: "
                  "it is the entity's money item's to assess (P5.9), on the reporting regime the person states. No tax "
                  "or accounting outcome is stated.")
HAND_OFF_LISTED_AS = "declared, not assessed"
REGIME_NOT_STATED = "The reporting regime is not stated."
TREATMENT_NOT_ENTERED = ("The accounting treatment is not entered here and never inferred from the supplier's label: it "
                         "is handed to the entity's money item (P5.9), with the reporting regime as the person states "
                         "it, so nothing was kept.")
NO_ASSET = "No asset record is named."
HAND_OFF_ROWS = ("frc-frs-102-periodic-review-2024",)
LIMITS.update({"equipment_term": 1000, "reporting_regime": 300, "asset_id": 40})


class EquipmentRequest(_Asked):
    """Each term is a field of its own name, read from what was sent, beside the label, the regime and the asset."""
    from_hash: Optional[str] = None
    supplier_label: Optional[Any] = None
    reporting_regime: Optional[str] = None
    asset_id: Optional[str] = None


def _stated(v, name: str, key: str) -> dict:
    if not isinstance(v, dict) or set(v) - {"as_stated", "clause"}:
        raise HTTPException(status_code=400, detail=(
            f"{name} is entered as the document states it ('as_stated') and the clause it was read from ('clause') "
            f"only, so nothing was kept."))
    words = _text(v.get("as_stated"), f"{name}, as the document states it", key)
    clause = _text(v.get("clause"), f"The clause for {name[0].lower() + name[1:]}", "clause")
    return {"as_stated": words, "clause": clause}


def _equipment_terms(req: EquipmentRequest) -> dict:
    """The terms a request gives, each {as_stated, clause}; a treatment is refused with the hand-off's reason, and
    anything else not part of an arrangement is refused by name."""
    given = dict(req.model_extra or {})
    if any(k in given for k in ("accounting_treatment", "treatment")):
        raise HTTPException(status_code=400, detail=TREATMENT_NOT_ENTERED)
    unknown = sorted(k for k in given if k not in EQUIPMENT_FIELDS)
    if unknown:
        raise HTTPException(status_code=400, detail=(
            f"An equipment arrangement holds {', '.join(EQUIPMENT_FIELDS)}, each as the document states it with the "
            f"clause it was read from, the supplier's label, the reporting regime as stated and the asset record it "
            f"names; {', '.join(repr(k) for k in unknown)} {'is' if len(unknown) == 1 else 'are'} not part of it, so "
            f"nothing was kept."))
    out = {}
    for k in EQUIPMENT_FIELDS:
        if k not in given:
            continue
        t = _stated(given[k], EQUIPMENT_NAMES[k], "equipment_term")
        if k == "kind":
            t["as_stated"] = t["as_stated"].lower()
            if t["as_stated"] not in EQUIPMENT_KINDS:
                raise HTTPException(status_code=400, detail=(
                    f"As the document states it, the arrangement is {', '.join(repr(x) for x in EQUIPMENT_KINDS[:-1])} "
                    f"or 'not stated'; '{t['as_stated']}' is none of them, so nothing was kept. This platform decides "
                    f"no kind, and reads none from the supplier's label."))
        out[k] = t
    return out


def _asset_named(value, a: dict, user) -> Optional[str]:
    """An asset record of the agreement's own maker that this caller reaches, or None when none is named."""
    s = str(value or "").strip()
    if not s:
        return None
    _text(s, "The asset record's id", "asset_id")
    from agentic_core.api.assets import ASSETS
    x = next((r for r in _read(ASSETS) if r.get("id") == s), None)
    if x is None or not _reaches(user, x) or x.get("owner") != a.get("owner"):
        raise HTTPException(status_code=400, detail=(
            f"An arrangement names an asset record of this agreement's maker; '{s}' is not one, so nothing was kept."))
    return s


def _equipment_hash(e: dict) -> str:
    import json
    terms = e.get("terms") or {}
    label = e.get("supplier_label") or {}
    return _hash(json.dumps({"terms": {k: [terms[k]["as_stated"], terms[k]["clause"]] for k in sorted(terms)},
                             "supplier_label": [label.get("as_stated"), label.get("clause")] if label else None,
                             "reporting_regime": (e.get("reporting_regime") or {}).get("as_stated"),
                             "asset_id": e.get("asset_id")}, ensure_ascii=False, sort_keys=True))


def _equipment(a: dict) -> dict:
    rows = a.get("equipment") or []
    assets = None
    if any(e.get("asset_id") for e in rows):
        try:
            from agentic_core.api.assets import ASSETS
            assets = {x["id"]: x for x in _read(ASSETS)}
        except HTTPException as ex:
            assets = ex.detail
    hand_rows = _register_rows(HAND_OFF_ROWS) if rows else None
    out = []
    for e in rows:
        terms = e.get("terms") or {}
        aid = e.get("asset_id")
        if not aid:
            asset = {"asset_id": None, "said": NO_ASSET}
        elif isinstance(assets, str):
            asset = {"asset_id": aid, "said": f"The asset store could not be read: {assets}"}
        else:
            x = (assets or {}).get(aid)
            asset = {"asset_id": aid, "what": x.get("what")} if x else {
                "asset_id": aid, "said": "This asset record is not in the asset store."}
        regime = e.get("reporting_regime")
        out.append({
            "id": e.get("id"), "version": e.get("version"), "hash": e.get("hash"),
            "terms": {k: terms[k] for k in EQUIPMENT_FIELDS if k in terms},
            "not_entered": [k for k in EQUIPMENT_FIELDS if k not in terms], "not_entered_said": PREMISES_NOT_ENTERED,
            "supplier_label": ({**e["supplier_label"], "basis": SUPPLIER_LABEL_BASIS} if e.get("supplier_label")
                               else {"said": NO_SUPPLIER_LABEL}),
            "asset": asset,
            "hand_off": {"accounting_treatment": HAND_OFF, "listed_as": HAND_OFF_LISTED_AS,
                         "reporting_regime": dict(regime) if regime else {"said": REGIME_NOT_STATED},
                         **hand_rows, "basis": HAND_OFF_BASIS},
            "entered_by": e.get("entered_by"), "entered_at": e.get("entered_at"), "history": e.get("history") or []})
    return {"arrangements": out, "names": EQUIPMENT_NAMES, "basis": EQUIPMENT_BASIS,
            **({} if out else {"said": EQUIPMENT_NONE})}


def arrangements_naming(asset: dict, agreements: list) -> List[dict]:
    """W1811 - the equipment arrangements that name this asset record, on agreements of the asset's own maker: read
    by the asset's record, which changes nothing else."""
    out = []
    for g in agreements:
        if g.get("owner") != asset.get("owner"):
            continue
        for e in g.get("equipment") or []:
            if e.get("asset_id") == asset.get("id"):
                out.append({"agreement_id": g.get("id"), "agreement_title": g.get("title"), "arrangement_id": e.get("id"),
                            "kind": ((e.get("terms") or {}).get("kind") or {}).get("as_stated")})
    return out


def _regime(value, who: str, at: str) -> Optional[dict]:
    s = _text(value, "The reporting regime, as the person states it", "reporting_regime", required=False)
    return {"as_stated": s, "entered_by": who, "entered_at": at} if s else None


@router.post("/{aid}/equipment")
async def enter_equipment(aid: str, req: EquipmentRequest, user: dict | None = Depends(get_current_user)):
    """W1811 (P5.18 clause 6): an equipment arrangement as the document states it, each term against its clause, with
    the supplier's label kept as a label and the accounting treatment handed to the entity's money item."""
    _person(user)
    if req.from_hash is not None:
        raise HTTPException(status_code=400, detail=(
            "A new arrangement is entered without a hash; a change to one is sent with PUT to its id and the hash of "
            "the version it changes, so nothing was kept."))
    terms = _equipment_terms(req)
    if not terms:
        raise HTTPException(status_code=400, detail=(
            "No term was given: an arrangement holds the terms as the document states them, each with the clause it "
            "was read from, so nothing was kept."))
    label = _stated(req.supplier_label, "The supplier's label", "equipment_term") if req.supplier_label is not None else None

    def _record(a, who):
        _not_after_end(a, "an equipment arrangement")
        at = _now()
        stamp = {"entered_by": who, "entered_at": at}
        e = {"id": f"eqa-{uuid.uuid4().hex[:10]}", "version": 1,
             "terms": {k: {**v, **stamp} for k, v in terms.items()},
             "supplier_label": {**label, **stamp} if label else None,
             "reporting_regime": _regime(req.reporting_regime, who, at),
             "asset_id": _asset_named(req.asset_id, a, user), **stamp}
        e["hash"] = _equipment_hash(e)
        a.setdefault("equipment", []).append(e)
        _end_approval_for_arrangement(a, who, at, e["id"], e["hash"], first=True)   # W1975 (F05)
    return _fact(aid, user, _record)


@router.put("/{aid}/equipment/{eid}")
async def change_equipment(aid: str, eid: str, req: EquipmentRequest, user: dict | None = Depends(get_current_user)):
    """W1811: a change to one arrangement, made from its hash: each term, the label, the regime or the asset given
    replaces what it names, with who and when; what is not given stays as entered; the version replaced is kept."""
    _person(user)
    terms = _equipment_terms(req)
    label = _stated(req.supplier_label, "The supplier's label", "equipment_term") if req.supplier_label is not None else None

    def _record(a, who):
        _not_after_end(a, "a change to an equipment arrangement")
        e = next((x for x in a.get("equipment") or [] if x.get("id") == eid), None)
        if e is None:
            raise HTTPException(status_code=404, detail=f"No equipment arrangement {eid} is on this agreement.")
        if str(req.from_hash or "").strip() != e.get("hash"):
            raise HTTPException(status_code=409, detail=(
                f"The arrangement is now version {e.get('version')} ({e.get('hash')}), not the version this change was "
                f"made from, so nothing was changed. Read it again and change that."))
        at = _now()
        stamp = {"entered_by": who, "entered_at": at}
        new = {k: (dict(v) if isinstance(v, dict) else v) for k, v in e.items() if k != "history"}
        new["terms"] = {**{k: dict(v) for k, v in (e.get("terms") or {}).items()},
                        **{k: {**v, **stamp} for k, v in terms.items()}}
        if label:
            new["supplier_label"] = {**label, **stamp}
        if req.reporting_regime is not None:
            new["reporting_regime"] = _regime(req.reporting_regime, who, at)
        if req.asset_id is not None:
            new["asset_id"] = _asset_named(req.asset_id, a, user)
        h = _equipment_hash(new)
        if h == e.get("hash"):
            raise HTTPException(status_code=400, detail=(
                f"What was given is version {e.get('version')} of the arrangement as it stands, so nothing was changed."))
        history = list(e.get("history") or [])
        history.append({k: v for k, v in e.items() if k != "history"})
        e.clear()
        e.update({**new, "version": int(new.get("version") or 0) + 1, "hash": h, "history": history})
        _end_approval_for_arrangement(a, who, at, eid, h, first=False)   # W1975 (F05)
    return _fact(aid, user, _record)


def falling_due(user, within_days: int) -> dict:
    """W1085 - what on this person's agreement records waits on a person: an obligation falling due within the window
    or past its date, and an obligation no person has confirmed. Read by the one list of what waits on a person."""
    today = _today()
    items = []
    for a in _read(AGREEMENTS):
        if not _yours(user, a) or a.get("ended"):   # W1087 - its maker's, never an administrator's reach
            continue
        #  G149 (FU-3046) - the current text reviewed and not approved waits on its maker's approval; a draft no person
        #  has reviewed is work in progress and waits on nobody
        cur = _current(a)
        if not a.get("approval") and not a.get("executed") and any(r.get("hash") == cur.get("hash") for r in a.get("reviews") or []):
            items.append({"agreement_id": a["id"], "agreement_title": a.get("title"), "obligation_id": None,
                          "what": "its current text", "clause": None, "due_on": None, "confirmed": None,
                          "kind": "approval", "said": UNAPPROVED})
        for o in a.get("obligations") or []:
            base = {"agreement_id": a["id"], "agreement_title": a.get("title"), "obligation_id": o["id"],
                    "what": o.get("what"), "clause": o.get("clause"), "due_on": o.get("due_on"),
                    "confirmed": bool(o.get("confirmed"))}
            if o.get("due_on"):
                days = (date.fromisoformat(o["due_on"]) - today).days
                if days <= within_days:
                    items.append({**base, "kind": "falls_due", "days": days,
                                  "said": (f"falls due in {days} day{'s' if days != 1 else ''}" if days > 0 else
                                           "falls due today" if days == 0 else
                                           f"fell due {-days} day{'s' if days != -1 else ''} ago")})
            if not o.get("confirmed"):
                items.append({**base, "kind": "unconfirmed", "said": UNCONFIRMED})
    items.sort(key=lambda x: (x["kind"] != "falls_due", x.get("days") if x.get("days") is not None else 10 ** 6))
    return {"items": items, "within_days": within_days}


# ══ BM-11 (W3112, merged round G38; P16.14) - AGREEMENTS IMPORTED BY A MIGRATION ════════════════════════════════════
#  An established business's agreements arrive through this writer only (migration/assimilate.py), kept as every
#  agreement here is: for a signed-in person (NOT_KEPT with sign-in off), the mandate's representative as its maker, the
#  customer business it concerns (concerns_entity, so an administrator reaches it only under a grant: owner_ids
#  CUSTOMER_STORES), its text as version 1 with its hash and "drafted" as the import. Its parties are AS STATED by the
#  source (parties_as_stated): no party record is made and none is checked against a register; no review, approval,
#  execution or force is imported as a fact of this platform. An upsert by its Workstation id.
def imported_agreement_id(ws_id: str) -> str:
    return "agr-" + hashlib.sha256(str(ws_id).encode("utf-8")).hexdigest()[:10]


def import_agreement(user: Any, vsb_id: str, ws_id: str, title: Any, text: Any, parties_as_stated: List[str], *,
                     at: str, mandate_id: str, source_ref: str) -> dict:
    who = _person(user)
    t = _text(title, "The agreement's title", "title")
    body = _text(text, "The agreement's text", "text")
    aid = imported_agreement_id(ws_id)
    h = _hash(body)
    a = {"id": aid, "owner": who, "title": t, "parties": [],
         "parties_as_stated": [str(p)[:LIMITS["name"]] for p in parties_as_stated][:20],
         "versions": [{"version": 1, "hash": h, "text": body, "by": "imported", "at": at}],
         "drafted": {"by": "imported from the business's own records", "at": at, "version": 1, "hash": h},
         "reviews": [], "approval": None, "approvals_ended": [], "executed": None, "in_force": None, "ended": None,
         "concerns_entity": vsb_id, "imported": True, "ws_id": ws_id, "source_ref": source_ref,
         "mandate_id": mandate_id}
    _oi2707.stamp(a, "owner", user)

    def change(rows: list) -> dict:
        old = next((r for r in rows if r.get("id") == aid), None)
        if old is None:
            rows.append(a)
            return a
        return old
    return _mutate(AGREEMENTS, change)


def tombstone_imported(ws_ids: List[str], tomb: dict) -> int:
    """One data subject's erasure: an imported agreement naming them (as its record, or among its parties as stated
    by Workstation id) keeps its place; the subject's references are given the tombstone."""
    want = set(ws_ids)
    out = {"n": 0}

    def change(rows: list) -> None:
        for r in rows:
            if not r.get("imported"):
                continue
            was = list(r.get("parties_as_stated") or [])
            r["parties_as_stated"] = ["[erased]" if p in want else p for p in was]
            out["n"] += sum(1 for p in was if p in want)
            if r.get("ws_id") in want and not r.get("erased"):
                r.update({"erased": True, "tombstone": dict(tomb), "title": "[erased]"})
                for v in r.get("versions") or []:
                    v.update({"text": None, "erased": True})
                out["n"] += 1
    if not _path(AGREEMENTS).exists():
        return 0
    _mutate(AGREEMENTS, change)
    return out["n"]

