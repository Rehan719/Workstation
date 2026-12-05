"""Capture NativeAI.saved.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976e_nativeai_capture.py TREE OUT).

W1976e (F06, part 5): the Native AI page's cascade designer with one saved cascade, as the routes answer on a fresh
store with no model installed (the heartbeat stopped, as the suite does):
  answers["/api/v1/resources/swarm"]   GET, the saved cascades, after one made-up cascade was defined
  defined                              the define route's answer to that cascade (POST /api/v1/resources/swarm/define)
  answers["/api/v1/native-ai/baseline?limit=6"]   GET, the baselines, after the floor's baseline was run once on
                                       demand (POST /api/v1/native-ai/baseline/run for the native tier, which the page's
                                       "run the baseline" sends)
  baseline_run                         that run's own answer
No switch is given a value; no model is asked (the floor answers the baseline's cases) and no cascade is run."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976ecap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

out = {"answers": {}}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    r = c.post("/api/v1/resources/swarm/define", json={
        "name": "W1976e made-up cascade", "context": "W1976e made up: a reading list for a book club",
        "stages": [{"role": "Researcher", "instruction": "W1976e made up: list three questions to ask"}],
        "usage_area": "synthesis"})
    assert r.status_code in (200, 201), (r.status_code, r.text[:300])
    out["defined"] = {"status": r.status_code, "body": r.json()}
    g = c.get("/api/v1/resources/swarm")
    assert g.status_code == 200 and g.json().get("cascades"), g.text[:300]
    out["answers"]["/api/v1/resources/swarm"] = {"status": 200, "body": g.json()}
    b = c.post("/api/v1/native-ai/baseline/run", json={"tier": "native"})
    assert b.status_code == 200 and b.json()["serving"]["settings"].get("sampling"), b.text[:300]
    out["baseline_run"] = {"status": 200, "body": b.json()}
    bl = c.get("/api/v1/native-ai/baseline?limit=6")
    assert bl.status_code == 200 and bl.json().get("runs"), bl.text[:300]
    out["answers"]["/api/v1/native-ai/baseline?limit=6"] = {"status": 200, "body": bl.json()}
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("wrote", OUT, len(out["answers"]["/api/v1/resources/swarm"]["body"]["cascades"]), "cascade(s)")
