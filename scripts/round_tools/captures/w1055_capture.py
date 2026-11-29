"""Capture VSBCockpit.chief.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1055_capture.py TREE OUT).

The cockpit's chief tab shows an entity's review gates, assembles its Board Pack and reads the pack's history, and
passes an instruction to the entity's Chief. Two entities are established through Genesis, the one door, each for
a made-up problem (the heartbeat stopped, as the suite does; no model installed), so that another can be opened; every
GET the cockpit makes on opening either on the chief tab is kept as its route answered. Kept too, in this order, for
the one the cockpit opens on (the first in the list with a board, as the page chooses): the Board Pack assembled as
the tab asks for it and the pack's two reads after it; the Chief instructed with a made-up instruction as the tab
sends it, and the route's field check of an instruction left out. Each answer is kept as {status, body}, keyed by
the path and query the cockpit asks. Nothing is deleted. Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1055cap_")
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
    for problem, name in (("W1055 made up: a tool library run by a residents' association", "W1055 Tool Library"),
                          ("W1055 made up: a repair cafe held once a month in a library", "W1055 Repair Cafe")):
        r = c.post("/api/v1/genesis/establish", json={"problem": problem, "ship_output": False, "name": name})
        assert r.status_code == 200, (r.status_code, r.text[:300])
        ids.append(r.json()["vsb_id"])
    for p in ["/api/v1/vsb", "/api/v1/mgmt/standards", "/api/v1/bto/components", "/api/v1/deliverables/output-formats",
              "/api/v1/economy/living-vsbs"]:
        out["answers"][p] = kept(c.get(p))
    #  the one the cockpit opens on, as it chooses: the first in the list with a board, else the first
    ents = out["answers"]["/api/v1/vsb"]["body"]["entities"]
    vid = next((e for e in ents if e.get("has_board")), ents[0])["vsb_id"]
    other = next(e for e in ids if e != vid)
    out["vsb_id"], out["other_id"] = vid, other
    for e in ids:
        for p in [f"/api/v1/vsb/{e}", f"/api/v1/business-plan?scope={e}", f"/api/v1/economy/ledger/{e}",
                  f"/api/v1/vsb/{e}/repo", f"/api/v1/vsb/{e}/repo/ship", f"/api/v1/deliverables?vsb_id={e}",
                  f"/api/v1/vsb/{e}/review-gates", f"/api/v1/vsb/{e}/board-packs", f"/api/v1/vsb/{e}/board-pack"]:
            out["answers"][p] = kept(c.get(p))

    out["assembled"] = kept(c.post(f"/api/v1/vsb/{vid}/board-pack"))
    out["packs_after"] = kept(c.get(f"/api/v1/vsb/{vid}/board-packs"))
    out["pack_after"] = kept(c.get(f"/api/v1/vsb/{vid}/board-pack"))

    owner = out["answers"][f"/api/v1/vsb/{vid}"]["body"].get("owner_id")
    ask = {"instruction": "W1055 made up: lend the ten most asked-for tools first and record every loan and return",
           "owner": owner or "the founder", "scope": vid, "cascade_to_ceo": True}
    out["ask"] = ask
    out["instructed"] = kept(c.post("/api/v1/board/chief/instruct", json=ask))
    out["instruct_refused"] = kept(c.post("/api/v1/board/chief/instruct",
                                          json={k: v for k, v in ask.items() if k != "instruction"}))

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("vsb_id", vid, "other", other)
for p, a in out["answers"].items():
    print(a["status"], p, "|", json.dumps(a["body"])[:150])
for k in ("assembled", "packs_after", "pack_after", "instructed", "instruct_refused"):
    print(k, out[k]["status"], json.dumps(out[k]["body"])[:400])
