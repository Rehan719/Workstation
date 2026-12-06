"""Capture LoopPanel.fixture.json from the app's own routes, on a fresh isolated store (usage: w2007_capture.py TREE OUT).
W2007's (P7.12): what the loop's panel on the Governance Hub reads, and what its stop is answered.

  loop           GET  /api/v1/organism/loop       the loop's stop as the suspension record says it: never stopped
  ledger         GET  /api/v1/organism/ledger     the money ledger's period and the balance record's age and attestations,
                                                  with the Owner's two optional entered figures (a made-up record entered
                                                  in-process by the record command's own builder, as the Owner's command
                                                  would on the machine)
  ledger_none    GET  /api/v1/organism/ledger     the same with no record entered
  jobs           GET  /api/v1/organism/jobs       the job queue: one loop job queued, one job of a kind with no runner
                                                  claimed and failed "no runner registered"
  stop           POST /api/v1/organism/loop/stop  the stop, by the administrator (sign-in off: the one person)
  loop_stopped   GET  /api/v1/organism/loop       the loop's stop after it
The heartbeat is stopped by this capture, as the suite does. Sign-in off; made up for this capture; no person's text."""
import argparse
import asyncio
import datetime
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w2007cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.ai import balance_record as br     # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.organism import jobs               # noqa: E402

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

    out["loop"] = ok(c.get("/api/v1/organism/loop"))
    out["ledger_none"] = ok(c.get("/api/v1/organism/ledger"))
    now = datetime.datetime(2026, 12, 5, 9, 0, tzinfo=datetime.timezone.utc)
    rec = br.build(argparse.Namespace(amount="200", currency="USD", expiry="2027-01-17", cycle_start_day=17,
                                      purchased_balance_zero="yes", auto_reload_off="yes", ceiling="5",
                                      staleness_days=36500, workspace_limit=None, workspace_limit_currency=None,
                                      bind=[], ci_minutes="1450 of 2000 minutes left (made up)",
                                      weekly_allowance="about 40% used (made up)"), now=now)
    br.write_record(rec)
    out["ledger"] = ok(c.get("/api/v1/organism/ledger"))
    jobs.enqueue("loop_verify", commission_id="cm-000000000000")
    jobs.enqueue("ops.morning_brief")
    got = jobs.claim(["ops.morning_brief"], switch_on=lambda k: True)
    asyncio.run(jobs.run(got))
    out["jobs"] = ok(c.get("/api/v1/organism/jobs"))
    out["stop"] = ok(c.post("/api/v1/organism/loop/stop", json={"reason": "made up for this capture"}))
    out["loop_stopped"] = ok(c.get("/api/v1/organism/loop"))

assert out["loop"]["stopped"] is False and out["loop_stopped"]["stopped"] is True, (out["loop"], out["loop_stopped"])
assert out["ledger"]["state"] == "read" and out["ledger_none"]["state"] == "no record", out["ledger_none"]
assert out["ledger"]["entered_by_the_owner"]["ci_minutes"], out["ledger"].get("entered_by_the_owner")
assert out["jobs"]["counts"]["queued"] == 1 and out["jobs"]["counts"]["failed"] == 1, out["jobs"]["counts"]
open(OUT, "w", encoding="utf-8", newline="\n").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured: the loop running then stopped; the ledger with and without a record; {len(out['jobs']['jobs'])} "
      f"jobs; {os.path.getsize(OUT)} bytes")
