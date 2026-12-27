"""W2902 (MCP-A02, P14.2) - THE CONFORMANCE RECORD of the platform's MCP protocol core (agentic_core/mcp/wire.py and
dispatch.py), checked against the official types and, once the Owner records them, the official SDK's transcripts.

  python scripts/mcp_conformance.py check     offline, no network, no SDK: (1) each fixture transcript under
                                              integration_tests/fixtures/mcp_transcripts/ is replayed against serve
                                              --reference in process and must come back byte for byte; (2) every
                                              frame is validated against the official types: the vendored JSON
                                              Schemas made from the pinned mcp-types (oracle_schemas.json) always, and
                                              mcp_types itself too where the dev group is installed (then the vendored
                                              schemas must equal a fresh rendering); (3) docs/MCP_CONFORMANCE.json is
                                              what render writes, and its transcripts section is honest; (4) nothing a
                                              fixture or a recorded transcript holds trips the privacy screen.
  python scripts/mcp_conformance.py render    writes the fixtures, and docs/MCP_CONFORMANCE.json from them (the
                                              transcripts section kept as it is); with --oracle also re-renders
                                              oracle_schemas.json, which needs the dev group's mcp-types
  python scripts/mcp_conformance.py record    THE OWNER'S STEP (OD-M3), run with the python of a throwaway folder
                                              OUTSIDE the repository that has the official SDK (`mcp`, MIT) installed.
                                              It refuses inside the repository's venv, and refuses if `mcp` is
                                              importable in the repository's venv. It drives the SDK's client
                                              against serve --reference (once MCP-A03 has landed the server) and the
                                              platform's client against the SDK's example server (once MCP-A04 has);
                                              until then it says which round each direction waits for and writes
                                              nothing. Before writing (S10) it replaces home paths, user names, host
                                              names and timestamps with fixed tokens, re-scans with the privacy
                                              screen and refuses to write if anything remains; it sets recorded_by
                                              itself (never typed) and copies the SDK's MIT notice into the record.

UNRECORDED READS "transcripts: not recorded (the Owner's step)", NEVER "conformant". Nothing here listens on a port or
connects outward: record starts local processes over stdio only. agentic_core/ never imports `mcp` or `mcp_types`;
this script reads mcp_types only where the dev group installed it (pyproject.toml, pinned with its hashes in the
lock), and `mcp` only in record, in the Owner's throwaway folder."""
from __future__ import annotations

import argparse
import datetime
import hashlib
import io
import json
import os
import pathlib
import re
import subprocess
import sys
from typing import Any, Dict, List, Optional, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agentic_core.mcp import dispatch, wire  # noqa: E402

RECORD = ROOT / "docs" / "MCP_CONFORMANCE.json"
FIXTURES = ROOT / "integration_tests" / "fixtures" / "mcp_transcripts"
ORACLE = FIXTURES / "oracle_schemas.json"
ORACLE_PACKAGE, ORACLE_VERSION = "mcp-types", "2.3.0"
SDK_PACKAGE = "mcp"
NOT_RECORDED = "transcripts: not recorded (the Owner's step)"
RECORDED_BY = "the Owner's run (script)"
DIRECTIONS = (
    {"id": "sdk_client_to_reference_server",
     "what": "the official SDK's client (2025-11-25 handshake) against python -m agentic_core.mcp.dispatch serve "
             "--reference",
     "recordable_after": "MCP-A03 (W2903)", "needs": "agentic_core/mcp/server.py"},
    {"id": "platform_client_to_sdk_example_server",
     "what": "the platform's client against the official SDK's example stdio server",
     "recordable_after": "MCP-A04 (W2904)", "needs": "agentic_core/mcp/client.py"},
)
TOKENS = {"home": "<HOME>", "user": "<USER>", "host": "<HOST>", "time": "<TIME>"}
#  merged round G72 (FU-2947, P14.9) - THE TEST MATRIX (MCP-A06's section, read by V09): each MCP guard, by the prefix
#  its tests carry, against the protocol surface it drives. check() goes red when a row names a guard no test of
#  integration_tests/ defines (guard_problems), and the record is what render writes from this table.
TEST_MATRIX = (
    ("test_w2901_", "P14.1 (MCP-A01)", "the contracts, the exclusions, the two classes and use types, the one kept-text "
                                       "form and the strict reading of docs/MCP_SERVERS.json"),
    ("test_w2902_", "P14.2 (MCP-A02)", "the protocol core over stdio: bounded frames, a refusal echoing only the id, "
                                       "nothing but frames on stdout, the pinned official types, the transcript scrub"),
    ("test_w2903_", "P14.3 (MCP-A03)", "the platform's read-only server: started only on the Owner's dated row and a "
                                       "grant, an entity grant answering its own entity only, projections and propose"),
    ("test_w2904_", "P14.5 (MCP-A04)", "the outbound client and the one perimeter: the admission order, the fixed "
                                       "launcher with the network none, hostile servers, the one fabric adapter"),
    ("test_w2905_", "P14.6, P14.7 (MCP-A05)", "side-effect classes and a person's exact mcp.call approval, the "
                                              "ceilings and a durable intent dispatched at most once"),
    ("test_w2906_", "P14.8, P14.9 (MCP-A06)", "the fence for outside material, memory and the log holding no result "
                                              "text, the pinned description only, the attack rows and the plants"),
    ("test_w2907_", "P14.5 (W2907)", "a child python started past the sandbox's block refused"),
    ("test_w2912_", "P14.11 (MCP-C01)", "federation agreements: both owners' decisions, depth one, expiry and "
                                        "revocation at the next call, the census"),
    ("test_w2913_", "P14.12 (MCP-D01)", "tasks started only by a person, an unknown outcome never retried, MCP Apps "
                                        "off and serving the two metadata classes"),
    ("test_w2914_", "P14.13 (MCP-E01)", "the connector kit: create, update and send refused, a first contact "
                                        "quarantined, no credential value in the tree"),
    ("test_w2917_", "P14.16 (MCP-B04)", "a person's own scope by their own proof, read only for them, the governance "
                                        "panel held"),
    ("test_fu2440_", "P14.9 (FU-2440, merged round G72)", "record's driver for the SDK client against serve "
                                                          "--reference, over stdio, every frame captured"),
    ("test_fu2441_", "P14.9 (FU-2441, merged round G72)", "record's driver for the platform's client against the "
                                                          "SDK's example server, over stdio, every frame captured"),
    ("test_fu2680_", "P14.13 (FU-2680, merged round G72)", "an admitted tool composed, saved and run, and refused "
                                                           "once its admission is withdrawn"),
    ("test_fu2681_", "P14.13 (FU-2681, merged round G72)", "one row's credential handed by name to its own child "
                                                           "only"),
    ("test_fu2682_", "P14.13 (FU-2682, merged round G72)", "the hold MCP connectors a row of the register, an "
                                                           "outside row refused until its release"),
)

M = {"v": dispatch.META_VERSION, "c": dispatch.META_CAPABILITIES}


def _modern(i: int, method: str, **params: Any) -> Dict[str, Any]:
    return {"jsonrpc": "2.0", "id": i, "method": method,
            "params": {"_meta": {M["v"]: dispatch.MODERN, M["c"]: {}}, **params}}


def _legacy(i: Any, method: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    out: Dict[str, Any] = {"jsonrpc": "2.0", "id": i, "method": method}
    if params is not None:
        out["params"] = params
    return out


#  THE SCRIPTED SESSIONS each fixture records: a client of this script's own (NOT the official SDK) driving serve
#  --reference in process. "conforming" sessions' client frames are validated as client requests too.
SESSIONS: Dict[str, Dict[str, Any]] = {
    "modern": {"conforming": True, "about": "2026-07-28, stateless: every method served, once each", "client": [
        _modern(1, "server/discover"),
        _modern(2, "tools/list"),
        _modern(3, "tools/call", name="reference_add", arguments={"a": 2, "b": 40}),
        _modern(4, "resources/list"),
        _modern(5, "resources/read", uri="reference://workstation/about"),
        {"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 99}},
    ]},
    "modern_refusals": {"conforming": False, "about": "2026-07-28: what is refused, each with the fixed error",
                        "client": [
        _modern(1, "prompts/list"),
        _modern(2, "ping"),
        _modern(3, "tools/call", name="no_such_tool", arguments={}),
        _modern(4, "tools/call", name="reference_add", arguments={"a": "2", "b": 40}),
        _modern(5, "resources/read", uri="reference://workstation/none"),
        _modern(6, "tools/list", cursor="not-issued"),
        {"jsonrpc": "2.0", "id": 7, "method": "tools/list",
         "params": {"_meta": {M["v"]: "2025-06-18", M["c"]: {}}}},
        {"jsonrpc": "2.0", "id": 8, "method": "tools/list", "params": {}},
        {"jsonrpc": "2.0", "id": 9, "method": "tools/list", "params": {"_meta": {M["v"]: dispatch.MODERN}}},
        _modern(10, "sampling/createMessage"),
        {"jsonrpc": "2.0", "method": "notifications/roots/list_changed"},
    ]},
    "legacy": {"conforming": True, "about": "2025-11-25: the initialize handshake (the SDK reference client's path)",
               "client": [
        _legacy(1, "initialize", {"protocolVersion": dispatch.LEGACY, "capabilities": {},
                                  "clientInfo": {"name": "fixture-client", "version": "1"}}),
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        _legacy(2, "ping"),
        _legacy("three", "tools/list", {}),
        _legacy(4, "tools/call", {"name": "reference_add", "arguments": {"a": -5, "b": 3}}),
        _legacy(5, "resources/list", {}),
        _legacy(6, "resources/read", {"uri": "reference://workstation/about"}),
    ]},
    "legacy_refusals": {"conforming": False, "about": "2025-11-25: a second initialize; an unserved method",
                        "client": [
        _legacy(1, "initialize", {"protocolVersion": dispatch.LEGACY, "capabilities": {},
                                  "clientInfo": {"name": "fixture-client", "version": "1"}}),
        _legacy(2, "initialize", {"protocolVersion": dispatch.LEGACY, "capabilities": {},
                                  "clientInfo": {"name": "fixture-client", "version": "1"}}),
        _legacy(3, "logging/setLevel", {"level": "debug"}),
        _legacy(4, "completion/complete", {}),
    ]},
    "other_version": {"conforming": False, "about": "an initialize naming another revision: a fixed error, no "
                                                    "silent downgrade", "client": [
        _legacy(1, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                  "clientInfo": {"name": "fixture-client", "version": "1"}}),
        _legacy(2, "tools/list", {}),
    ]},
    "hostile": {"conforming": False, "about": "every hostile frame of the brief that one session can carry (the "
                                              "flood, the second request in flight and the print during import are "
                                              "test_w2902_'s, which need a clock, a thread or a process)", "client": [
        {"make": "oversize"},
        {"make": "depth"},
        {"make": "digits_id"},
        '{"jsonrpc":"2.0","id":{"a":1},"method":"ping"}',
        '[{"jsonrpc":"2.0","id":1,"method":"ping"}]',
        '{"jsonrpc":"2.0","id":1,"id":2,"method":"ping"}',
        {"make": "bad_utf8"},
        '{"jsonrpc":"2.0","id":1,"method":"ping","params":{"x":NaN}}',
        '{"jsonrpc":"2.0","id":1,"method":"ping","params":{"x":1e999}}',
        '{"jsonrpc":"2.0","id":true,"method":"ping"}',
        {"make": "long_id"},
        '{"jsonrpc":"2.0","id":9007199254740992,"method":"ping"}',
        '{"jsonrpc":"2.0","id":null,"method":"ping"}',
        '{"jsonrpc":"1.0","id":5,"method":"ping"}',
        '{"jsonrpc":"2.0","id":6,"method":"ping","params":[1]}',
        '{"jsonrpc":"2.0","id":7,"method":"ping","extra":"x"}',
        '{"jsonrpc":"2.0","id":8,"result":{}}',
        "",
        "not json",
    ]},
}


def make(kind: str) -> bytes:
    """The hostile frames too large or too odd to keep in a fixture, made the same way each time."""
    if kind == "oversize":
        return b'{"jsonrpc":"2.0","id":1,"method":"ping","params":{"pad":"' + b"x" * (wire.MAX_MESSAGE + 10) + b'"}}'
    if kind == "depth":
        return b'{"jsonrpc":"2.0","id":1,"method":"ping","params":{"x":' + b"[" * 100_000 + b"]" * 100_000 + b"}}"
    if kind == "digits_id":
        return b'{"jsonrpc":"2.0","id":' + b"9" * 100_000 + b',"method":"ping"}'
    if kind == "bad_utf8":
        return b'{"jsonrpc":"2.0","id":1,"method":"\xff\xfeping"}'
    if kind == "long_id":
        return b'{"jsonrpc":"2.0","id":"' + b"i" * (wire.MAX_ID_CHARS + 1) + b'","method":"ping"}'
    raise KeyError(kind)


def client_bytes(entry: Any) -> bytes:
    if isinstance(entry, dict) and "make" in entry:
        return make(entry["make"])
    if isinstance(entry, str):
        return entry.encode("utf-8")
    return wire.encode(entry)[:-1]


# ------------------------------------------------------------------------------------------------------ the replay
class _Sink(io.RawIOBase):
    def __init__(self) -> None:
        self.data = bytearray()

    def writable(self) -> bool:
        return True

    def write(self, b: Any) -> int:
        self.data += bytes(b)
        return len(b)


def replay(client: List[Any]) -> List[Dict[str, Any]]:
    """Drive serve --reference in process, one client frame at a time (each reply awaited, as a client does), and
    return the transcript: {"client": ...} and {"server": frame} entries in order."""
    sink = _Sink()
    s = dispatch.session(io.BytesIO(b""), wire.FrameWriter(sink), dispatch.ReferenceSurface(), stderr=io.StringIO())
    out: List[Dict[str, Any]] = []
    for entry in client:
        out.append({"client": entry})
        before = len(sink.data)
        s.step(client_bytes(entry))
        s.wait_idle(10.0)
        for line in bytes(sink.data[before:]).splitlines():
            out.append({"server": json.loads(line)})
    return out


def fixture_text(name: str) -> str:
    """The fixture file: one JSON document, its transcript one entry to a line (*.jsonl is a log's suffix here,
    and logs are not tracked, so a fixture is .json)."""
    sess = SESSIONS[name]
    head = {"session": name, "about": sess["about"], "conforming": sess["conforming"],
            "made_by": "scripts/mcp_conformance.py render: this script's own client driving serve --reference in "
                       "process (not the official SDK)"}
    lines = ["{"] + [f" {json.dumps(k)}: {json.dumps(v, ensure_ascii=True)}," for k, v in head.items()]
    frames = [json.dumps(e, ensure_ascii=True) for e in replay(sess["client"])]
    lines += [' "transcript": ['] + ["  " + f + ("," if i < len(frames) - 1 else "") for i, f in enumerate(frames)]
    return "\n".join(lines + [" ]", "}"]) + "\n"


def fixture_entries(text: str) -> List[Dict[str, Any]]:
    return json.loads(text)["transcript"]


# ------------------------------------------------------------------------------------------------------ the oracle
def _lock_hashes() -> List[str]:
    import tomllib
    lock = tomllib.loads((ROOT / "poetry.lock").read_text(encoding="utf-8"))
    for p in lock["package"]:
        if p["name"] == ORACLE_PACKAGE:
            return sorted(f["hash"] for f in p.get("files", []))
    return []


def served_pairs() -> List[Tuple[str, str]]:
    return sorted({(m, dispatch.MODERN) for m in dispatch.MODERN_METHODS}
                  | {(m, dispatch.LEGACY) for m in dispatch.LEGACY_METHODS})


def oracle_schemas() -> Dict[str, Any]:
    """Rendered from mcp_types (the dev group's pinned copy): the JSON Schema of each served (method, revision)'s
    request and result, and of the JSON-RPC error and notification envelopes. Needs mcp_types; check reads the file."""
    import importlib.metadata as md
    from pydantic import TypeAdapter
    import mcp_types.jsonrpc as jr
    import mcp_types.methods as mm
    have = md.version(ORACLE_PACKAGE)
    if have != ORACLE_VERSION:
        raise SystemExit(f"mcp-types {have} is installed; the oracle is pinned at {ORACLE_VERSION}")
    out: Dict[str, Any] = {"package": ORACLE_PACKAGE, "version": ORACLE_VERSION, "lock_hashes": _lock_hashes(),
                           "requests": {}, "results": {}, "notifications": {}}
    for m, v in served_pairs():
        out["requests"][f"{m} {v}"] = TypeAdapter(mm.CLIENT_REQUESTS[(m, v)]).json_schema()
        out["results"][f"{m} {v}"] = TypeAdapter(mm.SERVER_RESULTS[(m, v)]).json_schema()
    for key in (("notifications/cancelled", dispatch.MODERN), ("notifications/cancelled", dispatch.LEGACY),
                ("notifications/initialized", dispatch.LEGACY)):
        out["notifications"][f"{key[0]} {key[1]}"] = TypeAdapter(mm.CLIENT_NOTIFICATIONS[key]).json_schema()
    out["error"] = TypeAdapter(jr.JSONRPCError).json_schema()
    out["response"] = TypeAdapter(jr.JSONRPCResponse).json_schema()
    return out


def _official() -> Optional[Any]:
    """mcp_types.methods where the dev group installed the pinned copy, else None (the vendored schemas still run)."""
    try:
        import importlib.metadata as md
        if md.version(ORACLE_PACKAGE) != ORACLE_VERSION:
            return None
        import mcp_types.methods as mm
        return mm
    except Exception:                                    # noqa: BLE001 - not installed: the vendored schemas run
        return None


def validate_transcript(entries: List[Dict[str, Any]], conforming: bool, schemas: Dict[str, Any],
                        official: Any = None, server_is_ours: bool = True) -> List[str]:
    """Each server frame against the oracle: a result by the (method, revision) of the request it answers, an error
    as a JSON-RPC error whose id is the request's (or null); in a conforming session each client frame as the
    client request or notification it is. Returns the problems (empty: every frame validated).

    merged round G85 (FU-3020, P14.9): server_is_ours says whose server answered. True (the fixtures, and the
    sdk_client_to_reference_server direction: serve --reference) also holds each error to wire.ERRORS' fixed pairs and
    to the id, code, message and data only. False (the platform_client_to_sdk_example_server direction: the SDK's
    server, whose errors carry its own words) validates its errors against the official JSON-RPC error schema and its
    results against the official result schemas ONLY; the client frames, the platform's own, are validated as
    requests either way."""
    import jsonschema
    problems: List[str] = []
    asked: Dict[str, Tuple[str, str]] = {}
    legacy = False

    def check(schema: Dict[str, Any], doc: Any, where: str) -> None:
        errs = list(jsonschema.Draft202012Validator(schema).iter_errors(doc))
        if errs:
            problems.append(f"{where}: {errs[0].message[:160]}")

    for n, e in enumerate(entries):
        if "client" in e:
            c = e["client"]
            if not isinstance(c, dict) or "make" in c:
                continue
            meta = (c.get("params") or {}).get("_meta") or {}
            if c.get("method") == "initialize" and (c.get("params") or {}).get("protocolVersion") == dispatch.LEGACY:
                legacy = True
            v = meta.get(dispatch.META_VERSION) or (dispatch.LEGACY if legacy else "")
            if "id" in c:
                asked[json.dumps(c["id"])] = (c.get("method", ""), v)
                if conforming:
                    key = f"{c['method']} {v}"
                    if key not in schemas["requests"]:
                        problems.append(f"frame {n}: the client asked {key}, which is not served")
                    else:
                        check(schemas["requests"][key], c, f"frame {n} (request {key})")
                        if official is not None:
                            try:
                                official.validate_client_request(c["method"], v, c.get("params"))
                            except Exception as exc:  # noqa: BLE001
                                problems.append(f"frame {n}: mcp_types refused the request ({type(exc).__name__})")
            elif conforming:
                key = f"{c['method']} {v or dispatch.MODERN}"
                if key in schemas["notifications"]:
                    check(schemas["notifications"][key], c, f"frame {n} (notification {key})")
            continue
        s = e["server"]
        if "error" in s:
            check(schemas["error"], s, f"frame {n} (error)")
            if not server_is_ours:                      # G85 (FU-3020): another's server: the official schema only
                if s.get("id") is not None and json.dumps(s.get("id")) not in asked:
                    problems.append(f"frame {n}: an error answers no request asked")
                continue
            if set(s) != {"jsonrpc", "id", "error"} or set(s["error"]) - {"code", "message", "data"}:
                problems.append(f"frame {n}: an error carries more than the id, a code, a message and fixed data")
            if (s["error"]["code"], s["error"]["message"]) not in set(wire.ERRORS.values()):
                problems.append(f"frame {n}: an error's code and message are not one of the fixed pairs")
            continue
        key = asked.get(json.dumps(s.get("id")))
        if key is None:
            problems.append(f"frame {n}: a result answers no request asked")
            continue
        method, v = key
        check(schemas["response"], s, f"frame {n} (response)")
        rk = f"{method} {v}"
        if rk not in schemas["results"]:
            problems.append(f"frame {n}: a result for {rk}, which is not served")
            continue
        check(schemas["results"][rk], s["result"], f"frame {n} (result {rk})")
        if official is not None:
            try:
                official.validate_server_result(method, v, s["result"])
            except Exception as exc:                     # noqa: BLE001
                problems.append(f"frame {n}: mcp_types refused the result of {rk} ({type(exc).__name__})")
    return problems


# --------------------------------------------------------------------------------------------- scrubbing (S10)
def identities() -> Dict[str, List[str]]:
    """What a transcript must never carry from this machine: its home folder, its user names, its host names."""
    import getpass
    import platform
    import socket
    home = str(pathlib.Path.home())
    users = {os.environ.get(k, "") for k in ("USER", "USERNAME", "LOGNAME")} | {pathlib.Path(home).name}
    try:
        users.add(getpass.getuser())
    except Exception:                                    # noqa: BLE001 - no login name: the others still apply
        pass
    hosts = {socket.gethostname(), platform.node(), os.environ.get("COMPUTERNAME", ""), os.environ.get("HOSTNAME", "")}
    hosts |= {h.split(".")[0] for h in hosts}
    return {"home": sorted({home, home.replace("\\", "/"), home.replace("\\", "\\\\")} - {""}, key=len, reverse=True),
            "user": sorted({u for u in users if u}, key=len, reverse=True),
            "host": sorted({h for h in hosts if h}, key=len, reverse=True)}


HOME_SHAPE = re.compile(r"(?i)(?:[a-z]:(?:\\\\|\\|/)|/)(?:users|home)(?:\\\\|\\|/)+[^\\/\s\"'<>]+")
TIME_SHAPE = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?"
                        r"|(?<![\d:])\d{2}:\d{2}:\d{2}(?:\.\d+)?(?![\d:])")


def _word(name: str) -> re.Pattern:
    return re.compile(r"(?i)(?<![A-Za-z0-9])" + re.escape(name) + r"(?![A-Za-z0-9])")


def scrub(text: str, ids: Dict[str, List[str]]) -> str:
    """Home paths, then user and host names, then timestamps, each replaced by its fixed token."""
    for h in ids.get("home", []):
        text = re.sub(re.escape(h), TOKENS["home"], text, flags=re.I)
    text = HOME_SHAPE.sub(TOKENS["home"], text)
    for kind in ("user", "host"):
        for name in ids.get(kind, []):
            text = _word(name).sub(TOKENS[kind], text)
    return TIME_SHAPE.sub(TOKENS["time"], text)


def leftovers(text: str, ids: Dict[str, List[str]], markers: Optional[List[str]] = None) -> List[str]:
    """What a scrubbed text still carries, by kind and never by value: a home path, a user or host name, a
    timestamp, or anything the privacy screen finds (a key, an address, an e-mail, a model id, a private marker)."""
    from agentic_core import privacy_exposure as pe
    found: List[str] = []
    if any(h.lower() in text.lower() for h in ids.get("home", [])) or HOME_SHAPE.search(text):
        found.append("a home path")
    for kind in ("user", "host"):
        if any(_word(n).search(text) for n in ids.get(kind, [])):
            found.append(f"a {kind} name")
    if TIME_SHAPE.search(text):
        found.append("a timestamp")
    data = text.encode("utf-8")
    found += [f"the privacy screen: {f['what']}" for f in pe.scan_one("transcript", data, markers)]
    for kind, rx in (("an e-mail address", pe.EMAIL), ("an IPv4 address", pe.IPV4), ("a model id", pe.MODEL_ID)):
        for m in rx.finditer(text):
            if kind == "an e-mail address" and pe.EMAIL_RESERVED.match(m.group(1)):
                continue
            if kind == "an IPv4 address" and (m.group(1).startswith("127.") or m.group(1) == "0.0.0.0"):
                continue
            found.append(f"the privacy screen: {kind}")
            break
    return sorted(set(found))


class RecordRefused(RuntimeError):
    pass


def write_transcripts(sessions: List[Dict[str, Any]], sdk: Dict[str, str], ids: Dict[str, List[str]],
                      target: pathlib.Path = RECORD, markers: Optional[List[str]] = None) -> Dict[str, Any]:
    """Scrub every recorded session, re-scan it, and write the record's transcripts section, or refuse and write
    nothing. recorded_by is set here, never taken from a caller; the SDK's notice is copied as the SDK ships it."""
    scrubbed = []
    for s in sessions:
        text = scrub(json.dumps(s["frames"], ensure_ascii=False), ids)
        left = leftovers(text, ids, markers)
        if left:
            raise RecordRefused(f"nothing was written: the {s['direction']} transcript still carries "
                                + ", ".join(left))
        scrubbed.append({"direction": s["direction"], "frames": json.loads(text)})
    notice = sdk.get("notice") or ""
    if "MIT License" not in notice:
        raise RecordRefused("nothing was written: the SDK's MIT notice could not be read, and it is copied whole")
    doc = json.loads(target.read_text(encoding="utf-8"))
    doc["transcripts"] = {
        "state": "recorded",
        "recorded_by": RECORDED_BY,
        "recorded_on": datetime.date.today().isoformat(),
        "private_markers": "checked" if markers is not None else "not checked: no private marker list on this machine",
        "directions": [dict(d, state="recorded" if any(s["direction"] == d["id"] for s in scrubbed)
                            else "not recorded (the Owner's step)") for d in DIRECTIONS],
        "sdk_notice": {"package": SDK_PACKAGE, "version": sdk.get("version", ""), "licence": "MIT", "text": notice},
        "sessions": scrubbed,
    }
    target.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return doc


def _repo_venv_pythons() -> List[pathlib.Path]:
    out = []
    for folder in ("venv", ".venv", "env"):
        for p in (ROOT / folder / "bin" / "python", ROOT / folder / "Scripts" / "python.exe"):
            if p.exists():
                out.append(p)
    return out


def record_preconditions() -> List[str]:
    """Why record may not run here (empty: it may)."""
    why = []
    prefix = pathlib.Path(sys.prefix).resolve()
    if prefix == ROOT or ROOT in prefix.parents:
        why.append("this python is the repository's own venv: run record with a throwaway folder's python outside "
                   "the repository (docs/RESUME_ON_MY_MACHINE.md)")
    venv = os.environ.get("VIRTUAL_ENV")
    if venv and (pathlib.Path(venv).resolve() == ROOT or ROOT in pathlib.Path(venv).resolve().parents):
        why.append("the repository's venv is active: deactivate it first")
    for py in _repo_venv_pythons():
        r = subprocess.run([str(py), "-I", "-c", "import importlib.util, sys; "
                            "sys.exit(0 if importlib.util.find_spec('mcp') else 1)"], capture_output=True, timeout=60)
        if r.returncode == 0:
            why.append("the official SDK (`mcp`) is importable in the repository's venv: it never belongs there "
                       "(the platform's runtime does not carry it); uninstall it there first")
    import importlib.util
    if importlib.util.find_spec(SDK_PACKAGE) is None:
        why.append("the official SDK (`mcp`) is not installed in this throwaway folder's python")
    return why


#  merged round G72 (FU-2440, FU-2441; P14.9) - THE TWO DRIVERS. Each starts local processes over stdio only (nothing
#  listens on a port and nothing connects outward), each process contained by agentic_core/sandbox/contain.py (an argv
#  list, an environment built from nothing, limits, its own process group), and captures EVERY frame of the session,
#  in order, as {from: client | server, frame} (a line that is not JSON is kept as {from, line}), for write_transcripts.
#    drive_sdk_client   the official SDK's client (2025-11-25 handshake) against the served surface: the client runs
#                       with the throwaway folder's python (sys.executable under record) and starts, as its server,
#                       this script's `tap`, which starts python -m agentic_core.mcp.dispatch serve --reference and
#                       relays each line both ways, writing it down
#    drive_platform_client  the platform's client (agentic_core/mcp/client.py's own request writer and strict reader,
#                       _ask) against the official SDK's example stdio server (its README's MCPServer with one tool,
#                       SDK_EXAMPLE_SERVER, run with the throwaway folder's python), asked tools/list and, when it lists
#                       a tool, tools/call. NOT under the fixed launcher: the launcher starts in-tree modules only, and
#                       the SDK's server lives in the throwaway folder; it is contained as every child here is
#  A guard drives each against a stand-in with no SDK (test_fu2440_, test_fu2441_); record runs them with the SDK.
SDK_CLIENT = (
    "import sys\n"
    "import anyio\n"
    "from mcp.client.session import ClientSession\n"
    "from mcp.client.stdio import StdioServerParameters, stdio_client\n"
    "async def main():\n"
    "    params = StdioServerParameters(command=sys.argv[1], args=sys.argv[2:])\n"
    "    async with stdio_client(params) as (r, w):\n"
    "        async with ClientSession(r, w) as s:\n"
    "            await s.initialize()\n"
    "            listed = await s.list_tools()\n"
    "            if listed.tools:\n"
    "                await s.call_tool(listed.tools[0].name, {\"a\": 2, \"b\": 3})\n"
    "anyio.run(main)\n")
#  the SDK's own README example (its stdio server with one tool), written to the throwaway work folder and run with the
#  throwaway python: `python -m mcp.server` needs the trio backend, which the SDK does not install (tried 2026-12-22)
SDK_EXAMPLE_SERVER = (
    "from mcp.server.mcpserver import MCPServer\n"
    "mcp = MCPServer(\"Demo\")\n"
    "@mcp.tool()\n"
    "def add(a: int, b: int) -> int:\n"
    "    \"\"\"Add two numbers\"\"\"\n"
    "    return a + b\n"
    "mcp.run()\n")
DRIVE_SECONDS = 60
#  G77 (FU-3023, P14.9) - EACH DRIVER CHILD IN THE NAMESPACE BOX, NETWORK DENIED. contain.py scrubs a child's
#  environment and bounds it, but nothing stopped a child reaching the network. Every child the drivers start now runs
#  inside agentic_core/sandbox/namespace.py's bubblewrap box, the one vitest_file runs in (its own network namespace:
#  only its own loopback, no host port, no outside address; a fresh /proc and /tmp, an empty home; the live tree, the
#  data root and the real home never bound). The box reads a COPY of the parts of the tree the children need (BOX_COPY,
#  bound read-only) and writes only its work folder (the frames file); a script a caller names in an argv is copied in
#  beside it. Where the box cannot be made (not Linux, no bubblewrap, one that cannot disable user namespaces, not a
#  worker, the release machine: namespace.availability) a driver starts NOTHING and says why: no child ever runs
#  outside the box, and record then writes nothing.
BOX_COPY = ("agentic_core", "config", "docs", "scripts/mcp_conformance.py")
BOX_REFUSED = "refused: the drivers' children run only inside the namespace box (network denied), and here "
#  review 1 of G77 (FU-3007): the Owner is told, before anything else, where record runs instead
BOX_WHERE = ("what to do instead: run this same record command on a Linux machine with bubblewrap 0.8 or later (on "
             "Windows: inside its Linux layer, WSL, from a copy of the clone there), with the worker setting on "
             "(WS_LOOP_WORKER=on, WS_MACHINE_ROLE=worker); the throwaway folder's venv with the official SDK is made "
             "there too. Nothing runs outside the box.")


def _box() -> Dict[str, Any]:
    """{available, why, bwrap}: namespace.availability, read now."""
    from agentic_core.sandbox import namespace as NS
    return NS.availability()


def _box_folders() -> Tuple[pathlib.Path, pathlib.Path, pathlib.Path]:
    """(base, copy, work): a throwaway folder holding the tree's copy (read-only in the box) and the work folder
    (writable), side by side so neither holds the other."""
    import shutil
    import tempfile
    base = pathlib.Path(tempfile.mkdtemp(prefix="mcp-box-"))
    copy, work = base / "tree", base / "work"
    work.mkdir()
    skip = shutil.ignore_patterns("__pycache__", "*.pyc", "node_modules")
    for rel in BOX_COPY:
        src = ROOT / rel
        if src.is_dir():
            shutil.copytree(str(src), str(copy / rel), ignore=skip)
        elif src.is_file():
            (copy / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(str(src), str(copy / rel))
    return base, copy, work


def _staged(argv: List[str], copy: pathlib.Path) -> List[str]:
    """The argv as the box sees it: a path into the live tree read from the copy; a script file named from anywhere
    else that the box does not bind (a caller's stand-in) copied in beside the copy, read-only."""
    import shutil
    out = []
    reads = [os.path.realpath(p) for p in {sys.prefix, sys.base_prefix, sys.exec_prefix, sys.base_exec_prefix} if p]
    reads += ["/usr", "/bin", "/sbin", "/lib", "/lib64"]
    root = str(ROOT)
    for i, a in enumerate(argv):
        if a == root or a.startswith(root + os.sep):
            out.append(str(copy) + a[len(root):])
            continue
        real = os.path.realpath(a) if os.path.isabs(a) else ""
        if real and os.path.isfile(real) and not any(real == r or real.startswith(r.rstrip(os.sep) + os.sep)
                                                     for r in reads):
            dst = copy / "argv" / f"{i}-{os.path.basename(real)}"
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(real, str(dst))
            out.append(str(dst))
            continue
        out.append(a)
    return out


def _boxed(argv: List[str], copy: pathlib.Path, work: pathlib.Path, env: Dict[str, str], bwrap: str) -> List[str]:
    from agentic_core.sandbox import namespace as NS
    return NS.wrap(_staged(argv, copy), copy=copy, work=work, env=env, cwd=work, bwrap=bwrap)


def _frame(side: str, line: bytes) -> Dict[str, Any]:
    text = line.decode("utf-8", errors="replace").rstrip("\r\n")
    try:
        return {"from": side, "frame": json.loads(text)}
    except ValueError:
        return {"from": side, "line": text[:2000]}


def tap(frames_path: str, server: List[str]) -> int:
    """The relay the SDK's client starts as its server: `server` contained, each line passed on both ways and written
    to frames_path (one JSON object a line), until either side ends."""
    import threading
    import tempfile
    from agentic_core.sandbox import contain
    work = tempfile.mkdtemp(prefix="mcp-tap-")
    pipes = contain.spawn_pipes(list(server), str(ROOT), contain.scrubbed_env(work, {"PYTHONPATH": str(ROOT)}),
                                cpu_seconds=DRIVE_SECONDS, cap=wire.MAX_MESSAGE + 4096)
    lock = threading.Lock()
    out = open(frames_path, "a", encoding="utf-8", newline="\n")

    def note(side: str, line: bytes) -> None:
        with lock:
            out.write(json.dumps(_frame(side, line), ensure_ascii=False) + "\n")
            out.flush()

    def upward() -> None:
        while True:
            kind, raw = pipes.read_line(DRIVE_SECONDS)
            if kind != "line":
                return
            note("server", raw)
            sys.stdout.buffer.write(raw.rstrip(b"\r\n") + b"\n")
            sys.stdout.buffer.flush()
    th = threading.Thread(target=upward, daemon=True)
    th.start()
    try:
        for line in sys.stdin.buffer:
            if not line.strip():
                continue
            note("client", line)
            if not pipes.send(line.rstrip(b"\r\n")):
                break
    finally:
        pipes.close()
        th.join(5)
        out.close()
    return 0


def _frames(path: pathlib.Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def drive_sdk_client(client: Optional[List[str]] = None, *, seconds: float = DRIVE_SECONDS,
                     python: Optional[str] = None) -> Dict[str, Any]:
    """FU-2440 - the SDK's client against serve --reference, through the tap: {direction, frames, exit}. `client` is
    the client's argv before the server command it starts (default: this python running SDK_CLIENT). G77 (FU-3023):
    the client, the tap and the server all run inside the namespace box (network denied); where it cannot be made,
    nothing is started and {refused} says why."""
    from agentic_core.sandbox import contain
    box = _box()
    if not box["available"]:
        return {"direction": DIRECTIONS[0]["id"], "frames": [], "exit": None, "timed_out": False,
                "refused": BOX_REFUSED + str(box["why"])}
    py = python or sys.executable
    base, copy, work = _box_folders()
    try:
        if client is None:
            (work / "sdk_client.py").write_text(SDK_CLIENT, encoding="utf-8", newline="\n")
            client = [py, "-I", str(work / "sdk_client.py")]
        frames = work / "frames.jsonl"
        server = [py, "-I", str(ROOT / "scripts" / "mcp_conformance.py"), "tap", str(frames), "--",
                  py, "-m", "agentic_core.mcp.dispatch", "serve", "--reference"]
        env = contain.scrubbed_env(str(work))
        r = contain.run_argv(_boxed(list(client) + server, copy, work, env, box["bwrap"]), str(work), env, seconds,
                             cpu_seconds=int(seconds) + 5, address_mb=4096)
        return {"direction": DIRECTIONS[0]["id"], "frames": _frames(frames), "exit": r["exit"],
                "timed_out": r["timed_out"], "boxed": True}
    finally:
        import shutil
        shutil.rmtree(str(base), ignore_errors=True)


class _Taped:
    """A client's pipes with every line written and read kept, in order."""

    def __init__(self, pipes: Any, frames: List[Dict[str, Any]]) -> None:
        self.pipes, self.frames = pipes, frames

    def send(self, line: bytes) -> bool:
        self.frames.append(_frame("client", line))
        return self.pipes.send(line)

    def read_line(self, timeout: float):
        kind, raw = self.pipes.read_line(timeout)
        if kind == "line" and raw.strip():
            self.frames.append(_frame("server", raw))
        return kind, raw


def drive_platform_client(server: Optional[List[str]] = None, *, seconds: float = DRIVE_SECONDS,
                          arguments: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """FU-2441 - the platform's client (client._ask: its request writer and strict reader) against the SDK's example
    server (default: SDK_EXAMPLE_SERVER run with this python): tools/list, then tools/call of the first tool listed.
    {direction, frames, outcome, why}. G77 (FU-3023): the server runs inside the namespace box (network denied); where
    it cannot be made, nothing is started and the outcome is refused, with why."""
    import shutil
    import time
    from agentic_core.mcp import client as K
    from agentic_core.sandbox import contain
    box = _box()
    if not box["available"]:
        return {"direction": DIRECTIONS[1]["id"], "frames": [], "outcome": "refused",
                "why": BOX_REFUSED + str(box["why"])}
    base, copy, work = _box_folders()
    if server is None:
        (work / "sdk_server.py").write_text(SDK_EXAMPLE_SERVER, encoding="utf-8", newline="\n")
        server = [sys.executable, "-I", str(work / "sdk_server.py")]
    frames: List[Dict[str, Any]] = []
    out: Dict[str, Any] = {"direction": DIRECTIONS[1]["id"], "frames": frames, "outcome": "failed", "why": None}
    pipes = None
    try:
        env = contain.scrubbed_env(str(work))
        pipes = contain.spawn_pipes(_boxed(list(server), copy, work, env, box["bwrap"]), str(work), env,
                                    cpu_seconds=int(seconds) + 5, cap=wire.MAX_MESSAGE + K.FRAME_SLACK)
        taped = _Taped(pipes, frames)
        deadline = time.monotonic() + float(seconds)
        listed = K._ask(taped, 1, "tools/list", {}, deadline)
        tools = (listed.get("result") or {}).get("tools") if isinstance(listed.get("result"), dict) else None
        out["outcome"] = "listed"
        if isinstance(tools, list) and tools and isinstance(tools[0], dict) and isinstance(tools[0].get("name"), str):
            K._ask(taped, 2, "tools/call", {"name": tools[0]["name"], "arguments": dict(arguments or {"a": 2, "b": 3})},
               deadline)
            out["outcome"] = "called"
    except (TimeoutError, EOFError, OverflowError, ValueError) as e:
        out["why"] = str(e)[:200]
    finally:
        if pipes is not None:
            pipes.close()
        shutil.rmtree(str(base), ignore_errors=True)
    out["boxed"] = True
    return out


def sdk_identity() -> Dict[str, str]:
    """The SDK's version and its MIT notice, as the installed distribution ships them ("" when unread)."""
    import importlib.metadata as md
    try:
        dist = md.distribution(SDK_PACKAGE)
    except md.PackageNotFoundError:
        return {"version": "", "notice": ""}
    notice = ""
    for f in dist.files or []:
        if f.name.upper().startswith(("LICENSE", "LICENCE", "COPYING")):
            try:
                notice = f.read_text(encoding="utf-8")
                break
            except (OSError, UnicodeDecodeError):
                continue
    return {"version": dist.version, "notice": notice}


def record(argv: List[str], target: pathlib.Path = RECORD) -> int:
    box = _box()                            # review 1 of G77 (FU-3007): asked first, and the Owner told what to do
    if not box["available"]:
        print(BOX_REFUSED + str(box["why"]))
        print(BOX_WHERE)
        print("nothing was started or written;", NOT_RECORDED)
        return 2
    why = record_preconditions()
    if why:
        for w in why:
            print("refused:", w)
        print("nothing was written;", NOT_RECORDED)
        return 2
    waiting = [d for d in DIRECTIONS if not (ROOT / d["needs"]).exists()]
    for d in waiting:
        print(f"not recordable yet: {d['what']} - recordable once {d['recordable_after']} lands")
    if waiting:
        print("nothing was written;", NOT_RECORDED)
        return 2
    #  merged round G72 (FU-2440, FU-2441) - both drivers run; a direction that captured no frame writes nothing
    sessions = [drive_sdk_client(), drive_platform_client()]
    for s_ in sessions:                     # G77 (FU-3023): a driver that could not make the box started nothing
        if s_.get("refused") or s_.get("outcome") == "refused":
            print(s_.get("refused") or s_.get("why"))
    empty = [s["direction"] for s in sessions if not any("frame" in f for f in s["frames"])]
    if empty:
        print("refused: no frame was captured for " + ", ".join(empty) + "; nothing was written;", NOT_RECORDED)
        return 2
    from agentic_core import privacy_exposure as pe
    try:
        write_transcripts([{"direction": s["direction"], "frames": s["frames"]} for s in sessions], sdk_identity(),
                          identities(), target=target, markers=pe.load_markers())
    except RecordRefused as e:
        print("refused:", e, ";", NOT_RECORDED)
        return 2
    print(f"recorded {len(sessions)} direction(s) into {target.name}; recorded_by {RECORDED_BY}")
    return 0


# ------------------------------------------------------------------------------------------------------- the record
#  G149 (FU-3051, P14.10) - WHAT THE VENDORED REVISION SAYS OF HTTP, each rule by where the schema states it, beside what
#  agentic_core/mcp/remote.py does. A rule's words are read from the vendored file at every render and check: words not
#  found there refuse the record. Its guard (test_g149_safety.py) drives each `ours` on the app, over no socket
HTTP_RULES = (
    {"at": ("HeaderMismatchError", "description"), "words": "status code MUST be `400 Bad Request`", "error": -32020,
     "what": "a header that does not match the body, or a required one missing or malformed",
     "ours": "400 and -32020 for the version, method and name headers", "state": "conforms",
     "mended": "G149: it answered 400 with -32600, and -32022 when only the header named the revision"},
    {"at": ("RequestMetaObject", "properties", "io.modelcontextprotocol/protocolVersion", "description"),
     "words": "header; otherwise the server MUST return a `400 Bad Request`", "error": -32020,
     "what": "the MCP-Protocol-Version header equals the message's own version",
     "ours": "400 when it is absent, sent twice or another", "state": "conforms", "mended": None},
    {"at": ("UnsupportedProtocolVersionError", "description"), "words": "`400 Bad Request`", "error": -32022,
     "what": "a version the server does not serve", "ours": "400 and -32022, the versions served listed",
     "state": "conforms in its status and code; its data leaves out `requested` (see divergences)", "mended": None},
    {"at": ("MissingRequiredClientCapabilityError", "description"), "words": "`400 Bad Request`", "error": -32021,
     "what": "a request that needs a capability the client did not declare",
     "ours": "never raised: no method served needs a client's capability", "state": "does not arise", "mended": None},
    {"at": ("SubscriptionsListenRequest", "description"), "words": "Replaces the previous HTTP GET", "error": None,
     "what": "no GET endpoint in the revision", "ours": "GET is 405 and no event stream is offered",
     "state": "conforms", "mended": None},
    {"at": ("CacheableResult", "properties", "cacheScope", "description"),
     "words": "Caches MUST NOT be shared across", "error": None,
     "what": "a private answer is not shared by a cache", "ours": "Cache-Control: no-store on every answer",
     "state": "conforms (stricter: nothing is cached)", "mended": None},
)
HTTP_NOT_READ: Tuple[str, ...] = ()
#  G166 (FU-3051, P14.10) - THE TRANSPORT'S OWN PAGES, READ. The tree holds none of them: each is named by its place in the
#  publisher's repository, the commit it was read at, the sha256 of its bytes and the date, and a rule quotes only the few
#  words it rests on. What the server answers is not claimed here but driven: HTTP_DRIVEN is the table of what a real
#  client got over a real loopback socket, and test_g166_fu3051_ drives every row of it again on every run
HTTP_PAGES = {
    "repository": "modelcontextprotocol/modelcontextprotocol", "commit": "aa5ff743903c20d5e6af50f16eeb0418705ea063",
    "read_on": "2026-12-26",
    "pages": [
        {"id": "transport", "path": "docs/specification/2026-07-28/basic/transports/streamable-http.mdx",
         "sha256": "c51ecfeb62b154f300c19598b14a1949c88ea97358368da56a57cc54cfdc0562"},
        {"id": "basic", "path": "docs/specification/2026-07-28/basic/index.mdx",
         "sha256": "274e405d220d3a9a93e81fc787f7518ae942d0499390cd31b0e23a9206771c4a"},
        {"id": "caching", "path": "docs/specification/2026-07-28/server/utilities/caching.mdx",
         "sha256": "7fe6ef085068e64340cb2874c83c31a535992bcbe5d307a54c99cb7755dfa39b"},
        {"id": "transport_2025_11_25", "path": "docs/specification/2025-11-25/basic/transports.mdx",
         "sha256": "a247fdbb3cc25c805ef43124db18d9b60a56669b3e65bd163dffb76f4129dfc0"}]}
_G166 = "G166: "
HTTP_TRANSPORT = (
    {"page": "transport", "rule": "Mcp-Method is required on every request, Mcp-Name on tools/call and resources/read; one "
     "missing is a HeaderMismatch", "ours": "400 and -32020", "state": "conforms",
     "mended": _G166 + "an absent one was let through"},
    {"page": "transport", "rule": "a name sent as =?base64?...?= is decoded before it is compared", "ours": "decoded; one "
     "that does not decode is 400 and -32020", "state": "conforms",
     "mended": _G166 + "an encoded name that matched was refused as a mismatch"},
    {"page": "transport", "rule": "a method not implemented is 404 with -32601", "ours": "404 and -32601",
     "state": "conforms", "mended": _G166 + "it was 200 with -32601"},
    {"page": "basic", "rule": "a request without a required _meta field is -32602, and over HTTP 400",
     "ours": "400 and -32602", "state": "conforms", "mended": _G166 + "one without clientCapabilities was 200"},
    {"page": "caching", "rule": "cacheScope public says the answer holds nothing of one user's and any cache may share it",
     "ours": "private on every answer of a grant's surface; public on the reference surface's fixed text and discover",
     "state": "conforms", "mended": _G166 + "a person's own records said public (over HTTP and over stdio)"},
    {"page": "transport", "rule": "a session id beside a 2026-07-28 request is ignored and none is minted",
     "ours": "ignored; none is answered", "state": "conforms", "mended": _G166 + "one not open was 404"},
    {"page": "transport", "rule": "an accepted notification is 202 with no body", "ours": "202, empty",
     "state": "conforms", "mended": None},
    {"page": "transport", "rule": "an Origin that is present and invalid is 403", "ours": "403; and a missing one is 403 too",
     "state": "deviates, stricter: the page lets a request with no Origin through",
     "why": "every remote client is listed by the Owner with its one Origin, and a request that names none is no listed "
            "client's. A client that sends none by itself (the official one) must be given its Origin to send", "mended": None},
    {"page": "transport", "rule": "a server of this revision alone answers GET and DELETE 405", "ours": "GET is 405; DELETE "
     "ends a 2025-11-25 session", "state": "deviates, by design: both revisions are served",
     "why": "DELETE is the 2025-11-25 page's own way to end a session, and touches nothing of a 2026-07-28 client's",
     "mended": None},
    {"page": "basic", "rule": "every result should name the server in its _meta", "ours": "server/discover alone does",
     "state": "deviates: a should, not kept", "why": "the page itself says the name is for display and never relied on",
     "mended": None},
    {"page": "transport_2025_11_25", "rule": "a request without the session it needs is 400, one naming an ended session is "
     "404", "ours": "400; 404, another token's session alike", "state": "conforms", "mended": None},
    {"page": "transport_2025_11_25", "rule": "GET is an event stream or 405", "ours": "405", "state": "conforms",
     "mended": None},
)
#  what a client got: (what was sent, whose, the HTTP status, the JSON-RPC error's code or None)
HTTP_DRIVEN = (
    ("server/discover", "honest", 200, None), ("tools/list", "honest", 200, None),
    ("resources/read of the person's own entities", "honest", 200, None),
    ("the same read, its name header in the Base64 form", "honest", 200, None),
    ("the same read, an ended session's id beside it", "honest", 200, None),
    ("a 2025-11-25 session: initialize, a list, and DELETE", "honest", 204, None),
    ("a notification", "honest", 202, None),
    ("no Origin", "hostile", 403, None), ("another site's Origin", "hostile", 403, None),
    ("another Host", "hostile", 403, None),
    ("no key", "hostile", 401, None), ("a made-up key", "hostile", 401, None), ("a key its person ended", "hostile", 401, None),
    ("no version header", "hostile", 400, -32020), ("a version header that is not the message's", "hostile", 400, -32020),
    ("a version not served", "hostile", 400, -32022), ("no method header", "hostile", 400, -32020),
    ("a version header sent twice", "hostile", 400, -32020), ("a path with a slash too many", "hostile", 404, None),
    ("another method in the header", "hostile", 400, -32020), ("a read with no name header", "hostile", 400, -32020),
    ("a read with another name in the header", "hostile", 400, -32020),
    ("a name header that does not decode", "hostile", 400, -32020),
    ("no client capabilities", "hostile", 400, -32602), ("a method not served", "hostile", 404, -32601),
    ("a 2025-11-25 list with no session", "hostile", 400, -32602),
    ("a session ended and used again", "hostile", 404, None), ("another person's session", "hostile", 404, None),
    ("a body over the limit", "hostile", 413, None), ("a body that is not JSON", "hostile", 400, -32700),
    ("a batch", "hostile", 400, -32600), ("a body not said to be JSON", "hostile", 415, None),
    ("GET", "hostile", 405, None),
)
#  the official client's own run, over loopback, in a throwaway environment outside the repository. test_g166_fu3051_ makes
#  the run again, and holds it to `got`, wherever MCP_SDK_PYTHON names such an environment's python; elsewhere this is a
#  record of the day's run and the test says so
HTTP_OFFICIAL: Dict[str, Any] = {
    "package": SDK_PACKAGE, "version": "2.3.0", "on": "2026-12-26",
    "where": "a throwaway environment outside the repository, on a machine whose network was the loopback alone; the "
             "product's own environments never hold it, and this run is not the Owner's recording (transcripts)",
    "did": "signed in with a made-up person's key; listed the tools and resources, read the person's own entities, and "
           "called a tool there is none of, in each of its modes",
    "driven_again": "only where MCP_SDK_PYTHON names a python that holds the client; anywhere else this is that day's run "
                    "and no guard drives it",
    "got": {
        **{m: {"protocol": dispatch.MODERN, "resources": True, "read": True, "unknown_tool": -32602, "statuses": [200]}
           for m in ("auto", dispatch.MODERN)},
        "legacy": {"protocol": dispatch.LEGACY, "resources": True, "read": True, "unknown_tool": -32602,
                   "statuses": [200, 202, 204, 405]},
        "auto, given no Origin": {"ended": "refused", "statuses": [403]}},
    "library_move": "less needed: the official client reads this server whole in both revisions with no library here, and "
                    "each fault found was mended in place (FU-3050 is not decided by this)"}


def http_section() -> Dict[str, Any]:
    from agentic_core.interop import versions
    path = ROOT / "agentic_core/interop/schemas/mcp" / dispatch.MODERN / "schema.json"
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    versions.schema("MCP")                                  # refused unless the file is the register's own
    defs, rules = json.loads(raw.decode("utf-8"))["$defs"], []
    for r in HTTP_RULES:
        at: Any = defs
        for k in r["at"]:
            at = at[k]
        if r["words"] not in " ".join(str(at).split()):
            raise ValueError(f"the vendored revision does not say {r['words']!r} at {'/'.join(r['at'])}")
        rules.append({**r, "at": "$defs/" + "/".join(r["at"])})
    return {"about": ("Remote access (agentic_core/mcp/remote.py, off) read against what the vendored 2026-07-28 schema "
                      "says of HTTP (G149) and against the published transport pages, and driven over a loopback socket "
                      "with an honest client, a hostile one and the official one (G166, FU-3051), on 26 Dec 2026."),
            "read_from": {"file": path.relative_to(ROOT).as_posix(), "sha256": hashlib.sha256(raw).hexdigest()},
            "rules": rules, "not_read": list(HTTP_NOT_READ), "pages": HTTP_PAGES,
            "transport": [dict(r) for r in HTTP_TRANSPORT],
            "driven": [{"sent": a, "client": b, "status": c, "error": d} for a, b, c, d in HTTP_DRIVEN],
            "official_client": HTTP_OFFICIAL}


def rendered(transcripts: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    fixtures = []
    for name in SESSIONS:
        text = fixture_text(name)
        entries = fixture_entries(text)
        fixtures.append({"file": f"integration_tests/fixtures/mcp_transcripts/{name}.json",
                         "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                         "about": SESSIONS[name]["about"], "conforming": SESSIONS[name]["conforming"],
                         "client_frames": sum(1 for e in entries if "client" in e),
                         "server_frames": sum(1 for e in entries if "server" in e)})
    oracle_bytes = ORACLE.read_text(encoding="utf-8").encode("utf-8") if ORACLE.exists() else b""   # line ends as read
    return {
        "about": ("The conformance record of the platform's MCP protocol core (agentic_core/mcp/wire.py, dispatch.py; "
                  "W2902, MCP-A02, P14.2). Written by scripts/mcp_conformance.py render; check holds it. The fixtures "
                  "are this script's own client against serve --reference, validated against the official types; "
                  "the transcripts are the Owner's recording with the official SDK (OD-M3), and until it is made "
                  "they read not recorded and claim nothing."),
        "transport": "stdio only: the process an MCP host on the Owner's machine starts; no port is listened on and "
                     "nothing connects outward",
        "protocol": {
            "served_stateless": dispatch.MODERN,
            "handshake_for_the_sdk_reference_client_only": dispatch.LEGACY,
            "other_revisions": "a fixed error (-32022) listing the revisions served; never a silent downgrade",
            "client_info": "self-asserted and never read: it selects no path and no permission",
            "methods": {dispatch.MODERN: list(dispatch.MODERN_METHODS), dispatch.LEGACY: list(dispatch.LEGACY_METHODS),
                        "notifications": list(dispatch.SERVED_NOTIFICATIONS)},
            "refused_methods": list(dispatch.REFUSED_METHODS),
            "everything_else": "-32601; an unknown notification is dropped and counted against the flood limits",
        },
        "limits": {"max_message_bytes": wire.MAX_MESSAGE, "max_depth": wire.MAX_DEPTH,
                   "max_id_chars": wire.MAX_ID_CHARS, "max_abs_int_id": "less than 2**53",
                   "max_int_digits": wire.MAX_INT_DIGITS, "notifications_per_second": wire.NOTES_PER_SECOND,
                   "notifications_per_session": wire.NOTES_PER_SESSION, "requests_in_flight": 1,
                   "batches": "refused (-32600, id null)",
                   "errors": "the request's id (null when it could not be read) and a fixed code and message only"},
        "fixed_errors": {k: {"code": c, "message": m} for k, (c, m) in wire.ERRORS.items()},
        "oracle": {"package": ORACLE_PACKAGE, "version": ORACLE_VERSION, "group": "dev", "licence": "MIT",
                   "lock_hashes": _lock_hashes(),
                   "pinned_until": "the 2026-12-15 protocol revision changes KNOWN_PROTOCOL_VERSIONS (P14.14)",
                   "vendored_schemas": {"file": "integration_tests/fixtures/mcp_transcripts/oracle_schemas.json",
                                        "sha256": hashlib.sha256(oracle_bytes).hexdigest(),
                                        "why": "CI installs the runtime pins only; the schemas rendered from the "
                                               "pinned mcp-types validate there, and where the dev group is "
                                               "installed check also validates with mcp_types itself and holds the "
                                               "vendored schemas equal to a fresh rendering"}},
        "divergences": [
            {"what": "-32022's data lists the revisions served and not the one requested",
             "why": "an error echoes only the id (S2d); the 2026-07-28 schema's UnsupportedProtocolVersionError "
                    "names `requested`, so these errors validate as JSON-RPC errors, not as that wrapper"},
            {"what": "ping is served at 2025-11-25 only", "why": "the 2026-07-28 revision defines no ping"},
        ],
        "http": http_section(),
        "fixtures": fixtures,
        "transcripts": transcripts if transcripts is not None else {
            "state": NOT_RECORDED,
            "recorded_by": None,
            "directions": [dict(d, state="not recorded (the Owner's step)") for d in DIRECTIONS],
            "sdk_notice": None,
            "sessions": [],
        },
        "test_matrix": {
            "about": ("each MCP guard, by the prefix its tests carry, against the protocol surface it drives (MCP-A06, "
                      "read by V09); check is red when a row names a guard no test of integration_tests/ defines"),
            "rows": [{"guard": g, "item": item, "drives": drives} for g, item, drives in TEST_MATRIX],
        },
    }


def defined_guards(guards: List[str], tests: Optional[pathlib.Path] = None) -> Dict[str, List[str]]:
    """FU-2947 - each guard prefix and the test files of integration_tests/ that define a test carrying it."""
    folder = tests or (ROOT / "integration_tests")
    texts = {f.name: f.read_text(encoding="utf-8", errors="replace") for f in sorted(folder.glob("test_*.py"))}
    return {g: sorted(n for n, x in texts.items() if re.search(r"^def " + re.escape(g) + r"\w*\(", x, re.M))
            for g in guards}


def guard_problems(doc: Optional[Dict[str, Any]] = None, tests: Optional[pathlib.Path] = None) -> List[str]:
    """FU-2947 - each test_matrix row naming a guard no test defines (and a matrix naming no guard)."""
    m = (doc if doc is not None else rendered()).get("test_matrix")
    rows = m.get("rows") if isinstance(m, dict) else None
    if not isinstance(rows, list) or not rows:
        return ["the test matrix is missing or names no guard"]
    names = [str((r or {}).get("guard") if isinstance(r, dict) else r) for r in rows]
    have = defined_guards(names, tests)
    return [f"the test matrix names {g!r}, which no test of integration_tests/ defines" for g in names if not have[g]]


def render(with_oracle: bool) -> int:
    FIXTURES.mkdir(parents=True, exist_ok=True)
    if with_oracle:
        ORACLE.write_text(json.dumps(oracle_schemas(), indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    for name in SESSIONS:
        (FIXTURES / f"{name}.json").write_text(fixture_text(name), encoding="utf-8", newline="\n")
    keep = None
    if RECORD.exists():
        keep = json.loads(RECORD.read_text(encoding="utf-8")).get("transcripts")
    RECORD.write_text(json.dumps(rendered(keep), indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {len(SESSIONS)} fixtures and docs/MCP_CONFORMANCE.json")
    return 0


def transcripts_problems(t: Any) -> List[str]:
    """The transcripts section says only what was done: unrecorded reads NOT_RECORDED with no recorder, no notice and
    no session; recorded carries the script's recorder, the SDK's MIT notice and at least one session."""
    p = []
    if not isinstance(t, dict):
        return ["the transcripts section is missing"]
    if t.get("state") == NOT_RECORDED:
        if t.get("recorded_by") is not None or t.get("sdk_notice") is not None or t.get("sessions"):
            p.append("an unrecorded section carries a recorder, a notice or a session")
    elif t.get("state") == "recorded":
        if t.get("recorded_by") != RECORDED_BY:
            p.append("recorded_by is not the script's own words")
        if "MIT License" not in ((t.get("sdk_notice") or {}).get("text") or ""):
            p.append("the SDK's MIT notice is not carried")
        if not t.get("sessions"):
            p.append("recorded, with no session")
    else:
        p.append("the state is neither recorded nor " + NOT_RECORDED)
    if t.get("state") != "recorded" and "conformant" in json.dumps(t).lower():
        p.append("an unrecorded section says conformant")
    return p


def check(record_path: Optional[pathlib.Path] = None) -> Tuple[int, List[str]]:
    """The offline check (see the module). merged round G85 (FU-2865): record_path reads another copy of the record
    (a guard's), so a transcript record wrote is replayed by the same check that holds the tree's."""
    rec = pathlib.Path(record_path) if record_path is not None else RECORD
    problems: List[str] = []
    if not SESSIONS or not any((FIXTURES / f"{name}.json").is_file() for name in SESSIONS):
        return 2, ["examined nothing: no fixture transcript could be read, so nothing was replayed or validated "
                   "(render writes them)"]
    if not ORACLE.exists():
        return 1, ["the vendored oracle schemas are missing (render --oracle with the dev group installed)"]
    schemas = json.loads(ORACLE.read_text(encoding="utf-8"))
    if schemas.get("version") != ORACLE_VERSION or schemas.get("lock_hashes") != _lock_hashes():
        problems.append("the vendored schemas were not rendered from the mcp-types the lock pins")
    official = _official()
    if official is not None and oracle_schemas() != schemas:
        problems.append("the vendored schemas differ from a fresh rendering of the installed mcp-types")
    for name, sess in SESSIONS.items():
        f = FIXTURES / f"{name}.json"
        want = fixture_text(name)
        if not f.exists() or f.read_text(encoding="utf-8") != want:
            problems.append(f"{f.name}: the replay does not give the fixture back byte for byte")
        entries = fixture_entries(want)
        problems += [f"{f.name}: {p}" for p in validate_transcript(entries, sess["conforming"], schemas, official)]
        left = leftovers(want, {"home": [], "user": [], "host": []})
        if left:
            problems.append(f"{f.name}: carries {', '.join(left)}")
    if not rec.exists():
        problems.append("docs/MCP_CONFORMANCE.json is missing (render)")
    else:
        doc = json.loads(rec.read_text(encoding="utf-8"))
        t = doc.get("transcripts")
        problems += transcripts_problems(t)
        if doc != rendered(t):
            problems.append("docs/MCP_CONFORMANCE.json is not what render writes (run render)")
        problems += guard_problems(doc)                                     # FU-2947 (merged round G72)
        if isinstance(t, dict) and t.get("state") == "recorded":
            for s in t.get("sessions") or []:
                left = leftovers(json.dumps(s, ensure_ascii=False), {"home": [], "user": [], "host": []})
                if left:
                    problems.append(f"a recorded transcript carries {', '.join(left)}")
                entries = [{"client": fr["frame"]} if fr.get("from") == "client" else {"server": fr["frame"]}
                           for fr in s.get("frames") or [] if isinstance(fr, dict) and "frame" in fr]
                ours = s.get("direction") != DIRECTIONS[1]["id"]          # G85 (FU-3020): whose server answered
                problems += [f"recorded {s.get('direction')}: {p}"
                             for p in validate_transcript(entries, True, schemas, official, server_is_ours=ours)]
    return (1 if problems else 0), problems


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    r = sub.add_parser("render")
    r.add_argument("--oracle", action="store_true", help="also re-render the vendored schemas (needs mcp-types)")
    sub.add_parser("record")
    tp = sub.add_parser("tap", help="the relay the SDK's client starts as its server (record's, never by hand)")
    tp.add_argument("frames")
    tp.add_argument("server", nargs=argparse.REMAINDER)
    a = ap.parse_args(argv)
    if a.cmd == "tap":
        server = a.server[1:] if a.server[:1] == ["--"] else a.server
        return tap(a.frames, server)
    if a.cmd == "render":
        return render(a.oracle)
    if a.cmd == "record":
        return record([])
    code, problems = check()
    t = json.loads(RECORD.read_text(encoding="utf-8")).get("transcripts") if RECORD.exists() else {}
    print("oracle:", "the vendored schemas and mcp_types " + ORACLE_VERSION if _official() is not None
          else "the vendored schemas (mcp-types, the dev group, is not installed here)")
    print(f"fixtures: {len(SESSIONS)} replayed and validated" if not problems else "problems:")
    for p in problems:
        print("  -", p)
    print(NOT_RECORDED if (t or {}).get("state") != "recorded" else "transcripts: recorded by " + RECORDED_BY)
    return code


if __name__ == "__main__":
    sys.exit(main())
