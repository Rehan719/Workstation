"""Capture CareHub.fixture.json's safeguarding_child again from the app's own route, on a fresh isolated store (usage:
w1816_capture_child.py TREE OUT, where OUT is CareHub.fixture.json, read and written back with that one key replaced).

W1816 (P5.13 clauses 3 and 1): the answer to a concern about a child or young person now carries Care's urgent routes
first, and its children's route says its page and the day its row was read, from the register. The request is W1185's,
as the page sends it, with its made-up concern; nothing is sent to a composer. Every other key of OUT is kept as it was."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1816child_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402

CHILD = {"concern_about": "a child or young person", "concern": "w1185 a worker is worried about bruising on a child",
         "setting": "community", "person_context": "", "jurisdiction": "England (Care Act 2014)"}
with TestClient(app) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    r = c.post("/api/v1/care/safeguarding", json=CHILD)
    assert r.status_code == 200, r.text[:300]
    got = r.json()
#  W1760 review 1 - the 999 line (danger_first) first, then the routes
assert list(got)[:2] == ["danger_first", "urgent"] and got["composed"] is False, list(got)[:3]
fx = json.loads(open(OUT, encoding="utf-8").read())
assert "safeguarding_child" in fx, "OUT is not the Care page's fixture"
fx["safeguarding_child"] = got
with open(OUT, "w", encoding="utf-8", newline="\n") as fh:       # the fixture's own form: indent 1, a closing newline
    fh.write(json.dumps(fx, indent=1, ensure_ascii=False) + "\n")
print(f"captured safeguarding_child again ({len(got['urgent'])} urgent routes first); {len(fx)} keys kept")
