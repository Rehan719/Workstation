"""LANE-E W1817 (P5.15 clauses 8 and 7) - a review that missed something is answered: a miss found later is recorded
against the agent that reviewed, enters the method through its own door, and a miss repeated becomes a check put to a
person; and the money discipline's ceiling is stated.

Built in lane E (the Owner's local session) beside the cloud's rounds; the cloud moves this guard into the spine at
integration. Its own copy of the spine's `client` fixture is here, so this file runs alone:
    python -m pytest integration_tests/test_lane_e_w1817.py -q
The review records and the misses are stores of the test's own; every record, model and person is made up.
"""
import asyncio
import inspect
import json
import os
import pathlib
import re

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


def test_w1817_a_miss_is_recorded_against_the_reviewing_agent_and_a_repeat_asks_a_person(client, monkeypatch, tmp_path):
    """W1817 (lane E), sign-in off (an administrator's routes, the one person using this machine), over a store of
    review records and a store of misses of the test's own:
    L1 a miss against a made-up agent's review is kept with the agent, its model and build, copied from the review; it
       is shown beside the agent's rates, which it does not change; the review is unchanged; a person's signed review
       and a rule's check are refused as the record of a miss; the checklist item is the discipline's own words;
    L2 the miss reaches the method only through /derive, with the closed register row it rests on; a miss with no row
       is refused there, and one given another row; no other door of the method reads a miss;
    L3 a second miss of the same kind puts one check to an administrator on the one list of what waits, and the agent's
       next review of that tool, and the tool's statement, say a person's check is asked for;
    L4 the money discipline's rungs are said by the review cell and the method, and nothing here reaches a payment
       path; the misses' store is in the retention register."""
    from agentic_core.api import _review_calibration as _cal
    from agentic_core.api import _review_misses as _rm
    from agentic_core.api import _review_tier as _rt
    from agentic_core.api import method as _md
    from agentic_core.api import review_options as _ro
    for k in ("AUTH_ENABLED", "SELF_SERVE_SIGNUP_ENABLED"):
        monkeypatch.delenv(k, raising=False)
    records, misses = tmp_path / "w1817_review_records.json", tmp_path / "w1817_review_misses.json"
    monkeypatch.setattr(_rt, "_path", lambda: records)
    monkeypatch.setattr(_rm, "_path", lambda: misses)
    item, other = _cal.load_set("care")["checklist"][0], _cal.load_set("care")["checklist"][1]
    agent_rec = {"record_id": "rev-w1817-agent", "tool": "care_handover", "tier": _rt.REVIEWED_BY_AGENT,
                 "date": "2026-11-28", "agent": "care-reviewer", "discipline": "care",
                 "model": "w1817-stand-in-model", "build": "w1817-made-up-build", "tool_version": "w1817-made-up-version",
                 "checklist": "the care set's checklist (made up for W1817)"}
    person_rec = {"record_id": "rev-w1817-person", "tool": "care_handover", "tier": _rt.SIGNED_BY_PERSON,
                  "date": "2026-11-28", "name": "A Made-up Person", "credential_as_stated": "a made-up credential"}
    rule_rec = {"record_id": "rev-w1817-rule", "tool": "care_handover", "tier": _rt.CHECKED_BY_RULE,
                "date": "2026-11-28", "rule": "a made-up rule", "test": "a made-up test"}
    records.write_text(json.dumps([agent_rec, person_rec, rule_rec]), encoding="utf-8")
    before = records.read_bytes()
    rates = {k: v for k, v in client.get("/api/v1/review/calibration/care-reviewer").json().items()
             if k not in ("misses", "today")}

    def miss(**over):
        body = {"record_id": "rev-w1817-agent", "item": item, "what": "W1817 made up: a replaced guideline was cited",
                "found_in": "an audit finding", "found_ref": "W1817 a made-up finding", "found_on": "2026-11-29"}
        return client.post("/api/v1/review/misses", json={**body, **over})

    #  L1 - THE MISS, KEPT WITH THE AGENT
    r = miss()
    assert r.status_code == 200, r.text[:300]
    m1 = r.json()["miss"]
    assert (m1["agent"], m1["model"], m1["build"], m1["tool"], m1["tool_version"]) == (
        "care-reviewer", "w1817-stand-in-model", "w1817-made-up-build", "care_handover", "w1817-made-up-version"), m1
    assert r.json()["check_asked"] is None and r.json()["times_of_its_kind"] == 1
    assert records.read_bytes() == before, "L1: a miss changed the review it was missed in"
    cal = client.get("/api/v1/review/calibration/care-reviewer").json()
    assert {k: v for k, v in cal.items() if k not in ("misses", "today")} == rates, "L1: a miss changed the agent's rates"
    assert cal["misses"]["count"] == 1 and cal["misses"]["misses"][0]["item"] == item, cal["misses"]
    assert cal["misses"]["basis"] == _rm.OF_AGENT_BASIS
    listed = {x["record_id"]: x for x in client.get("/api/v1/review/records").json()["records"]}
    assert listed["rev-w1817-agent"]["agent_misses"]["count"] == 1, listed["rev-w1817-agent"].get("agent_misses")
    assert "agent_misses" not in listed["rev-w1817-person"] and "agent_misses" not in listed["rev-w1817-rule"]
    for rid, kind in (("rev-w1817-person", "a qualified person's signed review"), ("rev-w1817-rule", "a rule's check")):
        r = miss(record_id=rid)
        assert r.status_code == 409 and r.json()["detail"] == _rm.NO_PERSON.format(kind=kind), r.text[:200]
    for bad, status in (({"item": "W1817 an item no checklist holds"}, 422), ({"found_in": "a rumour"}, 422),
                        ({"found_on": "2999-01-01"}, 422), ({"what": " "}, 422), ({"record_id": "rev-none"}, 404),
                        ({"agent": "w1817-someone-else"}, 422)):
        r = miss(**bad)
        assert r.status_code == status, (bad, r.status_code, r.text[:200])
    assert len(json.loads(misses.read_text(encoding="utf-8"))) == 1, "L1: a refused miss was written"

    #  L2 - THE METHOD'S DOOR, WITH THE CLOSED ROW
    rows = json.loads((ROOT / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]
    done = next(x["id"] for x in rows if x.get("status") == "done")
    open_ = next(x["id"] for x in rows if x.get("status") != "done")
    derive = lambda **b: client.post("/api/v1/method/derive", json={  # noqa: E731
        "defect_class": "w1817 made up", "submit_to_change_control": False, **b})
    r = derive(row_id=done, miss_id=m1["miss_id"])
    assert r.status_code == 409 and "names no register row" in r.json()["detail"], r.text[:200]
    m2 = miss(row_id=done, item=other).json()["miss"]
    r = derive(row_id=done, miss_id=m2["miss_id"])
    assert r.status_code == 200, r.text[:300]
    cand = r.json()["candidate"]
    assert cand["from_miss"]["miss_id"] == m2["miss_id"] and cand["from_miss"]["agent"] == "care-reviewer", cand
    assert cand["derived_from"]["row_id"] == done and cand["state"] == "CANDIDATE"
    assert derive(row_id=open_, miss_id=m2["miss_id"]).status_code in (400, 409)
    assert derive(row_id=done, miss_id="miss-none").status_code == 404
    src = inspect.getsource(_md)
    assert src.count("_review_misses") == 1 and "_review_misses" in inspect.getsource(_md.derive_lesson), (
        "L2: another door of the method reads a miss")
    assert "miss_id" not in _md.AmendmentRequest.model_fields, "L2: the amendment door takes a miss"

    #  L3 - A REPEAT ASKS A PERSON
    wait = lambda: [i for i in client.get("/api/v1/waiting").json()["items"] if i.get("kind") == "check"]  # noqa: E731
    assert wait() == [], "L3: a single miss asked a person's check"
    r = miss(what="W1817 made up: a second time")
    assert r.status_code == 200 and r.json()["times_of_its_kind"] == 2, r.text[:200]
    said = _rm.CHECK_SAID.format(agent="care-reviewer", item=item, tool="care_handover", times=2)
    assert r.json()["check_asked"] == said
    w = wait()
    assert len(w) == 1 and (w[0]["on"], w[0]["ref"], w[0]["what"]) == ("care_handover", said, _rm.WAITING_SAID), w
    assert _rt.review_statement("care_handover")["persons_check_asked"] == [said]
    assert "persons_check_asked" not in _rt.review_statement("care_risk_assess"), "L3: another tool asks a check"
    nxt = {**{k: v for k, v in agent_rec.items() if k != "record_id"}, "date": "2026-11-29",
           "sources_read": [{"source": "rcp-news2", "page": "a made-up page", "read_on": "2026-11-19"}],
           "could_not_check": "nothing (made up for W1817)"}
    r = client.post("/api/v1/review/record", json=nxt)
    assert r.status_code == 200, r.text[:300]
    stored = next(x for x in json.loads(records.read_text(encoding="utf-8")) if x["record_id"] == r.json()["record_id"])
    assert stored["persons_check_asked"] == [said], stored
    assert {k: v for k, v in json.loads(records.read_text(encoding="utf-8"))[0].items()} == agent_rec, (
        "L3: the past review changed")

    #  L4 - THE MONEY DISCIPLINE'S RUNGS; NO PAYMENT PATH
    for got in (client.get("/api/v1/review/records").json(), client.get("/api/v1/method").json()):
        assert got["money_readiness"] == _ro.MONEY_RUNGS
    for s in ("three rungs", "virtual", "on paper", "stop at the second rung", "a payment provider's test mode",
              "waits behind the real-money boundary (P4.6)"):
        assert s in _ro.MONEY_RUNGS, s
    own = (ROOT / "agentic_core" / "api" / "_review_misses.py").read_text(encoding="utf-8")
    assert not re.search(r"(?m)^\s*(?:from|import)\s+\S*(?:payments|owner_payments|stripe)", own), "L4: a payment import"
    reg = json.loads((ROOT / "docs" / "RETENTION_REGISTER.json").read_text(encoding="utf-8"))
    entry = [e for e in reg["stores"] if e.get("store") == _rm.STORE]
    assert len(entry) == 1 and entry[0]["writer"] == ["agentic_core/api/_review_misses.py:_path"], (
        "L4: the misses' store is not in the register", entry)
    assert not re.search(r"\bprofessional\b(?! has reviewed| reviewed)", _rm.CHECK_SAID + _rm.OF_AGENT_BASIS
                         + _rm.WAITING_SAID), "an agent is called a professional"
