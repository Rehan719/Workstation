"""Capture EconomyOperations.transfers.fixture.json from the app's own routes, on a fresh isolated store (usage:
w1976f_transfers_capture.py TREE OUT).

W1976f (F06, part 6): the transfer panel's states W466, W464, W820 and W1000 name. Three made-up living entities are
registered (a sender, a receiver, and a third sender), and the two senders funded by an economy cycle each, run with
the materiality line raised in this capture's own process so the funding cycle is not held (as test_w466_ funds its
sender). Then, each in the capture's own process:
  - the third sender's made-up transfer to the receiver posts, and the third sender is then deregistered from the
    living roster (deregistering deletes nothing), so the receiver's record of where its credits came from flags its
    credits (the made-up transfer and the venture position the funding cycle wrote);
  - a transfer whose receiver queue is busy (its lock made to time out, as test_w466_ makes it) is debited and not
    credited: the route answers 503 with the transfer's id, and the check for debited transfers lists it;
  - that transfer completed through its own route, and the check read again;
  - a transfer above the economy's materiality line, held for a person's decision at Change Control (the line set to
    1,000 WST in this process, as test_w464_ sets it, since a made-up fund holds far less than the real line);
  - the sender's ledger torn, as a store the guards tear: the check for debited transfers says it could not read it.
Every answer is kept as {status, body} (the transfer's X-Transfer headers with it). Virtual WST; nothing real moves;
no switch is given a value."""
import asyncio
import json
import os
import sys
import tempfile

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1976ftr_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient                       # noqa: E402
from agentic_core.app_mvp import app                            # noqa: E402
from agentic_core.config import store_lock as real_lock         # noqa: E402
from agentic_core.economy import governance as gv               # noqa: E402
from agentic_core.economy import transfers as tr                # noqa: E402
from agentic_core.economy.ledger import VirtualLedger           # noqa: E402
from agentic_core.economy.living_vsbs import deregister, register  # noqa: E402
from agentic_core.organism import heartbeat as hb               # noqa: E402

A, B, C = "vsb-w1976f-sender", "vsb-w1976f-receiver", "vsb-w1976f-third"
NAMES = {A: "W1976f made-up sender", B: "W1976f made-up receiver", C: "W1976f made-up third sender"}


def kept(r, ask=None):
    try:
        body = r.json()
    except ValueError:
        body = None
    return ({"request": ask} if ask is not None else {}) | {
        "status": r.status_code, "body": body,
        "headers": {k: v for k, v in r.headers.items() if k.lower().startswith("x-transfer")}}


class QueueBusy(real_lock):
    """the receiver queue's lock held elsewhere for longer than the timeout - what store_lock raises"""
    def __enter__(self):
        if self._lockpath.name.startswith("economy_pending_transfers"):
            raise TimeoutError(f"store_lock timeout on {self._lockpath.name}")
        return super().__enter__()


out = {"entities": [{"vsb_id": v, "name": n} for v, n in NAMES.items()]}
with TestClient(app, raise_server_exceptions=False) as c:
    async def _stop():
        hb.heartbeat.stop()
        t = hb.heartbeat._task
        if t is not None and not t.done():
            t.cancel()
            await asyncio.wait({t})
    c.portal.call(_stop)
    for v, n in NAMES.items():
        register(v, n, "waqf_ltd_hybrid", "enterprise", "made-up-owner")
    line = gv.MATERIALITY_WST
    gv.MATERIALITY_WST = 1e15
    for v in (A, C):
        assert c.post("/api/v1/economy/cycle", json={"vsb_id": v, "revenue": 50000}).json()["cycle"], v
    gv.MATERIALITY_WST = line
    ask = {"from_vsb": C, "to_vsb": B, "amount": 7, "memo": "W1976f made up"}
    out["third_transfer"] = kept(c.post("/api/v1/economy/transfer", json=ask), ask)
    assert deregister(C)
    out["intake_receiver"] = kept(c.get(f"/api/v1/economy/transfers/intake-sources?vsb_id={B}"))
    out["intake_sender"] = kept(c.get(f"/api/v1/economy/transfers/intake-sources?vsb_id={A}"))
    tr.store_lock = QueueBusy
    try:
        ask = {"from_vsb": A, "to_vsb": B, "amount": 25, "memo": "W1976f made up"}
        out["stranded"] = kept(c.post("/api/v1/economy/transfer", json=ask), ask)
    finally:
        tr.store_lock = real_lock
    out["open"] = kept(c.get(f"/api/v1/economy/transfers/open?from_vsb={A}"))
    xid = out["stranded"]["headers"].get("x-transfer-id")
    out["complete"] = kept(c.post(f"/api/v1/economy/transfers/{xid}/complete", json={"from_vsb": A}))
    out["open_after"] = kept(c.get(f"/api/v1/economy/transfers/open?from_vsb={A}"))
    gv.MATERIALITY_WST = 1000.0
    try:
        ask = {"from_vsb": A, "to_vsb": B, "amount": 2000, "memo": "W1976f made up: above the line"}
        out["held"] = kept(c.post("/api/v1/economy/transfer", json=ask), ask)
    finally:
        gv.MATERIALITY_WST = line
    led = VirtualLedger(A)
    path = getattr(led, "path", None) or getattr(led, "_path")
    path = path() if callable(path) else path
    with open(path, "w", encoding="utf-8") as f:
        f.write('{"postings": [')
    out["open_unread"] = kept(c.get(f"/api/v1/economy/transfers/open?from_vsb={A}"))

assert out["third_transfer"]["status"] == 200, out["third_transfer"]
_ir = out["intake_receiver"]["body"]
assert sum(1 for x in _ir["credits"] if x["flag"]) == _ir["from_unregistered_now"] >= 1, _ir
assert out["stranded"]["status"] == 503 and xid in [g["transfer_id"] for g in out["open"]["body"]["open"]], out["stranded"]
assert out["complete"]["status"] == 200 and not out["open_after"]["body"]["open"], (out["complete"], out["open_after"])
assert out["held"]["status"] == 200 and out["held"]["body"]["transfer"] is None, out["held"]
assert out["open_unread"]["body"].get("ledger_unreadable") is True, out["open_unread"]
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("held:", json.dumps(out["held"]["body"]["governance"])[:200], "| complete:", json.dumps(out["complete"]["body"])[:160])
