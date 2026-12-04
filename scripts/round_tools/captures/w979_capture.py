"""Capture ForgePipeline.fixture.json from the app's own routes, on a fresh isolated store (usage:
w979_capture.py TREE OUT).

What the Forge page reads, and what it is answered:
  resources       GET /api/v1/forge/resources: the stages a pipeline can be composed of, with the keys each declares
  run             POST /api/v1/forge/run for a made-up objective, three stages as the page sends them (the Petri Dish
                  carrying one configured key), on the floor: no model is installed here
  rerun           POST /api/v1/forge/runs/{run_id}/rerun of that run
  refused_run     the run route's refusal of a stage that does not exist (its status and body)
  refused_rerun   the rerun route's refusal of a run that does not exist (its status and body)
Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w979cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

OBJECTIVE = "w979 a made-up objective: a weekly bread delivery for one street, for the capture"
out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    r = c.get("/api/v1/forge/resources")
    assert r.status_code == 200, r.text[:300]
    out["resources"] = r.json()
    #  the body the page sends: each selected stage with the configuration typed for it
    body = {"objective": OBJECTIVE,
            "stages": [{"type": "petri_dish", "config": {"hypothesis": "a made-up hypothesis, for the capture"}},
                       {"type": "laboratory", "config": {}}, {"type": "factory", "config": {}}]}
    r = c.post("/api/v1/forge/run", json=body)
    assert r.status_code == 200, r.text[:300]
    out["run"] = r.json()
    r = c.post(f"/api/v1/forge/runs/{out['run']['run_id']}/rerun")
    assert r.status_code == 200, r.text[:300]
    out["rerun"] = r.json()
    r = c.post("/api/v1/forge/run", json={"objective": OBJECTIVE, "stages": [{"type": "w979-no-such-stage", "config": {}}]})
    assert r.status_code == 422, (r.status_code, r.text[:300])
    out["refused_run"] = {"status": r.status_code, "body": r.json()}
    r = c.post("/api/v1/forge/runs/w979-no-such-run/rerun")
    assert r.status_code == 404, (r.status_code, r.text[:300])
    out["refused_rerun"] = {"status": r.status_code, "body": r.json()}

run = out["run"]
assert run["ceo_served_by"] and run["integration_served_by"], (run.get("ceo_served_by"), run.get("integration_served_by"))
assert [s["resource"] for s in run["stage_outputs"]] == ["petri_dish", "laboratory", "factory"], run["stage_outputs"]
assert all(s["served_by"] and s["kind_basis"] for s in run["stage_outputs"]), run["stage_outputs"]
assert out["rerun"]["rerun_basis"], out["rerun"]
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured {len(out['resources']['resources'])} stages, a run of {len(run['stage_outputs'])} served by "
      f"{run['ai_provenance']['served_by']}, its rerun ({out['rerun']['rerun_basis']!r}) and two refusals; "
      f"{os.path.getsize(OUT)} bytes")
