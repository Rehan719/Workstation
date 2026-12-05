"""W1918 frontend blinds: each plants one defect in the scene module and shows its rendered test goes red, then restores.

    python .lane/blinds_w1918_vitest.py     # needs `npm ci` in apps/workstation-superapp once
"""
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / "apps/workstation-superapp"
BLINDS = [
    ("L1: a scene without its text equivalent", "src/components/immersive/Scene.tsx",
     "      <SceneTextEquivalent scene={scene} selected={current} onSelect={choose} />\n", "",
     "src/components/immersive/Scene.test.tsx"),
    ("L1: no flat view without WebGL", "src/components/immersive/Scene.tsx",
     "      <FlatView scene={scene} selected={current} onSelect={choose} />\n",
     "      {gl && <FlatView scene={scene} selected={current} onSelect={choose} />}\n",
     "src/components/immersive/Scene.test.tsx"),
    ("L1: an arrow key that does not move", "src/components/immersive/SceneTextEquivalent.tsx",
     "    if (e.key === 'ArrowDown' || e.key === 'ArrowRight') next = Math.min(items.length - 1, i + 1);\n",
     "    if (e.key === 'ArrowRight') next = Math.min(items.length - 1, i + 1);\n",
     "src/components/immersive/Scene.test.tsx"),
    ("L3: a draft shown outside a review view", "src/components/immersive/Articulation.tsx",
     "          {letter && !letter.teaching && answer.review_view && letter.draft && (\n",
     "          {letter && !letter.teaching && letter.draft && (\n",
     "src/components/immersive/Articulation.test.tsx"),
]


def main() -> int:
    bad = []
    for name, rel, old, new, test in BLINDS:
        p = APP / rel
        raw = p.read_bytes()
        text = raw.decode("utf-8")
        assert text.count(old) == 1, (name, "the line is not in the file once")
        try:
            p.write_bytes(text.replace(old, new).encode("utf-8"))
            r = subprocess.run(["npx", "vitest", "run", test, "--no-cache", "--no-file-parallelism", "--maxWorkers=1"],
                               cwd=APP, capture_output=True, text=True, timeout=300)
        finally:
            p.write_bytes(raw)
        print(f"{name}: {'RED (as it should be)' if r.returncode else 'GREEN - THE TEST MISSED IT'}")
        if not r.returncode:
            bad.append(name)
    print("all blinds red" if not bad else f"blinds missed: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
