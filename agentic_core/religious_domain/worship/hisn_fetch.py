"""G65 (P6.6 clause 5) - THE FETCH OF THE KEPT SELECTION: a command for the development worker or the server, never a
learner's request.

`python -m agentic_core.religious_domain.worship.hisn_fetch --as <the account running it>` fetches each entry of the
selection (docs/HISN_SELECTION.json), ONE BY ONE AND BY REFERENCE, and keeps what comes back in the data store
(hisn.put_entries): the reference, the link, the time it was fetched, and the Arabic and the English each exactly as
answered (the Owner's ruling of 2026-12-18: the English is included; who sees it is decided at display by the
selection's two English gates, never here). Nothing outside the selection is asked for: no list, topic or collection is
ever fetched by this command (the book, its chapters and its entries' pages are read only by scripts/hisn_select.py,
G67). An entry's id is 1 to 267, or "75a" exactly as the source writes it (hisn.number_of; the gate takes no other).

REFUSED: in a learner-facing process (the web application loaded in it); on a machine that is neither the development
worker (WS_LOOP_WORKER=on) nor the server (WS_MACHINE_ROLE=release); and by every step of the one gate it sends through
(agentic_core/science/egress.py fetch_source, the source-fetch lane): SOURCE_FETCH exactly "true" (no tracked file sets
it), the one admission order's outbound rule, the PERMITTED_USE row's admission with the Owner's dated decision (false
as shipped), the terms row current and naming the host, the circuit and the day's cap. The key (SUNNAH_API_KEY, the
Owner's, from the machine's environment) is read by the gate at the call, sent in its header and never printed, logged,
kept or said; this command reports counts and the gate's fixed sentences only. No route, page or job calls it.
"""
from __future__ import annotations

import os
import sys
import time
from typing import Any, Dict, List, Optional

from agentic_core.religious_domain.worship import hisn

NOT_HERE = ("refused: the selection is fetched only on the development worker (WS_LOOP_WORKER=on) or the server "
            "(WS_MACHINE_ROLE=release), by a command, never in a learner-facing process")
NO_ARABIC = "the answer held no Arabic text for the entry"
NO_LINK = "the entry's link could not be made, so it is not kept"


def where_refused() -> Optional[str]:
    from agentic_core.science import egress
    if egress.learner_facing_process():
        return NOT_HERE
    if os.environ.get("WS_LOOP_WORKER") == "on" or os.environ.get("WS_MACHINE_ROLE") == "release":
        return None
    return NOT_HERE


def _text(data: Any, lang: str) -> Optional[str]:
    """The body the source answered for `lang`, exactly as answered (one item of the answer's hadith list)."""
    items = data.get("hadith") if isinstance(data, dict) else None
    hits = [i.get("body") for i in items or [] if isinstance(i, dict) and i.get("lang") == lang
            and isinstance(i.get("body"), str) and i["body"].strip()]
    return hits[0] if len(hits) == 1 else None


def run(principal: Dict[str, Any]) -> Dict[str, Any]:
    """Fetch every entry of the selection by reference and keep them. Answers counts and fixed sentences only."""
    from agentic_core.science import egress
    why = where_refused()
    if why:
        return {"ok": False, "said": why, "kept": 0}
    try:
        sel = hisn.read_selection()
    except (hisn.Malformed, OSError, ValueError) as exc:
        return {"ok": False, "said": f"the selection could not be read ({exc.__class__.__name__})", "kept": 0}
    fetched: List[Dict[str, Any]] = []
    outcomes: Dict[str, int] = {}
    for e in sel["entries"]:
        n = hisn.number_of(e["ref"])
        ans = egress.fetch_source(hisn.PROVIDER, "hisn_entry", {"number": n}, principal=principal)
        said = ans.get("said") or ans.get("kind") or "unknown"
        if ans.get("ok"):
            ar = _text(ans.get("json"), "ar")
            link = hisn.entry_link(n)
            if ar is None:
                said = NO_ARABIC
            elif link is None:
                said = NO_LINK
            else:
                rec = {"ref": f"hisn:{n}", "number": n, "link": link, "credit": hisn.CREDIT,
                       "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                       "arabic": ar, "arabic_sha256": hisn.digest(ar), "english": None}
                en = _text(ans.get("json"), "en")
                if en is not None:
                    rec.update(english=en, english_sha256=hisn.digest(en))
                fetched.append(rec)
                said = "kept"
        outcomes[said] = outcomes.get(said, 0) + 1
        if not ans.get("ok") and ans.get("said") in (egress.SOURCE_OFF, egress.SOURCE_LEARNER, egress.NO_KEY,
                                                     egress.NO_DECISION, egress.TERMS_NOT_CURRENT, egress.OFF):
            break                                   # the gate refuses every entry alike: ask no more
    kept = hisn.put_entries(fetched, sel) if fetched else len(hisn.read_store())
    return {"ok": bool(fetched) or not sel["entries"], "said": "fetched by reference", "outcomes": outcomes,
            "kept": kept}


def main(argv: Optional[List[str]] = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="hisn_fetch", description="fetch the kept selection of Hisn al-Muslim by reference")
    ap.add_argument("--as", dest="who", required=True, help="the account running the command (recorded as the principal)")
    args = ap.parse_args(argv)
    out = run({"username": args.who})
    print(f"{out['said']}; kept now: {out['kept']}")
    for said, count in sorted((out.get("outcomes") or {}).items()):
        print(f"  {count}: {said}")
    return 0 if out["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
