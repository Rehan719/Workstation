"""Capture the serving-status answer the AI tools catalogue and the domains hub read (usage: w1018_capture.py TREE OUT).

Both pages show what this machine can serve before a form is filled (ServingNow, W737), read once from
GET /api/v1/native-ai/status. Captured on a fresh isolated store with no model installed, the heartbeat stopped as
the suite does:
  status    GET /api/v1/native-ai/status   the answer as the route gives it
Nothing a person wrote is in it."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1018cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    r = c.get("/api/v1/native-ai/status")
    assert r.status_code == 200, r.text[:200]
    out = {"status": r.json()}
json.dump(out, open(OUT, "w", encoding="utf-8"), indent=2, sort_keys=True)
print("captured", OUT, {k: out["status"].get(k) for k in ("is_real_model", "mode", "floor_active", "active_model_label")})
