"""Capture VSBCockpit.deliverables.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1050_capture.py TREE OUT).

The cockpit's deliverables tab lists an entity's outputs and produces one from a brief. An entity is established
through Genesis, the one door, for a made-up problem (the heartbeat stopped, as the suite does; no model installed),
and every GET the cockpit makes on opening it is kept as its route answered, the deliverables list among them. Kept
too: one deliverable produced from a made-up brief as the tab asks for it, the list read again after it, and the
list route's own 500 when its read fails inside. Each answer is kept as {status, body}, keyed by the path and query
the cockpit asks."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1050cap_")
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

    r = c.post("/api/v1/genesis/establish", json={"problem": "W1050 made up: a seed exchange kept by a village hall",
                                                  "ship_output": False, "name": "W1050 Seed Exchange"})
    assert r.status_code == 200, (r.status_code, r.text[:300])
    vid = r.json()["vsb_id"]
    out["vsb_id"] = vid
    for p in ["/api/v1/vsb", "/api/v1/mgmt/standards", "/api/v1/bto/components", "/api/v1/deliverables/output-formats",
              f"/api/v1/vsb/{vid}", f"/api/v1/business-plan?scope={vid}", f"/api/v1/economy/ledger/{vid}",
              f"/api/v1/vsb/{vid}/repo", f"/api/v1/vsb/{vid}/repo/ship", "/api/v1/economy/living-vsbs",
              f"/api/v1/deliverables?vsb_id={vid}"]:
        out["answers"][p] = kept(c.get(p))

    ask = {"type": "report", "brief": "W1050 made up: how the seed exchange records what each member brings and takes",
           "vsb_id": vid}
    out["ask"] = ask
    out["produced"] = kept(c.post("/api/v1/deliverables/produce", json=ask))
    out["after"] = kept(c.get(f"/api/v1/deliverables?vsb_id={vid}"))

    import agentic_core.api.deliverables as DLV
    real = DLV._load

    def _fails_inside():
        raise RuntimeError("W1050 capture: the deliverables' read made to fail inside the route")
    DLV._load = _fails_inside
    try:
        out["list_failed"] = kept(c.get(f"/api/v1/deliverables?vsb_id={vid}"))
    finally:
        DLV._load = real

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("vsb_id", vid)
for p, a in out["answers"].items():
    print(a["status"], p, "|", json.dumps(a["body"])[:110])
pb = out["produced"]["body"] or {}
print("produced", out["produced"]["status"], {k: pb.get(k) for k in ("id", "type", "title", "vsb_id")}, str(pb.get("ai_provenance"))[:120])
print("after", out["after"]["status"], [(x.get("id"), x.get("title"), x.get("served_by")) for x in (out["after"]["body"] or {}).get("deliverables", [])])
print("list_failed", out["list_failed"]["status"], json.dumps(out["list_failed"]["body"])[:200])
