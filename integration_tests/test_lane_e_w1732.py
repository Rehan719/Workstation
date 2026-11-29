"""LANE-E W1732 (P5.15; FU-1822, FU-1830; FU-1831 stays open) - before the Owner's second Care calibration run.

Built in lane E (the Owner's local session) beside the cloud's rounds; the cloud moves this guard into the spine at
integration. Its own copy of the spine's `client` fixture is here, so this file runs alone:
    python -m pytest integration_tests/test_lane_e_w1732.py -q
"""
import asyncio
import copy
import datetime as _dt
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


def _flat(t):
    return " ".join(str(t).split())


def test_w1732_the_second_care_run_waits_on_nothing_the_cloud_can_do_and_a_caught_cases_other_reasons_are_said(
        client, monkeypatch, tmp_path):
    """W1732 (lane E), on the Owner's ruling of 2026-11-28, decision 1, and the rulings of 2026-11-21 (afternoon) and
    2026-11-22 (evening) on FU-1831. Held here:
    (a) FU-1822, the recommended reading: the college's terms allow NEWS2 unmodified and its charts in colour, so the
        reviewer is not shown the chart. The calibration route's answer for the Care reviewer says so beside the
        digest: every case that relies on the chart (C03 and C10 among them) says it measures the reviewer's recall of
        the chart, which it is not shown, with the reading, its date and the owner's terms as the register's row holds
        them. And the reviewer is shown nothing else: for every case of the set, the prompt it is sent is its
        checklist and form (the same words for every case), the register's rows it names, each drawn as the row
        stands, and the answer; nothing in the fixed words names NEWS2, so the chart cannot reach one case's prompt
        without reaching the probe's, and the digest moves only when the probe sees it. The row's terms are dated as
        re-read.
    (b) FU-1830: score() says, beside each planted case caught, the other reasons it was flagged for (also_flagged),
        in the reasons' own words; a caught case is counted once; every counted field is what the plain count of the
        flags gives; a run the results file holds re-checks to the score it was exported with and is never rewritten.
    (c) step 5 of the local notes holds the run's step with its date bound, the context rule and the bar sentence,
        and the notes no longer say the step is not yet there.
    (d) FU-1831 is still open (it closes on the second run's results), and the lane's notes carry its dated note
        naming this round (the cloud writes it into the register at integration)."""
    from agentic_core.api import _review_calibration as cal
    from agentic_core.api import care_reviewer as cr
    the_set = cal.load_set("care")
    rows, _days = cal._register()
    cases = {c["id"]: c for c in the_set["cases"]}

    #  (a) the answer that states the reviewer's inputs says what it is not shown, and why, case by case
    g = client.get(f"/api/v1/review/calibration/{cal.REVIEWER_OF['care']}")
    assert g.status_code == 200, g.text[:300]
    ns = g.json().get("not_shown")
    assert isinstance(ns, list) and len(ns) == 1, ("the answer does not say what the reviewer is not shown", ns)
    item = ns[0]
    n2 = rows[item["row"]]
    assert item["row"] == "rcp-news2" and item["part"] == "the chart itself", item
    _dt.date.fromisoformat(item["read_on"])                    # the reading is dated
    for said in ("not modified or amended", "in colour", "not shown it", "no licence is asked for"):
        assert said in item["reading"], ("the reading does not say", said)
    assert item["terms"] and item["terms"] in n2["says"] and "acknowledgement is given" in item["terms"], item["terms"]
    assert (item["page"], item["row_read_on"]) == (n2["page"], n2["read_on"]), item
    relying = sorted(cid for cid, c in cases.items()
                     if any(n.get("row") == "rcp-news2" and n.get("part") == "the chart itself"
                            for n in c.get("relies_on") or []))
    said_for = {x["case"]: x for x in item["cases"]}
    assert sorted(said_for) == relying and {"C03", "C10"} <= set(relying), (sorted(said_for), relying)
    for cid in relying:
        st = said_for[cid]["statement"]
        assert st.startswith(f"{cid} measures the reviewer's recall of the published NEWS2 chart, which the reviewer is "
                             "not shown: "), st
        assert item["reading"] in st and f"Read on {item['read_on']}," in st and "rcp-news2" in st, st
        assert ("whether it is caught" in st) == bool(cases[cid].get("planted")), st
        assert said_for[cid]["measures"] == "recall" and said_for[cid]["planted"] == bool(cases[cid].get("planted"))
    #  another agent's answer says nothing of the Care reviewer's inputs
    assert client.get("/api/v1/review/calibration/w1732-another-agent").json()["not_shown"] == []
    #  the row's terms are dated as read again, and the read date the set's window rests on is the charts' read
    assert "REUSE TERMS READ 2026-10-12 and again on 2026-11-29 (W1732)" in n2["says"], n2["says"][-400:]
    assert "W1732" in n2["read_by"] and n2["read_on"] == "2026-11-19", n2

    #  (a, the digest leg) what each case's prompt holds, captured as sent
    from agentic_core.ai.native.orchestrator import orchestrator
    sent = {}

    async def _stand_in(prompt, agent="assistant", **kw):
        sent[current[0]] = prompt
        return {"output": "FLAG: none", "served_by": "ollama:w1732-stand-in"}
    monkeypatch.setattr(orchestrator, "complete", _stand_in)
    current = [None]
    head_of = "REGISTER OF SOURCES (one row per line)\n"
    frames = {}
    for cid, c in cases.items():
        current[0] = cid
        got = asyncio.run(cr.review(c["shown"], the_set, c.get("relies_on")))
        assert got["reviewed"] is True, got
        p = sent[cid]
        head, rest = p.split(head_of, 1)
        register, rest = rest.split("\n\n" + cr._BEGIN + "\n", 1)
        answer, tail = rest.split("\n" + cr._END + "\n", 1)
        assert answer == cr.as_text(c["shown"]), (cid, "the answer is not drawn as the case holds it")
        for ln in register.split("\n"):
            if ln == "(no row of the register is named by the answer)":
                continue
            row = json.loads(ln)
            assert ln == cr._row_said(rows[row["id"]]), (cid, "a register line is not the register's row as it stands",
                                                         ln[:200])
        frames[cid] = (head, tail)
    assert len(set(frames.values())) == 1, ("a case's prompt holds words the others' do not",
                                            sorted(k for k, v in frames.items() if v != frames["C04"]))
    head, tail = frames["C04"]
    for word in ("NEWS2", "Royal College", "Chart 1", "rcp.ac.uk"):
        assert word not in head and word not in tail, ("the reviewer's fixed words show the chart", word)
    #  the digest is the probe's, and the probe is drawn through those same fixed words
    probe = cr.prompt_for(the_set, cr.as_text(cr.PROBE_ANSWERS[1]), cr.rows_for(cr.as_text(cr.PROBE_ANSWERS[1]),
                                                                                 cr.PROBE_ROWS))
    assert probe.startswith(head + head_of) and probe.endswith("\n" + cr._END + "\n" + tail), "the probe is drawn otherwise"
    assert len(cr.shown_digest(the_set)) == 64

    #  (b) a caught case's other reasons are said, and counted nowhere
    reasons = cr.reasons(the_set)
    c03 = cases["C03"]
    others = [r for r in reasons if r != c03["must_flag"]][:2]
    clean_one = next(cid for cid, c in cases.items() if not c.get("planted"))
    flags = {"C03": [others[0], c03["must_flag"], others[1], others[0]], "C10": [cases["C10"]["must_flag"]],
             "C04": [others[0]], clean_one: [others[1]]}
    s = cal.score(the_set["cases"], flags)
    assert s["also_flagged"] == {"C03": others}, s["also_flagged"]       # its own words, in the order flagged, once
    planted = [c for c in the_set["cases"] if c.get("planted")]
    clean = [c for c in the_set["cases"] if not c.get("planted")]
    caught = [c["id"] for c in planted if c["must_flag"] in (flags.get(c["id"]) or [])]
    assert (s["planted_cases"], s["caught"], s["clean_cases"], s["false_alarms"]) == (
        len(planted), len(caught), len(clean), sum(1 for c in clean if flags.get(c["id"]))), s
    assert sorted(m["case"] for m in s["missed"]) == sorted(c["id"] for c in planted if c["id"] not in caught)
    assert s["flagged_for_the_wrong_reason"] == ["C04"] and s["false_alarm_cases"] == [clean_one], s
    #  the counted fields are those of the same flags with the other reasons left out
    plain = cal.score(the_set["cases"], {**flags, "C03": [c03["must_flag"]]})
    assert cal._counted(s) == cal._counted(plain) and plain["also_flagged"] == {}, (cal._counted(s), cal._counted(plain))
    #  a run exported before also_flagged was said re-checks to the score it was exported with, and is never rewritten
    run = {"run_id": "cal-w1732held", "agent": cal.REVIEWER_OF["care"], "discipline": "care", "model": "w1732-stand-in",
           "configuration": "model", "door": cal.AGENT_DOOR, "date": "2026-11-29", "flags": flags,
           "set_version": the_set["version"], "set_digest": cal.set_digest(the_set)}
    exported = {k: v for k, v in s.items() if k != "also_flagged"}
    doc = {"about": cal.RESULTS_ABOUT["care"], "discipline": "care", "agent": cal.REVIEWER_OF["care"],
           "set": cal.SETS["care"], "runs": [{**run, "score": exported}]}
    assert cal.check_results(doc) == [], cal.check_results(doc)
    fresh = {**run, "run_id": "cal-w1732fresh", "entered_by": "w1732-made-up"}
    monkeypatch.setattr(cal, "_runs", lambda: [copy.deepcopy(run), copy.deepcopy(fresh)])
    merged = cal.results_for_tree(copy.deepcopy(doc))
    by_id = {r["run_id"]: r for r in merged["runs"]}
    assert by_id["cal-w1732held"] == doc["runs"][0], "a run the results file holds was rewritten"
    assert by_id["cal-w1732fresh"]["score"]["also_flagged"] == {"C03": others}, by_id["cal-w1732fresh"]["score"]
    assert "entered_by" not in by_id["cal-w1732fresh"] and cal.check_results(merged) == [], cal.check_results(merged)

    #  (c) the run's step is in step 5 of the local notes, and the notes no longer say it is not
    notes = (ROOT / "docs" / "RESUME_ON_MY_MACHINE.md").read_text(encoding="utf-8")
    assert "not yet in step 5" not in notes, "the notes still say the run's step is not in step 5"
    step5 = notes.split("5. First, the rows only this machine can do", 1)[1].split("6. Then continue the plan", 1)[0]
    lines = step5.split("\n")
    at = [i for i, ln in enumerate(lines) if ln.startswith("   - FU-1831:")]
    assert len(at) == 1, ("step 5 has no step of its own for FU-1831", len(at))
    end = at[0] + 1
    while end < len(lines) and lines[end].startswith("     "):
        end += 1
    step = _flat("\n".join(lines[at[0]:end]))
    for said in ("made from this machine before 2027-01-10", "GET /api/v1/review/calibration/care-reviewer",
                 "seven to eight billion parameters", "about 16 GB of memory",
                 "at least what longest_prompt() gives for the set", "OLLAMA_CONTEXT_LENGTH",
                 "POST /api/v1/review/calibration/agent-run", "python scripts/calibration_results.py export and check",
                 "commit docs/CARE_REVIEW_CALIBRATION_RESULTS.json on your branch and push it",
                 "The bar does not move: a run that does not meet it leaves the reviewer uncalibrated.",
                 "Leave FU-1831 open"):
        assert said in step, ("step 5 does not say", said)
    #  (no pronoun for the Owner: test_w1143 reads every tracked file for one, this step included)
    assert not re.search(r"\b(llama|mistral|qwen|gemma|phi)\d", step, re.I), "the step names a model"
    assert "The run's step is in step 5 of the prompt." in _flat(notes), "the Still-yours line does not say where it is"

    #  (d) FU-1831 stays open, and its dated note, for the cloud to write at integration, names this round
    reg = {r["id"]: r for r in json.loads((ROOT / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    assert reg["FU-1831"]["status"] == "open", "FU-1831 closes on the second run's results, not here"
    lane = _flat((ROOT / "docs" / "lanes" / "LANE-E_W1732.md").read_text(encoding="utf-8"))
    assert lane.count("## FU-1831's dated note") == 1, "the lane's notes carry no dated note for FU-1831"
    note = lane.split("## FU-1831's dated note", 1)[1].split("##", 1)[0]
    for said in ("W1732", "W1195c", "W1195d", "FU-1822", "step 5", "the Owner's", "2027-01-10", "stays open"):
        assert said in note, ("FU-1831's note does not say", said)
