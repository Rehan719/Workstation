"""Capture OperationalExcellence.history.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976f_ops_capture.py TREE OUT).

W1976f (F06, part 6): the Learning Loop's record when some of its rows are older than the suite's isolation (W855), when
one row is a caller's claim (W672) and when a declared model baseline cannot be read whole (W577). In the capture's own
process: three made-up runs are recorded through the platform's own writer (record_outcome), and one of them is dated
before the isolation day by editing that row in this capture's own store (a made-up stand-in for a row the suite wrote
before W394); one made-up row is sent through POST /operations/record (sign-in off, so the one person is the Owner);
one made-up model's two failed attempts are recorded; and the baseline store is written torn. Then every read the page
makes on opening is kept. No model installed; sign-in off (the install's defaults; no switch is given a value)."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976fops_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient                       # noqa: E402
from agentic_core.app_mvp import app                            # noqa: E402
from agentic_core.organism import heartbeat as hb               # noqa: E402
from agentic_core.api import operational_excellence as oe       # noqa: E402

ROUTES = {"summary": "/api/v1/operations/summary", "rankings": "/api/v1/operations/rankings",
          "outcomes": "/api/v1/operations/outcomes?limit=40", "models": "/api/v1/operations/model-health",
          "failures": "/api/v1/operations/failures?limit=20"}
out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    for i in range(3):
        oe.record_outcome("synthesis", "w1976f-made-up-engine", served_by="native", duration_ms=10 + i, success=True)
    rows = oe._load()
    old = next(r for r in rows if r.get("resource") == "w1976f-made-up-engine")
    old["created_at"] = "2026-08-01T09:00:00"
    oe._save(rows)
    ask = {"kind": "synthesis", "resource": "w1976f-made-up-claimed", "served_by": "native", "duration_ms": 5, "success": True}
    out["recorded"] = {"request": ask, "status": c.post("/api/v1/operations/record", json=ask).status_code}
    for _ in range(2):
        oe.record_outcome("model_attempt", "w1976f-made-up-model", served_by="w1976f-made-up-model", duration_ms=20, success=False)
    with open(oe._BASELINE_STORE, "w", encoding="utf-8") as f:
        f.write('{"w1976f-made-up-model": {"at": "2026-12-01T00:00:00", "reason": "made up"}} {torn')
    for k, u in ROUTES.items():
        g = c.get(u)
        assert g.status_code == 200, (u, g.status_code, g.text[:300])
        out[k] = g.json()

assert out["recorded"]["status"] == 200, out["recorded"]
assert out["summary"]["rows_before_suite_isolation"] == 1, out["summary"].get("rows_before_suite_isolation_basis")
assert [m["success_rate_is_incomplete"] for m in out["models"]["models"]] == [True], out["models"]
assert any(o.get("reported_by") == "caller" for o in out["outcomes"]["outcomes"]), out["outcomes"]
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("before isolation:", out["summary"]["rows_before_suite_isolation_basis"][:200])
