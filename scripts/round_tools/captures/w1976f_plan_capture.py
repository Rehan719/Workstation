"""Capture BusinessPlan.generated.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976f_plan_capture.py TREE OUT).

W1976f (F06, part 6): the platform's Business Plan (scope workstation) generated on the deterministic floor and an
objective's decision tree orchestrated, on a fresh store with no model installed (the heartbeat stopped, as the suite
does). Each as the page sends it: the plan and its cadence read on opening; Generate with the Chief (the route says why
nothing was written when only the floor served, W471/W671); the plan read again (its fields pending the owned model);
one made-up objective added; its decision tree orchestrated (W490: what composed the nodes); and the plan read again.
Kept as {status, body}. No switch is given a value."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976fplan_")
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


PLAN, CAD = "/api/v1/business-plan?scope=workstation", "/api/v1/organism/cadence?scope=workstation"
out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    out["plan"] = kept(c.get(PLAN))
    out["cadence"] = kept(c.get(CAD))
    ask = {"scope": "workstation"}
    out["generated"] = kept(c.post("/api/v1/business-plan/generate", json=ask), ask)
    out["plan_generated"] = kept(c.get(PLAN))
    ask = {"scope": "workstation", "title": "W1976f made up: two volunteers use the rota weekly", "kpi": "two volunteers, four weeks",
           "timeline": "Q1 2027"}
    out["objective"] = kept(c.post("/api/v1/business-plan/objective", json=ask), ask)
    oid = out["objective"]["body"]["id"]
    ask = {"scope": "workstation"}
    out["orchestrated"] = kept(c.post(f"/api/v1/business-plan/objective/{oid}/orchestrate", json=ask), ask)
    out["plan_after"] = kept(c.get(PLAN))

assert out["generated"]["status"] == 200 and out["generated"]["body"].get("reason"), out["generated"]
assert out["plan_generated"]["body"]["provenance"]["body_pending"], out["plan_generated"]["body"].get("provenance")
assert out["orchestrated"]["status"] == 200 and (out["orchestrated"]["body"].get("tree") or {}).get("nodes"), str(out["orchestrated"])[:300]
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("reason:", out["generated"]["body"]["reason"][:200], "| pending:", out["plan_generated"]["body"]["provenance"]["body_pending"],
      "|", os.path.getsize(OUT), "bytes")
