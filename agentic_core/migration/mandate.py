"""THE MIGRATION MANDATE (W3129, BM-01; P16.1) AND SYNTHETIC ONLY UNTIL THE OWNER'S WORD (P16.2).

A mandate is the customer's own authority for a migration: a versioned, append-only record made by the customer's
representative, a signed-in person bound by account id (never a model, a loop principal, the biobus, an issued key or
an MCP client: owner_ids.person_refusal). With sign-in off there is one person, the Owner, and a mandate made then is
`synthetic_only: true`: it may name only sources the fixture maker marked (synthetic.is_synthetic).

THE STORE: data_path("migrations", "mandates", "<mandate_id>.json") = {mandate_id, versions: [...], events: [...]}.
  * mandate_id is uuid4, made by the server, and checked against ^[0-9a-f-]{36}$ before ANY path is joined; a zone or
    key path that resolves outside data/migrations/<mandate_id>/ is refused (zone_path);
  * a change is a new version (amend); a version carries the digest of its own body and the digest of the version
    before it, so a version rewritten in place breaks the chain and the mandate is refused whole (VersionRewritten)
    at every read: a version is never rewritten (clause 1);
  * revocation is an appended event; an expired or revoked mandate refuses every step at check(), and check() is what
    every queued step calls when it runs (execute.py), so queued work stops at its next check (clause 2);
  * the platform's administrator cannot make a mandate for an entity they do not own: an existing target must be the
    representative's own by owner_ids.is_owner (never may(), whose administrator branch lets everyone in) (clause 4);
  * another person's mandate answers exactly as an unknown id (api/migrations.py; clause 5). A platform administrator
    reaches it only as a customer entity's records are reached (owner_ids.admin_reach: a current grant of P16.33).

SYNTHETIC ONLY (P16.2; the Owner's decisions C23 and C28 of 11 Dec 2026). A source is admitted when this install's
fixture maker marked it; any other source is refused unless sign-in is on AND the Owner's dated customer-import release
holds (real_import_refusal): the record of P16.26, written only by the Owner's own command
(python -m agentic_core.owner_records customer-import-release release ...), attesting every condition of OD-B12 as the
Owner ruled it (C28), the signed controller-processor contract that UK GDPR Art 28 requires among them, and FU-2185 and
FU-2088 and FU-2644 closed in the register. No round or AI writes that record, so before completion every real source is refused.

AN EXITED BUSINESS (BM-19, P16.22; review 1 of G37). The owner's exit appends {"state": "exited"} to the entity's
lifecycle_states (migration/bundle.exit_entity). From then on the business is closed to the migration: a second exit,
a new entity bundle, a restore into it and new migration work (a mandate made for it, a plan, any step's check()) are
refused with 409 (refuse_if_exited) until a person with authority under one of its mandates (the current
representative of a mandate that is current: not revoked, not expired, not rewritten, made for this entity) reopens
it (reopen): an appended {"state": "reopened"} with the mandate and the reason. Nothing is ever removed from the list:
the latest of "exited" and "reopened" says what the business is now.

Nothing here sets a switch, calls a model or deletes a file."""
from __future__ import annotations

import contextlib
import datetime
import hashlib
import json
import pathlib
import re
import uuid
from typing import Any, Dict, List, Optional, Tuple

MANDATE_ID = re.compile(r"^[0-9a-f-]{36}\Z")
API = "migrations/1"
MOST_DAYS = 365
TEXT_MOST = 300
LIST_MOST = 50
AI_PROCESSING = ("native only",)                     # external processing is "not admitted" (P16 (d), (h2))
OPERATIONS = ("discover", "read", "stage", "map", "import", "verify", "export")
FIELDS = ("entity_target", "legal_identity_as_stated", "controller", "processor", "sources", "destinations",
          "datasets", "operations", "purposes", "residency", "data_classes", "ai_processing", "retention",
          "legal_holds", "limits", "rpo_rto", "approvals_required", "expires_at", "basis_of_authority")
REQUIRED = ("entity_target", "sources", "datasets", "operations", "purposes", "expires_at", "basis_of_authority")
AS_STATED = "as stated by the representative; never verified by the platform"

#  P16.26 - THE OWNER'S CUSTOMER-IMPORT RELEASE (OD-B12 as the Owner ruled it on 11 Dec 2026, decision C28). Each is
#  attested yes with its day by the Owner's own command; the record is read here and written only there.
RELEASE_KIND = "customer-import-release"
RELEASE_ATTESTATIONS = {
    "sign_in_on_by_the_owner": "sign-in is on, switched by the Owner",
    "controller_processor_contract_signed": ("a written controller-processor contract is signed with the customer "
                                             "(LEGALLY REQUIRED: UK GDPR Art 28)"),
    "dpia_read_by_the_solicitor": "the data protection impact assessment has been read by the solicitor",
    "finance_reviewed_by_a_professional": "a professional has reviewed the finance import",
    "owners_dated_word": "the Owner's dated word that real customer records may be imported",
}
#  confirmed closed in the register (OD-B12). Review 1 of G08: FU-2644 too (an administrator's "every record" listings
#  name no customer entity's row before a real customer's records exist)
RELEASE_ROWS = ("FU-2185", "FU-2088", "FU-2644")


class Refused(ValueError):
    """A mandate act refused; `status` is the answer's code, the message a fixed sentence (no name, no path)."""

    def __init__(self, why: str, status: int = 422):
        super().__init__(why)
        self.status = status


class Exited(Refused):
    """The business has exited (an appended "exited" state, not since reopened): every new piece of work is 409."""

    def __init__(self, why: str):
        super().__init__(why, 409)


class VersionRewritten(Refused):
    """A stored version no longer matches its digest or its chain: the mandate is refused whole."""


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)


def _stamp(t: datetime.datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(s: Any) -> Optional[datetime.datetime]:
    try:
        return datetime.datetime.strptime(str(s), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        return None


def _digest(v: Any) -> str:
    from agentic_core.ops.approvals import canonical
    return hashlib.sha256(canonical(v).encode("utf-8")).hexdigest()


def root() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path("migrations"))


def valid_id(mandate_id: Any) -> bool:
    return isinstance(mandate_id, str) and bool(MANDATE_ID.match(mandate_id))


def _file(mandate_id: str) -> pathlib.Path:
    if not valid_id(mandate_id):                       # checked BEFORE the join (clause 5)
        raise Refused("not a mandate id", 404)
    return root() / "mandates" / f"{mandate_id}.json"


def zone_path(mandate_id: Any, *parts: str) -> pathlib.Path:
    """A path inside data/migrations/<mandate_id>/ only: the id checked first, the joined path resolved and refused when
    it leaves that folder (a part with a separator, a step up or an absolute name)."""
    if not valid_id(mandate_id):
        raise Refused("not a mandate id", 404)
    base = (root() / mandate_id).resolve()
    p = (root() / mandate_id).joinpath(*[str(x) for x in parts]).resolve()
    if p != base and base not in p.parents:
        raise Refused("a zone or key path outside the mandate's own folder is refused", 422)
    return p


# ── the doc ───────────────────────────────────────────────────────────────────────────────────────────────────────

def _short(v: Any, what: str) -> Any:
    if isinstance(v, str):
        if len(v) > TEXT_MOST:
            raise Refused(f"{what} is longer than {TEXT_MOST} characters")
        return v
    if isinstance(v, bool) or v is None or (isinstance(v, int) and abs(v) < 2 ** 53):
        return v
    if isinstance(v, list):
        if len(v) > LIST_MOST:
            raise Refused(f"{what} lists more than {LIST_MOST} items")
        return [_short(x, what) for x in v]
    if isinstance(v, dict):
        if len(v) > LIST_MOST or not all(isinstance(k, str) and len(k) <= 60 for k in v):
            raise Refused(f"{what} is not a small object of named fields")
        return {k: _short(x, f"{what}.{k}") for k, x in v.items()}
    raise Refused(f"{what} is not JSON text, a whole number, a list or an object")


def _source_ids(doc: Dict[str, Any]) -> List[str]:
    out = []
    for s in doc.get("sources") or []:
        sid = s.get("source_id") if isinstance(s, dict) else s
        if not isinstance(sid, str) or not sid:
            raise Refused("each source names its source_id")
        out.append(sid)
    if not out:
        raise Refused("a mandate names at least one source")
    return out


def real_import_refusal() -> Optional[str]:
    """Why a source not marked synthetic is refused now, or None when the Owner's customer-import release holds. Read
    at every call; nothing here writes the record (the Owner's command does)."""
    from agentic_core.auth.core import auth_enabled
    if not auth_enabled():
        return ("a source not marked synthetic is refused: sign-in is off, and real customer records are imported only "
                "with sign-in on and the Owner's dated customer-import release (P16.26)")
    try:
        from agentic_core import holds as _H
        from agentic_core.config import read_json_strict
        p = release_path()
        rows = read_json_strict(p, list, expect=list) if p.exists() else []
        last = [r for r in rows if isinstance(r, dict) and r.get("kind") == RELEASE_KIND]
        last = last[-1] if last else None
        ok = (isinstance(last, dict) and last.get("action") == "release" and last.get("by") == _H.OWNER_BY
              and isinstance(last.get("attestations"), dict) and set(last["attestations"]) == set(RELEASE_ATTESTATIONS)
              and all(isinstance(a, dict) and a.get("answer") == "yes" for a in last["attestations"].values()))
    except Exception:                                   # noqa: BLE001 - a record not read whole releases nothing
        ok = False
    if not ok:
        return ("a source not marked synthetic is refused: the Owner's dated customer-import release (P16.26), "
                "attesting the signed controller-processor contract (UK GDPR Art 28) and every other condition, is "
                "not recorded")
    try:
        fu = json.loads((pathlib.Path(__file__).resolve().parents[2] / "docs" / "FOLLOWUPS.json")
                        .read_text(encoding="utf-8"))
        status = {r.get("id"): r.get("status") for r in fu.get("items", []) if isinstance(r, dict)}
    except (OSError, ValueError):
        status = {}
    open_rows = [r for r in RELEASE_ROWS if status.get(r) != "done"]
    if open_rows:
        return (f"a source not marked synthetic is refused: {', '.join(open_rows)} must be closed in the register "
                f"before a real customer's records are imported")
    return None


def release_path() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path("migration_customer_import_release.json"))


def source_refusal(source_id: Any) -> Optional[str]:
    """None when this source may be named: marked synthetic by this install's fixture maker, or the real-import gate
    open. A request's own `synthetic` field is never read."""
    from agentic_core.migration import synthetic
    if synthetic.is_synthetic(source_id):
        return None
    return real_import_refusal()


def _checked_doc(doc: Any, *, synthetic_only: bool) -> Dict[str, Any]:
    if not isinstance(doc, dict):
        raise Refused("a mandate is an object of named fields")
    extra = sorted(set(doc) - set(FIELDS))
    if extra:
        raise Refused(f"not a field of a mandate: {', '.join(extra)[:120]}")
    missing = [k for k in REQUIRED if k not in doc]
    if missing:
        raise Refused(f"a mandate names: {', '.join(missing)}")
    d = {k: _short(v, k) for k, v in doc.items()}
    exp = _parse(d.get("expires_at"))
    now = _now()
    if exp is None or not now < exp <= now + datetime.timedelta(days=MOST_DAYS):
        raise Refused(f"expires_at is a UTC instant YYYY-MM-DDTHH:MM:SSZ in the future, at most {MOST_DAYS} days away")
    ops = d.get("operations")
    if not (isinstance(ops, list) and ops and all(o in OPERATIONS for o in ops)):
        raise Refused(f"operations are some of {', '.join(OPERATIONS)}")
    ds = d.get("datasets")
    if not (isinstance(ds, list) and ds and all(isinstance(x, str) and x for x in ds)):
        raise Refused("datasets are a list of names")
    ai = d.get("ai_processing", "native only")
    if ai not in AI_PROCESSING:
        raise Refused("AI processing is native only; external processing is not admitted")
    d["ai_processing"] = "native only"
    d["external_ai_processing"] = "not admitted"
    for sid in _source_ids(d):
        why = source_refusal(sid)
        if why:
            raise Refused(why, 422)
    d["synthetic_only"] = bool(synthetic_only)
    d["legal_identity_basis"] = AS_STATED
    return d


# ── the store ─────────────────────────────────────────────────────────────────────────────────────────────────────

def _read(mandate_id: str) -> Optional[Dict[str, Any]]:
    """The mandate's record with its chain checked, or None for none. VersionRewritten when a version was changed."""
    from agentic_core.config import read_json_strict
    p = _file(mandate_id)
    if not p.exists():
        return None
    rec = read_json_strict(p, dict, expect=dict)
    if rec.get("mandate_id") != mandate_id or not isinstance(rec.get("versions"), list) or not rec["versions"]:
        raise VersionRewritten("the mandate's record is not whole", 409)
    prev = None
    for i, v in enumerate(rec["versions"]):
        body = {k: x for k, x in v.items() if k not in ("digest",)} if isinstance(v, dict) else None
        if body is None or v.get("version") != i + 1 or v.get("prev_digest") != prev or v.get("digest") != _digest(body):
            raise VersionRewritten("a version of this mandate was rewritten after it was made; the mandate is refused "
                                   "whole until it is restored", 409)
        prev = v["digest"]
    return rec


def _write(mandate_id: str, rec: Dict[str, Any], before: Optional[Dict[str, Any]]) -> None:
    """Write the record when every version and event already kept is kept unchanged (append only)."""
    from agentic_core.config import atomic_write_json, read_json_strict
    p = _file(mandate_id)
    now = read_json_strict(p, dict, expect=dict) if p.exists() else None
    if (now or None) != (before or None):
        raise Refused("the mandate changed while this act was made; nothing was written", 409)
    if before is not None:
        for key in ("versions", "events"):
            kept = before.get(key) or []
            if rec.get(key, [])[:len(kept)] != kept:
                raise VersionRewritten("a mandate is appended to, never rewritten", 409)
    p.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(p, rec)


def _version(prev: Optional[Dict[str, Any]], n: int, doc: Dict[str, Any], rep: Dict[str, Any]) -> Dict[str, Any]:
    v = {"version": n, "made_at": _stamp(_now()), "representative": rep, "doc": doc,
         "prev_digest": prev.get("digest") if prev else None}
    v["digest"] = _digest(v)
    return v


# ── an exited business (BM-19; review 1 of G37) ───────────────────────────────────────────────────────────────────

LIFECYCLE = ("exited", "reopened")
EXITED = ("the business has exited (its owner's exit is recorded): no new exit, bundle, restore or migration work "
          "until a person with authority under its mandate reopens it")


def lifecycle(ent: Any) -> Optional[Dict[str, Any]]:
    """The latest "exited" or "reopened" state an entity's record carries, or None."""
    rows = ent.get("lifecycle_states") if isinstance(ent, dict) else None
    last = None
    for r in rows if isinstance(rows, list) else []:
        if isinstance(r, dict) and r.get("state") in LIFECYCLE:
            last = r
    return last


def exited(vid: Any) -> Optional[Dict[str, Any]]:
    """The "exited" state when the entity has exited and is not since reopened; else None (an unknown id too)."""
    from agentic_core.org.membership import entity_record
    if not isinstance(vid, str) or not vid:
        return None
    st = lifecycle(entity_record(vid))
    return st if st and st.get("state") == "exited" else None


def refuse_if_exited(vid: Any) -> None:
    """Raise Exited (409) when the business has exited and is not since reopened."""
    if exited(vid):
        raise Exited(EXITED)


def reopen(vid: str, *, by: Any, mandate_id: Any, reason: Any) -> Dict[str, Any]:
    """Reopen an exited business: only the current representative of a CURRENT mandate made for this entity (not
    revoked, not expired, its chain whole), with a reason. Appends {"state": "reopened"}; nothing is removed. Refused:
    a caller who is not that person or a mandate of another entity (404, as an unknown id), no reason (422), a
    business that is not exited (409)."""
    from agentic_core.api import vsb as V
    from agentic_core.auth import owner_ids
    from agentic_core.config import store_lock
    rep = _representative(by)
    why = str(reason or "").strip()[:TEXT_MOST]
    try:
        rec = current(mandate_id)
    except VersionRewritten:
        raise Refused("no such mandate", 404) from None
    if rec is None or not is_representative(by, rec) or entity_of(rec) != vid:
        raise Refused("no such mandate", 404)
    if _revoked(rec):
        raise Refused("the mandate is revoked; a revoked mandate reopens nothing", 409)
    exp = _parse(rec["versions"][-1]["doc"].get("expires_at"))
    if exp is None or _now() >= exp:
        raise Refused("the mandate has expired; an expired mandate reopens nothing", 409)
    if not why:
        raise Refused("a reopening gives its reason")
    p = owner_ids._store() / f"{vid}.json"
    with store_lock(p):
        from agentic_core.org.membership import entity_record
        ent = entity_record(vid)
        if ent is None:
            raise Refused("no such entity", 404)
        st = lifecycle(ent)
        if not st or st.get("state") != "exited":
            raise Refused("the business has not exited: there is nothing to reopen", 409)
        state = {"state": "reopened", "at": _stamp(_now()), "by": rep.get("account_id") or rep.get("who"),
                 "mandate_id": rec["mandate_id"], "mandate_version": rec["versions"][-1]["version"], "reason": why}
        ent.setdefault("lifecycle_states", []).append(state)
        V._save_vsb(ent)
    return state


def _representative(user: Any) -> Dict[str, Any]:
    from agentic_core.auth import owner_ids
    from agentic_core.auth.core import auth_enabled
    why = owner_ids.person_refusal(user)
    if why:
        raise Refused(why, 403)
    if not auth_enabled():
        return {"account_id": None, "signin": "off", "who": "the one person of this install (sign-in off)"}
    return {"account_id": owner_ids.account_id_of(user), "signin": "on",
            "role": "the customer's representative"}


def _target(doc: Dict[str, Any], user: Any) -> Dict[str, Any]:
    """The entity target: {"kind": "new", "name"} (BM-10 makes it) or {"kind": "existing", "vsb_id"} that the
    representative OWNS (owner_ids.is_owner, never may(): an administrator is refused another's entity). An entity they
    do not own is answered as an unknown one."""
    t = doc.get("entity_target")
    if not isinstance(t, dict) or t.get("kind") not in ("new", "existing"):
        raise Refused("entity_target is {\"kind\": \"new\", \"name\"} or {\"kind\": \"existing\", \"vsb_id\"}")
    if t["kind"] == "new":
        name = t.get("name")
        if not isinstance(name, str) or not name.strip() or set(t) - {"kind", "name"}:
            raise Refused("a new entity target names the business (as stated)")
        return {"kind": "new", "name": name.strip()[:120]}
    from agentic_core.assurance.entity import valid_id as _vid
    from agentic_core.auth import owner_ids
    vid = t.get("vsb_id")
    if not _vid(vid) or set(t) - {"kind", "vsb_id"}:
        raise Refused("no such entity", 404)
    from agentic_core.org.membership import entity_record
    ent = entity_record(vid)
    if ent is None or not owner_ids.is_owner(user, ent):
        raise Refused("no such entity", 404)
    return {"kind": "existing", "vsb_id": vid}


def make(doc: Any, *, by: Any) -> Dict[str, Any]:
    """Make a mandate (version 1). Returns the record. Refused: not a person; a field out of shape; a source not
    synthetic while the real-import gate is shut; an existing entity the representative does not own."""
    from agentic_core.auth.core import auth_enabled
    rep = _representative(by)
    d = _checked_doc(doc, synthetic_only=not auth_enabled())
    d["entity_target"] = _target(d, by)
    if d["entity_target"].get("kind") == "existing":
        refuse_if_exited(d["entity_target"]["vsb_id"])          # review 1 of G37: no new work for an exited business
    mid = str(uuid.uuid4())
    rec = {"mandate_id": mid, "api": API, "versions": [_version(None, 1, d, rep)], "events": []}
    from agentic_core.config import store_lock
    p = _file(mid)
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        _write(mid, rec, None)
    _note_customer_entity(d["entity_target"], mid)
    return rec


def _note_customer_entity(target: Dict[str, Any], mid: str) -> None:
    """The entity a mandate is made for is a CUSTOMER ENTITY from then on (owner_ids.is_customer_entity reads this
    list): appended, never removed."""
    if target.get("kind") != "existing":
        return
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    p = customer_entities_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        rows = read_json_strict(p, list, expect=list)
        rows.append({"vsb_id": target["vsb_id"], "mandate_id": mid, "at": _stamp(_now())})
        atomic_write_json(p, rows)


def customer_entities_path() -> pathlib.Path:
    return root() / "customer_entities.json"


def is_representative(user: Any, rec: Dict[str, Any]) -> bool:
    """Whether the caller is the CURRENT version's representative, by account id (with sign-in off, the one person)."""
    from agentic_core.auth import owner_ids
    from agentic_core.auth.core import auth_enabled
    rep = (rec.get("versions") or [{}])[-1].get("representative") or {}
    if not auth_enabled():
        return rep.get("signin") == "off"
    uid = owner_ids.account_id_of(user) if isinstance(user, dict) else None
    return bool(uid) and rep.get("account_id") == uid


def rewritten_is_theirs(user: Any, mandate_id: Any) -> bool:
    """Review 1 of G08 - whether a mandate whose chain is broken names this caller as its last representative (read
    from the raw record, its chain not checked): only they are told it was rewritten (409); anyone else meets the
    unknown id's 404, so a broken record never tells another person that the id exists."""
    from agentic_core.config import read_json_strict
    if not valid_id(mandate_id):
        return False
    try:
        rec = read_json_strict(_file(mandate_id), dict, expect=dict)
        return is_representative(user, rec)
    except Exception:                                   # noqa: BLE001 - a record not read names no one
        return False


def current(mandate_id: Any) -> Optional[Dict[str, Any]]:
    """The record (chain checked), or None for an unknown or malformed id. VersionRewritten propagates."""
    if not valid_id(mandate_id):
        return None
    return _read(mandate_id)


def entity_of(rec: Dict[str, Any]) -> Optional[str]:
    """The entity the mandate is for: an existing target's, or - merged round G38 (BM-10) - the entity Established
    Business Genesis bore for a new business (the customer list's "born" row of this mandate, its parent)."""
    t = ((rec.get("versions") or [{}])[-1].get("doc") or {}).get("entity_target") or {}
    if t.get("kind") == "existing":
        return t.get("vsb_id")
    born = born_entities(rec.get("mandate_id"))
    return born[0]["vsb_id"] if born else None


def born_entities(mandate_id: Any) -> List[Dict[str, Any]]:
    """Merged round G38 (BM-10): the entities Established Business Genesis bore under this mandate, parent first, from
    the customer list (appended, never removed): [{vsb_id, role: parent | subsidiary, at}]."""
    if not valid_id(mandate_id):
        return []
    from agentic_core.config import read_json_strict
    p = customer_entities_path()
    rows = read_json_strict(p, list, expect=list) if p.exists() else []
    return [{"vsb_id": r["vsb_id"], "role": r.get("born"), "at": r.get("at")} for r in rows
            if isinstance(r, dict) and r.get("mandate_id") == mandate_id and r.get("born") in ("parent", "subsidiary")]


def note_born(mandate_id: str, vsb_id: str, born_as: str) -> None:
    """Merged round G38 (BM-10): the entity born for this mandate is a customer entity from its birth (appended)."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    if born_as not in ("parent", "subsidiary"):
        raise Refused("a born entity is the parent or a subsidiary")
    p = customer_entities_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        rows = read_json_strict(p, list, expect=list)
        rows.append({"vsb_id": vsb_id, "mandate_id": mandate_id, "at": _stamp(_now()), "born": born_as})
        atomic_write_json(p, rows)


def amend(mandate_id: str, changes: Any, *, by: Any) -> Dict[str, Any]:
    """A new version: the current doc with these fields changed. Only the current representative amends."""
    from agentic_core.auth.core import auth_enabled
    from agentic_core.config import store_lock
    rep = _representative(by)
    p = _file(mandate_id)
    with store_lock(p):
        rec = _read(mandate_id)
        if rec is None or not is_representative(by, rec):
            raise Refused("no such mandate", 404)
        if _revoked(rec):
            raise Refused("the mandate is revoked; a revoked mandate is never amended", 409)
        if not isinstance(changes, dict) or not changes or "entity_target" in changes:
            raise Refused("an amendment changes named fields (never the entity target)")
        last = rec["versions"][-1]
        merged = {k: v for k, v in last["doc"].items() if k in FIELDS}
        merged.update(changes)
        d = _checked_doc(merged, synthetic_only=not auth_enabled())
        d["entity_target"] = last["doc"]["entity_target"]
        before = json.loads(json.dumps(rec))
        rec["versions"].append(_version(last, len(rec["versions"]) + 1, d, rep))
        _write(mandate_id, rec, before)
        put_back(mandate_id)
    return rec


def _revoked(rec: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    return next((e for e in rec.get("events") or [] if isinstance(e, dict) and e.get("event") == "revoked"), None)


def lapsed(rec: Optional[Dict[str, Any]]) -> Optional[str]:
    """Review 1 of G87 - why a mandate no longer stands (revoked, expired, its business exited), read NOW; None while it
    stands. A representative of a mandate that has lapsed decides nothing for it (as check() refuses every step)."""
    if not isinstance(rec, dict) or not rec.get("versions"):
        return "no such mandate"
    if _revoked(rec):
        return "the mandate is revoked"
    exp = _parse(rec["versions"][-1].get("doc", {}).get("expires_at"))
    if exp is None or _now() >= exp:
        return "the mandate has expired"
    if exited(entity_of(rec)):
        return EXITED
    return None


PUT_BACK = ("the mandate's record is older than what this platform last read of it (an older copy was put back, or its witness "
            "is not read), so what was withdrawn since may be missing: the customer's yes does not stand until the newest "
            "copy is back")


def put_back(mandate_id: Any) -> Optional[str]:
    """G180 review 2 - why nothing is agreed under this mandate's record now: an older copy of it put back over a revocation
    (or over a change of representative) read as current, and an agreement withdrawn with it held again. The record's
    versions and its events, each only appended to, are held to interop/witness.py (FU-3074's): in this process's memory,
    and in the operator's folder on another disk where one is named; its limits are said there."""
    from agentic_core.config import StoreUnavailable
    from agentic_core.interop import witness
    if not valid_id(mandate_id) or not _file(mandate_id).exists():
        return None

    def rows(key: str) -> List[Dict[str, Any]]:
        out, h = [], ""
        for x in (_read(mandate_id) or {}).get(key) or []:
            h = _digest([h, x])
            out.append({"h": h})
        return out
    try:
        for key in ("versions", "events"):
            witness.chained(f"{_file(mandate_id)}.{key}", lambda key=key: rows(key))
    except (witness.Broken, VersionRewritten, StoreUnavailable, OSError):
        return PUT_BACK
    return None


ENDED = "the account of the person who asks is suspended, or its access was revoked: nothing was written"


@contextlib.contextmanager
def acting(mandate_id: str, refuse: Any, again: Any, by: Any):
    """G193 (FU-3580) - one act of the representative's own, under the locks its permission ends under: the mandate's (a revocation, a
    new representative) and the accounts' (a suspension, a revoked access). `again` reads the permission as the act read it at its
    start, and the account is read again too; what is written inside is written while both stand. Taken before the act's own lock;
    nothing long runs inside it. NOT held by staging.land, normalise, validate and state_charset, nor by cdc.land_changes: each
    reads whole files, and only moves a copy between this mandate's own zones; nothing reaches the business until a release or an
    import, and each of those reads the permission again. Nor by bundle.export, as long, which asks again who may have the bundle
    before it is finished; nor by its restore, which writes a fresh folder only, never what is live."""
    from agentic_core.auth import core
    from agentic_core.config import store_lock
    with store_lock(_file(mandate_id)), store_lock(core._USER_STORE):
        again()
        standing(refuse, by)
        yield


def standing(refuse: Any, by: Any) -> None:
    """The account read again: refused once suspended or its access revoked. An erased one is nobody's representative or owner any
    more, which the act's own check refuses."""
    from agentic_core.auth import core, owner_ids
    if core.auth_enabled() and isinstance(by, dict):
        acct = owner_ids.account_by_id(owner_ids.account_id_of(by))
        if acct is not None and (core.access_revoked(acct) or core.is_suspended(acct)):
            raise refuse(ENDED, 403)


def revoke(mandate_id: str, *, by: Any, reason: str) -> Dict[str, Any]:
    """Revocation, appended. Queued steps stop at their next check."""
    from agentic_core.config import store_lock
    _representative(by)
    p = _file(mandate_id)
    with store_lock(p):
        rec = _read(mandate_id)
        if rec is None or not is_representative(by, rec):
            raise Refused("no such mandate", 404)
        if _revoked(rec):
            return rec
        before = json.loads(json.dumps(rec))
        rec.setdefault("events", []).append({"event": "revoked", "at": _stamp(_now()),
                                             "reason": str(reason or "")[:TEXT_MOST]})
        _write(mandate_id, rec, before)
        put_back(mandate_id)                            # its witness moved on at once
    return rec


def check(mandate_id: Any, op: str, dataset: Optional[str] = None, version: Optional[int] = None) -> Dict[str, Any]:
    """{allowed, why}: read NOW, at every step (never cached). Refused: unknown, rewritten, revoked, expired, a newer
    version than the one the step was made under, an operation or dataset the mandate does not name, a source no
    longer admitted."""
    try:
        rec = current(mandate_id)
    except VersionRewritten as e:
        return {"allowed": False, "why": str(e)}
    if rec is None:
        return {"allowed": False, "why": "no such mandate"}
    if _revoked(rec):
        return {"allowed": False, "why": "the mandate is revoked"}
    last = rec["versions"][-1]
    exp = _parse(last["doc"].get("expires_at"))
    if exp is None or _now() >= exp:
        return {"allowed": False, "why": "the mandate has expired"}
    #  review 1 of G37: an exited business takes no new migration work (every step reads this at its check)
    if exited(entity_of(rec)):
        return {"allowed": False, "why": EXITED, "exited": True}
    if version is not None and version != last["version"]:
        return {"allowed": False, "why": f"the mandate is at version {last['version']}, not {version}"}
    if op not in (last["doc"].get("operations") or []):
        return {"allowed": False, "why": f"the mandate does not name the operation {str(op)[:40]!r}"}
    if dataset is not None and dataset not in (last["doc"].get("datasets") or []):
        return {"allowed": False, "why": "the mandate does not name this dataset"}
    for sid in _source_ids(last["doc"]):
        why = source_refusal(sid)
        if why:
            return {"allowed": False, "why": why}
    return {"allowed": True, "why": "the mandate is current and names this operation", "version": last["version"]}


def answer(rec: Dict[str, Any]) -> Dict[str, Any]:
    """What a route answers: the versions (no account id of anyone but the caller's own role), events, the sentence."""
    from agentic_core.migration import SENTENCE
    out = []
    for v in rec["versions"]:
        out.append({"version": v["version"], "made_at": v["made_at"], "digest": v["digest"], "doc": v["doc"]})
    return {"api": API, "mandate_id": rec["mandate_id"], "versions": out, "events": rec.get("events") or [],
            "state": "revoked" if _revoked(rec) else "current", "sentence": SENTENCE}
