"""W1165 - take again what the help panels read, now the urgent routes come first (usage: w1165_capture.py TREE
OUT). A fresh isolated store with no model, the heartbeat stopped as the suite does:
  where_help        GET /api/v1/support/where-help-is   the one page, each place with its nations, the page that says so,
                                                        the day it was read and how
  where_help_stale  the same, asked ninety-one days after the places' pages were read (2027-01-12): each place said as
                                                        not recently checked
  law_help          GET /api/v1/law/help                the Law page's help, built from the same page
Nothing reaches an outside host: the routes read the register of sources and nothing else."""
import asyncio
import datetime as dt
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1165cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.legal import time_limits as tl     # noqa: E402

out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    tl._today = lambda: dt.date(2026, 11, 20)
    r = c.get("/api/v1/support/where-help-is")
    assert r.status_code == 200, r.text[:300]
    out["where_help"] = r.json()
    r = c.get("/api/v1/law/help")
    assert r.status_code == 200, r.text[:300]
    out["law_help"] = r.json()
    tl._today = lambda: dt.date(2027, 1, 12)
    r = c.get("/api/v1/support/where-help-is")
    assert r.status_code == 200, r.text[:300]
    out["where_help_stale"] = r.json()
now, stale = out["where_help"]["regulated_and_free_help"], out["where_help_stale"]["regulated_and_free_help"]
assert len(now) == 8 and all(p["recently_checked"] and p["checked"] == "read on 13 October 2026" for p in now), now
assert all(not p["recently_checked"] and p["checked"].startswith("NOT RECENTLY CHECKED") for p in stale), stale
assert out["law_help"]["regulated_and_free_help"] == now, "the Law page's help is not the one page's"
u = out["where_help"]["urgent"]
assert [x["id"] for x in u] == ["danger_from_a_person", "no_safe_place_tonight", "hearing_or_deadline_within_days"], u
assert all(s["recently_checked"] and s["checked"] == "read on 20 November 2026" for x in u for s in x["sources"]), u
assert out["where_help_stale"]["urgent"] == u, "the urgent routes are not recent fifty-three days on"
assert out["law_help"]["urgent"] == u, "the Law page's help does not carry the urgent routes"
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("places", [p["name"] for p in now]); print("now", now[0]["checked"], "| stale", stale[0]["checked"])
