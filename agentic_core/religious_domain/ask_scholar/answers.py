"""THE ANSWERS KEPT, A SCHOLAR'S LATER REVIEW AND EVERY EDIT (P6.17 clause 4; W1955; FU-2154 for this kind).

An adult's answer that was shown is kept (STORE, in the data folder, one whole-file replace under its lock: W1517) so
that its asker can read it again and a scholar on the roster can spot-check it later. A blocked answer, a refusal and
anything a child asked are never kept. A record: the asker (name and id), when, the question, its type, the sources it
cites (each span's text and credit) and its VERSIONS: version 1 is the platform model's draft; a scholar's edit is a new
version in the scholar's own typed words (never Arabic script: a passage by reference only), and no version is ever
changed or removed. A REVIEW names the scholar (the roster's name) and the date, the version it read and its verdict;
it is a later spot-check, never a gate before the asker saw the answer.

FU-2154 (this kind): a review carries the fingerprint (seen_hash) of the version the scholar was shown, and is refused
when it is missing or is not the latest version's (an edit between the reading and the review), nothing written.
A review is entered only by the scholar's own plain account with sign-in on (scholar_review's checks: never a tester's,
one of the Owner's review accounts, the administrator's or a child's), or by the Owner on the named scholar's behalf
with sign-in off (attested, not verified).

Read by: the asker (by name and id) and a scholar on the roster (to spot-check); anyone else, the administrator among
them, is answered as if no such answer existed (404): religious content is a scholar's to review, never an operator's.
With the asker's account erased, their name and question are taken out (erase_person); nothing is deleted.
"""
from __future__ import annotations

import time
import uuid
from typing import Any, Callable, Dict, List, Optional

STORE = "ask_scholar_ai_answers.json"
NOTE_MOST = 1000
SENTENCE_MOST = 600
MOST_SENTENCES = 8
VERDICTS = ("agrees", "corrected", "does_not_agree")
NOT_FOUND = "No answer of that id is yours to read, so nothing was read."
NOT_SEEN = ("A review is entered on the version the scholar was shown: send that version's fingerprint (seen_hash, "
            "the body_hash the answer gave). Nothing was recorded.")
CHANGED = ("The answer was edited after it was shown: the fingerprint sent is not its latest version's, so nothing was "
           "recorded. Read it again and review that version.")
BAD = ("Nothing was recorded: a review is a scholar id, the fingerprint seen, a verdict (agrees, corrected or "
       f"does_not_agree), an optional note (at most {NOTE_MOST} characters) and, for 'corrected', the corrected "
       f"sentences (1 to {MOST_SENTENCES}, each at most {SENTENCE_MOST} characters, no Arabic script: a passage by "
       "reference).")
MODEL = "the platform's own model"


class Refusal(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def _path():
    from agentic_core.config import data_path
    return data_path(STORE)


def read() -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        d = read_json_strict(_path(), lambda: {"answers": []}, expect=dict)
    except StoreUnavailable:
        raise Refusal(503, "the answers store could not be read whole; nothing was read or written") from None
    if set(d) != {"answers"} or not isinstance(d["answers"], list):
        raise Refusal(503, "the answers store could not be read whole; nothing was read or written")
    return d


def change(fn: Callable[[Dict[str, Any]], Any]) -> Any:
    from agentic_core.config import atomic_write_json, store_lock
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        d = read()
        out = fn(d)
        atomic_write_json(p, d)
    return out


def body(sentences: List[Dict[str, Any]]) -> str:
    return " ".join(s["text"] + "".join(f" [{c}]" for c in s.get("cites") or []) for s in sentences)


def body_hash(sentences: List[Dict[str, Any]]) -> str:
    from agentic_core.api import scholar_review as _sr
    return _sr.body_hash(body(sentences))


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def keep(user: Dict[str, Any], question: str, kind: str, sentences: List[Dict[str, Any]],
         sources: List[Dict[str, Any]]) -> str:
    """Keep a shown answer; its id."""
    aid = "AA-" + uuid.uuid4().hex[:16]
    rec = {"id": aid, "asker": user.get("username"), "asker_id": str(user.get("user_id") or ""), "asked_at": _now(),
           "question": question, "type": kind, "sources": sources,
           "versions": [{"version": 1, "by": MODEL, "at": _now(), "sentences": sentences,
                         "body_hash": body_hash(sentences)}],
           "reviews": []}
    change(lambda d: d["answers"].append(rec))
    return aid


def _reader(user: Any) -> str:
    from agentic_core.api import scholar_review as _sr
    from agentic_core.auth import core as _core
    if not _core.auth_enabled():
        return "everyone"
    if isinstance(user, dict) and _sr.on_roster(user) and not _core.is_child_account(user):
        return "everyone"
    return "own"


def _mine(rec: Dict[str, Any], user: Any) -> bool:
    #  by the record's account id only (auth/owner_ids' rule: never a name compared by hand)
    return isinstance(user, dict) and bool(rec.get("asker_id")) and rec.get("asker_id") == str(user.get("user_id") or "")


def view(rec: Dict[str, Any]) -> Dict[str, Any]:
    """An answer as it is shown: the latest version, every earlier one, and each review with its scholar and date."""
    from agentic_core.api import scholar_review as _sr
    latest = rec["versions"][-1]
    names = _sr.roster()
    reviews = []
    for r in rec.get("reviews") or []:
        name = (names.get(r["scholar_id"]) or {}).get("name") or r.get("scholar_name") or r["scholar_id"]
        reviews.append({**r, "said": f"Reviewed by {name} on {str(r['at'])[:10]} (version {r['version']}): "
                                     f"{r['verdict'].replace('_', ' ')}" + (f". {r['note']}" if r.get("note") else "")
                                     + f". {r.get('attestation') or ''}".rstrip(". ") + "."})
    return {"id": rec["id"], "asked_at": rec["asked_at"], "question": rec["question"], "type": rec["type"],
            "sentences": latest["sentences"], "version": latest["version"], "by": latest["by"],
            "body_hash": latest["body_hash"], "sources": rec["sources"], "versions": rec["versions"],
            "reviews": reviews, "reviewed": bool(reviews)}


def listed(user: Any) -> List[Dict[str, Any]]:
    who = _reader(user)
    xs = [r for r in read()["answers"] if who == "everyone" or _mine(r, user)]
    return [{"id": r["id"], "asked_at": r["asked_at"], "type": r["type"], "version": r["versions"][-1]["version"],
             "reviewed": bool(r.get("reviews"))} for r in sorted(xs, key=lambda r: r["asked_at"], reverse=True)]


LISTED_FOR_A_SCHOLAR = ("Every kept AI answer, for a scholar on the roster to spot-check: a review is recorded under the "
                        "scholar's name and date, is never a gate, and who asked is not shown.")
LISTED_AS_OWN = "Your own kept answers only."


def for_a_scholar(user: Any) -> Dict[str, Any]:
    """G81 (FU-2997) - whether listed(USER) is the scholar's list (a roster account's with sign-in on; with sign-in off,
    where the Owner enters a named scholar's review, once a scholar is on the roster), and the sentence said with it."""
    from agentic_core.api import scholar_review as _sr
    as_scholar = _reader(user) == "everyone" and not _sr.roster_is_empty()
    return {"as_scholar": as_scholar, "basis": LISTED_FOR_A_SCHOLAR if as_scholar else LISTED_AS_OWN}


def one(aid: str, user: Any) -> Dict[str, Any]:
    who = _reader(user)
    rec = next((r for r in read()["answers"] if r.get("id") == aid), None)
    if rec is None or not (who == "everyone" or _mine(rec, user)):
        raise Refusal(404, NOT_FOUND)
    return view(rec)


def _sentences(xs: Any, cites_of: Dict[int, List[str]]) -> List[Dict[str, Any]]:
    from agentic_core.religious_domain.ask_scholar import support_check as _sc
    if not isinstance(xs, list) or not 1 <= len(xs) <= MOST_SENTENCES:
        raise Refusal(422, BAD)
    out = []
    for i, t in enumerate(xs):
        if not isinstance(t, str) or not t.strip() or len(t) > SENTENCE_MOST or _sc.holds_arabic(t):
            raise Refusal(422, BAD)
        out.append({"text": " ".join(t.split()), "cites": cites_of.get(i, []), "by": "the scholar, typed"})
    return out


def review(aid: str, doc: Any, scholar_id: str, entered_by: str, attestation: str) -> Dict[str, Any]:
    """Record a scholar's review of the latest version (an edit when 'corrected'); every version and review kept."""
    from agentic_core.api import scholar_review as _sr
    if not isinstance(doc, dict) or doc.get("verdict") not in VERDICTS:
        raise Refusal(422, BAD)
    note = doc.get("note") or ""
    if not isinstance(note, str) or len(note) > NOTE_MOST or _is_arabic(note):
        raise Refusal(422, BAD)
    seen = str(doc.get("seen_hash") or "").strip()
    if not seen:
        raise Refusal(409, NOT_SEEN)
    entry = _sr.roster().get(scholar_id)
    if not isinstance(entry, dict):
        raise Refusal(409, f"{scholar_id!r} is not on the scholar roster, so nothing was recorded.")

    def go(d):
        rec = next((r for r in d["answers"] if r.get("id") == aid), None)
        if rec is None:
            raise Refusal(404, NOT_FOUND)
        latest = rec["versions"][-1]
        if latest["body_hash"] != seen:
            raise Refusal(409, CHANGED)
        version = latest["version"]
        if doc["verdict"] == "corrected":
            cites = {i: s.get("cites") or [] for i, s in enumerate(latest["sentences"])}
            new = _sentences(doc.get("sentences"), cites)
            rec["versions"].append({"version": version + 1, "by": f"{entry.get('name') or scholar_id}, a scholar on "
                                    "the roster, typed", "at": _now(), "sentences": new, "body_hash": body_hash(new)})
        elif doc.get("sentences") is not None:
            raise Refusal(422, BAD)
        rec.setdefault("reviews", []).append({"scholar_id": scholar_id, "scholar_name": entry.get("name"),
                                              "at": _now(), "version": version, "verdict": doc["verdict"],
                                              "note": " ".join(note.split()) or None, "seen_hash": seen,
                                              "entered_by": entered_by, "attestation": attestation})
        return view(rec)
    return change(go)


def _is_arabic(t: str) -> bool:
    from agentic_core.religious_domain.ask_scholar import support_check as _sc
    return _sc.holds_arabic(t)


ERASED = "an erased account"
ERASED_WORDS = "taken out: its asker's account was erased"


def erase_hook(name, acct) -> int:
    return erase_person(str(name or ""), (acct or {}).get("user_id") if isinstance(acct, dict) else None)


def erase_person(name: str, uid: Optional[str] = None) -> int:
    """The asker's name replaced by ERASED on every answer they asked and their question taken out; the answer's
    versions and any scholar's review are kept (nothing is deleted). Returns records changed."""
    if not name or not _path().exists():
        return 0

    def go(d):
        n = 0
        for r in d["answers"]:
            if r.get("asker") == name and (uid is None or not r.get("asker_id") or r.get("asker_id") == str(uid)):
                r.update({"asker": ERASED, "asker_id": "", "question": ERASED_WORDS})
                n += 1
        return n
    return change(go)


def export_of(name: str) -> Optional[List[Dict[str, Any]]]:
    if not _path().exists():
        return None
    xs = [view(r) for r in read()["answers"] if r.get("asker") == name]
    return xs or None
