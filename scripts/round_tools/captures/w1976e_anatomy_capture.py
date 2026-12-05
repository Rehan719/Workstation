"""Capture OrganismAnatomy.lab.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976e_anatomy_capture.py TREE OUT).

W1976e (F06, part 5): two states of the Organism Anatomy page no earlier capture holds, each as the routes answer on a
fresh store with no model installed (the heartbeat stopped, as the suite does):
  genome      GET /api/v1/organism/genome, after two made-up entities were encoded and the two crossed
  offspring   GET /api/v1/organism/genome/<the crossover's id>, the candidate the page draws when it is chosen
  config_torn GET /api/v1/organism/config, after one setting was saved and the settings store then given a torn tail
              (W761's own way of tearing it), so the read says the store could not be read and how to repair it
Made up for this capture; no person's text. No switch is given a value; no model is asked."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976ecap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
import agentic_core.organism.reconfiguration as rc   # noqa: E402

out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    a = c.post("/api/v1/organism/genome/encode", json={"entity_name": "W1976e made-up parent A", "domain": "enterprise"})
    b = c.post("/api/v1/organism/genome/encode", json={"entity_name": "W1976e made-up parent B", "domain": "enterprise"})
    assert a.status_code == 200 and b.status_code == 200, (a.text[:300], b.text[:300])
    x = c.post("/api/v1/organism/genome/crossover", json={"genome_a_id": a.json()["genome_id"],
                                                         "genome_b_id": b.json()["genome_id"]})
    assert x.status_code == 200 and x.json().get("candidate") is True, x.text[:300]
    g = c.get("/api/v1/organism/genome")
    o = c.get(f"/api/v1/organism/genome/{x.json()['genome_id']}")
    assert g.status_code == 200 and o.status_code == 200, (g.text[:300], o.text[:300])
    out["genome"], out["offspring"] = g.json(), o.json()

    s = c.post("/api/v1/organism/config/update", json={"section": "gateway", "key": "temperature_bias",
                                                       "value": "w1976e-made-up", "reason": "W1976e capture"})
    assert s.status_code == 200, s.text[:300]
    store = rc._CONFIG_STORE
    store.write_bytes(store.read_bytes() + b'{"torn')
    t = c.get("/api/v1/organism/config")
    assert t.status_code == 200 and t.json().get("store_unreadable"), t.text[:300]
    out["config_torn"] = t.json()

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured: {len(out['genome'].get('genomes', []))} genomes, offspring candidate "
      f"{out['offspring'].get('candidate')}, config unreadable: {out['config_torn']['store_unreadable'][:80]}")
