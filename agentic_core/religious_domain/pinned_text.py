"""G184 (P6.18, FU-3540) - THE UTHMANI TEXT FROM THE OWNER'S PINNED FILE, BEFORE ANY OTHER SOURCE AND WITH NO REQUEST.

The Owner chose one file of the Tanzil Project's text and puts it in the tree by hand (scripts/pin_quran_text.py), with its
SHA-256 in the licence row's dataset_pins (docs/SOURCES.json, ROW). While a file is pinned there, religious_domain/api.py
publisher_text() answers every request for the Uthmani edition (EDITION) from it, so every page that shows, practises or
searches that edition shows this one source. This module reads; it never writes, corrects, completes or composes.

- THE DIGEST IS READ AT EVERY LOAD. The file's bytes are hashed each time a text is asked for, through the Arabic gate's own
  reader (agentic_core/ai/quran_arabic_gate.pinned_bytes). A file that is missing or changed, a second pin, a licence row
  that is not current, or a file that does not hold each verse of the count once: nothing is served, and the reader is told
  why (NOT_SERVED). No kept copy and no request stands in for it: a reader would take one text for the other.
- AS THE FILE HAS IT. A verse is the file's own words. Where the file's line of a chapter's first verse opens with the
  words of 1:1, api.normalise_ayah_text shows them apart, cut between two words; where it does not, nothing is cut.
- WHAT THE FILE DOES NOT HOLD (a chapter's name, juz and page, the simple editions, a translation) is another source's: it
  comes from a copy already kept, and is said to be that source's, or it is said not to be here.
- WHO READS IT: until a scholar on the roster has confirmed this very file, only the people hold H23 (the study of the Qur'an's
  text) already opens for: the Owner and the install's own accounts it is delivered to for review, the review accounts, and
  the one person with sign-in off; never a child's account, never the public, never a production deployment with sign-in off
  (holds.is_open, H23's one check: no switch and no hold of its own; a release of H23 to the public does not open the text).
  Everybody else is told HELD (HELD_OTHER where another Arabic edition is asked for), and no kept copy, other edition or request stands in. verses() is the one door, and it asks
  opens() first.
- WHAT IS KEPT OF IT: while no scholar has confirmed the file, an answer that carries Arabic words or says that they are held is
  marked no-store (keep_nothing), so no browser and no offline copy (public/sw.js) keeps it for the next person there.
- WHO CONFIRMS IT: a scholar, on the scholar review's own record and route. `python -m
  agentic_core.religious_domain.scholar_texts submit` queues statement(), which names the file's digest; the approval opens
  the text only where it was entered at /decide, dated, on that exact statement, so another digest closes it again; and only
  while that scholar is on the roster and was not taken off it since: the platform's edition stands on a scholar who is
  answering for it now. One put back on the roster is asked again. Until
  then every answer that carries the text says so (NOT_CONFIRMED). Nothing is sold (economy/not_for_sale.py).
With no file pinned, pinned() is False and every page is as it was before this round.
"""
from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

EDITION = "quran-uthmani"
ROW = "tanzil-text-licence"
SOURCE = "the Tanzil Project's text, from the file kept with this platform"
NOT_CONFIRMED = "A scholar has yet to confirm this edition for this platform."
CONFIRMED = "A scholar confirmed this edition for this platform on {on}{footing}."
HELD = "The Arabic is here but is not shown until a scholar has confirmed this edition."
HELD_OTHER = "This edition of the Arabic is not shown: no scholar has been asked to confirm it for this platform."
REVIEW_KEY = "quran-edition:tanzil-uthmani"               # scholar_review.EDITION_PREFIX: decided only at /decide
SURFACE = "quran-edition"
#  G191 (W3535, FU-3621) - the scholar's other question, an item and a record of its own: how the carried font draws the signs
SIGNS_KEY = "quran-edition:signs-drawn"
FONT_ROW = "sil-scheherazade-new-licence"
FONT_NOT_SERVED = "the font file kept with this platform is not the one its row in docs/SOURCES.json names"
LOOK_AT = ("the sukun and the sign of a silent letter, 2:13; signs close together, 17:7, 30:10 and 53:31; the small meem, 47:4 "
           "and 7:46; pause signs, 2:282, 22:5 and 42:15")
NOT_SERVED = ("the file of the text kept with this platform did not pass its check, so nothing of it is shown and no other "
              "copy is shown in its place")
NO_NAME = "the file of the text holds no chapter names, and no copy of them is kept here, so the chapters are shown by number"
NAME_FROM = "the chapter's name is not from the file of the text: it is from a copy kept from alquran.cloud"
NAMES_FROM = "the chapters' names are not from the file of the text: they are from alquran.cloud"
NO_JUZ_PAGE = "the file of the text holds no juz or page numbers, and no copy of them is kept here for this verse"
JUZ_PAGE_FROM = "the juz and page are not from the file of the text: they are from a copy kept from alquran.cloud; "

_READ: Dict[str, Any] = {"pin": None, "verses": None}      # the last file read, by its digest: hashed again at every load


def _row() -> Dict[str, Any]:
    from agentic_core.religious_domain import passages
    return (passages.register_rows() or {}).get(ROW) or {}


def pinned() -> bool:
    """Whether a file is pinned (whatever became of the file since): then the edition has this source and no other."""
    return bool(_row().get("dataset_pins"))


def statement() -> Optional[str]:
    """What a scholar confirms: this one file, by its digest. None while no file, or more than one, is pinned."""
    pins = _row().get("dataset_pins")
    if not isinstance(pins, dict) or len(pins) != 1:
        return None
    ((path, digest),) = pins.items()
    return (f"The Tanzil Project's Uthmani text in the Hafs an Asim riwayah, as the file {path} of this platform holds it "
            f"(6,236 verses; SHA-256 {digest}), is the edition this platform may show its readers.")


def whole_file(user) -> Optional[Tuple[bytes, str]]:
    """G184 review 2 - (the pinned file's own bytes, its name) for the person who is to confirm it, or None: a scholar on the
    roster from the account that may decide it, who may not be one the text opens for yet (sign-up open), or a person it
    opens for. Raises LookupError with the reason when the file is not as pinned."""
    from agentic_core.ai import quran_arabic_gate as gate
    from agentic_core.auth.core import auth_enabled
    from agentic_core.religious_domain import lessons
    if not opens() and not (auth_enabled() and lessons.not_a_scholars_account(user) is None):
        return None
    pins = _row().get("dataset_pins")
    raw = gate.pinned_bytes(pins, gate.ROOT) if _file_verses() is not None else None
    if raw is None:
        raise LookupError(NOT_SERVED)
    return raw, next(iter(pins)).rsplit("/", 1)[-1]


def submit_for_review() -> Optional[Tuple[str, str]]:
    """The Owner's command (scholar_texts submit) - (key, state) of the statement queued for a scholar, or None with no file
    pinned. A file that fails its check is not queued. Approves nothing."""
    if not pinned():
        return None
    said = statement()
    if said is None or _file_verses() is None:
        return REVIEW_KEY, f"refused: {NOT_SERVED}"
    from agentic_core.api import scholar_review as _sr
    return REVIEW_KEY, str(_sr.submit_if_new(REVIEW_KEY, SURFACE, said, served_by="person",
                                             reference=f"{ROW}; {_row().get('page')}").get("state"))


def signs_statement() -> Optional[str]:
    """G191 - what a scholar is asked of the drawing: this font file, by its digest, with the form of the sukun the pages ask it
    for. The file is read as the pages serve it and as the tree holds it, whichever is here; None while neither is, or one is
    not the file the register row names. Another file is another statement, asked again."""
    import hashlib
    from agentic_core.ai import quran_arabic_gate as gate
    from agentic_core.religious_domain import passages
    font = ((passages.register_rows() or {}).get(FONT_ROW) or {}).get("font") or {}
    carried = font.get("carried")
    if not isinstance(carried, dict) or len(carried) != 1:
        return None
    ((path, digest),) = carried.items()
    kept = gate.ROOT / path
    built = (gate.ROOT / "apps/workstation-superapp/dist/assets").glob(f"{kept.stem}-*{kept.suffix}")
    here = [p for p in (kept, *sorted(built)) if p.is_file()]
    if not here or any(hashlib.sha256(p.read_bytes()).hexdigest() != digest for p in here):
        return None
    return (f"The letters and signs of the Qur'an's text are drawn rightly on this platform's pages by the font {font.get('name')} "
            f"{font.get('version')} (file SHA-256 {digest}), with the sukun open to the left. If the sukun should open down, or "
            f"any sign has the wrong shape or stands on the wrong letter, reject this and say which. Verses to look at: {LOOK_AT}.")


def submit_signs_for_review() -> Optional[Tuple[str, str]]:
    """The same command - (key, state) of the question on the drawing, or None where the register names no font. Approves
    nothing, and its answer opens no text."""
    from agentic_core.religious_domain import passages
    if FONT_ROW not in (passages.register_rows() or {}):
        return None
    said = signs_statement()
    if said is None:
        return SIGNS_KEY, f"refused: {FONT_NOT_SERVED}"
    from agentic_core.api import scholar_review as _sr
    return SIGNS_KEY, str(_sr.submit_if_new(SIGNS_KEY, SURFACE, said, served_by="person", reference=FONT_ROW).get("state"))


def confirmation() -> Optional[Dict[str, str]]:
    """The scholar's standing approval of THIS file's statement: {on, footing}, or None. Only one entered at /decide (by the
    scholar's own account, or attested by the Owner with sign-in off) on the text the scholar was shown."""
    from agentic_core.api import scholar_review as _sr
    said = statement()
    if said is None:
        return None
    try:
        body, state, _why = _sr.published_body(REVIEW_KEY, said)
        got = _sr.decision_of(REVIEW_KEY) or {}
        if state != _sr.APPROVED or body != said or not _sr.stands_on_seen_text(REVIEW_KEY, said):
            return None
        if not _still_on_the_roster(_sr, got):
            return None
    except Exception:                       # noqa: BLE001 - a review store not read whole confirms nothing
        return None
    on = str(got.get("reviewed_at") or "")[:10]
    if len(on) != 10:
        return None
    return {"on": on, "footing": f" ({got['attestation']})" if got.get("attestation") == _sr.ATTESTED else ""}


def _still_on_the_roster(_sr, decision: Dict[str, Any]) -> bool:
    """Whether the scholar of this decision is on the roster now, and was not taken off it since they decided (review 1: the
    text stayed open to everybody after its one scholar's role had ended). A retirement in the same second ends it too."""
    who, at = str(decision.get("reviewer_id") or ""), str(decision.get("reviewed_at") or "")
    if not isinstance(_sr.roster().get(who), dict):
        return False
    gone = _sr.retired().get(who) or []
    return isinstance(gone, list) and all(isinstance(g, dict) and "" < str(g.get("retired_at") or "") < at for g in gone)


def keep_nothing(response: Any, edition: str = EDITION) -> None:
    """Marks a route's answer as not to be kept by any browser or offline copy while no scholar has confirmed the file, and
    always for another Arabic edition, which no scholar was asked about."""
    if response is not None and pinned() and (edition != EDITION or confirmation() is None):
        response.headers["Cache-Control"] = "no-store"


def note() -> str:
    got = confirmation()
    return CONFIRMED.format(**got) if got else NOT_CONFIRMED


def opens() -> bool:
    """Whether the person this request is from may be shown the text: everyone once a scholar has confirmed this file; until
    then the people hold H23 opens for, read from the users store as the Arabic gate reads them. Fails closed."""
    return bool(confirmation()) or in_preview()


def held_other() -> bool:
    """Whether another Arabic edition (the simple ones) is not shown to this person: while a file is pinned, a scholar's word on
    it is no word on them (the coordinator, 2026-12-27). An edition opens on an approval of its own digest, and none is
    pinned or asked for, so only the preview's readers have them, whatever became of the file or its confirmation."""
    return pinned() and not in_preview()


def in_preview() -> bool:
    """Whether the hold's own readers include this person. Fails closed."""
    try:
        from agentic_core import holds as _holds, preview as _pv
        from agentic_core.api._ai_provenance import request_user
        from agentic_core.auth import core as _core
        from agentic_core.religious_domain import study_companion as _sc
        if _core.auth_enabled():
            name = request_user()
            who = _core._get_user(name) if name else None
            if not isinstance(who, dict):
                return False
            who = {**who, "username": who.get("username") or name}
        else:
            who = _pv.person()                    # None, or the made-up person the Owner's local preview looks as
        #  the hold's readers only: a release of H23 to the public is not a scholar's word on this file
        return not _sc._child(who) and bool(_holds.is_open("H23", who))
    except Exception:                       # noqa: BLE001 - a hold or a store that cannot be read opens nothing
        return False


def why() -> str:
    """Why verses() gives this person nothing, in one plain sentence's words."""
    return NOT_SERVED if _file_verses() is None else HELD


def held() -> bool:
    """Whether a file is pinned, is as pinned, and is not shown to this person."""
    return pinned() and not opens() and why() == HELD


def verses() -> Optional[Dict[Tuple[int, int], str]]:
    """{(chapter, verse): the file's own text} for a person it opens for; None for anybody else, and None when anything
    about the file is not as pinned (why() says which)."""
    return _file_verses() if opens() else None


def _file_verses() -> Optional[Dict[Tuple[int, int], str]]:
    """The file's verses, the digest read now; None when anything about the file is not as pinned."""
    from agentic_core.ai import quran_arabic_gate as gate
    from agentic_core.religious_domain import api
    row = _row()
    pins = row.get("dataset_pins")
    if not isinstance(pins, dict) or row.get("status") != "current":
        return None
    raw = gate.pinned_bytes(pins, gate.ROOT)               # None unless these bytes have the pin's digest, now
    if raw is None:
        return None
    (pin,) = pins.values()
    if _READ["pin"] != pin:
        got = gate.verses_of(raw)
        whole = {(s, a) for s in range(1, 115) for a in range(1, api._AYAH_COUNTS[s] + 1)}
        if got is None or set(got) != whole:
            return None
        _READ.update(pin=pin, verses=got)
    return _READ["verses"]


def answer(path: str) -> Optional[Dict[str, Any]]:
    """The file's answer to one of the publisher's own paths, in the publisher's shape with only what the file holds, or
    None when the file is not as pinned. The caller has read that the path asks for EDITION."""
    held = verses()
    if held is None:
        return None
    from agentic_core.religious_domain import api
    _, what, which, edition = path.split("/")
    if what == "surah":
        s = int(which)
        return {"data": {"number": s, "edition": {"identifier": edition}, "ayahs": [
            {"numberInSurah": a, "text": held[(s, a)]} for a in range(1, api._AYAH_COUNTS[s] + 1)]}}
    s, a = (int(x) for x in which.split(":"))
    return {"data": {"numberInSurah": a, "text": held[(s, a)], "surah": {"number": s}, "edition": {"identifier": edition}}}


def said() -> Dict[str, Any]:
    """What an answer from the file says of itself beside its credit: the source and its page, and who has not confirmed it."""
    row = _row()
    return {"source": SOURCE, "source_link": row.get("page"), "edition_confirmed": confirmation() is not None, "edition_note": note(),
            "licence": (f"the Tanzil Project's own terms: {'; '.join(row.get('permits') or ['not said'])}. The Arabic is the "
                        "file's own and never generated by this platform"),
            "provenance_basis": ("the Tanzil Project's Uthmani text, transmitted in the Hafs an Asim riwayah, read from the "
                                 "one file kept with this platform; the file's digest is checked each time it is read, and "
                                 "nothing was asked of anyone. This platform records which edition it shows; it does not "
                                 f"rule on which is authoritative. {note()}")}
