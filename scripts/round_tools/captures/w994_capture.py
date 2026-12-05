"""Capture Introspection.fixture.json from the app's own route, on a fresh isolated store (usage:
w994_capture.py TREE OUT).

What the Self Vision page reads, and what it is answered:
  status          GET /api/v1/biometrics/status   the organism's vitals, after one made-up run of six minutes was
                                                  recorded (through the operations record's own recorder), so the work
                                                  budget has spent 360 s of its stated 3600 s and the figures differ
Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w994cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.api import operational_excellence as OE   # noqa: E402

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

    OE.record_outcome("w994-capture", "w994-resource", served_by="native", duration_ms=360000, success=True)
    out["status"] = ok(c.get("/api/v1/biometrics/status"))

m = out["status"]["metabolic"]
assert m["energy_ratio"] is not None and abs(m["efficiency"] - m["energy_ratio"]) > 1e-9, m
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured: energy_ratio {m['energy_ratio']}, efficiency {m['efficiency']} ({m['efficiency_basis'][:60]}...); "
      f"{os.path.getsize(OUT)} bytes")
