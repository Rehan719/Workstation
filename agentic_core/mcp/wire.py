"""W2902 (MCP-A02, P14.2) - THE WIRE: JSON-RPC 2.0 frames over stdio, bytes in and bytes out, every read bounded.

Nothing here listens on a port, opens a connection, launches a process or reaches a model. The only transport is the
standard input and output of the process an MCP host on the Owner's machine started (MCP-A03 serves the platform's
own surface over it, held until the Owner's dated row; dispatch.py serves only the synthetic reference surface).

A FRAME is one line of UTF-8 JSON ending in a newline. Each is read and checked in this order, and the first failure
answers with a FIXED code and message (ERRORS) and nothing else:
  (S2a) the line is read with readline(limit=MAX_MESSAGE + 1): a line longer than MAX_MESSAGE (1 MB) is never held
        whole; its bytes are discarded in bounded chunks up to the next newline and answered -32700 with id null;
  (S2b) nesting deeper than MAX_DEPTH (32) is refused by a NON-RECURSIVE pre-scan of the bytes before json.loads sees
        them; bad UTF-8, a key given twice in one object, NaN, Infinity, a non-finite number and an integer longer
        than MAX_INT_DIGITS digits are refused while parsing, and RecursionError, ValueError (the int-digit limit
        among them) and UnicodeDecodeError become -32700 too;
  (S2c) an id is a string of at most MAX_ID_CHARS characters or an integer (never a boolean) with |n| < 2**53;
        any other id (null, an object, a list, a float, a longer string or a larger integer) is -32600 with id null;
        a batch (a JSON array) is -32600 with id null: batches are not served;
  (S2d) AN ERROR CARRIES EXACTLY THE REQUEST'S id (as JSON-RPC requires; null when the id could not be read) AND A
        FIXED CODE AND MESSAGE. No other part of the input, no exception text and no path is ever written back.
  (S2e) flood limits: at most NOTES_PER_SECOND notifications in any second and NOTES_PER_SESSION in a session
        (unknown notifications are dropped silently, and nothing is recorded per notification); at most ONE request
        in flight (a second is answered -32600 "one request at a time"; one REUSING the id of the request in flight is
        answered -32600 with id null, so no reply but the first request's own ever carries that id). Past a limit
        the session closes with one fixed line on stderr (CLOSED_LINE) and nothing more on stdout. A peer that stops
        reading (a broken pipe) ends the session quietly: no traceback, nothing more written.
  (S2f) stdout carries frames and nothing else: guard_stdout() runs before anything else is imported. It moves the
        real stdout to a private descriptor the FrameWriter alone holds, points descriptor 1 at stderr (so a print,
        a write to sys.__stdout__ or a C library's write lands on stderr) and replaces sys.stdout with a guard that
        writes to stderr. Logging goes to stderr.

The official packages (`mcp`, `mcp_types`) are never imported here or anywhere under agentic_core/ (test_w2901_):
the types are a dev-only oracle for scripts/mcp_conformance.py and the guard test_w2902_."""
from __future__ import annotations

import io
import json
import math
import os
import sys
import threading
import time
from collections import deque
from typing import Any, Callable, Deque, Dict, List, Optional, Tuple, Union

MAX_MESSAGE = 1_048_576          # bytes in one frame, the newline aside (S2a); a reply larger than this is -32603
MAX_DEPTH = 32                   # arrays and objects nested (S2b)
MAX_ID_CHARS = 128               # a string id (S2c)
MAX_SAFE_INT = 2 ** 53           # an integer id is |n| < this (S2c)
MAX_INT_DIGITS = 32              # any integer in a frame; past this the frame is not JSON this server reads
NOTES_PER_SECOND = 20            # notifications in any one-second window (S2e)
NOTES_PER_SESSION = 1000         # notifications in a session (S2e)
DISCARD_CHUNK = 65_536           # an over-size line is read away in chunks of this size, never held whole
DRAIN_SECONDS = 30.0             # at the end of input, how long the request in flight may still take

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603
UNSUPPORTED_PROTOCOL_VERSION = -32022
HEADER_MISMATCH = -32020         # G149 (FU-3051): over HTTP only (mcp/remote.py); the 2026-07-28 schema's HeaderMismatchError

#  THE ONLY WORDS AN ERROR EVER CARRIES: chosen by key, never built from the input or an exception
ERRORS: Dict[str, Tuple[int, str]] = {
    "header_mismatch": (HEADER_MISMATCH, "Header mismatch"),
    "parse": (PARSE_ERROR, "Parse error"),
    "invalid_request": (INVALID_REQUEST, "Invalid request"),
    "one_at_a_time": (INVALID_REQUEST, "one request at a time"),
    "method_not_found": (METHOD_NOT_FOUND, "Method not found"),
    "invalid_params": (INVALID_PARAMS, "Invalid params"),
    "version_missing": (INVALID_PARAMS, "Invalid params: no protocol version: send _meta "
                                        "io.modelcontextprotocol/protocolVersion, or initialize"),
    "unknown_tool": (INVALID_PARAMS, "Unknown tool"),
    "unknown_resource": (INVALID_PARAMS, "Unknown resource"),
    "invalid_cursor": (INVALID_PARAMS, "Invalid cursor"),
    "unsupported_version": (UNSUPPORTED_PROTOCOL_VERSION, "Unsupported protocol version"),
    "internal": (INTERNAL_ERROR, "Internal error"),
}
CLOSED_LINE = "mcp: the session was closed: a limit was passed"
STDOUT_GUARD_NOTE = "mcp: stdout carries protocol frames only; this text went to stderr"

Id = Union[str, int, None]


class Closed(Exception):
    """A flood limit was passed: the session ends (the caller writes CLOSED_LINE once, to stderr)."""


class Refused(ValueError):
    """A frame this server does not read. `key` names the fixed error (ERRORS); `id` is what may be echoed; `why` is
    for the guard's own reading and is NEVER written to the peer."""

    def __init__(self, key: str, id: Id = None, why: str = ""):
        super().__init__(why or key)
        self.key, self.id, self.why = key, id, why


class Frame:
    """One parsed message: kind is "request", "notification" or "response" (a stray reply, which is dropped)."""
    __slots__ = ("kind", "id", "method", "params")

    def __init__(self, kind: str, id: Id, method: Optional[str], params: Optional[Dict[str, Any]]):
        self.kind, self.id, self.method, self.params = kind, id, method, params


# ------------------------------------------------------------------------------------------------------------ reading
def read_line(stream: Any, limit: int = MAX_MESSAGE) -> Optional[bytes]:
    """One frame's bytes (its newline taken off), b"" for an over-size line already read away, None at the end.
    Never holds more than limit + 1 bytes of one line (S2a)."""
    line = stream.readline(limit + 1)
    if not line:
        return None
    if len(line) > limit and not (len(line) == limit + 1 and line.endswith(b"\n")):
        #  over the limit with no newline yet: read the rest away in bounded chunks, keeping none of it
        while not line.endswith(b"\n"):
            line = stream.readline(DISCARD_CHUNK)
            if not line:
                break
        return b""
    if line.endswith(b"\n"):
        line = line[:-1]
        if line.endswith(b"\r"):
            line = line[:-1]
    return line


def depth_exceeds(raw: bytes, limit: int = MAX_DEPTH) -> bool:
    """True when arrays and objects nest deeper than `limit` (S2b). One pass over the bytes, no recursion: brackets
    inside strings (escapes honoured) are not counted. Used before json.loads ever sees the frame."""
    depth = 0
    in_str = False
    esc = False
    for b in raw:
        if in_str:
            if esc:
                esc = False
            elif b == 0x5C:              # backslash
                esc = True
            elif b == 0x22:              # quote
                in_str = False
        elif b == 0x22:
            in_str = True
        elif b == 0x5B or b == 0x7B:     # [ {
            depth += 1
            if depth > limit:
                return True
        elif b == 0x5D or b == 0x7D:     # ] }
            depth -= 1
    return False


def _strict_object(pairs):
    out: Dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise Refused("parse", None, "a key given twice in one object")
        out[k] = v
    return out


def _no_constant(name: str):
    raise Refused("parse", None, "NaN or Infinity")


def _finite_float(s: str) -> float:
    v = float(s)
    if not math.isfinite(v):
        raise Refused("parse", None, "a number too large to be finite")
    return v


def _bounded_int(s: str) -> int:
    if len(s.lstrip("-")) > MAX_INT_DIGITS:
        raise Refused("parse", None, "an integer longer than the limit")
    return int(s)


def valid_id(v: Any) -> bool:
    """A string of at most MAX_ID_CHARS characters, or an integer (never a boolean) with |n| < 2**53 (S2c)."""
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return -MAX_SAFE_INT < v < MAX_SAFE_INT
    return isinstance(v, str) and len(v) <= MAX_ID_CHARS


def parse(raw: bytes) -> Frame:
    """The frame, or Refused naming the fixed error and the id that may be echoed."""
    if len(raw) > MAX_MESSAGE:
        raise Refused("parse", None, "over-size")
    if depth_exceeds(raw):
        raise Refused("parse", None, "depth")
    try:
        text = raw.decode("utf-8")
        doc = json.loads(text, object_pairs_hook=_strict_object, parse_constant=_no_constant,
                         parse_float=_finite_float, parse_int=_bounded_int)
    except Refused:
        raise
    except (RecursionError, ValueError, UnicodeDecodeError):
        raise Refused("parse", None, "not JSON this server reads") from None
    if isinstance(doc, list):
        raise Refused("invalid_request", None, "a batch")
    if not isinstance(doc, dict):
        raise Refused("invalid_request", None, "not an object")
    has_id = "id" in doc
    if has_id and not valid_id(doc["id"]):
        raise Refused("invalid_request", None, "an id that is not a short string or a safe integer")
    mid = doc["id"] if has_id else None
    if doc.get("jsonrpc") != "2.0":
        raise Refused("invalid_request", mid, "not JSON-RPC 2.0")
    if "method" not in doc:
        if has_id and ("result" in doc or "error" in doc):
            return Frame("response", mid, None, None)          # a stray reply: this server sends no requests
        raise Refused("invalid_request", mid, "no method")
    method = doc["method"]
    if not isinstance(method, str) or not method:
        raise Refused("invalid_request", mid, "a method that is not a text")
    if set(doc) - {"jsonrpc", "id", "method", "params"}:
        raise Refused("invalid_request", mid, "a member JSON-RPC does not define")
    params = doc.get("params")
    if "params" in doc and not isinstance(params, dict):
        raise Refused("invalid_params", mid, "params that are not an object")
    return Frame("request" if has_id else "notification", mid, method, params)


# ------------------------------------------------------------------------------------------------------------ writing
def encode(message: Dict[str, Any]) -> bytes:
    """One frame: compact JSON, ASCII only (so no raw line separator ever reaches the peer), one newline."""
    return (json.dumps(message, ensure_ascii=True, separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")


def error(id: Id, key: str) -> Dict[str, Any]:
    """The whole error frame (S2d): the request's id (null when it could not be read) and a fixed code and message.
    Nothing else: no data member, no input, no exception text."""
    code, message = ERRORS[key]
    return {"jsonrpc": "2.0", "id": id if valid_id(id) else None, "error": {"code": code, "message": message}}


def error_with(id: Id, key: str, data: Dict[str, Any]) -> Dict[str, Any]:
    """An error with a FIXED data member written by this server (the versions it serves), never the input's."""
    out = error(id, key)
    out["error"]["data"] = data
    return out


def result(id: Id, body: Dict[str, Any]) -> Dict[str, Any]:
    return {"jsonrpc": "2.0", "id": id, "result": body}


class FrameWriter:
    """The only writer of protocol frames. Thread-safe; a reply over MAX_MESSAGE becomes -32603 with its id. A write
    the peer no longer reads (OSError: a broken or closed pipe) marks the writer broken and writes nothing more."""

    def __init__(self, stream: Any):
        self._stream = stream
        self._lock = threading.Lock()
        self.broken = False

    def send(self, message: Dict[str, Any]) -> None:
        try:
            data = encode(message)
        except (TypeError, ValueError):
            data = encode(error(message.get("id"), "internal"))
        if len(data) > MAX_MESSAGE + 1:
            data = encode(error(message.get("id"), "internal"))
        with self._lock:
            if self.broken:
                return
            try:
                self._stream.write(data)
                flush = getattr(self._stream, "flush", None)
                if flush:
                    flush()
            except (OSError, ValueError):                # a broken or closed pipe: the peer has gone
                self.broken = True


# ------------------------------------------------------------------------------------------------------- the stdout
class _StdoutGuard(io.TextIOBase):
    """sys.stdout while serving: whatever is written goes to stderr, never between frames (S2f)."""

    def writable(self) -> bool:
        return True

    def write(self, s: str) -> int:
        err = sys.stderr
        if err is not None:
            err.write(s)
        return len(s)

    def flush(self) -> None:
        err = sys.stderr
        if err is not None:
            err.flush()

    def fileno(self) -> int:
        return 2

    def isatty(self) -> bool:
        return False


def guard_stdout() -> Any:
    """Called FIRST by serve, before anything else is imported (S2f). Returns the binary stream the FrameWriter alone
    holds (the real stdout, moved to a private descriptor); from here descriptor 1 and sys.stdout both write to
    stderr, so nothing but a frame can reach the host's pipe."""
    try:
        sys.stdout.flush()
    except Exception:                                    # noqa: BLE001 - a closed stdout has nothing to flush
        pass
    private = os.dup(1)
    os.dup2(2, 1)
    sys.stdout = _StdoutGuard()
    return os.fdopen(private, "wb", buffering=0)


# ---------------------------------------------------------------------------------------------------- the session
class Limits:
    """The notification flood limits (S2e). `clock` is injectable so the guard can drive a second without waiting."""

    def __init__(self, per_second: int = NOTES_PER_SECOND, per_session: int = NOTES_PER_SESSION,
                 clock: Callable[[], float] = time.monotonic):
        self.per_second, self.per_session, self.clock = per_second, per_session, clock
        self.total = 0
        self._window: Deque[float] = deque()

    def note(self) -> None:
        now = self.clock()
        self.total += 1
        while self._window and now - self._window[0] >= 1.0:
            self._window.popleft()
        self._window.append(now)
        if self.total > self.per_session or len(self._window) > self.per_second:
            raise Closed("notification limit")


Handler = Callable[[Frame, Callable[[], bool]], Optional[Dict[str, Any]]]
Notified = Callable[[Frame, "Session"], None]


class Session:
    """One stdio session: frames read in order, at most one request in flight (run on a worker thread so a
    notifications/cancelled can reach it), every refusal answered by the fixed table.

    handle(frame, cancelled) returns the reply frame (or None for none); notify(frame, session) sees each known
    notification. Neither ever writes to the peer itself."""

    def __init__(self, reader: Any, writer: FrameWriter, handle: Handler, notify: Notified,
                 limits: Optional[Limits] = None, stderr: Any = None):
        self.reader, self.writer, self.handle, self.notify = reader, writer, handle, notify
        self.limits = limits or Limits()
        self.stderr = stderr
        self._lock = threading.Lock()
        self._inflight: Optional[Tuple[Id, threading.Event, threading.Thread]] = None
        self._workers: List[threading.Thread] = []       # those that may still be writing their reply
        self.closed_by_limit = False

    # the request in flight ------------------------------------------------------------------------------------------
    def cancel(self, request_id: Any) -> bool:
        """notifications/cancelled: the request in flight with this id gets no reply. Any other id is ignored."""
        with self._lock:
            cur = self._inflight
            if cur is not None and valid_id(request_id) and type(cur[0]) is type(request_id) and cur[0] == request_id:
                cur[1].set()
                return True
        return False

    def _run(self, frame: Frame, cancelled: threading.Event) -> None:
        reply: Optional[Dict[str, Any]] = None
        try:
            try:
                reply = self.handle(frame, cancelled.is_set)
            except Exception as exc:                     # noqa: BLE001 - the peer is told nothing but the code
                self._log(f"mcp: a request failed inside the server ({type(exc).__name__})")
                reply = error(frame.id, "internal")
        finally:
            #  the request leaves flight BEFORE its reply is written: a client that sends its next request on reading
            #  this reply must never find this one still in flight
            with self._lock:
                self._inflight = None
                send = reply is not None and not cancelled.is_set()
        if send:
            self.writer.send(reply)

    def _start(self, frame: Frame) -> None:
        with self._lock:
            cur = self._inflight
            if cur is not None:
                busy = True
                #  the id of the request in flight, reused: answered with id null, never with that id (the peer
                #  must not take this refusal for the first request's reply)
                reused = type(cur[0]) is type(frame.id) and cur[0] == frame.id
            else:
                busy = False
                ev = threading.Event()
                t = threading.Thread(target=self._run, args=(frame, ev), name="mcp-request", daemon=True)
                self._inflight = (frame.id, ev, t)
                self._workers = [w for w in self._workers if w.is_alive()] + [t]
        if busy:
            self.writer.send(error(None, "invalid_request") if reused else error(frame.id, "one_at_a_time"))
            return
        t.start()

    def wait_idle(self, timeout: float = DRAIN_SECONDS) -> bool:
        """Until nothing is in flight and every reply is written: a request leaves flight before its reply is written, and
        its worker ends with the process, so the last reply was lost when the input ended in between (1 January 2027)."""
        end = time.monotonic() + timeout
        while True:
            with self._lock:
                cur = self._inflight
                workers = list(self._workers)
            if cur is None:
                for w in workers:
                    w.join(max(0.0, end - time.monotonic()))
                return not any(w.is_alive() for w in workers)
            left = end - time.monotonic()
            if left <= 0:
                return False
            cur[2].join(min(left, 0.05))

    def _log(self, line: str) -> None:
        err = self.stderr if self.stderr is not None else sys.stderr
        try:
            err.write(line + "\n")
            err.flush()
        except Exception:                                # noqa: BLE001 - a closed stderr loses a log line, no more
            pass

    # the loop -------------------------------------------------------------------------------------------------------
    def step(self, raw: bytes) -> None:
        """One line's bytes (b"" for an over-size line already read away)."""
        try:
            frame = parse(raw) if raw else None
            if frame is None:
                raise Refused("parse", None, "over-size")
        except Refused as r:
            self.writer.send(error(r.id, r.key))
            return
        if frame.kind == "request":
            self._start(frame)
            return
        self.limits.note()                               # a notification or a stray reply: counted, never recorded
        if frame.kind == "notification":
            self.notify(frame, self)

    def run(self) -> int:
        """Until the end of input (0) or a limit (3, after CLOSED_LINE once on stderr)."""
        try:
            while True:
                raw = read_line(self.reader)
                if raw is None or self.writer.broken:
                    break
                self.step(raw)
        except Closed:
            self.closed_by_limit = True
            self._log(CLOSED_LINE)
            return 3
        self.wait_idle()
        return 0
