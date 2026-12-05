"""The support ticket store: answered and resolved are different states, and a rate nothing can fake.

THE ANTI-PATTERN THIS IS BUILT AGAINST is named in the package docstring and is worth restating where the
arithmetic lives: the archived `sla_monitor.py` computed `sum(1 for r in resolutions if r.success) / len(...)`
over tickets it had invented, against a `success` field that was an unconditional literal. Every step of that
division is real. The inputs are not. So the rule here is that the DENOMINATOR is the set of records somebody
actually confirmed, and a record nobody has confirmed is excluded from both sides rather than counted as a win.

W2100 (P8.1) - A TICKET HAS STATED STATES AND A WAY BACK. `state` is one of STATES and every move after the ticket is
opened is kept in `history` as {state, at, by}. Every move goes through transition(), under the store's lock, compare-
and-set on the state the caller read (a stale caller is refused with the state as it is). `confirmed` stays three-state
and confirm() stays its only writer of a verdict: transition() refuses a confirmation state unless confirm()'s own writer
is handed to it. closed_unconfirmed is never written by a timer: the read path (state_of) reads a ticket answered and left
unconfirmed for the server's stated period (close_days) as closed_unconfirmed, and it is on neither side of the rate. A
row written before W2100 carries no state: it is read as derived from its answer and its confirmation, and written with a
state (and its derived history) on its next move; no old row is rewritten.
"""
from __future__ import annotations

import functools
import time
import uuid
from typing import Any, Callable, Dict, List, Optional

from agentic_core.config import atomic_write_json, data_path, read_json_strict, store_lock

#  Resolution is THREE-STATE. The archive had one boolean for "answered" and "resolved" together, which is
#  what let an answer count as a resolution.
CONFIRMED_RESOLVED = True
CONFIRMED_UNRESOLVED = False
UNCONFIRMED = None


#  W2100 (P8.1) - the states a ticket is in, in order of a ticket's life, and the words a page says for each
OPEN, ANSWERED, AWAITING_CONFIRMATION = "open", "answered", "awaiting_confirmation"
CONFIRMED_RESOLVED_STATE, CONFIRMED_UNRESOLVED_STATE = "confirmed_resolved", "confirmed_unresolved"
REOPENED, ESCALATED, CLOSED_UNCONFIRMED = "reopened", "escalated", "closed_unconfirmed"
STATES = (OPEN, ANSWERED, AWAITING_CONFIRMATION, CONFIRMED_RESOLVED_STATE, CONFIRMED_UNRESOLVED_STATE, REOPENED,
          ESCALATED, CLOSED_UNCONFIRMED)
STATE_WORDS = {
    OPEN: "open: asked, not answered yet",
    ANSWERED: "answered: waiting on your confirmation",
    AWAITING_CONFIRMATION: "waiting on your confirmation",
    CONFIRMED_RESOLVED_STATE: "you said this resolved it",
    CONFIRMED_UNRESOLVED_STATE: "you said this did not resolve it",
    REOPENED: "reopened with your words",
    ESCALATED: "escalated: the platform did not answer",
    CLOSED_UNCONFIRMED: "closed without a confirmation: not resolved",
}
#  a ticket in one of these waits on its asker's confirmation (agentic_core/api/waiting.py reads it), and is the only
#  kind the read path closes as closed_unconfirmed once the stated period has passed
WAITING_ON_ASKER = (ANSWERED, AWAITING_CONFIRMATION)
#  the state a confirmation moves a ticket to, by its verdict: entered by confirm() only
CONFIRMATION_STATE = {CONFIRMED_RESOLVED: CONFIRMED_RESOLVED_STATE, CONFIRMED_UNRESOLVED: CONFIRMED_UNRESOLVED_STATE}
_EVERY_BUT_OPEN = frozenset(STATES) - {OPEN}
#  where each state may be entered from. A confirmation is admitted from any state, as before W2100 (a person's verdict
#  is admissible whenever they give it); closed_unconfirmed is entered by the read path only, never here
_FROM = {
    ANSWERED: frozenset({OPEN}),
    ESCALATED: frozenset({OPEN}),
    AWAITING_CONFIRMATION: frozenset({ANSWERED}),
    REOPENED: _EVERY_BUT_OPEN,
    CONFIRMED_RESOLVED_STATE: frozenset(STATES),
    CONFIRMED_UNRESOLVED_STATE: frozenset(STATES),
}
CLOSE_DAYS_DEFAULT = 30
DAY_SECONDS = 86400
PLATFORM = "the platform"
ANY = object()          # transition()'s expect when the caller states no state it read


class StaleTransition(ValueError):
    """The ticket is not in the state the caller read: nothing was written. `current` is the state it is in."""

    def __init__(self, ticket_id: str, expected: str, current: str):
        self.current = current
        super().__init__(f"ticket {ticket_id} is {current}, not {expected}: nothing was changed")


class RefusedTransition(ValueError):
    """A move this store does not make (from this state, or by this door): nothing was written."""


def _now() -> float:
    """The one clock the read path closes by (a test sets it)."""
    return time.time()


def close_days() -> int:
    """W2100 - the period after which an answered ticket nobody confirmed reads as closed_unconfirmed: the server's
    setting (SUPPORT_UNCONFIRMED_CLOSE_DAYS, read by agentic_core.config.settings), 30 days unless the Owner sets it."""
    from agentic_core.config import settings
    v = getattr(settings, "support_unconfirmed_close_days", CLOSE_DAYS_DEFAULT)
    return v if isinstance(v, int) and not isinstance(v, bool) and v > 0 else CLOSE_DAYS_DEFAULT


def _at(v) -> Optional[float]:
    """A stored time as seconds, or None when it is none this store can read (never guessed)."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    if isinstance(v, str) and v:
        import datetime as _dt
        try:
            d = _dt.datetime.fromisoformat(v.replace("Z", "+00:00"))
        except ValueError:
            return None
        return (d if d.tzinfo else d.replace(tzinfo=_dt.timezone.utc)).timestamp()
    return None


def _answer_failed(r: Dict[str, Any]) -> bool:
    a = r.get("answer")
    return isinstance(a, dict) and bool(a.get("failed"))


def stored_state(r: Dict[str, Any]) -> str:
    """The state the record holds; for a row written before W2100 (no state), the one its fields say."""
    s = r.get("state")
    if s in STATES:
        return s
    if r.get("confirmed") is True:
        return CONFIRMED_RESOLVED_STATE
    if r.get("confirmed") is False:
        return CONFIRMED_UNRESOLVED_STATE
    if r.get("answer") in (None, ""):
        return OPEN
    return ESCALATED if _answer_failed(r) else ANSWERED


def _waiting_since(r: Dict[str, Any]) -> Optional[float]:
    hist = r.get("history") if isinstance(r.get("history"), list) else []
    last = _at(hist[-1].get("at")) if hist and isinstance(hist[-1], dict) else None
    return last if last is not None else _at(r.get("answered_at"))


def state_of(r: Dict[str, Any], now: Optional[float] = None) -> str:
    """THE STATE A TICKET IS IN, read: the stored (or derived) state, except that one waiting on its asker for longer
    than close_days() reads closed_unconfirmed. Nothing is written by this read; the next move records the close."""
    s = stored_state(r)
    if s in WAITING_ON_ASKER:
        since = _waiting_since(r)
        if since is not None and (now if now is not None else _now()) >= since + close_days() * DAY_SECONDS:
            return CLOSED_UNCONFIRMED
    return s


def _derived_history(r: Dict[str, Any]) -> List[Dict[str, Any]]:
    """For a row written before W2100: the moves its fields record, each marked derived."""
    out = []
    if r.get("answer") not in (None, ""):
        out.append({"state": ESCALATED if _answer_failed(r) else ANSWERED, "at": r.get("answered_at"),
                    "by": PLATFORM, "derived": True})
    if r.get("confirmed") in (True, False):
        out.append({"state": CONFIRMATION_STATE[r["confirmed"]], "at": r.get("confirmed_at"),
                    "by": r.get("confirmed_by"), "derived": True})
    return out


def history_of(r: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The moves a ticket has made since it was opened: stored, or derived for a row written before W2100."""
    if r.get("state") in STATES and isinstance(r.get("history"), list):
        return list(r["history"])
    return _derived_history(r)


def owner_of(r: Dict[str, Any]) -> Optional[str]:
    """Whose ticket it is: owner_id (W2100), or user_id on a row written before it (the same value)."""
    o = r.get("owner_id")
    return o if isinstance(o, str) and o else r.get("user_id")


def _store():
    return data_path("support_tickets.json")


def _read() -> List[Dict[str, Any]]:
    """STRICT read: a store that cannot be read is an error, not an empty list.

    A tolerant read here would answer [] for a truncated store, and every figure computed from it — the
    resolution rate above all — would then describe a store nobody could read while looking like a measurement
    of a quiet week.
    """
    return read_json_strict(_store(), missing=[], expect=list)


def create_ticket(user_id: str, query: str, tier: str = "standard", vsb_id: Optional[str] = None) -> Dict[str, Any]:
    """Open a ticket. It is NOT answered and NOT resolved, and both of those are recorded as such.

    W2100 - in state open, with no history yet (history keeps the moves after opening); owner_id is the asker (user_id
    kept beside it, the key the eraser and the readers before W2100 use); vsb_id only when the route has found it is the
    asker's own entity (agentic_core/api/support.py checks it before calling this)."""
    t = {
        "id": f"tkt-{uuid.uuid4().hex[:12]}",
        "user_id": user_id,
        "owner_id": user_id,
        "vsb_id": vsb_id or None,
        "tier": tier,
        "query": query,
        "created_at": time.time(),
        "state": OPEN,
        "history": [],
        "messages": [],
        "answer": None,
        "answered_at": None,
        # three-state from birth: nobody has confirmed anything about a ticket that was just opened
        "confirmed": UNCONFIRMED,
        "confirmed_at": None,
        "confirmed_by": None,
        "next_step": None,
    }
    with store_lock(_store()):
        rows = _read()
        rows.append(t)
        atomic_write_json(_store(), rows)
    return t


def record_answer(ticket_id: str, text: str, served_by: Optional[str], is_external: bool,
                  failed: bool, latency_ms: float, next_step: str) -> Dict[str, Any]:
    """Attach an answer with ITS PROVENANCE. Answering does not resolve anything.

    `failed` is carried rather than inferred from an empty string: a call that failed and a call that returned
    nothing are different facts, and a failed call must never read as an answer. `latency_ms` is the MEASURED
    duration of that call — nothing in this package sleeps to imitate work, which is precisely what the
    archived agent did to make its tiers look different.
    """
    def _write_answer(r: Dict[str, Any], now: float) -> None:
        r["answer"] = {
            "text": text,
            "served_by": served_by,
            "is_external": bool(is_external),
            "failed": bool(failed),
            "latency_ms": round(float(latency_ms), 1),
            "provenance_basis": (
                f"served by {served_by or 'NOT RECORDED'}"
                + (" (EXTERNAL)" if is_external else " (in-house)")
                + ("; THE CALL FAILED, so this is not an answer" if failed else "")
                + f"; {round(float(latency_ms), 1)}ms measured, not simulated"),
        }
        r["answered_at"] = now
        #  An unresolved ticket carries its next step, so "not resolved" is never the end of the record.
        r["next_step"] = next_step
    #  W2100 - answered, or escalated when the call failed: a move from open, through the one door
    return transition(ticket_id, ESCALATED if failed else ANSWERED, PLATFORM, OPEN, _write=_write_answer)


def confirm(ticket_id: str, resolved: bool, by: str, expect: Any = ANY) -> Dict[str, Any]:
    """Record a CONFIRMATION — the only way `resolved` is ever written.

    `by` is kept because a confirmation's source is part of the fact: a user saying their problem is fixed and
    a measured outcome saying so are both admissible, and a reader needs to know which one it was. Nothing in
    this package confirms itself.
    """
    if not isinstance(resolved, bool):
        raise TypeError("a confirmation is True or False; absence of a confirmation is simply not recording one")
    #  W2100 - the verdict is written by this function's own writer, handed to transition(), which enters the
    #  confirmation state only with it; `expect`, when given, is the state the confirming person read
    return transition(ticket_id, CONFIRMATION_STATE[resolved], by, expect,
                      _write=functools.partial(_write_confirmation, resolved=resolved, by=by))


def _write_confirmation(r: Dict[str, Any], now: float, *, resolved: bool, by: str) -> None:
    """confirm()'s writer of the verdict: the only code that sets `confirmed` to True or False."""
    r["confirmed"] = resolved
    r["confirmed_at"] = now
    r["confirmed_by"] = by


def reopen(ticket_id: str, words: str, by: str, expect: Any = ANY) -> Dict[str, Any]:
    """W2100 - a person reopens their ticket with their words: kept as a new message, state reopened, and the verdict
    back to UNCONFIRMED; an earlier confirmation stays in the history (its own move, and named on this one)."""
    return transition(ticket_id, REOPENED, by, expect, words=words)


def transition(ticket_id: str, to: str, by: str, expect: Any = ANY, *, words: Optional[str] = None,
               _write: Optional[Callable[[Dict[str, Any], float], None]] = None) -> Dict[str, Any]:
    """W2100 (P8.1) - THE ONE DOOR A TICKET'S STATE MOVES THROUGH, under the store's lock, compare-and-set.

    `expect` is the state the caller read (ANY when it read none): a ticket in another state is refused with
    StaleTransition naming the state it is in, and nothing is written. A move the state does not admit (_FROM) is
    refused with RefusedTransition. closed_unconfirmed is never entered here (the read path reads it); a confirmation
    state is entered only with confirm()'s own writer of the verdict, so nothing reaches confirmed_resolved without a
    confirmation (P3.18). A row written before W2100 is given its derived history first, and a ticket the read path
    reads as closed_unconfirmed has that close recorded before the move, so the history says what happened."""
    if to not in STATES:
        raise RefusedTransition(f"{to!r} is not a ticket state")
    if to == CLOSED_UNCONFIRMED:
        raise RefusedTransition("closed_unconfirmed is read from the stated period, never written by a caller")
    if to in CONFIRMATION_STATE.values() and not (isinstance(_write, functools.partial)
                                                   and _write.func is _write_confirmation
                                                   and CONFIRMATION_STATE.get(_write.keywords.get("resolved")) == to):
        raise RefusedTransition(f"{to} is entered by a confirmation only (confirm()): resolved is never written "
                                f"without one")
    if to == REOPENED and not str(words or "").strip():
        raise RefusedTransition("a ticket is reopened with the person's words")
    with store_lock(_store()):
        rows = _read()
        for r in rows:
            if not isinstance(r, dict) or r.get("id") != ticket_id:
                continue
            now = _now()
            current = state_of(r, now)
            if expect is not ANY and expect != current:
                raise StaleTransition(ticket_id, str(expect), current)
            if current not in _FROM[to]:
                raise RefusedTransition(f"ticket {ticket_id} is {current}; it does not move to {to}")
            history = history_of(r)
            if current == CLOSED_UNCONFIRMED and stored_state(r) != CLOSED_UNCONFIRMED:
                since = _waiting_since(r)
                history.append({"state": CLOSED_UNCONFIRMED, "at": since + close_days() * DAY_SECONDS,
                                "by": f"the read path: {close_days()} days with no confirmation", "derived": True})
            entry = {"state": to, "at": now, "by": by}
            if to == REOPENED:
                r["messages"] = (r.get("messages") if isinstance(r.get("messages"), list) else []) + [
                    {"words": str(words), "at": now, "by": by}]
                if r.get("confirmed") is not UNCONFIRMED:
                    entry["earlier_confirmation"] = {"confirmed": r.get("confirmed"),
                                                     "confirmed_at": r.get("confirmed_at"),
                                                     "confirmed_by": r.get("confirmed_by")}
                r["confirmed"], r["confirmed_at"], r["confirmed_by"] = UNCONFIRMED, None, None
            if _write is not None:
                _write(r, now)
            r["state"] = to
            r["history"] = history + [entry]
            atomic_write_json(_store(), rows)
            return r
    raise KeyError(f"no ticket {ticket_id}")


def rate() -> Dict[str, Any]:
    """The resolution rate, computed from confirmations only, and three-state when there are none.

    THE DENOMINATOR IS THE POINT. Only records whose `confirmed` is not None enter it. An answered but
    unconfirmed ticket is excluded from BOTH sides — it is not a success and not a failure, and counting it
    either way would be inventing the user's verdict. With no confirmations the rate is None with a basis,
    because 0.0 would read as "we resolve nothing" and 1.0 as the archived simulation's 100%.
    """
    try:
        rows = _read()
        unreadable = None
    except Exception as e:                       # noqa: BLE001 — the store's state is part of the answer
        return {"rate": None, "confirmed_resolved": None, "confirmed_unresolved": None,
                "unconfirmed": None, "answered": None, "tickets": None, "by_state": None,
                "unreadable": f"{e.__class__.__name__}: {e}",
                "basis": ("NOT COMPUTED: the ticket store could not be read, so no rate is reported. An "
                          "unreadable store is not a quiet week")}
    resolved = sum(1 for r in rows if r.get("confirmed") is True)
    unresolved = sum(1 for r in rows if r.get("confirmed") is False)
    unconfirmed = sum(1 for r in rows if r.get("confirmed") is None)
    answered = sum(1 for r in rows if (r.get("answer") or {}).get("text") is not None
                   and not (r.get("answer") or {}).get("failed"))
    denom = resolved + unresolved
    #  W2100 - counts by state, read (closed_unconfirmed included): beside the rate, never in it. The rate's two sides
    #  are the confirmations above, so a ticket closed with no confirmation is on neither side
    now = _now()
    by_state = {k: 0 for k in STATES}
    for r in rows:
        if isinstance(r, dict):
            by_state[state_of(r, now)] += 1
    return {
        "rate": (round(resolved / denom, 4) if denom else None),
        "confirmed_resolved": resolved,
        "confirmed_unresolved": unresolved,
        "unconfirmed": unconfirmed,
        "answered": answered,
        "tickets": len(rows),
        "by_state": by_state,
        "by_state_basis": (f"each ticket counted once by the state it is in; closed_unconfirmed is a ticket answered "
                           f"and left with no confirmation for {close_days()} days (the server's setting), and it is "
                           f"on neither side of the rate"),
        "unreadable": unreadable,
        "basis": (
            (f"{resolved} of {denom} CONFIRMED ticket(s) were confirmed resolved. {unconfirmed} ticket(s) "
             f"carry no confirmation and are excluded from both sides of this rate: an answered ticket is "
             f"not a resolved one, and counting an unconfirmed ticket either way would invent the user's "
             f"verdict")
            if denom else
            (f"NOT COMPUTED: none of {len(rows)} ticket(s) carries a confirmation, so there is no "
             f"denominator. This is not 0.0 and it is certainly not 1.0 — {answered} ticket(s) have an "
             f"answer, which is a different thing from a resolution")),
    }


def get(ticket_id: str) -> Optional[Dict[str, Any]]:
    return next((r for r in _read() if r.get("id") == ticket_id), None)


def listing(user_id: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
    rows = _read()
    if user_id is not None:
        rows = [r for r in rows if isinstance(r, dict) and owner_of(r) == user_id]
    return rows[-limit:][::-1]


def owned(user_id: Optional[str]) -> List[Dict[str, Any]]:
    """W2100 - every ticket of one owner (all of them when None: sign-in off, one person), newest first."""
    rows = [r for r in _read() if isinstance(r, dict) and (user_id is None or owner_of(r) == user_id)]
    return rows[::-1]
