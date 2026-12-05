"""Capture InstrumentCellPanel.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1061_capture.py TREE OUT).

The Resource Fabric's instrument cell shows which resources the fabric can run, proposes the smallest set for an
objective, keeps a proposal as a specification, and checks a recorded run against criteria. What each route answered
(the heartbeat stopped, as the suite does; no model installed), in this order: every read the panel makes on opening;
a proposal for a made-up objective with no capability stated (the suggestions), and one with the first suggestion
stated, as the panel sends each; that proposal kept as a specification, as the panel sends it, the specifications read
again and the kept one opened; a proposal for the second suggestion, kept beside it; and the availability route's own 500 and the specifications route's own 503 when their read
fails inside (the availability made to raise; the specifications store made unreadable for one read and put back).
Each answer is kept as {status, body}; of the availability, each resource keeps the fields the panel reads. Nothing is
deleted. Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1061cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
import agentic_core.api.instrument_cell as IC         # noqa: E402
import agentic_core.api.resource_fabric as RF         # noqa: E402


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


OBJECTIVE = "W1061 made up: a risk ranking of a village hall's booking requests each week"
out = {"objective": OBJECTIVE}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    out["availability"] = kept(c.get("/api/v1/resources/cell/availability"))
    out["runs"] = kept(c.get("/api/v1/resources/compositions/runs?limit=10"))
    out["specifications"] = kept(c.get("/api/v1/resources/specifications"))

    out["ask_open"] = {"objective": OBJECTIVE, "required_capabilities": []}
    out["proposed_open"] = kept(c.post("/api/v1/resources/cell/propose", json=out["ask_open"]))
    body = out["proposed_open"]["body"] or {}
    sugg = body.get("suggested_requirements") or []
    first = sugg[0].get("capability") if sugg else None
    out["first_suggestion"] = first
    out["ask_stated"] = {"objective": OBJECTIVE, "required_capabilities": [first] if first else []}
    out["proposed_stated"] = kept(c.post("/api/v1/resources/cell/propose", json=out["ask_stated"]))
    sel = (out["proposed_stated"]["body"] or {}).get("selection") or {}
    out["keep_ask"] = {"objective": (out["proposed_stated"]["body"] or {}).get("objective") or OBJECTIVE,
                       "required_capabilities": sel.get("requirements") or out["ask_stated"]["required_capabilities"],
                       "acceptance_criteria": []}
    out["kept"] = kept(c.post("/api/v1/resources/specifications", json=out["keep_ask"]))
    out["specifications_after"] = kept(c.get("/api/v1/resources/specifications"))
    sid = (out["kept"]["body"] or {}).get("id")
    if sid:
        out["specification"] = kept(c.get(f"/api/v1/resources/specifications/{sid}"))
    #  a second proposal, for the second suggestion, kept beside the first
    second = sugg[1].get("capability") if len(sugg) > 1 else None
    out["second_suggestion"] = second
    out["ask_second"] = {"objective": OBJECTIVE, "required_capabilities": [second] if second else []}
    out["proposed_second"] = kept(c.post("/api/v1/resources/cell/propose", json=out["ask_second"]))
    sel2 = (out["proposed_second"]["body"] or {}).get("selection") or {}
    out["keep_second_ask"] = {"objective": (out["proposed_second"]["body"] or {}).get("objective") or OBJECTIVE,
                              "required_capabilities": sel2.get("requirements") or out["ask_second"]["required_capabilities"],
                              "acceptance_criteria": []}
    out["kept_second"] = kept(c.post("/api/v1/resources/specifications", json=out["keep_second_ask"]))

    #  the specifications store made unreadable for one read, so the route says its own 503; the store's bytes are
    #  put back as they were (a temporary store made for this capture)
    store = RF._spec_store()
    held = open(store, "rb").read() if os.path.exists(store) else None
    open(store, "w", encoding="utf-8").write("{ W1061 capture: not JSON")
    try:
        out["specifications_failed"] = kept(c.get("/api/v1/resources/specifications"))
    finally:
        if held is None:
            os.replace(store, store + ".w1061-unreadable")
        else:
            open(store, "wb").write(held)
    out["specifications_again"] = kept(c.get("/api/v1/resources/specifications"))

    real = IC.availability

    def _fails_inside(*a, **k):
        raise RuntimeError("W1061 capture: the availability's read made to fail inside the route")
    IC.availability = _fails_inside
    try:
        out["availability_failed"] = kept(c.get("/api/v1/resources/cell/availability"))
    finally:
        IC.availability = real

#  what is kept of the availability: each resource's fields the panel reads (its Avail interface); the declared needs
#  themselves (a list per resource, most of the answer's size) are left out, and every other field is as answered
READS = ("id", "name", "state", "reason", "endpoint_state", "endpoint_basis", "not_checked", "needs_declared",
         "needs_state", "needs_basis", "needs_per_run", "needs_narrowed", "checked", "checked_basis")
for _k in ("availability",):
    _b = out[_k]["body"]
    _b["resources"] = [{f: r[f] for f in READS if f in r} for r in _b["resources"]]
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
for k, v in out.items():
    if isinstance(v, dict) and "status" in v:
        print(k, v["status"], json.dumps(v["body"])[:260])
    else:
        print(k, json.dumps(v)[:200])
