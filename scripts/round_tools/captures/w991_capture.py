"""Capture ComplianceChecker.fixture.json from the app's own routes, on a fresh isolated store (usage:
w991_capture.py TREE OUT).

What the Compliance page reads and does, and what it is answered:
  frameworks   GET  /api/v1/compliance/frameworks
  check        POST /api/v1/compliance/check     the page's own placeholder example, "A halal meal-prep subscription"
Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w991cap_")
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

    out["frameworks"] = ok(c.get("/api/v1/compliance/frameworks"))
    out["check"] = ok(c.post("/api/v1/compliance/check", json={"subject": "A halal meal-prep subscription"}))

assert len(out["frameworks"]["frameworks"]) >= 1 and out["check"]["verdicts"], out["check"]
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured: {len(out['frameworks']['frameworks'])} frameworks; check overall {out['check']['overall']}, "
      f"{len(out['check']['verdicts'])} verdicts; {os.path.getsize(OUT)} bytes")
