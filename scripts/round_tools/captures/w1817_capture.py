"""Capture ReviewRecords.misses.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1817_capture.py TREE OUT).

What the Review records page is answered once misses are recorded (W1817, P5.15 clauses 8 and 7):
  (recorded)  POST /api/v1/review/record   a made-up reviewer agent's review of the handover tool (kept, not counted:
                                           the agent has no calibration run), and a made-up person's signed review
  (missed)    POST /api/v1/review/misses   two misses of the same checklist item against the agent's review
  records     GET  /api/v1/review/records  the listing: the agent's review with its misses beside its rates, the
                                           person's with none, and the money discipline's rungs
Made up for this capture; no person's text, no model asked."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1817cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.api import _review_calibration as _cal   # noqa: E402

with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    def ok(r):
        assert r.status_code == 200, (r.request.method, r.request.url, r.status_code, r.text[:300])
        return r.json()

    today = _cal._today().isoformat()
    agent = ok(c.post("/api/v1/review/record", json={
        "tool": "care_handover", "tier": "reviewed_by_workstation_agent", "date": today, "agent": "care-reviewer",
        "discipline": "care", "model": "w1817-stand-in-model", "build": "w1817-made-up-build",
        "tool_version": "w1817-made-up-version", "checklist": "the care set's checklist (made up for W1817)",
        "sources_read": [{"source": "rcp-news2", "page": "a made-up page", "read_on": "2026-11-19"}],
        "could_not_check": "nothing (made up for W1817)"}))
    ok(c.post("/api/v1/review/record", json={
        "tool": "care_handover", "tier": "signed_by_a_qualified_person", "date": today, "name": "A Made-up Person",
        "credential_as_stated": "a made-up credential", "reviewed": "the handover draft (made up for W1817)",
        "lapses_on": "2027-11-29"}))
    item = _cal.load_set("care")["checklist"][0]
    for what in ("W1817 made up: a replaced guideline was cited", "W1817 made up: the same again"):
        ok(c.post("/api/v1/review/misses", json={
            "record_id": agent["record_id"], "item": item, "what": what, "found_in": "an audit finding",
            "found_ref": "W1817 a made-up finding", "found_on": today}))
    out = {"records": ok(c.get("/api/v1/review/records"))}

rows = out["records"]["records"]
assert any(r.get("agent_misses", {}).get("count") == 2 for r in rows) and out["records"]["money_readiness"], rows
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured: {len(rows)} records, the agent's with 2 misses; {os.path.getsize(OUT)} bytes")
