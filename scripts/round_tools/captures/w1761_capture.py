"""Capture the fixtures W1761 (merged round M39: W1761, W1770, W1771; FU-399 parts 113-115) renders page legs against,
from the app's own routes, on a fresh isolated store (usage: w1761_capture.py TREE OUTDIR; OUTDIR receives apps/... at
the tree's paths). No switch is given a value; the heartbeat is stopped, as the suite does; no model is installed.

pages/TransformationDashboard.held.fixture.json
  followups        GET  /api/v1/plan/followups   the register and the plan as this tree holds them (the plan's next item
                                                 held until another, and the first open build item a round can close),
                                                 its lists cut to two entries as w987_capture.py cuts them
components/QEPFlagshipFeatures.fixture.json
  contribution_routes   the mounted paths of the two contribution routes the roadmap's finance card names (the app's
                        own route table, agentic_core.route_inventory.mounted_paths)
pages/coe/KnowledgeHub.fixture.json
  insights         GET  /api/v1/intelligence/insights   on a store with no project (what the Centres page shows when no
                                                        centre exists: the route's one onboarding insight)
pages/synthesis/ResourceFabric.engine.fixture.json
  resources        GET  /api/v1/resources?                         every registered resource, with whether the fabric
                                                                   runs its engine
  cell_availability, specifications                                the two reads the instrument panel makes on mount
  composed         POST /api/v1/resources/compose                  a made-up composition of the genome and the twin
  compositions     GET  /api/v1/resources/compositions
  (run)            POST /api/v1/resources/compositions/{id}/run    on the floor (the genome encodes nothing); not kept
  runs             GET  /api/v1/resources/compositions/runs?limit=10
pages/projects/ProjectsHub.realms.fixture.json
  realms           the canonical realms every project route files a project under (agentic_core.taxonomy.REALMS)
Every name is made up."""
import asyncio
import json
import os
import pathlib
import sys
import tempfile

TREE, OUTDIR = sys.argv[1], pathlib.Path(sys.argv[2])
d = tempfile.mkdtemp(prefix="w1761cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

FE = "apps/workstation-superapp/src/"


def write(rel, obj):
    out = OUTDIR / FE / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes((json.dumps(obj, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))


def cut(f):
    """the register's answer with its lists cut to two entries, as w987_capture.py cuts them; every field kept"""
    f = dict(f)
    f["schedule"] = [{**s, "items": s["items"][:2]} for s in f.get("schedule", [])[:2]]
    for k in ("unscheduled", "awaiting_owner", "dropped"):
        if isinstance(f.get(k), list):
            f[k] = f[k][:2]
    if isinstance(f.get("plan"), dict):
        f["plan"] = {**f["plan"], "open_items": f["plan"].get("open_items", [])[:2]}
    if isinstance(f.get("bundles"), dict):
        f["bundles"] = {**f["bundles"], "bundles": f["bundles"].get("bundles", [])[:2]}
    if isinstance(f.get("batches"), dict):
        f["batches"] = {**f["batches"], "batches": f["batches"].get("batches", [])[:2]}
    if isinstance(f.get("closed"), list):
        f["closed"] = f["closed"][:2]
    if isinstance(f.get("integrity"), dict):
        f["integrity"] = {**f["integrity"], "problems": f["integrity"].get("problems", [])[:2]}
    return f


with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    def ok(r, code=200):
        assert r.status_code == code, (r.request.method, str(r.request.url), r.status_code, r.text[:300])
        return r.json()

    #  ── the Transformation page's Next line (W1770) ──
    f = ok(c.get("/api/v1/plan/followups"))
    assert f.get("available") is True and f["plan"]["next"] and f["plan"]["next"].get("held"), f.get("plan", {}).get("next")
    write("pages/TransformationDashboard.held.fixture.json", {"followups": cut(f)})

    #  ── the roadmap's finance card (W1770) ──
    from agentic_core.route_inventory import mounted_paths
    paths, census = mounted_paths()
    assert paths is not None, census
    write("components/QEPFlagshipFeatures.fixture.json", {"contribution_routes": sorted(
        p for p in paths if p.endswith("/contribute/zakat") or p.endswith("/contribute/sponsor-a-student"))})

    #  ── the Centres page (W1771) ──
    ins = ok(c.get("/api/v1/intelligence/insights"))
    #  no project: the route answers one onboarding insight, never an empty list, so the page shows that card
    assert ins.get("total_projects") == 0 and isinstance(ins.get("insights"), list), ins
    write("pages/coe/KnowledgeHub.fixture.json", {"insights": ins})

    #  ── the fabric's engine claim and a run row (W1771) ──
    fab = {"resources": ok(c.get("/api/v1/resources?")),
           "cell_availability": ok(c.get("/api/v1/resources/cell/availability")),
           "specifications": ok(c.get("/api/v1/resources/specifications"))}
    comp = c.post("/api/v1/resources/compose", json={
        "name": "W1761 made-up hive monitor", "usage_area": "synthesis", "resource_ids": ["genome", "digital_twin"],
        "config": {"genome": {"entity_name": "W1761 Made Up Hives"}}})
    assert comp.status_code in (200, 201), comp.text[:300]
    cid = comp.json()["id"]
    ran = ok(c.post(f"/api/v1/resources/compositions/{cid}/run",
                    json={"objective": "a made-up hive-health monitor for smallholders"}))   # its answer is not kept
    assert ran, "the run answered nothing"
    fab["compositions"] = ok(c.get("/api/v1/resources/compositions"))
    for x in fab["compositions"].get("compositions", []):
        x.pop("quality_assurance", None)     # the QA record (about 13 KB each), which the page does not read
    fab["runs"] = ok(c.get("/api/v1/resources/compositions/runs?limit=10"))
    fab["composition_id"] = cid
    write("pages/synthesis/ResourceFabric.engine.fixture.json", fab)

    #  ── the New-project form's default (W1771) ──
    from agentic_core.taxonomy import REALMS
    write("pages/projects/ProjectsHub.realms.fixture.json", {"realms": list(REALMS)})

print("next", f["plan"]["next"]["slot"], "held until", f["plan"]["next"].get("held_until"),
      "unheld", (f["plan"].get("next_unheld") or {}).get("slot"))
print("runs", [[(r.get("resource"), r.get("outcome"), r.get("encoded")) for r in h.get("real_resources", [])]
               for h in fab["runs"].get("runs", [])][:1])
