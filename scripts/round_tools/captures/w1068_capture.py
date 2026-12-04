"""Capture LearnTeachModule.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1068_capture.py TREE OUT).

The Religion hub's Learn and Teach module (components/LearnTeachModule.tsx) reads the scholar roster's status on
opening and asks the scholar-review gate for a study-plan frame. What each route answered (the heartbeat stopped, as
the suite does; no model installed), in this order: the roster's status on a fresh store (no scholar on it); the
gate's answer to the module's own request while the roster is empty (withheld, with the gate's reason: no religious
text is in the answer); a made-up reviewer added through the roster's own route, the status after it, and the
gate's answer to the same request then (withheld: awaiting review - nothing is approved here, and no approval is
recorded); the status route's own 500 when its read fails inside; and the gate route's own 500 when its compose
fails inside. Each answer is kept as {status, body}. Nothing is deleted, nothing is approved, and no composed text
is kept: an answer's `curriculum` is None in every withheld answer, and the capture stops if one is not."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1068cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
import agentic_core.api.scholar_review as SR          # noqa: E402
import agentic_core.religious_domain.api as RD        # noqa: E402


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


def withheld(a):
    """A gate answer kept only while it holds no composed text."""
    b = a["body"] or {}
    assert a["status"] != 200 or (b.get("curriculum") is None and b.get("review_state") == "withheld"), \
        "the gate served a text: this capture keeps withheld answers only"
    return a


out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    #  the module's own request, as it posts it
    out["plan_ask"] = {"subject": "Quran & Islamic Studies", "level": "Intermediate", "duration_weeks": 12}
    out["status"] = kept(c.get("/api/v1/scholar-review/status"))
    out["plan_empty_roster"] = withheld(kept(c.post("/api/v1/qep/curriculum", json=out["plan_ask"])))
    out["scholar_ask"] = {"scholar_id": "w1068-made-up", "name": "W1068 made-up reviewer",
                          "credential": "W1068 made up: a credential stated for this capture"}
    out["scholar_added"] = kept(c.post("/api/v1/scholar-review/roster", json=out["scholar_ask"]))
    out["status_one"] = kept(c.get("/api/v1/scholar-review/status"))
    out["plan_awaiting"] = withheld(kept(c.post("/api/v1/qep/curriculum", json=out["plan_ask"])))

    def _fails_inside(*a, **k):
        raise RuntimeError("W1068 capture: the roster's read made to fail inside the route")
    real_roster = SR.roster
    SR.roster = _fails_inside
    try:
        out["status_failed"] = kept(c.get("/api/v1/scholar-review/status"))
    finally:
        SR.roster = real_roster

    async def _compose_fails(*a, **k):
        raise RuntimeError("W1068 capture: the plan's compose made to fail inside the route")
    real_meta = RD.gateway.query_meta
    RD.gateway.query_meta = _compose_fails
    try:
        out["plan_failed"] = kept(c.post("/api/v1/qep/curriculum", json=out["plan_ask"]))
    finally:
        RD.gateway.query_meta = real_meta

for k in ("plan_empty_roster", "plan_awaiting"):
    assert out[k]["body"]["curriculum"] is None, k
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
for k, v in out.items():
    if isinstance(v, dict) and "status" in v:
        print(k, v["status"], json.dumps(v["body"])[:260])
    else:
        print(k, json.dumps(v)[:160])
