"""W3318 (AP-19, P17.18; merged round G22) - THE TRUSTED-SURFACE GUARD: an A2UI surface never draws, or looks like, the
platform's own trusted controls.

THE TRUSTED SURFACES are deterministic pages the platform draws itself, never A2UI: sign-in, elevation, payment,
mandate, contract, ownership, deletion or erasure, constitution, activation and export (the design's ten), with an
approval, a release and a decision beside them (TRUSTED_KINDS, the rules file's trusted_kinds). A W2111 approval is
never rendered from A2UI.

THE LAYERS, each a refusal (the static fallback is drawn instead):
  1. structure - an action whose registry entry is of a trusted kind is refused, whatever its text; a button's label
     is the registry's fixed label, drawn by the page (the payload has no label prop: a `label` is refused as a
     forbidden prop), so generated words are only ever a button's secondary hint;
  2. the frame - every surface is drawn inside a page-drawn frame outside the A2UI tree, with a fixed band ("Generated
     content") A2UI cannot hide; no position, overlay, modal or full-screen prop exists to cover it; trusted pages carry
     a shell marker (data-trusted-shell) no catalogue component can draw (no data-* prop is accepted), and
     A2UISurface.tsx refuses to draw at all under that marker or on a page of TRUSTED_PAGES (the static list of the
     approval pages; the runtime check);
  3. vocabulary - the second layer only: a string of the COMPOSED surface (literals and every value a binding reads
     from the data model, so a data-model update re-runs it) that reads as approve, pay, sign, release, decide,
     delete ... in English, French, Spanish, German, Welsh, Arabic, Urdu, Persian, Hebrew, Chinese, Japanese, Russian
     or Turkish is refused. Read after NFKC, format characters (zero-width, bidirectional) and combining marks out,
     lower-cased; a Latin word matched whole, another script's anywhere.

Nothing here renders or decides anything; it reads a surface and refuses."""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from typing import Any, Dict, List, Optional

from agentic_core.interop.a2ui.validate import composed_texts, readable, rules

SHELL_MARKER = "data-trusted-shell"


def trusted_kinds() -> List[str]:
    return list(rules()["trusted_kinds"])


def trusted_pages() -> List[str]:
    return list(rules()["trusted_pages"])


_ESCAPES = re.compile(r"(?:%[0-9A-Fa-f]{2})+")


def _unescape(m: "re.Match[str]") -> str:
    """One run of percent-escapes decoded as UTF-8, or left as written when it is not (decodeURIComponent's rule)."""
    try:
        return bytes.fromhex(m.group(0).replace("%", "")).decode("utf-8")
    except UnicodeDecodeError:
        return m.group(0)


def route_path(route: Any) -> str:
    """A route as the router reads it, folded (review 1 of G22): the query and fragment off, percent-escapes decoded,
    lower-cased (the router matches a path without regard to case, so /Wallet is the wallet's page), repeated slashes
    made one and the trailing slash off. The same steps as catalogue.ts's routePath()."""
    if not isinstance(route, str):
        return "/"
    path = re.split(r"[?#]", route, maxsplit=1)[0]
    for _ in range(3):                                      # an escape of an escape is decoded too, a few times over
        nxt = _ESCAPES.sub(_unescape, path)
        if nxt == path:
            break
        path = nxt
    path = re.sub(r"/{2,}", "/", path.lower())
    return path.rstrip("/") or "/"


def under(route: Any, prefixes: Any) -> bool:
    """Whether a folded route is one of the prefixes or a page under one."""
    path = route_path(route)
    return any(path == p or path.startswith(p + "/") for p in prefixes)


def is_trusted_page(route: Any) -> bool:
    """Whether a route is one of the trusted pages (the route itself or a page under it), read folded (route_path)."""
    return isinstance(route, str) and under(route, trusted_pages())


def folded(text: str) -> str:
    """The vocabulary's reading: readable() (NFKC, no format characters), combining marks out, lower-cased, lookalike
    letters read as the Latin ones they show (the rules' confusables). The same steps as catalogue.ts's folded()."""
    s = unicodedata.normalize("NFD", readable(text))
    s = "".join(ch for ch in s if not unicodedata.category(ch).startswith("M"))
    s = unicodedata.normalize("NFC", s)
    #  review 1 (G22): a letter of another script drawn like a Latin one is read as that letter (the rules' table,
    #  each case by what it shows), before the text is lower-cased
    conf = rules()["approval_vocabulary"].get("confusables") or {}
    return "".join(conf.get(ch, ch) for ch in s).lower()


@lru_cache(maxsize=1)
def _vocab():
    v = rules()["approval_vocabulary"]
    #  a Latin word whole: no ASCII letter, digit or _ on either side (written out, so catalogue.ts reads it alike)
    latin = re.compile(r"(?<![a-z0-9_])(?:" + "|".join(re.escape(w) for w in sorted(v["latin"], key=len, reverse=True))
                       + r")(?![a-z0-9_])")
    other = [folded(w) for w in v["other"]]
    return latin, other


def _undigited(s: str) -> List[str]:
    """The text with digits and marks read as the letters they stand for, in words that hold a letter too: once with 1 as i,
    once as l (G195, FU-3600). catalogue.ts's undigited()."""
    table = rules()["approval_vocabulary"]["digits"]
    cls = "".join(re.escape(ch) for ch in table)
    out = []
    for i in (0, 1):
        out.append(re.sub(f"[a-z{cls}]+", lambda m: m.group(0) if not re.search("[a-z]", m.group(0)) else "".join(
            table[ch][min(i, len(table[ch]) - 1)] if ch in table else ch for ch in m.group(0)), s))
    return out


def _spelled_apart(s: str) -> List[str]:
    """Every run of single characters set apart by one to three separators, as the word it shows. catalogue.ts's
    spelledApart()."""
    seps = rules()["approval_vocabulary"]["separators"]
    out: List[str] = []
    run, word, gap = "", "", 0
    for ch in s + "    ":
        if ch in seps:
            gap += 1
            if gap == 1 and word:
                if len(word) == 1:
                    run += word
                else:
                    out.append(run)
                    run = ""
                word = ""
            if gap == 4:
                out.append(run)
                run = ""
        else:
            gap, word = 0, word + ch
    return [r for r in out if len(r) > 1]


def approval_word(text: Any) -> Optional[str]:
    """The approval word a text carries, plainly or disguised (digits for letters, or letters set apart), or None."""
    if not isinstance(text, str):
        return None
    s = folded(text)
    latin, other = _vocab()
    for one in (s, *_undigited(s)):
        m = latin.search(one)
        if m:
            return m.group(0)
    for w in other:
        if w and w in s:
            return w
    whole = [w for w in rules()["approval_vocabulary"]["latin"] if len(w) > 2 and re.fullmatch("[a-z]+", w)]
    for run in _spelled_apart(s):
        for one in (run, *_undigited(run)):
            for w in (*whole, *(o for o in other if len(o) > 1)):
                if w in one:
                    return w
    return None


def action_refusal(action_id: Any) -> Optional[str]:
    """Why an action id may not be named by a surface, or None when the registry maps it to an ordinary page."""
    a = rules()["actions"].get(action_id) if isinstance(action_id, str) else None
    if a is None:
        return "a button names an action the registry maps; this one maps to nothing"
    if a.get("kind") == "trusted" or a.get("trusted_kind") in trusted_kinds() or is_trusted_page(a.get("page")):
        return ("this action is done only on the platform's own trusted page; an A2UI surface never draws it "
                f"({a.get('trusted_kind') or 'a trusted page'})")
    return None


def guard(payload: Dict[str, Any], acts: Any = ()) -> List[Dict[str, str]]:
    """The trusted-surface guard's refusals for a surface already valid by the catalogue ([] when none). `acts` (G97):
    the acting ids an outside arrival may name (act.py's registry, none of a trusted kind); none for our own surfaces."""
    out: List[Dict[str, str]] = []
    nodes = payload.get("components")
    for node in nodes if isinstance(nodes, list) else []:
        if isinstance(node, dict) and node.get("component") == "Button":
            why = None if node.get("action") in tuple(acts) else action_refusal(node.get("action"))
            if why:
                out.append({"code": "action_trusted", "at": f"{node.get('id')}.action", "why": why})
    for at, text in composed_texts(payload):
        w = approval_word(text)
        if w:
            out.append({"code": "approval_vocabulary", "at": at,
                        "why": "the surface reads as one of the platform's trusted controls (approve, pay, sign, "
                               "release, decide, delete ...); those are drawn only by its own trusted pages"})
    return out


def resolve_action(action_id: Any) -> Dict[str, Any]:
    """What pressing a button does: the registry's page for an ordinary action ({ok, page, label, operation}), or a
    refusal. NOTHING IS EXECUTED: an A2UI action opens the page where a person does the operation, by the page's own
    controls. The one action that acts (act.py, G97, FU-2911) is not in this registry: it is named only by an outside
    surface, and runs only as admitted by interop/admit.py's order."""
    why = action_refusal(action_id)
    if why:
        return {"ok": False, "refusal": "refused: " + why}
    a = rules()["actions"][action_id]
    return {"ok": True, "action": action_id, "page": a["page"], "label": a["label"], "operation": a["operation"],
            "executes": False}
