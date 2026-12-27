"""G85 (merged round): MCP 4 and the protocol register. Rows FU-3019, FU-3020, FU-2865, FU-3007 (P14.9), FU-3022
(P14.13), FU-2866 (P14.14), FU-2867 (P17.13), FU-2869 (P17.36), FU-3021 (P15.14) and FU-3024 (P14.8's completion
record).

One guard per row (test_g85_fu<row>_), each driving its ACCEPT. Nothing connects outward and nothing is fetched: the
published MCP schema, the A2A proto and the commerce release are stand-ins written here (the real files are the Owner's
to vendor at Sitting 2, act 6). The model-name shapes the examples rule removes are made at run time from pieces, so
this file names no model. The vendoring legs run on a copy of the register (test_g13_protocols._copy_tree), never the
tree's. FU-3021's box is made only where bubblewrap and Node are present; its structure is held everywhere."""
from __future__ import annotations

import importlib.util
import io
import json
import os
import pathlib
import subprocess
import sys
import textwrap
from contextlib import redirect_stdout

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))
RULED_SHA = "ef70b61f99b6d2e5e3b46863822eab08dff6a45bedc7a08914e0e5b133f40203"
RULED_COMMIT = "5f5440bb26a62e2cf3440b92da5a667efa03b267"
#  model-name shapes, made from pieces (this file names none)
SHAPE_A = "cl" + "aude-3-5-sonnet"
SHAPE_B = "gp" + "t-4o-mini"
SHAPE_C = "ll" + "ama3.1:8b"


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _conf():
    return _load("g85_mcp_conformance", "scripts/mcp_conformance.py")


def _pr():
    return _load("g85_protocol_register", "scripts/protocol_register.py")


def _tree(tmp_path, edit=None, pending=()):
    """A copy of the register (G13's helper) with the generator beside it; `edit(rows)` changes the copy's rows;
    `pending` puts namespaces back to pending in the copy (W3485: the Owner has vendored MCP and A2A's proto)."""
    import test_g13_protocols as G13
    from agentic_core.interop import versions as V
    root = G13._copy_tree(tmp_path, pending=pending)
    gen = root / V.GENERATOR_REL
    gen.parent.mkdir(parents=True, exist_ok=True)
    gen.write_bytes((ROOT / V.GENERATOR_REL).read_bytes())
    if edit is not None:
        reg = json.loads((root / V.REGISTER_REL).read_text(encoding="utf-8"))
        edit({r["namespace"]: r for r in reg["rows"]})
        (root / V.REGISTER_REL).write_text(json.dumps(reg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return root


def _isolated(monkeypatch, tmp_path):
    """The vendor's lock file under this test's own data root."""
    from agentic_core import config
    monkeypatch.setattr(config, "data_path", lambda *p: tmp_path.joinpath("data", *p))
    (tmp_path / "data" / "interop").mkdir(parents=True, exist_ok=True)


#  the 2026-07-28 result shapes (as serve --reference answers them; the pinned types require each key)
LISTED = {"tools": [], "resultType": "complete", "cacheScope": "public", "ttlMs": 0}
CALLED = {"content": [{"type": "text", "text": "5"}], "isError": False, "resultType": "complete"}


class _Pipes:
    """A stand-in for contain's pipes: what the client sends is kept; each answer is handed back in turn."""

    def __init__(self, answers):
        self.sent, self.answers = [], list(answers)

    def send(self, line):
        self.sent.append(json.loads(line))
        return True

    def read_line(self, timeout):
        if not self.answers:
            return "end", b""
        return "line", json.dumps(self.answers.pop(0)).encode("utf-8")


# ═══ FU-3019 (P14.9) - the client's envelope ═════════════════════════════════════════════════════════════════════════

def test_g85_fu3019_the_clients_envelope_carries_every_key_the_pinned_types_require_of_a_request():
    """ACCEPT: the client's request envelope carries every key the pinned 2026-07-28 types require (clientCapabilities
    among them), checked against oracle_schemas.json; the driver's record then reads tools/list answered. Held: the
    envelope's keys are exactly the oracle's required list for a request's _meta; each frame _ask writes validates as
    the client request it is (tools/list and tools/call at 2026-07-28); the old envelope (the version alone) does not."""
    import jsonschema
    from agentic_core.mcp import client as K
    C = _conf()
    schemas = json.loads(C.ORACLE.read_text(encoding="utf-8"))
    req = schemas["requests"]["tools/list 2026-07-28"]
    required = req["$defs"]["RequestMetaObject"]["required"]
    assert sorted(K.ENVELOPE_KEYS) == sorted(required) and sorted(K.envelope()) == sorted(required), required
    assert K.envelope() == {K.META_VERSION: "2026-07-28", K.META_CAPABILITIES: {}}
    assert K.envelope() is not K.envelope()                                      # a fresh one per request
    pipes = _Pipes([{"jsonrpc": "2.0", "id": 1, "result": dict(LISTED, tools=[])},
                    {"jsonrpc": "2.0", "id": 2, "result": dict(CALLED)}])
    import time
    K._ask(pipes, 1, "tools/list", {}, time.monotonic() + 5)
    K._ask(pipes, 2, "tools/call", {"name": "add", "arguments": {"a": 2, "b": 3}}, time.monotonic() + 5)
    for frame in pipes.sent:
        key = f"{frame['method']} 2026-07-28"
        errs = list(jsonschema.Draft202012Validator(schemas["requests"][key]).iter_errors(frame))
        assert errs == [], (key, errs[0].message if errs else None)
    old = dict(pipes.sent[0], params={"_meta": {K.META_VERSION: "2026-07-28"}})
    assert list(jsonschema.Draft202012Validator(req).iter_errors(old)), "the version alone validates"
    #  the transcript check reads the platform's own frames as requests: the envelope passes, the old one does not
    entries = [{"client": pipes.sent[0]}, {"server": {"jsonrpc": "2.0", "id": 1, "result": dict(LISTED, tools=[])}}]
    assert C.validate_transcript(entries, True, schemas, None, server_is_ours=False) == []
    bad = [{"client": old}, entries[1]]
    assert C.validate_transcript(bad, True, schemas, None, server_is_ours=False), "the old envelope reads whole"


# ═══ FU-3020 and FU-2865 (P14.9) - check's two directions, and a recorded transcript replayed ══════════════════════

def _sessions():
    """A recorded stand-in session of each direction: the SDK direction is serve --reference driven in process by the
    scripted 2025-11-25 client (the handshake the SDK's client uses); the platform direction is the platform's own
    client frames (client._ask) answered as the SDK's example server answers, its refusal in its own words."""
    import time
    from agentic_core.mcp import client as K
    C = _conf()
    sdk = [{"from": "client", "frame": e["client"]} if "client" in e else {"from": "server", "frame": e["server"]}
           for e in C.replay(C.SESSIONS["legacy"]["client"])]
    answers = [{"jsonrpc": "2.0", "id": 1, "result": dict(LISTED, tools=[{
                    "name": "add", "description": "Add two numbers", "inputSchema": {"type": "object"}}])},
               {"jsonrpc": "2.0", "id": 2, "error": {"code": -32602,
                                                     "message": "Invalid params: the SDK's own words for a refusal"}}]
    pipes = _Pipes(list(answers))
    K._ask(pipes, 1, "tools/list", {}, time.monotonic() + 5)
    K._ask(pipes, 2, "tools/call", {"name": "add", "arguments": {"a": 2, "b": 3}}, time.monotonic() + 5)
    plat = []
    for sent, got in zip(pipes.sent, answers):
        plat += [{"from": "client", "frame": sent}, {"from": "server", "frame": got}]
    return [{"direction": C.DIRECTIONS[0]["id"], "frames": sdk}, {"direction": C.DIRECTIONS[1]["id"], "frames": plat}]


def test_g85_fu3020_check_reads_the_platform_client_directions_server_frames_against_the_official_schemas_only():
    """ACCEPT: check validates the platform-client direction's CLIENT frames against the official types as requests and
    its server frames against the official result and error schemas only (not the fixed pairs), with a guard on a
    recorded stand-in session of each direction. Held: the SDK server's own refusal (-32602, its own words) passes in
    that direction and is still a problem where the server is serve --reference; a result that is not the official
    shape is a problem in either; the SDK direction keeps the fixed pairs."""
    C = _conf()
    schemas = json.loads(C.ORACLE.read_text(encoding="utf-8"))
    sdk, plat = _sessions()

    def entries(s):
        return [{"client": f["frame"]} if f["from"] == "client" else {"server": f["frame"]} for f in s["frames"]]
    assert C.validate_transcript(entries(plat), True, schemas, None, server_is_ours=False) == []
    ours = C.validate_transcript(entries(plat), True, schemas, None, server_is_ours=True)
    assert any("fixed pairs" in p for p in ours), ours
    assert C.validate_transcript(entries(sdk), True, schemas, None) == []
    #  a result that is not the official shape (tools/list with no tools list) is a problem whoever's server answered
    broken = entries(plat)
    broken[1] = {"server": {"jsonrpc": "2.0", "id": 1, "result": {"tools": "none"}}}
    assert C.validate_transcript(broken, True, schemas, None, server_is_ours=False)
    #  an error that is not a JSON-RPC error, or answers no request asked, is a problem in the platform direction too
    stray = entries(plat) + [{"server": {"jsonrpc": "2.0", "id": 99, "error": {"code": -1, "message": "x"}}}]
    assert any("no request asked" in p for p in C.validate_transcript(stray, True, schemas, None, server_is_ours=False))
    #  check itself picks the rule by the recorded direction (the source, not only the function)
    src = (ROOT / "scripts" / "mcp_conformance.py").read_text(encoding="utf-8")
    assert 'ours = s.get("direction") != DIRECTIONS[1]["id"]' in src and "server_is_ours=ours" in src


def test_g85_fu2865_a_transcript_record_writes_for_each_direction_is_replayed_by_check(tmp_path):
    """ACCEPT (finished here): the two drivers G72 built record a transcript that check replays. G72's guards drive each
    driver red then green on a made-up server inside the box (test_fu2440_, test_fu2441_); here a stand-in session of
    each direction is written by record's own writer (write_transcripts) into a copy of the record, and check, pointed at
    that copy, replays and validates every frame: whole. A frame of the wrong shape in the copy turns check red; the
    tree's record is untouched and still reads not recorded."""
    C = _conf()
    target = tmp_path / "MCP_CONFORMANCE.json"
    target.write_text(C.RECORD.read_text(encoding="utf-8"), encoding="utf-8")
    doc = C.write_transcripts(_sessions(), {"version": "0-stand-in", "notice": "MIT License (a stand-in's words)"},
                              {"home": [], "user": [], "host": []}, target=target, markers=[])
    assert doc["transcripts"]["state"] == "recorded" and len(doc["transcripts"]["sessions"]) == 2
    code, problems = C.check(target)
    assert (code, problems) == (0, []), problems
    bad = json.loads(target.read_text(encoding="utf-8"))
    bad["transcripts"]["sessions"][1]["frames"][1]["frame"]["result"] = {"tools": "none"}
    target.write_text(json.dumps(bad, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    code, problems = C.check(target)
    assert code == 1 and any("recorded platform_client_to_sdk_example_server" in p for p in problems), problems
    tree = json.loads(C.RECORD.read_text(encoding="utf-8"))["transcripts"]
    assert tree["state"] == C.NOT_RECORDED and C.check()[0] == 0


# ═══ FU-3007 (P14.9) - where the Owner's record runs ═════════════════════════════════════════════════════════════════

def test_g85_fu3007_the_owners_record_step_says_where_record_runs_in_the_words_of_records_own_refusal(
        monkeypatch, tmp_path):
    """ACCEPT: the Owner's step says where record runs (a Linux worker with bubblewrap, or the Windows machine's Linux
    layer); a guard holds the step's words to the drivers' refusal. Held: where the box cannot be made, record prints
    the refusal and BOX_WHERE first, starts nothing and writes nothing; Sitting 1 act 3 names every condition BOX_WHERE
    names (bubblewrap 0.8 or later, the two worker settings, WSL, the venv made there)."""
    C = _conf()
    sit = (ROOT / "docs" / "OWNER_SITTINGS.md").read_text(encoding="utf-8")
    act3 = next(ln for ln in sit.splitlines() if ln.startswith("| 3 | The MCP protocol test runs"))
    for words in ("bubblewrap 0.8 or later", "WS_LOOP_WORKER=on", "WS_MACHINE_ROLE=worker", "WSL",
                  "scripts/mcp_conformance.py record", "refused"):
        assert words in act3, words
        assert words in C.BOX_WHERE + C.BOX_REFUSED + "scripts/mcp_conformance.py record", words
    monkeypatch.setattr(C, "_box", lambda: {"available": False, "why": "not evaluable here: a stand-in", "bwrap": None})
    started = []
    monkeypatch.setattr(C, "drive_sdk_client", lambda *a, **k: started.append("sdk"))
    monkeypatch.setattr(C, "drive_platform_client", lambda *a, **k: started.append("platform"))
    before = C.RECORD.read_bytes()
    out = io.StringIO()
    with redirect_stdout(out):
        code = C.record([])
    said = out.getvalue()
    assert code == 2 and started == [] and C.RECORD.read_bytes() == before
    assert said.index(C.BOX_REFUSED) < said.index(C.BOX_WHERE) and C.NOT_RECORDED in said


# ═══ FU-3022 (P14.13) - a credential named by its one name ═══════════════════════════════════════════════════════════

def test_g85_fu3022_servers_check_refuses_a_credential_ref_that_is_not_the_rows_own_machine_variable():
    """ACCEPT: servers.check refuses a credential_ref that is not credential_name(its id), the template fills that name,
    and the Owner's resume note names the variable to set. Held: the row's own WS_MCP_CREDENTIAL_<ROW ID> is read
    whole; another row's name, a plain name, a switch's name and a name for an id credential_name refuses are each
    refused by the reader, not first at the launch; from_template(credential=True) fills the name; the note names it
    and never a value."""
    import copy
    from agentic_core.mcp import connectors as X, servers as SV
    from agentic_core.sandbox import contain
    doc = json.loads((ROOT / "docs" / "MCP_SERVERS.json").read_text(encoding="utf-8"))
    base = copy.deepcopy(doc["rows"][0])

    def read(row):
        return SV.check({"changed_by": "a test", "rows": [row]})
    own = contain.credential_name(base["id"])
    assert own == "WS_MCP_CREDENTIAL_" + base["id"].upper()
    assert read(dict(base, credential_ref=own)) and read(dict(base, credential_ref=None))
    for other in ("WS_MCP_CREDENTIAL_REF_SLOW", "SOME_SERVICE_NAME", "MCP_CLIENT"):
        with pytest.raises(SV.Malformed, match="credential_ref is null or exactly " + own):
            read(dict(base, credential_ref=other))
    #  a long id's own name (32 characters or more) is a name, not a key's value; a key's value there is still refused
    long_row = dict(base, id="ref_echo_with_a_long_id")
    assert read(dict(long_row, credential_ref=contain.credential_name(long_row["id"])))
    with pytest.raises(SV.Malformed, match="looks like a key"):
        read(dict(base, credential_ref="WS_MCP_CREDENTIAL_" + "Q7" * 20 + "x"))
    #  the name is the id's own, upper case: a row's id changed, its old name is refused
    with pytest.raises(SV.Malformed, match="exactly WS_MCP_CREDENTIAL_REF_ECHO2"):
        read(dict(base, id=base["id"] + "2", credential_ref=own))
    tools = [{"name": "list_items", "input_schema": {"type": "object", "properties": {}}}]
    row = X.from_template("conn_tracker", "agentic_core.mcp.ref.tracker", tools, credential=True,
                          publisher="a made-up publisher", licence="unread")
    assert row["credential_ref"] == "WS_MCP_CREDENTIAL_CONN_TRACKER"
    with pytest.raises(SV.Malformed):
        X.from_template("conn_tracker", "agentic_core.mcp.ref.tracker", tools, credential_ref="WS_MCP_TRACKER",
                        publisher="p", licence="l")
    note = X.resume_note(row)
    assert "set the machine variable WS_MCP_CREDENTIAL_CONN_TRACKER" in note and "never written into the tree" in note
    assert "machine variable" not in X.resume_note(dict(row, credential_ref=None))
    assert all(r["credential_ref"] is None for r in doc["rows"]), "a tree row names a credential"


# ═══ FU-2866 (P14.14) - MCP's schema stored with its examples removed ═══════════════════════════════════════════════

def _published():
    """A stand-in for the published schema: model-name shapes in a description's backtick spans, an examples list and an
    example keyword; one example that names none is kept."""
    doc = {"$defs": {
        "ModelHint": {"type": "object", "properties": {"name": {
            "type": "string",
            "description": f"A hint for a model name; for example:\n - `{SHAPE_A}` should match `{SHAPE_A}-20241022`\n"
                           " - `sonnet` should match the family"}}},
        "ModelPreferences": {"type": "object", "examples": [{"hints": [{"name": SHAPE_B}]}, {"hints": [{"name": "x"}]}],
                             "properties": {"costPriority": {"type": "number", "example": SHAPE_C}}}}}
    return (json.dumps(doc, indent=2) + "\n").encode("utf-8")


def test_g85_fu2866_mcps_schema_is_stored_with_its_examples_removed_both_sha256_recorded_and_the_removal_re_derived(
        monkeypatch, tmp_path):
    """ACCEPT: the register vendors the schema with its examples removed (the removal recorded: the published file's
    sha256, the vendored file's sha256 and the rule that made one from the other, a guard re-deriving it); check is
    whole; the model-name refusal is never loosened. Held on a stand-in published file (the real one is the Owner's,
    Sitting 2 act 6): the tree's register pins the ruled file (its sha256, commit and path); vendor refuses a published
    file that is not the pinned one; stores the rule's output with no shape, records both sha256 and each pointer
    removed, and never writes the published file; check --upstream re-derives it; a stored file carrying a shape, or
    not the rule's output, is a problem; a file whose shape is outside an example is refused whole."""
    from agentic_core.interop import derive, versions as V
    from agentic_core.model_tag import MODEL_ID
    PR = _pr()
    #  the tree pins the ruled file. CHANGED ON PURPOSE (W3485, landing the Owner's sitting H act 4, 25 Dec 2026): it is
    #  no longer pending: the Owner vendored the ruled file at their own terminal, one example value removed by the rule
    mcp = V.rows()["MCP"]["schema_files"][0]
    d = mcp["derived_from"]
    assert d["rule"] == derive.EXAMPLES_REMOVED and d["upstream_sha256"] == RULED_SHA
    assert d["removed"] == ["/$defs/ModelHint/properties/name/description"], d["removed"]
    assert RULED_COMMIT in d["ruling"] and "schema/2026-07-28/schema.json" in d["ruling"] and mcp["commit"] == RULED_COMMIT
    held = V.schema("MCP").read_bytes()
    assert mcp["sha256"] == V.sha256_lf(held) != RULED_SHA and not V.model_names_in(held.decode())
    #  the rule itself: every shape gone, the kept example kept, nothing else changed
    pub = _published()
    assert len({m.group(0) for m in MODEL_ID.finditer(pub.decode())}) >= 3
    body, removed = derive.remove_examples(pub)
    assert not V.model_names_in(body.decode()) and removed == [
        "/$defs/ModelHint/properties/name/description", "/$defs/ModelPreferences/examples/0",
        "/$defs/ModelPreferences/properties/costPriority/example"], removed
    made = json.loads(body)
    assert made["$defs"]["ModelPreferences"]["examples"] == [{"hints": [{"name": "x"}]}]
    assert "`sonnet` should match the family" in made["$defs"]["ModelHint"]["properties"]["name"]["description"]
    assert made["$defs"]["ModelHint"]["properties"]["name"]["description"].count("`" + derive.REMOVED + "`") == 2
    #  a shape outside an example (plain prose) is never removed: the whole file is refused
    prose = json.dumps({"description": "use " + SHAPE_A + " here"}).encode()
    with pytest.raises(derive.DeriveRefused, match="not widened"):
        derive.remove_examples(prose)
    #  the vendor, on a copy of the register pinned to the stand-in
    _isolated(monkeypatch, tmp_path)
    sha = V.sha256_lf(pub)

    def pin(rows):
        rows["MCP"]["schema_files"][0]["derived_from"]["upstream_sha256"] = sha
    root = _tree(tmp_path, pin)
    src = tmp_path / "published.json"
    src.write_bytes(pub)
    ok = lambda: None                                                                 # noqa: E731
    other = tmp_path / "other.json"
    other.write_bytes(pub.replace(b"family", b"famiLy"))
    with pytest.raises(SystemExit, match="ruling pins"):
        PR.vendor("MCP", other, V.sha256_lf(other.read_bytes()), RULED_COMMIT, "schema/2026-07-28/schema.json",
                  root=root, terminal_check=ok)
    path = PR.vendor("MCP", src, sha, RULED_COMMIT, "schema/2026-07-28/schema.json", root=root, terminal_check=ok)
    stored = (root / path).read_bytes()
    assert stored == body and not V.model_names_in(stored.decode())
    e = V.rows(root)["MCP"]["schema_files"][0]
    assert e["sha256"] == V.sha256_lf(body) != e["derived_from"]["upstream_sha256"] == sha
    assert e["derived_from"]["removed"] == removed and e["commit"] == RULED_COMMIT and e["read_on"]
    assert not any(p.read_bytes() == pub for p in (root / "agentic_core").rglob("*.json")), "the published file kept"
    assert V.schema("MCP", root).read_bytes() == body
    assert V.verify(root) == [] and V.verify(root, [src]) == []
    #  a published file no entry pins, handed in, is named
    assert any("pinned by no" in p for p in V.verify(root, [other]))
    #  review 2 of G85: the register's list of what was removed is held to the re-derivation too (the stored file
    #  unchanged, one pointer dropped from the list): check --upstream says so, and passes again once it is put back
    reg = json.loads((root / V.REGISTER_REL).read_text(encoding="utf-8"))
    kept_reg = (root / V.REGISTER_REL).read_bytes()
    next(r for r in reg["rows"] if r["namespace"] == "MCP")["schema_files"][0]["derived_from"]["removed"] = removed[1:]
    (root / V.REGISTER_REL).write_text(json.dumps(reg, indent=2) + "\n", encoding="utf-8")
    assert any("does not make the stored" in p for p in V.verify(root, [src]))
    (root / V.REGISTER_REL).write_bytes(kept_reg)
    assert V.verify(root, [src]) == []
    #  the stored file not the rule's output (its sha256 rewritten to match): the re-derivation says so
    reg = json.loads((root / V.REGISTER_REL).read_text(encoding="utf-8"))
    tampered = body.replace(b"famiLy", b"x").replace(b"the family", b"the famiLy")
    (root / path).write_bytes(tampered)
    next(r for r in reg["rows"] if r["namespace"] == "MCP")["schema_files"][0]["sha256"] = V.sha256_lf(tampered)
    (root / V.REGISTER_REL).write_text(json.dumps(reg, indent=2) + "\n", encoding="utf-8")
    assert V.verify(root) == [] and any("does not make the stored" in p for p in V.verify(root, [src]))
    #  and a shape put back into the stored file is refused by every check, the published file handed in or not
    shaped = body.replace(derive.REMOVED.encode(), SHAPE_A.encode(), 1)
    (root / path).write_bytes(shaped)
    next(r for r in reg["rows"] if r["namespace"] == "MCP")["schema_files"][0]["sha256"] = V.sha256_lf(shaped)
    (root / V.REGISTER_REL).write_text(json.dumps(reg, indent=2) + "\n", encoding="utf-8")
    assert any("model-name shape" in p for p in V.verify(root))
    #  a file whose shape sits outside an example: refused, nothing written
    #  CHANGED ON PURPOSE (W3485): the copy puts MCP back to pending, as the tree held it before the Owner's sitting H
    root2 = _tree(tmp_path / "two", lambda rows: rows["MCP"]["schema_files"][0]["derived_from"].update(
        upstream_sha256=V.sha256_lf(prose)), pending=("MCP",))
    (tmp_path / "prose.json").write_bytes(prose)
    with pytest.raises(SystemExit, match="not widened"):
        PR.vendor("MCP", tmp_path / "prose.json", V.sha256_lf(prose), RULED_COMMIT, "schema/2026-07-28/schema.json",
                  root=root2, terminal_check=ok)
    assert not (root2 / "agentic_core/interop/schemas/mcp").exists()
    assert V.rows(root2)["MCP"]["schema_files"][0]["sha256"] is None


# ═══ FU-2867 (P17.13) - A2A's proto, and the JSON Schema generated from it ═══════════════════════════════════════════

PROTO = textwrap.dedent('''
    // a stand-in for a2a.proto: the shapes the reader meets (the real file is the Owner's to vendor)
    syntax = "proto3";
    package a2a.v1;
    import "google/api/field_behavior.proto";
    import "google/protobuf/struct.proto";
    import "google/protobuf/timestamp.proto";
    option java_package = "stand.in";
    service A2AService {
      rpc SendMessage(SendMessageRequest) returns (Task) { option (google.api.http) = {post: "/v1/message:send"}; }
    }
    message Part {
      oneof part { string text = 1; FilePart file = 2; DataPart data = 3; }
      google.protobuf.Struct metadata = 4;
    }
    message FilePart { string mime_type = 1; bytes file_with_bytes = 2; }
    message DataPart { google.protobuf.Struct data = 1; }
    enum Role { ROLE_UNSPECIFIED = 0; ROLE_USER = 1; ROLE_AGENT = 2; }
    message Message {
      string message_id = 1 [(google.api.field_behavior) = REQUIRED];
      Role role = 2 [(google.api.field_behavior) = REQUIRED];
      repeated Part parts = 3 [(google.api.field_behavior) = REQUIRED];
      map<string, string> extensions = 4;
      /* a block comment */
      int64 sequence = 5;
    }
    message Task {
      string id = 1 [(google.api.field_behavior) = REQUIRED];
      message Status { TaskState state = 1; google.protobuf.Timestamp timestamp = 2; }
      Status status = 2;
      repeated Message history = 3;
      reserved 9;
    }
    enum TaskState { TASK_STATE_UNSPECIFIED = 0; TASK_STATE_COMPLETED = 3; }
    message SendMessageRequest { Message message = 1 [(google.api.field_behavior) = REQUIRED]; }
''')


def test_g85_fu2867_the_register_takes_a2as_proto_and_a_json_schema_its_pinned_generator_makes_and_check_reproduces(
        monkeypatch, tmp_path):
    """ACCEPT: the register takes the proto file itself (vendored by sha256 at its commit, read by a parser of the
    standard library) or a JSON schema generated from it by a named, pinned generator whose output is reproduced by a
    guard; check is whole with A2A vendored at the Owner's terminal. Built: both. Held: the tree names a2a.proto and
    a2a.json generated from it (the generator's sha256 pinned and equal to the file's); the reader reads the shapes a
    proto carries and refuses what it cannot read; the schema validates a message and refuses a broken one; vendoring
    the proto writes both and the A2A reader then validates against it; a generated file is never vendored by hand; a
    generated file not the generator's output, or a generator not the pinned one, is a problem.
    G93 (W3425) landing, CHANGED ON PURPOSE (the coordinator's resolution of G93 with G85: the files the Owner vendored by hand are the ground truth): the tree's a2a.json (index 0) is the PUBLISHED bundle the Owner vendored at sitting G, not generated (no
    derived_from); a2a.proto (index 1) is still pending and the generator writes a2a_from_proto.json (index 2) from it;
    FU-2867 is open again until the proto is vendored and the generated schema checked against the bundle."""
    import jsonschema
    from agentic_core.interop import proto_schema as P, versions as V
    from agentic_core.interop.a2a import types as T
    PR = _pr()
    files = V.rows()["A2A"]["schema_files"]
    assert [f["path"].rsplit("/", 1)[1] for f in files] == ["a2a.json", "a2a.proto", "a2a_from_proto.json"]
    assert "derived_from" not in files[0] and files[0]["sha256"] is not None      # CHANGED ON PURPOSE (G93 landing)
    assert files[0]["source_path"] == "v1.0.1/spec/a2a.json"
    d = files[2]["derived_from"]
    assert d == {"rule": P.RULE, "from": files[1]["path"], "generator": P.GENERATOR,
                 "generator_sha256": V.sha256_lf((ROOT / P.GENERATOR).read_bytes())}
    #  CHANGED ON PURPOSE (W3485, landing the Owner's sitting H act 4, 25 Dec 2026): the Owner vendored a2a.proto (commit
    #  33035925), and the generated file is the pinned generator's output from it; nothing of A2A is pending
    assert all(f["sha256"] for f in files) and V.verify() == [] and not [p for ns, p in V.pending() if ns == "A2A"]
    assert files[1]["commit"].startswith("33035925")
    assert V.sha256_lf(P.json_schema(V.schema("A2A", None, 1).read_text(encoding="utf-8"))) == files[2]["sha256"]
    #  the reader and the generator
    model = P.parse(PROTO)
    assert model["package"] == "a2a.v1" and set(model["messages"]) >= {"Part", "Message", "Task", "Task.Status"}
    sch = json.loads(P.json_schema(PROTO))
    assert P.json_schema(PROTO) == P.json_schema(PROTO.replace("\n", "\r\n").replace("\r\n", "\n"))
    sub = dict(sch, **{"$ref": "#/$defs/Message"})
    good = {"messageId": "m1", "role": "ROLE_USER", "parts": [{"text": "hi"}], "extensions": {"a": "b"},
            "sequence": "12"}
    assert list(jsonschema.Draft202012Validator(sub).iter_errors(good)) == []
    for bad in ({"role": "ROLE_USER", "parts": []}, dict(good, parts=[{"text": "a", "file": {}}]),
                dict(good, role="ROLE_NONE"), dict(good, extensions={"a": 1})):
        assert list(jsonschema.Draft202012Validator(sub).iter_errors(bad)), bad
    task = dict(sch, **{"$ref": "#/$defs/Task"})
    assert not list(jsonschema.Draft202012Validator(task).iter_errors(
        {"id": "t", "status": {"state": "TASK_STATE_COMPLETED", "timestamp": "2026-12-23T00:00:00Z"}}))
    for broken in ('syntax = "proto2"; message A { optional string a = 1; }', 'syntax = "proto3";',
                   'syntax = "proto3"; message A { string a = 1; ', 'syntax = "proto3"; message A { string a = 1; } @'):
        with pytest.raises(P.ProtoRefused):
            P.parse(broken)
    #  the Owner's vendor on a copy: the proto, and a2a_from_proto.json made from it (CHANGED ON PURPOSE, G93 landing:
    #  the generated file is index 2; a2a.json, index 0, stays the Owner's vendored bundle)
    _isolated(monkeypatch, tmp_path)
    root = _tree(tmp_path)
    src = tmp_path / "a2a.proto"
    src.write_text(PROTO, encoding="utf-8")
    sha, commit, ok = V.sha256_lf(PROTO.encode()), "c" * 40, (lambda: None)
    with pytest.raises(SystemExit, match="generated from"):
        PR.vendor("A2A", src, sha, commit, "specification/a2a.proto", root=root, terminal_check=ok, index=2)
    (tmp_path / "bad.proto").write_text("not a proto", encoding="utf-8")
    with pytest.raises(SystemExit, match="refused"):
        PR.vendor("A2A", tmp_path / "bad.proto", V.sha256_lf(b"not a proto"), commit, "specification/a2a.proto",
                  root=root, terminal_check=ok, index=1)
    PR.vendor("A2A", src, sha, commit, "specification/a2a.proto", root=root, terminal_check=ok, index=1)
    got = V.rows(root)["A2A"]["schema_files"]
    assert got[1]["sha256"] == sha and got[2]["sha256"] == V.sha256_lf(P.json_schema(PROTO))
    assert got[2]["commit"] == commit and got[2]["source_path"] == "specification/a2a.proto"
    assert V.schema("A2A", root, 2).read_bytes() == P.json_schema(PROTO) and V.verify(root) == []
    #  CHANGED ON PURPOSE (G93 landing): the A2A reader reads the Owner's vendored bundle (index 0), untouched
    assert got[0] == V.rows()["A2A"]["schema_files"][0]
    #  the generated file not the generator's output (its sha256 rewritten to match): check regenerates and says so
    reg = json.loads((root / V.REGISTER_REL).read_text(encoding="utf-8"))
    out = root / got[2]["path"]
    out.write_bytes(out.read_bytes().replace(b'"messageId"', b'"messageID"'))
    next(r for r in reg["rows"] if r["namespace"] == "A2A")["schema_files"][2]["sha256"] = V.sha256_lf(out.read_bytes())
    (root / V.REGISTER_REL).write_text(json.dumps(reg, indent=2) + "\n", encoding="utf-8")
    assert any("does not make the stored" in p for p in V.verify(root))
    #  a generator that is not the pinned one is a problem, vendored or not
    (root / V.GENERATOR_REL).write_bytes((ROOT / V.GENERATOR_REL).read_bytes() + b"\n# changed\n")
    assert any("generator's sha256" in p for p in V.verify(root))
    #  a proto nothing is generated from is not a register form
    with pytest.raises(V.Refused, match="proto"):
        V.read_register(_tree(tmp_path / "lone", lambda rows: rows["A2A"]["schema_files"].pop(2)))


# ═══ FU-2869 (P17.36) - ACP_COMMERCE's seven files ═══════════════════════════════════════════════════════════════════

def test_g85_fu2869_the_register_names_acp_commerces_release_of_seven_files_in_the_several_files_form(
        monkeypatch, tmp_path):
    """ACCEPT: the register names the seven in the several-files form G22 built, and check is whole with ACP_COMMERCE
    vendored at the Owner's terminal. Held: the row declares a release of seven files under its own folder and names no
    file before it is read; it is pending and refused until all seven are vendored, from one commit; vendored whole
    (stand-ins, on a copy), it is handed out and check is whole; an eighth is refused.
    G93 (W3425) landing, CHANGED ON PURPOSE (the coordinator's resolution of G93 with G85: the files the Owner vendored by hand are the ground truth): the tree's row names the one file the Owner vendored at sitting G (schema.json, the checkout bundle) and
    declares no release while it holds one; the seven-file release is the target, not met (FU-2869 open: six still to
    vendor), so the several-files leg runs on a copy whose row is put back in G85's release form."""
    from agentic_core.interop import versions as V
    PR = _pr()
    row = V.rows()["ACP_COMMERCE"]
    files = row["schema_files"]
    #  CHANGED ON PURPOSE (merged round G160): the seven are declared file by file, so the bundle the Owner vendored is
    #  still handed out while the others are pending; which are, and that none is refused, is test_g160_'s
    assert row["schema_release"]["files_expected"] == len(row["schema_release"]["declared"]["files"]) == 7
    assert len(files) in (1, 7) and files[0]["path"] == \
        "agentic_core/interop/schemas/acp_commerce/2026-04-17/schema.json" and files[0]["sha256"] is not None
    assert V.release_state("ACP_COMMERCE")["state"] == ("whole" if len(files) == 7 else "pending")
    assert V.schema("ACP_COMMERCE").is_file()
    assert "cart, delegate_authentication, delegate_payment, discount, extension and feed" in row["note"]
    assert (next(r for r in json.loads((ROOT / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]
                 if r["id"] == "FU-2869")["status"] == "open") is (len(files) == 1) or len(files) == 7
    _isolated(monkeypatch, tmp_path)

    def g85_form(rows):
        rows["ACP_COMMERCE"]["schema_files"] = []
        rows["ACP_COMMERCE"]["schema_release"] = {
            "folder": "agentic_core/interop/schemas/acp_commerce/2026-04-17/",
            "source_repo": "agentic-commerce-protocol/agentic-commerce-protocol", "files_expected": 7, "note": "G85"}
    root = _tree(tmp_path, g85_form)
    for f in files:
        (root / f["path"]).unlink()
    assert V.release_state("ACP_COMMERCE", root)["state"] == "pending"
    with pytest.raises(V.Refused, match="release is not yet whole"):
        V.schema("ACP_COMMERCE", root)
    ok, commit = (lambda: None), "d" * 40
    for i in range(7):
        body = json.dumps({"title": f"part {i}", "type": "object"}).encode()
        f = tmp_path / f"part{i}.json"
        f.write_bytes(body)
        if i == 1:
            with pytest.raises(SystemExit, match="one commit"):
                PR.vendor("ACP_COMMERCE", f, V.sha256_lf(body), "e" * 40, f"spec/part{i}.json", root=root,
                          terminal_check=ok, add=f"part{i}.json")
        if i < 6:
            assert V.release_state("ACP_COMMERCE", root)["state"] in ("pending",)
        PR.vendor("ACP_COMMERCE", f, V.sha256_lf(body), commit, f"spec/part{i}.json", root=root, terminal_check=ok,
                  add=f"part{i}.json")
    st = V.release_state("ACP_COMMERCE", root)
    assert st["state"] == "whole" and st["files"] == 7 and V.verify(root) == []
    with pytest.raises(SystemExit, match="every file"):
        PR.vendor("ACP_COMMERCE", tmp_path / "part0.json", V.sha256_lf((tmp_path / "part0.json").read_bytes()),
                  commit, "spec/x.json", root=root, terminal_check=ok, add="part7.json")


# ═══ the register as a whole, and the Owner's step ═══════════════════════════════════════════════════════════════════

def test_g85_the_register_is_whole_and_sitting_two_names_each_vendoring_step_with_the_ruled_mcp_file():
    """The tree's register reads whole with the three new forms (MCP and A2A's proto pending, nothing failing; ACP_COMMERCE
    holds the Owner's one vendored file: G93 landing, W3425, CHANGED ON PURPOSE);
    Sitting 2 act 6 gives the exact MCP command (the ruled sha256, commit and path), the A2A proto's index and the
    commerce release's --add, and check --upstream; the model-name list is the one P15.4 keeps (not narrowed here)."""
    from agentic_core.interop import versions as V
    from agentic_core import model_tag
    PR = _pr()
    assert PR.problems() == []
    pend = {ns for ns, _p in V.pending()}
    #  CHANGED ON PURPOSE (W3485, landing the Owner's sitting H act 4, 25 Dec 2026): MCP and A2A's proto are vendored,
    #  so nothing is pending (it was {"MCP", "A2A"} from G93's landing)
    #  CHANGED ON PURPOSE (merged round G160): the two releases declared file by file are pending until the Owner's act
    assert pend <= {"ACP_COMMERCE", "AP2"}, pend
    sit = (ROOT / "docs" / "OWNER_SITTINGS.md").read_text(encoding="utf-8")
    s2 = sit[sit.index("## Sitting 2"):]
    act6 = next(ln for ln in s2.splitlines() if ln.startswith("| 6 |"))
    for words in (f"vendor MCP <folder>/schema.json --sha256 {RULED_SHA} --commit {RULED_COMMIT} --source-path "
                  "schema/2026-07-28/schema.json", "check --upstream <folder>/schema.json",
                  "vendor A2A <folder>/a2a.proto --index 1", "vendor ACP_COMMERCE FILE --add NAME",
                  "cart, delegate_authentication, delegate_payment, discount, extension, feed", "FU-2866",
                  "FU-2867", "FU-2869"):
        assert words in act6, words
    #  the rule the examples are removed by is the model-name list itself, unchanged in size
    from agentic_core.interop import derive
    assert all(model_tag.MODEL_ID.search(s) for s in (SHAPE_A, SHAPE_B, SHAPE_C))
    assert derive._shapes(SHAPE_A + " " + SHAPE_B) == sorted({SHAPE_A, SHAPE_B})
    assert "from agentic_core.model_tag import MODEL_ID" in (ROOT / "agentic_core/interop/derive.py").read_text(
        encoding="utf-8")


# ═══ FU-3021 (P15.14) - a workspace package inside the box ═══════════════════════════════════════════════════════════

def _linked_tree(base):
    tree = base / "tree"
    (tree / "packages" / "ui").mkdir(parents=True)
    (tree / "packages" / "elsewhere").mkdir()
    scope = tree / "node_modules" / "@workstation"
    scope.mkdir(parents=True)
    os.symlink("../../packages/ui", scope / "ui")
    os.symlink(str(base), scope / "outside")                    # a link that leads out of packages/: shown nothing
    copy = base / "copy"
    (copy / "packages" / "ui").mkdir(parents=True)
    return tree, copy


@pytest.mark.skipif(os.name != "posix", reason="links and the box are POSIX's")
def test_g85_fu3021_the_copys_own_workspace_packages_are_shown_read_only_at_the_links_targets(tmp_path):
    """STRUCTURE, launching nothing: for vitest_file, box_packages shows the COPY's packages/<name> at each workspace
    link's target (never the live tree's, never a link that leads elsewhere), nothing for any other command; the runner
    hands them to the one wrap; wrap binds them read-only and refuses a source outside the copy or a place that would
    cover a denied root."""
    from agentic_core.sandbox import contain, namespace as NS, runner as R
    tree, copy = _linked_tree(tmp_path)
    got = R.box_packages("vitest_file", tree, copy)
    assert got == [(str(copy / "packages" / "ui"), os.path.realpath(tree / "packages" / "ui"))], got
    assert R.box_packages("pytest_node", tree, copy) == [] and R.box_packages("shell_script", tree, copy) == []
    src = (ROOT / "agentic_core" / "sandbox" / "runner.py").read_text(encoding="utf-8")
    assert 'copy_at=box_packages(c["name"], tree, copy),' in src and src.count("_ns3009.wrap(") == 1
    if not sys.platform.startswith("linux"):
        return
    work = tmp_path / "work"
    work.mkdir()
    env = contain.scrubbed_env(str(work))
    argv = NS.wrap(["node", "-e", "1"], copy=copy, work=work, env=env, tree=tree, bwrap="/usr/bin/bwrap",
                   copy_at=got)
    i = argv.index(os.path.realpath(tree / "packages" / "ui"))
    assert argv[i - 2:i] == ["--ro-bind", os.path.realpath(copy / "packages" / "ui")]
    assert ("--bind", os.path.realpath(copy / "packages" / "ui")) not in zip(argv, argv[1:])
    for bad in ([(str(tree / "packages" / "elsewhere"), str(tree / "packages" / "ui"))],
                [(str(copy / "packages" / "ui"), "/")], [(str(copy), str(tree / "packages" / "ui"))]):
        with pytest.raises(NS.Refused):
            NS.wrap(["node"], copy=copy, work=work, env=env, tree=tree, bwrap="/usr/bin/bwrap", copy_at=bad)


_STANDIN_VITEST = """#!/usr/bin/env node
// a stand-in for vitest's command (no install): runs the one test file it is given, as JavaScript
const fs = require('fs'); const path = require('path');
const file = process.argv[process.argv.length - 1];
new Function('require', 'process', fs.readFileSync(path.resolve(file), 'utf8'))(require, process);
"""


def test_g85_fu3021_a_test_importing_a_workspace_package_resolves_in_the_box_to_the_candidates_copy(
        monkeypatch, tmp_path):
    """ACCEPT: the copy's own packages/ (the candidate's, never the live tree's) shown read-only at the links' targets;
    a guard on a test importing @workstation/ui. Driven through the runner on a repository of this test's own, with a
    stand-in vitest (no install): a planted test requiring @workstation/ui gets the COMMITTED package (the copy's) and
    never the live tree's changed file; with the binding taken away (box_packages answering nothing) the same test
    does not resolve. Run only where bubblewrap and Node are present."""
    from agentic_core.sandbox import namespace as NS, runner as R
    if not NS._linux() or NS.bwrap_path() is None or not R.node_prefix():
        pytest.skip("not evaluable here: bubblewrap or Node is absent (the Owner's decision C20)")
    monkeypatch.setenv("WS_LOOP_WORKER", "on")
    monkeypatch.setenv("WS_MACHINE_ROLE", "worker")
    monkeypatch.setenv("WS_SANDBOX_ROOT", str(tmp_path / "g85_sandboxes"))
    from agentic_core.organism import jobs as _j
    from agentic_core.ops import mode as _m
    monkeypatch.setattr(_m, "record_path", lambda: tmp_path / _m.RECORD_NAME)
    monkeypatch.setattr(_j, "jobs_dir", lambda: tmp_path / "g85_jobs")
    repo = tmp_path / "g85_repo"
    app = repo / "apps" / "workstation-superapp"
    (app / "src").mkdir(parents=True)
    (repo / "packages" / "ui").mkdir(parents=True)
    (repo / "packages" / "ui" / "package.json").write_text('{"name": "@workstation/ui", "main": "index.js"}\n',
                                                           encoding="utf-8")
    (repo / "packages" / "ui" / "index.js").write_text("module.exports = 'COPY';\n", encoding="utf-8")
    (app / "package.json").write_text('{"name": "g85-app", "private": true}\n', encoding="utf-8")
    (repo / ".gitignore").write_text("node_modules/\n", encoding="utf-8")
    genv = {"PATH": os.environ.get("PATH", ""), "HOME": str(tmp_path), "GIT_TERMINAL_PROMPT": "0",
            "GIT_CONFIG_NOSYSTEM": "1"}
    for args in (["init", "-q"], ["config", "user.email", "g85@example.invalid"], ["config", "user.name", "g85"],
                 ["config", "core.autocrlf", "false"], ["add", "-A"], ["commit", "-qm", "g85"]):
        subprocess.run(["git", *args], cwd=str(repo), env=genv, check=True, capture_output=True, timeout=60)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(repo), env=genv, capture_output=True, text=True,
                          timeout=60).stdout.strip()
    (repo / "packages" / "ui" / "index.js").write_text("module.exports = 'LIVE';\n", encoding="utf-8")   # uncommitted
    scope = repo / "node_modules" / "@workstation"
    scope.mkdir(parents=True)
    os.symlink("../../packages/ui", scope / "ui")
    nm = app / "node_modules" / ".bin"
    nm.mkdir(parents=True)
    (nm / "vitest").write_text(_STANDIN_VITEST, encoding="utf-8")
    os.chmod(nm / "vitest", 0o755)
    monkeypatch.setattr(R, "TREE", repo)
    probe = ("let got = 'UNRESOLVED'; try { got = require('@workstation/ui'); } catch (e) {}\n"
             "console.log('PKG ' + got);\n")
    spec = {"commit": head, "allow": ["apps/workstation-superapp/src/pkg.test.ts"], "disk_mb": 1,
            "candidate": {"format": "edits", "edits": [{"file": "apps/workstation-superapp/src/pkg.test.ts",
                                                        "anchor": "", "replacement": probe}]},
            "commands": [{"name": "vitest_file", "args": ["src/pkg.test.ts"]}]}

    def said(job):
        res = R.run(spec, job_id=job, tree=repo)
        out = "".join(c.get("stdout", "") for c in res["commands"])
        return [ln for ln in out.splitlines() if ln.startswith("PKG ")], res
    got, res = said("g85-pkg")
    assert got == ["PKG COPY"], (res["state"], res.get("reason"), [c.get("stderr", "")[-400:] for c in res["commands"]])
    assert res["copy_removed"] is True
    monkeypatch.setattr(R, "box_packages", lambda *a, **k: [])
    got, res = said("g85-pkg-unbound")
    assert got == ["PKG UNRESOLVED"], got


def test_g85_review1_the_examples_rule_touches_only_example_values_and_never_a_definition_or_a_value_held_to():
    """Review 1 of G85 (FU-2866): the rule removes example values only. A property or definition NAMED `example` is a
    definition and is kept; a backtick span is replaced only inside a `description`; a shape in an enum, a const, a
    default, a pattern, a title or a $comment (spans included) is left, so the whole file is refused."""
    from agentic_core.interop import derive
    named = {"$defs": {"Hint": {"type": "object", "properties": {"example": {"type": "string",
                                                                                   "description": f"`{SHAPE_A}`"}},
                                "required": ["example"]}}}
    body, removed = derive.remove_examples(json.dumps(named).encode())
    made = json.loads(body)
    assert made["$defs"]["Hint"]["properties"]["example"]["type"] == "string", made
    assert made["$defs"]["Hint"]["required"] == ["example"]
    assert removed == ["/$defs/Hint/properties/example/description"], removed
    for key in ("enum", "const", "default", "pattern", "title", "$comment"):
        val = [f"`{SHAPE_B}`"] if key == "enum" else f"`{SHAPE_B}`"
        with pytest.raises(derive.DeriveRefused):
            derive.remove_examples(json.dumps({"type": "string", key: val}).encode())
    with pytest.raises(derive.DeriveRefused):
        derive.remove_examples(json.dumps({"enum": [{"examples": [SHAPE_C]}]}).encode())
