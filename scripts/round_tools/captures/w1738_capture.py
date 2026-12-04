"""Capture the two fixtures W1738 (merged round M23) renders the P3.30 disclosures against, from the app's own routes,
on a fresh isolated store (usage: w1738_capture.py TREE OUTDIR; OUTDIR receives apps/... at the tree's paths).

GenesisJourney.gates.fixture.json
  request, journey   a journey for a made-up problem, as the page posts it (establish false), on the floor
  entity_types, price  the two reads the page makes on opening and on the form step
  establish          POST /api/v1/genesis/establish with the page's own body for that journey (the fallback the page
                     takes when the stream ends without its complete frame)
  webapp, mobile     POST /api/v1/vsb/{id}/webapp and /mobile for that entity (the template notes, in the server's words)
  gates              GET /api/v1/vsb/{id}/review-gates (what a gate holds, from the server's list)
  gates_refused      GET /api/v1/vsb/<an id that names no entity>/review-gates: a refused read, {status, body}
VSBCockpit.gates.fixture.json
  answers            every GET the cockpit makes opening the entity on its Chief tab, for an entity established
                     through Genesis with its design stage gated (pending), {status, body} by path and query
  decided            POST /review-gates/design/decision {"decision": "approve"}, {status, body}
  gates_after        the review gates read again after it
  gates_refused      the refused read of an id that names no entity, {status, body}
The heartbeat is stopped, as the suite does; no model is installed; sign-in is off. Every name is made up."""
import asyncio
import json
import os
import pathlib
import sys
import tempfile

TREE, OUTDIR = sys.argv[1], pathlib.Path(sys.argv[2])
d = tempfile.mkdtemp(prefix="w1738cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

FE = "apps/workstation-superapp/src/pages/"
NONE_ID = "vsb-w1738none"


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


def write(rel, obj):
    out = OUTDIR / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes((json.dumps(obj, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))


with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    #  ── Genesis ──
    #  a problem the page's thin-idea check passes (it asks no questions first): the made-up one GenesisJourney's
    #  other rendered tests use
    req = {"problem": "Neighbourhood tool libraries lose track of which member has which tool and when it is due back.",
           "domain": "science", "realm": "enterprise", "product": "reactor"}
    types = c.get("/api/v1/economy/entity-types")
    assert types.status_code == 200, types.text[:300]
    types = types.json()
    price = c.get("/api/v1/genesis/price")
    j = c.post("/api/v1/genesis/journey", json={**req, "establish": False})
    assert j.status_code == 200, j.text[:300]
    j = j.json()
    assert j.get("no_model"), "the journey was not answered by the floor"
    cands = j["stage_5_model_simulate_rank"].get("candidates") or []
    body = {"problem": req["problem"], "domain": req["domain"], "realm": req["realm"], "entity_type": types["default"],
            "concept": j["phase_1_conceptualisation"]["concept"], "design": j["phase_2_design_development"],
            "commercialisation": j["phase_3_commercialisation"],
            "research": j.get("stage_3_innovate_research") or "",
            "operations": j.get("stage_7_operational_intelligence") or "",
            "selected_candidate": cands[0] if cands else {}, "stage_verifications": j["stage_verifications"],
            "journey_id": j["journey_id"], "ai_provenance": j["ai_provenance"], "adult_learners_confirmed": False,
            "floor_served_confirmed": True, "name": "W1738 Hall Bookings"}
    e = c.post("/api/v1/genesis/establish", json=body)
    assert e.status_code == 200, e.text[:300]
    est = e.json()
    vid = est["vsb_id"]
    web = c.post(f"/api/v1/vsb/{vid}/webapp")
    mob = c.post(f"/api/v1/vsb/{vid}/mobile")
    assert web.status_code == 200 and mob.status_code == 200, (web.text[:200], mob.text[:200])
    gates = c.get(f"/api/v1/vsb/{vid}/review-gates")
    assert gates.status_code == 200 and gates.json().get("holds"), gates.text[:300]
    refused = c.get(f"/api/v1/vsb/{NONE_ID}/review-gates")
    assert refused.status_code >= 400, refused.text[:200]
    write(FE + "synthesis/GenesisJourney.gates.fixture.json", {
        "request": req, "journey": j, "entity_types": types, "price": price.json() if price.status_code == 200 else {},
        "establish": est, "webapp": web.json(), "mobile": mob.json(), "gates": gates.json(),
        "gates_refused": kept(refused), "none_id": NONE_ID})

    #  ── the Cockpit ──
    r = c.post("/api/v1/genesis/establish", json={"problem": "W1738 made up: a repair cafe's queue of mended kettles",
                                                  "ship_output": False, "name": "W1738 Repair Cafe"})
    assert r.status_code == 200, r.text[:300]
    cid = r.json()["vsb_id"]
    g = c.post(f"/api/v1/vsb/{cid}/review-gates", json={"stages": ["design"]})
    assert g.status_code == 200, g.text[:300]
    out = {"vsb_id": cid, "none_id": NONE_ID, "answers": {}}
    for p in ["/api/v1/vsb", "/api/v1/mgmt/standards", "/api/v1/bto/components", "/api/v1/deliverables/output-formats",
              "/api/v1/economy/living-vsbs", f"/api/v1/vsb/{cid}", f"/api/v1/business-plan?scope={cid}",
              f"/api/v1/economy/ledger/{cid}", f"/api/v1/vsb/{cid}/repo", f"/api/v1/vsb/{cid}/repo/ship",
              f"/api/v1/deliverables?vsb_id={cid}", f"/api/v1/vsb/{cid}/review-gates", f"/api/v1/vsb/{cid}/board-packs",
              f"/api/v1/vsb/{cid}/board-pack", f"/api/v1/vsb/{cid}/board", f"/api/v1/vsb/{cid}/work-budget"]:
        out["answers"][p] = kept(c.get(p))
    out["decided"] = kept(c.post(f"/api/v1/vsb/{cid}/review-gates/design/decision", json={"decision": "approve"}))
    out["gates_after"] = kept(c.get(f"/api/v1/vsb/{cid}/review-gates"))
    out["gates_refused"] = kept(refused)
    assert out["decided"]["status"] == 200, out["decided"]
    write(FE + "enterprise/VSBCockpit.gates.fixture.json", out)

print("genesis", vid, "cockpit", cid)
print("holds", gates.json().get("holds"))
print("gates_refused", refused.status_code, json.dumps(refused.json())[:200])
print("statuses", [s for s in out["answers"][f"/api/v1/vsb/{cid}/review-gates"]["body"]["statuses"] if s.get("gated")])
print("decided", json.dumps(out["decided"]["body"])[:300])
print("web note", web.json().get("note", "")[:150])
