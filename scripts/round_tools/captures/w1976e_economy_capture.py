"""Capture VSBEconomy.stores.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976e_economy_capture.py TREE OUT).

W1976e (F06, part 5): what the living entities' route answers the VSB Economy page when one of its two stores cannot
be read whole (W472's way of breaking a store: a valid store given a torn tail), on a fresh store with no model
installed (the heartbeat stopped, as the suite does). One made-up entity is registered and screened first, so both
stores exist:
  roster_torn    GET /api/v1/economy/living-vsbs, the living roster torn
  history_torn   GET /api/v1/economy/living-vsbs, the roster whole again and the compliance history torn
  cycle_accrual_failed   POST /api/v1/economy/cycle on the apex with the page's own defaults (the request the fee
                 capture, w1125_capture.py, recorded), after one cycle wrote the owner-payments store and the store was
                 then given a torn tail: the cycle distributes and its owner share is not recorded (W465)
No switch is given a value; no model is asked."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976ecap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
import pathlib                                       # noqa: E402
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.economy import living_vsbs as lv   # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

LIVING = "/api/v1/economy/living-vsbs"
out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    lv.register("w1976e-made-up-co", "W1976e Made-up Co", "waqf_ltd_hybrid", "care", "w1976e capture")
    assert hb.screen_living_vsb("w1976e-made-up-co")["overall"] in ("pass", "review", "fail")
    for key, store in (("roster_torn", lv._STORE), ("history_torn", lv._HISTORY)):
        p = pathlib.Path(store)
        good = p.read_bytes()
        p.write_bytes(good + b"\n}}]torn")
        try:
            r = c.get(LIVING)
            assert r.status_code == 200, (key, r.status_code, r.text[:300])
            out[key] = {"status": 200, "body": r.json()}
        finally:
            p.write_bytes(good)
    from agentic_core.economy import owner_payments as op           # noqa: E402
    ask = {"vsb_id": "workstation-idbo", "entity_type": "waqf_ltd_hybrid", "revenue": 10000, "costs": 1000}
    first = c.post("/api/v1/economy/cycle", json=ask)
    assert first.status_code == 200 and first.json()["cycle"]["owner_accrual"]["accrued"] is True, first.text[:300]
    p = pathlib.Path(op._STORE)
    p.write_bytes(p.read_bytes() + b"\n}}]torn")
    r = c.post("/api/v1/economy/cycle", json=ask)
    assert r.status_code == 200, r.text[:300]
    out["cycle_accrual_failed"] = {"status": 200, "request": ask, "body": r.json()}
assert out["roster_torn"]["body"].get("roster_unavailable"), out["roster_torn"]
acc = out["cycle_accrual_failed"]["body"]["cycle"]["owner_accrual"]
assert acc["accrued"] is False and acc.get("error"), acc
assert out["history_torn"]["body"].get("history_unavailable"), out["history_torn"]
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("captured:", out["roster_torn"]["body"]["roster_unavailable"][:90], "|", out["history_torn"]["body"]["history_unavailable"][:90])
