"""Capture SwarmIntelligence.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1063_capture.py TREE OUT).

The organism's Swarm Intelligence hub runs an org cascade for a mission (Chief → Board → AI CEO → C-Suite → CoE →
BTO → Build-to-Order), grounded in a chosen living plan, lists the cascades that ran with a way to accept an entity's
delivery, and lists the completed delegate runs. What each route answered (the heartbeat stopped, as the suite does;
no model installed), in this order: every read the hub makes on opening, on a store holding one entity established
through Genesis; that entity's plan, as the hub reads it when the entity is chosen; a cascade for a made-up mission
scoped to the entity, as the hub sends it; the two run lists after it; the delivery accepted with the version the
run recorded, then again (the route's refusal of a second acceptance) and with another version (its refusal); and
each run list's own 500 when its read fails inside. Each answer is kept as {status, body}. Nothing is deleted. Made
up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile
import time

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1063cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
import agentic_core.api.swarm as SW                   # noqa: E402


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


MISSION = "W1063 made up: plan the first month of a repair cafe run by volunteers in a library"
AXIS = {"domain": "enterprise", "realm": "enterprise"}            # SwarmIntelligence's CASCADE_AXIS, as sent
CSUITE = ["CSO", "CFO", "CTO", "COO", "CLO"]                       # the hub's default selection
out = {"mission": MISSION}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    r = c.post("/api/v1/genesis/establish", json={"problem": "W1063 made up: a repair cafe run by volunteers in a "
                                                              "library", "ship_output": False, "name": "W1063 Repair Cafe"})
    assert r.status_code == 200, (r.status_code, r.text[:300])
    vid = r.json()["vsb_id"]
    out["vsb_id"] = vid

    out["runs"] = kept(c.get("/api/v1/swarm/runs"))
    out["cascade_runs"] = kept(c.get("/api/v1/swarm/cascade/runs"))
    out["entities"] = kept(c.get("/api/v1/vsb"))
    out["plan"] = kept(c.get(f"/api/v1/business-plan?scope={vid}"))

    out["ask"] = {"mission": MISSION, **AXIS, "csuite_roles": CSUITE, "scope": vid}
    t0 = time.time()
    out["cascade"] = kept(c.post("/api/v1/swarm/cascade", json=out["ask"]))
    out["cascade_seconds"] = round(time.time() - t0, 1)
    out["runs_after"] = kept(c.get("/api/v1/swarm/runs"))
    out["cascade_runs_after"] = kept(c.get("/api/v1/swarm/cascade/runs"))

    rows = (out["cascade_runs_after"]["body"] or {}).get("runs") or []
    run = rows[0] if rows else {}
    if run.get("run_id") and run.get("delivery_sha256"):
        url = f"/api/v1/swarm/cascade/runs/{run['run_id']}/accept"
        out["accept_wrong"] = kept(c.post(url, json={"delivery_sha256": "0" * 64}))
        out["accepted"] = kept(c.post(url, json={"delivery_sha256": run["delivery_sha256"]}))
        out["accept_again"] = kept(c.post(url, json={"delivery_sha256": run["delivery_sha256"]}))
        out["cascade_runs_accepted"] = kept(c.get("/api/v1/swarm/cascade/runs"))

    real_runs = SW._load_runs

    def _fails_inside(*a, **k):
        raise RuntimeError("W1063 capture: the run list's read made to fail inside the route")
    SW._load_runs = _fails_inside
    try:
        out["runs_failed"] = kept(c.get("/api/v1/swarm/runs"))
    finally:
        SW._load_runs = real_runs
    import agentic_core.config as CFG
    real_rr = CFG.read_json_reported
    CFG.read_json_reported = _fails_inside
    try:
        out["cascade_runs_failed"] = kept(c.get("/api/v1/swarm/cascade/runs"))
    finally:
        CFG.read_json_reported = real_rr

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
for k, v in out.items():
    if isinstance(v, dict) and "status" in v:
        print(k, v["status"], json.dumps(v["body"])[:240])
    else:
        print(k, json.dumps(v)[:200])
