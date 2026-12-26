"""W2306 (merged round G05; P10.7 clauses 1-6) - EVERY SEARCH LEAVES A MANIFEST: what was asked, of whom, when, what
came back and what was cut.

plan() builds the QUERY PLAN from terms whose origin is always said: "person" (the person's own), "synonym_table"
(docs/SCIENCE_SYNONYMS.json, the platform's spelling variants) or "model_suggestion_accepted" (a model's suggestion
the person added). A suggestion the person did not accept is listed as suggested and is never compiled. compile_query()
is deterministic: the same plan gives the same query, and no model writes or runs a query (this module imports none).

run() screens the question and the compiled query (agentic_core/science/hazard.py) BEFORE anything is sent: held while
the screen is not configured, refused when it refuses; then, per provider, asks the adapter (each through the one
egress gate), or answers from the cache (an earlier retrieval of the same request by the same owner in the same scope,
younger than CACHE_MAX_AGE_S: "cached at <time>", never "current"; G152: never for a provider whose records are shown and
not kept). It joins the records (normalised DOI, then
PMID/PMCID, as providers.join does), lists a title-year-venue match as a POSSIBLE duplicate for the person (never
merged), filters by the date window by the date KIND it names (a record without that kind is kept and counted), keeps
each record in the caller's evidence store, and writes the manifest into the RETRIEVAL record: question, plan, per
provider the compiled query, its state (succeeded | unavailable | not_searched, with the reason), counts returned and
kept, truncation (the page cap and the number not fetched), the filters and window, the dedup decisions, cache use,
the evidence cutoff (the latest retrieval time) and the corpus.

THE WORDS "exhaustive", "comprehensive" and "all" are said only when every admitted provider succeeded with no
truncation (complete()); unsupported_words() is the census over any answer text.
"""
from __future__ import annotations

import copy
import datetime
import hashlib
import json
import pathlib
import re
from typing import Any, Dict, List, Optional

from agentic_core.science import evidence, hazard

ROOT = pathlib.Path(__file__).resolve().parents[2]
SYNONYMS = ROOT / "docs" / "SCIENCE_SYNONYMS.json"
TERM_ORIGINS = ("person", "synonym_table", "model_suggestion_accepted")
DATE_KINDS = ("published", "online", "posted", "indexed", "updated")
KIND_FIELDS = {"published": ("published_print", "published_online"), "online": ("published_online",),
               "posted": ("posted",), "indexed": ("indexed",), "updated": ("updated",)}
PRESETS = {"last_7_days": 7, "last_30_days": 30, "last_90_days": 90, "last_12_months": 365, "last_5_years": 1826,
           "custom": None, "foundational": None}
CACHE_MAX_AGE_S = 24 * 3600
ABSOLUTE_WORDS = ("exhaustive", "comprehensive", "all")
LIBRARY = "your library"


class Refused(ValueError):
    pass


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def _iso(t: datetime.datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def synonyms() -> Dict[str, List[str]]:
    try:
        doc = json.loads(SYNONYMS.read_text(encoding="utf-8"))
        return {str(k).casefold(): [str(x) for x in v] for k, v in (doc.get("table") or {}).items()}
    except Exception:                                   # noqa: BLE001 - a table not read adds no term
        return {}


def window(preset: str, kind: str = "published", *, start: Optional[str] = None, end: Optional[str] = None,
           today: Optional[datetime.date] = None) -> Dict[str, Any]:
    """A date window by preset, each saying which date kind it filters."""
    if preset not in PRESETS:
        raise Refused(f"the date window is one of {', '.join(PRESETS)}")
    if kind not in DATE_KINDS:
        raise Refused(f"the date kind is one of {', '.join(DATE_KINDS)}")
    today = today or datetime.date.today()
    if preset == "foundational":
        lo, hi = None, end
    elif preset == "custom":
        if not start and not end:
            raise Refused("a custom window names a start or an end")
        lo, hi = start, end
    else:
        lo, hi = (today - datetime.timedelta(days=PRESETS[preset])).isoformat(), today.isoformat()
    for d in (lo, hi):
        if d is not None and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(d)):
            raise Refused("a window's dates are YYYY-MM-DD")
    said = (f"{kind} date from {lo} to {hi}" if lo and hi else f"{kind} date from {lo}" if lo else
            f"{kind} date up to {hi}" if hi else f"{kind} date: no lower bound (foundational)")
    return {"preset": preset, "kind": kind, "start": lo, "end": hi, "said": said}


def plan(question: str, person_terms: List[str], *, suggestions: Optional[List[Dict[str, Any]]] = None,
         use_synonyms: bool = True, providers: Optional[List[str]] = None, date_window: Optional[Dict[str, Any]] = None,
         include_library: bool = False, rows: int = 20) -> Dict[str, Any]:
    """The query plan; every term with its origin. suggestions: [{"term", "accepted": bool}] (a model's, labelled)."""
    if not isinstance(question, str) or not question.strip():
        raise Refused("a search names the person's question")
    terms: List[Dict[str, str]] = []

    def add(t: str, origin: str):
        t = re.sub(r"\s+", " ", str(t)).strip()
        if t and t.casefold() not in {x["term"].casefold() for x in terms}:
            terms.append({"term": t, "origin": origin})
    for t in person_terms or []:
        add(t, "person")
    offered = []
    for s in suggestions or []:
        offered.append({"term": str(s.get("term", "")), "by": "model", "accepted": s.get("accepted") is True})
        if s.get("accepted") is True:
            add(s.get("term", ""), "model_suggestion_accepted")
    if use_synonyms:
        table = synonyms()
        for t in list(terms):
            for alt in table.get(t["term"].casefold(), []):
                add(alt, "synonym_table")
    if not terms:
        raise Refused("a search has at least one term")
    return {"question": question.strip(), "terms": terms, "suggested": offered,
            "providers": list(providers or ["crossref", "europepmc"]), "window": date_window,
            "include_library": bool(include_library), "rows": int(rows)}


def compile_query(p: Dict[str, Any]) -> str:
    """Deterministic: the compiled terms in their plan order, a variant joined to its term by OR."""
    groups: List[List[str]] = []
    for t in p["terms"]:
        if t["origin"] not in TERM_ORIGINS:
            raise Refused("a term's origin is not one this planner knows")
        if t["origin"] == "synonym_table" and groups:
            groups[-1].append(t["term"])
        else:
            groups.append([t["term"]])
    return " ".join(g[0] if len(g) == 1 else "(" + " OR ".join(g) + ")" for g in groups)


def request_digest(provider: str, query: str, rows: int) -> str:
    return hashlib.sha256(json.dumps([provider, query, rows]).encode()).hexdigest()


def _adapters() -> Dict[str, Any]:
    from agentic_core.science.providers import arxiv, crossref, ctgov, europepmc, ncbi, openalex
    #  G33 (W2322): the second provider set answers only from the Owner's held copies (providers/held.py), never sent
    return {"crossref": crossref, "europepmc": europepmc, "openalex": openalex, "ncbi": ncbi, "arxiv": arxiv,
            "ctgov": ctgov}


HELD_PROVIDERS = ("openalex", "ncbi", "arxiv", "ctgov")


def _record_date(src: Dict[str, Any], kind: str) -> Optional[str]:
    for f in KIND_FIELDS[kind]:
        d = (src.get("dates") or {}).get(f)
        if isinstance(d, dict) and d.get("value"):
            return str(d["value"])[:10]
    return None


def _in_window(day: str, w: Dict[str, Any]) -> bool:
    lo, hi = w.get("start"), w.get("end")
    d = day + {4: "-01-01", 7: "-01"}.get(len(day), "")
    return (lo is None or d >= lo) and (hi is None or d <= hi)


def _work_key(src: Dict[str, Any]) -> Optional[tuple]:
    def v(f):
        x = src.get(f)
        return x.get("value") if isinstance(x, dict) else x
    title, venue = v("title"), v("venue")
    year = (_record_date(src, "published") or _record_date(src, "posted") or "")[:4]
    if not title or not year:
        return None
    from agentic_core.science.verify import norm
    return (norm(title), year, norm(venue or ""))


def complete(manifest: Dict[str, Any]) -> bool:
    """Every admitted provider asked succeeded, from fresh or cache, with nothing cut."""
    provs = manifest.get("providers") or []
    return bool(provs) and all(p["state"] == "succeeded" and p["truncation"]["truncated"] is False for p in provs)


def unsupported_words(text: str, manifest: Dict[str, Any]) -> List[str]:
    """The census: each of ABSOLUTE_WORDS in TEXT while the manifest is not complete."""
    if complete(manifest):
        return []
    return [w for w in ABSOLUTE_WORDS if re.search(rf"(?i)\b{w}\b", str(text or ""))]


def _cached(owner_id, vsb_id, digest: str, now: datetime.datetime) -> Optional[Dict[str, Any]]:
    doc = evidence.read(owner_id)
    best = None
    for r in (doc.get("retrievals") or {}).values():
        if not isinstance(r, dict) or r.get("vsb_id") != vsb_id:
            continue
        for p in r.get("providers") or []:
            #  review 2 (G05): the cache answers only for a request whose every returned record was kept and is still
            #  held; the earlier search may have set a date window (not part of the request digest) that left records
            #  out, or a kept source may since have been removed, and an answer rebuilt from what is left would read
            #  as nothing cut
            if p.get("not_kept") != 0 or any(sid not in doc["sources"] for sid in p.get("source_ids") or []):
                continue
            if p.get("request_digest") == digest and p.get("state") == "succeeded" and p.get("fetched_at"):
                t = datetime.datetime.strptime(p["fetched_at"], "%Y-%m-%dT%H:%M:%SZ").replace(
                    tzinfo=datetime.timezone.utc)
                age = (now - t).total_seconds()
                if 0 <= age <= CACHE_MAX_AGE_S and (best is None or t > best[0]):
                    best = (t, p, age)
    if not best:
        return None
    t, p, age = best
    recs = [{"source": copy.deepcopy(doc["sources"][sid])} for sid in p.get("source_ids") or []]
    return {"entry": p, "records": recs, "age_s": int(age)}


_SOURCE_FIELDS = tuple(evidence.SOURCE_KEYS)


def _as_source(src: Dict[str, Any]) -> Dict[str, Any]:
    """A stored or joined source in the shape add_source takes (its own record fields only)."""
    out = {k: copy.deepcopy(src[k]) for k in _SOURCE_FIELDS if k in src and src[k] is not None}
    if isinstance(out.get("ids"), dict):
        out["ids"] = {k: v for k, v in out["ids"].items() if k in evidence.ID_KEYS}
    return out


def run(user: Any, vsb_id: Optional[str], p: Dict[str, Any], *, adapters: Optional[Dict[str, Any]] = None,
        use_cache: bool = True, now: Optional[datetime.datetime] = None,
        priority: str = "interactive") -> Dict[str, Any]:
    """Screens, searches, joins, filters, keeps and writes the manifest in the caller's own store (by the account's
    id, as providers.keep keeps a record). Answers the RETRIEVAL record. G33 (W2323): a scheduled run (the Observatory's
    job) asks each adapter at the scheduled priority with the person as its principal, so a fetched provider's request
    waits behind every interactive one in the same buckets."""
    if priority not in ("interactive", "scheduled"):
        raise Refused("the priority is interactive or scheduled")
    from agentic_core.auth import core, owner_ids
    from agentic_core.science.providers import join
    owner_id = owner_ids.account_id_of(user) if core.auth_enabled() else None
    now = now or _now()
    scope = evidence.check_scope(owner_id, vsb_id)
    query = compile_query(p)
    screens = {}
    for surface, texts in (("question", [p["question"]]), ("query_plan", [query])):
        got = hazard.screen(texts, surface)
        screens[surface] = {"outcome": got["outcome"], "said": got["said"]}
        if got["outcome"] != "not_refused":
            return {"state": got["outcome"], "said": got["said"], "screen": screens, "providers": [],
                    "sent": False}
    ad = adapters or _adapters()
    entries, lists = [], []
    for name in p["providers"]:
        dig = request_digest(name, query, p["rows"])
        entry: Dict[str, Any] = {"provider": name, "compiled_query": query, "request_digest": dig,
                                 "filters": "none sent to the provider; the date window is applied here"}
        hit = _cached(owner_id, scope, dig, now) if use_cache else None
        if hit:
            prev = hit["entry"]
            entry.update(state="succeeded", said=f"cached at {prev['fetched_at']}",
                         cache={"used": True, "cached_at": prev["fetched_at"], "age_s": hit["age_s"]},
                         fetched_at=prev["fetched_at"], returned=prev.get("returned", len(hit["records"])),
                         total_offered=prev.get("total_offered"), truncation=copy.deepcopy(prev["truncation"]))
            lists.append(hit["records"])
            entries.append(entry)
            continue
        if name not in ad:
            entry.update(state="not_searched", said="not searched: no adapter of that name", returned=0,
                         cache={"used": False}, truncation={"truncated": False, "cap_pages": None, "not_fetched": 0})
            lists.append([])
            entries.append(entry)
            continue
        kw = {} if priority == "interactive" else {"priority": priority, "principal": user}
        got = ad[name].search({"query": query, "rows": p["rows"], "data_class": "person_entered"}, user=user, **kw)
        fetched = _iso(_now())
        recs = got.get("records") or []
        total = got.get("total_offered")
        not_fetched = max(0, int(total) - len(recs)) if isinstance(total, int) and not isinstance(total, bool) \
            else None
        #  review 1 (G05): a provider that did not say how many it holds may have held more than was read, so the
        #  search is not complete (truncated None: not known), never read as nothing cut
        truncated = True if got.get("stopped") or not_fetched else (False if not_fetched == 0 else None)
        from agentic_core.science.providers import MAX_PAGES
        state = "succeeded" if got.get("state") == "searched" and not got.get("stopped") else \
            "unavailable" if got.get("kind") in ("unavailable", "rate_limited") or got.get("stopped") else "not_searched"
        #  G44a: a provider that was not asked (retrieval off, a refusal before the wire) gives no time of evidence: the
        #  summary said "evidence up to <now>" with nothing fetched
        fetched = None if state == "not_searched" else fetched
        entry.update(state=state, said=got.get("said"), fetched_at=fetched, returned=len(recs), total_offered=total,
                     cache={"used": False, "fresh_at": fetched},
                     truncation={"truncated": truncated, "cap_pages": MAX_PAGES, "rows_per_page": p["rows"],
                                 "not_fetched": not_fetched,
                                 "said": (f"{not_fetched} offered and not fetched (at most {MAX_PAGES} pages of "
                                          f"{p['rows']})" if not_fetched else
                                          f"reading stopped: {got.get('stopped')}" if got.get("stopped") else
                                          "nothing cut" if truncated is False else
                                          "the provider did not say how many records it holds, so whether anything "
                                          "was cut is not known")})
        lists.append(recs)
        entries.append(entry)
    before = sum(len(x) for x in lists)
    #  G152 (FU-3013) - a record a provider said that does not permit its metadata to be kept is SHOWN to the person who
    #  asked, credited, and nothing of it (a title, an id) is written: not joined into a kept record, not in the manifest
    #  but as a count
    from agentic_core.science.providers import not_keepable, shown_only
    asked: Dict[str, bool] = {}
    refused = {(li, ri): not_keepable(r, asked) for li, recs in enumerate(lists) for ri, r in enumerate(recs)}
    shown_not_kept = []
    #  review 2 (G05): each record carries where it came from through the join, so a record with no DOI, PMID or PMCID
    #  is still mapped to the source it was kept as (else a cached answer would silently lose it)
    joined = join(*[[{**r, "_from": (li, ri)} for ri, r in enumerate(recs) if not refused[(li, ri)]]
                    for li, recs in enumerate(lists)])
    keepable = sum(1 for w_ in refused.values() if not w_)
    decisions = []
    if keepable != len(joined):
        decisions.append({"decision": "merged", "count": keepable - len(joined),
                          "by": "the same normalised DOI, else the same PMID or PMCID"})
    keyed: Dict[tuple, int] = {}
    for i, r in enumerate(joined):
        k = _work_key(r["source"])
        if k is None:
            continue
        if k in keyed:
            a, b = joined[keyed[k]]["source"].get("ids") or {}, r["source"].get("ids") or {}
            decisions.append({"decision": "possible_duplicate", "merged": False,
                              "records": [a.get("doi") or a.get("pmid"), b.get("doi") or b.get("pmid")],
                              "by": "the same title, year and venue after normalisation: for the person to judge"})
        else:
            keyed[k] = i
    w = p.get("window")
    kept, outside, undated = [], 0, 0
    for r in joined:
        if w:
            day = _record_date(r["source"], w["kind"])
            if day is None:
                undated += 1
            elif not _in_window(day, w):
                outside += 1
                continue
        kept.append(r)
    for li, recs in enumerate(lists):
        for ri, r in enumerate(recs):
            day = _record_date(r["source"], w["kind"]) if w else None
            if refused[(li, ri)] and not (day and not _in_window(day, w)):
                shown_not_kept.append(shown_only(r, refused[(li, ri)]))
    from agentic_core.science.providers import keep as _keep
    stored = [_keep(user, scope, {**{k: v for k, v in r.items() if k != "_from"}, "source": _as_source(r["source"])})
              for r in kept]
    by_from = {r["_from"]: s["id"] for r, s in zip(kept, stored) if r.get("_from") is not None}
    by_ids = {}
    for s in stored:
        for k in ("doi", "pmid", "pmcid"):
            if (s.get("ids") or {}).get(k):
                by_ids[(k, s["ids"][k])] = s["id"]
    for li, (entry, recs) in enumerate(zip(entries, lists)):
        ids, not_kept = [], 0
        for ri, r in enumerate(recs):
            if refused[(li, ri)]:
                not_kept += 1
                continue
            i = (r["source"].get("ids") or {})
            sid = next((by_ids[(k, i[k])] for k in ("doi", "pmid", "pmcid") if i.get(k) and (k, i[k]) in by_ids),
                       by_from.get((li, ri)))
            not_kept += sid is None
            if sid and sid not in ids:
                ids.append(sid)
        entry["source_ids"] = ids
        entry["not_kept"] = not_kept
        entry["kept"] = len(ids)
        entry["shown_not_kept"] = sum(1 for ri in range(len(recs)) if refused[(li, ri)])
    corpus = [e["provider"] for e in entries]
    library = None
    if p.get("include_library"):
        corpus.append(LIBRARY)
        terms = [t["term"].casefold() for t in p["terms"]]
        doc = evidence.read(owner_id)
        library = sorted(s["id"] for s in doc["sources"].values() if isinstance(s, dict) and s.get("vsb_id") == scope
                         and s["id"] not in {x["id"] for x in stored}
                         and any(t in str(((s.get("title") or {}).get("value")) or "").casefold() for t in terms))
    fetched = [e["fetched_at"] for e in entries if e.get("fetched_at")]
    manifest = {
        "plan": {"terms": p["terms"], "suggested": p["suggested"], "compiled_query": query, "rows": p["rows"]},
        "providers": entries, "screen": screens,
        "window": (dict(w, outside=outside, without_that_date_kept=undated) if w else None),
        "dedup": decisions, "evidence_cutoff": max(fetched) if fetched else None, "corpus": corpus,
        "library_matches": library, "returned": before, "kept": len(stored), "shown_not_kept": len(shown_not_kept),
    }
    manifest["complete"] = complete(manifest)
    manifest["said"] = summary(manifest)
    rec = evidence.add_retrieval(owner_id, scope, p["question"])

    def fill(doc):
        r = doc["retrievals"][rec["id"]]
        r.update(copy.deepcopy(manifest))
        return copy.deepcopy(r)
    #  G44a: "sent" is whether any provider was asked now; with every one off or refused, or answered from the kept
    #  copy, nothing left the platform, and the answer says so (it said sent: True whatever happened)
    sent = any(e.get("state") not in (None, "not_searched") and not (e.get("cache") or {}).get("used") for e in entries)
    return {"state": "searched", "sent": sent, **evidence.mutate(owner_id, fill),
            "shown_records": shown_not_kept}        # for this answer only: never in the stored manifest


def summary(m: Dict[str, Any]) -> str:
    n = len(m["providers"])
    ok = [e for e in m["providers"] if e["state"] == "succeeded"]
    cached = [e for e in ok if e["cache"].get("used")]
    parts = []
    if m.get("complete"):
        parts.append(f"All {n} providers asked answered and nothing was cut")
    else:
        parts.append(f"{len(ok)} of {n} providers answered")
        for e in m["providers"]:
            if e["state"] != "succeeded":
                parts.append(f"{e['provider']}: {e['said']}")
            elif e["truncation"]["truncated"] is not False:
                parts.append(f"{e['provider']}: {e['truncation']['said']}")
    for e in cached:
        parts.append(f"{e['provider']} answered from the cache, cached at {e['cache']['cached_at']}")
    parts.append(f"{m['returned']} records returned, {m['kept']} kept")
    if m.get("shown_not_kept"):
        parts.append(f"{m['shown_not_kept']} shown and not kept (their provider's metadata may not be kept here)")
    if m.get("evidence_cutoff"):
        parts.append(f"evidence up to {m['evidence_cutoff']}")
    return "; ".join(parts) + "."
