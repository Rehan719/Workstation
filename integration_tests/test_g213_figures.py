"""G213 (W3564) - WHERE EACH FIGURE COMES FROM IS IN WRITING, AND THE EDITION SAYS WHAT ITS CALIBRATION TOOK.

  test_g213_form_     the answer's schema sends back a check that lacks a field the prompt asks, and no other check;
  test_g213_seal_     the surfaces with no word on their figures are counted, by number only;
  test_g213_history_  each kit's runs, failures and changes between them, and the edition prints them.
Everything is made up: no kit is opened but for its name and its slice, and the recorded results are only counted.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

import jsonschema

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from integration_tests.test_g212_finding_form import _answer, schema  # noqa: E402,F401
from scripts import audit_calibration as ac  # noqa: E402

WHOLE = {"surface": "GET /x", "decided_by": "x.py:1", "same": True, "figures": "none", "again": "x.py:2"}
WITHOUT = {k: {f: v for f, v in WHOLE.items() if f != k} for k in WHOLE}


def _wrong(schema, *checks):
    return [(e.json_path, e.message) for e in jsonschema.Draft7Validator(schema).iter_errors({**_answer("other", ["GET /x"]), "checks": list(checks)})]


def test_g213_form_a_check_of_a_reached_surface_has_all_four_fields_or_is_sent_back(schema):  # noqa: F811
    assert _wrong(schema, WHOLE, {**WHOLE, "same": False, "also_compared": "a limit"}, {**WHOLE, "figures": "a count: x.py:3"}) == []
    for k in ("decided_by", "same", "figures", "again"):
        (at, said), = _wrong(schema, WHOLE, WITHOUT[k])
        assert at == "$.checks[1]" and repr(k) in said
        if k != "same":                                      # a blank is a field left out
            (at, _), = _wrong(schema, {**WHOLE, k: "  "})
            assert at == f"$.checks[0].{k}"
    assert len(_wrong(schema, *WITHOUT.values())) == 5       # each of them is named in one answer


def test_g213_form_a_surface_not_reached_says_why_in_a_few_words_and_its_source_is_read_all_the_same(schema):  # noqa: F811
    gone = {"surface": "GET /x", "not_reached": "it answered 503", "figures": "a limit: x.py:4, written in the code", "again": "x.py:5"}
    assert _wrong(schema, gone, {**gone, "figures": "source not found", "again": "source not found"}, {**WHOLE, "not_reached": ""}) == []
    for k in ("figures", "again"):
        (at, said), = _wrong(schema, {f: v for f, v in gone.items() if f != k})
        assert at == "$.checks[0]" and repr(k) in said
    for few in ("x", "503", "no door", " no  door "):
        (at, _), = _wrong(schema, {**gone, "not_reached": few})
        assert at == "$.checks[0].not_reached"
    for blank in ("", "  "):                                 # no reason given is no reason: it is asked what a reached surface is
        assert [x for _, m in _wrong(schema, {**gone, "not_reached": blank}) for x in re.findall(r"'(\w+)' is a required", m)] == ["decided_by", "same"]


def test_g213_seal_counts_the_surfaces_with_no_word_on_their_figures_and_names_none():
    at = lambda s, **k: {"surface": s, "decided_by": "x.py:1", "same": True, "again": "x.py:2", **k}               # noqa: E731
    checks = {"a": [at("GET /1", figures="none"), at("GET /2"), at("GET /secret", figures=" "), {"surface": "GET /4", "not_reached": "503"}],
              "b": [at("GET /1"), at("GET  /1", figures="a count: x.py:3")]}
    said, = ac.done_in({"slices": [{"region": "s", "findings": [], "checks": checks}]})
    assert re.findall(r"(\d+) with no trace of a second look, (\d+) with no word on their figures", said) == [("1", "3"), ("0", "0")] and "secret" not in said


def _run(kit, passed, workflow, sha, day="2027-01-01", **more):
    return {"slice": ac.load_kit(ac.kit_path(kit))["slice"], "configuration": "floor", "passed": passed, "date": day,
            "instrument": {"workflow": workflow}, "kit_sha256": sha, **more}


def _rows():
    one, two, three = ac.kit_names()[:3]
    return [_run(one, False, "w1", "k1"), _run(two, True, "w1", "k1"), _run(one, False, "w2", "k1"), _run(one, False, "w3", "k2"), _run(one, False, "w3", "k2", not_counted="made up"),
            _run(one, True, "w4", "k2", dry=True), _run(one, True, "w3", "k2", kind="holdout"), _run(one, False, "w9", "k9", configuration="local_model"),
            _run(one, True, "w3", "k3", "2027-01-02"), _run(three, True, "w1", "k1"), _run(three, False, "w1", "k1")]


def test_g213_history_says_what_each_kit_took_so_a_late_pass_is_not_read_as_a_first_one():
    names = ac.kit_names()
    said = ac.history(_rows(), "floor")
    #  CHANGED ON PURPOSE (G214, W3565): the scorer's rules too, and a kit that failed after its first pass is no kit that never failed
    assert said[0] == (f"{names[0]}: 4 calibration runs, 3 not passed; changed between them: the instructions 2 times, the kit 2 times, the scorer's rules not known; "
                       "the last one, on 2027-01-02, passed; 1 more did not count")
    assert said[1] == f"{names[1]}: 1 calibration run, none not passed; the last one, on 2027-01-01, passed"
    assert said[2].endswith("the instructions not at all, the kit not at all, the scorer's rules not known; the last one, on 2027-01-01, did not pass")
    assert said[3:-1] == [f"{n}: no run that counts" for n in names[3:]]
    assert said[-1] == f"2 of {len(names)} kits passed at their first run; 1 of {len(names)} never failed a run"
    assert ac.history(_rows(), "local_model")[0].startswith(f"{names[0]}: 1 calibration run, 1 not passed;")


def test_g214_history_tells_the_scorer_like_the_others_says_ten_changes_as_ten_and_takes_what_is_not_said_for_not_known():
    kit = ac.kit_names()[0]
    scored = lambda n: {"fingerprint": {"scorer": n}}                                                            # noqa: E731
    line = ac.history([_run(kit, False, f"w{i}", "k1", **scored(f"s{i // 4}")) for i in range(11)], "floor")[0]
    assert "the instructions 10 times, the kit not at all, the scorer's rules 2 times;" in line
    old = {**_run(kit, False, "w1", "k1", **scored("s1"))}
    del old["instrument"]
    line = ac.history([_run(kit, False, "w1", "k1", **scored("s1")), old, _run(kit, True, "w1", "k1", **scored("s2"))], "floor")[0]
    assert "the instructions not at all (not known of 1 of the runs), the kit not at all, the scorer's rules once;" in line


def test_g214_history_leaves_out_what_was_run_after_the_audit_was_launched():
    kit = ac.kit_names()[0]
    at = lambda passed, when: _run(kit, passed, "w1", "k1", when[:10], auditors={"scanned_at": when})             # noqa: E731
    rows = [at(False, "2027-01-02T08:00:00Z"), at(True, "2027-01-02T10:00:00Z"), at(False, "2027-01-02T12:00:00Z"), at(False, "2027-01-03T12:00:00Z")]
    first = lambda until: (lambda x: (x[0].split(";")[0], x[-1]))(ac.history(rows, "floor", until=until))         # noqa: E731
    assert first("2027-01-02T11:00:00Z") == (f"{kit}: 2 calibration runs, 1 not passed", f"after the audit's launch, and not counted above: {kit}: 2 calibration runs, 2 not passed")
    assert first("2027-01-02") == (f"{kit}: 3 calibration runs, 2 not passed", f"after the audit's launch, and not counted above: {kit}: 1 calibration run, 1 not passed")
    assert first(None)[0] == f"{kit}: 4 calibration runs, 3 not passed" and "after the audit" not in first(None)[1] and "up to" not in first(None)[1]
    dated = [_run(kit, True, "w1", "k1", "2027-01-02"), _run(kit, True, "w1", "k1", "2027-01-03")]                 # an old entry says its day only
    assert ac.history(dated, "floor", until="2027-01-02T11:00:00Z")[0].startswith(f"{kit}: 1 calibration run,")


def test_g214_history_in_the_edition_is_counted_to_the_audits_own_launch_and_says_what_it_does_not_see():
    from scripts import render_fidelity_ledger as rl
    late = {"measured_at": "2027-01-01T09:00:00Z"}
    assert rl.launched_at({"environment": late}, "2027-01-05") == ("launch", "2027-01-01T09:00:00Z")
    assert rl.launched_at({"parts": [{"environment": late}, {"environment": {"measured_at": "2027-01-01T07:00:00Z"}}]}, "2027-01-05") == ("last launch", "2027-01-01T09:00:00Z")
    assert rl.launched_at({"parts": [{"environment": late}, {}]}, "2027-01-05") == ("day", "2027-01-05") and rl.launched_at({}, "d") == ("day", None)
    page = _edition(environment=late)
    assert f"- after the audit's launch, and not counted above: {ac.kit_names()[0]}: 1 calibration run, none not passed" in page and "3 calibration runs, 3 not passed" in page
    for need in ("Counted up to this audit's launch, 2027-01-01T09:00:00Z", "A run that gave no score left no entry", "dry runs are not counted"):
        assert need in page
    assert "Counted up to this audit's day, 2027-01-02" in _edition() and "- up to the audit's day, 2 of 8 kits passed" in _edition()


def test_g214_history_a_failure_after_the_cut_is_told_by_kit_and_the_cut_is_named_as_what_it_was():
    names = ac.kit_names()
    at = lambda kit, passed, when, **k: _run(kit, passed, "w1", "k1", when[:10], auditors={"scanned_at": when}, **k)   # noqa: E731
    rows = [*(at(n, True, "2027-01-02T08:00:00Z") for n in names), at(names[2], False, "2027-01-02T12:00:00Z"), at(names[5], True, "2027-01-02T13:00:00Z"),
            at(names[2], True, "2027-01-02T14:00:00Z"), at(names[2], False, "2027-01-02T15:00:00Z", not_counted="made up")]
    assert ac.history(rows, "floor", until="2027-01-02T10:00:00Z")[8:] == [
        "up to the audit's launch, 8 of 8 kits passed at their first run; 8 of 8 never failed a run",
        f"after the audit's launch, and not counted above: {names[2]}: 3 calibration runs, 1 not passed, 1 that did not count",
        f"after the audit's launch, and not counted above: {names[5]}: 1 calibration run, none not passed"]
    #  no launch is recorded: the cut is the edition's day, an early one hides nothing, and no launch is spoken of
    said = ac.history(rows, "floor", until="2027-01-01", cut="day")[8:]
    assert said[0].startswith("up to the audit's day, 0 of 8") and f"{names[2]}: 4 calibration runs, 1 not passed, 1 that did not count" in " ".join(said)
    assert len(said) == 9 and all("audit's day" in x and "launch" not in x for x in said)


def test_g213_history_counts_every_recorded_run_once():
    """The recorded results: how many are in the lines, and nothing else of them."""
    rows = json.loads(ac.RESULTS.read_text(encoding="utf-8"))
    for conf in ("floor", "local_model"):
        mine = [r for r in rows if r.get("kind") != "holdout" and not r.get("dry") and r.get("configuration") == conf]
        told = ac.history(rows, conf)
        assert sum(int(n) for n in re.findall(r"(?<=: )\d+(?= calibration run)|(?<=; )\d+(?= more did not count)", "\n".join(told))) == len(mine)


def _edition(**more):
    from scripts import render_fidelity_ledger as rl
    fp = {"configuration": "floor", "agents": []}
    floor = {"ran": True, "counted": True, "fingerprint": {**fp, "digest": ac.fingerprint_digest(fp)}, "slices": [{"region": "s", "status": "ok"}], **more}
    run = {"measured_commit": "a" * 40, "configurations": {"floor": floor, "local_model": {"ran": False, "why_not": "made up"}}}
    return "\n".join(rl.render_edition18(run, "a" * 40, "2027-01-02", None, lambda c: [], _rows()))


def test_g213_history_is_printed_in_the_edition_for_each_configuration_that_ran():
    page = _edition().split("\n")
    at = page.index("## What its calibration took, floor")
    for line in ac.history(_rows(), "floor", until="2027-01-02", cut="day"):
        assert f"- {line}" in page[at:]
    assert "## What its calibration took, local_model" not in page
