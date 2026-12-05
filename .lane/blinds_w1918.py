"""W1918 blinds: each reverts one fix (or plants one defect) and shows test_w1918's guard goes red, then restores the file.

    python .lane/blinds_w1918.py            # every blind, one pytest process at a time, each on a fresh data dir

The -k is test_w1918 (the round's own prefix). A blind whose guard stays green is reported and the script exits 1.
"""
import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
K = "test_w1918"
BLINDS = [
    ("L1: a scene without its text equivalent", "apps/workstation-superapp/src/components/immersive/Scene.tsx",
     "      <SceneTextEquivalent scene={scene} selected={current} onSelect={choose} />\n", ""),
    ("L2: a getUserMedia call in Scene.tsx", "apps/workstation-superapp/src/components/immersive/Scene.tsx",
     "  const choose = (id: string) => { setOwn(id); onSelect?.(id); };\n",
     "  const choose = (id: string) => { setOwn(id); onSelect?.(id); void navigator.mediaDevices?.getUserMedia({ audio: true }); };\n"),
    ("L3: an unapproved text served to a learner", "agentic_core/religious_domain/immersive/articulation.py",
     "    if state == _sr.APPROVED and shown == body:\n        out.update(teaching=json.loads(shown), approved=why)\n",
     "    if True:\n        out.update(teaching=json.loads(body), approved=why)\n"),
    ("L4: a palace accepting typed Arabic", "agentic_core/religious_domain/immersive/palace.py",
     "    if not isinstance(body, dict) or sorted(body) != sorted(_FIELDS) or not all(\n",
     "    if not isinstance(body, dict) or not set(_FIELDS) <= set(body) or not all(\n"),
    ("L4: the palace missing from the export", "agentic_core/religious_domain/api.py",
     '            "memory_palace": _m1918.palace.export_of(key),     # W1918 - their memory palace, whole\n', ""),
    ("L5: a score field on an articulation route", "agentic_core/religious_domain/immersive/articulation.py",
     '    out = {"letters": [_letter_answer(x, doc, review_view) for x in letters], "said": TEACH_ONLY,\n',
     '    out = {"letters": [_letter_answer(x, doc, review_view) for x in letters], "said": TEACH_ONLY, "score": None,\n'),
]
#  the Arabic blind needs both of the palace's refusals gone: the Arabic check as well as the exact-fields check
EXTRA = {"L4: a palace accepting typed Arabic": (
    '    if _ARABIC.search(text) or "\\\\u" in text:\n', '    if False:\n')}


def run_guard():
    d = tempfile.mkdtemp(prefix="w1918-blind-")
    env = dict(os.environ, DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=f"{d}/ueg.json",
               PROJECTS_DIR=f"{d}/projects", AI_DISABLE_LOCAL="1")
    r = subprocess.run([sys.executable, "-m", "pytest", "integration_tests/test_mvp_spine.py", "-q", "-p", "no:warnings",
                        "-k", K, "--tb=line"], cwd=ROOT, env=env, capture_output=True, text=True, timeout=900)
    why = [ln for ln in r.stdout.splitlines() if "Error" in ln][:1]
    return r.returncode, (why[0][-220:] if why else "")


def main() -> int:
    bad = []
    for name, rel, old, new in BLINDS:
        p = ROOT / rel
        raw = p.read_bytes()
        text = raw.decode("utf-8")
        assert text.count(old) == 1, (name, "the line to revert is not in the file once")
        changed = text.replace(old, new)
        if name in EXTRA:
            o2, n2 = EXTRA[name]
            assert changed.count(o2) == 1, (name, "the second line is not in the file once")
            changed = changed.replace(o2, n2)
        try:
            p.write_bytes(changed.encode("utf-8"))
            code, why = run_guard()
        finally:
            p.write_bytes(raw)
        verdict = "RED (as it should be)" if code != 0 else "GREEN - THE GUARD MISSED IT"
        print(f"{name}: {verdict}" + (f"\n    {why}" if why else ""))
        if code == 0:
            bad.append(name)
    print("all blinds red" if not bad else f"blinds the guard missed: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
