"""HUMAN MODERATION (G48: W1902, P6.2 clause 2; FU-2822). Not a route module: agentic_core/api/qep_moderation.py asks
it, and religious_domain/moderation_assist.py (X11, the flag-only assist) adds to its queue through open_flag alone.

P6.2 CLAUSE 2, as written: "human moderation: a report control, a queue, a roster of named moderators, a decision under
the moderator's name, an appeal and a takedown; with it, by the default of about 22:40, X11's flag-only AI moderation:
the AI adds a post to a named moderator's queue and never hides, removes or decides (built, held, ON for review); while
access is review-only the Owner moderates (question 50 deferred to public release)". ACCEPT: "a moderation decision
without a rostered moderator's name is refused; a model on the moderation path only flags".

1. THE ROSTER. A moderator is named only by the Owner's command on the machine (no route, page, reviewer, tester or
   model names one):

       python -m agentic_core.religious_domain.moderation roster-add ACCOUNT --confirm ACCOUNT
       python -m agentic_core.religious_domain.moderation roster-end ACCOUNT --confirm ACCOUNT

   A moderator is an adult account whose access stands: never a child's, a reviewer's (role reviewer) or a tester's.
   WHILE ACCESS IS REVIEW-ONLY THE OWNER MODERATES: until the Owner's dated release of H58 only an account the hold
   opens for (the administrator, who is the Owner, and the Owner's adult review accounts) can be rostered. A rostered
   moderator's turn is ended by the same command (ended_on kept); nothing is removed.
2. THE REPORT CONTROL. A signed-in adult the hold opens for reports something of a registered kind (KINDS) with one of
   REASONS and, if they wish, their own words. A child's account reports through child mode's own route
   (report_by_child): its report goes to a person only, never to the assist or any model.
   A post of a board whose words may ask for a ruling opens a case of its own by a fixed rule of words, no model
   (open_word_check, G150): the post waits, seen by its author alone, until its moderator decides.
3. THE QUEUE. Each case is given to a NAMED moderator at once (the rostered moderator with the fewest open cases who is
   neither the reporter nor the case's subject; ties by roster order); with none rostered it waits, said so, and is
   given out when the Owner rosters one. A moderator reads their own queue only.
4. A DECISION is made only by the case's named moderator, under their name and id, with one of OUTCOMES and their
   reasons. A caller who is not a rostered moderator is refused (403) and nothing is written. No machine decides: no
   function here is called by a model, and the assist never reaches decide, takedown or appeal (a static guard).
5. AN APPEAL. The reporter or the case's subject appeals a decision once, in their own words. It goes to a rostered
   moderator who did NOT make the decision; with none it waits, said so. The appeal's moderator upholds or overturns,
   under their name; the decision's own moderator is refused.
6. A TAKEDOWN is a decision's outcome for a kind that can be taken down: the thing is marked taken down (is_taken_down,
   which the kind's own reader asks) and KEPT; nothing is deleted. An overturned appeal lifts it, recorded with who
   and when. An account is never taken down here: a suspension is the administrator's act in the console (W1900).

HOLD H58 (docs/HOLDS_REGISTER.json): built, held from the public, ON for the Owner's review accounts. Every route
answers 423 before any read or write unless sign-in is on and either the Owner's dated release of H58 is in its row or
the account signed in is one the hold opens for (holds.is_open).

ONE STORE: STORE under the data root, read whole (an unreadable store is refused with 503, nothing written) and written
whole by replace under its lock (config.store_lock, config.atomic_write_json; W1517). Its retention entry is
docs/RETENTION_REGISTER.json; the erasure is erase_person.HOOKS' row.
"""
from __future__ import annotations

import argparse
import re
import time
import unicodedata
import uuid
from typing import Any, Callable, Dict, List, Optional

STORE = "qep_moderation.json"
COMMAND = "python -m agentic_core.religious_domain.moderation"
HOLD_ID = "H58"
PARTS = ("moderators", "cases", "decisions", "appeals", "takedowns")
WORDS_CAP = 500
CHILD_WORDS_CAP = 300
REF_CAP = 120
ERASED = "an erased account"
ASSIST = "the flag-only assist"           # who opened a case the assist flagged: never a person's name
WORD_CHECK = "the board's word check"     # G150 (FU-2933): a fixed rule of words, no model; a person then decides
REASONS = ("harassment", "hate", "spam", "sexual_content", "self_harm", "misrepresents_the_religion", "other")
OUTCOMES = ("no_action", "takedown")
APPEAL_OUTCOMES = ("upheld", "overturned")
CHILD_KIND = "child_concern"
#  THE KINDS a report names. "account" is this round's (a person's conduct, the account named); G51 registers its
#  board's posts and events below. A kind says whether its thing can be taken down and who its subject is.
KINDS: Dict[str, Dict[str, Any]] = {
    "account": {"says": "a person's conduct on the platform (the account named)", "takedown": False,
                "subject": lambda ref: ref},
    CHILD_KIND: {"says": "a child told someone, from child mode (a person reads it; no model ever does)",
                 "takedown": False, "subject": lambda ref: None},
}


#  G51 (W1914, W1915; P6.7 clauses 1-2; FU-2889) - THE REPORT HOOK: a board's post or reply, and an event, can be reported
#  and taken down (kept: their readers ask is_taken_down); the subject is the post's author or the event's organiser.
#  Only the thing's id reaches a case: never an event's address.
def _post_author(ref):
    from agentic_core.religious_domain.community import boards as _bo
    return _bo.author_of(ref)


def _event_organiser(ref):
    from agentic_core.religious_domain.community import events as _ev
    return _ev.organiser_of(ref)


KINDS["board_post"] = {"says": "a post or reply on a board (G51, W1914)", "takedown": True, "subject": _post_author}
KINDS["community_event"] = {"says": "an event on a board (G51, W1915)", "takedown": True, "subject": _event_organiser}

HELD = ("Held: moderation (reports, a queue of named moderators, decisions, appeals and takedowns) is built and held from "
        "the public until the Owner's dated release. It is open only to the Owner's review accounts (hold H58), and this "
        "account is not one of them. Nothing was read or written.")
SIGNED_OUT = ("Sign-in is off, so nothing is kept here: a report, a decision or an appeal is kept only under a signed-in "
              "person's name. Nothing was read or written.")
CHILD_HERE = ("This is a child's account: a child tells someone from child mode's own page. "
              "Nothing was read or written.")
REVIEWER_NEVER = ("This is a reviewer's account: a reviewer reads only its own, so it neither reports nor moderates "
                  "another's. Nothing was read or written.")
NOT_A_MODERATOR = ("This account is not on the roster of moderators, so it makes no moderation decision and reads no "
                   "queue: a decision is made only under a rostered moderator's name. Nothing was read or written.")
NOT_YOURS = "No case, decision or appeal of that id is yours to act on, so nothing was read or changed."
NO_KIND = "That is not a kind of thing that can be reported here; nothing was written."
NO_REASON = "That is not one of the reasons a report gives; nothing was written."
ALREADY_DECIDED = "This case is already decided under its moderator's name; nothing was changed."
NO_TAKEDOWN = ("This kind of thing is not taken down here: an account is suspended by the administrator from the "
               "console, reversibly and under their name. Nothing was changed.")
ALREADY_APPEALED = "This decision has already been appealed once; nothing was written."
NOT_A_PARTY = "Only the person who reported, or the person the case is about, appeals its decision; nothing was written."
SAME_MODERATOR = ("The moderator who made a decision never decides its appeal: an appeal goes to a different person. "
                  "Nothing was changed.")
WAITS_NONE = ("No moderator is rostered yet, so this waits, said so, until the Owner rosters one (while access is "
              "review-only the Owner moderates). Nothing is hidden or removed meanwhile.")
WAITS_SECOND = ("No rostered moderator other than the one who decided is free to hear this appeal, so it waits, said "
                "so, until the Owner rosters another. The decision stands meanwhile.")
ONLY_OWNER = ("While access is review-only the Owner moderates: until the Owner's dated release of hold H58 only the "
              "administrator's account or one of the Owner's own review accounts is rostered. Nothing was written.")
SCOPE = ("moderation by named people: each decision is a rostered moderator's, under their name; a model only flags a "
         "case into a named moderator's queue; a takedown marks a thing taken down and keeps it; nothing is deleted")


class Refusal(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


# ── the gate (hold H58) ───────────────────────────────────────────────────────────────────────────────────────────
def _signed_in() -> bool:
    from agentic_core.auth.core import auth_enabled
    from agentic_core import preview as _pv3400
    return auth_enabled() or _pv3400.person() is not None


def _released() -> bool:
    from agentic_core import holds
    try:
        return holds.released(HOLD_ID)
    except Exception:                       # noqa: BLE001 - a register not read whole releases nothing
        return False


def _never(user) -> Optional[str]:
    from agentic_core.auth import core as _core
    if _core.is_child_account(user):
        return CHILD_HERE
    if _core.is_reviewer(user):
        return REVIEWER_NEVER
    return None


def opens(user) -> bool:
    from agentic_core import holds
    u = user if isinstance(user, dict) else None
    return bool(_signed_in() and u and u.get("username") and u.get("user_id")
                and (_released() or holds.is_open("H58", u)))


def caller(user) -> dict:
    """A signed-in adult the hold opens for; a child's and a reviewer's account are refused 403 first."""
    u = user if isinstance(user, dict) else None
    if not _signed_in():
        raise Refusal(423, SIGNED_OUT)
    if isinstance(u, dict) and _never(u):
        raise Refusal(403, _never(u))
    if not opens(u):
        raise Refusal(423, HELD)
    return u


def child_caller(user) -> dict:
    """A child's own account, for child mode's tell-someone report only (the hold's gate, never the adults' routes)."""
    from agentic_core.auth import core as _core
    u = user if isinstance(user, dict) else None
    if not _signed_in():
        raise Refusal(423, SIGNED_OUT)
    if not _core.is_child_account(u):
        raise Refusal(403, "This route is a child's own tell-someone report; an adult reports from the report "
                           "control. Nothing was written.")
    if not opens(u):
        raise Refusal(423, HELD)
    return u


# ── the store ─────────────────────────────────────────────────────────────────────────────────────────────────────
def _today() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime())


def _path():
    from agentic_core.config import data_path
    return data_path(STORE)


def _empty() -> Dict[str, Any]:
    return {k: [] for k in PARTS}


def _read() -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        d = read_json_strict(_path(), _empty, expect=dict)
    except StoreUnavailable:
        raise Refusal(503, "the moderation store could not be read whole; nothing was read or written") from None
    if set(d) != set(PARTS) or not all(isinstance(d[k], list) and all(isinstance(x, dict) for x in d[k])
                                       for k in PARTS):
        raise Refusal(503, "the moderation store could not be read whole; nothing was read or written")
    return d


def _change(fn: Callable[[Dict[str, Any]], Any]) -> Any:
    from agentic_core.config import atomic_write_json, store_lock
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        d = _read()
        out = fn(d)
        atomic_write_json(p, d)
    return out


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:16]}"


def _words(text: Any, cap: int, what: str, required: bool = False) -> Optional[str]:
    t = " ".join(unicodedata.normalize("NFKC", str(text or "")).split())
    if not t:
        if required:
            raise Refusal(422, f"{what} is needed, in your own words (1 to {cap} characters)")
        return None
    if len(t) > cap or re.search(r"[\x00-\x1f\x7f]", t):
        raise Refusal(422, f"{what} is at most {cap} characters on one line")
    return t


def _same(entry: Dict[str, Any], user: dict, name_key: str = "account", id_key: str = "account_id") -> bool:
    return (isinstance(user, dict) and entry.get(name_key) == user.get("username") and bool(entry.get(id_key))
            and str(entry.get(id_key)) == str(user.get("user_id") or ""))


def _active(d: Dict[str, Any]) -> List[Dict[str, Any]]:
    from agentic_core.auth import core as _core
    try:
        users = _core._load_users_strict()
    except Exception:                       # noqa: BLE001 - a users store not read whole: nobody is active
        return []
    out = []
    for m in d["moderators"]:
        if m.get("ended_on"):
            continue
        acct = users.get(m.get("account"))
        if (isinstance(acct, dict) and str(acct.get("user_id")) == str(m.get("account_id"))
                and not _core.access_revoked(acct) and not _core.is_suspended(acct)):
            out.append(m)
    return out


def moderator_of(user) -> Optional[Dict[str, Any]]:
    """The caller's roster entry while their turn stands and their access stands; else None."""
    d = _read()
    return next((m for m in _active(d) if _same(m, user)), None)


def _a_moderator(user) -> Dict[str, Any]:
    m = moderator_of(user)
    if m is None:
        raise Refusal(403, NOT_A_MODERATOR)
    return m


def _open_count(d: Dict[str, Any], m: Dict[str, Any]) -> int:
    return (sum(1 for c in d["cases"] if c.get("status") == "open" and c.get("assigned_to_id") == m["account_id"])
            + sum(1 for a in d["appeals"] if a.get("status") == "open" and a.get("assigned_to_id") == m["account_id"]))


def _pick(d: Dict[str, Any], not_ids: set) -> Optional[Dict[str, Any]]:
    """The rostered moderator with the fewest open items, none of not_ids; ties by roster order."""
    free = [m for m in _active(d) if str(m["account_id"]) not in not_ids]
    if not free:
        return None
    return min(free, key=lambda m: (_open_count(d, m), d["moderators"].index(m)))


def _give(item: Dict[str, Any], m: Optional[Dict[str, Any]]) -> None:
    item["assigned_to"] = m["account"] if m else None
    item["assigned_to_id"] = m["account_id"] if m else None


def _subject_id(kind: str, ref: str) -> Optional[str]:
    from agentic_core.auth import core as _core
    name = KINDS[kind]["subject"](ref)
    if not name:
        return None
    try:
        acct = _core._load_users_strict().get(name)
    except Exception:                       # noqa: BLE001
        return None
    return str(acct.get("user_id")) if isinstance(acct, dict) and acct.get("user_id") else None


def _case_not(c: Dict[str, Any]) -> set:
    return {x for x in (c.get("reporter_id"), c.get("subject_id")) if x}


def _regive(d: Dict[str, Any]) -> None:
    """G48 review 2: an open case or appeal whose moderator is no longer on the roster (a turn ended, access revoked or
    suspended, an erased account) or that waits is given again, to a rostered moderator it may go to (an appeal never
    to the decider or a party), or waits, said so. Without this a case stayed given to someone who can no longer
    decide it, and no one else could: it was never decided and never said to wait."""
    live = {str(m["account_id"]) for m in _active(d)}
    for c in d["cases"]:
        if c.get("status") == "open" and str(c.get("assigned_to_id") or "") not in live:
            _give(c, _pick(d, _case_not(c)))
    for a in d["appeals"]:
        if a.get("status") in ("open", "waiting") and str(a.get("assigned_to_id") or "") not in live:
            m = _pick(d, {str(a.get("not_id"))} | set(a.get("not_ids") or []))
            _give(a, m)
            a["status"] = "open" if m else "waiting"


def is_taken_down(kind: str, ref: str) -> bool:
    """Whether a thing is marked taken down (and not lifted): its kind's own reader asks this. Never deletes."""
    try:
        d = _read()
    except Refusal:
        return False
    return any(t.get("kind") == kind and t.get("ref") == str(ref) and not t.get("lifted_on") for t in d["takedowns"])


# ── 1. the Owner's command: the roster ────────────────────────────────────────────────────────────────────────────
def roster_add(account: str) -> Dict[str, Any]:
    """Name ACCOUNT a moderator. Called by main() alone: no route reaches it."""
    from agentic_core.auth import core as _core
    from agentic_core.religious_domain import circle as _ci
    acct = _core._load_users_strict().get(str(account or ""))
    if not isinstance(acct, dict) or not acct.get("user_id") or _core.access_revoked(acct) \
            or _core.is_suspended(acct):
        raise Refusal(404, "the users store holds no account of that name whose access stands; nothing was written")
    no = _never(acct) or _ci._a_tester(acct)
    if no:
        raise Refusal(403, no)
    if not _released():
        from agentic_core import holds
        if not (acct.get("role") == "admin" or _core._review_kind_of(acct) == "owner-review") \
                or not holds.is_open("H58", acct):
            raise Refusal(409, ONLY_OWNER)

    def run(d):
        if any(_same(m, acct) and not m.get("ended_on") for m in d["moderators"]):
            raise Refusal(409, "that account is already on the roster; nothing was written")
        m = {"account": acct["username"], "account_id": acct["user_id"], "named_on": _today(), "named_by": COMMAND,
             "ended_on": None}
        d["moderators"].append(m)
        _regive(d)                              # a case or appeal that waited is given out now, to someone it may go to
        return m
    return _change(run)


def roster_end(account: str) -> Dict[str, Any]:
    def run(d):
        m = next((m for m in d["moderators"] if m.get("account") == account and not m.get("ended_on")), None)
        if m is None:
            raise Refusal(404, "no rostered moderator of that name; nothing was written")
        m["ended_on"] = _today()
        _regive(d)                              # their open cases and appeals go to another, or wait, said so
        return m
    return _change(run)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog=COMMAND, description="The Owner's command: the roster of named moderators.")
    sub = ap.add_subparsers(dest="what", required=True)
    for name, said in (("roster-add", "name ACCOUNT a moderator"), ("roster-end", "end ACCOUNT's turn (kept)")):
        p = sub.add_parser(name, help=said)
        p.add_argument("account")
        p.add_argument("--confirm", required=True, help="the account's name typed again")
    sub.add_parser("show", help="the roster, and how many cases and appeals are open")
    a = ap.parse_args(argv)
    try:
        if a.what == "show":
            d = _read()
            print("\n".join(f"{m['account']}: named {m['named_on']}" + (f", ended {m['ended_on']}" if m.get("ended_on")
                                                                         else "") for m in d["moderators"])
                  or "no moderator is rostered")
            print(f"{sum(1 for c in d['cases'] if c.get('status') == 'open')} open case(s), "
                  f"{sum(1 for x in d['appeals'] if x.get('status') in ('open', 'waiting'))} open appeal(s)")
            return 0
        if a.confirm != a.account:
            print("the name typed again does not match, so nothing was written")
            return 1
        m = roster_add(a.account) if a.what == "roster-add" else roster_end(a.account)
    except Refusal as r:
        print(f"not done: {r.detail}")
        return 1
    print(f"{m['account']} is on the roster from {m['named_on']}" if a.what == "roster-add"
          else f"{m['account']}'s turn ended on {m['ended_on']} (kept)")
    return 0


# ── 2. the report control ─────────────────────────────────────────────────────────────────────────────────────────
def _open_case(d: Dict[str, Any], kind: str, ref: str, reason: str, words: Optional[str], by: Optional[dict],
               child: bool, flagged: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    c = {"id": _new_id("mc"), "kind": kind, "ref": ref, "reason": reason, "words": words,
         "opened_by": ("words" if flagged.get("by") == WORD_CHECK else "assist") if flagged else "person",
         "reporter": by["username"] if by else (flagged.get("by", ASSIST) if flagged else None),
         "reporter_id": str(by["user_id"]) if by else None,
         "subject_id": _subject_id(kind, ref), "child": bool(child), "opened_on": _today(), "status": "open",
         "assigned_to": None, "assigned_to_id": None, "flag": flagged}
    _regive(d)
    _give(c, _pick(d, _case_not(c)))
    d["cases"].append(c)
    return c


def _case_shown(c: Dict[str, Any], to: str) -> Dict[str, Any]:
    out = {k: c.get(k) for k in ("id", "kind", "ref", "reason", "opened_by", "opened_on", "status", "assigned_to")}
    out["waits"] = WAITS_NONE if c.get("status") == "open" and not c.get("assigned_to") else None
    if to == "moderator":
        out.update({"words": c.get("words"), "reporter": c.get("reporter"), "child": c.get("child"),
                    "flag": c.get("flag")})
    return out


def report(user: dict, kind: str, ref: str, reason: str, words: Any) -> Dict[str, Any]:
    if kind not in KINDS or kind == CHILD_KIND:
        raise Refusal(422, NO_KIND)
    if reason not in REASONS:
        raise Refusal(422, NO_REASON)
    r = _words(ref, REF_CAP, "what is reported", required=True)
    w = _words(words, WORDS_CAP, "your words")
    return _case_shown(_change(lambda d: _open_case(d, kind, r, reason, w, user, False)), "reporter")


def report_by_child(user: dict, words: Any) -> Dict[str, Any]:
    """A child tells someone: a case for a person only (child: True). No model reads it, ever."""
    w = _words(words, CHILD_WORDS_CAP, "your words")
    c = _change(lambda d: _open_case(d, CHILD_KIND, "child mode", "other", w, user, True))
    #  G162's review: with no moderator nobody can read it, and the child is told so
    return {"told": True, "said": CHILD_TOLD if c.get("assigned_to") else CHILD_TOLD_NOBODY, "case": c["id"]}


CHILD_CAN = "A grown-up who looks after this platform can read this. We cannot say when they will."
CHILD_NOBODY = "Tell a grown-up you trust now. Nobody here can read this yet."
CHILD_TOLD = CHILD_CAN + " You did the right thing telling someone."
CHILD_TOLD_NOBODY = "Tell a grown-up you trust now. What you sent is kept, but nobody here can read it yet. You did the right thing."


def child_reads_first(acct: Any) -> str:
    """What a child reads before telling a moderator what they saw: whether anybody could read it at this moment. Held,
    signed out, no moderator, or a store that cannot be read: nobody."""
    try:
        return CHILD_CAN if opens(acct) and _signed_in() and _active(_read()) else CHILD_NOBODY
    except Exception:                                   # noqa: BLE001 - not known: nothing is promised
        return CHILD_NOBODY


def open_flag(kind: str, ref: str, reason: str, call_id: str) -> Optional[Dict[str, Any]]:
    """THE ASSIST'S ONE DOOR (X11): a case opened by the flag-only assist, given to a named moderator. It hides,
    removes and decides nothing. A child's kind is never flagged (a model never reads a child's words)."""
    if kind not in KINDS or kind == CHILD_KIND or reason not in REASONS:
        return None
    return _case_shown(_change(lambda d: _open_case(d, kind, str(ref)[:REF_CAP], reason, None, None, False,
                                                    flagged={"by": ASSIST, "call": call_id,
                                                             "said": "flagged for a person's decision"})),
                       "moderator")


def open_word_check(kind: str, ref: str, said: str) -> Dict[str, Any]:
    """G150 (FU-2933) - A POST THAT MAY ASK FOR A RULING WAITS FOR A PERSON: a case opened by the board's fixed word
    rule (no model), given to a named moderator like any other. It decides nothing: while it is open the board shows
    the post to its author alone; "no_action" lets it onto the board and "takedown" keeps it off."""
    return _case_shown(_change(lambda d: _open_case(d, kind, str(ref)[:REF_CAP], "other", None, None, False,
                                                    flagged={"by": WORD_CHECK, "call": None, "said": said})),
                       "moderator")


def waits(kind: str, ref: str) -> bool:
    """Whether a thing the word check held still waits for its moderator. A store not read whole, or no decided case,
    waits (the safe side): only a person's decision ends it."""
    try:
        d = _read()
    except Refusal:
        return True
    cs = [c for c in d["cases"] if c.get("kind") == kind and c.get("ref") == str(ref)
          and (c.get("flag") or {}).get("by") == WORD_CHECK]
    return not any(c.get("status") == "decided" for c in cs)


def mine(user: dict) -> Dict[str, Any]:
    """The caller's own reports, each with its decision and appeal (if any); and decisions about them."""
    d = _read()
    uid = str(user.get("user_id"))
    rows = []
    for c in d["cases"]:
        if c.get("reporter_id") != uid and c.get("subject_id") != uid:
            continue
        dec = next((x for x in d["decisions"] if x.get("case") == c["id"]), None)
        ap = next((x for x in d["appeals"] if dec and x.get("decision") == dec["id"]), None)
        rows.append({**_case_shown(c, "reporter"), "as": "reporter" if c.get("reporter_id") == uid else "subject",
                     "decision": {k: dec.get(k) for k in ("id", "outcome", "by", "on")} if dec else None,
                     "appeal": {k: ap.get(k) for k in ("id", "status", "outcome", "decided_by", "decided_on")}
                     if ap else None})
    return {"cases": rows, "basis": SCOPE}


# ── 3. the queue ──────────────────────────────────────────────────────────────────────────────────────────────────
def queue(user: dict) -> Dict[str, Any]:
    m = _a_moderator(user)
    d = _read()
    mid = str(m["account_id"])
    cases = [_case_shown(c, "moderator") for c in d["cases"] if c.get("status") == "open"
             and str(c.get("assigned_to_id")) == mid]
    for c in cases:                     # G150 (FU-2933): a post that waits is read by its moderator, and by nobody else yet
        if (c.get("flag") or {}).get("by") == WORD_CHECK and c["kind"] == "board_post":
            from agentic_core.religious_domain.community import boards as _bo
            c["the_post"] = _bo.waiting_words(c["ref"])
    appeals = []
    for a in d["appeals"]:
        if a.get("status") == "open" and str(a.get("assigned_to_id")) == mid:
            dec = next(x for x in d["decisions"] if x["id"] == a["decision"])
            c = next(x for x in d["cases"] if x["id"] == dec["case"])
            appeals.append({"id": a["id"], "words": a.get("words"), "by": a.get("by"), "on": a.get("on"),
                            "decision": {k: dec.get(k) for k in ("id", "outcome", "words", "by", "on")},
                            "case": _case_shown(c, "moderator")})
    waiting = sum(1 for c in d["cases"] if c.get("status") == "open" and not c.get("assigned_to_id")) + sum(
        1 for a in d["appeals"] if a.get("status") == "waiting")
    return {"moderator": m["account"], "cases": cases, "appeals": appeals, "waiting_unassigned": waiting,
            "outcomes": list(OUTCOMES), "appeal_outcomes": list(APPEAL_OUTCOMES), "basis": SCOPE}


# ── 4. a decision, under the moderator's name ─────────────────────────────────────────────────────────────────────
def decide(user: dict, case_id: str, outcome: str, words: Any) -> Dict[str, Any]:
    m = _a_moderator(user)                          # no rostered moderator's name: refused before anything is read
    if outcome not in OUTCOMES:
        raise Refusal(422, "the outcome is one of: " + ", ".join(OUTCOMES) + "; nothing was changed")
    why = _words(words, WORDS_CAP, "the moderator's reasons", required=True)

    def run(d):
        c = next((c for c in d["cases"] if c.get("id") == str(case_id)), None)
        if c is None or str(c.get("assigned_to_id")) != str(m["account_id"]):
            raise Refusal(404, NOT_YOURS)
        if c.get("status") != "open":
            raise Refusal(409, ALREADY_DECIDED)
        if outcome == "takedown" and not KINDS.get(c["kind"], {}).get("takedown"):
            raise Refusal(409, NO_TAKEDOWN)
        dec = {"id": _new_id("md"), "case": c["id"], "outcome": outcome, "words": why, "by": m["account"],
               "by_id": m["account_id"], "on": _today()}
        d["decisions"].append(dec)
        c["status"] = "decided"
        if outcome == "takedown":
            d["takedowns"].append({"kind": c["kind"], "ref": c["ref"], "case": c["id"], "decision": dec["id"],
                                   "by": m["account"], "by_id": m["account_id"], "on": _today(),
                                   "lifted_on": None, "lifted_by": None, "lifted_by_appeal": None})
        return dec
    dec = _change(run)
    return {"decision": {k: dec[k] for k in ("id", "case", "outcome", "words", "by", "on")},
            "kept": "Nothing was deleted: a takedown marks the thing taken down and keeps it; an appeal can lift it.",
            "basis": SCOPE}


# ── 5. an appeal, to a different person ───────────────────────────────────────────────────────────────────────────
def appeal(user: dict, decision_id: str, words: Any) -> Dict[str, Any]:
    why = _words(words, WORDS_CAP, "your appeal", required=True)
    uid = str(user.get("user_id"))

    def run(d):
        dec = next((x for x in d["decisions"] if x.get("id") == str(decision_id)), None)
        c = next((x for x in d["cases"] if dec and x.get("id") == dec.get("case")), None)
        if dec is None or c is None or uid not in _case_not(c):
            raise Refusal(404, NOT_YOURS)
        if any(a.get("decision") == dec["id"] for a in d["appeals"]):
            raise Refusal(409, ALREADY_APPEALED)
        not_ids = {str(dec["by_id"])} | _case_not(c)
        a = {"id": _new_id("ma"), "decision": dec["id"], "by": user["username"], "by_id": uid, "words": why,
             "on": _today(), "not_id": str(dec["by_id"]), "not_ids": sorted(not_ids), "outcome": None,
             "decided_by": None, "decided_by_id": None, "decided_on": None, "decided_words": None}
        m = _pick(d, not_ids)
        _give(a, m)
        a["status"] = "open" if m else "waiting"
        d["appeals"].append(a)
        return a
    a = _change(run)
    return {"appeal": {k: a[k] for k in ("id", "decision", "status", "assigned_to", "on")},
            "waits": WAITS_SECOND if a["status"] == "waiting" else None,
            "said": "An appeal is heard by a different moderator from the one who decided.", "basis": SCOPE}


def decide_appeal(user: dict, appeal_id: str, outcome: str, words: Any) -> Dict[str, Any]:
    m = _a_moderator(user)
    if outcome not in APPEAL_OUTCOMES:
        raise Refusal(422, "the outcome is one of: " + ", ".join(APPEAL_OUTCOMES) + "; nothing was changed")
    why = _words(words, WORDS_CAP, "the moderator's reasons", required=True)

    def run(d):
        a = next((x for x in d["appeals"] if x.get("id") == str(appeal_id)), None)
        if a is None:
            raise Refusal(404, NOT_YOURS)
        dec = next(x for x in d["decisions"] if x["id"] == a["decision"])
        if str(dec.get("by_id")) == str(m["account_id"]):
            raise Refusal(403, SAME_MODERATOR)
        if a.get("status") != "open" or str(a.get("assigned_to_id")) != str(m["account_id"]):
            raise Refusal(404, NOT_YOURS)
        a.update({"status": "decided", "outcome": outcome, "decided_by": m["account"],
                  "decided_by_id": m["account_id"], "decided_on": _today(), "decided_words": why})
        lifted = 0
        if outcome == "overturned":
            for t in d["takedowns"]:
                if t.get("decision") == dec["id"] and not t.get("lifted_on"):
                    t.update({"lifted_on": _today(), "lifted_by": m["account"], "lifted_by_appeal": a["id"]})
                    lifted += 1
        return a, lifted
    a, lifted = _change(run)
    return {"appeal": {k: a[k] for k in ("id", "decision", "outcome", "decided_by", "decided_on")},
            "takedown_lifted": bool(lifted), "basis": SCOPE}


def admin_summary() -> Dict[str, Any]:
    """For the administrator's console: the roster's names and how many cases and appeals are open (no case's words)."""
    d = _read()
    return {"moderators": [{"account": m["account"], "named_on": m.get("named_on"), "ended_on": m.get("ended_on")}
                           for m in d["moderators"]],
            "open_cases": sum(1 for c in d["cases"] if c.get("status") == "open"),
            "waiting_unassigned": sum(1 for c in d["cases"] if c.get("status") == "open"
                                      and not c.get("assigned_to_id")),
            "open_appeals": sum(1 for a in d["appeals"] if a.get("status") in ("open", "waiting")),
            "takedowns_standing": sum(1 for t in d["takedowns"] if not t.get("lifted_on")),
            "command": COMMAND, "basis": SCOPE}


# ── the erasure (agentic_core/retention.py) ───────────────────────────────────────────────────────────────────────
def erase_hook(name, acct) -> int:
    """The erasure hook table's row (agentic_core/auth/erase_person.py HOOKS): erase_person by the account's name."""
    return erase_person(str(name or ""), (acct or {}).get("user_id") if isinstance(acct, dict) else None)


_ID_KEYS = ("account_id", "reporter_id", "subject_id", "assigned_to_id", "by_id", "decided_by_id", "not_id")


def erase_person(name: str, uid: Optional[str] = None) -> int:
    """The person's name replaced by ERASED wherever it stands (as reporter, subject, moderator or appellant), their
    account id taken out and their own words taken out; every decision and takedown is kept as the act it was. Returns
    records changed."""
    if not name or not _path().exists():
        return 0

    def run(d):
        n = 0
        ids = {str(uid)} if uid else set()
        ids |= {str(m.get("account_id")) for m in d["moderators"] if m.get("account") == name and m.get("account_id")}
        ids |= {str(c.get("reporter_id")) for c in d["cases"] if c.get("reporter") == name and c.get("reporter_id")}
        ids |= {str(c.get("subject_id")) for c in d["cases"] if c.get("kind") == "account" and c.get("ref") == name
                and c.get("subject_id")}
        ids |= {str(x.get("by_id")) for part in ("decisions", "appeals", "takedowns") for x in d[part]
                if x.get("by") == name and x.get("by_id")}
        for part in PARTS:
            for x in d[part]:
                for k in _ID_KEYS:
                    if x.get(k) is not None and str(x.get(k)) in ids:
                        x[k] = None
                if isinstance(x.get("not_ids"), list):
                    x["not_ids"] = [i for i in x["not_ids"] if i not in ids]
        for m in d["moderators"]:
            if m.get("account") == name:
                m.update({"account": ERASED, "account_id": None, "ended_on": m.get("ended_on") or _today()})
                n += 1
        for c in d["cases"]:
            hit = False
            if c.get("reporter") == name:
                if c.get("kind") == "account" and not c.get("subject_id") and c.get("ref") != ERASED:
                    c["ref"] = "[erased]"               # FU-9911 - it named no account: words the reporter typed
                c.update({"reporter": ERASED, "reporter_id": None, "words": None})
                hit = True
            if c.get("kind") == "account" and c.get("ref") == name:
                c.update({"ref": ERASED, "subject_id": None})
                hit = True
            if c.get("assigned_to") == name:
                c["assigned_to"] = ERASED
                hit = True
            n += hit
        for x in d["decisions"]:
            if x.get("by") == name:
                x["by"] = ERASED
                n += 1
        for a in d["appeals"]:
            hit = False
            if a.get("by") == name:
                a.update({"by": ERASED, "by_id": None, "words": None})
                hit = True
            for k in ("assigned_to", "decided_by"):
                if a.get(k) == name:
                    a[k] = ERASED
                    hit = True
            n += hit
        for t in d["takedowns"]:
            for k in ("by", "lifted_by"):
                if t.get(k) == name:
                    t[k] = ERASED
                    n += 1
        _regive(d)                              # an erased moderator's open cases and appeals go to another, or wait
        return n
    return _change(run)


if __name__ == "__main__":
    raise SystemExit(main())
