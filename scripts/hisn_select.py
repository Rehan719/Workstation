"""G65 rider (the Owner's rulings of 2026-12-18: ~17:10, and "utilise all as appropriate"; FU-2884) - CHOOSE THE
KEPT SELECTION OF HISN AL-MUSLIM BY THE OWNER'S CRITERIA, then fetch only the chosen entries.

Run ONCE, by the Owner, on the development worker (WS_LOOP_WORKER=on) at the next laptop sitting, with the API key in
the machine's environment (SUNNAH_API_KEY) and SOURCE_FETCH=true set for that one run only:

    python scripts/source_admission.py admit retrieval_sunnah_hisn      # G66: the Owner's dated decision, typed
    WS_LOOP_WORKER=on SOURCE_FETCH=true python scripts/hisn_select.py --as <the account running it>

What it does, in order, every request through the one gate (agentic_core/science/egress.py fetch_source, the
source-fetch lane, with all its refusals: the PERMITTED_USE row's admission with the Owner's dated decision, the Owner's
stop of everything, the circuit and the day's cap):
  1. reads the collection's list of topics ONCE (hisn_topics: each topic's number, English title and its first and last
     entry numbers); all 132 topics must be in it, or nothing is chosen. G66 (the Owner's laptop sitting of 2026-12-20):
     the source caps a page at 100, so the list is read in pages (limit 100, page 1, then the page each answer's
     "next" names, until it is null; at most MAX_PAGES pages, each one counted request), and the check runs on the
     joined pages;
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
#  G66 - the published source (sunnah-com/api, pagination_params) caps limit at 100: the list of 132 topics is two pages;
#  a third is room, never a loop (a "next" that is not the following page, or past this, refuses the run whole)
MAX_PAGES = 3
NO_TOPIC = ("refused: a topic's entries could not be read in the shape expected, so nothing is chosen or written")


def where_refused() -> Optional[str]:
    from agentic_core.science import egress
    if egress.learner_facing_process() or os.environ.get("WS_LOOP_WORKER") != "on":
        return NOT_WORKER
    return None


def _en(items: Any, key: str) -> Optional[str]:
    hits = [i.get(key) for i in items or [] if isinstance(i, dict) and i.get("lang") == "en"
            and isinstance(i.get(key), str) and i[key].strip()]
    return hits[0] if hits else None


def _whole(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _langs(items: Any, key: str) -> bool:
    """Whether `items` is the published source's list of [{lang, <key>, ...}]: each names its language, and each
    carries the key, a string or null (G66 landing: the source leaves a language's text null where it has none, so one
    null Arabic name or body does not refuse the whole list; the English title is still required, and an entry with no
    Arabic is not ranked)."""
    return isinstance(items, list) and bool(items) and all(
        isinstance(i, dict) and isinstance(i.get("lang"), str) and key in i
        and (i[key] is None or isinstance(i[key], str)) for i in items)


def next_page(answer: Any, page: int) -> Tuple[bool, Optional[int]]:
    """G66 - (whether the page's answer is in the published source's paginated shape, the page its "next" names or
    None). The shape: {"data": [...], "next": null or the following page}; a "total", when given, is the 132 topics."""
    from agentic_core.religious_domain.worship import hisn
    if not (isinstance(answer, dict) and isinstance(answer.get("data"), list) and "next" in answer):
        return False, None
    if "total" in answer and answer["total"] != hisn.SOURCE_TOPICS:
        return False, None
    nxt = answer["next"]
    if nxt is None:
        return True, None
    if not (_whole(nxt) and nxt == page + 1 and nxt <= MAX_PAGES):
        return False, None
    return True, nxt


def source_topics(answer: Any) -> List[Tuple[int, str, int, int]]:
    """[(the topic's number, its English title, its first entry, its last entry)] from the list answer (the joined
    pages), in the source's order; [] unless it names each of the 132 topics once in the shape expected. G66: the shape
    is the published source's, exactly: {bookNumber (a string), book [{lang, name}], hadithStartNumber,
    hadithEndNumber, numberOfHadith (whole numbers)}; any other refuses the list whole."""
    from agentic_core.religious_domain.worship import hisn
    data = answer.get("data") if isinstance(answer, dict) else None
    out = []
    for b in data if isinstance(data, list) else []:
        if not (isinstance(b, dict) and isinstance(b.get("bookNumber"), str) and _langs(b.get("book"), "name")
                and all(_whole(b.get(k)) for k in ("hadithStartNumber", "hadithEndNumber", "numberOfHadith"))):
            return []
        num, lo, hi, count = b["bookNumber"], b["hadithStartNumber"], b["hadithEndNumber"], b["numberOfHadith"]
        title = _en(b["book"], "name")
        if not (re.fullmatch(r"[1-9][0-9]{0,2}", num) and title and int(num) <= hisn.SOURCE_TOPICS
                and 1 <= lo <= hi <= hisn.ENTRIES and 1 <= count <= hisn.ENTRIES):
            return []
        out.append((int(num), title, lo, hi))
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


def entries_of(answer: Any, lo: int, hi: int) -> Optional[List[int]]:
    """The topic's entry numbers (within its first and last), the shorter Arabic first, then the source's order; the
    text itself is read for its length only and not kept. G66: None unless the answer is the published source's shape,
    exactly: {"data": [{hadithNumber (a string), hadith [{lang, body, ...}]}], "next": null} (one page holds the topic)."""
    if not (isinstance(answer, dict) and isinstance(answer.get("data"), list) and answer.get("next", 0) is None):
        return None
    out = []
    for h in answer["data"]:
        if not (isinstance(h, dict) and isinstance(h.get("hadithNumber"), str) and _langs(h.get("hadith"), "body")):
            return None
        num = h["hadithNumber"]
        ar = [i["body"] for i in h["hadith"] if i["lang"] == "ar" and isinstance(i["body"], str) and i["body"].strip()]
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
    joined: List[Any] = []
    page: Optional[int] = 1
    requests = 0
    while page is not None:                         # G66 - in pages, at most MAX_PAGES (next_page bounds it)
        ans = egress.fetch_source(hisn.PROVIDER, "hisn_topics", {"page": page}, principal=principal)
        requests += 1
        if not ans.get("ok"):
            return {"ok": False, "said": ans.get("said") or "unknown", "requests": requests}
        good, nxt = next_page(ans.get("json"), page)
        if not good:
            return {"ok": False, "said": NO_INDEX, "requests": requests}
        joined.extend(ans["json"]["data"])
        page = nxt
    topics = source_topics({"data": joined})
    if not topics:
        return {"ok": False, "said": NO_INDEX, "requests": requests}
    core = match(crit, topics)
    ranked: Dict[int, List[int]] = {}
    for num, _title, lo, hi in topics:
        if num not in core:
            continue
        got = egress.fetch_source(hisn.PROVIDER, "hisn_topic", {"topic": num}, principal=principal)
        requests += 1
        if not got.get("ok"):
            return {"ok": False, "said": got.get("said") or "unknown", "requests": requests}
        got_entries = entries_of(got.get("json"), lo, hi)
        if got_entries is None:
            return {"ok": False, "said": NO_TOPIC, "requests": requests}
        ranked[num] = got_entries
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
