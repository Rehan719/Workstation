"""Capture VSBCockpit.repo.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1057_capture.py TREE OUT).

The cockpit's transformation tab shows an entity's repository (its declared tree, a file opened from it, whether the
shipped body is current) and lists the entity's products on the marketplace. Two entities are established through
Genesis, the one door, each for a made-up problem (the heartbeat stopped, as the suite does; no model installed), so
that another can be opened; the one the cockpit opens on (the first in the list with a board, as the page chooses)
has its repository shipped through the route the tab's Ship button calls. Every GET the cockpit makes on opening
either is kept as its route answered, after that ship. Kept too, for the shipped one: the ship's own answer, one file
of its tree as the panel opens it, and its products listed as the tab asks. Each answer is kept as {status, body},
keyed by the path and query the cockpit asks; the file as {status, text, bytes}. Nothing is deleted. Made up for
this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1057cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


out = {"answers": {}}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    ids = []
    #  the list is newest first, so the one the cockpit opens on is the second established
    for problem, name in (("W1057 made up: a toy swap held each half-term in a church hall", "W1057 Toy Swap"),
                          ("W1057 made up: a community fridge kept by a corner shop", "W1057 Community Fridge")):
        r = c.post("/api/v1/genesis/establish", json={"problem": problem, "ship_output": False, "name": name})
        assert r.status_code == 200, (r.status_code, r.text[:300])
        ids.append(r.json()["vsb_id"])
    ents = c.get("/api/v1/vsb").json()["entities"]
    vid = next((e for e in ents if e.get("has_board")), ents[0])["vsb_id"]
    other = next(e for e in ids if e != vid)
    out["vsb_id"], out["other_id"] = vid, other

    out["shipped"] = kept(c.post(f"/api/v1/vsb/{vid}/repo/ship", json={}))
    assert out["shipped"]["status"] == 200, out["shipped"]
    for p in ["/api/v1/vsb", "/api/v1/mgmt/standards", "/api/v1/bto/components", "/api/v1/deliverables/output-formats",
              "/api/v1/economy/living-vsbs"]:
        out["answers"][p] = kept(c.get(p))
    for e in ids:
        for p in [f"/api/v1/vsb/{e}", f"/api/v1/business-plan?scope={e}", f"/api/v1/economy/ledger/{e}",
                  f"/api/v1/vsb/{e}/repo", f"/api/v1/vsb/{e}/repo/ship", f"/api/v1/deliverables?vsb_id={e}"]:
            out["answers"][p] = kept(c.get(p))

    tree = out["answers"][f"/api/v1/vsb/{vid}/repo"]["body"]["tree"]
    path = "README.md" if "README.md" in tree else tree[0]
    r = c.get(f"/api/v1/vsb/{vid}/repo/file", params={"path": path})
    out["file"] = {"path": path, "status": r.status_code, "text": r.text, "bytes": r.headers.get("x-repo-bytes")}
    out["listed"] = kept(c.post(f"/api/v1/marketplace/listings/from-entity/{vid}", json={}))

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("vsb_id", vid, "other", other)
for p, a in out["answers"].items():
    print(a["status"], p, "|", json.dumps(a["body"])[:120])
print("shipped", out["shipped"]["status"], json.dumps(out["shipped"]["body"])[:300])
print("file", out["file"]["path"], out["file"]["status"], out["file"]["bytes"], out["file"]["text"][:120].replace("\n", " / "))
print("listed", out["listed"]["status"], json.dumps(out["listed"]["body"])[:300])
