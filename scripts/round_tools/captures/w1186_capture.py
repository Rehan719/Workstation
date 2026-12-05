"""W1186 - take again what the Care page reads of the safeguarding route's answer to a concern about a child or young
person, now that it says no call served it by the Law route's word for that (usage: w1186_capture.py TREE OUT). As
W1185's capture: one fresh isolated store with no model, the calibration's day pinned to 2026-11-21, the concern made
up, and a stand-in in the gateway's place that counts the calls, of which there must be none. In order:
  review_safeguarding   GET /api/v1/review-options for the safeguarding tool, the store empty: the tier the answer
                        must carry, held equal to the one the Care page's captures already hold
  safeguarding_child    POST /api/v1/care/safeguarding as the page sends it, about a child or young person
"""
import asyncio
import datetime as dt
import importlib
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1186cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.api import _review_calibration as cal   # noqa: E402

D0 = dt.date(2026, 11, 21)
cal._today = lambda: D0
gw = importlib.import_module("agentic_core.ai.gateway")
asked = []


async def _counting(*a, **k):
    asked.append(k.get("agent"))
    return {"output": "w1186 composed", "served_by": "w1186-capture", "is_external": False}


gw.gateway.query_meta = _counting
#  what the page sends: the five fields of the safeguarding form, the concern made up here (W1185's, word for word)
CHILD = {"concern_about": "a child or young person", "concern": "w1185 a worker is worried about bruising on a child",
         "setting": "community", "person_context": "", "jurisdiction": "England (Care Act 2014)"}
out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    o = c.get("/api/v1/review-options?endpoint=/api/v1/care/safeguarding")
    assert o.status_code == 200 and o.json()["reviewer"]["reason"] == "never_run", o.text[:300]
    out["review_safeguarding"] = o.json()
    s = c.post("/api/v1/care/safeguarding", json=CHILD)
    assert s.status_code == 200, s.text[:300]
    out["safeguarding_child"] = s.json()
assert not asked, ("a child's concern was sent to a composer", asked)
got = out["safeguarding_child"]
assert got["composed"] is False and got["ai_provenance"]["served_by"] == "none", got
assert got["ai_provenance"]["review"] == out["review_safeguarding"]["review"], "the answer's tier is not the tool's"
open(OUT, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False))
print("captured the child-concern answer, no call said to have served it; nothing was composed")
