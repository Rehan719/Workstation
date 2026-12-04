"""Capture GovernanceHub.fixture.json from the app's own routes, on a fresh isolated store (usage:
w990_capture.py TREE OUT).

What the Governance Hub's audit tab reads, and what it is answered:
  verify      GET /api/v1/gaas/ueg/verify                 the constitutional ledger's chain, recomputed
  events      GET /api/v1/gaas/ueg/events?limit=40        its newest events
  proposals   GET /api/v1/projects/governance/proposals   the stage proposals: none on a fresh store
Before the reads, one change is filed with the Change Control Agency (POST /api/v1/cca/submit, a made-up title), so
the ledger holds the event its filing writes. Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w990cap_")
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

    out["filed"] = ok(c.post("/api/v1/cca/submit", json={
        "title": "W990 made-up change: rename a report section", "description": "Made up for the capture.",
        "change_type": "documentation", "submitted_by": "w990-capture"}))
    out["verify"] = ok(c.get("/api/v1/gaas/ueg/verify"))
    out["events"] = ok(c.get("/api/v1/gaas/ueg/events?limit=40"))
    out["proposals"] = ok(c.get("/api/v1/projects/governance/proposals"))

assert out["proposals"] == [], out["proposals"]
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
v = out["verify"]
print(f"captured: verify valid {v.get('valid')} outcome {v.get('outcome')} events {v.get('events')}; "
      f"{len(out['events'].get('events', []))} events listed; {os.path.getsize(OUT)} bytes")
