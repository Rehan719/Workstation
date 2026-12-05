"""Capture EconomyOperations.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1000_capture.py TREE OUT).

The economy operations panels hold an entity's venture portfolio (its holdings, the returns recorded on them, and the
candidates the next cycle's allocation draws on) and its transfers to the owner's other entities (the transfer itself,
any debited transfer awaiting completion, and where the entity's recorded credits came from). Two made-up entity
records are written through the entity store's own writer (vsb._save_vsb; the spawn route is retired) and
registered as living entities (living_vsbs.register, the roster's one writer), then what the
two panels read when they open for the first:
  portfolio    GET  /api/v1/economy/ventures/portfolio?vsb_id=A
  candidates   GET  /api/v1/economy/ventures/candidates?vsb_id=A&top=5
  open         GET  /api/v1/economy/transfers/open?from_vsb=A
  intake       GET  /api/v1/economy/transfers/intake-sources?vsb_id=A
and one transfer from the first to the second, kept as {status, body} whatever it answers:
  transfer     POST /api/v1/economy/transfer
Made up for this capture; no person's text."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1000cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.api import vsb as V                # noqa: E402
from agentic_core.economy import living_vsbs as LV  # noqa: E402

A, B = "vsb-w1000-orchard", "vsb-w1000-press"
NAMES = {A: "W1000 made-up orchard", B: "W1000 made-up cider press"}
for vid, name in NAMES.items():
    V._save_vsb({"vsb_id": vid, "name": name, "owner_id": "default", "domain": "enterprise",
                 "challenge": f"{name} - made up for a capture"})
    LV.register(vid, name=name)                      # a transfer goes only to a registered living entity

out = {"entities": [{"vsb_id": v, "name": n} for v, n in NAMES.items()]}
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

    out["portfolio"] = ok(c.get(f"/api/v1/economy/ventures/portfolio?vsb_id={A}"))
    out["candidates"] = ok(c.get(f"/api/v1/economy/ventures/candidates?vsb_id={A}&top=5"))
    out["open"] = ok(c.get(f"/api/v1/economy/transfers/open?from_vsb={A}"))
    out["intake"] = ok(c.get(f"/api/v1/economy/transfers/intake-sources?vsb_id={A}"))
    r = c.post("/api/v1/economy/transfer", json={"from_vsb": A, "to_vsb": B, "amount": 5, "memo": "W1000 made-up"})
    out["transfer"] = {"status": r.status_code, "body": r.json(),
                       "headers": {k: v for k, v in r.headers.items() if k.lower().startswith("x-transfer")}}

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
pf, ca = out["portfolio"], out["candidates"]
print(f"captured: portfolio keys {sorted(pf)}; {len(pf.get('holdings', []))} holdings; "
      f"{len(ca.get('candidates', []))} candidates (demo: {ca.get('using_demo_candidates')}); open {len(out['open'].get('open', []))}; "
      f"intake keys {sorted(out['intake'])}; transfer -> {out['transfer']['status']}; {os.path.getsize(OUT)} bytes")
