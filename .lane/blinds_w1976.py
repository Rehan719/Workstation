"""W1976 part 4 blinds: each reverts one part-4 change and runs the guard, which must go red.
Usage (repo root): python .lane/blinds_w1976.py"""
import hashlib, os, subprocess, sys, tempfile
G = "test_w1976_"
CEN = "scripts/page_guard_census.py"
BLINDS = [
    ("a part-4 RENDERS entry removed (L1)", CEN,
     "    ('test_w630_p226_the_four_v10_tier1_statements_are_true',\n     'pages/domains/QEPReligionHub.disclosures.test.tsx',\n"
     "     \"the roadmap's finance and coach chips say what is built once the roadmap has settled\",\n     ('qep-feature-chip',)),\n", ""),
    ("a part-4 render's test name not in its file (L2)", CEN,
     "     'says what composed the deck once the player has settled',", "     'says what composed the deck',"),
    ("the row's count not the census's (L3)", "docs/FOLLOWUPS.json",
     '"title": "121 claims about what a person sees', '"title": "123 claims about what a person sees'),
]
bad = 0
for name, path, old, new in BLINDS:
    raw = open(path, "rb").read(); sha = hashlib.sha256(raw).hexdigest(); t = raw.decode("utf-8")
    if t.count(old) != 1:
        print("BAD BLIND", name, t.count(old)); bad += 1; continue
    open(path, "wb").write(t.replace(old, new).encode("utf-8"))
    try:
        R = tempfile.mkdtemp()
        env = dict(os.environ, DATA_DIR=R, WORKSTATION_DATA_DIR=R, WORKSTATION_UEG_PATH=R + "/ueg.json",
                   PROJECTS_DIR=R + "/projects", AI_DISABLE_LOCAL="1")
        r = subprocess.run([sys.executable, "-m", "pytest", "integration_tests/test_mvp_spine.py", "-q", "-p", "no:warnings",
                            "-k", G], env=env, capture_output=True, text=True, timeout=1200)
    finally:
        open(path, "wb").write(raw)
        assert hashlib.sha256(open(path, "rb").read()).hexdigest() == sha, "RESTORE FAILED " + path
    red = r.returncode != 0
    print(("BLIND(red) " if red else "VACUOUS    ") + name); bad += not red
print("bad:", bad, "of", len(BLINDS)); sys.exit(bad)
