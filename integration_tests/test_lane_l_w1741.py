"""LANE-L W1741 (P5.15, P5.18) - the three Law forms give general information: the research form never applies the law
to a person's facts or recommends a step, the document analyser explains what clauses of a kind commonly mean and what
to ask a solicitor, and no form's words overstate what composes it.

Built in lane L (the Owner's local session) beside the cloud's rounds; the cloud moves this guard into the spine at
integration. Its own copy of the spine's `client` fixture is here, so this file runs alone:
    python -m pytest integration_tests/test_lane_l_w1741.py -q
The page's half is apps/workstation-superapp/src/pages/domains/LawHub.test.tsx, run with vitest.
"""
import asyncio
import os
import pathlib
import re

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("AI_DISABLE_LOCAL", "1")
ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "apps" / "workstation-superapp" / "src"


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


#  what an answer shaped like advice was asked for; none may be in a prompt the forms send now
RESEARCH_ADVICE = ("apply the law to the facts", "Recommended Next Steps", "steps to take", "Practical Considerations",
                   "IRAC")
ANALYSE_GRADES = ("Recommendations", "counterproposal", "Red Flags", "HIGH/MEDIUM/LOW", "Missing Provisions",
                  "Risk Level")


def _quoted_headings(sentence):
    return re.findall(r"'([^']+)'", sentence)


def test_w1741_the_law_forms_give_general_information_and_never_apply_the_law_to_a_persons_facts(client, monkeypatch):
    """W1741 (lane L), on the Owner's rulings of 2026-10-12 (advice 2, 3 and 5) and P5.15's RELEASE ruling. With the
    model stood in by a capture of the prompt it is sent, and AI_DISABLE_LOCAL=1 for the floor's legs:
    L1 the research prompt asks for general information and never for the law applied to the facts, a recommended step
       or a plan; it holds the general-information and the facts instructions; the form's context is not in it, and
       the answer says the context was read only by the screens;
    L2 the routed questions are routed as before, no model called, the urgent routes first;
    L3 the analyser's prompt, for each of the four focuses, grades nothing, lists no missing provisions, recommends
       nothing and proposes nothing, and asks for questions to take to a solicitor;
    L4 every composed research and analyser answer carries the help list, each place with its nations and the day its
       page was read, under a key of its own; the research answer's first key is still "urgent";
    L5 with a model each answer says it is general information, written by an AI model, reviewed by no person and not
       legal advice; with the floor each form's sentence is the one /law/tools serves for it, keeps "NO legal research
       or analysis was performed" and names only headings that form's prompt has;
    L6 the drafter's prompts ask for a first draft and none says "legally sound", "comprehensive" or "complete legal
       document"; every refusal answers as before;
    L7 the page's and the registry's words say no "own AI", "IRAC", "drafts the full document", "recommendations",
       "practical steps" or "next actions"; the research form declares no context field; the help list is drawn under
       the research and the analyser answers."""
    from agentic_core.api import law as LAW
    from agentic_core.legal import directory as _dir
    from agentic_core.legal import specialist as _sp
    sent = []

    async def _model(prompt, agent, **kw):
        sent.append({"agent": agent, "prompt": prompt, "kw": kw})
        return ("w1741 stand-in text", {"served_by": "ollama:w1741-stand-in", "is_external": False,
                                        "posture": "in-house-first"})
    monkeypatch.setattr(LAW, "ai_text", _model)

    #  L1 - the research prompt
    r = client.post("/api/v1/law/research", json={"question": "Can a worker's employer dismiss them for being late?",
                                                  "context": "the worker was late twice", "area_of_law": "employment"})
    assert r.status_code == 200 and len(sent) == 1 and sent[-1]["agent"] == "law_researcher", (r.text[:300], sent)
    p = sent[-1]["prompt"]
    for phrase in RESEARCH_ADVICE:
        assert phrase not in p, ("the research prompt asks for advice", phrase)
    assert LAW.RESEARCH_INSTRUCTION in p and LAW.FACTS_INSTRUCTION in p, p[:600]
    assert "late twice" not in p and "late twice" not in str(sent[-1]["kw"]), "the form's context reached the model"
    for h, _how in LAW.RESEARCH_HEADINGS:
        assert f"## {h} (" in p, h
    a = r.json()
    assert a["method"] == LAW.RESEARCH_METHOD == "general information" and a["context_basis"] == LAW.CONTEXT_BASIS, a

    #  L4 (research) - the help list, under its own key, the urgent routes still first
    help_rows = _dir.rows(LAW.HELP_FROM_A_PERSON)
    assert list(a)[0] == "urgent" and a["urgent"], list(a)[:3]
    assert a["help_from_a_person"] == help_rows and help_rows, a.get("help_from_a_person")
    assert all("nations" in h and "checked" in h for h in a["help_from_a_person"]), a["help_from_a_person"][0]
    assert "routed_to_people" not in a, "a composed answer is said to be routed"
    #  L5 (research, a model) - its own sentence
    for said in ("general information", "written by an AI model", "reviewed by no person", "not legal advice"):
        assert said in a["disclaimer"], ("the research answer does not say", said)
    assert "on this machine" not in a["disclaimer"]

    #  L2 - the routed questions are routed as before: no model, the urgent routes first
    n = len(sent)
    own = client.post("/api/v1/law/research", json={"question": "My employer sacked me, can I sue them?"}).json()
    assert own["method"] == "routed to people - not answered" and own["routed_to_people"] and list(own)[0] == "urgent"
    reg = client.post("/api/v1/law/research", json={"question": "How does indefinite leave to remain work?"}).json()
    assert reg["method"] == "routed to an authorised person - not answered" and list(reg)[0] == "urgent", reg.get("method")
    assert len(sent) == n, "a routed question reached the model"

    #  L3 - the analyser's prompt, for each focus
    doc = "This agreement is between Alpha Ltd and Beta Ltd. Either party may end it on thirty days notice."
    for focus in ("general", "risk", "compliance", "negotiation"):
        x = client.post("/api/v1/law/analyse", json={"document_text": doc, "analysis_focus": focus})
        assert x.status_code == 200 and sent[-1]["agent"] == "law_analyst", (focus, x.text[:200])
        q = sent[-1]["prompt"]
        for phrase in ANALYSE_GRADES:
            assert phrase not in q, ("the analyser's prompt grades or proposes", focus, phrase)
        assert LAW.ANALYSE_INSTRUCTION in q and "## Questions to take to a solicitor (" in q, (focus, q[:500])
        assert doc not in q and sent[-1]["kw"].get("material") == doc, "the document is not handed over as material"
        y = x.json()
        #  L4 (analyser) and L5 (analyser, a model)
        assert y["help_from_a_person"] == help_rows, focus
        assert y["disclaimer"] == LAW.ANALYSE_SAID and "does not assess this document" in y["disclaimer"], y["disclaimer"]

    #  L6 - the drafter's prompts, and every refusal as before
    for t in LAW.drafted_templates():
        g = client.post("/api/v1/law/generate", json={"template_id": t["id"], "parties": {"party_a": "Alpha Ltd"}})
        assert g.status_code == 200 and sent[-1]["agent"] == "law_generator", (t["id"], g.text[:200])
        d = sent[-1]["prompt"]
        for phrase in ("legally sound", "comprehensive", "complete legal document", "Generate the complete"):
            assert phrase not in d, (t["id"], phrase)
        assert "first draft" in d, (t["id"], d[:200])
    assert LAW._DRAFT_CLAIM == "This draft was written by an AI model as a starting point only."
    n = len(sent)
    et1 = client.post("/api/v1/law/generate", json={"template_id": "et1_claim"})
    assert et1.status_code == 409 and "POST /api/v1/law/matter/assemble" in et1.json()["detail"], et1.text[:200]
    held = next(t["id"] for t in LAW._TEMPLATES if _sp.held_for_a_qualified_read(t["id"]))
    h = client.post("/api/v1/law/generate", json={"template_id": held})
    assert h.status_code == 409 and _sp.HELD_REASON in h.json()["detail"], h.text[:200]
    u = client.post("/api/v1/law/generate", json={"template_id": "w1741_not_a_template"})
    assert u.status_code == 404, u.text[:200]
    rs = client.post("/api/v1/law/generate", json={"template_id": "nda", "custom_instructions": "Draft a TR1 for the house"})
    assert rs.status_code == 409, rs.text[:200]
    assert len(sent) == n, "a refused request reached the model"

    #  L5 (the floor) - each form's own sentence, as /law/tools serves it, naming only that form's headings
    monkeypatch.undo()
    forms = {f["id"]: f for f in client.get("/api/v1/law/tools").json()["needs_a_model"]}
    for fid, route, body, headings in (
            ("research", "/api/v1/law/research", {"question": "Can a worker's employer dismiss them for being late?"},
             LAW.RESEARCH_HEADINGS),
            ("compliance", "/api/v1/law/analyse", {"document_text": doc}, LAW.ANALYSE_HEADINGS)):
        f = client.post(route, json=body).json()
        assert (f.get("ai_provenance") or {}).get("floor_note"), (fid, "this leg drives the floor and a model served")
        assert f["disclaimer"] == forms[fid]["when_no_model_serves"], (fid, f["disclaimer"])
        assert "NO legal research or analysis was performed" in f["disclaimer"]
        named = _quoted_headings(f["disclaimer"])
        own_headings = {hh for hh, _ in headings}
        assert named and set(named) <= own_headings, (fid, named, "a heading the form does not have")
        assert f["help_from_a_person"] == help_rows, fid
    assert "Relevant Law" not in forms["compliance"]["when_no_model_serves"]

    #  L7 - the page's and the registry's words, the research form's fields, and the help list drawn
    page = (SRC / "pages" / "domains" / "LawHub.tsx").read_text(encoding="utf-8")
    regy = (SRC / "lib" / "toolRegistry.ts").read_text(encoding="utf-8")
    law_reg = regy[regy.index("{ name: 'Law', route: '/law'"):]
    law_reg = law_reg[:law_reg.index("]}")]
    for txt, where in ((page, "LawHub.tsx"), (law_reg, "toolRegistry.ts, Law")):
        for banned in ("own</span> AI", "own AI", "IRAC", "drafts the full document", "recommendations",
                       "practical steps", "next actions", "composes an answer"):
            assert banned not in txt, (where, banned)
    research_form = page[page.index('endpoint="/api/v1/law/research"'):page.index('endpoint="/api/v1/law/generate"')]
    assert "name: 'context'" not in research_form and "name: 'question'" in research_form, "the research form asks for facts"
    assert 'data-testid="law-research-help"' in page and 'data-testid="law-analyse-help"' in page
    assert page.count("<HelpFromAPerson places={r.help_from_a_person}") == 2 and page.count("{placeSaid(h)}") == 1
    assert "default: 'general'" in page[page.index('endpoint="/api/v1/law/analyse"'):], "the analyser's focus defaults to risk"
