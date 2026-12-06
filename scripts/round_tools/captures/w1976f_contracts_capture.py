"""Capture ServiceContracts.lifecycle.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976f_contracts_capture.py TREE OUT).

W1976f (F06, part 6): the service contracts list in the states W502 and W672 name, on a fresh store with no model
installed (the heartbeat stopped, as the suite does). Two made-up entities are established through Genesis (a client
and a provider); three made-up contracts are offered between them, as the panel offers one:
  - one is accepted and delivered (the provider's cascade runs on the floor); while its delivery runs, the contract
    list is read through the list route's own handler (a delivery is in progress then), and after it, the delivery
    says no KPI check was made (W672);
  - one is accepted and then cancelled by the client (withdrawn from accepted);
  - one stays offered.
The list read after is kept, as {status, body}, and the one read during the delivery. Virtual WST; nothing real moves;
no switch is given a value."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976fcon_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.api import economy as eco          # noqa: E402
from agentic_core.api import swarm as sw             # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402


def kept(r, ask=None):
    try:
        body = r.json()
    except ValueError:
        body = None
    return ({"request": ask} if ask is not None else {}) | {"status": r.status_code, "body": body}


out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    def est(name):
        r = c.post("/api/v1/genesis/establish", json={"problem": f"W1976f made up: {name}", "ship_output": False, "name": name})
        assert r.status_code == 200, r.text[:300]
        return {"vsb_id": r.json()["vsb_id"], "name": name}

    out["entities"] = [est("W1976f Client Bakery"), est("W1976f Provider Studio")]
    a, b = out["entities"][0]["vsb_id"], out["entities"][1]["vsb_id"]

    def offer(brief):
        ask = {"client_vsb": a, "provider_vsb": b, "brief": brief, "price_wst": 12.0}
        r = c.post("/api/v1/economy/contracts", json=ask)
        assert r.status_code == 200, r.text[:300]
        return r.json()["id"]

    delivered, cancelled, _offered = (offer("W1976f made up: a menu card design"), offer("W1976f made up: a delivery rota"),
                                      offer("W1976f made up: a price list"))
    for cid in (delivered, cancelled):
        assert c.post(f"/api/v1/economy/contracts/{cid}/accept").status_code == 200
    out["cancelled"] = kept(c.post(f"/api/v1/economy/contracts/{cancelled}/cancel"))
    real = sw.cascade_orchestration

    async def _while_delivering(req, *a, **k):
        out["during"] = {"status": 200, "body": await eco.list_contracts(vsb_id=None, user=None)}
        return await real(req, *a, **k)
    sw.cascade_orchestration = _while_delivering
    try:
        out["delivered"] = kept(c.post(f"/api/v1/economy/contracts/{delivered}/deliver"))
    finally:
        sw.cascade_orchestration = real
    out["contracts"] = kept(c.get("/api/v1/economy/contracts"))
    out["delivered_id"], out["cancelled_id"] = delivered, cancelled

rows = {x["id"]: x for x in out["contracts"]["body"]["contracts"]}
during = {x["id"]: x for x in out["during"]["body"]["contracts"]}
assert out["delivered"]["status"] == 200 and rows[delivered]["delivery"]["kpi_gate"]["applied"] is False, out["delivered"]["status"]
assert during[delivered].get("delivering", {}).get("since") and "delivering" not in rows[delivered], during[delivered]
assert rows[cancelled]["withdrawn"]["from_status"] == "accepted", rows[cancelled]
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False, default=str) + "\n")
print("withdrawn:", rows[cancelled]["withdrawn"], "| kpi:", rows[delivered]["delivery"]["kpi_gate"]["basis"][:120])
