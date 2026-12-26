"""G150 review (FU-1071, FU-1085) - THE STALL WATCHDOG DOES NOT KILL THE WORKER IT WATCHES. Its dump used to be taken by
faulthandler's native thread, which reads the other threads' frames without the GIL; a test that was only slow (over
300 s) had its frames read while they moved, and the worker died. The dump is now taken by a Python thread; the native
timer is kept only for a stall in which no Python runs at all, and is put off for as long as any does."""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]

CHILD = r'''
import faulthandler, hashlib, importlib.util, pathlib, sys, time
root, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
asked, real = [], faulthandler.dump_traceback_later
def later(t, **k):
    asked.append((time.monotonic(), t, k.get("repeat")))
    return real(t, **k)
faulthandler.dump_traceback_later = later
spec = importlib.util.spec_from_file_location("_g150_cf", root / "integration_tests" / "conftest.py")
cf = importlib.util.module_from_spec(spec); spec.loader.exec_module(cf)
class Cfg: workerinput = {"workerid": "gw7"}
cf.pytest_configure(Cfg())
def a_slow_test_that_only_works(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        for p in (root / "agentic_core").rglob("*.py"):
            hashlib.sha256(p.relative_to(root).as_posix().encode()).hexdigest()
            if time.monotonic() > end:
                break
a_slow_test_that_only_works(4)
ended = time.monotonic()
class Session: config = Cfg()
cf.pytest_sessionfinish(Session(), 0)
assert not cf._STALL_WATCH["thread"].is_alive(), "the watchdog outlives its session"
assert asked and all(t > cf._STALL_AFTER_S and r is False for _a, t, r in asked), ("the native dump is due as soon as a "
                                                                                 "test is slow", asked)
due = [a + t for a, t, _r in asked]
assert all(nxt[0] < d for d, nxt in zip(due, asked[1:])) and due[-1] > ended, ("the native dump came due while Python "
                                                                               "ran", asked)
print("CHILD OK")
'''


def test_g150_a_slow_test_is_dumped_by_a_thread_that_holds_the_gil_and_never_by_the_native_timer(tmp_path):
    env = {**os.environ, "WORKSTATION_STALL_DUMP": str(tmp_path / "d"), "WORKSTATION_STALL_DUMP_S": "1",
           "WORKSTATION_RUN_PROGRESS": "", "DATA_DIR": str(tmp_path / "data"),
           "WORKSTATION_DATA_DIR": str(tmp_path / "data")}
    r = subprocess.run([sys.executable, "-c", CHILD, str(ROOT), str(tmp_path)], cwd=str(ROOT), env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    assert r.returncode == 0 and "CHILD OK" in r.stdout, (r.returncode, r.stdout[-1500:], r.stderr[-3000:])
    said = (tmp_path / "d" / "stall-gw7.txt").read_text(encoding="utf-8")
    assert said.count("Timeout: no test finished for 1s") == 1, ("not one dump for one slow test", said[:1500])
    assert "a_slow_test_that_only_works" in said, ("the dump does not name what was running", said[:3000])
    assert "# disarmed: the session finished" in said
