"""Capture AvatarWidget.figure.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976f_avatar_capture.py TREE OUT).

W1976f (F06, part 6): what the companion's figure reads when it is drawn (useAvatarSession: the entity list and the
avatar's status), on a fresh store with no model installed, each kept as {status, body}. Nothing is recorded, spoken or
transcribed. No switch is given a value."""
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976fav_")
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


out = {"answers": {}}
with TestClient(app, raise_server_exceptions=False) as c:
    for p in ("/api/v1/vsb", "/api/v1/avatar/status"):
        out["answers"][p] = kept(c.get(p))
assert all(a["status"] == 200 for a in out["answers"].values()), {p: a["status"] for p, a in out["answers"].items()}
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("status:", json.dumps(out["answers"]["/api/v1/avatar/status"])[:200])
