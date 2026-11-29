"""Capture IntelligenceLab.fixture.json from the app's own route, on a fresh isolated store (usage:
w1008_capture.py TREE OUT).

The Intelligence Lab runs the Business Development Process (eight stages) or Scientific Process Intelligence (eight
stages) over a challenge, each stage one structured prompt through the in-house gateway, and shows each stage as it
streams in with what served it. What its run is answered, as the server streams it (the heartbeat stopped, as the
suite does; no model installed):
  bdp       POST /api/v1/intelligence/bdp     a made-up challenge, the stream kept as the text the server sent
  refused   POST /api/v1/intelligence/bdp     a request with no challenge, kept as {status, body}
Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1008cap_")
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

    r = c.post("/api/v1/intelligence/bdp", json={"challenge": "W1008 made up: a delivery cooperative for village bakeries",
                                                 "domain": "enterprise", "rigor": "standard", "focus": "balanced"})
    assert r.status_code == 200, (r.status_code, r.text[:300])
    out["bdp"] = {"status": r.status_code, "content_type": r.headers.get("content-type"), "stream": r.text}
    r = c.post("/api/v1/intelligence/bdp", json={"domain": "enterprise"})
    try:
        body = r.json()
    except ValueError:
        body = None
    out["refused"] = {"status": r.status_code, "body": body}

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
frames = [l for l in out["bdp"]["stream"].split("\n") if l.startswith("data: ")]
print(f"captured: {out['bdp']['content_type']}; {len(frames)} frames; first {frames[0][:160] if frames else None}; "
      f"refused {out['refused']['status']} {json.dumps(out['refused']['body'])[:200]}; {os.path.getsize(OUT)} bytes")
