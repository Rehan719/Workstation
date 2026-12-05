"""Capture EducationRoutesOut.fixture.json from the copy's own route (run from inside the copy)."""
import datetime, json, os, sys, tempfile
sys.path.insert(0, os.getcwd())
os.environ["AI_DISABLE_LOCAL"] = "1"
from fastapi.testclient import TestClient
from agentic_core.app_mvp import app
from agentic_core.api import education as edu
c = TestClient(app)
now = c.get("/api/v1/education/routes-out")
real = edu._today1820
edu._today1820 = lambda: datetime.date(2026, 11, 28) + datetime.timedelta(days=91)
stale = c.get("/api/v1/education/routes-out")
edu._today1820 = real
out = {"url": "/api/v1/education/routes-out",
       "now": {"status": now.status_code, "body": now.json()},
       "ninety_one_days_on": {"status": stale.status_code, "body": stale.json()},
       "captured_by": "w1720_work/capture.py (M10, W1820): the route's own answers on a fresh store, and the same "
                      "answer asked 91 days after the new rows were read"}
p = "apps/workstation-superapp/src/components/EducationRoutesOut.fixture.json"
open(p, "w").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print(now.status_code, stale.status_code, [r["recently_checked"] for r in stale.json()["routes"]])
