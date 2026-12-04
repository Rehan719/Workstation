"""Capture MethodAppraisal.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1003_capture.py TREE OUT).

The appraisal page reads the method cell's readings over a scope (the whole plan, a phase or an item), what becomes
of an appraisal, and what the readings recommend, and sends one recommendation to Change Control. On a fresh store:
  whole        GET /api/v1/method/appraise              the whole plan
  phase        GET /api/v1/method/appraise?scope=P3     one phase
and a recommendation sent to Change Control, then one the readings do not make, kept as {status, body}:
  sent          POST /api/v1/method/appraise/recommend  the first recommendation of the whole plan
  refused_send  POST /api/v1/method/appraise/recommend  an id the readings do not recommend
Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1003cap_")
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

    out["whole"] = ok(c.get("/api/v1/method/appraise"))
    out["phase"] = ok(c.get("/api/v1/method/appraise?scope=P3"))
    first = out["whole"]["recommendations"][0]["id"]
    out["sent"] = ok(c.post("/api/v1/method/appraise/recommend", json={"scope": None, "recommendation_id": first}))
    r = c.post("/api/v1/method/appraise/recommend", json={"scope": None, "recommendation_id": "w1003-no-such-recommendation"})
    out["refused_send"] = {"status": r.status_code, "body": r.json()}

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
w = out["whole"]
print("captured:", {k: (sorted(v) if isinstance(v, dict) else type(v).__name__) for k, v in w["faculties"].items()})
print("no basis:", [k for k, v in w["faculties"].items() if isinstance(v, dict) and not v.get("basis")])
print(len(w.get("recommendations", [])), "recommendations; sent", out["sent"]["change_control"], "; refused", out["refused_send"]["status"], str(out["refused_send"]["body"])[:300]); print(os.path.getsize(OUT), "bytes")
