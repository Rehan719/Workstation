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
                        official: Any = None) -> List[str]:
    """Each server frame against the oracle: a result by the (method, revision) of the request it answers, an error
    as a JSON-RPC error whose id is the request's (or null); in a conforming session each client frame as the
    client request or notification it is. Returns the problems (empty: every frame validated)."""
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


def record(argv: List[str]) -> int:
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
    #  each direction's driver is its own round's (MCP-A03 and MCP-A04 add them here); with both landed and no driver
    #  this says so rather than writing anything
    print("refused: the drivers for the two directions are not in this script yet; nothing was written;",
          NOT_RECORDED)
    return 2


# ------------------------------------------------------------------------------------------------------- the record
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
        "fixtures": fixtures,
        "transcripts": transcripts if transcripts is not None else {
            "state": NOT_RECORDED,
            "recorded_by": None,
            "directions": [dict(d, state="not recorded (the Owner's step)") for d in DIRECTIONS],
            "sdk_notice": None,
            "sessions": [],
        },
        "test_matrix": None,
    }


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


def check() -> Tuple[int, List[str]]:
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
    if not RECORD.exists():
        problems.append("docs/MCP_CONFORMANCE.json is missing (render)")
    else:
        doc = json.loads(RECORD.read_text(encoding="utf-8"))
        t = doc.get("transcripts")
        problems += transcripts_problems(t)
        if doc != rendered(t):
            problems.append("docs/MCP_CONFORMANCE.json is not what render writes (run render)")
        if isinstance(t, dict) and t.get("state") == "recorded":
            for s in t.get("sessions") or []:
                left = leftovers(json.dumps(s, ensure_ascii=False), {"home": [], "user": [], "host": []})
                if left:
                    problems.append(f"a recorded transcript carries {', '.join(left)}")
                entries = [{"client": fr["frame"]} if fr.get("from") == "client" else {"server": fr["frame"]}
                           for fr in s.get("frames") or [] if isinstance(fr, dict) and "frame" in fr]
                problems += [f"recorded {s.get('direction')}: {p}"
                             for p in validate_transcript(entries, True, schemas, official)]
    return (1 if problems else 0), problems


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    r = sub.add_parser("render")
    r.add_argument("--oracle", action="store_true", help="also re-render the vendored schemas (needs mcp-types)")
    sub.add_parser("record")
    a = ap.parse_args(argv)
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
