"""G33 (merged round; W2322, P10.17 clause 1) - OPENALEX'S ADAPTER, READ FROM THE OWNER'S HELD COPY ONLY.

A held copy is a works list in OpenAlex's own response shape ({"results": [work, ...]}), obtained by the Owner outside
the platform and recorded by their command (agentic_core/science/providers/held.py says how). Nothing here connects:
there is no address, host or request in this module. The fields mapped are a work's id, doi, display_name (or title),
publication_date and publication_year, type, language, primary_location (its source's display_name, its licence),
authorships (each author's display_name), abstract_inverted_index (rebuilt to text in word order), is_retracted,
open_access.oa_status, ids.pmid and referenced_works. THE PROVIDER'S DOCUMENTATION WAS NOT READ IN THIS ROUND (no
outbound access): the shapes are as known when the round was built, said in DECLARED's documentation_read; tested only
on made-up fixtures in those shapes (integration_tests/fixtures/scholarly_held_openalex_works.json).

CITATIONS (FU-2728): a work's referenced_works name other works by their OpenAlex id; citations() answers those of them
the same held copies hold (one hop, never fetched), so the deep enquiry's read stage can make its one hop."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from agentic_core.science.providers import (MAX_PAGES, ascii_doi, day, digest, held, link, plain, said, status_from,
                                            word)

PROVIDER = "openalex"
BY = "openalex"
_WID = re.compile(r"(?:^|/)(W[0-9]{1,12})\Z")
DECLARED = {
    "provider": BY,
    "operations": ["held_works_search", "held_citations"],
    "disciplines": "every discipline (as the provider describes its coverage)",
    "query_syntax": "P10.7's compiled query read here over the held copy (held.groups): words and (a OR b) groups, "
                    "whole words, case and accents folded, on the title and the abstract",
    "pagination": f"none: a held copy is read whole; at most rows x {MAX_PAGES} matches are returned and more is said",
    "metadata_fields": ["id", "doi", "display_name", "title", "publication_date", "publication_year", "type",
                        "language", "primary_location", "authorships", "abstract_inverted_index", "is_retracted",
                        "open_access", "ids", "referenced_works"],
    "abstract_availability": "where the work carries an inverted index, rebuilt to text in word order",
    "full_text_availability": "none",
    "citations_offered": "referenced_works, answered only where the held copies hold the cited work (one hop)",
    "corrections_offered": "is_retracted only (a retraction); no correction or concern is offered",
    "auth": "none: nothing is sent anywhere",
    "rate_limits": "none: a held copy is read from the data root",
    "licence_notes": "the licence the Owner recorded with the held copy, carried on every record; a work's own "
                     "primary_location licence is kept as its licence address where it is one",
    "availability": "held.state(\"openalex\") at each call: the Owner's recorded copy, its digest and its terms row",
    "errors": ["unavailable", "malformed", "empty"],
    "documentation_read": "not read: no outbound access in this round (G33); the shapes are as known when it was built",
}


def wid(value: Any) -> Optional[str]:
    m = _WID.search(str(value or ""))
    return m.group(1) if m else None


def abstract_of(work: Dict[str, Any]) -> Optional[str]:
    """The inverted index rebuilt in word order (positions checked); None when absent or not one."""
    inv = work.get("abstract_inverted_index")
    if not isinstance(inv, dict) or not inv:
        return None
    at: Dict[int, str] = {}
    for w, ps in inv.items():
        if not isinstance(w, str) or not isinstance(ps, list):
            return None
        for p in ps:
            if type(p) is not int or p < 0 or p > 20000:
                return None
            at[p] = w
    return " ".join(at[i] for i in sorted(at)) or None


def items(data: bytes) -> List[Dict[str, Any]]:
    return held.json_items(data, "results")


def text_of(work: Dict[str, Any]) -> str:
    return " ".join(str(x) for x in (work.get("display_name") or work.get("title"), abstract_of(work)) if x)


def record(work: Dict[str, Any], recorded_at: str, licence: str) -> Dict[str, Any]:
    doi = ascii_doi(work.get("doi"))
    w = wid(work.get("id"))
    pmid = re.sub(r"\D", "", str((work.get("ids") or {}).get("pmid") or "")) or None
    loc = work.get("primary_location") if isinstance(work.get("primary_location"), dict) else {}
    src = loc.get("source") if isinstance(loc.get("source"), dict) else {}
    authors = [plain((a.get("author") or {}).get("display_name")) or "" for a in work.get("authorships") or []
               if isinstance(a, dict) and isinstance(a.get("author"), dict)]
    dates = {}
    d = day(work.get("publication_date")) or (day(str(work.get("publication_year"))) if
                                               type(work.get("publication_year")) is int else None)
    if d:
        dates["published_online"] = said(d, BY)
    ab = abstract_of(work)
    notices = [{"kind": "retraction", "notice_id": None, "date": None, "label": "is_retracted", "said_by": BY}] \
        if work.get("is_retracted") is True else []
    lic = link(loc.get("license")) if isinstance(loc.get("license"), str) else None
    source = {
        "ids": {"doi": doi, "pmid": pmid, "provider_ids": {BY: w} if w else {}},
        "title": said(plain(work.get("display_name") or work.get("title")), BY), "venue": said(plain(src.get("display_name")), BY),
        "publisher": None, "type": said(word(work.get("type")), BY), "language": said(word(work.get("language"), 16), BY),
        "authors": said(authors, BY), "dates": dates,
        "rights": {"abstract_available": ab is not None, "licence_url": lic,
                   "oa_status": word((work.get("open_access") or {}).get("oa_status"), 32),
                   "abstract_may_be_stored": held.may_keep(PROVIDER, "abstract"), "full_text_may_be_stored": False,
                   "said_by": BY},
        "status": status_from(notices, BY, recorded_at, checked=True), "provider": BY,
    }
    refs = [r for r in (wid(x) for x in work.get("referenced_works") or []) if r]
    return {"source": source, "abstract": ({"value": plain(ab), "said_by": BY, "raw_sha256": digest(ab)} if ab else None),
            "licence": said(licence, BY), "notices": notices,
            "relations": [{"kind": "references", "openalex": r, "said_by": BY} for r in refs]}


def search(plan: Dict[str, Any], *, user: Any = None, principal: Any = None, priority: str = "interactive") -> Dict[str, Any]:
    return held.search(PROVIDER, items, text_of, record, plan)


def citations(provider_ids: List[str], *, user: Any = None) -> Dict[str, Any]:
    """One hop: the works the given works reference, answered only where a held copy holds them. G63 (FU-2767): with
    each relation the provider states (relations: citing work, cited work, both by the provider's own id), so the
    caller can keep who cites whom, not only the cited works."""
    want = {w for w in (wid(x) for x in provider_ids or []) if w}
    st = held.state(PROVIDER)
    if not st["admitted"]:
        return {"state": "not_searched", "said": f"not searched: {st['why']}", "records": []}
    by_id, refs, cites = {}, set(), set()
    for c in held.copies(PROVIDER):
        try:
            works = items(c["data"])
        except held.Refused:
            continue
        try:                                              # G33 review 1: an item not of the shape refuses the copy
            for w in works:
                i = wid(w.get("id"))
                if i:
                    by_id.setdefault(i, (w, c))
                if i in want:
                    mine = {r for r in (wid(x) for x in w.get("referenced_works") or []) if r}
                    refs |= mine
                    cites |= {(i, r) for r in mine}
        except held.UNSHAPED:
            return {"state": "not_searched", "records": [],
                    "said": f"not searched: the held copy {c['file']} could not be read: an item is not of the "
                            f"provider's shape"}
    out = []
    for r in sorted(refs - want):
        if r in by_id:
            w, c = by_id[r]
            try:
                out.append(record(w, c["recorded_at"], c["licence"]))
            except held.UNSHAPED:
                return {"state": "not_searched", "records": [],
                        "said": f"not searched: the held copy {c['file']} could not be read: an item is not of the "
                                f"provider's shape"}
    held_refs = {r for r in refs - want if r in by_id}
    return {"state": "searched", "said": f"{len(out)} of {len(refs - want)} referenced works held", "records": out,
            "referenced": len(refs - want),
            "relations": [{"citing": a, "cited": b} for a, b in sorted(cites) if b in held_refs]}


def available() -> Dict[str, Any]:
    st = held.state(PROVIDER)
    return {"admitted": st["admitted"], "why": st["why"]}
