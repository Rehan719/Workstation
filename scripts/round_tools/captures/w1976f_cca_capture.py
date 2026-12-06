"""Capture ChangeControlAgency.records.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976f_cca_capture.py TREE OUT).

W1976f (F06, part 6): the Change Control Agency's records in the states W581 and W707 name, on a fresh store with no
model installed (the heartbeat stopped, as the suite does). Two made-up changes are submitted as the page's form
sends one:
  - a MEDIUM change (config_major): its record, read whole, says why it carries no pre-validation verdict (W707);
  - a LOW change (config_minor) with a rationale, its affected systems and a made-up promise of two rounds, with the
    submitter's declared confidence and its basis (W581). It is then decided by the install's one person (sign-in off:
    the Owner's explicit decision, acknowledged, as test_w464_ decides its own) and implemented, which records the
    outcome against the promise. Nothing is decided by a model.
The queue the page lists, and each record as its expanded card reads it, are kept as {status, body}. No switch is
given a value."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976fcca_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient            # noqa: E402
from agentic_core.app_mvp import app                 # noqa: E402
from agentic_core.organism import heartbeat as hb    # noqa: E402


def kept(r, ask=None):
    try:
        body = r.json()
    except ValueError:
        body = None
    return ({"request": ask} if ask is not None else {}) | {"status": r.status_code, "body": body}


out = {}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    ask = {"title": "W1976f made up: raise the archive's page size", "description": "a made-up MEDIUM change",
           "change_type": "config_major", "submitted_by": "workstation-ui"}
    out["medium"] = kept(c.post("/api/v1/cca/submit", json=ask), ask)
    ask = {"title": "W1976f made up: a clearer refusal sentence", "description": "a made-up LOW change with a promise",
           "change_type": "config_minor", "submitted_by": "workstation-ui",
           "rationale": "W1976f made up: a refusal should say its reason in plain words",
           "affected_systems": ["change_control"], "committed_rounds": 2, "confidence": 0.7,
           "commitment_basis": "W1976f made up: two rounds at the measured pace"}
    out["promised"] = kept(c.post("/api/v1/cca/submit", json=ask), ask)
    pid = out["promised"]["body"]["cca_id"]
    decide = {"override_decision": "approved", "owner_decision_acknowledged": True, "reviewer_notes": "W1976f made up"}
    out["decided"] = kept(c.post(f"/api/v1/cca/{pid}/review", json=decide), decide)
    out["implemented"] = kept(c.post(f"/api/v1/cca/{pid}/implement"))
    out["queue"] = kept(c.get("/api/v1/cca"))
    out["records"] = {x["cca_id"]: kept(c.get(f"/api/v1/cca/{x['cca_id']}")) for x in out["queue"]["body"]["changes"]}

mid = out["medium"]["body"]["cca_id"]
assert out["records"][mid]["body"]["prevalidation_basis"].startswith("not run:"), out["records"][mid]["body"].get("prevalidation_basis")
assert out["decided"]["body"]["decision_source"] == "admin_override" and out["implemented"]["status"] == 200, out["decided"]
row = next(x for x in out["queue"]["body"]["changes"] if x["cca_id"] == pid)
assert row["commitment"] and row["variance"] and row["variance"]["within_commitment"] is True, row
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("variance:", json.dumps(row["variance"])[:200])
