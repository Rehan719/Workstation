"""G63b (merged round G63, the front-end and release-machine half; P4.5, FU-1861). The platform measured under the
release machine's caps on a round's machine with no Docker daemon: the process held in control groups (1 GiB of
memory, no swap beyond it, 0.25 of one CPU: the e2-micro's sustained share), its caps and memory read from those
groups by scripts/release_caps_measure.py, and the run kept in docs/release_caps_2026-12-22.json.

Nothing here starts a process, makes a group or reaches a network: the reader is driven over made-up control-group
files in tmp_path, and the kept record is read as committed."""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import release_caps_measure as rcm  # noqa: E402

RECORD = ROOT / "docs" / "release_caps_2026-12-22.json"
GIB = 1 << 30


def _v1(d: pathlib.Path, usage: int, peak: int, limit: int = GIB, memsw: int = GIB, oom: int = 0) -> pathlib.Path:
    d.mkdir(parents=True, exist_ok=True)
    (d / "memory.usage_in_bytes").write_text(f"{usage}\n")
    (d / "memory.max_usage_in_bytes").write_text(f"{peak}\n")
    (d / "memory.limit_in_bytes").write_text(f"{limit}\n")
    (d / "memory.memsw.limit_in_bytes").write_text(f"{memsw}\n")
    (d / "memory.oom_control").write_text(f"oom_kill_disable 0\nunder_oom 0\noom_kill {oom}\n")
    return d


def test_fu1861_the_caps_and_the_memory_are_read_from_the_process_groups_never_typed(tmp_path):
    """L1: cgroup v1 and v2 are both read: the memory now (MiB), the limit, memory and swap, the CPU share as quota over
    period, the whole run's peak and the OOM kills; an unlimited group reads None (no cap), never a number."""
    m1 = _v1(tmp_path / "v1m", usage=300 * 1048576, peak=512 * 1048576, oom=2)
    c1 = tmp_path / "v1c"
    c1.mkdir()
    (c1 / "cpu.cfs_quota_us").write_text("25000\n")
    (c1 / "cpu.cfs_period_us").write_text("100000\n")
    assert rcm._cgroup_stats(str(m1))() == 300.0
    caps = rcm.cgroup_caps(str(m1), str(c1))
    assert caps == {"read_from": "the process's control groups", "cgroup_version": 1, "memory_limit_mib": 1024.0,
                    "memory_and_swap_limit_mib": 1024.0, "cpu_share": 0.25, "memory_peak_whole_run_mib": 512.0,
                    "oom_kills": 2}, caps
    (c1 / "cpu.cfs_quota_us").write_text("50000\n")          # another share reads as itself, never a typed 0.25
    assert rcm.cgroup_caps(str(m1), str(c1))["cpu_share"] == 0.5
    #  no cap: v1's unlimited sentinel and a quota of -1 are no cap, said as None
    free = _v1(tmp_path / "free", usage=1, peak=1, limit=9223372036854771712, memsw=9223372036854771712)
    (c1 / "cpu.cfs_quota_us").write_text("-1\n")
    caps = rcm.cgroup_caps(str(free), str(c1))
    assert caps["memory_limit_mib"] is None and caps["memory_and_swap_limit_mib"] is None and caps["cpu_share"] is None
    #  v2
    m2 = tmp_path / "v2"
    m2.mkdir()
    (m2 / "memory.current").write_text(f"{200 * 1048576}\n")
    (m2 / "memory.max").write_text(f"{GIB}\n")
    (m2 / "memory.peak").write_text(f"{400 * 1048576}\n")
    (m2 / "memory.events").write_text("low 0\nhigh 0\nmax 3\noom 1\noom_kill 1\n")
    (m2 / "cpu.max").write_text("25000 100000\n")
    assert rcm._cgroup_stats(str(m2))() == 200.0
    caps = rcm.cgroup_caps(str(m2), str(m2))
    assert (caps["cgroup_version"], caps["memory_limit_mib"], caps["cpu_share"], caps["memory_peak_whole_run_mib"],
            caps["oom_kills"], caps["memory_and_swap_limit_mib"]) == (2, 1024.0, 0.25, 400.0, 1, None), caps
    (m2 / "memory.max").write_text("max\n")
    (m2 / "cpu.max").write_text("max 100000\n")
    caps = rcm.cgroup_caps(str(m2), str(m2))
    assert caps["memory_limit_mib"] is None and caps["cpu_share"] is None
    #  an unreadable group: the memory is not read (None), and the record says so rather than a figure
    assert rcm._cgroup_stats(str(tmp_path / "absent"))() is None
    rec = rcm.measure(lambda p: (200, 0.001), rcm._cgroup_stats(str(tmp_path / "absent")), None, routes=("/health",),
                      rounds=1, callers=(1,), today="2026-12-22")
    assert rec["memory_peak_mib"] is None and rec["memory_said"] == "the container's memory could not be read"


def test_fu1861_main_reads_the_groups_when_named_and_docker_otherwise(tmp_path, monkeypatch):
    """L2: --cgroup replaces docker stats as the memory reader and adds the caps to the record; without it the record is
    as before (docker stats, no caps key)."""
    m1 = _v1(tmp_path / "m", usage=250 * 1048576, peak=260 * 1048576)
    monkeypatch.setattr(rcm, "_http_get", lambda base, token=None: (lambda p: (200, 0.002)))
    monkeypatch.setattr(rcm, "_http_pacing", lambda base, token=None: (lambda: None))
    docker = []
    monkeypatch.setattr(rcm, "_docker_stats", lambda c: docker.append(c) or (lambda: 100.0))
    monkeypatch.delenv(rcm.TOKEN_ENV, raising=False)
    out = tmp_path / "r.json"
    assert rcm.main(["--base-url", "http://127.0.0.1:9", "--cgroup", str(m1), "--out", str(out), "--rounds", "1"]) == 0
    rec = json.loads(out.read_text(encoding="utf-8"))
    assert docker == [] and rec["memory_peak_mib"] == 250.0 and rec["caps"]["memory_limit_mib"] == 1024.0
    assert rec["caps"]["cpu_share"] is None            # no CPU group named: no CPU cap is claimed
    assert rcm.main(["--base-url", "http://127.0.0.1:9", "--out", str(out), "--rounds", "1"]) == 0
    rec = json.loads(out.read_text(encoding="utf-8"))
    assert docker == ["workstation"] and "caps" not in rec and rec["memory_peak_mib"] == 100.0
    assert rec["request_timeout_s"] == 30.0 and rcm.REQUEST_TIMEOUT[0] == 30.0
    assert rcm.main(["--base-url", "http://127.0.0.1:9", "--out", str(out), "--rounds", "1", "--timeout", "120"]) == 0
    assert rcm.REQUEST_TIMEOUT[0] == 120.0 and json.loads(out.read_text(encoding="utf-8"))["request_timeout_s"] == 120.0
    rcm.REQUEST_TIMEOUT[0] = 30.0
    #  the closing pacing read waits until /health answers (a left request is still worked by the server), bounded
    asked = []
    answers = iter([None, 503, 200])
    read = rcm.settled_then(lambda p: (asked.append(p) or next(answers), 0.0), lambda: {"rpm": 20})
    assert read() == {"rpm": 20} and asked == ["/health"] * 3
    asked.clear()
    assert rcm.settled_then(lambda p: (asked.append(p) or None, 0.0), lambda: None, tries=4)() is None
    assert len(asked) == 4
    asked.clear()                     # nothing was left during the run: no extra request is sent
    assert rcm.settled_then(lambda p: (asked.append(p) or 200, 0.0), lambda: {"rpm": 20}, needed=lambda: False)() \
        == {"rpm": 20} and asked == []


def test_fu1861_the_kept_run_was_held_to_the_release_machines_caps_and_says_each_figure_the_row_asked_for():
    """L3: the committed record of the run: the caps the kernel held (1 GiB, no swap beyond it, 0.25 of one CPU, cgroup
    read), every route of the instrument's list with its times or listed as not measured, the memory peak under the
    cap with no OOM kill, the refusal point said, and the gateway's pacing read apart (the release machine's default of
    20 calls a minute). It names no address, host or path."""
    raw = RECORD.read_text(encoding="utf-8")
    rec = json.loads(raw)
    caps = rec["caps"]
    assert (caps["memory_limit_mib"], caps["memory_and_swap_limit_mib"], caps["cpu_share"]) == (1024.0, 1024.0, 0.25)
    assert caps["read_from"] == "the process's control groups" and caps["oom_kills"] == 0, caps
    assert [r["route"] for r in rec["routes"]] == list(rcm.ROUTES)
    measured = {r["route"] for r in rec["routes"] if r["answered"]}
    assert {r["route"] for r in rec["not_measured"]} == set(rcm.ROUTES) - measured
    assert "/health" in measured and "/api/v1/plan/followups" in measured, rec["not_measured"]
    for r in rec["routes"]:
        assert r["seconds_min"] <= r["seconds_median"] <= r["seconds_max"], r
    assert isinstance(rec["memory_peak_mib"], (int, float)) and 0 < rec["memory_peak_mib"] <= 1024
    assert caps["memory_peak_whole_run_mib"] >= rec["memory_peak_mib"]
    assert rec["refusal"]["route"] in measured and rec["refusal"]["said"], rec["refusal"]
    assert rec["gateway_pacing"] and rec["gateway_pacing"]["rpm"] == 20 and rec["gateway_pacing_said"] is None
    assert "not part of a route's time" in rec["pacing_apart"] and rec["signed_in"] is False
    assert not re.search(r"https?://|127\.0\.0\.1|::1|/tmp|/home|/sys/fs|[A-Za-z]:\\\\", raw), "the record names a place"


def test_fu1861_the_deployment_guide_says_the_run_is_a_proxy_and_where_its_cpu_share_came_from():
    """L4: docs/DEPLOYMENT.md cites the kept record as a proxy on a round's machine (not the release machine), names
    the e2-micro's sustained share it modelled and why that makes the times an upper bound (the machine may burst), and
    states the figures as the record holds them; the production brief's part 7 keeps its done line."""
    guide = (ROOT / "docs" / "DEPLOYMENT.md").read_text(encoding="utf-8")
    i = guide.index("THE CAPPED RUN (G63b, FU-1861)")
    part = guide[i:i + 4000]
    assert "docs/release_caps_2026-12-22.json" in part and "not the release machine" in part
    assert "0.25 of one CPU" in part and "12.5%" in part and "burst" in part and "upper bound" in part
    rec = json.loads(RECORD.read_text(encoding="utf-8"))
    heavy = next(r for r in rec["routes"] if r["route"] == "/api/v1/plan/followups")
    assert f"{rec['memory_peak_mib']} MiB" in part and f"{heavy['seconds_median']} s" in part, "a figure not the record's"
    assert rec["refusal"]["said"] in part
    brief = (ROOT / "docs" / "business" / "PRODUCTION_HARDENING_BRIEF.md").read_text(encoding="utf-8")
    assert "Done looks like this: a load test of stated shape against the target machine" in brief
    assert "docs/release_caps_2026-12-22.json" in brief
