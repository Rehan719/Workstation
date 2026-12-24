"""THE QURAN PLATFORM'S LESSON RECORDS, BEFORE ANY LESSON HAS CONTENT (W1773, merged round M24; P5.17, FU-1932 and
FU-1936, the restart's later items d and h).

OWNER RULING 2026-11-22 (FU-1932's why, the recommendation accepted): the lesson schema may come before curriculum
content, with no content; the Owner names an author and chooses the texts to seek licences for, each a register row
before its track opens; one engagement may cover several tracks, provided each approval is entered under the named
person who gave it and that person is rostered for that track; every publishable lesson carries a versioned review
decision.

WHAT THIS MODULE HOLDS
- The schema (docs/QEP_LESSON_SCHEMA.json, read here and nowhere copied): a lesson record's fields, each with its type
  and rule, and the content fields this round refuses. validate() is the one check every write and every read asks.
- The tracks (the schema's "tracks", none yet): each names a row of the register of sources (docs/SOURCES.json) the
  Owner chose. A track is OPEN only while its row is held there with status current; a scholar is rostered on open
  tracks only (agentic_core/api/scholar_review.py, the roster's "tracks").
- The lesson store (qep_lessons.json): records and their versioned decisions, keyed by lesson id. Nothing in the
  tree writes a record: put_record() is for the Owner's named author once a track opens, and for tests on made-up
  records. No lesson is composed, drafted or approved by this platform.
- A decision (decide(), reached by POST /api/v1/scholar-review/decide with a key that begins "qep-lesson:") is
  accepted only from a scholar on the roster who is rostered for the lesson's track, and is entered under the
  roster's id, never a name. Each decision binds the record's version and its hash; an edit after it is a new
  version, which no earlier decision covers.
- approved_for(passage) is what a learner reads (GET /api/v1/qep/lessons?passage=): only records that validate whole,
  are publishable at their current version by a scholar still rostered for that track. HOLD H09
  (docs/HOLDS_REGISTER.json) opens the drafts about the same verse to the Owner's review accounts, each marked
  "draft, not approved by a scholar"; everyone else reads approved lessons only.

WHAT IT NEVER DOES: hold lesson content (validate() refuses a content field and any Arabic), compose or approve a
lesson, count an unrostered or wrong-track person's decision, or name a scholar. Review 1 (2026-11-29): nor count a
decision entered by the administrator's account, a reviewer's, a review account or a tester's (not_a_scholars_account),
nor list a lesson whose track has closed since it was approved. Review 2 (2026-11-29): nor count an approval made in an
earlier roster spell (a scholar retired and re-rostered, or taken off a track and put back, decides again), nor take a
decision from any account that is not plainly a rostered scholar's own (not_a_scholars_account fails closed), nor take
a decision handed in with a record (put_record keeps only the decisions this module recorded).
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA_FILE = Path(__file__).resolve().parents[2] / "docs" / "QEP_LESSON_SCHEMA.json"
LESSON_STORE = "qep_lessons.json"
KEY_PREFIX = "qep-lesson:"
HOLD = "H09"
NONE_APPROVED = "No lesson about this verse has been approved by a rostered scholar yet"
DRAFT_MARK = "draft, not approved by a scholar"
PUBLISHABLE = "publishable"
PASSAGE_ID = re.compile(r"^[a-z0-9][a-z0-9.-]{0,40}/[a-z0-9][a-z0-9-]{0,60}/(\d{1,3}):(\d{1,3})$")
_ARABIC = re.compile("[" + "".join(f"{chr(a)}-{chr(b)}" for a, b in (
    (0x600, 0x6FF), (0x750, 0x77F), (0x8A0, 0x8FF), (0xFB50, 0xFDFF), (0xFE70, 0xFEFF))) + "]")   # built, never typed


def schema() -> Dict[str, Any]:
    """The lesson record schema, read whole (a schema that cannot be read raises: nothing is checked against half)."""
    return json.loads(SCHEMA_FILE.read_text(encoding="utf-8"))


def _store_path():
    from agentic_core.config import data_path
    return data_path(LESSON_STORE)


def _load() -> Dict[str, Any]:
    """The lesson store whole; an unreadable store raises StoreUnavailable (never read as empty)."""
    from agentic_core.config import read_json_strict
    return read_json_strict(_store_path(), {}, expect=dict) or {}


def _save(data: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json, store_lock
    path = _store_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(path):
        atomic_write_json(path, data)


# -- the tracks -------------------------------------------------------------------------------------------------------
def tracks(sch: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    return [t for t in ((sch or schema()).get("tracks") or []) if isinstance(t, dict) and t.get("id")]


def open_track_ids(sch: Optional[Dict[str, Any]] = None) -> List[str]:
    """The tracks a scholar may be rostered on and a lesson may belong to: each one's register row is held in the
    register of sources with status current (a row the register does not hold, or not current, opens nothing)."""
    from agentic_core.religious_domain import passages
    rows = passages.register_rows() or {}
    return [str(t["id"]) for t in tracks(sch)
            if (rows.get(str(t.get("register_row") or "")) or {}).get("status") == "current"]


def tracks_said(sch: Optional[Dict[str, Any]] = None) -> str:
    sch = sch or schema()
    n = len(open_track_ids(sch))
    return (f"{n} track(s) open" if n else
            "no track is open yet: the Owner names an author and chooses the texts to seek licences for, each a row "
            "of the register of sources before its track opens")


# -- the record ---------------------------------------------------------------------------------------------------------
def record_hash(record: Dict[str, Any]) -> str:
    """What a decision is of: the record's fields but its state and its decisions, canonically."""
    core = {k: v for k, v in record.items() if k not in ("state", "decisions")}
    return hashlib.sha256(json.dumps(core, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:32]


def _strings(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for k, x in v.items():
            yield str(k)
            yield from _strings(x)
    elif isinstance(v, list):
        for x in v:
            yield from _strings(x)


def _typed(v, kind: str) -> bool:
    return {"string": isinstance(v, str) and bool(v.strip()), "integer": isinstance(v, int) and not isinstance(v, bool),
            "object": isinstance(v, dict), "array": isinstance(v, list)}.get(kind, False)


def latest_decision(record: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    ds = [d for d in (record.get("decisions") or []) if isinstance(d, dict)]
    return ds[-1] if ds else None


def validate(record: Any, roster: Optional[Dict[str, Any]] = None,
             sch: Optional[Dict[str, Any]] = None) -> List[str]:
    """Every problem with a lesson record, in words; [] when it keeps the schema. A content field, any Arabic, a field
    the schema does not name, or "publishable" without a versioned decision of its current version by a scholar
    rostered for its track, is a problem."""
    sch = sch or schema()
    if not isinstance(record, dict):
        return ["a lesson record is an object"]
    fields, out = sch["fields"], []
    content = sorted(k for k in record if k in sch["content_fields_refused"])
    if content:
        out.append(f"content fields are absent in this round, so {', '.join(content)} is refused: a lesson record holds "
                   f"no lesson content until a track opens and a named author writes it")
    unknown = sorted(k for k in record if k not in fields and k not in sch["content_fields_refused"])
    if unknown:
        out.append(f"{', '.join(unknown)} is not a field of the lesson record schema")
    for name, f in fields.items():
        if name not in record:
            if f.get("required"):
                out.append(f"{name} is missing ({f['rule']})")
            continue
        if not _typed(record[name], f["type"]):
            out.append(f"{name} is not a {f['type']} ({f['rule']})")
        elif f["type"] == "string" and len(record[name]) > int(f.get("most_chars") or 200):
            out.append(f"{name} is longer than {f.get('most_chars') or 200} characters")
    if any(_ARABIC.search(s) for s in _strings(record)):
        out.append("a lesson record holds no Arabic: a verse is named by its passage id, never typed")
    if isinstance(record.get("passage_id"), str) and not PASSAGE_ID.match(record["passage_id"]):
        out.append("passage_id is not a passage id (edition/riwayah/surah:ayah, agentic_core/religious_domain/passages.py)")
    if isinstance(record.get("version"), int) and record["version"] < 1:
        out.append("version starts at 1")
    ex = record.get("example_or_audio")
    if isinstance(ex, dict):
        kinds = sch["fields"]["example_or_audio"]["kinds"]
        if ex.get("kind") not in kinds or not isinstance(ex.get("register_row"), str) or set(ex) - {"kind", "register_row", "passage_id"}:
            out.append(f"example_or_audio names its kind ({', '.join(kinds)}) and the register row that permits it, "
                       f"and nothing else")
    state = record.get("state")
    if state not in sch["states"]:
        out.append(f"state is one of {', '.join(sch['states'])}")
    for d in record.get("decisions") or []:
        if not isinstance(d, dict) or set(sch["decision_fields"]) - set(d):
            out.append(f"a decision carries {', '.join(sch['decision_fields'])}")
    if state == PUBLISHABLE:
        d = latest_decision(record)
        on = (roster if roster is not None else _roster()).get(str((d or {}).get("scholar_id")))
        if not d or d.get("decision") != "approved":
            out.append("publishable needs a versioned review decision approving it, and none is recorded")
        elif d.get("version") != record.get("version") or d.get("record_hash") != record_hash(record):
            out.append("publishable needs a decision of this version: the record changed after its last decision")
        elif not isinstance(on, dict) or record.get("track") not in (on.get("tracks") or []) or \
                d.get("track") != record.get("track"):
            out.append("publishable needs a decision by a scholar on the roster who is rostered for this lesson's track")
        #  review 2 (2026-11-29) - probed: a scholar retired and then re-rostered on the same track had their earlier
        #  approval count again. A decision counts only in the roster spell it was made in (the track's spell on the
        #  scholar's entry, scholar_review.add_scholar): a decision with no spell, or another spell's, counts for nothing
        elif not _spell_of(on, record.get("track")) or d.get("spell") != _spell_of(on, record.get("track")):
            out.append("publishable needs a decision made in the scholar's current spell on the roster for this track: "
                       "a scholar re-rostered since deciding decides again")
        #  review 1 (2026-11-29) - probed: a lesson approved on a track whose register row was then withdrawn was still
        #  listed. A track is open only while its row is held current, and a lesson is publishable only on an open track
        elif record.get("track") not in open_track_ids(sch):
            out.append("publishable needs its track open: the track's row of the register of sources is not held current")
    return out


NOT_A_SCHOLARS_ACCOUNT = ("A lesson is decided only by a scholar's own account: the administrator's account, a "
                          "reviewer's, a review account and a tester's (a person's or an AI's) never approve or return "
                          "a lesson, on the roster or not, and nor does any account that is not plainly a rostered "
                          "scholar's own. Nothing was recorded.")


#  review 2 (2026-11-29) - marks an account can carry that make it something other than a person's own plain account
#  (a review account's kind, mode and maker, a child record, an owner role), and words in a mark's name that a tester's
#  account or a later round's kind of account carries (an institution's administrator or a teacher, P6.1): an account
#  carrying any of them is not a scholar's own account, whatever its role. A tester's own fields are read by the route
#  (scholar_review._refuse_a_tester, W1673, the declared reader); here only a mark's name is matched
_MARKS = ("account_kind", "review_mode", "review_made_by", "child", "owner_role")
#  a person's own plain account's role (agentic_core/auth/core.py ROLES): the only role that decides on a lesson, so
#  this is a refusal of every other role, never an admission (test_w1672's census of inline role checks reads literals)
_PLAIN_ROLE = "user"
_MARK_WORDS = re.compile(r"role|kind|institution|organi[sz]ation|teacher|guardian|child|review|tester|synthetic|"
                         r"simulated", re.I)


def not_a_scholars_account(user) -> Optional[str]:
    """Why this signed-in account may not decide on a lesson, or None. Review 1 (2026-11-29) refused the
    administrator's account, a W1672 reviewer's and a W1950 review account (the Owner's adult or a made-up child), even
    when their name was put on the roster. Review 2 (2026-11-29) - FAILS CLOSED: with sign-in on, only an account that
    is plainly a person's own (role exactly "user", carrying no mark of another kind of account, _MARKS and
    _MARK_WORDS) and whose name is on the scholar roster may decide; every other account, including a role or a mark a
    later round adds (an institution's administrator, a teacher), is refused. A tester's account is refused by the
    route first (scholar_review._refuse_a_tester, W1673), and here by its marks' names. With sign-in off the Owner enters the named
    scholar's decision, attested, as every decision is entered."""
    from agentic_core.auth import core
    if not core.auth_enabled():
        return None
    if not isinstance(user, dict) or user.get("role") != _PLAIN_ROLE:
        return NOT_A_SCHOLARS_ACCOUNT
    if any(user.get(m) not in (None, False) for m in _MARKS) or any(
            k != "role" and _MARK_WORDS.search(str(k)) and user.get(k) not in (None, False, "", [], {}) for k in user):
        return NOT_A_SCHOLARS_ACCOUNT
    if core.is_reviewer(user) or core.review_account_kind(user) is not None or core.is_child_account(user):
        return NOT_A_SCHOLARS_ACCOUNT
    name = user.get("username")
    if not isinstance(name, str) or not name or not isinstance(_roster().get(name), dict):
        return NOT_A_SCHOLARS_ACCOUNT
    return None


def _spell_of(entry: Any, track: Any) -> Optional[str]:
    """Review 2 - the scholar's current spell on this track (scholar_review.add_scholar), or None."""
    spells = entry.get("track_spells") if isinstance(entry, dict) else None
    s = spells.get(str(track)) if isinstance(spells, dict) else None
    return s if isinstance(s, str) and s else None


def _roster() -> Dict[str, Any]:
    from agentic_core.api.scholar_review import roster
    return roster()


def put_record(record: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], List[str]]:
    """Record a lesson (its record only: no content). It is written as a draft or in review, never publishable; a
    changed record is a new version, and a version an earlier record already had is refused. Nothing in the tree
    calls this: it is for the Owner's named author once a track opens."""
    #  review 2 (2026-11-29) - a decision is recorded only by decide(): any handed in with a record is not taken
    rec = {**record, "decisions": []}
    sch = schema()
    problems = validate(rec, sch=sch)
    if rec.get("state") == PUBLISHABLE:
        problems.append("a record is never written publishable: a rostered scholar's decision makes it so")
    if rec.get("track") not in open_track_ids(sch):
        problems.append(f"track {rec.get('track')!r} is not open: {tracks_said(sch)}")
    store = _load()
    was = store.get(str(rec.get("lesson_id")))
    if isinstance(was, dict) and isinstance(rec.get("version"), int) and rec["version"] <= int(was.get("version") or 0) \
            and record_hash(rec) != record_hash(was):
        problems.append(f"version {rec['version']} is not after the recorded version {was.get('version')}: a changed "
                        f"record is a new version")
    if problems:
        return None, problems
    if isinstance(was, dict):
        rec["decisions"] = list(was.get("decisions") or [])         # earlier versions' decisions stay as recorded
    store[str(rec["lesson_id"])] = rec
    _save(store)
    return rec, []


NOT_SEEN = ("A lesson is decided on the record the scholar was shown: send that record's fingerprint (seen_hash, the "
            "body_hash the queue lists beside the lesson). Nothing was recorded.")
TEXT_CHANGED = ("The lesson was changed after it was shown: the fingerprint sent is not the record's now, so nothing "
                "was recorded. Read the lesson again and decide on it.")


def decide(lesson_id: str, scholar_id: str, approve: bool, note: str = "", entered_by: Optional[str] = None,
           attestation: Optional[str] = None, seen_hash: Optional[str] = None) -> Dict[str, Any]:
    """A rostered scholar's decision on a lesson record's current version, in scholar_review.decide's shape. Refused
    (ok False, nothing written) when no scholar is engaged, the id is not on the roster, the lesson is not recorded or
    does not keep the schema, or the scholar is not rostered for the lesson's track. G81 (FU-2154): or the decision
    carries no fingerprint of the record shown (SEEN_HASH, record_hash as the queue lists it), or another record's."""
    def no(reason, detail):
        return {"ok": False, "record": None, "reason": reason, "detail": detail}
    r = _roster()
    if not r:
        return no("no_scholar_engaged", "No scholar is on the roster, so no lesson can be decided on.")
    on = r.get(scholar_id)
    if not isinstance(on, dict):
        return no("reviewer_not_on_roster", f"{scholar_id!r} is not on the scholar roster.")
    store = _load()
    rec = store.get(str(lesson_id))
    if not isinstance(rec, dict):
        return no("not_submitted", f"No lesson {lesson_id!r} is recorded.")
    if rec.get("track") not in open_track_ids():        # review 1 - a shut track's lesson is not decided on
        return no("track_not_open", f"This lesson's track ({rec.get('track')!r}) is not open: {tracks_said()}. "
                                    f"Nothing was recorded.")
    if rec.get("track") not in (on.get("tracks") or []):
        return no("not_rostered_for_this_track", (
            f"{scholar_id!r} is on the roster but not rostered for this lesson's track ({rec.get('track')!r}): a "
            f"decision on a lesson counts only from a scholar rostered for its track. Nothing was recorded."))
    problems = validate({**rec, "state": "in_review"}, roster=r)
    if not _spell_of(on, rec.get("track")):              # review 2 - no current spell on this track, no decision
        problems.append("this scholar's entry carries no current spell for this track: they are re-rostered on it first")
    if problems:
        return no("not_a_lesson_record", "This lesson record does not keep the schema, so it is not decided on: "
                  + "; ".join(problems))
    if not seen_hash:
        return no("text_not_seen", NOT_SEEN)
    if seen_hash != record_hash(rec):
        return no("text_changed", TEXT_CHANGED)
    d = {"version": rec.get("version"), "record_hash": record_hash(rec), "scholar_id": scholar_id,
         "track": rec.get("track"), "spell": _spell_of(on, rec.get("track")),          # review 2 - the roster spell
         "decision": "approved" if approve else "rejected",
         "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "entered_by": entered_by,
         "attestation": attestation, "note": note or None}
    rec["decisions"] = [*(rec.get("decisions") or []), d]
    rec["state"] = PUBLISHABLE if approve else "returned"
    store[str(lesson_id)] = rec
    _save(store)
    return {"ok": True, "record": rec, "reason": d["decision"],
            "detail": f"recorded by {scholar_id} on version {rec.get('version')}" + (f": {note}" if note else "")}


# -- the learner's read ---------------------------------------------------------------------------------------------
_SHOWN = ("lesson_id", "version", "author_id", "objective", "passage_id", "tradition", "example_or_audio", "activity",
          "track")


def _view(rec: Dict[str, Any]) -> Dict[str, Any]:
    d = latest_decision(rec) or {}
    return {**{k: rec.get(k) for k in _SHOWN},
            "decision": {k: d.get(k) for k in ("decision", "version", "scholar_id", "track", "at", "attestation")}}


def approved_for(passage_id: str) -> List[Dict[str, Any]]:
    """The lessons about this verse a learner may read: each keeps the schema whole and is publishable at its current
    version by a scholar who is still on the roster and rostered for its track."""
    r, sch = _roster(), schema()
    return [_view(rec) for _k, rec in sorted(_load().items())
            if isinstance(rec, dict) and rec.get("passage_id") == passage_id and rec.get("state") == PUBLISHABLE
            and not validate(rec, roster=r, sch=sch)]


def drafts_for(passage_id: str) -> List[Dict[str, Any]]:
    """HOLD H09: the records about this verse that are not approved, each marked as a draft (for a review account)."""
    r, sch = _roster(), schema()
    return [{**_view(rec), "marked": DRAFT_MARK} for _k, rec in sorted(_load().items())
            if isinstance(rec, dict) and rec.get("passage_id") == passage_id
            and (rec.get("state") != PUBLISHABLE or validate(rec, roster=r, sch=sch))]


def review_account_sees_drafts(user) -> bool:
    """HOLD H09 (docs/HOLDS_REGISTER.json): with sign-in on, the Owner's review accounts see the drafts about a verse,
    marked; everyone else (and sign-in off) reads approved lessons only."""
    from agentic_core import holds as _holds
    user = _holds.install_person(user)          # W2702 - sign-in off off production: the install's owner
    if not isinstance(user, dict):
        return False
    return _holds.is_open("H09", user)


def lessons_answer(passage_id: str, user) -> Dict[str, Any]:
    """GET /api/v1/qep/lessons's answer (the route checks the passage id and the verse first)."""
    found = approved_for(passage_id)
    out = {"passage_id": passage_id, "lessons": found, "count": len(found),
           "said": (f"{len(found)} lesson(s) about this verse approved by a scholar rostered for its track" if found
                    else NONE_APPROVED + "."),
           "basis": ("a lesson is listed only once a scholar on the roster, rostered for the lesson's track, has "
                     "approved its current version; the record is the lesson's author, objective, passage, tradition, "
                     "example or permitted audio, and activity (docs/QEP_LESSON_SCHEMA.json), and no lesson content "
                     "is held yet"),
           "tracks": tracks_said(), "stored": False}
    if review_account_sees_drafts(user):
        from agentic_core import holds as _holds
        out.update(drafts=drafts_for(passage_id), band=_holds.delivered_line("H09"),
                   drafts_basis=f"shown to this review account only, each marked {DRAFT_MARK!r} (hold H09)")
    return out
