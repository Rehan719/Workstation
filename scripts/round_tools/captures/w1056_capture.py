"""Capture VSBCockpit.org.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1056_capture.py TREE OUT).

The cockpit's organisation tab lists the sections of an entity's body that are not written, each with a box for the
founder's own words, and edits the entity's delivery cascade. Two entities are established through Genesis, the one
door, each for a made-up problem (the heartbeat stopped, as the suite does; no model installed), so that another can
be opened; every GET the cockpit makes on opening either is kept as its route answered, with each entity's cascade as
the editor reads it. Kept too, in this order, for the one the cockpit opens on (the first in the list with a board, as
the page chooses): its cascade saved with one stage's instruction edited, as the editor sends it, and the entity read
again; one section written in made-up words and the entity read again; the route's refusal of a section too short to
be a founder's words; and the cascade route's refusals to read and to save a cascade it does not hold. Each answer is kept as
{status, body}, keyed by the path and query the cockpit asks. Nothing is deleted. Made up for this capture; no
person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1056cap_")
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
    for problem, name in (("W1056 made up: a lift-share board for a village's commuters", "W1056 Lift Share"),
                          ("W1056 made up: a seed library kept in a school's entrance hall", "W1056 Seed Library")):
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
                  f"/api/v1/vsb/{e}/repo", f"/api/v1/vsb/{e}/repo/ship", f"/api/v1/deliverables?vsb_id={e}"]:
            out["answers"][p] = kept(c.get(p))
        cid = out["answers"][f"/api/v1/vsb/{e}"]["body"]["native_swarm"]["cascade_id"]
        out["answers"][f"/api/v1/resources/swarm/{cid}"] = kept(c.get(f"/api/v1/resources/swarm/{cid}"))
    cid = out["answers"][f"/api/v1/vsb/{vid}"]["body"]["native_swarm"]["cascade_id"]
    out["cascade_id"] = cid

    #  the editor sends the stages it read, each as {role, instruction, model when it has one}, one instruction edited
    read = out["answers"][f"/api/v1/resources/swarm/{cid}"]["body"]["stages"]
    stages = [dict({"role": s.get("role") or "", "instruction": s.get("instruction") or ""},
                   **({"model": str(s["model"])} if s.get("model") else {})) for s in read]
    stages[0]["instruction"] = "W1056 made up: lead with the seeds the school's pupils asked for this term"
    out["save_ask"] = {"stages": stages}
    out["saved"] = kept(c.put(f"/api/v1/resources/swarm/{cid}", json=out["save_ask"]))
    out["after_save"] = kept(c.get(f"/api/v1/vsb/{vid}"))

    out["body_ask"] = {"section": "design",
                       "text": "W1056 made up: a shelf of labelled envelopes by the door, one row for each season"}
    out["body_saved"] = kept(c.post(f"/api/v1/vsb/{vid}/body/design", json={"text": out["body_ask"]["text"]}))
    out["after_body"] = kept(c.get(f"/api/v1/vsb/{vid}"))
    out["body_refused"] = kept(c.post(f"/api/v1/vsb/{vid}/body/operations", json={"text": "seeds"}))
    out["read_refused"] = kept(c.get("/api/v1/resources/swarm/swarm-w1056-not-held"))
    out["save_refused"] = kept(c.put("/api/v1/resources/swarm/swarm-w1056-not-held", json=out["save_ask"]))

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("vsb_id", vid, "other", other, "cascade", cid)
for p, a in out["answers"].items():
    print(a["status"], p, "|", json.dumps(a["body"])[:120])
for k in ("saved", "after_save", "body_saved", "after_body", "body_refused", "read_refused", "save_refused"):
    print(k, out[k]["status"], json.dumps(out[k]["body"])[:300])
