"""W1170 (P5.11 clause 6) - A NAMED AUTHORITY IS SHOWN ONLY WHEN IT RESOLVES AGAINST A HELD SOURCE.

Clause 6: "before a model is switched on no named authority is shown unless it resolves against a held source."
Before this round the research and analysis answers showed whatever statute a model named; only the clerk resolved a
name (specialist.resolve_authority), and only for the drafts it assembles. Each Act an answer names is now resolved
before the answer is shown: against the register of sources (a row naming it, read at its publisher and current), or
against the employment-law corpus the clerk holds. One that resolves against neither is withheld from the text, every
time it appears, and listed with why; one the register holds as replaced, withdrawn or not read is withheld the same
way and says which. An answer that names no Act is unchanged and says so. The floor, which names nothing it was not
given, is screened the same way. Nothing is fetched here and nothing is composed.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple

from agentic_core.legal import time_limits as _tl       # the register reader and the one ninety-day rule

#  the register's own pattern for a statute's name (docs/SOURCES.json `patterns`): capitalised words, "Act", a year
ACT = re.compile(r"(?:[A-Z][A-Za-z']+ )+Act (?:19|20)\d{2}")
WITHHELD = "[an Act named here is withheld: it resolves against no source this platform holds]"
NOT_CURRENT = {"replaced": "the register of sources holds it as replaced",
               "withdrawn": "the register of sources holds it as withdrawn",
               "named_not_read": "the register of sources names it and holds no reading of it at its publisher"}


def _suffixes(name: str) -> List[str]:
    """The name, then the name with each leading word dropped while what remains is still a name of that shape, so a
    capitalised word before the title (a sentence's first word, or the article) does not stop it resolving. Longest
    first. No example is written here: one would itself be a name the register's check reads."""
    words = name.split()
    out = []
    for i in range(len(words) - 2):
        cand = " ".join(words[i:])
        if ACT.fullmatch(cand):
            out.append(cand)
    return out


def resolve(name: str, rows: Any) -> Dict[str, Any]:
    """Whether one named Act resolves against a held source, and how: the register first, then the clerk's corpus."""
    for cand in _suffixes(name):
        row = next((r for r in (rows or {}).values() if cand in (r.get("names") or [])), None)
        if row is None:
            continue
        st = row.get("status")
        if st == "current" and row.get("read_on"):
            return {"name": name, "resolved": True, "held_as": cand, "by": "register", "source": row["id"],
                    "page": row.get("page"), "read_on": row["read_on"], **_tl.checked(row["read_on"]),
                    "basis": "a row of the register of sources names it, read at its publisher"}
        return {"name": name, "resolved": False, "held_as": cand, "by": "register", "source": row["id"],
                "basis": NOT_CURRENT.get(st, f"the register of sources holds it as {st}")}
    from agentic_core.legal.specialist import resolve_authority
    for cand in _suffixes(name):
        r = resolve_authority(cand)
        if r.get("resolved"):
            return {"name": name, "resolved": True, "held_as": cand, "by": "corpus", "basis": r["basis"]}
    if rows is None:
        return {"name": name, "resolved": False, "by": None,
                "basis": "the register of sources could not be read, and the corpus the clerk holds does not name it"}
    return {"name": name, "resolved": False, "by": None,
            "basis": "no row of the register of sources names it, and the corpus the clerk holds does not name it"}


#  W1808 (P5.20 clause 4) - BESIDE ACTS: a statutory instrument by its number, regulations, an order or rules by their
#  title and year, a code of practice by its title, and a neutral case citation ([year] court number) or, since review 1,
#  a law report's ([year] series page). Each is shown only
#  when a row of the register of sources names it, current and read at its publisher; otherwise it is removed from the
#  text, every time it appears, and the answer says what kind was removed and why. The readers that would fetch a code's
#  or a judgment's text for an answer (W1807's) are not on this base: a code or a judgment resolves only to its row's
#  reading. Each pattern is a shape, never a name: no example is written here (one would itself be a name the register's
#  check reads).
OTHER_KINDS = (
    #  review 1 (W1808): the Welsh and Northern Ireland prefixes (W.S.I., S.R.) and the number written "2013 No. 1237"
    ("a statutory instrument", re.compile(
        r"\b(?:W\.?\s?)?S\.?\s?S?\.?\s?[IR]\.?\s(?:19|20)\d{2}(?:/|\sNo\.?\s?)\d{1,4}\b")),
    ("regulations, an order or rules", re.compile(
        r"(?:\(?[A-Z][A-Za-z'()-]*\s(?:(?:and|of|the|for|in|on|to|with)\s)?)+(?:Regulations|Order|Rules)\s(?:19|20)\d{2}\b")),
    ("a code of practice", re.compile(
        r"(?:[A-Z][A-Za-z']*\s){0,4}Codes? of Practice(?:\s(?:on|for)(?:\s(?:[A-Z][A-Za-z']*|and|of|the)){1,8})?")),
    ("a neutral citation", re.compile(
        r"\[(?:19|20)\d{2}\]\s(?:UKSC|UKPC|UKHL|EWCA\s(?:Civ|Crim)|EWHC|UKEAT|EAT|UKUT|UKFTT|EWFC|CSIH|CSOH|NICA|NIQB)"
        r"\s\d+(?:[/_]\d+)*(?:\s\([A-Za-z]+\))?"
        #  review 1 (W1808): an appeal tribunal's judgment by its appeal number alone
        r"|\bUKEAT/\d{4}/\d{2}(?:/[A-Z]{2,4})?\b")),
    #  review 1 (W1808): a judgment by the law report that prints it ([year] series page), a case citation too
    ("a law report citation", re.compile(
        r"\[(?:19|20)\d{2}\]\s(?:\d\s)?(?:AC|QB|KB|Ch|Fam|WLR|All\sER|ICR|IRLR|BCLC|CMLR|HLR|EMLR|FSR|RPC|Lloyd's\sRep)"
        r"\s\d+")),
)
OTHER_WITHHELD = "[{kind} named here is withheld: it resolves against no source this platform holds]"
#  words that open a sentence or a reference, never a title's first word
_STARTERS = frozenset(("Under", "The", "A", "An", "In", "By", "See", "Per", "Following", "According", "As", "Of", "And",
                       "Also", "Section", "Regulation", "Rule", "Both", "Its", "This", "That", "These", "Those", "If",
                       #  review 1 (W1808): more words that open a sentence; and ONLY these are dropped before a title
                       "However", "Moreover", "Note", "Here", "Where", "When", "Read", "Check", "Each", "Every", "For",
                       "From", "With", "Within", "Before", "After", "Then", "Now", "So", "But", "Or"))


def resolve_other(name: str, kind: str, rows: Any) -> Dict[str, Any]:
    """W1808 - whether one named authority of another kind resolves: a row of the register naming it, current and read."""
    row = next((r for r in (rows or {}).values() if name in (r.get("names") or [])), None)
    if row is not None and row.get("status") == "current" and row.get("read_on"):
        return {"name": name, "kind": kind, "resolved": True, "by": "register", "source": row["id"],
                "page": row.get("page"), "read_on": row["read_on"], **_tl.checked(row["read_on"]),
                "basis": "a row of the register of sources names it, read at its publisher"}
    if row is not None:
        return {"name": name, "kind": kind, "resolved": False, "by": "register", "source": row["id"],
                "basis": NOT_CURRENT.get(row.get("status"), f"the register of sources holds it as {row.get('status')}")}
    return {"name": name, "kind": kind, "resolved": False, "by": None,
            "basis": ("the register of sources could not be read" if rows is None else
                      "no row of the register of sources names it")}


def screen_other(text: str, rows: Any) -> Tuple[str, Dict[str, Any]]:
    """W1808 - the text with every authority of the other kinds that resolves against no row removed, and what was done:
    each shown, with its row; each removed, by its kind, why and how many times - never its name."""
    said: List[Dict[str, Any]] = []
    for kind, pat in OTHER_KINDS:
        for m in pat.finditer(text):
            words = " ".join(m.group(0).split()).split()
            #  a capitalised word before the title (a sentence's first word, an article, "Under") is not part of it:
            #  each shorter name of the same shape is tried, longest first, and the first a row names is the name; with
            #  none, the name is the match less its leading words of that kind
            #  review 1 (W1808): only a starter, or a lower-case word after one, is dropped. A capitalised word that is not
            #  a starter is part of the name as written ("Northern Ireland ...", a made-up qualifier), so a held row's
            #  title inside a longer name the model wrote never shows that name as read
            cands = [" ".join(words[i:]) for i in range(len(words)) if pat.fullmatch(" ".join(words[i:]))
                     and all(w in _STARTERS or w.islower() for w in words[:i])]
            got = next((r for r in (resolve_other(c, kind, rows) for c in cands) if r["resolved"]), None)
            if got is None:
                n = next((c for c in cands if c.split()[0] not in _STARTERS), cands[-1] if cands else " ".join(words))
                got = resolve_other(n, kind, rows)
            if not any(s["name"] == got["name"] for s in said):
                said.append(got)
    out, withheld = text, []
    for s in sorted((s for s in said if not s["resolved"]), key=lambda s: -len(s["name"])):
        out, times = re.subn(re.escape(s["name"]).replace(r"\ ", r"\s+"), OTHER_WITHHELD.format(kind=s["kind"]), out)
        withheld.append({"kind": s["kind"], "basis": s["basis"], "times": times})
    shown = [s for s in said if s["resolved"]]
    basis = ("no statutory instrument, regulations, order, rules, code of practice, neutral citation or law report "
             "citation is named in this answer" if not said else
             (f"{len(shown)} of {len(said)} other named authorit{'y' if len(said) == 1 else 'ies'} resolve against a row "
              "of the register of sources" + (f"; {len(withheld)} removed from the text" if withheld else "")))
    return out, {"shown": shown, "withheld": withheld, "basis": basis}


def screen(text: Any) -> Tuple[str, Dict[str, Any]]:
    """The text with every Act that resolves against no held source withheld, and what was done: each Act shown, with
    the source it resolves against; and, for each one withheld, why and how many times - never its name, which would
    show the very thing withheld."""
    t = str(text or "")
    rows = _tl._register()
    names: List[str] = []
    for m in ACT.finditer(t):
        #  the article before a title is not part of it: the same Act is one name, however a sentence begins
        n = re.sub(r"^The\s+", "", " ".join(m.group(0).split()))
        if n not in names:
            names.append(n)
    said = [resolve(n, rows) for n in names]
    out, withheld = t, []
    for s in sorted((s for s in said if not s["resolved"]), key=lambda s: -len(s["name"])):
        out, times = re.subn(re.escape(s["name"]).replace(r"\ ", r"\s+"), WITHHELD, out)
        withheld.append({"basis": s["basis"], "times": times})
    shown = [s for s in said if s["resolved"]]
    basis = ("no Act is named in this answer" if not said else
             (f"{len(shown)} of {len(said)} Act(s) named resolve against a source this platform holds"
              + (f"; {len(withheld)} withheld from the text" if withheld else "")))
    #  W1808 (P5.20 clause 4) - and the other kinds of authority, said apart so what is said of Acts is unchanged
    out, other = screen_other(out, rows)
    return out, {"shown": shown, "withheld": withheld, "basis": basis, "other": other}
