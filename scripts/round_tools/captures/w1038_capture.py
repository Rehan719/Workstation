"""Capture CreatorStudio.fixture.json from the app's own route, on a fresh isolated store (usage:
w1038_capture.py TREE OUT).

The Creator Studio asks the AI CEO's blueprint route for a blueprint from an intent, a realm and a stage, draws its
pipeline nodes on the canvas and shows its deliverable with what composed it. What its generation is answered (the
heartbeat stopped, as the suite does; no model installed; no project named, so nothing is stored):
  blueprint  POST /api/v290/ceo/generate-blueprint   a made-up intent, kept as {status, body}
  refused    POST /api/v290/ceo/generate-blueprint   a request with no intent, kept as {status, body}
Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1038cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

ASK = {"intent": "W1038 made up: a lending library of garden tools for one street", "realm": "learning",
       "stage": "design", "domain": "learning"}
out = {"ask": ASK}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    r = c.post("/api/v290/ceo/generate-blueprint", json=ASK)
    assert r.status_code == 200, (r.status_code, r.text[:300])
    out["blueprint"] = {"status": r.status_code, "body": r.json()}
    r = c.post("/api/v290/ceo/generate-blueprint", json={k: v for k, v in ASK.items() if k != "intent"})
    try:
        body = r.json()
    except ValueError:
        body = None
    out["refused"] = {"status": r.status_code, "body": body}

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
b = out["blueprint"]["body"]
print(f"captured: {b.get('name')!r}; {len(b.get('nodes') or [])} nodes ({b.get('nodes_source')}); served_by "
      f"{(b.get('ai_provenance') or {}).get('served_by')}; deliverable {len(b.get('deliverable') or '')} chars; "
      f"refused {out['refused']['status']} {json.dumps(out['refused']['body'])[:160]}; {os.path.getsize(OUT)} bytes")
