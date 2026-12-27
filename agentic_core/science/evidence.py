"""W2302 (merged round SC02, P10.3 clauses 1-5) - THE EVIDENCE STORE: a source, a retrieval and a cited span are records,
each owned by one person (and by an entity of theirs when made in its scope), versioned, erasable, and never written from
a model's text.

ONE FILE PER OWNER: data_path("science/evidence/<owner_key>.json"), where owner_key is the first 32 hex characters (128
bits) of the sha256 of the owner's ACCOUNT ID (the user_id an account's tokens carry, never its name: no name is in a
file's name, and an account later given a removed account's name does not inherit its evidence). The file also keeps the
full account id, and a file whose stored id is not the caller's is answered as if it did not exist, so a prefix collision
reads nothing and writes nothing. With sign-in off the one person's file is "_single" (a name no digest can take); with
sign-in on it is no account's, and only an administrator reaches its records (the rule for records with no owner). Each
change is one hold of the file's store_lock around a strict read and an atomic_write_json of the whole file.

EVERY FUNCTION TAKES (owner_id, vsb_id). owner_id is the account id (None: sign-in off; refused while sign-in is on);
vsb_id names one of the caller's own entities, read at each call through the entity rule every entity route uses
(api/vsb.entity_for_caller, M17), or None for the person's own records: an id that names another person's entity, or
none, is answered exactly as an unknown id. A record keeps the scope it was made in, and a record is only reached in it
(a reader that takes the whole file says ANY). Every id is checked against its own shape before it is looked up.

A SOURCE: ids (doi normalised: lower case, "https://doi.org/" and "doi:" taken off, trailing dots and space removed;
pmid, pmcid, arxiv, provider_ids), title, venue, publisher, type, language and authors, each {value, said_by} as given
(authors kept as the provider's list, shown only inside the source's own record); dates, one {value, said_by} per kind
(published_print, published_online, posted, indexed, updated, retrieved; another kind is refused by name, never merged
into one of these); rights (abstract_available, full_text_available, oa_status, licence_url, abstract_may_be_stored and
full_text_may_be_stored, both false unless said); status (retracted | corrected | expression_of_concern | none_known,
or not_checked until a check says, with notice_id, said_by and checked_at; a re-retrieval that says no status keeps
the one the record had); raw_digest (the sha256 of the BYTES
RECEIVED when a provider's bytes are given; otherwise of the record as given, re-serialised with sorted keys, and it
says which); versions (a re-retrieval that changes a field appends {at, changed_fields, before}; at most VERSIONS_KEPT
are kept and the count dropped is said); provenance (the envelope's field names, record_kind "source"); origin: provider
| entered_by_person | upload. A key outside the declared set is refused by name. A RETRIEVAL is the container a
search's manifest fills (W2306): id, question, created_at, owner and scope, an empty plan and providers. A SPAN: the
source it is in, where (abstract | full_text | upload, section, start, end, page) and its text only where the source's
rights allow keeping it; otherwise text is null and its digest and length are kept.

NEVER FROM A MODEL: add_source and add_span refuse any origin but the three (claims.add_interpretation keeps a
person's own words with their account id); and model_fed_writers() (held by test_w2302_) walks agentic_core: no module
that reaches the gateway, the orchestrator or ai_text, itself or through a module it imports that does, may reach a
writer of person-entered or retrieved text, by any name. A module that needs both is split.

ERASURE: agentic_core.retention erases a person's whole file by their account id (every source, span text, claim and
link in it); the "_single" file names no account and is kept. Nothing here says a source is right: a record says what
was received or entered, and who said each part.
"""
from __future__ import annotations

import ast
import copy
import hashlib
import json
import pathlib
import re
import time
import uuid
from typing import Any, Callable, Dict, Optional

from agentic_core.config import StoreUnavailable, atomic_write_json, data_path, read_json_strict, store_lock

SINGLE = "_single"
KEY_HEX = 32
ORIGINS = ("provider", "entered_by_person", "upload")
DATE_KINDS = ("published_print", "published_online", "posted", "indexed", "updated", "retrieved")
STATUS_STATES = ("retracted", "corrected", "expression_of_concern", "none_known", "not_checked")
SPAN_KINDS = ("abstract", "full_text", "upload")
VERSIONS_KEPT = 50
SAID_FIELDS = ("title", "venue", "publisher", "type", "language", "authors")
SOURCE_KEYS = frozenset(("ids", "provider", "dates", "rights", "status") + SAID_FIELDS)
ID_KEYS = frozenset(("doi", "pmid", "pmcid", "arxiv", "provider_ids"))
RIGHTS_KEYS = frozenset(("abstract_available", "full_text_available", "oa_status", "licence_url",
                         "abstract_may_be_stored", "full_text_may_be_stored", "said_by"))
STATUS_KEYS = frozenset(("state", "notice_id", "said_by", "checked_at"))
WHERE_KEYS = frozenset(("kind", "section", "start", "end", "page"))
#  what a record of each kind is called in the file and the shape of its id
MAPS = {"source": "sources", "retrieval": "retrievals", "span": "spans", "claim": "claims", "link": "links"}
PREFIX = {"source": "src", "retrieval": "ret", "span": "spn", "claim": "clm", "link": "lnk"}
_ID = re.compile(r"(src|ret|spn|clm|lnk)-[0-9a-f]{16}")
_VSB = re.compile(r"[A-Za-z0-9_-]{1,128}")
_DATE = re.compile(r"\d{4}(-\d{2}(-\d{2}(T\d{2}:\d{2}(:\d{2}(\.\d{1,6})?)?(Z|[+-]\d{2}:?\d{2})?)?)?)?")
_DOI = re.compile(r"10\.\d{4,9}/\S+")
ANY = object()                         # a reader's scope: the whole of the owner's file
WHO_SAID = {"entered_by_person": "the person who entered it", "upload": "the uploaded file"}
#  SC02 review 2 - what each read says it is ("kept as given" was not true: a DOI is put in one form, and a span's text
#  is kept only while the rights allow it)
NOTHING_CHECKED = ("A record of what was received or entered, each part with who said it (its ids put in one form: a DOI "
                   "in lower case, without its address); this platform has not checked what it says.")
SPAN_SAID = ("A cited span as it was recorded: where it is in its source, and its text only while the source's rights "
             "allow keeping it (otherwise the text's digest and length); this platform has not checked what it says.")
TEXT_NOT_KEPT = ("the source's rights do not allow its {kind} text to be kept here, so only the text's digest and "
                 "length are kept")


class Refused(ValueError):
    """A write that is refused: `reason` is a short code, `detail` a sentence naming what was refused."""

    def __init__(self, reason: str, detail: str):
        self.reason, self.detail = reason, detail
        super().__init__(f"{reason}: {detail}")


class Unknown(Refused):
    """An id this caller cannot reach: one that names nothing and one that names another person's record or entity
    are this one answer."""

    def __init__(self, what: str):
        super().__init__("unknown", f"no {what} of that id")


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def owner_key(owner_id: Optional[str]) -> str:
    """The file's name for an owner: SINGLE for sign-in off (owner_id None), else the account id's digest prefix."""
    if owner_id is None:
        return SINGLE
    return hashlib.sha256(str(owner_id).encode("utf-8")).hexdigest()[:KEY_HEX]


def _path(key: str) -> pathlib.Path:
    """The one place this store's file is named (the retention walk finds it here)."""
    return pathlib.Path(data_path(f"science/evidence/{key}.json"))


def _owner(owner_id: Optional[str]) -> Optional[str]:
    from agentic_core.auth.core import auth_enabled
    if owner_id is None:
        if auth_enabled():
            raise Refused("no_owner", "sign-in is on, so a record needs the account id it belongs to")
        return None
    if not isinstance(owner_id, str) or not owner_id.strip():
        raise Refused("no_owner", "a record's owner is an account id")
    return owner_id


def _empty(owner_id: Optional[str]) -> Dict[str, Any]:
    return {"owner_id": owner_id, **{m: {} for m in MAPS.values()}}


def _load(path: pathlib.Path, owner_id: Optional[str]) -> Optional[Dict[str, Any]]:
    """The owner's file read whole, or None when it is not theirs (another id under the same digest prefix)."""
    doc = read_json_strict(path, missing=lambda: _empty(owner_id), expect=dict)
    if doc.get("owner_id") != owner_id:
        return None
    for m in MAPS.values():
        if not isinstance(doc.get(m), dict):
            raise StoreUnavailable(path, f"its {m} are not a map")
    return doc


def read(owner_id: Optional[str]) -> Dict[str, Any]:
    """The caller's whole file (an empty one when there is none; never another owner's)."""
    owner_id = _owner(owner_id)
    return _load(_path(owner_key(owner_id)), owner_id) or _empty(owner_id)


def mutate(owner_id: Optional[str], change: Callable[[Dict[str, Any]], Any], again: bool = False) -> Any:
    """One hold of the file's lock: read whole, change, write whole. CHANGE raises Refused to write nothing. AGAIN is the erasure
    journal's replay alone (auth/one_delete.py): a delete made while sign-in was off is made again in the same file once it is on."""
    owner_id = owner_id if again else _owner(owner_id)
    path = _path(owner_key(owner_id))
    with store_lock(path):
        doc = _load(path, owner_id)
        if doc is None:
            raise Refused("store_taken", "the file this account's records would be kept in holds another account's "
                                         "records, so nothing was written")
        out = change(doc)
        atomic_write_json(path, doc)
        return out


def check_scope(owner_id: Optional[str], vsb_id) -> Optional[str]:
    """A scope the caller may use: None (their own records), or one of their own entities read now by the M17 rule.
    An id of another person's entity, of none, or of a malformed shape is answered as an unknown entity."""
    if vsb_id is None or vsb_id is ANY:
        return vsb_id
    if not isinstance(vsb_id, str) or not _VSB.fullmatch(vsb_id):
        raise Unknown("entity")
    from agentic_core.api.vsb import entity_for_caller
    user = None
    if owner_id is not None:
        user = _account(owner_id)
        if user is None:
            raise Unknown("entity")
    if entity_for_caller(vsb_id, user) is None:
        raise Unknown("entity")
    return vsb_id


def _account(owner_id: str) -> Optional[Dict[str, Any]]:
    """The account record whose user_id is OWNER_ID, read whole from the users store (None when no account holds it);
    a users store that cannot be read whole refuses the write (it is never read as empty)."""
    from agentic_core.auth import core
    try:
        users = core._load_users_strict()
    except Exception:
        raise Refused("users_unread", "the users store could not be read whole, so no entity is read for the caller") \
            from None
    for rec in (users or {}).values():
        if isinstance(rec, dict) and rec.get("user_id") == owner_id:
            return rec
    return None


def find(doc: Dict[str, Any], kind: str, rid, vsb_id) -> Dict[str, Any]:
    """The record of KIND with id RID in DOC, in the scope VSB_ID (ANY: any scope), or Unknown."""
    if not isinstance(rid, str) or not _ID.fullmatch(rid) or not rid.startswith(PREFIX[kind] + "-"):
        raise Unknown(kind)
    rec = doc[MAPS[kind]].get(rid)
    if not isinstance(rec, dict) or (vsb_id is not ANY and rec.get("vsb_id") != vsb_id):
        raise Unknown(kind)
    return rec


def new_id(kind: str) -> str:
    return f"{PREFIX[kind]}-{uuid.uuid4().hex[:16]}"


def only_keys(given: Dict[str, Any], allowed, what: str) -> None:
    """A key outside the declared set is refused, by name."""
    if not isinstance(given, dict):
        raise Refused("not_a_record", f"{what} is a JSON object")
    for k in given:
        if k not in allowed:
            raise Refused("undeclared_field", f"{what} has no field {k!r}: its fields are {', '.join(sorted(allowed))}")


def check_origin(origin, what: str) -> str:
    if origin not in ORIGINS:
        raise Refused("origin_refused", f"{what} comes only from a provider, a person or an upload "
                                        f"({', '.join(ORIGINS)}), never {origin!r}: nothing here is written from a "
                                        "model's text")
    return origin


# ── a source's fields ─────────────────────────────────────────────────────────────────────────────────────────────
def normalise_doi(doi) -> Optional[str]:
    """Lower case; "https://doi.org/", "http://dx.doi.org/" and "doi:" taken off; trailing dots and space removed."""
    if doi is None:
        return None
    d = str(doi).strip().lower()
    for pre in ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "http://dx.doi.org/", "doi:"):
        if d.startswith(pre):
            d = d[len(pre):].strip()
    d = d.rstrip(". \t\r\n")
    if not _DOI.fullmatch(d):
        raise Refused("not_a_doi", f"{str(doi)[:80]!r} is not a DOI (10.<registrant>/<suffix>)")
    return d


def _ids(given) -> Dict[str, Any]:
    given = given or {}
    only_keys(given, ID_KEYS, "a source's ids")
    pmcid = given.get("pmcid")
    pids = given.get("provider_ids") or {}
    if not isinstance(pids, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in pids.items()):
        raise Refused("bad_ids", "provider_ids maps a provider's name to its id for the source")
    out = {"doi": normalise_doi(given.get("doi")),
           "pmid": str(given["pmid"]).strip() if given.get("pmid") not in (None, "") else None,
           "pmcid": str(pmcid).strip().upper() if pmcid not in (None, "") else None,
           "arxiv": str(given["arxiv"]).strip() if given.get("arxiv") not in (None, "") else None,
           "provider_ids": dict(sorted(pids.items()))}
    if out["pmid"] is not None and not out["pmid"].isdigit():
        raise Refused("bad_ids", "a PMID is digits")
    if out["pmcid"] is not None and not re.fullmatch(r"PMC\d+", out["pmcid"]):
        raise Refused("bad_ids", "a PMCID is PMC and digits")
    return out


def _said(value, default_by: str, field: str) -> Optional[Dict[str, Any]]:
    """A field as {value, said_by}: a bare value takes the record's own sayer; a said_by is never left out."""
    if value is None:
        return None
    if isinstance(value, dict):
        only_keys(value, ("value", "said_by"), f"a source's {field}")
        v, by = value.get("value"), value.get("said_by") or default_by
    else:
        v, by = value, default_by
    if not isinstance(by, str) or not by.strip():
        raise Refused("no_said_by", f"a source's {field} says who said it")
    try:
        json.dumps(v, allow_nan=False)                 # a value that is not plain JSON is refused here
    except (TypeError, ValueError):
        raise Refused("not_json", f"a source's {field} is plain JSON") from None
    return {"value": copy.deepcopy(v), "said_by": by.strip()}


def _dates(given, default_by: str) -> Dict[str, Any]:
    given = given or {}
    if not isinstance(given, dict):
        raise Refused("bad_dates", "a source's dates map a date's kind to it")
    out = {}
    for kind, d in given.items():
        if kind not in DATE_KINDS:
            raise Refused("undeclared_date_kind", f"{kind!r} is not a date kind: the kinds are "
                                                  f"{', '.join(DATE_KINDS)}, each kept apart")
        s = _said(d, default_by, f"date {kind}")
        if s is None:
            continue
        if not isinstance(s["value"], str) or not _DATE.fullmatch(s["value"]):
            raise Refused("bad_date", f"the date {kind} is not a date (YYYY, YYYY-MM, YYYY-MM-DD or a time)")
        out[kind] = s
    return out


def _rights(given, default_by: str) -> Dict[str, Any]:
    given = given or {}
    only_keys(given, RIGHTS_KEYS, "a source's rights")
    out = {"abstract_available": given.get("abstract_available"),
           "full_text_available": given.get("full_text_available"),
           "oa_status": given.get("oa_status"), "licence_url": given.get("licence_url"),
           "abstract_may_be_stored": given.get("abstract_may_be_stored", False),
           "full_text_may_be_stored": given.get("full_text_may_be_stored", False),
           "said_by": given.get("said_by") or default_by}
    for k in ("abstract_may_be_stored", "full_text_may_be_stored"):
        if not isinstance(out[k], bool):
            raise Refused("bad_rights", f"rights.{k} is true or false")
    for k in ("abstract_available", "full_text_available"):
        if out[k] is not None and not isinstance(out[k], bool):
            raise Refused("bad_rights", f"rights.{k} is true, false or not said")
    return out


def _status(given) -> Dict[str, Any]:
    given = given or {}
    only_keys(given, STATUS_KEYS, "a source's status")
    state = given.get("state", "not_checked")
    if state not in STATUS_STATES:
        raise Refused("bad_status", f"a source's status is one of {', '.join(STATUS_STATES)}")
    out = {"state": state, "notice_id": given.get("notice_id"), "said_by": given.get("said_by"),
           "checked_at": given.get("checked_at")}
    if state != "not_checked" and not (out["said_by"] and out["checked_at"]):
        raise Refused("bad_status", f"a status of {state} says who said it and when it was checked")
    return out


def _digest(raw: Optional[bytes], record: Dict[str, Any]) -> Dict[str, Any]:
    if raw is not None:
        if not isinstance(raw, (bytes, bytearray)):
            raise Refused("bad_raw", "the provider's response is given as the bytes received")
        return {"sha256": hashlib.sha256(bytes(raw)).hexdigest(), "of": "the bytes received, before any parsing"}
    canon = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return {"sha256": hashlib.sha256(canon).hexdigest(),
            "of": "no response bytes were received: the record as given, re-serialised with sorted keys"}


def _provenance(origin: str, sayer: str) -> Dict[str, Any]:
    """The envelope's field names (api/_ai_provenance), for a record nothing composed."""
    return {"record_kind": "source", "posture": "a record, never composed", "served_by": sayer,
            "is_external": origin == "provider", "evidence_level": None,
            "evidence_basis": NOTHING_CHECKED}


#  the fields a re-retrieval compares (the retrieved date is the act of retrieving, not what the source says)
_COMPARED = SAID_FIELDS + ("ids", "rights", "status", "origin")


def _changes(old: Dict[str, Any], new: Dict[str, Any]) -> Dict[str, Any]:
    before = {f: old.get(f) for f in _COMPARED if old.get(f) != new.get(f)}
    od, nd = old.get("dates") or {}, new.get("dates") or {}
    for kind in DATE_KINDS:
        if kind != "retrieved" and od.get(kind) != nd.get(kind):
            before[f"dates.{kind}"] = od.get(kind)
    return before


def _same_work(rec: Dict[str, Any], ids: Dict[str, Any]) -> bool:
    mine = rec.get("ids") or {}
    if any(ids.get(k) and mine.get(k) == ids.get(k) for k in ("doi", "pmid", "pmcid", "arxiv")):
        return True
    theirs = mine.get("provider_ids") or {}
    return any(theirs.get(p) == v for p, v in (ids.get("provider_ids") or {}).items())


# ── the writers (never from a model's text) ───────────────────────────────────────────────────────────────────────
def add_source(owner_id: Optional[str], vsb_id: Optional[str], record: Dict[str, Any], origin: str,
               raw: Optional[bytes] = None) -> Dict[str, Any]:
    """A source as a provider returned it, a person entered it or an upload held it. The same work again (a matching
    DOI, PMID, PMCID, arXiv id or provider id, in the same scope) is a re-retrieval: what changed is kept as a version
    and the record takes the new values; nothing changed appends nothing."""
    check_origin(origin, "a source")
    only_keys(record, SOURCE_KEYS, "a source")
    provider = record.get("provider")
    if origin == "provider" and not (isinstance(provider, str) and provider.strip()):
        raise Refused("no_provider", "a source from a provider names the provider")
    sayer = provider.strip() if origin == "provider" else WHO_SAID[origin]
    vsb_id = check_scope(owner_id, vsb_id)
    ids = _ids(record.get("ids"))
    rec = {"ids": ids, **{f: _said(record.get(f), sayer, f) for f in SAID_FIELDS},
           "dates": _dates(record.get("dates"), sayer), "rights": _rights(record.get("rights"), sayer),
           "status": _status(record.get("status")), "origin": origin,
           "provider": sayer if origin == "provider" else None}
    if rec["title"] is None and not any(ids.get(k) for k in ("doi", "pmid", "pmcid", "arxiv")) and not ids["provider_ids"]:
        raise Refused("no_identity", "a source has a title or an id")
    if origin == "provider" and "retrieved" not in rec["dates"]:
        rec["dates"]["retrieved"] = {"value": _now(), "said_by": "this platform"}
    digest = _digest(raw, record)
    at = _now()

    def change(doc):
        same = [r for r in doc["sources"].values() if isinstance(r, dict) and r.get("vsb_id") == vsb_id
                and _same_work(r, ids)]
        if same:
            old = same[0]
            new = dict(rec)
            #  SC02 review 2 - a retrieval that says no status keeps the status the record had: a retraction or a
            #  correction a check recorded is never turned back into not_checked by a provider that did not say
            if "status" not in record and isinstance(old.get("status"), dict):
                new["status"] = copy.deepcopy(old["status"])
            before = _changes(old, new)
            if before:
                old.setdefault("versions", []).append({"at": at, "changed_fields": sorted(before), "before": before,
                                                       "raw_digest_before": old.get("raw_digest")})
                if len(old["versions"]) > VERSIONS_KEPT:
                    drop = len(old["versions"]) - VERSIONS_KEPT
                    old["versions"] = old["versions"][drop:]
                    old["versions_dropped"] = int(old.get("versions_dropped") or 0) + drop
            old.update(new)                     # the record takes what this retrieval says, dates whole
            old.update({"raw_digest": digest, "updated_at": at, "provenance": _provenance(origin, sayer)})
            _withdraw_text(doc, old, at)
            return copy.deepcopy(old)
        sid = new_id("source")
        doc["sources"][sid] = {"id": sid, "vsb_id": vsb_id, **rec, "raw_digest": digest, "versions": [],
                               "versions_kept": VERSIONS_KEPT, "provenance": _provenance(origin, sayer),
                               "created_at": at, "updated_at": at}
        return copy.deepcopy(doc["sources"][sid])
    return mutate(owner_id, change)


def add_retrieval(owner_id: Optional[str], vsb_id: Optional[str], question: str) -> Dict[str, Any]:
    """The container a search's manifest fills (W2306 adds its fields): its question, owner and scope."""
    if not isinstance(question, str) or not question.strip():
        raise Refused("no_question", "a retrieval names the question it is for")
    vsb_id = check_scope(owner_id, vsb_id)

    def change(doc):
        rid = new_id("retrieval")
        doc["retrievals"][rid] = {"id": rid, "question": question.strip(), "created_at": _now(),
                                  "owner_id": doc.get("owner_id"), "vsb_id": vsb_id, "plan": {}, "providers": []}
        return copy.deepcopy(doc["retrievals"][rid])
    return mutate(owner_id, change)


def text_may_be_kept(source: Dict[str, Any], kind: str) -> bool:
    rights = source.get("rights") or {}
    return rights.get("abstract_may_be_stored") is True if kind == "abstract" else \
        rights.get("full_text_may_be_stored") is True


def _withdraw_text(doc: Dict[str, Any], source: Dict[str, Any], at: str) -> None:
    """SC02 review 1 - a later retrieval whose rights no longer allow a span's text to be kept takes the text out of
    every span of that source (its digest and length stay): the text is kept only while the rights allow it."""
    for span in doc["spans"].values():
        if not isinstance(span, dict) or span.get("source_id") != source.get("id") or span.get("text") is None:
            continue
        kind = (span.get("where") or {}).get("kind")
        if not text_may_be_kept(source, kind):
            span.update({"text": None, "text_kept": False, "text_withdrawn_at": at,
                         "text_basis": TEXT_NOT_KEPT.format(kind=str(kind).replace("_", " ")) +
                         " (the rights a later retrieval gave no longer allow it, so the text kept before was removed)"})


def add_span(owner_id: Optional[str], vsb_id: Optional[str], source_id: str, where: Dict[str, Any], text: str,
             origin: str) -> Dict[str, Any]:
    """A cited span of one of the caller's own sources, in the same scope. Its text is kept only where the source's
    rights allow (abstract: abstract_may_be_stored; full text and an upload's text: full_text_may_be_stored);
    otherwise text is null and the text's sha256 and length are kept."""
    check_origin(origin, "a span")
    only_keys(where, WHERE_KEYS, "a span's where")
    if where.get("kind") not in SPAN_KINDS:
        raise Refused("bad_where", f"a span's where.kind is one of {', '.join(SPAN_KINDS)}")
    for k in ("start", "end", "page"):
        v = where.get(k)
        if v is not None and (not isinstance(v, int) or isinstance(v, bool) or v < 0):
            raise Refused("bad_where", f"a span's where.{k} is a whole number from 0")
    if where.get("start") is not None and where.get("end") is not None and where["end"] < where["start"]:
        raise Refused("bad_where", "a span ends where it starts or after")
    if not isinstance(text, str) or not text:
        raise Refused("no_text", "a span is some text of its source")
    vsb_id = check_scope(owner_id, vsb_id)

    def change(doc):
        src = find(doc, "source", source_id, vsb_id)
        kept = text_may_be_kept(src, where["kind"])
        sid = new_id("span")
        doc["spans"][sid] = {
            "id": sid, "source_id": src["id"], "vsb_id": vsb_id,
            "where": {k: where.get(k) for k in ("kind", "section", "start", "end", "page")},
            "text": text if kept else None, "text_kept": kept,
            "text_basis": ("the source's rights allow its text to be kept" if kept
                           else TEXT_NOT_KEPT.format(kind=where["kind"].replace("_", " "))),
            "text_digest": hashlib.sha256(text.encode("utf-8")).hexdigest(), "length": len(text),
            "origin": origin, "created_at": _now()}
        return copy.deepcopy(doc["spans"][sid])
    return mutate(owner_id, change)


def add_spans(owner_id: Optional[str], vsb_id: Optional[str], source_id: str, items, origin: str) -> list:
    """G25 (W2314, P10.15 cl 2) - many cited spans of one of the caller's own sources in ONE hold of the file's lock (a
    document's pages, each with its page number): each item {where, text} as add_span takes them, each text kept only
    where the source's rights allow. Refused whole when any item is (nothing is written)."""
    check_origin(origin, "a span")
    items = list(items or [])
    checked = []
    for it in items:
        if not isinstance(it, dict) or set(it) - {"where", "text"}:
            raise Refused("bad_span", "each span is {where, text}")
        where, text = it.get("where") or {}, it.get("text")
        only_keys(where, WHERE_KEYS, "a span's where")
        if where.get("kind") not in SPAN_KINDS:
            raise Refused("bad_where", f"a span's where.kind is one of {', '.join(SPAN_KINDS)}")
        for k in ("start", "end", "page"):
            v = where.get(k)
            if v is not None and (not isinstance(v, int) or isinstance(v, bool) or v < 0):
                raise Refused("bad_where", f"a span's where.{k} is a whole number from 0")
        if not isinstance(text, str) or not text:
            raise Refused("no_text", "a span is some text of its source")
        checked.append((where, text))
    vsb_id = check_scope(owner_id, vsb_id)

    def change(doc):
        src = find(doc, "source", source_id, vsb_id)
        out = []
        for where, text in checked:
            kept = text_may_be_kept(src, where["kind"])
            sid = new_id("span")
            doc["spans"][sid] = {
                "id": sid, "source_id": src["id"], "vsb_id": vsb_id,
                "where": {k: where.get(k) for k in ("kind", "section", "start", "end", "page")},
                "text": text if kept else None, "text_kept": kept,
                "text_basis": ("the source's rights allow its text to be kept" if kept
                               else TEXT_NOT_KEPT.format(kind=where["kind"].replace("_", " "))),
                "text_digest": hashlib.sha256(text.encode("utf-8")).hexdigest(), "length": len(text),
                "origin": origin, "created_at": _now()}
            out.append(copy.deepcopy(doc["spans"][sid]))
        return out
    return mutate(owner_id, change)


# ── the readers ───────────────────────────────────────────────────────────────────────────────────────────────────
def get(owner_id: Optional[str], vsb_id, kind: str, rid: str, admin: bool = False) -> Dict[str, Any]:
    """The record of KIND the caller may reach: their own in the scope given (ANY: any of theirs); an administrator
    also anyone's, the "_single" file's among them. Unknown otherwise, one answer for none and another's."""
    vsb_id = check_scope(owner_id, vsb_id)
    doc = read(owner_id)
    try:
        return copy.deepcopy(find(doc, kind, rid, vsb_id))
    except Unknown:
        if not admin:
            raise
    for doc in _every_file():
        try:
            return copy.deepcopy(find(doc, kind, rid, ANY))
        except Unknown:
            continue
    raise Unknown(kind)


def get_with_file(owner_id: Optional[str], kind: str, rid: str, admin: bool = False):
    """(the record, the whole file it is in) for a reader that follows its references in the same file."""
    doc = read(owner_id)
    try:
        return copy.deepcopy(find(doc, kind, rid, ANY)), doc
    except Unknown:
        if not admin:
            raise
    for doc in _every_file():
        try:
            return copy.deepcopy(find(doc, kind, rid, ANY)), doc
        except Unknown:
            continue
    raise Unknown(kind)


def _every_file():
    """An administrator's read: every owner's file, each read whole (one that cannot be read is refused, never skipped)."""
    folder = _path(SINGLE).parent
    if not folder.is_dir():
        return
    for p in sorted(folder.glob("*.json")):
        doc = read_json_strict(p, missing=dict, expect=dict)
        if all(isinstance(doc.get(m), dict) for m in MAPS.values()):
            yield doc


# ── erasure (agentic_core.retention) ──────────────────────────────────────────────────────────────────────────────
def erase_owner(owner_id: Optional[str]) -> int:
    """A person's whole file (every source, retrieval, span and its text, claim and link), by their account id: 1 when
    one was removed. Read whole first under its lock (StoreUnavailable when it cannot be), and removed only when it
    is theirs. The "_single" file names no account and is never removed here."""
    if not isinstance(owner_id, str) or not owner_id:
        return 0
    from agentic_core.science import observatory
    observatory.erase_due(owner_id)                     # FU-9911 - and when their topics are next to run
    path = _path(owner_key(owner_id))
    if not path.exists():
        return 0
    with store_lock(path):
        if not path.exists():
            return 0
        if _load(path, owner_id) is None:
            return 0
        path.unlink()
    return 1


# ── the census: no writer is fed a model's text ───────────────────────────────────────────────────────────────────
#  the writers of retrieved or person-entered text (a claim drafted by a model is labelled so instead: claims.py)
TEXT_WRITERS = ("add_source", "add_span", "add_spans", "add_interpretation")
_STORE_MODULES = ("agentic_core.science.evidence", "agentic_core.science.claims")
_GATEWAY_MODULES = ("agentic_core.ai.gateway", "agentic_core.api._ai_provenance", "agentic_core.ai.native.orchestrator")
_GATEWAY_CALLS = {"query_meta", "query", "stream_meta", "stream", "ai_text", "complete", "orchestrate_tree", "swarm",
                  "ensemble"}


def _module_name(f: pathlib.Path, base: pathlib.Path) -> str:
    return ".".join(f.relative_to(base).with_suffix("").parts)


def _absolute(mod: str, level: int, here: str) -> str:
    if not level:
        return mod or ""
    parts = here.split(".")[:-level]
    return ".".join(parts + ([mod] if mod else []))


def _parsed(root: pathlib.Path):
    """(module name, file, tree) for every module under ROOT that parses."""
    base = root.parent
    for f in sorted(root.rglob("*.py")):
        if "__pycache__" in f.parts:
            continue
        try:
            yield _module_name(f, base), f, ast.parse(f.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError):
            continue


def _imported(tree, here: str):
    """Every module a tree imports, by its absolute name, with the names it binds: [(module, full name, bound)]."""
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out += [(a.name, a.name, a.asname or a.name.split(".")[0]) for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            mod = _absolute(n.module or "", n.level, here)
            out += [(mod, f"{mod}.{a.name}" if mod else a.name, a.asname or a.name) for a in n.names]
    return out


def _direct_model(tree, here: str) -> list:
    """What in one module reaches a model itself: an import of the gateway, ai_text or the native orchestrator (by any
    name, a dotted string included), or a call of one of their entry points by name."""
    model = [f"from {m} import {full.rsplit('.', 1)[-1]}" if full != m else f"import {m}"
             for m, full, _ in _imported(tree, here) if m in _GATEWAY_MODULES or full in _GATEWAY_MODULES]
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value in _GATEWAY_MODULES:
            model.append(f"the module named {n.value!r}")
        elif isinstance(n, ast.Call):
            fn = n.func
            name = fn.attr if isinstance(fn, ast.Attribute) else fn.id if isinstance(fn, ast.Name) else None
            if name in _GATEWAY_CALLS:
                model.append(f"a call of {name}")
    return model


def _writes(tree, here: str) -> list:
    """Every way one module reaches a writer of retrieved or person-entered text, called or not (SC02 review 1: an
    attribute read and kept for later, functools.partial, a writer imported under another name or by *, getattr with
    the writer's name or with a name computed at run time on a store module, a writer's name as a string), whatever
    name the store module itself was reached by (a computed module name included)."""
    store, writers, found = set(), set(TEXT_WRITERS), []
    for m, full, bound in _imported(tree, here):
        if full in _STORE_MODULES or m in _STORE_MODULES and bound == "*":
            store.add(bound)
            if bound == "*":
                found.append(f"import * from {m}")
        elif m in _STORE_MODULES:
            if full.rsplit(".", 1)[-1] in TEXT_WRITERS:
                writers.add(bound)
                found.append(full.rsplit(".", 1)[-1])
            else:
                store.add(bound)
        elif m in _STORE_MODULES or any(s.startswith(full + ".") for s in _STORE_MODULES):
            store.add(bound)
    for n in ast.walk(tree):
        if isinstance(n, ast.Attribute) and n.attr in TEXT_WRITERS:
            found.append(n.attr)
        elif isinstance(n, ast.Name) and n.id in writers:
            found.append(n.id)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value in TEXT_WRITERS:
            found.append(n.value)
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "getattr" and len(n.args) > 1 \
                and not isinstance(n.args[1], ast.Constant) and isinstance(n.args[0], ast.Name) and n.args[0].id in store:
            found.append(f"getattr({n.args[0].id}, <a name computed at run time>)")
    return found


def model_fed_writers(root: Optional[pathlib.Path] = None) -> list:
    """Every module under ROOT (default: agentic_core) that reaches a writer of retrieved or person-entered text AND
    reaches a model: ["<file>: <writer> beside <what reaches a model>"]. A module reaches a model when it imports the
    gateway, ai_text or the native orchestrator (by any name: absolute, relative, an alias, a dotted string) or calls
    one of their entry points by name, or (SC02 review 1) when it imports a module under ROOT that does so itself (one
    step: a helper that asks a model is not a way round). A writer is reached however it is named (_writes); this
    module and claims.py are the store. Not followed: a model reached two imports away (the import graph reaches a
    model from half of agentic_core through auth.core, so a full closure would refuse every caller), and a writer
    reached by a name computed at run time on a module whose name is also computed at run time."""
    root = pathlib.Path(root) if root else pathlib.Path(__file__).resolve().parents[1]
    base = root.parent
    parsed = list(_parsed(root))
    direct = {here for here, _f, tree in parsed if here not in _STORE_MODULES and _direct_model(tree, here)}
    direct |= {d[:-len(".__init__")] for d in direct if d.endswith(".__init__")}
    found = []
    for here, f, tree in parsed:
        if here in _STORE_MODULES:
            continue
        writes = _writes(tree, here)
        if not writes:
            continue
        model = _direct_model(tree, here) + [
            f"an import of {full if full in direct else m}, which reaches a model"
            for m, full, _ in _imported(tree, here) if (m in direct or full in direct) and m not in _STORE_MODULES]
        if model:
            found.append(f"{f.relative_to(base).as_posix()}: {sorted(set(writes))[0]} beside {model[0]}")
    return found
