"""Capture Incubator.fixture.json from the app's own route, on a fresh isolated store (usage: w1010_capture.py TREE OUT).

The Incubator runs a prompt tournament: variants of a base prompt, scored against the criteria a person states, over
the iterations asked for, with the winner and why. What its run is answered (the heartbeat stopped, as the suite does;
no model installed, so the floor scores no variant and names no winner, and says so):
  evolved   POST /api/v1/incubator/evolve   a made-up tournament, as the page sends it
  refused   POST /api/v1/incubator/evolve   a tournament with no base prompt, kept as {status, body}: the route clamps
                                            the variants and iterations it is sent, so the one refusal it gives is the
                                            field check (which answers a list)
Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1010cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    body = {"name": "W1010 made-up welcome line", "domain": "enterprise", "variants": 3, "iterations": 2,
            "base_prompt": "W1010 made up: write a two-line welcome for a bakery cooperative's order page",
            "fitness_criteria": "relevance, clarity, commercial value, originality"}
    r = c.post("/api/v1/incubator/evolve", json=body)
    assert r.status_code == 200, (r.status_code, r.text[:300])
    out["evolved"] = r.json()
    r = c.post("/api/v1/incubator/evolve", json={k: v for k, v in body.items() if k != "base_prompt"})
    out["refused"] = {"status": r.status_code, "body": r.json()}

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
e = out["evolved"]
print(f"captured: scored {e.get('scored')}, winner {e.get('winner')}, {e.get('variants_evaluated')} variants; refused "
      f"{out['refused']['status']} {json.dumps(out['refused']['body'])[:160]}; {os.path.getsize(OUT)} bytes")
