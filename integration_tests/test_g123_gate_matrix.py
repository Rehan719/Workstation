"""G123 (P18.14 clauses 3-4; wave 4b, second of 4b; the Owner's decisions 1 and 13 of the wave 4 replan): THE GATE
READS THE MATRIX, AND THE UN-HELD CORE COMES UNDER IT. It can only refuse: it opens, releases and switches nothing.

Guards (test_g123_):
M1 THE SCOPING: each regulatory item of a row that does not touch every hold names its row's holds and the holds they
   gate (scripts/touch_census.py scoped); every-hold rows' items, supply-chain and activation items name none; H41 is
   refused only by the every-hold rows' items; H64 is refused by the Online Safety row's item;
M2 NO HOLD ESCAPES A ROW THAT TOUCHES IT: the census's escapes() finds none in the tree, asked of the gate's own
   item_gates; an item that drops a hold its row names gates EVERY hold at the gate, and is red at the check; a row and
   item that both drop a hold the census derives is red;
M3 A HOLD WHOSE ROW IS REMOVED IS REFUSED: a copy with every item signed off but one row (and its item) removed from
   the register and the list refuses every hold; a row unresolved with its item gone refuses every hold; a matrix not
   read whole refuses every hold; with nothing removed and everything signed off the matrix adds no refusal;
M4 THE CORE'S GATE: release_gate() carries it; in the tree it is refused naming the data protection rows, the DPIA,
   the Law pages' row, the consumer row and Online Safety; it is clear only with every core row resolved, its item
   signed off AND a current manifest naming the core; a core row removed is refused;
M5 THE ACCOUNT-MAKING PATHS READ IT: with sign-in on and SELF_SERVE_SIGNUP_ENABLED on (monkeypatched, in this test
   only), sign-up is still refused 403 naming uk-dp-dpia, and nothing is created; an administrator's ordinary account
   for someone else is refused 403; a reviewer's account, an invitation of a reviewer and the Owner's own account are
   made; with the gate clear (its inputs patched) both paths answer as before;
M6 ONLY EVER REFUSES: CORE_GATE_ENFORCED is True in the product and nothing outside the older guards' fixture turns it
   off; the core block sets no switch, writes nothing and releases nothing; no flag is flipped;
M7 GATE E AND THE OWNER'S WRITER: a manifest naming the core is read against the core's gate at gate E; the Owner's
   writer accepts the core as a manifest's name; the two CORE_SCOPE words agree.
Planted defects are copies in a temporary directory or in memory; the tree is read only."""
from __future__ import annotations

import ast
import copy
import importlib.util
import json
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
PW = "g123 a made-up password"


def _mod(name: str):
    spec = importlib.util.spec_from_file_location(f"g123_{name}", ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


TC = _mod("touch_census")


def _load(name: str):
    return json.loads((DOCS / name).read_text(encoding="utf-8"))


def _world():
    return (_load("REGULATORY_APPLICABILITY.json"), _load("HOLDS_REGISTER.json"), _load("BEFORE_PUBLIC_RELEASE.json"),
            _load("FOLLOWUPS.json"))


def _row(reg, rid):
    return next(r for r in reg["rows"] if r["id"] == rid)


def _item(bpr, rid):
    return next(i for i in bpr["items"] if i["what"] == f"the applicability row {rid} resolved by a professional's answer")


def _copies(monkeypatch, tmp_path, *, reg=None, bpr=None, sch=None, signed=True, open_=()):
    """The gate over copies: every item signed off but those whose `what` is in open_."""
    from agentic_core import holds as H
    reg = copy.deepcopy(reg if reg is not None else _load("REGULATORY_APPLICABILITY.json"))
    bpr = copy.deepcopy(bpr if bpr is not None else _load("BEFORE_PUBLIC_RELEASE.json"))
    sch = copy.deepcopy(sch if sch is not None else _load("SCHOLAR_REVIEW_LIST.json"))
    for d in (bpr, sch):
        for i in d["items"]:
            if signed:
                i["status"] = H.AWAITING if i["what"] in open_ else H.SIGNED_OFF
    for name, d in (("m.json", reg), ("o.json", bpr), ("s.json", sch)):
        (tmp_path / name).write_text(json.dumps(d), encoding="utf-8")
    monkeypatch.setattr(H, "MATRIX", tmp_path / "m.json")
    monkeypatch.setattr(H, "RELEASE_LIST", tmp_path / "o.json")
    monkeypatch.setattr(H, "SCHOLAR_LIST", tmp_path / "s.json")
    monkeypatch.setattr(H, "REGISTER", DOCS / "HOLDS_REGISTER.json")
    return H, reg, bpr


# ── M1 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g123_m1_each_regulatory_item_is_scoped_from_the_matrix(monkeypatch, tmp_path):
    reg, hreg, bpr, fus = _world()
    assert TC.main(["--check"]) == 0
    own = TC.own_gates(bpr["items"], hreg["holds"], _load("SCHOLAR_REVIEW_LIST.json")["items"])
    for r in reg["rows"]:
        it = _item(bpr, r["id"])
        if r["every"]:
            assert it["hold_ids"] == [], r["id"]
        else:
            assert it["hold_ids"] == TC.scoped(r, own) and set(r["holds"]) <= set(it["hold_ids"]), r["id"]
            assert it["hold_ids"], r["id"]
    assert all(i["hold_ids"] == [] for i in bpr["items"] if i.get("kind") in ("supply_chain", "activation"))
    #  H41 (the light theme): touched by no row of its own, refused by the every-hold rows' items alone
    H, reg2, bpr2 = _copies(monkeypatch, tmp_path, signed=False)
    why = H.hold_release_refusals(["H41"])
    for r in reg["rows"]:
        line = "an item that names no hold is not signed off: " + r["release_item"]
        assert (line in why) is r["every"], r["id"]
        assert not any(r["release_item"] in w for w in why if w != line), r["id"]
    #  H64 (community boards): with everything signed off but the Online Safety row's item, it is refused; H41 is not
    osa = _item(bpr, "uk-osa-user-to-user")["what"]
    H, _, _ = _copies(monkeypatch, tmp_path, open_={osa})
    assert H.hold_release_refusals(["H64"]) == ["H64's item is not signed off"]
    assert H.hold_release_refusals(["H41"]) == []


# ── M2 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g123_m2_no_hold_escapes_a_row_that_touches_it(monkeypatch, tmp_path):
    reg, hreg, bpr, fus = _world()
    d = TC.derive(hreg["holds"])
    ids = [h["id"] for h in hreg["holds"]]
    assert TC.escapes(reg, ids, bpr["items"], d) == []
    #  every (row, hold) the census derives is refused by the row's open item, at the gate itself
    from agentic_core import holds as H
    table = H.rows()
    matrix = {r["id"]: r for r in reg["rows"]}
    for r in reg["rows"]:
        g = H.item_gates({**_item(bpr, r["id"]), "status": H.AWAITING}, table, matrix)
        want = set(table) if r["every"] else {x["hold"] for x in d[r["id"]]}
        assert want <= (set(table) if g is None else g), r["id"]
    #  an item that drops H64 while its row names it: red at the check, and EVERY hold at the gate
    b2 = copy.deepcopy(bpr)
    it = _item(b2, "uk-osa-user-to-user")
    it["hold_ids"] = [h for h in it["hold_ids"] if h != "H64"]
    got = TC.problems(reg, hreg, b2, fus)
    assert any("uk-osa-user-to-user resolved by a professional's answer: its hold_ids are not" in p for p in got), got
    H, _, _ = _copies(monkeypatch, tmp_path, bpr=b2, open_={it["what"]})
    assert H.hold_release_refusals(["H64"]) and H.hold_release_refusals(["H41"]), "a hold escaped the OSA row"
    #  the row and its item both drop H64, which the census derives: red, and named as an escape
    r2 = copy.deepcopy(reg)
    row = _row(r2, "uk-osa-user-to-user")
    row["holds"] = [h for h in row["holds"] if h != "H64"]
    esc = TC.escapes(r2, ids, b2["items"], d)
    assert esc == ["uk-osa-user-to-user: H64 escape the row's release item"], esc
    got = TC.problems(r2, hreg, b2, fus)
    assert any(p.startswith("a hold escapes a row that touches it: uk-osa-user-to-user: H64") for p in got), got


# ── M3 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g123_m3_a_hold_whose_row_is_removed_is_refused(monkeypatch, tmp_path):
    reg, hreg, bpr, fus = _world()
    #  nothing removed, everything signed off: the matrix adds no refusal
    H, _, _ = _copies(monkeypatch, tmp_path)
    assert H.hold_release_refusals(["H64", "H41"]) == []
    #  the Online Safety row and its item removed: H64 (and every hold) refused
    r2, b2 = copy.deepcopy(reg), copy.deepcopy(bpr)
    osa = _item(b2, "uk-osa-user-to-user")["what"]
    r2["rows"] = [r for r in r2["rows"] if r["id"] != "uk-osa-user-to-user"]
    b2["items"] = [i for i in b2["items"] if i["what"] != osa]
    H, _, _ = _copies(monkeypatch, tmp_path, reg=r2, bpr=b2)
    why = H.hold_release_refusals(["H64"])
    assert ("the row uk-osa-user-to-user of the release matrix is not in the regulatory register: every hold is "
            "refused") in why, why
    assert H.hold_release_refusals(["H41"]), "the row's removal released a hold"
    #  the row kept, unresolved, its item gone: every hold refused
    H, _, _ = _copies(monkeypatch, tmp_path, bpr=b2)
    assert ("the row uk-osa-user-to-user is unresolved and its release item is not on the list: every hold is "
            "refused") in H.hold_release_refusals(["H64"])
    #  the matrix not read whole
    (tmp_path / "m.json").write_text("{", encoding="utf-8")
    assert H.hold_release_refusals(["H64"]) == [H.MATRIX_UNREAD]
    assert H.released("H64") is False


# ── M4 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _resolved(reg):
    r2 = copy.deepcopy(reg)
    for r in r2["rows"]:
        r["status"] = "resolved-by-professional"
    return r2


def test_g123_m4_the_core_has_its_gate_and_it_reads_the_matrix(monkeypatch, tmp_path):
    from agentic_core import holds as H
    gate = H.release_gate()
    assert gate["core"] == H.core_gate() and gate["core"]["refused"] is True
    named = {"uk-dp-fee", "uk-dp-dpia", "uk-dp-complaints", "uk-law-reserved", "uk-consumer-terms",
             "uk-osa-user-to-user"}
    assert named <= set(H.CORE_ROWS) <= set(H.MATRIX_ROWS)
    assert named <= set(gate["core"]["rows"]), gate["core"]["rows"]
    reg = _load("REGULATORY_APPLICABILITY.json")
    assert {r["id"] for r in reg["rows"] if r["every"]} <= set(H.core_rows(H.matrix_rows()))
    assert _row(reg, "uk-law-reserved")["surfaces"] == ["the Law pages"]
    for w in ("uk-dp-dpia", "uk-law-reserved", "Nothing was created"):
        assert w in gate["core"]["said"], w
    #  every row resolved and every item signed off: refused still, by the manifest alone
    H, _, _ = _copies(monkeypatch, tmp_path, reg=_resolved(reg))
    assert H.core_release_refusals() == ["no current release manifest of the Owner's names the core ('core')"]
    #  and a current manifest naming the core: clear
    monkeypatch.setattr(H, "manifest_allows", lambda h: h == H.CORE_SCOPE)
    assert H.core_release_refusals() == [] and H.core_gate()["refused"] is False
    assert H.core_refusal() == ""
    #  a manifest naming only holds does not clear it
    monkeypatch.setattr(H, "manifest_allows", lambda h: h != H.CORE_SCOPE)
    assert H.core_release_refusals()
    monkeypatch.setattr(H, "manifest_allows", lambda h: True)
    #  one core row unresolved, or its item open, or removed: refused, naming it
    for rid in sorted(H.CORE_ROWS):
        r2 = _resolved(reg)
        _row(r2, rid)["status"] = "unresolved"
        H, _, _ = _copies(monkeypatch, tmp_path, reg=r2)
        assert H.core_release_refusals() == [f"{rid}: not yet resolved by a professional's answer"], rid
        H, _, _ = _copies(monkeypatch, tmp_path, reg=_resolved(reg), open_={_row(reg, rid)["release_item"]})
        assert H.core_release_refusals() == [f"{rid}: its release item is not signed off"], rid
        r3 = _resolved(reg)
        r3["rows"] = [r for r in r3["rows"] if r["id"] != rid]
        H, _, _ = _copies(monkeypatch, tmp_path, reg=r3)
        assert H.core_release_refusals() == [f"{rid}: a row of the core is not in the regulatory register"], rid
    #  a row not of the core (the money rows) does not refuse the core
    r4 = _resolved(reg)
    _row(r4, "uk-money-swf")["status"] = "unresolved"
    H, _, _ = _copies(monkeypatch, tmp_path, reg=r4)
    assert H.core_release_refusals() == []
    (tmp_path / "m.json").write_text("[]", encoding="utf-8")
    assert H.core_gate()["refused"] is True and H.core_refusal() != ""


# ── M5 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.fixture(scope="module")
def client():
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
        try:
            asyncio.get_event_loop().run_until_complete(_stop())
        except Exception:                       # noqa: BLE001 - the heartbeat may not be running
            pass
        yield c


def _accounts(client, monkeypatch, tmp_path):
    import agentic_core.auth.core as ac
    monkeypatch.setattr(ac, "_USER_STORE", tmp_path / "g123_users.json")
    monkeypatch.setattr(ac, "_ATTEMPTS", {})
    for k in ("SELF_SERVE_SIGNUP_ENABLED", "ADMIN_PASSWORD", "WORKSTATION_OWNER_ID"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("AUTH_ENABLED", "true")
    ac._save_users({"g123-adm": {"user_id": "g123-adm-id", "username": "g123-adm", "role": "admin",
                                 "hashed_password": ac._pwd_ctx.hash(PW), "created_at": "2026-12-24T00:00:00Z",
                                 "api_keys": []}})
    #  G146 (FU-3134) - this made-up administrator stands for one a gated route made: written by hand and carrying no
    #  record of one, it would be refused every tool while the core's gate refuses (test_g146_fu3134_)
    from agentic_core.auth import account_origin
    users = ac._load_users()
    account_origin.stamp(users["g123-adm"], "register", gate_asked=True)
    ac._save_users(users)
    t = client.post("/api/v1/auth/token", data={"username": "g123-adm", "password": PW})
    assert t.status_code == 200, t.status_code
    return ac, {"Authorization": "Bearer " + t.json()["access_token"]}


def test_g123_m5_signup_and_an_account_for_someone_else_read_the_gate(client, monkeypatch, tmp_path):
    from agentic_core import holds as H
    from agentic_core.auth import invite as inv
    assert H.CORE_GATE_ENFORCED is True
    ac, adm = _accounts(client, monkeypatch, tmp_path)
    #  the switch on, in this test only: the gate still refuses
    monkeypatch.setenv("SELF_SERVE_SIGNUP_ENABLED", "true")
    assert ac.self_serve_signup_enabled() is True
    r = client.post("/api/v1/auth/signup", json={"username": "g123-self", "password": PW})
    assert r.status_code == 403 and "uk-dp-dpia" in r.json()["detail"], (r.status_code, r.text[:200])
    assert "g123-self" not in ac._load_users()
    r = client.post("/api/v1/auth/register", headers=adm, json={"username": "g123-member", "password": PW,
                                                                "role": "user"})
    assert r.status_code == 403 and "uk-law-reserved" in r.json()["detail"], (r.status_code, r.text[:200])
    r = client.post("/api/v1/auth/register", headers=adm, json={"username": "g123-other-adm", "password": PW,
                                                                "role": "admin"})
    assert r.status_code == 403, r.status_code
    assert not {"g123-member", "g123-other-adm"} & set(ac._load_users())
    #  review accounts and the Owner's own are not asked
    r = client.post("/api/v1/auth/register", headers=adm, json={"username": "g123-rev", "password": PW,
                                                                "role": "reviewer"})
    assert r.status_code == 200, r.text[:200]
    r = client.post("/api/v1/auth/invite", headers=adm, json={"name": "A Made-up Reviewer",
                                                              "email": "g123-rev@example.com",
                                                              "role": inv.INVITE_ROLES[0]})
    assert r.status_code == 200, r.text[:200]
    r = client.post("/api/v1/auth/register", headers=adm, json={"username": "owner", "password": PW, "role": "user"})
    assert r.status_code == 403, "the role word named the Owner"
    monkeypatch.setenv("WORKSTATION_OWNER_ID", "g123-the-owner")
    r = client.post("/api/v1/auth/register", headers=adm, json={"username": "g123-the-owner", "password": PW,
                                                                "role": "user"})
    assert r.status_code == 200, r.text[:200]
    #  an invitation that is not a reviewer's (none is offered today) reads the gate as well
    monkeypatch.setattr(inv, "INVITE_ROLES", ("reviewer", "user"))
    r = client.post("/api/v1/auth/invite", headers=adm, json={"name": "A Made-up Member",
                                                              "email": "g123-member@example.com", "role": "user"})
    assert r.status_code == 403 and "uk-dp-fee" in r.json()["detail"], (r.status_code, r.text[:200])
    #  the gate clear (every core row resolved and signed off, a manifest naming the core): as before
    _copies(monkeypatch, tmp_path, reg=_resolved(_load("REGULATORY_APPLICABILITY.json")))
    monkeypatch.setattr(H, "manifest_allows", lambda h: True)
    r = client.post("/api/v1/auth/register", headers=adm, json={"username": "g123-member", "password": PW,
                                                                "role": "user"})
    assert r.status_code == 200, r.text[:200]
    r = client.post("/api/v1/auth/signup", json={"username": "g123-self", "password": PW})
    assert r.status_code == 200, r.text[:200]
    #  and the switch off still refuses sign-up, as before: the gate never opens what a switch holds
    monkeypatch.setenv("SELF_SERVE_SIGNUP_ENABLED", "false")
    r = client.post("/api/v1/auth/signup", json={"username": "g123-self2", "password": PW})
    assert r.status_code == 403 and "Owner-curated" in r.json()["detail"]


# ── M6 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _core_block() -> str:
    src = (ROOT / "agentic_core" / "holds.py").read_text(encoding="utf-8")
    a = src.index("#  G123 (P18.14 clause 4;")
    return src[a:src.index("#  W2808 (V06, P13.8;", a)]


def test_g123_m6_it_only_ever_refuses(monkeypatch, tmp_path):
    from agentic_core import holds as H
    block = _core_block()
    tree = ast.parse(block)
    calls = {n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
             for n in ast.walk(tree) if isinstance(n, ast.Call)}
    assert not calls & {"setenv", "putenv", "write_text", "write_bytes", "open", "_save_users", "atomic_write_json",
                        "replace", "setattr"}, calls
    assert not re.search(r"environ\s*\[|released_on\s*=|\"refused\":\s*False", block)
    #  the gate's only outputs are refusals: core_refusal answers "" only when the gate says refused False
    monkeypatch.setattr(H, "release_gate", lambda: {"core": {"refused": None}})
    assert H.core_refusal() != ""
    monkeypatch.setattr(H, "release_gate", lambda: (_ for _ in ()).throw(RuntimeError("x")))
    assert H.core_refusal() != ""
    #  nothing in the tree outside the older guards' fixture turns the gate off
    files = subprocess.run(["git", "grep", "--untracked", "-l", "CORE_GATE_ENFORCED"], cwd=ROOT, capture_output=True,
                           text=True).stdout.split()
    #  CHANGED ON PURPOSE (wave 4 part 1 CI fix): test_mvp_spine.py's W366 auth-on child is an older guard in its own
    #  process, which the conftest fixture cannot reach; it turns the gate off there exactly as the fixture does
    assert set(files) == {"agentic_core/holds.py", "integration_tests/conftest.py",
                          "integration_tests/test_g123_gate_matrix.py", "integration_tests/test_mvp_spine.py"}, files
    assert subprocess.run(["git", "grep", "-c", "CORE_GATE_ENFORCED", "--", "integration_tests/test_mvp_spine.py"],
                          cwd=ROOT, capture_output=True, text=True).stdout.strip().endswith(":1")
    assert re.search(r"(?m)^CORE_GATE_ENFORCED = True$", (ROOT / "agentic_core/holds.py").read_text(encoding="utf-8"))
    #  the switches stay off in the tree (W297, W2702): never flipped here
    for f in (".env.example", "docker-compose.yml", "Dockerfile", "startup.sh"):
        p = ROOT / f
        if p.is_file():
            assert not re.search(r"(?i)SELF_SERVE_SIGNUP_ENABLED\s*[=:]\s*\"?true", p.read_text(encoding="utf-8"))


# ── M7 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g123_m7_gate_e_reads_the_core_and_the_writer_takes_its_name(monkeypatch):
    from agentic_core import holds as H
    ag = _mod("audit_gates")
    assert ag.CORE_SCOPE == H.CORE_SCOPE == "core"
    computed = {"configurations": {}}
    e = ag.gate_e(computed, {}, None, {"holds": ["H41", "core"], "configurations": []})
    assert any(r.startswith("the core: uk-dp-dpia") for r in e["reasons"]), e["reasons"]
    assert not any("core is not a hold" in r for r in e["reasons"])
    e = ag.gate_e(computed, {}, None, {"holds": ["H41"], "configurations": []})
    assert not any(r.startswith("the core: ") for r in e["reasons"]), e["reasons"]
    src = (ROOT / "agentic_core" / "owner_records.py").read_text(encoding="utf-8")
    assert 'set(fields["holds"]) - set(H.rows()) - {H.CORE_SCOPE}' in src


# ── M8 (review 1) ───────────────────────────────────────────────────────────────────────────────────────────────────
def test_g123_m8_no_way_round_the_core_gate_and_no_hold_without_census(client, monkeypatch, tmp_path):
    """Review 1: (a) a reviewer's account (let through register and invite) made an ordinary one by the admin console's
    role change reads the core's gate; (b) the Owner's own name is the configured one exactly, not a case or blank
    variant of it beside the Owner's own account; (c) a hold with no census facts, while a scoped item is open, refuses
    every hold (it would escape every scoped row)."""
    from agentic_core import holds as H
    ac, adm = _accounts(client, monkeypatch, tmp_path)
    r = client.post("/api/v1/auth/register", headers=adm, json={"username": "g123-rv8", "password": PW,
                                                                "role": "reviewer"})
    assert r.status_code == 200, r.text[:200]
    r = client.post("/api/v1/qep/admin/accounts/g123-rv8/role", headers=adm, json={"role": "user"})
    assert r.status_code == 403 and "uk-dp-dpia" in r.json()["detail"], (r.status_code, r.text[:200])
    assert ac._load_users()["g123-rv8"]["role"] == "reviewer"
    monkeypatch.setenv("WORKSTATION_OWNER_ID", "g123-own8")
    r = client.post("/api/v1/auth/register", headers=adm, json={"username": "g123-own8", "password": PW,
                                                                "role": "user"})
    assert r.status_code == 200, r.text[:200]
    for variant in ("G123-Own8", " g123-own8", "g123-own8 "):
        r = client.post("/api/v1/auth/register", headers=adm, json={"username": variant, "password": PW,
                                                                    "role": "user"})
        assert r.status_code == 403, (variant, r.status_code)
    assert set(ac._load_users()) == {"g123-adm", "g123-rv8", "g123-own8"}
    #  the gate clear: the role change answers as before
    _copies(monkeypatch, tmp_path, reg=_resolved(_load("REGULATORY_APPLICABILITY.json")))
    monkeypatch.setattr(H, "manifest_allows", lambda h: True)
    r = client.post("/api/v1/qep/admin/accounts/g123-rv8/role", headers=adm, json={"role": "user"})
    assert r.status_code == 200, r.text[:200]
    #  (c) a new board-like hold without census facts, its own item signed, the Online Safety item open
    bpr, hreg = _load("BEFORE_PUBLIC_RELEASE.json"), _load("HOLDS_REGISTER.json")
    osa = _item(bpr, "uk-osa-user-to-user")["what"]
    new = copy.deepcopy(next(h for h in hreg["holds"] if h["id"] == "H64"))
    new.update(id="H70", what="a made-up new board")
    del new["census"]
    hreg["holds"].append(new)
    bpr["items"].append({"what": "a made-up new board", "status": "signed-off", "hold_ids": []})
    H, _, _ = _copies(monkeypatch, tmp_path, bpr=bpr, open_={osa})
    (tmp_path / "h.json").write_text(json.dumps(hreg), encoding="utf-8")
    monkeypatch.setattr(H, "REGISTER", tmp_path / "h.json")
    for hid in ("H70", "H41"):
        assert H.CENSUS_MISSING.format(ids="H70") in H.hold_release_refusals([hid]), hid
    #  CHANGED ON PURPOSE (wave 4 batch E landing, G122 review 1's finding): with every item signed off, the hold with
    #  no census facts is still refused itself (it was released by the lists alone); another hold is not
    H, _, _ = _copies(monkeypatch, tmp_path, bpr=bpr)
    monkeypatch.setattr(H, "REGISTER", tmp_path / "h.json")
    assert H.hold_release_refusals(["H70", "H41"]) == [H.HOLD_CENSUS_MISSING.format(hid="H70")]
    assert H.hold_release_refusals(["H41"]) == []
    gate = H.release_gate()
    assert gate["refused"] is True and gate["no_census"] == ["H70"] and gate["open"] == 0, gate["said"]


def test_g123_m9_a_row_item_whose_kind_was_edited_does_not_escape_the_matrix(monkeypatch, tmp_path):
    """Review 1: the Online Safety row's item with its kind edited away from "regulatory" and H64 dropped from its hold
    ids is still read against its row: open, it refuses every hold (H64 and H41 alike)."""
    bpr = _load("BEFORE_PUBLIC_RELEASE.json")
    it = _item(bpr, "uk-osa-user-to-user")
    it["kind"] = "other"
    it["hold_ids"] = [h for h in it["hold_ids"] if h != "H64"]
    H, _, _ = _copies(monkeypatch, tmp_path, bpr=bpr, open_={it["what"]})
    for hid in ("H64", "H41"):
        assert any(it["what"] in w for w in H.hold_release_refusals([hid])), hid


# ── M10 (review 2; review 1 holds M8 and M9) ──────────────────────────────────────────────────────────────────────────
def test_g123_m10_the_reviewer_checklist_and_ac02_name_the_core_gate():
    """wave4.md's draft row 4356 (G123): the reviewer checklist and the AC02 defeaters move with the gate. Review 2
    found the checklist (docs/OUTSIDE_REVIEWER_CHECKLIST.md) and AC02 unchanged."""
    check = (DOCS / "OUTSIDE_REVIEWER_CHECKLIST.md").read_text(encoding="utf-8")
    stays = " ".join(check.split("## What stays as it is", 1)[1].split())
    assert stays.startswith("Self-serve sign-up stays off. Even switched on, it is refused while the release gate "
                            "refuses the core (G123)"), stays[:160]
    assert "the reviewer's is a review account, which that gate does not ask" in stays, stays[:400]
    cases = {c["id"]: c for c in json.loads((DOCS / "ASSURANCE_CASES.json").read_text(encoding="utf-8"))["cases"]}
    assert any("G123" in d and "children's" in d for d in cases["AC02"]["defeaters"]), cases["AC02"]["defeaters"]
    assert any("G123" in d for d in cases["AC11"]["defeaters"]), cases["AC11"]["defeaters"]
