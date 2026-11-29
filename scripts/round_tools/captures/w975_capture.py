"""Capture HorizonGuardrails.fixture.json from the app's own routes, on a fresh isolated store (usage:
w975_capture.py TREE OUT).

What the Horizon Guardrails page reads:
  seam                 GET /api/v1/horizon/seam - what the seam in front of the domain routes observed
  refused              GET /api/v1/horizon/guardrails while the one supplied record names no reviewer: the field is
                       NOT SUPPLIED and says why
  fresh                the same read with one record a named reviewer checked thirty days ago, for ANY jurisdiction
  stale                the same read with two records: one checked thirty days ago for England, one checked four
                       hundred days ago for Wales
The records are TEST RECORDS, set in this process only (the module's DISTRESS_ROUTES): each names no service and
reaches no one, and none is the Owner's. The route reads them through the same validator it reads the supplied file
through, so each answer is the route's own."""
import asyncio
import datetime as dt
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w975cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.gaas.v5 import horizon_guardrails as G   # noqa: E402

today = dt.date.today()
ROUTE = "ask-a-human (a test record: it names no service and reaches no one)"
REVIEWER = "a named test reviewer (a test record)"


def rec(days_ago, jurisdiction, reviewed_by=REVIEWER, route=ROUTE):
    return {"route": route, "reviewed_by": reviewed_by,
            "checked_on": (today - dt.timedelta(days=days_ago)).isoformat(), "jurisdiction": jurisdiction}


out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    def get(path):
        r = c.get(path)
        assert r.status_code == 200, (path, r.text[:300])
        return r.json()

    out["seam"] = get("/api/v1/horizon/seam")
    for name, records in (("refused", (rec(30, "ANY", reviewed_by=""),)),
                          ("fresh", (rec(30, "ANY"),)),
                          ("stale", (rec(30, "England", route=ROUTE.replace("ask-a-human", "ask-a-human here")),
                                     rec(400, "Wales", route=ROUTE.replace("ask-a-human", "ask-a-human there"))))):
        G.DISTRESS_ROUTES = records
        out[name] = get("/api/v1/horizon/guardrails")

assert out["refused"]["distress_routes_state"] == "NOT_SUPPLIED" and out["refused"]["distress_routes"] is None
assert out["fresh"]["distress_routes_state"] == "SUPPLIED_FRESH" and out["fresh"]["distress_routes_cover_anywhere"]
assert out["stale"]["distress_routes_state"] == "SUPPLIED_STALE" and out["stale"]["distress_routes_stale_count"] == 1
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured the seam and three route states; {os.path.getsize(OUT)} bytes")
