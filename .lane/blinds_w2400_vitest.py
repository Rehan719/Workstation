"""W2400 + W2401 (merged round D01) - the vitest blinds. Each blind reverts one fix (a text replacement in one file), runs
the one vitest file that holds it (--no-cache --no-file-parallelism), and must see it go RED with the named case
failing; the file is restored whatever happens. Run from the repository root after the frontend's npm ci:

    python .lane/blinds_w2400_vitest.py          # every blind
    python .lane/blinds_w2400_vitest.py V1 V5    # only the named blinds
"""
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / "apps/workstation-superapp"
TOK = "src/styles/tokens.test.ts"
CTX = "src/theme/ThemeContext.test.tsx"
HC = "src/pages/Settings.learner.test.tsx"

# (blind id, what it reverts, file, old text, new text, vitest file, a case title that must fail)
BLINDS = [
    ("V1", "give slate-800 a different dark value", "docs/DESIGN_TOKENS.json",
     '"slate-800": {\n   "dark": "#1e293b"', '"slate-800": {\n   "dark": "#1e293c"', TOK,
     "81 names, each equal to Tailwind's own value or the base config's"),
    ("V3", "write tokens.css by hand with one channel changed", "apps/workstation-superapp/src/styles/tokens.css",
     "--ws-slate-800: 30 41 59;", "--ws-slate-800: 30 41 60;", TOK, "equals a fresh render of docs/DESIGN_TOKENS.json"),
    ("V2", "compute luminance without the 0.04045 threshold", "scripts/contrast_census.py",
     "    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4\n",
     "    return ((c + 0.055) / 1.055) ** 2.4\n", TOK, "contrastRatio and the contrast census agree on five pairs"),
    ("L8-hc", "leave text-ink out of the high-contrast selectors", "apps/workstation-superapp/src/index.css",
     ', .ws-high-contrast [class*="text-ink"]', "", HC, "a semantic class takes the theme's colours as the palette classes do"),
    ("W2401-V1a", "default to 'advanced'", "apps/workstation-superapp/src/theme/ThemeContext.tsx",
     "    return { appearance: APPEARANCE_DEFAULT, said: null };\n",
     "    return { appearance: 'advanced' as Appearance, said: null };\n", CTX,
     "nothing stored is dark, and a garbage mirror is read as no choice"),
    ("W2401-V1b", "keep the old key after migrating", "apps/workstation-superapp/src/theme/ThemeContext.tsx",
     "  localStorage.removeItem(LEGACY_THEME_KEY);\n", "", CTX, "a stored 'legacy' becomes dark and the old key is removed"),
    ("W2401-V2", "throw on refused storage", "apps/workstation-superapp/src/theme/ThemeContext.tsx",
     "    return { appearance: APPEARANCE_DEFAULT, said: REFUSED };\n  }\n}\n",
     "    throw new Error(REFUSED);\n  }\n}\n", CTX, "on read and on write: dark is drawn, nothing is thrown, and the reason is said"),
    ("W2401-V5", "key the provider on appearance", "apps/workstation-superapp/src/theme/ThemeContext.tsx",
     "<ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>",
     "<ThemeContext.Provider value={value}><React.Fragment key={resolved}>{children}</React.Fragment></ThemeContext.Provider>",
     CTX, "a typed draft and an open details element survive three changes"),
    ("W2401-V4", "ignore the storage event", "apps/workstation-superapp/src/theme/ThemeContext.tsx",
     "      if (e.key === null || e.key === APPEARANCE_KEY || e.key === USER_PREFS_KEY) reread();\n",
     "      void e;\n", CTX, "a storage event for the mirror or the preferences applies the other tab's choice"),
]


def vitest(rel: str) -> dict:
    runner = next(p for p in (APP / "node_modules/vitest/vitest.mjs", ROOT / "node_modules/vitest/vitest.mjs") if p.is_file())
    report = pathlib.Path(tempfile.mkdtemp(prefix="w2400-vblind-")) / "report.json"
    subprocess.run([shutil.which("node"), str(runner), "run", rel, "--no-cache", "--no-file-parallelism",
                    "--reporter=json", f"--outputFile={report}"], cwd=APP, capture_output=True, text=True, timeout=900)
    res = json.loads(report.read_text(encoding="utf-8")) if report.is_file() else {"testResults": []}
    return {c["title"]: c["status"] for t in res["testResults"] for c in t["assertionResults"]}


def run(blind) -> bool:
    bid, what, rel, old, new, test, case = blind
    path = ROOT / rel
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    assert text.count(old) == 1, (bid, "the fix to revert is not found once in", rel)
    try:
        path.write_bytes(text.replace(old, new).encode("utf-8"))
        cases = vitest(test)
        red = cases.get(case) == "failed" or (not cases)
        print(f"{'RED  ' if red else 'GREEN'} {bid}: {what} ({rel}) -> {test}: {case!r} {cases.get(case, 'did not run')}")
        return red
    finally:
        path.write_bytes(raw)


if __name__ == "__main__":
    pick = set(sys.argv[1:])
    results = [run(b) for b in BLINDS if not pick or b[0] in pick]
    print(f"{sum(results)} of {len(results)} blinds turned their vitest red")
    raise SystemExit(0 if all(results) else 1)
