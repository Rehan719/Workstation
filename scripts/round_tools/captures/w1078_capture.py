"""Capture BiometricStatus.fixture.json from the app's own route, on a fresh isolated store (usage: w1078_capture.py TREE OUT).

The shell's vitals chrome (components/BiometricStatus.tsx, fed by hooks/useWorkstationBiometrics.ts) reads one route,
/api/v1/biometrics/status, every six seconds. What it answered (the heartbeat stopped, as the suite does): a live
reading of this machine, taken after the host observation's own sampling window has completed; and the route's own
503 when the host cannot be read (the observation made to report both figures unread, as it does when a sample fails).
The live reading's figures are this machine's at the capture; the test reads them back from the fixture, never as
constants."""
import asyncio
import json
import os
import sys
import tempfile
import time

TREE, OUT = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp(prefix="w1078cap_")
os.environ.update(DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=os.path.join(d, "ueg.json"),
                  PROJECTS_DIR=os.path.join(d, "projects"), AI_DISABLE_LOCAL="1")
sys.path.insert(0, TREE)
os.chdir(TREE)
from fastapi.testclient import TestClient                     # noqa: E402
from agentic_core.app_mvp import app                          # noqa: E402
from agentic_core.organism import heartbeat as hb             # noqa: E402
from agentic_core.organism import host_observation as HO      # noqa: E402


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

    live = None
    for _ in range(40):                      # the observation's first sampling window has to complete
        r = c.get("/api/v1/biometrics/status")
        if r.status_code == 200:
            live = r
            break
        time.sleep(0.25)
    assert live is not None, "the host was never read"
    out["live"] = kept(live)

    real = HO.observe

    def _unread(include_machine=False):
        o = real(include_machine=include_machine)
        o["host"] = {**o["host"], "cpu_percent": None, "memory_percent": None,
                     "cpu_basis": "NOT MEASURED: the CPU sample failed (W1078 capture: made to fail)",
                     "memory_basis": "NOT MEASURED: the memory read failed (W1078 capture: made to fail)"}
        return o
    HO.observe = _unread
    try:
        out["refused"] = kept(c.get("/api/v1/biometrics/status"))
    finally:
        HO.observe = real

assert out["refused"]["status"] == 503, out["refused"]
raw = json.dumps(out, indent=1, ensure_ascii=False) + "\n"
open(OUT, "w", encoding="utf-8").write(raw)
b = out["live"]["body"]
print("live", out["live"]["status"], {k: b.get(k) for k in ("circadian",)}, b["cardiovascular"].get("host_cpu_window_seconds"),
      (b.get("cognition") or {}).get("basis", "")[:80], (b.get("communication") or {}).get("basis", "")[:80])
print("refused", out["refused"]["status"], json.dumps(out["refused"]["body"])[:240])
