"""Capture OrganismAnatomy.fixture.json from the app's own routes, on a fresh isolated store (usage:
w998_capture.py TREE OUT).

What the Organism Anatomy page reads when it opens, and what it is answered (the heartbeat stopped, as the suite does):
  health      GET /api/v1/organism/health-summary
  life        GET /api/v1/organism/lifecycle
  systems     GET /api/v1/organism/systems
  signals     GET /api/v1/organism/nervous/signals?n=25
  heal_log    GET /api/v1/organism/self-healing/log
  genome      GET /api/v1/organism/genome
  config      GET /api/v1/organism/config
Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w998cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

ROUTES = {"health": "/api/v1/organism/health-summary", "life": "/api/v1/organism/lifecycle",
          "systems": "/api/v1/organism/systems", "signals": "/api/v1/organism/nervous/signals?n=25",
          "heal_log": "/api/v1/organism/self-healing/log", "genome": "/api/v1/organism/genome",
          "config": "/api/v1/organism/config"}
out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    for k, u in ROUTES.items():
        r = c.get(u)
        assert r.status_code == 200, (u, r.status_code, r.text[:300])
        out[k] = r.json()

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
hl = out["heal_log"]
print(f"captured: heal log {len(hl.get('events', []))} of {hl.get('events_ever')} events; "
      f"{len(out['genome'].get('genomes', []))} genomes; {len(out['signals'].get('signals', []))} signals; "
      f"{os.path.getsize(OUT)} bytes")
