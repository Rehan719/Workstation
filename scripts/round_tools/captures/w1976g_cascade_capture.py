"""Capture SwarmIntelligence.development.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976g_cascade_capture.py TREE OUT).

W1976g (F06, part 7): a cascade that gives its tiers the development actions an earlier cycle set (W818: the hub's
appraisal heading says the action was given and that whether each tier acted on it is not assessed, with the run's
development_applied_basis). As w1063_capture.py asks it: one made-up entity established through Genesis (no model
installed; the heartbeat stopped, as the suite does), and every read the hub makes on opening. Then a first cascade for
a made-up mission scoped to that entity; in the capture's own process a made-up development action is written for each
tier it appraised, into the development store through the platform's own writer (atomic_write_json), as
test_w818_ writes them; then a second cascade for a made-up mission, which gives them. Kept: the opening reads, the ask
and the second cascade's answer. Sign-in off (no switch is given a value)."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976gcas_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient                          # noqa: E402
from agentic_core.app_mvp import app                               # noqa: E402
from agentic_core.organism import heartbeat as hb                  # noqa: E402
from agentic_core.config import atomic_write_json, data_path       # noqa: E402


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


AXIS = {"domain": "enterprise", "realm": "enterprise"}            # SwarmIntelligence's CASCADE_AXIS, as sent
CSUITE = ["CSO", "CFO", "CTO", "COO", "CLO"]                       # the hub's default selection
out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    r = c.post("/api/v1/genesis/establish", json={"problem": "W1976g made up: a repair cafe run by volunteers in a "
                                                              "library", "ship_output": False, "name": "W1976g Repair Cafe"})
    assert r.status_code == 200, (r.status_code, r.text[:300])
    vid = r.json()["vsb_id"]
    out["vsb_id"] = vid
    out["runs"] = kept(c.get("/api/v1/swarm/runs"))
    out["cascade_runs"] = kept(c.get("/api/v1/swarm/cascade/runs"))
    out["entities"] = kept(c.get("/api/v1/vsb"))
    out["plan"] = kept(c.get(f"/api/v1/business-plan?scope={vid}"))

    first = c.post("/api/v1/swarm/cascade", json={"mission": "W1976g made up: plan a first month of opening hours",
                                                  **AXIS, "csuite_roles": CSUITE, "scope": vid})
    assert first.status_code == 200, first.text[:300]
    first = first.json()
    store = data_path("tier_development.json")
    dev = json.loads(store.read_text(encoding="utf-8")) if store.exists() else {}
    for k in first["appraisals"]:
        dev[k] = {"action": f"W1976g made up: a development action for {k}", "run_id": first["run_id"],
                  "served_by": "native", "at": "2026-12-01T00:00:00Z"}
    atomic_write_json(store, dev)
    out["mission"] = "W1976g made up: plan a second month of opening hours"
    out["ask"] = {"mission": out["mission"], **AXIS, "csuite_roles": CSUITE, "scope": vid}
    out["cascade"] = kept(c.post("/api/v1/swarm/cascade", json=out["ask"]))
    out["appraised_first"] = sorted(first["appraisals"])

b = out["cascade"]["body"]
assert out["cascade"]["status"] == 200, str(b)[:300]
given = sorted(k for k in b["development_applied"] if k != "not_persisted")
assert given == out["appraised_first"], (given, out["appraised_first"])
assert "was given" in b["development_applied_basis"] and "NOT assessed" in b["development_applied_basis"], b["development_applied_basis"]
open(OUT, "w", encoding="utf-8", newline="\n").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(len(given), "tiers given;", b["development_applied_basis"][:200], os.path.getsize(OUT))
