"""Capture CEOChat.handed.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976e_ceo_capture.py TREE OUT).

W1976e review (F06, part 5): the AI CEO chat answered for a scope whose plan holds an objective, so the grounding chip
counts something HANDED that the answer does not NAME (CEOChat.fixture.json's scope holds nothing, so both of its
counts are 0 and cannot tell the two apart). On a fresh store with no model installed (AI_DISABLE_LOCAL), the
heartbeat stopped as the suite does: a made-up enterprise is established (no output shipped), one made-up objective is
put in its plan as test_w627_ does, and the stream for a made-up question on that scope is kept whole. Made up for this
capture; no person's text. No switch is given a value; no model is asked."""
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
from agentic_core.api import business_plan as bp     # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

ASK = "W1976e made up: what should the tool library do next?"
OBJECTIVE = {"id": "o1", "title": "W1976e made-up lending day at the tool library", "kpi": "2 lending days"}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    e = c.post("/api/v1/genesis/establish", json={
        "problem": "W1976e made up: a neighbourhood tool library", "domain": "enterprise", "concept": "c",
        "design": "d", "commercialisation": "m", "ship_output": False})
    assert e.status_code == 200, e.text[:300]
    scope = e.json()["vsb_id"]
    p = bp._load(scope)
    p["objectives"] = [OBJECTIVE]
    bp._save(p)
    s = c.post("/api/v138/ceo/chat", json={"message": ASK, "context": [], "scope": scope})
    assert s.status_code == 200, s.text[:300]
    out = {"ask": ASK, "scope": scope, "stream": s.text}
json.dump(out, open(OUT, "w", encoding="utf-8"), indent=2, sort_keys=True)
frames = [json.loads(ln[6:]) for ln in out["stream"].splitlines() if ln.startswith("data: ")]
g = frames[-1].get("grounding") or {}
print("frames", len(frames), "handed", g.get("directives"), g.get("objectives"), "names", g.get("cited"))
