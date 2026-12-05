"""Capture NativeAI.route.fixture.json from the app's own routes, on a fresh isolated store (usage: w1976_capture.py
TREE OUT).

W1976 (F06, part 2): the router's decision the NativeAI page draws under "Which tier would serve a request, and why"
(the route-decision panel, W850), asked with the form's own defaults, as the route answers on a fresh store with no
model installed:
  answers["/api/v1/native-ai/route?domain=classification&risk=normal&data_class=internal"]   GET, the decision
No switch is given a value here; nothing made up is written, and no model is asked."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

ASK = "/api/v1/native-ai/route?domain=classification&risk=normal&data_class=internal"
out = {"answers": {}}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    r = c.get(ASK)
    assert r.status_code == 200, (r.status_code, r.text[:300])
    out["answers"][ASK] = {"status": r.status_code, "body": r.json()}
assert out["answers"][ASK]["body"].get("tier"), json.dumps(out)[:400]
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("wrote", OUT)
