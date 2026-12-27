"""G195 (W3540) - limits and honesty.

test_g195_busy_   FU-3436, FU-3473: the heavy-caps job finds where the platform says it is busy, and works heavy requests of
                  several kinds together, on made-up requests to the loopback alone; what it could not measure is said."""
import asyncio
import json
import pathlib
import sys
import threading
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


@pytest.fixture
def served():
    """serve(slow, **limits) -> the address of a made-up platform behind the product's own queue, at the loopback literal."""
    import uvicorn
    from agentic_core.overload import Overload
    up = []

    def serve(read_s=0.5, change_s=0.05, break_on=None, **limits):
        async def app(scope, receive, send):
            if scope["type"] != "http":
                return
            path = scope["path"]
            if path != "/health":
                await asyncio.sleep(read_s if scope["method"] == "GET" else change_s)
            body, status = {"ok": True}, 200
            if path == "/api/v1/genesis/journey":
                body = {"journey_id": "j-1", "phase_1_conceptualisation": {"concept": "c"}}
            elif path == "/api/v1/genesis/establish":
                body = {"vsb_id": "vsb-made-up"}
            if break_on and path.endswith(break_on):
                status = 500
            await send({"type": "http.response.start", "status": status, "headers": [(b"content-type", b"application/json")]})
            await send({"type": "http.response.body", "body": json.dumps(body).encode()})
        server = uvicorn.Server(uvicorn.Config(Overload(app, **limits), host="127.0.0.1", port=0, log_level="error",
                                               forwarded_allow_ips="*", lifespan="off"))
        t = threading.Thread(target=server.run, daemon=True)
        t.start()
        while not server.started:
            time.sleep(0.02)
        up.append((server, t))
        return "http://127.0.0.1:%d" % server.servers[0].sockets[0].getsockname()[1]
    yield serve
    for server, t in up:
        server.should_exit = True
        t.join(timeout=10)


def test_g195_busy_the_refusal_point_is_found_to_the_caller_and_health_answers_while_others_are_refused(served):
    import release_caps_measure as R
    from agentic_core import overload as OV
    ask = R.asker(served())
    one, many = R.refusal_point(ask, lambda: 1.0, True, 128), R.refusal_point(ask, lambda: 1.0, False, 128)
    assert (one["most_all_answered"], one["refused_from"]) == (OV.CALLER_IN_HAND, OV.CALLER_IN_HAND + 1), one
    assert (many["most_all_answered"], many["refused_from"]) == (OV.OPEN_IN_HAND, OV.OPEN_IN_HAND + 1), many
    assert one["asked_again_after"] == many["asked_again_after"] == 200
    told = [s for s in one["steps"] + many["steps"] if "refused" in s]
    for s in told:
        assert s["refused"]["all_said_busy"] and s["refused"]["retry_after"] == [str(OV.RETRY_AFTER)], s
        assert s["refused"]["slowest_s"] < 0.5, "told busy only after a wait"
        assert s["health_meanwhile"]["answered"] == s["health_meanwhile"]["asked"] > 0
    assert R.load_problems({"a": one, "b": many}) == []


def test_g195_busy_changes_are_refused_past_their_turn_and_the_mixture_asks_several_heavy_kinds(served):
    import release_caps_measure as R
    got = R.busy_as_shipped(R.asker(served(0.01, 0.4, in_hand=16, writes=1, wait_most=0.2)), lambda: 1.0, ramp_most=1, changes=(1, 4, 8))
    assert got["changes_by_many_people"]["refused_from"] == 4, got
    rec = R.worked_together(R.asker(served(0.01)), lambda: 1.0, ramp_most=1, counts=(1, 3))
    assert R.load_problems(rec) == [] and [s["at_once"] for s in rec["composed_at_once"]] == [1, 3]
    assert set(rec["heavy_mixture_with_an_entitys_writes"]["by_kind"]) == {"compose", *R.WRITES, *R.COLD}
    assert set(rec["heavy_mixture_on_a_server_just_started"]["by_kind"]) == {"compose", *R.COLD}
    assert [s["step"] for s in rec["one_entity_step_by_step"]["steps"]] == ["journey", "establish", "app-archetype", *R.WRITES]
    #  what broke is named, the next part still runs, and the record is not whole
    said = []
    rec = R.worked_together(R.asker(served(0.01, break_on="establish")), lambda: 1.0, said.append, ramp_most=1, counts=(1,))
    bad = R.load_problems(rec)
    assert any("NOT MEASURED" in s for s in said) and any(b.startswith("one_entity_step_by_step") for b in bad), (said, bad)
    assert rec["reads_by_many_people"]["steps"], "a part that broke ended the run"
    assert R.load_problems({"x": {"statuses": {"500": 1}}}) and R.load_problems({"x": {
        "statuses": {"200": 1}, "health_meanwhile": {"asked": 2, "answered": 1}}})


def test_g195_busy_the_part_that_posts_asks_the_loopback_alone_and_no_option_of_the_script_reaches_it():
    import release_caps_measure as R
    from agentic_core.ivva import capacity as K
    for base in ("http://127.0.0.1.example:8000", "http://localhost:8000", "https://127.0.0.1:8000", "http://127.0.0.1:8000/x"):
        with pytest.raises(SystemExit, match="127.0.0.1 only"):
            R.asker(base)
    src = (ROOT / "scripts/release_caps_measure.py").read_text(encoding="utf-8")
    main = src[src.index("\ndef main("):]
    assert not any(w in main for w in ("asker", "busy_as_shipped", "worked_together", "POST")), "the Owner's run posts"
    assert (R.MADE_UP, R.CARRIED, R.WRITES) == (K.MADE_UP, K.CARRIED, K.WRITES), "two made-up entities"


def test_g195_busy_the_driver_measures_both_containers_and_a_break_in_the_first_is_red_at_the_end(monkeypatch, tmp_path):
    import io

    import heavy_ci as H
    import release_caps_measure as R
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    monkeypatch.setattr(H, "_caps_started", lambda run, r: ("m", "c", dict(H.CAPS), 3))
    monkeypatch.setattr(H, "_caps_after", lambda: {"running": True, "ended_for_memory": False})
    monkeypatch.setattr(R, "cgroup_caps", lambda m, c: dict(H.CAPS))
    whole = {"statuses": {"200": 2, "503": 1}, "at_once": 3, "answered_slowest_s": 1.0, "memory_peak_mib": 9.0,
             "refused": {"count": 1, "slowest_s": 0.1, "all_said_busy": True, "retry_after": ["10"]},
             "health_meanwhile": {"asked": 2, "answered": 2, "slowest_s": 0.1}}
    monkeypatch.setattr(R, "_http_pacing", lambda base: lambda: {"rpm": 6000, **{k: 0 for k in R.PACING_FIGURES}})
    monkeypatch.setattr(R, "busy_as_shipped", lambda a, s, say: {"reads": {
        "refused_from": 3, "asked_again_after": 200, "steps": [whole]}})
    monkeypatch.setattr(R, "worked_together", lambda a, s, say: {"mix": whole})

    def go():
        run = H.Run("caps", io.StringIO())
        first = H.caps(run)
        return first, H.caps_together(run), run.said
    monkeypatch.setattr(H, "caps_reads", lambda *a: [])
    a, b, said = go()
    assert (a, b) == (0, 0) and any("told busy from 3 at once" in s for s in said), said
    recs = [json.loads(s.split(" record ", 1)[1]) for s in said if " record " in s]
    assert [r["parts"] for r in recs] == [{"reads": {"refused_from": 3, "asked_again_after": 200, "steps": [whole]}}, {"mix": whole}]
    assert all(r["gateway_pacing"]["rpm"] == 6000 for r in recs)
    #  beside each figure of a request that composes: the pace was lifted here, and what a person meets with it on
    assert all(r["gateway_pace"] == H.PACE for r in recs) and "20 calls a minute" in H.PACE and "FU-3661" in H.PACE
    figures = [s for s in said if " at once: statuses " in s]
    assert figures and all("gateway's pace lifted" in s for s in figures), figures
    monkeypatch.setattr(H, "caps_reads", lambda *a: ["/health did not answer"])
    a, b, said = go()
    assert (a, b) == (0, 1), "a break in the first container cost the second, or was not said"
    assert "caps-together" in H.COMMANDS


def test_g195_busy_the_lifted_server_changes_the_shares_alone():
    src = (ROOT / ".github/heavy/caps_server.py").read_text(encoding="utf-8")
    sets = [ln for ln in src.splitlines() if ln.startswith("overload.")]
    assert sets == ["overload.OPEN_IN_HAND = overload.IN_HAND", "overload.WRITES_AT_ONCE = overload.CALLER_WRITES = 64"]
    assert "os.environ[" not in src and "caps_server" not in (ROOT / "Dockerfile").read_text(encoding="utf-8")
