"""Capture WaitingPanel.fixture.json's reads from the app's own route, on a fresh isolated store (usage:
w1817_capture_reads.py TREE OUT, where OUT is WaitingPanel.fixture.json, read and written back).

W1817 (P5.15 clause 8): the one list of what waits on a person reads one more store, the checks a repeated miss asks
of a person, and says so in its `reads`. That list is the same in every answer, so it is read once from GET
/api/v1/waiting, with no switch given a value (sign-in stays as the tree leaves it), and set on each answer OUT holds
that carries one; every other field is kept as the rounds W1086 to W1096 captured it."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1817reads_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    r = c.get("/api/v1/waiting")
    assert r.status_code == 200, r.text[:300]
    reads = r.json()["reads"]
raw = open(OUT, encoding="utf-8").read()
fx = json.loads(raw)
n = 0
for key, v in fx.items():
    body = v.get("body") if isinstance(v, dict) else None
    if isinstance(body, dict) and "reads" in body:
        body["reads"] = reads
        n += 1
assert n >= 1, "OUT holds no answer that says what it reads"
with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
    fh.write(json.dumps(fx, indent=1, ensure_ascii=False) + ("\n" if raw.endswith("\n") else ""))
print(f"captured reads ({len(reads)} lines) onto {n} answers")
