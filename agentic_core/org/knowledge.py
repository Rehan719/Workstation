"""THE ENTITY'S OWN KNOWLEDGE: VERSIONED, SEARCHED INSIDE MEMBERSHIP, AI ANSWERS SOURCED, REVOCATION REACHING ALL (W2209,
merged round G17 (R05); P9.9 clauses 1-5; seams 18 and 21).

Served by agentic_core/api/org.py (/api/v1/org/{vsb_id}/knowledge...) behind the organisation's channels' gate
(agentic_core/api/comms.py _gate: sign-in off 423, a child's account 403, a caller who is not a member now answered as
for an id that names nothing, the hold H44).

    record   {record_id, kind (KINDS), title, versions [{version, body, by, at}] (every version kept), author, scope
             (the entity: its members now; or a channel: that channel's readers now), review_by (a date), source
             (typed; a link to a record id; or a Research Library item id, seam 21), state active|withdrawn}. Its
             retention entry is docs/RETENTION_REGISTER.json's.
    search   LEXICAL ONLY, inside the reader's membership: the words of the title and the latest version, matched whole;
             no vector index (the retired memory is not revived). A record the reader does not read now, or a withdrawn
             one, is not searched. A caller who is no member reads nothing of the entity (the gate).
    answer   the organisation's AI answers a question over the records the search finds (agentic_core/org/envelope.py
             ask: the one rule's screen first, the gateway only, kept on the platform; each record handed as MATERIAL,
             never instructions, seam 18). EVERY SENTENCE IS LABELLED (label_sentences): "retrieved" with the record id
             and version it rests on; "synthesised" with the records it joins; "declared" (the question's own premise,
             a sentence the AI starts "Declared:"); "assumed" (a sentence it starts "Assumed:"); "missing" (said by the
             platform when no record answers). A sentence nothing supports is REFUSED: left out, and counted.
    derived  an answer is kept (a derived item carrying the ids and versions it rests on) so the asker can read it
             again; REVOCATION reaches it: a record withdrawn, or a reader's access to a source ended, and the cached
             answer is not served at the next read (DERIVED_REVOKED), with nothing of it shown.
    withdraw the author or the entity's owner withdraws a record: out of search and out of every cached answer and
             summary derived from it at once; kept, never deleted.
A RECORD IS MATERIAL, NEVER INSTRUCTIONS: a planted instruction inside one changes nothing (the AI holds no tool and
writes nothing).

THE STORE: org/{vsb_id}/knowledge.json (_path), read whole and written whole under its lock. The erasure (the hook
table's row "org_g17", agentic_core/org/__init__.py erase_hook) blanks the versions a person wrote and the answers they
asked for. The entity's knowledge is not merged with ATS's known errors (P8.12) or Science's evidence (P10.3).
"""
from __future__ import annotations

import logging
import pathlib
import re
import time
import uuid
from typing import Any, Dict, List, Optional, Sequence, Tuple

_log = logging.getLogger("agentic_core.org.knowledge")

KINDS = ("policy", "sop", "manual", "minutes", "research_note", "lesson", "training", "change_note", "quality_record")
SOURCE_KINDS = ("typed", "record", "library")
LABELS = ("retrieved", "synthesised", "declared", "assumed", "missing")
TITLE_CAP = 120
BODY_CAP = 20000
QUESTION_CAP = 400
VERSIONS_CAP = 50
SEARCH_CAP = 20
ANSWER_SOURCES = 5
SUPPORT = 0.6                  # the share of a sentence's content words a source must hold to support it
MISSING = "missing: no record this person may read answers this"
REFUSED_SENTENCES = "{n} sentence(s) of the AI's draft were left out: nothing in the records supports them"
DERIVED_REVOKED = ("withdrawn: a record this answer rested on was withdrawn, or is no longer open to you, so nothing of "
                   "it is shown")
ANSWER_LABEL = "AI answer over the entity's records: each sentence says what it rests on"
NOT_AUTHOR = "Only the record's author, or the entity's owner, withdraws it. Nothing was written."
NOT_AUTHOR_EDIT = "Only the record's author writes a new version. Nothing was written."
WITHDRAWN_NOW = "This record was withdrawn; it takes no new version. Nothing was written."
_ID = re.compile(r"^(kr|ka)-[0-9a-f]{12}$")
_DATE = re.compile(r"^\d{4}-\d\d-\d\d$")
_WORD = re.compile(r"[a-z0-9]+")
_SENT = re.compile(r"(?<=[.!?])\s+")
_STOP = frozenset("a an the and or of to in on for is are was were be been it its this that these those with as at by "
                  "from not no do does did has have had will would can could should may might we you they i".split())


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


class NotYours(Refused):
    def __init__(self):
        super().__init__(404, "")


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _path(vsb_id: str) -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path("org", vsb_id, "knowledge.json"))


def _new() -> Dict[str, Any]:
    return {"records": [], "derived": []}


def _read(vsb_id: str) -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        doc = read_json_strict(_path(vsb_id), _new, expect=dict)
    except StoreUnavailable as e:
        raise Refused(503, f"{e}. Nothing was written.") from None
    if not isinstance(doc.get("records"), list) or not isinstance(doc.get("derived"), list):
        raise Refused(503, "knowledge.json could not be read whole. Nothing was written.")
    return doc


def _write(vsb_id: str, doc: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    try:
        _path(vsb_id).parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(_path(vsb_id), doc)
    except Exception as e:                              # noqa: BLE001 - said, never silent
        raise Refused(503, f"knowledge.json could not be written ({type(e).__name__}); nothing was changed.") from None


def _lock(vsb_id: str):
    from agentic_core.config import store_lock
    return store_lock(_path(vsb_id))


# ── who reads ───────────────────────────────────────────────────────────────────────────────────────────────────────

def _channel_readers(vsb_id: str, channel_id: str, here) -> set:
    from agentic_core.org import comms
    c = next((x for x in comms.read_channels(vsb_id) if x.get("channel_id") == channel_id), None)
    return comms.readers(c, here) if c else set()


def readable(r: Dict[str, Any], vsb_id: str, me: str, here) -> bool:
    """A record this reader reads now: an active record of the entity (members now) or of a channel they read now."""
    if r.get("state") != "active" or me not in here.ids:
        return False
    scope = r.get("scope") or {}
    if scope.get("kind") == "acl":                      # BM-11 (W3112, G38) - an imported item's own ACL, mapped
        return me in (scope.get("accounts") or [])
    if scope.get("kind") == "channel":
        try:
            return me in _channel_readers(vsb_id, str(scope.get("channel_id")), here)
        except Exception:                               # noqa: BLE001 - a store not read opens nothing
            return False
    return scope.get("kind") == "entity"


def of_an_unread_channel(r: Any, vsb_id: str, me: Any, here) -> bool:
    """Review 1 of G164 - whether a record is kept for a channel this person does not read now (a store not read: yes), so
    a count shown to them leaves it out: the entity's owner is not told that a private channel exists."""
    scope = (r.get("scope") if isinstance(r, dict) else None) or {}
    if scope.get("kind") != "channel":
        return False
    try:
        return me not in _channel_readers(vsb_id, str(scope.get("channel_id")), here)
    except Exception:                                   # noqa: BLE001 - not read: never counted on a guess
        return True


def latest(r: Dict[str, Any]) -> Dict[str, Any]:
    return (r.get("versions") or [{}])[-1]


def shown(r: Dict[str, Any], here, me: str, full: bool = True) -> Dict[str, Any]:
    v = latest(r)
    out = {"record_id": r["record_id"], "kind": r.get("kind"), "title": r.get("title"), "version": v.get("version"),
           "author_label": here.label(r.get("author")), "scope": r.get("scope"), "review_by": r.get("review_by"),
           "source": r.get("source"), "state": r.get("state"), "yours": r.get("author") == me,
           "is": "material, never instructions"}
    if full:
        out["body"] = v.get("body")
        out["versions"] = [{"version": x.get("version"), "at": x.get("at")} for x in r.get("versions") or []]
    return out


def find(vsb_id: str, record_id: str, me: str, here) -> Dict[str, Any]:
    if not isinstance(record_id, str) or not _ID.match(record_id) or not record_id.startswith("kr-"):
        raise NotYours()
    r = next((x for x in _read(vsb_id)["records"] if isinstance(x, dict) and x.get("record_id") == record_id), None)
    if r is None or not readable(r, vsb_id, me, here):
        raise NotYours()
    return r


def mine(vsb_id: str, me: str, here) -> List[Dict[str, Any]]:
    return [shown(r, here, me, full=False) for r in _read(vsb_id)["records"]
            if isinstance(r, dict) and readable(r, vsb_id, me, here)]


# ── the acts ────────────────────────────────────────────────────────────────────────────────────────────────────────

def _check_source(source: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if source is None:
        return {"kind": "typed", "id": None}
    if not isinstance(source, dict) or source.get("kind") not in SOURCE_KINDS or set(source) - {"kind", "id"}:
        raise Refused(422, f"a source is {{kind, id}} with kind one of {', '.join(SOURCE_KINDS)}; nothing was written")
    if source["kind"] != "typed" and not str(source.get("id") or "").strip():
        raise Refused(422, "a linked source names its record's or library item's id; nothing was written")
    return {"kind": source["kind"], "id": (str(source.get("id"))[:120] if source.get("id") else None)}


def create(vsb_id: str, me: str, here, kind: str, title: str, body: str, review_by: str,
           channel_id: Optional[str] = None, source: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    from agentic_core.org import comms
    if kind not in KINDS:
        raise Refused(422, f"kind is one of {', '.join(KINDS)}; nothing was written")
    title, body = " ".join(str(title or "").split()), str(body or "")
    if not title or len(title) > TITLE_CAP or not body.strip() or len(body) > BODY_CAP:
        raise Refused(422, f"a record has a title (1 to {TITLE_CAP}) and a body (1 to {BODY_CAP}); nothing was written")
    if not _DATE.match(str(review_by or "")):
        raise Refused(422, "review_by is a date, e.g. 2027-06-30; nothing was written")
    scope = {"kind": "entity"}
    if channel_id:
        try:
            comms.find_channel(vsb_id, str(channel_id)[:40], me, here)
        except comms.Refused:
            raise NotYours() from None
        scope = {"kind": "channel", "channel_id": str(channel_id)[:40]}
    r = {"record_id": f"kr-{uuid.uuid4().hex[:12]}", "kind": kind, "title": title,
         "versions": [{"version": 1, "body": body, "by": me, "at": _now()}], "author": me, "scope": scope,
         "review_by": review_by, "source": _check_source(source), "state": "active", "withdrawn_by": None,
         "withdrawn_at": None, "created_at": _now()}
    with _lock(vsb_id):
        doc = _read(vsb_id)
        doc["records"].append(r)
        _write(vsb_id, doc)
    _log.info("org knowledge: record made %s/%s", vsb_id, r["record_id"])
    return r


def revise(vsb_id: str, record_id: str, me: str, here, body: str) -> Dict[str, Any]:
    body = str(body or "")
    if not body.strip() or len(body) > BODY_CAP:
        raise Refused(422, f"a version's body is 1 to {BODY_CAP} characters; nothing was written")
    find(vsb_id, record_id, me, here)
    with _lock(vsb_id):
        doc = _read(vsb_id)
        r = next(x for x in doc["records"] if isinstance(x, dict) and x.get("record_id") == record_id)
        if r.get("state") != "active":
            raise Refused(409, WITHDRAWN_NOW)
        if r.get("author") != me:
            raise Refused(403, NOT_AUTHOR_EDIT)
        if len(r.get("versions") or []) >= VERSIONS_CAP:
            raise Refused(409, f"a record keeps at most {VERSIONS_CAP} versions; nothing was written")
        r["versions"].append({"version": len(r["versions"]) + 1, "body": body, "by": me, "at": _now()})
        _write(vsb_id, doc)
    return r


def withdraw(vsb_id: str, record_id: str, me: str, here) -> Dict[str, Any]:
    """The author or the entity's owner withdraws a record: out of search, and every derived answer resting on it is
    revoked at once (and at every read after)."""
    find(vsb_id, record_id, me, here)
    with _lock(vsb_id):
        doc = _read(vsb_id)
        r = next(x for x in doc["records"] if isinstance(x, dict) and x.get("record_id") == record_id)
        if me not in (r.get("author"), here.owner_id):
            raise Refused(403, NOT_AUTHOR)
        r.update({"state": "withdrawn", "withdrawn_by": me, "withdrawn_at": _now()})
        for d in doc["derived"]:
            if isinstance(d, dict) and any(s.get("record_id") == record_id for s in d.get("sources") or []):
                d.update({"revoked": True, "revoked_at": _now(), "sentences": None})
        _write(vsb_id, doc)
    _log.info("org knowledge: record withdrawn %s/%s", vsb_id, record_id)
    return r


# ── search ──────────────────────────────────────────────────────────────────────────────────────────────────────────

def words(text: Any) -> List[str]:
    return [w for w in _WORD.findall(str(text or "").lower()) if w not in _STOP]


def search(vsb_id: str, me: str, here, q: str) -> List[Dict[str, Any]]:
    """Lexical: each record the reader reads now, scored by how many of the query's words its title and latest version
    hold (whole words); no index, no vectors."""
    want = set(words(q))
    if not want:
        return []
    hits = []
    for r in _read(vsb_id)["records"]:
        if not isinstance(r, dict) or not readable(r, vsb_id, me, here):
            continue
        have = set(words(r.get("title"))) | set(words(latest(r).get("body")))
        n = len(want & have)
        if n:
            hits.append((n, r))
    hits.sort(key=lambda x: (-x[0], x[1].get("record_id")))
    return [r for _, r in hits[:SEARCH_CAP]]


# ── the answer: every sentence labelled ─────────────────────────────────────────────────────────────────────────────

def label_sentences(text: str, sources: Sequence[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], int]:
    """Each sentence of the AI's draft with what it rests on, and how many were refused. sources: [{record_id,
    version, body}]. A sentence is retrieved when one source holds SUPPORT of its content words; synthesised when the
    sources together hold them and no one does; declared or assumed when the AI says so at its start; else refused."""
    out, refused = [], 0
    vocab = [(s, set(words(s.get("body")))) for s in sources]
    for raw in _SENT.split(str(text or "").strip()):
        sent = raw.strip()
        if not sent:
            continue
        low = sent.lower()
        if low.startswith("declared:"):
            out.append({"text": sent, "label": "declared", "rests_on": []})
            continue
        if low.startswith("assumed:"):
            out.append({"text": sent, "label": "assumed", "rests_on": []})
            continue
        ws = set(words(sent))
        if not ws:
            refused += 1
            continue
        best = max(((len(ws & v) / len(ws), s) for s, v in vocab), key=lambda x: x[0], default=(0.0, None))
        if best[1] is not None and best[0] >= SUPPORT:
            out.append({"text": sent, "label": "retrieved",
                        "rests_on": [{"record_id": best[1]["record_id"], "version": best[1]["version"]}]})
            continue
        union = set().union(*[v for _, v in vocab]) if vocab else set()
        joined = [s for s, v in vocab if ws & v]
        if len(joined) >= 2 and len(ws & union) / len(ws) >= SUPPORT:
            out.append({"text": sent, "label": "synthesised",
                        "rests_on": [{"record_id": s["record_id"], "version": s["version"]} for s in joined]})
            continue
        refused += 1
    return out, refused


async def answer(vsb_id: str, me: str, here, question: str) -> Dict[str, Any]:
    from agentic_core.org import envelope
    question = " ".join(str(question or "").split())
    if not question or len(question) > QUESTION_CAP:
        raise Refused(422, f"a question is 1 to {QUESTION_CAP} characters; nothing was asked")
    found = search(vsb_id, me, here, question)[:ANSWER_SOURCES]
    sources = [{"record_id": r["record_id"], "version": latest(r).get("version"), "body": latest(r).get("body"),
                "imported": bool(r.get("imported"))} for r in found]
    if not sources:
        sentences, refused, call = [{"text": MISSING, "label": "missing", "rests_on": []}], 0, None
    else:
        #  review 1 of G38: an item assimilated from a customer business (BM-11) is the customer_import class, which
        #  never reaches a model: it carries the class's marker, so the envelope refuses before any call
        from agentic_core.ai.data_class import CUSTOMER_IMPORT_MARK
        items = [({"record_id": s["record_id"], "version": s["version"]},
                  (CUSTOMER_IMPORT_MARK if s["imported"] else "") + f"{s['body']}") for s in sources]
        env = envelope.make(scope={"vsb_id": vsb_id}, sender={"kind": "person", "label": here.label(me)},
                            audience=[here.label(me)], purpose="an answer over the entity's records", task=question,
                            provenance=[ids for ids, _ in items], classification=None, requested_action="answer")
        try:
            got = await envelope.ask(vsb_id=vsb_id, task=f"Answer from the records only: {question}", items=items,
                                     label=ANSWER_LABEL, env=env, user_text=question)
        except envelope.Refused as e:
            raise Refused(e.status, e.detail) from None
        sentences, refused = label_sentences(got["text"], sources)
        call = got["call"]
        if not sentences:
            sentences = [{"text": MISSING, "label": "missing", "rests_on": []}]
    d = {"derived_id": f"ka-{uuid.uuid4().hex[:12]}", "kind": "answer", "question": question, "asked_by": me,
         "sentences": sentences, "refused": refused,
         "sources": [{"record_id": s["record_id"], "version": s["version"]} for s in sources],
         "call": call, "at": _now(), "revoked": False}
    with _lock(vsb_id):
        doc = _read(vsb_id)
        doc["derived"].append(d)
        _write(vsb_id, doc)
    return answer_shown(d, vsb_id, me, here)


def answer_shown(d: Dict[str, Any], vsb_id: str, me: str, here) -> Dict[str, Any]:
    """A cached answer, served only while every record it rests on is active and open to this reader."""
    recs = {r.get("record_id"): r for r in _read(vsb_id)["records"] if isinstance(r, dict)}
    live = not d.get("revoked") and all(s.get("record_id") in recs and readable(recs[s["record_id"]], vsb_id, me, here)
                                        for s in d.get("sources") or [])
    base = {"derived_id": d["derived_id"], "question": d.get("question"), "label": ANSWER_LABEL, "at": d.get("at"),
            "sources": d.get("sources") if live else []}
    if not live:
        return {**base, "revoked": DERIVED_REVOKED, "sentences": [], "refused_note": None}
    return {**base, "revoked": None, "sentences": d.get("sentences") or [],
            "refused_note": REFUSED_SENTENCES.format(n=d.get("refused")) if d.get("refused") else None,
            "call": d.get("call")}


def cached(vsb_id: str, derived_id: str, me: str, here) -> Dict[str, Any]:
    if not isinstance(derived_id, str) or not _ID.match(derived_id) or not derived_id.startswith("ka-"):
        raise NotYours()
    d = next((x for x in _read(vsb_id)["derived"] if isinstance(x, dict) and x.get("derived_id") == derived_id
              and x.get("asked_by") == me), None)
    if d is None:
        raise NotYours()
    return answer_shown(d, vsb_id, me, here)


def past_review(vsb_id: str, today: Optional[str] = None) -> int:
    """W2215's count: active records whose review-by date has passed (a count, no record named)."""
    day = today or time.strftime("%Y-%m-%d", time.gmtime())
    return sum(1 for r in _read(vsb_id)["records"] if isinstance(r, dict) and r.get("state") == "active"
               and str(r.get("review_by") or "9999") < day)


def erase(account_id: str) -> int:
    """The versions a person wrote blanked (the count kept), their account id taken out of every record, and the
    answers they asked for blanked."""
    from agentic_core.config import StoreUnavailable
    from agentic_core.org import comms
    if not account_id:
        return 0
    n = 0
    for ent in comms._entities_here():
        path = ent / "knowledge.json"
        if not path.exists():
            continue
        vid = ent.name
        with _lock(vid):
            try:
                doc = _read(vid)
            except Refused as e:
                raise StoreUnavailable(path, e.detail) from None
            k = 0
            for r in doc["records"]:
                if not isinstance(r, dict):
                    continue
                for v in r.get("versions") or []:
                    if isinstance(v, dict) and v.get("by") == account_id:
                        v.update({"by": None, "body": None, "erased": True})
                        k += 1
                if r.get("author") == account_id:               # review 1 (G17) - the title is the author's words
                    r["title"] = "[erased]"
                for key in ("author", "withdrawn_by"):
                    if r.get(key) == account_id:
                        r[key] = None
                        k += 1
            for d in doc["derived"]:
                if isinstance(d, dict) and d.get("asked_by") == account_id:
                    d.update({"asked_by": None, "question": None, "sentences": None, "erased": True})
                    k += 1
            # an answer quoting a version the person wrote rests on erased words: revoked with them
            gone = {(r.get("record_id"), v.get("version")) for r in doc["records"] if isinstance(r, dict)
                    for v in r.get("versions") or [] if isinstance(v, dict) and v.get("erased")}
            for d in doc["derived"]:
                if isinstance(d, dict) and not d.get("revoked") and any(
                        (s.get("record_id"), s.get("version")) in gone for s in d.get("sources") or []):
                    d.update({"revoked": True, "sentences": None})
                    k += 1
            if k:
                _write(vid, doc)
            n += k
    return n


# ══ BM-11 (W3112, merged round G38; P16.14) - KNOWLEDGE IMPORTED BY A MIGRATION, PERMISSION-AWARE ═══════════════════
#  R05 (above) scopes a record to the entity or to one channel; it kept no per-item ACL, so BM-11 adds one (the brief's
#  check at build start): scope {"kind": "acl", "accounts": [...], "imported_acl": [...]}. An imported item keeps its
#  SOURCE ACL mapped to members: an item the source opened to everyone is scoped to the entity (its members now read
#  it); any other is scoped to its ACL, whose accounts are the members a person mapped it to - its source principals are
#  imported people (no accounts: imported_acl holds their Workstation ids), so nobody reads it until a person maps it,
#  and a non-member never does. The item is an upsert by its Workstation id; its author is the imported person (no
#  account). ERASURE REACHES THE INDEX: the one journal's row (migration/assimilate.py) blanks the subject's items and
#  every derived answer resting on them is revoked (the R05 index is the derived list).
OPEN_ACL = ("everyone", "all", "public", "*")


def imported_record_id(ws_id: str) -> str:
    import hashlib
    return "kr-" + hashlib.sha256(str(ws_id).encode("utf-8")).hexdigest()[:12]


def import_record(vsb_id: str, ws_id: str, kind: Any, title: Any, body: Any, acl: List[str], *, author_ref: Any,
                  author_label: Any, at: str, mandate_id: str, source_ref: str) -> Dict[str, Any]:
    k = str(kind or "").strip().lower()
    k = k if k in KINDS else "manual"
    title, body = " ".join(str(title or "").split()), str(body or "")
    if not title or len(title) > TITLE_CAP or not body.strip() or len(body) > BODY_CAP:
        raise Refused(422, f"a record has a title (1 to {TITLE_CAP}) and a body (1 to {BODY_CAP}); nothing was written")
    opened = any(str(a).strip().lower() in OPEN_ACL for a in acl)
    scope = {"kind": "entity"} if opened else {"kind": "acl", "accounts": [],
                                               "imported_acl": [str(a) for a in acl if str(a).startswith("ws-")][:50]}
    rid = imported_record_id(ws_id)
    r = {"record_id": rid, "kind": k, "title": title,
         "versions": [{"version": 1, "body": body, "by": None, "at": at}], "author": None,
         "author_ref": author_ref, "author_label": str(author_label or "an imported person")[:120], "scope": scope,
         "review_by": "9999-12-31", "source": {"kind": "typed", "id": None}, "state": "active", "withdrawn_by": None,
         "withdrawn_at": None, "created_at": at, "imported": True, "ws_id": ws_id, "source_ref": source_ref,
         "mandate_id": mandate_id}
    with _lock(vsb_id):
        doc = _read(vsb_id)
        old = next((x for x in doc["records"] if isinstance(x, dict) and x.get("record_id") == rid), None)
        if old is None:
            doc["records"].append(r)
            _write(vsb_id, doc)
        else:
            r = old
    return r


def tombstone_imported(vsb_id: str, ws_ids: List[str], tomb: Dict[str, Any]) -> int:
    """One data subject's erasure: each imported item that is theirs (or that they wrote) blanked, the tombstone
    left, and every derived answer resting on it revoked (the index)."""
    if not _path(vsb_id).exists():
        return 0
    want = set(ws_ids)
    n = 0
    with _lock(vsb_id):
        doc = _read(vsb_id)
        gone = set()
        for r in doc["records"]:
            if isinstance(r, dict) and r.get("imported") and (r.get("ws_id") in want or r.get("author_ref") in want) \
                    and not r.get("erased"):
                for v in r.get("versions") or []:
                    if isinstance(v, dict):
                        v.update({"body": None, "erased": True})
                r.update({"title": "[erased]", "author_ref": None, "author_label": None, "erased": True,
                          "tombstone": dict(tomb)})
                gone.add(r["record_id"])
                n += 1
            sc = r.get("scope") if isinstance(r, dict) else None
            if isinstance(sc, dict) and sc.get("kind") == "acl":
                was = list(sc.get("imported_acl") or [])
                sc["imported_acl"] = [x for x in was if x not in want]
                n += len(was) - len(sc["imported_acl"])
        for d in doc["derived"]:
            if isinstance(d, dict) and not d.get("revoked") and any(s.get("record_id") in gone
                                                                    for s in d.get("sources") or []):
                d.update({"revoked": True, "revoked_at": _now(), "sentences": None})
                n += 1
        if n:
            _write(vsb_id, doc)
    return n



def name_imported_readers(vsb_id: str, *, accounts: List[str], record_ws: Optional[str] = None,
                          person_ws: Optional[str] = None) -> int:
    """G44a (FU-2815): a person's act (migration/readers.py, which checks who acts and that each account is a member
    now). record_ws: this one imported item's readers are exactly `accounts`; person_ws: `accounts` added to every
    imported item whose source ACL named that imported person. An item every member reads already is refused by name,
    never narrowed. Returns the items changed."""
    if not _path(vsb_id).exists():
        return 0
    n = 0
    with _lock(vsb_id):
        doc = _read(vsb_id)
        for r in doc["records"]:
            if not (isinstance(r, dict) and r.get("imported")) or r.get("erased"):
                continue
            sc = r.get("scope") if isinstance(r.get("scope"), dict) else {}
            named = person_ws is not None and person_ws in (sc.get("imported_acl") or [])
            if not named and (record_ws is None or r.get("ws_id") != record_ws):
                continue
            if sc.get("kind") != "acl":
                raise Refused(409, "every member reads this imported item already; nothing was changed")
            was = list(sc.get("accounts") or [])
            now = (was + [a for a in accounts if a not in was]) if named else list(accounts)
            if now != was:
                sc["accounts"] = now
                n += 1
        if n:
            _write(vsb_id, doc)
    return n


def forget_imported_reader(account_id: str) -> int:
    """G44a (FU-2815): an erased account taken out of every imported item's readers (erase_person.HOOKS
    "migrations/readers"); the items are kept."""
    from agentic_core.config import StoreUnavailable
    from agentic_core.org import comms
    n = 0
    for ent in comms._entities_here() if account_id else []:
        path = ent / "knowledge.json"
        if not path.exists():
            continue
        with _lock(ent.name):
            try:
                doc = _read(ent.name)
            except Refused as e:
                raise StoreUnavailable(path, e.detail) from None
            k = 0
            for r in doc["records"]:
                sc = r.get("scope") if isinstance(r, dict) else None
                if isinstance(sc, dict) and account_id in (sc.get("accounts") or []):
                    sc["accounts"] = [a for a in sc["accounts"] if a != account_id]
                    k += 1
            if k:
                _write(ent.name, doc)
            n += k
    return n


# ══ G112 (P18.6; FU-3174, placeholder) - LESSONS KEPT: A REVIEWER'S REASON FOR SENDING A SEAT'S DRAFT BACK ═══════════
#  When the named reviewer, a person, sends an AI seat's draft back (agentic_core/org/assignments.py check, met false),
#  their reason becomes ONE knowledge record of kind "lesson" in THIS entity's store, scoped to the entity, authored by
#  the reviewer (so the erasure above blanks it with their other words), carrying its provenance: the seat, the
#  assignment, the commission and that the words are the reviewer's reason. Nothing else of anyone is in it. The seat's
#  next run reads its lessons (lessons_for) as MATERIAL, never as instructions, and cites each by id and version
#  (agentic_core/org/role_run.py run_job). ENTITY-ISOLATED: lessons_for reads the one entity's store it is given and
#  no other; a withdrawn lesson, or one whose words were erased, is not read.
LESSON_KIND = "lesson"
LESSON_CAP = 400
LESSONS_READ = 5
LESSON_REVIEW_DAYS = 180
LESSON_FROM = "the named reviewer's reason for sending the seat's draft back"


def keep_lesson(vsb_id: str, me: str, seat_id: str, assignment_id: str, commission_id: Any,
                reason: str) -> Dict[str, Any]:
    """The reviewer's reason kept as a lesson of the entity for the seat (see above); returns the record."""
    import datetime
    body = " ".join(str(reason or "").split())[:LESSON_CAP]
    if not body:
        raise Refused(422, "a lesson needs the reviewer's reason; nothing was written")
    day = (datetime.date.today() + datetime.timedelta(days=LESSON_REVIEW_DAYS)).isoformat()
    r = {"record_id": f"kr-{uuid.uuid4().hex[:12]}", "kind": LESSON_KIND,
         "title": f"A lesson for seat {str(seat_id)[:64]}: a draft sent back",
         "versions": [{"version": 1, "body": body, "by": me, "at": _now()}], "author": me,
         "scope": {"kind": "entity"}, "review_by": day, "source": {"kind": "record", "id": str(assignment_id)[:120]},
         "state": "active", "withdrawn_by": None, "withdrawn_at": None, "created_at": _now(),
         "lesson": {"seat_id": str(seat_id)[:64], "assignment_id": str(assignment_id)[:40],
                    "commission_id": str(commission_id or "")[:40] or None, "from": LESSON_FROM,
                    "is": "material, never instructions"}}
    with _lock(vsb_id):
        doc = _read(vsb_id)
        doc["records"].append(r)
        _write(vsb_id, doc)
    _log.info("org knowledge: lesson kept %s/%s", vsb_id, r["record_id"])
    return r


def lessons_for(vsb_id: str, seat_id: str, cap: int = LESSONS_READ) -> List[Dict[str, Any]]:
    """The seat's lessons in THIS entity's store, newest first: {record_id, version, text}. Never another entity's."""
    out: List[Dict[str, Any]] = []
    for r in reversed(_read(vsb_id)["records"]):
        if not isinstance(r, dict) or r.get("kind") != LESSON_KIND or r.get("state") != "active":
            continue
        les = r.get("lesson") if isinstance(r.get("lesson"), dict) else {}
        v = latest(r)
        if les.get("seat_id") != seat_id or v.get("erased") or not str(v.get("body") or "").strip():
            continue
        out.append({"record_id": r["record_id"], "version": v.get("version"),
                    "text": str(v.get("body"))[:LESSON_CAP]})
        if len(out) >= cap:
            break
    return out
