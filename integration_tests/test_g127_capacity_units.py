"""G127 (P18.17 clause 4 and P5.2 in part; G129 merged in) - CAPACITY RE-MEASURED AS AN IVVA CHECK; COST PER ENTITY AND
FAIR USE IN UNITS.

FU-3226 the IVVA check "capacity": the capped-run instrument (scripts/release_caps_measure.py) against a server of its
own held to the release machine's caps (1 GiB, 0.25 of one CPU), the first read together and alone, the ramp, the
stated bounds read against the figures; started by the Owner only (G119a's rule); nothing measured without the caps.
FU-3227 the dated record docs/capacity_2026-12-25.json: this machine's, never claimed as the release machine's.
FU-3228 an entity's cost in units: tokens and model calls by provider class from the one tally, jobs, storage bytes.
FU-3229 no pound without a dated source price a person recorded (docs/UNIT_PRICES.json, empty).
FU-3230 fair use in units: past the allowance the entity's own work falls back to the native floor, said; never billed,
never blocked outright.

Blinds (S/plan/G127.blinds.md): a pound figure without a dated source; fair-use overage billed; a figure claimed as the
release machine's - each seen red.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401
from test_g119a_ivva import iv, _start, _claim_run  # noqa: E402,F401

RECORD = ROOT / "docs" / "capacity_2026-12-25.json"


# ── made-up figures, shaped as the instrument's own record ─────────────────────────────────────────────────────
def _rec(median=0.08, slowest16=0.84, four=(55.0, 55.04), one=54.0, refused_at=None, first_status=200):
    from agentic_core.ivva import capacity as K
    steps = [{"callers": n, "statuses": [200] * n, "seconds_max": slowest16 * n / 16} for n in (1, 2, 4, 8, 16)]
    return {"routes": [{"route": K.REGISTER, "statuses": [200] * 5, "answered": 5, "seconds_median": median,
                        "seconds_max": median}],
            "refusal": {"route": K.REGISTER, "callers_tried": steps if refused_at is None else steps[:3],
                        "refused_at": refused_at},
            "first_read_together": [{"route": K.REGISTER, "statuses": [first_status] * 4,
                                     "seconds": [four[0], four[1], four[1], four[0]]}],
            "first_read_alone": [{"route": K.REGISTER, "statuses": [200], "seconds": [one]}]}


class _Proc:
    returncode = 0

    def poll(self):
        return None

    def terminate(self):
        pass

    def wait(self, timeout=None):
        return 0


def _stub_drill(monkeypatch, tmp_path, caps=None, record=None):
    """The drill around the instrument with no kernel group and no process: the groups a folder, the server a stand-in,
    the instrument's own measure() giving made-up figures."""
    from agentic_core.ivva import capacity as K
    real = K._instrument()
    held = caps or {"memory_limit_mib": 1024.0, "cpu_share": 0.25, "cgroup_version": 1, "oom_kills": 0}
    removed = []

    class Rcm:
        REQUEST_TIMEOUT = [30.0]
        cgroup_caps = staticmethod(lambda m, c: dict(held))
        _http_get = staticmethod(lambda base: (lambda path: (200, 0.01)))
        _http_pacing = staticmethod(lambda base: (lambda: None))
        pacing_between = staticmethod(real.pacing_between)
        _cgroup_stats = staticmethod(lambda d: (lambda: 300.0))

        @staticmethod
        def measure(get, stats, pacing, today=None):
            r = dict(record or _rec())
            r.update(measured_on=today or "2026-12-25", memory_peak_mib=300.0, run_seconds=1.0)
            return r
    monkeypatch.setattr(K, "_instrument", lambda: Rcm)
    monkeypatch.setattr(K, "hold_groups", lambda: (str(tmp_path), str(tmp_path), lambda: removed.append(1)))
    monkeypatch.setattr(K, "start_server", lambda *a, **k: _Proc())
    #  CHANGED ON PURPOSE (G153, FU-3435): the check also generates one made-up entity on its server; there is none here
    monkeypatch.setattr(K, "generate_entity", lambda *a: {"finished": True, "steps": [], "refused": [], "vsb_id": None})
    monkeypatch.setattr(K, "first_read_together", lambda get, route, callers=4: next(
        f for f in (record or _rec())["first_read_together" if callers == 4 else "first_read_alone"]
        if f["route"] == route) if route == K.REGISTER else {"route": route, "callers": callers,
                                                           "statuses": [200] * callers, "seconds": [7.5] * callers})
    return Rcm, removed


# ══ FU-3226: the capacity check, registered, started by the Owner, measured only under the caps ═══════════════════
def test_g127_fu3226_the_capacity_check_is_registered_e3_reuses_the_instrument_and_holds_the_release_caps():
    from agentic_core.api import swarm
    from agentic_core.ivva import capacity as K
    from agentic_core.ivva import checks as C
    from agentic_core.ivva import worker as W
    seats = {s["seat_id"] for s in swarm.catalogue() if s["tier"] == "ivva_seat"}
    for cid, cls in (("capacity", "E3"), ("entity_units", "E1")):
        spec = C.CHECKS[cid]
        assert spec["class"] == cls and spec["seat"] in seats and spec["reads"] in W.READS, (cid, spec)
    assert (K.CAP_MEMORY_BYTES, K.CAP_CPU_QUOTA_US, K.CAP_CPU_PERIOD_US) == (1 << 30, 25000, 100000)
    assert K.INSTRUMENT == "scripts/release_caps_measure.py" and K._instrument().ROUTES[-2:] == (K.PLAN, K.REGISTER)
    src = (ROOT / "agentic_core/ivva/capacity.py").read_text(encoding="utf-8")
    assert '"--host", "127.0.0.1"' in src and "0.0.0.0" not in src, "the check's server listens beyond loopback"
    for word in ("requests.post", "urlopen(", "AI_ALLOW_" + "EXTERNAL", "REAL_MONEY_ENABLED"):
        assert word not in src, word
    #  no module the server reaches imports the check (it starts a process and makes control groups)
    for p in (ROOT / "agentic_core").rglob("*.py"):
        if p.name in ("worker.py", "capacity.py"):
            continue
        assert not re.search(r"ivva\s+import\s+capacity|ivva\.capacity", p.read_text(encoding="utf-8",
                                                                                     errors="ignore")), p


def test_g127_fu3226_the_owner_starts_the_capacity_check_and_its_figures_land_on_the_run(client, iv, monkeypatch,
                                                                                         tmp_path):
    _stub_drill(monkeypatch, tmp_path)
    #  CHANGED ON PURPOSE (2026-12-26, the review of G147): the Owner has since stated a bound; this drive is the check with
    #  no word recorded, and test_g147_review_the_owners_bound_ is the check with one
    from agentic_core.ivva import capacity as K
    monkeypatch.setattr(K, "owner_bound", lambda: None)
    out = _start(client, {"kind": "check", "check": "capacity"})
    done = _claim_run(iv["jobs"])
    assert done["state"] == "done", done
    run = iv["agency"].run_of(out["run"]["id"])
    assert run["state"] == "ran" and run["class"] == "E3" and run["found"] == 0, run
    m = run["measured"]
    assert m["machine"].startswith("this machine") and "never the release machine" in m["machine"]
    assert m["caps"]["memory_limit_mib"] == 1024.0 and m["caps"]["cpu_share"] == 0.25
    acc = m["verdict"]["fu2994_accept"]
    assert acc["met"] is None and acc["bounds_held"] is True and "a person" in acc["decides"], acc
    assert "not independently verified" in run["said"]
    #  a machine never starts it (G119a's rule, read for this check too)
    monkeypatch.setenv("AUTH_ENABLED", "true")
    with pytest.raises(iv["agency"].Refused) as e:
        iv["agency"].start({"username": "lp", "user_id": "u-lp", "role": "loop", "account_kind": "loop_principal"},
                           {"kind": "check", "check": "capacity"})
    assert e.value.status == 403


def test_g127_fu3226_nothing_is_measured_without_the_caps_and_a_bound_not_held_is_a_finding(monkeypatch, tmp_path):
    from agentic_core.ivva import capacity as K
    from agentic_core.ivva import checks as C
    real_hold = K.hold_groups
    #  groups that did not hold the caps: nothing measured, said
    _stub_drill(monkeypatch, tmp_path, caps={"memory_limit_mib": None, "cpu_share": None})
    with pytest.raises(C.NotRun) as e:
        K.measure()
    assert "did not hold the release machine's caps" in str(e.value)
    #  no group can be made: nothing measured, said, never a figure without the caps
    with pytest.raises(C.NotRun) as e:
        real_hold(base=str(tmp_path / "no-cgroup-mount"))
    assert "nothing was measured" in str(e.value) and "never offered as one taken under them" in str(e.value)
    #  the bounds read against the figures
    v = K.verdict(_rec())
    assert all(v[k]["held"] is True for k in K.BOUNDS) and v["fu2994_accept"]["bounds_held"] is True, v
    for bad, key in ((_rec(median=3.0), "kept_copy"), (_rec(slowest16=12.0), "together"),
                     (_rec(refused_at=4), "together"), (_rec(four=(20.0, 50.0)), "one_computation"),
                     (_rec(one=20.0), "four_within_twice_one"), (_rec(four=(125.0, 126.0), one=125.0), "first_read")):
        vb = K.verdict(bad)
        assert vb[key]["held"] is False and vb["fu2994_accept"]["met"] is False, (key, vb[key])
        assert key in vb["fu2994_accept"]["says"] and "stays open" in vb["fu2994_accept"]["says"]
        f = K.findings_of(vb)
        assert any(key in x["title"] for x in f) and all("never the release machine" in x["detail"] for x in f), f
    #  FU-3131's slow first read is reported, never hidden, and never filed again while its row is open
    v = K.verdict(_rec(four=(55.0, 55.04), one=54.0))
    assert v["first_read"]["figure"] == 55.04 and "FU-3131" in v["first_read"]["fu3131"] and not K.findings_of(v)


# ══ FU-3227: this machine's figures, never the release machine's ══════════════════════════════════════════════════
def test_g127_fu3227_no_figure_is_claimed_as_the_release_machines(monkeypatch, tmp_path):
    from agentic_core.ivva import capacity as K
    from agentic_core.ivva import checks as C
    _stub_drill(monkeypatch, tmp_path)
    rec = K.measure(today="2026-12-25")
    assert K.label_problems(rec) == [] and rec["release_machine"] == K.RELEASE_MACHINE
    for k, v in (("machine", "the release machine (an e2-micro)"), ("machine", "this machine"),
                 ("release_machine", "measured"), ("release_machine_figures", {"x": 1})):
        assert K.label_problems({**rec, k: v}), (k, v)
    #  a run whose label would claim the release machine is never returned as a measure
    monkeypatch.setattr(K, "THIS_MACHINE", "the release machine: measured there")
    with pytest.raises(C.NotRun):
        K.measure()


def test_g127_fu3227_the_dated_record_kept_in_docs_is_this_machines_under_the_caps():
    from agentic_core.ivva import capacity as K
    rec = json.loads(RECORD.read_text(encoding="utf-8"))
    assert rec["measured_on"] == "2026-12-25" and K.label_problems(rec) == [], K.label_problems(rec)
    assert rec["machine"] == K.THIS_MACHINE and rec["release_machine"] == K.RELEASE_MACHINE
    caps = rec["caps"]
    assert (caps["memory_limit_mib"], caps["cpu_share"], caps["oom_kills"]) == (1024.0, 0.25, 0), caps
    assert re.fullmatch(r"[0-9a-f]{40}", rec["commit"] or ""), "the record names no commit"
    assert {r["route"] for r in rec["routes"]} >= {K.PLAN, K.REGISTER, "/health"}
    assert {f["route"] for f in rec["first_read_together"]} == {K.PLAN, K.REGISTER}
    assert rec["verdict"] == K.verdict(rec), "the record's verdict is not its figures'"
    dep = (ROOT / "docs" / "DEPLOYMENT.md").read_text(encoding="utf-8")
    part = dep[dep.index("CAPACITY AS AN IVVA CHECK"):][:3000]
    assert "docs/capacity_2026-12-25.json" in part and "never the release machine" in part and "FU-3131" in part
    for other in sorted((ROOT / "docs").glob("capacity_*.json")):
        assert K.label_problems(json.loads(other.read_text(encoding="utf-8"))) == [], other


# ══ FU-3228, FU-3229: an entity's cost in units; no pound without a dated source ═════════════════════════════════
@pytest.fixture
def tally(monkeypatch, tmp_path):
    from agentic_core.economy import usage as U
    store = tmp_path / "g127_tally.json"
    monkeypatch.setattr(U, "_path", lambda: store)
    return store


def _pieces(n, served_by, external, tokens):
    return [{"served_by": served_by, "is_external": external, "tokens": tokens, "entity": None, "at": time.time()}] * n


def test_g127_fu3228_an_entitys_cost_is_in_units_by_provider_class_with_jobs_and_bytes(tally, monkeypatch):
    from agentic_core.economy import units as UN
    from agentic_core.economy import usage as U
    from agentic_core.organism import jobs as J
    vid, m = "vsb-g127-a", U.month_of()
    U.add("g127-x", vid, _pieces(3, "native", False, 10))
    U.add("g127-x", vid, _pieces(2, "local", False, 40))
    U.add("g127-x", vid, _pieces(4, "anthropic", True, 1000))
    U.add("g127-y", vid, _pieces(1, "anthropic", True, None))                  # no count reported
    now = J.iso(J.utc_now())
    rows = [{"row": "enqueue", "job": f"job-g127-{i}", "at": now, "kind": "entity.commission",
             "payload": {"vsb_id": v}} for i, v in enumerate((vid, vid, "vsb-g127-other"))]
    monkeypatch.setattr(J, "read_rows", lambda past_cap=False: rows)
    c = UN.cost_of(vid, m, storage=False)
    w = c["model_work"]
    assert w["model_calls_by_provider_class"] == {UN.FLOOR: {"calls": 3, "tokens": 30},
                                                  UN.LOCAL: {"calls": 2, "tokens": 80},
                                                  UN.OUTSIDE: {"calls": 5, "tokens": 4000}}, w
    assert (w["model_calls"], w["model_tokens"], w["outside_model_calls"], w["outside_calls_uncounted"]) == (10, 4110,
                                                                                                           5, 1)
    assert c["jobs"] == 2 and c["storage_bytes"] == U.NOT_READ
    assert c["money"]["pounds_total"] is None and c["money"]["said"] == UN.NO_POUND
    assert not re.search(r"£|\bGBP\b|pence", json.dumps({k: v for k, v in c.items() if k not in ("money", "in")}))
    #  an unreadable tally is not read, never 0; a store that cannot be read gives no job count, never 0
    tally.write_text("{", encoding="utf-8")
    monkeypatch.setattr(J, "read_rows", lambda past_cap=False: (_ for _ in ()).throw(OSError("x")))
    c2 = UN.cost_of(vid, m, storage=False)
    assert c2["model_work"] == U.NOT_READ and "not read as 0" in c2["model_work_said"] and c2["jobs"] == U.NOT_READ


def test_g127_fu3228_storage_is_the_entitys_own_bytes(monkeypatch, tmp_path):
    from agentic_core import config
    from agentic_core.economy import units as UN
    root = tmp_path / "data"
    (root / "vsbs").mkdir(parents=True)
    (root / "vsbs" / "vsb-g127-s.json").write_bytes(b"x" * 100)
    (root / "vsbs" / "vsb-g127-t.json").write_bytes(b"y" * 7)
    (root / "org" / "vsb-g127-s").mkdir(parents=True)
    (root / "org" / "vsb-g127-s" / "design.json").write_bytes(b"z" * 23)
    monkeypatch.setattr(config, "data_path", lambda *p: root.joinpath(*p))
    assert UN.storage_bytes("vsb-g127-s") == 123 and UN.storage_bytes("vsb-g127-t") == 7
    assert UN.storage_bytes("../etc") == UN.U.NOT_READ


def test_g127_fu3229_no_pound_figure_without_a_dated_source_a_person_recorded(tmp_path):
    from agentic_core.economy import units as UN
    doc = json.loads(UN.PRICES.read_text(encoding="utf-8"))
    assert doc["schema"] == UN.PRICES_SCHEMA and doc["prices"] == [], "a price was recorded without a person's word"
    assert UN.read_prices()["said"] == UN.NO_POUND
    good = {"unit": "storage_bytes", "pence_per_million": 2, "source": "a made-up price list", "read_on": "2026-12-01",
            "recorded_by": "the Owner"}
    units = {"storage_bytes": 5000000, "model_tokens": 10 ** 6}
    p = tmp_path / "prices.json"

    def priced(rows):
        p.write_text(json.dumps({"schema": UN.PRICES_SCHEMA, "prices": rows}), encoding="utf-8")
        return UN.priced(units, UN.read_prices(p))
    ok = priced([good])
    assert ok["pounds"] == [{"unit": "storage_bytes", "of": 5000000, "pounds": "0.10", "source": "a made-up price list",
                             "read_on": "2026-12-01", "recorded_by": "a person"}] and ok["pounds_total"] == "0.10"
    for k, v in (("read_on", None), ("read_on", "December 2026"), ("read_on", "2999-01-01"), ("source", ""),
                 ("source", None), ("recorded_by", "IVVA"), ("recorded_by", "an AI seat"), ("recorded_by", ""),
                 ("pence_per_million", 1.5), ("unit", "pounds")):
        got = priced([{**good, k: v}])
        assert got["pounds"] == [] and got["pounds_total"] is None and got["said"] == UN.NO_POUND, (k, v, got)
        assert got["refused_prices"] and got["refused_prices"][0]["why"], (k, v)
    #  a row is read again at pricing: one handed in past the reader still gives no pound
    assert UN.priced(units, {"prices": [{**good, "read_on": None}], "refused": []})["pounds"] == []


# ══ FU-3230: fair use in units: the native floor, never billed, never blocked ══════════════════════════════════════
@pytest.fixture
def v2(monkeypatch):
    """The outside-model switch on in this test only, and terms that carry an allowance (v2's) with room in money."""
    from agentic_core.ai.native import model_resource as _mr
    from agentic_core.economy import price_catalogue as _pc
    monkeypatch.setattr(_mr, "external_allowed", lambda: True)
    terms = {"v": "v2-g127"}
    monkeypatch.setattr(_pc, "terms_of", lambda vid, at=None: {"version": terms["v"], "source": "made up",
                                                               "says": "made up"})
    monkeypatch.setattr(_pc, "version", lambda v: v)
    monkeypatch.setattr(_pc, "allowance", lambda v: {"limit_micro_usd": 10 ** 15} if v == "v2-g127" else None)
    return terms


def test_g127_fu3230_past_the_allowance_its_own_work_falls_back_to_the_native_floor_never_billed(tally, v2):
    from agentic_core.economy import units as UN
    from agentic_core.economy import usage as U
    vid, m = "vsb-g127-f", U.month_of()
    U.add("g127-x", vid, _pieces(UN.ALLOWANCE["outside_model_calls"] - 1, "anthropic", True, 10))
    with U.entity_work(vid):
        assert U.ceiling("g127_own_work") is None, "kept within the allowance"
    f = UN.fair_use(vid, m)
    assert f["falls_back"] is False and f["billed"] == UN.BILLED and f["blocked"] is False
    U.add("g127-x", vid, _pieces(1, "anthropic", True, 10))
    with U.entity_work(vid):
        kept = U.ceiling("g127_own_work")
        assert U.ceiling("law_analyst") is None, "a Domain call was routed by fair use"
    assert kept and kept["kept"] is True and kept["falls_back_to"] == UN.FLOOR == "native floor", kept
    assert kept["why"].startswith("this entity's included outside-model work") and "is not stopped" in kept["why"]
    assert "Nothing is charged and nothing is owed" in kept["why"] and kept["billed"] == UN.BILLED
    f = UN.fair_use(vid, m)
    assert (f["falls_back"], f["falls_back_to"], f["blocked"], f["over"]) == (True, UN.FLOOR, False,
                                                                              ["outside_model_calls"]), f
    assert f["billed"] == UN.BILLED and "no overage and no bill" in f["billed"] and "UNRULED" in f["allowance_is"]
    #  tokens too: one call past the token allowance
    U.add("g127-x", "vsb-g127-t", _pieces(1, "anthropic", True, UN.ALLOWANCE["outside_model_tokens"]))
    assert UN.fair_use("vsb-g127-t", m)["over"] == ["outside_model_tokens"]
    #  the floor's and the local model's own work never counts against it
    U.add("g127-x", "vsb-g127-n", _pieces(500, "native", False, 10 ** 4))
    assert UN.fair_use("vsb-g127-n", m)["falls_back"] is False
    #  the usage read tells the entity's owner why, in words
    u = U.usage_of(vid)
    assert u["fair_use"]["says"] == f["says"] and u["fair_use"]["billed"] == UN.BILLED
    #  an unreadable tally: the native floor, said; never billed
    tally.write_text("{", encoding="utf-8")
    fu = UN.fair_use(vid, m)
    assert fu["falls_back_to"] == UN.FLOOR and fu["says"] == UN.UNREAD_SAID.format(month=m) and fu["blocked"] is False


def test_g127_fu3230_terms_with_no_allowance_are_measured_never_routed_and_nothing_bills(tally, v2):
    from agentic_core.economy import units as UN
    from agentic_core.economy import usage as U
    v2["v"] = "v1-g127"
    vid = "vsb-g127-v1"
    U.add("g127-x", vid, _pieces(UN.ALLOWANCE["outside_model_calls"] + 5, "anthropic", True, 10))
    with U.entity_work(vid):
        assert U.ceiling("g127_own_work") is None, "fair use routed terms the Owner ruled carry no allowance"
    f = UN.fair_use(vid)
    assert f["applies"] is False and f["falls_back"] is False and f["billed"] == UN.BILLED
    #  nothing here charges, bills, invoices or pays: no money module, no switch set
    for rel in ("agentic_core/economy/units.py", "agentic_core/economy/usage.py"):
        src = (ROOT / rel).read_text(encoding="utf-8")
        tree_imports = set(re.findall(r"^\s*(?:from|import)\s+([\w.]+)", src, re.M))
        assert not {i for i in tree_imports if re.search(r"stripe|payment|ledger|invoice|billing|checkout", i)}, rel
        assert not re.search(r"setenv|os\.environ\[[^]]+\]\s*=|REAL_MONEY_ENABLED\s*=", src), rel
    #  the gateway keeps a kept call on the platform with the ceiling's own words (W1784's one check)
    gw = (ROOT / "agentic_core/ai/gateway.py").read_text(encoding="utf-8")
    assert '_dc899.kept_here((_ceil1784 or {}).get("why"))' in gw and "_usage1784.ceiling(agent)" in gw


# ══ the entity_units IVVA check, started by the Owner ══════════════════════════════════════════════════════════════
def test_g127_fu3228_the_entity_units_check_runs_for_the_owner_and_finds_a_pound_without_its_source(client, iv, tally,
                                                                                                   monkeypatch,
                                                                                                   tmp_path):
    from agentic_core.economy import units as UN
    from agentic_core.economy import usage as U
    from agentic_core.ivva import worker as W
    U.add("g127-x", "vsb-g127-e", _pieces(2, "anthropic", True, 100))
    out = _start(client, {"kind": "check", "check": "entity_units"})
    done = _claim_run(iv["jobs"])
    assert done["state"] == "done", done
    run = iv["agency"].run_of(out["run"]["id"])
    assert run["state"] == "ran" and run["found"] == 0, run
    m = run["measured"]
    e = [k for k in m["kept"] if k["vsb_id"] == "vsb-g127-e"][0]
    assert e["model_work"]["outside_model_calls"] == 2 and e["pounds"] is None and m["in"] == "units"
    assert e["fair_use"]["billed"] == UN.BILLED and e["fair_use"]["blocked"] is False
    #  a price with no date would give a pound: a finding (read directly, nothing filed)
    docs = tmp_path / "r" / "docs"
    docs.mkdir(parents=True)
    (docs / "UNIT_PRICES.json").write_text(json.dumps({"schema": UN.PRICES_SCHEMA, "prices": [
        {"unit": "model_tokens", "pence_per_million": 9, "source": "made up", "recorded_by": "the Owner"}]}),
        encoding="utf-8")
    got = W.entity_units(tmp_path / "r")
    assert any("gives no pound" in f["title"] for f in got["findings"]), got["findings"]


def _closed_only_by_a_persons_word(rows):
    """FU-2994 and FU-3131 are open, or closed with the Owner's bound on record and named in each close note."""
    from agentic_core.ivva import capacity as K
    word = K.owner_bound()
    return all(rows[i]["status"] == "open" or (word is not None and word["said"] in rows[i]["close_note"])
               for i in ("FU-2994", "FU-3131"))


# ══ the registers ═════════════════════════════════════════════════════════════════════════════════════════════════
def test_g127_the_registers_hold_the_round():
    fu = {r["id"]: r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    for i in range(3226, 3232):                     # FU-6600..6605, numbered at the landing (W3473)
        assert f"FU-{i}" in fu, i
    assert fu["FU-3231"]["owner_gated"] is True, "the allowance's figures are the Owner's to rule"
    #  CHANGED ON PURPOSE (2026-12-26, the review of G147): both rows closed by the Owner's recorded bound (FU-3434)
    assert "G127" in fu["FU-2994"]["note"], "FU-2994's note does not carry G127"
    assert _closed_only_by_a_persons_word(fu)
    prot = (ROOT / "docs/PROTECTED_PATHS.json").read_text(encoding="utf-8")
    assert "agentic_core/economy/units.py" in prot and "docs/UNIT_PRICES.json" in prot
    dep = (ROOT / "docs/DEPLOYMENT.md").read_text(encoding="utf-8")
    assert "python -m agentic_core.ivva.capacity" in dep and "docs/UNIT_PRICES.json" in dep


# ══ G127 review 2 ═════════════════════════════════════════════════════════════════════════════════════════════════
def test_g127r2_fu2994_is_never_judged_met_by_the_bounds_g127_stated_itself():
    """FU-2994's ACCEPT asks for "a stated bound" and names none: every bound G127 stated holding does not make the
    row's ACCEPT met (the builder does not grade its own target). The verdict, the kept record, the row's note and
    DEPLOYMENT.md say it stays open with FU-3131 until a person states the bound."""
    from agentic_core.ivva import capacity as K
    v = K.verdict(_rec())
    acc = v["fu2994_accept"]
    assert acc["bounds_held"] is True and acc["met"] is not True, acc
    assert "names none" in acc["says"] and "stays open with FU-3131" in acc["says"], acc
    rec = json.loads(RECORD.read_text(encoding="utf-8"))
    assert rec["verdict"]["fu2994_accept"]["met"] is not True, rec["verdict"]["fu2994_accept"]
    rows = {r["id"]: r for r in json.loads((ROOT / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    #  CHANGED ON PURPOSE (2026-12-26, the review of G147): closed since, by a person's recorded word and never by G127's
    #  own bounds; without that word on record neither may read closed
    assert _closed_only_by_a_persons_word(rows)
    shut = {i: {"status": "done", "close_note": "every bound G127 stated held"} for i in ("FU-2994", "FU-3131")}
    assert not _closed_only_by_a_persons_word(shut)
    for text in (rows["FU-2994"]["note"], (ROOT / "docs" / "DEPLOYMENT.md").read_text(encoding="utf-8")):
        assert not re.search(r"ACCEPT is met|fu2994_accept: met|landing may close it", text)


def test_g127r2_the_measured_server_runs_with_every_owner_switch_off(monkeypatch, tmp_path):
    """The capacity check's server is "the floor only, nothing outward" whatever the Owner's shell holds: every one of
    the Owner's switches is set off in its environment (a .env cannot override a value already set)."""
    from agentic_core.ivva import capacity as K
    from agentic_core.sandbox import contain
    for k in ("AI_ALLOW_EXTERNAL", "REAL_MONEY_ENABLED", "MCP_CLIENT", "PEER_OUTBOUND", "AUTH_ENABLED"):
        monkeypatch.setenv(k, "true")
    env = K.server_env(tmp_path)
    assert all(env.get(k) == "false" for k in contain.SWITCHES), {k: env.get(k) for k in contain.SWITCHES}
    assert env["AI_DISABLE_LOCAL"] == "1" and env["DATA_DIR"] == str(tmp_path)
