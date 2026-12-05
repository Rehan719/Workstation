"""Capture DigitalTwins.fixture.json from the app's own routes, on a fresh isolated store (usage:
w993_capture.py TREE OUT).

What the Digital Twins page reads and does, and what it is answered:
  models_empty     GET  /api/v1/twin/models                  no model yet
  composed         POST /api/v1/twin/model                   one made-up system, on the deterministic floor
  models           GET  /api/v1/twin/models                  that model
  model            GET  /api/v1/twin/models/{id}
  scenario         POST /api/v1/twin/simulate                one made-up scenario
  model_after      GET  /api/v1/twin/models/{id}             the model listing that scenario
  missing          GET  /api/v1/twin/models/twin-w993-none   a model the store does not hold
A refusal is kept as {status, body}. Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w993cap_")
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

    out["models_empty"] = ok(c.get("/api/v1/twin/models"))
    out["composed"] = ok(c.post("/api/v1/twin/model", json={
        "system_name": "W993 made-up lending library", "domain": "general",
        "system_description": "A neighbourhood library that lends tools: members borrow for a week and return them."}))
    mid = out["composed"]["model_id"]
    out["models"] = ok(c.get("/api/v1/twin/models"))
    out["model"] = ok(c.get(f"/api/v1/twin/models/{mid}"))
    out["scenario"] = ok(c.post("/api/v1/twin/simulate", json={
        "model_id": mid, "scenario_name": "W993 twice the members", "scenario_description": "Membership doubles.",
        "time_horizon": "90 days"}))
    out["model_after"] = ok(c.get(f"/api/v1/twin/models/{mid}"))
    r = c.get("/api/v1/twin/models/twin-w993-none")
    assert r.status_code == 404, (r.status_code, r.text[:200])
    out["missing"] = {"status": r.status_code, "body": r.json()}

assert len(out["models"].get("models", out["models"])) == 1, out["models"]
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured: model {mid}; scenarios after {len(out['model_after'].get('simulations', []))}; "
      f"missing {out['missing']}; {os.path.getsize(OUT)} bytes")
