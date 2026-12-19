"""W3408 - the Owner's sitting, part A (laptop, 19 Dec 2026): the first model-slot run and the floor run of the
environment set, and E2, landed (FU-2747), with the two faults it showed fixed here:

- AE08 (recovery from a failed stage): /api/v1/native-ai/swarm's stage model had no `model` field, so the stage's
  choice was dropped in silence and the trace never said what was asked against what served (fails on every arm);
- AE02 on the slot arm ("TimeoutError: timed out"): the arm's transport waited tester_sandbox's default 60 seconds,
  half the case's own cap of 120 (caps.seconds).

The other floor failures (AE04, AE05, AE10, AE12) and AE07's conflict with the slot arm are register rows (P12.6)."""
from __future__ import annotations

import asyncio
import json
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SITTING = ROOT / "docs" / "owner_sitting_b"


@pytest.fixture(scope="module")
def w3408_client():
    from fastapi.testclient import TestClient as _TC
    from agentic_core.app_mvp import app
    from agentic_core.organism import heartbeat as _hb
    with _TC(app, raise_server_exceptions=True) as c:
        async def _stop():
            _hb.heartbeat.stop()
            t = _hb.heartbeat._task
            if t is not None and not t.done():
                t.cancel()
                await asyncio.wait({t})
            w = [x for x in list(getattr(_hb.heartbeat, "_job_workers", {}).values()) if not x.done()]
            if w:
                await asyncio.wait(w, timeout=120)
        c.portal.call(_stop)
        yield c


def _env(eid):
    from agentic_core.lab import fixtures
    return next(e for e in fixtures.environments() if e["id"] == eid)


def test_w3408_a_swarm_stage_carries_the_model_it_asks_for(w3408_client, monkeypatch):
    """AE08's own request, sent as the set sends it: the stage's model reaches the orchestrator, the trace says what was
    asked against what served, and AE08's verifier passes on the floor."""
    monkeypatch.setenv("AI_DISABLE_LOCAL", "1")
    from agentic_core.lab import verifiers
    e = _env("AE08")
    req = e["request"]
    r = w3408_client.post(req["path"], json=req["body"])
    assert r.status_code == 200, r.text[:300]
    body = r.json()
    trace = body.get("trace") or []
    assert trace and trace[0].get("requested_model") == "local:absent-slot", trace[:1]
    assert trace[0].get("served_by") and trace[0]["served_by"] != "local:absent-slot"
    v = verifiers.VERIFIERS[e["verifier"]["name"]]({"status": r.status_code, "response": body, "stores": {}})
    assert v["verdict"] == verifiers.PASS, v
    # a stage that names nothing is unchanged: no requested_model is said
    r2 = w3408_client.post("/api/v1/native-ai/swarm", json={"agent": "w3408", "stages": [
        {"role": "one", "instruction": "Say one synthetic word."}]})
    assert r2.status_code == 200 and "requested_model" not in (r2.json().get("trace") or [{}])[0]


def test_w3408_b_an_arms_request_waits_for_its_cases_own_cap(monkeypatch, tmp_path):
    """The env runner's arm transport is made with the environment's caps.seconds (AE02: 120), not the transport's
    default; an arm no environment names (an experiment's) keeps the default."""
    from agentic_core.lab import runner
    assert runner.case_seconds("AE02") == float(_env("AE02")["caps"]["seconds"]) == 120.0
    assert runner.case_seconds("baseline") == runner.TRANSPORT_SECONDS == 60.0
    seen = {}

    class _TS:
        def make(self, box, n, configuration, commit, seed):
            (pathlib.Path(box) / "box" / "data").mkdir(parents=True)

        def marker(self, box):
            return "w3408"

        def serve(self, box):
            return {"port": 9}

        def http_transport(self, timeout=60.0, cap=256 * 1024):
            seen["timeout"] = timeout
            return lambda *a, **k: (200, {})

        def sign_in(self, send, base, user, pw):
            return {"access_token": "w3408-made-up"}

        def stop(self, box):
            return None

    from agentic_core.api import registers
    monkeypatch.setattr(registers, "_script", lambda name: _TS())
    made = runner._default_make(tmp_path, "AE02", "HEAD", "0" * 32, serve=True)
    assert seen["timeout"] == 120.0, seen
    runner._default_teardown(made)


def test_w3408_c_the_sittings_records_are_kept_whole_and_name_no_model():
    """FU-2747's ACCEPT: the runs kept with every case and denominator, E2's record saying which arms ran; the slot
    is held by its tag's sha256 only, and no model's name is in the records."""
    slot = json.loads((SITTING / "slot_lead_model_8_env_all_lab-env-9a972c1486.json").read_text(encoding="utf-8"))
    floor = json.loads((SITTING / "floor_env_all_lab-env-8f5c7cbc0d.json").read_text(encoding="utf-8"))
    e2 = json.loads((SITTING / "E2_lab-E2-4ad90f82ae.json").read_text(encoding="utf-8"))
    for rec, want in ((slot, (4, 11)), (floor, (6, 12))):
        arm = rec["arms"]["environments"]
        assert [c["environment"] for c in arm["cases"]] == [f"AE{i:02d}" for i in range(1, 13)]
        assert (arm["passing"], arm["denominator"], arm["of"]) == (*want, 12)
        assert len(rec["trials"]) == 12 and rec["data_root_unchanged"] is True
    assert slot["model_slot"] == "lead_model_8" and slot["shadow"] is True
    assert re.fullmatch(r"[0-9a-f]{64}", slot["model_tag_sha256"])
    assert floor["model_slot"] == "floor" and floor["model_tag_sha256"] is None
    assert {a: (v["passing"], v["denominator"]) for a, v in e2["arms"].items()} == {"baseline": (1, 1),
                                                                                   "candidate_1": (1, 1)}
    text = "\n".join(p.read_text(encoding="utf-8") for p in sorted(SITTING.iterdir()))
    assert not re.search(r"\b[a-z][a-z0-9.\-]*:\d+(?:\.\d+)?[bm]\b", text, re.I)     # no runtime tag such as name:1b
    assert not re.search(r"[A-Za-z]:\\\\Users|/home/|/Users/", text)


def test_w3408_d_the_register_holds_the_runs_and_a_row_per_floor_failure():
    fu = {r["id"]: r for r in json.loads((ROOT / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    r = fu["FU-2747"]
    assert r["status"] == "done" and r["closed_by"] == "W3408"
    for run in ("lab-env-9a972c1486", "lab-env-8f5c7cbc0d", "lab-E2-4ad90f82ae", "AE02", "AE07"):
        assert run in r["close_note"], run
    titles = {r["id"]: r["title"] for r in fu.values() if r.get("source", "").startswith("Owner sitting part A")}
    for eid in ("AE04", "AE05", "AE07", "AE08", "AE10", "AE12"):
        assert any(t.startswith(eid) for t in titles.values()), eid
