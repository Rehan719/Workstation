"""THE LESSON STORE OF W1905 (P6.3 clauses 1 and 6): named authors, their lessons and explanations, each version kept.

STORES (each in docs/RETENTION_REGISTER.json, its period "not decided: the Owner's")
- qep_lesson_authors.json (_authors_path): the accounts the Owner named as authors, each with who named them (the
  Owner's command) and when. Written by main() alone: no route names an author.
- qep_authored_lessons/<id>.json (_dir): one file per lesson, the author's record: its versions in order (track,
  objective, passages by number, tradition, body in English, the text's fingerprint, state, when written and put to the
  scholars) and its explanations, each with its versions. A version is a "draft" (the author's own, edited in place)
  until the author puts it to the scholars ("in_review"); from then on it is never changed: an edit is a new version,
  put to the scholars at once. No version is ever written approved: a decision is the review store's
  (agentic_core/api/scholar_review.py, the versioned keys lesson:<id>:v<n> and explanation:<id>:v<n>), and every
  decision on every version is kept there (decisions_of).

WHAT A SCHOLAR READS AND APPROVES is review_text(): the whole version as one text (its track, objective, passages,
tradition and body), so a change to any of them is a new text that no earlier decision covers. The text is put to the
review store through scholar_review.submit_if_new, where W1809's screen reads it before a scholar does.

WHAT A LEARNER IS SHOWN (shown()): the latest version a scholar approved, only while (a) the review store's decision on
that version is an approval of this exact text (published_body), (b) entered at /decide with the fingerprint of this
text (stands_on_seen_text), and (c) the scholar is still on the roster, rostered for the lesson's track in the same
spell, on a track still open (W1773's rule for a lesson's decision). A later version in review is said ("a newer
version is in review"); a draft is never shown to a learner.

ERASURE (erase_person, agentic_core.retention.erase): an author's erasure removes their naming and every version no
scholar ever approved (drafts, versions in review, versions returned), withdrawing an undecided one from the scholars'
queue; a version a scholar approved is kept, with the author shown as "a former author" (kept: the record of what
learners were shown, A.12.3). Review 2 (2026-12-04): the text of a version no learner was ever shown that a scholar
decided on (returned, or approved on no footing a learner is shown) is blanked in the review store's record of that
decision and in its history (scholar_review.erase_texts); the decision itself (the fingerprint of the text, the
scholar, the day, the note, the footing) is kept, as every decision is. Nothing here names a person to a learner: the
learner is told "an author the Owner named".

WHO IS TOLD WHO DECIDED (review 2, 2026-12-04): a learner is told the approving scholar's name as the roster gives it
and the day, never the scholar's account (the roster's id is the account's name with sign-in on); the author is told
each decision with the scholar's roster name, the day and the note; a review account's reviewer view is told only that
a decision was made, which, and when: no scholar, no account, no note.
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import secrets
import time
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

AUTHORS_STORE = "qep_lesson_authors.json"
LESSONS_DIR = "qep_authored_lessons"
LESSON_PREFIX = "lesson:"
EXPLANATION_PREFIX = "explanation:"
LESSON_SURFACE = "qep-authored-lesson"
EXPLANATION_SURFACE = "qep-lesson-explanation"
DRAFT, IN_REVIEW = "draft", "in_review"
COMMAND = "the Owner's command on the machine (authored_lessons.store name-author)"
ID_RE = re.compile(r"L-[0-9a-f]{12}")
#  G49 (W1907, P6.3 clause 4) - and a lesson's quiz, quiz:<id>:v<n>, decided through the same gate (quiz.py)
KEY_RE = re.compile(r"(lesson|explanation|quiz):(L-[0-9a-f]{12})(?:\.([0-9a-z:-]{3,24}))?:v([0-9]{1,4})")
MOST = {"track": 80, "objective": 300, "tradition": 120, "body": 6000,
        "activity": 300, "example": 1500}                 # W1906 - the player's activity and worked example
#  W1906 (P6.3 clause 3) - the lesson player's parts, each optional: an activity, a worked example (English), the
#  reference audio and a video, each of the last two named by the register row that must permit it
PLAYER_FIELDS = ("activity", "example", "audio", "video")
ROW_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,79}")
TRACK_NOT_OPEN = ("This lesson's track is not open (its texts' register rows do not permit teaching it, or no scholar is "
                  "rostered for it), so it is not shown.")
MOST_PASSAGES = 10
MOST_VERSIONS = 50
MOST_EXPLANATIONS = 50
MOST_BYTES = 32_768
FORMER_AUTHOR = "a former author"
NAMED_AUTHOR = "an author the Owner named"
DRAFT_MARK = "draft, not approved by a scholar"
NEWER_IN_REVIEW = "a newer version is in review"
PASSAGE_RE = re.compile(r"([0-9]{1,3}):([0-9]{1,3})(?::([0-9]{1,3})-([0-9]{1,3}))?")

NOT_AN_AUTHOR = ("Only an author the Owner named by command writes a lesson or an explanation, from their own plain "
                 "account; this account is not one. Nothing was read or written.")
NOT_AUTHORS_KIND = ("A lesson or an explanation is written only from a person's own plain account: never a tester's, "
                    "an AI tester's, a reviewer's, one of the Owner's review accounts, a child's or the "
                    "administrator's, named or not. Nothing was written.")
SIGNED_OUT = ("Sign-in is off: a lesson is written only by an author the Owner named, signed in to their own account. "
              "Nothing was read or written.")
NOT_FOUND = "No lesson of yours has this id."
NO_ARABIC = ("A lesson or an explanation holds no Arabic script: a verse is named by its surah, ayah and word numbers "
             "and always shown from its named edition, never typed. Nothing was kept.")
NOT_ON_SEEN = ("This was approved, but not by a decision entered at the scholar review's decide route on this exact "
               "text, so it is withheld until a scholar decides on the text shown.")
#  review 1 (2026-12-04) - probed: a named author whom the Owner had also rostered as a scholar for the lesson's track
#  approved their own lesson at /decide (200) and it was shown to learners. A lesson or an explanation is decided by a
#  scholar who is not its author (refused at the decision, and not shown on such a decision at the read)
SELF_DECIDES = ("A lesson or an explanation is decided by a scholar on the roster who is not its author: the author's "
                "own account, rostered or not, never approves their own text. Nothing was recorded.")
#  review 2 (2026-12-04) - the sentence said where a scholar returned a version (published_body's says the scholar's note,
#  which is the author's to read in their own decisions, not a reviewer's)
RETURNED = "A scholar on the roster returned this version, so it is not shown."
NOT_ROSTERED_NOW = ("This was approved by a scholar who is no longer rostered for this lesson's track in the spell they "
                    "decided in, or on a track that is no longer open, so it is withheld until a rostered scholar "
                    "decides on it again.")


class Refusal(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _sr():
    from agentic_core.api import scholar_review as sr
    return sr


def _ls():
    from agentic_core.religious_domain import lessons as ls
    return ls


# ── Arabic, read the way the religious rule reads it ─────────────────────────────────────────────────────────────
def holds_arabic(text: Any) -> bool:
    """Whether text holds Arabic script in any block composed_text names (VOICE_ARABIC_RANGES), read as written, with
    every invisible or direction character (Unicode category Cf) removed, and after NFKC folding of that."""
    from agentic_core.religious_domain.composed_text import VOICE_ARABIC_RE
    s = str(text or "")
    bare = "".join(ch for ch in s if unicodedata.category(ch) != "Cf")
    return any(VOICE_ARABIC_RE.search(x) for x in (s, bare, unicodedata.normalize("NFKC", bare)))


def _words(v: Any, most: int) -> Optional[str]:
    """A field's words as kept: a string, spaces folded, no control or direction characters, within its bound."""
    if not isinstance(v, str):
        return None
    s = " ".join("".join(ch for ch in v if unicodedata.category(ch) not in ("Cc", "Cf") or ch in "\n\t").split())
    return s if s and len(s) <= most else None


def _body(v: Any) -> Optional[str]:
    """The body as kept: paragraphs kept, each line's spaces folded, no control or direction characters."""
    if not isinstance(v, str):
        return None
    lines = ["".join(ch for ch in ln if unicodedata.category(ch) not in ("Cc", "Cf")) for ln in v.splitlines()]
    s = "\n".join(" ".join(ln.split()) for ln in lines).strip()
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s if s and len(s) <= MOST["body"] else None


def passage(ref: Any) -> Optional[str]:
    """A passage named by numbers ("surah:ayah" or "surah:ayah:from-to" for a word range), in plain ASCII digits, the
    ayah within its surah's count, canonical; None when it is not one."""
    from agentic_core.religious_domain.api import _AYAH_COUNTS
    if not isinstance(ref, str):
        return None
    m = PASSAGE_RE.fullmatch(ref.strip())
    if not m:
        return None
    s, a = int(m.group(1)), int(m.group(2))
    if not (1 <= s <= 114 and 1 <= a <= _AYAH_COUNTS[s]):
        return None
    if m.group(3) is None:
        return f"{s}:{a}"
    w1, w2 = int(m.group(3)), int(m.group(4))
    return f"{s}:{a}:{w1}-{w2}" if 1 <= w1 <= w2 <= 200 else None


def verse_of(ref: str) -> str:
    return ":".join(str(ref).split(":")[:2])


# ── the authors: named by the Owner's command only ───────────────────────────────────────────────────────────────
def _authors_path():
    from agentic_core.config import data_path
    return data_path("qep_lesson_authors.json")          # AUTHORS_STORE (a literal: the retention walk reads it)


def authors() -> Dict[str, Any]:
    """The named authors; a store not read whole raises StoreUnavailable (never read as empty)."""
    from agentic_core.config import read_json_strict
    return read_json_strict(_authors_path(), {}, expect=dict) or {}


def _save_authors(d: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    p = _authors_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(p, d)


def not_an_authors_kind(acct: Any) -> Optional[str]:
    """Why this account may not write religious content, or None: a person's own plain account only (role "user", no
    mark of another kind of account, as lessons.not_a_scholars_account reads it: its _MARK_WORDS refuse any field naming
    a tester's role or the synthetic mark of an AI tester, so a tester's fields are read by name only here)."""
    from agentic_core.auth import core as _core
    ls = _ls()
    if not isinstance(acct, dict) or acct.get("role") != ls._PLAIN_ROLE:
        return NOT_AUTHORS_KIND
    if any(acct.get(m) not in (None, False) for m in ls._MARKS) or any(
            k != "role" and ls._MARK_WORDS.search(str(k)) and acct.get(k) not in (None, False, "", [], {})
            for k in acct):
        return NOT_AUTHORS_KIND
    if _core.is_reviewer(acct) or _core.is_child_account(acct):
        return NOT_AUTHORS_KIND
    try:
        if _core.review_account_kind(acct) is not None:
            return NOT_AUTHORS_KIND
    except Exception:                       # noqa: BLE001 - a kind that cannot be read: not a plain account
        return NOT_AUTHORS_KIND
    return None


def name_author(account: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Name ACCOUNT an author, recording who named them and when. Called by main() alone: no route reaches it."""
    from agentic_core.auth import core as _core
    from agentic_core.config import store_lock
    users = _core._load_users_strict()
    acct = users.get(str(account or ""))
    if not isinstance(acct, dict) or not acct.get("user_id") or _core.access_revoked(acct):
        return None, "the users store holds no account of that name whose access stands"
    why = not_an_authors_kind(acct)       # the stored marks decide, whether or not sign-in is on where it runs
    if why:
        return None, why
    with store_lock(_authors_path()):
        d = authors()
        if acct["username"] in d:
            return None, "that account is already named an author"
        rec = {"account_id": acct["user_id"], "named_by": COMMAND, "named_at": _now()}
        d[acct["username"]] = rec
        _save_authors(d)
    return rec, None


def unname_author(account: str) -> bool:
    from agentic_core.config import store_lock
    with store_lock(_authors_path()):
        d = authors()
        if str(account) not in d:
            return False
        d.pop(str(account))
        _save_authors(d)
    return True


def author_of(user: Any) -> Dict[str, Any]:
    """The signed-in named author, or a Refusal (sign-in off 403, not plainly a person's own account 403, not named
    403). The account's own fields are read as the server holds them."""
    from agentic_core.auth import core as _core
    if not _core.auth_enabled():
        raise Refusal(403, SIGNED_OUT)
    u = user if isinstance(user, dict) else None
    if u is None or not u.get("username") or not u.get("user_id"):
        raise Refusal(403, NOT_AN_AUTHOR)
    why = not_an_authors_kind(u)
    if why:
        log_refused(u, "writing or putting a lesson to the scholars (the author's routes)")
        raise Refusal(403, why)
    entry = authors().get(u["username"])
    if not isinstance(entry, dict) or entry.get("account_id") != u["user_id"]:
        raise Refusal(403, NOT_AN_AUTHOR)
    return u


LOG = logging.getLogger("agentic_core.religious_domain.authored_lessons")
REFUSED_LOGGED = "W1905: a review account's attempt at religious content was refused"


def log_refused(user: Any, what: str) -> None:
    """A review account's refused attempt at religious content, one line in the server's log (the review accounts' own
    log is the Owner's command's record of what it made, so a refusal is not written there). A line that cannot be
    written changes nothing: the attempt is refused either way."""
    try:
        from agentic_core.auth import core as _core
        kind = _core.review_account_kind(user)
        if kind:
            LOG.warning("%s (%s; kind %s, account %s)", REFUSED_LOGGED, what, kind, str((user or {}).get("username")))
    except Exception:                       # noqa: BLE001 - the refusal stands whether or not the line was written
        return


# ── the lessons ──────────────────────────────────────────────────────────────────────────────────────────────────
def _dir():
    from agentic_core.config import data_path
    d = data_path("qep_authored_lessons")                # LESSONS_DIR (a literal: the retention walk reads it)
    d.mkdir(parents=True, exist_ok=True)
    return d


def _path(lid: str):
    if not ID_RE.fullmatch(str(lid or "")):
        return None
    return _dir() / f"{lid}.json"


def load(lid: str) -> Optional[Dict[str, Any]]:
    """One lesson's record, or None (no such id); a file not read whole raises StoreUnavailable."""
    from agentic_core.config import read_json_strict
    p = _path(lid)
    if p is None or not p.exists():
        return None
    rec = read_json_strict(p, {}, expect=dict)
    return rec if isinstance(rec, dict) and rec.get("id") == lid else None


def _save(rec: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    atomic_write_json(_path(rec["id"]), rec)


def every() -> List[Dict[str, Any]]:
    """Every lesson record that reads whole (one not read whole is passed over: it shows nothing)."""
    out = []
    for p in sorted(_dir().glob("L-*.json"))[:5000]:
        try:
            rec = load(p.stem)
        except Exception:                   # noqa: BLE001 - a record not read whole is shown to no one
            continue
        if rec:
            out.append(rec)
    return out


def _mine(rec: Optional[Dict[str, Any]], user: Dict[str, Any]) -> bool:
    return bool(rec) and rec.get("author") == user["username"] and rec.get("author_id") == user["user_id"]


def read_fields(doc: Any) -> Tuple[Optional[Dict[str, Any]], List[str]]:
    """A lesson version's fields from what the author sent, or the problems (never naming a field the record does not
    have, nor saying back what was sent)."""
    ls = _ls()
    if not isinstance(doc, dict):
        return None, ["a lesson is sent as an object of its fields: track, objective, passages, tradition and body"]
    out, problems = {}, []
    extra = [k for k in doc if k not in ("track", "objective", "passages", "tradition", "body") + PLAYER_FIELDS]
    if extra:
        problems.append(f"{len(extra)} field(s) a lesson does not have were sent, and none is kept")
    for f in ("track", "objective", "tradition"):
        v = _words(doc.get(f), MOST[f])
        if v is None:
            problems.append(f"{f} is words, at most {MOST[f]} characters")
        out[f] = v
    out["body"] = _body(doc.get("body"))
    if out["body"] is None:
        problems.append(f"body is the lesson in English, at most {MOST['body']} characters")
    refs = doc.get("passages")
    if not isinstance(refs, list) or not 1 <= len(refs) <= MOST_PASSAGES:
        problems.append(f"passages is a list of 1 to {MOST_PASSAGES} passages, each surah:ayah or "
                        f"surah:ayah:from-to (word numbers), in plain digits")
        refs = []
    canon = [passage(r) for r in refs]
    if any(c is None for c in canon):
        problems.append("a passage is surah:ayah or surah:ayah:from-to in plain digits, the ayah within its surah")
    out["passages"] = list(dict.fromkeys(c for c in canon if c))
    #  W1906 - the player's parts: each optional (absent, null or empty is absent), each part of the version's text
    for f in ("activity", "example"):
        if doc.get(f) in (None, ""):
            continue
        out[f] = _words(doc.get(f), MOST[f])
        if out[f] is None:
            problems.append(f"{f} is words, at most {MOST[f]} characters")
            out.pop(f)
    verses = {verse_of(p) for p in out["passages"]}
    for f, keys in (("audio", ("register_row", "passage")), ("video", ("register_row",))):
        m = doc.get(f)
        if m in (None, "", {}):
            continue
        ok = (isinstance(m, dict) and set(m) == set(keys) and isinstance(m.get("register_row"), str)
              and ROW_RE.fullmatch(m["register_row"]) is not None)
        if ok and f == "audio":
            ok = passage(m.get("passage")) is not None and verse_of(passage(m.get("passage"))) in verses
        if not ok:
            problems.append(f"{f} is an object of {' and '.join(keys)} only: the register row that must permit it"
                            + (", and one of the lesson's verses (surah:ayah)" if f == "audio" else ""))
            continue
        out[f] = {"register_row": m["register_row"],
                  **({"passage": verse_of(passage(m["passage"]))} if f == "audio" else {})}
    if any(holds_arabic(v) for k, v in doc.items() if isinstance(v, str)) or any(
            holds_arabic(r) for r in (refs if isinstance(refs, list) else []) if isinstance(r, str)) or any(
            holds_arabic(x) for f in ("audio", "video") if isinstance(doc.get(f), dict)       # W1906
            for x in list(doc[f].values()) + list(doc[f]) if isinstance(x, str)):
        problems.insert(0, NO_ARABIC)
    if out.get("track") and out["track"] not in ls.open_track_ids():
        problems.append(f"the track named is not an open lesson track: {ls.tracks_said()}")
    return (None, problems) if problems else (out, [])


def _player_lines(v: Dict[str, Any]) -> List[str]:
    """W1906 - the player's parts of a version, as the scholar reads them (none when the version has none, so a
    version without them reads exactly as before)."""
    out = []
    if v.get("activity"):
        out.append(f"Activity: {v['activity']}")
    if v.get("example"):
        out.append(f"Worked example: {v['example']}")
    if isinstance(v.get("audio"), dict):
        out.append(f"Reference audio: passage {v['audio'].get('passage')}, permitted by register row "
                   f"{v['audio'].get('register_row')}")
    if isinstance(v.get("video"), dict):
        out.append(f"Video: permitted by register row {v['video'].get('register_row')}")
    return [""] + out if out else []


def review_text(rec: Dict[str, Any], v: Dict[str, Any]) -> str:
    """The version as the scholar reads and approves it, whole."""
    return "\n".join([f"Lesson {rec['id']}, version {v['version']}", f"Track: {v['track']}",
                      f"Objective: {v['objective']}",
                      "Passages (surah:ayah, by number; each verse is shown from its named edition): "
                      + ", ".join(v["passages"]),
                      f"Tradition: {v['tradition']}", "", v["body"]] + _player_lines(v))


def explanation_text(rec: Dict[str, Any], ex: Dict[str, Any], v: Dict[str, Any]) -> str:
    return "\n".join([f"Explanation of passage {ex['passage']} in lesson {rec['id']}, version {v['version']}",
                      f"Track: {v['track']}", "", v["body"]])


def lesson_key(lid: str, n: int) -> str:
    return f"{LESSON_PREFIX}{lid}:v{n}"


def explanation_key(lid: str, passage_ref: str, n: int) -> str:
    return f"{EXPLANATION_PREFIX}{lid}.{passage_ref}:v{n}"


def _fp(text: str) -> str:
    return _sr().body_hash(text)


def create(user: Dict[str, Any], doc: Any) -> Dict[str, Any]:
    fields, problems = read_fields(doc)
    if problems:
        raise Refusal(422, "Nothing was kept: " + "; ".join(problems))
    lid = "L-" + secrets.token_hex(6)
    rec = {"id": lid, "author": user["username"], "author_id": user["user_id"], "created_at": _now(),
           "versions": [], "explanations": {}}
    v = {"version": 1, **fields, "state": DRAFT, "written_at": _now()}
    v["text_hash"] = _fp(review_text(rec, v))
    rec["versions"].append(v)
    from agentic_core.config import store_lock
    with store_lock(_path(lid)):
        _save(rec)
    return rec


def _own(user: Dict[str, Any], lid: str) -> Dict[str, Any]:
    """The caller's own lesson, or not found: another author's id and an id that names nothing are answered alike."""
    rec = load(lid) if ID_RE.fullmatch(str(lid or "")) else None
    if not _mine(rec, user):
        raise Refusal(404, NOT_FOUND)
    return rec


def _put(rec: Dict[str, Any], v: Dict[str, Any], text: str, key: str, surface: str) -> Optional[str]:
    """Put one version to the scholars through the review gate (W1809's screen reads it there); None when queued, else
    the reason it was not (the queue full, said by the gate)."""
    sr = _sr()
    got = sr.submit_if_new(key, surface, text, reference=json.dumps({"lesson": rec["id"], "version": v["version"]}),
                           served_by="person")
    if got.get("state") == sr.NOT_QUEUED:
        return str(got.get("why") or "not queued")
    v["state"], v["submitted_at"] = IN_REVIEW, _now()
    return None


def edit(user: Dict[str, Any], lid: str, doc: Any) -> Tuple[Dict[str, Any], str]:
    """A draft is changed in place; a version already put to the scholars is never changed: the edit is a new version,
    put to the scholars at once, and every earlier version and its decisions stay as they are."""
    from agentic_core.config import store_lock
    _own(user, lid)
    fields, problems = read_fields(doc)
    if problems:
        raise Refusal(422, "Nothing was kept: " + "; ".join(problems))
    with store_lock(_path(lid)):
        rec = _own(user, lid)
        last = rec["versions"][-1]
        if all(last.get(k) == fields.get(k) for k in set(fields) | {k for k in PLAYER_FIELDS if k in last}):
            return rec, "nothing changed: the text is the version's text already"
        if last.get("state") == DRAFT:
            for k in PLAYER_FIELDS:              # W1906 - a part left out of the edit is gone from the draft
                last.pop(k, None)
            last.update(fields, written_at=_now())
            last["text_hash"] = _fp(review_text(rec, last))
            _save(rec)
            return rec, f"draft version {last['version']} changed (not yet put to the scholars)"
        if len(rec["versions"]) >= MOST_VERSIONS:
            raise Refusal(409, f"A lesson keeps at most {MOST_VERSIONS} versions. Nothing was kept.")
        v = {"version": int(last["version"]) + 1, **fields, "state": DRAFT, "written_at": _now()}
        text = review_text(rec, v)
        v["text_hash"] = _fp(text)
        why = _put(rec, v, text, lesson_key(lid, v["version"]), LESSON_SURFACE)
        if why:
            raise Refusal(409, f"Nothing was kept: {why}")
        rec["versions"].append(v)
        _save(rec)
    return rec, (f"version {v['version']} written and put to the scholars; version {last['version']} and its "
                 f"decisions are kept as they were")


def submit(user: Dict[str, Any], lid: str) -> Tuple[Dict[str, Any], str]:
    from agentic_core.config import store_lock
    _own(user, lid)
    with store_lock(_path(lid)):
        rec = _own(user, lid)
        last = rec["versions"][-1]
        if last.get("state") != DRAFT:
            return rec, f"version {last['version']} is already with the scholars; an edit makes a new version"
        if last.get("track") not in _ls().open_track_ids():
            raise Refusal(409, f"Nothing was put to the scholars: the lesson's track is not open ({_ls().tracks_said()}).")
        text = review_text(rec, last)
        why = _put(rec, last, text, lesson_key(lid, last["version"]), LESSON_SURFACE)
        if why:
            raise Refusal(409, f"Nothing was put to the scholars: {why}")
        _save(rec)
    return rec, f"version {last['version']} put to the scholars; it is shown to a learner only once one approves it"


def write_explanation(user: Dict[str, Any], lid: str, doc: Any) -> Tuple[Dict[str, Any], str]:
    """An explanation of one of the lesson's passages, in English, written by its author: put to the scholars at once
    (explanation:<id>.<passage>:v<n>); a new text for the same passage is a new version, the earlier kept."""
    from agentic_core.config import store_lock
    _own(user, lid)
    if not isinstance(doc, dict) or set(doc) - {"passage", "body"}:
        raise Refusal(422, "Nothing was kept: an explanation is sent as its passage and its body only")
    if any(holds_arabic(v) for v in doc.values() if isinstance(v, str)):
        raise Refusal(422, NO_ARABIC)
    ref, body = passage(doc.get("passage")), _body(doc.get("body"))
    if ref is None or body is None:
        raise Refusal(422, (f"Nothing was kept: the passage is one of the lesson's passages (surah:ayah or "
                            f"surah:ayah:from-to) and the body is the explanation in English, at most {MOST['body']} "
                            f"characters"))
    with store_lock(_path(lid)):
        rec = _own(user, lid)
        last = rec["versions"][-1]
        if ref not in last.get("passages", []):
            raise Refusal(422, "Nothing was kept: the passage is not one of this lesson's passages")
        if last.get("track") not in _ls().open_track_ids():
            raise Refusal(409, f"Nothing was put to the scholars: the lesson's track is not open ({_ls().tracks_said()}).")
        exs = rec.setdefault("explanations", {})
        ex = exs.get(ref)
        if ex is None:
            if len(exs) >= MOST_EXPLANATIONS:
                raise Refusal(409, f"A lesson keeps at most {MOST_EXPLANATIONS} explanations. Nothing was kept.")
            ex = {"passage": ref, "versions": []}
        if ex["versions"] and ex["versions"][-1].get("body") == body and ex["versions"][-1].get("track") == last["track"]:
            return rec, "nothing changed: the text is the explanation's latest version already"
        if len(ex["versions"]) >= MOST_VERSIONS:
            raise Refusal(409, f"An explanation keeps at most {MOST_VERSIONS} versions. Nothing was kept.")
        v = {"version": int(ex["versions"][-1]["version"]) + 1 if ex["versions"] else 1,
             "track": last["track"], "body": body, "state": DRAFT, "written_at": _now()}
        text = explanation_text(rec, ex, v)
        v["text_hash"] = _fp(text)
        why = _put(rec, v, text, explanation_key(lid, ref, v["version"]), EXPLANATION_SURFACE)
        if why:
            raise Refusal(409, f"Nothing was kept: {why}")
        ex["versions"].append(v)
        exs[ref] = ex
        _save(rec)
    return rec, f"explanation version {v['version']} of {ref} written and put to the scholars"


# ── the decisions: the review store's, by versioned key ──────────────────────────────────────────────────────────
def parse_key(content_key: str) -> Optional[Tuple[str, str, Optional[str], int]]:
    m = KEY_RE.fullmatch(str(content_key or ""))
    if not m:
        return None
    kind, lid, ref, n = m.group(1), m.group(2), m.group(3), int(m.group(4))
    if (kind in ("lesson", "quiz")) != (ref is None):          # G49 - a quiz is keyed by its lesson alone
        return None
    return kind, lid, ref, n


def _version_of(content_key: str) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]], Optional[str]]:
    """(the lesson record, the version the key names, its text now), or Nones."""
    p = parse_key(content_key)
    if not p:
        return None, None, None
    kind, lid, ref, n = p
    rec = load(lid)
    if not rec:
        return None, None, None
    if kind == "lesson":
        v = next((x for x in rec.get("versions", []) if x.get("version") == n), None)
        return rec, v, (review_text(rec, v) if v else None)
    if kind == "quiz":                                  # G49 (W1907) - the lesson's quiz, its versions kept here
        from agentic_core.religious_domain.authored_lessons import quiz as _qz
        v = next((x for x in (rec.get("quiz") or {}).get("versions", []) if x.get("version") == n), None)
        return rec, v, (_qz.quiz_text(rec, v) if v else None)
    ex = (rec.get("explanations") or {}).get(ref)
    v = next((x for x in (ex or {}).get("versions", []) if x.get("version") == n), None)
    return rec, v, (explanation_text(rec, ex, v) if v else None)


def decision_problem(content_key: str, scholar_id: str) -> Tuple[Optional[str], Dict[str, Any]]:
    """Before a decision on a lesson's or an explanation's version is recorded (scholar_review._decide_any): the version
    is in the store and was put to the scholars, its track is open, and the scholar is rostered for that track with a
    current spell (W1773's rule). Returns (why not, or None) and the fields the decision records (track, spell)."""
    ls = _ls()
    rec, v, _text = _version_of(content_key)
    if not v or v.get("state") != IN_REVIEW:
        return f"No version {content_key!r} has been put to the scholars.", {}
    if (rec or {}).get("author") is not None and str(scholar_id) == str(rec.get("author")):
        return SELF_DECIDES, {}                     # review 1 - never the author's own decision
    track = v.get("track")
    if track not in ls.open_track_ids():
        return f"This version's track is not open: {ls.tracks_said()}. Nothing was recorded.", {}
    on = _sr().roster().get(scholar_id)
    if not isinstance(on, dict) or track not in (on.get("tracks") or []):
        return (f"{scholar_id!r} is not rostered for this lesson's track: a decision on a lesson or an explanation "
                f"counts only from a scholar rostered for its track. Nothing was recorded."), {}
    spell = ls._spell_of(on, track)
    if not spell:
        return "This scholar's entry carries no current spell for this track. Nothing was recorded.", {}
    return None, {"track": track, "spell": spell}


def approval(content_key: str, text: str, track: Any, author: Any = None) -> Tuple[bool, str]:
    """Whether this exact text is shown to a learner, and the sentence said with it (the approver's name and date) or
    why it is withheld (published_body's own sentences first). Review 1: a decision by the text's own author (AUTHOR,
    the lesson's author's account name) shows nothing."""
    sr, ls = _sr(), _ls()
    _body_, state, why = sr.published_body(content_key, text)
    if state != sr.APPROVED:
        #  review 2 - a returned version is said as returned, without the scholar's note
        return False, (RETURNED if (sr.decision_of(content_key) or {}).get("state") == sr.REJECTED else why)
    if not sr.stands_on_seen_text(content_key, text):
        return False, NOT_ON_SEEN
    d = sr.decision_of(content_key) or {}
    if author is not None and str(d.get("reviewer_id")) == str(author):
        return False, SELF_DECIDES
    on = sr.roster().get(str(d.get("reviewer_id")))
    if (d.get("track") != track or not isinstance(on, dict) or track not in (on.get("tracks") or [])
            or ls._spell_of(on, track) != d.get("spell") or track not in ls.open_track_ids()):
        return False, NOT_ROSTERED_NOW
    #  W1906 - a lesson on one of the four tracks is shown only while that track is open: its texts' register rows
    #  permit teaching it and a scholar is rostered for it (authored_lessons/tracks.py)
    from agentic_core.religious_domain.authored_lessons import tracks as _tracks
    if str(track) in _tracks.TRACK_IDS and not _tracks.is_open(track):
        return False, TRACK_NOT_OPEN
    #  review 2 - probed: published_body's sentence names the scholar's roster id beside their name, and with sign-in on
    #  that id is the scholar's account name, so every learner was told the account that approves religious content. The
    #  learner is told the roster's name, the day and the footing, never the account
    return True, (f"Reviewed and approved by {on.get('name') or 'a scholar on the roster'} on "
                  f"{str(d.get('reviewed_at'))[:10]}" + (f" - {d['attestation']}." if d.get("attestation") else "."))


def _told(d: Dict[str, Any], to_author: bool) -> Dict[str, Any]:
    """Review 2 (2026-12-04) - one decision as it is told: to the author, which, when, by which scholar (the roster's
    name, never the account) and the note; to a review account's reviewer view, which and when only. Probed: both were
    told the scholar's roster id (with sign-in on, the account's name), the account that entered it, and the note."""
    told = {"decision": d.get("decision"), "at": d.get("at")}
    if to_author:
        on = _sr().roster().get(str(d.get("scholar_id")))
        told.update(scholar=(on.get("name") if isinstance(on, dict) and on.get("name") else
                             "a scholar no longer on the roster"), note=d.get("note"), body_hash=d.get("body_hash"))
    return told


def decisions(rec: Dict[str, Any], to_author: bool = True) -> List[Dict[str, Any]]:
    """Every decision on every version of the lesson and its explanations, in order, as the review store keeps them, told
    as _told tells them (to the author, or to a review account's reviewer view)."""
    sr = _sr()
    out = []
    for v in rec.get("versions", []):
        for d in sr.decisions_of(lesson_key(rec["id"], v["version"])):
            out.append({"of": f"version {v['version']}", **_told(d, to_author)})
    for ref, ex in sorted((rec.get("explanations") or {}).items()):
        for v in ex.get("versions", []):
            for d in sr.decisions_of(explanation_key(rec["id"], ref, v["version"])):
                out.append({"of": f"explanation of {ref}, version {v['version']}", **_told(d, to_author)})
    from agentic_core.religious_domain.authored_lessons import quiz as _qz          # G49 (W1907) - and its quiz
    for v in (rec.get("quiz") or {}).get("versions", []):
        for d in sr.decisions_of(_qz.quiz_key(rec["id"], v["version"])):
            out.append({"of": f"quiz, version {v['version']}", **_told(d, to_author)})
    return out


_SHOWN = ("version", "track", "objective", "passages", "tradition", "body")


def shown(rec: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], str, bool]:
    """(the version a learner is shown or None, the sentence said with it or why none is, whether a newer version is in
    review). Only a version put to the scholars is looked at; the latest approved one is shown."""
    vs = [v for v in rec.get("versions", []) if v.get("state") == IN_REVIEW]
    why = "This lesson has not been put to a scholar yet, so it is not shown."
    for i in range(len(vs) - 1, -1, -1):
        v = vs[i]
        ok, said = approval(lesson_key(rec["id"], v["version"]), review_text(rec, v), v.get("track"),
                            rec.get("author"))
        if ok:
            return {k: v.get(k) for k in _SHOWN}, said, i < len(vs) - 1
        if i == len(vs) - 1:
            why = said
    return None, why, False


def shown_explanations(rec: Dict[str, Any], verse: Optional[str] = None) -> List[Dict[str, Any]]:
    """The explanations of the lesson's passages a learner is shown (of one verse when named), each the latest version
    a scholar approved in its exact text, with the scholar's name and date."""
    out = []
    for ref, ex in sorted((rec.get("explanations") or {}).items()):
        if verse is not None and verse_of(ref) != verse:
            continue
        for v in reversed([x for x in ex.get("versions", []) if x.get("state") == IN_REVIEW]):
            ok, said = approval(explanation_key(rec["id"], ref, v["version"]), explanation_text(rec, ex, v),
                                v.get("track"), rec.get("author"))
            if ok:
                out.append({"lesson": rec["id"], "passage": ref, "version": v["version"], "body": v["body"],
                            "approved": said})
                break
    return out


def learner_view(rec: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    v, said, newer = shown(rec)
    if v is None:
        return None
    out = {"id": rec["id"], **v, "author": FORMER_AUTHOR if rec.get("author") is None else NAMED_AUTHOR,
           "approved": said, "explanations": shown_explanations(rec)}
    if newer:
        out["newer"] = NEWER_IN_REVIEW
    return out


def draft_view(rec: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """HOLD H09 - a review account's reviewer view: the latest version put to the scholars and not the one shown, and
    each explanation's latest version put to them and not approved, every one marked a draft; never a draft the author
    has not put to the scholars (that is the author's own), never the author's account name. None when there is none."""
    subs = [v for v in rec.get("versions", []) if v.get("state") == IN_REVIEW]
    shown_v = (shown(rec)[0] or {}).get("version")
    exs = []
    for ref, ex in sorted((rec.get("explanations") or {}).items()):
        evs = [v for v in ex.get("versions", []) if v.get("state") == IN_REVIEW]
        done = {x["version"] for x in shown_explanations(rec) if x["passage"] == ref}
        if evs and evs[-1]["version"] not in done:
            exs.append({"passage": ref, "version": evs[-1]["version"], "body": evs[-1]["body"], "marked": DRAFT_MARK})
    last = subs[-1] if subs else None
    if (last is None or last["version"] == shown_v) and not exs:
        return None
    base = {k: last.get(k) for k in _SHOWN} if last is not None and last["version"] != shown_v else {
        "version": None, "track": None, "objective": None, "passages": [], "tradition": None, "body": None}
    return {"id": rec["id"], **base, "state": IN_REVIEW, "explanations": exs,
            "author": FORMER_AUTHOR if rec.get("author") is None else NAMED_AUTHOR, "marked": DRAFT_MARK,
            "decisions": decisions(rec, to_author=False)}


def author_view(rec: Dict[str, Any]) -> Dict[str, Any]:
    """The author's own record whole: every version, every explanation, every decision, and what a learner is shown."""
    v, said, newer = shown(rec)
    return {**rec, "decisions": decisions(rec), "shown_version": (v or {}).get("version"), "shown_said": said,
            **({"newer": NEWER_IN_REVIEW} if newer else {})}


# ── erasure ──────────────────────────────────────────────────────────────────────────────────────────────────────
def _ever_shown(content_key: str) -> bool:
    """Whether a decision on this key ever approved it on a footing a learner is shown (entered at /decide, by the
    scholar's own account or the Owner for the named scholar, with the fingerprint of the text it approved)."""
    sr = _sr()
    return any(d.get("decision") == "approved" and d.get("attestation") in sr.TAJWID_FOOTINGS
               and d.get("seen_hash") and d.get("seen_hash") == d.get("body_hash") for d in sr.decisions_of(content_key))


def erase_person(name: str) -> int:
    """agentic_core.retention.erase's eraser for the lesson store (the naming has its own, unname_author): every version
    of theirs no scholar ever approved removed (an undecided one withdrawn from the scholars' queue); a version a
    scholar approved kept, its author shown as a former author. Returns how many versions were removed."""
    from agentic_core.config import store_lock
    n = 0
    d = _dir()                          # the store's one writer names its place (the retention walk reads _dir)
    withdraw = []
    for p in sorted(d.glob("L-*.json")):
        with store_lock(p):
            try:
                rec = load(p.stem)
            except Exception:               # noqa: BLE001 - a record not read whole is left as it is, and said
                continue
            if not rec or rec.get("author") != name:
                continue
            kept = []
            for v in rec.get("versions", []):
                k = lesson_key(rec["id"], v["version"])
                if v.get("state") == IN_REVIEW and _ever_shown(k):
                    kept.append(v)
                else:
                    n += 1
                    withdraw.append(k)
            exs = {}
            for ref, ex in (rec.get("explanations") or {}).items():
                ev = []
                for v in ex.get("versions", []):
                    k = explanation_key(rec["id"], ref, v["version"])
                    if v.get("state") == IN_REVIEW and _ever_shown(k):
                        ev.append(v)
                    else:
                        n += 1
                        withdraw.append(k)
                if ev:
                    exs[ref] = {**ex, "versions": ev}
            from agentic_core.religious_domain.authored_lessons import quiz as _qz      # G49 (W1907) - its quiz too
            qv = []
            for v in (rec.get("quiz") or {}).get("versions", []):
                k = _qz.quiz_key(rec["id"], v["version"])
                if v.get("state") == IN_REVIEW and _ever_shown(k):
                    qv.append(v)
                else:
                    n += 1
                    withdraw.append(k)
            if qv:
                rec["quiz"] = {"versions": qv}
            else:
                rec.pop("quiz", None)
            if not kept and not exs and not qv:
                p.unlink()
                continue
            rec.update(versions=kept, explanations=exs, author=None, author_id=None, author_shown=FORMER_AUTHOR,
                       author_erased_at=_now())
            _save(rec)
    _sr().withdraw_undecided(withdraw)
    _sr().erase_texts(withdraw)          # review 2 - a decided text no learner was shown: its words go, its decision stays
    return n


def export_of(user: Any) -> List[Dict[str, Any]]:
    """The lessons this account wrote as a named author, whole (in the account's own export)."""
    if not isinstance(user, dict) or not user.get("username"):
        return []
    return [author_view(r) for r in every() if _mine(r, user)]


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="authored_lessons.store",
                                 description="The Owner's command: name or unname a lesson author.")
    sub = ap.add_subparsers(dest="what", required=True)
    for w in ("name-author", "unname-author"):
        n = sub.add_parser(w)
        n.add_argument("account")
        n.add_argument("--confirm", required=True, help="the account's name typed again")
    sub.add_parser("show", help="who is named, and when")
    a = ap.parse_args(argv)
    if a.what == "show":
        print("\n".join(f"{k} named {v.get('named_at')} by {v.get('named_by')}" for k, v in authors().items())
              or "no author is named")
        return 0
    if a.confirm != a.account:
        print("the name typed again does not match, so nothing was written")
        return 1
    if a.what == "unname-author":
        print("unnamed" if unname_author(a.account) else "that account is not named an author; nothing was written")
        return 0
    rec, why = name_author(a.account)
    if rec is None:
        print(f"not named: {why}")
        return 1
    print(f"{a.account} is named a lesson author from {rec['named_at']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
