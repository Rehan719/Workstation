"""merged round G186 (FU-3517, P4.2) - WHOSE WORDS A MODEL CALL CARRIES, READ ONCE WHERE THE GATEWAY LOGS THEM.

Each of some 90 composers called the gateway without saying whose words its prompt held, so the interaction log kept a
signed-in person's words with nobody's name on them: their erasure could not reach the row and their bundle could not
give it. No caller is asked any more. of() is read at the gateway's one keeping point and answers, in this order:

  1. PLATFORM WORK (platform_work below: the heartbeat, a queued job, a loop that outlives its request). It says whose
     work it is, and it is never given to the person whose request happened to start it. Where the work is on a
     person's own business it names that business's owner, whose words the prompt then holds.
  2. THE SIGNED-IN PERSON of the request that began the work: what the HTTP layer read from the bearer token (app_mvp's
     middleware), carried by the request's own context into its streams, background tasks, tasks and worker threads. It
     is the person whatever name the caller passed. An account that is a machine's (a loop principal, a service
     identity) is no person: its work says so. An account ended or removed since the request began keeps nothing more.
  3. The owner the caller named, where there is no request (a command, a worker thread with no context of its own).
  4. Nobody. With sign-in on the words are then NOT KEPT (keep False): nothing a person types is stored without an
     owner. With sign-in off there is one person, and the row is kept with no owner as it always was.

The basis is one of the fixed strings below, kept beside the row; it names no person."""
from __future__ import annotations

import contextlib
import contextvars
import functools
from typing import Any, Iterator, NamedTuple, Optional

SIGN_IN_OFF = "sign-in off: one person's install"
BY_REQUEST = "the signed-in person whose request began it"
BY_CALLER = "named by the caller, outside a request"
ENDED = "the account that asked has ended, so its words are not kept"
NOBODY = "nobody signed in owns it, so its words are not kept"
WORK = "the platform's own work: "
MACHINE = WORK + "a machine's account"
BUSINESS = ", on this person's own business"

_WORK: "contextvars.ContextVar[Optional[tuple]]" = contextvars.ContextVar("g186_platform_work", default=None)


class Owner(NamedTuple):
    owner_id: Optional[str]
    basis: str
    keep: bool
    from_request: bool = False      # read from the request, not named by the caller: kept for no recall (memory.py)


def _signed_in() -> bool:
    from agentic_core.auth.core import auth_enabled
    return auth_enabled()


def _account(name: str, account_id: str) -> Any:
    """The live account of this name (and, where the request noted it, of this id); None once it is ended or gone."""
    from agentic_core.auth import core
    acct = core._get_user(name)
    if not isinstance(acct, dict) or core.access_revoked(acct):
        return None
    if account_id and acct.get("user_id") != account_id:
        return None                                       # the name is another account's now
    return acct


@contextlib.contextmanager
def platform_work(who: str, owner: Optional[str] = None) -> Iterator[None]:
    """Everything run inside (and every task it starts) is the platform's own work, said as `who`: the request it was
    started from is forgotten here, for every reader of the request's person. `owner`: the person whose own business
    the work is on, when it is on one."""
    from agentic_core.api import _ai_provenance as _ap
    tok, was = _WORK.set((str(who)[:120], owner or None)), (_ap.request_user(), _ap.request_account_id())
    _ap.set_request_user("")
    try:
        yield
    finally:
        _WORK.reset(tok)
        _ap.set_request_user(was[0])
        _ap.set_request_account(was[1])


def as_platform_work(who: str):
    """The same, for a coroutine function whose every run is the platform's own (the heartbeat's beat)."""
    def deco(fn):
        @functools.wraps(fn)
        async def run(*a, **k):
            with platform_work(who):
                return await fn(*a, **k)
        return run
    return deco


def business_owner(entity: Any) -> Optional[str]:
    """The live account whose business this record is, by the account id it is bound to; None with sign-in off, for a
    record bound to none, and while the stores cannot be read whole."""
    if not _signed_in():
        return None
    from agentic_core.auth import owner_ids
    try:
        acct = owner_ids.account_by_id(owner_ids.bound(entity))
    except Exception:                                     # noqa: BLE001 - not read whole: no one's
        return None
    return acct.get("username") if isinstance(acct, dict) else None


def work() -> Optional[str]:
    """The platform work this runs in, or None."""
    w = _WORK.get()
    return w[0] if w else None


def of(named: Optional[str] = None) -> Owner:
    """Whose words the call being logged carries. `named` is the owner the caller passed, if any."""
    if not _signed_in():
        return Owner(named or None, SIGN_IN_OFF, True)
    w = _WORK.get()
    if w:
        owner = w[1] or named or None
        return Owner(owner, WORK + w[0] + (BUSINESS if owner else ""), True, bool(w[1]))
    from agentic_core.api._ai_provenance import request_account_id, request_user
    name = request_user()
    if name:
        from agentic_core.auth import entity_service
        try:
            acct = _account(name, request_account_id())
        except Exception:                                 # noqa: BLE001 - the users store cannot be read: nothing kept
            acct = None
        if acct is None:
            return Owner(None, ENDED, False)
        if not entity_service.is_person(acct):
            return Owner(None, MACHINE, True)
        return Owner(name, BY_REQUEST, True, not named)
    if named:
        return Owner(named, BY_CALLER, True)
    return Owner(None, NOBODY, False)
