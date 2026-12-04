"""THE LEARNER'S OWN PORTION PLAN, AS A FILE: EXPORT AND IMPORT (W1908; P6.4 clause 3).

EXPORT: the portions the learner set on the plan's three tracks (memorization/practice.py TRACKS), each its track,
unit, start, end and the date it was set, in one JSON file of this platform's own shape (FORMAT, VERSION). Who set a
portion is not in the file: the teacher label is hidden (W1727), so a file never claims one.
IMPORT: such a file, read whole and bounded (MOST_BYTES, at most one portion for each track); every portion is checked
by memorization/practice.validate_portion (and an ayah range's ends against the surah's ayah count) and the file is
refused whole, with each problem, if one fails. A field the plan does not have is DROPPED and REPORTED by its name
(its value is neither kept nor said back): a teacher's, a circle's or a set-by field among them, whatever it says
(decision 5: an imported plan never asserts that a teacher set it). What is kept is marked "imported by you".
The kept copy is the learner's own: qep_plan_imports/<the learner's key>.json, one per learner (an import replaces the
last); kept only once the learner's opt-in stands (W1729); in the learner's export and removed by the learner's delete
(religious_domain/api.py learner_export, learner_delete); a review account's copy carries the review mark (W1950).
Nothing here proposes a portion: the platform sets none of its own.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import re
import time
from typing import Any, Dict, List, Tuple

FORMAT = "qep-portion-plan"
VERSION = 1
MOST_BYTES = 16 * 1024             # the most a plan file may be: three portions need well under 1 KB
IMPORTED_SAID = "imported by you"
IMPORTED_BASIS = ("this plan was imported by you from a file; whoever wrote the file, this platform keeps it as yours "
                  "and says no one else set it")
PORTION_KEYS = ("track", "unit", "start", "end", "set_at")
FILE_KEYS = ("format", "version", "exported_at", "portions", "said")
_TEACHERISH = re.compile(r"teach|taught|circle|halaq|ustadh|ustaz|shaykh|sheikh|imam|class|set_?by|tutor|mentor|school",
                         re.I)
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}:\d{2}Z)?")
DROPPED_TEACHER = ("a teacher's or circle's field is never kept from a file: an imported plan is yours, imported by "
                   "you, and never says a teacher or circle set it")
DROPPED_OTHER = "not a field of a portion plan, so it was not kept"
EXPORT_SAID = ("your own portion plan: the portions you set on the three tracks, with the day each was set. Who set a "
               "portion is not in the file.")


def _dir():
    from agentic_core.config import data_path
    d = data_path("qep_plan_imports")
    d.mkdir(parents=True, exist_ok=True)
    return d


def path_for(key: str):
    """The kept copy of this learner's imported plan (the key is the record's own, already checked)."""
    return _dir() / f"{key}.json"


def export_file(record: Any) -> Dict[str, Any]:
    """The learner's own plan as a file: one portion per track they set, nothing else."""
    from agentic_core.religious_domain.memorization.practice import TRACKS
    portions = (record or {}).get("portions") if isinstance((record or {}).get("portions"), dict) else {}
    out = []
    for t in TRACKS:
        p = portions.get(t)
        if isinstance(p, dict):
            out.append({"track": t, "unit": p.get("unit"), "start": p.get("start"), "end": p.get("end"),
                        "set_at": p.get("set_at")})
    return {"format": FORMAT, "version": VERSION, "exported_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "portions": out, "said": EXPORT_SAID}


#  review 1 (W1908): a dropped field is said back by its name only when the name is a plain word (a key such as
#  "Taught by <a person>" carries a person's name in the key itself); a teacher's or circle's field only by one of the
#  plain words below, else as "a teacher's or circle's field". Neither is ever said back with what the file wrote.
#  review 2 (W1908): a plain identifier can itself be a person's name ("taughtByZaid", "AhmadHassan"), so a field is
#  said back, and kept among the dropped names, ONLY when its name is one of the fixed words below (the teacher's and
#  circle's words, and the common words a plan file of another tool carries); any other name is said as
#  "(a field this plan does not have)" and never kept or echoed.
_KNOWN_WORDS = re.compile(r"(id|name|title|notes?|comment|description|created(_?at)?|updated(_?at)?|owner|user(_?id)?|"
                          r"uid|author|source|app|tool|language|locale|schema|type|kind|days?|weeks?|goal|target|"
                          r"status|order|index|label|tags?|surah|ayah|page|juz|reciter|riwayah)", re.I)
_TEACHER_WORDS = re.compile(r"(set_?by|teacher(_?name|_?id)?|circle(_?name|_?id)?|halaqa(h)?|ustadh|ustaz|shaykh|"
                            r"sheikh|imam|class(_?name)?|tutor|mentor|school)", re.I)
TEACHER_FIELD = "(a teacher's or circle's field)"
OTHER_FIELD = "(a field this plan does not have)"
#  review 2: an ayah range's end as this platform writes it (ASCII digits, no sign, space or leading zero once kept);
#  validate_portion's int() also takes padding, a sign and other scripts' digits, which are refused here
_AYAH_REF = re.compile(r"([0-9]{1,3}):([0-9]{1,3})", re.ASCII)


def _name(k: Any) -> str:
    k = str(k)
    if _TEACHERISH.search(k):
        return k if _TEACHER_WORDS.fullmatch(k) else TEACHER_FIELD
    return k if _KNOWN_WORDS.fullmatch(k) else OTHER_FIELD


def _a_date(s: Any) -> bool:
    """review 2: set_at is kept only when it is a real day (or a real UTC moment) in the platform's own form."""
    if not (isinstance(s, str) and _DATE.fullmatch(s)):
        return False
    try:
        _dt.date.fromisoformat(s[:10])
        if len(s) > 10:
            _dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return False
    return True


def read_file(doc: Any, ayah_counts) -> Tuple[List[Dict[str, Any]], List[Dict[str, str]], List[str]]:
    """(portions kept, fields dropped, problems). Any problem refuses the whole file."""
    from agentic_core.religious_domain.memorization.practice import TRACKS, validate_portion
    problems: List[str] = []
    dropped: List[Dict[str, str]] = []

    def drop(at: str, key: Any):
        if len(dropped) < 20:
            dropped.append({"field": f"{at}{_name(key)}",
                            "why": DROPPED_TEACHER if _TEACHERISH.search(str(key)) else DROPPED_OTHER})

    if not isinstance(doc, dict):
        return [], [], ["the file is not a portion plan: it is not one JSON object"]
    if doc.get("format") != FORMAT or type(doc.get("version")) is not int or doc.get("version") != VERSION:
        problems.append(f"the file is not a portion plan of this platform (format {FORMAT!r}, version {VERSION})")
    for k in doc:
        if k not in FILE_KEYS:
            drop("", k)
    raw = doc.get("portions")
    if not isinstance(raw, list) or not raw:
        problems.append("the file holds no portions")
        raw = []
    if len(raw) > len(TRACKS):
        problems.append(f"the file holds {len(raw)} portions: a plan has at most one for each of the "
                        f"{len(TRACKS)} tracks")
        raw = []
    kept, seen = [], set()
    for i, p in enumerate(raw):
        if not isinstance(p, dict):
            problems.append(f"portion {i + 1} is not an object")
            continue
        for k in p:
            if k not in PORTION_KEYS:
                drop(f"portions[{i}].", k)
        track, unit, start, end = p.get("track"), p.get("unit"), p.get("start"), p.get("end")
        if not all(v is None or isinstance(v, (str, int)) and not isinstance(v, bool) for v in (track, unit, start, end)):
            problems.append(f"portion {i + 1}: its track, unit, start and end are each a word or a number")  # review 1
            continue
        if track in seen and track in TRACKS:          # review 1: a track is said back only when it is one of the three
            problems.append(f"portion {i + 1}: a second portion for the track {track!r}")
        seen.add(track)
        checked = validate_portion(track, unit, start, end)
        problems += [f"portion {i + 1}: {x}" for x in checked["problems"]]
        if checked["ok"] and unit == "ayah_range":
            canon = []
            for which, ref in (("start", start), ("end", end)):
                m = _AYAH_REF.fullmatch(ref) if isinstance(ref, str) else None
                if not m:                       # review 2: never a padded, signed or other-script form, kept or said
                    problems.append(f"portion {i + 1}: its {which} is not written 'surah:ayah' in plain digits")
                    continue
                s, a = int(m.group(1)), int(m.group(2))
                canon.append(f"{s}:{a}")
                if not 1 <= a <= ayah_counts[s]:
                    problems.append(f"portion {i + 1}: {s}:{a} names no verse (surah {s} has {ayah_counts[s]} ayaat)")
            if len(canon) == 2:
                start, end = canon
        entry = {"track": track, "unit": unit, "start": start, "end": end}
        set_at = p.get("set_at")
        if _a_date(set_at):
            entry["set_at"] = set_at
        elif set_at is not None:
            dropped.append({"field": f"portions[{i}].set_at", "why": "not a date, so it was not kept"})
        kept.append(entry)
    return kept, dropped, problems


def read_bounded(body: bytes) -> Any:
    """The file's JSON, or a ValueError with the reason (the route has already bounded the bytes)."""
    try:
        return json.loads(body.decode("utf-8"))
    except (ValueError, RecursionError):    # review 2: also a number too long to read; Python's words never said back
        raise ValueError("the file is not JSON text")


def kept_record(key: str, owner: Any, portions, dropped) -> Dict[str, Any]:
    rec = {"uid": key, "imported_by": "you", "imported_said": IMPORTED_SAID, "imported_basis": IMPORTED_BASIS,
           "imported_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "format": FORMAT, "version": VERSION,
           "portions": portions, "dropped": [d["field"] for d in dropped]}
    if isinstance(owner, str) and owner:
        rec["owner_id"] = owner
    return rec


UNREAD = ("your imported plan is kept but could not be read whole, so it is not shown; deleting your record removes "
          "it, and a new import replaces it")


def load(key: str):
    """The kept copy, or None. Review 2: a copy not read whole is said (never a 500 that would stop the learner's whole
    export), and nothing of it is shown."""
    p = path_for(key)
    if not p.exists():
        return None
    try:
        rec = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"unreadable": True, "said": UNREAD}
    return rec if isinstance(rec, dict) else {"unreadable": True, "said": UNREAD}


def key_for(name: str) -> str:
    """The learner's key for an account's name, as religious_domain/api.py _learner_key derives it with sign-in on (the
    guard holds the two equal): the name itself when it is a store-safe id, else a key derived from it."""
    from agentic_core.religious_domain import api as _q
    own = str(name)
    return own if _q._UID_RE.fullmatch(own) else "u-" + hashlib.sha256(own.encode("utf-8")).hexdigest()[:24]


def erase_person(name: str) -> int:
    """Review 2 (W1908) - agentic_core.retention.erase's eraser for this store: the person's kept imported plan (by
    their key) and any copy of it set aside, and any kept plan whose owner_id is their name. Returns how many files
    were removed; says nothing of the name."""
    from agentic_core.config import store_lock
    d = _dir()                          # the store's one writer names its place (the retention walk reads _dir)
    n = 0
    path = d / f"{key_for(name)}.json"
    with store_lock(path):
        for p in [path, *sorted(d.glob(f"{path.stem}.corrupt-*.json"))]:
            if p.exists():
                p.unlink()
                n += 1
    for p in sorted(d.glob("*.json")):
        try:
            owner = json.loads(p.read_text(encoding="utf-8")).get("owner_id")
        except (OSError, ValueError, AttributeError):
            continue
        if owner == name:
            with store_lock(p):
                if p.exists():
                    p.unlink()
                    n += 1
    return n
