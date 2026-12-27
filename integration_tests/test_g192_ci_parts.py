"""G192 (W3537) - THE SUITE RUNS ON THE BUILD SERVER IN TWO PARTS AT THE SAME TIME, AND LOSES NO TEST BY IT. The parts are
read from the workflow's own text, as GitHub would fill it in, and counted with the function that chooses them in a run.
And a test that fails is named when it fails, so a run ended by its time limit still says which."""
from __future__ import annotations

import ast
import importlib.util
import os
import pathlib
import re
import subprocess
import sys
import textwrap
import types

import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPINE = ROOT / ".github" / "workflows" / "spine.yml"
SUITES = {"backend": "Integration suite (AI tests auto-skip without a key)", "backend-windows": "Integration suite"}
WHOLE = "python -m pytest integration_tests -q -n 4"
HERE_ONCE = {"backend": ["Boot check"],
             "backend-windows": ["Boot check",
                                 "The sandbox block's fresh-copy refusal through a real shared library (FU-2421)",
                                 "The Owner's record stores on Windows itself (FU-2929)"]}


def _conftest():
    spec = importlib.util.spec_from_file_location("_g192_cf", ROOT / "integration_tests" / "conftest.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


CF = _conftest()


def _suite_names() -> list:
    """Every test function the folder holds, as file::name (a class's as file::Class::name). A parameter does not move a
    test to another part, so these names stand for every collected test."""
    out = []
    for p in sorted((ROOT / "integration_tests").rglob("test_*.py")):
        rel = p.relative_to(ROOT).as_posix()
        for n in ast.parse(p.read_text(encoding="utf-8")).body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test"):
                out.append(f"{rel}::{n.name}")
            elif isinstance(n, ast.ClassDef) and n.name.startswith("Test"):
                out += [f"{rel}::{n.name}::{f.name}" for f in n.body
                        if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) and f.name.startswith("test")]
    return out


def _parts(raw: str, job: str) -> list:
    """What each job of the matrix passes to pytest, filled in as GitHub fills it: [(part, of), ...]. Anything in the
    command but the whole folder and the part is refused: a filter would leave a test out of every part."""
    j = yaml.safe_load(raw)["jobs"][job]
    st = j.get("strategy") or {}
    assert set(st) == {"fail-fast", "matrix"} and st["fail-fast"] is False, (job, "one part's failure stops the other", st)
    assert set(st["matrix"]) == {"part"}, (job, "the matrix has another side, so job-total is not the number of parts", st)
    (step,) = [s for s in j["steps"] if s.get("name") == SUITES[job]]
    assert "if" not in step and "continue-on-error" not in step, (job, "the suite step can be left out", step)
    run, values = " ".join(str(step["run"]).split()), st["matrix"]["part"]
    assert not step.get("env", {}).get("PYTEST_ADDOPTS"), (job, step)
    out = []
    for v in values:
        said = re.sub(r"\$\{\{\s*matrix\.part\s*\}\}", str(v), run)
        said = re.sub(r"\$\{\{\s*strategy\.job-total\s*\}\}", str(len(values)), said)
        assert said.startswith(WHOLE + " --suite-part "), (job, "the suite's command is not the folder and a part", said)
        asked = CF.suite_part_asked(types.SimpleNamespace(option=types.SimpleNamespace(
            suite_part=said[len(WHOLE + " --suite-part "):])))
        out.append(asked)
    return out


def _held_by(parts: list, names: list) -> dict:
    return {n: sum(CF.suite_part_of(n, of) == part for part, of in parts) for n in names}


def _judge(raw: str, names: list) -> None:
    for job in SUITES:
        parts = _parts(raw, job)
        held = _held_by(parts, names)
        neither, more = [n for n, c in held.items() if c == 0], [n for n, c in held.items() if c > 1]
        assert not neither, (job, "tests in no part", len(neither), neither[:3])
        assert not more, (job, "tests in more than one part", len(more), more[:3])
        sizes = [sum(CF.suite_part_of(n, of) == part for n in names) for part, of in parts]
        assert len(parts) == 2 and sum(sizes) == len(names), (job, sizes, len(names))
        #  near even, or the longer part sets the wait again (the measured share by count: 42 and 58 in a hundred)
        assert min(sizes) >= 0.35 * len(names), (job, "the parts are far from even", sizes)


def test_g192_each_test_is_in_exactly_one_part_by_the_workflows_own_text():
    names = _suite_names()
    assert len(names) == len(set(names)) > 3000, len(names)
    spine = [n for n in names if "/test_mvp_spine.py::" in n]
    assert len(spine) > 1700 and min(sum(CF.suite_part_of(n, 2) == p for n in spine) for p in (1, 2)) > 0.4 * len(spine)
    raw = SPINE.read_text(encoding="utf-8")
    _judge(raw, names)
    #  and the judgement sees a test left out, and one run twice, whichever way the workflow came to say it
    whole, ask = "part: [1, 2]", "--suite-part ${{ matrix.part }}/${{ strategy.job-total }}"
    assert raw.count(whole) == 2 and raw.count(ask) == 2
    for bad, why in ((raw.replace(whole, "part: [1, 1]"), "tests in no part"),
                     (raw.replace(whole, "part: [2]"), "tests in no part|N from 1 to OF"),
                     (raw.replace(whole, "part: [1, 2, 2]"), "tests in no part|more than one part"),
                     (raw.replace(whole, "part: [0, 1]"), "N from 1 to OF"),
                     (raw.replace(ask, "--suite-part ${{ matrix.part }}/3"), "tests in no part"),
                     (raw.replace(ask, "--suite-part 1/1"), "more than one part"),
                     (raw.replace(ask, ""), "not the folder and a part"),
                     (raw.replace(ask, ask + " -k spine"), "N from 1 to OF"),
                     (raw.replace("-q -n 4 --suite", "-q -n 4 --ignore=x --suite"), "not the folder and a part"),
                     (raw.replace("fail-fast: false", "fail-fast: true"), "stops the other")):
        assert bad != raw, why
        with pytest.raises((AssertionError, pytest.UsageError), match=why):
            _judge(bad, names)


def test_g192_a_step_that_runs_once_runs_in_one_part_and_what_each_part_needs_runs_in_both():
    raw = SPINE.read_text(encoding="utf-8")
    jobs = yaml.safe_load(raw)["jobs"]
    for job, once in HERE_ONCE.items():
        steps = jobs[job]["steps"]
        said = [s["name"] for s in steps if str(s.get("if", "")).split() == "${{ matrix.part == 1 }}".split()]
        assert said == once and 1 in jobs[job]["strategy"]["matrix"]["part"], (job, said)
        others = [s for s in steps if "if" in s and s.get("name") not in once]
        assert [str(s["if"]) for s in others] == ["${{ failure() }}"], (job, others)
        up = others[0]["with"]["name"]
        assert up.endswith("-${{ matrix.part }}"), (job, "the two parts would write one artifact name", up)
        (suite,) = [s for s in steps if s.get("name") == SUITES[job]]
        assert suite["timeout-minutes"] < jobs[job]["timeout-minutes"], job
    #  the slowest whole suite steps read on 27 December 2026, in minutes; a part of six tenths of one still fits
    for job, slowest in (("backend", 95), ("backend-windows", 156)):
        (suite,) = [s for s in jobs[job]["steps"] if s.get("name") == SUITES[job]]
        assert 0.6 * slowest * 1.2 < suite["timeout-minutes"], (job, suite["timeout-minutes"])
    assert not [n for n, j in jobs.items() if n not in SUITES and "strategy" in j]


CHILD = '''
    import os, pathlib, time
    import pytest

    @pytest.mark.parametrize("i", range(3))
    def test_passes(i):
        pass

    def test_a_fault():
        print("said while it ran")
        assert "MADE-UP-SECRET" == "other"

    @pytest.fixture
    def broken():
        raise RuntimeError("MADE-UP-SECRET")

    def test_b_its_fixture(broken):
        pass

    def test_z_still_running():
        end = time.monotonic() + 240
        while os.environ.get("G192_HOLD") and time.monotonic() < end and not pathlib.Path(os.environ["G192_HOLD"]).exists():
            time.sleep(0.1)
'''


def _child(tmp_path, *args, hold=""):
    folder, store = tmp_path / "t", tmp_path / "store"
    folder.mkdir(exist_ok=True)
    (folder / "test_mvp_spine.py").write_text(textwrap.dedent(CHILD), encoding="utf-8")
    for n in range(6):
        (folder / f"test_other_{n}.py").write_text("def test_one():\n    pass\n\n\ndef test_two():\n    pass\n",
                                                   encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_") and k not in (
        "WORKSTATION_RUN_PROGRESS", "WORKSTATION_STALL_DUMP")}
    env.update({"PYTHONIOENCODING": "utf-8", "DATA_DIR": str(store), "WORKSTATION_DATA_DIR": str(store),
                "WORKSTATION_UEG_PATH": str(store / "ueg.jsonl"), "PROJECTS_DIR": str(store / "projects"),
                "LISTINGS_DIR": str(store / "marketplace"), "SYNTHESIS_OUTPUT_DIR": str(store / "synthesis"),
                "PROPOSALS_DIR": str(store / "proposals"), "G192_HOLD": hold,
                "PYTHONPATH": os.pathsep.join([str(ROOT)] + [x for x in (os.environ.get("PYTHONPATH"),) if x])})
    return subprocess.Popen([sys.executable, "-m", "pytest", str(folder), "--no-header", "-p", "no:cacheprovider", "-p",
                             "integration_tests.conftest", "--rootdir", str(folder), *args], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, encoding="utf-8",
                            errors="replace", env=env, cwd=str(folder))


def _ran(p):
    out, _ = p.communicate(timeout=600)
    return p.returncode, out


def test_g192_two_real_runs_share_no_test_and_miss_none_and_a_part_that_makes_no_sense_runs_nothing(tmp_path):
    """Driven, with two workers as CI's four: the option reaches each worker, and both parts together are the whole."""
    ran = {}
    for name, args in (("whole", ()), ("1", ("--suite-part", "1/2")), ("2", ("--suite-part", "2/2"))):
        code, out = _ran(_child(tmp_path, "-n", "2", "-v", *args))
        assert code in (0, 1) and "INTERNALERROR" not in out, (name, code, out[-2000:])      # 1: its made-up faults
        ran[name] = set(re.findall(r"(?:PASSED|FAILED|ERROR) (test_\w+\.py::\S+)", re.sub(r"\[gw\d\] \[ *\d+%\] ", "", out)))
        assert ("this run was part" in out) is (name != "whole"), (name, "half a suite does not say so", out[-600:])
    assert len(ran["whole"]) == 18, sorted(ran["whole"])
    assert ran["1"] and ran["2"] and not ran["1"] & ran["2"] and ran["1"] | ran["2"] == ran["whole"], ran
    spine = {n for n in ran["whole"] if n.startswith("test_mvp_spine.py")}
    assert spine & ran["1"] and spine & ran["2"], "the one big file is not split"
    for f in {n.split("::")[0] for n in ran["whole"] - spine}:
        assert len({p for p in "12" for n in ran[p] if n.startswith(f + "::")}) == 1, (f, "a small file is split")
    for bad in ("3/2", "0/2", "1", "1/2/3", "", "one/2"):
        code, out = _ran(_child(tmp_path, "-n", "2", "-q", f"--suite-part={bad}"))
        assert code == 4 and "--suite-part takes N/OF" in out and "passed" not in out, (bad, code, out[-800:])


def test_g192_a_run_cut_short_has_already_named_each_test_that_failed_and_nothing_of_what_it_held(tmp_path):
    """The run is stopped while its last test still runs, as a time limit stops it: no summary was printed, and the two
    failures are named, one in its set-up; neither the assertion's text nor what the test printed is there. A run that
    finishes says them at once and again in pytest's own summary."""
    stop = tmp_path / "stop"
    p = _child(tmp_path, "-n", "2", "-q", hold=str(stop))
    seen = []
    try:
        for line in p.stdout:
            seen.append(line)
            if sum(x.startswith("FAILED NOW ") for x in seen) == 2:
                break
        assert p.poll() is None, ("the run was over before it was cut", "".join(seen)[-1500:])
    finally:
        p.kill()
        stop.write_text("", encoding="utf-8")
        p.stdout.close()
        p.wait(timeout=60)
    said = "".join(seen)
    named = sorted(x.strip() for x in seen if x.startswith("FAILED NOW "))
    assert named == ["FAILED NOW test_mvp_spine.py::test_a_fault",
                     "FAILED NOW test_mvp_spine.py::test_b_its_fixture (in its setup)"], said[-1500:]
    assert "short test summary" not in said and "MADE-UP" not in said and "said while it ran" not in said, said[-1500:]
    code, out = _ran(_child(tmp_path, "-n", "2", "-q"))
    assert code == 1 and out.count("FAILED NOW ") == 2, out[-2000:]
    tail = out.split("short test summary info", 1)[1]
    assert "FAILED test_mvp_spine.py::test_a_fault" in tail and "ERROR test_mvp_spine.py::test_b_its_fixture" in tail, tail
