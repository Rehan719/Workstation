"""G137c (FU-3245) - THE SIX COMPLIANCE DRAFTS WAVE 4 NAMED AS THE SOLICITOR'S PACK'S BODIES.

The Owner's ruling of 2026-12-25 ("follow recommendations"): the six drafts are written as clearly marked drafts, so
the solicitor reviews drafts rather than blank pages: the DPIA's core, online safety notes, processors and the data
protection officer, consumer information, Care's intended purpose and the Law boundary (docs/compliance/*_DRAFT.md).

Each is headed "DRAFT - not advice, not a professional's view" and, under it, the quoted page line "DRAFT - prepared by
the platform's AI for a qualified professional's review; not legal advice; not approved; not in force". Every fact
about the platform cites a file of the tree ([file: PATH], which must exist) and every law a row of docs/SOURCES.json
read with a date ([row: ID]); where the records are silent the draft says so. The UK is the jurisdiction, customers
are adults only and the children's holds are named. No name, e-mail, host, pound figure or claim ("approved",
"compliant", "certified", "exempt", "not required") in a draft's own words. The solicitor's pack (still DRAFT, fee to
be quoted) includes all six, and the render refuses whole when a draft carries a problem.

Blinds (S/plan/G137c.blinds.md): each guard below seen red with its defect put back by hand.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SIX = ("DPIA_CORE_DRAFT", "ONLINE_SAFETY_NOTES_DRAFT", "PROCESSORS_AND_DPO_QUESTIONS_DRAFT",
       "CONSUMER_INFORMATION_QUESTIONS_DRAFT", "CARE_INTENDED_PURPOSE_DRAFT", "LAW_BOUNDARY_DRAFT")
SILENT = "not stated in the records \u2014 for the professional to answer"


@pytest.fixture
def O():
    from agentic_core.ivva import outside_review
    return outside_review


def _text(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_g137c_fu3245_the_six_drafts_exist_headed_and_pass_the_screen(O):
    assert [pathlib.Path(f).stem for f, _ in O.DRAFTS] == list(SIX)
    for rel, _ in O.DRAFTS:
        t = _text(rel)
        lines = t.splitlines()
        assert lines[0] == "# DRAFT - not advice, not a professional's view", rel
        assert lines[2] == "> " + O.DRAFT_PAGE, rel
        assert O.draft_problems(rel) == [], rel


def test_g137c_fu3245_each_draft_states_the_uk_adults_only_the_holds_and_the_standing_notes(O):
    for rel, _ in O.DRAFTS:
        t = " ".join(_text(rel).split())
        assert "the UK" in t and "adults only" in t and "H24" in t, rel
        assert SILENT in t, rel
        for note in ("The 28 Nov rule", "FU-1817", "FU-2752", "## Source reads still needed"):
            assert note in t, (rel, note)
    consumer = " ".join(_text("docs/compliance/CONSUMER_INFORMATION_QUESTIONS_DRAFT.md").split())
    assert "Cancellation and refunds are declined until the solicitor answers" in consumer
    assert "DPIA_WELLBEING_DRAFT.md" in _text("docs/compliance/DPIA_CORE_DRAFT.md")      # the existing drafts linked


def test_g137c_fu3245_every_citation_resolves_and_every_source_is_dated(O):
    import json
    dated = {r["id"]: r.get("read_on") for r in json.loads(_text("docs/SOURCES.json"))["rows"]}
    for rel, _ in O.DRAFTS:
        t = _text(rel)
        files, rows = O._CITE_FILE.findall(t), O._CITE_ROW.findall(t)
        assert files and rows, rel
        assert all((ROOT / f).is_file() for f in files), rel
        assert all(dated.get(r) for r in rows), rel
    base = _text(O.DRAFTS[0][0])
    for defect, says in ((base.replace("[file: docs/PRIVACY_FACTS.json]", "[file: docs/NO_SUCH_RECORD.json]", 1),
                          "not a file of the tree"),
                         (base.replace("[row: ico-dpia-when]", "[row: waterlow-terms]", 1), "read with a date"),
                         (base.replace("[row: ico-dpia-when]", "[row: no-such-row]", 1), "read with a date"),
                         (base.replace("[file: docs/SOURCES.json]", "[file:\ndocs/SOURCES.json]", 1), "on one line")):
        assert any(says in p for p in O.draft_problems(O.DRAFTS[0][0], text=defect)), says


def test_g137c_fu3245_a_missing_heading_a_name_an_email_a_pound_figure_or_a_claim_is_red(O):
    rel = O.DRAFTS[1][0]
    base = _text(rel)
    assert O.draft_problems(rel, text=base) == []
    assert O.draft_problems(rel, text=base.replace("# DRAFT - not advice, not a professional's view\n", "# Notes\n", 1))
    assert O.draft_problems(rel, text=base.replace("> " + O.DRAFT_PAGE, "> notes", 1))
    for words in ("The platform is compliant.", "These notes were approved.", "The service is certified.",
                  "It is exempt.", "Ask Ms Smith.", "Write to a.person@firm.co.uk.", "The fee is \u00a3500.",
                  "A fee of 500 pounds.", "Harper Solicitors Limited reviewed it.", "See counsel.example.com."):
        assert O.draft_problems(rel, text=base + "\n" + words + "\n"), words
    #  the quoted page line says "not approved": a quoted line is the heading's own, never a claim
    assert "approved" in O.DRAFT_PAGE and O.draft_problems(rel, text=base) == []


def test_g137c_fu3245_the_solicitors_pack_includes_all_six_and_stays_a_draft(O):
    doc = O.build()
    sol = next(p for p in doc["packs"] if p["id"] == "pack-solicitor")
    six = [f for f, _ in O.DRAFTS]
    assert set(six) <= set(sol["includes"]) and set(six) <= set(sol["cites"])
    assert [d["file"] for d in sol["drafts"]] == six
    assert sol["heading"] == O.HEADING and sol["fee"] == "to be quoted" and sol["state"] == "prepared"
    assert all(not p["drafts"] for p in doc["packs"] if p["id"] != "pack-solicitor")
    md = _text(f"{O.PACKS_DIR}/pack-solicitor.md")
    assert md.startswith("# " + O.HEADING) and "- Fee: to be quoted" in md
    assert "## The drafts (the pack's bodies)" in md and all(f"- {f}:" in md for f in six)


def test_g137c_fu3245_the_render_refuses_whole_when_a_draft_carries_a_problem(O, monkeypatch):
    doc = O.build()
    O.outputs(doc)                                          # as it stands: no problem
    real = O.draft_problems
    monkeypatch.setattr(O, "draft_problems", lambda rel, root=O.ROOT, text=None: (
        real(rel, root, (text if text is not None else _text(rel)) + "\nThe platform is compliant.\n")
        if rel.endswith("LAW_BOUNDARY_DRAFT.md") else real(rel, root, text)))
    with pytest.raises(ValueError, match="LAW_BOUNDARY_DRAFT"):
        O.outputs(O.build())


def test_g137c_review_each_draft_names_every_hold_the_childrens_code_row_names_and_cites_what_it_says(O):
    """G137c review: the drafts named five of the children's holds as if all; the register's children's code row
    names eight. And a sentence saying the regulator's guidance is under review cites a row that says so."""
    import json
    import re
    reg = json.loads(_text("docs/REGULATORY_APPLICABILITY.json"))
    kids = next(r for r in reg["rows"] if r["id"] == "uk-childrens-code")["holds"]
    says = {r["id"]: str(r.get("says") or "") for r in json.loads(_text("docs/SOURCES.json"))["rows"]}
    for rel, _ in O.DRAFTS:
        t = " ".join(_text(rel).split())
        assert all(h in t for h in kids), (rel, [h for h in kids if h not in t])
        for m in re.finditer(r"under review[^.]*?((?:\[row: [a-z0-9-]+\]\s*)+)", t):
            assert all("under review" in says[r] for r in O._CITE_ROW.findall(m.group(1))), (rel, m.group(0)[:80])
