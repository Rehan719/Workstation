"""G131 (P18.19, the last round of wave 4b): the records pass for P18.10-P18.21 and wave 4's six IVVA riders; the outside
reviewer's checklist linking the dossier, FU-2666 first; the re-assessment's worklist; the briefing.

THE RECORDS PASS (FU-3257). G64's method: each item read clause by clause against its guards (scripts/wave4_records.py
RECORDS), a mark only where every ACCEPT clause is held by a guard the suite holds and a blind on record, nothing in the
statement is unbuilt and no row rides the item. No item is newly marked here; P18.19's record says each one's state in
words. `check` refuses a Phase 18 item marked done whose record cites no held guard or names no blind (P18.19 ACCEPT 1),
and an item marked that the pass does not find met.

THE CHECKLIST (FU-3258), THE WORKLIST (FU-3259) AND THE BRIEFING (FU-3260). The checklist's before-the-day steps begin
with the reviewer's expiring, scoped access and link the dossier's outputs; the worklist and the briefing are rendered
from the plan, the register and the holds register, every count computed; a typed count, an unassigned open row or a
stale vision line is red.

Nothing here writes outside the test's own copies; nothing is sent, marked, closed or switched on."""
from __future__ import annotations

import json
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import wave4_records as W  # noqa: E402
from agentic_core import plan_followups as pf  # noqa: E402

PROMPT = ROOT / "docs" / "FABLE_DELIVERY_PROMPT.md"


@pytest.fixture(scope="module")
def tree():
    text = PROMPT.read_text(encoding="utf-8")
    reg = json.loads((ROOT / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))
    return {"text": text, "reg": reg, "f": W.facts(text, reg)}


def _mark(text: str, slot: str, record: str = "") -> str:
    """The plan's text with SLOT marked done by a made-up round, and RECORD (if any) put under its ROUNDS line."""
    head = re.search(rf"(?m)^ {re.escape(slot)} (?=[A-Z])", text)
    assert head, slot
    out = text[:head.end()] + "✅ DONE W9999 " + text[head.end():]
    if record:
        at = out.index("ROUNDS:", head.end())
        eol = out.index("\n", at)
        out = out[:eol + 1] + "      COMPLETION RECORD (made up): " + record + "\n" + out[eol + 1:]
    return out


# ══ FU-3257: the records pass, and a mark without a guard and a blind refused ════════════════════════════════════════
def test_g131_fu3257_the_check_is_green_on_the_tree_and_refuses_a_mark_without_a_guard_or_a_blind(tree):
    text, f = tree["text"], tree["f"]
    assert W.problems() == []
    assert W.mark_problems(text, f["defined"]) == []
    #  every item marked today carries its record
    assert {i["slot"] for i in f["items"] if i["done"]} >= {"P18.1", "P18.12"}
    #  a mark with no record, with a record citing no guard the suite holds, with one naming no blind: each refused
    bare = re.sub(r"(?m)^( P18\.7 )✅ DONE W\d+ ", r"\1", text)
    at = bare.index("      COMPLETION RECORD", bare.index("\n P18.7 "))
    bare = bare[:at] + bare[re.compile(r"(?m)^ P18\.8 ").search(bare, at).start():]
    for record, says in (("", "no completion record"),
                         ("held by test_g999_nothing_here, a blind seen red.", "cites no guard"),
                         ("held by test_g116_fu3194_.", "names no blind")):
        planted = _mark(bare, "P18.7", record)           # G164 marked it, with its record: read here as before its mark
        assert next(i for i in pf.plan_items(planted) if i["slot"] == "P18.7")["done"]
        got = W.mark_problems(planted, f["defined"])
        assert any("P18.7" in p and says in p for p in got), (record, got)
    #  with a held guard and a blind the mark passes P18.19's clause 1 ...
    #  CHANGED ON PURPOSE (W3549): every item is marked, so P18.7 without its mark is the open one
    ok = _mark(bare, "P18.7", "held by test_g124_fu3243_sent_is_refused_ (G124's: a blind seen red).")
    assert W.mark_problems(ok, f["defined"]) == []
    #  ... but an item with a part unbuilt, or a clause no guard holds, is not found met by the pass: its mark is refused
    rec = W.RECORDS["P18.19"]
    for short in (dict(rec, unbuilt=["a part made up here"]),
                  dict(rec, clauses=[rec["clauses"][0], (rec["clauses"][1][0], [], "")])):
        with pytest.MonkeyPatch.context() as m:
            m.setitem(W.RECORDS, "P18.19", short)
            got = W.problems()
        assert any(p.startswith("P18.19 is marked done but this records pass") for p in got), got


MARKED_HERE = ("P18.5", "P18.10", "P18.15")
#  CHANGED ON PURPOSE (G145, 2026-12-26): three more, each by its own completion record; and P18.4 (G164), its clause 1
#  as the Owner reworded it
MARKED_G145 = ("P18.4", "P18.6", "P18.7", "P18.8")


def test_g131_fu3257_the_marks_are_exactly_the_met_items_and_each_open_one_is_said_with_why(tree):
    f = tree["f"]
    done = {i["slot"]: i for i in f["items"] if i["done"]}
    blocks = pf._item_blocks(pf.delivery_plan_body(tree["text"]))
    for slot in W.RECORDS:
        for c in W.clause_state(slot, f["defined"]):
            assert not c["missing"], (slot, c["missing"])        # every cited guard is one the suite holds
        #  marked exactly where the pass finds the ACCEPT wholly met
        assert W.markable(slot, f) == (slot in done), slot
        if slot in MARKED_HERE:
            assert done[slot]["done_by"] == "W3481" and "Marked done W3481." in " ".join(blocks[slot].split()), slot
            assert all(c["held"] for c in W.clause_state(slot, f["defined"])), slot
        if slot in MARKED_G145:
            by = "W3521"                    # G145 and G164, one landing
            assert done[slot]["done_by"] == by and f"Marked done {by}." in " ".join(blocks[slot].split()), slot
        if slot not in done:
            st = W.clause_state(slot, f["defined"])
            #  an open item is open for a reason the pass names: a clause not held, something unbuilt, or a row
            assert (not all(c["held"] for c in st)) or W.RECORDS[slot]["unbuilt"] or f["open_on"][slot], slot
    rec = " ".join(blocks["P18.19"].split(W.G131_HEAD, 1)[1].split())
    for it in f["items"]:
        if not it["done"]:
            assert f"{it['slot']} open" in rec, it["slot"]
    assert "three items are marked done W3481" in rec and all(s in rec for s in MARKED_HERE)
    #  the plan's rule: an item's text names no other item's rows by id; the guards it cites are held
    assert not re.findall(r"\bFU-\d{4}\b", rec), re.findall(r"\bFU-\d{4}\b", rec)
    for g in set(re.findall(r"\btest_[a-z0-9_]+\b", rec)):
        assert any(d.startswith(g) for d in f["defined"]), g
    #  the riders, as the register says
    states = {r[0]: W.rider_state(r, f) for r in W.RIDERS}
    assert states == {"4137": "met", "4157": "met", "4167": "met", "4177": "met", "4187": "met",  # G145: 4167, 4187
                      "4195": "met"}, states
    for rid, st in states.items():
        word = {"met": "met:", "open in part": "met in part", "open": "not built"}[st]
        assert re.search(rf"\b{rid} \([^)]*\)[^.]* {re.escape(word)}", rec), (rid, word)


# ══ FU-3258: the reviewer's checklist starts from FU-2666 and links the dossier ════════════════════════════════════
def test_g131_fu3258_the_checklist_starts_from_the_reviewers_expiring_access_and_links_the_dossier(tree):
    check = (ROOT / "docs" / "OUTSIDE_REVIEWER_CHECKLIST.md").read_text(encoding="utf-8")
    assert len(check.splitlines()) <= 70
    pre = check.split("## Before the day", 1)[1].split("\n## ", 1)[0]
    flat = " ".join(pre.split())
    assert flat.index("FU-2666") < flat.index("1. Your live retest"), "FU-2666 is not first"
    assert re.search(r"\bFU-\d{4}\b", flat).group(0) == "FU-2666"
    rows = {r["id"]: r for r in tree["reg"]["items"]}
    assert rows["FU-2666"]["status"] == "done" and "expiry and a scope" in flat
    for out in ("scripts/dossier.py", "docs/assurance/REVIEW_REQUESTS.md",
                "docs/assurance/outside_review/pack-named-reviewer.md"):
        assert out in flat.replace(" ", "") or out in flat, out
        assert (ROOT / out).is_file(), out
    assert "only you send one, outside the platform" in flat


# ══ FU-3259: the worklist ══════════════════════════════════════════════════════════════════════════════════════════
def test_g131_fu3259_every_open_wave4_row_is_on_the_worklist_once_with_who_acts_and_its_size(tree):
    f = tree["f"]
    page = (ROOT / "docs" / "assurance" / "REASSESSMENT_WORKLIST.md").read_text(encoding="utf-8")
    assert page == W.render_worklist(f)
    table = page.split("## 1.", 1)[1].split("## 2.", 1)[0]
    listed = re.findall(r"(?m)^\| \d+ \| (FU-\d{4}) \| [^|]+ \| ([^|]+) \|", table)
    assert sorted(i for i, _ in listed) == sorted(r["id"] for r in f["open4"])
    assert len({i for i, _ in listed}) == len(listed)
    whos = [w.strip() for _, w in listed]
    assert set(whos) <= set(W.OWNERS)
    assert whos == sorted(whos, key=W.OWNERS.index), "the list is not ordered by who acts"
    #  every open Phase 18 item is on it, with its open rows
    for it in f["items"]:
        if not it["done"]:
            assert f"### {it['slot']} " in page, it["slot"]
    #  an open wave-4 row with no owner and size is red, and so is the page once it is stale
    reg = json.loads(json.dumps(tree["reg"]))
    reg["items"].append({**next(r for r in reg["items"] if r["id"] == "FU-3262"), "id": "FU-7299", "status": "open",
                         "title": "a made-up open row"})
    got = W.problems(register=reg)
    assert "FU-7299 is an open wave-4 row with no owner and size in the worklist" in got, got
    assert any("REASSESSMENT_WORKLIST.md is not what render writes" in p for p in got), got


# ══ FU-3260: the briefing, every count computed ════════════════════════════════════════════════════════════════════
def test_g131_review_the_worklist_lists_every_open_items_accept_clauses_and_a_record_missing_one_is_red(tree):
    #  G131 review: "every Phase 18 clause" - P18.4, P18.6 and P18.7 (read in G114's pass) listed no clause at all
    f = tree["f"]
    page = (ROOT / "docs" / "assurance" / "REASSESSMENT_WORKLIST.md").read_text(encoding="utf-8")
    sec = page.split("## 2.", 1)[1].split("## 3.", 1)[0]
    for it in (i for i in f["items"] if not i["done"]):
        block = sec.split(f"### {it['slot']} ", 1)[1].split("\n### ", 1)[0]
        n = len(re.findall(r"(?m)^- \(\d{1,2}\) ", block))
        assert n == len(f["accept"][it["slot"]]) >= 2, (it["slot"], n)
    #  the plan's own words, the numbered clauses only ("(403)" is not a clause)
    assert len(f["accept"]["P18.5"]) == 5 and len(f["accept"]["P18.4"]) == 6
    #  a record that drops a clause of its item's ACCEPT is red
    clauses = W.RECORDS["P18.10"]["clauses"]
    try:
        W.RECORDS["P18.10"]["clauses"] = clauses[:-1]
        assert any("P18.10: the record reads 2 clause(s), its ACCEPT has 3" in p for p in W.problems())
    finally:
        W.RECORDS["P18.10"]["clauses"] = clauses


def test_g131_fu3260_the_briefing_counts_are_computed_and_a_typed_one_is_red(tree):
    f = tree["f"]
    page = (ROOT / "docs" / "WAVE4_BRIEFING.md").read_text(encoding="utf-8")
    assert page == W.render_briefing(f)
    done = sum(1 for i in f["items"] if i["done"])
    assert f"{done} of {len(f['items'])} items are marked done" in page
    assert f"{len(f['open4'])} open." in page and f"{len(f['done4'])} closed as built" in page
    #  the Owner's own pending acts are the open wave-4 rows the Owner acts on, each once
    acts = re.findall(r"(?m)^- (FU-\d{4}): ", page.split("## Your own pending acts", 1)[1])
    assert sorted(acts) == sorted(r["id"] for r in f["open4"] if W.WORK[r["id"]][0] == "the Owner")
    #  G131 review: and the Owner's acts that are not rows - the other-organisations setting OFF, the model switch
    #  before the audit and the laptop sitting before it - each said once
    tail = page.split("## Your own pending acts", 1)[1]
    for x in W.OWNER_ACTS:
        assert tail.count(f"- {x}") == 1, x
    said = " ".join(W.OWNER_ACTS)
    assert "other organisations" in said and "OFF" in said and "model" in said and "sitting H" in said
    #  no price, no valuation, no address, no host
    assert not re.search(r"£|\bvaluation\b|@|https?:|www\.", page, re.I)
    #  a typed count: one figure changed by hand is red
    typed = page.replace(f"{len(f['open4'])} open.", f"{len(f['open4']) + 1} open.", 1)
    assert typed != page
    got = W.problems(briefing=typed)
    assert any("WAVE4_BRIEFING.md is not what render writes" in p for p in got), got
    #  the vision's status line is the measured one; a stale count in it is red
    vision = (ROOT / "docs" / "WORKSTATION_IDBO_WHOLE_VISION.md").read_text(encoding="utf-8")
    assert W.VISION_HEAD in vision
    stale = vision.replace(f"{len(f['open4'])} wave-4", f"{len(f['open4']) + 1} wave-4", 1)
    assert stale != vision
    assert "WHOLE_VISION section 5's G131 status line is not the measured one" in W.problems(vision=stale)


def test_g131_the_script_writes_only_its_two_pages_and_marks_nothing(tree, monkeypatch, tmp_path):
    wrote = []
    monkeypatch.setattr(W, "WORKLIST", tmp_path / "w.md")
    monkeypatch.setattr(W, "BRIEFING", tmp_path / "b.md")
    before = {p: p.read_bytes() for p in (PROMPT, ROOT / "docs" / "FOLLOWUPS.json")}
    assert W.main(["render"]) == 0
    wrote = sorted(p.name for p in tmp_path.iterdir())
    assert wrote == ["b.md", "w.md"]
    assert all(p.read_bytes() == b for p, b in before.items())
    src = (ROOT / "scripts" / "wave4_records.py").read_text(encoding="utf-8")
    assert not re.search(r"(?m)^\s*(import|from)\s+(requests|urllib|socket|httpx|subprocess)\b", src)
    assert "AI_ALLOW_" + "EXTERNAL" not in src
