"""SCREENING BEFORE A SCHOLAR READS - P5.20 clause (8), built by W1809 (merged round M40, with W1826).

The platform's own rules attach the sources to each withheld religious item, flag what they find and order the queue.
They never approve, never release and never change the text, and every flag says it is automated and what it could not
check. Nothing here is a scholar's review, and no answer of this module may be read as one.

WHAT A SCREEN IS. For one item of the review store (agentic_core/api/scholar_review.py) that is withheld awaiting a
scholar (state in_review), a record made when the queue is read and never stored:
  - SOURCES: what the item names or rests on - each passage reference and passage id it names, read as a passage of a
    served edition with that edition's register rows (docs/SOURCES.json, read through passages.rows_said, each with
    what its terms permit, or its status where it is not current) - and each served edition it names. The item's own
    words are never compared with a source here: nothing is fetched.
  - FLAGS, each from one stated rule (RULES), each carrying AUTOMATED and what it could not check (NOT_CHECKED):
      arabic_not_traced  Arabic script in the item's text, which this screen cannot trace to a fetched source (W1723's
                         rule: Qur'anic Arabic comes only from a sourced edition, never from a model);
      passage_unresolved a passage reference or id that does not resolve to a verse of a served edition (W1725);
      work_not_a_row     an edition or work named that is no row of the register of sources (W1722);
      ruling_shaped      words shaped as a request for a religious ruling or a theological proof (the same two
                         phrase gates every general route applies, composed_text.faith_ruling_refusal);
      no_terms_row       a translation or a commentary with no register row whose terms are current;
      text_changed       a text whose fingerprint no longer matches the one recorded when it was queued.
  - Its words: AUTOMATED, NOT_A_REVIEW and COULD_NOT_CHECK, the same on every screen.
No flag clears anything: an item with no flag was not found sound, only not caught by these rules.

A LESSON AWAITING A SCHOLAR (F02, W1971; the row W1809 found). A lesson record (religious_domain/lessons.py, keys
beginning qep-lesson:) is decided through the same /decide route but waits in its own store. Each one put to the
scholars rostered for its track (state in_review) is listed beside the queue's items, as the store keeps it, with the
same screen beside it: the same rules and the same words, read over the record's own fields (its passage id as its
reference). A lesson record carries no fingerprint recorded when it was put to a scholar, so the changed-text rule is
said as not read for it (LESSON_NO_FINGERPRINT): each decision binds the record's version and its hash. The lessons are
listed by their id, as the store keeps them; the screen does not order them. Under the same hold as the items, and
only to a caller who reads the items (review 1: a lesson record holds its text and its scholars' notes).

THE ORDER (ORDER_RULE). Items awaiting a scholar come first, those with a flag before those with none, each oldest
first; items already decided follow, newest first, as the queue listed them before. A stated rule over the flags and
the day queued: never a judgment of an item's worth, and never a ranking of a scholar.

BESIDE, NEVER INTO. The screen is returned beside the item (the queue's "screens", by content key); the item's text,
its fingerprint and the store are never written by this module.

HELD. The screen is built and held from the public, ON for the Owner's review-access accounts (its row of
docs/HOLDS_REGISTER.json, found by its title, HOLD_WHAT): only a caller who reads the items and for whom the hold opens
gets it; for everyone else the queue answers exactly as before. The hold opens a screen, never a decision.

WHO NEVER DECIDES. never_decides(user) names the accounts whose decision on religious content is refused: a review
account the Owner's command made (W1950), whatever the roster says. A tester's or an AI tester's account is refused by
scholar_review._refuse_a_tester (W1673), the administrator's and a child's by _refuse_not_a_scholars_account.

NO MODEL IS CALLED. Every rule is a pattern, a lookup in a table the code holds, or a fingerprint; nothing here asks the
gateway, a model or the network.
"""
from __future__ import annotations

import json
import re
import unicodedata
from typing import Any, Dict, List, Optional

from agentic_core import holds as _holds

#  the hold's row in docs/HOLDS_REGISTER.json is found by this title, never by a typed id
HOLD_WHAT = ("the screening of the scholar review queue: the sources attached to each withheld religious item, the "
             "automated flags from stated rules and the queue's stated order, shown to a scholar labelled automated")

AUTOMATED = "automated by Workstation's rules; it does not approve, release or change anything"
NOT_CHECKED = ("meaning", "correctness", "tradition", "suitability")
COULD_NOT_CHECK = ("This rule could not check the text's meaning, its correctness, the tradition it belongs to or its "
                   "suitability for a learner: each of those is a scholar's to judge.")
NOT_A_REVIEW = ("This screen is automated by Workstation's rules. It is not a scholar's review and not a judgment of "
                "meaning: it attaches sources, raises flags by stated rules and orders the queue, and only a scholar "
                "on the roster decides on an item. An item with no flag was not found sound.")
ORDER_RULE = ("Items awaiting a scholar come first: those with an automated flag before those with none, each oldest "
              "first; items already decided follow, newest first. The order is a stated rule over the flags and the "
              "day each item was queued, not a judgment of any item.")
#  F02 (W1971) - the lessons awaiting a scholar, beside the queue
LESSONS_SAID = ("Lesson records put to the scholars rostered for their track wait in their own store, not in the review "
                "store; each one awaiting a scholar is listed here, as the store keeps it, with the same automated screen "
                "beside it. They are listed by lesson id: the screen does not order them. A lesson is decided only by a "
                "scholar on the roster rostered for its track.")
LESSON_NO_FINGERPRINT = ("A lesson record carries no fingerprint recorded when it was put to a scholar, so the rule on a "
                         "text changed since it was queued is not read for it: each decision binds the record's version "
                         "and its hash.")
LESSONS_UNREAD = "The lesson store could not be read, so no lesson awaiting a scholar is listed here."
NEVER_DECIDES = ("A review account the Owner's command made never approves or returns religious content, on the "
                 "roster or not: it sees what is held, and only a scholar on the roster decides. Nothing was recorded.")

RULES: Dict[str, str] = {
    "arabic_not_traced": ("Arabic script is in this item's text, and this screen cannot trace it to a fetched source: "
                          "it fetches nothing, and Qur'anic Arabic comes only from a sourced edition, never from a "
                          "model (W1723's rule). The Arabic is not shown in this flag."),
    "passage_unresolved": ("A passage this item names does not resolve to a verse of an edition the platform serves "
                           "(W1725's passage ids)."),
    "work_not_a_row": ("An edition or work this item names is no row of the register of sources, so nothing says on "
                       "what terms it may be shown (W1722)."),
    "ruling_shaped": ("Words in this item are shaped as a request for a religious ruling or a theological proof, which "
                      "no AI on this platform gives (the phrase gates every general route applies)."),
    "no_terms_row": ("This item is a translation or a commentary, and no register row with current terms is attached "
                     "to it."),
    "text_changed": ("This item's text no longer matches the fingerprint recorded when it was queued: it changed "
                     "after it was queued."),
}

_SCAN_MOST = 100_000          # characters of an item read by the rules; past them the screen says it read no further
_SOURCES_MOST = 20            # sources attached to one item; past them the screen says how many more were named
_REF = re.compile(r"(?<![\w/.:])(\d{1,3}):(\d{1,3})(?![\w:])")
_PID = re.compile(r"(?<![\w/.-])([a-z][a-z0-9.-]{1,40})/([a-z0-9-]{1,40})/(\d{1,3}):(\d{1,3})(?![\w:])")
_EDITION = re.compile(r"(?<![\w.-])(quran-[a-z-]{2,30}|(?:ar|en|ur|fr|de|es|tr|id|ms|bn|fa|ru|zh|hi|sq|bs|it|nl|pt|"
                      r"sv|ta|th|uz|ko|ja|sw|so|ha|am|az|ml|tg|tt|ug|ku|dv|no|pl|ro|cs|bg)\.[a-z][a-z0-9-]{2,30})"
                      r"(?![\w-])")
_TRANSLATION_OR_COMMENTARY = re.compile(r"translat|commentar|tafs[ie]r", re.I)


def _tables() -> Dict[str, Any]:
    """The religious domain's own tables, read from the module that serves the text (no copy here)."""
    from agentic_core.religious_domain import api as _qep
    return {"counts": _qep._AYAH_COUNTS, "arabic": set(_qep._ALLOWED_EDITIONS),
            "withdrawn": dict(_qep._WITHDRAWN_EDITIONS), "translations": set(_qep._TRANSLATION_EDITIONS),
            "rows": dict(_qep._EDITION_ROWS), "provenance": dict(_qep._EDITION_PROVENANCE),
            "practice": _qep.PRACTICE_EDITION}


def _verse_known(t: Dict[str, Any], surah: int, ayah: int) -> bool:
    counts = t["counts"]
    return 1 <= surah < len(counts) and 1 <= ayah <= counts[surah]


def _flag(rule: str, said: str) -> Dict[str, Any]:
    return {"rule": rule, "rule_says": RULES[rule], "found": said, "automated": AUTOMATED,
            "could_not_check": list(NOT_CHECKED), "could_not_check_said": COULD_NOT_CHECK}


def _rows(ids) -> List[Dict[str, Any]]:
    from agentic_core.religious_domain import passages as _passages
    return _passages.rows_said(tuple(ids))


def screen(rec: Dict[str, Any]) -> Dict[str, Any]:
    """The screen of one review-store record: its sources and its flags, with their words. Reads the record; writes
    nothing, calls no model and fetches nothing."""
    from agentic_core.api.scholar_review import body_hash
    from agentic_core.religious_domain import passages as _passages
    from agentic_core.religious_domain.composed_text import VOICE_ARABIC_RE, _VOICE_RUN_RE, faith_ruling_refusal
    t = _tables()
    body = rec.get("body") if isinstance(rec.get("body"), str) else ""
    reference = str(rec.get("reference") or "")
    text = (reference + "\n" + body)[:_SCAN_MOST]
    folded = unicodedata.normalize("NFKC", text)
    #  review 2 (M40): the rules read what a person sees. An invisible character (a zero-width space, a bidi control,
    #  a soft hyphen: Unicode's format characters) inside a reference made "2:300" read as the resolved "2:3" and its
    #  flag fall away; they are left out before any rule reads the text (the item itself is unchanged)
    folded = "".join(c for c in folded if unicodedata.category(c) != "Cf")
    sources: List[Dict[str, Any]] = []
    flags: List[Dict[str, Any]] = []
    named: List[Dict[str, Any]] = []

    def attach(src: Dict[str, Any]) -> None:
        #  F02 (W1971): a source named twice (a lesson's passage and its example the same verse) is one source; it was
        #  counted again as a source "named, not listed"
        if src in named:
            return
        named.append(src)
        if len(sources) < _SOURCES_MOST:
            sources.append(src)

    #  passage ids the item names (edition/riwayah/surah:ayah)
    unresolved = []
    spans = []
    for m in _PID.finditer(folded):
        spans.append(m.span())
        ed, slug, s, a = m.group(1), m.group(2), int(m.group(3)), int(m.group(4))
        #  review 1 (M40): what a flag or a source says is rebuilt from the numbers, never the item's own characters,
        #  so a reference written in Arabic-Indic digits (Arabic script) is never repeated
        said = f"{ed}/{slug}/{s}:{a}"
        known = ed in t["arabic"] or ed in t["translations"]
        riwayah = (t["provenance"].get(ed) or {}).get("riwayah")
        if not known or ed in t["withdrawn"] or not _verse_known(t, s, a) or (
                ed in t["arabic"] and slug != _passages.passage_id(ed, riwayah, s, a).split("/")[1]):
            unresolved.append(said)
            continue
        attach({"kind": "passage", "passage_id": said, "edition": ed, "ref": f"{s}:{a}",
                "register_rows": _rows(t["rows"].get(ed) or ()),
                "basis": "the passage id this item names, resolved against the editions the platform serves"})
    #  bare references (surah:ayah), read as the practice edition's passage
    for m in _REF.finditer(folded):
        if any(a <= m.start() < b for a, b in spans):
            continue
        s, a = int(m.group(1)), int(m.group(2))
        if not _verse_known(t, s, a):
            unresolved.append(f"{s}:{a}")             # review 1 (M40): rebuilt, never the item's own digits
            continue
        ed = t["practice"]
        attach({"kind": "passage", "ref": f"{s}:{a}", "edition": ed,
                "passage_id": _passages.passage_id(ed, (t["provenance"].get(ed) or {}).get("riwayah"), s, a),
                "register_rows": _rows(t["rows"].get(ed) or ()),
                "basis": ("a reference this item names, read as the practice edition's passage; the item's own "
                          "words were not compared with that passage")})
    #  editions and works the item names
    not_rows = []
    for m in _EDITION.finditer(folded):
        if any(a <= m.start() < b for a, b in spans):
            continue                        # the edition of a passage id is said with its passage
        ed = m.group(1)
        if ed in t["withdrawn"] or not (t["rows"].get(ed)):
            not_rows.append(ed)
            continue
        attach({"kind": "edition", "edition": ed, "register_rows": _rows(t["rows"][ed]),
                "basis": "an edition this item names, with the register rows its text comes from"})

    #  F02 review 2: the Arabic rule reads every block of Arabic script (composed_text's voice ranges: Extended-B and the
    #  astral blocks too), and the format characters inside those ranges (the end-of-ayah marks, the number signs,
    #  Extended-B's marks above, the letter mark), which the other rules leave out, are Arabic for it; the byte-order mark
    #  is not
    arabic = "".join(c for c in unicodedata.normalize("NFKC", text)
                     if unicodedata.category(c) != "Cf" or (c != "\ufeff" and VOICE_ARABIC_RE.match(c)))
    runs = len(_VOICE_RUN_RE.findall(arabic)) if VOICE_ARABIC_RE.search(arabic) else 0
    if runs:
        flags.append(_flag("arabic_not_traced", f"{runs} run(s) of Arabic script"))
    if unresolved:
        flags.append(_flag("passage_unresolved", ", ".join(sorted(set(unresolved))[:10])))
    if not_rows:
        flags.append(_flag("work_not_a_row", ", ".join(sorted(set(not_rows))[:10])))
    if faith_ruling_refusal(text, "item") is not None or faith_ruling_refusal(folded, "item") is not None:
        flags.append(_flag("ruling_shaped", "the phrase gates for a ruling or a proof fired, beside a faith term"))
    kind = f"{rec.get('surface') or ''} {rec.get('content_key') or ''}"
    if _TRANSLATION_OR_COMMENTARY.search(kind):
        current = [r for s in sources for r in s.get("register_rows") or []
                   if r.get("held") and r.get("status") == "current" and r.get("permits")]
        if not current:
            flags.append(_flag("no_terms_row", "a translation or a commentary by its surface, with no current terms "
                                               "row among its sources"))
    if rec.get("body_hash") != body_hash(body):
        flags.append(_flag("text_changed", "the recorded fingerprint and the text's own differ"))
    out = {"content_key": rec.get("content_key"), "sources": sources, "flags": flags, "automated": AUTOMATED,
           "not_a_review": NOT_A_REVIEW, "could_not_check": list(NOT_CHECKED), "could_not_check_said": COULD_NOT_CHECK}
    if len(named) > len(sources):
        out["sources_not_listed"] = len(named) - len(sources)
    if len(reference + "\n" + body) > _SCAN_MOST:
        out["read_up_to"] = f"the rules read the item's first {_SCAN_MOST} characters and no further"
    return out


def _awaiting(rec) -> bool:
    from agentic_core.api.scholar_review import IN_REVIEW
    return isinstance(rec, dict) and rec.get("state") == IN_REVIEW


def ordered(recs: Dict[str, Any], screens: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The items in ORDER_RULE's order. The records are copied as they are; none is changed."""
    items = [r for r in recs.values() if isinstance(r, dict)]
    waiting = [r for r in items if _awaiting(r)]
    decided = [r for r in items if not _awaiting(r)]
    waiting.sort(key=lambda r: (0 if (screens.get(r.get("content_key")) or {}).get("flags") else 1,
                                str(r.get("submitted_at") or "")))
    decided.sort(key=lambda r: str(r.get("submitted_at") or ""), reverse=True)
    return [dict(r) for r in waiting + decided]


def opens(user) -> bool:
    """Whether the screen is shown to this caller: the hold released to the public by the Owner's dated release, or
    opened for a review-access account. A register not read whole opens nothing."""
    return bool(_holds.released(HOLD) or _holds.is_open("H30", user))


def _hold_id() -> str:
    hits = [k for k, r in _holds.rows().items() if isinstance(r, dict) and r.get("what") == HOLD_WHAT]
    return hits[0] if len(hits) == 1 else ""


HOLD = "H30"                  # written by w1809_apply.py: the next free id at apply time, the row found by HOLD_WHAT


def _held_text() -> str:
    """W2703 - the screening's hold as its own register row says it (holds.held_text_for: a religious delivery's
    delivered text since W2702), never the held text of a row that is not this one; HELD_TEXT if the row is not read."""
    try:
        return _holds.held_text_for(_holds.row(HOLD))
    except Exception:                       # noqa: BLE001 - not read: the held words, never a delivery not read
        return _holds.HELD_TEXT


def queue_answer(out: Dict[str, Any], recs: Dict[str, Any], user) -> Dict[str, Any]:
    """The queue's answer with the screen beside its items, when the screen opens for this caller; otherwise the answer
    unchanged. `recs` are the records the answer lists; none is written."""
    try:
        if _hold_id() != HOLD or not opens(user):
            return out
    except Exception:                       # noqa: BLE001 - a hold not read opens nothing; the queue is as before
        return out
    screens = {r.get("content_key"): screen(r) for r in recs.values() if _awaiting(r)}
    return {**out, "items": ordered(recs, screens), "screens": screens,
            "screening": {"automated": AUTOMATED, "not_a_review": NOT_A_REVIEW, "order_rule": ORDER_RULE,
                          "rules": dict(RULES), "could_not_check": list(NOT_CHECKED),
                          "could_not_check_said": COULD_NOT_CHECK, "held_text": _held_text(),
                          #  W2703 - the one plain line a delivered feature says (the hold's own, holds.delivered_line)
                          "delivered": _holds.delivered_line(HOLD)},
            **(lessons_beside() if _reads_items(user) else {})}


def _reads_items(user) -> bool:
    """F02 review 1 - the lessons are listed only to a caller who reads the queue's items (scholar_review._reader: the
    administrator, a scholar on the roster, or everyone with sign-in off). A lesson record holds its text and its
    scholars' notes, which no one else reads: a review account off the roster, and everyone once the hold is released,
    read the items' screen as before and no lesson. A reader not read lists none."""
    try:
        from agentic_core.api.scholar_review import _reader
        return bool(_reader(user))
    except Exception:                       # noqa: BLE001 - a reader not read lists no lesson
        return False


def lesson_screen(rec: Dict[str, Any], key: str) -> Dict[str, Any]:
    """F02 (W1971) - the screen of one lesson record awaiting a scholar: screen() over the record's own fields (its
    passage id as its reference, every other field but its state and decisions as its text), the same rules and words.
    Reads the record; writes nothing."""
    from agentic_core.api.scholar_review import body_hash
    body = "\n".join(f"{k}: {v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, sort_keys=True)}"
                     for k, v in sorted(rec.items(), key=lambda kv: str(kv[0]))
                     if k not in ("state", "decisions", "passage_id"))
    passage = rec.get("passage_id") if isinstance(rec.get("passage_id"), str) else ""
    out = screen({"content_key": key, "surface": "lesson", "reference": passage, "body": body,
                  "body_hash": body_hash(body)})
    out["rules_not_read"] = {"text_changed": LESSON_NO_FINGERPRINT}
    return out


def lessons_beside() -> Dict[str, Any]:
    """F02 (W1971) - the lesson records awaiting a scholar (state in_review), each as the store keeps it with its key,
    and the screen of each by its key; listed by lesson id. A store not read lists none and says so."""
    from agentic_core.api.scholar_review import IN_REVIEW
    from agentic_core.religious_domain import lessons as _lessons
    try:
        store = _lessons._load()
    except Exception:                       # noqa: BLE001 - a store not read lists nothing, and says so
        return {"lessons": [], "lesson_screens": {}, "lessons_said": LESSONS_UNREAD}
    waiting = [(_lessons.KEY_PREFIX + str(k), r) for k, r in sorted(store.items(), key=lambda kv: str(kv[0]))
               if isinstance(r, dict) and r.get("state") == IN_REVIEW]
    #  G81 (FU-2154) - body_hash: the record's fingerprint (lessons.record_hash), which a decision on it carries back
    return {"lessons": [{"content_key": key, "record": dict(r), "body_hash": _lessons.record_hash(r)}
                        for key, r in waiting],
            "lesson_screens": {key: lesson_screen(r, key) for key, r in waiting}, "lessons_said": LESSONS_SAID}


def never_decides(user) -> Optional[str]:
    """The refusal for an account that never decides on religious content here (a review account the Owner's command
    made), or None. Read from the users store with sign-in on, never from the request."""
    from agentic_core.auth import core as _core
    try:
        kind = _core.review_account_kind(user)
    except Exception:                       # noqa: BLE001 - an account whose kind cannot be read does not decide
        return NEVER_DECIDES
    return NEVER_DECIDES if kind else None
