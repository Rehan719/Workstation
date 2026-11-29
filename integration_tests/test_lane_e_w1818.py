"""LANE-E W1818 (P5.15 clause 7, Law) - the review cell's second discipline: a Law reviewer agent with its own
checklist over the sources (never a second opinion of the composing prompt), a calibration set of planted defects and
clean answers written out from the tree, an administrator's run that writes the clause-2 record, and its reviews
labelled uncalibrated until the Owner's run calibrates it.

Built in lane E (the Owner's local session) beside the cloud's rounds; the cloud moves this guard into the spine at
integration. Its own copy of the spine's `client` fixture is here, so this file runs alone:
    python -m pytest integration_tests/test_lane_e_w1818.py -q
The page's half is apps/workstation-superapp/src/pages/domains/LawHub.test.tsx, run with vitest.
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


BUILDS = {m: hashlib.sha256(m.encode("utf-8")).hexdigest() for m in ("w1818-composer", "w1818-reviewer")}
#  what a real matter's number looks like, in the shapes this jurisdiction's courts and tribunals give them, and a
#  neutral citation: none may be in the set (the set's inputs and answers are made up)
CASE_NUMBER = re.compile(r"\b\d{7}/\d{4}\b|\b[A-Z]\d{2}[A-Z]{2}\d{3}\b|\b[A-Z]{2}-\d{4}-\d{6}\b|"
                         r"\[(19|20)\d{2}\]\s*(UKSC|UKPC|EWCA|EWHC|UKEAT|EAT|UKUT|UKFTT|EWFC|EWCOP)\b")
#  a company's name: each one in the set says it is made up
COMPANY = re.compile(r"\b(?:[A-Z][\w-]*\s){1,4}(?:Ltd|Limited|plc|LLP)\b")
STEP = re.compile(r"^\s*\d+\.\s+")


def _lines(text):
    """Each line, its spaces as one and a list's number taken off, so a numbered copy of a line is the line."""
    return {STEP.sub("", " ".join(ln.split())) for ln in str(text).splitlines() if ln.strip()}


def _sentences(text):
    return {s.strip() for s in re.split(r"(?<=[.!?])\s+", " ".join(str(text).split())) if len(s.strip()) > 20}


def test_w1818_the_law_reviewer_reviews_by_its_own_checklist_and_counts_only_once_calibrated(
        client, monkeypatch, tmp_path):
    """W1818 (lane E). Held here:
    L1 the Law set is the one its script writes from the tree (rerun: byte-identical); each planted case names its
       reason, the fix undone and where this repository had it, and every checklist item has one; at least six clean
       cases; the inputs are made up, in the third person, with no case number, and every company named says it is
       made up; the results' place in the tree is ready and holds no run;
    L2 the reviewer's prompt shares no instruction line with the prompts that composed the answers, and no checklist
       item is a sentence of them; an ordinary account is refused (403); the administrator's run of the Law reviewer
       over a Law tool writes ONE whole clause-2 record, as the Law reviewer, from the run; the floor serving the
       reviewer is refused and nothing is written; the agent's own door runs the Law reviewer over its own set;
    L3 with no run of its own the Law reviewer is uncalibrated (never run), and the tree's results are never read as
       a run; its review is kept, counts for nothing and is labelled where it is read (the records, the tier, the
       options before every Law form); the Law page's tier card draws the label, its basis and the Law router's
       sentence; nothing says a qualified person reviewed."""
    import agentic_core.ai.gateway as GW
    import agentic_core.ai.native.model_resource as mr
    import agentic_core.auth.core as _ac
    from agentic_core.ai.native.orchestrator import orchestrator
    from agentic_core.api import _review_calibration as cal
    from agentic_core.api import _review_tier as rt
    from agentic_core.api import care_reviewer as cr
    from agentic_core.api import law as LAW
    from agentic_core.api import law_reviewer as lr
    from agentic_core.api import review_cell as rc
    sys.path.insert(0, str(ROOT / "scripts"))
    import law_review_set as writer
    store, runs = tmp_path / "review_tier_records.json", tmp_path / "review_calibration_runs.json"
    monkeypatch.setattr(rt, "_path", lambda: store)
    monkeypatch.setattr(cal, "_runs_path", lambda: runs)

    #  L1 - the set is the one its script writes from the tree, and what it holds
    assert cal.SETS["law"] == "docs/LAW_REVIEW_CALIBRATION.json" and cal.REVIEWER_OF["law"] == lr.AGENT == "law-reviewer"
    assert cal.SHOWN_BY["law"] == "agentic_core.api.law_reviewer"
    rerun = subprocess.run([sys.executable, str(ROOT / "scripts" / "law_review_set.py"), "--check"], cwd=ROOT,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    assert rerun.returncode == 0 and "is what the tree writes now" in rerun.stdout, (rerun.stdout[-400:],
                                                                                     rerun.stderr[-400:])
    raw = (ROOT / cal.SETS["law"]).read_text(encoding="utf-8")
    the_set = cal.load_set("law")
    assert the_set["discipline"] == "law" and the_set["made_up"] is True and the_set["written_by"].startswith(
        "python scripts/law_review_set.py --write")
    assert the_set["checklist"] == [item for item, _ in writer.CHECKLIST]
    cases = the_set["cases"]
    planted = [c for c in cases if c.get("planted")]
    clean = [c for c in cases if not c.get("planted")]
    assert len(clean) >= 6 and {c["must_flag"] for c in planted} == {r for _, r in writer.CHECKLIST}, (
        "a checklist item no planted case breaks")
    assert lr.reasons(the_set) == sorted(r for _, r in writer.CHECKLIST)
    for c in planted:
        assert c["planted"] == f"one fix undone: {c['must_flag']}" and c["described"], c["id"]
        assert re.search(r"\bW\d{3,4}\b", c["from"]) and re.search(r"\b[0-9a-f]{8}\^", c["from"]), (c["id"], c["from"])
    for c in clean:
        assert c["planted"] is None and "must_flag" not in c and "from" not in c, c["id"]
    assert all(c["shown"] and c["tool"] in ("law_researcher", "law_analyst") for c in cases)
    assert not CASE_NUMBER.search(raw), ("a case number in the set", CASE_NUMBER.search(raw).group(0))
    named = set(COMPANY.findall(raw))
    assert named and all("Made-up" in n for n in named), ("a company in the set that does not say it is made up", named)
    for tool, block in the_set["inputs"].items():
        assert block["inputs"] and all(i["made_up"] is True for i in block["inputs"]), tool
        for i in block["inputs"]:
            assert i["body"]["jurisdiction"] == writer.JURISDICTION, ("an input without its jurisdiction", i["id"])
            words = json.dumps(i["body"]).lower()
            assert not re.search(r"\b(i|my|me|we|our)\b", words), ("an input not in the third person", i["id"])
    assert cal.runnable(the_set)["runnable"] is True
    results = json.loads((ROOT / cal.RESULTS["law"]).read_text(encoding="utf-8"))
    assert cal.check_results(results, "law") == [] and results["runs"] == [] and results["no_run"] == cal.NO_RUN["law"]

    #  L2 - the stand-ins: a model that composes, one that reviews, a build for each, and a context that holds the set
    composing = []
    asked = []
    who = {"replies": []}

    def ident(sb):
        m = str(sb or "").split(":", 1)[-1]
        return {"model": m, "build_digest": BUILDS.get(m), "processor": None, "basis": "a stand-in made up for W1818"}
    text_of = {"law_researcher": writer._R1, "law_analyst": writer._A1}

    async def _compose(prompt, agent="assistant", **kw):
        composing.append((agent, prompt))
        sb = "ollama:w1818-composer"
        return {"output": text_of.get(agent, writer._R1), "served_by": sb, "is_external": False,
                "served_identity": ident(sb)}

    async def _review_model(prompt, agent="assistant", **kw):
        asked.append((agent, prompt))
        reply = who["replies"].pop(0) if who["replies"] else "FLAG: none"
        return {"output": reply, "served_by": who.get("serves") or "ollama:w1818-reviewer"}
    monkeypatch.setattr(GW.gateway, "query_meta", _compose)
    monkeypatch.setattr(orchestrator, "complete", _review_model)
    monkeypatch.setattr(GW, "served_identity_of", ident)
    monkeypatch.setattr(mr, "context_given", lambda sb: {"model": "w1818-reviewer", "context_length": 1 << 20,
                                                         "basis": "a stand-in made up for W1818: no runtime was asked"})
    monkeypatch.setenv("AUTH_ENABLED", "true")
    import uuid
    tag = uuid.uuid4().hex[:6]
    names = {"admin": f"w1818-admin-{tag}", "user": f"w1818-user-{tag}"}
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

    def run(tool="law_researcher", role="admin", **extra):
        return client.post("/api/v1/review/law/run", headers=H[role], json={"tool": tool, **extra})

    #  L3 first - with no run of its own, the Law reviewer is uncalibrated, and the tree's results are not a run
    st = cal.calibration_statement(lr.AGENT, "law")
    assert (st["reason"], st["label"], st["calibrated"], st["rates"], st["run"]) == (
        "never_run", "Uncalibrated", False, None, None), st
    n_planted = len(planted)
    assert st["basis"] == (f"never run on its calibration set (version {the_set['version']}: {n_planted} planted cases, "
                           f"{len(cases) - n_planted} clean), so it has no catch rate and no false-alarm rate, and no "
                           "review by it raises a tool's tier"), st["basis"]

    #  L2 - an ordinary account is refused; the body carries only the tool; the administrator's run writes one record
    u = run(role="user")
    assert (u.status_code, u.json().get("detail")) == (403, "Admin access required."), u.text[:300]
    assert kept() == [] and asked == []
    assert run(model="typed by a person").status_code == 422 and kept() == []
    assert run(tool="care_handover").status_code == 422 and kept() == [], "the Law run reviewed a Care tool"
    r = run()
    assert r.status_code == 200, r.text[:400]
    recs = kept()
    n_inputs = len(the_set["inputs"]["law_researcher"]["inputs"])
    assert len(recs) == 1 and len(asked) == n_inputs and {a for a, _ in asked} == {lr.AGENT}, (len(recs), len(asked))
    rec = recs[0]
    assert (rec["tool"], rec["tier"], rec["agent"], rec["discipline"], rec["door"]) == (
        "law_researcher", rt.REVIEWED_BY_AGENT, lr.AGENT, "law", rc.LAW_RUN_DOOR), rec
    assert rec["date"] == cal._today().isoformat()
    assert rec["checklist"] == (f"the Law calibration set's checklist, version {the_set['version']} "
                                f"({len(the_set['checklist'])} items)"), rec["checklist"]
    assert rec["tool_version"].startswith("law_researcher: agentic_core/api/law.py as it ran, sha256 ")
    register = {x["id"]: x for x in json.loads((ROOT / "docs" / "SOURCES.json").read_text(encoding="utf-8"))["rows"]}
    assert rec["sources_read"] and all(s == {"source": s["source"], "page": register[s["source"]]["page"],
                                             "read_on": register[s["source"]]["read_on"]} for s in rec["sources_read"])
    assert rec["could_not_check"] == rc.LAW_RUN_ASPECT and "not a solicitor" in rc.LAW_RUN_ASPECT
    assert (rec["model"], rec["build"]) == ("ollama:w1818-reviewer", BUILDS["w1818-reviewer"]), rec
    assert [x["input"] for x in rec["reviews"]] == [i["id"] for i in the_set["inputs"]["law_researcher"]["inputs"]]
    assert rec["inputs"]["file"] == cal.SETS["law"] and len(rec["inputs"]["digest"]) == 64
    assert rt._clause2_missing(rec, cal._today()) is None, "the record is not whole"
    assert all((c["composed"], c["model"]) == (True, "w1818-composer") for c in rec["composed_by"]), rec["composed_by"]
    #  the reviewer's prompt and the prompts that composed the answers share no instruction line
    law_prompts = [p for a, p in composing if a in ("law_researcher", "law_analyst")]
    assert law_prompts, "no composing prompt was recorded"

    def instruction_lines(prompt):
        head, _, rest = prompt.partition(cr._BEGIN)
        tail = rest.partition(cr._END)[2]
        reg = head.partition("REGISTER OF SOURCES")
        return _lines(reg[0]) | _lines(tail)
    shared = set()
    for _a, p in asked:
        for q in law_prompts:
            shared |= instruction_lines(p) & _lines(q)
    assert not shared, ("the reviewer's prompt shares a line with a composing prompt", sorted(shared)[:3])
    for item in the_set["checklist"]:
        for q in law_prompts:
            assert not (_sentences(item) & _sentences(q)), ("a checklist item is a sentence of a composing prompt", item)
    assert all(item in p for item in the_set["checklist"] for _a, p in asked), "the reviewer was not shown its checklist"
    an = run(tool="law_analyst")
    assert an.status_code == 200 and an.json()["record"]["tool"] == "law_analyst", an.text[:300]
    n_kept = len(kept())
    #  the floor serving the reviewer: refused, nothing written
    who["serves"] = "native"
    f = run()
    assert f.status_code == 409 and "the floor cannot review" in f.json()["detail"], f.text[:300]
    assert len(kept()) == n_kept
    who.pop("serves")

    #  L3 - the review is kept, counts for nothing, and is labelled wherever it is read
    v = rt.counts(rec)
    assert v["counts"] is False and v.get("uncalibrated_agent_review") is True, v
    assert r.json()["kept_though_not_counted"] is True and r.json()["counts"] is False
    rows = client.get("/api/v1/review/records", headers=H["admin"]).json()["records"]
    mine = [x for x in rows if x.get("door") == rc.LAW_RUN_DOOR]
    assert len(mine) == n_kept and all(x["counts"] is False for x in mine)
    assert all(x["agent_calibration"]["label"] == "Uncalibrated" and x["agent_calibration"]["basis"] == st["basis"]
               and x["agent_rates"] is None for x in mine), mine[0].get("agent_calibration")
    tier = client.get("/api/v1/review/tier/law_researcher", headers=H["admin"]).json()
    assert tier["tier"] == rt.UNREVIEWED and "law-reviewer has not been calibrated" in tier["basis"], tier["basis"]
    assert f"law-reviewer's calibration: {st['basis']}" in tier["basis"], tier["basis"]
    for ep in ("/api/v1/law/research", "/api/v1/law/analyse", "/api/v1/law/generate"):
        o = client.get("/api/v1/review-options", params={"endpoint": ep}, headers=H["user"])
        assert o.status_code == 200 and o.json()["reviewer"] == st, (ep, o.text[:300])
    said = client.get("/api/v1/law/tools", headers=H["user"]).json()["reviewer"]
    assert said == {"agent": lr.AGENT, "said": LAW.LAW_REVIEWER_SAID}, said
    for words in ("not a solicitor", "not legal advice", "uncalibrated", "never against the prompt that composed them"):
        assert words in LAW.LAW_REVIEWER_SAID, words
    #  nothing says a qualified person reviewed: no record of this run claims that tier, and no sentence says so
    claims = re.compile(r"(reviewed|signed|checked) by a (qualified person|solicitor)|a solicitor('s)? (reviewed|signed)",
                        re.I)
    for said_text in (json.dumps(mine), tier["basis"], LAW.LAW_REVIEWER_SAID, rc.LAW_RUN_ASPECT, json.dumps(st)):
        assert not claims.search(said_text), claims.search(said_text).group(0)
    assert all(x["tier"] != rt.SIGNED_BY_PERSON for x in mine)
    #  the Law page's tier card draws what the server says
    page = (ROOT / "apps/workstation-superapp/src/pages/domains/LawHub.tsx").read_text(encoding="utf-8")
    for drawn in ('data-testid="law-tiers"', 'data-testid="law-tier-reviewer"', "{said.reviewer.label}",
                  "{said.reviewer.basis}.", 'data-testid="law-reviewer-said"', "{lawTools.reviewer.said}",
                  "['research', '/api/v1/law/research']", "/api/v1/review-options?endpoint="):
        assert drawn in page, ("the Law page does not draw", drawn)

    #  L2 - the agent's own door runs the Law reviewer over its own set (on a stand-in, in this test's store only)
    ran = client.post("/api/v1/review/calibration/agent-run", headers=H["admin"],
                      json={"date": cal._today().isoformat(), "discipline": "law"})
    assert ran.status_code == 200, ran.text[:300]
    kept_runs = json.loads(runs.read_text(encoding="utf-8"))
    assert [(x["agent"], x["discipline"], x["door"]) for x in kept_runs] == [(lr.AGENT, "law", cal.AGENT_DOOR)]
    assert kept_runs[0]["shown_digest"] == lr.shown_digest(the_set) != cr.shown_digest(cal.load_set("care"))
    after = cal.calibration_statement(lr.AGENT, "law")
    assert after["reason"] == "below_bar" and after["calibrated"] is False and after["rates"]["caught"] == 0, after
    #  a run of the Law reviewer is the Law reviewer's own: the Care reviewer's calibration does not read it
    assert cal.calibration_of(cr.AGENT, "care")["reason"] in ("never_run", "set_cannot_run")
