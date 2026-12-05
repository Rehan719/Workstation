"""W1168 - take the lists of what to gather as the route gives them, on the day the Law page's other answers were taken
(usage: w1168_capture.py TREE OUT). A fresh isolated store with no model, the heartbeat stopped as the suite does."""
import asyncio
import datetime as dt
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1168cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.legal import time_limits as tl     # noqa: E402

with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    tl._today = lambda: dt.date(2026, 11, 20)
    r = c.get("/api/v1/law/checklists")
    assert r.status_code == 200, r.text[:300]
    out = r.json()
assert [x["id"] for x in out["checklists"]] == ["employment_tribunal_claim", "court_claim_for_money"], out
assert all(s["read"] for x in out["checklists"] for s in x["sources"]), "a list's page is not said as read"
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("checklists", [x["id"] for x in out["checklists"]])
