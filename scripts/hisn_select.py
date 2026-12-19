"""G65 rider (the Owner's rulings of 2026-12-18: ~17:10, and "utilise all as appropriate"; FU-2884) - CHOOSE THE
KEPT SELECTION OF HISN AL-MUSLIM BY THE OWNER'S CRITERIA, then fetch only the chosen entries.

Run ONCE, by the Owner, on the development worker (WS_LOOP_WORKER=on) at the next laptop sitting, with the API key in
the machine's environment (SUNNAH_API_KEY) and SOURCE_FETCH=true set for that one run only:

    WS_LOOP_WORKER=on SOURCE_FETCH=true python scripts/hisn_select.py --as <the account running it>

What it does, in order, every request through the one gate (agentic_core/science/egress.py fetch_source, the
source-fetch lane, with all its refusals: the PERMITTED_USE row's admission with the Owner's dated decision, the Owner's
stop of everything, the circuit and the day's cap):
  1. reads the collection's list of topics ONCE (hisn_topics: each topic's number, English title and its first and last
     entry numbers); all 132 topics must be in it, or nothing is chosen;
  2. marks a topic CORE when its title holds, as whole words, the words of a daily-essentials topic of the criteria
     (docs/HISN_SELECTION.json "criteria"; the first that matches; at most 3 source topics a criteria topic);
  3. reads each CORE topic ONE REQUEST PER TOPIC (hisn_topic), never the full text of the whole book: within it the
     shorter entries first (the shortest Arabic, then the source's own order); every other topic is not read, its
     single most commonly used entry being its first in the source's own order;
  4. chooses: COVERAGE first, one entry for every one of the 132 topics; then the core topics, in the criteria's order,
     up to 3 entries each, until 150 in all (a selection, never the whole collection);
  5. writes the REFERENCES ONLY into docs/HISN_SELECTION.json (core topics labelled in the Owner's words, others by
     number; their scholar empty until a scholar on the roster confirms them), for a reviewed commit: no text read in
     step 3, and no title of the source, is kept;
  6. fetches only the selected entries into the data store (worship/hisn_fetch.py run), never the repository.
It prints counts and fixed sentences only: no text of the source, no key. It refuses to replace a selection that holds
entries unless --replace is given. Nothing calls it: it is the Owner's command. The selection it writes is adopted by the
Owner's rulings of 2026-12-18; a scholar on the roster confirms it, and approves each entry's exact text (H09), before
the public release; the public is shown nothing until then.
"""
from __future__ import annotations

import datetime
import os
import pathlib
import re
import sys
from typing import Any, Dict, List, Optional, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

MAX_SOURCE_TOPICS = 3
CHOSEN_BY = "the Owner's rulings of 2026-12-18, by their criteria (scripts/hisn_select.py)"
NOT_WORKER = ("refused: the selection is chosen only on the development worker (WS_LOOP_WORKER=on), by the Owner's "
              "command, never in a learner-facing process")
HAS_ENTRIES = "refused: the selection already holds entries; run with --replace to choose it again"
NO_INDEX = ("refused: the list of topics could not be read in the shape expected, naming each of the 132 topics once, so "
            "nothing is chosen or written")


def where_refused() -> Optional[str]:
    from agentic_core.science import egress
    if egress.learner_facing_process() or os.environ.get("WS_LOOP_WORKER") != "on":
        return NOT_WORKER
    return None


def _en(items: Any, key: str) -> Optional[str]:
    hits = [i.get(key) for i in items or [] if isinstance(i, dict) and i.get("lang") == "en"
            and isinstance(i.get(key), str) and i[key].strip()]
    return hits[0] if hits else None


def source_topics(answer: Any) -> List[Tuple[int, str, int, int]]:
    """[(the topic's number, its English title, its first entry, its last entry)] from the list answer, in the source's
    order; [] unless it names each of the 132 topics once in the shape expected."""
    from agentic_core.religious_domain.worship import hisn
    data = answer.get("data") if isinstance(answer, dict) else None
    out = []
    for b in data if isinstance(data, list) else []:
        if not isinstance(b, dict):
            return []
        num, lo, hi = (str(b.get(k) or "") for k in ("bookNumber", "hadithStartNumber", "hadithEndNumber"))
        title = _en(b.get("book"), "name")
        if not (all(re.fullmatch(r"[1-9][0-9]{0,2}", x) for x in (num, lo, hi)) and title
                and int(num) <= hisn.SOURCE_TOPICS and int(lo) <= int(hi) <= hisn.ENTRIES):
            return []
        out.append((int(num), title, int(lo), int(hi)))
    if sorted(t[0] for t in out) != list(range(1, hisn.SOURCE_TOPICS + 1)):
        return []
    return out


def match(criteria: Dict[str, Any], topics: List[Tuple[int, str, int, int]]) -> Dict[int, str]:
    """{source topic number: criteria topic id} for the CORE topics: each source topic to the FIRST criteria topic whose
    words appear in its title as whole words; at most MAX_SOURCE_TOPICS a criteria topic, in the source's order."""
    out: Dict[int, str] = {}
    took: Dict[str, int] = {}
    for num, title, _lo, _hi in topics:
        low = title.lower()
        for t in criteria["topics"]:
            if any(re.search(r"\b" + re.escape(w) + r"\b", low) for w in t["match"]):
                if took.get(t["id"], 0) < MAX_SOURCE_TOPICS:
                    out[num] = t["id"]
                    took[t["id"]] = took.get(t["id"], 0) + 1
                break
    return out


def entries_of(answer: Any, lo: int, hi: int) -> List[int]:
    """The topic's entry numbers (within its first and last), the shorter Arabic first, then the source's order; the
    text itself is read for its length only and not kept."""
    data = answer.get("data") if isinstance(answer, dict) else None
    out = []
    for h in data if isinstance(data, list) else []:
        num = str(h.get("hadithNumber") or "") if isinstance(h, dict) else ""
        ar = [i.get("body") for i in h.get("hadith") or [] if isinstance(i, dict) and i.get("lang") == "ar"
              and isinstance(i.get("body"), str) and i["body"].strip()] if isinstance(h, dict) else []
        if re.fullmatch(r"[1-9][0-9]{0,2}", num) and lo <= int(num) <= hi and ar:
            out.append((len(ar[0]), int(num)))
    return [n for _l, n in sorted(out)]


def choose(criteria: Dict[str, Any], topics: List[Tuple[int, str, int, int]], core: Dict[int, str],
           ranked: Dict[int, List[int]], cap: int, core_cap: int) -> List[Tuple[int, int]]:
    """[(source topic number, entry number)]: one for every topic first (a core topic's best ranked entry, any other's
    first in the source's order), then the core topics' next entries in the criteria's order, at most core_cap a core
    topic, cap in all, no entry twice."""
    chosen: List[Tuple[int, int]] = []
    seen = set()
    for num, _t, lo, _hi in topics:
        for n in (ranked.get(num) or []) + [lo]:
            if n not in seen:
                seen.add(n)
                chosen.append((num, n))
                break
    for t in criteria["topics"]:
        for num in [x for x, _t, _lo, _hi in topics if core.get(x) == t["id"]]:
            have = sum(1 for tn, _n in chosen if tn == num)
            for n in ranked.get(num) or []:
                if len(chosen) >= cap or have >= core_cap:
                    break
                if n in seen:
                    continue
                seen.add(n)
                chosen.append((num, n))
                have += 1
    return chosen


def run(principal: Dict[str, Any], replace: bool = False, path: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    from agentic_core.religious_domain.worship import hisn, hisn_fetch
    from agentic_core.science import egress
    why = where_refused()
    if why:
        return {"ok": False, "said": why}
    try:
        sel = hisn.read_selection(path)
    except (hisn.Malformed, OSError, ValueError) as exc:
        return {"ok": False, "said": f"the selection could not be read ({exc.__class__.__name__})"}
    if sel["entries"] and not replace:
        return {"ok": False, "said": HAS_ENTRIES}
    crit = sel["criteria"]
    ans = egress.fetch_source(hisn.PROVIDER, "hisn_topics", {}, principal=principal)
    if not ans.get("ok"):
        return {"ok": False, "said": ans.get("said") or "unknown", "requests": 1}
    topics = source_topics(ans.get("json"))
    if not topics:
        return {"ok": False, "said": NO_INDEX, "requests": 1}
    core = match(crit, topics)
    ranked: Dict[int, List[int]] = {}
    requests = 1
    for num, _title, lo, hi in topics:
        if num not in core:
            continue
        got = egress.fetch_source(hisn.PROVIDER, "hisn_topic", {"topic": num}, principal=principal)
        requests += 1
        if not got.get("ok"):
            return {"ok": False, "said": got.get("said") or "unknown", "requests": requests}
        ranked[num] = entries_of(got.get("json"), lo, hi)
    picks = choose(crit, topics, core, ranked, hisn.CAP, hisn.CORE_TOPIC_CAP)
    labels = {t["id"]: t["label"] for t in crit["topics"]}
    today = datetime.date.today().isoformat()
    new = dict(sel, topics=[{"id": f"hisn-topic-{num}", "version": 1,
                             "label": (f"{labels[core[num]]} (topic {num})" if num in core
                                       else f"Hisn al-Muslim, topic {num}"),
                             "scholar": "", "source_topic": num, "core": core.get(num)} for num, *_r in topics],
               entries=[{"ref": f"hisn:{n}", "topic_id": f"hisn-topic-{num}", "chosen_on": today,
                         "chosen_by": CHOSEN_BY} for num, n in picks])
    hisn.write_selection(new, path)
    fetched = hisn_fetch.run(principal)
    return {"ok": bool(fetched.get("ok")), "said": "chosen by the Owner's criteria and written for a reviewed commit",
            "requests": requests, "topics": len(topics), "core": len(core), "entries": len(picks),
            "kept": fetched.get("kept", 0), "fetch": fetched.get("outcomes") or {}, "fetch_said": fetched.get("said")}


def main(argv: Optional[List[str]] = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="hisn_select", description="choose the kept selection of Hisn al-Muslim by the "
                                 "Owner's criteria, then fetch only the chosen entries")
    ap.add_argument("--as", dest="who", required=True, help="the account running the command (the principal)")
    ap.add_argument("--replace", action="store_true", help="choose again over a selection that holds entries")
    args = ap.parse_args(argv)
    out = run({"username": args.who}, replace=args.replace)
    print(out["said"])
    if out["ok"]:
        print(f"  requests to the source: {out['requests']}; topics: {out['topics']} ({out['core']} core); "
              f"entries: {out['entries']}; kept in the data store: {out['kept']}")
        for said, count in sorted(out["fetch"].items()):
            print(f"  {count}: {said}")
        print("  next: review docs/HISN_SELECTION.json (references only) and commit it; a scholar on the roster "
              "confirms it before the public release")
    return 0 if out["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
