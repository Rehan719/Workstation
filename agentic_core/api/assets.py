"""P5.19 clauses 1, 2, 4 and 5 (W1082, FU-1078) - PHYSICAL ASSETS AS RECORDS AND EVIDENCE: NOTHING IS CONNECTED AND
NOTHING IS CONTROLLED.

Measured first (W711): no record of a physical asset existed; the devices and telemetry the integration surface lists
are labelled simulated, and a digital twin is a text specification.

CLAUSE 1 - AN ASSET RECORD for a physical thing (a vehicle, a robot, a drone, a laboratory instrument), holding what
it is as a person entered it, who owns it, who possesses it and the agreement record it is held under. Owner and
possessor are party records (agentic_core/api/agreements.py), so an entity of this platform is never either.

CLAUSE 2 - SIX FACTS THAT ARE NEVER MERGED: the right to use it; the permission of the place it would be used in; the
maker's evidence of conformity; the user's own safety evidence (assessment, training, inspection and maintenance);
insurance; and a named person's declaration that it is ready. Each is evidence a person attached, with who, when and
when it lapses; a fact with nothing attached reads "not evidenced"; no score, percentage or single word of readiness
is computed from them. The agreement an asset is held under is never read as any of the six: a lease is not
permission to operate.

CLAUSE 4 - NOTHING IS CONTROLLED: nothing here connects to a device, sends it a command or takes in its telemetry, and
no twin or simulation is offered as evidence of safety.

CLAUSE 5 - A LAPSE IS A CHANGE OF STATE: evidence past its date reads lapsed, and a declaration of readiness resting on
evidence that has lapsed reads withdrawn until a person declares again.

Safety evidence is a competent person's: it is recorded here, never judged. Kept only for a signed-in person, as the
agreement records are: an asset record names who owns and possesses it, real persons and registered bodies.
"""
import uuid
from datetime import date
from typing import Any, List, Optional

from fastapi import APIRouter, Body, Depends, HTTPException

from agentic_core.api.agreements import (AGREEMENTS, NOT_AN_ENTITY, PARTIES, _Asked, _entity_named, _mutate, _now,
                                         _only, _reaches, _read, _today, arrangements_naming,
                                         concerns_entity, concerns_entity_of, concerns_said)   # W1751 (FU-1973)
from agentic_core.auth.core import auth_enabled, get_current_user

router = APIRouter(prefix="/api/v1/assets", tags=["assets"])

ASSETS = "assets.json"
KINDS = ("vehicle", "robot", "drone", "laboratory_instrument", "other")
FACTS = ("right_to_use", "place_permission", "maker_conformity", "user_safety", "insurance", "readiness")
FACT_NAMES = {
    "right_to_use": "the right to use it",
    "place_permission": "the permission of the place it would be used in",
    "maker_conformity": "the maker's evidence of conformity",
    "user_safety": "the user's own safety evidence (assessment, training, inspection and maintenance)",
    "insurance": "insurance",
    "readiness": "a named person's declaration that it is ready",
}
NOT_KEPT = ("Nothing is kept here before sign-in: an asset record names who owns and who possesses it, real persons "
            "and registered bodies, and the Owner's ruling of 2026-10-12 builds after sign-in anything that keeps "
            "something about a person. Sign-in is the Owner's switch.")
NOT_EVIDENCED = "not evidenced"
NOT_CONTROLLED = ("Nothing here connects to it, sends it a command or takes in anything from it: it is a record, and "
                  "no twin or simulation is evidence of its safety.")
NOT_JUDGED = ("Each piece of evidence is recorded as the person attached it; this platform judges none of it, and "
              "computes no score and no single word of readiness from the six.")
AGREEMENT_IS_NOT_PERMISSION = ("The agreement it is held under is recorded as stated. It is not, of itself, evidence "
                               "of the right to use it or of any place's permission to use it there.")
LIMITS_EXTRA = {"what": 300, "evidence": 500, "named_person": 200}

#  W1084 (P5.19 clause 3) - WHICH RULES APPLY, AS SOURCES. Where it would be used is a person's entry; the regime for
#  that use is the rows of the register of sources (docs/SOURCES.json) named here by id, each shown as it was read:
#  what it says, on what date, by whom and what was not read. Nothing here says whether the law permits the use.
USES = ("workplace", "road", "footway", "air", "elsewhere")
USE_NAMES = {"workplace": "in a workplace", "road": "on a road", "footway": "on a public footway",
             "air": "in the air", "elsewhere": "somewhere else"}
RULE_ROWS = {
    "workplace": ("hse-puwer-overview", "si-2026-867-machinery"),
    "road": ("si-2026-439-av-passenger-permits", "av-act-implementation-programme"),
    "footway": (),
    "air": ("caa-drone-requirements",),
    "elsewhere": (),
}
NO_PERMITTING_SOURCE = "No source permitting this use was found."
NO_SOURCE_READ = "No source has been read for a use somewhere else, so no regime is shown for it."
USE_NOT_ENTERED = "Where it would be used is not entered, so no regime is shown."
RULES_BASIS = ("These are the rows of the register of sources for this use, each as it was read: what it says, on "
               "what date, by whom, and what was not read. Nothing here says whether the law permits this use, and "
               "no row is a permission.")


def _sources_register():
    """The register of sources by id, and its review window; (None, None) when it cannot be read."""
    import json
    from pathlib import Path
    try:
        d = json.loads((Path(__file__).resolve().parents[2] / "docs" / "SOURCES.json").read_text(encoding="utf-8"))
        return {str(r["id"]): r for r in d["rows"] if isinstance(r, dict) and r.get("id")}, int(d.get("review_days") or 90)
    except (OSError, ValueError, KeyError, TypeError):
        return None, None


def _rules(a: dict) -> dict:
    use = a.get("use")
    out = {"use": use, "use_name": USE_NAMES.get(use) if use else None, "rows": [], "basis": RULES_BASIS}
    if not use:
        return {**out, "said": USE_NOT_ENTERED}
    if use == "footway":
        return {**out, "said": NO_PERMITTING_SOURCE}
    if use == "elsewhere":
        return {**out, "said": NO_SOURCE_READ}
    register, review_days = _sources_register()
    if register is None:
        return {**out, "said": "The register of sources could not be read, so no regime is shown."}
    today = _today()
    rows = []
    for sid in RULE_ROWS[use]:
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
    return {**out, "rows": rows}


def _person(user) -> str:
    if not auth_enabled():
        raise HTTPException(status_code=403, detail=NOT_KEPT)
    if not isinstance(user, dict) or not user.get("username"):
        raise HTTPException(status_code=403, detail="No signed-in person is on this call, so nothing was kept.")
    return str(user["username"])


def _short(value, what: str, key: str, required: bool = True) -> Optional[str]:
    s = str(value if value is not None else "").strip()
    if not s:
        if required:
            raise HTTPException(status_code=400, detail=f"{what} is needed, and none was given, so nothing was kept.")
        return None
    if len(s) > LIMITS_EXTRA[key]:
        raise HTTPException(status_code=400, detail=(
            f"{what} is {len(s)} characters, more than the {LIMITS_EXTRA[key]} this record holds, so nothing was kept."))
    return s


def _lapse_date(value) -> str:
    """When the evidence lapses, as the person entered it: any real date, past or to come."""
    import re
    s = str(value or "").strip()
    d = None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        try:
            d = date.fromisoformat(s)
        except ValueError:
            d = None
    if d is None:
        raise HTTPException(status_code=400, detail=(
            f"When the evidence lapses must be a date written YYYY-MM-DD; '{s or 'nothing'}' is not one, so nothing "
            f"was kept. Evidence with no end of its own is entered with the date its holder would next check it."))
    return s


class AssetRequest(_Asked):
    what: str = ""
    kind: str = ""
    owned_by: str = ""
    possessed_by: str = ""
    agreement_id: str = ""
    use: str = ""   # W1084 - where it would be used
    concerns_entity: Optional[str] = None   # W1751 (FU-1973) - one of the maker's own entities, never owner or possessor


class EvidenceRequest(_Asked):
    fact: str = ""
    evidence: str = ""
    lapses_on: str = ""
    named_person: Optional[str] = None


def _lapsed(e: dict, today: date) -> bool:
    try:
        return date.fromisoformat(str(e.get("lapses_on"))) < today
    except ValueError:
        return False


def _facts(a: dict) -> List[dict]:
    """The six facts, apart, in their order; each piece of evidence says whether it has lapsed, and a declaration of
    readiness resting on evidence that has lapsed says it is withdrawn. Nothing is computed across the six."""
    today = _today()
    by_id = {e["id"]: e for e in a.get("evidence") or []}
    out = []
    for fact in FACTS:
        entries = []
        for e in a.get("evidence") or []:
            if e.get("fact") != fact:
                continue
            row = {**e, "state": "lapsed" if _lapsed(e, today) else "current"}
            if fact == "readiness":
                gone = [by_id[i] for i in e.get("rests_on") or [] if i in by_id and _lapsed(by_id[i], today)]
                if row["state"] == "current" and gone:
                    row["state"] = "withdrawn"
                    row["withdrawn_because"] = (
                        "it rests on evidence that has lapsed: " + "; ".join(
                            f"{FACT_NAMES[g['fact']]} ({g['evidence']}), lapsed on {g['lapses_on']}" for g in gone)
                        + ". It stays withdrawn until a person declares again.")
            entries.append(row)
        out.append({"fact": fact, "name": FACT_NAMES[fact], "evidence": entries,
                    **({} if entries else {"said": NOT_EVIDENCED})})
    return out


def _public(a: dict, parties: list, agreements: list) -> dict:
    p = {x["id"]: x for x in parties}
    ag = {x["id"]: x for x in agreements}

    def party(pid):
        x = p.get(pid)
        return {"party_id": pid, "name": x.get("name") if x else None, "kind": x.get("kind") if x else None,
                **({} if x else {"said": "This party's record is not in the party store."})}
    held = ag.get(a.get("agreement_id"))
    return {"id": a["id"], "what": a["what"], "kind": a["kind"], **concerns_said(a),   # W1751 (FU-1973)
            "owned_by": party(a.get("owned_by")),
            "possessed_by": party(a.get("possessed_by")),
            "held_under": {"agreement_id": a.get("agreement_id"), "title": held.get("title") if held else None,
                           **({} if held else {"said": "This agreement record is not in the agreement store."}),
                           "basis": AGREEMENT_IS_NOT_PERMISSION},
            "entered_by": a.get("entered_by"), "entered_at": a.get("entered_at"),
            "rules": {**_rules(a), "entered_by": a.get("use_entered_by"), "entered_at": a.get("use_entered_at"),
                      "history": a.get("use_history") or []},
            "facts": _facts(a), "controlled": False, "controlled_basis": NOT_CONTROLLED, "judged_basis": NOT_JUDGED,
            #  W1811 (P5.18 clause 6) - the equipment arrangements that name this record; none of the six facts is
            #  read from them
            "arrangements": arrangements_naming(a, agreements)}


def _mine(rows: list, aid: str, user) -> dict:
    a = next((r for r in rows if r.get("id") == aid), None)
    if a is None or not _reaches(user, a):
        raise HTTPException(status_code=404, detail=f"No asset record {aid} was found.")
    return a


@router.post("")
async def enter_asset(req: AssetRequest, user: dict | None = Depends(get_current_user)):
    """Clause 1: a physical thing, as a person entered it, who owns and who possesses it (party records), and the
    agreement record it is held under."""
    who = _person(user)
    _only(req, "An asset is entered by what it is, its kind, who owns it, who possesses it, the agreement it is held "
               "under and where it would be used;")
    concerns = concerns_entity(req.concerns_entity, user)       # W1751 (FU-1973) - before anything is kept
    what = _short(req.what, "What the asset is", "what")
    kind = str(req.kind or "").strip()
    if kind not in KINDS:
        raise HTTPException(status_code=400, detail=(
            f"An asset's kind is one of {', '.join(KINDS)}; '{kind or 'nothing'}' is not one, so nothing was kept."))
    use = str(req.use or "").strip()
    if use and use not in USES:
        raise HTTPException(status_code=400, detail=(
            f"Where it would be used is one of {', '.join(USES)}; '{use}' is not one, so nothing was kept."))
    mine = {p["id"]: p for p in _read(PARTIES) if _reaches(user, p)}
    for role, pid in (("owns", req.owned_by), ("possesses", req.possessed_by)):
        pid = str(pid or "").strip()
        if not pid:
            raise HTTPException(status_code=400, detail=(
                f"Nobody was named as who {role} it: that is a party record of yours, as the person or registered "
                f"body it is, so nothing was kept."))
        if pid not in mine:
            if _entity_named(pid, user):
                raise HTTPException(status_code=400, detail=NOT_AN_ENTITY.format(id=f"'{pid}'"))
            raise HTTPException(status_code=400, detail=(
                f"Who {role} it is named by a party record of yours, as the person or registered body it is; "
                f"'{pid or 'nothing'}' is not one, so nothing was kept."))
    aid = str(req.agreement_id or "").strip()
    if not aid:
        raise HTTPException(status_code=400, detail=(
            "No agreement was named: an asset is held under an agreement record of yours, so nothing was kept."))
    if not any(x.get("id") == aid and _reaches(user, x) for x in _read(AGREEMENTS)):
        raise HTTPException(status_code=400, detail=(
            f"An asset is held under an agreement record of yours; '{aid or 'nothing'}' is not one, so nothing was "
            f"kept."))
    a = {"id": f"ast-{uuid.uuid4().hex[:10]}", "owner": who, "what": what, "kind": kind,
         "owned_by": str(req.owned_by).strip(), "possessed_by": str(req.possessed_by).strip(), "agreement_id": aid,
         "entered_by": who, "entered_at": _now(), "evidence": [],
         **({"use": use, "use_entered_by": who, "use_entered_at": _now()} if use else {}),
         **({"concerns_entity": concerns} if concerns else {})}
    __import__("agentic_core.auth.owner_ids", fromlist=["stamp"]).stamp(a, "owner", user)   # W2707 - its id
    _mutate(ASSETS, lambda rows: rows.append(a))
    return _public(a, list(mine.values()), _read(AGREEMENTS))


@router.get("")
async def list_assets(concerns_entity: Optional[str] = None, user: dict | None = Depends(get_current_user)):
    """This person's asset records (an administrator: every one), each with its six facts apart. W1751 -
    `concerns_entity` lists only the records that concern that entity of the caller's."""
    if not auth_enabled():
        return {"assets": [], "kept": False, "not_kept_because": NOT_KEPT, "controlled_basis": NOT_CONTROLLED}
    parties, agreements = _read(PARTIES), _read(AGREEMENTS)
    _about = concerns_entity_of(concerns_entity, user) if concerns_entity else None
    rows = [_public(a, parties, agreements) for a in _read(ASSETS) if _reaches(user, a)
            and (_about is None or a.get("concerns_entity") == _about)]
    return {"assets": rows[::-1], "kept": True, "total": len(rows), "controlled_basis": NOT_CONTROLLED,
            "judged_basis": NOT_JUDGED}


@router.get("/{aid}")
async def read_asset(aid: str, user: dict | None = Depends(get_current_user)):
    if not auth_enabled():
        raise HTTPException(status_code=404, detail=f"No asset record {aid} was found. {NOT_KEPT}")
    return _public(_mine(_read(ASSETS), aid, user), _read(PARTIES), _read(AGREEMENTS))


@router.post("/{aid}/evidence")
async def attach_evidence(aid: str, req: EvidenceRequest, user: dict | None = Depends(get_current_user)):
    """Clause 2: one piece of evidence for one of the six facts, as a person attached it, with when it lapses. A
    declaration of readiness names the person declaring, and rests on the evidence current when it is made."""
    who = _person(user)
    _only(req, "Evidence is attached to one fact, with what it is, when it lapses and, for a declaration of readiness, "
               "the person declaring;")
    fact = str(req.fact or "").strip()
    if fact not in FACTS:
        raise HTTPException(status_code=400, detail=(
            f"Evidence is attached to one of the six facts ({', '.join(FACTS)}); '{fact or 'nothing'}' is not one, so "
            f"nothing was kept."))
    evidence = _short(req.evidence, "What the evidence is", "evidence")
    lapses = _lapse_date(req.lapses_on)
    named = _short(req.named_person, "The person declaring it ready", "named_person", required=fact == "readiness")
    if fact != "readiness" and named:
        raise HTTPException(status_code=400, detail=(
            "A named person is the declaration of readiness's; evidence for another fact is attached without one, so "
            "nothing was kept."))

    def _change(rows):
        a = _mine(rows, aid, user)
        today = _today()
        e = {"id": f"evd-{uuid.uuid4().hex[:10]}", "fact": fact, "evidence": evidence, "lapses_on": lapses,
             "attached_by": who, "attached_at": _now()}
        if fact == "readiness":
            e["named_person"] = named
            e["rests_on"] = [x["id"] for x in a.get("evidence") or []
                             if x.get("fact") != "readiness" and not _lapsed(x, today)]
        a.setdefault("evidence", []).append(e)
        return a
    a = _mutate(ASSETS, _change)
    return _public(a, _read(PARTIES), _read(AGREEMENTS))


class UseRequest(_Asked):
    use: str = ""


@router.post("/{aid}/use")
async def enter_use(aid: str, req: UseRequest, user: dict | None = Depends(get_current_user)):
    """Clause 3: where the asset would be used, as a person entered it, with who and when; an earlier entry is kept."""
    who = _person(user)
    _only(req, "Where it would be used is entered as one of the uses;")
    use = str(req.use or "").strip()
    if use not in USES:
        raise HTTPException(status_code=400, detail=(
            f"Where it would be used is one of {', '.join(USES)}; '{use or 'nothing'}' is not one, so nothing was kept."))

    def _change(rows):
        a = _mine(rows, aid, user)
        if a.get("use"):
            a.setdefault("use_history", []).append({"use": a["use"], "entered_by": a.get("use_entered_by"),
                                                    "entered_at": a.get("use_entered_at")})
        a.update(use=use, use_entered_by=who, use_entered_at=_now())
        return a
    a = _mutate(ASSETS, _change)
    return _public(a, _read(PARTIES), _read(AGREEMENTS))


def _days_to(when, today: date):
    try:
        return (date.fromisoformat(str(when)) - today).days
    except ValueError:
        return None


def lapsing(user, within_days: int) -> dict:
    """W1087 (P5.14 clause 4) - what on this person's asset records waits on a person, for the one list of what waits
    on a person. Read fact by fact, as the record draws them, and nothing computed across the six:
    - a fact whose current evidence lapses within the window: the last of it to lapse, since until then the fact is
      evidenced;
    - a fact whose evidence has all lapsed, with nothing current in its place;
    - a declaration of readiness withdrawn because what it rests on lapsed, with why, until a person declares again.
    A fact never evidenced is not on it: the asset's record says "not evidenced", and nothing there was due."""
    from agentic_core.api.agreements import _yours
    today = _today()
    items = []
    for a in _read(ASSETS):
        if not _yours(user, a):   # its maker's, never an administrator's reach
            continue
        for f in _facts(a):
            ev = f["evidence"]
            if not ev:
                continue
            base = {"asset_id": a["id"], "on": a.get("what"), "ref": f["name"], "fact": f["fact"]}
            current = [e for e in ev if e["state"] == "current"]
            if current:
                last = max(current, key=lambda e: str(e.get("lapses_on") or "9999-12-31"))
                days = _days_to(last.get("lapses_on"), today)
                if days is not None and days <= within_days:
                    items.append({**base, "kind": "evidence_lapses", "evidence_id": last["id"],
                                  "what": last.get("evidence"), "lapses_on": last.get("lapses_on"), "days": days,
                                  "said": ("lapses today" if days == 0 else
                                           f"lapses in {days} day{'s' if days != 1 else ''}")})
                continue
            withdrawn = [e for e in ev if e["state"] == "withdrawn"]
            if withdrawn:
                w = withdrawn[-1]
                items.append({**base, "kind": "readiness_withdrawn", "evidence_id": w["id"], "what": w.get("evidence"),
                              "said": w.get("withdrawn_because")})
                continue
            last = max(ev, key=lambda e: str(e.get("lapses_on") or ""))
            days = _days_to(last.get("lapses_on"), today)
            items.append({**base, "kind": "evidence_lapsed", "evidence_id": last["id"], "what": last.get("evidence"),
                          "lapses_on": last.get("lapses_on"), "days": days,
                          "said": (f"lapsed {-days} day{'s' if days != -1 else ''} ago, and nothing current is in its "
                                   f"place" if days is not None else
                                   "has lapsed, and nothing current is in its place")})
    return {"items": items}


# ══ BM-11 (W3112, merged round G38; P16.14) - ASSETS IMPORTED BY A MIGRATION ════════════════════════════════════════
#  An established business's assets arrive through this writer only (migration/assimilate.py): kept for a signed-in
#  person (the mandate's representative as maker), concerning the customer business, what it is and its kind (one of
#  KINDS, else "other"), held under the imported agreement the source names (by its Workstation id), its owner and
#  possessor AS STATED (no party record is made). An upsert by its Workstation id.
def imported_asset_id(ws_id: str) -> str:
    #  derived from the Workstation id alone (a rerun writes the same id), by uuid's name-based uuid5: this module's
    #  imports stay the ones W1082's census holds it to (no hashlib)
    return "ast-" + uuid.uuid5(uuid.NAMESPACE_URL, "workstation:imported-asset:" + str(ws_id)).hex[:10]


def import_asset(user, vsb_id: str, ws_id: str, what, kind, agreement_ws_id, owned_as_stated, *, at: str,
                 mandate_id: str, source_ref: str) -> dict:
    from agentic_core.api.agreements import imported_agreement_id
    who = _person(user)
    w = _short(what, "What the asset is", "what")
    k = str(kind or "").strip().lower()
    a = {"id": imported_asset_id(ws_id), "owner": who, "what": w, "kind": k if k in KINDS else "other",
         "owned_by": None, "possessed_by": None,
         "agreement_id": imported_agreement_id(agreement_ws_id) if agreement_ws_id else None,
         "owned_as_stated": str(owned_as_stated or "")[:200] or None,
         "entered_by": "imported from the business's own records", "entered_at": at, "evidence": [],
         "concerns_entity": vsb_id, "imported": True, "ws_id": ws_id, "source_ref": source_ref,
         "mandate_id": mandate_id}
    __import__("agentic_core.auth.owner_ids", fromlist=["stamp"]).stamp(a, "owner", user)

    def change(rows: list) -> dict:
        old = next((r for r in rows if r.get("id") == a["id"]), None)
        if old is None:
            rows.append(a)
            return a
        return old
    return _mutate(ASSETS, change)



# ══ G132 (P18.20) - AN ENTITY'S OWN PHYSICAL ASSETS, OPTIONAL ══════════════════════════════════════════════════════
#  Beside a person's asset records above (each held under an agreement, with its six facts), an entity may list the
#  physical things it uses - and need none: no entity, route or step waits on one (an entity with none reads "none
#  listed", and that is complete). Each is what it is as a person typed it, one kind, and how it is held (owned,
#  leased, supplied); then its life as dated records a person enters: acquisition, lease, maintenance, utilisation,
#  depreciation, safety, insurance and disposal. A cost line (an acquisition, a lease, maintenance, depreciation or a
#  disposal) carries a figure only as a person entered it, in virtual WST, or "not stated": nothing is computed from
#  it, summed, posted to any ledger or paid, and no tax, capital allowance or other statutory figure is produced.
#  Depreciation is a virtual record only. A machine never enters a record: a service identity is refused (403).
#  Insurance and safety are noted, never judged. A disposed asset is kept, said disposed; nothing is deleted.
#  ENTITY-ISOLATED: the store is keyed by the entity's id and read only through it, after its owner check and the
#  hold H26 of the entity's people and things (agentic_core/api/people.py _entity): one entity reads none of another's,
#  and another person's entity is answered as an id naming none (404). The records hold no person's name, contact or
#  account id (entered by "owner", a role), so they are the entity's records: kept with the entity's own. No route erases an entity or its records, so nothing
#  erases these either (not built; the retention register says so).
ENTITY_ASSETS = "entity_assets.json"
ENTITY_KINDS = ("equipment", "machinery", "computers", "inventory", "property", "offices", "laboratories", "vehicles",
                "production_facilities", "external_suppliers")
HELD_AS = ("owned", "leased", "supplied")
RECORD_KINDS = ("acquisition", "lease", "maintenance", "utilisation", "depreciation", "safety", "insurance",
                "disposal")
COST_KINDS = ("acquisition", "lease", "maintenance", "depreciation", "disposal")
ENTITY_ASSET_FIELDS = ("what", "kind", "held")
RECORD_FIELDS = ("kind", "on", "note", "amount_wst")
ENTITY_ASSET_KEYS = ("asset_id", "what", "kind", "held", "state", "entered_by", "entered_at", "records")
RECORD_KEYS = ("record_id", "kind", "on", "note", "amount_wst", "currency", "virtual", "entered_by", "entered_at")
ENTITY_ANSWER_KEYS = ("vsb_id", "assets", "listed", "needed", "said", "real_money")
NOT_STATED = "not stated"
NONE_NEEDED = ("An entity needs no physical asset: none is a prerequisite for anything here, and an entity with none "
               "listed is complete.")
VIRTUAL_ONLY = ("Any figure is virtual WST as a person entered it, or not stated: nothing is computed, summed, posted "
                "or paid from it, no real money moves, and no tax, capital allowance or other statutory figure is "
                "produced. Depreciation is a virtual record only.")
MACHINE_REFUSED = ("A record of an entity's assets is entered by a person: this account is a service identity, which "
                   "no person signs in to. Nothing was written.")
ASSET_NOTED = "Safety and insurance are noted as a person entered them; this platform judges neither."
#  G146 review 2 (FU-3160) - no rule about words can tell a name made of ordinary words from prose, so the two writes do
#  not rest on one: a text is kept only when the person entering it states that it names no person (this field, true)
NAMES_FIELD = "names_no_person"
NAMES_NOT_STATED = ("Field '{field}' is kept only when the person entering it states that it names no person: read it again "
                    "and send '" + NAMES_FIELD + "' as true. A rule about words cannot tell a name made of ordinary words, "
                    "so the platform asks. Nothing was written.")
NAMES_SAID = ("A text is kept only after the person entering it states that it names no person: the words are checked too, "
              "but no rule about words can prove it.")
_MAX_WST = 1_000_000_000.0
#  G146 (FU-3160) - an optional field of the two writes: the words of the text a person states are a maker's or a model's
MAKE_FIELD = "make_or_model"
_MAKE_WORDS = 4
_LIMITS = {"what": 120, "note": 300, MAKE_FIELD: 60}


def _entity_owner(vsb_id: str, user, write: bool) -> dict:
    """The entity, through the seats' own reach: 404 for an id naming none or another person's, then H26; a write
    is the owner's only (404 otherwise), and never a machine's (403)."""
    from agentic_core.api import people as _people
    u = user if isinstance(user, dict) else None
    if write and u is not None and _machine(u):
        raise HTTPException(status_code=403, detail=MACHINE_REFUSED)
    vsb = _people._entity(vsb_id, u)
    if write:
        _people._owner_only(vsb, u)
    return vsb


def _machine(u: dict) -> bool:
    from agentic_core.auth.loop_principals import is_loop_principal
    return bool(u.get("service_identity")) or is_loop_principal(u)


def _make_stated(body: dict) -> str:
    """G146 (FU-3160) - the maker's or model's name a person states for the words of this text, or "": at most
    _LIMITS characters and _MAKE_WORDS words, screened as the text is (a title, a cue or a contact shape is refused)
    and never kept as a field: what is kept is the text itself."""
    m = body.get(MAKE_FIELD)
    if m is None:
        return ""
    m = m.strip() if isinstance(m, str) else ""
    from agentic_core.api.v200.contribute import person_name_shapes, personal_shapes
    if (not m or len(m) > _LIMITS[MAKE_FIELD] or len(m.split()) > _MAKE_WORDS or "'" in m or "\u2019" in m
            or personal_shapes(m) or person_name_shapes(m)):
        raise HTTPException(status_code=422, detail=(
            f"Field '{MAKE_FIELD}' is the maker's or the model's name alone, at most {_MAKE_WORDS} words and "
            f"{_LIMITS[MAKE_FIELD]} characters, and never a person's. Nothing was written."))
    return m


def _plain(value, field: str, made: str = "") -> str:
    """A short text a person typed: no contact detail (an @, a web address, a run of six digits) rides in it."""
    import re
    s = value.strip() if isinstance(value, str) else ""
    if not s or len(s) > _LIMITS[field]:
        raise HTTPException(status_code=422, detail=(
            f"Field '{field}' is a short text of at most {_LIMITS[field]} characters, and is needed. Nothing was "
            f"written."))
    if "@" in s or re.search(r"https?:|www\.|\d[\d\s().+-]{5,}\d", s, re.I):
        raise HTTPException(status_code=422, detail=(
            f"Field '{field}' says what the thing is; no contact detail, web address or long number is kept. Nothing "
            f"was written."))
    #  G132's landing (W3457; review 1's residual): the platform's one privacy screen (contribute.personal_shapes, as
    #  the feedback export and the testers' rows use it) reads the text too - an email, a phone number's, a UK
    #  postcode's, a National Insurance number's or a card's shape, a credential, and the Owner's private markers (the
    #  names on the Owner's list, read when that list is present). The shape is named, never the text. G136a and G146
    #  (FU-3160): and the platform's one name screen (agentic_core/person_names.py) - by the shapes around a name (a
    #  title, a word that says a person acted) and by its words: a word that is neither an ordinary word, a common
    #  maker's nor one the person states is a maker's or a model's (make_or_model, read here and kept nowhere of its
    #  own) is read as a person's name, in capitals or not, wherever it stands. That module says what it cannot catch;
    #  the person states the rest before anything is kept (_names_nobody).
    from agentic_core.api.v200.contribute import person_name_shapes, personal_shapes
    from agentic_core.person_names import Unread, places_of, unknown_names
    shapes = personal_shapes(s) + person_name_shapes(s)
    if shapes:
        raise HTTPException(status_code=422, detail=(
            f"Field '{field}' says what the thing is, and holds no person's data: it carries {shapes[0]}. Nothing "
            f"was written."))
    try:
        odd = unknown_names(s, stated=(made,) if made else (), makes=True)
    except Unread:
        raise HTTPException(status_code=503, detail=(
            "The words this platform reads a name against could not be read whole, so nothing was written.")) from None
    if odd:
        raise HTTPException(status_code=422, detail=(
            f"Field '{field}' says what the thing is, and holds no person's data: {len(odd)} word(s) of it "
            f"({places_of(s, odd)}) read as a person's name (neither an ordinary word nor a common maker's). Take a name out; if the words are the "
            f"maker's or the model's name, send them again in '{MAKE_FIELD}' as well. Nothing was written."))
    return " ".join(s.split())


def _names_nobody(body: dict, field: str) -> None:
    """G146 review 2 (FU-3160) - the person's own statement that the text names no person: true itself, nothing like it."""
    if body.get(NAMES_FIELD) is not True:
        raise HTTPException(status_code=422, detail=NAMES_NOT_STATED.format(field=field))


def _allowed(body, fields: tuple, what: str) -> dict:
    if not isinstance(body, dict):
        raise HTTPException(status_code=422, detail=f"The body must be an object of {', '.join(fields)}.")
    for k in body:
        if k not in fields:
            raise HTTPException(status_code=422, detail=(
                f"Field '{str(k)[:40]}' is not kept: {what} holds {', '.join(fields)} only. Nothing was written."))
    return body


def _one_of(body: dict, field: str, words: tuple) -> str:
    w = body.get(field)
    if not isinstance(w, str) or w not in words:
        raise HTTPException(status_code=422, detail=(
            f"Field '{field}' must be one of: {', '.join(words)}; '{str(w)[:40]}' is not one. Nothing was written."))
    return w


def _entity_store():
    from agentic_core.config import data_path
    return data_path(ENTITY_ASSETS)


def _entity_rows(vsb_id: str) -> list:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        doc = read_json_strict(_entity_store(), dict, expect=dict)
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was written.")
    return [r for r in (doc.get(vsb_id) or []) if isinstance(r, dict)]


def _entity_change(vsb_id: str, fn):
    """One change to this entity's list only, under the store's lock, by the whole-file replace writer."""
    from agentic_core.config import StoreUnavailable, atomic_write_json, read_json_strict, store_lock
    path = _entity_store()
    with store_lock(path):
        try:
            doc = read_json_strict(path, dict, expect=dict)
        except StoreUnavailable as e:
            raise HTTPException(status_code=503, detail=f"{e}. Nothing was written.")
        rows = [r for r in (doc.get(vsb_id) or []) if isinstance(r, dict)]
        out = fn(rows)
        doc[vsb_id] = rows
        atomic_write_json(path, doc)
    return out


def _record_public(r: dict) -> dict:
    amt = r.get("amount_wst")
    return {"record_id": r.get("record_id"), "kind": r.get("kind"), "on": r.get("on"), "note": r.get("note"),
            "amount_wst": amt if isinstance(amt, (int, float)) else NOT_STATED,
            "currency": "WST (virtual)" if isinstance(amt, (int, float)) else None, "virtual": True,
            "entered_by": "owner", "entered_at": r.get("entered_at")}


def _entity_public(a: dict) -> dict:
    return {"asset_id": a.get("asset_id"), "what": a.get("what"), "kind": a.get("kind"), "held": a.get("held"),
            "state": "disposed" if any(r.get("kind") == "disposal" for r in a.get("records") or []) else "in use",
            "entered_by": "owner", "entered_at": a.get("entered_at"),
            "records": [_record_public(r) for r in a.get("records") or [] if isinstance(r, dict)]}


def _entity_answer(vsb_id: str, rows: list) -> dict:
    return {"vsb_id": vsb_id, "assets": [_entity_public(a) for a in rows], "listed": len(rows), "needed": False,
            "said": [NONE_NEEDED, VIRTUAL_ONLY, ASSET_NOTED, NAMES_SAID], "real_money": False}


@router.get("/entities/{vsb_id}")
async def entity_assets(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """G132 - this entity's own physical assets (none by default) and each one's dated records."""
    _entity_owner(vsb_id, user, write=False)
    return _entity_answer(vsb_id, _entity_rows(vsb_id))


@router.post("/entities/{vsb_id}")
async def add_entity_asset(vsb_id: str, body: Any = Body(None), user: dict | None = Depends(get_current_user)):
    """G132 - the entity's owner lists one physical thing: what it is, its kind and how it is held."""
    _entity_owner(vsb_id, user, write=True)
    b = _allowed(body, ENTITY_ASSET_FIELDS + (MAKE_FIELD, NAMES_FIELD), "an entity's asset")
    what = _plain(b.get("what"), "what", _make_stated(b))
    _names_nobody(b, "what")
    a = {"asset_id": f"eas-{uuid.uuid4().hex[:10]}", "what": what, NAMES_FIELD: True,
         "kind": _one_of(b, "kind", ENTITY_KINDS), "held": _one_of(b, "held", HELD_AS), "entered_at": _now(),
         "records": []}
    _entity_change(vsb_id, lambda rows: rows.append(a))
    return _entity_public(a)


@router.post("/entities/{vsb_id}/{asset_id}/records")
async def add_entity_asset_record(vsb_id: str, asset_id: str, body: Any = Body(None),
                                  user: dict | None = Depends(get_current_user)):
    """G132 - one dated record of an asset's life, as the entity's owner entered it; a cost line's figure is virtual
    WST or not stated, and a disposed asset takes no further record."""
    import re
    _entity_owner(vsb_id, user, write=True)
    b = _allowed(body, RECORD_FIELDS + (MAKE_FIELD, NAMES_FIELD), "an asset's record")
    kind = _one_of(b, "kind", RECORD_KINDS)
    on = str(b.get("on") or "")
    try:
        ok = bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", on)) and bool(date.fromisoformat(on))
    except ValueError:
        ok = False
    if not ok:
        raise HTTPException(status_code=422, detail="Field 'on' must be a date written YYYY-MM-DD. Nothing was written.")
    note = _plain(b["note"], "note", _make_stated(b)) if b.get("note") not in (None, "") else None
    if note is not None:
        _names_nobody(b, "note")
    amt = b.get("amount_wst")
    if amt is not None:
        if kind not in COST_KINDS:
            raise HTTPException(status_code=422, detail=(
                f"A {kind} record is noted, and carries no figure: a figure rides only on a cost line "
                f"({', '.join(COST_KINDS)}). Nothing was written."))
        if isinstance(amt, bool) or not isinstance(amt, (int, float)) or not (
                0 <= amt <= _MAX_WST):
            raise HTTPException(status_code=422, detail=(
                "Field 'amount_wst' is a figure in virtual WST, from 0, as a person entered it, or left out (not "
                "stated). Nothing was written."))
        amt = round(float(amt), 2)
    rec = {"record_id": f"ear-{uuid.uuid4().hex[:10]}", "kind": kind, "on": on, "note": note, "amount_wst": amt,
           "entered_at": _now(), **({NAMES_FIELD: True} if note is not None else {})}

    def change(rows):
        a = next((r for r in rows if r.get("asset_id") == asset_id), None)
        if a is None:
            raise HTTPException(status_code=404, detail=f"Entity '{vsb_id}' lists no asset '{str(asset_id)[:40]}'.")
        if any(r.get("kind") == "disposal" for r in a.get("records") or []):
            raise HTTPException(status_code=409, detail=(
                "This asset is disposed: it is kept as it was, and takes no further record. Nothing was written."))
        a.setdefault("records", []).append(rec)
        return a
    return _entity_public(_entity_change(vsb_id, change))
