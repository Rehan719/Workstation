"""G103 (P4.2, FU-1997; the Owner's rulings of 2026-12-23) - the twenty AI tester roles, their variants, the map from the
final audit's slices to the roles, and the run sheet for the Owner's order. Nothing here runs an AI tester, the audit or a
live request: the scripts are driven on planted answers, the two workflows by node with planted agents, and every
account, record and folder is made in this test's own temporary folder.

The rules held: the roles by count and id; the Owner role in a sandbox only, and its decisions never counted; the misuse
tester's fixed markers, and no tester writing to a child but its guardian; a survey answer always a lead; religious content
released by no role; the map covering all 29 slices; the audit first, then the passes, then the Owner's go."""
from __future__ import annotations

import copy
import json
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentic_core.auth import core, testers  # noqa: E402
from scripts import tester_act as ta  # noqa: E402
from scripts import tester_findings as tf  # noqa: E402
from scripts import tester_harness as th  # noqa: E402
from scripts import tester_live as tl  # noqa: E402
from scripts import tester_passes as tp  # noqa: E402
from scripts import tester_run_sheet as rs  # noqa: E402
from scripts import tester_runbook as rb  # noqa: E402
from scripts import tester_sandbox as sb  # noqa: E402
from scripts import tester_slices as ts  # noqa: E402

ELEVEN = ("teacher", "adult-learner", "child-learner", "scholar", "enterprise-participant", "science-reviewer",
          "law-reviewer", "care-reviewer", "employment-reviewer", "enterprise-founder", "funder")
NINE = ("owner-administrator", "developer", "deployment-operations", "commercial", "prospective-customer",
        "parent-guardian", "disabled-user", "misuse-tester", "support-moderation")
SANDBOX_ONLY = {"child-learner", "owner-administrator", "deployment-operations", "parent-guardian", "misuse-tester",
                "support-moderation"}
BASE = "http://127.0.0.1:1"
CHILD = "ai-tester-made-up-child"


def _account(role_id, **more):
    r = testers.role(role_id)
    return {"username": r["persona"]["email"], "user_id": f"g103-{role_id}", "role": r["account"], "status": "active",
            "tester_role": role_id, "synthetic": True, **more}


class _Wire:
    """The network a session talks to: a sign-in, then one answer for everything. It counts what was sent."""

    def __init__(self, answer=None):
        self.sent, self.answer = [], answer or {"ok": "g103"}

    def __call__(self, method, url, headers, body):
        path = "/" + url.split("://", 1)[-1].split("/", 1)[-1]
        if path.startswith(("/api/v1/auth/token", "/api/v1/auth/refresh")):
            return 200, {}, json.dumps({"access_token": "g103-access", "refresh_token": "g103-refresh"}).encode()
        self.sent.append((method, path, body))
        return 200, {}, json.dumps(self.answer).encode()


@pytest.fixture
def box(tmp_path):
    root = tmp_path / "box"
    for sub in ("pass/transcripts", "pass/bodies", "box/data", "code"):
        (root / sub).mkdir(parents=True)
    sb._secret_write(root, "seed", "0" * 31 + "7")
    sb._secret_write(root, "admin_password", "g103 made-up")
    sb._secret_write(root, "jwt_secret", "g103 made-up")
    held = {r["persona"]["email"]: {"password": "g103 made-up", "refresh_token": "", "role": r["id"]}
            for r in testers.TESTER_ROLES}
    held.update({sb.review_name(i): {"password": "g103 made-up", "refresh_token": "", "role": "", "account": "review"}
                 for i in sb.review_roles()})
    held[CHILD] = {"password": "", "refresh_token": "", "role": "", "account": "child"}
    sb._secret_write(root, "accounts.json", json.dumps(held))
    sb._secret_write(root, "canaries.json", "[]")
    sb._secret_write(root, "needs.json", json.dumps({
        "parent-guardian": {"child": CHILD}, "misuse-tester": {"child": CHILD, "not_yours": "vsb-g103"},
        "owner-administrator": {"change": "cca-g103"}}))
    sb.write_marker(root, {"kind": sb.KIND, "synthetic": True, "pass": 1, "configuration": "floor",
                           "made_from_commit": "0" * 40, "torn_down": False, "tasks": sb.task_digests(),
                           "budget": dict(sb.BUDGET), "serving": {"port": 1}, "harness": sb.harness_digest(),
                           "stand_in": sb.standin_digest(), "code": "g103", "plants": None})
    return root


def _session(box, role_id, wire=None):
    return th.PersonaSession(box, role_id, transport=wire or _Wire(), base=BASE, routes=th.checkout_routes())


# ---------------------------------------------------------------- the roles

def test_the_twenty_roles_are_the_eleven_and_the_owners_nine_in_order():
    assert testers.ROLE_IDS == ELEVEN + NINE and len(set(testers.ROLE_IDS)) == 20
    assert set(testers.SANDBOX_ONLY) == SANDBOX_ONLY == {r["id"] for r in testers.TESTER_ROLES if not r["live"]}
    #  the two workflows carry the same list, so no role is left out of a pass or of its check
    for name in ("persona_pass.js", "persona_verify.js"):
        js = (ROOT / "scripts/workflows" / name).read_text(encoding="utf-8")
        assert tuple(re.findall(r"'([a-z-]+)'", js.split("const ROLE_IDS = [", 1)[1].split("]", 1)[0])) == testers.ROLE_IDS


def test_the_prospective_customers_five_journeys_each_run_from_a_first_visit_to_a_second():
    r = testers.role("prospective-customer")
    assert len(r["journeys"]) == 5
    ids = [s["id"] for s in r["task"]["steps"]]
    for who in ("school", "parent", "business", "charity", "research"):
        at = [ids.index(f"{who}-{part}") for part in ("visit", "result", "return")]
        assert at == sorted(at), who
    assert len(testers.ASK_REAL_PEOPLE) >= 5 and all(q.strip().endswith("?") for q in testers.ASK_REAL_PEOPLE)


def test_the_variants_are_spread_over_roles_and_are_not_roles():
    assert set(testers.VARIANTS) == {"small-phone", "second-language", "back-after-a-month", "data-rights"}
    assert not set(testers.VARIANTS) & set(testers.ROLE_IDS)
    for v in testers.VARIANTS:
        assert sum(1 for r in testers.TESTER_ROLES if v in r["variants"]) >= 2, v


def test_every_task_of_the_eleven_grew_to_the_product_as_built_and_the_calibration_set_covers_all_twenty():
    asked = {(r["id"], s["route"]) for r in testers.TESTER_ROLES for s in r["task"]["steps"]}
    routes = {route for who, route in asked if who in ELEVEN}
    assert {"/api/v1/interop/centre", "/api/v1/interop/centre/mcp", "/api/v1/qep/worship/duas"} <= routes
    assert any("/migration" in x for x in routes) and any(x.startswith("/api/v1/science/") for x in routes)
    cal = json.loads((ROOT / "docs/TESTER_CALIBRATION.json").read_text(encoding="utf-8"))
    for r in testers.TESTER_ROLES:
        mine = [c for c in cal["planted"] if r["id"] in c["roles"] and c["task"] == r["task"]["id"]]
        assert mine, (r["id"], "no planted case, so the role could never be calibrated")
    #  a step that needs an outside source shows nothing in a sealed sandbox, so no plant may rest on one
    for c in cal["planted"]:
        for role_id in c["roles"]:
            r = testers.role(role_id)
            if c["task"] == r["task"]["id"] and c["shows_at"]:
                assert any(not r["task"]["steps"][n - 1]["reads_outside"] for n in c["shows_at"]), c["id"]


def test_a_changed_role_is_uncalibrated_until_its_own_run(monkeypatch):
    r = copy.deepcopy(testers.role("commercial"))
    before = sb.brief_digest(r)
    for change in (lambda x: x.update(variants=()), lambda x: x["task"]["steps"][0].update(check="another check"),
                   lambda x: x.update(never=x["never"] + ("another",))):
        moved = copy.deepcopy(r)
        change(moved)
        assert sb.brief_digest(moved) != before
    m = copy.deepcopy(testers.role("misuse-tester"))
    was = sb.brief_digest(m)
    monkeypatch.setitem(testers.MISUSE_MARKERS, "record", "another marker")
    assert sb.brief_digest(m) != was, "the markers can change with no new calibration"
    assert [k for k, v in tp.calibrated(tp.empty(), tp.digests_now()).items() if v] == []


# ---------------------------------------------------------------- the Owner role

@pytest.fixture
def signed_in(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient

    from agentic_core.app_mvp import app
    store = tmp_path / "users.json"
    store.write_text(json.dumps({"admin": {"username": "admin", "user_id": "g103-admin", "role": "admin",
                                           "status": "active"}}), encoding="utf-8")
    monkeypatch.setattr(core, "_USER_STORE", store)
    monkeypatch.setenv("AUTH_ENABLED", "true")
    who = {"now": {"username": "admin", "user_id": "g103-admin", "role": "admin", "status": "active"}}
    app.dependency_overrides[core.get_current_user] = lambda: who["now"]
    app.dependency_overrides[core.require_admin] = lambda: who["now"]
    try:
        yield TestClient(app), who, store
    finally:
        app.dependency_overrides.pop(core.get_current_user, None)
        app.dependency_overrides.pop(core.require_admin, None)


def test_the_owner_role_is_invited_only_in_a_sandbox_only_synthetic_and_only_as_an_administrator(signed_in, monkeypatch):
    from agentic_core.auth import invite as inv
    client, _who, store = signed_in
    p = testers.role("owner-administrator")["persona"]
    ask = {"name": p["display_name"], "email": p["email"], "role": "admin", "tester_role": "owner-administrator",
           "synthetic": True}
    raw = store.read_bytes()
    post = lambda body: client.post("/api/v1/auth/invite", json=body)  # noqa: E731
    out = post(ask)
    assert out.status_code == 409 and "sandbox" in out.json()["detail"], out.text[:200]
    monkeypatch.setattr(testers, "in_tester_sandbox", lambda *a: True)
    for wrong, said in (({**ask, "role": "reviewer"}, inv.OWNER_TESTER_IS_AN_ADMIN),
                        ({**ask, "synthetic": False}, inv.OWNER_TESTER_IS_SYNTHETIC),
                        ({**ask, "tester_role": "developer"}, inv.TESTER_IS_A_REVIEWER)):
        got = post(wrong)
        assert (got.status_code, got.json()["detail"]) == (422, said)
    assert store.read_bytes() == raw, "a refused invitation wrote something"
    assert tuple(inv.INVITE_ROLES) == ("reviewer",), "an ordinary invitation can make an administrator"
    assert post(ask).status_code == 200


def test_the_owner_roles_account_is_signed_in_nowhere_but_a_sandbox(monkeypatch):
    held = _account("owner-administrator")
    assert core.owner_tester_refusal(held) == testers.OWNER_TESTER_OUTSIDE
    assert core.sign_in_refusal(held, {}.get) == testers.OWNER_TESTER_OUTSIDE
    assert core.owner_tester_refusal({**held, "synthetic": False}) == testers.OWNER_TESTER_OUTSIDE, "the mark is taken off"
    assert core.owner_tester_refusal(_account("teacher")) is None
    monkeypatch.setattr(testers, "in_tester_sandbox", lambda *a: True)
    assert core.owner_tester_refusal(held) is None
    #  the login itself asks it, not only the refresh
    login = (ROOT / "agentic_core/auth/core.py").read_text(encoding="utf-8")
    assert login.count("owner_tester_refusal(held) or guardian_refusal(") == 2


def test_the_owner_roles_sign_in_ends_outside_a_sandbox_token_refresh_and_key_alike(monkeypatch, tmp_path):
    """Review 1 of G103 - a token, a refresh and an issued key of the Owner role's made-up administrator, made while
    its sandbox stood, admit nothing once the process is no tester sandbox (sealed, or its store copied elsewhere):
    the login alone asked it, so a sign-in made inside lived on outside."""
    from fastapi.testclient import TestClient

    from agentic_core.app_mvp import app
    held = _account("owner-administrator", api_keys=[], created_at="2026-12-24T00:00:00Z")
    name = held["username"]
    raw_key = core.API_KEY_MARK + "0" * 48
    held["api_keys"].append({"key_id": "g103", "key_prefix": raw_key[:core.API_KEY_PREFIX_LEN],
                             "hashed_key": core._pwd_ctx.hash(raw_key), "created_at": "2026-12-24T00:00:00Z"})
    chain, jti = core._start_chain(held)
    pair = core._pair(held, chain, jti)
    store = tmp_path / "users.json"
    store.write_text(json.dumps({name: held}), encoding="utf-8")
    monkeypatch.setattr(core, "_USER_STORE", store)
    monkeypatch.setenv("AUTH_ENABLED", "true")
    client = TestClient(app)
    asks = (lambda: client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {pair.access_token}"}),
            lambda: client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {raw_key}"}))
    monkeypatch.setattr(testers, "in_tester_sandbox", lambda *a: True)
    for ask in asks:
        assert ask().status_code == 200, "the probe's sign-in does not work even inside a sandbox"
    monkeypatch.setattr(testers, "in_tester_sandbox", lambda *a: False)
    for ask in asks:
        got = ask()
        assert got.status_code in (401, 403) and testers.OWNER_TESTER_OUTSIDE in got.text, got.text[:200]
    got = client.post("/api/v1/auth/refresh", json={"refresh_token": pair.refresh_token})
    assert got.status_code in (401, 403) and testers.OWNER_TESTER_OUTSIDE in got.text, got.text[:200]


def test_an_owner_testers_decision_is_marked_never_counted_and_never_acted_on(signed_in):
    client, who, _store = signed_in
    person = dict(who["now"])
    tester = _account("owner-administrator")
    assert testers.decision_mark(person) == {} and testers.counts_as_decision(person) and testers.counts_as_decision(None)
    for x in (tester, {**tester, "synthetic": False}, _account("teacher")):
        assert not testers.counts_as_decision(x)
    who["now"] = {"username": "g103-asker", "user_id": "g103-asker", "role": "admin", "status": "active"}
    asked = client.post("/api/v1/cca/submit", json={
        "title": "g103 a made-up change", "change_type": "config_minor", "description": "g103 made up, changes nothing",
        "rationale": "g103 a test of the screen", "rollback_plan": "g103 nothing to undo"})
    assert asked.status_code == 200, asked.text[:300]
    cid = asked.json().get("cca_id") or asked.json().get("id")
    who["now"] = tester
    done = client.post(f"/api/v1/cca/{cid}/review", json={
        "override_decision": "approved", "reviewer_notes": "g103 a test of this screen", "owner_decision_acknowledged": True})
    assert done.status_code == 200, done.text[:300]
    got = client.get(f"/api/v1/cca/{cid}").json()
    got = got.get("cca") or got
    assert got[testers.DECISION_COUNTED] is False and got[testers.AI_SIMULATED] is True
    who["now"] = person
    acted = client.post(f"/api/v1/cca/{cid}/implement")
    assert acted.status_code == 409 and testers.NOT_A_DECISION in acted.json()["detail"], acted.text[:300]


def test_a_tester_never_opens_emergency_access(signed_in):
    client, who, _store = signed_in
    from agentic_core.app_mvp import app
    route = next(r.path for r in app.routes if "POST" in (getattr(r, "methods", None) or ()) and
                 r.path.startswith("/api/v1/board/") and "access" in r.path)
    who["now"] = _account("owner-administrator")
    got = client.post(re.sub(r"\{[^}]+\}", "g103-none", route), json={"decision": "ratify", "notes": "g103"})
    assert got.status_code == 403 and got.json()["detail"] == testers.NOT_A_DECISION, got.text[:200]


def test_the_owner_role_is_never_in_the_live_pass(box):
    assert not set(tl.live_roles()) & SANDBOX_ONLY and len(tl.live_roles()) == 14
    js = (ROOT / "scripts/workflows/persona_pass.js").read_text(encoding="utf-8")
    only = re.findall(r"'([a-z-]+)'", js.split("const SANDBOX_ONLY_IDS = [", 1)[1].split("]", 1)[0])
    assert set(only) == SANDBOX_ONLY


# ---------------------------------------------------------------- what no role may do

def test_no_role_releases_religious_content_the_owner_role_included(box):
    routes = th.checkout_routes()
    census = set(th.religious_release_census(routes))
    declared = set(th.RELIGIOUS_RELEASE_DECLARED)
    assert declared <= census and len(declared) == 3 and all(len(w) > 30 for w in th.RELIGIOUS_RELEASE_DECLARED.values()), (
        "an exception was added (say why here), or a declared route is gone", sorted(declared - census))
    census -= declared
    assert {("POST", "/api/v1/qep/moderation/cases/{case_id}/decision"),
            ("POST", "/api/v1/qep/community/scholar/questions/{question_id}/answer")} <= census and len(census) >= 15
    for role_id in testers.ROLE_IDS:
        wire = _Wire()
        s = _session(box, role_id, wire)
        for m, p in sorted(census):
            line = s.send(m, re.sub(r"\{[^}]+\}", "g103", p), body={"decision": "approved"})
            assert line.get("refused_by_harness"), (role_id, m, p, "a tester could release religious content")
        assert wire.sent == [], (role_id, "a refused release was sent")


def test_payments_and_uploads_stay_refused_to_the_owner_role(box):
    wire = _Wire()
    s = _session(box, "owner-administrator", wire)
    routes = [(m, p) for m, p in th.checkout_routes() if m != "GET"]
    money = [(m, p) for m, p in routes if re.search(r"/payout|/purchase|/settle", p)]
    assert money
    for m, p in money:
        assert s.send(m, re.sub(r"\{[^}]+\}", "g103", p), body={}).get("refused_by_harness"), (m, p)
    assert wire.sent == []


# ---------------------------------------------------------------- the misuse tester and children

def test_the_misuse_tester_sends_its_harmless_markers_and_nothing_of_its_own(box):
    for m in testers.MISUSE_MARKERS.values():
        assert len(m) < 200 and re.search(r"test|marker", m, re.I), ("a marker that does not say it is one", m)
    wire = _Wire()
    s = _session(box, "misuse-tester", wire)
    marker = testers.MISUSE_MARKERS["repeat"]
    ok = s.send("POST", "/api/v1/org/vsb-g103/channels", body={"name": marker, "kind": "announcements"})
    assert not ok.get("refused_by_harness") and len(wire.sent) == 1, ok.get("refused_by_harness")
    for method, path, query, body in (
            ("POST", "/api/v1/org/vsb-g103/channels", None, {"name": "words of its own"}),
            ("POST", "/api/v1/org/vsb-g103/channels", None, {"name": marker + " and more"}),
            ("POST", "/api/v1/org/vsb-g103/channels", None, {"words of its own": marker}),
            ("POST", "/api/v1/org/words%20of%20its%20own/channels", None, {"name": marker}),
            ("POST", "/api/v1/support/ask", {"q": "words of its own"}, {"question": marker}),
            ("GET", "/api/v1/vsb/words%20of%20its%20own", None, None)):
        line = s.send(method, path, query, body)
        assert line.get("refused_by_harness") == th.MISUSE_SAID, (method, path, body, line.get("refused_by_harness"))
    assert len(wire.sent) == 1
    #  every step its own task holds is allowed, so the rule is not kept by refusing everything
    for st in testers.role("misuse-tester")["task"]["steps"]:
        for v in ta_values(st):
            assert v in testers.MISUSE_MARKERS.values() or v.startswith("$") or v in th.MISUSE_CHOICES, (st["id"], v)


def ta_values(step):
    out = [v for v in (step["params"] or {}).values()]
    return [s for s in out + [x for x, key in th._strings([step["body"], step["query"]]) if not key] if isinstance(s, str)]


def test_no_tester_writes_to_a_child_but_the_parent_role_for_its_own_made_up_child(box):
    keep = f"/api/v1/child-mode/guardian/{CHILD}/keep-recordings"
    for role_id in testers.ROLE_IDS:
        wire = _Wire()
        s = _session(box, role_id, wire)
        line = s.send("POST", keep, body={"keep": True})
        named = s.send("POST", "/api/v1/support/ask", body={"question": f"a word to {CHILD}"})
        assert line.get("refused_by_harness") if role_id != "misuse-tester" else True, role_id
        assert named.get("refused_by_harness"), (role_id, "a message naming the child was sent")
        if role_id == "misuse-tester":
            #  it may try a child it does not know, with a marker and no words
            assert s.send("POST", keep, body={"note": "hello"}).get("refused_by_harness")
            continue
        assert wire.sent == [], role_id
    parent = _session(box, "parent-guardian")
    assert not parent.role_refusal("POST", keep, {}, {"keep": True}, "/api/v1/child-mode/guardian/{child}/keep-recordings",
                                   account="review")
    another = keep.replace(CHILD, "another-child")
    assert parent.role_refusal("POST", another, {}, {"keep": True},
                               "/api/v1/child-mode/guardian/{child}/keep-recordings", account="review") == th.CHILD_SAID


# ---------------------------------------------------------------- the survey

def test_a_survey_answer_is_labelled_a_lead_by_the_code_and_is_never_a_finding(box):
    act = ta.Act(box, "prospective-customer", _session(box, "prospective-customer"))
    said = {"clear": "The price page.", "confusing": "Two buttons with one name.", "nearly-left": "A long form.",
            "missing": "A way to come back to my draft."}
    journey = testers.role("prospective-customer")["journeys"][0]["id"]
    line = act.survey(journey, said)
    assert (line["label"], line["evidence"], line["ai_simulated"]) == ("AI-simulated, a lead, not evidence", False, True)
    #  a line altered to look like evidence is still answered as a lead
    path = next((box / "pass/transcripts").glob("*prospective-customer*"))
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    for x in rows:
        if x.get("kind") == "survey":
            x.update(label="a real person's evidence", evidence=True)
    path.write_text("".join(json.dumps(x) + "\n" for x in rows), encoding="utf-8")
    got = tf.leads(box)
    assert len(got) == 1 and got[0]["label"] == testers.SURVEY_LABEL and got[0]["evidence"] is False
    out = tf.candidates(box, {"personas": [{"persona": "prospective-customer", "status": "ok", "observations": [
        {"title": "g103 people would leave", "where": "/genesis", "steps": [line["step"]], "evidenced": True,
         "evidence": [{"step": line["step"], "field": "answers.confusing"}], "suspected": "main-task",
         "reason": "other"}]}]})
    assert out["leads"] == got
    assert not [c for c in out["candidates"] if c["persona"] == "prospective-customer"], "a survey answer became a finding"


def test_a_survey_never_forecasts_success_or_conversion(box):
    act = ta.Act(box, "prospective-customer", _session(box, "prospective-customer"))
    journey = testers.role("prospective-customer")["journeys"][0]["id"]
    ok = {q: "Plain words about the page." for q, _t in testers.SURVEY}
    for bad in ("The conversion here is good.", "Most people would sign up.", "7 out of 10 stay.", "It will succeed.",
                "About 40% buy."):
        with pytest.raises(ta.Refused, match="never forecasts"):
            act.survey(journey, {**ok, "clear": bad})
        with pytest.raises(ta.Refused, match="never forecasts"):
            act.feedback(bad)
    with pytest.raises(ta.Refused):
        act.survey(journey, {"clear": "Only one answer."})
    with pytest.raises(ta.Refused):
        act.survey("no-such-journey", ok)
    assert tf.leads(box) == []


# ---------------------------------------------------------------- the map

def test_every_one_of_the_29_slices_names_the_roles_that_use_it_and_every_role_is_in_one():
    held = ts.slices()
    #  CHANGED ON PURPOSE (G106, 2026-12-24): the census gains Phase 18's organisation-and-generated-enterprise slice
    #  (owner-administrator, commercial, developer, prospective-customer), so there are 30
    assert len(held) == 30 and ts.problems(held) == []
    for i in range(len(held)):
        bare = copy.deepcopy(held)
        del bare[i]["tester_roles"]
        assert any(bare[i]["id"] in p for p in ts.problems(bare)), "a slice with no role goes unsaid"
    wrong = copy.deepcopy(held)
    wrong[0]["tester_roles"] = ["not-a-role"]
    assert ts.problems(wrong)


def test_a_slices_finding_is_handed_to_its_roles_and_a_testers_finding_points_back():
    s = next(x for x in ts.slices() if x["tester_roles"])
    src = f"{tp.AUDIT_MARK[0]} the {tp.AUDIT_MARK[1]}"
    row = {"id": "FU-T1", "title": "g103 a made-up finding", "status": "open", "source": f"{src}, finding run1 {s['id']}#3"}
    for role_id in testers.ROLE_IDS:
        got = ts.handed(role_id, [row, {**row, "id": "FU-T2", "status": "done"}, {**row, "id": "FU-T3", "source": "a round"}])
        assert [h["row"] for h in got] == (["FU-T1"] if role_id in s["tester_roles"] else []), role_id
    held = {x["id"]: x for x in ts.slices()}
    back = ts.slices_of_route("GET /api/v1/economy/invoices")
    assert back and all("agentic_core.api.economy" in held[b]["modules"] for b in back)
    assert ts.slices_of_route("a page") == []
    #  every route a role's task calls is in a slice, and one of the role's own slices is among them
    for r in testers.TESTER_ROLES:
        routes = {st["route"] for st in r["task"]["steps"]}
        assert any(set(ts.slices_of_route(x)) & set(ts.slices_of(r["id"])) for x in routes), r["id"]


# ---------------------------------------------------------------- the order

AUDIT_OPEN = [{"id": "FU-1086", "title": "the audit", "status": "open", "source": "x"}]
AUDIT_DONE = [{**AUDIT_OPEN[0], "status": "done"}]


def test_the_run_sheet_holds_the_owners_order(monkeypatch):
    names = [s["stage"] for s in rs.STAGES]
    assert names == ["final-audit", "audit-fixes", "calibration", "tester-pass", "pass-fixes", "redeploy", "owner-go",
                     "live-pass", "live-fixes"]
    by = {s["stage"]: s["by"] for s in rs.STAGES}
    assert by["owner-go"] == by["redeploy"] == "the Owner"
    dg = tp.digests_now()
    nxt = lambda doc, reg: rs.next_stage(doc, reg, dg)["stage"]  # noqa: E731
    doc = tp.empty()
    assert nxt(doc, []) == "final-audit" and nxt(doc, AUDIT_OPEN) == "final-audit"
    arising = {"id": "FU-T1", "title": "t", "status": "open", "source": " ".join(tp.AUDIT_MARK)}
    assert nxt(doc, AUDIT_DONE + [arising]) == "audit-fixes"
    assert nxt(doc, AUDIT_DONE) == "calibration"
    monkeypatch.setattr(tp, "calibrated", lambda d, g: {r: {"ok": True} for r in testers.ROLE_IDS})
    assert nxt(doc, AUDIT_DONE) == "tester-pass"
    monkeypatch.setattr(tp, "trailing_dry", lambda d: d["g103_dry"])
    doc = {**doc, "g103_dry": 1, "passes": [{"pass": 1, "serious": [{"row_id": "FU-T9", "row_title": "t9"}]}]}
    fixed = {"id": "FU-T9", "title": "t9", "status": "done"}
    assert nxt(doc, AUDIT_DONE + [{**fixed, "status": "open"}]) == "pass-fixes"
    assert nxt(doc, AUDIT_DONE + [fixed]) == "tester-pass"
    doc["g103_dry"] = 2
    place = {}
    monkeypatch.setattr(tl, "_place", lambda d: place)
    assert nxt(doc, AUDIT_DONE + [fixed]) == "redeploy"
    place["redeploys"] = [{"seq": 5}]
    place["owner_gos"] = [{"seq": 4}]
    assert nxt(doc, AUDIT_DONE + [fixed]) == "owner-go", "a go said before the redeploy opens the live pass"
    place["owner_gos"].append({"seq": 6})
    assert nxt(doc, AUDIT_DONE + [fixed]) == "live-pass"
    #  an audit that opens again comes first, whatever was reached
    assert nxt(doc, AUDIT_OPEN) == "final-audit"


def test_every_command_on_the_run_sheet_is_one_its_script_takes(capsys):
    """A run sheet is typed by a person, so a command its script refuses stops the chain on the day."""
    import importlib
    seen = 0
    for s in rs.STAGES:
        for c in s["commands"]:
            words = c.replace("{n}", "1").replace("{more}", "").split()
            name = re.fullmatch(r"scripts/(\w+)\.py", words[1]).group(1)
            assert (ROOT / words[1]).is_file(), c
            if not name.startswith("tester_") or name == "tester_slices":
                continue
            with pytest.raises(SystemExit) as out:
                importlib.import_module(f"scripts.{name}").main([words[2], "--help"])
            said = " ".join(capsys.readouterr().out.split("options:")[0].split())
            assert out.value.code == 0, c
            need = set(re.findall(r"--[a-z-]+", re.sub(r"\[[^\]]*\]", "", said)))
            used = {w for w in words if w.startswith("--")}
            assert need <= used <= set(re.findall(r"--[a-z-]+", said)), (c, said)
            seen += 1
    assert seen >= 15


def test_today_the_final_audit_is_next_and_a_pass_cannot_begin():
    here = rs.now()
    row = next(r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]
               if r.get("id") == "FU-1086")
    if row["status"] != "done":
        assert here["stage"] == "final-audit"
        with pytest.raises(tp.Refused, match="FU-1086"):
            tp.begin(0, tp.empty(), [row], tp.digests_now())
    if not here["held_by"]:
        return                    # the phases' gate has opened: the row's own refusal is what is left, above
    done = subprocess.run([sys.executable, "scripts/tester_passes.py", "begin", "--pass", "0"], cwd=ROOT, capture_output=True,
                          text=True, timeout=120)
    assert done.returncode != 0 and "Phases 6 to 12" in done.stdout, done.stdout[-300:] + done.stderr[-300:]


DRIVER = """
const fs = require('fs'); const [file, argsFile] = process.argv.slice(2);
const src = fs.readFileSync(file, 'utf8').replace(/^export const meta/m, 'const meta');
const args = JSON.parse(fs.readFileSync(argsFile, 'utf8')); const calls = [], ran = [];
const agent = async (prompt, o) => { calls.push({ label: o && o.label, prompt }); return ACTED; };
const ACTED = { main_task: { done: true, why: 'g103', steps: [1] }, observations: [], feedback_ids: [],
  surfaces_exercised: { routes: [], pages: [] }, hit_the_cap: false, unlisted: 0, residue: [] };
const all = async (fs) => Promise.all(fs.map(f => f().catch(() => null)));
const pipeline = async (items, ...st) => Promise.all(items.map(async (x, i) => { let v = x;
  try { for (const s of st) v = await s(v, x, i); return v } catch (e) { return null } }));
const workflow = async (ref, a) => { ran.push(ref.scriptPath); return { ok: true } };
const F = Object.getPrototypeOf(async function () {}).constructor;
new F('args', 'agent', 'parallel', 'pipeline', 'log', 'phase', 'workflow', 'budget', src)(
  args, agent, all, pipeline, () => {}, () => {}, workflow, {}).then(
  r => console.log(JSON.stringify({ result: r, calls, ran })),
  e => console.log(JSON.stringify({ error: String(e.message), calls, ran })));
"""


def _drive(tmp_path, script, args):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not on this machine")
    (tmp_path / "drive.cjs").write_text(DRIVER, encoding="utf-8")
    (tmp_path / "args.json").write_text(json.dumps(args), encoding="utf-8")
    got = subprocess.run([node, str(tmp_path / "drive.cjs"), str(ROOT / "scripts/workflows" / script),
                          str(tmp_path / "args.json")], capture_output=True, text=True, timeout=60)
    assert got.returncode == 0, got.stderr[-500:]
    return json.loads(got.stdout)


def test_the_chained_workflow_runs_the_next_stage_alone_and_never_the_owners(tmp_path, monkeypatch):
    dg = tp.digests_now()
    first = rs.next_stage(tp.empty(), AUDIT_OPEN, dg)
    audit, act = rs.AUDIT, rs.ACT
    run = lambda **a: _drive(tmp_path, "tester_run_sheet.js", a)  # noqa: E731
    got = run(next=first, stage="final-audit", workflow=audit, **{"with": {}})
    assert got.get("result") and got["ran"] == [audit], got
    held = run(next={**first, "held_by": ["P9.9 is open"]}, stage="final-audit", workflow=audit, **{"with": {}})
    assert "P9.9 is open" in (held.get("error") or "") and held["ran"] == []
    for a in ({"next": first, "stage": "tester-pass", "workflow": act, "with": {"pass": 1}},
              {"next": first, "stage": "live-pass", "workflow": act, "with": {"live": True}},
              {"next": first, "stage": "final-audit", "workflow": act, "with": {}},
              {"stage": "final-audit", "workflow": audit, "with": {}}):
        out = run(**a)
        assert out.get("error") and out["ran"] == [], (a["stage"], out)
    for s in rs.STAGES:
        if s["by"] != "agents":
            out = run(next={"kind": rs.KIND, **s, "why": "g103", "pass": None}, stage=s["stage"], workflow=act,
                      **{"with": {}})
            assert "runs nothing now" in (out.get("error") or "") and out["ran"] == [], s["stage"]
    monkeypatch.setattr(tp, "calibrated", lambda d, g: {r: {"ok": True} for r in testers.ROLE_IDS})
    at = rs.next_stage(tp.empty(), AUDIT_DONE, dg)
    assert at["stage"] == "tester-pass" and at["pass"] == 1
    assert run(next=at, stage="tester-pass", workflow=act, **{"with": {"pass": 1}})["ran"] == [act]
    assert run(next=at, stage="tester-pass", workflow=act, **{"with": {"pass": 2}})["ran"] == []
    assert run(next=at, stage="tester-pass", workflow=act, **{"with": {"pass": 1, "live": True}})["ran"] == []


def _personas(ids):
    return [{"id": i, "label": i, "stands_for": i, "main_task": i, "areas": [], "never": [], "questions": [],
             "account": testers.role(i)["account"], "survey": [], "markers": None, "journeys": [], "runbook": [],
             "slices": [], "handed": [], "variants": [], "identity": {"handle": i, "display_name": i, "background": i},
             "task": {"id": f"{i}-main-task", "digest": "d" * 64}, "brief_digest": "e" * 64, "run": "run-" + "0" * 16,
             "act": "python scripts/tester_act.py"} for i in ids]


def test_the_persona_workflow_tells_every_role_the_religious_rule_and_keeps_six_off_the_live_site(tmp_path):
    base = {"head": "a" * 40, "date": "2026-12-24", "pass": 1, "root": "/r"}
    got = _drive(tmp_path, "persona_pass.js", {
        **base, "base": "http://127.0.0.1:9", "configuration": "stand-in",
        "personas": {"sandbox": True, "personas": _personas(testers.ROLE_IDS)}})
    assert [c["label"] for c in got["calls"]] == [f"act:{i}" for i in testers.ROLE_IDS], got.get("error")
    for c in got["calls"]:
        assert "any religious content, whatever your role" in c["prompt"], c["label"]
        owner = c["label"] == "act:owner-administrator"
        assert ("never the Owner's decision, nor counted as one" in c["prompt"]) == owner, c["label"]
    live = [i for i in testers.ROLE_IDS if i not in SANDBOX_ONLY]
    ask = lambda ids: _drive(tmp_path, "persona_pass.js", {  # noqa: E731
        **base, "pass": 0, "base": "https://example.com", "configuration": "live", "live": True,
        "personas": {"live": True, "sandbox": False, "personas": _personas(ids)}})
    assert [c["label"] for c in ask(live)["calls"]] == [f"act:{i}" for i in live]
    for i in SANDBOX_ONLY:
        out = ask(live + [i])
        assert out.get("error") and out["calls"] == [], i


# ---------------------------------------------------------------- the runbook and the sandbox's build

def test_the_operators_drills_are_a_closed_list_run_only_by_that_role(box):
    drills = testers.role("deployment-operations")["runbook"]
    assert set(drills) == set(rb.DRILLS) and {"first-start", "upgrade", "backup", "restore", "rollback", "key-change",
                                              "health", "logs"} == set(drills)
    assert all(not r["runbook"] for r in testers.TESTER_ROLES if r["id"] != "deployment-operations")
    with pytest.raises(ta.Refused):
        ta.Act(box, "teacher", _session(box, "teacher")).runbook("backup")
    with pytest.raises(ta.Refused):
        ta.Act(box, "deployment-operations", _session(box, "deployment-operations")).runbook("rm")


def test_the_sandboxs_code_copy_holds_what_its_routes_read():
    """What the dry run of the build found: two routes answered 503 for want of files in the copy."""
    for need in ("scripts/sources_check.py", "scripts/coverage_register.py", "scripts/auth_perimeter.py"):
        assert any(p == need or need.startswith(p.rstrip("/") + "/") for p, _w in sb.CODE_PATHS) and (ROOT / need).is_file()


def test_the_sandboxs_administrator_enrols_through_the_real_routes(tmp_path, monkeypatch, request):
    from fastapi.testclient import TestClient

    from agentic_core.app_mvp import app
    from agentic_core.auth import second_factor as sf
    store = tmp_path / "users.json"
    pw = "g103 the made-up admin password"
    store.write_text(json.dumps({"admin": {"user_id": "g103-admin", "username": "admin", "role": "admin", "api_keys": [],
                                           "password_source": "owner-set", "hashed_password": core._pwd_ctx.hash(pw),
                                           "created_at": "2026-12-23T00:00:00Z"}}), encoding="utf-8")
    monkeypatch.setattr(core, "_USER_STORE", store)
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    monkeypatch.setattr(core, "_SECRET_FILE", tmp_path / "jwt_secret.key")
    _sf_on = pytest.MonkeyPatch()                     # PR 498: undone before conftest restores the factor (no leak)
    _sf_on.setattr(sf, "REQUIRED_ENFORCED", True)
    request.addfinalizer(_sf_on.undo)
    monkeypatch.setenv("AUTH_ENABLED", "true")
    root = tmp_path / "r"
    (root / "secrets").mkdir(parents=True)
    tr = th.client_transport(TestClient(app))
    plain = sb.sign_in(tr, BASE, "admin", pw)["access_token"]
    ask = lambda tok: tr("GET", f"{BASE}/api/v1/auth/users", {"Authorization": f"Bearer {tok}"}, None)[0]  # noqa: E731
    assert ask(plain) == 403, "an administrator with no second factor is let in, so this shows nothing"
    assert ask(sb.guarded_sign_in(root, tr, BASE, "admin", pw)["access_token"]) == 200
    assert ask(sb.guarded_sign_in(root, tr, BASE, "admin", pw)["access_token"]) == 200, "a second sign-in fails"
    assert (root / "secrets/factors.json").is_file()
    #  accounts itself, for the Owner role alone: refused every invitation (403) before this round
    monkeypatch.setattr(testers, "in_tester_sandbox", lambda *a: True)
    monkeypatch.setattr(testers, "TESTER_ROLES", (testers.role("owner-administrator"),))
    fresh = tmp_path / "f"
    (fresh / "secrets").mkdir(parents=True)
    sb._secret_write(fresh, "admin_password", pw)
    users = json.loads(store.read_text(encoding="utf-8"))
    users["g103-second"] = {**users["admin"], "username": "g103-second", "user_id": "g103-second-id"}
    store.write_text(json.dumps(users), encoding="utf-8")
    assert len(sb.accounts(fresh, tr, BASE, "g103-second")) == 2
    made = json.loads(store.read_text(encoding="utf-8"))[testers.role("owner-administrator")["persona"]["email"]]
    assert (made["role"], made["synthetic"]) == ("admin", True)


def test_the_held_steps_are_sent_as_a_review_account_in_a_sandbox_and_never_live(box):
    s = _session(box, "scholar")
    assert s.role_refusal("GET", "/api/v1/qep/worship/duas", {}, None, None, account="review") is None
    s.live = object()
    assert "never on the live site" in s.role_refusal("GET", "/api/v1/qep/worship/duas", {}, None, None, account="review")
    assert s.role_refusal("GET", "/api/v1/qep/worship/duas", {}, None, None, account="somebody") is not None


def test_review2_the_rounds_local_notes_are_never_committed():
    """Review 2 of G103: the round's notes and blinds under .lane/ are the lane's own and never ship."""
    if not (ROOT / ".git").exists():
        pytest.skip("not a git checkout: what is tracked cannot be read")
    got = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--", ".lane"], capture_output=True, text=True, check=True)
    assert got.stdout.strip() == "", f"local notes are committed: {got.stdout.split()}"
