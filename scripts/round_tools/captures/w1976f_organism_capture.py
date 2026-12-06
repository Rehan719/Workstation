"""Capture OrganismDashboard.flags.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976f_organism_capture.py TREE OUT).

W1976f (F06, part 6): the organism's immune reading while a compliance REVIEW flag is in its window (W637: a flag is
reported beside the errors and is not counted as one). On a fresh store with no model installed (the heartbeat stopped,
as the suite does), a Genesis journey is run for a made-up idea whose words hold a severe-harm term
the section 11 lexicon cannot read the object of ("killing" wasp nests): the journey's quality check escalates it, a
flag for a person, and the quality module records that escalation with the immune system (W483). Then every read the Organism page and the Anatomy page make on opening is
kept, keyed by the path asked, as {status, body}. No switch is given a value."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976forg_")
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


READS = ["/api/v1/organism/status", "/api/v1/organism/signals?n=30", "/api/v1/native-ai/homeostasis",
         "/api/v1/organism/health-summary", "/api/v1/organism/lifecycle", "/api/v1/organism/systems",
         "/api/v1/organism/nervous/signals?n=25", "/api/v1/organism/self-healing/log", "/api/v1/organism/genome",
         "/api/v1/organism/config"]
out = {"answers": {}}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    r = c.post("/api/v1/genesis/journey", json={"problem": "W1976f made up: a garden service killing wasp nests near a "
                                                           "village school", "domain": "science", "realm": "enterprise"})
    assert r.status_code == 200, r.text[:300]
    out["escalations"] = ((r.json().get("quality_assurance") or {}).get("quality") or {}).get("compliance_escalations")
    for path in READS:
        out["answers"][path] = kept(c.get(path))

imm = out["answers"]["/api/v1/organism/systems"]["body"]["immune"]
assert (imm.get("review_flags_in_window") or 0) > 0, imm
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("immune:", {k: imm.get(k) for k in ("review_flags_in_window", "errors_in_window", "threat_level")}, os.path.getsize(OUT))
