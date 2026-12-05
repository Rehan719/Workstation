"""Capture PendingSections.fixture.json and CockpitDomains.fixture.json from the app's own routes, on a fresh isolated
store (usage: w1767_capture.py TREE OUTDIR).

W1767 and W1768 (merged round M31): what each route answered, sign-in off (the Owner's own install, where the
cockpit's hold is not asked), the heartbeat stopped as the suite does, for a made-up entity written as Genesis leaves
one established while every stage was floor-served (its concept, design and commercialisation pending, its operations
not provided):
  PendingSections.fixture.json
    offer_floor      GET  /api/v1/vsb/{id}/body/compose        no model runs: each section waits on one; write only
    compose_floor    POST /api/v1/vsb/{id}/body/design/compose  409, the floor's sentence, nothing written
    offer_local      GET  /api/v1/vsb/{id}/body/compose        the platform's own model answers (a stand-in for the
                                                                local model in this process only: its reachability
                                                                and its completion are replaced, no switch is set)
    composed         POST /api/v1/vsb/{id}/body/design/compose  200, the section composed with its provenance
    offer_after      GET  /api/v1/vsb/{id}/body/compose        the design composed; the others as before
  CockpitDomains.fixture.json
    domains          GET  /api/v1/vsb/{id}/domains              every Domain and the Quran platform (no records: sign-in
                                                                is off, so none is kept)
    objective, propose_open, propose_stated, composition, run, verify: the Instrument Cell, as the tab asks it on an
    objective (two proposals, then the founder's second click: compose, run, verify).
Made up for this capture; no person's text, no model asked."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUTDIR = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1767cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient                   # noqa: E402
from agentic_core.app_mvp import app                        # noqa: E402
from agentic_core.organism import heartbeat as hb           # noqa: E402
from agentic_core.api import vsb as V                       # noqa: E402
from agentic_core.ai.native import model_resource as MR     # noqa: E402
import importlib                                            # noqa: E402
O = importlib.import_module("agentic_core.ai.native.orchestrator")   # the module (the package names its instance)


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


VID = "vsb-w1767-capture"
STUB = "content pending the owned model — this enterprise has not yet composed its own {}"
V._save_vsb({"vsb_id": VID, "name": "W1767 made-up bakery cooperative", "domain": "enterprise", "owner_id": None,
             "stage": "concept", "status": "body pending", "realm": "enterprise", "generation": 0,
             "challenge": "W1767 made up: a bakery cooperative that sells to its neighbourhood",
             "genesis_blueprint": {k: STUB.format(k) for k in ("concept", "design", "commercialisation")},
             "body_pending": {"concept": True, "design": True, "commercialisation": True, "operations": False},
             "body_absent": {"concept": False, "design": False, "commercialisation": False, "operations": True},
             "ai_provenance": {"served_by": {"native": 9}}})
COMPOSED = "W1767 made up: the design is a shared kitchen with one oven rota and a weekly order list."


async def _local_complete(self, prompt, agent="assistant", **_k):      # this process only: the local model's stand-in
    return {"output": COMPOSED, "served_by": "ollama", "is_external": False, "arabic": None}

pend, dom = {}, {}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    base = f"/api/v1/vsb/{VID}"
    pend["vsb_id"] = VID
    pend["offer_floor"] = kept(c.get(base + "/body/compose"))
    pend["compose_floor"] = kept(c.post(base + "/body/design/compose"))
    up, comp = MR.ollama_up, O.NativeOrchestrator.complete
    MR.ollama_up, O.NativeOrchestrator.complete = (lambda: True), _local_complete
    try:
        pend["offer_local"] = kept(c.get(base + "/body/compose"))
        pend["composed"] = kept(c.post(base + "/body/design/compose"))
        pend["offer_after"] = kept(c.get(base + "/body/compose"))
    finally:
        MR.ollama_up, O.NativeOrchestrator.complete = up, comp
    dom["vsb_id"] = VID
    dom["domains"] = kept(c.get(base + "/domains"))
    obj = "W1767 made up: a market analysis and a go-to-market plan for the bakery"
    dom["objective"] = obj
    dom["propose_open"] = kept(c.post("/api/v1/resources/cell/propose", json={"objective": obj}))
    caps = [s["capability"] for s in (dom["propose_open"]["body"] or {}).get("suggested_requirements") or []]
    dom["propose_stated"] = kept(c.post("/api/v1/resources/cell/propose",
                                        json={"objective": obj, "required_capabilities": caps}))
    ids = [s["id"] for s in ((dom["propose_stated"]["body"] or {}).get("selection") or {}).get("selected") or []]
    dom["composition"] = kept(c.post("/api/v1/resources/compose", json={"name": obj[:80], "resource_ids": ids}))
    cid = (dom["composition"]["body"] or {}).get("id")
    dom["run"] = kept(c.post(f"/api/v1/resources/compositions/{cid}/run", json={"objective": obj}))
    dom["verify"] = kept(c.post("/api/v1/resources/cell/verify",
                                json={"run_id": (dom["run"]["body"] or {}).get("run_id"), "criteria": []}))
    #  the run's own answer is long; the tab reads its run_id only
    dom["run"] = {"status": dom["run"]["status"], "body": {"run_id": (dom["run"]["body"] or {}).get("run_id")}}
    dom["composition"] = {"status": dom["composition"]["status"], "body": {"id": cid}}
for name, out in (("PendingSections.fixture.json", pend), ("CockpitDomains.fixture.json", dom)):
    with open(os.path.join(OUTDIR, name), "w", encoding="utf-8") as f:
        f.write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("captured", ", ".join(sorted(pend)), "|", ", ".join(sorted(dom)))
