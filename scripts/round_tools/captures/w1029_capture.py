"""Capture the Resource Fabric's refusals of the three actions W1029 reads (usage: w1029_capture.py TREE OUT).

On a fresh isolated store with no model installed, the heartbeat stopped as the suite does: the simulate route's
refusal of a resource it does not hold, and the update and retire routes' refusals of a composition they do not hold.
The ids are made up for this capture; nothing is stored."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1029cap_")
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
    sim = c.post("/api/v1/resources/compose/simulate", json={
        "name": "W1029 made up", "resource_ids": ["w1029-made-up-gone"], "usage_area": "general", "config": {}})
    put = c.put("/api/v1/resources/compositions/comp-w1029-made-up", json={"config": {"compliance": {"subject": "x"}}})
    rm = c.delete("/api/v1/resources/compositions/comp-w1029-made-up")
    out = {k: {"status": r.status_code, "body": r.json()} for k, r in
           (("simulate_refused", sim), ("save_refused", put), ("retire_refused", rm))}
json.dump(out, open(OUT, "w", encoding="utf-8"), indent=2, sort_keys=True)
for k, v in out.items():
    print(k, v["status"], v["body"])
