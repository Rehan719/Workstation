"""G13 (merged round): AP-02 (W3301; P17.2 and the Phase 17 charter) and AP-03 (W3302; P17.3). The compatibility
register, its vendoring machinery and the SDK environments (pending until the Owner's sitting (1)); the one list of
approved outside callers, their Ed25519 keys, the request signature check and the separate listener, built and OFF.
MCP-F01 (W2915; P14.14, the MCP revision migration) is not in this landing: it waits for the 2026-12-15 revision.

One guard per absorbed brief (test_w3301_, test_w3302_), each driving its ACCEPT clauses, and a guard of the charter
(test_g13_charter_). Nothing here connects outward, binds a socket or downloads anything: the listener is driven
in-process (Starlette's test client) and its start is refused before any server is made. The Owner's switches are
never set for good: sign-in and the listener switches are set by monkeypatch only, in this process."""
from __future__ import annotations

import ast
import base64
import datetime
import hashlib
import json
import os
import pathlib
import re
import sys
import time
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
EXTERNAL = "AI_ALLOW_" + "EXTERNAL"
HOST = "127.0.0.1:8711"
PEER_PATH = "/interop/v1/peer"
LOCKS = ("a2a", "agui", "acp", "a2ui", "mcp_types")


def _isolate(monkeypatch, tmp_path, signin: bool):
    """Every store under tmp; sign-in set for this test only; the rate's memory emptied."""
    from agentic_core import config
    from agentic_core.interop import peer_auth
    (tmp_path / "data").mkdir(exist_ok=True)
    #  the data root moved in place (undone with the test), never config.data_path replaced: a module first
    #  imported under a replaced data_path keeps it (PR 486's CI: ops.mode kept G34's, w2015 read it)
    monkeypatch.setitem(config.settings.__dict__, "data_dir", str((tmp_path / "data")))
    monkeypatch.setenv("AUTH_ENABLED", "true" if signin else "false")
    for s in ("A2A_LISTEN", "AGUI_LISTEN"):
        monkeypatch.delenv(s, raising=False)
    peer_auth._reset_rate()
    import owner_key_helper                             # G84 (FU-2924): the test's throwaway Owner key, pinned here only
    owner_key_helper.pin(monkeypatch)
    if signin:
        from agentic_core.mcp import grants
        admin = {"username": "g13-owner", "user_id": "u-g13-owner", "role": "admin"}
        monkeypatch.setattr(grants, "_account_by_id", lambda aid: dict(admin) if aid == admin["user_id"] else None)
        return admin
    return None


def _peer(account, methods=("interop.peer",), entities=(), kind="protocol_peer", protocols=("A2A",)):
    from agentic_core.interop import peers
    rec = peers.add("Test caller", kind, list(protocols), list(entities), list(methods), account)
    key, pem = peers.issue_key(rec["id"], 30)
    import owner_key_helper
    owner_key_helper.sign_peer(rec["id"])                 # G84 (FU-2924): the Owner signs its admission
    return rec, key, pem


def _client():
    from starlette.testclient import TestClient
    from agentic_core.interop import listener_app
    return TestClient(listener_app.build_app(), base_url="http://" + HOST)


def _post(client, pem, key_id, body=b"{}", path=PEER_PATH, query="", created=None, nonce=None, sign_path=None,
          sign_query=None, sign_body=None):
    from agentic_core.interop import peer_auth
    h = peer_auth.sign(pem, key_id, "POST", sign_path or path, query if sign_query is None else sign_query, HOST,
                       body if sign_body is None else sign_body, created=created, nonce=nonce)
    url = path + (("?" + query) if query else "")
    return client.post(url, content=body, headers={**h, "content-type": "application/json"})


def _py_files(*bases):
    for base in bases:
        for f in sorted((ROOT / base).rglob("*.py")):
            yield f


def _imports(f: pathlib.Path):
    try:
        tree = ast.parse(f.read_bytes().decode("utf-8", "replace"))
    except SyntaxError:
        return []
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out += [(a.name, None) for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            out += [(n.module or "", a.name) for a in n.names]
    return out


@pytest.fixture(scope="module")
def client():
    """The platform's app with its heartbeat stopped (nothing scheduled runs beside a guard)."""
    import asyncio
    from fastapi.testclient import TestClient as _TC
    from agentic_core.app_mvp import app
    from agentic_core.organism import heartbeat as _hb
    with _TC(app, raise_server_exceptions=True) as c:
        async def _stop():
            _hb.heartbeat.stop()
            t = _hb.heartbeat._task
            if t is not None and not t.done():
                t.cancel()
                await asyncio.wait({t})
            w = [x for x in list(getattr(_hb.heartbeat, "_job_workers", {}).values()) if not x.done()]
            if w:
                await asyncio.wait(w, timeout=120)
        c.portal.call(_stop)
        yield c


# ═══ W3301 (AP-02, P17.2): the compatibility register ═══════════════════════════════════════════════════════════════
def test_w3301_versions_are_negotiated_with_no_downgrade_and_the_register_is_whole():
    from agentic_core.interop import versions as V
    from agentic_core.mcp import dispatch
    rows = V.rows()
    assert {"A2A", "AG_UI", "A2UI", "MCP", "ACP_CLIENT", "ACP_COMMERCE", "AP2", "ACP_COMMUNICATION_LEGACY",
            "WORKSTATION_LEGACY_A2A_V3", "WORKSTATION_LEGACY_ACP_V3"} == set(rows)
    pins = {ns: r["pinned_version"] for ns, r in rows.items()}
    assert pins["A2A"] == "1.0.1" and pins["AG_UI"] == "1.0" and pins["A2UI"] == "1.0" and pins["ACP_CLIENT"] == "1"
    assert pins["ACP_COMMERCE"] == "2026-04-17" and pins["AP2"] == "0.2.0"
    assert rows["ACP_COMMUNICATION_LEGACY"]["status"] == "retired_upstream"
    # the MCP row follows P14's pin (MCP-F01 moves both together)
    assert pins["MCP"] == dispatch.MODERN and rows["MCP"]["floor"] == dispatch.LEGACY
    # an unknown or lower version is refused with a fixed answer; nothing falls back to a lower version
    lower = [("A2A", "0.3"), ("A2A", "0.3.0"), ("A2A", "0.2.6"), ("AP2", "0.1"), ("AP2", "0.1.0"), ("A2UI", "0.8"),
             ("MCP", "2025-06-18"), ("MCP", "2024-11-05"), ("ACP_COMMERCE", "2026-01-30")]
    for ns, v in lower:
        got = V.negotiate(ns, v)
        assert got == {"ok": False, "refusal": V.REFUSE_LOWER}, (ns, v, got)
    for ns, v in [("ACP_CLIENT", "2"), ("ACP_CLIENT", "1.1"), ("A2A", "1.1"), ("A2A", "2.0"), ("AG_UI", "1.1"),
                  ("A2A", ""), ("A2A", None), ("A2A", "1.0; drop"), ("MCP", "2026-12-15")]:
        got = V.negotiate(ns, v)
        assert got == {"ok": False, "refusal": V.REFUSE_UNKNOWN}, (ns, v, got)
    for ns in ("ACP_COMMUNICATION_LEGACY", "WORKSTATION_LEGACY_A2A_V3", "WORKSTATION_LEGACY_ACP_V3"):
        assert V.negotiate(ns, "1") == {"ok": False, "refusal": V.REFUSE_NOT_SPOKEN}
    assert V.negotiate("ANP", "1") == {"ok": False, "refusal": V.REFUSE_NAMESPACE}
    for ns, v in [("A2A", "1.0"), ("A2A", "1.0.1"), ("ACP_CLIENT", "1"), ("A2UI", "1.0"), ("A2UI", "0.9"),
                  ("AP2", "0.2.0"), ("MCP", "2026-07-28"), ("AG_UI", "1.0"), ("ACP_COMMERCE", "2026-04-17")]:
        got = V.negotiate(ns, v)
        assert got["ok"] is True and got["version"] == pins[ns], (ns, v, got)
    # the refusal texts are fixed: none names the offer
    assert all("{" not in t for t in (V.REFUSE_LOWER, V.REFUSE_UNKNOWN, V.REFUSE_NAMESPACE, V.REFUSE_NOT_SPOKEN))
    # the PyPI ap2 package and the third-party commerce package are refused by the register
    assert "ap2" in rows["AP2"]["refused_packages"]
    assert "agentic-commerce-protocol" in rows["ACP_COMMERCE"]["refused_packages"]
    # no model-name shape in the register itself or any vendored file
    assert V.model_names_in((ROOT / V.REGISTER_REL).read_text(encoding="utf-8")) == []
    assert V.verify() == []
    # the register refuses a broken row whole (a spoken namespace accepting a version below its floor)
    assert not V._problems_of_row(rows["A2A"])
    bad = dict(rows["A2A"], accepted=["0.3", "1.0.1"])
    assert any("below the floor" in p for p in V._problems_of_row(bad))


def _copy_tree(tmp_path, pending=()):
    """A root holding a copy of the register (and the two legacy files, and every schema the Owner has vendored) for the
    vendoring legs. `pending` names namespaces put back to pending in the copy (their file absent, its sha256 null)."""
    from agentic_core.interop import versions as V
    root = tmp_path / "root"
    (root / "docs").mkdir(parents=True)
    (root / "docs" / "PROTOCOL_REGISTER.json").write_bytes((ROOT / V.REGISTER_REL).read_bytes())
    if pending:
        reg = json.loads((ROOT / V.REGISTER_REL).read_text(encoding="utf-8"))
        for r in reg["rows"]:
            for f in r["schema_files"] if r["namespace"] in pending else ():
                f.update(sha256=None, commit=None, source_path=None, read_on=None)
                if "removed" in (f.get("derived_from") or {}):        # W3485: a pending file has removed nothing yet
                    f["derived_from"]["removed"] = None
        (root / V.REGISTER_REL).write_text(json.dumps(reg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    leg = root / "packages" / "shared" / "schemas"
    leg.mkdir(parents=True)
    for r in V.rows(root).values():
        for f in r["schema_files"]:
            if V.LEGACY_FILE.match(f["path"]):
                (root / f["path"]).write_bytes((ROOT / f["path"]).read_bytes())
            elif f["sha256"] is not None:
                (root / f["path"]).parent.mkdir(parents=True, exist_ok=True)
                (root / f["path"]).write_bytes((ROOT / f["path"]).read_bytes())
    return root


def test_w3301_a_schema_is_handed_out_only_when_vendored_with_its_sha256_and_everything_pending_refuses(
        monkeypatch, tmp_path):
    import importlib.util
    from agentic_core import config
    from agentic_core.interop import versions as V
    #  the data root moved in place (undone with the test), never config.data_path replaced: a module first
    #  imported under a replaced data_path keeps it (PR 486's CI: ops.mode kept G34's, w2015 read it)
    monkeypatch.setitem(config.settings.__dict__, "data_dir", str((tmp_path / "data")))
    spec = importlib.util.spec_from_file_location("g13_protocol_register", ROOT / "scripts" / "protocol_register.py")
    PR = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(PR)
    # each protocol schema as the tree truly holds it (Owner Sitting 1, 18 Dec 2026, vendored ACP_CLIENT and AG_UI at
    # the Owner's terminal): a pending one is refused "pending"; a vendored one is handed out only as the file whose
    # sha256 the register records, and nothing is in between
    six = {"A2A", "AG_UI", "A2UI", "MCP", "ACP_CLIENT", "ACP_COMMERCE"}
    pend = {ns for ns, _p in V.pending()}
    #  CHANGED ON PURPOSE by G93 (W3425): since the Owner's sitting G (23 Dec 2026) only MCP's is pending
    #  G93's landing (W3425), CHANGED ON PURPOSE (the coordinator's resolution with G85): A2A's a2a.proto and the
    #  schema generated from it stay pending (FU-2867); its first file, a2a.json, is the Owner's vendored bundle
    #  CHANGED ON PURPOSE (W3485, landing the Owner's sitting H act 4, 25 Dec 2026): the Owner vendored MCP 2026-07-28
    #  and A2A's a2a.proto (with the schema generated from it), so nothing is pending (it was {"MCP", "A2A"})
    #  CHANGED ON PURPOSE (merged round G160; FU-2869, FU-3450): two releases are declared file by file, so each file not
    #  vendored as declared is pending by name until the Owner's one act (test_g160_ holds which); nothing else is
    assert pend <= {"ACP_COMMERCE", "AP2"} and V.verify() == [], (pend, V.verify())
    first = {ns for ns, p in V.pending() if p == (V.rows()[ns]["schema_files"] or [{}])[0].get("path")}
    assert first == set()
    for ns in sorted(six):
        if ns in first:
            with pytest.raises(V.Refused, match="pending"):
                V.schema(ns)
            continue
        got, row = V.schema(ns), V.rows()[ns]["schema_files"][0]
        assert got.is_file() and V.sha256_lf(got.read_bytes()) == row["sha256"], ns
        assert re.fullmatch(r"[0-9a-f]{40}", row["commit"]) and row["source_path"] and row["read_on"], row
    if "AP2" in pend:                                    # CHANGED ON PURPOSE (G160): declared, pending
        with pytest.raises(V.Refused, match="pending"):
            V.schema("AP2")
    # the legacy records are hashed in place, CRLF read as LF
    for ns in ("WORKSTATION_LEGACY_A2A_V3", "WORKSTATION_LEGACY_ACP_V3"):
        assert V.schema(ns).is_file()
    assert V.sha256_lf(b"a\r\nb\n") == V.sha256_lf(b"a\nb\n")
    #  CHANGED ON PURPOSE by G93: the vendoring legs start from a copy in which A2A is pending again, as it was. G93's
    #  landing (W3425): a2a.json, index 0, is the Owner's vendored bundle, a plain entry (no derived_from), so G85's
    #  copy edit that stripped derived_from is not needed; the proto and a2a_from_proto.json stay pending in the copy
    root = _copy_tree(tmp_path, pending=("A2A",))
    with pytest.raises(V.Refused, match="pending"):
        V.schema("A2A", root)
    src = tmp_path / "upstream.json"
    good = json.dumps({"title": "A test schema", "type": "object",
                       "properties": {"id": {"type": "string"}}}).encode("utf-8")
    src.write_bytes(good)
    sha, commit = V.sha256_lf(good), "a" * 40
    ok_terminal = lambda: None                                                        # noqa: E731
    # the Owner's act only: outside a terminal (this process's stdin is not one) it is refused, nothing written
    with pytest.raises(SystemExit, match="refused"):
        PR.vendor("A2A", src, sha, commit, "spec/a2a.json", root=root)
    with pytest.raises(SystemExit, match="refused"):
        PR.vendor("A2A", src, sha, commit, "spec/a2a.json", root=root, terminal_check=lambda: "refused: no terminal")
    # a sha256 that is not the file's is refused (the file is not written, the register not changed)
    before = (root / V.REGISTER_REL).read_bytes()
    with pytest.raises(SystemExit, match="sha256"):
        PR.vendor("A2A", src, "b" * 64, commit, "spec/a2a.json", root=root, terminal_check=ok_terminal)
    assert (root / V.REGISTER_REL).read_bytes() == before and not (root / "agentic_core/interop/schemas/a2a").exists()
    # a file carrying a model-name shape is never vendored
    planted = json.dumps({"title": "x", "examples": ["ll" + "ama3.1:8b"]}).encode("utf-8")
    (tmp_path / "planted.json").write_bytes(planted)
    assert V.model_names_in(planted.decode())
    with pytest.raises(SystemExit, match="model-name"):
        PR.vendor("A2A", tmp_path / "planted.json", V.sha256_lf(planted), commit, "spec/a2a.json", root=root,
                  terminal_check=ok_terminal)
    # not JSON: refused
    (tmp_path / "nojson.json").write_bytes(b"not json")
    with pytest.raises(SystemExit, match="JSON"):
        PR.vendor("A2A", tmp_path / "nojson.json", V.sha256_lf(b"not json"), commit, "spec/a2a.json", root=root,
                  terminal_check=ok_terminal)
    # the Owner's act at the terminal: copied, recorded, and then handed out
    path = PR.vendor("A2A", src, sha, commit, "spec/a2a.json", root=root, terminal_check=ok_terminal)
    assert V.schema("A2A", root).read_bytes() == good and path.endswith("a2a/1.0.1/a2a.json")
    row = V.rows(root)["A2A"]["schema_files"][0]
    assert row["sha256"] == sha and row["commit"] == commit and row["read_on"]
    assert V.verify(root) == []
    # one byte changed: refused, and the check names it
    tampered = root / path
    tampered.write_bytes(good.replace(b"A test", b"A tesT"))
    with pytest.raises(V.Refused, match="sha256"):
        V.schema("A2A", root)
    assert any("sha256" in p for p in V.verify(root))
    # missing: refused
    tampered.unlink()
    with pytest.raises(V.Refused, match="not present"):
        V.schema("A2A", root)
    assert any("not present" in p for p in V.verify(root))
    # a file under the schemas folder the register does not name fails the check
    tampered.write_bytes(good)
    stray = root / "agentic_core/interop/schemas/a2a/1.0.1/sample_config.json"
    stray.write_text("{}", encoding="utf-8")
    assert any("does not name" in p for p in V.verify(root))


def test_w3301_the_sdks_live_only_in_their_own_pending_environments_and_the_product_imports_none(tmp_path):
    from agentic_core.lab import ext_runner as X
    from agentic_core.interop import versions as V
    import importlib.util
    spec = importlib.util.spec_from_file_location("g13_protocol_register2", ROOT / "scripts" / "protocol_register.py")
    PR = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(PR)
    # the five locks: present, whole, and each as it truly stands (nothing is fetched; the Owner installed four at
    # Sitting 1, 18 Dec 2026): a pending lock names no requirement and is refused; a pinned one pins every package by
    # version and its installed record's sha256, names no pending package, and names no adapter, so nothing is started
    for lib in LOCKS:
        head = X.lock(lib)
        if head["status"] == "pinned":
            assert head["requirements"] and "pending" not in head and not head.get("adapter"), lib
            assert all(re.fullmatch(r"[a-z0-9-]+==[0-9][0-9A-Za-z.+]* ; record-sha256=[0-9a-f]{64}", r)
                       for r in head["requirements"]), head["requirements"]
            with pytest.raises(X.Refused, match="names no adapter"):
                X.run(lib, {}, seconds=1.0)
        else:
            assert head["status"] == "pending" and not head["requirements"], lib
            with pytest.raises(X.Refused, match="pending"):
                X.run(lib, {}, seconds=1.0)
    # each SDK row names its environment, and the register's check is clean (no lock names a refused package)
    for ns in ("A2A", "AG_UI", "A2UI", "ACP_CLIENT"):
        assert V.rows()[ns]["sdk"]["environment"].startswith("locks/worker/")
    assert PR.problems() == []
    # the product's own locks name no official protocol library (decision C17)
    req = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
    lock = (ROOT / "poetry.lock").read_text(encoding="utf-8").lower()
    for lib in PR.LIBRARIES:
        assert f"\n{lib}==" not in "\n" + req and f'name = "{lib}"' not in lock, lib
    # the worker-only modules are refused in the product's process; the dev-group oracle mcp_types is not
    refused = set(X.refused_modules())
    assert {"a2a", "ag_ui", "acp", "a2ui"} <= refused and "mcp_types" not in refused
    assert X.DEV_ORACLES == {"mcp_types": "mcp_types"}
    finder = X.WorkerOnlyFinder(X.refused_modules())
    with pytest.raises(ImportError, match="worker-only"):
        finder.find_spec("a2a.types")
    # no product module imports an SDK (AST): agentic_core, api and scripts
    sdk_mods = {"a2a", "ag_ui", "acp", "a2ui", "a2ui_a2a", "ap2", "acp_sdk", "agentic_commerce_protocol", "mcp"}
    for f in _py_files("agentic_core", "scripts"):
        for mod, _name in _imports(f):
            assert mod.split(".")[0] not in sdk_mods, (f, mod)
    for f in _py_files("agentic_core"):
        assert all(m.split(".")[0] != "mcp_types" for m, _n in _imports(f)), f


def test_w3301_the_register_is_rows_of_the_one_capability_register_and_the_backbone_reads_it(client, monkeypatch):
    from agentic_core.interop import versions as V
    cen = json.loads((ROOT / "docs" / "CAPABILITY_CENSUS.json").read_text(encoding="utf-8"))
    proto = {e["id"]: e for e in cen["capabilities"] if e["kind"] == "protocol"}
    assert set(proto) == {f"protocol:{ns}" for ns in V.rows()}
    assert all(e["sources"] == [f"docs/PROTOCOL_REGISTER.json#{e['id'].split(':', 1)[1]}"] for e in proto.values())
    #  CHANGED ON PURPOSE (2026-12-13, merged round G26 W3306-W3307): A2A is built and off (built_off), so its row
    #  exists; a namespace still not built (AG-UI) does not, and nothing is implemented (switched on) below
    assert proto["protocol:MCP"]["exists"] is True and proto["protocol:A2A"]["exists"] is True
    #  CHANGED ON PURPOSE (2026-12-18, merged round G21 W3313-W3317): AG-UI is built and off (built_off), so its row
    #  exists; a namespace still not built (A2UI) does not
    #  CHANGED ON PURPOSE (2026-12-19, merged round G22 W3318-W3320): A2UI is built and off (built_off), so its row
    #  exists too
    assert proto["protocol:AG_UI"]["exists"] is True and proto["protocol:A2UI"]["exists"] is True
    assert not (ROOT / "docs" / "PROTOCOL_COMPATIBILITY.json").exists()                # no second register
    # /backbone/register and /backbone/health compute `implemented` from the register: none built here
    assert V.implemented() == []
    reg = client.post("/api/v1/vbs/backbone/register", json={"agent_id": "g13-probe", "capabilities": []}).json()
    assert reg["protocols"]["implemented"] == [] and client.get(
        "/api/v1/vbs/backbone/health").json()["protocol_stack"]["implemented"] == []
    from agentic_core.api import vbs_systems
    monkeypatch.setattr(vbs_systems._interop_versions, "implemented", lambda root=None: ["A2A"])
    reg = client.post("/api/v1/vbs/backbone/register", json={"agent_id": "g13-probe2", "capabilities": []}).json()
    assert reg["protocols"]["implemented"] == ["A2A"] and reg["protocols"]["status"]["A2A"] == "built"
    assert "A2A" not in reg["protocols"]["named_not_implemented"]


# ═══ W3302 (AP-03, P17.3): the one list, the keys, the signature, the listener ══════════════════════════════════════
@pytest.mark.parametrize("signin", [False, True])
def test_w3302_every_request_is_signed_by_a_listed_callers_key_whatever_sign_in_says(monkeypatch, tmp_path, signin):
    from agentic_core.interop import peer_auth, peers
    account = _isolate(monkeypatch, tmp_path, signin)
    rec, key, pem = _peer(account)
    c = _client()
    ok = _post(c, pem, key["key_id"])
    assert ok.status_code == 200 and ok.json()["peer"]["id"] == rec["id"], ok.text
    # no signature
    r = c.post(PEER_PATH, content=b"{}")
    assert r.status_code == 401 and r.json()["detail"] == peer_auth.UNAUTHENTICATED
    # a bad signature: signed by another key under this key's id
    _other, _k2, pem2 = _peer(account)
    assert _post(c, pem2, key["key_id"]).status_code == 401
    # a changed query, a changed body, a changed path
    assert _post(c, pem, key["key_id"], query="a=1", sign_query="a=2").status_code == 401
    assert _post(c, pem, key["key_id"], body=b'{"a":1}', sign_body=b'{"a":2}').status_code == 401
    assert _post(c, pem, key["key_id"], sign_path="/interop/v1/other").status_code == 401
    # the query is canonical: the same pairs in another order verify
    assert _post(c, pem, key["key_id"], query="b=2&a=1", sign_query="a=1&b=2").status_code == 200
    # skew: 121 s either side refused, 119 s accepted, against a clock held still for these three (PR 486, -n 4 under
    # load: `int(time.time()) + 121` read 120 s ahead by the time the request was verified a second later, and passed)
    _t0 = float(int(time.time()))
    with monkeypatch.context() as _m:
        _m.setattr(peer_auth, "time", types.SimpleNamespace(time=lambda: _t0))
        assert _post(c, pem, key["key_id"], created=int(_t0) - 121).status_code == 401
        assert _post(c, pem, key["key_id"], created=int(_t0) + 121).status_code == 401
        assert _post(c, pem, key["key_id"], created=int(_t0) - 119).status_code == 200
    # a reused nonce
    n = "g13-nonce-" + "x" * 10
    assert _post(c, pem, key["key_id"], nonce=n).status_code == 200
    assert _post(c, pem, key["key_id"], nonce=n).status_code == 401
    # a key id one character off is unknown (ids compared in constant time, no early exit)
    near = key["key_id"][:-1] + ("0" if key["key_id"][-1] != "0" else "1")
    assert _post(c, pem, near).status_code == 401
    # a revoked key: the next request is refused; a rotated key: the old one refused, the new one served
    k2, pem_b = peers.issue_key(rec["id"], 30, rotate=True)
    assert _post(c, pem_b, k2["key_id"]).status_code == 401          # G84 (FU-2924): not admitted until signed again
    import owner_key_helper
    owner_key_helper.sign_peer(rec["id"])
    assert _post(c, pem, key["key_id"]).status_code == 401
    assert _post(c, pem_b, k2["key_id"]).status_code == 200
    peers.revoke_key(rec["id"], k2["key_id"])
    assert _post(c, pem_b, k2["key_id"]).status_code == 401
    # a revoked caller: refused at its next request, kept (never deleted)
    k3, pem_c = peers.issue_key(rec["id"], 30)
    owner_key_helper.sign_peer(rec["id"])                 # G84 (FU-2924)
    assert _post(c, pem_c, k3["key_id"]).status_code == 200
    peers.revoke(rec["id"])
    assert _post(c, pem_c, k3["key_id"]).status_code == 401
    assert peer_auth.authorize_peer({"peer_id": rec["id"]}, "interop.peer") == (401, peer_auth.UNAUTHENTICATED)
    assert peers.peer(rec["id"]) is None
    assert any(r2["id"] == rec["id"] and r2["revoked_at"] for r2 in peers.rows())
    # an expired key
    rec4, k4, pem_d = _peer(account)
    from agentic_core.config import atomic_write_json, read_json_strict
    from agentic_core.mcp import grants
    led = read_json_strict(grants.ledger_path(), list, expect=list)
    for r4 in led:
        if r4.get("id") == rec4["id"]:
            r4["keys"][0]["expires_at"] = "2020-01-01T00:00:00Z"
    atomic_write_json(grants.ledger_path(), led)
    assert _post(c, pem_d, k4["key_id"]).status_code == 401
    # a caller listed in the other sign-in mode is not this caller
    monkeypatch.setenv("AUTH_ENABLED", "false" if signin else "true")
    assert _post(c, pem2, _k2["key_id"]).status_code == 401
    # the check never reads AUTH_ENABLED (nor any switch) and nothing under interop/ writes it
    src = (ROOT / "agentic_core/interop/peer_auth.py").read_text(encoding="utf-8")
    code = ast.parse(src)
    names = {n.attr if isinstance(n, ast.Attribute) else n.id for n in ast.walk(code)
             if isinstance(n, (ast.Attribute, ast.Name))}
    assert "auth_enabled" not in names and "environ" not in names and "getenv" not in names
    for f in (ROOT / "agentic_core/interop").glob("*.py"):
        t = ast.parse(f.read_text(encoding="utf-8"))
        for n in ast.walk(t):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
                assert n.func.attr not in ("setenv", "putenv", "setdefault", "update", "pop") or not (
                    isinstance(n.func.value, ast.Attribute) and n.func.value.attr == "environ"), f
            if isinstance(n, (ast.Assign, ast.AugAssign)):
                for tg in (n.targets if isinstance(n, ast.Assign) else [n.target]):
                    assert not (isinstance(tg, ast.Subscript) and "environ" in ast.dump(tg)), f
            if isinstance(n, ast.Constant) and n.value == "AUTH_ENABLED":
                pytest.fail(f"{f.name} names AUTH_ENABLED as a value")


@pytest.mark.parametrize("signin", [False, True])
def test_w3302_nonces_fail_closed_and_the_rate_is_sixty_a_minute(monkeypatch, tmp_path, signin):
    from agentic_core.interop import peer_auth
    account = _isolate(monkeypatch, tmp_path, signin)
    rec, key, pem = _peer(account)
    c = _client()
    # 60 in a minute served, the 61st refused with 429
    codes = [_post(c, pem, key["key_id"]).status_code for _ in range(61)]
    assert codes[:60] == [200] * 60 and codes[60] == 429, codes[-3:]
    peer_auth._reset_rate()
    # a full nonce store refuses and evicts nothing inside the window
    monkeypatch.setattr(peer_auth, "NONCE_CAP", 64)
    store = peer_auth.nonce_path(rec["id"])
    held = json.loads(store.read_text(encoding="utf-8"))
    assert len(held) == 60
    for i in range(4):
        assert _post(c, pem, key["key_id"], nonce=f"g13-fill-{i:02d}-xxxxxxxx").status_code == 200
    r = _post(c, pem, key["key_id"])
    assert r.status_code == 503 and r.json()["detail"] == peer_auth.NONCES_FULL
    after = json.loads(store.read_text(encoding="utf-8"))
    assert set(held) <= set(after) and len(after) == 64
    # a nonce is dropped only once its 600 s have passed
    old = {n: t - 601 for n, t in after.items()}
    store.write_text(json.dumps(old), encoding="utf-8")
    assert _post(c, pem, key["key_id"]).status_code == 200
    assert len(json.loads(store.read_text(encoding="utf-8"))) == 1
    # an unreadable store refuses, fails closed
    store.write_text("{not json", encoding="utf-8")
    assert _post(c, pem, key["key_id"]).status_code == 503


def test_w3302_the_listener_is_a_separate_app_with_only_checked_routes_and_no_platform_route(monkeypatch, tmp_path):
    from starlette.routing import Mount, Route
    from starlette.responses import JSONResponse
    from agentic_core.interop import listener_app as LA
    account = _isolate(monkeypatch, tmp_path, False)
    rec, key, pem = _peer(account)
    c = _client()
    # any /api/v1/* path on the listener's app is 404, signed or not
    for path in ("/api/v1/vbs/backbone/register", "/api/v1/auth/me", "/api/v1/plan/followups", "/api/v1/x",
                 "/docs", "/openapi.json", "/"):
        assert c.get(path).status_code == 404, path
        assert _post(c, pem, key["key_id"], path=path).status_code == 404, path
    # a router with a route that lacks the peer check refuses to build (and so to start)
    async def bare(request):
        return JSONResponse({})
    for extra in ([Route(LA.PREFIX + "/open", bare, methods=["POST"])],
                  [Mount("/api", routes=[])],
                  [Route("/api/v1/thing", LA.peer_checked(lambda r, i, b: None))]):
        with pytest.raises(LA.Refused):
            LA.build_app(extra)
    #  W3498 (merged round G44, second half: PROTO-05's guard, seen not to fail with the prefix rule taken out, since the
    #  route above lacks @admitted as well): a route checked AND admitted, outside the prefix, refused for that alone
    whole = LA.peer_checked(lambda r, i, b: None)
    whole.__admitted__ = True
    assert LA.routes_refusal([Route(LA.PREFIX + "/g44b", whole)]) is None
    for path in ("/api/v1/thing", LA.PREFIX + "x/thing", "/interop/v10/thing"):
        assert LA.routes_refusal([Route(path, whole)]) == LA.REFUSE_ROUTES, path
    assert LA.routes_refusal(LA.build_app().routes) is None
    # never mounted in the platform's app, never on its socket
    app_src = (ROOT / "agentic_core" / "app_mvp.py").read_text(encoding="utf-8")
    assert "interop" not in app_src
    from agentic_core.app_mvp import app
    assert not [r for r in app.routes if str(getattr(r, "path", "")).startswith("/interop")]
    for f in _py_files("agentic_core"):
        if "interop" in f.relative_to(ROOT).parts:
            continue
        for mod, name in _imports(f):
            assert not (mod.startswith("agentic_core.interop") and ("listener_app" in mod or name == "listener_app")), f


def test_w3302_the_listener_never_starts_with_sign_in_off_and_is_off_at_launch(monkeypatch, tmp_path):
    from agentic_core.interop import listener_app as LA
    from agentic_core.sandbox import contain
    made = []

    class FakeServer:
        def __init__(self, config):
            made.append(config)

        def run(self):
            made.append("ran")
    _isolate(monkeypatch, tmp_path, False)
    # the switches are off by default, protected, and never handed to a contained process
    assert {"A2A_LISTEN", "AGUI_LISTEN"} <= set(contain.SWITCHES)
    prot = json.loads((ROOT / "docs" / "PROTECTED_PATHS.json").read_text(encoding="utf-8"))
    assert {"A2A_LISTEN", "AGUI_LISTEN"} <= {s["name"] for s in prot["settings"]}
    assert {"agentic_core/interop/**", "docs/PROTOCOL_REGISTER.json"} <= {p["glob"] for p in prot["paths"]}
    for f in (".env.example", "render.yaml", "Dockerfile", "docker-compose.yml"):
        p = ROOT / f
        if p.is_file():
            assert not re.search(r"(A2A|AGUI)_LISTEN\s*[:=]\s*[\"']?true", p.read_text(encoding="utf-8"), re.I), f
    # 1. sign-in off: refused whatever else is set (OD-P2a, C7); nothing is made or bound
    for sw in ("A2A_LISTEN", "AGUI_LISTEN"):
        monkeypatch.setenv(sw, "true")
    assert LA.start_refusal("127.0.0.1", 8711, main_host="127.0.0.1") == LA.REFUSE_SIGNIN_OFF
    assert LA.start_refusal("0.0.0.0", 8711, main_host="0.0.0.0") == LA.REFUSE_SIGNIN_OFF
    assert LA.serve("127.0.0.1", 8711, main_host="127.0.0.1", server_factory=FakeServer) == LA.REFUSE_SIGNIN_OFF
    assert made == [] and LA.OD_P2A_LISTENER_WITH_SIGNIN_OFF is False
    # (were OD-P2a ever reversed in code, the main app would still have to be on a loopback address)
    monkeypatch.setattr(LA, "OD_P2A_LISTENER_WITH_SIGNIN_OFF", True)
    assert LA.start_refusal("127.0.0.1", 8711, main_host="0.0.0.0") == LA.REFUSE_MAIN_HOST
    monkeypatch.setattr(LA, "OD_P2A_LISTENER_WITH_SIGNIN_OFF", False)
    # 2. sign-in on, every switch off (or not exactly "true"): refused (OD-P3, C13: off at launch)
    monkeypatch.setenv("AUTH_ENABLED", "true")
    for sw in ("A2A_LISTEN", "AGUI_LISTEN"):
        monkeypatch.delenv(sw, raising=False)
    assert LA.start_refusal("127.0.0.1", 8711) == LA.REFUSE_OFF
    for v in ("TRUE", "1", "yes", "on", " true"):
        monkeypatch.setenv("A2A_LISTEN", v)
        assert LA.start_refusal("127.0.0.1", 8711) == LA.REFUSE_OFF, v
    assert LA.serve("127.0.0.1", 8711, server_factory=FakeServer) == LA.REFUSE_OFF and made == []
    # 3. a contained process: refused first
    monkeypatch.setenv("A2A_LISTEN", "true")
    monkeypatch.setenv(contain.CONTAINED_MARKER, "1")
    assert LA.start_refusal("127.0.0.1", 8711) == LA.REFUSE_CONTAINED
    monkeypatch.delenv(contain.CONTAINED_MARKER)
    # 4. a host other than loopback only at the Owner's own terminal; 5. the port
    assert LA.start_refusal("0.0.0.0", 8711, terminal_check=lambda: "refused: not a terminal") == LA.REFUSE_HOST
    assert LA.start_refusal("127.0.0.1", 80) == LA.REFUSE_PORT
    assert LA.start_refusal("127.0.0.1", 8000, main_port=8000) == LA.REFUSE_PORT
    # 6. an unchecked route refuses the start
    real_build = LA.build_app
    monkeypatch.setattr(LA, "build_app", lambda extra=(): (_ for _ in ()).throw(LA.Refused(LA.REFUSE_ROUTES)))
    assert LA.start_refusal("127.0.0.1", 8711) == LA.REFUSE_ROUTES
    monkeypatch.setattr(LA, "build_app", real_build)
    # only then is a server made: on loopback by default, no access log (the fake never binds)
    assert LA.start_refusal(None, None) is None
    assert LA.serve(server_factory=FakeServer) == "listener: stopped"
    assert made[0].host == "127.0.0.1" and made[0].port == LA.DEFAULT_PORT and made[0].access_log is False
    assert made[1] == "ran"


def test_w3302_no_standing_permission_and_isolation_per_owner_and_entity(monkeypatch, tmp_path):
    from agentic_core.interop import peer_auth as PA, peers
    from agentic_core.mcp import grants
    account = _isolate(monkeypatch, tmp_path, True)
    vid, other = "vsb-0123456789", "vsb-abcdefabcd"
    owned = {vid}
    monkeypatch.setattr(grants, "scope_allowed", lambda kind, v, acct: None if (
        kind == "entity" and v in owned and isinstance(acct, dict)) else "refused")
    # an entity the listing account does not own is never in a caller's scope
    with pytest.raises(peers.Refused, match="owns it"):
        peers.add("Other entity", "protocol_peer", ["A2A"], [other], ["interop.peer"], account)
    # with sign-in on, a caller is listed by an administrator only
    with pytest.raises(peers.Refused, match="administrator"):
        peers.add("No admin", "protocol_peer", ["A2A"], [], ["interop.peer"], {"username": "u", "role": "user"})
    rec, key, pem = _peer(account, methods=("interop.peer", "a2a.message/send"), entities=(vid,))
    ident = {"peer_id": rec["id"]}
    assert PA.authorize_peer(ident, "interop.peer") is None
    assert PA.authorize_peer(ident, "interop.peer", entity=vid) is None
    # a method outside the list, an entity outside the list: 403; another caller's task: unknown
    assert PA.authorize_peer(ident, "tasks/cancel") == (403, PA.FORBIDDEN)
    assert PA.authorize_peer(ident, "interop.peer", entity=other) == (403, PA.FORBIDDEN)
    assert PA.authorize_peer(ident, "interop.peer", task_owner="peer-" + "0" * 32) == (404, PA.UNKNOWN)
    # a listed ACT is still refused: listing is a ceiling, never a standing permission (C6)
    assert PA.authorize_peer(ident, "a2a.message/send") == (403, PA.NEEDS_A_PERSON)
    assert "24 hours" in PA.NEEDS_A_PERSON and "person" in PA.NEEDS_A_PERSON
    # the entity's ownership is read again at every call: lost ownership refuses
    owned.clear()
    assert PA.authorize_peer(ident, "interop.peer", entity=vid) == (403, PA.FORBIDDEN)
    # the listing account is read again at every request: an account no longer an administrator lists nobody
    monkeypatch.setattr(grants, "_account_by_id", lambda aid: {"user_id": aid, "role": "user"})
    assert peers.peer(rec["id"]) is None and PA.authorize_peer(ident, "interop.peer") == (401, PA.UNAUTHENTICATED)
    # a peer record carries no grant: it is no kind the grant check reads, and no scope of a grant
    assert grants.current(rec["id"]) is None
    assert rec["kind"] == grants.KIND_PEER and grants.KIND_PEER in grants.KINDS


def test_w3302_one_list_in_the_one_ledger_public_keys_only_and_the_owners_terminal(monkeypatch, tmp_path, capsys,
                                                                                    caplog):
    from agentic_core.interop import __main__ as M, peers
    from agentic_core.mcp import grants
    from agentic_core.sandbox import contain
    _isolate(monkeypatch, tmp_path, False)
    caplog.set_level("DEBUG")
    # the terminal commands refuse in this process (stdin is not a terminal), in a contained process, in an agent
    # session; nothing is written
    assert M.main(["peers", "list"]) == 2
    monkeypatch.setenv(contain.CONTAINED_MARKER, "1")
    assert M.main(["peers", "list"]) == 2 and M.REFUSE_CONTAINED in capsys.readouterr().err
    monkeypatch.delenv(contain.CONTAINED_MARKER)
    monkeypatch.setenv("CLAUDECODE", "1")
    assert M.main(["peers", "list"]) == 2 and "AI agent" in capsys.readouterr().err
    monkeypatch.delenv("CLAUDECODE")
    assert not grants.ledger_path().exists()
    # at the Owner's terminal (the checks stubbed as passed), with the typed phrase
    monkeypatch.setattr(M, "_refusal", lambda: None)
    answers = iter(["list Owner listed", "wrong phrase"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    assert M.main(["peers", "add", "--label", "Owner listed", "--kind", "mcp_client", "--protocols", "MCP",
                   "--methods", "interop.peer"]) == 0
    pid = peers.rows()[0]["id"]
    assert M.main(["peers", "revoke", pid]) == 2 and REFUSE_IN(capsys.readouterr().err)
    monkeypatch.setattr("builtins.input", lambda prompt="": f"issue a key for {pid}")
    assert M.main(["key", "issue", pid, "--days", "91"]) == 2
    assert M.main(["key", "issue", pid, "--days", "30"]) == 0
    out = capsys.readouterr().out
    begin = "-----BEGIN " + "PRIVATE KEY-----"              # written in two parts: the tree holds no key block
    pem = out[out.index(begin):]
    assert out.count(begin) == 1
    # MCP-B03's leg: a token only for a listed mcp_client, whose admission the Owner signed (G84, FU-2924: through the
    # terminal's own command, the signature verified against the pin before it is kept; a wrong one is refused)
    assert peers.mcp_client_listed(pid) is False
    import owner_key_helper
    assert M.main(["peers", "sign-digest", pid]) == 0
    shown_digest = capsys.readouterr().out.strip().split()[-1]
    assert shown_digest == peers.admission_digest(peers.rows()[0])
    monkeypatch.setattr("builtins.input", lambda prompt="": "0" * 128)
    assert M.main(["peers", "signature", pid]) == 2 and peers.mcp_client_listed(pid) is False
    monkeypatch.setattr("builtins.input", lambda prompt="": owner_key_helper.sign_digest(shown_digest))
    assert M.main(["peers", "signature", pid]) == 0
    capsys.readouterr()
    assert peers.mcp_client_listed(pid) is True and peers.mcp_client_listed("peer-" + "f" * 32) is False
    # the private key is kept nowhere: not in the ledger, not in any file under the data root, not in a log
    from cryptography.hazmat.primitives import serialization
    seed = serialization.load_pem_private_key(pem.encode(), None).private_bytes(
        serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())
    marks = [("PRIVATE" + " KEY").encode(), seed, base64.b64encode(seed), seed.hex().encode()]
    for f in (tmp_path / "data").rglob("*"):
        if f.is_file():
            data = f.read_bytes()
            assert not any(m in data for m in marks), f
    assert not any(m.decode("latin-1") in caplog.text for m in marks)
    led = json.loads(grants.ledger_path().read_text(encoding="utf-8"))
    rec = [r for r in led if r["id"] == pid][0]
    assert rec["kind"] == "protocol_peer" and rec["made_by"] == peers.MADE_BY and "not verified" in rec["note"]
    assert rec["keys"][0]["public_key"].startswith("ed25519:") and set(rec["keys"][0]) == {
        "key_id", "public_key", "made_at", "expires_at", "revoked_at"}
    # the list shows no key material
    assert M.main(["peers", "list"]) == 0
    shown = capsys.readouterr().out
    assert pid in shown and "ed25519:" not in shown and "PRIVATE" not in shown
    # revocation by the Owner only: revoked, kept, and then mcp_client_listed is False
    monkeypatch.setattr("builtins.input", lambda prompt="": f"revoke {pid}")
    assert M.main(["peers", "revoke", pid]) == 0 and peers.mcp_client_listed(pid) is False
    # an erasure of the listing account marks its callers (the one erasure step of the one ledger)
    assert grants.KIND_PEER == peers.KIND
    # labels are screened: no address, host or path
    for bad in ("a" + "@" + "b", "http-caller", "x/y", "", "9starts-with-digit"):
        with pytest.raises(peers.Refused):
            peers.add(bad, "protocol_peer", ["A2A"])
    with pytest.raises(peers.Refused):
        peers.add("Fine", "protocol_peer", ["ANP"])
    with pytest.raises(peers.Refused):
        peers.add("Fine", "mcp_client", ["A2A"])
    fine = peers.add("Fine", "protocol_peer", ["A2A"])
    assert peers.mcp_client_listed(fine["id"]) is False                   # a protocol caller gets no MCP token
    with pytest.raises(peers.Refused, match="1 to 90"):
        peers.issue_key(fine["id"], 91)


@pytest.mark.parametrize("signin", [False, True])
def test_w3302_review1_no_mcp_caller_on_a_listener_no_weak_key_no_reordered_values_no_resolved_name(
        monkeypatch, tmp_path, signin):
    """Review 1 of G13. (1) The one list holds MCP's callers too: a remote MCP client, or a caller listed for MCP
    alone, holding a key is never answered by a protocol listener. (2) A public key of small order (or a
    non-canonical one) verifies forged signatures: it is never looked up. (3) One name's values keep their order in
    the signature base. (4) A host NAME is not a loopback address (a resolver decides where it binds)."""
    from agentic_core.config import atomic_write_json, read_json_strict
    from agentic_core.interop import listener_app as LA, peer_auth as PA, peers
    from agentic_core.mcp import grants
    account = _isolate(monkeypatch, tmp_path, signin)
    c = _client()
    # (1) MCP's callers, keyed, are refused on the listener and by authorize_peer; a listener caller is served
    mcp_rec, mcp_key, mcp_pem = _peer(account, kind="mcp_client", protocols=("MCP",))
    only_rec, only_key, only_pem = _peer(account, protocols=("MCP",))
    a2a_rec, a2a_key, a2a_pem = _peer(account, protocols=("A2A", "MCP"))
    assert _post(c, mcp_pem, mcp_key["key_id"]).status_code == 401
    assert _post(c, only_pem, only_key["key_id"]).status_code == 401
    assert _post(c, a2a_pem, a2a_key["key_id"]).status_code == 200
    for rec in (mcp_rec, only_rec):
        assert PA.authorize_peer({"peer_id": rec["id"]}, "interop.peer") == (401, PA.UNAUTHENTICATED)
    # ... and by the peer check itself, before any later round's dispatcher is reached
    for pem, key in ((mcp_pem, mcp_key), (only_pem, only_key)):
        with pytest.raises(PA.PeerRefused) as refused:
            PA.verify("POST", PEER_PATH, "", HOST, b"{}",
                      PA.sign(pem, key["key_id"], "POST", PEER_PATH, "", HOST, b"{}"))
        assert refused.value.status == 401
    assert peers.mcp_client_listed(mcp_rec["id"]) is True                 # still MCP-B03's caller
    # (3) one name's values reordered: another signature base, refused; names reordered: the same, served
    assert _post(c, a2a_pem, a2a_key["key_id"], query="a=2&a=1", sign_query="a=1&a=2").status_code == 401
    assert _post(c, a2a_pem, a2a_key["key_id"], query="b=1&a=2&a=1", sign_query="a=2&a=1&b=1").status_code == 200
    # (2) every small-order point (both sign bits) and a non-canonical y: never a key, and no forgery verifies
    p = 2 ** 255 - 19
    weak = []
    for y in sorted(peers.SMALL_ORDER_Y) + [p, p + 1]:
        for sign in (0, 1):
            weak.append((y | (sign << 255)).to_bytes(32, "little"))
    assert peers.weak_public_key(b"\x00" * 31) and all(peers.weak_public_key(w) for w in weak)
    good_raw = base64.b64decode(a2a_key["public_key"][len(peers.PUBLIC_PREFIX):])
    assert not peers.weak_public_key(good_raw)
    for w in weak:
        led = read_json_strict(grants.ledger_path(), list, expect=list)
        for r in led:
            if r.get("id") == a2a_rec["id"]:
                r["keys"][0]["public_key"] = peers.PUBLIC_PREFIX + base64.b64encode(w).decode()
        atomic_write_json(grants.ledger_path(), led)
        assert peers.key_lookup(a2a_key["key_id"]) is None
        h = PA.sign(a2a_pem, a2a_key["key_id"], "POST", PEER_PATH, "", HOST, b"{}")
        forged = (1).to_bytes(32, "little") + b"\x00" * 32               # R the identity, S zero
        h["Signature"] = "sig1=:" + base64.b64encode(forged).decode() + ":"
        assert c.post(PEER_PATH, content=b"{}", headers=h).status_code == 401
    # (4) a host name is not loopback: it needs the Owner's terminal; an address literal does not
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setenv("A2A_LISTEN", "true")
    no_terminal = lambda: "refused: not a terminal"                       # noqa: E731
    for name in ("localhost", "[::1]", "localhost."):
        assert LA.start_refusal(name, 8711, terminal_check=no_terminal) == LA.REFUSE_HOST, name
    for lit in ("127.0.0.1", "::1"):
        assert LA.start_refusal(lit, 8711, terminal_check=no_terminal) is None, lit
    #  CHANGED ON PURPOSE (G19, W3304): the loopback is the literal 127.0.0.1 or ::1 only (interop/admit.LOOPBACK);
    #  another address of 127.0.0.0/8 is the Owner's choice at the terminal, as a name is
    assert LA.start_refusal("127.0.0.2", 8711, terminal_check=no_terminal) == LA.REFUSE_HOST


def REFUSE_IN(err: str) -> bool:
    from agentic_core.interop import __main__ as M
    return M.REFUSE_PHRASE in err


def test_w3302_static_the_writers_are_the_terminals_alone_nothing_connects_out_and_no_money_path():
    interop = ROOT / "agentic_core" / "interop"
    writers = {"add", "revoke", "issue_key", "revoke_key"}
    # no product, tool or loop path imports the list's writers or the signer, except the Owner's terminal
    for f in _py_files("agentic_core", "scripts"):
        rel = f.relative_to(ROOT).as_posix()
        if rel in ("agentic_core/interop/__main__.py", "agentic_core/interop/peers.py"):
            continue
        src = f.read_text(encoding="utf-8", errors="replace")
        for mod, name in _imports(f):
            if mod == "agentic_core.interop.peers":
                assert name not in writers, (rel, name)
            if mod == "agentic_core.interop" and name == "peers":
                tree = ast.parse(src)
                used = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)
                        and isinstance(n.value, ast.Name) and n.value.id == "peers"}
                assert not (used & writers), (rel, used & writers)
        #  CHANGED ON PURPOSE (2026-12-24, merged round G94: FU-2876): exactly one product module signs, with THIS instance's
        #  own key, for the one sender's requests to a mesh peer (test_g94_the_one_sender_alone_signs_)
        assert "peer_auth.sign(" not in src or rel == "agentic_core/interop/mesh_private.py", rel
    # nothing under interop/ connects outward, and no money path: no client library, no socket, no payment module
    outward = {"socket", "http.client", "urllib.request", "httpx", "requests", "aiohttp", "websockets", "smtplib",
               "ftplib", "ssl"}
    #  CHANGED ON PURPOSE (2026-12-18, merged round G35: W3325, W3326): the Agentic Commerce facade under
    #  interop/commerce/ completes a WST checkout through the marketplace's own purchase, refunds through its
    #  _refund_or_record, reads the economy's existing materiality hold and books a refund as a cost; those three modules
    #  and no other money module are named there (no payment module anywhere); every other file under interop/ names none
    COMMERCE_MONEY = {"agentic_core.api.marketplace", "agentic_core.economy.governance", "agentic_core.economy.revenue"}
    for f in interop.rglob("*.py"):
        in_commerce = f.parent.name == "commerce"
        for mod, name in _imports(f):
            assert mod.split(".")[0] not in outward and mod not in outward, (f.name, mod)
            if in_commerce and (mod in COMMERCE_MONEY or f"{mod}.{name}" in COMMERCE_MONEY):
                continue
            assert "payments" not in mod and "economy" not in mod and "marketplace" not in mod, (f.name, mod)
        src = f.read_text(encoding="utf-8")
        assert "REAL_MONEY" not in src and "stripe" not in src.lower(), f.name
    # the issuing of keys is reached from the terminal only; the module that issues prints nothing
    peers_src = (interop / "peers.py").read_text(encoding="utf-8")
    assert "print(" not in peers_src and "logging" not in peers_src and "logger" not in peers_src
    # key ids and body digests are compared in constant time: a compare_digest call in the code (not a docstring), and
    # no == on a key id or a digest
    for fname, func, names in (("peers.py", "key_lookup", ("key_id", "want")), ("peer_auth.py", "verify", ("cd",))):
        tree = ast.parse((interop / fname).read_text(encoding="utf-8"))
        fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == func)
        calls = [n for n in ast.walk(fn) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                 and n.func.attr == "compare_digest"]
        assert calls, (fname, func, "no constant-time compare")
        for n in ast.walk(fn):
            if isinstance(n, ast.Compare) and any(isinstance(o, (ast.Eq, ast.NotEq)) for o in n.ops):
                used = {x.id for x in ast.walk(n) if isinstance(x, ast.Name)} | {
                    x.attr for x in ast.walk(n) if isinstance(x, ast.Attribute)}
                consts = {x.value for x in ast.walk(n) if isinstance(x, ast.Constant)}
                assert not (used & set(names)) and "key_id" not in consts, (fname, func, ast.dump(n)[:120])
    # one list: no second list of callers anywhere (no peers.json, no clients list)
    for f in _py_files("agentic_core"):
        s = f.read_text(encoding="utf-8", errors="replace")
        assert '"peers.json"' not in s and "'peers.json'" not in s, f
    # the Phase 17 package imports nothing on import
    init = ast.parse((interop / "__init__.py").read_text(encoding="utf-8"))
    assert not [n for n in init.body if isinstance(n, (ast.Import, ast.ImportFrom))]


# ═══ the charter (W3301): Phase 17 in the plan ═══════════════════════════════════════════════════════════════════════
def test_g13_charter_phase_17_is_written_and_measured_and_p14_14_is_done_on_its_record():
    from agentic_core import plan_followups as fu
    fable = (ROOT / "docs" / "FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8")
    assert "PHASE P17 — AGENT PROTOCOLS" in fable
    items = {i["slot"]: i for i in fu.plan_items(fable)}
    p17 = sorted((s for s in items if s.startswith("P17.")), key=lambda s: int(s.split(".")[1]))
    want = [f"P17.{n}" for n in range(1, 47) if n != 24]
    assert p17 == want, p17
    #  CHANGED ON PURPOSE (W3498, 2026-12-26): P17.2 is marked: nothing its register names is pending, each clause held
    assert items["P17.1"]["done"] and items["P17.3"]["done"] and items["P17.2"]["done"]
    #  CHANGED ON PURPOSE (G164, the Owner's ruling of 2026-12-26): P14.14 is done on its record that the
    #  revision is not published; the move itself (FU-2982) is built after launch and rides P14.10
    assert items["P14.14"]["done"] and not items["P14.10"]["done"]
    reg = json.loads((ROOT / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))
    open_slots = {r["slot"] for r in reg["items"] if r.get("status") == "open"}
    for s in want:
        if not items[s]["done"]:
            #  CHANGED ON PURPOSE (G195, 2026-12-27): what is left of P17.34 is the Owner's word (FU-3531), whose row is kept
            #  among the Owner's and names the item it is for
            assert s in open_slots or any(str(r.get("slot_source")).startswith(f"OWNER (the Owner's word on {s})") for r in reg["items"]
                                          if r.get("status") == "open" and r.get("owner_gated")), f"{s} rides no open row"
    # MCP-F01's row: open, not the Owner's, on P14.10 (after launch)
    f01 = [r for r in reg["items"] if r.get("slot") == "P14.10" and "MCP-F01" in r.get("title", "")
           and r.get("status") == "open"]
    assert f01 and all(r["owner_gated"] is False for r in f01)
    # the Owner's sitting (1) row for the schemas and the SDK environments, and its line in the checklist.
    # CHANGED ON PURPOSE (W3485): the row (FU-2768) closed on the Owner's sitting H act 4 (25 Dec 2026: every schema
    # vendored, the SDKs installed at Sitting 1), so it is held closed by that act, no longer open
    owner = [r for r in reg["items"] if r.get("slot") == "OWNER" and "protocol schemas" in r.get("title", "")]
    assert owner, "no Owner row for the schemas and SDK environments"
    assert owner[0]["status"] == "open" or (owner[0]["status"], owner[0]["closed_by"]) == ("done", "W3485"), owner[0]
    sittings = (ROOT / "docs" / "OWNER_SITTINGS.md").read_text(encoding="utf-8")
    s1 = sittings[sittings.index("## Sitting 1"):sittings.index("## Sitting 2")]
    assert owner[0]["id"] in s1 and "scripts/protocol_register.py vendor" in s1 and "locks/worker/a2a.txt" in s1
    # the audit's order lists P5.22 after Phase 17's build items, and the items after launch after it
    assert {"P17.2", "P17.3", "P17.36"} <= set(fu.ORDERED_AFTER_ITEMS["P5.22"])
    assert {"P17.12", "P17.21", "P17.27", "P17.34", "P17.37", "P17.46"} <= set(fu.ORDERED_AFTER_AUDIT["P5.22"])
    # no switch set anywhere in the charter's words, and none set in this process by it
    assert os.environ.get(EXTERNAL, "") in ("", "false", "0")
