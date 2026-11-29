"""Capture DomainTool.fixture.json from the app's own routes, on a fresh isolated store (usage: w925_capture.py TREE OUT).

Four answers of GET /api/v1/review-options, each kept with the endpoint asked and the status it came with:
  care      an unreviewed Care tool (no record exists on a fresh store)
  religion  a Religion tool, which the ruling keeps with a named scholar
  signed    a Science tool after a person's signature was recorded through the record door, as the administrator
            records one (a test fixture's person: the name and credential say so)
  none      the reactor engine the fabric page runs through the same form, which declares no tool (a 404, kept)
and ServingNow's own read (GET /api/v1/native-ai/status), which the same form makes on mount."""
import asyncio
import datetime as dt
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w925cap_")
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

    def ask(endpoint):
        r = c.get("/api/v1/review-options", params={"endpoint": endpoint})
        return {"endpoint": endpoint, "status": r.status_code, "body": r.json()}

    out["status"] = c.get("/api/v1/native-ai/status").json()
    out["care"] = ask("/api/v1/care/care-plan")
    out["religion"] = ask("/api/v1/religion/fatwa-research")
    today = dt.date.today()
    rec = c.post("/api/v1/review/record", json={
        "tool": "science_synthesiser", "tier": "signed_by_a_qualified_person", "date": today.isoformat(),
        "name": "A. Tester (a test fixture, not a person)", "credential_as_stated": "none - stated for this fixture only",
        "reviewed": "nothing: this record exists only to capture how a signed tier is shown",
        "lapses_on": (today + dt.timedelta(days=365)).isoformat()})
    assert rec.status_code == 200, rec.text[:300]
    out["signed"] = ask("/api/v1/science/synthesise")
    out["none"] = ask("/api/v1/reactor/experiment")

assert out["care"]["status"] == 200 and out["care"]["body"]["review"]["tier"] == "unreviewed", out["care"]
assert out["religion"]["status"] == 200 and out["religion"]["body"]["person"]["kept_by_the_ruling"], out["religion"]
assert out["signed"]["status"] == 200 and out["signed"]["body"]["review"]["tier"] == "signed_by_a_qualified_person", out["signed"]
assert out["none"]["status"] == 404, out["none"]
with open(OUT, "w", encoding="utf-8", newline="\n") as f:
    json.dump(out, f, indent=1, ensure_ascii=False)
    f.write("\n")
print("captured", OUT, os.path.getsize(OUT), "bytes;", {k: v.get("status") for k, v in out.items() if k != "status"})
