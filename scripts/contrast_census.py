r"""W2400 (P11.3) - THE CONTRAST CENSUS: the ratio of every text colour on every background the tree draws, per theme.

    python scripts/contrast_census.py           # compute and print the failing pairs
    python scripts/contrast_census.py --write   # write docs/CONTRAST_CENSUS.json (never edit it by hand)

Standard library only. The formula is lib/highContrast.ts's contrastRatio exactly (relative luminance with the 0.04045
threshold, (L1 + 0.05) / (L2 + 0.05), the lighter over the darker); src/styles/tokens.test.ts computes five pairs both
ways. The pairs are the ones scripts/appearance_census.py saw written together in one class list (a text colour and
a background colour), and the semantic pairs of docs/DESIGN_TOKENS.json. An opacity modifier is composited: a
background with one over the theme's canvas, then a text colour with one over that background. Floors: 4.5 for text,
3 for large text (text-2xl and up, or text-xl in bold), the focus ring and border-strong. This states ratios and
floors; it makes no claim about any standard.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = "docs/CONTRAST_CENSUS.json"
FLOORS = {"text": 4.5, "large_text": 3.0, "focus": 3.0, "border_strong": 3.0}
THEMES = ("dark", "light")
SURFACES = ("canvas", "surface", "surface-raised", "overlay")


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


def contrast_ratio(a, b) -> float:
    """lib/highContrast.ts's contrastRatio: a and b are '#rrggbb' strings or (r, g, b) channels."""
    la, lb = (luminance(rgb_of(x) if isinstance(x, str) else x) for x in (a, b))
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def composite(fg, alpha: float, bg) -> tuple:
    return tuple(f * alpha + b * (1 - alpha) for f, b in zip(fg, bg))


class Palette:
    """A theme's colours: a token name, a semantic name, or either with an opacity (`white/40`)."""

    def __init__(self, tokens: dict, theme: str):
        self.tokens, self.theme = tokens, theme
        self.canvas = self.rgb("canvas")[0]

    def rgb(self, key: str):
        name, _, a = key.partition("/")
        alpha = float(a) / 100 if a else 1.0
        sem = (self.tokens.get("semantic") or {}).get(name)
        if sem is not None and name not in (self.tokens.get("names") or {}):
            alpha *= sem.get("alpha", 1.0)
            name = sem[self.theme]
        value = (self.tokens["names"].get(name) or {}).get(self.theme)
        if not value:
            raise KeyError(f"{key}: no {self.theme} value")
        return rgb_of(value), alpha

    def on(self, fg_key: str, bg_key: str | None) -> float:
        if bg_key is None:
            bg = self.canvas
        else:
            b, ba = self.rgb(bg_key)
            bg = composite(b, ba, self.canvas)
        f, fa = self.rgb(fg_key)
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
    for name, floor in (("focus", "focus"), ("border-strong", "border_strong")):
        if name in sem:
            out += [(name, s, floor) for s in SURFACES if s in sem]
    return out


def compute(tokens: dict, census: dict) -> dict:
    pairs: dict[tuple, dict] = {}
    text_uses: dict[str, int] = {}
    for f in census["files"]:
        for fg, bg, large, n in f.get("pairs") or []:
            e = pairs.setdefault((fg, bg, bool(large)), {"uses": 0, "files": set()})
            e["uses"] += n
            e["files"].add(f["path"])
        for key, n in (f.get("text_colours") or {}).items():
            text_uses[key] = text_uses.get(key, 0) + n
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
                                "uses": e["uses"], "files": sorted(e["files"])})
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
            "passing_count": passing,
            "semantic": sem,
            "text_uses_under_text_floor_on_canvas": {"total": sum(under.values()),
                                                     "by_colour": dict(sorted(under.items(), key=lambda kv: -kv[1]))},
        }
    return doc


def measure(root: pathlib.Path = ROOT, census: dict | None = None, tokens: dict | None = None) -> dict:
    sys.path.insert(0, str(root / "scripts"))
    import appearance_census
    tokens = appearance_census.load_tokens(root) if tokens is None else tokens
    census = appearance_census.measure(root, tokens=tokens, pinned=False) if census is None else census
    return {
        "about": ("W2400 (P11.3) - written by scripts/contrast_census.py --write, never by hand. Ratios by "
                  "lib/highContrast.ts's formula over the pairs the appearance census saw drawn and the semantic pairs; "
                  "an opacity is composited over the theme's canvas. It states ratios and floors and nothing more."),
        "floors": FLOORS,
        **compute(tokens, census),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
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
        print(f"{theme}: {t['failing_count']} pairs under their floor, {t['passing_count']} at or over it; "
              f"{t['text_uses_under_text_floor_on_canvas']['total']} text uses under 4.5 on the canvas")
        for r in t["failing"][:15]:
            print(f"  {r['text']} on {r['bg']}: {r['ratio']} (floor {r['floor']}, {r['uses']} uses)")
    if a.write:
        with open(ROOT / OUT, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
        print("wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
