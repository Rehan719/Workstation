"""Capture QEPDelivered.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976f_qep_capture.py TREE OUT).

W1976f (F06, part 6): the Quran studio's delivered features (W2702: delivered for review, listed for a scholar's
review before public release) as their panels read them with sign-in off on a machine that is not production (the
install's own defaults: no switch is given a value here, and ENVIRONMENT is not set). Every GET the companion, the
study companion, the track page, the authored lessons and the personal challenge make on opening is kept as
{status, body}, keyed by the path asked, with the session answer the panels read (/api/v1/auth/me). Nothing is asked
of a model; nothing is written but what the routes keep for the install's owner."""
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976fqep_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


Q = "/api/v1/qep"
out = {"answers": {}}
with TestClient(app, raise_server_exceptions=False) as c:
    for p in ["/api/v1/auth/me", f"{Q}/quran-companion", f"{Q}/study-companion", f"{Q}/tracks", f"{Q}/authored-lessons",
              f"{Q}/challenge"]:
        out["answers"][p] = kept(c.get(p))

for p in (f"{Q}/quran-companion", f"{Q}/study-companion", f"{Q}/tracks", f"{Q}/authored-lessons", f"{Q}/challenge"):
    a = out["answers"][p]
    assert a["status"] == 200 and a["body"].get("delivered"), (p, a["status"], json.dumps(a["body"])[:300])
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("delivered:", {p.rsplit("/", 1)[1]: out["answers"][p]["body"]["delivered"][:40] for p in out["answers"] if p != "/api/v1/auth/me"})
