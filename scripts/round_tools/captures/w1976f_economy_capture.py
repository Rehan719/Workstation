"""Capture VSBEconomy.held.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976f_economy_capture.py TREE OUT).

W1976f (F06, part 6): the VSB Economy page on a made-up entity when a cycle and a payout are held for a person's
decision, and when the payout requests cannot be read. A fresh store with no model, the heartbeat stopped as the suite
does. A made-up entity is established through Genesis; every cycle here is a simulation whose share is never paid, so,
as test_pay_ plants one, 100 WST is accrued to its account through the module's own writer as not simulated, under the
owner its record names. As w1125_capture.py does, every read the page makes on opening the entity is kept; then, each
as the page sends it:
  payout         a made-up payout request of 40 WST, which the payout gate holds at Change Control (every payout is);
  cycle_held     a cycle on a revenue twice the economy's materiality line, held for the Owner's own decision;
and the owner payments read after each, and once more with the Change Control list made to fail in this capture's own
process (as the guards break a store), so the payout requests could not be read. Virtual WST; nothing real moves; no
switch is given a value."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976feco_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.api import change_control as cca   # noqa: E402
from agentic_core.economy import governance as gv    # noqa: E402
from agentic_core.economy import owner_payments as op  # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402


def kept(r, ask=None):
    try:
        body = r.json()
    except ValueError:
        body = None
    return ({"request": ask} if ask is not None else {}) | {"status": r.status_code, "body": body}


E = "waqf_ltd_hybrid"


def opening(V):
    return ["/api/v1/economy/entity-types", "/api/v1/economy/living-vsbs",
           f"/api/v1/economy/owner-payments?vsb_id={V}", f"/api/v1/economy/board-pack?vsb_id={V}&entity_type={E}",
           f"/api/v1/economy/waterfall?vsb_id={V}&entity_type={E}", f"/api/v1/economy/ventures/portfolio?vsb_id={V}",
           f"/api/v1/economy/ventures/candidates?vsb_id={V}&top=5", f"/api/v1/economy/transfers/open?from_vsb={V}",
           f"/api/v1/economy/transfers/intake-sources?vsb_id={V}", "/api/v1/economy/charity/directives",
           "/api/v1/economy/charity/candidates?top=12", "/api/v1/economy/contracts"]


out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    est = c.post("/api/v1/genesis/establish", json={"problem": "W1976f made up: a community fridge for one street",
                                                   "name": "W1976f Community Fridge", "ship_output": False})
    assert est.status_code == 200, est.text[:300]
    V = est.json()["vsb_id"]
    out["vsb_id"] = V
    PAY = f"/api/v1/economy/owner-payments?vsb_id={V}"
    PACK = f"/api/v1/economy/board-pack?vsb_id={V}&entity_type={E}"
    owner = (op._registry_owner(V) or {}).get("owner")
    assert owner, "the entity's record names no owner"
    op.accrue(V, 100.0, owner, memo="W1976f made-up accrual", simulated=False)
    out["opening"] = {p: kept(c.get(p)) for p in opening(V)}
    ask = {"vsb_id": V, "amount": 40}
    out["payout"] = kept(c.post("/api/v1/economy/owner-payments/payout", json=ask), ask)
    out["after_payout"] = {PAY: kept(c.get(PAY))}
    ask = {"vsb_id": V, "entity_type": E, "revenue": int(gv.MATERIALITY_WST * 2), "costs": 1000}
    out["cycle_held"] = kept(c.post("/api/v1/economy/cycle", json=ask), ask)
    out["after_cycle"] = {p: kept(c.get(p)) for p in (PAY, PACK)}
    real = cca._list_changes

    def _boom(*_a, **_k):
        raise OSError("W1976f made-up failure of the change records' list")
    cca._list_changes = _boom
    try:
        out["pay_unread"] = kept(c.get(PAY))
    finally:
        cca._list_changes = real

assert out["payout"]["status"] == 200 and out["payout"]["body"].get("status") == "held", out["payout"]
assert [q["state"] for q in out["after_payout"][PAY]["body"]["payout_requests"]] == ["held"], out["after_payout"]
held = out["cycle_held"]["body"]
assert out["cycle_held"]["status"] == 200 and held["cycle"] is None and held["governance"]["status"] == "held_for_change_control", held
assert out["pay_unread"]["body"]["payout_requests"] is None, out["pay_unread"]["body"].get("payout_requests_basis")
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("payout:", json.dumps(out["payout"]["body"])[:200], "| held:", json.dumps(held["governance"])[:160])
