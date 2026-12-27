"""W2305 (merged round SC03, P10.6 clauses 3 and 4) - EUROPE PMC'S ADAPTER: a search (resultType core) with abstracts,
open-access and licence flags, the PMID, PMCID and DOI, the corrections Europe PMC lists, and full text only where it
is allowed three times over: the operating row's full_text is oa_licensed_only, the record's licence is one of
TEXT_MINING_LICENCES, and the request asks (full_text=True); else "not fetched: <why>".

Sent only through agentic_core/science/egress.py (the operating row retrieval_europe_pmc). The response shapes mapped
here (hitCount, nextCursorMark, resultList.result[]: id, source, pmid, pmcid, doi, title, authorString, authorList,
journalInfo, pubYear, firstPublicationDate, firstIndexDate, dateOfRevision, abstractText, language, pubTypeList,
isOpenAccess, inEPMC, license, commentCorrectionList) were not read when this was built (2026-12-06); the Owner's laptop
session read the documentation whole on 2026-12-26 and found every one documented. ITS METADATA IS SHOWN WITH CREDIT AND
NOT KEPT (G152, FU-3013: providers.keep refuses it; the terms row's permits_keeping is empty). Tested only on made-up
fixtures (integration_tests/fixtures/scholarly_europepmc_*.json and .xml), never the network."""
from __future__ import annotations

import re
import time
from typing import Any, Dict, List, Optional

from agentic_core.science import egress
from agentic_core.science.providers import (MAX_PAGES, ascii_doi, availability, day, digest, not_searched, plain,
                                            said, searched, status_from, stopped, word)

PROVIDER = "retrieval_europe_pmc"
BY = "europepmc"
#  the licences, as Europe PMC writes them, under which this platform fetches an open-access item's full text (each
#  permits copying and text mining for any purpose with attribution): a declared list, read lower-cased
TEXT_MINING_LICENCES = ("cc0", "cc by", "cc-by", "cc by-sa", "cc-by-sa")
CORRECTION_TYPES = {"retraction in": "retraction", "expression of concern in": "expression_of_concern",
                    "erratum in": "correction", "correction in": "correction", "corrected and republished in": "correction"}
DECLARED = {
    "provider": BY,
    "operations": ["search", "full_text"],
    "disciplines": "life sciences and biomedicine (as the provider describes its coverage)",
    "query_syntax": "Europe PMC's query text; this platform sends the person's words as free text",
    "pagination": f"cursorMark (\"*\" first, then nextCursorMark); at most {MAX_PAGES} pages per search",
    "metadata_fields": ["id", "source", "pmid", "pmcid", "doi", "title", "authorList", "journalInfo",
                        "firstPublicationDate", "firstIndexDate", "dateOfRevision", "abstractText", "language",
                        "pubTypeList", "isOpenAccess", "inEPMC", "license", "commentCorrectionList"],
    "abstract_availability": "abstractText where the record has one; dropped here before it is shown or kept, as the "
                             "terms row does not permit it (G152, FU-3013)",
    "full_text_availability": "open-access items in Europe PMC, XML, under TEXT_MINING_LICENCES, on the request's flag, "
                              "and only once the terms row permits it (it does not: G152)",
    "citations_offered": "a cited-by count; not read",
    "corrections_offered": "commentCorrectionList (retraction, erratum, expression of concern) and the retracted "
                           "publication type",
    "auth": "none",
    "rate_limits": "the operating row's platform figures; the published figures are not read",
    "licence_notes": "license names the item's licence in Europe PMC's words; abstracts carry their publisher's "
                     "copyright, so an abstract (or a full text) is kept only where the operating row and the read terms "
                     "row both say so (egress.may_keep; neither does as shipped): otherwise a digest and a length",
    "availability": "egress.admitted(\"retrieval_europe_pmc\") at each call",
    "errors": ["unavailable", "refused", "rate_limited", "malformed", "empty"],
    "documentation_read": "2026-12-26, whole, by the Owner's laptop session (docs/SOURCES.json, "
                          "europe-pmc-web-services-terms: words, field_names)",
}


def _day(v: Any) -> Optional[str]:
    return day(v) if isinstance(v, str) and len(v) in (4, 7, 10) else None      # review 2: the whole shape checked


def _ref(source: Any, rid: Any) -> Optional[str]:
    """Europe PMC's "SOURCE:id" (MED:123, PMC:PMC9, PPR:PPR1), or None for any other shape (review 2: an id a page may
    show is never markup)."""
    s = f"{source}:{rid}"
    return s if re.fullmatch(r"[A-Z]{2,8}:[A-Za-z0-9._-]{1,40}", s) else None


def notices_of(r: Dict[str, Any]) -> List[Dict[str, Any]]:
    out = []
    for c in ((r.get("commentCorrectionList") or {}).get("commentCorrection") or []):
        if not isinstance(c, dict):
            continue
        t = str(c.get("type") or "").strip().lower()
        if t not in CORRECTION_TYPES and not t.endswith(" in"):
            continue                                # "... of" / "... for" points from a notice to its work
        out.append({"kind": CORRECTION_TYPES.get(t, "other"),
                    "notice_id": _ref(c.get("source") or "MED", c.get("id")) if c.get("id") else None,
                    "date": None, "label": plain(c.get("type")), "said_by": BY})
    types = [str(t).lower() for t in ((r.get("pubTypeList") or {}).get("pubType") or [])]
    if "retracted publication" in types and not any(n["kind"] == "retraction" for n in out):
        out.append({"kind": "retraction", "notice_id": None, "date": None, "label": "Retracted Publication",
                    "said_by": BY})
    return out


def record(r: Dict[str, Any], checked_at: Optional[str] = None) -> Dict[str, Any]:
    at = checked_at or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    row = egress.operating_rows().get(PROVIDER) or {}
    doi = ascii_doi(r.get("doi"))
    pmid = str(r["pmid"]) if str(r.get("pmid") or "").isdigit() else None
    pmcid = str(r["pmcid"]).upper() if str(r.get("pmcid") or "").upper().startswith("PMC") and \
        str(r["pmcid"])[3:].isdigit() else None
    pid = _ref(r.get("source"), r.get("id")) if r.get("source") and r.get("id") else None
    authors = [plain(a.get("fullName")) or "" for a in ((r.get("authorList") or {}).get("author") or [])
               if isinstance(a, dict)]
    journal = ((r.get("journalInfo") or {}).get("journal") or {}).get("title")
    dates = {}
    for field, kind in ((((r.get("journalInfo") or {}).get("printPublicationDate")), "published_print"),
                        (r.get("firstPublicationDate"), "published_online"), (r.get("firstIndexDate"), "indexed"),
                        (r.get("dateOfRevision"), "updated")):
        if _day(field):
            dates[kind] = said(field, BY)
    oa = r.get("isOpenAccess") == "Y"
    lic = word(r.get("license"), 80)
    tdm = bool(lic and lic.lower() in TEXT_MINING_LICENCES)
    has_ab = r.get("abstractText") not in (None, "")
    ab_raw = r.get("abstractText") if isinstance(r.get("abstractText"), str) else None
    if ab_raw is not None and not egress.permits(PROVIDER, egress.PERMIT_ABSTRACT):
        ab_raw = None                               # G152 (FU-3013): dropped, as egress.request drops it
    notices = notices_of(r)
    types = (r.get("pubTypeList") or {}).get("pubType") or []
    source = {
        "ids": {"doi": doi, "pmid": pmid, "pmcid": pmcid, "provider_ids": {BY: pid} if pid else {}},
        "title": said(plain(r.get("title")), BY), "venue": said(plain(journal), BY),
        "type": said(word(types[0]) if types and isinstance(types[0], str) else None, BY),
        "language": said(word(r.get("language"), 16), BY), "authors": said(authors, BY), "dates": dates,
        "rights": {"abstract_available": has_ab, "oa_status": "open access" if oa else "not open access",
                   "full_text_available": bool(oa and r.get("inEPMC") == "Y" and pmcid),
                   #  review 2: the operating row AND the terms row (egress.may_keep), with the licence for full text
                   "abstract_may_be_stored": row.get("abstract_may_be_stored") is True and egress.may_keep(PROVIDER,
                                                                                                           "abstract"),
                   "full_text_may_be_stored": bool(row.get("full_text") == "oa_licensed_only" and oa and tdm
                                                   and egress.may_keep(PROVIDER, "full_text")),
                   "said_by": BY},
        "status": status_from(notices, BY, at, checked=True), "provider": BY,
    }
    return {"source": source,
            "abstract": ({"value": plain(ab_raw), "said_by": BY, "raw_sha256": digest(ab_raw)} if plain(ab_raw) else None),
            "licence": said(lic, BY), "notices": notices, "relations": []}


def search(plan: Dict[str, Any], *, user: Any = None, principal: Any = None, priority: str = "interactive") -> Dict[str, Any]:
    records: List[Dict[str, Any]] = []
    cursor, seen, total, more, page = "*", set(), None, False, 0
    for page in range(MAX_PAGES):
        ans = egress.request(PROVIDER, "search", {"query": plan.get("query"), "pageSize": plan.get("rows", 20),
                                                  "cursorMark": cursor}, priority, user=user, principal=principal,
                             data_class=plan.get("data_class"))
        if not ans["ok"]:
            return not_searched(ans) if page == 0 else stopped(records, total, page, ans["said"])
        doc = ans.get("json") or {}
        res = (doc.get("resultList") or {}).get("result") if isinstance(doc, dict) else None
        if not isinstance(res, list):
            return not_searched({"kind": "malformed", "said": egress.NOT_JSON})
        total = doc.get("hitCount")
        records += [record(r) for r in res if isinstance(r, dict)]
        seen.add(cursor)
        nxt = doc.get("nextCursorMark")
        if not res or not isinstance(nxt, str) or nxt in seen:
            more = False
            break
        cursor, more = nxt, True
    return searched(records, total, page + 1, more and len(records) < (total or 0))


def full_text(rec: Dict[str, Any], *, fetch: bool = False, user: Any = None, principal: Any = None,
              priority: str = "interactive", data_class: Optional[str] = None) -> Dict[str, Any]:
    """An open-access record's full text, as plain text, or {"state": "not_fetched", "said": "not fetched: <why>"}."""
    def no(why: str) -> Dict[str, Any]:
        return {"state": "not_fetched", "said": f"not fetched: {why}"}
    row = egress.operating_rows().get(PROVIDER) or {}
    src = rec.get("source") or {}
    lic = str((rec.get("licence") or {}).get("value") or "").lower()
    if row.get("full_text") != "oa_licensed_only":
        return no("this provider's row does not allow full text")
    if (src.get("rights") or {}).get("oa_status") != "open access" or not (src.get("ids") or {}).get("pmcid"):
        return no("the item is not open access in Europe PMC")
    if lic not in TEXT_MINING_LICENCES:
        return no(f"its licence ({lic or 'none said'}) is not one that permits text mining here")
    if fetch is not True:
        return no("the request did not ask for full text")
    ans = egress.request(PROVIDER, "full_text", {"pmcid": src["ids"]["pmcid"]}, priority, user=user,
                         principal=principal, full_text=True, data_class=data_class)
    if not ans["ok"]:
        return no(ans["said"])
    return {"state": "fetched", "text": plain(ans.get("text"), limit=2_000_000), "said_by": BY,
            "licence": lic, "raw_sha256": digest(ans.get("text"))}


def available() -> Dict[str, Any]:
    return availability(PROVIDER)
