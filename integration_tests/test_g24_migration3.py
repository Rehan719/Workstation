"""G24 (merged round: BM-07 W3108, BM-08 W3109, BM-09 W3110, BM-14's SQLite source W3115 in part; P16.10-P16.12,
P16.17 in part). Migration 3: the authority register, the fidelity ledger, the equivalence matrix and the SQLite source.

One guard per absorbed brief (test_w3108_ for P16.10, test_w3109_ for P16.11, test_w3110_ for P16.12, test_w3115_ for
P16.17's SQLite part), each driving its ACCEPT clauses, a guard for the round's new stores in the one erasure journal,
and a static guard over every module the round wrote. Every SQLite file is made up here; every record is made up;
sign-in is turned on by monkeypatch in each test's own process; nothing leaves the machine."""
from __future__ import annotations

import ast
import asyncio
import datetime
import hashlib
import hmac
import json
import os
import pathlib
import sqlite3
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
G24_MODULES = ("authority.py", "fidelity.py", "equivalence.py", "sources/sql.py")


@pytest.fixture(autouse=True)
def _own_customer_list(monkeypatch, tmp_path):
    from agentic_core.migration import mandate as _m
    monkeypatch.setattr(_m, "customer_entities_path", lambda: tmp_path / "g24_customer_entities.json")


@pytest.fixture(autouse=True)
def _own_snapshots(monkeypatch, tmp_path):
    """A cutover takes A08's snapshot of the stores: each test keeps its snapshots in its own folder."""
    from agentic_core.ops import snapshots as SN
    monkeypatch.setattr(SN, "folder", lambda: tmp_path / "g24_snapshots")


@pytest.fixture
def _own_data_root(monkeypatch, tmp_path):
    """review 2 of merged round G30 - A08's snapshot copies the WHOLE data root, so a snapshot test run on the root the
    rest of the run shares meets whatever an earlier test left there (a store another guard made unreadable, another
    test's upload) and its verification can fail for a reason that is not its own. A test that takes a snapshot reads
    and writes a data root of its own under tmp_path, so it is the same test whatever ran before it in the process."""
    import dataclasses
    from agentic_core import config as _config
    root = tmp_path / "own_data_root"
    root.mkdir()
    monkeypatch.setattr(_config, "settings", dataclasses.replace(_config.settings, data_dir=str(root)))
    monkeypatch.setenv("DATA_DIR", str(root))
    monkeypatch.setenv("WORKSTATION_DATA_DIR", str(root))
    return root


@pytest.fixture(autouse=True)
def _leave_no_migration_records():
    """What a test here made under data/migrations/ (mandates, zones, keys, ledgers) is taken out when it ends, so no
    later test meets another test's mandate or a customer's file."""
    import shutil
    from agentic_core.migration import mandate as _m
    root = pathlib.Path(_m.root())
    before = {p for p in root.rglob("*")} if root.exists() else set()
    existed = root.exists()
    yield
    if not root.exists():
        return
    if not existed:
        shutil.rmtree(root, ignore_errors=True)
        return
    made = sorted((p for p in root.rglob("*") if p not in before), key=lambda p: len(p.parts), reverse=True)
    for p in made:
        if p.is_dir() and not p.is_symlink():
            shutil.rmtree(p, ignore_errors=True)
        elif p.exists() or p.is_symlink():
            p.unlink(missing_ok=True)


@pytest.fixture(scope="module")
def g24_client():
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


def _people(client, monkeypatch, tmp_path, tag, users=("b",), admins=("rep", "board", "filer")):
    from agentic_core.auth import core
    if not core._AUTH_DEPS_OK:
        pytest.skip("auth crypto deps not installed")
    store = tmp_path / f"{tag}_users.json"
    monkeypatch.setattr(core, "_USER_STORE", store)
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    run = uuid.uuid4().hex[:6]
    pw = f"{tag} a made-up password {run}"
    full = {k: f"{tag}-{k}-{run}" for k in tuple(users) + tuple(admins)}
    store.write_text(json.dumps({
        "admin": {"user_id": f"{tag}-admin-{run}", "username": "admin", "role": "admin", "password_source": "owner-set",
                  "hashed_password": core._pwd_ctx.hash(f"{tag} the admin's made-up password {run}"),
                  "created_at": "2026-11-29T00:00:00Z", "api_keys": []},
        **{n: {"user_id": f"{n}-id", "username": n, "role": "admin" if k in admins else "user",
               "hashed_password": core._pwd_ctx.hash(pw), "created_at": "2026-11-29T00:00:00Z", "api_keys": []}
           for k, n in full.items()}}), encoding="utf-8")
    monkeypatch.setenv("AUTH_ENABLED", "true")

    def sign_in(k):
        t = client.post("/api/v1/auth/token", data={"username": full[k], "password": pw})
        assert t.status_code == 200, (k, t.status_code, t.text[:200])
        return {"Authorization": f"Bearer {t.json()['access_token']}"}
    return full, sign_in


def _entity(owner_name, owner_id):
    from agentic_core.api import vsb as V
    vid = f"vsb-{uuid.uuid4().hex[:10]}"
    V._save_vsb({"vsb_id": vid, "name": f"G24 made-up business {vid[-4:]}", "owner_id": owner_name,
                 "owner_account_id": owner_id, "stage": "launch", "status": "operating",
                 "created_at": "2026-12-01T00:00:00Z"})
    return vid


def _in(days=0.0, hours=0.0):
    t = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=days, hours=hours)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _doc(vid=None):
    from agentic_core.migration import synthetic
    return {"entity_target": {"kind": "existing", "vsb_id": vid} if vid else {"kind": "new", "name": "G24 bakery"},
            "sources": [{"source_id": synthetic.make_source()["source_id"]}],
            "datasets": ["customers", "invoices"], "operations": ["read", "stage", "import"],
            "purposes": ["move the business's own records onto the platform"], "expires_at": _in(days=30),
            "basis_of_authority": "the business's sole director (as stated)"}


def _w464(monkeypatch, CC):
    async def _q(prompt, agent=None, **kw):
        return "[TWIN: PASS]" if agent == "cca_twin_prevalidation" else "[DECISION: APPROVED]"

    async def _qm(*a, **k):
        return {"output": await _q(*a, **k), "served_by": "test-stub", "is_external": False}
    monkeypatch.setattr(CC.gateway, "query", _q)
    monkeypatch.setattr(CC.gateway, "query_meta", _qm)
    real_ctx = CC.biobus.organism_context

    def _ctx():
        c = dict(real_ctx())
        c["composite_health"] = 0.87
        c["immune"] = {**(c.get("immune") or {}), "threat_level": "NOMINAL"}
        c["composite_health_measured_only"] = 0.87
        c["composite_health_measured_weight"] = c.get("composite_health_measured_weight") or 0.4
        c["mode_decidable"] = True
        return c
    monkeypatch.setattr(CC.biobus, "organism_context", _ctx)
    monkeypatch.setattr(CC, "_immune_threat", lambda: "NOMINAL")


def _signed_in_mandate(client, monkeypatch, tmp_path, tag):
    """Sign-in on: a representative (rep), a Board person (board), a filer and another person (b); rep's entity and
    mandate; approve(kind, args, ratify) files a Change Control record that rep decides and board ratifies."""
    from agentic_core.api import change_control as CC
    from agentic_core.migration import mandate as M
    from agentic_core.ops import approvals as A
    monkeypatch.setattr(A, "store_path", lambda: tmp_path / f"{tag}_approvals.json")
    monkeypatch.setenv(A.CAP_SETTING, "60")
    _w464(monkeypatch, CC)
    full, sign_in = _people(client, monkeypatch, tmp_path, tag)
    H = {k: sign_in(k) for k in ("rep", "board", "filer")}
    rep = {"username": full["rep"], "user_id": f"{full['rep']}-id", "role": "admin"}
    other = {"username": full["b"], "user_id": f"{full['b']}-id", "role": "user"}
    vid = _entity(full["rep"], rep["user_id"])
    mid = M.make(_doc(vid), by=rep)["mandate_id"]

    def approve(kind, args, ratify=False):
        r = client.post("/api/v1/ops/approvals", headers=H["filer"], json={
            "action_id": kind, "targets": [mid], "environment": A.machine_environment()[0],
            "expires_at": _in(hours=2), "args": args})
        assert r.status_code == 200, r.text[:400]
        cid = r.json()["cca_id"]
        body = {"override_decision": "approved", "reviewer_notes": f"{tag} a person's decision"}
        if ratify == "owner":
            body["owner_decision_acknowledged"] = True
        elif ratify:
            body["board_ratification_requested"] = True
        r = client.post(f"/api/v1/cca/{cid}/review", headers=H["rep"], json=body)
        assert r.status_code == 200, r.text[:400]
        if ratify is True:
            r = client.post(f"/api/v1/board/ratifications/{cid}", headers=H["board"],
                            json={"decision": "ratify", "notes": tag, "on_owner_direction": True})
            assert r.status_code == 200, r.text[:300]
        return cid

    def as_model(cid, by="cca_ai_model_marker"):
        c = CC._load_change(cid)
        for e in c["audit_trail"]:
            if e.get("event") == "approved":
                e["by"] = by
        (CC._CCA_STORE / f"{cid}.json").write_text(json.dumps(c), encoding="utf-8", newline="\n")
        return cid
    return {"mid": mid, "vid": vid, "rep": rep, "other": other, "full": full, "approve": approve,
            "as_model": as_model}


def _one_person_mandate():
    from agentic_core.config import single_user_owner
    from agentic_core.migration import mandate as M
    by = single_user_owner()
    return M.make(_doc(), by=by)["mandate_id"], by


MACHINES = ({"username": "biobus", "role": "admin", "user_id": "biobus-id"},
            {"username": "loop", "role": "loop", "user_id": "loop-id"},
            {"username": "mcp-client", "role": "admin", "user_id": "mcp-id", "account_kind": "mcp_client"})


# ══ W3108 (BM-07; P16.10) ══════════════════════════════════════════════════════════════════════════════════════════

def test_w3108_no_machine_cuts_over_a_stale_fence_is_refused_and_reversion_keeps_every_record(
        g24_client, monkeypatch, tmp_path, _own_data_root):
    """W3108 (BM-07, P16.10). ACCEPT:
    L1 a stale fencing token is refused (no last-write-wins), and so is a write from the side not holding authority;
    L2 "authorised" needs a person's migration.cutover (HIGH) ratified by the Board, bound to the function and its
       fences: no approval, an unratified one, a model's marker, the biobus, an approval for other fences and a reused
       approval are refused; no state is skipped; a machine (the biobus, a loop principal, an MCP client) never moves
       a function; another person is answered as an unknown mandate;
    L3 a verified A08 snapshot exists before each transfer and each reversion; a snapshot that does not verify stops
       the cutover and nothing moves;
    L4 reversion (a person's migration.cutover, direction revert, ratified) returns authority to the source, keeps
       every record Workstation wrote after the cutover and lists it for export; nothing is deleted;
    L5 no operation decommissions, deletes or writes to a source (the module read whole)."""
    from agentic_core.migration import authority as AU, execute as X
    from agentic_core.ops import snapshots as SN
    w = _signed_in_mandate(g24_client, monkeypatch, tmp_path, "w3108")
    mid, rep, approve = w["mid"], w["rep"], w["approve"]
    AU.register(mid, "invoice", by=rep)
    AU.register(mid, "customer", by=rep)
    AU.plan_function(mid, "issue invoices", ["invoice", "customer"], by=rep)
    #  review 1 of G24 - no type enters the register as Workstation's: authority reaches Workstation only by a transfer
    with pytest.raises(AU.Refused) as e:
        AU.register(mid, "payment", "workstation", by=rep)
    assert e.value.status == 403
    with pytest.raises(AU.Refused):
        AU.holder(mid, "payment")
    #  L1
    h = AU.holder(mid, "invoice")
    assert h == {"object_type": "invoice", "system_of_record": "source", "fence": 1}
    assert AU.admit_write(mid, "invoice", "source", 1, "ws-src-1")["fence"] == 1
    with pytest.raises(AU.StaleFence):
        AU.admit_write(mid, "invoice", "source", 0, "ws-src-2")
    with pytest.raises(AU.StaleFence):
        AU.admit_write(mid, "invoice", "source", True, "ws-src-2")
    with pytest.raises(AU.Refused):
        AU.admit_write(mid, "invoice", "workstation", 1, "ws-w-0")         # the side not holding authority
    #  L2 - nothing skipped, nothing by a machine, nothing without the HIGH approval
    with pytest.raises(AU.Refused):
        AU.advance(mid, "issue invoices", "verified", by=rep)
    for m in MACHINES:
        with pytest.raises(AU.Refused) as e:
            AU.advance(mid, "issue invoices", "staged", by=m)
        assert e.value.status in (403, 404), m
    for kind in ("mcp_client", "agent", "loop_principal"):                        # the representative's id, a machine
        with pytest.raises(AU.Refused) as e:
            AU.advance(mid, "issue invoices", "staged", by={**rep, "account_kind": kind})
        assert e.value.status == 403, kind
    with pytest.raises(AU.Refused) as e:
        AU.advance(mid, "issue invoices", "staged", by=w["other"])
    assert e.value.status == 404 and "no such mandate" in str(e.value)
    for to in ("staged", "verified", "parallel"):
        assert AU.advance(mid, "issue invoices", to, by=rep)["state"] == to
    with pytest.raises(AU.Refused):
        AU.advance(mid, "issue invoices", "authorised", by=rep)                    # no approval
    args = AU.cutover_args(mid, "issue invoices", "forward")
    assert args == {"function": "issue invoices", "direction": "forward", "object_types": ["customer", "invoice"],
                    "fences": {"customer": 1, "invoice": 1}}
    with pytest.raises(AU.Refused):
        AU.advance(mid, "issue invoices", "authorised", by=rep,
                   approval_id=approve("migration.cutover", args, ratify="owner"))    # never sent to the Board
    unratified = approve("migration.cutover", args, ratify="asked, not ratified")
    with pytest.raises(AU.Refused) as e:
        AU.advance(mid, "issue invoices", "authorised", by=rep, approval_id=unratified)
    assert "ratif" in str(e.value) or "does not hold" in str(e.value), str(e.value)
    for by in ("cca_ai_model_marker", "biobus"):
        cid = w["as_model"](approve("migration.cutover", args, ratify=True), by)
        with pytest.raises(AU.Refused) as e:
            AU.advance(mid, "issue invoices", "authorised", by=rep, approval_id=cid)
        assert "does not hold" in str(e.value), (by, str(e.value))
    other_fences = approve("migration.cutover", {**args, "fences": {"customer": 1, "invoice": 2}}, ratify=True)
    with pytest.raises(AU.Refused):
        AU.advance(mid, "issue invoices", "authorised", by=rep, approval_id=other_fences)
    revert_kind = approve("migration.cutover", {**args, "direction": "revert"}, ratify=True)
    with pytest.raises(AU.Refused):
        AU.advance(mid, "issue invoices", "authorised", by=rep, approval_id=revert_kind)
    assert AU.view(mid, rep)["functions"][0]["state"] == "parallel"
    good = approve("migration.cutover", args, ratify=True)
    assert AU.advance(mid, "issue invoices", "authorised", by=rep, approval_id=good)["state"] == "authorised"
    #  L3 - a snapshot that does not verify stops the transfer; nothing moves
    real_verify = SN.verify
    monkeypatch.setattr(SN, "verify", lambda sid, by="": {"snapshot": sid, "state": "failed", "why": "planted"})
    with pytest.raises(AU.Refused) as e:
        AU.advance(mid, "issue invoices", "transferred", by=rep)
    assert "did not verify" in str(e.value)
    assert AU.holder(mid, "invoice")["system_of_record"] == "source" and AU.holder(mid, "invoice")["fence"] == 1
    monkeypatch.setattr(SN, "verify", real_verify)
    before = set(SN._ids())
    f = AU.advance(mid, "issue invoices", "transferred", by=rep)
    snap = f["history"][-1]["snapshot"]
    assert snap["state"] == "verified" and snap["snapshot"] in set(SN._ids()) - before
    assert SN.manifest(snap["snapshot"])["verification"]["state"] == "verified"
    assert AU.holder(mid, "invoice") == {"object_type": "invoice", "system_of_record": "workstation", "fence": 2}
    #  L1 again: the source's write with the old fence is stale, and the source no longer holds authority
    with pytest.raises(AU.StaleFence):
        AU.admit_write(mid, "invoice", "source", 1, "ws-src-3")
    with pytest.raises(AU.Refused):
        AU.admit_write(mid, "invoice", "source", 2, "ws-src-3")
    with pytest.raises(AU.Refused):                                                 # the used approval
        AU.revert(mid, "issue invoices", good, by=rep)
    made_after = [f"ws-after-{i}" for i in range(3)]
    for ws in made_after:
        AU.admit_write(mid, "invoice", "workstation", 2, ws)
    AU.admit_write(mid, "customer", "workstation", 2, "ws-after-c")
    #  L4 - reversion: a person's HIGH approval, direction revert, bound to the current fences
    rargs = AU.cutover_args(mid, "issue invoices", "revert")
    assert rargs["fences"] == {"customer": 2, "invoice": 2}
    with pytest.raises(AU.Refused):
        AU.revert(mid, "issue invoices", approve("migration.cutover", rargs, ratify="asked"), by=rep)
    for m in MACHINES:
        with pytest.raises(AU.Refused):
            AU.revert(mid, "issue invoices", approve("migration.cutover", rargs, ratify=True), by=m)
    before = set(SN._ids())
    out = AU.revert(mid, "issue invoices", approve("migration.cutover", rargs, ratify=True), by=rep)
    assert out["history"][-1]["reverted"] is True and out["history"][-1]["snapshot"]["state"] == "verified"
    assert out["history"][-1]["snapshot"]["snapshot"] in set(SN._ids()) - before
    assert AU.holder(mid, "invoice") == {"object_type": "invoice", "system_of_record": "source", "fence": 3}
    kept = {r["ws_id"] for r in AU.export_list(mid, rep)}
    assert kept == set(made_after) | {"ws-after-c"}, kept
    writes = AU._read(mid)["writes"]
    assert {x["ws_id"] for x in writes} >= kept | {"ws-src-1"}, "a write record was dropped"
    from agentic_core.migration import crosswalk as XW
    with pytest.raises(XW.Refused) as e:
        AU.export_list(mid, w["other"])
    assert e.value.status == 404 and "no such mandate" in str(e.value)
    #  L5 - the module has no operation that decommissions, deletes or writes to a source
    src = (ROOT / "agentic_core" / "migration" / "authority.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    names = {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    assert not any(k in n.lower() for n in names for k in ("decommission", "delete", "drop", "remove", "purge",
                                                           "write_source", "push")), names
    assert not any(isinstance(n, ast.Attribute) and n.attr in ("unlink", "rmtree", "remove", "rmdir")
                   for n in ast.walk(tree))
    assert set(AU.STATES) == {"shadow", "staged", "verified", "parallel", "authorised", "transferred", "stabilised",
                              "accepted"} and len(AU.STATES) == 8
    assert X.KINDS.count("migration.cutover") == 1 and "migration.cutover" in X.HIGH_KINDS


# ══ W3109 (BM-08; P16.11) ══════════════════════════════════════════════════════════════════════════════════════════

def test_w3109_every_record_has_exactly_one_disposition_counted_by_identity_under_a_per_mandate_key(
        g24_client, monkeypatch, tmp_path, _own_data_root):
    """W3109 (BM-08, P16.11). ACCEPT:
    L1 a record with two dispositions or none fails; a disposition naming a record outside the source set fails;
    L2 counts reconcile exactly, by identity (a reference read twice is one record); a ledger whose parts do not add up
       (a member moved or doubled) is refused at the check; the report says "sampled n of N", never "complete", and
       sums exact decimals (a binary float refused);
    L3 an approved exclusion needs a person's migration.exclude bound to the excluded members: none, a model's
       marker, another set of members and a reused approval are refused;
    L4 the ledger holds no personal value (the made-up names and emails are nowhere in it); a digest is keyed by the
       mandate's secret key: not the plain sha256, not recomputable from the mandate's id (the crosswalk's too:
       FU-2714); the key is never in a snapshot;
    L5 erasing the whole mandate removes its key (no digest can be recomputed, none made again) and keeps the ledger's
       counts and the entity; a lineage record is the one type, ids and digests only."""
    from agentic_core.api import vsb as V
    from agentic_core.migration import crosswalk as XW, fidelity as FD, mandate as M, staging as ST
    from agentic_core.ops import snapshots as SN
    w = _signed_in_mandate(g24_client, monkeypatch, tmp_path, "w3109")
    mid, rep, approve = w["mid"], w["rep"], w["approve"]
    run = uuid.uuid4().hex[:6]
    people = [(f"Ada Madeup{run}", f"ada.{run}@example.invalid"), (f"Bo Madeup{run}", f"bo.{run}@example.invalid"),
              (f"Cy Madeup{run}", f"cy.{run}@example.invalid"), (f"Di Madeup{run}", f"di.{run}@example.invalid")]
    refs = [f"up-{run}:0:{i}" for i in range(1, 5)]
    rows = refs + [refs[0]]                                                     # one record read twice
    #  L1
    with pytest.raises(FD.Refused) as e:
        FD.account(mid, "crm", "s1", rows, {"operational": refs, "historical": refs[:1]}, by=rep)
    assert "two dispositions" in str(e.value)
    with pytest.raises(FD.Refused) as e:
        FD.account(mid, "crm", "s1", rows, {"operational": refs[:3]}, by=rep)
    assert "no disposition" in str(e.value)
    with pytest.raises(FD.Refused):
        FD.account(mid, "crm", "s1", rows, {"operational": refs + ["up-x:0:9"]}, by=rep)
    with pytest.raises(FD.Refused):
        FD.account(mid, "crm", "s1", rows, {"kept": refs}, by=rep)
    for m in MACHINES:
        with pytest.raises(FD.Refused):
            FD.account(mid, "crm", "s1", rows, {"operational": refs}, by=m)
    with pytest.raises(FD.Refused) as e:
        FD.account(mid, "crm", "s1", rows, {"operational": refs}, by={**rep, "account_kind": "mcp_client"})
    assert e.value.status == 403
    with pytest.raises(FD.Refused) as e:
        FD.account(mid, "crm", "s1", rows, {"operational": refs}, by=w["other"])
    assert e.value.status == 404
    #  L2
    lg = FD.account(mid, "crm", "s1", rows, {"operational": refs[:2], "historical": refs[2:3], "failed": refs[3:]},
                    by=rep)
    assert lg["count"] == 4 and sum(p["count"] for p in lg["dispositions"].values()) == 4
    assert lg["dispositions"]["operational"]["count"] == 2 and lg["dispositions"]["unresolved"]["count"] == 0
    bad = json.loads(json.dumps(lg))
    bad["dispositions"]["historical"]["members"].append(bad["dispositions"]["operational"]["members"][0])
    bad["dispositions"]["historical"]["count"] += 1
    with pytest.raises(FD.Refused):
        FD.check(bad)
    bad = json.loads(json.dumps(lg))                                          # the count and digest made to agree
    bad["dispositions"]["historical"]["members"].append(bad["dispositions"]["operational"]["members"][0])
    bad["dispositions"]["historical"]["count"] += 1
    bad["count"] = 5
    bad["source_set_digest"] = FD._set_digest([m for d in FD.DISPOSITIONS for m in bad["dispositions"][d]["members"]])
    with pytest.raises(FD.Refused) as e:
        FD.check(bad)
    assert "not disjoint" in str(e.value)
    bad = json.loads(json.dumps(lg))
    bad["dispositions"]["failed"] = {"count": 0, "members": []}
    with pytest.raises(FD.Refused):
        FD.check(bad)
    assert [x["ledger_id"] for x in FD.ledgers(mid, rep)] == [lg["ledger_id"]]
    src = [{"source_ref": r, "values": {"total": "12.50"}} for r in refs]
    rp = FD.reconcile(mid, src, src[:3], ["total"], sample=2)
    assert rp["counts"] == {"source": 4, "target": 3, "by": "identity"} and rp["reconciled"] is False
    assert rp["sums"]["total"] == {"source": "50.00", "target": "37.50", "equal": False}
    assert rp["values_checked"] == "sampled 2 of 3" and "complete" not in json.dumps(rp)
    assert rp["missing"] == [FD.member(mid, refs[3])]
    rp = FD.reconcile(mid, src, src, ["total"])
    assert rp["reconciled"] is True and rp["values_checked"] == "sampled 4 of 4" and "complete" not in json.dumps(rp)
    with pytest.raises(FD.Refused):
        FD.reconcile(mid, [{"source_ref": "a", "values": {"total": 0.1}}], [], ["total"])
    #  L3 - an approved exclusion is a person's
    disp = {"operational": refs[:2], "approved_exclusion": refs[2:]}
    with pytest.raises(FD.Refused):
        FD.account(mid, "crm", "s2", refs, disp, by=rep)
    xargs = FD.exclusion_args(mid, "crm", "s2", refs[2:])
    assert set(xargs) == {"ledger", "members_digest", "count"} and xargs["count"] == 2
    with pytest.raises(FD.Refused):
        FD.account(mid, "crm", "s2", refs, disp, by=rep,
                   approval_id=approve("migration.exclude", FD.exclusion_args(mid, "crm", "s2", refs[3:])))
    with pytest.raises(FD.Refused):
        FD.account(mid, "crm", "s2", refs, disp, by=rep, approval_id=w["as_model"](approve("migration.exclude", xargs)))
    cid = approve("migration.exclude", xargs)
    lg2 = FD.account(mid, "crm", "s2", refs, disp, by=rep, approval_id=cid)
    assert lg2["dispositions"]["approved_exclusion"]["count"] == 2 and lg2["approval_id"] == cid
    with pytest.raises(FD.Refused):
        FD.account(mid, "crm", "s2", refs, disp, by=rep, approval_id=cid)
    #  L4 - no personal value; keyed digests
    item, up = ST.new_upload(mid)
    up.parent.mkdir(parents=True, exist_ok=True)
    up.write_bytes(("name,email\n" + "".join(f"{n},{e}\n" for n, e in people)).encode("utf-8"))
    ST.land(mid, item, "w3109 made-up.csv", by=rep)
    zrefs = sorted(r["source_ref"] for r in ST.zone_records(mid, "raw"))
    FD.account(mid, "upload", item, zrefs, {"operational": zrefs}, by=rep)
    XW.resolve(mid, "crm", "person", "p-1", {"normalised_email": people[0][1]}, [], by=rep)
    led = FD._path(mid).read_text(encoding="utf-8")
    for n, e in people:
        assert n not in led and e not in led
    assert not any(r in led for r in refs + zrefs), "a source reference is in the ledger"
    d = FD.member(mid, refs[0])
    assert d != hashlib.sha256(refs[0].encode("utf-8")).hexdigest()
    assert d != hmac.new(mid.encode("utf-8"), refs[0].encode("utf-8"), hashlib.sha256).hexdigest()
    assert d in led
    k = XW._key(mid, "normalised_email", people[0][1])
    guess = hmac.new(f"{mid}|normalised_email".encode("utf-8"), people[0][1].encode("utf-8"),
                     hashlib.sha256).hexdigest()
    assert k != guess, "the crosswalk's digest can be recomputed from the mandate id (FU-2714)"
    kp = FD.key_path(mid)
    assert kp.is_file() and len(kp.read_bytes()) == FD.KEY_BYTES
    if os.name == "posix":
        assert (kp.stat().st_mode & 0o077) == 0
    snap = SN.take(by="w3109")["snapshot"]
    man = SN.manifest(snap)
    assert not any(r["path"].endswith(".key") for r in man["files"])
    assert any(o["path"] == f"migrations/keys/{mid}.key" for o in man["omitted"])
    #  L5 - the whole mandate's erasure removes the key and keeps the ledger and the entity
    ST.erase_mandate(mid, by=rep, reason="w3109 the whole mandate")
    assert not kp.exists()
    with pytest.raises(FD.KeyErased):
        FD.member(mid, refs[0])
    with pytest.raises(FD.KeyErased):
        FD.key(mid, create=True)
    with pytest.raises(FD.Refused):
        XW.resolve(mid, "crm", "person", "p-2", {"normalised_email": people[1][1]}, [], by=rep)
    assert not kp.exists(), "a key was made again after the mandate's erasure"
    kept = FD.ledgers(mid, rep)
    assert {x["ledger_id"] for x in kept} >= {lg["ledger_id"], lg2["ledger_id"]}
    assert all(x["count"] == 4 for x in kept if x["ledger_id"] in (lg["ledger_id"], lg2["ledger_id"]))
    assert V._load_vsb(w["vid"]) is not None and M.current(mid) is not None
    rec = FD.lineage(mid, lg["ledger_id"], rep)
    assert tuple(rec) == FD.LINEAGE_FIELDS and rec["note"] == FD.LINEAGE_NOTE
    assert rec["entity"]["source_set_digest"] == lg["source_set_digest"]
    assert not any(r in json.dumps(rec) for r in refs)
    with pytest.raises(FD.Refused):
        FD.check_lineage({**rec, "extra": 1})
    with pytest.raises(XW.Refused):
        FD.lineage(mid, lg["ledger_id"], w["other"])


# ══ W3110 (BM-09; P16.12) ══════════════════════════════════════════════════════════════════════════════════════════

def _register_file(tmp_path):
    reg = json.loads((ROOT / "docs" / "CAPABILITY_CENSUS.json").read_text(encoding="utf-8"))
    caps = [
        {"id": "route:POST /api/v1/economy/invoices", "kind": "route", "exists": True, "verified": ["test_w0_"]},
        {"id": "route:GET /api/v1/economy/unverified", "kind": "route", "exists": True, "verified": "none"},
        {"id": "route:GET /api/v1/economy/gone", "kind": "route", "exists": False, "verified": ["test_w0_"]},
        {"id": "resource:migration_reader_delimited", "kind": "resource", "exists": True, "verified": ["test_w3105_"]},
    ]
    p = tmp_path / "w3110_register.json"
    p.write_text(json.dumps({"functions": reg["functions"], "capabilities": caps}), encoding="utf-8", newline="\n")
    return p


def test_w3110_replace_needs_evidence_the_matrix_keeps_function_order_and_an_ai_only_proposes(
        g24_client, monkeypatch, tmp_path):
    """W3110 (BM-09, P16.12). ACCEPT:
    L1 REPLACE without evidence is refused: no run ids, a capability the register does not hold, one it holds but
       does not verify, one that does not exist; with a verified capability and runs it is decided;
    L2 the matrix is never ordered by a measure: rows come in the fixed function order whatever was decided, every
       function present; an order, a sort or a rank is refused; no row carries a score;
    L3 an AI's disposition stays proposed: a proposal is kept as proposed and never decides a row; a machine's
       decide is refused; another person is an unknown mandate;
    L4 migrating is not operating: issuing invoices is never REPLACEd by an import (the fixed pair list);
    L5 the matrix reads the ONE capability register: its function words are the census's own plus the two own words,
       and every area of the fixed table maps to one of them."""
    from agentic_core.migration import equivalence as EQ
    #  L5 against the real register first
    voc = EQ.vocabulary()
    census = json.loads((ROOT / "docs" / "CAPABILITY_CENSUS.json").read_text(encoding="utf-8"))
    assert voc == list(census["functions"]) + list(EQ.OWN_WORDS)
    assert all(word in voc for _, word in EQ.BUSINESS_FUNCTIONS)
    assert [w for _, w in EQ.BUSINESS_FUNCTIONS if w in EQ.OWN_WORDS] == list(EQ.OWN_WORDS)
    assert len({f for f, _ in EQ.BUSINESS_FUNCTIONS}) == len(EQ.BUSINESS_FUNCTIONS) >= 30
    monkeypatch.setattr(EQ, "register_path", lambda: _register_file(tmp_path))
    w = _signed_in_mandate(g24_client, monkeypatch, tmp_path, "w3110")
    mid, rep = w["mid"], w["rep"]
    ok_cap = "route:POST /api/v1/economy/invoices"
    #  L1
    with pytest.raises(EQ.Refused) as e:
        EQ.decide(mid, "issue invoices", "REPLACE", ok_cap, [], by=rep)
    assert "without evidence" in str(e.value)
    for cap in ("route:GET /api/v1/economy/unverified", "route:GET /api/v1/economy/gone", "route:not-in-register",
                None):
        with pytest.raises(EQ.Refused):
            EQ.decide(mid, "issue invoices", "REPLACE", cap, ["run-1"], by=rep)
    row = EQ.decide(mid, "issue invoices", "REPLACE", ok_cap, ["run-1"], "w3110 a made-up note", by=rep)
    assert row["status"] == "decided" and row["register"]["verified"] == ["test_w0_"]
    #  L4 - the fixed pairs
    with pytest.raises(EQ.Refused) as e:
        EQ.decide(mid, "issue invoices", "REPLACE", "resource:migration_reader_delimited", ["run-2"], by=rep)
    assert "never satisfied by imported invoices" in str(e.value)
    assert ("issue invoices", "imported invoices") in EQ.NEVER_SATISFIED_BY
    assert EQ.decide(mid, "documents and files", "REPLACE", "resource:migration_reader_delimited", ["run-3"],
                     by=rep)["status"] == "decided"
    #  L3 - an AI proposes only
    for m in MACHINES:
        with pytest.raises(EQ.Refused):
            EQ.decide(mid, "run payroll", "RETAIN", by=m)
        p = EQ.propose(mid, "run payroll", "REPLACE", ok_cap, [], by=rep, suggested_by=m["username"])
        assert p["status"] == "proposed" and p["suggested_by"] == m["username"]
    for kind in ("mcp_client", "agent", "loop_principal"):
        with pytest.raises(EQ.Refused) as e:
            EQ.decide(mid, "run payroll", "RETAIN", by={**rep, "account_kind": kind})
        assert e.value.status == 403, kind
    p = EQ.propose(mid, "bank and cash", "ARCHIVE", by=rep, suggested_by="native model")
    assert p["status"] == "proposed"
    with pytest.raises(EQ.Refused) as e:
        EQ.decide(mid, "run payroll", "RETAIN", by=w["other"])
    assert e.value.status == 404
    EQ.decide(mid, "customers and contacts", "RETAIN", by=rep)
    #  L2
    mx = EQ.matrix(mid, rep)
    assert [r["function"] for r in mx] == [f for f, _ in EQ.BUSINESS_FUNCTIONS]
    by_f = {r["function"]: r for r in mx}
    assert by_f["run payroll"]["status"] == "undecided" and by_f["run payroll"]["proposals"] == len(MACHINES)
    assert by_f["bank and cash"]["status"] == "undecided" and by_f["issue invoices"]["status"] == "decided"
    for asked in ({"order": "disposition"}, {"sort": "evidence"}, {"rank": True}, {"order_by": "score"}):
        with pytest.raises(EQ.Refused):
            EQ.matrix(mid, rep, **asked)
    assert not any(k in json.dumps(mx).lower() for k in ("score", "rank", "maturity", "percent"))
    from agentic_core.migration import crosswalk as XW
    with pytest.raises(XW.Refused):
        EQ.matrix(mid, w["other"])
    with pytest.raises(EQ.Refused):
        EQ.decide(mid, "not a function", "RETAIN", by=rep)
    with pytest.raises(EQ.Refused):
        EQ.decide(mid, "run payroll", "MAYBE", by=rep)


def test_w3110_only_the_person_holding_authority_on_a_mandate_proposes_and_a_mandate_keeps_a_bounded_number(
        g24_client, monkeypatch, tmp_path):
    """Landing G24 - propose() let any caller add to any mandate without limit. Now: L1 another person (and a person
    of another mandate) is answered as an unknown mandate and nothing is kept; L2 a machine, even on the
    representative's own account, is refused (403); L3 the representative enters a model's suggestion, kept as
    proposed and naming the model; L4 a mandate keeps at most PROPOSALS_MOST proposals, the next refused (409) and
    nothing added."""
    from agentic_core.migration import equivalence as EQ
    monkeypatch.setattr(EQ, "register_path", lambda: _register_file(tmp_path))
    w = _signed_in_mandate(g24_client, monkeypatch, tmp_path, "w3110p")
    mid, rep = w["mid"], w["rep"]

    def kept():
        return len(EQ._read(mid)["proposals"])
    for who in (w["other"],) + MACHINES:
        with pytest.raises(EQ.Refused) as e:
            EQ.propose(mid, "run payroll", "ARCHIVE", by=who)
        assert e.value.status == 404, who
    for kind in ("mcp_client", "agent", "loop_principal"):
        with pytest.raises(EQ.Refused) as e:
            EQ.propose(mid, "run payroll", "ARCHIVE", by={**rep, "account_kind": kind})
        assert e.value.status == 403, kind
    with pytest.raises(EQ.Refused) as e:
        EQ.propose(str(uuid.uuid4()), "run payroll", "ARCHIVE", by=rep)
    assert e.value.status == 404
    assert kept() == 0
    p = EQ.propose(mid, "run payroll", "ARCHIVE", by=rep, suggested_by="native model")
    assert p["status"] == "proposed" and p["suggested_by"] == "native model"
    with pytest.raises(EQ.Refused):
        EQ.propose(mid, "run payroll", "ARCHIVE", by=rep, suggested_by="x" * 81)
    assert isinstance(EQ.PROPOSALS_MOST, int) and 32 <= EQ.PROPOSALS_MOST <= 1000
    monkeypatch.setattr(EQ, "PROPOSALS_MOST", 3)
    EQ.propose(mid, "bank and cash", "ARCHIVE", by=rep)
    EQ.propose(mid, "bank and cash", "RETAIN", by=rep)
    with pytest.raises(EQ.Refused) as e:
        EQ.propose(mid, "bank and cash", "DEFER", by=rep)
    assert e.value.status == 409
    assert kept() == 3


# ══ W3115 (BM-14, the SQLite part; P16.17) ═════════════════════════════════════════════════════════════════════════

def _sqlite(path, build):
    con = sqlite3.connect(str(path))
    try:
        build(con)
        con.commit()
    finally:
        con.close()
    return path


def _crm(con, n=5):
    con.execute("CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT, total TEXT, photo BLOB, "
                "shout TEXT GENERATED ALWAYS AS (upper(name)) VIRTUAL)")
    con.executemany("INSERT INTO customers (id, name, total, photo) VALUES (?, ?, ?, ?)",
                    [(i, f"Made-up customer {i}", f"{i}.50", b"\x00\x01\x02") for i in range(1, n + 1)])
    con.execute("CREATE TABLE audit (n INTEGER)")
    con.execute("CREATE VIEW v_customers AS SELECT id, name FROM customers")
    con.execute("CREATE TRIGGER t_audit AFTER INSERT ON customers BEGIN INSERT INTO audit VALUES (1); END")


def _upload(mid, by, name, data):
    from agentic_core.migration import staging as ST
    item, p = ST.new_upload(mid)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return ST.land(mid, item, name, by=by)


class _Spy:
    def __init__(self):
        self.calls = []

    def execute(self, *a, **k):
        self.calls.append(a)
        raise AssertionError("the driver was reached")

    def set_progress_handler(self, *a):
        pass


def test_w3115_the_sqlite_source_opens_read_only_runs_no_stored_code_is_bounded_and_pauses_on_a_regression(
        monkeypatch, tmp_path):
    """W3115 (BM-14, P16.17, the SQLite part). ACCEPT:
    L1 a write statement is refused BEFORE it reaches the driver (UPDATE, a second statement, ATTACH, a PRAGMA,
       load_extension): the driver is never called; a statement is one SELECT built from the catalogue;
    L2 the file opens read only (uri mode=ro, immutable): its bytes are unchanged after every read; ATTACH, a write and
       an extension are refused by the connection itself; a view, a trigger and a virtual table are never run (not
       inspected, with the reason); a generated column is never selected; a blob is never read as text;
    L3 bounded in rows, bytes and time (each limit drives the object "not inspected" or the file refused);
    L4 the path is under the mandate's raw zone only: "..", an absolute path, a backslash, quarantine and a link are
       refused; no credential is taken;
    L5 a cursor regression (the newest value below the checkpoint, or the rows falling) PAUSES the source for a person:
       reading stays refused until a person resumes it; a machine cannot resume it; the checkpoint is kept;
    L6 the product's lock is byte-identical: no SQL driver is in poetry.lock or imported under agentic_core;
    L7 a SQLite upload lands, is screened (magic bytes) and read into the raw zone through the contract."""
    from agentic_core.migration import contract as C, mandate as M, screens as SC, staging as ST
    from agentic_core.migration.sources import sql as SQ
    mid, by = _one_person_mandate()
    #  L1
    for bad in ("UPDATE customers SET name = 'x'", "SELECT 1; DELETE FROM customers", "ATTACH DATABASE 'x' AS y",
                "PRAGMA writable_schema=ON", "SELECT load_extension('x')", "INSERT INTO audit VALUES (1)",
                "  delete from customers", "WITH x AS (SELECT 1) DELETE FROM customers"):
        spy = _Spy()
        with pytest.raises(SQ.Refused):
            SQ._run(spy, bad)
        assert spy.calls == [], bad
    assert SQ.statement('SELECT "rowid", "a" FROM "main"."t" LIMIT 5').startswith("SELECT")
    #  L7 + L2 - an upload read through staging
    db = _sqlite(tmp_path / "crm.sqlite", _crm)
    data = db.read_bytes()
    it = _upload(mid, by, "crm made-up.sqlite", data)
    assert it["zone"] == "raw" and it["verdict"] == "pass", it
    objs = {o["object"]: o for o in it["objects"]}
    assert objs["crm made-up.sqlite!customers"]["records"] == 5
    assert objs["crm made-up.sqlite!audit"]["state"] == "empty"
    assert objs["crm made-up.sqlite!v_customers"]["inspected"] is False and "stored code" in \
        objs["crm made-up.sqlite!v_customers"]["reason"]
    assert objs["crm made-up.sqlite!t_audit"]["inspected"] is False
    recs = [r for r in ST.zone_records(mid, "raw") if r["object"].endswith("!customers")]
    assert len(recs) == 5 and all("shout" not in r["values"] for r in recs)
    assert all(r["values"]["photo"] == "(a blob of 3 bytes, not read)" for r in recs)
    rel = recs[0]["file"]
    path = SQ.path_of(mid, rel)
    assert path.read_bytes() == data
    seen = {"connect": [], "ext": [], "auth": 0, "progress": 0}

    class _Rec(sqlite3.Connection):
        def enable_load_extension(self, on):
            seen["ext"].append(on)
            return super().enable_load_extension(on)

        def set_authorizer(self, fn):
            seen["auth"] += 1
            return super().set_authorizer(fn)

        def set_progress_handler(self, fn, n):
            seen["progress"] += int(fn is not None)
            return super().set_progress_handler(fn, n)
    real_connect = sqlite3.connect

    def _connect(*a, **k):
        seen["connect"].append((a, dict(k)))
        return real_connect(*a, factory=_Rec, **k)
    monkeypatch.setattr(SQ.sqlite3, "connect", _connect)
    spied = SQ.open_readonly(path)
    try:
        assert SQ.catalogue(spied)
    finally:
        spied.close()
    monkeypatch.setattr(SQ.sqlite3, "connect", real_connect)
    (uri,), kw = seen["connect"][0]
    assert uri.startswith("file:") and uri.endswith("?mode=ro&immutable=1") and kw.get("uri") is True, (uri, kw)
    assert seen["ext"] == [False] and seen["auth"] == 1 and seen["progress"] >= 1, seen
    wrong = _upload(mid, by, "not a database.sqlite", b"name\nmade-up\n")
    assert wrong["zone"] == "quarantine" and "SQLite" in " ".join(wrong["reasons"])
    src = SQ.SqliteSource(mid, {"path": rel, "source": "crm", "cursors": {"customers": "id"}})
    d = C.admit(src)
    assert d["capabilities"]["attachments"] is False and d["limitations"]
    with pytest.raises(C.Refused):
        C.call(src, "read_attachment", "x")
    assert {r["table"] for r in C.call(src, "schema")} == {"customers", "audit"}
    assert C.call(src, "estimate") == {"customers": 5, "audit": 0}
    assert len(C.call(src, "read_batch", "customers")) == 5
    states = {x["object"]: x["state"] for x in C.call(src, "discover")}
    assert states["crm!v_customers"] == "not inspected" and states["crm!customers"] == "not known"
    con = SQ.open_readonly(path)
    try:
        for stmt in ("ATTACH DATABASE ':memory:' AS other", "INSERT INTO audit VALUES (1)",
                     "UPDATE customers SET name = 'x'", "CREATE TABLE x (a)", "SELECT * FROM v_customers",
                     "PRAGMA writable_schema=ON", "DELETE FROM customers"):
            with pytest.raises(sqlite3.DatabaseError):
                con.execute(stmt).fetchall()
        with pytest.raises(Exception):
            con.load_extension("made_up_extension")
    finally:
        con.close()
    src.close()
    assert path.read_bytes() == data, "the customer's file changed"
    #  L3 - rows, bytes, time
    monkeypatch.setattr(SQ, "ROWS_MAX", 3)
    insp, got = SQ.read_upload(db, "crm", "r")
    assert next(i for i in insp if i["object"] == "crm!customers")["inspected"] is False and not any(
        r["object"] == "crm!customers" for r in got)
    #  review 1 of G24 - the rows bound is the whole file's: tables each under ROWS_MAX but over it together are not
    #  all read (each table counted before a row of it is fetched)
    many = _sqlite(tmp_path / "many.sqlite", lambda c: [(c.execute(f"CREATE TABLE t{k} (a)"),
                                                         c.executemany(f"INSERT INTO t{k} VALUES (?)",
                                                                       [(i,) for i in range(3)])) for k in range(4)])
    monkeypatch.setattr(SQ, "ROWS_MAX", 7)
    insp, got = SQ.read_upload(many, "many", "r")
    assert len(got) <= 7 and len(got) == 6, len(got)
    over = [i for i in insp if i["inspected"] is False]
    assert len(over) == 2 and all(i.get("limit") == "rows" and "together" in i["reason"] for i in over), insp
    monkeypatch.setattr(SQ, "ROWS_MAX", 1_000_000)
    monkeypatch.setattr(SQ, "SQLITE_BYTES_MAX", 100)
    with pytest.raises(SQ.Refused):
        SQ.open_readonly(db)
    monkeypatch.setattr(SQ, "SQLITE_BYTES_MAX", 250 * 1024 * 1024)
    big = _sqlite(tmp_path / "big.sqlite", lambda c: (c.execute("CREATE TABLE t (a)"),
                                                     c.executemany("INSERT INTO t VALUES (?)",
                                                                   [(i,) for i in range(20000)])))
    monkeypatch.setattr(SQ, "TIME_BUDGET_S", 0.0)
    monkeypatch.setattr(SQ, "PROGRESS_EVERY", 1)
    insp, got = SQ.read_upload(big, "big", "r")
    assert insp and all(i["inspected"] is False for i in insp) and got == [], insp
    monkeypatch.setattr(SQ, "TIME_BUDGET_S", 30.0)
    monkeypatch.setattr(SQ, "PROGRESS_EVERY", 1_000)
    #  L4 - the path
    assert M.zone_path(mid, "staging.json").is_file()
    held_file = f"quarantine/files/{wrong['file']}"
    assert M.zone_path(mid, *held_file.split("/")).is_file()
    for bad in ("raw/../staging.json", "/etc/passwd", "raw\\files\\x", held_file, "raw//x", "C:/x.sqlite",
                "raw/files/../../staging.json", str(path)):
        with pytest.raises(SQ.Refused):
            SQ.path_of(mid, bad)
    if hasattr(os, "symlink"):
        link = M.zone_path(mid, "raw", "files", "linked.sqlite")
        try:
            os.symlink(path, link)
        except OSError:
            link = None
        if link is not None:
            with pytest.raises(SQ.Refused):
                SQ.path_of(mid, "raw/files/linked.sqlite")
            link.unlink()
    with pytest.raises(SQ.Refused):
        SQ.SqliteSource(mid, {"path": rel, "password": "made-up"})
    with pytest.raises(SQ.Refused):
        SQ.SqliteSource(mid, {"path": rel, "sql": "SELECT 1"})
    #  L5 - cursors
    live = M.zone_path(mid, *rel.split("/"))
    src = SQ.SqliteSource(mid, {"path": rel, "source": "crm", "cursors": {"customers": "id"}})
    assert len(src.read_changes("customers")) == 5
    src.checkpoint("customers")
    src.close()
    w = sqlite3.connect(str(live))
    w.execute("INSERT INTO customers (id, name, total) VALUES (6, 'Made-up customer 6', '6.50')")
    w.commit()
    w.close()
    src = SQ.SqliteSource(mid, {"path": rel, "source": "crm", "cursors": {"customers": "id"}})
    got = src.read_changes("customers")
    assert [r["values"]["id"] for r in got] == [6]
    src.checkpoint("customers")
    src.close()
    w = sqlite3.connect(str(live))
    w.execute("DELETE FROM customers WHERE id >= 5")
    w.commit()
    w.close()
    src = SQ.SqliteSource(mid, {"path": rel, "source": "crm", "cursors": {"customers": "id"}})
    with pytest.raises(SQ.Paused) as e:
        src.read_changes("customers")
    assert "backwards" in str(e.value)
    src.close()
    st = SQ._cursors_read(mid)["crm|customers"]
    assert st["checkpoint"]["value"] == 6 and st["paused"]["for"] == "a person"
    w = sqlite3.connect(str(live))                                       # the rows come back: still paused
    w.executemany("INSERT INTO customers (id, name, total) VALUES (?, ?, ?)",
                  [(5, "Made-up customer 5", "5.50"), (6, "Made-up customer 6", "6.50")])
    w.commit()
    w.close()
    src = SQ.SqliteSource(mid, {"path": rel, "source": "crm", "cursors": {"customers": "id"}})
    with pytest.raises(SQ.Paused) as e:
        src.read_changes("customers")
    assert "paused for a person" in str(e.value)
    for m in MACHINES:
        with pytest.raises(SQ.Refused):
            SQ.resume(mid, "crm", "customers", by=m, reason="a machine")
    with pytest.raises(SQ.Paused):
        src.read_changes("customers")
    SQ.resume(mid, "crm", "customers", by=by, reason="w3115 a person looked")
    assert SQ._cursors_read(mid)["crm|customers"]["checkpoint"]["value"] == 6, "the checkpoint was reset"
    assert src.read_changes("customers") == [], "a resume read again from the start"
    src.close()
    #     the rows falling (the newest value unchanged)
    db2 = _sqlite(tmp_path / "fall.sqlite", _crm)
    it2 = _upload(mid, by, "fall made-up.sqlite", db2.read_bytes())
    rel2 = next(r["file"] for r in ST.zone_records(mid, "raw") if r.get("file", "").startswith("raw/files/"
                                                                                               + it2["item_id"]))
    src = SQ.SqliteSource(mid, {"path": rel2, "source": "fall", "cursors": {"customers": "id"}})
    src.read_changes("customers")
    src.checkpoint("customers")
    src.close()
    w = sqlite3.connect(str(M.zone_path(mid, *rel2.split("/"))))
    w.execute("DELETE FROM customers WHERE id = 2")
    w.commit()
    w.close()
    src = SQ.SqliteSource(mid, {"path": rel2, "source": "fall", "cursors": {"customers": "id"}})
    with pytest.raises(SQ.Paused) as e:
        src.read_changes("customers")
    assert "fell" in str(e.value)
    src.close()
    #  L6 - the lock
    lock = (ROOT / "poetry.lock").read_text(encoding="utf-8").lower()
    for drv in ("pg8000", "pymysql", "psycopg", "mysqlclient", "mysql-connector", "asyncpg", "aiomysql"):
        assert f'name = "{drv}"' not in lock, drv
    for f in (ROOT / "agentic_core").rglob("*.py"):
        t = f.read_text(encoding="utf-8", errors="replace")
        for n in ast.walk(ast.parse(t)) if any(d in t for d in ("pg8000", "pymysql", "psycopg")) else ():
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                mods = [a.name for a in n.names] + ([n.module] if isinstance(n, ast.ImportFrom) and n.module else [])
                assert not any(m.split(".")[0] in ("pg8000", "pymysql", "psycopg", "psycopg2") for m in mods), f
    sq = ast.parse((ROOT / "agentic_core" / "migration" / "sources" / "sql.py").read_text(encoding="utf-8"))
    mods = {a.name.split(".")[0] for n in ast.walk(sq) if isinstance(n, ast.Import) for a in n.names}
    mods |= {str(n.module).split(".")[0] for n in ast.walk(sq) if isinstance(n, ast.ImportFrom)}
    assert mods <= {"__future__", "datetime", "hashlib", "os", "pathlib", "re", "sqlite3", "time", "typing",
                    "agentic_core", "json"}, mods
    assert SC.SQLITE_KINDS == SQ.EXTENSIONS and SC.SQLITE_MAGIC == SQ.MAGIC


# ══ the round's new stores in the one erasure journal ═════════════════════════════════════════════════════════════

def test_g24_the_new_stores_are_rows_of_the_one_erasure_journal_and_a_restore_never_brings_a_key_back(
        monkeypatch, tmp_path):
    """The fidelity key, the equivalence matrix's notes and the SQLite checkpoints are rows of the one erasure
    journal's table (erase_person.SUBJECT_HOOKS), never erasers beside it: a whole mandate's erasure removes the key,
    blanks the notes and the checkpoints, and is journalled; a key put back (as a disk restore would) is removed
    again by the replay; one subject's erasure never touches the key."""
    from agentic_core.auth import erase_person as EP
    from agentic_core.migration import equivalence as EQ, fidelity as FD, mandate as M, staging as ST
    from agentic_core.migration.sources import sql as SQ
    assert EP.SUBJECT_HOOKS["migrations/fidelity"][2] == "agentic_core.migration.fidelity:erase_hook"
    assert EP.SUBJECT_HOOKS["migrations/equivalence"][2] == "agentic_core.migration.equivalence:erase_hook"
    assert EP.SUBJECT_HOOKS["migrations/sql_cursors"][2] == "agentic_core.migration.sources.sql:erase_hook"
    assert not set(EP.SUBJECT_HOOKS) & set(EP.HOOKS)
    assert EP.held() is None
    mid, by = _one_person_mandate()
    k = FD.key(mid, create=True)
    db = _sqlite(tmp_path / "crm.sqlite", _crm)
    _upload(mid, by, "crm made-up.sqlite", db.read_bytes())
    rel = next(r["file"] for r in ST.zone_records(mid, "raw"))
    src = SQ.SqliteSource(mid, {"path": rel, "source": "crm", "cursors": {"customers": "id"}})
    src.read_changes("customers")
    src.checkpoint("customers")
    src.close()
    EQ.decide(mid, "customers and contacts", "RETAIN", note="g24 a made-up note naming nobody", by=by)
    ref = next(r["source_ref"] for r in ST.zone_records(mid, "raw"))
    ST.erase_subject(mid, [ref], by=by, reason="g24 one made-up subject")
    assert FD.key_path(mid).read_bytes() == k, "one subject's erasure touched the key"
    ST.erase_mandate(mid, by=by, reason="g24 the whole mandate")
    assert not FD.key_path(mid).exists()
    assert EQ._read(mid)["rows"]["customers and contacts"]["note"] == "(erased)"
    assert SQ._cursors_read(mid)["crm|customers"]["checkpoint"]["value"] == "(erased)"
    lines = [e for e in EP.read_journal(strict=True) if e.get("mandate_id") == mid and e.get("event") ==
             "subject_erased"]
    assert lines[-1]["extent"] == "mandate" and lines[-1]["counts"]["migrations/fidelity"] == 1, lines[-1]
    assert lines[-1]["counts"]["migrations/equivalence"] == 1 and lines[-1]["counts"]["migrations/sql_cursors"] == 1
    FD.key_path(mid).write_bytes(k)                                       # a disk restore brings the key back
    rep = EP.replay(via="g24 disk restore")
    assert rep["stopped"] is None and rep["held"] is None, rep
    assert not FD.key_path(mid).exists() and lines[-1]["id"] in rep["erased_again"]
    assert M.current(mid) is not None


# ══ the registrations and the static guard ════════════════════════════════════════════════════════════════════════

def test_g24_the_sqlite_reader_is_a_barred_registration_and_no_module_the_round_wrote_runs_code_or_reaches_out():
    """The SQLite source is one Resource Fabric registration (customer_import, barred, off every MCP surface, started
    by no handler branch). Every module G24 wrote under agentic_core/migration/: no eval, exec, compile or __import__;
    no subprocess, socket, urllib, requests, httpx or pickle; no gateway, orchestrator or native AI import; no switch
    named or set; every text file it opens for writing says its encoding and newline="\\n"; no tracked file it wrote
    names a person, an address or a home path."""
    from agentic_core.ai import data_class as DC
    from agentic_core.api import resource_fabric as RF
    from agentic_core.mcp import exclusions as EX
    row = RF._BY_ID["migration_reader_sqlite"]
    assert row["resource_class"] == "migration" and RF._CONTRACT["migration_reader_sqlite"]["data_class"] == \
        "customer_import" and "customer_import" in DC.BARRED
    assert "migration_reader_sqlite" in EX.EXCLUDED
    base = ROOT / "agentic_core" / "migration"
    banned_calls = {"eval", "exec", "compile", "__import__"}
    banned_mods = ("subprocess", "socket", "urllib", "requests", "httpx", "pickle", "marshal", "shelve", "ctypes")
    switches = ("AUTH_ENABLED", "SELF_SERVE_SIGNUP", "AI_ALLOW_" + "EXTERNAL", "REAL_MONEY_ENABLED",
                "SOLE_TRADER_PACK_ENABLED", "MIGRATION_PULL_ENABLED")
    for rel in G24_MODULES:
        text = (base / rel).read_text(encoding="utf-8")
        assert "\r\n" not in text, rel
        assert not any(s in text for s in switches), (rel, "names a switch")
        assert "@" not in text.replace("@property", ""), (rel, "an address")
        assert "/home/" not in text and "C:\\Users" not in text, rel
        for n in ast.walk(ast.parse(text)):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
                assert n.func.id not in banned_calls, (rel, n.func.id)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
                assert n.func.attr not in ("executescript", "load_extension", "create_function", "backup"), \
                    (rel, n.func.attr)
            if isinstance(n, ast.Attribute):
                assert n.attr not in ("environ", "putenv", "literal_eval", "system", "popen"), (rel, n.attr)
            names = ([a.name for a in n.names] if isinstance(n, ast.Import) else
                     [str(n.module or "")] + [a.name for a in n.names] if isinstance(n, ast.ImportFrom) else [])
            for x in names:
                assert not x.startswith(banned_mods), (rel, x)
                assert not any(k in x for k in ("gateway", "orchestrator", "ai.native")), (rel, x)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "open":
                mode = n.args[1].value if len(n.args) > 1 and isinstance(n.args[1], ast.Constant) else "r"
                kw = {k.arg: k.value for k in n.keywords}
                if "b" not in str(mode):
                    assert "encoding" in kw, (rel, n.lineno, "text opened without an encoding")
                    if "w" in str(mode) or "a" in str(mode):
                        assert isinstance(kw.get("newline"), ast.Constant) and kw["newline"].value == "\n", (rel,
                                                                                                              n.lineno)
    sq = (base / "sources" / "sql.py").read_text(encoding="utf-8")
    assert "mode=ro&immutable=1" in sq and "uri=True" in sq and "enable_load_extension(False)" in sq
    assert "set_authorizer" in sq and "set_progress_handler" in sq and "trusted_schema=OFF" in sq


def test_g24_review1_resource_fabric_keeps_its_line_endings():
    """Review 1 of G24: the round's twelve added lines rewrote all of agentic_core/api/resource_fabric.py from CRLF
    to LF (every line changed, every parallel round's edit of the file a conflict). The file keeps CRLF throughout."""
    b = (ROOT / "agentic_core" / "api" / "resource_fabric.py").read_bytes()
    assert b.count(b"\r\n") == b.count(b"\n") > 4000
