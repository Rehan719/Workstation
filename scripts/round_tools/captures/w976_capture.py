"""Capture CareHub.fixture.json from the app's own routes, on a fresh isolated store (usage: w976_capture.py TREE OUT).

What the Care page reads:
  tools            GET /api/v1/care/tools - each tool with its standard and its rows of the register of sources
  hazards          GET /api/v1/care/hazards - the open hazard log, each guard resolved now
  review_handover, review_risk
                   GET /api/v1/review-options for the two tools a test opens (the clinical handover, which the page
                   opens on, and the risk assessment), which DomainTool reads before its form
  status           GET /api/v1/native-ai/status, which the tool's serving line reads
  news2            POST /api/v1/care/risk-assess, NEWS2 with every observation recorded
  news2_partial    the same with one observation recorded and one key the instrument does not read
Made-up observations, typed for this capture; no person's record."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w976cap_")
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

    def get(path):
        r = c.get(path)
        assert r.status_code == 200, (path, r.text[:300])
        return r.json()

    out["tools"] = get("/api/v1/care/tools")
    out["hazards"] = get("/api/v1/care/hazards")
    out["review_handover"] = get("/api/v1/review-options?endpoint=/api/v1/care/handover")
    out["review_risk"] = get("/api/v1/review-options?endpoint=/api/v1/care/risk-assess")
    out["status"] = get("/api/v1/native-ai/status")
    for name, data in (("news2", {"resp_rate": "22", "spo2": "93", "oxygen": "air", "systolic_bp": "105",
                                  "pulse": "112", "temp": "38.4", "consciousness": "alert"}),
                       ("news2_partial", {"resp_rate": "22", "skin_colour": "pale"})):
        r = c.post("/api/v1/care/risk-assess", json={"tool": "news2", "patient_data": data, "clinical_context": ""})
        assert r.status_code == 200, (name, r.text[:300])
        out[name] = r.json()

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured {len(out['tools']['tools'])} tools, {len(out['hazards']['hazards'])} hazards; "
      f"news2 score {out['news2']['score'].get('total')}; {os.path.getsize(OUT)} bytes")
