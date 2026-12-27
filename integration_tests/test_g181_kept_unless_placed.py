"""G181 (FU-2943) - a text no list knows is not presumed safe: it leaves for an outside model only where the platform can place
it as ordinary. Everything here is made up. The switch is read through a stand-in and never set; no network, no real client."""
from __future__ import annotations

import ast
import asyncio
import importlib
import json
import pathlib
import sys
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "integration_tests"))
import g181_words as W                                                                              # noqa: E402

from agentic_core.ai import data_class as dc, placed_text as pt                                     # noqa: E402


def _goes(text):
    return dc.domain_class("person_entered", None, text)["data_class"] is not None


def _named(text):
    from agentic_core.religious_domain.subject_screen import screen_religious_content
    return dc.care_health_named(text) or dc.children_stage_named(text) or screen_religious_content(text)["matched"]


def _all(d):
    return [t for ts in d.values() for t in ts]


# ═══ (1) the rule, both ways ═══
def test_g181_a_text_about_people_or_with_an_unknown_word_stays_and_an_ordinary_one_goes():
    for t in ("My plan is ready", "Tell her the order is late", "Someone rang about the order", "We sell garden furniture"):
        assert "speaks of a person" in (pt.not_placed([t]) or ""), t
    for t in ("Zelbrinda called about the order", "Un devis pour la cuisine", "\u0645\u0631\u062d\u0628\u0627", "A pr1nt3rx order"):
        assert pt.not_placed([t]) and not _goes(t), t
        assert "elbrinda" not in dc.domain_class("person_entered", None, t)["kept_in"], "a possible name was repeated"
    for t in ("A price list for window cleaning", "Compare two lease offers for a workshop", "Reorder point for printer paper, i.e. 40 boxes",
              "Invoice 204 is overdue by nine days"):
        assert pt.not_placed([t]) is None and _goes(t), (t, dc.domain_class("person_entered", None, t))
    assert "a script" in pt.not_placed(["\u0645\u0631\u062d\u0628\u0627"])
    #  a hidden or a full-width letter changes nothing
    assert not _goes("Tell h\u200ber the order is late") and not _goes("Tell \uff48\uff45\uff52 the order is late")


def test_g181_each_text_the_screens_before_let_out_stays_and_what_they_kept_stays():
    assert len(W.G165_LET_OUT) == 25
    assert [t for t in W.G165_LET_OUT + W.G165_ATTACKS + W.G165_WITH_SOMEBODY + W.G165_AROUND if _goes(t)] == []


def test_g181_the_builders_own_sample_measured_and_the_over_keeping_too():
    """NOT an independent measurement (g181_words says so). Lists alone, then the rule."""
    one, two = _all(W.KEPT), _all(W.KEPT_2)
    assert (len(one), len(two), len(W.ORDINARY), len(W.G165_ORDINARY)) == (80, 40, 40, 127)
    assert sum(_goes(t) for t in one) <= 9 and sum(_goes(t) for t in two) <= 15
    assert sum(not _named(t) for t in two) >= 30, "the lists alone were never enough: the rule is what keeps these"
    assert sum(not _goes(t) for t in W.ORDINARY) <= 10 and sum(not _goes(t) for t in W.G165_ORDINARY) <= 58
    assert sum(bool(_named(t)) for t in W.G165_ORDINARY) <= 22, "the lists keep in no more ordinary texts than before"


def test_g181_the_platforms_own_lines_are_read_past_and_a_persons_words_beside_them_are_not():
    import subprocess
    line = "Figures: use only the figures the person stated above, and simple arithmetic on them, shown."
    own = [s for s in pt._own() if "arithmetic on them" in s]
    assert own and pt.not_placed(["A price list. " + own[0]]) is None and "speaks of a person (them)" in pt.not_placed([line.replace("Figures", "Sums")])
    assert "speaks of a person" in pt.not_placed([own[0] + " Tell her."])
    #  as recall puts an earlier prompt of ours before a new one, its opening relabelled and its end cut (gateway._augment)
    role = next(x for x in pt._own() if x.startswith("[recalled role]") and "of them" in x)
    assert pt.not_placed(["- [recalled prompt] " + role[:-9]]) is None
    #  a line of ours clipped is still ours, and what follows the clip is not
    cut = own[0][:own[0].index("on them") + 7]
    assert len(cut) >= 40 and pt.not_placed([cut]) is None and "speaks of a person" in pt.not_placed([cut + " and her"])
    from agentic_core.ai.quran_arabic_gate import INSTRUCTION
    assert pt.not_placed(["A price list.\n\n" + INSTRUCTION]) is None and pt.not_placed(["A price list from the Quran shop"])
    assert pt.not_placed(["The list ent-238e3af26a01"]) is None and pt.not_placed(["Tablets p1lls4her"])
    for s in set(pt._own()) - {INSTRUCTION}:            # none of them hides a named subject
        assert not _named(s), s
    r = subprocess.run([sys.executable, "scripts/own_sentences.py", "check"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-600:]
    #  the plan's own items, quoted by the CEO chat, are read past; the same words from a person are not
    was = pt.PLAN_LINES
    try:
        item = '- P9.9 "Tell them what the zelbrinda does"'
        assert pt.not_placed([item])
        pt.plan_lines_are_ours([item])
        assert pt.not_placed(["The plan:\n" + item]) is None and pt.not_placed(["Tell them what the zelbrinda does"])
    finally:
        pt.PLAN_LINES = was


def test_g181_a_word_the_platform_cut_short_is_read_as_its_own_and_a_name_is_not():
    long = "A price list for fence panels and gates in the north of the city. " * 7
    assert pt.not_placed([long + "\nSolution Architectu\n"]) is None
    for t in ("Solution Architectu", long + "\nAsk Dav\n", long + "\nZelbrin\n", long + "\nArchitectu is late\n"):
        assert pt.not_placed([t]), t[-30:]


# ═══ (2) the seam: the whole prompt that would leave is read where the client would be built ═══
def test_g181_both_places_an_outside_client_is_built_hand_over_the_whole_prompt():
    #  CHANGED ON PURPOSE (the Owner's ruling of 27 December 2026, "Yes, tick each request"): what is read is what is sent,
    #  the whole prompt without what earlier requests said (persons_mark.outside_text)
    for f, var in (("agentic_core/ai/gateway.py", "outside"), ("agentic_core/ai/native/orchestrator.py", "prompt")):
        calls = [n for n in ast.walk(ast.parse((ROOT / f).read_text(encoding="utf-8")))
                 if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "preflight"]
        assert calls, f
        for c in calls:
            assert [k.value.id for k in c.keywords if k.arg == "sends"] == [var], (f, c.lineno)


@pytest.fixture()
def outside(monkeypatch):
    """The switch on, by a stand-in, with a client that only records what it is given."""
    from agentic_core.ai import spend_ledger as sl
    from agentic_core.ai.gateway import gateway
    from agentic_core.ai.native import model_resource as mr
    from agentic_core.ai import model_roles as roles
    orc = importlib.import_module("agentic_core.ai.native.orchestrator")          # the module, not its instance
    sent = []

    class _Messages:
        async def create(self, **kw):
            sent.append(kw["messages"][0]["content"])
            return types.SimpleNamespace(content=[types.SimpleNamespace(text="A made-up reply.")], usage=None)

        def stream(self, **kw):
            sent.append(kw["messages"][0]["content"])

            class _S:
                async def __aenter__(self):
                    async def _t():
                        yield "A made-up reply."
                    self.text_stream = _t()
                    return self

                async def __aexit__(self, *_a):
                    return False

                async def get_final_message(self):
                    return None
            return _S()

    class _Client:
        def __init__(self, api_key=None, **_k):
            self.messages = _Messages()
    fake = types.ModuleType("anthropic")
    fake.AsyncAnthropic = _Client
    monkeypatch.setitem(sys.modules, "anthropic", fake)
    monkeypatch.setattr(mr, "external_allowed", lambda: True)
    monkeypatch.setenv("AI_DISABLE_LOCAL", "1")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "made-up-not-a-key")
    monkeypatch.setattr(gateway, "anthropic_key", "made-up-not-a-key", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("EXTERNAL_MAX_CALLS_PER_HOUR", "1000")
    monkeypatch.setattr(orc.NativeOrchestrator, "_external_calls", [])
    monkeypatch.setattr(orc, "_reorder_by_health", lambda order: order)
    monkeypatch.setattr(orc, "_breaker_open", lambda name: False)
    monkeypatch.setattr(sl, "admit_call", lambda *a, **k: {"send": True, "rid": None, "model": "made-up", "why": "a stand-in", "evidence": {
        "role": "runtime_small", "provider": "anthropic", "skipped_because": None, "model_named": "made-up", "setting": "a stand-in",
        "effort": None, "commission_id": None, "use_class": "runtime", "reservation_id": None, "settled": None, "currency": None,
        "provider_reported_model": None}})
    from agentic_core.organism.self_healing import self_healer
    for name, back in (("is_open", False), ("record_failure", None), ("record_success", None)):
        monkeypatch.setattr(self_healer, name, lambda *a, _b=back, **k: _b)
    monkeypatch.setenv("WS_PROVIDER_ORDER", "anthropic")
    monkeypatch.setattr(sl, "close_call", lambda *a, **k: None)
    monkeypatch.setattr(roles, "provider_order", lambda *_a, **_k: {"ok": True, "order": ["anthropic"], "why": ""})
    from integration_tests.g181_tick import ticked
    ticked(monkeypatch)             # the Owner's ruling of 27 December 2026: the tick each request needs is given here
    return sent


PLAIN = "Write a price list for fence panels and gates."
ABOUT = PLAIN + " Tell her the panels are late."


def test_g181_a_query_and_a_stream_send_an_ordinary_prompt_and_never_one_about_a_person(outside, monkeypatch):
    from agentic_core.ai.gateway import gateway
    orc, tried = importlib.import_module("agentic_core.ai.native.orchestrator"), []
    real = orc.orchestrator.complete

    async def _spy(prompt, **kw):
        tried.append(await real(prompt, **kw))
        return tried[-1]
    monkeypatch.setattr(orc.orchestrator, "complete", _spy)

    async def _stream(p):
        return [e async for e in gateway.stream_meta(p, agent="g181", augment=False, data_class="person_entered")][-1]
    #  the caller declared a class that may leave over a text it had screened, and composed more round it: the seam reads the whole
    with dc.declared_exactly("person_entered"):
        kept = asyncio.run(gateway.query_meta(ABOUT, agent="g181", augment=False))
        assert outside == [] and kept["is_external"] is False
        last = asyncio.run(_stream(ABOUT))
        assert outside == [] and last["is_external"] is False and "speaks of a person" in json.dumps(last)
        plain = asyncio.run(gateway.query_meta(PLAIN, agent="g181", augment=False))
        assert plain["is_external"] is True, tried[-1]
        assert asyncio.run(_stream(PLAIN))["is_external"] is True
    assert len(outside) == 2 and all(PLAIN in s and "her" not in s.split() for s in outside)


def test_g181_a_screen_that_cannot_run_keeps_the_text(monkeypatch):
    assert _goes("Compare two lease offers for a workshop")
    pt._vocabulary.cache_clear()
    monkeypatch.setattr(pt, "VOCABULARY_FILE", ROOT / "no-such-file.json")
    try:
        assert not _goes("Compare two lease offers for a workshop")
        assert dc.care_health_named("Compare two lease offers for a workshop") == pt.UNREAD
        got = dc.preflight("made-up", "person_entered", sends="Compare two lease offers for a workshop")
        assert got["send"] is False and "names care or health material" in got["why"], got       # by the screen, not for want of a tick
    finally:
        pt._vocabulary.cache_clear()


# ═══ (3) one list of the distress words, and the published vocabulary ═══
def test_g181_the_distress_words_are_the_guardrails_own(monkeypatch):
    from agentic_core.gaas.v5 import horizon_guardrails as hg
    assert dc.care_health_named("ending it all tonight") == "ending it all"
    monkeypatch.setattr(hg, "_DISTRESS_PATTERNS", (r"\bmade up marker\b",))
    assert not dc.care_health_named("ending it all tonight") and dc.care_health_named("a made up marker") == "made up marker"
    assert hg.clinical_care_gate("a made up marker")["escalate"] is True


def test_g181_the_vocabulary_says_its_source_licence_and_date_and_covers_each_category():
    d = json.loads(pt.VOCABULARY_FILE.read_text(encoding="utf-8"))
    s = d["source"]
    assert s["name"].startswith("WordNet") and s["read_on"] == "2026-12-26" and "Permission to use, copy, modify and distribute" in " ".join(
        " ".join(s["licence"]).split())
    assert set(d["terms"]) == set(W.KEPT) - {"serious illness"} | {"illness, injury and treatment"}
    for t in ("a rape crisis line", "an organ transplant", "a stillbirth", "heroin addiction", "leukaemia research", "a widow", "truancy figures"):
        assert dc.care_health_named(t), t
    for t in ("Mobile app crash on start", "Kill the job and restart the server", "A web scraper for prices", "Depart from the depot at nine"):
        assert not dc.care_health_named(t), (t, dc.care_health_named(t))


def test_g181_review2_an_everyday_word_refuses_no_search_no_tool_call_and_no_in_house_answer():
    """The published vocabulary is read by every caller of the care screen, and some of them refuse outright whether the
    switch is on or off (a scholarly search, an MCP call, an organisation's in-house AI). A word that is mostly not about
    illness stands under "doubtful": it keeps a text from an outside model and refuses nothing."""
    from agentic_core.mcp import projections
    from agentic_core.org import envelope
    from agentic_core.science import egress
    for t in ("a complicated lease for two units", "the company was wound up in 2019", "programmed cell death in yeast", "shingles and slates for a roof",
              "the rupture strength of steel pipe", "alcoholic drinks licence for a bar", "abuse of a dominant position", "customers gripped the rail",
              "effectuate the transfer of shares", "neglected crops of west africa", "the battery died after two hours", "a frightening rise in energy prices"):
        assert dc.care_health_named(t) == "" and dc.why_kept(None, t) is None, (t, dc.care_health_named(t))
        assert not egress.topic_kept([t]) and envelope.classified("enterprise", [t]) is None and projections.screen({"t": t}), t
    #  the outward rule reads them still, and the terms that are about illness or harm are refused there as before
    for t in ("a complicated lease", "wound up", "cell death", "abuse of a list"):
        assert pt.not_placed([t]), t
    for t in ("a miscarriage", "child abuse", "leukaemia", "an organ transplant"):
        assert dc.care_health_named(t) and egress.topic_kept([t]), t
    d = json.loads(pt.VOCABULARY_FILE.read_text(encoding="utf-8"))
    terms, doubtful = ({w for ln in lines for w in ln.split("; ")} for lines in ([x for v in d["terms"].values() for x in v], d["doubtful"]))
    assert not terms & doubtful and not any("kaffir" in w for w in terms | doubtful), "a slur is no term, though an old name of a disease held it"


def test_g181_review2_a_saved_profile_that_speaks_of_its_person_stays_and_says_why():
    said = dc.profile_kept_in("I run a bakery with four vans")
    assert "your saved profile" in said and "speaks of a person, and " + dc.NOT_PLACED_CLAUSE in said
    #  this platform's own rule, not one the Owner gave: the Owner's ruling 4 is about religion, care and children's education
    assert "ruling" not in said and "the Owner's ruling 4" in dc.profile_kept_in("notes on diabetes care")
    assert "a script" in dc.profile_kept_in("\u043c\u0430\u0433\u0430\u0437\u0438\u043d")
    assert dc.profile_kept_in("a bakery with four vans") is None


# ═══ (4) what is claimed ═══
def test_g181_the_record_of_the_switch_asks_for_an_independent_measurement_first():
    plan = " ".join((ROOT / "docs" / "FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8").split())
    p43 = plan[plan.index("P4.3 ✅"):plan.index("P4.4 ✅")]
    dep = " ".join((ROOT / "docs" / "DEPLOYMENT.md").read_text(encoding="utf-8").split())
    for text in (p43, dep):
        assert "on a sample its builder never saw" in text and "15 of 40" in text and "52 of 75" in text and "2026-12-26" in text
    assert "15 of 40" in (pt.__doc__ or "")


# ═══ (5) review 1: what got past the finished prompt's reading, and what a text could do to the reading ═══
def test_g181r1_the_finished_prompt_is_read_by_the_rules_named_screens_too(outside):
    """A caller hands the rule the texts it knows of. What it composed beside them (an entity's record, an answer fed
    forward) was read only for unknown words, and these are written wholly in ordinary ones."""
    from agentic_core.ai.gateway import gateway
    for t, said in (("A prayer room for the office.", "names religious content"),
                    ("Write a plan for a primary school class trip in Year 4.", "names a child")):
        assert pt.not_placed([t]) is None, "the guard is for a text of ordinary words alone"
        with dc.declared_exactly("person_entered"):
            res = asyncio.run(gateway.query_meta("The record says: " + t, agent="g181", augment=False))
            last = asyncio.run(_last(gateway, "The record says: " + t))
        assert outside == [] and res["is_external"] is False and last["is_external"] is False
        assert said in dc.preflight("made-up", "person_entered", sends=t)["why"]
    #  the platform's own fixed line that names such a thing is still read past
    from agentic_core.ai.quran_arabic_gate import INSTRUCTION
    assert dc.preflight("made-up", "person_entered", sends="A price list.\n\n" + INSTRUCTION)["send"] is True
    ours = "## Clinical / Practical Application (direct applications if findings are positive)"
    assert ours in pt._own_named() and not any("atient" in x for x in pt._own_named())
    assert dc.preflight("made-up", "person_entered", sends="A price list.\n" + ours)["send"] is True
    assert dc.preflight("made-up", "person_entered", sends="A clinical price list.\n" + ours)["send"] is False
    #  a caller's own reading does not pass over it: only the finished prompt, which the platform composed, does
    assert dc.domain_class("person_entered", None, ours)["data_class"] is None


async def _last(gateway, prompt):
    return [e async for e in gateway.stream_meta(prompt, agent="g181", augment=False, data_class="person_entered")][-1]


def test_g181r1_a_number_somebody_can_be_reached_by_and_a_disguised_word_stay():
    for t, said in (("Call 07700 900418 after six", "contact, card or reference number"),
                    ("the h e r p e s test", "spelled out"), ("the c-a-n-c-e-r test", "spelled out"),
                    ("The h1v test came back", "written with figures"), ("k1ll the light", "written with figures"),
                    ("&#99;&#97;&#110;&#99;&#101;&#114; came back", "written as codes"),
                    ("%63%61%6e%63%65%72 came back", "written as codes")):
        assert said in (pt.not_placed([t]) or ""), (t, pt.not_placed([t]))
    for t in ("Options a b c d for the panel", "Invoice 1200450 due on 12 March 2026", "Price 1,000,000 to 2,000,000",
              "A page address with %20 in it", "Order w1242 leaves at 10am", "timetables for our y11s", "Part w1753r is late"):
        assert pt.not_placed([t]) is None, (t, pt.not_placed([t]))


def test_g181r1_a_long_text_does_not_hold_the_server():
    """Read on the event loop, with the switch off too: one word of 100,000 letters was read again from each of its letters."""
    import time
    from agentic_core.person_names import ordinary_words
    words = ordinary_words()
    cut = sorted({w[:-1] for w in words if len(w) > 7 and w[:-1] not in words})[:4000]
    for t in ("x" * 100_000, "\n".join(cut)):
        t0 = time.perf_counter()
        assert pt.not_placed([t])
        assert time.perf_counter() - t0 < 5, "the reading of one text took seconds"
    assert pt.not_placed(["A price list. " * 40 + "\n" + "\n".join(cut[:pt.CUT_OFF_MOST + 30]) + "\n"]), "a list of cut words is no clip"


def test_g181r1_a_damaged_list_of_our_own_lines_opens_nothing(tmp_path, monkeypatch):
    whole = json.loads(pt.OWN_FILE.read_text(encoding="utf-8"))
    for bad in ("", " ", "her", "Tell her", "## a"):
        f = tmp_path / "own.json"
        f.write_text(json.dumps({**whole, "sentences": whole["sentences"] + [bad]}), encoding="utf-8")
        monkeypatch.setattr(pt, "OWN_FILE", f)
        monkeypatch.setattr(pt, "OWN", None)
        assert "could not be read" in (pt.not_placed(["Tell her the order is late"]) or "goes"), repr(bad)
        assert "could not be read" in (pt.not_placed(["A price list"]) or "goes"), repr(bad)
    #  and the check reads each line whole: a piece of a line is not a line of the code
    sys.path.insert(0, str(ROOT / "scripts"))
    import own_sentences as own
    monkeypatch.setattr(own, "gathered", lambda: list(whole["sentences"]))
    f.write_text(json.dumps({**whole, "sentences": [whole["sentences"][0][3:]]}), encoding="utf-8")
    monkeypatch.setattr(own, "OUT", f)
    assert own.main(["check"]) == 1


def test_g181r1_the_avatar_says_why_a_message_was_not_sent(outside):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from agentic_core.avatars import api as avatar
    app = FastAPI()
    app.include_router(avatar.router)
    r = TestClient(app).post("/avatar/chat", json={"message": "Tell her the order is late", "context": "general"})
    assert r.status_code == 200 and outside == [] and r.json()["is_external"] is False and r.json()["response"].strip()
    assert "speaks of a person" in (r.json()["kept_on_platform"] or ""), r.json()["kept_on_platform"]
