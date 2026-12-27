"""G168 (FU-2097) - capture again the last thirteen fixtures whose first capture scripts could not be kept (each gave a switch a
value in its own process, built an outside address, named the tester sandbox's variable or imported the Quran content
provider's module): AgreementsPanel, AssetsPanel, WaitingPanel, InvitePanel, Sidebar.reviewer, Accounts, Withheld,
SoleTrader, SoleTraderDue, TimeLimitPanel, LawSources, HifzPractice.listen and QEPStudio.consent (.fixture.json each).

A TEST, not a script: copied into a copy's integration_tests/ and run there by -k test_g168_capture with CAPTURE_OUT
naming a folder; with it unset each is skipped and writes nothing. Every switch is set by monkeypatch, in the test's own
process only; every account, record and figure is made up, on stores in the test's own folder; no model is installed.

NO OUTSIDE HOST IS REACHED. A publisher (legislation, guidance, judgments, the recitation source) is answered by a
stand-in put in the place of the one HTTP client the module opens, or of the module's own reader; anything else it is
asked for fails the capture. The recitation source is stood in for at that client, so its module is not imported or
named here (only the religious-domain API may import it), and the words of a verse are placeholders, never Arabic. The
sandbox's variable is read from the module that owns it and set by monkeypatch, on a made-up sandbox in the test's folder.

WHAT A RERUN IS COMPARED BY is each answer's status and the names of its fields (same_shape), printed, never written
over the kept fixture: ids, instants and the platform's own current lists are the run's own."""
import datetime
import json
import os
import pathlib
import uuid

import pytest

try:
    from test_mvp_spine import client, _m18_people  # noqa: F401
except ImportError:                                 # appended to the spine itself: both are already here
    pass

SRC = "apps/workstation-superapp/src"
PW = "g168 a made-up password"
KEPT_TREE = pathlib.Path(__file__).resolve().parents[1]


def same_shape(old, new, at=""):
    """What a new capture's answers have that the kept ones do not, and the reverse: statuses and field names only. Every
    item of a list is read (an item of either list with a field no item of the other has is said)."""
    if isinstance(old, dict) and isinstance(new, dict):
        out = [f"{at}/{k} {'gone' if k in old else 'new'}" for k in sorted(set(old) ^ set(new))]
        for k in sorted(set(old) & set(new)):
            if k == "status" and old[k] != new[k] and isinstance(old[k], int):
                out.append(f"{at}/status {old[k]} is now {new[k]}")
            out += same_shape(old[k], new[k], f"{at}/{k}")
        return out
    if isinstance(old, list) and isinstance(new, list):
        if bool(old) != bool(new):
            return [f"{at} had {len(old)} item(s) and has {len(new)}"]
        whole = [{}, {}]
        for side, rows in zip(whole, (old, new)):
            for r in rows:
                if isinstance(r, dict):
                    side.update({k: v for k, v in r.items() if k not in side or side[k] in (None, [], {})})
        return same_shape(whole[0], whole[1], at + "[]")
    return []


def _asked_for():
    if not os.environ.get("CAPTURE_OUT"):
        pytest.skip("a capture: run only with CAPTURE_OUT naming a folder")


def _write(rel, obj):
    p = pathlib.Path(os.environ["CAPTURE_OUT"]) / SRC / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    lines = same_shape(json.loads((KEPT_TREE / SRC / rel).read_text(encoding="utf-8")), obj)
    print(f"{rel}: {len(lines)} difference(s) from the kept fixture")
    for line in lines:
        print("  differs:", rel, line)


class _Answers(dict):
    """The answers kept, by name: keep(name, response) keeps {status, body} and gives the body."""

    def keep(self, name, r, **more):
        kind = r.headers.get("content-type", "")
        self[name] = {**more, "status": r.status_code, **({"body": r.json()} if kind.startswith("application/json") else {})}
        return self[name].get("body")


def _day(n):
    return (datetime.datetime.now(datetime.timezone.utc).date() + datetime.timedelta(days=n)).isoformat()


def _own_data(monkeypatch, tmp_path):
    """The data root in the test's own folder (a store asks config.data_path as it opens): name -> its path."""
    from agentic_core import config
    data = tmp_path / "data"
    data.mkdir()
    monkeypatch.setattr(config, "data_path", lambda *parts: data.joinpath(*parts))
    return data.joinpath


def _torn(client, out, name, path, url, h):
    """The answer while the store's file is torn, and the file put back."""
    whole = path.read_bytes()
    path.write_text("{ torn", encoding="utf-8")
    out.keep(name, client.get(url, headers=h))
    path.write_bytes(whole)


def test_g168_capture_the_agreement_records(client, monkeypatch, tmp_path):
    _asked_for()
    own = _own_data(monkeypatch, tmp_path)
    A, P = "/api/v1/agreements", "/api/v1/agreements/parties"
    out = _Answers(captured_on=_day(0))
    out.keep("list_off", client.get(A))
    out.keep("parties_off", client.get(P))
    #  one contract between two of this platform's own entities, stood in for its store: the list says it is not an agreement
    from agentic_core.api import economy
    made = [{
        "id": "ctr-0123456789", "client_vsb": "vsb-0123456789", "provider_vsb": "vsb-9876543210", "brief": "w1081 a made-up brief",
        "price_wst": 10.0, "status": "offered", "delivery": None, "settlement": None, "offered_at": _day(0) + "T00:00:00Z"}]
    offered = []
    monkeypatch.setattr(economy, "_load_contracts", lambda: offered)
    monkeypatch.setattr(economy, "_require_economy_access", lambda vid, user: None)
    sign_in = _m18_people(client, monkeypatch, tmp_path, ["w1081-made-up-person", "w1103-made-up-second-person"])
    h, h2 = sign_in("w1081-made-up-person"), sign_in("w1103-made-up-second-person")
    out.keep("list_empty", client.get(A, headers=h))
    out.keep("parties_empty", client.get(P, headers=h))
    body = {"kind": "registered_body", "name": "W1081 Made-up Supplies Ltd", "registered_on": "a made-up register (W1081)",
            "registered_number": "W1081-0001", "read_from": "the made-up register's page for it", "read_on": _day(-1)}
    out.keep("party_refused", client.post(P, headers=h, json={**body, "read_on": _day(30)}))
    sup = out.keep("party_body", client.post(P, headers=h, json=body))["party"]["id"]
    cus = out.keep("party_person", client.post(P, headers=h, json={
        "kind": "person", "name": "Ann W1081-Madeup", "read_from": "the signature block of the made-up draft",
        "read_on": _day(-1)}))["party"]["id"]
    out.keep("parties_two", client.get(P, headers=h))
    offered += made
    text = "W1081 made-up agreement: the supplier supplies made-up goods to the customer."
    draft = {"title": "W1081 Made-up Supply", "text": text}
    out.keep("draft_refused", client.post(A, headers=h, json={**draft, "parties": [
        {"party_id": sup, "role": "supplier"}, {"party_id": sup, "role": "customer"}]}))
    one = out.keep("draft", client.post(A, headers=h, json={**draft, "parties": [
        {"party_id": sup, "role": "supplier"}, {"party_id": cus, "role": "customer"}]}))
    R, v1 = f"{A}/{one['id']}", one["current"]["hash"]
    out.keep("read_drafted", client.get(R, headers=h))
    out.keep("list_one", client.get(A, headers=h))
    out.keep("review", client.post(f"{R}/review", headers=h, json={"hash": v1, "note": "read against the made-up order"}))
    out.keep("approve", client.post(f"{R}/approve", headers=h, json={"hash": v1}))
    second = text + " A second made-up clause."
    v2 = out.keep("text", client.put(f"{R}/text", headers=h, json={"text": second, "from_hash": v1}))["current"]["hash"]
    out.keep("approve_old", client.post(f"{R}/approve", headers=h, json={"hash": v1}))
    out.keep("approve2", client.post(f"{R}/approve", headers=h, json={"hash": v2}))
    out.keep("review_refused", client.post(f"{R}/review", headers=h, json={"hash": v1}))
    out.keep("text_refused", client.put(f"{R}/text", headers=h, json={"text": second, "from_hash": v2}))
    signs = {"party_id": sup, "name": "Bo W1081-Madeup", "capacity": "director, as stated",
             "authority_as_stated": "authorised by the board, as a made-up minute says",
             "stated_by": "the company secretary, as stated"}
    out.keep("signatory_refused", client.post(f"{R}/signatories", headers=h, json={**signs, "party_id": "w1103-not-a-party"}))
    out.keep("signatory", client.post(f"{R}/signatories", headers=h, json=signs))
    done = {"hash": v2, "signed_on": _day(-1), "evidence": "the signed made-up copy, as stated",
            "formalities_met": ["signed by both parties, as stated"]}
    out.keep("executed", client.post(f"{R}/executed", headers=h, json=done))
    out.keep("executed_refused", client.post(f"{R}/executed", headers=h, json=done))
    force = {"from_date": _day(-1), "basis": "clause 2, as read"}
    out.keep("in_force", client.post(f"{R}/in-force", headers=h, json=force))
    out.keep("in_force_refused", client.post(f"{R}/in-force", headers=h, json=force))
    owes = {"owed_by": sup, "owed_to": cus, "what": "deliver the made-up goods", "clause": "clause 3", "due_on": _day(10)}
    out.keep("obligation_refused", client.post(f"{R}/obligations", headers=h, json={**owes, "owed_to": sup}))
    oid = out.keep("obligation", client.post(f"{R}/obligations", headers=h, json=owes))["obligations"][0]["id"]
    out.keep("obligation_two", client.post(f"{R}/obligations", headers=h, json={
        "owed_by": cus, "owed_to": sup, "what": "pay the made-up price", "clause": "clause 4", "due_on": _day(-3)}))
    out.keep("confirmed", client.post(f"{R}/obligations/{oid}/confirm", headers=h, json={}))
    out.keep("confirm_again", client.post(f"{R}/obligations/{oid}/confirm", headers=h, json={}))
    out.keep("notice", client.post(f"{R}/notice", headers=h, json={"as_stated": "thirty days in writing, as stated",
                                                                   "clause": "clause 9"}))
    out.keep("notice_refused", client.post(f"{R}/notice", headers=h, json={"as_stated": "thirty days", "clause": ""}))
    out.keep("ended_refused", client.post(f"{R}/ended", headers=h, json={"on": _day(-2), "how": "by notice, as stated"}))
    out.keep("ended", client.post(f"{R}/ended", headers=h, json={"on": _day(0), "how": "by notice, as stated"}))
    out.keep("list_last", client.get(A, headers=h))
    _torn(client, out, "list_unread", own("agreements.json"), A, h)
    offered.clear()
    ids = [client.post(P, headers=h2, json=b).json()["party"]["id"] for b in (
        {**body, "name": "W1103 Made-up Second Supplies Ltd", "registered_number": "W1103-0002"},
        {"kind": "person", "name": "Dee W1103-Madeup", "read_from": "the made-up second draft", "read_on": _day(-1)})]
    out.keep("second_parties", client.get(P, headers=h2))
    pair = [{"party_id": ids[0], "role": "supplier"}, {"party_id": ids[1], "role": "customer"}]
    drafts = {k: out.keep(f"second_draft_{k}", client.post(A, headers=h2, json={
        "title": f"W1103 Made-up {t}", "text": f"W1103 made-up {t.lower()} agreement: the supplier supplies made-up goods.",
        "parties": pair}))["id"] for k, t in (("a", "First"), ("b", "Second"))}
    out.keep("second_list", client.get(A, headers=h2))
    for k, i in drafts.items():
        out.keep(f"second_read_{k}", client.get(f"{A}/{i}", headers=h2))
    _write("components/AgreementsPanel.fixture.json", out)


def test_g168_capture_the_asset_records(client, monkeypatch, tmp_path):
    _asked_for()
    from agentic_core.api import assets as as_
    own = _own_data(monkeypatch, tmp_path)
    A, U = "/api/v1/agreements", "/api/v1/assets"
    out = _Answers(captured_on=_day(0))
    out.keep("list_off", client.get(U))
    h = _m18_people(client, monkeypatch, tmp_path, ["w1083-made-up-person"])("w1083-made-up-person")
    ids = [client.post(f"{A}/parties", headers=h, json={"read_from": "a made-up register (W1083)", "read_on": _day(-1), **b})
           .json()["party"]["id"] for b in (
        {"kind": "registered_body", "name": "W1083 Made-up Robot Leasing Ltd", "registered_on": "a made-up register",
         "registered_number": "W1083-1"}, {"kind": "person", "name": "Eve W1083-Madeup"})]
    lid = client.post(A, headers=h, json={"title": "W1083 Made-up Robot Lease", "text": "w1083 a made-up lease of a made-up robot",
                                          "parties": [{"party_id": ids[0], "role": "lessor"},
                                                      {"party_id": ids[1], "role": "lessee"}]}).json()["id"]
    out.keep("parties", client.get(f"{A}/parties", headers=h))
    out.keep("agreements", client.get(A, headers=h))
    out.keep("list_empty", client.get(U, headers=h))
    body = {"what": "a made-up delivery robot, serial W1083-1", "kind": "robot", "owned_by": ids[0], "possessed_by": ids[1],
            "agreement_id": lid}
    out.keep("asset_refused", client.post(U, headers=h, json={**body, "agreement_id": ""}))
    aid = out.keep("asset", client.post(U, headers=h, json=body))["id"]
    out.keep("list_one", client.get(U, headers=h))
    E = f"{U}/{aid}/evidence"
    ready = {"fact": "readiness", "evidence": "a made-up declaration, as stated", "lapses_on": _day(400)}
    out.keep("ev_refused", client.post(E, headers=h, json=ready))
    for name, fact, words, lapses in (
            ("ev_right", "right_to_use", "the made-up lease, clause 2, as stated", _day(400)),
            ("ev_conformity", "maker_conformity", "the maker's made-up declaration of conformity, as stated", _day(400)),
            ("ev_safety", "user_safety", "a made-up risk assessment, as stated", _day(10)),
            ("ev_insurance", "insurance", "a made-up policy that ended yesterday, as stated", _day(-1))):
        out.keep(name, client.post(E, headers=h, json={"fact": fact, "evidence": words, "lapses_on": lapses}))
    out.keep("ev_ready", client.post(E, headers=h, json={**ready, "named_person": "Dee W1083-Madeup, as named"}))
    out.keep("asset_workplace", client.post(U, headers=h, json={
        **body, "what": "a made-up workshop robot, serial W1083-2", "use": "workplace"}))
    out.keep("use_footway", client.post(f"{U}/{aid}/use", headers=h, json={"use": "footway"}))
    out.keep("list_two", client.get(U, headers=h))
    with monkeypatch.context() as mp:                   # eleven days on: the safety evidence has lapsed under the declaration
        later = datetime.date.fromisoformat(_day(11))
        mp.setattr(as_, "_today", lambda: later)
        out.keep("read_withdrawn", client.get(f"{U}/{aid}", headers=h))
    _torn(client, out, "list_unread", own("assets.json"), U, h)
    _torn(client, out, "parties_unread", own("agreement_parties.json"), f"{A}/parties", h)
    _torn(client, out, "agreements_unread", own("agreements.json"), A, h)
    _write("components/AssetsPanel.fixture.json", out)


def test_g168_capture_what_waits_on_a_person(client, monkeypatch, tmp_path):
    _asked_for()
    own = _own_data(monkeypatch, tmp_path)
    import time
    from agentic_core.api import change_control as cc
    from agentic_core.projects import api as pj
    for name, mod, attr in (("projects", pj, "_STORE"), ("proposals", pj, "_PROPOSALS_DIR"), ("cca", cc, "_CCA_STORE")):
        (tmp_path / name).mkdir()
        monkeypatch.setattr(mod, attr, tmp_path / name)
    W, A = "/api/v1/waiting", "/api/v1/agreements"

    def project(title, h=None):
        pid = client.post("/api/v1/projects/", headers=h, json={"title": title, "description": "a made-up project (W1087)"}).json()["id"]
        p = pj._load(pid)
        p.outputs.append(pj.ProjectOutput(output_id=f"w1087-{pid[:8]}", stage=p.stage, created_at=time.time(),
                                          download_url="/w1087", preview="w1087", served_by="native"))
        pj._save(p)
        r = client.post(f"/api/v1/projects/{pid}/propose-advance", headers=h)
        assert r.status_code == 201, r.text[:300]
    out = _Answers(captured_on=_day(0))
    project("W1087 Made-up Project")
    r = client.post("/api/v1/cca/submit", json={"title": "W1087 made-up policy amendment", "change_type": "policy_amendment",
                                                "description": "a made-up policy amendment"})
    assert r.status_code == 200, r.text[:300]
    out.keep("waiting_off", client.get(W))
    who = ["w1087-made-up-person", "w1087-made-up-newcomer"]
    sign_in = _m18_people(client, monkeypatch, tmp_path, who)
    h, new = sign_in(who[0]), sign_in(who[1])
    pids = [client.post(f"{A}/parties", headers=h, json={"kind": "person", "name": f"W1087 Madeup {n}", "read_on": _day(-1),
                                                         "read_from": "a made-up letter"}).json()["party"]["id"]
            for n in ("Supplier", "Customer")]
    aid = client.post(A, headers=h, json={"title": "W1087 Made-up Supply", "text": "W1087 made-up agreement: clause 3; clause 4.",
                                          "parties": [{"party_id": pids[0], "role": "supplier"},
                                                      {"party_id": pids[1], "role": "customer"}]}).json()["id"]
    for what, clause, due in (("pay the made-up price", "clause 4", _day(-3)), ("deliver the made-up goods", "clause 3", _day(10))):
        got = client.post(f"{A}/{aid}/obligations", headers=h, json={"owed_by": pids[0], "owed_to": pids[1], "what": what,
                                                                     "clause": clause, "due_on": due}).json()
    robot = client.post("/api/v1/assets", headers=h, json={
        "what": "W1087 made-up delivery robot", "kind": "robot", "owned_by": pids[0], "possessed_by": pids[0],
        "agreement_id": aid}).json()["id"]
    for fact, words, lapses in (("insurance", "the made-up insurance certificate", _day(5)),
                                ("maker_conformity", "the made-up declaration of conformity", _day(-2))):
        assert client.post(f"/api/v1/assets/{robot}/evidence", headers=h, json={
            "fact": fact, "evidence": words, "lapses_on": lapses}).status_code == 200
    project("W1087 Made-up Pilot", h)
    out.keep("waiting", client.get(W, headers=h))
    owed = next(o["id"] for o in got["obligations"] if o["what"].startswith("deliver"))
    assert client.post(f"{A}/{aid}/obligations/{owed}/confirm", headers=h, json={}).status_code == 200
    out.keep("waiting_after", client.get(W, headers=h))
    _torn(client, out, "waiting_store_unread", own("agreements.json"), W, h)
    out.keep("waiting_refused", client.get(W, params={"within_days": 999}, headers=h))
    out.keep("waiting_none", client.get(W, headers=new))
    _write("components/WaitingPanel.fixture.json", out)


def _people(monkeypatch, tmp_path, client, roles):
    """A made-up users store of these accounts ({name: role}), sign-in on by monkeypatch; the store and name -> headers."""
    from agentic_core.auth import core
    store = tmp_path / "users.json"
    monkeypatch.setattr(core, "_USER_STORE", store)
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    monkeypatch.setenv("AUTH_ENABLED", "true")
    store.write_text(json.dumps({n: {
        "user_id": f"{n}-id", "username": n, "role": role, "hashed_password": core._pwd_ctx.hash(PW),
        "password_source": "owner-set", "created_at": "2026-11-28T12:00:00Z", "api_keys": []}
        for n, role in roles.items()}), encoding="utf-8")

    def headers(n):
        t = client.post("/api/v1/auth/token", data={"username": n, "password": PW})
        assert t.status_code == 200, (n, t.text[:200])
        return {"Authorization": f"Bearer {t.json()['access_token']}"}
    return store, headers


def test_g168_capture_the_accounts_and_the_tester_roles(client, monkeypatch, tmp_path):
    _asked_for()
    from agentic_core import config, store_paths
    from agentic_core.auth import testers
    side, accounts, invite = _Answers(), _Answers(), _Answers()
    me_off = client.get("/api/v1/auth/me")
    owner, rev, ann = "w1672-owner", "w1672-reviewer", "w1672-ann"
    box = tmp_path / "sandbox"
    data = box / "data"
    data.mkdir(parents=True)
    store, headers = _people(monkeypatch, data, client, {owner: "admin", rev: "reviewer", ann: "user"})
    ho, hr, ha = headers(owner), headers(rev), headers(ann)
    side.keep("me_reviewer", client.get("/api/v1/auth/me", headers=hr))
    side.keep("me_admin", client.get("/api/v1/auth/me", headers=ho))
    F = "/api/v200/contribute/feedback"
    side.keep("feedback_kept", client.post(F, headers=hr, json={
        "text": "W1672 made up: the limit's date is hard to find", "page": "/law",
        "how_much": "a small thing"}))
    side.keep("feedback_refused", client.post(F, headers=hr, json={"text": "w" * 4001, "page": "/law"}))
    side.keep("me_off", me_off)
    _write("components/layout/Sidebar.reviewer.fixture.json", side)

    USERS, ROLES = "/api/v1/auth/users", "/api/v1/auth/tester-roles"
    accounts.keep("users_before", client.get(USERS, headers=ho))
    accounts.keep("users_refused", client.get(USERS, headers=ha))
    invite.keep("tester_roles", client.get(ROLES, headers=ho))
    accounts.keep("revoke", client.post(f"{USERS}/{rev}/revoke", headers=ho))
    accounts.keep("revoke_missing", client.post(f"{USERS}/w1672-gone/revoke", headers=ho))
    accounts.keep("users_after", client.get(USERS, headers=ho))
    for b in ({"name": "AI tester (Teacher)", "email": "ai-tester-teacher@example.com", "role": "reviewer",
               "tester_role": "teacher", "synthetic": True},
              {"name": "W1673 made-up law reviewer", "email": "w1673-made-up-law-reviewer@example.com", "role": "reviewer",
               "tester_role": "law-reviewer"}):
        r = client.post("/api/v1/auth/invite", headers=ho, json=b)
        assert r.status_code == 200, r.text[:300]
    accounts.keep("users_testers", client.get(USERS, headers=ho))
    _write("pages/Accounts.fixture.json", accounts)

    #  inside a made-up sandbox: its marker, both data roots and the users store in its own folder
    (box / testers.SANDBOX_MARKER).write_text(json.dumps({"kind": testers.SANDBOX_KIND, "synthetic": True, "pass": 0,
                                                          "torn_down": False}), encoding="utf-8")
    monkeypatch.setenv(testers.SANDBOX_VARIABLE, str(box))
    monkeypatch.setattr(config, "data_path", lambda *parts: data.joinpath(*parts))
    monkeypatch.setattr(store_paths, "DATA_DIR", data)
    assert testers.in_tester_sandbox(store)
    invite.keep("tester_roles_sandbox", client.get(ROLES, headers=ho))
    _write("components/InvitePanel.fixture.json", invite)


def test_g168_capture_what_is_withheld_from_whom(client, monkeypatch, tmp_path):
    _asked_for()
    from agentic_core.api import scholar_review as sr
    from agentic_core.horizon import consumption as cons, kernel, membrane
    from agentic_core.religious_domain import approval_pack as ap
    for mod, attr, name in ((sr, "_review_path", "scholar_review"), (sr, "_roster_path", "scholar_roster"),
                            (ap, "_store_path", "scholar_pack_decisions"), (cons, "_store", "consumption"),
                            (kernel, "_store", "intent")):
        monkeypatch.setattr(mod, attr, lambda name=name: tmp_path / f"{name}.json")
    #  the audit ledger is this process's own, in the test's data root (the first script ran in a process of its own)
    adm, sch, per, tst = (f"w1706-made-up-{k}" for k in ("admin", "scholar", "person", "tester"))
    _store, headers = _people(monkeypatch, tmp_path, client, {"admin": "admin", adm: "admin", sch: "user", per: "user", tst: "reviewer",
                                                       "anonymous": "user"})
    H = {"admin": headers(adm), "scholar": headers(sch), "person": headers(per), "tester": headers(tst)}
    out = _Answers()
    out.keep("roster_added", client.post("/api/v1/scholar-review/roster", headers=H["admin"], json={
        "scholar_id": sch, "name": "W1706 made-up scholar", "credential": "W1706 made-up credential"}))
    for i in (1, 2):
        sr.submit(f"w1706-made-up-tool:{i}", "w1706-made-up-surface", f"W1706 made up: a queued item's text {i}",
                  reference=f"w1706 {i}", served_by="person")
    assert membrane.observe_request("POST", "/api/v1/law/w1706-made-up", status=200, wall_ms=12.5)
    asked = client.post("/api/v1/horizon/observe", headers=H["person"], json={
        "raw_text": "W1706 made up: a request the person made", "source": "user", "surface": "api"}).json()["record"]["intent_id"]
    #  a second request of the person's own, whose run was attributed to nobody: listed for the administrator, not for them
    second = client.post("/api/v1/horizon/observe", headers=H["person"], json={
        "raw_text": "W1706 made up: a second request the person made", "source": "user", "surface": "api"}).json()["record"]["intent_id"]
    cons.save(cons.build(run_id="w1706-made-up-run-of-nobody", wall_ms=3.5, provenance={}, stores_read=[], whose_data=None,
                         intent_id=second))
    cons.save(cons.build(run_id="w1706-made-up-run", wall_ms=7.5, provenance={}, stores_read=["w1706-made-up-store"],
                         whose_data=per, intent_id=asked))
    Q, K = "/api/v1/scholar-review/queue", "/api/v1/scholar-review/pack"
    out.keep("status", client.get("/api/v1/scholar-review/status", headers=H["person"]))
    with monkeypatch.context() as mp:                   # as test_w1706_ reads the person's queue: sign-up open
        mp.setenv("SELF_SERVE_SIGNUP_ENABLED", "true")
        for k in ("person", "scholar", "admin"):
            out.keep(f"queue_{k}", client.get(Q, headers=H[k]))

    def paper(name, r):
        out.keep(name, r, content_type=r.headers["content-type"])
        if "body" not in out[name]:
            out[name]["text"] = r.text
    for k in ("person", "scholar", "admin", "tester"):
        out.keep(f"pack_{k}", client.get(K, headers=H[k]))
        paper(f"pack_md_{k}", client.get(f"{K}.md", headers=H[k]))
    out.keep("pack_signed_out", client.get(K))
    paper("pack_md_signed_out", client.get(f"{K}.md"))
    X = "/api/v1/horizon"
    for k in ("person", "admin"):
        out.keep(f"records_{k}", client.get(f"{X}/records?limit=100", headers=H[k]))
        out.keep(f"consumption_{k}", client.get(f"{X}/consumption?limit=100", headers=H[k]))
        out.keep(f"archive_{k}", client.get(f"{X}/archive", headers=H[k]))
    out.keep("intercepted", client.post("/api/v1/gaas/intercept", headers=H["admin"], json={"action_type": "w1706-made-up-action"}))
    for k in ("person", "admin"):
        out.keep(f"verify_{k}", client.get("/api/v1/gaas/ueg/verify", headers=H[k]))
        out.keep(f"events_{k}", client.get("/api/v1/gaas/ueg/events?limit=40", headers=H[k]))
    out.keep("proposals", client.get("/api/v1/projects/governance/proposals", headers=H["admin"]))
    out.keep("users", client.get("/api/v1/auth/users", headers=H["admin"]))
    _write("pages/Withheld.fixture.json", out)


def _pack(client, monkeypatch, tmp_path):
    """The sole-trader pack as it is on the Owner's own install (sign-in off, its switch as the tree has it), its store
    in the test's folder, on the machine's date fixed at 2026-11-28."""
    from agentic_core import config
    from agentic_core.api import sole_trader as st
    under = lambda *parts: (tmp_path / "pack").joinpath(*parts)  # noqa: E731
    monkeypatch.setattr(st, "data_path", under)
    monkeypatch.setattr(config, "data_path", under)
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    monkeypatch.delenv(st.SETTING, raising=False)
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.setattr(st, "_today", lambda: "2026-11-28")
    return lambda method, path, **kw: client.request(method, "/api/v1/sole-trader" + path, **kw)


def _confirm(call, line, category, note=""):
    return call("POST", "/ledger/confirm", json={"line_id": line["line_id"], "category": category, "note": note,
                                                 "amount_pence": line["amount_pence"], "date": line["date"]})


def _off(monkeypatch, tmp_path, client, call, path):
    """The pack asked for by a signed-in person while its switch is unset."""
    _store, headers = _people(monkeypatch, tmp_path, client, {"w1692-made-up-owner": "admin"})
    return call("GET", path, headers=headers("w1692-made-up-owner"))


def test_g168_capture_the_sole_traders_ledger(client, monkeypatch, tmp_path):
    _asked_for()
    call = _pack(client, monkeypatch, tmp_path)
    out = _Answers(_note="G168 - captured by scripts/round_tools/captures/g168_capture.py from the routes' own answers on made-up figures")
    rows = (("05/04/2026", "opening sale", "250.00"), ("07/04/2026", "client fee", "1200.00"), ("08/04/2026", "stationery", "-4.35"),
            ("09/04/2026", "train fare", "-0.29"), ("10/04/2026", "groceries", "-23.10"), ("11/04/2026", "move to savings", "-100.00"))
    out.keep("import", call("POST", "/ledger/import", json={
        "csv": "Date,Description,Amount\n" + "".join(f"{d},W1692 made-up {w},{a}\n" for d, w, a in rows)}))
    out.keep("import_refused", call("POST", "/ledger/import", json={"csv": "W1692,made-up,nothing\n1,2,3\n"}))
    lines = {ln["description"].replace("W1692 made-up ", ""): ln for ln in out.keep("ledger_waiting", call("GET", "/ledger"))["lines"]}
    out.keep("summary_waiting", call("GET", "/summary"))
    out.keep("confirm", _confirm(call, lines["client fee"], "income", "W1692 made-up: the invoice is in the Owner's own folder"))
    wrong = _confirm(call, lines["stationery"], "expense:travel").json()["entry"]["entry_id"]
    out.keep("ledger_wrong", call("GET", "/ledger"))
    out.keep("reverse", call("POST", "/ledger/reverse", json={"entry_id": wrong, "reason": "W1692 made-up: it is stationery, not travel"}))
    out.keep("confirm_refused", _confirm(call, lines["client fee"], "income"))
    for w, c in (("stationery", "expense:office-property"), ("train fare", "expense:travel"), ("groceries", "personal"),
                 ("move to savings", "transfer"), ("opening sale", "income")):
        assert _confirm(call, lines[w], c).status_code == 200, w
    out.keep("ledger_after", call("GET", "/ledger"))
    out.keep("summary_after", call("GET", "/summary"))
    out.keep("off", _off(monkeypatch, tmp_path, client, call, "/ledger"))
    _write("pages/SoleTrader.fixture.json", out)


def test_g168_capture_what_a_sole_trader_owes_and_when(client, monkeypatch, tmp_path):
    _asked_for()
    call = _pack(client, monkeypatch, tmp_path)
    out = _Answers(_note="G168 - captured by scripts/round_tools/captures/g168_capture.py from the routes' own answers on made-up "
                         "figures, on the machine's date fixed at 2026-11-28")
    out.keep("company_pack_empty", call("GET", "/company-pack"))
    out.keep("checklist_empty", call("GET", "/checklist"))
    rows = (("06/04/2025", "first sale", "1500.00", "income"), ("07/04/2025", "paper", "-12.00", "expense:office-property"),
            ("08/04/2025", "accountant", "-30.00", "expense:legal-financial"), ("09/04/2025", "train", "-5.50", "expense:travel"),
            ("10/04/2025", "course", "-20.00", "expense:training-courses"), ("11/04/2025", "later sale", "75.25", None))
    r = call("POST", "/ledger/import", json={
        "csv": "Date,Description,Amount\n" + "".join(f"{d},W1693 made-up {w},{a}\n" for d, w, a, _c in rows)})
    assert r.status_code == 200, r.text[:300]
    cats = {f"W1693 made-up {w}": c for _d, w, _a, c in rows}
    for ln in call("GET", "/ledger").json()["lines"]:
        if cats[ln["description"]]:
            assert _confirm(call, ln, cats[ln["description"]]).status_code == 200
    out.keep("ledger", call("GET", "/ledger"))
    out.keep("summary_2025_26", call("GET", "/summary", params={"tax_year": "2025-26"}))
    out.keep("calendar", call("GET", "/calendar"))
    out.keep("checklist", call("GET", "/checklist"))
    out.keep("company_pack", call("GET", "/company-pack"))
    out.keep("off", _off(monkeypatch, tmp_path, client, call, "/calendar"))
    _write("pages/SoleTraderDue.fixture.json", out)


def test_g168_capture_the_time_limits(client, monkeypatch, tmp_path):
    _asked_for()
    from agentic_core.legal import statute, time_limits as tl
    U = "/api/v1/law/time-limit"
    read = datetime.date(2026, 11, 20)
    monkeypatch.setattr(tl, "_today", lambda: read)

    def stood_in(words):
        async def provision(kind, year, number, section, version=None, part="section"):
            return {"parts": [{"text": f"W1119 made-up provision. {words}"}], "version_dated": version,
                    "address": statute.address(kind, year, number, section, part) + (f"/{version}" if version else "")}
        return provision

    async def not_reached(*_a, **_k):
        raise statute.PublisherRefused("the stand-in for the publisher answered nothing", 503)
    out = _Answers()
    out.keep("rules", client.get(U), url=U)
    dismissal = {"rule": "unfair_dismissal", "event_date": "2026-10-03", "nation": "England"}
    whole = stood_in(tl.period_for("unfair_dismissal", "2026-10-03")["words"])
    for name, ask, publisher, on in (
            ("computed", dismissal, whole, read), ("words_gone", dismissal, stood_in("None of the words."), read),
            ("refused", dismissal, not_reached, read),
            ("not_listed", {"rule": "not_listed", "event_date": "", "nation": "Scotland"}, not_reached, read),
            ("not_this_nation", {**dismissal, "nation": "Northern Ireland"}, not_reached, read),
            ("unsettled", {**dismissal, "event_date": "2026-08-31"},
             stood_in(tl.period_for("unfair_dismissal", "2026-08-31")["words"]), read),
            ("stale", dismissal, whole, read + datetime.timedelta(days=91))):
        monkeypatch.setattr(statute, "provision", publisher)
        monkeypatch.setattr(tl, "_today", lambda on=on: on)
        out.keep(name, client.post(U, json=ask), request=ask)
    _write("components/TimeLimitPanel.fixture.json", out)


class _Publisher:
    """The one HTTP client a reader opens, answered by the hand-made samples in the publishers' shapes."""
    answers = {}
    asked = []

    def __init__(self, *a, **k):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def get(self, url, **k):
        import httpx
        type(self).asked.append(str(url))
        for end, text in type(self).answers.items():
            if str(url).split("?")[0].endswith(end):
                return httpx.Response(200, text=text, request=httpx.Request("GET", str(url)))
        raise AssertionError(f"the stand-in was asked for something else: {url}")


def test_g168_capture_the_law_panels_sources(client, monkeypatch, tmp_path):
    _asked_for()
    from agentic_core.legal import guidance, judgment, reads
    kept = KEPT_TREE / "integration_tests/fixtures"
    monkeypatch.setattr(_Publisher, "answers", {
        "/content/employment-tribunals": (kept / "guidance_sample_w1807.json").read_text(encoding="utf-8"),
        "/uksc/2099/1/data.xml": (kept / "judgment_sample_w1807.xml").read_text(encoding="utf-8")})
    monkeypatch.setattr(guidance.httpx, "AsyncClient", _Publisher)
    monkeypatch.setattr(judgment.httpx, "AsyncClient", _Publisher)
    monkeypatch.setattr(reads, "_file", lambda: tmp_path / "law_reads" / "reads.jsonl")
    ask = {"guidance": "/employment-tribunals", "citation": "[2099] UKSC 1", "paragraph": "1", "to": "3",
           "not_a_row": "not-a-row", "search": "search"}
    out = _Answers(_about="the Law panels' answers, captured from the routes with the network replaced by the hand-made samples in "
                          "integration_tests/fixtures (G168's g168_capture.py)")
    G, J = "/api/v1/law/guidance", "/api/v1/law/judgment"
    out.keep("guidance", client.get(G + ask["guidance"]))
    out.keep("guidance_refused", client.get(f"{G}/{ask['not_a_row']}"))
    out.keep("judgment", client.get(f"{J}/{ask['citation']}", params={"paragraph": "1", "to": "3"}))
    out.keep("judgment_refused", client.get(f"{J}/{ask['search']}"))
    out["ask"] = ask
    _write("components/law/LawSources.fixture.json", out)


def _recitation_source(monkeypatch, reciter, words):
    """The recitation source answered at the HTTP client: a made-up token, one made-up reciter, timings for the words
    given and the words themselves. Its credentials are made up and set by monkeypatch; the token kept is its own. Nothing here is the
    source's: each word is a placeholder and each timing is counted, so the shapes are built by keyword, and the content
    scan (scripts/quran_content_scan.py), which looks for a SAVED answer's keys, finds none."""
    import httpx
    real = httpx.AsyncClient
    verse = {"now": words}

    def answer(req):
        path = req.url.path
        if req.method == "POST":
            return httpx.Response(200, json={"access_token": "g168-made-up", "expires_in": 3600})
        if path.endswith("/chapter_reciters") or "/resources/" in path:
            return httpx.Response(200, json={"reciters": [{"id": 7, "name": reciter}]})
        if "/chapter_recitations/" in path:
            stamps = [dict(verse_key="1:1", timestamp_from=0, timestamp_to=1000 * len(words),
                           segments=[[i, 1000 * (i - 1), 1000 * i] for i in range(1, len(words) + 1)])] if words else []
            return httpx.Response(200, json=dict(audio_file=dict(
                audio_url=f"https://audio.invalid/{reciter.split()[0].lower()}-made-up.mp3", format="mp3", timestamps=stamps)))
        if "/verses/by_key/" in path:
            return httpx.Response(200, json=dict(verse=dict(words=[
                dict(char_type_name="word", text_uthmani=w) for w in verse["now"]] + [dict(char_type_name="end", text_uthmani="1")])))
        raise AssertionError(f"the stand-in was asked for something else: {path}")
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: real(**{**kw, "transport": httpx.MockTransport(answer)}))
    for k in ("ID", "SECRET"):
        monkeypatch.setenv(f"QURAN_FOUNDATION_CLIENT_{k}", "g168-made-up")
    monkeypatch.setenv("QURAN_FOUNDATION_ENV", "prelive")
    return verse


def _verses(monkeypatch, table):
    """The verse source answered with placeholders: a verse not in the table could not be fetched."""
    from agentic_core.religious_domain import api as rd

    async def fetch(s, a):
        return table.get((s, a))
    monkeypatch.setattr(rd, "fetch_ayah_arabic", fetch)
    #  the source's own answers as its cache would hold them: one placeholder surah, and each verse of the table
    held = {"suwar_index": [{"number": 1, "name": "W1729 placeholder name one", "englishName": "Placeholder One",
                             "englishNameTranslation": "the first placeholder", "numberOfAyahs": 7, "revelationType": "Meccan"}],
            **{f"ayah_full_{s}_{a}_quran-uthmani": {"text": w, "surah": {"name": "W1729 placeholder name one"}, "juz": 1, "page": 1}
               for (s, a), w in table.items()}}
    monkeypatch.setattr(rd, "_cache_read", lambda name: {"fetched_at": "2026-11-29T09:00:00Z", "data": {"data": held[name]}}
                        if name in held else None)
    monkeypatch.setattr(rd, "_cache_write", lambda name, data: None)


def test_g168_capture_listening_beside_practice(client, monkeypatch, tmp_path):
    _asked_for()
    text = "placeholder1 words1 shared1 alpha1 beta1 gamma1"
    _verses(monkeypatch, {(1, 1): text})
    P, R = "/api/v1/qep/hifz/practice", "/api/v1/qep/recitation"
    out = _Answers()
    hidden = client.get(f"{P}/1/1")
    outage = client.get(f"{R}/audio/1?reciter_id=7&verse=1")          # before the made-up credentials are set
    source = _recitation_source(monkeypatch, "W1774 MADE-UP RECITER", text.split())
    out.keep("hidden_1_1", hidden)
    out.keep("reciters", client.get(f"{R}/reciters"))
    out.keep("audio_1_1_matched", client.get(f"{R}/audio/1?reciter_id=7&verse=1"))
    source["now"] = text.replace("beta1", "other1").split()
    out.keep("audio_1_1_differ", client.get(f"{R}/audio/1?reciter_id=7&verse=1"))
    out.keep("lessons_1_1", client.get("/api/v1/qep/lessons", params={"passage": hidden.json()["passage_id"]}))
    out.keep("reveal_1_1", client.get(f"{P}/1/1?reveal=true"))
    out["recall_ask"] = {"surah": 1, "ayah": 1, "recited_text": "placeholder1 words1"}
    out.keep("recall_1_1", client.post("/api/v1/qep/tajweed/analyse", json=out["recall_ask"]))
    out.keep("hidden_1_8", client.get(f"{P}/1/8"))
    out.keep("hidden_2_1", client.get(f"{P}/2/1"))
    out.keep("audio_outage", outage)
    for k in ("audio_1_1_matched", "audio_1_1_differ"):     # no tracked file holds a publisher's saved shape: the test makes its own
        out[k]["body"]["verses"] = []
    _write("components/HifzPractice.listen.fixture.json", out)


def test_g168_capture_the_opt_in_before_anything_is_kept(client, monkeypatch, tmp_path):
    _asked_for()
    _verses(monkeypatch, {(1, a): f"placeholder1 words1 verse{a} alpha{a} beta{a}" for a in range(1, 8)})
    from agentic_core.religious_domain import consent
    monkeypatch.setattr(consent, "_path", lambda name: tmp_path / name)
    from test_mvp_spine import _w1729_owner_record
    uid = "w1729learner"
    _store, headers = _people(monkeypatch, tmp_path, client, {uid: "user"})
    h = headers(uid)
    _w1729_owner_record("qep-optin-wording")
    _recitation_source(monkeypatch, "W1729 MADE-UP RECITER", [])
    Q = "/api/v1/qep"
    out = _Answers(uid=uid)
    out.keep("me", client.get("/api/v1/auth/me", headers=h))
    out.keep("suwar", client.get(f"{Q}/suwar", headers=h))
    out.keep("status", client.get(f"{Q}/status", headers=h))
    out.keep("translation_status", client.get(f"{Q}/translation/status", headers=h))
    before = out.keep("consent_before", client.get(f"{Q}/consent", headers=h))
    ask = {"uid": uid, "surah_number": 1, "ayaat_range": [2, 3]}
    out.keep("schedule_refused", client.post(f"{Q}/hifz/schedule", headers=h, json=ask))
    out["opt_in_ask"] = {"wording_hash": before["wording_hash"]}
    out.keep("opted_in", client.post(f"{Q}/consent/opt-in", headers=h, json=out["opt_in_ask"]))
    out.keep("scheduled", client.post(f"{Q}/hifz/schedule", headers=h, json=ask))
    out.keep("progress", client.get(f"{Q}/hifz/progress/{uid}", headers=h))
    out.keep("gamification", client.get(f"{Q}/gamification/{uid}", headers=h))
    out.keep("ayah_1_2", client.get(f"{Q}/ayah/1/2", headers=h))
    out.keep("reciters", client.get(f"{Q}/recitation/reciters", headers=h))
    out.keep("audio", client.get(f"{Q}/recitation/audio/1?reciter_id=7", headers=h))
    _write("components/QEPStudio.consent.fixture.json", out)
