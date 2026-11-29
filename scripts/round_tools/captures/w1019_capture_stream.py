"""What the studio receives for a simulation on the path it takes first (usage: w1019_capture_stream.py TREE OUT).

The studio POSTs /api/v1/synthesis/stream and falls back to /generate only when the stream does not answer. Captured
on a fresh isolated store with no model installed, the heartbeat stopped: the streamed text the studio rebuilds from
the token frames, the done frame, and whether that text parses as the JSON the dashboard reads. Made-up instruction."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1019cap2_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    r = c.post("/api/v1/synthesis/stream", json={
        "content_ids": [], "output_type": "simulation",
        "instructions": "W1019 made up: a delivery cooperative for village bakeries"})
    print("status", r.status_code)
    text, done = "", None
    for line in r.text.split("\n"):
        if not line.startswith("data: "):
            continue
        ev = json.loads(line[6:])
        if "token" in ev:
            text += ev["token"].replace("\\n", "\n")
        elif ev.get("done"):
            done = ev
    try:
        json.loads(text)
        parses = True
    except Exception as e:      # noqa: BLE001
        parses = repr(e)[:120]
    dl = c.get(done["download_url"]) if done else None
out = {"streamed_text": text, "done": done, "parses_as_json": parses,
       "download_status": dl.status_code if dl is not None else None,
       "download_head": dl.text[:300] if dl is not None else None}
json.dump(out, open(OUT, "w", encoding="utf-8"), indent=2, sort_keys=True)
print("parses_as_json:", parses)
print("served_by:", done and done.get("served_by"), "format:", done and done.get("format"))
print("text head:", text[:400])
