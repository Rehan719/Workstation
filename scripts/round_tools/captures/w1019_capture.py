"""Capture what the business model dashboard draws (usage: w1019_capture.py TREE OUT).

The synthesis studio's simulation output is drawn by BusinessModelDashboard, from POST /api/v1/synthesis/generate
with output_type "simulation". Captured on a fresh isolated store, the heartbeat stopped as the suite does, three
ways, each the route's whole answer and the simulation it carries (its `content`, parsed as the studio does):
- floor: no model installed, so the floor serves and the route says no simulation came back;
- model: the gateway's call is stood in by a reply MADE UP for this capture, in the shape the route asks the model
  for, from a made-up local model name; everything after the call is the route's own;
- partial: the same, with a reply that leaves out the simulation results, so the route's own note says so.
The instruction and every figure are made up for this capture; no person's text, no real business."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1019cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.synthesis import api as sa         # noqa: E402

ASK = "W1019 made up: a delivery cooperative for village bakeries"
MODEL = "ollama:w1019-made-up"
FULL = {
    "title": "W1019 made up: a bakery delivery cooperative",
    "market_summary": "W1019 made up: twelve village bakeries share two vans and one booking line.",
    "projections": {"year_1": 180000, "year_3": 420000, "year_5": 760000},
    "roi_analysis": "W1019 made up: the vans pay back in the second year.",
    "sim_results": {
        "ese_adoption": {"early_adopter": {"revenue": 90000, "market_share": 0.04},
                         "fast_follower": {"revenue": 60000, "market_share": 0.03},
                         "laggard": {"revenue": 30000, "market_share": 0.01}},
        "aro_efficiency": {"resource_optimization_gain": 0.18},
        "bto_roadmap": {"implementation_speed_multiplier": 1.5, "milestone_confidence": 0.6},
        "drad_resilience": {"adaptation_latency_ms": 120},
    },
}
PARTIAL = {k: v for k, v in FULL.items() if k != "sim_results"}
_reply = {"text": ""}


async def _fake_query_meta(prompt, **_kw):
    return {"output": _reply["text"], "served_by": MODEL, "is_external": False}


def _ask(c):
    r = c.post("/api/v1/synthesis/generate", json={"content_ids": [], "output_type": "simulation",
                                                   "instructions": ASK})
    assert r.status_code == 200, r.text[:300]
    answer = r.json()
    return {"answer": answer, "simulation": json.loads(answer["content"])}


out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    out["floor"] = _ask(c)
    real = sa.gateway.query_meta
    sa.gateway.query_meta = _fake_query_meta
    try:
        _reply["text"] = json.dumps(FULL)
        out["model"] = _ask(c)
        _reply["text"] = "Here is the simulation:\n" + json.dumps(PARTIAL)
        out["partial"] = _ask(c)
    finally:
        sa.gateway.query_meta = real
for k, v in out.items():
    v["answer"].pop("output_id", None)       # a fresh id per run; the dashboard reads none of these
    v["answer"].pop("output_url", None)
json.dump(out, open(OUT, "w", encoding="utf-8"), indent=2, sort_keys=True)
for k, v in out.items():
    print(k, v["answer"]["served_by"], v["answer"]["is_external"], sorted(v["simulation"]))
