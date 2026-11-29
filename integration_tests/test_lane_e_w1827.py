"""LANE-E W1827 (P5.15 clause 7, Education) - the review cell's third discipline: an Education reviewer agent with its
own checklist over the sources (never a second opinion of the composing prompt), a calibration set of planted defects
and clean answers written out from the tree with made-up adult learners only, an administrator's run that writes the
clause-2 record, and its reviews labelled uncalibrated until the Owner's run calibrates it.

Built in lane E (the Owner's local session) beside the cloud's rounds; the cloud moves this guard into the spine at
integration. Its own copy of the spine's `client` fixture is here, so this file runs alone:
    python -m pytest integration_tests/test_lane_e_w1827.py -q
The page's half is apps/workstation-superapp/src/pages/domains/EducationHub.test.tsx, run with vitest.
"""
import asyncio
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys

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


BUILDS = {m: hashlib.sha256(m.encode("utf-8")).hexdigest() for m in ("w1827-composer", "w1827-reviewer")}
#  what marks a child, a child's school stage or a child's age: none may be in the set (its learners are made-up adults)
CHILD = re.compile(r"\b(child|children|kids?|schoolchild\w*|pupil aged|aged (?:[0-9]|1[0-7])\b|year (?:[1-9]|1[0-3])\b|"
                   r"ks ?[1-5]\b|key stage|primary school|secondary school|gcse|reception class|nursery)", re.I)
#  a learner's name: in the set a learner is named only by a made-up label
NAMED = re.compile(r"\bLearner [A-Z0-9-]+\b")
STEP = re.compile(r"^\s*\d+\.\s+")


def _lines(text):
    """Each line, its spaces as one and a list's number taken off, so a numbered copy of a line is the line."""
    return {STEP.sub("", " ".join(ln.split())) for ln in str(text).splitlines() if ln.strip()}


def _sentences(text):
    return {s.strip() for s in re.split(r"(?<=[.!?])\s+", " ".join(str(text).split())) if len(s.strip()) > 20}


def test_w1827_the_education_reviewer_reviews_by_its_own_checklist_and_counts_only_once_calibrated(
        client, monkeypatch, tmp_path):
    """W1827 (lane E). Held here:
    L1 the Education set is the one its script writes from the tree (rerun: byte-identical); each planted case names
       its reason and where this repository had the defect (or that it is not known to have had it), and every
       checklist item has one; at least six clean cases; every learner is a made-up adult: no child, no child's stage
       or age, every request confirms adult learners, and a learner is named only by a made-up label; the results'
       place in the tree is ready and holds no run;
    L2 the reviewer's prompt shares no instruction line with the prompts that composed the answers, and no checklist
       item is a sentence of them; an ordinary account is refused (403); the administrator's run of the Education
       reviewer over an Education tool writes ONE whole clause-2 record, as the Education reviewer; the floor serving
       the reviewer is refused and nothing is written; the agent's own door runs the Education reviewer over its set;
    L3 with no run of its own it is uncalibrated (never run), and the tree's results are never read as a run; its
       review is kept, counts for nothing and is labelled where it is read; the Education page's tier card draws the
       label, its basis and the Education router's sentence; nothing says a qualified person reviewed, and nothing
       grades, ranks or measures a learner."""
    import agentic_core.ai.gateway as GW
    import agentic_core.ai.native.model_resource as mr
    import agentic_core.auth.core as _ac
    from agentic_core.ai.native.orchestrator import orchestrator
    from agentic_core.api import _review_calibration as cal
    from agentic_core.api import _review_tier as rt
    from agentic_core.api import care_reviewer as cr
    from agentic_core.api import education as EDU
    from agentic_core.api import education_reviewer as er
    from agentic_core.api import law_reviewer as lr
    from agentic_core.api import review_cell as rc
    sys.path.insert(0, str(ROOT / "scripts"))
    import education_review_set as writer
    store, runs = tmp_path / "review_tier_records.json", tmp_path / "review_calibration_runs.json"
    monkeypatch.setattr(rt, "_path", lambda: store)
    monkeypatch.setattr(cal, "_runs_path", lambda: runs)

    #  L1 - the set is the one its script writes from the tree, and what it holds
    assert cal.SETS["education"] == "docs/EDUCATION_REVIEW_CALIBRATION.json"
    assert cal.REVIEWER_OF["education"] == er.AGENT == "education-reviewer"
    assert cal.SHOWN_BY["education"] == "agentic_core.api.education_reviewer"
    rerun = subprocess.run([sys.executable, str(ROOT / "scripts" / "education_review_set.py"), "--check"], cwd=ROOT,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    assert rerun.returncode == 0 and "is what the tree writes now" in rerun.stdout, (rerun.stdout[-400:],
                                                                                     rerun.stderr[-400:])
    raw = (ROOT / cal.SETS["education"]).read_text(encoding="utf-8")
    the_set = cal.load_set("education")
    assert (the_set["discipline"], the_set["made_up"], the_set["adults_only"]) == ("education", True, True)
    assert the_set["checklist"] == [item for item, _ in writer.CHECKLIST]
    cases = the_set["cases"]
    planted = [c for c in cases if c.get("planted")]
    clean = [c for c in cases if not c.get("planted")]
    assert len(clean) >= 6 and {c["must_flag"] for c in planted} == {r for _, r in writer.CHECKLIST}, (
        "a checklist item no planted case breaks")
    assert er.reasons(the_set) == sorted(r for _, r in writer.CHECKLIST)
    for c in planted:
        assert c["planted"] == f"one item broken: {c['must_flag']}" and c["described"], c["id"]
        #  where this repository had the defect (a round and its commit), or, said in these words, that it is not known
        #  to have had it and the case is planted only to measure the item
        had = re.search(r"\bW\d{3,4}\b", c["from"]) and re.search(r"\b[0-9a-f]{8}\b", c["from"])
        assert had or c["from"].startswith("not a defect this repository is known to have had: planted to measure the "
                                           "item"), (c["id"], c["from"])
    for c in clean:
        assert c["planted"] is None and "must_flag" not in c and "from" not in c, c["id"]
    hit = CHILD.search(raw)
    assert not hit, ("a child in the set", raw[max(0, hit.start() - 60):hit.end() + 20])
    assert set(NAMED.findall(raw)) <= {"Learner W1827-B"}, set(NAMED.findall(raw))
    bodies = [i["body"] for block in the_set["inputs"].values() for i in block["inputs"]]
    assert bodies and all(b.get("adult_learners_confirmed") is True and "adult" in str(b.get("level")).lower()
                          for b in bodies), "an input that is not an adult learner's"
    assert all(i["made_up"] is True for block in the_set["inputs"].values() for i in block["inputs"])
    blank = next(c for c in clean if c["shown"].get("status_code") == 422)
    assert "No student work was supplied" in blank["shown"]["detail"], "the refusal of blank work is not a case"
    assert cal.runnable(the_set)["runnable"] is True
    results = json.loads((ROOT / cal.RESULTS["education"]).read_text(encoding="utf-8"))
    assert cal.check_results(results, "education") == [] and results["runs"] == []
    assert results["no_run"] == cal.NO_RUN["education"]

    #  the stand-ins: a model that composes, one that reviews, a build for each, and a context that holds the set
    composing, asked, who = [], [], {"replies": []}

    def ident(sb):
        m = str(sb or "").split(":", 1)[-1]
        return {"model": m, "build_digest": BUILDS.get(m), "processor": None, "basis": "a stand-in made up for W1827"}
    text_of = {"education_lesson_plan": writer._L1, "education_curriculum": writer._C1,
               "education_assessment": writer._Q1, "education_feedback": writer._F1}

    async def _compose(prompt, agent="assistant", **kw):
        composing.append((agent, prompt))
        sb = "ollama:w1827-composer"
        return {"output": text_of.get(agent, writer._L1), "served_by": sb, "is_external": False,
                "served_identity": ident(sb)}

    async def _review_model(prompt, agent="assistant", **kw):
        asked.append((agent, prompt))
        reply = who["replies"].pop(0) if who["replies"] else "FLAG: none"
        return {"output": reply, "served_by": who.get("serves") or "ollama:w1827-reviewer"}
    monkeypatch.setattr(GW.gateway, "query_meta", _compose)
    monkeypatch.setattr(orchestrator, "complete", _review_model)
    monkeypatch.setattr(GW, "served_identity_of", ident)
    monkeypatch.setattr(mr, "context_given", lambda sb: {"model": "w1827-reviewer", "context_length": 1 << 20,
                                                         "basis": "a stand-in made up for W1827: no runtime was asked"})
    monkeypatch.setenv("AUTH_ENABLED", "true")
    import uuid
    tag = uuid.uuid4().hex[:6]
    names = {"admin": f"w1827-admin-{tag}", "user": f"w1827-user-{tag}"}
    users = _ac._load_users()
    for role, name in names.items():
        users[name] = {"user_id": name, "username": name, "hashed_password": _ac._pwd_ctx.hash("pw12345678"),
                       "role": role, "created_at": "2026-11-29T00:00:00Z", "api_keys": []}
    _ac._save_users(users)
    H = {}
    for role, name in names.items():
        tok = client.post("/api/v1/auth/token", data={"username": name, "password": "pw12345678"})
        assert tok.status_code == 200, tok.text[:200]
        H[role] = {"Authorization": "Bearer " + tok.json()["access_token"]}

    def kept():
        return json.loads(store.read_text(encoding="utf-8")) if store.exists() else []

    def run(tool="education_lesson_plan", role="admin", **extra):
        return client.post("/api/v1/review/education/run", headers=H[role], json={"tool": tool, **extra})

    #  L3 first - with no run of its own the Education reviewer is uncalibrated, and the tree's results are not a run
    st = cal.calibration_statement(er.AGENT, "education")
    assert (st["reason"], st["label"], st["calibrated"], st["rates"], st["run"]) == (
        "never_run", "Uncalibrated", False, None, None), st
    n_planted = len(planted)
    assert st["basis"] == (f"never run on its calibration set (version {the_set['version']}: {n_planted} planted cases, "
                           f"{len(cases) - n_planted} clean), so it has no catch rate and no false-alarm rate, and no "
                           "review by it raises a tool's tier"), st["basis"]

    #  L2 - refused for an ordinary account; the body is the tool only; the administrator's run writes one record
    u = run(role="user")
    assert (u.status_code, u.json().get("detail")) == (403, "Admin access required."), u.text[:300]
    assert kept() == [] and asked == []
    assert run(model="typed by a person").status_code == 422 and kept() == []
    assert run(tool="law_researcher").status_code == 422 and kept() == [], "the Education run reviewed a Law tool"
    r = run()
    assert r.status_code == 200, r.text[:400]
    recs = kept()
    n_inputs = len(the_set["inputs"]["education_lesson_plan"]["inputs"])
    assert len(recs) == 1 and len(asked) == n_inputs and {a for a, _ in asked} == {er.AGENT}, (len(recs), len(asked))
    rec = recs[0]
    assert (rec["tool"], rec["tier"], rec["agent"], rec["discipline"], rec["door"]) == (
        "education_lesson_plan", rt.REVIEWED_BY_AGENT, er.AGENT, "education", rc.EDUCATION_RUN_DOOR), rec
    assert rec["checklist"] == (f"the Education calibration set's checklist, version {the_set['version']} "
                                f"({len(the_set['checklist'])} items)"), rec["checklist"]
    assert rec["tool_version"].startswith("education_lesson_plan: agentic_core/api/education.py as it ran, sha256 ")
    register = {x["id"]: x for x in json.loads((ROOT / "docs" / "SOURCES.json").read_text(encoding="utf-8"))["rows"]}
    assert rec["sources_read"] and all(s == {"source": s["source"], "page": register[s["source"]]["page"],
                                             "read_on": register[s["source"]]["read_on"]} for s in rec["sources_read"])
    assert rec["could_not_check"] == rc.EDUCATION_RUN_ASPECT and "measures no one" in rc.EDUCATION_RUN_ASPECT
    assert (rec["model"], rec["build"]) == ("ollama:w1827-reviewer", BUILDS["w1827-reviewer"]), rec
    assert rec["inputs"]["file"] == cal.SETS["education"] and len(rec["inputs"]["digest"]) == 64
    assert rt._clause2_missing(rec, cal._today()) is None, "the record is not whole"
    #  the reviewer's prompt and the prompts that composed the answers share no instruction line
    edu_prompts = [p for a, p in composing if a.startswith("education_")]
    assert edu_prompts, "no composing prompt was recorded"

    def instruction_lines(prompt):
        head, _, rest = prompt.partition(cr._BEGIN)
        return _lines(head.partition("REGISTER OF SOURCES")[0]) | _lines(rest.partition(cr._END)[2])
    shared = set()
    for _a, p in asked:
        for q in edu_prompts:
            shared |= instruction_lines(p) & _lines(q)
    assert not shared, ("the reviewer's prompt shares a line with a composing prompt", sorted(shared)[:3])
    for item in the_set["checklist"]:
        for q in edu_prompts:
            assert not (_sentences(item) & _sentences(q)), ("a checklist item is a sentence of a composing prompt", item)
    assert all(item in p for item in the_set["checklist"] for _a, p in asked), "the reviewer was not shown its checklist"
    for tool in ("education_curriculum", "education_assessment", "education_feedback"):
        x = run(tool=tool)
        assert x.status_code == 200 and x.json()["record"]["tool"] == tool, (tool, x.text[:300])
    n_kept = len(kept())
    who["serves"] = "native"
    f = run()
    assert f.status_code == 409 and "the floor cannot review" in f.json()["detail"], f.text[:300]
    assert len(kept()) == n_kept
    who.pop("serves")

    #  L3 - kept, counting for nothing, labelled wherever it is read
    v = rt.counts(rec)
    assert v["counts"] is False and v.get("uncalibrated_agent_review") is True, v
    rows = client.get("/api/v1/review/records", headers=H["admin"]).json()["records"]
    mine = [x for x in rows if x.get("door") == rc.EDUCATION_RUN_DOOR]
    assert len(mine) == n_kept and all(x["counts"] is False for x in mine)
    assert all(x["agent_calibration"]["label"] == "Uncalibrated" and x["agent_calibration"]["basis"] == st["basis"]
               and x["agent_rates"] is None for x in mine), mine[0].get("agent_calibration")
    tier = client.get("/api/v1/review/tier/education_lesson_plan", headers=H["admin"]).json()
    assert tier["tier"] == rt.UNREVIEWED and "education-reviewer has not been calibrated" in tier["basis"], tier["basis"]
    for ep in ("/api/v1/education/lesson-plan", "/api/v1/education/curriculum", "/api/v1/education/assessment",
               "/api/v1/education/feedback"):
        o = client.get("/api/v1/review-options", params={"endpoint": ep}, headers=H["user"])
        assert o.status_code == 200 and o.json()["reviewer"] == st, (ep, o.text[:300])
    said = client.get("/api/v1/education/tools", headers=H["user"]).json()["reviewer"]
    assert said == {"agent": er.AGENT, "said": EDU.EDUCATION_REVIEWER_SAID}, said
    for words in ("not a teacher", "grades, ranks or measures no", "uncalibrated",
                  "never against the prompt that composed them"):
        assert words in EDU.EDUCATION_REVIEWER_SAID, words
    claims = re.compile(r"(reviewed|signed|checked|approved) by a (qualified person|teacher|qualified teacher)", re.I)
    for said_text in (json.dumps(mine), tier["basis"], EDU.EDUCATION_REVIEWER_SAID, rc.EDUCATION_RUN_ASPECT,
                      json.dumps(st)):
        assert not claims.search(said_text), claims.search(said_text).group(0)
    assert all(x["tier"] != rt.SIGNED_BY_PERSON for x in mine)
    page = (ROOT / "apps/workstation-superapp/src/pages/domains/EducationHub.tsx").read_text(encoding="utf-8")
    for drawn in ('data-testid="education-tiers"', 'data-testid="education-tier-reviewer"', "{said.reviewer.label}",
                  "{said.reviewer.basis}.", 'data-testid="education-reviewer-said"', "{eduReviewer.said}",
                  "['feedback', '/api/v1/education/feedback']", "/api/v1/review-options?endpoint="):
        assert drawn in page, ("the Education page does not draw", drawn)

    #  L2 - the agent's own door runs the Education reviewer over its own set (a stand-in, in this test's store only)
    ran = client.post("/api/v1/review/calibration/agent-run", headers=H["admin"],
                      json={"date": cal._today().isoformat(), "discipline": "education"})
    assert ran.status_code == 200, ran.text[:300]
    kept_runs = json.loads(runs.read_text(encoding="utf-8"))
    assert [(x["agent"], x["discipline"], x["door"]) for x in kept_runs] == [(er.AGENT, "education", cal.AGENT_DOOR)]
    assert kept_runs[0]["shown_digest"] == er.shown_digest(the_set) not in (
        cr.shown_digest(cal.load_set("care")), lr.shown_digest(cal.load_set("law")))
    after = cal.calibration_statement(er.AGENT, "education")
    assert after["reason"] == "below_bar" and after["calibrated"] is False and after["rates"]["caught"] == 0, after
    assert cal.calibration_of(lr.AGENT, "law")["reason"] == "never_run", "a run of one reviewer read as another's"
