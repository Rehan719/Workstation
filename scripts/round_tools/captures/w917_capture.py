"""Capture ResourceFabric.fixture.json from the app's own routes, on a fresh isolated store, in a tree that carries
W915-W917 (usage: w917_capture.py TREE OUT). Three compositions are saved:
- one with an expiry, never run (provisioned);
- one run, with no expiry (operating);
- one run, then expired, with the expiry recorded by a real beat fired at its own route.
The answers kept are GET /api/v1/resources/compositions, GET /api/v1/resources (trimmed to the resource the
compositions hold, its shape kept), and the two reads the instrument panel on the same page makes on mount
(/api/v1/resources/cell/availability, its per-resource list trimmed the same way, and
/api/v1/resources/specifications). Each composition is trimmed to the fields the page reads: quality_assurance (the
QA record, about 13 KB each) is left out, and model keeps only unset_params. Only the fabric's own clock is moved."""
import asyncio
import json
import os
import sys
import tempfile
import time

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w917cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.api import resource_fabric as rf   # noqa: E402


def stamp(epoch):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    soon = time.time() + 3600
    later = soon + 60
    fresh = c.post("/api/v1/resources/compose", json={"name": "Weekly compliance read", "resource_ids": ["compliance"],
                                                      "expires_at": stamp(later + 86400)}).json()
    used = c.post("/api/v1/resources/compose", json={"name": "Standing compliance read",
                                                     "resource_ids": ["compliance"]}).json()
    ended = c.post("/api/v1/resources/compose", json={"name": "One-off compliance probe", "resource_ids": ["compliance"],
                                                      "expires_at": stamp(soon)}).json()
    for x in (used, ended):
        r = c.post(f"/api/v1/resources/compositions/{x['id']}/run", json={"objective": "read the compliance position"})
        assert r.status_code == 200 and not r.json().get("refused"), r.text[:300]
    rf._lifecycle_clock = lambda: later
    beat = c.post("/api/v1/heartbeat/beat").json()
    assert f"composition_expired:{ended['id']}" in beat["actions"], beat["actions"]
    comps = c.get("/api/v1/resources/compositions").json()
    res = c.get("/api/v1/resources").json()
    res = {**res, "resources": [r for r in res.get("resources", []) if r.get("id") == "compliance"]}
    #  the instrument panel on the same page reads these two on mount
    avail = c.get("/api/v1/resources/cell/availability").json()
    avail = {**avail, "resources": [r for r in avail.get("resources", []) if r.get("id") == "compliance"]}
    specs = c.get("/api/v1/resources/specifications").json()
    for x in comps["compositions"]:                     # what the page reads, nothing typed
        x.pop("quality_assurance", None)
        x["model"] = {k: v for k, v in (x.get("model") or {}).items() if k == "unset_params"}
    states = sorted(x["lifecycle"]["state"] for x in comps["compositions"])
    assert states == ["expired", "operating", "provisioned"], states

with open(OUT, "w", encoding="utf-8", newline="\n") as f:
    json.dump({"compositions": comps, "resources": res, "cell_availability": avail, "specifications": specs}, f,
              indent=1, ensure_ascii=False)
    f.write("\n")
print("captured", OUT, os.path.getsize(OUT), "bytes;", states)
