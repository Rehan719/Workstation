"""Capture OperationalExcellence.fixture.json from the app's own routes, on a fresh isolated store (usage:
w986_capture.py TREE OUT).

What the Learning Loop reads, and what it is answered - first with no run recorded (`*_empty`), then after three
made-up runs recorded through the module's own recorder (record_outcome): two served in-house, one external, one of
them failed:
  summary, rankings, outcomes, models, failures    GET /api/v1/operations/summary, /rankings, /outcomes?limit=40,
                                                   /model-health, /failures?limit=20
Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w986cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.api import operational_excellence as OE   # noqa: E402

ROUTES = {"summary": "/api/v1/operations/summary", "rankings": "/api/v1/operations/rankings",
          "outcomes": "/api/v1/operations/outcomes?limit=40", "models": "/api/v1/operations/model-health",
          "failures": "/api/v1/operations/failures?limit=20"}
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

    for k, u in ROUTES.items():
        out[f"{k}_empty"] = ok(c.get(u))
    OE.record_outcome("w986-capture", "w986-resource-a", served_by="native", duration_ms=120, success=True)
    OE.record_outcome("w986-capture", "w986-resource-a", served_by="native", duration_ms=95, success=False)
    OE.record_outcome("w986-capture", "w986-resource-b", served_by="w986-external-model", is_external=True,
                      duration_ms=300, success=True)
    for k, u in ROUTES.items():
        out[k] = ok(c.get(u))

e, s = out["summary_empty"], out["summary"]
assert e["total_runs"] == 0 and e["in_house_rate"] is None and e["produced_rate"] is None, e
assert s["total_runs"] == 3 and abs(s["in_house_rate"] - round(2 / 3, 3)) < 1e-9, s
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured an empty record (in-house rate {e['in_house_rate']}) and three runs (in-house rate {s['in_house_rate']}); "
      f"{os.path.getsize(OUT)} bytes")
