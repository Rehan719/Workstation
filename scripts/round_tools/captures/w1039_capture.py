"""Capture VSBSpawnStudio.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1039_capture.py TREE OUT).

The VSB Spawn Studio lists the entities, opens one (its board, economy, plan, orchestration, swarm and deliverables),
and carries what is typed to Genesis. What it reads is answered (the heartbeat stopped, as the suite does; no model
installed):
  vsb_id        an entity established through Genesis, the one door, for a made-up problem
  list          GET  /api/v1/vsb                          the entities: that one
  detail        GET  /api/v1/vsb/{vsb_id}                   its record as the page reads it
  missing       GET  /api/v1/vsb/w1039-made-up-nothing      the refusal of an entity nothing knows
  deliverables  GET  /api/v1/deliverables?vsb_id=...        its deliverables: none yet
  types         GET  /api/v1/deliverables/types             the types it can produce
  list_failed   GET  /api/v1/vsb                          the server's own 500 when reading the entities fails inside
  detail_failed GET  /api/v1/vsb/{vsb_id}                   the server's own 500 when reading the entity fails inside
  orch_failed   POST /api/v1/transformation/orchestrate     the server's own 500 when the run fails inside
  deliv_failed  GET  /api/v1/deliverables?vsb_id=...        the server's own 500 when reading them fails inside
Each answer is kept as {status, body}. Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1039cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient                          # noqa: E402
from agentic_core.app_mvp import app                               # noqa: E402
from agentic_core.organism import heartbeat as hb                  # noqa: E402
from agentic_core.api import vsb as _vsb                           # noqa: E402
from agentic_core.api import transformation_orchestration as _to   # noqa: E402
from agentic_core.api import deliverables as _dl                   # noqa: E402


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


def failing(mod, name):
    def raise_(*a, **k):
        raise RuntimeError("W1039 made up: a failure inside the route")
    was = getattr(mod, name)
    setattr(mod, name, raise_)
    return lambda: setattr(mod, name, was)


out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    r = c.post("/api/v1/genesis/establish", json={"problem": "W1039 made up: a delivery van shared by four village bakeries",
                                                  "ship_output": False, "name": "W1039 Bakery Van"})
    assert r.status_code == 200, (r.status_code, r.text[:300])
    vid = r.json()["vsb_id"]
    out["vsb_id"] = vid
    out["list"] = kept(c.get("/api/v1/vsb"))
    out["detail"] = kept(c.get(f"/api/v1/vsb/{vid}"))
    out["missing"] = kept(c.get("/api/v1/vsb/w1039-made-up-nothing"))
    out["deliverables"] = kept(c.get(f"/api/v1/deliverables?vsb_id={vid}"))
    out["types"] = kept(c.get("/api/v1/deliverables/types"))

    quiet = TestClient(app, raise_server_exceptions=False)
    undo = failing(_vsb, "_list_vsbs")
    try:
        out["list_failed"] = kept(quiet.get("/api/v1/vsb"))
    finally:
        undo()
    undo = failing(_vsb, "_load_vsb")
    try:
        out["detail_failed"] = kept(quiet.get(f"/api/v1/vsb/{vid}"))
    finally:
        undo()
    undo = failing(_to, "_fire")
    try:
        out["orch_failed"] = kept(quiet.post("/api/v1/transformation/orchestrate", json={"scope": vid}))
    finally:
        undo()
    undo = failing(_dl, "_load")
    try:
        out["deliv_failed"] = kept(quiet.get(f"/api/v1/deliverables?vsb_id={vid}"))
    finally:
        undo()

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
ents = (out["list"]["body"] or {}).get("entities") or []
print(f"captured: {vid}; list {out['list']['status']} {len(ents)} entit(y/ies); detail {out['detail']['status']} "
      f"keys {sorted((out['detail']['body'] or {}).keys())[:12]}; missing {out['missing']['status']} {out['missing']['body']}; "
      f"deliverables {out['deliverables']['status']} {len((out['deliverables']['body'] or {}).get('deliverables') or [])}; "
      f"types {out['types']['status']}; list_failed {out['list_failed']['status']}; orch_failed {out['orch_failed']['status']}; "
      f"detail_failed {out['detail_failed']['status']}; deliv_failed {out['deliv_failed']['status']}; {os.path.getsize(OUT)} bytes")
