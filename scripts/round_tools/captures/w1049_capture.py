"""Capture VSBCockpit.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1049_capture.py TREE OUT).

The cockpit lists the entities, opens one, and reads its record, business plan, ledger, repository, shipped body,
living roster and deliverables, with the standards, transformation components and output formats beside them. An
entity is established through Genesis, the one door, for a made-up problem (the heartbeat stopped, as the suite does;
no model installed), and every GET the cockpit makes on opening it is kept as its route answered. Kept too: the list
route's own 500 when its read fails inside, and the shipped body's own 500 when its manifest cannot be read (a
manifest written unreadable in this capture's store). Nothing else is posted. Each answer is kept as {status, body},
keyed by the path and query the cockpit asks."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1049cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
import agentic_core.api.vsb as VSB                    # noqa: E402


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


out = {"answers": {}}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    r = c.post("/api/v1/genesis/establish", json={"problem": "W1049 made up: a tool library run by one street's neighbours",
                                                  "ship_output": False, "name": "W1049 Tool Library"})
    assert r.status_code == 200, (r.status_code, r.text[:300])
    vid = r.json()["vsb_id"]
    out["vsb_id"] = vid
    for p in ["/api/v1/vsb", "/api/v1/mgmt/standards", "/api/v1/bto/components", "/api/v1/deliverables/output-formats",
              f"/api/v1/vsb/{vid}", f"/api/v1/business-plan?scope={vid}", f"/api/v1/economy/ledger/{vid}",
              f"/api/v1/vsb/{vid}/repo", f"/api/v1/vsb/{vid}/repo/ship", "/api/v1/economy/living-vsbs",
              f"/api/v1/deliverables?vsb_id={vid}"]:
        out["answers"][p] = kept(c.get(p))

    real = VSB._list_vsbs

    def _fails_inside():
        raise RuntimeError("W1049 capture: the entity list's read made to fail inside the route")
    VSB._list_vsbs = _fails_inside
    try:
        out["list_failed"] = kept(c.get("/api/v1/vsb"))
    finally:
        VSB._list_vsbs = real

    #  a shipped manifest that cannot be read, written in this capture's own store, and taken away again
    ship = VSB._REPO_STORE / f"{vid}.ship.json"
    ship.parent.mkdir(parents=True, exist_ok=True)
    ship.write_text("{ W1049 capture: a manifest that is not JSON", encoding="utf-8")
    try:
        out["ship_failed"] = kept(c.get(f"/api/v1/vsb/{vid}/repo/ship"))
    finally:
        ship.unlink()

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("vsb_id", vid)
for p, a in out["answers"].items():
    print(a["status"], p, "|", json.dumps(a["body"])[:110])
print("list_failed", out["list_failed"]["status"], json.dumps(out["list_failed"]["body"])[:200])
print("ship_failed", out["ship_failed"]["status"], json.dumps(out["ship_failed"]["body"])[:200])
