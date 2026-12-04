"""Capture what the AI CEO chat is answered (usage: w1240_capture.py TREE OUT), as W1024 did, after W1240.

Captured on a fresh isolated store with no model installed (AI_DISABLE_LOCAL), the heartbeat stopped as the suite
does: the stream's frames for W1024's made-up message (no model is connected, so the route streams its fixed
notice, then recites the plan's open items), and the refusals the route gives before any stream: a scope nothing holds (404), and a request with no
message (the field check, 422). The message is made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1240cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

ASK = "W1024 made up: should the bakery cooperative buy a third van?"
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    s = c.post("/api/v138/ceo/chat", json={"message": ASK, "context": [], "scope": "workstation"})
    assert s.status_code == 200, s.text[:300]
    nf = c.post("/api/v138/ceo/chat", json={"message": ASK, "context": [], "scope": "vsb-w1024-none"})
    fc = c.post("/api/v138/ceo/chat", json={"context": [], "scope": "workstation"})
    out = {"ask": ASK, "stream": s.text,
           "scope_refused": {"status": nf.status_code, "body": nf.json()},
           "field_refused": {"status": fc.status_code, "body": fc.json()}}
json.dump(out, open(OUT, "w", encoding="utf-8"), indent=2, sort_keys=True)
frames = [json.loads(ln[6:]) for ln in out["stream"].splitlines() if ln.startswith("data: ")]
print("frames", len(frames), "last", {k: frames[-1].get(k) for k in ("done", "served_by", "is_external", "error")})
print("scope", nf.status_code, str(nf.json())[:120])
print("field", fc.status_code, str(fc.json())[:160])
