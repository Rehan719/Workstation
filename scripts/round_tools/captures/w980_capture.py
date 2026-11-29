"""Capture Settings.fixture.json from the app's own routes, on a fresh isolated store (usage: w980_capture.py TREE OUT).

What the Settings page and its two panels read, and what they are answered:
  profile_empty          GET /api/v1/user/profile before anything is saved
  profile_put            PUT /api/v1/user/profile of a made-up profile (the answer the page shows the preamble from)
  profile_saved          GET /api/v1/user/profile after it
  ratifications_empty    GET /api/v1/avatar/ratifications before any approval
  ratification_recorded  POST /api/v1/avatar/ratifications of a made-up approval
  ratifications          GET /api/v1/avatar/ratifications after it
  goals                  GET /api/v1/avatar/balance-objectives (the Owner's reply goals; none here)
  protected_unnamed      GET /api/v1/economy/protected-entities before the Owner names any
  protected_refused      PUT naming an id that is no stored entity (its status and body)
  protected_put          PUT naming one entity this capture established in its own store (a made-up bakery)
  protected_named        GET /api/v1/economy/protected-entities after it
Made up for this capture; no person's text and no real entity."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w980cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

PROFILE = {"about_you": "w980 a made-up teacher, for the capture", "context": "a made-up primary school",
           "goals": "plan a term of fractions", "constraints": "one hour a week", "success_criteria": "the class can add halves"}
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

    out["profile_empty"] = ok(c.get("/api/v1/user/profile"))
    out["profile_put"] = ok(c.put("/api/v1/user/profile", json=PROFILE))
    out["profile_saved"] = ok(c.get("/api/v1/user/profile"))
    out["ratifications_empty"] = ok(c.get("/api/v1/avatar/ratifications"))
    out["ratification_recorded"] = ok(c.post("/api/v1/avatar/ratifications",
                                             json={"purpose": "w980 help me revise fractions, for the capture",
                                                   "modes": ["instructor"]}))
    out["ratifications"] = ok(c.get("/api/v1/avatar/ratifications"))
    out["goals"] = ok(c.get("/api/v1/avatar/balance-objectives"))
    out["protected_unnamed"] = ok(c.get("/api/v1/economy/protected-entities"))
    r = c.put("/api/v1/economy/protected-entities",
              json={"entities": {"w980-no-such-entity": "a made-up reason"}, "owner_confirms": True})
    out["protected_refused"] = {"status": r.status_code, "body": ok(r, 400)}
    est = ok(c.post("/api/v1/genesis/establish", json={
        "problem": "w980 a made-up street bakery selling bread, for the capture", "name": "W980 Capture Bakery",
        "domain": "enterprise", "ship_output": False}))
    vid = est["vsb_id"]
    out["protected_put"] = ok(c.put("/api/v1/economy/protected-entities",
                                    json={"entities": {vid: "the capture's own made-up enterprise"}, "owner_confirms": True}))
    out["protected_named"] = ok(c.get("/api/v1/economy/protected-entities"))

assert out["profile_empty"]["preamble_preview"] == "" and out["profile_saved"]["preamble_preview"], out["profile_saved"]
assert out["ratifications_empty"]["ratifications"] == [] and len(out["ratifications"]["ratifications"]) == 1
assert not out["goals"].get("objectives"), out["goals"]
assert out["protected_unnamed"]["state"] == "not_named" and out["protected_named"]["state"] == "named", (
    out["protected_unnamed"]["state"], out["protected_named"]["state"])
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured the profile empty and saved, one approval, the goals ({out['goals'].get('basis', '')[:60]}...), "
      f"the protected record unnamed, refused and named ({vid}); {os.path.getsize(OUT)} bytes")
