"""G169 - WORKSTATION'S OWN ORGANISATION AT WORK: WHO REACHES IT, WHAT ITS LOOP PROPOSES, AND WHETHER A RUN SAYS IT WAS
SEALED (P18.7, P18.6, P5.1; rows FU-3255, FU-3256, FU-3006).

G145 built the page and the three states. This round drives, on every route the page uses, each caller it is not for; the
one part of an entity's loop Workstation's had not (a latent role whose own condition is met); and the line a run prints.

Made-up records only, in this test's own data root; sign-in is set by monkeypatch in this process only. No switch is
flipped. Nothing connects outward."""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import subprocess
import sys
import uuid

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401
from test_g17_org import _got  # noqa: E402
from test_g110b_duties import _beat  # noqa: E402
from test_g114_end_to_end import SHOP, _establish  # noqa: E402
from test_g135_every_role_does_its_duty import DUTIES_ON, P, _check, _open, _run_all, scene  # noqa: E402,F401
from test_g136c_cockpit_org import _issued_key, _roster_record  # noqa: E402

PAGE = ROOT / "apps/workstation-superapp/src/components/org/OrganisationAtWork.tsx"
BASE = f"/api/v1/org/{P}"
SIGNED_IN = {"cascade_ciso", "coe_security"}       # the latent seats the catalogue activates on "sign-in on for outside users"


def _outside_reviewer(client, adm):
    """An outside person's account, made by the platform's own register route (a made-up reviewer's). Its name."""
    name = f"g169-outside-{uuid.uuid4().hex[:8]}"
    _got(client.post("/api/v1/auth/register", headers=adm, json={
        "username": name, "password": "a made-up password 169", "role": "reviewer", "reviewer_days": 7}))
    return name


def _account(name, **fields):
    from agentic_core.auth import core
    with core._users_mutation():
        users = core._load_users_strict()
        users[name].update(fields)
        core._save_users(users)


def _files(tmp):
    """What this scene's stores hold, but the accounts' own file (a key is put there by the test itself)."""
    return {str(p.relative_to(tmp)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(tmp.rglob("*"))
            if p.is_file() and p.suffix == ".json" and "users" not in p.name}


def _acts(aid, seat, cid, pid):
    """Every request the page makes for Workstation's own organisation: (method, path, body)."""
    return [
        ("GET", "/duties", None), ("GET", "/assignments", None),
        ("POST", "/duties/file", {"duty_key": "cascade_cpo#0"}),
        ("POST", "/duties/standing-order", {"given": True, "typed": P, "days": 3}),
        ("POST", "/duties/ivva-finding", {"key": "0123456789abcdef"}),
        ("POST", f"/assignments/{aid}/run", {"act": "draft", "uses": ["resource:capital_fund"], "budget_tokens": 8000}),
        ("POST", f"/assignments/{aid}/check", {"met": True, "note": "made up"}),
        ("POST", f"/roster/{seat}", {"op": "active", "typed": seat, "cca_id": cid, "proposal_id": pid}),
    ]


def test_g169_fu3255_only_an_administrator_in_person_reaches_workstations_organisation_at_work(client, scene, monkeypatch):
    """R1 every request the page makes is driven, read from its source; R2 a caller with no session is refused 401; R3 a
    member of an entity, a person with a seat in it and an entity's owner are answered 404, as for an id that names
    nothing; R4 an issued key is refused, the administrator's own included; R5 nothing is written by any of them; R6 the
    administrator then does each act by the same routes, and a proposal shows the record it needs and applies nothing."""
    from agentic_core.api import people
    from agentic_core.auth import entity_service as es
    from agentic_core.org import platform_org as PO
    W, jobs = scene
    adm, H, N = W["H"]["adm"], W["H"], W["N"]
    _establish(client, SHOP, H["ann"])                                        # ann owns an entity
    #  a filed duty, delivered and waiting for its check, and one open proposal
    monkeypatch.setattr("builtins.input", lambda *_a: "make")
    es.main(["make", P])
    duty = _got(client.post(f"{BASE}/duties/file", headers=adm, json={"duty_key": "cascade_cto#0"}))["assignment"]
    aid = duty["assignment_id"]
    _outside_reviewer(client, adm)
    prop = next(p for p in PO.propose() if p["seat_id"] == "cascade_ciso")
    cid = _roster_record([prop["needs"]["names"]])
    acts = _acts(aid, prop["seat_id"], cid, prop["proposal_id"])

    #  R1: the page's own paths, each one driven here
    src = PAGE.read_text(encoding="utf-8")
    asked = set(re.findall(r"\$\{base\}(/[a-z]+)`", src)) | {re.sub(r"\$\{a\.assignment_id\}", "ID", m) for m in
                                                            re.findall(r"act\(['`](/[^'`]+)['`]", src)}
    asked |= {"/roster/SEAT"} if "/api/v1/org/platform/roster/${" in src else set()
    drove = {re.sub(r"/roster/.+", "/roster/SEAT", p.replace(aid, "ID")) for _m, p, _b in acts}
    assert asked == drove and len(asked) == 8, (sorted(asked), sorted(drove))

    def send(m, path, body, h):
        return client.request(m, BASE + path, headers=h or {}, **({} if body is None else {"json": body}))
    before = _files(W["tmp"])
    assert before
    keys = {"an entity owner's key": _issued_key(N["ann"]), "the administrator's key": _issued_key("admin")}
    client.cookies.clear()
    for m, path, body in acts:
        r = send(m, path, body, None)
        assert r.status_code == 401, ("signed out", path, r.status_code, r.text[:200])          # R2
        for who in ("ann", "bo", "q", "r"):                                                    # R3
            r = send(m, path, body, H[who])
            assert r.status_code == 404, (who, path, r.status_code, r.text[:200])
        for who, h in keys.items():                                                            # R4
            r = send(m, path, body, h)
            assert r.status_code in (403, 404), (who, path, r.status_code, r.text[:200])
            assert aid not in r.text and prop["proposal_id"] not in r.text
    assert _files(W["tmp"]) == before, "a refused caller wrote"                                # R5
    #  R6
    page = _got(client.get(f"{BASE}/duties", headers=adm))
    shown = next(p for p in page["proposals"] if p["proposal_id"] == prop["proposal_id"])
    assert shown["needs"]["change_type"] == "platform_roster" and shown["needs"]["names"] == "platform_roster:cascade_ciso:active"
    assert "ratified by the Board" in shown["needs"]["decided_by"]

    def state(s):
        return next(x["state"] for x in people.platform_roster_seats() if x["seat_id"] == s)
    assert state("cascade_ciso") == "L"
    _open(client, adm, P, duty)
    _run_all(jobs)
    mine = {a["assignment_id"]: a for a in _got(client.get(f"{BASE}/assignments", headers=adm))["assignments"]}
    assert mine[aid]["state"] == "delivered" and mine[aid]["you_review"] is True
    _check(client, adm, P, aid, False, "made up: name the items")
    assert client.get(f"{BASE}/assignments/{aid}", headers=adm).json()["state"] == "open"
    body = {"op": "active", "typed": "cascade_ciso", "proposal_id": prop["proposal_id"]}
    undecided = _roster_record([prop["needs"]["names"]], ratified=False)
    assert client.post(f"{BASE}/roster/cascade_ciso", headers=adm, json={**body, "cca_id": undecided}).status_code == 409
    assert state("cascade_ciso") == "L"
    _got(client.post(f"{BASE}/roster/cascade_ciso", headers=adm, json={**body, "cca_id": cid}))
    assert state("cascade_ciso") == "A"


def test_g169_fu3256_a_latent_seat_whose_own_condition_is_met_is_proposed_as_an_entitys_is(client, scene, monkeypatch):
    """S1 with sign-in on for an outside user, each latent seat whose own condition that is is proposed active by Workstation's
    loop, in the words an entity's re-read uses; S2 no other latent seat is, and never the Board's or IVVA's; S3 it is proposed
    once and applies nothing; S4 with sign-in off, or on for no outside user, nothing is proposed; S5 a seat already active
    is not."""
    from agentic_core.api import people
    from agentic_core.org import design, platform_org as PO
    W, _jobs = scene
    assert PO.findings() == []                                                                 # S4: sign-in on alone
    _outside_reviewer(client, W["H"]["adm"])
    with monkeypatch.context() as m:
        m.setenv("AUTH_ENABLED", "false")
        assert PO.findings() == []                                                             # S4
    roster = json.dumps(people.platform_roster_seats(), sort_keys=True)
    found = PO.findings()
    assert {(p["seat_id"], p["propose"]) for p in found} == {(s, "active") for s in SIGNED_IN}   # S1, S2
    assert next(p for p in found if p["seat_id"] == "cascade_ciso") == design.condition_met(
        "cascade_ciso", design.OUTSIDE_USERS, design._signals(PO.record()))
    with monkeypatch.context() as m:                    # every condition met: the fixed tiers still take no move
        m.setattr(design, "_signals", lambda v: {s["activation"]: "made up" for s in design.catalogue_now()
                                                 if s.get("activation")})
        tiers = {s["seat_id"]: s["tier"] for s in people.platform_roster_seats()}
        got = {tiers[p["seat_id"]] for p in PO.findings()}
        assert got and not got & set(people.ROSTER_FIXED_TIERS)
    filed = PO.propose()                                                                       # S3
    assert {p["needs"]["names"] for p in filed} == {f"platform_roster:{s}:active" for s in SIGNED_IN}
    assert all(p["commission_id"] for p in filed) and PO.propose() == []
    assert json.dumps(people.platform_roster_seats(), sort_keys=True) == roster
    people.change_platform_roster("cascade_ciso", "active", _roster_record(["platform_roster:cascade_ciso:active"]))
    assert {p["seat_id"] for p in PO.findings()} == SIGNED_IN - {"cascade_ciso"}               # S5


def test_g169_a_role_made_active_never_runs_on_an_order_given_while_it_was_not(client, scene):
    """E1 a role the loop proposes stays latent: its duty is not due, not filed and not opened, with an order standing and the
    switch on; E2 once a person makes it active its duty is filed, and the order given before that does not cover it, by the
    beat or by the writer, while an active role's duty is opened on the same order; E3 the owner's next order covers it."""
    from agentic_core.api import commissions as cm, people
    from agentic_core.auth import entity_service as es
    from agentic_core.org import assignments as A, platform_org as PO, standing_order as SO
    W, jobs = scene
    adm, seat = W["H"]["adm"], "cascade_ciso"

    def order():
        _got(client.post(f"{BASE}/duties/standing-order", headers=adm, json={"given": True, "typed": P, "days": 3}))

    def beat():
        _beat(jobs, DUTIES_ON)
        return {a["from_duty"]["seat_id"]: a for a in A.read_all(P) if a.get("from_duty")}
    assert es.make(P)[0]                                # the identity the Owner's command makes for Workstation's scope
    order()
    _outside_reviewer(client, adm)
    assert seat in {p["needs"]["names"].split(":")[1] for p in PO.propose()}
    rows = beat()                                                                              # E1
    assert seat not in rows and rows["cascade_cpo"]["run"]["standing_order"], sorted(rows)
    assert next(r["state"] for r in _got(client.get(f"{BASE}/duties", headers=adm))["duties"] if r["seat_id"] == seat) == "not active"
    people.change_platform_roster(seat, "active", _roster_record([f"platform_roster:{seat}:active"]))
    mine = beat()[seat]                                                                        # E2
    assert mine["state"] == "open" and not mine.get("run"), mine.get("run")
    j = {"id": "job-x", "kind": "entity.commission", "commission_id": mine["commission_id"], "state": "queued"}
    said = cm.start_on_standing_order(P, [{"cid": mine["commission_id"], "job_id": "job-x", "from_duty": mine["from_duty"],
                                           "seat_run": {}}], {"job-x": j})
    assert "does not cover" in said[0]
    order()                                                                                    # E3
    assert SO.covers(SO.live(P), mine["from_duty"], SO.terms())
    assert beat()[seat]["run"]["standing_order"] == SO.live(P)["order_id"]


def test_g169_review1_sign_in_on_is_not_sign_in_on_for_outside_users(client, scene, monkeypatch):
    """O1 with sign-in on, the administrator's, the Owner's review accounts and an account whose maker is not recorded are no
    outside user, and what is not known is None, never a yes; O2 an account the platform's own route made for someone else
    is one, while it can sign in; O3 a users store that is not read whole is not known; O4 an entity's re-read reads the same
    fact; O5 sign-up open to the public meets it, and sign-up switched on behind the core's gate does not."""
    from agentic_core.auth import core
    from agentic_core.org import design, platform_org as PO
    W, _jobs = scene
    adm = W["H"]["adm"]
    assert core.auth_enabled() and design.outside_users()[0] is None                           # O1: a plain account, unrecorded
    with core._users_mutation():
        users = core._load_users_strict()
        for n in [n for n, a in users.items() if a.get("role") != "admin" and not core._review_kind_of(a)]:
            del users[n]
        core._save_users(users)
    assert design.outside_users()[0] is False and design.OUTSIDE_USERS not in design._signals(PO.record())
    name = _outside_reviewer(client, adm)                                                      # O2
    assert design.outside_users()[0] is True
    assert design._signals({"vsb_id": W["ea"]})[design.OUTSIDE_USERS] == design.outside_users()[1]   # O4
    assert name not in design.outside_users()[1]
    for held in ({"access_revoked": True}, {"suspended": True}, {"synthetic": True}):
        kept = core._load_users_strict()[name]
        _account(name, **held)
        assert design.outside_users()[0] is not True, held
        with core._users_mutation():
            users = core._load_users_strict()
            users[name] = kept
            core._save_users(users)
    assert design.outside_users()[0] is True
    with monkeypatch.context() as m:                                                           # O3
        m.setattr(core, "_load_users_strict", lambda: (_ for _ in ()).throw(OSError("made up")))
        assert design.outside_users()[0] is None and design.OUTSIDE_USERS not in design._signals(PO.record())
    _account(name, access_revoked=True)                                                        # O5
    monkeypatch.setenv("SELF_SERVE_SIGNUP_" + "ENABLED", "true")
    monkeypatch.setattr(core, "core_gate_refusal", lambda **_k: "made up: the core's rows are open")
    assert design.outside_users()[0] is not True
    monkeypatch.setattr(core, "core_gate_refusal", lambda **_k: "")
    assert design.outside_users()[0] is True


def test_g169_review1_a_refusal_stands_until_the_condition_itself_changes(client, scene, monkeypatch):
    """F1 a proposal a person deferred is closed and is not filed again while the condition stays met; F2 a seat applied and
    made latent again by a person is not proposed again; F3 a store not read is no change of the condition; F4 once the
    condition lapsed and is met again, each is proposed once; F5 a seat a person made latent before the loop first read the
    condition is left alone; F6 an entity's re-read keeps the same rule."""
    from agentic_core.api import commissions as cm, people
    from agentic_core.auth import core
    from agentic_core.org import design, platform_org as PO
    W, _jobs = scene
    adm = core._load_users()["admin"]
    name = _outside_reviewer(client, W["H"]["adm"])
    filed = {p["seat_id"]: p for p in PO.propose()}
    assert set(filed) == SIGNED_IN
    cm.transition(filed["coe_security"]["commission_id"], "proposed", "deferred", {"reason": "made up: not now"}, adm)

    def open_():
        return {p["seat_id"] for p in PO.proposals() if p["state"] == "proposed"}

    def move(op):
        people.change_platform_roster("cascade_ciso", op, _roster_record([f"platform_roster:cascade_ciso:{op}"]))
    assert PO.propose() == [] and open_() == {"cascade_ciso"}                                  # F1
    PO.apply(filed["cascade_ciso"]["proposal_id"], _roster_record(["platform_roster:cascade_ciso:active"]), adm)
    move("latent")
    assert PO.propose() == [] and PO.propose() == [] and open_() == set()                      # F2
    with monkeypatch.context() as m:                                                           # F3
        m.setattr(core, "_load_users_strict", lambda: (_ for _ in ()).throw(OSError("made up")))
        assert PO.propose() == []
    assert PO.propose() == [] and open_() == set()
    _account(name, access_revoked=True)                                                        # F4
    with core._users_mutation():
        users = core._load_users_strict()
        for n in [n for n, a in users.items() if a.get("role") != "admin" and not core._review_kind_of(a) and n != name]:
            del users[n]
        core._save_users(users)
    assert design.outside_users()[0] is False and PO.propose() == []
    clock = [design.time.time() + 5]
    monkeypatch.setattr(design, "_now", lambda: design.time.strftime("%Y-%m-%dT%H:%M:%SZ", design.time.gmtime(clock[0])))
    monkeypatch.setattr(PO, "_now", design._now)
    _outside_reviewer(client, W["H"]["adm"])
    assert {p["seat_id"] for p in PO.propose()} == SIGNED_IN and PO.propose() == [] and open_() == SIGNED_IN
    assert {p["seat_id"] for p in PO.findings()} == SIGNED_IN     # an answer from before the lapse answers nothing now
    #  F5: a store that never read the condition; the person's own latent is on the roster's record
    design._path().unlink()
    assert {p["seat_id"] for p in PO.propose()} == {"coe_security"}
    #  F6: the entity's own store, the same rule
    vid = _establish(client, SHOP, W["H"]["ann"])
    from agentic_core.api import vsb as _vsb
    e = _vsb._load_vsb(vid)
    mine = {p["seat_id"]: p for p in design.reread(e, "made up") if p.get("condition") == design.OUTSIDE_USERS}
    assert "cascade_ciso" in mine
    doc = json.loads(design._path().read_text(encoding="utf-8"))
    doc[vid]["proposals"] = [{**p, "state": "acted on by the owner"} if p["seat_id"] == "cascade_ciso" else p
                             for p in doc[vid]["proposals"]]
    design._path().write_text(json.dumps(doc), encoding="utf-8")
    assert "cascade_ciso" not in {p["seat_id"] for p in design.reread(e, "made up again")}
    assert "cascade_ciso" not in design.pending(e)


def test_g169_fu3006_a_quiet_run_says_in_one_line_whether_its_network_was_sealed(tmp_path):
    """T1 a run with -q, as the CI's is, prints the state once, and it is the state conftest reached; T2 a run that is not
    sealed says so and why."""
    import _net_seal as NS
    probe = ROOT / "integration_tests/test_g149_safety.py"
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-n", "0", "-p", "no:cacheprovider", "--no-header", str(probe),
                        "-k", "test_fu3006_where_the_run_is_not_sealed"], capture_output=True, text=True, timeout=300,
                       cwd=str(ROOT))
    said = [ln for ln in r.stdout.splitlines() if ln.startswith("network seal (FU-3006): ")]
    assert r.returncode == 0 and len(said) == 1, r.stdout[-800:]
    want = "SEALED" if NS.state()["sealed"] else "NOT SEALED"
    assert said[0].startswith(f"network seal (FU-3006): {want}") and sys.platform in said[0], said
    kept = NS.state()
    try:
        NS._STATE.update(sealed=False, how="this machine does not allow it (made up)")
        assert ": NOT SEALED" in NS.line() and NS.line().endswith("this machine does not allow it (made up)")
    finally:
        NS._STATE.update(kept)
