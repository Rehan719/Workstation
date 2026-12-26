"""G166 - five open rows nobody owned, closed before the freeze (or left open with what is left said):
  test_g166_fu3051_  remote access read against the published transport pages and driven over a loopback socket;
  test_g166_fu3421_  the loop's choose rule reads what a row waits on;
  test_g166_fu3062_  the protocol lab reads a release file by file, and times the loopback listener with sign-in on;
  (FU-3457's guard, test_g166_fu3457_, is beside the one journey driver's own, in test_g44a_journeys.py;)
  test_g166_fu3059_  the processor's stand-ins held to its own published samples; the row open.

Every person, business, record and key is made up; a switch is set by monkeypatch only, in the one process that needs it;
nothing connects anywhere but 127.0.0.1."""
from __future__ import annotations

import base64
import contextlib
import json
import os
import pathlib
import random
import re
import secrets
import subprocess
import sys
import threading
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
for _p in (str(ROOT), str(ROOT / "integration_tests"), str(ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def _row(fid):
    return next(r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]
                if r["id"] == fid)


# ══ FU-3051 - remote access over HTTP, against the published pages ═══════════════════════════════════════════════════
#  the official client, run by a throwaway python outside the repository with the address, the key, the Origin and a mode
OFFICIAL = '''
import asyncio, json, sys
import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
url, key, origin = sys.argv[1:4]
OWN = "workstation://person/entities"
async def one(mode, headers):
    seen, out = [], {}
    async def note(r):
        seen.append(r.status_code)
    try:
        async with httpx2.AsyncClient(headers=headers, trust_env=False, timeout=60,
                                      event_hooks={"response": [note]}) as http:
            async with Client(streamable_http_client(url, http_client=http), mode=mode) as c:
                out["protocol"] = c.protocol_version
                await c.list_tools()
                out["resources"] = OWN in [str(r.uri) for r in (await c.list_resources()).resources]
                out["read"] = "entities" in json.loads((await c.read_resource(OWN)).contents[0].text)
                try:
                    await c.call_tool("made_up_tool", {})
                    out["unknown_tool"] = "answered"
                except Exception as e:
                    out["unknown_tool"] = getattr(getattr(e, "error", None), "code", e.__class__.__name__)
    except BaseException as e:
        out["ended"] = "refused"
    out["statuses"] = sorted(set(seen))
    return out
async def main():
    ok = {"Origin": origin, "Authorization": "Bearer " + key}
    got = {m: await one(m, ok) for m in ("auto", "2026-07-28", "legacy")}
    got["auto, given no Origin"] = await one("auto", {"Authorization": ok["Authorization"]})
    print("G166" + json.dumps(got))
asyncio.run(main())
'''


@contextlib.contextmanager
def _listening(tmp_path, monkeypatch):
    """remote.serve() itself on a real 127.0.0.1 port in this process: two made-up people with a grant each, one listed
    client, sign-in, the switch and the Owner's row set for this test only."""
    import httpx
    import uvicorn
    import test_g95_mcp_remote as G95
    from agentic_core import config
    from agentic_core.auth import core
    from agentic_core.economy import living_vsbs  # noqa: F401 - bound to the worker's own root before it moves
    from agentic_core.interop import peers as PE
    from agentic_core.mcp import grants as G, remote as R
    (tmp_path / "data").mkdir()
    monkeypatch.setitem(config.settings.__dict__, "data_dir", str(tmp_path / "data"))
    monkeypatch.setattr(core, "_USER_STORE", tmp_path / "g166_users.json")
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    pw = "g166 made-up password " + secrets.token_hex(4)
    core._USER_STORE.write_text(json.dumps({n: {
        "user_id": f"{n}-id", "username": n, "role": role, "hashed_password": core._pwd_ctx.hash(pw),
        "created_at": "2026-12-01T00:00:00Z", "api_keys": []} for n, role in (
            ("g166-a", "user"), ("g166-b", "user"), ("admin", "admin"))}), encoding="utf-8")
    G95.on(monkeypatch)
    for n in ("g166-a", "g166-b"):
        G.make("person", 1, G.account_named(n), proof=G.prove_person(n, pw))
    cid = G95.signed(monkeypatch, PE.add("Made-up client", "mcp_client", ["MCP"], account=G.account_named("admin"),
                                         redirect_uris=[G95.BACK], origins=[G95.ORIGIN]))["id"]
    held, said = [], []

    def factory(conf):
        held.append(uvicorn.Server(conf))
        held[0].install_signal_handlers = lambda: None
        return held[0]
    for port in random.sample(range(20000, 30000), 20):
        said.clear()
        t = threading.Thread(target=lambda: said.append(R.serve(port=port, server_factory=factory)), daemon=True)
        t.start()
        end = time.monotonic() + 30
        while t.is_alive() and not (held and held[0].started) and time.monotonic() < end:
            time.sleep(0.02)
        if said != [R.REFUSE_BUSY]:
            break
    try:
        assert held and held[0].started and R.LIVE == [port], said
        base = f"http://127.0.0.1:{port}"
        with httpx.Client(base_url=base, follow_redirects=False, trust_env=False, timeout=60) as http:
            f = G95.Far({"names": {"a": "g166-a", "b": "g166-b"}, "pw": {"a": pw, "b": pw}},
                        R.RemoteAccess(base + "/mcp"), http)
            f.client_id = cid
            yield f, G95
    finally:
        if held:
            held[0].should_exit = True
        t.join(30)
    assert R.LIVE == []


def _driven(f, G95):
    """Each row of HTTP_DRIVEN sent over the socket: {what was sent: (status, the error's code)}, and the answers."""
    from agentic_core.mcp import remote as R
    a, b, over = f.token("a"), f.token("b"), f.token("a")
    assert f.http.post("/mcp/revoke", data={"token": over, "client_id": f.client_id},
                       headers={"Origin": G95.ORIGIN}).status_code == 200
    v = {"MCP_Protocol_Version": G95.MODERN}
    own = "workstation://person/entities"
    b64 = "=?base64?" + base64.b64encode(own.encode()).decode() + "?="
    listed = {"jsonrpc": "2.0", "id": 2, "method": "resources/list"}
    ended, theirs, live = f.handshake(a), f.handshake(b), f.handshake(a)
    session = {"Origin": G95.ORIGIN, "Authorization": f"Bearer {a}"}

    def drop(sid):
        return f.http.delete("/mcp", headers={**session, "Mcp-Session-Id": sid})
    assert drop(ended).status_code == 204

    def ask(method="tools/list", key=a, version=G95.MODERN, message=None, origin=G95.ORIGIN, more=None, **params):
        return f.post(key, message or G95.frame(method, version=version, **params), origin=origin, **{**v, **(more or {})})

    def whole_session():
        assert f.listed(a, live).status_code == 200
        return drop(live)

    def twice():
        return f.http.post("/mcp", content=json.dumps(G95.frame("tools/list")), headers=[
            *session.items(), ("Content-Type", "application/json"), ("Mcp-Method", "tools/list"),
            *[("MCP-Protocol-Version", G95.MODERN)] * 2])
    nocap = G95.frame("tools/list")
    del nocap["params"]["_meta"][G95.C]
    sent = {
        "server/discover": lambda: ask("server/discover"),
        "tools/list": lambda: ask(),
        "resources/read of the person's own entities": lambda: ask("resources/read", uri=own),
        "the same read, its name header in the Base64 form": lambda: ask("resources/read", uri=own, more={"Mcp_Name": b64}),
        "the same read, an ended session's id beside it": lambda: ask("resources/read", uri=own,
                                                                       more={"Mcp_Session_Id": ended}),
        "a 2025-11-25 session: initialize, a list, and DELETE": whole_session,
        "a notification": lambda: ask(message={"jsonrpc": "2.0", "method": "notifications/cancelled"}),
        "no Origin": lambda: ask(origin=None), "another site's Origin": lambda: ask(origin="https://other.example"),
        "another Host": lambda: ask(more={"Host": "rebound.example"}),
        "no key": lambda: ask(key=None), "a made-up key": lambda: ask(key="x" * 43), "a key its person ended": lambda: ask(key=over),
        "no version header": lambda: ask(more={"MCP_Protocol_Version": None}),
        "a version header that is not the message's": lambda: ask(more={"MCP_Protocol_Version": G95.LEGACY}),
        "a version not served": lambda: ask(version="2099-01-01", more={"MCP_Protocol_Version": "2099-01-01"}),
        "no method header": lambda: ask(more={"Mcp_Method": None}),
        "a version header sent twice": twice,
        "a path with a slash too many": lambda: f.http.post("/mcp/", content=b"{}", headers=session),
        "another method in the header": lambda: ask(more={"Mcp_Method": "tools/call"}),
        "a read with no name header": lambda: ask("resources/read", uri=own, more={"Mcp_Name": None}),
        "a read with another name in the header": lambda: ask("resources/read", uri=own, more={"Mcp_Name": "other"}),
        "a name header that does not decode": lambda: ask("resources/read", uri=own, more={"Mcp_Name": "=?base64?%%?="}),
        "no client capabilities": lambda: ask(message=nocap),
        "a method not served": lambda: ask("prompts/list"),
        "a 2025-11-25 list with no session": lambda: f.post(b, listed),
        "a session ended and used again": lambda: f.listed(a, ended),
        "another person's session": lambda: f.listed(a, theirs),
        "a body over the limit": lambda: f.post(b, b" " * (R.BODY_CAP + 1)),
        "a body that is not JSON": lambda: f.post(b, b"{"), "a batch": lambda: f.post(b, b"[]"),
        "a body not said to be JSON": lambda: f.post(b, b"{}", Content_Type="text/plain"),
        "GET": lambda: f.http.get("/mcp", headers=session),
    }
    got, answers = {}, {}
    for what, act in sent.items():
        r = answers[what] = act()
        code = None
        if r.headers.get("content-type", "").startswith("application/json"):
            err = r.json().get("error")
            code = err.get("code") if isinstance(err, dict) else None
        got[what] = (r.status_code, code)
    return got, answers


def test_g166_fu3051_remote_access_answers_each_request_as_the_published_transport_page_says(tmp_path, monkeypatch):
    """T1 every row of the record's table, sent to serve() on a real loopback socket by a real client, gets the status and
    code the record says; T2 what the answers carry beside them (a person's records are marked private to one sign-in and
    never cached, no session is minted for the stateless revision, an accepted notification has no body, a refused key is
    told where to sign in and an error never repeats what was sent); T3 the record is rendered from that table and names
    the pages it was read against, each by commit, digest and date; T4 the listener ends and nothing stays on."""
    from agentic_core.mcp import remote as R
    from scripts import mcp_conformance as MC
    with _listening(tmp_path, monkeypatch) as (f, G95):
        got, said = _driven(f, G95)
        key = f.token("a")
        official = _official(f, key, G95.ORIGIN)
    assert got == {a: (c, d) for a, _b, c, d in MC.HTTP_DRIVEN}                                                    # T1
    read = said["resources/read of the person's own entities"]                                                    # T2
    assert read.json()["result"]["cacheScope"] == "private" == said["tools/list"].json()["result"]["cacheScope"]
    assert read.headers["cache-control"] == "no-store" and not any("mcp-session-id" in said[k].headers for k in (
        "server/discover", "tools/list", "the same read, an ended session's id beside it"))
    assert said["the same read, its name header in the Base64 form"].json() == read.json()
    assert all(r.headers.get("cache-control") == "no-store" for r in said.values()), "an answer a cache may keep"
    assert said["a notification"].content == b"" and "resource_metadata=" in said["no key"].headers["www-authenticate"]
    assert said["GET"].headers["allow"] and "other" not in said["a read with another name in the header"].text
    rec = json.loads((ROOT / "docs/MCP_CONFORMANCE.json").read_text(encoding="utf-8"))["http"]                    # T3
    assert rec == json.loads(json.dumps(MC.http_section())) and rec["not_read"] == []
    pages = {p["id"] for p in rec["pages"]["pages"]}
    assert re.fullmatch(r"[0-9a-f]{40}", rec["pages"]["commit"]) and rec["pages"]["read_on"] == "2026-12-26"
    assert all(re.fullmatch(r"[0-9a-f]{64}", p["sha256"]) for p in rec["pages"]["pages"])
    assert {r["page"] for r in rec["transport"]} == pages
    assert all(r.get("why") for r in rec["transport"] if r["state"].startswith("deviates")), "a deviation with no reason"
    if official is not None:
        assert official == rec["official_client"]["got"]
    assert rec["official_client"]["got"]["auto"]["read"] is True
    assert R.LIVE == [] and not (ROOT / "poetry.lock").read_text(encoding="utf-8").count('name = "mcp"\n')          # T4


def _official(f, key, origin):
    """The official client driven, where MCP_SDK_PYTHON names a throwaway environment's python that has it; else None (the
    product's environments never hold it: test_w2901_)."""
    py = os.environ.get("MCP_SDK_PYTHON")
    if not py:
        return None
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "SYSTEMROOT", "HOME")}
    out = subprocess.run([py, "-I", "-c", OFFICIAL, f.resource, key, origin], capture_output=True, text=True, env=env,
                         timeout=180)
    line = [x for x in out.stdout.splitlines() if x.startswith("G166")]
    assert line, out.stderr[-2000:]
    return json.loads(line[0][4:])


# ══ FU-3421 - the choose rule reads what a row waits on ═══════════════════════════════════════════════════════════════
def test_g166_fu3421_the_choose_rule_passes_over_a_row_that_waits_and_says_which_and_why(monkeypatch, capsys, tmp_path):
    """C1 over a made-up register, the row found first waits on a page no one has built, so the ordinary one is chosen and
    the waiting one is named with its own words; C2 a row that builds the page itself waits on nothing, whatever its
    reason says; C3 a condition that names a row is met once that row is done; C4 an exercise is never started on a row
    that waits, and the command prints what was passed over; C5 the words the rule was written for (the row of
    2026-12-21, still in the register) are read as waiting."""
    import organism_exercise as OX
    monkeypatch.setattr(OX, "replay_on_record", lambda: "rp-made-up")
    base = {"status": "open", "tier": 3, "owner_gated": False, "files": ["pkg/calc.py"], "title": "a made-up row"}

    def row(fid, found, accept, why="A made-up reason."):
        return dict(base, id=fid, found=found, why=f"{why} ACCEPT: {accept}")
    page = row("FU-9001", "2026-12-01", "the round that first shows the made-up list keeps it in its own block, with a "
               "guard.", "No page shows it yet.")
    plain = row("FU-9002", "2026-12-05", "the sum is right, and a guard drives it.")
    got = OX.choose({"items": [page, plain]})
    assert got["row"]["id"] == "FU-9002" and got["eligible"] == 1                                                  # C1
    assert got["skipped"] == [{"row": "FU-9001", "why": OX.WAITS_SAID + "the round that first shows the made-up list keeps "
                               "it in its own block"}]
    none = OX.choose({"items": [page]})
    assert none["row"] is None and [s["row"] for s in none["skipped"]] == ["FU-9001"]
    builds = row("FU-9003", "2026-12-02", "the page shows the made-up list.", "No page shows it yet.")             # C2
    assert OX.waits_on(builds) is None and OX.choose({"items": [page, builds]})["row"]["id"] == "FU-9003"
    for words in ("once the made-up page is built, it is read there.", "when a screen shows it, it is marked.",
                  "after the made-up reader lands, its answers are kept.", "the Owner names the made-up source."):
        assert OX.eligible(row("FU-9004", "2026-12-01", words)).startswith(OX.WAITS_SAID), words
    after = row("FU-9005", "2026-12-01", "once FU-9006 is built, its page carries the words.")                     # C3
    other = dict(base, id="FU-9006", found="2026-12-09", why="ACCEPT: a page.", status="open", tier=2)
    assert OX.choose({"items": [after, other]})["row"] is None
    assert OX.choose({"items": [after, dict(other, status="done")]})["row"]["id"] == "FU-9005"
    with pytest.raises(OX.Refused, match="waits on"):                                                              # C4
        OX.start(page, files=["pkg/calc.py"], guard={}, blinds_text="", submit_change=None)
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/FOLLOWUPS.json").write_text(json.dumps({"items": [page, plain]}), encoding="utf-8")
    monkeypatch.setattr(OX, "ROOT", tmp_path)
    assert OX.main(["choose"]) == 0
    said = json.loads(capsys.readouterr().out)
    assert said["row"] == "FU-9002" and said["skipped"][0]["row"] == "FU-9001"
    assert OX.waits_on(_row("FU-2961")).startswith("the round that first shows Wikipedia text")                    # C5


# ══ FU-3062 - the protocol lab: a release file by file, and the listener timed ════════════════════════════════════════
posix_only = pytest.mark.skipif(os.name == "nt", reason="the lab's child runs on POSIX only (it says so: NotRun)")


def test_g166_fu3062_a_release_of_several_files_is_read_file_by_file_and_adopts_nothing(tmp_path, capsys, monkeypatch):
    """R1 the Owner's command given a folder reads each of a release's files against the vendored one of that name, names a
    file gone, a file new and each difference inside a file by the file it is in, and answers the version from the
    register; R2 a .proto is read through the pinned generator, and a file generated from it is not read twice; R3 a file
    the release declares and nobody has vendored is named as not compared, with why (the form the register's next release
    uses: schema_release.declared), never passed over; R4 a folder with a link in it, a torn file or nothing is refused, and
    so is a namespace that has no file here; R5 nothing is written; R6 the lab's own experiment plants a release for every
    namespace of several files, and its verifier holds the reading to what was planted."""
    import copy
    from agentic_core.interop import protocol_lab as L, versions as V
    from agentic_core.lab import __main__ as cli, verifiers
    folder = ROOT / "agentic_core/interop/schemas/a2ui/1.0"
    before = {p.name: p.read_bytes() for p in folder.iterdir()}, (ROOT / V.REGISTER_REL).read_bytes()

    def laid(name, files):
        d = tmp_path / name
        d.mkdir()
        for n, raw in files.items():
            (d / n).write_bytes(raw)
        return d

    def ask(ns, d, version="9.0"):
        code = cli.main(["revision", ns, str(d), "--version", version])
        return code, json.loads(capsys.readouterr().out)
    code, same = ask("A2UI", laid("same", before[0]), "1.0")                                                      # R1
    assert code == 0 and same["differences"] == [] and len(same["files_compared"]) == 11 and same["accepted_now"] is True
    files = dict(before[0])
    del files["renderer_data_model.json"]
    files["new_kind.json"] = b'{"type": "object"}'
    changed = json.loads(files["agent_capabilities.json"])
    gone = sorted(changed["properties"])[0]
    del changed["properties"][gone]
    changed["description"] = "other words"
    files["agent_capabilities.json"] = json.dumps(changed).encode()
    code, said = ask("A2UI", laid("next", files))
    assert code == 0 and said["accepted_now"] is False and said["files_not_compared"] == []
    assert said["differences"] == [
        {"kind": "file_added", "where": "", "what": "new_kind.json"},
        {"kind": "file_removed", "where": "", "what": "renderer_data_model.json"},
        {"kind": "property_removed", "where": "agent_capabilities.json#", "what": gone}]
    assert (said["breaking"], said["additive"]) == (2, 1)
    a2a = ROOT / "agentic_core/interop/schemas/a2a/1.0.1"                                                        # R2
    proto = (a2a / "a2a.proto").read_bytes()
    assert proto.count(b"\nmessage Message {") == 1
    code, said = ask("A2A", laid("a2a", {"a2a.json": (a2a / "a2a.json").read_bytes(), "a2a.proto": proto.replace(
        b"\nmessage Message {", b"\nmessage MadeUpAddition {\n  string made_up = 1;\n}\n\nmessage Message {")}))
    assert code == 0 and said["files_compared"] == ["a2a.json", "a2a.proto"]
    assert said["differences"] == [{"kind": "definition_added", "where": "a2a.proto#", "what": "MadeUpAddition"}]
    row = copy.deepcopy(V.rows()["A2UI"])                                                                        # R3
    last = row["schema_files"].pop()
    row["schema_release"]["declared"] = {"files": [
        {"name": f["path"].rsplit("/", 1)[1], "source_path": f.get("source_path"), "sha256": f["sha256"], "rule": None,
         "stands_alone": False} for f in [*row["schema_files"], last]]}             # G160's form of a declared file
    with monkeypatch.context() as m:
        real, whole = V.rows, V.schema
        m.setattr(V, "rows", lambda root=None: {**real(root), "A2UI": row})
        #  a release's one file that stands alone is handed out while the rest wait, as the register's next form does
        m.setattr(V, "schema", lambda ns, root=None, index=0: V._checked(ROOT, row["schema_files"][index])
                  if ns == "A2UI" else whole(ns, root, index))
        code, said = ask("A2UI", tmp_path / "same")
        name = last["path"].rsplit("/", 1)[1]
        assert code == 0 and said["files_not_compared"] == [{"file": name, "why": V.SCHEMA_PENDING}]
        assert said["differences"] == [] and name not in said["files_compared"]
        m.setattr(V, "schema", whole)
        assert ask("A2UI", tmp_path / "same") == (2, {"refused": V.SCHEMA_RELEASE_PENDING})
    linked = laid("linked", {"common_types.json": before[0]["common_types.json"]})                               # R4
    if os.name != "nt":
        (linked / "agent_to_renderer.json").symlink_to(tmp_path / "same" / "agent_to_renderer.json")
        assert "plain file" in ask("A2UI", linked)[1]["refused"]
    for ns, d in (("A2UI", laid("torn", {"common_types.json": b"not json"})), ("A2UI", laid("empty", {})),
                  ("AP2", tmp_path / "same"), ("NOT_ONE", tmp_path / "same")):
        assert ask(ns, d)[0] == 2, (ns, d.name)
    assert before == ({p.name: p.read_bytes() for p in folder.iterdir()}, (ROOT / V.REGISTER_REL).read_bytes())    # R5
    several = {ns for ns, r in V.rows().items() if r["status"] in V.SPOKEN and len(r["schema_files"]) > 1
               and V.release_state(ns)["state"] == "whole"}
    for kind in L.REVISIONS:                                                                                     # R6
        got = L.every_revision(kind)
        rows = {r["namespace"]: r for r in got["rows"]}
        assert several and several <= set(rows) and not {n["namespace"] for n in got["not_run"]} & set(rows)
        assert verifiers.e5_revision_read({"observed": {"rows": got["rows"]}})["verdict"] == verifiers.PASS, kind
        for ns in several if kind != "same" else ():
            assert {d["kind"] for d in rows[ns]["planted"]} & {"file_removed", "file_added"} and len(rows[ns]["planted"]) > 1
            short = dict(rows[ns], differences=rows[ns]["differences"][1:])
            assert verifiers.e5_revision_read({"observed": {"rows": [short]}})["verdict"] == verifiers.FAIL


@posix_only
def test_g166_fu3062_the_listener_is_timed_with_sign_in_on_from_its_own_readings(tmp_path, monkeypatch):
    """E6 gains one path through a listener: K1 one trial of it runs in the arm's own root, over the loopback, with sign-in
    on in that child alone (an unsigned call and a made-up token are refused there, and this process's sign-in is as it
    was); K2 its figure is computed from its own readings, and the verifier refuses one that is not; K3 it says what it covers and what
    it does not, and it stands in the command's rows beside native; K4 nothing measures it without a listener, and no
    other path is handed one; K5 its child's code is the arm's and what it wrote is there, no password among it."""
    from agentic_core.interop import protocol_lab as L
    from agentic_core.lab import drives, record, verifiers
    monkeypatch.setattr(L, "CALLS", 500)
    box = tmp_path / "arm"
    (box / "data").mkdir(parents=True)
    signed = os.environ.get("AUTH_ENABLED")
    got = drives.protocol_lab({"root": box, "code": ROOT, "data": box / "data", "setting": "path=mcp_listener"}, "e6" * 16, 0)
    assert got["observed"], got["child"]                                                                          # K1
    data = got["data"]
    assert data["sign_in"] == {"on": True, "unsigned": 401, "made_up_token": 401} and data["answers_right"] is True
    assert os.environ.get("AUTH_ENABLED") == signed
    assert len(data["batches_ns"]) == L.BATCHES and data["measures"] == L.microseconds(                           # K2
        data["batches_ns"], data["calls_in_a_batch"]) == got["measures"]
    assert verifiers.e6_figure_is_measured(got)["verdict"] == verifiers.PASS
    typed = {**got, "measures": {**got["measures"], "microseconds_per_call": 1.0}}
    assert verifiers.e6_figure_is_measured(typed)["verdict"] == verifiers.FAIL
    assert data["covers"] == L.LISTENED["mcp_listener"] and "sign-in on" in data["covers"] and " no remote-access gate" \
        in data["covers"]                                                                                         # K3
    native = {"setting": "path=native", "measures": {"microseconds_per_call": 1.0}}
    said = L.overhead({"experiment": "E6", "arms": {"baseline": native, "candidate_1": {
        "setting": "path=mcp_listener", "measures": got["measures"]}}, "trials": []})
    assert [r["path"] for r in said["rows"]] == ["native", "mcp_listener"]
    assert said["rows"][1]["microseconds_per_call"] == got["measures"]["microseconds_per_call"] > 1.0
    assert "path=mcp_listener" in {c["setting"] for c in record.experiment("E6")["candidates"]}
    record.check_functions(record.experiment("E6"))
    with pytest.raises(L.Refused):                                                                               # K4
        L.measure("mcp_listener", "x")
    with pytest.raises(L.Refused):
        L.measure("native", "x", listened=lambda a, b: "0")
    with pytest.raises(L.Refused):
        L.observe("path=mcp_listener", "x")
    users = json.loads((box / "data/users.json").read_text(encoding="utf-8"))                                    # K5
    [(name, u)] = users.items()
    assert u["synthetic"] is True and u["hashed_password"].startswith("$") and not list(box.glob("lab-child-*"))


# ══ FU-3059 - the processor sandbox held to a processor's own published samples ═══════════════════════════════════════
def test_g166_fu3059_the_stand_ins_carry_only_what_a_processors_published_samples_have(monkeypatch):
    """S1 the published samples are kept with their source, commit, date and licence, the licence's own words with them,
    and hold no person, key or secret; S2 each stand-in answer has only members its published object has, each of the kind
    it has there (or empty there); S3 the adapter answers them, and refuses an answer whose amount under the object's own name is
    another; S4 neither file claims to be a recording, and the row stays open for the Owner's choice."""
    from agentic_core.adapters import processor_sandbox as PS, recorded
    from agentic_core.interop.commerce import types
    kept = json.loads((PS.RECORDING.parent / "processor_samples.json").read_text(encoding="utf-8"))               # S1
    assert kept["licence"] == "MIT" and "Permission is hereby granted, free of charge" in kept["licence_text"]
    assert "Copyright (c)" in kept["licence_text"] and re.fullmatch(r"[0-9a-f]{40}", kept["source"]["commit"])
    assert re.fullmatch(r"[0-9a-f]{64}", kept["source"]["sha256"]) and recorded.basis_refusal(kept["basis"]) is None
    assert kept["source"]["read_on"] in kept["basis"] and recorded.synthetic_refusal(kept["objects"]) is None
    text = json.dumps(kept["objects"])
    assert "client_secret" not in text and not re.search(r"_secret_|sk_(test|live)_|rk_(test|live)_|whsec_", text)
    doc = json.loads(PS.RECORDING.read_text(encoding="utf-8"))
    assert {e["response"]["object"] for e in doc["exchanges"]} == set(kept["objects"])
    for e in doc["exchanges"]:                                                                                    # S2
        sample = kept["objects"][e["response"]["object"]]
        for name, value in e["response"].items():
            assert name in sample, (e["operation"], name)
            assert sample[name] is None or type(value) is type(sample[name]), (e["operation"], name)
    monkeypatch.setenv(PS.SWITCH, "true")                                                                         # S3
    key = "sk_" + "test_" + "x1"
    for e in doc["exchanges"]:
        assert PS.call(e["operation"], e["request"], key=key)["object"] == e["response"]
    row = next(e for e in doc["exchanges"] if e["operation"] == "checkout_session.create")
    monkeypatch.setattr(PS, "_exchanges", lambda: [{**row, "response": {**row["response"], "amount_total": 9}}])
    with pytest.raises(PS.Refused, match="another amount"):
        PS.call(row["operation"], row["request"], key=key)
    assert types.parse_json(PS.RECORDING.read_bytes())["about"].startswith("HAND-WRITTEN STAND-INS")               # S4
    assert "not recordings of an exchange" in kept["about"] and "no processor is chosen" in kept["about"]
    [fu] = [r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]
            if r["id"] == "FU-3059"]
    assert fu["status"] == "open" or "the Owner" in str(fu.get("close_note"))
