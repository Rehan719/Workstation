"""W2913 (MCP-D01, P14.12; merged round G23) - MCP APPS, BUILT AND OFF: the protocol's interactive views (a ui://
resource of the type text/html;profile=mcp-app) served by the platform's read-only stdio surface (server.py) only
while MCP_APPS is exactly "true". MCP_APPS is OFF by default and a protected setting (docs/PROTECTED_PATHS.json
settings, and among contain.SWITCHES, so no contained process ever receives it); switching it on is the Owner's act.

AN APP SERVES ONLY THE TWO METADATA CLASSES (platform_metadata, entity_metadata: agentic_core/ai/data_class.py). Each
app in APPS names its class and the ONE projection it draws (the same read the grant already reaches, through the
surface's own route and grant check, so an app never reaches further than a read would). registry() refuses the whole
table if any app names another class or a projection outside its class's list, so a person's records, a kept class
(religion, care, children's education, a legal matter) or a plan's text has no app. The page is a fixed template:
the projection's screened JSON embedded as text (every "<" escaped), a content security policy of default-src 'none'
(no script, no fetch, no frame, no form), and nothing a model wrote. Nothing here listens, connects or reaches a
model; the surface is the stdio server only."""
from __future__ import annotations

import html
import json
import os
from typing import Any, Dict, List

SWITCH = "MCP_APPS"
MIME = "text/html;profile=mcp-app"
CLASSES = ("platform_metadata", "entity_metadata")
#  the projections each class may draw (server.py's projection words)
PROJECTIONS = {"platform_metadata": ("resources.list",), "entity_metadata": ("entity.overview", "entity.cascades")}
APPS: Dict[str, Dict[str, Any]] = {
    "platform_resources": {"uri": "ui://workstation/platform/resources", "data_class": "platform_metadata",
                           "projection": "resources.list", "title": "The platform's resources"},
    "entity_overview": {"uri": "ui://workstation/entity/overview", "data_class": "entity_metadata",
                        "projection": "entity.overview", "title": "The granted entity's overview"},
}
CSP = "default-src 'none'; style-src 'unsafe-inline'"


class Malformed(ValueError):
    pass


def enabled() -> bool:
    """MCP_APPS exactly "true" (anything else, and absent, is off)."""
    return os.environ.get(SWITCH) == "true"


def registry() -> Dict[str, Dict[str, Any]]:
    """The apps, checked whole: Malformed if any names a class other than the two metadata classes, or a projection
    outside its class's list, or a URI not under ui://workstation/."""
    for aid, a in APPS.items():
        if a.get("data_class") not in CLASSES:
            raise Malformed(f"the app {aid} names the class {a.get('data_class')!r}: an app serves only "
                            f"{' and '.join(CLASSES)}")
        if a.get("projection") not in PROJECTIONS[a["data_class"]]:
            raise Malformed(f"the app {aid} draws {a.get('projection')!r}, which its class does not hold")
        if not str(a.get("uri") or "").startswith("ui://workstation/"):
            raise Malformed(f"the app {aid}'s URI is not under ui://workstation/")
    return dict(APPS)


def by_uri(uri: Any) -> Dict[str, Any]:
    """The app at this URI (checked), or KeyError."""
    for a in registry().values():
        if a["uri"] == uri:
            return a
    raise KeyError("no app")


def resources(allowed: List[str]) -> List[Dict[str, Any]]:
    """The apps a surface lists: none unless MCP_APPS is on; then each whose projection the grant reaches."""
    if not enabled():
        return []
    return [{"uri": a["uri"], "name": a["title"], "mimeType": MIME,
             "description": f"An interactive view of {a['data_class'].replace('_', ' ')} (read-only)."}
            for a in registry().values() if a["projection"] in allowed]


def page(app: Dict[str, Any], screened_json: str) -> str:
    """The fixed page: the screened projection as escaped text, no script, a policy that loads nothing."""
    body = html.escape(str(screened_json)).replace("&lt;", "\\u003c")
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            f"<meta http-equiv=\"Content-Security-Policy\" content=\"{CSP}\">"
            f"<title>{html.escape(app['title'])}</title>"
            "<style>:root{color-scheme:light dark}body{font:14px system-ui,sans-serif;margin:16px;"
            "background:Canvas;color:CanvasText}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style></head>"
            f"<body><h1>{html.escape(app['title'])}</h1><p>{html.escape(app['data_class'].replace('_', ' '))}, "
            f"read-only</p><pre>{body}</pre></body></html>")

