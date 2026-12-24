"""Merged round G85 (FU-2867, P17.13) - A2A'S a2a.proto READ BY THE STANDARD LIBRARY, AND THE JSON SCHEMA MADE FROM IT.

A2A 1.0.1 publishes its specification as a2a.proto and no JSON schema (found at the Owner's Sitting 1, act 6). The
compatibility register now vendors the proto file itself (by its sha256 at its commit, the Owner's act), and names a
second file, agentic_core/interop/schemas/a2a/1.0.1/a2a_from_proto.json, GENERATED from the vendored proto by this
module (G93's landing, W3425: a2a.json is the published bundle the Owner vendored at sitting G, not made here; FU-2867
compares the two once the proto is vendored): the
named generator the register pins by its sha256 (docs/PROTOCOL_REGISTER.json, derived_from.generator_sha256), whose
output the check reproduces from the vendored proto every time it runs (agentic_core/interop/versions.verify). The
A2A reader (interop/a2a/types.vendored_refusal) reads the vendored published bundle, a2a.json.

  parse(text)            -> {syntax, package, messages: {name: [field]}, enums: {name: [value]}}; ProtoRefused when the
                            text is not a proto3 file this reader can read whole (nothing is guessed)
  json_schema(text)      -> the JSON Schema's bytes (deterministic: one input, one output)

THE MAPPING (proto3's JSON mapping, read conservatively): each message a definition under $defs (a nested message is
named Outer.Inner); each field a property under its lowerCamelCase JSON name; a repeated field an array, a map an
object of its values; int64 and its kin an integer or its decimal string; bytes a string; an enum its value names (or
a number); a oneof's members at most one present; a field marked (google.api.field_behavior) = REQUIRED required. The
well-known types (google.protobuf.*) are their JSON forms; a type from another file this reader cannot see
(google.api.*) is anything. Unknown properties are not refused (a proto3 reader skips unknown fields).

This module reads text only: it imports no protocol library, writes nothing and connects nowhere."""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple

GENERATOR = "agentic_core/interop/proto_schema.py"
RULE = "proto_to_json_schema/1"
MOST = 4 * 1024 * 1024

_TOKEN = re.compile(r'\s+|//[^\n]*|/\*.*?\*/|"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)*\'|[A-Za-z_.][A-Za-z0-9_.]*'
                    r'|-?(?:0[xX][0-9a-fA-F]+|\d+(?:\.\d*)?(?:[eE][+-]?\d+)?)|[{}\[\]()<>=;,:]', re.S)
SCALARS = {
    "double": {"type": "number"}, "float": {"type": "number"},
    "int32": {"type": "integer"}, "sint32": {"type": "integer"}, "sfixed32": {"type": "integer"},
    "uint32": {"type": "integer", "minimum": 0}, "fixed32": {"type": "integer", "minimum": 0},
    "int64": {"type": ["integer", "string"]}, "sint64": {"type": ["integer", "string"]},
    "sfixed64": {"type": ["integer", "string"]}, "uint64": {"type": ["integer", "string"]},
    "fixed64": {"type": ["integer", "string"]},
    "bool": {"type": "boolean"}, "string": {"type": "string"}, "bytes": {"type": "string"},
}
WELL_KNOWN = {
    "google.protobuf.Struct": {"type": "object"}, "google.protobuf.Value": {},
    "google.protobuf.ListValue": {"type": "array"}, "google.protobuf.Timestamp": {"type": "string"},
    "google.protobuf.Duration": {"type": "string"}, "google.protobuf.Any": {"type": "object"},
    "google.protobuf.Empty": {"type": "object"}, "google.protobuf.FieldMask": {"type": "string"},
    "google.protobuf.NullValue": {"type": "null"},
    "google.protobuf.StringValue": {"type": ["string", "null"]},
    "google.protobuf.BytesValue": {"type": ["string", "null"]},
    "google.protobuf.BoolValue": {"type": ["boolean", "null"]},
    "google.protobuf.DoubleValue": {"type": ["number", "null"]},
    "google.protobuf.FloatValue": {"type": ["number", "null"]},
    "google.protobuf.Int32Value": {"type": ["integer", "null"]},
    "google.protobuf.UInt32Value": {"type": ["integer", "null"]},
    "google.protobuf.Int64Value": {"type": ["integer", "string", "null"]},
    "google.protobuf.UInt64Value": {"type": ["integer", "string", "null"]},
}


class ProtoRefused(ValueError):
    """A fixed sentence: the text was not read whole, so nothing is generated."""


def _tokens(text: str) -> List[str]:
    out, i = [], 0
    while i < len(text):
        m = _TOKEN.match(text, i)
        if not m:
            raise ProtoRefused(f"refused: the proto text carries a character this reader does not read (at {i})")
        tok = m.group(0)
        i = m.end()
        if tok.strip() and not tok.startswith(("//", "/*")):
            out.append(tok)
    return out


class _P:
    def __init__(self, toks: List[str]) -> None:
        self.t, self.i = toks, 0

    def peek(self, k: int = 0) -> Optional[str]:
        return self.t[self.i + k] if self.i + k < len(self.t) else None

    def take(self, want: Optional[str] = None) -> str:
        tok = self.peek()
        if tok is None or (want is not None and tok != want):
            raise ProtoRefused(f"refused: the proto text is not read whole (expected {want or 'more'}, found "
                               f"{'the end' if tok is None else 'another token'})")
        self.i += 1
        return tok

    def until(self, end: str) -> List[str]:
        """The tokens up to `end` (taken), brackets kept balanced."""
        got, depth = [], 0
        while True:
            tok = self.take()
            if tok in "([{<" and len(tok) == 1:
                depth += 1
            elif tok in ")]}>" and len(tok) == 1:
                depth -= 1
            if tok == end and depth <= 0:
                return got
            got.append(tok)

    def block(self) -> None:
        self.take("{")
        depth = 1
        while depth:
            tok = self.take()
            depth += {"{": 1, "}": -1}.get(tok, 0)


def _ident(tok: str) -> str:
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", tok or ""):
        raise ProtoRefused("refused: the proto text names something that is not an identifier")
    return tok


def _field(p: _P, label: Optional[str], oneof: Optional[str]) -> Dict[str, Any]:
    if p.peek() == "map":
        p.take("map")
        p.take("<")
        key = p.take()
        p.take(",")
        val = p.take()
        p.take(">")
        typ: Any = ("map", key, val)
    else:
        typ = p.take()
    name = _ident(p.take())
    p.take("=")
    p.take()
    opts = p.until(";")
    required = "google.api.field_behavior" in "".join(opts) and "REQUIRED" in opts
    return {"name": name, "type": typ, "repeated": label == "repeated", "oneof": oneof, "required": required}


def _message(p: _P, prefix: str, out: Dict[str, Any]) -> None:
    name = prefix + _ident(p.take())
    fields: List[Dict[str, Any]] = []
    out["messages"][name] = fields
    p.take("{")
    while p.peek() != "}":
        tok = p.peek()
        if tok == ";":
            p.take()
        elif tok == "message":
            p.take()
            _message(p, name + ".", out)
        elif tok == "enum":
            p.take()
            _enum(p, name + ".", out)
        elif tok in ("option", "reserved", "extensions"):
            p.until(";")
        elif tok == "extend":
            p.take()
            p.take()
            p.block()
        elif tok == "oneof":
            p.take()
            group = _ident(p.take())
            p.take("{")
            while p.peek() != "}":
                if p.peek() == "option":
                    p.until(";")
                elif p.peek() == ";":
                    p.take()
                else:
                    fields.append(_field(p, None, group))
            p.take("}")
        elif tok in ("repeated", "optional", "required"):
            fields.append(_field(p, p.take(), None))
        elif tok is None:
            raise ProtoRefused("refused: a message is not closed")
        else:
            fields.append(_field(p, None, None))
    p.take("}")


def _enum(p: _P, prefix: str, out: Dict[str, Any]) -> None:
    name = prefix + _ident(p.take())
    values: List[str] = []
    out["enums"][name] = values
    p.take("{")
    while p.peek() != "}":
        if p.peek() in ("option", "reserved"):
            p.until(";")
        elif p.peek() == ";":
            p.take()
        else:
            values.append(_ident(p.take()))
            p.take("=")
            p.until(";")
    p.take("}")


def parse(text: Any) -> Dict[str, Any]:
    """The proto file read whole (see the module); ProtoRefused otherwise."""
    if not isinstance(text, str) or len(text.encode("utf-8")) > MOST:
        raise ProtoRefused("refused: a proto file is text of at most 4 MB")
    p = _P(_tokens(text))
    out: Dict[str, Any] = {"syntax": None, "package": "", "messages": {}, "enums": {}}
    while p.peek() is not None:
        tok = p.take()
        if tok == "syntax":
            p.take("=")
            out["syntax"] = p.take().strip("\"'")
            p.take(";")
        elif tok == "package":
            out["package"] = p.take()
            p.take(";")
        elif tok in ("import", "option"):
            p.until(";")
        elif tok == "message":
            _message(p, "", out)
        elif tok == "enum":
            _enum(p, "", out)
        elif tok in ("service", "extend"):
            p.take()
            p.block()
        elif tok == ";":
            continue
        else:
            raise ProtoRefused("refused: the proto text carries a statement this reader does not read")
    if out["syntax"] != "proto3":
        raise ProtoRefused("refused: only a proto3 file (syntax = \"proto3\") is read")
    if not out["messages"]:
        raise ProtoRefused("refused: the proto file defines no message")
    return out


def _camel(name: str) -> str:
    parts = name.split("_")
    return parts[0] + "".join(x[:1].upper() + x[1:] for x in parts[1:])


def _resolve(typ: str, scope: str, model: Dict[str, Any]) -> Tuple[str, Optional[str]]:
    """("message" | "enum" | "well_known" | "outside", the definition's name) for a type named inside `scope`."""
    full = typ.lstrip(".")
    if full in WELL_KNOWN:
        return "well_known", full
    pkg = model["package"]
    if typ.startswith(".") or (pkg and full.startswith(pkg + ".")):
        full = full[len(pkg) + 1:] if pkg and full.startswith(pkg + ".") else full
        cands = [full]
    else:
        parts = scope.split(".") if scope else []
        cands = [".".join(parts[:k] + [full]) for k in range(len(parts), -1, -1)]
    for c in cands:
        if c in model["messages"]:
            return "message", c
        if c in model["enums"]:
            return "enum", c
    return "outside", None


def _schema_of(typ: str, scope: str, model: Dict[str, Any]) -> Dict[str, Any]:
    if typ in SCALARS:
        return dict(SCALARS[typ])
    kind, name = _resolve(typ, scope, model)
    if kind == "well_known":
        return dict(WELL_KNOWN[name])
    if kind == "message":
        return {"$ref": f"#/$defs/{name}"}
    if kind == "enum":
        return {"anyOf": [{"enum": list(model["enums"][name])}, {"type": "integer"}]}
    return {}


def json_schema(text: Any) -> bytes:
    """The JSON Schema's bytes made from the proto text (see the module); ProtoRefused when it is not read whole."""
    model = parse(text)
    defs: Dict[str, Any] = {}
    for msg, fields in model["messages"].items():
        props: Dict[str, Any] = {}
        required: List[str] = []
        groups: Dict[str, List[str]] = {}
        for f in fields:
            key = _camel(f["name"])
            if isinstance(f["type"], tuple):
                sch = {"type": "object", "additionalProperties": _schema_of(f["type"][2], msg, model)}
            else:
                sch = _schema_of(f["type"], msg, model)
                if f["repeated"]:
                    sch = {"type": "array", "items": sch}
            props[key] = sch
            if f["required"]:
                required.append(key)
            if f["oneof"]:
                groups.setdefault(f["oneof"], []).append(key)
        d: Dict[str, Any] = {"type": "object", "properties": props}
        if required:
            d["required"] = required
        pairs = [{"not": {"required": [a, b]}} for g in groups.values() for i, a in enumerate(g) for b in g[i + 1:]]
        if pairs:
            d["allOf"] = pairs
        defs[msg] = d
    for name, values in model["enums"].items():
        defs[name] = {"anyOf": [{"enum": list(values)}, {"type": "integer"}]}
    doc = {"title": f"{model['package'] or 'proto'}: generated from the vendored proto by {GENERATOR} ({RULE})",
           "$defs": defs}
    return (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
