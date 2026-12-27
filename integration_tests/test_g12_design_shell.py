"""G12 (merged round "Design 1": D04 W2406, D06 W2408, and F06's last part, FU-2171) - the shell every page wears, page
wave 1 on the semantic tokens and the type scale, the charts that say what they show, and the last scan-only page
claims. One guard per absorbed brief (test_w<id>_); FU-2171's is test_w1976_ in the spine, carried on. Nothing here
boots a browser, touches the network or flips a switch; the rendered tests run where the frontend's runner is
installed (the backend CI job installs none, and says so by skipping their legs, as test_w2404_ and test_w2405_ do)."""
from __future__ import annotations

import importlib.util
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / "apps/workstation-superapp"
SRC = APP / "src"
sys.path.insert(0, str(ROOT))


def _read(rel: str) -> str:
    return (ROOT / rel).read_bytes().decode("utf-8").replace("\r\n", "\n")


def _code(rel: str) -> str:
    """The file without its // and /* */ comments (a sentence about a control is not the control)."""
    text = _read(rel)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return "\n".join(re.sub(r"(?<![:'\"`])//.*$", "", ln) for ln in text.splitlines())


def _vitest(rel: str, tmp_path, n: int):
    """Run one rendered test file alone, as the spine's runner does; None where node or vitest is not installed."""
    sys.path.insert(0, str(ROOT / "integration_tests"))
    from test_mvp_spine import _m02_vitest
    cases = _m02_vitest(ROOT, rel, "", tmp_path)
    if cases is not None:
        assert len(cases) == n and set(cases.values()) == {"passed"}, (rel, cases)
    return cases


def _module(path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ── W2406 (D04; P11.11, P11.12) ─────────────────────────────────────────────────────────────────────────────────────
def test_w2406_the_shell_carries_identity_place_and_one_dock_resized_by_keyboard_and_kept_per_sign_in(tmp_path):
    """P11.11 and P11.12, held by:
    L1 THE HEADER: 56px (h-14); the Active/Rest/Evolution selector and the tagline gone (MQ34); left the mark and name,
       then the place (section and page) from the one navigation registry (placeOf); right, in order: find a page
       (the palette's own event), technical details (W1257's switch, its hook untouched), appearance beside it (W2402's
       order), focus mode
       (only when the shell passes it), the assistant (the shared Dialog), the audit (the tour's step), the bell
       (R04's, unchanged), the account; the IDBO mark is the favicon (public/favicon.svg, its paths the header's;
       index.html names it, /vite.svg gone); packages/ui's "Apply REST Mode" action is gone;
    L2 THE DOCK: Output and the fourth column are one dock (components/layout/Dock.tsx) with the tabs Assistant,
       History, Channels, Agents; its handle a labelled separator moved by the arrow keys, Home and End (mirrored in
       Arabic and Urdu); its default width index.css's clamp(320px, (viewport - nav) x 0.382, 440px); a set width a
       literal class in 16px steps from 288 to 560 (lib/progressWidth.ts); folded, a 56px rail; the vitals only in its
       expert view; the navigation's and the footer's handles labelled and keyboard-moved;
    L3 THE LAYOUT, KEPT PER SIGN-IN AND HELD: lib/layoutMemory.ts keeps the layout under ws:layout:<account> through
       the one reader of a token (accountOf), removes every other sign-in's at each read, write and reset; the shell
       writes it, and offers focus mode, only where the appearance hold (H41) opens, whose register row now names
       them as built; at a change of who is signed in the defaults are drawn;
    L4 THE HISTORY AT A CHANGE: the dock's history is read again at a change of who is signed in or of the entity
       (the cockpit's ?vsb=, readKey in the read's dependencies), what was read cleared and the earlier answer set
       aside by readDock (its opening number);
    L5 NOTHING REMOUNTS THE PAGE: the desktop draws the page once, in one place, and the dock and focus mode change
       classes only; Shell.tsx and FourthColumn.tsx keep CRLF;
    V1-V4 the rendered tests: Shell.dock.w2406 (10), Header.w2406 (5), FourthColumn (6), WorkspaceSync.race (5)."""
    #  L1 - the header
    hd = _code("apps/workstation-superapp/src/components/layout/Header.tsx")
    assert 'className="h-14 shrink-0 border-b' in hd and "h-20" not in hd
    #  review 2 of G12: at 390px the name and the wider gaps pushed the bell and the account 90px past the screen's
    #  edge (clipped, no scroll); below sm the name is read, not drawn, and the gaps narrow
    assert '<span className="sr-only sm:not-sr-only text-base font-bold' in hd, "L1: the name crowds the phone's header"
    assert "px-3 sm:px-4 flex items-center gap-2 sm:gap-3" in hd and '"shrink-0 flex items-center gap-1 sm:gap-1.5 max-[359px]:[&_button]:px-1.5"' in hd
    for gone in ("setCurrentMode", "currentMode", "'EVOLUTION'", "Rest Mode", "from an idea to a working business",
                 "v3.0 · IDBO"):
        assert gone not in hd, ("L1: the mode selector or the tagline is back", gone)
    assert "const place = placeOf(location.pathname);" in hd and 'aria-label="Where you are"' in hd
    assert "import { NAV, NAV_GROUPS, OPEN_PALETTE_EVENT, type NavEntry } from '../../lib/navRegistry';" in hd
    right = hd[hd.index('aria-label="Where you are"'):hd.index("</header>")]
    order = ['aria-label="Find a page"', "<TechnicalDetailsToggle />", "<AppearanceToggle />", 'aria-label="Focus mode"',
             'aria-label="Toggle Sovereign Assistant"', 'aria-label="Constitutional Audit"', "<Bell size={16} />",
             "aria-label={`Account: ${account}`}"]
    at = [right.index(s) for s in order]
    assert at == sorted(at), ("L1: the right side's order", order)
    assert "onClick={() => window.dispatchEvent(new CustomEvent(OPEN_PALETTE_EVENT))}" in right
    assert "{onFocus && (" in right and "aria-pressed={focus}" in right
    assert hd.count("<Dialog open={showAssistant} onClose={() => setShowAssistant(false)}") == 1
    td = _read("apps/workstation-superapp/src/components/TechnicalDetails.tsx")
    assert "useLayoutEffect(() => {" in td and "changed();" in td, "L1: the technical-details hook's fix (PR 479)"
    html = _read("apps/workstation-superapp/index.html")
    assert '<link rel="icon" type="image/svg+xml" href="/favicon.svg" />' in html and "vite.svg" not in html
    fav = _read("apps/workstation-superapp/public/favicon.svg")
    marks = re.findall(r'<path d="([^"]+)"', hd[hd.index("const IDBOIcon"):hd.index("</svg>")])
    assert len(marks) >= 10 and all(f'<path d="{d}"' in fav for d in marks), "L1: the favicon is not the header's mark"
    cc = _code("packages/ui/src/CommandCenter.tsx")
    assert "handleApplyRest" not in cc and "Apply REST Mode" not in cc and "setCurrentMode" not in cc

    #  L2 - the dock
    dk = _code("apps/workstation-superapp/src/components/layout/Dock.tsx")
    assert [m for m in re.findall(r"\{ id: '(\w+)', label: '(\w+)'", dk)] == [
        ("assistant", "Assistant"), ("projects", "History"), ("channels", "Channels"), ("agents", "Agents")]
    for need in ('role="separator"', 'aria-orientation="vertical"', 'aria-label="Resize the dock"', "tabIndex={0}",
                 "aria-valuemin={DOCK_MIN_PX}", "aria-valuemax={DOCK_MAX_PX}", "e.key === 'Home'", "e.key === 'End'",
                 "const wider = mirrored() ? 'ArrowRight' : 'ArrowLeft';", "'ws-dock-default'", "collapsed ? 'w-14'",
                 "{technical && expert && !collapsed && (", 'role="tablist"', 'role="tab"', 'role="tabpanel"',
                 'aria-label="Reset the layout"', "<FourthColumn isCollapsed={false} activeTab={tab} readKey={readKey} />"):
        assert need in dk, ("L2: the dock", need)
    assert not re.search(r"\b(?:ml|mr|pl|pr|left|right|border-l|border-r)-", dk), "L2: a physical side in the dock"
    pw = _read("apps/workstation-superapp/src/lib/progressWidth.ts")
    steps = re.findall(r"(\d+): 'w-\[(\d+)px\]'", pw)
    assert [int(a) for a, b in steps] == list(range(288, 561, 16)) and all(a == b for a, b in steps), steps
    css = _read("apps/workstation-superapp/src/index.css")
    assert ".ws-dock-default {\n  width: clamp(320px, calc((100vw - var(--ws-nav, 16rem)) * 0.382), 440px);\n}" in css
    sh = _code("apps/workstation-superapp/src/components/layout/Shell.tsx")
    desk = sh[sh.index("  return (\n    <div ref={rootRef}"):]
    assert desk.count("<Dock\n") == 1 and "expert={<BiometricStatus biometrics={biometrics} compact={true} />}" in desk
    assert desk.count("<BiometricStatus") == 1 and "<FourthColumn" not in sh and "sovereignOutput" in desk
    assert '<PanelResizeHandle aria-label="Resize the navigation"' in desk
    foot = desk[desk.index("onMouseDown={handleFooterResizeStart}") - 20:desk.index('data-testid="footer-resize"')]
    for need in ("onKeyDown={handleFooterKey}", "tabIndex={0}", 'aria-label="Resize footer height"',
                 "aria-valuenow={footerHeightPx}"):
        assert need in foot, ("L2: the footer's handle", need)

    #  L3 - the layout, per sign-in, held
    lm = _code("apps/workstation-superapp/src/lib/layoutMemory.ts")
    assert "export const LAYOUT_PREFIX = 'ws:layout:';" in lm and "import { accountOf } from './sameSignIn';" in lm
    assert lm.count("forgetOtherLayouts();") == 3, "L3: a read, a write or the reset keeps another sign-in's layout"
    assert "return !!theme && theme.available.includes('light');" in lm
    assert "atob(" not in lm and "'workstation_token'" not in lm, "L3: a second reader of the token"
    assert "if (layoutsOpen) saveLayout(next);" in sh and "const focus = layoutsOpen && focusAsked;" in sh
    #  CHANGED ON PURPOSE (G150 review): G143 (ae126ffe) starts the shell from the layout the person stated in Settings;
    #  with saved layouts held it still reads no kept layout, and nothing but that one stated choice moves the defaults
    assert "const next = layoutsOpen ? readLayout() : startLayout();" in sh
    start = lm[lm.index("export function startLayout(): ShellLayout {"):]
    start = start[:start.index("\n}")]
    assert "return { ...DEFAULT_LAYOUT, dockCollapsed: statedLayout() === 'simple' };" in start and "localStorage" not in start
    assert "}, [signIn, layoutsOpen]);" in sh
    holds = {h["id"]: h for h in json.loads(_read("docs/HOLDS_REGISTER.json"))["holds"]}
    h41 = holds["H41"]
    assert "focus mode and saved layouts" in h41["what"] and "lib/layoutMemory.ts" in json.dumps(h41["site"]), h41
    assert h41["released_on"] is None and h41["opens_for_review_accounts"] is True

    #  L4 - the history at a change of who is signed in or of the entity
    fc = _code("apps/workstation-superapp/src/components/layout/FourthColumn.tsx")
    dock_read = fc[fc.index("const readDock = useCallback(() => {"):fc.index("  }, []);")]
    assert dock_read.index("const asked = ++reads.current;") < dock_read.index(
        "setSessions(null); setSessionsErr(''); setCommits(null); setGitMeta(null); setGitErr('');")
    assert "    if (!isCollapsed && activeTab === 'projects') readDock();\n  }, [isCollapsed, activeTab, readDock, readKey]);" in fc
    assert "const readKey = `${signIn}|${entity}`;" in sh and "get('vsb')" in sh
    assert "<CommandCenter key={readKey} tiled />" in fc and "<NativeAgentPanel key={readKey} />" in fc

    #  L5 - the page is drawn once on the desktop; CRLF kept
    #  G194 (FU-3582): the page is mounted once and stands in either tree at KeptPlace
    assert desk.count("<KeptPlace kept={page} />") == 1 and sh.count("<KeptPlace ") == 2 and sh.count("{children(activeTab)}") == 1
    assert "hidden={focus}" in desk and "className={focus ? 'hidden' : 'contents'}" in desk
    for rel in ("components/layout/Shell.tsx", "components/layout/FourthColumn.tsx"):
        raw = (SRC / rel).read_bytes()
        assert raw.count(b"\n") == raw.count(b"\r\n") > 100, (rel, "lost its CRLF endings")

    for rel, n in (("components/layout/Shell.dock.w2406.test.tsx", 10), ("components/layout/Header.w2406.test.tsx", 5),
                   ("components/layout/FourthColumn.test.tsx", 6), ("components/layout/WorkspaceSync.race.test.tsx", 5)):
        _vitest(rel, tmp_path, n)


# ── W2408 (D06; P11.15, P11.16) ─────────────────────────────────────────────────────────────────────────────────────
def test_w2408_page_wave_one_draws_semantic_tokens_and_the_type_scale_and_each_chart_says_what_it_shows(tmp_path):
    """P11.15 and P11.16, held by:
    L1 THE TABLE: docs/DESIGN_TOKENS.json "roles" maps each palette name, by role, to a semantic name that has that
       role; the sizes go to text-xs; the label trio to font-semibold;
    L2 THE CODEMOD: scripts/token_codemod.py's dry run over WAVE_1 changes nothing (idempotent, and applied); WAVE_1
       names no file an unlanded brief names (D07's and D08's own lists in P11.17-P11.18, and the shell), none it
       SKIPPED, no packages/ui component D03 built on tokens, and never TechnicalDetails.tsx or PreviewBanner.tsx;
       a planted literal in a temporary copy is rewritten (text drops its opacity, a background keeps it, a border
       with its own opacity is left), a literal holding Arabic script or a data-testid is skipped, and a literal an
       integration test reads is skipped with the test's string named;
    L3 THE FALL: the palette-name uses of WAVE_1 at the base (the census as G12 found it, recorded in the token file's
       roles.measured) fell by at least 80% (the appearance census of the tree now);
    L4 THE CHARTS: the token file's six categorical names, every two told apart under the three simulated colour-vision
       deficiencies and each at 3:1 on the canvas in both themes (the contrast census's charts leg, written); the
       charts' frame draws them as CSS variables (ChartFrame.tsx's list equals the token file's); each chart page
       draws in a ChartFrame with its basis (Simulated, Entered by you, Measured) and no hex literal is left in a
       chart's code;
    L5 THE TEXT ROLE: a semantic text utility draws its name's text value (tokens.css, tailwind.config.js and the
       contrast census alike), so no page moved to a semantic name falls under D02's floor;
    V1 the rendered test ChartFrame.w2408 (4): each chart's table holds what it plots; the simulated label present."""
    tok = json.loads(_read("docs/DESIGN_TOKENS.json"))
    roles = tok["roles"]
    for role in ("text", "bg", "border"):
        for name, to in roles[role].items():
            sem = tok["semantic"].get(to if role != "border" else f"border-{to}")
            assert name in tok["names"] and sem and role in sem["roles"], ("L1", role, name, to)
    assert set(roles["sizes"].values()) == {"text-xs"} and roles["labels"]["to"] == ["font-semibold"]

    cm = _module("scripts/token_codemod.py", "_g12_token_codemod")
    ran = subprocess.run([sys.executable, str(ROOT / "scripts/token_codemod.py"), "--check", "--quiet"],
                         capture_output=True, text=True, cwd=ROOT, timeout=600)
    assert ran.returncode == 0 and "would change: 0 literals" in ran.stdout, ran.stdout[-500:]
    fable = _read("docs/FABLE_DELIVERY_PROMPT.md")
    #  CHANGED ON PURPOSE (merged round G64): P11.19 marked done, so its line carries the mark
    #  CHANGED ON PURPOSE (G144): P11.17 marked done, so its line carries the mark
    later = fable[fable.index(" P11.17 ✅ DONE W3497 PAGE WAVES 2-3"):fable.index(" P11.19 ✅ DONE W2411 A GENERATED ENTITY")]
    owned = set(re.findall(r"([A-Za-z0-9_]+\.tsx)", later)) | {"Header.tsx", "Shell.tsx", "FourthColumn.tsx",
                                                               "Dock.tsx", "Sidebar.tsx", "CommandPalette.tsx",
                                                               "TechnicalDetails.tsx", "PreviewBanner.tsx", "index.tsx",
                                                               "states.tsx", "toaster.tsx", "App.tsx"}
    names = [pathlib.PurePosixPath(p).name for p in cm.WAVE_1]
    assert len(cm.WAVE_1) >= 120 and not set(names) & owned, sorted(set(names) & owned)
    assert not set(cm.WAVE_1) & set(cm.SKIPPED) and not any("/qep/" in p or "/children/" in p for p in cm.WAVE_1)
    rx = cm._colour_rx(roles)
    assert cm.rewrite(f'"text-slate-500/60 bg-slate-900/40 border border-slate-800 text-[10px]"', roles, rx) == (
        f'"text-ink-muted bg-surface/40 border border-subtle text-xs"')
    assert cm.rewrite(f'"border-white/5 hover:text-white"', roles, rx) == f'"border-white/5 hover:text-ink"'
    assert cm.rewrite(f'"text-[9px] font-black uppercase tracking-widest text-aura"', roles, rx) == (
        '"text-xs font-semibold text-accent"')
    planted = tmp_path / "Planted.tsx"
    planted.write_text(f'const a = "text-slate-400 bg-slate-900";\nconst b = "text-white ال";\n'
                       f'const c = "text-white" ;\n', encoding="utf-8")
    guards = {"Planted.tsx": {f"text-white": {f"PINNED text-white"}}}
    orig = cm._path
    try:
        cm._path = lambda rel: planted                                   # noqa: E731 - the planted copy only
        raw, out, changes, skips = cm.plan("Planted.tsx", roles, rx, guards, {})
    finally:
        cm._path = orig
    assert [c[2] for c in changes] == [f'"text-ink-muted bg-surface"', '"text-ink"'], changes
    assert [s[2] for s in skips] == ["Arabic script"], skips
    guards = {"Planted.tsx": {f"text-white": {f'"text-white" ;'}}}
    try:
        cm._path = lambda rel: planted                                   # noqa: E731
        _, _, changes, skips = cm.plan("Planted.tsx", roles, rx, guards, {})
    finally:
        cm._path = orig
    assert any(s[2].startswith("an integration test reads it") for s in skips), skips

    measured = roles.get("measured") or {}
    ac = _module("scripts/appearance_census.py", "_g12_appearance_census")
    now = {f["path"]: f for f in json.loads(_read("docs/APPEARANCE_CENSUS.json"))["files"]}
    palette = set(tok["names"]) - {"surface"}
    after = sum(n for p in cm.WAVE_1 for name, by in now[cm._path(p).relative_to(ROOT).as_posix()]["names"].items()
                if name in palette for n in by.values())
    assert measured.get("base_uses", 0) > 5000 and after <= 0.2 * measured["base_uses"], ("L3: the fall", measured, after)
    assert after == measured["after_uses"] and measured["files"] == len(cm.WAVE_1), ("L3: the recorded fall", after)
    assert ac.RATCHET_KEYS == ("raw_hex", "arbitrary_colour", "names_outside_tokens")

    #  L5 - a semantic text utility draws its name's text value (the legibility floor kept): build_tokens.py writes
    #  --ws-<name>-text for it, tailwind.config.js draws text-<name> from it, and the contrast census computes the same
    css_tokens = _read("apps/workstation-superapp/src/styles/tokens.css")
    for name, spec in tok["semantic"].items():
        if "text" not in spec["roles"] or name in tok["names"]:
            continue
        for theme in ("dark", "light"):
            ref = spec[theme]
            split = tok["names"][ref].get("text") or {}
            want = f"--ws-{name}-text: var(--ws-{ref}{'-text' if split.get('dark') or split.get('light') else ''});"
            assert want in css_tokens, ("L5: tokens.css", want)
    cfg = _read("apps/workstation-superapp/tailwind.config.js")
    assert "if (spec.roles.includes('text')) semantic.textColor[name] = variable(`${name}-text`, spec.alpha);" in cfg
    cc_src = _read("scripts/contrast_census.py")
    assert 'role = "text" if role == "text" and "text" in (sem.get("roles") or []) else "bg"' in cc_src
    ran = subprocess.run([sys.executable, str(ROOT / "scripts/build_tokens.py"), "--check"], capture_output=True, text=True,
                         cwd=ROOT, timeout=120)
    assert ran.returncode == 0, ("L5: tokens.css is stale", ran.stdout[-300:], ran.stderr[-300:])

    charts = json.loads(_read("docs/CONTRAST_CENSUS.json"))["charts"]
    assert charts["categorical"] == tok["charts"]["categorical"] and len(charts["categorical"]) == 6
    assert charts["dark"]["distinguishable"] is True and charts["light"]["distinguishable"] is True, charts
    for theme in ("dark", "light"):
        assert set(charts[theme]["least_delta_e"]) == {"none", "protan", "deutan", "tritan"}
        assert min(v["delta_e"] for v in charts[theme]["least_delta_e"].values()) >= tok["charts"]["delta_e_floor"]
    cf = _read("apps/workstation-superapp/src/components/ChartFrame.tsx")
    listed = re.search(r"export const CHART_CATEGORICAL = \[([^\]]+)\] as const;", cf).group(1)
    assert [s.strip(" '") for s in listed.split(",")] == tok["charts"]["categorical"]
    assert f"export const SIMULATED_DASH = '{tok['charts']['simulated_dash']}';" in cf
    #  CHANGED ON PURPOSE (G155, FU-3443): the simulation's chart of projected revenue is gone, since no prompt asks a
    #  model for a figure it cannot know; its page draws no chart
    assert "<ChartFrame" not in _code("apps/workstation-superapp/src/pages/synthesis/BusinessModelDashboard.tsx")
    for rel, basis in (("pages/synthesis/ReactorStudio.tsx", 'basis="entered"'),
                       ("components/organism/SwarmIntelligence.tsx", 'basis="measured"')):
        code = _code("apps/workstation-superapp/src/" + rel)
        frame = code[code.index("<ChartFrame"):code.index("</ChartFrame>")]
        assert basis in frame and "table={{" in frame, (rel, "a chart without its frame, basis or table")
        assert not re.search(r"#[0-9a-fA-F]{3,6}\b", frame), (rel, "a hex literal in the chart's code")
    _vitest("components/ChartFrame.w2408.test.tsx", tmp_path, 3)
