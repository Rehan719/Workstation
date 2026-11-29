"""Capture GenesisJourney.fixture.json from the app's own routes, on a fresh isolated store (usage:
w924_capture.py TREE OUT). One journey is run through POST /api/v1/genesis/journey without establishing an entity,
as the page sends it when "establish on completion" is off, and the page's two mount-time reads
(GET /api/v1/economy/entity-types, and GET /api/v1/genesis/price for its price panel) are kept beside it. The journey answer is kept whole except its QA record, kept to what the page reads (the gate, document control and
compliance): the stage rail reads stage_verifications and the Model · Simulate · Rank candidates, and the result view
reads the stage texts."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w924cap_")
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
    body = {"problem": "Neighbourhood tool libraries lose track of which member has which tool and when it is due back.",
            "domain": "science", "realm": "enterprise", "product": "reactor"}
    r = c.post("/api/v1/genesis/journey", json=body)
    assert r.status_code == 200, r.text[:300]
    journey = r.json()
    #  the QA record is kept to what the page reads (quality: the gate, document control, compliance); its full
    #  measurement (about 13 KB) is the gate's, not the page's
    _q = (journey.get("quality_assurance") or {}).get("quality") or {}
    journey["quality_assurance"] = {"quality": {k: _q[k] for k in ("qms_gate_passed", "document_controlled", "compliance")
                                                if k in _q}}
    types = c.get("/api/v1/economy/entity-types").json()
    price = c.get("/api/v1/genesis/price").json()          # the price panel on the same page reads it on mount

with open(OUT, "w", encoding="utf-8", newline="\n") as f:
    json.dump({"request": body, "journey": journey, "entity_types": types, "price": price}, f, indent=1,
              ensure_ascii=False)
    f.write("\n")
sv = journey.get("stage_verifications") or {}
print("captured", OUT, os.path.getsize(OUT), "bytes; verifications:",
      {k: (v.get("ran"), v.get("verified")) for k, v in sv.items()},
      "; candidates:", len((journey.get("stage_5_model_simulate_rank") or {}).get("candidates") or []))
