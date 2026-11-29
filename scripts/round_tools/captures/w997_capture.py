"""Capture ServiceContracts.fixture.json from the app's own routes, on a fresh isolated store (usage:
w997_capture.py TREE OUT).

The service contracts panel lists the contracts between two entities of this platform in virtual units and moves them
along: offer, accept, deliver, settle, or a withdrawal - the provider declines, the client cancels. Two made-up entity
records are written through the entity store's own writer (vsb._save_vsb; the spawn route is retired), then:
  contracts_empty   GET  /api/v1/economy/contracts                no contract
  offered           POST /api/v1/economy/contracts                one offer between them
  contracts         GET  /api/v1/economy/contracts                that offer
  cancelled         POST /api/v1/economy/contracts/{id}/cancel    the client cancels it
  offered_2         POST /api/v1/economy/contracts                a second offer
  declined          POST /api/v1/economy/contracts/{id}/decline   the provider declines it
  offer_refused     POST /api/v1/economy/contracts                an entity offered a contract with itself
A refusal is kept as {status, body}. Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w997cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.api import vsb as V                # noqa: E402

A, B = "vsb-w997-client", "vsb-w997-provider"
for vid, name in ((A, "W997 made-up bakery"), (B, "W997 made-up delivery cooperative")):
    V._save_vsb({"vsb_id": vid, "name": name, "owner_id": "default", "domain": "enterprise",
                 "challenge": f"{name} - made up for a capture"})

out = {"entities": [{"vsb_id": A, "name": "W997 made-up bakery"}, {"vsb_id": B, "name": "W997 made-up delivery cooperative"}]}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    def ok(r, code=200):
        assert r.status_code == code, (r.request.method, r.request.url, r.status_code, r.text[:300])
        return r.json()

    out["contracts_empty"] = ok(c.get("/api/v1/economy/contracts"))
    out["offered"] = ok(c.post("/api/v1/economy/contracts", json={
        "client_vsb": A, "provider_vsb": B, "brief": "W997 made-up: deliver forty loaves each morning", "price_wst": 120}))
    out["contracts"] = ok(c.get("/api/v1/economy/contracts"))
    out["cancelled"] = ok(c.post(f"/api/v1/economy/contracts/{out['offered']['id']}/cancel"))
    out["offered_2"] = ok(c.post("/api/v1/economy/contracts", json={
        "client_vsb": A, "provider_vsb": B, "brief": "W997 made-up: a weekly order of flour", "price_wst": 80}))
    out["declined"] = ok(c.post(f"/api/v1/economy/contracts/{out['offered_2']['id']}/decline"))
    r = c.post("/api/v1/economy/contracts", json={"client_vsb": A, "provider_vsb": A, "brief": "W997 itself", "price_wst": 10})
    assert r.status_code == 400, (r.status_code, r.text[:200])
    out["offer_refused"] = {"status": r.status_code, "body": r.json()}

assert out["cancelled"]["withdrawn"]["by"] == "client" and out["declined"]["withdrawn"]["by"] == "provider", out["cancelled"]
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured: offered {out['offered']['id']} -> {out['cancelled']['status']} by {out['cancelled']['withdrawn']['by']}; "
      f"second -> {out['declined']['status']} by {out['declined']['withdrawn']['by']}; refused {out['offer_refused']}; "
      f"{os.path.getsize(OUT)} bytes")
