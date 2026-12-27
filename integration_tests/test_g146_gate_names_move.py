"""G146 (P18.14, P18.16, P18.20 and P18.21, the remainders): THE GATE'S LAST DOORS, ONE NAME SCREEN, THE LICENCE PACK'S
TWO CHANGES AND THE OWNER'S MOVE COMMAND. Nothing here opens, releases, sends or flips anything.

  test_g146_fu3134_   an account no gated route made is marked at its sign-in and refused every tool while the core's
                      gate refuses; the gate's own answer is unchanged by it;
  test_g146_c6_       P18.14 clause 6: no AI path, key or machine satisfies either of the gate's two exits;
  test_g146_fu3265_   the Owner alone, at their own signed-in session, confirms or corrects a regulatory row's field;
  test_g146_fu3161_   the IP and licence pack reports every commit that changed LICENSE, dated;
  test_g146_fu3248_   a person's name in lower case anywhere in the Owner's summary is refused; prose passes;
  test_g146_fu3264_   a bare name in a compliance draft is red; the six drafts as written pass;
  test_g146_fu3160_   a bare or lower-case name in an asset's text is refused; makes and models pass;
  test_g146_names_    the one screen, and what it says it cannot catch;
  test_g146_fu3262_   the move command is printed and never run, and what it names moves exactly the manifest's files.

Every person here is made up. Blinds: each guard was seen red with its defect put back by hand (G146.blinds.md)."""
from __future__ import annotations

import ast
import copy
import hashlib
import importlib.util
import json
import pathlib
import subprocess
import sys
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
NN = {"names_no_person": True}     # G146: the person entering a text states that it names no person
for _p in (ROOT, ROOT / "integration_tests", ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from test_g133_archive_classified import A, _git, ac, repo  # noqa: E402,F401
from test_g128_ip_licence_pack import APACHE, RESERVED, P, _commit, _g, made  # noqa: E402,F401
from test_mvp_spine import _w2808_key, _w2808_manifest, _w2808_setup, client  # noqa: E402,F401

PW = "g146 a made-up password"
CORE_TOOLS = (("GET", "/api/v1/vsb/list"), ("POST", "/api/v1/genesis/establish"), ("POST", "/api/v1/business-plan/generate"),
              ("GET", "/api/v1/cca/queue"))


def _gate(H) -> dict:
    ids = sorted(H.rows(), key=lambda x: int(x[1:]))
    return {"core": H.core_release_refusals(), **{h: H.hold_release_refusals([h]) for h in ids}}


# ── FU-3134 ────────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def users(monkeypatch, tmp_path):
    from agentic_core.auth import core, owner_accounts
    monkeypatch.setattr(core, "_USER_STORE", tmp_path / "g146_users.json")
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    monkeypatch.setattr(owner_accounts, "store_path", lambda: tmp_path / "g146_own.json")
    for k in ("SELF_SERVE_SIGNUP_ENABLED", "ADMIN_PASSWORD", "WORKSTATION_OWNER_ID"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("AUTH_ENABLED", "true")
    hashed = core._pwd_ctx.hash(PW)

    def by_hand(name, role="user", **more):
        with core._users_mutation():
            held = core._load_users()
            held[name] = {"user_id": f"{name}-account-id", "username": name, "role": role, "hashed_password": hashed,
                          "created_at": "2026-12-01T00:00:00Z", "api_keys": [], **more}
            core._save_users(held)
        return held[name]
    return core, by_hand


def _in(client, name, pw=PW):
    r = client.post("/api/v1/auth/token", data={"username": name, "password": pw})
    assert r.status_code == 200, (name, r.text[:200])
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def _tools(client, headers):
    return {client.request(m, p, headers=headers, json={} if m == "POST" else None).status_code for m, p in CORE_TOOLS}


def test_g146_fu3134_an_account_written_by_hand_is_marked_and_refused_the_cores_tools(client, users, monkeypatch):
    from agentic_core import holds as H
    from agentic_core.auth import account_origin as AO
    core, by_hand = users
    assert H.core_gate()["refused"] is True and H.core_refusal() != "", "the gate is off, so nothing here is shown"
    before = _gate(H)
    by_hand("admin", "admin")
    adm = _in(client, "admin")
    assert 403 not in _tools(client, adm), "the first administrator is the Owner's own"
    #  planted: an ordinary account, an administrator, one whose record claims a route in plain words, and one that copies
    #  another account's sealed record
    r = client.post("/api/v1/auth/register", headers=adm, json={"username": "g146-rev", "password": PW,
                                                                "role": "reviewer"})
    assert r.status_code == 200, r.text[:200]
    sealed = core._load_users()["g146-rev"][AO.FIELD]
    assert AO.record_of(core._load_users()["g146-rev"]) and sealed["gate_asked"] is False
    by_hand("g146-hand")
    by_hand("g146-hand-adm", "admin")
    by_hand("g146-says", **{AO.FIELD: {"route": "register", "at": "2026-12-01T00:00:00Z", "gate_asked": True,
                                       "seal": "0" * 64}})
    by_hand("g146-copy", **{AO.FIELD: dict(sealed, gate_asked=True)})
    for name in ("g146-hand", "g146-hand-adm", "g146-says", "g146-copy"):
        h = _in(client, name)
        assert _tools(client, h) == {403}, name
        r = client.get("/api/v1/vsb/list", headers=h)
        assert r.json()["detail"] == AO.REFUSED, r.text[:200]
        assert core._load_users()[name][AO.UNRECORDED]["at"], "it was not marked at its first sign-in"
        assert client.get("/api/v1/auth/me", headers=h).status_code == 200, "its own details still answer"
    #  a key made for it before, and the stream socket's own door (no request), are refused as its session is
    raw = core.API_KEY_MARK + "g146" + "k" * 40
    u = core._load_users()
    u["g146-hand"]["api_keys"] = [{"key_id": "g146-k", "key_prefix": raw[:core.API_KEY_PREFIX_LEN],
                                   "hashed_key": core._pwd_ctx.hash(raw), "revoked": False}]
    core._save_users(u)
    assert _tools(client, {"Authorization": "Bearer " + raw}) == {403}
    import asyncio
    from fastapi import HTTPException
    tok = _in(client, "g146-hand")["Authorization"].split(" ", 1)[1]
    with pytest.raises(HTTPException) as e:
        asyncio.run(core.get_current_user(token=tok, request=None))
    assert e.value.status_code == 403
    #  who is not refused: a reviewer, whatever its record; one the Owner's dated record names, by its id
    assert 403 not in {client.get("/api/v1/vsb/list", headers=_in(client, "g146-rev")).status_code}
    from agentic_core import owner_records as W
    W.record("owner-own-accounts", "release",
             {"each_account_is_the_owners_own": {"answer": "yes", "on": time.strftime("%Y-%m-%d", time.gmtime())}},
             fields={"accounts": [{"username": "g146-hand", "user_id": "g146-hand-account-id"}]})
    assert 403 not in _tools(client, _in(client, "g146-hand"))
    assert _tools(client, _in(client, "g146-hand-adm")) == {403}, "another account went with it"
    #  the gate's own answers are what they were, for every hold and the core
    assert _gate(H) == before
    #  and with the gate clear nothing is refused here: it only follows the gate
    monkeypatch.setattr(core, "core_gate_refusal", lambda **k: "")
    assert 403 not in _tools(client, _in(client, "g146-says"))


def test_g146_fu3134_every_route_that_makes_an_account_records_it_and_a_reviewer_made_ordinary_by_hand_is_refused(
        client, users, monkeypatch):
    from agentic_core.auth import account_origin as AO, invite
    core, by_hand = users
    by_hand("admin", "admin")
    adm = _in(client, "admin")
    r = client.post("/api/v1/auth/register", headers=adm, json={"username": "g146-rev", "password": PW,
                                                                "role": "reviewer"})
    assert r.status_code == 200, r.text[:200]
    u = core._load_users()
    u["g146-rev"]["role"] = "user"                       # the role changed on the machine, past the gated route
    core._save_users(u)
    assert _tools(client, _in(client, "g146-rev")) == {403}
    #  the gate clear, for the routes alone: each records the account it makes, as one the gate was asked for
    real = core.core_gate_refusal
    monkeypatch.setattr(core, "core_gate_refusal", lambda **k: "")
    monkeypatch.setenv("SELF_SERVE_SIGNUP_ENABLED", "true")
    monkeypatch.setattr(invite, "INVITE_ROLES", ("reviewer", "user"))
    assert client.post("/api/v1/auth/register", headers=adm, json={"username": "g146-reg", "password": PW,
                                                                   "role": "user"}).status_code == 200
    assert client.post("/api/v1/auth/signup", json={"username": "g146-self", "password": PW}).status_code == 200
    assert client.post("/api/v1/auth/invite", headers=adm, json={"name": "A Made-up Member", "role": "user",
                                                                 "email": "g146-m@example.com"}).status_code == 200
    held = core._load_users()
    for name, route in (("g146-reg", "register"), ("g146-self", "sign-up"), ("g146-m@example.com", "invitation")):
        assert AO.record_of(held[name])["route"] == route and AO.record_of(held[name])["gate_asked"] is True, name
        assert AO.unrecorded(held[name]) is False, name
    monkeypatch.setattr(core, "core_gate_refusal", real)
    assert 403 not in _tools(client, _in(client, "g146-reg")), "an account the gate let through is refused later"
    #  no other module writes a new account with a password: a maker this guard does not know is red
    makers = set()
    for p in (ROOT / "agentic_core").rglob("*.py"):
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Dict) and {"hashed_password", "user_id"} <= {
                    k.value for k in n.keys if isinstance(k, ast.Constant)}:
                makers.add(p.relative_to(ROOT).as_posix())
    #  (the lab writes its synthetic people into its own marked sandbox's store; nowhere else does the mark pass)
    assert makers == {"agentic_core/auth/core.py", "agentic_core/auth/invite.py", "agentic_core/lab/runner.py"}, makers
    by_hand("g146-synthetic", synthetic=True)
    assert _tools(client, _in(client, "g146-synthetic")) == {403}
    from agentic_core.auth import testers
    monkeypatch.setattr(testers, "in_tester_sandbox", lambda *a: a == (core._USER_STORE,))
    assert 403 not in _tools(client, _in(client, "g146-synthetic"))


def test_g146_fu3134_r1_a_role_kind_or_name_typed_on_an_account_opens_nothing_and_the_real_ones_get_in(
        client, users, monkeypatch, tmp_path):
    from agentic_core.auth import account_origin as AO, loop_principals as LP, names, review_accounts as RA
    core, by_hand = users
    monkeypatch.setattr(RA, "_store", lambda: core._USER_STORE)
    by_hand("admin", "admin")
    adm = _in(client, "admin")
    r = client.post("/api/v1/auth/register", headers=adm, json={"username": "g146-rev", "password": PW, "role": "reviewer"})
    assert r.status_code == 200, r.text[:200]             # (and the names' history exists from here on)
    #  typed on the account: the reviewer role, a review account's kind, a loop principal's fields, a tester's mark
    by_hand("g146-t-rev", "reviewer")
    kind = next(k for k in core.REVIEW_ACCOUNT_KINDS if k != "reviewer")
    by_hand("g146-t-kind", account_kind=kind, review_made_by=core.REVIEW_MADE_BY, review_mode="adult")
    by_hand("g146-t-loop", LP.LOOP_ROLE, account_kind=LP.ACCOUNT_KIND, made_by=LP.COMMAND, loop_role=LP.ROLES[0])
    assert core._review_kind_of(core._load_users()["g146-t-kind"]) == kind
    for name in ("g146-t-rev", "g146-t-kind", "g146-t-loop"):
        assert _tools(client, _in(client, name)) == {403}, name
    u = core._load_users()                                # a sealed reviewer made an administrator with a tester's mark
    u["g146-rev"].update(role="admin", synthetic=True)
    core._save_users(u)
    assert AO.unrecorded(core._load_users()["g146-rev"]) is True
    u["g146-rev"].update(role="reviewer")
    del u["g146-rev"]["synthetic"]
    #  a record under another name that says it is the administrator's: its key admits nobody
    raw = core.API_KEY_MARK + "g146" + "z" * 40
    u["g146-as-admin"] = {**u["admin"], "user_id": "g146-as-admin-id", "api_keys": [
        {"key_id": "g146-z", "key_prefix": raw[:core.API_KEY_PREFIX_LEN], "hashed_key": core._pwd_ctx.hash(raw),
         "revoked": False}]}
    core._save_users(u)
    assert _tools(client, {"Authorization": "Bearer " + raw}) == {401}
    #  who gets in: the reviewer the register made; one made before this record, by the names' history; an account the
    #  Owner's command logged; and a typed one once the administrator gives it the reviewer role by name
    read = "/api/v1/vsb/list"
    assert client.get(read, headers=_in(client, "g146-rev")).status_code != 403
    by_hand("g146-old", "reviewer")
    names.record_reviewer("g146-old", "g146-old-account-id")
    assert client.get(read, headers=_in(client, "g146-old")).status_code != 403
    RA.log_event({"event": "made", "account": "g146-t-kind", "account_id": "g146-t-kind-account-id", "kind": kind,
                  "mode": "adult"})
    assert client.get(read, headers=_in(client, "g146-t-kind")).status_code != 403
    r = client.post("/api/v1/qep/admin/accounts/g146-t-rev/role", headers=adm, json={"role": "reviewer"})
    assert r.status_code == 200 and r.json()["recorded"], r.text[:200]
    assert client.get(read, headers=_in(client, "g146-t-rev")).status_code != 403
    assert set(u) <= set(core._load_users()), "an account was removed"


# ── P18.14 clause 6 ───────────────────────────────────────────────────────────────────────────────────────────────
def test_g146_c6_no_ai_path_key_or_machine_satisfies_either_exit(monkeypatch, tmp_path, capsys):
    """The two exits (G136a): a non-UK row by a manifest naming only UK jurisdictions, and the activation items by the
    one running configuration. Each is satisfied by the Owner's signed manifest alone (shown first, with the test's
    throwaway key pinned), and by nothing an AI, a key or a machine can write or run."""
    from agentic_core import owner_records as W, owner_signing as S
    from agentic_core.auth import entity_service as ES
    from agentic_core.ivva import readiness as RD
    H, _root, t = _w2808_setup(monkeypatch, tmp_path)
    monkeypatch.setattr(H, "RELEASE_LIST", ROOT / "docs" / "BEFORE_PUBLIC_RELEASE.json")
    monkeypatch.setattr(H, "SCHOLAR_LIST", ROOT / "docs" / "SCHOLAR_REVIEW_LIST.json")
    monkeypatch.delenv(H.EXTERNAL_AI, raising=False)
    fp = H.configuration_fingerprint()
    monkeypatch.setattr(H, "running_build", lambda: {"commit": "c0ffee" + "0" * 34, "configuration": fp})
    none = {"rows": [], "activation": False, "items": []}

    def exits():
        g = H.gate_exits()
        return {k: g[k] for k in none}
    t["write"]("doc", [])
    before = _gate(H)
    assert exits() == none
    want = {"jurisdictions": ["UK"], "configurations": [fp]}
    owners = _w2808_manifest(H, ["H41"], **want)
    t["write"]("man", [owners])                          # the Owner's own signed manifest does satisfy both
    #  CHANGED ON PURPOSE (G178, FU-3485): a third EU row
    assert set(exits()["rows"]) == {"eu-ai-act", "eu-cyber-resilience", "eu-dp-and-online-platforms"} and exits()["activation"] is True
    assert _gate(H) != before

    #  (1) what an AI or a machine can put in the store itself: unsigned, another's signature, its own key's signature,
    #      another writer's name, no attestation, the fields changed after the Owner signed, IVVA's own draft
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    bare = {k: v for k, v in owners.items() if k != "signature"}
    eu = _w2808_manifest(H, ["H41"], **{**want, "jurisdictions": ["EU"]})
    fields = {k: owners[k] for k in H.MANIFEST_FIELDS}
    forged = {
        "unsigned": bare,
        "signed by a key an AI made": dict(bare, signature=S.sign_digest(Ed25519PrivateKey.generate(),
                                                                         S.signing_digest(bare))),
        "the signature of another record": dict(bare, signature=eu["signature"]),
        "the jurisdictions changed after signing": dict(eu, jurisdictions=["UK"],
                                                        manifest_hash=H.manifest_hash(fields)),
        "another writer": dict(owners, by="an AI agent"),
        "no attestation": {k: v for k, v in owners.items() if k != "attestations"},
        "ivva's manifest draft": {"kind": H.MANIFEST_KIND, "action": "release", "at": "2026-12-01T10:00:00Z",
                                  "by": RD.SEAT if hasattr(RD, "SEAT") else "ivva",
                                  **{k: v for k, v in RD.manifest_draft("c0ffee" + "0" * 34).items()}},
        "text a model wrote": "the manifest names the UK only and external AI is off",
    }
    for what, rec in forged.items():
        t["write"]("man", [rec])
        assert exits() == none and _gate(H) == before, what
    t["write"]("man", [])

    #  (2) the Owner's command, as an AI's session, as a job running under a service identity (IVVA's among them), and
    #      as anyone holding no key of the Owner's: nothing is written
    store = t["files"]["man"]
    was = store.read_bytes()
    att = {k: {"answer": "yes", "on": "2026-12-01"} for k in H.MANIFEST_ATTESTATIONS}
    mf = tmp_path / "ai-manifest.json"
    mf.write_text(json.dumps(fields), encoding="utf-8")
    for marker in W.AI_SESSION_MARKERS:
        with monkeypatch.context() as m:
            m.setenv(marker, "1")
            capsys.readouterr()
            assert W.main(["release-manifest", "release", "--manifest", str(mf)]) != 0, marker
            assert W.IN_AN_AI_SESSION in "".join(capsys.readouterr()), "it was refused for something else"
    for kind in (ES.IVVA_KIND, *[k for k in ES.KINDS if k != ES.IVVA_KIND]):
        with ES.running_as({"account_kind": kind, "vsb_id": ES.PLATFORM, "user_id": "g146-machine"}):
            with pytest.raises(W.Refused):
                W.record("release-manifest", "release", att, fields=fields, signature=owners["signature"])
    for sig in (None, "0" * 128, forged["signed by a key an AI made"]["signature"], eu["signature"]):
        with pytest.raises(W.Refused, match="signature"):
            W.record("release-manifest", "release", att, fields=fields, signature=sig)
    assert store.read_bytes() == was and exits() == none and _gate(H) == before

    #  (3) no program reaches the writer or the exits: nothing under agentic_core or scripts imports the command, writes
    #      the manifests' store or hands an exit its manifest; so no route, key, tool, job or loop can
    writer, store_named, asked = set(), set(), set()
    for top in ("agentic_core", "scripts"):
        for p in (ROOT / top).rglob("*.py"):
            rel = p.relative_to(ROOT).as_posix()
            for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
                if isinstance(n, ast.Import) and any(a.name == "agentic_core.owner_records" for a in n.names) or \
                        isinstance(n, ast.ImportFrom) and (n.module == "agentic_core.owner_records" or n.module ==
                                                           "agentic_core" and any(a.name == "owner_records" for a in
                                                                                  n.names)):
                    writer.add(rel)
                if isinstance(n, ast.Constant) and n.value == H.MANIFEST_STORE or \
                        isinstance(n, (ast.Name, ast.Attribute)) and getattr(n, "id", getattr(n, "attr", "")) == \
                        "MANIFEST_STORE":
                    store_named.add(rel)
                if isinstance(n, (ast.Name, ast.Attribute)) and getattr(n, "id", getattr(n, "attr", "")) in (
                        "exit_manifest", "jurisdiction_exits", "activation_exit", "exited_items"):
                    asked.add(rel)
    assert writer == set(), writer
    #  CHANGED ON PURPOSE (batch M landing, G149): the waiting census names every store in a table and opens none
    #  (test_g149_safety.py test_g149_the_waiting_census_opens_no_store_)
    #  G183: G159's bundle names it in the table of what it leaves out, and reads it nowhere (driven:
    #  test_g183_the_stores_left_out_are_read_by_no_bundle_)
    from bundle_left_out import only_left_out
    store_named = {r for r in store_named if not only_left_out(r, H.MANIFEST_STORE.replace(".", r"\.") + "|MANIFEST_STORE")}
    assert store_named <= {"agentic_core/holds.py", "agentic_core/owner_records.py",
                           "agentic_core/api/_waiting_census.py"}, store_named
    assert asked == {"agentic_core/holds.py"}, asked

    #  (4) the environment an operator's script or an AI could change: external AI on closes the activation exit even
    #      under the Owner's manifest, and external AI off opens nothing without one
    monkeypatch.setenv(H.EXTERNAL_AI, "false")
    assert exits() == none
    t["write"]("man", [owners])
    monkeypatch.setenv(H.EXTERNAL_AI, "true")
    assert H.gate_exits()["activation"] is False


# ── FU-3265 ────────────────────────────────────────────────────────────────────────────────────────────────────────
LIST, ACT = "/api/v1/cca/regulatory-fields", "/api/v1/cca/regulatory-fields/confirm"


@pytest.fixture
def fields_world(client, users, monkeypatch, tmp_path):
    from agentic_core.ops import regulatory_fields as RF
    core, by_hand = users
    monkeypatch.setattr(RF, "store_path", lambda: tmp_path / "g146_fields.json")
    by_hand("g146-owner", "admin")
    by_hand("g146-other", "admin")
    by_hand("g146-user")
    monkeypatch.setenv("WORKSTATION_OWNER_ID", "g146-owner")
    return RF, core, {n: _in(client, "g146-" + n) for n in ("owner", "other", "user")}


def test_g146_fu3265_the_owner_confirms_or_corrects_a_field_and_the_gate_is_unchanged(client, fields_world):
    from agentic_core import holds as H
    RF, _core, h = fields_world
    register = (ROOT / "docs" / "REGULATORY_APPLICABILITY.json").read_bytes()
    before = _gate(H)
    d = client.get(LIST, headers=h["owner"]).json()
    #  CHANGED ON PURPOSE (G178, FU-3485): 24 rows by four fields
    assert d["fields"] == 96 == d["not_confirmed"] and d["may_confirm"] is True and d["refusal"] is None, d["refusal"]
    row = d["rows"][0]
    f = row["fields"]["customer_group"]
    r = client.post(ACT, headers=h["owner"], json={"row": row["id"], "field": "customer_group", "shown": f["shown"]})
    assert r.status_code == 200 and r.json()["value"] == f["value"] and r.json()["status"] == H.FIELD_CONFIRMED, r.text
    rec = r.json()["owner_record"]
    assert set(rec) == {"kind", "digest", "on"} and len(rec["digest"]) == 64
    p = row["fields"]["intended_purpose"]
    said = "to let adults share posts with each other in the held features only"
    r = client.post(ACT, headers=h["owner"], json={"row": row["id"], "field": "intended_purpose", "shown": p["shown"],
                                                   "value": said})
    assert r.status_code == 200 and r.json()["source"] == "the Owner's correction", r.text
    c = row["fields"]["data_classes"]
    r = client.post(ACT, headers=h["owner"], json={"row": row["id"], "field": "data_classes", "shown": c["shown"],
                                                   "value": c["value"][:1]})
    assert r.status_code == 200, r.text
    d = client.get(LIST, headers=h["owner"]).json()
    got = d["rows"][0]["fields"]
    assert d["not_confirmed"] == 93 and got["intended_purpose"]["confirmed"]["value"] == said
    assert got["customer_group"]["confirmed"]["of_this_draft"] is True and got["decision_owner"]["confirmed"] is None
    #  the confirmed field stands in the register's own shape: the census's check takes it as confirmed
    from touch_census import field_problems
    reg = json.loads(register)
    one = copy.deepcopy(reg["rows"][0])
    one["intended_purpose"] = {k: r2 for k, r2 in RF._records(RF.store_path())[1].items()
                               if k in ("value", "status", "source", "owner_record")}
    holds = json.loads((ROOT / "docs" / "HOLDS_REGISTER.json").read_text(encoding="utf-8"))["holds"]
    assert not [x for x in field_problems(one, holds) if "intended_purpose" in x]
    #  what is refused: a field not as it was shown, a claim, a person's name, a class that is not the census's
    store = RF.store_path().read_bytes()
    for body, code in (({"field": "decision_owner", "shown": "0" * 64}, 409),
                       ({"field": "customer_group", "shown": f["shown"]}, 409),        # the first act, sent again
                       ({"field": "customer_group", "shown": got["customer_group"]["shown"], "value": "exempt adults"}, 422),
                       ({"field": "decision_owner", "shown": got["decision_owner"]["shown"], "value": "Jane Bloggs"}, 422),
                       ({"field": "decision_owner", "shown": got["decision_owner"]["shown"], "value": "jane bloggs"}, 422),
                       ({"field": "decision_owner", "shown": got["decision_owner"]["shown"], "value": "`jane bloggs`"}, 422),
                       ({"field": "data_classes", "shown": got["data_classes"]["shown"], "value": ["made-up"]}, 422),
                       ({"field": "data_classes", "shown": got["data_classes"]["shown"], "value": []}, 422),
                       ({"field": "status", "shown": f["shown"]}, 422)):
        r = client.post(ACT, headers=h["owner"], json={"row": row["id"], **body})
        assert r.status_code == code, (body, r.status_code, r.text[:200])
    assert client.post(ACT, headers=h["owner"], json={"row": "uk-made-up", "field": "customer_group",
                                                      "shown": f["shown"]}).status_code == 404
    assert RF.store_path().read_bytes() == store
    #  a store another hand changed is not read, and nothing is added to it
    rows = json.loads(store)
    rows[0]["value"] = "adults anywhere"
    RF.store_path().write_text(json.dumps(rows), encoding="utf-8")
    assert client.get(LIST, headers=h["owner"]).status_code == 503
    assert client.post(ACT, headers=h["owner"], json={"row": row["id"], "field": "customer_group",
                                                      "shown": f["shown"]}).status_code == 503
    #  the tracked register and every answer of the gate are as they were
    assert (ROOT / "docs" / "REGULATORY_APPLICABILITY.json").read_bytes() == register and _gate(H) == before


def test_g146_r1_an_act_sent_again_or_of_a_row_that_reads_otherwise_confirms_nothing(client, fields_world, monkeypatch):
    from agentic_core import holds as H
    RF, _core, h = fields_world
    row = client.get(LIST, headers=h["owner"]).json()["rows"][0]
    first = {"row": row["id"], "field": "customer_group", "shown": row["fields"]["customer_group"]["shown"]}
    assert client.post(ACT, headers=h["owner"], json=first).status_code == 200
    now = client.get(LIST, headers=h["owner"]).json()["rows"][0]["fields"]["customer_group"]["shown"]
    r = client.post(ACT, headers=h["owner"], json={**first, "shown": now, "value": "adults who ask to join"})
    assert r.status_code == 200, r.text[:200]
    kept = RF.store_path().read_bytes()
    for old in (first["shown"], now):                     # each act sent again would undo or repeat the correction
        assert client.post(ACT, headers=h["owner"], json={**first, "shown": old}).status_code == 409
    d = client.get(LIST, headers=h["owner"]).json()["rows"][0]
    real = H.matrix_rows()
    for changed in ({"activity": "something else"}, {"jurisdiction": "XX"},
                    {"decision_owner": {**real[row["id"]]["decision_owner"], "source": "another source"}}):
        monkeypatch.setattr(H, "matrix_rows", lambda c=changed: {**real, row["id"]: {**real[row["id"]], **c}})
        assert client.post(ACT, headers=h["owner"], json={
            "row": row["id"], "field": "decision_owner", "shown": d["fields"]["decision_owner"]["shown"]}).status_code == 409
    assert RF.store_path().read_bytes() == kept


def test_g146_fu3265_never_a_key_a_machine_a_loop_an_ai_or_another_person_sign_in_on_or_off(
        client, fields_world, monkeypatch):
    from agentic_core.auth import entity_service as ES, loop_principals as LP
    RF, core, h = fields_world
    d = client.get(LIST, headers=h["other"]).json()
    assert d["may_confirm"] is False and d["refusal"]
    f = d["rows"][0]["fields"]["customer_group"]
    body = {"row": d["rows"][0]["id"], "field": "customer_group", "shown": f["shown"]}
    for who in ("other", "user"):
        r = client.post(ACT, headers=h[who], json=body)
        assert r.status_code == 403 and "refused" in r.json()["detail"], (who, r.text[:200])
    #  the Owner's own issued key
    raw = core.API_KEY_MARK + "g146" + "o" * 40
    u = core._load_users()
    u["g146-owner"]["api_keys"] = [{"key_id": "g146-o", "key_prefix": raw[:core.API_KEY_PREFIX_LEN],
                                    "hashed_key": core._pwd_ctx.hash(raw), "revoked": False}]
    core._save_users(u)
    r = client.post(ACT, headers={"Authorization": "Bearer " + raw}, json=body)
    assert r.status_code == 403, r.text[:200]
    #  in process: a model, a machine's name, a service identity, a loop principal, and a request acting as one
    owner = core._load_users()["g146-owner"]
    assert RF.refusal(owner) is None, "the positive leg: the Owner's own session is not refused"
    for who in (None, "owner", {**owner, "username": "model"}, {**owner, "username": "biobus"},
                {**owner, "account_kind": ES.IVVA_KIND}, {**owner, "account_kind": "agent"},
                {**owner, "role": LP.LOOP_ROLE}, {**owner, "user_id": "another-id"}):
        with pytest.raises(RF.Refused) as e:
            RF.confirm(who, body["row"], body["field"], body["shown"])
        assert e.value.status == 403, who
    tok = LP._ACTING.set({"role": "builder"})
    try:
        with pytest.raises(RF.Refused):
            RF.confirm(owner, body["row"], body["field"], body["shown"])
    finally:
        LP._ACTING.reset(tok)
    with ES.running_as({"account_kind": ES.IVVA_KIND, "vsb_id": ES.PLATFORM, "user_id": "g146-machine"}):
        with pytest.raises(RF.Refused):
            RF.confirm(owner, body["row"], body["field"], body["shown"])
    #  sign-in off: nobody, the Owner's own name and the local preview's made-up person among them
    monkeypatch.setenv("AUTH_ENABLED", "false")
    assert client.post(ACT, json=body).status_code == 403
    for who in (None, owner, {"username": "g146-preview", "user_id": "p", "role": "admin"}):
        with pytest.raises(RF.Refused) as e:
            RF.confirm(who, body["row"], body["field"], body["shown"])
        assert e.value.said == RF.SIGN_IN_OFF
    assert not RF.store_path().exists(), "something was written"


# ── FU-3161 ────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g146_fu3161_a_history_with_two_licence_changes_reports_both_dated_and_refuses_nothing(made):
    root, ids = made
    main = _g(root, "rev-parse", "--abbrev-ref", "HEAD")
    _g(root, "checkout", "-q", "-b", "beside", ids[3])   # the same change committed on a second line, joined later
    two = _commit(root, "five again", day="2031-02-04", LICENSE=RESERVED)
    _g(root, "checkout", "-q", main)
    _g(root, "merge", "-q", "--no-ff", "-m", "join", "beside", day="2031-02-07")
    assert P.write(root) and P.problems(root)[0] == []
    d = json.loads((root / P.OUT_JSON).read_text(encoding="utf-8"))
    b = d["licence_boundary"]
    assert [(c["commit"], c["date"], c["day_stated_in_licence"], c["days_agree"]) for c in b["changes"]] == [
        (ids[4], "2031-02-03", "2031-02-03", True), (two, "2031-02-04", "2031-02-03", False)]
    assert b["days_agree"] is False and b["back_to_apache"] == []
    assert "2 commits that each changed LICENSE" in b["fact"] and "none of them is in another's history" in b["fact"]
    n = d["authorship"]["commits"]
    assert (b["before"]["count"], b["after"]["count"], b["neither"]["count"]) == (4, n - 4, 0), b["before"]
    page = (root / P.OUT_MD).read_text(encoding="utf-8")
    part2 = page.split("## 2. The licence boundary", 1)[1].split("## 3.", 1)[0]
    for commit, day in ((ids[4], "2031-02-03"), (two, "2031-02-04")):
        assert f"`{commit}` | \n| Its date in git | {day}".replace(" | \n", " |\n") in part2, commit
    q = next(q["question"] for q in d["questions"] if q["question"].startswith("LICENSE changed"))
    assert ids[4][:P.SHOWN] in q and two[:P.SHOWN] in q and q.endswith("?")
    #  a history with no such change still examined nothing it could report
    _g(root, "checkout", "-q", "--detach", ids[3])
    with pytest.raises(P.Refused, match="no commit of this history changed LICENSE"):
        P.build(root)


def test_g146_fu3161_the_real_history_is_reported_whatever_branch_this_is():
    """The project's own history holds one of the two changes on a working branch and both on the main one: whichever
    this clone is at, each LICENSE change it holds is in the pack and nothing is refused."""
    if subprocess.run(["git", "rev-parse", "--is-shallow-repository"], cwd=ROOT, capture_output=True,
                      text=True).stdout.strip() != "false":
        pytest.skip("a shallow clone holds no history to read; the made-up history above is the guard")
    b = P.build(ROOT)[0]["licence_boundary"]
    from agentic_core.ivva import outside_review as O
    read = {c["commit"][:8]: c["date"] for c in b["changes"]}
    assert read and set(read) <= set(O.MAIN_LICENCE_CHANGES) and all(O.MAIN_LICENCE_CHANGES[k] == v
                                                                     for k, v in read.items()), read


# ── the one name screen: FU-3248, FU-3264, FU-3160 ─────────────────────────────────────────────────────────────────
NAMED = ("i rang jane bloggs and it applies", "jane thinks the row applies", "the row applies, bloggs and co agree",
         "it applies on what jane wrote last week", "the answer came by post, signed j bloggs", "Yes. Jane Bloggs agrees")
PROSE = ("i rang the solicitor and it applies", "the row applies to the whole service from launch",
         "they think a written policy is needed first, and will look again in the spring",
         "it applies; keep the record for six years and review it every year",
         "no change is needed to the wording, but the sign-up page should say who we are asking to join".replace(
             " we are ", " is being "),
         "the drafting is fine apart from two minor corrections to the retention table")


def test_g146_fu3248_a_lower_case_name_anywhere_in_the_owners_summary_is_refused_and_prose_passes(monkeypatch, tmp_path):
    from agentic_core import owner_records as W
    from agentic_core.ivva import outside_review as O
    doc = O.rendered()
    for t in NAMED:
        assert any("a person's or a firm's name is never kept" in w for w in O.summary_problems(t, doc)), t
    for t in PROSE:
        assert O.summary_problems(t, doc) == [], (t, O.summary_problems(t, doc))
    #  through the Owner's own command: refused before anything is written
    p = tmp_path / "s.json"
    monkeypatch.setattr(O, "store_path", lambda: p)
    monkeypatch.setattr(O, "product_complete", lambda *a: (True, []))
    att = {k: {"answer": "yes", "on": time.strftime("%Y-%m-%d", time.gmtime())}
           for k in ("the_owners_own_act", "no_word_names_a_person")}
    sol = doc["packs"][0]
    W.record("outside-review", "release", att, fields={"state": "sent", "pack": sol["id"], "pack_digest": sol["digest"]})
    W.record("outside-review", "release", att, fields={"state": "answered", "pack": sol["id"],
                                                       "document_digest": "2" * 64})
    before = p.read_bytes()
    with pytest.raises(W.Refused):
        W.record("outside-review", "release", att, fields={
            "state": "recorded", "request": "Q-uk-dp-dpia", "outcome": "resolved-by-professional", "summary": NAMED[0]})
    assert p.read_bytes() == before


def test_g146_fu3264_a_bare_name_in_a_compliance_draft_is_red_and_the_six_as_written_pass(monkeypatch):
    from agentic_core import person_names as PN
    from agentic_core.ivva import outside_review as O
    for rel, _what in O.DRAFTS:
        assert O.draft_problems(rel) == [], (rel, O.draft_problems(rel))
        text = (ROOT / rel).read_text(encoding="utf-8")
        for planted in ("Jane Bloggs wrote this section.", "This section was read by Jane Bloggs.",
                        "this section was read again and jane bloggs agrees.", "The adviser is Mark Price for now.",
                        "| Jane Bloggs | reviewed |"):
            assert [p for p in O.draft_problems(rel, text=f"{text}\n{planted}\n") if "name" in p], (rel, planted)
        for fine in ("The Online Safety Act row is asked first.", "The Information Commissioner's Office is the regulator."):
            assert O.draft_problems(rel, text=f"{text}\n{fine}\n") == [], (rel, fine)
    #  the list of ordinary words not read whole screens nothing, so the draft is refused
    PN.ordinary_words.cache_clear()
    monkeypatch.setattr(PN, "WORDS_FILE", ROOT / "agentic_core" / "no-such-list.json")
    try:
        assert [p for p in O.draft_problems(O.DRAFTS[0][0]) if "not screened for a name" in p]
        assert [p for p in O.summary_problems(PROSE[0], O.rendered()) if "could not be screened for a name" in p]
    finally:
        PN.ordinary_words.cache_clear()


def test_g146_fu3160_a_bare_or_lower_case_name_in_an_assets_text_is_refused_and_a_make_or_model_passes(
        client, monkeypatch, tmp_path):
    from test_g132_people_assets import _done, _world
    W = _world(client, monkeypatch, tmp_path, "g146a")
    base = f"/api/v1/assets/entities/{W['ea']}"

    def asset(what, **more):
        return client.post(base, headers=W["H"]["ann"], json={**NN, "what": what, "kind": "computers", "held": "owned", **more})
    try:
        for ok in ("Bosch Serie 4 washing machine", "a Ford Transit van", "Dell Latitude 5420 laptop", "Kitchen Table",
                   "cordless drill, repaired under warranty last week", "HP LaserJet printer",
                   "six folding chairs and a trestle table", "Miele dishwasher, serviced by Miele Services"):
            assert asset(ok).status_code == 200, (ok, asset(ok).text[:200])
        r = asset("a Zyxwarp Quillon label printer")         # a maker on no list: refused, and passes once it is stated
        assert r.status_code == 422 and "make_or_model" in r.text and "Zyxwarp" not in r.text, r.text[:300]
        r = asset("a Zyxwarp Quillon label printer", make_or_model="Zyxwarp Quillon")
        assert r.status_code == 200 and "make_or_model" not in r.json(), r.text[:200]
        aid = r.json()["asset_id"]
        before = W["store"].read_text(encoding="utf-8")
        for text in ("Jane Bloggs", "laptop Jane Bloggs", "jane bloggs", "jane's old laptop", "the laptop Mark Hill uses",
                     "kept at jane bloggs house", "JANE BLOGGS printer"):
            r = asset(text)
            assert r.status_code == 422 and "person's name" in r.text and "loggs" not in r.text, (text, r.text[:300])
            r = client.post(f"{base}/{aid}/records", headers=W["H"]["ann"],
                            json={"kind": "maintenance", "on": "2026-12-01", **NN, "note": text})
            assert r.status_code == 422, (text, r.text[:200])
        for stated in ("Mr Bloggs", "Jane's", "serviced by Jo Bloggs", "one two three four five", "", 7, "x" * 61):
            r = asset("a Zyxwarp printer", make_or_model=stated)
            assert r.status_code == 422 and "never a person's" in r.text, (stated, r.text[:200])
        assert W["store"].read_text(encoding="utf-8") == before
    finally:
        _done(W)


def test_g146_fu3160_a_text_is_kept_only_when_the_person_states_it_names_no_person(client, monkeypatch, tmp_path):
    """G146 review 2: a name made of ordinary words (Rose Hall) passes any rule about words, so none is kept on the
    words alone: the write is refused until the person entering it states, as true itself, that it names no person."""
    from agentic_core.api import assets as AS
    from test_g132_people_assets import _done, _world
    W = _world(client, monkeypatch, tmp_path, "g146s")
    base = f"/api/v1/assets/entities/{W['ea']}"
    a = {"what": "laptop", "kind": "computers", "held": "owned"}
    rec = {"kind": "maintenance", "on": "2026-12-01"}
    try:
        r = client.post(base, headers=W["H"]["ann"], json={**a, **NN})
        assert r.status_code == 200, r.text[:200]
        aid, before = r.json()["asset_id"], W["store"].read_text(encoding="utf-8")
        for said in ({}, *({"names_no_person": v} for v in (False, None, 1, "true", "yes", [True]))):
            for url, body in ((base, {**a, "what": "the laptop rose hall has"}),
                              (f"{base}/{aid}/records", {**rec, "note": "rose hall has it"})):
                r = client.post(url, headers=W["H"]["ann"], json={**body, **said})
                assert r.status_code == 422 and "names_no_person" in r.text and "rose" not in r.text, (said, r.text[:200])
        assert W["store"].read_text(encoding="utf-8") == before, "a text was kept with no statement"
        r = client.post(f"{base}/{aid}/records", headers=W["H"]["ann"], json={**rec, **NN, "note": "screen replaced"})
        assert r.status_code == 200, r.text[:200]
        assert client.post(f"{base}/{aid}/records", headers=W["H"]["ann"], json=rec).status_code == 200    # no text
        kept = json.loads(W["store"].read_text(encoding="utf-8"))[W["ea"]][0]
        assert kept["names_no_person"] is True and kept["records"][0]["names_no_person"] is True
        assert "names_no_person" not in kept["records"][1], "a statement nobody made is kept"
        said = client.get(base, headers=W["H"]["ann"]).json()["said"]
        assert AS.NAMES_SAID in said and "no rule about words can prove it" in AS.NAMES_SAID
    finally:
        _done(W)


def test_g146_fu3264_a_draft_is_included_only_as_the_text_read_whole_for_a_name(monkeypatch, tmp_path):
    """G146 review 2: a name in ordinary words or a lone initial, which the words cannot show, is still red in a draft:
    the file must be the very text a reader read whole and pinned."""
    from agentic_core.ivva import outside_review as O
    assert set(O.DRAFTS_READ) == {rel for rel, _ in O.DRAFTS}
    for rel, _what in O.DRAFTS:
        text = (ROOT / rel).read_text(encoding="utf-8")
        for planted in ("this section was read by rose hall.", "This section was read by J."):
            assert O.draft_problems(rel, text=f"{text}\n{planted}\n") == [], "the words alone show it: plant another"
            real = pathlib.Path.read_text
            with monkeypatch.context() as m:
                m.setattr(pathlib.Path, "read_text", lambda self, *a, _r=ROOT / rel, _t=f"{text}\n{planted}\n", **k: (
                    _t if self == _r else real(self, *a, **k)))
                assert [p for p in O.draft_problems(rel) if "read whole for a person's name" in p], (rel, planted)
        assert O.draft_problems(rel) == [], rel


def test_g146_fu3248_the_owner_states_by_its_own_answer_that_no_word_names_a_person(monkeypatch, tmp_path):
    from agentic_core import owner_records as W
    from agentic_core.ivva import outside_review as O
    assert "cannot tell a name made of ordinary words" in O.ATTESTATIONS["no_word_names_a_person"]
    p = tmp_path / "s.json"
    monkeypatch.setattr(O, "store_path", lambda: p)
    monkeypatch.setattr(O, "product_complete", lambda *a: (True, []))
    sol, on = O.rendered()["packs"][0], time.strftime("%Y-%m-%d", time.gmtime())
    own = {"the_owners_own_act": {"answer": "yes", "on": on}}
    fields = {"state": "sent", "pack": sol["id"], "pack_digest": sol["digest"]}
    for att in (own, {**own, "no_word_names_a_person": {"answer": "no", "on": on}}):
        with pytest.raises(W.Refused, match="no_word_names_a_person"):
            W.record("outside-review", "release", att, fields=fields)
    assert not p.exists()
    W.record("outside-review", "release", {**own, "no_word_names_a_person": {"answer": "yes", "on": on}}, fields=fields)
    assert O.states()["packs"][sol["id"]] == "sent"


def test_g146_names_one_screen_is_read_by_every_caller_and_says_what_it_cannot_catch():
    from agentic_core import person_names as PN
    from agentic_core.api.v200 import contribute
    assert contribute.person_name_shapes is PN.person_name_shapes
    for rel in ("agentic_core/api/assets.py", "agentic_core/ivva/outside_review.py"):
        assert "unknown_names(" in (ROOT / rel).read_text(encoding="utf-8"), rel
    #  said, and true: a name made wholly of ordinary words, in lower case with no cue, reads as prose
    assert "WHAT NO RULE ABOUT WORDS CAN CATCH" in PN.__doc__ and "wholly of ordinary words" in PN.__doc__
    assert PN.unknown_names("i saw rose hall about it") == []
    assert PN.unknown_names("i saw Rose Hall about it", phrases="the hall") == ["Rose", "Hall"]
    #  the list holds words, sorted, each once, and it is not a list of people's names
    lines = " ".join(json.loads((ROOT / "agentic_core" / "ordinary_words.json").read_text(encoding="utf-8"))["words"]).split()
    assert lines == sorted(set(lines)) and len(lines) > 9000 and all(w.isascii() and w.isalpha() and w.islower()
                                                                     for w in lines)
    assert not {"jane", "bloggs", "smith", "mohammed", "patel"} & set(lines)


def test_g146_r1_ordinary_things_pass_every_script_is_read_and_no_refusal_repeats_the_word():
    from agentic_core import person_names as PN
    from agentic_core.ivva import outside_review as O
    for t in ("Wi-Fi router supplied by the broadband company", "HDMI cable and a USB-C dock", "oil change and new brake pads",
              "the espresso machine was descaled and the gasket replaced", "fire extinguisher serviced, tag dated",
              "CCTV camera over the loading bay", "tarpaulin, bungee cords and ratchet straps",
              "van passed its MOT with an advisory on the rear tyres", "a Vaillant combi boiler",
              "two office chairs, one with a torn armrest", "lent to the Leeds branch until March",
              "wheelbarrow with a punctured tyre", "serviced on 5 April 2026, due again in June"):
        assert PN.unknown_names(t, makes=True) == [], t
    #  Devanagari and Tamil write vowels as marks; a one-letter Chinese surname; a hidden character inside a word
    for t in ("\u0930\u093e\u092e", "\u0bb0\u0bbe\u0b9c\u0bbe", "\u738b", "bl\u200boggs", "April fitted it", "j. bloggs"):
        assert PN.unknown_names(t, makes=True), ascii(t)
    assert PN.places_of("kept at jane Bloggs's house", ["jane", "Bloggs"]) == "word 3, word 4"
    doc = O.rendered()
    for t in ("Jane Bloggs agrees with it", "i rang jane bloggs and it applies", "ask `bloggs` about it"):
        said = O.summary_problems(t, doc)
        assert said and "loggs" not in " ".join(said) and "jane" not in " ".join(said).lower(), said


# ── FU-3262 (P18.21) ──────────────────────────────────────────────────────────────────────────────────────────────
def test_g146_fu3262_the_move_command_is_printed_beside_the_manifest_and_never_run(ac, repo, monkeypatch, capsysbinary):
    monkeypatch.setattr(ac, "ROOT", repo)
    head, before = _git(repo, "rev-parse", "HEAD"), _git(repo, "status", "--porcelain")
    files = {p.relative_to(repo).as_posix(): p.read_bytes() for p in (repo / "_archive").rglob("*") if p.is_file()}
    ran = []
    real = subprocess.run
    monkeypatch.setattr(ac.subprocess, "run", lambda a, *x, **k: (ran.append([str(v) for v in a]), real(a, *x, **k))[1])
    assert ac.main(["--manifest"]) == 0
    got = json.loads(capsysbinary.readouterr().out)
    dry, move = got["the_owners_command"]
    assert dry == ('python scripts/move_to_private_store.py --dest "../Workstation archived" --manifest '
                   'docs/ARCHIVE_CLASSIFICATION.json') and move == dry + " --apply"
    assert got["files_total"] == len(got["files"]) > 0
    assert ran and all(a[0] == "git" for a in ran) and not [a for a in ran if "move_to_private_store" in " ".join(a)]
    assert not (repo.parent / "Workstation archived").exists()
    assert (_git(repo, "rev-parse", "HEAD"), _git(repo, "status", "--porcelain")) == (head, before)
    assert files == {p.relative_to(repo).as_posix(): p.read_bytes() for p in (repo / "_archive").rglob("*")
                     if p.is_file()}
    assert ac.move_command(0) == [], "a command is printed for nothing"
    #  the tracked page prints it too, or says that nothing is left to move
    page = (ROOT / ac.OUT_MD).read_text(encoding="utf-8")
    total = json.loads((ROOT / ac.OUT_JSON).read_text(encoding="utf-8"))["dry_run_manifest"]["files_total"]
    assert (move in page) if total else ("Nothing is left to move" in page)


def test_g146_fu3262_the_printed_command_moves_exactly_the_manifests_files_and_refuses_an_ai_session(
        ac, repo, monkeypatch, capsys):
    from agentic_core import owners_terminal
    from test_g133_archive_classified import _write
    spec = importlib.util.spec_from_file_location("_g146_mover", ROOT / "scripts" / "move_to_private_store.py")
    M = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(M)
    twin = repo.parent / (repo.name + " archived")           # its path begins with the repository's own, as the Owner's
    _write(ac, repo)
    _git(repo, "add", "-A")
    monkeypatch.setattr(M, "ROOT", repo)
    man = json.loads((repo / ac.OUT_JSON).read_text(encoding="utf-8"))["dry_run_manifest"]["files"]
    want = {A + m["path"]: m["sha256"] for m in man}
    argv = ["--dest", str(twin), "--manifest", ac.OUT_JSON]
    assert M.main(argv) == 0 and "dry run" in capsys.readouterr().out and not twin.exists()
    monkeypatch.setattr(owners_terminal, "in_an_ai_session", lambda: True)
    with pytest.raises(SystemExit, match="the Owner's act"):
        M.main(argv + ["--apply"])
    assert not twin.exists()
    monkeypatch.setattr(owners_terminal, "in_an_ai_session", lambda: False)
    one = repo / sorted(want)[0]
    was = one.read_bytes()
    one.write_bytes(was + b"changed since")                  # not the bytes it was classed by: nothing moves
    with pytest.raises(SystemExit, match="nothing moved"):
        M.main(argv + ["--apply"])
    assert not twin.exists()
    one.write_bytes(was)
    assert M.main(argv + ["--apply"]) == 0
    moved = {p.relative_to(twin).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in twin.rglob("*")
             if p.is_file() and not p.name.startswith("MANIFEST_")}
    assert moved == want
    left = {p for p in _git(repo, "ls-files", "-z", "_archive").split("\0") if p}
    assert not left & set(want) and left, "a file the manifest does not name left with it"
    #  a folder inside the repository is still refused
    with pytest.raises(SystemExit, match="inside the repository"):
        M.move(repo, repo / "docs" / "x", [A + "README.md"])
