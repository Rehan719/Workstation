"""Capture DeliveryMethod.fixture.json from the app's own routes, on a fresh isolated store (usage:
w974_capture.py TREE OUT).

What the Delivery Method page reads, in the order a person meets it:
  method            GET /api/v1/method - every lesson with the defect that produced it, the mechanisms, the
                    enforcement share
  classes           GET /api/v1/method/defect-classes
  forecast          GET /api/v1/method/forecast - what the pace figure cannot know
  learning_none     GET /api/v1/method/learning on a store where no breach is recorded
  learning_breached the same read after two lessons nothing enforces were recorded broken: one once, one three
                    times (the threshold). Recorded with submit_to_change_control false, so no change is raised
                    in the capture's store; the threshold is read from the count, as the route reads it."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w974cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
from agentic_core.api import method as M             # noqa: E402

out = {}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    def get(path):
        r = c.get(path)
        assert r.status_code == 200, (path, r.text[:300])
        return r.json()

    out["method"] = get("/api/v1/method")
    out["classes"] = get("/api/v1/method/defect-classes")
    out["forecast"] = get("/api/v1/method/forecast")
    out["learning_none"] = get("/api/v1/method/learning")
    assert out["learning_none"]["breached"] == [], out["learning_none"]["breached"]
    unenforced = [l["id"] for l in out["method"]["lessons"] if not (l.get("enforced_by") or "").strip()]
    once, thrice = unenforced[0], unenforced[1]
    for lesson, n in ((once, 1), (thrice, M.ESCALATE_AT)):
        for _ in range(n):
            r = c.post("/api/v1/method/breach", json={"lesson_id": lesson, "round_id": "W974",
                                                      "what_happened": "recorded for the page's rendered test",
                                                      "submit_to_change_control": False})
            assert r.status_code == 200, r.text[:300]
    out["learning_breached"] = get("/api/v1/method/learning")
    out["breached_once"], out["breached_at_threshold"] = once, thrice

open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(f"captured {len(out['method']['lessons'])} lessons, {len(out['method']['mechanisms'])} mechanisms, "
      f"{len(out['classes']['defect_classes'])} classes, {len(out['learning_breached']['breached'])} breached; "
      f"{os.path.getsize(OUT)} bytes")
