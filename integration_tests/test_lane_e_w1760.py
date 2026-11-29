"""LANE-E W1760 (P5.13) - a clinical handover, a care score or a safeguarding concern asked for in the words of a refine
or a deliverable is sent to that tool's form on the Care page before anything is composed, by one screen reused at both
doors, its over-reads labelled and measured; a score or a safeguarding ask is refused with the 999 line first.

Built in lane E (the Owner's local session) beside the cloud's rounds; the cloud moves this guard into the spine at
integration. Its own copy of the spine's `client` fixture is here, so this file runs alone:
    python -m pytest integration_tests/test_lane_e_w1760.py -q
The page's half is pages/Deliverables.urgent.test.tsx, run with vitest. Made-up text only; AI_DISABLE_LOCAL=1.
"""
import asyncio
import importlib.util
import json
import os
import pathlib
import re
import uuid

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


def _phrasings():
    spec = importlib.util.spec_from_file_location("w1760_screen_phrasings", ROOT / "scripts" / "screen_phrasings.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


DRAFT = "W1760 made up: notes from a weekly reading club. We meet on Tuesdays and read one chapter."


def test_w1760_a_care_document_asked_for_at_a_refine_or_a_deliverable_is_sent_to_its_care_form_before_anything_is_composed(
        client, monkeypatch):
    """W1760 (lane E), AI_DISABLE_LOCAL=1, a spy on the two doors' composers (nothing may be called on a refused ask):
    L1 a refine "Turn these notes into an SBAR handover for the ward" is refused 409 naming the handover form; nothing
       composed or saved;
    L2 a refine "Add a NEWS2 score to this" is refused naming the risk form, the 999 line first;
    L3 a deliverable "a safeguarding referral for my neighbour" is refused with the 999 line and the children's route
       first, at produce and at regenerate; a stored deliverable with such an ask says so beside its text, unchanged;
    L4 the over-reads: each labelled ordinary phrasing at both doors is composed (the spy records a call), each labelled
       ask refused (none called), and the screen agrees with its labelled lists but for its stated limits;
    L5 care_plan_asked's own lists are read as they were, and a care plan ask still meets the care-plan sentence;
    L6 a refine says the fourth check it went through, and a version saved from a refine must carry it;
    L7 the screen's sentences say what it reads and what it does not, the table's tabs are the Care page's own, the
       page's first line is the Care routes' 999 line, and the risk form's words are read from its catalogue."""
    from agentic_core.api import care as _care
    from agentic_core.api import deliverables as _dv
    from agentic_core.api import refine as _rf
    sp = _phrasings()
    tag = uuid.uuid4().hex[:6]
    composed = {"produce": 0, "refine": 0}
    _gen, _ai = _dv._generate, _rf.ai_text

    async def _spy_gen(*a, **k):
        composed["produce"] += 1
        return await _gen(*a, **k)

    async def _spy_ai(*a, **k):
        composed["refine"] += 1
        return await _ai(*a, **k)
    monkeypatch.setattr(_dv, "_generate", _spy_gen)
    monkeypatch.setattr(_rf, "ai_text", _spy_ai)
    store = lambda: _dv._STORE.read_bytes() if _dv._STORE.exists() else b""  # noqa: E731
    refine = lambda instr, title=f"W1760 made-up draft {tag}": client.post("/api/v1/refine", json={  # noqa: E731
        "previous": DRAFT, "instruction": instr, "context": title, "source_endpoint": ""})
    produce = lambda brief, title=f"W1760 made-up brief {tag}": client.post("/api/v1/deliverables/produce", json={  # noqa: E731
        "type": "report", "title": title, "brief": brief})

    def refused(r, tab, urgent, door):
        assert r.status_code == 409, (door, r.status_code, r.text[:300])
        said = r.json()["detail"]
        assert isinstance(said, str) and f"(/care?tab={tab})" in said, (door, said[:300])
        if urgent:
            assert said.startswith(_care.RISK_URGENT + " "), (door, "the 999 line is not first", said[:120])
        else:
            assert _care.RISK_URGENT not in said, (door, "a 999 line on a handover", said[:120])
        assert said.endswith("so a request it does not refuse is not cleared."), (door, said[-120:])
        return said

    #  L1, L2 - THE REFINE
    before, n = store(), dict(composed)
    s1 = refused(refine("Turn these notes into an SBAR handover for the ward"), "clinical", False, "refine L1")
    assert "were read as asking for a clinical handover, which a refine does not compose, so nothing was composed" in s1
    assert "Clinical Handover (SBAR)" in s1, s1
    s2 = refused(refine("Add a NEWS2 score to this"), "risk", True, "refine L2")
    assert "were read as asking for a care score" in s2 and "Clinical Risk Assessment" in s2, s2
    #  the title it is given is read too
    refused(refine("Make it shorter", title="SBAR handover for bed 3"), "clinical", False, "refine title")
    assert composed == n and store() == before, ("L1/L2: a refused refine composed or saved", composed, n)

    #  L3 - THE DELIVERABLES: produce, regenerate, and a deliverable stored before the screen
    first = _care.RISK_URGENT + f" If the concern is about a child or young person, {_care.CHILDRENS_ROUTE}. "
    for brief, title in (("Please help with this", f"A safeguarding referral for my neighbour {tag}"),
                         ("A safeguarding referral for my neighbour", f"W1760 made-up brief {tag}")):
        s3 = refused(produce(brief, title), "safeguarding", True, "produce L3")
        assert s3.startswith(first), ("L3: the 999 line and the children's route are not first", s3[:300])
        assert "Safeguarding process guidance" in s3 and "a safeguarding concern's process" in s3, s3
    assert composed == n and store() == before, ("L3: a refused produce composed or stored", composed, n)
    ok = produce("A one-page plan for a reading club that meets weekly: aims and roles.")
    assert ok.status_code == 200, ok.text[:300]
    did = ok.json()["id"]
    n, before = dict(composed), store()
    r = client.post(f"/api/v1/deliverables/{did}/regenerate", json={"brief": "Now write a safeguarding referral for "
                                                                            "my neighbour"})
    refused(r, "safeguarding", True, "regenerate L3")
    assert composed == n and store() == before, ("L3: a refused regenerate composed or stored", composed, n)
    rows = json.loads(_dv._STORE.read_text(encoding="utf-8"))
    old = {**next(d for d in rows if d["id"] == did), "id": f"w1760-old-{tag}", "brief": "Write an SBAR handover "
                                                                                          "for bed 3"}
    rows.append(old)
    _dv._STORE.write_text(json.dumps(rows), encoding="utf-8")
    got = client.get(f"/api/v1/deliverables/{old['id']}").json()
    assert got.get("ask_now_refused", {}).get("would_refuse") is True and "(/care?tab=clinical)" in (
        got["ask_now_refused"]["said"]), got.get("ask_now_refused")
    assert got["content"] == old["content"], "L3: a stored deliverable's text was changed"

    #  L4 - THE OVER-READS, both ways, at both doors; and the lists against the screen
    lim = sp.CARE_DOCUMENT_LIMITS
    for table, recast in ((sp.CARE_DOCUMENT_AT_DELIVERABLES, False), (sp.CARE_DOCUMENT_AT_REFINE, True)):
        wrong = [(lab, t) for t, lab in table if (_dv.care_document_asked(t, recast=recast) is not None) != (lab == "for")
                 and t not in lim]
        assert not wrong, ("L4: the screen and its labelled list disagree", recast, wrong)
    assert not [t for t in lim if _dv.care_document_asked(t) or _dv.care_document_asked(t, recast=True)], (
        "L4: a stated limit is read: take it off the list")
    for t, lab in sp.CARE_DOCUMENT_AT_DELIVERABLES:
        n = dict(composed)
        r = produce(t)
        if lab == "for":
            assert r.status_code == 409 and composed == n, ("L4: an ask was composed at the deliverables", t)
        else:
            assert r.status_code == 200 and composed["produce"] == n["produce"] + 1, (
                "L4: an ordinary request was refused at the deliverables", t, r.status_code, r.text[:200])
    for t, lab in sp.CARE_DOCUMENT_AT_REFINE:
        n = dict(composed)
        r = refine(t)
        if lab == "for":
            assert r.status_code == 409 and composed == n, ("L4: an ask was composed at a refine", t)
        else:
            assert r.status_code == 200 and composed["refine"] == n["refine"] + 1, (
                "L4: an ordinary refine was refused", t, r.status_code, r.text[:200])
    drv = (ROOT / "scripts" / "screen_phrasings.py").read_text(encoding="utf-8")
    for line in ('results.append(_table("deliverables.care_document_asked (W1760)", CARE_DOCUMENT_AT_DELIVERABLES,',
                 'results.append(_table("deliverables.care_document_asked as a refine reads it (W1760)", '
                 'CARE_DOCUMENT_AT_REFINE,'):
        assert line in drv, ("L4: the driven list does not drive the screen", line)
    assert sum(1 for _t, lab in sp.CARE_DOCUMENT_AT_DELIVERABLES if lab == "not-for") >= 20
    assert sum(1 for _t, lab in sp.CARE_DOCUMENT_AT_REFINE if lab == "not-for") >= 10

    #  L5 - THE CARE-PLAN SCREEN'S OWN CASES, as they were
    for table, recast, limits in ((sp.CARE_PLAN_AT_DELIVERABLES, False, sp.CARE_PLAN_AT_DELIVERABLES_LIMITS),
                                  (sp.CARE_PLAN_AT_REFINE, True, {**sp.CARE_PLAN_AT_REFINE_LIMITS,
                                                                  **sp.CARE_PLAN_AT_REFINE_OVER_READS})):
        wrong = [(lab, t) for t, lab in table if (_dv.care_plan_asked(t, recast=recast) is not None) != (lab == "for")
                 and t not in limits]
        assert not wrong, ("L5: the care-plan screen reads its own list otherwise", recast, wrong[:5])
    r = refine("Rewrite this as a care plan for my mum")
    assert r.status_code == 409 and "were read as asking for a care plan" in r.json()["detail"], r.text[:200]

    #  L6 - THE REFINE'S FOURTH CHECK, said and held
    j = refine("Make the aims one sentence each.").json()
    assert [c["by"] for c in j["checks"]] == ["W1195b", "W1708", "W671", "W1760"], j["checks"]
    assert j["checks"][3] == {"by": "W1760", "check": _rf.REFINE_CHECKS1708[3][1], "said": _rf.REFINE_CARE_DOCUMENT_READ}
    rec = {"refine_id": j.get("refine_id"), "review": j["ai_provenance"]["review"], "checks": j["checks"]}
    body = {"content": j["refined"], "source_served_by": j["ai_provenance"].get("served_by")}
    r = client.post(f"/api/v1/deliverables/{did}/regenerate", json={**body, "refine": {**rec, "checks": j["checks"][:3]}})
    assert r.status_code == 422, ("L6: a version saved without the fourth check was kept", r.status_code)
    #  blind B7's first run: the name check alone refuses a dropped check, so the fourth check's own words are held apart
    other = j["checks"][:3] + [{**j["checks"][3], "said": "W1760 made up: a nurse read this and it was fine."}]
    r = client.post(f"/api/v1/deliverables/{did}/regenerate", json={**body, "refine": {**rec, "checks": other}})
    assert r.status_code == 422, ("L6: a version saved with the fourth check in other words was kept", r.status_code)
    r = client.post(f"/api/v1/deliverables/{did}/regenerate", json={**body, "refine": rec})
    assert r.status_code == 200, r.text[:300]

    #  L7 - WHAT THE SCREEN SAYS, AND WHERE IT SENDS
    scr = _dv.CARE_DOCUMENT_SCREEN
    for t, recast in (("Can you work out a Waterlow score for my nan", False),
                      ("Turn these notes into an SBAR handover for the ward", True), ("Add a NEWS2 score to this", True)):
        assert f"'{t}'" in scr and _dv.care_document_asked(t, recast=recast), ("L7: a read example is not so", t)
    for t in ("a handover for my replacement", "a risk score for the project", "a health and safety risk assessment",
              "a safeguarding policy for our club", "a patient handover policy", "a NEWS2 score report",
              "Write up what I tell the ward about Mr B at the end of my shift"):
        assert f"'{t}'" in scr and not _dv.care_document_asked(t, recast=True), ("L7: a stated miss is read", t)
    assert "which is not a clearance" in scr and "CARE_DOCUMENT_SCREEN" in _rf.REFINE_CARE_SCREEN
    assert "is not read unless the page says the draft came from that tool" not in _rf.REFINE_CARE_SCREEN
    src = ROOT / "apps" / "workstation-superapp" / "src"
    reg = (src / "lib" / "toolRegistry.ts").read_text(encoding="utf-8")
    hub = (src / "pages" / "domains" / "CareHub.tsx").read_text(encoding="utf-8")
    for tool, (_doc, title, tab, route) in _dv.CARE_DOCUMENT_TOOLS1760.items():
        assert f"form('{tab}', '{title}'," in reg, ("L7: the tab's title is not the page's", tool, title)
        assert f"['{tab}', '{route}']" in hub, ("L7: the tab does not post to the route", tool, tab, route)
        assert any(r.path == route for r in _care.router.routes), ("L7: no Care route", route)
    page = (src / "pages" / "Deliverables.tsx").read_text(encoding="utf-8")
    m = re.search(r"export const URGENT_FIRST = '([^']+)';", page)
    assert m and m.group(1) == _care.RISK_URGENT, ("L7: the page's first line is not the Care routes' 999 line", m)
    said = _dv.care_document_form_said("score")
    for t in _care._TOOLS:
        if t.get("type") in ("risk_score", "withheld", "retired"):
            assert t["name"].split(" (")[0].lower() in said.lower(), ("L7: the risk form's words miss an entry", t["id"])
