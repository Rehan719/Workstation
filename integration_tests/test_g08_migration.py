"""G08 (merged round: BM-01 W3129, BM-02 W3103, BM-03 W3104 with the administrator's grant path; P16.1-P16.4, P16.33).
Migration 1: the charter's mandate, synthetic only, the customer_import class and the upload ticket; execution under
authority; the administrator census, one helper, FU-2185's four readings; the access grant (the Owner's ruling of
6 Dec 2026, about 23:00: consented by the customer for up to 7 days, or an emergency read for up to 4 hours with the
customer alerted and the Board's review after; every access logged and shown to the customer; no machine approves).

One guard per absorbed brief (test_w3129_, test_w3103_, test_w3104_), each driving its ACCEPT clauses. Made-up people
and entities only; sign-in is turned on by monkeypatch in each test's own process; nothing leaves the machine."""
from __future__ import annotations

import ast
import datetime
import json
import pathlib
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def _own_customer_list(monkeypatch, tmp_path):
    """Each test's own list of customer businesses (the fix of PR 479's CI). The list is append-only and the data root
    is shared by the whole serial run, so an entity a test made a customer stayed one for every later test: an
    administrator's every-row listings (test_w1705's ledger count) then left out the rows these tests planted for it."""
    from agentic_core.migration import mandate as _m
    monkeypatch.setattr(_m, "customer_entities_path", lambda: tmp_path / "g08_customer_entities.json")


@pytest.fixture(autouse=True)
def _leave_no_migration_records():
    """The migration stores (data/migrations/: mandates, synthetic sources, staging zones and the uploads held in
    quarantine and raw) sit under the data root the whole serial run shares. What a test here made in them is taken
    out when it ends, so no later test meets another test's mandates or a customer's held upload (test_w2114_'s
    snapshot verification read a quarantined upload G16's tests left behind)."""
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
def g08_client():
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


def _people(client, monkeypatch, tmp_path, tag, users=("a", "b"), admins=("adm",)):
    """A made-up users store (sign-in on by monkeypatch): the platform's admin, the administrators and people named."""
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


def _same(ra, rn, a_id, n_id, what):
    """Another's id answered exactly as an id that names none: status, body (ids read out) and headers."""
    assert ra.status_code == rn.status_code, (what, ra.status_code, rn.status_code, ra.text[:200])
    assert ra.text.replace(str(a_id), "<ID>") == rn.text.replace(str(n_id), "<ID>"), (what, ra.text[:300], rn.text[:300])
    per_call = ("content-length", "x-request-id")
    ha = {k.lower(): (v if k.lower() not in per_call else "~") for k, v in ra.headers.items()}
    hn = {k.lower(): (v if k.lower() not in per_call else "~") for k, v in rn.headers.items()}
    assert ha == hn, (what, ha, hn)


def _entity(owner_name, owner_id, **extra):
    from agentic_core.api import vsb as V
    vid = f"vsb-{uuid.uuid4().hex[:10]}"
    V._save_vsb({"vsb_id": vid, "name": f"G08 made-up business {vid[-4:]}", "owner_id": owner_name,
                 "owner_account_id": owner_id, "stage": "launch", "status": "operating",
                 "created_at": "2026-12-01T00:00:00Z", **extra})
    return vid


def _in(days=0.0, hours=0.0):
    t = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=days, hours=hours)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _doc(vid=None, sources=None, **over):
    from agentic_core.migration import synthetic
    return {"entity_target": {"kind": "existing", "vsb_id": vid} if vid else {"kind": "new", "name": "G08 bakery"},
            "sources": sources if sources is not None else [{"source_id": synthetic.make_source()["source_id"]}],
            "datasets": ["customers", "invoices"], "operations": ["read", "stage", "import"],
            "purposes": ["move the business's own records onto the platform"], "expires_at": _in(days=30),
            "basis_of_authority": "the business's sole director (as stated)",
            "controller": "the customer business (as stated)", "processor": "the platform", **over}


def _migration_modules():
    return sorted((ROOT / "agentic_core" / "migration").rglob("*.py"))


# ══ W3129 (BM-01; P16.1, P16.2) ═══════════════════════════════════════════════════════════════════════════════════════

def test_w3129_the_mandate_is_the_representatives_append_only_and_another_persons_is_an_unknown_id(
        g08_client, monkeypatch, tmp_path):
    """W3129 (BM-01, P16.1). ACCEPT:
    L1 a version is never rewritten: an amendment is version 2 with version 1 byte-equal; a version changed on disk
       refuses the mandate whole (409) and every check;
    L2 an expired or revoked mandate refuses every step, queued ones included (check() is what a step calls);
    L3 a representative is a signed-in person bound by account id: a loop principal, a machine name, an issued key and
       no person are refused;
    L4 the administrator cannot make a mandate for a customer entity they do not own (answered as an unknown entity);
    L5 another person's mandate (read, amend, revoke) is answered as an unknown id; an id is checked before any path
       join, and a zone path outside the mandate's folder is refused;
    L6 a body above the default cap is admitted only with a one-time, account-bound ticket of at most 15 minutes."""
    from agentic_core.auth import owner_ids
    from agentic_core.migration import mandate as M, tickets
    client = g08_client
    full, sign_in = _people(client, monkeypatch, tmp_path, "w3129")
    H = {k: sign_in(k) for k in ("a", "b", "adm")}
    vid = _entity(full["a"], f"{full['a']}-id")

    #  L1
    r = client.post("/api/v1/migrations", headers=H["a"], json=_doc(vid))
    assert r.status_code == 200, r.text[:400]
    mid = r.json()["mandate_id"]
    assert M.MANDATE_ID.match(mid) and r.json()["api"] == "migrations/1" and "not a company" in r.json()["sentence"]
    v1 = json.loads(M._file(mid).read_text(encoding="utf-8"))["versions"][0]
    r = client.post(f"/api/v1/migrations/{mid}/amend", headers=H["a"], json={"datasets": ["customers"]})
    assert r.status_code == 200 and [v["version"] for v in r.json()["versions"]] == [1, 2], r.text[:300]
    rec = json.loads(M._file(mid).read_text(encoding="utf-8"))
    assert rec["versions"][0] == v1 and rec["versions"][1]["prev_digest"] == v1["digest"]
    assert M.check(mid, "read", "customers")["allowed"] is True
    with pytest.raises(M.Refused):
        M.amend(mid, {"entity_target": {"kind": "new", "name": "x"}}, by={"username": full["a"],
                                                                         "user_id": f"{full['a']}-id"})
    #    a rewritten version is refused whole, at the route and at every check
    planted = json.loads(M._file(mid).read_text(encoding="utf-8"))
    keep = M._file(mid).read_text(encoding="utf-8")
    planted["versions"][0]["doc"]["datasets"] = ["everything"]
    M._file(mid).write_text(json.dumps(planted), encoding="utf-8", newline="\n")
    assert client.get(f"/api/v1/migrations/{mid}", headers=H["a"]).status_code == 409
    assert M.check(mid, "read")["allowed"] is False and "rewritten" in M.check(mid, "read")["why"]
    #    review 1 of G08 - a rewritten record is said only to its representative: anyone else meets the unknown id
    nid0 = str(uuid.uuid4())
    for path, body in (("", None), ("/amend", {"datasets": ["x"]}), ("/revoke", {}), ("/files/ticket", None)):
        call = client.get if not path else client.post
        kw = {} if body is None else {"json": body}
        _same(call(f"/api/v1/migrations/{mid}{path}", headers=H["b"], **kw),
              call(f"/api/v1/migrations/{nid0}{path}", headers=H["b"], **kw), mid, nid0,
              f"a rewritten mandate {path or 'read'} as another person")
    M._file(mid).write_text(keep, encoding="utf-8", newline="\n")

    #  L2
    assert M.check(mid, "read", "customers", version=2)["allowed"] is True
    assert M.check(mid, "read", "customers", version=1)["allowed"] is False      # a newer version stops older work
    assert M.check(mid, "delete")["allowed"] is False
    real_now = M._now
    monkeypatch.setattr(M, "_now", lambda: real_now() + datetime.timedelta(days=31))
    assert M.check(mid, "read")["allowed"] is False and "expired" in M.check(mid, "read")["why"]
    monkeypatch.setattr(M, "_now", real_now)
    r = client.post(f"/api/v1/migrations/{mid}/revoke", headers=H["a"], json={"reason": "w3129 changed my mind"})
    assert r.status_code == 200 and r.json()["state"] == "revoked"
    assert M.check(mid, "read")["allowed"] is False and "revoked" in M.check(mid, "read")["why"]
    assert client.post(f"/api/v1/migrations/{mid}/amend", headers=H["a"], json={"datasets": ["x"]}).status_code == 409

    #  L3
    loop = {"username": "loop-builder", "user_id": "w3129-loop", "role": "loop_principal",
            "account_kind": "loop_principal", "made_by": "loop_principals", "loop_role": "builder"}
    for who in (loop, {"username": "biobus", "user_id": "w3129-bb", "role": "admin"},
                {"username": "w3129-mcp", "user_id": "w3129-mcp", "role": "user", "account_kind": "mcp_client"}, None):
        with pytest.raises(M.Refused) as e:
            M.make(_doc(), by=who)
        assert e.value.status == 403, who
    person = {"username": full["a"], "user_id": f"{full['a']}-id", "role": "user"}
    owner_ids.note_request("POST", True)                    # an issued key, not a person's session
    try:
        with pytest.raises(M.Refused):
            M.make(_doc(), by=person)
    finally:
        owner_ids.note_request("POST", False)
    assert M.make(_doc(), by=person)["versions"][0]["representative"]["account_id"] == f"{full['a']}-id"

    #  L4
    vid_b = _entity(full["b"], f"{full['b']}-id")
    r_b = client.post("/api/v1/migrations", headers=H["adm"], json=_doc(vid_b))
    r_n = client.post("/api/v1/migrations", headers=H["adm"], json=_doc(f"vsb-{uuid.uuid4().hex[:10]}"))
    assert r_b.status_code == 404 and r_b.text == r_n.text, (r_b.text[:200], r_n.text[:200])
    assert not owner_ids.is_customer_entity(vid_b)

    #  L5
    mid2 = client.post("/api/v1/migrations", headers=H["a"], json=_doc(vid)).json()["mandate_id"]
    nid = str(uuid.uuid4())
    for who in ("b", "adm"):
        _same(client.get(f"/api/v1/migrations/{mid2}", headers=H[who]),
              client.get(f"/api/v1/migrations/{nid}", headers=H[who]), mid2, nid, f"L5 read by {who}")
        _same(client.post(f"/api/v1/migrations/{mid2}/amend", headers=H[who], json={"datasets": ["x"]}),
              client.post(f"/api/v1/migrations/{nid}/amend", headers=H[who], json={"datasets": ["x"]}),
              mid2, nid, f"L5 amend by {who}")
        _same(client.post(f"/api/v1/migrations/{mid2}/revoke", headers=H[who], json={}),
              client.post(f"/api/v1/migrations/{nid}/revoke", headers=H[who], json={}), mid2, nid,
              f"L5 revoke by {who}")
    assert M.check(mid2, "read")["allowed"] is True
    for bad in ("..%2F..%2Fusers", "not-a-uuid", mid2.upper(), mid2 + "0"):
        assert client.get(f"/api/v1/migrations/{bad}", headers=H["a"]).status_code == 404
    with pytest.raises(M.Refused):
        M._file("../../users")
    for parts in (("..", "other"), ("../../x",), ("/etc",)):
        with pytest.raises(M.Refused):
            M.zone_path(mid2, *parts)
    assert M.zone_path(mid2, "raw", "f.csv").parent.name == "raw"

    #  L6
    big = b"x" * (2 * 1024 * 1024)
    r = client.post(f"/api/v1/migrations/{mid2}/files", content=big)
    assert r.status_code == 413 and "1,048,576" in r.text, r.text[:200]
    r = client.post(f"/api/v1/migrations/{mid2}/files", headers=H["a"], content=big)
    assert r.status_code == 413, "a body above 1 MB with no ticket"
    assert client.post(f"/api/v1/migrations/{mid2}/files/ticket", headers=H["b"]).status_code == 404
    t = client.post(f"/api/v1/migrations/{mid2}/files/ticket", headers=H["a"]).json()
    assert t["header"] == tickets.HEADER and t["ticket"] not in M._file(mid2).parent.parent.joinpath(
        "upload_tickets.json").read_text(encoding="utf-8")
    exp = datetime.datetime.strptime(t["expires_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    assert exp - datetime.datetime.now(datetime.timezone.utc) <= datetime.timedelta(minutes=15, seconds=5)
    r = client.post(f"/api/v1/migrations/{mid2}/files", headers={**H["b"], tickets.HEADER: t["ticket"]}, content=big)
    assert r.status_code == 404, "another account's ticket on another's mandate"
    r = client.post(f"/api/v1/migrations/{mid2}/files", headers={**H["a"], tickets.HEADER: t["ticket"]}, content=big)
    #  CHANGED ON PURPOSE (G16, BM-04 W3105): the body now lands in the mandate's quarantine zone, counted and screened
    assert r.status_code == 200 and r.json()["received_bytes"] == len(big) and r.json()["kept"] is True, r.text[:200]
    r = client.post(f"/api/v1/migrations/{mid2}/files", headers={**H["a"], tickets.HEADER: t["ticket"]}, content=big)
    assert r.status_code == 413, "a used ticket admits nothing"
    t2 = client.post(f"/api/v1/migrations/{mid2}/files/ticket", headers=H["a"]).json()
    monkeypatch.setattr(tickets, "_now", lambda: datetime.datetime.now(datetime.timezone.utc).replace(
        microsecond=0) + datetime.timedelta(minutes=16))
    r = client.post(f"/api/v1/migrations/{mid2}/files", headers={**H["a"], tickets.HEADER: t2["ticket"]}, content=big)
    assert r.status_code == 413, "an expired ticket admits nothing"


def test_w3129_synthetic_only_until_the_owners_dated_word_and_customer_import_never_reaches_a_model(
        g08_client, monkeypatch, tmp_path):
    """W3129 (BM-01, P16.2; C23, C28). ACCEPT:
    L1 a real source is refused with sign-in off, and with sign-in on until the Owner's customer-import release holds
       (every condition attested, the signed controller-processor contract among them) AND FU-2185 and FU-2088 are
       closed; a request's own synthetic: true is never read; a marker not signed by this install's key is refused;
    L2 no code path under migration/ sets a switch (a static guard);
    L3 a customer_import call never passes the gateway's preflight, and the gateway refuses it for every model, the
       platform's own included; the barred-class detector stamps religion, care, children's education and legal."""
    import asyncio
    from agentic_core.ai import data_class as dc
    from agentic_core.ai.gateway import gateway
    from agentic_core.migration import mandate as M, synthetic
    from agentic_core import owner_records

    #  L1 sign-in off: the one person, synthetic only
    monkeypatch.setenv("AUTH_ENABLED", "false")
    ok = M.make(_doc(), by=None)
    assert ok["versions"][0]["doc"]["synthetic_only"] is True
    real = [{"source_id": "syn-" + "0" * 16, "synthetic": True}]
    with pytest.raises(M.Refused) as e:
        M.make(_doc(sources=real), by=None)
    assert "sign-in is off" in str(e.value)
    forged = synthetic.make_source()["source_id"]
    p = synthetic._dir() / f"{forged}.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    d["signature"] = "0" * 64
    p.write_text(json.dumps(d), encoding="utf-8", newline="\n")
    assert synthetic.is_synthetic(forged) is False
    with pytest.raises(M.Refused):
        M.make(_doc(sources=[{"source_id": forged}]), by=None)
    #    sign-in on: refused until the Owner's release and the two rows
    full, sign_in = _people(g08_client, monkeypatch, tmp_path, "w3129s")
    who = {"username": full["a"], "user_id": f"{full['a']}-id", "role": "user"}
    rid = "w3129-real-export"
    assert "not recorded" in M.source_refusal(rid)
    monkeypatch.setattr(M, "release_path", lambda: tmp_path / "w3129_release.json")
    att = {k: {"answer": "yes", "on": "2026-12-01"} for k in M.RELEASE_ATTESTATIONS}
    short = dict(att)
    short.pop("controller_processor_contract_signed")
    with pytest.raises(owner_records.Refused):
        owner_records.record("customer-import-release", "release", attestations=short)
    owner_records.record("customer-import-release", "release", attestations=att)
    why = M.source_refusal(rid)
    fu = {r["id"]: r["status"] for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    assert "FU-2644" in M.RELEASE_ROWS, "review 1: the 'every record' listings are narrowed before a real import"
    if any(fu.get(r) != "done" for r in M.RELEASE_ROWS):
        assert why and any(r in why for r in M.RELEASE_ROWS), why
    real_fu = M.RELEASE_ROWS
    monkeypatch.setattr(M, "RELEASE_ROWS", ())
    assert M.source_refusal(rid) is None, "every condition held"
    monkeypatch.setattr(M, "RELEASE_ROWS", real_fu)
    owner_records.record("customer-import-release", "withdraw")
    assert "not recorded" in M.source_refusal(rid)
    with pytest.raises(M.Refused):
        M.make(_doc(sources=[{"source_id": rid, "synthetic": True}]), by=who)

    #  L2
    switches = ("AUTH_ENABLED", "SELF_SERVE_SIGNUP", "AI_ALLOW_" + "EXTERNAL", "REAL_MONEY_ENABLED",
                "SOLE_TRADER_PACK_ENABLED", "MIGRATION_PULL_ENABLED")
    for f in _migration_modules():
        text = f.read_text(encoding="utf-8")
        assert not any(s in text for s in switches), (f.name, "names a switch")
        tree = ast.parse(text)
        for n in ast.walk(tree):
            if isinstance(n, ast.Attribute) and n.attr in ("environ", "putenv", "setenv", "unsetenv"):
                raise AssertionError(f"{f.name}: touches the process environment ({n.attr})")

    #  L3
    assert dc.preflight("anthropic", "customer_import")["send"] is False
    with dc.declared("customer_import"):
        assert dc.preflight("openai")["send"] is False
        with pytest.raises(dc.CustomerImportRefused):
            asyncio.run(gateway.query_meta("summarise these records", agent="w3129"))
    with pytest.raises(dc.CustomerImportRefused):
        asyncio.run(gateway.query_meta(f"a row {dc.CUSTOMER_IMPORT_MARK} name=x", agent="w3129"))

    async def _drain():
        async for _ in gateway.stream_meta("x", agent="w3129", data_class="customer_import"):
            pass
    with pytest.raises(dc.CustomerImportRefused):
        asyncio.run(_drain())
    stamps = {s["class"] for s in dc.imported_why_kept("diagnosis: dementia", "the pupil's year 3 class",
                                                        source_folder="exports/legal/2026")}
    assert {"care_health", "children_education", "legal_matter"} <= stamps, stamps
    assert dc.imported_why_kept("invoice total 12.50", source_folder="exports/sales") == []


# ══ W3103 (BM-02; P16.3) ═══════════════════════════════════════════════════════════════════════════════════════════════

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


def test_w3103_a_step_runs_only_under_a_current_mandate_and_a_persons_digest_bound_approval_read_at_execution(
        g08_client, monkeypatch, tmp_path):
    """W3103 (BM-02, P16.3; W2111 item 9). ACCEPT:
    L1 a marker's, loop's or biobus decision is refused; a HIGH kind without the Board's ratification is refused;
    L2 a one-byte digest change is refused;
    L3 a revocation, or the approver's lost standing, between enqueue and run stops the step and its successors;
    L4 a kill mid-batch and a rerun leave zero duplicates; attempts are capped; a cycle is refused; a failed
       predecessor blocks its successors; A3-A5 are refused;
    L5 no model call carries a record value: no module under migration/ imports the gateway or the orchestrator (the
       runtime refusal is W3129's L3); the job kind migration.step is registered, off, and runs the step."""
    from agentic_core.api import change_control as CC
    from agentic_core.migration import execute as X, mandate as M
    from agentic_core.ops import approvals as A
    from agentic_core.organism import jobs as J
    client = g08_client
    monkeypatch.setattr(A, "store_path", lambda: tmp_path / "w3103_approvals.json")
    monkeypatch.setattr(J, "jobs_dir", lambda: tmp_path / "w3103_jobs")
    monkeypatch.setenv(A.CAP_SETTING, "60")
    _w464(monkeypatch, CC)
    full, sign_in = _people(client, monkeypatch, tmp_path, "w3103", users=("b",), admins=("rep", "board", "filer"))
    H = {k: sign_in(k) for k in ("rep", "board", "filer")}
    rep = {"username": full["rep"], "user_id": f"{full['rep']}-id", "role": "admin"}
    vid = _entity(full["rep"], rep["user_id"])
    mid = M.make(_doc(vid), by=rep)["mandate_id"]
    #  CHANGED ON PURPOSE (G16, BM-05 W3106): a step writes only a VALIDATED record (a record never skips a zone), so
    #  the six records are staged first: landed in quarantine, screened, read into raw, normalised and validated
    from agentic_core.migration import spec as S, staging as ST
    item, up = ST.new_upload(mid)
    up.parent.mkdir(parents=True, exist_ok=True)
    up.write_bytes(("n\n" + "".join(f"{i}\n" for i in range(6))).encode("utf-8"))
    assert ST.land(mid, item, "w3103.csv", by=rep)["zone"] == "raw"
    ST.normalise(mid, S.identity())
    ST.validate(mid, S.identity())
    records = [{"source_ref": r["source_ref"], "values": r["values"]}
               for r in sorted(ST.zone_records(mid, "validated"), key=lambda r: r["source_ref"])]
    assert len(records) == 6

    def approve(kind, step, digest, ratify=False):
        args = {"step_id": step, "digest": digest, "version": M.current(mid)["versions"][-1]["version"]}
        r = client.post("/api/v1/ops/approvals", headers=H["filer"], json={
            "action_id": kind, "targets": [mid], "environment": A.machine_environment()[0],
            "expires_at": _in(hours=2), "args": args})
        assert r.status_code == 200, r.text[:400]
        cid = r.json()["cca_id"]
        body = {"override_decision": "approved", "reviewer_notes": "w3103 a person's decision"}
        if ratify:
            body["board_ratification_requested"] = True
        r = client.post(f"/api/v1/cca/{cid}/review", headers=H["rep"], json=body)
        assert r.status_code == 200, r.text[:400]
        if ratify is True:
            r = client.post(f"/api/v1/board/ratifications/{cid}", headers=H["board"],
                            json={"decision": "ratify", "notes": "w3103", "on_owner_direction": True})
            assert r.status_code == 200, r.text[:300]
        return cid

    #  L4 the graph's own rules first
    with pytest.raises(X.Refused):
        X.plan(mid, [{"step_id": "s1", "autonomy": "A1", "after": ["s2"]},
                     {"step_id": "s2", "autonomy": "A1", "after": ["s1"]}], by=rep)
    for a in ("A3", "A4", "A5"):
        with pytest.raises(X.Refused):
            X.plan(mid, [{"step_id": "s1", "autonomy": a}], by=rep)
    with pytest.raises(X.Refused):
        X.plan(mid, [{"step_id": "s1", "autonomy": "A2", "kind": "migration.exclude"}], by=rep)      # no digest

    #  L1, L2, L4: an exclusion (MEDIUM) and a cutover (HIGH) after it
    dg = "sha256:" + "a" * 64
    cid = approve("migration.exclude", "load", dg)
    X.plan(mid, [{"step_id": "load", "autonomy": "A2", "kind": "migration.exclude", "digest": dg, "approval_id": cid,
                  "op": "import", "dataset": "customers", "records": records},
                 {"step_id": "after", "autonomy": "A1", "after": ["load"], "op": "read"}], by=rep)
    X.enqueue(mid, "load")
    st = X.run_step(mid, "load", crash_after=3)                      # killed mid-batch
    assert st["state"] == "queued" and len(X.written(mid)) == 3, st
    st = X.run_step(mid, "load")                                     # the rerun
    assert st["state"] == "done", st
    assert len(X.written(mid)) == 6 and len(X.crosswalk(mid)) == 6, "a duplicate after a kill and a rerun"
    assert st["actual"]["rows"] == 6 and "no price" in st["actual"]["basis"]
    assert X.run_step(mid, "after")["state"] == "done"
    assert X.state(mid)["proposals"][-1]["status"] == "proposed"
    #    a one-byte digest change: the approval binds the step's digest, so the step is stopped
    cid2 = approve("migration.exclude", "load2", dg)
    X.plan(mid, [{"step_id": "load2", "autonomy": "A2", "kind": "migration.exclude", "digest": dg[:-1] + "b",
                  "approval_id": cid2, "op": "import", "records": records[:1]}], by=rep)
    st = X.run_step(mid, "load2")
    assert st["state"] == "stopped_by_authority" and "not_exact" in st["reason"], st
    #    a HIGH kind with no ratification, then with one
    dh = "sha256:" + "c" * 64
    cid3 = approve("migration.cutover", "cut", dh, ratify="asked, not ratified")
    X.plan(mid, [{"step_id": "cut", "autonomy": "A2", "kind": "migration.cutover", "digest": dh, "approval_id": cid3,
                  "op": "import"}], by=rep)
    assert X.run_step(mid, "cut")["state"] == "stopped_by_authority"
    cid4 = approve("migration.cutover", "cut2", dh, ratify=True)
    X.plan(mid, [{"step_id": "cut2", "autonomy": "A2", "kind": "migration.cutover", "digest": dh, "approval_id": cid4,
                  "op": "import"}], by=rep)
    assert X.run_step(mid, "cut2")["state"] == "done"
    #    a decision that is not a person's: the record's approval rewritten as the biobus's, or a model's marker
    for by in ("biobus", "cca_ai_model_marker"):
        cid5 = approve("migration.exclude", f"m-{by}", dg)
        c = CC._load_change(cid5)
        for e in c["audit_trail"]:
            if e.get("event") == "approved":
                e["by"] = by
        CC._save_change(c) if hasattr(CC, "_save_change") else (CC._CCA_STORE / f"{cid5}.json").write_text(
            json.dumps(c), encoding="utf-8", newline="\n")
        X.plan(mid, [{"step_id": f"m-{by}", "autonomy": "A2", "kind": "migration.exclude", "digest": dg,
                      "approval_id": cid5, "op": "import"}], by=rep)
        st = X.run_step(mid, f"m-{by}")
        assert st["state"] == "stopped_by_authority" and "approval does not hold" in st["reason"], (by, st)

    #  L3 lost standing, then revocation, between enqueue and run
    cid6 = approve("migration.exclude", "late", dg)
    X.plan(mid, [{"step_id": "late", "autonomy": "A2", "kind": "migration.exclude", "digest": dg, "approval_id": cid6,
                  "op": "import"}, {"step_id": "next", "autonomy": "A0", "after": ["late"], "op": "read"}], by=rep)
    X.enqueue(mid, "late")
    X.enqueue(mid, "next")
    #    the approver's account is suspended after enqueue: their standing has gone when the step runs
    from agentic_core.auth import core as AC
    users = AC._load_users()
    users[full["rep"]][AC.SUSPENDED] = True
    AC._save_users(users)
    st = X.run_step(mid, "late")
    assert st["state"] == "stopped_by_authority", st
    assert X.state(mid)["steps"]["next"]["state"] == "stopped_by_authority"
    users = AC._load_users()
    users[full["rep"]].pop(AC.SUSPENDED)
    AC._save_users(users)
    #    and an approval by an administrator who is not the representative never had standing
    rec = M.current(mid)
    assert X._standing(rec, {"user_id": f"{full['board']}-id"}, None) is not None
    assert X._standing(rec, {"user_id": rep["user_id"]}, None) is None
    mid_r = M.make(_doc(vid), by=rep)["mandate_id"]
    X.plan(mid_r, [{"step_id": "s", "autonomy": "A0", "op": "read"},
                   {"step_id": "t", "autonomy": "A0", "op": "read", "after": ["s"]}], by=rep)
    X.enqueue(mid_r, "s")
    X.enqueue(mid_r, "t")
    M.revoke(mid_r, by=rep, reason="w3103 revoked after enqueue")
    st = X.run_step(mid_r, "s")
    assert st["state"] == "stopped_by_authority" and "revoked" in st["reason"]
    assert X.state(mid_r)["steps"]["t"]["state"] == "stopped_by_authority"

    #  L4 attempts capped; a failed predecessor blocks
    mid_f = M.make(_doc(vid), by=rep)["mandate_id"]
    X.plan(mid_f, [{"step_id": "f", "autonomy": "A1", "op": "read"},
                   {"step_id": "g", "autonomy": "A0", "op": "read", "after": ["f"]}], by=rep)
    with X._lock(mid_f):
        d = X._read(mid_f)
        d["steps"]["f"]["attempts"] = X.MAX_ATTEMPTS
        X._write(mid_f, d)
    assert X.run_step(mid_f, "f")["state"] == "failed"
    assert X.run_step(mid_f, "g")["state"] == "blocked"
    #    a predecessor found failed at the successor's own run blocks it there too (never skipped)
    X.plan(mid_f, [{"step_id": "p", "autonomy": "A0", "op": "read"},
                   {"step_id": "q", "autonomy": "A0", "op": "read", "after": ["p"]}], by=rep)
    with X._lock(mid_f):
        d = X._read(mid_f)
        d["steps"]["p"]["state"] = "failed"
        X._write(mid_f, d)
    assert X.run_step(mid_f, "q")["state"] == "blocked"

    #  L5
    for f in _migration_modules():
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            names = ([a.name for a in n.names] if isinstance(n, ast.Import) else
                     [str(n.module or "")] + [a.name for a in n.names] if isinstance(n, ast.ImportFrom) else [])
            assert not any(("gateway" in x or "orchestrator" in x or "ai.native" in x) for x in names), (f.name, names)
    k = J.JOB_KINDS[X.JOB_KIND]
    assert k["switch"] == "auto_migration_step" and k["default_on"] is False and k["limits"]["tokens"] is None
    assert X.JOB_KIND in J.RUNNERS
    for kind in X.KINDS:
        a = A.ACTIONS[kind]
        assert a["bound"] == "exact" and a["tier"] == ("high" if kind in X.HIGH_KINDS else "medium"), a
    mid_j = M.make(_doc(vid), by=rep)["mandate_id"]
    X.plan(mid_j, [{"step_id": "j", "autonomy": "A0", "op": "read"}], by=rep)
    job = X.enqueue(mid_j, "j")
    import asyncio
    out = asyncio.run(X.run_job(job, lambda *a, **k: None))
    assert "done" in out and X.state(mid_j)["steps"]["j"]["state"] == "done"


# ══ W3104 (BM-03; P16.4) ═══════════════════════════════════════════════════════════════════════════════════════════════

def test_w3104_an_administrator_reaches_no_customer_entitys_records_through_one_helper_and_the_census_holds(
        g08_client, monkeypatch, tmp_path):
    """W3104 (BM-03, P16.4). ACCEPT:
    L1 an administrator with no grant gets the same 404 as another person on the entity, its mandate, an asset and an
       agreement concerning it, and at the helper on every store a migration writes into (CUSTOMER_STORES, which
       covers W2707's STORES), the org stores answering through membership;
    L2 the census's unclassified count is zero, and a planted unclassified site, an entity_record role test and drift
       each fail its check;
    L3 every non-customer record's administrator answer is byte-identical to before (the entity route, the asset);
    L4 FU-2185's four readings: realm discovery, the portfolio insights, the biometrics' counts and the evolution
       proposals name nothing of another person's records, and a customer's projects leave the platform's counts."""
    from agentic_core.auth import owner_ids as OI
    from agentic_core.config import data_path
    from agentic_core.migration import mandate as M
    from scripts import admin_census as AC
    client = g08_client
    full, sign_in = _people(client, monkeypatch, tmp_path, "w3104", users=("a", "b"), admins=("adm",))
    H = {k: sign_in(k) for k in ("a", "b", "adm")}
    a_id = f"{full['a']}-id"
    vid = _entity(full["a"], a_id)
    plain = _entity(full["a"], a_id)
    nid = f"vsb-{uuid.uuid4().hex[:10]}"
    before_plain = client.get(f"/api/v1/vsb/{plain}", headers=H["adm"])
    assert before_plain.status_code == 200
    ast_plain = f"ast-{uuid.uuid4().hex[:10]}"
    ast_cust = f"ast-{uuid.uuid4().hex[:10]}"
    rows = json.loads(data_path("assets.json").read_text(encoding="utf-8")) if data_path("assets.json").exists() else []
    for aid, about in ((ast_plain, None), (ast_cust, vid)):
        rows.append({"id": aid, "owner": full["a"], "owner_account_id": a_id, "what": "a made-up oven", "kind": "equipment",
                     "owned_by": "p", "possessed_by": "p", "agreement_id": "g", "entered_by": full["a"],
                     "entered_at": "2026-12-01", "evidence": [], **({"concerns_entity": about} if about else {})})
    data_path("assets.json").write_text(json.dumps(rows), encoding="utf-8", newline="\n")
    before_asset = client.get(f"/api/v1/assets/{ast_plain}", headers=H["adm"])
    assert before_asset.status_code == 200 and client.get(f"/api/v1/assets/{ast_cust}", headers=H["adm"]).status_code == 200

    #  the entity becomes a customer business: its owner makes a mandate for it
    mid = client.post("/api/v1/migrations", headers=H["a"], json=_doc(vid)).json()["mandate_id"]
    assert OI.is_customer_entity(vid) and not OI.is_customer_entity(plain)

    #  L1
    _same(client.get(f"/api/v1/vsb/{vid}", headers=H["adm"]), client.get(f"/api/v1/vsb/{nid}", headers=H["adm"]),
          vid, nid, "L1 the entity to the administrator")
    _same(client.get(f"/api/v1/vsb/{vid}", headers=H["b"]), client.get(f"/api/v1/vsb/{nid}", headers=H["b"]),
          vid, nid, "L1 the entity to another person")
    assert client.get(f"/api/v1/vsb/{vid}", headers=H["a"]).status_code == 200
    xid = str(uuid.uuid4())
    _same(client.get(f"/api/v1/migrations/{mid}", headers=H["adm"]),
          client.get(f"/api/v1/migrations/{xid}", headers=H["adm"]), mid, xid, "L1 the mandate")
    gone = f"ast-{uuid.uuid4().hex[:10]}"
    _same(client.get(f"/api/v1/assets/{ast_cust}", headers=H["adm"]),
          client.get(f"/api/v1/assets/{gone}", headers=H["adm"]), ast_cust, gone, "L1 an asset concerning it")
    assert ast_cust not in client.get("/api/v1/assets", headers=H["adm"]).text
    adm = {"username": full["adm"], "user_id": f"{full['adm']}-id", "role": "admin"}
    owner = {"username": full["a"], "user_id": a_id, "role": "user"}
    for store, field in OI.CUSTOMER_STORES.items():
        rec = {field: vid, "owner_id": full["a"], OI.ENTITY_ACCOUNT: a_id}
        assert OI.customer_entity_of(rec, store) == vid, store
        assert OI.may_reach(adm, rec) is False, (store, "the administrator reaches a customer's record")
        assert OI.may_reach(owner, rec) is True, store
        assert OI.may_reach(adm, {**rec, field: plain}) is True, (store, "a non-customer record")
    assert {s[0] for s in OI.STORES} <= set(OI.CUSTOMER_STORES), "a W2707 store the resolver does not name"
    assert {"people seats (R02)", "org channels (R03)", "org messages (R03)", "org meetings (R04)", "knowledge (R05)",
            "agreements.json", "agreement_parties.json", "assets.json", "projects", "people"} <= set(OI.CUSTOMER_STORES), \
        "a store a migration writes into (BM-11) that the resolver does not name"
    from agentic_core.org.membership import is_member
    assert is_member(adm, vid) is False, "the org stores answer an administrator only through a seat"

    #  L2
    found = AC.sites()
    reg = AC.read_register()
    assert AC.problems(found, reg) == [], AC.problems(found, reg)[:5]
    assert AC.census(found, reg)["unclassified"] == 0
    assert any(s["kind"] == "admin_reach" for s in found) and len(found) >= 58
    planted = found + [{"file": "agentic_core/api/w3104_planted.py", "function": "read_it", "kind": "role_test", "n": 1,
                        "line": 3}]
    assert any(p.startswith("unclassified") for p in AC.problems(planted, reg))
    wrong = json.loads(json.dumps(reg))
    for r in wrong["sites"]:
        if r["kind"] == "role_test" and r["class"] == "platform_op":
            r["class"] = "entity_record"
            break
    assert any("tests the role directly" in p for p in AC.problems(found, wrong))
    stale = json.loads(json.dumps(reg))
    stale["sites"].append({"file": "agentic_core/gone.py", "function": "f", "kind": "role_test", "n": 1,
                           "class": "own_record", "why": "x"})
    assert any(p.startswith("drift") for p in AC.problems(found, stale))
    import subprocess
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "admin_census.py"), "--check"], cwd=ROOT,
                         capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stdout[-400:]

    #  L3
    after_plain = client.get(f"/api/v1/vsb/{plain}", headers=H["adm"])
    import re as _re

    def _when(text):                                      # the instant the answer was derived at, read out
        return _re.sub(r'"status_derived_at":"[^"]*"', '"status_derived_at":"~"', text)
    assert after_plain.status_code == 200 and _when(after_plain.text) == _when(before_plain.text)
    after_asset = client.get(f"/api/v1/assets/{ast_plain}", headers=H["adm"])
    assert after_asset.content == before_asset.content

    #  L4 FU-2185's four readings
    from agentic_core.api.v191 import evolution as EV
    from agentic_core.projects import api as PJ
    pa = PJ.Project(title="w3104 a's made-up project", description="made up", owner_id=full["a"], realm="w3104realm")
    pa.owner_account_id = a_id
    PJ._save(pa)
    rb = client.get("/api/v1/intelligence/insights", headers=H["b"])
    assert rb.status_code == 200 and "w3104realm" not in rb.text.lower(), rb.text[:300]
    assert "w3104realm" not in client.get("/api/realms/v2/discover", headers=H["b"]).text.lower()
    assert "w3104realm" in client.get("/api/realms/v2/discover", headers=H["a"]).text.lower()
    n_b = client.get("/api/v1/biometrics/status", headers=H["b"]).json()
    n_a = client.get("/api/v1/biometrics/status", headers=H["a"]).json()
    if n_b.get("measured") is not False:
        tb = json.dumps(n_b)
        assert '"total_projects": 0' in tb, tb[:400]
        assert '"total_projects": 0' not in json.dumps(n_a)

    async def _qm(prompt, **kw):
        return {"output": "PROPOSAL_1 | FEATURE | w3104 a proposal | from a's words | Low | a's context",
                "served_by": "test-stub", "is_external": False}
    monkeypatch.setattr(EV.gateway, "query_meta", _qm)
    r = client.post("/api/v191/evolution/proposals/generate", headers=H["a"],
                    json={"context": "w3104 a's own words about a's bakery"})
    assert r.status_code == 200 and r.json()["generated"] == 1, r.text[:300]
    pid = r.json()["proposals"][0]["id"]
    assert pid in client.get("/api/v191/evolution/proposals", headers=H["a"]).text
    assert pid not in client.get("/api/v191/evolution/proposals", headers=H["b"]).text
    assert pid not in client.get("/api/v191/evolution/history", headers=H["b"]).text
    assert OI.customer_entity_of({"vsb_id": vid, "title": "a customer's project"}) == vid


# ══ W3104 (the grant path; P16.33, the Owner's ruling of 6 Dec 2026 about 23:00) ════════════════════════════════════

def test_w3104_an_administrators_grant_is_a_persons_act_consented_or_emergency_read_logged_and_shown_to_the_customer(
        g08_client, monkeypatch, tmp_path):
    """W3104 (P16.33). ACCEPT:
    L1 consent: an administrator's request reaches nothing until the entity's owner consents, at most 7 days; another
       person's (or the grantee's own) consent is refused; a declined request reaches nothing;
    L2 a grant expires at the next call after its expiry, and a revoked grant is refused, at every read;
    L3 an emergency (break-glass) is read only, at most 4 hours; its write is refused; the customer is alerted;
    L4 the Board ratifies an emergency access on the Board's own path (review 1: POST /api/v1/board/ratifications/
       access/{id}), on the Owner's direction, by a person, never the grantee (the old review route is gone); with no
       other Board person it shows "not ratified"; not ratified within 72 hours it is OVERDUE to the customer (their
       view) and to the Owner (the Board's queue, the one list of what waits); a refusal ends the access at once;
    L5 each access writes one log line, ids only, shown in the customer's own view; a denied attempt under a grant is
       logged too; the log is hash chained (a line changed is seen) and no snapshot restore puts an older copy back;
    L6 no machine: a loop principal, the biobus, an issued key and sign-in off are refused; W2111's kind
       customer.access_grant is refused in Change Control; no route or function amends, widens or extends a grant."""
    from agentic_core.auth import access_grants as AG, owner_ids as OI
    from agentic_core.mcp import grants as G
    from agentic_core.ops import approvals as A
    client = g08_client
    monkeypatch.setattr(G, "ledger_path", lambda: tmp_path / "w3104g_grants.json")
    monkeypatch.setattr(AG, "log_path", lambda: tmp_path / "w3104g_log.jsonl")
    full, sign_in = _people(client, monkeypatch, tmp_path, "w3104g", users=("a", "b"), admins=("adm", "adm2"))
    H = {k: sign_in(k) for k in ("a", "b", "adm", "adm2")}
    a_id = f"{full['a']}-id"
    vid = _entity(full["a"], a_id)
    assert client.post("/api/v1/migrations", headers=H["a"], json=_doc(vid)).status_code == 200
    nid = f"vsb-{uuid.uuid4().hex[:10]}"

    def get(k):
        return client.get(f"/api/v1/vsb/{vid}", headers=H[k])

    assert get("adm").status_code == 404
    body = {"entity": vid, "record_kinds": ["entity", "record"], "op": "read",
            "purpose": AG.PURPOSES[0], "reason": "the customer asked for help with a stuck import", "days": 3}

    #  L1
    assert client.post("/api/v1/access-grants/requests", headers=H["adm"], json={**body, "days": 8}).status_code == 422
    assert client.post("/api/v1/access-grants/requests", headers=H["a"], json=body).status_code == 403
    assert client.post("/api/v1/access-grants/requests", headers=H["adm"],
                       json={**body, "reason": "call me on 07700 900123"}).status_code == 422
    r = client.post("/api/v1/access-grants/requests", headers=H["adm"], json=body)
    assert r.status_code == 200 and r.json()["current"] is False, r.text[:300]
    gid = r.json()["id"]
    assert get("adm").status_code == 404, "a request reaches nothing before the customer consents"
    assert client.post(f"/api/v1/access-grants/{gid}/consent", headers=H["b"], json={"consent": "yes"}).status_code == 404
    assert client.post(f"/api/v1/access-grants/{gid}/consent", headers=H["adm"], json={"consent": "yes"}).status_code == 404
    with pytest.raises(AG.Refused):
        AG.consent({"username": full["adm"], "user_id": f"{full['adm']}-id", "role": "admin"}, gid, True)
    r = client.post(f"/api/v1/access-grants/{gid}/consent", headers=H["a"], json={"consent": "yes"})
    assert r.status_code == 200 and r.json()["current"] is True, r.text[:300]
    g = r.json()
    span = (datetime.datetime.strptime(g["expires_at"], "%Y-%m-%dT%H:%M:%SZ")
            - datetime.datetime.strptime(g["starts"], "%Y-%m-%dT%H:%M:%SZ"))
    assert span == datetime.timedelta(days=3)
    assert client.post(f"/api/v1/access-grants/{gid}/consent", headers=H["a"], json={"consent": "yes"}).status_code == 409
    assert get("adm").status_code == 200, "a consented grant lets the administrator read"
    assert get("adm2").status_code == 404, "another administrator holds no grant"
    #    review 1 of G08 - a grant on one business never opens a record that names another customer business too
    vid_b = _entity(full["b"], f"{full['b']}-id", customer_business=True)
    adm_u = {"username": full["adm"], "user_id": f"{full['adm']}-id", "role": "admin"}
    OI.note_request("GET", False)
    assert OI.admin_reach(adm_u, {"vsb_id": vid}, "record") is True
    assert OI.admin_reach(adm_u, {"vsb_id": vid, "concerns_entity": vid_b}, "record") is False
    assert OI.admin_reach(adm_u, {"vsb_id": vid_b, "concerns_entity": vid}, "record") is False
    r2 = client.post("/api/v1/access-grants/requests", headers=H["adm2"], json=body)
    assert client.post(f"/api/v1/access-grants/{r2.json()['id']}/consent", headers=H["a"],
                       json={"consent": "no"}).json()["current"] is False
    assert get("adm2").status_code == 404

    #  L5 (one line per access, ids only)
    n0 = len(AG.log_lines(vid))
    assert get("adm").status_code == 200
    lines = AG.log_lines(vid)
    assert len(lines) == n0 + 1, lines[-3:]
    assert set(lines[-1]) == {"at", "grant", "basis", "entity", "grantee", "kind", "op", "outcome", "prev"}
    assert lines[-1]["op"] == "read" and lines[-1]["outcome"] == "allowed"
    assert "made-up business" not in (tmp_path / "w3104g_log.jsonl").read_text(encoding="utf-8")
    view = client.get(f"/api/v1/access-grants/entity/{vid}", headers=H["a"])
    assert view.status_code == 200 and gid in view.text and len(view.json()["accesses"]) == len(lines)
    assert view.json()["log"]["whole"] is True
    assert "operator" in view.json()["said"]
    _same(client.get(f"/api/v1/access-grants/entity/{vid}", headers=H["b"]),
          client.get(f"/api/v1/access-grants/entity/{nid}", headers=H["b"]), vid, nid, "the view to another person")

    #  L2 expiry at the next call; revocation
    real = AG._now
    monkeypatch.setattr(AG, "_now", lambda: real() + datetime.timedelta(days=3, seconds=1))
    assert get("adm").status_code == 404, "an expired grant reaches nothing at the next call"
    monkeypatch.setattr(AG, "_now", real)
    assert get("adm").status_code == 200
    assert client.post(f"/api/v1/access-grants/{gid}/revoke", headers=H["a"]).json()["revoked_at"]
    assert get("adm").status_code == 404, "a revoked grant reaches nothing"
    assert AG.log_lines(vid)[-1]["outcome"] == "denied" and AG.log_lines(vid)[-1]["grant"] == gid, \
        "review 1: an attempt under a revoked grant is logged, denied"
    #    a ledger record widened in place is refused (its basis's bound is read at every call)
    rows = json.loads((tmp_path / "w3104g_grants.json").read_text(encoding="utf-8"))
    for row in rows:
        if row["id"] == gid:
            row["revoked_at"], row["expires_at"] = None, _in(days=30)
    (tmp_path / "w3104g_grants.json").write_text(json.dumps(rows), encoding="utf-8", newline="\n")
    assert get("adm").status_code == 404, "a grant longer than its basis allows reaches nothing"

    #  L3 emergency: read only, 4 hours at most, the customer alerted
    bg = {"entity": vid, "record_kinds": ["entity", "record"], "purpose": AG.PURPOSES[1],
          "reason": "the platform's import failed and the customer is not reachable", "hours": 5}
    assert client.post("/api/v1/access-grants/break-glass", headers=H["adm"], json=bg).status_code == 422
    r = client.post("/api/v1/access-grants/break-glass", headers=H["adm"], json={**bg, "hours": 4})
    assert r.status_code == 200 and r.json()["op"] == "read" and r.json()["alerted_at"], r.text[:300]
    bid = r.json()["id"]
    assert get("adm").status_code == 200
    adm = {"username": full["adm"], "user_id": f"{full['adm']}-id", "role": "admin"}
    OI.note_request("POST", False)
    assert OI.admin_reach(adm, vid, "entity") is False, "an emergency grant reaches no write"
    OI.note_request("GET", False)
    assert OI.admin_reach(adm, vid, "entity") is True
    v = client.get(f"/api/v1/access-grants/entity/{vid}", headers=H["a"]).json()
    shown = next(x for x in v["grants"] if x["id"] == bid)
    assert shown["alerted_at"] and shown["basis"] == "break_glass" and shown["review"] == AG.NOT_REVIEWED

    #  L4 the Board's ratification (review 1 of G08), on the Board's own path
    loop = {"username": "loop-reviewer", "user_id": "w3104-loop", "role": "loop_principal",
            "account_kind": "loop_principal", "made_by": "loop_principals", "loop_role": "reviewer"}
    OI.note_request("POST", False)
    assert OI.admin_reach(adm, vid, "entity") is False
    OI.note_request("GET", False)
    assert AG.log_lines(vid)[-1]["outcome"] == "denied" and AG.log_lines(vid)[-1]["op"] == "write", \
        "review 1: an emergency grant's write attempt is logged, denied"
    from agentic_core.api import access_grants as API
    assert not any("review" in r.path for r in API.router.routes), "the Board decides, on the Board's path"
    board = f"/api/v1/board/ratifications/access/{bid}"
    yes = {"decision": "ratify", "on_owner_direction": True}
    assert client.post(board, headers=H["adm"], json=yes).status_code == 403, "never the grantee"
    assert client.post(board, headers=H["a"], json=yes).status_code == 403, "the Board is administrators"
    assert client.post(board, headers=H["adm2"], json={"decision": "ratify"}).status_code == 403, \
        "on the Owner's direction only"
    for who in (loop, {"username": "biobus", "user_id": "w3104-bb2", "role": "admin"}):
        with pytest.raises(AG.Refused):
            AG.ratify(who, bid, "ratify", True)
    OI.note_request("POST", True)
    try:
        with pytest.raises(AG.Refused):
            AG.ratify({"username": full["adm2"], "user_id": f"{full['adm2']}-id", "role": "admin"}, bid, "ratify", True)
    finally:
        OI.note_request("GET", False)
    with monkeypatch.context() as mp:
        mp.setattr(AG, "_other_board", lambda grantee: False)
        assert AG.review_state(AG.grants_of(vid)[-1]) == AG.NO_OTHER_BOARD
    q = client.get("/api/v1/board/ratifications", headers=H["adm2"]).json()
    row = next(x for x in q["emergency_access"] if x["grant_id"] == bid)
    assert row["overdue"] is False and row["review_due_at"]
    w = client.get("/api/v1/waiting", headers=H["adm2"]).json()
    assert any(i.get("grant_id") == bid and i.get("overdue") is False for i in w["items"]), w["items"][:3]
    #    not ratified within 72 hours: OVERDUE to the customer, on the Board's queue and on the Owner's list
    with monkeypatch.context() as mp:
        mp.setattr(AG, "_now", lambda: real() + datetime.timedelta(hours=AG.BOARD_DUE_HOURS, seconds=1))
        v = client.get(f"/api/v1/access-grants/entity/{vid}", headers=H["a"]).json()
        late = next(x for x in v["grants"] if x["id"] == bid)
        assert late["review_overdue"] is True and late["review"].startswith("OVERDUE") and bid in v["overdue"]
        q = client.get("/api/v1/board/ratifications", headers=H["adm"]).json()
        assert q["emergency_access_overdue"] >= 1
        assert next(x for x in q["emergency_access"] if x["grant_id"] == bid)["overdue"] is True
        w = client.get("/api/v1/waiting", headers=H["adm"]).json()
        assert any(i.get("grant_id") == bid and i.get("overdue") is True and "OVERDUE" in i["said"]
                   for i in w["items"]), "the Owner sees it overdue"
        w = client.get("/api/v1/waiting", headers=H["a"]).json()
        assert not any(i.get("grant_id") for i in w["items"]), "a customer's list is not the Board's"
    r = client.post(board, headers=H["adm2"], json=yes)
    assert r.status_code == 200 and r.json()["review"] == "ratified by the Board", r.text[:300]
    assert client.post(board, headers=H["adm2"], json={"decision": "refuse", "on_owner_direction": True}).status_code == 409
    assert bid not in [x["grant_id"] for x in client.get("/api/v1/board/ratifications",
                                                          headers=H["adm2"]).json()["emergency_access"]]
    #    a refusal ends the access at once
    r = client.post("/api/v1/access-grants/break-glass", headers=H["adm"], json={**bg, "hours": 2})
    bid2 = r.json()["id"]
    assert get("adm").status_code == 200
    r = client.post(f"/api/v1/board/ratifications/access/{bid2}", headers=H["adm2"],
                    json={"decision": "refuse", "on_owner_direction": True})
    assert r.status_code == 200 and r.json()["revoked_at"] and r.json()["review"] == "refused by the Board"
    assert client.post(f"/api/v1/access-grants/{bid}/revoke", headers=H["adm"]).status_code == 200
    assert get("adm").status_code == 404, "a refused emergency access reaches nothing"
    #    the log: hash chained, append only, never restored from a snapshot
    from agentic_core.ops import snapshots as SN
    assert AG.log_check()["whole"] is True
    with pytest.raises(SN.Refused):
        SN._restorable("access_grant_log.jsonl")
    for rel in ("migrations/customer_entities.json", "migrations/upload_tickets.json",
                "migration_customer_import_release.json"):
        with pytest.raises(SN.Refused):
            SN._restorable(rel)
    logp = tmp_path / "w3104g_log.jsonl"
    raw = logp.read_text(encoding="utf-8")
    first = raw.splitlines()[0]
    logp.write_text(raw.replace(first, first.replace('"op": "read"', '"op": "write"'), 1), encoding="utf-8", newline="\n")
    assert AG.log_check() == {"whole": False, "lines": 2, "broken_at": 2}, "a changed line breaks the chain"
    assert client.get(f"/api/v1/access-grants/entity/{vid}", headers=H["a"]).json()["log"]["whole"] is False
    logp.write_text(raw, encoding="utf-8", newline="\n")

    #  L6 no machine
    loop = {"username": "loop-reviewer", "user_id": "w3104-loop", "role": "loop_principal",
            "account_kind": "loop_principal", "made_by": "loop_principals", "loop_role": "reviewer"}
    for who in (loop, {"username": "biobus", "user_id": "w3104-bb", "role": "admin"}, None):
        with pytest.raises(AG.Refused):
            AG.break_glass(who, vid, ["entity"], AG.PURPOSES[1], "a machine's emergency", 1)
        with pytest.raises(AG.Refused):
            AG.request(who, vid, ["entity"], "read", AG.PURPOSES[0], "a machine asks", 1)
    OI.note_request("POST", True)
    try:
        with pytest.raises(AG.Refused):
            AG.break_glass(adm, vid, ["entity"], AG.PURPOSES[1], "an issued key's emergency", 1)
    finally:
        OI.note_request("GET", False)
    with pytest.raises(A.Refused) as e:
        A.payload_for("customer.access_grant", [vid], environment="local", expires_at=_in(hours=2))
    assert e.value.code == "decided_elsewhere"
    for change in ({"expires_at": _in(days=6)}, {"op": "write"}, {"record_kinds": ["record", "migration_mandate"]}):
        with pytest.raises(AG.Refused) as e2:
            AG._change(bid, lambda rec: rec.update(change))
        assert "never changed" in str(e2.value), change
    from agentic_core.api import access_grants as API
    paths = sorted(r.path for r in API.router.routes)
    assert not any(w in p for p in paths for w in ("amend", "extend", "widen")), paths
    callers = []
    for f in (ROOT / "agentic_core").rglob("*.py"):
        if f.name in ("access_grants.py",):
            continue
        t = f.read_text(encoding="utf-8")
        if any(x in t for x in ("AG.request(", "AG.consent(", "AG.break_glass(", "access_grants.request(",
                                "access_grants.consent(", "access_grants.break_glass(")):
            callers.append(f.name)
    assert callers == [], callers
    monkeypatch.setenv("AUTH_ENABLED", "false")
    with pytest.raises(AG.Refused):
        AG.request(adm, vid, ["entity"], "read", AG.PURPOSES[0], "sign-in off", 1)


# ══ W3104, review 2 of G08 (FU-2644; the Owner's ruling: an administrator's access to a customer business's records
#  needs a grant) - EVERY LISTING, SEARCH, EXPORT, COUNT AND AGGREGATE ═══════════════════════════════════════════════

def test_w3104_every_listing_count_and_aggregate_holds_a_customer_business_only_under_a_grant(
        g08_client, monkeypatch, tmp_path):
    """FU-2644. ACCEPT:
    L1 a customer business's row is planted in each "every row" listing (the ledger's events, the constitutional
       events and the evidence graph, the capital fund's portfolio and count, the ratings, the invoices, the unmarked
       debits, the books' reconciliation, the feedback inbox and export, the genomes, the run consumption) beside a
       plain entity's: an administrator with no grant is given the plain row and nothing of the customer's (no row, no
       id, no count), and the per-entity routes behind administrator-only routers (an entity's selection, a genome) are
       the 404 of an unknown id;
    L2 with the customer's consented grant the same administrator is given the customer's rows (read, logged); after
       the customer revokes it, at the next call, none again; a listing leaving a row out writes no denied line;
    L3 the plain rows, the Owner's platform-level records and the platform's own figures are answered as before;
    L4 the census: every "everyone" call and administrator-only route is classed; a planted unclassified one, and a
       listing classed listing_filtered whose function filters nothing, each fail its check;
    L5 the 72-hour overdue window never holds a revocation back: an emergency access revoked by its customer reaches
       nothing at the next call, still waits on the Board (and shows overdue past 72 hours), and the Board may still
       decide it."""
    import asyncio
    from agentic_core.auth import access_grants as AG, owner_ids as OI
    from agentic_core.config import data_path
    from agentic_core.mcp import grants as G
    from scripts import admin_census as AC
    client = g08_client
    monkeypatch.setattr(G, "ledger_path", lambda: tmp_path / "w2644_grants.json")
    monkeypatch.setattr(AG, "log_path", lambda: tmp_path / "w2644_log.jsonl")
    full, sign_in = _people(client, monkeypatch, tmp_path, "w2644", users=("a", "b"), admins=("adm", "adm2"))
    H = {k: sign_in(k) for k in ("a", "b", "adm", "adm2")}
    a_id = f"{full['a']}-id"
    vid = _entity(full["a"], a_id)
    plain = _entity(full["b"], f"{full['b']}-id")
    nid = f"vsb-{uuid.uuid4().hex[:10]}"
    assert client.post("/api/v1/migrations", headers=H["a"], json=_doc(vid)).status_code == 200
    assert OI.is_customer_entity(vid) and not OI.is_customer_entity(plain)
    tag = uuid.uuid4().hex[:8]

    #  the rows planted: one naming the customer business, one naming the plain entity, in each store
    from agentic_core.ueg.registry import ueg_ledger
    from agentic_core.gaas.v5 import UEGLogger
    for v in (vid, plain):
        asyncio.run(ueg_ledger.log_event("w2644.event", {"vsb_id": v, "note": f"w2644-{tag}"}))
        UEGLogger().log({"type": "w2644", "action": f"w2644-{tag} for {v}", "vsb_id": v})
    from agentic_core.api import capital_fund as CF
    fund = CF._load_fund()
    for v in (vid, plain):
        fund.setdefault("allocations", []).append({
            "allocation_id": f"alloc-w2644-{v}", "project_id": v, "project_name": f"w2644 {v}", "amount": 1.0,
            "domain": "w2644", "realm": "w2644", "purpose": "a made-up allocation", "status": "active"})
    CF._save_fund(fund)
    from agentic_core.support import satisfaction as SAT
    for v in (vid, plain):
        SAT.record_rating(f"w2644 the shop of {v}", 4, "w2644-rater")
    inv = data_path("economy_invoices.json")
    held = json.loads(inv.read_text(encoding="utf-8")) if inv.exists() else {"invoices": {}}
    for v in (vid, plain):
        held["invoices"][f"inv-w2644-{v}"] = {"invoice_id": f"inv-w2644-{v}", "number": f"W2644-{v[-4:]}",
                                              "issuer_vsb": v, "payer_vsb": "vsb-0000000000", "state": "draft",
                                              "raised_at": "2026-12-01T00:00:00Z", "total_wst": 1.0}
    inv.write_text(json.dumps(held), encoding="utf-8", newline="\n")
    from agentic_core.economy import ledger as LED
    LED._STORE.mkdir(parents=True, exist_ok=True)
    for v in (vid, plain):
        (LED._STORE / f"{v}_ledger.json").write_text(json.dumps({
            "vsb_id": v, "balances": {"capital_fund": 2.0}, "credited_ids": [],
            "postings": [{"debit": "transfer_out", "amount": 1.0, "memo": "w2644 unmarked", "at": "2026-12-01"}]}), encoding="utf-8", newline="\n")
    fb = data_path("feedback.json")
    rows = json.loads(fb.read_text(encoding="utf-8")) if fb.exists() else []
    for v in (vid, plain):
        rows.append({"feedback_id": f"fb-w2644-{v}", "text": f"w2644 about {v}", "vsb_id": v, "left_at": "2026-12-01",
                     "triage": {"history": [{"to": "row drafted", "at": "2026-12-01"}],
                                "draft": {"title": f"w2644 {v}", "why": "made up", "severity": "low", "files": []}}})
    fb.write_text(json.dumps(rows), encoding="utf-8", newline="\n")
    gdir = data_path("genomes")
    gdir.mkdir(parents=True, exist_ok=True)
    for v in (vid, plain):
        (gdir / f"gen-w2644-{v}.json").write_text(json.dumps({"genome_id": f"gen-w2644-{v}", "entity_name": "w2644",
                                                             "project_id": v, "traits": {}, "fitness": 0.5}), encoding="utf-8", newline="\n")
    cons = data_path("horizon/consumption.json")
    crow = json.loads(cons.read_text(encoding="utf-8")) if cons.exists() else []
    for v in (vid, plain):
        crow.append({"consumption_id": f"cons-w2644-{v}", "run_id": f"run-w2644 {v}", "vsb_id": v})
    cons.parent.mkdir(parents=True, exist_ok=True)
    cons.write_text(json.dumps(crow), encoding="utf-8", newline="\n")

    def reads(k):
        """What an account is answered by every listing planted above, as one text, with the counts read out."""
        out = {
            "ueg": client.get("/api/v1/ueg/recent", params={"limit": 200}, headers=H[k]),
            "gaas": client.get("/api/v1/gaas/ueg/events", params={"limit": 200}, headers=H[k]),
            "graph": client.get("/api/v1/evidence/graph", headers=H[k]),
            "portfolio": client.get("/api/v1/fund/portfolio", headers=H[k]),
            "fund": client.get("/api/v1/fund/status", headers=H[k]),
            "ratings": client.get("/api/v1/support/satisfaction", headers=H[k]),
            "invoices": client.get("/api/v1/economy/invoices", headers=H[k]),
            "debits": client.get("/api/v1/economy/transfers/unmarked-audit", headers=H[k]),
            "books": client.get("/api/v1/economy/reconciliation", headers=H[k]),
            "inbox": client.get("/api/v200/contribute/feedback/inbox", headers=H[k]),
            "drafts": client.get("/api/v200/contribute/feedback/row-drafts", headers=H[k]),
            "genomes": client.get("/api/v1/organism/genome", headers=H[k]),
            "runs": client.get("/api/v1/horizon/consumption", params={"limit": 500}, headers=H[k]),
        }
        return out

    #  every route exists under these paths (a moved path would make the guard read nothing)
    first = reads("adm")
    bad = {n: (r.status_code, r.text[:160]) for n, r in first.items() if r.status_code != 200}
    assert not bad, bad

    #  L1 + L3 - no grant: the plain rows, nothing of the customer's
    n_log = len(AG.log_lines(vid))
    for name, r in first.items():
        if name not in ("graph",):               # the graph's labels carry the gaas event's action
            assert plain in r.text or name in ("fund",), (name, "the plain row is listed as before", r.text[:300])
        assert vid not in r.text, (name, "a customer business's row, id or name given without a grant", r.text[:400])
    assert f"w2644-{tag} for {plain}" in first["graph"].text and vid not in first["graph"].text
    assert first["portfolio"].json()["allocation_count"] == len([
        a for a in CF._load_fund()["allocations"] if not OI.is_customer_entity(str(a.get("project_id")))])
    assert first["fund"].json()["allocation_count"] == first["portfolio"].json()["allocation_count"], \
        "the fund's count is of the allocations the caller may hold"
    nodes = UEGLogger()._read().get("nodes") or []
    assert first["gaas"].json()["events_total"] == len(
        [n for n in nodes if not any(OI.is_customer_entity(x) for x in OI.named_entity_ids(n))]), \
        "the count is of the events listed, never of a customer business's"
    assert len(AG.log_lines(vid)) == n_log, "a listing leaving a customer's row out writes no line"
    _same(client.get(f"/api/v1/organism/selection/{vid}", headers=H["adm"]),
          client.get(f"/api/v1/organism/selection/{nid}", headers=H["adm"]), vid, nid, "the entity's selection")
    _same(client.get(f"/api/v1/organism/genome/gen-w2644-{vid}", headers=H["adm"]),
          client.get(f"/api/v1/organism/genome/gen-w2644-{nid}", headers=H["adm"]),
          vid, nid, "a genome of the customer's")
    assert client.get(f"/api/v1/organism/genome/gen-w2644-{plain}", headers=H["adm"]).status_code == 200

    #  L2 - the customer's consented grant: the same administrator holds the customer's rows, read and logged
    body = {"entity": vid, "record_kinds": ["record", "entity"], "op": "read", "purpose": AG.PURPOSES[0],
            "reason": "the customer asked for help reading their books", "days": 2}
    gid = client.post("/api/v1/access-grants/requests", headers=H["adm"], json=body).json()["id"]
    assert client.post(f"/api/v1/access-grants/{gid}/consent", headers=H["a"],
                       json={"consent": "yes"}).json()["current"] is True
    granted = reads("adm")
    for name in ("ueg", "gaas", "portfolio", "ratings", "invoices", "debits", "books", "inbox", "drafts", "genomes",
                 "runs"):
        assert vid in granted[name].text, (name, "a current grant shows the customer's rows", granted[name].text[:300])
    assert granted["fund"].json()["allocation_count"] == first["fund"].json()["allocation_count"] + 1
    assert client.get(f"/api/v1/organism/selection/{vid}", headers=H["adm"]).status_code == 200
    assert len(AG.log_lines(vid)) > n_log and AG.log_lines(vid)[-1]["outcome"] == "allowed"
    for name, r in reads("adm2").items():
        assert vid not in r.text, (name, "another administrator holds no grant")
    assert client.post(f"/api/v1/access-grants/{gid}/revoke", headers=H["a"]).json()["revoked_at"]
    n_rev = len(AG.log_lines(vid))
    after = reads("adm")
    for name, r in after.items():
        assert vid not in r.text, (name, "a revoked grant shows nothing at the next call")
    assert len(AG.log_lines(vid)) == n_rev, "a listing leaving a row out is no attempt on it: no denied line"

    #  L1 at the helper: an entity id held anywhere in a row (a field, a list, a string), each entity decided
    adm_u = {"username": full["adm"], "user_id": f"{full['adm']}-id", "role": "admin"}
    OI.note_request("GET", False)
    for row in ({"issuer_vsb": vid}, {"deep": [{"x": {"memo": f"to {vid} today"}}]}, vid, {"k": [plain, vid]}):
        assert OI.listed(adm_u, row) is False, row
        assert OI.admin_reach(adm_u, row, "record", log_denied=False) is False, row
    assert OI.listed(adm_u, {"issuer_vsb": plain, "memo": "vsb-plainish"}) is True
    assert OI.listed_rows(adm_u, [{"a": plain}, {"b": vid}, {"c": 1}]) == [{"a": plain}, {"c": 1}]
    owner = {"username": full["a"], "user_id": a_id, "role": "user"}
    assert OI.listed(owner, {"issuer_vsb": vid}) is True, "the business's own owner holds its rows"
    assert OI.listed({"username": full["b"], "user_id": f"{full['b']}-id", "role": "user"}, {"x": vid}) is False
    monkeypatch.setenv("AUTH_ENABLED", "false")
    assert OI.listed(adm_u, {"x": vid}) is True and OI.listed_rows(None, [{"x": vid}]) == [{"x": vid}]
    monkeypatch.setenv("AUTH_ENABLED", "true")

    #  L4 the census
    found = AC.sites()
    reg = AC.read_register()
    assert AC.problems(found, reg) == [], AC.problems(found, reg)[:5]
    kinds = {s["kind"] for s in found}
    assert {"everyone", "admin_route", "admin_reach", "role_test"} <= kinds
    assert sum(1 for r in reg["sites"] if r.get("class") == "listing_filtered") >= 15
    planted = found + [{"file": "agentic_core/api/w2644_planted.py", "function": "list_everything", "kind": "everyone",
                        "n": 1, "line": 3}]
    assert any(p.startswith("unclassified") for p in AC.problems(planted, reg)), "a new unfiltered listing fails"
    lying = json.loads(json.dumps(reg))
    for r in lying["sites"]:
        if r["kind"] == "everyone" and r["class"] == "platform_op":
            r["class"] = "listing_filtered"
            break
    assert any("does not pass its rows" in p for p in AC.problems(found, lying))
    tree = ast.parse("def f(user):\n    every = user_can_access(user, None)\n    return rows\n"
                     "def g(user):\n    return _may_read(user, None) and listed_rows(user, [])\n")
    w = AC._Walk("agentic_core/x.py")
    w.visit(tree)
    assert [s["function"] for s in w.sites if s["kind"] == "everyone"] == ["f", "g"]
    assert AC._filter_calls(tree) == {"f": False, "g": True}
    fu = {r["id"]: r["status"] for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    assert fu.get("FU-2644") == "done", "FU-2644 is closed by this round"

    #  L5 an emergency access revoked by its customer, inside and past the Board's 72-hour window
    bg = {"entity": vid, "record_kinds": ["entity", "record"], "purpose": AG.PURPOSES[1],
          "reason": "the platform's import failed and the customer is not reachable", "hours": 3}
    bid = client.post("/api/v1/access-grants/break-glass", headers=H["adm"], json=bg).json()["id"]
    assert client.get(f"/api/v1/vsb/{vid}", headers=H["adm"]).status_code == 200
    assert client.post(f"/api/v1/access-grants/{bid}/revoke", headers=H["a"]).json()["revoked_at"]
    assert client.get(f"/api/v1/vsb/{vid}", headers=H["adm"]).status_code == 404, \
        "a revocation takes effect at the next call, whatever the Board's window"
    q = client.get("/api/v1/board/ratifications", headers=H["adm2"]).json()
    assert any(x["grant_id"] == bid and x["overdue"] is False for x in q["emergency_access"])
    real = AG._now
    with monkeypatch.context() as mp:
        mp.setattr(AG, "_now", lambda: real() + datetime.timedelta(hours=AG.BOARD_DUE_HOURS, seconds=1))
        assert client.get(f"/api/v1/vsb/{vid}", headers=H["adm"]).status_code == 404
        q = client.get("/api/v1/board/ratifications", headers=H["adm2"]).json()
        assert any(x["grant_id"] == bid and x["overdue"] is True for x in q["emergency_access"])
        r = client.post("/api/v1/access-grants/break-glass", headers=H["adm"], json={**bg, "hours": 1})
        bid2 = r.json()["id"]
        assert client.get(f"/api/v1/vsb/{vid}", headers=H["adm"]).status_code == 200
        assert client.post(f"/api/v1/access-grants/{bid2}/revoke", headers=H["a"]).json()["revoked_at"]
        assert client.get(f"/api/v1/vsb/{vid}", headers=H["adm"]).status_code == 404
        r = client.post(f"/api/v1/board/ratifications/access/{bid}", headers=H["adm2"],
                        json={"decision": "refuse", "on_owner_direction": True})
        assert r.status_code == 200 and r.json()["revoked_at"], "the Board still decides an overdue, revoked access"


# ══ FU-2643 (the Owner's ruling of 2026-12-13, verbatim "go wth recommendation") ══════════════════════════════════════

def test_fu2643_an_erase_leaves_the_access_grant_log_chain_whole_with_only_the_opaque_id_and_no_name_or_email(
        g08_client, monkeypatch, tmp_path, request):
    """FU-2643 (the Owner's ruling of 2026-12-13): an erased account's id stays on the hash-chained access grant log as
    a pseudonymous id, and the chain is not re-sealed. ACCEPT:
    L1 after the grantee's erasure (retention.erase) the log is byte for byte as it was and log_check() still verifies;
    L2 the erased person's lines carry only the platform's opaque account id: no name, no email, in the log or in the
       customer's view of it; a line holds the nine id fields and nothing else;
    L3 the erasure journal's line says the access log keeps the pseudonymous id by the Owner's ruling of 2026-12-13,
       the chain not re-sealed;
    L4 going forward no name reaches a line: an account keyed by its name asks for no grant and no line is written for
       it; a name-keyed grantee on an older line is withheld wherever the log is shown, the line left as it is."""
    from agentic_core import retention
    from agentic_core.auth import access_grants as AG, core, erase_person as EP, owner_ids as OI
    from agentic_core.mcp import grants as G
    client = g08_client
    monkeypatch.setattr(G, "ledger_path", lambda: tmp_path / "fu2643_grants.json")
    monkeypatch.setattr(AG, "log_path", lambda: tmp_path / "fu2643_log.jsonl")
    full, sign_in = _people(client, monkeypatch, tmp_path, "fu2643", users=("a",), admins=("adm",))
    #  the platform's own opaque ids (a uuid4, as auth/core.py makes them) and made-up emails, so a name or an email
    #  found on the log could only have been written there
    store = core._USER_STORE
    users = json.loads(store.read_text(encoding="utf-8"))
    ids = {k: str(uuid.uuid4()) for k in full}
    for k, n in full.items():
        users[n]["user_id"] = ids[k]
        users[n]["email"] = f"{n}@example.com"
    store.write_text(json.dumps(users), encoding="utf-8")
    H = {k: sign_in(k) for k in ("a", "adm")}
    vid = _entity(full["a"], ids["a"])
    assert client.post("/api/v1/migrations", headers=H["a"], json=_doc(vid)).status_code == 200
    body = {"entity": vid, "record_kinds": ["entity", "record"], "op": "read", "purpose": AG.PURPOSES[0],
            "reason": "the customer asked for help with a stuck import", "days": 2}
    r = client.post("/api/v1/access-grants/requests", headers=H["adm"], json=body)
    assert r.status_code == 200, r.text[:300]
    gid = r.json()["id"]
    assert client.post(f"/api/v1/access-grants/{gid}/consent", headers=H["a"], json={"consent": "yes"}).status_code == 200
    assert client.get(f"/api/v1/vsb/{vid}", headers=H["adm"]).status_code == 200
    assert client.post(f"/api/v1/access-grants/{gid}/revoke", headers=H["a"]).status_code == 200
    assert client.get(f"/api/v1/vsb/{vid}", headers=H["adm"]).status_code == 404       # a denied line too
    log = AG.log_path()
    before = log.read_bytes()
    lines = AG.log_lines()
    assert len(lines) >= 2 and {d["outcome"] for d in lines} == {"allowed", "denied"}, lines
    assert AG.log_check()["whole"] is True

    #  an administrator's account is never erased (retention._account): the role is taken away first, and the accounts
    #  move into the data root's users store, the one the erasure reads
    from agentic_core.config import data_path
    live = pathlib.Path(data_path("users.json"))
    #  the data root is shared by the serial run: its users store, the names' history and the erasure journal are put
    #  back as they were when the test ends, so no later replay erases this test's person again (test_w2114_)
    shared = [live, live.parent / "names_history.json", *EP.journal_paths()]
    kept = {p: (p.read_bytes() if p.exists() else None) for p in shared}

    def _put_back():
        for p, b in kept.items():
            if b is None:
                p.unlink(missing_ok=True)
            else:
                p.write_bytes(b)
    request.addfinalizer(_put_back)
    monkeypatch.setattr(core, "_USER_STORE", live)
    users[full["adm"]]["role"] = "user"
    them = core._load_users()
    them.update({n: users[n] for n in full.values()})
    core._save_users(them)
    rep = retention.erase(full["adm"])
    assert not rep.get("stopped"), rep.get("stopped")
    assert full["adm"] not in core._load_users()

    #  L1
    assert log.read_bytes() == before, "the erasure wrote to the access log (re-sealed or changed it)"
    chk = AG.log_check()
    assert chk == {"whole": True, "lines": len(lines), "broken_at": None}, chk
    assert any(r0.get("account_id") == G.ERASED for r0 in G.read()), "the ledger's own grantee id is erased"
    #  L2
    raw = log.read_text(encoding="utf-8")
    for d in AG.log_lines():
        assert set(d) == set(AG.LINE_FIELDS), d
        assert d["grantee"] == ids["adm"] and AG.opaque_id(d["grantee"]), d
    view = client.get(f"/api/v1/access-grants/entity/{vid}", headers=sign_in("a"))
    assert view.status_code == 200 and view.json()["log"]["whole"] is True, view.text[:300]
    assert [x["grantee"] for x in view.json()["accesses"]] == [ids["adm"]] * len(lines)
    for shown in (raw, view.text):
        for n in full.values():
            assert n not in shown and f"{n}@example.com" not in shown, n
    for shown in (raw, json.dumps(view.json()["accesses"])):       # the log and its display: no email, no words typed
        assert "@" not in shown and body["reason"] not in shown
    #  L3
    mine = [e for e in EP.read_journal() if e.get("event") == "erased" and e.get("user_id") == ids["adm"]]
    assert mine, "the erasure was not journalled"
    note = mine[-1]["access_log"]
    assert note["resealed"] is False and note["lines_with_pseudonymous_id"] == len(lines), note
    assert "pseudonymous id" in note["kept"] and "2026-12-13" in note["kept"] and "FU-2643" in note["kept"], note
    assert "the access grant log" in {k["what"] for k in rep["kept"]}

    #  L4 - going forward: no grant and no line for an account keyed by its name
    legacy = {"username": "fu2643-legacy", "role": "admin"}
    assert OI.account_id_of({"username": "fu2643-legacy", "user_id": OI.NAME_KEYED + "fu2643-legacy"}).startswith(
        OI.NAME_KEYED)
    monkeypatch.setattr(OI, "account_id_of", lambda u: OI.NAME_KEYED + "fu2643-legacy")
    monkeypatch.setattr(OI, "person_refusal", lambda u: None)
    with pytest.raises(AG.Refused) as e:
        AG.request(legacy, vid, ["entity"], "read", AG.PURPOSES[0], "a legacy account asks", 1)
    assert e.value.args[0] == AG.NOT_OPAQUE
    with pytest.raises(ValueError):
        AG._log({"id": "access-0000000000000000"}, vid, OI.NAME_KEYED + "fu2643-legacy", "entity", "read")
    assert log.read_bytes() == before
    #    an older line keyed by a name: left as it is, withheld when shown, and the journal says so
    old = tmp_path / "fu2643_old_log.jsonl"
    monkeypatch.setattr(AG, "log_path", lambda: old)
    line = {"at": "2026-12-01T00:00:00Z", "grant": gid, "basis": "customer_consent", "entity": vid,
            "grantee": OI.NAME_KEYED + "fu2643-legacy", "kind": "entity", "op": "read", "outcome": "allowed",
            "prev": AG.GENESIS}
    old.write_text(json.dumps(line, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    keep_old = old.read_bytes()
    assert AG.log_check()["whole"] is True
    assert AG.shown_line(AG.log_lines()[0])["grantee"] == AG.WITHHELD
    note = EP.access_log_note("fu2643-legacy", {"username": "fu2643-legacy"})
    assert note["resealed"] is False and "withheld" in note["withheld_when_shown"], note
    assert old.read_bytes() == keep_old and AG.log_check()["whole"] is True
