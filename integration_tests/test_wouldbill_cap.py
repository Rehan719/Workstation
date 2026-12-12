"""The would-bill cap: GET /api/v1/pricing/would-bill listed only the first 500 living entities and its billable
total left the rest out, without saying so. Held here: with more than 500 entities on the roster the billable count
and the would-bill total count every one of them; the page listed is capped and says plainly that it is truncated,
how many entities there are in all, and the next page's offset and path; the next page lists the rest. The roster is
this test's own (living_vsbs._STORE at tmp_path); nothing is charged and no flag is changed."""
from __future__ import annotations

import json
import pathlib
import sys

from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

N_BILLABLE = 523        # more than one page of 500
N_V1 = 7                # under terms with no operating fee: listed, never billed


def _client(monkeypatch, tmp_path):
    from agentic_core.api import pricing as _p
    from agentic_core.auth.core import require_admin
    from agentic_core.economy import living_vsbs as _lv
    from agentic_core.economy import price_catalogue as _pc
    store = tmp_path / "living_vsbs.json"
    monkeypatch.setattr(_lv, "_STORE", store)
    v2 = _pc.born_under()                                     # the version open to a new entity today
    v1_id = _pc.load()["unrecorded_reads_as"]
    roster = {}
    for i in range(N_BILLABLE + N_V1):
        vid = f"vsb-wbcap{i:05d}"
        rec = {"vsb_id": vid, "name": f"Would-bill cap {i}", "entity_type": "ltd",
               "registered_at": "2024-01-15T09:00:00Z", "lifecycle_history": []}
        if i < N_BILLABLE:
            rec["born_under"] = dict(v2)
        roster[vid] = rec                                     # no born_under: read as the unrecorded version
    store.write_text(json.dumps(roster), encoding="utf-8", newline="\n")
    app = FastAPI()
    app.include_router(_p.pricing_router)
    app.dependency_overrides[require_admin] = lambda: {"id": "wbcap-admin", "role": "admin"}
    return TestClient(app), v2["version"], v1_id


def test_would_bill_counts_every_entity_and_says_the_list_is_truncated(monkeypatch, tmp_path):
    client, v2, v1 = _client(monkeypatch, tmp_path)
    assert v2 != v1, "today's open version is the unrecorded one: the seed would bill nothing"
    total = N_BILLABLE + N_V1
    r = client.get("/api/v1/pricing/would-bill")
    assert r.status_code == 200, r.text[:400]
    w = r.json()
    #  the total counts every entity, the ones past the page included
    assert w["billable_count"] == N_BILLABLE, (w["billable_count"], [e["why"] for e in w["entities"][:3]])
    assert w["would_bill_total_pence"] == N_BILLABLE * w["price_pence"]
    assert str(N_BILLABLE) in w["arithmetic"]
    #  the truncation is stated
    assert len(w["entities"]) == 500 and w["entities_listed"] == 500
    assert w["entities_total"] == total and w["truncated"] is True
    assert (w["offset"], w["limit"], w["next_offset"]) == (0, 500, 500)
    assert len(w["roster_digest"]) == 32
    assert w["next_page"] == f"/api/v1/pricing/would-bill?offset=500&limit=500&roster_digest={w['roster_digest']}"
    assert "PARTIAL LIST" in w["page_says"] and str(total) in w["page_says"], w["page_says"]
    #  the existing fields are kept, and nothing is charged
    assert w["label"] == "HYPOTHETICAL" and w["charged_now"] is False and w["this_answer_charges"] is False
    #  the next page lists the rest, and the totals do not change with the page
    n = client.get(w["next_page"]).json()
    assert len(n["entities"]) == total - 500 and n["next_offset"] is None and n["next_page"] is None
    assert n["truncated"] is True and n["entities_total"] == total
    assert (n["billable_count"], n["would_bill_total_pence"]) == (w["billable_count"], w["would_bill_total_pence"])
    seen = [e["vsb_id"] for e in w["entities"] + n["entities"]]
    assert len(set(seen)) == total
    assert sum(1 for e in w["entities"] + n["entities"] if e["billable"]) == N_BILLABLE
    #  a page wider than the cap is refused, never silently cut
    assert client.get("/api/v1/pricing/would-bill?limit=501").status_code == 422


def test_would_bill_under_the_cap_says_every_entity_is_listed(monkeypatch, tmp_path):
    client, _v2, _v1 = _client(monkeypatch, tmp_path)
    w = client.get("/api/v1/pricing/would-bill?limit=500&offset=0").json()
    small = client.get("/api/v1/pricing/would-bill?offset=0&limit=10").json()
    assert small["truncated"] is True and small["next_offset"] == 10 and len(small["entities"]) == 10
    assert small["billable_count"] == w["billable_count"] == N_BILLABLE


def test_would_bill_refuses_a_page_of_a_roster_that_changed(monkeypatch, tmp_path):
    """Review 2: a page asked of a roster that changed since the page before it (an entity gone, so every later
    offset shifts by one) is refused, never answered with an entity skipped and totals from another roster."""
    from agentic_core.economy import living_vsbs as _lv
    client, _v2, _v1 = _client(monkeypatch, tmp_path)
    w = client.get("/api/v1/pricing/would-bill").json()
    assert client.get(w["next_page"]).status_code == 200            # unchanged roster: the next page is answered
    roster = json.loads(_lv._STORE.read_text(encoding="utf-8"))
    roster.pop(w["entities"][0]["vsb_id"])                           # an entity on page 1 leaves the roster
    _lv._STORE.write_text(json.dumps(roster), encoding="utf-8", newline="\n")
    r = client.get(w["next_page"])
    assert r.status_code == 409 and "offset 0" in r.json()["detail"], r.text[:300]
    again = client.get("/api/v1/pricing/would-bill").json()
    assert again["roster_digest"] != w["roster_digest"] and again["entities_total"] == N_BILLABLE + N_V1 - 1
