"""Capture VSBCockpit.chief.fixture.json and VSBCockpit.board.fixture.json from the app's own routes, on a fresh
isolated store (usage: w1713_capture.py TREE CHIEF_OUT BOARD_OUT). M08 (W1714, W1715).

As w1055_capture.py did: two entities are established through Genesis, the one door, each for a made-up problem (the
heartbeat stopped, as the suite does; no model installed); every GET the cockpit makes on opening either on the chief
tab is kept as its route answered, now with the entity's own Board and work-budget reads (W1715). For the one the
cockpit opens on: the Board Pack assembled and the pack's two reads after it; the Chief instructed through the
entity's own route as the tab sends it (W1714: no owner, no scope), and the route's field check of an instruction left
out. The Board fixture keeps the entity's Board read after that instruction, its work-budget read, the living roster,
the tending flag set off through the entity's tending route, and its refusal to turn the re-screen off. Each answer is
kept as {status, body}. Nothing is deleted. Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, CHIEF_OUT, BOARD_OUT = sys.argv[1], sys.argv[2], sys.argv[3]
d = tempfile.mkdtemp(prefix="w1713cap_")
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
board = {}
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
    ents = out["answers"]["/api/v1/vsb"]["body"]["entities"]
    vid = next((e for e in ents if e.get("has_board")), ents[0])["vsb_id"]
    other = next(e for e in ids if e != vid)
    out["vsb_id"], out["other_id"] = vid, other
    for e in ids:
        for p in [f"/api/v1/vsb/{e}", f"/api/v1/business-plan?scope={e}", f"/api/v1/economy/ledger/{e}",
                  f"/api/v1/vsb/{e}/repo", f"/api/v1/vsb/{e}/repo/ship", f"/api/v1/deliverables?vsb_id={e}",
                  f"/api/v1/vsb/{e}/review-gates", f"/api/v1/vsb/{e}/board-packs", f"/api/v1/vsb/{e}/board-pack",
                  f"/api/v1/vsb/{e}/board", f"/api/v1/vsb/{e}/work-budget"]:
            out["answers"][p] = kept(c.get(p))

    out["assembled"] = kept(c.post(f"/api/v1/vsb/{vid}/board-pack"))
    out["packs_after"] = kept(c.get(f"/api/v1/vsb/{vid}/board-packs"))
    out["pack_after"] = kept(c.get(f"/api/v1/vsb/{vid}/board-pack"))

    ask = {"instruction": "W1055 made up: lend the ten most asked-for tools first and record every loan and return",
           "cascade_to_ceo": True}
    out["ask"] = ask
    out["instructed"] = kept(c.post(f"/api/v1/vsb/{vid}/chief/instruct", json=ask))
    out["instruct_refused"] = kept(c.post(f"/api/v1/vsb/{vid}/chief/instruct",
                                          json={k: v for k, v in ask.items() if k != "instruction"}))

    board = {"answers": dict(out["answers"]), "vsb_id": vid, "other_id": other}
    board["answers"][f"/api/v1/vsb/{vid}/board"] = kept(c.get(f"/api/v1/vsb/{vid}/board"))
    board["answers"][f"/api/v1/vsb/{vid}/work-budget"] = kept(c.get(f"/api/v1/vsb/{vid}/work-budget"))
    board["answers"]["/api/v1/economy/living-vsbs"] = kept(c.get("/api/v1/economy/living-vsbs"))
    board["tending_off_ask"] = {"auto_economy": False}
    board["tending_off"] = kept(c.post(f"/api/v1/vsb/{vid}/tending", json={"auto_economy": False}))
    board["rescreen_refused"] = kept(c.post(f"/api/v1/vsb/{vid}/tending", json={"auto_compliance": False}))
    board["tending_on"] = kept(c.post(f"/api/v1/vsb/{vid}/tending", json={"auto_economy": True}))

open(CHIEF_OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
open(BOARD_OUT, "w", encoding="utf-8").write(json.dumps(board, indent=1, ensure_ascii=False) + "\n")
print("vsb_id", vid, "other", other)
for k in ("assembled", "instructed", "instruct_refused"):
    print(k, out[k]["status"], json.dumps(out[k]["body"])[:160])
for k in ("tending_off", "rescreen_refused", "tending_on"):
    print(k, board[k]["status"], json.dumps(board[k]["body"])[:160])
print("board", board["answers"][f"/api/v1/vsb/{vid}/board"]["status"],
      len(board["answers"][f"/api/v1/vsb/{vid}/board"]["body"].get("recent_directives") or []))
