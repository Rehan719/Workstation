"""W1139 - capture VSBCockpit.fee.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1139_capture.py TREE OUT).

The cockpit opens an entity and, on its economy tab, runs a cycle on the revenue a person types, then reads the
ledger again. An entity is established through Genesis, the one door, for a made-up problem (the heartbeat stopped,
as the suite does; no model installed). Kept as {status, body}, keyed by the path the cockpit asks: every GET it
makes on opening the entity; the cycle the cockpit posts ({vsb_id, revenue}, as runCycle sends it), with what it was
asked; and the ledger read after. Virtual WST; nothing real moves."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1139cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402


def kept(r, ask=None):
    try:
        body = r.json()
    except ValueError:
        body = None
    return ({"request": ask} if ask is not None else {}) | {"status": r.status_code, "body": body}


out = {"answers": {}}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    r = c.post("/api/v1/genesis/establish", json={"problem": "W1139 made up: a repair cafe for a market town's kettles",
                                                  "ship_output": False, "name": "W1139 Repair Cafe"})
    assert r.status_code == 200, (r.status_code, r.text[:300])
    vid = r.json()["vsb_id"]
    out["vsb_id"] = vid
    for p in ["/api/v1/vsb", "/api/v1/mgmt/standards", "/api/v1/bto/components", "/api/v1/deliverables/output-formats",
              f"/api/v1/vsb/{vid}", f"/api/v1/business-plan?scope={vid}", f"/api/v1/economy/ledger/{vid}",
              f"/api/v1/vsb/{vid}/repo", f"/api/v1/vsb/{vid}/repo/ship", "/api/v1/economy/living-vsbs",
              f"/api/v1/deliverables?vsb_id={vid}"]:
        out["answers"][p] = kept(c.get(p))
    ask = {"vsb_id": vid, "revenue": 10000}
    out["cycle"] = kept(c.post("/api/v1/economy/cycle", json=ask), ask)
    out["ledger_after"] = kept(c.get(f"/api/v1/economy/ledger/{vid}"))

cyc = out["cycle"]
assert cyc["status"] == 200 and cyc["body"].get("cycle"), (cyc["status"], json.dumps(cyc["body"])[:400])
fee = cyc["body"]["cycle"]["platform_fee"]
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("vsb_id", vid)
print("cycle keys", sorted(cyc["body"]["cycle"].keys()))
print("platform_fee", json.dumps(fee)[:600])
print("split_base_wst", cyc["body"]["cycle"].get("split_base_wst"), "distributable", cyc["body"]["cycle"].get("distributable_profit"))
