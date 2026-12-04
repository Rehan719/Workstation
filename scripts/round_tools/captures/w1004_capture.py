"""Capture ScienceHub.fixture.json and EducationHub.fixture.json from the app's own routes, on a fresh isolated store
(usage: w1004_capture.py TREE OUT_SCIENCE OUT_EDUCATION).

The Science hub offers its research tools (synthesis, hypotheses, experiment design, literature) with the
methodologies the API lists; the Education hub offers its forms with the frameworks the API lists, and says before
each form what it does on this machine now. What the two hubs read when they open (the heartbeat stopped, as the
suite does):
  science:   methodologies  GET /api/v1/science/methodologies
             serving        GET /api/v1/native-ai/status          (each tool's "serving now" line)
  education: frameworks     GET /api/v1/education/frameworks
             tools          GET /api/v1/education/tools
             serving        GET /api/v1/native-ai/status
Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT_S, OUT_E = sys.argv[1], sys.argv[2], sys.argv[3]
d = tempfile.mkdtemp(prefix="w1004cap_")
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

    def ok(r, code=200):
        assert r.status_code == code, (r.request.method, r.request.url, r.status_code, r.text[:300])
        return r.json()

    serving = ok(c.get("/api/v1/native-ai/status"))
    science = {"methodologies": ok(c.get("/api/v1/science/methodologies")), "serving": serving}
    education = {"frameworks": ok(c.get("/api/v1/education/frameworks")), "tools": ok(c.get("/api/v1/education/tools")),
                 "serving": serving}

for path, out in ((OUT_S, science), (OUT_E, education)):
    open(path, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured: {len(science['methodologies'].get('methodologies', []))} methodologies; "
      f"{len(education['frameworks'].get('frameworks', []))} frameworks; {len(education['tools'].get('forms', []))} forms; "
      f"serving {serving.get('active_model_label') or serving.get('state') or sorted(serving)[:5]}; "
      f"{os.path.getsize(OUT_S)} + {os.path.getsize(OUT_E)} bytes")
