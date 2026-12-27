"""W2310 (merged round G15; P10.11 clauses 1-4) - THE ENQUIRY ASSISTANT: MODES THAT DIFFER IN WHAT RUNS, AND A RECORD OF
EACH STAGE.

MODES (a declared table, shown on the page: limits()):
  quick     one provider, at most 20 records, levels A and G (agentic_core/science/verify.py);
  standard  two providers, at most 100 records, levels A, B and G, the abstracts read where a provider's terms permit it;
  deep      every provider with an adapter (each answers by its own admission), at most 300 records, one hop of citation
            lookup where a provider offers one, levels A to G with D and E on the synthesis's cited sentences.
"review", "dossier", "monitoring" and "computational" are not enquiry modes: each is routed to its own item and says so
(ROUTED). An enquiry is kept in the caller's own Science store (the evidence file of their account id: its own map
"enquiries", in its scope).

STAGES, each recorded with its start, end, counts and outcome: screen (the hazard screen, which FAILS CLOSED: held while
it is not configured, and then nothing else runs), plan, search (P10.7's, through the one egress gate or the stored
cache; no other way out), dedup, read, verify (P10.9), draft (optional). No model "reasoning" is shown, and none is
reconstructed: a stage record holds counts and outcomes only.

THE ANSWER: the verified list first, each record with only the levels its mode computes (a quick answer never shows
E); then, optionally, a synthesis by the NATIVE model in which every sentence cites a held span ("[spn-...]") whose
text is held here and passes D and E, or is WITHHELD and listed with why. On the floor (no native model on this
machine, the drafter saying floor) there is no synthesis: the list and the abstracts' own words only, saying
NO_SYNTHESIS. A draft served by an outside model is not shown. Every item is labelled by where it came from
(SOURCES_SAID); "model knowledge: no source" is never mixed into a cited answer.

This module asks no model itself: the API hands it a drafter (agentic_core/api/science.py), so no module here both
reaches a model and writes retrieved or person-entered text.
"""
from __future__ import annotations

import copy
import datetime
import re
import uuid
from typing import Any, Callable, Dict, List, Optional

from agentic_core.science import evidence, hazard, search, verify

MODES: Dict[str, Dict[str, Any]] = {
    "quick": {"providers": 1, "records": 20, "levels": ("A", "G"), "abstracts": False, "citation_hop": False,
              "said": "one provider, at most 20 records, identity (A) and current validity (G)"},
    "standard": {"providers": 2, "records": 100, "levels": ("A", "B", "G"), "abstracts": True, "citation_hop": False,
                 "said": "two providers, at most 100 records, identity (A), bibliographic accuracy (B) and current "
                         "validity (G), the abstracts read where a provider's terms permit it"},
    "deep": {"providers": None, "records": 300, "levels": ("A", "B", "C", "D", "E", "F", "G"), "abstracts": True,
             "citation_hop": True,
             "said": "every provider with an adapter, at most 300 records, one hop of citation lookup where a provider "
                     "offers it, levels A to G with source fidelity (D) and claim support (E) on the synthesis's "
                     "cited sentences"},
}
ROUTED = {"review": "a review run (P10.12): the Review tab, /api/v1/science/reviews",
          "dossier": "a dossier (P10.14): the Review tab, /api/v1/science/dossier",
          "monitoring": "the Observatory (P10.17): a saved topic run by hand or on its schedule, "
                        "/api/v1/science/observatory/topics (merged round G33)",
          "computational": "a computation (P10.19): /api/v1/science/runs, with its manifest and envelope (P10.20)"}
STAGES = ("screen", "plan", "search", "dedup", "read", "verify", "draft")
SOURCES_SAID = {"library": "your library", "index": "the platform's index (P3.22)",
                "model": "model knowledge: no source", "provider": "retrieved from {provider}"}
NO_SYNTHESIS = "no synthesis on this machine"
NOT_NATIVE = "the synthesis is drafted only by the native model; this one was served by {sb}, so it is not shown"
_CITE = re.compile(r"\[(spn-[0-9a-f]{16})\]")
#  review 1 (G15): a sentence ends at . ! or ? before a space OR straight before a capital letter, and every line
#  break ends one too; split only at a space, an uncited sentence on its own line ("A claim\nA cited one [spn-..].")
#  or run on without a space ("A claim.A cited one [spn-..].") was shown inside the cited one. Splitting more only
#  withholds more
_SENT = re.compile(r"(?<=[.!?])\s+|(?<=[.!?])(?=[A-Z])|\s*[\r\n\u2028\u2029]+\s*")
#  review 2 (G15): a sentence also ends at a full stop, ! or ? (or an ellipsis, or a full-width or ideographic one)
#  followed by closing quotes or brackets and then a space or ANY letter (a lower-case one, too), and at every line
#  or page separator Python reads as one (a vertical tab, a form feed, NEL); before, "[spn-..]." Bleach..." or
#  "[spn-..].bleach..." or "[spn-..]\u2026 Bleach..." showed the uncited sentence inside the cited one. The end is
#  kept with its sentence (a closing quote is not dropped, so a quote is still checked whole)
_END = re.compile(r"[.!?\u2026\u203c\u2047-\u2049\u3002\uff01\uff0e\uff1f][\"'\u201d\u2019\u00bb)\]]*(?=\s|[^\W\d_])"
                  r"|[\r\n\v\f\x1c-\x1e\x85\u2028\u2029]+")


def _sentences(text: str) -> List[str]:
    """The synthesis cut into sentences (review 2: every end _SENT reads, and every end _END reads); splitting more
    only withholds more."""
    out, start = [], 0
    for m in _END.finditer(text):
        out.append(text[start:m.end()])
        start = m.end()
    out.append(text[start:])
    return [x.strip() for piece in out for x in _SENT.split(piece) if x.strip()]
_ENQ = re.compile(r"enq-[0-9a-f]{16}")
_QUOTED = re.compile(r"[\"\u201c]([^\"\u201c\u201d]{3,})[\"\u201d]")


class Refused(ValueError):
    pass


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def limits() -> Dict[str, Any]:
    """The declared table the page shows, and where the other words go."""
    return {"modes": {k: {**{x: (list(y) if isinstance(y, tuple) else y) for x, y in m.items()}} for k, m in
                      MODES.items()}, "routed": ROUTED, "stages": list(STAGES)}


def _stage(name: str, started: str, outcome: str, **counts: Any) -> Dict[str, Any]:
    return {"stage": name, "started_at": started, "ended_at": _now(), "outcome": outcome, "counts": counts}


class _Capture:
    """An adapter as given, its records' abstracts kept in memory for this answer only (the store keeps what the
    rights allow, never more)."""

    def __init__(self, inner: Any, seen: Dict[str, Any]):
        self._inner, self._seen = inner, seen
        self.DECLARED = getattr(inner, "DECLARED", {})

    def search(self, plan, **kw):
        got = self._inner.search(plan, **kw)
        for r in got.get("records") or []:
            ids = (r.get("source") or {}).get("ids") or {}
            key = evidence.normalise_doi(ids.get("doi")) or ids.get("pmid")
            if key:
                self._seen[str(key)] = {"abstract": (r.get("abstract") or {}).get("value"),
                                        "said_by": (r.get("abstract") or {}).get("said_by")}
        return got

    def __getattr__(self, name):
        return getattr(self._inner, name)


def _adapters(given: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    return dict(given) if given is not None else search._adapters()


def _norm_pid(adapter: Any, pid: Any) -> Optional[str]:
    """A provider id in the adapter's own form (its wid, where it has one), so a stored id and an answered one match."""
    norm = getattr(adapter, "wid", None)
    v = norm(pid) if callable(norm) else (str(pid) if pid else None)
    return v or None


def _keep_citations(user: Any, scope, said_by: str, pairs: List[tuple]) -> int:
    """G63 (FU-2767): the provider's citation relations kept in the caller's store (map "citations"), each with the
    citing and cited source ids, the provider that said it and when; one record per (from, to, sayer), so a later hop
    that says it again changes nothing. Answers how many relations the store holds from this hop."""
    import hashlib
    from agentic_core.auth import core, owner_ids
    if not pairs:
        return 0
    owner = owner_ids.account_id_of(user) if core.auth_enabled() else None
    vsb = scope                                         # already checked by the enquiry (evidence.check_scope)
    at = evidence._now()

    def put(doc):
        cits = doc.setdefault("citations", {})
        for a, b in pairs:
            cid = "cit-" + hashlib.sha256(f"{a}|{b}|{said_by}".encode("utf-8")).hexdigest()[:16]
            cits.setdefault(cid, {"id": cid, "from": a, "to": b, "said_by": said_by, "at": at, "vsb_id": vsb,
                                  "kind": "cites"})
        return len(set(pairs))
    return evidence.mutate(owner, put)


def _citation_hop(user: Any, scope, ad: Dict[str, Any], provs: List[str], doc: Dict[str, Any],
                  ids: List[str]) -> str:
    """G33 (W2322, FU-2728): the deep mode's ONE HOP of citation lookup, made where an adapter offers one (citations):
    the works the records read cite, as that provider answers them (a held provider: only those its held copies hold,
    never fetched), each kept in the caller's store like any record; the stage says how many were found and kept.
    G63 (FU-2767): each relation the provider states between a record read and a cited work kept is kept too, in the
    store's citations map (citing source, cited source, the provider that said it, when), so the atlas draws it."""
    offering = [k for k in provs if callable(getattr(ad[k], "citations", None))]
    if not offering:
        return "no provider here offers a citation lookup, so none was made"
    from agentic_core.science.providers import keep
    parts = []
    for k in offering:
        by = getattr(ad[k], "BY", k)
        pids = [((doc["sources"].get(sid) or {}).get("ids") or {}).get("provider_ids", {}).get(by) for sid in ids]
        pids = [x for x in pids if isinstance(x, str) and x]
        got = ad[k].citations(pids, user=user) if pids else {"state": "searched", "records": [], "referenced": 0}
        if got.get("state") != "searched":
            parts.append(f"{k}: {got.get('said') or 'not searched'}")
            continue
        kept, kept_by_pid = 0, {}
        for rec in got.get("records") or []:
            src = keep(user, scope, {**rec, "source": search._as_source(rec["source"])})
            kept += 1
            pid = ((src.get("ids") or {}).get("provider_ids") or {}).get(by) if isinstance(src, dict) else None
            if pid:
                kept_by_pid[_norm_pid(ad[k], pid)] = src["id"]
        read_by_pid = {}
        for sid in ids:
            pid = ((doc["sources"].get(sid) or {}).get("ids") or {}).get("provider_ids", {}).get(by)
            if isinstance(pid, str) and pid:
                read_by_pid.setdefault(_norm_pid(ad[k], pid), sid)
        rels = [(read_by_pid.get(_norm_pid(ad[k], r.get("citing"))), kept_by_pid.get(_norm_pid(ad[k], r.get("cited"))))
                for r in (got.get("relations") or []) if isinstance(r, dict)]
        n_rel = _keep_citations(user, scope, by, [(a, b) for a, b in rels if a and b and a != b])
        parts.append(f"{k}: made, one hop from {len(pids)} records read: {kept} cited works found and kept"
                     + (f" of {got['referenced']} cited" if isinstance(got.get("referenced"), int) else "")
                     + f"; {n_rel} citation relations kept")
    return "; ".join(parts)


def run(user: Any, vsb_id: Optional[str], question: str, mode: str, *, terms: Optional[List[str]] = None,
        adapters: Optional[Dict[str, Any]] = None, lookup: Optional[Callable] = None,
        drafter: Optional[Callable[[str, List[Dict[str, Any]]], Dict[str, Any]]] = None,
        include_library: bool = False) -> Dict[str, Any]:
    """One enquiry in MODE: its stages recorded, its answer composed, the record kept (a held or refused one is
    answered and nothing is kept or sent)."""
    from agentic_core.auth import core, owner_ids
    if mode in ROUTED:
        return {"state": "routed", "mode": mode, "said": f"'{mode}' is not an enquiry mode: it is {ROUTED[mode]}"}
    if mode not in MODES:
        raise Refused(f"the mode is one of {', '.join(MODES)} (or {', '.join(ROUTED)}, routed to their own items)")
    if not isinstance(question, str) or not question.strip() or len(question) > 2000:
        raise Refused("an enquiry names the person's question (1 to 2000 characters)")
    m = MODES[mode]
    owner_id = owner_ids.account_id_of(user) if core.auth_enabled() else None
    scope = evidence.check_scope(owner_id, vsb_id)
    stages: List[Dict[str, Any]] = []

    t = _now()
    got = hazard.screen([question] + list(terms or []), "question")
    stages.append(_stage("screen", t, got["outcome"]))
    if got["outcome"] != "not_refused":
        return {"state": got["outcome"], "said": got["said"], "stages": stages, "sent": False, "kept": False}

    t = _now()
    ad = _adapters(adapters)
    names = list(ad)
    provs = names[:m["providers"]] if m["providers"] else names
    seen: Dict[str, Any] = {}
    wrapped = {k: _Capture(ad[k], seen) for k in provs}
    p = search.plan(question.strip(), list(terms or [question.strip()]), providers=provs,
                    rows=min(m["records"], 50), include_library=include_library)     # G152: the gate takes 1 to 50 a page
    stages.append(_stage("plan", t, "planned", providers=len(provs), records_at_most=m["records"],
                         terms=len(p["terms"])))

    t = _now()
    man = search.run(user, scope, p, adapters=wrapped)
    if man.get("state") != "searched":
        stages.append(_stage("search", t, man.get("state") or "not run"))
        return {"state": man.get("state"), "said": man.get("said"), "stages": stages, "sent": False, "kept": False}
    stages.append(_stage("search", t, "searched", providers_answered=sum(
        1 for e in man["providers"] if e["state"] == "succeeded"), returned=man["returned"], kept=man["kept"]))

    t = _now()
    merged = sum(int(d.get("count") or 0) for d in man["dedup"] if d.get("decision") == "merged")
    possible = sum(1 for d in man["dedup"] if d.get("decision") == "possible_duplicate")
    stages.append(_stage("dedup", t, "joined", merged=merged, possible_duplicates_for_the_person=possible))

    t = _now()
    doc = evidence.read(owner_id)
    ids: List[str] = []
    for e in man["providers"]:
        for sid in e.get("source_ids") or []:
            if sid not in ids:
                ids.append(sid)
    cut = max(0, len(ids) - m["records"])
    ids = ids[:m["records"]]
    abstracts_read = 0
    items = []
    for sid in ids:
        src = doc["sources"].get(sid) or {}
        sids = src.get("ids") or {}
        key = sids.get("doi") or sids.get("pmid")
        ab = (seen.get(str(key)) or {}).get("abstract") if m["abstracts"] else None
        abstracts_read += bool(ab)
        spans = [s for s in (doc.get("spans") or {}).values() if isinstance(s, dict) and s.get("source_id") == sid]
        items.append({"source_id": sid, "title": (src.get("title") or {}).get("value"),
                      "ids": {k: sids.get(k) for k in ("doi", "pmid") if sids.get(k)},
                      "from": SOURCES_SAID["provider"].format(provider=src.get("provider") or "a provider"),
                      "abstract": ab, "abstract_said_by": (seen.get(str(key)) or {}).get("said_by") if ab else None,
                      "span_ids": [s["id"] for s in spans]})
    hop = _citation_hop(user, scope, ad, provs, doc, ids) if m["citation_hop"] else "not in this mode"
    stages.append(_stage("read", t, "read", records=len(items), cut_by_the_mode=cut, abstracts_read=abstracts_read,
                         citation_hop=hop))

    t = _now()
    verified = []
    for it in items:
        src = doc["sources"].get(it["source_id"]) or {}
        ref = {**it["ids"], "title": it["title"], "venue": (src.get("venue") or {}).get("value")}
        levels = []
        a = verify.level_a(ref, lookup) if it["ids"] else verify._level(
            "A", "not_checked", "identity not checked: the record has no DOI or PMID", "a lookup at a provider")
        levels.append({k: v for k, v in a.items() if k != "record"})
        rec_src = ((a.get("record") or {}).get("source")) if a.get("record") else None
        if "B" in m["levels"] and rec_src:
            levels.append(verify.level_b(ref, rec_src))
        if "C" in m["levels"]:
            levels.append(verify.level_c(src))
        if "G" in m["levels"]:
            levels.append(verify.level_g(rec_src or src))
        verified.append({**it, "levels": sorted(levels, key=lambda x: x["level"]),
                         "words": [x["said"] for x in sorted(levels, key=lambda x: x["level"])]})
    stages.append(_stage("verify", t, "computed", records=len(verified), levels=list(m["levels"])))

    t = _now()
    synthesis = _draft(question, mode, verified, doc, drafter)
    stages.append(_stage("draft", t, synthesis["state"], sentences_shown=len(synthesis.get("sentences") or []),
                         sentences_withheld=len(synthesis.get("withheld") or [])))

    library = [{"source_id": s, "from": SOURCES_SAID["library"]} for s in (man.get("library_matches") or [])]
    record = {"id": f"enq-{uuid.uuid4().hex[:16]}", "vsb_id": scope, "question": question.strip(), "mode": mode,
              "limits": {k: (list(v) if isinstance(v, tuple) else v) for k, v in m.items()},
              "retrieval_id": man["id"], "stages": stages, "created_at": _now(),
              "answer": {"verified": [{k: v for k, v in x.items() if k != "abstract"} for x in verified],
                         "synthesis": {k: v for k, v in synthesis.items()}, "library": library,
                         "index": {"from": SOURCES_SAID["index"], "said": "not consulted by this enquiry"}}}

    def put(d):
        d.setdefault("enquiries", {})
        d["enquiries"][record["id"]] = copy.deepcopy(record)
        return copy.deepcopy(record)
    kept = evidence.mutate(owner_id, put)
    kept["answer"]["verified"] = verified              # the abstracts' words shown to the person who asked, not kept
    #  G152 (FU-3013) - the records a provider does not permit to be kept: in this answer only, credited; and beside a kept
    #  record of the same work, what such a provider says of it where that is worse (a retraction is never left unsaid)
    shown = man.get("shown_records") or []
    kept["answer"]["shown_not_kept"] = shown
    kept["answer"]["verified"] = [{**it, "also_said": _also_said(it["ids"], shown)} for it in verified]
    return {"state": "answered", "sent": man.get("sent") is True, "kept": True, "manifest_said": man.get("said"), **kept}


def _also_said(ids: Dict[str, Any], shown: List[Dict[str, Any]]) -> List[str]:
    """Each notice a shown-and-not-kept record of the same DOI or PMID carries, in words, with its credit."""
    words = {"retracted": "retracted", "expression_of_concern": "under an expression of concern", "corrected": "corrected"}
    return [f"{r['credit']}: this work is {words[r['status']['state']]}" for r in shown
            if (r.get("status") or {}).get("state") in words
            and any(ids.get(k) and str(ids[k]) == str(r["ids"].get(k)) for k in ("doi", "pmid"))]


def _draft(question: str, mode: str, verified: List[Dict[str, Any]], doc: Dict[str, Any],
           drafter: Optional[Callable]) -> Dict[str, Any]:
    """The optional synthesis: every sentence cites a held span or is withheld; on the floor, none."""
    if drafter is None:
        return {"state": "not_asked", "said": NO_SYNTHESIS, "sentences": [], "withheld": []}
    spans = []
    for it in verified:
        for sid in it["span_ids"]:
            s = (doc.get("spans") or {}).get(sid) or {}
            text = s.get("text") or (it.get("abstract") if (s.get("where") or {}).get("kind") == "abstract" else None)
            if text:
                spans.append({"span_id": sid, "source_id": it["source_id"], "text": text})
    if not spans:
        return {"state": "no_spans", "said": "no synthesis: no span's text is held for these records, so no sentence "
                                             "could cite one", "sentences": [], "withheld": []}
    got = drafter(question, spans) or {}
    sb = str(got.get("served_by") or "")
    if not sb or got.get("floor") is not False:
        return {"state": "floor", "said": NO_SYNTHESIS, "served_by": sb or None, "sentences": [], "withheld": []}
    if got.get("is_external"):
        return {"state": "not_native", "said": NOT_NATIVE.format(sb=sb), "served_by": sb, "sentences": [],
                "withheld": []}
    text = str(got.get("text") or "")
    screen = hazard.screen([text], "model_draft")
    if screen["outcome"] != "not_refused":
        return {"state": screen["outcome"], "said": screen["said"], "served_by": sb, "sentences": [], "withheld": []}
    by_id = {s["span_id"]: s for s in spans}
    shown, withheld = [], []
    for sent in _sentences(text):
        cites = _CITE.findall(sent)
        if not cites:
            withheld.append({"sentence": sent, "why": "it cites no held span"})
            continue
        bad = [c for c in cites if c not in by_id]
        if bad:
            withheld.append({"sentence": sent, "why": f"it cites a span that is not held for this answer ({bad[0]})"})
            continue
        claim = _CITE.sub("", sent).strip()
        levels = []
        if mode == "deep":
            e = verify.level_e(claim, " ".join(by_id[c]["text"] for c in cites))
            levels.append({k: e[k] for k in ("level", "name", "outcome", "said")})
            if e["outcome"] == "inconsistent":
                withheld.append({"sentence": sent, "why": e["said"]})
                continue
            quoted = _QUOTED.findall(claim)
            if not quoted:
                levels.append({"level": "D", "name": verify.LEVELS["D"], "outcome": "not_checked",
                               "said": "source fidelity not checked: the sentence quotes no words"})
            else:
                held = " ".join(by_id[c]["text"] for c in cites)
                ds = [verify.level_d(q, held) for q in quoted]
                bad_d = [x for x in ds if x["outcome"] != "match"]
                if bad_d:
                    withheld.append({"sentence": sent, "why": bad_d[0]["said"]})
                    continue
                levels.append({k: ds[0][k] for k in ("level", "name", "outcome", "said")})
        shown.append({"sentence": sent, "cites": cites, "levels": levels})
    return {"state": "drafted", "served_by": sb, "sentences": shown, "withheld": withheld,
            "said": f"drafted by {sb}; every sentence shown cites a held span; sentences withheld: {len(withheld)}"}


def get(owner_id: Optional[str], vsb_id, enquiry_id: str) -> Dict[str, Any]:
    scope = evidence.check_scope(owner_id, vsb_id)
    if not isinstance(enquiry_id, str) or not _ENQ.fullmatch(enquiry_id):
        raise evidence.Unknown("enquiry")
    rec = (evidence.read(owner_id).get("enquiries") or {}).get(enquiry_id)
    if not isinstance(rec, dict) or (scope is not evidence.ANY and rec.get("vsb_id") != scope):
        raise evidence.Unknown("enquiry")
    return copy.deepcopy(rec)
