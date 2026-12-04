"""Capture CareHub.urgent.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1816_capture.py TREE OUT).

Each Care door's answer, as the Care page is answered, each carrying Care's urgent routes first (W1816, P5.13 clause 3):
  news2_training      POST /api/v1/care/risk-assess    made-up observations, the score for training
  news2_held          POST /api/v1/care/risk-assess    the same, for someone's care (held: no reviewer engaged)
  safeguarding_child  POST /api/v1/care/safeguarding   a made-up concern about a child (the children's route)
  safeguarding_adult  POST /api/v1/care/safeguarding   a made-up concern about an adult (on the floor)
  care_plan           POST /api/v1/care/care-plan      a made-up profile and needs (on the floor)
  handover            POST /api/v1/care/handover       a made-up summary and situation (on the floor)
Made up for this capture; no person's text. No model is asked: the local model is off and no external one is set."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1816cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

OBS = {"resp_rate": "22", "spo2": "93", "oxygen": "air", "systolic_bp": "105", "pulse": "112", "temp": "38.4",
       "consciousness": "alert"}
ENGLAND = "England (Care Act 2014)"
out = {}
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
        j = r.json()
        #  W1760 review 1 - the 999 line (danger_first) first, then the routes
        assert list(j)[:2] == ["danger_first", "urgent"] and j["urgent"], (
            "the answer does not carry the 999 line and the urgent routes first", list(j)[:3])
        return j

    out["news2_training"] = ok(c.post("/api/v1/care/risk-assess", json={
        "tool": "news2", "patient_data": OBS, "purpose": "training"}))
    out["news2_held"] = ok(c.post("/api/v1/care/risk-assess", json={"tool": "news2", "patient_data": OBS}))
    out["safeguarding_child"] = ok(c.post("/api/v1/care/safeguarding", json={
        "concern": "W1816 made up: a worker is worried about a child's bruising", "concern_about": "a child or young person",
        "setting": "community", "jurisdiction": ENGLAND}))
    out["safeguarding_adult"] = ok(c.post("/api/v1/care/safeguarding", json={
        "concern": "W1816 made up: an older client seems fearful of a relative", "concern_about": "an adult",
        "setting": "community", "jurisdiction": ENGLAND}))
    out["care_plan"] = ok(c.post("/api/v1/care/care-plan", json={
        "patient_profile": {"age": "80", "condition": "W1816 made up"}, "care_needs": ["W1816 made-up need"],
        "setting": "community"}))
    out["handover"] = ok(c.post("/api/v1/care/handover", json={
        "patient_summary": "W1816 made-up 84F", "current_situation": "W1816 made up"}))

#  W1760 review 2 - the fixture is kept with CRLF line endings, as it landed (every line): written so here, so a
#  recapture keeps them and the tree's copy is not rewritten line by line
open(OUT, "w", encoding="utf-8", newline="\r\n").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("captured:", ", ".join(f"{k} ({len(v['urgent'])} routes)" for k, v in out.items()), f"; {os.path.getsize(OUT)} bytes")
