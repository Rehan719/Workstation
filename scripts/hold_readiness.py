"""G122 (P18.15; G125 merged in) - IVVA'S HOLD-RELEASE PREPARATION, rendered; and the manifest DRAFT for an exact commit.

    python scripts/hold_readiness.py render          # writes docs/HOLD_READINESS.json and .md, docs/assurance/packs/
    python scripts/hold_readiness.py check           # exit 1 when any of them is not what render would write
    python scripts/hold_readiness.py below-e1        # exit 1, one line, while any hold has no evidence above E1
    python scripts/hold_readiness.py show [HOLD]     # the readiness at the exact commit (each piece of evidence with it)
    python scripts/hold_readiness.py draft [--commit SHA]   # the manifest draft for that commit (a clean tree at it)

The preparation is agentic_core/ivva/readiness.py's (the Release Readiness seat, an ivva.check): it reads the one holds
register, the two lists before public release, the release matrix and the evidence index's current entries; it keeps
no second register. A pack and the draft are information for the Owner: no hold is opened, nothing is signed or
recorded, and the release gate (agentic_core/holds.py) is unchanged. Only the Owner releases, by the Owner's own
command (printed by `draft`, never run). A register or list that cannot be read whole: exit 2, examined nothing,
nothing written. This script imports no writer of the Owner's records.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agentic_core.ivva import evidence as E  # noqa: E402
from agentic_core.ivva import readiness as R  # noqa: E402

JSON_OUT = ROOT / "docs" / "HOLD_READINESS.json"
MD_OUT = ROOT / "docs" / "HOLD_READINESS.md"
PACKS = ROOT / "docs" / "assurance" / "packs"
SCHOLAR_PACKS = PACKS / "scholar"


def _index():
    sys.path.insert(0, str(ROOT / "scripts"))
    import evidence_index as ei                        # the one index's reader (current(): digests re-checked)
    return ei.current(ei.load())


def _q(text) -> str:
    """Register text, quoted: a pack's own words are kept apart from what it quotes."""
    return "\n".join("> " + ln for ln in str(text or "").splitlines() or [""])


def hold_md(p: dict) -> str:
    out = [f"# {p['id']}: IVVA's readiness pack (preparation only)", "",
           "IVVA prepares this pack and decides nothing. Only the Owner releases a hold, by the Owner's own dated "
           "record and manifest; the gate in agentic_core/holds.py is unchanged. Rendered by "
           "scripts/hold_readiness.py; do not edit by hand.", "",
           f"- Phase: **{p['phase']}**" + (f" ({p['phase_why']})" if p["phase_why"] else ""),
           f"- Built: {'yes' if p['built'] else 'no'}",
           f"- Ready for the Owner: {'yes' if p['ready_for_owner'] else 'no'}",
           f"- Highest evidence class held: {p['top_class']} (a label, never a score)", "",
           "## What it is", "", _q(p["what"]), "", "## What its release asks (the register's words)", "",
           _q(p["condition"]), "", "## Evidence held now", "", "| Class | Pointer | What it says |", "|---|---|---|"]
    for e in p["evidence"]:
        out.append(f"| {e['class']} | {e['pointer']} | {e['says']} |")
    out += ["", f"Evidence below {E.INDEPENDENT_FROM} is {E.NOT_INDEPENDENT}.", "", "## Gaps, and who acts", "",
            "| # | Gap | Blocks the Owner's release | Who acts (roles, never a person) |", "|---|---|---|---|"]
    for n, g in enumerate(p["gaps"], 1):
        out.append(f"| {n} | {g['kind']} | {'yes' if g['blocks'] else 'no'} | {', '.join(g['who'])} |")
    out += ["", "Each gap's subject:", ""]
    for n, g in enumerate(p["gaps"], 1):
        out.append(f"- {n}, {g['kind']}:")
        out.append(_q(g["for"]))
    out += ["", f"## Its items on the lists ({p['open_items']['this hold']} open on this hold, "
                f"{p['open_items']['every hold']} open on every hold)", ""]
    for it in p["items"]:
        out.append(f"- {it['list']}, status {it['status']}, gates {it['gates']}"
                   + (f", row {it['row']}" if it["row"] else "") + "; who acts: "
                   + ", ".join(it["who"]) + "; what is missing: " + ", ".join(it["gap_kinds"]) + ":")
        out.append(_q(it["what"]))
    out += ["", "## What the gate says now", "",
            ("The gate refuses this hold now: the refusals it makes of every hold are listed in docs/HOLD_READINESS.md;"
             " its own are these:" if p["gate_refuses"] else
             "The lists refuse nothing for this hold; the Owner's dated release and manifest still decide."), ""]
    for w in p["gate_says"] or ["(none of its own)"]:
        out.append(_q(w))
    out += ["", "## Requests", "", "The outside-review questions whose answers unblock this hold, by id, as prepared "
            "in docs/assurance/REVIEW_REQUESTS.json (G124; scripts/dossier.py), sent by nobody but the Owner:", ""]
    out += [f"- {q}" for q in p.get("requests") or []] or ["- (none: no professional is asked for this hold)"]
    out += [""]
    return "\n".join(out)


def scholar_md(s: dict) -> str:
    return "\n".join([
        f"# {s['id']}: a scholar's review pack, bound to its digest", "",
        "The exact text below is the item of docs/SCHOLAR_REVIEW_LIST.json a roster scholar reviews; its sha256 binds "
        "this pack to it. Its status changes only on a roster scholar's own recorded sign-off. No AI and no review "
        "account changes it; IVVA only prepares the pack.", "",
        f"- Holds: {', '.join(s['hold_ids']) or '(none named)'}", f"- Status: {s['status']}",
        f"- Who acts: {', '.join(s['who'])}", f"- sha256: `{s['digest']}`", "", "## The exact text (one line of canonical JSON, quoted)", "",
        _q(s["text"]), ""])


def summary_md(doc: dict) -> str:
    c = doc["counts"]
    out = ["# Hold readiness: IVVA's preparation for the Owner", "", R.SAID, "",
           f"{c['holds']} holds; {c['ready_for_owner']} ready for the Owner; {c['below_E2']} with no evidence above "
           f"E1; {c['scholar_items']} scholar review packs. Restricted in every pack: "
           + ", ".join(f"{h} ({R.RESTRICTED[h][0]})" for h in c["restricted"]) + ".",
           "", "Release scopes A and B are withdrawn (decision 14): release is per hold. Rendered by "
           "scripts/hold_readiness.py; do not edit by hand. Each hold's pack: docs/assurance/packs/<hold>.md.", "",
           "| Hold | Phase | Built | Open items (this / every) | Top class | Who acts on its blocking gaps | Ready |",
           "|---|---|---|---|---|---|---|"]
    for p in doc["holds"]:
        who = sorted({w for g in p["gaps"] if g["blocks"] for w in g["who"]}, key=R.ROLES.index)
        out.append(f"| {p['id']} | {p['phase']} | {'yes' if p['built'] else 'no'} | {p['open_items']['this hold']} / "
                   f"{p['open_items']['every hold']} | {p['top_class']} | {', '.join(who)} | "
                   f"{'yes' if p['ready_for_owner'] else 'no'} |")
    out += ["", "## The items open on every hold", "", "Each gates every hold while it is open.", ""]
    for it in doc["every_hold_items"]:
        out.append(f"- {it['list']}, status {it['status']}" + (f", row {it['row']}" if it["row"] else "")
                   + "; who acts: " + ", ".join(it["who"]) + "; what is missing: " + ", ".join(it["gap_kinds"]) + ":")
        out.append(_q(it["what"]))
    out += ["", "## What the gate refuses of every hold now", ""]
    for w in doc["gate_says_every_hold"]:
        out.append(_q(w))
    out += ["", "## Scholar review packs", "", "| Pack | Holds | Status | sha256 |", "|---|---|---|---|"]
    for s in doc["scholar_packs"]:
        out.append(f"| {s['id']} | {', '.join(s['hold_ids'])} | {s['status']} | `{s['digest'][:16]}` |")
    return "\n".join(out) + "\n"


def outputs(doc: dict) -> dict:
    files = {JSON_OUT: json.dumps(doc, indent=1, ensure_ascii=False) + "\n", MD_OUT: summary_md(doc)}
    for p in doc["holds"]:
        files[PACKS / f"{p['id']}.md"] = hold_md(p)
    for s in doc["scholar_packs"]:
        files[SCHOLAR_PACKS / f"{s['id']}.md"] = scholar_md(s)
    bad = [f"{k.name}: {ln[:80]}" for k, v in files.items() if k.suffix == ".md" for ln in R.own_words(v)]
    if bad:
        raise ValueError("a pack's own words assert what IVVA never may: " + "; ".join(bad[:5]))
    return files


def _commit():
    try:
        head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True,
                              timeout=20).stdout.strip()
        dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=no"],
                               capture_output=True, text=True, timeout=60).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return None, "git is not on this machine"
    return (head or None), dirty


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="IVVA's hold-release preparation (G122)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("render")
    sub.add_parser("check")
    sub.add_parser("below-e1")
    sh = sub.add_parser("show")
    sh.add_argument("hold", nargs="?")
    dr = sub.add_parser("draft")
    dr.add_argument("--commit")
    a = ap.parse_args(argv)
    try:
        if a.cmd in ("render", "check", "below-e1"):
            doc = R.build(index=_index())
        elif a.cmd == "show":
            at, _ = _commit()
            doc = R.build(index=_index(), commit=at)
        else:
            at, dirty = _commit()
            want = (a.commit or at or "").strip().lower()
            if not at or want != at or dirty:
                print("REFUSED - a draft is for an exact clean commit: check that commit out, with no tracked file "
                      "changed, and run this again", file=sys.stderr)
                return 2
            print(json.dumps(R.manifest_draft(at), indent=1, ensure_ascii=False))
            return 0
    except R.NotRead as e:
        print(f"REFUSED - {e}; " + "examined nothing, so nothing was written", file=sys.stderr)
        return 2
    if a.cmd == "show":
        sel = [p for p in doc["holds"] if not a.hold or p["id"] == a.hold]
        if not sel:
            print(f"REFUSED - {a.hold} is not a hold of the register: {R.NOTHING}", file=sys.stderr)
            return 2
        print(json.dumps({"commit": doc["commit"], "holds": sel}, indent=1, ensure_ascii=False))
        return 0
    if a.cmd == "below-e1":
        low = [p["id"] for p in doc["holds"] if p["top_class"] < "E2"]
        if low:
            print(f"{len(low)} hold(s) have no evidence above E1 (a guard, a counted run or a reproduction is the "
                  f"gap): {', '.join(low)}")
            return 1
        return 0
    files = outputs(doc)
    if a.cmd == "render":
        SCHOLAR_PACKS.mkdir(parents=True, exist_ok=True)
        for old in list(PACKS.glob("*.md")) + list(SCHOLAR_PACKS.glob("*.md")):
            if old not in files:
                old.unlink()
        for path, text in files.items():
            path.write_text(text, encoding="utf-8", newline="\n")
        print(f"rendered {len(files)} file(s): {len(doc['holds'])} holds, {len(doc['scholar_packs'])} scholar packs")
        return 0
    stale = [str(p.relative_to(ROOT)) for p, t in files.items()
             if not p.is_file() or p.read_text(encoding="utf-8") != t]
    stale += [str(p.relative_to(ROOT)) for p in list(PACKS.glob("*.md")) + list(SCHOLAR_PACKS.glob("*.md"))
              if p not in files]
    for s in stale:
        print(f"{s} is not what scripts/hold_readiness.py render writes")
    if stale:
        print(f"{len(stale)} problem(s)")
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
