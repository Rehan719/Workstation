"""W1957's frontend blinds: each reverts one part of components/qep/StudyCompanion.tsx, runs its rendered test, expects
it RED, and puts the file back byte for byte. Run from the repo root: python .lane/blinds_w1957_vitest.py"""
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / "apps/workstation-superapp"
PAGE = APP / "src/components/qep/StudyCompanion.tsx"
TEST = "src/components/qep/StudyCompanion.test.tsx"
BLINDS = [
    ("the quote drawn as the answer's text, not through W1956's renderer",
     '<QuotedText className="text-[11px] text-slate-200" text={p.quote} />',
     '<p className="text-[11px] text-slate-200">{p.quote}</p>'),
    ("the rendering's note drawn in place of the named rendering quoted from its route",
     "{text && <blockquote", "{false && text && <blockquote"),
    ("an answer's said drawn as the explanation where none is approved",
     "{p.explanation_said}</p>}", "{answer.said}</p>}"),
]


def main():
    bad = 0
    raw = PAGE.read_bytes()
    for name, old, new in BLINDS:
        text = raw.decode("utf-8")
        assert text.count(old) == 1, (name, "the part's text is not found once")
        try:
            PAGE.write_bytes(text.replace(old, new).encode("utf-8"))
            r = subprocess.run(["npx", "vitest", "run", TEST, "--no-cache", "--no-file-parallelism", "--maxWorkers=1"],
                               cwd=APP, capture_output=True, text=True, timeout=300)
        finally:
            PAGE.write_bytes(raw)
        red = r.returncode != 0
        bad += not red
        last = [x for x in r.stdout.splitlines() if "Tests " in x]
        print(f"{'RED (ok)' if red else 'GREEN (BLIND MISSED)'}: {name} -> {last[-1].strip() if last else ''}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
