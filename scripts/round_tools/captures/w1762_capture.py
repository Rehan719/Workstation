"""Capture OperationalExcellence.notfinished.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1762_capture.py TREE OUT).

What the Learning Loop is answered when a composition run started and its process ended before it returned (W1762,
P3.30):
  (composed)  POST /api/v1/resources/compose                         a made-up composition of one resource
  (cut short) the run route's own handler, its pipeline stopped by a stand-in that raises SystemExit (as a process
              that ends would stop it), with a short per-stage timeout so its bound passes quickly; the SystemExit is
              caught here, outside the route, and the store keeps the started row the run wrote before it ran
  summary     GET  /api/v1/operations/summary                        what the page shows, and the run not finished
  runs        GET  /api/v1/resources/compositions/runs               the listing, the run with its state
Made up for this capture; no person's text, no model asked."""
import asyncio
import json
import os
import sys
import tempfile
import time

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1762cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.api import resource_fabric as rf   # noqa: E402
from agentic_core.ai.native import orchestrator as orch   # noqa: E402

out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    comp = c.post("/api/v1/resources/compose", json={"name": "W1762 made-up run", "usage_area": "synthesis",
                                                     "resource_ids": ["petri_dish"], "config": {}})
    assert comp.status_code == 200, comp.text[:300]
    cid = comp.json()["id"]

    async def _ends(*a, **k):
        raise SystemExit("W1762 made up: the process ended")
    kept = orch.swarm
    orch.swarm = _ends
    try:
        asyncio.run(rf.run_composition(cid, rf.RunCompositionRequest(objective="W1762 made up", timeout=0.01), None))
    except SystemExit:
        pass
    finally:
        orch.swarm = kept
    time.sleep(0.5)                                   # past the run's own bound
    s = c.get("/api/v1/operations/summary")
    assert s.status_code == 200, s.text[:300]
    out["summary"] = s.json()
    r = c.get("/api/v1/resources/compositions/runs")
    assert r.status_code == 200, r.text[:300]
    out["runs"] = r.json()

assert out["summary"]["not_finished"]["count"] == 1, out["summary"]["not_finished"]
open(OUT, "w", encoding="utf-8", newline="\r\n").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")   # kept CRLF
print("captured: 1 run started and not finished;", out["runs"]["runs"][0]["state_said"], f"; {os.path.getsize(OUT)} bytes")
