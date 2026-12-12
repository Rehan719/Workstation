"""G33 (merged round; W2322, P10.17 clause 1) - CLINICALTRIALS.GOV'S ADAPTER, READ FROM THE OWNER'S HELD COPY ONLY.

A held copy is a studies list in the registry's own JSON shape ({"studies": [{"protocolSection": {...}}]}), obtained
by the Owner outside the platform and recorded by their command (held.py says how). Nothing here connects. The fields
mapped are identificationModule (nctId, briefTitle, officialTitle), statusModule (overallStatus, startDateStruct.date,
lastUpdatePostDateStruct.date), descriptionModule.briefSummary and sponsorCollaboratorsModule.leadSponsor.name. A
registration is a record of a planned or running study, never a finding: its type says "trial registration", and its
overall status (recruiting, completed, terminated, withdrawn...) is the registry's word, kept as REGISTRATION, which the
Observatory compares between runs (a status change). THE REGISTRY'S DOCUMENTATION WAS NOT READ IN THIS ROUND (no
outbound access); tested only on made-up fixtures (integration_tests/fixtures/scholarly_held_ctgov_studies.json)."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from agentic_core.science.providers import MAX_PAGES, day, digest, held, plain, said, status_from, word

PROVIDER = "ctgov"
BY = "clinicaltrials.gov"
_NCT = re.compile(r"NCT[0-9]{8}\Z")
DECLARED = {
    "provider": BY,
    "operations": ["held_studies_search"],
    "disciplines": "registered clinical studies (as the registry describes its coverage)",
    "query_syntax": "P10.7's compiled query read here over the held copy (held.groups), on the titles and summary",
    "pagination": f"none: a held copy is read whole; at most rows x {MAX_PAGES} matches are returned and more is said",
    "metadata_fields": ["nctId", "briefTitle", "officialTitle", "overallStatus", "startDateStruct",
                        "lastUpdatePostDateStruct", "briefSummary", "leadSponsor"],
    "abstract_availability": "the brief summary, as text",
    "full_text_availability": "none",
    "citations_offered": "none",
    "corrections_offered": "none: a registration's overall status is the registry's word, compared between runs",
    "auth": "none: nothing is sent anywhere",
    "rate_limits": "none: a held copy is read from the data root",
    "licence_notes": "the licence and terms the Owner recorded with the held copy, carried on every record",
    "availability": "held.state(\"ctgov\") at each call",
    "errors": ["unavailable", "malformed", "empty"],
    "documentation_read": "not read: no outbound access in this round (G33); the shapes are as known when it was built",
}


def _m(study: Dict[str, Any], name: str) -> Dict[str, Any]:
    p = study.get("protocolSection") if isinstance(study.get("protocolSection"), dict) else {}
    m = p.get(name)
    return m if isinstance(m, dict) else {}


def items(data: bytes) -> List[Dict[str, Any]]:
    return held.json_items(data, "studies")


def text_of(study: Dict[str, Any]) -> str:
    i, d = _m(study, "identificationModule"), _m(study, "descriptionModule")
    return " ".join(str(x) for x in (i.get("briefTitle"), i.get("officialTitle"), d.get("briefSummary")) if x)


def nct(study: Dict[str, Any]) -> Optional[str]:
    v = str(_m(study, "identificationModule").get("nctId") or "").strip()
    return v if _NCT.match(v) else None


def registration(study: Dict[str, Any]) -> Optional[str]:
    """The registry's overall status of the study, one plain word (or None)."""
    return word(_m(study, "statusModule").get("overallStatus"), 40)


def record(study: Dict[str, Any], recorded_at: str, licence: str) -> Dict[str, Any]:
    i, s, d = _m(study, "identificationModule"), _m(study, "statusModule"), _m(study, "descriptionModule")
    n = nct(study)
    dates = {}
    for field, kind in (("startDateStruct", "posted"), ("lastUpdatePostDateStruct", "updated")):
        v = (s.get(field) or {}).get("date") if isinstance(s.get(field), dict) else None
        if day(v):
            dates[kind] = said(day(v), BY)
    summary = d.get("briefSummary") if isinstance(d.get("briefSummary"), str) else None
    sponsor = ((_m(study, "sponsorCollaboratorsModule").get("leadSponsor") or {}).get("name")
               if isinstance(_m(study, "sponsorCollaboratorsModule").get("leadSponsor"), dict) else None)
    source = {
        "ids": {"provider_ids": {PROVIDER: n} if n else {}},
        "title": said(plain(i.get("officialTitle") or i.get("briefTitle")), BY),
        "publisher": said(plain(sponsor), BY), "type": said("trial registration", BY), "dates": dates,
        "rights": {"abstract_available": summary is not None,
                   "abstract_may_be_stored": held.may_keep(PROVIDER, "abstract"), "full_text_may_be_stored": False,
                   "said_by": BY},
        "status": status_from([], BY, recorded_at, checked=False), "provider": BY,
    }
    return {"source": source,
            "abstract": ({"value": plain(summary), "said_by": BY, "raw_sha256": digest(summary)} if plain(summary)
                         else None),
            "licence": said(licence, BY), "notices": [], "relations": [],
            "registration": said(registration(study), BY)}


def search(plan: Dict[str, Any], *, user: Any = None, principal: Any = None, priority: str = "interactive") -> Dict[str, Any]:
    return held.search(PROVIDER, items, text_of, record, plan)


def available() -> Dict[str, Any]:
    st = held.state(PROVIDER)
    return {"admitted": st["admitted"], "why": st["why"]}
