"""Capture ResourceFabric.spec.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976f_fabric_capture.py TREE OUT).

W1976f (F06, part 6): the Resource Fabric's run history and compose preview in the states W766 and W641 name, on the
native floor (the heartbeat stopped, as the suite does; no model installed):
  - a made-up objective's proposal is KEPT (POST /resources/specifications, for one capability the cell proposes one
    engine for, found as the guards find it), composed, and run from that kept proposal;
  - a second run from it is refused before anything runs: the constitutional pre-gate is made to halt in this capture's
    own process (as the guards drive a halt), and the fabric records the refusal;
  - a compose preview of a resource whose branch is taken away in this process (as test_w641_ takes one away), which
    the preview names as one the fabric will not run;
  - with the availability check made to fail in this process (as test_w641_ makes it fail): a preview that says it did
    not check, and the resource list, every row of which says its engine run was not checked.
Every read the page makes on opening is kept, and the history read after the two runs. No switch is given a value."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976ffab_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.ai import gateway as gw            # noqa: E402
from agentic_core.api import instrument_cell as ic   # noqa: E402
from agentic_core.api import resource_fabric as fab  # noqa: E402

out = {}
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

    eng = tag = None
    for r in fab._REGISTRY:
        if eng is None and fab._resource_kind(r["id"]) == "facility_run":
            for t in r["capabilities"]:
                if [s["id"] for s in ic.select([t], app)["selected"]] == [r["id"]]:
                    eng, tag = r["id"], t
                    break
    assert eng, "no engine is proposed alone for one of its capabilities"
    spec = ok(c.post("/api/v1/resources/specifications", json={
        "objective": "W1976f made up: a hive-health monitor for smallholders", "required_capabilities": [tag]}))
    comp = c.post("/api/v1/resources/compose", json={"name": "W1976f made-up hive monitor", "resource_ids": [eng],
                                                     "usage_area": fab._BY_ID[eng]["usable_in"][0]})
    assert comp.status_code in (200, 201), comp.text[:300]
    cid = comp.json()["id"]
    named = {"specification_id": spec["id"], "specification_digest": spec["digest"]}
    ran = ok(c.post(f"/api/v1/resources/compositions/{cid}/run", json={"objective": "W1976f made up", **named}))
    real_gate = gw.console_pre_gate
    gw.console_pre_gate = lambda agent: {"refused_reason": "W1976f made up: the pre-gate halted in this capture"}
    try:
        refused = ok(c.post(f"/api/v1/resources/compositions/{cid}/run", json={"objective": "W1976f made up", **named}))
    finally:
        gw.console_pre_gate = real_gate
    assert refused.get("refused") is True and not ran.get("refused"), (refused, ran.get("refused"))

    out["specifications"] = ok(c.get("/api/v1/resources/specifications"))
    out["compositions"] = ok(c.get("/api/v1/resources/compositions"))
    for x in out["compositions"].get("compositions", []):
        x.pop("quality_assurance", None)     # the QA record, which the page does not read (as w1761_capture.py cuts it)
    out["runs"] = ok(c.get("/api/v1/resources/compositions/runs?limit=10"))
    out["cell_availability"] = ok(c.get("/api/v1/resources/cell/availability"))
    out["resources"] = ok(c.get("/api/v1/resources?"))
    out["engine"] = eng

    def preview(ids):
        ask = {"name": "W1976f made-up preview", "resource_ids": ids, "usage_area": fab._BY_ID[ids[0]]["usable_in"][0]}
        return {"request": ask, "body": ok(c.post("/api/v1/resources/compose/simulate", json=ask))}

    real_ids = ic._handler_ids
    ic._handler_ids = lambda: real_ids() - {eng}
    try:
        out["simulate_not_run"] = preview([eng])
    finally:
        ic._handler_ids = real_ids
    real_av = ic.availability

    def _boom(*_a, **_k):
        raise RuntimeError("W1976f made-up failure of the availability check")
    ic.availability = _boom
    try:
        out["simulate_unchecked"] = preview([eng])
        out["resources_unchecked"] = ok(c.get("/api/v1/resources?"))
    finally:
        ic.availability = real_av

hist = out["runs"]["runs"]
assert [bool(h.get("refused")) for h in hist[:2]] == [True, False] or [bool(h.get("refused")) for h in hist[:2]] == [False, True], hist[:2]
assert all((h.get("specification") or {}).get("specification_id") == spec["id"] for h in hist[:2]), [h.get("specification") for h in hist[:2]]
assert [e["id"] for e in out["simulate_not_run"]["body"]["model"]["engines_not_run_by_fabric"]] == [eng]
assert out["simulate_unchecked"]["body"]["model"]["engines_not_run_basis"].startswith("NOT CHECKED")
assert all(r["fabric_runs_engine"] is None for r in out["resources_unchecked"]["resources"])
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("engine", eng, "| runs", [(h["run_id"][:16], h.get("refused")) for h in hist[:2]], "|", os.path.getsize(OUT), "bytes")
