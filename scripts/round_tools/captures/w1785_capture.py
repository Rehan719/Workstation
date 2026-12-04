"""W1785 - capture what the pricing page reads (usage: w1785_capture.py TREE OUT). A fresh isolated store with no model,
the heartbeat stopped as the suite does. Sign-in is answered as on, in this process only, the way the guards do it:
the sign-in check and the signed-in person are replaced by a made-up founder (role user) or a made-up administrator,
and the pricing surfaces' hold opens for both (as for review accounts); no switch is given a value. Each answer is
kept as {url, status, body}:
  founder_usage      GET /api/v1/pricing/usage/{vsb_id}                          the founder's entity's month of AI work
  founder_terms      GET /api/v1/pricing/terms                                   the founder's view: no operating figure
  founder_estimate   GET /api/v1/pricing/estimate?commercial=true&distributing=true
  founder_estimate_nd GET /api/v1/pricing/estimate?commercial=false&distributing=false
  admin_terms        GET /api/v1/pricing/terms                                   with the operating offer, labelled
  admin_would_bill   GET /api/v1/pricing/would-bill                              every figure HYPOTHETICAL
Nothing is charged by any read: the routes post nothing."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1785cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core import holds                       # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.auth import core                   # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402


def kept(url, r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"url": url, "status": r.status_code, "body": body}


who = {"u": {"username": "w1785-founder", "role": "user"}}
app.dependency_overrides[core.get_current_user] = lambda: who["u"]
core.auth_enabled = lambda: True                     # answered as on in this process only, as a guard's monkeypatch
_real_open = holds.is_open
holds.is_open = lambda hid, u: isinstance(u, dict) or _real_open(hid, u)     # the made-up accounts as review accounts
out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    e = c.post("/api/v1/genesis/establish", json={"problem": "W1785 a made-up village bakery", "name": "W1785 Bakery",
                                                   "ship_output": False, "entity_type": "ltd"})
    assert e.status_code == 200, e.text[:300]
    vid = e.json()["vsb_id"]
    out["founder_usage"] = kept(f"/api/v1/pricing/usage/{vid}", c.get(f"/api/v1/pricing/usage/{vid}"))
    for key, url in (("founder_terms", "/api/v1/pricing/terms"),
                     ("founder_estimate", "/api/v1/pricing/estimate?commercial=true&distributing=true"),
                     ("founder_estimate_nd", "/api/v1/pricing/estimate?commercial=false&distributing=false")):
        out[key] = kept(url, c.get(url))
    who["u"] = {"username": "w1785-admin", "role": "admin"}
    for key, url in (("admin_terms", "/api/v1/pricing/terms"), ("admin_would_bill", "/api/v1/pricing/would-bill")):
        out[key] = kept(url, c.get(url))
assert all(v["status"] == 200 for v in out.values()), {k: v["status"] for k, v in out.items()}
assert out["founder_terms"]["body"]["operating_offer"] is None and out["admin_terms"]["body"]["operating_offer"]
assert out["admin_would_bill"]["body"]["label"] == "HYPOTHETICAL"
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print({k: v["status"] for k, v in out.items()})
