"""W2305 (merged round SC03, P10.6 clauses 2 and 4) - CROSSREF'S ADAPTER: a works search, one work by its DOI, and the
retraction, correction and concern notices Crossref attaches to a work, each mapped field saying "crossref".

Sent only through agentic_core/science/egress.py (the operating row retrieval_crossref of docs/SCHOLARLY_PROVIDERS.json).
The response shapes mapped here are the works API's message and item fields (DOI, title, container-title, publisher,
type, language, author, published-print, published-online, posted, indexed, deposited, abstract, license, relation,
update-to, updated-by). The documentation was not read when this was built (2026-12-06); the Owner's laptop session read
it whole on 2026-12-26 and found every field named here documented (docs/SOURCES.json). Tested only on made-up fixtures in
those shapes (integration_tests/fixtures/scholarly_crossref_*.json), never the network."""
from __future__ import annotations

import re
import time
from typing import Any, Dict, List, Optional

from agentic_core.science import egress
from agentic_core.science.providers import (MAX_PAGES, ascii_doi, availability, day, digest, link, not_searched, plain,
                                            said, searched, status_from, stopped, word)

PROVIDER = "retrieval_crossref"
BY = "crossref"
#  the update and relation types Crossref names, as this adapter reads them (any other is "other", kept as given)
NOTICE_TYPES = {"retraction": "retraction", "withdrawal": "retraction", "removal": "retraction",
                "correction": "correction", "erratum": "correction", "corrigendum": "correction",
                "addendum": "correction", "expression_of_concern": "expression_of_concern",
                "expression-of-concern": "expression_of_concern"}
DECLARED = {
    "provider": BY,
    "operations": ["works_search", "work_by_doi"],
    "disciplines": "every discipline its members register works in (as the provider describes its coverage)",
    "query_syntax": "free text in query; this platform sends no field filters",
    "pagination": f"a cursor (\"*\" first, then next-cursor); at most {MAX_PAGES} pages per search",
    "metadata_fields": ["DOI", "title", "container-title", "publisher", "type", "language", "author",
                        "published-print", "published-online", "posted", "indexed", "deposited", "license",
                        "relation", "update-to", "updated-by"],
    "abstract_availability": "where the publisher deposited one; dropped here before it is shown or kept, as the terms "
                             "row does not permit it (G152, FU-3013)",
    "full_text_availability": "none through this adapter",
    "citations_offered": "a reference count only; not read",
    "corrections_offered": "updated-by on the work: retraction, correction, expression of concern",
    "auth": "none (the public pool; no contact address is sent: the Owner's question 4)",
    "rate_limits": "the operating row's platform figures; the published figures are not read",
    "licence_notes": "the license field names a licence's address per content version; kept as the licence address",
    "availability": "egress.admitted(\"retrieval_crossref\") at each call",
    "errors": ["unavailable", "refused", "rate_limited", "malformed", "empty"],
    "documentation_read": "2026-12-26, whole, by the Owner's laptop session (docs/SOURCES.json, crossref-rest-api-terms: "
                          "words, field_names)",
}


def _date(v: Any) -> Optional[str]:
    if not isinstance(v, dict):
        return None
    if isinstance(v.get("date-time"), str) and len(v["date-time"]) >= 10:
        return day(v["date-time"][:19] + ("Z" if len(v["date-time"]) >= 19 else ""))   # review 2: its shape checked
    parts = (v.get("date-parts") or [[None]])[0] or [None]
    if not parts or not isinstance(parts[0], int):
        return None
    out = f"{parts[0]:04d}"
    for p in parts[1:3]:
        if not isinstance(p, int):
            break
        out += f"-{p:02d}"
    return out


def _first(v: Any) -> Optional[str]:
    if isinstance(v, list):
        v = next((x for x in v if isinstance(x, str) and x.strip()), None)
    return v.strip() if isinstance(v, str) and v.strip() else None


def notices_of(work: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The notices Crossref attaches to a work (updated-by): {kind, notice_doi, date, label, said_by}."""
    out = []
    for u in work.get("updated-by") or []:
        if not isinstance(u, dict):
            continue
        t = str(u.get("type") or "").strip().lower()
        out.append({"kind": NOTICE_TYPES.get(t, "other"), "notice_doi": ascii_doi(u.get("DOI")),
                    "date": _date(u.get("updated")), "label": plain(u.get("label")) or t or None, "said_by": BY})
    return out


def record(work: Dict[str, Any], checked_at: Optional[str] = None) -> Dict[str, Any]:
    """One work as a RECORD (see the package's words); every field said by crossref."""
    at = checked_at or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    doi = ascii_doi(work.get("DOI"))
    authors = []
    for a in work.get("author") or []:
        if isinstance(a, dict):
            n = a.get("name") or " ".join(x for x in (a.get("given"), a.get("family")) if isinstance(x, str))
            authors.append(plain(n) or "")
    dates = {}
    for field, kind in (("published-print", "published_print"), ("published-online", "published_online"),
                        ("posted", "posted"), ("indexed", "indexed"), ("deposited", "updated")):
        d = _date(work.get(field))
        if d:
            dates[kind] = said(d, BY)
    lic = [x for x in work.get("license") or [] if isinstance(x, dict) and link(x.get("URL"))]   # review 2: http(s) only
    lic.sort(key=lambda x: x.get("content-version") != "vor")
    row = egress.operating_rows().get(PROVIDER) or {}
    has_ab = work.get("abstract") not in (None, "")
    ab_raw = work.get("abstract") if isinstance(work.get("abstract"), str) else None
    if ab_raw is not None and not egress.permits(PROVIDER, egress.PERMIT_ABSTRACT):
        ab_raw = None                               # G152 (FU-3013): dropped, as egress.request drops it
    notices = notices_of(work)
    relations = [{"kind": k.replace("-", "_"), "doi": ascii_doi(r.get("id")), "said_by": BY}
                 for k, rs in (work.get("relation") or {}).items()
                 if isinstance(rs, list) and re.fullmatch(r"[a-z][a-z0-9-]{0,40}", str(k))
                 for r in rs if isinstance(r, dict) and r.get("id-type") == "doi"]
    source = {
        "ids": {"doi": doi, "provider_ids": {BY: doi} if doi else {}},
        "title": said(plain(_first(work.get("title"))), BY), "venue": said(plain(_first(work.get("container-title"))), BY),
        "publisher": said(plain(work.get("publisher")), BY), "type": said(word(work.get("type")), BY),
        "language": said(word(work.get("language"), 16), BY), "authors": said(authors, BY), "dates": dates,
        "rights": {"abstract_available": has_ab, "licence_url": link(lic[0]["URL"]) if lic else None,
                   #  review 2: the operating row AND the terms row (egress.may_keep), never the operating row alone
                   "abstract_may_be_stored": row.get("abstract_may_be_stored") is True and egress.may_keep(PROVIDER,
                                                                                                           "abstract"),
                   "full_text_may_be_stored": False, "said_by": BY},
        "status": status_from(notices, BY, at, checked=True), "provider": BY,
    }
    return {"source": source,
            "abstract": ({"value": plain(ab_raw), "said_by": BY, "raw_sha256": digest(ab_raw)} if plain(ab_raw) else None),
            "licence": said(link(lic[0]["URL"]), BY) if lic else None, "notices": notices, "relations": relations}


def search(plan: Dict[str, Any], *, user: Any = None, principal: Any = None, priority: str = "interactive") -> Dict[str, Any]:
    """plan: {query, rows (1-50), data_class}. Reads pages by cursor until none is offered, a cursor repeats, or
    MAX_PAGES."""
    records: List[Dict[str, Any]] = []
    cursor, seen, total, more = "*", set(), None, False
    for page in range(MAX_PAGES):
        ans = egress.request(PROVIDER, "works_search", {"query": plan.get("query"), "rows": plan.get("rows", 20),
                                                        "cursor": cursor}, priority, user=user, principal=principal,
                             data_class=plan.get("data_class"))
        if not ans["ok"]:
            return not_searched(ans) if page == 0 else stopped(records, total, page, ans["said"])
        msg = (ans.get("json") or {}).get("message")
        if not isinstance(msg, dict) or not isinstance(msg.get("items"), list):
            return not_searched({"kind": "malformed", "said": egress.NOT_JSON})
        total = msg.get("total-results")
        records += [record(w) for w in msg["items"] if isinstance(w, dict)]
        seen.add(cursor)
        nxt = msg.get("next-cursor")
        if not msg["items"] or not isinstance(nxt, str) or nxt in seen:
            more = False
            break
        cursor, more = nxt, True
    return searched(records, total, page + 1, more and len(records) < (total or 0))


def by_doi(doi: str, *, user: Any = None, principal: Any = None, priority: str = "interactive",
           data_class: Optional[str] = None) -> Dict[str, Any]:
    ans = egress.request(PROVIDER, "work_by_doi", {"doi": doi}, priority, user=user, principal=principal,
                         data_class=data_class)
    if not ans["ok"]:
        return not_searched(ans) if ans["kind"] != "empty" else {"state": "searched", "said": "searched; nothing matched",
                                                                "records": []}
    msg = (ans.get("json") or {}).get("message")
    if not isinstance(msg, dict):
        return not_searched({"kind": "malformed", "said": egress.NOT_JSON})
    return {**searched([record(msg)], 1, 1, False), "raw": ans.get("raw")}


def notices(doi: str, **kw: Any) -> Dict[str, Any]:
    """The notices Crossref gives for one work, read from the work's own record (updated-by)."""
    got = by_doi(doi, **kw)
    if got["state"] != "searched" or not got["records"]:
        return {**got, "notices": []}
    return {"state": "searched", "said": got["said"], "notices": got["records"][0]["notices"]}


def available() -> Dict[str, Any]:
    return availability(PROVIDER)
