"""G33 (merged round; W2322, P10.17 clause 1) - NCBI E-UTILITIES' (PUBMED'S) ADAPTER, READ FROM THE OWNER'S HELD COPY.

A held copy is an esummary answer in the provider's own JSON shape ({"result": {"uids": [...], "<uid>": {...}}}),
obtained by the Owner outside the platform and recorded by their command (held.py says how). Nothing here connects.
The fields mapped are a summary's uid, title, fulljournalname (or source), pubdate, epubdate, sortpubdate, authors
(each name), lang, pubtype and articleids (doi, pmc). A summary carries no abstract, so none is read. A pubtype of
"Retracted Publication" is read as a retraction of that work; no other notice is read from a summary. THE PROVIDER'S
DOCUMENTATION WAS NOT READ IN THIS ROUND (no outbound access): the shapes are as known when the round was built; tested
only on made-up fixtures (integration_tests/fixtures/scholarly_held_ncbi_esummary.json)."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from agentic_core.science.providers import MAX_PAGES, ascii_doi, day, held, plain, said, status_from, word

PROVIDER = "ncbi"
BY = "pubmed"
DECLARED = {
    "provider": BY,
    "operations": ["held_esummary_search"],
    "disciplines": "biomedicine and the life sciences (as the provider describes its coverage)",
    "query_syntax": "P10.7's compiled query read here over the held copy (held.groups), on the title only",
    "pagination": f"none: a held copy is read whole; at most rows x {MAX_PAGES} matches are returned and more is said",
    "metadata_fields": ["uid", "title", "fulljournalname", "source", "pubdate", "epubdate", "sortpubdate", "authors",
                        "lang", "pubtype", "articleids"],
    "abstract_availability": "none: a summary carries no abstract",
    "full_text_availability": "none",
    "citations_offered": "none in a summary",
    "corrections_offered": "a pubtype of Retracted Publication, read as a retraction",
    "auth": "none: nothing is sent anywhere",
    "rate_limits": "none: a held copy is read from the data root",
    "licence_notes": "the licence and terms the Owner recorded with the held copy, carried on every record",
    "availability": "held.state(\"ncbi\") at each call",
    "errors": ["unavailable", "malformed", "empty"],
    "documentation_read": "not read: no outbound access in this round (G33); the shapes are as known when it was built",
}


def items(data: bytes) -> List[Dict[str, Any]]:
    import json
    try:
        doc = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise held.Refused("it is not UTF-8 JSON") from None
    res = doc.get("result") if isinstance(doc, dict) else None
    if not isinstance(res, dict) or not isinstance(res.get("uids"), list):
        raise held.Refused("it holds no result.uids list")
    return [res[u] for u in res["uids"] if isinstance(u, str) and isinstance(res.get(u), dict)]


def text_of(s: Dict[str, Any]) -> str:
    return str(s.get("title") or "")


def _pubdate(v: Any) -> Optional[str]:
    """A summary's date ("2021 Mar 1", "2021/03/01 00:00", "2021") as YYYY[-MM[-DD]]; None when not one of those."""
    s = str(v or "").strip()
    m = re.fullmatch(r"(\d{4})/(\d{2})/(\d{2})(?: \d{2}:\d{2})?", s)
    if m:
        return day(f"{m.group(1)}-{m.group(2)}-{m.group(3)}")
    months = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct",
                                          "nov", "dec"), 1)}
    m = re.fullmatch(r"(\d{4})(?: ([A-Za-z]{3})(?: (\d{1,2}))?)?", s)
    if not m:
        return None
    out = m.group(1)
    if m.group(2) and m.group(2).lower() in months:
        out += f"-{months[m.group(2).lower()]:02d}"
        if m.group(3):
            out += f"-{int(m.group(3)):02d}"
    return day(out)


def record(s: Dict[str, Any], recorded_at: str, licence: str) -> Dict[str, Any]:
    uid = str(s.get("uid") or "")
    pmid = uid if re.fullmatch(r"[0-9]{1,9}", uid) else None
    ids = {a.get("idtype"): a.get("value") for a in s.get("articleids") or [] if isinstance(a, dict)}
    pmc = ids.get("pmc") if isinstance(ids.get("pmc"), str) and re.fullmatch(r"PMC[0-9]{1,9}", ids["pmc"]) else None
    dates = {}
    for field, kind in (("pubdate", "published_print"), ("epubdate", "published_online")):
        d = _pubdate(s.get(field))
        if d:
            dates[kind] = said(d, BY)
    types = [str(t) for t in s.get("pubtype") or [] if isinstance(t, str)]
    notices = [{"kind": "retraction", "notice_id": None, "date": None, "label": "Retracted Publication",
                "said_by": BY}] if "Retracted Publication" in types else []
    source = {
        "ids": {"doi": ascii_doi(ids.get("doi")), "pmid": pmid, "pmcid": pmc,
                "provider_ids": {BY: pmid} if pmid else {}},
        "title": said(plain(s.get("title")), BY), "venue": said(plain(s.get("fulljournalname") or s.get("source")), BY),
        "type": said(word(types[0]) if types else None, BY),
        "language": said(word((s.get("lang") or [None])[0] if isinstance(s.get("lang"), list) else None, 16), BY),
        "authors": said([plain(a.get("name")) or "" for a in s.get("authors") or [] if isinstance(a, dict)], BY),
        "dates": dates,
        "rights": {"abstract_available": False, "abstract_may_be_stored": False, "full_text_may_be_stored": False,
                   "said_by": BY},
        "status": status_from(notices, BY, recorded_at, checked=True), "provider": BY,
    }
    return {"source": source, "abstract": None, "licence": said(licence, BY), "notices": notices, "relations": []}


def search(plan: Dict[str, Any], *, user: Any = None, principal: Any = None, priority: str = "interactive") -> Dict[str, Any]:
    return held.search(PROVIDER, items, text_of, record, plan)


def available() -> Dict[str, Any]:
    st = held.state(PROVIDER)
    return {"admitted": st["admitted"], "why": st["why"]}
