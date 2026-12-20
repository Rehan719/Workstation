"""THE EDUCATOR'S NOTE PINNED TO A WORD, AND THE EDUCATOR'S ATTESTATION (W1828, merged round M44; P5.17 clause 4).

1. THE NOTE PINNED TO A WORD. The circle's educator (named by the Owner's own command, W1777) pins a note to a word
   of a passage assigned to one learner of their circle: the word is named by the assignment's passage id and the
   word's number in the verse (1 for the first word), never by a typed word, so no Arabic is typed or kept here (a
   note carrying Arabic script, as typed or after NFKC folding, is refused). Only that learner reads it, beside the
   passage of that assignment; the educator sees the notes they pinned for learners still in their circle whose
   opt-in stands. Facts only: the note is the educator's own words (role educator_words), with no field for a score,
   a mark of a mistake or a judgement of a recitation. The learner may delete it from their view at any time
   (it is taken out of the store). Another learner, another account and an unknown id are answered alike.
2. THE ATTESTATION. The educator records an attestation for a learner of their circle, under the educator's own name:
   what was attested, in the educator's own words, and the day. The sentence the platform shows around it (WORDING)
   is held: until a scholar on the review store's roster has approved that exact wording at its version
   (WORDING_KEY, through agentic_core/api/scholar_review.py's gate), the record is kept and shown only to the
   educator, with WORDING_HELD. Once approved, the learner sees it with the wording and that a scholar on the roster
   reviewed it; the scholar is never named here. The platform never attests: no tester's, AI tester's or review
   account's decision opens the wording, only the roster's scholar through the gate.
Everything is kept in the teaching circle's one store (circle.STORE, its later parts word_notes and attestations),
read whole and written whole under its lock; the circle's leave, the learner's own delete, the learner's export and
the account erasure each reach them (circle_extras/store.py). Not a route module.
"""
from __future__ import annotations

import datetime as _dt
from typing import Any, Dict, List, Optional

from agentic_core.religious_domain import circle as _ci
from agentic_core.religious_domain.circle_extras import gate as _gate

WORD_MOST = 300                      # a word's number in its verse: a whole number from 1 (no verse is this long)
WORD_NOTE_CAP = 1000
ATTESTED_CAP = 500
WORDING_VERSION = 1
WORDING_KEY = f"circle-attestation-wording:v{WORDING_VERSION}"
WORDING_SURFACE = "circle-attestation-wording"
WORDING = ("An attestation recorded by the circle's educator, whom the Owner named, under the educator's own name and "
           "in the educator's own words, with the day it was given. It is the educator's own statement about this "
           "learner's study with them, not this platform's: nothing here hears, judges or scores a recitation, and "
           "it is not a certificate.")
WORDING_HELD = "not shown to the learner until a scholar has reviewed this wording"
WORDING_REVIEWED = ("the sentence around this attestation was reviewed and approved, word for word, by a scholar on "
                    "the platform's review roster")
WORD_SAID = (f"word is the word's number in the verse, a whole number from 1 to {WORD_MOST}: a word is named by its "
             "number, never typed. Nothing was kept.")
NOTE_SAID = f"a note is 1 to {WORD_NOTE_CAP} characters of the educator's own words. Nothing was kept."
ATTESTED_SAID = f"an attestation is 1 to {ATTESTED_CAP} characters of the educator's own words. Nothing was kept."
DAY_SAID = "on is the day it was given (YYYY-MM-DD), not after today. Nothing was kept."
NOTES_BASIS = ("notes your circle's educator pinned to a word of a passage they assigned you, in the educator's own "
               "words: facts and guidance only, never a score, a mark of a mistake or a judgement of your recitation; "
               "yours to delete from your view at any time")


def _int_in(v: Any, lo: int, hi: int) -> Optional[int]:
    return v if isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi else None


def _words(text: Any, cap: int, said: str) -> str:
    t = text.strip() if isinstance(text, str) else ""
    if not t or len(t) > cap:
        raise _ci.Refusal(422, said)
    _ci._no_arabic(t)
    return t


def _no_tester(user: dict) -> None:
    why = _ci._a_tester(user)
    if why:
        raise _ci.Refusal(403, why)


def _learner_of_the_circle(user: dict, learner: str, cid: Optional[str] = None) -> dict:
    """The learner named, found in the caller's own circle first (anyone else is answered as before), then one both
    holds open for, an adult whose access stands and whose opt-in stands now."""
    d0 = _ci._read()
    c0 = _ci._circle_viewed(d0, user, cid, learner=learner)        # G51 (FU-2906): the circle viewed, not the first
    if c0 is None:
        raise _ci.Refusal(404 if cid is not None and _ci.circles_of_educator(d0, user) else 403,
                          _ci.NOT_FOUND if cid is not None and _ci.circles_of_educator(d0, user) else _ci.NOT_THE_EDUCATOR)
    if not any(x.get("account") == learner for x in c0["learners"]) or not _ci.reaches(user, learner):
        raise _ci.Refusal(404, _ci.NOT_FOUND)                     # FU-2908: an unlinked child's account as not found
    target = _ci._a_learner_now(user, learner)
    if not _gate.opens(target):
        raise _ci.Refusal(409, _gate.TARGET_HELD)
    return target


# ── 1. the note pinned to a word ──────────────────────────────────────────────────────────────────────────────────
def pin_word_note(user: dict, assignment: Any, word: Any, note: Any, cid: Optional[str] = None) -> Dict[str, Any]:
    _no_tester(user)
    t = _words(note, WORD_NOTE_CAP, NOTE_SAID)
    w = _int_in(word, 1, WORD_MOST)
    if w is None:
        raise _ci.Refusal(422, WORD_SAID)
    aid = assignment if isinstance(assignment, str) else ""
    d0 = _ci._read()
    if not _ci.circles_of_educator(d0, user):
        raise _ci.Refusal(403, _ci.NOT_THE_EDUCATOR)
    c0 = _ci._circle_viewed(d0, user, cid, assignment=aid)         # G51 (FU-2906): the circle viewed, not the first
    if c0 is None:
        raise _ci.Refusal(404, _ci.NOT_FOUND)
    a0 = next((a for a in d0["assignments"] if a.get("id") == aid and a.get("circle") == c0["id"]), None)
    if a0 is None:
        raise _ci.Refusal(404, _ci.NOT_FOUND)
    target = _learner_of_the_circle(user, str(a0.get("learner")), c0["id"])

    def run(d):
        c = _ci._circle_of_educator(d, user, c0["id"])
        if c is None:
            raise _ci.Refusal(403, _ci.NOT_THE_EDUCATOR)
        a = next((a for a in d["assignments"] if a.get("id") == aid and a.get("circle") == c["id"]
                  and str(a.get("learner_id")) == str(target["user_id"])), None)
        if a is None or not any(_ci._same(x, target) for x in c["learners"]):
            raise _ci.Refusal(404, _ci.NOT_FOUND)
        n = {"id": _ci._new_id("w"), "circle": c["id"], "educator": user["username"], "educator_id": user["user_id"],
             "learner": a["learner"], "learner_id": a["learner_id"], "assignment": a["id"], "passage": a["passage"],
             "word": w, "note": t, "pinned_on": _ci._today()}
        d["word_notes"].append(n)
        return n
    return _ci._change(run)


def _note_for_learner(n: Dict[str, Any]) -> Dict[str, Any]:
    return {"id": n.get("id"), "assignment": n.get("assignment"), "passage": n.get("passage"), "word": n.get("word"),
            "note": n.get("note"), "pinned_on": n.get("pinned_on"), "from": n.get("educator")}


def _note_for_educator(n: Dict[str, Any]) -> Dict[str, Any]:
    return {"id": n.get("id"), "learner": n.get("learner"), "assignment": n.get("assignment"),
            "passage": n.get("passage"), "word": n.get("word"), "note": n.get("note"), "pinned_on": n.get("pinned_on")}


def _live_assignment(d: Dict[str, Any], n: Dict[str, Any]) -> bool:
    return any(a.get("id") == n.get("assignment") and a.get("circle") == n.get("circle")
               and a.get("learner") == n.get("learner") for a in d["assignments"])


def delete_word_note(user: dict, nid: str, confirm=None) -> Dict[str, Any]:
    """The learner takes a note pinned for them out of their view (and out of the store). Any other account, and an
    id that names no note, are answered alike. G58 (FU-2703): NOTE_WORDS typed back, asked once the note is theirs."""
    from agentic_core.api._irreversible import NOTE_WORDS, typed_back

    def run(d):
        n = next((n for n in d["word_notes"] if n.get("id") == str(nid) and _ci._same(n, user, "learner", "learner_id")),
                 None)
        if n is None:
            raise _ci.Refusal(404, _ci.NOT_FOUND)
        typed_back(confirm, NOTE_WORDS, f"'{NOTE_WORDS}'")
        d["word_notes"] = [x for x in d["word_notes"] if x is not n]
        return {"deleted": n["id"]}
    return _ci._change(run)


# ── 2. the attestation, its wording held for a scholar ────────────────────────────────────────────────────────────
def wording_approved() -> bool:
    """Whether a scholar on the roster approved WORDING's exact text at WORDING_KEY (the review gate's own answer).
    Review 2 (M44): and only an approval entered at /decide (the scholar's own account, or the Owner for the named
    scholar with sign-in off: scholar_review.OWN_ACCOUNT, ATTESTED) carrying the fingerprint of this exact text
    (seen_hash), as the children's tajwid companion shows a rule (M36). Probed: the wording, changed and queued again,
    was approved at /decide with no fingerprint and shown to the learner, a text no scholar had read; and a decision
    recorded from code, with no footing, opened it."""
    from agentic_core.api import scholar_review as _sr
    try:
        body, state, _why = _sr.published_body(WORDING_KEY, WORDING)
        seen = _sr.stands_on_seen_text(WORDING_KEY, WORDING)
    except Exception:                       # noqa: BLE001 - a review store not read whole approves nothing
        return False
    return (state == _sr.APPROVED and body == WORDING and seen
            and WORDING_KEY.startswith(_sr.ATTESTATION_WORDING_PREFIX))


def _day(on: Any) -> str:
    if on is None:
        return _ci._today()
    if not isinstance(on, str) or len(on) != 10:
        raise _ci.Refusal(422, DAY_SAID)
    try:
        day = _dt.date.fromisoformat(on)
    except ValueError:
        raise _ci.Refusal(422, DAY_SAID) from None
    if day.isoformat() > _ci._today() or day.year < 2000:
        raise _ci.Refusal(422, DAY_SAID)
    return day.isoformat()


def attest(user: dict, learner: Any, attested: Any, on: Any = None, cid: Optional[str] = None) -> Dict[str, Any]:
    _no_tester(user)
    t = _words(attested, ATTESTED_CAP, ATTESTED_SAID)
    day = _day(on)
    name = learner if isinstance(learner, str) else ""
    target = _learner_of_the_circle(user, name, cid)

    def run(d):
        c = _ci._circle_viewed(d, user, cid, learner=target["username"])     # G51 (FU-2906)
        if c is None:
            raise _ci.Refusal(403, _ci.NOT_THE_EDUCATOR)
        if not any(_ci._same(x, target) for x in c["learners"]):
            raise _ci.Refusal(404, _ci.NOT_FOUND)
        a = {"id": _ci._new_id("t"), "circle": c["id"], "educator": user["username"], "educator_id": user["user_id"],
             "learner": target["username"], "learner_id": target["user_id"], "attested": t, "attested_on": day,
             "recorded_on": _ci._today(), "wording": WORDING_KEY}
        d["attestations"].append(a)
        return a
    return _ci._change(run)


def _attestation_for_educator(a: Dict[str, Any], approved: bool) -> Dict[str, Any]:
    return {"id": a.get("id"), "learner": a.get("learner"), "attested": a.get("attested"),
            "attested_on": a.get("attested_on"), "recorded_on": a.get("recorded_on"), "wording": WORDING,
            "wording_reviewed": approved, "shown_to_learner": approved,
            "said": WORDING_REVIEWED if approved else WORDING_HELD}


def _attestation_for_learner(a: Dict[str, Any]) -> Dict[str, Any]:
    return {"id": a.get("id"), "educator": a.get("educator"), "attested": a.get("attested"),
            "attested_on": a.get("attested_on"), "wording": WORDING, "said": WORDING_REVIEWED}


# ── the view ──────────────────────────────────────────────────────────────────────────────────────────────────────
def view(user: dict, cid: Optional[str] = None) -> Dict[str, Any]:
    """An educator: the notes they pinned and the attestations they recorded for learners still in their circle whose
    opt-in stands, and the assignments a note may be pinned to. A learner: the notes pinned for them beside the
    passage, and an attestation only once its wording is approved. Anyone else: as for no circle (404)."""
    d = _ci._read()
    approved = wording_approved()
    if _ci._educator(d, user):
        c = _ci._circle_of_educator(d, user, cid)            # G51 (FU-2906): the circle viewed (named), else the first
        if c is None and cid is not None and _ci.circles_of_educator(d, user):
            raise _ci.Refusal(404, _ci.NOT_FOUND)
        if c is None:
            return {"as": "educator", "word_notes": [], "attestations": [], "assignments": [], "wording": WORDING,
                    "wording_reviewed": approved, "basis": "no circle is made yet"}
        names = _ci.reached_names(user, c["learners"])       # FU-2908: the vetting record is the gate
        mine = [n for n in d["word_notes"] if n.get("circle") == c["id"] and _ci._same(n, user, "educator", "educator_id")
                and n.get("learner") in names and _live_assignment(d, n)]
        att = [a for a in d["attestations"] if a.get("circle") == c["id"]
               and _ci._same(a, user, "educator", "educator_id") and a.get("learner") in names]
        return {"as": "educator", "word_notes": [_note_for_educator(n) for n in mine],
                "attestations": [_attestation_for_educator(a, approved) for a in att],
                "assignments": [{"id": a["id"], "learner": a["learner"], "passage": a["passage"]}
                                for a in d["assignments"] if a.get("circle") == c["id"] and a.get("learner") in names],
                "wording": WORDING, "wording_reviewed": approved,
                "basis": ("your own circle only: the notes you pinned to a word and the attestations you recorded, "
                          "each under your own name, for learners still in your circle whose opt-in stands")}
    c = _ci._circle_of_learner(d, user)
    if c is None:
        raise _ci.Refusal(404, _ci.NO_CIRCLE)
    notes = [n for n in d["word_notes"] if n.get("circle") == c["id"] and _ci._same(n, user, "learner", "learner_id")
             and _live_assignment(d, n)]
    att = [a for a in d["attestations"] if a.get("circle") == c["id"] and _ci._same(a, user, "learner", "learner_id")]
    return {"as": "learner", "word_notes": [_note_for_learner(n) for n in notes],
            "attestations": [_attestation_for_learner(a) for a in att] if approved else [],
            "basis": NOTES_BASIS}


# ── the Owner's command: put the wording in the review store's queue (it never approves) ───────────────────────────
def main(argv: Optional[List[str]] = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="python -m agentic_core.religious_domain.circle_extras.pinned",
                                 description="The Owner's command: the attestation's wording for a scholar's review.")
    sub = ap.add_subparsers(dest="what", required=True)
    sub.add_parser("show-wording", help="the wording, its key and whether a scholar has approved it")
    sub.add_parser("submit-wording", help="put the wording in the review store's queue; submitting approves nothing")
    a = ap.parse_args(argv)
    if a.what == "show-wording":
        print(f"{WORDING_KEY}: {WORDING}\napproved by a scholar on the roster: {'yes' if wording_approved() else 'no'}")
        return 0
    from agentic_core.api import scholar_review as _sr
    try:
        _ci._no_arabic(WORDING)             # refused at its own door if the wording ever carried Arabic script
    except _ci.Refusal as r:
        print(f"not queued: {r.detail}")
        return 1
    rec = _sr.submit_if_new(WORDING_KEY, WORDING_SURFACE, WORDING, reference="P5.17 clause 4 (W1828)",
                            served_by="the round W1828's author, an AI agent building the platform, for a scholar to "
                                      "review word for word")
    print(f"{WORDING_KEY}: {rec.get('state')} (a scholar on the roster decides; nothing here approves)")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
