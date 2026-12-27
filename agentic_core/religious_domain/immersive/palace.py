"""THE MEMORY PALACE (W1918; P6.9 clause 4; hold H16): a private scene of fixed rooms and loci where a learner places
the passages they memorise, and a walk through it in order. A memory aid, not a hifz certification.

THE PLACES are fixed (ROOMS: three rooms of four loci each, walked in this order); a locus is named by its id (the
id-census's locus_id, a CATALOGUE published alike to every learner the hold opens for).
A PLACEMENT is ids only: a surah number and an ayah range within it (at most MOST_AYAAT ayaat), at one locus. The body is
read whole and bounded; any other field, any text, and any Arabic in it is refused whole and nothing is kept (the body
is never said back). The verse shown is fetched verbatim from the verified dataset by its id (W1956's pinned dataset,
agentic_core/ai/quran_arabic_gate.dataset), with the sha256 of its bytes; with no dataset pinned, no Arabic is shown
and the answer says so. Nothing here composes, corrects or completes a verse.
PRIVATE: one palace per learner, kept in immersive/palaces.json under the learner's key (as religious_domain/api.py
derives it with sign-in on: the username, or a key derived from it) with its owner_id; kept only once the learner's
religious-data opt-in stands (W1729); a review account's palace carries the review mark (W1950). Every route answers a
palace id that is not the caller's exactly as an id that names no palace (404, the same body: W324). The palace is in
the learner's export (GET /api/v1/qep/learner/{uid}/export) and is removed whole by the learner's delete and by the
account erasure (agentic_core.retention.erase). Nothing in it is a score, a mark or a result.
"""
from __future__ import annotations

import hashlib
import json
import time
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request

from agentic_core.auth.core import get_current_user
from agentic_core.religious_domain import composed_text as _ct
from agentic_core.religious_domain import roles as _roles
from agentic_core.religious_domain.immersive import articulation as _art

NOT_A_CERTIFICATION = "a memory aid, not a hifz certification"
MOST_AYAAT = 20
MOST_BYTES = 2048
ROOMS = (
    {"id": "hall", "name": "the entrance hall", "flat": {"x": 20, "y": 20, "w": 50, "h": 120}, "loci": (
        ("hall-door", "the front door", (35, 120)), ("hall-bench", "the bench", (55, 95)),
        ("hall-lamp", "the hanging lamp", (40, 65)), ("hall-window", "the tall window", (55, 35)))},
    {"id": "study", "name": "the study", "flat": {"x": 75, "y": 20, "w": 50, "h": 120}, "loci": (
        ("study-desk", "the desk", (90, 35)), ("study-shelf", "the bookshelf", (110, 65)),
        ("study-chair", "the reading chair", (90, 95)), ("study-clock", "the clock", (110, 120)))},
    {"id": "garden", "name": "the garden", "flat": {"x": 130, "y": 20, "w": 50, "h": 120}, "loci": (
        ("garden-gate", "the garden gate", (145, 120)), ("garden-fountain", "the fountain", (165, 95)),
        ("garden-tree", "the old tree", (145, 65)), ("garden-seat", "the stone seat", (165, 35)))},
)
NO_PALACE = "No memory palace with this id."
NO_LOCUS = "No place in the memory palace with this id."
SIGN_IN = ("A memory palace is a signed-in learner's own: with sign-in off there is no one whose palace it would be, "
           "so none is kept.")
IDS_ONLY = ("Nothing was kept: a placement names a passage by its numbers only (surah, ayah_from, ayah_to, each a "
            "whole number); no text, and no other field, is taken.")
NO_DATASET_SAID = ("no licensed dataset is pinned in the platform yet, so the verse's Arabic is not shown: it is shown "
                   "only as the verified dataset's bytes at its id")
NOT_AS_PINNED_SAID = ("the file of the text kept with this platform did not pass its check, so nothing of it is shown")
#  G187 review 1 - a release of H16 (scenes, letters, the palace) is not a scholar's word on this file: past the hold's own
#  readers the places and numbers open and the words do not
TEXT_HELD_SAID = "the Arabic is here but is not shown until a scholar has confirmed this text"
_ARABIC = _ct.VOICE_ARABIC_RE         # the Arabic blocks, presentation forms and digits (W1826's ranges)
_FIELDS = ("surah", "ayah_from", "ayah_to")
_ASKS = [Depends(get_current_user)]
router = APIRouter(prefix="/palace", tags=["qep"], route_class=_roles.RoledRoute)


def loci() -> List[Dict[str, Any]]:
    """Every locus in walk order: its id, name, room and the room's name, and where it is in the flat plan."""
    out = []
    for room in ROOMS:
        for lid, name, (x, y) in room["loci"]:
            out.append({"locus_id": lid, "name": name, "room": room["id"], "room_name": room["name"],
                        "flat": {"x": x, "y": y}, "at": [round((x - 100) / 20, 2), 0.0, round((y - 80) / 20, 2)]})
    return out


def rooms() -> List[Dict[str, Any]]:
    return [{"id": r["id"], "name": r["name"], "flat": r["flat"]} for r in ROOMS]


def _path():
    from agentic_core.config import data_path
    p = data_path("immersive", "palaces.json")
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def _load() -> Dict[str, Any]:
    p = _path()
    if not p.exists():
        return {"palaces": {}}
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise HTTPException(status_code=503, detail="The memory palaces' store could not be read whole; nothing was "
                                                    "changed.")
    if not isinstance(d, dict) or not isinstance(d.get("palaces"), dict):
        raise HTTPException(status_code=503, detail="The memory palaces' store could not be read whole; nothing was "
                                                    "changed.")
    return d


def _save(d: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    atomic_write_json(_path(), d)


def key_for(name: str) -> str:
    """The learner's key for an account's name, as religious_domain/api.py _learner_key derives it with sign-in on."""
    from agentic_core.religious_domain import api as _q
    own = str(name)
    return own if _q._UID_RE.fullmatch(own) else "u-" + hashlib.sha256(own.encode("utf-8")).hexdigest()[:24]


def _hold_reader(who) -> bool:
    """The hold's own readers (H16), asked in this one place: whether or not the hold is released to the public."""
    from agentic_core import holds as _holds
    return _holds.is_open("H16", who)


def opened(user) -> bool:
    """The hold's decision (H16) for the account signed in: a review account's, never a child's."""
    from agentic_core import holds as _holds
    from agentic_core.auth import core as _core
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    if who is None or isinstance(who.get("child"), dict) or _core.is_child_account(who):
        return False
    return _holds.released("H16") or _hold_reader(who)


def text_for(who) -> bool:
    """G187 review 1 - whether the file's words may be in this person's answer (opened() has been asked): until a scholar has
    confirmed the file, the hold's own readers only, so a release of H16 to the public does not carry the text with it."""
    from agentic_core.religious_domain import pinned_text as _pt        # G184 - the one record of a scholar's confirmation
    return _hold_reader(who) or _pt.confirmation() is not None


def _caller(user) -> str:
    """The signed-in learner's key, or a refusal: held (423; a child's account 403), or sign-in off (409)."""
    from agentic_core.religious_domain import api as _q
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    _art.refuse_unless_open(who)
    if not opened(who):
        raise HTTPException(status_code=423, detail=_art.HELD_SAID)
    if not ((_q._auth_on() or (who or {}).get("sign_in_off")) and who is not None and who.get("username")):
        raise HTTPException(status_code=409, detail=SIGN_IN)
    return key_for(str(who["username"]))


def _own(d: Dict[str, Any], key: str, palace_id: str) -> Dict[str, Any]:
    """The caller's palace by its id; another person's id and an id naming none are answered alike (404)."""
    rec = d["palaces"].get(key)
    if not isinstance(rec, dict) or rec.get("palace_id") != palace_id:
        raise HTTPException(status_code=404, detail=NO_PALACE)
    return rec


def verses(surah: int, first: int, last: int, data=None, missing: Optional[str] = None) -> List[Dict[str, Any]]:
    """Each verse of the range in the verified dataset's own bytes at its id, or None with the reason."""
    from agentic_core.ai import quran_arabic_gate as _qag
    from agentic_core.religious_domain import api as _q
    data = _qag.dataset() if data is None else data
    if not data and missing is None:             # review 1: a pinned file that is not as pinned is not said as "none is pinned"
        missing = NOT_AS_PINNED_SAID if _qag.tracked_pins() else NO_DATASET_SAID
    out, said = [], _qag.edition_said() if data else {}
    for a in range(first, last + 1):
        text = data.get((surah, a)) if isinstance(data, dict) else None
        #  G187 - the file writes the Basmala at the head of this verse 1: how it is named is a scholar's to say
        opens = bool(text) and _qag.opening_words(data, surah, a) > 0
        text = None if opens else text
        out.append({"ref": f"{surah}:{a}", "passage_id": _q._pid(surah, a), "text_arabic": text,
                    "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest() if text else None,
                    "said": ("the pinned file's bytes at this verse's id" if text else _qag.OPENING if opens else missing or NO_DATASET_SAID),
                    "not_confirmed": said.get("not_confirmed") if text else None,
                    "confirmed": said.get("confirmed") if text else None})
    return out


def walk(rec: Optional[Dict[str, Any]], with_verses: bool = True, text: bool = True) -> List[Dict[str, Any]]:
    """The loci in walk order, each with its passage (or none), and the passage's verses from the dataset."""
    from agentic_core.ai import quran_arabic_gate as _qag
    placed = (rec or {}).get("placements") or {}
    data = _qag.dataset() if with_verses and placed and text else None
    out = []
    for i, lo in enumerate(loci(), start=1):
        p = placed.get(lo["locus_id"])
        step = {"step": i, **lo, "passage": None}
        if isinstance(p, dict):
            step["passage"] = {k: p[k] for k in _FIELDS}
            step["passage"]["said"] = (f"surah {p['surah']}, ayah {p['ayah_from']}" if p["ayah_from"] == p["ayah_to"]
                                       else f"surah {p['surah']}, ayaat {p['ayah_from']} to {p['ayah_to']}")
            if with_verses:
                step["verses"] = verses(p["surah"], p["ayah_from"], p["ayah_to"], data if data is not None else {},
                                         None if text else TEXT_HELD_SAID)
        out.append(step)
    return out


def _answer(rec: Optional[Dict[str, Any]], who) -> Dict[str, Any]:
    from agentic_core.ai import quran_arabic_gate as _qag
    steps = walk(rec, text=text_for(who))
    #  G187 review 2 - the file's notice asks for its source, its notice and a link wherever its text is shown
    shown = any(v["text_arabic"] for s in steps for v in s.get("verses") or [])
    return {"palace": None if rec is None else {"palace_id": rec["palace_id"], "made_at": rec.get("made_at")},
            "rooms": rooms(), "walk": steps, "source": _qag.source_said() if shown else None, "said": NOT_A_CERTIFICATION,
            "basis": ("your own palace, private to you: the places are fixed, each passage is named by its numbers "
                      "and its verses are shown only in the pinned file's bytes; nothing here is a score")}


@router.get("", dependencies=_ASKS)
async def palace_own(user: dict | None = Depends(get_current_user)):
    """The caller's own palace (none until they make it), with the fixed rooms and loci and the walk."""
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    key = _caller(who)
    return _answer(_load()["palaces"].get(key), who)


@router.post("", dependencies=_ASKS)
async def palace_make(user: dict | None = Depends(get_current_user)):
    """Make the caller's palace (one per learner: their existing one is answered as it is), after their opt-in."""
    from agentic_core.auth import core as _core
    from agentic_core.config import store_lock
    from agentic_core.religious_domain import api as _q
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    key = _caller(who)
    _q._kept_only_after_opt_in(key, who, "your memory palace")                       # W1729
    with store_lock(_path()):
        d = _load()
        rec = d["palaces"].get(key)
        if not isinstance(rec, dict):
            rec = _core.review_mark({"palace_id": f"pal-{uuid.uuid4().hex[:16]}", "owner_id": str(who["username"]),
                                     "made_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "placements": {}})
            d["palaces"][key] = rec
            _save(d)
    return _answer(rec, who)


@router.get("/{palace_id}", dependencies=_ASKS)
async def palace_read(palace_id: str, user: dict | None = Depends(get_current_user)):
    """The caller's palace by its id, and its walk with each passage's verses from the dataset."""
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    key = _caller(who)
    return _answer(_own(_load(), key, palace_id), who)


def _placement(raw: bytes) -> Dict[str, int]:
    """A placement's body read whole: exactly surah, ayah_from and ayah_to, whole numbers in range; else 422."""
    from agentic_core.religious_domain import api as _q
    if len(raw) > MOST_BYTES:
        raise HTTPException(status_code=413, detail=IDS_ONLY)
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=422, detail=IDS_ONLY)
    if _ARABIC.search(text) or "\\u" in text:
        raise HTTPException(status_code=422, detail=IDS_ONLY)
    try:
        body = json.loads(text, parse_constant=lambda c: None)
    except ValueError:
        raise HTTPException(status_code=422, detail=IDS_ONLY)
    if not isinstance(body, dict) or sorted(body) != sorted(_FIELDS) or not all(
            type(body[k]) is int for k in _FIELDS):
        raise HTTPException(status_code=422, detail=IDS_ONLY)
    s, a, b = body["surah"], body["ayah_from"], body["ayah_to"]
    if not 1 <= s <= 114 or not 1 <= a <= b <= _q._AYAH_COUNTS[s]:
        raise HTTPException(status_code=422, detail=(f"Nothing was kept: surah {s} has no such ayah range" if
                                                     1 <= s <= 114 else "Nothing was kept: there is no such surah"))
    if b - a + 1 > MOST_AYAAT:
        raise HTTPException(status_code=422, detail=f"Nothing was kept: a place holds at most {MOST_AYAAT} ayaat.")
    return {"surah": s, "ayah_from": a, "ayah_to": b}


async def _bounded(request: Request) -> bytes:
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > MOST_BYTES:
            raise HTTPException(status_code=413, detail=IDS_ONLY)
    return body


@router.put("/{palace_id}/loci/{locus_id}", dependencies=_ASKS)
async def palace_place(palace_id: str, locus_id: str, request: Request,
                       user: dict | None = Depends(get_current_user)):
    """Place a passage (ids only) at one of the fixed loci of the caller's palace, replacing what was there."""
    from agentic_core.config import store_lock
    from agentic_core.religious_domain import api as _q
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    key = _caller(who)
    _own(_load(), key, palace_id)                     # whose palace first: another's id is answered as none
    if locus_id not in {x["locus_id"] for x in loci()}:
        raise HTTPException(status_code=404, detail=NO_LOCUS)
    placed = _placement(await _bounded(request))
    _q._kept_only_after_opt_in(key, who, "your memory palace")                       # W1729
    with store_lock(_path()):
        d = _load()
        rec = _own(d, key, palace_id)
        rec.setdefault("placements", {})[locus_id] = {**placed, "id": "pp-" + uuid.uuid4().hex[:16],      # G193: a delete is named by it
                                                      "placed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        _save(d)
    return _answer(rec, who)


@router.delete("/{palace_id}/loci/{locus_id}", dependencies=_ASKS)
async def palace_clear(palace_id: str, locus_id: str, user: dict | None = Depends(get_current_user)):
    """Clear one locus of the caller's palace (the palace and its other places stay)."""
    from agentic_core.config import store_lock
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    key = _caller(who)
    _own(_load(), key, palace_id)
    if locus_id not in {x["locus_id"] for x in loci()}:
        raise HTTPException(status_code=404, detail=NO_LOCUS)
    with store_lock(_path()):
        d = _load()
        rec = _own(d, key, palace_id)
        gone = (rec.get("placements") or {}).pop(locus_id, None)
        if gone is not None:
            _save(d)
    from agentic_core.auth import one_delete
    #  a place filled before a passage had an id is not journalled: a restored copy brings it back
    return {**_answer(rec, who), **({"journal": one_delete.journal("palace_place", gone["id"], who)}
                                    if isinstance(gone, dict) and gone.get("id") else {})}


# ── the learner's export, their delete and the account erasure ──────────────────────────────────────────────────

def export_of(key: str) -> Optional[Dict[str, Any]]:
    """The learner's palace whole, with its walk (the passages by id, no verse text: the export is their record)."""
    p = _path()
    if not p.exists():
        return None
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        rec = (d.get("palaces") or {}).get(key)
    except (OSError, ValueError, AttributeError):
        return {"unreadable": True, "said": "your memory palace is kept but could not be read whole"}
    if not isinstance(rec, dict):
        return None
    return {**rec, "walk": walk(rec, with_verses=False), "said": NOT_A_CERTIFICATION}


class Unreadable(Exception):
    """Review 1 (W1918) - the palaces' store could not be read whole, so nothing in it was removed."""


UNREADABLE_SAID = ("the memory palaces' store could not be read whole, so nothing in it was removed; it is kept as it "
                   "is until it can be read")


def _remove(match) -> int:
    """Remove every palace match(key, record) names. A store that cannot be read whole raises Unreadable (review 1:
    it used to answer 0, so a delete or an erasure said there was nothing while the person's palace stayed)."""
    from agentic_core.config import store_lock
    p = _path()
    with store_lock(p):
        if not p.exists():
            return 0
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise Unreadable(UNREADABLE_SAID) from None
        palaces = d.get("palaces") if isinstance(d, dict) else None
        if not isinstance(palaces, dict):
            raise Unreadable(UNREADABLE_SAID)
        gone = [k for k, rec in palaces.items() if match(k, rec)]
        for k in gone:
            del palaces[k]
        if gone:
            _save(d)
        return len(gone)


def delete_own(key: str) -> List[str]:
    """The learner's own delete: their palace whole. Says what it removed; a store not read whole is refused (503)."""
    try:
        return ["memory palace"] if _remove(lambda k, rec: k == key) else []
    except Unreadable:
        raise HTTPException(status_code=503, detail=f"Your memory palace was not removed: {UNREADABLE_SAID}.") from None


def replay_self_delete(key: str, at: str) -> int:
    """G81 - the learner's palace when it was made at or before their own delete (AT), taken out again after
    a restore; a palace made since stays. A store not read whole raises (the replay stops)."""
    return _remove(lambda k, rec: k == key and not (isinstance(rec, dict) and str(rec.get("made_at") or "") > at))


def erase_person(name: str) -> int:
    """agentic_core.retention.erase's eraser for this store: the person's palace (by their key, or its owner_id)."""
    key = key_for(name)
    return _remove(lambda k, rec: k == key or (isinstance(rec, dict) and rec.get("owner_id") == name))
