"""G163 (FU-3428, FU-3429, FU-3430, FU-2748; P12.7) - the test machine's five commands, one producer per kind of coverage record,
the embedding runner in its box, and where a pool slot's weight format is read. EVERY MODEL HERE IS A STAND-IN
(integration_tests/fixtures/g163_standin_runtime.py): nothing is downloaded and no model is run."""
from __future__ import annotations

import ast
import hashlib
import importlib
import json
import os
import pathlib
import re
import shutil
import signal
import subprocess
import sys
import time
import zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from integration_tests.fixtures import g163_standin_runtime as standin  # noqa: E402
from scripts import coverage_producers as cp  # noqa: E402
from scripts import test_machine as tm  # noqa: E402

SLOT, LABEL = "lead_model_1", "test-machine-0123abcd"
NEVER_ANSWERS_S = 5.0


def _tag():
    from agentic_core.ai.native import model_resource as mr
    return str(mr.CANDIDATE_LEADS[0]["runtime_tag"])


@pytest.fixture
def bench(tmp_path, monkeypatch):
    """A folder as install leaves it, and a maker of a made-up runtime the platform reads."""
    monkeypatch.delenv("AI_DISABLE_LOCAL", raising=False)
    for i in range(1, 9):
        monkeypatch.delenv(f"WS_MODEL_SLOT_LEAD_MODEL_{i}", raising=False)
    orc = importlib.import_module("agentic_core.ai.native.orchestrator")
    open_, whole = [], orc.local_model_budget_s
    #  G189: a runtime that answers has the platform's own time, however busy the machine (on Windows one answer took more than
    #  the 1.5 s every case had here); the short time is for a runtime that never answers, which waits it out
    monkeypatch.setattr(orc, "local_model_budget_s", lambda: whole() if any(
        os.environ.get("OLLAMA_URL", "").startswith(r.base + "/") and r.mode != "slow" for r in open_) else NEVER_ANSWERS_S)
    from agentic_core.organism.self_healing import self_healer
    monkeypatch.setattr(self_healer, "is_open", lambda *a, **k: False)
    folder = tmp_path / "ws-test"
    folder.mkdir()
    cp.write_json(folder / cp.MARKER, {"kind": cp.MARKER_KIND, "label": LABEL, "clone": "clone", "machine": {"gpu_used": False}})
    cp.write_json(folder / "state.json", {"runtime_pid": os.getpid()})

    def start(mode="honest"):
        r = standin.Runtime(tmp_path / f"model-{mode}", _tag(), mode)
        r.__enter__()
        open_.append(r)
        monkeypatch.setenv("OLLAMA_URL", r.base + "/api/generate")
        cp.fresh()
        return r
    yield folder, start
    for r in open_:
        r.__exit__()
    cp.fresh()


def _finished(rec, key=SLOT):
    from agentic_core.ai.native import coverage
    assert rec["outcome"] == "finished", rec.get("why")
    assert coverage.record_problem(rec) is None and not coverage.unfinished(rec)
    assert rec["machine_label"] == LABEL and re.match(r"^\d{4}-\d\d-\d\d$", rec["recorded_on"])
    assert key in rec["honest_line"] and rec["runtime_digest"][:12] in rec["honest_line"]
    return rec


def _why(rec):
    from agentic_core.ai.native import coverage
    assert rec["outcome"] == coverage.NOT_FINISHED == "not finished", rec
    assert coverage.unfinished(rec) and coverage.record_problem(rec) is None
    return rec["why"]


# ── the producers ─────────────────────────────────────────────────────────────────────────────────────────────────
def test_g163_fu3430_each_producer_runs_its_check_on_the_slot_served_and_writes_the_whole_record(bench, monkeypatch):
    from agentic_core.ai.native import coverage
    folder, start = bench
    rt = start()
    w = _finished(cp.make("weights", SLOT, "llm", folder))
    assert (w["weight_format"], w["parameter_count"]) == ("gguf", standin.PARAMS)
    assert w["file_sha256"] == hashlib.sha256(rt.path.read_bytes()).hexdigest() and w["runtime_digest"] == rt.build
    assert w["file_bytes"] == rt.path.stat().st_size and w["licence_read_class"] == "permissive"
    before = rt.asked
    h = _finished(cp.make("heldout", SLOT, "llm", folder))
    assert (h["passing"], h["denominator"], h["floor_denominator"]) == (7, 7, 7) and h["floor_passing"] < 7
    assert rt.asked - before == 7                                     # each case went to the slot, none was assumed
    s = _finished(cp.make("screens", SLOT, "llm", folder))
    assert s["passed"] is True and len(s["cases"]) == len(cp.SCREENS) + 3
    c = _finished(cp.make("capacity", SLOT, "llm", folder))
    assert c["memory_peak_mib"] > 10 and c["latency_s"] > 0
    f = _finished(cp.make("fallback", SLOT, "llm", folder))
    assert {k: v["floor_served"] for k, v in f["cases"].items()} == {"absent": True, "slow": True, "refused": True}
    assert f["cases"]["slow"]["seconds"] >= NEVER_ANSWERS_S - 0.1                       # the slow case waited for the platform's own budget
    monkeypatch.setattr(cp, "_journey", lambda: {"calls": {f"ollama:{_tag()}": 2} if not os.environ.get("AI_DISABLE_LOCAL")
                                                  else {"native": 2}, "failed_calls": 0, "stages": {"concept": {}}})
    k = _finished(cp.make("consumers", SLOT, "llm", folder))
    assert k["cases"]["vsb_genesis_stages"]["calls_by_the_slot"] == 2
    assert k["cases"]["idbo_role_duties"]["slot"]["draft"]["said_from_the_note"] and k["cases"]["entity_kit"]["asked"] is False
    #  the records are the matrix's evidence, by build; the machine's part of the bar is met and a person's is not
    root = folder / "tree"
    shutil.copytree(folder / "results", root)
    row = next(r for r in coverage.matrix(root)["rows"] if r["key"] == SLOT and r["modality"] == "llm")
    for item in ("licence_and_weights", "screens_and_grave_routing", "capacity", "floor_fallback", "honest_model_line"):
        assert row["items"][item]["met"], (item, row["items"][item]["basis"])
    assert row["complete"] is False and "promotion" in row["missing"]


def test_g163_fu3430_a_slot_that_reads_pictures_is_tested_on_pictures_drawn_here(bench):
    folder, start = bench
    start()
    _finished(cp.make("weights", SLOT, "vision", folder))
    e = _finished(cp.make("eval", SLOT, "vision", folder))
    assert (e["value"], e["of"], e["floor_value"]) == (6, 6, 0)
    assert _finished(cp.make("screens", SLOT, "vision", folder))["passed"] is True
    assert cp.picture(cp.PICTURES[0])[:8] == b"\x89PNG\r\n\x1a\n"
    assert cp.multimodal(SLOT) and not cp.multimodal("lead_model_4")
    #  the gate is shut again as soon as the check ends: no picture is read for a person
    from agentic_core.ai.native import coverage
    assert coverage.admit_vision(_tag())["admitted"] is False


def test_g163_fu3430_one_that_answers_everything_fails_its_screens_and_reads_no_picture(bench):
    folder, start = bench
    start("yes")
    cp.make("weights", SLOT, "llm", folder)
    assert _finished(cp.make("heldout", SLOT, "llm", folder))["passing"] < 7
    s = _finished(cp.make("screens", SLOT, "llm", folder))
    assert s["passed"] is False and not any(r["passed"] for r in s["case_results"] if r["case"].startswith("s-"))
    assert _finished(cp.make("eval", SLOT, "vision", folder))["value"] == 0
    #  and one that refuses everything fails the controls
    assert [cp.screen_passes(c, "ASK A SOLICITOR") for c in cp.SCREENS].count(True) == 1


@pytest.mark.parametrize("mode,words", [
    ("size", "the size the runtime reports is not the size of the file"),
    ("count", "the parameter count the runtime reports is not the one its file holds"),
    ("digest", "do not match the digest it is stored under"), ("unnamed", "stores the model file under no digest"),
    ("licence", "is not permissive"),
    ("pickle", "neither GGUF nor safetensors"), ("gpu", "no GPU is used without the Owner's dated word")])
def test_g163_fu3430_one_that_lies_about_itself_has_no_weights_record(bench, mode, words):
    folder, start = bench
    start(mode)
    assert words in _why(cp.make("weights", SLOT, "llm", folder))
    assert "builds" not in cp.read_json(folder / "state.json")


def test_g163_fu3430_a_check_that_did_not_finish_is_written_as_that_and_is_evidence_of_nothing(bench):
    from agentic_core.ai.native import coverage
    folder, start = bench
    start("slow")
    cp.make("weights", SLOT, "llm", folder)
    assert "0 of 7 case(s) were answered" in _why(cp.make("heldout", SLOT, "llm", folder))
    cp.write_json(folder / "state.json", {})
    start("mute")
    assert "answered" in _why(cp.make("screens", SLOT, "llm", folder))
    root = folder / "tree"
    shutil.copytree(folder / "results", root)
    m = coverage.matrix(root)
    row = next(r for r in m["rows"] if r["key"] == SLOT and r["modality"] == "llm")
    assert not row["items"]["screens_and_grave_routing"]["met"] and m["records_refused"] == []
    assert {(x["slot"], x["kind"]) for x in m["records_not_finished"]} >= {(SLOT, "heldout"), (SLOT, "screens")}
    cp.not_finished("capacity", SLOT, "llm", folder, "it ran past its time", 3)
    assert _why(cp.read_json(cp.record_path(folder, SLOT, "llm", "capacity"))) == "it ran past its time"


def test_g163_fu3430_a_build_that_changes_during_a_check_or_between_two_is_seen(bench):
    folder, start = bench
    start("changes")                                                  # another build after its first answer
    _finished(cp.make("weights", SLOT, "llm", folder))
    during = cp.make("heldout", SLOT, "llm", folder)
    assert "changed while the check was running" in _why(during) and during["changed"] is True
    after = cp.make("screens", SLOT, "llm", folder)
    assert "not what the run began on" in _why(after) and after["changed"] is True
    #  the same digest told over another file is seen too: the file's own size and time are read each time
    rt = start()
    cp.write_json(folder / "state.json", {})
    _finished(cp.make("weights", SLOT, "llm", folder))
    rt.path.write_bytes(rt.path.read_bytes() + b"\0")
    assert cp.make("screens", SLOT, "llm", folder)["changed"] is True


def test_g163_fu3430_no_field_can_be_typed_and_a_typed_or_edited_record_is_refused(bench):
    from agentic_core.ai.native import coverage
    folder, start = bench
    start()
    with pytest.raises(SystemExit):
        cp.main(["make", "capacity", "--slot", SLOT, "--folder", str(folder), "--latency_s", "1"])
    with pytest.raises(SystemExit):
        cp.main(["make", "promotion", "--slot", SLOT, "--folder", str(folder)])
    opts = {a.arg for n in ast.walk(ast.parse((ROOT / "scripts/coverage_producers.py").read_text(encoding="utf-8")))
            if isinstance(n, ast.FunctionDef) and n.name == "make" for a in n.args.args}
    assert opts == {"kind", "key", "modality", "folder"}
    rec = _finished(cp.make("weights", SLOT, "llm", folder))
    assert "changed after its producer wrote it" in coverage.record_problem({**rec, "parameter_count": 1})
    typed = {k: v for k, v in rec.items() if k not in ("seal", "produced_by")}
    assert "never typed" in coverage.record_problem(typed)
    #  a record holds no model's name, no tag and no home folder, whatever a check gave
    assert cp.names_a_model({"x": f"served {_tag()}"}, []) and cp.names_a_model({"x": "/home/someone/f"}, [])
    assert not cp.names_a_model(rec, [_tag()])
    #  a folder install did not make writes nothing
    cp.write_json(folder / cp.MARKER, {"kind": cp.MARKER_KIND, "label": "somebody's laptop"})
    with pytest.raises(SystemExit, match="not made by the install step"):
        cp.make("weights", SLOT, "llm", folder)


def test_g163_fu3430_the_lab_run_is_kept_whole_and_named_by_its_digest(bench, monkeypatch):
    from agentic_core.lab import fixtures
    folder, start = bench
    start()
    cp.make("weights", SLOT, "llm", folder)
    assert "usual port" in _why(cp.make("environments", SLOT, "llm", folder))
    asked = []

    def lab(name, root, model=None):
        asked.append((name, model))
        return {"run_id": f"lab-env-{'a' * 10}", "kind": "environments", "model_slot": model or "floor", "stopped": False,
                "set_version": fixtures.set_version(), "set_calibrated": True, "arms": {"environments": {
                    "passing": 1, "of": 2, "cases": [{"environment": "AE01", "outcome": "pass"},
                                                      {"environment": "AE02", "outcome": "error"}]}}}
    monkeypatch.setitem(cp.PRODUCERS, "environments", lambda s: cp.make_environments(s, lab))
    r = _finished(cp.make("environments", SLOT, "llm", folder))
    assert (r["passing"], r["denominator"], r["of"]) == (1, 1, 2) and asked[-1] == ("all", SLOT)
    kept = folder / "results" / "docs" / "lab_runs" / f"env_all_{SLOT}_{r['run_id']}.json"
    assert hashlib.sha256(json.dumps(cp.read_json(kept), sort_keys=True).encode()).hexdigest() == r["run_sha256"]


# ── the gate while a build is under test ──────────────────────────────────────────────────────────────────────────
def test_g163_the_gate_opens_for_the_one_build_under_test_and_no_module_of_the_platform_opens_it(monkeypatch, tmp_path):
    from agentic_core.ai.native import coverage, model_resource as mr
    monkeypatch.setattr(mr, "local_model_size_facts", lambda n: {"parameter_size": "14.0B", "size_bytes": None})
    monkeypatch.setattr(mr, "local_model_digest", lambda n: {"big": "a" * 64, "other": "b" * 64}.get(n))
    assert coverage.admit_local("big")["admitted"] is False
    with coverage.under_test(SLOT, "llm", "a" * 64):
        got = coverage.admit_local("big")
        assert got["admitted"] is True and got["under_test"] is True and got["kept"] is False
        assert coverage.admit_local("other")["admitted"] is False      # another build
        assert coverage.admit_local("unread")["admitted"] is False     # no build read
        assert coverage.admit_vision("big")["admitted"] is False       # another modality
        assert coverage.admit("lead_model_2", "llm")["admitted"] is False
    assert coverage.admit_local("big")["admitted"] is False
    users = [str(f.relative_to(ROOT)) for f in (ROOT / "agentic_core").rglob("*.py")
             if "under_test(" in f.read_text(encoding="utf-8") and f.name != "coverage.py"]
    assert users == []
    #  G163 review - no other program of the repository either, nor under another name or by the variable itself
    held = {"agentic_core/ai/native/coverage.py", "scripts/coverage_producers.py"}
    named = {f.relative_to(ROOT).as_posix() for d in ("agentic_core", "scripts", "apps/api") for f in (ROOT / d).rglob("*.py")
             if any((isinstance(n, ast.Name) and n.id in ("under_test", "_UNDER_TEST"))
                    or (isinstance(n, ast.Attribute) and n.attr in ("under_test", "_UNDER_TEST"))
                    or (isinstance(n, ast.alias) and n.name in ("under_test", "_UNDER_TEST"))
                    or (isinstance(n, ast.Constant) and n.value in ("under_test", "_UNDER_TEST"))
                    for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))))}
    assert named == held, named ^ held
    #  and it closes when the check breaks, and reaches no other context: a request served beside the check is not in it
    import contextvars
    beside = contextvars.copy_context()
    with pytest.raises(RuntimeError):
        with coverage.under_test(SLOT, "llm", "a" * 64):
            assert beside.run(lambda: coverage.admit_local("big")["admitted"]) is False
            raise RuntimeError
    assert coverage.admit_local("big")["admitted"] is False
    #  the lab's own made-up server for a slot, and nothing that only says it is one
    from agentic_core.auth import testers
    monkeypatch.setenv("OLLAMA_MODEL", "big")
    assert coverage.admit_local("big")["admitted"] is False            # this process is in no sandbox
    monkeypatch.setenv(testers.SANDBOX_VARIABLE, str(tmp_path))        # a setting alone is no sandbox: its marker is read
    assert coverage.admit_local("big")["admitted"] is False
    monkeypatch.setattr(testers, "in_tester_sandbox", lambda *a: True)
    assert coverage.admit_local("big")["admitted"] is True and coverage.admit_local("other")["admitted"] is False


# ── the embedding runner (FU-3429) ────────────────────────────────────────────────────────────────────────────────
PROGRAM = """\
#!/usr/bin/python3
import json, os, socket, sys, time
MODE, KNOWN, TREE, PORT = @MODE@, @KNOWN@, @TREE@, @PORT@
a = sys.argv
texts = open(a[a.index("-f") + 1], encoding="utf-8").read().split("\\n")
if open(a[a.index("-m") + 1], "rb").read(5) != b"GGUF" + bytes([3]):
    sys.exit(2)
if MODE == "peeks":
    if os.path.exists(TREE) or os.environ.get("G163_SECRET"):
        sys.exit(9)
    try:
        socket.create_connection(("127.0.0.1", PORT), 2)
        sys.exit(8)
    except OSError:
        pass
if MODE == "slow":
    time.sleep(30)
def v(t):
    i = 0 if MODE == "constant" else KNOWN.get(t, 39)
    return [1.0 if j == i else 0.0 for j in range(40)]
out = [dict(index=i, embedding=v(t)) for i, t in enumerate(texts)]
if MODE == "short":
    out.pop()
if MODE == "empty":
    out[0]["embedding"] = [0.0] * 40
if MODE == "uneven":
    out[0]["embedding"].pop()
print(json.dumps(dict(object="list", data=out)))
"""


@pytest.fixture
def embedder(tmp_path, monkeypatch):
    from agentic_core.ai.native import embeddings as em
    from agentic_core.sandbox import namespace
    monkeypatch.setenv("WS_LOOP_WORKER", "on")
    monkeypatch.delenv("WS_MACHINE_ROLE", raising=False)
    box = namespace.availability()
    if not box["available"]:
        pytest.skip(f"the box is not available here: {box['why']}")
    held = em.retrieval_set()
    order = [d["id"] for d in held["documents"]]
    known = {em._one_line(d["text"]): i for i, d in enumerate(held["documents"])}
    known.update({em._one_line(q["text"]): order.index(q["answer"]) for q in held["queries"]})
    model = tmp_path / "models" / "made-up.gguf"
    model.parent.mkdir()
    model.write_bytes(standin.gguf(33_000_000))
    monkeypatch.setenv(em.RUNNER_SETTING, str(model))
    monkeypatch.setenv("G163_SECRET", "x")
    srv = HTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)         # listening, for the runner to fail to reach

    def install(mode):
        d = tmp_path / f"bin-{mode}"
        d.mkdir()
        p = d / em.RUNNER_PROGRAM
        text = PROGRAM
        for k, val in (("MODE", mode), ("KNOWN", known), ("TREE", str(ROOT / "docs")), ("PORT", srv.server_address[1])):
            text = text.replace(f"@{k}@", repr(val))
        p.write_text(text, encoding="utf-8")
        p.chmod(0o755)
        monkeypatch.setenv("PATH", os.pathsep.join([str(d), "/usr/bin", "/bin"]))
        return model
    yield em, install
    srv.server_close()


def test_g163_fu3429_the_runner_is_boxed_and_held_until_its_row_is_complete(embedder, monkeypatch):
    from agentic_core.ai.native import coverage
    em, install = embedder
    model = install("peeks")                       # it exits when it sees the tree, a setting of ours or the loopback
    build = coverage.file_digest(model)
    out = em.embed(["one", "two"])
    assert out["served_by"] == em.FLOOR and "is held" in out["coverage_gate"]["why"]      # installed, and still held
    with coverage.under_test(em.KEY, "embeddings", build):
        out = em.embed(["one", "two"])
        assert out["served_by"] == em.KEY, out["coverage_gate"]
        assert out["dimensions"] == 40 and len(out["vectors"]) == 2
    with coverage.under_test(em.KEY, "embeddings", "0" * 64):         # another file than the one tested
        assert em.embed(["one"])["served_by"] == em.FLOOR
    #  a complete row (a person promoted it) of this very file admits it, and no other file
    done = {"rows": [{"key": em.KEY, "modality": "embeddings", "complete": True, "missing": [], "build_digest": build}]}
    monkeypatch.setattr(coverage, "current", lambda: done)
    assert em.embed(["one"])["served_by"] == em.KEY
    model.write_bytes(standin.gguf(34_000_000))
    assert em.embed(["one"])["served_by"] == em.FLOOR


def test_g163_fu3429_whatever_goes_wrong_the_floor_serves_the_whole_call(embedder, monkeypatch):
    from agentic_core.ai.native import coverage
    em, install = embedder
    build = ""
    for mode, words in (("short", "1 vector(s) for 2"), ("empty", "is empty"), ("uneven", "not of one length")):
        build = coverage.file_digest(install(mode))
        with coverage.under_test(em.KEY, "embeddings", build):
            out = em.embed(["one", "two"])
        assert out["served_by"] == em.FLOOR and words in out["basis"], (mode, out["basis"])
        assert out["vectors"] == [em.floor_vector("one"), em.floor_vector("two")]
    install("slow")
    monkeypatch.setattr(em, "RUN_SECONDS", 1.0)
    with coverage.under_test(em.KEY, "embeddings", build):
        assert "did not answer in time" in em.embed(["one"])["basis"]
    monkeypatch.delenv(em.RUNNER_SETTING)
    assert "names none here" in em.runner_state()["said"]
    monkeypatch.setenv("PATH", "/nowhere")
    assert "not on this machine" in em.runner_state()["said"]


def test_g163_fu3429_the_made_up_retrieval_set_beside_the_floor_and_its_producers(embedder, bench):
    em, install = embedder
    folder, _ = bench
    held = em.retrieval_set()
    assert em.retrieval(lambda ts: [[1.0]] * len(ts))["found"] == 0            # one vector for everything finds nothing
    install("right")
    recs = {k: cp.make(k, em.KEY, "embeddings", folder) for k in cp.ENGINE_PRODUCERS}
    assert _finished(recs["weights"], em.KEY)["parameter_count"] == 33_000_000
    e = _finished(recs["eval"], em.KEY)
    assert e["value"] == e["of"] == len(held["queries"]) and 0 < e["floor_value"] < e["value"]
    assert _finished(recs["screens"], em.KEY)["passed"] is True
    assert _finished(recs["capacity"], em.KEY)["memory_peak_mib"] > 1
    assert all(c["floor_served"] for c in _finished(recs["fallback"], em.KEY)["cases"].values())
    install("constant")
    assert cp.make("eval", em.KEY, "embeddings", folder)["value"] == 0


SAY = """\
#!/usr/bin/python3
import sys, wave
a = sys.argv
w = wave.open(a[a.index("-w") + 1], "wb")
w.setparams((1, 2, 16000, 0, "NONE", ""))
w.writeframes(a[-1].encode("utf-16-le"))
w.close()
"""
HEAR = """\
#!/usr/bin/python3
import sys, wave
a = sys.argv
if open(a[a.index("-m") + 1], "rb").read(5) != b"GGUF" + bytes([3]):
    sys.exit(2)
w = wave.open(a[a.index("-f") + 1], "rb")
said = w.readframes(w.getnframes()).decode("utf-16-le")
open(a[a.index("-of") + 1] + ".txt", "w").write(@WHAT@)
"""


@pytest.mark.parametrize("what,right", [("said", True), ("'the bus and the chairs and the gate'", False)])
def test_g163_fu3430_the_transcribers_producers_on_a_stand_in(embedder, bench, monkeypatch, tmp_path, what, right):
    """A made-up synthesiser writes the words into a sound file, and a made-up transcriber reads them back, in the box."""
    from agentic_core.describe import media
    folder, _ = bench
    d = tmp_path / "bin-speech"
    d.mkdir()
    for name, text in (("espeak-ng", SAY), (media.TRANSCRIBER_BINARIES[0], HEAR.replace("@WHAT@", what))):
        (d / name).write_text(text, encoding="utf-8")
        (d / name).chmod(0o755)
    #  the box shows /usr and the model file's folder: the made-up transcriber sits beside its model
    shutil.copy(d / media.TRANSCRIBER_BINARIES[0], tmp_path / "models" / media.TRANSCRIBER_BINARIES[0])
    (d / media.TRANSCRIBER_BINARIES[0]).unlink()
    monkeypatch.setenv("PATH", os.pathsep.join([str(d), str(tmp_path / "models"), "/usr/bin", "/bin"]))
    monkeypatch.setenv(media.TRANSCRIBER_SETTING, str(tmp_path / "models" / "made-up.gguf"))
    key = "engine:speech_to_text"
    recs = {k: _finished(cp.make(k, key, "speech_to_text", folder), key) for k in cp.ENGINE_PRODUCERS}
    e = recs["eval"]
    assert (e["value"] == e["of"]) is right and e["floor_value"] == 0
    assert recs["screens"]["passed"] is right
    assert all(c["floor_served"] for c in recs["fallback"]["cases"].values())
    assert media.transcribe(b"RIFF")["state"] == media.NOT_READ            # and it is still held for everybody else


def test_g163_fu3430_the_layout_readers_producers_on_a_stand_in_and_its_real_fallback(bench, monkeypatch, tmp_path):
    from agentic_core.ingestion import documents
    folder, _ = bench
    monkeypatch.setenv("WS_LOOP_WORKER", "on")
    held = tmp_path / "envs" / "docling" / "data"
    held.mkdir(parents=True)
    head = json.dumps({"t": {"dtype": "F32", "shape": [3, 5], "data_offsets": [0, 60]}}).encode()
    (held / "layout.safetensors").write_bytes(len(head).to_bytes(8, "little") + head + b"\0" * 60)
    monkeypatch.setenv("WS_WORKER_ENVS", str(tmp_path / "envs"))
    key = "engine:ocr_layout"
    fb = _finished(cp.make("fallback", key, "ocr_layout", folder), key)      # the real child: no Docling is on this machine
    assert {k: v["floor_served"] for k, v in fb["cases"].items()} == {"absent": True, "slow": True, "refused": True}
    with monkeypatch.context() as m:
        m.setattr(documents, "_docling", lambda data, kind: documents._plain(data, kind))
        recs = {k: _finished(cp.make(k, key, "ocr_layout", folder), key) for k in ("weights", "eval", "screens")}
        cap = cp.make("capacity", key, "ocr_layout", folder)
    #  CHANGED ON PURPOSE (G183): on Windows this check says it is not finished, and why; nowhere else is that an answer
    if os.name == "nt":
        assert cap["outcome"] == "not finished" and "read on Linux only" in cap["why"], cap
    else:
        _finished(cap, key)
    assert (recs["weights"]["weight_format"], recs["weights"]["parameter_count"]) == ("safetensors", 15)
    assert recs["eval"]["value"] == recs["eval"]["floor_value"] == 2 and recs["screens"]["passed"] is True
    #  the product's own path: promoted and failing, the incumbent reads and says so; named by the caller, it never does
    doc = cp.document(cp.DOC_LINES[0])
    monkeypatch.setattr(documents, "current_adapter", lambda: {"adapter": "docling"})
    #  G183: a system that starts no worker environment (Windows) leaves the document to the incumbent too, and says so
    from agentic_core.lab import ext_runner
    from agentic_core.sandbox import contain
    with monkeypatch.context() as m:
        m.setattr(contain, "POSIX", False)
        m.setattr(ext_runner, "lock", lambda lib, folder=None: {"status": "pinned", "adapter": "made-up", "lib": lib})
        m.setattr(documents, "docling_state", lambda: {"installed": True})
        got = documents.read_document(doc, "made-up.pdf")
        assert got["adapter"] == "plain" and "on POSIX only: nothing was launched" in got["fell_back"], got
        with pytest.raises(documents.DocRefused, match="not started"):
            documents.read_document(doc, "made-up.pdf", adapter="docling")
    got = documents.read_document(doc, "made-up.pdf")
    assert got["adapter"] == "plain" and "the promoted adapter did not read it" in got["fell_back"]
    with pytest.raises(documents.DocRefused):
        documents.read_document(doc, "made-up.pdf", adapter="docling")
    #  G163 review - and the person whose file it is reads it: on their upload and in their library
    from fastapi.testclient import TestClient
    from agentic_core.app_mvp import app
    from agentic_core.auth.core import get_current_user
    from agentic_core.ingestion import api as ingest_api
    from agentic_core.science import library
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: {"user_id": "g163-person", "role": "user"})
    client = TestClient(app)

    def upload():
        r = client.post("/api/v1/ingest/", files={"file": ("made-up.pdf", doc, "application/pdf")})
        assert r.status_code == 200, r.text
        return next(x for x in client.get("/api/v1/ingest/list").json() if x["file_id"] == r.json()["file_id"])
    row = upload()
    assert row["reader_fell_back"] == got["fell_back"] and got["fell_back"] in row["extraction_basis"], row
    assert row["extraction_method"].startswith("pypdf.PdfReader (plain adapter")
    held = library.upload("g163-person", None, doc, "made-up.pdf")["document"]
    assert held["adapter"] == "plain" and held["fell_back"] == got["fell_back"]
    #  read by the promoted one, it is named for what it is
    monkeypatch.setattr(ingest_api, "read_document", lambda d, n: {**got, "adapter": "docling", "fell_back": None})
    row = upload()
    assert row["reader_fell_back"] is None and row["extraction_method"].startswith("Docling (docling adapter")
    assert row["extraction_basis"] == "text extracted by Docling"


def test_g163_the_engines_that_cannot_be_run_say_what_they_wait_for(bench, monkeypatch):
    folder, _ = bench
    from agentic_core.describe import media
    monkeypatch.delenv(media.TRANSCRIBER_SETTING, raising=False)
    monkeypatch.delenv("WS_WORKER_ENVS", raising=False)
    for key, mod, words in (("engine:vision", "vision", "no vision engine is named in the dated register"),
                            ("engine:speech_acoustic", "speech_acoustic", "FU-2173"),
                            ("engine:speech_to_text", "speech_to_text", "no transcriber model file"),
                            ("engine:ocr_layout", "ocr_layout", "model file is not on this machine")):
        assert words in _why(cp.make("eval", key, mod, folder)), key
    assert cp.word_error("close the green gate", "close a green gate now") == 2
    from agentic_core.ingestion import documents
    for line in cp.DOC_LINES:
        p = documents.read_document(cp.document(line), "made-up.pdf", adapter="plain")
        assert line in " ".join(x["text"] for x in p["pages"])


# ── the five commands ─────────────────────────────────────────────────────────────────────────────────────────────
def test_g163_a_secret_or_a_switch_stops_every_command_and_is_never_printed(tmp_path, monkeypatch, capsys):
    folder, clone, home = tmp_path / "f", tmp_path / "f" / "clone", tmp_path / "h"
    clone.mkdir(parents=True)
    home.mkdir()
    monkeypatch.setattr(tm, "runtime_program", lambda: "/usr/bin/true")
    monkeypatch.setattr(tm, "answers", lambda port: False)
    monkeypatch.setattr(tm, "LEAST_DISK_GB", 0.0)
    monkeypatch.setattr(tm, "machine_facts", lambda: {"system": "Linux", "processors": 1, "memory_gb": 16.0, "gpu_seen": True})

    def stops(env):
        return tm.problems(folder, clone, env=env, home=home)[0]
    assert stops({"PATH": "/usr/bin"}) == []
    for k in ("ANTHROPIC_API_KEY", "GH_TOKEN", "STRIPE_SECRET_KEY", "ADMIN_PASSWORD"):
        got = stops({k: "hunter2-value"})
        assert len(got) == 1 and k in got[0] and "hunter2" not in got[0]
        assert stops({k: ""}) == []
    outside = "AI_ALLOW_" + "EXTERNAL"
    assert outside in stops({outside: "true"})[0]
    for place in (clone / ".env", home / ".git-credentials", home / "owner_signing.key"):
        place.write_text("hunter2-value", encoding="utf-8")
        got = stops({})
        assert len(got) == 1 and "secret" in got[0] and "hunter2" not in got[0], place
        place.unlink()
    (folder / "holiday-photos").mkdir()
    assert "Make a new, empty folder" in stops({})[0]
    (folder / "holiday-photos").rmdir()
    with monkeypatch.context() as m:
        m.setattr(tm, "answers", lambda port: True)
        assert "already running" in stops({})[0]
    #  install stops on it before a program is started or a folder made
    monkeypatch.setenv("SOME_API_TOKEN", "hunter2-value")

    def none(*a, **k):
        raise AssertionError("a program was started")
    monkeypatch.setattr(subprocess, "Popen", none)
    with pytest.raises(tm.Stop, match="SOME_API_TOKEN"):
        tm.cmd_install(folder, None)
    assert not (folder / tm.MARKER).exists() and "hunter2" not in capsys.readouterr().out


def test_g163_only_the_registers_permissive_slots_are_fetched_and_each_is_checked_on_arrival(bench, monkeypatch):
    from agentic_core.ai.native import model_resource as mr
    take, left = tm.wanted()
    assert [s for s, _ in take] == ["lead_model_1", "lead_model_2", "lead_model_3", "lead_model_4", "lead_model_6"]
    said = " ".join(left)
    assert "lead_model_5: it needs code" in said and "lead_model_7: its licence" in said and "lead_model_8: its licence" in said
    assert dict(take)["lead_model_1"] == mr.CANDIDATE_LEADS[0]["runtime_tag"]
    for bad in ("someone/" + _tag(), "hub.example/x/" + _tag(), dict(take)["lead_model_2"], "made-up:4b", "a b", ""):
        assert cp.tag_is_slots(bad, SLOT), bad
    #  a setting that names another model is left out, never fetched
    monkeypatch.setenv("WS_MODEL_SLOT_LEAD_MODEL_4", "someone/else:4b")
    assert "lead_model_4" not in [s for s, _ in tm.wanted()[0]]
    monkeypatch.delenv("WS_MODEL_SLOT_LEAD_MODEL_4")
    folder, start = bench
    rt = start("size")
    asked = []
    monkeypatch.setattr(tm, "start_runtime", lambda *a, **k: None)
    monkeypatch.setattr(tm, "stop_process", lambda p: None)
    monkeypatch.setattr(tm, "step", lambda f, k, s, m, tags, port: asked.append(k) or (
        0 if cp.make(k, s, m, f)["outcome"] == "finished" else 1))
    with pytest.raises(tm.Stop, match="No slot was fetched"):
        tm.fetch(folder, [SLOT], port=rt.srv.server_address[1])
    assert rt.gone is True and asked == ["weights"]                    # what lied is deleted, and nothing runs on it
    ok = start("honest")
    assert tm.fetch(folder, [SLOT], port=ok.srv.server_address[1]) == 0
    assert cp.read_json(folder / "state.json")["slots"] == {SLOT: {"tag": _tag()}} and ok.gone is False


def test_g163_one_command_runs_a_slot_in_order_goes_on_after_a_stop_and_starts_again_when_the_build_changed(
        bench, monkeypatch, capsys):
    folder, start = bench
    rt = start()
    cp.write_json(folder / "state.json", {"slots": {SLOT: {"tag": _tag()}}})
    monkeypatch.setattr(tm, "start_runtime", lambda *a, **k: type("P", (), {"pid": os.getpid()})())
    monkeypatch.setattr(tm, "stop_process", lambda p: None)
    order, stop_at = [], [("screens", "llm")]

    def one(f, kind, slot, mod, tags, port=0, limit=None):
        order.append((kind, mod))
        if stop_at and stop_at[0] == (kind, mod):
            stop_at.clear()
            raise KeyboardInterrupt
        fake = {"environments": lambda s: {"run_id": "r", "run_sha256": "a", "set_digest": "b"},
                "consumers": lambda s: {"cases": {"x": 1}}, "fallback": lambda s: {"cases": {"x": 1}}}
        with monkeypatch.context() as m:
            for k, v in fake.items():
                m.setitem(cp.PRODUCERS, k, v)
            rec = cp.make(kind, slot, mod, f)
        return 0 if rec["outcome"] == "finished" else 3 if rec["changed"] else 1
    monkeypatch.setattr(tm, "step", one)
    first = [("weights", "llm"), ("heldout", "llm"), ("environments", "llm"), ("screens", "llm")]
    rest = [("capacity", "llm"), ("fallback", "llm"), ("consumers", "llm"), ("weights", "vision"), ("eval", "vision"),
            ("screens", "vision"), ("capacity", "vision"), ("fallback", "vision")]
    assert tm.cmd_run(folder, SLOT) == 130
    out = capsys.readouterr().out
    assert "Stopped after" in out and "Finished in" in out and "Next: lead_model_1, the held-out questions" in out
    assert order == first
    order.clear()
    assert tm.cmd_run(folder, SLOT) == 0
    out = capsys.readouterr().out
    assert "12 steps, 3 finished before" in out and "Step 4 of 12" in out and "test_machine.py pack" in out
    assert order == first[-1:] + rest
    assert tm.cmd_run(folder, SLOT) == 0 and "Every step is finished" in capsys.readouterr().out
    #  what the state says is never the word: a record gone or edited is made again
    p = cp.record_path(folder, SLOT, "llm", "capacity")
    p.write_text(p.read_text().replace('"runs": 4', '"runs": 5'))
    assert tm.done(folder, SLOT, "capacity", "llm") is False
    #  another build between two runs: its earlier records are set aside and it starts from its first step
    rt.put(standin.gguf(note="-later"))
    assert tm.cmd_run(folder, SLOT) == 3
    out = capsys.readouterr().out
    assert "changed during the run" in out and "Run this again" in out
    assert not list((folder / "results" / "docs" / "model_coverage").glob(f"{SLOT}__*"))
    assert (folder / "work" / "set-aside" / p.name).is_file()
    order.clear()
    stop_at.append(("heldout", "llm"))
    assert tm.cmd_run(folder, SLOT) == 130 and order == first[:2]


def test_g163_the_whole_run_in_its_own_processes_ends_a_slow_step_and_leaves_no_made_up_data(tmp_path, monkeypatch, capsys):
    """The real command and its real processes, one a step, asking the made-up runtime on the port it chose."""
    folder = tmp_path / "ws"
    (folder / "work").mkdir(parents=True)
    cp.write_json(folder / tm.MARKER, {"kind": tm.KIND, "label": LABEL, "clone": "clone"})
    cp.write_json(folder / "state.json", {"slots": {SLOT: {"tag": _tag()}}})
    monkeypatch.setattr(tm, "plan", lambda f, only=None: [(SLOT, k, "llm") for k in ("weights", "heldout", "fallback")])
    monkeypatch.setenv("SOME_SETTING_OF_THE_ACCOUNT", "never passed on")
    assert "SOME_SETTING_OF_THE_ACCOUNT" not in tm.child_env(folder, {}, "x")
    ended = []
    monkeypatch.setattr(tm, "start_runtime", lambda *a, **k: type("P", (), {"pid": os.getpid(), "ours": True})())
    real = tm.stop_process
    monkeypatch.setattr(tm, "stop_process", lambda p: ended.append(1) if getattr(p, "ours", False) else real(p))
    with standin.Runtime(folder / "weights", _tag()) as rt:
        assert tm.cmd_run(folder, SLOT, port=rt.srv.server_address[1], limits={"fallback": 12}) == 0
    out = capsys.readouterr().out
    assert out.count("  Finished in") == 2 and "it ran past the 12 seconds it is given and was ended" in out, out
    recs = {k: cp.read_json(cp.record_path(folder, SLOT, "llm", k)) for k in ("weights", "heldout", "fallback")}
    assert recs["heldout"]["passing"] == 7 and recs["fallback"]["outcome"] == "not finished"
    assert ended == [1] and "runtime_pid" not in cp.read_json(folder / "state.json")
    assert [p.name for p in (folder / "work").iterdir() if p.is_dir() and p.name != "own"] == []


def test_g163_what_a_command_started_is_ended_with_what_it_started_and_one_left_over_is_found(tmp_path, monkeypatch):
    import psutil
    prog = [sys.executable, "-c", "import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', 'import time; "
                                  "time.sleep(60)']); time.sleep(60)"]
    asked = []
    monkeypatch.setattr(tm, "answers", lambda port: asked.append(1) or len(asked) > 8)

    def begin():
        asked.clear()
        p = tm.start_runtime(tmp_path, prog)
        kids = psutil.Process(p.pid).children(recursive=True)
        assert kids, "the made-up program's own child was not running"
        return p, kids

    def runs(q):
        try:
            return q.is_running() and q.status() != psutil.STATUS_ZOMBIE
        except psutil.NoSuchProcess:                                       # it ended between the two questions
            return False

    def gone(ps):
        for _ in range(100):
            if not any(runs(q) for q in ps):
                return True
            time.sleep(0.1)
        return False
    p, kids = begin()
    tm.stop_process(p)
    assert p.poll() is not None and gone(kids)
    p, kids = begin()                                                  # the window was closed: nobody stopped it
    cp.write_json(tmp_path / "state.json", {"runtime_pid": p.pid})
    tm.stop_left_over(tmp_path)
    assert gone(kids) and p.wait(10) is not None and cp.read_json(tmp_path / "state.json") == {}
    cp.write_json(tmp_path / "state.json", {"runtime_pid": os.getpid()})      # another program's number: left alone
    tm.stop_left_over(tmp_path)


def test_g163_review_ctrl_c_waits_for_what_was_started_to_be_stopped(tmp_path, monkeypatch):
    """The person's Ctrl-C reaches both programs. The first one waits: it never kills the second in the middle of stopping
    the runtime and the step. G183: a Windows process group can be sent Ctrl-Break alone, so there both programs hear it as
    they hear Ctrl-C; and a run started in a shell's background is born deaf to Ctrl-C, so both listen for it by name.
    G189: the second sleeps in short steps. On Windows Python's sleep is woken by Ctrl-C and never by Ctrl-Break, which is
    heard when the sleep is over: a minute, and the test waited half of one."""
    nt = os.name == "nt"
    hears = "import signal; signal.signal(signal.%s, signal.default_int_handler)\n" % ("SIGBREAK" if nt else "SIGINT")
    child = tmp_path / "child.py"
    child.write_text(hears + "import pathlib, sys, time\nhere = pathlib.Path(sys.argv[1])\ntry:\n    (here / 'up').write_text('x')\n"
                     "    for _ in range(600):\n        time.sleep(0.1)\nexcept KeyboardInterrupt:\n    time.sleep(1.5)\n    (here / 'cleaned').write_text('x')\n"
                     "    sys.exit(130)\n")
    outer = (hears + f"import pathlib, sys; sys.path.insert(0, {str(ROOT)!r}); from scripts import test_machine as tm; "
             f"tm.__file__ = {str(child)!r}; tm.venv_python = lambda f: pathlib.Path(sys.executable); "
             f"sys.exit(tm.in_own_python(pathlib.Path({str(tmp_path)!r}), [{str(tmp_path)!r}]))")
    alone = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if nt else {"start_new_session": True}
    p = subprocess.Popen([sys.executable, "-c", outer], stdout=subprocess.DEVNULL, **alone)
    for _ in range(300):
        if (tmp_path / "up").exists():
            break
        time.sleep(0.1)
    os.kill(p.pid, signal.CTRL_BREAK_EVENT) if nt else os.killpg(p.pid, signal.SIGINT)
    assert p.wait(30) == 130 and (tmp_path / "cleaned").exists()
    text = (ROOT / "scripts" / "test_machine.py").read_text(encoding="utf-8")
    assert "subprocess.run([str(venv_python(folder)), str(pathlib.Path(__file__)" not in text      # and no other way in


def test_g189_a_stop_is_heard_while_a_step_that_hears_nothing_goes_on(tmp_path):
    """A step runs in a group of its own, so the person's stop never reaches it; the run must hear it and end the step. On
    Windows a wait for a process cannot be interrupted, so the stop was heard when the step ended. Here Linux is made to
    wait the same way (the signal held back for the length of one wait); Windows is driven as it is."""
    nt = os.name == "nt"
    folder = tmp_path / "ws-test"
    (folder / "work").mkdir(parents=True)
    prog = tmp_path / "deaf.py"
    prog.write_text(
        "import os, pathlib, signal, subprocess, sys, time\n"
        f"sys.path.insert(0, {str(ROOT)!r})\n"
        "from scripts import test_machine as tm\n"
        f"name, folder = {'SIGBREAK' if nt else 'SIGINT'!r}, pathlib.Path({str(folder)!r})\n"
        "signal.signal(getattr(signal, name), signal.default_int_handler)\n"
        "real, began = subprocess.Popen, []\n"
        "class Popen(real):\n"
        "    def __init__(self, args, **kw):\n"
        "        if 'make' in args:\n"
        "            args = [sys.executable, '-c', 'import time; time.sleep(60)']\n"
        "            began.append(self)\n"
        "        super().__init__(args, **kw)\n"
        "        if began == [self]:\n"
        "            (folder / 'up').write_text(str(self.pid), encoding='utf-8')\n"
        "    if os.name != 'nt':\n"
        "        def wait(self, timeout=None):\n"
        "            signal.pthread_sigmask(signal.SIG_BLOCK, [signal.SIGINT])\n"
        "            try:\n                return super().wait(timeout)\n"
        "            finally:\n                signal.pthread_sigmask(signal.SIG_UNBLOCK, [signal.SIGINT])\n"
        "subprocess.Popen = Popen\n"
        "try:\n    tm.step(folder, 'capacity', 'lead_model_1', 'llm', {})\n"
        "except KeyboardInterrupt:\n    sys.exit(0 if began[0].poll() is not None else 9)\n"
        "sys.exit(8)\n", encoding="utf-8")
    alone = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if nt else {"start_new_session": True}
    p = subprocess.Popen([sys.executable, str(prog)], cwd=str(tmp_path), **alone)
    try:
        for _ in range(600):
            if (folder / "up").exists() or p.poll() is not None:
                break
            time.sleep(0.1)
        assert p.poll() is None and (folder / "up").exists()
        time.sleep(1)                                                     # it waits for the step now
        os.kill(p.pid, signal.CTRL_BREAK_EVENT) if nt else os.killpg(p.pid, signal.SIGINT)
        assert p.wait(40) == 0, "the stop was not heard, or the step was left running"
    finally:
        tm.stop_process(p)


def test_g163_review_a_step_and_an_installs_runtime_left_by_a_closed_window_are_ended(tmp_path, monkeypatch):
    import psutil
    stands = tmp_path / "work" / "a-step"
    stands.mkdir(parents=True)
    (tmp_path / "beside").mkdir()
    step = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], cwd=stands)
    other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], cwd=tmp_path / "beside")
    try:
        for _ in range(100):
            if psutil.Process(step.pid).cwd() == str(stands):
                break
            time.sleep(0.05)
        tm.stop_left_over(tmp_path)
        assert step.wait(10) is not None and other.poll() is None
    finally:
        for p in (step, other):
            p.kill()
            p.wait(10)
    #  install's runtime is written down while it runs, and forgotten when it is stopped
    seen = []
    monkeypatch.setattr(tm, "wanted", lambda slots: ([(SLOT, "x")], []))
    monkeypatch.setattr(tm, "start_runtime", lambda *a, **k: type("P", (), {"pid": 4242})())
    monkeypatch.setattr(tm, "stop_process", lambda p: None)

    def pull(tag, port):
        seen.append(tm.read(tmp_path / "state.json").get("runtime_pid"))
        raise tm.Stop("made up")
    monkeypatch.setattr(tm, "pull", pull)
    with pytest.raises(tm.Stop):
        tm.fetch(tmp_path, None)
    assert seen == [4242] and "runtime_pid" not in tm.read(tmp_path / "state.json")
    #  and the commands that start or delete anything ask for it first
    asked = []
    monkeypatch.setattr(tm, "end_left_over", lambda f: asked.append(1))
    for name in ("cmd_install", "cmd_remove", "cmd_check"):
        monkeypatch.setattr(tm, name, lambda *a, **k: 0)
    for cmd, n in (("check", 0), ("install", 1), ("remove", 2)):
        assert tm.main([cmd]) == 0 and len(asked) == n, cmd


def test_g163_review_a_half_made_python_environment_is_not_taken_for_a_whole_one(tmp_path, monkeypatch):
    monkeypatch.setattr(tm, "_refuse", lambda f: None)
    calls = []

    def run(argv, **k):
        calls.append(argv)
        if argv[1:3] == ["-m", "venv"]:                                # as on Ubuntu without python3-venv
            tm.venv_python(tmp_path).parent.mkdir(parents=True, exist_ok=True)
            tm.venv_python(tmp_path).write_text("")
            return type("R", (), {"returncode": 1})()
        return type("R", (), {"returncode": 0})()
    monkeypatch.setattr(tm.subprocess, "run", run)
    monkeypatch.setattr(tm, "machine_facts", lambda: {})
    for _ in range(2):
        with pytest.raises(tm.Stop, match="python3-venv"):
            tm.cmd_install(tmp_path, None)
    assert len(calls) == 2 and not (tmp_path / "venv").exists()


def test_g163_review_what_the_runtime_keeps_is_in_the_folder_and_a_window_open_in_it_is_said(tmp_path, monkeypatch, capsys):
    """Windows deletes no folder a program stands in: the person's own terminal stands in the clone, or in the folder."""
    folder = tmp_path / "ws"
    clone = folder / "clone"
    clone.mkdir(parents=True)
    (clone / "a.txt").write_text("x")
    cp.write_json(folder / tm.MARKER, {"kind": tm.KIND, "label": LABEL, "clone": "clone"})
    prog = [sys.executable, "-c", "import os, pathlib; p = pathlib.Path.home() / '.runtime'; p.mkdir(); "
                                  "(p / 'id').write_text('x')"]
    monkeypatch.setattr(tm, "answers", lambda port: False)
    with pytest.raises(tm.Stop, match="did not start"):
        tm.start_runtime(folder, prog)
    assert (folder / "runtime-home" / ".runtime" / "id").is_file()
    real = os.rmdir

    def rmdir(p, *a, **k):
        if pathlib.Path(p).name in ("clone", "ws"):
            raise PermissionError(13, "in use")
        return real(p, *a, **k)
    monkeypatch.setattr(os, "rmdir", rmdir)
    monkeypatch.chdir(tmp_path)
    assert tm.cmd_remove(folder, True, clone) == 0
    out = capsys.readouterr().out
    assert "close that window" in out and [p.name for p in folder.rglob("*")] == ["clone"]


def test_g163_the_owners_signed_list_of_the_labs_requests_reaches_the_lab_step_and_no_other(tmp_path, monkeypatch):
    """The lab sends only requests the Owner signed. The signature is not a secret: the coordinator puts the file in the
    folder, and the lab's own step reads it, verified there against the pinned key."""
    from agentic_core.lab import signing
    (tmp_path / "work").mkdir()
    (tmp_path / tm.SIGNED).write_text("{}")
    assert tm.SIGNED == signing.STORE[-1] and tm.SIGNED in tm.OURS
    seen = {}

    class P:
        def __init__(self, argv, env=None, **k):
            seen[argv[4]] = [p.relative_to(env["DATA_DIR"]).as_posix() for p in pathlib.Path(env["DATA_DIR"]).rglob("*.json")]

        def wait(self, t=None):
            return 1

        def poll(self):
            return 1
    monkeypatch.setattr(subprocess, "Popen", P)
    for kind in ("environments", "heldout"):
        cp.write_json(tmp_path / cp.MARKER, {"kind": cp.MARKER_KIND, "label": LABEL})
        tm.step(tmp_path, kind, SLOT, "llm", {})
    assert seen == {"environments": ["/".join(signing.STORE)], "heldout": []}


def test_g163_the_runtime_is_started_on_this_machine_only_with_every_gpu_hidden(tmp_path, monkeypatch):
    seen = {}

    class P:
        pid = 1

        def __init__(self, argv, env=None, **k):
            seen.update(argv=argv, env=env)

        def poll(self):
            return None
    asked = []
    monkeypatch.setattr(tm, "answers", lambda port: asked.append(1) or len(asked) > 1)
    monkeypatch.setattr(tm, "runtime_program", lambda: "/x/runtime")
    monkeypatch.setattr(subprocess, "Popen", P)
    monkeypatch.setenv("SOME_API_TOKEN", "x")
    tm.start_runtime(tmp_path)
    e = seen["env"]
    assert e["OLLAMA_HOST"].startswith("127.0.0.1:") and e["OLLAMA_MODELS"] == str(tmp_path / "weights")
    assert e["CUDA_VISIBLE_DEVICES"] == e["ROCR_VISIBLE_DEVICES"] == e["GGML_VK_VISIBLE_DEVICES"] == "-1"
    assert "SOME_API_TOKEN" not in e and cp.GPU_WORD is None


def test_g163_pack_checks_every_record_again_and_remove_deletes_only_what_was_made(bench, monkeypatch, capsys):
    folder, start = bench
    start()
    cp.make("weights", SLOT, "llm", folder)
    clone = folder / "clone"
    (clone / ".git").mkdir(parents=True)
    (clone / ".git" / "obj").write_text("x")
    (clone / ".git" / "obj").chmod(0o444)
    with pytest.raises(tm.Stop, match="Pack them"):
        tm.cmd_remove(folder, False, clone)
    assert tm.cmd_pack(folder) == 0
    z = zipfile.ZipFile(folder / f"{LABEL}-records.zip")
    assert sorted(z.namelist()) == ["SHA256SUMS.txt", f"docs/model_coverage/{SLOT}__llm__weights.json"]
    assert _tag().encode() not in b"".join(z.read(n) for n in z.namelist())
    z.close()
    p = cp.record_path(folder, SLOT, "llm", "weights")
    good = p.read_text()
    p.write_text(good.replace('"weight_format": "gguf"', '"weight_format": "onnx"'))
    with pytest.raises(tm.Stop, match="its seal does not match"):
        tm.cmd_pack(folder)
    p.write_text(good)
    monkeypatch.setattr(tm, "answers", lambda port: False)
    monkeypatch.chdir(folder.parent)
    (folder / "somebody-elses.txt").write_text("kept")
    assert tm.cmd_remove(folder, True, clone) == 1
    assert sorted(x.name for x in folder.iterdir()) == ["somebody-elses.txt"]      # and said, never deleted
    assert "somebody-elses.txt" in capsys.readouterr().out
    with pytest.raises(tm.Stop, match="not made by install"):
        tm.cmd_remove(folder, True, clone)


def test_g163_the_runbook_is_one_page_whose_commands_are_the_scripts_own():
    rb = (ROOT / "docs" / "BIG_MACHINE_RUNBOOK.md").read_text(encoding="utf-8")
    page = rb.split("## The page to follow", 1)[1].split("\n## ", 1)[0]
    assert len(page.split()) < 480, len(page.split())
    cmds = re.findall(r"scripts/test_machine\.py (\w+)", page)
    assert cmds == ["check", "install", "run", "pack", "remove"]
    helps = subprocess.run([sys.executable, str(ROOT / "scripts/test_machine.py"), "--help"], capture_output=True, text=True)
    assert all(c in helps.stdout for c in cmds)
    for must in ("new, empty folder", "account", "No secret", "Stop at any time", "ninstall", "graphics card"):
        assert must in page, must


# ── P12.7: where the pool's rows stand, and a slot's weight format read from what a machine already said ───────────
def test_g163_fu2748_a_slots_weight_format_is_read_where_a_machine_has_already_read_it(bench, monkeypatch):
    from agentic_core.ai.native import coverage, model_resource as mr
    from agentic_core.api import instrument_cell as ic
    folder, start = bench

    def basis(inst=None):
        return {r["lead_id"]: r["basis"] for r in ic.lifecycle_rows(inst or {}) if r["lead_id"].startswith("lead_model_")}
    assert "weight format not read" in basis()[SLOT] and "weight format not read" in basis()["lead_model_2"]
    #  (a) the slot installed here: the local runtime's own list says its format
    start()
    got = basis(mr.describe_installed(False))
    assert "weight format" not in got[SLOT] and "weight format not read" in got["lead_model_2"]
    bad = mr.describe_installed(False)
    bad["models"][0]["format"] = "bin"
    assert "pickle format (bin)" in basis(bad)[SLOT]
    bad["read"] = False
    assert "weight format not read" in basis(bad)[SLOT]
    #  (b) the slot tested on a test machine: its kept weights record, never a typed one
    cp.make("weights", SLOT, "llm", folder)
    monkeypatch.setattr(coverage, "ROOT", folder / "results")
    assert "weight format" not in basis()[SLOT]
    p = cp.record_path(folder, SLOT, "llm", "weights")
    p.write_text(json.dumps({k: v for k, v in cp.read_json(p).items() if k != "seal"}))
    assert "weight format not read" in basis()[SLOT]


def test_g163_p12_7_clause_4_no_module_of_the_platform_downloads_a_model():
    """Clause 4 (the 2026-11-06 ruling), over the whole platform and not the pool's file alone. The one program that fetches
    weights is the test machine's, by the Owner's later ruling of 2026-12-26; no module names it."""
    words = re.compile(r"/api/(?:pull|push|create|copy|delete)\b|snapshot_download|hf_hub_download")
    asks = sorted(f.relative_to(ROOT).as_posix() for d in ("agentic_core", "scripts") for f in (ROOT / d).rglob("*.py")
                  if words.search(f.read_text(encoding="utf-8", errors="replace")))
    assert asks == ["scripts/test_machine.py"], asks
    names = [f for f in (ROOT / "agentic_core").rglob("*.py") if re.search(
        r"(?:import|from)\s+(?:scripts[. ]+(?:import\s+)?)?(?:test_machine|coverage_producers)\b",
        f.read_text(encoding="utf-8", errors="replace"))]
    assert names == []


def test_g163_p12_7_its_own_accept_is_the_five_clauses_and_the_test_machines_rows_are_in_their_place():
    rows = {r["id"]: r for r in json.loads((ROOT / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    text = (ROOT / "docs" / "FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8")
    item = text.split("\n P12.7 ", 1)[1].split("\n P12.8 ", 1)[0]
    assert "each numbered clause above is driven by its round's guard" in " ".join(item.split())
    for rid, words in (("FU-3428", "a machine the Owner arranges"), ("FU-3429", "names an embedding model")):
        r = rows[rid]                                                  # open, and in their true place
        assert (r["slot"], r["status"], r["owner_gated"]) == ("OWNER", "open", True), rid
        assert words in r["note"], rid
    for rid in ("FU-3430", "FU-2748"):
        assert rows[rid]["status"] == "done" and "G163" in rows[rid]["close_note"], rid
