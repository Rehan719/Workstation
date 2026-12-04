"""Capture ChangeControlAgency.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1043_capture.py TREE OUT).

The Change Control Agency submits a change request and lists the queue. What a submission is answered (the heartbeat
stopped, as the suite does; no model installed):
  ask            the made-up LOW change the page submits (a rationale and affected systems, which the method gate checks)
  submitted      POST /api/v1/cca/submit       the route's answer
  refused        POST /api/v1/cca/submit       a request with no title: the route's field check
  queue          GET  /api/v1/cca              the queue after the submission
Each answer is kept as {status, body}. Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1043cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


ASK = {"title": "W1043 made up: raise the reading-list page size", "description": "W1043 made up: show twenty items per page instead of ten",
       "change_type": "config_minor", "submitted_by": "workstation-ui",
       "rationale": "W1043 made up: people page through the list too often to find a book",
       "affected_systems": ["reading_list"]}
out = {"ask": ASK}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    out["submitted"] = kept(c.post("/api/v1/cca/submit", json=ASK))
    out["refused"] = kept(c.post("/api/v1/cca/submit", json={k: v for k, v in ASK.items() if k != "title"}))
    out["queue"] = kept(c.get("/api/v1/cca"))

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
for k in ("submitted",):
    b = out[k]["body"] or {}
    print(k, out[k]["status"], {x: b.get(x) for x in ("status", "impact_tier", "ueg_logged", "auto_approval_withheld", "cca_id")},
          "health:", json.dumps(b.get("health_gate"))[:160])
print("refused", out["refused"]["status"], json.dumps(out["refused"]["body"])[:160])
q = out["queue"]["body"]
print("queue", out["queue"]["status"], type(q).__name__, (len(q) if isinstance(q, list) else list(q.keys())[:6]))
