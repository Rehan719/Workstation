r"""W2400 (P11.3) - THE CONTRAST CENSUS: the ratio of every text colour on every background the tree draws, per theme.
W2402 (P11.5, merged round D02) - both themes, the text role resolved as the frontend draws it, the failures that remain
each named by a registered row, and the values the token file's light theme and dark lift were fixed from.

    python scripts/contrast_census.py             # compute and print the failing pairs, per theme
    python scripts/contrast_census.py --write     # write docs/CONTRAST_CENSUS.json (never edit it by hand)
    python scripts/contrast_census.py --propose   # print the values the rules below compute for the token file (it
                                                  # writes nothing: the values are fixed in docs/DESIGN_TOKENS.json)

Standard library only (node is needed for --propose alone: it reads Tailwind's own palette). The formula is
lib/highContrast.ts's contrastRatio exactly (relative luminance with the 0.04045 threshold, (L1 + 0.05) / (L2 + 0.05),
the lighter over the darker); src/styles/tokens.test.ts computes five pairs both ways. The pairs are the ones
scripts/appearance_census.py saw written together in one class list (a text colour and a background colour), and the
semantic pairs of docs/DESIGN_TOKENS.json. An opacity modifier is composited: a background with one over the theme's
canvas, then a text colour with one over that background. Floors: 4.5 for text, 3 for large text (text-2xl and up, or
text-xl in bold), the focus ring and border-strong. This states ratios and floors; it makes no claim about any standard.

THE TEXT ROLE (W2402). A `text-<name>` class draws the name's `text` value for the theme where the token file gives one
(the name's split: its backgrounds, borders and fills keep the name's own value), and an opacity modifier on it draws
no less than the name's `alpha_floor` for the theme where one is given (tailwind.config.js draws both the same way).

A FAILING PAIR IS REGISTERED when an open row of docs/FOLLOWUPS.json that names this file among its files says the pair
in its text as `<theme>: <text> on <bg>` (the census then lists the row's title beside the pair); the guard of W2402
holds that no failing text pair is unregistered in either theme.

THE PROPOSAL RULES (--propose), each a computation over the token file and the pairs the census saw drawn:
  - THE LIFT (each theme): slate-500, slate-600 and slate-700 as text move along the line from the name's own value
    toward slate-400's text value, in 64 steps, to the first point that clears 4.5 on the canvas and on every neutral
    surface (slate, sovereign, surface, black, white at 10% or less) and every tint (a background at 30% or less) the
    census pairs the name with as text, and (review of G144) the four semantic surfaces, paired or not (a text on a
    parent's surface is in no pair), and (review of G79) the shared Card's fill over the canvas once and twice,
    a card inside a card (packages/ui's Card, read from its source: a class list the pairs never see); then the
    hierarchy is kept (slate-700's text value never brighter than slate-600's, nor slate-600's than slate-500's).
  - THE ALPHA FLOOR (each theme): a name drawn as text with an opacity draws at no less than the least opacity, in
    steps of 0.05, at which each such use clears 4.5 on the canvas and on each neutral surface or tint (a background at
    30% or less) it is paired with; a surface its full value fails is left to its registered row.
  - A CHROMATIC NAME IN LIGHT: drawn as text, the lightest shade of its own hue, from the shade mirrored about 500
    (a 300 looks for 700 and darker), that clears 4.5 on the light canvas, surface and raised surface and on every
    tint the census pairs it with; never drawn as text, the mirrored shade. A value the token file fixes otherwise (the
    brand names and the status names, from the design census's computed Part B) is listed as such.
  - A LIGHT TEXT SPLIT: a name drawn as text whose light value fails on those surfaces and tints gets a text value of
    its own, its value moved toward the ink in 32 steps to the first that clears (its fills and borders keep the value).
    The names drawn as text on a fill (sovereign, black, white, slate-800 to -950) keep the token file's text value.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = "docs/CONTRAST_CENSUS.json"
REGISTER = "docs/FOLLOWUPS.json"
FLOORS = {"text": 4.5, "large_text": 3.0, "focus": 3.0, "border_strong": 3.0}
THEMES = ("dark", "light")
SURFACES = ("canvas", "surface", "surface-raised", "overlay")
LIFT = ("slate-500", "slate-600", "slate-700")
LIFT_TOWARD = "slate-400"
#  names drawn as text on a fill (a light text on an accent or a status colour): their light text value is the token
#  file's, by the brief (sovereign as text on an accent fill reads #FFFFFF in light), not this file's surfaces rule
LIGHT_ON_FILLS = ("sovereign", "black", "white", "slate-800", "slate-900", "slate-950")
SHADES = ("50", "100", "200", "300", "400", "500", "600", "700", "800", "900", "950")


def _channel(c: float) -> float:
    c = c / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(rgb) -> float:
    r, g, b = (_channel(float(x)) for x in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def rgb_of(hex_value: str) -> tuple:
    h = hex_value.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i: i + 2], 16) for i in (0, 2, 4))


def hex_of(rgb) -> str:
    return "#" + "".join(f"{round(x):02x}" for x in rgb)


def contrast_ratio(a, b) -> float:
    """lib/highContrast.ts's contrastRatio: a and b are '#rrggbb' strings or (r, g, b) channels."""
    la, lb = (luminance(rgb_of(x) if isinstance(x, str) else x) for x in (a, b))
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def composite(fg, alpha: float, bg) -> tuple:
    return tuple(f * alpha + b * (1 - alpha) for f, b in zip(fg, bg))


def text_value(spec: dict, theme: str) -> str | None:
    """The value a text-<name> class draws in a theme: the name's text split where it has one, else its own value."""
    return ((spec.get("text") or {}).get(theme)) or spec.get(theme)


def alpha_floor(spec: dict, theme: str) -> float:
    return float(((spec.get("text") or {}).get("alpha_floor") or {}).get(theme) or 0.0)


class Palette:
    """A theme's colours: a token name, a semantic name, or either with an opacity (`white/40`)."""

    def __init__(self, tokens: dict, theme: str):
        self.tokens, self.theme = tokens, theme
        self.canvas = self.rgb("canvas")[0]

    def rgb(self, key: str, role: str = "bg"):
        name, _, a = key.partition("/")
        alpha = float(a) / 100 if a else 1.0
        sem = (self.tokens.get("semantic") or {}).get(name)
        if sem is not None and name not in (self.tokens.get("names") or {}):
            alpha *= sem.get("alpha", 1.0)
            name = sem[self.theme]
            #  a semantic utility draws its name's own value (tailwind.config.js); W2408 (merged round G12, D06): as
            #  text, a semantic text utility draws its name's text value (build_tokens.py's --ws-<name>-text)
            role = "text" if role == "text" and "text" in (sem.get("roles") or []) else "bg"
        spec = self.tokens["names"].get(name) or {}
        value = text_value(spec, self.theme) if role == "text" else spec.get(self.theme)
        if not value:
            raise KeyError(f"{key}: no {self.theme} value")
        if role == "text" and alpha < 1.0:
            alpha = max(alpha, alpha_floor(spec, self.theme))
        return rgb_of(value), alpha

    def on(self, fg_key: str, bg_key: str | None) -> float:
        if bg_key is None:
            bg = self.canvas
        else:
            b, ba = self.rgb(bg_key)
            bg = composite(b, ba, self.canvas)
        f, fa = self.rgb(fg_key, "text")
        return contrast_ratio(composite(f, fa, bg), bg)


def semantic_pairs(tokens: dict) -> list[tuple]:
    """(fg, bg, floor name): each semantic text colour on each surface, the accent's ink on the accent, and the focus
    ring and border-strong on each surface."""
    sem = tokens.get("semantic") or {}
    out = []
    for name, spec in sorted(sem.items()):
        if "text" in (spec.get("roles") or []) and name not in ("accent-ink",):
            out += [(name, s, "text") for s in SURFACES if s in sem]
    if "accent-ink" in sem and "accent" in sem:
        out.append(("accent-ink", "accent", "text"))
    #  G79 (FU-2976) - a status or second-brand fill is a tint (roles.tint_only): its own text on it at 5%, 10% and at
    #  the most the codemod maps (20%: at 30% the light theme's ok, warn, danger, info and accent-2 fall under 4.5), so
    #  each fill role is measured at its floor in both themes
    tint = (tokens.get("roles") or {}).get("tint_only") or {}
    for name in tint.get("names") or ():
        if name in sem and "bg" in (sem[name].get("roles") or []) and "text" in (sem[name].get("roles") or []):
            out += [(name, f"{name}/{a}", "text") for a in sorted({5, 10, int(tint.get("max_alpha", 20))})]
    for name, floor in (("focus", "focus"), ("border-strong", "border_strong")):
        if name in sem:
            out += [(name, s, floor) for s in SURFACES if s in sem]
    return out


def registered(root: pathlib.Path) -> dict:
    """{'<theme>: <text> on <bg>': row title} for every open row that names this census among its files."""
    path = root / REGISTER
    if not path.is_file():
        return {}
    out = {}
    for r in json.loads(path.read_text(encoding="utf-8")).get("items") or []:
        if not isinstance(r, dict) or r.get("status") != "open" or OUT not in (r.get("files") or []):
            continue
        said = f"{r.get('title', '')} {r.get('why', '')}"
        for m in re.finditer(r"`((?:dark|light): [a-z0-9-]+(?:/\d+)? on [a-z0-9-]+(?:/\d+)?)`", said):
            out.setdefault(m.group(1), r.get("title"))
    return out


def _pairs(census: dict):
    pairs: dict[tuple, dict] = {}
    text_uses: dict[str, int] = {}
    for f in census["files"]:
        for fg, bg, large, n in f.get("pairs") or []:
            e = pairs.setdefault((fg, bg, bool(large)), {"uses": 0, "files": set()})
            e["uses"] += n
            e["files"].add(f["path"])
        for key, n in (f.get("text_colours") or {}).items():
            text_uses[key] = text_uses.get(key, 0) + n
    return pairs, text_uses


def compute(tokens: dict, census: dict, rows: dict | None = None) -> dict:
    pairs, text_uses = _pairs(census)
    rows = rows or {}
    doc = {}
    for theme in THEMES:
        has = all((v or {}).get(theme) for v in tokens["names"].values())
        if not has:
            doc[theme] = {"computed": False,
                          "said": f"not computed: the token file holds no {theme} value for every name yet (P11.5, W2402)"}
            continue
        pal = Palette(tokens, theme)
        failing, passing = [], 0
        for (fg, bg, large), e in sorted(pairs.items()):
            floor = FLOORS["large_text" if large else "text"]
            ratio = pal.on(fg, bg)
            if ratio < floor:
                failing.append({"text": fg, "bg": bg, "large": large, "ratio": round(ratio, 2), "floor": floor,
                                "uses": e["uses"], "files": sorted(e["files"]),
                                "registered_by": rows.get(f"{theme}: {fg} on {bg}")})
            else:
                passing += 1
        failing.sort(key=lambda r: (-r["uses"], r["text"], r["bg"]))
        sem = []
        for fg, bg, floor_name in semantic_pairs(tokens):
            ratio = pal.on(fg, bg)
            sem.append({"fg": fg, "on": bg, "ratio": round(ratio, 2), "floor": FLOORS[floor_name],
                        "meets_floor": ratio >= FLOORS[floor_name]})
        under = {k: n for k, n in sorted(text_uses.items()) if pal.on(k, None) < FLOORS["text"]}
        doc[theme] = {
            "computed": True,
            "failing": failing,
            "failing_count": len(failing),
            "unregistered_count": sum(1 for r in failing if not r["registered_by"]),
            "passing_count": passing,
            "semantic": sem,
            "text_uses_under_text_floor_on_canvas": {"total": sum(under.values()),
                                                     "by_colour": dict(sorted(under.items(), key=lambda kv: -kv[1]))},
        }
    return doc


# ── W2408 (merged round G12, D06; P11.16 clause 1) - THE CHARTS LEG: the categorical colours under colour-vision deficiency
#  The three dichromacies are simulated by Machado, Oliveira and Fernandes' matrices at full severity (2009), applied to
#  linear RGB; two colours are told apart by their CIE76 distance in CIELAB (D65), and each colour is a graphic on the
#  canvas, at 3:1 or more. A simulation states a computed distance, nothing about any person's sight.
CVD = {
    "none": ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),
    "protan": ((0.152286, 1.052583, -0.204868), (0.114503, 0.786281, 0.099216), (-0.003882, -0.048116, 1.051998)),
    "deutan": ((0.367322, 0.860646, -0.227968), (0.280085, 0.672501, 0.047413), (-0.011820, 0.042940, 0.968881)),
    "tritan": ((1.255528, -0.076749, -0.178779), (-0.078411, 0.930809, 0.147602), (0.004733, 0.691367, 0.303900)),
}


def _lab(linear) -> tuple:
    r, g, b = linear
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
    f = lambda t: t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116   # noqa: E731
    return (116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z)))


def simulate(hex_value: str, kind: str) -> tuple:
    """The colour as the simulation draws it, in CIELAB."""
    lin = [_channel(c) for c in rgb_of(hex_value)]
    m = CVD[kind]
    return _lab(tuple(max(0.0, min(1.0, sum(m[i][j] * lin[j] for j in range(3)))) for i in range(3)))


def charts(tokens: dict) -> dict:
    """The charts leg: for each theme and simulation, the least distance between two categorical colours (and the pair),
    and each colour's ratio on the canvas; distinguishable when every least distance and ratio clears its floor."""
    spec = tokens.get("charts") or {}
    names = list(spec.get("categorical") or [])
    floor_e, floor_g = spec.get("delta_e_floor", 12), spec.get("graphic_floor", 3.0)
    out = {"categorical": names, "delta_e_floor": floor_e, "graphic_floor": floor_g}
    for theme in THEMES:
        canvas = tokens["names"]["sovereign"][theme]
        vals = {n: tokens["names"][n][theme] for n in names}
        least = {}
        for kind in CVD:
            labs = {n: simulate(v, kind) for n, v in vals.items()}
            best = None
            for i, a in enumerate(names):
                for b in names[i + 1:]:
                    dist = sum((p - q) ** 2 for p, q in zip(labs[a], labs[b])) ** 0.5
                    if best is None or dist < best[0]:
                        best = (dist, a, b)
            least[kind] = {"delta_e": round(best[0], 1) if best else None, "pair": list(best[1:]) if best else []}
        on = {n: round(contrast_ratio(rgb_of(v), rgb_of(canvas)), 2) for n, v in vals.items()}
        out[theme] = {"least_delta_e": least, "on_canvas": on,
                      "distinguishable": len(names) == 6 and all(v["delta_e"] is not None and v["delta_e"] >= floor_e
                                                                  for v in least.values())
                      and all(r >= floor_g for r in on.values())}
    return out


# ── merged round G22 (W3319, AP-20; P17.19) - THE A2UI LEG: every catalogue component's pairs, both themes
#  agentic_core/interop/a2ui/rules.json names, for each component of the catalogue, the text pairs its primitive draws
#  (a semantic text name on a semantic surface, large or not); an interactive component adds the focus ring on the
#  surfaces it sits on, and a field its edge (border-strong). Each is measured in each theme by Palette.on, as the
#  semantic pairs are. A component that draws no text (a row, a divider, an image) has no text leg and says so.
A2UI_RULES = "agentic_core/interop/a2ui/rules.json"
A2UI_ON = ("surface", "surface-raised")


def a2ui_leg(tokens: dict, root: pathlib.Path = ROOT) -> dict:
    spec = json.loads((root / A2UI_RULES).read_text(encoding="utf-8"))
    comps = {}
    ok = True
    for name, c in sorted(spec["components"].items()):
        legs = [(fg, bg, FLOORS["large_text" if large else "text"], "text") for fg, bg, large in c.get("draws") or []]
        if c.get("interactive"):
            legs += [("focus", s, FLOORS["focus"], "focus") for s in A2UI_ON]
        if c.get("edge"):
            legs += [("border-strong", s, FLOORS["border_strong"], "edge") for s in A2UI_ON]
        out = {"legs": len(legs)}
        if not legs:
            out["said"] = "draws no text, focus ring or edge of its own: nothing to measure"
        for theme in THEMES:
            pal = Palette(tokens, theme)
            rows = []
            for fg, bg, floor, kind in legs:
                ratio = pal.on(fg, bg)
                rows.append({"fg": fg, "on": bg, "kind": kind, "ratio": round(ratio, 2), "floor": floor,
                             "meets_floor": ratio >= floor})
                ok = ok and ratio >= floor
            out[theme] = rows
        comps[name] = out
    return {"about": ("W3319: each A2UI catalogue component's text pairs, focus ring and field edge, measured in both "
                      "themes from rules.json's draws; it states ratios and floors and nothing more"),
            "components": comps, "every_leg_meets_its_floor": ok}


# ── G79 (FU-2965; the 13 Dec ruling (b), P6.14) - THE PHASE 6 LEG: G31's census re-run over the Phase 6 pages
#  The pages are the .tsx files the Phase 6 rounds wrote (G46-G57's merged-round commits, read from git once, at G79:
#  every component and page file each commit added or changed, tests and lib/i18n.tsx left out). Each pair the
#  appearance census saw drawn in them is measured in both themes, as compute() does; a pair under its floor is listed
#  with its file, and the leg passes only with none.
P6_FILES = (
    "apps/workstation-superapp/src/components/ChildCodeSignIn.tsx",
    "apps/workstation-superapp/src/components/DescribeMedia.tsx",
    "apps/workstation-superapp/src/components/GuardianPanel.tsx",
    "apps/workstation-superapp/src/components/HearYourself.tsx",
    "apps/workstation-superapp/src/components/QEPFlagshipFeatures.tsx",
    "apps/workstation-superapp/src/components/QEPStudio.tsx",
    "apps/workstation-superapp/src/components/QepBooks.tsx",
    "apps/workstation-superapp/src/components/QepDonorStatement.tsx",
    "apps/workstation-superapp/src/components/QepGovernance.tsx",
    "apps/workstation-superapp/src/components/StatedSettings.tsx",
    "apps/workstation-superapp/src/components/immersive/HistoricalSettings.tsx",
    "apps/workstation-superapp/src/components/immersive/Scene.tsx",
    "apps/workstation-superapp/src/components/immersive/SceneTextEquivalent.tsx",
    "apps/workstation-superapp/src/components/live/ScreenShare.tsx",
    "apps/workstation-superapp/src/components/live/Whiteboard.tsx",
    "apps/workstation-superapp/src/components/org/LiveMeeting.tsx",
    "apps/workstation-superapp/src/components/qep/AiLabel.tsx",
    "apps/workstation-superapp/src/components/qep/AskAScholar.tsx",
    "apps/workstation-superapp/src/components/qep/AskAScholarAI.tsx",
    "apps/workstation-superapp/src/components/qep/Boards.tsx",
    "apps/workstation-superapp/src/components/qep/CircleCoursework.tsx",
    "apps/workstation-superapp/src/components/qep/CirclePanel.tsx",
    "apps/workstation-superapp/src/components/qep/CircleTeaching.tsx",
    "apps/workstation-superapp/src/components/qep/CommunityLinks.tsx",
    "apps/workstation-superapp/src/components/qep/Competitions.tsx",
    "apps/workstation-superapp/src/components/qep/Events.tsx",
    "apps/workstation-superapp/src/components/qep/IdentityRecords.tsx",
    "apps/workstation-superapp/src/components/qep/LessonPlayer.tsx",
    "apps/workstation-superapp/src/components/qep/ModerationQueue.tsx",
    "apps/workstation-superapp/src/components/qep/OfflinePackOffer.tsx",
    "apps/workstation-superapp/src/components/qep/RecitationScoring.tsx",
    "apps/workstation-superapp/src/components/qep/Reflection.tsx",
    "apps/workstation-superapp/src/components/qep/ScholarReviewPanel.tsx",
    "apps/workstation-superapp/src/components/qep/TeachingSession.tsx",
    "apps/workstation-superapp/src/components/qep/Worship.tsx",
    "apps/workstation-superapp/src/pages/CEOChat.tsx",
    "apps/workstation-superapp/src/pages/Login.tsx",
    "apps/workstation-superapp/src/pages/Settings.tsx",
    "apps/workstation-superapp/src/pages/children/ChildMode.tsx",
    "apps/workstation-superapp/src/pages/developers/ForgePipeline.tsx",
    "apps/workstation-superapp/src/pages/domains/QEPReligionHub.tsx",
    "apps/workstation-superapp/src/pages/qep/AdminConsole.tsx",
    "apps/workstation-superapp/src/pages/synthesis/GenesisJourney.tsx",
)


def p6_leg(tokens: dict, census: dict) -> dict:
    by_path = {f["path"]: f for f in census["files"]}
    out = {"about": ("G79 (FU-2965): the contrast census over the Phase 6 pages (P6_FILES: the files the Phase 6 "
                     "rounds wrote), every pair in both themes; it states ratios and floors and nothing more"),
           "files": len(P6_FILES), "missing": sorted(f for f in P6_FILES if f not in by_path)}
    ok = not out["missing"]
    for theme in THEMES:
        pal = Palette(tokens, theme)
        under, measured = [], 0
        for rel in P6_FILES:
            for fg, bg, large, n in (by_path.get(rel) or {}).get("pairs") or []:
                floor = FLOORS["large_text" if large else "text"]
                ratio = pal.on(fg, bg)
                measured += 1
                if ratio < floor:
                    under.append({"file": rel, "text": fg, "bg": bg, "ratio": round(ratio, 2), "floor": floor})
        out[theme] = {"pairs_measured": measured, "under_floor": under}
        ok = ok and not under and measured > 0
    out["every_pair_meets_its_floor"] = ok
    return out


def measure(root: pathlib.Path = ROOT, census: dict | None = None, tokens: dict | None = None) -> dict:
    sys.path.insert(0, str(root / "scripts"))
    import appearance_census
    tokens = appearance_census.load_tokens(root) if tokens is None else tokens
    census = appearance_census.measure(root, tokens=tokens, pinned=False) if census is None else census
    return {
        "about": ("W2400 (P11.3), W2402 (P11.5) - written by scripts/contrast_census.py --write, never by hand. Ratios by "
                  "lib/highContrast.ts's formula over the pairs the appearance census saw drawn and the semantic pairs, "
                  "per theme; an opacity is composited over the theme's canvas; a text class draws its name's text "
                  "value and opacity floor where the token file gives them. A failing pair is registered when an open "
                  "row naming this file says it. It states ratios and floors and nothing more."),
        "floors": FLOORS,
        **compute(tokens, census, registered(root)),
        "charts": charts(tokens),
        "a2ui": a2ui_leg(tokens, root),
        "p6": p6_leg(tokens, census),
    }


# ── the proposal: what the rules compute for the token file (printed; the token file is where values are fixed) ─────
NEUTRAL_NAMES = ("sovereign", "surface", "black")


def _neutral(bg: str | None) -> bool:
    if bg is None:
        return True
    name, _, a = bg.partition("/")
    return name in NEUTRAL_NAMES or name.startswith("slate-") or (name == "white" and a != "" and int(a) <= 10)


def _tint(bg: str | None) -> bool:
    return bg is not None and "/" in bg and int(bg.split("/")[1]) <= 30


def _mix(a: tuple, b: tuple, t: float) -> tuple:
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


CARD_SOURCE = "packages/ui/src/index.tsx"


def card_fill() -> str | None:
    """Review of G79 - the shared Card's background (`bg-<name>/<alpha>` in its class list, read from its source), which
    the lift counts as a surface under every lift name drawn as text."""
    src = (ROOT / CARD_SOURCE).read_text(encoding="utf-8")
    at = src.find("export const Card =")
    m = re.search(r"\bbg-([a-z0-9-]+(?:/\d+)?)", src[at:at + 600]) if at >= 0 else None
    return m.group(1) if m else None


def propose(tokens: dict, census: dict, palette: dict | None = None) -> dict:
    """The values the rules in this file's head compute, per theme; nothing is written."""
    pairs, text_uses = _pairs(census)
    names = tokens["names"]
    out = {"lift": {}, "alpha_floor": {}, "light": {}}
    for theme in THEMES:
        if not all((v or {}).get(theme) for v in names.values()):
            continue
        pal = Palette(tokens, theme)
        canvas = pal.canvas
        toward = rgb_of(text_value(names[LIFT_TOWARD], theme))
        got = {}
        for name in LIFT:
            start = rgb_of(names[name][theme])
            bgs = sorted({bg for (fg, bg, _l) in pairs if fg == name and (_neutral(bg) or _tint(bg))}) + [None]
            surfaces = [canvas if b is None else composite(*pal.rgb(b), canvas) for b in bgs]
            #  review of G144: and every semantic surface, paired or not. Once the pages' own pairs drew the semantic
            #  names, no pair held slate-500 on a surface, the lift fell to 4.33:1 there, and the page finder (its
            #  headings on its panel's bg-surface, a parent's class) was drawn at it
            surfaces += [composite(*pal.rgb(s_), canvas) for s_ in SURFACES if s_ in (tokens.get("semantic") or {})]
            #  review of G79: the shared Card's fill, over the canvas once and twice (a card inside a card), is under
            #  every lift name's text; the pairs above are read per class list and never see it (the appearance smoke
            #  measured slate-600 at 4.3 and 4.42 on QEPStudio's cards in dark)
            card = card_fill()
            if card:
                once = composite(*pal.rgb(card), canvas)
                surfaces += [once, composite(*pal.rgb(card), once)]
            for i in range(65):
                c = _mix(start, toward, i / 64)
                if all(contrast_ratio(c, s) >= FLOORS["text"] for s in surfaces):
                    got[name] = c
                    break
            else:
                got[name] = toward
        #  the hierarchy kept: a dimmer name never resolves brighter than the name above it (dark: lighter is
        #  brighter; light: darker is)
        brighter = (lambda a, b: luminance(a) > luminance(b)) if theme == "dark" else (lambda a, b: luminance(a) < luminance(b))
        for lo, hi in ((LIFT[2], LIFT[1]), (LIFT[1], LIFT[0])):
            if brighter(got[lo], got[hi]):
                got[hi] = got[lo]
        out["lift"][theme] = {n: hex_of(c) for n, c in got.items()}
        #  the alpha floor: per name drawn as text with an opacity, the least opacity (steps of 0.05) at which each such
        #  use clears 4.5 on the canvas and on each neutral surface or tint it is paired with, counting only the
        #  surfaces its full value clears (a pair its full value fails is a failure no opacity mends)
        floors = {}
        for name in sorted({k.split("/")[0] for k in text_uses if "/" in k} & set(names)):
            full = rgb_of(text_value(names[name], theme))
            keys = sorted(k for k in text_uses if k.split("/")[0] == name and "/" in k)
            todo = []
            for k in keys:
                bgs = sorted({bg for (fg, bg, _l) in pairs if fg == k and (_neutral(bg) or _tint(bg))}) + [None]
                for bg in bgs:
                    s_ = canvas if bg is None else composite(*pal.rgb(bg), canvas)
                    if contrast_ratio(full, s_) >= FLOORS["text"]:
                        todo.append((float(k.split("/")[1]) / 100, s_))
            least = min((al for al, _s in todo), default=1.0)
            for step in range(1, 21):
                a_ = round(step * 0.05, 2)
                if all(contrast_ratio(composite(full, max(al, a_), s_), s_) >= FLOORS["text"] for al, s_ in todo):
                    if a_ > least:
                        floors[name] = a_
                    break
        out["alpha_floor"][theme] = floors
    if palette is not None and all((v or {}).get("light") for v in names.values()):
        sem = tokens["semantic"]
        pal = Palette(tokens, "light")
        ink = rgb_of(text_value(names[sem["ink"]["light"]], "light"))
        base_surfaces = [rgb_of(names[sem[s]["light"]]["light"]) for s in ("canvas", "surface", "surface-raised")]

        def needs(name):
            """the light surfaces, and every tint (a background at 30% or less) the census pairs the name with as text,
            itself or through a semantic text name that draws it in the light theme (merged round G31: page waves 2-4
            moved slate-400 text to ink-muted, which draws slate-400's text value, so its tints are slate-400's too)"""
            drawn_as = {name} | {s for s, v in sem.items() if "text" in (v.get("roles") or []) and v.get("light") == name}
            tints = sorted({bg for (fg, bg, _l) in pairs
                            if fg in drawn_as and "/" in bg and int(bg.split("/")[1]) <= 30})
            return base_surfaces + [composite(*pal.rgb(b), pal.canvas) for b in tints]

        for name, spec in sorted(names.items()):
            m = re.fullmatch(r"([a-z]+)-(\d+)", name)
            if m and m.group(1) != "slate" and m.group(1) in palette:
                hue, shade = m.group(1), m.group(2)
                mirrored = SHADES[len(SHADES) - 1 - SHADES.index(shade)]
                if "text" in spec["roles"]:
                    surfaces = needs(name)
                    value = next((palette[hue][s] for s in SHADES[SHADES.index(mirrored):]
                                  if all(contrast_ratio(rgb_of(palette[hue][s]), b) >= FLOORS["text"] for b in surfaces)),
                                 palette[hue]["950"]).lower()
                else:
                    value = palette[hue][mirrored].lower()
                held = spec.get("light")
                out["light"][name] = value if held == value else {"rule": value, "token_file": held}
        #  a name whose light value fails as text on what it is drawn on: its text split, its own value moved toward
        #  the ink in 32 steps to the first that clears (its backgrounds and borders keep the value)
        out["light_text"] = {}
        for name, spec in sorted(names.items()):
            if "text" not in spec["roles"] or name in LIFT or name in LIGHT_ON_FILLS:
                continue
            base = rgb_of(spec["light"])
            surfaces = needs(name)
            if all(contrast_ratio(base, b) >= FLOORS["text"] for b in surfaces):
                continue
            for i in range(1, 33):
                c = _mix(base, ink, i / 32)
                if all(contrast_ratio(c, b) >= FLOORS["text"] for b in surfaces):
                    out["light_text"][name] = hex_of(c)
                    break
    return out


def tailwind_palette() -> dict:
    node = shutil.which("node")
    if node is None:
        raise SystemExit("--propose needs node and the frontend's node_modules (tailwindcss/colors)")
    ran = subprocess.run([node, "-e", "process.stdout.write(JSON.stringify(require('tailwindcss/colors')))"],
                         cwd=str(ROOT / "apps/workstation-superapp"), capture_output=True, text=True, timeout=120)
    if ran.returncode != 0:
        raise SystemExit("could not read tailwindcss/colors: " + ran.stderr[-400:])
    return json.loads(ran.stdout)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--write", action="store_true")
    g.add_argument("--propose", action="store_true")
    a = ap.parse_args(argv)
    if a.propose:
        sys.path.insert(0, str(ROOT / "scripts"))
        import appearance_census
        tokens = appearance_census.load_tokens(ROOT)
        print(json.dumps(propose(tokens, appearance_census.measure(ROOT, tokens=tokens, pinned=False),
                                 tailwind_palette()), indent=1))
        return 0
    doc = measure()
    dark = doc.get("dark") or {}
    if not dark.get("computed") or not (dark.get("failing_count", 0) + dark.get("passing_count", 0)):
        #  no pair seen drawn, or no dark value to compute it with, is not a contrast census
        print("REFUSED: the contrast census examined nothing (no text and background pair, or no dark values); "
              "nothing written", file=sys.stderr)
        return 2
    for theme in THEMES:
        t = doc[theme]
        if not t["computed"]:
            print(f"{theme}: {t['said']}")
            continue
        print(f"{theme}: {t['failing_count']} pairs under their floor ({t['unregistered_count']} not registered), "
              f"{t['passing_count']} at or over it; {t['text_uses_under_text_floor_on_canvas']['total']} text uses "
              "under 4.5 on the canvas")
        for r in t["failing"][:15]:
            print(f"  {r['text']} on {r['bg']}: {r['ratio']} (floor {r['floor']}, {r['uses']} uses)"
                  + ("" if r["registered_by"] else "  NOT REGISTERED"))
    leg = doc.get("a2ui") or {}
    print(f"a2ui: {len(leg.get('components') or {})} catalogue components, every leg at or over its floor in both "
          f"themes: {leg.get('every_leg_meets_its_floor')}")
    p6 = doc.get("p6") or {}
    print(f"p6: {p6.get('files')} Phase 6 files, {(p6.get('dark') or {}).get('pairs_measured')} pairs a theme, every pair "
          f"at or over its floor in both themes: {p6.get('every_pair_meets_its_floor')}")
    for theme in THEMES:
        for r in (p6.get(theme) or {}).get("under_floor") or []:
            print(f"  p6 {theme}: {r['text']} on {r['bg']}: {r['ratio']} (floor {r['floor']}) in {r['file']}")
    if a.write:
        with open(ROOT / OUT, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
        print("wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
