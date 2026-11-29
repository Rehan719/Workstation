"""Capture SupportClaims.fixture.json from the claim routes' own answers, on a fresh isolated store (usage:
w942_capture.py TREE OUT). Every name in it is a made-up test record.
  deliverables_empty, empty      GET /api/v1/deliverables and GET /api/v1/support/claims before anything exists
  deliverables                   GET /api/v1/deliverables once one deliverable is produced
  raise_request, raised          what the component sends, and the claim route's answer
  after_raise                    GET /api/v1/support/claims: the claim OPEN
  after_answer                   the same once a person rejects the change it was filed as: ANSWERED, logged
  refused_blank                  the claim route's 422 detail when nothing is said of what is wrong
  unreadable                     GET /api/v1/support/claims' 503 detail when the store cannot be read"""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w942cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.api import support_claims as sc    # noqa: E402

out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    def get(path):
        r = c.get(path)
        assert r.status_code == 200, (path, r.status_code, r.text[:300])
        return r.json()

    def post(path, body, code=200):
        r = c.post(path, json=body)
        assert r.status_code == code, (path, r.status_code, r.text[:300])
        return r.json()

    out["deliverables_empty"] = get("/api/v1/deliverables")
    out["empty"] = get("/api/v1/support/claims")
    vid = post("/api/v1/genesis/establish", {"problem": "w942 an entity whose report is said to be wrong",
                                             "ship_output": False, "name": "W942 Claimed"})["vsb_id"]
    did = post("/api/v1/deliverables/produce", {"vsb_id": vid, "type": "report", "title": "W942 report",
                                                "brief": "w942 a report someone says is wrong"})["id"]
    out["deliverables"] = get("/api/v1/deliverables")
    req = {"artefact_kind": "deliverable", "artefact_id": did, "what_is_wrong": "the second section names the wrong year"}
    out["raise_request"] = req
    out["raised"] = post("/api/v1/support/claims", req)
    out["after_raise"] = get("/api/v1/support/claims")
    post(f"/api/v1/cca/{out['raised']['cca_id']}/review", {"override_decision": "rejected",
                                                          "reviewer_notes": "w942 the year is right",
                                                          "admin_decision_for_critical": True,
                                                          "owner_decision_acknowledged": True})
    out["after_answer"] = get("/api/v1/support/claims")
    out["refused_blank"] = post("/api/v1/support/claims", {**req, "what_is_wrong": " "}, 422)["detail"]
    store = sc._path()
    kept = store.read_bytes()
    store.write_text("{not json", encoding="utf-8")
    r = c.get("/api/v1/support/claims")
    assert r.status_code == 503, (r.status_code, r.text[:200])
    out["unreadable"] = r.json()["detail"]
    store.write_bytes(kept)

a, b = out["after_raise"]["claims"][0], out["after_answer"]["claims"][0]
assert (a["state"], b["state"], b.get("answer_logged")) == ("OPEN", "ANSWERED", True), (a["state"], b)
with open(OUT, "w", encoding="utf-8", newline="\n") as f:
    json.dump(out, f, indent=1, ensure_ascii=False)
    f.write("\n")
print("captured", OUT, os.path.getsize(OUT), "bytes;", a["state"], b["state"], b.get("answer_logged_basis"))
