"""THE FEE POSTINGS RECONCILED - every platform-fee posting checked against the rule of the price version it names.

W1786 (merged round M38, P5.2; FU-1979). READ ONLY: this script writes nothing, anywhere. It reads a data root (the
--data-root given, else the DATA_DIR the platform reads) and the price catalogue (agentic_core/economy/
price_catalogue.json unless --catalogue names a test copy), and answers, for each entity's ledger:

- each posting of the platform's fee (source cycle_platform_fee) recomputed from its own cycle's recorded inputs (the
  intake, the declared costs and the prudential reserve posted before it in the same cycle: the profit is the intake
  less the costs and the reserve, never below zero) under the rule of the version its terms name, and compared with
  the amount posted: RECONCILED, or DIFFERS (an amount altered by hand, or posted under a rule that takes no fee);
- a posting made before postings named their terms (W1782) is UNRECORDED, read as the version the catalogue says
  unrecorded records read as (v1-ruled-2026), and checked under it, labelled so;
- a posting whose terms name a version the catalogue does not hold, or a digest that is not that version's (now or
  before an act a round recorded on it: price_catalogue.EARLIER_DIGESTS), is NOT RESOLVED: listed, never guessed;
- a posting whose cycle's inputs are not on the ledger is NOT RESOLVED too, with what is missing;
- the entity's terms at the posting's time (price_catalogue.terms_of) when they name another version than the posting:
  listed; and every entity on the roster whose terms cannot be read: listed, with why, no guess.

Exit 0 when every posting reconciles and every entity's terms are read; 1 when anything is listed; 2 when it examined
nothing (no ledger and no roster under the root) or could not read the catalogue. The Owner may run it on the server:
    python scripts/pricing_reconcile.py --data-root /path/to/data [--json]
Nothing is charged, posted, repaired or rewritten: what is listed is for a person to read.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FEE = "cycle_platform_fee"
INPUTS = ("cycle_intake", "cycle_costs", "cycle_reserve")


def _read_json(path: Path):
    """A file read whole (strict UTF-8 JSON), or None with why: the script never repairs or rewrites what it reads."""
    try:
        raw = path.read_bytes()
    except OSError as e:
        return None, f"could not be read ({type(e).__name__})"
    if raw.startswith(b"\xef\xbb\xbf"):
        return None, "a byte-order mark in front of the JSON"
    try:
        return json.loads(raw.decode("utf-8")), None
    except (UnicodeDecodeError, ValueError) as e:
        return None, f"is not readable JSON ({type(e).__name__})"


def _cycle_inputs(postings, i):
    """The recorded inputs of the cycle whose fee is postings[i]: the latest intake before it, and the costs and the
    reserve posted between that intake and the fee. {} with what is missing when they are not on the ledger."""
    seen = {}
    for j in range(i - 1, -1, -1):
        p = postings[j]
        src = p.get("source") if isinstance(p, dict) else None
        if src == FEE:
            break                                # the previous cycle's fee: this cycle's inputs were not found
        if src in INPUTS and src not in seen:
            seen[src] = p
        if src == "cycle_intake":
            break
    missing = [s for s in ("cycle_intake", "cycle_reserve") if s not in seen]
    return seen, missing


def _money(v):
    return round(float(v), 2) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def reconcile(data_root: Path, catalogue: Path | None = None) -> dict:
    os.environ["DATA_DIR"] = str(data_root)
    os.environ["WORKSTATION_DATA_DIR"] = str(data_root)
    sys.path.insert(0, str(ROOT))
    from agentic_core.economy import price_catalogue as _pc
    cat = _pc.load(catalogue)                     # CatalogueRefused propagates: nothing is reconciled against a guess
    by_id = {v["id"]: v for v in cat["versions"]}
    out = {"data_root": data_root.as_posix(), "catalogue": (catalogue or _pc.PATH).as_posix(),
           "writes": "nothing", "ledgers": 0, "postings": 0, "reconciled": [], "differs": [], "unresolved": [],
           "unrecorded_checked_as": cat["unrecorded_reads_as"], "terms_differ": [], "entities_unresolved": [],
           "ledgers_unread": []}
    roster_path = data_root / "living_vsbs.json"
    roster = {}
    if roster_path.exists():
        roster, why = _read_json(roster_path)
        if why or not isinstance(roster, dict):
            out["entities_unresolved"].append({"vsb_id": None, "why": f"the roster {why or 'is not an object'}"})
            roster = {}
    out["entities"] = len(roster)
    for vid, rec in sorted(roster.items()):
        try:
            _pc.terms_of(rec if isinstance(rec, dict) else vid)
        except _pc.CatalogueRefused as e:
            out["entities_unresolved"].append({"vsb_id": vid, "why": "; ".join(e.reasons)[:300]})
    ledgers = sorted((data_root / "economy").glob("*_ledger.json")) if (data_root / "economy").is_dir() else []
    for lp in ledgers:
        vid = lp.name[:-len("_ledger.json")]
        data, why = _read_json(lp)
        if why or not isinstance(data, dict) or not isinstance(data.get("postings"), list):
            out["ledgers_unread"].append({"vsb_id": vid, "why": why or "holds no list of postings"})
            continue
        out["ledgers"] += 1
        postings = data["postings"]
        rec = roster.get(vid) if isinstance(roster.get(vid), dict) else None
        for i, p in enumerate(postings):
            if not isinstance(p, dict) or p.get("source") != FEE:
                continue
            out["postings"] += 1
            row = {"vsb_id": vid, "posting_id": p.get("posting_id"), "at": p.get("ts"), "posted_wst": _money(p.get("amount"))}
            tag = p.get("terms")
            if tag is None:
                version_id, row["terms"] = cat["unrecorded_reads_as"], f"UNRECORDED, read as {cat['unrecorded_reads_as']}"
            elif (isinstance(tag, dict) and tag.get("version") in by_id
                  and _pc.digest_names(tag["version"], tag.get("digest"), by_id[tag["version"]])):
                version_id, row["terms"] = tag["version"], tag["version"]
            else:
                out["unresolved"].append({**row, "why": (f"its terms {json.dumps(tag)[:200]} name no version and "
                                                         f"digest the catalogue holds; not guessed")})
                continue
            inputs, missing = _cycle_inputs(postings, i)
            if missing:
                out["unresolved"].append({**row, "terms": row["terms"], "why": (
                    f"its cycle's {' and '.join(missing)} are not on the ledger before it; not recomputed")})
                continue
            revenue = _money(inputs["cycle_intake"].get("amount"))
            costs = _money((inputs.get("cycle_costs") or {}).get("amount", 0.0))
            reserves = _money(inputs["cycle_reserve"].get("amount"))
            if None in (revenue, costs, reserves, row["posted_wst"]):
                out["unresolved"].append({**row, "why": "an amount of the cycle is not a number; not recomputed"})
                continue
            profit = round(max(0.0, revenue - costs - reserves), 2)
            fee_terms = by_id[version_id]["entity_fee"]
            if fee_terms["mode"] == "profit_share_taken_first":
                expected = round(profit * _pc.rate_of(fee_terms["rate"]), 2)
                rule = f"{fee_terms['rate']} of the profit ({profit:.2f}), taken first"
            else:
                expected, rule = 0.0, f"{version_id} takes no fee ({fee_terms['mode']}): no fee is posted under it"
            row.update(expected_wst=expected, rule=rule,
                       inputs={"intake": revenue, "costs": costs, "reserve": reserves, "profit": profit})
            (out["reconciled"] if abs(expected - row["posted_wst"]) < 0.005 else out["differs"]).append(row)
            if rec is not None and isinstance(p.get("ts"), str):
                try:
                    now = _pc.terms_of(rec, p["ts"])
                except _pc.CatalogueRefused as e:
                    now = {"version": None, "says": "; ".join(e.reasons)[:200]}
                if now["version"] != version_id:
                    out["terms_differ"].append({**row, "entity_terms_then": now["version"], "says": now.get("says")})
    out["listed"] = sum(len(out[k]) for k in ("differs", "unresolved", "terms_differ", "entities_unresolved",
                                              "ledgers_unread"))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Reconcile every platform-fee posting with its version's rule (read only)")
    ap.add_argument("--data-root", default=os.environ.get("DATA_DIR") or str(ROOT / "data"))
    ap.add_argument("--catalogue", default="", help="a test copy of the catalogue (default: the tracked one)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.data_root).resolve()
    if not root.is_dir():
        print(f"pricing_reconcile: examined nothing: {root.as_posix()} is not a directory", file=sys.stderr)
        return 2
    if not (root / "living_vsbs.json").exists() and not list((root / "economy").glob("*_ledger.json")
                                                             if (root / "economy").is_dir() else []):
        print(f"pricing_reconcile: examined nothing: no roster and no ledger under {root.as_posix()}", file=sys.stderr)
        return 2
    try:
        out = reconcile(root, Path(a.catalogue).resolve() if a.catalogue else None)
    except Exception as e:                       # noqa: BLE001 - the catalogue refused: said, nothing reconciled
        print(f"pricing_reconcile: the price catalogue could not be read, so nothing was reconciled: "
              f"{getattr(e, 'reasons', None) or type(e).__name__}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(out, indent=1, sort_keys=True))
    else:
        print(f"{out['postings']} fee posting(s) in {out['ledgers']} ledger(s), {out['entities']} entit(ies) on the "
              f"roster; read only, nothing written")
        print(f"  reconciled: {len(out['reconciled'])} (untagged postings read as {out['unrecorded_checked_as']})")
        for key, head in (("differs", "DIFFERS from its version's rule"), ("unresolved", "NOT RESOLVED"),
                          ("terms_differ", "posted under other terms than the entity's then"),
                          ("entities_unresolved", "an entity whose terms cannot be read"),
                          ("ledgers_unread", "a ledger that could not be read")):
            for r in out[key]:
                print(f"  {head}: {json.dumps(r, sort_keys=True)[:400]}")
    return 1 if out["listed"] else 0


if __name__ == "__main__":
    sys.exit(main())
