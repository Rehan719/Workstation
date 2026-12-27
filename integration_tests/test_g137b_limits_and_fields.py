"""G137b - two Owner rulings of 2026-12-25 ("follow recommendations").

(A) FU-3049: the live pass's request limits were set for ten roles and fourteen may now run live. The total is raised
    by 14/10 (100 -> 140), its basis recorded (the Owner's ruling, the date); a persona's own 10 and its own run's stop
    at 8 are per role and stay; the limits cover the fourteen live roles, and the switch refuses when they do not.
    Request limits only: no money figure, spend cap, throttle or switch is touched.
(B) FU-3107: each regulatory row's intended purpose, customer group, data classes and decision owner are DRAFTED from
    the census and the platform's own records, each with its status "drafted, awaiting the Owner's confirmation" and its
    source; the Owner confirms or corrects each (docs/OWNER_CONFIRM_REGULATORY_FIELDS.md; agentic_core/holds.py
    confirm_field, only the Owner at their own session); the gate reads a field only once confirmed and the gate is
    the same for all 69 holds with the drafted fields as without them.

Guards (test_g137b_):
L1 the ruled total is 140 for 14 live roles, its basis the Owner's ruling of 2026-12-25; red on the old 100;
L2 the switch refuses when the limits do not cover the live roles (a fifteenth role, or the old 100);
F1 every row carries the four fields, drafted, with a source; a missing, hand-edited or self-confirmed field is red;
F2 the data classes are the census's (computed here independently); the decision owner is a role, never a name;
F3 the gate is identical for all 69 holds, and the core's gate too, with and without the drafted fields;
F4 only a confirmed field is readable by the gate; nothing in the tree is confirmed;
F5 only the Owner at their own session confirms: a model, a machine name, a service identity and an issued key are
   refused, sign-in on or off; another signed-in person is refused;
F6 the Owner's list is the rendering, one line per row with four values; FU-3107 stays open, narrowed; FU-3049 closed.
Read only: every planted defect is a copy in memory or under tmp_path."""
from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


def _mod(name: str):
    spec = importlib.util.spec_from_file_location(f"g137b_{name}", ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


TC = _mod("touch_census")


def _load(name: str):
    return json.loads((DOCS / name).read_text(encoding="utf-8"))


def _fu(fid: str) -> dict:
    return next(i for i in _load("FOLLOWUPS.json")["items"] if i["id"] == fid)


# ── L1 / L2 ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g137b_fu3049_the_limits_are_raised_by_fourteen_tenths_on_the_owners_ruling(monkeypatch):
    from scripts import tester_live as tl
    assert len(tl.live_roles()) == 14
    assert tl.RULED_TOTAL == 140 and tl.LIMITS_SET_FOR_ROLES == 14
    assert tl.RULED_PER_PERSONA == 10 and tl.OWN_RUN_STOP == 8           # per role: not set for ten roles
    assert "2026-12-25" in tl.LIMITS_BASIS and "FU-3049" in tl.LIMITS_BASIS and "14/10" in tl.LIMITS_BASIS
    assert tl.limits_cover_live_roles() == []
    assert tl.budget_reasons({"per_persona": 10, "total": 140}) == []
    assert tl.budget_reasons({"per_persona": 10, "total": 141})
    assert tl.budget_reasons({"per_persona": 11, "total": 140})
    #  the old figure is red
    monkeypatch.setattr(tl, "RULED_TOTAL", 100)
    assert tl.limits_cover_live_roles(), "the old 100 covers fourteen live roles"
    #  the request limits only: no switch, spend cap or money figure moved here
    src = (ROOT / "scripts" / "tester_live.py").read_text(encoding="utf-8")
    assert "AI_ALLOW_" + "EXTERNAL" not in src and "REAL_MONEY" not in src
    assert _fu("FU-3049")["status"] == "done"


def test_g137b_fu3049_the_switch_refuses_when_the_limits_do_not_cover_the_live_roles(monkeypatch):
    from scripts import tester_live as tl
    args = ({}, [], {}, "https://example.com", {"per_persona": 10, "total": 100})
    assert not [r for r in tl.live_reasons(*args) if "live roles at" in r]
    monkeypatch.setattr(tl, "RULED_TOTAL", 100)
    assert [r for r in tl.live_reasons(*args) if "less than 14 live roles at 10" in r]
    monkeypatch.setattr(tl, "RULED_TOTAL", 140)
    roles = tl.live_roles() + ["a-fifteenth-role"]
    monkeypatch.setattr(tl, "live_roles", lambda: roles)
    assert [r for r in tl.live_reasons(*args) if "15 live roles, and the request limits were set for 14" in r]


# ── F1 / F2 ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def _check(reg):
    return TC.problems(reg, _load("HOLDS_REGISTER.json"), _load("BEFORE_PUBLIC_RELEASE.json"), _load("FOLLOWUPS.json"))


def test_g137b_fu3107_every_row_carries_the_four_fields_drafted_with_their_source():
    reg = _load("REGULATORY_APPLICABILITY.json")
    assert TC.main(["--check"]) == 0
    assert _mod("regulatory_register").main(["--check"]) == 0
    assert len(reg["rows"]) == 24    # CHANGED ON PURPOSE (G178, FU-3485): six rules no row named were added
    for r in reg["rows"]:
        for k in ("intended_purpose", "customer_group", "data_classes", "decision_owner"):
            f = r[k]
            assert f["status"] == "drafted, awaiting the Owner's confirmation", (r["id"], k)
            assert f["source"] and f["value"], (r["id"], k)
    assert _check(reg) == []
    gone = copy.deepcopy(reg)
    del gone["rows"][3]["customer_group"]
    assert [p for p in _check(gone) if "lacks customer_group" in p]
    hand = copy.deepcopy(reg)
    hand["rows"][0]["intended_purpose"]["value"] = "a purpose typed by hand"
    assert [p for p in _check(hand) if "not the census's draft" in p]
    selfc = copy.deepcopy(reg)
    selfc["rows"][0]["decision_owner"]["status"] = "confirmed by the Owner"
    assert [p for p in _check(selfc) if "confirmed without the Owner's dated record" in p]
    odd = copy.deepcopy(reg)
    odd["rows"][1]["data_classes"]["status"] = "confirmed"
    assert [p for p in _check(odd) if "is neither" in p]


def test_g137b_fu3107_data_classes_are_the_censuss_and_the_decision_owner_is_a_role():
    reg, holds = _load("REGULATORY_APPLICABILITY.json"), _load("HOLDS_REGISTER.json")["holds"]
    by = {h["id"]: h for h in holds}
    assert len(by) == 69
    for r in reg["rows"]:
        ids = list(by) if r["every"] else r["holds"]
        want = {c for h in ids for c in (by[h].get("census") or {}).get("data_classes") or []}
        #  CHANGED ON PURPOSE by G170 (the Owner's word of 2026-12-26): the holds' classes, with those of the pages and
        #  accounts the row covers that no hold holds; never fewer, and nothing without a reason in PLACES
        beyond = {c for p in TC.places_of(r["id"]) for c in TC.PLACES[p]}
        assert set(r["data_classes"]["value"]) == want | beyond, r["id"]
        assert r["decision_owner"]["value"].startswith("the Owner"), r["id"]
        assert "adults" in r["customer_group"]["value"], r["id"]
    text = json.dumps([{k: r[k] for k in TC.PURPOSE_FIELDS} for r in reg["rows"]])
    assert "@" not in text and "claude-" not in text.lower()


# ── F3 / F4 ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def _gate(monkeypatch, tmp_path, reg, name):
    from agentic_core import holds as H
    (tmp_path / name).write_text(json.dumps(reg), encoding="utf-8")
    monkeypatch.setattr(H, "MATRIX", tmp_path / name)
    ids = sorted(H.rows(), key=lambda x: int(x[1:]))
    return ids, {h: H.hold_release_refusals([h]) for h in ids}, H.core_release_refusals()


def test_g137b_fu3107_the_gate_is_identical_for_all_69_holds_with_the_drafted_fields(monkeypatch, tmp_path):
    reg = _load("REGULATORY_APPLICABILITY.json")
    bare = copy.deepcopy(reg)
    for r in bare["rows"]:
        for k in TC.PURPOSE_FIELDS:
            r.pop(k)
    ids, with_, core_with = _gate(monkeypatch, tmp_path, reg, "with.json")
    ids2, without, core_without = _gate(monkeypatch, tmp_path, bare, "without.json")
    assert len(ids) == 69 and ids == ids2
    assert with_ == without and core_with == core_without


def test_g137b_fu3107_the_gate_reads_a_field_only_once_the_owner_confirmed_it():
    from agentic_core import holds as H
    reg = _load("REGULATORY_APPLICABILITY.json")
    assert all(H.confirmed_fields(r) == {} for r in reg["rows"]), "a drafted field is read as confirmed"
    row = copy.deepcopy(reg["rows"][0])
    row["customer_group"] = {**row["customer_group"], "status": H.FIELD_CONFIRMED}
    assert H.confirmed_fields(row) == {}, "a confirmed field without the Owner's dated record is read"
    row["customer_group"]["owner_record"] = {"kind": "the Owner's list, confirmed", "digest": "a" * 64,
                                             "on": "2026-12-26"}
    assert H.confirmed_fields(row) == {"customer_group": row["customer_group"]["value"]}
    #  nothing in the tree is confirmed: confirming is the Owner's own act
    assert "confirmed by the Owner\"" not in (DOCS / "REGULATORY_APPLICABILITY.json").read_text(encoding="utf-8")


# ── F5 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
REC = {"kind": "the Owner's list, confirmed at their own session", "digest": "b" * 64, "on": "2026-12-26"}


@pytest.mark.parametrize("signed_in", [False, True])
def test_g137b_fu3107_only_the_owner_at_their_own_session_confirms(monkeypatch, signed_in):
    from agentic_core import holds as H
    from agentic_core.auth import owner_ids
    from agentic_core.ops import immune_approvals
    monkeypatch.setattr(owner_ids, "_signed_in", lambda: signed_in)
    owner = {"user_id": "u-owner", "account_id": "u-owner", "username": "owner-person", "role": "admin"}
    monkeypatch.setattr(owner_ids, "account_id_of", lambda u: (u or {}).get("account_id"))
    monkeypatch.setattr(immune_approvals, "owner_refusal",
                        lambda u: None if (u or {}).get("account_id") == "u-owner" else "not the Owner")
    row = copy.deepcopy(_load("REGULATORY_APPLICABILITY.json")["rows"][5])
    for who in ({**owner, "username": "model"}, {**owner, "username": "ai"}, {**owner, "username": "biobus"},
                {**owner, "account_kind": "agent"}, {**owner, "account_kind": "ivva_service"}, None, "owner"):
        with pytest.raises(PermissionError):
            H.confirm_field(who, row, "customer_group", REC)
    monkeypatch.setattr(owner_ids, "request_via_key", lambda: True)
    with pytest.raises(PermissionError):
        H.confirm_field(owner, row, "customer_group", REC)
    monkeypatch.setattr(owner_ids, "request_via_key", lambda: False)
    #  review: a loop principal's role, or a request acting as one, is refused with sign-in off as well
    from agentic_core.auth import loop_principals
    with pytest.raises(PermissionError):
        H.confirm_field({**owner, "role": loop_principals.LOOP_ROLE}, row, "customer_group", REC)
    tok = loop_principals._ACTING.set({"role": "builder"})
    try:
        with pytest.raises(PermissionError):
            H.confirm_field(owner, row, "customer_group", REC)
    finally:
        loop_principals._ACTING.reset(tok)
    if signed_in:
        with pytest.raises(PermissionError, match="only the Owner"):
            H.confirm_field({**owner, "account_id": "u-other", "user_id": "u-other"}, row, "customer_group", REC)
    got = H.confirm_field(owner, row, "customer_group", REC)
    assert got["status"] == H.FIELD_CONFIRMED and got["owner_record"] == REC
    assert got["value"] == row["customer_group"]["value"]
    fixed = H.confirm_field(owner, row, "intended_purpose", REC, value="the Owner's own words")
    assert fixed["value"] == "the Owner's own words" and fixed["source"] == "the Owner's correction"
    with pytest.raises(ValueError):
        H.confirm_field(owner, row, "customer_group", {"kind": "x", "digest": "short", "on": "2026-12-26"})
    #  the confirmed field passes the census's check; a drafted one is untouched
    row["customer_group"] = got
    assert not [p for p in TC.field_problems(row, _load("HOLDS_REGISTER.json")["holds"]) if "customer_group" in p]


# ── F6 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g137b_fu3107_the_owners_list_is_the_rendering_and_the_row_stays_open():
    reg = _load("REGULATORY_APPLICABILITY.json")
    page = (DOCS / "OWNER_CONFIRM_REGULATORY_FIELDS.md").read_text(encoding="utf-8")
    assert page == TC.confirm_md(reg)
    lines = [ln for ln in page.splitlines() if ln.startswith("- [ ] **")]
    assert len(lines) == len(reg["rows"]) == 24    # CHANGED ON PURPOSE (G178)
    for r, ln in zip(reg["rows"], lines):
        assert f"**{r['id']}**" in ln and ln.count("; ") >= 3
        assert r["intended_purpose"]["value"] in ln and r["decision_owner"]["value"] in ln
    stale = TC.problems(reg, _load("HOLDS_REGISTER.json"), _load("BEFORE_PUBLIC_RELEASE.json"), None,
                        {"census": None, "matrix": None, "confirm": page.replace("adults", "people", 1)})
    assert [p for p in stale if "OWNER_CONFIRM_REGULATORY_FIELDS.md is not the rendering" in p]
    fu = _fu("FU-3107")
    assert fu["status"] == "open" and "drafted; the Owner confirms" in fu["title"]
    assert _fu("FU-3265")["status"] == "done"            # G146: the route and the page (test_g146_fu3265_)
