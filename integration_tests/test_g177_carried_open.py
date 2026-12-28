"""G177 (P5.22) - THREE ITEMS CARRIED INTO THE FINAL AUDIT OPEN AND SWITCHED OFF, ON THE OWNER'S WORD OF 2026-12-26.

The Owner's word: "for 3 i agree open and switched off", about P6.9, P6.16 and P6.17 and nothing else. The gate lets each
by only while the word AND its holds both stand; it never counts one as closed, and it never lets another item by."""
import json
import pathlib
import re
import shutil
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentic_core import holds  # noqa: E402
from agentic_core import plan_followups as pf  # noqa: E402

THREE = {"P6.9": ("H16",), "P6.16": ("H21", "H24"), "P6.17": ("H22",)}
SAID = "for 3 i agree open and switched off"
PROMPT = ROOT / "docs" / "FABLE_DELIVERY_PROMPT.md"


def _word(item, **over):
    return {"item": item, "date": "2026-12-26", "said": SAID, "recorded_by": "W9999", **over}


def _reg(*words):
    return {"items": [], "owner_words": list(words)}


def _plan(*open_slots):
    lines = ["<delivery_plan>", "PHASE P5 — the fifth (delivered_by: build)", " P5.22 THE FINAL AUDIT. Its block.",
             "PHASE P6 — the sixth (delivered_by: build)", " P6.1 ✅ DONE W1 A done item."]
    return "\n".join(lines + [f" {s} A planted item {s}." for s in open_slots] + ["</delivery_plan>"]) + "\n"


def _refused(plan, reg):
    return {r.split(" ", 1)[0]: r for r in pf.audit_gate_refusals(plan, reg)}


def _holds_file(tmp_path, monkeypatch, change):
    d = json.loads((ROOT / "docs" / "HOLDS_REGISTER.json").read_text(encoding="utf-8"))
    change(d["holds"])
    p = tmp_path / "HOLDS_REGISTER.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    monkeypatch.setattr(holds, "REGISTER", p)


def _code(tmp_path, monkeypatch, rel, old, new):
    """The product's own code copied, with one edit; the gate then reads the copy."""
    for d in ("agentic_core/religious_domain", "agentic_core/api", "agentic_core/auth"):
        shutil.copytree(ROOT / d, tmp_path / d, ignore=shutil.ignore_patterns("__pycache__"))
    p = tmp_path / rel
    src = p.read_text(encoding="utf-8")
    assert old in src, (rel, old)
    p.write_text(src.replace(old, new), encoding="utf-8")
    monkeypatch.setattr(pf, "__file__", str(tmp_path / "agentic_core" / "plan_followups.py"))


def test_g177_each_of_the_three_passes_only_on_its_own_dated_word():
    """No word, a word for another item, a misspelt item, an undated or misdated word, an empty one, one no round
    recorded, or a later word that says otherwise: the gate refuses and names why."""
    assert set(pf.AUDIT_GATE_CARRIED) == set(THREE)
    for item in THREE:
        plan, other = _plan(item), next(x for x in THREE if x != item)
        assert _refused(plan, _reg(_word(item))) == {}, item
        bad = [_reg(), _reg(_word(other)), _reg(_word("P6.18")), _reg(_word("P10.22")), _reg(_word(item.lower())),
               _reg(_word(item + " ")), _reg(_word(item + "0")), _reg(_word(item.replace(".", ","))),
               _reg(_word(item, date="")), _reg(_word(item, date="26 December 2026")), _reg(_word(item, date="2026-13-26")),
               _reg(_word(item, said=" ")), _reg(_word(item, said="build it in full")), _reg(_word(item, recorded_by="me")),
               _reg(_word(item), _word(item, date="2026-12-27", said="switch it on"))]
        for reg in bad:
            got = _refused(plan, reg)
            assert set(got) == {item} and "holds no such word of the Owner's" in got[item], (item, reg)
            assert pf.audit_gate_carried(plan, reg) == [], (item, reg)


def test_g177_the_word_lets_nothing_by_once_a_hold_is_lifted_removed_or_unreadable(tmp_path, monkeypatch):
    """The word stands and the hold does not: each of the item's holds released, unbuilt or gone, one by one, and a
    register that cannot be read, refuses with the hold named; the others are untouched."""
    plan, reg = _plan(*THREE), _reg(*map(_word, THREE))
    assert _refused(plan, reg) == {}
    for item, hs in THREE.items():
        assert pf.AUDIT_GATE_CARRIED[item]["holds"] == hs
        for h in hs:
            def lift(rows, h=h):
                next(r for r in rows if r["id"] == h)["released_on"] = "2027-01-01"

            def drop(rows, h=h):
                rows[:] = [r for r in rows if r["id"] != h]

            def unbuild(rows, h=h):
                next(r for r in rows if r["id"] == h)["built"] = False
            for change, says in ((lift, f"hold {h} is lifted"), (drop, f"hold {h} is gone"),
                                 (unbuild, f"hold {h} no longer stands")):
                with monkeypatch.context() as m:
                    _holds_file(tmp_path, m, change)
                    got = _refused(plan, reg)
                    assert set(got) == {item} and says in got[item], (item, h, says, got)
                    assert item not in [c["item"] for c in pf.audit_gate_carried(plan, reg)]
    for text in ("not json", "{}", '{"holds": [{"what": "no id"}]}', '{"holds": []}'):
        p = tmp_path / "bad.json"
        p.write_text(text, encoding="utf-8")
        with monkeypatch.context() as m:
            m.setattr(holds, "REGISTER", p)
            assert set(_refused(plan, reg)) == set(THREE), text
    with monkeypatch.context() as m:
        m.setattr(holds, "REGISTER", tmp_path / "absent.json")
        got = _refused(plan, reg)
        assert set(got) == set(THREE) and all("could not be read whole" in g for g in got.values())


@pytest.mark.parametrize("item,rel,old,new", [
    ("P6.9", "agentic_core/religious_domain/immersive/settings.py", "    _art.refuse_unless_open(who)\n", ""),
    ("P6.9", "agentic_core/religious_domain/immersive/articulation.py", '_holds.is_open("H16", who)', "True"),
    ("P6.16", "agentic_core/religious_domain/recitation_scoring/__init__.py", '_holds.is_open("H21", who)', "True"),
    ("P6.16", "agentic_core/religious_domain/circle_extras/__init__.py", "    _rs._held(who)\n", ""),
    ("P6.16", "agentic_core/auth/child_accounts.py", 'holds.is_open("H24", user)', "True"),
    ("P6.17", "agentic_core/religious_domain/ask_scholar/__init__.py", '_holds.is_open("H22", u)', "True"),
    ("P6.17", "agentic_core/religious_domain/ask_scholar/api.py", "    if not _pkg.opens(who):\n", "    if False:\n"),
])
def test_g177_a_surface_that_no_longer_asks_its_hold_refuses_though_the_register_still_holds_it(
        tmp_path, monkeypatch, item, rel, old, new):
    """Read from the code, not from prose: the register's row stands, the word stands, and the surface no longer asks."""
    _code(tmp_path, monkeypatch, rel, old, new)
    got = _refused(_plan(*THREE), _reg(*map(_word, THREE)))
    assert set(got) == {item} and "no longer asks hold" in got[item], got


def test_g177_the_public_is_refused_at_each_items_surface(monkeypatch):
    """The gate's reading of the code, met by running it: sign-in on, an account made by public sign-up opens none of the
    three; sign-in off on a production machine opens none."""
    from agentic_core.auth import core
    from agentic_core.religious_domain import ask_scholar, recitation_scoring
    from agentic_core.religious_domain.immersive import articulation, palace
    doors = (articulation.opened, palace.opened, recitation_scoring._opened, ask_scholar.opens)
    acct = {"username": "made-up-g177", "user_id": "u-g177", "role": "user", core.SELF_SERVE_MARK: True}
    with monkeypatch.context() as m:
        m.setattr(core, "auth_enabled", lambda: True)
        m.setattr(core, "_get_user", lambda n: dict(acct) if n == acct["username"] else None)
        for who in (None, dict(acct)):
            assert [bool(d(who)) for d in doors] == [False] * 4, who
    with monkeypatch.context() as m:
        m.setattr(core, "auth_enabled", lambda: False)
        m.setenv("ENVIRONMENT", "production")
        assert [bool(d(None)) for d in doors] == [False] * 4


def test_g177_no_other_item_is_let_by_and_a_forged_word_changes_nothing():
    """P6.18 and P18.19 with a forged word, in the very form the three carry, still hold the audit."""
    #  CHANGED ON PURPOSE (W3549): P18.19 is marked, so it is read here with its mark taken off
    text, n = re.subn(r"(?m)^( P18\.19 )✅ DONE W\d+ ", r"\1", PROMPT.read_text(encoding="utf-8"))
    base = _refused(text, pf.load())
    assert n == 1 and "P18.19" in base
    reg = pf.load()
    forged = dict(reg, owner_words=reg["owner_words"] + [_word(s) for s in ("P6.18", "P18.19", "P9.4")])
    assert _refused(text, forged).keys() == base.keys()
    planted = _refused(_plan("P6.18", *THREE), _reg(_word("P6.18"), *map(_word, THREE)))
    assert set(planted) == {"P6.18"}


def test_g177_the_tree_carries_the_three_open_uncounted_as_done_and_says_so():
    """The register holds the Owner's exact words, dated, once for each; the plan leaves each item open with no done mark
    and its rows open; the gate names none of the three, and the carried lines and P5.22 say they are open."""
    text, reg = PROMPT.read_text(encoding="utf-8"), pf.load()
    items = {i["slot"]: i for i in pf.plan_items(text)}
    still = [s for s in THREE if not items[s]["done"]]
    words = [w for w in reg["owner_words"] if w["said"] == SAID]
    assert sorted(w["item"] for w in words) == sorted(THREE) and {w["date"] for w in words} == {"2026-12-26"}
    open_ = [i["slot"] for i in pf._open_items(pf.plan_items(text))]
    assert still == list(THREE), "one of the three is marked done: this round closed nothing"
    assert set(THREE) <= set(open_)
    assert not set(THREE) & set(_refused(text, reg)), "the word and the holds stand, and the gate still names one"
    lines = {c["item"]: c for c in pf.audit_gate_carried(text, reg)}
    assert set(lines) == set(THREE)
    for s, c in lines.items():
        assert f"{s} is OPEN, NOT PASSED" in c["said"] and SAID in c["said"] and tuple(c["holds"]) == THREE[s]
        assert all(holds.held_text_for(holds.row(h)) in c["said"] for h in THREE[s]), "who the hold opens for is not said"
    p522 = " ".join(pf._item_blocks(pf.delivery_plan_body(text))["P5.22"].split())
    assert f'"{SAID}"' in p522 and "P6.9, P6.16 AND P6.17, AND NO OTHER" in p522
    blocks = pf._item_blocks(pf.delivery_plan_body(text))
    assert all("this item stays open and is not passed" in " ".join(blocks[s].split()) for s in THREE)


def test_g177_the_owners_answer_keeps_review_access_in_its_row_and_not_as_a_word_that_would_refuse():
    """FU-3484: the row is done and holds the question and the whole answer, the carried lines say it, and the holds still
    open for review. The answer is no owner_words entry of the three: as one it would be the latest word and refuse."""
    reg, text = pf.load(), PROMPT.read_text(encoding="utf-8")
    row = next(r for r in reg["items"] if str(r.get("title") or "").startswith("OWNER: P6.9, P6.16 and P6.17 are switched"))
    asked = "Should those three stay open to signed-in accounts for review, or be off for everyone?"
    assert row["status"] == "done" and asked in row["close_note"] and '"Keep review access"' in row["close_note"]
    assert not [w for w in reg["owner_words"] if "keep review access" in w["said"].lower()]
    carried = pf.audit_gate_carried(text, reg)
    assert len(carried) == 3 and all(asked in c["said"] and '"Keep review access"' in c["said"] for c in carried)
    assert all(holds.row(h)["opens_for_review_accounts"] is True for hs in THREE.values() for h in hs)
    for item in THREE:
        as_word = dict(reg, owner_words=reg["owner_words"] + [_word(item, said="Keep review access")])
        assert item in _refused(text, as_word), item


def test_g177_the_opening_the_slices_the_report_and_the_passes_say_open_and_not_passed(tmp_path, monkeypatch, capsys):
    """The audit's opening prints the three, hands them in its record and tells the assessors whose slices hold them to
    test that they are off, in words the packet screen lets by; the report and the run sheet name them too."""
    from scripts import audit_census_partition as acp
    from scripts import audit_gates as ag
    from scripts import audit_packets as pk
    from scripts import tester_run_sheet as rs
    declared = json.loads((ROOT / "docs" / "AUDIT_SLICES.json").read_text(encoding="utf-8"))
    carried = acp.audit_carried()
    assert [c["item"] for c in carried] == list(THREE)
    got = acp.with_carried({"slices": [{"id": s["id"], "holds": s["holds"], "routes": [], "pages": []}
                                       for s in declared["slices"]]}, declared, carried)
    assert len(got["carried_open"]) == 3 and all("NOT PASSED" in x for x in got["carried_open"])
    rows = {r["id"]: r["holds"] for r in pk.prepare(got["slices"])}
    told = {k: set(re.findall(r"OPEN, NOT PASSED: (P\d+\.\d+)", v)) for k, v in rows.items()}
    assert told["religion"] == set(THREE) and told["quran-children-and-scholar"] == {"P6.16", "P6.17"}
    assert not [k for k, v in told.items() if v and k not in ("religion", "quran-children-and-scholar")]
    assert "test that it IS off" in rows["religion"]
    #  the opening itself: said on stderr even while the gate refuses, and nothing handed on
    census = tmp_path / "census.json"
    census.write_text(json.dumps({"head": "g177", "routes": ["GET /x"], "route_modules": {"GET /x": "g177.nowhere"},
                                  "pages": []}), encoding="utf-8")
    monkeypatch.setattr(acp, "audit_gate", lambda: ["P6.18 is open (a planted one)"])
    assert acp.main([str(census), "--surfaces"]) == 1
    said = capsys.readouterr()
    assert said.out == "" and all(f"{s} is OPEN, NOT PASSED" in said.err for s in THREE)
    report = ag.render_report({"configurations": {}}, {"slices": []}, {"configurations": {}}, {})
    assert "## Carried open and switched off by the Owner's word, not passed" in report
    assert all(f"- {s} is OPEN, NOT PASSED" in report for s in THREE)
    assert len(rs.now()["carried_open"]) == 3
    assert "audit_gate_carried()" in (ROOT / "scripts" / "tester_passes.py").read_text(encoding="utf-8")
