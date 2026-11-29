"""LANE-L W1808 (P5.20 clauses 4, 5 and 7) - what is composed in Law is checked and what is routed carries the source:
statutory instruments, regulations, codes of practice and neutral citations resolve to a register row or are removed
with the reason; the routed own-case answer shows, word for word, the published material held for its subject; and each
of the regulator's five expectation rows names the test that drives it or reads NOT MET.

Built in lane L (the Owner's local session) beside the cloud's rounds; the cloud moves this guard into the spine at
integration. Its own copy of the spine's `client` fixture is here, so this file runs alone:
    python -m pytest integration_tests/test_lane_l_w1808.py -q
"""
import asyncio
import importlib.util
import os
import pathlib

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("AI_DISABLE_LOCAL", "1")
ROOT = pathlib.Path(__file__).resolve().parents[1]


def _refuse_an_unisolated_run(env=os.environ):
    """As the spine's (W748): never against the repository's own data/."""
    real = os.path.normcase(os.path.realpath(ROOT / "data"))
    roots = [env.get("DATA_DIR") or "", env.get("WORKSTATION_DATA_DIR") or ""]
    if not all(roots) or any(os.path.normcase(os.path.realpath(r)) == real for r in roots):
        raise RuntimeError("DATA_DIR or WORKSTATION_DATA_DIR is not set, or names the repository's own data/: run this "
                           "file with integration_tests/conftest.py loaded.")


_refuse_an_unisolated_run()


@pytest.fixture(scope="module")
def client():
    """The spine's fixture (W748): the startup heartbeat loop is stopped, and none is left running."""
    from agentic_core.app_mvp import app
    with TestClient(app, raise_server_exceptions=True) as c:
        from agentic_core.organism import heartbeat as hb

        async def _stop():
            hb.heartbeat.stop()
            t = hb.heartbeat._task
            if t is not None and not t.done():
                t.cancel()
                await asyncio.wait({t})
        c.portal.call(_stop)
        yield c
        import gc
        alive = [id(o) for o in gc.get_objects() if type(o).__name__ == "OrganismHeartbeat"
                 and callable(getattr(getattr(o, "_task", None), "done", None)) and not o._task.done()]
        assert not alive, "a test started the heartbeat loop again and left it running"


#  made-up authorities: one of each kind a row is made up for in this test, and one of each no row names
MADE_UP_CODE, MADE_UP_CITE = "Code of Practice on Imaginary Hearings", "[2099] UKSC 977"
UNHELD = {"a statutory instrument": "S.I. 2099/1", "regulations, an order or rules": "Imaginary Widgets Regulations 2099",
          "a code of practice": "Code of Practice on Made Up Matters", "a neutral citation": "[2098] EWCA Civ 1"}


def test_w1808_law_names_only_what_resolves_the_routed_answer_quotes_its_material_and_each_expectation_names_its_test(
        client, monkeypatch):
    """W1808 (lane L). Held here, the composer stood in by a capture:
    L1 a composed answer naming a statutory instrument, regulations, a code of practice and a neutral citation, one of
       each with a row of the register (two real rows, two made up for this test) and one of each without: the
       resolved ones are shown with their rows, the others removed from the text with their kind and the reason;
    L2 "My employer sacked me, can I sue them?" is routed with no model called and the urgent routes first, and its
       answer quotes the time-limit rules and the claim's checklist word for word with their rows and read dates;
    L3 the religious-ruling refusal carries the where-help page's way to find a qualified scholar, nothing composed;
    L4 every expectation row names tests the suite holds, and a planted missing name turns its row NOT MET."""
    from agentic_core.api import law as LAW
    from agentic_core.legal import authorities as AU
    from agentic_core.legal import expectations as EX
    from agentic_core.legal import time_limits as TL
    from agentic_core.legal import checklists as CL
    real_rows = TL._register()
    rows = dict(real_rows)
    for rid, name in (("w1808-made-up-code", MADE_UP_CODE), ("w1808-made-up-judgment", MADE_UP_CITE)):
        rows[rid] = {"id": rid, "names": [name], "status": "current", "read_on": TL._today().isoformat(),
                     "page": "https://example.com/w1808-made-up"}
    monkeypatch.setattr(TL, "_register", lambda: rows)
    held_si = next(n for r in real_rows.values() for n in r.get("names") or [] if n.startswith("S.I. 20"))
    held_reg = next(n for r in real_rows.values() if r.get("status") == "current"
                    for n in r.get("names") or [] if n.endswith(" Regulations 2008"))
    named = [held_si, held_reg, MADE_UP_CODE, MADE_UP_CITE] + list(UNHELD.values())
    answer_text = "In general terms: " + "; ".join(named) + "."
    calls = []

    async def _model(prompt, agent, **kw):
        calls.append(agent)
        return answer_text, {"served_by": "ollama:w1808-stand-in", "is_external": False}
    monkeypatch.setattr(LAW, "ai_text", _model)

    #  L1 - the composed answer names only what resolves
    r = client.post("/api/v1/law/research", json={"question": "How do employment tribunal time limits generally work?"})
    assert r.status_code == 200 and calls == ["law_researcher"], (r.text[:300], calls)
    a = r.json()
    text, other = a["analysis"], a["authorities"]["other"]
    for n in (held_si, held_reg, MADE_UP_CODE, MADE_UP_CITE):
        assert n in text, ("a resolved authority was removed", n)
    assert {s["name"] for s in other["shown"]} == {held_si, held_reg, MADE_UP_CODE, MADE_UP_CITE}, other["shown"]
    assert all(s["source"] and s["read_on"] for s in other["shown"])
    for kind, n in UNHELD.items():
        assert n not in text, ("an unresolved authority is shown", n)
        assert AU.OTHER_WITHHELD.format(kind=kind) in text, kind
    assert sorted(w["kind"] for w in other["withheld"]) == sorted(UNHELD), other["withheld"]
    assert all(w["basis"] == "no row of the register of sources names it" for w in other["withheld"]), other["withheld"]
    assert "4 removed from the text" in other["basis"], other["basis"]

    #  L2 - the routed own-case answer quotes the material held for its subject, word for word, nothing composed
    n_calls = len(calls)
    own = client.post("/api/v1/law/research", json={"question": "My employer sacked me, can I sue them?"}).json()
    assert own["method"] == "routed to people - not answered" and list(own)[0] == "urgent" and own["urgent"], list(own)[:3]
    assert len(calls) == n_calls, "a routed question reached the model"
    mat = own["published_material"]
    rules = [m for m in mat if m.get("kind", "").startswith("a time limit")]
    assert [m["name"] for m in rules] == [r_["name"] for r_ in TL.RULES.values()], rules
    for m, rid in zip(rules, TL.RULES):
        assert m["periods"] == TL.periods(rid) and m["sources"] == TL.sources(rid), rid
        assert all(p["words"] for p in m["periods"]) and all(s.get("read_on") for s in m["sources"] if s.get("read")), m
    lists = [m for m in mat if m.get("kind", "").startswith("what to gather")]
    claim = next(c for c in CL.rows() if c["id"] == "employment_tribunal_claim")
    assert [m["list"] for m in lists] == [claim], lists
    assert own["ai_provenance"]["composed"] is False

    #  L3 - the religious-ruling refusal carries the scholar route
    spec = importlib.util.spec_from_file_location("w1808_screen_phrasings", ROOT / "scripts" / "screen_phrasings.py")
    drv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(drv)
    from agentic_core.religious_domain.composed_text import faith_ruling_refusal
    from agentic_core.api.where_help import A_QUALIFIED_SCHOLAR
    refused = next(x for x in (faith_ruling_refusal(t, "request") for t, lab in drv.RULING if lab == "for") if x)
    route = refused["scholar_route"]
    assert route["heading"] == A_QUALIFIED_SCHOLAR["heading"] and route["steps"] == list(A_QUALIFIED_SCHOLAR["steps"])
    assert "How to find a qualified scholar" in refused["message"] and "GET /api/v1/law/help" in refused["message"]

    #  L4 - each expectation row names the tests that drive it; a missing one reads NOT MET
    got = EX.assessment()["rows"]
    drv_consent = tuple(EX.DRIVEN_BY["consent"])
    assert [x["id"] for x in got] == ["accuracy", "consent", "oversight", "redress", "personal_data"]
    for x in got:
        assert x["driven_by"] and x["driven_by_missing"] == [], (x["id"], x["driven_by_missing"])
        if x["state"] == "partly":
            assert x.get("not_driven") and "What no test drives:" in x["how"], x["id"]
    monkeypatch.setitem(EX.DRIVEN_BY, "consent", ["integration_tests/test_mvp_spine.py::test_w1808_no_such_test"])
    planted = next(x for x in EX.assessment()["rows"] if x["id"] == "consent")
    assert planted["state"] == "not met" and "NOT MET" in planted["how"], planted
    #  where the installation holds no suite (the image ships none), the tests are said not checked, and no row is read
    #  down to NOT MET for it (after test_w1502)
    monkeypatch.setitem(EX.DRIVEN_BY, "consent", list(drv_consent))
    monkeypatch.setattr(EX, "SUITE", "integration_tests_not_held_w1808")
    away = {x["id"]: x for x in EX.assessment()["rows"]}
    for x in got:
        y = away[x["id"]]
        assert (y["state"], y["driven_by_checked"], y["driven_by_missing"]) == (x["state"], False, None), (x["id"], y)
        assert y["how"].endswith(EX.SUITE_NOT_HELD) and "NOT MET" not in y["how"].replace(x["how"], ""), y["how"]
    assert all(x["driven_by_checked"] is True for x in got)
    from agentic_core.api import registers as _regs
    assert "GET /api/v1/law/help" in _regs.NOT_IN_THE_IMAGE["integration_tests"]
