"""G151 (FU-3045, FU-3072, FU-2955, FU-2956, FU-2957, FU-2845, FU-2962, FU-2977, FU-2978, FU-2979, FU-2763, FU-1861): what
the first live runs on GitHub's runners taught, held here with stand-ins (nothing connects outward; every record is made up).

test_g151_reader_    the change log's reader (.github/heavy/changes_service.py): Kafka's own offsets, operations and rows,
                     nothing else; the loopback only; the change-capture module lands through it;
test_g151_module_    the module and the kit as corrected: the PostgreSQL connector's own writing settings, one plain-text line,
                     the text's field in the release read, and an answer that names no text refused;
test_g151_own_env_   DuckDB and Docling outside the sandbox block in CI only (the Owner's ruling of 26 Dec 2026, "Keep the
                     block"): the product has no such door, the process is held by the operating system and refuses itself
                     when it is not;
test_g151_caps_      the release image's measurement: caps read and held, each route's own memory peak, the ramp;
test_g151_records_   the kept records of the runs, and each row closed only on a record that holds what it asks."""
from __future__ import annotations

import http.server
import importlib.util
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import threading

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
READER = ROOT / ".github/heavy/changes_service.py"
CHILD = ROOT / ".github/heavy/own_env_child.py"


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _serve(handler):
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def _line(offset, table, op, after, front="Partition:0\t"):
    return f"{front}Offset:{offset}\t" + json.dumps({"schema": {}, "payload": {
        "before": None, "after": after, "op": op, "source": {"table": table}}}) + "\n"


def test_g151_reader_gives_kafkas_own_offsets_and_rows_and_leaves_out_what_is_not_a_change():
    C = _load(READER, "g151_reader")
    log = C.Log()
    row = {"id": 7001, "town": "Sampleford"}
    for ln in (_line(0, "customers", "r", row), _line(1, "customers", "c", dict(row, id=7002)), _line(0, "orders", "r", row),
               _line(4, "customers", "d", None), "Partition:0\tOffset:5\tnull\n", "Partition:1\tOffset:9\t{}\n",
               "Offset:6\tnot json\n", 'Partition:0\tOffset:7\t{"payload": {"op": "c"}}\n', "a stray line\n"):
        log.take(ln)
    assert log.after("customers", -1) == [{"offset": 0, "table": "customers", "op": "r", "after": row},
                                          {"offset": 1, "table": "customers", "op": "c", "after": dict(row, id=7002)},
                                          {"offset": 4, "table": "customers", "op": "d", "after": None}]
    assert [c["offset"] for c in log.after("customers", 1)] == [4] and log.after("customers", 4) == []
    assert [c["offset"] for c in log.after("orders", -1)] == [0] and log.left_out == 5
    src = READER.read_text(encoding="utf-8")
    assert C.HOST == "127.0.0.1" and C.PORT == 8083 and set(re.findall(r"\d+(?:\.\d+){3}", src)) == {"127.0.0.1"}
    assert not re.search(r"(?<!op\.)\b(open|write_text|write_bytes)\(", src), "the reader writes a file"
    assert "def do_POST" not in src and "def do_PUT" not in src and "def do_DELETE" not in src


def test_g151_reader_serves_the_module_which_lands_the_changes_once(monkeypatch):
    """The module, live over the reader, the reader over a stand-in for Kafka Connect: its two reads passed on, the changes
    landed in staging, nothing read twice; any other path is not found."""
    import dataclasses
    import heavy_ci as H
    from agentic_core.adapters import recorded as R, service as SV
    from agentic_core.migration import cdc as CDC
    rec = R.load(ROOT / SV.HEAVY_SERVICES["cdc"].recording)
    bodies = {e["path"]: e["body"] for e in rec["exchanges"] if e["path"] != "/changes"}

    class Connect(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            raw = json.dumps(bodies.get(self.path, {})).encode()
            self.send_response(200 if self.path in bodies else 404)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
    C = _load(READER, "g151_reader_live")
    up, up_port = _serve(Connect)
    C.CONNECT = f"http://127.0.0.1:{up_port}"
    changes = next(e["body"]["changes"] for e in rec["exchanges"] if e["path"] == "/changes")
    for ch in changes:
        C.LOG.take(_line(ch["offset"], ch["table"], ch["op"], ch["after"]))
    srv, port = _serve(C.Handler)
    try:
        svc = SV.HEAVY_SERVICES["cdc"]
        monkeypatch.setitem(SV.HEAVY_SERVICES, "cdc", dataclasses.replace(svc, port=port))
        monkeypatch.setenv(svc.switch, "true")
        src = CDC.CdcSource(H.made_up_mandate(), CDC.client(live=True), by=H.PERSON)
        out = CDC.land_changes(src, "customers")
        assert (out["landed"], out["deletes_not_landed"], out["zone"]) == (3, 1, "raw"), out
        assert CDC.land_changes(src, "customers")["landed"] == 0
        run = H.Run("cdc", io.StringIO())
        for path, want in (("/connectors", 404), ("/changes?table=customers", 422), ("/changes?table=x;y&after=1", 422),
                           ("/connectors/workstation-reference/config?x=1", 404)):
            assert run.request("GET", port, path)[0] == want, path
    finally:
        for s in (srv, up):
            s.shutdown()
            s.server_close()


def test_g151_module_refuses_a_postgresql_connector_that_would_write_and_keeps_every_earlier_refusal():
    from agentic_core.adapters import recorded as R, service as SV
    from agentic_core.migration import cdc as CDC
    rec = R.load(ROOT / SV.HEAVY_SERVICES["cdc"].recording)
    good = next(e["body"] for e in rec["exchanges"] if e["path"].endswith("/config"))
    assert CDC.config_refusal(good) is None
    for k, v in (("publication.autocreate.mode", "all_tables"), ("publication.autocreate.mode", None),
                 ("heartbeat.action.query", "INSERT INTO x VALUES (1)"), ("signal.data.collection", "public.signals")):
        why = CDC.config_refusal(dict(good, **{k: v}))
        assert why and k in why and "INSERT" not in why, (k, why)
    assert "read.only" in CDC.config_refusal({k: v for k, v in good.items() if k != "read.only"})
    #  the live run's settings are the committed connector's, and the recording holds them (with Kafka Connect's "name")
    sent = json.loads((ROOT / ".github/heavy/cdc/connector.json").read_text(encoding="utf-8"))
    assert dict(sent, name=CDC.CONNECTOR) == good


def test_g151_module_reads_one_plain_line_where_named_and_refuses_an_answer_that_names_no_text(monkeypatch):
    import dataclasses
    import heavy_ci as H
    from agentic_core.adapters import service as SV
    from agentic_core.migration import extract_text as T
    answer = {"version": b"Apache Tika 0.0.0\n", "part": [{"Content-Type": "application/pdf", "tk:content": "made up"}]}
    asked = []

    class Server(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _reply(self):
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            asked.append((self.path, self.headers.get("Accept")))
            plain = self.path == "/version"
            ok = not plain or self.headers.get("Accept") == "text/plain"     # as the live server: 406 to a JSON request
            raw = (answer["version"] if plain else json.dumps(answer["part"]).encode()) if ok else b""
            self.send_response(200 if ok else 406)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        do_GET = do_PUT = _reply
    srv, port = _serve(Server)
    try:
        svc = SV.HEAVY_SERVICES["tika"]
        assert svc.plain == ("/version",) and all(("GET", p) in svc.allowed for p in svc.plain)
        assert not any(s.plain for s in list(SV.SERVICES.values()) + [SV.HEAVY_SERVICES["cdc"], SV.HEAVY_SERVICES["pm4py"]])
        monkeypatch.setitem(SV.HEAVY_SERVICES, "tika", dataclasses.replace(svc, port=port))
        monkeypatch.setenv(svc.switch, "true")
        cl = T.client(live=True)
        assert cl.get("/version") == "Apache Tika 0.0.0" and asked[-1] == ("/version", "text/plain")
        for bad in (b"two\nlines", b"", b"x" * 201, b"\xff\xfe"):
            answer["version"] = bad
            with pytest.raises(SV.Refused, match="not one short line"):
                cl.get("/version")
        mid = H.made_up_mandate()
        item = H.land(mid, "delivery-note.pdf", H.made_up_pdfs()[0][1])
        assert T.extract(mid, item["item_id"], cl, by=H.PERSON)["text"] == "made up"
        assert asked[-1][1] == "application/json"
        answer["part"] = [{"Content-Type": "application/pdf", "another:name": "made up"}]
        with pytest.raises(T.Refused, match="names no text"):
            T.extract(mid, item["item_id"], cl, by=H.PERSON)
    finally:
        srv.shutdown()
        srv.server_close()


def test_g151_own_env_is_ci_only_for_the_two_tools_the_ruling_names_and_the_product_has_no_such_door(monkeypatch, tmp_path):
    import heavy_ci as H
    from agentic_core.lab import ext_runner as X
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    with pytest.raises(H.Stop, match="GitHub runner only"):
        H.own_env()
    assert H.OUTSIDE_THE_BLOCK == ("docling", "duckdb")
    #  nothing the product runs names the child, the driver or systemd's holder; ext_runner still starts under the block
    hits = [p.relative_to(ROOT).as_posix() for p in (ROOT / "agentic_core").rglob("*.py")
            if re.search(r"own_env_child|heavy_ci|systemd-run|OUTSIDE_THE_BLOCK", p.read_text(encoding="utf-8", errors="replace"))]
    assert hits == [], hits
    runner = (ROOT / "agentic_core/lab/ext_runner.py").read_text(encoding="utf-8")
    assert '"sitecustomize.py"' in runner and '"WS_SANDBOX_NET": "none"' in runner
    child = (ROOT / "agentic_core/lab/_ext_child.py").read_text(encoding="utf-8")
    assert "if not _block_loaded():" in child
    #  the process is started held: its own network, the file system read only but its folder, the tree and data unreadable
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    head = dict(X.lock("duckdb"), status="pinned")
    monkeypatch.setattr(X, "lock", lambda lib, folder=None: dict(head, lib=lib, status=head["status"]))
    seen = []

    def fake(argv, **kw):
        cwd = pathlib.Path(next(a for a in argv if a.startswith("--working-directory=")).split("=", 1)[1])
        seen.append((argv, kw, sorted(p.name for p in cwd.iterdir()), (cwd.parent / "adapter.py").read_bytes()))
        return subprocess.CompletedProcess(argv, 0, b'{"ok":true,"result":{"columns":[]}}\n', b"")
    monkeypatch.setattr(H.subprocess, "run", fake)
    start = H.own_env()
    got = start("duckdb", {"op": "refusals"}, seconds=120, inputs={"staged.csv": b"id\n1\n"})
    assert got["outcome"] == "answered" and got["result"] == {"columns": []} and "ruling of 26 Dec 2026" in got["network"]
    argv, kw, files, adapter = seen[0]
    work = str(pathlib.Path(argv[-1]).parent)
    held = {a.split("=", 1)[1] for a in argv if a.startswith("--property=")}
    assert argv[:4] == ["sudo", "-n", "systemd-run", "--quiet"] and {
        "PrivateNetwork=yes", "ProtectSystem=strict", f"ReadWritePaths={work}", f"InaccessiblePaths={ROOT}",
        f"InaccessiblePaths={tmp_path / 'data'}", "NoNewPrivileges=yes", "RuntimeMaxSec=120"} <= held, held
    assert files == ["staged.csv"] and adapter == (ROOT / head["adapter"]).read_bytes() and not os.path.exists(work)
    env = {a.split("=", 2)[1] for a in argv if a.startswith("--setenv=")}
    assert env <= {"HOME", "TMPDIR", "PYTHONIOENCODING", "WS_OWN_BESIDE", "WS_OWN_DENIED", "WS_EXT_SITE", "WS_EXT_DATA",
                   "LD_LIBRARY_PATH"}, env                  # nothing of the runner's environment is handed on
    with pytest.raises(H.Stop):
        start("openlineage", {"op": "evaluate"})            # any other tool stays under the block
    head["status"] = "pending"
    with pytest.raises(H.Stop):
        start("duckdb", {"op": "refusals"})
    assert len(seen) == 1


def test_g151_own_env_child_refuses_itself_when_it_is_not_held(monkeypatch, tmp_path):
    C = _load(CHILD, "g151_child")
    denied = tmp_path / "denied"
    monkeypatch.setenv("WS_OWN_BESIDE", str(tmp_path))
    monkeypatch.setenv("WS_OWN_DENIED", str(denied))         # a folder that cannot be listed (absent)
    monkeypatch.setattr(C.socket, "if_nameindex", lambda: [(1, "lo"), (2, "eth0")])
    assert C.held() == "an interface beyond the loopback"
    monkeypatch.setattr(C.socket, "if_nameindex", lambda: [(1, "lo")])
    routes = ["Iface\tDestination\n"]
    real_open = open
    monkeypatch.setattr(C, "open", lambda p, *a, **k: io.StringIO("".join(routes)) if p == "/proc/net/route"
                        else real_open(p, *a, **k), raising=False)
    routes.append("lo\t0\n")
    assert C.held() == "a route leads out"
    routes.pop()
    assert C.held() == "a file could be made outside the work folder" and list(tmp_path.iterdir()) == []
    monkeypatch.setenv("WS_OWN_BESIDE", str(tmp_path / "absent"))      # nothing can be made there
    denied.mkdir()
    assert C.held() == "the checkout could be read"
    denied.rmdir()
    assert C.held() is None
    src = CHILD.read_text(encoding="utf-8")
    assert src.index("why = held()") < src.index("exec(compile("), "the adapter is loaded before the check"


def test_g151_caps_are_read_and_held_each_route_has_its_own_peak_and_the_ramp_ends_at_a_refusal(monkeypatch, tmp_path):
    import heavy_ci as H
    import release_caps_measure as RCM
    #  each route's own memory, read while it is asked: the peak is seen though it is gone when the answer is
    level = [100.0]

    def get(path):
        import time
        level[0] = 300.0 if path == "/heavy" else 100.0
        time.sleep(0.2 if path == "/heavy" else 0.12)
        level[0] = 100.0
        return 200, 0.2 if path == "/heavy" else 0.1
    rec = RCM.measure(get, lambda: level[0], None, routes=("/light", "/heavy"), rounds=1, callers=(1,), watch=True)
    assert [r["memory_peak_mib"] for r in rec["routes"]] == [100.0, 300.0], rec["routes"]
    assert rec["refusal"]["callers_tried"][0]["memory_peak_mib"] == 300.0
    assert "memory_peak_mib" not in RCM.measure(get, lambda: 1.0, None, routes=("/light",), rounds=1, callers=(1,))["routes"][0]
    #  swap: a v2 group's own limit is read
    (tmp_path / "memory.max").write_text(str(1 << 30))
    (tmp_path / "memory.swap.max").write_text("0")
    (tmp_path / "cpu.max").write_text("25000 100000")
    assert {k: RCM.cgroup_caps(str(tmp_path), str(tmp_path))[k] for k in H.CAPS} == H.CAPS
    #  a container not held to the three caps is refused before anything is asked
    monkeypatch.setattr(H.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, "a" * 64 + "\n", ""))
    for k, v in (("cpu_share", None), ("memory_limit_mib", 2048.0), ("memory_swap_limit_mib", None)):
        monkeypatch.setattr(RCM, "cgroup_caps", lambda m, c, k=k, v=v: dict(H.CAPS, **{k: v}))
        with pytest.raises(H.Stop, match="not held to the release machine's caps"):
            H.caps(H.Run("caps", io.StringIO()))
