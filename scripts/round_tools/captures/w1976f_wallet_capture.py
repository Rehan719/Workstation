"""Capture Wallet.requests.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976f_wallet_capture.py TREE OUT).

W1976f (F06, part 6): the Wallet's allocation requests and portfolio in the states FU-794, W672 and W577 name, on a
fresh store with no model installed (the heartbeat stopped, as the suite does). A made-up project is created (a
recipient the fund knows); a made-up allocation of 100 WST is requested as the Wallet's form sends it, and held at
Change Control (every allocation is); it is then decided by the install's one person (sign-in off: the administrator's
explicit decision, as test_fu794_ decides its own) and requested again, which applies it; the fund's status and the
portfolio are read after each. Then the fund store is given a torn tail, as W577 breaks a store, and the portfolio read
again. Kept as {status, body}. Virtual WST; nothing real moves; no switch is given a value."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976fwal_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.api import capital_fund as cf      # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402


def kept(r, ask=None):
    try:
        body = r.json()
    except ValueError:
        body = None
    return ({"request": ask} if ask is not None else {}) | {"status": r.status_code, "body": body}


ST, PF = "/api/v1/fund/status", "/api/v1/fund/portfolio"
out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    p = c.post("/api/v1/projects/", json={"title": "W1976f made up: a seed library", "description": "a made-up recipient"})
    assert p.status_code == 201, p.text[:300]
    ask = {"project_id": p.json()["id"], "project_name": "W1976f made up: a seed library", "amount": 100,
           "purpose": "W1976f made up: shelving"}
    out["opening"] = {ST: kept(c.get(ST)), PF: kept(c.get(PF))}
    out["held"] = kept(c.post("/api/v1/fund/allocate", json=ask), ask)
    out["after_held"] = {ST: kept(c.get(ST)), PF: kept(c.get(PF))}
    cid = out["held"]["body"]["cca_id"]
    decide = {"override_decision": "approved", "admin_decision_for_critical": True, "reviewer_notes": "W1976f made up"}
    out["decided"] = kept(c.post(f"/api/v1/cca/{cid}/review", json=decide), decide)
    out["applied"] = kept(c.post("/api/v1/fund/allocate", json=ask), ask)
    out["after_applied"] = {ST: kept(c.get(ST)), PF: kept(c.get(PF))}
    raw = open(cf._FUND_STORE, encoding="utf-8").read()
    with open(cf._FUND_STORE, "w", encoding="utf-8") as f:
        f.write(raw + "\n{torn")
    out["torn"] = {ST: kept(c.get(ST)), PF: kept(c.get(PF))}

reqs = out["after_held"][PF]["body"]["allocation_requests"]
assert out["held"]["status"] == 200 and [r["state"] for r in reqs] == ["held"], (out["held"], reqs)
assert out["applied"]["status"] == 200 and out["applied"]["body"].get("applied") is True, out["applied"]
allocs = out["after_applied"][PF]["body"]["allocations"]
assert allocs and allocs[-1].get("governance", {}).get("basis"), allocs[-1:]
assert out["torn"][PF]["body"].get("allocations_are_incomplete") is True, out["torn"][PF]
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("held:", reqs[0]["state_label"][:100], "| governance:", allocs[-1]["governance"]["basis"][:120])
