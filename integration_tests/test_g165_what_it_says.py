"""G165 - what the platform may say, closed before the code is frozen for the final audit.

(1) FU-3443: no prompt of the platform's own asks a model for a figure nobody measured, and each that speaks of money says
that none is to be made up; the routes that asked drop one a model gives all the same.
(2) FU-3441: an approved invoice or accepted contract carrying the Qur'an's sourced text is named to who holds it, never
changed, and neither paid nor delivered; the faith's words are read in Arabic letters; the pinned text is compared whole.
(3) FU-3070, FU-2933: a teaching form's field that is only a name a surah and a person share is asked about; a board's
question about a prayer by its name waits for a person. (4) FU-3470: a business's own name that holds a surah's.
FU-2943's part was taken out by the second review: G181 repairs those two screens.
Every Arabic word here is a dictionary word or made of code points, and no line of any text; nothing connects outward."""
from __future__ import annotations

import asyncio
import copy
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "integration_tests"))
import g165_more_words as M165                                                                            # noqa: E402
import g165_prompts as P165                                                                               # noqa: E402
from test_mvp_spine import client                                                              # noqa: E402,F401
_L = [chr(0x628), chr(0x62A), chr(0x62B), chr(0x62C), chr(0x62F), chr(0x631)]
VERSE = " ".join(ch * 3 for ch in _L)                                         # a made-up "verse" of repeated letters
VERSE2 = " ".join(ch * 4 for ch in reversed(_L))                              # another, in the made-up pinned file alone


# ═══ (1) the platform's own prompts (FU-3443) ═══
def test_g165_fu3443_no_prompt_of_the_product_asks_for_a_figure_nobody_measured():
    """C1 every prompt in the product, found by its shape, name or use; C2 every exception still stands for something."""
    seen, bad, used = 0, [], set()
    for p in P165.product_files(ROOT):
        src, rel = p.read_text(encoding="utf-8-sig"), p.relative_to(ROOT).as_posix()
        for _line, words, _says in P165.prompts_in(src):
            seen += 1
            used |= {k for k in P165.LEFT if k[0] == rel and words.lstrip().startswith(k[1])}
        bad += [(rel, *w) for w in P165.wrong(src, rel)]
    assert not bad, ("C1", bad[:12])
    assert seen > 500, seen
    assert used == set(P165.LEFT), ("C2: an exception for a prompt that is gone", set(P165.LEFT) - used)
    from agentic_core.ai.forecast_rule import NO_FIGURES
    assert "Make up no figure" in NO_FIGURES and "[yours to supply]" in NO_FIGURES


@pytest.mark.parametrize("src", [
    'x = "Write a plan. Give Year 1 to Year 3 revenue projections."',
    'SALES_PROMPT = "a one page note with the TAM in it"',
    'async def f(g, t):\n    return await g.query_meta(f"about {t}: state the revenue potential")',
    'x = ("Draft a pricing page for the shop.\\n" + rules)',
    'x = "Design the business model. Be specific with numbers." + NO_FIGURES'])
def test_g165_fu3443_a_new_prompt_that_asks_is_seen_wherever_it_is_written(src):
    assert P165.wrong("from agentic_core.ai.forecast_rule import NO_FIGURES\n" + src, "agentic_core/api/a_new_one.py")


def test_g165_fu3443_a_prompt_that_carries_the_rule_and_ordinary_text_are_not_flagged():
    for src in ('x = "Draft a pricing page for the shop." + NO_FIGURES', 'x = "Write a note. Give no forecast figure."',
                '"""Generate revenue projections."""', 'label = "Revenue"', 'x = "Draft a letter to a neighbour."'):
        assert not P165.wrong("from agentic_core.ai.forecast_rule import NO_FIGURES\n" + src, "agentic_core/api/a_new_one.py"), src


def test_g165_fu3443_a_figure_a_model_gives_unasked_is_dropped_and_said(client, monkeypatch):
    from agentic_core.ai import gateway as gw
    asked = []
    says = {"title": "A made-up bakery", "market_summary": "words", "projections": {"year_1": 5000000}, "roi_analysis": "words",
            "sim_results": {"ese_adoption": {"early_adopter": {"revenue": 77}}}, "market_analysis": "words",
            "financial_projections": [{"period": "Q1", "revenue": 5000000}],
            "scenarios": [{"name": "a wet summer", "what_changes": "words", "sim_results": {"gain": 5000000}}]}
    rows = [{"assumption": "loaves a day", "why_it_matters": "sets the takings", "stated": "5000000", "value": 5000000}, 7,
            {"assumption": "the price", "stated": "\u00a33"}, {"assumption": "the rent", "stated": 5000000}, {"assumption": "staff",
             "stated": "five million"}, {"assumption": "days", "stated": ["5000000"]}]
    says["assumptions"] = says["assumptions_to_fill_in"] = rows
    want = [{"assumption": "loaves a day", "why_it_matters": "sets the takings", "stated": "not stated"},
            {"assumption": "the price", "stated": "\u00a33"}, *({"assumption": a, "stated": "not stated"} for a in ("the rent", "staff", "days"))]

    async def told(prompt, *a, **k):
        asked.append(prompt)
        return {"output": json.dumps(says), "served_by": "in-house", "is_external": False, "ok": True}

    async def told_text(prompt, *a, **k):
        return (await told(prompt))["output"]
    monkeypatch.setattr(gw.gateway, "query_meta", told)
    monkeypatch.setattr(gw.gateway, "query", told_text)
    ask = "a bakery that sells a loaf at \u00a33"
    r = client.post("/api/v1/synthesis/generate", json={"content_ids": [], "instructions": ask, "output_type": "simulation"})
    assert r.status_code == 200, r.text[:300]
    body = json.loads(r.json()["content"])
    assert not {"projections", "sim_results", "roi_analysis"} & set(body) and "not shown" in body["figures_note"], body
    assert body["assumptions"] == want and body["scenarios"] == [{"name": "a wet summer", "what_changes": "words"}], body
    from agentic_core.api.v310 import business as B
    out = asyncio.run(B.generate_business_plan(B.PlanRequest(creation_id="c", target_market=ask, funding_goal=100)))
    assert "financial_projections" not in out and "not shown" in out["projections_note"], out
    assert out["assumptions_to_fill_in"] == want and "5000000" not in json.dumps(out) + r.text and "five million" not in json.dumps(out)
    from agentic_core.ai.figures_rule import SAID_TO_THE_MODEL
    assert asked and all(SAID_TO_THE_MODEL in p for p in asked)


# ═══ (2) the Qur'an's sourced text and a price (FU-3441) ═══
@pytest.fixture()
def fetched(tmp_path, monkeypatch):
    from agentic_core.religious_domain import api as Q
    (tmp_path / "quran_cache").mkdir()
    (tmp_path / "quran_cache/ayah_full_1_1_quran-simple.json").write_text(json.dumps({"data": {"data": {"text": VERSE}}}), "utf-8")
    monkeypatch.setattr(Q, "_QURAN_CACHE", tmp_path / "quran_cache")


def _invoice(state, **kw):
    return {"invoice_id": "inv-0123456789", "issuer_vsb": "vsb-a", "payer_vsb": "vsb-b", "number": "1", "contract_id": None,
            "lines": [{"description": "Print " + VERSE, "amount_wst": 5.0}], "total_wst": 5.0, "currency": "WST",
            "state": state, "raised_by": "a person", "raised_at": "2026-01-01T00:00:00Z", **kw}


@pytest.fixture()
def one(tmp_path, monkeypatch, fetched):
    from agentic_core.economy import invoices as I
    monkeypatch.setattr(I, "_path", lambda: tmp_path / "invoices.json")

    def keep(inv):
        (tmp_path / "invoices.json").write_text(json.dumps({"invoices": {inv["invoice_id"]: inv}}), "utf-8")
        return (tmp_path / "invoices.json").read_bytes()
    return I, keep, tmp_path / "invoices.json"


def test_g165_fu3441_an_invoice_approved_before_the_rule_is_named_kept_and_not_paid(one, monkeypatch):
    """I1 it is read with why, in the list too; I2 not paid; I3 a draft is not approved; I4 nothing stored is changed; I5 one
    whose money already left is completed; I6 with the ledger unreadable it is not paid; I7 a plain invoice is as it was."""
    I, keep, path = one
    was = keep(_invoice("approved"))
    got = I.read("inv-0123456789")
    assert got["not_for_sale"]["held"] and "neither paid nor delivered" in got["reads_basis"] and got["reads"] == "approved", "I1"
    assert I.listing()[0]["not_for_sale"] == got["not_for_sale"], "I1"
    with pytest.raises(I.InvoiceRefused, match="not for sale"):
        I.claim("inv-0123456789", "t")
    assert path.read_bytes() == was, "I4"
    was = keep(_invoice("draft"))
    with pytest.raises(I.InvoiceRefused, match="Not approved"):
        I.approve("inv-0123456789", "a person", "read")
    assert path.read_bytes() == was, "I4"
    keep(_invoice("approved", settling={"claim": None, "transfer_id": "xfer-0123456789", "at_epoch": 0}))
    monkeypatch.setattr(I, "_payer_posting", lambda inv: {"posting_id": "p"})
    assert I.claim("inv-0123456789", "t")["transfer_id"] == "xfer-0123456789", "I5"

    def broken(inv):
        raise OSError("made up")
    monkeypatch.setattr(I, "_payer_posting", broken)
    was = keep(_invoice("approved", settling={"claim": None, "transfer_id": "xfer-0123456789", "at_epoch": 0}))
    with pytest.raises(I.InvoiceRefused):
        I.claim("inv-0123456789", "t")
    assert path.read_bytes() == was, "I6"
    monkeypatch.setattr(I, "_payer_posting", lambda inv: None)
    keep(_invoice("approved", lines=[{"description": "a plain sign", "amount_wst": 5.0}]))
    assert "not_for_sale" not in I.read("inv-0123456789") and I.claim("inv-0123456789", "t")["state"] == "claimed", "I7"


def test_g165_fu3441_a_contract_accepted_before_the_rule_is_named_kept_and_neither_delivered_nor_paid(fetched, monkeypatch):
    from fastapi import HTTPException
    from agentic_core.api import economy as E
    from agentic_core.economy import transfers as T
    c = {"id": "ctr-x", "client_vsb": "a", "provider_vsb": "b", "brief": "Print " + VERSE, "price_wst": 5, "status": "accepted"}
    for n in ("_require_economy_access", "_require_known_party", "_contract_ueg"):
        monkeypatch.setattr(E, n, lambda *a, **k: None)
    wrote = []
    monkeypatch.setattr(E, "_read_contracts", lambda *a, **k: [c])
    monkeypatch.setattr(E, "_find_contract", lambda rows, cid, user=None: c)
    monkeypatch.setattr(E, "_mutate_contracts", lambda fn, **k: wrote.append(1))
    kept = copy.deepcopy(c)
    shown = E._public_contract(c)
    assert shown["not_for_sale"]["held"] and "neither paid nor delivered" in shown["not_for_sale"]["said"]
    with pytest.raises(HTTPException) as no:
        asyncio.run(E.deliver_contract("ctr-x", None))
    assert no.value.status_code == 409 and "Not delivered. Held" in no.value.detail
    c["status"] = kept["status"] = "delivered"
    with pytest.raises(HTTPException) as no:
        asyncio.run(E.settle_contract("ctr-x", None))
    assert no.value.status_code == 409 and "Not paid. Held" in no.value.detail and wrote == [] and c == kept
    #  a settlement already debited is let through to be completed; one that did not leave, or is not known, is not
    c["settling"] = {"transfer_id": "xfer-1"}
    monkeypatch.setattr(T, "debit_posted", lambda v, x: True)
    E._refuse_held_contract(c, "paid")

    def broken(v, x):
        raise OSError("made up")
    for read, code, words in ((lambda v, x: False, 409, "Not paid. Held"), (broken, 503, "ledger could not be read (OSError)")):
        monkeypatch.setattr(T, "debit_posted", read)
        with pytest.raises(HTTPException) as no:
            asyncio.run(E.settle_contract("ctr-x", None))
        assert no.value.status_code == code and words in no.value.detail and wrote == [], no.value.detail
    assert "not_for_sale" not in E._public_contract({**c, "brief": "a plain sign"})


@pytest.mark.parametrize("broken", ("cut short", "not text", "a folder in its place", "the pinned file"))
def test_g183_a_held_bill_is_not_payable_when_the_copy_it_is_compared_with_cannot_be_read(one, tmp_path, monkeypatch, broken):
    """The copy that shows a bill or a contract carries the text was passed over when it could not be read, so the record was
    clear, payable and deliverable again. Not known is refused, and says why; a record with no such words is untouched; and
    once the copy is read again the first reason is back."""
    from fastapi import HTTPException
    from agentic_core.ai import quran_arabic_gate as gate
    from agentic_core.api import economy as E
    from agentic_core.economy import not_for_sale as N
    I, keep, path = one
    f = tmp_path / "quran_cache/ayah_full_1_1_quran-simple.json"
    was = f.read_bytes()
    if broken == "the pinned file":
        f.unlink()
        monkeypatch.setattr(gate, "tracked_pins", lambda *a: {"made-up": "0" * 64})
    elif broken == "a folder in its place":
        f.unlink()
        f.mkdir()
    else:
        f.write_bytes(was[:-9] if broken == "cut short" else b"\xff\xfe\x00")
    bill = keep(_invoice("approved"))
    with pytest.raises(I.InvoiceRefused, match="not known"):
        I.claim("inv-0123456789", "t")
    assert path.read_bytes() == bill
    c = {"id": "ctr-x", "client_vsb": "a", "provider_vsb": "b", "brief": "Print " + VERSE, "price_wst": 5, "status": "delivered"}
    for what in ("paid", "delivered"):
        with pytest.raises(HTTPException) as no:
            E._refuse_held_contract(c, what)
        assert no.value.status_code == 409 and "could not be read" in no.value.detail and "until then" in no.value.detail
    E._refuse_held_contract({**c, "brief": "a plain sign"}, "paid")
    keep(_invoice("approved", lines=[{"description": "a plain sign", "amount_wst": 5.0}]))
    assert I.claim("inv-0123456789", "t")["state"] == "claimed"
    if broken == "cut short":
        f.write_bytes(was + b" ")
        assert "from its source" in N.source_text_in(VERSE)


def _w(*codes):
    return "".join(map(chr, codes))


QURAN, ISM, HADITH, TAFSIR = _w(0x627, 0x644, 0x642, 0x631, 0x622, 0x646), _w(0x645, 0x635, 0x62D, 0x641), _w(
    0x62D, 0x62F, 0x64A, 0x62B), _w(0x62A, 0x641, 0x633, 0x64A, 0x631)


def test_g165_fu3441_the_faiths_words_are_read_in_arabic_letters_and_everyday_words_are_not():
    from agentic_core.economy import not_for_sale as N
    marked = _w(0x642, 0x64F, 0x631, 0x652, 0x622, 0x646)                          # with its vowel marks
    persian = _w(0x642, 0x631, 0x622, 0x646, 0x6CC)
    for name, word in (("Qur'an", QURAN), ("Qur'an", marked), ("Qur'an", persian), ("mushaf", ISM), ("tafsir", TAFSIR),
                       ("recitation", _w(0x62A, 0x644, 0x627, 0x648, 0x629)), ("hadith", HADITH + " " + _w(0x634, 0x631, 0x64A, 0x641))):
        assert N.arabic_faith_term("x " + word) == name, name
        ex = N.named_exclusion({"title": word})
        assert ex and ex["id"] == "faith_content" and "in Arabic letters" in ex["named_by"]["term"], name
        assert "not for sale" in N.sale_refusal(word), name
    furniture, dreams = _w(0x623, 0x62B, 0x627, 0x62B), _w(0x627, 0x644, 0x623, 0x62D, 0x644, 0x627, 0x645)
    for plain in (furniture + " " + HADITH, TAFSIR + " " + dreams, "a plain sign", "", None):    # modern furniture; dreams
        assert N.arabic_faith_term(plain) is None and N.named_exclusion({"title": plain}) is None, ascii(plain)


def test_g165_fu3441_the_whole_pinned_text_is_compared_where_one_is_held_and_the_limit_is_said_where_a_seller_reads(
        tmp_path, monkeypatch):
    from agentic_core.ai import quran_arabic_gate as G
    from agentic_core.economy import not_for_sale as N
    from agentic_core.religious_domain import api as Q
    monkeypatch.setattr(Q, "_QURAN_CACHE", tmp_path / "none")
    monkeypatch.setattr(G, "tracked_pins", lambda root=None: {})
    N._whole_text.cache_clear()
    assert N.source_text_in(VERSE2) is None
    monkeypatch.setattr(G, "tracked_pins", lambda root=None: {"a_made_up_file.txt": "0"})
    monkeypatch.setattr(G, "dataset", lambda *a, **k: {(1, 1): VERSE2})
    try:
        assert N.source_text_in("a line: " + VERSE2), "a verse never fetched, known by the pinned file"
        assert N.source_text_in("A community repair plan") is None
    finally:
        N._whole_text.cache_clear()
    assert "holds no copy of" in N.NOT_SEEN and N.register()["not_seen"] == N.NOT_SEEN
    src = ROOT / "apps/workstation-superapp/src/pages"
    assert "a verse this platform holds no copy of" in (src / "marketplace/LivingMarketplace.tsx").read_text("utf-8")
    assert "not_for_sale" in (src / "enterprise/ServiceContracts.tsx").read_text("utf-8")


# ═══ (3) a surah named as a person is; a ruling asked on a board ═══
def test_g165_fu3070_a_teaching_field_that_is_only_a_shared_name_is_asked_about_and_nothing_says_which(client):
    from agentic_core.religious_domain import subject_screen as ss
    assert not [t for t in M165.SHARED if not ss.shared_name_alone(t)]
    assert not [t for t in M165.SAYS_WHO if ss.shared_name_alone(t)]
    H = {"subject": "English", "level": "adult"}
    for path, body in (("curriculum", {**H, "subject": "Yusuf"}), ("lesson-plan", {**H, "topic": "Lesson on Maryam"}),
                       ("assessment", {**H, "topic": "Ibrahim", "assessment_type": "quiz"})):
        r = client.post(f"/api/v1/education/{path}", json=body)
        assert r.status_code == 409, (path, r.status_code, r.text[:300])
        d = r.json()["detail"]
        assert d["matched"] == [ss.SHARED_NAME_MATCHED] and "cannot tell which" in d["message"] and "Nothing was composed" in d["message"]
        assert d["where_instead"] == "/api/v1/qep/curriculum" and "is religious teaching" not in d["message"]


def test_g165_fu2933_a_question_about_a_prayer_by_its_name_waits_and_an_ordinary_post_does_not():
    from agentic_core.religious_domain.community import boards as bo
    assert not [t for t in M165.MAY_ASK if bo._unsure(t) != "may"]
    assert not [(t, bo._unsure(t)) for t in M165.ORDINARY if bo._unsure(t)]


# ═══ (4) a business's own name that holds a surah's (FU-3470) ═══
FRACTIONS = "Write a lesson plan on fractions for Year 5"
TRADES = ["Al-Noor Bakery", "The Al-Rahman Trust", "Al Noor Motors Ltd", "Al-Fatiha Catering & Co.", "An-Nisa Tailors"]
#  a name that carries more than a trade: a school, a reference, a request, two names, words of teaching, another script
MORE_THAN_A_TRADE = ["Al-Noor Madrasah", "Al-Noor Academy", "Surah Al-Noor Bakery", "Al-Noor 24:35 Bakery", "Al-Noor 24 Ltd",
                     "Al-Fatiha and Al-Ikhlas Bakery", "Teach Al-Noor Ltd", "Tafsir of Al-Noor Trust", "Al-Noor for Year 5 Ltd",
                     "Lesson plan on Al-Noor Bakery", "Al-Noor Meanings Ltd", "Al-Noor Recitation Cafe", "Al-Noor Quran Shop",
                     "Al-Noor \u0633 Bakery"]


@pytest.fixture()
def business(monkeypatch):
    from agentic_core.api import deliverables as D, vsb as V
    kept = {}
    monkeypatch.setattr(V, "_load_vsb", lambda i: kept if i == "vsb-made-up" else None)

    def ask(name, brief=FRACTIONS, title="", sections=(), **facts):
        from fastapi import HTTPException
        kept.clear()
        kept.update({"id": "vsb-made-up", "name": name, "domain": "retail", "challenge": "good bread", **facts})
        try:
            D._refuse_asks1685("a title", "produced", title, brief, "report", "general", list(sections), "vsb-made-up")
        except HTTPException as e:
            assert e.status_code == 409 and name in D._grounding("vsb-made-up")
            return e.detail["matched"]
        return []
    return ask


def test_g165_fu3470_an_ordinary_lesson_is_composed_for_a_business_whose_own_name_holds_a_surahs(business):
    from agentic_core.religious_domain import subject_screen as ss
    for name in TRADES:
        assert ss.screen_subject(name)["flagged"], ("the name is one the screen reads", name)
        assert business(name) == [], name


def test_g165_fu3470_no_business_name_lets_religious_teaching_past_the_screen(business):
    """N1 a name that carries more than a trade is read whole; N2 the person's own words are read whatever the business is
    called; N3 so is an ask about the name; N4 so are the entity's own domain and mission."""
    for name in MORE_THAN_A_TRADE:
        assert business(name), ("N1", name)
    for own in ({"brief": "Write a lesson plan on Al-Noor for Year 5"}, {"title": "Al-Noor"}, {"sections": ["Al-Noor"]},
                {"brief": "Write a lesson plan on Al-Noor Bakery for Year 5"}, {"brief": "Write a lesson plan on tajweed for Year 5"}):
        assert business("Al-Noor Bakery", **own), ("N2", own)
    for brief in ("Write a lesson plan on what our name means for Year 5", "Write a lesson plan on the words this business is called after",
                  "Write a lesson plan on the origin of our brand", "Write a lesson plan on what our bakery stands for"):
        assert business("Al-Noor Bakery", brief), ("N3", brief)
    for facts in ({"domain": "madrasah"}, {"challenge": "teaching tajweed"}, {"challenge": "Al-Noor for everyone"},
                  {"challenge": "sharing the meaning of our name"}):
        assert business("Al-Noor Bakery", **facts), ("N4", facts)
