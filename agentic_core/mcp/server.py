"""W2903 (MCP-A03, P14.3, P14.4) - THE PLATFORM'S READ-ONLY SURFACE over the stdio protocol core (wire.py, dispatch.py).

It is served only by `python -m agentic_core.mcp serve --grant <id>` (agentic_core/mcp/__main__.py), which starts
only when stdin is not a terminal, the Owner's dated decision admits the PERMITTED_USE row mcp_host_owner_machine
(admission is false: so today it never starts), a current grant names this process's sign-in mode and data root.

SCOPES: a grant's scope is the platform, one entity, or one person's own records (agentic_core/mcp/grants.py).
  platform: workstation://platform/resources, .../resources/<id>/contract, .../resources/<id>/availability,
            workstation://platform/plan/status, and the tool compositions_propose
  entity:   workstation://entity/<vsb_id>/overview and .../cascades for THE GRANT'S ENTITY ONLY, plus the platform's
            non-excluded resources, contracts and availability; and (W2912, MCP-C01) workstation://agreed/<provider>/
            overview or cascades, ONLY while an agreement opening exactly that provider to this entity stands
            (federation.allows: both owners decided, depth one, not transitive, no cycle, not expired or revoked)
  person:   (W2917, MCP-B04) workstation://person/entities and workstation://person/grants, and
            workstation://entity/<vsb_id>/overview and .../cascades for an entity THE GRANT'S PERSON OWNS NOW
            (grants.person_owns at every read: never may(), never another owner's), plus the platform's resources
EVERY READ, IN THIS ORDER (S1): the URI is parsed WITHOUT percent-decoding into path segments (a "%" refuses), each
segment checked against its pattern (an entity id ^vsb-[0-9a-f]{10}$ and EQUAL to the grant's entity; a resource id
^[a-z0-9_]{1,64}$ and not excluded) BEFORE any store is opened; then the grant is re-checked (grants.call_allowed:
is_owner or the administrator role, never may()); then the projection is built and screened. Anything that fails -
another entity's id, a person's run, an excluded resource, a traversal ("..", "%2e%2e"), a random id, a grant no
longer good, another owner's entity under a person scope, a provider no agreement opens - raises dispatch.Unknown, which the dispatcher answers with ONE fixed error carrying only the request's
id: byte-identical whatever was asked, so nothing says whether it exists.

READ-ONLY: nothing here writes, saves a composition, runs a resource, listens, connects or reaches a model."""
from __future__ import annotations

import re
from typing import Any, Callable, Dict, List, Optional, Tuple

from agentic_core.mcp import dispatch, grants, projections

SCHEME = "workstation://"
APP_SCHEME = "ui://"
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
    CACHE_SCOPE = "private"          # G166 (FU-3051): each answer is one grant's own, never another's cache's

    def __init__(self, grant: Dict[str, Any]):
        kind, vid = grants.parse_scope(grant.get("scope"))
        self.grant = dict(grant)
        self.kind, self.vsb_id = kind, vid
        self.allowed = set(grant.get("projections") or [])

    # what may be asked ------------------------------------------------------------------------------------------------
    def _route(self, uri: Any) -> Tuple[str, Optional[str]]:
        """(projection, argument) for a URI in this grant's scope, checked before any store; else Unknown."""
        #  W2913 (MCP-D01, merged round G23) - an App's ui:// URI, only while MCP_APPS is on: it draws ONE projection of
        #  the two metadata classes (apps.registry), routed and checked exactly as that read would be
        if isinstance(uri, str) and uri.startswith(APP_SCHEME):
            from agentic_core.mcp import apps
            if not apps.enabled():
                raise dispatch.Unknown("uri")
            try:
                app = apps.by_uri(uri)
            except KeyError:
                raise dispatch.Unknown("uri") from None
            if app["projection"] == "resources.list":
                return "app:resources.list", None
            if self.kind == "entity" and app["projection"].startswith("entity."):
                return "app:" + app["projection"], self.vsb_id
            raise dispatch.Unknown("uri")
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
        if p[0] == "entity" and len(p) == 3 and ENTITY_ID.match(p[1]) and self.kind == "entity" \
                and p[1] == self.vsb_id and p[2] == "migration":
            return "migration.status", p[1]
        #  W2917 - a person scope names the entity in the URI; whether the person owns it is read after the grant
        if p[0] == "entity" and len(p) == 3 and ENTITY_ID.match(p[1]) and self.kind == grants.PERSON \
                and p[2] in ("overview", "cascades"):
            return f"entity.{p[2]}", p[1]
        if p[0] == "person" and len(p) == 2 and self.kind == grants.PERSON and p[1] in ("entities", "grants"):
            return f"person.{p[1]}", None
        #  W2912 - another entity's reads, through an agreement only (checked after the grant: _checked)
        if p[0] == "agreed" and len(p) == 3 and ENTITY_ID.match(p[1]) and self.kind == "entity" \
                and p[1] != self.vsb_id and p[2] in ("overview", "cascades"):
            return f"agreed.{p[2]}", p[1]
        raise dispatch.Unknown("uri")

    def _checked(self, projection: str, arg: Optional[str] = None) -> None:
        """The grant re-checked at this call; then, for a person scope's entity, the person's ownership now, and for an
        agreed read, the agreement now. Anything short of it is the one unknown answer."""
        if projection.startswith("agreed."):
            if "entity." + projection.split(".", 1)[1] not in self.allowed or not grants.call_allowed(self.grant):
                raise dispatch.Unknown("scope")
            from agentic_core.mcp import federation
            if not federation.allows(self.vsb_id, arg, "entity." + projection.split(".", 1)[1]):
                raise dispatch.Unknown("scope")
            return
        if projection not in self.allowed or not grants.call_allowed(self.grant):
            raise dispatch.Unknown("scope")
        if self.kind == grants.PERSON and projection.startswith("entity.") \
                and not grants.person_owns(self.grant, arg):
            raise dispatch.Unknown("scope")

    # the surface --------------------------------------------------------------------------------------------------------
    def _good(self) -> bool:
        """review 2 of G03 - the lists too: a grant no longer good (revoked, expired, its entity gone or no longer its
        account's) lists nothing, as every read and call then answers unknown."""
        return grants.call_allowed(self.grant)

    def tools(self) -> List[Dict[str, Any]]:
        return [dict(PROPOSE)] if "compositions.propose" in self.allowed and self._good() else []

    # G58 (FU-2871) - every read and call is recorded by its outcome word and ids only (agentic_core/mcp/calls.py)
    def call(self, name: str, arguments: Dict[str, Any], cancelled: Callable[[], bool]) -> str:
        return self._recorded("call", "compositions.propose", lambda: self._call(name, arguments, cancelled))

    def read(self, uri: str) -> List[Dict[str, Any]]:
        seen: List[Optional[str]] = [None]
        return self._recorded("read", seen, lambda: self._read(uri, seen))

    def _recorded(self, operation: str, projection, run):
        """G58 (FU-2871) - the call answered as `run` answers it, then recorded. An UNKNOWN outcome (an id the grant does
        not reach) opens no store at the call (S1: nothing is opened before the ids are checked, and nothing after a
        refusal either): it is counted here and carried by the next entry written (unknown_before)."""
        from agentic_core.mcp import calls
        outcome = "error"
        try:
            out = run()
            text = out if isinstance(out, str) else " ".join(str(x.get("text")) for x in out if isinstance(x, dict))
            outcome = "withheld" if text == projections.WITHHELD else "answered"
            return out
        except dispatch.Unknown:
            outcome = "unknown"
            raise
        except dispatch.BadArguments:
            outcome = "bad arguments"
            raise
        finally:
            word = projection[0] if isinstance(projection, list) else projection
            if outcome == "unknown":
                self._unknown = getattr(self, "_unknown", 0) + 1
            elif calls.record(self.grant.get("id"), operation, word, outcome, getattr(self, "_unknown", 0)):
                self._unknown = 0

    def _call(self, name: str, arguments: Dict[str, Any], cancelled: Callable[[], bool]) -> str:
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
            if "migration.status" in self.allowed:
                out.append({"uri": f"{SCHEME}entity/{self.vsb_id}/migration", "name": "entity migration status",
                            "mimeType": "application/json",
                            "description": "The granted entity's migrations: ids, counts and states."})
            from agentic_core.mcp import federation
            for provider, tools in federation.opened_to(self.vsb_id):
                for t in tools:
                    part = t.split(".", 1)[1]
                    out.append({"uri": f"{SCHEME}agreed/{provider}/{part}", "name": f"agreed {part}",
                                "mimeType": "application/json",
                                "description": f"An agreed entity's {part} (entity metadata), while the agreement "
                                               "stands."})
        from agentic_core.mcp import apps                      # W2913 - none unless MCP_APPS is on
        out += [a for a in apps.resources(sorted(self.allowed))
                if a["uri"].endswith("/platform/resources") or self.kind == "entity"]
        if self.kind == grants.PERSON:
            for part in ("entities", "grants"):
                out.append({"uri": f"{SCHEME}person/{part}", "name": f"person {part}",
                            "mimeType": "application/json",
                            "description": f"The granted person's own {part} (ids and words)."})
        return out

    def _read(self, uri: str, seen: List[Optional[str]]) -> List[Dict[str, Any]]:
        projection, arg = self._route(uri)                  # ids first: nothing is opened before this
        app = projection.startswith("app:")
        if app:
            projection = projection[len("app:"):]
        seen[0] = projection
        self._checked(projection, arg)
        try:
            if projection == "resources.list":
                body = projections.resources_list()
            elif projection == "resources.contract":
                body = projections.resource_contract(str(arg))
            elif projection == "resources.availability":
                body = projections.resource_availability(str(arg))
            elif projection == "plan.status":
                body = projections.plan_status()
            elif projection in ("entity.overview", "agreed.overview"):
                ent = grants._entity(str(arg))
                if ent is None:
                    raise dispatch.Unknown("uri")
                body = projections.entity_overview(ent)
            elif projection in ("entity.cascades", "agreed.cascades"):
                body = projections.entity_cascades(str(arg))
            elif projection == "migration.status":          # W3121 (BM-20): ids, counts and states only
                body = projections.migration_status(str(arg))
            elif projection == "person.entities":
                body = projections.person_entities(self.grant)
            elif projection == "person.grants":
                body = projections.person_grants(self.grant)
            else:
                raise dispatch.Unknown("uri")
            text = projections.screen(body)
        except projections.Withheld:
            text = projections.WITHHELD
        if app:
            from agentic_core.mcp import apps
            return [{"uri": uri, "mimeType": apps.MIME, "text": apps.page(apps.by_uri(uri), text)}]
        return [{"uri": uri, "mimeType": "application/json", "text": text}]
