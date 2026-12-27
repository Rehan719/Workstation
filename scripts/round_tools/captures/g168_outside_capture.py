"""G168 (FU-3060) - capture what the page shows of the tasks outside parties send: the list, and each view, a plain task's
and the hostile ones of test_g168_outside.hostile(). A TEST, copied beside test_g168_outside.py in a copy's
integration_tests/ and run by -k test_g168_capture_outside with CAPTURE_OUT naming a folder; skipped without it. The
listener is driven in the test's process on g32's stores; its switch is set by monkeypatch; nothing is connected to."""
import json
import os
import pathlib

import pytest

from integration_tests.test_g168_outside import BASE, SERVER_OPS, _app, _peer, g32, hostile, send  # noqa: F401
from integration_tests.test_g97_a2ui_outside import GOOD

REL = "apps/workstation-superapp/src/pages/Notifications.outside.fixture.json"


def test_g168_capture_outside(g32):
    if not os.environ.get("CAPTURE_OUT"):
        pytest.skip("a capture: run only with CAPTURE_OUT naming a folder")
    M = g32
    c = _app()
    kept = lambda r: {"status": r.status_code, "body": r.json()}  # noqa: E731
    out = {"off": kept(c.get(BASE))}
    peer = _peer(M, operational=False, trust=SERVER_OPS, methods=SERVER_OPS)
    M["mp"].setenv("A2A_LISTEN", "true")
    out["none"] = kept(c.get(BASE))
    ids = {"plain": send(M, peer, "m-plain"), "ordinary": send(M, peer, "m-ordinary", GOOD)}
    ids.update({name: send(M, peer, "m-" + name, nodes) for name, nodes in hostile().items()})
    out["list"] = kept(c.get(BASE))
    out["ids"] = ids
    out["views"] = {name: kept(c.get(f"{BASE}/{tid}")) for name, tid in ids.items()}
    act = c.post(f"{BASE}/{ids['ordinary']}/action", json={"action": "peer.acknowledge"})
    out["acted"] = kept(act)
    p = pathlib.Path(os.environ["CAPTURE_OUT"]) / REL
    p.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(out, indent=1, ensure_ascii=False) + "\n"
    for name, tid in ids.items():       # each made-up task named by its view: the store's own id has a key's shape
        text = text.replace(tid, "task-" + name)
    p.write_text(text, encoding="utf-8", newline="\n")
