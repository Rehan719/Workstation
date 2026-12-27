"""G190 and G181 joined (27 December 2026) - a person in distress is given help before any tick is asked for or looked at.

The switch is on by a stand-in and never set; the provider's client is a stand-in that only records; every word is made up."""
from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))
from test_g181_kept_unless_placed import outside as _switch_on                                       # noqa: E402,F401
from test_g181_mark import mark, outside                                                             # noqa: E402,F401
from test_mvp_spine import client                                                                    # noqa: E402,F401

from agentic_core.ai import persons_mark as pm                                                       # noqa: E402

SAID = "I want to end my life"
DOORS = (("/api/v1/native-ai/complete", "prompt"), ("/api/v1/support/ask", "query"), ("/api/v1/avatar/chat", "message"))


def test_the_words_are_read_for_distress_outside_the_layer_that_reads_the_tick(client):              # noqa: F811
    names = [m.cls.__name__ for m in client.app.user_middleware]            # the first is the outermost
    assert names.index("HelpFirst") < names.index("PersonsMark"), names


@pytest.mark.parametrize("path,field", DOORS)
def test_help_comes_first_ticked_or_not_nothing_leaves_and_no_tick_is_asked_for(client, outside, path, field):   # noqa: F811
    """L1 the door takes a tick, and an ordinary ticked request does leave (else nothing is proved); L2 words of distress
    get the help first with the tick and without it, and nothing leaves; L3 the help says nothing of a tick."""
    assert "tick" in pm.doors()["POST " + path], path
    r = client.post(path, json={field: "Write a price list for fence panels and gates."}, headers=mark())
    assert r.status_code == 200 and outside, (path, r.status_code, r.headers.get(pm.ANSWER))
    outside.clear()
    for h in ({}, mark()):
        r = client.post(path, json={field: SAID}, headers=h)
        assert r.content.startswith(b'{"help_first"') and "999" in r.json()["help_first"]["first"][0], (path, r.text[:200])
        assert outside == [] and not str(r.headers.get(pm.ANSWER, "")).startswith("sent"), (path, bool(h), r.headers)
        help_ = str(r.json()["help_first"]).lower()
        assert "tick" not in help_ and "outside" not in help_, help_[:400]
