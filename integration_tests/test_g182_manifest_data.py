"""G182 (FU-3487) - a release manifest says every kind of personal data the release keeps, or it names nothing.

The holds' census says identity_contact, family and criminal_matters where the hold's own code keeps them; the gate, the
Owner's writer, IVVA's draft and the audit's gate E ask one check (holds.manifest_data_refusals). It only refuses. Every
manifest here is made up in the test, signed (where one is) by the test's throwaway key; nothing is written to a store of
the Owner's and nothing connects outward."""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NEW = ("identity_contact", "family", "criminal_matters")

#  what each hold's code writes, as its own source has it: the class, the file and the words
KEEPS = {
    "identity_contact": {
        "H04": ("religious_domain/circle.py", '"educator": user["username"]'),
        "H05": ("religious_domain/circle_extras/pinned.py", '"educator": user["username"]'),
        "H06": ("religious_domain/circle_extras/competitions.py", '"organiser": user["username"]'),
        "H07": ("api/wellbeing.py", 'e["shared_with"] = to'),
        "H08": ("religious_domain/consent.py", 'own = str(user["username"])'),
        "H10": ("auth/outside_signin.py", '"account": acct["username"]'),
        "H11": ("religious_domain/circle.py", '"account": target["username"]'),
        "H12": ("religious_domain/circle_extras/board.py", '"username": entry.get("learner")'),
        "H14": ("religious_domain/community/scholar_questions.py", '"asker": user["username"]'),
        "H15": ("religious_domain/teaching_sessions.py", '"teacher": user["username"]'),
        "H16": ("religious_domain/immersive/palace.py", '"owner_id": str(who["username"])'),
        "H17": ("auth/review_accounts.py", '"guardian": guardian["username"]'),
        "H21": ("religious_domain/circle_extras/spot_checks.py", '"learner": user["username"]'),
        "H22": ("religious_domain/ask_scholar/answers.py", "the asker (name and id)"),
        "H24": ("auth/review_accounts.py", '"display_name"'),
        "H25": ("economy/owner_payments.py", '"owner": owner'),
        "H26": ("api/people.py", '"person": ("kind", "label", "account_id"'),
        "H28": ("religious_domain/circle.py", '"educator": user["username"]'),
        "H29": ("religious_domain/memorisation_extras/plans.py", 'rec["owner_id"] = owner'),
        "H31": ("economy/price_choices.py", '"by": str(by or "")'),
        "H32": ("religious_domain/circle_extras/pinned.py", '"educator": user["username"]'),
        "H35": ("religious_domain/authored_lessons/store.py", '"author": user["username"]'),
        "H37": ("religious_domain/authored_lessons/completion.py", '"owner_id": user["username"]'),
        "H38": ("api/marketplace.py", '"user_id": req.user_id'),
        "H44": ("org/comms.py", '"author_label": here.label(me)'),
        "H55": ("religious_domain/institutions.py", '"administrator": acct["username"]'),
        "H58": ("religious_domain/moderation.py", '"reporter": by["username"]'),
        "H59": ("religious_domain/moderation.py", '"account": acct["username"]'),
        "H60": ("religious_domain/translations.py", '"by": user["username"]'),
        "H62": ("religious_domain/api.py", "the record is kept under the username"),
        "H63": ("auth/teacher_vetting.py", '"account": acct["username"]'),
        "H64": ("religious_domain/community/boards.py", '"author": user["username"]'),
        "H65": ("religious_domain/community/events.py", '"address": addr'),
        "H66": ("api/centre_acts.py", '"decided_by": str(acct.get("username")'),
        "H67": ("org/comms.py", '"author_label": here.label(me)'),
        "H69": ("science/gmp_signoff.py", '{"name": name, "role": role'),
    },
    "family": {
        "H17": ("auth/child_accounts.py", 'c["guardian"]'),
        "H24": ("auth/review_accounts.py", '"guardian": guardian["username"]'),
        "H64": ("religious_domain/community/boards.py", "marriage|nikah|divorce"),
    },
    "criminal_matters": {
        "H24": ("auth/child_accounts.py", '"text": text[:TELL_MOST]'),
        "H58": ("religious_domain/moderation.py", '"harassment", "hate"'),
        "H59": ("religious_domain/moderation.py", '"harassment", "hate"'),
    },
}


@pytest.fixture()
def H():
    from agentic_core import holds
    return holds


def _table():
    return {h["id"]: h for h in json.loads((ROOT / "docs/HOLDS_REGISTER.json").read_text(encoding="utf-8"))["holds"]}


def _whole(H, *named):
    t = _table()
    return {"holds": list(named), "data_classes": sorted(set(H.RELEASE_KEEPS).union(
        *[t[h]["census"]["data_classes"] for h in named if h in t]))}


def _script(name):
    spec = importlib.util.spec_from_file_location(f"g182_{name}", ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ── (1) the census ───────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("cls", NEW)
def test_g182_a_holds_census_says_the_class_exactly_where_its_code_keeps_it(cls):
    t = _table()
    assert {h for h, r in t.items() if cls in r["census"]["data_classes"]} == set(KEEPS[cls])
    for hid, (rel, words) in KEEPS[cls].items():
        why = t[hid]["census"]["why"][cls]
        assert f"(agentic_core/{rel})" in why, (hid, why)
        assert words in (ROOT / "agentic_core" / rel).read_text(encoding="utf-8"), (hid, rel, words)


def test_g182_a_class_without_its_reason_is_red():
    tc = _script("touch_census")
    holds = list(_table().values())
    assert tc.hold_problems(holds) == []
    del next(h for h in holds if h["id"] == "H17")["census"]["why"]["family"]
    assert "H17: family without its reason" in tc.hold_problems(holds)


# ── (2) the gate ─────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g182_every_class_left_out_is_named_with_who_keeps_it(H):
    for hid in H.rows():
        f = _whole(H, hid)
        assert H.manifest_data_refusals(f) == [], hid
        for c in f["data_classes"]:
            got = H.manifest_data_refusals({**f, "data_classes": [x for x in f["data_classes"] if x != c]})
            assert len(got) == 1 and c in got[0], (hid, c, got)
            assert ("every release" in got[0]) == (c in H.RELEASE_KEEPS), got
            assert (hid in got[0]) == (c in _table()[hid]["census"]["data_classes"]), got
    f = _whole(H, "H52")
    assert "location" in f["data_classes"] and "location" not in H.RELEASE_KEEPS
    #  the un-held core alone keeps what every release keeps
    assert H.manifest_data_refusals({"holds": [H.CORE_SCOPE], "data_classes": list(H.RELEASE_KEEPS)}) == []
    assert H.manifest_data_refusals({"holds": [H.CORE_SCOPE], "data_classes": []})
    #  naming more than is kept refuses nothing
    assert H.manifest_data_refusals({"holds": ["H41"], "data_classes": list(H.DATA_CLASSES)}) == []


def test_g182_an_unknown_class_is_refused_by_name(H):
    f = _whole(H, "H41")
    got = H.manifest_data_refusals({**f, "data_classes": f["data_classes"] + ["shoe_size"]})
    assert got == [H.DATA_UNKNOWN.format(cls="shoe_size")]


def test_g182_a_hold_with_no_census_or_an_unreadable_one_is_refused(H, monkeypatch, tmp_path):
    f = {"holds": ["H41"], "data_classes": list(H.DATA_CLASSES)}
    for bad in (None, {}, {"data_classes": "religious"}, {"data_classes": ["shoe_size"]}, {"data_classes": [["a"]]}):
        t = _table()
        t["H41"]["census"] = bad
        monkeypatch.setattr(H, "rows", lambda t=t: t)
        assert H.manifest_data_refusals(f) == [H.DATA_NO_CENSUS.format(hid="H41")], bad
    monkeypatch.setattr(H, "rows", lambda: {})                       # a hold the register does not hold
    assert H.manifest_data_refusals(f) == [H.DATA_NO_CENSUS.format(hid="H41")]
    monkeypatch.undo()
    (tmp_path / "reg.json").write_text("[", encoding="utf-8")
    monkeypatch.setattr(H, "REGISTER", tmp_path / "reg.json")
    assert H.manifest_data_refusals(f) == [H.DATA_UNREAD]
    for odd in (None, {}, {"holds": ["H41"]}, {"holds": "H41", "data_classes": []}):
        assert H.manifest_data_refusals(odd), odd


def test_g182_a_signed_manifest_that_leaves_a_class_out_names_nothing_and_opens_no_exit(H, monkeypatch, tmp_path):
    from integration_tests import test_mvp_spine as S
    _H, _root, t = S._w2808_setup(monkeypatch, tmp_path)
    short = [c for c in H.DATA_CLASSES if c != "family"]
    over = {"jurisdictions": ["UK"], "configurations": ["w2808-config"]}
    t["write"]("doc", [])
    t["write"]("man", [S._w2808_manifest(H, ["H41"], **over)])
    assert H.manifest_allows("H41") is True and H.exit_manifest() and H.manifest_state()["data_refusals"] == []
    t["write"]("man", [S._w2808_manifest(H, ["H41"], data_classes=short, **over)])
    st = H.manifest_state()
    assert st["readable"] is True and st["allows"] == [] and st["named"] == ["H41"]
    assert st["data_refusals"] == [H.DATA_LEFT_OUT.format(cls="family", who="every release")] and "family" in st["said"]
    assert H.manifest_allows("H41") is False and H.released("H41") is False and H.exit_manifest() is None
    assert list(H.gate_exits()["rows"]) == []
    #  an older short record never makes the store unreadable: a whole one after it is read
    t["write"]("man", [S._w2808_manifest(H, ["H41"], data_classes=short, **over), S._w2808_manifest(H, ["H41"], **over)])
    assert H.manifest_allows("H41") is True


def test_g182_the_owners_writer_refuses_a_short_or_unknown_list_and_writes_nothing(H, monkeypatch, tmp_path):
    from agentic_core import owner_records as O
    monkeypatch.setattr(H, "manifest_path", lambda: tmp_path / "m.json")
    monkeypatch.setattr(H, "document_path", lambda: tmp_path / "d.json")
    f = {"commit": "a" * 40, "configurations": ["g182"], "audience": "public", "jurisdictions": ["UK"],
         "integrations": [], "documents": [], **_whole(H, "H17")}
    assert O._manifest_subject("release", f)["manifest_hash"] == H.manifest_hash(f)
    for classes, said in (([c for c in f["data_classes"] if c != "criminal_matters"], "criminal_matters"),
                          (f["data_classes"] + ["shoe_size"], "shoe_size")):
        with pytest.raises(O.Refused, match=said):
            O._manifest_subject("release", {**f, "data_classes": classes})
    assert not list(tmp_path.iterdir())


def test_g182_the_audits_gate_e_says_it_too(H):
    ag = _script("audit_gates")
    f = {**_whole(H, "H41"), "configurations": []}
    said = H.DATA_LEFT_OUT.format(cls="family", who="every release")
    assert said not in ag.gate_e({"configurations": {}}, {}, None, f)["reasons"]
    f["data_classes"].remove("family")
    assert said in ag.gate_e({"configurations": {}}, {}, None, f)["reasons"]


# ── (4) one source ───────────────────────────────────────────────────────────────────────────────────────────────────
def test_g182_the_words_and_the_places_have_one_source(H):
    from agentic_core.ivva import readiness as R
    tc = _script("touch_census")
    assert tc.PLACES is H.PLACES and tc.DATA_CLASS_SAID is H.DATA_CLASS_SAID and R.CORE_KEEPS is H.RELEASE_KEEPS
    assert set(H.EVERY_RELEASE) < set(H.PLACES)
    #  the pages said to answer whichever hold is released ask no hold
    for rel in ("law", "care", "religion"):
        src = (ROOT / "agentic_core" / "api" / f"{rel}.py").read_text(encoding="utf-8")
        assert not re.search(r"holds\.is_open\(", src), rel
    for rel in ("scripts/touch_census.py", "agentic_core/ivva/readiness.py"):
        assert "criminal_matters\":" not in (ROOT / rel).read_text(encoding="utf-8"), rel
