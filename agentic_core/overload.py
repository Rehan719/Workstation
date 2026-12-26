"""G155 (FU-8750) - THE PLATFORM SAYS WHEN IT IS BUSY: A BOUNDED QUEUE BEFORE EVERY ROUTE.

G151 asked the release image, held to 1 GiB of memory and a quarter of one processor, by up to 1,024 callers at once. It
queued them all, the slowest for 63 s, and refused none: a person waited longer than a browser commonly does and was told
nothing. This layer counts the requests in hand. Past a limit a caller is answered 503 at once, with Retry-After and a
plain sentence, and its request is not started: nothing of it was read, so nothing is half done. A request that was let in
is never dropped by this layer: it is worked to its answer.

THE LIMITS, all in this one place. RECORD names where each measured figure comes from: docs/release_caps_2026-12-26.json,
one run on a hosted runner's processor, not on the release machine.
  IN_HAND       the requests in hand at once, worked and waiting together. WHAT WAS MEASURED: the ramp asked one read,
                already computed, and at 64 callers the slowest waited 3.8 s; each caller added about 0.062 s. The two
                heaviest reads took 7.8 s and 1.9 s the first time; that work is done once and shared by its callers. So
                64 callers with both of those still to compute wait about 13.5 s, under half of the 60 s a browser or a
                proxy commonly waits (WAIT_COMMON). The same sum reaches that half at 327 callers: 64 is under a quarter
                of it, the margin kept because the release machine's own processor was not measured.
  WRITES_AT_ONCE   the requests that change or compose something (every method but a read) worked at once. NOT MEASURED:
                the record holds no such request, so no measured limit is claimed. This is the cautious one: if each
                took as long as the heaviest measured request (7.8 s) and none shared its work, the seventh would end at
                55 s, inside WAIT_COMMON, and seven more of the heaviest's memory (58.5 MiB each, over the 328.4 MiB the
                process stood at) is 738 MiB of the 1,024. One past it WAITS in the queue, for at most WAIT_MOST
                seconds, and is then told the platform is busy. Signing in is not held behind them (NOT_A_HEAVY_WRITE).
A read of a kind the record does not hold can be heavier than any it does: the limit bounds how many wait, never how long
one request takes.
  ONE CALLER    at most half of either (CALLER_IN_HAND, CALLER_WRITES), so no one person fills the queue for everyone. A
                caller is the account of a sign-in this platform issued, or the address of the connection. An address a
                proxy forwards is not believed (anyone can write one), so behind a proxy everyone not signed in is one
                caller between them: they can fill their half, never a signed-in person's (FU-8971).

ALWAYS ANSWERED, never counted and never refused here (always()): the pages and their files, the health checks, where help
is, everything a child or a worried person needs to tell someone, the safeguarding lead's queue, signing out, and every
stop and revocation.

A stream (server-sent events) leaves the count when its answer starts: it is open for as long as a person reads it. A live
socket is not counted. The count is this process's: the release machine runs one. Nothing here reads a body, names a person
or keeps anything once a request is answered."""
from __future__ import annotations

import asyncio
import json
import re
import threading
from collections import Counter, deque
from typing import Any, Deque, Dict, Optional, Tuple

RECORD = "docs/release_caps_2026-12-26.json"
MEASURED = {"heaviest_first_s": 7.8228, "next_heaviest_first_s": 1.9119, "ramp_callers": 1024, "ramp_slowest_s": 63.3398,
            "at_64_slowest_s": 3.7953, "process_mib": 328.4, "heaviest_grew_mib": 58.5, "cap_mib": 1024.0}
WAIT_COMMON = 60.0          # what a browser or a proxy commonly waits, in seconds (FU-8750)
IN_HAND = 64
WRITES_AT_ONCE = 7
CALLER_IN_HAND = IN_HAND // 2
CALLER_WRITES = (WRITES_AT_ONCE + 1) // 2
WAIT_MOST = 30.0            # the longest a change waits for its turn: half of WAIT_COMMON
RETRY_AFTER = 10            # seconds: the heaviest measured request (7.8 s), rounded up
BUSY = ("The platform is busy, so this request was not started and nothing was changed. Try again in about "
        f"{RETRY_AFTER} seconds. If you or someone else needs help now, the help pages still open.")
YOURS = ("You have many requests open here at once, so this one was not started and nothing was changed. Try again in "
         f"about {RETRY_AFTER} seconds. If you or someone else needs help now, the help pages still open.")

ALWAYS = frozenset((
    ("GET", "/api/v1/health"), ("GET", "/api/v1/support/where-help-is"), ("GET", "/api/v1/law/urgent"),
    ("GET", "/api/v1/law/help"), ("POST", "/api/v1/care/safeguarding"), ("GET", "/api/v1/child-mode/home"),
    ("POST", "/api/v1/child-mode/tell-someone"), ("POST", "/api/v1/child-mode/moderation/tell-someone"),
    ("GET", "/api/v1/child-mode/safeguarding"), ("POST", "/api/v1/auth/sign-out-everywhere")))
_ENDS = re.compile(r"/(?:stop|revoke|suspend)$")
NOT_A_HEAVY_WRITE = ("/api/v1/auth/",)
_READS = ("GET", "HEAD", "OPTIONS")


def always(method: str, path: str) -> bool:
    """Whether a request is answered whatever is in hand."""
    p = path.rstrip("/") or "/"
    if p != "/openapi.json" and p != "/api" and not p.startswith("/api/"):
        return True                                         # a page, its files, /health, /health/beat
    return method == "OPTIONS" or (("GET" if method == "HEAD" else method), p) in ALWAYS or bool(
        method == "POST" and _ENDS.search(p))


def caller_of(scope: Dict[str, Any]) -> str:
    """The account a token of this platform's own names, or the connection's address. A token that does not verify names
    nobody, so writing one gives no second share."""
    raw = next((v for k, v in scope.get("headers") or [] if k == b"authorization"), b"")
    if raw[:7].lower() == b"bearer ":
        try:
            from agentic_core.auth import core
            if core.auth_enabled():
                sub = core._decode_token(raw[7:].decode("latin-1").strip()).get("sub")
                if sub:
                    return f"account:{sub}"
        except Exception:                                   # noqa: BLE001 - not this platform's token: the address
            pass
    return f"address:{(scope.get('client') or ('unknown',))[0]}"


class Overload:
    """The ASGI layer. Its counts are under one lock and its waiters are woken on their own loop."""

    def __init__(self, app, in_hand: Optional[int] = None, writes: Optional[int] = None,
                 wait_most: Optional[float] = None):
        self.app = app
        self.most, self.writes_most = in_hand or IN_HAND, writes or WRITES_AT_ONCE
        self.caller_most = CALLER_IN_HAND if in_hand is None else max(1, in_hand // 2)
        self.caller_writes = CALLER_WRITES if writes is None else (writes + 1) // 2
        self.wait_most = WAIT_MOST if wait_most is None else wait_most
        self._lock = threading.Lock()
        self.in_hand = 0
        self.writing = 0
        self.by_caller: Counter = Counter()
        self.writes_by: Counter = Counter()
        self.waiting: Deque[Tuple[str, Any, Any]] = deque()

    # ── the count ─────────────────────────────────────────────────────────────────────────────────────────────
    def _enter(self, who: str) -> Optional[str]:
        """Take a place, or say why there is none."""
        with self._lock:
            if self.in_hand >= self.most:
                return BUSY
            if self.by_caller[who] >= self.caller_most:
                return YOURS
            self.in_hand += 1
            self.by_caller[who] += 1
            return None

    @staticmethod
    def _less(c: Counter, who: str) -> None:
        c[who] -= 1
        if c[who] <= 0:
            del c[who]

    def _leave(self, who: str) -> None:
        with self._lock:
            self.in_hand -= 1
            self._less(self.by_caller, who)

    def _may_write(self, who: str) -> bool:
        return self.writing < self.writes_most and self.writes_by[who] < self.caller_writes

    def _next(self) -> None:
        """Give a free turn to the first waiter who may take it (the lock is held): one person's own waiters never hold
        up another's."""
        for w in list(self.waiting):
            who, loop, turn = w
            if self.writing >= self.writes_most:
                return
            if self._may_write(who):
                self.waiting.remove(w)
                self.writing += 1
                self.writes_by[who] += 1
                try:
                    loop.call_soon_threadsafe(lambda t=turn: t.done() or t.set_result(True))
                except RuntimeError:                        # the waiter's loop is closed: its turn goes back
                    self.writing -= 1
                    self._less(self.writes_by, who)

    async def _turn(self, who: str) -> bool:
        """A turn to change something, waiting for one at most wait_most seconds. False: none came."""
        with self._lock:
            if self._may_write(who):
                self.writing += 1
                self.writes_by[who] += 1
                return True
            loop = asyncio.get_running_loop()
            mine = (who, loop, loop.create_future())
            self.waiting.append(mine)
        given = False
        try:
            await asyncio.wait([mine[2]], timeout=self.wait_most)
            given = True
        finally:
            with self._lock:
                if mine in self.waiting:                    # no turn came, or the request was cut off while waiting
                    self.waiting.remove(mine)
                    given = False
                elif not given:                             # cut off as its turn came: the turn goes on
                    self.writing -= 1
                    self._less(self.writes_by, who)
                    self._next()
        return given

    def _end_write(self, who: str) -> None:
        with self._lock:
            self.writing -= 1
            self._less(self.writes_by, who)
            self._next()

    # ── the request ───────────────────────────────────────────────────────────────────────────────────────────
    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http" or always(scope.get("method", "GET"), scope.get("path", "/")):
            await self.app(scope, receive, send)
            return
        who = caller_of(scope)
        why = self._enter(who)
        if why:
            await self._busy(send, why)
            return
        heavy = scope["method"] not in _READS and not scope["path"].startswith(NOT_A_HEAVY_WRITE)
        writing = False
        held = [True]

        def let_go():
            if held[0]:
                held[0] = False
                if writing:
                    self._end_write(who)
                self._leave(who)

        async def sending(message):
            if message["type"] == "http.response.start" and any(
                    k.lower() == b"content-type" and v.startswith(b"text/event-stream")
                    for k, v in message.get("headers") or []):
                let_go()                                    # an open stream is not work waiting in the queue
            await send(message)
        try:
            if heavy:
                writing = await self._turn(who)
                if not writing:
                    await self._busy(send, BUSY)
                    return
            await self.app(scope, receive, sending)
        finally:
            let_go()

    @staticmethod
    async def _busy(send, why: str) -> None:
        body = json.dumps({"detail": why, "busy": True, "retry_after_seconds": RETRY_AFTER}).encode("utf-8")
        await send({"type": "http.response.start", "status": 503, "headers": [
            (b"content-type", b"application/json"), (b"content-length", str(len(body)).encode()),
            (b"retry-after", str(RETRY_AFTER).encode()), (b"cache-control", b"no-store")]})
        await send({"type": "http.response.body", "body": body})
