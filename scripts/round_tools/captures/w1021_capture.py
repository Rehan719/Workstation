"""Capture what the synthesis studio reads and is answered (usage: w1020_capture.py TREE OUT).

On a fresh isolated store with no model installed, the heartbeat stopped as the suite does: one made-up note put in
the knowledge base, the knowledge base list, /generate's answer for each structured output type the studio draws,
the stream's answer for a report (the SSE text, as the studio reads it), the history after them, and a request the
route refuses before anything is composed. The note, the instruction and the refused request are made up for this
capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1021cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

ASK = "W1021 made up: a delivery cooperative for village bakeries"
NOTE = (b"W1021 made up. Twelve village bakeries share two delivery vans and one booking line. "
        b"Orders close at four in the afternoon and the vans leave at five in the morning.")
STRUCTURED = ("presentation", "video", "audiobook", "app", "agent", "product", "service", "business_model", "simulation")

with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    up = c.post("/api/v1/ingest/", files={"file": ("w1021-made-up-bakery-note.txt", NOTE, "text/plain")})
    assert up.status_code == 200, up.text[:300]
    files = c.get("/api/v1/ingest/list")
    assert files.status_code == 200, files.text[:300]
    fid = up.json()["file_id"]
    out = {"files": files.json(), "generate": {}}
    for t in STRUCTURED:
        r = c.post("/api/v1/synthesis/generate", json={"content_ids": [fid], "output_type": t, "instructions": ASK})
        assert r.status_code == 200, (t, r.text[:300])
        out["generate"][t] = r.json()
    s = c.post("/api/v1/synthesis/stream", json={"content_ids": [fid], "output_type": "report", "instructions": ASK})
    assert s.status_code == 200, s.text[:300]
    out["stream_report"] = s.text
    h = c.get("/api/v1/synthesis/history")
    assert h.status_code == 200, h.text[:300]
    out["history"] = h.json()
    ref = c.post("/api/v1/synthesis/generate", json={"content_ids": [fid], "output_type": "report",
                                                     "instructions": "Give a fatwa on whether riba is haram for our cooperative"})
    out["refused"] = {"status": ref.status_code, "body": ref.json()}
json.dump(out, open(OUT, "w", encoding="utf-8"), indent=2, sort_keys=True)
print("files", len(out["files"]), "generate", sorted(out["generate"]), "history", len(out["history"]),
      "refused", out["refused"]["status"], "stream bytes", len(out["stream_report"]))
for t, a in out["generate"].items():
    try:
        json.loads(a["content"])
        parses = "parses"
    except Exception:          # noqa: BLE001
        parses = "DOES NOT PARSE"
    print(f"  {t}: served_by={a.get('served_by')} format={a['metadata'].get('format')} content {parses}")
