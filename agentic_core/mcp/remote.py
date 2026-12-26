"""G95 (FU-2325, P14.10; MCP-B02, W2911) - REMOTE ACCESS, BUILT AND OFF: the read-only surface over Streamable HTTP,
behind the platform's own sign-in (remote_auth.py), scoped to one person's own records.

It is its OWN app on its own loopback port, never mounted in agentic_core/app_mvp.py: the default app has none of its
paths. One command starts it, `python -m agentic_core.mcp serve-remote`, and serve() REFUSES TO START, nothing bound:
  1. inside a contained process;
  2. unless the protected switch MCP_HTTP is exactly "true" (off; only the Owner sets it);
  3. while sign-in is off (there is no person to scope to);
  4. unless docs/PERMITTED_USE.json's row mcp_remote_host carries the Owner's dated decision (admission false today);
  5. on any address but 127.0.0.1 or ::1 (reaching it from elsewhere is a proxy the Owner sets up, with TLS);
  6. on a port outside 1024..65535, or for a resource address that is not https (or http on loopback) ending in /mcp;
  7. with a route that does not pass the gate;
  8. on a port another process holds. serve() takes the port itself and keeps it, so nobody is between choosing it and
     serving on it, and a start that finds it taken touches no token of the listener already there.

THE GATE, at EVERY request and before anything of it is read: conditions 2 to 4 again and the perimeter's head (the
scoped stop, the policy pre-gate: perimeter.head_refusal). Any failing answers 503 and CLOSES what was open: every
session and every waiting sign-in and, when the switch, sign-in, the Owner's decision or a stop did it, every token
(revoked in the ledger, so switching sign-in back on revives none). Then the Host is this resource's (a name rebound to
loopback is refused), and every request that is not a page or the metadata names ONE Origin the Owner listed for a
client: a missing or foreign one is 403. Then the token (remote_auth.check), whose own client's Origin it must be: 401.

A request with a body is gated TWICE (review 2 of G166): before its body is read and again when it is whole, so one held
open half sent while remote access is ended is refused with the rest; and its body is whole within BODY_SECONDS, or 408.

THE TRANSPORT. POST one JSON-RPC message and get one JSON answer (202 for a notification); no event stream is offered
(GET is 405). The 2026-07-28 revision is stateless, and what its transport page asks is held (G166, FU-3051; the pages
read, each rule and what this does are in docs/MCP_CONFORMANCE.json, http): its version and method headers, and a name header on a call or a
read, are required and are the message's own (a name in the page's Base64 form is decoded first), else 400 and -32020;
a method not served is 404 with its -32601; a message without the client's capabilities is 400; a session id beside it
is not read. The 2025-11-25 handshake opens a session (Mcp-Session-Id), which
belongs to the token that opened it, ends with it, by DELETE, or after SESSION_IDLE seconds. The frames, the methods and
the surface are the stdio server's own (wire.py, dispatch.py, server.py): the same bounds, fixed errors and per-read
ownership checks. One request at a time for a token, RATE_PER_MINUTE a minute.

Nothing here connects outward, reaches a model or passes a token on. No access log; no header lets another site read an
answer (no cross-origin sharing). HONEST LIMIT: behind a proxy every caller has the proxy's address, so the per-address
count of failed sign-ins is shared by all of them; the per-name count is not. It holds
CONNECTIONS_KEPT connections at once, whoever opened them: one caller who keeps opening more can keep others waiting, and
only the proxy, which knows who is who, can hold each to a share."""
from __future__ import annotations

import base64
import html
import json
import os
import re
import secrets
import threading
import time
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from agentic_core.mcp import remote_auth
from agentic_core.sandbox import loopback

SWITCH = "MCP_HTTP"
ROW = "mcp_remote_host"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8712
PATH = "/mcp"
AUTHORIZE, CONSENT, TOKEN, REVOKE = PATH + "/authorize", PATH + "/consent", PATH + "/token", PATH + "/revoke"
RESOURCE_META = "/.well-known/oauth-protected-resource" + PATH
SERVER_META = "/.well-known/oauth-authorization-server"
BODY_CAP = 1_048_576
FORM_CAP = 16_384
BODY_SECONDS = 30.0
HEAD_SECONDS = 10.0
CONNECTIONS_KEPT = 256
SESSIONS_KEPT = 64
SESSIONS_PER_TOKEN = 4
SESSION_IDLE = 1800
RATE_PER_MINUTE = 60
GATED = "__mcp_remote_gated__"
#  G166 (FU-3051) - the methods whose name header is required, and the member of params it repeats (the transport page's
#  own table; prompts/get, its third, is not served here), and the page's form for a name no plain header can carry
NAMED = {"tools/call": "name", "resources/read": "uri"}
B64_OPENS, B64_ENDS = "=?base64?", "?="
RESOURCE = re.compile(r"^(?:https://[a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?|http://(?:127\.0\.0\.1|\[::1\]))(?::\d{1,5})?/mcp\Z")

REFUSE_CONTAINED = "mcp remote: refused: remote access never starts inside a contained process"
REFUSE_OFF = f"mcp remote: refused: the switch {SWITCH} is off, and only the Owner sets it; nothing was bound"
REFUSE_SIGNIN_OFF = "mcp remote: refused: sign-in is off, so there is no person to scope to; nothing was bound"
REFUSE_ADMISSION = ("mcp remote: refused: the Owner's dated decision does not admit a remote MCP host "
                    f"(docs/PERMITTED_USE.json {ROW}, admission false); nothing was bound")
REFUSE_HOST = "mcp remote: refused: it binds 127.0.0.1 or ::1 only"
REFUSE_PORT = "mcp remote: refused: its port is 1024 to 65535 and never the main app's own port"
REFUSE_BUSY = "mcp remote: refused: that port is already in use; nothing was started and no token was touched"
REFUSE_RESOURCE = "mcp remote: refused: the resource address is https (or http on loopback) and ends in /mcp"
REFUSE_ROUTES = "mcp remote: refused: a route does not pass the gate, so nothing is served"
CLOSED = "remote access is not available; every session is closed"
#  the listeners serving now in this process (serve() adds and takes out): the suite's own fixture reads it after every
#  test, so a listener left standing anywhere in a full test run is named
LIVE: List[int] = []


class Refused(ValueError):
    """Nothing was built or bound."""


def switched_on(env: Optional[Dict[str, str]] = None) -> bool:
    return str((os.environ if env is None else env).get(SWITCH) or "") == "true"


def said_name(value: Optional[str]) -> Optional[str]:
    """The name a name header carries: itself, or its Base64 form decoded. ValueError for one that does not decode."""
    if value is None or not (value.startswith(B64_OPENS) and value.endswith(B64_ENDS)):
        return value
    return base64.b64decode(value[len(B64_OPENS):-len(B64_ENDS)], validate=True).decode("utf-8")


def off_refusal() -> Optional[str]:
    """The three standing conditions, read now: the switch, sign-in, the Owner's dated decision."""
    from agentic_core.ai import use_register
    from agentic_core.auth.core import auth_enabled
    if not switched_on():
        return REFUSE_OFF
    if not auth_enabled():
        return REFUSE_SIGNIN_OFF
    if not use_register.mcp_admitted(ROW):
        return REFUSE_ADMISSION
    return None


class Asked:
    """One request, read whole: what the steps below may see of it."""

    def __init__(self, request: Any, body: bytes):
        self.method, self.path = request.method, request.url.path
        self.query = str(request.url.query or "")
        self.body = body
        self.address = str(getattr(request.client, "host", None) or "unknown")
        self._headers = request.headers

    def one(self, name: str) -> Optional[str]:
        """The header's one value; None when it is absent. Sent twice is refused, never the first or last taken."""
        vs = self._headers.getlist(name)
        if len(vs) > 1:
            raise remote_auth.Refused(400, "invalid_request", "a header was sent twice")
        return vs[0] if vs else None

    def pairs(self) -> List[Tuple[str, str]]:
        """The form's fields, at most 16, each a name and a value. No URL library is imported in this package
        (test_w2902_): starlette's reader decodes them, and what it would let pass (a field with no =, bytes that are
        not UTF-8, which it replaces) is refused."""
        from starlette.datastructures import QueryParams
        bad = remote_auth.Refused(400, "invalid_request", remote_auth.FORM)
        try:
            raw = self.query if self.method == "GET" else self.body.decode("ascii")
        except ValueError:
            raise bad from None
        parts = raw.split("&") if raw else []
        got = QueryParams(raw).multi_items()
        if len(parts) > 16 or len(got) != len(parts) or any("=" not in p for p in parts) \
                or any("\ufffd" in s for pair in got for s in pair):
            raise bad
        return got


def _response(status: int, body: Any = None, headers: Optional[Dict[str, str]] = None, media: str = "application/json"):
    from starlette.responses import JSONResponse, Response
    head = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", **(headers or {})}
    if body is None:
        return Response(status_code=status, headers=head)
    if isinstance(body, (bytes, str)):
        return Response(body, status_code=status, headers=head, media_type=media)
    return JSONResponse(body, status_code=status, headers=head)


class RemoteAccess:
    """One running remote access: its resource, its sign-in and its sessions, all in this process's memory."""

    def __init__(self, resource: str):
        if not isinstance(resource, str) or not RESOURCE.match(resource):
            raise Refused(REFUSE_RESOURCE)
        self.resource = resource
        self.issuer = resource[:-len(PATH)]
        self.netloc = self.issuer.split("://", 1)[1]
        self.sign_in = remote_auth.SignIn(resource, self.issuer)
        self._lock = threading.Lock()
        self._sessions: Dict[str, Dict[str, Any]] = {}
        self._tokens: Dict[str, Dict[str, Any]] = {}      # token id -> its surface, its one-at-a-time lock, its rate

    # what is open ----------------------------------------------------------------------------------------------------
    def close_all(self) -> None:
        self.sign_in.close()
        with self._lock:
            self._sessions.clear()
            self._tokens.clear()

    def close_token(self, token_id: Any) -> None:
        with self._lock:
            self._tokens.pop(str(token_id), None)
            for k in [k for k, s in self._sessions.items() if s["token"] == token_id]:
                self._sessions.pop(k)

    def open_sessions(self) -> int:
        with self._lock:
            return len(self._sessions)

    def _open(self, token_id: str, dispatcher: Any) -> str:
        from agentic_core.mcp import wire
        now = time.monotonic()
        with self._lock:
            for k in [k for k, s in self._sessions.items() if now - s["seen"] > SESSION_IDLE]:
                self._sessions.pop(k)
            if len(self._sessions) >= SESSIONS_KEPT:
                #  review 1 of G166: a session whose token has ended opens nothing, so it keeps no other person out
                from agentic_core.mcp import grants
                good = {r.get("id") for r in grants.read() if r.get("kind") == remote_auth.KIND
                        and grants.state_word(r) == "current"}
                for k in [k for k, s in self._sessions.items() if s["token"] not in good]:
                    self._sessions.pop(k)
            mine = [k for k, s in self._sessions.items() if s["token"] == token_id]
            for k in mine[:max(0, len(mine) - SESSIONS_PER_TOKEN + 1)]:
                self._sessions.pop(k)
            if len(self._sessions) >= SESSIONS_KEPT:
                raise remote_auth.Refused(503, "temporarily_unavailable", "too many sessions are open")
            sid = secrets.token_urlsafe(32)
            self._sessions[sid] = {"token": token_id, "dispatcher": dispatcher, "notes": wire.Limits(), "seen": now}
        return sid

    def _session(self, sid: str, token_id: str) -> Dict[str, Any]:
        """The session, only for the token that opened it; any other id, whoever's it is, is one 404."""
        now = time.monotonic()
        with self._lock:
            s = self._sessions.get(sid)
            if s is not None and now - s["seen"] > SESSION_IDLE:
                self._sessions.pop(sid)
                s = None
            if s is None or s["token"] != token_id:
                raise remote_auth.Refused(404, "invalid_request", "no such session")
            s["seen"] = now
            return s

    # the gate --------------------------------------------------------------------------------------------------------
    def gate(self) -> Optional[str]:
        """None, or why nothing is served now; what was open is then closed (see the module's words)."""
        from agentic_core.mcp import perimeter
        try:
            why, ends = off_refusal(), True
            if why is None:
                head = perimeter.head_refusal(agent="mcp_remote", protocol="MCP")
                if head is not None:
                    why, ends = str(head), head.step == "stop"
        except Exception as exc:                           # noqa: BLE001 - a condition not read is not met
            why, ends = exc.__class__.__name__, False
        if why is None:
            return None
        self.close_all()
        if ends:
            try:
                remote_auth.end_every_token()
            except Exception:                              # noqa: BLE001 - refused all the same; tried again next time
                pass
        return why

    def host_refused(self, a: Asked) -> bool:
        return (a.one("host") or "").lower() != self.netloc

    @staticmethod
    def listed_origin(a: Asked) -> str:
        """The request's one Origin, when a current client is listed with it; else 403 (missing and foreign alike)."""
        from agentic_core.interop import peers
        origin = a.one("origin")
        if origin:
            for r in peers.rows():
                if origin in (r.get("origins") or []) and remote_auth.client(r.get("id")) is not None:
                    return origin
        raise remote_auth.Refused(403, "invalid_request", "a missing or foreign Origin is refused")

    def _bearer(self, a: Asked, origin: str) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """(the token's record, its grant), or 401. A token found but no longer good has its sessions closed."""
        sent = a.one("authorization") or ""
        token = sent[7:] if sent[:7].lower() == "bearer " else None
        rec, grant, why = remote_auth.check(token, self.resource)
        if why is None and origin not in ((remote_auth.client(rec["client_id"]) or {}).get("origins") or []):
            rec, why = None, "another client's origin"      # the token stays: only this request is not its client's
        if why is not None:
            if rec is not None:
                self.close_token(rec["id"])
            raise remote_auth.Refused(401, "invalid_token", "sign in again")
        return rec, grant

    # the steps -------------------------------------------------------------------------------------------------------
    def message(self, a: Asked):
        """POST: one JSON-RPC message. DELETE: the session ended by its own token."""
        from agentic_core.mcp import dispatch, server, wire
        rec, grant = self._bearer(a, self.listed_origin(a))
        sid = a.one("mcp-session-id")
        ses, gone = None, None
        try:
            ses = self._session(sid, rec["id"]) if sid is not None else None
        except remote_auth.Refused as r:
            gone = r                                       # refused below, unless the message has no use for a session
        if a.method == "DELETE":
            if gone is not None:
                raise gone
            if ses is None:
                raise remote_auth.Refused(400, "invalid_request", "no session was named")
            with self._lock:
                self._sessions.pop(sid, None)
            return _response(204)
        if (a.one("content-type") or "").split(";", 1)[0].strip().lower() != "application/json":
            raise remote_auth.Refused(415, "invalid_request", "a message is application/json")
        with self._lock:
            t = self._tokens.setdefault(rec["id"], {"surface": server.PlatformSurface(grant), "one": threading.Lock(),
                                                    "hits": []})
            now = time.monotonic()
            t["hits"] = [h for h in t["hits"] if now - h < 60.0]
            if len(t["hits"]) >= RATE_PER_MINUTE:
                raise remote_auth.Refused(429, "temporarily_unavailable", "too many requests", retry_after=60)
            t["hits"].append(now)

        def answer(reply: Dict[str, Any], status: int = 200, headers: Optional[Dict[str, str]] = None):
            try:
                data = wire.encode(reply)
                if len(data) > wire.MAX_MESSAGE + 1:
                    raise ValueError("over-size")
            except (TypeError, ValueError):
                data = wire.encode(wire.error(reply.get("id"), "internal"))
            return _response(status, data, headers)
        try:
            f = wire.parse(a.body)
        except wire.Refused as r:
            if gone is not None:
                raise gone from None
            return answer(wire.error(r.id, r.key), 400)
        meta = (f.params or {}).get("_meta")
        modern = isinstance(meta, dict) and dispatch.META_VERSION in meta
        if modern and f.kind == "request":
            ses = None                                     # G166 (FU-3051): the 2026-07-28 revision has no session
        elif gone is not None:
            raise gone
        if f.kind != "request":
            if ses is not None:
                try:
                    ses["notes"].note()
                except wire.Closed:
                    with self._lock:
                        self._sessions.pop(sid, None)
                    raise remote_auth.Refused(429, "temporarily_unavailable", "the session was closed: a limit was "
                                                                              "passed") from None
            return _response(202)
        #  G149 (FU-3051) - read against the 2026-07-28 schema vendored in interop/schemas/mcp: values that do not match the
        #  body, or a required header missing or malformed, are its HeaderMismatchError (-32020) under a 400, never the
        #  -32600 this answered before (docs/MCP_CONFORMANCE.json, http)
        try:
            said, method, name = (a.one(h) for h in ("mcp-protocol-version", "mcp-method", "mcp-name"))
            name = said_name(name)
        except (remote_auth.Refused, ValueError):
            return answer(wire.error(f.id, "header_mismatch"), 400)
        if modern:
            #  the headers a proxy may read must be the message's own, or the two would be judged as different calls
            #  G166 (FU-3051): and the method's is required, as a call's or a read's name is (an absent one was let through)
            own = (f.params or {}).get("name", (f.params or {}).get("uri"))
            needs = f.method in NAMED and isinstance((f.params or {}).get(NAMED[f.method]), str)
            if needs:
                own = f.params[NAMED[f.method]]
            if said != meta[dispatch.META_VERSION] or method != f.method or (
                    name != own if needs else name not in (None, own)):
                return answer(wire.error(f.id, "header_mismatch"), 400)
            d = dispatch.Dispatcher(t["surface"])
        elif said == dispatch.MODERN:                      # the header names the revision and the message does not
            return answer(wire.error(f.id, "header_mismatch"), 400)
        else:
            if said is not None and said != dispatch.LEGACY:
                return answer(wire.error_with(f.id, "unsupported_version", {
                    "supported": [dispatch.LEGACY, dispatch.MODERN]}), 400)
            if ses is None and f.method != "initialize":
                return answer(wire.error(f.id, "version_missing"), 400)
            d = ses["dispatcher"] if ses is not None else dispatch.Dispatcher(t["surface"])
        if not t["one"].acquire(blocking=False):
            return answer(wire.error(f.id, "one_at_a_time"))
        try:
            reply = d.handle(f, lambda: False)
        except Exception:                                  # noqa: BLE001 - the peer is told nothing but the code
            reply = wire.error(f.id, "internal")
        finally:
            t["one"].release()
        code = (reply.get("error") or {}).get("code")
        refused = code == wire.UNSUPPORTED_PROTOCOL_VERSION
        if modern and code == wire.METHOD_NOT_FOUND:       # G166 (FU-3051): both were 200 before
            return answer(reply, 404)
        if modern and code is not None and not isinstance(meta.get(dispatch.META_CAPABILITIES), dict):
            return answer(reply, 400)
        if not modern and ses is None and d.legacy:
            return answer(reply, 200, {"Mcp-Session-Id": self._open(rec["id"], d)})
        return answer(reply, 400 if refused else 200)

    def authorize(self, a: Asked):
        got = self.sign_in.authorize(a.pairs())
        return self._page(got["ask"], got["client"], got["redirect_uri"])

    def consent(self, a: Asked):
        if a.one("origin") != self.issuer:                 # this server's own form, and no other site's
            raise remote_auth.Refused(403, "invalid_request", "a missing or foreign Origin is refused")
        pairs = self._form(a)
        try:
            back = self.sign_in.consent(pairs, a.address)
        except remote_auth.Refused as r:
            if r.redirect is None and r.status in (401, 403, 429):      # asked again on the same page
                ask = dict(pairs).get("ask")
                w = self.sign_in.asked(ask)
                return self._page(ask, remote_auth.client(w["client_id"]) or {}, w["redirect_uri"], r)
            raise
        return self._back(back, {"code": back["code"]})

    def _form(self, a: Asked) -> List[Tuple[str, str]]:
        if (a.one("content-type") or "").split(";", 1)[0].strip().lower() != "application/x-www-form-urlencoded" \
                or a.query or len(a.body) > FORM_CAP:
            raise remote_auth.Refused(400, "invalid_request", remote_auth.FORM)
        return a.pairs()

    def token(self, a: Asked):
        self.listed_origin(a)
        return _response(200, self.sign_in.token(self._form(a)))

    def revoke(self, a: Asked):
        self.listed_origin(a)
        for tid in self.sign_in.revoke(self._form(a)):
            self.close_token(tid)
        return _response(200)

    def metadata(self, a: Asked):
        """Where this resource's sign-in is, and what it takes. Public facts of a listener that is on; no person's."""
        if a.path == RESOURCE_META:
            return _response(200, {"resource": self.resource, "authorization_servers": [self.issuer],
                                   "scopes_supported": [remote_auth.SCOPE], "bearer_methods_supported": ["header"]})
        return _response(200, {
            "issuer": self.issuer, "authorization_endpoint": self.issuer + AUTHORIZE,
            "token_endpoint": self.issuer + TOKEN, "revocation_endpoint": self.issuer + REVOKE,
            "response_types_supported": ["code"], "grant_types_supported": ["authorization_code"],
            "code_challenge_methods_supported": ["S256"], "scopes_supported": [remote_auth.SCOPE],
            "token_endpoint_auth_methods_supported": ["none"], "revocation_endpoint_auth_methods_supported": ["none"],
            "authorization_response_iss_parameter_supported": True})

    # the answers -----------------------------------------------------------------------------------------------------
    def _back(self, back: Dict[str, Any], extra: Dict[str, str]):
        from starlette.datastructures import QueryParams
        q = {**extra, **({"state": back["state"]} if back.get("state") is not None else {}), "iss": self.issuer}
        return _response(303, headers={"Location": back["uri"] + "?" + str(QueryParams(q)),
                                       "Referrer-Policy": "no-referrer"})

    def _page(self, ask: Any, client: Dict[str, Any], redirect_uri: str, said: Any = None):
        """The one page: plain, no script, no style, framed by nobody. Its form goes to this server and, once decided,
        to the listed address only."""
        from starlette.datastructures import URL
        e = html.escape
        to = URL(redirect_uri)
        body = ("<!doctype html><html lang=\"en-GB\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" "
                "content=\"width=device-width\"><title>Allow a client to read your records</title></head><body><main>"
                "<h1>Allow a client to read your records?</h1>"
                + (f"<p role=\"alert\">{e(said.said)}</p>" if said is not None else "")
                + f"<p>The client <strong>{e(str(client.get('label') or ''))}</strong> asks to read your own records: the "
                "entities you own (their names, stages and runs) and your own grants. It can change nothing, and it "
                "reaches no other person's records.</p>"
                f"<p>It lasts at most {remote_auth.TOKEN_SECONDS // 60} minutes. Changing your password, signing out "
                "everywhere or revoking your grant ends it sooner. You are then sent back to "
                f"<strong>{e(to.scheme + '://' + to.netloc)}</strong>.</p>"
                f"<form method=\"post\" action=\"{CONSENT}\" autocomplete=\"off\">"
                f"<input type=\"hidden\" name=\"ask\" value=\"{e(str(ask or ''))}\">"
                "<p><label>Your account name <input name=\"username\" autocomplete=\"username\"></label></p>"
                "<p><label>Your own password <input name=\"password\" type=\"password\" "
                "autocomplete=\"current-password\"></label></p>"
                "<p><label>Second factor code, if your account has one <input name=\"code\" inputmode=\"numeric\" "
                "autocomplete=\"one-time-code\"></label></p>"
                "<p><button name=\"decision\" value=\"allow\">Allow</button> "
                "<button name=\"decision\" value=\"deny\">Do not allow</button></p></form></main></body></html>")
        #  same-origin, never no-referrer: under no-referrer a browser sends the form with "Origin: null"
        head = {"Content-Security-Policy": ("default-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action "
                                            f"'self' {to.scheme}://{to.netloc}"),
                "X-Frame-Options": "DENY", "Referrer-Policy": "same-origin"}
        if said is not None and said.retry_after:
            head["Retry-After"] = str(said.retry_after)
        return _response(said.status if said is not None else 200, body, head, "text/html")

    def refused(self, r: remote_auth.Refused):
        if r.redirect is not None:
            return self._back(r.redirect, {"error": r.error})
        head = {}
        if r.status == 401:
            head["WWW-Authenticate"] = (f'Bearer resource_metadata="{self.issuer}{RESOURCE_META}", error="{r.error}"')
        if r.retry_after:
            head["Retry-After"] = str(r.retry_after)
        return _response(r.status, {"error": r.error, "error_description": r.said}, head)

    def answer(self, step: Callable[[Asked], Any], request: Any, body: Optional[bytes]):
        """One request past the gate, on a worker thread: the Host, then its step. Nothing raised reaches the peer."""
        if body is None:
            return _response(413, {"error": "invalid_request", "error_description": "the message is too large"})
        try:
            a = Asked(request, body)
            if self.host_refused(a):
                raise remote_auth.Refused(403, "invalid_request", "that Host is not this resource's")
            return step(a)
        except remote_auth.Refused as r:
            return self.refused(r)
        except Exception:                                  # noqa: BLE001 - a store not read whole: refused, unsaid
            return _response(503, {"error": "temporarily_unavailable", "error_description": "nothing was done"})

    def gated(self, step: Callable[[Asked], Any]) -> Callable[..., Any]:
        from starlette.concurrency import run_in_threadpool
        from starlette.requests import ClientDisconnect

        async def endpoint(request):
            if await run_in_threadpool(self.gate) is not None:          # before anything of the request is read
                return _response(503, {"error": "temporarily_unavailable", "error_description": CLOSED})
            body: Optional[bytes] = b""
            try:
                async for chunk in request.stream():
                    body = body + chunk if len(body) + len(chunk) <= BODY_CAP else None
                    if body is None:
                        break
            except ClientDisconnect:                       # nobody is left to answer (or _reader ended a body too slow)
                return _response(400)
            if body and await run_in_threadpool(self.gate) is not None:     # ... and again: the body may have taken long
                return _response(503, {"error": "temporarily_unavailable", "error_description": CLOSED})
            return await run_in_threadpool(self.answer, step, request, body)
        setattr(endpoint, GATED, True)
        endpoint.__name__ = getattr(step, "__name__", "endpoint")
        return endpoint

    def app(self, extra_routes: Iterable[Any] = ()):
        from starlette.applications import Starlette
        from starlette.exceptions import HTTPException
        from starlette.routing import Route
        g = self.gated
        routes = [Route(PATH, g(self.message), methods=["POST", "DELETE"]),
                  Route(AUTHORIZE, g(self.authorize), methods=["GET"]),
                  Route(CONSENT, g(self.consent), methods=["POST"]), Route(TOKEN, g(self.token), methods=["POST"]),
                  Route(REVOKE, g(self.revoke), methods=["POST"]),
                  Route(RESOURCE_META, g(self.metadata), methods=["GET"]),
                  Route(SERVER_META, g(self.metadata), methods=["GET"]), *extra_routes]
        if any(type(r) is not Route or not getattr(r.endpoint, GATED, False) for r in routes):
            raise Refused(REFUSE_ROUTES)

        async def no_such(_request, exc):
            """review 1 of G166 - a path or a method this app does not have: its own fixed answer, kept by no cache."""
            return _response(exc.status_code, {"error": "invalid_request", "error_description": "there is nothing here"},
                             dict(exc.headers or {}))

        async def broke(_request, _exc):
            """review 2 of G166 - a fault nobody foresaw says nothing of itself, and is kept by no cache either."""
            return _response(500, {"error": "temporarily_unavailable", "error_description": "nothing was done"})
        app = Starlette(routes=routes, exception_handlers={HTTPException: no_such, Exception: broke})
        #  ... and no redirect for a slash too many: it was sent before the gate and the Host check, to whatever address
        #  the request's own Host named
        app.router.redirect_slashes = False
        return app


def default_resource(host: str, port: int) -> str:
    return f"http://{'[::1]' if host == '::1' else host}:{port}{PATH}"


def start_refusal(host: Any, port: Any, main_port: Optional[int] = None, resource: Optional[str] = None,
                  env: Optional[Dict[str, str]] = None) -> Optional[str]:
    """Why remote access may not start now, or None: each condition in the module's order."""
    from agentic_core.interop.admit import LOOPBACK
    from agentic_core.sandbox import contain
    if contain.contained(env):
        return REFUSE_CONTAINED
    why = off_refusal()
    if why:
        return why
    if host not in LOOPBACK:
        return REFUSE_HOST
    if isinstance(port, bool) or not isinstance(port, int) or not 1024 <= port <= 65535 or port == main_port:
        return REFUSE_PORT
    try:
        RemoteAccess(resource or default_resource(host, port)).app()
    except Refused as r:
        return str(r)
    return None


def _reader() -> Any:
    """uvicorn's own reader of HTTP, but for what the app never sees (review 2 of G166): what is not HTTP gets a fixed
    refusal like the app's, kept by no cache (uvicorn's says nothing of it); a connection whose next request has no whole
    head within HEAD_SECONDS, or whose body is not whole BODY_SECONDS after its head, is ended; one past CONNECTIONS_KEPT is refused. uvicorn itself waits, and takes, without end."""
    from uvicorn.protocols.http.auto import AutoHTTPProtocol

    class Reader(AutoHTTPProtocol):                        # type: ignore[misc, valid-type]
        _late: Any = None

        def _refuse(self, line: str, said: str) -> None:
            body = json.dumps({"error": "invalid_request", "error_description": said}).encode("ascii")
            self.transport.write(f"HTTP/1.1 {line}\r\nContent-Type: application/json\r\nCache-Control: no-store\r\n"
                                 "X-Content-Type-Options: nosniff\r\nConnection: close\r\n"
                                 f"Content-Length: {len(body)}\r\n\r\n".encode("ascii") + body)
            self.transport.close()

        def send_400_response(self, msg: str) -> None:
            self._refuse("400 Bad Request", "that is not a request")

        def _wait(self) -> None:
            if self._late is None and (self.cycle is None or self.cycle.response_complete):
                self._late = self.loop.call_later(HEAD_SECONDS, self._ended)

        def _over(self) -> None:
            if self._late is not None:
                self._late.cancel()
                self._late = None

        def _ended(self) -> None:
            self._late = None
            begun = self.cycle is not None and self.cycle.response_started and not self.cycle.response_complete
            if self.transport.is_closing():
                return
            if begun:                                      # an answer is on its way: nothing is written into it
                self.transport.close()
            else:
                self._refuse("408 Request Timeout", "the request was not whole in time")

        def connection_made(self, transport: Any) -> None:
            super().connection_made(transport)
            if len(self.connections) > CONNECTIONS_KEPT:
                self._refuse("503 Service Unavailable", "too many connections are open")
            else:
                self._wait()

        def data_received(self, data: bytes) -> None:
            self._wait()
            was = self.cycle
            super().data_received(data)
            if self.cycle is not was:                      # the head is whole: a request was made of it
                self._over()
                if self.cycle.more_body:
                    self._late = self.loop.call_later(BODY_SECONDS, self._ended)
            elif self.cycle is not None and not self.cycle.more_body and not self.cycle.response_complete:
                self._over()                               # ... and its body

        def connection_lost(self, exc: Any) -> None:
            self._over()
            super().connection_lost(exc)
    return Reader


def serve(host: Optional[str] = None, port: Optional[int] = None, main_port: Optional[int] = None,
          resource: Optional[str] = None, server_factory: Optional[Callable[[Any], Any]] = None) -> str:
    """Start it, or answer why not (nothing is bound then). server_factory is uvicorn.Server unless a test hands its
    own; it is reached only after every refusal has passed. Every session ends with the server, and a token left by an
    earlier one is revoked before this one serves."""
    host = DEFAULT_HOST if host is None else host
    port = DEFAULT_PORT if port is None else port
    why = start_refusal(host, port, main_port, resource)
    if why:
        return why
    access = RemoteAccess(resource or default_resource(host, port))
    import uvicorn
    #  proxy_headers off: the peer's address is the socket's, never one a header claims; no web socket is spoken, so a
    #  request to become one is answered by the app as any other
    config = uvicorn.Config(access.app(), host=host, port=port, access_log=False, log_level="warning",
                            server_header=False, proxy_headers=False, ws="none", http=_reader())
    held = loopback.hold(host, port)
    if held is None:
        return REFUSE_BUSY
    #  none outlives the listener that issued it: the conditions were unread meanwhile. Only this address's own: another
    #  listener on the same store reads them at every request, and its people are not thrown out (review 2 of G166)
    remote_auth.end_every_token(access.resource)
    LIVE.append(port)
    try:
        (server_factory or uvicorn.Server)(config).run(sockets=[held])
    finally:
        LIVE.remove(port)
        held.close()
        access.close_all()
    return "mcp remote: stopped"
