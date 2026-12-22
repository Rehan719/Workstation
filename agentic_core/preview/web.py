"""W3400 (G01; P6.21) - THE PREVIEW'S DOOR: wraps the platform's app in the preview process only (the launcher serves
wrap(app); the platform's app module is not changed and mounts nothing of this).

While preview is off, a request passes through untouched (the wrapper is not even served outside the launcher). While it
is on, each request:
  * is looked at as the view its cookie names (COOKIE: one of agentic_core.preview.VIEWS; else the launcher's --as).
    The cookie only picks a view inside a running preview: it never turns preview on;
  * POST VIEW {"as": <view>} sets the view cookie (set by this answer, never by a page's script) for the banner's
    switcher; it picks a view inside a running preview and nothing else;
  * GET STATUS answers the band, the view, the views to switch to and the held features shown (the banner reads it);
    GET INDEX answers holds.preview_view(), the preview's index of every hold (shown or not, and what the public waits
    for);
  * sign-up, registration, invitation, password and key routes are refused (404, REFUSED_SIGNUP): the only person is
    the Owner at this laptop;
  * a write (POST, PUT, PATCH, DELETE) whose path names an approval, a decision, a sign-off, a ratification, a
    co-signature, an attestation or a release is refused (403, REFUSED_WRITE): preview approves and releases nothing;
  * every answer carries the header HEADER with the view, so a page or a log can tell a preview answer apart, and
    Cache-Control: no-store (review 1), so no browser cache keeps a preview page or answer once preview is off;
  * (review 1) a request whose Host is not this machine's loopback (a page whose name was re-pointed at 127.0.0.1,
    "DNS rebinding") or whose Origin is another site's is refused before the app sees it (403): only the Owner's own
    browser tab on this machine reads preview;
  * (review 1) a request served on an event loop the outbound block cannot see (uvloop) is refused (503);
  * (review 2) a request the browser marks as sent from another site (Sec-Fetch-Site: cross-site, which a link or an
    image of another site sends with no Origin) is refused too, and the offline worker's script (WORKER, or any request
    the browser marks as fetching a service worker) is not served: a worker registered in preview would keep its pages
    and answer that address after preview is off.
  * (G57, FU-2482) GET /preview is the preview's index: the checklist page (preview/checklist.py) lists every hold
    of holds.preview_view() with a link to see it in preview (SEE sets the view cookie, by this answer, and sends the
    browser to the hold's page), a review checklist page per P6.16-P6.20 feature, and /api/v1/preview/checklist for
    the demo autopilot's preview walk. Read only.
  * (PR 479's smoke) a page (HTML) it serves carries MARK in its head, and the banner asks STATUS only on a page that
    carries it: a page served without preview asks nothing, so it makes no failing (404) request and nothing of
    preview is asked for or answered outside it. The platform's app still mounts nothing of preview.
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict

from agentic_core import preview as _pv

STATUS = "/api/v1/preview/status"
INDEX = "/api/v1/preview/index"
VIEW = "/api/v1/preview/view"
COOKIE = "ws_preview_view"
WORKER = "/sw.js"                                          # public/sw.js, the Quran platform's offline worker (W1776)
HEADER = b"x-workstation-preview"
MARK = b'<meta name="workstation-preview" content="on">'   # PreviewBanner.tsx PREVIEW_MARK reads it
_HEAD = re.compile(rb"<head(?:\s[^>]*)?>", re.I)
WRITES = ("POST", "PUT", "PATCH", "DELETE")
SIGN_UP = re.compile(r"^/api/v1/auth/(?:register|signup|invite|set-password|api-key)(?:/|$)", re.I)
RELEASE_WORDS = re.compile(r"(?:^|/)[^/]*(?:approv|sign-?off|releas|ratif|decide|decision|cosign|attest)[^/]*(?:/|$)",
                           re.I)


REFUSED_HOST = ("Preview answers only this machine's own address (127.0.0.1 or localhost), from a page of its own: "
                "this request named another host or came from another site.")
REFUSED_LOOP = "Preview runs only on Python's own event loop, where nothing can leave this machine unseen."
REFUSED_WORKER = ("Preview keeps nothing in this browser: no offline copy (service worker) is registered in preview, so "
                  "nothing of it answers this address once preview is off.")


def _header(scope: Dict[str, Any], name: bytes) -> str:
    for k, v in scope.get("headers") or []:
        if k.lower() == name:
            return v.decode("latin-1").strip()
    return ""


def _host_of(value: str) -> str:
    """The host part of a Host header or an Origin ('' when none can be read)."""
    from urllib.parse import urlsplit
    try:
        return urlsplit(value if "//" in value else "//" + value).hostname or ""
    except ValueError:
        return ""


def foreign(scope: Dict[str, Any]) -> bool:
    """Whether a request is not the Owner's own tab on this machine: a Host other than the loopback (none at all
    counts as foreign), or an Origin (sent by every cross-site request and socket) other than the loopback's."""
    from agentic_core.preview import guard
    host = _header(scope, b"host")
    if not host or not guard.loopback(_host_of(host)):
        return True
    if _header(scope, b"sec-fetch-site").lower() == "cross-site":      # review 2: another site's link, image or form
        return True
    origin = _header(scope, b"origin")
    return bool(origin) and (origin == "null" or not guard.loopback(_host_of(origin)))


def _cookie(scope: Dict[str, Any]) -> str:
    for k, v in scope.get("headers") or []:
        if k.lower() == b"cookie":
            for part in v.decode("latin-1").split(";"):
                name, _, val = part.strip().partition("=")
                if name == COOKIE:
                    return val.strip()
    return ""


def status() -> Dict[str, Any]:
    """What the banner reads: preview's band and view, and the held features this view shows."""
    from agentic_core import holds
    v = _pv.view()
    try:
        idx = holds.preview_view()
    except Exception:                       # noqa: BLE001 - an index not read whole: the band still says preview
        idx = {"rows": [], "said": "The holds register could not be read whole, so no hold is listed."}
    rows = idx.get("rows") or []
    shown = [r for r in rows if r.get("shown_in_preview")] if v != "public" else []
    return {"preview": True, "view": v, "view_said": _pv.VIEW_SAID.get(v or "", ""), "band": _pv.BAND,
            "said": _pv.SAID, "views": [{"id": k, "said": _pv.VIEW_SAID[k]} for k in _pv.VIEWS],
            "held_shown": [{"id": r["id"], "what": r["what"], "public_waits_for": r.get("public_waits_for")}
                           for r in shown],
            "released_none": all(not r.get("released") for r in rows), "recording": _pv.RECORDING_STAYS,
            "checklist": "/preview"}                    # G57 (FU-2482): the preview's index page


async def _answer(send, code: int, body: Dict[str, Any], view: str, extra=()) -> None:
    raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
    await send({"type": "http.response.start", "status": code,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(raw)).encode()),
                            (HEADER, view.encode("ascii", "replace")), (b"cache-control", b"no-store")] + list(extra)})
    await send({"type": "http.response.body", "body": raw})


#  G57 (FU-2482; P6.21): the checklist page is the preview's index (agentic_core/preview/checklist.py), its feature
#  pages, its links to see a hold, and its answer for the autopilot's preview walk; read only, served here alone
CHECKLIST = re.compile(r"^(?:/preview/?|/preview/feature/[A-Za-z0-9.]{1,12}|/preview/see/[A-Za-z0-9]{1,8}"
                       r"|/api/v1/preview/checklist)$")


async def _html(send, code: int, raw: bytes, view: str, extra=()) -> None:
    raw = marked_page(raw)
    await send({"type": "http.response.start", "status": code,
                "headers": [(b"content-type", b"text/html; charset=utf-8"), (b"content-length", str(len(raw)).encode()),
                            (HEADER, view.encode("ascii", "replace")), (b"cache-control", b"no-store")] + list(extra)})
    await send({"type": "http.response.body", "body": raw})


async def _checklist(send, path: str, view: str) -> None:
    from agentic_core.preview import checklist
    if path == checklist.JSON:
        try:
            await _answer(send, 200, checklist.rows(), view)
        except Exception:                       # noqa: BLE001 - said, never a partial list
            await _answer(send, 503, {"detail": checklist.NOT_READ}, view)
        return
    if path.rstrip("/") == checklist.INDEX_PAGE:
        await _html(send, 200, checklist.index_page(), view)
        return
    if path.startswith(checklist.FEATURE_PAGE):
        page = checklist.feature_page(path[len(checklist.FEATURE_PAGE):])
        if page is None:
            await _answer(send, 404, {"detail": "a review checklist page is one of " + ", ".join(checklist.FEATURES)},
                          view)
        else:
            await _html(send, 200, page, view)
        return
    got = checklist.see(path[len(checklist.SEE):])
    if got.get("go"):
        cookie = f"{COOKIE}={got['view']}; Path=/; SameSite=Strict; HttpOnly".encode("ascii")
        await send({"type": "http.response.start", "status": 303,
                    "headers": [(b"location", got["go"].encode("ascii")), (b"content-length", b"0"),
                                (HEADER, got["view"].encode("ascii")), (b"cache-control", b"no-store"),
                                (b"set-cookie", cookie)]})
        await send({"type": "http.response.body", "body": b""})
    elif got.get("page") is not None:
        await _html(send, 200, got["page"], view)
    else:
        await _answer(send, 404, {"detail": "no such hold in the register"}, view)


def marked_page(raw: bytes) -> bytes:
    """A served page with MARK at the start of its head (unchanged when it has no head)."""
    m = _HEAD.search(raw)
    return raw if m is None else raw[:m.end()] + MARK + raw[m.end():]


async def _body(receive, most: int = 1024) -> bytes:
    out = b""
    while True:
        m = await receive()
        out += m.get("body", b"")
        if len(out) > most or not m.get("more_body"):
            return out[:most + 1]


class PreviewApp:
    """The ASGI wrapper (see the module)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") not in ("http", "websocket") or not _pv.active():
            await self.app(scope, receive, send)
            return
        from agentic_core.preview import guard
        if foreign(scope) or guard.loop_refusal():
            code, said = (403, REFUSED_HOST) if foreign(scope) else (503, REFUSED_LOOP)
            if scope["type"] == "websocket":
                await receive()                                  # the handshake, then refused before it is accepted
                await send({"type": "websocket.close", "code": 1008})
            else:
                await _answer(send, code, {"detail": said}, "refused")
            return
        token = _pv.set_request_view(_cookie(scope))
        try:
            view = _pv.view() or ""
            path, method = str(scope.get("path") or ""), str(scope.get("method") or "GET").upper()
            if scope["type"] == "http":
                if path == STATUS and method == "GET":
                    await _answer(send, 200, status(), view)
                    return
                if path == INDEX and method == "GET":
                    from agentic_core import holds
                    await _answer(send, 200, holds.preview_view(), view)
                    return
                if method == "GET" and CHECKLIST.match(path):      # G57 (FU-2482): the checklist, the preview's index
                    await _checklist(send, path, view)
                    return
                if path == VIEW and method == "POST":
                    try:
                        want = json.loads((await _body(receive)).decode("utf-8") or "{}").get("as")
                    except (ValueError, AttributeError):
                        want = None
                    if want not in _pv.VIEWS:
                        await _answer(send, 422, {"detail": f"a view is one of {', '.join(_pv.VIEWS)}"}, view)
                        return
                    cookie = f"{COOKIE}={want}; Path=/; SameSite=Strict; HttpOnly".encode("ascii")
                    await _answer(send, 200, {"view": want, "said": _pv.VIEW_SAID[want]}, want,
                                  extra=[(b"set-cookie", cookie)])
                    return
                if path == WORKER or _header(scope, b"service-worker"):     # review 2: no worker kept
                    await _answer(send, 404, {"detail": REFUSED_WORKER}, view)
                    return
                if SIGN_UP.match(path):
                    await _answer(send, 404, {"detail": _pv.REFUSED_SIGNUP}, view)
                    return
                if method in WRITES and RELEASE_WORDS.search(path):
                    await _answer(send, 403, {"detail": _pv.REFUSED_WRITE}, view)
                    return

            page = {"start": None, "body": b""}       # a page (HTML) is held whole, marked, then sent

            async def marked(message):
                if message.get("type") == "http.response.start":
                    kept = [(k, v) for k, v in (message.get("headers") or [])
                            if k.lower() not in (b"cache-control", b"expires", b"etag", b"last-modified")]
                    message = {**message, "headers": kept + [(HEADER, view.encode("ascii", "replace")),
                                                             (b"cache-control", b"no-store")]}
                    heads = {k.lower(): v for k, v in kept}
                    if (scope["type"] == "http" and heads.get(b"content-type", b"").lower().startswith(b"text/html")
                            and not heads.get(b"content-encoding")):
                        page["start"] = message
                        return
                elif message.get("type") == "http.response.body" and page["start"] is not None:
                    page["body"] += message.get("body", b"")
                    if message.get("more_body"):
                        return
                    raw = marked_page(page["body"])
                    start = page["start"]
                    page["start"] = None
                    await send({**start, "headers": [(k, v) for k, v in start["headers"]
                                                     if k.lower() != b"content-length"]
                                + [(b"content-length", str(len(raw)).encode())]})
                    message = {"type": "http.response.body", "body": raw}
                await send(message)
            await self.app(scope, receive, marked)
        finally:
            _pv.reset_request_view(token)


def wrap(app) -> PreviewApp:
    return PreviewApp(app)
