"""Capture KnowledgeHub.insights.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976g_insights_capture.py TREE OUT).

W1976g (F06, part 7): what the Centers of Excellence page reads on opening once projects exist (W1505, finding 10: the
insights are worked out from the projects each time the route is read, so the page's button opens the Synthesis Studio
and generates nothing). Two made-up projects are created through the projects route, as a person creates them (no
model installed; the heartbeat stopped, as the suite does), then GET /api/v1/intelligence/insights is kept as
{status, body}. Sign-in off (no switch is given a value)."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976gins_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    for title in ("W1976g a made-up project for a reading room", "W1976g a second made-up project for a tool library"):
        r = c.post("/api/v1/projects/", json={"title": title, "description": "A made-up project."})
        assert r.status_code in (200, 201), (r.status_code, r.text[:300])
    g = c.get("/api/v1/intelligence/insights")
    out["insights"] = {"status": g.status_code, "body": g.json()}

b = out["insights"]["body"]
assert out["insights"]["status"] == 200 and b.get("total_projects") == 2 and not b.get("error"), str(b)[:300]
open(OUT, "w", encoding="utf-8", newline="\n").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(b.get("total_projects"), [i.get("title") for i in b.get("insights") or []])
