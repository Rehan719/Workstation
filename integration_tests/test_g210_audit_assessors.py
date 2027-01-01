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
from scripts import audit_gates as gates  # noqa: E402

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
    quoted["slices"][0].update(residue=[SCRIPT], checks={"a": [{"surface": "GET /x", "what_it_does": f"({SCRIPT})", "same": True}]})
    before = copy.deepcopy(quoted)
    got, n = ac.without_arabic(quoted)
    assert quoted == before and n == 5 and not ac.arabic_in(got)
    f = got["slices"][0]["findings"][0]
    assert f["observed"] == f"it says {ac.ARABIC_NOTE}, then {ac.ARABIC_NOTE}." and f["tier"] == 2 and got["auditors"] == plain["auditors"]
    assert ac._place(f["places"][0]) == f"GET /x/{ac.ARABIC_IN_A_PLACE}", "a place that quoted the script is no place any more"
    assert ac.without_arabic(got) == (got, 0) and aa.work_digest(got) == aa.work_digest(quoted)
    assert aa.work_digest(quoted) != aa.work_digest(plain)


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
    class Quoting(g207.Part):
        def result(self, status):
            got = super().result(status)
            got["slices"][0]["findings"][0]["observed"] = f"the page showed {SCRIPT}"
            return got
    a, b = Quoting(w, 1, 2).run(), g207.Part(w, 2, 2).run()
    one, two = a.scan(), b.scan()
    assert a.code == 0 and one[0]["arabic_left_out"] == 1 and "arabic_left_out" not in two[0] and not ac.arabic_in(one)
    joined = w.join(one, two)
    assert joined["configurations"]["floor"]["arabic_left_out"] == 1 and g207.why(joined) == []
    rows, files = w.rows(), aa.files_in([a.folder])
    assert aa.as_it_ended(rows, a.ctx, one[0], files) == 99
    for change in (lambda r: r.update(arabic_left_out=2), lambda r: r.pop("arabic_left_out"),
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
    monkeypatch.setattr(ac, "not_ready", lambda results, configuration="floor", *_a: g120.NOT_READY(results, configuration, tree))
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
    assert ac.for_the_readers(many, kit)[1:] == (17, 5) and ac.for_the_readers(REAL, _kit(1))[1:] == (3, 1)
    assert ac.for_the_readers(_run(("aside", "GET /elsewhere")), kit)[1:] == (0, 0)
    old = copy.deepcopy(REAL)
    for f in old["slices"][0]["findings"]:
        f["evidence"] = f.pop("places")[0]
    assert {x["place"] for x in ac.for_the_readers(old, kit)[0]["findings"]} == {"as written"}, "a place of its own marks the test rows"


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
    rec["slices"][0]["findings"][0]["observed"] = SCRIPT     # a record that was not sealed yet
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
    for real, k, words in ((_run(("aside", "GET /elsewhere")), 6, "0 real row(s), 0 test row(s): nothing to judge"), (REAL, 1, "1 test row(s): the kit has no more")):
        (tmp_path / "r.json").write_text(json.dumps(real), encoding="utf-8")
        (tmp_path / "kit.json").write_text(json.dumps(_kit(k)), encoding="utf-8")
        assert ac.main(["alarms", str(tmp_path / "r.json"), "--kit", "support"]) == 0 and words in capsys.readouterr().err


def test_g210_readers_every_kit_has_test_rows_enough():
    """Counts only. Each real kit's false findings name a place, so a run on it has its two test rows at the least."""
    for name in ac.kit_names():
        kit = ac.load_kit(ac.kit_path(name))
        real = [{"section": "made up", "place": "GET /made-up"}]
        assert len(ac.test_rows({}, kit, real, "1" * 64)) == 2 and len(ac.test_rows({}, kit, real * 99, "1" * 64)) >= 6, name
