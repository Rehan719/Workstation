"""LANE-L W1762 (P3.30) - every run and every model attempt leaves its record: a stream the caller closes and an attempt
whose task is cancelled record how they ended and spend, and a run whose process ends before it returns leaves a row
that says so.

Built in lane L (the Owner's local session) beside the cloud's rounds; the cloud moves this guard into the spine at
integration. Its own copy of the spine's `client` fixture is here, so this file runs alone:
    python -m pytest integration_tests/test_lane_l_w1762.py -q
The page's half is pages/OperationalExcellence.notfinished.test.tsx, run with vitest. AI_DISABLE_LOCAL=1 except where a
stand-in model is installed; the outcomes store is the test's own.
"""
import asyncio
import json
import os
import pathlib
import time

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("AI_DISABLE_LOCAL", "1")
ROOT = pathlib.Path(__file__).resolve().parents[1]


def _refuse_an_unisolated_run(env=os.environ):
    """As the spine's (W748): never against the repository's own data/."""
    real = os.path.normcase(os.path.realpath(ROOT / "data"))
    roots = [env.get("DATA_DIR") or "", env.get("WORKSTATION_DATA_DIR") or ""]
    if not all(roots) or any(os.path.normcase(os.path.realpath(r)) == real for r in roots):
        raise RuntimeError("DATA_DIR or WORKSTATION_DATA_DIR is not set, or names the repository's own data/: run this "
                           "file with integration_tests/conftest.py loaded.")


_refuse_an_unisolated_run()


@pytest.fixture(scope="module")
def client():
    """The spine's fixture (W748): the startup heartbeat loop is stopped, and none is left running."""
    from agentic_core.app_mvp import app
    with TestClient(app, raise_server_exceptions=True) as c:
        from agentic_core.organism import heartbeat as hb

        async def _stop():
            hb.heartbeat.stop()
            t = hb.heartbeat._task
            if t is not None and not t.done():
                t.cancel()
                await asyncio.wait({t})
        c.portal.call(_stop)
        yield c
        import gc
        alive = [id(o) for o in gc.get_objects() if type(o).__name__ == "OrganismHeartbeat"
                 and callable(getattr(getattr(o, "_task", None), "done", None)) and not o._task.done()]
        assert not alive, "a test started the heartbeat loop again and left it running"


def test_w1762_every_run_and_model_attempt_leaves_its_record_even_when_closed_cancelled_or_cut_short(
        client, monkeypatch, tmp_path):
    """W1762 (lane L):
    L1 a streamed completion whose consumer closes the stream after its first token: one outcome row "closed by the
       caller", its count said as not counted (never 0), on the floor and on a stand-in owned model; a stream read to
       its end keeps its last frame and records one finished attempt;
    L2 an attempt whose task is cancelled mid-call, in the orchestrator and on the stream path: one outcome row
       "cancelled", the cancellation still propagates, and neither judges the model (model health, the breaker);
    L3 a fabric run whose pipeline is cut short (a stand-in raising SystemExit inside it, caught here outside the
       route): the store keeps its started row, read as still running within its bound and as started and not
       finished after it; a run that returns completes its own row in place;
    L4 the listing, the Learning Loop and the page say what they show: every run that started, each with its state."""
    from agentic_core.ai import gateway as _gw
    import sys
    from agentic_core.ai.native import orchestrator as _orch_inst      # the package names the instance so
    _orch_mod = sys.modules["agentic_core.ai.native.orchestrator"]     # the module is read from sys.modules
    from agentic_core.api import operational_excellence as _oe
    from agentic_core.api import resource_fabric as _rf
    from agentic_core.organism.self_healing import self_healer
    store = tmp_path / "w1762_outcomes.json"
    monkeypatch.setattr(_oe, "_STORE", store)
    rows = lambda: json.loads(store.read_text(encoding="utf-8")) if store.exists() else []  # noqa: E731
    mine = lambda agent: [r for r in rows() if r.get("resource") == f"stream:{agent}"]  # noqa: E731
    loop = asyncio.new_event_loop()
    try:
        #  L1 - CLOSED BY THE CALLER, on the floor
        async def first_then_close(agent):
            s = _gw.gateway.stream_meta("W1762 made up: say three short things", agent=agent)
            async for ev in s:
                if "token" in ev:
                    break
            await s.aclose()
        loop.run_until_complete(first_then_close("w1762-close"))
        got = mine("w1762-close")
        assert len(got) == 1 and got[0]["ended"] == "closed by the caller", got
        assert got[0]["served_by"] == "native" and got[0]["tokens_counted"] is None and (
            got[0]["tokens_basis"] == _oe.ENDED_TOKENS), got[0]
        assert got[0]["success_basis"].startswith("ENDED - closed by the caller"), got[0]["success_basis"]

        async def to_the_end(agent):
            return [ev async for ev in _gw.gateway.stream_meta("W1762 made up: say one thing", agent=agent)]
        evs = loop.run_until_complete(to_the_end("w1762-whole"))
        assert evs[-1].get("done") is True and evs[-1]["served_by"] == "native", evs[-1]
        whole = mine("w1762-whole")
        assert len(whole) == 1 and "ended" not in whole[0] and whole[0]["success"] is True, whole

        #  L1 and L2 on a stand-in OWNED model, so the local attempt is the one that ends
        monkeypatch.delenv("AI_DISABLE_LOCAL", raising=False)
        monkeypatch.setattr(self_healer, "is_open", lambda name: False)
        failures = []
        monkeypatch.setattr(self_healer, "record_failure", lambda name: failures.append(name))

        async def owned(self, augmented):
            for w in ("W1762 ", "made ", "up "):
                yield w
                await asyncio.sleep(0.05)
        monkeypatch.setattr(_gw.ModelGateway, "_stream_owned_model", owned)
        loop.run_until_complete(first_then_close("w1762-close-local"))
        got = mine("w1762-close-local")
        assert len(got) == 1 and (got[0]["ended"], got[0]["served_by"]) == ("closed by the caller", "ollama"), got

        async def waits(self, augmented):
            yield "W1762 "
            await asyncio.sleep(5)
            yield "never"
        monkeypatch.setattr(_gw.ModelGateway, "_stream_owned_model", waits)

        async def read_all(agent):
            return [ev async for ev in _gw.gateway.stream_meta("W1762 made up", agent=agent)]
        with pytest.raises(asyncio.TimeoutError):
            loop.run_until_complete(asyncio.wait_for(read_all("w1762-cancel-stream"), 0.2))
        got = mine("w1762-cancel-stream")
        assert len(got) == 1 and (got[0]["ended"], got[0]["served_by"]) == ("cancelled", "ollama"), got
        assert failures == [], ("L2: an ended attempt opened the breaker", failures)

        #  L2 - CANCELLED, in the orchestrator (the gateway's query path)
        async def slow(self, name, prompt):
            await asyncio.sleep(5)
            return "never"
        monkeypatch.setattr(_orch_mod.NativeOrchestrator, "_run_model", slow)
        with pytest.raises(asyncio.TimeoutError):
            loop.run_until_complete(asyncio.wait_for(
                _orch_mod.orchestrator.complete("W1762 made up", agent="w1762-cancel", prefer="local"), 0.2))
        att = [r for r in rows() if r.get("kind") == "model_attempt" and r.get("ended") == "cancelled"
               and r.get("resource") == "model:ollama"]
        assert len(att) == 1 and att[0]["success_basis"].startswith("ENDED - cancelled"), att
        task = loop.create_task(_orch_mod.orchestrator.complete("W1762 made up", agent="w1762-task", prefer="local"))
        loop.run_until_complete(asyncio.sleep(0.05))
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            loop.run_until_complete(task)                 # the cancellation still cancels
        assert len([r for r in rows() if r.get("ended") == "cancelled" and r.get("resource") == "model:ollama"]) == 2
        health = _oe.model_health()
        assert "ollama" not in health, ("L2: an attempt that ended judged the model", health.get("ollama"))
        monkeypatch.setenv("AI_DISABLE_LOCAL", "1")
    finally:
        loop.close()

    #  L3 - A RUN CUT SHORT, AND ONE THAT RETURNS
    comp = client.post("/api/v1/resources/compose", json={"name": "W1762 made-up run", "usage_area": "synthesis",
                                                           "resource_ids": ["petri_dish"], "config": {}})
    assert comp.status_code == 200, comp.text[:300]
    cid = comp.json()["id"]
    from agentic_core.config import data_path
    runs = lambda: json.loads(data_path("composition_runs.json").read_text(encoding="utf-8"))  # noqa: E731

    async def ends(*a, **k):
        raise SystemExit("W1762 made up: the process ended")
    with monkeypatch.context() as m:
        m.setattr(_orch_inst, "swarm", ends)
        with pytest.raises(SystemExit):
            asyncio.run(_rf.run_composition(cid, _rf.RunCompositionRequest(objective="W1762 made up", timeout=0.05),
                                            None))
    cut = [r for r in runs() if r.get("composition_id") == cid]
    assert len(cut) == 1 and cut[0]["state"] == _rf.RUN_STARTED and cut[0]["started_at"], cut
    assert _rf.run_state(cut[0], time.time()) == _rf.RUN_RUNNING, "L3: a run within its bound read as ended"
    time.sleep(0.4)
    listed = client.get("/api/v1/resources/compositions/runs").json()
    row = next(r for r in listed["runs"] if r["run_id"] == cut[0]["run_id"])
    assert row["state_said"] == _rf.RUN_NOT_FINISHED == ("started, not finished: the process ended before it "
                                                          "returned"), row
    nf = client.get("/api/v1/operations/summary").json()["not_finished"]
    assert nf["read"] is True and any(x["run_id"] == cut[0]["run_id"] for x in nf["runs"]), nf
    ok = client.post(f"/api/v1/resources/compositions/{cid}/run", json={"objective": "W1762 made up", "timeout": 2})
    assert ok.status_code == 200, ok.text[:300]
    rid = ok.json()["run_id"]
    same = [r for r in runs() if r.get("run_id") == rid]
    assert len(same) == 1 and same[0]["state"] == _rf.RUN_FINISHED and same[0]["started_at"], (
        "L3: the run's own started row was not completed in place", same)
    assert ok.json()["run_record"]["started_row"] == {"persisted": True}
    assert [r["run_id"] for r in runs() if r.get("composition_id") == cid][0] == cut[0]["run_id"], (
        "L3: a past row was rewritten")
    assert next(r for r in runs() if r["run_id"] == cut[0]["run_id"])["state"] == _rf.RUN_STARTED

    #  L4 - WHAT EACH SAYS IT SHOWS
    assert "every run that started" in listed["listing_basis"] and "each with its state" in listed["listing_basis"]
    assert client.get("/api/v1/operations/summary").json()["shows"] == _oe.SHOWS
    page = (ROOT / "apps" / "workstation-superapp" / "src" / "pages" / "OperationalExcellence.tsx").read_text(
        encoding="utf-8")
    assert "{summary.shows}" in page and "outcomes of every run" not in page, "L4: the page types what it shows"
    from agentic_core.molecular import work_budget as _wb
    assert "cancelled, or whose stream its caller closed" in _wb.state()["spend_basis"], (
        "L4: the spend basis is silent on an attempt that ended")
