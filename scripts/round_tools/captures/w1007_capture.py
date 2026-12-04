"""Capture CognitionIntegration.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1007_capture.py TREE OUT).

The cognition page shows how the cognitive tiers are wired, the knowledge sources and the engines, runs the cognitive
cascade over a problem with the engines chosen, and reads the alignment of the platform's pillars (a dry run). What it
reads when it opens, and what its two actions are answered (the heartbeat stopped, as the suite does; no model
installed):
  wiring      GET  /api/v1/cognition/wiring
  knowledge   GET  /api/v1/cognition/knowledge
  engines     GET  /api/v1/intelligence/cognitive-engines
  heartbeat   GET  /api/v1/heartbeat/status
  solved      POST /api/v1/intelligence/solve        a made-up problem, no engine chosen
  aligned     POST /api/v1/cognition/align           {execute: false}, as the page sends it
Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1007cap_")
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

    out["wiring"] = ok(c.get("/api/v1/cognition/wiring"))
    out["knowledge"] = ok(c.get("/api/v1/cognition/knowledge"))
    out["engines"] = ok(c.get("/api/v1/intelligence/cognitive-engines"))
    out["heartbeat"] = ok(c.get("/api/v1/heartbeat/status"))
    out["solved"] = ok(c.post("/api/v1/intelligence/solve", json={
        "problem": "W1007 made up: how should a small bakery cooperative schedule its morning deliveries?",
        "domain": "general", "engines": []}))
    out["aligned"] = ok(c.post("/api/v1/cognition/align", json={"execute": False}))

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("captured:", {k: (sorted(v)[:8] if isinstance(v, dict) else type(v).__name__) for k, v in out.items()})
print(os.path.getsize(OUT), "bytes")
