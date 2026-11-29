"""Capture BusinessPlan.fixture.json from the app's own routes, on a fresh isolated store (usage:
w988_capture.py TREE OUT).

What the Business Plan page reads and does, and what it is answered (scope 'workstation'):
  plan_empty        GET  /api/v1/business-plan?scope=workstation          no plan recorded: no objective
  cadence           GET  /api/v1/organism/cadence?scope=workstation       the living cadence's layers
  objective         POST /api/v1/business-plan/objective                 one made-up objective, timeline Q1 2027
  review            POST /api/v1/business-plan/objective/{id}/review     +25%, in progress
  plan_one          GET  /api/v1/business-plan?scope=workstation          that objective, reviewed once
  review_refused    POST /api/v1/business-plan/objective/obj-w988none/review   an objective the plan does not hold
  set_refused       POST /api/v1/business-plan/set                        a mission that starts with the floor's
                                                                          pending marker
  plan_unreadable   GET  /api/v1/business-plan?scope=workstation          the plan file cut off mid-write
  objective_refused POST /api/v1/business-plan/objective                 the same unreadable plan
A refusal is kept as {status, body}. Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w988cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.api import business_plan as BP     # noqa: E402

PLAN = "/api/v1/business-plan?scope=workstation"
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

    def refused(r, code):
        assert r.status_code == code, (r.request.method, r.request.url, r.status_code, r.text[:300])
        return {"status": r.status_code, "body": r.json()}

    out["plan_empty"] = ok(c.get(PLAN))
    out["cadence"] = ok(c.get("/api/v1/organism/cadence?scope=workstation"))
    out["objective"] = ok(c.post("/api/v1/business-plan/objective", json={
        "scope": "workstation", "title": "W988 made-up objective: two pilot teachers use the planner weekly",
        "kpi": "two pilots, four weeks", "timeline": "Q1 2027", "owner_role": "AI CEO"}))
    oid = out["objective"]["id"]
    out["review"] = ok(c.post(f"/api/v1/business-plan/objective/{oid}/review", json={
        "scope": "workstation", "progress_pct": 25, "status": "in_progress"}))
    out["plan_one"] = ok(c.get(PLAN))
    out["review_refused"] = refused(c.post("/api/v1/business-plan/objective/obj-w988none/review", json={
        "scope": "workstation", "progress_pct": 25, "status": "in_progress"}), 404)
    out["set_refused"] = refused(c.post("/api/v1/business-plan/set", json={
        "scope": "workstation", "mission": f"{BP._PENDING_MARK} - typed by this capture"}), 422)
    BP._path("workstation").write_text('{"scope": "workstation", "objectives": [{"id": "obj-', encoding="utf-8")
    out["plan_unreadable"] = refused(c.get(PLAN), 503)
    out["objective_refused"] = refused(c.post("/api/v1/business-plan/objective", json={
        "scope": "workstation", "title": "W988 second objective"}), 503)

e, one = out["plan_empty"], out["plan_one"]
assert e["objectives"] == [] and len(one["objectives"]) == 1 and one["objectives"][0]["progress_pct"] == 25, one
assert out["objective_refused"]["body"] == out["plan_unreadable"]["body"]
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured: an empty plan, one objective at {one['objectives'][0]['progress_pct']}%, roadmap overall "
      f"{one['roadmap']['overall_progress_pct']} (empty: {e['roadmap']['overall_progress_pct']}); "
      f"refusals {out['review_refused']['status']}, {out['set_refused']['status']}, {out['plan_unreadable']['status']}; "
      f"{os.path.getsize(OUT)} bytes")
