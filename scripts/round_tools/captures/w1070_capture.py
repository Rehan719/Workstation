"""Capture QepDonorStatement.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1070_capture.py TREE OUT).

The Quran platform's donor statement (components/QepDonorStatement.tsx) reads the living roster, keeps the entities
of the QEP form (qep_waqf_trust), and reads the chosen one's donor statement. What each route answered (the
heartbeat stopped, as the suite does; no model installed), in this order: the living roster on a fresh store; two
made-up entities of the QEP form established through Genesis; the roster after them; one Sponsor-a-Student
contribution of 25 virtual WST from a made-up donor reference to the first, and a made-up posting of 5
virtual WST written to its books with no source (the books' own record() writes one so); each entity's statement; the statement
route's refusal of an id no entity has; and the roster route's own 500. Money is virtual WST only. Each answer is
kept as {status, body}. Nothing is deleted. Made up for this capture; no person's text, no religious text."""
import asyncio
import json
import os
import re
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1070cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402
import agentic_core.economy.living_vsbs as LV         # noqa: E402

ARABIC = re.compile(r"[\u0600-\u06ff\u0750-\u077f\ufb50-\ufdff\ufe70-\ufeff]")


def kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)

    out["roster"] = kept(c.get("/api/v1/economy/living-vsbs"))
    ids = []
    for n, (name, problem) in enumerate((
            ("W1070 Reading Circle", "W1070 made up: a reading circle that lends books to its members"),
            ("W1070 Second Circle", "W1070 made up: a second reading circle, for the switch between two"))):
        est = c.post("/api/v1/genesis/establish", json={"problem": problem, "name": name, "domain": "religion",
                                                         "entity_type": "qep_waqf_trust"})
        assert est.status_code == 200, (est.status_code, est.text[:300])
        ids.append(est.json()["vsb_id"])
    out["vsb_ids"] = ids
    out["roster_after"] = kept(c.get("/api/v1/economy/living-vsbs"))
    out["contribution_ask"] = {"vsb_id": ids[0], "amount_wst": 25, "donor_ref": "w1070-made-up-donor"}
    out["contributed"] = kept(c.post("/api/v1/qep/contribute/sponsor-a-student", json=out["contribution_ask"]))
    #  a posting written by a caller that states no source, as the books' own record() writes one: the statement
    #  counts it apart, as untagged
    from agentic_core.economy.ledger import VirtualLedger
    VirtualLedger(ids[0]).record("revenue", 5.0, memo="W1070 made up: a posting written with no source")
    out["statement_first"] = kept(c.get(f"/api/v1/qep/contribute/statement/{ids[0]}"))
    out["statement_second"] = kept(c.get(f"/api/v1/qep/contribute/statement/{ids[1]}"))
    out["statement_missing"] = kept(c.get("/api/v1/qep/contribute/statement/w1070-no-such-entity"))

    def _fails_inside(*a, **k):
        raise RuntimeError("W1070 capture: the roster's read made to fail inside the route")
    real = LV.list_living
    LV.list_living = _fails_inside
    try:
        out["roster_failed"] = kept(c.get("/api/v1/economy/living-vsbs"))
    finally:
        LV.list_living = real

raw = json.dumps(out, indent=1, ensure_ascii=False) + "\n"
assert not ARABIC.search(raw), "the capture holds Arabic"
open(OUT, "w", encoding="utf-8").write(raw)
for k, v in out.items():
    if isinstance(v, dict) and "status" in v and "body" in v:
        print(k, v["status"], json.dumps(v["body"])[:240])
    else:
        print(k, json.dumps(v)[:200])
