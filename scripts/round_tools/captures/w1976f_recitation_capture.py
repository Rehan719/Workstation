"""Capture ReferencePlayer.listen.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976f_recitation_capture.py TREE OUT).

W1976f (F06, part 6): what the Quran studio's reference-recitation player reads when it is asked to listen, on a server
where the publisher's credentials are not set (a capture never holds a key, and reaches no outside host): the
reciters route and the memorisation extras route, each kept as {status, body}. The recitation is the publisher's,
fetched only on a listen; nothing here records or listens to anyone. No switch is given a value."""
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976frec_")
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
    for p in ("/api/v1/qep/recitation/reciters", "/api/v1/qep/memorisation/extras"):
        out["answers"][p] = kept(c.get(p))
r = out["answers"]["/api/v1/qep/recitation/reciters"]
assert r["status"] == 503 and "credentials are not set" in r["body"]["detail"], r
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("reciters:", json.dumps(r)[:200])
