"""W3318 (AP-19, P17.18; merged round G22) - THE A2UI VALIDATOR (the server's; packages/ui/src/catalogue.ts is the client's,
both read the one rules file, agentic_core/interop/a2ui/rules.json, and integration_tests/test_g22_a2ui.py replays one
parity fixture through both).

    validate(payload) -> {"ok", "refusals": [{"code", "at", "why"}], "nodes", "schema"}

A surface is a dict {version, surfaceId, root, components, dataModel} (the A2UI 1.0 adjacency list: each component an
object {id, component, children?, ...props}; a prop is a literal or, where the catalogue allows, a binding {"path":
"/a/b"} into the data model). Accepted only when, every one of them:
  - the version is one the compatibility register accepts for A2UI (0.9, 0.9.1, 1.0) and no top-level key is unknown;
  - every component is in the catalogue (an unknown one is refused, never drawn as a plain box) and every prop is one
    its entry names, of its type; a prop the rules forbid by name (html, style, href, src, position, overlay, modal,
    full screen, label ...) or by shape (on*, data-*, aria-*) is refused as such;
  - the tree is a tree: one root, each child named once, nothing unreachable, no cycle; nodes at most 500, depth at
    most 12, children of one node at most 100;
  - every string, literal or read through a binding from the data model (the COMPOSED result), is at most 4 KB and
    carries no markup, no script or data address, no outside address, no event-handler string and no style expression
    (read after NFKC with format characters taken out, so a zero-width or full-width disguise is read as what it is);
  - the data model is at most 256 KB as JSON;
  - an image names an id of the rules' image list (its file is this origin's own): never an address, never bound;
  - a button names an action id of the registry (its label is the registry's, drawn by the page, never the payload's);
  - and the trusted-surface guard (trusted.py) finds no action of a trusted kind and no approval vocabulary.

THE VENDORED SCHEMA (A2UI 1.0, eleven files, FU-2868, vendored whole at the Owner's sitting G, 23 Dec 2026; the leg
G97, FU-2909: schema.py): with the release whole, every
surface is also checked against the release's own message schema, and one it refuses is refused with the code `schema`.
While the files are pending (the Owner vendors them at a sitting) `schema` says so: the platform's OWN surfaces stand on
the catalogue rules above, which are narrower than the schema; an OUTSIDE party's (`outside`, remote.py) is REFUSED,
since nothing from outside is drawn on half its checks. A release the register refuses (a file missing or changed)
refuses both.

`outside` is what an arrival carries besides the surface: {"messages": the messages as they came, "acts": the acting
actions an outside surface may name (act.py)}. The platform's own surfaces name none: an acting id is unmapped there.

Nothing here renders, fetches, executes or reaches a model; it reads a payload and answers."""
from __future__ import annotations

import json
import math
import pathlib
import re
import unicodedata
from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

RULES_PATH = pathlib.Path(__file__).resolve().parent / "rules.json"


@lru_cache(maxsize=1)
def rules() -> Dict[str, Any]:
    return json.loads(RULES_PATH.read_bytes().decode("utf-8"))


def _rx(spec: Dict[str, Any]) -> "re.Pattern[str]":
    #  review 1 (G22): a case-blind pattern folds ASCII letters only, as JavaScript's i flag without u does (Python's
    #  Unicode folding read a dotless i as an i, which the page did not); the u flag is JavaScript's alone
    return re.compile(spec["pattern"], (re.IGNORECASE | re.ASCII) if "i" in spec.get("flags", "") else 0)


@lru_cache(maxsize=1)
def _compiled() -> Dict[str, Any]:
    r = rules()
    return {
        "patterns": {k: re.compile(v) for k, v in r["patterns"].items()},
        "text": [(s["code"], _rx(s), s["why"]) for s in r["text_refusals"]],
        "forbidden_shapes": [re.compile(p) for p in r["forbidden_prop_patterns"]],
    }


def readable(text: str) -> str:
    """A string as the checks read it: NFKC, with every format character (Unicode Cf: zero-width and bidirectional
    marks among them) taken out. The same steps as catalogue.ts's readable()."""
    s = unicodedata.normalize("NFKC", text)
    return "".join(ch for ch in s if unicodedata.category(ch) != "Cf")


def utf8_len(text: str) -> int:
    #  review 1 (G22): a lone surrogate (JSON's "\\ud800" reads as one) is counted as the page counts it, three bytes,
    #  never raised on: a model's answer that carried one made the validator fail with a server error
    return len(text.encode("utf-8", "surrogatepass"))


def is_number(v: Any) -> bool:
    """A JSON number the page reads alike: not a bool, and finite (NaN, Infinity and an integer past a double's range
    are refused, as the page's Number.isFinite refuses them; review 1 of G22)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return False
    try:
        return math.isfinite(float(v))
    except OverflowError:
        return False


def text_refusal(text: str) -> Optional[Tuple[str, str]]:
    """(code, why) for the first text rule a string breaks, else None."""
    lim = rules()["limits"]["string_bytes"]
    if utf8_len(text) > lim:
        return "limit_string", f"a string is at most {lim} bytes"
    seen = readable(text)
    for code, rx, why in _compiled()["text"]:
        if rx.search(seen):
            return code, why
    return None


def is_binding(v: Any) -> bool:
    return isinstance(v, dict) and set(v) == {"path"} and isinstance(v.get("path"), str)


def resolve(data_model: Any, path: str) -> Tuple[bool, Any]:
    """(found, value) for a JSON-pointer-like path (/a/b; list indexes as digits)."""
    cur = data_model
    for part in path.strip("/").split("/"):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        else:
            return False, None
    return True, cur


def json_size(v: Any) -> int:
    s = json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    #  a lone surrogate is written by the page's JSON.stringify as its six-character escape (review 1 of G22)
    return utf8_len(s) + 3 * sum(1 for ch in s if "\ud800" <= ch <= "\udfff")


def forbidden_name(name: str) -> bool:
    low = name.lower()
    return low in rules()["forbidden_prop_names"] or any(rx.search(low) for rx in _compiled()["forbidden_shapes"])


class _Out:
    def __init__(self, acts: Any = ()) -> None:
        self.refusals: List[Dict[str, str]] = []
        self.acts = tuple(acts)                                 # G97: an outside arrival's acting ids, else none

    def no(self, code: str, at: str, why: str) -> None:
        self.refusals.append({"code": code, "at": at, "why": why})


def _check_text(out: _Out, at: str, value: Any) -> None:
    if not isinstance(value, str):
        out.no("bad_value", at, "a text prop is a string")
        return
    bad = text_refusal(value)
    if bad:
        out.no(bad[0], at, bad[1])


def composed_texts(payload: Dict[str, Any]) -> List[Tuple[str, str]]:
    """(where, text) of every string the surface would draw, bindings read from its data model: what the guard reads."""
    r = rules()
    dm = payload.get("dataModel") if isinstance(payload.get("dataModel"), dict) else {}
    out: List[Tuple[str, str]] = []
    nodes = payload.get("components")
    for node in nodes if isinstance(nodes, list) else []:
        if not isinstance(node, dict) or not isinstance(node.get("component"), str):
            continue
        spec = r["components"].get(node["component"]) or {}
        for name, ps in (spec.get("props") or {}).items():
            if name not in node:
                continue
            v = node[name]
            at = f"{node.get('id')}.{name}"
            if ps["type"] == "text":
                if is_binding(v):
                    found, v = resolve(dm, v["path"])
                    v = v if found else None
                if is_number(v):
                    v = str(v)
                if isinstance(v, str):
                    out.append((at, v))
            elif ps["type"] == "options" and isinstance(v, list):
                out += [(f"{at}[{i}]", o) for i, o in enumerate(v) if isinstance(o, str)]
            elif ps["type"] == "series_binding" and is_binding(v):
                found, series = resolve(dm, v["path"])
                if found and isinstance(series, list):
                    out += [(f"{at}[{i}].label", p.get("label")) for i, p in enumerate(series)
                            if isinstance(p, dict) and isinstance(p.get("label"), str)]
    return out


def _check_prop(out: _Out, node: Dict[str, Any], name: str, ps: Dict[str, Any], dm: Dict[str, Any]) -> None:
    r = rules()
    pats = _compiled()["patterns"]
    v = node[name]
    at = f"{node.get('id')}.{name}"
    t = ps["type"]
    if is_binding(v) and t not in ("series_binding",):
        if not ps.get("bindable"):
            out.no("binding", at, "this prop is never bound to the data model (an address, an id or an action never is)")
            return
        if not pats["path"].fullmatch(v["path"]):
            out.no("binding", at, "a binding is a path into the data model")
            return
        found, val = resolve(dm, v["path"])
        if not found:
            out.no("binding", at, "a binding names a path the data model does not hold")
            return
        if not (isinstance(val, str) or is_number(val)):
            out.no("binding", at, "a bound text reads a string or a number")
            return
        _check_text(out, at, str(val))
        return
    if t == "text":
        _check_text(out, at, v)
    elif t == "enum":
        if not isinstance(v, str) or v not in ps["values"]:
            out.no("bad_value", at, "not one of the prop's values")
    elif t == "bool":
        if not isinstance(v, bool):
            out.no("bad_value", at, "a true or false prop")
    elif t == "field_name":
        if not isinstance(v, str) or not pats["field_name"].fullmatch(v):
            out.no("bad_value", at, "a field name is lower-case letters, digits and _")
    elif t == "image_id":
        if not isinstance(v, str) or not pats["data_id"].fullmatch(v) or v not in r["images"]:
            out.no("image", at, "an image is named by an id of the rules' image list, never by an address")
    elif t == "action_id":
        if not isinstance(v, str) or (v not in r["actions"] and v not in out.acts):
            out.no("action_unmapped", at, "a button names an action the registry maps; this one maps to nothing")
    elif t == "options":
        if not isinstance(v, list) or not v or len(v) > r["limits"]["options"]:
            out.no("bad_value", at, f"options are a list of 1 to {r['limits']['options']} strings")
        else:
            for i, o in enumerate(v):
                _check_text(out, f"{at}[{i}]", o)
    elif t == "series_binding":
        if not is_binding(v) or not pats["path"].fullmatch(v["path"]):
            out.no("binding", at, "a chart's series is a binding into the data model")
            return
        found, series = resolve(dm, v["path"])
        if not found or not isinstance(series, list) or len(series) > r["limits"]["series"]:
            out.no("bad_value", at, f"a chart's series is a list of at most {r['limits']['series']} points")
            return
        for i, p in enumerate(series):
            if not (isinstance(p, dict) and set(p) == {"label", "value"} and isinstance(p["label"], str)
                    and is_number(p["value"])):
                out.no("bad_value", f"{at}[{i}]", "a point is {label, value}")
                continue
            _check_text(out, f"{at}[{i}].label", p["label"])
    else:                                               # a type the rules name and this reader does not know
        out.no("bad_value", at, "a prop type this validator does not read is refused")


def validate(payload: Any, *, guard: bool = True, outside: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The verdict on one surface (see the module). `guard` False skips the trusted-surface guard (its own tests)."""
    r = rules()
    lim = r["limits"]
    pats = _compiled()["patterns"]
    out = _Out((outside or {}).get("acts") or ())
    res: Dict[str, Any] = {"ok": False, "refusals": out.refusals, "nodes": 0, "schema": schema_leg()}
    if not isinstance(payload, dict):
        out.no("shape", "", "a surface is an object")
        return res
    for k in payload:
        if k not in r["top_keys"]:
            out.no("forbidden_prop" if forbidden_name(str(k)) else "unknown_key", str(k), "not a key of a surface")
    if payload.get("version") not in r["a2ui_versions"]:
        out.no("version", "version", "not an A2UI version the compatibility register accepts")
    sid = payload.get("surfaceId")
    if sid is not None and not (isinstance(sid, str) and pats["surface_id"].fullmatch(sid)):
        out.no("bad_value", "surfaceId", "a surface id is a short plain id")
    dm = payload.get("dataModel", {})
    if not isinstance(dm, dict):
        out.no("shape", "dataModel", "the data model is an object")
        dm = {}
    elif json_size(dm) > lim["data_model_bytes"]:
        out.no("limit_data_model", "dataModel", f"the data model is at most {lim['data_model_bytes']} bytes")
    nodes = payload.get("components")
    if not isinstance(nodes, list) or not nodes:
        out.no("shape", "components", "components is a non-empty list")
        return _done(res, out)
    res["nodes"] = len(nodes)
    if len(nodes) > lim["nodes"]:
        out.no("limit_nodes", "components", f"a surface has at most {lim['nodes']} components")
        return _done(res, out)
    by_id: Dict[str, Dict[str, Any]] = {}
    for i, node in enumerate(nodes):
        if not isinstance(node, dict):
            out.no("shape", f"components[{i}]", "a component is an object")
            continue
        nid = node.get("id")
        if not isinstance(nid, str) or not pats["id"].fullmatch(nid):
            out.no("bad_value", f"components[{i}].id", "a component id is a short plain id")
            continue
        if nid in by_id:
            out.no("duplicate_id", nid, "two components have one id")
            continue
        by_id[nid] = node
        name = node.get("component")
        spec = r["components"].get(name) if isinstance(name, str) else None
        if spec is None:
            out.no("unknown_component", nid, "not a component of the catalogue: it is refused, never drawn as a box")
            continue
        for key in node:
            if key in r["node_keys"]:
                continue
            if forbidden_name(str(key)):
                out.no("forbidden_prop", f"{nid}.{key}", "this prop is never accepted (markup, style, an address, an "
                                                          "overlay or position, a label or a handler)")
            elif key not in spec["props"]:
                out.no("unknown_prop", f"{nid}.{key}", f"{name} takes no such prop")
        for pname, ps in spec["props"].items():
            if pname in node:
                _check_prop(out, node, pname, ps, dm)
            elif ps.get("required"):
                out.no("missing_prop", f"{nid}.{pname}", f"{name} needs {pname}")
        kids = node.get("children")
        if kids is not None:
            if not spec["children"]:
                out.no("children", nid, f"{name} holds no children")
            elif not isinstance(kids, list) or not all(isinstance(k, str) for k in kids):
                out.no("children", nid, "children is a list of component ids")
            elif len(kids) > lim["children"]:
                out.no("limit_children", nid, f"a component holds at most {lim['children']} children")
    _check_tree(out, payload.get("root"), by_id)
    if guard and not out.refusals:
        from agentic_core.interop.a2ui import trusted
        out.refusals.extend(trusted.guard(payload, out.acts))
    _check_schema(out, res, payload, outside)
    return _done(res, out)


def _check_schema(out: _Out, res: Dict[str, Any], payload: Dict[str, Any], outside: Optional[Dict[str, Any]]) -> None:
    """G97 (FU-2909) - the vendored-schema leg (see the module and schema.py). A surface the rules already refused is
    not written as messages: it is refused either way."""
    from agentic_core.interop.a2ui import schema
    if out.refusals:
        return
    got = schema.check(outside["messages"] if outside is not None else schema.messages_of(payload))
    res["schema"]["surface_checked"] = bool(got["checked"])
    if got["refusal"] and (outside is not None or got["state"] != "pending"):
        out.no("schema", "", got["refusal"])


def _spec_of(node: Dict[str, Any]) -> Dict[str, Any]:
    """A node's catalogue entry, or {} (a component named by a list or an object is no entry, never a server error:
    review 1 of G22)."""
    name = node.get("component")
    return (rules()["components"].get(name) or {}) if isinstance(name, str) else {}


def _check_tree(out: _Out, root: Any, by_id: Dict[str, Dict[str, Any]]) -> None:
    r = rules()
    if not isinstance(root, str) or root not in by_id:
        out.no("root", "root", "the root names a component of the surface")
        return
    parent: Dict[str, str] = {}
    for nid, node in by_id.items():
        for k in node.get("children") or [] if isinstance(node.get("children"), list) else []:
            if not isinstance(k, str):
                continue
            if k not in by_id:
                out.no("missing_child", nid, "a child names no component of the surface")
            elif k in parent or k == root:
                out.no("tree", k, "a component has one parent, and the root none")
            else:
                parent[k] = nid
                want = _spec_of(by_id[k]).get("parent_components")
                if want and by_id[nid].get("component") not in want:
                    out.no("tree", k, f"{by_id[k].get('component')} sits only in {', '.join(want)}")
                allowed = _spec_of(by_id[nid]).get("child_components")
                if allowed and by_id[k].get("component") not in allowed:
                    out.no("tree", k, f"{by_id[nid].get('component')} holds only {', '.join(allowed)}")
    for nid, node in by_id.items():
        want = _spec_of(node).get("parent_components")
        if want and nid not in parent:
            out.no("tree", nid, f"{node.get('component')} sits only in {', '.join(want)}")
    #  depth and reachability, iteratively (a cycle never reached from the root is unreachable, and said so)
    seen = {root: 1}
    stack = [root]
    deepest = 1
    while stack:
        nid = stack.pop()
        for k in by_id[nid].get("children") or [] if isinstance(by_id[nid].get("children"), list) else []:
            if isinstance(k, str) and k in by_id and parent.get(k) == nid and k not in seen:
                seen[k] = seen[nid] + 1
                deepest = max(deepest, seen[k])
                stack.append(k)
    if deepest > r["limits"]["depth"]:
        out.no("limit_depth", "root", f"a surface is at most {r['limits']['depth']} deep")
    for nid in by_id:
        if nid not in seen:
            out.no("unreachable", nid, "a component the root does not reach (or a cycle) is refused")


def _done(res: Dict[str, Any], out: _Out) -> Dict[str, Any]:
    cap = rules()["limits"]["refusals_said"]
    res["refusals"] = out.refusals[:cap]
    res["refusal_count"] = len(out.refusals)
    res["ok"] = not out.refusals
    return res


def update_data_model(payload: Dict[str, Any], data_model: Any) -> Dict[str, Any]:
    """A data-model update: the surface with its new data model, validated whole again with the trusted-surface guard
    over the COMPOSED result (a value that makes a surface approval-like is refused like a literal)."""
    new = dict(payload) if isinstance(payload, dict) else {}
    new["dataModel"] = data_model
    return {"surface": new, "verdict": validate(new)}


def schema_leg(root: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """The vendored A2UI schema's state, read from the compatibility register (versions.release_state): whole (every
    file of the release vendored and its sha256 the register's), pending (the Owner's sitting vendors it) or refused.
    The release's state is not this surface's: `surface_checked` is False here, and only validate()'s own schema leg
    (schema.py, G97, FU-2909) sets it True, once every message of the surface was read against the whole release."""
    try:
        from agentic_core.interop import versions as V
        state = dict(V.release_state("A2UI", root))
    except Exception as exc:                                    # noqa: BLE001 - not read is said, never passed
        state = {"state": "unread", "why": type(exc).__name__}
    state.update(surface_checked=False, surface_leg="FU-2909")
    return state
