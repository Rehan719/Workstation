"""Capture VSBCockpit.listed.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976f_cockpit_capture.py TREE OUT).

W1976f (F06, part 6): the cockpit opened on an entity whose record is an OLD one (W753: made before new records were
stamped with the configured owner, under the single-user label; the label is given at the read and never stored), and
its repository panel (W586) once the repository is shipped and the entity's products are listed. A made-up entity is
established through Genesis (the heartbeat stopped, as the suite does; no model installed); its record is then written
back as the store holds an old one (the single-user label as its owner, no stamp), as test_w753_ writes its parent's;
its repository is shipped (POST .../repo/ship); one made-up objective with a KPI of its own is added on the Business
Plan (the refusal's own remedy); one made-up report is produced verbatim (no model); and the products are listed
(POST /marketplace/listings/from-entity/{id}). Every GET the cockpit makes on opening is kept, keyed by the path asked.
Virtual WST; no switch is given a value."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976fcock_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core import config as cfg               # noqa: E402
from agentic_core.api import vsb as vsb_api          # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402


def kept(r, ask=None):
    try:
        body = r.json()
    except ValueError:
        body = None
    return ({"request": ask} if ask is not None else {}) | {"status": r.status_code, "body": body}


out = {"answers": {}}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    r = c.post("/api/v1/genesis/establish", json={"problem": "W1976f made up: a bicycle repair co-op for one estate",
                                                  "ship_output": False, "name": "W1976f Bike Co-op"})
    assert r.status_code == 200, (r.status_code, r.text[:300])
    vid = r.json()["vsb_id"]
    out["vsb_id"] = vid
    rec = json.loads(open(vsb_api._vsb_path(vid), encoding="utf-8").read())
    cfg.atomic_write_json(vsb_api._vsb_path(vid), {k: v for k, v in {**rec, "owner_id": cfg.SINGLE_USER_LABEL}.items()
                                                    if k not in ("owner_stamped", "owner_stamp_basis")})
    out["shipped"] = kept(c.post(f"/api/v1/vsb/{vid}/repo/ship"))
    obj = {"scope": vid, "title": "W1976f made up: repair forty bicycles a month", "kpi": "bicycles repaired per month",
           "timeline": "90 days"}
    out["objective"] = kept(c.post("/api/v1/business-plan/objective", json=obj), obj)
    p = c.post("/api/v1/deliverables/produce", json={"type": "report", "title": "W1976f made-up repair guide",
                                                     "brief": "a made-up brief", "vsb_id": vid,
                                                     "content": "# W1976f made up\nproduced verbatim",
                                                     "source_served_by": "w1976f-capture"})
    assert p.status_code == 200, (p.status_code, p.text[:300])
    for path in ["/api/v1/vsb", "/api/v1/mgmt/standards", "/api/v1/bto/components", "/api/v1/deliverables/output-formats",
                 f"/api/v1/vsb/{vid}", f"/api/v1/business-plan?scope={vid}", f"/api/v1/economy/ledger/{vid}",
                 f"/api/v1/vsb/{vid}/repo", f"/api/v1/vsb/{vid}/repo/ship", "/api/v1/economy/living-vsbs",
                 f"/api/v1/deliverables?vsb_id={vid}"]:
        out["answers"][path] = kept(c.get(path))
    tree = (out["answers"][f"/api/v1/vsb/{vid}/repo"]["body"] or {}).get("files") or []
    out["listed"] = kept(c.post(f"/api/v1/marketplace/listings/from-entity/{vid}"))

stamp = out["answers"][f"/api/v1/vsb/{vid}"]["body"].get("owner_stamp") or {}
assert stamp.get("label") and stamp.get("stamped_at_creation") is False, stamp
assert out["shipped"]["status"] == 200 and out["objective"]["status"] == 200, (out["shipped"], out["objective"])
assert out["listed"]["status"] == 200 and out["listed"]["body"]["listed_count"] == 1, out["listed"]
assert out["answers"][f"/api/v1/vsb/{vid}/repo"]["status"] == 200, out["answers"][f"/api/v1/vsb/{vid}/repo"]
#  the capture's own data root is a path of the machine it ran on: it is kept as a placeholder, never the path
text = json.dumps(out, indent=1, ensure_ascii=False).replace(json.dumps(d)[1:-1], "<the capture's data root>")
open(OUT, "w", encoding="utf-8").write(text + "\n")
print("stamp:", json.dumps(stamp)[:200], "| repo keys:", sorted(out["answers"][f"/api/v1/vsb/{vid}/repo"]["body"])[:12],
      "| listed:", out["listed"]["body"].get("basis", "")[:120])
