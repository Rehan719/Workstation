"""G120 (P18.13) - THE EVIDENCE IVVA PRODUCES, READY FOR THE AUDIT. Each ACCEPT clause has its guard here:

  (1) a counted record rooted in a worktree is refused (test_g120_c1_): by its measured environment, at the join, at the
      completeness check, in the evidence index and in IVVA's intake; a reproduction off environment C is no E4;
  (2) "done by" a round planted in a requirement is refused (test_g120_c2_): where the packet is built and again in the
      workflow (FidelityAuditFinal.test.ts drives that half);
  (3) E5 without the Owner's burn mark is refused (test_g120_c3_): the mark is the commitments file's, never a word;
  (4) an edited prompt makes the next counted run refuse (test_g120_c4_): and what rested on the calibration is stale, and
      IVVA files the check that asks for a re-calibration;
  (5) a case citing no record is red (test_g120_c5_): and is graded on the records counted now.
The honest model line (FU-3211) is reused, not rebuilt: test_g120_every_entry_carries_the_honest_model_line_.

Everything is made up in a temporary folder. No counted run, reproduction or calibration is run, no holdout is read, and
the commitments used are this file's own. Blinds: S/plan/G120.blinds.md.
"""
from __future__ import annotations

import copy
import functools
import json
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
for p in (str(ROOT), str(ROOT / "integration_tests")):
    if p not in sys.path:
        sys.path.insert(0, p)

from test_g119b_ivva_triggers import client, iv, sw  # noqa: E402,F401

from scripts import assurance_graph as ag  # noqa: E402
from scripts import audit_auditors as aa  # noqa: E402
from scripts import audit_calibration as ac  # noqa: E402
from scripts import audit_completeness as comp  # noqa: E402
from scripts import audit_environments as ae  # noqa: E402
from scripts import audit_mutations as am  # noqa: E402
from scripts import audit_packets as pk  # noqa: E402
from scripts import audit_reproduce as ar  # noqa: E402
from scripts import evidence_index as ei  # noqa: E402
from scripts import tester_sandbox as sb  # noqa: E402

COMMIT = "d" * 40
RUN_ID = "a" * 32
KEY = b"g120b made-up launcher key......"            # G120b: this file's own, on no machine


def trust(monkeypatch):
    """G120b (P18.13), CHANGED ON PURPOSE: a statement and a scan count only when the launcher signed them, so the made-up
    records are signed with a made-up key, and only that key is recorded here."""
    monkeypatch.setattr(aa, "public_keys", lambda: [aa._private(KEY).public_key().public_bytes_raw().hex()])


NOT_READY = ac.not_ready                                     # the rule itself, for the tests that hold it


def every_kit_passed(monkeypatch):
    """CHANGED ON PURPOSE (G210, W3561): a counted run is refused unless all eight kits passed and are current. A test of another rule
    records one calibration at the most, so there the eight are said to be in; test_g210_audit_assessors.py holds the rule itself."""
    monkeypatch.setattr(ac, "not_ready", lambda *a, **k: [])


@pytest.fixture(autouse=True)
def _trusted(monkeypatch):
    trust(monkeypatch)
    every_kit_passed(monkeypatch)


# ── a made-up audit's records ──────────────────────────────────────────────────────────────────────────────────────
@functools.lru_cache(maxsize=None)
def _inputs():
    return ac.fingerprint_inputs(ac.load_kit(), "floor")


def fingerprint(prompt="1"):
    """A fingerprint on this tree's own instrument, made with a made-up prompt."""
    fp = {**_inputs(), "agents": [{"role": r, "slot": ac.ROLES[r], "model_tag": "unknown", "prompt_sha256": prompt * 64}
                                  for r in ("assessor", "refuter")]}
    fp["digest"] = ac.fingerprint_digest(fp)
    return fp


def environment(env="B", sandbox="1", commit=COMMIT, configuration="floor", **over):
    doc = ae.load()
    return signed({"id": env, **doc["environments"][env]["requires"], "commit": commit, "configuration": configuration,
                   "code": "c" * 64, "sandbox_id": sandbox * 16, "launch_id": "3" * 32, **over})


def signed(st):
    """A statement as the launcher signs it (G120b)."""
    return aa.seal({"kind": aa.STATEMENT, **ae.load()["auditors"], **st}, KEY)


def scan_of(run, record, statement=None, commit=COMMIT, launch="3", **over):
    """A clean scan of a record's auditors, as scripts/audit_auditors.py scan signs it (G120b)."""
    st = statement if isinstance(statement, dict) else {}
    return aa.seal({"kind": aa.SCAN, "run": run, "launch_id": launch * 32, "run_id": record.get("run_id"), "commit": commit,
                    "sandbox_id": st.get("sandbox_id", "1" * 16), "statement_sha256": aa.digest(st),
                    "work_sha256": aa.work_digest(record), "auditors": 1, "transcripts": [
                        {"call": "4" * 32, "sha256": "5" * 64, "calls": 3}], "found": {}, "not_read": {}, "clean": True,
                    "used_the_app": {"auditors": 1, "assessors_who_never_called": 0, "answered_calls": 3, "answered_at_the_door": 3}, **over}, KEY)


def counted_run(env=None, **over):
    cfg = {"ran": True, "counted": True, "run_id": RUN_ID, "fingerprint": fingerprint(),
           "environment": environment() if env is None else env,
           "slices": [{"region": "governance", "status": "ok"}], **over}
    cfg.setdefault("auditors", scan_of("counted", cfg, cfg["environment"]))
    return {"measured_commit": COMMIT, "configurations": {"floor": cfg}}


def calibrated(entry, launch="6", **over):
    """A calibration's or holdout's entry with the clean scan of its own auditors (G120b)."""
    entry = {"measured_commit": COMMIT, "run_id": launch * 32, **entry}
    return {**entry, "auditors": scan_of("calibration", entry, launch=launch, **over)}


def reproduction(**over):
    rec = _reproduction(**over)
    return rec if "auditors" in rec else {**rec, "auditors": scan_of("reproduction", rec, rec["environment"],
                                                                         rec["measured_commit"])}


def _reproduction(**over):
    return {"kind": "reproduction", "measured_commit": COMMIT, "run_ids": [RUN_ID], "run_sandboxes": ["1" * 16],
            "environment": environment("C", "2"),
            "reproducer": {"slot": ar.REPRODUCER_SLOT, "context": "a fresh sandbox"},
            "results": [{"finding": "governance-1", "reproduced": True, "class": "E4", "evidence": "made up"}], **over}


def commitment(byte):
    return am.commitment(bytes([byte]) * 32, 1, {op["id"]: 40 for op in am.OPERATORS}, "2026-12-26", ROOT)


def write(root, rel, doc):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc), encoding="utf-8")
    return rel


def audit_records(root):
    """A made-up audit's records under root: one of each class that counts, and the refused ones beside them. The
    commitments are made here (a fixed made-up seed each), and one of them is burned."""
    burnt, unburnt = commitment(1), commitment(2)
    write(root, "docs/fidelity_runs/final_g45_made_up.json", counted_run())
    write(root, "docs/fidelity_runs/final_in_a_worktree.json",
          counted_run(env={"id": "A", "root_kind": ae.WORKTREE, "configuration": "floor"}))
    write(root, "docs/assurance/reproductions/g45_made_up.json", reproduction())
    rows = []
    for c, prompt in ((burnt, "1"), (unburnt, "2")):
        fp = fingerprint(prompt)
        rows += [calibrated({"kind": "calibration", "passed": True, "date": "2026-12-26", "fingerprint": fp}),
                 #  "burned" typed in the results file is no burn mark: the second one is refused all the same
                 calibrated({"kind": "holdout", "passed": True, "date": "2026-12-26", "fingerprint": fp, "burned": True,
                             "commitment_sha256": am.commitment_digest(c)}, "7")]
    write(root, "docs/AUDIT_CALIBRATION_RESULTS.json", rows)
    write(root, "docs/AUDIT_HOLDOUT_COMMITMENTS.json",
          {"about": "made up", "commitments": [burnt, unburnt],
           "burned": [{"seed_sha256": burnt["seed_sha256"], "burned_on": "2026-12-26"}]})


# ══ clause 1 ═══════════════════════════════════════════════════════════════════════════════════════════════════════
def _sandbox(root, **over):
    (root / "code" / "docs").mkdir(parents=True)
    (root / "code" / "app.py").write_text("made up\n", encoding="utf-8")
    (root / "box").mkdir()
    sb.write_marker(root, {"kind": sb.KIND, "synthetic": True, "pass": 0, "configuration": "floor", "recipe": sb.RECIPE,
                           "made_from_commit": COMMIT, "made_at": "2026-12-26T00:00:00Z", "seed_digest": root.name,
                           "code": sb.manifest_digest(root / "code"), "code_clean": sb.manifest_digest(root / "code"),
                           "plants": None, "answer_files_excluded": [], **over})
    return {"kind": ac.LAUNCH_KIND, "sandbox": str(root), "isolated": True, "reasons": []}


def test_g120_c1_the_environment_is_measured_from_the_folder(tmp_path):
    root = tmp_path / "R"
    launch = _sandbox(root)
    good = ae.measure(root, "floor", launch)
    assert good["id"] == "B" and ae.measured_problems(good, COMMIT, "floor") == [], good
    assert str(tmp_path) not in json.dumps(good), "a tracked record would name a path"
    #  a working tree is A whatever it holds: this repository, and a worktree (.git is a file there)
    assert ae.measure(ROOT, "floor", launch)["id"] == "A"
    for bad, why in ((dict(launch, isolated=False), "launch"), (None, "launch"),
                     (dict(launch, sandbox=str(tmp_path / "other")), "launch")):
        assert any(why in p for p in ae.problems(ae.measure(root, "floor", bad), COMMIT, "floor")), bad
    (root / "code" / "docs" / "AUDIT_HOLDOUT_COMMITMENTS.json").write_text("{}", encoding="utf-8")
    assert any("answer_files" in p for p in ae.problems(ae.measure(root, "floor", launch), COMMIT, "floor"))
    (root / ".git").write_text("gitdir: elsewhere", encoding="utf-8")
    assert ae.measure(root, "floor", launch)["id"] == "A"
    planted = tmp_path / "P"
    verdict = _sandbox(planted, plants={"ids": ["one"], "digest": "x"})
    assert any("plants" in p for p in ae.problems(ae.measure(planted, "floor", verdict), COMMIT, "floor"))
    assert ae.measure(tmp_path, "floor", launch)["id"] is None
    #  the file that says which environment counts cannot be loosened into counting another
    doc = json.loads(ae.ENVIRONMENTS.read_text(encoding="utf-8"))
    doc["environments"]["A"]["counted"] = True
    loose = tmp_path / "loose.json"
    loose.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ValueError):
        ae.load(loose)


def test_g120_c1_a_counted_record_rooted_in_a_worktree_is_refused(tmp_path):
    inst = "9" * 64
    raw = {"configuration": "floor", "measured_commit": COMMIT, "counted": True, "instrument_digest": inst,
           "slices": [{"region": "s", "status": "ok", "measured_commit": COMMIT, "hit_the_cap": False,
                       "unlisted_findings": 0, "surfaces_exercised": {"routes": ["GET /x"], "files": []}}]}
    why = {"local_model": "made up"}
    known = lambda _c: True  # noqa: E731
    in_tree = ae.measure(ROOT, "floor", None)
    #  at the join
    with pytest.raises(ValueError, match="working tree"):
        comp.record([raw], why, {"floor": in_tree})
    with pytest.raises(ValueError, match="working tree"):
        comp.record([{**raw}], why, {"floor": environment(sandbox_id="1" * 16, root="/x/wt_made_up")})
    #  at the completeness check, for a record joined any other way; and one that states no environment
    env = environment()
    ok = comp.record([raw], why, {"floor": env}, {"floor": scan_of("counted", raw, env)})
    assert comp.reasons(ok, ["s"], COMMIT, known=known) == []
    for env, said in ((in_tree, "rooted in a working tree"), (None, "does not state the environment"),
                      ("B", "does not state the environment"), (environment("C"), "not on environment B"),
                      (environment(plants=1), "requires plants 0"), (environment(launch="not checked"), "launch"),
                      (environment(commit="e" * 40), "not from the measured commit"),
                      (environment(configuration="local_model"), "local_model configuration")):
        bad = copy.deepcopy(ok)
        bad["configurations"]["floor"]["environment"] = env
        got = comp.reasons(bad, ["s"], COMMIT, known=known)
        assert any("a counted record is refused" in r and said in r for r in got), (env, got)
    #  a run nobody marked counted is judged as before
    plain = comp.record([{**raw, "counted": False}], why)
    assert comp.reasons(plain, ["s"], COMMIT, known=known) == []
    #  in the evidence index, added by any hand
    for env, taken in ((environment(), True), (in_tree, False), (None, False)):
        rel = write(tmp_path, "docs/fidelity_runs/r.json", counted_run(env=env if env else {}))
        doc = ei.empty()
        if taken:
            assert ei.add(doc, "fidelity_run_record", rel, "E3", "made up", "G120", root=tmp_path)["class"] == "E3"
            continue
        with pytest.raises(ei.Refused, match="environment B"):
            ei.add(doc, "fidelity_run_record", rel, "E3", "made up", "G120", root=tmp_path)
        assert doc["entries"] == []
    rel = write(tmp_path, "docs/fidelity_runs/r.json", counted_run(counted=False))
    assert "not marked counted" in ei.class_problem("fidelity_run_record", "E3", rel, tmp_path)


def test_g120_c1_a_reproduction_is_e4_only_from_the_reproducers_own_sandbox(tmp_path):
    ptr = "docs/assurance/reproductions/r.json#governance-1"
    write(tmp_path, "docs/fidelity_runs/r.json", counted_run())
    for over, said in (({}, None), ({"environment": ae.measure(ROOT, "floor", None)}, "working tree"),
                       ({"environment": None}, "does not state"), ({"environment": environment("B", "2")}, "'B'"),
                       ({"environment": environment("C", "1")}, "the run's own sandbox"),
                       ({"run_sandboxes": []}, "the run names none")):
        write(tmp_path, "docs/assurance/reproductions/r.json", reproduction(**over))
        got = ei.class_problem("reproduction", "E4", ptr, tmp_path)
        assert (got is None) if said is None else (got and said in got), (over, got)


def test_g120_c1_the_coverage_matrix_counts_only_a_run_on_b(tmp_path):
    write(tmp_path, "docs/fidelity_runs/r.json", counted_run())
    assert ag._fidelity_runs(tmp_path) == {"floor": {"governance"}, "local_model": set()}
    write(tmp_path, "docs/fidelity_runs/r.json", counted_run(env=ae.measure(ROOT, "floor", None)))
    assert ag._fidelity_runs(tmp_path) == {"floor": set(), "local_model": set()}


def test_g120r1_a_sandbox_whose_code_was_changed_after_it_was_made_is_not_environment_b(tmp_path):
    """Review 1: the copy is digested again, so an edit with its file time put back, or a plant the header does not say,
    is seen."""
    import os
    root = tmp_path / "R"
    launch = _sandbox(root)
    assert ae.measure(root, "floor", launch)["code_as_made"] is True
    (root / "code" / "__pycache__").mkdir()
    (root / "code" / "__pycache__" / "app.pyc").write_bytes(b"x")
    link, st = tmp_path / "link", (root / "code" / "app.py").stat()
    link.symlink_to(root, target_is_directory=True)
    assert ae.measured_problems(ae.measure(link, "floor", launch), COMMIT, "floor") == []
    (root / "code" / "app.py").write_text("changed\n", encoding="utf-8")
    os.utime(root / "code" / "app.py", ns=(st.st_atime_ns, st.st_mtime_ns))
    assert any("code_as_made" in p for p in ae.problems(ae.measure(root, "floor", launch), COMMIT, "floor"))
    hidden = tmp_path / "H"
    assert ae.measure(hidden, "floor", _sandbox(hidden, code_clean="0" * 64))["code_as_made"] is False


@pytest.mark.parametrize("place", ["symlink", "relative", "renamed", "case"])
def test_g120r1_a_working_tree_is_a_however_it_is_reached(tmp_path, monkeypatch, place):
    root = tmp_path / ("WT_Made_Up" if place == "case" else "plain")
    launch = _sandbox(root)
    (root / ".git").write_text("gitdir: elsewhere", encoding="utf-8")
    at = root
    if place == "symlink":
        at = tmp_path / "s"
        at.symlink_to(root, target_is_directory=True)
    elif place == "relative":
        monkeypatch.chdir(tmp_path)
        at = pathlib.Path("plain")
    elif place == "renamed":
        at = root.rename(tmp_path / "other")
        launch["sandbox"] = str(at)
    assert ae.measure(at, "floor", launch)["id"] == "A"


def test_g120r1_e3_and_e4_only_from_a_run_that_happened(tmp_path):
    """Review 1: a run record not joined (so naming no environment), of no slice that ran, or kept elsewhere; an empty
    calibration file; a reproduction of a run nobody recorded, or in that run's own sandbox whatever it says."""
    e3 = lambda kind, ptr: ei.class_problem(kind, "E3", ptr, tmp_path)  # noqa: E731
    runs = "docs/fidelity_runs/r.json"
    assert e3("fidelity_run_record", write(tmp_path, runs, counted_run())) is None
    for doc in ({"configuration": "floor", "counted": True, "measured_commit": COMMIT, "slices": [
            {"region": "governance", "status": "ok"}]}, counted_run(slices=[]), {}, [],
            counted_run(slices=[{"region": "governance", "status": "failed"}])):
        assert "a run that happened" in str(e3("fidelity_run_record", write(tmp_path, runs, doc))), doc
    assert e3("fidelity_run_record", write(tmp_path, "docs/copy.json", counted_run()))
    results = "docs/AUDIT_CALIBRATION_RESULTS.json"
    assert e3("calibration_result", write(tmp_path, results, []) + "#" + "f" * 64)
    ptr = write(tmp_path, "docs/assurance/reproductions/x.json", reproduction()) + "#governance-1"
    e4 = lambda: ei.class_problem("reproduction", "E4", ptr, tmp_path)  # noqa: E731
    assert "names no counted run" in e4()                        # the only run record there is a failed one
    write(tmp_path, runs, counted_run())
    assert e4() is None and e3("reproduction", ptr) is None and e3("reproduction", ptr + "x")
    for over, said in (({"run_ids": ["f" * 32]}, "names no counted run"), ({"run_ids": []}, "names no counted run"),
                       ({"measured_commit": "e" * 40, "environment": environment("C", "2", commit="e" * 40)},
                        "names no counted run"),
                       ({"run_sandboxes": ["3" * 16], "environment": environment("C", "1")}, "the run's own sandbox")):
        write(tmp_path, "docs/assurance/reproductions/x.json", reproduction(**over))
        assert said in str(e4()), (over, e4())
        assert e3("reproduction", ptr), "refused at E4 and taken at E3"


# ══ clause 2 ═══════════════════════════════════════════════════════════════════════════════════════════════════════
def test_g120_c2_done_by_a_round_planted_in_a_requirement_is_refused():
    row = {"id": "s", "holds": "a slice", "routes": ["GET /x"], "pages": []}
    clean = {"id": "P1.1", "statement": "An answer names what served it.", "accept": "the floor's answer says so."}
    assert pk.prepare([row], {"s": [clean]})[0]["requirements"] == [clean]
    for planted in ("done by W449", "Done By the merged round G12", "it is (done\u00a0by W449) already", "done_by: W449",
                    "closed_by W3484", "\u2705", "delivered in W583", "held by test_w449_the_answer",
                    "marked done", "as case AC07 argues", "COMPLETION RECORD", "\uff44one by \uff37449"):
        for k in ("statement", "accept"):
            with pytest.raises(pk.Refused, match="requirement P1.1"):
                pk.prepare([row], {"s": [{**clean, k: f"{clean[k]} {planted}"}]})
        with pytest.raises(pk.Refused, match="what it holds"):
            pk.prepare([{**row, "holds": f"a slice {planted}"}], {})
    for k in ("done", "done_by", "closed_by", "guards", "argument"):
        with pytest.raises(pk.Refused, match="its text and its ACCEPT only"):
            pk.prepare([row], {"s": [{**clean, k: "x"}]})
        with pytest.raises(pk.Refused, match="no part of a packet"):
            pk.prepare([{**row, k: "x"}], {})
    #  a requirement's own words about doing are no claim
    assert pk.claims_in("no act is done by a machine; the work is done when a person accepts it; GET /api/v138/ceo") == []


def test_g120_c2_every_slices_packet_is_built_from_the_statement_and_accept_only():
    block = ("P1.1 \u2705 DONE W451 [1.3 \u00b7 R3.0] A TITLE. STATEMENT: It answers (W12). ACCEPT: (1) it answers; (2) it "
             "says so. COMPLETION RECORD (W451): held by test_w451_x. ROUNDS: G12.")
    assert pk.requirement("P1.1", block) == {"id": "P1.1", "statement": "It answers.",
                                             "accept": "(1) it answers; (2) it says so."}
    slices = json.loads((ROOT / "docs/AUDIT_SLICES.json").read_text(encoding="utf-8"))["slices"]
    rows = pk.prepare([{"id": s["id"], "holds": s["holds"], "routes": [], "pages": []} for s in slices])
    assert len(rows) == len(slices) and sum(len(r["requirements"]) for r in rows) >= 10
    assert pk.problems(rows) == [] and not re.search(r"\bW\d{3,}|DONE W|test_w", json.dumps(rows))
    #  the audit is handed its slices through it, and the workflow screens again by the very same list
    assert "pk.prepare(got[\"slices\"])" in (ROOT / "scripts/audit_census_partition.py").read_text(encoding="utf-8")
    wf = (ROOT / "scripts/workflows/fidelity_audit_final.js").read_text(encoding="utf-8")
    block = re.search(r"const CLAIMS = (\[\n.*?\n\])\n", wf, re.S).group(1)
    assert json.loads(block) == pk.CLAIMS, "the workflow's screen is not the builder's"
    vt = (ROOT / "apps/workstation-superapp/src/audit/FidelityAuditFinal.test.ts").read_text(encoding="utf-8")
    for need in ("G120: a completion claim in what a slice holds or requires is refused before any agent runs",
                 "G120: an edited prompt refuses the next counted run, whatever digest the caller names"):
        assert need in vt, need


def test_g120r1_a_claim_in_other_words_is_refused_and_never_tidied_into_one():
    """Review 1: taking the round id out of "built (G44)" left the assessor "built"; a zero-width character hid one."""
    row = {"id": "s", "holds": "a slice", "routes": ["GET /x"], "pages": []}
    for said in ("built (G44, G45)", "landed W583", "DONE W451", "W449 shipped it", "complete as of G44", "done-by W449",
                 "done b\u200by W449", "al\u200bready built", "closed by PR 501", "closed on 2026-12-24", "already built", "FU-3088 is closed",
                 "PROGRESS (W12): the route answers", "ACCEPT (1) met", "status: done", "guard: test-g120-c1",
                 "FidelityAuditFinal.test.ts holds it"):
        #  as the packet is really built: from the plan's block, and from what the slice holds
        built = pk.requirement("P1.1", f"P1.1 X. STATEMENT: It answers. ACCEPT: it says so ({said}).")
        if said.startswith("PROGRESS"):
            built = {"id": "P1.1", "statement": said, "accept": "x"}          # a block's PROGRESS line is never read in
        with pytest.raises(pk.Refused):
            pk.prepare([row], {"s": [built]})
        with pytest.raises(pk.Refused):
            pk.prepare([{**row, "holds": f"a slice; {said}"}], {})
    #  where a sentence came from still goes quietly, and what a slice holds is no claim
    assert pk.plain("the files (W3129, W3103; merged round G08)") == "the files"
    assert pk.claims_in("a rail held behind its gate, built from the register's rows") == []
    block = "P1.1 X. STATEMENT: It answers. ACCEPT: it answers. BUILT IN FULL, NOT YET REVIEWED (merged round G9, x; y): z."
    assert pk.requirement("P1.1", block)["accept"] == "it answers."


def test_g120_c2_no_requirement_text_is_lost_on_the_way_to_the_assessor():
    """Review 2. Blind: requirement() reading STATEMENT only (eleven of the sixteen mapped items then said nothing)."""
    head = "P1.1 \u2705 DONE W451 [chartered W2600 \u00b7 W9] A TITLE. "
    tail = " ACCEPT: as W12's census extended (W13's). BUILT IN PART: test_w451_x."
    for block, said in ((head + "CLAUSES: (1) one page; (2) built in W2216 if the Owner says yes." + tail,
                         "(1) one page; (2) built if the Owner says yes."),
                        (head + "CLAUSES, in order: (1) one page." + tail, "(1) one page."),
                        (head + "CLAUSES: (1) FIVE THINGS, AS ROWS: a, b; (2) run x [--y Z] too. [G12 note]" + tail,
                         "(1) FIVE THINGS, AS ROWS: a, b; (2) run x [--y Z] too."),
                        (head + "It fails today. BUILD: call ratify() on failure (W12)." + tail, "call ratify() on failure."),
                        (head + "What is missing is the handover." + tail, "A TITLE. What is missing is the handover.")):
        assert pk.requirement("P1.1", block) == {"id": "P1.1", "statement": said, "accept": "as census extended."}, block
    with pytest.raises(pk.Refused, match="done by a round"):      # a claim in the clauses is refused, not tidied
        pk.prepare([{"id": "s", "holds": ""}], {"s": [pk.requirement("P1.1", head + "CLAUSES: built in W2216." + tail)]})
    with pytest.raises(pk.Refused, match="states no statement"):
        pk.prepare([{"id": "s", "holds": ""}], {"s": [{"id": "P1.1", "statement": "", "accept": "x"}]})
    #  the plan's own items: every numbered clause and every ACCEPT number of each mapped item reaches the packet
    blocks = ag.plan(ROOT)[1]
    mapped = {r["id"]: r for rows in pk.requirements_by_slice(ROOT).values() for r in rows}
    assert len(mapped) >= 10
    for slot, r in mapped.items():
        before = blocks[slot].split("ACCEPT:")[0]
        if "CLAUSES" in before:
            assert set(re.findall(r"\((\d+)\) ", before.split("CLAUSES", 1)[1])) <= set(
                re.findall(r"\((\d+)\) ", r["statement"])), slot
        assert len(r["statement"]) > 60 and len(r["accept"]) > 60, slot


def test_g120r2_a_change_that_cannot_reach_a_run_leaves_the_calibration_current(tree):
    """Review 2. Blind: the packets' or the scorer's digest taken of the whole script (a comment there then refused every
    run), or of the whole plan."""
    run, results = _calibrated(tree)
    for rel, old, new in (
            ("scripts/audit_packets.py", "\nCLAIMS = [", "\n#  a comment\nCLAIMS = ["),
            ("scripts/audit_calibration.py", '"re-calibration is due: ', '"a re-calibration is due: '),
            ("scripts/audit_mutations.py", "\nRESULT_KIND = ", "\n#  a comment\nRESULT_KIND = "),
            ("docs/FABLE_DELIVERY_PROMPT.md", "      ROUNDS: G120 (two reviews).\n", "      ROUNDS: G120 (reviews landed).\n")):
        f = tree / rel
        s = f.read_bytes().decode("utf-8")
        assert s.count(old) >= 1, (rel, old)
        f.write_bytes(s.replace(old, new, 1).encode("utf-8"))
    assert ac.not_current(results, tree) == [] and ac.check_run(run, results, repo=tree) == []


# ══ the whole chain ════════════════════════════════════════════════════════════════════════════════════════════════
def test_g120_a_real_shaped_run_is_accepted_end_to_end(tree, tmp_path):
    """Review 2: the rules refuse, and they must also ACCEPT. Every record here is made by the audit's own functions
    (seal, record, measure), so a field one of them drops and the next one needs is red. Blind: seal() without the
    roles' context (no run could be reproduced), or audit_reproduce reading a configuration that did not run."""
    from test_mvp_spine import _w2801_record
    kit = ac.load_kit()

    def sealed(counted):
        rec = {**_w2801_record(ac, ac.instrument(tree), counted=counted), "measured_commit": COMMIT}
        for a in rec["agents"]:
            a.update(context=f"its own agent call ({a['role']})", prior_exposure="none")
        rec["slices"] = [{"region": "care", "status": "ok", "measured_commit": COMMIT, "hit_the_cap": False,
                          "unlisted_findings": 0, "surfaces_exercised": {"routes": ["GET /x"], "files": []},
                          "findings": [{"section": "made up", "evidence": "GET /x"}]}]
        return ac.seal(rec, kit, repo=tree)
    results = ac.append_result([], {"passed": True}, "2026-12-26", ac.instrument(tree), ac.kit_sha256(kit),
                               fingerprint=sealed(False)["fingerprint"])
    run = sealed(True)
    assert ac.check_run(run, results, repo=tree) == []
    measured = {}
    for env in ("B", "C"):
        root = tmp_path / env
        measured[env] = ae.measure(root, "floor", _sandbox(root), env)
        measured[env] = signed({**measured[env], "launch_id": "3" * 32})
    joined = comp.record([run], {"local_model": "made up"}, {"floor": measured["B"]},
                         {"floor": scan_of("counted", run, measured["B"])})
    assert comp.reasons(joined, ["care"], COMMIT, known=lambda _c: True) == []
    finding = ar.packet(joined)["findings"][0]["finding"]
    repro = ar.record(joined, {"reproducer": {"slot": ar.REPRODUCER_SLOT, "context": "a fresh sandbox"},
                               "results": [{"finding": finding, "reproduced": True, "evidence": "made up"}]}, measured["C"])
    repro["auditors"] = scan_of("reproduction", repro, measured["C"])
    assert ae.reproduction_problems(repro) == [] and repro["run_ids"] == [run["run_id"]]
    held, fp = commitment(4), run["fingerprint"]
    out = tmp_path / "records"
    for rel, doc in (("docs/fidelity_runs/r.json", joined), ("docs/assurance/reproductions/r.json", repro),
                     ("docs/AUDIT_CALIBRATION_RESULTS.json", [calibrated(results[0]), calibrated({
                         "kind": "holdout", "passed": True, "date": "2026-12-26", "fingerprint": fp, "counted": False,
                         "commitment_sha256": am.commitment_digest(held)}, "7")]),
                     ("docs/AUDIT_HOLDOUT_COMMITMENTS.json", {"commitments": [held], "burned": [
                         {"seed_sha256": held["seed_sha256"], "burned_on": "2026-12-26"}]})):
        write(out, rel, doc)
    from agentic_core.ivva import audit_intake as AI
    idx = out / "docs/assurance/EVIDENCE_INDEX.json"
    for _again in range(2):                                      # read in, and still counted when read again
        got = AI.intake(root=out, index=idx, write=True, changed_since=lambda c, r: [])
        assert got["counted_by_class"] == {"E3": 1, "E4": 1, "E5": 1} and not got["refused"] and not got["invalidated"], got
    with pytest.raises(ValueError, match="nothing to reproduce"):
        ar.record({"configurations": {"floor": {"ran": False}}}, {}, measured["C"])


# ══ clause 3 ═══════════════════════════════════════════════════════════════════════════════════════════════════════
def test_g120_c3_e5_without_the_owners_burn_mark_is_refused(tmp_path):
    from agentic_core.ivva import audit_intake as AI
    audit_records(tmp_path)
    cpath = "docs/AUDIT_HOLDOUT_COMMITMENTS.json"
    ptr = lambda p: f"docs/AUDIT_CALIBRATION_RESULTS.json#{fingerprint(p)['digest']}"  # noqa: E731
    add = lambda p: ei.add(ei.empty(), "calibration_result", ptr(p), "E5", "made up", "G120", root=tmp_path)  # noqa: E731
    assert add("1")["class"] == "E5"
    with pytest.raises(ei.Refused, match="burn mark"):            # "burned": true typed in the results is no mark
        add("2")
    got = AI.discover(tmp_path)
    assert [r["pointer"] for r in got["records"] if r["class"] == "E5"] == [ptr("1")]
    assert any("burn mark" in x for x in got["refused"])
    whole = json.loads((tmp_path / cpath).read_text(encoding="utf-8"))
    for broken in ({**whole, "burned": []}, {**whole, "commitments": whole["commitments"][1:]},
                   {**whole, "burned": [{**whole["burned"][0], "burned_on": "soon"}]}, {**whole, "extra": 1}):
        write(tmp_path, cpath, broken)
        with pytest.raises(ei.Refused, match="burn mark"):
            add("1")
    (tmp_path / cpath).unlink()
    with pytest.raises(ei.Refused, match="burn mark"):
        add("1")


def test_g120r1_e5_needs_the_audits_own_file_and_the_owners_order(tmp_path):
    """Review 1: a results file typed elsewhere naming the burned commitment, a commitment made after the calibration, a
    burn dated before the score, another commitment's burn, and a fingerprint that is not its own digest."""
    audit_records(tmp_path)
    results, commits = "docs/AUDIT_CALIBRATION_RESULTS.json", "docs/AUDIT_HOLDOUT_COMMITMENTS.json"
    rows, whole = (json.loads((tmp_path / f).read_text(encoding="utf-8")) for f in (results, commits))
    fp = fingerprint("1")["digest"]
    e5 = lambda f=results, d=fp: ei.class_problem("calibration_result", "E5", f"{f}#{d}", tmp_path)  # noqa: E731
    assert e5() is None
    assert e5(write(tmp_path, "docs/copy.json", rows))
    for kind, date in (("calibration", "2026-12-25"), ("holdout", "2026-12-25"), ("holdout", "2026-12-27"),
                       ("calibration", None)):
        write(tmp_path, results, [{**r, "date": date} if r["kind"] == kind else r for r in rows])
        assert "burn mark" in str(e5()), (kind, date)
    write(tmp_path, results, rows)
    write(tmp_path, commits, {**whole, "burned": [{**whole["burned"][0],
                                                   "seed_sha256": whole["commitments"][1]["seed_sha256"]}]})
    assert "burn mark" in str(e5())
    write(tmp_path, commits, whole)
    write(tmp_path, results, [{**r, "fingerprint": {**r["fingerprint"], "slices": "0" * 64}} for r in rows])
    assert e5()


def test_g120_c3_a_sealed_return_is_taken_back_only_as_the_index_would_take_it(tmp_path, monkeypatch):
    """ivva.ingest: the class word on a sealed return is not enough for a counted run, a reproduction or a calibration."""
    import hashlib
    from agentic_core.ivva import checks as C, requests as R, worker
    audit_records(tmp_path)
    monkeypatch.setattr(C, "ROOT", tmp_path)
    monkeypatch.setattr(worker, "returns_dir", lambda: tmp_path / "returns")
    (tmp_path / "returns").mkdir()

    def take(kind, cls, pointer=None):
        raw = json.dumps({"record_kind": kind, "class": cls, "commit": COMMIT, "pointer": pointer}).encode()
        dg = hashlib.sha256(raw).hexdigest()
        (tmp_path / "returns" / f"{dg}.json").write_bytes(raw)
        return worker.ingest(dg)
    cal = "docs/AUDIT_CALIBRATION_RESULTS.json#"
    assert take("calibration_result", "E5", cal + fingerprint("1")["digest"])["class"] == "E5"
    assert take("fidelity_run_record", "E3", "docs/fidelity_runs/final_g45_made_up.json")["class"] == "E3"
    for kind, cls, ptr, said in (
            ("calibration_result", "E5", cal + fingerprint("2")["digest"], "burn mark"),
            ("calibration_result", "E5", None, "points at something"),
            ("reproduction", "E4", None, "points at something"),
            ("reproduction", "E3", None, "points at something"),
            ("fidelity_run_record", "E3", "docs/fidelity_runs/final_in_a_worktree.json", "working tree"),
            ("fidelity_run_record", "E3", "docs/fidelity_runs/not_there.json", "a run that happened")):
        with pytest.raises(R.RequestRefused, match=said):
            take(kind, cls, ptr)


# ══ clause 4 ═══════════════════════════════════════════════════════════════════════════════════════════════════════
@pytest.fixture
def tree(tmp_path, monkeypatch):
    """A copy of the files a fingerprint reads, so a prompt can be edited without touching the repository."""
    import shutil
    from test_mvp_spine import _w2801_tree
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    t = _w2801_tree(ROOT, tmp_path / "tree", ac)
    shutil.copytree(ROOT / "docs/audit_kits", t / "docs/audit_kits")
    return t


def _edit_a_prompt(tree):
    wf = tree / "scripts/workflows/fidelity_audit_final.js"
    s = wf.read_text(encoding="utf-8")
    assert s.count("Attack EVERY finding.") == 1
    wf.write_text(s.replace("Attack EVERY finding.", "Attack every finding gently."), encoding="utf-8")


def _calibrated(tree):
    from test_mvp_spine import _w2801_record
    kit = ac.load_kit()
    run = ac.seal(_w2801_record(ac, ac.instrument(tree), counted=True), kit, repo=tree)
    cal = {"kind": "calibration", "passed": True, "date": "2026-12-26", "instrument": ac.instrument(tree),
           "kit_sha256": ac.kit_sha256(kit), "fingerprint": run["fingerprint"]}
    return run, [cal]


def test_g120_c4_an_edited_prompt_makes_the_next_counted_run_refuse(tree):
    run, results = _calibrated(tree)
    assert ac.check_run(run, results, repo=tree) == [] and ac.not_current(results, tree) == []
    _edit_a_prompt(tree)
    assert any("no passing calibration is recorded at the instrument's digest" in r
               for r in ac.check_run(run, results, repo=tree))
    from test_mvp_spine import _w2801_record
    nxt = ac.seal(_w2801_record(ac, ac.instrument(tree), counted=True), ac.load_kit(), repo=tree)
    assert any("no passing calibration is recorded on the run's fingerprint" in r and "workflow" in r
               for r in ac.check_run(nxt, results, repo=tree))
    assert [s["changed"] for s in ac.not_current(results, tree)] == [["workflow"]]
    #  a failed, dry or not counted entry was never a calibration, so nothing of it lapses
    assert ac.not_current([{**results[0], "dry": True}, {**results[0], "passed": False}], tree) == []
    assert ac.inputs_changed({**run["fingerprint"], "slices": "0" * 64}, tree) == [
        "the fingerprint itself (missing, or not its own digest)"]


@pytest.mark.parametrize("rel, name", [
    ("scripts/audit_packets.py", "packets"), ("docs/FABLE_DELIVERY_PROMPT.md", "packets"),
    ("scripts/audit_calibration.py", "scorer"), ("scripts/audit_mutations.py", "scorer"), ("docs/AUDIT_SLICES.json", "slices"),
    ("scripts/tester_sandbox.py", "sandbox_recipe"), ("docs/audit_kits/support.json", "kit")])
def test_g120r1_every_input_of_what_an_assessor_is_told_and_scored_by_makes_a_calibration_stale(tree, rel, name):
    """Review 1: the packet's builder, the requirement it hands on and the scorer were in no fingerprint."""
    run, results = _calibrated(tree)
    f = tree / rel
    held = f.read_bytes()
    if name == "packets" and rel.endswith(".md"):
        told = next(q for qs in pk.requirements_by_slice(tree).values() for q in qs)
        words = re.search(rf"(?ms)^ {re.escape(told['id'])} .*?ACCEPT:", held.decode("utf-8"))
        changed = held[:len(held.decode("utf-8")[:words.end()].encode("utf-8"))]
        f.write_bytes(changed + b" Another thing entirely;" + held[len(changed):])
    elif name == "kit":
        kit = json.loads(held)
        kit["clean"][0]["why_clean"] += " (g120r1)"
        f.write_text(json.dumps(kit), encoding="utf-8")
    elif name in ("packets", "scorer"):           # CHANGED ON PURPOSE (review 2): an edit that can change a word or a score
        old, new = {"scripts/audit_packets.py": (b"    return t.strip()\n", b"    return t.strip() + ' '\n"),
                    "scripts/audit_calibration.py": (b'"passed": bool(assessor["meets_bar"] and', b'"passed": bool(assessor["meets_bar"] or'),
                    "scripts/audit_mutations.py": (b'"passed": bool(s["meets_bar"])', b'"passed": True')}[rel]
        assert held.count(old) == 1, rel
        f.write_bytes(held.replace(old, new))
    else:
        f.write_bytes(held + b"\n")
    assert [name] == [c for s in ac.not_current(results, tree) for c in s["changed"]]
    assert rel in ac.input_files(tree)
    kit = ac.load_kit(ac.kit_path("support", tree)) if name == "kit" else None
    assert any(name in r for r in ac.check_run(run, results, repo=tree, kit=kit))


def test_g120_c4_what_rested_on_the_calibration_is_stale(tmp_path, tree, monkeypatch):
    from agentic_core.ivva import audit_intake as AI, checks as C
    root = tmp_path / "records"
    audit_records(root)
    idx = root / "docs/assurance/EVIDENCE_INDEX.json"
    still = dict(root=root, index=idx, write=True, changed_since=lambda c, r: [])
    assert AI.intake(**still)["counted_by_class"] == {"E3": 1, "E4": 1, "E5": 1}
    monkeypatch.setattr(C, "ROOT", tree)
    assert AI.intake(**still)["invalidated"] == []
    _edit_a_prompt(tree)
    got = AI.intake(**still)
    assert got["counted_by_class"] == {} and len(got["invalidated"]) == 3, got
    assert all("not current: workflow changed" in x["reason"] for x in got["invalidated"]), got
    assert ei.check(ei.load(idx), root=root, committed=[]) == []          # appended; nothing edited or removed


def test_g120_c4_a_changed_prompt_files_the_check_that_asks_for_a_re_calibration(iv, sw, tree, monkeypatch):
    from agentic_core.ivva import checks as C, worker
    agency = iv["agency"]
    _run, results = _calibrated(tree)
    write(tree, "docs/AUDIT_CALIBRATION_RESULTS.json", results)
    monkeypatch.setattr(C, "ROOT", tree)
    prompt = "scripts/workflows/fidelity_audit_final.js"
    land = lambda *files: worker.on_landing("a" * 40, "b" * 40, changed=lambda a, b: list(files),  # noqa: E731
                                            closed=lambda a, b: [])
    _edit_a_prompt(tree)
    assert land(prompt)["filed"] == [] and agency.runs() == [], "filed with auto_ivva off"
    sw.add("auto_ivva")
    assert land("README.md")["filed"] == []
    got = land(prompt)
    assert [agency.run_of(i)["check"] for i in got["filed"]] == ["calibration_currency"], got
    assert agency.run_of(got["filed"][0])["started_by"]["kind"] == "trigger"
    write(tree, "docs/AUDIT_CALIBRATION_RESULTS.json", [])
    assert worker.recalibration_due([prompt]) == []


def test_g120_c4_the_currency_command_says_so(tree, monkeypatch, capsys):
    from agentic_core.ivva import checks as C
    assert C.CHECKS["calibration_currency"]["script"] == ("scripts/audit_calibration.py", ("currency",))
    _run, results = _calibrated(tree)
    out = tree / "results.json"
    monkeypatch.setattr(ac, "RESULTS", out)
    monkeypatch.setattr(ac, "not_current", functools.partial(ac.not_current, repo=tree))
    out.write_text("[]", encoding="utf-8")
    assert ac.main(["currency"]) == 2 and "examined nothing" in capsys.readouterr().out
    out.write_text(json.dumps(results), encoding="utf-8")
    assert ac.main(["currency"]) == 0
    _edit_a_prompt(tree)
    capsys.readouterr()
    assert ac.main(["currency"]) == 1 and "re-calibration is due" in capsys.readouterr().out


# ══ clause 5 ═══════════════════════════════════════════════════════════════════════════════════════════════════════
def _cases():
    doc = json.loads((ROOT / ag.CASES).read_text(encoding="utf-8"))
    names = ag.guard_names(ROOT)
    slots = {it["slot"] for it in ag.plan(ROOT)[0]}
    holds = {h["id"]: h for h in json.loads((ROOT / "docs/HOLDS_REGISTER.json").read_text(encoding="utf-8"))["holds"]}
    return doc, lambda d: ag.case_problems(d, ROOT, names, slots, holds, set())


def test_g120_c5_a_case_citing_no_record_is_red():
    doc, problems = _cases()
    counted = ag.counted_records(ROOT)
    assert problems(doc) == []
    for c in doc["cases"]:
        mine = [e for e in c["evidence"] if e["kind"] == "record"]
        assert mine and all(counted[e["ref"]] == e["class"] for e in mine), c["id"]
        assert ag.graded(c, counted) == ag.strength(c) != "none", c["id"]
    bare = copy.deepcopy(doc)
    bare["cases"][6]["evidence"] = [e for e in bare["cases"][6]["evidence"] if e["kind"] != "record"]
    assert problems(bare) == ["AC07: cites no record of the evidence index"]
    #  a record that is not there, or whose class the case overstates
    gone = copy.deepcopy(doc)
    rec = next(e for e in gone["cases"][6]["evidence"] if e["kind"] == "record")
    real, rec["ref"] = rec["ref"], "ev-000000000000"
    assert problems(gone) == ["AC07: its evidence record ev-000000000000 does not resolve"]
    rec.update(ref=real, **{"class": "E5"})
    assert problems(gone) == [f"AC07: it says its record {real} is E5, and the evidence index says E2"]


def test_g120_c5_the_graph_re_grades_a_case_when_its_record_stops_counting():
    doc, _ = _cases()
    case = doc["cases"][6]
    ref = next(e["ref"] for e in case["evidence"] if e["kind"] == "record")
    counted = ag.counted_records(ROOT)
    assert ag.graded(case, counted) == "E2"
    assert ag.graded(case, {**counted, ref: "E1"}) == "E1", "the case's word was read, not the record's class"
    assert ag.graded(case, {k: v for k, v in counted.items() if k != ref}) == "none"
    graph = json.loads((ROOT / ag.GRAPH).read_text(encoding="utf-8"))
    assert {c["id"]: c["strength"] for c in graph["cases"]} == {c["id"]: ag.graded(c, counted) for c in doc["cases"]}


def test_g120_c5_a_guards_record_moves_with_the_guard_alone(tmp_path):
    f = tmp_path / "integration_tests/test_made_up.py"
    f.parent.mkdir()
    body = 'def test_one():\n    x = """\nleft at the margin\n"""\n    assert x\n\n\ndef test_two():\n    assert True\n'
    f.write_text(body, encoding="utf-8")
    ptr = "integration_tests/test_made_up.py#test_one"
    was = ei.digest_of(ptr, tmp_path)
    assert was and "left at the margin" in ei.guard_source(f, "test_one") and "assert x" in ei.guard_source(f, "test_one")
    f.write_text("import os\n\n\n" + body.replace("assert True", "assert os") + "\n\ndef test_three():\n    pass\n",
                 encoding="utf-8")
    assert ei.digest_of(ptr, tmp_path) == was, "another test's change moved this guard's record"
    f.write_text(body.replace("assert x", "assert True"), encoding="utf-8")
    assert ei.digest_of(ptr, tmp_path) != was
    f.write_text(body.replace("test_one", "test_renamed"), encoding="utf-8")
    assert ei.digest_of(ptr, tmp_path) is None


# ══ the honest model line, and what G120 does not touch ════════════════════════════════════════════════════════════
def test_g120_every_entry_carries_the_honest_model_line_and_no_model_id(tmp_path):
    from agentic_core.ivva import audit_intake as AI, evidence as E
    from agentic_core.model_tag import MODEL_ID
    audit_records(tmp_path)
    idx = tmp_path / "docs/assurance/EVIDENCE_INDEX.json"
    AI.intake(root=tmp_path, index=idx, write=True, changed_since=lambda c, r: [])
    rows = json.loads(idx.read_text(encoding="utf-8"))["entries"]
    assert {e["class"] for e in rows} == {"E3", "E4", "E5"} and all(e["by"] == "IVVA" for e in rows)
    assert all(e["says"].endswith("; " + E.MODEL_AGENTS) for e in rows)
    assert not MODEL_ID.search(idx.read_text(encoding="utf-8").lower())


def test_g120_the_entity_store_still_refuses_e4_and_above_and_the_new_files_are_protected():
    from agentic_core import plan_followups as pf
    from agentic_core.assurance import entity as ent
    assert set(ent.EVIDENCE_CLASSES) <= {"E0", "E1", "E2", "E3"}
    globs = {r["glob"] for r in json.loads((ROOT / "docs/PROTECTED_PATHS.json").read_text(encoding="utf-8"))["paths"]}
    assert {"scripts/audit_environments.py", "scripts/audit_packets.py"} <= globs
    assert "P18.13" in pf.AUDIT_GATE_ITEMS["P18"]
