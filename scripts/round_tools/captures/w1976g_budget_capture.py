"""Capture OrganismDashboard.budget.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976g_budget_capture.py TREE OUT).

W1976g (F06, part 7): the Organism page's work budget while entities have spent against it (W743: each busy entity's
own share and what binds it, busiest first, how many entities were measured, and the carrying capacity derived from
them, each with its basis in text). In the capture's own process (the heartbeat stopped, as the suite does), three
made-up runs are booked through the budget's own writer (work_budget.spend), as test_w743_ books them: two made-up
entities of one made-up owner and one of another. Then every read the Organism page makes on opening is kept, keyed by
the path asked, as {status, body}. No model installed; sign-in off (no switch is given a value)."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976gwb_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient              # noqa: E402
from agentic_core.app_mvp import app                   # noqa: E402
from agentic_core.organism import heartbeat as hb      # noqa: E402
from agentic_core.molecular import work_budget as wb   # noqa: E402


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


READS = ["/api/v1/organism/status", "/api/v1/organism/signals?n=30", "/api/v1/native-ai/homeostasis"]
out = {"answers": {}}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    wb.spend(seconds=45.0, owner_id="w1976g-made-up-owner-a", vsb_id="vsb-w1976g-made-up-1")
    wb.spend(seconds=1.0, owner_id="w1976g-made-up-owner-a", vsb_id="vsb-w1976g-made-up-2")
    wb.spend(seconds=7.0, owner_id="w1976g-made-up-owner-b", vsb_id="vsb-w1976g-made-up-3")
    for path in READS:
        out["answers"][path] = kept(c.get(path))

w = out["answers"]["/api/v1/organism/status"]["body"]["systems"]["work_budget"]
assert "unavailable" not in w and len(w["by_entity"]) == 3 and all(e.get("bound_by") for e in w["by_entity"]), w
assert w["by_entity"][0]["vsb_id"] == "vsb-w1976g-made-up-1", [e["vsb_id"] for e in w["by_entity"]]
assert w["carrying_capacity"].get("basis") and w["entities"].get("basis"), w
open(OUT, "w", encoding="utf-8", newline="\n").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print({k: str(w.get(k))[:200] for k in ("carrying_capacity", "entities")}, [e["bound_by"] for e in w["by_entity"]])
