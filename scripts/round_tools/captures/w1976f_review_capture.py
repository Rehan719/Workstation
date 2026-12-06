"""Capture ReviewRecords.said.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976f_review_capture.py TREE OUT).

W1976f (F06, part 6): a review recorded on the governance page's form and what the page then says (W922): the records
read on opening (none), one made-up rule check recorded for a tool as the form sends it (the tier, the tool, today's
date, the rule and the test that runs it), and the records read again. Sign-in off (the install's defaults; no switch
is given a value); no model is asked anything."""
import datetime
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976frev_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402


def kept(r, ask=None):
    try:
        body = r.json()
    except ValueError:
        body = None
    return ({"request": ask} if ask is not None else {}) | {"status": r.status_code, "body": body}


out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    out["records"] = kept(c.get("/api/v1/review/records"))
    ask = {"tool": "care_risk_assess", "tier": "checked_by_rule", "date": datetime.date.today().isoformat(),
           "rule": "W1976f a made-up rule: every score names its inputs", "test": "w1976f_made_up_test"}
    out["recorded"] = kept(c.post("/api/v1/review/record", json=ask), ask)
    out["records_after"] = kept(c.get("/api/v1/review/records"))

assert out["recorded"]["status"] == 200 and out["recorded"]["body"].get("tool_now_says"), out["recorded"]
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("recorded:", json.dumps(out["recorded"]["body"])[:300])
