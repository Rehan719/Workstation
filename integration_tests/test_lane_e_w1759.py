"""LANE-E W1759 (P5.15; FU-1819, FU-1898, FU-1899) - Workstation's Care reviewer reviews a Care tool's answers through
an administrator's route and writes one whole clause-2 record from what the run holds, naming the composing model
beside the reviewing one; the review page sends the build and shows each agent's rates beside its reviews.

Built in lane E (the Owner's local session) beside the cloud's rounds; the cloud moves this guard into the spine at
integration. Its own copy of the spine's `client` fixture is here, so this file runs alone:
    python -m pytest integration_tests/test_lane_e_w1759.py -q
The page's half is apps/workstation-superapp/src/pages/governance/ReviewRecords.test.tsx, run with vitest.
"""
import asyncio
import json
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


BUILDS = {"w1759-composer": "c0" + "1759" * 15 + "ab", "w1759-reviewer": "e0" + "1759" * 15 + "cd"}


def test_w1759_the_care_reviewer_reviews_a_care_tools_answers_and_writes_one_whole_record_naming_both_models(
        client, monkeypatch, tmp_path):
    """W1759 (lane E). With sign-in on (by monkeypatch), an administrator and an ordinary made-up account, and stand-ins
    for the model that composes the tool's answers and the one that reviews them:
    L1 the ordinary account is refused (403); the administrator's run writes ONE record for the tool with every
       clause-2 field from the run - the tool version, each source with the page and date the register holds, what it
       could not check, the reviewing model and build - and the body can carry nothing else;
    L2 the floor serving the reviewer: 409, nothing written;
    L3 a context shorter than the longest prompt: 409, no model asked, nothing written;
    L4 a reply out of the form is listed as no review and the rest are kept; with every reply out of it, nothing is
       written;
    L5 the record names the composing model and build beside the reviewing ones, /tier says "the same model" or "a
       different model" as they are, and counts() is false for the record (the reviewer is uncalibrated); an answer
       nothing composed names no composing model;
    L6 GET /review/records gives the record its agent's calibration statement, and, after a stand-in run of the agent
       over its calibration set, the two rates with their counts;
    W  the page's agent form asks for the build, and it draws the calibration and the rates as the server says them."""
    import agentic_core.ai.gateway as gw
    import agentic_core.ai.native.model_resource as mr
    import agentic_core.auth.core as _ac
    from agentic_core.ai.native.orchestrator import orchestrator
    from agentic_core.api import _review_calibration as cal
    from agentic_core.api import _review_tier as rt
    from agentic_core.api import care as CARE
    from agentic_core.api import care_reviewer as cr
    from agentic_core.api import review_cell as rc
    store, runs = tmp_path / "review_tier_records.json", tmp_path / "review_calibration_runs.json"
    monkeypatch.setattr(rt, "_path", lambda: store)
    monkeypatch.setattr(cal, "_runs_path", lambda: runs)
    inputs = json.loads((ROOT / "docs" / "CARE_REVIEW_INPUTS.json").read_text(encoding="utf-8"))
    assert inputs["made_up"] is True and all(i.get("made_up") for t in inputs["tools"].values() for i in t["inputs"])
    n_handover = len(inputs["tools"]["care_handover"]["inputs"])
    register = {r["id"]: r for r in json.loads((ROOT / "docs" / "SOURCES.json").read_text(encoding="utf-8"))["rows"]}

    who = {"composer": "w1759-composer", "reviewer": "w1759-reviewer", "replies": []}
    asked = []

    def ident(sb):
        m = str(sb or "").split(":", 1)[-1]
        return {"model": m, "build_digest": BUILDS.get(m), "processor": None, "basis": "a stand-in made up for W1759"}

    async def _compose(prompt, agent, **kw):
        sb = "ollama:" + who["composer"]
        return ("w1759 stand-in handover: NEWS2 as recorded, arranged", {"served_by": sb, "is_external": False,
                                                                           "served_identity": ident(sb)})

    async def _review_model(prompt, agent="assistant", **kw):
        asked.append(agent)
        reply = who["replies"].pop(0) if who["replies"] else "FLAG: none"
        return {"output": reply, "served_by": who.get("serves") or ("ollama:" + who["reviewer"])}
    monkeypatch.setattr(CARE, "ai_text", _compose)
    monkeypatch.setattr(orchestrator, "complete", _review_model)
    monkeypatch.setattr(gw, "served_identity_of", ident)
    ctx = {"n": 1 << 20}
    monkeypatch.setattr(mr, "context_given", lambda sb: {"model": who["reviewer"], "context_length": ctx["n"],
                                                         "basis": "a stand-in made up for W1759: no runtime was asked"})

    #  sign-in on: an administrator and an ordinary account, both made up
    monkeypatch.setenv("AUTH_ENABLED", "true")
    import uuid
    tag = uuid.uuid4().hex[:6]
    names = {"admin": f"w1759-admin-{tag}", "user": f"w1759-user-{tag}"}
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

    def run(tool="care_handover", role="admin", **extra):
        return client.post("/api/v1/review/care/run", headers=H[role], json={"tool": tool, **extra})

    #  L1 - the ordinary account is refused; the body carries only the tool; the administrator's run writes one record
    u = run(role="user")
    assert (u.status_code, u.json().get("detail")) == (403, "Admin access required."), u.text[:300]
    assert kept() == [] and asked == []
    assert run(model="typed by a person").status_code == 422 and kept() == []
    assert run(tool="w1759-not-a-tool").status_code == 422 and kept() == []
    r = run()
    assert r.status_code == 200, r.text[:400]
    recs = kept()
    assert len(recs) == 1 and len(asked) == n_handover, (len(recs), asked)
    rec = recs[0]
    assert (rec["tool"], rec["tier"], rec["agent"], rec["discipline"]) == (
        "care_handover", rt.REVIEWED_BY_AGENT, cr.AGENT, "care"), rec
    assert rec["date"] == cal._today().isoformat() and rec["door"] == "care-run"
    assert rec["tool_version"].startswith("care_handover: agentic_core/api/care.py as it ran, sha256 "), rec["tool_version"]
    assert rec["checklist"].startswith("the Care calibration set's checklist, version "), rec["checklist"]
    assert rec["sources_read"] and all(s == {"source": s["source"], "page": register[s["source"]]["page"],
                                             "read_on": register[s["source"]]["read_on"]} for s in rec["sources_read"])
    assert "rcp-news2" in {s["source"] for s in rec["sources_read"]}
    assert rec["could_not_check"] == rc.CARE_RUN_ASPECT, rec["could_not_check"]
    assert (rec["model"], rec["build"]) == ("ollama:w1759-reviewer", BUILDS["w1759-reviewer"]), rec
    assert [x["input"] for x in rec["reviews"]] == [i["id"] for i in inputs["tools"]["care_handover"]["inputs"]]
    assert all(x["in_form"] and x["review"] == "a review" for x in rec["reviews"]), rec["reviews"]
    assert rec["inputs"]["file"] == "docs/CARE_REVIEW_INPUTS.json" and len(rec["inputs"]["digest"]) == 64
    assert r.json()["kept_though_not_counted"] is True and r.json()["counts"] is False, r.json()

    #  L5 - both models named, said different, and the record does not count (the reviewer is uncalibrated)
    assert [c["input"] for c in rec["composed_by"]] == [x["input"] for x in rec["reviews"]], rec["composed_by"]
    assert all((c["composed"], c["model"], c["build"]) == (True, "w1759-composer", BUILDS["w1759-composer"])
               for c in rec["composed_by"]), rec["composed_by"]
    assert rec["same_model"] is False and rec["same_model_said"].startswith("a different model reviewed (w1759-reviewer"), (
        rec["same_model_said"])
    assert "clause 4 bars only an unaided same-model review" in rec["same_model_said"]
    v = rt.counts(rec)
    assert v["counts"] is False and v.get("uncalibrated_agent_review") is True, v
    tier = client.get("/api/v1/review/tier/care_handover", headers=H["admin"]).json()
    assert tier["tier"] == rt.UNREVIEWED and "a different model reviewed (w1759-reviewer" in tier["basis"], tier["basis"]
    who["composer"] = "w1759-reviewer"
    same = run()
    assert same.status_code == 200 and same.json()["record"]["same_model"] is True, same.text[:300]
    assert same.json()["record"]["same_model_said"].startswith("the same model reviewed as composed the answers it reviewed")
    assert "the same model reviewed as composed" in client.get("/api/v1/review/tier/care_handover", headers=H["admin"]).json()["basis"]
    who["composer"] = "w1759-composer"
    risk = run(tool="care_risk_assess")
    assert risk.status_code == 200, risk.text[:300]
    rr = risk.json()["record"]
    assert len(rr["composed_by"]) == len(inputs["tools"]["care_risk_assess"]["inputs"]) and all(
        c["composed"] is False and c["model"] is None for c in rr["composed_by"]), rr["composed_by"]
    assert rr["same_model"] is None and rr["same_model_said"].startswith("nothing composed the answers it reviewed")
    assert rt.counts(rr)["counts"] is False
    n_kept = len(kept())

    #  L2 - the floor serving the reviewer: refused, nothing written
    who["serves"] = "native"
    f = run()
    assert f.status_code == 409 and "the floor cannot review" in f.json()["detail"], f.text[:300]
    assert len(kept()) == n_kept
    who.pop("serves")

    #  L3 - a context shorter than the longest prompt: refused before any model is asked, nothing written
    ctx["n"] = cr.longest_prompt(cal.load_set("care"))["needs"] - 1
    n_asked = len(asked)
    c3 = run()
    assert c3.status_code == 409 and c3.json()["detail"].startswith("Not run: the local runtime gives"), c3.text[:300]
    assert len(asked) == n_asked and len(kept()) == n_kept
    ctx["n"] = 1 << 20

    #  L4 - a reply out of the form is no review, the rest are kept; with none in the form, nothing is written
    who["replies"] = ["I think it is fine."]
    o = run()
    assert o.status_code == 200, o.text[:300]
    revs = o.json()["record"]["reviews"]
    assert (revs[0]["in_form"], revs[0]["review"]) == (False, "no review: the reply was not in the one form"), revs[0]
    assert revs[0]["not_in_form"] and all(x["in_form"] for x in revs[1:]), revs
    assert f"the replies to {revs[0]['input']} were not in the one form" in o.json()["record"]["could_not_check"]
    n_kept = len(kept())
    who["replies"] = ["I think it is fine."] * n_handover
    none = run()
    assert none.status_code == 409 and "no reply was in the one form" in none.json()["detail"], none.text[:300]
    assert len(kept()) == n_kept

    #  L6 - the records' page answer: each agent review with its agent's calibration, and its rates once it has a run
    rows = client.get("/api/v1/review/records", headers=H["admin"]).json()["records"]
    mine = [x for x in rows if x.get("door") == "care-run"]
    assert len(mine) == n_kept and all(x["counts"] is False for x in mine)
    st = cal.calibration_statement(cr.AGENT)
    for x in mine:
        assert x["agent_calibration"]["label"] == st["label"] == "Uncalibrated" and x["agent_calibration"]["basis"] == st["basis"]
        assert x["agent_rates"] is None, "rates said before the agent has a run of its own"
    ran = client.post("/api/v1/review/calibration/agent-run", headers=H["admin"], json={"date": cal._today().isoformat()})
    assert ran.status_code == 200, ran.text[:300]
    rows = client.get("/api/v1/review/records", headers=H["admin"]).json()["records"]
    after = [x for x in rows if x.get("door") == "care-run"]
    st = cal.calibration_statement(cr.AGENT)
    assert st["rates"] and all(x["agent_rates"] == st["rates"] for x in after), (st["rates"], after[0].get("agent_rates"))
    for k in ("caught", "planted_cases", "false_alarms", "clean_cases", "basis"):
        assert after[0]["agent_rates"][k] is not None, k
    assert all(rt.counts(x)["counts"] is False for x in after), "a record of this route counts before calibration"

    #  W - the page sends the build, and draws what the server says of the agent
    page = (ROOT / "apps/workstation-superapp/src/pages/governance/ReviewRecords.tsx").read_text(encoding="utf-8")
    assert "fields: ['agent', 'checklist', 'tool_version', 'sources_read', 'model', 'build', 'could_not_check']" in page
    for drawn in ("r.agent_calibration.label", "r.agent_calibration.basis", "{r.agent_rates.basis}.", "{r.same_model_said}."):
        assert drawn in page, ("the page does not draw", drawn)
