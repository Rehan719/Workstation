"""Capture Support.claims.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976f_support_capture.py TREE OUT).

W1976f (F06, part 6): the Support page's satisfaction record before and after one made-up rating (W584: not measured
until a person gives one, then the mean of what was given), and its claims panel before and after a made-up claim is
raised against a deliverable (W942): a made-up entity is established through Genesis (the heartbeat stopped, no model
installed), one report deliverable produced for it, the claims and deliverables read, the claim raised as the panel
sends it, and both read again. The other reads the page makes on opening are kept as they answered. Sign-in off (the
install's defaults; no switch is given a value)."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976fsup_")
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


S = "/api/v1/support"
out = {"before": {}, "after": {}}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    for p in (f"{S}/sla", f"{S}/satisfaction", f"{S}/tickets", f"{S}/where-help-is", f"{S}/claims", "/api/v1/deliverables"):
        out["before"][p] = kept(c.get(p))
    r = c.post("/api/v1/genesis/establish", json={"problem": "W1976f made up: a seed swap for a village allotment",
                                                  "ship_output": False, "name": "W1976f Seed Swap"})
    assert r.status_code == 200, (r.status_code, r.text[:300])
    vid = r.json()["vsb_id"]
    r = c.post("/api/v1/deliverables/produce", json={"vsb_id": vid, "type": "report", "title": "W1976f made-up report",
                                                     "brief": "W1976f a made-up report someone says is wrong"})
    assert r.status_code == 200, (r.status_code, r.text[:300])
    for p in (f"{S}/claims", "/api/v1/deliverables"):
        out["before"][p] = kept(c.get(p))
    did = out["before"]["/api/v1/deliverables"]["body"]["deliverables"][0]["id"]
    rate = {"rating": 4, "subject": "the platform"}
    out["rate"] = kept(c.post(f"{S}/satisfaction", json=rate), rate)
    claim = {"artefact_kind": "deliverable", "artefact_id": did, "what_is_wrong": "W1976f made up: the totals do not add up"}
    out["claim"] = kept(c.post(f"{S}/claims", json=claim), claim)
    for p in (f"{S}/satisfaction", f"{S}/claims", "/api/v1/deliverables"):
        out["after"][p] = kept(c.get(p))

assert out["before"][f"{S}/satisfaction"]["body"]["state"] == "not_measured", out["before"][f"{S}/satisfaction"]
assert out["rate"]["status"] == 200 and out["claim"]["status"] == 200, (out["rate"], out["claim"])
assert out["after"][f"{S}/satisfaction"]["body"]["state"] != "not_measured" and out["after"][f"{S}/claims"]["body"]["open"] == 1
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("claim:", json.dumps(out["claim"]["body"])[:200], "| sat:", json.dumps(out["after"][f"{S}/satisfaction"]["body"])[:200])
