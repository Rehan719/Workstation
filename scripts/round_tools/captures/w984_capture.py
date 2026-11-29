"""Capture DashboardNew.fixture.json from the app's own routes, on a fresh isolated store (usage:
w984_capture.py TREE OUT).

What the home page reads, and what it is answered:
  projects_empty     GET /api/v1/projects/ before any project
  projects           the same read after one made-up project is created (POST /api/v1/projects/)
  stats              GET /api/v1/projects/stats/summary
  heartbeat          GET /api/v1/heartbeat/status
  organism           GET /api/v1/organism/status
Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w984cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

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

    out["projects_empty"] = ok(c.get("/api/v1/projects/"))
    r = c.post("/api/v1/projects/", json={"title": "W984 a made-up street garden, for the capture",
                                           "description": "made up for the capture", "realm": "community"})
    assert r.status_code in (200, 201), r.text[:300]
    out["projects"] = ok(c.get("/api/v1/projects/"))
    out["stats"] = ok(c.get("/api/v1/projects/stats/summary"))
    out["heartbeat"] = ok(c.get("/api/v1/heartbeat/status"))
    out["organism"] = ok(c.get("/api/v1/organism/status"))

assert out["projects_empty"] == [] and len(out["projects"]) == 1, (out["projects_empty"], out["projects"])
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured no project, then '{out['projects'][0].get('title')}', the stats, the levers "
      f"({sorted(k for k in out['heartbeat'] if k.startswith('auto_'))}) and the organism; {os.path.getsize(OUT)} bytes")
