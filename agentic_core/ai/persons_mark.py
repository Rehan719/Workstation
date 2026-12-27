"""G181 (FU-3771) - THE PERSON'S OWN MARK ON ONE REQUEST. Words a person typed go to an outside model only when the very
request that carries them carries the person's own tick, given for it.

THE OWNER'S RULING OF 27 DECEMBER 2026. Asked "Should text that people type go to an outside AI only when they tick that
request as OK to send?", the Owner said: "Yes, tick each request". It changes that part of the ruling of 22 November 2026
(W1242: a declared call was sent whether or not anybody asked); all else of that ruling stands.
The coordinator's decision of the same day, on that ruling and not in the Owner's words: a prompt nobody typed anything in
(the platform's own readings) needs the tick too, and with no person behind it (a job, a schedule) it stays inside.

  * WHERE IT HOLDS: in data_class.preflight, which both places that build a provider's client ask first
    (ai/gateway.py, ai/native/orchestrator.py). No page and no route decides it. The mark is read LAST there: the switch,
    the kept classes, the screens and the whole-prompt reading refuse as they did, and the money limit and the hourly cap
    are asked after it. A mark is never enough.
  * WHAT GIVES IT: one header on the request, HEADER, whose value names this request alone. Nothing else can: no body
    field, no saved profile, no setting, no administrator. With sign-in on it counts only from a grown-up signed in at
    their own session (owner_ids.person_refusal): not an issued key, a loop principal, a service or a child's account.
  * HOW LONG IT LASTS: until the last byte of that request's answer is sent, or, for an answer being streamed, until the
    person's connection closes. Work the request left running, a job, a schedule and a start-up carry none. The same mark sent a second time (a retry, a
    replay) counts for nothing.
  * WHAT IT DOES NOT COVER: another account's record read while answering, by the request or by a tool it called
    (others_words), a tool a model chose to call (not_carried), what earlier requests said and what the platform kept of
    somebody else's (leave_off: recall, an earlier conversation, earlier directives and an earlier run's notes are taken
    out of what an outside model is sent), and a door this platform offers no tick at (outside_doors.json).

With no mark nothing fails: the platform answers from inside, and says so (data_class.provenance; the ANSWER header)."""
from __future__ import annotations

import asyncio
import collections
import contextlib
import contextvars
import functools
import hashlib
import json
import pathlib
import re
import threading
from typing import Any, Dict, Iterator, List, Optional

RULED = "the Owner's ruling of 27 December 2026"
HEADER = "X-Workstation-Send-Outside"
ANSWER = "X-Workstation-Outside"
#  "this-request" and an id made for this one press: 32 to 64 hexadecimal characters
_VALUE = re.compile(r"this-request ([0-9a-f]{32,64})")

NO_TICK = "a request goes outside only when the person making it ticks it, and this one does not carry their own tick"
NO_REQUEST = ("a request goes outside only when the person making it ticks it, and no request of theirs is being answered "
              "(a schedule, a job or work left running)")
ENDED = "the tick was for one request, and that request has been answered"
USED = "that tick was used by an earlier request, and a tick is good for one"
NOT_READ = "the tick was not written as this platform writes one, so it counts for nothing"
NOT_A_PERSON = "the tick did not come from a grown-up signed in at their own session"
NO_TICK_HERE = "this part of the platform offers no tick, so it answers from inside"
OTHERS = "it may carry words of somebody else, and a tick covers only the words of the person who gave it"
A_TOOL = "a tool a model chose to call carries no tick"

DOORS_FILE = pathlib.Path(__file__).with_name("outside_doors.json")


@functools.lru_cache(maxsize=1)
def doors() -> Dict[str, Dict[str, Any]]:
    """Every door of the platform that can reach a model, "METHOD /path/{template}" -> {"tick": [pages]} or
    {"stays": why}. scripts/outside_doors.py finds them from the code; a door not in it takes no tick."""
    return json.loads(DOORS_FILE.read_text(encoding="utf-8"))["doors"]


def tick_doors() -> List[str]:
    return sorted(d for d, r in doors().items() if "tick" in r)


class Asked:
    """One request being answered: its door, whether it carries a mark that counts, and what became of it."""
    __slots__ = ("scope", "mark", "why", "over", "to", "stayed", "off", "whose", "outer")

    def __init__(self, scope: Any = None, mark: Optional[str] = None, why: str = NO_TICK, whose: Any = None) -> None:
        self.scope, self.mark, self.why, self.whose = scope, mark, why, whose
        self.over = False
        self.outer: Optional["Asked"] = None    # the request this one is made inside (not_carried)
        self.to: List[str] = []                 # each outside provider something was sent to
        self.stayed: Optional[str] = None       # why the latest call that asked for one was not sent
        self.off: List[str] = []                # what earlier requests said, taken out of what leaves

    def refuse(self, why: str) -> None:
        self.mark, self.why = None, why

    def close(self) -> None:
        """The request has been answered. What is kept of it for the person who gave the tick holds no word of theirs, no
        header and no sign-in: only that it was given, where it went and why it stayed."""
        self.over, self.scope, self.off = True, None, []
        if self.mark is not None:
            self.mark = "given"

    def door(self) -> Optional[str]:
        """"METHOD /path/{template}" of the route that is answering, or None when none is known."""
        s = self.scope if isinstance(self.scope, dict) else {}
        path = getattr(s.get("route"), "path", None)
        return f"{str(s.get('method') or '').upper()} {path}" if path else None


_ASKED: contextvars.ContextVar[Optional[Asked]] = contextvars.ContextVar("g181_asked", default=None)
#  each mark this process has read, by its digest: what became of its request. Bounded; holds no word of anybody's
_SEEN: "collections.OrderedDict[str, Asked]" = collections.OrderedDict()
SEEN_MOST = 20000
_LOCK = threading.Lock()


def _digest(mark: str) -> str:
    return hashlib.sha256(mark.encode("utf-8", "replace")).hexdigest()


def missing() -> Optional[str]:
    """Why the call being made may not go outside, or None when the person's mark is on this request."""
    a = _ASKED.get()
    if a is None:
        return NO_REQUEST
    if a.mark is None:
        return a.why
    if a.over:
        return ENDED
    if (doors().get(a.door() or "") or {}).get("tick") is None:
        return NO_TICK_HERE
    return None


def _whole() -> Iterator[Asked]:
    """The call being made, and each request it is made inside: what a tool read is handed back to the one that called it."""
    a = _ASKED.get()
    while a is not None:
        yield a
        a = a.outer


def carried() -> bool:
    """Whether a tick is on this request, or on the one it is made inside."""
    return any(a.mark is not None and not a.over for a in _whole())


def others_words() -> None:
    """Called where a record another account owns is let into this request (auth/core.user_can_access; the owner checks of
    auth/owner_ids.py). A tool's read counts for the request that called it: its answer goes into that one's prompt."""
    for a in _whole():
        if a.mark is not None:
            a.refuse(OTHERS)


@contextlib.contextmanager
def not_carried(why: str = A_TOOL) -> Iterator[None]:
    """The calls made inside carry no mark: work the person did not ask for and has not seen."""
    a = _ASKED.get()
    inner = Asked(a.scope if a else None, None, why)
    if a is not None:
        inner.outer = a
        inner.to, inner.off = a.to, a.off               # what is sent, and what is left off, is still this request's
    token = _ASKED.set(inner)
    try:
        yield
    finally:
        _ASKED.reset(token)


def leave_off(text: Any) -> None:
    """`text` came from earlier requests (recall, an earlier conversation, an earlier directive), or from a record the
    platform keeps for somebody else: this request's tick was not given for it, so it is taken out of what an outside
    model is sent. The platform's own model still reads it. Hand it over exactly as the prompt holds it."""
    a = _ASKED.get()
    if a is not None and str(text or ""):
        a.off.append(str(text))


def outside_text(prompt: str) -> str:
    """The prompt as an outside model would be sent it: without what earlier requests said."""
    a = _ASKED.get()
    for t in (a.off if a is not None else ()):
        prompt = prompt.replace(t, "")
    return prompt


def went(provider: str) -> None:
    """Said where the call is handed to the provider's client, and nowhere earlier."""
    a = _ASKED.get()
    if a is not None:
        a.to.append(provider)


def stayed(why: Any) -> None:
    a = _ASKED.get()
    if a is not None and why:
        a.stayed = str(why)[:600]


def why_stayed() -> Optional[str]:
    """Why the latest call this request made for an outside model was not sent, or None: it was sent, or none was made."""
    a = _ASKED.get()
    return re.sub(r"^not sent: ", "", a.stayed) if a is not None and a.stayed and not a.to else None


def outcome(mark: str, whose: Any) -> Dict[str, Any]:
    """What became of the request that carried `mark`, for the person who gave it: {"known", "answered", "sent_to",
    "why"}. Another person's reads as not known."""
    with _LOCK:
        a = _SEEN.get(_digest(mark))
    if a is None or a.whose != whose:
        return {"known": False, "answered": False, "sent_to": [], "why": None}
    return {"known": True, "answered": a.over, "sent_to": sorted(set(a.to)),
            "why": None if a.to else (a.stayed or (a.why if a.mark is None else None))}


async def _read(raw: str, scope: Any) -> Asked:
    """The mark a request's header gives, judged once: written right, never seen before, and a grown-up person's own."""
    m = _VALUE.fullmatch(raw)
    if not m:
        return Asked(scope, None, NOT_READ)
    try:
        from starlette.requests import Request

        from agentic_core.auth import core, owner_ids
        req = Request(scope)
        auth = req.headers.get("authorization") or ""
        token = auth[7:].strip() if auth.lower().startswith("bearer ") else None
        user = await core.get_current_user(token, req)
        if core.is_child_account(user) or owner_ids.person_refusal(user):
            return Asked(scope, None, NOT_A_PERSON)
    except Exception:                                   # noqa: BLE001 - who gave it is not known: it counts for nothing
        return Asked(scope, None, NOT_A_PERSON)
    whose = owner_ids.account_id_of(user)               # the account, not its name: a name can be given to another
    a = Asked(scope, m.group(1), NO_TICK, whose)
    with _LOCK:
        if _digest(m.group(1)) in _SEEN:
            return Asked(scope, None, USED)
        _SEEN[_digest(m.group(1))] = a
        while len(_SEEN) > SEEN_MOST:
            _SEEN.popitem(last=False)
    return a


def _said(a: Asked, streamed: bool) -> str:
    if a.to:
        return "sent; to " + ", ".join(sorted(set(a.to)))
    if streamed and a.mark is not None:
        return "not known yet; the answer is still being written"
    return "nothing left; " + (a.stayed or missing() or "no outside model was asked")


class PersonsMark:
    """The ASGI layer that opens each request's own Asked and closes it with its answer. It refuses no request, and it
    says on each door's answer whether anything left (ANSWER)."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            token = _ASKED.set(None)
            try:
                return await self.app(scope, receive, send)
            finally:
                _ASKED.reset(token)
        raws = [v for k, v in scope.get("headers") or [] if k == HEADER.lower().encode("ascii")]
        a = Asked(scope)
        if raws:
            a = await _read(raws[0].decode("latin-1").strip(), scope) if len(raws) == 1 else Asked(scope, None, NOT_READ)
        token = _ASKED.set(a)

        async def _receive() -> Any:
            msg = await receive()
            if msg.get("type") == "http.disconnect":
                a.over = True                           # nobody is reading: what still runs carries no mark
            return msg

        async def _send(msg: Any) -> None:
            if msg.get("type") == "http.response.start" and a.door() in doors():
                heads = list(msg.get("headers") or [])
                streamed = any(k.lower() == b"content-type" and b"event-stream" in v for k, v in heads)
                said = re.sub(r"[^\x20-\x7e]", "?", _said(a, streamed))
                msg = {**msg, "headers": heads + [(ANSWER.lower().encode("ascii"), said.encode("ascii"))]}
            if msg.get("type") == "http.response.body" and not msg.get("more_body"):
                a.over = True
            await send(msg)
        try:
            await self.app(scope, _receive, _send)
        finally:
            a.close()
            _ASKED.reset(token)


@contextlib.contextmanager
def given_for(door: str, whose: Any = None) -> Iterator[Asked]:
    """FOR A TEST that calls the gateway with no request round it: a request at `door` carrying a mark. No product code
    calls it (test_g181_mark holds that)."""
    method, path = door.split(" ", 1)
    route = type("Route", (), {"path": path})()
    a = Asked({"type": "http", "method": method, "route": route}, "0" * 32, NO_TICK, whose)
    token = _ASKED.set(a)
    try:
        yield a
    finally:
        a.over = True
        _ASKED.reset(token)


async def possible(user: Any) -> Dict[str, Any]:
    """Whether a tick could send anything now, for this person: {"possible", "to", "may_go_to", "why"}. `to` is the
    provider asked first; `may_go_to` is every one the request could reach, since with two in the Owner's order the next is
    tried when the first fails, and the box names them all. Read only; the switch is the Owner's and is read, never set.
    False on anything it cannot read."""
    def no(why: str) -> Dict[str, Any]:
        return {"possible": False, "to": None, "may_go_to": [], "why": why}
    try:
        from agentic_core.ai import data_class, model_roles, spend_ledger
        from agentic_core.ai.gateway import gateway, in_house_reachable
        from agentic_core.ai.native import model_resource
        from agentic_core.ai.user_context import preamble_state
        from agentic_core.auth import core, owner_ids
        if not model_resource.external_allowed():
            return no("no outside AI is turned on for this platform")
        if core.is_child_account(user) or owner_ids.person_refusal(user):
            return no(NOT_A_PERSON)
        keyed = gateway._keyed2002()
        order = model_roles.provider_order(keyed)
        to = [p for p in order["order"] if p in keyed
              and model_roles.admit_provider("runtime_small", p, keyed)["send"]] if order["ok"] else []
        if not to:
            return no("no outside AI is set up for this platform")
        if not spend_ledger.read_record().get("ok"):
            return no("no money limit is set for an outside AI")
        if await asyncio.to_thread(in_house_reachable):
            return no("this platform's own AI model is running, and it answers first")
        if data_class.profile_kept_in(preamble_state((user or {}).get("username"))["preamble"]):
            return no("your saved profile goes with each request, and what it says stays on the platform")
        return {"possible": True, "to": to[0], "may_go_to": to, "why": None}
    except Exception as exc:                            # noqa: BLE001 - not read is not known to be possible
        return no(f"it could not be read ({type(exc).__name__})")
