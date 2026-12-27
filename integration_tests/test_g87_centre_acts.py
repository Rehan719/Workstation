"""G87 (Command Centre 2: the representative's migration routes and page; P16.23). The Command Centre's acts and views
for the mandate's representative, each a route behind the one Centre page's hold (H66):

  * FU-2973: the panel lists each Change Control migration approval bound to this mandate and not yet decided;
  * FU-2640: the representative (an ordinary account, signed in) decides their own mandate's MEDIUM step, recorded in
    Change Control as their decision bound to the step's digest (no second store), and the step's own check accepts it;
  * FU-2713: release a quarantined upload, decide a crosswalk exception, accept a proposed spec line, run a spec;
  * FU-2730: the authority register, the fidelity ledger (with its lineage and a reconciliation), the equivalence matrix
    (never sortable by a measure) and a paused SQLite source;
  * FU-2743: export and exit offered with the fixed sentences and each omission's reason; restore stays a machine
    command.

Each route refuses another person and an administrator without a grant with the unknown id's 404 (the same body), a
machine 403, and answers 423 with the hold shut. Every record here is made up; sign-in is turned on by monkeypatch in a
test's own process; nothing leaves the machine and nothing reaches a model."""
from __future__ import annotations

import asyncio
import datetime
import inspect
import io
import json
import pathlib
import shutil
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
MACHINE = {"username": "biobus", "user_id": "biobus", "role": "service"}
LOOP = {"username": "g87-loop", "user_id": "g87-loop", "role": "loop_principal", "account_kind": "loop_principal",
        "made_by": "loop_principals", "loop_role": "builder"}


@pytest.fixture(autouse=True)
def _own_stores(monkeypatch, tmp_path):
    from agentic_core.auth import access_grants as AG
    from agentic_core.mcp import grants as G
    from agentic_core.migration import mandate as _m
    from agentic_core.ops import approvals as A
    monkeypatch.setattr(_m, "customer_entities_path", lambda: tmp_path / "g87_customer_entities.json")
    monkeypatch.setattr(G, "ledger_path", lambda: tmp_path / "g87_grants.json")
    monkeypatch.setattr(AG, "log_path", lambda: tmp_path / "g87_access_log.jsonl")
    monkeypatch.setattr(A, "store_path", lambda: tmp_path / "g87_approvals.json")
    monkeypatch.setenv(A.CAP_SETTING, "60")


@pytest.fixture(autouse=True)
def _leave_no_migration_records():
    """What a test here made under data/migrations/ is taken out when it ends."""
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
    for p in sorted((p for p in root.rglob("*") if p not in before), key=lambda p: len(p.parts), reverse=True):
        if p.is_dir() and not p.is_symlink():
            shutil.rmtree(p, ignore_errors=True)
        elif p.exists() or p.is_symlink():
            p.unlink(missing_ok=True)


def _people(monkeypatch, tmp_path, tag, users=("rep", "other"), admins=("adm", "filer")):
    from agentic_core.auth import core
    if not core._AUTH_DEPS_OK:
        pytest.skip("auth crypto deps not installed")
    store = tmp_path / f"{tag}_users.json"
    monkeypatch.setattr(core, "_USER_STORE", store)
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    run = uuid.uuid4().hex[:6]
    full = {k: f"{tag}-{k}-{run}" for k in tuple(users) + tuple(admins)}
    ids = {k: str(uuid.uuid4()) for k in full}
    store.write_text(json.dumps({
        n: {"user_id": ids[k], "username": n, "role": "admin" if k in admins else "user",
            "hashed_password": "made-up", "created_at": "2026-12-23T00:00:00Z", "api_keys": []}
        for k, n in full.items()}), encoding="utf-8")
    monkeypatch.setenv("AUTH_ENABLED", "true")
    return {k: {"username": n, "user_id": ids[k], "role": "admin" if k in admins else "user"} for k, n in full.items()}


def _held_open(monkeypatch):
    """The hold opens as for the review accounts (each account here is one); the routes' own checks run unchanged."""
    from agentic_core import holds
    from agentic_core.api import migrations as MA
    real = holds.is_open
    monkeypatch.setattr(holds, "is_open", lambda h, u: True if h == MA.CENTRE_HOLD else real(h, u))
    return real


def _app(state):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from agentic_core.api import migrations as MA
    from agentic_core.auth.core import get_current_user
    app = FastAPI()
    app.include_router(MA.router)
    app.dependency_overrides[get_current_user] = lambda: state["now"]
    return TestClient(app)


def _mandate(rep):
    from agentic_core.migration import lab_scenarios as L
    return L.mandate_for(L.make("sole_trader"), rep)


def _land(mid, by, name, data):
    from agentic_core.migration import staging as ST
    item, p = ST.new_upload(mid)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return ST.land(mid, item, name, by=by)


def _macro_book():
    import openpyxl
    wb = openpyxl.Workbook()
    wb.active.append(["name"])
    wb.active.append(["one"])
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def _in(hours=2.0):
    t = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=hours)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _file(kind, mid, args, filer):
    """A step's approval filed in Change Control (a request; nobody has decided it)."""
    from agentic_core.ops import approvals as A
    p = A.payload_for(kind, [mid], environment=A.machine_environment()[0], expires_at=_in(), args=args)
    out = asyncio.run(A.file_approval(p, filer["username"]))
    return out["cca_id"], A.digest(p)


def _same404(c, path, method, body, mid):
    """The route answers this caller exactly as it answers an id that names no mandate."""
    unknown = str(uuid.uuid4())
    call = c.get if method == "GET" else (lambda u: c.post(u, json=body))
    a, b = call(path.format(mid=mid)), call(path.format(mid=unknown))
    assert (a.status_code, a.json()) == (b.status_code, b.json()) == (404, {"detail": "No such mandate."}), \
        (path, a.status_code, a.text[:200])


# ══ FU-2973: the panel lists Change Control's pending migration approvals ═════════════════════════════════════════════

def test_g87_fu2973_the_panel_lists_each_pending_change_control_approval_of_this_mandate(monkeypatch, tmp_path):
    """FU-2973 ACCEPT: the panel lists each pending Change Control approval bound to this mandate (id, kind and tier
    words) with its basis, read through Change Control's own listing; another mandate's, and a decided one, are not
    listed; the answer stays fixed vocabulary plus ids with no percentage."""
    from agentic_core.api import change_control as CCA
    from agentic_core.migration import centre as CC, staging as ST
    who = _people(monkeypatch, tmp_path, "g87a")
    mid, other_mid = _mandate(who["rep"]), _mandate(who["other"])
    held = _land(mid, who["rep"], "made-up.xlsm", _macro_book())
    assert held["zone"] == "quarantine"
    cid, _d = _file("migration.release", mid, ST.release_args(mid, held["item_id"]), who["filer"])
    cut, _d2 = _file("migration.cutover", mid, {"function": "issue invoices", "direction": "forward"}, who["filer"])
    elsewhere, _d3 = _file("migration.exclude", other_mid, {"source": "s", "snapshot": "n", "excluded": []},
                           who["filer"])
    s = CC.status(mid, who["rep"])
    rows = {w["id"]: w for w in s["approvals_waiting"] if w["kind"] == "change"}
    assert set(rows) == {cid, cut}, s["approvals_waiting"]
    assert rows[cid]["action"] == "migration.release" and rows[cid]["tier"] == "medium"
    assert rows[cut]["action"] == "migration.cutover" and rows[cut]["tier"] == "high"
    assert rows[cid]["basis"].startswith(f"change {cid} of kind migration.release waits in Change Control")
    #  CHANGED ON PURPOSE (G164; the Owner's ruling of 26 Dec 2026, "Both must agree"): a cutover waits for both
    assert "both must agree" in rows[cut]["basis"] and rows[cut]["yours"] is True
    assert elsewhere not in json.dumps(s)
    assert CC.no_percentage(s) == [] and CC.vocabulary_problems(s) == []
    #  read through the existing listing: Change Control's own rows
    assert {r["cca_id"] for r in CCA._list_changes()} >= {cid, cut, elsewhere}
    #  a decided record is no longer waiting
    CCA._update_change(cid, lambda c: c.update({"status": "rejected", "decision": "rejected"}))
    assert cid not in {w.get("id") for w in CC.status(mid, who["rep"])["approvals_waiting"]}


# ══ FU-2640: the representative decides their own MEDIUM step ═════════════════════════════════════════════════════════

def test_g87_fu2640_a_representative_without_admin_decides_their_own_medium_step_in_change_control(monkeypatch,
                                                                                                     tmp_path):
    """FU-2640 ACCEPT: the representative (an ordinary account, signed in) decides their own entity's MEDIUM migration
    step from the Command Centre, recorded in Change Control as a person's decision bound to the step's digest (no
    second approval store); the step's own check (staging.release through approvals.authorise) accepts it. Refused:
    a digest not typed back (409); another person and an administrator without a grant (the unknown id's 404); a
    machine or a loop principal (403); another mandate's record (as an unknown approval, 404); sign-in
    off (403). A decision whose recorded decider is not the representative now is not a person's decision."""
    from agentic_core.api import change_control as CCA, migrations as MA
    from agentic_core.migration import staging as ST
    from agentic_core.ops import approvals as A
    who = _people(monkeypatch, tmp_path, "g87b")
    _held_open(monkeypatch)
    mid, other_mid = _mandate(who["rep"]), _mandate(who["other"])
    held = _land(mid, who["rep"], "made-up.xlsm", _macro_book())
    args = ST.release_args(mid, held["item_id"])
    cid, dig = _file("migration.release", mid, args, who["filer"])
    #  CHANGED ON PURPOSE (G180, FU-3497): no HIGH kind is outside "both must agree" now, so this one is the representative's
    #  first half, never the whole (test_g180_fu9180_ drives both)
    high, hdig = _file("migration.remediate_sensitive", mid, {"record": "made-up"}, who["filer"])
    theirs, tdig = _file("migration.exclude", other_mid, {"source": "s", "snapshot": "n", "excluded": []},
                         who["filer"])
    state = {"now": who["rep"]}
    c = _app(state)
    path = "/api/v1/migrations/{mid}/approvals/" + cid + "/decide"
    r = c.get(f"/api/v1/migrations/{mid}/approvals")
    assert r.status_code == 200 and {a["id"] for a in r.json()["approvals"]} == {cid, high}, r.text[:300]
    #  the digest typed back, or nothing is decided
    r = c.post(path.format(mid=mid), json={"decision": "approved", "payload_sha256": "0" * 64})
    assert r.status_code == 409 and CCA._load_change(cid)["status"] == "submitted", r.text[:200]
    #  another mandate's record is no approval of this one
    for x, d in ((theirs, tdig),):
        r = c.post(f"/api/v1/migrations/{mid}/approvals/{x}/decide", json={"decision": "approved",
                                                                         "payload_sha256": d})
        assert r.status_code == 404 and CCA._load_change(x)["status"] == "submitted", (x, r.text[:200])
    #  another person and an administrator without a grant meet the unknown id; a machine and a loop principal 403
    for k in ("other", "adm"):
        state["now"] = who[k]
        _same404(c, path, "POST", {"decision": "approved", "payload_sha256": dig}, mid)
    for m in (MACHINE, LOOP):
        state["now"] = m
        assert c.post(path.format(mid=mid), json={"decision": "approved", "payload_sha256": dig}).status_code == 403
    assert CCA._load_change(cid)["status"] == "submitted"
    #  in-process, the library refuses a caller who is not the representative, and sign-in off
    with pytest.raises(CCA.HTTPException) as e:
        CCA.representative_decision(cid, "approved", dig, who["adm"], mid)
    assert e.value.status_code == 403
    from agentic_core.migration import mandate as M
    with monkeypatch.context() as mp:                    # sign-in off: refused even to one the mandate names
        mp.setenv("AUTH_ENABLED", "false")
        mp.setattr(M, "is_representative", lambda u, r: True)
        with pytest.raises(CCA.HTTPException) as e:
            CCA.representative_decision(cid, "approved", dig, who["rep"], mid)
        assert e.value.status_code == 403 and "signed-in session" in e.value.detail
    #  the representative decides
    state["now"] = who["rep"]
    r = c.post(path.format(mid=mid), json={"decision": "approved", "payload_sha256": dig})
    assert r.status_code == 200, r.text[:300]
    assert r.json()["decision"]["decision_source"] == "mandate_representative"
    rec = CCA._load_change(cid)
    assert rec["status"] == "approved" and rec["decision_source"] == "mandate_representative"
    last = [e for e in rec["audit_trail"] if e.get("event") == "approved"][-1]
    assert last["user_id"] == who["rep"]["user_id"] and last["by_verified"] is True and last["typed_digest"] == dig
    assert rec[CCA.DECISION_DIGEST_KEY] == CCA.body_digest(rec)
    assert A.persons_decision(rec) == {"name": who["rep"]["username"], "user_id": who["rep"]["user_id"]}
    #  a HIGH one is only half agreed by them: nothing holds until the Board, another person, confirms it
    r = c.post(path.format(mid=mid).replace(cid, high), json={"decision": "approved", "payload_sha256": hdig})
    assert r.status_code == 200 and r.json()["decision"]["waits_for_the_board"] is True, r.text[:300]
    with pytest.raises(A.Refused):
        A._ratified_by_a_person(CCA._load_change(high))
    #  a decided record is decided: a second decision is the unknown approval's
    assert c.post(path.format(mid=mid), json={"decision": "rejected", "payload_sha256": dig}).status_code == 404
    #  the step's own check accepts the representative's decision: the release runs on it
    r = c.post(f"/api/v1/migrations/{mid}/release", json={"item_id": held["item_id"], "approval_id": cid})
    assert r.status_code == 200 and r.json()["item"]["zone"] == "raw", r.text[:300]
    #  a recorded decider who is not the representative now (planted by hand) is no person's decision
    forged = json.loads(json.dumps(rec))
    [e for e in forged["audit_trail"] if e.get("event") == "approved"][-1]["user_id"] = who["other"]["user_id"]
    with pytest.raises(A.Refused):
        A.persons_decision(forged)
    #  and a HIGH record carrying the representative's mark (planted by hand) is not their decision either
    bad = json.loads(json.dumps(rec))
    bad["change_type"] = "migration_consequential"
    with pytest.raises(A.Refused):
        A.persons_decision(bad)
    assert MA.REP_ONLY and CCA.REPRESENTATIVE_SOURCE == A.REPRESENTATIVE_SOURCE == "mandate_representative"


# ══ FU-2713: release, a crosswalk exception, a spec line, a spec run ══════════════════════════════════════════════════

def test_g87_fu2713_the_representative_releases_decides_accepts_and_runs_others_meet_the_unknown_id(monkeypatch,
                                                                                                      tmp_path):
    """FU-2713 ACCEPT: release, crosswalk decide, accept a spec line and run a spec over the zones are routes for the
    representative, each refusing another person and an administrator without a grant with the unknown id's 404, a
    machine 403, each a person's act; the exceptions are in the representative's own view."""
    from agentic_core.migration import centre as CC, crosswalk as XW, spec as S, staging as ST
    who = _people(monkeypatch, tmp_path, "g87c")
    _held_open(monkeypatch)
    mid = _mandate(who["rep"])
    _land(mid, who["rep"], "made-up.csv", b"Name,amount\nOne,1\nTwo,2\n")
    held = _land(mid, who["rep"], "made-up.xlsm", _macro_book())
    cands = [{"ws_id": "ws-" + "a" * 20, "keys": {"company_number": "01234567"}},
             {"ws_id": "ws-" + "b" * 20, "keys": {"company_number": "01234567"}}]
    XW.resolve(mid, "files", "organisation", "S-1", {"company_number": "0123 4567"}, cands)
    exc = [x for x in XW.exceptions(mid, who["rep"]) if x["state"] == "open"][0]
    v2 = S.propose_with(lambda p: [{"op": "rename", "from": "Name", "to": "name"}], {"fields": {}}, S.identity(),
                        proposed_by="a made-up suggestion")
    line = v2["lines"][0]["line_id"]
    calls = [("/api/v1/migrations/{mid}/release", {"item_id": held["item_id"], "approval_id": "cca-none"}),
             ("/api/v1/migrations/{mid}/crosswalk/decide", {"exception_id": exc["exception_id"], "ws_id": None}),
             ("/api/v1/migrations/{mid}/spec/accept", {"spec": v2, "line_id": line}),
             ("/api/v1/migrations/{mid}/spec/run", {"spec": S.identity()})]
    state = {"now": who["other"]}
    c = _app(state)
    for k in ("other", "adm"):
        state["now"] = who[k]
        for p, b in calls:
            _same404(c, p, "POST", b, mid)
    for m in (MACHINE, LOOP):
        state["now"] = m
        for p, b in calls:
            assert c.post(p.format(mid=mid), json=b).status_code == 403, p
    assert ST.item_view(mid, held["item_id"])["zone"] == "quarantine"
    assert [x for x in XW.exceptions(mid, who["rep"]) if x["exception_id"] == exc["exception_id"]][0]["state"] == \
        "open"
    state["now"] = who["rep"]
    #  the exceptions are in the representative's own view
    v = c.get(f"/api/v1/migrations/{mid}/centre").json()
    assert exc["exception_id"] in {x["exception_id"] for x in v["exceptions"]["crosswalk"]}
    #  release without a person's approval is refused (403), the upload held
    r = c.post(f"/api/v1/migrations/{mid}/release", json={"item_id": held["item_id"], "approval_id": "cca-none"})
    assert r.status_code == 403 and ST.item_view(mid, held["item_id"])["zone"] == "quarantine", r.text[:200]
    r = c.post(f"/api/v1/migrations/{mid}/crosswalk/decide", json={"exception_id": exc["exception_id"], "ws_id": None})
    assert r.status_code == 200 and r.json()["entry"]["evidence_state"] == "human-confirmed", r.text[:300]
    assert r.json()["entry"]["by"]
    r = c.post(f"/api/v1/migrations/{mid}/spec/accept", json={"spec": v2, "line_id": line})
    assert r.status_code == 200 and r.json()["spec"]["version"] == 3, r.text[:300]
    assert [ln["status"] for ln in r.json()["spec"]["lines"]] == ["accepted"]
    accepted = r.json()["spec"]
    r = c.post(f"/api/v1/migrations/{mid}/spec/run", json={"spec": accepted})
    assert r.status_code == 200 and r.json()["run"]["normalised"]["rule"]["spec_digest"] == accepted["digest"]
    assert r.json()["run"]["validated"]["moved"] >= 1, r.text[:300]
    #  a spec changed after it was sealed is refused
    bad = json.loads(json.dumps(accepted))
    bad["lines"] = []
    assert c.post(f"/api/v1/migrations/{mid}/spec/run", json={"spec": bad}).status_code == 422
    #  a body with a field the route does not take is refused before anything
    assert c.post(f"/api/v1/migrations/{mid}/spec/run", json={"spec": accepted, "by": "x"}).status_code == 422
    assert CC.vocabulary_problems(c.get(f"/api/v1/migrations/{mid}/centre").json()) == []


# ══ FU-2730: the authority register, the fidelity ledger, the equivalence matrix, a paused SQLite source ══════════════

def test_g87_fu2730_the_registers_and_ledgers_are_routes_for_the_representative_only(monkeypatch, tmp_path):
    """FU-2730 ACCEPT: the authority register, the fidelity ledger (its lineage and a reconciliation), the equivalence
    matrix and a paused SQLite source are routes; another person and an administrator without a grant meet the unknown
    id's 404, a machine 403; each act a person's; the matrix is never sortable by a measure."""
    from agentic_core.migration import equivalence as EQ
    who = _people(monkeypatch, tmp_path, "g87d")
    _held_open(monkeypatch)
    mid = _mandate(who["rep"])
    fn = EQ.BUSINESS_FUNCTIONS[0][0]
    acts = [("/api/v1/migrations/{mid}/authority/register", {"object_type": "invoice"}),
            ("/api/v1/migrations/{mid}/authority/plan", {"function": fn, "object_types": ["invoice"]}),
            ("/api/v1/migrations/{mid}/equivalence/propose", {"function": fn, "disposition": "RETAIN"}),
            ("/api/v1/migrations/{mid}/equivalence/decide", {"function": fn, "disposition": "RETAIN"}),
            ("/api/v1/migrations/{mid}/fidelity/account", {"source": "files", "snapshot": "s1",
                                                           "source_refs": ["r1"], "dispositions": {"failed": ["r1"]}}),
            ("/api/v1/migrations/{mid}/fidelity/reconcile", {"source_rows": [], "target_rows": [],
                                                             "numeric_fields": []}),
            ("/api/v1/migrations/{mid}/sources/sql/resume", {"source": "s", "table": "t", "reason": "made-up"})]
    views = ["/api/v1/migrations/{mid}/authority", "/api/v1/migrations/{mid}/fidelity",
             "/api/v1/migrations/{mid}/equivalence"]
    state = {"now": who["other"]}
    c = _app(state)
    for k in ("other", "adm"):
        state["now"] = who[k]
        for p, b in acts:
            _same404(c, p, "POST", b, mid)
        for p in views:
            _same404(c, p, "GET", None, mid)
    for m in (MACHINE, LOOP):
        state["now"] = m
        for p, b in acts:
            assert c.post(p.format(mid=mid), json=b).status_code == 403, p
        for p in views:
            assert c.get(p.format(mid=mid)).status_code == 403, p
    state["now"] = who["rep"]
    assert c.get(f"/api/v1/migrations/{mid}/authority").json()["authority"]["functions"] == []
    r = c.post(f"/api/v1/migrations/{mid}/authority/register", json={"object_type": "invoice"})
    assert r.status_code == 200 and r.json()["authority"]["system_of_record"] == "source", r.text[:300]
    r = c.post(f"/api/v1/migrations/{mid}/authority/register", json={"object_type": "bill",
                                                                     "system_of_record": "workstation"})
    assert r.status_code == 403, r.text[:200]
    r = c.post(f"/api/v1/migrations/{mid}/authority/plan", json={"function": fn, "object_types": ["invoice"]})
    assert r.status_code == 200 and r.json()["authority"]["state"] == "shadow", r.text[:300]
    #  authorised needs a person's cutover approval (HIGH, ratified): none is refused
    r = c.post(f"/api/v1/migrations/{mid}/authority/advance", json={"function": fn, "to": "authorised"})
    assert r.status_code in (403, 409, 422) and c.get(
        f"/api/v1/migrations/{mid}/authority").json()["authority"]["functions"][0]["state"] == "shadow"
    assert c.post(f"/api/v1/migrations/{mid}/authority/unknown-act", json={}).status_code == 404
    r = c.post(f"/api/v1/migrations/{mid}/equivalence/propose",
               json={"function": fn, "disposition": "RETAIN", "suggested_by": "a made-up model"})
    assert r.status_code == 200 and r.json()["row"]["status"] == "proposed", r.text[:300]
    m = c.get(f"/api/v1/migrations/{mid}/equivalence").json()["matrix"]
    assert [x["function"] for x in m] == [f for f, _w in EQ.BUSINESS_FUNCTIONS] and m[0]["status"] == "undecided"
    for q in ("sort=status", "order=proposals", "rank=1"):
        assert c.get(f"/api/v1/migrations/{mid}/equivalence?{q}").status_code == 422, q
    r = c.post(f"/api/v1/migrations/{mid}/equivalence/decide", json={"function": fn, "disposition": "RETAIN"})
    assert r.status_code == 200 and r.json()["row"]["status"] == "decided", r.text[:300]
    r = c.post(f"/api/v1/migrations/{mid}/fidelity/account",
               json={"source": "files", "snapshot": "s1", "source_refs": ["r1", "r2"],
                     "dispositions": {"failed": ["r1"], "unresolved": ["r2"]}})
    assert r.status_code == 200, r.text[:300]
    lid = r.json()["ledger"]["ledger_id"]
    assert [x["ledger_id"] for x in c.get(f"/api/v1/migrations/{mid}/fidelity").json()["ledgers"]] == [lid]
    r = c.get(f"/api/v1/migrations/{mid}/fidelity/{lid}/lineage")
    assert r.status_code == 200 and "r1" not in json.dumps(r.json()["lineage"]), r.text[:300]
    assert c.get(f"/api/v1/migrations/{mid}/fidelity/nope/lineage").status_code == 404
    for k in ("other", "adm"):
        state["now"] = who[k]
        _same404(c, "/api/v1/migrations/{mid}/fidelity/" + lid + "/lineage", "GET", None, mid)
    state["now"] = who["rep"]
    r = c.post(f"/api/v1/migrations/{mid}/fidelity/reconcile",
               json={"source_rows": [{"source_ref": "a", "values": {"n": "1.10"}}],
                     "target_rows": [{"source_ref": "a", "values": {"n": "1.10"}}], "numeric_fields": ["n"]})
    assert r.status_code == 200 and r.json()["reconciliation"]["reconciled"] is True, r.text[:300]
    #  no paused source: refused, nothing resumed
    r = c.post(f"/api/v1/migrations/{mid}/sources/sql/resume", json={"source": "s", "table": "t", "reason": "x"})
    assert r.status_code in (404, 409, 422), r.text[:200]


def test_g87_fu2730_an_administrator_under_a_grant_reads_and_is_refused_every_act(monkeypatch, tmp_path):
    """An administrator a current grant lets in reads the views, and is refused every act (403): the acts are the
    representative's."""
    from agentic_core.api import migrations as MA
    from agentic_core.auth import owner_ids
    from agentic_core.migration import mandate as M
    who = _people(monkeypatch, tmp_path, "g87e")
    _held_open(monkeypatch)
    mid = _mandate(who["rep"])
    monkeypatch.setattr(M, "entity_of", lambda rec: "vsb-00000000e7")
    monkeypatch.setattr(owner_ids, "customer_entity_of", lambda ent: ent)
    monkeypatch.setattr(owner_ids, "admin_reach", lambda u, *a, **k: u is who["adm"])
    state = {"now": who["adm"]}
    c = _app(state)
    assert c.get(f"/api/v1/migrations/{mid}/authority").status_code == 200
    assert c.get(f"/api/v1/migrations/{mid}/approvals").status_code == 200
    r = c.post(f"/api/v1/migrations/{mid}/authority/register", json={"object_type": "invoice"})
    assert (r.status_code, r.json()["detail"]) == (403, MA.REP_ONLY), r.text[:200]
    r = c.post(f"/api/v1/migrations/{mid}/spec/run", json={"spec": {}})
    assert (r.status_code, r.json()["detail"]) == (403, MA.REP_ONLY), r.text[:200]


# ══ FU-2743: export and exit offered; restore stays a machine command ═════════════════════════════════════════════════

def test_g87_fu2743_export_and_exit_carry_the_fixed_sentences_and_omissions_restore_is_no_route(monkeypatch, tmp_path):
    """FU-2743 ACCEPT (the server's half; the page test drives the page): a bundle's answer carries the fixed statement
    and each omission with its reason for the page to show; the terms the page shows before anything is made say what
    is never exported, that exit keeps every record, and that restore stays a machine command; no route restores."""
    from agentic_core.api import migrations as MA
    from agentic_core.migration import bundle as B
    hdr = json.loads(MA._omitted_header([{"path": f"p{i}", "why": B.OTHER_BUSINESS_SAID, "count": 1}
                                         for i in range(MA.OMITTED_ROWS_MOST + 3)]))
    assert len(hdr["rows"]) == MA.OMITTED_ROWS_MOST and hdr["more"] == 3 and hdr["rows"][0]["why"]
    assert MA._omitted_header("not a list") == json.dumps({"rows": [], "more": 0})
    src = inspect.getsource(MA._bundle_answer)
    assert '"x-bundle-statement"' in src and '"x-bundle-omitted"' in src
    who = _people(monkeypatch, tmp_path, "g87f")
    real = _held_open(monkeypatch)
    state = {"now": who["rep"]}
    c = _app(state)
    r = c.get("/api/v1/migrations/bundles/terms")
    assert r.status_code == 200, r.text[:200]
    t = r.json()
    assert t["statement"] == B.STATEMENT and B.CREDENTIAL_FIELD_SAID in t["omissions"]
    assert "machine" in t["restore"] and "nothing is deleted" in t["exit"]
    state["now"] = MACHINE
    assert c.get("/api/v1/migrations/bundles/terms").status_code == 403
    from agentic_core import holds
    state["now"] = who["rep"]
    monkeypatch.setattr(holds, "is_open", lambda h, u: False if h == MA.CENTRE_HOLD else real(h, u))
    assert c.get("/api/v1/migrations/bundles/terms").status_code == 423
    paths = {getattr(rt, "path", "") for rt in MA.router.routes}
    assert not [p for p in paths if "restore" in p], "a restore is never a route"


# ══ every G87 route behind the hold, a person's, reaching its mandate first ══════════════════════════════════════════

G87_ROUTES = {("GET", "/api/v1/migrations/{mandate_id}/approvals"),
              ("POST", "/api/v1/migrations/{mandate_id}/approvals/{cca_id}/decide"),
              ("POST", "/api/v1/migrations/{mandate_id}/release"),
              ("POST", "/api/v1/migrations/{mandate_id}/crosswalk/decide"),
              ("POST", "/api/v1/migrations/{mandate_id}/spec/accept"),
              ("POST", "/api/v1/migrations/{mandate_id}/spec/run"),
              ("GET", "/api/v1/migrations/{mandate_id}/authority"),
              ("POST", "/api/v1/migrations/{mandate_id}/authority/{act}"),
              ("GET", "/api/v1/migrations/{mandate_id}/fidelity"),
              ("GET", "/api/v1/migrations/{mandate_id}/fidelity/{ledger_id}/lineage"),
              ("POST", "/api/v1/migrations/{mandate_id}/fidelity/account"),
              ("POST", "/api/v1/migrations/{mandate_id}/fidelity/reconcile"),
              ("GET", "/api/v1/migrations/{mandate_id}/equivalence"),
              ("POST", "/api/v1/migrations/{mandate_id}/equivalence/{act}"),
              ("POST", "/api/v1/migrations/{mandate_id}/sources/sql/resume")}


def test_g87_every_new_route_is_held_and_enters_through_the_one_check(monkeypatch, tmp_path):
    """Every route G87 added enters through _g87_enter (a person, the hold, the id, the mandate's reach, the
    representative for an act), and with the hold shut answers 423 to the representative before any id is read."""
    from agentic_core import holds
    from agentic_core.api import migrations as MA
    have = {(m, rt.path) for rt in MA.router.routes for m in getattr(rt, "methods", ()) or ()}
    assert G87_ROUTES <= have, sorted(G87_ROUTES - have)
    by = {(m, rt.path): rt.endpoint for rt in MA.router.routes for m in getattr(rt, "methods", ()) or ()}
    for k in sorted(G87_ROUTES):
        assert "_g87_enter(user, mandate_id" in inspect.getsource(by[k]), k
    who = _people(monkeypatch, tmp_path, "g87g")
    real = holds.is_open
    monkeypatch.setattr(holds, "is_open", lambda h, u: False if h == MA.CENTRE_HOLD else real(h, u))
    mid = _mandate(who["rep"])
    c = _app({"now": who["rep"]})
    for m, p in sorted(G87_ROUTES):
        act = "propose" if "/equivalence/" in p else "register"
        url = (p.replace("{mandate_id}", mid).replace("{cca_id}", "cca-0").replace("{act}", act)
               .replace("{ledger_id}", "x"))
        r = c.get(url) if m == "GET" else c.post(url, json=_shape_of(url))
        assert (r.status_code, r.json().get("detail")) == (423, MA.CENTRE_HELD), (p, r.status_code, r.text[:200])


def _shape_of(url):
    """A body of the right fields for each act (the shape is checked before the hold, the hold before anything else)."""
    shapes = (("crosswalk/decide", {"exception_id": "x", "ws_id": None}), ("spec/accept", {"spec": {}, "line_id": "x"}),
              ("spec/run", {"spec": {}}), ("/decide", {"decision": "approved", "payload_sha256": "0"}),
              ("/release", {"item_id": "x", "approval_id": "y"}), ("authority/register", {"object_type": "x"}),
              ("equivalence/propose", {"function": "x", "disposition": "RETAIN"}),
              ("fidelity/account", {"source": "s", "snapshot": "n", "source_refs": [], "dispositions": {}}),
              ("fidelity/reconcile", {"source_rows": [], "target_rows": [], "numeric_fields": []}),
              ("sql/resume", {"source": "s", "table": "t", "reason": "r"}))
    return next((b for k, b in shapes if url.endswith(k)), {})


# ══ review 1 of G87: a revoked or expired mandate's representative decides nothing ═════════════════════════════════════

@pytest.mark.parametrize("how", ["revoked", "expired"])
def test_g87_review1_a_lapsed_mandates_representative_decides_nothing_and_an_earlier_decision_lapses(monkeypatch,
                                                                                                    tmp_path, how):
    """Review 1 of G87 (FU-2640): the representative of a mandate that is revoked, or has expired, decides none of its
    steps (409, the record still waiting), and a decision they made before the mandate lapsed is no longer a person's
    decision of its representative (approvals.persons_decision refuses it). Red before the fix: both were accepted."""
    from agentic_core.api import change_control as CCA
    from agentic_core.migration import mandate as M, staging as ST
    from agentic_core.ops import approvals as A
    who = _people(monkeypatch, tmp_path, "g87r" + how[0])
    _held_open(monkeypatch)
    mid = _mandate(who["rep"])
    held = _land(mid, who["rep"], "made-up.xlsm", _macro_book())
    cid, dig = _file("migration.release", mid, ST.release_args(mid, held["item_id"]), who["filer"])
    before, bdig = _file("migration.release", mid, ST.release_args(mid, held["item_id"]), who["filer"])
    c = _app({"now": who["rep"]})
    path = f"/api/v1/migrations/{mid}/approvals/{{}}/decide"
    r = c.post(path.format(before), json={"decision": "approved", "payload_sha256": bdig})
    assert r.status_code == 200, r.text[:300]
    assert A.persons_decision(CCA._load_change(before))["user_id"] == who["rep"]["user_id"]
    if how == "revoked":
        M.revoke(mid, by=who["rep"], reason="made-up")
    else:
        later = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=M.MOST_DAYS + 2)
        monkeypatch.setattr(M, "_now", lambda: later)
    r = c.post(path.format(cid), json={"decision": "approved", "payload_sha256": dig})
    assert r.status_code == 409 and CCA._load_change(cid)["status"] == "submitted", r.text[:300]
    with pytest.raises(A.Refused):
        A.persons_decision(CCA._load_change(before))
