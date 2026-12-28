"""THE IDENTITY CROSSWALK (W3107, merged round G16 BM-06; P16.9).

(mandate, source, object type, source id) -> a Workstation id, with the rule that matched and its evidence state.

THE STORE: data/migrations/<mandate_id>/crosswalk.json = {entries: [...], exceptions: [...]}, append only. An entry is
{entry_id, source, object_type, source_id, ws_id, rule, evidence_state, at, by, supersedes, prev, digest}: each entry
carries the digest of its own body and of the entry before it, so an entry changed in place breaks the chain and the
whole crosswalk is refused at the next read (Rewritten). AN ENTRY IS NEVER REWRITTEN (clause 2): a correction is a NEW
entry that supersedes the old one (supersede()); the current mapping is the newest entry not superseded.

MATCHING IS DETERMINISTIC AND DECLARED PER OBJECT TYPE (MATCH_RULES): exact external id; normalised email; a company
number as stated; a composite key. A match key's value is kept only as a keyed sha256 digest (never the email or the
number itself). TWO OR MORE CANDIDATES, OR ONE CANDIDATE UNDER A RULE WEAKER THAN AN EXACT EXTERNAL ID, MAKE AN
EXCEPTION (clause 1), never a guess: the exception, with every candidate, waits in the mandate's exception inbox for a
person. PEOPLE ARE NEVER MERGED AUTOMATICALLY: a person record with any candidate is an exception, and joining it to
an existing Workstation id is a person's decision under a HIGH approval of migration.remediate_sensitive (the Board's
ratification of another person's approval), read through approvals.authorise.

DIRECTORIES import as records (a SCIM-shaped JSON file: Resources with userName, name and emails), never as sign-in
accounts: nothing here reads or writes the users store. NO PASSWORD, HASH OR TOKEN IS IMPORTED: a field named like one,
or a value shaped like one (a bcrypt, argon2, PBKDF2 or LDAP hash, a JWT, a private key), is refused (secret_refusal).

A CROSSWALK READ ACROSS MANDATES IS AN UNKNOWN ID: every read takes the mandate and the caller, and answers "no such
mandate" to anyone but its representative or an administrator under a current grant (owner_ids.admin_reach); an entry or
exception id of another mandate is "no such entry". A DATA SUBJECT'S ERASURE (FU-2712, erase_hook) is an appended,
chained erasure entry, a row of the one erasure journal's table, replayed after a restore.

THE SUBJECT'S PERSONAL FIELDS ARE TOMBSTONED IN PLACE, THE ROW KEPT (merged round G37, BM-17, P16.32). An entry made
since G37 carries a SEAL: HMAC-SHA256 under the mandate's secret key (fidelity.keyed) of its personal fields
(PERSONAL: the source id, the Workstation id and the match key), and its chained digest covers every other field and
the seal, not the personal fields themselves. So an erasure replaces the subject's source id, Workstation id and match
key in the entry with the erased marker and a tombstone {erased_at, journal_id, reason}, and the chain still reads
whole; a personal field changed in any entry that is not a tombstone no longer matches its seal and the whole
crosswalk is refused (Rewritten), as before. An entry made before G37 (no seal) is digested whole and can only be
superseded, never tombstoned in place, until a PERSON'S ONE-OFF RE-SEAL (merged round G89, FU-2744: reseal(), under
a HIGH approval bound to the chain's head, its reason and the rewritten chain recorded in the crosswalk's reseals). After a whole mandate's erasure the key is gone and the seals can no longer be
checked; the chain still is. Nothing here calls a model, sets a switch or reaches the network."""
from __future__ import annotations

import datetime
import hashlib
import hmac
import logging
import re
import uuid
from typing import Any, Dict, List, Optional

from agentic_core.migration import mandate as M

logger = logging.getLogger(__name__)

EVIDENCE_STATES = ("observed", "source-confirmed", "human-confirmed", "derived", "AI-inferred", "proposed", "unknown")
#  the rules, strongest first; an exact external id is the only rule a single candidate is taken under
STRENGTH = {"exact_external_id": 3, "company_number": 2, "normalised_email": 2, "composite": 1}
MATCH_RULES = {"person": ("exact_external_id", "normalised_email"),
               "organisation": ("exact_external_id", "company_number", "composite"),
               "invoice": ("exact_external_id", "composite"),
               "record": ("exact_external_id",)}
PEOPLE = ("person",)
SECRET_WORDS = ("password", "passwd", "passphrase", "pwd", "secret", "token", "apikey", "hash", "hashed", "salt", "otp",
                "mfa", "totp", "privatekey", "session", "credential", "credentials", "pin", "pass")
SECRET_SHAPES = (re.compile(r"^\$2[abxy]?\$\d{2}\$[./A-Za-z0-9]{53}$"), re.compile(r"^\$argon2(id|i|d)\$"),
                 re.compile(r"^(pbkdf2_sha(1|256|512)|sha(1|256|512)_crypt)\$"), re.compile(r"^\{S?SHA\d*\}", re.I),
                 re.compile(r"^\$(1|5|6|y)\$[^$]{1,16}\$"), re.compile(r"^eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\."),
                 re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"))
DIRECTORY_FIELDS = ("id", "externalId", "userName", "name", "displayName", "emails", "title", "active")


class Refused(ValueError):
    def __init__(self, why: str, status: int = 422):
        super().__init__(why)
        self.status = status


class Rewritten(Refused):
    """An entry no longer matches its digest or its chain: the whole crosswalk is refused until it is restored."""


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _path(mandate_id: str):
    return M.zone_path(mandate_id, "crosswalk.json")


def _digest(body: Dict[str, Any]) -> str:
    from agentic_core.ops.approvals import canonical
    return hashlib.sha256(canonical(body).encode("utf-8")).hexdigest()


def _key(mandate_id: str, rule: str, value: Any) -> str:
    """A match key's value as a keyed digest: never the value itself. FU-2714 (merged round G24, BM-08): keyed by the
    mandate's SECRET key (fidelity.key: data/migrations/keys/<mandate_id>.key, never tracked or exported), with the
    rule in the text, so no digest can be recomputed from the mandate's id; a whole mandate's erasure removes the key."""
    from agentic_core.migration import fidelity as FD
    return FD.keyed(mandate_id, f"match|{rule}|{_normal(rule, value)}")


def _normal(rule: str, value: Any) -> str:
    s = "" if value is None else str(value)
    if rule == "normalised_email":
        return s.strip().lower()
    if rule == "company_number":
        return re.sub(r"\s+", "", s).upper()
    if rule == "composite":
        return "|".join(str(x).strip().lower() for x in (value if isinstance(value, (list, tuple)) else [value]))
    return s.strip()


def _read_raw(mandate_id: str) -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    return read_json_strict(_path(mandate_id), lambda: {"entries": [], "exceptions": []}, expect=dict)


PERSONAL = ("source_id", "ws_id", "key")


def _body(e: Dict[str, Any]) -> Dict[str, Any]:
    """What an entry's chained digest covers: every field but the digest; for a sealed entry (G37) not the personal
    fields nor the tombstone either (the seal stands for the personal fields)."""
    if "seal" in e:
        return {k: v for k, v in e.items() if k not in ("digest", "tombstone") + PERSONAL}
    return {k: v for k, v in e.items() if k != "digest"}


def _sealed_text(e: Dict[str, Any]) -> str:
    from agentic_core.ops.approvals import canonical
    return "seal|" + canonical([e.get("source_id"), e.get("ws_id"), e.get("key")])


def _seal_key(mandate_id: str) -> Optional[bytes]:
    from agentic_core.migration import fidelity as FD
    try:
        return FD.key(mandate_id, create=False)
    except FD.Refused:
        return None


def check_chain(mandate_id: str, doc: Dict[str, Any], key: Optional[bytes] = None) -> Dict[str, Any]:
    """The chain and every seal (merged round G37). key: the mandate's secret key, read when not given; with no key (a
    whole mandate's erasure removed it) the seals are not checked, the chain still is."""
    prev = None
    k = key if key is not None else _seal_key(mandate_id)
    for e in doc.get("entries") or []:
        if not isinstance(e, dict) or e.get("prev") != prev or e.get("digest") != _digest(_body(e)):
            raise Rewritten("a crosswalk entry was rewritten after it was made; the crosswalk is refused whole until "
                            "it is restored", 409)
        if "tombstone" in e:
            if "seal" not in e or (e.get("source_id"), e.get("ws_id"), e.get("key")) != (ERASED, None, None):
                raise Rewritten("a crosswalk entry was rewritten after it was made; the crosswalk is refused whole "
                                "until it is restored", 409)
        elif "seal" in e and k is not None and not hmac.compare_digest(
                str(e["seal"]), hmac.new(k, _sealed_text(e).encode("utf-8"), hashlib.sha256).hexdigest()):
            raise Rewritten("a crosswalk entry's personal fields were rewritten after it was made; the crosswalk is "
                            "refused whole until it is restored", 409)
        prev = e["digest"]
    return doc


def _read(mandate_id: str) -> Dict[str, Any]:
    return check_chain(mandate_id, _read_raw(mandate_id))


def _same_or_tombstoned(old: Any, new: Any) -> bool:
    """An entry kept as it was, or (G37) the same sealed entry with its personal fields tombstoned."""
    if old == new:
        return True
    return (isinstance(old, dict) and isinstance(new, dict) and "seal" in old and "tombstone" in new
            and "tombstone" not in old and _body(old) == _body(new)
            and (new.get("source_id"), new.get("ws_id"), new.get("key")) == (ERASED, None, None))


def _write(mandate_id: str, doc: Dict[str, Any], before: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    for key in ("entries", "exceptions"):
        kept = before.get(key) or []
        now = doc.get(key, [])[:len(kept)]
        if key == "entries" and (len(now) != len(kept) or not all(_same_or_tombstoned(a, b)
                                                                    for a, b in zip(kept, now))):
            raise Rewritten("the crosswalk is appended to, never rewritten", 409)
        if key == "exceptions" and [x.get("exception_id") for x in doc.get(key, [])[:len(kept)]] != \
                [x.get("exception_id") for x in kept]:
            raise Rewritten("the exception inbox is appended to, never rewritten", 409)
    p = _path(mandate_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(p, doc)


def _lock(mandate_id: str):
    from agentic_core.config import store_lock
    return store_lock(_path(mandate_id))


def _append(doc: Dict[str, Any], entry: Dict[str, Any], mandate_id: Optional[str] = None) -> Dict[str, Any]:
    """Append one entry, chained; sealed under the mandate's key (G37) when the key can be had (made on first use)."""
    entries = doc.setdefault("entries", [])
    entry["prev"] = entries[-1]["digest"] if entries else None
    if mandate_id is not None:
        from agentic_core.migration import fidelity as FD
        try:
            entry["seal"] = FD.keyed(mandate_id, _sealed_text(entry))
        except FD.Refused:                               # no key can be made (the mandate's erasure): digested whole
            entry.pop("seal", None)
    entry["digest"] = _digest(_body(entry))
    entries.append(entry)
    return entry


def _who(by: Any) -> Dict[str, Any]:
    from agentic_core.auth import owner_ids
    from agentic_core.auth.core import auth_enabled
    if isinstance(by, dict) and by.get("rule"):
        return {"rule": str(by["rule"])[:80]}
    from agentic_core.migration.spec import person_refusal
    why = person_refusal(by)
    if why:
        raise Refused(why, 403)
    return {"account_id": owner_ids.account_id_of(by) if auth_enabled() else None}


def ws_id_for(mandate_id: str, source: str, object_type: str, source_id: str) -> str:
    return "ws-" + hashlib.sha256(f"{mandate_id}|{source}|{object_type}|{source_id}".encode("utf-8")).hexdigest()[:20]


# ── secrets are never imported ───────────────────────────────────────────────────────────────────────────────────

def _secret_name(name: str) -> bool:
    """A field named like a password, hash or token: by its words (api_key, PasswordHash, user-token), never a part
    of a longer word (shipping, spin)."""
    words = re.sub(r"([a-z])([A-Z])", r"\1_\2", name)
    words = [w for w in re.split(r"[^a-z0-9]+", words.lower()) if w]
    joined = {a + b for a, b in zip(words, words[1:])}
    return any(w in SECRET_WORDS for w in words) or bool(joined & {"apikey", "privatekey", "accesskey"})


def secret_refusal(values: Any, path: str = "") -> Optional[str]:
    """Why these values hold a password, a hash or a token (by a field's name or a value's shape), or None."""
    if isinstance(values, dict):
        for k, v in values.items():
            name = str(k)
            if _secret_name(name) and v not in (None, "", [], {}):
                return f"a field named like a password, hash or token is never imported ({name[:40]})"
            why = secret_refusal(v, f"{path}.{name}")
            if why:
                return why
        return None
    if isinstance(values, list):
        for v in values:
            why = secret_refusal(v, path)
            if why:
                return why
        return None
    if isinstance(values, str) and any(rx.search(values.strip()) for rx in SECRET_SHAPES):
        return "a value shaped like a password hash, a token or a private key is never imported"
    return None


# ── reaching a mandate's crosswalk ───────────────────────────────────────────────────────────────────────────────

def reach(mandate_id: Any, user: Any, op: str = "read", kind: str = "migration_crosswalk") -> Dict[str, Any]:
    """The mandate when the caller may reach its crosswalk (its representative, or an administrator under a current
    grant on its customer entity); otherwise "no such mandate", exactly as for an id that names none. Merged round
    G24: the authority register, the fidelity ledger, the equivalence matrix and the SQLite source reach their
    mandate's records through this one helper too, each naming its own kind for the grant log."""
    from agentic_core.auth import owner_ids
    if not M.valid_id(mandate_id):
        raise Refused("no such mandate", 404)
    try:
        rec = M.current(mandate_id)
    except M.VersionRewritten:
        raise Refused("no such mandate", 404) from None
    if rec is None:
        raise Refused("no such mandate", 404)
    if M.is_representative(user, rec):
        return rec
    ent = M.entity_of(rec)
    if ent and owner_ids.customer_entity_of(ent) and owner_ids.admin_reach(user, ent, kind, op):
        return rec
    raise Refused("no such mandate", 404)


def entries(mandate_id: str, user: Any = None, *, checked: bool = False) -> List[Dict[str, Any]]:
    """Every entry (the chain checked). With a caller, the caller's reach is checked first."""
    if not checked:
        reach(mandate_id, user)
    return list(_read(mandate_id).get("entries") or [])


def current(mandate_id: str, source: str, object_type: str, source_id: str) -> Optional[Dict[str, Any]]:
    """The newest entry for this key that no later entry supersedes."""
    es = [e for e in _read(mandate_id).get("entries") or []
          if (e["source"], e["object_type"], e["source_id"]) == (source, object_type, str(source_id))]
    gone = {e.get("supersedes") for e in _read(mandate_id).get("entries") or [] if e.get("supersedes")}
    live = [e for e in es if e["entry_id"] not in gone]
    return live[-1] if live else None


def exceptions(mandate_id: str, user: Any) -> List[Dict[str, Any]]:
    reach(mandate_id, user)
    return list(_read(mandate_id).get("exceptions") or [])


# ── resolving ────────────────────────────────────────────────────────────────────────────────────────────────────

def _check_type(object_type: str) -> tuple:
    rules = MATCH_RULES.get(object_type)
    if rules is None:
        raise Refused(f"an object type whose match rules are declared: {', '.join(MATCH_RULES)}")
    return rules


def resolve(mandate_id: str, source: str, object_type: str, source_id: Any, keys: Dict[str, Any],
            candidates: List[Dict[str, Any]], *, by: Any = None) -> Dict[str, Any]:
    """One source record to a Workstation id. keys: the record's own key values by rule. candidates: existing
    Workstation records {ws_id, keys: {rule: value}}. Returns {"entry": ...} or {"exception": ...}: two or more
    candidates, one under a weaker rule, or any candidate for a person, make an exception, never a guess."""
    rules = _check_type(object_type)
    sid = str(source_id)[:200]
    if not sid or not isinstance(source, str) or not source:
        raise Refused("a crosswalk key names its source and its source id")
    why = secret_refusal(keys)
    if why:
        raise Refused(why)
    who = {"rule": "deterministic match"} if by is None else _who(by)
    mine = {r: _key(mandate_id, r, keys.get(r)) for r in rules if keys.get(r) not in (None, "", [])}
    found: Dict[str, List[str]] = {}
    for r in rules:
        if r not in mine:
            continue
        hits = sorted({c.get("ws_id") for c in candidates if isinstance(c, dict) and isinstance(c.get("ws_id"), str)
                       and (c.get("keys") or {}).get(r) not in (None, "", [])
                       and hmac.compare_digest(_key(mandate_id, r, c["keys"][r]), mine[r])})
        if hits:
            found[r] = hits
    with _lock(mandate_id):
        doc = _read(mandate_id)
        before = {"entries": list(doc.get("entries") or []), "exceptions": list(doc.get("exceptions") or [])}
        have = None
        gone = {e.get("supersedes") for e in doc["entries"] if e.get("supersedes")}
        for e in doc["entries"]:
            if (e["source"], e["object_type"], e["source_id"]) == (source, object_type, sid) and e["entry_id"] not in gone:
                have = e
        if have is not None:
            return {"entry": have}
        all_hits = sorted({w for hs in found.values() for w in hs})
        best = max(found, key=lambda r: STRENGTH[r]) if found else None
        why_exc = None
        if len(all_hits) >= 2:
            why_exc = "two or more candidates: an exception for a person, never a guess"
        elif all_hits and object_type in PEOPLE:
            why_exc = "people are never merged automatically: a person decides (migration.remediate_sensitive)"
        elif all_hits and best != "exact_external_id":
            why_exc = f"one candidate under a weaker rule ({best}): an exception for a person, never a guess"
        if why_exc:
            exc = {"exception_id": "xw-" + uuid.uuid4().hex[:16], "source": source, "object_type": object_type,
                   "source_id": sid, "candidates": all_hits, "rules": {r: hs for r, hs in found.items()},
                   "why": why_exc, "at": _now(), "state": "open", "decision": None}
            doc.setdefault("exceptions", []).append(exc)
            _write(mandate_id, doc, before)
            return {"exception": exc}
        if all_hits:
            entry = {"ws_id": all_hits[0], "rule": "exact_external_id", "evidence_state": "source-confirmed",
                     "key": mine.get("exact_external_id")}
        else:
            entry = {"ws_id": ws_id_for(mandate_id, source, object_type, sid), "rule": "new: no candidate",
                     "evidence_state": "derived", "key": None}
        e = _append(doc, {"entry_id": "xe-" + uuid.uuid4().hex[:16], "source": source, "object_type": object_type,
                          "source_id": sid, **entry, "at": _now(), "by": who, "supersedes": None}, mandate_id)
        _write(mandate_id, doc, before)
        return {"entry": e}


def record(mandate_id: str, source: str, object_type: str, source_id: str, ws_id: str, rule: str) -> Dict[str, Any]:
    """An entry made by a declared rule with no candidate to weigh (execute.py's upsert: the id derived from the
    mandate and the source reference). The existing current entry is returned when there is one.

    Review 2 of G16: a person's record is never entered here (resolve() weighs its candidates and decide() joins it
    under its HIGH approval), and an id that another key's current entry already holds is refused: two source records
    are never joined to one Workstation id without a person."""
    _check_type(object_type)
    if object_type in PEOPLE:
        raise Refused("a person's record goes through resolve() and a person's decide(), never a rule's record()", 403)
    with _lock(mandate_id):
        doc = _read(mandate_id)
        before = {"entries": list(doc.get("entries") or []), "exceptions": list(doc.get("exceptions") or [])}
        gone = {e.get("supersedes") for e in doc["entries"] if e.get("supersedes")}
        for e in doc["entries"]:
            if (e["source"], e["object_type"], e["source_id"]) == (source, object_type, source_id) \
                    and e["entry_id"] not in gone:
                return e
        if any(e["ws_id"] == ws_id and e["entry_id"] not in gone for e in doc["entries"]):
            raise Refused("this Workstation id is already another source record's: joining two records is a "
                          "person's decision, never a rule's", 409)
        e = _append(doc, {"entry_id": "xe-" + uuid.uuid4().hex[:16], "source": source, "object_type": object_type,
                          "source_id": str(source_id)[:200], "ws_id": ws_id, "rule": rule[:80],
                          "evidence_state": "derived", "key": None, "at": _now(), "by": {"rule": rule[:80]},
                          "supersedes": None}, mandate_id)
        _write(mandate_id, doc, before)
        return e


def supersede(mandate_id: str, entry_id: str, ws_id: str, *, by: Any, why: str) -> Dict[str, Any]:
    """A correction: a NEW entry that supersedes the old one (which is kept as it was). A person only; a person's
    record is moved onto another id only through decide() with its HIGH approval."""
    who = _who(by)
    if "rule" in who:                                   # review 2 of G16: a correction is a person's, never a rule's
        raise Refused("an entry is superseded by a person, never by a rule", 403)
    if not isinstance(ws_id, str) or not re.fullmatch(r"ws-[0-9a-f]{20}", ws_id):
        raise Refused("a Workstation id is ws- and 20 hex characters")
    with _lock(mandate_id):
        doc = _read(mandate_id)
        before = {"entries": list(doc.get("entries") or []), "exceptions": list(doc.get("exceptions") or [])}
        gone = {e.get("supersedes") for e in doc["entries"] if e.get("supersedes")}
        old = next((e for e in doc["entries"] if e["entry_id"] == entry_id), None)
        if old is None:
            raise Refused("no such entry", 404)
        if entry_id in gone:
            raise Refused("this entry is already superseded; supersede the current one")
        if old["object_type"] in PEOPLE:
            raise Refused("a person's record is joined to another id only by decide() under migration."
                          "remediate_sensitive (HIGH)", 403)
        e = _append(doc, {"entry_id": "xe-" + uuid.uuid4().hex[:16], "source": old["source"],
                          "object_type": old["object_type"], "source_id": old["source_id"], "ws_id": ws_id,
                          "rule": "superseded by a person", "evidence_state": "human-confirmed", "key": old.get("key"),
                          "at": _now(), "by": who, "supersedes": entry_id, "why": str(why or "")[:200]}, mandate_id)
        _write(mandate_id, doc, before)
        return e


def decide(mandate_id: str, exception_id: str, ws_id: Optional[str], *, by: Any,
           approval_id: Optional[str] = None) -> Dict[str, Any]:
    """A person decides an exception: one of its candidates, or None for a new id. For a person record, joining it to
    a candidate needs the HIGH approval of migration.remediate_sensitive (bound to the exception and the id, the
    Board's ratification of another person's approval), read now through approvals.authorise."""
    who = _who(by)
    if "rule" in who:
        raise Refused("an exception is decided by a person, never by a rule", 403)
    doc0 = _read(mandate_id)
    exc = next((x for x in doc0.get("exceptions") or [] if x.get("exception_id") == exception_id), None)
    if exc is None:
        raise Refused("no such exception", 404)
    if exc.get("state") != "open":
        raise Refused("this exception was decided")
    if ws_id is not None and ws_id not in exc["candidates"]:
        raise Refused("a decision names one of the exception's candidates, or a new id")
    if ws_id is not None and exc.get("source_id") == ERASED:             # review 1 of G180
        raise Refused(ERASED_SAID, 409)
    if exc["object_type"] in PEOPLE and ws_id is not None:
        _approved_merge(mandate_id, exception_id, ws_id, approval_id)
    target = ws_id or ws_id_for(mandate_id, exc["source"], exc["object_type"], exc["source_id"])
    from agentic_core.migration import execute as X
    ex: Optional[Dict[str, Any]] = None
    with X.held(mandate_id), _lock(mandate_id):
        doc = _read(mandate_id)
        before = {"entries": list(doc.get("entries") or []), "exceptions": list(doc.get("exceptions") or [])}
        x = next(x for x in doc["exceptions"] if x.get("exception_id") == exception_id)
        if x.get("state") != "open":
            raise Refused("this exception was decided")
        if ws_id is not None and x.get("source_id") == ERASED:
            raise Refused(ERASED_SAID, 409)
        if exc["object_type"] in PEOPLE and ws_id is not None:
            #  review 1 of G180 - read again where it takes effect, and its single use taken with the write: a record put
            #  back does not make a used approval good again
            ex = _approved_merge(mandate_id, exception_id, ws_id, approval_id)
            _unused(ex, doc, "merge")
        e = _append(doc, {"entry_id": "xe-" + uuid.uuid4().hex[:16], "source": exc["source"],
                          "object_type": exc["object_type"], "source_id": exc["source_id"], "ws_id": target,
                          "rule": "decided by a person" + (" (a new id)" if ws_id is None else ""),
                          "evidence_state": "human-confirmed", "key": None, "at": _now(), "by": who,
                          "supersedes": None, "exception_id": exception_id,
                          **({"approval_id": approval_id} if approval_id else {})}, mandate_id)
        x["state"] = "decided"
        x["decision"] = {"entry_id": e["entry_id"], "at": e["at"]}
        _write(mandate_id, doc, before)
        if ex is not None:
            _use_up(ex)
        return e


def to_put_right(mandate_id: str, args: Any, user: Any) -> Optional[Dict[str, Any]]:
    """G180 (FU-3497) - what one waiting migration.remediate_sensitive would put right, read from its own arguments for a
    reader of this mandate (reach: anyone else meets the unknown id's 404): a join's exception and the id it would be
    joined to, a re-seal's entries, or a plan step. None where they name nothing that is open here now."""
    reach(mandate_id, user)
    a = args if isinstance(args, dict) else {}
    if set(a) == {"exception_id", "ws_id"}:
        x = next((x for x in _read(mandate_id).get("exceptions") or [] if x.get("exception_id") == a["exception_id"]), None)
        if x is None or x.get("state") != "open" or a["ws_id"] not in (x.get("candidates") or []) \
                or x.get("source_id") == ERASED:
            return None
        rows = _read(mandate_id).get("entries") or []
        gone = {e.get("supersedes") for e in rows if e.get("supersedes")}
        return {"join": x, "ws_id": a["ws_id"], "existing": [
            e for e in rows if e.get("ws_id") == a["ws_id"] and e["entry_id"] not in gone and "tombstone" not in e][:20]}
    if "reseal" in a:
        return {"reseal": len(a["entries"])} if a == reseal_args(mandate_id) and a["entries"] else None
    from agentic_core.migration import execute as X
    st = (X.state(mandate_id).get("steps") or {}).get(a["step_id"]) if isinstance(a.get("step_id"), str) else None
    return {"step": a["step_id"]} if isinstance(st, dict) and a == X.execution_args(mandate_id, st) else None


def merge_args(exception_id: str, ws_id: str) -> Dict[str, Any]:
    return {"exception_id": exception_id, "ws_id": ws_id}


def names_approval(mandate_id: str, aid: str, doc: Optional[Dict[str, Any]] = None) -> bool:
    """Whether a write of this crosswalk names the approval it stood on: that act is made, whatever else was cut off."""
    d = _read(mandate_id) if doc is None else doc
    return any(r.get("approval_id") == aid for k in ("entries", "reseals") for r in d.get(k) or [])


def _unused(ex: Dict[str, Any], doc: Dict[str, Any], what: str) -> None:
    """Review 1 of G180 - Refused where the approval was used: by the approvals' own record, or by this crosswalk's (each
    write names its approval, so an act cut off between its write and _use_up is still never done twice on one)."""
    from agentic_core.ops import approvals as A
    aid = ex["approval_id"]
    if names_approval("", aid, doc):
        raise Refused(f"the {what}'s approval does not hold (used): it was used in this crosswalk already", 403)
    try:
        A.refuse_used(ex)
    except A.Refused as r:
        raise Refused(f"the {what}'s approval does not hold ({r.code}): {r.reason}"[:300], 403) from None


def _use_up(ex: Dict[str, Any]) -> None:
    """The single use taken, straight after the write it stood for and under the same locks: a full disk or a kill before
    the write uses nothing up (review 2). The act is made by now, so a failure here is no refusal of it: the crosswalk's
    own record names the approval, and _unused reads that."""
    from agentic_core.ops import approvals as A
    try:
        A.claim_exact(ex)
    except Exception as e:                              # noqa: BLE001 - said in the log; the write itself names the approval
        logger.warning("crosswalk: a used approval was not marked used (%s)", e.__class__.__name__)


def _approved_merge(mandate_id: str, exception_id: str, ws_id: str, approval_id: Optional[str]) -> Dict[str, Any]:
    """The join's approval read now, or Refused; the execution it stands for."""
    from agentic_core.migration import execute as X
    from agentic_core.ops import approvals as A
    kind = "migration.remediate_sensitive"
    if not approval_id:
        raise Refused("people are never merged automatically: joining a person's record to an existing id needs a "
                      "person's approval of migration.remediate_sensitive (HIGH)", 403)
    args = merge_args(exception_id, ws_id)
    env = A.machine_environment()[0]
    ex = {"action_id": kind, "targets": [mandate_id], "args": args, "approval_id": approval_id,
          "digest": A.execution_digest(kind, [mandate_id], args, env), "executor": dict(X.RUNNER)}
    try:
        ok = A.authorise(ex)
    except A.Refused as r:
        raise Refused(f"the merge's approval does not hold ({r.code}): {r.reason}"[:300], 403) from None
    if ok.get("ratifier") is None:
        raise Refused("a HIGH merge needs the Board's ratification of a person's approval", 403)
    why = X._standing(M.current(mandate_id), ok["approver"], ok.get("ratifier"), kind)       # both must agree (G180)
    if why:
        raise Refused(why, 403)
    return ex


ERASED_SAID = "the source record was erased: a data subject's erased record is never joined to another"


# ── a person's one-off re-seal of a crosswalk made before G37 (merged round G89, FU-2744; P16.25) ─────────────────

RESEAL_KIND = "migration.remediate_sensitive"


def unsealed(mandate_id: str, doc: Optional[Dict[str, Any]] = None) -> List[str]:
    """The ids of the entries made before G37 (no seal, no tombstone): a subject's erasure can only supersede them,
    never tombstone their source id in place. Ids only, never a field's value."""
    if doc is None:
        doc = _read(mandate_id) if _path(mandate_id).exists() else {"entries": []}
    return [e["entry_id"] for e in doc.get("entries") or [] if "seal" not in e and "tombstone" not in e]


def reseal_args(mandate_id: str, doc: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """What a person's approval of a re-seal is bound to: the mandate, the chain's head as it stands and the entries
    to be sealed. Any entry appended after the approval changes the head and voids it."""
    if doc is None:
        doc = _read(mandate_id)
    entries = doc.get("entries") or []
    return {"reseal": mandate_id, "chain_head": entries[-1]["digest"] if entries else None,
            "entries": unsealed(mandate_id, doc)}


def reseal(mandate_id: str, *, by: Any, reason: str, approval_id: Optional[str]) -> Dict[str, Any]:
    """A PERSON'S ONE-OFF RE-SEAL of a crosswalk made before G37 (FU-2744): each entry with no seal gets the seal of its
    personal fields under the mandate's key, and every entry from the first of them on is RE-CHAINED (its prev and
    digest made again; no other field changes), under a person's HIGH approval of migration.remediate_sensitive bound
    to reseal_args (the Board's ratification of another person's approval), read now through approvals.authorise, with
    the person's recorded reason. The re-seal is recorded in the crosswalk (reseals: who, when, why, the approval, the
    entry ids, the chain's head before and after), so the rewritten chain is explained, never silent. Refused: a rule
    or a machine, no reason, no approval or another one, a crosswalk with no entry made before G37 (nothing to
    re-seal: the recorded answer is unsealed() == []), a mandate whose key is gone, a crosswalk that does not read
    whole. Once sealed, a subject's erasure tombstones those entries in place (tombstone_doc); an entry of a subject
    erased BEFORE the re-seal is tombstoned by it, never sealed with the erased source id (review 1 of G89)."""
    from agentic_core.migration import fidelity as FD
    who = _who(by)
    if "rule" in who:
        raise Refused("a crosswalk is re-sealed by a person, never by a rule", 403)
    why = str(reason or "").strip()
    if not why:
        raise Refused("a re-seal records a person's reason")
    from agentic_core.migration import execute as X
    with X.held(mandate_id), _lock(mandate_id):         # review 1 of G180 - neither who agreed can end before the write
        doc = _read(mandate_id) if _path(mandate_id).exists() else {"entries": [], "exceptions": []}
        todo = unsealed(mandate_id, doc)
        if not todo:
            raise Refused("no entry of this crosswalk was made before G37: nothing to re-seal", 409)
        try:
            k = FD.key(mandate_id, create=False)
        except FD.Refused:
            raise Refused("the mandate's key is gone (or was never made): no seal can be made", 409) from None
        args = reseal_args(mandate_id, doc)
        ex = _approved_reseal(mandate_id, args, approval_id)
        _unused(ex, doc, "re-seal")
        before = args["chain_head"]
        #  review 1 of G89: a subject erased before the re-seal (their entry made before G37, so only superseded, the
        #  source id left in place) is never sealed with that source id: the re-seal completes the erasure, tombstoning
        #  the entry in place (its seal made of the erased marker, never a keyed digest of the erased id)
        by_id = {e["entry_id"]: e for e in doc["entries"]}
        erasures = {by_id[x["supersedes"]]["source_id"]: x for x in doc["entries"]
                    if x.get("rule") == "erased: a data subject" and x.get("supersedes") in by_id}
        erasures.pop(ERASED, None)
        tombstoned = []
        prev = None
        for e in doc["entries"]:
            if e["entry_id"] in todo and e.get("source_id") in erasures:
                x = erasures[e["source_id"]]
                e["source_id"], e["ws_id"], e["key"] = ERASED, None, None
                e["tombstone"] = {"erased_at": x.get("at"), "journal_id": None, "reason": str(x.get("why") or "")[:200],
                                  "erasure_entry": x["entry_id"]}
                tombstoned.append(e["entry_id"])
            if e["entry_id"] in todo:
                e["seal"] = hmac.new(k, _sealed_text(e).encode("utf-8"), hashlib.sha256).hexdigest()
            e["prev"] = prev
            e["digest"] = _digest(_body(e))
            prev = e["digest"]
        rec = {"at": _now(), "by": who, "why": why[:200], "approval_id": approval_id, "entries": list(todo),
               "erasures_completed": tombstoned, "chain_before": before, "chain_after": prev}
        doc.setdefault("reseals", []).append(rec)
        check_chain(mandate_id, doc, k)
        from agentic_core.config import atomic_write_json
        atomic_write_json(_path(mandate_id), doc)
        _use_up(ex)
    return rec


def _approved_reseal(mandate_id: str, args: Dict[str, Any], approval_id: Optional[str]) -> Dict[str, Any]:
    from agentic_core.migration import execute as X
    from agentic_core.ops import approvals as A
    if not approval_id:
        raise Refused("a re-seal rewrites the chain: it needs a person's approval of migration.remediate_sensitive "
                      "(HIGH) bound to this crosswalk's head", 403)
    env = A.machine_environment()[0]
    ex = {"action_id": RESEAL_KIND, "targets": [mandate_id], "args": args, "approval_id": approval_id,
          "digest": A.execution_digest(RESEAL_KIND, [mandate_id], args, env), "executor": dict(X.RUNNER)}
    try:
        ok = A.authorise(ex)
    except A.Refused as r:
        raise Refused(f"the re-seal's approval does not hold ({r.code}): {r.reason}"[:300], 403) from None
    if ok.get("ratifier") is None:
        raise Refused("a HIGH re-seal needs the Board's ratification of a person's approval", 403)
    why = X._standing(M.current(mandate_id), ok["approver"], ok.get("ratifier"), RESEAL_KIND)   # both (G180)
    if why:
        raise Refused(why, 403)
    return ex


# ── a data subject's erasure (FU-2712, G16's own; P16.32) ─────────────────────────────────────────────────────────

ERASED = "(erased)"


def erase_hook(mandate_id: str, source_ids: Optional[List[str]], who: Dict[str, Any], reason: str) -> int:
    """The one erasure journal's data-subject row "migrations/crosswalk" (agentic_core/auth/erase_person.py
    SUBJECT_HOOKS). source_ids None (the whole mandate's zones): the crosswalk is the mandate's record and stays. One
    subject: tombstone_doc() below. Run again by the journal's replay after a restore, it erases what the restore
    brought back and counts only that."""
    if source_ids is None:
        return 0
    refs = {str(r)[:200] for r in source_ids if isinstance(r, str)}
    if not refs or not _path(mandate_id).exists():
        return 0
    with _lock(mandate_id):
        doc = _read(mandate_id)
        before = {"entries": list(doc.get("entries") or []), "exceptions": list(doc.get("exceptions") or [])}
        n = tombstone_doc(mandate_id, doc, refs, who, reason)
        if n:
            _write(mandate_id, doc, before)
    return n


def tombstone_doc(mandate_id: str, doc: Dict[str, Any], refs: Any, who: Dict[str, Any], reason: str) -> int:
    """One data subject's erasure in a crosswalk document in hand (the live store's, or a bundle's rows a restore
    replays, migration/restore.py). Each current entry of the subject's source ids is superseded by an APPENDED,
    chained erasure entry (source id the erased marker, no Workstation id, no key); every entry naming one of them
    (merged round G37, BM-17) has its personal fields (source id, Workstation id, match key) replaced by the erased
    marker and a tombstone {erased_at, journal_id, reason}, the row kept (an entry made before G37 has no seal and is
    only superseded); each exception naming one has its source id replaced by the marker (the inbox is kept by id)."""
    from agentic_core.migration import staging as ST
    refs = {str(r)[:200] for r in refs if isinstance(r, str)}
    tomb = ST.tombstone(who, reason)
    entries = doc.setdefault("entries", [])
    gone = {e.get("supersedes") for e in entries if e.get("supersedes")}
    live = [e for e in entries if e["source_id"] in refs and e["entry_id"] not in gone]
    for e in live:
        _append(doc, {"entry_id": "xe-" + uuid.uuid4().hex[:16], "source": e["source"],
                      "object_type": e["object_type"], "source_id": ERASED, "ws_id": None,
                      "rule": "erased: a data subject", "evidence_state": "unknown", "key": None, "at": _now(),
                      "by": {k: v for k, v in dict(who or {}).items() if k != "journal_id"},
                      "supersedes": e["entry_id"], "why": str(reason or "")[:200]}, mandate_id)
    n = len(live)
    for e in entries:
        if e.get("source_id") in refs and "seal" in e and "tombstone" not in e:
            e["source_id"], e["ws_id"], e["key"] = ERASED, None, None
            e["tombstone"] = dict(tomb)
            n += int(e not in live)
    for x in doc.get("exceptions") or []:
        if x.get("source_id") in refs:
            x["source_id"] = ERASED
            x["rules"] = {}
            n += 1
    return n


def source_ids(mandate_id: str, doc: Optional[Dict[str, Any]] = None) -> List[str]:
    """Every source id the mandate's crosswalk names (and every staging reference), read raw (the replay matches a
    journal line's keyed digests against them, G37): never a value is returned to anyone but the replay."""
    from agentic_core.migration import staging as ST
    if doc is None:
        doc = _read_raw(mandate_id) if _path(mandate_id).exists() else {}
    out = {str(e.get("source_id")) for e in doc.get("entries") or [] if isinstance(e, dict)}
    out |= {str(x.get("source_id")) for x in doc.get("exceptions") or [] if isinstance(x, dict)}
    try:
        out |= set(ST._read(mandate_id)["records"])
    except Exception:                                   # noqa: BLE001 - an index that cannot be read adds nothing
        pass
    out.discard(ERASED)
    return sorted(out)


# ── directories ──────────────────────────────────────────────────────────────────────────────────────────────────

def directory_people(doc: Any) -> List[Dict[str, Any]]:
    """A SCIM-shaped directory (a JSON object with Resources) as person RECORDS: never sign-in accounts; a password,
    hash or token anywhere in it refuses the whole file."""
    if not isinstance(doc, dict) or not isinstance(doc.get("Resources"), list):
        raise Refused("a directory file is a JSON object with a Resources list")
    why = secret_refusal(doc)
    if why:
        raise Refused(why)
    out = []
    for r in doc["Resources"]:
        if not isinstance(r, dict):
            continue
        rec = {k: r.get(k) for k in DIRECTORY_FIELDS if k in r}
        emails = [e.get("value") for e in r.get("emails") or [] if isinstance(e, dict) and e.get("value")]
        out.append({"source_id": str(r.get("id") or r.get("externalId") or r.get("userName") or "")[:200],
                    "values": rec, "keys": {"exact_external_id": r.get("externalId"),
                                            "normalised_email": emails[0] if emails else None},
                    "kind": "a directory record (never a sign-in account)"})
    return out
