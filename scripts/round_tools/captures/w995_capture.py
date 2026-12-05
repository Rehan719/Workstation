"""Capture Support.fixture.json from the app's own routes, on a fresh isolated store (usage: w995_capture.py TREE OUT).

What the Support page reads and does, and what it is answered:
  sla             GET  /api/v1/support/sla                 the resolution record, before any question
  satisfaction    GET  /api/v1/support/satisfaction        no rating yet
  ask             POST /api/v1/support/ask                 one made-up question, on the deterministic floor
  confirm         POST /api/v1/support/confirm             that ticket said resolved by the person
  confirm_refused POST /api/v1/support/confirm             a ticket the record does not hold
  sla_after       GET  /api/v1/support/sla                 the record after the question and its confirmation
  rate            POST /api/v1/support/satisfaction        a rating of 4
  rate_refused    POST /api/v1/support/satisfaction        a rating of 9, which the store refuses rather than clamps
  help            GET  /api/v1/support/where-help-is       for the page's help panel
  claims          GET  /api/v1/support/claims              for the page's claims panel: none
  deliverables    GET  /api/v1/deliverables                for the claims panel's list of the person's deliverables
A refusal is kept as {status, body}. Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w995cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    def ok(r, code=200):
        assert r.status_code == code, (r.request.method, r.request.url, r.status_code, r.text[:300])
        return r.json()

    def refused(r, code):
        assert r.status_code == code, (r.request.method, r.request.url, r.status_code, r.text[:300])
        return {"status": r.status_code, "body": r.json()}

    out["sla"] = ok(c.get("/api/v1/support/sla"))
    out["satisfaction"] = ok(c.get("/api/v1/support/satisfaction"))
    out["ask"] = ok(c.post("/api/v1/support/ask", json={"query": "W995 made-up: the export button does nothing"}))
    tid = out["ask"]["ticket_id"]
    out["confirm"] = ok(c.post("/api/v1/support/confirm", json={"ticket_id": tid, "resolved": True, "by": ""}))
    out["confirm_refused"] = refused(c.post("/api/v1/support/confirm", json={
        "ticket_id": "tkt-w995-none", "resolved": True, "by": ""}), 404)
    out["sla_after"] = ok(c.get("/api/v1/support/sla"))
    out["rate"] = ok(c.post("/api/v1/support/satisfaction", json={"subject": "the platform", "rating": 4}))
    out["rate_refused"] = refused(c.post("/api/v1/support/satisfaction", json={"subject": "the platform", "rating": 9}), 422)
    out["help"] = ok(c.get("/api/v1/support/where-help-is"))
    out["claims"] = ok(c.get("/api/v1/support/claims"))
    out["deliverables"] = ok(c.get("/api/v1/deliverables"))

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured: ticket {tid}; confirm refused {out['confirm_refused']}; rate refused {out['rate_refused']}; "
      f"{os.path.getsize(OUT)} bytes")
