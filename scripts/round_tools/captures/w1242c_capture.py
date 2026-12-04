"""Capture, after W1242c, what the Genesis page and the Native AI page are answered (usage: w1242c_capture.py TREE GFX_OUT
NEXT_OUT), on a fresh isolated store with no model installed (AI_DISABLE_LOCAL), the heartbeat stopped as the suite
does, and the Owner's external switch as the environment leaves it (off).
- GenesisJourney.fixture.json, as w924_capture.py captures it, with one more answer: the two-step establish, posted with
  the body the page builds from the journey when "establish on completion" is off and the founder presses Establish
  (its no_model names the entity it registered).
- the status route's next_to_serve, alone: W1242c adds it to NativeAI.fixture.json's status answer, nothing else.
The problem is the made-up one W924 captured with; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, GFX_OUT, NEXT_OUT = sys.argv[1], sys.argv[2], sys.argv[3]
d = tempfile.mkdtemp(prefix="w1242ccap_")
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
    _q = (journey.get("quality_assurance") or {}).get("quality") or {}
    journey["quality_assurance"] = {"quality": {k: _q[k] for k in ("qms_gate_passed", "document_controlled", "compliance")
                                                if k in _q}}
    types = c.get("/api/v1/economy/entity-types").json()
    price = c.get("/api/v1/genesis/price").json()
    cands = (journey.get("stage_5_model_simulate_rank") or {}).get("candidates") or []
    est_body = {"problem": body["problem"], "domain": body["domain"], "realm": body["realm"],
                "entity_type": types.get("default") or "waqf_ltd_hybrid",
                "concept": journey["phase_1_conceptualisation"]["concept"],
                "design": journey["phase_2_design_development"],
                "commercialisation": journey["phase_3_commercialisation"],
                "research": journey.get("stage_3_innovate_research") or "",
                "operations": journey.get("stage_7_operational_intelligence") or "",
                "selected_candidate": cands[0] if cands else {},
                "stage_verifications": journey.get("stage_verifications") or {},
                "journey_id": journey.get("journey_id") or "", "ai_provenance": journey.get("ai_provenance") or {}}
    e = c.post("/api/v1/genesis/establish", json=est_body)
    assert e.status_code == 200, e.text[:300]
    establish = e.json()
    st = c.get("/api/v1/native-ai/status")
    assert st.status_code == 200, st.text[:300]
    nxt = st.json()["next_to_serve"]

with open(GFX_OUT, "w", encoding="utf-8", newline="\n") as f:
    json.dump({"request": body, "journey": journey, "entity_types": types, "price": price, "establish": establish},
              f, indent=1, ensure_ascii=False)
    f.write("\n")
with open(NEXT_OUT, "w", encoding="utf-8", newline="\n") as f:
    json.dump(nxt, f, indent=1, ensure_ascii=False)
    f.write("\n")
print("captured", GFX_OUT, os.path.getsize(GFX_OUT), "bytes; journey no_model:", bool(journey.get("no_model")),
      "; establish", establish.get("vsb_id"), "no_model saved:", (establish.get("no_model") or {}).get("saved"))
print("next_to_serve:", nxt["declared_class"]["resource"], "/", nxt["no_class"]["resource"])
