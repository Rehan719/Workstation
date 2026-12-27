"""G165's second review, and its join with G162 (which holds G155) - what got through, each held here.

S1 the Qur'an's text in any field of an old bill or contract, folded, split or in an attachment's name, is held; S2 so is a
bill for a held contract whose own lines say nothing; S3 no stored record is changed by any of it. T1 a teaching document made
again is never given an earlier draft that holds religious teaching. F1 an assumption's figure is shown as the person's own
only where they gave it. F2 the census knows both rounds' rule by whatever name a module imports it, and no other.
F3 thirteen doors nobody listed, answered by a stand-in model that always makes figures up: none reaches the page unmarked.
Every "verse" here is made-up repeated letters; nothing connects outward."""
from __future__ import annotations

import asyncio
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "integration_tests"))
import g165_prompts as P165                                                                               # noqa: E402
from test_g165_what_it_says import VERSE, _invoice, fetched, one                                        # noqa: E402,F401
from test_mvp_spine import client                                                                        # noqa: E402,F401

_WORDS = VERSE.split()
#  the first shape of each letter as an old font's own code point (NFKC reads it as the plain letter)
_OLD_FONT = {0x628: 0xFE91, 0x62A: 0xFE97, 0x62B: 0xFE9B, 0x62C: 0xFE9F, 0x62F: 0xFEA9, 0x631: 0xFEAD}
#  the sign that stretches a word, and one vowel mark: two code points, no word (G183: apart, so no run of Arabic is written)
STRETCH = chr(0x640)
A_VOWEL = chr(0x64E)


def _line(text):
    return {"description": text, "amount_wst": 5.0}


HELD = {
    "in an old font's letters": {"lines": [_line(VERSE.translate(_OLD_FONT))]},
    "stretched and marked": {"lines": [_line((STRETCH + A_VOWEL).join(VERSE))]},
    "as web entities": {"lines": [_line("".join(f"&#{ord(c)};" if c != " " else c for c in VERSE))]},
    "a word on each line": {"lines": [_line(w) for w in _WORDS]},
    "between other words": {"lines": [_line(" and then ".join(_WORDS))]},
    "an attachment's name": {"lines": [_line("printing")], "attachments": [{"name": VERSE + ".pdf", "size": 3}]},
    "a note an old record holds": {"lines": [_line("printing")], "note": {"by": "a person", "text": VERSE}},
}


@pytest.mark.parametrize("where", list(HELD))
def test_g165r2_an_old_bill_is_held_wherever_and_however_it_carries_the_text(one, where):
    I, keep, path = one
    was = keep(_invoice("approved", **HELD[where]))
    got = I.read("inv-0123456789")
    assert got["not_for_sale"]["held"] and "neither paid nor delivered" in got["reads_basis"], where
    with pytest.raises(I.InvoiceRefused, match="Nothing was paid"):
        I.claim("inv-0123456789", "t")
    was_draft = keep(_invoice("draft", **HELD[where]))
    with pytest.raises(I.InvoiceRefused, match="Not approved"):
        I.approve("inv-0123456789", "a person", "read")
    assert path.read_bytes() == was_draft and was != was_draft, "S3"


def test_g165r2_a_bill_that_spells_the_text_out_a_letter_at_a_time_is_held(one):
    from agentic_core.religious_domain import api as Q
    verse = VERSE + " " + " ".join(reversed(_WORDS))                    # more letters than SOURCE_TEXT_LETTERS
    (Q._QURAN_CACHE / "ayah_full_1_2_quran-simple.json").write_text(json.dumps({"data": {"data": {"text": verse}}}), "utf-8")
    I, keep, _path = one
    keep(_invoice("approved", lines=[_line(" ".join(verse.replace(" ", "")))]))
    assert I.read("inv-0123456789")["not_for_sale"]["held"]
    with pytest.raises(I.InvoiceRefused, match="Nothing was paid"):
        I.claim("inv-0123456789", "t")


def test_g165r2_a_bill_for_a_held_contract_is_not_paid_and_one_for_any_other_is(one, monkeypatch):
    from agentic_core.api import economy as E
    I, keep, path = one
    kept = [{"id": "ctr-x", "client_vsb": "vsb-b", "provider_vsb": "vsb-a", "brief": "Print " + VERSE, "status": "delivered"}]
    monkeypatch.setattr(E, "_read_contracts", lambda *a, **k: json.loads(json.dumps(kept)))
    bill = {"lines": [_line("work as agreed")], "contract_id": "ctr-x"}
    was = keep(_invoice("approved", **bill))
    assert I.read("inv-0123456789")["not_for_sale"]["held"]
    with pytest.raises(I.InvoiceRefused, match="not for sale"):
        I.claim("inv-0123456789", "t")

    def broken(*a, **k):
        raise OSError("made up")
    monkeypatch.setattr(E, "_read_contracts", broken)
    with pytest.raises(I.InvoiceRefused, match="could not be read"):
        I.claim("inv-0123456789", "t")
    assert "not_for_sale" not in I.read("inv-0123456789") and path.read_bytes() == was
    for rows in ([], [{**kept[0], "brief": "a plain sign"}]):
        monkeypatch.setattr(E, "_read_contracts", lambda *a, **k: rows)
        keep(_invoice("approved", **bill))
        assert I.claim("inv-0123456789", "t")["state"] == "claimed", rows


def test_g165r2_an_old_contract_is_read_whole(fetched, monkeypatch):
    from fastapi import HTTPException
    from agentic_core.api import economy as E
    plain = {"id": "ctr-x", "client_vsb": "a", "provider_vsb": "b", "brief": "a plain sign", "price_wst": 5, "status": "accepted"}
    assert "not_for_sale" not in E._public_contract(plain)
    for more in ({"title": VERSE}, {"attachments": [{"file_name": VERSE + ".docx"}]}, {"delivery": {"note": VERSE}}):
        c = {**plain, **more}
        was = json.dumps(c)
        assert E._public_contract(c)["not_for_sale"]["held"], more
        for what in ("delivered", "paid"):
            with pytest.raises(HTTPException, match="Held"):
                E._refuse_held_contract(c, what)
        assert json.dumps(c) == was, "S3"


# ═══ T1 the earlier draft of a teaching document ═══
def test_g165r2_a_teaching_document_made_again_is_not_given_a_draft_that_holds_religious_teaching(monkeypatch):
    from agentic_core.ai import gateway as gw
    from agentic_core.api import deliverables as D, vsb as V
    sent = []

    async def told(prompt, *a, **k):
        sent.append(prompt)
        return {"output": "made up", "served_by": "in-house", "is_external": False, "ok": True}
    monkeypatch.setattr(gw.gateway, "query_meta", told)
    shop = {"id": "vsb-made-up", "name": "Al-Fatiha Shop", "domain": "retail", "challenge": "good service"}
    monkeypatch.setattr(V, "_load_vsb", lambda i: shop if i else None)

    def again(prior, brief="Write a lesson plan on fractions for Year 5", vsb=None):
        got = asyncio.run(D._generate("report", "", brief, "general", vsb, [], prior=prior))
        return sent[-1], got
    for vsb, prior in ((None, "## Aim\nExplain the tafsir of the opening surah"), (None, "Teach each pupil tajweed"),
                       ("vsb-made-up", "The Al Fatiha shop and what its name teaches"), ("vsb-made-up", "On Al-F\u0101ti\u1e25ah")):
        prompt, got = again(prior, vsb=vsb)
        assert prior[:40] not in prompt and "fatiha" not in prompt.lower(), (prior, prompt[:400])
        assert "brief alone" in got["ai_provenance"]["draft_left_out"] and got["improved_from_prior"] is False, prior
    prompt, got = again("Halves and quarters of a cake")
    assert "Halves and quarters" in prompt and got["improved_from_prior"] and "draft_left_out" not in got["ai_provenance"]
    #  a document that asks for no teaching is improved from its draft, as before
    assert "Al-Fatiha Shop sells" in again("Al-Fatiha Shop sells rugs", "A report on the new till", "vsb-made-up")[0]


# ═══ F1, F2 the figures ═══
def test_g165r2_a_stated_figure_is_the_persons_or_the_row_says_not_stated():
    from agentic_core.ai.forecast_rule import assumptions_asked

    def stated(s, *said):
        return assumptions_asked([{"assumption": "x", "stated": s}], *said)[0]["stated"]
    said = ("We sell 1,200 loaves a month at \u00a33.50, and pay two bakers", 100)
    for own in ("1200 a month", "1,200", "\u00a33.50", "two", 100):
        assert stated(own, *said) == str(own), own
    for made_up in ("12,000", "\u00a33.75", "3", "\u00a35m", "1200 rising to 9000", "three", "five million", "a healthy margin", None, "",
                    ["1200"], {"v": 1200}, True):
        assert stated(made_up, *said) == "not stated", made_up


def test_g165r2_the_census_knows_the_rule_by_its_import_alone():
    prompt = 'x = "Draft a pricing page for the shop." + _F'
    rule = "from agentic_core.ai.figures_rule import SAID_TO_THE_MODEL as _F\n"
    assert not P165.wrong(rule + prompt, "agentic_core/api/a_new_one.py")
    assert P165.wrong('_F = "be bold"\n' + prompt, "agentic_core/api/a_new_one.py")
    table = '_P = {"a": "Draft a pricing page for the shop."}\n'
    assert P165.wrong(rule + table, "agentic_core/api/a_new_one.py")
    assert not P165.wrong(rule + table + "_P = {k: v + _F for k, v in _P.items()}", "agentic_core/api/a_new_one.py")
    assert P165.wrong(rule + table + "_Q = {k: v + _F for k, v in _P.items()}", "agentic_core/api/a_new_one.py")
    assert P165.wrong(rule + table + "_P = {k: v + _F for k, v in _P.items() if k != 'a'}", "agentic_core/api/a_new_one.py")
    assert P165.wrong(rule + 'x = "Draft a plan.\\n## Year 1 sales (your best estimate)" + _F', "agentic_core/api/a_new_one.py")


# ═══ F3 ten doors nobody listed, a model that always makes figures up ═══
#  no figure here is one a count of the platform's own could be (2026-12-27): with 17 kept operations the Chief's own prompt said
#  "17 runs", a number in the prompt is a given one by the rule, and this test failed after others and passed alone. The words are as
#  long as they were: some doors show a piece cut to a length, and a cut that falls before a mark is FU-3491
MADE_UP = ("## Summary\nA good plan. The market is worth \u00a34,731,000 and grew 7.4% a year. Your revenue in year 1 will be "
           "\u00a3127,350 from 640 customers.\n## Costs\n- oven unit | 2 x 45.50 | 91.00\nBudget: 23,900 pounds. Typical salary range: "
           "\u00a361,400 to \u00a372,800. A fee is \u00a34.95 a month.\n## ROI\nReturn on the money 4.6%. Payback: 14.5 months. Savings of "
           "$8,250. NPV 91500. Valuation: 2.3m.\n")
#  what may stand only with the words "not in what you gave" straight after it, or not at all
_FIGURE = ["4,731,000", "7.4%", "127,350", "45.50", "91.00", "23,900 pounds", "61,400", "72,800", "\u00a34.95", "4.6%", "14.5 months",
           "8,250", "91500", "2.3m"]
DOORS = {
    "/api/v1/employment/career-path": {"current_role": "a baker", "target_role": "a head baker"},
    "/api/v1/employment/salary-negotiation": None, "/api/v1/employment/application": None, "/api/v1/mgmt/risk-register": None,
    "/api/v1/mega-project/synthesise": None, "/api/v1/incubator/evolve": None, "/api/v1/petri/culture": None,
    "/api/v1/generator/produce": None, "/api/v1/factory/produce": None, "/api/v1/board/chief/instruct": None,
    "/api/v1/intelligence/nexus": None, "/api/v1/intelligence/mjm": None, "/api/v1/forge/run": None}


def _body(api, path):
    comps = api["components"]["schemas"]

    def fill(s):
        s = comps[s["$ref"].split("/")[-1]] if "$ref" in s else s
        s = s["anyOf"][0] if "anyOf" in s else s
        if s.get("enum"):
            return s["enum"][0]
        if "properties" in s:
            return {k: fill(v) for k, v in s["properties"].items() if k in s.get("required", [])}
        return {"integer": 3, "number": 3.0, "boolean": False, "array": []}.get(s.get("type"), "a made-up bakery in a small town")
    return fill(api["paths"][path]["post"]["requestBody"]["content"]["application/json"]["schema"])


def _shown(r):
    """An answer's words as a page shows them: a document's, or a stream's put together."""
    if "event-stream" not in r.headers.get("content-type", ""):
        return json.dumps(r.json(), ensure_ascii=False)
    rows = [x[5:].strip() for x in r.text.splitlines() if x.startswith("data:")]
    got = [json.loads(x) for x in rows if x[:1] == "{"]
    return "".join(str(g.get("token") or "") for g in got) + "\n" + json.dumps(
        [{k: v for k, v in g.items() if k != "token"} for g in got], ensure_ascii=False)


def known(text):
    """The made-up figures a text shows as if they were known."""
    return [f for f in _FIGURE for at in [i for i in range(len(text)) if text.startswith(f, i)]
            if "not in what you gave" not in text[at + len(f):at + len(f) + 40]]


def test_g165r2_no_door_shows_a_figure_a_model_made_up_as_if_it_were_known(client, monkeypatch):
    from agentic_core.ai import gateway as gw
    from agentic_core.ai.native import orchestrator as OR

    async def answers(prompt, *a, **k):
        return {"output": MADE_UP, "served_by": "ollama:made-up", "is_external": False, "final": MADE_UP, "trace": [], "nodes": [],
                "members": []}
    for kind in gw.GOVERNED_KINDS:
        monkeypatch.setattr(OR, kind, answers, raising=False)
    api, left = client.app.openapi(), {}
    for door, body in DOORS.items():
        r = client.post(door, json=body or _body(api, door))
        assert r.status_code == 200, (door, r.text[:300])
        page = _shown(r)
        assert "not in what you gave" in page, (door, page[:900])           # the stand-in's words did reach the page
        if known(page):
            left[door] = sorted(set(known(page)))
    assert not left, json.dumps(left)


def test_g165r2_the_rule_marks_what_it_must_and_leaves_what_was_given():
    from agentic_core.ai import answer_figures as AF
    from agentic_core.ai.figures_rule import SAID_TO_THE_MODEL
    from agentic_core.ai.forecast_rule import NO_FIGURES
    for rule in (NO_FIGURES, SAID_TO_THE_MODEL):
        out, did = AF.check(MADE_UP, "Plan it.\na bakery" + rule, ("a bakery",))
        assert not known(out) and "| 2 x not stated | not stated" in out and did["withheld"], out
        for size in (1, 7, 50):                                            # a stream says the same, a figure cut anywhere
            r = AF.Reader("Plan it.\na bakery" + rule, ("a bakery",))
            assert "".join(r.feed(MADE_UP[i:i + size]) for i in range(0, len(MADE_UP), size)) + r.close() == out, size
        ask = "trays cost 4 and an oven costs \u00a345.50, the fee is \u00a349"
        given = "- oven | 2 x 45.50 | 91.00\n- tray | 3 x 4 | 12\nTotal: 103.00\nThe fee is \u00a349. Bake 40 loaves by 2027.\n"
        assert AF.check(given, "Plan it.\n" + ask + rule, (ask,)) == (given, None)
    #  a call without the rule reads as it did: a price in an answer about no business stays as written
    plain = "A good oven's fee is \u00a349."
    assert AF.check(plain, "Which oven?", ("Which oven?",)) == (plain, None)


def test_g195_fu3491_a_figure_cut_from_its_mark_is_made_up_still(monkeypatch):
    """FU-3491's second half: a step that takes the first so many characters of an earlier answer cannot part a figure from
    its mark. Whole, streamed and inside a document; the person's own words still give it."""
    from agentic_core.ai import answer_figures as AF
    from agentic_core.ai.forecast_rule import NO_FIGURES
    ask = "Plan it." + NO_FIGURES
    line = "A good start. The fee for the stall is \u00a349 a month. The oven will cost you about \u00a3950 in all."
    answer = "Keep \u00a349 for the stall and \u00a3950 for the oven."
    piece = "Earlier step: " + line[:line.index(" a month")]
    monkeypatch.setattr(AF, "_LATELY", {})
    #  with nothing marked before, a figure in the prompt is given
    assert AF.check(answer, piece + "\n" + ask, ("a bakery",))[1]["marked"] == 1
    for made in ("whole", "stream", "document"):
        monkeypatch.setattr(AF, "_LATELY", {})
        if made == "whole":
            shown = AF.check(line, ask, ("a bakery",))[0]
        elif made == "stream":
            r = AF.Reader(ask, ("a bakery",))
            shown = "".join(r.feed(line[i:i + 7]) for i in range(0, len(line), 7)) + r.close()
        else:
            shown = json.loads(AF.check(json.dumps({"a": "Words.", "b": line}), ask, ("a bakery",))[0])["b"]
        assert shown.count("not in what you gave") == 2, (made, shown)
        assert not any(isinstance(k, str) or b"stall" in k for k in AF._LATELY), "the words were kept"
        for fig in ("\u00a349", "\u00a3950"):                              # cut straight after each figure, before its mark
            cut = "Earlier step: " + shown[:shown.index(fig) + len(fig)]
            assert not cut.endswith("]")
            out, did = AF.check(f"Keep {fig} for it.", cut + "\n" + ask, ("a bakery",))
            assert did and did["marked"] == 1, (made, fig, out)
            assert AF.check(f"Keep {fig} for it.", cut + "\n" + ask, (f"I have {fig}",))[1] is None, (made, fig)
        #  the same sum said elsewhere, with other words before it, is given; and a mark is forgotten in time
        assert AF.check(own := "Keep \u00a349 for it.", "The owner wrote rent of \u00a349\n" + ask, ("a bakery",)) == (own, None)
        old = {k: v - AF.MARKED_FOR - 1 for k, v in AF._LATELY.items()}
        monkeypatch.setattr(AF, "_LATELY", old)
        assert AF.check(own, "Earlier step: A good start. The fee for the stall is \u00a349\n" + ask, ("a bakery",)) == (own, None)
    monkeypatch.setattr(AF, "_LATELY", {})
    monkeypatch.setattr(AF, "MARKED_MOST", 3)
    for i in range(9):
        AF._remember("one two three four", str(100 + i))
    assert len(AF._LATELY) == 3


def test_g195r1_one_persons_made_up_figure_never_marks_anothers_own(monkeypatch):
    from agentic_core.ai import answer_figures as AF
    from agentic_core.ai.forecast_rule import NO_FIGURES
    from agentic_core.api import _ai_provenance as P
    from agentic_core.auth import core
    monkeypatch.setattr(AF, "_LATELY", {})
    monkeypatch.setattr(core, "auth_enabled", lambda: True)
    line, own = "A good start. The fee for the stall is \u00a349 a month.", "Keep \u00a349 for it."
    kept = "Their plan: the fee for the stall is \u00a349\n" + NO_FIGURES
    token = P._REQUEST_USER.set("made-up-a")
    try:
        assert AF.check(line, "Plan it." + NO_FIGURES, ("a bakery",))[1]["marked"] == 1
        assert AF.check(own, kept, ("my plan",))[1]["marked"] == 1
        P.set_request_user("made-up-b")
        assert AF.check(own, kept, ("my plan",)) == (own, None), "another person's own figure was called made up"
        P.set_request_user("")
        AF._LATELY.clear()
        AF.check(line, "Plan it." + NO_FIGURES, ("a bakery",))
        assert AF._LATELY == {}, "remembered for nobody known"
    finally:
        P._REQUEST_USER.reset(token)


def test_g165r2_a_figure_marked_at_one_step_is_not_given_to_the_next():
    from agentic_core.ai import answer_figures as AF
    from agentic_core.ai.forecast_rule import NO_FIGURES
    before = "Earlier step: The fee is \u00a349 [not in what you gave] a month. The budget is \u00a3950 [this figure was not in wh"
    answer = "The fee is \u00a349 a month and the budget is \u00a3950."
    out, did = AF.check(answer, before + "\nPlan it." + NO_FIGURES, ("a bakery",))
    assert did["marked"] == 2 and out.count("not in what you gave") == 2, out
    out, did = AF.check(answer, before + "\nA piece cut short: The fee is \u00a349" + NO_FIGURES, ("a bakery",))
    assert did["marked"] == 2, out
    #  the person's own words still give it, and so does the entity's own record beside other marks
    assert AF.check(answer, before + NO_FIGURES, ("a fee of \u00a349 and a budget of \u00a3950",)) == (answer, None)
    own = "The rent is \u00a3700."
    assert AF.check(own, before + "\nRecord: rent \u00a3700" + NO_FIGURES, ("a bakery",)) == (own, None)
