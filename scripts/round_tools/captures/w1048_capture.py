"""Capture NativeAI.fixture.json from the app's own routes, on a fresh isolated store (usage: w1048_capture.py TREE OUT).

The Native AI page reads, on opening, the fabric's status and thirteen more records of the owned estate, and offers a
completion, an ensemble, a quick swarm and a workflow tree. Each GET it makes on opening is kept as the route answered
it on a fresh store with no model installed (the heartbeat stopped, as the suite does), with one completion of a
made-up prompt and the status route's own 500 when its read fails inside. No ensemble, swarm, tree, lifecycle action
or cascade is run or saved. Each answer is kept as {status, body}, keyed by the path the page asks."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1048cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.ai.native import registry          # noqa: E402


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


PATHS = [
    "/api/v1/native-ai/status", "/api/v1/native-ai/capabilities", "/api/v1/native-ai/homeostasis",
    "/api/v1/native-ai/selfcheck", "/api/v1/native-ai/evidence-levels", "/api/v1/native-ai/resources",
    "/api/v1/native-ai/inventory", "/api/v1/native-ai/models", "/api/v1/resources/swarm",
    "/api/v1/native-ai/lifecycle", "/api/v1/native-ai/lifecycle/installed", "/api/v1/native-ai/lifecycle/candidates",
    "/api/v1/native-ai/baseline?limit=6",
]
#  the page's own default prompt and model tier, as the form opens
ASK = {"prompt": "Outline a halal, zero-waste weekly meal plan for an elderly resident", "agent": "console", "model": "auto"}
out = {"answers": {}, "ask": ASK}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    for p in PATHS:
        out["answers"][p] = kept(c.get(p))
    out["completed"] = kept(c.post("/api/v1/native-ai/complete", json=ASK))

    real = registry.available

    def _fails_inside():
        raise RuntimeError("W1048 capture: the fabric's status read made to fail inside the route")
    registry.available = _fails_inside
    try:
        out["status_failed"] = kept(c.get("/api/v1/native-ai/status"))
    finally:
        registry.available = real

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
for p, a in out["answers"].items():
    print(a["status"], p, "|", json.dumps(a["body"])[:120])
cb = out["completed"]["body"] or {}
print("completed", out["completed"]["status"], {k: cb.get(k) for k in ("served_by", "is_external")}, str(cb.get("output"))[:120].replace("\n", "|"))
print("status_failed", out["status_failed"]["status"], json.dumps(out["status_failed"]["body"])[:220])
