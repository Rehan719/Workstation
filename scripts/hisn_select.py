"""G65 rider (the Owner's rulings of 2026-12-18: ~17:10, and "utilise all as appropriate"; FU-2884) - CHOOSE THE
KEPT SELECTION OF HISN AL-MUSLIM BY THE OWNER'S CRITERIA, then fetch only the chosen entries.

Run by the Owner, on the development worker (WS_LOOP_WORKER=on) at the next laptop sitting, with the API key in the
machine's environment (SUNNAH_API_KEY) and SOURCE_FETCH=true set for that one run only:

    python scripts/source_admission.py admit retrieval_sunnah_hisn      # G66: the Owner's dated decision, typed
    WS_LOOP_WORKER=on SOURCE_FETCH=true python scripts/hisn_select.py --probe --as <the account running it>   # G67
    WS_LOOP_WORKER=on SOURCE_FETCH=true python scripts/hisn_select.py --as <the account running it>

THE SOURCE'S STRUCTURE (G67, the Owner's laptop sitting of 2026-12-20, read from the public page): Hisn al-Muslim is ONE
book (with an introduction) holding 132 CHAPTERS numbered 1 to 132; the topics are those chapters, not books. Its
entries are numbered 1 to 267, with one more numbered "75a" (there is no 268).

THE PROBE (--probe, G67) asks the smallest set of questions that shows the source's structure: the list of books (one
request), that book's chapters (its pages, normally two) and the first page of its entries (one request), each counted
against the same day's caps, through the same gate. It prints ONLY structure: counts, numbers, key names, the pages'
total/limit/previous/next, and which of the expected-shape checks pass or fail. G69: every step it reaches prints a
PASS or FAIL line; a step whose request the gate refused (the size cap, a day's cap, the circuit) prints FAIL with the
gate's sentence, so a refusal never shows only in the headline. It prints no text of any entry and no
title, and writes nothing (the gate keeps its own day's counts, as for any request). Run it first at a retry.

What the run does, in order, every request through the one gate (agentic_core/science/egress.py fetch_source, the
source-fetch lane, with all its refusals: the PERMITTED_USE row's admission with the Owner's dated decision, the Owner's
stop of everything, the circuit, each operation's day's cap and the provider's):
  1. reads the collection's list of books ONCE (hisn_books); exactly one book with entries (G67b: an introduction,
     numberOfHadith 0 with start and end 0, is ignored; any other item refuses), or nothing is chosen;
  2. reads that book's chapters, the topics, in pages (hisn_topics: limit 100, page 1, then the page each answer's
     "next" names, until it is null; at most MAX_PAGES, each one counted request); all 132 chapters, each once, or
     nothing is chosen;
  3. reads that book's entries in pages (hisn_book_entries: limit 100, at most MAX_PAGES) to learn each entry's chapter
     from its chapterId (the published chapter carries no range of entries): every entry, 1 to 267 and 75a, each once,
     each in one of the 132 chapters, every chapter holding at least one, or nothing is chosen. The text passes through
     the run in transit (read for its length only, for the ranking) and is never kept, printed or written;
  4. marks a topic CORE when its English title holds, as whole words, the words of a daily-essentials topic of the
     criteria (docs/HISN_SELECTION.json "criteria"; the first that matches; at most 3 source topics a criteria topic);
     within a core topic the shorter entries first (the shortest Arabic, then the source's own order); any other
     topic's single most commonly used entry being its first in the source's own order;
  5. chooses: COVERAGE first, one entry for every one of the 132 topics; then the core topics, in the criteria's order,
     up to 3 entries each, until 150 in all (a selection, never the whole collection);
  6. writes the REFERENCES ONLY into docs/HISN_SELECTION.json (hisn:<id>, the id exactly as the source gives it; core
     topics labelled in the Owner's words, others by number; their scholar empty until a scholar on the roster confirms
     them), for a reviewed commit: no text and no title of the source is kept;
  7. fetches only the selected entries into the data store (worship/hisn_fetch.py run), never the repository.
Any answer not in the shape expected refuses the run whole: nothing is chosen or written. It prints counts and fixed
sentences only: no text of the source, no key. It refuses to replace a selection that holds entries unless --replace is
given. Nothing calls it: it is the Owner's command. The selection it writes is adopted by the Owner's rulings of
2026-12-18; a scholar on the roster confirms it, and approves each entry's exact text (H09), before the public release;
the public is shown nothing until then.

THE SHAPES, as recorded from the published source (sunnah-com/api) and not fetched in the round (G67 notes): a page is
{"data": [...], "total", "limit", "previous", "next"}; a book {bookNumber (a string), book [{lang, name}],
hadithStartNumber, hadithEndNumber, numberOfHadith} (G67b: the list also holds an introduction with no entries); a
chapter {bookNumber, chapterId, chapter [{lang, chapterNumber, chapterTitle, intro, ending}]}; an entry {collection,
bookNumber, chapterId, hadithNumber (a string), hadith [{lang, chapterNumber, chapterTitle, urn, body, grades}]}.
chapterId is taken as a whole number, a number with no fraction, or a string of digits with an optional ".0..." (the
published column is a decimal); the probe says which form the source sends.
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
#  G66 - the published source (sunnah-com/api, pagination_params) caps limit at 100: a list is read in pages; a third is
#  room, never a loop (a "next" that is not the following page, or past this, refuses the run whole)
MAX_PAGES = 3
NO_TOPIC = ("refused: a topic's entries could not be read in the shape expected, so nothing is chosen or written")
#  G67 - the collection is ONE book holding the 132 chapters (the Owner's laptop sitting of 2026-12-20)
NO_BOOK = ("refused: the collection's list of books is not the one book expected, so nothing is chosen or written")
BOOK_NUMBER = re.compile(r"[0-9]{1,2}")
_CHAPTER_ID = re.compile(r"([1-9][0-9]{0,2})(?:\.0+)?")
_KEY = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,40}")
#  G69 - the probe's steps as its FAIL lines name them when the gate refuses a step's request
STEP_BOOKS = "the list of books was read"
STEP_CHAPTERS = "the chapters' pages were read"
STEP_ENTRIES = "the first page of entries was read (hisn_book_entries, within its own size cap)"


def where_refused() -> Optional[str]:
    from agentic_core.science import egress
    if egress.learner_facing_process() or os.environ.get("WS_LOOP_WORKER") != "on":
        return NOT_WORKER
    return None


def expected_ids() -> List[str]:
    """Every entry id of the collection in the source's order: 1 to 75, 75a, 76 to 267 (G67)."""
    from agentic_core.religious_domain.worship import hisn
    out: List[str] = []
    for n in range(1, hisn.LAST_NUMBER + 1):
        out.append(str(n))
        out.extend(x for x in hisn.SUFFIXED if x[:-1] == str(n))
    return out


def _en(items: Any, key: str) -> Optional[str]:
    hits = [i.get(key) for i in _list(items) if isinstance(i, dict) and i.get("lang") == "en"
            and isinstance(i.get(key), str) and i[key].strip()]
    return hits[0] if hits else None


def _list(v: Any) -> List[Any]:
    """G67 review 1: a value the source should send as a list, or [] for anything else (a number, an object, a string),
    so a hostile or changed answer is reported as structure by the probe, never a crash that exits as a FAIL would."""
    return v if isinstance(v, list) else []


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


def chapter_no(v: Any) -> Optional[int]:
    """G67 - a chapterId as a chapter's number, 1 to 132: a whole number, a number with no fraction, or a string of
    digits with an optional ".0..." (the published column is a decimal); None for anything else."""
    from agentic_core.religious_domain.worship import hisn
    if isinstance(v, bool):
        return None
    if isinstance(v, float):
        n = int(v) if v.is_integer() else None
    elif isinstance(v, int):
        n = v
    elif isinstance(v, str) and _CHAPTER_ID.fullmatch(v):
        n = int(_CHAPTER_ID.fullmatch(v).group(1))
    else:
        n = None
    return n if n is not None and 1 <= n <= hisn.SOURCE_TOPICS else None


def next_page(answer: Any, page: int, total: Optional[int] = None) -> Tuple[bool, Optional[int]]:
    """G66 - (whether the page's answer is in the published source's paginated shape, the page its "next" names or
    None). The shape: {"data": [...], "next": null or the following page}; a "total", when given, is `total` (the 132
    topics unless another is named: G67 reads the 268 entries the same way)."""
    from agentic_core.religious_domain.worship import hisn
    want = hisn.SOURCE_TOPICS if total is None else total
    if not (isinstance(answer, dict) and isinstance(answer.get("data"), list) and "next" in answer):
        return False, None
    if "total" in answer and answer["total"] != want:
        return False, None
    nxt = answer["next"]
    if nxt is None:
        return True, None
    if not (_whole(nxt) and nxt == page + 1 and nxt <= MAX_PAGES):
        return False, None
    return True, nxt


def _introduction(b: Any) -> bool:
    """G67b - an item of the list of books holding no entries (an introduction): numberOfHadith 0 and its start and end
    0, each a whole number, its bookNumber a string (whatever it says). Anything else is not ignored."""
    return (isinstance(b, dict) and isinstance(b.get("bookNumber"), str)
            and all(_whole(b.get(k)) and b.get(k) == 0
                    for k in ("numberOfHadith", "hadithStartNumber", "hadithEndNumber")))


def read_books(answer: Any) -> Tuple[Optional[str], int]:
    """G67b (the Owner's laptop sitting of 2026-12-20, the third finding) - (the one book's number, a string of digits as
    the operating row's path takes it, or None; how many introductions were ignored). The list, on one page (next null;
    total, when given, the number of items), is any number of introductions (_introduction: no entries) and EXACTLY ONE
    book with entries: its bookNumber a string of digits, its names a list of languages, numberOfHadith a whole number
    above 0. Its count is NOT compared with its range (the source's book 1 counts 268 over 1 to 267: 75a is the one
    more). None if no book or more than one has entries, or any item is neither shape."""
    if not (isinstance(answer, dict) and isinstance(answer.get("data"), list)):
        return None, 0
    data = answer["data"]
    if answer.get("next") is not None or answer.get("total", len(data)) != len(data):
        return None, 0
    intro = [b for b in data if _introduction(b)]
    rest = [b for b in data if not _introduction(b)]
    if len(rest) != 1:
        return None, len(intro)
    b = rest[0]
    if not (isinstance(b, dict) and isinstance(b.get("bookNumber"), str) and BOOK_NUMBER.fullmatch(b["bookNumber"])
            and _langs(b.get("book"), "name") and _whole(b.get("numberOfHadith")) and b["numberOfHadith"] > 0):
        return None, len(intro)
    return str(int(b["bookNumber"])), len(intro)


def the_book(answer: Any) -> Optional[str]:
    """G67 - the one book's number from the list of books (G67b: an introduction with no entries ignored, read_books);
    None unless the answer names exactly one book with entries in the published shape, on one page."""
    return read_books(answer)[0]


def source_topics(answer: Any) -> List[Tuple[int, str]]:
    """[(the topic's number, its English title)] from the book's chapters (the joined pages), in the source's order; []
    unless they name each of the 132 chapters once in the shape expected. G67: a chapter is the published source's
    {chapterId, chapter [{lang, chapterTitle, ...}]}, its number its chapterId (chapter_no); any other refuses the list
    whole."""
    from agentic_core.religious_domain.worship import hisn
    data = answer.get("data") if isinstance(answer, dict) else None
    out = []
    for c in data if isinstance(data, list) else []:
        num = chapter_no(c.get("chapterId")) if isinstance(c, dict) else None
        if num is None or not _langs(c.get("chapter"), "chapterTitle"):
            return []
        title = _en(c["chapter"], "chapterTitle")
        if not title:
            return []
        out.append((num, title))
    if sorted(t[0] for t in out) != list(range(1, hisn.SOURCE_TOPICS + 1)):
        return []
    return out


def source_entries(answer: Any, topics: List[int]) -> Optional[List[Tuple[str, int, Optional[int]]]]:
    """G67 - [(the entry's id as the source gives it, its chapter, the length of its Arabic or None)] from the book's
    entries (the joined pages), in the source's order; None unless every entry of the collection (expected_ids) is
    there once, each {hadithNumber, chapterId, hadith [{lang, body, ...}]} in the published shape, in one of `topics`,
    and every topic holds at least one. The text is read for its length only and not kept."""
    from agentic_core.religious_domain.worship import hisn
    data = answer.get("data") if isinstance(answer, dict) else None
    if not isinstance(data, list):
        return None
    out: List[Tuple[str, int, Optional[int]]] = []
    for h in data:
        if not (isinstance(h, dict) and _langs(h.get("hadith"), "body")):
            return None
        eid = hisn.entry_id(h.get("hadithNumber"))
        ch = chapter_no(h.get("chapterId"))
        if eid is None or ch not in topics:
            return None
        ar = [i["body"] for i in h["hadith"] if i["lang"] == "ar" and isinstance(i["body"], str) and i["body"].strip()]
        out.append((eid, ch, len(ar[0]) if ar else None))
    if sorted(e for e, _c, _l in out) != sorted(expected_ids()) or {c for _e, c, _l in out} != set(topics):
        return None
    return out


def match(criteria: Dict[str, Any], topics: List[Tuple[Any, ...]]) -> Dict[int, str]:
    """{source topic number: criteria topic id} for the CORE topics: each source topic to the FIRST criteria topic whose
    words appear in its title as whole words; at most MAX_SOURCE_TOPICS a criteria topic, in the source's order."""
    out: Dict[int, str] = {}
    took: Dict[str, int] = {}
    for num, title, *_rest in topics:
        low = title.lower()
        for t in criteria["topics"]:
            if any(re.search(r"\b" + re.escape(w) + r"\b", low) for w in t["match"]):
                if took.get(t["id"], 0) < MAX_SOURCE_TOPICS:
                    out[num] = t["id"]
                    took[t["id"]] = took.get(t["id"], 0) + 1
                break
    return out


def ranked_of(entries: List[Tuple[str, int, Optional[int]]], num: int) -> List[str]:
    """A topic's entries, the shorter Arabic first, then the source's order; an entry with no Arabic is not ranked."""
    mine = [(length, i, eid) for i, (eid, ch, length) in enumerate(entries) if ch == num and length is not None]
    return [eid for _l, _i, eid in sorted(mine)]


def choose(criteria: Dict[str, Any], topics: List[Tuple[int, str, List[str]]], core: Dict[int, str],
           ranked: Dict[int, List[str]], cap: int, core_cap: int) -> List[Tuple[int, str]]:
    """[(source topic number, entry id)]: one for every topic first (a core topic's best ranked entry, any other's
    first in the source's order), then the core topics' next entries in the criteria's order, at most core_cap a core
    topic, cap in all, no entry twice."""
    chosen: List[Tuple[int, str]] = []
    seen = set()
    for num, _t, ids in topics:
        for n in (ranked.get(num) or []) + ids[:1]:
            if n not in seen:
                seen.add(n)
                chosen.append((num, n))
                break
    for t in criteria["topics"]:
        for num in [x for x, _t, _ids in topics if core.get(x) == t["id"]]:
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


def _pages(operation: str, book: str, total: int, principal: Dict[str, Any], count: List[int],
           first_only: bool = False) -> Tuple[Optional[List[Any]], Optional[str], List[Any]]:
    """(the joined data, or None; the gate's sentence when it refused; each page's answer) of one paged operation."""
    from agentic_core.religious_domain.worship import hisn
    from agentic_core.science import egress
    joined: List[Any] = []
    answers: List[Any] = []
    page: Optional[int] = 1
    while page is not None:                         # G66 - in pages, at most MAX_PAGES (next_page bounds it)
        params = {"book": int(book), "page": page}
        if operation == "hisn_topics":              # each operation named where it is asked (the census reads them)
            ans = egress.fetch_source(hisn.PROVIDER, "hisn_topics", params, principal=principal)
        elif operation == "hisn_book_entries":
            ans = egress.fetch_source(hisn.PROVIDER, "hisn_book_entries", params, principal=principal)
        else:
            raise ValueError("not a paged operation of the selector")
        count[0] += 1
        if not ans.get("ok"):
            return None, ans.get("said") or "unknown", answers
        answers.append(ans.get("json"))
        good, nxt = next_page(ans.get("json"), page, total)
        if not good:
            return None, None, answers
        joined.extend(ans["json"]["data"])
        page = None if first_only else nxt
    return joined, None, answers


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
    count = [0]
    books = egress.fetch_source(hisn.PROVIDER, "hisn_books", {}, principal=principal)
    count[0] += 1
    if not books.get("ok"):
        return {"ok": False, "said": books.get("said") or "unknown", "requests": count[0]}
    book = the_book(books.get("json"))
    if book is None:
        return {"ok": False, "said": NO_BOOK, "requests": count[0]}
    chapters, said, _a = _pages("hisn_topics", book, hisn.SOURCE_TOPICS, principal, count)
    if said:
        return {"ok": False, "said": said, "requests": count[0]}
    titled = source_topics({"data": chapters}) if chapters is not None else []
    if not titled:
        return {"ok": False, "said": NO_INDEX, "requests": count[0]}
    rows, said, _a = _pages("hisn_book_entries", book, hisn.ENTRIES, principal, count)
    if said:
        return {"ok": False, "said": said, "requests": count[0]}
    entries = source_entries({"data": rows}, [n for n, _t in titled]) if rows is not None else None
    if entries is None:
        return {"ok": False, "said": NO_TOPIC, "requests": count[0]}
    topics = [(num, title, [e for e, ch, _l in entries if ch == num]) for num, title in titled]
    core = match(crit, topics)
    ranked = {num: ranked_of(entries, num) for num in core}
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
            "requests": count[0], "topics": len(topics), "core": len(core), "entries": len(picks),
            "kept": fetched.get("kept", 0), "fetch": fetched.get("outcomes") or {}, "fetch_said": fetched.get("said")}


# ── the structure-only probe (G67) ───────────────────────────────────────────────────────────────────────────────────
def _num(v: Any) -> str:
    """A value as structure only: a whole number as itself, null as null, anything else by its kind (never its text)."""
    if v is None:
        return "null"
    if _whole(v):
        return str(v)
    return f"<{type(v).__name__}>"


def _keys(objs: Any) -> str:
    """The key names of a list of objects (their union, sorted), named only when a key is a plain identifier."""
    names = set()
    odd = 0
    for o in objs if isinstance(objs, list) else [objs]:
        for k in (o.keys() if isinstance(o, dict) else []):
            if isinstance(k, str) and _KEY.fullmatch(k):
                names.add(k)
            else:
                odd += 1
    return ", ".join(sorted(names)) + (f" (+{odd} other)" if odd else "") if names or odd else "(none)"


def _page_line(name: str, page: int, ans: Any) -> str:
    if not isinstance(ans, dict):
        return f"{name} page {page}: the answer is not an object (<{type(ans).__name__}>)"
    data = ans.get("data")
    return (f"{name} page {page}: keys [{_keys(ans)}]; data items {len(data) if isinstance(data, list) else _num(data)}"
            f"; total {_num(ans.get('total'))}; limit {_num(ans.get('limit'))}; previous {_num(ans.get('previous'))}"
            f"; next {_num(ans.get('next')) if 'next' in ans else '(absent)'}")


def _forms(values: List[Any]) -> str:
    """How values are written, by kind only: str-digits, str-decimal, str-other, int, float, null, other."""
    out: Dict[str, int] = {}
    for v in values:
        if isinstance(v, bool):
            k = "other"
        elif isinstance(v, str):
            k = "str-digits" if v.isdigit() and v.isascii() else ("str-decimal" if _CHAPTER_ID.fullmatch(v) else
                                                                     "str-other")
        elif isinstance(v, int):
            k = "int"
        elif isinstance(v, float):
            k = "float"
        elif v is None:
            k = "null"
        else:
            k = "other"
        out[k] = out.get(k, 0) + 1
    return ", ".join(f"{k} {n}" for k, n in sorted(out.items())) or "(none)"


def probe(principal: Dict[str, Any]) -> Dict[str, Any]:
    """G67 - the structure-only probe: the smallest set of requests (the list of books; the book's chapters, each page;
    the first page of its entries), each through the one gate and counted against the same caps. Answers lines of
    structure only (counts, numbers, key names, page values, each check's pass or fail); writes nothing."""
    from agentic_core.religious_domain.worship import hisn
    from agentic_core.science import egress
    why = where_refused()
    if why:
        return {"ok": False, "said": why, "lines": [], "checks": [], "requests": 0, "refused": True}
    lines: List[str] = []
    checks: List[Tuple[str, bool]] = []
    count = [0]

    def done(said: str, refused: bool = False, step: Optional[str] = None) -> Dict[str, Any]:
        #  G69 (the Owner's laptop sitting of 2026-12-21, FU-2884): a refused step is a FAIL line of its own, so a
        #  refusal never shows only in the headline beside the PASS lines of the steps before it
        if refused and step:
            checks.append((f"{step} (REFUSED: {said})", False))
        lines.append(f"requests to the source: {count[0]}")
        return {"ok": not refused and bool(checks) and all(ok for _c, ok in checks), "said": said, "lines": lines,
                "checks": checks, "requests": count[0], "refused": refused}
    books = egress.fetch_source(hisn.PROVIDER, "hisn_books", {}, principal=principal)
    count[0] += 1
    if not books.get("ok"):
        return done(books.get("said") or "unknown", True, STEP_BOOKS)
    bj = books.get("json")
    lines.append(_page_line("books", 1, bj))
    bdata = bj.get("data") if isinstance(bj, dict) and isinstance(bj.get("data"), list) else []
    lines.append(f"books: item keys [{_keys(bdata)}]; language item keys "
                 f"[{_keys([i for b in bdata if isinstance(b, dict) for i in _list(b.get('book')) if isinstance(i, dict)])}]")
    for b in bdata[:3]:
        if isinstance(b, dict):
            bn = b.get("bookNumber")
            lines.append(f"  a book: bookNumber {bn if isinstance(bn, str) and BOOK_NUMBER.fullmatch(bn) else _forms([bn])}"
                         f"; hadithStartNumber {_num(b.get('hadithStartNumber'))}; hadithEndNumber "
                         f"{_num(b.get('hadithEndNumber'))}; numberOfHadith {_num(b.get('numberOfHadith'))}")
    book = the_book(bj)
    ignored = [b for b in bdata if _introduction(b)]
    lines.append(f"books: introductions with no entries ignored: {len(ignored)}; their item keys [{_keys(ignored)}]")
    checks.append(("exactly one book with entries, its number a string of digits, on one page (an introduction with no "
                   "entries ignored)", book is not None))
    if book is None:
        return done("probed: the list of books is not the one book expected; nothing more was asked")
    chapters, said, answers = _pages("hisn_topics", book, hisn.SOURCE_TOPICS, principal, count)
    for i, a in enumerate(answers, 1):
        lines.append(_page_line("chapters", i, a))
    if said:
        return done(said, True, STEP_CHAPTERS)
    checks.append(("the chapters' pages follow next to null within 3 pages, total 132 when given", chapters is not None))
    cdata = chapters if chapters is not None else [x for a in answers if isinstance(a, dict)
                                                   for x in (a.get("data") if isinstance(a.get("data"), list) else [])]
    citems = [c for c in cdata if isinstance(c, dict)]
    lang_items = [i for c in citems for i in _list(c.get("chapter")) if isinstance(i, dict)]
    lines.append(f"chapters: {len(cdata)} items; item keys [{_keys(citems)}]; language item keys [{_keys(lang_items)}]")
    ids = [chapter_no(c.get("chapterId")) for c in citems]
    lines.append(f"chapters: chapterId written as {_forms([c.get('chapterId') for c in citems])}; read as a number 1 to "
                 f"132: {sum(1 for x in ids if x is not None)}; distinct {len({x for x in ids if x is not None})}")
    en_nums = [_en(c.get("chapter"), "chapterNumber") for c in citems]
    en_read = [int(x) if isinstance(x, str) and x.isdigit() and x.isascii() else None for x in en_nums]
    lines.append(f"chapters: the English chapterNumber written as {_forms(en_nums)}; equal to chapterId: "
                 f"{sum(1 for a, b in zip(ids, en_read) if a is not None and a == b)} of {len(citems)}")
    titled = sum(1 for c in citems if _en(c.get("chapter"), "chapterTitle"))
    lines.append(f"chapters: with an English title: {titled} of {len(citems)} (no title is shown)")
    checks.append(("the chapters name each of 1 to 132 once, each with an English title",
                   bool(source_topics({"data": cdata}))))
    rows, said, answers = _pages("hisn_book_entries", book, hisn.ENTRIES, principal, count, first_only=True)
    for i, a in enumerate(answers, 1):
        lines.append(_page_line("entries", i, a))
    if said:
        return done(said, True, STEP_ENTRIES)
    checks.append(("the first page of entries is a page (total 268 when given, next the following page or null)",
                   rows is not None))
    edata = [h for a in answers if isinstance(a, dict) for h in (a.get("data") if isinstance(a.get("data"), list)
                                                                  else []) if isinstance(h, dict)]
    hl = [i for h in edata for i in _list(h.get("hadith")) if isinstance(i, dict)]
    lines.append(f"entries (first page): {len(edata)} items; item keys [{_keys(edata)}]; language item keys [{_keys(hl)}]")
    eids = [hisn.entry_id(h.get("hadithNumber")) for h in edata]
    chs = [chapter_no(h.get("chapterId")) for h in edata]
    lines.append(f"entries (first page): hadithNumber written as {_forms([h.get('hadithNumber') for h in edata])}; an id "
                 f"of the collection (1 to 267 or 75a): {sum(1 for e in eids if e)}; chapterId written as "
                 f"{_forms([h.get('chapterId') for h in edata])}, read as a chapter: {sum(1 for c in chs if c)}, "
                 f"distinct chapters {len({c for c in chs if c})}")
    ar = sum(1 for h in edata if isinstance(h.get("hadith"), list) and any(
        isinstance(i, dict) and i.get("lang") == "ar" and isinstance(i.get("body"), str) and i["body"].strip()
        for i in h["hadith"]))
    en = sum(1 for h in edata if isinstance(h.get("hadith"), list) and any(
        isinstance(i, dict) and i.get("lang") == "en" and isinstance(i.get("body"), str) and i["body"].strip()
        for i in h["hadith"]))
    lines.append(f"entries (first page): with an Arabic body {ar}, with an English body {en} (no text is shown)")
    checks.append(("every entry of the first page has an id of the collection, a chapter 1 to 132 and a hadith list "
                   "in the expected shape", bool(edata) and all(eids) and all(chs) and all(
                       _langs(h.get("hadith"), "body") for h in edata)))
    return done("probed: structure only; nothing was written")


def main(argv: Optional[List[str]] = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="hisn_select", description="choose the kept selection of Hisn al-Muslim by the "
                                 "Owner's criteria, then fetch only the chosen entries")
    ap.add_argument("--as", dest="who", required=True, help="the account running the command (the principal)")
    ap.add_argument("--replace", action="store_true", help="choose again over a selection that holds entries")
    ap.add_argument("--probe", action="store_true", help="G67: show the source's structure only (counts, numbers, "
                    "key names, pages and checks); print no text, write nothing")
    args = ap.parse_args(argv)
    if args.probe:
        got = probe({"username": args.who})
        print(got["said"])
        for line in got["lines"]:
            print("  " + line)
        for name, ok in got["checks"]:
            print(f"  {'PASS' if ok else 'FAIL'}: {name}")
        if got.get("refused") or not got["checks"]:
            return 2
        return 0 if got["ok"] else 1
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
