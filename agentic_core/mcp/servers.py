"""W2901 (MCP-A01, P14.1) - docs/MCP_SERVERS.json, READ WHOLE AND STRICTLY: the MCP servers the platform's client may
one day call (MCP-A04), each a row a person appraises. A malformed row refuses the whole file, and then no row is read.

A ROW holds exactly: id, transport ("stdio"), module (an in-tree module name under agentic_core.mcp.ref or
integration_tests.fixtures.mcp_ref, NEVER an argv: the launcher builds the argv, the design's B2), trust_class
(reference or outside), tools, timeouts, caps, credential_ref (an environment variable's NAME, or null; never a value),
publisher, licence and lifecycle. Any other key is refused by name, so an argv, a command, an address or a key's value
has nowhere to go; a text anywhere in the file that is an address (://) or looks like a key's value is refused too.
THE FILE NEVER HOLDS ADMISSION OR TERMS: admission is docs/PERMITTED_USE.json's row only (use_register.mcp_admitted).

A TOOL holds name (^[a-z0-9_]{1,64}$: no dot, no namespace a server chose), input_schema (kept to validate arguments;
model_view() strips its description, title, examples and default keys from anything a model sees) and
pinned_description: the only words about the tool a model may ever see, WRITTEN BY A PERSON AT APPRAISAL (S4b):
{text (1-200 characters, no instruction-like shape: agentic_core/ai/loop_prompt.py instruction_like), written_by (a
person: "the Owner"), written_on (a calendar day)}. A tool not yet appraised (its row's lifecycle "proposed") holds
null; an appraised row with a null one, or one written by anyone but a person, is refused. A server's own description
of its tools is never read.

W2904 and W2905 (MCP-A04, MCP-A05, merged round G10) - a tool also holds what a person pins at appraisal, beside its
description: side_effect_class (S0-S5, the platform's classes, instrument_cell.SIDE_EFFECT_CLASSES: what a call may
change; S4 is refused at every call and S5 never served) and live_digest (the sha256 of the RFC 8785 canonical JSON of
the tool exactly as its server listed it at appraisal: {name, description, inputSchema}). At every launch the client
compares the server's live listing with these names and digests; any difference quarantines the row (lifecycle.py).
Both are null while the row is proposed, and required once it is appraised."""
from __future__ import annotations

import datetime
import json
import pathlib
import re
from typing import Any, Dict, List

ROOT = pathlib.Path(__file__).resolve().parents[2]
SERVERS = ROOT / "docs" / "MCP_SERVERS.json"
ROW_KEYS = ("id", "transport", "module", "trust_class", "tools", "timeouts", "caps", "credential_ref", "publisher",
            "licence", "lifecycle")
TOOL_KEYS = ("name", "input_schema", "pinned_description", "side_effect_class", "live_digest")
SIDE_EFFECTS = ("S0", "S1", "S2", "S3", "S4", "S5")
LIVE_DIGEST = re.compile(r"^[0-9a-f]{64}$")
DESCRIPTION_KEYS = ("text", "written_by", "written_on")
TRANSPORTS = ("stdio",)
TRUST = ("reference", "outside")
LIFECYCLES = ("proposed", "appraised", "retired")
PERSONS = ("the Owner",)
MAX_DESCRIPTION = 200
TOOL_NAME = re.compile(r"^[a-z0-9_]{1,64}$")
ROW_ID = re.compile(r"^[a-z0-9_]{1,64}$")
MODULE = re.compile(r"^(?:agentic_core\.mcp\.ref|integration_tests\.fixtures\.mcp_ref)(?:\.[a-z_][a-z0-9_]*)+$")
CREDENTIAL_NAME = re.compile(r"^[A-Z][A-Z0-9_]{2,63}$")
_CREDENTIAL_SHAPE = re.compile(r"WS_MCP_CREDENTIAL_[A-Z0-9_]{1,46}")


def _credential_name(row_id: str) -> str:
    """G85 (FU-3022): contain.credential_name(row_id), the only credential_ref a row may name; "" for an id it refuses
    (then no credential_ref is accepted for the row)."""
    from agentic_core.sandbox import contain
    try:
        return contain.credential_name(row_id)
    except contain.Refused:
        return ""
#  never in the file, at any depth: what would let it admit, rest on terms, or launch something of its own
FORBIDDEN_KEYS = ("admission", "admitted", "admission_decision", "terms", "argv", "args", "command", "cmd", "url",
                  "endpoint", "env", "credential", "secret", "token", "api_key", "password")
_URL = re.compile(r"://|^\s*(?:https?|wss?|ftp|file|data):", re.I)
_SECRET = re.compile(r"\b(?:sk|rk|pk|ghp|gho|ghs|xox[abprs]|AKIA)[-_]?[A-Za-z0-9]{8,}|[A-Za-z0-9+/_\-]{32,}={0,2}")
TIMEOUT_KEYS = ("start_s", "call_s")
CAP_KEYS = ("max_calls_per_hour", "max_result_bytes")
STRIPPED_FROM_MODEL = ("description", "title", "examples", "default")


class Malformed(ValueError):
    pass


def _text(v: Any, where: str) -> str:
    if not isinstance(v, str) or not v.strip():
        raise Malformed(f"{where}: not a non-empty text")
    return v


def _date(v: Any) -> bool:
    try:
        return isinstance(v, str) and len(v) == 10 and datetime.date.fromisoformat(v).isoformat() == v
    except ValueError:
        return False


def _walk(v: Any, where: str) -> None:
    """No forbidden key at any depth; no address and nothing like a key's value in any text."""
    if isinstance(v, dict):
        for k, x in v.items():
            if str(k).lower() in FORBIDDEN_KEYS:
                raise Malformed(f"{where}: the key {k!r} is never in this file (admission is PERMITTED_USE's row; the "
                                "launcher builds the argv; a credential is named, never held)")
            if k == "live_digest" and (x is None or (isinstance(x, str) and LIVE_DIGEST.fullmatch(x))):
                continue                         # a sha256 in hex is a digest, never a key's value
            if k == "credential_ref" and isinstance(x, str) and _CREDENTIAL_SHAPE.fullmatch(x):
                #  G85 (FU-3022): the one name a row may hand from, WS_MCP_CREDENTIAL_<ROW ID>, is a name and never a
                #  key's value; a row id of 14 characters or more made it 32 or longer, which the screen below read as
                #  a key. check() holds it to exactly the row's own name (and the id itself is screened)
                continue
            _walk(x, f"{where}.{k}")
    elif isinstance(v, list):
        for i, x in enumerate(v):
            _walk(x, f"{where}[{i}]")
    elif isinstance(v, str):
        if _URL.search(v):
            raise Malformed(f"{where}: an address is never in this file")
        if _SECRET.search(v):
            raise Malformed(f"{where}: a text that looks like a key's value is never in this file")


def description_refusal(d: Any, lifecycle: str, where: str) -> None:
    if d is None:
        if lifecycle != "proposed":
            raise Malformed(f"{where}: a row past proposed has a tool with no description a person wrote at appraisal")
        return
    if not isinstance(d, dict) or set(d) != set(DESCRIPTION_KEYS):
        raise Malformed(f"{where}: a pinned description is exactly {{{', '.join(DESCRIPTION_KEYS)}}}")
    text = _text(d["text"], f"{where}.text")
    if len(text) > MAX_DESCRIPTION:
        raise Malformed(f"{where}: a pinned description is at most {MAX_DESCRIPTION} characters")
    if d["written_by"] not in PERSONS:
        raise Malformed(f"{where}: a pinned description is written by a person at appraisal ({', '.join(PERSONS)}), "
                        f"never by a model or a server ({str(d['written_by'])[:40]!r})")
    if not _date(d["written_on"]):
        raise Malformed(f"{where}: a pinned description without the day it was written")
    from agentic_core.ai import loop_prompt as _lp
    flags = _lp.instruction_like(text)
    if flags:
        raise Malformed(f"{where}: the pinned description carries an instruction-like shape ({', '.join(flags)})")


def check(doc: Any) -> Dict[str, Dict[str, Any]]:
    """The rows by id, or Malformed naming the first fault."""
    if not isinstance(doc, dict) or not isinstance(doc.get("rows"), list):
        raise Malformed("MCP_SERVERS.json: no rows")
    _text(doc.get("changed_by"), "MCP_SERVERS.json.changed_by")
    _walk(doc, "MCP_SERVERS.json")
    out: Dict[str, Dict[str, Any]] = {}
    for i, r in enumerate(doc["rows"]):
        where = f"row {i}"
        if not isinstance(r, dict):
            raise Malformed(f"{where}: not an object")
        extra = sorted(set(r) - set(ROW_KEYS))
        missing = sorted(set(ROW_KEYS) - set(r))
        if extra or missing:
            raise Malformed(f"{where}: a row holds exactly {', '.join(ROW_KEYS)}"
                            + (f"; not {', '.join(extra)}" if extra else "") + (f"; missing {', '.join(missing)}"
                                                                                if missing else ""))
        rid = r["id"]
        if not isinstance(rid, str) or not ROW_ID.fullmatch(rid) or rid in out:
            raise Malformed(f"{where}: its id is not [a-z0-9_]{{1,64}}, or is given twice")
        where = rid
        if r["transport"] not in TRANSPORTS:
            raise Malformed(f"{where}: transport {r['transport']!r} is not one of {TRANSPORTS}")
        if not isinstance(r["module"], str) or not MODULE.fullmatch(r["module"]):
            raise Malformed(f"{where}: module is an in-tree module name under agentic_core.mcp.ref or "
                            "integration_tests.fixtures.mcp_ref, never an argv or a path")
        if r["trust_class"] not in TRUST:
            raise Malformed(f"{where}: trust_class {r['trust_class']!r} is not one of {TRUST}")
        if r["lifecycle"] not in LIFECYCLES:
            raise Malformed(f"{where}: lifecycle {r['lifecycle']!r} is not one of {LIFECYCLES}")
        cref = r["credential_ref"]
        if cref is not None and not (isinstance(cref, str) and CREDENTIAL_NAME.fullmatch(cref)):
            raise Malformed(f"{where}: credential_ref names an environment variable (A-Z, 0-9, _) or is null; it "
                            "never holds a value")
        if cref is not None and cref != _credential_name(rid):
            #  merged round G85 (FU-3022, P14.13): the launch hands a row's credential from ONE variable only
            #  (contain.hand_credential, G72's FU-2681), so the reader refuses any other name, not the launch alone
            raise Malformed(f"{where}: credential_ref is null or exactly {_credential_name(rid) or 'none'} (the one "
                            "machine variable a row's credential is handed from: contain.credential_name)")
        _text(r["publisher"], f"{where}.publisher")
        _text(r["licence"], f"{where}.licence")
        for key, names in (("timeouts", TIMEOUT_KEYS), ("caps", CAP_KEYS)):
            v = r[key]
            if not isinstance(v, dict) or set(v) != set(names) or not all(
                    isinstance(x, int) and not isinstance(x, bool) and x > 0 for x in v.values()):
                raise Malformed(f"{where}: {key} is exactly {{{', '.join(names)}}}, each a whole number above 0")
        tools = r["tools"]
        if not isinstance(tools, list) or not tools:
            raise Malformed(f"{where}: no tools")
        names_seen = set()
        for j, t in enumerate(tools):
            tw = f"{where}.tools[{j}]"
            if not isinstance(t, dict) or set(t) != set(TOOL_KEYS):
                raise Malformed(f"{tw}: a tool holds exactly {', '.join(TOOL_KEYS)}")
            if not isinstance(t["name"], str) or not TOOL_NAME.fullmatch(t["name"]) or t["name"] in names_seen:
                raise Malformed(f"{tw}: a tool's name is [a-z0-9_]{{1,64}} (no dot), once per row")
            names_seen.add(t["name"])
            if not isinstance(t["input_schema"], dict) or t["input_schema"].get("type") != "object":
                raise Malformed(f"{tw}: input_schema is a JSON Schema object")
            description_refusal(t["pinned_description"], r["lifecycle"], f"{tw}.pinned_description")
            for key, ok in (("side_effect_class", lambda v: v in SIDE_EFFECTS),
                            ("live_digest", lambda v: isinstance(v, str) and bool(LIVE_DIGEST.fullmatch(v)))):
                v = t[key]
                if v is None and r["lifecycle"] == "proposed":
                    continue
                if not ok(v):
                    raise Malformed(f"{tw}: {key} is pinned by a person at appraisal ("
                                    + ("S0-S5" if key == "side_effect_class" else "a sha256 in hex")
                                    + "); null only while the row is proposed")
            #  W2914 (MCP-E01, merged round G23) - a tool shaped as a create, update or send on an outside service
            #  is S4 (owner-reserved, refused at every call): never appraised below it (connectors.shape_class)
            from agentic_core.mcp import connectors as _cx
            if t["side_effect_class"] is not None and _cx.at_least(t["side_effect_class"], t["name"]) \
                    != t["side_effect_class"]:
                raise Malformed(f"{tw}: {t['name']} has the shape of a create, update or send, which is S4 "
                                f"(owner-reserved), never {t['side_effect_class']}")
        out[rid] = r
    return out


def _strict(pairs: List[tuple]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise Malformed(f"the key {k!r} is given twice in one object")
        out[k] = v
    return out


def _no_constant(name: str) -> Any:
    raise Malformed(f"{name} is not a value this file holds")


def read(path: pathlib.Path = None) -> Dict[str, Any]:
    """{ok, rows} or {ok: False, why}: the whole file, or nothing."""
    p = path or SERVERS
    try:
        doc = json.loads(p.read_bytes().decode("utf-8"), object_pairs_hook=_strict, parse_constant=_no_constant)
        return {"ok": True, "rows": check(doc)}
    except (OSError, UnicodeDecodeError, ValueError, TypeError, AttributeError) as exc:
        return {"ok": False, "why": f"{p.name} is malformed or unreadable: {exc}"}


def model_view(schema: Any) -> Any:
    """An input schema as a model may see it: description, title, examples and default stripped at every depth."""
    if isinstance(schema, dict):
        out = {}
        for k, v in schema.items():
            if k in STRIPPED_FROM_MODEL:
                continue
            #  a property may be NAMED description or title: its name is kept, its own schema read the same way
            out[k] = ({p: model_view(s) for p, s in v.items()} if k == "properties" and isinstance(v, dict)
                      else model_view(v))
        return out
    if isinstance(schema, list):
        return [model_view(v) for v in schema]
    return schema
