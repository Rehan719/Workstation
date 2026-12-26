"""G170 (FU-3107) - the eighteen regulatory rows' drafted fields, corrected on the Owner's word of 26 Dec 2026 ("agree with
the three corrections, further research and make best recommendations for each") and still waiting for the Owner.

(1) the Law row says what a person's legal papers can hold; (2) the four money rows that are not offered say so; (3) every
row that covers accounts names who a person is and how to reach them. The class words live in one vocabulary, each with its
meaning, and a field stays derived. Each row's customers and decision owner are its own, each source named is a dated row or
a file. Nothing is confirmed and no hold's answer reads any of it. Nothing here connects outward."""
from __future__ import annotations

import copy
import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
ACCOUNTS = ("uk-osa-user-to-user", "uk-childrens-code", "uk-dp-fee", "uk-dp-dpia", "uk-dp-complaints",
            "uk-money-subscription", "uk-money-marketplace", "eu-ai-act", "eu-cyber-resilience", "uk-consumer-terms")
NOT_OFFERED = ("uk-money-custody", "uk-money-investment", "uk-money-tokenisation", "uk-money-swf")
NEW = ("identity_contact", "family", "criminal_matters")


def _mod(name):
    spec = importlib.util.spec_from_file_location(f"g170_{name}", ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


TC = _mod("touch_census")


def _load(name):
    return json.loads((DOCS / name).read_text(encoding="utf-8"))


def _rows():
    return {r["id"]: r for r in _load("REGULATORY_APPLICABILITY.json")["rows"]}


def _holds():
    return _load("HOLDS_REGISTER.json")["holds"]


# ── the three corrections ───────────────────────────────────────────────────────────────────────────────────────────
def test_g170_the_law_row_names_what_a_persons_legal_papers_can_hold():
    got = set(_rows()["uk-law-reserved"]["data_classes"]["value"])
    assert {"religious", "health", "money", "family", "criminal_matters", "identity_contact"} <= got, got


@pytest.mark.parametrize("rid", NOT_OFFERED)
def test_g170_a_money_row_that_is_not_offered_says_so_first(rid):
    row = _rows()[rid]
    assert row["intended_purpose"]["value"].startswith(
        "not offered; the row is here so it stays switched off until advice is taken: "), rid
    assert row["customer_group"]["value"].startswith("no one: it is not offered."), rid
    assert "only after a solicitor's advice" in row["decision_owner"]["value"], rid


@pytest.mark.parametrize("rid", ACCOUNTS)
def test_g170_a_row_that_covers_accounts_names_identity_and_contact(rid):
    row = _rows()[rid]
    assert "identity_contact" in row["data_classes"]["value"], rid
    lost = copy.deepcopy(row)
    lost["data_classes"]["value"].remove("identity_contact")
    assert [p for p in TC.field_problems(lost, _holds()) if "leave out identity_contact" in p], rid


def test_g170_the_check_is_red_when_the_tables_themselves_lose_a_correction(monkeypatch):
    """Rendering again cannot launder it: the draft and the register agree here, and the check is red all the same."""
    row, holds = _rows()["uk-money-subscription"], _holds()
    #  CHANGED ON PURPOSE (G182, FU-3487): the holds' own census names these classes now, so they are taken out of it too;
    #  otherwise the row would still name the class by its hold and nothing would be lost
    for h in holds:
        h["census"] = {**h["census"], "data_classes": [c for c in h["census"]["data_classes"] if c not in NEW]}
    monkeypatch.setitem(TC.ROW_PLACES, "uk-money-subscription", ())
    row.update(TC.drafted_fields(row, holds))
    assert [p for p in TC.field_problems(row, holds) if "leave out identity_contact" in p]
    law = _rows()["uk-law-reserved"]
    monkeypatch.setitem(TC.ROW_PLACES, "uk-law-reserved", ("an account",))
    law.update(TC.drafted_fields(law, holds))
    assert [p for p in TC.field_problems(law, holds) if "leave out health, money, family, criminal_matters" in p]
    monkeypatch.setitem(TC.PURPOSE, "uk-money-custody", ("holding real money for another person", "x"))
    assert "uk-money-custody: its purpose does not say it is not offered" in TC.draft_problems()


# ── the vocabulary and the derivation ───────────────────────────────────────────────────────────────────────────────
def test_g170_every_class_has_a_meaning_on_the_owners_page_and_every_place_a_reason(monkeypatch):
    page = (DOCS / "OWNER_CONFIRM_REGULATORY_FIELDS.md").read_text(encoding="utf-8")
    assert set(NEW) <= set(TC.DATA_CLASSES)
    for c in TC.DATA_CLASSES:
        assert f"- {c}: {TC.DATA_CLASS_SAID[c]}." in page, c
    assert TC.draft_problems() == []
    for place, kept in TC.PLACES.items():
        for c, why in kept.items():
            assert f"{c} ({why})" in page, (place, c)
            for f in re.findall(r"(?:agentic_core|scripts|docs)/[\w/]+\.(?:py|json|md)", why):
                assert (ROOT / f).is_file(), f
    monkeypatch.setitem(TC.PLACES["an account"], "shoe_size", "typed around")
    assert [p for p in TC.draft_problems() if "shoe_size is not a class of the vocabulary" in p]


def test_g170_the_owner_can_correct_a_row_to_the_new_classes_and_to_no_other_word():
    from agentic_core.ops import regulatory_fields as RF
    regs = list(_rows().values())
    assert RF._corrected("data_classes", ["identity_contact", "family", "criminal_matters"], regs)
    with pytest.raises(RF.Refused):
        RF._corrected("data_classes", ["shoe_size"], regs)


# ── the rest of the reading ─────────────────────────────────────────────────────────────────────────────────────────
def test_g170_each_drafted_source_is_a_dated_row_or_a_file_of_the_tree():
    src = {s["id"]: s for s in _load("SOURCES.json")["rows"]}
    seen = set()
    for name, table in (("PURPOSE", TC.PURPOSE), ("CUSTOMERS", TC.CUSTOMERS), ("DECIDES", TC.DECIDES)):
        assert set(table) == set(_rows()), name
        for rid, (value, read) in table.items():
            for part in (re.split(r"[,(]", p)[0].strip() for p in read.split(";")):
                if part.startswith("the hold"):
                    continue
                if "/" in part:
                    assert (ROOT / part).is_file(), (name, rid, part)
                    continue
                #  dated, and it says what was not read (two rows of October say it inside their own words)
                assert part in src and src[part].get("read_on"), (name, rid, part)
                assert src[part].get("not_read") or "NOT READ" in src[part]["says"], (name, rid, part)
                seen.add(part)
            assert value and value in json.dumps(_rows()[rid], ensure_ascii=False), (name, rid)
    mine = {i for i, s in src.items() if "round G170" in (s.get("read_by") or "")}
    assert len(mine) == 12 and mine <= seen, sorted(mine - seen)


def test_g170_a_role_is_said_where_a_rule_puts_a_duty_on_one_and_no_professional_is_invented():
    rows = _rows()
    fee = rows["uk-dp-fee"]
    assert "no professional" in fee["professional"] and "names no professional" in fee["decision_owner"]["value"]
    for rid, role in (("uk-osa-user-to-user", "the provider of the service"), ("uk-dp-dpia", "the data controller"),
                      ("uk-dp-complaints", "the data controller"), ("eu-ai-act", "the provider"),
                      ("eu-cyber-resilience", "the manufacturer"), ("uk-consumer-terms", "the trader"),
                      ("uk-care-intended-purpose", "clinical reviewer")):
        assert role in rows[rid]["decision_owner"]["value"], rid
    #  whom a rule reaches is not only the customers
    for rid, who in (("uk-osa-user-to-user", "who hold no account"), ("uk-childrens-code", "likely to use the service"),
                     ("uk-dp-complaints", "customer or not"), ("uk-care-intended-purpose", "often not the customer"),
                     ("uk-law-reserved", "Scotland and Northern Ireland"), ("uk-consumer-terms", "not be a consumer")):
        text = rows[rid]["customer_group"]["value"]
        assert who in text, rid


# ── drafted, never confirmed; no hold moves ─────────────────────────────────────────────────────────────────────────
def test_g170_all_the_fields_are_drafted_and_nothing_reads_as_a_confirmation():
    rows, page = _rows(), (DOCS / "OWNER_CONFIRM_REGULATORY_FIELDS.md").read_text(encoding="utf-8")
    fields = [r[k] for r in rows.values() for k in TC.PURPOSE_FIELDS]
    #  CHANGED ON PURPOSE (G178, FU-3485): six rows more, 24 by four
    assert len(fields) == 96 and {f["status"] for f in fields} == {TC.DRAFTED}
    assert not [f for f in fields if "owner_record" in f]
    assert "None is confirmed" in page and "- [x]" not in page.lower() and page == TC.confirm_md(_load(
        "REGULATORY_APPLICABILITY.json"))
    assert {r["status"] for r in rows.values()} == {"unresolved"}


def test_g170_review_the_osa_and_dpia_rows_name_what_sharing_and_reporting_keep():
    for rid in ("uk-osa-user-to-user", "uk-dp-dpia"):
        assert {"family", "criminal_matters"} <= set(_rows()[rid]["data_classes"]["value"]), rid
        assert "sharing and reporting" in TC.ROW_PLACES[rid], rid


def test_g170_review_a_duty_a_professional_must_settle_is_not_said_as_settled():
    for rid in ("uk-osa-user-to-user", "uk-money-subscription", "uk-consumer-terms", "eu-ai-act", "eu-cyber-resilience"):
        assert "if it applies" in (v := _rows()[rid]["decision_owner"]["value"]) or "if the rule applies" in v, rid


def test_g170_review_the_drafted_manifest_names_what_every_release_keeps(monkeypatch):
    """FU-3487: the draft offered for the Owner's signature took the holds' classes alone, so it left out who a person
    is, family and criminal matters though every release has accounts and the Law and Care pages."""
    from agentic_core.ivva import readiness as R
    from agentic_core import holds as H
    kept = {c for p in H.EVERY_RELEASE for c in TC.PLACES[p]}          # G182: one list, holds.py's
    assert set(R.CORE_KEEPS) == kept
    hold = {"id": "H41", "phase": R.HELD, "phase_why": "", "built": True, "gate_refuses": False, "gate_says": [],
            "open_items": {"this hold": 0, "every hold": 0}}
    d = R.manifest_draft("a" * 40, readiness={"holds": [hold]},
                         tables={"table": {"H41": {"census": {"data_classes": ["location"]}}}})
    assert d["fields_valid"] and set(d["fields"]["data_classes"]) == kept | {"location"}
    assert d["released"] == []


def test_g170_no_hold_is_released_by_the_classes_its_census_took():
    """CHANGED ON PURPOSE by G182 (FU-3487): the holds' census now says the three classes where the code keeps them (each
    with its reason and file: test_g182_), so this asks what it guarded: no hold is released, and none is touched by a row
    because of them."""
    from agentic_core import holds as H
    assert not any(H.released(h) for h in H.rows())
    assert not set(NEW) & {c for want in TC.RULES.values() for c in want}


def test_g170_the_gates_answers_are_the_same_without_the_fields(monkeypatch, tmp_path):
    from agentic_core import holds as H

    def answers():
        return {h: H.hold_release_refusals([h]) for h in H.rows()}, H.core_release_refusals()
    now = answers()
    reg = _load("REGULATORY_APPLICABILITY.json")
    for r in reg["rows"]:
        for k in TC.PURPOSE_FIELDS:
            r.pop(k)
    (tmp_path / "bare.json").write_text(json.dumps(reg), encoding="utf-8")
    monkeypatch.setattr(H, "MATRIX", tmp_path / "bare.json")
    assert answers() == now and len(now[0]) == 69
