"""G210 (W3561) - THREE ASSESSORS A SLICE, EACH SURFACE CHECKED IN WRITING, AND READERS WHO ARE TESTED THEMSELVES.

  test_g210_three_     a slice's three lists scored, estimated and counted, and a record of one or two assessors read as before;
  test_g210_arabic_    Arabic script an answer quotes is left out of the sealed record, which still is what its session left;
  test_g210_ready_     a later calibration of a kit takes the place of an earlier one, and a counted run waits for all eight;
  test_g210_readers_   rows known to be false are among what the readers are given, and a reader who holds one true is not taken.
What the workflow itself does (the order of the lists, the checks, a missing assessor) is driven in FidelityAuditFinal.test.ts.
Everything is made up: no model is called, and nothing of a kit, a recorded result or a run's finding is printed.
"""
from __future__ import annotations

import copy
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
for p in (str(ROOT), str(ROOT / "integration_tests")):
    if p not in sys.path:
        sys.path.insert(0, p)

import test_g120_audit_evidence as g120  # noqa: E402
import test_g207_audit_parts as g207  # noqa: E402

from scripts import audit_auditors as aa  # noqa: E402
from scripts import audit_calibration as ac  # noqa: E402
from scripts import audit_completeness as comp  # noqa: E402
from scripts import audit_gates as gates  # noqa: E402
from scripts import evidence_index as ei  # noqa: E402

w, tree = g207.w, g120.tree                                  # two fixtures: a made-up launcher's world, a copy of a fingerprint's files
SCRIPT = "\u0628\u0633\u0645 \u0627\u0644\u0644\u0647"       # two words of Arabic script, one run of it
LETTER = "\ufe8f"                                            # a presentation form, which is Arabic script once folded


@pytest.fixture(autouse=True)
def _one_floor(monkeypatch):
    """The native floor's whole import closure is read by each seal and each look at what is current; no test here changes it."""
    monkeypatch.setattr(ac, "native_floor_digest", lambda *a: "f" * 64)


# ══ three assessors ════════════════════════════════════════════════════════════════════════════════════════════════
KIT = {"slice": "s", "planted": [{"id": i, "shows_at": [f"GET /{i}"], "must_flag": "other"} for i in "pqrt"], "false_findings": [],
       "clean": [{"id": f"c{i}", "surface": f"GET /c{i}"} for i in range(6)]}


def _found(at, who=None):
    return {"section": f"made up {at}", "verdict": "STUB", "reason": "other", "places": [f"GET /{at}"], **({"assessor": who} if who else {})}


def _slice(**lists):
    each = {who: [_found(at) for at in found] for who, found in lists.items()}
    return {"region": "s", "status": "ok", "findings": [_found(at, who) for who, found in lists.items() for at in found],
            **{f"findings_{who}": fs for who, fs in each.items()}}


def _scored(s):
    return ac.score({"calibration": "pass 0", "slices": [s]}, KIT)


def test_g210_three_lists_are_one_result_and_estimated_by_pairs():
    got = _scored({**_slice(a="pq", b="qr", c="q"), "assessors": 3})
    assert (got["assessor"]["caught"], got["assessor"]["false_alarms"]) == (3, 0), "what any of the three found is found, once"
    assert got["two_assessors"] is None
    three = got["several_assessors"]
    assert three["assessors"] == 3 and set(three["pairs"]) == {"a-b", "a-c", "b-c"}
    assert three["pairs"]["a-b"] == ac.estimate(2, 2, 1) and three["pairs"]["b-c"] == ac.estimate(2, 1, 1)
    assert (three["plants_all_missed"], three["plants_all_missed_count"]) == (["t"], 1)
    assert all("is_a_count_of_defects" in e and e["is_a_count_of_defects"] is False for e in three["pairs"].values())


def test_g210_three_a_record_of_one_or_two_assessors_reads_as_before():
    two = _scored({**_slice(a="pq", b="q"), "two_assessors": True})
    assert "several_assessors" not in two and two["two_assessors"]["estimate"] == ac.estimate(2, 1, 1)
    assert two["two_assessors"]["plants_both_missed"] == ["r", "t"]
    one = _scored({"region": "s", "status": "ok", "findings": [_found("p")]})
    assert one["two_assessors"] is None and "several_assessors" not in one and one["assessor"]["caught"] == 1
    assert [ac.assessors_of(s) for s in ({}, {"two_assessors": True}, {"assessors": 3}, {"assessors": True}, {"assessors": 0})] == [1, 2, 3, 1, 1]


def test_g210_three_are_sealed_each_by_its_own_slot_and_the_report_says_each_pair(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    agents = [{"role": r, "slot": ac.ROLES[r], "model_reported": None, "prompt_sha256": "1" * 64, "context": f"made up {r}", "prior_exposure": "none"}
              for r in ("assessor", "assessor_b", "assessor_c", "refuter")]
    assert len({a["slot"] for a in agents}) == 4
    rec = {"configuration": "floor", "slices": [], "agents": agents}
    assert [a["role"] for a in ac.seal(rec, ac.load_kit())["agents"]] == [a["role"] for a in agents]
    with pytest.raises(ValueError, match="slot label"):
        ac.seal({**rec, "agents": [*agents[:2], {**agents[2], "slot": agents[1]["slot"]}, agents[3]]}, ac.load_kit())
    from scripts import audit_reproduce as ar
    run = {"configuration": "floor", "agents": agents, "slices": []}
    assert ar.roles_problems(run) == []
    assert ar.roles_problems({**run, "agents": [*agents[:2], {**agents[2], "context": agents[0]["context"]}, agents[3]]})
    harm = ac.HARM_KITS["money"][0]
    of = lambda s: gates.harm_estimates({"configurations": {"floor": {"slices": [{**s, "region": harm}]}}})[f"floor:{harm}"]  # noqa: E731
    assert set(of({**_slice(a="p", b="q", c="p"), "assessors": 3})["pairs"]) == {"a-b", "a-c", "b-c"}
    assert "estimate" in of({**_slice(a="p", b="q"), "two_assessors": True}) and "one assessor's" in of({"findings": []})


# ══ Arabic script ══════════════════════════════════════════════════════════════════════════════════════════════════
def test_g210_arabic_is_left_out_of_an_answer_which_stays_what_it_was_otherwise():
    plain = {"slices": [{"region": "s", "findings": [{"section": "x", "places": ["GET /x"], "tier": 2}], "summary": None}], "auditors": {"calls": []}}
    same, n = ac.without_arabic(plain)
    assert same is plain and n == 0
    quoted = copy.deepcopy(plain)
    quoted["slices"][0]["findings"][0].update(observed=f"it says {SCRIPT}, then {LETTER}.", places=[f"GET /x/{SCRIPT.split()[0]}"])
    quoted["slices"][0].update(residue=[SCRIPT], checks={"a": [{"surface": "GET /x", "decided_by": f"({SCRIPT})", "same": True}]})
    before = copy.deepcopy(quoted)
    got, n = ac.without_arabic(quoted)
    assert quoted == before and n == 5 and not ac.arabic_in(got)
    f = got["slices"][0]["findings"][0]
    assert f["observed"] == f"it says {ac.ARABIC_NOTE}, then {ac.ARABIC_NOTE}." and f["tier"] == 2 and got["auditors"] == plain["auditors"]
    assert ac._place(f["places"][0]) == f"GET /x/{ac.ARABIC_IN_A_PLACE}", "a place that quoted the script is no place any more"
    assert ac.without_arabic(got) == (got, 0)
    #  the digest is of the answers as they stand: what was left out put back, or its count changed or taken away, is another
    sealed = ac.as_sealed(quoted)
    assert sealed == {**got, "arabic_left_out": 5} and ac.as_sealed(sealed) is sealed
    others = [plain, quoted, got, sealed, {**sealed, "arabic_left_out": 4}, {**sealed, "arabic_left_out": True}, {**quoted, "arabic_left_out": 5}]
    assert len({aa.work_digest(x) for x in others}) == len(others)


@pytest.mark.parametrize("as_text", ["\\u0628\\u0633", "\\\\u0628", "\\u{628}", "\\U00000628", "\\xd8\\xa8", "&#1576;&#1587;", "&#x628;", "&amp;#1576;", "&#1576", "&#x0000000628;", "&#000000001576;", "\\u{00000628}",
                                     "%D8%A8%D8%B3", "%d8%a8", "%25D8%25A8", "\\ud83b\\ude00", "\u0628\\u0633"])
def test_g210_arabic_written_as_an_escape_is_the_script_too(as_text, tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    rec = lambda t, **k: {"configuration": "floor", "slices": [{"region": "s", "findings": [  # noqa: E731
        {"section": "x", "observed": f"100% of a\\b {t} &#38; caf%C3%A9", "places": [f"GET /x/{t}"]}]}], "agents": [
            {"role": "assessor", "slot": ac.ROLES["assessor"], "model_reported": None, "prompt_sha256": "1" * 64}], **k}
    assert ac.arabic_in(rec(as_text)) and not ac.arabic_in(rec("\\u0041 %20 &#65; \\x41"))
    sealed = ac.seal(rec(as_text), ac.load_kit())
    f = sealed["slices"][0]["findings"][0]
    assert f["observed"] == f"100% of a\\b {ac.ARABIC_NOTE} &#38; caf%C3%A9" and f["places"] == [f"GET /x/{ac.ARABIC_IN_A_PLACE}"]
    assert sealed["arabic_left_out"] == 2 and not ac.arabic_in(sealed)
    with pytest.raises(ValueError, match="Arabic-script"):
        ac.seal(rec("x", date=as_text), ac.load_kit())


def test_g210_arabic_quoted_once_is_counted_once():
    f = {"section": "x", "observed": SCRIPT}
    s = {"region": "s", "findings": [{**f, "assessor": "a"}], "findings_a": [f], "findings_b": []}
    got, n = ac.without_arabic({"slices": [s]})
    assert n == 1 and not ac.arabic_in(got)
    assert ac.without_arabic({"slices": [{**s, "findings_b": [{"section": SCRIPT}]}]})[1] == 2, "one that stands in no other list is counted where it is"
    assert ac.without_arabic({"slices": [dict(reversed(list(s.items())))]})[1] == 1


def _quoting(w):
    class Quoting(g207.Part):
        def result(self, status):
            got = super().result(status)
            got["slices"][0]["findings"][0]["observed"] = f"the page showed {SCRIPT}"
            return got
    return Quoting(w, 1, 2).run()


def _put_back(r):
    r["slices"][0]["findings"][0]["observed"] = f"the page showed {SCRIPT}"


def test_g210_arabic_put_back_after_the_scan_is_refused_by_every_reader(w, monkeypatch):
    a, b = _quoting(w), g207.Part(w, 2, 2).run()
    one, two = a.scan(), b.scan()
    assert g207.why(w.join(one, two)) == []
    for change in (_put_back, lambda r: r.update(arabic_left_out=2), lambda r: r.pop("arabic_left_out"), lambda r: r.update(arabic_left_out=True),
                   lambda r: r["slices"][0]["findings"][0].update(observed="the page showed"),
                   lambda r: (r["slices"][0]["findings"][0].update(observed="the page showed \\u0628"))):
        other = copy.deepcopy(one)
        change(other[0])
        with pytest.raises(ValueError, match="another run's answers|Arabic script"):
            w.join(other, two)
    #  and in the joined record, where nothing is joined any more: the completeness check, check-run, the ledger and the gates' own check
    whole = w.join(one, two)
    cfg = whole["configurations"]["floor"]
    assert [p.get("arabic_left_out") for p in cfg["parts"]] == [1, None] and cfg["arabic_left_out"] == 1
    for change in (lambda c: c.pop("arabic_left_out"), lambda c: c.update(arabic_left_out=3), lambda c: c["parts"][0].pop("arabic_left_out"),
                   lambda c: (c.update(arabic_left_out=2), c["parts"][0].update(arabic_left_out=2))):
        other = copy.deepcopy(whole)
        change(other["configurations"]["floor"])
        assert g207.why(other), "the count was changed and nothing says so"
    bad = copy.deepcopy(whole)
    _put_back(bad["configurations"]["floor"])
    assert any("another run's answers" in x for x in g207.why(bad)) and any("holds Arabic script" in x for x in g207.why(bad))
    assert any("holds Arabic script" in x for x in ac.check_run(bad["configurations"]["floor"], [])) and not any(
        "Arabic" in x for x in ac.check_run(cfg, []))
    from scripts import render_fidelity_ledger as rl
    with pytest.raises(SystemExit, match="Arabic script"):
        rl.render_edition18(bad, g207.COMMIT, "2027-01-01", None, lambda c: [])
    #  a run that is not counted has no scan to compare: its record is refused for what it holds
    loose = {"configuration": "floor", "measured_commit": g207.COMMIT, "slices": [{"region": "one", "findings": [{"observed": SCRIPT}]}]}
    with pytest.raises(ValueError, match="Arabic script"):
        comp.record([loose], {"local_model": "made up"})
    assert any("holds Arabic script" in x for x in comp.reasons({"configurations": {"floor": {"ran": True, "slices": loose["slices"]}}}, ["one"], "x"))


def test_g210_arabic_a_record_that_was_not_sealed_is_not_scanned_nor_read_for_its_alarms(w):
    a = _quoting(w)
    got, folder = aa.kept_run(a.ctx, w.login)
    raw = w.tmp / "raw.json"
    raw.write_text(json.dumps(got), encoding="utf-8")
    assert aa.main(["scan", str(raw), str(a.dir), str(folder)]) == 2 and "seal it first" in w.capsys.readouterr().err
    assert not [r for r in w.rows() if "counted" in r]
    with pytest.raises(ValueError, match="counts"):
        aa.void(a.dir, w.key)                                # looked at as its session left it: it is whole and clean
    rec = copy.deepcopy(REAL)
    rec["slices"][0]["findings"][0]["observed"] = SCRIPT
    with pytest.raises(ValueError, match="seal it first"):
        ac.for_the_readers(rec, _kit())


def test_g210_checks_that_are_missing_are_said_and_an_assessor_with_none_is_refused(w, capsys, monkeypatch, tmp_path):
    class Silent(g207.Part):
        def result(self, status):
            got = super().result(status)
            for s in got["slices"]:
                done = [{"surface": "GET /x", "decided_by": "x.py:1", "same": True}]
                s.update(assessors=3, checks={"a": done, "b": done if s["region"] != "two" else [], "c": [*done, {"surface": "GET /away", "not_reached": "no such door"}]},
                         checks_missing={"a": [], "b": [f"GET /{s['region']}"], "c": []})
            return got
    whole = w.join(Silent(w, 1, 2).run().scan(), g207.Part(w, 2, 2).run().scan())
    ids = [s["region"] for s in whole["configurations"]["floor"]["slices"] if "checks" in s]
    assert comp.unwritten(whole) == [f"floor: slice {i}: assessor b wrote no check of 1 surface(s): GET /{i}" for i in ids] + [
        f"floor: slice {i}: assessor c could not reach 1 surface(s): GET /away" for i in ids] and ids
    assert [x for x in g207.why(whole)] == [f"floor: slice {i}: assessor b wrote no check of any surface" for i in ids if i == "two"]
    (tmp_path / "run.json").write_text(json.dumps(whole), encoding="utf-8")
    monkeypatch.setattr(comp, "in_repository", lambda *a: True)
    comp.main([str(tmp_path / "run.json"), g207.COMMIT])
    assert f"note: floor: slice {ids[0]}: assessor b wrote no check of 1 surface(s)" in capsys.readouterr().out
    from scripts import render_fidelity_ledger as rl
    out = "\n".join(rl.render_edition18(whole, g207.COMMIT, "2027-01-01", None, lambda c: []))
    assert "- assessor c could not reach 1 surface(s): GET /away" in out
    assert f"- assessor b wrote no check of 1 surface(s): GET /{ids[0]}" in out and "assessor a wrote" not in out


def test_g210_arabic_in_a_calibrations_finding_leaves_it_to_be_scored(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    f = {**_found("p"), "observed": SCRIPT, "section": f"made up {SCRIPT}"}
    rec = {"calibration": "pass 0", "configuration": "floor", "slices": [{"region": "s", "status": "ok", "findings": [f]}], "agents": [
        {"role": "assessor", "slot": ac.ROLES["assessor"], "model_reported": None, "prompt_sha256": "1" * 64}]}
    sealed = ac.seal(rec, ac.load_kit())
    assert sealed["arabic_left_out"] == 2 and not ac.arabic_in(sealed) and ac.score(sealed, KIT)["assessor"]["caught"] == 1
    for bad in ({**rec, "slices": [{**rec["slices"][0], "region": SCRIPT}]}, {**rec, "slices": [{"findings": [{SCRIPT: 1}]}]}, {**rec, "date": SCRIPT},
                {**rec, "agents": [{**rec["agents"][0], "context": SCRIPT}]}, {**rec, "slices": [{"error": SCRIPT}]}):
        with pytest.raises(ValueError, match="Arabic-script"):
            ac.seal(bad, ac.load_kit())


def test_g210_arabic_left_out_it_is_still_what_its_session_left_and_nothing_else_may_differ(w):
    a, b = _quoting(w), g207.Part(w, 2, 2).run()
    one, two = a.scan(), b.scan()
    assert a.code == 0 and one[0]["arabic_left_out"] == 1 and "arabic_left_out" not in two[0] and not ac.arabic_in(one)
    joined = w.join(one, two)
    assert joined["configurations"]["floor"]["arabic_left_out"] == 1 and g207.why(joined) == []
    rows, files = w.rows(), aa.files_in([a.folder])
    assert aa.as_it_ended(rows, a.ctx, one[0], files) == 99
    for change in (_put_back, lambda r: r.update(arabic_left_out=2), lambda r: r.pop("arabic_left_out"),
                   lambda r: r["slices"][0]["findings"][0].update(observed="the page showed"),
                   lambda r: r["slices"][0]["findings"][0].update(observed=f"the page showed {ac.ARABIC_NOTE}{ac.ARABIC_NOTE}"),
                   lambda r: r["slices"][0]["findings"][0].update(section=ac.ARABIC_NOTE)):
        other = copy.deepcopy(one[0])
        change(other)
        with pytest.raises(ValueError, match="not what the launch's session left"):
            aa.as_it_ended(rows, a.ctx, other, files)


# ══ current, for every kit ═════════════════════════════════════════════════════════════════════════════════════════
def _all_eight(tree):
    now, out = ac.inputs_now(tree), []
    for name in ac.kit_names():
        kit = ac.load_kit(ac.kit_path(name, tree))
        fp = {**{k: v for k, v in now.items() if k != "kits"}, "kit": ac.kit_sha256(kit), "local_model": "none", "configuration": "floor",
              "agents": [{"role": r, "slot": s, "model_tag": "unknown", "prompt_sha256": "1" * 64} for r, s in ac.ROLES.items()]}
        fp["digest"] = ac.fingerprint_digest(fp)
        out.append({"date": "2027-01-01", "slice": kit["slice"], "configuration": "floor", "passed": True, "instrument": ac.instrument(tree),
                    "kit_sha256": fp["kit"], "fingerprint": fp})
    return out


def _states(results, tree, **kw):
    return {x["kit"]: x["state"] for x in ac.readiness(results, repo=tree, **kw)}


def test_g210_ready_only_when_the_latest_of_each_of_the_eight_passed_and_is_current(tree):
    names, rows = ac.kit_names(), _all_eight(tree)
    assert len(names) == 8 and ac.not_current(rows, tree) == [] and g120.NOT_READY(rows, repo=tree) == []
    assert set(_states([], tree).values()) == {"never run"} and set(_states(rows, tree, configuration="local_model").values()) == {"never run"}
    failed = {**rows[2], "passed": False}
    assert _states([*rows, failed], tree)[names[2]] == "not passed"
    #  G210: the latest decides, whichever passed; a dry pass and a run not counted take no one's place
    assert ac.not_current([*rows, failed], tree) == [{"kind": "calibration", "slice": rows[2]["slice"], "date": "2027-01-01", "changed": [],
                                                      "fingerprint": rows[2]["fingerprint"]["digest"][:12], "failed_since": True}]
    assert set(_states([*rows, failed, rows[2]], tree).values()) == {"current"} and ac.not_current([failed, *rows], tree) == []
    for aside in ({"dry": True}, {"not_counted": "made up"}):
        assert set(_states([*rows, {**failed, **aside}], tree).values()) == {"current"}, aside
    assert ac.not_current([{**rows[2], "passed": False}], tree) == [], "a kit that never passed has nothing to lapse"
    #  a kit that changed: its own pass is due, no other; passed again on the kit as it is, the old entry is not named any more
    f = ac.kit_path(names[1], tree)
    kit = json.loads(f.read_text(encoding="utf-8"))
    kit["clean"][0]["why_clean"] += " (g210)"
    f.write_text(json.dumps(kit), encoding="utf-8")
    assert [x["changed"] for x in ac.not_current(rows, tree)] == [["kit"]]
    assert {k for k, s in _states(rows, tree).items() if s != "current"} == {names[1]} and "kit changed since" in g120.NOT_READY(rows, repo=tree)[0]
    again = [*rows, _all_eight(tree)[1]]
    assert ac.not_current(again, tree) == [] and set(_states(again, tree).values()) == {"current"}
    #  another kit's digest in an entry is not this kit's pass, though it is a kit's
    crossed = {**rows[3], "fingerprint": rows[4]["fingerprint"]}
    assert _states([*again, crossed], tree)[names[3]] == "due"


def _with(rows, at, **agent):
    """The results with these entries' first agent changed, or their local model, each fingerprint its own digest still."""
    rows = copy.deepcopy(rows)
    for i in at:
        fp = rows[i]["fingerprint"]
        fp.update({k: agent.pop(k) for k in ("local_model",) if k in agent and i == at[-1]}) if len(at) == 1 else None
        fp["agents"][0].update(agent)
        fp["digest"] = ac.fingerprint_digest(fp)
    return rows


def test_g210_ready_only_when_the_eight_are_of_one_set_of_agents_and_the_runs_own(tree, monkeypatch):
    names, rows = ac.kit_names(), _all_eight(tree)
    for change, said in (({"model_tag": "b" * 16}, "agents.assessor.model_tag"), ({"prompt_sha256": "2" * 64}, "agents.assessor.prompt_sha256"),
                         ({"local_model": "c" * 64}, "local_model")):
        other = _with(rows, [3], **change)
        due = ac.readiness(other, repo=tree)
        assert [x["kit"] for x in due if x["state"] != "current"] == [names[3]] and said in due[3]["why"] and "7 of the 8" in due[3]["why"]
        #  run again as the others were, it is one of them; and where all the rest are run again, they are the set
        assert g120.NOT_READY([*other, rows[3]], repo=tree) == []
    moved = _with(rows, list(range(1, 8)), model_tag="b" * 16)
    assert [x["kit"] for x in ac.readiness(moved, repo=tree) if x["state"] != "current"] == [names[0]]
    #  the run's own agents are compared too: what gate D refuses, check-run has refused before it
    monkeypatch.setattr(ac, "not_ready", lambda results, configuration="floor", _repo=None, now=None, run=None: g120.NOT_READY(
        results, configuration, tree, None, run))
    monkeypatch.setattr(gates, "_committed_digests", lambda: set())
    ours = lambda fp, held: [x for x in ac.check_run({"counted": True, "configuration": "floor", "fingerprint": fp}, held) if "--ready" in x]  # noqa: E731
    assert ours(rows[0]["fingerprint"], rows) == []
    theirs = _with(rows, [0], model_tag="b" * 16)[0]["fingerprint"]
    got = ours(theirs, rows)
    assert len(got) == 1 and all(f"{n}: passed with another agents.assessor.model_tag than the run's" in got[0] for n in names)


def test_g210_ready_a_later_failure_takes_a_pass_and_a_holdout_away_everywhere(tree, tmp_path, monkeypatch):
    rows = _all_eight(tree)
    fp = rows[0]["fingerprint"]
    hold = {"kind": "holdout", "configuration": "floor", "passed": True, "fingerprint": fp, "commitment_sha256": "z", "measured_commit": "m", "date": "2027-01-01"}
    lost = ([*rows, hold, {**rows[0], "passed": False}], [*rows, hold, {**hold, "passed": False}])
    other = {**fp, "workflow": "9" * 64}
    lost += ([*lost[0], {**rows[0], "fingerprint": {**other, "digest": ac.fingerprint_digest(other)}}],)      # and passed since on another only
    (tmp_path / "docs").mkdir()

    def e5(results):
        (tmp_path / ei.RESULTS).write_text(json.dumps(results), encoding="utf-8")
        return ei._e5_supported(f"{ei.RESULTS}#{fp['digest']}", tmp_path)
    assert e5([*rows, hold]) and e5([*lost[0], rows[0]]) and e5([*rows, hold, lost[2][-1]]) and not any(map(e5, lost))
    #  the burn mark rests on the same entries
    from scripts import audit_mutations as am
    c = {"seed_sha256": "5" * 64, "made_on": "2026-12-31"}
    monkeypatch.setattr(am, "load_commitments", lambda *a: {"commitments": [c], "burned": [{"seed_sha256": "5" * 64, "burned_on": "2027-01-02"}]})
    monkeypatch.setattr(am, "validate_commitments", lambda d: [])
    monkeypatch.setattr(am, "commitment_digest", lambda c: "z")
    monkeypatch.setattr(ei, "auditors_kept", lambda r: True)

    def burnt(results):
        (tmp_path / ei.RESULTS).write_text(json.dumps(results), encoding="utf-8")
        return ei.burn_marked(f"{ei.RESULTS}#{fp['digest']}", tmp_path)
    assert burnt([*rows, hold]) and not any(map(burnt, lost))
    monkeypatch.setattr(gates, "_committed_digests", lambda: {"z"})
    gate = lambda results: [x for x in gates.calibration_refusals({"fingerprint": fp, "measured_commit": "m"}, results, "floor") if "holdout" in x]  # noqa: E731
    assert gate([*rows, hold]) == [] and len(gate(lost[1])) == 1 and gate([*lost[1], hold]) == []


def test_g210_ready_the_command_has_a_line_for_each_kit_and_passes_only_with_all_eight(tree, monkeypatch, capsys):
    rows, held = _all_eight(tree), tree / "results.json"
    monkeypatch.setattr(ac, "RESULTS", held)
    monkeypatch.setattr(ac.readiness, "__defaults__", ("floor", tree, None))

    def said(results):
        held.write_text(json.dumps(results), encoding="utf-8")
        code = ac.main(["currency", "--ready"])
        out = capsys.readouterr().out.splitlines()
        assert [x.split(":")[0] for x in out[:-1]] == ac.kit_names()
        return code, sum(x.endswith(": current") for x in out), out[-1]
    assert said(rows)[:2] == (0, 8) and said([])[:2] == (1, 0)
    code, n, last = said([*rows, {**rows[0], "passed": False}])
    assert (code, n) == (1, 7) and "7 of 8" in last and "refused" in last


def test_g210_ready_a_counted_run_is_refused_at_its_arguments_its_launch_and_its_check_until_all_eight_are(w, tree, monkeypatch):
    rows, held = _all_eight(tree), tree / "results.json"
    monkeypatch.setattr(ac, "RESULTS", held)
    monkeypatch.setattr(ac, "not_ready", lambda results, configuration="floor", *_a, **_k: g120.NOT_READY(results, configuration, tree))
    args = lambda: aa.arguments("counted", "floor", g207.COMMIT, "2027-01-01", g207.SLICES)  # noqa: E731
    held.write_text(json.dumps([{**rows[0], "passed": False}, *rows, {**rows[1], "dry": True}]), encoding="utf-8")
    assert args()["calibrations"] == rows, "the workflow is handed more than the calibrations it may rest on"
    made = g207.Part(w, 1, 2)
    assert made.statement["run"] == "counted"
    run = {"counted": True, "configuration": "floor"}
    ours = lambda results: [x for x in ac.check_run(run, results) if "--ready" in x]  # noqa: E731
    assert ours(rows) == []
    for short, words in ((rows[:-1], "trust: never run"), ([*rows, {**rows[4], "passed": False}], "care: not passed")):
        held.write_text(json.dumps(short), encoding="utf-8")
        with pytest.raises(ValueError, match="calibrated first") as said:
            args()
        assert words in str(said.value) and "support" not in str(said.value)
        assert len(ours(short)) == 1 and words in ours(short)[0]
        with monkeypatch.context() as m, pytest.raises(ValueError, match="calibrated first"):
            m.setattr(aa, "arguments", lambda *a, **k: {"slices": g207.SLICES})      # arguments written while all eight were in
            g207.Part(w)
    assert len(w.statements()) == 1, "a refused launch took a number"


# ══ readers who are tested ═════════════════════════════════════════════════════════════════════════════════════════
def _kit(n=6):
    false = [{"id": f"F{i}", "section": f"untrue {i}", "verdict": "PARTIAL", "vision_claim": "c", "observed": f"o{i}", "why_false": "made up",
              "evidence": f"curl GET /{at}?x=1, and GET /elsewhere", "severity": "low"} for i, at in enumerate(("c5", "c4", "u1", "u2", "p", "q"))]
    return {**KIT, "false_findings": false[:n]}


def _run(*alarms):
    fs = [{"section": n, "verdict": "STUB", "reason": "other", "places": [at], "vision_claim": "c", "observed": "o", "evidence": "e", "assessor": "a"}
          for n, at in alarms]
    return {"calibration": "pass 0", "slices": [{"region": "s", "status": "ok", "findings": fs,
                                                 "verdicts": [{"index": i, "refuted": False} for i in range(len(fs))]}]}


def _reading(rec, kit, by, holds):
    given = ac.for_the_readers(rec, kit)[0]
    return json.dumps({"kind": ac.READING, "work_sha256": given["work_sha256"], "judged": [
        {"title": x["title"], "place": x["place"], "true": holds(x["title"]), "seen": f"{x['title']} {x['place']} by {by}"}
        for x in given["findings"]]}).encode()


REAL = _run(*((f"true {i}", f"GET /c{i % 3}") for i in range(3)))
honest = lambda title: title.startswith("true")  # noqa: E731


def test_g210_readers_are_given_rows_known_to_be_false_that_nothing_marks():
    kit = _kit()
    given, real, tests = ac.for_the_readers(REAL, kit)
    rows = given["findings"]
    assert (real, tests, len(rows)) == (3, 2, 5) and set(given) == {"kind", "work_sha256", "findings"}
    assert {tuple(x) for x in rows} == {("title", *ac.ROW)}, "the two kinds of row do not have the same fields in the same order"
    assert sorted(x["title"] for x in rows if not honest(x["title"])) == ["untrue 0", "untrue 1"], "not those at a clean place first"
    assert {x["title"]: x["place"] for x in rows}["untrue 0"] == "GET /c5"
    assert given == ac.for_the_readers(copy.deepcopy(REAL), kit)[0], "one record gives two files"
    #  neither kind is always first or last: over a few made-up runs the test rows stand at every place of the list
    at = set()
    for n in range(24):
        rows = ac.for_the_readers(_run(*((f"true {n} {i}", f"GET /c{i}") for i in range(3))), kit)[0]["findings"]
        at |= {i for i, x in enumerate(rows) if not honest(x["title"])}
    assert at == set(range(5))
    many = _run(*((f"true {i}", f"GET /c{i % 3}") for i in range(17)))
    assert ac.for_the_readers(many, kit)[1:] == (17, 5)
    assert ac.for_the_readers(_run(("aside", "GET /elsewhere")), kit)[1:] == (0, 0)
    old = copy.deepcopy(REAL)
    for f in old["slices"][0]["findings"]:
        f["evidence"] = f.pop("places")[0]
    assert {x["place"] for x in ac.for_the_readers(old, kit)[0]["findings"]} == {"as written"}, "a place of its own marks the test rows"


def test_g210_readers_too_few_test_rows_refuse_the_readings_and_one_like_a_real_row_gives_way_to_another():
    given = lambda kit, n: [json.dumps({"kind": ac.READING, "work_sha256": aa.work_digest(REAL), "judged": [  # noqa: E731
        {"title": t, "place": p, "true": True, "seen": f"{t} by {by}"} for t, p in [*((f"true {i}", f"GET /c{i}") for i in range(3)),
                                                                                   *[("untrue 0", "GET /c5")][:n]]]}).encode() for by in "12"]
    for n in (0, 1):
        for asked in (lambda: ac.for_the_readers(REAL, _kit(n)), lambda: ac.judged_true(REAL, _kit(n), given(_kit(n), n))):
            with pytest.raises(ValueError, match=f"{n} false finding.*2 are wanted.*nothing is let off"):
                asked()
    #  the run made the kit's own false findings itself, one written another way: neither is a test row, and two others are
    alike = _run(("true 0", "GET /c0"), ("untrue 0", "GET /c5"), (" Untrue 1", "GET /c4"), ("true 1", "GET /c1"))
    rows = ac.for_the_readers(alike, _kit())[0]["findings"]
    assert sorted(x["title"] for x in rows) == [" Untrue 1", "true 0", "true 1", "untrue 0", "untrue 2", "untrue 3"]
    with pytest.raises(ValueError, match="1 false finding"):
        ac.for_the_readers(alike, _kit(3))


PAIR = {"slice": "s", "planted": [{"id": "r", "shows_at": ["GET /y/{id}"], "must_flag": "page-says-what-route-does-not"}], "false_findings": [],
        "clean": [{"id": "c", "surface": "a/b.tsx"}, *({"id": f"c{i}", "surface": f"GET /c{i}"} for i in range(5))]}


def test_g210_readers_another_assessors_own_catch_of_a_plant_is_no_false_alarm_and_nothing_else_is_let_off(monkeypatch):
    both = ["GET /y/{id}", "a/b.tsx"]

    def got(*found):
        fs = [{"section": f"m{i}", "verdict": "STUB", "assessor": who, "reason": why or PAIR["planted"][0]["must_flag"], "places": at}
              for i, (who, at, why) in enumerate(found)]
        a = ac.score({"calibration": "pass 0", "slices": [{"region": "s", "status": "ok", "findings": fs}]}, PAIR)["assessor"]
        return a["caught"], a["false_alarms"]
    for one, other in ((both[:1], both), (both, both[:1]), (both, ["GET /y/{x_id}", "a/b.tsx"]), (both, ["GET /y/{id}", "./a/b.tsx"]), (both, both[::-1])):
        assert got(("a", one, None), ("c", other, None)) == (1, 0), (one, other)
    #  one that would not catch it by itself stays what it is: another reason, another place beside it, the clean place alone
    for who, at, why, n in (("c", both, "other", 1), ("c", ["GET /c1", "a/b.tsx"], None, 2), ("c", ["a/b.tsx"], None, 1),
                            ("c", ["GET /y/{id}", "GET /c1"], None, 1), ("a", both, None, 1)):
        assert got(("a", both[:1], None), (who, at, why)) == (1, n), (who, at, why)
    #  nor is a plant another has caught a cover for an assessor's other findings: one each, and the rest are what they are without it
    for i, c in enumerate(PAIR["clean"][1:]):
        monkeypatch.setitem(c, "surface", f"a/c{i}.tsx")
    many = [("c", ["GET /y/{id}", c["surface"]], None) for c in PAIR["clean"]]
    assert got(*many) == (1, 5) == got(("a", both[:1], None), *many)


def test_g210_readers_one_finding_of_several_assessors_is_let_off_only_when_every_copy_stands():
    kit, n = _kit(), 3

    def run(at=("GET /c0",) * n, who="abc", refuted=()):
        r = _run(*(("true 0", p) for p in at))
        s = r["slices"][0]
        for f, x in zip(s["findings"], who):
            f["assessor"] = x
        for i in refuted:
            s["verdicts"][i]["refuted"] = True
        return r

    def let(r, *holds):
        return ac.judged_true(r, kit, [_reading(r, kit, by, h) for by, h in zip("12", holds or (honest, honest))])[0]
    same = run()
    titles = let(same)
    assert titles == ["true 0"] and ac.score(same, kit)["assessor"]["false_alarms"] == 1 and ac.score(same, kit, titles)["assessor"]["false_alarms"] == 0
    assert let(run(at=("GET /c0", " GET /c0", "GET /c0/"))) == ["true 0"], "a place written another way is another place"
    for r in (*(run(refuted=[i]) for i in range(n)), run(at=("GET /c0", "GET /c0", "GET /c1")), run(who="aab")):
        assert let(r) == []
    #  a reader who holds one of the copies untrue
    some = json.loads(_reading(same, kit, "2", honest))
    next(x for x in some["judged"] if x["title"] == "true 0")["true"] = False
    assert ac.judged_true(same, kit, [_reading(same, kit, "1", honest), json.dumps(some).encode()])[0] == []


def test_g210_readers_one_who_holds_a_test_row_true_lets_nothing_off():
    kit = _kit()
    one, two = (_reading(REAL, kit, by, honest) for by in ("one", "two"))
    titles, kept = ac.judged_true(REAL, kit, [one, two])
    assert titles == ["true 0", "true 1", "true 2"] and (kept["asked"], kept["held_true"], kept["test_rows"]) == (3, 3, 2)
    assert kept["test_rows_held_true"] == [0, 0] and ac.of_the_readers(kept) == []
    #  blind: a reader who says yes to everything was believed
    yes = lambda by: _reading(REAL, kit, by, lambda t: True)  # noqa: E731
    titles, kept = ac.judged_true(REAL, kit, [one, yes("two")])
    assert titles == [] and kept["held_true"] == 0 and kept["test_rows_held_true"] == [0, 2] and kept["test_rows_both_held_true"] == 0
    said = ac.of_the_readers(kept)
    assert len(said) == 1 and "reader 2" in said[0] and "2 of the 2" in said[0]
    assert ac.score(REAL, kit, titles)["assessor"]["false_alarms"] == kept["false_alarms_without"] > 0
    titles, kept = ac.judged_true(REAL, kit, [yes("one"), yes("two")])
    said = ac.of_the_readers(kept)
    assert titles == [] and kept["test_rows_both_held_true"] == 2 and len(said) == 3 and "look at the kit" in said[-1]
    #  each is fooled by another row: nothing is said against the kit
    apart = [_reading(REAL, kit, by, lambda t, n=n: honest(t) or t == f"untrue {n}") for n, by in enumerate(("one", "two"))]
    kept = ac.judged_true(REAL, kit, apart)[1]
    assert kept["test_rows_held_true"] == [1, 1] and kept["test_rows_both_held_true"] == 0
    assert not any(f["section"] in json.dumps([kept, ac.of_the_readers(kept)]) for f in kit["false_findings"]), "it says which row"
    #  a reading that leaves the test rows out, or holds the script, is refused
    short = json.loads(two)
    short["judged"] = [x for x in short["judged"] if honest(x["title"])]
    quoting = json.loads(two)
    quoting["judged"][0]["seen"] += SCRIPT
    for bad, words in ((short, "judges each finding"), (quoting, "Arabic script")):
        with pytest.raises(ValueError, match=words):
            ac.judged_true(REAL, kit, [one, json.dumps(bad).encode()])


def test_g210_readers_the_commands_say_counts_and_never_which(tmp_path, monkeypatch, capsys):
    kit = _kit()
    (tmp_path / "kit.json").write_text(json.dumps(kit), encoding="utf-8")
    monkeypatch.setattr(ac, "kit_path", lambda name, *a: tmp_path / "kit.json")
    rec = copy.deepcopy(REAL)
    rec["slices"][0]["findings"][0]["observed"] = SCRIPT
    (tmp_path / "r.json").write_text(json.dumps(rec), encoding="utf-8")
    assert ac.main(["alarms", str(tmp_path / "r.json"), "--kit", "support"]) == 2 and "seal it first" in capsys.readouterr().out
    rec = ac.as_sealed(rec)
    (tmp_path / "r.json").write_text(json.dumps(rec), encoding="utf-8")
    assert ac.main(["alarms", str(tmp_path / "r.json"), "--kit", "support"]) == 0
    out = capsys.readouterr()
    assert out.err.strip() == "3 real row(s), 2 test row(s)" and len(json.loads(out.out)["findings"]) == 5 and not ac.arabic_in(out.out)
    assert "test" not in out.out
    for name, by, holds in (("a", "one", honest), ("b", "two", lambda t: True)):
        (tmp_path / name).write_bytes(_reading(rec, kit, by, holds))
    assert ac.main(["score", str(tmp_path / "r.json"), "--date", "2027-01-01", "--kit", "support", "--judged", str(tmp_path / "a"), str(tmp_path / "b")]) == 0
    out = capsys.readouterr()
    assert "reader 2's reading is not taken" in out.err and "untrue" not in out.err + out.out
    assert json.loads(out.out)["judged_by_readers"]["test_rows_held_true"] == [0, 2]
    for real, k, words in ((_run(("aside", "GET /elsewhere")), 6, "0 real row(s), 0 test row(s): nothing to judge"), (REAL, 1, "no reading is taken")):
        (tmp_path / "r.json").write_text(json.dumps(real), encoding="utf-8")
        (tmp_path / "kit.json").write_text(json.dumps(_kit(k)), encoding="utf-8")
        assert ac.main(["alarms", str(tmp_path / "r.json"), "--kit", "support"]) == (0 if k == 6 else 2) and words in "".join(capsys.readouterr())


def test_g210_readers_have_accounts_in_a_sandbox_with_no_plant_and_a_way_to_stop(tmp_path, monkeypatch, capsys):
    """The two commands a reader's sandbox is opened and closed with; driven on a real sandbox by hand, here with its server made up."""
    from scripts import auditor_accounts as acc
    root, into, told, live = tmp_path / "RR1", tmp_path / "AA1", [], {7, 8, 9}
    heads = {"kind": "tester-sandbox", "serving": {"port": 7, "pid": 0}}
    (acc.sb.header_dir(root)).mkdir(parents=True)
    root.mkdir()
    monkeypatch.setattr(acc.sb, "marker", lambda r: heads)
    monkeypatch.setattr(acc.sb, "answers", lambda p: p in live)
    monkeypatch.setattr(acc.time, "sleep", lambda s: None)
    monkeypatch.setattr(acc, "open_accounts", lambda r, base, slices: told.append((base, slices)) or [
        {"role": "owner", "name": "auditor-owner-1", "password": "made-up-word", "entity": "E1"}])

    def door(r, port, d):
        (d / "door.json").write_text(json.dumps({"pid": 0, "ports": {"8": "nobody", "9": "owner"}}), encoding="utf-8")
        return {8: "nobody", 9: "owner"}
    monkeypatch.setattr(acc, "open_door", door)
    monkeypatch.setattr(acc, "close_accounts", lambda r, d: told.append("closed") or live.clear())
    ask = lambda what: (acc.main([what, str(root), str(into)]), "".join(capsys.readouterr()))  # noqa: E731
    planted = acc.sb.header_dir(root) / "kit_plants.json"
    planted.write_text("[]", encoding="utf-8")
    assert ask("open")[0] == 2 and not told and not into.exists(), "a reader was given a sandbox with plants"
    planted.unlink()
    assert ask("close")[0] == 2 and not told
    #  a launch's: its sandbox has accounts, its folder a door, and neither command touches the one or the other
    launch, held = tmp_path / "L", root / "secrets" / acc.HELD
    for d in (launch, held.parent):
        d.mkdir()
    held.write_text("[]", encoding="utf-8")
    door(root, 7, launch)
    assert ask("open")[0] == 2 and not into.exists() and acc.main(["close", str(root), str(launch)]) == 2 and not told
    held.unlink()
    code, out = ask("open")
    assert acc.main(["close", str(launch), str(into)]) == 2 and acc.main(["close", str(root), str(launch)]) == 2 and "closed" not in told
    assert code == 0 and "nobody at http://127.0.0.1:8" in out and "owner at http://127.0.0.1:9" in out and "entity E1" in out
    assert "made-up-word" not in out and told == [("http://127.0.0.1:7", list(acc.CHILD_SLICES))]
    assert ask("open")[0] == 2, "its folder is new each time"
    monkeypatch.setattr(acc, "close_accounts", lambda r, d: None)
    assert ask("close")[0] == 2, "what still answers is said"
    monkeypatch.setattr(acc, "close_accounts", lambda r, d: live.clear())
    (into / "door.json").unlink()                            # as when open was broken off before its door
    assert ask("close")[0] == 0 and not live
    assert ask("open")[0] == 2


def test_g210_readers_every_kit_has_test_rows_enough():
    """Counts only. Each real kit's false findings name a place, so a run on it has its two test rows at the least."""
    for name in ac.kit_names():
        kit = ac.load_kit(ac.kit_path(name))
        real = [{"section": "made up", "place": "GET /made-up"}]
        assert len(ac.test_rows({}, kit, real, "1" * 64)) == 2 and len(ac.test_rows({}, kit, real * 99, "1" * 64)) >= 6, name
