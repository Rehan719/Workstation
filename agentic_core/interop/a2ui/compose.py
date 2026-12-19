"""W3319 (AP-20, P17.19; merged round G22) - A2UI COMPOSITION: the deterministic cascade.

    await compose(request, user) -> {"source", "surface" | None, "link" | None, "verdict", "band", "generated",
                                     "label", "said", "direction"}

THE CASCADE, the first that answers:
  1. an existing page - an intent a page of the platform already serves is answered by a link to it (`source: page`);
     nothing is drawn in its place;
  2. a template - a reviewed file of templates/*.json naming the intent (`source: template`);
  3. generation (AP-21, generate.py) - only when the request asks for it and no template fits; on the local model
     only, through the AI gateway; refused on the pages and for the people it never serves (`source: generated`).
     A model that was asked and whose answer failed the rules after its one repair (or was refused) leads straight
     to the static fallback; a generation refused before any call goes on to the composition;
  4. a composition - catalogue components put together from the page's context (`source: composition`): a heading and
     a line in the platform's own words for the person's realm and role, and the registry's buttons to the ordinary
     pages that role can open. CONTEXT NEVER WIDENS WHAT A PERSON MAY SEE: a composition reads no record and draws no
     data, only fixed words and links to pages, and every page it links checks its own access as before;
  5. the static fallback - the page's own sentence, drawn by the page outside any A2UI tree (`source: fallback`).
Every surface the cascade hands out is validated, with the trusted-surface guard, before it is handed out (the
client validates again before it draws); a surface that fails falls to the next step, and in the end to the fallback.
No A2UI is composed on a trusted page (trusted.py): the fallback is answered there.

THE CONTEXT: the page the surface sits on, the intent (an id of INTENTS), the realm and the role (the person's own,
read by the server, never the request's), the appearance (light or dark: drawn by the design tokens, D02) and the
direction (ltr or rtl: the page-drawn frame's dir, D05). An intent the platform does not know is composed as an
overview. Nothing here reaches a model except through generate.py."""
from __future__ import annotations

import json
import pathlib
from functools import lru_cache
from typing import Any, Dict, List, Optional

from agentic_core.interop.a2ui import trusted
from agentic_core.interop.a2ui.validate import rules, validate

TEMPLATES = pathlib.Path(__file__).resolve().parent / "templates"
DIRECTIONS = ("ltr", "rtl")
APPEARANCES = ("light", "dark")
#  the intents the platform knows: each answered by a page, a template, or composed (title in the platform's words)
INTENTS: Dict[str, Dict[str, Any]] = {
    "projects": {"title": "Projects", "page": "/projects"},
    "messages": {"title": "Messages", "page": "/messages"},
    "notifications": {"title": "Notifications", "page": "/notifications"},
    "start_here": {"title": "Where to begin"},
    "help": {"title": "Help"},
    "week_glance": {"title": "Your week"},
    "overview": {"title": "Overview"},
}
#  the realms' names as the platform says them; a realm not listed is "Your workstation"
REALMS = {"personal": "Your own space", "business": "Your business", "education": "Learning",
          "enterprise": "Your organisation"}
#  the ordinary pages a composition may link, by the role that may open them (a page checks its own access too)
COMPOSE_ACTIONS: Dict[str, List[str]] = {
    "member": ["open.my_work", "open.projects", "open.messages", "open.support"],
    "admin": ["open.my_work", "open.projects", "open.notifications", "open.settings", "open.support"],
}


@lru_cache(maxsize=1)
def templates() -> Dict[str, Dict[str, Any]]:
    """Every reviewed template, by intent (each file read whole; an unreadable one is not served)."""
    out: Dict[str, Dict[str, Any]] = {}
    for p in sorted(TEMPLATES.glob("*.json")):
        try:
            t = json.loads(p.read_bytes().decode("utf-8"))
        except (OSError, UnicodeDecodeError, ValueError):
            continue
        for intent in t.get("intents") or []:
            out.setdefault(intent, {**t, "file": p.name})
    return out


def _context(asked: Dict[str, Any], user: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """The context the cascade reads: the request's page, intent, appearance and direction; the realm and role the
    server reads for the person (a request's own claim of a role or realm is not read)."""
    intent = asked.get("intent") if asked.get("intent") in INTENTS else "overview"
    role = "admin" if isinstance(user, dict) and user.get("role") == "admin" else "member"
    realm = (user or {}).get("realm") if isinstance(user, dict) else None
    page = asked.get("page") if isinstance(asked.get("page"), str) and len(asked["page"]) <= 200 else "/"
    return {"page": page, "intent": intent, "role": role, "realm": realm if realm in REALMS else None,
            "appearance": asked.get("appearance") if asked.get("appearance") in APPEARANCES else "light",
            "direction": asked.get("direction") if asked.get("direction") in DIRECTIONS else "ltr",
            "entity": asked.get("entity") if isinstance(asked.get("entity"), str) else None}


def composition(ctx: Dict[str, Any]) -> Dict[str, Any]:
    """Step 4: a surface of catalogue components from the context's fixed words and the role's ordinary pages."""
    title = INTENTS.get(ctx["intent"], INTENTS["overview"])["title"]
    realm = REALMS.get(ctx.get("realm") or "", "Your workstation")
    acts = [a for a in COMPOSE_ACTIONS.get(ctx["role"], COMPOSE_ACTIONS["member"])
            if trusted.action_refusal(a) is None]
    buttons = [{"id": f"b{i}", "component": "Button", "action": a, "variant": "primary" if i == 0 else "secondary"}
               for i, a in enumerate(acts)]
    return {"version": "1.0", "surfaceId": f"composed-{ctx['intent']}".replace("_", "-"), "root": "col",
            "components": [
                {"id": "col", "component": "Column", "gap": "medium", "children": ["head", "lead", "row"]},
                {"id": "head", "component": "Heading", "level": "2", "text": title},
                {"id": "lead", "component": "Text", "tone": "secondary",
                 "text": f"{realm}: the pages below are the ones most used from here."},
                {"id": "row", "component": "Row", "gap": "small", "children": [b["id"] for b in buttons]},
                *buttons],
            "dataModel": {}}


def _answer(source: str, ctx: Dict[str, Any], *, surface: Any = None, link: Optional[str] = None,
            verdict: Optional[Dict[str, Any]] = None, said: Optional[str] = None, **extra: Any) -> Dict[str, Any]:
    gen = rules()["generation"]
    return {"source": source, "surface": surface, "link": link, "verdict": verdict,
            "band": gen["band"], "generated": source == "generated",
            "label": gen["label"] if source == "generated" else None,
            "said": said, "direction": ctx["direction"], "appearance": ctx["appearance"], **extra}


def fallback(ctx: Dict[str, Any], why: str, **extra: Any) -> Dict[str, Any]:
    return _answer("fallback", ctx, said=rules()["fallback"]["said"], why=why, **extra)


async def compose(asked: Dict[str, Any], user: Optional[Dict[str, Any]] = None, *,
                  generate: bool = False) -> Dict[str, Any]:
    """The cascade (see the module)."""
    ctx = _context(asked if isinstance(asked, dict) else {}, user)
    if trusted.is_trusted_page(ctx["page"]):
        return fallback(ctx, "no A2UI surface is drawn on a trusted page")
    spec = INTENTS[ctx["intent"]]
    if spec.get("page"):
        return _answer("page", ctx, link=spec["page"])
    tried: List[Dict[str, Any]] = []
    t = templates().get(ctx["intent"])
    if t is not None:
        v = validate(t["surface"])
        if v["ok"]:
            return _answer("template", ctx, surface=t["surface"], verdict=v, template=t["file"])
        tried.append({"source": "template", "refusals": v["refusals"][:5]})
    else:
        gen: Dict[str, Any] = {}
        if generate:
            from agentic_core.interop.a2ui import generate as G
            gen = await G.generate(ctx, user)
            if gen.get("ok"):
                return _answer("generated", ctx, surface=gen["surface"], verdict=gen["verdict"],
                               repaired=gen.get("repaired", False), served_by=gen.get("served_by"))
            tried.append({"source": "generated", "why": gen.get("refused") or gen.get("why"),
                          "called": gen.get("called", False)})
            if gen.get("called"):                       # a model's answer that failed: the static fallback, never
                return fallback(ctx, "the proposed surface did not pass the rules after its one repair, or was "
                                     "refused", tried=tried)                    # another surface in its place

    surface = composition(ctx)
    v = validate(surface)
    if v["ok"]:
        return _answer("composition", ctx, surface=surface, verdict=v, tried=tried)
    tried.append({"source": "composition", "refusals": v["refusals"][:5]})
    return fallback(ctx, "no step of the cascade gave a surface that passed the rules", tried=tried)


def accessibility_evidence() -> Dict[str, Any]:
    """W3319: what the automated legs give evidence for, per WCAG 2.2 AA criterion, and what needs a person. The
    contrast leg's numbers are scripts/contrast_census.py's A2UI leg (docs/CONTRAST_CENSUS.json "a2ui"); the keyboard,
    focus, RTL and target-size legs are A2UISurface.test.tsx's, each run over every catalogue component."""
    return {
        "evidence_for": {
            "1.3.1 Info and relationships": "each component is drawn by its semantic element (heading, list, button, "
                                            "label bound to its field, tablist and tabpanel)",
            "1.3.2 Meaningful sequence": "the reading order is the tree's order; nothing is positioned",
            "1.4.3 Contrast (minimum)": "every text pair each component draws, both themes (the contrast census)",
            "1.4.11 Non-text contrast": "the focus ring and an input's edge on each surface, both themes",
            "2.1.1 Keyboard": "every interactive component is a native control or keyboard-operable (tabs: arrows)",
            "2.4.3 Focus order": "no positive tabindex; focus follows the tree's order",
            "2.4.7 Focus visible": "every interactive component draws the focus ring token",
            "2.5.8 Target size (minimum)": "every interactive component is at least 24 by 24 CSS pixels by its classes",
            "4.1.2 Name, role, value": "each control's name is its registry label or its caption",
        },
        "not_assessed": {
            "1.1.1 Non-text content": "whether an image's alt text describes it is a person's judgment",
            "2.4.6 Headings and labels": "whether a heading describes its section is a person's judgment",
            "3.1.2 Language of parts": "a generated string's language is not detected",
        },
        "said": ("evidence for the WCAG 2.2 AA criteria named under evidence_for, from automated legs over every "
                 "catalogue component; not a certification, and no conformance is claimed beyond this evidence"),
    }
