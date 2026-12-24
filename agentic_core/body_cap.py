"""W3100 (FN1, found now): EVERY REQUEST'S BODY IS BOUNDED BEFORE ANY LAYER READS IT.

FastAPI parses a multipart form before it resolves a single dependency (fastapi/routing.py: `await request.form()`
before `solve_dependencies`), sign-in included, and starlette puts no size limit on a FILE part (formparsers: only
non-file fields are checked; a file part is spooled to a temporary file, on disk past 1 MB). So anyone, with sign-in
on, could make the server write an unbounded file to disk on every upload route before it was asked who they were,
and a handler that then refused (the avatar transcribe route at its external switch) had already let it be stored.

This pure ASGI layer is the outermost one (added last in app_mvp.py, so it runs first). For each http request it
finds the route's cap in the one table below (UPLOAD_CAPS; a route without a row gets BODY_CAP_DEFAULT) and:
  * refuses with 413 at once, reading nothing, when Content-Length says more than the cap;
  * counts the bytes as `receive()` yields them (a chunked body or a lying Content-Length) and ends the request
    with 413 the moment the count passes the cap: the parser downstream never sees a byte past it, so no spool
    grows past cap + one chunk, and whatever an inner layer makes of the cut (FastAPI answers a failed form parse
    with 400) is replaced by the 413.
A route that needs more than the default has a row of its own, with its reason; every route that already bounds its
own streamed body keeps its own constant plus BODY_CAP_MARGIN here, so its own refusal (and its own sentence) still
answers at its own cap. The Owner may change any of these numbers; each is a named constant.
"""
from __future__ import annotations

import asyncio
import functools
import gc
import importlib
import json
import re

KIB = 1024
MIB = 1024 * 1024

BODY_CAP_DEFAULT = 1 * MIB          # any route without a row below
BODY_CAP_MARGIN = 64 * KIB          # above a route's own cap, so the route's own refusal answers, never this layer's

INGEST_CAP = 25 * MIB               # POST /api/v1/ingest/: a document, pdf, docx or recording kept as an attachment
CAREER_CLASSIFY_CAP = 5 * MIB       # POST /api/v1/career/uploads/auto: a CV or a job document, classified by a preview
AVATAR_TRANSCRIBE_CAP = 25 * MIB    # POST /api/v1/avatar/transcribe: one recording (the external service's own limit)
AVATAR_CHAT_CAP = 10 * MIB          # POST /api/v1/avatar/chat: a message and one photo as base64 (4/3 of its bytes)
JSON_CHAR_BYTES_MOST = 12           # the most one character takes in JSON text: past U+FFFF, two \uXXXX escapes

#  THE ONE TABLE. (method, path template, cap, why). A cap is a number of bytes, or ("module", "CONSTANT"[, times])
#  read from the route's own module (never copied as a literal), times `times` (1 when absent), plus BODY_CAP_MARGIN. A template's {name} matches one path segment; a trailing slash is
#  ignored. test_w3100_ enumerates this table and every route that reads a body; a new upload route without a row
#  gets the default.
UPLOAD_CAPS = (
    ("POST", "/api/v1/ingest/", INGEST_CAP, "an uploaded document or recording"),
    ("POST", "/api/v1/career/uploads/auto", CAREER_CLASSIFY_CAP, "a career document to classify"),
    ("POST", "/api/v1/avatar/transcribe", AVATAR_TRANSCRIBE_CAP,
     "one voice recording (the route is retired, FU-3069: 410 before a byte is read; the cap its kept code reads)"),
    ("POST", "/api/v1/avatar/chat", AVATAR_CHAT_CAP, "a message with one photo as base64"),
    ("POST", "/api/v1/describe/file", ("agentic_core.describe.media", "MAX_BYTES"),
     "one file to describe, read in a contained process and not kept (W1923's own cap)"),
    ("POST", "/api/v1/describe/voice", ("agentic_core.api.describe", "VOICE_MOST"),
     "one voice recording for the AI CEO chat, heard by the local transcriber and not kept (W1923's own cap)"),
    ("POST", "/api/v1/sole-trader/ledger/import", ("agentic_core.api.sole_trader", "MAX_TEXT", JSON_CHAR_BYTES_MOST),
     "a bank's CSV export as JSON text: MAX_TEXT characters, each as many bytes as JSON can spend on one (review 2: "
     "at two, a valid 19,000-row export in Japanese was refused here before the route's own limits answered; the "
     "body is read only by the handler, after sign-in)"),
    ("POST", "/api/v1/qep/circle/recordings", ("agentic_core.religious_domain.circle", "RECORDING_CAP"),
     "a learner's recording for the educator (W1778's own cap)"),
    ("POST", "/api/v1/child-mode/recording", ("agentic_core.api.child_mode", "RECORDING_MOST"),
     "a child's recording, read here and not kept (its own cap)"),
    ("POST", "/api/v1/qep/recitation-scoring/score/{surah_number}/{ayah_number}",
     ("agentic_core.religious_domain.recitation_scoring", "MOST_BODY"), "a recitation take as base64 WAV (its own cap)"),
    ("POST", "/api/v1/science/library/documents", ("agentic_core.ingestion.documents", "DOC_MAX_BYTES"),
     "a PDF for the person's Science library, read through the one ingestion path (its own cap; G25)"),
    ("POST", "/api/v1/ingest/adapter/compare", ("agentic_core.ingestion.documents", "DOC_MAX_BYTES"),
     "one document the administrator compares the two ingestion adapters on (its own cap; G25)"),
)

#  W3129 (merged round G08, BM-01; P16.1 clause 6; critique S2) - THE TICKETED ROW. A body above the default reaches the
#  route only with a live one-time upload ticket in the header the module names (the module's admits(): a peek that
#  marks nothing; the route then uses the ticket once, bound to the representative's account). Without one the route's
#  cap is the default, so an unauthenticated caller is refused at 1 MB before a byte is parsed. (method, path template,
#  the module that answers admits(header, path), its cap constant, why)
TICKETED_CAPS = (
    ("POST", "/api/v1/migrations/{mandate_id}/files", ("agentic_core.migration.tickets", "MIGRATION_UPLOAD_CAP"),
     "a customer's export file under a migration mandate, with a one-time upload ticket"),
)

REFUSED_BY = "W3100 request body cap"


def _pattern(template: str):
    t = template.rstrip("/") or "/"
    parts = re.split(r"(\{[^/{}]+\})", t)
    return re.compile("^" + "".join("[^/]+" if p.startswith("{") else re.escape(p) for p in parts if p) + "/?$")


def _bytes(cap) -> int:
    if isinstance(cap, tuple):
        times = cap[2] if len(cap) > 2 else 1
        return times * int(getattr(importlib.import_module(cap[0]), cap[1])) + BODY_CAP_MARGIN
    return int(cap)


@functools.lru_cache(maxsize=1)
def caps():
    """The table resolved: [(method, template, compiled pattern, bytes)]."""
    return [(m, t, _pattern(t), _bytes(c)) for m, t, c, _why in UPLOAD_CAPS]


def cap_for(method: str, path: str, headers=None) -> int:
    for m, _t, rx, n in caps():
        if m == method and rx.match(path):
            return n
    for m, t, (mod, const), _why in TICKETED_CAPS:
        if m == method and _pattern(t).match(path):
            module = importlib.import_module(mod)
            given = next((v.decode("latin-1") for k, v in (headers or ()) if k.lower() == module.HEADER.encode()),
                         None)
            if given is not None and module.admits(given, path.rstrip("/") or "/"):
                return int(getattr(module, const))
    return BODY_CAP_DEFAULT


class _Over(Exception):
    """Raised from receive() once the body passed its cap; caught by BodyCap, whatever an inner layer did with it."""


#  Review 2 - A CUT FORM'S SPOOL IS FREED, NOT LEFT FOR THE COLLECTOR. A form cut mid-part leaves its spooled file (up
#  to the route's cap, on disk past 1 MB) in a reference cycle inside the parser's frames (starlette closes the files
#  only for its own parse error; the app's http middleware hands the cut over as an exception group), so it was freed
#  only when the collector next ran, which an idle server may not do for a long time: ten cut 30 MB uploads left 149 MB
#  held. One full collection is run SPOOL_SWEEP_AFTER seconds after a multipart request cut here or abandoned by its
#  client mid-body, at most one pending per event loop, so the disk comes back within seconds and a stream of cuts costs at most one collection per interval.
SPOOL_SWEEP_AFTER = 2.0
_sweep_pending = set()


def _sweep_soon():
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    if loop in _sweep_pending:
        return
    _sweep_pending.add(loop)

    def _sweep():
        _sweep_pending.discard(loop)
        gc.collect()
    loop.call_later(SPOOL_SWEEP_AFTER, _sweep)


def _sentence(cap: int) -> bytes:
    return json.dumps({"detail": (f"The request's body is larger than this route takes ({cap:,} bytes at most), "
                                  f"so it was not read and nothing was kept."),
                       "refused_by": REFUSED_BY}).encode("utf-8")


class BodyCap:
    """A pure ASGI middleware over the http scope; anything else passes through untouched."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            return await self.app(scope, receive, send)
        cap = cap_for(scope.get("method", "GET"), scope.get("path", ""), scope.get("headers") or ())
        said = None
        for k, v in scope.get("headers") or ():
            if k.lower() == b"content-length":
                said = v.strip()
        if said is not None and said.isdigit() and int(said) > cap:
            return await self._refuse(send, cap)
        state = {"seen": 0, "over": False, "started": False, "done": False, "dropped": False}

        async def counted():
            if state["over"]:
                raise _Over()
            message = await receive()
            if message.get("type") == "http.request":
                state["seen"] += len(message.get("body") or b"")
                if state["seen"] > cap:
                    state["over"] = True
                    raise _Over()
                state["done"] = not message.get("more_body")
            elif message.get("type") == "http.disconnect" and not state["done"]:
                state["dropped"] = True                  # review 2 - a form abandoned mid-part is swept the same way
            return message

        async def guarded(message):
            if state["over"] and not state["started"]:
                return None                          # an inner layer's answer to the cut is replaced by the 413
            if message.get("type") == "http.response.start":
                state["started"] = True
            return await send(message)

        try:
            await self.app(scope, counted, guarded)
        except BaseException:
            if not state["over"]:
                raise
        if state["over"] or state["dropped"]:
            ctype = next((v for k, v in scope.get("headers") or () if k.lower() == b"content-type"), b"")
            if ctype.lower().lstrip().startswith(b"multipart/"):
                _sweep_soon()
        if state["over"] and not state["started"]:
            await self._refuse(send, cap)
        return None

    @staticmethod
    async def _refuse(send, cap):
        body = _sentence(cap)
        await send({"type": "http.response.start", "status": 413,
                    "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode()),
                                (b"connection", b"close")]})
        await send({"type": "http.response.body", "body": body})
