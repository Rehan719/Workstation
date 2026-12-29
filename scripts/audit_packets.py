"""G120 (P18.13 clause 2) - WHAT AN ASSESSOR'S PACKET CARRIES: requirements and their ACCEPT clauses, NEVER A COMPLETION CLAIM.

    python scripts/audit_packets.py check      # every slice's packet built from the plan; exit 1 when one carries a claim

An assessor told that something is done, by which round, or which guard proves it, is reading the builders' word before
measuring. So a slice's packet is built here from two sources only: what the slice holds (docs/AUDIT_SLICES.json) and,
for each plan item whose block names one of its modules (scripts/assurance_graph.py's own map), the item's STATEMENT and
ACCEPT text (an item written before the STATEMENT label: its CLAUSES, or its own text before its ACCEPT). The done mark, done_by, closed_by, the completion record, the rounds, the progress notes, the follow-up rows
and the assurance cases' arguments are never read into it. scripts/audit_census_partition.py --surfaces hands the slices
through prepare(), and scripts/workflows/fidelity_audit_final.js screens what it is given again, by the same patterns
(CLAIMS, held equal by a guard), before any agent runs.

A round id is where a sentence came from, not what it requires, so plain() takes a bare id out. A sentence that CLAIMS
completion ("done by" a round, a done mark, a guard's name as proof) is never repaired: the packet is refused.
The app's own plan pages stay as surfaces the audit assesses; this module is about what the assessor is TOLD.
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

#  [what it is, the pattern], read ignoring case after NFKC. The workflow holds the same list, as the same JSON.
CLAIMS = [
    ["a done mark", "[\u2705\u2611\u2714]"],
    ["a completion field", "(?:done|closed)_(?:by|on)(?![a-z])"],
    ["done by a round", "(?:^|[^a-z])(?:done|closed|delivered|completed?|built|landed|fixed|shipped|met|finished|implemented|satisfied|merged|proved|proven|held)[ -](?:by|in|under|at|with|since|as of|on) (?:the |a |an |this |that |its )?(?:merged |build |landing )?(?:round|pr #?[0-9]|pull request|fu-?[0-9]|[0-9]{4}-|[wgm]-?[0-9]{2,4})"],
    ["a round beside what it did", "(?:^|[^a-z])(?:done|closed|delivered|completed?|built|landed|fixed|shipped|met|finished|implemented|satisfied|merged|proved|proven)(?![a-z]| round| from)[^.;]{0,40}[^a-z0-9.;][wgm]-?[0-9]{2,4}[a-z]?(?![a-z0-9])|(?:^|[^a-z0-9])[wgm]-?[0-9]{2,4}[a-z]?(?![a-z0-9])[^a-z0-9.;]{1,3}(?:has |have |had |was |is |already |did|(?:done|closed|delivered|completed?|built|landed|fixed|shipped|met|finished|implemented|satisfied|merged(?! round)|proved|proven))"],
    ["a claim of completion", "(?:^|[^a-z])(?:marked (?:as )?(?:done|complete)|completion record|accept (?:\\([0-9]+\\) )?(?:is |was )?met|already (?:been )?(?:done|closed|delivered|completed?|built|landed|fixed|shipped|met|finished|implemented|satisfied|merged|proved|proven|held)|(?:it|this|that) (?:has )?(?:landed|shipped)|progress(?: \\([^)]*\\))?:|(?:status|state|done|closed): ?(?:done|closed|true|yes|complete)|fu-[0-9]+ (?:is |was )?(?:done|closed|met)|clause \\(?[0-9]+\\)? (?:is |was )?met)(?![a-z])"],
    ["a guard named as proof", "(?:^|[^a-z0-9])test[_-][a-z0-9_]+|[a-z0-9]\\.test\\.tsx?(?![a-z])"],
    ["a case's argument", "(?:^|[^a-z0-9])ac[01][0-9](?![0-9])"],
    ["a round id", "(?:^|[^a-z0-9])[wgm]-?[0-9]{2,4}[a-z]?(?![a-z0-9])|(?:^|[^a-z])round [a-z]{1,2}[0-9]{2,3}(?![a-z0-9])"],
]
ROUND_ID = "a round id"
REQUIREMENT_KEYS = ("id", "statement", "accept")
SLICE_KEYS = ("id", "holds", "routes", "pages", "files", "beside", "requirements")
#  where a section of the plan's block ends: its next label, a dated note in brackets, or a mark of what was done
_LABEL = re.compile(
    r"(?:^|(?<=\s))(?:\[|(?:STATEMENT|ACCEPT|CLAUSES|RECORDS PASS|ROUNDS?|DEPENDS|WHEN|BUILT|PROGRESS|MEASURED FIRST|"
    r"IN FULL|SEQUENCE|BOUNDARY|RULED|NOT THIS ITEM|DONE|HELD|WHAT HOLDS THE ITEM OPEN|ALREADY DONE TOWARDS IT|ROWS|"
    r"DECISION)\b[^:.;]{0,60}:|(?:BUILT IN (?:PART|FULL)|COMPLETION RECORD|CONSOLIDATED|DELIVERED|ACCEPT met|W\d{3,4} BUILT)\b|"
    r"[\u2705\u2611\u2714])")
_BARE = re.compile(r"(?i)(?:merged round )?(?<![a-z0-9_])[wgm]-?\d{2,4}[a-z]?(?![a-z0-9_])(?:'s(?![a-z]))?")
#  an item's own head: its id, its done mark and round, and the dated note in brackets after them
_HEAD = re.compile(r"^\s*P\d+\.\d+\s*(?:[\u2705\u2611\u2714]\s*DONE(?:\s+W\d+[a-z]?)?)?\s*(?:\[[^\]]*\])?")


class Refused(ValueError):
    """A packet that would tell the assessor something is done; nothing is handed on."""


def _read(text: Any) -> str:
    """The text as it is screened: NFKC, characters that show nothing (a zero-width space) taken out, one-space runs."""
    t = "".join(c for c in unicodedata.normalize("NFKC", str(text or "")) if unicodedata.category(c) != "Cf")
    return re.sub(r"\s+", " ", t)


def claims_in(text: Any) -> List[str]:
    """Every kind of completion claim in a text."""
    t = _read(text)
    return [name for name, rx in CLAIMS if re.search(rx, t, re.I)]


def plain(text: Any) -> str:
    """The text with bare round ids taken out (where a sentence came from), its claims left for the screen to refuse."""
    t = _read(text).strip()
    #  "built in <a round> if <a decision>" plans a thing and claims nothing: it stays conditional, without the round
    t = re.sub(r"(?i)\bbuilt in [wgm]\d{2,4} (?=if )", "built ", t)
    if [c for c in claims_in(t) if c != ROUND_ID]:
        return t                                             # a claim is refused whole, never tidied into a pass
    t = re.sub(r"(?<=\d)-(?=[WGM]\d)", " ", t)                # a range of ids (one-to-another) goes as its two ids do
    t = _BARE.sub("", t)
    for _ in range(4):
        t = re.sub(r"([(;,])\s*(?:and\s+)?(?=[,;)])", lambda m: "(" if m.group(1) == "(" else "", t)
        t = re.sub(r"\(\s*[,;]\s*|\(\s+", "(", re.sub(r"(?<!\w)\(\s*\)", "", t))      # a call's own () stays
        t = re.sub(r"\s+([,;:.)])", r"\1", re.sub(r"\s{2,}", " ", t))
    return t.strip()


def _section(block: str, label: str) -> str:
    block = re.sub(r"\s+", " ", block)
    m = re.search(rf"(?:^|\s){label}(?: \([^)]*\)|, in order)?:", block)
    if not m:
        return ""
    rest = block[m.end():]
    #  a heading or a bracketed note starts after a sentence: "AS ROWS:" or an option in brackets inside one ends nothing
    for end in _LABEL.finditer(rest):
        before = rest[:end.start()].rstrip()
        if not before or before[-1] in ".;:)]?!\"'" or not (end.group().endswith(":") or end.group() == "["):
            return rest[:end.start()]
    return rest


def _asked(block: str) -> str:
    """What the item asks for: its STATEMENT; or, in an item written before that label (G120 review 2: eleven of the
    sixteen items mapped to a slice reached the assessor with no requirement text at all), its CLAUSES, its BUILD
    paragraph, or its own text between its head and its ACCEPT."""
    for label in ("STATEMENT", "CLAUSES", "BUILD"):
        got = _section(block, label)
        if got.strip():
            return got
    m = re.search(r"(?:^|\s)ACCEPT(?: \([^)]*\))?:", block)
    return _HEAD.sub("", block[:m.start()] if m else block)


def requirement(slot: str, block: str) -> Optional[Dict[str, str]]:
    """The item's requirement text (_asked) and ACCEPT, and nothing else of its block; None when it states no ACCEPT."""
    accept = plain(_section(block, "ACCEPT"))
    return {"id": slot, "statement": plain(_asked(block)), "accept": accept} if accept else None


def problems(rows: Any) -> List[str]:
    """Why these slices may not be handed to an assessor: a field that is no part of a packet, or a claim in one."""
    out: List[str] = []
    for s in rows or []:
        sid = s.get("id")
        out += [f"slice {sid}: it carries {k}, which is no part of a packet" for k in sorted(set(s) - set(SLICE_KEYS))]
        texts = [("what it holds", s.get("holds"))] + [("what is beside it", b.get("holds"))
                                                       for b in s.get("beside") or []]
        for r in s.get("requirements") or []:
            extra = sorted(set(r) - set(REQUIREMENT_KEYS))
            out += [f"slice {sid}: requirement {r.get('id')} carries {k}: a requirement is its text and its ACCEPT only"
                    for k in extra]
            out += [f"slice {sid}: requirement {r.get('id')} states no {k}" for k in REQUIREMENT_KEYS
                    if not str(r.get(k) or "").strip()]
            texts += [(f"requirement {r.get('id')}'s {k}", r.get(k)) for k in REQUIREMENT_KEYS]
        out += [f"slice {sid}: {where} carries {c}" for where, t in texts for c in claims_in(t)]
    return out


def requirements_by_slice(root: Path = ROOT) -> Dict[str, List[Dict[str, str]]]:
    from scripts import assurance_graph as ag
    items, blocks = ag.plan(root)
    doc = json.loads((root / "docs/AUDIT_SLICES.json").read_text(encoding="utf-8"))
    out: Dict[str, List[Dict[str, str]]] = {}
    for r in ag.coverage_rows(root, doc, items, blocks, set()):
        got = [requirement(slot, blocks.get(slot, "")) for slot in r["requirements"]]
        out[r["slice"]] = [x for x in got if x]
    return out


def prepare(rows: List[Dict[str, Any]], requirements: Optional[Dict[str, List[Dict[str, str]]]] = None
            ) -> List[Dict[str, Any]]:
    """The slices as an assessor is given them; Refused, with every reason, when one would carry a claim."""
    reqs = requirements if requirements is not None else requirements_by_slice()
    out = []
    for s in rows:
        row = {**s, "holds": plain(s.get("holds")), "requirements": list(reqs.get(s.get("id")) or [])}
        if s.get("beside"):
            row["beside"] = [{**b, "holds": plain(b.get("holds"))} for b in s["beside"]]
        out.append(row)
    bad = problems(out)
    if bad:
        raise Refused("; ".join(bad))
    return out


def main(argv: Optional[List[str]] = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv != ["check"]:
        print("usage: python scripts/audit_packets.py check")
        return 2
    doc = json.loads((ROOT / "docs/AUDIT_SLICES.json").read_text(encoding="utf-8"))
    rows = [{"id": s["id"], "holds": s.get("holds") or "", "routes": [], "pages": []} for s in doc.get("slices") or []]
    if not rows:
        print("REFUSING: examined nothing - no slice is declared, so no packet was built. That is not a pass.")
        return 2
    try:
        got = prepare(rows)
    except Refused as why:
        for p in str(why).split("; "):
            print(p)
        return 1
    print(f"{len(got)} packet(s) built, {sum(len(r['requirements']) for r in got)} requirement(s), no completion claim")
    return 0


if __name__ == "__main__":
    sys.exit(main())
