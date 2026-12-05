"""W1185 - capture what the Care page reads of each Care tool's tier of review, and the safeguarding route's answer to a
concern about a child or young person (usage: w1185_capture.py TREE OUT). One fresh isolated store with no model; the
calibration's day pinned to 2026-11-21, as W1183's captures pinned it, so a capture says what the routes say on that
day whenever it is read again. In order:
  review_handover, review_care_plan,    GET /api/v1/review-options for each of the four Care tools, the store empty:
  review_risk, review_safeguarding      the tier each has reached and the reviewer agent, never run, with no rates
  safeguarding_child                    POST /api/v1/care/safeguarding as the page sends it, about a child or young
                                        person, with a made-up concern: the emergency line, then the children's route,
                                        and the tool's tier under it. Nothing is sent to a composer: a stand-in in the
                                        gateway's place counts the calls, and there must be none.
"""
import asyncio
import datetime as dt
import importlib
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1185cap_")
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
    return {"output": "w1185 composed", "served_by": "w1185-capture", "is_external": False}


gw.gateway.query_meta = _counting
#  what the page sends: the five fields of the safeguarding form, the concern made up here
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
    for key, ep in (("review_handover", "/api/v1/care/handover"), ("review_care_plan", "/api/v1/care/care-plan"),
                    ("review_risk", "/api/v1/care/risk-assess"), ("review_safeguarding", "/api/v1/care/safeguarding")):
        o = c.get(f"/api/v1/review-options?endpoint={ep}")
        assert o.status_code == 200 and o.json()["endpoint"] == ep, (ep, o.text[:300])
        assert o.json()["reviewer"]["reason"] == "never_run" and o.json()["review"]["records_counted"] == 0, o.text[:300]
        out[key] = o.json()
    s = c.post("/api/v1/care/safeguarding", json=CHILD)
    assert s.status_code == 200, s.text[:300]
    out["safeguarding_child"] = s.json()
assert not asked, ("a child's concern was sent to a composer", asked)
got = out["safeguarding_child"]
assert got["composed"] is False and got["ai_provenance"]["served_by"] is None, got
assert got["ai_provenance"]["review"] == out["review_safeguarding"]["review"], "the answer's tier is not the tool's"
assert len({out[k]["tool"] for k in ("review_handover", "review_care_plan", "review_risk", "review_safeguarding")}) == 4
open(OUT, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False))
print("captured the four Care tools' tiers and the child-concern answer with its tier; nothing was composed")
