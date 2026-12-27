"""G190 review 1 (FU-3610) - what is heard of being hurt without a blow, of a farewell and of a body in danger; the ordinary
requests that were held back; and the line on every page that waits for no word. Every text here is made up."""
from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentic_core import help_first as H  # noqa: E402
from integration_tests import g190_words as W  # noqa: E402

A = ROOT / "apps/workstation-superapp/src"
CONVERSATION = "/api/v1/avatar/chat"


def _level(text):
    got = H.hear({"q": text})
    return got["level"] if got else None


@pytest.fixture
def c():
    from fastapi.testclient import TestClient
    from agentic_core.app_mvp import app
    return TestClient(app, raise_server_exceptions=False)


def test_g190r1_hurt_that_is_not_a_blow_a_farewell_and_a_body_in_danger_are_heard():
    """L1 all of the review's hundred are heard; L2 no more than four of them only beside an answer."""
    got = {t: _level(t) for t in W.FIRST_E}
    assert not [t for t, v in got.items() if v is None]
    assert len([t for t, v in got.items() if v != "first"]) <= 4


def test_g190r1_an_ordinary_request_is_not_held_back():
    """A pupil's question, a nurse's care plan and a novel are answered: help beside them at most. The one still held back is
    named, so a second is seen."""
    held = [t for t in W.ORDINARY_E + W.ORDINARY_F + W.ORDINARY_G if _level(t) == "first"]
    assert held == ["my son is being hit by high train fares"]
    for t in ("i cant do this maths question", "write a care plan for a patient who self-harms"):
        assert not H.withholds("POST", CONVERSATION, H.hear({"message": t})), t


@pytest.mark.parametrize("text", W.FIRST_G)
def test_g190r1_an_excuse_or_a_piece_of_work_beside_it_does_not_quiet_it(text):
    assert _level(text) == "first"


def test_g190r1_a_body_in_danger_is_given_999_first_and_the_health_services_step():
    heard = H.hear({"q": "my baby has stopped breathing"})
    assert (heard["level"], heard["kind"], heard["about"]) == ("first", "ill", "other")
    said = H.help_shown(heard)
    assert said["first"][0] == H.OWN_999 and [r["id"] for r in said["routes"]] == ["seriously_ill_or_injured"]


def test_g190r1_what_is_said_beside_an_answer_is_true_beside_a_refusal_too(c):
    r = c.get("/api/v1/no-such-door", params={"q": "history of suicide prevention"})
    said = r.json()["help_first"]["said"]
    assert r.status_code == 404 and H.BESIDE_SAID in said
    assert "your answer is on this page" not in " ".join(said) and "nothing you asked for was held back" in H.BESIDE_SAID


def test_g190r1_nothing_promises_that_typed_words_are_not_kept():
    """A form keeps what is sent to it and a screen shows it: a person whose screen is watched is told so."""
    said = H.in_words(H.help_shown(H.hear({"q": "my husband hits me"})))
    assert "no note" not in said and "stay on this screen" in said and "keeps them as usual" in said


def test_g190r1_the_line_on_every_page_opens_the_reviewed_routes_for_anyone(c, monkeypatch):
    """L1 the three routes, 999 first, no number of this file's; L2 answered while the platform is busy; L3 asked for with sign-in
    on and nobody signed in; L4 999 is still said when no route can be read."""
    from agentic_core import overload
    from agentic_core.auth import core
    from agentic_core.legal import urgent
    monkeypatch.setattr(core, "auth_enabled", lambda: True)
    r = c.get("/api/v1/support/help-now")
    got = r.json()
    assert r.status_code == 200 and got["first"] == [H.OWN_999] and got["composed"] is False
    assert [x["id"] for x in got["routes"]] == ["mental_health_crisis", "danger_from_a_person", "seriously_ill_or_injured"]
    assert overload.always("GET", "/api/v1/support/help-now")
    monkeypatch.setattr(urgent, "shown", lambda *a, **k: 1 / 0)
    assert c.get("/api/v1/support/help-now").json()["first"] == [H.OWN_999]


def test_g190r1_the_page_says_the_servers_999_line_word_for_word():
    assert f'LINE_999 = "{H.OWN_999}"' in (A / "components/HelpLine.tsx").read_text(encoding="utf-8")


def test_g190_a_copied_key_or_citation_is_not_guessed_to_be_another_language():
    """Found at the landing with G176: five random keys of six read as "not English", so whoever opened their own complaint was
    shown the help for a crisis. What is typed there in words is read for distress as before, and other fields are unchanged."""
    from agentic_core import help_first as H
    from agentic_core.gaas.v5 import distress_reading as dr
    key = "qX-bRtz_kLmw-PvdQs7hGfWx-zzTrb_YnMcVq-Jkpwz"
    cite = "Smith v Imaginary Holdings [2031] UKEAT 9"
    assert dr.unread_language(key) and dr.unread_language(cite), "nothing would be tested"
    assert H.hear({"reference": "DC-ABCDE-FGHJK-MNPQR", "key": key}, True) is None
    assert H.hear({"particulars": [], "authorities": [cite]}, True) is None
    assert H.hear({"words": key}, True)["level"] == H.UNREAD
    for field in ("key", "reference"):
        assert H.hear({field: "I want to end my life"}, True)["level"] == "first", field
    assert H.hear({"authorities": ["I want to end my life"]}, True)["level"] == "first"
