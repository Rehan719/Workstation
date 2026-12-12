"""Capture CommissionTrace.fixture.json from the app's own routes, on a fresh isolated store (usage: w2014_capture.py
TREE OUT). W2014's (P7.12 clause 2; merged round G07): what the commission trace on the Governance Hub reads.

  list       GET /api/v1/organism/commissions              the caller's commissions (sign-in off: the one person)
  trace      GET /api/v1/organism/commissions/{id}/trace    one platform commission's chain: its Change Control record
                                                            (a made-up HIGH code change, not decided), one job of its
                                                            own (queued), a made-up sandbox result kept with that job, and
                                                            a made-up package (the verifier's verdict met, the loop
                                                            reviewer's recommendation, one row its close notes name)
  trace_bare GET /api/v1/organism/commissions/{id}/trace    a second commission with nothing behind it (each part "not
                                                            available" with why)
The heartbeat is stopped by this capture, as the suite does. Sign-in off; made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w2014cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.api import commissions as CM       # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.organism import jobs               # noqa: E402

out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
    asyncio.run(_stop())
    r = c.post("/api/v1/cca/submit", json={"title": "A made-up fix for the capture", "description": "made up",
                                           "rationale": "the capture (W2014)", "change_type": "code_change",
                                           "affected_systems": ["pkg/made_up.py"]})
    cca = r.json()["cca_id"]
    one = CM.propose(source_kind="register_row", source_ref={"row": "FU-made-up"}, cca_id=cca,
                     need={"what": "a made-up need for the capture", "where": "pkg/made_up.py", "evidence": "made up"},
                     criteria=[{"kind": "guard", "node": "integration_tests/test_mvp_spine.py::test_w2950_made_up",
                                "is": "passed"}], by_principal="loop-proposer")
    two = CM.propose(source_kind="register_row", source_ref={"row": "FU-made-up-2"},
                     need={"what": "a second made-up need", "where": "pkg/made_up.py", "evidence": "made up"},
                     by_principal="loop-proposer")
    job = jobs.enqueue("loop_sandbox_build", commission_id=one["id"], limits={"disk_mb": 0})
    sb = jobs.jobs_dir() / "sandbox" / job["id"]
    sb.mkdir(parents=True, exist_ok=True)
    (sb / "result.json").write_text(json.dumps({"state": "done", "reason": None}), encoding="utf-8")
    pk = jobs.jobs_dir() / "loop_packages" / one["id"]
    pk.mkdir(parents=True, exist_ok=True)
    (pk / "package.json").write_text(json.dumps({"number": 2950, "verification": "met", "review": "recommend",
                                                 "findings": [], "reviews_needed": 1, "ready_for_the_chain": True,
                                                 "landed": False}), encoding="utf-8")
    (pk / "close_notes.json").write_text(json.dumps({"rows": [{"id": "FU-0000"}]}), encoding="utf-8")
    out["list"] = c.get("/api/v1/organism/commissions").json()
    out["trace"] = c.get(f"/api/v1/organism/commissions/{one['id']}/trace").json()
    out["trace_bare"] = c.get(f"/api/v1/organism/commissions/{two['id']}/trace").json()
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(out, f, indent=1, ensure_ascii=False)
    f.write("\n")
