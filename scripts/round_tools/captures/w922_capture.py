"""Capture ReviewRecords.fixture.json from the app's own route, on a fresh isolated store, in a tree that carries
W921 (usage: w922_capture.py TREE OUT). Four records are made:
- a rule check, through the record route (it counts);
- a person's signature, through the route (it counts; the credential is as stated);
- an uncalibrated agent's whole review, through the route (kept, not counted);
- an agent's review as stored before clause 2 (a bare source id, no version), written to the store as such a record
  was (not counted, with the reason).
The answer kept is GET /api/v1/review/records, as the page reads it."""
import asyncio
import datetime as dt
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w922cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.api import _review_tier as rt      # noqa: E402

today = dt.date.today().isoformat()
ahead = (dt.date.today() + dt.timedelta(days=365)).isoformat()
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    before = {"tool": "care_handover", "tier": "reviewed_by_workstation_agent", "date": "2026-10-20",
              "checklist": "care checklist v1", "sources_read": ["nice-ng249"], "model": "local-model",
              "agent": "care-reviewer", "record_id": "rev-before-clause2", "entered_by": "single-user-mode",
              "entered_at": "2026-10-20T09:00:00Z"}
    rt._path().parent.mkdir(parents=True, exist_ok=True)
    rt._path().write_text(json.dumps([before]), encoding="utf-8")
    for rec in (
        {"tool": "care_risk_assess", "tier": "checked_by_rule", "date": today,
         "rule": "a score with no observation behind it answers its refusal", "test": "test_w688"},
        {"tool": "care_risk_assess", "tier": "signed_by_a_qualified_person", "date": today, "name": "A. Reviewer",
         "credential_as_stated": "registered nurse", "reviewed": "the risk assessment tool, as built today",
         "lapses_on": ahead},
        {"tool": "care_handover", "tier": "reviewed_by_workstation_agent", "date": today,
         "checklist": "care checklist v2", "tool_version": "care_handover as built today",
         "sources_read": [{"source": "nice-ng249", "page": "recommendations 1.1 to 1.3", "read_on": today}],
         "model": "local-model", "agent": "care-reviewer-draft", "could_not_check": "nothing beyond the guideline's own text"},
    ):
        r = c.post("/api/v1/review/record", json=rec)
        assert r.status_code == 200, r.text[:300]
    listing = c.get("/api/v1/review/records").json()
    assert listing["total"] == 4 and listing["counted"] == 2, (listing["total"], listing["counted"])

with open(OUT, "w", encoding="utf-8", newline="\n") as f:
    json.dump({"records": listing}, f, indent=1, ensure_ascii=False)
    f.write("\n")
print("captured", OUT, os.path.getsize(OUT), "bytes;", listing["counted"], "of", listing["total"], "count")
