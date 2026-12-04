"""Capture ConstitutionalUI.fixture.json from the app's own routes, on a fresh isolated store (usage:
w985_capture.py TREE OUT).

What the Constitution page reads, and what it is answered:
  verify      GET /api/v1/gaas/ueg/verify (the ledger's hash chain, checked)
  articles    GET /api/v154/constitution/articles
  status      GET /api/v1/gaas/status (the constitutional engine, live)
  events      GET /api/v1/gaas/ueg/events?limit=40
Nothing made up is written; the store is the capture's own."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w985cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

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

    out["verify"] = ok(c.get("/api/v1/gaas/ueg/verify"))
    out["articles"] = ok(c.get("/api/v154/constitution/articles"))
    out["status"] = ok(c.get("/api/v1/gaas/status"))
    out["events"] = ok(c.get("/api/v1/gaas/ueg/events?limit=40"))

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
arts = out["articles"].get("articles") if isinstance(out["articles"], dict) else out["articles"]
print(f"captured the verdict ({out['verify'].get('outcome', out['verify'].get('valid'))}), {len(arts or [])} articles, "
      f"the engine's status and {len(out['events'].get('events') or [])} events; {os.path.getsize(OUT)} bytes")
