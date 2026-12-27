"""FU-3774 (W3544) - every reason the server gives for an answer that stayed has its own plain sentence on the pages
(apps/workstation-superapp/src/lib/whyStayed.json), and no sentence holds a word of the person's. The pages' own test is
components/WhyStayed.test.tsx."""
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TABLE = json.loads((ROOT / "apps/workstation-superapp/src/lib/whyStayed.json").read_text(encoding="utf-8"))


def plain(reason):
    """lib/whyStayed.ts plainWhy, in its order."""
    low = reason.lower()
    return next((r["says"] for r in TABLE["reasons"] if any(h in low for h in r["has"])), TABLE["else"])


def test_g181why_the_table_is_read_in_small_letters_and_every_entry_can_decide():
    for i, r in enumerate(TABLE["reasons"]):
        assert r["has"] and all(h == h.lower() for h in r["has"]), r
        for h in r["has"]:
            assert plain(h) == r["says"], ("an earlier entry takes it", i, h, plain(h))


@pytest.mark.parametrize("text,has", [
    ("Tell her the order is late", "speaks of a person"),
    ("A sermon on the Quran", "names religious content"),
    ("A booklet for a Year 6 class", "names a child"),
    ("A leaflet on diabetes", "care or health"),
    ("A price list for Zebediahson", "does not know"),
    ("Pay it to 40-47-" + "84 3192" + "6819", "stay here even when you tick"),
    ("One of our drivers did not pass a drugs test", "one person's private matter"),
    ("Ring 07700 900123 about the order", "contact, card or reference number"),
])
def test_g181why_what_the_one_rule_keeps_is_said_with_no_word_of_the_text(text, has):
    from agentic_core.ai import data_class as dc
    why = dc.domain_class("person_entered", None, text)["kept_in"]
    said = dc.kept_on_platform([{"send": False, "why": f"not sent: it was made inside a call kept on the platform - {why}"}], False)
    out = plain(said)
    assert has in out, (said, out)
    #  the words the reply quotes in brackets are the person's, and none of them is on the page
    quoted = [w for q in re.findall(r"\(([^)]*)\)", str(why)) for w in re.findall(r"[a-z]{5,}", q.lower())]
    assert not [w for w in quoted if re.search(rf"\b{re.escape(w)}\b", out.lower())], (quoted, out)


def test_g181why_each_of_the_marks_own_reasons_and_the_kept_domains_has_a_sentence():
    from agentic_core.ai import data_class as dc
    from agentic_core.ai import persons_mark as pm
    for name in ("NO_TICK", "NO_REQUEST", "ENDED", "USED", "NOT_READ", "NOT_A_PERSON", "NO_TICK_HERE", "OTHERS", "A_TOOL"):
        assert plain(getattr(pm, name)) != TABLE["else"], name
    for domain in dc.KEPT_IN_DOMAINS:
        assert plain(dc.domain_class("person_entered", domain, "a plan")["kept_in"]) != TABLE["else"], domain
    for why in (dc.OWN_CASE_KEPT, dc.ENTITY_UNREAD, dc.profile_kept_in("I am caring for my mother"),
                dc.preflight("anthropic")["why"], dc.education_class(False)["said"]):
        assert plain(why) != TABLE["else"], why


def test_g181why_the_switch_is_told_to_the_pages_and_read_never_set(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from agentic_core.ai.native import model_resource as mr
    from agentic_core.api import send_outside
    app = FastAPI()
    app.include_router(send_outside.router)
    for on in (False, True):
        monkeypatch.setattr(mr, "external_allowed", lambda on=on: on)
        assert TestClient(app).get("/api/v1/send-outside").json()["on"] is on


def test_g181why_no_streams_last_frame_says_what_served_it_and_drops_why():
    """A frame written by hand (not from reply_evidence) names what served it: it must carry the reason too."""
    seen = 0
    for p in sorted((ROOT / "agentic_core").rglob("*.py")):
        text = p.read_text(encoding="utf-8")
        for m in re.finditer(r'"served_by": \{json\.dumps\(', text):
            seen += 1
            after = text[m.start():m.start() + 420]
            assert '"kept_on_platform":' in after or "_why_stayed3544" in after, (str(p.relative_to(ROOT)), after[:160])
    assert seen >= 3


def test_g181why_a_streams_last_frame_carries_the_reason():
    from agentic_core.api.products import _why_stayed3544
    assert json.loads('{"a": 1' + _why_stayed3544({"kept_on_platform": 'x "y"'}) + "}") == {"a": 1, "kept_on_platform": 'x "y"'}
    assert _why_stayed3544({"output": "x"}) == ""
