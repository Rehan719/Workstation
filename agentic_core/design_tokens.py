"""THE PLATFORM'S TOKENS, FOR WHAT AN ENTITY GENERATES (W2411, merged round G14; P11.19 and P11.20).

MEASURED FIRST: api/vsb.py drew three inline indigo palettes (the website, the web app and the phone app), light only,
and synthesis/api.py typed a dark look into two model prompts. This module reads docs/DESIGN_TOKENS.json - the same
file tailwind reads (scripts/build_tokens.py) - and renders ONE CSS block with both schemes (`prefers-color-scheme`)
for all three surfaces, so a generated entity inherits the platform's tokens.

AN ENTITY'S ACCENT (P11.19 clause 2): an owner-edited field on the entity record (`design.accent`: one colour, or one
per scheme). It is taken only where it clears 4.5:1 as text and 3:1 as a fill edge against BOTH surfaces of its scheme
(the canvas and a card); otherwise the parent's accent (the platform's) is used and the answer says why, scheme by
scheme. The accent never colours a warning, a permission, a governance state or a "simulated" label: those classes are
drawn from the system tokens whatever the accent (STATE_CLASSES), and test_g14_records holds that.

THE VERSION (clause 3): `version()` is the digest of the token file; a generated repository's manifest records it as
`design_tokens_version`. An established repository is re-rendered only when its founder next generates it - nothing
here writes into one.

This module reads one file and computes; it writes nothing and connects to nothing.
"""
from __future__ import annotations

import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

TOKENS_PATH = Path(__file__).resolve().parents[1] / "docs" / "DESIGN_TOKENS.json"
SCHEMES = ("light", "dark")
TEXT_FLOOR = 4.5
EDGE_FLOOR = 3.0
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")

#  the CSS variables a generated surface draws, each from one semantic token (and the role it is drawn in)
VARIABLES = {
    "bg": ("canvas", "bg"), "card": ("surface", "bg"), "raised": ("surface-raised", "bg"),
    "ink": ("ink", "text"), "mut": ("ink-muted", "text"), "line": ("border-strong", "bg"),
    "accent": ("accent", "text"), "accent-ink": ("accent-ink", "text"),
    "ok": ("ok", "text"), "warn": ("warn", "text"), "danger": ("danger", "text"), "info": ("info", "text"),
    "unavailable": ("unavailable", "text"), "simulated": ("simulated", "text"),
}

#  P11.20 clause 2 / P11.19 clause 2: the states the platform draws, each from a system token, never the accent
STATE_CLASSES = {
    "warning": "warn", "danger": "danger", "permission": "info", "governance": "info", "held": "warn",
    "simulated": "simulated", "unavailable": "unavailable",
}


@lru_cache(maxsize=4)
def _load(path: str) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def tokens(path: Optional[Path] = None) -> Dict[str, Any]:
    return _load(str(path or TOKENS_PATH))


def version(path: Optional[Path] = None) -> str:
    """The digest of the token file: what a generated repository records as design_tokens_version."""
    raw = Path(path or TOKENS_PATH).read_bytes().replace(b"\r\n", b"\n")
    return "dt-" + hashlib.sha256(raw).hexdigest()[:12]


def _value(tok: Dict[str, Any], name: str, scheme: str, drawn_as: str) -> str:
    spec = tok["names"][name]
    if drawn_as == "text" and isinstance(spec.get("text"), dict) and spec["text"].get(scheme):
        return spec["text"][scheme]
    return spec[scheme]


def resolve(semantic: str, scheme: str, role: str = "bg", tok: Optional[Dict[str, Any]] = None) -> str:
    tok = tok or tokens()
    return _value(tok, tok["semantic"][semantic][scheme], scheme, role)


def palette(scheme: str, tok: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
    tok = tok or tokens()
    return {var: resolve(sem, scheme, role, tok) for var, (sem, role) in VARIABLES.items()}


def _lin(c: float) -> float:
    c /= 255.0
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def _lum(hex_value: str) -> float:
    h = hex_value.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast(a: str, b: str) -> float:
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return round((la + 0.05) / (lb + 0.05), 2)


def accent_check(given: Any, tok: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The entity's accent, scheme by scheme: taken where it clears its floors on both surfaces of that scheme, else
    the parent's accent with the reason. `given` is one '#rrggbb', or {'light': ..., 'dark': ...}, or nothing."""
    tok = tok or tokens()
    per = given if isinstance(given, dict) else {s: given for s in SCHEMES}
    out: Dict[str, Any] = {}
    for scheme in SCHEMES:
        parent = resolve("accent", scheme, "text", tok)
        want = per.get(scheme)
        if want in (None, ""):
            out[scheme] = {"accent": parent, "own": False, "why": "no accent of its own: the platform's accent is used"}
            continue
        if not isinstance(want, str) or not _HEX.match(want):
            out[scheme] = {"accent": parent, "own": False,
                           "why": "the accent is not a colour written #rrggbb, so the platform's accent is used"}
            continue
        surfaces = {"canvas": resolve("canvas", scheme, "bg", tok), "card": resolve("surface", scheme, "bg", tok)}
        ratios = {k: contrast(want, v) for k, v in surfaces.items()}
        low = min(ratios.values())
        if low < TEXT_FLOOR:
            worst = min(ratios, key=ratios.get)
            out[scheme] = {"accent": parent, "own": False, "asked": want, "ratios": ratios,
                           "why": (f"the accent {want} reaches {ratios[worst]}:1 as text on the {scheme} {worst}, under "
                                   f"the {TEXT_FLOOR}:1 floor (and a fill edge needs {EDGE_FLOOR}:1), so the "
                                   f"platform's accent is used")}
            continue
        out[scheme] = {"accent": want, "own": True, "ratios": ratios,
                       "why": f"the entity's own accent: it clears {TEXT_FLOOR}:1 as text and {EDGE_FLOOR}:1 as a "
                              f"fill edge on both {scheme} surfaces"}
    return out


def _vars(p: Dict[str, str]) -> str:
    return ";".join(f"--{k}:{v}" for k, v in p.items())


def css_block(accent: Any = None, tok: Optional[Dict[str, Any]] = None) -> Tuple[str, Dict[str, Any]]:
    """The one CSS block every generated surface carries, both schemes, and what was decided about the accent.
    A surface appends its own layout rules after it; none of them names a colour."""
    tok = tok or tokens()
    decided = accent_check(accent, tok)
    schemes = {}
    for scheme in SCHEMES:
        p = palette(scheme, tok)
        p["accent"] = decided[scheme]["accent"]
        schemes[scheme] = p
    states = "".join(f".{cls}{{color:var(--{var})}}" for cls, var in STATE_CLASSES.items())
    css = (f"/* {version()} - the platform's design tokens (docs/DESIGN_TOKENS.json), light and dark */"
           f":root{{color-scheme:light dark;{_vars(schemes['light'])}}}"
           f"@media (prefers-color-scheme: dark){{:root{{{_vars(schemes['dark'])}}}}}"
           + states)
    return css, decided


def theme_line(scheme: str = "dark") -> str:
    """The colours a model prompt names for a generated page (synthesis/api.py), read from the tokens."""
    p = palette(scheme)
    return f"{scheme} theme: background {p['bg']}, accent {p['accent']}, text {p['ink']}"
