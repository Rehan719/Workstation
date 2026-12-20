"""G65 (P6.6 clause 5; FU-2855 replaced; the Owner's source record of 2026-12-18) - THE KEPT SELECTION OF HISN AL-MUSLIM
AND ITS STORED TEXT. Nothing here connects outward, asks a model, or writes religious text.

THE SOURCE: docs/SOURCES.json row SOURCE_ROW (the sunnah.com API maintainer's answer, by email, read by the Owner on
2026-12-18): a SELECTION of the collection's entries may be stored and shown word for word, crediting Sunnah.com with a
link to each entry; the whole collection may not be copied; who translated the English, and who holds its rights, is
not answered.

THE SELECTION (docs/HISN_SELECTION.json, tracked) lists entry REFERENCES only (hisn:<number>), never text. It is read
whole and strictly; it refuses more entries than CAP (150 of the collection's 268, its reasoning in the record), more
than CORE_TOPIC_CAP under a core topic or OTHER_TOPIC_CAP under any other, an entry named twice, the whole collection,
and any reference that is not ONE entry (WHOLESALE: a range, a chapter, a wildcard, a list or the collection - a topic is
never added wholesale). THE CRITERIA (the record's "criteria" block, the Owner's rulings of 2026-12-18, ~17:10 and
"utilise all as appropriate"): the source permits a selection, not the whole collection, and this covers every topic:
each of the source's 132 topics gets its single most commonly used entry; the daily-essentials topics (the ruling's
list, in its order) up to 3 each; at most 150 in all; within a topic the shorter, commonly used entries first; a scholar
on the roster confirms before the public release. Each topic of the selection is one topic of the source
(source_topic, 1 to 132, once), core when it is matched to a daily-essentials topic of the criteria; its label is the
criteria's words for a core topic and the topic's number otherwise (the source's own titles are not copied into the
tree); its scholar is named when the scholar confirms it (empty until then). The references are filled by scripts/hisn_select.py on the development worker
(FU-2884) and adopted by the Owner's ruling; EMPTY in the tree until that run's reviewed commit.

THE STORED TEXT (data/duas_hisn/entries.json, the data store, never the tree) is written only by the fetch command
(hisn_fetch.py, on the development worker or the server), under store_lock with the whole-file replace writer: for each
entry of the selection, its reference, its link, the time it was fetched, the Arabic exactly as the source answered and
its sha256, and the English exactly as answered with its sha256. An entry whose text no longer matches its digest, or that
is not in the selection, is not read.

THE ENGLISH, TWO GATES (the Owner's ruling of 2026-12-18 ~17:10, replacing G65's single english switch): (1) a review
account sees the English beside the Arabic now (english.review_accounts, the Owner's dated ruling); (2) the PUBLIC sees
the English only once english.public is true with the Owner's dated record that FU-2883 (who translated it and who holds
its rights, asked before the public release) is answered, or the Owner's ruling on it: closed. The Arabic and the English
are each shown word for word as stored: never altered, joined into new words, translated or generated here.

THE APPROVAL (H09): an entry is shown only when a scholar on the roster approved its exact text at review_key(), whose
key carries the digest of the text shown, through the one review gate (scholar_review.published_body, which also binds
the approval to the body's hash): a changed text is a new key and needs approval again. The text approved is the text the
PUBLIC would be shown (the Arabic, and the English only once its public gate opens): opening the English's public gate
changes every key, so each entry is approved again with its English. A review account sees entries not yet approved,
each labelled AWAITING; the public is never shown one (duas.py's public guard).
"""
from __future__ import annotations

import datetime
import hashlib
import json
import pathlib
import re
import sys
from typing import Any, Dict, List, Optional

ROOT = pathlib.Path(__file__).resolve().parents[3]
SELECTION = ROOT / "docs" / "HISN_SELECTION.json"
SOURCE_ROW = "sunnah-com-hisn-al-muslim"
PROVIDER = "retrieval_sunnah_hisn"
COLLECTION = "hisn"
CAP = 150                   # the Owner's ruling of 2026-12-18 ("utilise all as appropriate"): about 56% of 268
CORE_TOPIC_CAP = 3          # a topic of the source matched to a daily-essentials topic of the criteria
OTHER_TOPIC_CAP = 1         # every other topic of the source: its single most commonly used entry
SOURCE_TOPICS = 132
ENTRIES = 268               # G67: the source's entries are numbered 1 to 267, with one more, "75a" (no 268)
LAST_NUMBER = 267
SUFFIXED = ("75a",)         # the one entry whose number carries a letter, exactly as the source writes it
CREDIT = "Sunnah.com"
KIND = "hisn-dua"
TOPIC_KIND = "dua-topic"
REF = re.compile(r"hisn:([1-9][0-9]{0,2}|75a)")
ENTRY_ID = re.compile(r"[1-9][0-9]{0,2}|75a")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_TOPIC_ID = re.compile(r"[a-z][a-z0-9-]{0,31}")
_SHA = re.compile(r"[0-9a-f]{64}")
_TS = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")

WHOLESALE = ("refused: a selection is added one entry at a time, by its reference (hisn:<number>); a range, a "
             "chapter, a wildcard, a list or the collection is never added (no topic of the source is copied wholesale)")
OVER_CAP = "refused: the selection holds at most {cap} entries (a selection, never the collection)"
OVER_TOPIC = "refused: a topic of the selection holds at most {cap} entries"
WHOLE = "refused: the source permits a selection, never the whole collection"
TWICE = "refused: that entry is in the selection already"
NO_TOPIC = "refused: the entry names no topic of the selection"
AWAITING = "awaiting scholar approval"
CRITERIA_RULING = {"by": "the Owner", "on": "2026-12-18"}


class Malformed(ValueError):
    pass


def _strict(raw: bytes) -> Any:
    from agentic_core.ai.use_register import _no_constant, _strict_object
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_strict_object, parse_constant=_no_constant)


def entry_id(v: Any) -> Optional[str]:
    """G67 (FU-2884; the Owner's laptop sitting of 2026-12-20) - the entry's id exactly as the source gives it: "1" to
    "267", or "75a"; None for anything else (no 268, no other letter, no padding, no case change)."""
    if not isinstance(v, str) or not ENTRY_ID.fullmatch(v):
        return None
    return v if v in SUFFIXED or 1 <= int(v) <= LAST_NUMBER else None


def number_of(ref: Any):
    """The entry's number from ONE reference (hisn:<number>, 1 to 267, or hisn:75a), or Malformed(WHOLESALE): a whole
    number for a plain entry, the string "75a" for the one the source numbers with a letter (G67)."""
    m = REF.fullmatch(ref) if isinstance(ref, str) else None
    eid = entry_id(m.group(1)) if m else None
    if eid is None:
        raise Malformed(WHOLESALE)
    return eid if eid in SUFFIXED else int(eid)


def check(d: Any) -> Dict[str, Any]:
    """The selection record, checked whole; Malformed on any fault (the caller then shows nothing)."""
    if not isinstance(d, dict):
        raise Malformed("the selection is not an object")
    if d.get("collection") != COLLECTION or d.get("source_row") != SOURCE_ROW or d.get("provider") != PROVIDER:
        raise Malformed("the selection names another collection, source row or provider")
    if d.get("cap") != CAP or d.get("core_topic_cap") != CORE_TOPIC_CAP or d.get("other_topic_cap") != OTHER_TOPIC_CAP \
            or "per_topic_cap" in d:
        raise Malformed("the selection's caps are not this module's (a change of cap is a round's, with its reasons)")
    if not str(d.get("cap_reasoning") or "").strip():
        raise Malformed("the cap carries no reasoning")
    eng = d.get("english")
    if not isinstance(eng, dict) or not isinstance(eng.get("review_accounts"), bool) or not isinstance(
            eng.get("public"), bool) or "shown" in eng:
        raise Malformed("the English's two gates (review_accounts, public) are not recorded")
    crit = check_criteria(d.get("criteria"))
    crit_ids = {t["id"] for t in crit["topics"]}
    topics, entries = d.get("topics"), d.get("entries")
    if not isinstance(topics, list) or not isinstance(entries, list):
        raise Malformed("topics and entries are lists")
    tids, stopics, core = set(), set(), {}
    for t in topics:
        st = t.get("source_topic") if isinstance(t, dict) else None
        if not (isinstance(t, dict) and isinstance(t.get("id"), str) and _TOPIC_ID.fullmatch(t["id"])
                and isinstance(t.get("version"), int) and not isinstance(t.get("version"), bool) and t["version"] >= 1
                and isinstance(t.get("label"), str) and t["label"].strip() and len(t["label"]) <= 120
                and isinstance(t.get("scholar"), str)
                and set(t) == {"id", "version", "label", "scholar", "source_topic", "core"}
                and isinstance(st, int) and not isinstance(st, bool) and 1 <= st <= SOURCE_TOPICS):
            raise Malformed("a topic is {id, version, label, scholar, source_topic, core} (the scholar named once a "
                            "scholar confirms it)")
        if t["core"] is not None and t["core"] not in crit_ids:
            raise Malformed("a core topic names a daily-essentials topic of the Owner's criteria")
        if t["id"] in tids or st in stopics:
            raise Malformed("a topic is named twice")
        tids.add(t["id"])
        stopics.add(st)
        core[t["id"]] = t["core"] is not None
    if len(entries) >= ENTRIES:
        raise Malformed(WHOLE)
    if len(entries) > CAP:
        raise Malformed(OVER_CAP.format(cap=CAP))
    seen, per = set(), {}
    for e in entries:
        if not isinstance(e, dict) or set(e) != {"ref", "topic_id", "chosen_on", "chosen_by"}:
            raise Malformed("an entry is {ref, topic_id, chosen_on, chosen_by}: a reference, never text")
        n = number_of(e["ref"])
        if n in seen:
            raise Malformed(TWICE)
        seen.add(n)
        if e["topic_id"] not in tids:
            raise Malformed(NO_TOPIC)
        per[e["topic_id"]] = per.get(e["topic_id"], 0) + 1
        cap_here = CORE_TOPIC_CAP if core[e["topic_id"]] else OTHER_TOPIC_CAP
        if per[e["topic_id"]] > cap_here:
            raise Malformed(OVER_TOPIC.format(cap=cap_here))
        if not (isinstance(e["chosen_on"], str) and _DATE.fullmatch(e["chosen_on"])
                and isinstance(e["chosen_by"], str) and e["chosen_by"].strip()):
            raise Malformed("an entry says when and by whom it was chosen")
    return d


def read_selection(path: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """The selection, read whole and checked (Malformed or OSError when it cannot be)."""
    return check(_strict(pathlib.Path(path or SELECTION).read_bytes()))


def check_criteria(c: Any) -> Dict[str, Any]:
    """The criteria block: the Owner's dated ruling; the daily-essentials topics in the ruling's order (each {id, label,
    match}); the caps equal to this module's; the coverage of every topic; the reasoning; what is preferred; that a
    scholar confirms before the public release."""
    if not isinstance(c, dict) or not isinstance(c.get("ruling"), dict) or {k: c["ruling"].get(k) for k in
                                                                            CRITERIA_RULING} != CRITERIA_RULING:
        raise Malformed("the selection's criteria are not recorded as the Owner's ruling")
    if (c.get("max_entries"), c.get("max_per_core_topic"), c.get("max_per_other_topic"), c.get("source_topics")) != (
            CAP, CORE_TOPIC_CAP, OTHER_TOPIC_CAP, SOURCE_TOPICS) or "max_per_topic" in c:
        raise Malformed("the criteria's caps are not this module's")
    if "the source permits a selection, not the whole collection; this covers every topic" not in str(
            c.get("reasoning") or ""):
        raise Malformed("the criteria do not record their reasoning")
    for k in ("order", "coverage", "prefer", "scholar_confirms"):
        if not (isinstance(c.get(k), str) and c[k].strip()):
            raise Malformed(f"the criteria do not say {k}")
    ts = c.get("topics")
    if not isinstance(ts, list) or not ts:
        raise Malformed("the criteria name no topic")
    ids = set()
    for t in ts:
        if not (isinstance(t, dict) and set(t) == {"id", "label", "match"} and isinstance(t["id"], str)
                and _TOPIC_ID.fullmatch(t["id"]) and t["id"] not in ids and isinstance(t["label"], str)
                and t["label"].strip() and isinstance(t["match"], list) and t["match"]
                and all(isinstance(w, str) and re.fullmatch(r"[a-z][a-z' -]{1,40}", w) for w in t["match"])):
            raise Malformed("a topic of the criteria is {id, label, match: [words]}")
        ids.add(t["id"])
    return c


def _owner_dated(rul: Any) -> bool:
    return isinstance(rul, dict) and rul.get("by") == "the Owner" and isinstance(rul.get("on"), str) and bool(
        _DATE.fullmatch(rul["on"]))


def english_for_review(sel: Dict[str, Any]) -> bool:
    """Gate 1: review accounts see the English beside the Arabic, by the Owner's dated ruling (on: 2026-12-18)."""
    eng = sel.get("english") or {}
    return eng.get("review_accounts") is True and _owner_dated(eng.get("review_ruling"))


def english_public(sel: Dict[str, Any]) -> bool:
    """Gate 2: the PUBLIC sees the English only once public is true with the Owner's dated record that FU-2883 is
    answered, or the Owner's ruling on it (its basis said). Closed in the tree."""
    eng = sel.get("english") or {}
    rul = eng.get("public_ruling")
    return eng.get("public") is True and _owner_dated(rul) and isinstance(rul.get("basis"), str) and bool(
        rul["basis"].strip())


def add_entry(sel: Dict[str, Any], ref: Any, topic_id: str, chosen_on: str, chosen_by: str) -> Dict[str, Any]:
    """The selection with ONE more entry (checked whole), or Malformed: one reference only, never a topic wholesale."""
    if isinstance(ref, (list, tuple, set, dict)):
        raise Malformed(WHOLESALE)
    n = number_of(ref)
    if n in {number_of(e["ref"]) for e in sel.get("entries") or []}:
        raise Malformed(TWICE)
    out = json.loads(json.dumps(sel))
    out["entries"].append({"ref": f"hisn:{n}", "topic_id": topic_id, "chosen_on": chosen_on, "chosen_by": chosen_by})
    return check(out)


def write_selection(sel: Dict[str, Any], path: Optional[pathlib.Path] = None) -> None:
    from agentic_core.config import atomic_write_json, store_lock
    p = pathlib.Path(path or SELECTION)
    check(sel)
    with store_lock(p):
        #  G67 review 2: a tracked file the Owner's run writes for a reviewed commit, so in its own convention on
        #  Windows too (indent 1, LF, one final newline): git shows the selection's changes only, never every line
        atomic_write_json(p, sel, indent=1, newline="\n", final_newline=True)


def entry_link(number: int) -> Optional[str]:
    """The entry's own page, from the operating row's template (the code names no host)."""
    try:
        from agentic_core.science import egress
        tpl = str((egress.operating_rows().get(PROVIDER) or {}).get("entry_link") or "")
    except Exception:                       # noqa: BLE001 - no template read: no link, so the entry is not shown
        return None
    eid = entry_id(str(number)) if isinstance(number, (int, str)) and not isinstance(number, bool) else None
    if not tpl.startswith("https://") or tpl.count("{number}") != 1 or eid is None:
        return None
    return tpl.replace("{number}", eid)


# ── the stored text (the data store) ─────────────────────────────────────────────────────────────────────────────────
def store_path() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path("duas_hisn/entries.json"))


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _entry_ok(k: str, e: Any) -> bool:
    return (isinstance(e, dict) and entry_id(k) == k and e.get("number") == (k if k in SUFFIXED else int(k))
            and e.get("ref") == f"hisn:{k}"
            and isinstance(e.get("arabic"), str) and e["arabic"].strip() and e.get("arabic_sha256") == digest(e["arabic"])
            and isinstance(e.get("link"), str) and e["link"].startswith("https://")
            and isinstance(e.get("fetched_at"), str) and bool(_TS.fullmatch(e["fetched_at"]))
            and (e.get("english") is None or (isinstance(e.get("english"), str)
                                              and e.get("english_sha256") == digest(e["english"]))))


def read_store() -> Dict[str, Dict[str, Any]]:
    """The stored entries by number (as text), each whole and matching its digest; {} when none is stored. Raises
    StoreUnavailable when the file exists and cannot be read whole."""
    from agentic_core.config import read_json_strict
    d = read_json_strict(store_path(), {"entries": {}}, dict)
    ents = d.get("entries") if isinstance(d, dict) else None
    if not isinstance(ents, dict):
        return {}
    return {k: e for k, e in ents.items() if _entry_ok(k, e)}


def put_entries(fetched: List[Dict[str, Any]], sel: Dict[str, Any]) -> int:
    """Keep the fetched entries (each in the selection) under the store's lock; entries no longer in the selection are
    dropped from the store. Returns how many are kept now."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    chosen = {number_of(e["ref"]) for e in sel["entries"]}
    p = store_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        d = read_json_strict(p, {"entries": {}}, dict)
        ents = {k: v for k, v in (d.get("entries") or {}).items() if entry_id(k) == k
                and (k if k in SUFFIXED else int(k)) in chosen}
        for e in fetched:
            if e.get("number") in chosen and _entry_ok(str(e.get("number")), e):
                ents[str(e["number"])] = e
        atomic_write_json(p, {"entries": ents})
    return len(ents)


def body_of(entry: Dict[str, Any], english: bool) -> str:
    """The exact text a scholar approves and the public is shown: the Arabic, and the English only once its public gate
    is open (english_public). Each part is the stored text exactly; nothing is altered or written here."""
    if english and entry.get("english"):
        return entry["arabic"] + "\n\n" + entry["english"]
    return entry["arabic"]


def review_key(entry: Dict[str, Any], english: bool) -> str:
    """hisn-dua:<number>:<the first 16 of the shown text's sha256>: a changed text is another key."""
    return f"{KIND}:{entry['number']}:{digest(body_of(entry, english))[:16]}"


# ── the Owner's command: add ONE entry to the selection ──────────────────────────────────────────────────────────────
def main(argv: Optional[List[str]] = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="hisn", description="the kept selection of Hisn al-Muslim (references only)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="read the selection whole and say whether it holds")
    a = sub.add_parser("add", help="add ONE entry, by its reference, under a topic of the selection")
    a.add_argument("ref", help="hisn:<number>")
    a.add_argument("--topic", required=True)
    a.add_argument("--chosen-by", required=True, help="e.g. 'the Owner with a scholar on the roster'")
    args = ap.parse_args(argv)
    try:
        sel = read_selection()
        if args.cmd == "add":
            sel = add_entry(sel, args.ref, args.topic, datetime.date.today().isoformat(), args.chosen_by)
            write_selection(sel)
        print(f"the selection holds {len(sel['entries'])} of at most {CAP} entries")
        return 0
    except (Malformed, OSError, ValueError) as exc:
        print(str(exc) if isinstance(exc, Malformed) else f"the selection could not be read ({exc.__class__.__name__})",
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
