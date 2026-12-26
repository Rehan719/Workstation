"""G79 (wave 3, "Design 4") - one guard each (test_fu<id>_). Nothing here touches the network or flips a switch; the
rendered tests run where the frontend's runner is installed, and the browser check where a built SPA and Playwright are.

    FU-3029 (P11.9)  the phone's Output sheet, a non-modal dialog, holds Tab while focus is inside it
    FU-3032 (P11.10) a rendered Arabic or Urdu interface string carries the larger line height; English the base
    FU-2976 (P11.17) fill (a tint) and border roles for ok, warn, danger and info, and the second brand colour (accent-2)
    FU-2237 (P11.15) no text pair under its floor in either theme; a template's branches are read apart
    FU-2965 (P6.14)  the contrast census over the Phase 6 pages: every pair at its floor in both themes
    FU-2975 (P11.17, in part) lib/api.ts's class maps draw the semantic names
"""
from __future__ import annotations

import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "apps/workstation-superapp/src"
sys.path.insert(0, str(ROOT))


def _read(rel: str) -> str:
    return (ROOT / rel).read_bytes().decode("utf-8").replace("\r\n", "\n")


def _module(rel: str, name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _vitest(rel: str, tmp_path, n: int):
    """Run one rendered test file alone, as the spine's runner does; None where node or vitest is not installed."""
    sys.path.insert(0, str(ROOT / "integration_tests"))
    from test_mvp_spine import _m02_vitest
    cases = _m02_vitest(ROOT, rel, "", tmp_path)
    if cases is not None:
        assert len(cases) == n and set(cases.values()) == {"passed"}, (rel, cases)
    return cases


# ── FU-3029 (P11.9) ─────────────────────────────────────────────────────────────────────────────────────────────────
def test_fu3029_the_output_sheet_holds_tab_while_focus_is_inside_it(tmp_path):
    """P11.9's ACCEPT, 'tab never leaves an open dialog'. The Output sheet stays non-modal (review 1 of D03: the composer
    below it is usable), and holds Tab: the Dialog's holdTab moves focus in as the panel opens and cycles Tab and
    Shift+Tab inside it while focus is inside; a non-modal panel without it still lets Tab go (nothing else changed).
    L1 the Dialog: holdTab declared, the non-modal Tab branch gated on it, focus moved in on open;
    L2 the Shell: the Output sheet is modal={false} holdTab; the menu drawer stays modal;
    V1 the rendered test Shell.overlays.w2405 (7): focus in, six Tabs and three Shift+Tabs stay in, the composer
       outside still takes focus, Escape returns focus to Output."""
    dlg = _read("apps/workstation-superapp/src/components/ui/Dialog.tsx")
    assert "holdTab?: boolean;" in dlg and "holdTab = false," in dlg
    assert "if (e.key === 'Tab' && !modal && holdTab) { cycle(el, e); return; }" in dlg
    assert "if (holdTab) (focusables(el)[0] ?? el).focus();" in dlg
    assert "data-holds-tab={holdTab ? 'true' : undefined}" in dlg
    shell = _read("apps/workstation-superapp/src/components/layout/Shell.tsx")
    out = shell[shell.index('title="Output"'):]
    out = out[:out.index(">")]
    assert "modal={false}" in out and "holdTab" in out, ("L2: the Output sheet", out)
    menu = shell[shell.index('title="Menu"'):]
    assert "holdTab" not in menu[:menu.index(">")] and "modal={false}" not in menu[:menu.index(">")]
    test = _read("apps/workstation-superapp/src/components/layout/Shell.overlays.w2405.test.tsx")
    assert "expect(sheet.getAttribute('data-holds-tab')).toBe('true');" in test
    _vitest("components/layout/Shell.overlays.w2405.test.tsx", tmp_path, 7)


# ── FU-3032 (P11.10) ────────────────────────────────────────────────────────────────────────────────────────────────
def _browser_ready() -> str | None:
    """Why the browser check cannot run here, or None when it can (node, Playwright and a built SPA)."""
    node = shutil.which("node")
    if node is None:
        return "no node"
    if not (ROOT / "apps/workstation-superapp/dist/index.html").is_file():
        return "no built SPA (apps/workstation-superapp/dist)"
    probe = ("const fs = require('fs'); const p = process.env.CHROME_PATH || require('playwright').chromium.executablePath();"
             " process.exit(fs.existsSync(p) ? 0 : 3)")
    ran = subprocess.run([node, "-e", probe], cwd=ROOT, capture_output=True, text=True, timeout=60)
    return None if ran.returncode == 0 else "no Playwright browser (CHROME_PATH names one)"


def test_fu3032_a_rendered_arabic_interface_string_carries_the_larger_line_height(tmp_path):
    """P11.10's ACCEPT, 'a rendered Arabic interface string carries the larger line height'. jsdom computes no :lang
    cascade, so the check is a browser render (scripts/arabic_line_height_check.mjs: the built SPA served on 127.0.0.1
    by the script, Chromium, /api/ answered 404 in the page, every other host refused). G79's first render found most
    translated strings at their size's line height (1.35-1.65): index.css's :lang rule set only the body's.
    L1 index.css: the body's rule kept, and the size classes' line heights raised in Arabic and Urdu, except a text
       with a lang of its own (QEP's Qur'anic text carries lang="ar"), font-arabic, and an element stating its own
       leading-*;
    L2 the script: served on 127.0.0.1 only, the outside refused, no backend; refuses to pass without a built SPA;
    R1 where a built SPA and Playwright are present: the script passes (en: no string at 1.8, body 1.5; ar and ur: at
       least five translated strings, every one with no leading of its own at 1.8, dir=rtl)."""
    css = _read("apps/workstation-superapp/src/index.css")
    assert "html:lang(ar) body,\n  html:lang(ur) body {\n    line-height: 1.8;\n  }" in css
    rule = ('  html:lang(ar) body :not(body [lang], body [lang] *, .font-arabic, [class*="leading-"]),\n'
            '  html:lang(ur) body :not(body [lang], body [lang] *, .font-arabic, [class*="leading-"]) {\n'
            '    line-height: 1.8;\n  }')
    assert rule in css, "L1: the type scale's line heights are not raised in Arabic and Urdu"
    js = _read("scripts/arabic_line_height_check.mjs")
    for held in ("server.listen(0, '127.0.0.1', ok)", "if (u.hostname !== '127.0.0.1') return route.abort();",
                 "if (u.pathname.startsWith('/api/'))", "const LANGS = ['en', 'ar', 'ur'];", "const LARGER = 1.8;",
                 "if (el.closest('body [lang]')) continue;", "translated.length < 5", "examined nothing"):
        assert held in js, ("L2", held)
    assert not re.search(r"https?://(?!127\.0\.0\.1)", js.replace("http://127.0.0.1", "")), "L2: a host other than loopback"
    node = shutil.which("node")
    if node:
        ran = subprocess.run([node, "scripts/arabic_line_height_check.mjs", str(tmp_path / "no-dist")], cwd=ROOT,
                             capture_output=True, text=True, timeout=60)
        assert ran.returncode == 1 and "examined nothing" in ran.stderr, (ran.returncode, ran.stderr[-300:])
    why = _browser_ready()
    if why:
        pytest.skip(f"R1 not run here: {why}")
    ran = subprocess.run([node, "scripts/arabic_line_height_check.mjs"], cwd=ROOT, capture_output=True, text=True,
                         timeout=900, env=dict(os.environ))
    assert ran.returncode == 0, ("R1", ran.stdout[-800:], ran.stderr[-1500:])
    assert re.search(r"^ar: <html lang=ar dir=rtl>, body 1\.8, (\d+) translated strings with no line height of their "
                     r"own, \1 at 1\.8$", ran.stdout, re.M), ran.stdout
    assert "en: <html lang=en dir=ltr>, body 1.5," in ran.stdout and ", 0 at 1.8" in ran.stdout, ran.stdout


# ── FU-2976 (P11.17) ────────────────────────────────────────────────────────────────────────────────────────────────
def test_fu2976_status_and_second_brand_fills_and_borders_have_semantic_roles_at_their_floor():
    """FU-2976's ACCEPT: fill and border roles for ok, warn, danger and info and a role for the second brand colour,
    each at its floor in both themes in the contrast census, the table maps them, the codemod run again over every
    wave, WAVE_2's fall recorded at 80% or more.
    L1 the token file: ok, warn, danger, info take bg; accent-2 (highlight) text and bg; border-ok ... border-accent-2
       (and border-accent) take border; the table maps the status and brand names to them; tint_only at 20%;
    L2 the contrast census: each fill's own text on it at 5%, 10% and 20% at 4.5 or more in both themes;
    L3 the codemod: a tint is mapped, a solid or a 30% fill is left, a status border keeps its opacity, a hairline's
       rule is as it was; its dry run over every wave changes nothing;
    L4 the fall: WAVE_2 at 80% or more from its base, the record equal to the appearance census now."""
    tok = json.loads(_read("docs/DESIGN_TOKENS.json"))
    sem, roles = tok["semantic"], tok["roles"]
    for n in ("ok", "warn", "danger", "info"):
        assert sem[n]["roles"] == ["text", "bg"], ("L1", n)
    assert sem["accent-2"]["dark"] == sem["accent-2"]["light"] == "highlight" and sem["accent-2"]["roles"] == ["text", "bg"]
    for n, ref in (("ok", "emerald-400"), ("warn", "amber-400"), ("danger", "vital"), ("info", "sky-300"),
                   ("accent", "aura"), ("accent-2", "highlight")):
        b = sem[f"border-{n}"]
        assert b["roles"] == ["border"] and b["dark"] == b["light"] == ref, ("L1", n)
    assert roles["bg"]["emerald-500"] == "ok" and roles["bg"]["amber-500"] == "warn" and roles["bg"]["vital"] == "danger"
    assert roles["bg"]["sky-500"] == "info" and roles["bg"]["highlight"] == "accent-2"
    assert roles["border"]["aura"] == "accent" and roles["border"]["highlight"] == "accent-2"
    assert roles["border"]["amber-500"] == "warn" and roles["text"]["highlight"] == "accent-2"
    assert roles["tint_only"]["max_alpha"] == 20 and set(roles["tint_only"]["names"]) == {
        "ok", "warn", "danger", "info", "accent-2"}
    css = _read("apps/workstation-superapp/src/styles/tokens.css")
    assert "--ws-border-warn: var(--ws-amber-400);" in css and "--ws-accent-2-text: var(--ws-highlight-text);" in css

    cc = json.loads(_read("docs/CONTRAST_CENSUS.json"))
    for theme in ("dark", "light"):
        got = {(s["fg"], s["on"]): s for s in cc[theme]["semantic"]}
        for n in ("ok", "warn", "danger", "info", "accent-2"):
            for a in (5, 10, 20):
                s = got[(n, f"{n}/{a}")]
                assert s["meets_floor"] is True and s["ratio"] >= 4.5, ("L2", theme, s)
            for surface in ("canvas", "surface", "surface-raised"):
                assert got[(n, surface)]["meets_floor"] is True, ("L2", theme, n, surface)

    cm = _module("scripts/token_codemod.py", "_g79_token_codemod")
    rx = cm._colour_rx(roles)
    assert cm.rewrite('"bg-emerald-500/10 text-emerald-400 border border-amber-500/30"', roles, rx) == (
        '"bg-ok/10 text-ok border border-warn/30"')
    assert cm.rewrite('"bg-emerald-500 text-white"', roles, rx) == '"bg-emerald-500 text-ink"'       # a solid fill left
    assert cm.rewrite('"bg-highlight/30 border-aura/40"', roles, rx) == '"bg-highlight/30 border-accent/40"'
    assert cm.rewrite('"bg-highlight/20 text-highlight"', roles, rx) == '"bg-accent-2/20 text-accent-2"'
    assert cm.rewrite('"border-white/5 border-slate-800"', roles, rx) == '"border-white/5 border-subtle"'
    ran = subprocess.run([sys.executable, str(ROOT / "scripts/token_codemod.py"), "--check", "--quiet"],
                         capture_output=True, text=True, cwd=ROOT, timeout=900)
    assert ran.returncode == 0 and "would change: 0 literals" in ran.stdout, ran.stdout[-400:]

    palette = set(tok["names"]) - {"surface"}
    now = {f["path"]: f for f in json.loads(_read("docs/APPEARANCE_CENSUS.json"))["files"]}
    rec = roles["measured_g31"]["waves"]["2"]
    after = sum(n for p in cm.WAVE_2 for name, by in now[cm._path(p).relative_to(ROOT).as_posix()]["names"].items()
                if name in palette for n in by.values())
    assert after == rec["after_uses"] and after <= 0.2 * rec["base_uses"], ("L4", after, rec)


# ── FU-2237 (P11.15) ────────────────────────────────────────────────────────────────────────────────────────────────
def test_fu2237_no_text_pair_under_its_floor_and_a_templates_branches_are_read_apart():
    """FU-2237's ACCEPT: each page draws text that clears its floor on what it sits on, and the contrast census written
    with no unregistered failure. Most of the row's pairs were a template's branches read together (a chip's
    'bg-accent text-accent-ink' branch beside its 'text-ink-muted' branch): the appearance census now reads each
    branch apart and still never misses a pair; the five real pairs (light text on a solid status fill) are mended.
    L1 drawn_lists: a ternary's and an &&'s strings are alternatives with the static text; a joined interpolation
       (+, a comma, an array) is read whole, as before; a planted page's cross-branch pair is not listed, a real one is;
    L2 the census written over the tree: no pair under its floor in either theme (none to register);
    L3 the mended pages draw the accent's ink on a solid red, green, sky or violet fill, never the body ink."""
    ac = _module("scripts/appearance_census.py", "_g79_appearance_census")
    tmpl = "`px-2 ${on ? 'bg-accent text-accent-ink' : 'text-ink-muted'} ${busy && 'opacity-50'}`"
    lists = ac.drawn_lists(tmpl)
    assert any("bg-accent text-accent-ink" in x for x in lists) and any("text-ink-muted" in x for x in lists)
    assert not any("bg-accent" in x and "text-ink-muted" in x for x in lists), lists
    joined = ac.drawn_lists("`a ${cls + ' text-white'} bg-x`")
    assert len(joined) == 1 and "text-white" in joined[0] and "bg-x" in joined[0], joined
    assert ac.drawn_lists("'bg-a text-b'") == ["'bg-a text-b'"]
    tok = ac.load_tokens(ROOT)
    page = ("export const A = () => <p className={`p-2 ${on ? 'bg-accent text-accent-ink' : 'text-ink-muted'}`}>a</p>;\n"
            "export const B = () => <p className=\"bg-accent text-ink-muted\">b</p>;\n")
    pairs = {(f, b) for f, b, _l, _n in ac.measure_file(page, tok)["pairs"]}
    assert ("accent-ink", "accent") in pairs and ("ink-muted", "accent") in pairs, pairs
    page_a = page.split("\n")[0]
    assert ("ink-muted", "accent") not in {(f, b) for f, b, _l, _n in ac.measure_file(page_a, tok)["pairs"]}

    cc = json.loads(_read("docs/CONTRAST_CENSUS.json"))
    for theme in ("dark", "light"):
        assert cc[theme]["computed"] is True and cc[theme]["failing_count"] == 0, ("L2", theme, cc[theme]["failing"][:3])
    cc_now = _module("scripts/contrast_census.py", "_g79_contrast_census").measure(ROOT)
    for theme in ("dark", "light"):
        assert cc_now[theme]["failing_count"] == 0, ("L2: the tree now", theme, cc_now[theme]["failing"][:3])

    for rel, need in (("pages/create/CreatorStudio.tsx", "bg-vital text-accent-ink"),
                      ("pages/developers/DigitalReactor.tsx", "'bg-vital text-accent-ink'"),
                      ("pages/developers/Factory.tsx", "bg-vital text-accent-ink"),
                      ("pages/domains/CareHub.tsx", "bg-vital text-accent-ink"),
                      ("pages/governance/GovernanceHub.tsx", "bg-emerald-500 text-accent-ink"),
                      ("pages/organism/HeartbeatMonitor.tsx", "bg-emerald-500 text-accent-ink"),
                      ("pages/children/ChildMode.tsx", "bg-info text-accent-ink"),
                      ("pages/SolutionsPlatform.tsx", "'bg-violet-400 text-accent-ink")):
        body = _read(f"apps/workstation-superapp/src/{rel}")
        assert need in body, ("L3", rel)
        assert not re.search(r"bg-(?:vital|emerald-[56]00|sky-600|violet-500) text-ink(?![\w-])", body), ("L3", rel)


# ── FU-2965 (P6.14) ─────────────────────────────────────────────────────────────────────────────────────────────────
def test_fu2965_the_contrast_census_over_the_phase_6_pages_finds_every_pair_at_its_floor():
    """The 13 Dec ruling (b): G31's token and contrast census re-run over the P6 pages after G31 and G62. P6_FILES are
    the component and page files the Phase 6 rounds (G46-G57) wrote; each pair drawn in them is measured in both themes.
    L1 the leg: P6_FILES names the Phase 6 surfaces (the QEP boards, events, Ask a Scholar, the guardian's panel, the
       child's mode, live teaching, the trust's books, Describe), every file exists and is in the census;
    L2 the census written and the tree now: every pair at or over its floor in both themes, pairs measured in each."""
    cc_mod = _module("scripts/contrast_census.py", "_g79_contrast_census_p6")
    files = cc_mod.P6_FILES
    assert len(files) >= 40 and len(set(files)) == len(files)
    for named in ("components/qep/Boards.tsx", "components/qep/Events.tsx", "components/qep/AskAScholar.tsx",
                  "components/GuardianPanel.tsx", "pages/children/ChildMode.tsx", "components/qep/TeachingSession.tsx",
                  "components/QepBooks.tsx", "components/DescribeMedia.tsx", "components/qep/Worship.tsx"):
        assert f"apps/workstation-superapp/src/{named}" in files, ("L1", named)
    assert all((ROOT / f).is_file() for f in files)
    for leg in (json.loads(_read("docs/CONTRAST_CENSUS.json"))["p6"], cc_mod.measure(ROOT)["p6"]):
        assert leg["missing"] == [] and leg["files"] == len(files)
        for theme in ("dark", "light"):
            assert leg[theme]["pairs_measured"] > 40 and leg[theme]["under_floor"] == [], ("L2", theme, leg[theme])
        assert leg["every_pair_meets_its_floor"] is True


# ── FU-2975 (P11.17, in part) ───────────────────────────────────────────────────────────────────────────────────────
def test_fu2975_the_class_maps_draw_the_semantic_names():
    """FU-2975's lib/api.ts clause: its provenance, compliance and gate maps draw the semantic names. Its guards read the
    semantic names (W460: green, ok, only for a pass; R1.0: the gate's pass neutral, never ok); the file is run with
    the waves (MAPS) and is no longer SKIPPED; its dry run changes nothing and skips nothing."""
    cm = _module("scripts/token_codemod.py", "_g79_token_codemod_maps")
    assert cm.MAPS == ("lib/api.ts",) and "lib/api.ts" not in cm.SKIPPED
    roles = cm.table()
    _raw, _out, changes, skips = cm.plan("lib/api.ts", roles, cm._colour_rx(roles), cm.guard_strings(),
                                         cm.pinned_lines(), cm.tested_classes())
    assert changes == [] and skips == [], (changes[:3], skips[:3])
    api = _read("apps/workstation-superapp/src/lib/api.ts")
    assert "overall === 'pass' ? 'bg-ok/15 text-ok' : 'bg-surface-raised text-ink-muted'" in api
    left = re.findall(r"(?:text|bg|border)-(?:slate|emerald|amber|green|red|rose|vital|sky|aura|highlight)[\w/-]*", api)
    #  the gate's neutral pass keeps its own fill: slate-700 has no semantic fill (a hairline's name as a background)
    assert left == ["bg-slate-700/40"], ("a palette name is left in the maps", left)


# ── review of G79: the lift counts the shared Card's fill ──────────────────────────────────────────────────────────
def test_g79r_the_lift_names_clear_4_5_on_the_shared_cards_fill_as_the_appearance_smoke_measures_them():
    """Review of G79: on G79's build the appearance smoke measured dark slate-600 text at 4.3 and 4.42 on
    /religion?tab=qep (QEPStudio's text-slate-600 inside the shared Card, and inside a card in a card): the lift rule
    counted only the backgrounds a page's own class list names, and the Card's fill lives in packages/ui.
    L1 the rule reads the Card's fill from its source (bg-slate-900/40) and the token file holds the rule's fixed point;
    L2 every lift name drawn as text clears 4.5 in both themes on the canvas, on the Card over it and on a card inside
       a card (the two surfaces the smoke measured under 4.5), and (review of G144) on the four semantic surfaces;
    L3 the smoke's floor is 4.5 for body text, and the Spine's browser job runs it on every run, never advisory (any
       page under 4.5 fails the job)."""
    cc = _module("scripts/contrast_census.py", "_g79r_contrast_census")
    card = cc.card_fill()
    assert card == "slate-900/40", ("L1", card)
    tok = json.loads(_read("docs/DESIGN_TOKENS.json"))
    names = tok["names"]
    got = cc.propose(tok, json.loads(_read("docs/APPEARANCE_CENSUS.json")))["lift"]
    for theme in ("dark", "light"):
        pal = cc.Palette(tok, theme)
        once = cc.composite(*pal.rgb(card), pal.canvas)
        twice = cc.composite(*pal.rgb(card), once)
        for name in cc.LIFT:
            val = cc.text_value(names[name], theme)
            assert got[theme][name] == val, ("L1: the token file is the rule's fixed point", theme, name, val)
            #  review of G144: and on every semantic surface, whether a pair names it or not (4.33 on the page finder's)
            on = [(s_, cc.composite(*pal.rgb(s_), pal.canvas)) for s_ in cc.SURFACES]
            for where, s in (("canvas", pal.canvas), ("card", once), ("card in a card", twice), *on):
                r = cc.contrast_ratio(cc.rgb_of(val), s)
                assert r >= 4.5, ("L2", theme, name, where, round(r, 2))
    smoke = _read("scripts/appearance_smoke.mjs")
    assert "const floor = size >= 24 || (size >= 18.66 && bold) ? 3 : 4.5;" in smoke, "L3"
    spine = _read(".github/workflows/spine.yml")
    step = spine[spine.index("- name: Appearance checks"):]
    step = step[:step.index("run: node scripts/appearance_smoke.mjs")]
    assert "continue-on-error" not in step, ("L3", step)
