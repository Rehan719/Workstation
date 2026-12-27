"""WHAT HAS BEEN CHECKED FOR ACCESSIBILITY AND WHAT IS KNOWN TO BE HARD, IN PLAIN WORDS (G185, FU-3514; P5.20).

    python -m agentic_core.accessibility_page            # writes the page's words (lib/accessibility.generated.ts)
    python -m agentic_core.accessibility_page --check    # exit 1 when a statement is not what the tree says

Two lists, each read from what the tree holds and never typed as a figure (the number of pages is not said: the census that
counts them is written now and then, and was two pages behind when the page first quoted it):
  CHECKED  what the automatic checks do (scripts/appearance_smoke.mjs, scripts/a11y_axe.mjs, docs/CONTRAST_CENSUS.json);
  KNOWN    what is known to be hard, or not known at all. Each names the file it rests on and the words there: when those
           words go, the check is red and a person writes the statement again.
And every OPEN finding the checks registered in docs/FOLLOWUPS.json (a row naming the appearance check, as that script reads
them) must have plain words in FINDINGS_SAID, so the page cannot stay silent about one. None is open on 26 Dec 2026.

The page says what was done and found. It never says a standard, a law or a level is met. Not an HTTP route.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from typing import Any, Dict, List, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = "apps/workstation-superapp/src/lib/accessibility.generated.ts"
SMOKE, AXE, PAGES = "scripts/appearance_smoke.mjs", "scripts/a11y_axe.mjs", "scripts/browser_smoke.mjs"
APP = "apps/workstation-superapp/src"

#  (what is hard, what helps meanwhile, the file it rests on, words of that file it rests on)
KNOWN: Tuple[Tuple[str, str, str, str], ...] = (
    ("We have no record of a disabled person trying this platform. We do not know what they would find.",
     "Tell us below what you find. It is the best evidence we can have.",
     "docs/FOLLOWUPS.json", "A trial of the platform by disabled people"),
    ("The checks are made by a program. They cannot tell whether a page makes sense when a screen reader reads it, and no "
     "such reading is recorded.",
     "Tell us the page, and what your reader said or left out.", AXE, "Findings, never compliance"),
    ("The checks follow the first three presses of the Tab key on a page. Past that, a control may be hard to reach or "
     "its outline hard to see.",
     "Find a page (press Ctrl and K, or Cmd and K on a Mac) lists the pages open to you by name, for the keyboard alone.", SMOKE, "three presses of Tab"),
    ("Words drawn over a picture or over a blend of colours are not measured, so some may be hard to read.",
     "Your device's own contrast setting, or a larger zoom in your browser, may help.", SMOKE, "text over a gradient or an image"),
    ("Some labels are small: 12 pixels is the smallest drawn.",
     "Settings has a larger text size, and your browser can zoom.", f"{APP}/styles/legibility.css", "12px at the browser's default"),
    ("The pages are long, and many hold a lot of technical words.",
     "Keep the switch Show technical details, at the top of each page, turned off. Some technical words stay.",
     f"{APP}/components/TechnicalDetails.tsx", "Show technical details"),
    ("Only part of the platform is translated. What its AI writes comes in English.",
     "Some browsers can translate a page. To do that, a browser may send the words on it to a company.", f"{APP}/pages/Settings.tsx", "not every screen"),
    ("Voice typing depends on your browser, and is not offered on the pages of faith, children, care or law.",
     "Type, or use the voice typing of your own device if you trust where it sends your voice.",
     f"{APP}/lib/browserSpeech.ts", "Voice typing is not offered here"),
    ("The checks open pages. They do not open the documents you download.",
     "Ask below for a document in another format.", PAGES, "const ROUTES = ["),
)

#  a registered finding still open -> (what is hard, what helps meanwhile). Filled when one opens.
FINDINGS_SAID: Dict[str, Tuple[str, str]] = {}


def _text(root: pathlib.Path, rel: str) -> str:
    return (root / rel).read_text(encoding="utf-8").replace("\r\n", "\n")


def _numbers(text: str, name: str) -> List[int]:
    m = re.search(rf"export const {name} = \[?([\d, ]+)\]?;", text)
    return [int(n) for n in m.group(1).split(",")] if m else []


def open_findings(root: pathlib.Path) -> List[str]:
    """The ids of the open rows that register a finding of the appearance check, by that script's own rule."""
    return [r["id"] for r in json.loads(_text(root, "docs/FOLLOWUPS.json"))["items"]
            if r.get("status") == "open" and SMOKE in (r.get("files") or [])
            and re.search(r"`appearance smoke: [a-z]+ ", f"{r.get('title') or ''} {r.get('why') or ''}")]


def checked(root: pathlib.Path) -> List[str]:
    """What the automatic checks do, with their figures read from the scripts and the census."""
    smoke, contrast = _text(root, SMOKE), json.loads(_text(root, "docs/CONTRAST_CENSUS.json"))
    pages = json.loads(_text(root, "docs/APPEARANCE_CENSUS.json"))["denominator"]["pages"]
    table = re.search(r"\nconst ROUTES = \[\n([\s\S]*?)\n\];", _text(root, PAGES)).group(1)
    routes = len(re.findall(r"^\s*\[\s*'[^']+'", table, re.M))
    widths, narrow = _numbers(smoke, "WIDTHS"), _numbers(smoke, "REFLOW")
    if not (routes and widths and narrow and "wcag2a" in _text(root, AXE) and routes * 2 < pages):
        raise ValueError("a figure the page states could not be read from the checks")
    failing = sum(contrast[t]["failing_count"] for t in ("dark", "light"))
    return [
        f"A program opens {routes} views of the platform, in light and in dark. Most of its pages are "
        "not opened by it." + ("" if re.search(r"^\s*\[\s*'/accessibility'", table, re.M) else " This page is one of those not opened."),
        f"It opens each at the width of a phone and of a laptop ({widths[0]} and {widths[1]} pixels), and again at a narrower "
        f"width ({narrow[0]} pixels). It looks for anything cut off or running past the edge.",
        "It measures the colour of the words against what is behind them, the size of the words, and whether you can see "
        "where the keyboard is.",
        "It runs a second program that looks for common barriers, such as a button or a field with no name.",
        "It asks for less movement, as you can in your device's settings, and looks for anything that keeps moving.",
        f"The platform's own colours are measured in pairs: {failing} of "
        f"{sum(contrast[t]['passing_count'] + contrast[t]['failing_count'] for t in ('dark', 'light'))} pairs are fainter "
        f"than the least difference we set." if failing else
        "The platform's own colours are measured in pairs, such as words against what is behind them. None measured is fainter than "
        "the least difference we set.",
    ]


def findings(root: pathlib.Path = ROOT) -> List[str]:
    out = []
    for hard, helps, rel, words in KNOWN:
        if not (root / rel).is_file() or words not in _text(root, rel):
            out.append(f"{rel} no longer says {words!r}, which the page rests on: {hard[:60]}")
    opened = open_findings(root)
    out += [f"{i} is an open finding of the checks and the page has no words for it" for i in opened if i not in FINDINGS_SAID]
    out += [f"{i} has words and is not an open finding" for i in FINDINGS_SAID if i not in opened]
    return out


def render(root: pathlib.Path = ROOT) -> str:
    known = [{"hard": h, "helps": m} for h, m in
             [k[:2] for k in KNOWN] + [FINDINGS_SAID[i] for i in open_findings(root) if i in FINDINGS_SAID]]
    return ("// GENERATED by python -m agentic_core.accessibility_page from the checks' own files (G185, FU-3514). Do not edit:\n"
            "// change the words there and render again.\n"
            f"export const CHECKED: string[] = {json.dumps(checked(root), indent=2, ensure_ascii=False)};\n"
            f"export const KNOWN_HARD: {{ hard: string; helps: string }}[] = {json.dumps(known, indent=2, ensure_ascii=False)};\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m agentic_core.accessibility_page")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args(argv)
    root = pathlib.Path(a.root)
    found, want, out = findings(root), render(root), root / OUT
    if not found and not a.check:
        out.write_text(want, encoding="utf-8", newline="\n")
        print(f"written: {out}")
    elif not found and (not out.is_file() or _text(root, OUT) != want):
        found = [f"{OUT} differs: run python -m agentic_core.accessibility_page"]
    for line in found:
        print("FINDING " + line)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
