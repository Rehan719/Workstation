"""Capture what the Religion hub reads (usage: w1027_capture.py TREE OUT).

On a fresh isolated store with no model installed, the heartbeat stopped as the suite does: the schools route's
answer, and what the server answers when that route fails inside (its own 500, which names the failure's class and
says its cause is not established; the handler is made to raise for the capture). Nothing here is scripture; the schools list is the route's static reference data."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1027cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.api import religion as rel         # noqa: E402

with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    s = c.get("/api/v1/religion/schools")
    assert s.status_code == 200, s.text[:300]
    out = {"schools": s.json()}
    #  the route failing inside: the list made unreadable for this one call, so the server answers with its own 500
    _real = rel._MADHABS
    rel._MADHABS = None
    try:
        f = c.get("/api/v1/religion/schools")
    finally:
        rel._MADHABS = _real
    assert f.headers.get("content-type", "").startswith("application/json"), f.headers.get("content-type")
    out["schools_failed"] = {"status": f.status_code, "body": f.json()}
json.dump(out, open(OUT, "w", encoding="utf-8"), indent=2, sort_keys=True)
print("schools", len(out["schools"]["madhabs"]), [m["id"] for m in out["schools"]["madhabs"]])
print("failed", out["schools_failed"])
