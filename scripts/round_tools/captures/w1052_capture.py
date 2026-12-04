"""Capture VSBCockpit.chat.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1052_capture.py TREE OUT).

The cockpit's chat tab puts a person's message to the entity's avatar. An entity is established through Genesis, the
one door, for a made-up problem (the heartbeat stopped, as the suite does; no model installed), and every GET the
cockpit makes on opening it is kept as its route answered. Kept too: the avatar's answer to one made-up message as
the tab sends it, and the route's field check of a message left out. Each answer is kept as {status, body}, keyed
by the path and query the cockpit asks."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1052cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
import agentic_core.api.vsb as VSB                    # noqa: E402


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

    r = c.post("/api/v1/genesis/establish", json={"problem": "W1052 made up: a repair cafe held in a library on Saturdays",
                                                  "ship_output": False, "name": "W1052 Repair Cafe"})
    assert r.status_code == 200, (r.status_code, r.text[:300])
    vid = r.json()["vsb_id"]
    out["vsb_id"] = vid
    for p in ["/api/v1/vsb", "/api/v1/mgmt/standards", "/api/v1/bto/components", "/api/v1/deliverables/output-formats",
              f"/api/v1/vsb/{vid}", f"/api/v1/business-plan?scope={vid}", f"/api/v1/economy/ledger/{vid}",
              f"/api/v1/vsb/{vid}/repo", f"/api/v1/vsb/{vid}/repo/ship", "/api/v1/economy/living-vsbs",
              f"/api/v1/deliverables?vsb_id={vid}"]:
        out["answers"][p] = kept(c.get(p))

    ask = {"message": "W1052 made up: what should the repair cafe track first?", "context": "vsb", "vsb_id": vid}
    out["ask"] = ask
    out["answered"] = kept(c.post("/api/v1/avatar/chat", json=ask))
    out["refused"] = kept(c.post("/api/v1/avatar/chat", json={"context": "vsb", "vsb_id": vid}))

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("vsb_id", vid)
for p, a in out["answers"].items():
    print(a["status"], p, "|", json.dumps(a["body"])[:110])
ab = out["answered"]["body"] or {}
print("answered", out["answered"]["status"], {k: ab.get(k) for k in ("served_by", "is_external", "language")}, str(ab.get("response"))[:140].replace("\n", "|"))
print("refused", out["refused"]["status"], json.dumps(out["refused"]["body"])[:200])
