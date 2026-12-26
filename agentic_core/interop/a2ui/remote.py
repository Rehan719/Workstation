"""G97 (FU-2789; AP-22, P17.21) - AN OUTSIDE PARTY'S A2UI, FROM A2A OR MCP: HOSTILE UNTIL IT PASSES THE SAME CHECKS.

from_a2a(message) reads the A2UI an A2A peer put in a task's message (the parts whose media type is an A2UI one);
from_mcp(result) reads the A2UI an admitted MCP tool answered (perimeter.call's shaped answer: one text, JSON). Both give
arrivals: {"ok", "source", "refusals", "sandbox", "actions", "said"}. No other way in exists.

THE SAME VALIDATOR AND GUARD. An arrival is the published messages (createSurface, updateDataModel, updateComponents).
assemble() writes them into the one surface shape validate.py reads, dropping nothing silently: an unknown message, an
unknown member, another catalogue, a request to send the person's data back (sendDataModel) are refused. Then
validate.validate() reads the composed result with the trusted-surface guard, as it reads the platform's own, and the
messages as they came against the vendored schema. WHILE THAT SCHEMA IS NOT VENDORED EVERY ARRIVAL IS REFUSED (schema).

THE SANDBOX (MCP-D01's page, agentic_core/mcp/apps.py: a fixed template, a policy of default-src 'none', no script).
A surface that passes is drawn HERE as inert HTML, every string escaped, under a band that stays in sight and says whose
words they are, and handed to the page as text for an iframe
whose `sandbox` attribute is EMPTY (SANDBOX): no script, no form, no top navigation, and an origin of its own, so it
has no access to the page's session: no cookie, no storage, no token, no parent document. The page is made from the
surface alone: nothing of the person, the session or the task is in it. Fields are drawn disabled and buttons as words;
the live buttons are the PAGE'S OWN, outside the frame, from `actions` (registry ids and labels only).

SWITCHES: an A2A arrival exists only behind A2A_LISTEN (the listener), and is read only while it is "true"; an MCP one
only while MCP_APPS is "true". Both off; the Owner's. A refusal names its code and the rule's own words, never the
sender's text. Nothing here connects, stores, executes or reaches a model."""
from __future__ import annotations

import html
import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

from agentic_core.interop.a2ui import schema
from agentic_core.interop.a2ui.validate import composed_texts, is_binding, resolve, rules, validate

#  the media types an A2UI part may carry: written from the published description, confirmed when the release is read
MIMES = ("application/json+a2ui", "application/a2ui+json")
KINDS = ("createSurface", "updateDataModel", "updateComponents")
#  every member a message may carry; anything else is refused, never ignored
MEMBERS = {"createSurface": ("surfaceId", "catalogId"), "updateDataModel": ("surfaceId", "path", "value"),
           "updateComponents": ("surfaceId", "components")}
MOST_MESSAGES = 32
SANDBOX = ""                                    # the iframe's sandbox attribute: no token is ever added
A2A_SWITCH = "A2A_LISTEN"
#  review of G168: characters of all the words a view would draw. Every place that reads one long value is checked
#  and drawn anew, so a message of 60 KB held the one server for minutes; past this nothing of it is checked
MOST_WORDS = 64 * 1024
#  review of G168: the marks that turn letters round (overrides, embeddings, isolates). The checks read a text with them
#  taken out, and the frame would draw it turned: "evorppa" read by a person as the word the guard refuses
TURNS = re.compile("[\u202a-\u202e\u2066-\u2069]")
BAND = "Words from an outside party, not this platform's"
SAID = "Sent by an outside party, checked by this platform's rules. It is not the platform's own view."


class Malformed(ValueError):
    """The messages are not a surface: a code and a fixed sentence."""

    def __init__(self, code: str, why: str) -> None:
        super().__init__(why)
        self.code = code


def _set_at(model: Any, path: str, value: Any) -> Any:
    """The data model with `value` at `path` ("/" or "" is the whole of it); objects only, never into a list."""
    parts = [p for p in path.split("/") if p]
    if not parts:
        return value
    if not isinstance(model, dict):
        raise Malformed("shape", "a data-model update names a path into an object")
    out = dict(model)
    out[parts[0]] = _set_at(out.get(parts[0], {}), "/".join(parts[1:]), value) if parts[1:] else value
    return out


def assemble(messages: Any) -> Dict[str, Any]:
    """The one surface these messages compose, in validate.py's shape; Malformed when they are not one surface."""
    if not isinstance(messages, list) or not 1 <= len(messages) <= MOST_MESSAGES:
        raise Malformed("shape", f"an arrival is 1 to {MOST_MESSAGES} A2UI messages")
    ver, sid, model = None, None, {}
    comps: Dict[str, Any] = {}
    for n, m in enumerate(messages):
        kinds = [k for k in m if k != "version"] if isinstance(m, dict) else []
        if len(kinds) != 1 or kinds[0] not in KINDS or not isinstance(m[kinds[0]], dict):
            raise Malformed("unknown_message", "a message is a version and one of " + ", ".join(KINDS))
        kind, body = kinds[0], m[kinds[0]]
        if set(body) - set(MEMBERS[kind]):
            raise Malformed("unknown_key", f"{kind} carries a member this platform does not take")
        v = m.get("version")
        if not isinstance(v, str) or not v or (ver is not None and v != ver):   # G93 landing: "1.0", as published
            raise Malformed("version", "every message names one A2UI version")
        if (kind == "createSurface") != (n == 0) or (n and body.get("surfaceId") != sid):
            raise Malformed("shape", "an arrival creates one surface first, and every later message is that surface's")
        ver = v
        if kind == "createSurface":
            sid = body.get("surfaceId")
            if not isinstance(sid, str):
                raise Malformed("shape", "a surface has an id")
            if body.get("catalogId") != schema.CATALOGUE_ID:
                raise Malformed("catalogue", "the surface is made for another catalogue; only this platform's is drawn")
        elif kind == "updateDataModel":
            path = body.get("path", "/")
            if not isinstance(path, str) or "value" not in body or path.count("/") > 9:
                raise Malformed("shape", "a data-model update is a path and a value")
            model = _set_at(model, path, body["value"])
        else:
            if not isinstance(body.get("components"), list):
                raise Malformed("shape", "updateComponents carries a list")
            seen = set()
            for i, c in enumerate(body["components"]):
                cid = c.get("id") if isinstance(c, dict) else None
                if not isinstance(cid, str) or cid in seen:     # twice in one message: refused, never the last one kept
                    raise Malformed("duplicate_id", "each component of a message has an id of its own")
                seen.add(cid)
                comps[cid] = c
    return {"version": ver or "", "surfaceId": sid, "root": schema.ROOT_ID, "components": list(comps.values()),
            "dataModel": model}


# ── the sandbox's page: inert, from the surface alone ─────────────────────────────────────────────────────────────
def _said(v: Any, model: Any) -> str:
    if is_binding(v):
        found, v = resolve(model, v["path"])
        v = v if found else ""
    return html.escape(str(v), quote=True) if isinstance(v, (str, int, float)) and not isinstance(v, bool) else ""


def _draw(nid: str, by_id: Dict[str, Any], model: Any, label: Any) -> str:
    n = by_id[nid]
    c = n["component"]
    kids = [_draw(k, by_id, model, label) for k in n.get("children") or []]
    inner = "".join(kids)

    def t(prop: str) -> str:
        return _said(n.get(prop, ""), model)
    if c == "Text":
        return f"<p>{t('text')}</p>"
    if c == "Heading":
        level = n.get("level") or "3"
        return f"<h{level}>{t('text')}</h{level}>"
    if c == "Image":
        return f"<p>[{t('alt')}]</p>"                           # the sandbox loads nothing, this origin's files included
    if c == "List":
        tag = "ol" if n.get("ordered") else "ul"
        return f"<{tag}>" + "".join(f"<li>{k}</li>" for k in kids) + f"</{tag}>"
    if c in ("Card", "Tab"):
        return "<section>" + (f"<h4>{t('title')}</h4>" if "title" in n else "") + inner + "</section>"
    if c in ("Row", "Column", "Tabs"):
        return f"<div>{inner}</div>"
    if c == "Button":
        return f"<p><b>{html.escape(label(n['action']))}</b> (the button is below this frame) {t('hint')}</p>"
    if c == "TextField":
        return f"<p><label>{t('caption')} <input disabled value=\"{t('value')}\"></label></p>"
    if c == "CheckBox":
        return f"<p><label><input type=\"checkbox\" disabled{' checked' if n.get('checked') else ''}> {t('caption')}</label></p>"
    if c == "Select":
        return (f"<p><label>{t('caption')} <select disabled>"
                + "".join(f"<option>{html.escape(o)}</option>" for o in n["options"]) + "</select></label></p>")
    if c == "DateField":
        return f"<p><label>{t('caption')} <input type=\"date\" disabled></label></p>"
    if c == "Divider":
        return "<hr>"
    if c == "Chart":
        _found, series = resolve(model, n["series"]["path"])
        rows = "".join(f"<tr><th scope=\"row\">{html.escape(p['label'])}</th><td>{html.escape(str(p['value']))}</td></tr>"
                       for p in series)
        return f"<table><caption>{t('title')}</caption>{rows}</table>"
    raise Malformed("unknown_component", "a component the sandbox does not draw")


def page(surface: Dict[str, Any], label: Any) -> str:
    """The sandbox's whole page for a VALIDATED surface: escaped text in fixed elements under MCP-D01's policy."""
    from agentic_core.mcp.apps import CSP
    by_id = {n["id"]: n for n in surface["components"]}
    body = _draw(surface["root"], by_id, surface["dataModel"], label)
    return ("<!doctype html><html><head><meta charset=\"utf-8\">"
            f"<meta http-equiv=\"Content-Security-Policy\" content=\"{CSP}\"><title>An outside view</title>"
            "<style>:root{color-scheme:light dark}body{font:14px system-ui,sans-serif;margin:16px;"
            "background:Canvas;color:CanvasText;overflow-wrap:anywhere}ul,ol{padding-inline-start:16px}li li ul,li li ol{padding-inline-start:4px}"
            "input,select{max-width:100%}#band{position:sticky;top:0;z-index:1;margin:-16px -16px 16px;padding:6px 16px;"
            f"background:Canvas;border-bottom:2px solid;font-weight:700}}</style></head><body><p id=\"band\">{html.escape(BAND)}</p>"
            f"<main>{body}</main></body></html>")


# ── the two ways in ───────────────────────────────────────────────────────────────────────────────────────────────
def _refused(source: str, code: str, why: str) -> Dict[str, Any]:
    return {"ok": False, "source": source, "refusals": [{"code": code, "why": why}], "sandbox": None, "actions": [],
            "said": rules()["fallback"]["said"]}


def _words(surface: Dict[str, Any]) -> int:
    """How many characters the surface would draw, before anything of it is checked (one not read here is validate's to
    refuse)."""
    try:
        return sum(len(text) for _at, text in composed_texts(surface))
    except (ValueError, TypeError):
        return 0


def arrival(messages: Any, source: str) -> Dict[str, Any]:
    """One arrival, checked and drawn, or refused (see the module). An A2A arrival may name act.py's acting actions;
    an MCP one none (a protocol delegation is never an MCP call's authority)."""
    from agentic_core.interop.a2ui import act, trusted
    acts = act.names() if source == "a2a" else ()
    try:
        surface = assemble(messages)
        if _words(surface) > MOST_WORDS:
            return _refused(source, "limit_words", f"a view draws at most {MOST_WORDS} characters of words")
        verdict = validate(surface, outside={"messages": messages, "acts": acts})
        if not verdict["ok"]:
            return {**_refused(source, "", ""), "refusals": [{"code": r["code"], "why": r["why"]}
                                                             for r in verdict["refusals"]]}
        if any(TURNS.search(text) for _at, text in composed_texts(surface)):
            return _refused(source, "direction", "a mark that turns letters round is never taken from outside")

        def label(a: str) -> str:
            return act.ACTS[a]["label"] if a in acts else rules()["actions"][a]["label"]
        drawn = page(surface, label)
    except Malformed as e:
        return _refused(source, e.code, str(e))
    except RecursionError:
        return _refused(source, "limit_depth", "the surface is nested too deeply")
    actions: List[Dict[str, Any]] = []
    for n in surface["components"]:
        if n["component"] == "Button" and all(a["action"] != n["action"] for a in actions):
            a = n["action"]
            actions.append({"action": a, "label": label(a), "acts": a in acts,
                            "page": None if a in acts else trusted.resolve_action(a)["page"]})
    return {"ok": True, "source": source, "refusals": [], "actions": actions, "said": SAID,
            "sandbox": {"html": drawn, "attribute": SANDBOX}}


def a2ui_messages(message: Any) -> Optional[List[Any]]:
    """The A2UI messages an A2A message carries, in order, or None when no part of it is A2UI. A part said to be A2UI
    whose content is not data is kept as it is, so the checks refuse it (never passed over)."""
    out: List[Any] = []
    found = False
    for p in (message or {}).get("parts") or []:
        kind = p.get("mediaType") or (p.get("metadata") or {}).get("mimeType")
        if not isinstance(kind, str) or kind.lower() not in MIMES:
            continue
        found = True
        data = p.get("data")
        out += data if isinstance(data, list) else [data]
    return out if found else None


def from_a2a(message: Any) -> Optional[Dict[str, Any]]:
    """The arrival in an A2A message (normalised by a2a/types.py), or None when it carries no A2UI."""
    if os.environ.get(A2A_SWITCH) != "true":
        return _refused("a2a", "off", f"{A2A_SWITCH} is not \"true\"; the Owner sets it")
    got = a2ui_messages(message)
    return None if got is None else arrival(got, "a2a")


def from_mcp(result: Any) -> Dict[str, Any]:
    """The arrival in an MCP tool's answer, as perimeter.call shaped it (so the call was admitted and its server's
    tools were the pinned ones): one text, read by the bounded JSON reader. Only while MCP Apps is on."""
    from agentic_core.interop.a2a import types as T
    from agentic_core.mcp import apps, perimeter
    if not apps.enabled():
        return _refused("mcp", "off", f"{apps.SWITCH} is not \"true\"; the Owner sets it")
    texts = result.get("texts") if isinstance(result, dict) else None
    if not isinstance(result, dict) or result.get("untrusted") != perimeter.UNTRUSTED or \
            result.get("outcome") != "answered" or not isinstance(texts, list) or len(texts) != 1:
        return _refused("mcp", "shape", "an MCP arrival is the one text an admitted tool answered")
    try:
        got = T.loads(texts[0].encode("utf-8", "surrogatepass"))
    except T.Invalid as e:
        return _refused("mcp", "shape", str(e))
    return arrival(got if isinstance(got, list) else [got], "mcp")
