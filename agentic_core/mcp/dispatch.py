"""W2902 (MCP-A02, P14.2) - THE DISPATCH: which method is served at which protocol revision, and nothing else.

TWO REVISIONS, NO SILENT DOWNGRADE:
  * 2026-07-28 (MODERN) is served stateless: every request names its revision in its own params._meta
    ("io.modelcontextprotocol/protocolVersion") with its client capabilities beside it, and `server/discover` says
    what is served. A request naming any other revision gets the fixed error -32022, whose data lists the revisions
    served (written here, never the requested one: an error echoes only the id).
  * 2025-11-25 (LEGACY) is the `initialize` handshake, kept for the official SDK's reference client only (the
    Owner's conformance recording, scripts/mcp_conformance.py; S10). The client's `clientInfo` is self-asserted: it
    is NEVER READ, so it can select nothing, least of all a permission; the revision alone selects the path. An
    initialize naming any other revision gets the same fixed error. No other revision is negotiated.
METHODS served: server/discover (modern), initialize and notifications/initialized (legacy), ping (legacy: the
2026-07-28 revision has none), tools/list, tools/call, resources/list, resources/read, notifications/cancelled.
EVERYTHING ELSE IS -32601, sampling, roots, logging, elicitation, completion, subscriptions, prompts and tasks among
them; an unknown notification is dropped silently (wire.Session counts it against the flood limits).

THE SURFACE (what the tools and resources are) is not this file's. serve --reference serves the synthetic reference
surface below (one tool that adds two integers, one fixed text resource; no platform data, no person's words), which
is what the Owner's recording drives. The platform's own read-only surface is MCP-A03's, held until the Owner's dated
row (docs/PERMITTED_USE.json mcp_host_owner_machine, admission false); serve without --reference refuses to start.
Nothing here listens on a port, connects outward, launches a process or reaches a model.

Run: python -m agentic_core.mcp.dispatch serve --reference   (stdin and stdout only; logging to stderr)"""
from __future__ import annotations

import sys
from typing import Any, Callable, Dict, List, Optional

from agentic_core.mcp import wire

MODERN = "2026-07-28"
LEGACY = "2025-11-25"
META_VERSION = "io.modelcontextprotocol/protocolVersion"
META_CAPABILITIES = "io.modelcontextprotocol/clientCapabilities"
META_SERVER_INFO = "io.modelcontextprotocol/serverInfo"
SERVER_INFO = {"name": "workstation", "version": "P14.2"}
CAPABILITIES = {"tools": {}, "resources": {}}

MODERN_METHODS = ("server/discover", "tools/list", "tools/call", "resources/list", "resources/read")
LEGACY_METHODS = ("initialize", "ping", "tools/list", "tools/call", "resources/list", "resources/read")
SERVED_NOTIFICATIONS = ("notifications/cancelled", "notifications/initialized")
#  named so a reader sees they were decided, not forgotten: each answers -32601 like any other unserved method
REFUSED_METHODS = ("sampling/createMessage", "roots/list", "logging/setLevel", "elicitation/create",
                   "completion/complete", "subscriptions/listen", "resources/subscribe", "resources/unsubscribe",
                   "resources/templates/list", "prompts/list", "prompts/get", "tasks/get", "tasks/list",
                   "tasks/cancel", "tasks/result")
REFUSAL_LINE = ("mcp: refused: only the synthetic reference surface is served here (serve --reference); the "
                "platform's own surface is MCP-A03's and is held until the Owner's dated row")


class Unknown(LookupError):
    """A tool or resource the surface does not have (answered by a fixed error, the name never echoed)."""


class BadArguments(ValueError):
    """Arguments a tool does not take (answered -32602, fixed)."""


class ReferenceSurface:
    """The synthetic reference surface: one tool and one resource, neither touching anything of the platform's."""
    CACHE_SCOPE = "public"           # its text is fixed and the same for everyone
    TOOL = {"name": "reference_add",
            "description": "Adds two integers (a synthetic reference tool: it reads and keeps nothing).",
            "inputSchema": {"type": "object",
                            "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}},
                            "required": ["a", "b"], "additionalProperties": False}}
    RESOURCE = {"uri": "reference://workstation/about", "name": "about", "mimeType": "text/plain",
                "description": "A synthetic reference resource."}
    TEXT = "A synthetic reference resource: it holds no platform data and no person's words."

    def tools(self) -> List[Dict[str, Any]]:
        return [dict(self.TOOL)]

    def call(self, name: str, arguments: Dict[str, Any], cancelled: Callable[[], bool]) -> str:
        if name != self.TOOL["name"]:
            raise Unknown(name)
        if set(arguments) != {"a", "b"} or not all(wire.valid_id(arguments[k]) and isinstance(arguments[k], int)
                                                   for k in ("a", "b")):
            raise BadArguments("a and b, two safe integers")
        return str(arguments["a"] + arguments["b"])

    def resources(self) -> List[Dict[str, Any]]:
        return [dict(self.RESOURCE)]

    def read(self, uri: str) -> List[Dict[str, Any]]:
        if uri != self.RESOURCE["uri"]:
            raise Unknown(uri)
        return [{"uri": self.RESOURCE["uri"], "mimeType": "text/plain", "text": self.TEXT}]


class Dispatcher:
    """The methods over one session. handle() returns the reply frame; it never writes."""

    def __init__(self, surface: Any):
        self.surface = surface
        self.legacy = False            # set by a 2025-11-25 initialize

    # which revision ------------------------------------------------------------------------------------------------
    def _version(self, f: wire.Frame) -> Any:
        """MODERN or LEGACY, or the error frame to answer with."""
        params = f.params or {}
        meta = params.get("_meta")
        if isinstance(meta, dict) and META_VERSION in meta:
            if meta[META_VERSION] != MODERN:
                return wire.error_with(f.id, "unsupported_version", {"supported": [MODERN]})
            if not isinstance(meta.get(META_CAPABILITIES), dict):
                return wire.error(f.id, "invalid_params")
            return MODERN
        if f.method == "initialize" or self.legacy:
            return LEGACY
        return wire.error(f.id, "version_missing")

    def _complete(self, version: str, body: Dict[str, Any], cacheable: bool = True) -> Dict[str, Any]:
        if version == MODERN:
            body["resultType"] = "complete"
            if cacheable:
                #  G166 (FU-3051): "public" says any cache may hand the answer to anyone, so only a surface that says so
                #  itself is public (review 1: a surface that said nothing was); a grant's records are private
                body["cacheScope"] = getattr(self.surface, "CACHE_SCOPE", "private")
                body["ttlMs"] = 0
        return body

    # the methods -----------------------------------------------------------------------------------------------------
    def handle(self, f: wire.Frame, cancelled: Callable[[], bool]) -> Optional[Dict[str, Any]]:
        if f.method not in MODERN_METHODS and f.method not in LEGACY_METHODS:
            return wire.error(f.id, "method_not_found")
        version = self._version(f)
        if isinstance(version, dict):
            return version
        served = MODERN_METHODS if version == MODERN else LEGACY_METHODS
        if f.method not in served:
            return wire.error(f.id, "method_not_found")
        p = dict(f.params or {})
        p.pop("_meta", None)
        m = f.method
        if m == "initialize":
            return self._initialize(f, p)
        if m == "ping":
            return wire.result(f.id, {})
        if m == "server/discover":
            return wire.result(f.id, {"supportedVersions": [MODERN], "capabilities": CAPABILITIES,
                                      "cacheScope": "public", "ttlMs": 0, "resultType": "complete",
                                      "_meta": {META_SERVER_INFO: dict(SERVER_INFO)}})
        if m in ("tools/list", "resources/list"):
            if "cursor" in p:
                return wire.error(f.id, "invalid_cursor")
            key = "tools" if m == "tools/list" else "resources"
            items = self.surface.tools() if key == "tools" else self.surface.resources()
            return wire.result(f.id, self._complete(version, {key: items}))
        if m == "tools/call":
            name, args = p.get("name"), p.get("arguments", {})
            if not isinstance(name, str) or not isinstance(args, dict):
                return wire.error(f.id, "invalid_params")
            try:
                text = self.surface.call(name, args, cancelled)
            except Unknown:
                return wire.error(f.id, "unknown_tool")
            except BadArguments:
                return wire.error(f.id, "invalid_params")
            #  G190 (FU-3610) - words of distress or danger in what the tool was given: the platform's help is the first
            #  thing in the answer, for the person behind the program that called it (agentic_core/help_first.py)
            from agentic_core import help_first
            said = help_first.beside_text(args)[0]
            return wire.result(f.id, self._complete(version, {"content": [
                *([{"type": "text", "text": said}] if said else []), {"type": "text", "text": text}],
                                                              "isError": False}, cacheable=False))
        if m == "resources/read":
            uri = p.get("uri")
            if not isinstance(uri, str):
                return wire.error(f.id, "invalid_params")
            try:
                contents = self.surface.read(uri)
            except Unknown:
                return wire.error(f.id, "unknown_resource")
            return wire.result(f.id, self._complete(version, {"contents": contents}))
        return wire.error(f.id, "method_not_found")          # not reached: every served method is above

    def _initialize(self, f: wire.Frame, p: Dict[str, Any]) -> Dict[str, Any]:
        if self.legacy:
            return wire.error(f.id, "invalid_request")
        if not (isinstance(p.get("protocolVersion"), str) and isinstance(p.get("capabilities"), dict)
                and isinstance(p.get("clientInfo"), dict)):
            return wire.error(f.id, "invalid_params")
        if p["protocolVersion"] != LEGACY:
            return wire.error_with(f.id, "unsupported_version", {"supported": [LEGACY, MODERN]})
        self.legacy = True            # clientInfo is never read: the revision alone chose this path
        return wire.result(f.id, {"protocolVersion": LEGACY, "capabilities": CAPABILITIES,
                                  "serverInfo": dict(SERVER_INFO)})

    def notify(self, f: wire.Frame, session: wire.Session) -> None:
        if f.method == "notifications/cancelled":
            rid = (f.params or {}).get("requestId")
            session.cancel(rid)
        #  notifications/initialized needs nothing; any other notification is dropped, unrecorded


def session(reader: Any, writer: wire.FrameWriter, surface: Any, limits: Optional[wire.Limits] = None,
            stderr: Any = None) -> wire.Session:
    d = Dispatcher(surface)
    return wire.Session(reader, writer, d.handle, d.notify, limits=limits, stderr=stderr)


def main(argv: Optional[List[str]] = None, surface_factory: Optional[Callable[[], Any]] = None) -> int:
    """serve: stdout is guarded FIRST (wire.guard_stdout), before the surface or anything else is imported; then one
    session over stdin and the guarded stdout until the end of input or a limit."""
    frames = wire.guard_stdout()
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] == ["serve"]:
        args = args[1:]
    if surface_factory is None:
        if args != ["--reference"]:
            sys.stderr.write(REFUSAL_LINE + "\n")
            return 2
        surface_factory = ReferenceSurface
    surface = surface_factory()
    return session(sys.stdin.buffer, wire.FrameWriter(frames), surface).run()


if __name__ == "__main__":
    sys.exit(main())
