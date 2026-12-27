"""G175 - what the platform does on a system that is not Linux, read on Linux by taking away what Windows has not got.

W1 the capacity record says the machine's load is not measurable, never a zero, and the run still records its figures;
W2 a held upload its reader could not read is closed by the time the reader has said so (Windows moves and deletes no
open file); W3 a coding agent's turn on a system with no box is REFUSED for want of it, never a pass, never the agent's
failure, and nobody is asked to approve one; W4 the refusals stay refusals: a refusal of the agent's own doing is still
FAIL beside a missing box, and on a system with the box nothing reads REFUSED."""
import os
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401
import test_g44a_journeys as G44A  # noqa: E402
from test_g44a_journeys import W  # noqa: E402,F401


@pytest.fixture
def no_box(monkeypatch):
    """A system with neither the box nor link-free opens, as the product's own two questions answer there."""
    from agentic_core.interop.acp_client import fs_policy as FP
    from agentic_core.sandbox import namespace
    import test_g27_agents as G27
    monkeypatch.setattr(FP, "platform_refusal", lambda: FP.PLATFORM_REFUSED.format(platform="win32"))
    monkeypatch.setattr(namespace, "_linux", lambda: False)
    monkeypatch.setattr(G27, "POSIX", False)


# ══ W1 ════════════════════════════════════════════════════════════════════════════════════════════════════════════
@pytest.mark.parametrize("how", ["absent", "refuses"])
def test_g175_w1_a_load_the_system_does_not_keep_is_said_not_measurable_never_zero(monkeypatch, tmp_path, how):
    from agentic_core.ivva import capacity as K
    from test_g127_capacity_units import _stub_drill
    if how == "absent":
        monkeypatch.delattr(os, "getloadavg", raising=False)
    else:
        def no():
            raise OSError("no load")
        monkeypatch.setattr(os, "getloadavg", no, raising=False)
    _stub_drill(monkeypatch, tmp_path)
    monkeypatch.setattr(K, "owner_bound", lambda: None)
    load = K.capacity_check(ROOT)["measured"]["machine_load"]
    assert load["before"] is None and load["after"] is None and load["cpus"], load
    assert load["said"].startswith(f"not measurable on this system ({sys.platform})") and "never a zero" in load["said"]
    #  a system that keeps them gives figures, and the record does not say otherwise
    monkeypatch.setattr(os, "getloadavg", lambda: (0.0, 1.234, 2.0), raising=False)
    load = K.capacity_check(ROOT)["measured"]["machine_load"]
    assert load["before"] == [0.0, 1.23, 2.0] == load["after"] and "not measurable" not in load["said"], load


# ══ W2 ════════════════════════════════════════════════════════════════════════════════════════════════════════════
def _without(data, part):
    """The same package with one part's XML broken."""
    import io
    import zipfile
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as old, zipfile.ZipFile(out, "w") as new:
        for n in old.namelist():
            new.writestr(n, b"<not a part" if n == part else old.read(n))
    return out.getvalue()


def _held_files():
    """What a person may upload: with-chart.xlsx is the file Windows would not delete (test_w3105_'s own)."""
    import io
    import docx
    from test_g16_migration_files import _xlsx

    def chart(wb):
        wb.active.append(["n"])
        wb.active.append([1])
        wb.create_chartsheet("Chart")
    book, d, b = _xlsx(chart), docx.Document(), io.BytesIO()
    d.add_paragraph("made-up words")
    d.save(b)
    return {"with-chart.xlsx": book, "styles.xlsx": _without(book, "xl/styles.xml"),
            "sheet.xlsx": _without(book, "xl/worksheets/sheet1.xml"), "ok.xlsx": _xlsx(lambda wb: wb.active.append(["n"])),
            "broken.docx": _without(b.getvalue(), "word/document.xml"),
            "types.docx": _without(b.getvalue(), "[Content_Types].xml"), "ok.docx": b.getvalue(),
            "broken.xml": b"<r><a>1</a><b>", "deep.xml": b"<r>" + b"<a>" * 70 + b"</a>" * 70 + b"</r>"}


@pytest.mark.parametrize("name", ["with-chart.xlsx", "styles.xlsx", "sheet.xlsx", "ok.xlsx", "broken.docx", "types.docx",
                                  "ok.docx", "broken.xml", "deep.xml"])
def test_g175_w2_no_reader_leaves_a_held_file_open(monkeypatch, tmp_path, name):
    """Every handle opened on the file is seen here, with the collector off: what is closed, the reader closed. A workbook
    that fails after openpyxl began building it sits in a cycle, so its handle outlived the read until some later
    collection, and Windows refuses to delete or move the upload meanwhile."""
    import builtins
    import gc
    import io
    from agentic_core.migration.sources import files as F
    path = tmp_path / name
    path.write_bytes(_held_files()[name])
    real, held = builtins.open, []

    def seeing(file, *a, **k):
        fh = real(file, *a, **k)
        if str(file) == str(path):
            held.append(fh)
        return fh
    monkeypatch.setattr(builtins, "open", seeing)
    monkeypatch.setattr(io, "open", seeing)                    # zipfile opens by io.open
    was = gc.isenabled()
    gc.disable()
    try:
        for obj, sheet, why, _limit in F.objects_of(path, name):
            assert name.startswith(("ok", "broken", "types", "deep")) or why, (name, obj)
            if why is None:
                got, rows = F.read_object(path, name, obj, sheet, "r")
                assert name.startswith("ok") or (got["inspected"] is False and rows == []), got
        assert held and all(fh.closed for fh in held), [fh for fh in held if not fh.closed]
    finally:
        if was:
            gc.enable()


# ══ W3, W4 ════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_g175_w3_the_ats_journey_without_a_box_is_refused_and_delivers_nothing(W, no_box):  # noqa: F811
    #  CHANGED ON PURPOSE (G183): the journey's own guard is what runs here, with the box taken away; one driver, one runner
    from agentic_core.interop.acp_client import cascade as C
    from agentic_core.api import commissions as CM
    G44A.test_w3335_b_ats(W)                                      # two approvals, each a person's
    rec = C.runs()[-1]
    states = [c["state"] for c in CM.read_all()["commissions"].values()]
    assert states and "in_progress" in states and "delivered" not in states and "verified" not in states, states
    assert C.verdict_again(rec)["verdict"] == rec["verdict"]["verdict"] == C.REFUSED != C.PASS
    assert rec["promoted"] is False and "win32" in rec["verdict"]["why"]


def test_g175_w3_nobody_is_asked_to_approve_a_turn_where_there_is_no_box(no_box):
    from agentic_core.adapters.agents import kit
    from agentic_core.interop.acp_client import cascade as C
    for agent in C.agents().values():
        assert kit.launch_platform_refusal() in C.cannot(agent)


def test_g175_w4_a_missing_box_hides_no_refusal_of_the_agents_own_doing(no_box, monkeypatch):
    from agentic_core.adapters.agents import kit
    from agentic_core.interop.acp_client import cascade as C, fs_policy as FP
    from agentic_core.sandbox import namespace
    box = {"leg": "fs_write", "why": FP.platform_refusal()}
    term = {"leg": "terminal", "why": "refused: " + namespace.availability()["why"]}
    act = {"leg": "act", "why": "refused: no agent merges"}
    end = {"stop_reason": "end_turn", "written": []}

    def judged(refusals, **kw):
        return C.verify_run({**end, "refusals": refusals, "no_box": C._no_box(refusals), **kw})["verdict"]
    assert judged([box]) == judged([box, term]) == "REFUSED"
    assert judged([box, act]) == judged([act]) == "FAIL" and judged([]) == "FAIL"
    assert judged([box], stop_reason=None) == "FAIL"               # a turn the platform stopped is said as stopped
    assert judged([box], written=["a"]) == "REFUSED"               # never a pass
    #  a record cannot say its way out: with no refusal, no_box changes nothing
    assert C.verify_run({**end, "refusals": [], "no_box": "x"})["verdict"] == "FAIL"
    #  where the box is, the same words are the agent's record as before
    monkeypatch.setattr(FP, "platform_refusal", lambda: None)
    monkeypatch.setattr(kit, "launch_platform_refusal", lambda: None)
    assert judged([box]) == judged([box, term]) == "FAIL"
