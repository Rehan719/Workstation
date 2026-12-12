"""G20 review 1: promotion's environment evidence cannot be satisfied by runs that compare nothing, and immune declares
the stricter class.

Each guard goes red without its fix. Nothing connects outward and no model is asked: every run is a made-up kept record
(the helpers of test_g20_models), and the slot's tag is a made-up setting (monkeypatch)."""
from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))
from test_g20_models import ALL_PASS, _env_run, stores  # noqa: E402,F401


def _evidence(monkeypatch, runs, cand, inc, **kw):
    from agentic_core.ai.native import pool
    from agentic_core.lab import record
    monkeypatch.setattr(record, "all_runs", lambda: runs)
    return pool.promotion_evidence("lead_model_1", cand, inc, **kw)


def test_review1_g20_promotion_evidence_is_two_whole_runs_of_the_set_and_of_the_tag_the_slot_has_now(monkeypatch,
                                                                                                      stores):
    from agentic_core.ai.native import pool
    monkeypatch.setenv(pool.setting_name("lead_model_1"), "g20r1-made-up-tag:q4")
    good_c, good_i = _env_run("r1-c", "lead_model_1", ALL_PASS), _env_run("r1-i", "floor", ALL_PASS)
    assert _evidence(monkeypatch, [good_c, good_i], "r1-c", "r1-i")["incumbent"] == "floor"

    #  (1) mismatched parts of the set: the candidate ran AE01 (pass), the incumbent AE02 (fail)
    c1, i1 = _env_run("r1-c1", "lead_model_1", {"AE01": "pass"}), _env_run("r1-i1", "floor", {"AE02": "fail"})
    with pytest.raises(pool.Refused, match="does not cover the current set"):
        _evidence(monkeypatch, [c1, i1], "r1-c1", "r1-i1")
    #  (2) an empty run on both sides
    c2, i2 = _env_run("r1-c2", "lead_model_1", {}), _env_run("r1-i2", "floor", {})
    with pytest.raises(pool.Refused, match="does not cover the current set"):
        _evidence(monkeypatch, [c2, i2], "r1-c2", "r1-i2")
    #  (3) an incumbent that ran nothing (stopped or errored on every case) admits a candidate that fails every case
    i3 = _env_run("r1-i3", "floor", {k: "error" for k in ALL_PASS})
    c3 = _env_run("r1-c3", "lead_model_1", {k: "fail" for k in ALL_PASS})
    with pytest.raises(pool.Refused, match="did not run AE01"):
        _evidence(monkeypatch, [c3, i3], "r1-c3", "r1-i3")
    i3s = {**_env_run("r1-i3s", "floor", ALL_PASS), "stopped": True}
    with pytest.raises(pool.Refused, match="stopped part-way"):
        _evidence(monkeypatch, [good_c, i3s], "r1-c", "r1-i3s")
    #  (4) one run as both arms (the promoted default is the candidate slot's own tag)
    with pytest.raises(pool.Refused, match="one run is never both"):
        _evidence(monkeypatch, [good_c], "r1-c", "r1-c", lifecycle={"default_local": "g20r1-made-up-tag:q4"})
    #  (5) a stale run: made while the slot named another model, then the slot's setting changed
    monkeypatch.setenv(pool.setting_name("lead_model_1"), "g20r1-another-made-up-tag:q8")
    with pytest.raises(pool.Refused, match="stale"):
        _evidence(monkeypatch, [good_c, good_i], "r1-c", "r1-i")
    fresh = _env_run("r1-c5", "lead_model_1", ALL_PASS)
    assert _evidence(monkeypatch, [fresh, good_i], "r1-c5", "r1-i")["candidate_run"]["run_id"] == "r1-c5"
    no_ref = {**fresh, "run_id": "r1-c6", "model_tag_sha256": None}
    with pytest.raises(pool.Refused, match="stale"):
        _evidence(monkeypatch, [no_ref, good_i], "r1-c6", "r1-i")
    #  the reference names no model, and a bare name and its ':latest' are one tag
    ref = pool.tag_ref("g20r1-made-up")
    assert ref == pool.tag_ref("g20r1-made-up:latest") and "g20r1" not in ref and len(ref) == 64


def test_review1_g20_the_runner_keeps_the_slots_tag_by_reference(monkeypatch, stores, tmp_path):
    from agentic_core.ai.native import pool
    from agentic_core.lab import fixtures, runner
    monkeypatch.setenv(pool.setting_name("lead_model_2"), "g20r1-made-up-tag:q4")
    env1 = [e for e in fixtures.environments() if e["id"] == "AE01"]

    def maker(root, arm, setting, seed, serve=False, model_tag=None):
        box = pathlib.Path(root) / arm
        (box / "data").mkdir(parents=True, exist_ok=True)
        ref = fixtures.REFERENCES["tool_choice"]
        return {"root": box, "code": box, "data": box / "data", "marker": {"synthetic": True},
                "base": "http://127.0.0.1:1", "transport": lambda m, u, b, h: (ref["status"], ref["response"])}
    rec = runner.run_environments("core", tmp_path / "r1", model="lead_model_2", maker=maker, teardown=lambda a: True,
                                  worker=lambda: {"available": True, "why": "a made-up worker"}, envs=env1, keep=False)
    assert rec["model_tag_sha256"] == pool.tag_ref("g20r1-made-up-tag:q4")
    assert "g20r1-made-up-tag" not in str(rec)
    rec = runner.run_environments("core", tmp_path / "r1f", maker=maker, teardown=lambda a: True,
                                  worker=lambda: {"available": True, "why": "a made-up worker"}, envs=env1, keep=False)
    assert rec["model_tag_sha256"] is None


def test_review1_g20_immune_declares_the_stricter_class():
    """immune's hot endpoint carries what a caller named (POST /mgmt/nonconformance's vsb_id, as typed: qms.<id>) and
    local models' names (model:<name>): platform_metadata ("no person's words") is laxer than that data."""
    from agentic_core.api import resource_fabric as F
    from agentic_core.organism import immune as I
    src = (ROOT / "agentic_core/api/management_systems.py").read_text(encoding="utf-8")
    assert 'immune_endpoint = f"qms.{req.vsb_id' in src, "the caller-named label this guard is about moved"
    assert "hot_endpoint" in (ROOT / "agentic_core/api/resource_fabric.py").read_text(encoding="utf-8")
    assert hasattr(I, "immune")
    assert F._CONTRACT["immune"]["data_class"] == "person_entered"
    assert F._BY_ID["immune"]["data_class"] == "person_entered"
