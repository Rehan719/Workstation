"""Capture DescribeMedia.fixture.json from the app's own routes, on a fresh isolated store (usage:
g55_describe_capture.py TREE OUT).

Merged round G55 (W1923; P6.13 clauses 1-2): POST /api/v1/describe/file for a made-up one-second WAV (received, not
read: no local transcriber here) and a made-up two-row CSV (read), POST /api/v1/describe/web with the fetch off (the
switch is not given a value, so it is off), POST /api/v1/describe/voice (503: no local transcriber) and GET
/api/v1/describe/engines. The per-run fields (seconds, limits) are dropped. Sign-in off; no model is asked; nothing
leaves the machine."""
import io
import json
import os
import sys
import tempfile
import wave

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="g55describe_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), LISTINGS_DIR=os.path.join(d, "listings"),
                  AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient              # noqa: E402
from agentic_core.app_mvp import app                   # noqa: E402

buf = io.BytesIO()
w = wave.open(buf, "wb")
w.setnchannels(1)
w.setsampwidth(2)
w.setframerate(16000)
w.writeframes(b"\0\0" * 16000)
w.close()
with TestClient(app) as c:
    out = {"captured": "G55 (W1923): the answers of POST /api/v1/describe/file, /web and /voice and GET /engines on a "
                       "fresh store with no transcriber installed and DESCRIBE_WEB_FETCH unset; every input made up",
           "audio": c.post("/api/v1/describe/file", files={"file": ("note.wav", buf.getvalue(), "audio/wav")}).json(),
           "csv": c.post("/api/v1/describe/file", files={"file": ("sales.csv", b"name,amount\nbread,2\nmilk,1\n",
                                                                  "text/csv")}).json(),
           "web_off": None, "voice_off": None,
           "engines": c.get("/api/v1/describe/engines").json()}
    r = c.post("/api/v1/describe/web", json={"address": "a made-up page"})
    out["web_off"] = {"status": r.status_code, "body": r.json()}
    r = c.post("/api/v1/describe/voice", files={"file": ("v.wav", buf.getvalue(), "audio/wav")})
    out["voice_off"] = {"status": r.status_code, "body": r.json()}
for k in ("audio", "csv"):
    out[k].pop("seconds", None)
    out[k].pop("limits", None)
with open(OUT, "w", encoding="utf-8") as f:
    f.write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
