"""Capture GenesisJourney.cadence.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976g_cadence_capture.py TREE OUT).

W1976g (F06, part 7): the Board Pack of an entity whose strategic layer was refreshed by a signal (W585: the refresh's
id, time and trigger reach the layer's basis, which the page carries on that layer's chip). As w1976f_genesis_capture.py
does it: a Genesis journey on the native floor (the heartbeat stopped, as the suite does; no model installed),
established in a second step with a made-up name and the founder's second confirmation (W1504); then, in the capture's
own process, the entity's strategic layer is refreshed once through the cadence's own writer (cadence.refresh, with a
made-up signal, as test_w585_ drives it); then the Board Pack is assembled as the page's button asks it
(POST /api/v1/vsb/{id}/board-pack). Kept: request, journey (its quality record cut to the three keys the page reads),
entity_types, price, establish, refresh (the cadence's entry), pack. No switch is given a value; no model is asked."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976gcad_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.organism import cadence as cad     # noqa: E402

with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    body = {"problem": "W1976g made up: a village repair cafe loses track of which volunteer can fix what and when.",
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
                "entity_type": types.get("default") or "waqf_ltd_hybrid", "name": "W1976g made up: Repair Cafe",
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
    refresh = cad.refresh(establish["vsb_id"], cad.STRATEGIC, signal="W1976g made up: a market signal arrived")
    assert refresh.get("refreshed") is True, refresh
    p = c.post(f"/api/v1/vsb/{establish['vsb_id']}/board-pack")
    assert p.status_code == 200, p.text[:300]
    pack = p.json()

with open(OUT, "w", encoding="utf-8", newline="\n") as f:
    json.dump({"request": body, "journey": journey, "entity_types": types, "price": price, "establish": establish,
               "refresh": refresh.get("entry"), "pack": pack}, f, indent=1, ensure_ascii=False)
    f.write("\n")
_sb = str(((pack.get("layers_state") or {}).get("strategic") or {}).get("basis") or "")
assert refresh["entry"]["id"] in _sb and "fired on signal" in _sb, _sb[:300]
print("established", establish.get("vsb_id"), "| strategic basis:", _sb[:240])
