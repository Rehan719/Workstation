"""W1976 part 3 blinds: each reverts one thing the round's guard holds and shows test_w1976_ goes red.
Run from the repo root: python .lane/blinds_w1976.py  (one pytest process at a time; each file restored and checked)."""
import hashlib, os, subprocess, sys, tempfile

BLINDS = [
    #  L1: one part-3 RENDERS entry removed (the claim is listed again, but the census JSON says it is held)
    ("L1 a part-3 render entry removed", "scripts/page_guard_census.py",
     "    ('test_t2_a_stub_finding_stands_when_the_coverage_gate_cannot_run',",
     "    #('test_t2_a_stub_finding_stands_when_the_coverage_gate_cannot_run',"),
    #  L1: the census's total not re-written
    ("L1 the census total not re-written", "docs/PAGE_GUARD_CENSUS.json",
     '"scan_only_no_open_clause": 127,', '"scan_only_no_open_clause": 128,'),
    #  L3: the row's title count not the census's
    ("L3 the row's count left at the old figure", "docs/FOLLOWUPS.json",
     '"title": "127 claims about what a person sees', '"title": "128 claims about what a person sees'),
    #  L4: a fixture a part-3 render reads dropped from the captures INDEX
    ("L4 a fixture dropped from INDEX", "scripts/round_tools/captures/INDEX.json",
     '"apps/workstation-superapp/src/components/qep/QEPIntelligence.fixture.json"',
     '"apps/workstation-superapp/src/components/qep/QEPIntelligence.fixture.json.gone"'),
    #  L2: a part-3 render that only asserts its id absent holds nothing
    ("L2 a render reduced to absence", "apps/workstation-superapp/src/components/qep/QEPIntelligence.test.tsx",
     "await waitFor(() => expect(screen.getByTestId('qep-adapt-error').textContent).toBe(\n      'No blueprint: Failed (HTTP 503): a made-up refusal of this file'));",
     "await waitFor(() => expect(screen.queryByTestId('qep-adapt-error')).toBeNull());"),
]

bad = 0
for name, path, old, new in BLINDS:
    raw = open(path, "rb").read(); sha = hashlib.sha256(raw).hexdigest(); text = raw.decode("utf-8")
    if text.count(old) != 1:
        print("BAD BLIND  ", name, text.count(old)); bad += 1; continue
    open(path, "wb").write(text.replace(old, new, 1).encode("utf-8"))
    try:
        r = tempfile.mkdtemp()
        env = dict(os.environ, DATA_DIR=r, WORKSTATION_DATA_DIR=r, WORKSTATION_UEG_PATH=r + "/ueg.json",
                   PROJECTS_DIR=r + "/projects", AI_DISABLE_LOCAL="1")
        p = subprocess.run([sys.executable, "-m", "pytest", "integration_tests/test_mvp_spine.py", "-q", "-p", "no:warnings",
                            "-k", "test_w1976_"], env=env, capture_output=True, text=True, timeout=900)
        red = p.returncode != 0
    finally:
        open(path, "wb").write(raw)
        assert hashlib.sha256(open(path, "rb").read()).hexdigest() == sha, f"RESTORE FAILED for {path}"
    print(("BLIND(red)  " if red else "VACUOUS     ") + name)
    bad += not red
print("bad:", bad, "of", len(BLINDS))
sys.exit(bad)
