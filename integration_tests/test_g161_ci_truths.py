"""G161 - WHAT THE FULL CI RUN ON int-base cd0a2098 FOUND IN THE PRODUCT (26 December 2026; Linux 13 red, Windows 17 and
one error). The guards it corrected are in their own files; here are the faults behind them, each driven:
1 a small model that already works is not held as "of unknown size" while its runtime is too busy to list its models;
2 an entity another visit holds never stops the heartbeat from tending the rest;
3 a workbook that cannot be read is not left open (on Windows an open file can be neither moved nor deleted);
4 the capacity check runs where the system keeps no load averages, and its record says they were not measured.
Every model, entity and file here is made up; nothing leaves the machine."""
from __future__ import annotations

import io
import os
import pathlib
import sys
import zipfile

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))


def test_g161_a_busy_runtime_that_lists_nothing_does_not_hold_the_small_model_it_last_listed(monkeypatch):
    import httpx
    from agentic_core.ai.native import coverage, model_resource as mr
    listed = {"on": True, "rows": [
        {"name": "made-up-small:latest", "digest": "a", "size": 2_000_000_000, "details": {"parameter_size": "3.2B"}},
        {"name": "made-up-large:8b", "digest": "b", "size": 4_900_000_000, "details": {"parameter_size": "8.0B"}}]}

    class _R:
        status_code = 200

        def json(self):
            return {"models": listed["rows"]}

    def _get(url, **_k):
        if not listed["on"]:
            raise httpx.ReadTimeout("a made-up runtime, busy")
        return _R()
    monkeypatch.setattr(httpx, "get", _get)
    monkeypatch.setenv("AI_DISABLE_LOCAL", "")
    monkeypatch.setattr(mr, "_OLLAMA_CACHE", dict(mr._OLLAMA_CACHE))
    monkeypatch.setattr(mr, "_MODELS_CACHE", dict(mr._MODELS_CACHE))
    monkeypatch.setattr(mr, "_LAST_SIZES", {})

    def read_again(on):
        listed["on"] = on
        mr._probe_up()
    #  never listed by this runtime: its size is not known, so it is held, as before
    read_again(False)
    assert coverage.admit_local("made-up-small")["admitted"] is False
    read_again(True)
    assert coverage.admit_local("made-up-small")["admitted"] is True
    assert coverage.admit_local("made-up-large:8b")["admitted"] is False
    #  the runtime is busy: the list is not read, and each model keeps the size it was last listed with
    read_again(False)
    assert mr.local_models() == [] and mr._MODELS_CACHE["read"] is False
    for name in ("made-up-small", "made-up-small:latest"):
        assert coverage.admit_local(name)["admitted"] is True, coverage.admit_local(name)
    assert coverage.admit_local("made-up-large:8b")["admitted"] is False, "a larger model passed on a list not read"
    #  a list that WAS read and no longer names it gives no size; and another address's list is not this one's
    listed["rows"] = listed["rows"][1:]
    read_again(True)
    read_again(False)
    assert coverage.admit_local("made-up-small")["admitted"] is False
    monkeypatch.setattr(mr, "_ollama_base", lambda: "http://127.0.0.1:9")
    assert mr.local_model_size_facts("made-up-large:8b") == {"parameter_size": None, "size_bytes": None}


def test_g161_an_entity_another_visit_holds_does_not_stop_the_beat_from_tending_the_rest(monkeypatch, tmp_path):
    from agentic_core.economy import living_vsbs as lv
    monkeypatch.setattr(lv, "_STORE", tmp_path / "living_vsbs.json")
    for vid in ("g161-first", "g161-second"):
        lv.register(vid, vid, owner="made-up-owner")
    assert lv._claim_visit("g161-first", "a-visit-still-running")["claimed"] is True
    got = lv.operate_one()
    assert got["vsb_id"] == "g161-second" and got["outcome"] == "ran", got
    #  every one held: the beat says so, of the one it would have tended, and changes nothing
    assert lv._claim_visit("g161-second", "another-visit")["claimed"] is True
    got = lv.operate_one()
    assert (got["vsb_id"], got["held"], got["outcome"]) == ("g161-first", "visit_in_progress", "refused"), got
    assert lv._load()["g161-first"]["operating_cycles"] == 0


def _still_open(path: pathlib.Path) -> bool:
    """Whether this process holds the file open: Linux lists it; Windows refuses to rename it."""
    fds = pathlib.Path("/proc/self/fd")
    if fds.exists():
        for f in fds.iterdir():
            try:
                if os.readlink(f) == str(path.resolve()):
                    return True
            except OSError:
                continue
        return False
    if sys.platform != "win32":
        pytest.skip("not measured: this system neither lists a process's open files nor refuses to move one")
    try:
        path.rename(path.with_suffix(".moved"))
    except PermissionError:
        return True
    path.with_suffix(".moved").rename(path)
    return False


def test_g161_a_workbook_that_cannot_be_read_or_is_left_part_way_is_not_left_open(tmp_path):
    import openpyxl
    from agentic_core.migration.sources import files as F
    broken = tmp_path / "broken.xlsx"
    with zipfile.ZipFile(broken, "w") as z:
        z.writestr("xl/workbook.xml", b"<not a workbook")
    for read in (lambda: F._xlsx_sheets(broken), lambda: next(F._xlsx(broken, "Sheet", "o", "r"))):
        with pytest.raises(Exception) as e:
            read()
        assert e.value is not None and not _still_open(broken)       # the exception is still held: nothing was collected
    wb = openpyxl.Workbook()
    for i in range(3):
        wb.active.append(["n", i])
    buf = io.BytesIO()
    wb.save(buf)
    good = tmp_path / "good.xlsx"
    good.write_bytes(buf.getvalue())
    assert F._xlsx_sheets(good) == [("Sheet", None)] and not _still_open(good)
    rows = F._xlsx(good, "Sheet", "o", "r")
    next(rows)
    assert _still_open(good) or sys.platform == "win32"              # the instrument sees a file that is open
    rows.close()
    assert not _still_open(good)


def test_g161_capacity_says_the_load_was_not_measured_where_the_system_keeps_none(monkeypatch, tmp_path):
    from agentic_core.ivva import capacity as K
    from test_g127_capacity_units import _stub_drill
    _stub_drill(monkeypatch, tmp_path)
    monkeypatch.setattr(K.os, "getloadavg", lambda: (1.0, 2.0, 3.0), raising=False)
    load = K.measure()["machine_load"]
    assert load["before"] == [1.0, 2.0, 3.0] and "not measurable" not in load["said"]
    monkeypatch.delattr(K.os, "getloadavg")
    load = K.measure()["machine_load"]
    assert load["before"] is None and load["after"] is None
    #  joined with G175, which said the same in the record's own sentence: one wording is kept
    assert load["cpus"] == os.cpu_count() and "not measurable on this system" in load["said"]
