"""W1102 - capture what the Care page reads of the handover tool while an uncalibrated agent's review of it is on record
(usage: w1102_capture.py TREE OUT). A fresh isolated store with no model; one made-up agent review is entered through
the record route, which keeps it and does not count it (no agent is calibrated: the set cannot be run). Then:
  review_handover_uncalibrated   GET /api/v1/review-options for the handover, which the page reads before its form
  handover_uncalibrated          POST /api/v1/care/handover, as the page posts the two fields a person types
Made-up text, typed for this capture; no person's record."""
import asyncio
import datetime as dt
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1102cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

today = dt.date.today().isoformat()
REVIEW = {"tool": "care_handover", "tier": "reviewed_by_workstation_agent", "date": today,
          "checklist": "care checklist v2", "tool_version": "care_handover as built today",
          "sources_read": [{"source": "nice-ng249", "page": "recommendations 1.1 to 1.3", "read_on": today}],
          "model": "local-model", "agent": "w1102-made-up-reviewer",
          "could_not_check": "nothing beyond the guideline's own text"}
BODY = {"patient_summary": "w-care 84F", "current_situation": "fell at 0300", "background": "", "assessment": "",
        "recommendation": "", "handover_type": "sbar"}
out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    r = c.post("/api/v1/review/record", json=REVIEW)
    assert r.status_code == 200 and r.json()["counts"] is False and r.json()["kept_though_not_counted"] is True, r.text
    o = c.get("/api/v1/review-options?endpoint=/api/v1/care/handover")
    assert o.status_code == 200, o.text[:300]
    out["review_handover_uncalibrated"] = o.json()
    h = c.post("/api/v1/care/handover", json=BODY)
    assert h.status_code == 200, h.text[:300]
    out["handover_uncalibrated"] = h.json()
label = "w1102-made-up-reviewer has not been calibrated"
assert label in out["review_handover_uncalibrated"]["review"]["basis"], out["review_handover_uncalibrated"]["review"]
assert label in out["handover_uncalibrated"]["ai_provenance"]["review"]["basis"]
open(OUT, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False))
print("captured the handover's options and answer with an uncalibrated agent's review on record")
