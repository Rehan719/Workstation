"""Capture Wallet.fixture.json from the app's own routes, on a fresh isolated store (usage: w981_capture.py TREE OUT).

The fund is made up for this capture and written to the capture's own store, as test_w861 writes its own: two
active allocations to made-up project ids. Then, through the routes:
  status, portfolio            GET /api/v1/fund/status and /api/v1/fund/portfolio
  reverse_held                 POST /api/v1/fund/allocations/{id}/reverse with a reason: held at Change Control
  portfolio_held               the portfolio after it (the request listed with its reason)
  reverse_applied              the same reversal requested again after a person approved its change
  portfolio_reversed, status_reversed   the portfolio and status after it (the row kept and marked reversed)
  refused_short, refused_unknown        the reverse route's refusals: a reason too short, an unknown allocation
No real money and no real project."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w981cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.api import capital_fund as CF      # noqa: E402

A, B = "alloc-w981-capture-a", "alloc-w981-capture-b"
WHY = "w981 a made-up allocation to a project id that is no entity, for the capture"
out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    def ok(r, code=200):
        assert r.status_code == code, (r.request.method, r.request.url, r.status_code, r.text[:300])
        return r.json()

    CF._save_fund({
        "total_capital": 10000.0, "currency": "WST", "allocated": 1005.0, "available": 8995.0,
        "created_at": "2026-06-01T00:00:00Z",
        "allocations": [
            {"allocation_id": A, "project_id": "w981-not-an-entity", "project_name": "W981 capture test",
             "amount": 5.0, "purpose": "test", "domain": "w981dom", "realm": "w981realm", "status": "active",
             "allocated_at": "2026-06-29T10:00:00Z"},
            {"allocation_id": B, "project_id": "w981-kept", "project_name": "W981 capture kept", "amount": 1000.0,
             "purpose": "kept", "domain": "w981keep", "realm": "w981realm", "status": "active",
             "allocated_at": "2026-06-29T10:00:00Z"}]})
    out["status"] = ok(c.get("/api/v1/fund/status"))
    out["portfolio"] = ok(c.get("/api/v1/fund/portfolio"))
    out["reverse_held"] = ok(c.post(f"/api/v1/fund/allocations/{A}/reverse", json={"reason": WHY}))
    out["portfolio_held"] = ok(c.get("/api/v1/fund/portfolio"))
    cca = out["reverse_held"]["cca_id"]
    ok(c.post(f"/api/v1/cca/{cca}/review", json={"override_decision": "approved", "admin_decision_for_critical": True,
                                                 "reviewer_notes": "w981 capture"}))
    out["reverse_applied"] = ok(c.post(f"/api/v1/fund/allocations/{A}/reverse", json={"reason": WHY}))
    out["portfolio_reversed"] = ok(c.get("/api/v1/fund/portfolio"))
    out["status_reversed"] = ok(c.get("/api/v1/fund/status"))
    r = c.post(f"/api/v1/fund/allocations/{B}/reverse", json={"reason": "too short"})
    out["refused_short"] = {"status": r.status_code, "body": ok(r, 422)}
    r = c.post("/api/v1/fund/allocations/alloc-w981-no-such/reverse", json={"reason": WHY})
    out["refused_unknown"] = {"status": r.status_code, "body": ok(r, 404)}

assert out["reverse_held"]["status"] == "held" and out["reverse_applied"]["status"] == "reversed", (
    out["reverse_held"].get("status"), out["reverse_applied"].get("status"))
assert any(x["cca_id"] == cca for x in out["portfolio_held"]["reversal_requests"]), out["portfolio_held"]
assert next(a for a in out["portfolio_reversed"]["allocations"] if a["allocation_id"] == A)["status"] == "reversed"
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured the fund ({out['status']['available']} available), the reversal held and applied ({cca}), and two "
      f"refusals; {os.path.getsize(OUT)} bytes")
