"""Capture, after W2300 (SC01, P10.1 cl 5), what GenesisJourney.fixture.json's journey answer says of its stage 3
(usage: w2300_capture.py TREE; the fixture is rewritten in place, in the shape it was read in). On a fresh isolated
store with no model installed (AI_DISABLE_LOCAL), the heartbeat stopped as the suite does, sign-in off: the journey is
posted with the fixture's own request (establish false, as the page sends it) and the route's research_basis is put
into the captured journey, beside stage_3_innovate_research, in the server's words. Everything else captured is kept,
so the rendered tests that read the rest of the answer are unchanged. The live answer must have been served as the
captured one was (the same server for stage 3), or nothing is written. The problem is the made-up one W924 captured
with; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE = sys.argv[1]
REL = "apps/workstation-superapp/src/pages/synthesis/GenesisJourney.fixture.json"
d = tempfile.mkdtemp(prefix="w2300cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

path = os.path.join(TREE, REL)
with open(path, "rb") as f:
    raw = f.read()
fx = json.loads(raw)
assert (json.dumps(fx, indent=1, ensure_ascii=False) + "\n").encode("utf-8") == raw, "the fixture is in another shape"

with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    r = c.post("/api/v1/genesis/journey", json={**fx["request"], "establish": False})
    assert r.status_code == 200, r.text[:300]
    live = r.json()

said = live.get("research_basis")
was = (fx["journey"].get("ai_provenance") or {}).get("served_by_agent", {}).get("genesis_research")
now = (live.get("ai_provenance") or {}).get("served_by_agent", {}).get("genesis_research")
assert isinstance(said, str) and said and was == now, ("not served as the captured journey was", was, now, said)
journey = {}
for k, v in fx["journey"].items():
    if k == "research_basis":
        continue
    journey[k] = v
    if k == "stage_3_innovate_research":
        journey["research_basis"] = said
fx["journey"] = journey
with open(path, "w", encoding="utf-8", newline="\n") as f:
    json.dump(fx, f, indent=1, ensure_ascii=False)
    f.write("\n")
print("captured research_basis into", REL, "-", said)
