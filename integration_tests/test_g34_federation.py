"""G34 (merged round): MCP-B04 (W2917; P14.16, P14.10's person scope), MCP-C01 (W2912; P14.11) and AP-24 (W3323;
P17.23). Person scope and per-owner grants, and agreements between entities, as kinds of the ONE grant ledger (I6);
the governance panel's read, held for the review accounts; the ACP agent, a thin face over MCP-A03 over stdio, off,
through the one admission order (@admitted).

One guard per absorbed brief (test_w2917_, test_w2912_, test_w3323_), each driving its ACCEPT clauses, and a guard of
the landing (test_g34_). Nothing here connects outward, binds a socket, issues a token or reaches a model: a socket
spy fails any connection. Every account and entity is made up; sign-in, ACP_AGENT and the terminal check are set by
monkeypatch only, in this process. No agreement is made in the tracked tree: each lives in a tmp ledger."""
from __future__ import annotations

import ast
import asyncio
import datetime
import io
import json
import pathlib
import socket
import sys
import threading
import time
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
EXTERNAL = "AI_ALLOW_" + "EXTERNAL"
TTY = {"env": {}, "isatty": lambda fd: True, "ttyname": lambda fd: "/dev/pts/g34"}
OWNER = {"decided_by_kind": "person", "decided_by": "the Owner at the terminal"}
EA, EB, EC, EZ = "vsb-a0a0a0a0a0", "vsb-b0b0b0b0b0", "vsb-c0c0c0c0c0", "vsb-d0d0d0d0d0"
WORDS = "g34 made-up founder's words about a bakery"
OK = lambda: None                                                              # noqa: E731 - the faked terminal


def _past(hours: float = 1.0) -> str:
    return datetime.datetime.fromtimestamp(time.time() - hours * 3600, datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ")


@pytest.fixture
def g34(monkeypatch, tmp_path):
    """Every store under tmp; sign-in off; ACP_AGENT and every protocol switch off; no real connection possible (a
    socket spy that lets socket.socketpair build its own pair: Windows asyncio needs it); a made-up users store with
    the people a, b, c and the administrator adm (each with their own password); four entities: A (a's), B (b's),
    C (c's) and Z (b's)."""
    from agentic_core import config
    from agentic_core.auth import core
    from agentic_core.interop import admit as AD, peers as PE
    from agentic_core.mcp import federation as F, grants as G
    from agentic_core.ops import approvals as A
    from agentic_core.organism import jobs as J
    #  taken from the worker's own root before the root moves: it keeps `_HISTORY = data_path(...)` from its first import
    #  (PR 486's CI: first imported by test_w2917_, it kept this test's tmp and w421 and w663 read the wrong history)
    from agentic_core.economy import living_vsbs  # noqa: F401
    if not core._AUTH_DEPS_OK:
        pytest.skip("auth crypto deps not installed")
    (tmp_path / "data").mkdir(exist_ok=True)
    #  the data root moved in place (undone with the test), never config.data_path replaced: a module first
    #  imported under a replaced data_path keeps it (PR 486's CI: ops.mode kept G34's, w2015 read it)
    monkeypatch.setitem(config.settings.__dict__, "data_dir", str((tmp_path / "data")))
    monkeypatch.setattr(A, "store_path", lambda: tmp_path / "g34_approvals.json")
    monkeypatch.setattr(J, "jobs_dir", lambda: tmp_path / "g34_jobs")
    (tmp_path / "g34_jobs").mkdir()
    monkeypatch.setenv("AUTH_ENABLED", "false")
    for s in ("A2A_LISTEN", "AGUI_LISTEN", "PEER_OUTBOUND", "ACP_AGENT", EXTERNAL):
        monkeypatch.delenv(s, raising=False)
    monkeypatch.setattr(G, "terminal_refusal", lambda *a, **k: None)
    spy = []
    _real_connect, _real_connect_ex, _real_pair = socket.socket.connect, socket.socket.connect_ex, socket.socketpair
    _in_pair = threading.local()

    def _pair(*a, **k):
        _in_pair.on = True
        try:
            return _real_pair(*a, **k)
        finally:
            _in_pair.on = False

    def no_connect(self, *a, **k):
        if getattr(_in_pair, "on", False):
            return (_real_connect_ex if k.pop("_ex", False) else _real_connect)(self, *a, **k)
        spy.append(a)
        raise AssertionError("a real connection was attempted")
    monkeypatch.setattr(socket.socket, "connect", no_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", lambda self, *a, **k: no_connect(self, *a, _ex=True, **k))
    monkeypatch.setattr(socket, "socketpair", _pair)
    run = uuid.uuid4().hex[:6]
    names = {k: f"g34-{k}-{run}" for k in ("a", "b", "c", "adm")}
    pw = {k: f"g34 {k}'s own made-up password {run}" for k in names}
    store = tmp_path / "g34_users.json"
    monkeypatch.setattr(core, "_USER_STORE", store)
    store.write_text(json.dumps({
        "admin": {"user_id": f"g34-admin-{run}", "username": "admin", "role": "admin", "password_source": "owner-set",
                  "hashed_password": core._pwd_ctx.hash(f"g34 the admin's made-up password {run}"),
                  "created_at": "2026-12-01T00:00:00Z", "api_keys": []},
        **{n: {"user_id": f"{n}-id", "username": n, "role": "admin" if k == "adm" else "user",
               "hashed_password": core._pwd_ctx.hash(pw[k]), "created_at": "2026-12-01T00:00:00Z", "api_keys": []}
           for k, n in names.items()}}), encoding="utf-8")
    vdir = tmp_path / "data" / "vsb_entities"
    vdir.mkdir(parents=True)
    for v, who in ((EA, "a"), (EB, "b"), (EC, "c"), (EZ, "b")):
        (vdir / f"{v}.json").write_text(json.dumps({"vsb_id": v, "name": f"G34 {v[-4:]}", "stage": "launch",
                                                    "status": "operating", "created_at": "2026-12-01T00:00:00Z",
                                                    "owner_id": names[who], "owner_account_id": f"{names[who]}-id"}),
                                        encoding="utf-8")
    (tmp_path / "data" / "org_cascade_runs.json").write_text(json.dumps([
        {"run_id": "run-g34a", "business_plan_scope": EA, "mission": WORDS, "governance": "approved",
         "fabric_requisitions": [{"resource": "bdp", "outcome": "served"}], "created_at": "2026-12-01T00:00:00Z"}]),
        encoding="utf-8")
    acct = {k: G.account_named(n) for k, n in names.items()}
    return {"A": A, "AD": AD, "PE": PE, "F": F, "G": G, "J": J, "core": core, "names": names, "pw": pw,
            "acct": acct, "spy": spy, "tmp": tmp_path, "mp": monkeypatch}


def _by(M, k):
    """A person's decision as the terminal records it (sign-in on: the account's id)."""
    return {"decided_by_kind": "person", "decided_by": "an entity's owner at the terminal",
            "account_id": f"{M['names'][k]}-id"}


def _frames(surface, frames):
    from agentic_core.mcp import dispatch, wire
    out = io.BytesIO()
    s = dispatch.session(io.BytesIO(b""), wire.FrameWriter(out), surface)
    for f in frames:
        s.step(json.dumps(f).encode("utf-8"))
        assert s.wait_idle(60)
    return out.getvalue().splitlines()


def _read(uri, rid=7):
    return {"jsonrpc": "2.0", "id": rid, "method": "resources/read",
            "params": {"uri": uri, "_meta": {"io.modelcontextprotocol/protocolVersion": "2026-07-28",
                                              "io.modelcontextprotocol/clientCapabilities": {}}}}


UNKNOWN = {"jsonrpc": "2.0", "id": 7, "error": {"code": -32602, "message": "Unknown resource"}}


def _text(line):
    return json.loads(json.loads(line)["result"]["contents"][0]["text"])


def _in_force(M, provider, consumer, tools=("entity.overview", "entity.cascades"), p_by=None, c_by=None):
    F = M["F"]
    rec = F.propose(provider, consumer, list(tools), 5, side="provider", by=p_by or OWNER, terminal_check=OK)
    return F.decide(rec["id"], "consumer", by=c_by or OWNER, terminal_check=OK)


# ═══ W2917 (MCP-B04): person scope and per-owner grants (P14.10 clause 6) ════════════════════════════════════════

def test_w2917_a_person_scope_is_made_only_by_that_persons_own_proof_never_an_administrators(g34):
    """P14.10 ACCEPT (6) "an administrator cannot grant another person's scope", and the person scope's shape:
    L1 "person" is a scope; "person:<anyone>" is not (a person scope names no other person); with sign-in off there is
       no person scope (it is a signed-in account's own records);
    L2 sign-in on: no proof, the administrator's own proof (for another's account), another person's proof, a wrong
       password, an unknown name and a spent proof are each refused; only the person's own proof makes it, and the
       record names that person's account;
    L3 the terminal command asks the person's own password and refuses a wrong one."""
    M = g34
    G, mp = M["G"], M["mp"]
    from agentic_core.mcp import __main__ as CLI
    assert G.parse_scope("person") == ("person", None)
    for s in ("person:someone", "person:b-id", "Person", "person "):
        with pytest.raises(G.Refused):
            G.parse_scope(s)
    with pytest.raises(G.Refused):
        G.make("person", 3, None)                           # sign-in off: no person scope
    mp.setenv("AUTH_ENABLED", "true")
    a, b, adm = M["acct"]["a"], M["acct"]["b"], M["acct"]["adm"]
    with pytest.raises(G.Refused):
        G.make("person", 3, b)                              # no proof
    adm_proof = G.prove_person(M["names"]["adm"], M["pw"]["adm"])
    with pytest.raises(G.Refused):
        G.make("person", 3, b, proof=adm_proof)             # ACCEPT 6: an administrator's own proof, b's scope
    a_proof = G.prove_person(M["names"]["a"], M["pw"]["a"])
    with pytest.raises(G.Refused):
        G.make("person", 3, b, proof=a_proof)               # another person's proof
    for name, pw in ((M["names"]["b"], M["pw"]["a"]), ("g34-nobody", M["pw"]["b"]), (M["names"]["b"], ""),
                     (M["names"]["b"], None)):
        with pytest.raises(G.Refused):
            G.prove_person(name, pw)
    b_proof = G.prove_person(M["names"]["b"], M["pw"]["b"])
    g = G.make("person", 3, b, proof=b_proof)
    assert g["scope"] == "person" and g["account_id"] == f"{M['names']['b']}-id" and g["kind"] == "mcp_grant", g
    assert set(g["projections"]) == set(G.PERSON_PROJECTIONS) and "compositions.propose" not in g["projections"]
    with pytest.raises(G.Refused):
        G.make("person", 3, b, proof=b_proof)               # spent
    assert G.call_allowed(g)
    #  the terminal: the person's own password, asked unshown; a wrong one refuses
    asked = []
    assert CLI._grant(["--scope", "person", "--days", "2", "--account", M["names"]["b"]], ask=lambda q: "person",
                      secret=lambda q: asked.append(q) or M["pw"]["adm"]) == 2
    n = len(G.read())
    assert CLI._grant(["--scope", "person", "--days", "2", "--account", M["names"]["b"]], ask=lambda q: "person",
                      secret=lambda q: M["pw"]["b"]) == 0 and len(G.read()) == n + 1
    assert asked and "password" in asked[0]
    #  a person scope is never a child's, nor an account no longer there
    users = json.loads(M["core"]._USER_STORE.read_text(encoding="utf-8"))
    users[M["names"]["c"]]["role"] = "child"
    users[M["names"]["c"]]["account_kind"] = "child"
    M["core"]._USER_STORE.write_text(json.dumps(users), encoding="utf-8")
    from agentic_core.auth import core
    if core.is_child_account(G.account_named(M["names"]["c"])):
        with pytest.raises(G.Refused):
            G.prove_person(M["names"]["c"], M["pw"]["c"])


def test_w2917_a_person_scope_reads_only_that_persons_own_records_and_revocation_is_at_once(g34):
    """A person's scope never crosses to another owner's data, and per-owner grants:
    L1 b's person grant reads b's own entities (B and Z) and their cascades, its person/entities lists exactly those,
       and every other entity (A, a random id, a traversal) answers the one unknown answer, byte for byte;
    L2 the entity leaves b (its owner becomes a): the very next read is unknown (is_owner at every call);
    L3 person/grants lists b's own grants only; of_owner(a) holds nothing of b's; a revokes nothing of b's
       (revoke_own), b revokes its own and the next read is unknown at once; the record is kept;
    L4 no person's words reach an answer (the mission text), and no store is opened before the ids are checked."""
    M = g34
    G, mp = M["G"], M["mp"]
    from agentic_core.mcp import server
    mp.setenv("AUTH_ENABLED", "true")
    b = M["acct"]["b"]
    gb = G.make("person", 5, b, proof=G.prove_person(M["names"]["b"], M["pw"]["b"]))
    ga = G.make(f"entity:{EA}", 5, M["acct"]["a"])
    sb = server.PlatformSurface(gb)
    own = _frames(sb, [_read(f"workstation://entity/{EB}/overview"), _read("workstation://person/entities"),
                       _read("workstation://person/grants"), _read(f"workstation://entity/{EZ}/cascades")])
    assert all(b'"result"' in x for x in own), own
    assert _text(own[0])["vsb_id"] == EB
    assert sorted(e["vsb_id"] for e in _text(own[1])["entities"]) == sorted([EB, EZ])
    assert [x["id"] for x in _text(own[2])["grants"]] == [gb["id"]], "L3: another owner's grant listed"
    others = _frames(sb, [_read(u) for u in (f"workstation://entity/{EA}/overview", f"workstation://entity/{EA}/cascades",
                                              f"workstation://entity/vsb-{uuid.uuid4().hex[:10]}/overview",
                                              f"workstation://entity/../{EB}/overview",
                                              f"workstation://agreed/{EA}/overview", "workstation://platform/plan/status",
                                              f"workstation://entity/{EC}/overview")])
    assert len(set(others)) == 1 and json.loads(others[0]) == UNKNOWN, others
    assert WORDS not in b"".join(own + others).decode()
    #  L2 - ownership read at every call
    p = M["tmp"] / "data" / "vsb_entities" / f"{EZ}.json"
    rec = json.loads(p.read_text(encoding="utf-8"))
    rec["owner_account_id"] = f"{M['names']['a']}-id"
    p.write_text(json.dumps(rec), encoding="utf-8")
    assert json.loads(_frames(sb, [_read(f"workstation://entity/{EZ}/overview")])[0]) == UNKNOWN
    assert [e["vsb_id"] for e in _text(_frames(sb, [_read("workstation://person/entities")])[0])["entities"]] == [EB]
    #  L3 - per-owner grants
    assert [x["id"] for x in G.of_owner(M["acct"]["a"])["grants"]] == [ga["id"]]
    assert not G.revoke_own(gb["id"], M["acct"]["a"]) and not G.revoke_own(gb["id"], M["acct"]["adm"])
    assert G.call_allowed(gb)
    assert G.revoke_own(gb["id"], b)
    assert json.loads(_frames(sb, [_read(f"workstation://entity/{EB}/overview")])[0]) == UNKNOWN, "not at once"
    assert sb.resources() == [] and any(r["id"] == gb["id"] and r["revoked_at"] for r in G.read())
    #  the account itself re-read at every call: a suspended person's scope answers nothing, an erased one ends
    gb2 = G.make("person", 5, b, proof=G.prove_person(M["names"]["b"], M["pw"]["b"]))
    assert G.call_allowed(gb2)
    users = json.loads(M["core"]._USER_STORE.read_text(encoding="utf-8"))
    users[M["names"]["b"]]["suspended"] = True
    M["core"]._USER_STORE.write_text(json.dumps(users), encoding="utf-8")
    sb2 = server.PlatformSurface(gb2)
    assert not G.call_allowed(gb2) and json.loads(_frames(sb2, [_read(f"workstation://entity/{EB}/overview")])[0]) \
        == UNKNOWN, "a suspended person's scope still read"
    users[M["names"]["b"]]["suspended"] = False
    M["core"]._USER_STORE.write_text(json.dumps(users), encoding="utf-8")
    assert G.call_allowed(gb2) and G.erase_person(f"{M['names']['b']}-id") >= 1 and not G.call_allowed(gb2)


def test_w2917_the_governance_panel_shows_ids_counts_and_words_only_held_for_the_review_accounts(g34):
    """P14.16 ACCEPT (1)-(3): the panel's read (projections.governance_panel, rendered by the one Centre page, G41):
    L1 it asks its hold (H56) for the viewer, and a viewer it does not open for is
       given the held sentence and nothing else (a signed-in person who is no review account);
    L2 opened: the rows, grants and agreements are ids, scopes, dates, counts and state words only: no result's text
       (the cascade's mission, an entity's overview), no percentage and no single score anywhere in it."""
    M = g34
    G = M["G"]
    from agentic_core import holds
    from agentic_core.mcp import projections as P
    asked = []
    real_is_open = holds.is_open
    M["mp"].setattr(holds, "is_open", lambda h, u: asked.append((h, u)) or False)
    assert P.governance_panel({"username": "x"}) == {"held": True, "said": P.PANEL_HELD} and asked[0][0] == "H56"
    hr = json.loads((ROOT / "docs/HOLDS_REGISTER.json").read_text(encoding="utf-8"))
    row = [r for r in hr["holds"] if r["id"] == P.PANEL_HOLD]
    assert len(row) == 1 and row[0]["built"] is True and row[0]["released_on"] is None
    assert row[0]["opens_for_review_accounts"] is True and row[0]["site"]["check"] in (
        ROOT / "agentic_core/mcp/projections.py").read_text(encoding="utf-8")
    M["mp"].setattr(holds, "is_open", real_is_open)
    #  a signed-in plain person: the real gate keeps it held
    M["mp"].setenv("AUTH_ENABLED", "true")
    assert P.governance_panel(dict(M["acct"]["a"]))["held"] is True
    M["mp"].setattr(holds, "is_open", lambda h, u: h == "H56")
    M["mp"].setenv("AUTH_ENABLED", "false")
    G.make("platform", 3, None)
    G.make(f"entity:{EA}", 3, None)
    _in_force(M, EA, EB)
    panel = P.governance_panel(None)
    assert panel["held"] is False and len(panel["grants"]) == 2 and len(panel["agreements"]) == 1
    assert panel["counts"] == {"grants": {"current": 2}, "agreements": {"in_force": 1}}
    text = json.dumps(panel)
    assert WORDS not in text and "G34 a0a0" not in text, "L2: a result's text on the panel"
    assert "%" not in text and "score" not in text.lower() and "percent" not in text.lower()
    for g in panel["grants"]:
        assert set(g) == {"id", "scope", "expires_at", "state"}
    for r in panel["rows"]:
        assert set(r) == {"id", "lifecycle", "tools", "admitted"}


# ═══ W2912 (MCP-C01): agreements between entities (P14.11) ═══════════════════════════════════════════════════════

def test_w2912_an_agreement_stands_only_on_both_owners_own_decisions_never_a_machines(g34):
    """P14.11 ACCEPT (1): an agreement without both owners' decisions is refused.
    L1 sign-in on: a's proposal (A opens to B) is awaiting: B's grant reads nothing of A; an administrator's, a's (not
       B's owner) and c's decisions for B are refused; b's own decision puts it in force and B's grant reads A's
       overview and cascades (named fields: never the mission);
    L2 no machine agrees: a model, a peer, a loop, an MCP client, the biobus and a decision made inside an agent
       session are each refused, and a record planted with one side's decision missing or not a person's is refused
       at the call;
    L3 each side's authority is read at every call: A passing to c ends the agreement at the next call."""
    M = g34
    F, G, mp = M["F"], M["G"], M["mp"]
    from agentic_core.mcp import server
    mp.setenv("AUTH_ENABLED", "true")
    gb = G.make(f"entity:{EB}", 5, M["acct"]["b"])
    sb = server.PlatformSurface(gb)
    with pytest.raises(F.Refused):
        F.propose(EA, EB, ["entity.overview"], 5, side="provider", by=_by(M, "b"), terminal_check=OK)   # not A's
    with pytest.raises(F.Refused):
        F.propose(EA, EB, ["entity.overview"], 5, side="provider", by=_by(M, "adm"), terminal_check=OK)
    rec = F.propose(EA, EB, ["entity.overview", "entity.cascades"], 5, side="provider", by=_by(M, "a"),
                    terminal_check=OK)
    assert F.state_of(rec) == "awaiting" and not F.allows(EB, EA, "entity.overview")
    assert json.loads(_frames(sb, [_read(f"workstation://agreed/{EA}/overview")])[0]) == UNKNOWN, "ACCEPT 1"
    for who in ("adm", "a", "c"):
        with pytest.raises(F.Refused):
            F.decide(rec["id"], "consumer", by=_by(M, who), terminal_check=OK)
    for bad in ({"decided_by_kind": "model", "decided_by": "the model", "account_id": f"{M['names']['b']}-id"},
                {"decided_by_kind": "person", "decided_by": "peer-" + "0" * 32, "account_id": f"{M['names']['b']}-id"},
                {"decided_by_kind": "person", "decided_by": "loop:n04", "account_id": f"{M['names']['b']}-id"},
                {"decided_by_kind": "person", "decided_by": "mcp_client", "account_id": f"{M['names']['b']}-id"},
                {"decided_by_kind": "person", "decided_by": "biobus", "account_id": f"{M['names']['b']}-id"},
                {"decided_by_kind": "ai", "decided_by": "an assistant", "account_id": f"{M['names']['b']}-id"},
                "b", None):
        with pytest.raises(F.Refused):
            F.decide(rec["id"], "consumer", by=bad, terminal_check=OK)
    with pytest.raises(F.Refused):
        F.decide(rec["id"], "consumer", by=_by(M, "b"),
                 terminal_check=lambda: "refused: a grant is never made inside an agent session")
    assert F.state_of(next(r for r in F.rows() if r["id"] == rec["id"])) == "awaiting"
    done = F.decide(rec["id"], "consumer", by=_by(M, "b"), terminal_check=OK)
    assert F.state_of(done) == "in_force" and F.allows(EB, EA, "entity.overview")
    got = _frames(sb, [_read(f"workstation://agreed/{EA}/overview"), _read(f"workstation://agreed/{EA}/cascades")])
    assert _text(got[0])["vsb_id"] == EA and _text(got[1])["cascades"][0]["run_id"] == "run-g34a"
    assert WORDS not in b"".join(got).decode()
    assert any(r["uri"] == f"workstation://agreed/{EA}/overview" for r in sb.resources())
    #  L2 - planted: one side not decided, or not by a person
    led = G.read()
    for k, bad in (("consumer", None), ("consumer", {"decided_by_kind": "model", "account_id": None}),
                   ("provider", {"decided_by_kind": "peer"})):
        planted = [dict(r, decisions={**r["decisions"], k: bad}) if r["id"] == rec["id"] else r for r in led]
        G.ledger_path().write_text(json.dumps(planted), encoding="utf-8")
        assert not F.allows(EB, EA, "entity.overview"), (k, bad)
    G.ledger_path().write_text(json.dumps(led), encoding="utf-8")
    assert F.allows(EB, EA, "entity.overview")
    #  L3 - A passes to c: a's decision no longer has authority on A's side
    p = M["tmp"] / "data" / "vsb_entities" / f"{EA}.json"
    ent = json.loads(p.read_text(encoding="utf-8"))
    p.write_text(json.dumps(dict(ent, owner_account_id=f"{M['names']['c']}-id")), encoding="utf-8")
    assert not F.allows(EB, EA, "entity.overview")
    assert json.loads(_frames(sb, [_read(f"workstation://agreed/{EA}/overview")])[0]) == UNKNOWN
    p.write_text(json.dumps(ent), encoding="utf-8")
    assert F.allows(EB, EA, "entity.overview")


def test_w2912_depth_beyond_one_transitive_use_and_a_cycle_are_each_refused(g34):
    """P14.11 ACCEPT (2):
    L1 depth: an agreement asked for at depth two, or transitive, is refused; one planted at depth two (or
       transitive) is refused at the call;
    L2 transitive use: A opens to B and B opens to C: C's grant reads B, never A (byte-identical to an unknown);
    L3 a cycle: C opening to A (closing A->B->C->A) is refused, as is B opening back to A; a cycle planted in the
       ledger refuses every agreement in it at the next call;
    L4 only S0 reads are opened: any other tool (a platform tool, propose, a write) is refused."""
    M = g34
    F, G = M["F"], M["G"]
    from agentic_core.mcp import server
    for kw in ({"depth": 2}, {"depth": 0}, {"depth": True}, {"transitive": True}, {"transitive": None}):
        with pytest.raises(F.Refused):
            F.propose(EA, EB, ["entity.overview"], 5, side="provider", by=OWNER, terminal_check=OK, **kw)
    for tools in (["compositions.propose"], ["plan.status"], ["entity.overview", "entity.write"], [], "entity.overview"):
        with pytest.raises(F.Refused):
            F.propose(EA, EB, tools, 5, side="provider", by=OWNER, terminal_check=OK)
    ab = _in_force(M, EA, EB)
    bc = _in_force(M, EB, EC)
    gc = G.make(f"entity:{EC}", 5, None)
    sc = server.PlatformSurface(gc)
    out = _frames(sc, [_read(f"workstation://agreed/{EB}/overview"), _read(f"workstation://agreed/{EA}/overview"),
                       _read(f"workstation://agreed/{EZ}/overview")])
    assert _text(out[0])["vsb_id"] == EB, out[0]
    assert out[1] == out[2] and json.loads(out[1]) == UNKNOWN, "ACCEPT 2: transitive use"
    assert not F.allows(EC, EA, "entity.overview")
    #  L3 - cycles
    for p_, c_ in ((EC, EA), (EB, EA)):
        with pytest.raises(F.Refused):
            F.propose(p_, c_, ["entity.overview"], 5, side="provider", by=OWNER, terminal_check=OK)
    led = G.read()
    planted = dict(ab, id="agr-" + "c" * 16, provider=EC, consumer=EA)
    G.ledger_path().write_text(json.dumps(led + [planted]), encoding="utf-8")
    assert not F.allows(EB, EA, "entity.overview") and not F.allows(EC, EB, "entity.overview"), "a planted cycle"
    assert json.loads(_frames(sc, [_read(f"workstation://agreed/{EB}/overview")])[0]) == UNKNOWN
    #  L1 - depth planted
    for change in ({"depth": 2}, {"transitive": True}, {"tools": ["entity.overview", "compositions.propose"]}):
        G.ledger_path().write_text(json.dumps([dict(r, **change) if r["id"] == bc["id"] else r for r in led]),
                                   encoding="utf-8")
        assert not F.allows(EC, EB, "entity.overview"), change
    G.ledger_path().write_text(json.dumps(led), encoding="utf-8")
    assert F.allows(EC, EB, "entity.overview")


def test_w2912_an_expired_or_revoked_agreement_is_refused_at_the_next_call_and_none_is_ever_deleted(g34):
    """P14.11 ACCEPT (3), (4):
    L1 revoked by either side's owner: the very next call is unknown; an administrator, or a third owner, revokes
       nothing; the record is kept, stamped;
    L2 expired (its expiry passed): the next call is unknown;
    L3 an erasure of a side's person ends the agreement, marks the id and removes nothing;
    L4 no path deletes one (the ledger never shrinks; federation has no remover); the round makes none (no agreement in
       a tracked file, the plan's agreements.json not made: the one ledger only), and nothing in the product calls the
       acts but the terminal's commands."""
    M = g34
    F, G, mp = M["F"], M["G"], M["mp"]
    from agentic_core.mcp import server
    mp.setenv("AUTH_ENABLED", "true")
    rec = _in_force(M, EA, EB, p_by=_by(M, "a"), c_by=_by(M, "b"))
    sb = server.PlatformSurface(G.make(f"entity:{EB}", 5, M["acct"]["b"]))
    assert _text(_frames(sb, [_read(f"workstation://agreed/{EA}/overview")])[0])["vsb_id"] == EA
    n = len(G.read())
    for who in ("adm", "c"):
        with pytest.raises(F.Refused):
            F.revoke(rec["id"], by=_by(M, who), terminal_check=OK)
    out = F.revoke(rec["id"], by=_by(M, "b"), terminal_check=OK)
    assert out["revoked_by_side"] == "consumer" and out["revoked_at"]
    assert json.loads(_frames(sb, [_read(f"workstation://agreed/{EA}/overview")])[0]) == UNKNOWN, "ACCEPT 3: revoked"
    assert len(G.read()) == n and F.state_of(next(r for r in F.rows() if r["id"] == rec["id"])) == "revoked"
    with pytest.raises(F.Refused):
        F.decide(rec["id"], "consumer", by=_by(M, "b"), terminal_check=OK)
    #  L2 - expired
    r2 = _in_force(M, EA, EB, p_by=_by(M, "a"), c_by=_by(M, "b"))
    assert F.allows(EB, EA, "entity.overview")
    G.ledger_path().write_text(json.dumps([dict(r, expires_at=_past()) if r["id"] == r2["id"] else r
                                           for r in G.read()]), encoding="utf-8")
    assert not F.allows(EB, EA, "entity.overview")
    assert json.loads(_frames(sb, [_read(f"workstation://agreed/{EA}/overview")])[0]) == UNKNOWN, "ACCEPT 3: expired"
    #  L3 - the erasure of a side's person
    r3 = _in_force(M, EA, EB, p_by=_by(M, "a"), c_by=_by(M, "b"))
    assert F.allows(EB, EA, "entity.overview")
    n = len(G.read())
    G.erase_person(f"{M['names']['a']}-id")
    assert len(G.read()) == n and not F.allows(EB, EA, "entity.overview")
    kept = next(r for r in G.read() if r["id"] == r3["id"])
    assert kept["decisions"]["provider"]["account_id"] == G.ERASED and kept["revoked_at"]
    assert f"{M['names']['a']}-id" not in G.ledger_path().read_text(encoding="utf-8")
    #  L4 - nothing deletes one; the round makes none; only the terminal calls the acts
    src = (ROOT / "agentic_core/mcp/federation.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    names = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    assert not {x for x in names if any(w in x for w in ("delete", "remove", "purge", "drop", "erase"))}, names
    for n_ in ast.walk(tree):
        if isinstance(n_, ast.Call) and isinstance(n_.func, ast.Attribute) \
                and not (isinstance(n_.func.value, ast.Name) and n_.func.value.id == "todo"):   # the graph walk's stack
            assert n_.func.attr not in ("remove", "pop", "clear", "unlink", "rmtree"), n_.func.attr
        assert not isinstance(n_, ast.Delete)
    callers = []
    for f in (ROOT / "agentic_core").rglob("*.py"):
        t = f.read_text(encoding="utf-8", errors="replace")
        if any(x in t for x in ("federation.propose(", "federation.decide(", "federation.revoke(")):
            callers.append(f.relative_to(ROOT).as_posix())
    assert callers == ["agentic_core/mcp/__main__.py"], callers
    #  not the suite's own stores: they are never tracked, and a test beside this one deletes its files as they are read
    tracked = [p for p in ROOT.glob("data/**/*.json") if not p.relative_to(ROOT / "data").parts[0].startswith("_test_store")] + [p for p in (ROOT / "docs").glob("*.json")]
    assert not any('"mcp_agreement"' in p.read_text(encoding="utf-8", errors="replace") for p in tracked), \
        "ACCEPT 4: an agreement made in the tracked tree"
    assert not (ROOT / "data/mcp/agreements.json").exists() and not (M["tmp"] / "data/mcp/agreements.json").exists()
    assert {r["kind"] for r in G.read()} <= set(G.KINDS) and G.KIND_AGREEMENT in G.KINDS


def test_w2912_r10s_census_counts_the_agreements_and_a_new_entity_or_child_inherits_none(g34):
    """R10's census (genesis_hook.census) is extended to the agreements: a fresh entity reads zero, an entity named
    on either side reads its agreements, and a mitosis child of an agreed entity inherits none (it reads zero, and its
    grant reads nothing of the agreed entity). An entity bound to a child's account is never in one."""
    M = g34
    F, G = M["F"], M["G"]
    from agentic_core.org import genesis_hook as GH
    from agentic_core.mcp import server
    row = [s for s, _ in GH.STORES if "agreements" in s]
    assert row == ["MCP agreements naming the entity (P14.11)"]
    _in_force(M, EA, EB)

    def count(v):
        return next(r for r in GH.census(v)["stores"] if r["store"] == row[0])["records"]
    assert count(EA) == 1 and count(EB) == 1 and count(EC) == 0
    child = "vsb-e0e0e0e0e0"
    (M["tmp"] / "data" / "vsb_entities" / f"{child}.json").write_text(json.dumps(
        {"vsb_id": child, "name": "G34 child", "born_of": {"parent": EB, "cca_id": "g34"}, "owner_id": "the-one"}),
        encoding="utf-8")
    assert count(child) == 0 and not F.allows(child, EA, "entity.overview")
    sch = server.PlatformSurface(G.make(f"entity:{child}", 3, None))
    assert json.loads(_frames(sch, [_read(f"workstation://agreed/{EA}/overview")])[0]) == UNKNOWN
    from agentic_core.interop import delegation
    M["mp"].setattr(delegation, "_entity_bound_to_child", lambda ent: ent.get("vsb_id") == EC)
    with pytest.raises(F.Refused):
        F.propose(EC, EA, ["entity.overview"], 5, side="consumer", by=OWNER, terminal_check=OK)


# ═══ W3323 (AP-24): the ACP agent, a thin face over MCP-A03 over stdio, off (P17.23) ══════════════════════════════

def _acp_peer(M, protocols=("ACP_CLIENT",), operations=("acp.read", "acp.propose"), entities=(), approve=True):
    """An editor on the one list, keyed; approved by a person for ACP_CLIENT and these operations."""
    PE, A = M["PE"], M["A"]
    rec = PE.add("Editor", "protocol_peer", list(protocols), list(entities), [], None)
    key, pem = PE.issue_key(rec["id"], 5)
    import owner_key_helper                             # G84 (FU-2924): the Owner signs its admission (a throwaway
    owner_key_helper.pin(M["mp"])                       # key pinned for this test only)
    owner_key_helper.sign_peer(rec["id"])
    if approve:
        PE.transition(rec["id"], "assessed", by=OWNER, why="read")
        args = {"peer_id": rec["id"], "protocols": sorted(protocols), "operations": sorted(operations)}
        env = A.machine_environment()[0]
        p = A.payload_for("protocol.peer_approve", [rec["id"]], environment=env,
                          expires_at=datetime.datetime.fromtimestamp(time.time() + 7200, datetime.timezone.utc
                                                                     ).strftime("%Y-%m-%dT%H:%M:%SZ"), args=args)
        cid = asyncio.run(A.file_approval(p, None))["cca_id"]
        A.console_decide(cid, "approve", A.digest(p), **TTY)
        PE.approve(rec["id"], approval_id=cid, protocols=list(protocols), operations=list(operations))
    return rec["id"], key["key_id"], pem


class _Agent:
    """One ACP session over in-memory frames: each request in, the frames written out (as the editor reads them)."""

    def __init__(self, grant):
        from agentic_core.interop.acp_agent import handlers as H
        from agentic_core.mcp import wire
        self.out = io.BytesIO()
        self.agent = H.Agent(grant, wire.FrameWriter(self.out))
        self.s = self.agent.session(io.BytesIO(b""))
        self.n = 0

    def ask(self, method, params=None):
        self.n += 1
        start = len(self.out.getvalue().splitlines())
        self.s.step(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params or {}}).encode())
        assert self.s.wait_idle(60)
        return [json.loads(x) for x in self.out.getvalue().splitlines()[start:]]

    def prompt(self, sid, text):
        got = self.ask("session/prompt", {"sessionId": sid, "prompt": [{"type": "text", "text": text}]})
        chunks = [g["params"]["update"]["content"]["text"] for g in got if g.get("method") == "session/update"]
        return chunks[0] if chunks else got


def _acp_ready(M, grant=None, **peer):
    from agentic_core.interop.acp_agent import handlers as H
    g = grant or M["G"].make("platform", 3, None)
    pid, kid, pem = _acp_peer(M, **peer)
    a = _Agent(g)
    assert a.ask("initialize", {"protocolVersion": 1, "clientCapabilities": {}})[0]["result"]["protocolVersion"] == 1
    assert a.ask("authenticate", H.sign_authenticate(pem, kid, g["id"]))[0]["result"] == {}
    sid = a.ask("session/new", {"cwd": "/nowhere", "mcpServers": []})[-1]["result"]["sessionId"]
    return a, sid, g, pid, kid, pem


def test_w3323_off_and_no_signature_refused_at_the_first_non_initialize_call_whatever_sign_in_says(g34):
    """P17.23 ACCEPT (1), (4):
    L1 off: ACP_AGENT absent or anything but exactly "true" -> exits 2 with the fixed text; on, it still never starts
       at a terminal, nor without the Owner's dated row (MCP-A03's own start conditions);
    L2 initialize answers protocol 1, the slot label and the one auth method; version 2 is refused;
    L3 with AUTH_ENABLED false: no authenticate, a wrong key, a signature for another grant, a stale one and a replayed
       nonce each leave the session unauthenticated, and session/new and session/prompt answer AUTH_REQUIRED and run
       nothing; a good signature authenticates (stdio is no exemption, and AUTH_ENABLED is never read);
    L4 no token: authenticate answers {} (no token, no secret)."""
    M = g34
    G, mp = M["G"], M["mp"]
    from agentic_core.interop.acp_agent import __main__ as AM, handlers as H
    from agentic_core.mcp import wire
    from agentic_core.ai import use_register
    sent = io.BytesIO()
    mp.setattr(wire, "guard_stdout", lambda: sent)
    err = io.StringIO()
    mp.setattr(sys, "stderr", err)
    g = G.make("platform", 3, None)
    for v in (None, "True", "1", "yes", " true", "on"):
        if v is None:
            mp.delenv("ACP_AGENT", raising=False)
        else:
            mp.setenv("ACP_AGENT", v)
        assert AM.main(["--grant", g["id"]], stdin=io.BytesIO(b""), isatty=lambda fd: False) == 2, v
    assert err.getvalue().count(AM.OFF) == 6
    mp.setenv("ACP_AGENT", "true")
    assert AM.main(["--grant", g["id"]], stdin=io.BytesIO(b""), isatty=lambda fd: True) == 2
    assert AM.main(["--grant", g["id"]], stdin=io.BytesIO(b""), isatty=lambda fd: False) == 2
    #  CHANGED ON PURPOSE (G73, FU-2873): the face starts on its own PERMITTED_USE row, not MCP-A03's
    assert "acp_editor_host_owner_machine" in err.getvalue() and sent.getvalue() == b""
    mp.setattr(use_register, "mcp_admitted", lambda use_id: use_id == "acp_editor_host_owner_machine")
    init = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": 1}})
    assert AM.main(["--grant", g["id"]], stdin=io.BytesIO(init.encode() + b"\n"), isatty=lambda fd: False) == 0
    first = json.loads(sent.getvalue().splitlines()[0])
    assert first["result"]["authMethods"][0]["id"] == H.AUTH_METHOD and first["result"]["agentInfo"]["title"] == \
        H.SLOT_LABEL
    mp.setattr(sys, "stderr", sys.__stderr__)
    #  L2, L3
    pid, kid, pem = _acp_peer(M)
    _, kid2, pem2 = _acp_peer(M, approve=False)
    a = _Agent(g)
    assert "error" in a.ask("initialize", {"protocolVersion": 2})[0]
    assert a.ask("initialize", {"protocolVersion": 1})[0]["result"]["protocolVersion"] == 1
    for m, p in (("session/new", {"cwd": "/", "mcpServers": []}),
                 ("session/prompt", {"sessionId": "acp-" + "0" * 32, "prompt": [{"type": "text", "text": "/tools"}]}),
                 ("session/load", {}), ("fs/read_text_file", {"path": "/etc/passwd"})):
        assert a.ask(m, p) == [{"jsonrpc": "2.0", "id": a.n, "error": H.AUTH_REQUIRED}], m
    now = int(time.time())
    bad = [H.sign_authenticate(pem2, kid, g["id"]),                       # another key under this key's id
           H.sign_authenticate(pem, kid, "grant-" + "f" * 16),            # signed for another grant
           H.sign_authenticate(pem, kid, g["id"], created=now - 600),     # stale
           dict(H.sign_authenticate(pem, kid, g["id"]), methodId="token"),
           {"methodId": H.AUTH_METHOD}, {}]
    for b_ in bad:
        #  CHANGED ON PURPOSE (G73, FU-2872): params the vendored ACP schema does not hold (no methodId) are answered
        #  invalid_params before anything is read; the session stays unauthenticated either way
        #  (review 2: every other bad signature is still answered with the whole AUTH_REQUIRED error, not its code)
        got = a.ask("authenticate", b_)[0]["error"]
        if b_ == {}:
            assert got["code"] == wire.ERRORS["invalid_params"][0], b_
        else:
            assert got == H.AUTH_REQUIRED, b_
        assert a.ask("session/new", {"cwd": "/", "mcpServers": []})[0]["error"] == H.AUTH_REQUIRED
    good = H.sign_authenticate(pem, kid, g["id"])
    assert a.ask("authenticate", good)[0]["result"] == {}, "ACCEPT 4: a good signature, sign-in off"
    b2 = _Agent(g)
    b2.ask("initialize", {"protocolVersion": 1})
    assert b2.ask("authenticate", good)[0]["error"] == H.AUTH_REQUIRED, "a replayed nonce"
    src = (ROOT / "agentic_core/interop/acp_agent/handlers.py").read_text(encoding="utf-8")
    assert "auth_enabled" not in src and "AUTH_ENABLED\"" not in src
    assert a.ask("session/new", {"cwd": "/", "mcpServers": [{"name": "x", "command": "y"}]})[0]["error"]
    assert "sessionId" in a.ask("session/new", {"cwd": "/", "mcpServers": []})[-1]["result"]


def test_w3323_every_command_is_mcp_a03s_no_write_tool_and_a_barred_class_never_answered(g34):
    """P17.23 ACCEPT (2), (3), (5):
    L1 parity: the commands the agent lists are exactly MCP-A03's surface (its tools and its resources' read), each
       answered by the surface's own method; the handlers are rpc_read and rpc_propose only, one for each operation of
       the one order's face (admit.STDIO_FACE); no second registry exists (no tool list in the package);
    L2 no write tool: the only tool is MCP-A03's propose, which saves and runs nothing (no job, no file but the
       peer's nonce); fs/, terminal/, session/load and session/set_mode are never served;
    L3 a barred class is never answered: an answer of any class but the two metadata classes, or one the surface's
       screen withholds (a kept word in an entity's name), is WITHHELD;
    L4 a person's words never reach the editor, and no socket is made in a whole session."""
    M = g34
    from agentic_core.interop import admit as AD
    from agentic_core.interop.acp_agent import handlers as H
    from agentic_core.mcp import server
    M["mp"].setenv("ACP_AGENT", "true")
    a, sid, g, pid, kid, pem = _acp_ready(M)
    surf = a.agent.surface
    assert isinstance(surf, server.PlatformSurface)
    listed = {c["name"] for c in a.agent.commands()}
    assert listed == {"resources", "tools", "read"} | {t["name"] for t in surf.tools()} == \
        {"resources", "tools", "read", "compositions_propose"}, listed
    assert set(H.HANDLERS) == set(AD.STDIO_FACE["ACP_CLIENT"]) == {"acp.read", "acp.propose"}
    assert H.HANDLERS["acp.read"].__admitted__ is True and H.HANDLERS["acp.propose"].__admitted__ is True
    tree = ast.parse((ROOT / "agentic_core/interop/acp_agent/handlers.py").read_text(encoding="utf-8"))
    assert not [n for n in ast.walk(tree) if isinstance(n, ast.Dict) and any(
        isinstance(k, ast.Constant) and k.value == "inputSchema" for k in n.keys)], "a second tool registry"
    res = json.loads(a.prompt(sid, "/resources"))
    assert [r["uri"] for r in res["resources"]] == [r["uri"] for r in surf.resources()]
    assert json.loads(a.prompt(sid, "/tools"))["tools"] == ["compositions_propose"]
    r = json.loads(a.prompt(sid, "/read workstation://platform/resources"))
    assert r == json.loads(surf.read("workstation://platform/resources")[0]["text"])
    prop = json.loads(a.prompt(sid, '/compositions_propose {"requirements": ["write a business plan"]}'))
    assert prop["saved"] is False and prop["ran"] is False, "ACCEPT 2: a proposal acted"
    assert list((M["tmp"] / "g34_jobs").iterdir()) == []
    assert not (M["tmp"] / "data" / "interop" / "admissions.json").exists()
    for cmd in ("/write x", "/shell ls", "/fs_write_text_file {}", "/terminal_create {}", "hello there",
                "/compositions_propose not-json", "/read a b"):
        assert a.prompt(sid, cmd) == H.NOT_A_COMMAND, cmd
    for m in ("fs/write_text_file", "fs/read_text_file", "terminal/create", "session/load", "session/set_mode",
              "session/set_model"):
        assert a.ask(m, {"sessionId": sid})[0]["error"]["code"] == -32601, m
    #  L3 - a barred class
    real_read = surf.read
    for cls in ("person_entered", "care_record", "child_record", "religious_text", "peer_material", None):
        M["mp"].setattr(surf, "read", lambda uri, c=cls: [{"text": json.dumps({"class": c, "x": "secret"})}])
        assert a.prompt(sid, "/read workstation://platform/resources") == H.WITHHELD, cls
    M["mp"].setattr(surf, "read", real_read)
    p = M["tmp"] / "data" / "vsb_entities" / f"{EA}.json"
    ent = json.loads(p.read_text(encoding="utf-8"))
    p.write_text(json.dumps(dict(ent, name="G34 tafsir circle")), encoding="utf-8")
    ae = _acp_ready(M, grant=M["G"].make(f"entity:{EA}", 3, None), entities=(EA,))
    assert ae[0].prompt(ae[1], f"/read workstation://entity/{EA}/overview") == H.WITHHELD
    p.write_text(json.dumps(ent), encoding="utf-8")
    out = ae[0].prompt(ae[1], f"/read workstation://entity/{EA}/cascades")
    assert "run-g34a" in out and WORDS not in out
    assert M["spy"] == []


def test_w3323_each_command_is_admitted_by_the_one_order_and_refused_the_moment_it_no_longer_is(g34):
    """The face goes through @admitted and admit(): a peer not approved by a person, one approved for reads only
    (propose refused), one revoked or suspended mid-session, the switch turned off mid-session, the scoped stop, and an
    entity outside the peer's listed scope are each refused, and nothing runs; an MCP-A03 grant revoked mid-session
    answers unknown at the next command."""
    M = g34
    from agentic_core.interop import admit as AD, stop as ST
    from agentic_core.interop.acp_agent import handlers as H
    mp = M["mp"]
    mp.setenv("ACP_AGENT", "true")
    a, sid, g, pid, kid, pem = _acp_ready(M, approve=False)
    assert a.prompt(sid, "/tools") == H.REFUSED, "a peer no person approved"
    r, sid2, g2, pid2, _, _ = _acp_ready(M, operations=("acp.read",))
    assert json.loads(r.prompt(sid2, "/tools"))["tools"] == ["compositions_propose"]
    assert r.prompt(sid2, '/compositions_propose {"requirements": ["x"]}') == H.REFUSED, "trust is scoped"
    mp.setenv("ACP_AGENT", "false")
    assert r.prompt(sid2, "/tools") == H.REFUSED, "the switch off mid-session"
    mp.setenv("ACP_AGENT", "true")
    M["PE"].transition(pid2, "suspended", by=OWNER, why="g34")
    assert r.prompt(sid2, "/tools") == H.REFUSED, "suspended mid-session"
    e, sid3, g3, pid3, _, _ = _acp_ready(M, grant=M["G"].make(f"entity:{EB}", 3, None), entities=(EA,))
    assert e.prompt(sid3, f"/read workstation://entity/{EB}/overview") == H.REFUSED, "an entity outside its scope"
    f_, sid4, g4, pid4, _, _ = _acp_ready(M)
    assert json.loads(f_.prompt(sid4, "/tools"))["tools"] == ["compositions_propose"]
    M["G"].revoke(g4["id"])
    assert json.loads(f_.prompt(sid4, "/tools"))["tools"] == [], "a revoked grant lists nothing"
    assert "Unknown" in f_.prompt(sid4, "/read workstation://platform/resources")
    h, sid5, g5, pid5, _, _ = _acp_ready(M)
    #  the order itself: the face's ops admitted without a delegation, and refused when they carry a principal
    op = {"protocol": "ACP_CLIENT", "operation": "acp.read", "ingress": "stdio", "peer_id": pid5,
          "data_class": "peer_material"}
    assert isinstance(AD.admit(op), AD.Admitted) and AD.admit(op).delegation_id is None
    for pr in ("platform", {"user_id": f"{M['names']['a']}-id"}):
        r = AD.admit(dict(op, principal=pr))
        assert isinstance(r, AD.Refused) and r.step == "principal", (pr, r)
    ST.stop("all", by="the Owner at the terminal", why="g34")
    assert h.prompt(sid5, "/tools") == H.REFUSED, "the scoped stop"


def test_w3323_review1_a_person_scopes_own_lists_never_pass_the_peers_listed_entities(g34):
    """review 1 of G34: served a person scope, the editor's /read of workstation://person/entities (or /grants) named
    no entity, so the order's entity step (the peer's listed entities) was skipped, and an editor listed for no entity
    read the names, stages and states of every entity the person owns, while /read of one of them was refused. The
    face now refuses the person scope's own lists; one listed entity's own read still passes the entity step."""
    M = g34
    G, mp = M["G"], M["mp"]
    from agentic_core.interop.acp_agent import handlers as H
    mp.setenv("ACP_AGENT", "true")
    pid, kid, pem = _acp_peer(M, entities=())
    led = json.loads(G.ledger_path().read_text(encoding="utf-8"))
    for r in led:                                       # as an administrator's listing with sign-in on would write it
        if r.get("id") == pid:
            r["signin_mode"], r["account_id"] = "on", f"{M['names']['adm']}-id"
    G.ledger_path().write_text(json.dumps(led), encoding="utf-8")
    import owner_key_helper                             # G84 (FU-2924): the admission changed, so the Owner signs it
    owner_key_helper.sign_peer(pid)
    mp.setenv("AUTH_ENABLED", "true")
    gb = G.make("person", 5, M["acct"]["b"], proof=G.prove_person(M["names"]["b"], M["pw"]["b"]))
    a = _Agent(gb)
    a.ask("initialize", {"protocolVersion": 1, "clientCapabilities": {}})
    assert a.ask("authenticate", H.sign_authenticate(pem, kid, gb["id"]))[0]["result"] == {}
    sid = a.ask("session/new", {"cwd": "/nowhere", "mcpServers": []})[-1]["result"]["sessionId"]
    assert a.prompt(sid, f"/read workstation://entity/{EB}/overview") == H.REFUSED, "outside the peer's entities"
    for part in ("entities", "grants"):
        got = a.prompt(sid, f"/read workstation://person/{part}")
        assert got == H.REFUSED and EB not in str(got) and EZ not in str(got), (part, got)


# ═══ the landing ═══════════════════════════════════════════════════════════════════════════════════════════════════

def _decorated_admitted(fn) -> bool:
    for d in fn.decorator_list:
        target = d.func if isinstance(d, ast.Call) else d
        name = target.attr if isinstance(target, ast.Attribute) else getattr(target, "id", "")
        if name == "admitted":
            return True
    return False


def test_g34_one_ledger_the_switch_protected_and_off_no_listener_no_token_and_the_registers():
    """The landing: grants, delegations, peers and agreements are kinds of the ONE ledger (no second store: no
    agreements.json, no person-grants file); the ACP agent's handlers are @admitted and import no protocol library, no
    socket and no listener; ACP_AGENT is among contain.SWITCHES and the protected settings, set nowhere; no token is
    issued by any new file; the new hold and registers carry the round; P14.11 and P17.23 are done and their rows
    closed; the code gate's key P14 names Phase 14's build items before the audit."""
    from agentic_core.mcp import grants
    from agentic_core.sandbox import contain
    assert grants.KINDS[-1] == "mcp_agreement" and len(set(grants.KINDS)) == len(grants.KINDS)
    for f in ("agentic_core/mcp/federation.py", "agentic_core/mcp/grants.py"):
        src = (ROOT / f).read_text(encoding="utf-8")
        assert 'data_path("mcp", "agreements' not in src and "agreements.json\")" not in src
    acp = ROOT / "agentic_core/interop/acp_agent"
    handlers = []
    for f in sorted(acp.glob("*.py")):
        src = f.read_text(encoding="utf-8")
        tree = ast.parse(src)
        for n in ast.walk(tree):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if [a.arg for a in n.args.args][:1] == ["request"] or n.name.startswith("rpc_"):
                    handlers.append(n.name)
                    assert _decorated_admitted(n), n.name
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                mods = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""]
                assert not any(m.split(".")[0] in ("acp", "agent_client_protocol", "socket", "uvicorn", "http",
                                                   "httpx", "requests", "starlette") for m in mods), (f.name, mods)
        for word in ("access_token", "refresh_token", "bind(", "listen(", "create_server", "_make_token"):
            assert word not in src, (f.name, word)
    assert sorted(handlers) == ["rpc_propose", "rpc_read"]
    assert "ACP_AGENT" in contain.SWITCHES
    pp = json.loads((ROOT / "docs/PROTECTED_PATHS.json").read_text(encoding="utf-8"))
    assert "ACP_AGENT" in {s["name"] for s in pp["settings"]}
    globs = {p["glob"] for p in pp["paths"]}
    assert {"agentic_core/mcp/**", "agentic_core/interop/**"} <= globs
    for f in [*ROOT.glob("*.env*"), ROOT / "render.yaml", ROOT / "docker-compose.yml", ROOT / "docker-compose.prod.yml",
              ROOT / "Dockerfile"]:
        if f.is_file():
            assert "ACP_AGENT" not in f.read_text(encoding="utf-8", errors="replace"), f.name
    reg = json.loads((ROOT / "docs/PROTOCOL_REGISTER.json").read_text(encoding="utf-8"))
    row = next(r for r in reg["rows"] if r["namespace"] == "ACP_CLIENT")
    assert {"agentic_core/interop/acp_agent/__main__.py", "agentic_core/interop/acp_agent/handlers.py"} <= set(
        row["our_modules"])
    fu = {r["id"]: r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    assert fu["FU-2326"]["status"] == "done" and fu["FU-2791"]["status"] == "done"
    #  CHANGED ON PURPOSE (batch-2 landing): FU-2331 (P14.16, the governance panel) was closed by G83 under W3434 and
    #  FU-2325 (P14.10, remote access built and off) by G95 under W3436; each must be closed by exactly that round.
    assert (fu["FU-2331"]["status"], fu["FU-2331"].get("closed_by")) == ("done", "W3434"), fu["FU-2331"]["status"]
    assert (fu["FU-2325"]["status"], fu["FU-2325"].get("closed_by")) == ("done", "W3436"), fu["FU-2325"]["status"]
    from agentic_core import plan_followups as pf
    assert pf.AUDIT_GATE_ITEMS["P14"] == tuple(f"P14.{n}" for n in (*range(1, 15), 16))
    assert pf.AUDIT_GATE_PARTS["P14.10"] == ("W2917",) and pf.AFTER_LAUNCH_BRIEFS["P14.10"] == (
        "W2910", "W2911", "W2916")


def test_g209_the_last_reply_is_written_before_a_session_ends():
    """Seen on Windows, 1 January 2027: a client that sends its last request and closes its side at once got no answer. The
    request leaves flight before its reply is written, and the process ended in between."""
    import threading
    import time
    from agentic_core.mcp import wire

    class Slow(io.BytesIO):
        def write(self, b):
            time.sleep(0.4)
            return super().write(b)

    class Held(io.BytesIO):
        may = threading.Event()

        def write(self, b):
            self.may.wait(30)
            return super().write(b)

    def session(lines, sink):
        return wire.Session(io.BytesIO(lines), wire.FrameWriter(sink), lambda f, _c: wire.result(f.id, {}), lambda f, s: None)
    one = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}).encode() + b"\n"
    sink = Slow()
    assert session(one, sink).run() == 0
    assert json.loads(sink.getvalue()) == {"jsonrpc": "2.0", "id": 1, "result": {}}
    s = session(b"", Held())                                 # one that is still writing when the time is up is said
    s.step(one)
    assert not s.wait_idle(0.1)
    Held.may.set()
    assert s.wait_idle(10)
