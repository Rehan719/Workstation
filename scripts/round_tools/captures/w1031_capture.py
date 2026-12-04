"""Capture what the Management Systems hub reads and is answered (usage: w1031_capture.py TREE OUT).

On a fresh isolated store with no model installed, the heartbeat stopped as the suite does: the standards list, the
floor's QMS framework and risk register for a made-up organisation, and the field check the QMS route gives a request
that names no organisation. Every text is made up for this capture."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1031cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

ORG = "W1031 made up: a village bakery cooperative"
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    out = {"org": ORG, "standards": c.get("/api/v1/mgmt/standards").json()}
    q = c.post("/api/v1/mgmt/qms/generate", json={"organisation_name": ORG, "domain": "general", "size": "small"})
    assert q.status_code == 200, q.text[:300]
    out["qms"] = q.json()
    rr = c.post("/api/v1/mgmt/risk-register", json={"organisation_name": ORG, "domain": "general", "context": "",
                                                    "num_risks": 10})
    assert rr.status_code == 200, rr.text[:300]
    out["risk"] = rr.json()
    bad = c.post("/api/v1/mgmt/qms/generate", json={"domain": "general", "size": "small"})
    out["qms_refused"] = {"status": bad.status_code, "body": bad.json()}
json.dump(out, open(OUT, "w", encoding="utf-8"), indent=2, sort_keys=True)
print("standards", len(out["standards"].get("standards") or []))
for k in ("qms", "risk"):
    v = out[k]
    print(k, sorted(v), (v.get("ai_provenance") or {}).get("served_by"), len(str(v.get("framework") or v.get("register") or "")))
print("refused", out["qms_refused"]["status"], str(out["qms_refused"]["body"])[:200])
