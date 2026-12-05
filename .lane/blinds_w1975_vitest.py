"""W1975's frontend blinds: each reverts one fix in the working tree, runs its vitest file, expects it red, and
restores the file.

Run from the repository root: python .lane/blinds_w1975_vitest.py [name ...]."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "apps" / "workstation-superapp"

#  (name, file under the app, the fixed text, the reverted text, the vitest file)
BLINDS = [
    ("law: a composed answer's other authorities not drawn", "src/pages/domains/LawHub.tsx",
     "? <OtherAuthorities other={r.authorities.other} /> : null}", "? null : null}",
     "src/pages/domains/LawHub.test.tsx"),
    ("law: a routed answer's published material not drawn", "src/pages/domains/LawHub.tsx",
     "? <PublishedMaterial items={r.published_material} /> : null}", "? null : null}",
     "src/pages/domains/LawHub.test.tsx"),
    ("synthesis: the no-model notice not said", "src/pages/synthesis/SynthesisStudio.tsx",
     '<NoModelNotice calls={floorCalls} what="this synthesis" />', "<></>",
     "src/pages/synthesis/SynthesisStudio.test.tsx"),
    ("forge: the no-model notice not said", "src/pages/developers/ForgePipeline.tsx",
     '{floorCalls > 0 && <NoModelNotice calls={floorCalls} what="this run" />}', "{null}",
     "src/pages/developers/ForgePipeline.test.tsx"),
    ("domain tool: the fallback's frames not folded", "src/components/DomainTool.tsx",
     "<FallbackFold fold={floorCalls > 0}>{body}</FallbackFold>", "{body}",
     "src/components/DomainTool.test.tsx"),
    ("notice: a model's call counted as the fallback's", "src/components/NoModelNotice.tsx",
     "      if (!FALLBACK.includes(k)) return 0;\n", "",
     "src/pages/developers/ForgePipeline.test.tsx"),
    ("agreements: the approval names the text's hash only", "src/components/AgreementsPanel.tsx",
     "act('approve', 'approve', approvalOf(open, cur.hash))", "act('approve', 'approve', { hash: cur.hash })",
     "src/components/AgreementsPanel.test.tsx"),
]


def run(blind):
    name, rel, fixed, reverted, test = blind
    p = APP / rel
    raw = p.read_bytes()
    text = raw.decode("utf-8")
    assert text.count(fixed) == 1, (name, "the fixed text is not found exactly once")
    p.write_bytes(text.replace(fixed, reverted).encode("utf-8"))
    try:
        r = subprocess.run(["nice", "npx", "vitest", "run", "--no-cache", "--no-file-parallelism", "--maxWorkers=1",
                            test], cwd=APP, capture_output=True, text=True, timeout=900)
        red = r.returncode != 0 and "failed" in (r.stdout + r.stderr)
        last = [ln for ln in (r.stdout + r.stderr).splitlines() if "Tests" in ln][-1:] or [""]
        print(("RED (good)" if red else "GREEN (blind failed)"), "-", name, "-", last[0].strip())
        return red
    finally:
        p.write_bytes(raw)


if __name__ == "__main__":
    want = sys.argv[1:]
    results = [run(b) for b in BLINDS if not want or any(w in b[0] for w in want)]
    sys.exit(0 if all(results) else 1)
