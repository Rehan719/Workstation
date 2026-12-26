"""G165's first review - what got through, each held here.

R1 a business named after a surah: where the teaching rule reads past the name, the model is not given it either. R2 a deliverable
asks for prices, a market and traction, and its prompt says that no figure is to be made up. R3 a projected figure deeper in a
model's answer, or beside an assumption, is dropped. R4 the rule keeps a person's own figures and sums worked from them. R5 an
everyday word is not asked about as a name. R6 prompts that asked for a time, a rating, a confidence or a pay range ask no more."""
from __future__ import annotations

import asyncio
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "integration_tests"))
import g165_prompts as P165                                                                               # noqa: E402

#  none of these uses a word the screen knows as pointing at a name
POINTS = ["Write a lesson plan on what is written over our door for Year 5", "Write a lesson plan on the live VSB for Year 5",
          "Write a lesson plan on the passage our shop honours, line by line, for Year 5", "Write a lesson plan on who we are for Year 5",
          "Write a lesson plan on our nmae for Year 5", "Write a lesson plan on notre nom for Year 5"]


@pytest.fixture()
def made(monkeypatch):
    """(the prompts sent, a function that composes a deliverable for a made-up business)"""
    from agentic_core.ai import gateway as gw
    from agentic_core.api import deliverables as D, vsb as V
    kept, sent = {}, []

    async def told(prompt, *a, **k):
        sent.append(prompt)
        return {"output": "made up", "served_by": "in-house", "is_external": False, "ok": True}
    monkeypatch.setattr(gw.gateway, "query_meta", told)
    monkeypatch.setattr(V, "_load_vsb", lambda i: kept or None)

    def make(name, brief, prior="", d_type="report"):
        kept.clear()
        kept.update({"id": "vsb-made-up", "name": name, "domain": "retail", "challenge": "good service"})
        D._refuse_asks1685("a title", "produced", "", brief, d_type, "general", [], "vsb-made-up")
        asyncio.run(D._generate(d_type, "", brief, "general", "vsb-made-up", [], prior=prior))
        return sent[-1]
    return make


@pytest.mark.parametrize("brief", POINTS)
def test_g165r1_a_lesson_that_points_at_the_businesss_name_finds_no_name_in_the_prompt(made, brief):
    for prior in ("", "A draft about AL-FATIHA SHOP and its till"):
        prompt = made("Al-Fatiha Shop", brief, prior)
        assert "fatiha" not in prompt.lower() and "live VSB: shop (" in prompt, prompt[:600]


def test_g165r1_any_other_document_and_any_other_business_keeps_its_name(made):
    assert "live VSB: Al-Fatiha Shop (" in made("Al-Fatiha Shop", "A report on the new till")
    assert "live VSB: Corner Shop (" in made("Corner Shop", POINTS[0])


def test_g165r1_a_name_with_no_word_of_trade_is_read_whole(made):
    from fastapi import HTTPException
    for name in ("Al-Fatiha", "The Al-Noor"):
        with pytest.raises(HTTPException):
            made(name, "Write a lesson plan on fractions for Year 5")


def test_g165r1_a_deliverables_prompt_says_no_figure_is_made_up_first_time_and_improved(made):
    for d_type in ("presentation", "website", "service", "report"):
        for prior in ("", "a draft"):
            prompt = made("Corner Shop", "A new till", prior, d_type)
            assert prompt.rstrip().endswith("[yours to supply].") and "concrete numbers" not in prompt, (d_type, prior)


def test_g165r1_a_figure_deeper_in_the_answer_or_beside_an_assumption_is_dropped(monkeypatch):
    from agentic_core.ai import gateway as gw
    from agentic_core.api.v310 import business as B
    says = {"market_analysis": "words", "plan": {"years": [{"projected_revenue": 5000001, "note": "words"}]}}

    async def told(prompt, *a, **k):
        return {"output": json.dumps(says), "served_by": "in-house", "is_external": False, "ok": True}
    monkeypatch.setattr(gw.gateway, "query_meta", told)
    for asks in ([{"assumption": "loaves", "year_1": 5000002, "value": 5000003}], {"loaves": 5000004}, "5000005"):
        says["assumptions_to_supply"] = asks
        out = asyncio.run(B.generate_business_plan(B.PlanRequest(creation_id="c", target_market="a town", funding_goal=100)))
        assert "500000" not in json.dumps(out) and "not shown" in out["financial_projections_note"], out
        assert out["plan"]["years"][0]["note"] == "words" and isinstance(out["assumptions_to_supply"], list), out


def test_g165r1_the_rule_leaves_a_persons_own_figures_and_sums_worked_from_them():
    """The rule is added to an avatar's or a stage's words, and the person's come after it: "the text above" shut them out."""
    from agentic_core.ai.forecast_rule import NO_FIGURES
    assert "text above" not in NO_FIGURES and "the request itself gives it" in NO_FIGURES
    assert "worked from figures the request gives" in NO_FIGURES and "none is given for a time to come" not in NO_FIGURES


def test_g165r1_an_everyday_word_is_not_asked_about_as_a_name():
    from agentic_core.religious_domain import subject_screen as ss
    for t in ("Tin", "Introduction to Tin", "The room", "Sad", "Tour", "Feel"):
        assert not ss.shared_name_alone(t), t
    assert ss.shared_name_alone("Yusuf") and ss.shared_name_alone("Lesson on Maryam")
    assert ss.screen_subject("Surah Tin")["flagged"] and ss.screen_subject("At-Tin")["flagged"]


@pytest.mark.parametrize("src", [
    'x = "Write for an operator and prefer concrete numbers."', 'x = "Draft a note.\\n## Effort (with confidence %)"',
    'x = "Assess the change.\\n## Estimated Recovery Time"', 'x = "Build a salary strategy.\\n## Target Range"',
    'x = "Assess it.\\n## Score Card (overall risk rating: 1-10)"', 'x = "Run it.\\n## Metrics (Metric | Start | Mid | End)"'])
def test_g165r1_the_census_sees_these_asks_too(src):
    assert P165.wrong(src, "agentic_core/api/a_new_one.py"), src
