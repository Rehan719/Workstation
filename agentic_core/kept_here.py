"""WHAT THIS PLATFORM KEEPS IN A PERSON'S BROWSER, IN PLAIN WORDS (G185, FU-3513; P4.2).

    python -m agentic_core.kept_here            # writes the page's words (lib/keptHere.generated.ts) from the facts
    python -m agentic_core.kept_here --check    # exit 1 when an item has no words, words have no item, or the file differs

The items are docs/PRIVACY_FACTS.json's kept_in_the_browser, measured from the tree by agentic_core/privacy_facts.py:
each stored key, cache, database, service worker and cookie. This module holds only the WORDS for each: what it is, what
it is for and when it goes. An item measured with no words here is a finding, so a new thing kept cannot reach the page
unnamed; words for something no longer kept are a finding too. The page (/kept-in-your-browser, open without an account)
draws what is written here and asks the server for nothing.

It says what is kept. It does not say what any law asks: that is the solicitor's question. Not an HTTP route.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
from typing import Any, Dict, List, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[1]
FACTS = "docs/PRIVACY_FACTS.json"
OUT = "apps/workstation-superapp/src/lib/keptHere.generated.ts"

UNTIL_SIGN_OUT = "Goes when you sign out."
UNTIL_CLEARED = "Stays until you clear it here or in your browser's settings."
UNTIL_TAB = "Goes when you close the tab."

#  (kind, the fact's own name) -> (its name in plain words, what it holds and what for, when it goes)
WORDS: Dict[Tuple[str, str], Tuple[str, str, str]] = {
    ("localStorage", "workstation_token"): (
        "Your sign-in", "A pass that tells the platform it is you, so you do not sign in on every page.",
        "Goes when you sign out, or when your sign-in ends."),
    ("localStorage", "workstation_refresh"): (
        "Your sign-in's renewal", "A second pass that renews the first while you are using the platform.",
        "Goes when you sign out, or when your sign-in ends."),
    ("localStorage", "ws_output_history_v1"): (
        "My Work", "A copy of up to 50 of your latest results, with the start of what you asked, so My Work opens "
        "quickly. While you are signed in the platform keeps them for your account too.",
        "The copy here goes when you sign out. With no sign-in it stays until you clear it."),
    ("localStorage", "ws_user_prefs_v1"): (
        "Your settings", "The choices you made in Settings, such as your display name, language and text size, so each "
        "page follows them. While you are signed in the platform keeps them for your account too.",
        "The copy here goes when you sign out. With no sign-in it stays until you clear it."),
    ("localStorage", "ws_user_prefs_for_v1"): (
        "Whose settings they are", "The number of the account the settings belong to, so that one person's are not given "
        "to the next.", UNTIL_SIGN_OUT),
    ("localStorage", "ws_genesis_memory_v1:*"): (
        "Your Genesis idea", "The idea you were working on in Genesis, its subject, its name and which result came last, "
        "so you find them again after a break.",
        "Goes when you sign out or press Start over. If your sign-in runs out by itself it stays, so that you find your "
        "idea when you sign in again. With no sign-in it stays until you clear it."),
    ("localStorage", "ws:recents:*"): (
        "Pages you opened last", "The names of up to eight pages, shown first in Find a page. Off until you turn it on "
        "above.", "Goes when you sign out or turn it off."),
    ("localStorage", "ws:layout:*"): (
        "How you arranged the screen", "The widths of the side columns and the height of the bottom bar. Kept only where "
        "saved arrangements are open to your account.", UNTIL_SIGN_OUT),
    ("localStorage", "ws:appearance"): (
        "Light or dark", "The look you chose, so that a page opens in it at once.", UNTIL_CLEARED),
    ("localStorage", "ws:technical-details"): (
        "Technical details", "Whether you turned on the technical labels.", UNTIL_CLEARED),
    ("localStorage", "ws_tour_seen_v1"): (
        "The tour", "That you have seen the short tour, so it does not open again by itself.", UNTIL_CLEARED),
    ("sessionStorage", "ws_draft_*"): (
        "What you were typing", "The words in the Genesis idea box or in an enterprise's message box, so they are there "
        "after you sign in again.", "Goes once it has been sent, when you sign out in this tab, or when you close the tab."),
    ("sessionStorage", "ws_genesis_*"): (
        "Something handed to Genesis", "The title, question and answer you chose to take from another page to Genesis.",
        "Goes when Genesis opens it, when you sign out in this tab, or when you close the tab."),
    ("sessionStorage", "ws_sign_in_ended_said"): (
        "Why your sign-in ended", "One sentence, so that the sign-in page can tell you why.",
        "Goes once the page has said it, or when you close the tab."),
    ("sessionStorage", "qep.circle.viewed"): (
        "The study circle you are viewing", "The number of the circle an educator chose to look at.", UNTIL_TAB),
    ("caches", "qep-offline-pack-v1"): (
        "The Quran text for offline use", "The text and the pages that show it. Kept only if you pressed Keep the text "
        "for offline use.", "Goes when you press Remove the offline copy, or clear it here."),
    ("indexedDB", "qep-offline-record-v1"): (
        "Your learning record for offline use", "A locked copy of your own learning record, and any progress you marked "
        "while offline that has not been sent yet. Kept only if you pressed Keep the text for offline use.",
        "Goes when you press Remove the offline copy, or clear it here. Progress not sent yet goes with it."),
    ("service_workers", "/sw.js"): (
        "The offline helper", "A small program that shows the kept Quran text when you have no connection. Added only if "
        "you pressed Keep the text for offline use.", "Goes when you press Remove the offline copy, or clear it here."),
    ("cookies", "agentic_core/auth/outside_signin.py"): (
        "A sign-in in progress", "A cookie made only while you sign in through another company's sign-in page, to check "
        "that the person who comes back is the one who left. This way of signing in is not open now.",
        "Goes by itself after ten minutes. This page cannot remove it: your browser's settings can."),
}


def kept(facts: Dict[str, Any]) -> List[Tuple[str, str]]:
    """Every item the measured facts say is kept in the browser."""
    k = facts["facts"]["kept_in_the_browser"]
    out = [(kind, i["key"]) for kind in ("localStorage", "sessionStorage") for i in k[kind]]
    out += [(kind, i["name"]) for kind in ("caches", "indexedDB") for i in k[kind]]
    out += [("service_workers", i["script"]) for i in k["service_workers"]]
    out += [("cookies", p) for w in ("set_by_the_server", "written_by_a_page") for p in k["cookies"][w]]
    return out


def findings(facts: Dict[str, Any]) -> List[str]:
    items = kept(facts)
    if not items:
        return ["the facts name nothing kept in the browser: examined nothing"]
    out = [f"{kind} {name}: kept in the browser and has no words" for kind, name in items if (kind, name) not in WORDS]
    out += [f"{kind} {name}: has words and is not kept" for kind, name in WORDS if (kind, name) not in items]
    out += [f"{kind} {name}: a part of its words is empty" for (kind, name), w in WORDS.items()
            if not all(str(x).strip() for x in w)]
    return out


#  the page's list names a worker by what it is, and lib/clearKept.ts asks lib/offlinePack.ts for its script: that module alone
#  names the script (test_w1776)
WORKERS = {"/sw.js": "offline-worker"}


def render(facts: Dict[str, Any]) -> str:
    items = kept(facts)
    rows = [{"kind": kind, "key": WORKERS.get(name, name) if kind == "service_workers" else name, "name": w[0], "what": w[1], "goes": w[2]}
            for (kind, name), w in WORDS.items() if (kind, name) in items]
    return ("// GENERATED by python -m agentic_core.kept_here from docs/PRIVACY_FACTS.json (what is kept, measured from\n"
            "// the tree) and that module's words (G185, FU-3513). Do not edit: change the words there and render again.\n"
            "export interface KeptItem { kind: 'localStorage' | 'sessionStorage' | 'caches' | 'indexedDB' | 'service_workers' | 'cookies';\n"
            "  key: string; name: string; what: string; goes: string }\n"
            f"export const KEPT_HERE: KeptItem[] = {json.dumps(rows, indent=2, ensure_ascii=False)};\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m agentic_core.kept_here")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args(argv)
    root = pathlib.Path(a.root)
    facts = json.loads((root / FACTS).read_text(encoding="utf-8"))
    found = findings(facts)
    want, out = render(facts), root / OUT
    if not found and not a.check:
        out.write_text(want, encoding="utf-8", newline="\n")
        print(f"written: {out}")
    elif not found and (not out.is_file() or out.read_text(encoding="utf-8").replace("\r\n", "\n") != want):
        found = [f"{OUT} differs from the facts and the words: run python -m agentic_core.kept_here"]
    for line in found:
        print("FINDING " + line)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
