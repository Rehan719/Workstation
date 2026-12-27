"""W2809 (V12, P13.16; merged round G43) - THE REGULATORY APPLICABILITY REGISTER, CHECKED; ITS RELEASE ROWS KEPT.

    python scripts/regulatory_register.py --check     # exit 1 with every problem; 2 when the register holds no row
    python scripts/regulatory_register.py items       # add each missing release item (narrowing only); never removes

docs/REGULATORY_APPLICABILITY.json holds one row per (activity, jurisdiction): the obligation class, the primary
sources read so far (ids of docs/SOURCES.json, which carry the date each was read), the professional who would answer
it, and its status. It is information for the Owner, not advice, and it claims nothing.

THE RULES (P13.16 ACCEPT):
  (1) a row is never "not required" from absence: a status is one of STATUSES; "resolved-by-professional" and
      "not-identified" stand only with the Owner's dated record of a professional's answer (owner_record: kind,
      sha256 digest of the document kept on the Owner's machine, the day) AND a dated primary source (a SOURCES row
      with its read_on); the words "not required" and "not applicable" are refused anywhere in a row;
  (2) the coverage: every money kind, Care's medical-purpose question, children's online safety, data protection and
      Law's reserved activities have a row (REQUIRED_COVERS);
  (3) each row not resolved keeps an item of kind "regulatory" open in docs/BEFORE_PUBLIC_RELEASE.json for the
      features it touches (G121: a row's `holds`, `every`, `surfaces` and `basis` are that as data, derived from the
      holds' census facts by scripts/touch_census.py, which renders `touches` from them); `items` only ever adds such an item (a signed-off item while its
      row is unresolved is a problem: only the Owner's records move a status).
No rule decides a legal question, nothing here sets a switch or a hold, and nothing is sent anywhere; no row claims
compliance, certification or lawfulness (CLAIM).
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
REGISTER = ROOT / "docs" / "REGULATORY_APPLICABILITY.json"
SOURCES = ROOT / "docs" / "SOURCES.json"
RELEASE_LIST = ROOT / "docs" / "BEFORE_PUBLIC_RELEASE.json"
KIND = "regulatory"
STATUSES = ("unresolved", "resolved-by-professional", "not-identified")
RESOLVED = ("resolved-by-professional", "not-identified")
JURISDICTIONS = ("UK", "England and Wales", "Scotland", "Northern Ireland", "EU")
MONEY_KINDS = ("simulated-wst", "subscription", "marketplace", "custody", "investment", "tokenisation", "swf")
REQUIRED_COVERS = tuple(f"money:{k}" for k in MONEY_KINDS) + (
    "care:medical-purpose", "children:online-safety", "data-protection", "law:reserved-activities")
ROW_KEYS = ("id", "activity", "jurisdiction", "obligation_class", "sources", "professional", "status", "covers",
            "touches", "note", "release_item")
OPTIONAL_KEYS = ("trigger", "owner_record",
                 #  G121 (P18.14 clauses 1-2): the touched holds as data; scripts/touch_census.py derives and checks them
                 "holds", "every", "surfaces", "basis",
                 #  G137b (FU-3107): drafted for the Owner's confirmation; scripts/touch_census.py drafts and checks them
                 "intended_purpose", "customer_group", "data_classes", "decision_owner")
REFUSED_WORDS = re.compile(r"(?i)\bnot[\s-]+(?:required|applicable)\b")
CLAIM = re.compile(r"(?i)\b(?:complian(?:t|ce)|complies|certified|certification|lawful|accredited|"
                   r"meets (?:the|all) (?:requirements|obligations))\b")
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
CONDITION = ("a professional's answer recorded by the Owner's dated record (the row's status resolved-by-professional "
             "or not-identified, with a dated primary source), or the Owner's dated record that the release opens "
             "nothing the row touches; and then the Owner's sign-off of this item")


def _read(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _day(v: Any) -> bool:
    try:
        return isinstance(v, str) and datetime.date.fromisoformat(v).isoformat() == v
    except ValueError:
        return False


def dated_sources(sources: Dict[str, Any]) -> Dict[str, str]:
    """SOURCES ids read and dated (a read_on day and a status that is not named_not_read)."""
    return {r["id"]: r["read_on"] for r in sources.get("rows") or [] if isinstance(r, dict)
            and _day(r.get("read_on")) and r.get("status") not in ("named_not_read", None)}


def release_item(row: Dict[str, Any]) -> Dict[str, Any]:
    """The item a row not resolved keeps open in the one activation and release list."""
    return {"what": row["release_item"], "kind": KIND,
            "where": f"docs/REGULATORY_APPLICABILITY.json (row {row['id']}: {row['activity']})",
            "condition": CONDITION, "holds": row["touches"], "built": True, "status": "open",
            "hold_ids": []}    # B1 (FU-2310): names no hold, so it gates every hold until resolved


def _texts(row: Dict[str, Any]) -> str:
    return json.dumps({k: v for k, v in row.items() if k != "owner_record"}, ensure_ascii=False)


def problems(doc: Dict[str, Any], sources: Dict[str, Any], bpr: Optional[Dict[str, Any]]) -> List[str]:
    out: List[str] = []
    rows = doc.get("rows")
    if not isinstance(rows, list):
        return ["the register holds no list of rows"]
    known = {r.get("id") for r in sources.get("rows") or [] if isinstance(r, dict)}
    dated = dated_sources(sources)
    seen, covered = set(), set()
    items = {i.get("what"): i for i in (bpr or {}).get("items") or [] if isinstance(i, dict)}
    for r in rows:
        if not isinstance(r, dict) or not set(ROW_KEYS) <= set(r) or set(r) - set(ROW_KEYS) - set(OPTIONAL_KEYS):
            out.append(f"a row is not exactly {', '.join(ROW_KEYS)} (and optionally {', '.join(OPTIONAL_KEYS)}): "
                       f"{str(r)[:80]}")
            continue
        rid = r["id"]
        if rid in seen:
            out.append(f"{rid}: named twice")
        seen.add(rid)
        if r["jurisdiction"] not in JURISDICTIONS:
            out.append(f"{rid}: the jurisdiction {r['jurisdiction']!r} is not one of {', '.join(JURISDICTIONS)}")
        if r["status"] not in STATUSES:
            out.append(f"{rid}: the status {r['status']!r} is not one of {', '.join(STATUSES)} (never 'not required' "
                       "from absence)")
        if REFUSED_WORDS.search(_texts(r)):
            out.append(f"{rid}: says 'not required' or 'not applicable': a row is unresolved until a professional "
                       "answers it, and the answer is the Owner's record")
        if CLAIM.search(_texts(r)):
            out.append(f"{rid}: claims compliance, certification or lawfulness: the register claims nothing")
        if not isinstance(r["sources"], list) or [s for s in r["sources"] if s not in known]:
            out.append(f"{rid}: a source is not a row of docs/SOURCES.json")
        if not (isinstance(r["covers"], list) and r["covers"]):
            out.append(f"{rid}: covers nothing")
        else:
            covered.update(r["covers"])
        if r["release_item"] != f"the applicability row {rid} resolved by a professional's answer":
            out.append(f"{rid}: its release item is not named for it")
        if r["status"] in RESOLVED:
            rec = r.get("owner_record")
            if not (isinstance(rec, dict) and set(rec) == {"kind", "digest", "on"} and _HEX64.match(
                    str(rec.get("digest"))) and _day(rec.get("on")) and isinstance(rec.get("kind"), str)):
                out.append(f"{rid}: {r['status']} without the Owner's dated record of a professional's answer "
                           "(owner_record: kind, digest, on)")
            if not [s for s in r["sources"] if s in dated]:
                out.append(f"{rid}: {r['status']} without a dated primary source")
        elif "owner_record" in r:
            out.append(f"{rid}: unresolved and carries an owner_record")
        if bpr is not None:
            it = items.get(r["release_item"])
            if r["status"] not in RESOLVED:
                if it is None:
                    out.append(f"{rid}: unresolved, and its item is not in docs/BEFORE_PUBLIC_RELEASE.json")
                elif it.get("kind") != KIND or it.get("status") != "open":
                    out.append(f"{rid}: unresolved, and its release item is not an open {KIND} item")
    for c in REQUIRED_COVERS:
        if c not in covered:
            out.append(f"no row covers {c}")
    if bpr is not None:
        named = {r.get("release_item") for r in rows if isinstance(r, dict)}
        for w, i in items.items():
            if i.get("kind") == KIND and w not in named:
                out.append(f"the release item {w!r} names no row of the register")
    return out


def add_items(doc: Dict[str, Any], path: Path = RELEASE_LIST) -> int:
    """Narrowing only: each unresolved row's missing item appended; nothing removed or changed."""
    bpr = _read(path)
    have = {i.get("what") for i in bpr.get("items") or [] if isinstance(i, dict)}
    new = [release_item(r) for r in doc.get("rows") or [] if isinstance(r, dict)
           and r.get("status") not in RESOLVED and r.get("release_item") not in have]
    if new:
        bpr["items"] = list(bpr.get("items") or []) + new
        path.write_text(json.dumps(bpr, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return len(new)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="the regulatory applicability register (W2809)")
    ap.add_argument("cmd", nargs="?", default="check", choices=["check", "items"])
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    doc = _read(REGISTER)
    if not doc.get("rows"):
        print("examined nothing: the register holds no row")
        return 2
    if a.cmd == "items" and not a.check:
        print(f"added {add_items(doc)} release item(s); none removed")
        return 0
    got = problems(doc, _read(SOURCES), _read(RELEASE_LIST))
    for p in got:
        print(f"PROBLEM - {p}")
    print("ok" if not got else f"{len(got)} problem(s)")
    return 1 if got else 0


if __name__ == "__main__":
    sys.exit(main())
