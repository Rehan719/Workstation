"""Add to SupportClaims.fixture.json the claim routes' own answers about an answer (usage: w964_capture.py TREE FIXTURE),
on a fresh isolated store. Every value in it is made up for the test.
  answer_request    what a page sends for an answer: its fingerprint, the route that gave it, what served it
  answer_claims     GET /api/v1/support/claims once that claim is raised: OPEN, naming the answer"""
import asyncio
import hashlib
import json
import os
import sys
import tempfile

TREE, FIX = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w964cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

fx = json.load(open(FIX, encoding="utf-8"))
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    req = {"artefact_kind": "answer",
           "artefact_id": hashlib.sha256("w964 a care plan the person says is wrong".encode("utf-8")).hexdigest(),
           "endpoint": "/api/v1/care/care-plan", "served_by": "native",
           "what_is_wrong": "the plan leaves out the evening medication"}
    r = c.post("/api/v1/support/claims", json=req)
    assert r.status_code == 200, r.text[:300]
    got = c.get("/api/v1/support/claims")
    assert got.status_code == 200, got.text[:300]
    fx["answer_request"], fx["answer_claims"] = req, got.json()
json.dump(fx, open(FIX, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
open(FIX, "a", encoding="utf-8").write("\n")
print("captured:", [x["artefact_kind"] for x in fx["answer_claims"]["claims"]])
