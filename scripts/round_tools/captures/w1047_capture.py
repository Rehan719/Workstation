"""Capture VSBEconomy.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1047_capture.py TREE OUT).

The VSB Economy page reads, on opening, the entity forms, the living entities, the apex's owner payments, its board
pack and its waterfall; its panels read the ventures, the transfers, the charity directives and the service
contracts. Each GET is kept as the route answered it on a fresh store (the heartbeat stopped, as the suite does), and
the living entities' route's own 500 when its read fails inside. Nothing is posted: no cycle is run, no period closed,
no payout requested. Each answer is kept as {status, body}, keyed by the path the page asks."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1047cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
import agentic_core.economy.living_vsbs as LV         # noqa: E402


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


V, E = "workstation-idbo", "waqf_ltd_hybrid"
PATHS = [
    "/api/v1/economy/entity-types",
    "/api/v1/economy/living-vsbs",
    f"/api/v1/economy/owner-payments?vsb_id={V}",
    f"/api/v1/economy/board-pack?vsb_id={V}&entity_type={E}",
    f"/api/v1/economy/waterfall?vsb_id={V}&entity_type={E}",
    f"/api/v1/economy/ventures/portfolio?vsb_id={V}",
    f"/api/v1/economy/ventures/candidates?vsb_id={V}&top=5",
    f"/api/v1/economy/transfers/open?from_vsb={V}",
    f"/api/v1/economy/transfers/intake-sources?vsb_id={V}",
    "/api/v1/economy/charity/directives",
    "/api/v1/economy/charity/candidates?top=12",
    "/api/v1/economy/contracts",
]
out = {"answers": {}}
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

    real = LV.list_living

    def _fails_inside():
        raise RuntimeError("W1047 capture: the living entities' read made to fail inside the route")
    LV.list_living = _fails_inside
    try:
        out["living_failed"] = kept(c.get("/api/v1/economy/living-vsbs"))
    finally:
        LV.list_living = real

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
for p, a in out["answers"].items():
    b = a["body"]
    print(a["status"], p, "|", (json.dumps(b)[:150] if b is not None else None))
print("living_failed", out["living_failed"]["status"], json.dumps(out["living_failed"]["body"])[:240])
