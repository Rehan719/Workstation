"""COMPLAINTS ABOUT HOW A PERSON'S DATA IS USED (G176, FU-3489): the one store, and what may be done with it.

Anyone may make one, with an account or without. What is kept of a complaint: the words typed, a way to reach the person
only if they gave one, when it came, and each step taken with who took it and when. Never kept with it: the account of a
person who happened to be signed in, or the network address it came from.

THE REFERENCE AND THE KEY. A complaint is named by a random reference. The key beside it is made as an invitation's link
is (agentic_core/auth/invite.py: the same number of random bytes, the same shape, only its SHA-256 stored, compared in
constant time against every record) and shown once. A wrong reference, a wrong key, a complaint that is not there and
text that is no key at all get one answer.

STATES. received -> being looked into -> answered; an answer may be put right by a later one, and every earlier answer
stays. removed: the words, the way to reach the person, the notes and the answers are taken out, and the reference and
the dated steps stay. Nothing reads the clock to move a complaint, and no model reads one.

TWO WAYS THE WORDS COME OUT. An administrator removes one complaint's words when the person asks (the reference typed
again; journalled, so a restore of an older snapshot takes them out again: erase_person.SELF_DELETE_HOOKS). And the
erasure of an account takes out every complaint whose way to be reached is that account's name or email address
(erase_person.HOOKS). A complaint that gave no way to be reached names no account, so only the first way finds it,
and no account's erasure can say it was somebody's: the page tells the person how to ask.
"""
from __future__ import annotations

import hmac
import re
import secrets
import time
from typing import Any, Callable, Dict, List, Optional

STORE = "data_complaints.json"
WORDS_LEAST, WORDS_MOST = 10, 3000
CONTACT_MOST = 200
NOTE_MOST = 2000
WHY_LEAST, WHY_MOST = 5, 300
#  how many complaints wait at once. The store is rewritten whole at each step, so a bound that no stranger can move keeps
#  it readable; one that is answered or removed does not count, so answering opens room and an old answer never has to be
#  destroyed for it. The last KEPT_FOR_ACCOUNTS places are for people who are signed in: accounts are an administrator's to
#  make, so strangers who fill the rest do not shut the door on them
KEPT_MOST = 1000
KEPT_FOR_ACCOUNTS = 100

RECEIVED, LOOKING, ANSWERED, REMOVED = "received", "being looked into", "answered", "removed"
STATES = (RECEIVED, LOOKING, ANSWERED, REMOVED)
#  what an administrator may record as the outcome, in the words the person reads
OUTCOMES = {
    "agreed": "We agree with your complaint.",
    "partly_agreed": "We agree with part of your complaint.",
    "not_agreed": "We do not agree with your complaint.",
    "not_about_data": "This was not about how a person's data is used here.",
}
SOMEONE = "an administrator"
_ALPHABET = "ABCDEFGHJKMNPQRSTVWXYZ23456789"       # no letter or figure that reads as another
_REFERENCE = re.compile(r"DC-[A-Z0-9]{5}-[A-Z0-9]{5}-[A-Z0-9]{5}")
#  every control character but a new line and a tab; C1 with them
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")


class Refused(Exception):
    """Nothing was kept or changed; `status` is the answer's, `why` its sentence."""

    def __init__(self, status: int, why: str):
        self.status, self.why = status, why
        super().__init__(why)


#  G194 (FU-3594) - A CHILD'S COMPLAINT, made from child mode, may hold what a child would tell nobody else, so its words follow
#  a child's rules and not the ordinary ones: the safeguarding lead reads, answers and removes it, and nobody else; another
#  administrator sees that it waits. The row says that a child made it (never which), and the callers say who the lead is.
FOR_THE_LEAD = ("A child made this complaint, so only the safeguarding lead reads and answers it. While no lead is known, "
                "nobody can: the Safeguarding page says how to name one.")
#  review 1 of G194 - unless the child said that it is about the lead: then the lead is shown nothing of it, not even that it is
#  there, and any other administrator reads and answers it, as they do an adult's.


def _kept_from(r: Dict[str, Any], lead: bool) -> bool:
    """Whether this caller is the one a child's complaint is about."""
    return lead and r.get("about_the_lead") is True


def _not_for(r: Dict[str, Any], lead: bool) -> bool:
    """Whether its words are the safeguarding lead's alone, and this caller is not the lead."""
    return bool(r.get("from_a_child")) and not lead and r.get("about_the_lead") is not True


UNREAD = "The complaints could not be read whole, so nothing was shown or changed."
FULL = ("This page cannot take another complaint now: the number it can keep has been reached. Nothing you typed was "
        "kept. This page names a regulator you can ask instead.")
NOT_WRITTEN = "This could not be written, so nothing was kept or changed. Try again later."
NO_SUCH = "No complaint here has that reference and key. Check both, whole, as they were shown to you."
NONE_BY_THAT = "No complaint has that reference."
MOVED = "This complaint has moved on since you read it. Read it again; nothing was changed."
GONE = "What this complaint said has been removed, so nothing more can be added to it."


def _path():
    from agentic_core.config import data_path
    return data_path(STORE)


def _read() -> List[Dict[str, Any]]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        rows = read_json_strict(_path(), list, expect=list)
    except StoreUnavailable:
        raise Refused(503, UNREAD) from None
    if not all(isinstance(r, dict) for r in rows):
        raise Refused(503, UNREAD)
    return rows


def _change(fn: Callable[[List[Dict[str, Any]]], Any]) -> Any:
    """Read whole, change, write whole, under the store's lock. fn raising leaves the store as it was."""
    from agentic_core.config import atomic_write_json, store_lock
    p = _path()
    try:
        with store_lock(p):
            rows = _read()
            out = fn(rows)
            atomic_write_json(p, rows)
            return out
    except OSError:                                # a full disk, or the lock not had in time: the old file is whole
        raise Refused(503, NOT_WRITTEN) from None


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def clean(value: Any, what: str, least: int, most: int) -> str:
    """Typed text as it is kept: text that can be written, without control characters, within its bounds. The refusal
    never repeats what was typed."""
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise Refused(422, f"{what} is sent as text. Nothing was kept.")
    text = value.replace("\r\n", "\n").replace("\r", "\n").strip()
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        raise Refused(422, f"{what} holds a character that is not text. Nothing was kept.") from None
    if _CONTROL.search(text):
        raise Refused(422, f"{what} holds a character that is not text. Nothing was kept.")
    if len(text) < least:
        raise Refused(422, f"{what} needs at least {least} characters. Nothing was kept.")
    if len(text) > most:
        raise Refused(422, f"{what} can be at most {most} characters. Nothing was kept.")
    return text


def _new_reference() -> str:
    part = lambda: "".join(secrets.choice(_ALPHABET) for _ in range(5))     # noqa: E731
    return f"DC-{part()}-{part()}-{part()}"


def _step(did: str, by: str, by_id: Optional[str] = None) -> Dict[str, Any]:
    return {"did": did, "at": _now(), "by": by, **({"by_account_id": by_id} if by_id else {})}


def typed(words: Any, contact: Any = None) -> tuple:
    """The words and the way to reach the person as they are kept, or Refused(422)."""
    return clean(words, "Your complaint", WORDS_LEAST, WORDS_MOST), clean(contact, "The way to reach you", 0, CONTACT_MOST)


def make(words: Any, contact: Any = None, signed_in: bool = False, from_a_child: bool = False,
         about_the_lead: bool = False) -> Dict[str, str]:
    """Keep one complaint. The key is in this answer only: the store holds its SHA-256. `signed_in` chooses the bound and
    is not kept. `from_a_child` is kept: it decides who may read the words."""
    from agentic_core.auth import invite
    text, reach = typed(words, contact)
    most = KEPT_MOST if signed_in else KEPT_MOST - KEPT_FOR_ACCOUNTS
    key = secrets.token_urlsafe(invite.TOKEN_BYTES)

    def add(rows):
        if sum(1 for r in rows if r.get("state") in (RECEIVED, LOOKING)) >= most:
            raise Refused(503, FULL)
        held = {r.get("reference") for r in rows}
        ref = _new_reference()
        while ref in held:
            ref = _new_reference()
        first = _step(RECEIVED, "the person who complained")
        rows.append({"reference": ref, "key_sha256": invite._digest(key), "received_at": first["at"], "words": text,
                     "contact": reach or None, "state": RECEIVED, "steps": [first], "answers": [], "from_a_child": from_a_child is True,
                     **({"about_the_lead": True} if from_a_child is True and about_the_lead is True else {})})
        return {"reference": ref, "received_at": first["at"]}
    return {**_change(add), "key": key}


def _found_by_key(rows, reference: Any, key: Any) -> Optional[Dict[str, Any]]:
    """The complaint this reference AND this key are for, or None whatever the reason. Every stored key's hash is
    compared, each in constant time, whether or not the reference is one that is held."""
    from agentic_core.auth import invite
    ref = reference.strip().upper() if isinstance(reference, str) else ""
    k = key.strip() if isinstance(key, str) else ""
    #  text that is no key is compared all the same, as a digest no key has
    given = (invite._digest(k) if invite._TOKEN_SHAPE.fullmatch(k) else "0" * 64).encode("ascii")
    asked = (ref if _REFERENCE.fullmatch(ref) else "-").encode("ascii")
    hit = None
    for r in rows:
        same_key = hmac.compare_digest(str(r.get("key_sha256") or "").encode("utf-8"), given)
        same_ref = hmac.compare_digest(str(r.get("reference") or "").encode("utf-8"), asked)
        if same_key and same_ref and hit is None:
            hit = r
    return hit


def read_by_key(reference: Any, key: Any) -> Optional[Dict[str, Any]]:
    """What the person who holds the reference and the key reads: the state, the dated steps and the answers. Never an
    administrator's name or note, and never the complaint's own words or the way to reach them (a key that leaked would
    hand those over)."""
    r = _found_by_key(_read(), reference, key)
    if r is None:
        return None
    return {"reference": r["reference"], "received_at": r["received_at"], "state": r["state"],
            "steps": [{"did": s.get("did"), "at": s.get("at"), **({"why": s["why"]} if s.get("why") else {})} for s in r.get("steps") or []],
            "answers": [{"at": a.get("at"), "outcome": OUTCOMES.get(a.get("outcome"), ""), "answer": a.get("answer")}
                        for a in r.get("answers") or []]}


def _shown(r: Dict[str, Any], lead: bool = False) -> Dict[str, Any]:
    """An administrator's view: everything but the key's hash. `turn` is what a step must name to be taken. Of a child's,
    to anyone but the safeguarding lead, that it is there and what stands, and no word of it."""
    out = {**{k: v for k, v in r.items() if k != "key_sha256"}, "turn": len(r.get("steps") or [])}
    if _not_for(r, lead):
        out.update(words=None, contact=None, answers=[], for_the_lead=FOR_THE_LEAD,
                   steps=[{k: v for k, v in s.items() if k not in ("note", "why")} for s in r.get("steps") or []])
    return out


def _may_act(r: Dict[str, Any], lead: bool) -> None:
    if _kept_from(r, lead):
        raise Refused(404, NONE_BY_THAT)
    if _not_for(r, lead):
        raise Refused(403, FOR_THE_LEAD + " Nothing was changed.")


def listed(show: str = "waiting", offset: int = 0, most: int = 50, lead: bool = False) -> Dict[str, Any]:
    """An administrator's list. Waiting ones come oldest first, so later ones never push an older one out of sight."""
    rows = [r for r in _read() if not _kept_from(r, lead)]
    waiting = [r for r in rows if r.get("state") in (RECEIVED, LOOKING)]
    done = [r for r in rows if r.get("state") not in (RECEIVED, LOOKING)][::-1]
    chosen = waiting if show == "waiting" else done
    offset = max(0, offset)
    return {"complaints": [_shown(r, lead) for r in chosen[offset:offset + most]], "waiting": len(waiting),
            "finished": len(done), "more_not_shown": max(0, len(chosen) - offset - most), "offset": offset,
            "kept_most": KEPT_MOST, "kept": sum(1 for r in rows if r.get("state") != REMOVED)}


def waiting() -> List[Dict[str, str]]:
    """The references and dates of what waits on an administrator (agentic_core/api/waiting.py): never the words."""
    return [{"reference": str(r.get("reference")), "since": str((r.get("steps") or [{}])[-1].get("at") or ""),
             "state": str(r.get("state")), "from_a_child": r.get("from_a_child") is True,
             "about_the_lead": r.get("about_the_lead") is True} for r in _read() if r.get("state") in (RECEIVED, LOOKING)]


def _one(rows, reference: str) -> Dict[str, Any]:
    r = next((x for x in rows if x.get("reference") == reference), None)
    if r is None:
        raise Refused(404, NONE_BY_THAT)
    return r


def _at_turn(r: Dict[str, Any], turn: Any) -> None:
    if r.get("state") == REMOVED:
        raise Refused(409, GONE)
    if turn != len(r.get("steps") or []):
        raise Refused(409, MOVED)


def look(reference: str, turn: int, note: Any, by: str, by_id: Optional[str], lead: bool = False) -> Dict[str, Any]:
    """An administrator says they are looking into it, with what they looked at (theirs, never the person's to read)."""
    text = clean(note, "The note", 0, NOTE_MOST)

    def run(rows):
        r = _one(rows, reference)
        _may_act(r, lead)
        _at_turn(r, turn)
        if r["state"] == ANSWERED:
            raise Refused(409, "This complaint is answered. To put the answer right, record another answer.")
        r["steps"].append({**_step(LOOKING, by, by_id), **({"note": text} if text else {})})
        r["state"] = LOOKING
        return _shown(r, lead)
    return _change(run)


def answer(reference: str, turn: int, outcome: Any, words: Any, by: str, by_id: Optional[str],
           lead: bool = False) -> Dict[str, Any]:
    """The outcome and the answer the person reads. A second one puts the first right; the first is kept and shown."""
    if not isinstance(outcome, str) or outcome not in OUTCOMES:
        raise Refused(422, "The outcome is one of: " + ", ".join(OUTCOMES) + ". Nothing was changed.")
    text = clean(words, "The answer", WORDS_LEAST, WORDS_MOST)

    def run(rows):
        r = _one(rows, reference)
        _may_act(r, lead)
        _at_turn(r, turn)
        step = _step(ANSWERED, by, by_id)
        r["steps"].append(step)
        r["answers"].append({"at": step["at"], "outcome": outcome, "answer": text, "by": by,
                             **({"by_account_id": by_id} if by_id else {})})
        r["state"] = ANSWERED
        return _shown(r, lead)
    return _change(run)


def _take_out(r: Dict[str, Any], by: str, by_id: Optional[str], why: str = "") -> None:
    r["words"], r["contact"], r["answers"] = None, None, []
    for s in r["steps"]:
        s.pop("note", None)
    r["steps"].append({**_step(REMOVED, by, by_id), **({"why": why} if why else {})})
    r["state"] = REMOVED


def remove(reference: str, typed: Any, by: str, by_id: Optional[str], why: Any = None, lead: bool = False) -> Dict[str, Any]:
    """Take out what the complaint said. It cannot be undone, so the reference is typed again. G194 (FU-3593): and why is
    said; it stays with the step, and the person who complained reads it."""
    if typed != reference:
        raise Refused(409, "Type the complaint's reference again, exactly, to remove what it said. Nothing was changed.")
    said = clean(why, "Why it is removed", WHY_LEAST, WHY_MOST)

    def run(rows):
        r = _one(rows, reference)
        _may_act(r, lead)
        if r.get("state") == REMOVED:
            raise Refused(409, GONE)
        _take_out(r, by, by_id, said)
        return _shown(r, lead)
    out = _change(run)
    from agentic_core.auth import erase_person
    out["journal"] = erase_person.journal_self_deleted(STORE, reference, reference, "complaint")
    return out


def replay_removal(reference: str, _same: str, _at: str, _part: str) -> int:
    """erase_person.SELF_DELETE_HOOKS: a restore brought back what a removal took out, so it is taken out again."""
    if not _path().exists():
        return 0

    def run(rows):
        r = next((x for x in rows if x.get("reference") == reference and x.get("state") != REMOVED), None)
        if r is None:
            return 0
        _take_out(r, "the erasure journal, after a restore", None)
        return 1
    return _change(run)


def erase_hook(name, acct) -> int:
    """erase_person.HOOKS: every complaint whose way to be reached is this account's name, or holds its email address.
    The words are not searched: a complaint that names this person may be somebody else's. And an erased administrator's
    name and id are taken off the steps and answers they recorded, which stay with their dates."""
    from agentic_core import retention
    if not _path().exists():
        return 0
    held = {str(v).strip().casefold() for v in (name, (acct or {}).get("email")) if v and str(v).strip()}
    mails = [re.compile(r"(?<![\w.+-])" + re.escape(v) + r"(?![\w-]|\.\w)") for v in held if "@" in v]

    def theirs(contact) -> bool:
        c = str(contact or "").strip().casefold()
        return bool(c) and (c in held or any(m.search(c) for m in mails))

    def run(rows):
        n, uid = 0, (acct or {}).get("user_id")
        for r in rows:
            marks = [m for m in [*(r.get("steps") or []), *(r.get("answers") or [])]
                     if uid and m.get("by_account_id") == uid]   # by the id alone: a name may be another account's later
            for m in marks:
                m["by"] = "an erased account"
                m.pop("by_account_id", None)
            n += bool(marks)
            if r.get("state") != REMOVED and theirs(r.get("contact")):
                _take_out(r, "the erasure of an account", None)
                n += 1
        return n
    try:
        return _change(run)
    except Refused as exc:
        raise retention.Refused(f"the data complaints were not changed: {exc.why}") from None
