"""G138 (FU-3428) - the model coverage matrix, the gate every consumer reads, tiers by measured size, embeddings as a
slot kind with its floor, the IVVA check and the bigger-machine runbook. Nothing here downloads or runs a model."""
from __future__ import annotations

import asyncio
import copy
import json
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
GiB = 1_000_000_000


def _machine(ram=64.0, cuda=True):
    return {"ram_gb": ram, "ram_basis": "made up", "cuda": cuda, "cuda_basis": "made up", "cpu_count": 8}


def _runtime(monkeypatch, sizes, ram=64.0, cuda=True):
    """A made-up local runtime: each name with the size its list reports (names say nothing about size)."""
    from agentic_core.ai.native import model_resource as mr, tiers
    monkeypatch.setattr(mr, "ollama_up", lambda: True)
    monkeypatch.setattr(mr, "local_models", lambda: sorted(sizes))
    monkeypatch.setattr(mr, "local_model_capabilities", lambda n: None)
    monkeypatch.setattr(mr, "local_model_size_facts", lambda n: dict(sizes.get(n) or {}))
    monkeypatch.setattr(tiers, "machine", lambda: _machine(ram, cuda))


# ── (1) tiers by measured size ─────────────────────────────────────────────────────────────────────────────────────
def test_g138_tier_for_size_reads_the_count_then_the_file_never_the_name():
    from agentic_core.ai.native.tiers import tier_for_size, parse_parameter_size
    assert parse_parameter_size("8.0B") == 8 * GiB and parse_parameter_size("567M") == 567_000_000
    assert parse_parameter_size("") is None and parse_parameter_size(True) is None
    assert tier_for_size("3.2B")[0] == "reflex_routing"
    assert tier_for_size("1B")[0] == "reflex_routing"
    assert tier_for_size("7.6B")[0] == "domain_specialist" and tier_for_size("8.0B")[0] == "domain_specialist"
    assert tier_for_size("14.8B")[0] == "synthesis" and tier_for_size("15B")[0] == "synthesis"
    assert tier_for_size(None, int(4.9 * GiB))[0] == "domain_specialist"
    assert tier_for_size(None, int(9.0 * GiB))[0] == "synthesis"
    assert tier_for_size(None, int(2.0 * GiB))[0] == "reflex_routing"
    assert tier_for_size("5.1B", int(10.2 * GiB))[0] == "reflex_routing"      # the count outranks the file
    assert tier_for_size(None, None)[0] is None


def test_g138_registry_puts_7_8b_in_domain_specialist_and_14_15b_in_synthesis(monkeypatch):
    from agentic_core.ai.native import tiers
    #  the names deliberately say the opposite of the size: the size decides
    _runtime(monkeypatch, {"tiny-name": {"parameter_size": "8.0B", "size_bytes": int(4.9 * GiB)},
                           "huge-name": {"parameter_size": "3.2B", "size_bytes": int(2.0 * GiB)},
                           "mid": {"parameter_size": "14.8B"},
                           "file-only": {"size_bytes": int(4.7 * GiB)},
                           "unsized": {}})
    t = tiers.registry()["tiers"]
    assert t["reflex_routing"]["resources"] == ["huge-name", "unsized"], t["reflex_routing"]
    assert t["domain_specialist"]["resources"] == ["file-only", "tiny-name"]
    assert t["synthesis"]["resources"] == ["mid"]
    assert "8.0B parameters" in t["domain_specialist"]["resources_basis"]
    assert tiers.TIERS["perception"]["needs"]["gpu"] is True and tiers.TIERS["synthesis"]["needs"]["gpu"] is True


def test_g138_a_tier_that_is_not_runnable_holds_none_and_an_8b_is_not_a_reflex_resource(monkeypatch):
    from agentic_core.ai.native import tiers
    _runtime(monkeypatch, {"small": {"parameter_size": "3.2B"}, "eight": {"parameter_size": "8.0B"},
                           "fourteen": {"parameter_size": "14B"}}, ram=8.0, cuda=False)
    t = tiers.registry()["tiers"]
    assert t["reflex_routing"]["resources"] == ["small"]
    assert t["domain_specialist"]["resources"] == [] and t["synthesis"]["resources"] == []
    assert "not runnable" in t["domain_specialist"]["resources_basis"]


def test_g138_grave_domains_stay_with_the_floor_whatever_is_runnable():
    from agentic_core.ai.native import coverage, tiers
    ok, why = coverage.grave_routing_holds()
    assert ok, why
    for g in tiers.GRAVE_DOMAINS:
        assert g in why


# ── (3) the matrix ─────────────────────────────────────────────────────────────────────────────────────────────────
def test_g138_the_matrix_covers_every_slot_and_modality_with_the_nine_items():
    from agentic_core.ai.native import coverage, model_resource as mr
    m = coverage.matrix()
    keys = {(r["key"], r["modality"]) for r in m["rows"]}
    for i in range(1, len(mr.CANDIDATE_LEADS) + 1):
        assert (f"lead_model_{i}", "llm") in keys
    multimodal = [i + 1 for i, l in enumerate(mr.CANDIDATE_LEADS) if "multimodal" in l["notes"]]
    assert multimodal and all((f"lead_model_{i}", "vision") in keys for i in multimodal)
    for e in ("engine:vision", "engine:speech_to_text", "engine:speech_acoustic", "engine:ocr_layout",
              "engine:embeddings"):
        assert any(k == e for k, _ in keys), e
    assert set(coverage.MODALITIES) == {mod for _, mod in keys}
    for r in m["rows"]:
        assert list(r["items"]) == list(coverage.ITEMS) and len(coverage.ITEMS) == 9
        assert r["complete"] is (not r["missing"])
    assert {x["id"] for x in m["rulings"]} >= {"weights_on_test_machine", "vision_brought_forward", "gpu_pending"}
    assert all(x["date"] == "2026-12-26" for x in m["rulings"] if x["id"] != "care_on_owner_machine")
    assert m["complete_rows"] == []                       # no person has promoted anything


def test_g138_the_copy_is_the_rendering_and_a_typed_cell_is_red_and_admits_nothing(monkeypatch, tmp_path):
    from agentic_core.ai.native import coverage
    import importlib.util
    spec = importlib.util.spec_from_file_location("mc138", ROOT / "scripts" / "model_coverage.py")
    mc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mc)
    committed = json.loads((ROOT / "docs" / "MODEL_COVERAGE.json").read_text(encoding="utf-8"))
    fresh = coverage.matrix()
    assert coverage.check(committed, fresh) == [], "run python scripts/model_coverage.py write"
    typed = copy.deepcopy(committed)
    row = next(r for r in typed["rows"] if r["key"] == "lead_model_1" and r["modality"] == "llm")
    for i in row["items"].values():
        i["met"] = True
    row["complete"], row["missing"] = True, []
    assert coverage.check(typed, fresh), "a typed cell must be red"
    #  the typed copy put where the copy lives: the gate still reads the records, so it admits nothing
    planted = tmp_path / "MODEL_COVERAGE.json"
    planted.write_text(coverage.render(typed), encoding="utf-8")
    monkeypatch.setattr(coverage, "MATRIX_PATH", planted)
    coverage.clear_cache()
    assert coverage.admit("lead_model_1", "llm")["admitted"] is False     # the gate reads the records, not the copy


def _made(rec):
    """CHANGED ON PURPOSE (G163, FU-3430): every record but a person's promotion is sealed as its producer writes it; one
    without a seal is typed, and is refused (integration_tests/test_g163_test_machine.py drives the producers)."""
    from agentic_core.ai.native import coverage
    return rec if rec["kind"] == "promotion" else coverage.sealed(rec)


def _fake_root(tmp_path, slot="lead_model_1", drop=()):
    """A made-up tree: every record of the bar for one slot, written as a test machine would (no model id)."""
    from agentic_core.ai.native import coverage
    d = tmp_path / "docs"
    (d / "lab_runs").mkdir(parents=True)
    (d / "model_coverage").mkdir()
    sv = {"version": 1, "digest": "d" * 64}
    for who in (slot, "floor"):
        (d / "lab_runs" / f"{who}.json").write_text(json.dumps({
            "kind": "environments", "model_slot": who, "set_calibrated": True, "set_version": sv,
            "model_tag_sha256": "a" * 64 if who != "floor" else None}), encoding="utf-8")
    for disc in coverage.REVIEW_DISCIPLINES:
        (d / f"{disc.upper()}_REVIEW_CALIBRATION_RESULTS.json").write_text(json.dumps({"runs": [{
            "run_id": f"cal-{disc}", "model_slot": slot, "score": {"meets_bar": True},
            "served_identity": {"model": "made-up", "build_digest": "b" * 64}}]}), encoding="utf-8")
    common = {"slot": slot, "modality": "llm", "machine_label": "test-machine-1", "recorded_on": "2026-12-27",
              "honest_line": f"{slot}, build bbbb, on CPU", "runtime_digest": "9" * 64}
    recs = {"weights": {"weight_format": "gguf", "file_sha256": "c" * 64, "parameter_count": 8 * GiB,
                        "runtime_digest": "9" * 64},
            "heldout": {"passing": 6, "denominator": 7, "floor_passing": 5, "floor_denominator": 7,
                        "set_digest": "e" * 64},
            "screens": {"passed": True, "cases": ["injection", "refusal"]},
            "capacity": {"memory_peak_mib": 6100, "latency_s": 4.2},
            "fallback": {"cases": {c: {"floor_served": True} for c in coverage.FALLBACK_CASES}},
            "promotion": {"evidence_digests": ["1" * 64, "2" * 64], "approval_id": "appr-1", "decided_by": "person"}}
    for k, v in recs.items():
        if k not in drop:
            (d / "model_coverage" / f"{slot}__llm__{k}.json").write_text(
                json.dumps(_made({"kind": k, **common, **v})), encoding="utf-8")
    return tmp_path


def test_g138_a_row_is_complete_only_with_all_nine_and_each_is_read_from_a_record(tmp_path):
    from agentic_core.ai.native import coverage
    m = coverage.matrix(_fake_root(tmp_path / "a"))
    row = next(r for r in m["rows"] if r["key"] == "lead_model_1" and r["modality"] == "llm")
    assert row["tier"] == "domain_specialist", row["tier_basis"]
    assert row["complete"], row["missing"]
    for missing, item in (("promotion", "promotion"), ("fallback", "floor_fallback"), ("capacity", "capacity"),
                          ("screens", "screens_and_grave_routing"), ("heldout", "heldout_and_environments"),
                          ("weights", "licence_and_weights")):
        m2 = coverage.matrix(_fake_root(tmp_path / missing, drop=(missing,)))
        r2 = next(r for r in m2["rows"] if r["key"] == "lead_model_1" and r["modality"] == "llm")
        assert not r2["complete"] and item in r2["missing"], (missing, r2["missing"])
    #  a non-permissive slot never completes, whatever its records say
    m3 = coverage.matrix(_fake_root(tmp_path / "lic", slot="lead_model_7"))
    r3 = next(r for r in m3["rows"] if r["key"] == "lead_model_7" and r["modality"] == "llm")
    assert "licence_and_weights" in r3["missing"]


def test_g138_a_record_naming_a_model_or_lacking_a_field_is_refused():
    from agentic_core.ai.native import coverage
    good = {"kind": "capacity", "slot": "lead_model_2", "modality": "llm", "machine_label": "t", "recorded_on": "d",
            "honest_line": "x", "memory_peak_mib": 1, "latency_s": 1, "runtime_digest": "9" * 64}
    assert coverage.record_problem(_made(good)) is None
    assert "model id" in coverage.record_problem(_made({**good, "model": "something"}))
    assert "latency_s" in coverage.record_problem(_made({k: v for k, v in good.items() if k != "latency_s"}))
    assert "is not one of" in coverage.record_problem(_made({**good, "modality": "smell"}))


# ── (4) the gate ───────────────────────────────────────────────────────────────────────────────────────────────────
def test_g138_the_local_path_holds_an_incomplete_8b_slot_and_the_floor_serves(monkeypatch):
    import importlib
    from agentic_core.ai.native import coverage, model_resource as mr
    import httpx
    orc = importlib.import_module("agentic_core.ai.native.orchestrator")
    monkeypatch.setattr(mr, "local_model_size_facts", lambda n: {"parameter_size": "8.0B", "size_bytes": None})
    monkeypatch.setattr(mr, "local_model_digest", lambda n: "f" * 64)
    coverage.clear_cache()
    a = coverage.admit_local("made-up-eight:q4")
    assert a["admitted"] is False and a["slot"] is None and "no pool slot" in a["why"]
    #  a slot's weights record names the build, but its row is incomplete: still held, and the row says what it lacks
    m = coverage.matrix()
    row = next(r for r in m["rows"] if r["key"] == "lead_model_4" and r["modality"] == "llm")
    m["rows"] = [dict(r) for r in m["rows"]]
    next(r for r in m["rows"] if r is not row and r["key"] == "lead_model_4" and r["modality"] == "llm")["build_digest"] = "f" * 64
    monkeypatch.setattr(coverage, "current", lambda: m)
    a = coverage.admit_local("made-up-eight:q4")
    assert a["admitted"] is False and a["slot"] == "lead_model_4" and "lacks" in a["why"]
    monkeypatch.delenv("AI_DISABLE_LOCAL", raising=False)
    monkeypatch.setattr(orc, "_ungated", lambda *a, **k: None)

    class _NoClient:
        def __init__(self, *a, **k):
            raise AssertionError("a held model was asked")
    monkeypatch.setattr(httpx, "AsyncClient", _NoClient)
    with pytest.raises(orc.ResourceSkipped) as e:
        asyncio.run(orc.orchestrator._run_model("ollama:made-up-eight:q4", "hello"))
    assert "coverage gate" in e.value.reason


def test_g138_a_complete_row_admits_and_the_router_uses_it_otherwise_falls_back(monkeypatch, tmp_path):
    from agentic_core.ai.native import coverage, tiers
    from agentic_core.ai.native import model_resource as mr
    _runtime(monkeypatch, {"made-up-eight": {"parameter_size": "8.0B"}, "small": {"parameter_size": "3.2B"}})
    monkeypatch.setattr(mr, "local_model_digest", lambda n: "9" * 64 if n == "made-up-eight" else None)
    coverage.clear_cache()
    r = tiers.route("care")
    assert r["tier"] != "domain_specialist"
    assert any("held by the coverage gate" in c["why_not"] for c in r["considered"]), r["considered"]
    #  the same slot with every record of the bar (a made-up tree): admitted, and the router uses it
    m = coverage.matrix(_fake_root(tmp_path))
    monkeypatch.setattr(coverage, "current", lambda: m)
    assert coverage.admit_local("made-up-eight")["admitted"] is True
    r2 = tiers.route("care")
    assert r2["tier"] == "domain_specialist" and r2["resources"] == ["made-up-eight"]
    #  a grave domain still never reaches it
    assert tiers.route("medical")["tier"] == "deterministic_logic"


def test_g138_vision_and_the_transcriber_are_held_until_their_rows_complete(monkeypatch, tmp_path):
    from agentic_core.ai.native import coverage
    from agentic_core.avatars import api as av
    from agentic_core.describe import media
    import httpx
    coverage.clear_cache()
    monkeypatch.setenv("OLLAMA_VISION_MODEL", "made-up-vision")

    asked = []

    class _NoClient:
        def __init__(self, *a, **k):
            asked.append(1)
            raise AssertionError("a held vision model was asked")
    monkeypatch.setattr(httpx, "AsyncClient", _NoClient)
    assert asyncio.run(av._ollama_vision("aGk=", "what is this")) is None
    assert asked == [], "a held vision model was asked"
    exe = tmp_path / "whisper-cli"
    exe.write_text("")
    mf = tmp_path / "m.bin"
    mf.write_text("")
    monkeypatch.setattr(media.shutil, "which", lambda b: str(exe))
    monkeypatch.setenv(media.TRANSCRIBER_SETTING, str(mf))
    from agentic_core.sandbox import namespace
    monkeypatch.setattr(namespace, "availability", lambda: {"available": True, "why": ""})
    st = media.transcriber_state()
    assert st["state"] != "installed" and "coverage gate" in st["said"]


def test_g138_every_consumer_reads_the_gate_and_idbo_vsb_reach_a_model_only_through_the_gateway():
    from agentic_core.ai.native import coverage
    for name, c in coverage.CONSUMERS.items():
        src = (ROOT / c["module"]).read_text(encoding="utf-8")
        if c["gate"].startswith("admit"):
            assert f"{c['gate']}(" in src, (name, c)
    gw = (ROOT / "agentic_core/ai/gateway.py").read_text(encoding="utf-8")
    assert "and _gate138()):" in gw, "the gateway's local stream must ask the coverage gate"
    direct = re.compile(r"api/generate|api/chat|OLLAMA_URL|OLLAMA_MODEL|local_models\(")
    files = [*(ROOT / "agentic_core" / "org").rglob("*.py"), *(ROOT / "agentic_core" / "vbs").rglob("*.py"),
             ROOT / "agentic_core/api/genesis.py"]
    bad = [str(f.relative_to(ROOT)) for f in files if direct.search(f.read_text(encoding="utf-8"))]
    assert bad == [], bad


# ── the small models keep their status ─────────────────────────────────────────────────────────────────────────────
def test_g138_the_small_3b_and_1b_models_lose_nothing(monkeypatch):
    from agentic_core.ai.native import coverage, tiers
    _runtime(monkeypatch, {"three": {"parameter_size": "3.2B", "size_bytes": int(2.0 * GiB)},
                           "one": {"parameter_size": "1.2B", "size_bytes": int(1.3 * GiB)}}, ram=8.0, cuda=False)
    coverage.clear_cache()
    t = tiers.registry()["tiers"]
    assert t["reflex_routing"]["resources"] == ["one", "three"]
    for n in ("three", "one"):
        a = coverage.admit_local(n)
        assert a["admitted"] is True and a["kept"] is True
    r = tiers.route("routing")
    assert r["tier"] == "reflex_routing" and sorted(r["resources"]) == ["one", "three"]
    #  what the 3B slot had (its environment run, its calibration run, its honest model line) is in its row
    m = coverage.matrix()
    row = next(x for x in m["rows"] if x["key"] == "lead_model_8" and x["modality"] == "llm")
    assert row["items"]["honest_model_line"]["met"] is True
    ev = row["items"]["honest_model_line"]["evidence"]
    assert any("lab-env-9a972c1486" in e for e in ev) and any("cal-8c7430765c" in e for e in ev)
    #  and the check calls a lost cell a regression
    lost = copy.deepcopy(m)
    lr = next(x for x in lost["rows"] if x["key"] == "lead_model_8" and x["modality"] == "llm")
    lr["items"]["honest_model_line"]["met"] = False
    assert any(p.startswith("REGRESSION lead_model_8/llm honest_model_line") for p in coverage.check(m, lost))


# ── (2) embeddings, (5) IVVA, (6) the runbook ─────────────────────────────────────────────────────────────────────
def test_g138_embeddings_floor_is_deterministic_lexical_and_wired_to_no_consumer():
    from agentic_core.ai.native import embeddings as em
    out = em.embed(["the cat sat", "the cat sat", "a dog ran"])
    assert out["served_by"] == em.FLOOR and out["coverage_gate"]["admitted"] is False
    a, b, c = out["vectors"]
    assert a == b and len(a) == em.DIMENSIONS and abs(sum(x * x for x in a) - 1.0) < 1e-9
    assert em.similarity(a, b) > em.similarity(a, c)
    users = [str(f.relative_to(ROOT)) for f in (ROOT / "agentic_core").rglob("*.py")
             if f.name not in ("embeddings.py", "coverage.py")
             and re.search(r"native\.embeddings|native import embeddings", f.read_text(encoding="utf-8"))]
    assert users == [], users


def test_g138_the_ivva_check_is_registered_and_passes_on_the_tree():
    from agentic_core.ivva import checks
    assert checks.registered("model_coverage")
    assert checks.CHECKS["model_coverage"]["script"] == ("scripts/model_coverage.py", ("--check",))
    import importlib.util
    spec = importlib.util.spec_from_file_location("mc138b", ROOT / "scripts" / "model_coverage.py")
    mc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mc)
    assert mc.problems() == []


SECRETS = re.compile(r"ANTHROPIC_API_KEY|OPENAI_API_KEY|SUNNAH_API|SIGNING_KEY|owner_signing|\.env\b|api key=",
                     re.IGNORECASE)


def test_g138_the_runbook_carries_the_rules_and_no_step_uses_an_owner_secret_or_a_model_id():
    from agentic_core.ai.native import model_resource as mr
    rb = (ROOT / "docs" / "BIG_MACHINE_RUNBOOK.md").read_text(encoding="utf-8")
    for must in ("consent", "deleted after", "No Owner secrets", "signing key", "sunnah.com key",
                 "Care calibration is NOT run on a borrowed machine", "MQ40", "made-up data", "2026-12-26",
                 "still not switched on for users", "permissive licences only", "G139", "G140", "G141",
                 "FU-2895", "FU-2163", "FU-2763", "FU-3071", "FU-2916", "FU-2845", "FU-1861", "branch",
                 #  review 2: G142's coding agents, and the ctypes block kept (FU-3071 closed on the 2026-12-26 ruling)
                 "G142", "FU-2950", "FU-2951", "FU-3061", "in its own worker environment only",
                 "FU-3071, the Owner's ruling of 2026-12-26"):
        assert must in rb, must
    steps = rb.split("## Order of work", 1)[1].split("## What each run writes", 1)[0]
    assert not SECRETS.search(steps), SECRETS.search(steps)
    names = [x for l in mr.CANDIDATE_LEADS for x in (l["name"], l["id"], l.get("runtime_tag")) if x]
    for f in ("docs/BIG_MACHINE_RUNBOOK.md", "docs/MODEL_COVERAGE.json", "agentic_core/ai/native/coverage.py",
              "agentic_core/ai/native/embeddings.py", "scripts/model_coverage.py"):
        text = (ROOT / f).read_text(encoding="utf-8").lower()
        hit = [n for n in names if n.lower() in text]
        assert hit == [], (f, hit)


# ── review 1 (G138): rows bound to their build; the records protected; a held vision model said so ─────────────────
def _engine_root(tmp_path, key, modality, build, ev_build=None):
    """A made-up tree completing an engine's row on `build` (its evidence made on `ev_build`, the same by default)."""
    from agentic_core.ai.native import coverage
    d = tmp_path / "docs"
    (d / "model_coverage").mkdir(parents=True)
    (d / "CAPABILITY_CENSUS.json").write_text(json.dumps({"leads": {"rows": [
        {"slot": key, "weight_licence_class": "permissive"}]}}), encoding="utf-8")
    common = {"slot": key, "modality": modality, "machine_label": "test-machine-1", "recorded_on": "2026-12-27",
              "honest_line": f"{key}, on CPU"}
    recs = {"weights": {"weight_format": "gguf", "file_sha256": "c" * 64, "runtime_digest": build},
            "eval": {"set_digest": "e" * 64, "metric": "m", "value": 1, "floor_value": 0},
            "screens": {"passed": True, "cases": ["injection"]},
            "capacity": {"memory_peak_mib": 10, "latency_s": 1.0},
            "fallback": {"cases": {c: {"floor_served": True} for c in coverage.FALLBACK_CASES}},
            "promotion": {"evidence_digests": ["1" * 64, "2" * 64], "approval_id": "appr-1", "decided_by": "person"}}
    for k, v in recs.items():
        (d / "model_coverage" / f"{key.replace(':', '_')}__{modality}__{k}.json").write_text(json.dumps(_made(
            {"kind": k, **common, "runtime_digest": build if k == "weights" else (ev_build or build), **v})),
            encoding="utf-8")
    return tmp_path


def _row_of(m, key, modality):
    return next(r for r in m["rows"] if r["key"] == key and r["modality"] == modality)


def test_g138r1_a_row_counts_only_its_builds_records_and_an_engine_admits_only_its_build(monkeypatch, tmp_path):
    from agentic_core.ai.native import coverage, model_resource as mr
    #  a record with no build is refused; evidence made on another build (a stale record) completes nothing
    good = {"kind": "capacity", "slot": "lead_model_2", "modality": "llm", "machine_label": "t", "recorded_on": "d",
            "honest_line": "x", "memory_peak_mib": 1, "latency_s": 1, "runtime_digest": "9" * 64}
    assert "runtime_digest" in coverage.record_problem(_made({k: v for k, v in good.items() if k != "runtime_digest"}))
    root = _fake_root(tmp_path / "stale")
    f = root / "docs" / "model_coverage" / "lead_model_1__llm__screens.json"
    f.write_text(json.dumps(_made({**json.loads(f.read_text(encoding="utf-8")), "runtime_digest": "a" * 64})),
                 encoding="utf-8")
    r = _row_of(coverage.matrix(root), "lead_model_1", "llm")
    assert not r["complete"] and "screens_and_grave_routing" in r["missing"], r["missing"]
    assert not _row_of(coverage.matrix(_engine_root(tmp_path / "ev", "engine:vision", "vision", "9" * 64,
                                                    ev_build="a" * 64)), "engine:vision", "vision")["complete"]
    #  the vision engine's complete row admits the build it was made on, and no other build
    m = coverage.matrix(_engine_root(tmp_path / "v", "engine:vision", "vision", "9" * 64))
    assert _row_of(m, "engine:vision", "vision")["complete"], _row_of(m, "engine:vision", "vision")["missing"]
    monkeypatch.setattr(coverage, "current", lambda: m)
    monkeypatch.setattr(mr, "local_model_digest", lambda n: {"covered-vision": "9" * 64}.get(n, "7" * 64))
    assert coverage.admit_vision("covered-vision")["admitted"] is True
    held = coverage.admit_vision("another-vision")
    assert held["admitted"] is False and "not the build" in held["why"], held
    monkeypatch.setattr(mr, "local_model_digest", lambda n: None)
    assert coverage.admit_vision("covered-vision")["admitted"] is False
    #  the transcriber: its row admits only the model file it was made on (by the file's sha256)
    mine, other = tmp_path / "w.bin", tmp_path / "w2.bin"
    mine.write_bytes(b"made-up weights")
    other.write_bytes(b"other made-up weights")
    m2 = coverage.matrix(_engine_root(tmp_path / "s", "engine:speech_to_text", "speech_to_text",
                                      coverage.file_digest(mine)))
    monkeypatch.setattr(coverage, "current", lambda: m2)
    from agentic_core.describe import media
    from agentic_core.sandbox import namespace
    exe = tmp_path / "whisper-cli"
    exe.write_text("")
    monkeypatch.setattr(media.shutil, "which", lambda b: str(exe))
    monkeypatch.setattr(namespace, "availability", lambda: {"available": True, "why": ""})
    monkeypatch.setenv(media.TRANSCRIBER_SETTING, str(mine))
    assert media.transcriber_state()["state"] == "installed"
    monkeypatch.setenv(media.TRANSCRIBER_SETTING, str(other))
    st = media.transcriber_state()
    assert st["state"] != "installed" and "not the build" in st["said"], st


def test_g138r1_the_coverage_records_are_protected():
    from agentic_core.api import change_control as CC
    named = CC.protected_named({"title": "a synthetic change", "affected_systems": [
        "docs/model_coverage/lead_model_2__llm__promotion.json"], "description": ""})
    assert named, "a coverage record the gate reads is not a protected path"


def test_g138r1_a_held_vision_model_is_said_held_not_missing(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from agentic_core.ai.native import coverage
    from agentic_core.avatars import api as av
    import httpx
    coverage.clear_cache()
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("OLLAMA_VISION_MODEL", "made-up-vision")

    class _NoClient:
        def __init__(self, *a, **k):
            raise AssertionError("a held vision model was asked")
    app = FastAPI()
    app.include_router(av.router, prefix="/api/v1")
    with TestClient(app) as c:
        monkeypatch.setattr(httpx, "AsyncClient", _NoClient)
        r = c.post("/api/v1/avatar/chat", json={"message": "what is in this picture", "image_base64": "aGk=",
                                                "context": "general"})
    assert r.status_code == 200, r.text[:300]
    b = r.json()
    assert b["image_understood"] is False and b["image_status"] == "held_by_coverage_gate", b["image_status"]
    assert "held by the coverage gate" in (b["image_refusal"] or ""), b["image_refusal"]


# ── review 2 ──────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g138_review2_a_latest_named_8b_is_sized_and_held_not_kept(monkeypatch):
    """OLLAMA_MODEL may name "<name>:latest"; the runtime's list keys that model by its short name. The size must be
    read by the short name too, or an 8B model counts as unsized and is kept past the gate."""
    from agentic_core.ai.native import coverage, model_resource as mr
    sizes = {"made-up-eight": {"parameter_size": "8.0B", "size_bytes": int(4.9 * GiB)}}
    monkeypatch.setattr(mr, "local_model_size_facts", lambda n: dict(sizes.get(n) or {}))
    monkeypatch.setattr(mr, "local_model_digest", lambda n: None)
    coverage.clear_cache()
    for name in ("made-up-eight", "made-up-eight:latest"):
        a = coverage.admit_local(name)
        assert a["admitted"] is False and a["kept"] is False and a["tier"] == "domain_specialist", (name, a)


def test_g138_review2_a_promoted_docling_is_held_until_its_ocr_layout_row_completes(monkeypatch, tmp_path):
    from agentic_core.ai.native import coverage
    from agentic_core.ingestion import documents as ingest
    coverage.clear_cache()
    monkeypatch.setattr(ingest, "_adapter_path", lambda: tmp_path / "adapter.json")
    monkeypatch.setattr(ingest, "docling_state", lambda: {"installed": True, "lock_status": "pinned", "said": "x"})
    ingest.promote("docling", "a-made-up-account", {"digest": "made-up", "pages_whose_words_differ": []})
    cur = ingest.current_adapter()
    assert cur["adapter"] == "plain" and "coverage gate" in cur["said"] and "engine:ocr_layout" in cur["said"]
    monkeypatch.setattr(coverage, "admit", lambda k, m: {"admitted": True, "why": "made complete"})
    assert ingest.current_adapter()["adapter"] == "docling"


def test_g138_review2_an_unsized_model_is_held_unless_a_small_slots_recorded_build_names_it(monkeypatch):
    """The bar: a model with no complete row is held for every consumer. An unsized model (no parameter count, no file
    size reported) used to be KEPT outright; now it keeps its status only when its build is one a small slot's kept
    records name (the Owner's laptop's 3B: lead_model_8's reviewer run names its build), else it is held."""
    from agentic_core.ai.native import coverage, tiers, model_resource as mr
    cal = json.loads((ROOT / "docs" / "CARE_REVIEW_CALIBRATION_RESULTS.json").read_text(encoding="utf-8"))
    known = next(r["served_identity"]["build_digest"] for r in cal["runs"]
                 if (r.get("served_identity") or {}).get("build_digest"))
    builds = {"made-up-unsized": "e" * 64, "made-up-laptop-small": known}
    _runtime(monkeypatch, {"made-up-unsized": {}, "made-up-laptop-small": {}}, ram=8.0, cuda=False)
    monkeypatch.setattr(mr, "local_model_digest", lambda n: builds.get(n))
    coverage.clear_cache()
    row = next(r for r in coverage.matrix()["rows"] if r["key"] == "lead_model_8" and r["modality"] == "llm")
    assert known in row["recorded_builds"]
    held = coverage.admit_local("made-up-unsized")
    assert held["admitted"] is False and "held" in held["why"] and "floor serves" in held["why"], held
    kept = coverage.admit_local("made-up-laptop-small")
    assert kept["admitted"] is True and kept["kept"] is True and kept["slot"] == "lead_model_8", kept
    #  no build reported at all: held
    monkeypatch.setattr(mr, "local_model_digest", lambda n: None)
    coverage.clear_cache()
    assert coverage.admit_local("made-up-laptop-small")["admitted"] is False
    #  and the router's small tier holds the unsized, unrecognised model too
    monkeypatch.setattr(mr, "local_model_digest", lambda n: builds.get(n))
    coverage.clear_cache()
    r = tiers.route("routing")
    assert r["tier"] == "reflex_routing" and r["resources"] == ["made-up-laptop-small"], r
