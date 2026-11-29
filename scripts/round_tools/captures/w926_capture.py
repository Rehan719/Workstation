"""Capture BoardOfDirectors.fixture.json from the app's own routes, on a fresh isolated store (usage:
w926_capture.py TREE OUT).

What the Board page reads, in the order a person meets it:
  status, charter, model_role, ratifications_empty  the four mount-time reads, before anything is on record
  pending                                           GET /api/v1/board/ratifications once a HIGH change a review
                                                    approved is waiting (the review's model is substituted in THIS
                                                    process only, as test_w464 does, so the approval is a marker
                                                    and not a person's decision)
  ratified                                          POST /api/v1/board/ratifications/{id}, ratified on the Owner's
                                                    direction
  topic, topic_answer, status_after_topic           a topic put to the Board on the floor, and the status re-read
  instruction, status_after_instruction, model_twin a Chief instruction (no cascade) and what the page then reads"""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w926cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.api import change_control as CC    # noqa: E402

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
        assert r.status_code == 200, (path, r.text[:300])
        return r.json()

    out["status"] = get("/api/v1/board/status")
    out["charter"] = get("/api/v1/board/charter")
    out["model_role"] = get("/api/v1/board/chief/model")
    out["ratifications_empty"] = get("/api/v1/board/ratifications")

    #  a HIGH change approved by a review's marker, on a healthy platform: it waits for the Board
    real_ctx = CC.biobus.organism_context

    def _ctx():
        x = dict(real_ctx())
        x.update(composite_health=0.87, composite_health_measured_only=0.87, mode_decidable=True,
                 composite_health_measured_weight=x.get("composite_health_measured_weight") or 0.4,
                 immune={**(x.get("immune") or {}), "threat_level": "NOMINAL"})
        return x
    CC.biobus.organism_context = _ctx
    CC._immune_threat = lambda: "NOMINAL"

    async def _q(prompt, agent=None, **kw):
        return "[TWIN: PASS]" if agent == "cca_twin_prevalidation" else "[DECISION: APPROVED]"

    async def _qm(prompt, agent=None, **kw):
        return {"output": await _q(prompt, agent=agent), "served_by": "w926-capture-stub", "is_external": False}
    _real = (CC.gateway.query, CC.gateway.query_meta, CC.biobus.organism_context, CC._immune_threat)
    CC.gateway.query, CC.gateway.query_meta = _q, _qm
    sub = c.post("/api/v1/cca/submit", json={"title": "Raise the beat's visit limit for the largest entities",
                                             "description": "A code change a review approved, waiting for the Board.",
                                             "change_type": "code_change"})
    assert sub.status_code == 200, sub.text[:300]
    cid = sub.json()["cca_id"]
    rv = c.post(f"/api/v1/cca/{cid}/review", json={"reviewer_notes": "captured for the Board page's rendered test"})
    assert rv.status_code == 200 and rv.json().get("awaiting_board_ratification") is True, rv.text[:300]
    out["pending"] = get("/api/v1/board/ratifications")
    assert [x["cca_id"] for x in out["pending"]["pending"]] == [cid], out["pending"]
    rat = c.post(f"/api/v1/board/ratifications/{cid}", json={"decision": "ratify", "notes": "",
                                                             "on_owner_direction": True})
    assert rat.status_code == 200, rat.text[:300]
    out["ratified"] = rat.json()
    #  the substitution ends here: everything after is served as the app serves it (the floor)
    CC.gateway.query, CC.gateway.query_meta, CC.biobus.organism_context, CC._immune_threat = _real

    out["topic"] = "Should the platform open a second domain this quarter?"
    t = c.post("/api/v1/board/directive", json={"topic": out["topic"], "scope": "workstation"})
    assert t.status_code == 200, t.text[:300]
    out["topic_answer"] = t.json()
    out["status_after_topic"] = get("/api/v1/board/status")

    out["instruction"] = "Keep every entity's books reconciled before any payout."
    i = c.post("/api/v1/board/chief/instruct", json={"instruction": out["instruction"], "cascade_to_ceo": False})
    assert i.status_code == 200, i.text[:300]
    out["instruct_answer"] = i.json()
    out["status_after_instruction"] = get("/api/v1/board/status")
    out["model_twin"] = get("/api/v1/board/chief/model")

assert out["model_role"].get("is_modelled_twin") is False and out["model_twin"].get("is_modelled_twin") is True, (
    out["model_role"].get("is_modelled_twin"), out["model_twin"].get("is_modelled_twin"))
assert out["topic_answer"].get("status") == "framed_floor_not_deliberated", out["topic_answer"].get("status")
with open(OUT, "w", encoding="utf-8", newline="\n") as f:
    json.dump(out, f, indent=1, ensure_ascii=False)
    f.write("\n")
print("captured", OUT, os.path.getsize(OUT), "bytes; ratified:", {k: out["ratified"].get(k) for k in ("decision", "ueg_logged")},
      "; topic:", out["topic_answer"].get("status"), "; twin counts:",
      (out["model_twin"].get("instructions") or {}).get("count"), (out["model_twin"].get("decisions") or {}).get("count"))
