"""THE CRM ADAPTER: TWENTY, A SEPARATE SERVICE (OS-07c, W3018; P15.18; merged round G39).

Twenty is an AGPL-3.0 CRM that keeps some of its files under a commercial Enterprise licence header. It is never
in this tree: it runs as its own process on the Owner's machine and this module reaches it only through the
separate-service kit (service.Client: recorded by default, live only on SERVICE_TWENTY, which is off, at a loopback
address). The adapter calls exactly two read endpoints (service.SERVICES["twenty"].allowed: the people and the
companies) and never a path under the Enterprise licence (.refused: single sign-on, billing, custom domains and
workflows, from memory), so nothing of the Enterprise part is used; a guard reads every call it made.

MADE-UP CONTACTS ONLY: every page passes the kit's synthetic screen (a name off the fixture name list, an address at a
domain not reserved for examples, a phone number outside the drama ranges: refused). The export is flat records, the
shape the migration's profile (agentic_core/migration/profiles/twenty.json) maps; its basis is "from memory; the export
shape is unverified" and it is not verified against the live service. Nothing here writes to the service, calls a
model, sets a switch or deletes anything."""
from __future__ import annotations

import json
from typing import Any, Dict, List

from agentic_core.adapters import service as S

SERVICE = S.SERVICES["twenty"]
PAGE = 60
PAGES_MOST = 200
#  G75 (the Owner's sitting D of 2026-12-22, Twenty v2.74.0): the release's person has no "city" field and its company
#  no "employees" field, so neither is read; a phone's country is the ISO code (for example "GB"), its calling code
#  apart
PEOPLE_FIELDS = ("id", "first_name", "last_name", "email", "phone", "phone_country", "job_title", "company_id",
                 "created_at")
COMPANY_FIELDS = ("id", "name", "domain", "city", "created_at")


def _pages(client: S.Client, path: str, key: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    cursor = None
    for _ in range(PAGES_MOST):
        q = [["limit", str(PAGE)]] + ([["starting_after", cursor]] if cursor else [])
        body = client.get(path, q) or {}
        rows = ((body.get("data") or {}).get(key)) or []
        if not isinstance(rows, list):
            raise S.Refused("the service's page is not a list of records", 502)
        out.extend(r for r in rows if isinstance(r, dict))
        info = body.get("pageInfo") or {}
        if not info.get("hasNextPage"):
            return out
        cursor = info.get("endCursor")
        if not isinstance(cursor, str) or not cursor:
            raise S.Refused("the service said there is a next page and gave no cursor", 502)
    raise S.Refused(f"more than {PAGES_MOST} pages: the adapter stops rather than read without end", 502)


def _person(p: Dict[str, Any]) -> Dict[str, Any]:
    name, emails, phones = p.get("name") or {}, p.get("emails") or {}, p.get("phones") or {}
    return {"id": p.get("id"), "first_name": name.get("firstName"), "last_name": name.get("lastName"),
            "email": emails.get("primaryEmail"), "phone": phones.get("primaryPhoneNumber"),
            "phone_country": phones.get("primaryPhoneCountryCode"), "job_title": p.get("jobTitle"),
            "company_id": p.get("companyId"), "created_at": p.get("createdAt")}


def _company(c: Dict[str, Any]) -> Dict[str, Any]:
    dom, addr = c.get("domainName") or {}, c.get("address") or {}
    return {"id": c.get("id"), "name": c.get("name"), "domain": dom.get("primaryLinkUrl"),
            "city": addr.get("addressCity"), "created_at": c.get("createdAt")}


def export(client: S.Client) -> Dict[str, List[Dict[str, Any]]]:
    """The CRM's people and companies as flat records (in the service's own order). Read only."""
    if client.svc.name != SERVICE.name:
        raise S.Refused("this adapter reads the CRM only")
    return {"people": [_person(p) for p in _pages(client, "/rest/people", "people")],
            "companies": [_company(c) for c in _pages(client, "/rest/companies", "companies")]}


def files(exported: Dict[str, List[Dict[str, Any]]]) -> Dict[str, bytes]:
    """The export as the files a migration lands (JSON arrays, keys sorted, LF): what the profile's exports name."""
    return {f"{k}.json": (json.dumps(v, indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
            for k, v in sorted(exported.items())}
