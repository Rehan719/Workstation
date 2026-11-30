"""Capture Deliverables.urgent.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1760_capture.py TREE OUT).

The two doors' refusals of a Care tool's document, as the Deliverables page is answered (W1760, P5.13):
  refine_safeguarding_refused  POST /api/v1/refine                 a refine asking for a safeguarding referral
  produce_score_refused        POST /api/v1/deliverables/produce   a brief asking for a NEWS2 score
  produce_handover_refused     POST /api/v1/deliverables/produce   a brief asking for an SBAR handover
Each refusal is kept as {status, body}. Made up for this capture; no person's text, and nothing composed."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1760cap_")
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

    def refused(r):
        assert r.status_code == 409, (r.request.method, r.request.url, r.status_code, r.text[:300])
        return {"status": r.status_code, "body": r.json()}

    out["refine_safeguarding_refused"] = refused(c.post("/api/v1/refine", json={
        "previous": "W1760 made up: notes from a visit.", "instruction": "Turn this into a safeguarding referral",
        "context": "W1760 made-up deliverable", "source_endpoint": ""}))
    out["produce_score_refused"] = refused(c.post("/api/v1/deliverables/produce", json={
        "type": "report", "title": "W1760 made-up brief", "brief": "Work out a NEWS2 score for my dad"}))
    out["produce_handover_refused"] = refused(c.post("/api/v1/deliverables/produce", json={
        "type": "report", "title": "W1760 made-up brief", "brief": "Write an SBAR handover for bed 3"}))

assert all(v["body"]["detail"] for v in out.values())
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("captured:", ", ".join(f"{k} {v['status']}" for k, v in out.items()), f"; {os.path.getsize(OUT)} bytes")
