"""Capture W2100's keys of Support.fixture.json from the app's own routes, on a fresh isolated store, and merge them into
the fixture beside W995's keys, which are kept as they were (usage: w2100_capture.py TREE OUT).

What the Support page reads and does since W2100 (P8.1), and what it is answered:
  tickets          GET  /api/v1/support/tickets   one made-up question answered on the deterministic floor, then said
                                                  not resolved, reopened with words, and a second question whose
                                                  answering call failed (escalated)
  tickets_none     GET  /api/v1/support/tickets   before any question
  reopen           POST /api/v1/support/reopen    the first ticket reopened with words
  reopen_refused   POST /api/v1/support/reopen    a ticket the record does not hold
  ask_escalated    POST /api/v1/support/ask       the answering call made to fail in this process (a stand-in that
                                                  raises), so the ticket is escalated and says who reads it
Sign-in is off (one person), as the page's other captures. Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w2100cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.api import support as sup          # noqa: E402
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

    out["tickets_none"] = ok(c.get("/api/v1/support/tickets"))
    tid = ok(c.post("/api/v1/support/ask", json={"query": "W2100 made-up: the export button does nothing"}))["ticket_id"]
    ok(c.post("/api/v1/support/confirm", json={"ticket_id": tid, "resolved": False, "by": ""}))
    out["reopen"] = ok(c.post("/api/v1/support/reopen", json={
        "ticket_id": tid, "words": "W2100 made-up: it still does nothing", "expect": "confirmed_unresolved"}))
    r = c.post("/api/v1/support/reopen", json={"ticket_id": "tkt-w2100-none", "words": "W2100 made-up"})
    assert r.status_code == 404, r.text[:300]
    out["reopen_refused"] = {"status": r.status_code, "body": r.json()}
    real = sup.ai_text

    async def _fails(*a, **k):
        raise RuntimeError("W2100 capture: the answering call made to fail")
    sup.ai_text = _fails
    try:
        out["ask_escalated"] = ok(c.post("/api/v1/support/ask", json={"query": "W2100 made-up: the server answers nothing"}))
    finally:
        sup.ai_text = real
    out["tickets"] = ok(c.get("/api/v1/support/tickets"))

fx = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {}
fx.update(out)
open(OUT, "w", encoding="utf-8").write(json.dumps(fx, indent=1, ensure_ascii=False) + "\n")
print(f"captured: {sorted(out)}; {os.path.getsize(OUT)} bytes")
