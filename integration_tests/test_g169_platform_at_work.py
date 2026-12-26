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

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401
from test_g17_org import _got  # noqa: E402
from test_g114_end_to_end import SHOP, _establish  # noqa: E402
from test_g135_every_role_does_its_duty import P, _check, _open, _run_all, scene  # noqa: E402,F401
from test_g136c_cockpit_org import _issued_key, _roster_record  # noqa: E402

PAGE = ROOT / "apps/workstation-superapp/src/components/org/OrganisationAtWork.tsx"
BASE = f"/api/v1/org/{P}"
SIGNED_IN = {"cascade_ciso", "coe_security"}       # the latent seats the catalogue activates on "sign-in on for outside users"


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
    """S1 with sign-in on, each latent seat whose own condition that is is proposed active by Workstation's loop, in the
    words an entity's re-read uses; S2 no other latent seat is, and never the Board's or IVVA's; S3 it is proposed once and applies
    nothing; S4 with sign-in off nothing is proposed; S5 a seat already active is not."""
    from agentic_core.api import people
    from agentic_core.org import design, platform_org as PO
    W, _jobs = scene
    with monkeypatch.context() as m:
        m.setenv("AUTH_ENABLED", "false")
        assert PO.findings() == []                                                             # S4
    roster = json.dumps(people.platform_roster_seats(), sort_keys=True)
    found = PO.findings()
    assert {(p["seat_id"], p["propose"]) for p in found} == {(s, "active") for s in SIGNED_IN}   # S1, S2
    assert next(p for p in found if p["seat_id"] == "cascade_ciso") == design.condition_met("cascade_ciso", "sign-in on for outside users",
                                            {"sign-in on for outside users": "sign-in is on"})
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
