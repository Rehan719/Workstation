"""MQ10 (the Owner's ruling of 4 Dec 2026; G188, FU-3821) - A LOCAL SNAPSHOT IS KEPT 7 DAYS, WHETHER OR NOT A NEW ONE IS TAKEN, and a
clock set wrong does not take them all. Every store and snapshot here is made up; the clock is this file's own."""
import asyncio
import json
import os
import threading
import time

import pytest

from test_g188_older_copies import S, _put, root  # noqa: F401

HOUR = 3600 * 10 ** 9
DAY = 24 * HOUR
YEARS = 3650 * DAY


@pytest.fixture
def clock(root, monkeypatch):  # noqa: F811
    c = {"now": time.time_ns()}
    monkeypatch.setattr(S, "_now_ns", lambda: c["now"])
    monkeypatch.setattr(S, "_preview_refusal", lambda: "")
    _put(root, "memory.json", [{"id": "made-up"}])
    return c


def _snap(days, c):
    """A snapshot taken `days` ago."""
    sid = S.take(by="g188n days")["snapshot"]
    p = S.folder() / sid / S.MANIFEST
    p.write_text(json.dumps({**json.loads(p.read_text()), "taken_at_ns": int(c["now"] - days * DAY)}))
    look = json.loads((S.folder() / S.LOOK).read_text())
    look["born"].pop(sid, None)
    (S.folder() / S.LOOK).write_text(json.dumps(look))
    return sid


def _fresh(c, *days):
    """These snapshots, and no look before this one."""
    sids = [_snap(d, c) for d in days]
    (S.folder() / S.LOOK).unlink()
    return sids


def _on(c, days, every=0.5):
    """The server runs on for `days`, looking as it goes."""
    gone, end = [], c["now"] + int(days * DAY)
    while c["now"] < end:
        c["now"] += int(every * DAY)
        out = S.remove_old("made up")
        assert "why" not in out, out
        gone += out["removed"]
    return gone


def test_g188n_a_snapshot_goes_at_seven_days_though_none_is_taken(root, clock):  # noqa: F811
    from agentic_core import retention as R
    from agentic_core.ops import observations
    kept = root / "memory.json.before-restore-20260101T000000Z"
    kept.write_text("[]")
    old, six, new = _fresh(clock, 7.1, 6, 0.1)
    assert S.remove_old("made up")["removed"] == [old]
    rows = [r for r in observations.read()["rows"] if r["kind"] == "snapshots_removed"]
    assert rows and rows[-1]["snapshots"] == [old] and rows[-1]["past_their_days"] == 1 and rows[-1]["left"] == 2, rows
    out = S.listing()
    assert [r["id"] for r in out["snapshots"]] == [new, six] and out["keep_days"] == 7 and "none_said" not in out
    assert "removed 7 days after it was taken" in R.older_copies_said() and "2 local snapshot(s)" in R.older_copies_said()
    assert _on(clock, 6.5) == [six] and _on(clock, 1) == [new]
    out = S.listing()
    assert out["snapshots"] == [] and "no local snapshot is on this disk" in out["none_said"] and "a backup alone" in out["none_said"]
    #  what a restore kept beside a store is no snapshot: the days are not its rule
    assert kept.read_text() == "[]" and S.outlive_an_erasure()["beside"] == 1


def test_g188n_a_clock_set_wrong_takes_no_week_away(root, clock):  # noqa: F811
    sids = _fresh(clock, 3, 2, 1)
    assert S.remove_old("made up")["removed"] == []
    right = clock["now"]
    #  ten years on for some hours, then right again; ten years back, then right again
    for wrong in (YEARS, -YEARS):
        for h in range(5):
            clock["now"] = right + wrong + h * HOUR
            assert S.remove_old("made up")["removed"] == [], wrong
        assert "the clock moved" in S.listing()["clock_said"]
        right += 5 * HOUR
        clock["now"] = right
        assert S.remove_old("made up") == {"removed": [], "held": True, "in_use": []}
        assert _on(clock, 1.5, 0.25) == [], "each keeps its own days once the clock is right"
        right = clock["now"]
        assert sorted(S._ids()) == sorted(sids)
    assert _on(clock, 1) == [sids[0]], "and the days go on"


def test_g188n_one_dated_after_now_neither_stays_for_years_nor_makes_one_a_beat(root, clock):  # noqa: F811
    ahead, now = _fresh(clock, -3650, 0)
    assert S.remove_old("made up")["removed"] == [] and S.due() is False
    assert _on(clock, 6.5) == [] and sorted(_on(clock, 1)) == sorted([ahead, now])


def test_g188n_a_server_that_was_off_looks_for_a_day_first(root, clock):  # noqa: F811
    a, b = _fresh(clock, 2, 1)
    S.remove_old("made up")
    clock["now"] += 20 * DAY
    assert S.remove_old("made up") == {"removed": [], "held": True, "in_use": []}
    assert _on(clock, 0.5) == [] and sorted(_on(clock, 1)) == sorted([a, b])


def test_g188n_one_in_use_is_not_taken_away_under_its_reader(root, clock, monkeypatch):  # noqa: F811
    old = _fresh(clock, 8, 0)[0]
    said, whole, real = [], [], S._check_file

    def reads(p, row):
        t = threading.Thread(target=lambda: said.append(S.remove_old("made up")))
        t.start()
        t.join()
        whole.append((S.folder() / old / "files" / row["path"]).is_file())
        return real(p, row)
    monkeypatch.setattr(S, "_check_file", reads)
    assert S.verify(old)["state"] == "verified" and all(whole) and whole
    assert said[0]["removed"] == [] and said[0]["in_use"] == [old], said
    monkeypatch.setattr(S, "_check_file", real)
    #  a restore's own swap holds it too, and one that is gone is refused in words
    assert S.remove_old("made up")["removed"] == [old]
    for act in (lambda: S.verify(old), lambda: asyncio.run(S.file_restore(old, "memory.json", "made-up"))):
        with pytest.raises(S.Refused, match="no such snapshot"):
            act()
    src = open(S.__file__, encoding="utf-8").read()
    assert "with in_use(sid):\n                return _do_restore(" in src
    from agentic_core.migration import bundle
    src = open(bundle.__file__, encoding="utf-8").read()
    assert src.index('SN.in_use(prog["snapshot"])') < src.index("parts = entity_partitions(root,") < src.index("held.__exit__(")


def test_g188n_a_busy_day_does_not_take_the_weeks(root, clock):  # noqa: F811
    #  noon of a UK day, so that the hours before it are the same day
    clock["now"] = clock["now"] // DAY * DAY + 12 * HOUR
    week = _fresh(clock, 6, 5, 4, 3, 2, 1)
    many = [_snap(h / 24, clock) for h in (4, 3, 2, 1)]
    assert len(S._ids()) == S.keep_n()[0] == 7 and set(week) < set(S._ids()) and many[-1] in S._ids()


def test_g188n_halves_and_a_manifest_that_does_not_read(root, clock):  # noqa: F811
    bad, new = _fresh(clock, 0, 0)
    man = S.folder() / bad / S.MANIFEST
    man.write_text("{")
    os.utime(man, ns=(clock["now"] - 8 * DAY,) * 2)
    for name, days in ((".snp-0123456789ab.making", 2), (".snp-0123456789ac.making", 0), (".snp-0123456789ad.going", 0),
                       ("snp-0123456789ae", 2)):
        (S.folder() / name).mkdir()
        os.utime(S.folder() / name, ns=(clock["now"] - days * DAY,) * 2)
    assert S.remove_old("made up")["removed"] == [bad]
    assert sorted(p.name for p in S.folder().iterdir() if p.is_dir()) == sorted([".snp-0123456789ac.making", new])


def test_g188n_the_start_and_the_beat_both_look(root, clock, monkeypatch):  # noqa: F811
    """Neither asks the switch of the daily snapshot, which is off."""
    from agentic_core import app_mvp
    from agentic_core.organism.heartbeat import heartbeat
    monkeypatch.setattr(heartbeat, "start", lambda: None)
    monkeypatch.setattr(app_mvp, "_vitals_loop", _nothing)
    assert heartbeat.job_switch("auto_ops_snapshot") is False
    old = _fresh(clock, 8, 0)[0]
    asyncio.run(app_mvp._startup())
    assert old not in S._ids()
    old = _fresh(clock, 8)[0]
    (S.folder() / S.LOOK).write_text(json.dumps({"looked_ns": clock["now"] - 2 * HOUR, "born": {old: clock["now"] - 8 * DAY}}))
    asyncio.run(heartbeat.beat())
    assert old not in S._ids() and "snapshots_past_their_days" not in heartbeat.last_step_failures
    assert S.remove_old_on_beat() is None, "once an hour"


async def _nothing():
    return None
