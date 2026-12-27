"""THE SEARCH OF THE SOURCED TEXT AND THE COMPANION ON THE QURAN PAGES (W1911; vision item P6.6 clauses 1 and 2).

THE SEARCH (hold HOLD_SEARCH, found by SEARCH_WHAT). A learner types words; the platform finds the verses whose fetched
text holds them. No model is on this path, and nothing is composed, summarised, paraphrased or scored:
- an English query is matched, as a string, over the named English rendering (the 1930 rendering, en.pickthall) as the
  platform fetched it from its source; an Arabic-script query the learner typed is matched over the fetched Arabic
  (the practice edition), both sides read through W483's normalisation (api._skeleton: the marks, the tatweel and the
  spaces taken out, for the comparison only). The text SHOWN is never rewritten: each result is a passage id (W1725)
  with the source's own text at that id inserted as the source holds it (W483's Basmala separation, as the surah
  route shows it), the source's credit and its register rows;
- only what the platform has already fetched (its cache of the source) is searched: the search fetches nothing, so it
  says how much of the text it holds and that a verse not yet fetched is not found; W1957b: the page and each searched
  answer say it plainly with the count (SO_FAR, "N of 6,236"), and the Owner's machine command (FETCH_COMMAND,
  rendering_fetch.py) fetches the named rendering whole into the same cache, on the source's terms as recorded;
- the results are in the Qur'an's own order (surah, then ayah), at most MOST_RESULTS, with how many matched. There is
  no relevance score: an order by meaning would be a reading of the text, which this platform does not give;
- a question asking for a ruling (W1957's is_ruling, over W1957's ruling_text: one detector) returns no passage as an
  answer: "this needs a scholar", and where Ask a Scholar is (P6.7's people, H14, or P6.17's AI draft, H22, whichever
  is built, named), or that it is not built yet. Nothing is sent to it from here.

THE COMPANION (hold HOLD_COMPANION, found by COMPANION_WHAT). The platform's avatar on the Quran pages
(components/QuranCompanion.tsx), in one fixed calm appearance (APPEARANCE: constants, never from anything a learner
typed or said). It points: it offers links to approved material (W1905's lessons and explanations, W1906's tracks,
W1957's study companion, each where its own hold opens for the account) and the search. A typed or spoken question that
asks for a ruling is refused with the scholar's route; any other question is answered only with where to look. It
never composes religious text: every string it answers is one of this module's constants (test_w1911 counts them).
Spoken navigation (lib/onDeviceSpeech.ts) runs on the page only where an on-device engine is reported; it is held with
the companion.

NOTHING IS KEPT: a query or a question is read from the request's body (never its address, which logs keep), bounded,
and dropped when the answer is made; no store is written.

HELD: built, held from the public, ON for the Owner's review accounts only, with sign-in on, never for a child's account
in this phase (adults only, as W1957), and with sign-in off for no one: every other account is answered 423 with the
hold's sentence, a child's 403 with CHILD_NEVER. A review account searches and reads; it approves or releases nothing.
W2702 (the Owner's rulings of 5 Dec 2026): DELIVERED FOR REVIEW. Both holds are religious deliveries: holds.is_open opens
them for the install's signed-in adults while sign-up is closed, and with sign-in off on a machine that is not a
production deployment (nothing is kept, so no account is needed); each answer says holds.delivered_line. A scholar
reviews both (docs/SCHOLAR_REVIEW_LIST.json) before the public sees them.
"""
from __future__ import annotations

import json
import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Request

from agentic_core.auth.core import get_current_user
from agentic_core.religious_domain import roles as _roles

#  each hold's id is the register's next free id when the round was integrated, written here (and in its is_open line)
#  by the round's replay; the register's row is found by its `what`, and a row whose `what` is not this one opens
#  nothing (review 1: an id another round took first never opens this round's routes, nor counts a use under it)
HOLD_SEARCH = "H42"
SEARCH_WHAT = "the search of the sourced text"
HOLD_COMPANION = "H43"
COMPANION_WHAT = "the companion on the Quran pages and spoken navigation"
HELD_SEARCH = ("Held: the search of the sourced text is built and held from the public until the Owner releases it. It "
               "is open only to the Owner's review accounts, and this account is not one of them. Nothing was searched "
               "or kept.")
HELD_COMPANION = ("Held: the companion on the Quran pages is built and held from the public until the Owner releases "
                  "it. It is open only to the Owner's review accounts, and this account is not one of them. Nothing was "
                  "read or kept.")
CHILD_NEVER = ("This is a child's account: the search and the companion are for adult learners only in this phase. "
               "Nothing was read or kept.")

MOST_QUERY = 200                     # characters of a query or a question
MOST_RESULTS = 20                    # passages shown for one query
MOST_BYTES = 2_048                   # a request body, read in chunks and refused past this
MOST_FILE_BYTES = 4_000_000          # one fetched file of the cache; a larger file is not read
MOST_FILES = 20_000                  # files of ONE KIND's names read for one query (one per verse at most: 6,236)
MOST_NAMES = 400_000                 # names of the cache's folder looked at for one query (review 1)
LEAST_LETTERS = 2                    # an Arabic query's letters, as W483's skeleton counts them
LEAST_ENGLISH = 3                    # an English query's characters

ARABIC_EDITION = "quran-uthmani"     # the practice edition (api.PRACTICE_EDITION), its fetched text
RENDERING_EDITION = "en.pickthall"   # the named 1930 rendering of the meanings, its fetched text

BAD_QUERY = (f"Nothing was searched: a query is sent as one field, query: English words ({LEAST_ENGLISH} to "
             f"{MOST_QUERY} characters, with no Arabic script) or Arabic letters typed by you (at least {LEAST_LETTERS} "
             f"letters, with no other script).")
BAD_QUESTION = (f"Nothing was read: a question is sent as one field, question, of 1 to {MOST_QUERY} characters.")
SEARCHED = ("Each passage holds the words you typed, matched as a string over the text this platform has fetched from "
            "its source; each is shown as the source holds it, in the Qur'an's order. Nothing here is a reading or an "
            "explanation, and no passage is ranked above another.")
NONE_FOUND = ("No passage of the text this platform has fetched so far holds these words. A verse the platform has "
              "not fetched yet is not searched.")
COVERS = ("only the text this platform has already fetched from its source is searched (the search fetches nothing); "
          "a verse not yet fetched is not found")
#  G184 - an Arabic search while the Owner's file is pinned: the whole of it is searched, and nothing was fetched
COVERS_FILE = "the whole text of the file kept with this platform is searched (6,236 verses), and nothing is fetched"
SEARCHED_FILE = ("Each passage holds the letters you typed, matched as a string over the file of the text kept with this "
                 "platform; each is shown as the file has it, in the Qur'an's order. Nothing here is a reading or an "
                 "explanation, and no passage is ranked above another.")
NONE_IN_FILE = "No verse of the file of the text kept with this platform holds these letters."
MATCHED_BY = ("a string match: the English as written, any case; the Arabic letters as typed, compared after W483's "
              "normalisation takes out the marks, the tatweel and the spaces (for the comparison only: the text shown "
              "is the source's)")
#  W1957b (the Owner's local check, 5 Dec 2026): on a new install nothing is fetched yet, and the search found nothing
#  without saying why; the page and every searched answer now say how much is held, with the count (N of the 6,236)
SO_FAR = "Only the verses this platform has fetched so far are searched"
VERSES = 6236                        # the ayaat of the Hafs (Kufan) count, api._AYAH_COUNTS's sum (W1957b's guard)
FETCH_COMMAND = "python -m agentic_core.religious_domain.sourced_search fetch-rendering"
NO_MODEL = "no model is asked: nothing is composed, summarised, paraphrased, ranked by meaning or scored"
NOTHING_KEPT = "the query is read from the request's body and is not kept; no store is written"
NEEDS_SCHOLAR = ("This needs a scholar: it reads as a question asking for a ruling, and no passage is given here as its "
                 "answer. Nothing was searched or kept.")
ASK_NOT_BUILT = " Ask a Scholar is not built yet, so nothing was sent; a qualified scholar you choose is the route."
ASK_BUILT = " Ask a Scholar is where this question goes ({which}); nothing was sent from here: ask it there."
#  where Ask a Scholar is, by the hold that holds it (P6.7's people, P6.17's AI draft): whichever is built is named
ASK_HOLDS = (("H14", "Ask a Scholar, answered by people"),
             ("H22", "AI Ask-a-Scholar, every sentence checked against its source"))

#  ── the companion's words: every string it answers is one of these (test_w1911 L3 counts them) ──────────────────────
COMPANION_SAYS = ("I point to approved material and to the search of the sourced text. I do not explain the Qur'an, I "
                  "do not answer questions about the faith and I give no rulings.")
COMPANION_POINTS = ("I do not answer questions: I point to where to look. Search the sourced text for words, or open "
                    "the approved material below. Nothing you typed was kept.")
#  W2704 (an adviser demo) - "Where can I read about patience?" was answered with where to look and no passage. A
#  question of that form (where, how or which, with read, find, look, verses or passages, and "about" or "on" a few
#  words) is now also pointed: the same string match as the search over the fetched English rendering, in the Qur'an's
#  order, gives the passages' references (never their text, never the words asked: nothing is said back). With nothing
#  fetched on this machine it says so, and how the text is fetched, rather than nothing
MOST_POINTERS = 5
POINTED = ("These passages of the fetched English rendering hold the words of your question, matched as a string in the "
           "Qur'an's order (no reading of their meaning): open one with the search to read it as its source gives it.")
POINT_NONE = ("No passage of the English rendering fetched on this machine holds the words of your question; a verse "
              "not yet fetched is not found.")
POINT_NOT_FETCHED = ("The text has not been fetched on this machine yet, so no passage can be pointed to. It is fetched "
                     "once, online, by the machine's owner: " + FETCH_COMMAND + " (the demo launcher's prepare runs it).")
_WHERE_Q = re.compile(r"\b(?:where|how|which)\b.*\b(?:read|find|look|verses?|passages?)\b", re.I | re.S)
_ABOUT_Q = re.compile(r"\b(?:about|on)\s+(.{1,80})", re.I | re.S)
_FILLER = frozenset(("here", "there", "this", "that", "these", "those", "please", "the", "and", "for", "with", "from",
                     "quran", "qur'an", "verse", "verses", "passage", "passages", "text", "read", "find", "look", "can",
                     "about", "some", "any", "which", "where", "what"))


def topic_words(question: Any) -> List[str]:
    """W2704 - the words a where-to-read question asks about (at most three, folded as the search folds), or none when
    the question is not of that form. Read for the match only: never said back or kept."""
    q = str(question or "")
    if not _WHERE_Q.search(q):
        return []
    m = _ABOUT_Q.search(q)
    if not m:
        return []
    return [w for w in re.findall(r"[a-z']{3,}", english(m.group(1))) if w not in _FILLER][:3]


def pointers(question: Any) -> Optional[Dict[str, Any]]:
    """W2704 - the companion's pointer for a where-to-read question: the references (passage id and label, surah and
    ayah) of at most MOST_POINTERS fetched verses of the English rendering holding every word asked, in surah order;
    None for any other question. Nothing is composed, ranked by meaning or fetched."""
    words = topic_words(question)
    if not words:
        return None
    text = fetched("english")
    if not text:
        return {"said": POINT_NOT_FETCHED, "passages": [], "held_fetched": 0, "of": VERSES}
    hits = []
    for (s, a) in sorted(text):
        body = english(text[(s, a)][0])
        if all(w in body for w in words):
            hits.append({"passage_id": _pid(RENDERING_EDITION, s, a), "surah_number": s, "ayah_number": a,
                         "passage_label": _label(RENDERING_EDITION, s, a)})
            if len(hits) >= MOST_POINTERS:
                break
    return {"said": POINTED if hits else POINT_NONE, "passages": hits, "held_fetched": len(text), "of": VERSES}


COMPANION_NEVER = ("the companion never writes religious text, never explains, translates or summarises a passage, "
                   "never gives a ruling, and never voices Arabic; its appearance is fixed and never follows anything "
                   "you type or say")
#  the fixed calm appearance (X6): constants, never read from a query, a voice or anything inferred
APPEARANCE = {"expression": "calm", "tone": "plain", "face": "still", "motion": "none"}
#  the approved material the companion points to: (key, label, the hold that opens it, the page section's test id)
LINKS = (("tracks", "The four tracks and their approved lessons", "H37", "track-page"),
         ("lessons", "Approved lessons and explanations", "H35", "authored-lessons"),
         ("study-companion", "The study companion (passages quoted by reference)", "H23", "study-companion"),
         ("search", "Search the sourced text", HOLD_SEARCH, "quran-companion-search"))


# ── the hold ────────────────────────────────────────────────────────────────────────────────────────────────────────

def _child(u: Any) -> bool:
    from agentic_core.religious_domain import study_companion as _sc
    return _sc._child(u)


def _signed_adult(user: Any) -> Optional[dict]:
    from agentic_core.auth import core as _core
    u = user if isinstance(user, dict) else None
    if u is None or not _core.auth_enabled() or not u.get("username") or not u.get("user_id") or _child(u):
        return None
    return u


def _sign_in_off(user: Any) -> bool:
    """W2702 - sign-in off (no account): holds.is_open decides (never on a production deployment)."""
    from agentic_core.auth import core as _core
    from agentic_core import preview as _pv3400       # W3400 - the preview's made-up adult is sign-in off too
    if _pv3400.is_preview_person(user) and not _child(user):
        return not _core.auth_enabled()
    return not isinstance(user, dict) and not _core.auth_enabled()


def _hold_is(hold_id: str, what: str) -> bool:
    """Whether the register's row at this id is this round's hold (its `what`); any other row, or none, is not."""
    from agentic_core import holds as _holds
    return _holds.row(hold_id).get("what") == what


def search_opens(user: Any) -> bool:
    """Whether the search opens for this account: sign-in on, a signed-in adult, the register's row at HOLD_SEARCH
    being SEARCH_WHAT's, and the Owner's dated release of it or one of the Owner's review accounts. Fails closed on any
    register problem."""
    from agentic_core import holds as _holds
    u = _signed_adult(user)
    if u is None and not _sign_in_off(user):
        return False
    try:
        if not _hold_is(HOLD_SEARCH, SEARCH_WHAT):
            return False
        return bool(_holds.released(HOLD_SEARCH) or _holds.is_open("H42", u))  # the search
    except Exception:                       # noqa: BLE001 - a register not read whole, or no row: nothing opens
        return False


def companion_opens(user: Any) -> bool:
    """Whether the companion (and spoken navigation) opens for this account; as search_opens, for HOLD_COMPANION."""
    from agentic_core import holds as _holds
    u = _signed_adult(user)
    if u is None and not _sign_in_off(user):
        return False
    try:
        if not _hold_is(HOLD_COMPANION, COMPANION_WHAT):
            return False
        return bool(_holds.released(HOLD_COMPANION) or _holds.is_open("H43", u))  # the companion
    except Exception:                       # noqa: BLE001 - a register not read whole, or no row: nothing opens
        return False


def _learner(user: Any, which: str) -> dict:
    """The signed-in adult the hold opens for, or the held refusal (423, the hold's sentence); a child's account never
    (403, its own sentence: an age rule, not a hold)."""
    who = user if isinstance(user, dict) else None
    if _child(who):
        raise HTTPException(status_code=403, detail=CHILD_NEVER)
    if which == "search" and not search_opens(who):
        raise HTTPException(status_code=423, detail=HELD_SEARCH)
    if which == "companion" and not companion_opens(who):
        raise HTTPException(status_code=423, detail=HELD_COMPANION)
    return who


# ── the reading of a query ──────────────────────────────────────────────────────────────────────────────────────────

def _is_arabic(ch: str) -> bool:
    from agentic_core.ai import quran_arabic_gate as _qag
    return _qag.is_arabic(ch)


def skeleton(text: Any) -> str:
    """W483's normalisation (religious_domain/api.py _skeleton): no BOM, marks, tatweel or spaces. Comparison only."""
    from agentic_core.religious_domain import api as _rd
    return _rd._skeleton(str(text or ""))


def english(text: Any) -> str:
    """An English text as the match reads it: compatibility folded, any case, spaces made one. Comparison only."""
    return " ".join(unicodedata.normalize("NFKC", str(text or "")).casefold().split())


def read_query(doc: Any) -> Tuple[str, str]:
    """("arabic", the query) or ("english", the query), or a 422 that says nothing back."""
    if not isinstance(doc, dict) or set(doc) != {"query"} or not isinstance(doc["query"], str):
        raise HTTPException(status_code=422, detail=BAD_QUERY)
    q = doc["query"]
    if len(q) > MOST_QUERY or not q.strip():
        raise HTTPException(status_code=422, detail=BAD_QUERY)
    if any(_is_arabic(c) for c in q):
        if not all(_is_arabic(c) or c.isspace() for c in q) or len(skeleton(q)) < LEAST_LETTERS:
            raise HTTPException(status_code=422, detail=BAD_QUERY)
        return "arabic", q
    from agentic_core.religious_domain.study_companion import companion as _co
    if _co.holds_arabic(q) or len(q.strip()) < LEAST_ENGLISH:       # Arabic written as escapes: not a typed query
        raise HTTPException(status_code=422, detail=BAD_QUERY)
    return "english", " ".join(q.split())


def is_ruling(text: str) -> bool:
    """W1957's detector (study_companion.companion.is_ruling over its ruling_text): one detector, not a second."""
    from agentic_core.religious_domain.study_companion import companion as _co
    return _co.is_ruling(text)


def ask_a_scholar() -> Dict[str, Any]:
    """Where a ruling question goes: Ask a Scholar, by whichever of its holds is built (named), or not built yet; and
    W1808's way to find a qualified scholar. Nothing is sent to it from here."""
    from agentic_core import holds as _holds
    from agentic_core.religious_domain import composed_text as _ct
    which = []
    for hid, label in ASK_HOLDS:
        try:
            if _holds.row(hid).get("built") is True:
                which.append({"hold": hid, "what": label})
        except Exception:                   # noqa: BLE001 - a register not read whole: said as not built
            pass
    said = NEEDS_SCHOLAR + (ASK_BUILT.format(which="; ".join(w["what"] for w in which)) if which else ASK_NOT_BUILT)
    return {"to": "Ask a Scholar", "built": bool(which), "which": which, "sent": False, "said": said,
            "scholar_route": _ct._scholar_route()}


# ── the fetched text ────────────────────────────────────────────────────────────────────────────────────────────────

_SURAH_FILE = re.compile(r"^surah_(\d{1,3})_" + re.escape(ARABIC_EDITION) + r"\.json$")
_AYAH_FILE = re.compile(r"^(?:ayah_full|ayah)_(\d{1,3})_(\d{1,3})_" + re.escape(ARABIC_EDITION) + r"\.json$")
_RENDERING_FILE = re.compile(r"^translation_(\d{1,3})_(\d{1,3})_" + re.escape(RENDERING_EDITION) + r"\.json$")


def _read_cached(p) -> Optional[dict]:
    try:
        if p.stat().st_size > MOST_FILE_BYTES:
            return None
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError, RecursionError):
        return None
    return d if isinstance(d, dict) and isinstance(d.get("data"), dict) else None


def _real(s: int, a: int) -> bool:
    from agentic_core.religious_domain import api as _rd
    return 1 <= s <= 114 and 1 <= a <= _rd._AYAH_COUNTS[s]


def fetched(kind: str) -> Dict[Tuple[int, int], Tuple[str, Optional[str]]]:
    """{(surah, ayah): (the source's text as fetched, when it was fetched)} for one kind ("arabic" or "english"), read
    from the platform's cache of the source (api._QURAN_CACHE), bounded. A verse twice (a surah file and an ayah file)
    is read from the surah file. Nothing is fetched."""
    from agentic_core.religious_domain import api as _rd
    out: Dict[Tuple[int, int], Tuple[str, Optional[str]]] = {}
    if kind == "arabic" and _rd._from_file(ARABIC_EDITION):         # G184 - the pinned file is this edition's one source
        return {k: (t, None) for k, t in (_rd._pinned.verses() or {}).items()}
    #  review 1 (W1911): the bound is taken over this kind's own names, not over the folder's first names in the
    #  order the disk lists them: the cache holds every edition's files, and a bound over all of them dropped fetched
    #  verses of this kind at random while the answer said the whole fetched text was searched
    mine = (_SURAH_FILE, _AYAH_FILE) if kind == "arabic" else (_RENDERING_FILE,)
    try:
        names = sorted(p.name for _, p in zip(range(MOST_NAMES), _rd._QURAN_CACHE.iterdir())
                       if any(r.match(p.name) for r in mine))[:MOST_FILES]
    except OSError:
        return out
    for name in names:
        if kind == "arabic":
            m = _SURAH_FILE.match(name)
            if m:
                d = _read_cached(_rd._QURAN_CACHE / name)
                ayahs = ((d or {}).get("data") or {}).get("data", {}).get("ayahs") if d else None
                s = int(m.group(1))
                for x in ayahs if isinstance(ayahs, list) else []:
                    a = x.get("numberInSurah") if isinstance(x, dict) else None
                    t = x.get("text") if isinstance(x, dict) else None
                    if isinstance(a, int) and isinstance(t, str) and t.strip() and _real(s, a):
                        out[(s, a)] = (t, d.get("fetched_at"))
                continue
        m = (_AYAH_FILE if kind == "arabic" else _RENDERING_FILE).match(name)
        if not m:
            continue
        s, a = int(m.group(1)), int(m.group(2))
        if (s, a) in out or not _real(s, a):
            continue
        d = _read_cached(_rd._QURAN_CACHE / name)
        inner = ((d or {}).get("data") or {}).get("data") if d else None
        if not isinstance(inner, dict):
            continue
        if kind == "english" and (inner.get("edition") or {}).get("identifier") != RENDERING_EDITION:
            continue                        # the source answered another edition: not shown under this one's name
        t = inner.get("text")
        if isinstance(t, str) and t.strip():
            out[(s, a)] = (t, d.get("fetched_at"))
    return out


async def shown_arabic(raw: str, s: int, a: int) -> Tuple[str, Optional[str]]:
    """The verse's Arabic as the surah route shows it (W483: the BOM taken off and, for ayah 1, the edition's prepended
    Basmala separated when its reference, ayah 1:1, is held fetched). Never fetches: without that reference nothing is
    separated and the basis says so."""
    from agentic_core.religious_domain import api as _rd
    if _rd.basmala_is_prepended(s, a) and not _rd._from_file(ARABIC_EDITION) and not _rd._cache_read(f"ayah_{ARABIC_EDITION}_1_1_basmala_ref"):
        return (raw or "").replace(_rd._BOM, "").strip(), (
            "not checked: the reference for the edition's prepended Basmala (ayah 1:1) is not fetched, so nothing was "
            "separated")
    text, note = await _rd.normalise_ayah_text(raw, s, a, ARABIC_EDITION)
    return text, note.get("basmala_basis")


# ── the search ──────────────────────────────────────────────────────────────────────────────────────────────────────

def so_far(n: int) -> str:
    """W1957b - the plain sentence of how much of the text is searched: N of the 6,236 verses, as fetched so far."""
    return f"{SO_FAR} ({int(n):,} of {VERSES:,})."


def held_counts() -> Dict[str, int]:
    """W1957b - how many verses of each kind the search would read now (the same reading as the search), and of how
    many."""
    return {"english": len(fetched("english")), "arabic": len(fetched("arabic")), "of": VERSES}


def _credit(edition: str) -> Dict[str, Any]:
    from agentic_core.religious_domain import api as _rd
    return {"edition": edition, "credit": _rd._credit(edition),
            "rows": [r.get("id") for r in _rd._register_rows(edition)]}


def _label(edition: str, s: int, a: int) -> str:
    from agentic_core.religious_domain import passages as _passages
    return _passages.passage_label(edition, None, s, a, translation=True)


def _pid(edition: str, s: int, a: int) -> str:
    from agentic_core.religious_domain import api as _rd
    from agentic_core.religious_domain import passages as _passages
    return _passages.passage_id(edition, (_rd._EDITION_PROVENANCE.get(edition) or {}).get("riwayah"), s, a)


async def search(doc: Any) -> Dict[str, Any]:
    """The search's answer to one request (the route has checked the hold). See the module's words."""
    from agentic_core import holds as _holds
    kind, q = read_query(doc)
    out: Dict[str, Any] = {"asked": "Arabic letters" if kind == "arabic" else "English words", "ruling": None,
                           "passages": [], "matched": 0, "shown": 0, "most": MOST_RESULTS, "order": "surah, then ayah",
                           "covers": COVERS, "matched_by": MATCHED_BY, "model": NO_MODEL, "kept": NOTHING_KEPT,
                           "hold": HOLD_SEARCH, "band": _holds.delivered_line(HOLD_SEARCH),
                           "delivered": _holds.delivered_line(HOLD_SEARCH)}    # W2702 - the page's one plain line
    if is_ruling(q):
        routed = ask_a_scholar()
        out.update(ruling=routed, said=routed["said"])
        return out
    edition = ARABIC_EDITION if kind == "arabic" else RENDERING_EDITION
    text = fetched(kind)
    from agentic_core.religious_domain import api as _rd
    filed = kind == "arabic" and _rd._from_file(edition)            # G184
    needle = skeleton(q) if kind == "arabic" else english(q)
    hits: List[Dict[str, Any]] = []
    matched = 0
    for (s, a) in sorted(text):
        raw, at = text[(s, a)]
        if kind == "arabic":
            shown, basis = await shown_arabic(raw, s, a)
            if needle not in skeleton(shown):
                continue
        else:
            shown, basis = raw, None
            if needle not in english(raw):
                continue
        matched += 1
        if len(hits) >= MOST_RESULTS:
            continue
        hit = {"passage_id": _pid(edition, s, a), "surah_number": s, "ayah_number": a, **_credit(edition),
               "fetched_at": at, "source": _rd._pinned.SOURCE if filed else "alquran.cloud"}
        if kind == "arabic":
            hit.update(text_arabic=shown, basmala_basis=basis)
        else:
            #  W1957b - a translation carries no riwayah: its id stays as the scheme makes it, its label says so
            hit.update(translation_text=shown, is_quran_text=False, passage_label=_label(edition, s, a))
        hits.append(hit)
    out.update(passages=hits, matched=matched, shown=len(hits), held_fetched=len(text),
               said=SEARCHED if hits else NONE_FOUND, so_far=so_far(len(text)), of=VERSES)
    if filed:
        no = None if text else _rd._pinned.why()                    # held for this person, or a file that failed its check
        out.update(covers=no or COVERS_FILE, so_far=no or COVERS_FILE, said=no or (SEARCHED_FILE if hits else NONE_IN_FILE))
    return out


# ── the companion ───────────────────────────────────────────────────────────────────────────────────────────────────

def links(user: Any) -> List[Dict[str, Any]]:
    """The approved material the companion offers, each said open or held for this account by its own hold's check."""
    from agentic_core.religious_domain import authored_lessons as _al
    from agentic_core.religious_domain import study_companion as _sc
    from agentic_core.religious_domain.authored_lessons import tracks as _tr
    checks = {"H37": _tr.opens, "H35": _al.opens, "H23": _sc.opens, HOLD_SEARCH: search_opens}
    out = []
    for key, label, hid, target in LINKS:
        try:
            is_open = bool(checks[hid](user))
        except Exception:                   # noqa: BLE001 - a check that cannot run opens nothing
            is_open = False
        out.append({"key": key, "label": label, "hold": hid, "target": target, "open": is_open})
    return out


def companion_about(user: Any) -> Dict[str, Any]:
    from agentic_core import holds as _holds
    found = links(user)
    #  W1957b - where the search opens for this account, how much of the text it holds now, said on the page
    searched = ({"said": SO_FAR, **held_counts()}
                if any(x["key"] == "search" and x["open"] for x in found) else None)
    return {"says": COMPANION_SAYS, "never": COMPANION_NEVER, "appearance": dict(APPEARANCE), "links": found,
            "kept": NOTHING_KEPT, "hold": HOLD_COMPANION, "band": _holds.delivered_line(HOLD_COMPANION), "search_so_far": searched,
            "delivered": _holds.delivered_line(HOLD_COMPANION)}        # W2702 - the page's one plain line


def companion_answer(doc: Any, user: Any) -> Dict[str, Any]:
    """The companion's answer to a typed (or spoken) question: a ruling question refused with the scholar's route; any
    other answered only with where to look. Nothing of the question is said back or kept; nothing is composed."""
    from agentic_core import holds as _holds
    if (not isinstance(doc, dict) or set(doc) != {"question"} or not isinstance(doc["question"], str)
            or not doc["question"].strip() or len(doc["question"]) > MOST_QUERY):
        raise HTTPException(status_code=422, detail=BAD_QUESTION)
    out: Dict[str, Any] = {"appearance": dict(APPEARANCE), "ruling": None, "links": links(user),
                           "never": COMPANION_NEVER, "kept": NOTHING_KEPT, "hold": HOLD_COMPANION, "band": _holds.delivered_line(HOLD_COMPANION)}
    if is_ruling(doc["question"]):
        routed = ask_a_scholar()
        out.update(ruling=routed, said=routed["said"])
        return out
    out["said"] = COMPANION_POINTS
    #  W2704 - a where-to-read question is also pointed to passages (or told plainly that nothing is fetched yet)
    pointed = pointers(doc["question"])
    if pointed is not None:
        out["pointed"] = pointed
    return out


# ── the routes, under /api/v1/qep ───────────────────────────────────────────────────────────────────────────────────

_ASKS = [Depends(get_current_user)]
router = APIRouter(tags=["qep"], route_class=_roles.RoledRoute)


async def _doc(request: Request):
    """The JSON body, read in chunks and refused past its bound before it is parsed; never said back."""
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > MOST_BYTES:
            raise HTTPException(status_code=413, detail=f"Nothing was read: a body is at most {MOST_BYTES} bytes.")
    try:
        return json.loads(body.decode("utf-8")) if body.strip() else None
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise HTTPException(status_code=422, detail="Nothing was read: the body is not JSON text.")


@router.post("/sourced-search", dependencies=_ASKS)
async def sourced_search(request: Request, user: dict | None = Depends(get_current_user)):
    """Words typed by the learner, matched over the fetched text: verbatim passages with their source (the module)."""
    _learner(user if isinstance(user, dict) else None, "search")
    return await search(await _doc(request))


@router.get("/quran-companion", dependencies=_ASKS)
async def quran_companion_about(user: dict | None = Depends(get_current_user)):
    """What the companion is, its fixed appearance and the approved material it points to, for this account."""
    who = _learner(user if isinstance(user, dict) else None, "companion")
    return companion_about(who)


@router.post("/quran-companion", dependencies=_ASKS)
async def quran_companion_ask(request: Request, user: dict | None = Depends(get_current_user)):
    """A typed or spoken question: a ruling refused with the scholar's route, any other pointed to where to look."""
    who = _learner(user if isinstance(user, dict) else None, "companion")
    return companion_answer(await _doc(request), who)


#  W1957b - the Owner's machine command that fetches the named rendering whole into the cache the routes read
#  (religious_domain/rendering_fetch.py): python -m agentic_core.religious_domain.sourced_search fetch-rendering
if __name__ == "__main__":
    import sys as _sys
    from agentic_core.religious_domain import rendering_fetch as _rf
    _sys.exit(_rf.main())
