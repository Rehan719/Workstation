"""
QEP — Quran Education Platform HTTP Surface

Mounts the existing religious_domain engines as proper FastAPI endpoints.
All Quran text comes from external authoritative APIs only — NEVER AI-generated.

IMMOVABLE CONSTRAINTS (from WORKSTATION_CONSTITUTION.md):
  - Never AI-generate Arabic Quran text
  - Source ONLY from quran.com / alquran.cloud / tanzil.net
  - Human review required for recitation scoring — AI assists only
  - All AI-generated content clearly labelled as AI-assisted

  GET  /api/v1/qep/suwar              — list all surahs (from alquran.cloud)
  GET  /api/v1/qep/surah/{number}     — get surah text (from alquran.cloud)
  GET  /api/v1/qep/ayah/{surah}/{ayah} — get single ayah
  POST /api/v1/qep/hifz/schedule      — generate SM-2 memorisation schedule
  POST /api/v1/qep/hifz/review        — record a review session, get next interval
  GET  /api/v1/qep/hifz/progress/{uid} — get memorisation progress matrix
  POST /api/v1/qep/tajweed/analyse    — WRITTEN-recall comparison (text only; never recitation)
  POST /api/v1/qep/tajweed/lesson     — AI-generated tajweed lesson plan (labelled)
  GET  /api/v1/qep/gamification/{uid} — get learner gamification state
  POST /api/v1/qep/gamification/award — award XP for a learning achievement
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import time
from pathlib import Path
from urllib.parse import urlsplit
from agentic_core.config import data_path
from typing import Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException
from agentic_core.auth.core import get_current_user

#  W683 - THE ROUTER IS MOUNTED OPEN because the sourced text and its translations are public reference. Every
#  route that keeps or reads something about a learner, takes a contribution or runs a composition asks who is
#  calling HERE. With authentication off this returns nobody and changes nothing. It does NOT yet tie a typed
#  learner id to the caller - that is the Quran platform round's, after sign-in.
_ASKS = [Depends(get_current_user)]
from pydantic import BaseModel, Field

from agentic_core.config import atomic_write_json, store_lock

from agentic_core.ai.gateway import gateway
from agentic_core.religious_domain.memorization.engine import MemorizationEngine
from agentic_core.religious_domain.tajwid.coach import TajwidCoach
from agentic_core.religious_domain import passages as _passages                                  # W1725
from agentic_core.religious_domain import pinned_text as _pinned                                 # G184
from fastapi import Response as _Kept184                                                         # G184 review 1
from agentic_core.religious_domain.composed_text import withhold_arabic as _withhold_arabic      # W1723 (W738's rule)
from agentic_core.religious_domain import consent as _consent                                    # W1729 (FU-1930)

from agentic_core.religious_domain import roles as _roles                                        # W1772 (FU-1927)

#  W1772 (FU-1927) - every successful answer of this router says its content role (religious_domain/roles.py)
logger = logging.getLogger("religious_domain.api")
router = APIRouter(prefix="/api/v1/qep", tags=["qep"], route_class=_roles.RoledRoute)

_hifz_engine = MemorizationEngine()
_tajweed_coach = TajwidCoach()
# W439 — GamifiedLearning is NOT constructed here any more: its award path requires a middleware
# that does not exist, and the methods this file used to probe for never existed either (which is
# how every award fell to a fallback claiming "recorded" while persisting nothing). The persisted
# award store below is the real implementation.

_QURAN_API = "https://api.alquran.cloud/v1"

# W439 audit catch (HIGH): uid was interpolated into store paths unvalidated — a body uid of
# "../../organism_config" resolved OUTSIDE the store and atomic_write_json would clobber
# governance files. One choke point covers every uid-taking route.
_UID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def _safe_uid(uid: str) -> str:
    if not _UID_RE.fullmatch(uid or ""):
        raise HTTPException(status_code=400,
                            detail="uid must match [A-Za-z0-9_-]{1,64} — path segments are refused")
    return uid


# The Qur'an's per-surah ayah counts — fixed facts of the text (Hafs numbering), used to refuse
# schedules/reviews for ayaat that do not exist. A "memorised" claim about an ayah outside the
# Qur'an would be a claim about scripture that exceeds reality.
_AYAH_COUNTS = [0, 7, 286, 200, 176, 120, 165, 206, 75, 129, 109, 123, 111, 43, 52, 99, 128, 111,
                110, 98, 135, 112, 78, 118, 64, 77, 227, 93, 88, 69, 60, 34, 30, 73, 54, 45, 83,
                182, 88, 75, 85, 54, 53, 89, 59, 37, 35, 38, 29, 18, 45, 60, 49, 62, 55, 78, 96,
                29, 22, 24, 13, 14, 11, 11, 18, 12, 12, 30, 52, 52, 44, 28, 28, 20, 56, 40, 31,
                50, 40, 46, 42, 29, 19, 36, 25, 22, 17, 19, 26, 30, 20, 15, 21, 11, 8, 8, 19, 5,
                8, 8, 11, 11, 8, 3, 9, 5, 4, 7, 3, 6, 3, 5, 4, 5, 6]

# Immutable-text cache — the Qur'an does not change; availability of sacred text must not depend
# on a third party per request (offline serves from cache, source honestly labelled cached)
_QURAN_CACHE = data_path("quran_cache")
_QURAN_CACHE.mkdir(parents=True, exist_ok=True)


def _cache_read(name: str):
    p = _QURAN_CACHE / f"{name}.json"
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None
    return None


def _cache_write(name: str, data, fetched_at: str | None = None) -> None:
    try:
        p = _QURAN_CACHE / f"{name}.json"
        with store_lock(p):
            atomic_write_json(p, {"fetched_at": fetched_at or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                  "data": data})
    except Exception:
        pass


#  G156 (FU-3447) - ONE DOOR TO THE TEXT'S PUBLISHER. Opening a page made the server ask alquran.cloud whenever a text was
#  not kept, no switch governed it, and a refused text was asked for again by every later load. Every request this module
#  makes to the publisher now goes through publisher_text(), which:
#    1. answers from the kept copy, under any name that same text was kept under, and then asks nobody;
#    2. else asks only where text_refusal() finds nothing against it: the setting QURAN_TEXT_FETCH is the exact word
#       "true" (the Owner's, off by default as every outbound setting is; no tracked file sets it), nothing is stopped by
#       the Owner's stop, and the publisher's row of docs/SOURCES.json is current, names this host and permits a copy;
#    3. keeps and shows an answer only where answer_fault() finds nothing wrong with it: the edition, chapter and verse
#       that were asked for, whole (review of G156: an answer cut short was kept for good and shown as the chapter);
#    4. asks once per text: two loads at the same time share one request, what is answered is kept, and a text that did
#       not come is not asked for again for ASK_AGAIN_S (kept in this process: a restart forgets the pause).
#  The request carries a chapter or verse number and an edition's name; nothing about the person. When it may not ask or
#  got no answer, the reader is told that the text is not here yet: no other text is put in its place.
TEXT_SETTING = "QURAN_TEXT_FETCH"
TEXT_ROW = "alquran-cloud-terms"
ASK_AGAIN_S = 3600
#  second review of G156 - an answer is read up to this many bytes and within the request's own seconds in all (a timeout
#  between two bytes alone let an answer sent a byte at a time hold every reader of that text without end)
MOST_BYTES = 4_000_000
MOST_VERSE = 8_000                                             # characters; the longest verse is well under half of it
_NOT_TEXT = re.compile("[<>\ufffd\x00-\x08\x0b\x0c\x0e-\x1f]")     # markup, a broken character, a control: no verse holds one
TEXT_OFF = "asking its publisher for it is switched off on this machine, and no copy of it is kept here"
TEXT_TERMS = "the publisher's terms are not recorded as current and permitting a copy, so it was not asked for"
TEXT_NO_ANSWER = "its publisher was asked and did not answer with it; it is not asked for again for up to an hour"
TEXT_NOT_WHOLE = ("its publisher's answer was not the whole text that was asked for, so it was not kept or shown; it is not "
                  "asked for again for up to an hour")
TEXT_KEPT_NOT_WHOLE = ("the copy kept here is not the whole text that was asked for, so it is not shown, and its publisher "
                       "is not asked for it on this machine now")
_NO_TEXT_SINCE: dict = {}                                      # path -> (monotonic time, why): the texts that did not come
_ASKING: dict = {}                                             # (event loop, path) -> the lock its readers share


class TextNotHere(Exception):
    """A sourced text that is not kept here and was not fetched, with why, in words for the reader."""

    def __init__(self, why: str):
        super().__init__(why)
        self.why = why


def text_fetch_on() -> bool:
    """The Owner's setting, read at each request and nowhere else: on only for the exact word "true"."""
    return os.environ.get(TEXT_SETTING) == "true"


def text_refusal() -> str | None:
    """Why the publisher may not be asked now, or None. The one place every request of this module is decided."""
    if not text_fetch_on():
        return TEXT_OFF
    from agentic_core.interop import admit as _admit
    stopped = _admit.outbound_refusal()
    if stopped:
        return str(stopped)
    row = (_passages.register_rows() or {}).get(TEXT_ROW) or {}
    if (row.get("status") != "current" or urlsplit(_QURAN_API).hostname not in (row.get("hosts") or [])
            or not any("keep a copy" in str(x) for x in row.get("permits") or [])):
        return TEXT_TERMS
    return None


def answer_fault(path: str, doc) -> str | None:
    """What is wrong with the publisher's answer to `path`, or None: another edition, chapter or verse, a chapter whose
    verses are not all there in order, a verse with no text, an index that is not the 114 chapters with their counts. It
    cannot tell a changed word: no dataset of the text is held here to compare with."""
    data = doc.get("data") if isinstance(doc, dict) else None
    if isinstance(doc, dict) and doc.get("code", 200) != 200:
        return "an answer that says it is an error"
    if path == "/surah":
        rows = data if isinstance(data, list) and all(isinstance(r, dict) for r in data) else []
        if [(r.get("number"), r.get("numberOfAyahs")) for r in rows] != list(enumerate(_AYAH_COUNTS))[1:]:
            return "not the 114 chapters with their counts of verses"
        named = all(isinstance(r.get(k), str) and not _NOT_TEXT.search(r[k]) for r in rows for k in ("name", "englishName", "englishNameTranslation"))
        return None if named else "a chapter with no name"
    m = re.fullmatch(r"/(surah|ayah)/(\d+)(?::(\d+))?/([\w.-]+)", path)
    if not m or not isinstance(data, dict):
        return "not a text"
    what, surah, ayah, edition = m.group(1), int(m.group(2)), m.group(3), m.group(4)
    if not isinstance(data.get("edition"), dict) or data["edition"].get("identifier") != edition:
        return "another edition"
    if what == "surah":
        verses, said, wanted = data.get("ayahs"), data.get("number"), list(range(1, _AYAH_COUNTS[surah] + 1))
    else:
        verses, said = [data], (data["surah"].get("number") if isinstance(data.get("surah"), dict) else None)
        wanted = [int(ayah)]
    if said != surah:
        return "another chapter"
    if not isinstance(verses, list) or [v.get("numberInSurah") if isinstance(v, dict) else None for v in verses] != wanted:
        return "not the verses asked for, all and in order"
    if not all(isinstance(v.get("text"), str) and v["text"].strip() for v in verses):
        return "a verse with no text"
    #  second review of G156: an answer that contradicts itself (its own count of verses, or a verse's number in the whole
    #  text), and a "verse" that is a page's markup, broken characters or longer than any verse, were kept for good
    chapter = data if what == "surah" else data["surah"]
    before = sum(_AYAH_COUNTS[:surah])
    if (chapter.get("numberOfAyahs", _AYAH_COUNTS[surah]) != _AYAH_COUNTS[surah]
            or any(v.get("number", before + v["numberInSurah"]) != before + v["numberInSurah"] for v in verses)):
        return "numbers that are not this text's"
    if any(len(v["text"]) > MOST_VERSE or _NOT_TEXT.search(v["text"]) for v in verses):
        return "a verse that is not a text"
    return None


def _not_here(exc: TextNotHere) -> HTTPException:
    if exc.why in (_pinned.HELD, _pinned.HELD_OTHER):            # G184 - a hold's answer, its own sentence and nothing else
        return HTTPException(status_code=423, detail=exc.why, headers={"Cache-Control": "no-store"})
    return HTTPException(status_code=503, detail=(
        f"This text is not available here yet: {exc.why}. Nothing was composed in its place."))


def _names_of(path: str) -> list:
    """The names one text of the publisher is kept under (a single verse has been kept under more than one)."""
    m = re.fullmatch(r"/ayah/(\d+):(\d+)/([\w.-]+)", path)
    if not m or m.group(3) not in _ALLOWED_EDITIONS:
        return []
    s, a, ed = m.groups()
    return [f"ayah_full_{s}_{a}_{ed}", f"ayah_{s}_{a}_{ed}"] + ([f"ayah_{ed}_1_1_basmala_ref"] if (s, a) == ("1", "1") else [])


def _whole(held, path: str):
    """The kept copy, if it is the whole text the path names; copies kept before answers were read are read here too."""
    return held if isinstance(held, dict) and answer_fault(path, held.get("data")) is None else None


def _kept(name: str, path: str):
    held = _whole(_cache_read(name), path)
    if held:
        return held
    for other in _names_of(path):
        held = _whole(_cache_read(other), path) if other != name else None
        if held:
            _cache_write(name, held["data"], held.get("fetched_at"))
            return held
    #  second review of G156: 1:1 is what a chapter's opening line is told apart by, and a kept chapter 1 holds it
    m = re.fullmatch(r"/ayah/1:1/([\w.-]+)", path)
    if m and m.group(1) in _ALLOWED_EDITIONS:
        held = _whole(_cache_read(f"surah_1_{m.group(1)}"), f"/surah/1/{m.group(1)}")
        if held:
            chapter = held["data"]["data"]
            return {"fetched_at": held.get("fetched_at"), "data": {"data": {
                **chapter["ayahs"][0], "edition": chapter["edition"],
                "surah": {k: v for k, v in chapter.items() if k not in ("ayahs", "edition")}}}}
    return None


async def _read_answer(url: str, timeout: float):
    """The publisher's answer as JSON, whole within `timeout` seconds and MOST_BYTES, or an error; never a part of one."""
    async def _go() -> bytes:
        body = bytearray()
        async with httpx.AsyncClient(timeout=timeout) as client:
            async with client.stream("GET", url) as resp:
                resp.raise_for_status()
                async for part in resp.aiter_bytes():
                    body += part
                    if len(body) > MOST_BYTES:
                        raise ValueError("the answer is larger than any text")
        return bytes(body)
    return json.loads((await asyncio.wait_for(_go(), timeout)).decode("utf-8"))


async def publisher_text(name: str, path: str, timeout: float = 10.0, check=None) -> tuple:
    """(the publisher's answer, when the kept copy was fetched or None for one asked now), or TextNotHere. `check` reads
    an answer before it is kept and raises to refuse it; a refused answer is not kept. G184: while the Owner's file of the
    Uthmani text is pinned, that edition is answered from the file and from nowhere else (pinned_text.py)."""
    if path.endswith("/" + _pinned.EDITION) and _pinned.pinned():
        held = _pinned.answer(path)
        if held is None:
            raise TextNotHere(_pinned.why())
        return held, None
    #  G184 review 1 - nor the words of any other Arabic edition, for whoever the text is held from: the simple editions' kept
    #  copies answered a visitor, and a child, with the same verses at the same address with one word changed
    if path.rsplit("/", 1)[-1] in _ALLOWED_EDITIONS and _pinned.held_other():
        raise TextNotHere(_pinned.HELD_OTHER)
    held = _kept(name, path)
    if held:
        return held["data"], held.get("fetched_at")
    key = (id(asyncio.get_running_loop()), path)
    lock = _ASKING.setdefault(key, asyncio.Lock())
    try:
        async with lock:
            held = _kept(name, path)                           # another load may have fetched it while this one waited
            if held:
                return held["data"], held.get("fetched_at")
            why = text_refusal()
            if why:
                raise TextNotHere(why if not _cache_read(name) else TEXT_KEPT_NOT_WHOLE)
            since = _NO_TEXT_SINCE.get(path)
            if since is not None and time.monotonic() - since[0] < ASK_AGAIN_S:
                raise TextNotHere(since[1])
            try:
                data = await _read_answer(f"{_QURAN_API}{path}", timeout)
                if check is not None:
                    check(data)
                fault = answer_fault(path, data)
                if fault:
                    logger.warning("the Qur'an text's publisher's answer was refused: %s", fault)
                    raise TextNotHere(TEXT_NOT_WHOLE)
            except (HTTPException, TextNotHere):
                _NO_TEXT_SINCE[path] = (time.monotonic(), TEXT_NOT_WHOLE)
                raise
            except Exception as exc:
                _NO_TEXT_SINCE[path] = (time.monotonic(), TEXT_NO_ANSWER)
                logger.warning("the Qur'an text's publisher did not answer (%s)", type(exc).__name__)
                raise TextNotHere(TEXT_NO_ANSWER) from None
            _NO_TEXT_SINCE.pop(path, None)
            _cache_write(name, data)
            return data, None
    finally:
        if not lock.locked():
            _ASKING.pop(key, None)


# W439 — `edition` used to be forwarded verbatim to the external API; only known text editions of
# the authoritative source are accepted (never a translation edition here: Arabic text routes
# serve the Arabic text, and translations go through the labelled AI route)
_ALLOWED_EDITIONS = {"quran-uthmani", "quran-simple", "quran-simple-enhanced"}
#  W1725 (FU-1921, P5.17; the Owner's question 1 of W1725, its recommendation) - AN EDITION WHOSE SOURCE IS NOT
#  ESTABLISHED IS NOT SERVED. quran-tajweed was accepted by the text routes and used by no page; its colour-coding is a
#  work over the text, and no row of the register of sources names who made it or on what terms, so it is withdrawn and
#  refused with the reason rather than served under the text's credit, which it does not have.
_WITHDRAWN_EDITIONS = {
    "quran-tajweed": ("withdrawn: its tajwid colour-coding is a work of its own over the text, and no row of the register "
                      "of sources names who made it or on what terms, so it is not served under a credit it does not "
                      "have; the same transmission is served as quran-uthmani"),
}


def _edition_refusal(edition: str) -> HTTPException:
    """422 for an edition the text routes do not serve, with the reason when it was withdrawn (W1725)."""
    why = _WITHDRAWN_EDITIONS.get(edition)
    return HTTPException(status_code=422, detail=(f"edition must be one of {sorted(_ALLOWED_EDITIONS)}"
                                                  + (f"; {edition!r} is {why}" if why else "")))

#  R8 + R11 (Owner ruling 2026-10-05b) — WHAT EACH EDITION IS, AND UNDER WHAT LICENCE. These routes
#  returned only `source: "alquran.cloud"`, so a reader could not tell which edition they were reading nor
#  which riwayah transmits it - and that is the difference a declaration exists to make.
#
#  THE PLATFORM DECLARES, IT DOES NOT CHOOSE. The ruling is that which edition is authoritative is not
#  the platform's to decide, so every value here is a fact about the FETCH: the identifier requested of
#  alquran.cloud, the script it serves, and the riwayah that identifier carries. An edition whose riwayah
#  is not established here reads NOT DECLARED rather than being assigned one, because guessing a riwayah
#  would be the scholarly claim the ruling forbids.
#
#  W1726 (FU-1922, P5.17 restart round R2) - EXTENDED, NOT DUPLICATED: each served edition also records the count its
#  verses are numbered by and how its pages and juz are numbered, so one record says what a passage is verified for
#  (_correspondence). The tajwid-annotated edition is withdrawn (W1725, _WITHDRAWN_EDITIONS).
_NUMBERING = "the Hafs (Kufan) count"
_PAGE_JUZ = "as the source numbers them"
_EDITION_PROVENANCE: dict[str, dict] = {
    "quran-uthmani": {"script": "Uthmani", "riwayah": "Hafs an Asim", "numbering": _NUMBERING, "page_juz": _PAGE_JUZ},
    "quran-simple": {"script": "simplified", "riwayah": "Hafs an Asim", "numbering": _NUMBERING, "page_juz": _PAGE_JUZ},
    "quran-simple-enhanced": {"script": "simplified (enhanced)", "riwayah": "Hafs an Asim", "numbering": _NUMBERING,
                              "page_juz": _PAGE_JUZ},
}
def _from_file(edition: str) -> bool:
    """G184 - whether this edition's text comes from the Owner's pinned file (pinned_text.py) and not from the publisher."""
    return edition == _pinned.EDITION and _pinned.pinned()


_CORPUS_LICENCE = ("served by alquran.cloud, which publishes the Qur'anic text for free use; the Arabic "
                   "is FETCHED from that source and never generated by this platform (§11)")


def _corpus_provenance(edition: str) -> dict:
    """R8's three fields for one fetched item, with an undeclared riwayah SAID rather than filled in."""
    known = _EDITION_PROVENANCE.get(edition)
    if _from_file(edition):                                                      # G184
        return {**_pinned.said(), "edition": edition, "script": known["script"], "riwayah": known["riwayah"],
                "credit": _credit(edition), "register_rows": _register_rows(edition),
                "correspondence": _correspondence(edition)}
    return {
        "source": "alquran.cloud",
        "edition": edition,
        "script": (known or {}).get("script"),
        "riwayah": (known or {}).get("riwayah"),
        "licence": _CORPUS_LICENCE,
        #  W1725 (FU-1921) - whom the text credits and the register rows it comes from, each with what it permits;
        #  W1726 (FU-1922) - what the passage is verified for. Said by every answer this helper is spread into.
        "credit": _credit(edition),
        "register_rows": _register_rows(edition),
        "correspondence": _correspondence(edition),
        "provenance_basis": (
            (f"edition {edition!r} as served by alquran.cloud, transmitted in the "
             f"{(known or {}).get('riwayah')} riwayah. This platform RECORDS which edition it fetched; "
             f"it does not rule on which edition or riwayah is authoritative - that belongs to "
             f"qualified scholarship.")
            if known else
            (f"edition {edition!r} is fetched from alquran.cloud, and the riwayah it transmits is NOT "
             f"DECLARED here. It is reported as unknown rather than assigned one, because naming a "
             f"riwayah this platform has not established would be a scholarly claim it may not make.")),
    }


#  ══ W1725 (FU-1921) and W1726 (FU-1922), P5.17 restart rounds R1 and R2 - WHERE EACH PASSAGE COMES FROM ════════════
#  THE CREDIT AND THE ROWS. Every answer that carries sourced text says whom it credits and the register rows its text
#  comes from, each with what its terms permit, read from the register of sources (docs/SOURCES.json) when the answer is
#  made (passages.rows_said): no row's words are copied here. One table maps each served edition, Arabic and
#  translation, to its rows; a served edition with none is a problem test_w1725 holds (_edition_rows_problems).
_EDITION_ROWS: dict[str, tuple] = {
    "quran-uthmani": ("tanzil-text-licence", "alquran-cloud-terms"),
    "quran-simple": ("tanzil-text-licence", "alquran-cloud-terms"),
    "quran-simple-enhanced": ("tanzil-text-licence", "alquran-cloud-terms"),
    #  W1722 (FU-1889): the translation's own row, pickthall-translation, beside the row of the service its text is
    #  fetched from; its status says whether a page was read for it (rows_said says no permits for a row not current)
    "en.pickthall": ("alquran-cloud-terms", "pickthall-translation"),
}
PRACTICE_EDITION = "quran-uthmani"     # the edition every practice route and card fetches (fetch_ayah_arabic)
_LAYOUT_ROW = "alquran-cloud-terms"    # the row whose not_read says which layout its page and juz numbers follow


def _rows_of(edition: str) -> tuple:
    """The register rows an edition's text comes from now: Tanzil's alone while the pinned file is its source (G184)."""
    return (_pinned.ROW,) if _from_file(edition) else (_EDITION_ROWS.get(edition) or ())


def _edition_rows_problems(table=None, served=None, register=None) -> list:
    """Each served edition with no register row, or naming a row the register does not hold. Empty when every
    edition the routes serve (the Arabic table and the translation table) is credited from rows that exist."""
    table = _EDITION_ROWS if table is None else table
    served = (sorted(_ALLOWED_EDITIONS) + sorted(_TRANSLATION_EDITIONS)) if served is None else served
    rows = _passages.register_rows() if register is None else register
    out = []
    for ed in served:
        ids = table.get(ed) or ()
        if not ids:
            out.append(f"{ed}: served, and no register row is named for it")
        out += [f"{ed}: names the row {rid}, which the register does not hold" for rid in ids if rid not in (rows or {})]
    return out


def _register_rows(edition: str) -> list:
    """The register rows this edition's text comes from, each with its page and what its terms permit (W1725)."""
    return _passages.rows_said(_rows_of(edition))


def _credit(edition: str) -> str:
    """WHOM THIS TEXT CREDITS, built from the register rows (W1725): the Tanzil Project with its page, on the terms its
    row records, and its copyright notice in the register's words or, where the register does not hold them, where it
    is read; Quran Academy, as alquran.cloud's terms ask (the register holds no page of its own for it, and none is
    typed); a translation's translator and work; and alquran.cloud as the service."""
    ids = _rows_of(edition)
    if not ids:
        return (f"no row of the register of sources is named for edition {edition!r}, so it is credited to no one and "
                f"is not served")
    rows = _passages.register_rows() or {}
    said = []
    tanzil = rows.get("tanzil-text-licence") if "tanzil-text-licence" in ids else None
    if tanzil:
        notice = tanzil.get("notice")
        said.append(f"Arabic text: the Tanzil Project ({tanzil.get('page')}), on the terms its register row records "
                    f"({'; '.join(tanzil.get('permits') or ['not said'])}); "
                    + (f"its copyright notice: {notice}" if notice else
                       f"its copyright notice is read at that page - its exact words are not held in this platform's "
                       f"register (not read: {tanzil.get('not_read') or 'not said'})"))
    service = rows.get("alquran-cloud-terms") if "alquran-cloud-terms" in ids else None
    if service:
        tr = _TRANSLATION_EDITIONS.get(edition)
        said.append(f"translation of the meanings: {tr['translator']}, {tr['work']} ({tr['first_published']}), named "
                    f"as alquran.cloud's terms ask; the translation's own row in the register is {tr['source_row']} "
                    f"(status {tr['source_row_status']})" if tr else
                    "Quran Academy, credited as alquran.cloud's terms ask")
        said.append(f"served by alquran.cloud ({service.get('page')})")
    if tanzil and _from_file(edition):
        said.append(_pinned.note().rstrip("."))                           # G184 - said wherever the credit is
    return ("; ".join(said) + ".") if said else f"the register rows {', '.join(ids)} could not be read, so no credit is said"


def _pid(surah, ayah=None):
    """The passage id (passages.PASSAGE_ID_SCHEME) of a verse of the practice edition: from a surah and an ayah, or
    from a stored "surah:ayah" reference. Derived when read; nothing stored carries it."""
    riwayah = (_EDITION_PROVENANCE.get(PRACTICE_EDITION) or {}).get("riwayah")
    if ayah is None:
        return _passages.ref_passage_id(PRACTICE_EDITION, riwayah, surah)
    return _passages.passage_id(PRACTICE_EDITION, riwayah, surah, ayah)


#  W1726 (FU-1922, R2) - WHAT A PASSAGE IS VERIFIED FOR: beside each edition's script and riwayah, the count its verses
#  are numbered by (computed from _AYAH_COUNTS, never typed), how its pages and juz are numbered - as the source numbers
#  them, the layout those numbers follow NOT VERIFIED (the Owner's ruling of 2026-11-22 accepts alquran.cloud as the
#  layout source only once its terms and metadata, re-read, state the 604-page Madinah layout) - and the register rows
#  each comes from. One helper, called by every practice answer. The platform declares; it does not choose.
def _numbering() -> dict:
    surahs, ayaat = len(_AYAH_COUNTS) - 1, sum(_AYAH_COUNTS)
    return {"scheme": _NUMBERING, "surahs": surahs, "ayaat": ayaat,
            "said": (f"numbered by {_NUMBERING}: {surahs} surahs and {ayaat} ayaat, as this platform's table of each "
                     f"surah's ayaat counts them - the count every verse asked for is checked against")}


def _page_juz() -> dict:
    row = (_passages.register_rows() or {}).get(_LAYOUT_ROW) or {}
    #  W1730 (FU-2048; the Owner's local session's reading of 2026-11-28) - the row says what was read of the layout:
    #  the source states none, and its pages match the 604-page Madinah layout by measurement. Still NOT VERIFIED as a
    #  statement, so the portions stay labelled not mapped (the Owner's ruling of 2026-11-22)
    if row.get("layout"):
        return {"scheme": _PAGE_JUZ, "layout_verified": False, "register_row": _LAYOUT_ROW, "layout": row["layout"],
                "said": (f"page and juz are numbered {_PAGE_JUZ}; the layout those numbers follow is NOT VERIFIED: "
                         f"{row['layout']} (register row {_LAYOUT_ROW}, read on {row.get('layout_read_on')})")}
    return {"scheme": _PAGE_JUZ, "layout_verified": False, "register_row": _LAYOUT_ROW,
            "said": (f"page and juz are numbered {_PAGE_JUZ}; the layout those numbers follow is NOT VERIFIED: "
                     f"alquran.cloud's terms and its page and juz metadata have not been re-read for the layout they "
                     f"follow (register row {_LAYOUT_ROW}, not read: {row.get('not_read') or 'not said'})")}


def _correspondence(edition: str) -> dict:
    """The record of what a passage of this edition is verified for (W1726)."""
    known = _EDITION_PROVENANCE.get(edition) or {}
    riwayah = known.get("riwayah")
    return {"edition": edition, "script": known.get("script"), "riwayah": riwayah,
            "riwayah_said": (f"the {riwayah} riwayah, which the edition fetched carries" if riwayah else
                             "NOT DECLARED: which riwayah this edition transmits is not established here, and none is "
                             "filled in"),
            "numbering": (_numbering() if known.get("numbering") == _NUMBERING else
                          {"scheme": None, "said": "no numbering is recorded for this edition"}),
            "page_and_juz": _page_juz(),
            "register_rows": list(_rows_of(edition)),
            "basis": ("facts about the fetch, recorded for this edition: the script and riwayah it carries, the count "
                      "its verses are numbered by, how its pages and juz are numbered and whether that layout is "
                      "verified, and the register rows each comes from. The platform declares; it does not choose "
                      "which edition is authoritative.")}


def _known_juz_page(surah: int, ayah: int) -> dict:
    """The source's juz and page for a verse of the practice edition, from what was fetched, with their basis (W1726)."""
    for name in (f"ayah_full_{surah}_{ayah}_{PRACTICE_EDITION}", f"ayah_{surah}_{ayah}_{PRACTICE_EDITION}"):
        got = (((_cache_read(name) or {}).get("data") or {}).get("data") or {})
        if isinstance(got, dict) and (got.get("juz") or got.get("page")):
            return {"juz": got.get("juz"), "page": got.get("page"), "juz_page_basis": (
                _pinned.JUZ_PAGE_FROM if _from_file(PRACTICE_EDITION) else "") + _page_juz()["said"]}
    if _from_file(PRACTICE_EDITION):
        return {"juz": None, "page": None, "juz_page_basis": _pinned.NO_JUZ_PAGE}
    return {"juz": None, "page": None,
            "juz_page_basis": "the source's juz and page for this verse were not in what was fetched, so none is said"}


PORTION_NOT_MAPPED = "boundaries not verified: labelled not mapped"


def _portion_mapping(portion) -> dict | None:
    """W1726 - whether a portion's boundaries are known to fall on verses: an ayah range is mapped (each end is checked
    against the count when it is set); a page or juz portion stays settable, as ruled, and is labelled not mapped."""
    if not isinstance(portion, dict):
        return None
    unit = portion.get("unit")
    if unit == "ayah_range":
        return {"mapped": True, "said": (f"mapped: an ayah range names its verses by {_NUMBERING}, and each end was "
                                         f"checked against that count when it was set"),
                "passage_ids": [_pid(portion.get("start")), _pid(portion.get("end"))]}
    return {"mapped": False, "label": PORTION_NOT_MAPPED,
            "said": (f"{PORTION_NOT_MAPPED}: a {unit} portion is kept in the source's own {unit} numbers, and the "
                     f"layout those numbers follow is not verified, so which verses its boundaries fall on is not known "
                     f"here"),
            "would_change_it": ("a layout source accepted as a row of the register of sources: alquran.cloud's terms "
                                "and its page and juz metadata re-read and found to state the 604-page Madinah layout "
                                "(the Owner's ruling of 2026-11-22)")}


#  W1727 (FU-1923, P5.17 restart round R3) - THE TEACHER LABEL IS HIDDEN, AS RULED (2026-11-22: hidden until P5.17
#  clause 4 exists; the Owner's question 1 of W1727, its recommendation: the route refuses it too, so no direct call can
#  set it). A portion saved earlier with it is said as stated and not verified.
TEACHER_LABEL_HIDDEN = ("a portion is not set as a teacher's: the 'my teacher set this' label is hidden until a teacher "
                        "can be named and verified (the Owner's ruling of 2026-11-22; P5.17 clause 4), so nothing a "
                        "caller states can claim one. Set the portion as your own; nothing was saved.")


def _set_by_said(portion) -> str | None:
    if not isinstance(portion, dict):
        return None
    if portion.get("set_by") == "teacher":
        return ("stated as a teacher's, not verified: it was saved before the label was hidden, and no teacher can be "
                "named or verified until P5.17 clause 4")
    return "set by the learner, as the caller stated; not verified"


def _export_provenance(hifz) -> dict:
    """W1725 - the export's provenance block: the editions and sources the record's references point to, their
    register rows, and the passage id scheme. The record keeps references and no text; nothing in it is rewritten."""
    h = hifz if isinstance(hifz, dict) else {}
    refs = set(h.get("cards") or {}) | {s.get("ayah_ref") for s in (h.get("sessions") or [])
                                         if isinstance(s, dict) and s.get("ayah_ref")}
    refs = sorted(r for r in refs if _pid(r))
    return {"editions": [PRACTICE_EDITION] if refs else [], "credit": _credit(PRACTICE_EDITION),
            "register_rows": _register_rows(PRACTICE_EDITION), "correspondence": _correspondence(PRACTICE_EDITION),
            "passage_id_scheme": _passages.PASSAGE_ID_SCHEME, "passage_ids": {r: _pid(r) for r in refs},
            "basis": ("the record keeps verse references (surah:ayah) and no verse text; each refers to the edition "
                      "every practice route fetches, whose credit and register rows these are. The ids are derived "
                      "now; the record itself is unchanged")}
_HIFZ_STORE = data_path("hifz_progress")
_HIFZ_STORE.mkdir(parents=True, exist_ok=True)

_SURAH_NAMES_CACHE: dict[int, str] = {}  # loaded lazily


def _auth_on() -> bool:
    try:
        from agentic_core.auth.core import auth_enabled
        return bool(auth_enabled())
    except Exception:
        return False


def _learner_key(uid: str, user) -> str:
    """W848 (FU-1064) - WHOSE RECORD a learner route reads or writes, resolved once per call. With sign-in on, the id
    is the signed-in caller's own: an id that is not their username is answered as not found (another learner's
    record is never offered), and the record is kept under the username - or, when the username holds characters a
    store path may not, under a store-safe key derived from it. With sign-in off, the id the caller sent, refused
    when it is not an id."""
    if _auth_on() and isinstance(user, dict) and user.get("username"):
        from agentic_core.auth import owner_ids as _oi
        #  W3102 (FU-2314) - the id named is the caller's own when the account holding that name now is theirs (by its
        #  account id); then the record's key by own_learner_key, never the bare name
        if not _oi.is_mine(user, {"owner_id": str(uid or "")}):
            raise HTTPException(status_code=404, detail="no learner record with this id for the signed-in caller")
        return own_learner_key(user)
    return _safe_uid(uid)


#  W3102 (FU-2314) - PRACTICE RECORDS ARE KEPT UNDER THE LEARNER'S NAME (learner_key_for), so an account given a name
#  removed before the names' history was kept (W1711), or a name reused later, read and wrote the earlier person's
#  memorisation and award records. As the wallet's key does (commercial/token_ledger.key_for, review 2 of W2707): the
#  signed-in account's own key is the name's key while nothing is kept under it, or what is kept was made by their
#  account (owner_ids.name_keyed_suffix: the migration's rule over the name and the record's created_at, else its file's
#  last write); else a key of its own (learner_key_for over the name with a digest of the account's id beside it, so
#  it is store-safe). The earlier person's records are kept, answered to no one, never written over or deleted. While
#  the users store or the names' history cannot be read whole: 503, nothing read or written.
def _kept_practice(key: str):
    """(the record kept under KEY that says whose it is, when it was made): the memorisation record, else the award
    record, else the opt-in record (its first entry's time); (None, None) when none is kept."""
    try:
        opt_in = _consent._store(key)
    except ValueError:
        opt_in = None
    for p in (_hifz_path(key), _gami_path(key), opt_in):
        if p is None or not p.exists():
            continue
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            rec = None
        made = rec.get("created_at") if isinstance(rec, dict) else None
        if p == opt_in and isinstance(rec, dict) and isinstance(rec.get("entries"), list) and rec["entries"]:
            first = rec["entries"][0]
            made = first.get("at") if isinstance(first, dict) else None
            rec = True
        if not made:
            try:
                made = p.stat().st_mtime
            except OSError:
                made = None
        return (rec if isinstance(rec, dict) and rec else True), made
    return None, None


def own_learner_key(user) -> str:
    """The key the signed-in account's own practice records are kept under (see the words above)."""
    from agentic_core.auth import owner_ids as _oi
    own = str(user["username"])
    base = learner_key_for(own)          # review 2 of W1974 - one rule, the erasure's too (learner_key_for)
    acct = _oi.account_id_of(user)
    if not acct or not _oi._signed_in():     # sign-in off (the one person's install): the name's key, as before
        return base
    theirs = learner_key_for(own + _oi.acct_key(acct))
    if _hifz_path(theirs).exists() or _gami_path(theirs).exists() or _consent._store(theirs).exists():
        return theirs
    kept, made = _kept_practice(base)
    try:
        return base if not _oi.name_keyed_suffix(own, acct, kept, made) else theirs
    except _oi.Unread:
        raise HTTPException(status_code=503, detail=(
            "The users store or the names' history could not be read whole, so whose this learner record is was not "
            "decided. Nothing was read or written.")) from None


#  W1772 (merged round M14, FU-1927; restart round R7) - THE NAMED DEMO LEARNER. One reserved, made-up id, never a
#  person's: its records carry demo: true, every answer about it says so, and every count (the status's learner
#  records, the ranking's code kept behind its switch, the analytics answer) leaves it out and says so.
DEMO_LEARNER_ID = "qep-demo-learner"
DEMO_BASIS = ("the platform's reserved demo learner: a made-up id for showing the platform, never a person; its records "
              "are marked demo and left out of every count")


def _is_demo(uid) -> bool:
    return str(uid or "") == DEMO_LEARNER_ID


def _identity(uid: str, user=None) -> dict:
    """WHOSE RECORD THIS IS, said on EVERY answer that carries a learner's id (OWNER RULING 2026-10-12: the
    record is kept, and said to be unverified; it is offered to no one else until sign-in exists, and is then
    the learner's to export and delete). One function, so no answer can say it differently or not at all."""
    if _is_demo(uid):                                          # W1772 - the demo learner says so, on every answer
        return {**_identity_said(uid, user), "demo": True, "demo_basis": DEMO_BASIS, "counted_in_totals": False}
    return _identity_said(uid, user)


def _identity_said(uid: str, user=None) -> dict:
    if _auth_on() and isinstance(user, dict) and user.get("username"):
        #  W848 (FU-1064) - with sign-in on, the record is the caller's own and said so
        return {"identity_verified": True,
                "identity_basis": ("this record is the signed-in caller's own: it is kept under their username, "
                                   "and an id that is not theirs is answered as not found")}
    return {
        "identity_verified": False,
        "identity_basis": (f"this record is keyed by the id the caller sent ({uid!r}). It is not tied to a "
                           f"verified person: no identity is checked on these routes"
                           + ("" if _auth_on() else ", and authentication is off on this deployment")
                           + ". Anyone who sends the same id reads and writes the same record."),
    }


#  W1729 (merged round M14, FU-1930; the Owner's ruling of 2026-11-22: consent and privacy first) - NOTHING ABOUT A
#  SIGNED-IN LEARNER IS KEPT BEFORE THEIR OPT-IN. Every route that keeps something about a signed-in person asks this
#  before it writes: until that person's opt-in to the wording stands (religious_domain/consent.py), it refuses (409,
#  the one sentence: what would be kept, why it waits, how to opt in) and writes nothing. With sign-in off a record is
#  tied to no person and this asks nothing, so sign-in off is unchanged. Practice that keeps nothing asks nothing.
def _kept_only_after_opt_in(key: str, user, what: str) -> None:
    if not (_auth_on() and isinstance(user, dict) and user.get("username")):
        return
    ok, why = _consent.stands(key, user)
    if not ok:
        raise HTTPException(status_code=409, detail=_consent.refusal(what, why))


def _hifz_path(uid: str) -> Path:
    return _HIFZ_STORE / f"{_safe_uid(uid)}.json"


def _fresh_hifz(uid: str) -> dict:
    return {
        **({"demo": True} if _is_demo(uid) else {}),               # W1772 - the demo learner's record is marked
        "uid": uid,
        "sessions": [],
        "cards": {},  # {ayah_ref: {repetitions, interval, efactor, next_review_date}}
        "total_ayaat_memorised": 0,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def _load_hifz(uid: str) -> dict:
    p = _hifz_path(uid)
    if not p.exists():
        return _fresh_hifz(uid)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        # refuter catch, round 2: a PARSEABLE but wrong-shape record ({}, [], null) sailed past the
        # JSONDecodeError net and 500'd every hifz route forever — the same symptom, different shape
        if isinstance(data, dict) and isinstance(data.get("cards", {}), dict) \
                and isinstance(data.get("sessions", []), list):
            data.setdefault("cards", {})
            data.setdefault("sessions", [])
            data.setdefault("total_ayaat_memorised", 0)
            return data
    except (json.JSONDecodeError, OSError):
        pass
    # W439 audit catch: NEVER delete or silently zero a learner's memorisation record — quarantine
    # it aside for recovery. Refuter catch, round 2: the rename used a same-second suffix that
    # could collide (FileExistsError is an OSError) and the note then CLAIMED preservation after a
    # swallowed failure — the note now tells the truth either way.
    import uuid as _uuid
    preserved = False
    try:
        p.rename(p.with_name(f"{p.stem}.corrupt-{_set_aside_at()}-{_uuid.uuid4().hex[:8]}.json"))
        preserved = True
    except OSError:
        pass
    fresh = _fresh_hifz(uid)
    fresh["store_note"] = (("previous record was unreadable and has been preserved aside as "
                            "*.corrupt-* for recovery — this is a fresh record, not your history")
                           if preserved else
                           ("previous record was unreadable and COULD NOT be preserved aside "
                            "(rename failed) — a fresh record was started; the original may be "
                            "overwritten on the next save"))
    return fresh


def _set_aside_at() -> str:
    """G81 (FU-2926) - when a copy was set aside, as its file's name carries it (digits, T and Z only)."""
    return time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())


def _save_hifz(uid: str, data: dict) -> None:
    atomic_write_json(_hifz_path(uid), data)   # W439: store convention — no torn reads


# ── Gamification store (W439) ─────────────────────────────────────────────────
# The old surface was FABRICATED SUCCESS end to end: GamifiedLearning lacks the methods api.py
# probed for (get_learner_state / award_achievement do not exist), so every award fell to a
# fallback dict claiming "Achievement recorded" while persisting NOTHING, and every state read
# returned zeros forever. On a learning platform that is a lie to a learner about their own
# effort. Awards now persist; every derived figure carries its basis.
_GAMI_STORE = data_path("qep_gamification")
_GAMI_STORE.mkdir(parents=True, exist_ok=True)

_XP_PER_LEVEL = 100


def _gami_path(uid: str) -> Path:
    return _GAMI_STORE / f"{_safe_uid(uid)}.json"


def _load_gami(uid: str) -> dict:
    p = _gami_path(uid)
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            # quarantine, never silently overwrite a learner's earned record (W439 audit catch;
            # round 2: unique target name — a same-second rename collision is an OSError too)
            import uuid as _uuid
            try:
                p.rename(p.with_name(f"{p.stem}.corrupt-{_set_aside_at()}-{_uuid.uuid4().hex[:8]}.json"))
            except OSError:
                pass
    return {**({"demo": True} if _is_demo(uid) else {}),        # W1772 - the demo learner's record is marked
            "uid": uid, "xp": 0, "achievements": [], "award_days": [], "history": [],
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}


def _streak_days(award_days: list) -> int:
    # Consecutive UTC days with at least one award, ending today or yesterday (a streak survives
    # until a full day is missed).
    import datetime as _dt
    days = set(award_days)
    day = _dt.datetime.now(_dt.timezone.utc).date()
    if day.isoformat() not in days:
        day = day - _dt.timedelta(days=1)
    streak = 0
    while day.isoformat() in days:
        streak += 1
        day = day - _dt.timedelta(days=1)
    return streak


#  OWNER RULINGS 2026-10-12 - a learner is shown THEIR OWN progress, never a rank among others, and a count of
#  days is a fact, never something to protect.
LEADERBOARD_RETIRED = True          # the ranking's code is kept below this switch
EXPLICIT_AWARDS_REFUSED = True      # until sign-in exists, points follow a recorded review only


def _month_counts(g: dict, today=None) -> dict:
    """This month and last, from the learner's OWN recorded history: awards recorded and distinct days."""
    import datetime as _dt
    today = today or _dt.datetime.now(_dt.timezone.utc).date()      # `today` is an argument so a guard can fix the day
    this = today.strftime("%Y-%m")
    last = (today.replace(day=1) - _dt.timedelta(days=1)).strftime("%Y-%m")
    days = [str(d) for d in (g.get("award_days") or [])]
    hist = [h for h in (g.get("history") or []) if isinstance(h, dict)]

    def _of(month: str) -> dict:
        return {"days_reviewed": len({d for d in days if d.startswith(month)}),
                "awards_recorded": sum(1 for h in hist if str(h.get("at") or "").startswith(month))}
    return {"this_month": {"month": this, **_of(this)}, "last_month": {"month": last, **_of(last)},
            "basis": ("counted from this learner's own recorded history, in UTC months. It compares a learner "
                      "with their own past and with no one else. The history keeps its latest 500 entries, so "
                      "a month with more than that reads low; the days are counted from the list of days, "
                      "which is not cut")}


def _gami_state(g: dict) -> dict:
    xp = int(g.get("xp", 0))
    _months = _month_counts(g)
    return {
        "days_reviewed_this_month": _months["this_month"]["days_reviewed"],
        "days_reviewed_basis": "distinct UTC days this month with at least one recorded award; a missed day changes nothing else",
        "own_progress": _months,
        "uid": g["uid"],
        "xp": xp,
        "level": 1 + xp // _XP_PER_LEVEL,
        "level_basis": f"1 + xp // {_XP_PER_LEVEL}",
        "achievements": g.get("achievements", []),
        "awards_recorded": len(g.get("history", [])),
        "scope": "recorded awards only — nothing here is estimated",
    }


def _award(uid: str, achievement: str, xp: int, source: str) -> dict:
    with store_lock(_gami_path(uid)):
        g = _load_gami(uid)
        g["xp"] = int(g.get("xp", 0)) + xp
        if achievement not in g.get("achievements", []):
            g.setdefault("achievements", []).append(achievement)
        today = time.strftime("%Y-%m-%d", time.gmtime())   # UTC — the streak_basis says UTC
        if today not in g.setdefault("award_days", []):
            g["award_days"].append(today)
        g.setdefault("history", []).append(
            {"achievement": achievement, "xp": xp, "source": source,
             "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
        g["history"] = g["history"][-500:]
        atomic_write_json(_gami_path(uid), g)
    return _gami_state(g)


# ── Sourced-text normalisation (W483, ledger v5 R1.2) ────────────────────────
# The quran-uthmani edition PREPENDS the Basmala to ayah 1 of every surah except 1 and 9, and puts a
# U+FEFF at the head of 1:1. Passed through unchanged, 112 surahs showed a first ayah that is not the
# text of that ayah under Hafs numbering — under a label reading "authentic … not AI-generated". The
# label was true; the boundary was not.
#
# The prefix is never written here. Scripture is never typed into this repository (§11.2): the
# reference text for the prefix IS ayah 1:1, fetched from the same authoritative source and compared
# skeleton-to-skeleton (diacritics, tatweel and whitespace removed — a mechanical Unicode operation,
# not a reading). When 1:1 cannot be sourced, NOTHING is stripped and the response says so: a
# boundary this code cannot verify is never asserted.
_BOM = "﻿"
_TASHKEEL = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭ࣓-ࣿـ]")


def _skeleton(text: str) -> str:
    """The consonantal skeleton: no BOM, no diacritics/tatweel, no whitespace. Comparison only."""
    return re.sub(r"\s+", "", _TASHKEEL.sub("", (text or "").replace(_BOM, "")))


async def _basmala_prefix(edition: str = "quran-uthmani") -> str | None:
    """The Basmala as the SOURCE gives it — ayah 1:1 in this edition. Cache-first; never generated,
    never typed. Returns None when the source is unreachable and nothing is cached."""
    try:
        data, _at = await publisher_text(f"ayah_{edition}_1_1_basmala_ref", f"/ayah/1:1/{edition}")       # G156
    except TextNotHere:
        return None
    return (data.get("data") or {}).get("text")


def basmala_is_prepended(surah: int, ayah: int) -> bool:
    """Where the edition prepends the Basmala: ayah 1 of every surah but al-Fatiha (it IS 1:1 there)
    and at-Tawba (which has none)."""
    return ayah == 1 and surah not in (1, 9)


async def normalise_ayah_text(text: str, surah: int, ayah: int,
                              edition: str = "quran-uthmani") -> tuple[str, dict]:
    """Return (text of THIS ayah, a note saying what was done and on what evidence).

    The note is part of the answer, not decoration: `basmala_separated` is True only when the prefix
    was sourced AND matched, False when it was sourced and did not match, and None when the prefix
    could not be sourced at all — in which case the text is returned untouched apart from the BOM and
    the note says the boundary was not checked.
    """
    out = (text or "").replace(_BOM, "").strip()
    if not basmala_is_prepended(surah, ayah):
        return out, {"basmala_separated": False,
                     "basmala_basis": ("this ayah carries no prepended Basmala in this edition "
                                       + ("(surah 1: the Basmala is ayah 1 itself)" if surah == 1 else
                                          "(surah 9 has no Basmala)" if surah == 9 else
                                          "(the edition prepends it to ayah 1 only)"))}
    prefix = await _basmala_prefix(edition)
    if not prefix:
        return out, {"basmala_separated": None, "basmala": None,
                     "basmala_basis": ("not checked — the reference text for the prefix (ayah 1:1) could "
                                       "not be sourced, so no boundary is asserted and nothing was removed")}
    skel_p = _skeleton(prefix)
    if skel_p and _skeleton(out).startswith(skel_p):
        # Cut at the character that completes the prefix's skeleton — the cut is located by counting
        # skeleton characters, never by matching a literal.
        # W483 (refutation) — the cut must land on a CHARACTER boundary, not a skeleton boundary. It
        # used to stop at `i + 1`, immediately after the base letter that completed the prefix, which
        # left that letter's own vowel marks at the head of the ayah: the Basmala lost its final
        # vowel and the ayah began with an orphaned diacritic. Both halves would then be wrong, in
        # sacred text. The cut is advanced past every combining mark and any tatweel that belongs to
        # the completing letter, so the prefix keeps its marks and the ayah starts at a real letter.
        seen, cut = 0, len(out)
        for i, ch in enumerate(out):
            if _skeleton(ch):
                seen += 1
                if seen == len(skel_p):
                    cut = i + 1
                    while cut < len(out) and not _skeleton(out[cut]) and not out[cut].isspace():
                        cut += 1          # carry the completing letter's diacritics with the prefix
                    break
        if cut < len(out) and not out[cut].isspace():
            #  G184 - the prefix ends inside a word of this line, so it is not the Basmala's end: nothing is cut in a word
            return out, {"basmala_separated": False, "basmala": None,
                         "basmala_basis": ("the sourced text of ayah 1:1 ends inside a word of this ayah's text - nothing "
                                           "was removed")}
        head, body = out[:cut].strip(), out[cut:].strip()
        if body:
            return body, {"basmala_separated": True, "basmala": head,
                          "basmala_basis": ("the edition prepends the Basmala to ayah 1; it is shown "
                                            "separately and is not part of ayah 1 under Hafs numbering. "
                                            "Matched against the sourced text of ayah 1:1.")}
        return out, {"basmala_separated": False, "basmala": None,
                     "basmala_basis": ("the prefix matched the whole of this ayah's text, which cannot be "
                                       "right — nothing was removed")}
    return out, {"basmala_separated": False, "basmala": None,
                 "basmala_basis": ("the sourced text of ayah 1:1 is not a prefix of this ayah in this "
                                   "edition — nothing was removed")}


async def fetch_ayah_arabic(surah: int, ayah: int) -> str | None:
    """Sourced Arabic text of one ayah (cache-first) — for callers that must inject AUTHENTIC text
    into prompts instead of letting a model generate Quranic Arabic (the constitutional rule).
    Returns None when the source is unreachable and no cache exists; NEVER generates."""
    if not (1 <= surah <= 114 and 1 <= ayah <= _AYAH_COUNTS[surah]):
        return None
    try:
        data, _at = await publisher_text(f"ayah_{surah}_{ayah}_quran-uthmani",
                                         f"/ayah/{surah}:{ayah}/quran-uthmani")                            # G156
    except TextNotHere:
        return None
    raw = (data.get("data") or {}).get("text")
    if not raw:
        return raw
    # W483 (R1.2) — the text injected into a prompt must be the text of THIS ayah: the edition's
    # prepended Basmala is separated off (and the BOM removed) before the text travels anywhere.
    text, note = await normalise_ayah_text(raw, surah, ayah)
    #  second review of G156 - with nothing asked (the setting off) 1:1 may not be here, and the opening line was then given
    #  to the practice, the sheet and the study notes as part of the verse, with no word of it: such a verse is not given
    return None if note.get("basmala_separated") is None else text


def _kept_name(surah: int) -> dict:
    """G184 - a chapter's names from a whole copy already kept (the list of chapters, else the chapter itself), in the
    publisher's own fields, with where they are from; empty, and said, when none is kept. Nothing is asked for."""
    index = _whole(_cache_read("suwar_index"), "/surah")
    got = (next(r for r in index["data"]["data"] if r["number"] == surah) if index else
           ((_whole(_cache_read(f"surah_{surah}_{_pinned.EDITION}"), f"/surah/{surah}/{_pinned.EDITION}") or {}).get("data")
            or {}).get("data") or {})
    name, english = str(got.get("name") or ""), str(got.get("englishNameTranslation") or "")
    return {"name": name, "englishNameTranslation": english,
            "names_basis": _pinned.NAME_FROM if name or english else _pinned.NO_NAME}


# ── Quran Text (alquran.cloud) ────────────────────────────────────────────────

@router.get("/suwar")
async def list_suwar(response: _Kept184 = None):
    """List all 114 surahs with name and ayah count. Source: alquran.cloud"""
    _pinned.keep_nothing(response)                                             # G184 review 1
    try:
        data, fetched_at = await publisher_text("suwar_index", "/surah")                                   # G156
    except TextNotHere as e:
        if _pinned.held() or _pinned.verses() is not None:
            #  G184 - the text is here and its chapters' names are not: the chapters by number, with their counts of verses.
            #  review 2 - and to a reader it is not shown to: a number is no word of it, and without the list a learner could
            #  neither mark a verse nor go on with their own plan, and read "failed" where nothing had
            return {"suwar": [{"number": s, "name_arabic": None, "name_transliteration": None, "name_english": None,
                               "ayah_count": _AYAH_COUNTS[s], "revelation_type": ""} for s in range(1, 115)],
                    "total": 114, "source": None, "names_basis": f"{_pinned.NO_NAME} ({e.why})",
                    **({"arabic_held": _pinned.HELD} if _pinned.held() else {"arabic_from": _pinned.SOURCE})}
        raise _not_here(e) from None

    suwar = [
        {
            "number": s["number"],
            "name_arabic": s["name"],
            "name_transliteration": s["englishName"],
            "name_english": s["englishNameTranslation"],
            "ayah_count": s["numberOfAyahs"],
            "revelation_type": s.get("revelationType", ""),
        }
        for s in data.get("data", [])
    ]
    return {"suwar": suwar, "total": len(suwar),
            **({"names_basis": _pinned.NAMES_FROM, **({"arabic_held": _pinned.HELD} if _pinned.held() else        # G184
                                                      {"arabic_from": _pinned.SOURCE})} if _pinned.pinned() else {}),
            "source": ("alquran.cloud" if fetched_at is None else
                       f"alquran.cloud (cached {fetched_at})")}


@router.get("/surah/{number}")
async def get_surah(number: int, edition: str = "quran-uthmani", response: _Kept184 = None):
    """Get complete surah text. number: 1-114. Source: alquran.cloud — NOT AI-generated."""
    _pinned.keep_nothing(response, edition)                                    # G184 review 1
    if not 1 <= number <= 114:
        raise HTTPException(status_code=400, detail="Surah number must be 1-114.")
    if edition not in _ALLOWED_EDITIONS:
        raise _edition_refusal(edition)                                        # W1725
    try:
        data, fetched_at = await publisher_text(f"surah_{number}_{edition}", f"/surah/{number}/{edition}", 15.0)   # G156
    except TextNotHere as e:
        raise _not_here(e) from None

    surah_data = data.get("data", {})
    if _from_file(edition):
        surah_data = {**surah_data, **_kept_name(number)}                      # G184 - never asked for here
    # W483 (R1.2) — ayah 1 carries the edition's prepended Basmala; it is separated off so the ayah
    # shown is the ayah, with the Basmala returned beside it and labelled.
    ayaat = []
    basmala = None
    basmala_basis = None
    for a in surah_data.get("ayahs", []):
        _t, _n = await normalise_ayah_text(a["text"], number, a["numberInSurah"], edition)
        if a["numberInSurah"] == 1:
            basmala, basmala_basis = _n.get("basmala"), _n.get("basmala_basis")
        ayaat.append({"number_in_surah": a["numberInSurah"], "text_arabic": _t,
                      "passage_id": _passages.passage_id(edition, (_EDITION_PROVENANCE.get(edition) or {}).get(
                          "riwayah"), number, a["numberInSurah"])})          # W1725
    return {
        "basmala": basmala,
        "basmala_note": ("shown separately — the edition prepends it to ayah 1; it is not part of "
                         "ayah 1 under Hafs numbering" if basmala else basmala_basis),
        "surah_number": number,
        "name_arabic": surah_data.get("name", ""),
        "name_english": surah_data.get("englishNameTranslation", ""),
        "ayah_count": len(ayaat),
        "ayaat": ayaat,
        #  R8 — the licence, edition and riwayah travel with the text here too. This carried `edition`
        #  and a cache-aware `source` but no riwayah and no licence, so a reader could not tell which
        #  transmission they had. The provenance is spread FIRST so this route's own cache-aware
        #  `source` still wins - losing the cache stamp to gain a licence would be a poor trade.
        **_corpus_provenance(edition),
        **({"names_basis": surah_data["names_basis"],                                                          # G184
            "note": "Arabic text as the Tanzil Project's file gives it — not AI-generated."} if _from_file(edition) else
           {"source": ("alquran.cloud" if fetched_at is None else f"alquran.cloud (cached {fetched_at})"),
            "note": "Authentic Arabic text sourced from alquran.cloud — not AI-generated."}),
    }


@router.get("/ayah/{surah_number}/{ayah_number}")
async def get_ayah(surah_number: int, ayah_number: int, edition: str = "quran-uthmani", response: _Kept184 = None):
    """Get a single ayah. Source: alquran.cloud."""
    _pinned.keep_nothing(response, edition)                                    # G184 review 1
    if not 1 <= surah_number <= 114:
        raise HTTPException(status_code=400, detail="Surah number must be 1-114.")
    # refuter catch: an out-of-bounds ayah used to hit the upstream 404 and come back rebranded
    # "503 Quran API unavailable" — a false cause statement about scripture bounds
    if not 1 <= ayah_number <= _AYAH_COUNTS[surah_number]:
        raise HTTPException(status_code=422,
                            detail=f"surah {surah_number} has {_AYAH_COUNTS[surah_number]} ayaat — "
                                   f"ayah {ayah_number} does not exist")
    if edition not in _ALLOWED_EDITIONS:
        raise _edition_refusal(edition)                                        # W1725
    ref = f"{surah_number}:{ayah_number}"
    try:
        data, _at = await publisher_text(f"ayah_full_{surah_number}_{ayah_number}_{edition}", f"/ayah/{ref}/{edition}")
    except TextNotHere as e:                                                   # G156
        raise _not_here(e) from None

    ayah = data.get("data", {})
    own = {}
    if _from_file(edition):                                                    # G184 - what the file does not hold
        named = _kept_name(surah_number)
        own = {"surah_name": named["name"], "names_basis": named["names_basis"], **_known_juz_page(surah_number, ayah_number)}
    # W483 (R1.2) — see normalise_ayah_text: the prepended Basmala is not part of this ayah.
    _text, _note = await normalise_ayah_text(ayah.get("text", ""), surah_number, ayah_number, edition)
    return {
        "ref": ref,
        "text_arabic": _text,
        **({"basmala": _note["basmala"]} if _note.get("basmala") else {}),
        "basmala_separated": _note.get("basmala_separated"),
        "basmala_basis": _note.get("basmala_basis"),
        "surah_name": ayah.get("surah", {}).get("name", ""),
        "juz": ayah.get("juz", 0),
        "page": ayah.get("page", 0),
        #  W1726 (FU-1922) - the juz and page are the source's numbers; the layout they follow is not verified
        "juz_page_basis": _page_juz()["said"],
        **own,
        "passage_id": _passages.passage_id(edition, (_EDITION_PROVENANCE.get(edition) or {}).get("riwayah"),
                                           surah_number, ayah_number),                # W1725
        #  R8 — the licence, the canonical edition and the riwayah travel WITH the text. This returned
        #  `source: "alquran.cloud"` alone, so a reader could not tell which edition they had.
        **_corpus_provenance(edition),
    }


# ── A sourced translation of the meanings (Owner ruling 2026-10-09, late) ─────────────────────
#  W640 — THE OWNER RULED THAT ONE TRANSLATION EDITION MAY BE SERVED AND DELEGATED THE CHOICE: "free, most
#  authentic, trusted, reliable". The choice is recorded HERE with the basis it was made on, so it can be
#  read, challenged and replaced; it is the Owner's to change, never a round's to widen.
#
#  A SEPARATE ALLOWLIST, NOT A WIDER ONE. `_ALLOWED_EDITIONS` holds editions of the Arabic text, and every
#  route that takes it returns `text_arabic`. A translation is a different kind of thing - a person's
#  rendering of the meanings - so it has its own table, its own route and its own field name, and can never
#  arrive in a field a reader takes for the Qur'an.
#
#  FETCHED, NEVER COMPOSED. No model is on this path. With the source unreachable and nothing cached the
#  route says so; it does not approximate.
#
#  W1722 (FU-1889, P5.20 clause 2) - THE WORK IS A ROW OF THE REGISTER OF SOURCES. Its licence basis and the year of
#  first publication it rests on are the row's (docs/SOURCES.json, row `pickthall-translation`), read from it here, with
#  no second copy in code; both answers name the row and its status, which says whether a page was read for it.
_TRANSLATION_ROW = "pickthall-translation"


def _translation_row(row_id: str) -> dict:
    rows = json.loads((Path(__file__).resolve().parents[2] / "docs" / "SOURCES.json").read_text(encoding="utf-8"))["rows"]
    row = next(r for r in rows if r.get("id") == row_id)
    return {"first_published": row["first_published"], "licence_basis": row["licence_basis"],
            "source_row": row["id"], "source_row_status": row["status"]}


_TRANSLATION_EDITIONS: dict[str, dict] = {
    "en.pickthall": {
        "language": "English",
        "translator": "Mohammed Marmaduke Pickthall",
        "work": "The Meaning of the Glorious Koran",
        **_translation_row(_TRANSLATION_ROW),
        "register_note": ("written in 1930 in a deliberately archaic English (thee, thou, hath); a reader "
                          "may find a modern translation easier, and none is served here because the ones "
                          "considered are in copyright"),
    },
}
_TRANSLATION_LABEL = ("a translation of the meanings by a named translator - not the Qur'an, which is the "
                      "Arabic. Translations differ, and none is authoritative; for a ruling or a close "
                      "reading consult qualified scholarship and the Arabic.")


#  W704 (the Owner's word of 2026-10-13) - A REFERENCE RECITATION FROM THE QURAN FOUNDATION, READ AND NOT KEPT.
#  The audio address and the word timings of a licensed reciter, fetched for the request that asks. Nothing here
#  listens to a person, and nothing is scored, graded or corrected (A.9.1): this is the reciter a person may
#  play beside their own practice. A source that is not configured, or that refuses, is SAID - no other source
#  is put in its place.
#  W1746 (merged round M14, P4.2; the Owner's question 2 of W1746, its recommendation: say it, do not proxy) - THE
#  PLAYER SAYS SO FIRST. The audio is played from the address the publisher returned, so when a person presses play
#  their browser fetches it from the publisher's audio service, which sees the device's network address. The answer
#  carries the sentence and the studio shows it beside the player, before play. The audio is never fetched, proxied or
#  cached by this server (docs/PRIVACY_FACTS.json, recitation_audio).
AUDIO_PLAY_SENTENCE = ("Pressing play loads the recitation from the Quran Foundation's audio service, which sees the "
                       "network address of the device that plays it. Nothing is loaded before you press play, and the "
                       "platform sends the Quran Foundation nothing else about you.")


@router.get("/recitation/source", dependencies=_ASKS)
async def recitation_source(user: dict | None = Depends(get_current_user)):
    """What this deployment may fetch a reference recitation from, and on what conditions. No credential is shown.
    W1729 - the environment is said for the caller, and why (production waits for the Owner's sign-off)."""
    from agentic_core.religious_domain import quran_foundation as _qf
    _who = _qf.CALLER.set(user if isinstance(user, dict) else None)
    try:
        return _qf.status()
    finally:
        _qf.CALLER.reset(_who)


def _recitation_refusal(exc: Exception) -> HTTPException:
    from agentic_core.religious_domain import quran_foundation as _qf
    if isinstance(exc, _qf.NotConfigured):
        return HTTPException(status_code=503, detail=(
            "No reference recitation is served: the Quran Foundation credentials are not set on this server. "
            "Nothing was fetched and no other source was used in its place."))
    status = getattr(exc, "status", None)
    return HTTPException(status_code=502, detail=(
        f"No reference recitation is served: {exc}"
        + (f" (it answered {status})" if status else "")
        + ". Nothing was stored and no other source was used in its place."))


@router.get("/recitation/reciters", dependencies=_ASKS)
async def recitation_reciters(user: dict | None = Depends(get_current_user)):
    """The reciters the publisher offers whole-chapter audio for, fetched now."""
    from agentic_core.religious_domain import quran_foundation as _qf
    _who = _qf.CALLER.set(user if isinstance(user, dict) else None)     # W1729 - the environment is the caller's
    try:
        out = await _qf.chapter_reciters()
    except (_qf.NotConfigured, _qf.PublisherRefused) as exc:
        raise _recitation_refusal(exc) from None
    finally:
        _qf.CALLER.reset(_who)
    return {**out, "credit": _qf.CREDIT, "stored": False,
            "register_rows": _passages.rows_said((_qf.SOURCE_ROW,))}             # W1725


#  W1774 (merged round M24; P5.17, FU-1925, the restart's round R5) - THE WORD TIMINGS ARE USED ONLY FOR THE TEXT THEY
#  TIME. The publisher times word positions in its own text of the verse; the page shows the text fetched from the named
#  source. The two are compared word for word, each word's letters as the platform compares a written recall (TajwidCoach:
#  marks removed, alif wasla read as alif), never by their count alone. When they differ, or the publisher's words are
#  not read, the answer says "timings for a different text" and the page lights nothing; the audio still plays. The
#  publisher's words are compared in this request and never returned, stored or logged.
TIMINGS_DIFFER = "timings for a different text"
TIMINGS_NOT_ASKED = (f"{TIMINGS_DIFFER} cannot be ruled out: the publisher was not asked for the words of this verse (asking "
                     "for the text is switched off or stopped on this machine), so nothing lights")
HUMAN_RECITATION_BASIS = ("a recording of a named reciter, as the publisher lists it; nothing here is a synthesised "
                          "voice, so the page offers a playback-speed control for it")


def _timed_words_match(shown: str | None, theirs: list | None, timed: list) -> tuple[bool, str]:
    """(match, said): the publisher's timed words and the text shown, word for word, letters compared."""
    if not shown:
        return False, (f"{TIMINGS_DIFFER} cannot be ruled out: the text shown could not be read from the named source, "
                       f"so nothing lights")
    if theirs is None:
        return False, (f"{TIMINGS_DIFFER} cannot be ruled out: the publisher's words for this verse were not read, "
                       f"so nothing lights")
    ours = [TajwidCoach._letters_only(w) for w in shown.split()]
    pub = [TajwidCoach._letters_only(w) for w in theirs]
    positions = sorted(w.get("word") for w in timed if isinstance(w, dict) and isinstance(w.get("word"), int))
    if pub != ours:
        return False, (f"{TIMINGS_DIFFER}: the publisher's text of this verse is not the text shown, word for word "
                       f"(letters compared, marks not counted), so nothing lights")
    if positions != list(range(1, len(ours) + 1)):
        return False, (f"{TIMINGS_DIFFER}: the publisher times {len(positions)} word position(s) and the text shown "
                       f"has {len(ours)} words, so nothing lights")
    return True, ("the word timings are for the text shown, word for word (letters compared, marks not counted), so "
                  "each word lights as it is recited")


async def _timings_said(surah_number: int, ayah: int, verses: list) -> dict:
    from agentic_core.religious_domain import quran_foundation as _qf
    key = f"{surah_number}:{ayah}"
    v = next((x for x in verses if isinstance(x, dict) and x.get("verse_key") == key), None)
    if v is None:
        return {"verse_key": key, "matches": False, "said": f"the publisher gives no timing for {key}"}
    shown = await fetch_ayah_arabic(surah_number, ayah)
    if not shown and _from_file(PRACTICE_EDITION) and _pinned.held():          # G184 - nor are the publisher's words asked for
        return {"verse_key": key, "matches": False, "said": f"{_pinned.HELD} So nothing lights."}
    #  second review of G156 - this publisher's words of a verse are the Qur'an's text asked of an outside host too, so the
    #  one setting holds them, and they are not asked for where there is no text here to compare them with
    if text_refusal():
        return {"verse_key": key, "matches": False, "said": TIMINGS_NOT_ASKED}
    try:
        theirs = await _qf.verse_words(key) if shown else None
    except (_qf.NotConfigured, _qf.PublisherRefused):
        theirs = None
    ok, said = _timed_words_match(shown, theirs, v.get("words") or [])
    return {"verse_key": key, "matches": ok, "said": said}


@router.get("/recitation/audio/{surah_number}", dependencies=_ASKS)
async def recitation_audio(surah_number: int, reciter_id: int, verse: int | None = None,
                           user: dict | None = Depends(get_current_user)):
    """One surah's reference recitation: its audio address and each ayah's and word's timing, fetched now.
    W1774 - with `verse`, whether the timings are for that verse's text as shown (timings_text)."""
    if not 1 <= surah_number <= 114:
        raise HTTPException(status_code=400, detail="Surah number must be 1-114.")
    if reciter_id < 1:
        raise HTTPException(status_code=422, detail="reciter_id must be one the publisher lists (GET /api/v1/qep/recitation/reciters).")
    if verse is not None and not 1 <= verse <= _AYAH_COUNTS[surah_number]:
        raise HTTPException(status_code=422, detail=f"surah {surah_number} has {_AYAH_COUNTS[surah_number]} ayaat, so "
                                                    f"there is no verse {verse} to listen to")
    from agentic_core.religious_domain import quran_foundation as _qf
    _who = _qf.CALLER.set(user if isinstance(user, dict) else None)     # W1729 - the environment is the caller's
    try:
        out = await _qf.chapter_audio(surah_number, reciter_id)
        _env = _qf.environment()
        _said = (await _timings_said(surah_number, verse, out.get("verses") or [])) if verse is not None else None
    except (_qf.NotConfigured, _qf.PublisherRefused) as exc:
        raise _recitation_refusal(exc) from None
    finally:
        _qf.CALLER.reset(_who)
    if _said is not None:
        out = {**out, "timings_text": _said}                                        # W1774 (FU-1925)
    return {**out, "credit": _qf.CREDIT, "stored": False, "environment": _env,
            "human_recitation": True, "human_recitation_basis": HUMAN_RECITATION_BASIS,      # W1774 (FU-1925)
            "register_rows": _passages.rows_said((_qf.SOURCE_ROW,)),              # W1725
            "assessed": False,
            "assessed_basis": "a reference recitation to listen to. Nothing here listens to, scores or corrects a person",
            "play_notice": AUDIO_PLAY_SENTENCE}                                      # W1746 (M14)


@router.get("/translation/editions")
async def translation_editions():
    """The translation editions this deployment serves, each with the basis it was chosen on."""
    return {"editions": [{"edition": k, **v, "credit": _credit(k), "register_rows": _register_rows(k)}   # W1725
                         for k, v in sorted(_TRANSLATION_EDITIONS.items())],
            "chosen_by": ("delegated by the Owner on 2026-10-09 (free, most authentic, trusted, reliable); "
                          "the Owner may replace it"),
            "source": "alquran.cloud", "label": _TRANSLATION_LABEL}


@router.get("/translation/{surah_number}/{ayah_number}")
async def get_ayah_translation(surah_number: int, ayah_number: int, edition: str = "en.pickthall"):
    """One ayah's translation of the meanings, FETCHED from alquran.cloud. Never AI-generated."""
    if not 1 <= surah_number <= 114:
        raise HTTPException(status_code=400, detail="Surah number must be 1-114.")
    _count = _AYAH_COUNTS[surah_number]
    if ayah_number < 1 or ayah_number > _count:
        raise HTTPException(status_code=422, detail=(
            f"surah {surah_number} has {_count} ayaat, so there is no ayah {ayah_number} to translate"))
    known = _TRANSLATION_EDITIONS.get(edition)
    if known is None:
        raise HTTPException(status_code=422, detail=(
            f"translation edition must be one of {sorted(_TRANSLATION_EDITIONS)}. Others are not served: "
            f"an edition is added only on a stated licence basis, by the Owner's decision."))
    ref = f"{surah_number}:{ayah_number}"

    def _is_the_edition(data) -> None:
        _served = ((data.get("data") or {}).get("edition") or {}).get("identifier")
        if _served != edition or not str((data.get("data") or {}).get("text") or "").strip():
            #  the source answered with something other than the edition asked for: not cached, not shown
            raise HTTPException(status_code=502, detail=(
                f"the source returned edition {_served!r} where {edition!r} was requested, or no text. "
                f"It is not shown under a name it does not carry."))
    try:
        data, fetched_at = await publisher_text(f"translation_{surah_number}_{ayah_number}_{edition}",
                                                f"/ayah/{ref}/{edition}", check=_is_the_edition)           # G156
    except TextNotHere as e:
        raise _not_here(e) from None
    return {
        "ref": ref,
        "translation_text": str((data.get("data") or {}).get("text") or ""),
        "is_quran_text": False,
        "label": _TRANSLATION_LABEL,
        "edition": edition,
        **known,
        "source": "alquran.cloud" if fetched_at is None else f"alquran.cloud (cached {fetched_at})",
        "generated_by_ai": False,
        #  W1725 (FU-1921) - the translator and the work, and the register rows: alquran.cloud's and, W1722 (FU-1889),
        #  the translation's own row, with its status said
        "credit": _credit(edition),
        "register_rows": _register_rows(edition),
        "translation_row": known["source_row"],
        "translation_row_basis": (f"the translation's own row of the register of sources is {known['source_row']}, "
                                  f"status {known['source_row_status']}"
                                  + ("" if known["source_row_status"] == "current" else
                                     ": no page has been read for it, so its public-domain basis above is this "
                                     "platform's reading, not a page's")),
    }


# ── Hifz (Memorisation) — SM-2 ────────────────────────────────────────────────

class HifzScheduleRequest(BaseModel):
    uid: str
    surah_number: int
    ayaat_range: list[int]  # [start, end] — the ayaat of ONE trouble spot (W957: at most TROUBLE_SPOT_MOST)


#  W957 (P5.17 clause 1) - THE CARD SCHEDULER IS KEPT ONLY FOR ISOLATED TROUBLE SPOTS. A card is made for each
#  ayah of a spot the learner marks, at most TROUBLE_SPOT_MOST ayaat at a time; a portion is practised on the
#  plan's three tracks, not as cards. The bound is this platform's own, not a memorisation method's.
TROUBLE_SPOT_MOST = 5
TROUBLE_SPOTS_ONLY = ("The card scheduler is kept only for isolated trouble spots: mark the few ayaat you keep "
                      f"stumbling on, at most {TROUBLE_SPOT_MOST} at a time (this platform's own bound, not a "
                      "method's). A portion is practised on the plan's three tracks - new lesson, recent "
                      "revision, old revision - not as cards.")


@router.post("/hifz/schedule", dependencies=_ASKS)
async def hifz_schedule(req: HifzScheduleRequest, user: dict | None = Depends(get_current_user)):
    """SM-2 cards for ONE isolated trouble spot of at most TROUBLE_SPOT_MOST ayaat (W957, P5.17 clause 1)."""
    req.uid = _learner_key(req.uid, user)          # W848 (FU-1064) - the caller's own record
    if not 1 <= req.surah_number <= 114:
        raise HTTPException(status_code=400, detail="Invalid surah number.")
    if len(req.ayaat_range) != 2 or req.ayaat_range[0] > req.ayaat_range[1]:
        raise HTTPException(status_code=400, detail="ayaat_range must be [start, end].")

    # W439 audit catch: the range was unbounded (a [1, 10^8] request looped 10^8 card builds) and
    # unvalidated against the surah's REAL ayah count — scheduling "ayah 114:300" minted a card for
    # scripture that does not exist, and a review could then count it "memorised".
    max_ayah = _AYAH_COUNTS[req.surah_number]
    if req.ayaat_range[0] < 1 or req.ayaat_range[1] > max_ayah:
        raise HTTPException(status_code=422,
                            detail=f"surah {req.surah_number} has {max_ayah} ayaat — "
                                   f"range must lie within [1, {max_ayah}]")
    _asked = req.ayaat_range[1] - req.ayaat_range[0] + 1
    if _asked > TROUBLE_SPOT_MOST:                  # W957 (P5.17 clause 1) - a spot, never a portion
        raise HTTPException(status_code=422, detail=(f"{_asked} ayaat were asked for. " + TROUBLE_SPOTS_ONLY
                                                     + " Nothing was scheduled."))
    _kept_only_after_opt_in(req.uid, user, "a trouble spot's review cards")             # W1729 (FU-1930)

    with store_lock(_hifz_path(req.uid)):
        hifz = _load_hifz(req.uid)
        schedule = []
        today = time.strftime("%Y-%m-%d")

        for ayah_num in range(req.ayaat_range[0], req.ayaat_range[1] + 1):
            ref = f"{req.surah_number}:{ayah_num}"
            if ref not in hifz["cards"]:
                hifz["cards"][ref] = {
                    "repetitions": 0,
                    "interval": 1,
                    "efactor": 2.5,
                    "next_review_date": today,
                    "added_at": today,
                }
            card = hifz["cards"][ref]
            schedule.append({
                "ref": ref,
                "passage_id": _pid(req.surah_number, ayah_num),          # W1725 - derived, not stored
                "next_review_date": card["next_review_date"],
                "interval_days": card["interval"],
                "repetitions": card["repetitions"],
            })

        _save_hifz(req.uid, hifz)
    return {
        "uid": req.uid,
        **_identity(req.uid, user),
        "surah_number": req.surah_number,
        "ayaat_scheduled": len(schedule),
        "schedule": schedule,
        "kept_for": TROUBLE_SPOTS_ONLY,             # W957 (P5.17 clause 1)
        "correspondence": _correspondence(PRACTICE_EDITION),           # W1726
    }


#  ledger v17 R1.1 - THE COUNT IS WHAT ITS BASIS SAYS. It was `repetitions >= 1`, recomputed only on a success:
#  a failed review zeroed the repetitions and left the old figure standing, and the NEXT success dropped an
#  ayah that has a successful review on record. One function counts, on every review and on every read.
_HIFZ_SESSIONS_KEPT = 200
_MEMORISED_BASIS = ("ayaat with at least one successful (quality>=3) review — a review "
                    "count, not a hifz certification")


def _hifz_memorised(hifz: dict) -> dict:
    """{count, not_known, basis}. An ayah is counted when its card says it was ever reviewed successfully, or
    still has a repetition, or a kept session shows a success. A card written before the flag existed, with no
    repetition now and a session history that has been cut, cannot be counted either way: it is reported as
    not known and never guessed."""
    cards = hifz.get("cards") or {}
    sessions = hifz.get("sessions") or []
    seen_ok = {s.get("ayah_ref") for s in sessions if isinstance(s, dict) and (s.get("quality") or 0) >= 3}
    history_whole = len(sessions) < _HIFZ_SESSIONS_KEPT
    counted = unknown = 0
    for ref, c in cards.items():
        if not isinstance(c, dict):
            continue
        if c.get("ever_successful") is True or (c.get("repetitions") or 0) >= 1 or ref in seen_ok:
            counted += 1
        elif "ever_successful" not in c and c.get("last_reviewed") and not history_whole:
            unknown += 1
    return {"count": counted, "not_known": unknown,
            "basis": _MEMORISED_BASIS + (
                f". {unknown} more ayah/ayaat were reviewed before a success was recorded on the card and their "
                f"older sessions are no longer kept (the last {_HIFZ_SESSIONS_KEPT} are), so they are not counted "
                f"and not ruled out" if unknown else "")}


class HifzReviewRequest(BaseModel):
    uid: str
    ayah_ref: str      # "2:255"
    quality: int       # 0-5 (SM-2 quality: 0=total blackout, 5=perfect)


#  merged round G58 (FU-2879; P6.2 clause 6; the Owner's standing ruling recorded by G47 review 2) - THE OFFLINE QUEUE'S
#  REPLAY. A change made while the device was offline is queued on the device only when it is the learner's OWN
#  PROGRESS FACT (OFFLINE_KINDS: a review of an ayah, the quality the learner gave; an adult learner's own, or a child's
#  made on its guardian's device, signed in as the child) and nothing else (lib/offlinePack.ts queueOwnProgress). On reconnect each is
#  sent here, and applied only through the review's own route after the server checks again, as at any request: the
#  sign-in (this route's caller dependency: a token or key that no longer holds, a suspension, a revoke, a child's
#  sitting, are refused here as anywhere), whose record it is (_learner_key: another learner's is not found), the
#  religious-data opt-in (W1729), the role tables (RoledRoute) and the holds the review sits behind. A change refused is
#  answered with its reason and dropped on the device, which tells the learner. Nothing else is taken: another kind,
#  another field, or a fact dated in the future is refused (422) and nothing is written.
#  CHANGED ON PURPOSE (round G81, FU-2126): a trouble spot the learner marked (one to TROUBLE_SPOT_MOST ayaat), applied
#  only through the scheduler's own route after the same checks; each kind takes its own fields and no other's.
OFFLINE_KINDS = ("hifz_review", "trouble_spot")
OFFLINE_FIELDS = {"hifz_review": ("ayah_ref", "quality"), "trouble_spot": ("surah_number", "ayaat_range")}
OFFLINE_REFUSED = ("Only your own progress facts made offline are sent here (a review of an ayah, or a trouble spot you "
                   "marked); this change was not applied, and nothing was written.")


class OfflineChange(BaseModel):
    model_config = {"extra": "forbid"}
    kind: str = Field(max_length=40)
    uid: str = Field(max_length=200)
    ayah_ref: Optional[str] = Field(default=None, max_length=16)
    quality: Optional[int] = None
    surah_number: Optional[int] = None
    ayaat_range: Optional[list[int]] = Field(default=None, max_length=2)
    made_at: str = Field(max_length=40)


@router.post("/offline/replay", dependencies=_ASKS)
async def offline_replay(req: OfflineChange, user: dict | None = Depends(get_current_user)):
    """G58 (FU-2879) - one queued change of the learner's own progress, applied only after every check runs again."""
    if req.kind not in OFFLINE_KINDS or any((getattr(req, f) is not None) != (f in OFFLINE_FIELDS[req.kind])
                                            for fs in OFFLINE_FIELDS.values() for f in fs):
        raise HTTPException(status_code=422, detail=OFFLINE_REFUSED)
    if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z", req.made_at) or \
            req.made_at > time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()) + "~":
        raise HTTPException(status_code=422, detail="The change's time is a past UTC instant; nothing was written.")
    if req.kind == "trouble_spot":
        out = await hifz_schedule(HifzScheduleRequest(uid=req.uid, surah_number=req.surah_number,
                                                      ayaat_range=req.ayaat_range), user)
        return {"applied": True, "kind": req.kind, "made_at": req.made_at, "schedule": out,
                "said": (f"The trouble spot you marked offline was checked again and has its {out['ayaat_scheduled']} "
                         "card(s); a card you already had keeps its own next day.")}
    out = await hifz_review(HifzReviewRequest(uid=req.uid, ayah_ref=req.ayah_ref, quality=req.quality), user)
    #  G81 - the schedule may have moved since: the review is recorded now, after what came before it, and says so
    since = [x for x in _load_hifz(_learner_key(req.uid, user))["sessions"][:-1]
             if x.get("ayah_ref") == req.ayah_ref and str(x.get("reviewed_at") or "") > req.made_at]
    moved = (" You reviewed this ayah again after making this one, so this one was recorded after it and the next day was "
             "worked out from your card as it stands now.") if since else ""
    return {"applied": True, "kind": req.kind, "made_at": req.made_at, "review": out, "moved_since": bool(since),
            "said": ("Your review made offline was checked again and recorded as of today; the ayah comes back on "
                     f"{out['next_review_date']}." + moved)}


@router.post("/hifz/review", dependencies=_ASKS)
async def hifz_review(req: HifzReviewRequest, user: dict | None = Depends(get_current_user)):
    """Record a review session. Updates SM-2 interval for the ayah."""
    req.uid = _learner_key(req.uid, user)          # W848 (FU-1064) - the caller's own record
    if not 0 <= req.quality <= 5:
        raise HTTPException(status_code=400, detail="Quality must be 0-5.")

    # W439 audit catch: any ref string used to mint a card on demand — "1:299" (al-Fatiha has 7
    # ayaat) could be reviewed and counted "memorised"
    m = re.fullmatch(r"(\d{1,3}):(\d{1,3})", req.ayah_ref or "")
    if not m or not (1 <= int(m.group(1)) <= 114) or not (1 <= int(m.group(2)) <= _AYAH_COUNTS[int(m.group(1))]):
        raise HTTPException(status_code=422,
                            detail=f"ayah_ref {req.ayah_ref!r} does not name an ayah of the Qur'an")
    _kept_only_after_opt_in(req.uid, user, "this review and the points it earns")        # W1729 (FU-1930)

    # locked read-modify-write (the manual __enter__/__exit__ first version leaked the lock on
    # any exception between them); the XP award below takes its OWN lock, outside this one
    with store_lock(_hifz_path(req.uid)):
        hifz = _load_hifz(req.uid)
        card = hifz["cards"].get(req.ayah_ref, {
            "repetitions": 0, "interval": 1, "efactor": 2.5,
            "next_review_date": time.strftime("%Y-%m-%d"),
        })

        new_interval, new_efactor = _hifz_engine.calculate_next_review(
            quality=req.quality,
            repetitions=card["repetitions"],
            previous_interval=card["interval"],
            previous_efactor=card["efactor"],
        )

        # Update card
        #  R1.1 - whether this ayah has EVER been reviewed successfully, kept on the card: read BEFORE the
        #  repetitions are zeroed by a failure. Never written False over a card whose history is not known.
        _ever = card.get("ever_successful") is True or card.get("repetitions", 0) >= 1 or req.quality >= 3
        if _ever:
            card["ever_successful"] = True
        elif req.ayah_ref not in hifz["cards"] or "ever_successful" in card:
            card["ever_successful"] = False
        card["repetitions"] = card["repetitions"] + 1 if req.quality >= 3 else 0
        card["interval"] = new_interval
        card["efactor"] = round(new_efactor, 3)

        import datetime
        next_date = (datetime.date.today() + datetime.timedelta(days=new_interval)).isoformat()
        card["next_review_date"] = next_date
        card["last_reviewed"] = time.strftime("%Y-%m-%d")

        hifz["cards"][req.ayah_ref] = card
        hifz["sessions"].append({
            "ayah_ref": req.ayah_ref,
            "quality": req.quality,
            "reviewed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "next_review_date": next_date,
        })
        hifz["sessions"] = hifz["sessions"][-_HIFZ_SESSIONS_KEPT:]  # keep last 200

        #  R1.1 - recomputed on EVERY review, a failure included, by the function that states the basis
        hifz["total_ayaat_memorised"] = _hifz_memorised(hifz)["count"]
        if _auth_on() and isinstance(user, dict) and user.get("username"):
            _keep_fact(hifz, "trouble_spot_reviewed", req.ayah_ref)       # W1772 (FU-1928) - after sign-in, a fact

        _save_hifz(req.uid, hifz)

    # W439 — a real review is a real achievement: quality >= 3 earns XP in the persisted
    # gamification store (source disclosed), closing the loop the old fallback only pretended to
    gami = None
    if req.quality >= 3:
        gami = _award(req.uid, "ayah_review", 5, source="hifz_review")

    return {
        "uid": req.uid,
        **_identity(req.uid, user),
        "ayah_ref": req.ayah_ref,
        "quality": req.quality,
        "new_interval_days": new_interval,
        "new_efactor": round(new_efactor, 3),
        "next_review_date": next_date,
        "total_ayaat_memorised": hifz["total_ayaat_memorised"],
        "passage_id": _pid(req.ayah_ref),                                # W1725 - derived, not stored
        "correspondence": _correspondence(PRACTICE_EDITION),           # W1726
        "memorised_basis": _hifz_memorised(hifz)["basis"],
        "memorised_not_known": _hifz_memorised(hifz)["not_known"],
        "xp_awarded": 5 if gami else 0,
        "gamification": gami,
    }


#  W852 (FU-1167) - THE LEARNER'S TO EXPORT AND DELETE (Owner ruling 2026-10-12), once sign-in exists.
_EXPORT_DELETE_NEEDS_SIGN_IN = (
    "export and delete are the learner's once sign-in is on (Owner ruling 2026-10-12). With sign-in off a record is "
    "keyed by whatever id is sent and is tied to no person, so it is neither handed out nor removed as anyone's")


def _signed_in_learner(user) -> None:
    if not (_auth_on() and isinstance(user, dict) and user.get("username")):
        raise HTTPException(status_code=409, detail=_EXPORT_DELETE_NEEDS_SIGN_IN)


def _children_export(user) -> dict:
    """Review 1 of M36 - the adult's own children's record for their export (agentic_core/api/qep_children.py)."""
    from agentic_core.api import qep_children as _qc1814
    return _qc1814.export_of(user)


def _children_delete(user) -> list:
    """Review 2 of M36 - the adult's own children's record, removed by their own delete (their export carries it)."""
    from agentic_core.api import qep_children as _qc1814
    return _qc1814.delete_own(user)


@router.get("/learner/{uid}/export", dependencies=_ASKS)
async def learner_export(uid: str, user: dict | None = Depends(get_current_user)):
    """W852 (FU-1167) - the signed-in learner's whole record, theirs to keep."""
    _signed_in_learner(user)
    key = _learner_key(uid, user)
    has_hifz, has_gami = _hifz_path(key).exists(), _gami_path(key).exists()
    return {"uid": uid, "exported_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "hifz": _load_hifz(key) if has_hifz else None,
            "gamification": _load_gami(key) if has_gami else None,
            "provenance": _export_provenance(_load_hifz(key) if has_hifz else None),     # W1725 (FU-1921)
            #  W1729 (FU-1930) - the dated opt-ins and withdrawals, theirs to keep with the record
            "consent": _consent_record(_consent.entries, key),
            "imported_plan": _extras.plans.load(key),           # W1908 - the plan the learner imported, theirs
            **_m1905.export_parts(key, user),                   # W1905 - their explanation requests, lessons they wrote
            "memory_palace": _m1918.palace.export_of(key),     # W1918 - their memory palace, whole
            #  W1778 (merged round M33) - their circle's assignments and shares, and their private pinned notes
            "circle": _circle.export_of(user if isinstance(user, dict) else None),
            #  review 1 of M36 - the children's record this adult keeps: practice, written feedback, the circle
            "children": _children_export(user if isinstance(user, dict) else None),
            "basis": ("the whole of the record this platform keeps for this learner: memorisation cards, review "
                      "sessions, set portions and recorded awards"
                      + ("" if (has_hifz and has_gami) else
                         "; " + " and ".join(n for n, has in (("no memorisation record", has_hifz),
                                                               ("no award record", has_gami)) if not has)
                         + " exists, so that part is null")),
            **_identity(uid, user)}


@router.delete("/learner/{uid}", dependencies=_ASKS)
async def learner_delete(uid: str, user: dict | None = Depends(get_current_user), confirm: Optional[str] = None):
    """W852 (FU-1167) - remove the signed-in learner's record at their request, with any copy a corrupt read set
    aside. Says what it removed. W1797 (G14): it cannot be undone, so the words are typed back (`confirm`)."""
    _signed_in_learner(user)
    key = _learner_key(uid, user)
    from agentic_core.api._irreversible import RECORD_WORDS, typed_back as _tb1797
    _tb1797(confirm, RECORD_WORDS, f"'{RECORD_WORDS}'")
    #  G81 (FU-2926) - this delete's random word: in the journal's line, and in the circle's one shared file, so a replay
    #  knows whether the file it finds has had the delete
    import secrets as _s2926
    token = _s2926.token_hex(8)
    removed = []
    for part, path in (("memorisation record", _hifz_path(key)), ("award record", _gami_path(key)),
                       ("imported portion plan", _extras.plans.path_for(key))):          # W1908
        with store_lock(path):
            for p in [path, *sorted(path.parent.glob(f"{path.stem}.corrupt-*.json"))]:
                if p.exists():
                    p.unlink()
                    removed.append(part if p == path else f"{part} (a copy set aside after a corrupt read)")
    #  W1778's review 2 (M33) - their own circle records (pinned notes, assignments, shares and recordings' bytes)
    removed += _circle_do(_circle.delete_own, user if isinstance(user, dict) else None, token)
    #  review 2 of M36 - and the children's record this adult keeps (their export carries it)
    removed += _children_delete(user if isinstance(user, dict) else None)
    removed += _m1905.delete_parts(key)                                  # W1905 - their explanation requests
    removed += _m1918.palace.delete_own(key)                             # W1918 - their memory palace
    #  G81 (FU-2926) - journalled, so a restore of a snapshot taken before it deletes them again before serving
    from agentic_core.auth import erase_person as _ep2926
    name = str((user or {}).get("username") or "")
    journal = _ep2926.journal_self_deleted("qep_learner", name, (user or {}).get("user_id"),
                                           f"{'name' if key == learner_key_for(name) else 'account'}:{token}")
    return {"uid": uid, "deleted": bool(removed), "removed": removed, "journal": journal,
            "basis": ("removed at the learner's own request; nothing of it is kept on this platform's stores"
                      if removed else "there was no record for this learner to remove"),
            **_identity(uid, user)}


def replay_self_delete(name: str, user_id: str, at: str, part: str = "") -> int:
    """G81 (FU-2926) - the one erasure journal's self-service row "qep_learner": the learner's own delete
    (DELETE /learner/{uid}) run again on what a restore brought back, part by part as learner_delete takes them. Each
    file says when it began (created_at, imported_at, asked_at, finished_at, made_at, began_at; a copy set aside, by
    its name), and the circle's shared file which deletes it has had: what was kept at or before AT goes, and nothing
    made after it. PART is whose key it was (the name's, or the account's own: own_learner_key) and the delete's word.
    A name another account holds now is not touched. A file that cannot be read raises: the replay stops and holds.
    Returns how many records it took out."""
    from agentic_core.auth import owner_ids as _oi
    from agentic_core.config import read_json_strict
    if _oi._users().get(name, {}).get("user_id") != user_id:
        return 0
    which, _, token = str(part).partition(":")
    key = learner_key_for(name if which == "name" else name + _oi.acct_key(user_id))
    who = {"username": name, "user_id": user_id}
    day = at.replace("-", "").replace(":", "")                 # as _set_aside_at writes it
    n = 0
    for path, stamp in ((_hifz_path(key), "created_at"), (_gami_path(key), "created_at"),
                        (_extras.plans.path_for(key), "imported_at")):
        with store_lock(path):
            gone = [p for p in path.parent.glob(f"{path.stem}.corrupt-*.json")
                    if not re.search(r"\.corrupt-(\d{8}T\d{6}Z)-", p.name)
                    or re.search(r"\.corrupt-(\d{8}T\d{6}Z)-", p.name).group(1) <= day]
            if path.exists() and str(read_json_strict(path, {}, expect=dict).get(stamp) or "") <= at:
                gone.append(path)
            for p in gone:
                p.unlink()
            n += len(gone)
    n += _circle.replay_self_delete(who, at, token)
    from agentic_core.api import qep_children as _qc2926
    from agentic_core.auth import one_delete as _od193
    shut = None
    try:
        n += _qc2926.replay_self_delete(who, at)
    except _qc2926.StoreUnavailable as exc:                    # G193 - one damaged children's record stays shut, by itself
        shut = _od193.shut_row("child_part", _qc2926._record_path(name), exc, "an adult's own children's record")
        if shut is None:
            raise
    n += _m1905.replay_self_delete(key, at)
    n += _m1918.palace.replay_self_delete(key, at)
    if shut:
        raise _od193.StaysShut([shut], n)
    return n


def learner_key_for(name: str) -> str:
    """F04 (W1974) - the learner key a signed-in account's practice records are kept under: the username when it is a
    store-safe id, else the key derived from it. Review 2 of W1974: _learner_key calls this, so the key a route writes
    under and the key the erasure removes are one rule and cannot drift apart."""
    own = str(name or "")
    if _UID_RE.fullmatch(own):
        return own
    import hashlib as _h1974
    return "u-" + _h1974.sha256(own.encode("utf-8")).hexdigest()[:24]


def erase_person(name: str, part: str, uid=None) -> int:
    """F04 (W1974) - the erasure of one practice store by the person's exact learner key (agentic_core/retention.py):
    PART "hifz" is their memorisation record (hifz_progress/<key>.json), "points" their award record
    (qep_gamification/<key>.json); each with any copy a corrupt read set aside, under the record's own lock, as the
    learner's own delete removes them (DELETE /api/v1/qep/learner/{uid}). Another learner's file is never read. Returns
    the count of files removed. W3102 - given the account's id (UID), the key its own records are kept under when the
    name's key was an earlier account's (own_learner_key) is removed too."""
    from agentic_core.auth import owner_ids as _oi
    keys = [learner_key_for(name)] + ([learner_key_for(name + _oi.acct_key(uid))] if uid else [])
    n = 0
    for key in keys:
        path = {"hifz": _hifz_path, "points": _gami_path}[part](key)
        with store_lock(path):
            for p in [path, *sorted(path.parent.glob(f"{path.stem}.corrupt-*.json"))]:
                if p.exists():
                    p.unlink()
                    n += 1
    return n


#  W1729 (merged round M14, FU-1930) - THE RELIGIOUS-DATA OPT-IN: read it with its wording, opt in to the wording shown
#  (the fingerprint sent back must be the wording's now), withdraw. Each is the signed-in caller's own, keyed as their
#  learner record is; with sign-in off there is no one to opt in and each says so. An opt-in to a wording the Owner has
#  not approved is refused, except for one of the Owner's review accounts (hold H08), marked as such.
class OptInRequest(BaseModel):
    model_config = {"extra": "forbid"}
    wording_hash: str = Field(..., min_length=8, max_length=80)


def _consent_said(key: str, user) -> dict:
    st = _consent.wording_state()
    ok, why = _consent.stands(key, user)
    review = _consent.review_opens(user)
    return {"wording": _consent.wording(), "wording_hash": st["wording_hash"], "wording_state": st["state"],
            "wording_basis": st["basis"], "opted_in": ok, "opted_in_basis": why,
            "may_opt_in": st["state"] == _consent.APPROVED or review,
            "review_access": review,
            "entries": _consent_record(_consent.entries, key),
            "kept_until_opt_in": ("nothing about your practice: the schedule, reviews, points, portions and practice "
                                  "facts each wait for your opt-in, and say so"),
            "basis": ("your own dated opt-ins and withdrawals, keyed by your account only; withdrawing keeps nothing "
                      "more, and what was kept stays yours to download or delete")}


#  review 2 (2026-11-29): an opt-in record not read whole is said in one sentence (503) and nothing is recorded over it;
#  stands() reads it as no opt-in, so every keeping route refuses meanwhile (driven: the three routes answered 500)
CONSENT_UNREAD = ("Nothing was recorded: your opt-in record cannot be read whole, so no opt-in of yours stands and "
                  "nothing about your practice is kept until it is restored.")


def _consent_record(fn, *args):
    from agentic_core.config import StoreUnavailable
    try:
        return fn(*args)
    except (ValueError, StoreUnavailable):
        raise HTTPException(status_code=503, detail=CONSENT_UNREAD)


def _consent_caller(user) -> str:
    if not (_auth_on() and isinstance(user, dict) and user.get("username")):
        raise HTTPException(status_code=409, detail=_consent.NEEDS_SIGN_IN)
    return _learner_key(str(user["username"]), user)


@router.get("/consent", dependencies=_ASKS)
async def consent_read(user: dict | None = Depends(get_current_user)):
    """The wording, its fingerprint and state, and the caller's own opt-in record."""
    if not (_auth_on() and isinstance(user, dict) and user.get("username")):
        return {"needed": False, "basis": _consent.NEEDS_SIGN_IN, "wording_state": _consent.wording_state()["state"]}
    return {"needed": True, **_consent_said(_consent_caller(user), user)}


@router.post("/consent/opt-in", dependencies=_ASKS)
async def consent_opt_in(req: OptInRequest, user: dict | None = Depends(get_current_user)):
    """Opt in to the wording as it is now: the fingerprint sent must be the wording's, and the wording approved."""
    key = _consent_caller(user)
    st = _consent.wording_state()
    if req.wording_hash != st["wording_hash"]:
        raise HTTPException(status_code=422, detail=(
            "Nothing was recorded: the fingerprint sent is not the wording's as it is now, so the words you read are "
            "not the words this would record. Read the wording again at GET /api/v1/qep/consent."))
    review = st["state"] != _consent.APPROVED and _consent.review_opens(user)
    if st["state"] != _consent.APPROVED and not review:
        raise HTTPException(status_code=409, detail=_consent.NOT_APPROVED)
    ok, _why = _consent.stands(key, user)
    if not ok:
        entry = {"action": "opt_in", "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                 "wording_hash": st["wording_hash"],
                 "wording_state": (st["state"] if not review else
                                   "draft, opted in to by one of the Owner's review accounts (hold H08)"),
                 "review_access": bool(review)}
        if isinstance(user, dict) and isinstance(user.get("child"), dict):
            #  the Owner's ruling of 2026-11-28 ~21:50 UK: a child's features with its guardian's consent (made-up
            #  children only, on the Owner's review accounts): the child record carries the guardian's consent
            #  review 1 (2026-11-29): the guardian's consent as W1950 and W1958 hold it - a made-up child's attested
            #  record, its guardian an active adult review account, and not withdrawn (each fails closed). Child mode
            #  (W1958) does not offer this route to a child today, so this is the floor if it ever does.
            from agentic_core.auth import child_accounts as _ca1729, core as _ac1729
            try:
                _g = _ac1729._get_user_strict(str(user["child"].get("guardian") or ""))
                _why = (_ca1729.OwnerCommandAttests().refuses(user, _g)
                        or ("withdrawn" if _ca1729.withdrawn(user.get("user_id")) else None))
            except Exception as e:                    # noqa: BLE001 - a consent not read whole is no consent
                _why = type(e).__name__
            if _why:
                raise HTTPException(status_code=409, detail=(
                    "Nothing was recorded: a child's opt-in is given with its guardian's consent, and this account "
                    "carries none that stands."))
            entry["with_guardian_consent"] = True
        _consent_record(_consent.append, key, entry)
    return {"recorded": not ok, **_consent_said(key, user)}


@router.post("/consent/withdraw", dependencies=_ASKS)
async def consent_withdraw(user: dict | None = Depends(get_current_user)):
    """Withdraw: a later dated entry. Nothing more is kept from now; what was kept stays the learner's."""
    key = _consent_caller(user)
    es = _consent_record(_consent.entries, key)
    if not es or es[-1].get("action") != "opt_in":
        raise HTTPException(status_code=409, detail="Nothing was recorded: there is no opt-in standing to withdraw.")
    _consent_record(_consent.append, key, {"action": "withdraw", "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    return {"recorded": True, **_consent_said(key, user),
            "kept_basis": ("what was kept before stays yours: download it at /api/v1/qep/learner/{uid}/export or "
                           "delete it at DELETE /api/v1/qep/learner/{uid}")}


@router.get("/hifz/progress/{uid}", dependencies=_ASKS)
async def hifz_progress(uid: str, user: dict | None = Depends(get_current_user)):
    """Get full memorisation progress for a user."""
    uid = _learner_key(uid, user)                  # W848 (FU-1064) - the caller's own record
    hifz = _load_hifz(uid)
    today = time.strftime("%Y-%m-%d")
    due_today = [ref for ref, c in hifz["cards"].items() if c.get("next_review_date", "") <= today]

    return {
        "uid": uid,
        "total_ayaat_in_schedule": len(hifz["cards"]),
        "total_ayaat_memorised": _hifz_memorised(hifz)["count"],      # R1.1 - derived when read
        "memorised_basis": _hifz_memorised(hifz)["basis"],
        "memorised_not_known": _hifz_memorised(hifz)["not_known"],
        "due_today": len(due_today),
        "due_refs": due_today[:20],
        "due_refs_capped_at": 20,   # due_today is the FULL count; this list shows the first 20
        "due_passages": [{"ref": r, "passage_id": _pid(r)} for r in due_today[:20]],     # W1725 - derived
        "correspondence": _correspondence(PRACTICE_EDITION),                            # W1726
        "total_sessions": len(hifz.get("sessions", [])),
        "last_session": hifz["sessions"][-1] if hifz.get("sessions") else None,
        "progress_matrix": hifz.get("cards", {}),
        #  W648 (FU-627; Owner ruling 2026-10-09 late: no workaround is built, the page says so) - WHOSE
        #  RECORD THIS IS. With sign-in off it is keyed by the id the caller sent and no identity is checked; with
        #  sign-in on it is the caller's own (W848, FU-1064).
        #  W686 - said by the one function every learner answer uses.
        **_identity(uid, user),
    }


# ── Practice kept as facts (W1772, merged round M14; FU-1928, restart round R8) ─────────────────────────────
#  OWNER RULING 2026-11-22 (QEP decision 10, W1723): after sign-in only factual events are stored. With sign-in on and
#  the learner's opt-in standing (W1729), one entry per fact is kept in the learner's own record - the fact, the verse
#  and the day, never a time of day, a similarity, a score or a grade - and the learner's export carries them and the
#  learner's delete removes them with the record. Without the opt-in nothing is kept and the refusal says why; with
#  sign-in off nothing is kept and the answer says why. No count of them is shown to anyone but the learner.
PRACTICE_FACTS = {
    "verse_opened": "you opened this verse to practise it hidden",
    "verse_revealed": "you asked to see the whole of this verse",
    "returned_to": "you opened this verse again on a later day than you first did",
    "trouble_spot_reviewed": "you recorded a review of this verse as one of your trouble spots",
}
_FACTS_KEPT = 2000
_FACTS_SAID = ("each fact is what you did and the day, with a plain description of what it covers; no time of day, "
               "similarity, score or grade is kept, and no one but you is shown them")


def _keep_fact(hifz: dict, fact: str, ref: str) -> dict:
    """Append one fact to the learner's record (the caller holds its lock and saves it)."""
    day = time.strftime("%Y-%m-%d", time.gmtime())
    facts = [f for f in (hifz.get("practice_facts") or []) if isinstance(f, dict)]
    if fact == "verse_opened" and any(f.get("ref") == ref and f.get("fact") in ("verse_opened", "returned_to")
                                      and str(f.get("on")) < day for f in facts):
        fact = "returned_to"
    entry = {"fact": fact, "ref": ref, "on": day, "covers": PRACTICE_FACTS[fact]}
    hifz["practice_facts"] = (facts + [entry])[-_FACTS_KEPT:]
    return entry


class PracticeFactRequest(BaseModel):
    model_config = {"extra": "forbid"}
    uid: str
    fact: str                 # verse_opened | verse_revealed (the review route keeps trouble_spot_reviewed itself)
    ref: str                  # "surah:ayah"


@router.post("/practice/fact", dependencies=_ASKS)
async def practice_fact(req: PracticeFactRequest, user: dict | None = Depends(get_current_user)):
    """Keep one fact of the signed-in learner's practice, after their opt-in. Nothing is kept with sign-in off."""
    req.uid = _learner_key(req.uid, user)
    if req.fact not in ("verse_opened", "verse_revealed"):
        raise HTTPException(status_code=422, detail=(
            "fact is verse_opened or verse_revealed: a verse returned to is said by the platform from the facts kept, "
            "and a trouble spot's review is kept by the review itself"))
    m = re.fullmatch(r"(\d{1,3}):(\d{1,3})", req.ref or "")
    if not m or not 1 <= int(m.group(1)) <= 114 or not 1 <= int(m.group(2)) <= _AYAH_COUNTS[int(m.group(1))]:
        raise HTTPException(status_code=422, detail=f"ref {req.ref!r} does not name an ayah of the Qur'an")
    if not (_auth_on() and isinstance(user, dict) and user.get("username")):
        return {"kept": False, "fact": None, **_identity(req.uid, user),
                "kept_basis": ("nothing was kept: with sign-in off a record is tied to no person, and practice is kept "
                               "as facts only after sign-in and the learner's opt-in")}
    _kept_only_after_opt_in(req.uid, user, "this fact of your practice")
    with store_lock(_hifz_path(req.uid)):
        hifz = _load_hifz(req.uid)
        entry = _keep_fact(hifz, req.fact, req.ref)
        _save_hifz(req.uid, hifz)
    return {"kept": True, "fact": entry, "facts_basis": _FACTS_SAID, "passage_id": _pid(req.ref),
            **_identity(req.uid, user)}


# ── Memorisation practice (W684; the plan item for the four areas, first clause) ──────────────────────────
#  OWNER RULINGS 2026-10-12: a portion plan in three tracks SET by the learner or a teacher, with no default
#  portions until a named source on the method has been read and entered; hidden-verse practice; the next word
#  when the learner asks; similar verses computed from the sourced text by exact shared wording. Everything
#  here is arithmetic over text FETCHED from the named source. Nothing is composed, nothing about a learner's
#  recall is judged, and no answer carries a score, a count of mistakes or a rank.
from agentic_core.religious_domain.memorization import practice as _practice
from agentic_core.api._ai_provenance import (reply_evidence as _reply_evidence)   # W727

_NO_DEFAULTS = ("the platform proposes no portion: no source on the memorisation method has yet been read and "
                "entered in the register of sources, so a portion is whatever the learner or their teacher sets")


def _check_ref(surah_number: int, ayah_number: int) -> None:
    if not 1 <= surah_number <= 114:
        raise HTTPException(status_code=400, detail="Surah number must be 1-114.")
    #  (worded unlike the ayah route's own check on purpose: an earlier round's blind anchors on that line, and
    #  a second copy of it made the anchor match twice)
    last_ayah = _AYAH_COUNTS[surah_number]
    if ayah_number < 1 or ayah_number > last_ayah:
        raise HTTPException(status_code=422,
                            detail=f"surah {surah_number} has {last_ayah} ayaat — "
                                   f"ayah {ayah_number} does not exist")


async def _practice_text(surah_number: int, ayah_number: int) -> str:
    _check_ref(surah_number, ayah_number)
    fetched = await fetch_ayah_arabic(surah_number, ayah_number)
    if not fetched and _from_file(PRACTICE_EDITION) and _pinned.held():
        raise _not_here(TextNotHere(_pinned.HELD))                             # G184
    if not fetched:
        #  refused where the caller receives it: practice against a verse this code could not source is not
        #  offered, and nothing is put in its place
        raise HTTPException(status_code=503, detail=(
            f"The text of {surah_number}:{ayah_number} is not here: {_pinned.NOT_SERVED}. Nothing was generated in its place."
            if _from_file(PRACTICE_EDITION) else
            f"The text of {surah_number}:{ayah_number} could not be fetched from the named source and is not "
            "cached, so there is nothing to practise against. Nothing was generated in its place."))
    return fetched


@router.get("/hifz/practice/{surah_number}/{ayah_number}")
async def hifz_practice(surah_number: int, ayah_number: int, shown_words: int = 1, reveal: bool = False):
    """Hidden-verse practice. By default only the first word(s) are sent; `reveal=true` sends the whole verse.
    The learner compares for themselves - this route is never told what they recalled."""
    fetched = await _practice_text(surah_number, ayah_number)
    view = _practice.hidden_view(fetched, shown_words)
    out = {"ref": f"{surah_number}:{ayah_number}", **view, "revealed": bool(reveal),
           **_corpus_provenance("quran-uthmani"),
           "passage_id": _pid(surah_number, ayah_number),                       # W1725
           **_known_juz_page(surah_number, ayah_number),                         # W1726
           "judged": False,
           "judged_basis": "nothing about the learner's recall is received or assessed by this route"}
    if reveal:
        out["text"] = fetched
    return out


@router.get("/hifz/practice/{surah_number}/{ayah_number}/next")
async def hifz_practice_next(surah_number: int, ayah_number: int, after_words: int = 0):
    """The one word after the first `after_words` words - what a learner taps for when they pause."""
    fetched = await _practice_text(surah_number, ayah_number)
    return {"ref": f"{surah_number}:{ayah_number}", **_practice.next_word(fetched, after_words),
            **_corpus_provenance("quran-uthmani"),
            "passage_id": _pid(surah_number, ayah_number),                      # W1725
            "basis": ("a position in the verse as fetched from the named source. It says nothing about what the "
                      "learner recited: nothing was listened to")}


#  W1773 (merged round M24; P5.17, FU-1936, the restart's later item h) - THE LESSONS ABOUT THIS VERSE. A learner moves
#  from the verse being practised to the lessons about the same ayah, linked through the same passage catalogue
#  (passages.passage_id). Only a lesson a scholar rostered for its track approved at its current version is listed
#  (agentic_core/religious_domain/lessons.py); none exists yet, and the answer says so. Hold H09: a review account also
#  sees the drafts about the verse, each marked. Nothing is composed, drafted or approved here.
@router.get("/lessons", dependencies=_ASKS)
async def qep_lessons(passage: str, user: dict | None = Depends(get_current_user)):
    from agentic_core.config import StoreUnavailable
    from agentic_core.religious_domain import lessons as _lessons
    m = _lessons.PASSAGE_ID.match(str(passage or "").strip())
    if not m:
        raise HTTPException(status_code=422, detail=(
            "passage is a passage id (edition/riwayah/surah:ayah), as every practice answer names its verse"))
    s, a = int(m.group(1)), int(m.group(2))
    if not 1 <= s <= 114 or not 1 <= a <= _AYAH_COUNTS[s]:
        raise HTTPException(status_code=422, detail=f"{passage!r} names no verse: surah 1-114, and its ayaat")
    try:
        return _lessons.lessons_answer(str(passage).strip(), user if isinstance(user, dict) else None)
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. No lesson is listed in its place.")


#  W1775 and W1776 (merged round M29; P5.17) - HOLD H27, THE QURAN PLATFORM'S DEVICE FEATURES.
#  Hearing yourself (a recording made, replayed and discarded in the learner's own browser tab), the offline copy (the
#  Tanzil text, and with the learner's opt-in their own record, encrypted on the device), high contrast and a local
#  practice reminder are built and held from the public: they open for one of the Owner's review accounts only
#  (agentic_core/holds.py is_open), never for a child's account (the children's tools stay closed), and with sign-in
#  off for no one. Each runs in the browser alone: this answer is the hold's decision and the sentences the page shows,
#  and it keeps nothing. Nothing on this platform receives, keeps, compares or scores a learner's recording.
HEAR_YOURSELF_SAID = "Your recording stays in this browser tab and is never sent or kept; nothing scores it."
OFFLINE_SAID = ("Keep the text for offline use: the Arabic text you read is kept on this device as the server gave it, "
                "with its credit to the Tanzil Project and its copyright notice, unchanged (its register row permits "
                "verbatim copies on those conditions); no translation and no audio is kept. Once your opt-in stands, "
                "your own schedule and cards are kept too, encrypted on this device, for reading only. A review or a "
                "trouble spot you mark while offline is kept the same way and sent to this platform once, when you are "
                "back online under the sign-in you made it in. Remove the offline copy deletes all of it, and anything "
                "still waiting to be sent. Nothing is sent to anyone else.")
#  G47 (W1903, P6.2 clause 6) - THE OFFLINE SHELL AND BACKGROUND SYNC, ONLY ASSETS WHOSE ROW ALLOWS DEVICE STORAGE.
#  An edition may be kept on a device only when every register row named for it (_EDITION_ROWS) is current and one of
#  them lists DEVICE_STORAGE_PERMIT among what it permits (as tanzil-text-licence does). public/sw.js keeps exactly
#  these editions (its TEXT_EDITIONS; test_w1903_ compares the two), and no other asset but the app's own code. The
#  learner's own facts are synced to the device in the background (lib/offlinePack.ts syncOwnRecordWhenOnline): when the
#  browser is back online, the page reads the learner's own record again and keeps it, encrypted, for the same account;
#  nothing is ever sent from the device, and no change is queued.
#  G184 review 1 - a text no scholar has confirmed is shown to its preview's readers only, and a device's copy is read by
#  whoever uses the device next: its answers are marked no-store, and the worker keeps none (public/sw.js)
OFFLINE_NOT_YET = " Until a scholar has confirmed the text kept with this platform, no Arabic text is kept on this device."
DEVICE_STORAGE_PERMIT = "bundle verbatim copies in an application on those conditions"
SYNC_SAID = ("Background sync: while an offline copy is kept, your own record is read again from this platform when "
             "your browser comes back online, and kept again on this device, encrypted, for your account only. Nothing "
             "is sent from the device and no change is kept to send later.")


def device_storable_editions(table=None, register=None) -> list:
    """The editions whose register rows allow keeping them on a device: every row named current, one permitting it."""
    table = _EDITION_ROWS if table is None else table
    rows = _passages.register_rows() if register is None else register
    if not rows:
        return []
    out = []
    for ed, ids in sorted(table.items()):
        named = [rows.get(i) for i in ids]
        if named and all(isinstance(r, dict) and r.get("status") == "current" for r in named) and any(
                DEVICE_STORAGE_PERMIT in (r.get("permits") or []) for r in named):
            out.append(ed)
    return out


REMINDER_SAID = ("The reminder is shown by this browser, at the time and on the days you choose, only while a tab of this "
                 "platform is open, and only once you allow notifications. No server sends it, and nothing is sent to "
                 "anyone. It is off until you turn it on.")
DEVICE_HELD = ("Hearing yourself, the offline copy, high contrast and the practice reminder are built and held from the "
               "public until the Owner releases them; they are on for the Owner's review accounts only, and never for "
               "a child's account.")


def _offline_said() -> str:
    return OFFLINE_SAID + (OFFLINE_NOT_YET if _pinned.pinned() and _pinned.confirmation() is None else "")


@router.get("/device-features", dependencies=_ASKS)
async def qep_device_features(user: dict | None = Depends(get_current_user)):
    from agentic_core import holds as _holds
    who = _holds.install_person(user)           # W2702 - sign-in off off production: the install's owner
    from agentic_core.auth import core as _core
    #  review 1: a child's account in every shape the platform marks one (child mode or a child record), as the sign-in does
    child = who is not None and (isinstance(who.get("child"), dict) or _core.is_child_account(who))
    opened = who is not None and not child and _holds.is_open("H27", who)
    said = {"hold": "H27", "open": bool(opened), "said": _holds.delivered_line("H27") if opened else DEVICE_HELD,
            "basis": ("the holds register's row H27, decided for the account signed in by the server; the features "
                      "run in the browser alone, and this answer keeps nothing")}
    if opened:
        said.update(hear_yourself_said=HEAR_YOURSELF_SAID, offline_said=_offline_said(), reminder_said=REMINDER_SAID,
                    offline_assets=device_storable_editions(), sync_said=SYNC_SAID)    # G47 (W1903 clause 6)
    return said



#  W1777 and W1778 (merged round M33; P5.17 clause 4, the restart's later item f) - THE TEACHING CIRCLE, HOLD H28.
#  Every rule is in agentic_core/religious_domain/circle.py; these routes only hand it the account signed in and say
#  its refusal. No route names an educator (the Owner's command does: circle.main), and none lifts the cap. Each answer
#  is the caller's own: an educator's own circle, a learner's own records; anyone else is answered as for no circle.
from agentic_core.religious_domain import circle as _circle                                       # W1777, W1778 (M33)
from fastapi import Request as _Request1777
from fastapi.responses import Response as _Response1777


def _circle_do(fn, *args):
    try:
        return fn(*args)
    except _circle.Refusal as r:
        raise HTTPException(status_code=r.status, detail=r.detail)


def _circle_who(user) -> dict:
    return _circle_do(_circle.caller, user if isinstance(user, dict) else None)


def _circle_passage(passage) -> str:
    """A passage id (edition/riwayah/surah:ayah) that names a verse, as every practice answer names its verse."""
    from agentic_core.religious_domain import lessons as _lessons
    p = str(passage or "").strip()
    m = _lessons.PASSAGE_ID.match(p)
    if not m or not 1 <= int(m.group(1)) <= 114 or not 1 <= int(m.group(2)) <= _AYAH_COUNTS[int(m.group(1))]:
        raise HTTPException(status_code=422, detail=(
            "passage is a passage id (edition/riwayah/surah:ayah) that names a verse: surah 1-114, and its ayaat"))
    return p


class CircleLearnerIn(BaseModel):
    model_config = {"extra": "forbid"}
    account: str = Field(..., min_length=1, max_length=120)
    circle: Optional[str] = Field(None, max_length=40)    # G49 (W1909, H11) - one of the educator's own circles


class CircleAssignmentIn(BaseModel):
    model_config = {"extra": "forbid"}            # a score, a duration or any other key is refused (422)
    learner: str = Field(..., min_length=1, max_length=120)
    passage: str = Field(..., min_length=5, max_length=120)
    instruction: Optional[str] = Field(None, max_length=_circle.INSTRUCTION_CAP)


class CircleShareIn(BaseModel):
    model_config = {"extra": "forbid"}
    what: str = Field(..., min_length=4, max_length=12)
    assignment: Optional[str] = Field(None, max_length=40)
    note: Optional[str] = Field(None, max_length=_circle.NOTE_CAP)


class CircleNoteIn(BaseModel):
    model_config = {"extra": "forbid"}
    passage: str = Field(..., min_length=5, max_length=120)
    note: str = Field(..., min_length=1, max_length=_circle.NOTE_CAP)


@router.get("/circle", dependencies=_ASKS)
async def qep_circle(circle_id: Optional[str] = None, user: dict | None = Depends(get_current_user)):
    """W1777 - the educator's own circle (its learners, the facts, what was shared with them) or a learner's own.
    G49 (W1909, H11) - an educator with more than one circle names which (circle_id); another's is answered as none."""
    who = _circle_who(user if isinstance(user, dict) else None)
    return _circle_do(_circle.view, who, circle_id)


@router.post("/circle", dependencies=_ASKS)
async def qep_circle_make(user: dict | None = Depends(get_current_user)):
    """W1777 - the educator makes the one circle; a second is refused by the cap."""
    who = _circle_who(user if isinstance(user, dict) else None)
    c = _circle_do(_circle.make_circle, who)
    return {"circle": {"id": c["id"], "made_on": c["made_on"], "learners": []},
            "basis": "the one circle of the first stage, capped at one until the first stage is reviewed"}


@router.post("/circle/learners", dependencies=_ASKS)
async def qep_circle_add(body: CircleLearnerIn, user: dict | None = Depends(get_current_user)):
    """W1777 - the educator adds an adult learner whose religious-data opt-in stands."""
    who = _circle_who(user if isinstance(user, dict) else None)
    x = _circle_do(_circle.add_learner, who, body.account, body.circle)
    return {"added": {"account": x["account"], "added_on": x["added_on"]},
            "basis": "an adult account whose religious-data opt-in stands, added by the circle's educator"}


@router.post("/circle/leave", dependencies=_ASKS)
async def qep_circle_leave(user: dict | None = Depends(get_current_user)):
    """W1777 - a learner leaves; what was kept of them in the circle goes with them."""
    who = _circle_who(user if isinstance(user, dict) else None)
    out = _circle_do(_circle.leave, who)
    return {**out, "basis": "you left the circle: your assignments and shares in it were removed with you"}


@router.post("/circle/assignments", dependencies=_ASKS)
async def qep_circle_assign(body: CircleAssignmentIn, user: dict | None = Depends(get_current_user)):
    """W1777 - the educator assigns a passage by its id, with an optional instruction in their own words."""
    who = _circle_who(user if isinstance(user, dict) else None)
    a = _circle_do(_circle.assign, who, body.learner, _circle_passage(body.passage), body.instruction)
    return {"assignment": _circle._facts(a), "basis": _circle.FACTS_BASIS}


@router.post("/circle/assignments/{assignment_id}/opened", dependencies=_ASKS)
async def qep_circle_opened(assignment_id: str, user: dict | None = Depends(get_current_user)):
    """W1777 - the learner opened their assignment: the first day is kept, once."""
    who = _circle_who(user if isinstance(user, dict) else None)
    return {"assignment": _circle._for_learner(_circle_do(_circle.mark, who, assignment_id, "opened")),
            "basis": _circle.FACTS_BASIS}


@router.post("/circle/assignments/{assignment_id}/done", dependencies=_ASKS)
async def qep_circle_done(assignment_id: str, user: dict | None = Depends(get_current_user)):
    """W1777 - the learner marks their assignment done; practise again opens the passage's practice door."""
    who = _circle_who(user if isinstance(user, dict) else None)
    return {"assignment": _circle._for_learner(_circle_do(_circle.mark, who, assignment_id, "done")),
            "basis": _circle.FACTS_BASIS}


@router.post("/circle/shares", dependencies=_ASKS)
async def qep_circle_share(body: CircleShareIn, user: dict | None = Depends(get_current_user)):
    """W1778 - the learner shares an assignment's facts or a note with their circle's educator only."""
    who = _circle_who(user if isinstance(user, dict) else None)
    return {"share": _circle_do(_circle.share, who, body.what, body.assignment, body.note),
            "basis": "shared with your circle's educator only, until you stop sharing it"}


def _one_gone(thing: str, who) -> str:
    """G193 (FU-3552) - a note deleted or a share ended is a line of the journal, so no restore brings it back."""
    from agentic_core.auth import one_delete
    return one_delete.journal("circle", thing, who)


@router.delete("/circle/shares/{share_id}", dependencies=_ASKS)
async def qep_circle_stop(share_id: str, user: dict | None = Depends(get_current_user)):
    """W1778 - Stop sharing: out of the educator's view at once (a recording's bytes deleted with it)."""
    who = _circle_who(user if isinstance(user, dict) else None)
    return {**_circle_do(_circle.stop_sharing, who, share_id), "journal": _one_gone(share_id, who),
            "basis": "no longer shared: your educator no longer sees it, and a recording's bytes were deleted"}


@router.post("/circle/recordings", dependencies=_ASKS)
async def qep_circle_recording(request: _Request1777, user: dict | None = Depends(get_current_user)):
    """W1778 - the learner shares one recording made in their browser with their circle's educator (held: see circle.py).
    Refused before a byte is read unless it opens for this account; read bounded."""
    who = _circle_who(user if isinstance(user, dict) else None)
    if not _circle.recordings_open(who):
        raise HTTPException(status_code=409, detail=_circle._recordings_held())     # W3400 - preview's own sentence
    said_len = request.headers.get("content-length")
    if said_len and said_len.isdigit() and int(said_len) > _circle.RECORDING_CAP:
        raise HTTPException(status_code=413, detail="the recording is larger than the cap; nothing was kept")
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > _circle.RECORDING_CAP:
            raise HTTPException(status_code=413, detail="the recording is larger than the cap; nothing was kept")
    return {"share": _circle_do(_circle.share_recording, who, bytes(raw), request.headers.get("content-type", "")),
            "basis": _circle.RECORDINGS_SAID}


@router.get("/circle/recordings/{share_id}", dependencies=_ASKS)
async def qep_circle_recording_read(share_id: str, user: dict | None = Depends(get_current_user)):
    """W1778 - a shared recording, for its learner and their circle's educator only, while its period stands."""
    who = _circle_who(user if isinstance(user, dict) else None)
    raw, kind = _circle_do(_circle.read_recording, who, share_id)
    return _Response1777(content=raw, media_type=kind, headers={"Cache-Control": "no-store"})


@router.get("/notes", dependencies=_ASKS)
async def qep_notes(user: dict | None = Depends(get_current_user)):
    """W1778 - the learner's own private pinned notes."""
    who = _circle_who(user if isinstance(user, dict) else None)
    return {"notes": _circle_do(_circle.notes_of, who), "basis": "your own pinned notes: only you read them"}


@router.post("/notes", dependencies=_ASKS)
async def qep_notes_pin(body: CircleNoteIn, user: dict | None = Depends(get_current_user)):
    """W1778 - pin a private note to a passage."""
    who = _circle_who(user if isinstance(user, dict) else None)
    return {"note": _circle_do(_circle.pin_note, who, _circle_passage(body.passage), body.note),
            "basis": "pinned for you alone: no educator, other learner or administrator's page reads it"}


@router.get("/notes/{note_id}", dependencies=_ASKS)
async def qep_note(note_id: str, user: dict | None = Depends(get_current_user)):
    """W1778 - one of the learner's own notes; any other account is answered as for no note."""
    who = _circle_who(user if isinstance(user, dict) else None)
    return {"note": _circle_do(_circle.note_of, who, note_id), "basis": "your own pinned note"}


@router.delete("/notes/{note_id}", dependencies=_ASKS)
async def qep_note_delete(note_id: str, user: dict | None = Depends(get_current_user), confirm: Optional[str] = None):
    """W1778 - delete one of the learner's own notes. G58 (FU-2703): NOTE_WORDS typed back, once it is theirs."""
    who = _circle_who(user if isinstance(user, dict) else None)
    return {**_circle_do(_circle.delete_note, who, note_id, confirm), "journal": _one_gone(note_id, who), "basis": "deleted at your request"}


#  W1908 (P6.4) - the memorisation extras (religious_domain/memorisation_extras): one mount line
from agentic_core.religious_domain import memorisation_extras as _extras; router.include_router(_extras.router)  # noqa: E402,E702
#  W1951 (P6.16 clauses 1-2) - recitation scoring (religious_domain/recitation_scoring), held: one mount line
from agentic_core.religious_domain import recitation_scoring as _rscoring; router.include_router(_rscoring.router)  # noqa: E402,E702
#  M44 (W1828, W1829; P5.17 clauses 4 and 5) - the circle's extras (religious_domain/circle_extras): one mount line
from agentic_core.religious_domain import circle_extras as _m44; router.include_router(_m44.router)  # noqa: E402,E702
#  W1905 (P6.3 clauses 1 and 6) - a named author's lessons and their explanations (religious_domain/authored_lessons)
from agentic_core.religious_domain import authored_lessons as _m1905; router.include_router(_m1905.router)  # noqa: E402,E702
#  W1906 (P6.3 clauses 2, 3, 5, 7) - the four tracks, the lesson player, the next lesson, the record of completion
from agentic_core.religious_domain.authored_lessons import learning_api as _m1906; router.include_router(_m1906.router)  # noqa: E402,E702
#  W1957 (P6.18 clause 3) - the study companion over the Qur'an's text (religious_domain/study_companion), held: one line
from agentic_core.religious_domain import study_companion as _m1957; router.include_router(_m1957.router)  # noqa: E402,E702
#  G54 (W1954, W1955; P6.17) - AI Ask-a-Scholar, labelled, every sentence checked against its source (held, H22)
from agentic_core.religious_domain import ask_scholar as _g54; router.include_router(_g54.router)  # noqa: E402,E702
#  W1918 (P6.9 clauses 1-4) - immersive learning: the articulation views and the memory palace (religious_domain/immersive)
from agentic_core.religious_domain import immersive as _m1918; router.include_router(_m1918.router)  # noqa: E402,E702
from agentic_core.religious_domain.immersive import articulation as _m1918a; router.include_router(_m1918a.router, prefix="/immersive")  # noqa: E402,E702,E501
from agentic_core.religious_domain.immersive import palace as _m1918p; router.include_router(_m1918p.router, prefix="/immersive")  # noqa: E402,E702,E501
#  W1919 (P6.9 clause 2; merged round G53) - the historical settings and the virtual mosque, held (H16)
from agentic_core.religious_domain.immersive import settings as _m1919s; router.include_router(_m1919s.router, prefix="/immersive")  # noqa: E402,E702,E501
#  W1911 (P6.6 clauses 1-2) - the search of the sourced text and the companion on the Quran pages (held, each under its own hold found by its `what`)
from agentic_core.religious_domain import sourced_search as _m1911; router.include_router(_m1911.router)  # noqa: E402,E702
#  G50 (W1912, W1913; P6.6 clauses 3-6) - reflection prompts, private writing, the Fitrah aid, prayer times on the device, the deeds log, duas and ayat by topic, guidance (held, each under its own hold found by its `what`)
from agentic_core.religious_domain.reflection import routes as _g50; router.include_router(_g50.router)  # noqa: E402,E702


def reference_audio_row() -> str:
    """W1906 review 1 - the register row the reference recitation (GET /recitation/audio) is fetched under: the only
    row whose permits can let a lesson's player offer it (authored_lessons/player.py; this module is the publisher's
    one importer, test_w1724)."""
    from agentic_core.religious_domain import quran_foundation as _qf
    return _qf.SOURCE_ROW


_SIMILAR_MAX_SURAHS = 3


@router.get("/hifz/similar")
async def hifz_similar(surahs: str, min_shared_words: int = _practice.MIN_SHARED_WORDS, limit: int = 50):
    """Verses that share a run of identical words, within and between up to three named surahs."""
    try:
        wanted = sorted({int(s) for s in str(surahs).split(",") if s.strip()})
    except ValueError:
        raise HTTPException(status_code=422, detail="surahs is a comma-separated list of numbers, e.g. 55 or 2,3")
    if not wanted or len(wanted) > _SIMILAR_MAX_SURAHS or any(not 1 <= s <= 114 for s in wanted):
        raise HTTPException(status_code=422, detail=(
            f"name 1 to {_SIMILAR_MAX_SURAHS} surahs, each 1-114. The whole text is not compared in one call: "
            "each verse is fetched from the named source, and a list over part of the text says which part."))
    if _from_file(PRACTICE_EDITION) and _pinned.held():                        # G184 - no list over a text not shown
        raise _not_here(TextNotHere(_pinned.HELD))
    verses, missing = [], []
    for s in wanted:
        for a in range(1, _AYAH_COUNTS[s] + 1):
            fetched = await fetch_ayah_arabic(s, a)
            if fetched:
                verses.append({"ref": f"{s}:{a}", "text": fetched})
            else:
                missing.append(f"{s}:{a}")
    found = _practice.similar_pairs(verses, min_shared_words=min_shared_words, limit=max(1, min(int(limit), 200)))
    for _p in found["pairs"]:                                            # W1725 - each verse of a pair by its id
        _p["a_passage_id"], _p["b_passage_id"] = _pid(_p["a"]), _pid(_p["b"])
    return {**found, "surahs": wanted, "verses_not_available": len(missing),
            "verses_not_available_refs": missing[:20],
            "complete_for_these_surahs": not missing,
            **_corpus_provenance("quran-uthmani"),
            "scholar_reviewed": False,
            "scholar_reviewed_basis": ("this is a count of shared wording computed by this platform. It is not "
                                       "a scholar's list of similar verses and has not been reviewed by one")}


class PortionRequest(BaseModel):
    model_config = {"extra": "forbid"}
    uid: str
    track: str                    # new_lesson | recent_revision | old_revision
    unit: str                     # ayah_range | page | juz
    start: int | str
    end: int | str
    set_by: str = "learner"       # learner - who SET it, as the caller states; not verified. W1727: "teacher" is
    #                               refused (TEACHER_LABEL_HIDDEN), as ruled on 2026-11-22


@router.post("/hifz/portion", dependencies=_ASKS)
async def hifz_set_portion(req: PortionRequest, user: dict | None = Depends(get_current_user)):
    """Set one track's portion. The platform sets nothing of its own."""
    req.uid = _learner_key(req.uid, user)          # W848 (FU-1064) - the caller's own record
    if req.set_by == "teacher":                     # W1727 (FU-1923) - the label is hidden, as ruled; nothing saved
        raise HTTPException(status_code=422, detail=TEACHER_LABEL_HIDDEN)
    if req.set_by != "learner":
        raise HTTPException(status_code=422, detail=("set_by is 'learner': the platform sets nothing of its own, and "
                                                     "the teacher label is hidden until a teacher can be verified"))
    checked = _practice.validate_portion(req.track, req.unit, req.start, req.end)
    if not checked["ok"]:
        raise HTTPException(status_code=422, detail="; ".join(checked["problems"]))
    if req.unit == "ayah_range":
        for end_ref in (str(req.start), str(req.end)):
            s, a = (int(x) for x in end_ref.split(":"))
            _check_ref(s, a)
    _kept_only_after_opt_in(req.uid, user, "the portion you set")                        # W1729 (FU-1930)
    entry = {"unit": req.unit, "start": req.start, "end": req.end, "set_by": req.set_by,
             "set_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    with store_lock(_hifz_path(req.uid)):
        hifz = _load_hifz(req.uid)
        portions = hifz.setdefault("portions", {})
        if isinstance(portions.get(req.track), dict):
            hifz.setdefault("portion_history", []).append({"track": req.track, **portions[req.track]})
            hifz["portion_history"] = hifz["portion_history"][-200:]
        portions[req.track] = entry
        _save_hifz(req.uid, hifz)
    return {"uid": req.uid, "track": req.track, "portion": entry, "proposed_by_platform": False,
            "portion_mapping": _portion_mapping(entry),                   # W1726 - said, not stored
            "correspondence": _correspondence(PRACTICE_EDITION),        # W1726
            "defaults_basis": _NO_DEFAULTS, **_identity(req.uid, user),
            "set_by_basis": ("who set this - the learner or a teacher - is what the caller stated; it is not "
                             "verified (whose record it is, is said under identity_basis)")}


@router.get("/hifz/portions/{uid}", dependencies=_ASKS)
async def hifz_portions(uid: str, user: dict | None = Depends(get_current_user)):
    uid = _learner_key(uid, user)                  # W848 (FU-1064) - the caller's own record
    hifz = _load_hifz(uid)
    portions = hifz.get("portions") if isinstance(hifz.get("portions"), dict) else {}
    return {"uid": uid, "tracks": list(_practice.TRACKS),
            "portions": {t: portions.get(t) for t in _practice.TRACKS},
            "tracks_set": sum(1 for t in _practice.TRACKS if portions.get(t)),
            "proposed_by_platform": False, "defaults_basis": _NO_DEFAULTS,
            "earlier_portions_kept": len(hifz.get("portion_history") or []),
            #  W1726 - each portion's mapping, and W1727 - who set it, said from what was stored; neither is stored
            "portion_mappings": {t: _portion_mapping(portions.get(t)) for t in _practice.TRACKS},
            "set_by_said": {t: _set_by_said(portions.get(t)) for t in _practice.TRACKS},
            "correspondence": _correspondence(PRACTICE_EDITION),
            **_identity(uid, user)}


# ── Tajweed ───────────────────────────────────────────────────────────────────

#  W1723 (FU-1960, P5.17) - THE RECALL FIGURE IS SHOWN AT THE CHECK AND NEVER STORED (the Owner's ruling of 2026-11-22
#  on the Quran platform, decision 10). The figures and the marker list are in this answer and nowhere else: nothing
#  here writes them to a store, the coach's log line keeps no figure, and test_w1723 searches every data root and the
#  log for them after a check. The two sentences are the answer's, so the pages show them and type neither.
RECALL_NOT_STORED = ("These figures are shown for this check only and are not stored: they are in this answer and "
                     "nowhere else - not in a store, a log or your record (the Owner's ruling of 2026-11-22 on the Quran "
                     "platform, decision 10: the written-recall figure is shown at the moment of the check and not "
                     "stored until the Owner rules).")
RECALL_MEASURES = ("This measures written recall: what you typed is compared, letter by letter, with the verse's text "
                   "as fetched from the named source. It says nothing about a recitation - nothing here hears one.")


class WrittenRecallRequest(BaseModel):
    # max_length (refuter catch): the O(n*m) Levenshtein ran unbounded on the event loop — a 40k-char
    # body blocked every route for minutes. The longest ayah (2:282) is ~1.1k chars; 1500 bounds the
    # comparison at ~2.25M cells, and the compare runs in a worker thread besides.
    #  W630 (FU-545) - the reference is FETCHED by the server from surah + ayah. A caller-supplied ayah_text is
    #  still compared (offline use, tests) but is labelled as supplied and asserts no transmission: it was
    #  labelled qiraat 'Hafs' and "the authoritative text" for any string, Qur'anic or not.
    surah: int | None = Field(default=None, ge=1, le=114)
    ayah: int | None = Field(default=None, ge=1, le=286)
    ayah_text: str | None = Field(default=None, max_length=1500)
    recited_text: str = Field(max_length=1500)  # the learner's TYPED Arabic recollection


@router.post("/tajweed/analyse", dependencies=_ASKS)
async def tajweed_analyse(req: WrittenRecallRequest):
    """Written-recall check — compares the learner's TYPED Arabic against the authoritative text.

    W439 — this endpoint used to feed English "recitation notes" (or a default English sentence)
    into a Levenshtein against the Arabic ayah and return the garbage ratio as recitation
    "accuracy" with a hardcoded confidence of 0.95 and a "makharij" verdict — a fabricated
    judgement about a recitation nobody heard (the W403 "false witness" class, on the backend).
    What a text engine can honestly do, it now does, and it says exactly what it is NOT:
    no claim about pronunciation, recitation, or articulation is made anywhere in the payload."""
    from fastapi.concurrency import run_in_threadpool
    if req.surah is not None and req.ayah is not None:
        #  P3.30 (ledger v15 R1[15]) - AN AYAH THAT DOES NOT EXIST IS NOT AN UNAVAILABLE SOURCE. The fetch
        #  answers None for an ayah beyond its surah's count, and that None was reported as a 503 - a false
        #  statement about the source, on the one door that did not check the bounds. Checked here with the
        #  same table and the same words the other doors use, before anything is fetched.
        if req.ayah > _AYAH_COUNTS[req.surah]:
            raise HTTPException(status_code=422,
                                detail=f"surah {req.surah} has {_AYAH_COUNTS[req.surah]} ayaat — "
                                       f"ayah {req.ayah} does not exist")
        reference = await fetch_ayah_arabic(req.surah, req.ayah)
        if not reference and _from_file(PRACTICE_EDITION) and _pinned.held():
            raise _not_here(TextNotHere(_pinned.HELD))                         # G184
        if not reference:
            raise HTTPException(status_code=503, detail=(
                f"the authoritative text of {req.surah}:{req.ayah} is not here ({_pinned.NOT_SERVED}) - nothing is compared "
                f"against text the platform did not source" if _from_file(PRACTICE_EDITION) else
                f"the authoritative text of {req.surah}:{req.ayah} could not be fetched (its source was "
                f"not read and no copy is kept here) - nothing is compared against text the platform did "
                f"not source"))
        source = {"reference_source": "fetched", "reference": f"{req.surah}:{req.ayah} quran-uthmani",
                  "reference_basis": "the reference Arabic was fetched by the server from the sourced edition"}
    elif req.ayah_text:
        reference = req.ayah_text
        source = {"reference_source": "supplied_by_caller", "reference": None,
                  "reference_basis": ("the reference text was SUPPLIED BY THE CALLER and not fetched, so this is a "
                                      "comparison of two strings - it asserts NO Qur'anic text and NO riwayah. "
                                      "Send surah + ayah to compare against the sourced edition")}
    else:
        raise HTTPException(status_code=422, detail="send surah + ayah (preferred) or ayah_text")
    comparison = await run_in_threadpool(
        _tajweed_coach.compare_written_recall, reference, req.recited_text)
    if source["reference_source"] != "fetched":
        comparison.pop("qiraat", None)
        comparison.pop("qiraat_note", None)
    return {
        "comparison": comparison,
        **source,
        "ayah_text": reference[:200],
        #  G184 review 1 - the label goes with the verse's words here too
        **({"edition_note": _pinned.note()} if source["reference_source"] == "fetched" and _from_file(PRACTICE_EDITION) else {}),
        "kind": "written_recall_check",
        "measures": RECALL_MEASURES,                    # W1727 - the server's words for what this measures
        "stored": False,                                # W1723 (FU-1960) - decision 10: shown, never stored
        "stored_basis": RECALL_NOT_STORED,
        "disclaimer": ("Compares WRITTEN text only — it says nothing about your recitation or "
                       "pronunciation. Recitation assessment requires a qualified teacher "
                       "(no phonetic model is provisioned)."),
    }


#  W1723 (FU-1961) - WHAT A PROMPT ON THE QURAN PLATFORM'S TWO TEACHING DOORS ASKS ABOUT ARABIC: nothing. The lesson
#  prompt asked for "Rule definition and Arabic name" and "3 example words with transliteration" - words a model
#  writes, not sourced text. Under the Owner's ruling of 2026-11-28 a model may refer to a verse by its reference only,
#  and the platform inserts the verse from the sourced edition (_example_passages1723); it never writes the verse.
_NO_ARABIC_ASKED = ("Write nothing in Arabic script - no Arabic word, letter or verse. Name a verse by its reference "
                    "only, written as [verse surah:ayah]; its text is inserted from the sourced edition and is never "
                    "written here.")
LESSON_EXAMPLES_BASIS = (
    "No example word is composed here: a model may name a verse only by its reference (surah:ayah), and a verse it "
    "names is shown in the words of the sourced edition, read twice and checked byte for byte, and only once a named "
    "scholar has approved the lesson that names it (the Owner's ruling of 2026-11-28: AI work with Qur'anic Arabic "
    "refers to passages and the text is inserted from the verified source; the AI never writes it).")
#  (review 2) Only a reference the lesson states AS an example is read: the marker the prompt asks for,
#  "[verse surah:ayah]". A bare "10:30" (a time, a ratio, a page range) in an approved lesson is ordinary text and
#  never inserts a verse.
_EXAMPLE_REF1723 = re.compile(r"\[\s*verse\s+(\d{1,3})\s*:\s*(\d{1,3})\s*\]", re.IGNORECASE)
_EXAMPLES_MOST1723 = 5


async def _example_passages1723(body) -> list:
    """The verses an APPROVED lesson names by the marker "[verse surah:ayah]" (no other text is read as a reference),
    each in the words of the sourced edition, read now and read again, and shown only when both reads are the same
    bytes; nothing of the lesson's own text is used. Empty for a lesson that is not published (W1723, under the
    Owner's ruling of 2026-11-28)."""
    if body is None:
        return []
    out, seen = [], set()
    for m in _EXAMPLE_REF1723.finditer(str(body)):
        s, a = int(m.group(1)), int(m.group(2))
        if not (1 <= s <= 114 and 1 <= a <= _AYAH_COUNTS[s]) or (s, a) in seen:
            continue
        if len(out) >= _EXAMPLES_MOST1723:
            break
        seen.add((s, a))
        text = await fetch_ayah_arabic(s, a)
        again = await fetch_ayah_arabic(s, a) if text else None
        checked = bool(text) and text.encode("utf-8") == str(again or "").encode("utf-8")
        out.append({"ref": f"{s}:{a}", "passage_id": _pid(s, a), "text_arabic": text if checked else None,
                    "byte_checked": checked,
                    "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest() if checked else None,
                    "credit": _credit(PRACTICE_EDITION),
                    "said": ("the verse as the sourced edition gives it, checked byte for byte" if checked else
                             _pinned.HELD if _from_file(PRACTICE_EDITION) and _pinned.held() else             # G184
                             "the sourced text of this verse could not be read twice alike, so nothing is shown in "
                             "its place")})
    return out


from agentic_core.religious_domain import verse_commentary as _vc184                 # noqa: E402 - G184 (W3543)


def _no_commentary184(*words: str) -> None:
    """A lesson or a study plan that asks what a verse means is refused before a model is called, and nothing is queued."""
    if _vc184.asks(" ".join(w for w in words if w)) or any(_vc184.asks(w) for w in words):
        raise HTTPException(status_code=409, detail=_vc184.SAID)


class TajweedLessonRequest(BaseModel):
    rule_name: str        # e.g. "idgham", "ikhfa", "madd al-lazim"
    level: str = "beginner"  # beginner | intermediate | advanced


from agentic_core.ai import data_class as _dc1754   # W1754 (M27) - NEEDS_NO_CLASS

@router.post("/tajweed/lesson", dependencies=_ASKS)
@_dc1754.needs_no_class          # W1754 (M27; W1508's row) - listed, with why
async def tajweed_lesson(req: TajweedLessonRequest):
    """
    Generate a tajweed lesson plan. Clearly labelled as AI-assisted educational content.
    """
    #  W1975 (F05) - the reserved screen at this door, on the person's words, before anything is composed
    from agentic_core.legal import specialist as _sp1975
    _sp1975.refuse_at_door("this lesson", "qep", ("the rule", req.rule_name), ("the level", req.level))
    _no_commentary184(req.rule_name, req.level)
    prompt = (
        f"This account supports tajweed learning. "
        f"Generate a structured lesson plan for the tajweed rule: {req.rule_name}\n"
        f"Level: {req.level}\n\n"
        f"Include:\n"
        f"1. What the rule is, in English, with its name in transliteration only\n"
        f"2. When the rule applies (triggers)\n"
        f"3. Pronunciation guide\n"
        f"4. Where the rule can be heard: up to three verses, each named by its reference only, "
        f"as [verse surah:ayah]\n"
        f"5. Common mistakes to avoid\n"
        f"6. Practice exercises\n\n"
        f"{_NO_ARABIC_ASKED}\n{_vc184.NOT_ASKED}\n"
        f"IMPORTANT: This is educational support only. Learners should verify with a qualified teacher (Shaykh/Ustadha)."
    )
    # W439 — provenance travels with faith content: gateway.query dropped served_by, so a
    # deterministic-floor scaffold could be presented as a lesson with nothing telling the learner
    meta = await gateway.query_meta(prompt, agent="tajweed_lesson", augment=False, user_text=(req.rule_name or None))
    #  W1723 (FU-1961) - NO MODEL-WRITTEN ARABIC IS QUEUED FOR A SCHOLAR. W738's rule (composed_text.withhold_arabic,
    #  reused) applied at this door to what was composed, before it is queued and before an approved body is published:
    #  the floor and the orchestrator apply it too, but this door queued whatever the gateway returned, so nothing here
    #  held it. Every run of Arabic script becomes WITHHELD_MARK, and the answer says how many.
    lesson, _arabic1723 = _withhold_arabic(meta.get("output") or "")
    served_by = meta.get("served_by", "native")
    floor_served = served_by == "native"

    #  R7 (Owner ruling 2026-10-05b, A.12.3) — A NAMED HUMAN SCHOLAR APPROVES THIS BEFORE A LEARNER SEES
    #  IT. §11 requires the audit and a disclaimer is not a review, so an unreviewed lesson is WITHHELD
    #  rather than shown with a caveat. The composition still happens and is queued for review; what a
    #  learner receives is the APPROVED text or the reason it is not shown.
    #  While the scholar roster is empty nothing can be approved, so every lesson is withheld with that
    #  stated - the designed state until the Owner engages a reviewer, and the reason a reader is given
    #  is the true one rather than a generic absence.
    from agentic_core.api import scholar_review as _sr
    _key = f"tajweed_lesson:{req.rule_name}:{req.level}"
    #  submit_if_new, never submit: `submit` overwrites, so the request after an approval would reset it
    _sr.submit_if_new(_key, "qep/tajweed/lesson", lesson, reference=req.rule_name, served_by=served_by)   # W796
    _published, _review_state, _review_why = _sr.published_body(_key, lesson)

    return {**_reply_evidence(served_by), 
        "rule": req.rule_name,
        "level": req.level,
        "lesson_plan": _published,
        "review_state": _review_state,
        "review_note": _review_why,
        "scholar_reviewed": _review_state == "approved",
        "approved_label": _approved_label(_key, _review_state),          # W1772 (FU-1927)
        "approved_label_basis": None if _review_state == "approved" else _LABEL_NONE,
        "served_by": served_by,
        "is_external": bool(meta.get("is_external")),
        "floor_served": floor_served,
        "arabic": _arabic1723,                       # W1723 - what this door withheld from the composition
        "arabic_at_floor": meta.get("arabic"),       # W738's record from the floor, when the gateway gave one
        "examples_basis": LESSON_EXAMPLES_BASIS,
        "example_passages": await _example_passages1723(_published),
        #  W613 (FU-477, M1 v8 R1.2) — THE NOTE DESCRIBES WHAT THE LEARNER RECEIVED. It was emitted whenever the
        #  floor served the composition, including when the scholar gate WITHHELD it, so a learner was told to
        #  treat "this outline" as a checklist above an empty box. A withheld lesson is not an outline the
        #  learner has: the note now speaks only of a published body, and a withheld one says why it is empty.
        **({"floor_note": ("the deterministic native floor served this — it is a structured "
                           "OUTLINE composed from the request, not scholarly content; treat it as "
                           "a study checklist and verify every rule with a qualified teacher")}
           if floor_served and _published is not None else {}),
        "withheld_note": (None if _published is not None else
                          "Nothing is shown because this lesson has not been approved by a scholar: "
                          + str(_review_why or "it is awaiting review")
                          + " The text was composed and queued for review; it is not shown until approved."),
        "ai_assisted": True,
        #  R11 (Owner ruling 2026-10-05b) — THE RIWAYAH IS DECLARED, so a rule set is not presented as
        #  universal. Tajwid rules differ between transmissions, and stating one set without saying which
        #  transmission it belongs to is an implicit scholarly claim. The value is a FACT about this
        #  platform rather than a ruling: it is the transmission of the edition the platform fetches.
        #  Cheap to state because recitation is never scored here (§11), so these rules are reference
        #  material and not a basis on which anyone is judged.
        "riwayah": _EDITION_PROVENANCE.get("quran-uthmani", {}).get("riwayah"),
        "riwayah_basis": (
            "these rules are stated for the transmission of the edition this platform fetches "
            f"(quran-uthmani from {_pinned.SOURCE if _pinned.pinned() else 'alquran.cloud'}). Tajwid rules VARY between transmissions and between "
            "madhahib; this platform records which one it is stating and does not rule on which is "
            "authoritative - that belongs to qualified scholarship. A rule for another transmission is "
            "not reported here rather than being adapted."),
        "disclaimer": "AI-assisted educational content. Verify all rules with a qualified Islamic scholar or Quran teacher.",
    }


# ── Gamification ──────────────────────────────────────────────────────────────

@router.get("/gamification/{uid}", dependencies=_ASKS)
async def get_gamification(uid: str, user: dict | None = Depends(get_current_user)):
    """Learner gamification state — REAL recorded awards only.

    W439 — the old handler probed GamifiedLearning for methods that do not exist
    (get_learner_state/award_achievement), so it ALWAYS fell to a zeros dict: every learner read
    xp 0, level 1, streak 0 forever, whatever they had done. State now comes from the persisted
    award store, and every derived figure (level, streak) carries its formula."""
    uid = _learner_key(uid, user)                  # W848 (FU-1064) - the caller's own record
    return {**_gami_state(_load_gami(uid)), **_identity(uid, user)}


_RESERVED_ACHIEVEMENT_PREFIXES = ("hafiz", "hifz", "surah_complete", "ayah_memorised", "ayah_memorized",
                                  "juz_complete", "khatm", "certif", "ijazah")


class AwardRequest(BaseModel):
    uid: str
    achievement: str    # e.g. "ayah_memorised" | "daily_review" | "surah_complete"
    xp: int = Field(default=10, ge=1, le=100)


@router.post("/gamification/award", dependencies=_ASKS)
async def award_xp(req: AwardRequest, user: dict | None = Depends(get_current_user)):
    """Award XP for a learning achievement — persisted, then reported.

    W439 — the old fallback returned "Achievement recorded" while persisting NOTHING (the engine
    it deferred to lacks the method it probed for). "recorded: true" now means the write happened;
    the full recomputed state comes back with it."""
    #  W631 (FU-548) - an achievement that CLAIMS memorisation or completion is the platform's own review path's
    #  to award. Any caller could name 'hafiz_complete' here and be ranked for it.
    _a = str(req.achievement or "").strip().lower()
    if any(_a.startswith(p) for p in _RESERVED_ACHIEVEMENT_PREFIXES):
        raise HTTPException(status_code=422, detail=(
            f"'{req.achievement}' claims memorisation or completion, which only the platform's own review path "
            f"records - an explicit award may not assert it"))
    #  an id that is not an id is still refused AS that, before the ruling's 409; with sign-in on, an id that is not
    #  the caller's is not found (W848, FU-1064)
    req.uid = _learner_key(req.uid, user)
    if EXPLICIT_AWARDS_REFUSED:
        #  refused BEFORE anything is written, where the caller receives it
        raise HTTPException(status_code=409, detail=(
            "No points were recorded. Points follow a recorded review; an award a caller asserts is not accepted "
            "until sign-in exists (the Owner's ruling of 2026-10-12)."))
    state = _award(req.uid, req.achievement, req.xp, source="explicit_award")
    return {"recorded": True, "achievement": req.achievement, "xp_awarded": req.xp, "award_source": "caller_asserted",
            "award_basis": "an explicit award records what the CALLER asserted; the platform did not observe it",
            **state}


@router.get("/leaderboard", dependencies=_ASKS)
async def qep_leaderboard(limit: int = 20):
    """P3.9 — rank learners by the XP actually RECORDED for them, and say what that means.

    The leaderboard this replaces (`qep_flagship.gamified_competition`, before W404) returned ten
    synthetic rows with scores from `random.randint` and a rank drawn from a die. This reads the store.

    EVERY FIGURE CARRIES ITS BASIS, which is this item's own guard for routes under /qep. In particular
    the POPULATION is stated: these are the learners who have a recorded award, not a field of
    competitors, and a board of two says it ranks two. A tie is named rather than silently broken.
    """
    if LEADERBOARD_RETIRED:
        raise HTTPException(status_code=410, detail=(
            "The ranking of learners is retired by the Owner's ruling of 2026-10-12: a learner is shown their own "
            "progress, this month against last, at /api/v1/qep/gamification/{uid} - never a rank among others."))
    rows = []
    unreadable = []
    for p in sorted(_GAMI_STORE.glob("*.json")):
        if _is_demo(p.stem) or ".corrupt-" in p.name:              # W1772 - the demo learner is in no count
            continue
        try:
            g = json.loads(p.read_text(encoding="utf-8"))
        except Exception as e:                       # noqa: BLE001 — reported, never skipped silently
            unreadable.append({"file": p.name, "why": e.__class__.__name__})
            continue
        _hist = [h for h in (g.get("history") or []) if isinstance(h, dict)]
        rows.append({
            "uid": p.stem,
            "xp": int(g.get("xp", 0) or 0),
            "achievements": len(g.get("achievements") or []),
            "awards_recorded": len(_hist),
            #  the sum of the learner's OWN history, so a reader can check `xp` against it rather than
            #  trusting it. They can differ: history is capped at the last 500 awards while xp is a
            #  running total, and saying so is better than quietly presenting one as proof of the other.
            "xp_in_recorded_history": sum(int(h.get("xp", 0) or 0) for h in _hist),
            #  W631 (FU-548) - how much of it a caller asserted rather than the platform observed
            "caller_asserted_xp": sum(int(h.get("xp", 0) or 0) for h in _hist
                                      if h.get("source") == "explicit_award"),
        })

    #  a tie is ordered by uid for determinism, and NAMED below rather than passed off as a ranking
    rows.sort(key=lambda r: (-r["xp"], r["uid"]))
    #  THE LEARNERS IN A TIE, not the number of duplicate totals. `len(xps) - len(set(xps))` gives 1 for
    #  two learners on 40 and one on 25, and the sentence below would then say "1 learner shares a total
    #  with another" when TWO do. A count that is almost right about people is worse than no count.
    _xps = [r["xp"] for r in rows]
    _tied_totals = {x for x in _xps if _xps.count(x) > 1}
    _ties = sum(1 for x in _xps if x in _tied_totals)
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    _shown = rows[:max(0, int(limit))]

    return {
        "leaderboard": _shown,
        "learners_ranked": len(rows),
        "shown": len(_shown),
        "formula": "xp = the sum of the xp on every award recorded for that learner",
        "formula_basis": ("XP is only ever written by _award, which appends {achievement, xp, source, at} "
                          "to the learner's history and adds the same xp to a running total. Nothing here "
                          "scores a recitation, a memorisation attempt or any other performance - the "
                          "ranking is of RECORDED AWARDS and of nothing else."),
        #  THE CAP IS REPORTED, NOT DENIED. This sentence first read "not a top-N of a larger population"
        #  unconditionally, while `_shown` slices to `limit` two lines above - so the moment more learners
        #  had awards than the caller asked for, the basis asserted the opposite of what the code did.
        #  The archived gamification.py held the same defect in its other half (a silent top-10 with no
        #  sentence at all); a sentence that DENIES the cap is worse, because it answers the reader's
        #  question wrongly instead of leaving it open. So the basis is computed from the two counts.
        "truncated": len(_shown) < len(rows),
        "population_basis": (
            (f"{len(rows)} learner(s) have a recorded award on this deployment and {len(_shown)} are "
             f"shown, so THIS IS A TOP-{len(_shown)} OF A LARGER POPULATION: the learners ranked below "
             f"it exist and are not displayed. Raise `limit` to see them.")
            if len(_shown) < len(rows) else
            (f"every learner with a recorded award is shown: {len(rows)} on this deployment, none "
             f"omitted. This is not a field of competitors - if two learners are ranked, two learners "
             f"have awards.")),
        "ties": _ties,
        "tie_basis": (f"{_ties} learner(s) share an XP total with another; equal totals are ordered by uid "
                      f"for a stable response, which is a deterministic order and NOT a ranking between "
                      f"them" if _ties else "no two learners share an XP total, so every rank is distinct"),
        "not_a_certification": ("a position here reflects recorded awards only. It is not an attainment, "
                                "not a hifz certification, and no scholar has assessed it."),
        **({"unreadable": unreadable,
            "unreadable_basis": (f"{len(unreadable)} learner file(s) could not be read, so they are NOT in "
                                 f"the ranking - which is not the same as their having no XP")}
           if unreadable else {}),
    }


#  W1772 (FU-1927; restart round R7) - AN APPROVED ITEM'S LABEL. Once a scholar on the roster has approved the exact text
#  (api/scholar_review.py decides; this only reads its record), the answer carries the label a page shows with it: its
#  sources, that a model wrote it, who approved it by the roster's role word (never a name in the tree) and which
#  version of the text was approved. Nothing is approved here, and while nothing is, the label is None and says why.
_LABEL_NONE = "no label: nothing is shown until a scholar on the roster approves the exact text"


def _approved_label(key: str, state: str) -> dict | None:
    #  review 1 (2026-11-29): the label names no resource of its own (the answer it sits in names what served it and
    #  states the level; test_w727)
    if state != "approved":
        return None
    from agentic_core.api import scholar_review as _sr
    rec = _sr._load(_sr._review_path()).get(key) or {}
    return {"sources": [],
            "sources_basis": ("composed by a model from the request alone: it quotes no verse (Arabic is withheld at "
                              "this door) and names no source of the platform's register"),
            "ai_assisted": True,
            "reviewer": "a scholar on the platform's roster",
            "version": str(rec.get("body_hash") or "")[:16],
            "approved_on": str(rec.get("reviewed_at") or "")[:10]}


class QepCurriculumRequest(BaseModel):
    subject: str = "Quran & Islamic Studies"
    level: str = "Intermediate"
    duration_weeks: int = 12


from agentic_core.ai import data_class as _dc1754   # W1754 (M27) - NEEDS_NO_CLASS

@router.post("/curriculum", dependencies=_ASKS)
@_dc1754.needs_no_class          # W1754 (M27; W1508's row) - listed, with why
async def qep_curriculum(req: QepCurriculumRequest):
    """P3.10 — religious curriculum BEHIND the R7 gate: composed, submitted, and served only if approved.

    The three facts a caller gets back, always the same keys so none has to be guessed at:

      curriculum       the approved text, or None. None is never an error and never an empty plan.
      review_state     approved / withheld — what the gate decided about THIS text.
      review_note      WHY, in a sentence a learner can act on. "No scholar is engaged yet" and "a
                       reviewer rejected this" are different things to be told, and the gate keeps them
                       distinct rather than collapsing both into silence.

    While the roster is empty NOTHING can be approved, so every request is withheld with that stated.
    That is the designed state until the Owner engages a reviewer - not a failure, and not dressed up as
    one. P3.10's own instruction is that the surface "must not be dressed".
    """
    #  W1975 (F05) - the reserved screen at this door, on the person's words, before anything is composed
    from agentic_core.legal import specialist as _sp1975
    _sp1975.refuse_at_door("this curriculum", "qep", ("the subject", req.subject), ("the level", req.level))
    _no_commentary184(req.subject, req.level)
    from agentic_core.api import scholar_review as _sr

    _weeks = min(max(int(req.duration_weeks), 4), 52)
    prompt = (
        f"Design a {_weeks}-week study plan for: {req.subject}\n"
        f"Level: {req.level}\n\n"
        f"## Learning Objectives\n## Week-by-Week Plan\n## Assessment Approach\n"
        f"## Resources (named editions and authors only)\n\n"
        f"State a scholarly position only where it is agreed; where schools differ, say that they differ "
        f"and name them rather than choosing.\n"
        f"{_NO_ARABIC_ASKED}\n{_vc184.NOT_ASKED}"                         # W1723 (FU-1961); G184 (W3543)
    )
    meta = await gateway.query_meta(prompt, agent="qep_curriculum", augment=False, user_text=(req.subject or None))
    #  W1723 (FU-1961) - W738's rule at this door too, before the body is queued or published
    body, _arabic1723 = _withhold_arabic(meta.get("output") or "")
    served_by = meta.get("served_by", "native")

    #  submit_if_new, never submit: a second request for the same subject must not reset an approval
    _key = f"qep_curriculum:{req.subject}:{req.level}:{_weeks}"
    _sr.submit_if_new(_key, "qep/curriculum", body, reference=req.subject, served_by=served_by)   # W796
    _published, _state, _why = _sr.published_body(_key, body)

    return {**_reply_evidence(served_by), 
        "subject": req.subject,
        "level": req.level,
        "duration_weeks": _weeks,
        "curriculum": _published,
        "review_state": _state,
        "review_note": _why,
        "scholar_reviewed": _state == "approved",
        #  W1772 (FU-1927) - a model wrote whatever this door composed, and an approved item carries its label
        "ai_assisted": True,
        "ai_assisted_basis": f"composed by {served_by} and labelled so; shown only once a scholar on the roster approves it",
        "approved_label": _approved_label(_key, _state),
        "approved_label_basis": None if _state == "approved" else _LABEL_NONE,
        "gate": _sr.gate_status(),
        "served_by": served_by,
        "floor_served": served_by == "native",
        "arabic": _arabic1723,                       # W1723 - what this door withheld from the composition
        "arabic_at_floor": meta.get("arabic"),
        "basis": (
            "Owner ruling 2026-10-05b R7 (§A.12.3): a named human scholar approves AI-composed religious "
            "teaching content before a learner sees it, and a disclaimer is not a review. An approval is "
            "bound to the exact text approved, so an edit after approval falls back to withheld. Nothing "
            "here scores a learner, assesses a recitation or rules on a difference between schools."),
    }


#  T2B (row 5) - WHY RECITATION IS NOT SCORED, IN THE ORDER THAT IS TRUE. The status gave the absence of a
#  phonetic model as the reason, which reads as "scored once a model arrives". The reason is the ruling
#  (vision A.9.1, a ratified boundary under section 11); the model's absence is a fact beside it. Two
#  constants, so the component line, the constraint and the added `recitation` field say one thing.
_RECITATION_RULING = "recitation is never scored, by ruling (vision A.9.1)"
_RECITATION_MODEL_FACT = ("no phonetic model is provisioned either, and providing one would not change the "
                          "ruling: only an Owner ruling after scholar review could")


@router.get("/status", dependencies=_ASKS)
async def qep_status():
    """Platform status — component lines say what each ACTUALLY is (W439: they were constants —
    gamification claimed "active — GamifiedLearning" while every award vanished, and quran_text
    claimed "live" without probing anything)."""
    #  W1772 (FU-1927) - the demo learner's records are not counted, and the answer says so
    learners = len([p for p in _GAMI_STORE.glob("*.json") if not _is_demo(p.stem)])
    hifz_users = len([p for p in _HIFZ_STORE.glob("*.json") if not _is_demo(p.stem)])
    return {
        "demo_learner_counted": False,
        "demo_basis": f"the learner records counted leave out the reserved demo learner ({DEMO_LEARNER_ID}): {DEMO_BASIS}",
        "platform": "Quran Education Platform (QEP)",
        "components": {
            "hifz_sm2": f"active — MemorizationEngine (real SM-2); {hifz_users} learner record(s)",
            #  W656 (ledger v15 R1.3) - outlines are composed and WITHHELD (A.12.3); this said they were a live tool
            "tajweed": ("text tools only — written-recall comparison is live; lesson outlines are composed "
                        "and withheld until a named scholar approves them; "
                        "NO recitation assessment: " + _RECITATION_RULING + "; " + _RECITATION_MODEL_FACT),
            "gamification": f"active — persisted award store; {learners} learner record(s)",
            "quran_text": (f"{_pinned.SOURCE}: nothing is asked for; its digest is checked at every read; "
                           f"never AI-generated; {_pinned.note()}" if _pinned.verses() is not None else
                           _pinned.HELD if _pinned.held() else
                           f"not available: {_pinned.NOT_SERVED}" if _pinned.pinned() else
                           "external source (alquran.cloud, constitutional) — each text is asked for once and kept, "
                           + ("while this machine's setting for it is on (it is on)" if text_fetch_on() else
                              "only while this machine's setting for it is on (it is off: only texts already kept are shown)")
                           + "; a text not here is said, with a 503; never AI-generated"),
        },
        "constraints": [
            (f"The Uthmani text comes from {_pinned.SOURCE}, only — never AI-generated" if _pinned.pinned() else
             "Quran text sourced from alquran.cloud only — never AI-generated"),
            "AI content labelled AI-assisted with serving provenance — not authoritative",
            _RECITATION_RULING[:1].upper() + _RECITATION_RULING[1:] + " — " + _RECITATION_MODEL_FACT,
        ],
        #  T2B (row 5) - the same two statements as fields (added at the top level: the page prints every
        #  value under `components` as text, so an object must not be put there)
        "numbering": _numbering(),       # W1726 (FU-1922) - the count every verse is numbered by, computed
        "recitation": {"scored": False, "reason": "ruling", "ruling": _RECITATION_RULING,
                       "model_fact": _RECITATION_MODEL_FACT},
    }


# ── P3.11 clause (3) — A.8's two contribution channels, recorded against the entity's own books ──────
#  A.8 (Owner-authored) names "Zakat-eligible funds" and "Sponsor-a-Student" among QEP's finances. Both are
#  VIRTUAL WST: no real-money rail is touched here and none may be, which is the Owner's standing constraint.
#
#  WHAT NEITHER CHANNEL DOES, and both say so in their own response:
#   · the Zakat channel does not rule on whether a donor's Zakat obligation is discharged. The charity share
#     is DESIGNATED Zakat-eligible by A.8; whether a given contribution discharges an obligation is a
#     religious ruling, which §11 forbids this platform from making. The donor is referred to their scholar.
#   · Sponsor-a-Student names no learner, because no mechanism matches a contribution to an individual
#     learner. Claiming a sponsored student would be the fabrication this whole plan exists to prevent.

class ContributionRequest(BaseModel):
    vsb_id: str = Field(..., min_length=1, max_length=64)
    amount_wst: float = Field(..., gt=0)
    donor_ref: str = ""


_A8_FINANCE_BASIS = ("vision A.8 (Owner-authored): QEP is 100% donation and waqf-backed, free at the point "
                     "of use for individuals, with Zakat-eligible funds and Sponsor-a-Student. Virtual WST "
                     "only - no real-money rail is touched by this channel.")


def _contribution_entity(vsb_id: str, user: dict | None = None) -> dict:
    """The entity a contribution is for, or an HTTP refusal. NEVER a ledger for an id nobody established.

    `read_strict` answers a missing ledger file with new empty books, so `VirtualLedger(<anything>)` succeeds
    and a channel that skipped this check would report a recorded donation against an entity that does not
    exist - and would leave a ledger file behind as evidence for it.
    """
    #  the SAME pattern this file's W439 choke point uses, because vsb_id is interpolated into a ledger path
    #  exactly as uid was into a store path. Not _safe_uid itself: its refusal names `uid`, and a refusal
    #  naming a field the caller never sent cannot be acted on by the caller who hit it.
    if not _UID_RE.fullmatch(vsb_id or ""):
        raise HTTPException(status_code=400, detail={
            "message": "vsb_id must match [A-Za-z0-9_-]{1,64}; it is interpolated into a ledger path, so a "
                       "path segment is refused. Nothing was recorded.",
            "vsb_id": vsb_id})
    safe = vsb_id
    rec = None
    try:
        from agentic_core.economy.living_vsbs import _load as _load_living
        rec = (_load_living() or {}).get(safe)
    except Exception as err:                        # the roster being unreadable is not "no such entity"
        raise HTTPException(status_code=503, detail={
            "message": f"the living roster could not be read, so it is not known whether {safe} exists; "
                       f"nothing was recorded",
            "error": f"{type(err).__name__}: {err}"})
    if rec is None:
        try:
            from agentic_core.api.vsb import _load_vsb
            rec = _load_vsb(safe)
        except Exception:
            rec = None
    _missing = {"message": f"no entity {safe} is on the living roster or in the VSB store, so a contribution "
                           f"cannot be recorded against its books. Nothing was written.",
                "vsb_id": safe}
    if not rec:
        raise HTTPException(status_code=404, detail=_missing)
    #  W622 (FU-512, M1 v9 R1.0) — A QEP CHANNEL CREDITS ONLY A QEP ENTITY. This checked only that the entity
    #  existed, so a Zakat or Sponsor-a-Student gift could be posted to any entity, and the response then told
    #  the donor "no owner share at all" and "A.8: owner 0%" about one whose own waterfall paid its owner 20%.
    #  A.8's claims are true of the qep_waqf_trust form and of nothing else, so another form is refused, with
    #  the owner share its own template carries, rather than credited under A.8's description.
    _etype = rec.get("entity_type") or (rec.get("economy") or {}).get("entity_type")
    #  W1075 - another person's entity that is no QEP entity is answered as one that does not exist: its form and its
    #  owner's share were said to any caller. A QEP entity takes a gift and shows its donor statement to anyone (A.8's
    #  transparent donor view), so it is not hidden.
    if _etype != "qep_waqf_trust":
        from agentic_core.api.vsb import names_anothers_entity
        if names_anothers_entity(safe, user):
            raise HTTPException(status_code=404, detail=_missing)
        try:
            from agentic_core.economy.entities import get_template
            _owner = (get_template(_etype or "").get("waterfall") or {}).get("owner")
        except Exception:
            _owner = None
        raise HTTPException(status_code=422, detail={
            "message": (f"{safe} is not a QEP entity (its form is {_etype or 'not recorded'}"
                        + (f", whose waterfall pays its owner {round(_owner * 100)}%" if isinstance(_owner, (int, float)) else "")
                        + "), so A.8's Zakat and Sponsor-a-Student terms - no owner share, Zakat-designated "
                          "charity funds - do not describe it. Nothing was recorded."),
            "vsb_id": safe, "entity_type": _etype})
    return {"vsb_id": safe, "record": rec}


def _record_contribution(vsb_id: str, amount_wst: float, channel: str, donor_ref: str = "",
                         user: dict | None = None) -> dict:
    """Book a gift in QEP's own ledger, to the channel's purpose (G56, G70), and answer what was recorded.

    This file's own W439 note records the defect this avoids: "every award fell to a fallback claiming
    'recorded' while persisting nothing": the answer is what qep_trust.give wrote under its lock.
    """
    #  merged round G56 (W1921, P6.11 clauses 1, 4 and 5) - A GIFT TO QEP'S TRUST is booked to this channel's purpose in
    #  QEP's OWN ledger (agentic_core/economy/qep_trust.py), never in a Workstation ledger; held (H18), virtual WST only.
    #  merged round G70 (FU-2920, P6.11; the Owner's standing-rule call of 2026-12-19) - A NEW GIFT TO AN ENTITY OF QEP'S
    #  FORM (_contribution_entity admits qep_waqf_trust alone, refusing any other form as W622 did) IS REDIRECTED INTO
    #  QEP'S TRUST the same way, never posted in the entity's Workstation books; the entity's existing virtual balance
    #  stays where it is (FU-2921's approved grants and charges are what move money between the books).
    from agentic_core.config import StoreUnavailable
    from agentic_core.economy import qep_trust as _qt
    redirected = None
    if str(vsb_id) != _qt.TRUST_ID:
        redirected = _contribution_entity(vsb_id, user)["vsb_id"]
    _qt.require_giving_open(user)
    try:
        return _qt.give(channel, amount_wst, user, redirected_from=redirected)
    except (_qt.TrustRefused, StoreUnavailable) as err:
        raise _qt.http(err) from None


@router.post("/contribute/zakat", dependencies=_ASKS)
async def contribute_zakat(req: ContributionRequest, user: dict | None = Depends(get_current_user)):
    """A Zakat-eligible contribution to a QEP entity. THIS PLATFORM RULES ON NOTHING.

    A.8 designates QEP's charity funds Zakat-eligible. Whether a particular contribution discharges a
    particular donor's Zakat obligation is a religious ruling - §11 forbids this platform from making one,
    so the response states the designation, refuses the ruling, and refers the donor to their own scholar.
    """
    out = _record_contribution(req.vsb_id, req.amount_wst, "zakat", req.donor_ref, user=user)
    out["zakat_basis"] = (
        "A.8 DESIGNATED this entity's charity funds Zakat-eligible. This platform does NOT rule on whether "
        "your Zakat obligation is discharged by this contribution: that is a religious ruling and no AI here "
        "makes one. Ask your own scholar, who can weigh your circumstances and the eligibility of the "
        "recipient. A designated fund and a discharged obligation are different facts.")
    out["rules_on"] = []
    return out


@router.post("/contribute/sponsor-a-student", dependencies=_ASKS)
async def contribute_sponsor_a_student(req: ContributionRequest, user: dict | None = Depends(get_current_user)):
    """Sponsor-a-Student (A.8). NO LEARNER IS NAMED, because nothing here matches one.

    A.8 names Sponsor-a-Student as a channel. Reporting a sponsored learner would require a matching
    mechanism, and none exists - so this says what the contribution DOES fund (the entity's books, which its
    waterfall distributes to the user_projects and charity shares) and does not claim a student.
    """
    out = _record_contribution(req.vsb_id, req.amount_wst, "sponsor_a_student", req.donor_ref, user=user)
    out["student_matched"] = None
    out["sponsorship_basis"] = (
        "NO LEARNER IS NAMED OR MATCHED to this contribution: no mechanism exists in this platform that "
        "pairs a donation with an individual learner, and reporting one would be a claim with nothing behind "
        "it. What this contribution does is fund the entity itself, whose waterfall directs the largest "
        "shares to learner projects and charity, with no owner share at all. Because QEP is free at the "
        "point of use, no learner is waiting on a sponsor to be able to study.")
    #  G56 review 2 (W1921 clauses 4-5) - a gift to QEP's trust funds no entity and runs through no waterfall: it is
    #  held in QEP's own ledger for Sponsor-a-Student and spent on that purpose alone, a person approving each spend
    if out.get("trust_id") == "qep-trust":
        out["sponsorship_basis"] = (
            "NO LEARNER IS NAMED OR MATCHED to this contribution: no mechanism exists in this platform that pairs a "
            "donation with an individual learner. It is held in QEP's own ledger for Sponsor-a-Student and spent on "
            "that purpose alone, a person approving each spend; it funds no Workstation entity and no waterfall. "
            "Because QEP is free at the point of use, no learner is waiting on a sponsor to be able to study.")
    return out


@router.get("/contribute/statement/{vsb_id}", dependencies=_ASKS)
async def contribution_statement(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """A.8's transparent donor view: what came in by channel, and how the waterfall allocates it.

    Reads the entity's OWN books and its OWN template. The allocation is what the waterfall WOULD direct;
    the entity's cycle is what actually distributes, so the two are reported separately rather than one
    presented as the other.
    """
    #  merged round G56 (W1921) - QEP's trust: the caller's own gifts, by purpose, read from QEP's own ledger (H18)
    from agentic_core.config import StoreUnavailable
    from agentic_core.economy import qep_trust as _qt
    if str(vsb_id) == _qt.TRUST_ID:
        _qt.require_giving_open(user)
        try:
            return _qt.mine(user)
        except (_qt.TrustRefused, StoreUnavailable) as err:
            raise _qt.http(err) from None
    ent = _contribution_entity(vsb_id, user)
    safe = ent["vsb_id"]
    from agentic_core.economy.ledger import VirtualLedger
    led = VirtualLedger(safe)
    if led.load_error:
        raise HTTPException(status_code=503, detail={
            "message": f"{safe}'s ledger could not be read, so no donor statement can be produced. An "
                       f"unreadable ledger is not an empty one and zero would be a false figure.",
            "load_error": led.load_error})
    #  READ THE POSTINGS, NOT THE LEGACY ENTRIES. `record()` writes an entry carrying ts/account/kind/amount/
    #  memo/balance_after and NO SOURCE - the source tag goes on the balanced POSTING it makes. A statement
    #  built from `entries` would therefore find no channel tag anywhere and report 0.00 for both channels
    #  while the money sat in the books: a donor statement that is silently empty rather than honestly zero.
    split = led.postings_by_source()
    _qep_rows = [r for r in split.get("by_source", []) if str(r.get("source", "")).startswith("qep_")]
    by_channel = {str(r["source"])[4:]: r["total_wst"] for r in _qep_rows}
    _counts = {str(r["source"])[4:]: r["count"] for r in _qep_rows}
    etype = ((ent["record"] or {}).get("economy") or {}).get("entity_type") or \
        (ent["record"] or {}).get("entity_type") or ""
    from agentic_core.economy.entities import ENTITY_TEMPLATES, get_template
    tmpl = get_template(etype)
    total = round(sum(by_channel.values()), 2)
    return {
        "vsb_id": safe,
        "contributions_by_channel_wst": by_channel,
        "contributions_by_channel_count": _counts,
        "contributions_total_wst": total,
        "contributions_count": sum(_counts.values()),
        "revenue_balance_wst": led.balances().get("revenue"),
        #  an undeclared tag is NOT folded into a channel: it would attribute money to a channel on the
        #  strength of a prefix nobody declared, which is what `unknown_sources` exists to prevent
        "undeclared_channel_tags": [s for s in split.get("unknown_sources", [])
                                    if str(s).startswith("qep_")],
        "untagged_postings": split.get("not_stated"),
        "waterfall": dict(tmpl.get("waterfall") or {}),
        "would_allocate_wst": {k: round(total * float(v), 2) for k, v in (tmpl.get("waterfall") or {}).items()},
        "entity_type": etype,
        "template_name": tmpl.get("name"),
        "template_is_a_fallback": bool(etype) and etype not in ENTITY_TEMPLATES,
        "allocation_basis": ("would_allocate_wst is what this entity's waterfall WOULD direct for the total "
                            "contributed; it is not a record of distributions made. Only an economic cycle "
                            "distributes, and a cycle run before some of these contributions arrived "
                            "distributed less. The two are reported separately rather than one presented as "
                            "the other."),
        "template_basis": ("get_template() returns the DEFAULT template for an unrecognised entity_type, so "
                           "template_is_a_fallback says whether this waterfall is the entity's own or the "
                           "generic one standing in for it - a silent fallback would otherwise show the "
                           "wrong figures under the right name."),
        "a8_basis": _A8_FINANCE_BASIS,
    }
