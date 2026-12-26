"""G164 - THE OWNER'S RULINGS OF 26 DECEMBER 2026, BUILT (P18.4, P9.4, P16.16 beside P16.25; P14.14, P12.10, P15.14).

    test_g164_p184_    a standing order whose whole file is put back is refused (FU-3074's witness adopted)
    test_g164_p94_     only the people in a damaged channel repair it; the others are told; it is recorded (FU-3068)
    test_g164_p1610_   the final switch-over and going live need the customer's representative AND the Board (FU-3454)
    test_g164_records_ each ruling recorded with its date and words, each mark only where its clauses are met

Made-up people, entities and records in this test's own data root; sign-in is set by monkeypatch in this process only.
No switch is flipped, nothing connects outward."""
from __future__ import annotations

import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / "apps/workstation-superapp/src"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))


def _read(rel: str) -> str:
    return (ROOT / rel).read_bytes().decode("utf-8").replace("\r\n", "\n")


# ══ P18.4: a standing order's whole file put back (FU-3074's one call) ══════════════════════════════════════════════════
@pytest.fixture
def order(monkeypatch, tmp_path):
    from agentic_core.config import settings
    from agentic_core.interop import witness
    from agentic_core.org import standing_order as SO
    monkeypatch.setitem(settings.__dict__, "data_dir", str(tmp_path / "data"))
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv(witness.SETTING, raising=False)
    monkeypatch.setattr(witness, "_SEEN", {})
    monkeypatch.setattr(SO, "person_refusal", lambda u: None)
    monkeypatch.setattr(SO, "giver_refusal", lambda v, g: None)
    here = type("Here", (), {"owner_id": "acct-made-up"})()
    return SO, witness, here, "vsb-" + "a" * 10, monkeypatch, tmp_path


def test_g164_p184_an_older_standing_order_put_back_whole_opens_nothing_and_is_not_written_over(order):
    """W1 given, withdrawn, and the file from before the withdrawal put back: no order stands, the page says the record
    was not read, and giving or withdrawing one is refused with nothing written, while the platform runs with no
    setting; W2 across a restart it is seen only with the witness folder on another disk; W3 the true file back, the
    owner gives an order again; W4 a file of before the witness (no revision) still reads, and its first write starts
    one; W5 the file taken away gives no order."""
    from agentic_core.config import StoreUnavailable
    SO, witness, here, v, mp, tmp = order
    me = here.owner_id
    far = tmp / "other_disk"
    far.mkdir()
    for folder in (None, far):
        if folder is not None:
            mp.setenv(witness.SETTING, str(folder))
        SO.give(v, me, here, {}, v, 7)
        assert SO.live(v) and SO.shown(v)["standing"], "W3"
        given = SO._path(v).read_bytes()
        SO.withdraw(v, me, here, {})
        assert SO.live(v) is None and SO.shown(v)["said"] == SO.SAID_NONE
        after = SO._path(v).read_bytes()
        SO._path(v).write_bytes(given)
        for restart in ((False,) if folder is None else (False, True)):
            if restart:
                witness._SEEN.clear()
            assert SO.live(v) is None, ("W1, W2: a withdrawn order came back", folder is not None, restart)
            assert SO.shown(v)["said"] == SO.SAID_UNREAD
            for act in (lambda: SO.give(v, me, here, {}, v, 7), lambda: SO.withdraw(v, me, here, {})):
                with pytest.raises(StoreUnavailable):
                    act()
            assert SO._path(v).read_bytes() == given, "W1: a refusal wrote"
        SO._path(v).write_bytes(after)
        assert SO.shown(v)["said"] == SO.SAID_NONE, "W3"
    revision = json.loads(after)["revision"]
    old = {k: x for k, x in json.loads(after).items() if k != "revision"}
    other = "vsb-" + "b" * 10
    SO._path(other).parent.mkdir(parents=True)
    SO._path(other).write_text(json.dumps(old), encoding="utf-8")
    assert SO.shown(other)["said"] == SO.SAID_NONE and revision == 4, "W4"
    SO.give(other, me, here, {}, other, 1)
    assert json.loads(SO._path(other).read_text(encoding="utf-8"))["revision"] == 1 and SO.live(other), "W4"
    SO._path(other).unlink()
    assert SO.live(other) is None and SO.shown(other)["said"] == SO.SAID_UNREAD, "W5"


def test_g164_p184_the_route_answers_503_for_a_record_put_back(monkeypatch):
    """The act's route says the refusal (503), never a failure with no cause (500)."""
    from fastapi import HTTPException
    from agentic_core.api import org
    from agentic_core.config import StoreUnavailable
    from agentic_core.org import standing_order as SO
    monkeypatch.setattr(org, "_owner_here", lambda *a, **k: ("vsb-x", {}, "acct", None))

    def broken(*a, **k):
        raise StoreUnavailable("standing_order.json", "older than what this platform last read of it")
    monkeypatch.setattr(SO, "give", broken)
    with pytest.raises(HTTPException) as e:
        org.duties_standing_order("vsb-x", org.StandingOrderIn(given=True, typed="vsb-x"), {})
    assert e.value.status_code == 503 and "No standing order stands" in e.value.detail
