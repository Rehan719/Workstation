"""Capture ScholarReviewPanel.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1069_capture.py TREE OUT).

The Quran platform's scholar review panel (components/qep/ScholarReviewPanel.tsx) reads the gate's status and its
review queue, adds a scholar to the roster, and enters a scholar's decision on an item; it mounts the children's
approval pack. What each route answered (the heartbeat stopped, as the suite does; no model installed), in this
order: the status and the queue on a fresh store; one item put in the queue through the gated curriculum route with
its compose replaced by a made-up placeholder (so no composed religious text is kept); a made-up reviewer added as
the panel adds one, and the status and the queue after it; that reviewer's REJECTION of the placeholder entered as
the panel enters one, and the queue after it; the route's 409 for a reviewer not on the roster; and the status and
queue routes' own 500s. Nothing is approved and nothing is deleted. The pack is read only to say whether it holds
Arabic: its answer is not kept."""
import asyncio
import json
import os
import re
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1069cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
import agentic_core.api.scholar_review as SR          # noqa: E402
import agentic_core.religious_domain.api as RD        # noqa: E402

ARABIC = re.compile(r"[\u0600-\u06ff\u0750-\u077f\ufb50-\ufdff\ufe70-\ufeff]")
PLACEHOLDER = "W1069 made up: a placeholder standing in for a composed text awaiting review"


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    out["status"] = kept(c.get("/api/v1/scholar-review/status"))
    out["queue"] = kept(c.get("/api/v1/scholar-review/queue"))
    pack = c.get("/api/v1/scholar-review/pack")
    out["pack_read"] = {"status": pack.status_code, "holds_arabic": bool(ARABIC.search(pack.text))}

    async def _placeholder(*a, **k):
        return {"output": PLACEHOLDER, "served_by": "native"}
    real_meta = RD.gateway.query_meta
    RD.gateway.query_meta = _placeholder
    try:
        put = c.post("/api/v1/qep/curriculum",
                     json={"subject": "Quran & Islamic Studies", "level": "Intermediate", "duration_weeks": 12})
        out["placeholder_put"] = {"status": put.status_code, "review_state": put.json().get("review_state")}
    finally:
        RD.gateway.query_meta = real_meta
    out["queue_held"] = kept(c.get("/api/v1/scholar-review/queue"))

    out["scholar_ask"] = {"scholar_id": "w1069-made-up", "name": "W1069 made-up reviewer",
                          "credential": "W1069 made up: a credential stated for this capture"}
    out["scholar_added"] = kept(c.post("/api/v1/scholar-review/roster", json=out["scholar_ask"]))
    out["status_one"] = kept(c.get("/api/v1/scholar-review/status"))
    out["queue_one"] = kept(c.get("/api/v1/scholar-review/queue"))
    key = out["queue_one"]["body"]["items"][0]["content_key"]
    #  a rejection, as the panel enters one (approve false) - nothing is approved here
    out["decide_ask"] = {"content_key": key, "scholar_id": "w1069-made-up", "approve": False}
    out["decided"] = kept(c.post("/api/v1/scholar-review/decide", json=out["decide_ask"]))
    out["queue_decided"] = kept(c.get("/api/v1/scholar-review/queue"))
    out["status_decided"] = kept(c.get("/api/v1/scholar-review/status"))
    out["decide_unknown"] = kept(c.post("/api/v1/scholar-review/decide", json={
        "content_key": key, "scholar_id": "w1069-not-on-the-roster", "approve": False}))

    def _fails_inside(*a, **k):
        raise RuntimeError("W1069 capture: the read made to fail inside the route")
    real_roster = SR.roster
    SR.roster = _fails_inside
    try:
        out["status_failed"] = kept(c.get("/api/v1/scholar-review/status"))
    finally:
        SR.roster = real_roster
    real_load = SR._load
    SR._load = _fails_inside
    try:
        out["queue_failed"] = kept(c.get("/api/v1/scholar-review/queue"))
    finally:
        SR._load = real_load

raw = json.dumps(out, indent=1, ensure_ascii=False) + "\n"
assert not ARABIC.search(raw), "the capture holds Arabic"
for it in out["queue_decided"]["body"]["items"]:
    assert it["body"] == PLACEHOLDER and it["state"] != "approved", it
open(OUT, "w", encoding="utf-8").write(raw)
for k, v in out.items():
    if isinstance(v, dict) and "status" in v and "body" in v:
        print(k, v["status"], json.dumps(v["body"])[:240])
    else:
        print(k, json.dumps(v)[:200])
