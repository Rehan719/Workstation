"""Capture ReviewRecords.fixture.json's money_readiness from the app's own route, on a fresh isolated store (usage:
w1817_capture_money.py TREE OUT, where OUT is ReviewRecords.fixture.json, read and written back).

W1817 (P5.15 clause 7): the review cell's records listing says the money discipline's three rungs (money_readiness).
That sentence is the same on every listing, so it is read once from GET /api/v1/review/records and set on each listing
OUT holds (records, records_after_run); every other field is kept as W922, W1183 and W1195d captured it. Nothing is
recorded: the store is empty, and only the listing is read."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1817money_")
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
    r = c.get("/api/v1/review/records")
    assert r.status_code == 200, r.text[:300]
    said = r.json()["money_readiness"]
raw = open(OUT, encoding="utf-8").read()
fx = json.loads(raw)
for key in ("records", "records_after_run"):
    assert isinstance(fx.get(key), dict) and "records" in fx[key], key
    fx[key]["money_readiness"] = said
with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
    fh.write(json.dumps(fx, indent=1, ensure_ascii=False) + ("\n" if raw.endswith("\n") else ""))
print("captured money_readiness onto", ", ".join(("records", "records_after_run")))
