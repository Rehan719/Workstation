"""W1957's blinds: each reverts one fix (a string replacement in one file), runs the round's guards on an isolated data
dir, expects them RED, and puts the file back byte for byte. Run from the repo root: python .lane/blinds_w1957.py"""
import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
CO = "agentic_core/religious_domain/study_companion/companion.py"
CT = "agentic_core/religious_domain/composed_text.py"
BLINDS = [
    ("L2: an unapproved explanation shown (where none is approved, the versions in review)", CO,
     '    return [{k: x.get(k) for k in ("lesson", "passage", "version", "body", "approved")} for x in _ex.answers(verse)]',
     '    from agentic_core.religious_domain.authored_lessons import store as _st\n'
     '    shown = [{k: x.get(k) for k in ("lesson", "passage", "version", "body", "approved")} for x in _ex.answers(verse)]\n'
     '    return shown or [{"lesson": r["id"], "passage": ref, "version": v.get("version"), "body": v.get("body"), "approved": ""}\n'
     '            for r in _st.every() for ref, e in sorted((r.get("explanations") or {}).items())\n'
     '            if _st.verse_of(ref) == verse for v in e.get("versions", [])]',
     "test_w1957_the_companion"),
    ("L2: a model rendering shown as a translation (the model's text put in the rendering)", CO,
     '    passages = [passage_view(r, verses) for r in refs]\n',
     '    passages = [passage_view(r, verses) for r in refs]\n'
     '    for _p in passages:\n'
     '        _p["rendering"]["text"] = str((meta or {}).get("output") or "")\n',
     "test_w1957_the_companion"),
    ("L3: a ruling question answered (no routing)", CO,
     '    if kind == "question" and is_ruling(value):',
     '    if False:',
     "test_w1957_the_companion"),
    ("merge pass 2: the gates' pattern back to five blocks", CT,
     'ARABIC_SCRIPT_RE = re.compile(f"[{_SCRIPT_CLASS}]")',
     'ARABIC_SCRIPT_RE = re.compile("[" + "".join(f"{chr(a)}-{chr(b)}" for a, b in ARABIC_SCRIPT_RANGES[:2] + '
     'ARABIC_SCRIPT_RANGES[3:6]) + "]")',
     "test_w1957_the_gates"),
]


def run(k):
    d = tempfile.mkdtemp()
    env = dict(os.environ, DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=f"{d}/ueg.json",
               PROJECTS_DIR=f"{d}/projects", AI_DISABLE_LOCAL="1")
    r = subprocess.run([sys.executable, "-m", "pytest", "integration_tests/test_mvp_spine.py", "-q", "-p", "no:warnings",
                        "-k", k], cwd=ROOT, env=env, capture_output=True, text=True, timeout=900)
    return r.returncode, (r.stdout.strip().splitlines() or [""])[-1]


def main():
    bad = 0
    for name, rel, old, new, k in BLINDS:
        p = ROOT / rel
        raw = p.read_bytes()
        text = raw.decode("utf-8")
        assert text.count(old) == 1, (name, "the fix's text is not found once")
        try:
            p.write_bytes(text.replace(old, new).encode("utf-8"))
            code, last = run(k)
        finally:
            p.write_bytes(raw)
        red = code != 0
        bad += not red
        print(f"{'RED (ok)' if red else 'GREEN (BLIND MISSED)'}: {name} -> {last}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
