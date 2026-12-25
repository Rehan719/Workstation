"""G111 (P18.5, "Each entity's service identity"): one account per entity in the one users store; jobs run as it and
are refused otherwise. Rows FU-3123 (account_kind entity_service in core's store: no password, no sign-in, never an
administrator, never a person), FU-3124 (made only by the entity owner's act, typed back; Workstation's by the Owner's
command; one per entity), FU-3125 (an entity's jobs carry and validate it; another entity's, a person's, none or a
revoked one is refused), FU-3126 (revocation stops the jobs from their next claim; erasure and retention), FU-3127
(org/view.py lists it, never as a seat) and FU-3128 (every deciding writer refuses it, and the ivva identity per scope
with read-only grants).

Made-up records only, in this test's own data root; sign-in is set by monkeypatch in this process only. Nothing
connects outward, decides, releases a hold or deletes an entity."""
from __future__ import annotations

import asyncio
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401
from test_g17_org import _done, _got, _world  # noqa: E402


def _make(client, H, vid, kind="entity", typed=None):
    return client.post(f"/api/v1/org/{vid}/service-identity", headers=H,
                       json={"kind": kind, "typed": vid if typed is None else typed})


def _acct(vid, kind=None):
    from agentic_core.auth import core, entity_service as es
    _n, a = es.find(core._load_users_strict(), vid, kind or es.ENTITY_KIND)
    return a


def _entity_world(client, monkeypatch, tmp_path, tag):
    from agentic_core.api import commissions as cm
    from agentic_core.organism import jobs
    W = _world(client, monkeypatch, tmp_path, tag)
    monkeypatch.setattr(jobs, "jobs_dir", lambda: tmp_path / f"{tag}_jobs")
    return W, cm, jobs


def _authorised(client, W):
    H, ea = W["H"], W["ea"]
    c = _got(client.post(f"/api/v1/organism/commissions/entity/{ea}", headers=H["ann"],
                         json={"what": "a made-up note on our own plan", "where": "plan"}))["commission"]
    _got(client.post(f"/api/v1/organism/commissions/{c['id']}/transition", headers=H["ann"], json={
        "from_state": "proposed", "to": "authorised", "evidence": {"board_ratified": True}}))
    return c


# ══ FU-3123, FU-3124: one account per entity, made by its owner's act; no password, no sign-in ════════════════════
def test_g111_fu3123_fu3124_the_owner_makes_one_account_with_no_password_and_no_sign_in(client, monkeypatch, tmp_path):
    from agentic_core.auth import core, entity_service as es, set_password
    W = _world(client, monkeypatch, tmp_path, "g111a")
    H, N, ea = W["H"], W["N"], W["ea"]
    try:
        none = "vsb-g111-" + "0" * 8
        for who in ("bo", "q", "r"):                       # nobody but the owner: answered as for no entity
            a, b = _make(client, H[who], ea), _make(client, H[who], none)
            assert a.status_code == b.status_code == 404 and a.json() == b.json(), (who, a.text[:200])
        assert _make(client, H["ann"], "platform").status_code == 404     # Workstation's: the Owner's command only
        assert _make(client, H["ann"], ea, typed="not-it").status_code == 422
        assert _acct(ea) is None, "a refused act made an account"
        made = _got(_make(client, H["ann"], ea))
        assert made["service_identity"]["password"] is False and made["service_identity"]["counted_as_person"] is False
        acct = _acct(ea)
        assert acct["account_kind"] == es.ENTITY_KIND and acct["role"] == "entity_service" != "admin"
        assert acct["vsb_id"] == ea and acct["made_by"] == es.COMMAND and N["ann_id"] in acct["made_by_account"]
        assert "hashed_password" not in acct and not acct.get("api_keys")
        again = _make(client, H["ann"], ea)
        assert again.status_code == 409 and "one per scope" in again.text
        users_before = json.dumps(core._load_users_strict(), sort_keys=True)
        #  NO SIGN-IN: even with a password planted in the record by hand, no sign-in is started or token issued
        with core._users_mutation():
            us = core._load_users_strict()
            us[acct["username"]]["hashed_password"] = core._pwd_ctx.hash("a made-up planted password g111")
            core._save_users(us)
        t = client.post("/api/v1/auth/token", data={"username": acct["username"],
                                                    "password": "a made-up planted password g111"})
        assert t.status_code == 403 and t.json()["detail"] == es.SIGN_IN_REFUSED, t.text[:300]
        assert not core._load_users_strict()[acct["username"]].get(core.REFRESH_CHAINS)
        #  a token forged for it (signed with the platform's own secret) is not answered either
        held = core._load_users_strict()[acct["username"]]
        forged = core._make_token({**core._claims(held, "access"), "gen": core._token_gen(held), "chain": "x"}, 5)
        me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {forged}"})
        assert me.status_code in (401, 403) and me.status_code != 200, me.text[:200]
        with core._users_mutation():
            us = core._load_users_strict()
            us[acct["username"]].pop("hashed_password")
            core._save_users(us)
        assert json.dumps(core._load_users_strict(), sort_keys=True) == users_before
        #  set_password refuses it; no administrator check accepts it
        monkeypatch.setattr("getpass.getpass", lambda *_a, **_k: pytest.fail("a password was asked for"))
        #  CHANGED ON PURPOSE (G131, 2026-12-25, the records pass): the command reads the users store through
        #  config.data_path; pointed at the store this test wrote, so the refusal is the service identity's own and not
        #  "no account named" (a blind removing the refusal stayed green before)
        import pathlib as _pl
        monkeypatch.setattr("agentic_core.config.data_path",
                            lambda name, *_a, **_k: _pl.Path(core._USER_STORE) if name == "users.json" else _pl.Path(name))
        import contextlib as _cl
        import io as _io
        _err = _io.StringIO()
        with _cl.redirect_stderr(_err):
            assert set_password.main([acct["username"]]) == 1
        assert "no account named" not in _err.getvalue() and "refused" in _err.getvalue(), _err.getvalue()
        #  G131 review: the refusal is the service identity's own, not any other one met first (a blind refusing
        #  every account as if its hasher were missing, with G111's refusal removed, stayed green)
        assert es.NO_PASSWORD in " ".join(_err.getvalue().split()), _err.getvalue()
        assert "hashed_password" not in _acct(ea)
        with pytest.raises(Exception) as e:
            asyncio.run(core.require_admin(acct))
        assert getattr(e.value, "status_code", None) == 403
        with pytest.raises(Exception) as e:
            core._start_chain(dict(acct))
        assert getattr(e.value, "status_code", None) == 403
    finally:
        _done(W)


# ══ FU-3125, FU-3126: an entity's jobs run as its identity, and are refused otherwise ═════════════════════════════
def test_g111_fu3125_fu3126_a_job_runs_as_its_entitys_identity_and_is_refused_otherwise(client, monkeypatch, tmp_path):
    from agentic_core.auth import entity_service as es
    W, cm, jobs = _entity_world(client, monkeypatch, tmp_path, "g111j")
    H, N, ea, eb = W["H"], W["N"], W["ea"], W["eb"]
    on = {"switch_on": lambda s: True}
    try:
        c = _authorised(client, W)
        url = f"/api/v1/organism/commissions/{c['id']}/entity-job"
        r = client.post(url, headers=H["ann"], json={"from_state": "authorised"})
        assert r.status_code == 409 and "NO_SERVICE_IDENTITY" in r.text and not jobs.fold(jobs.read_rows()), r.text
        _got(_make(client, H["ann"], ea))
        _got(_make(client, H["ann"], eb))
        mine, other = _acct(ea), _acct(eb)
        #  a job claiming another entity's identity, a person's, or none: ended at its claim, never run
        bad = [jobs.enqueue(cm.ENTITY_JOB_KIND, commission_id=c["id"], payload={"vsb_id": ea, "as": other["user_id"]}),
               jobs.enqueue(cm.ENTITY_JOB_KIND, commission_id=c["id"], payload={"vsb_id": ea, "as": N["ann_id"]}),
               jobs.enqueue(cm.ENTITY_JOB_KIND, commission_id=c["id"])]
        assert jobs.claim([cm.ENTITY_JOB_KIND], **on) is None
        q = jobs.fold(jobs.read_rows())
        assert [q[j["id"]]["state"] for j in bad] == ["failed"] * 3
        assert "another entity's" in q[bad[0]["id"]]["reason"] and "not an entity's" in q[bad[1]["id"]]["reason"]
        assert "no service identity" in q[bad[2]["id"]]["reason"]
        #  run() refuses as well, read again now (a job handed to it directly)
        got = asyncio.run(jobs.run(dict(bad[0], state="leased", lease={"holder": jobs.this_holder(), "attempt": 1}),
                                   jobs.this_holder()))
        assert "another entity's" in json.dumps(got)
        #  the founder's route: the job carries THIS entity's live identity, and runs as it
        got = _got(client.post(url, headers=H["ann"], json={"from_state": "authorised"}))
        job = jobs.fold(jobs.read_rows())[got["job"]["id"]]
        assert job["payload"] == {"vsb_id": ea, "as": mine["user_id"]}
        with pytest.raises(ValueError):
            cm.run_entity_job(job)                       # not running as the identity: nothing read or composed
        with es.running_as(other), pytest.raises(ValueError):
            cm.run_entity_job(job)                       # as another entity's: nothing read of this one
        assert cm.read_all()["commissions"][c["id"]]["state"] == "in_progress"
        leased = jobs.claim([cm.ENTITY_JOB_KIND], **on)
        assert leased and leased["id"] == job["id"]
        seen = {}
        real = cm.run_entity_job

        def spy(j):
            seen["acting"] = es.acting()
            return real(j)
        monkeypatch.setattr(cm, "run_entity_job", spy)
        done = asyncio.run(jobs.run(leased))
        assert done["ok"] and seen["acting"]["account_id"] == mine["user_id"] and seen["acting"]["scope"] == ea, done
        assert cm.read_all()["commissions"][c["id"]]["state"] == "delivered"
        assert es.acting() is None
        #  REVOKED by the owner (typed back): the entity's next job is refused at its claim; the account is kept
        assert client.post(f"/api/v1/org/{ea}/service-identity/revoke", headers=H["ann"],
                           json={"typed": "no"}).status_code == 422
        for who in ("bo", "q", "r"):
            assert client.post(f"/api/v1/org/{ea}/service-identity/revoke", headers=H[who],
                               json={"typed": ea}).status_code == 404
        _got(client.post(f"/api/v1/org/{ea}/service-identity/revoke", headers=H["ann"], json={"typed": ea}))
        late = jobs.enqueue(cm.ENTITY_JOB_KIND, commission_id=c["id"], payload={"vsb_id": ea, "as": mine["user_id"]})
        assert jobs.claim([cm.ENTITY_JOB_KIND], **on) is None
        assert "revoked" in jobs.fold(jobs.read_rows())[late["id"]]["reason"]
        kept = _acct(ea)
        assert kept["user_id"] == mine["user_id"] and kept.get("access_revoked")
        #  CHANGED ON PURPOSE (G114, FU-3130): the owner's typed-back make gives a NEW identity once one is revoked;
        #  the revoked account is kept as it is (what it did stays its own) and never re-activated
        again = _got(_make(client, H["ann"], ea))
        assert again["service_identity"]["scope"] == ea and _acct(ea)["user_id"] != mine["user_id"]
        assert next(a for a in __import__("agentic_core.auth.core", fromlist=["x"])._load_users_strict().values()
                    if a.get("user_id") == mine["user_id"]).get("access_revoked")
        assert _make(client, H["ann"], ea).status_code == 409          # still one live per scope
    finally:
        _done(W)


# ══ FU-3128 (wave4.md's draft row 4177): no service identity decides; the ivva identity reads its own scope only ═════════════════════
def test_g111_fu3128_every_deciding_writer_refuses_a_service_identity_and_ivva_reads_only(client, monkeypatch,
                                                                                         tmp_path):
    from fastapi import HTTPException
    from agentic_core import owner_records
    from agentic_core.api import change_control as cc, scholar_review
    from agentic_core.auth import entity_service as es, owner_ids
    from agentic_core.ops import approvals
    W = _world(client, monkeypatch, tmp_path, "g111d")
    H, ea, eb = W["H"], W["ea"], W["eb"]
    try:
        iv = _got(_make(client, H["ann"], ea, kind="ivva"))["service_identity"]
        assert iv["grants_are"] == "read only" and set(iv["grants"]) == set(es.IVVA_GRANTS)
        _got(_make(client, H["ann"], ea))
        ivva, mine = _acct(ea, es.IVVA_KIND), _acct(ea)
        assert ivva["role"] == "ivva" and es.is_ivva(ivva) and not es.is_entity_service(ivva)
        #  the table names every deciding writer, each importable
        import importlib
        for _what, where, fn in es.DECIDING_WRITERS:
            mod = where[:-3].replace("/", ".")
            assert callable(getattr(importlib.import_module(mod), fn)), where
        for who in (ivva, mine):
            with pytest.raises(HTTPException) as e:
                cc.refuse_loop_principal(who)            # Change Control's decisions and the Board's ratifications
            assert e.value.status_code == 403 and e.value.detail == es.DECIDE_REFUSAL
            assert owner_ids.person_refusal(who) == owner_ids.PERSON_ONLY       # a consent, a mandate, a review
            assert owner_ids.is_owner(who, {"vsb_id": ea, "owner_id": W["N"]["ann"]}) is False
        #  a job running as the identity: the Owner's records, a scholar's decision, an approval and the console refuse
        with es.running_as(ivva):
            with pytest.raises(owner_records.Refused) as e:
                owner_records.record("children-release", "release")
            assert es.DECIDE_RULE in str(e.value)
            out = scholar_review.decide("g111-made-up-item", "a-made-up-reviewer", True)
            assert out["ok"] is False and out["reason"] == "service_identity"
            with pytest.raises(approvals.Refused):
                asyncio.run(approvals.file_approval({"action_id": "x"}, "someone"))
            with pytest.raises(HTTPException):
                cc.refuse_loop_principal(None)
            assert owner_ids.person_refusal({"user_id": W["N"]["ann_id"], "username": W["N"]["ann"]}) is not None
            monkeypatch.setenv("AUTH_ENABLED", "false")
            assert "service identity" in str(approvals.console_refusal(env={}, isatty=lambda: True,
                                                                       ttyname=lambda: "/dev/pts/0"))
            monkeypatch.setenv("AUTH_ENABLED", "true")
        assert es.acting() is None
        #  read-only grants, own scope only: isolation by entity
        assert es.may_read(ivva, "change_control", ea) and not es.may_read(ivva, "change_control", eb)
        assert not es.may_read(ivva, "users", ea) and not es.may_write(ivva, "change_control", ea)
        assert not es.may_write(ivva, "commissions", ea)
        assert es.may_read(mine, "commissions", ea) and not es.may_read(mine, "commissions", eb)
        assert not es.may_read(mine, "commissions", "platform")
    finally:
        _done(W)


# ══ FU-3123, FU-3126, FU-3127: never counted as a person; erasure; the organisation view ═══════════════════════════
def test_g111_fu3127_a_service_identity_is_never_counted_as_a_person_nor_a_seat(client, monkeypatch, tmp_path):
    from agentic_core.auth import core, entity_service as es, erase_person
    W = _world(client, monkeypatch, tmp_path, "g111p")
    H, N, ea = W["H"], W["N"], W["ea"]
    try:
        before = _got(client.get("/api/v1/auth/users", headers=H["adm"]))
        _got(_make(client, H["ann"], ea))
        _got(_make(client, H["ann"], ea, kind="ivva"))
        after = _got(client.get("/api/v1/auth/users", headers=H["adm"]))
        assert after["people"] == before["people"] and after["total"] == before["total"] + 2
        assert after["service_identities"] == before["service_identities"] + 2
        rows = [u for u in after["users"] if u.get("service_identity")]
        assert sorted(u["service_identity"] for u in rows) == sorted(
            [f"service identity: entity ({ea})", f"service identity: ivva ({ea})"])
        assert all(u["counted_as_person"] is False for u in rows)
        assert all("counted_as_person" not in u for u in after["users"] if u["username"] in (N["ann"], N["bo"]))
        acct = _acct(ea)
        assert not es.is_person(acct) and not core.is_child_account(acct)
        assert not {"age_band", "under_13", "birth_date", "consent"} & set(acct)
        #  the people register: never a person in a seat
        r = client.put(f"/api/v1/people/{ea}/seats/dir_finance/fill", headers=H["ann"],
                       json={"kind": "person", "label": "Made Up", "account_id": acct["user_id"]})
        assert r.status_code == 422 and r.json()["detail"] == es.NOT_A_SEAT, r.text[:300]
        #  the organisation view lists it as a service identity, never as a seat
        v = _got(client.get(f"/api/v1/org/{ea}/view", headers=H["ann"]))
        said = [s["said"] for s in v["service_identities"]]
        assert "service identity: entity" in said and "service identity: ivva" in said
        assert acct["user_id"] not in json.dumps(v["seats"]) and acct["username"] not in json.dumps(v)
        assert "not built" not in v["basis"]["service_identities"]
        #  erasure: not a person's; revoked and kept, never erased
        monkeypatch.setattr("builtins.input", lambda *_a: pytest.fail("a name was asked for"))
        assert erase_person.main([acct["username"]]) == 1
        assert _acct(ea) is not None
    finally:
        _done(W)


def test_g111_the_registers_name_the_service_identity():
    reg = json.loads((ROOT / "docs/RETENTION_REGISTER.json").read_text(encoding="utf-8"))
    assert "entity_service" in json.dumps(reg)
    census = json.loads((ROOT / "docs/CAPABILITY_CENSUS.json").read_text(encoding="utf-8"))
    ids = {c["id"] for c in census["capabilities"]}
    assert {"route:POST /api/v1/org/{vsb_id}/service-identity",
            "route:POST /api/v1/org/{vsb_id}/service-identity/revoke"} <= ids
    fu = json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))
    rows = {r["id"]: r for r in fu["items"]}
    #  the landing (W3453) numbered the placeholder rows FU-5000..5005 as FU-3123..3128
    assert all(f"FU-{n}" in rows and rows[f"FU-{n}"]["slot"] == "P18.5" for n in range(3123, 3129))


# ══ G111 review 1: the owner's erasure takes their account id out of the identity; the console never makes it a person
def test_g111r1_the_owners_erasure_takes_their_id_out_and_the_console_never_makes_one_a_person(client, monkeypatch,
                                                                                                tmp_path):
    from fastapi import HTTPException
    from agentic_core.api import qep_admin as qa
    from agentic_core.auth import core, entity_service as es, erase_person
    W = _world(client, monkeypatch, tmp_path, "g111r")
    H, N, ea = W["H"], W["N"], W["ea"]
    try:
        _got(_make(client, H["ann"], ea))
        _got(_make(client, H["ann"], ea, kind="ivva"))
        _got(client.post(f"/api/v1/org/{ea}/service-identity/revoke", headers=H["ann"], json={"typed": ea}))
        uid = N["ann_id"]
        assert uid in json.dumps(_acct(ea)) and uid in json.dumps(_acct(ea, es.IVVA_KIND))
        #  THE ADMIN CONSOLE: listed as a service identity, not among the people; its role is never a person's
        adm = core._load_users_strict()["admin"]
        got = asyncio.run(qa.console_accounts(adm))
        rows = [r for r in got["accounts"] if r.get("service_identity")]
        assert len(rows) == 2 and all(r["counted_as_person"] is False for r in rows), got["accounts"]
        assert got["service_identities"] == 2 and got["people"] == got["total"] - 2
        assert all("service_identity" not in r for r in got["accounts"] if r["username"] in (N["ann"], N["bo"]))
        before = json.dumps(core._load_users_strict(), sort_keys=True)
        for kind in (es.ENTITY_KIND, es.IVVA_KIND):
            with pytest.raises(HTTPException) as e:
                asyncio.run(qa.console_set_role(_acct(ea, kind)["username"], qa.RoleRequest(role="user"), adm))
            assert e.value.status_code == 409 and e.value.detail == qa.ROLE_IS_THE_COMMANDS
        assert json.dumps(core._load_users_strict(), sort_keys=True) == before
        #  THE OWNER'S ERASURE (the hook table's row): their account id leaves the identity; the identity is kept
        assert "g111_service_identities" in erase_person.HOOKS
        n = erase_person.run_hook(erase_person.HOOKS["g111_service_identities"][2], N["ann"],
                                  core._load_users_strict()[N["ann"]])
        assert n == 2
        for kind in (es.ENTITY_KIND, es.IVVA_KIND):
            kept = _acct(ea, kind)
            assert kept is not None and uid not in json.dumps(kept) and es.ERASED in kept["made_by_account"]
        assert es.ERASED in _acct(ea)["access_revoked"]["by"] and _acct(ea).get("access_revoked")
        assert erase_person.run_hook(erase_person.HOOKS["g111_service_identities"][2], N["bo"],
                                     core._load_users_strict()[N["bo"]]) == 0
    finally:
        _done(W)
