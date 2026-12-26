"""G178 (FU-3485) - the six rules no regulatory row named, drafted as rows under the Owner's standing ruling to go with the
recommendations, and not one of them confirmed or answered.

Each row is unresolved, has its release item, and its four fields are drafts whose sources are dated. The two that are not
offered say so first; the EU row says the platform is not offered in the EU today. The rows only add reasons to refuse: no
hold's answer moves, and every reason a hold was refused for before still stands. What the device row says is counted against
the privacy facts, and what the transfers row says against the release machine's own settings. Nothing connects outward."""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
EVERY = ("uk-device-storage-and-marketing", "uk-dp-transfers-abroad", "uk-equality-accessibility",
         "eu-dp-and-online-platforms")
OFF = {"uk-platform-seller-reporting": ["H25", "H38"], "uk-gifts-and-fundraising": ["H18", "H25"]}
SIX = EVERY + tuple(OFF)
FIELDS = ("intended_purpose", "customer_group", "data_classes", "decision_owner")
OFF_SAID = "not offered; the row is here so it stays switched off until advice is taken: "


def _mod(name):
    spec = importlib.util.spec_from_file_location(f"g178_{name}", ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _load(name):
    return json.loads((DOCS / name).read_text(encoding="utf-8"))


def _rows():
    return {r["id"]: r for r in _load("REGULATORY_APPLICABILITY.json")["rows"]}


def _text(name):
    return (ROOT / name).read_text(encoding="utf-8")


# ── the rows, drafted and unanswered ────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("rid", SIX)
def test_g178_each_row_is_drafted_unresolved_and_asked_for_by_its_release_item(rid):
    row = _rows()[rid]
    assert row["status"] == "unresolved" and row["professional"].strip()
    for k in FIELDS:
        assert row[k]["status"] == _mod("touch_census").DRAFTED and "owner_record" not in row[k], k
    assert "the Owner has confirmed none of it" in row["note"]
    item = [i for i in _load("BEFORE_PUBLIC_RELEASE.json")["items"] if i["what"] == row["release_item"]]
    assert len(item) == 1 and item[0]["status"] == "open" and item[0]["kind"] == "regulatory"


def test_g178_what_is_not_offered_says_so_first():
    rows = _rows()
    for rid, holds in OFF.items():
        assert rows[rid]["intended_purpose"]["value"].startswith(OFF_SAID), rid
        assert rows[rid]["customer_group"]["value"].startswith("no one: it is not offered."), rid
        assert "the Owner alone may decide" in rows[rid]["decision_owner"]["value"], rid
        assert rows[rid]["holds"] == holds and rows[rid]["every"] is False, rid
    assert rows["eu-dp-and-online-platforms"]["intended_purpose"]["value"].startswith("not offered in the EU today: ")
    assert rows["eu-dp-and-online-platforms"]["customer_group"]["value"].startswith("no one today; later, ")
    for rid in EVERY:
        assert rows[rid]["every"] is True, rid


def test_g178_each_source_is_a_dated_row_that_says_what_was_not_read():
    by_id = {s["id"]: s for s in _load("SOURCES.json")["rows"]}
    mine = {i for i, s in by_id.items() if "round G178" in str(s.get("read_by"))}
    named = {s for rid in SIX for s in _rows()[rid]["sources"]}
    assert len(mine) == 9 and mine <= named and named <= set(by_id), sorted(mine ^ named)
    for i in mine:
        s = by_id[i]
        assert s["read_on"] == "2026-12-26" and s["page_date"].strip() and s["not_read"].strip(), i
        assert s["says"].endswith("whether any of it reaches this product is a professional's answer."), i


# ── the gate: reasons added, no answer moved ────────────────────────────────────────────────────────────────────────
def test_g178_no_holds_answer_moves_and_every_old_reason_stands(monkeypatch, tmp_path):
    from agentic_core import holds as H

    def answers():
        return {h: H.hold_release_refusals([h]) for h in H.rows()}, H.core_release_refusals()
    now, core = answers()
    assert set(EVERY) <= set(H.core_rows(H.matrix_rows())) and all(any(r in w for w in core) for r in EVERY)
    reg = _load("REGULATORY_APPLICABILITY.json")
    items = {r["release_item"] for r in reg["rows"] if r["id"] in SIX}
    reg["rows"] = [r for r in reg["rows"] if r["id"] not in SIX]
    bpr = _load("BEFORE_PUBLIC_RELEASE.json")
    bpr["items"] = [i for i in bpr["items"] if i["what"] not in items]
    (tmp_path / "m.json").write_text(json.dumps(reg), encoding="utf-8")
    (tmp_path / "b.json").write_text(json.dumps(bpr), encoding="utf-8")
    monkeypatch.setattr(H, "MATRIX", tmp_path / "m.json")
    monkeypatch.setattr(H, "RELEASE_LIST", tmp_path / "b.json")
    monkeypatch.setattr(H, "MATRIX_ROWS", tuple(r for r in H.MATRIX_ROWS if r not in SIX))
    monkeypatch.setattr(H, "CORE_ROWS", tuple(r for r in H.CORE_ROWS if r not in SIX))
    old, old_core = answers()
    assert len(now) == 69 and {h for h in now if now[h]} == {h for h in old if old[h]} == set(now)
    assert core and old_core
    named = lambda rs: {rid for rid in _rows() if any(rid in w for w in rs)}      # noqa: E731
    for h in now:
        assert set(old[h]) <= set(now[h]) and named(now[h]) - named(old[h]) == set(EVERY), h
    #  a row that names its holds gates those alone: the gate says "H18's item is not signed off", by the item's hold ids
    by = {i["what"]: i["hold_ids"] for i in _load("BEFORE_PUBLIC_RELEASE.json")["items"] if "hold_ids" in i}
    for rid, holds in OFF.items():
        assert by[_rows()[rid]["release_item"]] == holds, rid


def test_g178_the_register_checks_are_red_when_a_new_row_is_taken_out():
    """The census's check names it; the gate refuses too (the test below)."""
    TC = _mod("touch_census")
    world = [_load(n) for n in ("HOLDS_REGISTER.json", "BEFORE_PUBLIC_RELEASE.json", "FOLLOWUPS.json")]
    whole = _load("REGULATORY_APPLICABILITY.json")
    assert TC.problems(whole, *world) == []
    for rid in SIX:
        bare = {**whole, "rows": [r for r in whole["rows"] if r["id"] != rid]}
        assert any(rid in p for p in TC.problems(bare, *world)), rid


def _without(monkeypatch, tmp_path, *gone):
    """The gate over a register where every row is answered and every item signed off but for `gone`, taken out of the
    register and of the release list together; the Owner's manifest stood in for as naming whatever is asked."""
    from agentic_core import holds as H
    reg, bpr, sch = (_load(n) for n in ("REGULATORY_APPLICABILITY.json", "BEFORE_PUBLIC_RELEASE.json",
                                        "SCHOLAR_REVIEW_LIST.json"))
    items = {r["release_item"] for r in reg["rows"] if r["id"] in gone}
    reg["rows"] = [{**r, "status": "resolved-by-professional"} for r in reg["rows"] if r["id"] not in gone]
    bpr["items"] = [{**i, "status": H.SIGNED_OFF} for i in bpr["items"] if i["what"] not in items]
    sch["items"] = [{**i, "status": H.SIGNED_OFF} for i in sch["items"]]
    for name, doc in (("MATRIX", reg), ("RELEASE_LIST", bpr), ("SCHOLAR_LIST", sch)):
        (tmp_path / f"{name}.json").write_text(json.dumps(doc), encoding="utf-8")
        monkeypatch.setattr(H, name, tmp_path / f"{name}.json")
    monkeypatch.setattr(H, "manifest_allows", lambda h: True)
    return H


@pytest.mark.parametrize("rid", [r["id"] for r in _load("REGULATORY_APPLICABILITY.json")["rows"]])
def test_g178_review_a_row_deleted_with_its_release_item_is_refused_by_the_gate_itself(rid, monkeypatch, tmp_path):
    """Any of the 24, the core's or not: every hold and the core are refused, and the row is named."""
    H = _without(monkeypatch, tmp_path)
    assert H.hold_release_refusals(["H41"]) == [] == H.core_release_refusals()          # whole: nothing is missing
    H = _without(monkeypatch, tmp_path, rid)
    assert [w for w in H.hold_release_refusals(["H41"]) if rid in w], rid
    assert [w for w in H.core_release_refusals() if w.startswith(f"{rid}: ")] and H.core_gate()["refused"], rid


def test_g178_review_the_gate_the_register_and_the_census_name_the_same_rows():
    from agentic_core import holds as H
    TC, rows = _mod("touch_census"), _rows()
    assert set(H.MATRIX_ROWS) == set(rows) == set(TC.RULES) and len(H.MATRIX_ROWS) == len(rows) == 24
    assert set(EVERY) <= set(H.CORE_ROWS) and not set(OFF) & set(H.CORE_ROWS)
    assert set(H.EVERY_HOLD_ROWS) == {i for i, r in rows.items() if r["every"]} <= set(H.CORE_ROWS)
    #  one copy of each row's places, the gate's; every place named is one the list has
    assert TC.ROW_PLACES is H.ROW_PLACES and TC.EVERY is H.EVERY_HOLD_ROWS
    assert set(H.ROW_PLACES) | set(H.EVERY_HOLD_ROWS) == set(rows) and set(OFF) <= set(H.ROW_PLACES)
    assert {p for ps in H.ROW_PLACES.values() for p in ps} <= set(H.PLACES)


def test_g178_review_the_equality_row_claims_no_more_than_the_page_read():
    """The one page read is about disability: no other protected characteristic is named as if it had been read."""
    said = _rows()["uk-equality-accessibility"]["intended_purpose"]["value"]
    assert "disabled people" in said and not re.search(r"\b(?:religion|sex|age|race)\b", said)


def test_g178_a_duty_a_source_does_not_settle_is_said_as_if_it_applies():
    for rid in EVERY + ("uk-platform-seller-reporting",):
        said = _rows()[rid]["decision_owner"]["value"]
        assert re.search(r"if (?:it applies|they apply|the rule applies)", said), rid


def test_g178_a_row_that_touches_every_hold_names_every_class_the_product_keeps():
    TC = _mod("touch_census")
    for rid in EVERY:
        assert set(_rows()[rid]["data_classes"]["value"]) == set(TC.DATA_CLASSES), rid


# ── what the rows say the product does, against the product ─────────────────────────────────────────────────────────
def test_g178_the_device_row_counts_what_the_pages_keep():
    kept = _load("PRIVACY_FACTS.json")["facts"]["kept_in_the_browser"]
    assert len(kept["localStorage"]) + len(kept["sessionStorage"]) == 15, "a new item: the row's note and draft say 15"
    assert "fifteen kinds of item" in _rows()["uk-device-storage-and-marketing"]["note"]
    assert kept["cookies"] == {"set_by_the_server": ["agentic_core/auth/outside_signin.py"], "written_by_a_page": []}
    assert len(kept["caches"]) == len(kept["indexedDB"]) == 1
    #  no sender of messages by email or text is in the server's code
    sender = re.compile(r"^\s*(?:import|from)\s+(?:smtplib|sendgrid|twilio|mailchimp|postmarker|resend)\b", re.M)
    assert not [p for p in (ROOT / "agentic_core").rglob("*.py") if sender.search(p.read_text(encoding="utf-8"))]


def test_g178_the_transfers_row_says_where_the_release_machine_is():
    assert re.search(r"WORKSTATION_REGION:-us-", _text("deploy/gcp/startup.sh"))
    assert "in the United States" in _rows()["uk-dp-transfers-abroad"]["intended_purpose"]["value"]


def test_g178_the_gaps_found_are_rows():
    fus = {i["id"]: i for i in _load("FOLLOWUPS.json")["items"]}
    assert any(i["severity"] == "high" and "microphone" in i["title"] and i["source"].startswith("G178")
               for i in fus.values())
    assert sum(i["source"].startswith("G178") for i in fus.values()) == 3
