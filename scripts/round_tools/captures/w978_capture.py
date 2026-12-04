"""Capture HorizonCompanion.fixture.json from the app's own routes, on a fresh isolated store (usage:
w978_capture.py TREE OUT).

What the Horizon Companion page reads:
  records_empty        GET /api/v1/horizon/records?limit=25 before any request is recorded
  records              the same read after one made-up request to a domain tool (the Care handover), which the seam
                       and the AI call each record
  consumption          GET /api/v1/horizon/consumption?limit=100 after that request
  archive_unscanned    GET /api/v1/horizon/archive before the inbox was ever scanned
  archive_scanned      the same read after POST /api/v1/horizon/archive/scan over three files planted in the
                       capture's own inbox: a note (read), a PDF that is not one (not read) and a file whose name
                       says secret (excluded). Made up for this capture; no person's file."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w978cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.horizon import archive as AR       # noqa: E402

out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    def get(path):
        r = c.get(path)
        assert r.status_code == 200, (path, r.text[:300])
        return r.json()

    out["records_empty"] = get("/api/v1/horizon/records?limit=25")
    out["archive_unscanned"] = get("/api/v1/horizon/archive")
    r = c.post("/api/v1/care/handover", json={"patient_summary": "w978 a made-up person, for the capture",
                                              "current_situation": "stable", "background": "", "assessment": "",
                                              "recommendation": "", "handover_type": "sbar"})
    assert r.status_code == 200, r.text[:300]
    out["records"] = get("/api/v1/horizon/records?limit=25")
    out["consumption"] = get("/api/v1/horizon/consumption?limit=100")
    inbox = AR._inbox()
    os.makedirs(inbox, exist_ok=True)
    open(os.path.join(inbox, "w978-notes.md"), "w", encoding="utf-8").write(
        "# A made-up note\nThe capture's own note, read into the index.\n")
    open(os.path.join(inbox, "w978-report.pdf"), "wb").write(b"not a pdf at all")
    open(os.path.join(inbox, "w978-secret-plan.txt"), "w", encoding="utf-8").write("never read\n")
    s = c.post("/api/v1/horizon/archive/scan")
    assert s.status_code == 200, s.text[:300]
    out["archive_scanned"] = get("/api/v1/horizon/archive")

m = out["archive_scanned"]["manifest"]
assert out["archive_unscanned"]["manifest"] == {}, out["archive_unscanned"]
assert m["counts"] == {"INDEXED": 1, "NOT_READ": 1, "EXCLUDED": 1}, m["counts"]
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured {out['records']['total']} records, {len(out['consumption']['records'])} consumption record(s), "
      f"the index unscanned and scanned ({m['counts']}); {os.path.getsize(OUT)} bytes")
