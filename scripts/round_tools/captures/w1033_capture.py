"""Capture the fund's answers to an allocation request (usage: w1033_capture.py TREE OUT).

On a fresh isolated store with no model installed, the heartbeat stopped as the suite does: one made-up project made
as the projects hub makes one, an allocation requested for it (held at Change Control; nothing moves), and the
refusals the route gives: a recipient nothing knows, and an amount that is not positive. Every text is made up."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1033cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    p = c.post("/api/v1/projects/", json={"title": "W1033 made up: a bakery's second oven",
                                          "description": "W1033 made up: a second oven for the school's bread.",
                                          "realm": "general", "domain": "product"})
    assert p.status_code in (200, 201), p.text[:300]
    project = p.json()
    ask = {"project_id": project["id"], "project_name": project["title"], "amount": 1000,
           "purpose": "W1033 made up: the second oven's deposit"}
    held = c.post("/api/v1/fund/allocate", json=ask)
    assert held.status_code == 200, held.text[:300]
    unknown = c.post("/api/v1/fund/allocate", json={**ask, "project_id": "w1033-made-up-nothing"})
    negative = c.post("/api/v1/fund/allocate", json={**ask, "amount": -5})
    out = {"ask": ask, "held": held.json(),
           "unknown_refused": {"status": unknown.status_code, "body": unknown.json()},
           "amount_refused": {"status": negative.status_code, "body": negative.json()}}
json.dump(out, open(OUT, "w", encoding="utf-8"), indent=2, sort_keys=True)
print("held", out["held"]["status"], out["held"]["governance"]["basis"][:200])
print("unknown", out["unknown_refused"]["status"], str(out["unknown_refused"]["body"])[:200])
print("amount", out["amount_refused"]["status"], str(out["amount_refused"]["body"])[:200])
