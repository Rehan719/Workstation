"""Capture OperationalExcellence.failed.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976e_ops_capture.py TREE OUT).

W1976e (F06, part 5): what the Learning Loop page reads once a real route has failed and the handler recorded it (W583,
P3.25: the break-it rule). As test_w583_ breaks a route, the operations module's model-health function is replaced IN
THIS PROCESS by one that raises a made-up RuntimeError, the model-health route is asked once (it answers 500 and the
handler records the failure), and the function is put back; then the page's five reads are asked as it asks them (the
heartbeat stopped, as the suite does; no model installed):
  summary, rankings, outcomes, models, failures   each GET, as the page's paths name them (W986's keys)
No switch is given a value; no model is asked."""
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
from fastapi.testclient import TestClient                       # noqa: E402
from agentic_core.app_mvp import app                            # noqa: E402
from agentic_core.organism import heartbeat as hb               # noqa: E402
from agentic_core.api import operational_excellence as oe       # noqa: E402

ROUTES = {"summary": "/api/v1/operations/summary", "rankings": "/api/v1/operations/rankings",
          "outcomes": "/api/v1/operations/outcomes?limit=40", "models": "/api/v1/operations/model-health",
          "failures": "/api/v1/operations/failures?limit=20"}
out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    def _boom(*_a, **_k):
        raise RuntimeError("W1976e made-up induced failure, per the break-it rule")
    real = oe.model_health
    oe.model_health = _boom
    try:
        r = c.get("/api/v1/operations/model-health")
    finally:
        oe.model_health = real
    assert r.status_code == 500 and r.json().get("cause_established") is False, (r.status_code, r.text[:300])
    for k, u in ROUTES.items():
        g = c.get(u)
        assert g.status_code == 200, (u, g.status_code, g.text[:300])
        out[k] = g.json()
assert out["failures"]["state"] == "failures_recorded" and out["failures"]["failures"], out["failures"]
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("failures:", json.dumps(out["failures"]["failures"][0])[:300])
