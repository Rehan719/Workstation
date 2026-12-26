"""G121 (P18.14 clauses 1-2; wave 4b's touch census, first of 4b): each regulatory row's touched holds are DATA, derived
from each hold's census facts (docs/HOLDS_REGISTER.json `census`) by scripts/touch_census.py, checked against the hold's
own words, rendered into the row's `touches`, its release item's words, docs/TOUCH_CENSUS.json and
docs/RELEASE_MATRIX.md. Nothing is scoped: every regulatory, supply-chain and activation item still names no hold and
so still gates every hold (B1, FU-2310) until G123, on the Owner's word.

Guards (test_g121_):
C1 THE TREE IS CLEAN: --check finds nothing; the regulatory register's own check still passes;
C2 THE ONLINE SAFETY ROW: it touches H55, H58, H59, H64, H65 and H67 (critique finding 2) and H15 (live sessions);
   removing H64 from the row is red; a hold whose own words share between people and whose census says no is red;
C3 ONLY EVER ADDS: every hold the prose of 24 Dec named is still touched (the floor is read here, independent of the
   script's); the census losing one is red;
C4 RENDERED, NEVER TYPED: a hand edit of a row's touches, of its holds or of its release item's words is red; the
   census record and the matrix are the rendering;
C5 STILL GATES EVERY HOLD: no unscoped item names a hold; one that does is red; the gate refuses a hold no row touches
   (H41) by the regulatory items, as before;
C6 H15: its release item says built, as its hold does; a disagreeing item is red;
C7 H64 AND H65 name the Online Safety row in their conditions, and their list items carry the same words;
C8 FINDINGS: tinypool's and vitest's items, open on the list and fixed in the dependency audit, are findings with open
   rows (FU-3110, FU-3111); nothing is signed off; a finding with no row is red;
C9 EVERY HOLD HAS ITS FACTS, WITH REASONS: a new hold without a census, a fact without its reason, a stale decline and
   a census that claims compliance are each red.
Read only: every planted defect is a copy in memory."""
from __future__ import annotations

import copy
import importlib.util
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


def _mod(name: str):
    spec = importlib.util.spec_from_file_location(f"g121_{name}", ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


TC = _mod("touch_census")


def _load(name: str):
    return json.loads((DOCS / name).read_text(encoding="utf-8"))


def _world():
    return (_load("REGULATORY_APPLICABILITY.json"), _load("HOLDS_REGISTER.json"), _load("BEFORE_PUBLIC_RELEASE.json"),
            _load("FOLLOWUPS.json"))


def _rendered():
    return {"census": (DOCS / "TOUCH_CENSUS.json").read_text(encoding="utf-8"),
            "matrix": (DOCS / "RELEASE_MATRIX.md").read_text(encoding="utf-8")}


def _problems(reg, hreg, bpr, fus=None, rendered=None):
    return TC.problems(reg, hreg, bpr, fus, rendered)


def _row(reg, rid):
    return next(r for r in reg["rows"] if r["id"] == rid)


def _hold(hreg, hid):
    return next(h for h in hreg["holds"] if h["id"] == hid)


#  The prose of 24 Dec (REGULATORY_APPLICABILITY.json before G121), read here on its own: the census never names less
BASE_PROSE = {
    "uk-osa-user-to-user": "H11, H12, H14, H28, H32, H44: held at launch (decision B2)",
    "uk-childrens-code": "H01, H02, H03, H17, H24: held at launch (decision E1)",
    "uk-dp-dpia": "H07 and every hold that keeps religious, health or children's data",
    "uk-care-intended-purpose": "H07 and every clinical score",
    "uk-money-simulated-wst": "H18, H26, H31, H36, H38 (virtual WST only at launch, decision D1)",
    "uk-money-subscription": "H25: real-money operation, off at launch (decision D1)",
    "uk-money-marketplace": "H38 and H25",
    "uk-money-custody": "H25: never at launch",
    "uk-money-investment": "H20, H25, and the economy's capital fund (virtual)",
    "uk-money-tokenisation": "H25: never at launch",
    "uk-money-swf": "H25: never at launch",
    "uk-incorporation-trigger-1": "H25 and every paid feature",
}
BASE_EVERY = ("uk-dp-fee", "uk-dp-complaints", "eu-ai-act", "eu-cyber-resilience")


# ── C1 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g121_c1_the_census_is_clean_rendered_and_the_register_still_checks():
    reg, hreg, bpr, fus = _world()
    assert _problems(reg, hreg, bpr, fus, _rendered()) == []
    assert TC.main(["--check"]) == 0
    assert _mod("regulatory_register").main(["--check"]) == 0
    #  CHANGED ON PURPOSE (G123): the consumer row the core's gate names makes eighteen; (G178, FU-9330) six rules no row named make 24
    assert set(TC.RULES) == {r["id"] for r in reg["rows"]} and len(reg["rows"]) == 24
    assert len(hreg["holds"]) == 69 and all(isinstance(h.get("census"), dict) for h in hreg["holds"])


def test_g121_c1_an_empty_register_examined_nothing(tmp_path, monkeypatch, capsys):
    (tmp_path / "h.json").write_text('{"holds": []}', encoding="utf-8")
    monkeypatch.setattr(TC, "HOLDS", tmp_path / "h.json")
    assert TC.main(["--check"]) == 2 and TC.main(["write"]) == 2
    assert "examined nothing" in capsys.readouterr().out


# ── C2 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g121_c2_the_online_safety_row_gains_its_missing_holds_and_losing_h64_is_red():
    reg, hreg, bpr, fus = _world()
    osa = _row(reg, "uk-osa-user-to-user")
    assert {"H55", "H58", "H59", "H64", "H65", "H67", "H15"} <= set(osa["holds"]), osa["holds"]
    assert osa["touches"].startswith(", ".join(osa["holds"]))
    for hid in ("H55", "H58", "H59", "H64", "H65", "H67"):
        assert hid in osa["touches"].split(":")[0].split(", ")
    cut = copy.deepcopy(reg)
    _row(cut, "uk-osa-user-to-user")["holds"].remove("H64")
    got = _problems(cut, hreg, bpr, fus)
    assert any("uk-osa-user-to-user: its holds are not the census's (missing H64)" in p for p in got), got
    #  the census saying H64 does not share, its own words say it does: red
    h2 = copy.deepcopy(hreg)
    c = _hold(h2, "H64")["census"]
    c["shares_between_people"] = False
    del c["why"]["shares_between_people"]
    got = _problems(TC.apply(copy.deepcopy(reg), h2["holds"]), h2, bpr, fus)
    assert any(p.startswith("H64: its own words read as shares") for p in got), got
    #  a hold that is a forum and is told it shares nothing is red, however the row is written
    h3 = copy.deepcopy(hreg)
    h3["holds"].append({"id": "H150", "what": "a forum where people post to each other", "built": True,
                        "opens_to_the_public_when": "the Owner's dated release", "site": None,
                        "census": {"shares_between_people": False, "data_classes": [], "activities": [], "why": {},
                                   "not": {}}})
    got = _problems(TC.apply(copy.deepcopy(reg), h3["holds"]), h3, bpr, fus)
    assert any(p.startswith("H150: its own words read as shares") for p in got), got


# ── C3 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g121_c3_the_census_only_ever_adds_to_what_the_rows_named():
    reg, hreg, bpr, fus = _world()
    base = {rid: tuple(sorted(set(re.findall(r"\bH\d\d\b", t)), key=lambda h: int(h[1:])))
            for rid, t in BASE_PROSE.items()}
    assert {k: tuple(sorted(v, key=lambda h: int(h[1:]))) for k, v in TC.FLOOR.items()} == base, \
        "the script's floor is not the prose of 24 Dec"
    for rid, ids in base.items():
        assert set(ids) <= set(_row(reg, rid)["holds"]), (rid, ids)
    for rid in BASE_EVERY + ("uk-childrens-code",):
        assert _row(reg, rid)["every"] is True and _row(reg, rid)["touches"].startswith("every hold"), rid
    assert _row(reg, "uk-law-reserved")["surfaces"] == ["the Law pages"]
    assert "the economy's capital fund (virtual)" in _row(reg, "uk-money-investment")["surfaces"]
    assert "Care's tools and any clinical score" in _row(reg, "uk-care-intended-purpose")["surfaces"]
    #  a census that drops H25's real money takes it off rows that named it: red, row by row
    h2 = copy.deepcopy(hreg)
    c = _hold(h2, "H25")["census"]
    c["activities"].remove("money:real")
    del c["why"]["money:real"]
    got = _problems(TC.apply(copy.deepcopy(reg), h2["holds"]), h2, bpr, fus)
    for rid in ("uk-money-subscription", "uk-money-custody", "uk-money-swf", "uk-incorporation-trigger-1"):
        assert f"{rid}: the census no longer touches H25, which the row named before: it only ever adds" in got, got


# ── C4 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g121_c4_touches_are_rendered_never_typed():
    reg, hreg, bpr, fus = _world()
    for r in reg["rows"]:
        assert r["touches"] == TC.render_touches(r), r["id"]
        item = next(i for i in bpr["items"] if i["what"] == r["release_item"])
        assert item["holds"] == r["touches"] and item["kind"] == "regulatory", r["id"]
    cut = copy.deepcopy(reg)
    _row(cut, "uk-dp-dpia")["touches"] = "H07 and every hold that keeps religious, health or children's data"
    assert "uk-dp-dpia: its touches are not rendered from its fields" in _problems(cut, hreg, bpr, fus)
    cut = copy.deepcopy(reg)
    _row(cut, "uk-money-custody")["holds"].append("H38")
    assert any(p.startswith("uk-money-custody: its holds are not the census's (not derived: H38)")
               for p in _problems(cut, hreg, bpr, fus))
    b2 = copy.deepcopy(bpr)
    next(i for i in b2["items"] if i["what"].startswith("the applicability row uk-osa-"))["holds"] = "H11, H12"
    assert "uk-osa-user-to-user: its release item's holds are not the row's touches" in _problems(reg, hreg, b2, fus)
    r2 = _rendered()
    r2["matrix"] = r2["matrix"].replace("| H64 |", "| H64  |")
    assert "docs/RELEASE_MATRIX.md is not the rendering: run scripts/touch_census.py write" in _problems(
        reg, hreg, bpr, fus, r2)
    rec = json.loads(_rendered()["census"])
    osa = next(r for r in rec["rows"] if r["id"] == "uk-osa-user-to-user")
    assert all(t["reason"] and t["because"] == TC.SHARES for t in osa["touches"])
    assert [t["hold"] for t in osa["touches"]] == _row(reg, "uk-osa-user-to-user")["holds"]


# ── C5 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g121_c5_every_unscoped_item_still_gates_every_hold(monkeypatch):
    """CHANGED ON PURPOSE (G123, P18.14 clause 3, on the Owner's word): a regulatory item of a row that does not touch
    every hold is now scoped to its row's holds and the holds they gate; every other unscoped item still gates every
    hold. The scoping itself is test_g123_gate_matrix.py's."""
    reg, hreg, bpr, fus = _world()
    every = {r["release_item"] for r in reg["rows"] if r["every"]}
    unscoped = [i for i in bpr["items"] if i.get("kind") in TC.UNSCOPED_KINDS]
    #  CHANGED ON PURPOSE (G137a, 25 Dec 2026): the release list gains one supply-chain item, the Python advisories a
    #  local scan leaves open in the release image (rendered from docs/DEPENDENCY_AUDIT.json's python_local_scan); it
    #  names no hold, so it gates every hold (was 23 unscoped and 11 every-hold)
    #  CHANGED ON PURPOSE (G178, FU-9330): six rows more, each with its item (was 24), four of them every-hold (was 12)
    assert len(unscoped) == 30 and all(i["status"] == "open" for i in unscoped)
    still = [i for i in unscoped if i.get("kind") != "regulatory" or i["what"] in every]
    assert len(still) == 16 and all(i["hold_ids"] == [] for i in still)
    rec = json.loads(_rendered()["census"])
    assert [u["what"] for u in rec["unscoped_items"]] == [i["what"] for i in unscoped]
    assert all(u["gates_today"].startswith("every hold") is (u["hold_ids"] == []) for u in rec["unscoped_items"])
    b2 = copy.deepcopy(bpr)
    it = next(i for i in b2["items"] if i["what"].startswith("the applicability row uk-dp-fee "))
    it["hold_ids"] = ["H41"]
    got = _problems(reg, hreg, b2, fus)
    assert any("uk-dp-fee resolved by a professional's answer: its hold_ids are not empty" in p for p in got), got
    #  the gate: H41 (the light theme, touched by no row of its own) is refused by the every-hold rows' items only
    from agentic_core import holds as H
    monkeypatch.setattr(H, "RELEASE_LIST", DOCS / "BEFORE_PUBLIC_RELEASE.json")
    monkeypatch.setattr(H, "SCHOLAR_LIST", DOCS / "SCHOLAR_REVIEW_LIST.json")
    monkeypatch.setattr(H, "REGISTER", DOCS / "HOLDS_REGISTER.json")
    why = H.hold_release_refusals(["H41"])
    for r in reg["rows"]:
        assert (("an item that names no hold is not signed off: " + r["release_item"]) in why) is r["every"], r["id"]


# ── C6 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g121_c6_h15s_item_says_built_as_its_hold_does():
    reg, hreg, bpr, fus = _world()
    h15 = _hold(hreg, "H15")
    item = next(i for i in bpr["items"] if i["what"] == h15["what"])
    assert h15["built"] is True and item["built"] is True and item["hold_ids"] == ["H15"]
    assert "not built" not in item["where"] and "agentic_core/api/org.py" in item["where"]
    assert "H15" in _row(reg, "uk-osa-user-to-user")["holds"]
    by_what = {h["what"]: h for h in hreg["holds"]}
    assert all(i["built"] is by_what[i["what"]]["built"] for i in bpr["items"] if i["what"] in by_what)
    b2 = copy.deepcopy(bpr)
    next(i for i in b2["items"] if i["what"] == h15["what"])["built"] = False
    assert "H15: its release item says built False, its hold says True" in _problems(reg, hreg, b2, fus)


# ── C7 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g121_c7_h64_and_h65_name_the_online_safety_row():
    reg, hreg, bpr, fus = _world()
    words = "the applicability row uk-osa-user-to-user resolved by a professional's answer"
    for hid in ("H64", "H65"):
        h = _hold(hreg, hid)
        assert words in h["opens_to_the_public_when"] and h["opens_to_the_public_when"].endswith(
            "and the Owner's dated release"), hid
        item = next(i for i in bpr["items"] if i["what"] == h["what"])
        assert item["condition"] == h["opens_to_the_public_when"] and item["status"] == "open", hid
        assert h["released_on"] is None
    assert _row(reg, "uk-osa-user-to-user")["release_item"].startswith(words)
    # FU-3109 counts the census-OSA holds whose own condition does not yet name the row (review 2: it said twenty)
    row = next(x for x in fus["items"] if x["id"] == "FU-3109")
    left = [h["id"] for h in hreg["holds"] if h["id"] in _row(reg, "uk-osa-user-to-user")["holds"]
            and "uk-osa-user-to-user" not in h["opens_to_the_public_when"]]
    if row["status"] == "open":
        #  CHANGED ON PURPOSE (wave 4 batch A landing): reviews 1 and 2 both worked on G121; with review 1's H45 and
        #  H63 on the row, 23 holds are left, so the word for 23 is known too
        n = {20: "Twenty", 21: "Twenty-one", 22: "Twenty-two", 23: "Twenty-three", 24: "Twenty-four"}.get(len(left), str(len(left)))
        assert row["title"].startswith(f"{n} user-to-user holds'"), (len(left), row["title"])


# ── C8 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g121_c8_the_list_and_the_dependency_audit_disagree_as_findings_rows():
    reg, hreg, bpr, fus = _world()
    f = TC.findings(bpr)
    #  CHANGED ON PURPOSE (G136a, FU-3110 / FU-3111): the list's items now carry the audit's words (touch_census.py
    #  audit_words, written by `write`), so the two registers no longer disagree and no finding is left; the items stay
    #  open until the Owner's dated sign-off. A disagreement is still a finding with its row (held in
    #  test_g136a_wave4_close.py)
    assert f == [], f
    rows = {r["id"]: r for r in fus["items"]}
    assert rows["FU-3110"]["owner_gated"] is True and rows["FU-3111"]["owner_gated"] is True
    for pkg in ("tinypool", "vitest"):
        it = next(i for i in bpr["items"] if i["what"] == f"a critical advisory open on the npm package {pkg}")
        assert it["status"] == "open" and it["audit_status"] == "fixed", pkg
    #  a list that disagrees with the audit again (its words put back as they stood) is a finding with its row
    stale = copy.deepcopy(bpr)
    for i in stale["items"]:
        if i["what"].endswith(("package vitest", "package tinypool")):
            i["fix"] = "only through vitest@5.1.2 (a major version: breaking)"
    f = TC.findings(stale)
    assert [(x["what"].rsplit(" ", 1)[1], x["row"]) for x in f] == [("tinypool", "FU-3110"), ("vitest", "FU-3111")], f
    for x in f:
        item = next(i for i in stale["items"] if i["what"] == x["what"])
        assert item["status"] == "open", "a finding closes nothing"
        assert x["audit_says"].startswith("fixed (2026-12-23")
    monkeypatch_findings = dict(TC.FINDINGS)
    try:
        TC.FINDINGS.pop("a critical advisory open on the npm package vitest")
        got = _problems(reg, hreg, stale, fus)
        assert any(p.startswith("a critical advisory open on the npm package vitest: fixed") and "no row" in p
                   for p in got), got
    finally:
        TC.FINDINGS.clear()
        TC.FINDINGS.update(monkeypatch_findings)
    f2 = copy.deepcopy(fus)
    next(r for r in f2["items"] if r["id"] == "FU-3110")["status"] = "done"
    assert any("its finding row FU-3110 is not an open row" in p for p in _problems(reg, hreg, stale, f2))


# ── C9 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g121_c9_every_hold_has_its_facts_with_reasons_and_claims_nothing():
    reg, hreg, bpr, fus = _world()
    for h in hreg["holds"]:
        c = h["census"]
        assert set(c) == set(TC.CENSUS_KEYS), h["id"]
        assert not TC.CLAIM.search(json.dumps(c)), h["id"]
    for name in ("TOUCH_CENSUS.json", "RELEASE_MATRIX.md"):
        assert not TC.CLAIM.search((DOCS / name).read_text(encoding="utf-8")), name
    h2 = copy.deepcopy(hreg)
    del _hold(h2, "H58")["census"]
    assert any(p.startswith("H58: has no census facts") for p in _problems(reg, h2, bpr, fus))
    h2 = copy.deepcopy(hreg)
    del _hold(h2, "H07")["census"]["why"]["health"]
    assert "H07: health without its reason" in _problems(reg, h2, bpr, fus)
    h2 = copy.deepcopy(hreg)
    _hold(h2, "H41")["census"]["not"]["law"] = "nothing legal"
    assert any(p.startswith("H41: declines law, which nothing in its own words reads as") for p in
               _problems(reg, h2, bpr, fus))
    h2 = copy.deepcopy(hreg)
    _hold(h2, "H40")["census"]["not"]["health"] = "exempt: not a person's health"
    assert any(p.startswith("H40: its census claims compliance or an exemption") for p in _problems(reg, h2, bpr, fus))
    h2 = copy.deepcopy(hreg)
    del _hold(h2, "H44")["census"]["not"]["children"]
    assert any(p.startswith("H44: its own words read as children") for p in _problems(reg, h2, bpr, fus))


# ── C2 (review 1) ───────────────────────────────────────────────────────────────────────────────────────────────────
def test_g121_c2_a_teachers_link_to_a_child_and_the_notice_of_anothers_words_are_on_the_online_safety_row():
    """Review 1: H63 (a vetted teacher reaches one child's account: roster, progress, notes, feedback, marks) and H45
    (a notice carries another person's title, announcement or mention) share between people as H17 does; neither's own
    words read as sharing, so only its census puts it on the row, and the census saying no is red here."""
    reg, hreg, bpr, fus = _world()
    osa = _row(reg, "uk-osa-user-to-user")
    for hid in ("H63", "H45"):
        c = _hold(hreg, hid)["census"]
        assert c["shares_between_people"] is True and c["why"]["shares_between_people"].strip(), hid
        assert hid in osa["holds"], osa["holds"]
    assert "H63" in _row(reg, "uk-childrens-code")["holds"] and "H63" in _row(reg, "uk-dp-dpia")["holds"]
