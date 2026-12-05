"""Capture GenesisJourney.vetoed.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976e_journey_capture.py TREE OUT).

W1976e (F06, part 5): a Genesis journey whose every candidate the section 11 screen vetoes (W485, FU-097: the journey
stops, nothing is selected and nothing can be established), asked as the Genesis page asks it (the idea typed, one of
the page's six domains, the enterprise realm, and the page's adult-learner field), on a fresh store with no model
installed (the heartbeat stopped, as the suite does). The idea is W485's own made-up one; nothing is established.
  request    what the page sends
  journey    POST /api/v1/genesis/journey, as it answered
No switch is given a value; no model is asked."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976ecap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

ask = {"problem": "A fine wine subscription club with casino nights for members", "domain": "employment",
       "realm": "enterprise", "adult_learners_confirmed": False}
out = {"request": ask}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    r = c.post("/api/v1/genesis/journey", json=ask)
    assert r.status_code == 200, (r.status_code, r.text[:300])
    out["journey"] = r.json()
assert out["journey"]["status"] == "blocked_by_screen", out["journey"].get("status")
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("status", out["journey"]["status"], os.path.getsize(OUT), "bytes")
