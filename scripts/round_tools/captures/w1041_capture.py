"""Capture SynthesisNexus.fixture.json from the app's own route, on a fresh isolated store (usage:
w1041_capture.py TREE OUT).

The Synthesis Nexus runs four layers over a challenge (the cognitive lenses, MJM, a primary engine chosen by a
model or defaulted, and a synthesis), each passed to the next, and shows each layer as it streams in with what served it. What its
run is answered, as the server streams it (the heartbeat stopped, as the suite does; no model installed):
  nexus       POST /api/v1/intelligence/nexus   a made-up challenge, Auto, the stream kept as the text the server sent
  refused     POST /api/v1/intelligence/nexus   a request with no challenge, kept as {status, body}
Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1041cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

ASK = {"challenge": "W1041 made up: a repair cafe that mends school uniforms", "domain": "education", "activity": "auto"}
out = {"ask": ASK}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    r = c.post("/api/v1/intelligence/nexus", json=ASK)
    assert r.status_code == 200, (r.status_code, r.text[:300])
    out["nexus"] = {"status": r.status_code, "content_type": r.headers.get("content-type"), "stream": r.text}
    r = c.post("/api/v1/intelligence/nexus", json={k: v for k, v in ASK.items() if k != "challenge"})
    try:
        body = r.json()
    except ValueError:
        body = None
    out["refused"] = {"status": r.status_code, "body": body}

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
frames = [l for l in out["nexus"]["stream"].split("\n") if l.startswith("data: ")]
print(f"captured: {out['nexus']['content_type']}; {len(frames)} frames; first {frames[0][:160] if frames else None}; "
      f"refused {out['refused']['status']} {json.dumps(out['refused']['body'])[:200]}; {os.path.getsize(OUT)} bytes")
