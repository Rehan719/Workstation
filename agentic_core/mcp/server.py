"""W2903 (MCP-A03, P14.3, P14.4) - THE PLATFORM'S READ-ONLY SURFACE over the stdio protocol core (wire.py, dispatch.py).

It is served only by `python -m agentic_core.mcp serve --grant <id>` (agentic_core/mcp/__main__.py), which starts
only when stdin is not a terminal, the Owner's dated decision admits the PERMITTED_USE row mcp_host_owner_machine
(admission is false: so today it never starts), a current grant names this process's sign-in mode and data root.

SCOPES: a grant's scope is the platform or one entity (agentic_core/mcp/grants.py). Person scope is not offered.
  platform: workstation://platform/resources, .../resources/<id>/contract, .../resources/<id>/availability,
            workstation://platform/plan/status, and the tool compositions_propose
  entity:   workstation://entity/<vsb_id>/overview and .../cascades for THE GRANT'S ENTITY ONLY, plus the platform's
            non-excluded resources, contracts and availability
EVERY READ, IN THIS ORDER (S1): the URI is parsed WITHOUT percent-decoding into path segments (a "%" refuses), each
segment checked against its pattern (an entity id ^vsb-[0-9a-f]{10}$ and EQUAL to the grant's entity; a resource id
^[a-z0-9_]{1,64}$ and not excluded) BEFORE any store is opened; then the grant is re-checked (grants.call_allowed:
is_owner or the administrator role, never may()); then the projection is built and screened. Anything that fails -
another entity's id, a person's run, an excluded resource, a traversal ("..", "%2e%2e"), a random id, a grant no
longer good - raises dispatch.Unknown, which the dispatcher answers with ONE fixed error carrying only the request's
id: byte-identical whatever was asked, so nothing says whether it exists.

READ-ONLY: nothing here writes, saves a composition, runs a resource, listens, connects or reaches a model."""
from __future__ import annotations

import re
from typing import Any, Callable, Dict, List, Optional, Tuple

from agentic_core.mcp import dispatch, grants, projections

SCHEME = "workstation://"
ENTITY_ID = re.compile(r"^vsb-[0-9a-f]{10}\Z")
RESOURCE_ID = re.compile(r"^[a-z0-9_]{1,64}\Z")
SEGMENT = re.compile(r"^[a-z0-9_-]{1,64}\Z")
PROPOSE = {"name": "compositions_propose",
           "description": ("Proposes the smallest set of the platform's available resources covering stated "
                           "requirement words; it saves and runs nothing."),
           "inputSchema": {"type": "object",
                           "properties": {"requirements": {"type": "array", "minItems": 1,
                                                           "maxItems": projections.MAX_REQUIREMENTS,
                                                           "items": {"type": "string", "minLength": 1,
                                                                     "maxLength": projections.MAX_REQUIREMENT_CHARS}}},
                           "required": ["requirements"], "additionalProperties": False}}


def segments(uri: Any) -> Optional[List[str]]:
    """The URI's path segments, or None: no percent-decoding (a "%" refuses), no empty or dot segment, nothing but
    [a-z0-9_-] in a segment, the one scheme and host form."""
    if not isinstance(uri, str) or not uri.startswith(SCHEME) or "%" in uri or len(uri) > 256:
        return None
    parts = uri[len(SCHEME):].split("/")
    if not all(SEGMENT.match(p) for p in parts):
        return None
    return parts


class PlatformSurface:
    """The surface dispatch.Dispatcher serves for one grant."""

    def __init__(self, grant: Dict[str, Any]):
        kind, vid = grants.parse_scope(grant.get("scope"))
        self.grant = dict(grant)
        self.kind, self.vsb_id = kind, vid
        self.allowed = set(grant.get("projections") or [])

    # what may be asked ------------------------------------------------------------------------------------------------
    def _route(self, uri: Any) -> Tuple[str, Optional[str]]:
        """(projection, argument) for a URI in this grant's scope, checked before any store; else Unknown."""
        p = segments(uri)
        if p is None:
            raise dispatch.Unknown("uri")
        if p[0] == "platform":
            if p[1:] == ["resources"]:
                return "resources.list", None
            if len(p) == 4 and p[1] == "resources" and RESOURCE_ID.match(p[2]) and p[3] in ("contract",
                                                                                               "availability"):
                if not projections.resource_known(p[2]):
                    raise dispatch.Unknown("uri")
                return f"resources.{p[3]}", p[2]
            if p[1:] == ["plan", "status"] and self.kind == grants.PLATFORM:
                return "plan.status", None
            raise dispatch.Unknown("uri")
        if p[0] == "entity" and len(p) == 3 and ENTITY_ID.match(p[1]) and self.kind == "entity" \
                and p[1] == self.vsb_id and p[2] in ("overview", "cascades"):
            return f"entity.{p[2]}", p[1]
        raise dispatch.Unknown("uri")

    def _checked(self, projection: str) -> None:
        if projection not in self.allowed or not grants.call_allowed(self.grant):
            raise dispatch.Unknown("scope")

    # the surface --------------------------------------------------------------------------------------------------------
    def _good(self) -> bool:
        """review 2 of G03 - the lists too: a grant no longer good (revoked, expired, its entity gone or no longer its
        account's) lists nothing, as every read and call then answers unknown."""
        return grants.call_allowed(self.grant)

    def tools(self) -> List[Dict[str, Any]]:
        return [dict(PROPOSE)] if "compositions.propose" in self.allowed and self._good() else []

    def call(self, name: str, arguments: Dict[str, Any], cancelled: Callable[[], bool]) -> str:
        if name != PROPOSE["name"] or "compositions.propose" not in self.allowed:
            raise dispatch.Unknown("tool")
        self._checked("compositions.propose")               # the grant first: a grant no longer good is unknown
        if set(arguments) != {"requirements"}:
            raise dispatch.BadArguments("requirements")
        try:
            return projections.screen(projections.compositions_propose(arguments["requirements"]))
        except ValueError:
            raise dispatch.BadArguments("requirements") from None
        except projections.Withheld:
            return projections.WITHHELD

    def resources(self) -> List[Dict[str, Any]]:
        if not self._good():
            return []
        out = [{"uri": f"{SCHEME}platform/resources", "name": "resources", "mimeType": "application/json",
                "description": "The platform's resources an MCP surface may list, with their classes."}]
        if self.kind == grants.PLATFORM and "plan.status" in self.allowed:
            out.append({"uri": f"{SCHEME}platform/plan/status", "name": "plan status",
                        "mimeType": "application/json",
                        "description": "The delivery plan's item ids and done states; no title."})
        if self.kind == "entity":
            for part in ("overview", "cascades"):
                out.append({"uri": f"{SCHEME}entity/{self.vsb_id}/{part}", "name": f"entity {part}",
                            "mimeType": "application/json",
                            "description": f"The granted entity's {part} (entity metadata)."})
        return out

    def read(self, uri: str) -> List[Dict[str, Any]]:
        projection, arg = self._route(uri)                  # ids first: nothing is opened before this
        self._checked(projection)
        try:
            if projection == "resources.list":
                body = projections.resources_list()
            elif projection == "resources.contract":
                body = projections.resource_contract(str(arg))
            elif projection == "resources.availability":
                body = projections.resource_availability(str(arg))
            elif projection == "plan.status":
                body = projections.plan_status()
            elif projection == "entity.overview":
                ent = grants._entity(str(arg))
                if ent is None:
                    raise dispatch.Unknown("uri")
                body = projections.entity_overview(ent)
            elif projection == "entity.cascades":
                body = projections.entity_cascades(str(arg))
            else:
                raise dispatch.Unknown("uri")
            text = projections.screen(body)
        except projections.Withheld:
            text = projections.WITHHELD
        return [{"uri": uri, "mimeType": "application/json", "text": text}]
