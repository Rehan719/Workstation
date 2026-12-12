"""G33 (merged round; W2322, P10.17 clause 1) - ARXIV'S ADAPTER, READ FROM THE OWNER'S HELD COPY ONLY.

A held copy is an Atom feed in the provider's own shape, obtained by the Owner outside the platform and recorded by
their command (held.py says how). Nothing here connects; the feed is parsed with no document type and no entity
allowed (held.xml_root). The elements mapped are each entry's id (the arXiv identifier and its version), title,
summary, published, updated, author/name, and the provider's doi and journal_ref: a DOI on an entry is the PREPRINT'S
LINK TO ITS PUBLICATION, kept as a relation ("is_preprint_of"), never as the preprint's own DOI, so a preprint and its
published version stay two works. arXiv offers no retraction notice here: a status is "not checked". THE PROVIDER'S
DOCUMENTATION WAS NOT READ IN THIS ROUND (no outbound access); tested only on made-up fixtures
(integration_tests/fixtures/scholarly_held_arxiv_feed.xml)."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from agentic_core.science.providers import MAX_PAGES, ascii_doi, day, digest, held, plain, said, status_from

PROVIDER = "arxiv"
BY = "arxiv"
_ATOM = "{http://www.w3.org/2005/Atom}"
_AX = "{http://arxiv.org/schemas/atom}"
_AID = re.compile(r"(?:^|/abs/)((?:[0-9]{4}\.[0-9]{4,5})|(?:[a-z-]+(?:\.[A-Z]{2})?/[0-9]{7}))(v[0-9]{1,3})?\Z")
DECLARED = {
    "provider": BY,
    "operations": ["held_feed_search"],
    "disciplines": "physics, mathematics, computer science and the other fields it describes as its own",
    "query_syntax": "P10.7's compiled query read here over the held copy (held.groups), on the title and summary",
    "pagination": f"none: a held copy is read whole; at most rows x {MAX_PAGES} matches are returned and more is said",
    "metadata_fields": ["id", "title", "summary", "published", "updated", "author/name", "doi", "journal_ref"],
    "abstract_availability": "the entry's summary, as text",
    "full_text_availability": "none",
    "citations_offered": "none",
    "corrections_offered": "none: a status is not checked",
    "auth": "none: nothing is sent anywhere",
    "rate_limits": "none: a held copy is read from the data root",
    "licence_notes": "the licence the Owner recorded with the held copy, carried on every record",
    "availability": "held.state(\"arxiv\") at each call",
    "errors": ["unavailable", "malformed", "empty"],
    "documentation_read": "not read: no outbound access in this round (G33); the shapes are as known when it was built",
}


def items(data: bytes) -> List[Any]:
    root = held.xml_root(data)
    return list(root.iter(_ATOM + "entry"))


def _t(e, tag: str) -> Optional[str]:
    x = e.find(tag)
    return x.text if x is not None and isinstance(x.text, str) else None


def text_of(e) -> str:
    return " ".join(x for x in (_t(e, _ATOM + "title"), _t(e, _ATOM + "summary")) if x)


def aid(value: Any) -> Optional[str]:
    m = _AID.search(str(value or "").strip())
    return m.group(1) if m else None


def record(e, recorded_at: str, licence: str) -> Dict[str, Any]:
    a = aid(_t(e, _ATOM + "id"))
    dates = {}
    for tag, kind in (("published", "posted"), ("updated", "updated")):
        v = _t(e, _ATOM + tag)
        d = day(v[:19] + "Z") if v and len(v) >= 19 else day(v)
        if d:
            dates[kind] = said(d, BY)
    pub_doi = ascii_doi(_t(e, _AX + "doi"))
    summary = _t(e, _ATOM + "summary")
    ab = plain(summary)
    authors = [plain(_t(x, _ATOM + "name")) or "" for x in e.findall(_ATOM + "author")]
    source = {
        "ids": {"arxiv": a, "provider_ids": {BY: a} if a else {}},
        "title": said(plain(_t(e, _ATOM + "title")), BY), "authors": said(authors, BY), "dates": dates,
        "rights": {"abstract_available": ab is not None, "abstract_may_be_stored": held.may_keep(PROVIDER, "abstract"),
                   "full_text_may_be_stored": False, "said_by": BY},
        "status": status_from([], BY, recorded_at, checked=False), "provider": BY,
    }
    rel = [{"kind": "is_preprint_of", "doi": pub_doi, "said_by": BY,
            "journal_ref": plain(_t(e, _AX + "journal_ref"))}] if pub_doi else []
    return {"source": source, "abstract": ({"value": ab, "said_by": BY, "raw_sha256": digest(summary)} if ab else None),
            "licence": said(licence, BY), "notices": [], "relations": rel}


def search(plan: Dict[str, Any], *, user: Any = None, principal: Any = None, priority: str = "interactive") -> Dict[str, Any]:
    return held.search(PROVIDER, items, text_of, record, plan)


def available() -> Dict[str, Any]:
    st = held.state(PROVIDER)
    return {"admitted": st["admitted"], "why": st["why"]}
