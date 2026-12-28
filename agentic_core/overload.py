"""G155 (FU-3436) - THE PLATFORM SAYS WHEN IT IS BUSY: A BOUNDED QUEUE BEFORE EVERY ROUTE.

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
                SET AGAIN FROM A MEASUREMENT (G195, FU-3473), and still 7: docs/release_caps_together_2026-12-27.json, GitHub's
                runner under the caps. The heaviest change took 4.9 s alone (founding an entity). Bare division gives 12, but
                the run shows that work in a crowd costs more than its share: a composed journey is 2.4 s alone, and of 7 at
                once the last ended at 21.7 s, 1.27 times the sum; of 10 at 33.9 s, 1.39 times; of 14 at 53.3 s, 1.56 times. So
                seven of the heaviest would end at about 44 s, inside WAIT_COMMON, and ten at about 68 s, past it; 8 and 9 were
                not tried. /health waited 3.4 s at most beside 7, 5.1 s beside 10. Memory is no bound (359.2 MiB at most).
A read of a kind the record does not hold can be heavier than any it does: the limit bounds how many wait, never how long
one request takes.
  ONE CALLER    at most half of either (CALLER_IN_HAND, CALLER_WRITES), so no one person fills the queue for everyone. A
                caller is the account of a sign-in this platform issued, or the address of the connection (an issued key
                counts by its address, so many keys are one caller; an IPv6 address by its first 64 bits, which one home
                or one school holds whole). This layer reads no forwarded address. The server in front of it (uvicorn)
                believes one only from the proxy the operator names (FORWARDED_ALLOW_IPS: deploy/gcp/startup.sh names its
                own proxy), so on the release machine each address has its own share and a forged header changes nothing;
                behind a proxy nobody named, everyone not signed in is one caller between them (FU-3472).
  NOT SIGNED IN all together, from however many addresses: at most OPEN_IN_HAND of the 64 and CALLER_WRITES of the changes,
                so a flood of addresses never takes the last places from the people signed in.
  A SLOW SENDER a request whose own body has not come within BODY_WAIT seconds gives its place up; when the
                body has come it takes one again and is worked: a place is for work, never for a sender that says nothing.
A school behind one address: each person signed in has their own share, whatever the address; those not signed in share the
address's half, and signing in has a lane of its own.
  SIGNING IN (G195) each step that checks a secret (SIGN_IN) costs the processor its slow hash, so it is counted, in a lane of its
                own: reads and changes never fill it, and it takes none of their places. SIGN_INS_AT_ONCE are worked at once, one
                address at most half of those, and a turn that comes free goes to whoever holds the fewest; the others wait,
                WAIT_MOST at the most, and are then told so with where help is (SIGN_INS). A turn is asked for only once the whole
                body has come, and a caller who leaves gives up waiting, so neither a slow sender nor one who hangs up holds the
                lane. What is said is the same whatever the name: nothing of the body is read here. WHAT IT DOES NOT STOP, said
                plainly: a flood from many addresses, each its own caller, fills the lane, and people signing in meanwhile may
                be told to try again.
                MEASURED (27 Dec 2026, the release machine's caps on the build machine): one costs 0.01 to 0.09 s, worked on the
                loop, so four at once is a limit on turns, two of them for others than any one address. Thirty pupils of a
                school take about 2 s. Uncounted, 500 wrong ones at once held /health and the help routes for 16 to 30 s.
  SHARED FAIRLY (G162, FU-3476) a caller who holds some places is given one more only while MORE places are free than it holds:
                one alone reaches its half, a second a quarter of all, a third an eighth, and a caller with nothing in hand is
                let in while any place is free. The last NEWCOMERS places go only to callers with nothing in hand. So two
                accounts used together hold at most 48 of the 64 and three 56, where two held all 64 before; as their
                requests end the shares even out, since whoever holds less is let in sooner. The changes worked at once are
                shared by the same rule, and a turn that comes free goes to the waiter who holds the fewest. WHAT IT DOES NOT
                STOP, said plainly: eleven accounts used together can still hold every place. Accounts are an
                administrator's to make and to revoke, and a revocation, the help pages and the safeguarding pages are
                always answered.

ALWAYS ANSWERED, never counted and never refused here (always()): the pages and their files, the health checks, where help
is, everything a child or a worried person needs to tell someone, the safeguarding lead's queue, signing out, and every
stop and revocation.

STARTED ONE AT A TIME (G195, FU-3436). Many of the platform's reads do their work on the server's own loop and give nothing
way until they end. Counted as each began, there was never more than one in hand: driven under the caps, 1,024 callers at once
were all let in, nobody was told the platform was busy, and /health waited 10 s behind 128 of them. So a request let in waits
in line, and the next is started only when nothing more has arrived for QUIET_TURNS turns of the loop (its server takes one
new connection a turn, and a request is read a turn or two later), or when ARRIVING_MOST seconds have gone in taking what
arrives, so that a flood never stops the work. Between two of them the callers past the limit are told, and what is always
answered is answered. The line is for the START alone: a request once started is worked beside the others, so one whose answer
or whose own body comes slowly holds nobody up. It bounds no single request: one that works for 8 s still holds everybody for 8 s.

A stream (server-sent events) leaves the count when its answer starts: it is open for as long as a person reads it. A live
socket is not counted. The count is this process's: the release machine runs one. Nothing here reads a body, names a person
or keeps anything once a request is answered."""
from __future__ import annotations

import asyncio
import ipaddress
import json
import re
import threading
import time
import weakref
from collections import Counter, deque
from typing import Any, Deque, Dict, Optional, Tuple

RECORD = "docs/release_caps_2026-12-26.json"
MEASURED = {"heaviest_first_s": 7.8228, "next_heaviest_first_s": 1.9119, "ramp_callers": 1024, "ramp_slowest_s": 63.3398,
            "at_64_slowest_s": 3.7953, "process_mib": 328.4, "heaviest_grew_mib": 58.5, "cap_mib": 1024.0}
WAIT_COMMON = 60.0          # what a browser or a proxy commonly waits, in seconds (FU-3436)
IN_HAND = 64
WRITES_AT_ONCE = 7
CALLER_IN_HAND = IN_HAND // 2
CALLER_WRITES = (WRITES_AT_ONCE + 1) // 2
OPEN_IN_HAND = IN_HAND * 3 // 4                 # everyone not signed in, together (sign-in on)
BODY_WAIT = 5.0             # seconds a place is kept for a body still being sent: a browser sends one at once
WAIT_MOST = 30.0            # the longest a change waits for its turn: half of WAIT_COMMON
NEWCOMERS = IN_HAND // 8    # the last places, for callers with nothing in hand (G162, FU-3476)
QUIET_TURNS = 5             # turns of the loop with nothing new, before the next request is started (G195)
ARRIVING_MOST = 0.05        # and the seconds at most between two of them while more arrive
RETRY_AFTER = 10            # seconds: the heaviest measured request (7.8 s), rounded up
BUSY = ("The platform is busy, so this request was not started and nothing was changed. Try again in about "
        f"{RETRY_AFTER} seconds. If you or someone else needs help now, the help pages still open.")
YOURS = ("You have many requests open here at once, so this one was not started and nothing was changed. Try again in "
         f"about {RETRY_AFTER} seconds. If you or someone else needs help now, the help pages still open.")
SIGN_INS_AT_ONCE = 4
SIGN_IN_BODY = 64 * 1024    # a sign-in's whole body is a name and a secret
SIGN_INS = ("Many people are signing in at once, so this sign-in was not started and nothing was checked. Try again in about "
            f"{RETRY_AFTER} seconds. If you or someone else needs help now, you do not need to sign in: the help pages open "
            "without it.")
WHERE_HELP_IS = "/api/v1/support/where-help-is"

ALWAYS = frozenset((
    ("GET", "/api/v1/health"), ("GET", "/api/v1/support/where-help-is"), ("GET", "/api/v1/law/urgent"),
    ("GET", "/api/v1/support/help-now"),                   # G190 review 1 - what the line on every page opens
    ("GET", "/api/v1/law/help"), ("POST", "/api/v1/care/safeguarding"), ("GET", "/api/v1/child-mode/home"),
    ("POST", "/api/v1/child-mode/tell-someone"), ("POST", "/api/v1/child-mode/moderation/tell-someone"),
    ("GET", "/api/v1/child-mode/safeguarding"), ("POST", "/api/v1/auth/sign-out-everywhere"),
    #  review 1 - a page asks who is signed in, and renews a sign-in, before it shows the child's screen that tells someone
    #  G195 - and what the sign-in page asks before it can be used
    ("GET", "/api/v1/auth/me"), ("POST", "/api/v1/auth/refresh"), ("GET", "/api/v1/auth/config")))
SIGN_IN = frozenset(("/api/v1/auth/token", "/api/v1/auth/child-code", "/api/v1/auth/second-factor/verify"))
_CONCERN = re.compile(r"^/api/v1/child-mode/safeguarding/[^/]+/(?:open|dealt-with|reopen)$")
_ENDS = re.compile(r"/(?:stop|revoke|suspend)$")
NOT_A_HEAVY_WRITE = ("/api/v1/auth/",)
_READS = ("GET", "HEAD", "OPTIONS")


def always(method: str, path: str) -> bool:
    """Whether a request is answered whatever is in hand."""
    p = path.rstrip("/") or "/"
    if p != "/openapi.json" and p != "/api" and not p.startswith("/api/"):
        return True                                         # a page, its files, /health, /health/beat
    return method == "OPTIONS" or (("GET" if method == "HEAD" else method), p) in ALWAYS or bool(
        method == "POST" and (_ENDS.search(p) or _CONCERN.match(p)))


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
    return f"address:{_home((scope.get('client') or ('unknown',))[0])}"


def _home(address: Any) -> str:
    """An address as one caller: an IPv6 one by its first 64 bits, any one of which its holder can write from."""
    try:
        ip = ipaddress.ip_address(str(address).split("%")[0])
    except ValueError:
        return str(address)
    if ip.version == 6:
        return str(ip.ipv4_mapped or ipaddress.ip_network((ip, 64), strict=False))
    return str(ip)


class Overload:
    """The ASGI layer. Its counts are under one lock and its waiters are woken on their own loop."""

    def __init__(self, app, in_hand: Optional[int] = None, writes: Optional[int] = None,
                 wait_most: Optional[float] = None, open_in_hand: Optional[int] = None,
                 open_writes: Optional[int] = None, body_wait: float = BODY_WAIT,
                 sign_ins: Optional[int] = SIGN_INS_AT_ONCE):
        self.app = app
        self.most, self.writes_most = in_hand or IN_HAND, writes or WRITES_AT_ONCE
        self.caller_most = CALLER_IN_HAND if in_hand is None else max(1, in_hand // 2)
        self.caller_writes = CALLER_WRITES if writes is None else (writes + 1) // 2
        self.open_most = open_in_hand or (OPEN_IN_HAND if in_hand is None else in_hand)
        self.open_writes_most = open_writes or (CALLER_WRITES if writes is None else writes)
        self.body_wait = body_wait
        self.newcomers = self.most // 8
        self.open = 0                   # in hand and changing something, of callers not signed in
        self.open_writes = 0
        self.wait_most = WAIT_MOST if wait_most is None else wait_most
        self._lock = threading.Lock()
        self.in_hand = 0
        self.writing = 0
        self.by_caller: Counter = Counter()
        self.writes_by: Counter = Counter()
        self.waiting: Deque[Tuple[str, Any, Any]] = deque()
        self._lines: Any = weakref.WeakKeyDictionary()      # each loop's requests let in and not yet started
        self._arrived = 0                                   # requests ever, the refused and the always answered too
        #  the lane for signing in: the same turns and the same line, its counts and its waiters its own
        self.signing = Overload(app, writes=sign_ins, wait_most=self.wait_most, sign_ins=None) if sign_ins else None

    # ── the count ─────────────────────────────────────────────────────────────────────────────────────────────
    def _enter(self, who: str) -> Optional[str]:
        """Take a place, or say why there is none."""
        with self._lock:
            if self.in_hand >= self.most:
                return BUSY
            if self._held(self.by_caller, who) >= self.caller_most:
                return YOURS
            if self._open(who) and self.open >= self.open_most:
                return BUSY
            free = self.most - self.in_hand
            held = self._held(self.by_caller, who)
            if held and (held >= free or free <= self.newcomers):
                return BUSY                                 # the places left are for whoever holds fewer
            self._count(who)
            return None

    @staticmethod
    def _held(c: Counter, who: str) -> int:
        """How many a caller holds, without keeping a name that holds none."""
        return c.get(who, 0)

    def _count(self, who: str) -> None:
        self.open += self._open(who)
        self.in_hand += 1
        self.by_caller[who] += 1

    def _take(self, who: str) -> None:
        """A place taken again by a request that was let in already: never refused."""
        with self._lock:
            self._count(who)

    @staticmethod
    def _open(who: str) -> int:
        """1 for a caller not signed in, 0 for an account."""
        return 0 if who.startswith("account:") else 1

    @staticmethod
    def _less(c: Counter, who: str) -> None:
        c[who] -= 1
        if c[who] <= 0:
            del c[who]

    def _leave(self, who: str) -> None:
        with self._lock:
            self.in_hand -= 1
            self.open -= self._open(who)
            self._less(self.by_caller, who)

    def _may_write(self, who: str) -> bool:
        held = self._held(self.writes_by, who)
        return (held < min(self.caller_writes, self.writes_most - self.writing)
                and not (self._open(who) and self.open_writes >= self.open_writes_most))

    def _wrote(self, who: str, n: int) -> None:
        """A turn taken (1) or given back (-1); the lock is held."""
        self.writing += n
        self.open_writes += n * self._open(who)
        if n > 0:
            self.writes_by[who] += 1
        else:
            self._less(self.writes_by, who)

    def _next(self) -> None:
        """Give each free turn to the waiter who has waited longest of those who may take it (the lock is held). Turns come free
        one at a time and _may_write asks that more are free than a caller holds, so whoever holds the fewest is first."""
        while True:
            w = next((w for w in self.waiting if self._may_write(w[0])), None)
            if w is None:
                return
            who, loop, turn = w
            self.waiting.remove(w)
            self._wrote(who, 1)
            try:
                loop.call_soon_threadsafe(lambda t=turn: t.done() or t.set_result(True))
            except RuntimeError:                            # the waiter's loop is closed: its turn goes back
                self._wrote(who, -1)

    async def _turn(self, who: str) -> bool:
        """A turn to change something, waiting for one at most wait_most seconds. False: none came."""
        with self._lock:
            if self._may_write(who):
                self._wrote(who, 1)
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
                    self._wrote(who, -1)
                    self._next()
        return given

    def _end_write(self, who: str) -> None:
        with self._lock:
            self._wrote(who, -1)
            self._next()

    async def _in_line(self) -> None:
        """Wait to be started: one request at a time is, once what is arriving has been counted."""
        loop = asyncio.get_running_loop()
        line = self._lines.get(loop)
        if line is None:
            line = self._lines[loop] = deque()
        mine = loop.create_future()
        line.append(mine)
        if len(line) == 1:
            loop.call_soon(self._start_next, loop, line, self._arrived, 0, time.monotonic())
        await mine

    def _start_next(self, loop: Any, line: Deque[Any], seen: int, quiet: int, since: float) -> None:
        quiet = quiet + 1 if seen == self._arrived else 0
        if quiet < QUIET_TURNS and time.monotonic() - since < ARRIVING_MOST:
            loop.call_soon(self._start_next, loop, line, self._arrived, quiet, since)
            return
        while line and line[0].done():                      # cut off while it waited
            line.popleft()
        if line:
            line.popleft().set_result(True)
        if line:                                            # it runs first: the time is taken again when it has given way
            loop.call_soon(lambda: self._start_next(loop, line, -1, 0, time.monotonic()))

    # ── the request ───────────────────────────────────────────────────────────────────────────────────────────
    async def __call__(self, scope, receive, send):
        self._arrived += 1
        if self.signing:
            self.signing._arrived += 1
            if scope.get("type") == "http" and scope.get("method") == "POST" and scope["path"].rstrip("/") in SIGN_IN:
                await self._sign_in(scope, receive, send)
                return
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
        body_over = [False]

        async def receiving():
            #  a body that does not come gives its place up; when it has come, the request takes a place again (never
            #  refused now) and, to change something, waits for its turn
            nonlocal writing
            if body_over[0]:
                return await receive()
            late = asyncio.get_running_loop().call_later(max(0.0, sending_by - time.monotonic()), let_go)
            try:
                message = await receive()
            finally:
                late.cancel()
            if message["type"] != "http.request" or not message.get("more_body"):
                body_over[0] = True
                if not held[0] and message["type"] == "http.request":
                    writing = False
                    self._take(who)
                    held[0] = True
                    while heavy and not writing:
                        writing = await self._turn(who)
            return message
        try:
            if heavy:
                writing = await self._turn(who)
                if not writing:
                    await self._busy(send, BUSY)
                    return
            await self._in_line()
            sending_by = time.monotonic() + self.body_wait
            await self.app(scope, receiving, sending)
        finally:
            let_go()

    async def _sign_in(self, scope, receive, send) -> None:
        """A step of signing in: its whole body first, then a turn in the lane, then the line. By its address, whatever
        token it carries."""
        lane, who = self.signing, f"address:{_home((scope.get('client') or ('unknown',))[0])}"
        said: Deque[Any] = deque()
        size, by = 0, time.monotonic() + self.wait_most
        while not said or said[-1].get("more_body"):
            try:
                message = await asyncio.wait_for(receive(), max(0.0, by - time.monotonic()))
            except asyncio.TimeoutError:
                await self._busy(send, SIGN_INS, WHERE_HELP_IS)
                return
            if message["type"] != "http.request":
                return                                      # the caller left
            said.append(message)
            size += len(message.get("body") or b"")
            if size > SIGN_IN_BODY:
                await self._answer(send, 413, b'{"detail": "That is too long for a sign-in, so nothing was checked."}')
                return
        rest = asyncio.ensure_future(receive())             # says when the caller leaves
        turn = asyncio.ensure_future(lane._turn(who))

        handed = [False]

        async def receiving():
            if said:
                return said.popleft()
            if handed[0]:
                return await receive()
            handed[0] = True
            return await asyncio.shield(rest)
        try:
            await asyncio.wait({rest, turn}, return_when=asyncio.FIRST_COMPLETED)
            if not turn.done() and rest.result()["type"] == "http.disconnect":
                return
            if not await turn:
                await self._busy(send, SIGN_INS, WHERE_HELP_IS)
                return
            await lane._in_line()
            await self.app(scope, receiving, send)
        finally:
            rest.cancel()
            if turn.done():
                if not turn.cancelled() and turn.exception() is None and turn.result():
                    lane._end_write(who)
            else:
                turn.cancel()                               # _turn gives up its place, or passes on a turn that had just come

    @staticmethod
    async def _busy(send, why: str, help_at: Optional[str] = None) -> None:
        body = json.dumps({"detail": why, "busy": True, "retry_after_seconds": RETRY_AFTER,
                           **({"where_help_is": help_at} if help_at else {})}).encode("utf-8")
        await Overload._answer(send, 503, body, (b"retry-after", str(RETRY_AFTER).encode()))

    @staticmethod
    async def _answer(send, status: int, body: bytes, *more: Tuple[bytes, bytes]) -> None:
        await send({"type": "http.response.start", "status": status, "headers": [
            (b"content-type", b"application/json"), (b"content-length", str(len(body)).encode()), *more,
            (b"cache-control", b"no-store")]})
        await send({"type": "http.response.body", "body": body})
