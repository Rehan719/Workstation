"""Capture SovereignEvolution.fixture.json from the app's own routes, on a fresh isolated store (usage:
w2004_capture.py TREE OUT). W992's capture, and W2004's (P7.5) two answers after it.

What the Sovereign Evolution page reads and does, and what it is answered:
  roadmap_none   GET  /api/v1/sovereign-evolution/roadmap  no cycle has run: the route's message, and no roadmap
  heartbeat      GET  /api/v1/heartbeat/status             the levers (auto_evolve) and whether the heartbeat runs; the
                                                           heartbeat is stopped by this capture, as the suite does
  cycle          POST /api/v1/sovereign-evolution/cycle    one cycle, no focus, not submitted to Change Control
  roadmap        GET  /api/v1/sovereign-evolution/roadmap  the roadmap that cycle left, with its commissions read now
  cycle_dormant  POST /api/v1/sovereign-evolution/cycle    W2004: a cycle whose every directive matches a commission
                                                           already resolved (the floor's maintenance default, its
                                                           commission proposed and deferred in-process first, as an
                                                           actor would), so the cycle is dormant
Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w2004cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.api import commissions as cm       # noqa: E402
from agentic_core.api import sovereign_evolution as se   # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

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
        assert r.status_code == code, (r.request.method, r.request.url, r.status_code, r.text[:300])
        return r.json()

    out["roadmap_none"] = ok(c.get("/api/v1/sovereign-evolution/roadmap"))
    out["heartbeat"] = ok(c.get("/api/v1/heartbeat/status"))
    out["cycle"] = ok(c.post("/api/v1/sovereign-evolution/cycle", json={"focus": "", "submit_to_change_control": False}))
    out["roadmap"] = ok(c.get("/api/v1/sovereign-evolution/roadmap"))
    for dr in out["cycle"]["ceo_directives"]:
        k = cm.propose(source_kind="seo_directive", source_ref={"capture": "w2004"}, need=se.directive_need(dr),
                       criteria=[], by_principal="w2004 capture")
        cm.transition(k["id"], "proposed", "deferred", {"reason": "made up for this capture: resolved by deferral"}, None)
    out["cycle_dormant"] = ok(c.post("/api/v1/sovereign-evolution/cycle", json={"focus": "", "submit_to_change_control": True}))

h = out["heartbeat"]
assert isinstance(h.get("auto_evolve"), bool) and isinstance(h.get("running"), bool), {k: h.get(k) for k in ("auto_evolve", "running")}
assert out["roadmap_none"].get("roadmap") is None and out["roadmap_none"].get("message"), out["roadmap_none"]
assert "ceo_directives" in out["cycle"], sorted(out["cycle"])
assert out["roadmap"]["commissions"]["read"] is True, out["roadmap"].get("commissions")
assert out["cycle_dormant"].get("state") == "dormant", out["cycle_dormant"].get("state")
open(OUT, "w", encoding="utf-8", newline="\n").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured: auto_evolve {h['auto_evolve']}, running {h['running']}; roadmap keys {len(out['roadmap'])}, "
      f"{len(out['cycle']['ceo_directives'])} directives after the cycle, then a dormant cycle; {os.path.getsize(OUT)} bytes")
