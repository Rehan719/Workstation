"""W1125 - capture what the VSB Economy page reads around a cycle, now that a cycle takes the platform's fee (usage:
w1125_capture.py TREE OUT). A fresh isolated store with no model, the heartbeat stopped as the suite does. The page
runs a cycle only on a person's press, with its own defaults (10,000 WST in, 1,000 of costs) and the form it shows,
and after it reads the owner payments and the board pack again. Two cases, each kept as {status, body}:
  apex     the page as it opens, on the apex (workstation-idbo): its cycle, which pays no fee, and the two reads after;
  entity   a made-up registered entity (genesis, its default form, which distributes profit) opened by its id in the
           page's address: what the page reads on opening, its cycle (a fee of a quarter of the profit, posted), and
           the two reads after.
Virtual WST; nothing real moves."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1125cap_")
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


E = "waqf_ltd_hybrid"


def opening(v):
    return ["/api/v1/economy/entity-types", "/api/v1/economy/living-vsbs",
            f"/api/v1/economy/owner-payments?vsb_id={v}", f"/api/v1/economy/board-pack?vsb_id={v}&entity_type={E}",
            f"/api/v1/economy/waterfall?vsb_id={v}&entity_type={E}", f"/api/v1/economy/ventures/portfolio?vsb_id={v}",
            f"/api/v1/economy/ventures/candidates?vsb_id={v}&top=5", f"/api/v1/economy/transfers/open?from_vsb={v}",
            f"/api/v1/economy/transfers/intake-sources?vsb_id={v}", "/api/v1/economy/charity/directives",
            "/api/v1/economy/charity/candidates?top=12", "/api/v1/economy/contracts"]


def after(v):
    return [f"/api/v1/economy/owner-payments?vsb_id={v}", f"/api/v1/economy/board-pack?vsb_id={v}&entity_type={E}"]


out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    def case(v):
        got = {"vsb_id": v, "opening": {p: kept(c.get(p)) for p in opening(v)}}
        ask = {"vsb_id": v, "entity_type": E, "revenue": 10000, "costs": 1000}
        got["cycle"] = kept(c.post("/api/v1/economy/cycle", json=ask), ask)
        got["after"] = {p: kept(c.get(p)) for p in after(v)}
        return got

    out["apex"] = case("workstation-idbo")
    est = c.post("/api/v1/genesis/establish", json={"problem": "w1125 a made-up bakery for a village school",
                                                   "name": "W1125 Village Bakery", "ship_output": False})
    assert est.status_code == 200, est.text[:300]
    out["entity"] = case(est.json()["vsb_id"])

a, e = out["apex"]["cycle"], out["entity"]["cycle"]
assert a["status"] == 200 and e["status"] == 200, (a["status"], e["status"])
af, ef = a["body"]["cycle"]["platform_fee"], e["body"]["cycle"]["platform_fee"]
assert (af["fee_wst"], af["exempt"]) == (0.0, "apex"), af
assert (ef["profit_wst"], ef["fee_wst"], ef["split_base_wst"], ef["posted"]) == (7000.0, 1750.0, 5250.0, True), ef
pk = out["entity"]["after"][after(out["entity"]["vsb_id"])[1]]["body"]["profit_and_loss"]
assert pk["total_platform_fee_wst"] == 1750.0, pk
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("apex", af["basis"][:120])
print("entity", out["entity"]["vsb_id"], ef["basis"][:160])
print("pack", pk["total_platform_fee_wst"], pk["total_platform_fee_wst_basis"][:80])
