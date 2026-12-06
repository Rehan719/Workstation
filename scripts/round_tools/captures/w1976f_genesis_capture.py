"""Capture GenesisJourney.pack.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976f_genesis_capture.py TREE OUT).

W1976f (F06, part 6): a Genesis journey on the native floor (the heartbeat stopped, as the suite does; no model
installed), established in a second step with a made-up name and the founder's second confirmation (W1504: no model wrote
any of it), as the page does when "establish on completion" is off,
and the Board Pack assembled for that entity as the page's button asks it (POST /api/v1/vsb/{id}/board-pack). Asked as
w1242c_capture.py asks it, with W1976f's own made-up idea:
  request       what the page sends for the journey
  journey       POST /api/v1/genesis/journey (its quality record cut to the three keys the page reads, as w1242c does)
  entity_types  GET /api/v1/economy/entity-types
  price         GET /api/v1/genesis/price
  establish     POST /api/v1/genesis/establish
  pack          POST /api/v1/vsb/{vsb_id}/board-pack
No switch is given a value; no model is asked."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976fgen_")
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
    body = {"problem": "W1976f made up: a village repair cafe loses track of which volunteer can fix what and when.",
            "domain": "science", "realm": "enterprise", "product": "reactor"}
    r = c.post("/api/v1/genesis/journey", json=body)
    assert r.status_code == 200, r.text[:300]
    journey = r.json()
    _q = (journey.get("quality_assurance") or {}).get("quality") or {}
    journey["quality_assurance"] = {"quality": {k: _q[k] for k in ("qms_gate_passed", "document_controlled", "compliance")
                                                if k in _q}}
    types = c.get("/api/v1/economy/entity-types").json()
    price = c.get("/api/v1/genesis/price").json()
    cands = (journey.get("stage_5_model_simulate_rank") or {}).get("candidates") or []
    est_body = {"problem": body["problem"], "domain": body["domain"], "realm": body["realm"],
                "entity_type": types.get("default") or "waqf_ltd_hybrid", "name": "W1976f made up: Repair Cafe",
                "concept": journey["phase_1_conceptualisation"]["concept"],
                "design": journey["phase_2_design_development"],
                "commercialisation": journey["phase_3_commercialisation"],
                "research": journey.get("stage_3_innovate_research") or "",
                "operations": journey.get("stage_7_operational_intelligence") or "",
                "selected_candidate": cands[0] if cands else {},
                "stage_verifications": journey.get("stage_verifications") or {},
                "journey_id": journey.get("journey_id") or "", "ai_provenance": journey.get("ai_provenance") or {},
                "floor_served_confirmed": True}
    e = c.post("/api/v1/genesis/establish", json=est_body)
    assert e.status_code == 200, e.text[:300]
    establish = e.json()
    p = c.post(f"/api/v1/vsb/{establish['vsb_id']}/board-pack")
    assert p.status_code == 200, p.text[:300]
    pack = p.json()

with open(OUT, "w", encoding="utf-8", newline="\n") as f:
    json.dump({"request": body, "journey": journey, "entity_types": types, "price": price, "establish": establish,
               "pack": pack}, f, indent=1, ensure_ascii=False)
    f.write("\n")
print("established", establish.get("vsb_id"), "; pack keys:", sorted(pack)[:30])
print("entity_compliance:", json.dumps(pack.get("entity_compliance"))[:200], "| screened:",
      ((pack.get("quality_assurance") or {}).get("quality") or {}).get("compliance", {}).get("screened_subject"),
      "| present:", pack.get("layers_present"), "| version:", pack.get("version"))
