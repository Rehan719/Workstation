"""W2312, W2313 (merged round G15; P10.12 clauses 1-8) and W2319 (P10.13 clauses 1, 4, 5) - A NARRATIVE, SCOPING OR
RAPID REVIEW RUNS AS A RECORDED, VERSIONED WORKFLOW; IT IS CALLED SYSTEMATIC ONLY WHEN ITS WORKFLOW WAS.

WHERE IT IS KEPT. A review is a record of its owner's Science store (the evidence file of their account id,
agentic_core/science/evidence.py: its own map "reviews", in the scope it was made in, erased with the file). Every
change is one hold of that file's lock. Another account reaches a review only when its owner named that account as a
screener on it; anyone else's id is answered exactly as an id that names nothing.

THE WORKFLOW, in versions. A VERSION holds: the PROTOCOL (the question; the frame the person chose, PICO, PICOS, PECO,
PCC or SPIDER, with its fields; the inclusion and exclusion criteria; the providers; the date window; the methodology,
narrative | scoping | rapid | systematic; the search terms; the extraction template; the exclusion reason codes),
FROZEN by its digest when the run starts (a change after that makes a new version); the searches attached (P10.7's
retrieval records, whole); each record's SCREENING decisions (include / exclude / unsure, a reason code, who decided,
bound to the protocol digest); the RESOLUTIONS of disagreements; the EXTRACTION (one value per template field per
record, each carrying its span and the quoted words, or null with "not reported"); the SYNTHESIS (statements, each
linked to claims of the evidence store, P10.4, with agreement and contradiction as their links say); and the
DELIVERABLES made from it. An earlier version is never changed: every write acts on the latest version.

WHO DECIDES. A decision is a PERSON's (an account, or the one person with sign-in off). A model's SUGGESTION is kept as
one, shown as one, never counted as a screening, and applied only by a person (apply_suggestion); a model asked twice is
never two reviewers. No value is extracted by a model: an extracted value is entered by a person with the span it is
quoted from, and the quote is checked against the span's held text.

THE FLOW COUNTS (flow) are computed only from the persisted records, in the PRISMA 2020 flow diagram's structure, and
labelled COUNTS_SAID. A deliverable keeps the counts it was made with and is refused when they no longer equal the
records (a count is never typed or edited).

SYSTEMATIC (systematic): only for a protocol whose methodology is "systematic", when two or more different accounts
screened every record, blind to each other's decision until both were recorded, and every disagreement has a recorded
resolution; otherwise the run is "structured review (not systematic)". A narrative, scoping or rapid review is labelled
as what it is, never "systematic".

LIVING (propose_update, accept_update): a new search makes an UPDATE PROPOSAL (the new records to screen), never an
in-place edit; accepting it makes a new version, and the version before stays byte for byte as it was.

PRISMA-S (prisma_s) lists the items of PRISMA-S that the search manifest's fields hold: a mapping, not an endorsement.
Nothing here asks a model for anything.
"""
from __future__ import annotations

import copy
import datetime
import hashlib
import json
import re
import uuid
from typing import Any, Dict, List, Optional

from agentic_core.science import evidence

FRAMES = {"PICO": ("population", "intervention", "comparison", "outcome"),
          "PICOS": ("population", "intervention", "comparison", "outcome", "study_design"),
          "PECO": ("population", "exposure", "comparator", "outcome"),
          "PCC": ("population", "concept", "context"),
          "SPIDER": ("sample", "phenomenon_of_interest", "design", "evaluation", "research_type")}
METHODOLOGIES = ("narrative", "scoping", "rapid", "systematic")
DECISIONS = ("include", "exclude", "unsure")
FIELD_TYPES = ("text", "number", "integer", "boolean")
PROTOCOL_KEYS = frozenset(("question", "frame", "frame_fields", "criteria", "providers", "window", "methodology",
                           "terms", "extraction_template", "reason_codes"))
NOT_REPORTED = "not reported"
COUNTS_SAID = "counts from this run's records"
NOT_SYSTEMATIC = "structured review (not systematic)"
PRISMA_FLOW = ("the PRISMA 2020 flow diagram's structure (identification, screening, included), drawn from this run's "
               "records: a mapping, not an endorsement")
PRISMA_S_SAID = "a mapping of PRISMA-S items to this search manifest's fields, not an endorsement"
EXPORT_SAID = ("export goes through the Science exports (P10.23, merged round G25): GET "
               "/api/v1/deliverables/science/{review_id}/export, each file read back before it is answered; the "
               "deliverable is kept here as a versioned record")
#  the 22 items of the PRISMA-ScR checklist, as the deliverable's sections (a mapping, not an endorsement)
SECTIONS = ("Title", "Structured summary", "Rationale", "Objectives", "Protocol and registration",
            "Eligibility criteria", "Information sources", "Search", "Selection of sources of evidence",
            "Data charting process", "Data items", "Critical appraisal of individual sources of evidence",
            "Synthesis of results", "Selection of sources of evidence (results)",
            "Characteristics of sources of evidence",
            "Critical appraisal within sources of evidence", "Results of individual sources of evidence",
            "Synthesis of results (results)", "Summary of evidence", "Limitations", "Conclusions", "Funding")
#  sections (1-based) that do not apply to a methodology
NOT_APPLICABLE = {"narrative": {5, 12, 16}, "scoping": {12, 16}, "rapid": set(), "systematic": set()}
#  sections a person writes in their own words (the rest are drawn from records)
PERSON_WRITTEN = {2, 3, 19, 20, 21, 22}
_REV = re.compile(r"rev-[0-9a-f]{16}")
_SUG = re.compile(r"sug-[0-9a-f]{16}")
_PROP = re.compile(r"upd-[0-9a-f]{16}")
_CODE = re.compile(r"[a-z0-9_]{1,40}")


class Refused(ValueError):
    pass


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


# ── who acts ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def person(account: Optional[str]) -> Dict[str, Any]:
    """A person acting: their account id (None only with sign-in off: the one person)."""
    return {"kind": "person", "account": account}


def model(served_by: str) -> Dict[str, Any]:
    return {"kind": "model", "served_by": str(served_by or "a model")[:80]}


def _person(by: Any) -> Optional[str]:
    """The person's account (None: the one person with sign-in off). A model, or nobody, is refused."""
    from agentic_core.auth.core import auth_enabled
    if not isinstance(by, dict) or by.get("kind") != "person":
        raise Refused("a person decides here: a model's suggestion is applied only by a person, and nobody else acts")
    acct = by.get("account")
    if acct is None and auth_enabled():
        raise Refused("with sign-in on, a decision names the account of the person who made it")
    if acct is not None and (not isinstance(acct, str) or not acct.strip()):
        raise Refused("a person is named by an account id")
    return acct


def _label(acct: Optional[str]) -> str:
    return "the one person (sign-in off)" if acct is None else acct


# ── the protocol ─────────────────────────────────────────────────────────────────────────────────────────────────────
def check_protocol(p: Any) -> Dict[str, Any]:
    if not isinstance(p, dict):
        raise Refused("a protocol is a JSON object")
    extra = set(p) - PROTOCOL_KEYS
    if extra:
        raise Refused(f"a protocol has no field {sorted(extra)[0]!r}")
    q = p.get("question")
    if not isinstance(q, str) or not q.strip() or len(q) > 2000:
        raise Refused("a protocol names its question (1 to 2000 characters)")
    if p.get("frame") not in FRAMES:
        raise Refused(f"the question frame is the person's choice of {', '.join(FRAMES)}")
    ff = p.get("frame_fields") or {}
    if not isinstance(ff, dict) or set(ff) - set(FRAMES[p["frame"]]):
        raise Refused(f"{p['frame']}'s fields are {', '.join(FRAMES[p['frame']])}")
    if p.get("methodology") not in METHODOLOGIES:
        raise Refused(f"the methodology is one of {', '.join(METHODOLOGIES)}")
    crit = p.get("criteria") or {}
    if not isinstance(crit, dict) or set(crit) - {"include", "exclude"} or \
            not all(isinstance(x, str) for k in crit for x in (crit[k] or [])):
        raise Refused("the criteria are {include: [words], exclude: [words]}")
    terms = p.get("terms") or []
    if not isinstance(terms, list) or not terms or not all(isinstance(t, str) and t.strip() for t in terms):
        raise Refused("a protocol names its search terms")
    tpl = p.get("extraction_template") or []
    names = set()
    for f in tpl:
        if not isinstance(f, dict) or set(f) - {"name", "type"} or not _CODE.fullmatch(str(f.get("name"))) or \
                f.get("type") not in FIELD_TYPES or f["name"] in names:
            raise Refused(f"each extraction field is {{name: a-z 0-9 _, type: {' | '.join(FIELD_TYPES)}}}, once")
        names.add(f["name"])
    codes = p.get("reason_codes") or []
    if not isinstance(codes, list) or not all(isinstance(c, str) and _CODE.fullmatch(c) for c in codes):
        raise Refused("the reason codes are short words (a-z 0-9 _)")
    provs = p.get("providers") or ["crossref", "europepmc"]
    if not isinstance(provs, list) or not all(isinstance(x, str) for x in provs):
        raise Refused("the providers are a list of names")
    return {"question": q.strip(), "frame": p["frame"], "frame_fields": dict(ff),
            "criteria": {"include": list(crit.get("include") or []), "exclude": list(crit.get("exclude") or [])},
            "providers": list(provs), "window": p.get("window"), "methodology": p["methodology"],
            "terms": [t.strip() for t in terms], "extraction_template": list(tpl), "reason_codes": list(codes)}


def _screen_words(p: Dict[str, Any]) -> None:
    """The hazard screen on the protocol's words before it is kept (it FAILS CLOSED)."""
    from agentic_core.science import hazard
    words = [p["question"], *p["terms"], *[str(v) for v in p["frame_fields"].values()],
             *p["criteria"]["include"], *p["criteria"]["exclude"]]
    got = hazard.screen(words, "question")
    if got["outcome"] == "held":
        raise Refused(hazard.NOT_CONFIGURED)
    if got["outcome"] != "not_refused":
        raise Refused(got["said"])


def _version(p: Dict[str, Any], n: int) -> Dict[str, Any]:
    return {"version": n, "protocol": p, "protocol_digest": None, "started_at": None, "retrievals": [],
            "records": {}, "screening": {}, "suggestions": {}, "resolutions": {}, "extraction": {},
            "synthesis": [], "appraisals": [], "grade": [], "sections": {}, "deliverables": [],
            "created_at": _now(), "made_from": None}


# ── reaching a review ────────────────────────────────────────────────────────────────────────────────────────────────
def _reviews(doc: Dict[str, Any]) -> Dict[str, Any]:
    doc.setdefault("reviews", {})
    if not isinstance(doc["reviews"], dict):
        raise evidence.Refused("store_shape", "the reviews in this file are not a map")
    return doc["reviews"]


def _find(doc: Dict[str, Any], rid: Any, actor: Optional[str], vsb_id=evidence.ANY,
          owner_only: bool = False) -> Dict[str, Any]:
    if not isinstance(rid, str) or not _REV.fullmatch(rid):
        raise evidence.Unknown("review")
    r = (doc.get("reviews") or {}).get(rid)
    if not isinstance(r, dict) or (vsb_id is not evidence.ANY and r.get("vsb_id") != vsb_id):
        raise evidence.Unknown("review")
    is_owner = actor == doc.get("owner_id")
    if not is_owner and (owner_only or actor is None or actor not in (r.get("screeners") or [])):
        raise evidence.Unknown("review")
    return r


def locate(actor: Optional[str], rid: str) -> Optional[str]:
    """The owner of the review RID that ACTOR may reach: their own, or one whose owner named them a screener."""
    try:
        _find(evidence.read(actor), rid, actor)
        return actor
    except evidence.Unknown:
        pass
    if actor is None:
        raise evidence.Unknown("review")
    for doc in evidence._every_file():
        try:
            _find(doc, rid, actor)
            return doc.get("owner_id")
        except evidence.Unknown:
            continue
    raise evidence.Unknown("review")


def _latest(r: Dict[str, Any]) -> Dict[str, Any]:
    return r["versions"][-1]


def _change(owner_id: Optional[str], rid: str, actor: Optional[str], fn, owner_only: bool = False,
            vsb_id=evidence.ANY):
    def change(doc):
        r = _find(doc, rid, actor, vsb_id, owner_only)
        out = fn(r)
        r["updated_at"] = _now()
        return copy.deepcopy(out)
    return evidence.mutate(owner_id, change)


# ── create, revise, start ────────────────────────────────────────────────────────────────────────────────────────────
def create(owner_id: Optional[str], vsb_id: Optional[str], protocol: Dict[str, Any], by: Dict[str, Any],
           title: str = "") -> Dict[str, Any]:
    actor = _person(by)
    if actor != owner_id:
        raise Refused("a review is created by its owner")
    p = check_protocol(protocol)
    _screen_words(p)
    scope = evidence.check_scope(owner_id, vsb_id)
    rid = f"rev-{uuid.uuid4().hex[:16]}"

    def change(doc):
        _reviews(doc)[rid] = {"id": rid, "owner_id": owner_id, "vsb_id": scope,
                              "title": str(title or p["question"])[:200], "created_at": _now(),
                              "screeners": [] if owner_id is None else [owner_id],
                              "versions": [_version(p, 1)], "proposals": {}}
        return copy.deepcopy(doc["reviews"][rid])
    return evidence.mutate(owner_id, change)


def revise_protocol(owner_id, rid, protocol, by) -> Dict[str, Any]:
    """Before the run starts the protocol is replaced; after, the change is a NEW VERSION (the frozen one unchanged)."""
    actor = _person(by)
    p = check_protocol(protocol)
    _screen_words(p)

    def fn(r):
        v = _latest(r)
        if v["protocol_digest"] is None:
            v["protocol"] = p
            return v
        nv = _version(p, v["version"] + 1)
        nv["made_from"] = {"version": v["version"], "why": "the protocol changed after the run started"}
        r["versions"].append(nv)
        return nv
    return _change(owner_id, rid, actor, fn, owner_only=True)


def start(owner_id, rid, by) -> Dict[str, Any]:
    """The run starts: the protocol is frozen by its digest."""
    actor = _person(by)

    def fn(r):
        v = _latest(r)
        if v["protocol_digest"] is None:
            v["protocol_digest"] = digest(v["protocol"])
            v["started_at"] = _now()
        return v
    return _change(owner_id, rid, actor, fn, owner_only=True)


def name_screener(owner_id, rid, account: str, by) -> Dict[str, Any]:
    """The owner names another account as a screener (it may then reach this review, blind)."""
    actor = _person(by)
    if not isinstance(account, str) or not account.strip() or account == owner_id:
        raise Refused("a screener is another account, named by its id")

    def fn(r):
        if account not in r["screeners"]:
            r["screeners"].append(account)
        return {"screeners": r["screeners"]}
    return _change(owner_id, rid, actor, fn, owner_only=True)


def _frozen(v: Dict[str, Any]) -> None:
    if v["protocol_digest"] is None:
        raise Refused("the run has not started: start it to freeze its protocol first")


# ── the search ───────────────────────────────────────────────────────────────────────────────────────────────────────
def _attach(v: Dict[str, Any], ret: Dict[str, Any]) -> Dict[str, Any]:
    if ret["id"] in [x["id"] for x in v["retrievals"]]:
        raise Refused("that search is attached already")
    v["retrievals"].append(copy.deepcopy(ret))
    added = []
    for e in ret.get("providers") or []:
        for sid in e.get("source_ids") or []:
            if sid not in v["records"]:
                v["records"][sid] = {"added_at": _now(), "from": ret["id"]}
                added.append(sid)
    return {"version": v["version"], "retrieval": ret["id"], "records_added": added}


def attach_retrieval(owner_id, rid, retrieval_id: str, by) -> Dict[str, Any]:
    """An earlier search of the owner's (P10.7's retrieval record, in the review's scope) attached whole."""
    actor = _person(by)

    def change(doc):
        r = _find(doc, rid, actor, owner_only=True)
        v = _latest(r)
        _frozen(v)
        ret = evidence.find(doc, "retrieval", retrieval_id, r["vsb_id"])
        out = _attach(v, ret)
        r["updated_at"] = _now()
        return out
    return evidence.mutate(owner_id, change)


def search_plan(p: Dict[str, Any]) -> Dict[str, Any]:
    from agentic_core.science import search
    return search.plan(p["question"], p["terms"], providers=p["providers"], date_window=p.get("window"))


def _searcher(user: Any, owner_id) -> None:
    """A search is kept in the searching account's own store, so only the review's owner runs one for it."""
    from agentic_core.auth import core, owner_ids
    if (owner_ids.account_id_of(user) if core.auth_enabled() else None) != owner_id:
        raise Refused("a review's search is run by its owner")


def run_search(user: Any, owner_id, rid, by, *, adapters=None) -> Dict[str, Any]:
    """P10.7's search for the frozen protocol (screened first; nothing is sent while it is held), then attached."""
    from agentic_core.science import search
    actor = _person(by)
    _searcher(user, owner_id)
    r = _find(evidence.read(owner_id), rid, actor, owner_only=True)
    v = _latest(r)
    _frozen(v)
    got = search.run(user, r["vsb_id"], search_plan(v["protocol"]), adapters=adapters)
    if got.get("state") != "searched":
        raise Refused(got.get("said") or "the search did not run")
    return {**attach_retrieval(owner_id, rid, got["id"], by), "manifest_said": got.get("said")}


# ── screening ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _check_decision(v, source_id, decision, reason_code) -> None:
    if source_id not in v["records"]:
        raise Refused("that record is not in this run")
    if decision not in DECISIONS:
        raise Refused(f"a decision is one of {', '.join(DECISIONS)}")
    codes = v["protocol"]["reason_codes"]
    if decision == "exclude" and reason_code not in codes:
        raise Refused(f"an exclusion names one of the protocol's reason codes ({', '.join(codes) or 'none set'})")
    if reason_code is not None and reason_code not in codes:
        raise Refused("that reason code is not the protocol's")


def screen(owner_id, rid, source_id: str, decision: str, by, reason_code: Optional[str] = None) -> Dict[str, Any]:
    """A person's screening decision on one record, bound to the protocol digest, recorded blind."""
    actor = _person(by)

    def fn(r):
        v = _latest(r)
        _frozen(v)
        _check_decision(v, source_id, decision, reason_code)
        entry = {"decision": decision, "reason_code": reason_code, "by": _label(actor), "account": actor,
                 "kind": "person", "at": _now(), "protocol_digest": v["protocol_digest"], "blind": True,
                 "from_suggestion": None}
        v["screening"].setdefault(source_id, []).append(entry)
        return {"recorded": entry}
    return _change(owner_id, rid, actor, fn)


def suggest(owner_id, rid, source_id: str, decision: str, by, reason_code: Optional[str] = None) -> Dict[str, Any]:
    """A model's SUGGESTION, kept as one (never a screening): shown as the model's, applied only by a person."""
    if not isinstance(by, dict) or by.get("kind") != "model":
        raise Refused("a suggestion is a model's; a person screens with screen()")

    def fn(r):
        v = _latest(r)
        _frozen(v)
        _check_decision(v, source_id, decision, reason_code)
        sid = f"sug-{uuid.uuid4().hex[:16]}"
        v["suggestions"][sid] = {"id": sid, "source_id": source_id, "decision": decision, "reason_code": reason_code,
                                 "by": "model", "served_by": by.get("served_by"), "at": _now(),
                                 "said": "a model's suggestion: not a screening, and applied only by a person",
                                 "applied_by": None}
        return v["suggestions"][sid]
    return _change(owner_id, rid, owner_id, fn)


def apply_suggestion(owner_id, rid, suggestion_id: str, by) -> Dict[str, Any]:
    """A person applies a model's suggestion: it becomes THAT PERSON's decision; nothing applies one without a
    person."""
    actor = _person(by)
    if not isinstance(suggestion_id, str) or not _SUG.fullmatch(suggestion_id):
        raise Refused("no suggestion of that id")

    def fn(r):
        v = _latest(r)
        s = v["suggestions"].get(suggestion_id)
        if not s:
            raise Refused("no suggestion of that id")
        entry = {"decision": s["decision"], "reason_code": s["reason_code"], "by": _label(actor), "account": actor,
                 "kind": "person", "at": _now(), "protocol_digest": v["protocol_digest"], "blind": True,
                 "from_suggestion": suggestion_id}
        v["screening"].setdefault(s["source_id"], []).append(entry)
        s["applied_by"] = _label(actor)
        return {"recorded": entry}
    return _change(owner_id, rid, actor, fn)


def _latest_by_account(v: Dict[str, Any], source_id: str) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for d in v["screening"].get(source_id) or []:
        if d.get("kind") == "person" and d.get("protocol_digest") == v["protocol_digest"]:
            out[_label(d.get("account"))] = d
    return out


def resolve(owner_id, rid, source_id: str, decision: str, by, reason_code: Optional[str] = None,
            note: str = "") -> Dict[str, Any]:
    """A person's recorded resolution of the screeners' disagreement on one record."""
    actor = _person(by)

    def fn(r):
        v = _latest(r)
        _frozen(v)
        _check_decision(v, source_id, decision, reason_code)
        if decision == "unsure":
            raise Refused("a resolution includes or excludes")
        #  review 2 (G15): with three or more screeners, a resolution asked while a named screener has not yet
        #  decided told the asker whether the decisions recorded so far disagreed (its success or its refusal), so it
        #  waits, as everything drawn from the standing does, until every named screener has recorded one
        if source_id in hidden(v, r):
            raise Refused(BLIND_SAID.format(n=len(hidden(v, r))))
        mine = _latest_by_account(v, source_id)
        if len({d["decision"] for d in mine.values()}) < 2:
            raise Refused("the screeners do not disagree on that record, so there is nothing to resolve")
        v["resolutions"][source_id] = {"decision": decision, "reason_code": reason_code, "by": _label(actor),
                                       "account": actor, "at": _now(), "note": str(note or "")[:1000],
                                       "protocol_digest": v["protocol_digest"]}
        return v["resolutions"][source_id]
    return _change(owner_id, rid, actor, fn)


def final(v: Dict[str, Any], source_id: str) -> Dict[str, Any]:
    """A record's standing: its decision and how (one screener, agreement, a resolution), or awaiting."""
    mine = _latest_by_account(v, source_id)
    if not mine:
        return {"decision": None, "how": "not screened"}
    ds = {d["decision"] for d in mine.values()}
    if len(ds) == 1:
        d = next(iter(mine.values()))
        return {"decision": d["decision"], "reason_code": d.get("reason_code"),
                "how": "one screener" if len(mine) == 1 else "the screeners agree"}
    res = v["resolutions"].get(source_id)
    if res and res.get("protocol_digest") == v["protocol_digest"]:
        return {"decision": res["decision"], "reason_code": res.get("reason_code"), "how": "a recorded resolution"}
    return {"decision": None, "how": "the screeners disagree and no resolution is recorded"}


def hidden(v: Dict[str, Any], r: Dict[str, Any]) -> List[str]:
    """The records of version V whose decisions are still BLIND (two or more named screeners, and not every one of
    them has recorded a decision on it): their standing is hidden from everyone, the owner included."""
    need = {_label(a) for a in r.get("screeners") or []}
    if len(need) < 2:
        return []
    return [sid for sid in v["records"] if not need <= set(_latest_by_account(v, sid))]


BLIND_SAID = ("not while the screening is blind: {n} record(s) still await a decision from a named screener, and "
              "until every screener has recorded one no one is shown a record's standing (a count, an included list "
              "or anything drawn from them)")


HIDDEN_SAID = "hidden until every screener has recorded a decision"


def _not_blind(v: Dict[str, Any], r: Dict[str, Any]) -> None:
    """review 1 (G15): what draws on the records' standing (the deliverable, its read, the pooled estimate) waits until
    no decision is blind; else it would show the owner, or a screener, the other screeners' hidden decisions."""
    h = hidden(v, r)
    if h:
        raise Refused(BLIND_SAID.format(n=len(h)))


def view(owner_id, rid, by) -> Dict[str, Any]:
    """The review as ACTOR may see it: another screener's decision on a record, and the record's standing, are hidden
    until every named screener (or, with one, that one) has recorded theirs."""
    actor = _person(by)
    r = copy.deepcopy(_find(evidence.read(owner_id), rid, actor))
    me = _label(actor)
    need = {_label(a) for a in r["screeners"]} or {me}
    v = _latest(r)
    r["label"] = label(v, r)
    standing = {}
    for ver in r["versions"]:                           # every version: a hidden decision is hidden in each
        for sid in ver["records"]:
            if len(need) < 2 or need <= set(_latest_by_account(ver, sid)):
                if ver is v:
                    standing[sid] = final(v, sid)
                continue
            ver["screening"][sid] = [d for d in ver["screening"].get(sid, []) if _label(d.get("account")) == me]
            ver["resolutions"].pop(sid, None)
            #  review 2 (G15): a suggestion another screener applied named them and its decision, so it said theirs
            for sug in (ver.get("suggestions") or {}).values():
                if sug.get("source_id") == sid and sug.get("applied_by") not in (None, me):
                    sug["applied_by"] = HIDDEN_SAID
            if ver is v:
                standing[sid] = {"decision": None, "how": "hidden until every screener has recorded a decision"}
    if actor != owner_id:
        r["versions"] = [v]
        r.pop("proposals", None)
    r["standing"] = standing
    return r


# ── systematic, and the label ─────────────────────────────────────────────────────────────────────────────────────────
def systematic(v: Dict[str, Any], r: Dict[str, Any]) -> Dict[str, Any]:
    why = []
    if v["protocol"]["methodology"] != "systematic":
        why.append(f"the protocol's methodology is {v['protocol']['methodology']}")
    accounts = [a for a in r.get("screeners") or [] if a]
    if len(set(accounts)) < 2:
        why.append("fewer than two different accounts are named as screeners")
    if not v["records"]:
        why.append("no record was screened")
    for sid in v["records"]:
        mine = _latest_by_account(v, sid)
        people = {d.get("account") for d in mine.values() if d.get("account")}
        if len(people) < 2:
            why.append("a record was not screened by two different accounts")
            break
        if not all(d.get("blind") is True for d in mine.values()):
            why.append("a record's screenings were not blind")
            break
        if final(v, sid)["decision"] not in ("include", "exclude"):
            why.append("a disagreement has no recorded resolution, or a record stands unsure")
            break
    return {"systematic": not why, "why": why}


def label(v: Dict[str, Any], r: Dict[str, Any]) -> str:
    m = v["protocol"]["methodology"]
    if m == "systematic":
        return "systematic review" if systematic(v, r)["systematic"] else NOT_SYSTEMATIC
    return f"{m} review"


# ── extraction ──────────────────────────────────────────────────────────────────────────────────────────────────────
def _typed(ftype: str, value: Any) -> Any:
    if ftype == "text":
        if not isinstance(value, str) or not value.strip():
            raise Refused("a text value is words")
        return value.strip()[:2000]
    if ftype == "boolean":
        if not isinstance(value, bool):
            raise Refused("a boolean value is true or false")
        return value
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise Refused(f"a {ftype} value is a number")
    if ftype == "integer" and int(value) != value:
        raise Refused("an integer value is a whole number")
    return int(value) if ftype == "integer" else float(value)


def extract(owner_id, rid, source_id: str, field: str, by, *, value: Any = None, span_id: Optional[str] = None,
            quote: Optional[str] = None) -> Dict[str, Any]:
    """A person's value for one template field of one record: with its span and the quoted words (checked to occur
    in the span's held text, and a number to occur in the quote), or null with "not reported". Never a model's."""
    actor = _person(by)
    from agentic_core.evidence import support
    from agentic_core.science import verify

    def change(doc):
        r = _find(doc, rid, actor)
        v = _latest(r)
        _frozen(v)
        if source_id not in v["records"]:
            raise Refused("that record is not in this run")
        tpl = {f["name"]: f["type"] for f in v["protocol"]["extraction_template"]}
        if field not in tpl:
            raise Refused("that field is not in the protocol's extraction template")
        if value is None:
            entry = {"value": None, "said": NOT_REPORTED, "span_id": None, "by": _label(actor), "at": _now()}
        else:
            typed = _typed(tpl[field], value)
            if not span_id or not isinstance(quote, str) or not quote.strip():
                raise Refused("a value carries the span it is quoted from and the quoted words (or enter it as not "
                              "reported)")
            span = evidence.find(doc, "span", span_id, r["vsb_id"])
            if span.get("source_id") != source_id:
                raise Refused("that span is not in this record's source")
            d = verify.level_d(quote, span.get("text"))
            if d["outcome"] != "match":
                raise Refused(f"the quote is not checked against the span: {d['said']}")
            if tpl[field] in ("number", "integer") and not any(abs(n - float(typed)) < 1e-12
                                                                  for n, _u, _r in support.numbers(quote)):
                raise Refused("the number is not in the quoted words")
            entry = {"value": typed, "span_id": span_id, "quote": quote.strip()[:2000], "source_fidelity": d["said"],
                     "by": _label(actor), "at": _now()}
        v["extraction"].setdefault(source_id, {})[field] = entry
        r["updated_at"] = _now()
        return entry
    return evidence.mutate(owner_id, change)


# ── synthesis ───────────────────────────────────────────────────────────────────────────────────────────────────────
def add_statement(owner_id, rid, text: str, claim_ids: List[str], by) -> Dict[str, Any]:
    """A person's synthesis statement, linked to one or more claims of the store (P10.4)."""
    actor = _person(by)
    if not isinstance(text, str) or not text.strip():
        raise Refused("a statement is words")
    if not isinstance(claim_ids, list) or not claim_ids:
        raise Refused("a statement is linked to at least one claim, whose links say what supports or contradicts it")

    def change(doc):
        r = _find(doc, rid, actor)
        v = _latest(r)
        _frozen(v)
        for c in claim_ids:
            evidence.find(doc, "claim", c, r["vsb_id"])
        st = {"text": text.strip()[:4000], "claim_ids": list(claim_ids), "by": _label(actor), "at": _now()}
        v["synthesis"].append(st)
        r["updated_at"] = _now()
        return st
    return evidence.mutate(owner_id, change)


def _statements(v: Dict[str, Any], doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    out = []
    for st in v["synthesis"]:
        rel = {"supports": 0, "partly_supports": 0, "contradicts": 0, "qualifies": 0, "context": 0, "cites_only": 0}
        spans = []
        for c in st["claim_ids"]:
            for ln in (doc.get("links") or {}).values():
                if isinstance(ln, dict) and ln.get("claim_id") == c:
                    rel[ln.get("relation")] = rel.get(ln.get("relation"), 0) + 1
                    spans.append(ln.get("span_id"))
        said = ("the links agree" if rel["contradicts"] == 0 and (rel["supports"] or rel["partly_supports"]) else
                "the links contradict each other" if rel["contradicts"] and (rel["supports"] or
                                                                             rel["partly_supports"]) else
                "the links contradict it" if rel["contradicts"] else "no supporting or contradicting link")
        out.append({**st, "links": rel, "span_ids": spans, "as_the_links_say": said})
    return out


def set_section(owner_id, rid, number: int, text: str, by) -> Dict[str, Any]:
    """The person's own words for a section the records do not draw (summary, rationale, discussion, funding)."""
    actor = _person(by)
    if number not in PERSON_WRITTEN:
        raise Refused("that section is drawn from the run's records, not written")
    if not isinstance(text, str) or not text.strip():
        raise Refused("a section is words")

    def fn(r):
        v = _latest(r)
        v["sections"][str(number)] = {"text": text.strip()[:8000], "by": _label(actor), "at": _now()}
        return v["sections"][str(number)]
    return _change(owner_id, rid, actor, fn, owner_only=True)


# ── the flow counts ─────────────────────────────────────────────────────────────────────────────────────────────────
def flow(v: Dict[str, Any]) -> Dict[str, Any]:
    """Computed only from the persisted records, in the PRISMA 2020 flow structure."""
    identified = sum(int(x.get("returned") or 0) for x in v["retrievals"])
    merged = sum(int(d.get("count") or 0) for x in v["retrievals"] for d in x.get("dedup") or []
                 if d.get("decision") == "merged")
    outside = sum(int((x.get("window") or {}).get("outside") or 0) for x in v["retrievals"])
    records = len(v["records"])
    standing = [final(v, sid) for sid in v["records"]]
    included = sum(1 for s in standing if s["decision"] == "include")
    excluded = [s for s in standing if s["decision"] == "exclude"]
    reasons: Dict[str, int] = {}
    for s in excluded:
        reasons[s.get("reason_code") or "no code"] = reasons.get(s.get("reason_code") or "no code", 0) + 1
    unsure = sum(1 for s in standing if s["decision"] == "unsure")
    awaiting = sum(1 for s in standing if s["decision"] is None)
    return {"identification": {"records_identified": identified, "duplicates_removed": merged,
                               "removed_outside_the_date_window": outside},
            "screening": {"records_screened": records - awaiting, "records_awaiting_a_decision": awaiting,
                          "records_unsure": unsure, "records_excluded": len(excluded),
                          "excluded_by_reason": dict(sorted(reasons.items()))},
            "included": {"records_included": included},
            "records_in_this_run": records, "said": COUNTS_SAID, "structure": PRISMA_FLOW}


# ── the deliverable ─────────────────────────────────────────────────────────────────────────────────────────────────
def _sections(v: Dict[str, Any], r: Dict[str, Any], doc: Dict[str, Any], fl: Dict[str, Any]) -> List[Dict[str, Any]]:
    p = v["protocol"]
    m = p["methodology"]
    included = [sid for sid in v["records"] if final(v, sid)["decision"] == "include"]
    titles = {sid: (((doc.get("sources") or {}).get(sid) or {}).get("title") or {}).get("value") for sid in included}
    drawn = {
        1: f"{r.get('title')}: {label(v, r)}",
        4: {"question": p["question"], "frame": p["frame"], "fields": p["frame_fields"]},
        5: {"protocol_version": v["version"], "protocol_digest": v["protocol_digest"],
            "frozen_at": v["started_at"]},
        6: p["criteria"],
        7: sorted({e.get("provider") for x in v["retrievals"] for e in x.get("providers") or []}),
        8: [{"retrieval": x["id"], "compiled_query": (x.get("plan") or {}).get("compiled_query"),
             "window": x.get("window"), "evidence_cutoff": x.get("evidence_cutoff"), "said": x.get("said")}
            for x in v["retrievals"]],
        9: {"screeners": len(r.get("screeners") or []) or 1, "flow": fl["screening"]},
        10: "values entered by a person with the span each is quoted from, or not reported",
        11: p["extraction_template"],
        12: [a for a in v["appraisals"]], 16: [a for a in v["appraisals"]],
        13: _statements(v, doc), 18: _statements(v, doc),
        14: fl,
        15: [{"record": sid, "title": titles[sid]} for sid in included],
        17: [{"record": sid, "values": v["extraction"].get(sid, {})} for sid in included],
    }
    out = []
    for i, name in enumerate(SECTIONS, start=1):
        if i in NOT_APPLICABLE[m]:
            body: Any = f"not applicable to a {m} review"
        elif i in PERSON_WRITTEN:
            body = (v["sections"].get(str(i)) or {}).get("text") or "nothing written for this section yet"
        else:
            got = drawn.get(i)
            body = got if got not in (None, [], {}, "") else "nothing recorded for this section"
        out.append({"number": i, "section": name, "body": body})
    return out


def make_deliverable(owner_id, rid, by) -> Dict[str, Any]:
    """The deliverable drawn from the latest version's records, kept as a new deliverable version with its counts."""
    actor = _person(by)

    def change(doc):
        r = _find(doc, rid, actor, owner_only=True)
        v = _latest(r)
        _frozen(v)
        _not_blind(v, r)
        fl = flow(v)
        d = {"deliverable_version": len(v["deliverables"]) + 1, "made_at": _now(), "made_by": _label(actor),
             "review_version": v["version"], "methodology": v["protocol"]["methodology"], "label": label(v, r),
             "systematic": systematic(v, r), "sections": _sections(v, r, doc, fl), "flow": fl,
             "sections_from": "the 22 items of the PRISMA-ScR checklist (a mapping, not an endorsement)",
             "export": EXPORT_SAID}
        d["digest"] = digest({k: d[k] for k in ("sections", "flow", "label")})
        v["deliverables"].append(d)
        r["updated_at"] = _now()
        return d
    return evidence.mutate(owner_id, change)


def read_deliverable(owner_id, rid, n: int, by) -> Dict[str, Any]:
    """A kept deliverable, refused when its counts no longer equal the run's records (a count is never edited)."""
    actor = _person(by)
    r = _find(evidence.read(owner_id), rid, actor)
    v = _latest(r)
    if not isinstance(n, int) or not 1 <= n <= len(v["deliverables"]):
        raise Refused("no deliverable of that number")
    _not_blind(v, r)                                    # a screener named after it was made is still blind
    d = copy.deepcopy(v["deliverables"][n - 1])
    now = flow(v)
    if digest(d["flow"]) != digest(now) and d["review_version"] == v["version"]:
        for part in ("identification", "screening", "included"):
            for k, val in (d["flow"].get(part) or {}).items():
                if now[part].get(k) != val:
                    raise Refused(f"a count does not equal this run's records: {k} says {val}, the records give "
                                  f"{now[part].get(k)}; a count is computed, never typed or edited")
        raise Refused("the deliverable's counts do not equal this run's records")
    if digest({k: d[k] for k in ("sections", "flow", "label")}) != d.get("digest"):
        raise Refused("the deliverable was changed after it was made: it is not shown")
    return d


# ── living review ───────────────────────────────────────────────────────────────────────────────────────────────────
def propose_update(user: Any, owner_id, rid, by, *, adapters=None, priority: str = "interactive") -> Dict[str, Any]:
    """A new search with the frozen protocol: an UPDATE PROPOSAL of the records not yet in the run. Nothing in any
    version changes."""
    from agentic_core.science import search
    actor = _person(by)
    _searcher(user, owner_id)
    r = _find(evidence.read(owner_id), rid, actor, owner_only=True)
    v = _latest(r)
    _frozen(v)
    #  G33 review 1: a proposal made by a scheduled Observatory run searches at the scheduled priority too
    got = search.run(user, r["vsb_id"], search_plan(v["protocol"]), adapters=adapters, use_cache=False,
                     priority=priority)
    if got.get("state") != "searched":
        raise Refused(got.get("said") or "the search did not run")
    pid = f"upd-{uuid.uuid4().hex[:16]}"

    def change(doc):
        rr = _find(doc, rid, actor, owner_only=True)
        vv = _latest(rr)
        ret = evidence.find(doc, "retrieval", got["id"], rr["vsb_id"])
        found = {sid for e in ret.get("providers") or [] for sid in e.get("source_ids") or []}
        new = sorted(found - set(vv["records"]))
        rr.setdefault("proposals", {})[pid] = {"id": pid, "on_version": vv["version"], "retrieval": ret["id"],
                                               "new_records": new, "at": _now(), "state": "proposed",
                                               "said": f"{len(new)} new records to screen; the run is unchanged "
                                                       f"until this is accepted"}
        return rr["proposals"][pid]
    return evidence.mutate(owner_id, change)


def accept_update(owner_id, rid, proposal_id: str, by) -> Dict[str, Any]:
    """The proposal accepted by a person: a NEW VERSION (the latest's records and decisions carried, the new records
    added unscreened); every earlier version stays as it was, byte for byte."""
    actor = _person(by)
    if not isinstance(proposal_id, str) or not _PROP.fullmatch(proposal_id):
        raise Refused("no proposal of that id")

    def change(doc):
        r = _find(doc, rid, actor, owner_only=True)
        prop = (r.get("proposals") or {}).get(proposal_id)
        if not prop or prop["state"] != "proposed":
            raise Refused("no open proposal of that id")
        v = _latest(r)
        if prop["on_version"] != v["version"]:
            raise Refused("the run has a newer version than the proposal was made on")
        nv = copy.deepcopy(v)
        nv.update(version=v["version"] + 1, created_at=_now(), deliverables=[],
                  made_from={"version": v["version"], "why": f"the update proposal {proposal_id} was accepted"})
        nv["retrievals"].append(copy.deepcopy(evidence.find(doc, "retrieval", prop["retrieval"], r["vsb_id"])))
        for sid in prop["new_records"]:
            nv["records"].setdefault(sid, {"added_at": _now(), "from": prop["retrieval"]})
        r["versions"].append(nv)
        prop.update(state="accepted", accepted_by=_label(actor), accepted_at=_now(), version=nv["version"])
        r["updated_at"] = _now()
        return {"version": nv["version"], "records_added": prop["new_records"]}
    return evidence.mutate(owner_id, change)


def dismiss_update(owner_id, rid, proposal_id: str, by) -> Dict[str, Any]:
    """G33 (W2323, P10.17 clause 4): an update proposal dismissed by a person: marked dismissed, the run unchanged (no
    version is made, none edited)."""
    actor = _person(by)
    if not isinstance(proposal_id, str) or not _PROP.fullmatch(proposal_id):
        raise Refused("no proposal of that id")

    def change(doc):
        r = _find(doc, rid, actor, owner_only=True)
        prop = (r.get("proposals") or {}).get(proposal_id)
        if not prop or prop["state"] != "proposed":
            raise Refused("no open proposal of that id")
        prop.update(state="dismissed", dismissed_by=_label(actor), dismissed_at=_now())
        return {"proposal": proposal_id, "state": "dismissed", "version": _latest(r)["version"],
                "said": "dismissed; the run is unchanged"}
    return evidence.mutate(owner_id, change)


def diff(owner_id, rid, a: int, b: int, by) -> Dict[str, Any]:
    """What changed between two versions: records added or removed, decisions added, the protocol."""
    actor = _person(by)
    r = _find(evidence.read(owner_id), rid, actor, owner_only=True)
    vs = {v["version"]: v for v in r["versions"]}
    if a not in vs or b not in vs:
        raise Refused("no version of that number")
    va, vb = vs[a], vs[b]
    return {"from": a, "to": b, "records_added": sorted(set(vb["records"]) - set(va["records"])),
            "records_removed": sorted(set(va["records"]) - set(vb["records"])),
            "protocol_changed": va["protocol"] != vb["protocol"],
            "screenings_added": sum(len(vb["screening"].get(s, [])) - len(va["screening"].get(s, []))
                                    for s in vb["screening"])}


# ── PRISMA-S: a mapping, not an endorsement ─────────────────────────────────────────────────────────────────────────
PRISMA_S_ITEMS = (("Database name", "providers[].provider"), ("Multi-database searching", "corpus"),
                  ("Study registries", None), ("Online resources and browsing", None), ("Citation searching", None),
                  ("Contacts", None), ("Other methods", None), ("Full search strategies", "plan.compiled_query"),
                  ("Limits and restrictions", "window"), ("Search filters", "providers[].filters"),
                  ("Prior work", None), ("Updates", "evidence_cutoff"), ("Dates of searches", "providers[].fetched_at"),
                  ("Peer review", None), ("Total records", "returned"), ("Deduplication", "dedup"))


def prisma_s(manifest: Dict[str, Any]) -> Dict[str, Any]:
    def val(path):
        if path is None:
            return None
        if path.startswith("providers[]."):
            k = path.split(".", 1)[1]
            return [e.get(k) for e in manifest.get("providers") or []]
        cur: Any = manifest
        for part in path.split("."):
            cur = (cur or {}).get(part) if isinstance(cur, dict) else None
        return cur
    return {"said": PRISMA_S_SAID,
            "items": [{"item": item, "field": path, "value": val(path)} if path else
                      {"item": item, "field": None, "value": None, "said": "not recorded by this search manifest"}
                      for item, path in PRISMA_S_ITEMS]}


def list_reviews(owner_id, vsb_id) -> List[Dict[str, Any]]:
    scope = evidence.check_scope(owner_id, vsb_id)
    doc = evidence.read(owner_id)
    out = []
    for r in (doc.get("reviews") or {}).values():
        if isinstance(r, dict) and r.get("vsb_id") == scope:
            v = _latest(r)
            out.append({"id": r["id"], "title": r.get("title"), "version": v["version"], "label": label(v, r),
                        "started": v["protocol_digest"] is not None, "records": len(v["records"])})
    return out


# ── erasure (agentic_core/auth/erase_person.py HOOKS) ──────────────────────────────────────────────────────────────
ERASED = "an erased account"


def _scrub(node: Any, uid: str) -> int:
    """Every value naming UID in a review taken out (its account id, and "entered by <it>"); counted."""
    n = 0
    if isinstance(node, dict):
        for k, val in list(node.items()):
            if val == uid:
                node[k] = ERASED
                n += 1
            elif isinstance(val, str) and val == f"entered by {uid}":
                node[k] = f"entered by {ERASED}"
                n += 1
            else:
                n += _scrub(val, uid)
    elif isinstance(node, list):
        for i, val in enumerate(node):
            if val == uid:
                node[i] = ERASED
                n += 1
            else:
                n += _scrub(val, uid)
    return n


def erase_hook(name: str, acct: Any) -> int:
    """A screener's account id on another person's review (G15): taken out of every review in every owner's file (the
    person's own file is erased whole before the hooks run); each decision, value and row is kept, its account "an
    erased account". Each file is read whole under its lock first; one that cannot be read stops the erasure."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    uid = (acct or {}).get("user_id") if isinstance(acct, dict) else None
    if not isinstance(uid, str) or not uid:
        return 0
    folder = evidence._path(evidence.SINGLE).parent
    if not folder.is_dir():
        return 0
    n = 0
    for p in sorted(folder.glob("*.json")):
        with store_lock(p):
            doc = read_json_strict(p, missing=dict, expect=dict)
            if doc.get("owner_id") == uid or not isinstance(doc.get("reviews"), dict):
                continue
            k = _scrub(doc["reviews"], uid)
            if k:
                atomic_write_json(p, doc)
                n += k
    return n
