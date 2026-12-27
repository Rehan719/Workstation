"""R7 (Owner ruling 2026-10-05b, A.12.3) — a named human scholar approves AI-composed religious content
BEFORE a learner sees it, enforced as a gate. Unreviewed content is WITHHELD, never shown with a
disclaimer: §11 requires the audit, and a disclaimer is not a review.

WHAT THIS REPLACES. `QEPAuthoringReactor` already looked like this mechanism and gated nothing. Measured
W593: its `annotations` and `approval_queue` are plain lists on the instance, so every approval died with
the process; its approval test was `approver_trust = params.get("trust_score", 0.0)` — A NUMBER THE CALLER
SUPPLIES ABOUT ITSELF — with `scholar_id` likewise whatever the caller typed, so `approved_by` recorded a
name nobody verified; and nothing in the learner path ever consulted it. A.12.3's premise that no mechanism
exists was therefore accurate.

CORRECT AND INERT BY CONSTRUCTION. Approval requires the reviewer to be in a ROSTER, and the roster is
EMPTY until the Owner puts a real person in it. So today nothing can reach `approved`, every learner-facing
item stays withheld, and the surfaces behave exactly as W593 left them — while the behaviour becomes
principled instead of incidental. No caller can assert its way past it.

APPROVAL IS OF A BODY, NOT OF A SLOT. Each record binds a `body_hash`; if the body changes afterwards the
hash no longer matches and the item falls back to withheld. A later edit cannot inherit an earlier
sign-off — the same class as a mark that keeps applying after the thing it described has moved.

SCOPE, STATED BECAUSE IT IS AN INTERPRETATION. A.12.3 says "before a LEARNER sees it" and names what it
blocks: QEP features 5/6/7, all of A.7, P3.10 and the guidance surfaces. So this gate covers the
LEARNER / CURRICULUM path — study plans, rule cards, lesson and memorisation content: anything presented as
something to learn FROM. It does not silently switch off the five Religion RESEARCH tools, which already
withhold on the floor and already say "AI-assisted scholarly research only — NOT a fatwa and NOT a
substitute", with a referral to a qualified scholar. A tool that says "take this to a scholar" is a
different act from teaching a curriculum. That line is the author's, not the Owner's, and is registered as
its own row rather than buried here.

RULED 2026-10-11 (REL). The Owner drew that line the other way: on the five Religion RESEARCH tools, what a
MODEL composes is withheld until a named scholar on the roster has approved that exact text - this same
gate, asked by agentic_core/api/religion.py (`_scholar_gated`) under keys that begin "religion-research:".
What is retrieved from a named source is still shown, and the floor's own withholding is unchanged. The
paragraph above is kept as the record of what the scope was before the ruling.

RE-STATED 2026-12-04 (W1905; decision 16): EVERY PUBLISHABLE LESSON, HUMAN OR AI, PASSES THIS GATE. A lesson a named
author wrote, and each explanation of its passages (agentic_core/religious_domain/authored_lessons), is shown to a
learner only once a scholar on the roster, rostered for its track, approved its exact version, under the versioned
keys lesson:<id>:v<n> and explanation:<id>.<passage>:v<n>; an edit is a new version, withheld until it is approved.
The scope paragraphs above (the AI-composed path, then the research tools) are kept, dated, as the record of the scope
before 2026-12-04. EVERY DECISION IS KEPT: a submit for a key that already holds a decision, and a second decision on
one key, keep the earlier decision in the record's history (decisions_of), so an edit never loses what was approved.
"""
from __future__ import annotations

import hashlib
import time
from typing import Any, Dict, Optional, Tuple

#  THE PATH IS RESOLVED LAZILY, NOT AS A MODULE CONSTANT. `living_vsbs._STORE = data_path(...)` is
#  evaluated at first import, so whichever test imported it first froze the path for the whole session and
#  a guard spent a round driving a store nothing read (W593). A function re-resolves it per call, so a
#  redirected DATA_DIR is honoured whenever it is set.
REVIEW_STORE = "scholar_review.json"
ROSTER_STORE = "scholar_roster.json"

DRAFT, IN_REVIEW, APPROVED, REJECTED = "draft", "in_review", "approved", "rejected"
STATES = (DRAFT, IN_REVIEW, APPROVED, REJECTED)


def _review_path():
    from agentic_core.config import data_path
    return data_path(REVIEW_STORE)


def _roster_path():
    from agentic_core.config import data_path
    return data_path(ROSTER_STORE)


def body_hash(body: str) -> str:
    """What was approved. Stable, and cheap enough to check on every render."""
    return hashlib.sha256((body or "").encode("utf-8")).hexdigest()[:32]


def _load(path) -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    if not path.exists():
        return {}
    return read_json_strict(path, dict, expect=dict) or {}


def _save(path, data: Dict[str, Any]) -> None:
    #  the shared-store concurrency class is a recorded defect here: a plain write loses records when the
    #  heartbeat and a request touch the same file, so every write is locked and atomic
    from agentic_core.config import atomic_write_json, store_lock
    path.parent.mkdir(parents=True, exist_ok=True)
    if getattr(_HELD1905, "path", None) == str(path):     # W1905, review 2 - inside _review_locked: already held
        atomic_write_json(path, data)
        return
    with store_lock(path):
        atomic_write_json(path, data)


#  W1905, review 2 - ONE LOCK OVER THE WHOLE READ, CHANGE AND WRITE of the review store. submit, submit_if_new, decide
#  and an erasure's withdrawals each read the store, change one record and write the whole store back; only the write
#  was locked, so a submit and a decision made at once (a route run in the thread pool beside one on the event loop, or
#  two processes) could each write back what it had read and lose the other's record, a scholar's decision included.
#  Re-entered by the same thread without taking the file lock twice (_HELD1905 names the store this thread holds).
import threading as _threading1905                               # noqa: E402
from contextlib import contextmanager as _cm1905                 # noqa: E402

_HELD1905 = _threading1905.local()


@_cm1905
def _review_locked():
    from agentic_core.config import store_lock
    p = _review_path()
    if getattr(_HELD1905, "path", None) == str(p):
        yield
        return
    with store_lock(p):
        _HELD1905.path = str(p)
        try:
            yield
        finally:
            _HELD1905.path = None


def _review_locked_call(fn):
    import functools

    @functools.wraps(fn)
    def _locked(*a, **k):
        with _review_locked():
            return fn(*a, **k)
    return _locked


# ── the roster ────────────────────────────────────────────────────────────────────────────────────
def roster() -> Dict[str, Any]:
    """The people who may approve. EMPTY until the Owner adds one, which is why the gate is inert."""
    return _load(_roster_path())


def roster_is_empty() -> bool:
    return not roster()


#  W3102 (FU-2314) - A SCHOLAR'S DECISION IS ENTERED BY THE ACCOUNT THE ROSTER ENTRY IS BOUND TO. The decide routes
#  let whoever held the scholar's NAME enter the decision (me == scholar_id), and the queue opened to whoever held a
#  rostered name: an account given a name removed before the names' history was kept (W1711), or a name reused later,
#  decided as the earlier scholar. Now a roster entry carries the account id of the account holding the scholar's name
#  when the administrator rosters it (account_id, add_scholar; none while no account holds it), and the decision and
#  the queue open only to that account (owner_ids.entry_is_mine: the name AND the id). An entry rostered before W3102
#  (no account_id) is read by the migration's rule over its name and added_at: the account that held the name then;
#  an account made after it was rostered is not that scholar (the administrator rosters them again, which binds the
#  id). A name not on the roster is matched as before only to the account holding it now, so the decision itself
#  refuses it in its own words (409). The account id is never shown: the roster's answers keep their shape (_public).
SCHOLAR_ACCOUNT_ID = "account_id"


def _public(entry: Any) -> Any:
    """A roster entry as the routes show it: without the account id kept for the decision (the answer as before)."""
    return {k: v for k, v in entry.items() if k != SCHOLAR_ACCOUNT_ID} if isinstance(entry, dict) else entry


def scholar_account_is(user, scholar_id: Any, r: Optional[Dict[str, Any]] = None) -> bool:
    """W3102 - whether the signed-in caller is the account the roster entry SCHOLAR_ID is bound to (see above)."""
    from agentic_core.auth import owner_ids as _oi
    sid = str(scholar_id or "")
    entry = (roster() if r is None else r).get(sid)
    if not isinstance(entry, dict):
        return _oi.entry_is_mine(user, sid)
    return _oi.entry_is_mine(user, sid, entry, SCHOLAR_ACCOUNT_ID, entry.get("added_at"), _oi.STATED_ONLY)


def on_roster(user, r: Optional[Dict[str, Any]] = None) -> bool:
    """W3102 - whether the signed-in caller is a scholar on the roster: the entry under their name, by its id."""
    who = user.get("username") if isinstance(user, dict) else None
    r = roster() if r is None else r
    entry = r.get(who) if isinstance(who, str) else None
    return isinstance(entry, dict) and scholar_account_is(user, who, r)


RETIRED_STORE = "scholar_roster_retired.json"


def retired() -> Dict[str, Any]:
    """W796 (FU-980 R1[3]) - scholars taken off the roster, each kept with who retired them, when and why."""
    from agentic_core.config import data_path
    return _load(data_path(RETIRED_STORE))


def retire_scholar(scholar_id: str, reason: str, retired_by: str) -> Optional[Dict[str, Any]]:
    """W796 (FU-980 R1[3]) - THE ROSTER HAD NO WAY BACK. A scholar could be added and never removed, so a person who
    stopped reviewing stayed able to approve. Retiring moves the entry to a kept record (nothing is deleted); the
    decisions they recorded before stay as recorded. None when the id is not on the roster."""
    from agentic_core.config import data_path
    r = roster()
    if scholar_id not in r:
        return None
    entry = {**_public(r.pop(scholar_id)), "retired_by": retired_by, "reason": reason,
             "retired_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    gone = retired()
    gone[scholar_id] = (gone.get(scholar_id) if isinstance(gone.get(scholar_id), list) else []) + [entry]
    _save(data_path(RETIRED_STORE), gone)       # the kept record first: a crash between the two leaves both copies,
    _save(_roster_path(), r)                     # never neither
    return entry


def add_scholar(scholar_id: str, name: str, credential: str, added_by: str,
                tracks: Optional[list] = None) -> Dict[str, Any]:
    """Only the Owner's hand puts a person here; every field is recorded, none is inferred.
    W1773 (FU-1932) - the lesson tracks this scholar is rostered for (each an open track of
    agentic_core/religious_domain/lessons.py; none is open yet, so every entry's list is empty): a decision on a lesson
    counts only from a scholar rostered for that lesson's track, in their current spell on it."""
    r = roster()
    #  review 2 (2026-11-29) - each track's SPELL: an opaque mark made when the scholar is put on that track, kept only
    #  while they stay on it (on the roster, not retired, the track still theirs). A decision on a lesson carries the
    #  spell it was made in and counts only in that spell, so a scholar retired and re-rostered, or taken off a track
    #  and put back, decides again: an approval from an earlier spell never counts again
    import secrets as _secrets
    was = r.get(scholar_id) if isinstance(r.get(scholar_id), dict) else {}
    kept = was.get("track_spells") if isinstance(was.get("track_spells"), dict) else {}
    wanted = sorted({str(x) for x in (tracks or [])})
    from agentic_core.auth import owner_ids as _oi
    try:                                     # W3102 - the account holding the scholar's name as they are rostered
        uid = _oi.account_for_name(scholar_id, None)[0]
    except _oi.Unread:
        uid = None
    r[scholar_id] = {"name": name, "credential": credential, "added_by": added_by,
                     "added_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                     "tracks": wanted,
                     "track_spells": {t: (kept[t] if t in (was.get("tracks") or []) and isinstance(kept.get(t), str)
                                          and kept[t] else _secrets.token_hex(8)) for t in wanted},
                     **({SCHOLAR_ACCOUNT_ID: uid} if uid else {})}
    _save(_roster_path(), r)
    return _public(r[scholar_id])


# ── the queue ─────────────────────────────────────────────────────────────────────────────────────
#  W702 (OWNER RULING 2026-10-13) - A SCHOLAR'S QUEUE IS CAPPED, PER TOOL. Every differently worded reply a model
#  composes is a new item, so one busy tool could put hundreds of items in front of a named scholar. Past the
#  cap a NEW item is not queued and the caller is told so; nothing approved, rejected or already waiting is ever
#  dropped to make room, and an item already in the store may always be written again.
QUEUE_CAP = 20
NOT_QUEUED = "not_queued"


def queue_of(content_key: str, surface: str) -> str:
    """The queue an item counts towards: its surface - or surface and tool, where the key names a tool as its
    second segment (`surface:tool:...`), as the research tools' keys do."""
    parts = str(content_key).split(":")
    return f"{surface}:{parts[1]}" if len(parts) >= 3 and parts[0] == surface else str(surface)


def _closed(content_key: Any, rec: Any) -> Optional[str]:
    """G184 (W3543) - why an item nobody can approve stands in the queue: a model's commentary on a verse, closed by the
    Owner's ruling of 27 December 2026 (religious_domain/verse_commentary.py). It is kept, and it awaits nobody."""
    from agentic_core.religious_domain import verse_commentary as _vc
    return _vc.closed(content_key, rec)


def queues_full(recs: Optional[Dict[str, Any]] = None) -> Dict[str, int]:
    """Each queue holding QUEUE_CAP or more items IN REVIEW, with its count. Empty when none is full."""
    recs = _load(_review_path()) if recs is None else recs
    counts: Dict[str, int] = {}
    for key, r in recs.items():
        if isinstance(r, dict) and r.get("state") == IN_REVIEW and _closed(key, r) is None:
            q = queue_of(key, str(r.get("surface") or ""))
            counts[q] = counts.get(q, 0) + 1
    return {q: n for q, n in sorted(counts.items()) if n >= QUEUE_CAP}


def _full_sentence(full: Dict[str, int]) -> str:
    return ("the review queue is full (" + "; ".join(f"{n} items await a scholar on {q}" for q, n in full.items())
            + f"; the limit is {QUEUE_CAP} per tool), so new items are not being queued. Nothing was dropped to "
              "make room")


def _served_basis(served_by: Optional[str]) -> str:
    """W796 (FU-980 R1[3]) - what composed an item, said on it, so a scholar is never shown a floor frame as a draft."""
    if served_by in (None, ""):
        return "what composed this was not recorded by the tool that queued it"
    if served_by == "native":
        return ("the deterministic floor composed this, not a model: it is the requested headings filled with terms "
                "from the request, not a draft to approve on its merits")
    if served_by == "person":
        return "written by a person and submitted for review"
    return f"composed by {served_by}"


@_review_locked_call                    # W1905, review 2 - the read, change and write as one
def submit(content_key: str, surface: str, body: str, reference: str = "",
           served_by: Optional[str] = None) -> Dict[str, Any]:
    """Record a composed item as awaiting review. Submitting never approves anything."""
    recs = _load(_review_path())
    if content_key not in recs:
        _full = queues_full(recs)
        _q = queue_of(content_key, surface)
        if _q in _full:
            return {"content_key": content_key, "surface": surface, "reference": reference,
                    "body_hash": body_hash(body), "state": NOT_QUEUED, "queued": False, "queue": _q,
                    "why": "Not queued for scholarly review: " + _full_sentence({_q: _full[_q]}) + "."}
    rec = {
        "content_key": content_key,
        "surface": surface,
        "reference": reference,
        "body": body,
        "body_hash": body_hash(body),
        "state": IN_REVIEW,
        "submitted_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "reviewer_id": None,
        "reviewed_at": None,
        "decision_note": None,
        "served_by": served_by, "served_by_basis": _served_basis(served_by),      # W796 (FU-980 R1[3])
    }
    #  W1905 - SUBMIT NO LONGER OVERWRITES A DECISION: a key that already holds one keeps it (and every earlier one) in
    #  the record's history, so a text submitted again after an approval or a rejection loses nothing a scholar decided
    _kept1905 = _history_with(recs.get(content_key))
    if _kept1905:
        rec["history"] = _kept1905
    recs[content_key] = rec
    _save(_review_path(), recs)
    return rec


@_review_locked_call                    # W1905, review 2 - the read, change and write as one
def submit_if_new(content_key: str, surface: str, body: str, reference: str = "",
                  served_by: Optional[str] = None) -> Dict[str, Any]:
    """Queue this item unless an identical one is already queued or approved.

    `submit` overwrites, which would make the request AFTER an approval reset that approval to
    `in_review` — a scholar's sign-off surviving until the next page load. So composition goes through
    here instead, and an approval is only invalidated by the text actually changing.
    """
    recs = _load(_review_path())
    rec = recs.get(content_key)
    if rec and rec.get("body_hash") == body_hash(body):
        return rec
    return submit(content_key, surface, body, reference, served_by=served_by)


ATTESTED = "entered by the Owner on the scholar's behalf - attested, not verified"
OWN_ACCOUNT = "entered by the scholar's own account"


@_review_locked_call                    # W1905, review 2 - the read, change and write as one
def decide(content_key: str, reviewer_id: str, approve: bool, note: str = "",
           entered_by: Optional[str] = None, attestation: Optional[str] = None,
           seen_hash: Optional[str] = None, extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Approve or reject. THE REVIEWER MUST BE ON THE ROSTER — there is no trust score to assert.

    The refusals are distinguished on purpose: an empty roster and an unknown reviewer are different
    facts, and telling a caller "your id is wrong" when in truth NO scholar has ever been engaged would
    send them hunting for a typo.
    """
    from agentic_core.auth import entity_service as _es111
    if _es111.acting() is not None:                     # G111 - a service identity never decides for a scholar
        return {"ok": False, "record": None, "reason": "service_identity", "detail": _es111.DECIDE_REFUSAL}
    r = roster()
    if not r:
        return {"ok": False, "record": None, "reason": "no_scholar_engaged",
                "detail": ("No scholar is on the roster, so nothing can be approved and every item stays "
                           "withheld. This is the designed state until the Owner engages a reviewer - it "
                           "is not a lookup failure.")}
    if reviewer_id not in r:
        return {"ok": False, "record": None, "reason": "reviewer_not_on_roster",
                "detail": (f"{reviewer_id!r} is not on the scholar roster. Approval is by recorded "
                           f"identity, never by a trust score the caller supplies about itself.")}
    recs = _load(_review_path())
    rec = recs.get(content_key)
    if not rec:
        return {"ok": False, "record": None, "reason": "not_submitted",
                "detail": f"No item {content_key!r} has been submitted for review."}
    #  G184 (W3543) - a model's commentary on a verse is approved by nobody, whoever asks and from wherever: it stays as it
    #  was recorded, and nothing is written. It can still be rejected
    _why184 = _closed(content_key, rec) if approve else None
    if _why184:
        return {"ok": False, "record": None, "reason": "not_decidable", "detail": f"{_why184} Nothing was recorded."}
    #  review 2 of M36 - a decision carrying the fingerprint of the text the scholar was shown is refused when the
    #  text is not that text now (edited between the reading and the decision): nothing is written
    if seen_hash is not None and rec.get("body_hash") != seen_hash:
        return {"ok": False, "record": None, "reason": "text_changed",
                "detail": ("The text was changed after it was shown: the fingerprint sent is not the text's now, so "
                           "nothing was recorded. Read the text again and decide on it.")}
    #  W1905, review 1 - a lesson's or an explanation's version is decided only at /decide (_decide_any): with the
    #  footing, the fingerprint of the text shown and the track and spell checked; decide() called from code (the
    #  authoring reactor's approve_annotation takes any key) is refused and writes nothing, so it never displaces a
    #  scholar's standing decision (probed: it did, and the lesson a scholar approved was withheld)
    if str(content_key).startswith(AUTHORED_PREFIXES) and (
            attestation not in (OWN_ACCOUNT, ATTESTED) or seen_hash is None
            or not all((extra or {}).get(_f) for _f in ("track", "spell"))):
        return {"ok": False, "record": None, "reason": "not_decidable", "detail": AUTHORED_FROM_CODE}
    #  G184 - the edition of the Qur'an's text is confirmed only at /decide, by a person: a decision called from code, one
    #  made as a loop principal and one made with an issued key write nothing
    if str(content_key).startswith(EDITION_PREFIX):
        from agentic_core.auth import loop_principals as _lp184, owner_ids as _oi184
        if (attestation not in (OWN_ACCOUNT, ATTESTED) or seen_hash is None or _lp184.acting() is not None
                or _oi184.request_via_key()):
            return {"ok": False, "record": None, "reason": "not_decidable", "detail": EDITION_FROM_CODE}
    #  G51 (W1915, P6.7 clause 3) - an Ask a Scholar answer is released only at /decide (_decide_any), by its own
    #  scholar, with the footing and the fingerprint of the text shown; decide() called from code writes nothing
    if str(content_key).startswith(ASK_PREFIX) and (attestation not in (OWN_ACCOUNT, ATTESTED) or seen_hash is None
                                                    or not (extra or {}).get("ask_checked")):
        return {"ok": False, "record": None, "reason": "not_decidable", "detail": ASK_FROM_CODE}
    #  G81 (FU-2154) - EVERY key's decision carries the fingerprint of the text shown: one without it is refused here
    #  whoever calls (the route, or code), so no text is approved, or rejected, that the scholar was not shown
    if not seen_hash:
        return {"ok": False, "record": None, "reason": "text_not_seen", "detail": NOT_SEEN}
    #  W1905 - a decision already recorded on this key is kept in the history before this one is written; the fields a
    #  decision carries of its own (the fingerprint seen, and a lesson's track and roster spell) are this decision's
    _kept1905 = _history_with(rec)
    if _kept1905:
        rec["history"] = _kept1905
    for _f1905 in ("seen_hash", "track", "spell"):
        rec.pop(_f1905, None)
    rec.update({k: v for k, v in (extra or {}).items() if k in ("track", "spell")})
    rec["state"] = APPROVED if approve else REJECTED
    rec["reviewer_id"] = reviewer_id
    rec["reviewed_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    rec["decision_note"] = note or None
    #  W669 (FU-693, Owner ruling 2026-10-11) - who typed this decision in, and on what footing. With
    #  authentication off the product cannot know that the named scholar is the one at the keyboard, so the
    #  record says the Owner entered it and that it is attested, not verified.
    rec["entered_by"] = entered_by
    rec["attestation"] = attestation
    rec["seen_hash"] = seen_hash              # review 2 of M36 - the text the decision saw (G81: every decision)
    recs[content_key] = rec
    _save(_review_path(), recs)
    #  SHAPE-COMPLETE: the refusals above all carry `reason` and `detail`, so this carries them too and
    #  the refusals carry `record: None`. A caller that reads `reason` after a success, or `record` after
    #  a refusal, gets a value rather than a KeyError.
    return {"ok": True, "record": rec, "reason": "approved" if approve else "rejected",
            "detail": (f"recorded by {reviewer_id}"
                       + (f": {note}" if note else ""))}


# ── the gate the learner surface calls ────────────────────────────────────────────────────────────
def published_body(content_key: str, body: str) -> Tuple[Optional[str], str, str]:
    """(body or None, state, why). A learner surface renders the body ONLY when this returns one.

    Returning the reason rather than a bare None matters: "no scholar is engaged yet" and "a reviewer
    rejected this" are different things to tell a learner, and collapsing them into one silence is the
    shape of defect this platform keeps finding.
    """
    #  G184 (W3543) - before anything else: an approval given before the ruling of 27 December 2026 shows nothing
    _why184 = _closed(content_key, {"body": body}) or _closed(content_key, _load(_review_path()).get(content_key))
    if _why184:
        return (None, "withheld", _why184)
    if roster_is_empty():
        return (None, "withheld", (
            #  T2B (row 7) - this spoke of teaching content and a learner only, and it is also the reason
            #  given on the five research tools and on the refine route (religion._scholar_gated passes it
            #  through). Both rules are named, each with its own reader; "no reviewer is engaged" is said
            #  as the fact this branch tests - the roster is empty.
            "This is not shown because no scholar has reviewed it. A named scholar must approve religious "
            "content composed here before a learner sees it (§11 and A.12.3, for teaching content) and "
            "before it is shown to a person using a research tool or asking for a rewrite (Owner ruling "
            "2026-10-11), and no scholar is on the roster yet. "
            "A disclaimer is not a review, so nothing is shown in its place."))
    _recs = _load(_review_path())
    rec = _recs.get(content_key)
    if not rec:
        _full = queues_full(_recs)
        if _full:
            #  W702 - the refusal is said where the caller receives it: the item is not in the queue, and why
            return (None, "withheld", (
                "This is not in the review queue, and " + _full_sentence(_full) + ". It is withheld rather "
                "than shown with a caveat."))
        return (None, "withheld", (
            "This has not been submitted for scholarly review, so it is withheld rather than shown with a "
            "caveat."))
    state = str(rec.get("state"))
    if state == APPROVED:
        if rec.get("body_hash") != body_hash(body):
            return (None, "withheld", (
                "This was approved, but the text has CHANGED since that approval, so the approval no "
                "longer covers what would be shown. It is withheld until the new text is reviewed."))
        #  G81 (FU-2154) - and only where the approval carries the fingerprint of the text the scholar was shown, and
        #  it is this text's: an approval recorded before every decision carried one is withheld until decided again
        if rec.get("seen_hash") != rec.get("body_hash"):
            return (None, "withheld", APPROVED_UNSEEN)
        _name = (roster().get(str(rec.get("reviewer_id"))) or {}).get("name") or rec.get("reviewer_id")
        return (rec.get("body") or body, APPROVED, (
            f"Reviewed and approved by {_name}"
            + (f" ({rec.get('reviewer_id')})" if _name != rec.get("reviewer_id") else "")
            + f" on {str(rec.get('reviewed_at'))[:10]}"
            + (f" - {rec['attestation']}." if rec.get("attestation") else ".")))
    if state == REJECTED:
        return (None, "withheld", (
            "A reviewer rejected this content, so it is not shown."
            + (f" Reason recorded: {rec.get('decision_note')}" if rec.get("decision_note") else "")))
    return (None, "withheld", "This is awaiting scholarly review and is not shown until it is approved.")


#  W1905 - THE DECISIONS OF A KEY, KEPT. A decision's own fields, as the history keeps each one
_DECISION_KEPT = ("state", "body_hash", "body", "reviewer_id", "reviewed_at", "decision_note", "entered_by",
                  "attestation", "seen_hash", "track", "spell")


def _history_with(rec: Any) -> list:
    """W1905 - the record's kept decisions, with the one it holds now (if it holds one) added last."""
    if not isinstance(rec, dict):
        return []
    kept = [h for h in (rec.get("history") or []) if isinstance(h, dict)]
    if rec.get("state") in (APPROVED, REJECTED):
        kept.append({k: rec.get(k) for k in _DECISION_KEPT if k in rec})
    return kept


def decision_of(content_key: str) -> Optional[Dict[str, Any]]:
    """W1905 - the decision the key holds now (its fields, a copy, without the text), or None."""
    rec = _load(_review_path()).get(content_key)
    if not isinstance(rec, dict) or rec.get("state") not in (APPROVED, REJECTED):
        return None
    return {k: rec.get(k) for k in _DECISION_KEPT if k in rec and k != "body"}


def decisions_of(content_key: str) -> list:
    """W1905 - every decision recorded on this key, in order (the kept history, then the latest): each with the
    text's fingerprint, the scholar's roster id, the day, the note, the account that entered it and its footing."""
    rec = _load(_review_path()).get(content_key)
    return [{"decision": "approved" if h.get("state") == APPROVED else "rejected", "body_hash": h.get("body_hash"),
             "scholar_id": h.get("reviewer_id"), "at": h.get("reviewed_at"), "note": h.get("decision_note"),
             "entered_by": h.get("entered_by"), "attestation": h.get("attestation"),
             "seen_hash": h.get("seen_hash")} for h in _history_with(rec)]


@_review_locked_call                    # W1905, review 2 - the read, change and write as one
def withdraw_undecided(keys) -> int:
    """W1905 - an author's erasure: an item put to the scholars and never decided (no decision now, none kept) is taken
    out of the queue; an item holding or keeping a decision stays as it is. Returns how many were taken out."""
    keys = [str(k) for k in (keys or []) if k]
    if not keys:
        return 0
    recs = _load(_review_path())
    gone = [k for k in keys if isinstance(recs.get(k), dict) and recs[k].get("state") == IN_REVIEW
            and not recs[k].get("history")]
    for k in gone:
        recs.pop(k)
    if gone:
        _save(_review_path(), recs)
    return len(gone)


#  W1905, review 2 - what an author's erasure leaves of a text no learner was ever shown: the decision (the text's
#  fingerprint, the scholar, the day, the note, the footing) and never the words
TEXT_ERASED = ("the text was erased with its author's account (W1905): it was never shown to a learner; the decision "
               "on it, and the fingerprint of the text it was made on, are kept")


@_review_locked_call                    # W1905, review 2
def erase_texts(keys) -> int:
    """W1905, review 2 - an author's erasure: the text of each item named (a version no learner was ever shown, put to
    the scholars and decided, returned or approved on no footing a learner is shown) is blanked in its record and in
    every decision its history keeps; the decisions stay (as every decision is kept). An undecided item is withdrawn
    whole by withdraw_undecided first. Returns how many records were blanked."""
    keys = [str(k) for k in (keys or []) if k]
    recs = _load(_review_path()) if keys else {}
    n = 0
    for k in keys:
        rec = recs.get(k)
        if not isinstance(rec, dict) or rec.get("text_erased"):
            continue
        rec["body"] = None
        for h in rec.get("history") or []:
            if isinstance(h, dict) and "body" in h:
                h["body"] = None
        rec["text_erased"] = TEXT_ERASED
        n += 1
    if n:
        _save(_review_path(), recs)
    return n


def gate_status() -> Dict[str, Any]:
    """What a surface or an operator can read about the gate itself, with no item in hand."""
    recs = _load(_review_path())
    by_state = {s: sum(1 for r in recs.values() if r.get("state") == s) for s in STATES}
    return {
        "scholars_on_roster": len(roster()),
        "roster_is_empty": roster_is_empty(),
        "items": len(recs),
        "by_state": by_state,
        "queue_cap_per_tool": QUEUE_CAP,
        "queues_full": queues_full(recs),
        "basis": (
            "Approval requires a reviewer recorded on the scholar roster; there is no trust score a "
            "caller can assert. With an empty roster NOTHING can be approved and every learner-facing "
            "item is withheld - the designed state until the Owner engages a reviewer. An approval is "
            "bound to the exact text approved, so an edit afterwards falls back to withheld."),
    }


# -- W669 (FU-693, Owner ruling 2026-10-11) - THE REVIEWING HALF, REACHABLE -----------------------------------
#  The gate withheld correctly and nothing could ever release it: no route added a scholar, showed the queue or
#  recorded a decision. The Owner ruled who may do what. WITH AUTHENTICATION OFF the Owner adds named scholars
#  and enters a scholar's decision on their behalf, recorded as attested and not verified. WITH IT ON only an
#  administrator adds a scholar and only the account whose username is the scholar's id decides.
from fastapi import APIRouter, Depends, HTTPException          # noqa: E402
from pydantic import BaseModel                                 # noqa: E402

from agentic_core.auth.core import auth_enabled, get_current_user, user_can_access   # noqa: E402

router = APIRouter(prefix="/api/v1/scholar-review", tags=["scholar-review"])

#  W1698 (FU-1994 part 2) - WHO READS THE REVIEW STORE. An item awaiting or holding a scholar's decision (a model's
#  composition a tool queued, a person's contribution, a reflection prompt the Owner proposed and no scholar has
#  approved) is read, with sign-in on, by the administrator - the Owner, who adds the scholars and proposes the prompts -
#  and by a scholar on the roster from their own account, by the rule the platform already reads for whom a review
#  waits on (agentic_core/api/waiting.py, _reviewer: the account whose username is on the roster). An item records no
#  account that submitted it, so no other person can be told one as their own, and none is shown to them: a record
#  naming no one is an administrator's (user_can_access). With sign-in off every item is the one person's, as before.
#  What every signed-in account reads alike, and why:
PLATFORM_WIDE = {
    "GET /api/v1/scholar-review/status": (
        "the gate's own state: how many items are in each state and which queues are full, the footing, and the "
        "roster of named scholars who may approve (an approved item names its scholar to whoever it is shown to); it "
        "carries no item's text, reference or key"),
    "GET /api/v1/scholar-review/pack: rules, tools, pack_hash, state, basis, whole, children_tools": (
        "the children's tools as the platform's code states them (the rules every one keeps and each tool as a child "
        "would meet it, agentic_core/religious_domain/approval_pack.py), and the whole pack's fingerprint and state, "
        "which the children's tools' gate answers every caller with; none is a person's words"),
    "GET /api/v1/scholar-review/pack.md: rules, tools, pack_hash, state": (
        "the same pack as one document: its rules, its tools and the whole pack's fingerprint and state, as the "
        "platform's code states them; the learner-facing text in it is narrowed as the pack's is"),
}

ADMIN_READS = "every item: an administrator reads the whole review store"
SCHOLAR_READS = "every item: this account is a scholar on the roster, and a scholar on the roster decides on each"
NONE_READ = ("none: an item awaiting or holding a scholar's decision is read by a scholar on the roster and the "
             "administrator only, and no item records who submitted it, so none can be shown as yours")


#  W1673 - a tester's account (one in a tester role, or a synthetic AI tester's) never approves or returns religious
#  content, on the roster or not (the Owner, 2026-11-27): both decisions refuse it before anything is read or written
TESTER_DECIDES_NOT = ("A tester's account (one in a tester role, or a synthetic AI tester's) never approves or returns "
                      "religious content, on the roster or not; nothing was recorded.")


def _refuse_a_tester(user) -> None:
    """W1673 - refuse a decision by a tester's account. A tester role of any value, or the synthetic mark read as
    testers.is_synthetic reads it (any doubt is synthetic), is a tester's."""
    from agentic_core.auth import testers as _testers
    if isinstance(user, dict) and (user.get("tester_role") is not None or _testers.tester_role_of(user)
                                   or _testers.is_synthetic(user)):
        raise HTTPException(status_code=403, detail=TESTER_DECIDES_NOT)


def _never_decides(user) -> None:
    """W1809 (merged round M40; the Owner's safeguard of 2026-11-27: no tester or AI account approves or releases
    religious content) - a review account the Owner's command made sees what is held and never decides: refused before
    anything is read or written (403), on the roster or not. The rule is screening.never_decides, read from the users
    store, never from the request."""
    from agentic_core.religious_domain import screening as _screening
    why = _screening.never_decides(user)
    if why:
        from agentic_core.religious_domain.authored_lessons import store as _al1905
        _al1905.log_refused(user, "a decision on religious content (the scholar review's decide routes)")   # W1905
        raise HTTPException(status_code=403, detail=why)


def _reader(user) -> Optional[str]:
    """W1698 - how this caller reads the review store: "everyone" (sign-in off, or an administrator - user_can_access on
    a record naming no one), "scholar" (an account on the roster, by waiting._reviewer, the platform's rule for whom a
    review waits on), or None (no item). A caller that is no account reads none."""
    if not auth_enabled():
        return "everyone"
    if not isinstance(user, dict):
        return None
    if user_can_access(user, None):
        return "everyone"
    from agentic_core.api.waiting import _reviewer
    return "scholar" if _reviewer(user, roster()) else None


def _pack_for(pack: Dict[str, Any], user) -> Dict[str, Any]:
    """W1698 (FU-1994 part 2) - the pack as this caller may read it. Its rules, tools, fingerprint and state are the
    platform's (PLATFORM_WIDE). Its learner content is the review store's items, and the latest decision's notes are the
    scholar's: with sign-in on both are read by the administrator and a scholar on the roster (_reader), and by no one
    else, to whom the learner content is said withheld, with how many items it holds. The fingerprint stays the whole
    pack's, the one a scholar decides on. With sign-in off, the whole pack, as before."""
    if not auth_enabled():
        return pack
    reads = _reader(user)
    if reads:
        return {**pack, "learner_content_basis": ADMIN_READS if reads == "everyone" else SCHOLAR_READS}
    held = len((pack.get("sections") or {}).get("learner_content") or [])
    dec = pack.get("decision")
    return {**pack, "sections": {**pack["sections"], "learner_content": []},
            "counts": {**pack["counts"], "learner_content": 0},
            "decision": ({k: v for k, v in dec.items() if k not in ("notes", "section_notes")}
                         if isinstance(dec, dict) else dec),
            "learner_content_withheld": held,
            "learner_content_basis": (
                f"{held} learner-facing item(s) in this pack await or hold a scholar's decision. Their text is read "
                f"by a scholar on the roster and the administrator only, and no item records who submitted it, so "
                f"none is shown here, nor the notes of a scholar's decision; the pack's fingerprint and state are the "
                f"whole pack's")}


class ScholarRequest(BaseModel):
    scholar_id: str
    name: str
    credential: str
    tracks: list[str] = []          # W1773 - the open lesson tracks this scholar is rostered for (none is open yet)


class DecisionRequest(BaseModel):
    content_key: str
    scholar_id: str
    approve: bool
    note: str = ""
    #  review 2 of M36 - the fingerprint (body_hash) of the text the scholar was shown; G81 (FU-2154): required of
    #  every key's decision, a lesson's included (its record's fingerprint, lessons.record_hash)
    seen_hash: str = ""


def _footing() -> Dict[str, Any]:
    on = bool(auth_enabled())
    return {"authentication": "on" if on else "off",
            "who_adds_a_scholar": "an administrator" if on else "the Owner (single-user mode)",
            "who_decides": ("only the account whose username is the scholar's id" if on else
                            "the Owner, on the named scholar's behalf: " + ATTESTED)}


@router.get("/status")
async def scholar_review_status():
    return {**gate_status(), "roster": {k: _public(v) for k, v in roster().items()}, "footing": _footing()}


@router.get("/queue")
async def scholar_review_queue(user: dict | None = Depends(get_current_user)):
    recs = _load(_review_path())
    #  W1698 (FU-1994 part 2) - with sign-in on, the administrator and a scholar on the roster read every item, and no
    #  one else any (_reader); total counts what is listed. With sign-in off, every item, as before
    reads = _reader(user)
    #  G184 (W3543) - an item that nobody can approve says why, beside its text (`closed`); the record itself is unchanged
    shown = {k: ({**r, "closed": _closed(k, r)} if _closed(k, r) else r) for k, r in recs.items()} if reads else {}
    out = {"items": sorted(shown.values(), key=lambda r: str(r.get("submitted_at") or ""), reverse=True),
           "total": len(shown), "footing": _footing()}
    if auth_enabled():
        out["items_basis"] = {"everyone": ADMIN_READS, "scholar": SCHOLAR_READS}.get(reads, NONE_READ)
    #  W1809 (merged round M40, P5.20 clause 8) - the automated screen beside each withheld item and the queue in its
    #  stated order, for a caller who reads the items and for whom the screen's hold opens; for everyone else this
    #  answer is as before. The screen reads the records and writes nothing (religious_domain/screening.py)
    from agentic_core.religious_domain import screening as _screening
    return _screening.queue_answer(out, shown, user)


@router.post("/roster")
async def scholar_review_add(req: ScholarRequest, user: dict | None = Depends(get_current_user)):
    sid, name, cred = req.scholar_id.strip(), req.name.strip(), req.credential.strip()
    if not (sid and name and cred):
        raise HTTPException(status_code=422, detail="A scholar is recorded with an id, a name and a stated "
                                                    "credential; none may be blank.")
    if auth_enabled() and not (isinstance(user, dict) and user.get("role") == "admin"):
        raise HTTPException(status_code=403, detail="Only an administrator adds a scholar to the roster.")
    #  W1773 (FU-1932) - a scholar is rostered on open tracks only: each is a register row the Owner chose
    from agentic_core.religious_domain import lessons as _lessons
    wanted = [str(x).strip() for x in req.tracks if str(x).strip()]
    shut = sorted(set(wanted) - set(_lessons.open_track_ids()))
    if shut:
        raise HTTPException(status_code=422, detail=(
            f"{', '.join(shut)} is not an open lesson track, so no scholar is rostered on it: "
            f"{_lessons.tracks_said()}. Nothing was recorded."))
    by = (user.get("username") if isinstance(user, dict) and auth_enabled() else "the Owner (single-user mode)")
    return {"scholar_id": sid, **add_scholar(sid, name, cred, added_by=str(by), tracks=wanted),
            "credential_basis": "the credential is recorded as stated; this platform has not verified it"}


class RetireRequest(BaseModel):
    reason: str


@router.post("/roster/{scholar_id}/retire")
async def scholar_review_retire(scholar_id: str, req: RetireRequest, user: dict | None = Depends(get_current_user)):
    """W796 (FU-980 R1[3]) - take a scholar off the roster. Kept, never deleted; their earlier decisions stand."""
    if not req.reason.strip():
        raise HTTPException(status_code=422, detail="A scholar is retired with a stated reason; it may not be blank.")
    if auth_enabled() and not (isinstance(user, dict) and user.get("role") == "admin"):
        raise HTTPException(status_code=403, detail="Only an administrator retires a scholar from the roster.")
    by = (user.get("username") if isinstance(user, dict) and auth_enabled() else "the Owner (single-user mode)")
    entry = retire_scholar(scholar_id.strip(), req.reason.strip(), retired_by=str(by))
    if entry is None:
        raise HTTPException(status_code=404, detail=f"{scholar_id!r} is not on the scholar roster, so nothing was retired.")
    return {"scholar_id": scholar_id, "retired": entry, "scholars_on_roster": len(roster()),
            "basis": ("taken off the roster and kept in the retired record; decisions this scholar recorded before "
                      "stay as recorded, and they can approve nothing from now")}


def _decide_any(content_key: str, scholar_id: str, approve: bool, note: str, entered_by: str, attestation: str,
                user=None, seen_hash=None):
    """W1773 (FU-1932) - a key that begins "qep-lesson:" names a lesson record, decided by lessons.decide: accepted
    only from a scholar rostered for that lesson's track, entered under the roster's id. Every other key as before.
    Review 1 (2026-11-29) - probed: once rostered, the administrator's account, a W1672 reviewer's and the Owner's adult
    review account each recorded an approval that made a lesson publishable. With sign-in on, a lesson is decided by a
    scholar's own account only: lessons.not_a_scholars_account names those it refuses (403, nothing written)."""
    from agentic_core.religious_domain import lessons as _lessons
    if str(content_key).startswith(_lessons.KEY_PREFIX):
        why = _lessons.not_a_scholars_account(user)
        if why:
            raise HTTPException(status_code=403, detail=why)
        from agentic_core.config import StoreUnavailable
        try:
            return _lessons.decide(content_key[len(_lessons.KEY_PREFIX):], scholar_id, approve, note,
                                   entered_by=entered_by, attestation=attestation, seen_hash=seen_hash)
        except StoreUnavailable as e:
            raise HTTPException(status_code=503, detail=f"{e}. Nothing was recorded.")
    #  W1905 - a named author's lesson or explanation (a versioned key): decided only on a version put to the scholars,
    #  by a scholar rostered for its track in a current spell (W1773's rule), the track and spell recorded with it
    #  G51 (W1915, P6.7 clause 3) - ONE QUEUE KIND: an Ask a Scholar answer (scholar-answer:<question>:v<n>), written
    #  by a rostered scholar, is released only by that same scholar on the exact version (community/scholar_questions)
    if str(content_key).startswith(ASK_PREFIX):
        from agentic_core.religious_domain.community import scholar_questions as _sq51
        why = _sq51.decision_problem(content_key, scholar_id)[0] if roster() else None
        if why:
            return {"ok": False, "record": None, "reason": "not_decidable", "detail": why}
        return decide(content_key, scholar_id, approve, note, entered_by=entered_by, attestation=attestation,
                      seen_hash=seen_hash, extra={"ask_checked": True})
    from agentic_core.religious_domain.authored_lessons import store as _al1905
    if str(content_key).startswith(AUTHORED_PREFIXES):
        from agentic_core.config import StoreUnavailable
        try:
            why, extra = _al1905.decision_problem(content_key, scholar_id) if roster() else (None, {})
        except StoreUnavailable as e:
            raise HTTPException(status_code=503, detail=f"{e}. Nothing was recorded.")
        if why:
            return {"ok": False, "record": None, "reason": "not_decidable", "detail": why}
        return decide(content_key, scholar_id, approve, note, entered_by=entered_by, attestation=attestation,
                      seen_hash=seen_hash, extra=extra)
    return decide(content_key, scholar_id, approve, note, entered_by=entered_by, attestation=attestation,
                  seen_hash=seen_hash)


NOT_A_SCHOLARS_DECISION = ("Religious content is not decided by the administrator's account or a child's, even with "
                           "its name on the scholar roster: the scholar decides from their own account. Nothing was "
                           "recorded.")


def _refuse_not_a_scholars_account(user, content_key=None) -> None:
    """Review 2 of M21 (2026-11-29) - probed with sign-in on: the administrator's account put its own name on the roster
    (POST /roster) and then approved a model-written religious text under that name at /decide, and the text was shown;
    M24's check (lessons.not_a_scholars_account) held only a lesson's key. Now, of any key and of the children's pack,
    a rostered name whose account is the administrator's or a child's is refused (403, nothing written). A reviewer's
    account (W1671's invited role) still decides as before (W1673 holds it); a tester's is
    refused first by _refuse_a_tester; a lesson's key is left to _decide_any, which refuses in the lesson's own words;
    and a name not on the roster to the decision, which refuses it as before (409)."""
    from agentic_core.auth import core as _core
    from agentic_core.religious_domain import lessons as _lessons
    if content_key is not None and str(content_key).startswith(_lessons.KEY_PREFIX):
        return
    me = user.get("username") if isinstance(user, dict) else None
    if not isinstance(roster().get(me), dict):
        return
    if not isinstance(user, dict) or user.get("role") == "admin" or _core.is_child_account(user):
        raise HTTPException(status_code=403, detail=NOT_A_SCHOLARS_DECISION)


@router.post("/decide")
async def scholar_review_decide(req: DecisionRequest, user: dict | None = Depends(get_current_user)):
    if auth_enabled():
        _refuse_a_tester(user)                   # W1673 - before the account's name is compared
        _never_decides(user)                     # W1809 (M40) - nor a review account the Owner's command made
        me = user.get("username") if isinstance(user, dict) else None
        if not scholar_account_is(user, req.scholar_id):          # W3102 - by the roster entry's account id
            raise HTTPException(status_code=403, detail=(
                "With authentication on, a decision is entered only by the scholar's own account "
                f"({req.scholar_id!r}); nobody decides on a scholar's behalf."))
        _refuse_not_a_scholars_account(user, req.content_key)     # review 2 of M21 - every key, not only a lesson's
        refuse_not_a_tajwid_scholar(user, req.content_key)        # review 1 of M36 - a tajwid rule fails closed
        seen = tajwid_seen(req.content_key, req.seen_hash)       # review 2 of M36 - the text shown
        out = _decide_any(req.content_key, req.scholar_id, req.approve, req.note,
                          entered_by=str(me), seen_hash=seen, attestation=OWN_ACCOUNT, user=user)
    else:
        seen = tajwid_seen(req.content_key, req.seen_hash)       # review 2 of M36 - the text shown
        out = _decide_any(req.content_key, req.scholar_id, req.approve, req.note,
                          entered_by="the Owner (single-user mode)", seen_hash=seen, attestation=ATTESTED)
    if not out["ok"]:
        raise HTTPException(status_code=409, detail=out["detail"])
    return out


# -- W739 (P5.21, Owner ruling 2026-10-14) - THE CHILDREN'S TOOLS' APPROVAL PACK, READ AND DECIDED AS ONE ------
#  agentic_core/religious_domain/approval_pack.py assembles it; these routes show it whole (as data and as one
#  document) and record one decision on the pack the scholar read. Plain def: each reads files.
from fastapi.responses import PlainTextResponse, Response       # noqa: E402


class PackDecisionRequest(BaseModel):
    scholar_id: str
    decision: str
    seen_hash: str
    notes: str = ""
    section_notes: Dict[str, str] = {}


@router.get("/edition-file")
def scholar_review_edition_file(user: dict | None = Depends(get_current_user)):
    """G184 review 2 - the whole file a scholar is asked to confirm as the edition of the Qur'an's text: its own bytes, with
    the publisher's copyright block and terms in them, so the scholar can read it and check its fingerprint before deciding."""
    from agentic_core.religious_domain import pinned_text as _pt
    if not _pt.pinned():
        raise HTTPException(status_code=404, detail="No file of the Qur'an's text is kept with this platform.")
    try:
        got = _pt.whole_file(user)
    except LookupError as e:
        raise HTTPException(status_code=409, detail=str(e)) from None
    if got is None:
        from agentic_core.religious_domain.api import TextNotHere, _not_here      # the hold's one answer, said in one place
        raise _not_here(TextNotHere(_pt.HELD))
    raw, name = got
    return Response(raw, media_type="text/plain; charset=utf-8", headers={
        "Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})


@router.get("/pack")
def scholar_pack(user: dict | None = Depends(get_current_user)):
    from agentic_core.religious_domain.approval_pack import assemble, children_tools_open
    #  W1698 - the pack as this caller may read it (_pack_for)
    return {**_pack_for(assemble(), user), "children_tools": children_tools_open(), "footing": _footing()}


@router.get("/pack.md", response_class=PlainTextResponse)
def scholar_pack_document(user: dict | None = Depends(get_current_user)):
    from agentic_core.religious_domain.approval_pack import as_document, assemble
    #  W1698 - the same pack as one document, narrowed as the pack is (_pack_for)
    return PlainTextResponse(as_document(_pack_for(assemble(), user)), media_type="text/markdown; charset=utf-8")


@router.post("/pack/decide")
def scholar_pack_decide(req: PackDecisionRequest, user: dict | None = Depends(get_current_user)):
    from agentic_core.religious_domain.approval_pack import decide as _decide_pack
    if auth_enabled():
        _refuse_a_tester(user)                   # W1673 - before the account's name is compared
        _never_decides(user)                     # W1809 (M40) - nor a review account the Owner's command made
        me = user.get("username") if isinstance(user, dict) else None
        if not scholar_account_is(user, req.scholar_id):          # W3102 - by the roster entry's account id
            raise HTTPException(status_code=403, detail=(
                "With authentication on, a decision on the pack is entered only by the scholar's own account "
                f"({req.scholar_id!r}); nobody decides on a scholar's behalf."))
        _refuse_not_a_scholars_account(user)     # review 2 of M21
        out = _decide_pack(req.scholar_id, req.decision, req.notes, req.section_notes, seen_hash=req.seen_hash,
                           entered_by=str(me), attestation=OWN_ACCOUNT)
    else:
        out = _decide_pack(req.scholar_id, req.decision, req.notes, req.section_notes, seen_hash=req.seen_hash,
                           entered_by="the Owner (single-user mode)", attestation=ATTESTED)
    if not out["ok"]:
        raise HTTPException(status_code=409, detail=out["detail"])
    return out


# -- W946 (P5.21) - A REFLECTION PROMPT IS A PERSON'S WORDS, SHOWN ONLY ONCE A SCHOLAR APPROVES THEM ---------------
#  The children's reflection tool (agentic_core/api/qep_children.py) shows only prompts a scholar on the roster has
#  approved in their exact text. A person proposes each one here; this platform composes none. Proposing never
#  approves: the prompt waits IN REVIEW and is in the scholar's pack. A prompt holding Arabic is refused, because
#  every verse a child sees is fetched from a named edition (R1), never typed into a prompt.
import re as _re946                                              # noqa: E402

REFLECTION_PREFIX = "children-reflection:"
REFLECTION_SURFACE = "children-reflection-prompt"
_REFLECTION_MOST_CHARS = 400
_ARABIC = _re946.compile("[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")


class ReflectionPromptRequest(BaseModel):
    model_config = {"extra": "forbid"}
    text: str


@router.post("/reflection-prompts")
def scholar_review_reflection_prompt(req: ReflectionPromptRequest, user: dict | None = Depends(get_current_user)):
    text = " ".join(str(req.text).split())
    if not text:
        raise HTTPException(status_code=422, detail="A reflection prompt is written by a person; it may not be blank.")
    if len(text) > _REFLECTION_MOST_CHARS:
        raise HTTPException(status_code=422, detail=f"A reflection prompt is at most {_REFLECTION_MOST_CHARS} "
                                                    f"characters.")
    if _ARABIC.search(text):
        raise HTTPException(status_code=422, detail=(
            "A reflection prompt holds no Arabic. Every verse a child sees is fetched from a named edition, "
            "never typed into a prompt."))
    if auth_enabled() and not (isinstance(user, dict) and user.get("role") == "admin"):
        raise HTTPException(status_code=403, detail="Only an administrator proposes a reflection prompt.")
    rec = submit_if_new(REFLECTION_PREFIX + body_hash(text)[:16], REFLECTION_SURFACE, text, served_by="person")
    if rec.get("state") == NOT_QUEUED:
        raise HTTPException(status_code=409, detail=rec["why"])
    return {**rec, "basis": ("proposed for the children's reflection tool; it is shown to no one until a scholar "
                             "on the roster approves this exact text")}



# -- W1814 (merged round M36; P5.21 tool 7) - A TAJWID RULE IS A PERSON'S TEXT, SHOWN ONLY ONCE A SCHOLAR APPROVES IT --
#  The children's tajwid companion (agentic_core/api/qep_children.py) shows only rules a scholar on the roster has
#  approved in their exact text. A person proposes each rule here, as W946's prompts are proposed; this platform
#  composes none. The approved text is the rule's whole record: its name, its words, the transmission it is taught in
#  (Hafs from Asim, the item's one reading) and, if the person names one, its example's address in the register of
#  sources. So an edit to any of them under the same name is a new text: the record goes back to in review, and the old
#  approval no longer covers it. Arabic script is refused (a verse is fetched, never typed); proposing never approves.
TAJWID_PREFIX = "children-tajwid:"
TAJWID_SURFACE = "children-tajwid-rule"
TAJWID_TRANSMISSION = "Hafs from Asim"
_TAJWID_NAME_MOST = 80
_TAJWID_TEXT_MOST = 600
_TAJWID_ADDRESS_MOST = 300
_TAJWID_ROW = _re946.compile(r"[a-z0-9][a-z0-9-]{0,79}")
TAJWID_NO_ARABIC = ("A tajwid rule holds no Arabic script: a verse is fetched from a named edition and named by its "
                    "address, never typed into a rule.")


class TajwidExample(BaseModel):
    model_config = {"extra": "forbid"}
    register_row: str
    address: str


class TajwidRuleRequest(BaseModel):
    model_config = {"extra": "forbid"}
    name: str
    text: str
    example: Optional[TajwidExample] = None


def tajwid_rule_body(name: str, text: str, example: Optional[Dict[str, str]] = None) -> str:
    """The rule's whole text, as the scholar reads and approves it."""
    said = (f"Example: {example['address']} (the register of sources, row {example['register_row']})" if example
            else "Example: none named")
    return "\n".join([f"Rule: {name}", text, f"Transmission: {TAJWID_TRANSMISSION}", said])


def tajwid_fields(rec: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The rule's fields from its record (kept in its reference), or None when they cannot be read."""
    import json as _json1814
    try:
        f = _json1814.loads(str(rec.get("reference") or ""))
    except ValueError:
        return None
    if not (isinstance(f, dict) and isinstance(f.get("name"), str) and isinstance(f.get("text"), str)):
        return None
    ex = f.get("example")
    if ex is not None and not (isinstance(ex, dict) and set(ex) == {"register_row", "address"}):
        return None
    return {"name": f["name"], "text": f["text"], "example": ex}


def _tajwid_arabic(text: str) -> bool:
    import unicodedata as _ud1814
    from agentic_core.religious_domain.circle import _ARABIC as _A1814
    return bool(text) and bool(_A1814.search(text) or _A1814.search(_ud1814.normalize("NFKC", text)))


@router.post("/tajwid-rules")
def scholar_review_tajwid_rule(req: TajwidRuleRequest, user: dict | None = Depends(get_current_user)):
    import json as _json1814
    name = " ".join(str(req.name).split())
    text = " ".join(str(req.text).split())
    if not name or not text:
        raise HTTPException(status_code=422, detail="A tajwid rule is written by a person: its name and its words, "
                                                    "neither blank.")
    if len(name) > _TAJWID_NAME_MOST or len(text) > _TAJWID_TEXT_MOST:
        raise HTTPException(status_code=422, detail=(f"A tajwid rule's name is at most {_TAJWID_NAME_MOST} characters "
                                                     f"and its words at most {_TAJWID_TEXT_MOST}."))
    example = None
    if req.example is not None:
        example = {"register_row": str(req.example.register_row).strip(),
                   "address": " ".join(str(req.example.address).split())}
        if not _TAJWID_ROW.fullmatch(example["register_row"]) or not example["address"] or len(
                example["address"]) > _TAJWID_ADDRESS_MOST:
            raise HTTPException(status_code=422, detail=(
                "An example names a row of the register of sources by its id and the example's address there "
                f"(at most {_TAJWID_ADDRESS_MOST} characters); it is never the recording itself."))
    if any(_tajwid_arabic(s) for s in (name, text, *(example or {}).values())):
        raise HTTPException(status_code=422, detail=TAJWID_NO_ARABIC)
    if auth_enabled():
        _refuse_a_tester(user)                   # W1673 - a tester's account proposes no religious content either
        if not (isinstance(user, dict) and user.get("role") == "admin"):
            raise HTTPException(status_code=403, detail="Only an administrator proposes a tajwid rule.")
    body = tajwid_rule_body(name, text, example)
    ref = _json1814.dumps({"name": name, "text": text, "example": example}, sort_keys=True, ensure_ascii=False)
    key = TAJWID_PREFIX + body_hash(name.lower())[:16]
    recs = _load(_review_path())
    was = recs.get(key)
    rec = submit_if_new(key, TAJWID_SURFACE, body, ref, served_by="person")
    if rec.get("state") == NOT_QUEUED:
        raise HTTPException(status_code=409, detail=rec["why"])
    return {**rec, "transmission": TAJWID_TRANSMISSION,
            "replaced": bool(was and was.get("body_hash") != rec.get("body_hash")),
            "basis": ("proposed for the children's tajwid companion; it is shown to no one until a scholar on the "
                      "roster approves this exact text, and an edited text waits for a new approval")}


TAJWID_NOT_A_SCHOLAR = ("A tajwid rule is approved only by a scholar on the roster from their own plain account: never an "
                        "administrator's, a reviewer's, one of the Owner's review accounts, a child's or a tester's, even "
                        "with its name on the roster. Nothing was recorded.")


def refuse_not_a_tajwid_scholar(user, content_key) -> None:
    """Review 1 of M36 (2026-11-30) - probed with sign-in on: a W1672 reviewer's account and one of the Owner's adult
    review accounts, each with its own name put on the roster, approved a tajwid rule at /decide, and the rule was shown
    on the children's companion. With sign-in on, a tajwid rule's decision now FAILS CLOSED as a lesson's does
    (lessons.not_a_scholars_account: a plain account, role "user", no other kind's mark, rostered): 403, nothing
    written. With sign-in off the Owner enters the named scholar's decision, attested, as every decision is entered."""
    wording = str(content_key or "").startswith(ATTESTATION_WORDING_PREFIX)     # M44 (W1828), review 2
    authored = str(content_key or "").startswith(AUTHORED_PREFIXES)            # W1905 - a lesson or an explanation
    edition = str(content_key or "").startswith(EDITION_PREFIX)                # G184 - the Qur'an's edition
    if not str(content_key or "").startswith(TAJWID_PREFIX) and not wording and not authored and not edition:
        return
    from agentic_core.religious_domain import lessons as _lessons1814
    if _lessons1814.not_a_scholars_account(user):
        raise HTTPException(status_code=403, detail=EDITION_NOT_A_SCHOLAR if edition else AUTHORED_NOT_A_SCHOLAR if authored else (
            WORDING_NOT_A_SCHOLAR if wording else TAJWID_NOT_A_SCHOLAR))


#  the footings a tajwid rule's approval is shown on: entered at /decide by the scholar's own account (sign-in on) or by
#  the Owner for the named scholar (sign-in off, attested). A decision recorded by any other path (decide() called from
#  code, e.g. the authoring reactor, which names a rostered id and records no footing) is not shown
TAJWID_FOOTINGS = (OWN_ACCOUNT, ATTESTED)


#  Review 2 of M36 (2026-11-30) - probed with sign-in on: the scholar read a rule's text in the queue, the administrator
#  then proposed an edited text under the same name, and the scholar's approval at /decide covered the edited text,
#  which the companion showed. A tajwid rule's decision now carries the fingerprint of the text the scholar was shown
#  (seen_hash: the body_hash the queue lists beside the body) and is refused (409, nothing written) when it is missing
#  or is not the text's now; the record keeps the fingerprint seen, and the companion shows a rule only when the
#  fingerprint its approval carries is its text's. Any other key's decision is checked too when it carries one.
#  G81 (FU-2154) - and every other key's decision now carries one: decide() refuses one without it (NOT_SEEN), and
#  published_body shows a text only where the fingerprint its approval carries is that text's.
NOT_SEEN = ("Religious content is decided on the text the scholar was shown: send that text's fingerprint (seen_hash, "
            "the body_hash the queue lists beside it). Nothing was recorded.")
APPROVED_UNSEEN = ("This was approved, but the approval does not carry the fingerprint of the text the scholar was "
                   "shown, so it cannot be shown that this text is the one approved. It is withheld until a scholar "
                   "decides on it again.")
TAJWID_NOT_SEEN = ("A tajwid rule is decided on the text the scholar was shown: send that text's fingerprint (seen_hash, "
                   "the body_hash the queue lists beside it). Nothing was recorded.")


def tajwid_seen(content_key, seen_hash) -> Optional[str]:
    """The fingerprint a decision carries: required of a tajwid rule's decision (409 without it), checked by decide()
    against the text's now for any key that carries one. G81: every other key's is required by decide() itself, after
    its own refusals (no scholar engaged, not on the roster, not submitted)."""
    seen = str(seen_hash or "").strip() or None
    if seen is None and str(content_key or "").startswith(TAJWID_PREFIX):
        raise HTTPException(status_code=409, detail=TAJWID_NOT_SEEN)
    if seen is None and str(content_key or "").startswith(AUTHORED_PREFIXES):      # W1905 - a lesson or explanation
        raise HTTPException(status_code=409, detail=AUTHORED_NOT_SEEN)
    if seen is None and str(content_key or "").startswith(ATTESTATION_WORDING_PREFIX):     # M44 (W1828), review 2
        raise HTTPException(status_code=409, detail=WORDING_NOT_SEEN)
    if seen is None and str(content_key or "").startswith(ASK_PREFIX):     # G51 (W1915) - an Ask a Scholar answer
        raise HTTPException(status_code=409, detail=ASK_NOT_SEEN)
    return seen


#  M44 (W1828), review 2 (2026-11-30) - probed with sign-in on: the sentence the platform shows around an educator's
#  attestation (religious_domain/circle_extras/pinned.py, WORDING_KEY) was approved at /decide with no fingerprint
#  after it had been changed and queued again, so a learner was shown a sentence no scholar had read; a W1672
#  reviewer's account on the roster approved it too; and decide() called from code opened it. Its decision is now
#  taken as a tajwid rule's is: only from a scholar's own plain account (403 otherwise, nothing written) and only with
#  the fingerprint of the text shown (409 without it), and pinned.wording_approved shows it only on an approval
#  entered at /decide on that exact text.
ATTESTATION_WORDING_PREFIX = "circle-attestation-wording:"
#  G184 - the edition of the Qur'an's text, by its file's digest (religious_domain/pinned_text.statement): as the wording above
EDITION_PREFIX = "quran-edition:"
EDITION_NOT_A_SCHOLAR = ("The edition of the Qur'an's text is confirmed only by a scholar on the roster from their own plain "
                         "account: never an administrator's, a reviewer's, one of the Owner's review accounts, a child's or a "
                         "tester's, even with its name on the roster. Nothing was recorded.")
EDITION_FROM_CODE = ("The edition of the Qur'an's text is confirmed only at the scholar review's decide route, by a scholar in "
                     "person, on the statement they were shown: never by code, an AI or an issued key. Nothing was recorded.")
#  W1905 - a named author's lesson and its explanations (religious_domain/authored_lessons): decided as a tajwid rule
#  is, only from a scholar's own plain account (403 otherwise) and only with the fingerprint of the text shown (409)
AUTHORED_PREFIXES = ("lesson:", "explanation:", "quiz:")     # G49 (W1907) - and a lesson's quiz
#  G51 (W1915, P6.7 clause 3) - Ask a Scholar by people: an answer a rostered scholar wrote, one version a key
ASK_PREFIX = "scholar-answer:"
ASK_NOT_SEEN = ("An Ask a Scholar answer is released on the version the scholar was shown: send that text's fingerprint "
                "(seen_hash, the body_hash the answer route gave). Nothing was recorded.")
ASK_FROM_CODE = ("An Ask a Scholar answer is released only at the scholar review's decide route, by the scholar who "
                 "wrote it, with the fingerprint of the text shown. Nothing was recorded.")
AUTHORED_NOT_A_SCHOLAR = ("A lesson or an explanation is approved only by a scholar on the roster from their own "
                          "plain account: never an administrator's, a reviewer's, one of the Owner's review "
                          "accounts, a child's or a tester's, even with its name on the roster. Nothing was recorded.")
AUTHORED_NOT_SEEN = ("A lesson or an explanation is decided on the version the scholar was shown: send that text's "
                     "fingerprint (seen_hash, the body_hash the queue lists beside it). Nothing was recorded.")
AUTHORED_FROM_CODE = ("A lesson or an explanation is decided only at the scholar review's decide route, by a "
                      "scholar rostered for its track, with the fingerprint of the text shown. Nothing was "
                      "recorded.")
WORDING_NOT_A_SCHOLAR = ("The sentence shown around an educator's attestation is approved only by a scholar on the "
                         "roster from their own plain account: never an administrator's, a reviewer's, one of the "
                         "Owner's review accounts, a child's or a tester's, even with its name on the roster. Nothing "
                         "was recorded.")
WORDING_NOT_SEEN = ("The sentence shown around an educator's attestation is decided on the text the scholar was "
                    "shown: send that text's fingerprint (seen_hash, the body_hash the queue lists beside it). "
                    "Nothing was recorded.")


def stands_on_seen_text(content_key: str, body: str) -> bool:
    """M44 (W1828), review 2: whether this exact text is approved by a decision entered at /decide (the scholar's own
    account, or the Owner for the named scholar with sign-in off) that carried the fingerprint of this text, as the
    children's tajwid companion reads a rule (M36). A store not read whole approves nothing."""
    try:
        rec = _load(_review_path()).get(content_key)
    except Exception:                       # noqa: BLE001 - a review store not read whole approves nothing
        return False
    h = body_hash(body)
    return (isinstance(rec, dict) and rec.get("state") == APPROVED and rec.get("body_hash") == h
            and rec.get("seen_hash") == h and rec.get("attestation") in (OWN_ACCOUNT, ATTESTED))
