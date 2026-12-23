"""W3302 (AP-03, P17.3; merged round G13) - THE SEPARATE LISTENER: built, and OFF.

build_app() makes its OWN ASGI app (Starlette), never mounted in agentic_core/app_mvp.py and never sharing its
socket. Its router holds only protocol routes under /interop/v1/, each behind the peer check (peer_checked: the
Ed25519 request signature of peer_auth.verify, whatever AUTH_ENABLED says). At build it walks its routes and REFUSES
TO BUILD if any route lacks the check, or is a mount or a websocket. So a caller reaching its port reaches only
signed protocol methods: any /api/v1/* path there is 404, because no platform route exists on it.

serve() starts it on its own uvicorn server, its own port (INTEROP_LISTEN_PORT, default 8711), bound to 127.0.0.1
by default. It REFUSES TO START, in this order:
  1. inside a contained process;
  2. WHILE SIGN-IN IS OFF. The Owner ruled OD-P2a "No" (decision C7 of 11 Dec: "A protocol listener with sign-in
     off: No. Nobody but the Owner could approve"). So with sign-in off nothing binds, whatever else is set. (Were
     that ruling ever reversed, the main app's own bind host, passed in by the launcher, would also have to be a
     loopback address.) Sign-in's state is read, never written or passed (agentic_core.auth.core.auth_enabled);
  3. unless a listener switch (A2A_LISTEN or AGUI_LISTEN) is exactly "true". Both are off: listeners are OFF AT
     LAUNCH (OD-P3, decision C13), switched on one at a time after launch, each after a penetration test, by the
     Owner. Both are protected settings and among contain.SWITCHES, so no contained process ever receives one;
  4. a bind host that is not a loopback address, unless the start is the Owner's own, at one terminal (G03's check);
     G21 (W3317): while AGUI_LISTEN is on, a loopback address ONLY (127.0.0.1 or ::1), whoever starts it;
  5. a port outside 1024..65535, or the main app's own port;
  6. a router with a route that lacks the peer check or @admitted (build_app; review 1 of G19).
Only then is a uvicorn server made. Nothing here connects outward. The access log is off."""
from __future__ import annotations

import os
from typing import Any, Callable, Dict, Iterable, List, Optional

from agentic_core.interop.admit import INTEROP, admitted

PREFIX = "/interop/v1"
SWITCHES = ("A2A_LISTEN", "AGUI_LISTEN")
PORT_VAR = "INTEROP_LISTEN_PORT"
DEFAULT_PORT = 8711
DEFAULT_HOST = "127.0.0.1"
BODY_CAP = 1024 * 1024
PEER_CHECK = "__ws_peer_checked__"
#  OD-P2a (a listener while sign-in is off), ruled "No" by the Owner on 11 Dec 2026 (decision C7). Not a setting:
#  a code change, reviewed, is the only way it could change.
OD_P2A_LISTENER_WITH_SIGNIN_OFF = False

REFUSE_CONTAINED = "listener: refused: a listener never starts inside a contained process"
REFUSE_SIGNIN_OFF = ("listener: refused: sign-in is off, and the Owner ruled that no protocol listener runs while it "
                     "is off (OD-P2a, decision C7); nothing was bound")
REFUSE_MAIN_HOST = ("listener: refused: with sign-in off the main app must itself be bound to a loopback address "
                    "before any listener starts")
REFUSE_OFF = ("listener: refused: every listener switch (A2A_LISTEN, AGUI_LISTEN) is off: listeners are off at launch "
              "(OD-P3, decision C13) and only the Owner switches one on; nothing was bound")
REFUSE_HOST = ("listener: refused: a bind host other than a loopback address is the Owner's own choice, made at one "
               "terminal")
REFUSE_PORT = "listener: refused: the listener's port is 1024 to 65535 and never the main app's own port"
REFUSE_ROUTES = "listener: refused: a route lacks the peer check or @admitted, so the listener does not start"
REFUSE_AGUI_HOST = ("listener: refused: while AGUI_LISTEN is on the listener binds a loopback address only (127.0.0.1 "
                    "or ::1), whoever starts it (W3317)")


class Refused(ValueError):
    """Nothing was built or bound."""


def peer_checked(handler: Callable[..., Any]) -> Callable[..., Any]:
    """Wrap a protocol route: the body read (at most BODY_CAP), the signature verified, then handler(request,
    identity, body). Every authentication failure answers its fixed text; nothing reaches the handler unsigned."""
    from starlette.responses import JSONResponse

    async def checked(request):
        from agentic_core.interop import peer_auth
        body = b""
        async for chunk in request.stream():
            body += chunk
            if len(body) > BODY_CAP:
                return JSONResponse({"detail": "request too large"}, status_code=413)
        authority = request.headers.get("host", "")
        try:
            identity = peer_auth.verify(request.method, request.url.path, request.url.query, authority, body,
                                        dict(request.headers))
        except peer_auth.PeerRefused as r:
            return JSONResponse({"detail": r.text}, status_code=r.status)
        return await handler(request, identity, body)

    setattr(checked, PEER_CHECK, True)
    #  review 1 of G19: the mark of the one admission order carried through, so build_app can refuse a route whose
    #  handler is not @admitted (a later round's route is checked at build time, not only by the AST guard)
    checked.__admitted__ = getattr(handler, "__admitted__", False) is True
    checked.__name__ = getattr(handler, "__name__", "checked")
    return checked


@admitted(INTEROP, "interop.peer")
async def _peer(request, identity, body, admission=None):
    """interop.peer: the caller's own id, label and listed scope (read-only; the one method served in this round).
    W3304 (G19): admitted by the one admission order before its body runs (@admitted)."""
    from starlette.responses import JSONResponse
    from agentic_core.interop import peer_auth, peers
    why = peer_auth.authorize_peer(identity, "interop.peer")
    if why:
        return JSONResponse({"detail": why[1]}, status_code=why[0])
    rec = peers.peer(identity["peer_id"]) or {}
    view = peers.public_view(rec)
    return JSONResponse({"peer": {k: view[k] for k in ("id", "label", "protocols", "entities", "methods")},
                         "note": "this caller's listed scope is a ceiling, never a permission"})


def routes_refusal(routes: Iterable[Any]) -> Optional[str]:
    """Why these routes may not be served by the listener, or None: each must be a plain route under PREFIX whose
    endpoint carries the peer check; no mount, no websocket, no other route."""
    from starlette.routing import Route
    rs = list(routes)
    if not rs:
        return REFUSE_ROUTES
    for r in rs:
        if type(r) is not Route or not str(getattr(r, "path", "")).startswith(PREFIX + "/"):
            return REFUSE_ROUTES
        if not getattr(r.endpoint, PEER_CHECK, False) or getattr(r.endpoint, "__admitted__", False) is not True:
            return REFUSE_ROUTES
    return None


def build_app(extra_routes: Iterable[Any] = ()):
    """The listener's own app: the built-in read-only route, the A2A server's routes while A2A_LISTEN is exactly
    "true" (G26), the AG-UI remote routes while AGUI_LISTEN is exactly "true" (G21), and a later round's protocol
    routes, each checked.
    Refused (nothing built) when any route lacks the peer check or @admitted."""
    from starlette.applications import Starlette
    from starlette.routing import Route
    from agentic_core.interop.a2a import server as a2a_server
    from agentic_core.interop.agui import remote as agui_remote
    #  G26 (W3307): the A2A server's routes, only while A2A_LISTEN is exactly "true" (a2a/server.py routes())
    #  G21 (W3317): the AG-UI remote routes, only while AGUI_LISTEN is exactly "true" (agui/remote.py routes())
    #  G73 (FU-2888, P17.42): a commerce peer's signed webhooks, only while COMMERCE_WEBHOOKS is exactly "true"
    #  (commerce/webhooks.py routes()); they ride a listener another switch started, and never start one
    from agentic_core.interop.commerce import webhooks as commerce_webhooks
    routes = ([Route(PREFIX + "/peer", peer_checked(_peer), methods=["POST"])] + a2a_server.routes()
              + agui_remote.routes() + commerce_webhooks.routes() + list(extra_routes))
    why = routes_refusal(routes)
    if why:
        raise Refused(why)
    return Starlette(routes=routes)


def _loopback(host: Any) -> bool:
    #  review 1 of G13: an address literal only. A name ("localhost") is resolved by the machine's resolver when the
    #  server binds, and a hosts file can point it anywhere, so a name is not a loopback address here.
    #  CHANGED ON PURPOSE (G19, W3304): the loopback is the literal 127.0.0.1 or ::1 only (admit.LOOPBACK), the one rule
    #  every protocol path reads; another address of 127.0.0.0/8 is the Owner's choice at the terminal
    from agentic_core.interop.admit import LOOPBACK
    return isinstance(host, str) and host in LOOPBACK


def start_refusal(host: Optional[str] = None, port: Optional[int] = None, main_host: Optional[str] = None,
                  main_port: Optional[int] = None, environ: Optional[Dict[str, str]] = None,
                  terminal_check: Optional[Callable[[], Optional[str]]] = None) -> Optional[str]:
    """Why the listener may not start now, or None. Each condition in the module's order."""
    from agentic_core.auth.core import auth_enabled
    from agentic_core.sandbox import contain
    env = os.environ if environ is None else environ
    if contain.contained(env):
        return REFUSE_CONTAINED
    if not auth_enabled():
        if not OD_P2A_LISTENER_WITH_SIGNIN_OFF:
            return REFUSE_SIGNIN_OFF
        if not _loopback(main_host):
            return REFUSE_MAIN_HOST
    if not any(str(env.get(s) or "") == "true" for s in SWITCHES):
        return REFUSE_OFF
    h = DEFAULT_HOST if host is None else host
    if str(env.get("AGUI_LISTEN") or "") == "true" and not _loopback(h):
        return REFUSE_AGUI_HOST
    if not _loopback(h):
        if terminal_check is None:
            from agentic_core.mcp.grants import terminal_refusal as terminal_check
        if terminal_check() is not None:
            return REFUSE_HOST
    p = port if port is not None else int(str(env.get(PORT_VAR) or DEFAULT_PORT))
    if isinstance(p, bool) or not isinstance(p, int) or not 1024 <= p <= 65535 or (main_port is not None
                                                                                  and p == main_port):
        return REFUSE_PORT
    try:
        build_app()
    except Refused:
        return REFUSE_ROUTES
    return None


def serve(host: Optional[str] = None, port: Optional[int] = None, main_host: Optional[str] = None,
          main_port: Optional[int] = None, extra_routes: Iterable[Any] = (),
          server_factory: Optional[Callable[[Any], Any]] = None) -> str:
    """Start the listener, or answer why not (nothing is bound then). server_factory is uvicorn.Server unless a test
    hands its own; it is reached only after every refusal has passed."""
    try:
        port_v = port if port is not None else int(str(os.environ.get(PORT_VAR) or DEFAULT_PORT))
    except ValueError:
        return REFUSE_PORT
    why = start_refusal(host, port_v, main_host, main_port)
    if why:
        return why
    try:
        app = build_app(extra_routes)
    except Refused as r:
        return str(r)
    import uvicorn
    config = uvicorn.Config(app, host=host or DEFAULT_HOST, port=port_v, access_log=False, log_level="warning",
                            server_header=False)
    server = (server_factory or uvicorn.Server)(config)
    server.run()
    return "listener: stopped"
