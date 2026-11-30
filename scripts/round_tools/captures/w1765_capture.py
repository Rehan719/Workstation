"""Capture EnergyScope.fixture.json from the app's own routes, on a fresh isolated store (usage: w1765_capture.py TREE
OUT).

Whose figure the energy figure is, as each route that carries it answers on a fresh store with the work budget switched
off (W1765, P2.41; the Owner's ruling of 2026-11-22): no switch is given a value here.
  homeostasis       GET  /api/v1/native-ai/homeostasis         the organism block NativeAI draws, and the one a
                                                                deliverable and a fabric simulation carry
  organism_status   GET  /api/v1/organism/status               systems.metabolic, the Organism page's
  biometrics        GET  /api/v1/biometrics/status             metabolic, the self-report page's
  board_pack        GET  /api/v1/economy/board-pack            organism_posture, the VSB Economy page's
  cycle             POST /api/v1/economy/cycle                 a cycle on the apex, what the cockpit and the economy
                                                                page draw as its metabolic energy
Made up for this capture; no person's text, no model asked."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1765cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
if os.environ.get("WORKSTATION_WORK_BUDGET"):     # read, never set: the capture is of the budget switched off
    sys.exit("w1765_capture: unset WORKSTATION_WORK_BUDGET first; nothing was captured")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402


def body(r):
    assert r.status_code == 200, (r.request.url, r.status_code, r.text[:300])
    return r.json()


out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    out["homeostasis"] = body(c.get("/api/v1/native-ai/homeostasis"))
    out["organism_status_metabolic"] = body(c.get("/api/v1/organism/status"))["systems"]["metabolic"]
    out["biometrics_metabolic"] = body(c.get("/api/v1/biometrics/status"))["metabolic"]
    out["board_pack_organism_posture"] = body(c.get("/api/v1/economy/board-pack"))["organism_posture"]
    ask = {"vsb_id": "workstation-idbo", "entity_type": "waqf_ltd_hybrid", "revenue": 10000, "costs": 1000}
    out["cycle"] = {"request": ask, "body": body(c.post("/api/v1/economy/cycle", json=ask))}

said = {out["homeostasis"]["organism"]["energy_scope_said"], out["organism_status_metabolic"]["energy_scope_said"],
        out["biometrics_metabolic"]["energy_scope_said"], out["board_pack_organism_posture"]["energy_scope_said"]}
cyc = out["cycle"]["body"]
cyc = cyc.get("cycle", cyc) if isinstance(cyc, dict) else cyc
said.add(cyc["metabolic_energy_scope_said"])
assert len(said) == 1 and next(iter(said)).startswith("the platform's total"), said
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("captured: five readers, one scope sentence:", next(iter(said))[:60], f"... ; {os.path.getsize(OUT)} bytes")
