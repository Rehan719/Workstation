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
UNREAD = "the users store could not be read, so whose words these are is not known and they are not kept"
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
    """The live account of this name (and, where the request noted it, of this id); None once it is ended or gone. The
    store is read whole or this raises (review 2): one that cannot be read is not an account that has ended."""
    from agentic_core.auth import core
    acct = core._get_user_strict(name)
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
    m = _MATERIAL.get()                                   # said at a door of the asker's: this work is not the asker's
    mat = _MATERIAL.set(None if m and m[2] else m)
    try:
        yield
    finally:
        _MATERIAL.reset(mat)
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


#  (what the log keeps in place of the prompt, the words of the record it was composed from, whether said at a door)
_MATERIAL: "contextvars.ContextVar[Optional[tuple]]" = contextvars.ContextVar("g186_material", default=None)


@contextlib.contextmanager
def others_material(kept_as: str) -> Iterator[None]:
    """A call made inside carries material other people wrote, which the asker may read now and may not read later (a
    member who leaves, a record withdrawn, its writer erased). The interaction log keeps `kept_as` in place of the
    prompt, a sentence in place of the answer, and what the asker typed; the recall store keeps nothing. The material
    stays only in its own store, behind that store's own readers' rule."""
    tok = _MATERIAL.set((str(kept_as)[:2000], (), False))
    try:
        yield
    finally:
        _MATERIAL.reset(tok)


def material() -> Optional[str]:
    """What the log keeps in place of a prompt that carries other people's material, or None."""
    m = _MATERIAL.get()
    return m[0] if m else None


def typed(said: Any) -> Optional[str]:
    """`said` as what the asker typed: without the words of another person's record the call was made about (some composers
    hand the gateway a record's own title and description as the words typed); None when nothing else is there. A short
    title is taken out only as a line of its own: it may be a common word."""
    said, m = str(said or ""), _MATERIAL.get()
    for w in sorted(m[1], key=len, reverse=True) if m else ():
        if len(w) >= 24:
            said = said.replace(w, "")
            if w[:24] in said:                            # cut short by the composer: where it ends is not known
                return None
        else:
            said = "\n".join(ln for ln in said.split("\n") if ln.strip() != w)
    return said if said.strip() else None


ANOTHERS = "[NOT KEPT HERE: composed from another's record ({what}); its words stay in that record's own store]"


def reads_anothers(user: Any, mine: Any, what: str, *words: Any) -> None:
    """Said at the door that admits a signed-in person to a record that is not theirs (an administrator to a business, a
    change or a project; the owner of a business to a change another person asked for): what the rest of this request
    composes is made with that record's words, so the asker's log and recall keep none of it, as others_material says. Its
    owner's erasure then reaches every copy, and no one's file holds another's words. `mine`: () -> whether it is theirs,
    asked only of a signed-in person's own request; `words`: the record's own, never kept as what the asker typed.
    `what` is an id or a kind, never a name or a title."""
    if not isinstance(user, dict) or not _signed_in() or _WORK.get():
        return
    from agentic_core.api._ai_provenance import request_account_id, request_user
    from agentic_core.auth.owner_ids import account_id_of
    if not request_user():
        return                                            # in code, outside a person's request
    ids = request_account_id() or account_id_of({"username": request_user()}), account_id_of(user)
    if all(ids) and ids[0] != ids[1]:                     # another account's than the request's (one not known: as theirs)
        return
    try:
        if mine():
            return
    except Exception:                                     # noqa: BLE001 - not known to be theirs: not kept as theirs
        pass
    had = _MATERIAL.get()
    said = tuple(str(w).strip() for w in words if len(str(w or "").strip()) >= 3)
    _MATERIAL.set((had[0] if had else ANOTHERS.format(what=str(what)[:120]), (had[1] if had else ()) + said,
                   had[2] if had else True))


def asker(user: Any = None) -> Optional[dict]:
    """The signed-in person whose words and rights a prompt is composed for: the caller's `user`, else the person of the
    request (an in-code call that passed none). None with sign-in off and for the platform's own work."""
    if not _signed_in() or _WORK.get():
        return None
    if isinstance(user, dict):
        return user
    from agentic_core.api._ai_provenance import request_account_id, request_user
    name = request_user()
    if not name:
        return None
    try:
        return _account(name, request_account_id()) or {"username": name, "role": "ended"}
    except Exception:                                     # noqa: BLE001 - not read: a person with no right
        return {"username": name, "role": "unread"}


def as_prompted(text: str) -> str:
    """A kept directive's words as a prompt holds them: without the engine's own banner and role line. It asks no model."""
    from agentic_core.ai.native.engine import _strip_carried
    return _strip_carried(text).strip() or text


def platform_records_open(user: Any = None) -> bool:
    """WHO READS THE PLATFORM'S OWN BOARD AND PLAN INTO A PROMPT. The existing rules, by name: the Board's router is an
    administrator's (app_mvp: require_admin; W505, P2.6) and the platform's plan is reached by an administrator only
    (business_plan.caller_may_reach; owner_ids.admin_reach). With sign-in off, and for the platform's own work, as
    before. A signed-in person who is no administrator composes nothing from either, and neither does a call that nobody
    is known to have made."""
    who = asker(user)
    if who is None:                                       # review 1: nobody known, and no work of the platform's: closed
        return not _signed_in() or bool(_WORK.get())
    from agentic_core.api.business_plan import caller_may_reach
    return caller_may_reach(who, "workstation")           # the role is read there, in admin_reach (W3104)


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
            return Owner(None, UNREAD, False)
        if acct is None:
            return Owner(None, ENDED, False)
        if not entity_service.is_person(acct):
            return Owner(None, MACHINE, True)
        return Owner(name, BY_REQUEST, True, not named)
    if named:
        return Owner(named, BY_CALLER, True)
    return Owner(None, NOBODY, False)
