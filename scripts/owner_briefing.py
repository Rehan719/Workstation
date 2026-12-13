"""W2821a (V08a, P13.15 and P13.18's briefing part; merged round G43) - THE OWNER BRIEFING, MADE FROM THE REGISTERS.

    python scripts/owner_briefing.py render --out NEW.md [--date YYYY-MM-DD]   # to a new file; never over one
    python scripts/owner_briefing.py --check                                     # the template and the costs, checked

The briefing is made from the registers only: docs/BEFORE_PUBLIC_RELEASE.json (the one activation and release list),
docs/REGULATORY_APPLICABILITY.json (the questions waiting for a professional) and docs/briefing/OWNER_BRIEFING_COSTS.json
(the cost section, P13.15), into docs/briefing/OWNER_BRIEFING_TEMPLATE.md. In plain words. THE RULES, checked on what is
rendered (problems()):
  (1) no figure appears without a dated source or the Owner's dated record (P13.15 ACCEPT 1): every line carrying an
      amount carries its "[source: ...]" from an entry that has one; AI cost is never typed, only pointed to the ledger;
  (2) it names no adviser or organisation (ORGANISATION): a role ("a solicitor") only;
  (3) it claims no compliance, certification or lawfulness (CLAIM);
  (4) it connects to nothing: this module imports no network library (a census in the guard), and it sends nothing.
Outside dossiers are after launch (the merged plan): the briefing says none is prepared.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "docs" / "briefing" / "OWNER_BRIEFING_TEMPLATE.md"
COSTS = ROOT / "docs" / "briefing" / "OWNER_BRIEFING_COSTS.json"
RELEASE_LIST = ROOT / "docs" / "BEFORE_PUBLIC_RELEASE.json"
REGISTER = ROOT / "docs" / "REGULATORY_APPLICABILITY.json"
SOURCES = ROOT / "docs" / "SOURCES.json"
FIGURE = re.compile(r"[£$€]\s?\d|\b\d[\d,.]*\s?(?:GBP|USD|EUR|pounds?|dollars?|euros?|pence)\b|\b(?:GBP|USD|EUR)\s?\d",
                    re.IGNORECASE)
SOURCE_MARK = re.compile(r"\[source: (?:the Owner's record of \d{4}-\d{2}-\d{2}|[a-z0-9-]+, read \d{4}-\d{2}-\d{2})\]")
ORGANISATION = re.compile(
    r"\b(?:Ltd|LLP|plc|Limited|Inc|GmbH|Chambers|Solicitors|LLC|& Co|ICO|Ofcom|MHRA|FCA|SRA|HMRC|NHS|Companies House|"
    r"Information Commissioner|European Commission|Anthropic|OpenAI|Google|Stripe|Microsoft|Amazon)\b")
CLAIM = re.compile(r"(?i)\b(?:complian(?:t|ce)|complies|certified|certification|lawful|accredited)\b")
STATES = {"to_be_quoted": "to be quoted", "unsourced_estimate": "another model's unsourced estimate"}
AI_COST = ("AI cost: read from the spend ledger (python -m agentic_core.ai.balance_record show, and the administrator's "
           "ledger page), never typed here.")


def _read(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _source_mark(src: Dict[str, Any], sources: Dict[str, Any]) -> Optional[str]:
    """The entry's source as the line says it, or None when it is not a dated source or the Owner's dated record."""
    if not isinstance(src, dict):
        return None
    on = str(src.get("on") or "")
    try:
        datetime.date.fromisoformat(on)
    except ValueError:
        return None
    if src.get("kind") == "owner record":
        return f"[source: the Owner's record of {on}]"
    if src.get("kind") == "dated source":
        row = next((r for r in sources.get("rows") or [] if r.get("id") == src.get("id")), None)
        if row and row.get("read_on") == on:
            return f"[source: {row['id']}, read {on}]"
    return None


def cost_lines(costs: Dict[str, Any], sources: Dict[str, Any]) -> List[str]:
    out = [f"- {AI_COST}"]
    for e in costs.get("entries") or []:
        mark = _source_mark(e.get("source"), sources) if e.get("figure") else None
        if e.get("figure") and mark:
            out.append(f"- {e['what']}: {e['figure']} {mark}")
        else:
            state = STATES.get(str(e.get("state")), STATES["to_be_quoted"])
            out.append(f"- {e['what']}: {state}" + (f" ({e['said']})" if e.get("said") and not FIGURE.search(
                str(e["said"])) else ""))
    return out


def render(date: str, bpr: Dict[str, Any], register: Dict[str, Any], costs: Dict[str, Any],
           sources: Dict[str, Any], template: str) -> str:
    items = [i for i in bpr.get("items") or [] if isinstance(i, dict)]
    open_ = [i for i in items if i.get("status") != "signed off"]
    kinds: Dict[str, int] = {}
    for i in open_:
        kinds[str(i.get("kind") or "hold")] = kinds.get(str(i.get("kind") or "hold"), 0) + 1
    listing = [f"{len(open_)} of {len(items)} item(s) are open, none signed off by anyone but you:"] + [
        f"- {n} {k} item(s)" for k, n in sorted(kinds.items())]
    rows = [r for r in register.get("rows") or [] if isinstance(r, dict) and r.get("status") == "unresolved"]
    decisions = [f"- {r['activity']} ({r['jurisdiction']}): waits for {r['professional']}"
                 + (f"; {r['trigger']}" if r.get("trigger") else "") for r in rows] or ["- none is open"]
    act = [i for i in open_ if i.get("kind") == "activation"]
    activation = ["Run the pre-flight first (python scripts/organism_preflight.py): it checks and switches nothing. "
                  "The steps are in docs/DEPLOYMENT.md, in order."] + [f"- open: {i['what']}" for i in act]
    text = template
    for key, lines in (("{{list}}", listing), ("{{decisions}}", decisions), ("{{activation}}", activation),
                       ("{{costs}}", cost_lines(costs, sources))):
        text = text.replace(key, "\n".join(lines))
    return text.replace("{{date}}", date)


def problems(text: str) -> List[str]:
    out = []
    for ln in text.splitlines():
        if FIGURE.search(ln) and not SOURCE_MARK.search(ln):
            out.append(f"a figure with no dated source or Owner's record: {ln[:120]}")
    for m in sorted(set(ORGANISATION.findall(text))):
        out.append(f"names an organisation: {m}")
    for m in sorted(set(CLAIM.findall(text))):
        out.append(f"claims {m}")
    if "{{" in text:
        out.append("a placeholder is left unfilled")
    return out


def build(date: str) -> str:
    return render(date, _read(RELEASE_LIST), _read(REGISTER), _read(COSTS), _read(SOURCES),
                  TEMPLATE.read_text(encoding="utf-8"))


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="the Owner briefing (W2821a)")
    ap.add_argument("cmd", nargs="?", default="check", choices=["render", "check"])
    ap.add_argument("--out")
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    if not _read(REGISTER).get("rows"):
        print("examined nothing: the register holds no row")
        return 2
    text = build(a.date)
    bad = problems(text)
    for b in bad:
        print(f"PROBLEM - {b}")
    if a.cmd == "check" or a.check:
        print("ok" if not bad else f"{len(bad)} problem(s)")
        return 1 if bad else 0
    if bad:
        print("REFUSED: nothing written")
        return 1
    if not a.out:
        print("REFUSED: render needs --out NEW.md")
        return 2
    out = Path(a.out)
    if out.exists():
        print(f"REFUSED: {out} exists; the briefing is written to a new file")
        return 2
    out.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
