"""W1787 - capture what the Living Marketplace reads of listings made from an entity's deliverables (usage:
w1787_capture.py TREE OUT). A fresh isolated store with no model, the heartbeat stopped as the suite does, sign-in off
(the Owner's own install): a made-up entity with two deliverables, one with a declared cost of 60 WST and one with
none, listed from the entity. Each answer is kept as {url, status, body}:
  listings          GET /api/v1/marketplace/listings                  the grid: the priced one read at 100 WST, the
                                                                      other "not priced: its cost is not declared"
  priced_detail     GET /api/v1/marketplace/listings/{priced id}      the drawer's read of the priced one
  unpriced_detail   GET /api/v1/marketplace/listings/{unpriced id}    the drawer's read of the other
  hand_price        PATCH /api/v1/marketplace/listings/{priced id}    a hand price refused 409, naming the rule
Nothing is bought: the capture posts no purchase, so no ledger moves."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1787cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.api import business_plan as bp     # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402


def kept(url, r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"url": url, "status": r.status_code, "body": body}


out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    e = c.post("/api/v1/genesis/establish", json={"problem": "W1787 a made-up print shop", "name": "W1787 Print Shop",
                                                   "ship_output": False, "entity_type": "ltd"})
    assert e.status_code == 200, e.text[:300]
    vid = e.json()["vsb_id"]
    plan = bp._load(vid)
    plan["objectives"] = [{"title": "W1787 sell one made-up print", "kpi": "one sale in a month"}]
    bp._save(plan)
    ids = []
    for title in ("W1787 Poster", "W1787 Flyer"):
        r = c.post("/api/v1/deliverables/produce", json={"type": "report", "title": title, "vsb_id": vid,
                                                         "brief": "a made-up print", "content": "# made up",
                                                         "source_served_by": "w1787-capture"})
        assert r.status_code == 200, r.text[:300]
        ids.append(r.json()["id"])
    r = c.post("/api/v1/economy/deliverable-cost", json={"vsb_id": vid, "deliverable_id": ids[0], "cost_wst": 60,
                                                         "made_of": "two hours of made-up work"})
    assert r.status_code == 200, r.text[:300]
    r = c.post(f"/api/v1/marketplace/listings/from-entity/{vid}")
    assert r.status_code == 200 and r.json()["listed_count"] == 2, r.text[:300]
    out["listings"] = kept("/api/v1/marketplace/listings", c.get("/api/v1/marketplace/listings"))
    by = {x["source_deliverable_id"]: x["id"] for x in out["listings"]["body"] if x.get("source_deliverable_id")}
    for key, did in (("priced_detail", ids[0]), ("unpriced_detail", ids[1])):
        url = f"/api/v1/marketplace/listings/{by[did]}"
        out[key] = kept(url, c.get(url))
    url = f"/api/v1/marketplace/listings/{by[ids[0]]}"
    out["hand_price"] = kept(url, c.patch(url, json={"price_wst": 5}))
assert [out[k]["status"] for k in ("listings", "priced_detail", "unpriced_detail", "hand_price")] == [200, 200, 200, 409]
assert out["priced_detail"]["body"]["price_wst"] == 100.0 and out["unpriced_detail"]["body"]["priced"] is False
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print({k: v["status"] for k, v in out.items()})
