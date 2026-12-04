"""W2400 + W2401 (merged round D01) - the Python blinds. Each blind reverts one fix (a text replacement in one file),
runs the round's guard with pytest in an isolated data directory, and must see it go RED, with the failing leg's
marker in the output; the file is restored whatever happens. Run from the repository root:

    python .lane/blinds_w2400.py            # every blind, one pytest process at a time
    python .lane/blinds_w2400.py L2 L8      # only the named blinds
"""
import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = "apps/workstation-superapp"
G00 = "test_w2400_one_token_file_draws_every_colour_the_tree_uses_and_the_dark_theme_is_unchanged"
G01 = "test_w2401_one_appearance_state_is_migrated_synced_and_set_before_paint_and_never_resets_work"

# (blind id, what it reverts, file, old text, new text, guard, marker the failure must carry)
BLINDS = [
    ("L2", "drop one used name (slate-700) from the token file", "docs/DESIGN_TOKENS.json",
     '  "slate-700": {\n   "dark": "#334155",\n   "light": null,\n   "roles": [\n    "bg",\n    "border",\n'
     '    "fill_stroke",\n    "other",\n    "text"\n   ]\n  },\n', "", G00, "L2"),
    ("L8", "leave text-ink out of the high-contrast selectors", f"{APP}/src/index.css",
     ', .ws-high-contrast [class*="text-ink"]', "", G00, "L8: outside high contrast"),
    ("L5", "write tokens.css by hand with one channel changed", f"{APP}/src/styles/tokens.css",
     "--ws-slate-800: 30 41 59;", "--ws-slate-800: 30 41 60;", G00, "L5"),
    ("L3", "let the ratchet accept a rise", "scripts/appearance_census.py",
     "        if was is None or now > was:\n", "        if was is None:\n", G00, "rises"),
    ("L6", "compute luminance without the 0.04045 threshold", "scripts/contrast_census.py",
     "    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4\n",
     "    return ((c + 0.055) / 1.055) ** 2.4\n", G00, "L6"),
    ("L1", "count a page twice", "scripts/appearance_census.py",
     '        pages.append({"path": p["path"], "component": p["component"], "file": rel})\n',
     '        pages.append({"path": p["path"], "component": p["component"], "file": rel})\n'
     '        pages.append({"path": p["path"], "component": p["component"], "file": rel})\n', G00, "L1"),
    ("L4", "map a name to a hex instead of a variable", f"{APP}/tailwind.config.js",
     "//  the base config's `border` colour", "colors.slate['800'] = '#1e293b';\n//  the base config's `border` colour",
     G00, "L4"),
    ("W2401-L1", "default to 'advanced'", f"{APP}/src/theme/ThemeContext.tsx",
     "    return { appearance: APPEARANCE_DEFAULT, said: null };\n",
     "    return { appearance: 'advanced' as Appearance, said: null };\n", G01, "L1"),
    ("W2401-L2", "give the inline script another key", f"{APP}/index.html",
     "var key = 'ws:appearance',", "var key = 'ws:theme',", G01, "var key = 'ws:theme'"),
    ("W2401-L4", "interpolate a value into the inline script", f"{APP}/index.html",
     "        var a = fallback;\n", "        var a = '%VITE_APPEARANCE%' || fallback;\n", G01, "L4"),
]


def run(blind) -> bool:
    bid, what, rel, old, new, guard, marker = blind
    path = ROOT / rel
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    assert text.count(old) == 1, (bid, "the fix to revert is not found once in", rel)
    try:
        path.write_bytes(text.replace(old, new).encode("utf-8"))
        data = tempfile.mkdtemp(prefix="w2400-blind-")
        env = dict(os.environ, DATA_DIR=data, WORKSTATION_DATA_DIR=data, WORKSTATION_UEG_PATH=f"{data}/ueg.json",
                   PROJECTS_DIR=f"{data}/projects", AI_DISABLE_LOCAL="1")
        ran = subprocess.run([sys.executable, "-m", "pytest", "integration_tests/test_mvp_spine.py", "-q", "-p",
                              "no:warnings", "-x", "-k", guard], cwd=ROOT, env=env, capture_output=True, text=True,
                             timeout=1800)
        out = ran.stdout + ran.stderr
        red = ran.returncode != 0 and " failed" in out and marker in out
        print(f"{'RED  ' if red else 'GREEN'} {bid}: {what} ({rel}) -> {guard[:10]} "
              f"{'carries' if marker in out else 'MISSING'} {marker!r}")
        if not red:
            print(out[-3000:])
        return red
    finally:
        path.write_bytes(raw)


if __name__ == "__main__":
    pick = set(sys.argv[1:])
    results = [run(b) for b in BLINDS if not pick or b[0] in pick]
    print(f"{sum(results)} of {len(results)} blinds turned their guard red")
    raise SystemExit(0 if all(results) else 1)
