"""Capture CharityDirectives.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1002_capture.py TREE OUT).

The charity directives panel holds where the charity stage of the profit waterfall is directed (priorities), what it
must never fund (exclusions) and whether all of a charity allocation must reach the cause, with the ranked pool of
causes the directives act on. On a fresh store, what the panel reads when it opens:
  directives   GET  /api/v1/economy/charity/directives
  candidates   GET  /api/v1/economy/charity/candidates?top=12
and one save naming a known priority and an exclusion that matches no cause, then the pool re-read:
  saved        POST /api/v1/economy/charity/directives
  candidates_after  GET /api/v1/economy/charity/candidates?top=12
Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1002cap_")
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

    out["directives"] = ok(c.get("/api/v1/economy/charity/directives"))
    out["candidates"] = ok(c.get("/api/v1/economy/charity/candidates?top=12"))
    known = out["candidates"]["candidates"][0]["id"]
    out["saved"] = ok(c.post("/api/v1/economy/charity/directives", json={
        "priorities": [known], "exclusions": ["w1002-no-such-cause"], "require_100pct": True}))
    out["candidates_after"] = ok(c.get("/api/v1/economy/charity/candidates?top=12"))

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
dv, sv = out["directives"], out["saved"]
print(f"captured: directives source {dv.get('priorities_source')} / {dv.get('source')}; {len(out['candidates']['candidates'])} "
      f"candidates of {len(out['candidates'].get('all_cause_ids', []))} ids; saved {sv.get('priorities_source')}, "
      f"unknown exclusions {sv.get('exclusions_unknown')}; {os.path.getsize(OUT)} bytes")
