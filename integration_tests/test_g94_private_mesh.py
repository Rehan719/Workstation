"""G94 (merged round): THE PRIVATE MESH (AP-12, W3311; P17.12: FU-2780, FU-2876), ITS GATE (P17.39: FU-3034) AND A PEER'S
DURABLE REVOCATION.

Two of the Owner's own instances, A and B, each its own data root, in this one process: A's client sends through the one
sender (PeerSender) into an httpx transport that turns to B's root and hands the request, as it was sent, to B's
listener app in a Starlette test client. NOTHING LISTENS OR CONNECTS: G32's fixture fails any real connection and
records every name resolved. The Owner's switches are set by monkeypatch only, in this process; approvals are decided
at a faked console in tmp stores.

Guards: test_fu2780_, test_fu2876_, test_fu3034_ and test_g94_."""
from __future__ import annotations

import ast
import base64
import contextlib
import json
import os
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))
import test_g32_a2a as G32  # noqa: E402
from test_g32_a2a import g32  # noqa: E402,F401 - the fixture: every store under tmp, no connection possible

RPC = "/interop/v1/a2a/rpc"
URL = {"A": ("http", "127.0.0.1", 8711), "B": ("http", "127.0.0.1", 8712)}
PLAIN = "http://127.0.0.1:8712"
FILES = ("agentic_core/interop/mesh_private.py", "agentic_core/interop/revocations.py")


class Two:
    """The two instances: at("A") / at("B") turns the process to that one's data root."""

    def __init__(self, M):
        from agentic_core import config
        from agentic_core.interop import mesh_private, revocations
        from agentic_core.mcp import grants
        self.M, self.PM, self.RV, self.grants = M, mesh_private, revocations, grants
        self.config, self.peer, self.pub = config, {}, {}
        self.seen, self.alter = [], None
        for n in ("A", "B"):
            (M["tmp"] / n).mkdir()
        M["mp"].setattr(M["A"], "store_path", lambda: config.data_path("g94_approvals.json"))
        M["mp"].setattr(M["J"], "jobs_dir", lambda: self._jobs())

    def _jobs(self):
        p = self.config.data_path("g94_jobs")
        p.mkdir(parents=True, exist_ok=True)
        return p

    @contextlib.contextmanager
    def at(self, name):
        d = self.config.settings.__dict__
        was = d["data_dir"]
        d["data_dir"] = str(self.M["tmp"] / name)
        try:
            yield
        finally:
            d["data_dir"] = was

    def switches(self, on=True):
        for s in ("MESH_PRIVATE", "PEER_OUTBOUND", "A2A_OUTBOUND", "A2A_LISTEN"):
            if on:
                self.M["mp"].setenv(s, "true")
            else:
                self.M["mp"].delenv(s, raising=False)

    def list_other(self, here, other, *, host=None, scheme=None, port=None):
        """At `here`: `other` on the Owner's list, approved by a person for A2A, its URL recorded (no key yet)."""
        s, h, p = URL[other]
        with self.at(here):
            rec = G32._peer(self.M, label="Instance " + other, entities=(), host=host or h, scheme=scheme or s,
                            port=port or p, operational=False)
            self.M["PE"].revoke_key(rec["id"], rec["key"])           # a mesh peer's key is the other instance's own
            self.M["PE"].record_health(rec["id"])
            self.peer[here] = rec["id"]
        return rec["id"]

    def sign(self, here, pid=None):
        """Batch 3 landing (G94 on G84, FU-2924), CHANGED ON PURPOSE: a join that lists the other instance's key changes
        the peer's admission, so the Owner signs it again at `here` (owner_key_helper's throwaway key, pinned for this
        test only), as `peers sign-digest` / `peers signature` would; the mesh's gate and shared key are asked besides."""
        import owner_key_helper
        owner_key_helper.pin(self.M["mp"])
        with self.at(here):
            owner_key_helper.sign_peer(pid or self.peer[here])

    def configure(self):
        """The whole configuration, as the Owner makes it on the two machines: keys, list, URLs, the shared key, and
        (since G84) the Owner's signature over each listing's admission."""
        for n in ("A", "B"):
            with self.at(n):
                self.pub[n] = self.PM.make_identity()["public_key"]
        self.psk = self.PM.new_psk()
        for here, other in (("A", "B"), ("B", "A")):
            pid = self.list_other(here, other)
            with self.at(here):
                self.PM.join(pid, self.pub[other], self.psk)
            self.sign(here)
        self.M["mp"].setattr(self.M["PE"], "permitted_use_admitted", lambda r: True)      # P17.38's row is not built
        self.switches()
        return self

    def transport(self):
        import httpx
        two = self

        class ToB(httpx.BaseTransport):
            def handle_request(self, request):
                from starlette.testclient import TestClient
                from agentic_core.interop import listener_app
                body = request.read()
                headers = {k: v for k, v in request.headers.items() if k.lower() != "content-length"}
                req = {"method": request.method, "path": request.url.path, "headers": headers, "body": body}
                if two.alter:
                    two.alter(req)
                two.seen.append(req)
                with two.at("B"):
                    c = TestClient(listener_app.build_app(), base_url=PLAIN)
                    r = c.request(req["method"], req["path"], content=req["body"], headers=req["headers"])
                return httpx.Response(r.status_code, headers={"content-type": r.headers.get("content-type", "")},
                                      content=r.content)
        return ToB()

    def raw(self, text="Please summarise the three rows.", rid=1):
        return self.M["CL"].body("message/send", G32._msg_params(self.M, text), rid)

    def call(self, url=PLAIN, *, rid=1, sender=None):
        """One send from A by URL, under a person's delegation bound to the exact bytes."""
        with self.at("A"):
            raw = self.raw(rid=rid)
            did = G32._root(self.M, self.peer["A"], self.M["CL"].digest(raw))
            return self.PM.send(url, "message/send", raw, delegation_id=did, data_class=G32.CLS,
                                client_key=f"g94-{rid}", sender=sender or G32._sender(self.M, self.transport())), raw

    def tasks_at_b(self):
        with self.at("B"):
            return [t for t in self.M["TK"]._read()["tasks"]] if hasattr(self.M["TK"], "_read") else self._tasks()

    def _tasks(self):
        with self.M["TK"]._locked() as d:
            return list(d["tasks"])


@pytest.fixture
def two(g32):  # noqa: F811
    g32["mp"].delenv("MESH_PRIVATE", raising=False)
    t = Two(g32)
    yield t
    assert g32["spy"] == [], "a real connection was attempted"


def _hdr(req, name):
    return next((v for k, v in req["headers"].items() if k.lower() == name.lower()), None)


def _drop(*names):
    low = {n.lower() for n in names}

    def alter(req):
        req["headers"] = {k: v for k, v in req["headers"].items() if k.lower() not in low}
    return alter


# ═══ FU-2876: signed, over the admitted bytes; unsigned refused ═════════════════════════════════════════════════════

def test_fu2876_a_mesh_request_leaves_signed_with_the_instance_key_and_the_shared_key_over_the_admitted_bytes(two):
    t = two.configure()
    out, raw = t.call()
    assert out["ok"] is True and out["kind"] == "answered" and out["instruction"] is False, out
    assert len(t.seen) == 1 and t.seen[0]["path"] == RPC
    req = t.seen[0]
    # the bytes signed, the bytes sent and the bytes admitted are one
    from agentic_core.interop import peer_auth as PA
    assert req["body"] == raw and _hdr(req, "Content-Digest") == PA.content_digest(raw)
    assert _hdr(req, "host") == "127.0.0.1:8712"
    with t.at("A"):
        led = json.loads(t.M["AD"].store_path().read_text(encoding="utf-8"))
        assert led[-1]["digest"] == t.M["CL"].digest(raw)
        me = t.PM.identity()
    assert f'keyid="{me["key_id"]}"' in _hdr(req, "Signature-Input") and _hdr(req, t.PM.PSK_HEADER)
    # B took it as a proposal that waits for a person, from the peer it lists
    ts = t.tasks_at_b()
    assert len(ts) == 1 and ts[0]["peer"] == t.peer["B"]
    # the signature is made in the one sender: a caller's own headers of those names never replace it
    with t.at("A"):
        raw2 = t.raw(rid=2)
        did = G32._root(t.M, t.peer["A"], t.M["CL"].digest(raw2))
        adm = t.M["AD"].admit({"protocol": "A2A", "operation": "message/send", "ingress": "outbound",
                               "peer_id": t.peer["A"], "delegation_id": did, "data_class": G32.CLS,
                               "payload_digest": t.M["CL"].digest(raw2), "client_key": "g94-direct", "entity": None,
                               "cost": {"budget_pence": 0, "work_units": 1}})
        assert isinstance(adm, t.M["AD"].Admitted), adm
        snd = G32._sender(t.M, t.transport())
        got = snd.send(adm, "POST", RPC, raw2, {"A2A-Version": "1.0", "Content-Type": "application/json",
                                                "signature": "sig1=:AAAA:", "x-ws-mesh-psk": "x", "HOST": "other"})
        assert got["ok"] is True, got
        assert _hdr(t.seen[-1], "host") == "127.0.0.1:8712"
        assert sum(k.lower() == "signature" for k in t.seen[-1]["headers"]) == 1
        # one byte other than the admitted ones is never signed or sent
        n = len(t.seen)
        bad = snd.send(adm, "POST", RPC, raw2 + b" ")
        assert bad["kind"] == "refused" and "another digest" in bad["said"] and len(t.seen) == n


def test_fu2876_an_unsigned_or_changed_request_to_a_mesh_peer_is_refused_by_both_sides(two):
    t = two.configure()
    from agentic_core.interop import peer_auth as PA
    # B refuses it: no signature, no shared-key mark, a changed body, another path signed, another host
    def body(req):
        req["body"] = req["body"].replace(b"three", b"seven")

    def path(req):
        req["path"] = "/interop/v1/peer"

    def host(req):
        req["headers"] = {k: ("127.0.0.1:8799" if k.lower() == "host" else v) for k, v in req["headers"].items()}
    cases = [_drop("Signature"), _drop("Signature-Input"), _drop("Content-Digest"),
             _drop("Signature", "Signature-Input", "Content-Digest", t.PM.PSK_HEADER), _drop(t.PM.PSK_HEADER),
             body, path, host]
    for i, alter in enumerate(cases):
        t.alter = alter
        out, _ = t.call(rid=10 + i)
        assert out["ok"] is False and out["status"] == 401, (i, out)
        with t.at("A"):                                             # five failures would degrade the peer
            t.M["PE"]._mutate(t.peer["A"], lambda r: r.update(failures=[]) or dict(r))
    assert t.tasks_at_b() == []
    t.alter = None
    # none of them was counted against the peer's rate or took a nonce
    with t.at("B"):
        assert not PA.nonce_path(t.peer["B"]).exists() and PA._RATE.get(t.peer["B"]) is None
    # A never sends one: with no key of its own, or no readable shared key, nothing leaves
    n = len(t.seen)
    with t.at("A"):
        key = t.PM.key_path()
        held = key.read_bytes()
        key.unlink()
    out, _ = t.call(rid=30)
    assert out["ok"] is False and out["said"] == t.PM.NO_IDENTITY, out
    with t.at("A"):
        key.write_bytes(held)
        t.M["PE"]._mutate(t.peer["A"], lambda r: r["mesh"].update(sealed="AAAA") or dict(r))
    out, _ = t.call(rid=31)
    assert out["ok"] is False and out["said"] == t.PM.NO_PSK, out
    assert len(t.seen) == n


# ═══ FU-2780 (P17.12) ═══════════════════════════════════════════════════════════════════════════════════════════════

def test_fu2780_an_unlisted_url_is_refused_before_anything_is_resolved_or_sent(two):
    t = two.configure()
    bad = ["http://127.0.0.1:8713", "https://127.0.0.1:8712", "http://[::1]:8712", "http://127.0.0.2:8712",
           "http://localhost:8712", "https://other.example", "http://127.0.0.1:8712/elsewhere",
           "http://127.0.0.1:8712" + RPC + "?x=1", "http://127.0.0.1:8712/#x", "http://a@127.0.0.1:8712",
           "http://127.0.0.1:8712@other.example", "http://127.0.0.1:8712\\@other.example", "127.0.0.1:8712", "", None,
           "http://127.0.0.1:99999"]
    for i, u in enumerate(bad):
        with t.at("A"):
            out = t.PM.send(u, "message/send", t.raw(), delegation_id="dlg-none", data_class=G32.CLS,
                            client_key=f"u{i}", sender=G32._sender(t.M, t.transport()))
        assert out["ok"] is False and out["said"] == t.PM.UNLISTED, (u, out)
    # a peer on the list that is no mesh peer has no mesh URL either
    with t.at("A"):
        other = G32._peer(t.M, label="Plain", entities=(), port=8714)
        assert t.PM.peer_at("http://127.0.0.1:8714") is None and other["id"]
        # the listed URL, with or without the endpoint's own path, is the peer
        assert t.PM.peer_at(PLAIN) == t.PM.peer_at(PLAIN + "/") == t.PM.peer_at(PLAIN + RPC) == t.peer["A"]
    assert t.seen == [] and t.M["resolved"] == []


def test_fu2780_a_wrong_key_is_refused_the_instance_key_or_the_shared_key(two):
    t = two.configure()
    out, _ = t.call(rid=1)
    assert out["ok"] is True, out
    # another shared key at A: B's fixed 401
    with t.at("A"):
        t.PM.join(t.peer["A"], t.pub["B"], t.PM.new_psk())
    out, _ = t.call(rid=2)
    assert out["ok"] is False and out["status"] == 401, out
    with t.at("A"):
        t.PM.join(t.peer["A"], t.pub["B"], t.psk)
    out, _ = t.call(rid=3)
    assert out["ok"] is True, out
    # another instance key at A (one B does not list), the shared key right: 401
    with t.at("A"):
        old = t.PM.identity()
        new = t.PM.make_identity(rotate=True)
        assert new["key_id"] != old["key_id"]
    out, _ = t.call(rid=4)
    assert out["ok"] is False and out["status"] == 401, out
    # a signature by a stranger's key under A's listed key id, with the right shared key: 401
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ed25519
    from agentic_core.interop import peer_auth as PA
    pem = ed25519.Ed25519PrivateKey.generate().private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
    h = PA.sign(pem, old["key_id"], "POST", RPC, "", "127.0.0.1:8712", b"{}")
    base = PA.signature_base("POST", RPC, "", "127.0.0.1:8712", h["Content-Digest"], h["Signature-Input"][5:])
    h[t.PM.PSK_HEADER] = t.PM._mac(base64.b64decode(t.psk), base)
    with t.at("B"), pytest.raises(PA.PeerRefused) as e:
        PA.verify("POST", RPC, "", "127.0.0.1:8712", b"{}", h)
    assert e.value.status == 401 and e.value.text == PA.UNAUTHENTICATED
    # the shared key's mark is of ONE request: another request's mark, itself right, does not serve this one (whoever
    # holds the instance's key and has seen a mark, but not the shared key, sends nothing of their own)
    with t.at("A"):
        t.M["PE"]._mutate(t.peer["A"], lambda r: r.update(failures=[]) or dict(r))
        rec = t.M["PE"].peer(t.peer["A"])
        one, two_ = (t.PM.sign_outbound(rec, "POST", "/interop/v1/peer", "127.0.0.1:8712", b) for b in (b"{}", b"[]"))
    with t.at("B"):
        t.PM.join(t.peer["B"], new["public_key"], t.psk)
    t.sign("B")                                   # batch 3 landing: the new key is admitted once the Owner signs again
    with t.at("B"):
        with pytest.raises(PA.PeerRefused):
            PA.verify("POST", "/interop/v1/peer", "", "127.0.0.1:8712", b"[]",
                      {**two_, t.PM.PSK_HEADER: one[t.PM.PSK_HEADER]})
        assert PA.verify("POST", "/interop/v1/peer", "", "127.0.0.1:8712", b"[]", two_)["peer_id"] == t.peer["B"]
    # B lists the new key: it is taken, and the old one is revoked for good
    with t.at("B"):
        t.PM.join(t.peer["B"], new["public_key"], t.psk)
        with pytest.raises(t.M["PE"].Refused, match="was revoked"):
            t.PM.join(t.peer["B"], old["public_key"], t.psk)
    out, _ = t.call(rid=5)
    assert out["ok"] is True, out
    # what join refuses: this instance's own key, a weak key, a poor shared key, a peer with no URL, another's key
    with t.at("B"):
        mine = t.PM.identity()["public_key"]
        weak = "ed25519:" + base64.b64encode(b"\x01" + b"\0" * 31).decode()
        fresh = t.M["PE"].add("Third", "protocol_peer", ["A2A"], [], [], None)["id"]
        for pid, pub, psk in ((t.peer["B"], mine, t.psk), (t.peer["B"], weak, t.psk), (t.peer["B"], "x", t.psk),
                              (t.peer["B"], new["public_key"], base64.b64encode(b"a" * 32).decode()),
                              (t.peer["B"], new["public_key"], "short"), (fresh, new["public_key"], t.psk),
                              ("peer-x", new["public_key"], t.psk)):
            with pytest.raises((t.PM.Refused, t.M["PE"].Refused)):
                t.PM.join(pid, pub, psk)
        with pytest.raises(t.M["PE"].Refused, match="other instance's own"):
            t.M["PE"].issue_key(t.peer["B"], 30)


def _calls(tree):
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            f = n.func
            yield f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ""


def _discovers(src):
    """What in a module's code (its docstrings apart) is a discovery: an import or a call of one, a well-known path, a
    multicast or registry lookup."""
    tree = ast.parse(src)
    docs = {id(n.body[0].value) for n in ast.walk(tree)
            if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body
            and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
    out = []
    for n in ast.walk(tree):
        names = []
        if isinstance(n, ast.Import):
            names = [a.name for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            names = [(n.module or "") + "." + a.name for a in n.names]
        for m in names:
            if m.startswith("agentic_core.mesh") or any(w in m.lower() for w in ("discover", "zeroconf", "mdns", "bonjour",
                                                                                  "consul", "etcd")):
                out.append("imports " + m)
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs \
                and any(w in n.value.lower() for w in ("well-known", "agent-card.json", "agent.json", "224.0.0.",
                                                       "_tcp.local")):
            out.append("names " + n.value[:40])
    out += ["calls " + c for c in _calls(tree) if any(w in c.lower() for w in ("discover", "broadcast", "srv_lookup",
                                                                              "fetch_card", "resolve_peer"))]
    return out


def test_fu2780_no_discovery_call_exists(two):
    # the detector finds each kind
    for bad in ("from agentic_core.mesh.discovery.discovery import MeshDiscovery", "x.discover_peers('t')",
                "p = '/.well-known/agent-card.json'", "import zeroconf"):
        assert _discovers(bad), bad
    # nothing on the mesh's path discovers: the protocol package whole, and the one sender's module
    paths = sorted((ROOT / "agentic_core" / "interop").rglob("*.py")) + [ROOT / "agentic_core/science/egress.py"]
    assert {ROOT / f for f in FILES} <= set(paths)
    for f in paths:
        assert _discovers(f.read_text(encoding="utf-8")) == [], f
    # the old mesh package's simulated discovery is run by the status alone, and it is handed nothing of the mesh's
    users = [f.relative_to(ROOT).as_posix() for f in sorted((ROOT / "agentic_core").rglob("*.py"))
             if "mesh/discovery" not in f.as_posix()
             and "discover_peers" in set(_calls(ast.parse(f.read_text(encoding="utf-8", errors="replace"))))]
    assert users == ["agentic_core/api/mesh.py"], users
    # a peer's answer that names another instance lists nobody: what is configured is only what the Owner put there
    t = two.configure()
    with t.at("A"):
        before = [r["id"] for r in t.PM.configured()]
        t.M["PE"].record_metadata(t.peer["A"], "agent_card", '{"url": "http://127.0.0.1:8720", "peers": ["x"]}')
        assert [r["id"] for r in t.PM.configured()] == before and t.PM.peer_at("http://127.0.0.1:8720") is None
        assert [r for r in t.M["PE"].rows() if r["id"] == t.peer["A"]][0]["endpoint"]["port"] == 8712


def test_fu2780_the_mesh_status_stays_simulated_while_no_real_peer_is_configured(two):
    import asyncio
    from agentic_core.api import mesh
    t = two

    def status():
        with t.at("A"):
            return asyncio.run(mesh.mesh_status())

    def simulated(m):
        return (m["operational"] == {"value": False, "basis": mesh._SINGLE_INSTANCE_BASIS}
                and m["posture"] == "single instance; federation simulated" and m["discovery"]["simulated"] is True)
    assert simulated(status())
    t.switches()                                                     # the switches alone, no peer
    assert simulated(status())
    t.configure()                                                    # an instance on this machine's own loopback
    with t.at("A"):
        assert t.M["PE"].state_of(t.PM.configured()[0]) == "operational" and t.PM.real() == []
    assert simulated(status())
    # a real address, configured: simulated still with the switch off, or its health not answered lately
    with t.at("A"):
        t.M["PE"].set_endpoint(t.peer["A"], "https", "second.example", 443)
        assert len(t.PM.real()) == 1
    t.M["mp"].delenv("MESH_PRIVATE")
    assert simulated(status())
    t.M["mp"].setenv("MESH_PRIVATE", "true")
    with t.at("A"):
        t.M["PE"]._mutate(t.peer["A"], lambda r: r.update(health_at="2026-01-01T00:00:00Z") or dict(r))
    assert simulated(status())
    # only then, configured, on, operational: said, with the discovery still simulated
    with t.at("A"):
        t.M["PE"].record_health(t.peer["A"])
    m = status()
    assert m["operational"]["value"] is True and "simulated" in m["posture"] and m["discovery"]["simulated"] is True
    with t.at("A"):
        t.M["PE"].revoke(t.peer["A"])
    assert simulated(status())
    assert t.M["resolved"] == []


# ═══ FU-3034 (P17.39): the gate ═════════════════════════════════════════════════════════════════════════════════════

def test_fu3034_a_mesh_call_is_refused_while_the_switch_is_off_or_no_second_instance_is_configured(two):
    t = two
    from agentic_core.sandbox import contain

    def door():
        with t.at("A"):
            return t.PM.send(PLAIN, "message/send", t.raw(), delegation_id="dlg-none", data_class=G32.CLS,
                             client_key="g", sender=G32._sender(t.M, t.transport()))
    # off by default, and whatever else is on
    assert "MESH_PRIVATE" not in os.environ and door()["said"] == t.PM.OFF
    # the switch on, no second instance: refused still (listed only; listed with its URL and no key; a key, no URL)
    t.switches()
    assert door()["said"] == t.PM.NO_SECOND
    pid = t.list_other("A", "B")
    assert door()["said"] == t.PM.NO_SECOND
    with t.at("B"):
        pub = t.PM.make_identity()["public_key"]
    with t.at("A"):
        t.PM.make_identity()
        t.PM.join(pid, pub, t.PM.new_psk())
        assert t.PM.gate_refusal() is None
        t.M["PE"]._mutate(pid, lambda r: r.pop("endpoint") and dict(r))
        assert t.PM.gate_refusal() == t.PM.NO_SECOND
    # configured whole, the switch anything but exactly "true", or a contained process: off
    for v in ("", "false", "True", "TRUE", "1", "yes", "on", " true"):
        assert t.PM.switch_refusal({"MESH_PRIVATE": v}) == t.PM.OFF, v
    assert t.PM.switch_refusal({"MESH_PRIVATE": "true", contain.CONTAINED_MARKER: "1"}) == t.PM.CONTAINED
    assert t.seen == [] and t.M["resolved"] == []


def test_fu3034_the_gate_holds_at_admission_and_before_every_side_effect_in_both_directions(two):
    t = two.configure()
    # admitted while on, then the switch goes off: nothing is sent
    with t.at("A"):
        raw = t.raw()
        did = G32._root(t.M, t.peer["A"], t.M["CL"].digest(raw))
        op = {"protocol": "A2A", "operation": "message/send", "ingress": "outbound", "peer_id": t.peer["A"],
              "delegation_id": did, "data_class": G32.CLS, "payload_digest": t.M["CL"].digest(raw),
              "client_key": "gate", "entity": None, "cost": {"budget_pence": 0, "work_units": 1}}
        adm = t.M["AD"].admit(op)
        assert isinstance(adm, t.M["AD"].Admitted), adm
        t.M["mp"].delenv("MESH_PRIVATE")
        out = G32._sender(t.M, t.transport()).send(adm, "POST", RPC, raw)
        assert out["kind"] == "refused" and t.PM.OFF in out["said"] and t.seen == []
        # and the client called directly, past the mesh's own door, is refused by the one admission order
        raw2 = t.raw(rid=2)
        d2 = G32._root(t.M, t.peer["A"], t.M["CL"].digest(raw2))
        out = t.M["CL"].send(t.peer["A"], "message/send", raw2, delegation_id=d2, data_class=G32.CLS, client_key="g2",
                             sender=G32._sender(t.M, t.transport()), path=RPC)
        assert out["step"] == "peer_trust" and t.PM.OFF in out["said"] and t.seen == []
        # inbound: A's rightly signed request at B, whose mesh is off, is refused, the read-only call among them
        rec = t.M["PE"].peer(t.peer["A"])
        signed = {p: t.PM.sign_outbound(rec, "POST", p, "127.0.0.1:8712", b"{}") for p in ("/interop/v1/peer",)}
        signed[RPC] = t.PM.sign_outbound(rec, "POST", RPC, "127.0.0.1:8712", raw)
    from starlette.testclient import TestClient
    from agentic_core.interop import listener_app
    with t.at("B"):
        c = TestClient(listener_app.build_app(), base_url=PLAIN)
        for p, b in (("/interop/v1/peer", b"{}"), (RPC, raw)):
            r = c.post(p, content=b, headers={"A2A-Version": "1.0", "content-type": "application/json", **signed[p]})
            assert r.status_code == 403 and "peer_trust" in r.text, (p, r.status_code, r.text)
    assert t.tasks_at_b() == []


def _sets(src, name="MESH_PRIVATE"):
    """Where a module's code sets the switch: an assignment to environ[...], a setdefault, putenv, update or setenv."""
    tree = ast.parse(src)
    aliases = {name}
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant) and n.value.value == name:
            aliases |= {t.id for t in n.targets if isinstance(t, ast.Name)}

    def named(x):
        return (isinstance(x, ast.Constant) and x.value == name) or (isinstance(x, ast.Name) and x.id in aliases
                                                                    and x.id != name) \
            or (isinstance(x, ast.Attribute) and x.attr == "SWITCH" and "mesh" in ast.dump(x.value))
    out = []
    for n in ast.walk(tree):
        if isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
            for tg in (n.targets if isinstance(n, ast.Assign) else [n.target]):
                if isinstance(tg, ast.Subscript) and named(tg.slice):
                    out.append(n.lineno)
        if isinstance(n, ast.Call):
            f = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
            if f in ("setdefault", "putenv", "setenv", "__setitem__") and n.args and named(n.args[0]):
                out.append(n.lineno)
            if any(k.arg == name for k in n.keywords):
                out.append(n.lineno)
        if isinstance(n, ast.Dict) and any(k is not None and named(k) for k in n.keys):
            out.append(n.lineno)
    return out


def test_fu3034_nothing_switches_the_private_mesh_on(monkeypatch):
    for bad in ("import os\nos.environ['MESH_PRIVATE'] = 'true'", "os.environ.setdefault('MESH_PRIVATE', 'true')",
                "S = 'MESH_PRIVATE'\nos.environ[S] = 'true'", "os.environ[mesh_private.SWITCH] = 'true'",
                "env.update({'MESH_PRIVATE': 'true'})", "env.update(MESH_PRIVATE='true')", "os.putenv('MESH_PRIVATE', '1')"):
        assert _sets(bad), bad
    for base in ("agentic_core", "scripts"):
        for f in sorted((ROOT / base).rglob("*.py")):
            src = f.read_text(encoding="utf-8", errors="replace")
            if "MESH_PRIVATE" in src or "mesh_private" in src:
                assert _sets(src) == [], f
    # no tracked settings file names it on
    import re
    import subprocess
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
    on = re.compile(r"MESH_PRIVATE['\"]?\s*[:=]\s*['\"]?(true|1|yes|on)\b", re.I)
    conf = [f for f in files if f.endswith((".yml", ".yaml", ".env", ".toml", ".cfg", ".ini", ".sh", ".ps1", ".bat",
                                            "Dockerfile", ".json", ".service")) or "/.env" in "/" + f]
    assert len(conf) > 20
    for f in conf:
        p = ROOT / f
        if p.is_file() and not p.is_symlink():
            assert not on.search(p.read_text(encoding="utf-8", errors="replace")), f
    # protected (a change that names it is CRITICAL: a person's decision), and never handed to a contained process
    from agentic_core.api import change_control as CC
    from agentic_core.sandbox import contain
    prot = json.loads((ROOT / "docs" / "PROTECTED_PATHS.json").read_text(encoding="utf-8"))
    row = [s for s in prot["settings"] if s["name"] == "MESH_PRIVATE"]
    assert len(row) == 1 and "P17.39" in row[0]["why"]
    assert "MESH_PRIVATE" in CC.protected_register()[1]
    assert "MESH_PRIVATE" in contain.SWITCHES
    with pytest.raises(contain.Refused):
        contain.scrubbed_env(str(ROOT), {"MESH_PRIVATE": "true"})
    # P17.39 is the Owner's: its own row stays open, whatever this round built
    rows = {r["id"]: r for r in json.loads((ROOT / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    assert rows["FU-2806"]["status"] == "open"


# ═══ a revocation is durable ════════════════════════════════════════════════════════════════════════════════════════

def _ledger(t):
    return json.loads(t.grants.ledger_path().read_text(encoding="utf-8"))


def _put(t, rows):
    t.grants.ledger_path().write_text(json.dumps(rows), encoding="utf-8")


def _unrevoke(rows):
    """The edit the review found: every revocation mark taken out of the peers' own records."""
    for r in rows:
        if r.get("kind") == "protocol_peer":
            r["revoked_at"] = None
            r.pop("revoked_at") if r["id"].endswith("0") else None
            if r.get("state") == "revoked":
                r["state"] = "approved"
            for k in r.get("keys") or []:
                k["revoked_at"] = None
    return rows


def _signed_status(M, p):
    return G32._signed(G32._client(), p, "POST", "/interop/v1/peer", b"{}").status_code


def test_g94_a_revoked_peer_stays_revoked_when_the_peer_file_is_edited_back(two):
    t, M = two, two.M
    PE, PA = M["PE"], M["PA"]
    M["mp"].setenv("A2A_LISTEN", "true")
    for how in ("revoke", "retire", "older copy"):
        p = G32._peer(M, entities=(), label="Peer " + how, methods=("interop.peer",), trust=("interop.peer",))
        assert _signed_status(M, p) == 200
        before = _ledger(t)
        if how == "retire":
            PE.transition(p["id"], "revoked", by=G32.OWNER, why="retired")
        else:
            PE.revoke(p["id"])
        assert _signed_status(M, p) == 401
        _put(t, before if how == "older copy" else _unrevoke(_ledger(t)))
        rec = [r for r in _ledger(t) if r["id"] == p["id"]][0]
        assert not rec.get("revoked_at") and not rec["keys"][0]["revoked_at"], "the file was not edited back"
        # refused at every reader: the signature check, the list, the state, admission, sending
        PA._reset_rate()
        assert _signed_status(M, p) == 401, how
        assert PE.peer(p["id"]) is None and PE.key_lookup(p["key"]) is None
        shown = [r for r in PE.rows() if r["id"] == p["id"]][0]
        assert PE.state_of(shown) == "revoked" and PE.public_view(shown)["revoked_at"]
        assert PE.public_view(shown)["keys"][0]["revoked_at"]
        no = M["AD"].admit({"protocol": "INTEROP", "operation": "interop.peer", "ingress": "listener",
                            "peer_id": p["id"]})
        assert isinstance(no, M["AD"].Refused) and no.step == "principal"
        # and no writer takes it back: no key is issued, no review re-approves it, no endpoint is recorded
        with pytest.raises(PE.Refused):
            PE.issue_key(p["id"], 30)
        with pytest.raises(PE.Refused):
            PE.transition(p["id"], "approved", by=G32.OWNER, why="again")
        with pytest.raises(PE.Refused):
            PE.set_endpoint(p["id"], "http", "127.0.0.1", 8711)
        # the next write to that record puts the mark back in the file too
        PE.record_failure(p["id"])
        assert [r for r in _ledger(t) if r["id"] == p["id"]][0]["revoked_at"], how


def test_g94_a_revoked_key_stays_revoked_under_any_id_and_an_erasure_is_kept_too(two):
    t, M = two, two.M
    PE = M["PE"]
    p = G32._peer(M, entities=(), label="Peer A", methods=("interop.peer",), trust=("interop.peer",))
    q = G32._peer(M, entities=(), label="Peer B", methods=("interop.peer",), trust=("interop.peer",))
    k2, pem2 = PE.issue_key(p["id"], 30, rotate=True)                 # the rotation revokes the first key
    k3, pem3 = PE.issue_key(p["id"], 30)
    import owner_key_helper                       # batch 3 landing (G84, FU-2924), CHANGED ON PURPOSE: keys issued,
    owner_key_helper.sign_peer(p["id"])           # so the Owner signs p's admission again (G32._peer pinned the key)
    PE.revoke_key(p["id"], k3["key_id"])
    rows = _unrevoke(_ledger(t))
    # the revoked key pasted back under another peer and another key id, too
    a, b = ([r for r in rows if r["id"] == x["id"]][0] for x in (p, q))
    b["keys"].append(dict(a["keys"][0], key_id="key-" + "0" * 16))
    _put(t, rows)
    #  ... and even with q's edited admission signed again by the Owner (so G84's signature is not what refuses it), the
    #  pasted key reads as revoked: the revocation record refuses it
    owner_key_helper.sign_peer(q["id"])
    assert PE.key_lookup(p["key"]) is None and PE.key_lookup(k3["key_id"]) is None
    assert PE.key_lookup("key-" + "0" * 16) is None
    assert PE.key_lookup(k2["key_id"]) is not None and PE.key_lookup(q["key"]) is not None      # the others stand
    # an erasure's revocation: the listing account's peers
    rows = _ledger(t)
    [r for r in rows if r["id"] == q["id"]][0]["account_id"] = "acct-g94"
    _put(t, rows)
    assert t.grants.erase_person("acct-g94") == 1
    _put(t, _unrevoke(_ledger(t)))
    assert PE.peer(q["id"]) is None and PE.key_lookup(q["key"]) is None
    # a key pasted onto a revoked peer's own record, one never listed before, reads as revoked with it
    rows = _ledger(t)
    [r for r in rows if r["id"] == q["id"]][0]["keys"].append(
        {"key_id": "key-" + "1" * 16, "public_key": "ed25519:" + base64.b64encode(os.urandom(32)).decode(),
         "made_at": "2026-12-24T00:00:00Z", "expires_at": "2099-01-01T00:00:00Z", "revoked_at": None})
    _put(t, rows)
    assert PE.key_lookup("key-" + "1" * 16) is None
    assert all(k["revoked_at"] for r in PE.rows() if r["id"] == q["id"] for k in r["keys"])
    # the record names ids, digests and instants only
    txt = t.RV.store_path().read_text(encoding="utf-8")
    assert "acct-g94" not in txt and "Peer" not in txt and "ed25519" not in txt and "127.0.0.1" not in txt


def test_g94_the_record_is_append_only_written_first_and_fails_closed(two):
    t, M = two, two.M
    PE, RV = M["PE"], t.RV
    from agentic_core import config
    p = G32._peer(M, entities=(), label="Peer A")
    q = G32._peer(M, entities=(), label="Peer B")
    # written BEFORE the ledger: the ledger's write failing leaves the peer refused
    real = config.atomic_write_json

    def boom(path, *a, **k):
        if pathlib.Path(path).name == "grants.json":
            raise OSError("no")
        return real(path, *a, **k)
    M["mp"].setattr(config, "atomic_write_json", boom)
    with pytest.raises(OSError):
        PE.revoke(p["id"])
    M["mp"].setattr(config, "atomic_write_json", real)
    assert not [r for r in _ledger(t) if r["id"] == p["id"]][0]["revoked_at"] and PE.peer(p["id"]) is None
    # appended only: the earlier bytes are the later file's beginning
    path = RV.store_path()
    one = path.read_bytes()
    r = G32._peer(M, entities=(), label="Peer C")
    PE.revoke(r["id"])
    two_ = path.read_bytes()
    assert two_.startswith(one) and len(two_) > len(one)
    if os.name == "posix":
        assert path.stat().st_mode & 0o077 == 0
    # not whole: a line changed, one taken out of the middle, re-ordered, an unfinished end, not JSON, a folder
    lines = two_.split(b"\n")[:-1]
    assert len(lines) >= 4
    broken = [two_.replace(p["id"].encode(), q["id"].encode()), b"\n".join(lines[:1] + lines[2:]) + b"\n",
              b"\n".join([lines[1], lines[0]] + lines[2:]) + b"\n", two_[:-1], two_ + b"{}\n", two_ + b"\n",
              b"\n".join(lines[1:]) + b"\n", b""]
    assert PE.peer(q["id"]) is not None
    for i, b in enumerate(broken):
        path.write_bytes(b)
        assert PE.peer(q["id"]) is None and PE.key_lookup(q["key"]) is None, i
        #  CHANGED ON PURPOSE (G99's fix run, the coordinator's request): this read "a revocation is refused while the
        #  record is damaged". Now any other change is refused as before, and a revocation is made (in the ledger);
        #  the damaged record is still never written over
        led = _ledger(t)
        for other in (lambda: PE.record_health(q["id"]), lambda: PE.issue_key(q["id"], 30)):
            with pytest.raises(config.StoreUnavailable):
                other()
        assert _ledger(t) == led
        PE.revoke(q["id"])
        assert [r for r in _ledger(t) if r["id"] == q["id"]][0]["revoked_at"], i
        assert path.read_bytes() == b, "a record that is not whole was written over"
        _put(t, led)
    path.unlink()
    path.mkdir()
    assert PE.peer(q["id"]) is None
    path.rmdir()
    # the record gone, the ledger's own marks still refuse, and the next write records them again
    assert PE.peer(r["id"]) is None
    #  CHANGED ON PURPOSE (G149, FU-3074): a record taken away while the platform runs is a rollback, so nothing is
    #  written on it until the platform is started again (its memory of the record emptied here)
    with pytest.raises(config.StoreUnavailable):
        PE.record_health(q["id"])
    from agentic_core.interop import witness
    M["mp"].setattr(witness, "_SEEN", {})
    PE.record_health(q["id"])
    assert r["id"] in RV.marks().peers
    # no restore puts an older copy back, and nothing in the module cuts, replaces or removes it
    from agentic_core.ops import snapshots
    assert "interop/peer_revocations.jsonl" in snapshots.NEVER_RESTORED
    src = (ROOT / FILES[1]).read_text(encoding="utf-8")
    assert not {"unlink", "remove", "replace", "truncate", "ftruncate", "rename", "write_text", "write_bytes",
                "atomic_write_json", "rmtree"} & set(_calls(ast.parse(src)))
    assert "O_APPEND" in src and "O_TRUNC" not in src


def test_g94_a_mesh_peer_revoked_and_put_back_is_sent_nothing_and_answered_nothing(two):
    t = two.configure()
    out, _ = t.call(rid=1)
    assert out["ok"] is True, out
    with t.at("B"):
        before = _ledger(t)
        t.M["PE"].revoke(t.peer["B"])
        _put(t, before)
    out, _ = t.call(rid=2)
    assert out["ok"] is False and out["status"] == 401, out
    with t.at("A"):
        before = _ledger(t)
        t.M["PE"].revoke(t.peer["A"])
        _put(t, before)
        n = len(t.seen)
        out = t.PM.send(PLAIN, "message/send", t.raw(), delegation_id="dlg-none", data_class=G32.CLS, client_key="z",
                        sender=G32._sender(t.M, t.transport()))
        assert out["said"] == t.PM.NO_SECOND and len(t.seen) == n


# ═══ the Owner's terminal, and the registers ════════════════════════════════════════════════════════════════════════

def test_g94_the_mesh_is_configured_at_the_terminal_only_and_no_key_is_shown_or_kept_open(two, capsys):
    t = two
    from agentic_core.interop import __main__ as MM
    #  PR 499: refused where the Owner's terminal check refuses (it is tested on its own with its inputs given); a CI
    #  worker may pass the real check, so the refusal is given here rather than read from the machine
    t.M["mp"].setattr(MM, "_refusal", lambda: "interop: refused: a grant is made at a terminal")
    assert MM.main(["mesh", "identity", "--make"]) == 2 and not t.PM.key_path().exists()      # no terminal here
    t.M["mp"].setattr(MM, "_refusal", lambda: None)
    typed = {"v": "no"}
    t.M["mp"].setattr("builtins.input", lambda prompt="": typed["v"])
    with t.at("A"):
        assert MM.main(["mesh", "identity"]) == 2                                             # none yet, none made
        assert MM.main(["mesh", "identity", "--make"]) == 2 and not t.PM.key_path().exists()  # the phrase not typed
        typed["v"] = "make this instance's key"
        assert MM.main(["mesh", "identity", "--make"]) == 0
        assert MM.main(["mesh", "identity", "--make"]) == 2                                   # never made twice
        seed = t.PM.key_path().read_bytes()
        if os.name == "posix":
            assert t.PM.key_path().stat().st_mode & 0o777 == 0o600
        said = capsys.readouterr().out
        assert t.PM.identity()["public_key"] in said
    with t.at("B"):
        pub = t.PM.make_identity()["public_key"]
    pid = t.list_other("A", "B")
    with t.at("A"):
        typed["v"] = f"join {pid}"
        assert MM.main(["mesh", "join", pid, pub, "--make-psk"]) == 0
        out = capsys.readouterr().out
        psk = out.strip().split("\n")[-1]
        raw = base64.b64decode(psk, validate=True)
        assert len(raw) == 32 and out.count(psk) == 1
        # the other way: asked for, never an argument
        import getpass
        asked = []
        t.M["mp"].setattr(getpass, "getpass", lambda prompt="": asked.append(prompt) or psk)
        assert MM.main(["mesh", "join", pid, pub]) == 0 and len(asked) == 1
        assert psk not in capsys.readouterr().out
        assert MM.main(["peers", "list"]) == 0
        shown = capsys.readouterr().out
        assert pid in shown and "sealed" not in shown and "ed25519:" not in shown
        # neither secret is in any file but the instance's key file; every key file is one a snapshot omits
        from agentic_core.ops import snapshots
        for f in (t.M["tmp"] / "A").rglob("*"):
            if f.is_file():
                d = f.read_bytes()
                assert raw not in d and psk.encode() not in d, f
                if seed in d or base64.b64encode(seed) in d:
                    assert f == t.PM.key_path() and snapshots.CREDENTIAL.search(f.name), f
        # configuring switched nothing on
        assert "MESH_PRIVATE" not in os.environ and t.PM.gate_refusal() == t.PM.OFF
    # the writers are the terminal's alone
    writers = {"join", "make_identity", "set_mesh", "seal_psk"}
    for f in sorted((ROOT / "agentic_core").rglob("*.py")):
        rel = f.relative_to(ROOT).as_posix()
        src = f.read_text(encoding="utf-8", errors="replace")
        if rel in ("agentic_core/interop/__main__.py",) + FILES or "mesh_private" not in src and "set_mesh" not in src:
            continue
        used = {n.attr for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Attribute)
                and isinstance(n.value, ast.Name) and n.value.id in ("mesh_private", "_mesh", "peers", "_peers")}
        assert not used & writers, (rel, used & writers)


def test_g94_the_one_sender_alone_signs_and_the_registers_name_the_round():
    signers, outward = [], []
    for f in sorted((ROOT / "agentic_core").rglob("*.py")):
        src = f.read_text(encoding="utf-8", errors="replace")
        rel = f.relative_to(ROOT).as_posix()
        if "sign_outbound(" in src and rel != FILES[0]:
            outward.append(rel)
        if "peer_auth.sign(" in src or "peer_auth import sign" in src:
            signers.append(rel)
    assert outward == ["agentic_core/science/egress.py"] and signers == [FILES[0]], (outward, signers)
    from agentic_core.interop import versions
    row = versions.rows()["A2A"]
    assert set(FILES) <= set(row["our_modules"]) and "MESH_PRIVATE" in row["activation_item"]
    ret = json.loads((ROOT / "docs" / "RETENTION_REGISTER.json").read_text(encoding="utf-8"))
    txt = json.dumps(ret)
    assert "interop/peer_revocations.jsonl" in txt and "keys/mesh_instance.key" in txt
    att = json.loads((ROOT / "docs" / "ATTACK_CENSUS.json").read_text(encoding="utf-8"))
    driven = json.dumps(att)
    for g in ("test_fu2780_", "test_fu2876_", "test_fu3034_", "test_g94_"):
        assert g in driven, g
