"""Capture TransformationDashboard.fixture.json from the app's own routes, on a fresh isolated store (usage:
w987_capture.py TREE OUT).

What the Transformation Dashboard reads and does, and what it is answered:
  picture          GET  /api/v1/transformation                    the vision, the pillars' checks, the plan
  runs_empty       GET  /api/v1/transformation/orchestrate/runs   no run recorded yet
  orchestrate      POST /api/v1/transformation/orchestrate        one cascade, scope 'workstation'
  runs             GET  /api/v1/transformation/orchestrate/runs   that run, and a run record that cannot be parsed
  assess           POST /api/v1/transformation/assess             the deterministic floor (AI_DISABLE_LOCAL=1)
  tick             POST /api/v1/transformation/tick
  followups        GET  /api/v1/plan/followups                    the register and the plan as this tree holds them
  followups_unavailable                                           the same, with the delivery prompt not readable
                                                                  (as in the runtime image, which ships no docs)
The register's lists are cut to their first two entries (schedule: two slots of two rows; the closed rows, which
the page does not read, were 2.5 MB) so the fixture stays small; every field the page reads is kept as the route answered it, counts included. The unparseable run record is
written by this capture into the isolated store's runs folder: half a JSON object, as a write that was cut off
leaves one. Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w987cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core import plan_followups as fu        # noqa: E402
from agentic_core.api import transformation_orchestration as TO   # noqa: E402


def cut(f):
    """the register's answer with its lists cut to two entries; every field kept"""
    f = json.loads(json.dumps(f))
    f["schedule"] = [{**s, "items": s["items"][:2]} for s in f.get("schedule", [])[:2]]
    for k in ("unscheduled", "awaiting_owner"):
        if k in f:
            f[k] = f[k][:2]
    if "plan" in f and isinstance(f["plan"], dict):
        f["plan"]["open_items"] = f["plan"].get("open_items", [])[:2]
    if isinstance(f.get("bundles"), dict):
        f["bundles"]["bundles"] = f["bundles"].get("bundles", [])[:2]
    if isinstance(f.get("batches"), dict):
        f["batches"]["batches"] = f["batches"].get("batches", [])[:2]
    f.pop("routes", None)
    if isinstance(f.get("closed"), list):
        f["closed"] = f["closed"][:2]   # 2.5 MB of closed rows, which the page does not read
    if isinstance(f.get("integrity"), dict):
        f["integrity"]["problems"] = f["integrity"].get("problems", [])[:2]
    return f


out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    def ok(r, code=200):
        assert r.status_code == code, (r.request.method, r.request.url, r.status_code, r.text[:300])
        return r.json()

    out["picture"] = ok(c.get("/api/v1/transformation"))
    out["runs_empty"] = ok(c.get("/api/v1/transformation/orchestrate/runs"))
    out["orchestrate"] = ok(c.post("/api/v1/transformation/orchestrate", json={"scope": "workstation"}))
    TO._RUNS.mkdir(parents=True, exist_ok=True)
    (TO._RUNS / "w987-cut-off.json").write_text('{"transformation_id": "w987-cut-off", "scope": "work', encoding="utf-8")
    out["runs"] = ok(c.get("/api/v1/transformation/orchestrate/runs"))
    out["assess"] = ok(c.post("/api/v1/transformation/assess"))
    out["tick"] = ok(c.post("/api/v1/transformation/tick"))
    out["followups"] = cut(ok(c.get("/api/v1/plan/followups")))
    _prompt = fu.PROMPT
    fu.PROMPT = fu.ROOT / "docs" / "w987-not-shipped.md"
    try:
        out["followups_unavailable"] = ok(c.get("/api/v1/plan/followups"))
    finally:
        fu.PROMPT = _prompt

p, r = out["picture"], out["runs"]
assert out["runs_empty"]["runs"] == [] and len(r["runs"]) == 1, r
assert out["followups"]["available"] is True and out["followups_unavailable"]["available"] is False
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured: overall {p['realisation']['overall_realisation']}, {len(p['realisation']['pillars'])} pillars, "
      f"runs {r.get('total')} (+{r.get('unreadable', 'no count of')} unreadable), validated "
      f"{out['orchestrate']['validation']['validated']}; {os.path.getsize(OUT)} bytes")
