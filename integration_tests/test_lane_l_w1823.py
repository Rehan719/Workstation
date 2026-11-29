"""LANE-L W1823 (P4.1, P4.2, P4.5) - the sign-in readiness pieces no round carried: the heartbeat driven with sign-in
on over an opted-in entity, an opted-out one and a record from before the flags; the four exceptions to release on the
platform's own review, each mapped to the check that holds it and driven to refuse; the invited stage driven with
sign-in on and self-serve off; and a CI job that builds the release image and boots it under the release machine's
memory cap.

Built in lane L (the Owner's local session) beside the cloud's rounds; the cloud moves this guard into the spine at
integration. Its own copy of the spine's `client` fixture is here, so this file runs alone:
    python -m pytest integration_tests/test_lane_l_w1823.py -q
Sign-in is on in this process only (monkeypatch), over a users store, a roster and the review stores of its own in
the test's folder. Every person is made up; no address but example.com's is used; nothing is sent.
"""
import asyncio
import importlib
import inspect
import json
import os
import pathlib
import re
import uuid

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("AI_DISABLE_LOCAL", "1")
ROOT = pathlib.Path(__file__).resolve().parents[1]


def _refuse_an_unisolated_run(env=os.environ):
    """As the spine's (W748): never against the repository's own data/."""
    real = os.path.normcase(os.path.realpath(ROOT / "data"))
    roots = [env.get("DATA_DIR") or "", env.get("WORKSTATION_DATA_DIR") or ""]
    if not all(roots) or any(os.path.normcase(os.path.realpath(r)) == real for r in roots):
        raise RuntimeError("DATA_DIR or WORKSTATION_DATA_DIR is not set, or names the repository's own data/: run this "
                           "file with integration_tests/conftest.py loaded.")


_refuse_an_unisolated_run()


@pytest.fixture(scope="module")
def client():
    """The spine's fixture (W748): the startup heartbeat loop is stopped, and none is left running."""
    from agentic_core.app_mvp import app
    with TestClient(app, raise_server_exceptions=True) as c:
        from agentic_core.organism import heartbeat as hb

        async def _stop():
            hb.heartbeat.stop()
            t = hb.heartbeat._task
            if t is not None and not t.done():
                t.cancel()
                await asyncio.wait({t})
        c.portal.call(_stop)
        yield c
        import gc
        alive = [id(o) for o in gc.get_objects() if type(o).__name__ == "OrganismHeartbeat"
                 and callable(getattr(getattr(o, "_task", None), "done", None)) and not o._task.done()]
        assert not alive, "a test started the heartbeat loop again and left it running"


def _accounts(client, monkeypatch, tmp_path, tag):
    """Sign-in on, over a users store of this test's own: two made-up founders, a made-up clinical reviewer and an
    administrator, each signed in."""
    import agentic_core.auth.core as ac
    monkeypatch.setattr(ac, "_USER_STORE", tmp_path / "w1823_users.json")
    monkeypatch.setattr(ac, "_ATTEMPTS", {})
    for k in ("SELF_SERVE_SIGNUP_ENABLED", "ADMIN_PASSWORD"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("AUTH_ENABLED", "true")
    names = {"own": f"w1823-own-{tag}", "two": f"w1823-two-{tag}", "cr": f"w1823-cr-{tag}", "adm": f"w1823-adm-{tag}"}
    roles = {"own": "user", "two": "user", "cr": "user", "adm": "admin"}
    pw = f"w1823 a made-up password {tag}"
    users = {}
    for k, n in names.items():
        users[n] = {"user_id": f"{n}-id", "username": n, "hashed_password": ac._pwd_ctx.hash(pw), "role": roles[k],
                    "created_at": "2026-11-29T00:00:00Z", "api_keys": []}
    ac._save_users(users)
    H = {}
    for k, n in names.items():
        t = client.post("/api/v1/auth/token", data={"username": n, "password": pw})
        assert t.status_code == 200, (k, t.status_code)
        H[k] = {"Authorization": "Bearer " + t.json()["access_token"]}
    return names, H


def _levers():
    from agentic_core.organism import heartbeat as hb
    return {k: getattr(hb.heartbeat, k) for k in sorted(vars(hb.heartbeat)) if k.startswith("auto_")}


# ── L2: the four exceptions, each to the check that holds it ─────────────────────────────────────────────────────────
#  The ruling's four (P4.2, 2026-10-12). Three are the disciplines' own words in review_options.PERSON
#  ("kept_by_the_ruling"); real money is no discipline's, and REAL_MONEY_ENABLED holds it. Each names the function that
#  holds it, and the route function that calls that check.
REAL_MONEY = "real money"
MAP = {
    "religious content: a named scholar approves model-written text": {
        "check": ("agentic_core.api.scholar_review", "published_body"),
        "called_by": ("agentic_core.api.religion", "_scholar_gated", "_sr.published_body("),
        "drive": "religion"},
    "a clinical score used in someone's direct care": {
        "check": ("agentic_core.api.care", "held_answer"),
        "called_by": ("agentic_core.api.care", "risk_assessment", "return held_answer("),
        "drive": "care"},
    "regulated advice, which stays a route": {
        "check": ("agentic_core.legal.boundaries", "route"),
        "called_by": ("agentic_core.api.law", "legal_research", "_bnd1167.route("),
        "drive": "law"},
    REAL_MONEY: {
        "check": ("agentic_core.api.v310.payments", "_mode"),
        "called_by": ("agentic_core.api.v310.payments", "create_checkout_session", 'if mode == "live_gated":'),
        "drive": "money"},
}
#  the own-case screen is the regulated-advice exception's second check, on the same route
OWN_CASE = (("agentic_core.legal.own_case", "own_case_route"), ("agentic_core.api.law", "legal_research", "_own874("))
OBS = {"resp_rate": "22", "spo2": "93", "oxygen": "air", "systolic_bp": "105", "pulse": "95", "temp": "37.0",
       "consciousness": "alert"}       # made-up observations (W1718's): NEWS2 6


def _resolve(module, name):
    fn = getattr(importlib.import_module(module), name, None)
    assert callable(fn), (module, name, "the check is not there")
    return fn


def test_w1823_the_beat_the_four_exceptions_and_the_invited_stage_are_driven_with_sign_in_on_and_the_image_boots_capped(
        client, monkeypatch, tmp_path):
    """W1823 (lane L). Held with sign-in on in this process only, made-up accounts over a store of the test's own:
    L1 THE BEAT over three entities of one made-up founder on a roster of the test's own: an opted-in one (the visit
       ran, names service:organism-heartbeat and both levers, and is booked to its recorded owner), an opted-out one
       (passed by, as its record says; W1715's L3 drives the founder's own switch, not repeated here) and a record
       from before the flags (its absent flags and life cycle read as on, and it is tended, booked to its owner);
       nothing refused for want of a person signed in, and no heartbeat lever moved;
    L2 THE FOUR EXCEPTIONS mapped to the check that holds each, the route calling it, each driven to refuse; the
       ruling's set read from the code, so a fifth with no check fails; each tool's tier named;
    L3 THE INVITED STAGE: signup 403, an ordinary account refused at /auth/register, an administrator invites a
       made-up person, who sets a password and signs in; /auth/config says Owner-curated;
    L4 THE CI JOB (static; it runs in CI): built from the Dockerfile, run with the dry run's memory, swap and floor
       flags and startup.sh's log rotation, polling /health and asking the dry run's routes and the Care tools; bounded;
       under no condition; named in docs/DEPLOYMENT.md."""
    from agentic_core.api import vsb as _vsb
    from agentic_core.economy import living_vsbs as lv
    from agentic_core.economy import metabolism as _metab
    tag = uuid.uuid4().hex[:6]
    N, H = _accounts(client, monkeypatch, tmp_path, tag)

    #  L1. THE BEAT, on a roster and a compliance history of the test's own
    monkeypatch.setattr(lv, "_STORE", tmp_path / "w1823_living_vsbs.json")
    monkeypatch.setattr(lv, "_HISTORY", tmp_path / "w1823_compliance_history.json")
    ein, eout, eold = f"vsb-w1823-in-{tag}", f"vsb-w1823-out-{tag}", f"vsb-w1823-old-{tag}"
    for v, nm in ((ein, "in"), (eout, "out"), (eold, "old")):
        _vsb._save_vsb({"vsb_id": v, "name": f"W1823 made-up {nm} {tag}", "owner_id": N["own"]})
    lv.register(ein, name=f"W1823 made-up in {tag}", owner=N["own"])
    lv.register(eout, name=f"W1823 made-up out {tag}", owner=N["own"])
    lv.set_tending(eout, False, by=N["own"])
    from agentic_core.config import store_lock
    with store_lock(lv._STORE):                     # a record from before the flags and the life cycle (FU-849)
        d = lv._load()
        d[eold] = {"vsb_id": eold, "name": f"W1823 made-up old {tag}", "entity_type": "waqf_ltd_hybrid",
                   "domain": "enterprise", "owner": N["own"], "registered_at": "2026-09-01T00:00:00Z",
                   "operating_cycles": 0, "last_operated": None, "status": "living"}
        lv._save(d)
    roster = lv._load()
    old_t, out_t = lv.tending(roster[eold]), lv.tending(roster[eout])
    assert old_t["flags"]["auto_economy"] is True and set(old_t["absent"]) == set(lv.TENDING_FLAGS), old_t
    assert lv.TENDING_ABSENT_MEANS in old_t["basis"] and lv.lifecycle(roster[eold])["operable"] is True
    assert lv.lifecycle(roster[eold])["recorded"] is False, "L1: the record from before the life cycle was given one"
    assert out_t["flags"]["auto_economy"] is False and "an entity with it off is not operated" in out_t["basis"]
    booked = []
    _init = _metab.EconomicMetabolism.__init__

    def _spy(self, vsb_id, entity_type="waqf_ltd_hybrid", owner=None):
        _init(self, vsb_id, entity_type, owner)
        booked.append((vsb_id, self.owner, self.owner_named))
    monkeypatch.setattr(_metab.EconomicMetabolism, "__init__", _spy)
    levers = _levers()
    #  three beats over three entities: with the opted-out one passed by, the third visits one of the other two again
    #  (a beat that took every entity would reach the opted-out one by the third)
    visits = [lv.operate_one(), lv.operate_one(), lv.operate_one()]
    assert _levers() == levers, ("L1: a heartbeat lever moved", levers, _levers())
    assert all(isinstance(v, dict) for v in visits), visits
    seen = [v.get("vsb_id") for v in visits]
    assert eout not in seen and set(seen) == {ein, eold}, (
        "L1: the beat did not visit the opted-in entity and the record from before the flags, or visited the opted-out "
        "one", [(v.get("vsb_id"), v.get("outcome"), v.get("held")) for v in visits])
    for v in visits:
        assert (v.get("outcome"), v.get("cycle_ran")) == ("ran", True), ("L1: a visit with sign-in on did not run",
                                                                         v.get("vsb_id"), v.get("outcome"),
                                                                         v.get("held"), v.get("note"))
        by = v.get("driven_by") or {}
        assert by == lv.driven_by("roster") and by.get("identity") == lv.SERVICE_IDENTITY == "service:organism-heartbeat"
        assert by.get("kind") == "service" and len(by.get("levers") or []) == 2 and all(
            "auto_economy" in x for x in by["levers"]), ("L1: the visit does not name its identity and both levers", by)
    assert sorted(b[0] for b in booked) == sorted(seen), ("L1: a cycle was built for another entity", booked)
    assert all(b[1] == N["own"] and b[2] == N["own"] for b in booked), (
        "L1: a cycle was booked to no owner, or to another, for want of a person signed in", booked)
    after = lv._load()
    for v in (ein, eold):
        assert after[v]["operating_cycles"] == seen.count(v) and after[v]["last_operated_by"] == "roster", (v, after[v])
    assert after[eout]["operating_cycles"] == 0 and after[eout].get("last_operated") is None, after[eout]
    assert "auto_economy" not in after[eold] and "lifecycle_state" not in after[eold], (
        "L1: tending the record from before the flags wrote flags onto it", sorted(after[eold]))
    monkeypatch.setattr(_metab.EconomicMetabolism, "__init__", _init)

    #  L2. THE FOUR EXCEPTIONS: the ruling's set as the code states it, each to its check, each driven to refuse
    from agentic_core.api import review_options as ro
    ruled = {p["kept_by_the_ruling"] for p in ro.PERSON.values() if p.get("kept_by_the_ruling")} | {REAL_MONEY}
    assert len(ruled) == 4 and set(MAP) == ruled, ("L2: an exception the code states has no check here, or the map holds "
                                                   "one the code does not state", sorted(ruled ^ set(MAP)))
    for what, m in MAP.items():
        _resolve(*m["check"])
        route_fn = _resolve(*m["called_by"][:2])
        assert m["called_by"][2] in inspect.getsource(route_fn), ("L2: the route does not call the check", what)
    _resolve(*OWN_CASE[0])
    assert OWN_CASE[1][2] in inspect.getsource(_resolve(*OWN_CASE[1][:2])), "L2: the own-case screen is not on the route"
    refused = {}

    #  religious content: a model-written text, withheld with no scholar, held for review with one, shown only once a
    #  scholar on the roster approves that exact text (English, made up)
    from agentic_core.api import religion as _rel
    from agentic_core.api import scholar_review as _sr
    monkeypatch.setattr(_sr, "_review_path", lambda: tmp_path / "w1823_scholar_review.json")
    monkeypatch.setattr(_sr, "_roster_path", lambda: tmp_path / "w1823_scholar_roster.json")
    composed = f"## Summary\nW1823 a made-up paragraph a stand-in model composed, in English only ({tag})."
    prov = {"served_by": "w1823-stand-in-model"}
    gate = lambda: _rel._scholar_gated("fatwa-research", composed, f"w1823 a made-up question {tag}", ("Summary",),  # noqa: E731
                                       prov)
    shown, _w, review, _note = gate()
    assert shown == "" and review["state"] == "withheld" and _sr.roster_is_empty(), ("L2: religious text shown with no "
                                                                                     "scholar", review)
    assert _sr.decide(review["content_key"], "w1823-not-a-scholar", True)["reason"] == "no_scholar_engaged"
    _sr.add_scholar("w1823-scholar", "A Made-up Scholar", "a made-up credential", added_by=N["adm"])
    assert _sr.decide(review["content_key"], "w1823-not-on-the-roster", True)["reason"] == "reviewer_not_on_roster"
    shown, _w, review, _note = gate()
    assert shown == "" and review["state"] == "in_review", ("L2: religious text shown before a scholar approved", review)
    refused["religious content: a named scholar approves model-written text"] = review["state"]
    assert _sr.decide(review["content_key"], "w1823-scholar", True, entered_by=N["adm"])["ok"] is True
    shown, _w, review, _note = gate()
    assert shown == composed and review["state"] == "approved", ("L2: an approved text is not shown: the gate holds "
                                                                 "everything, not what it should", review)

    #  a clinical score for someone's care: held (nothing of it shown), kept for a named reviewer once one is engaged;
    #  a score for training is shown
    from agentic_core.care import hold as _hold
    monkeypatch.setattr(_hold, "_roster_path", lambda: tmp_path / "w1823_care_reviewers.json")
    monkeypatch.setattr(_hold, "_holds_path", lambda: tmp_path / "w1823_care_holds.json")
    ask = lambda headers, **extra: client.post("/api/v1/care/risk-assess", headers=headers, json={  # noqa: E731
        "tool": "news2", "patient_data": OBS, "clinical_context": f"a made-up ward {tag}", **extra})
    for extra in ({}, {"purpose": "direct_care"}):
        r = ask(H["own"], **extra)
        assert r.status_code == 200 and r.json().get("held") is True and '"score"' not in r.text, (
            "L2: a clinical score for someone's care was shown", extra, r.status_code)
    _hold.engage(N["cr"], "a made-up clinical reviewer", added_by=N["adm"])
    r = ask(H["own"], purpose="direct_care", reviewer=N["cr"])
    j = r.json()
    assert r.status_code == 200 and (j.get("held"), j.get("kept"), j.get("reviewer")) == (True, True, N["cr"]), (
        "L2: the score was not held for the named reviewer", r.status_code, j.get("held"), j.get("kept"))
    assert '"score"' not in r.text, "L2: a held answer carries the score"
    refused["a clinical score used in someone's direct care"] = "held for " + j["reviewer"]
    r = ask(H["own"], purpose="training")
    assert r.status_code == 200 and "score" in r.json() and r.json().get("held") is not True, (
        "L2: a training score is not shown: the hold holds everything, not what it should", r.status_code)

    #  regulated advice: a question about the person's own case, and one on a regulated subject, each routed to people
    #  before anything composes; a general question is not routed
    law = lambda q: client.post("/api/v1/law/research", headers=H["own"], json={"question": q})  # noqa: E731
    for q, how in ((f"My employer dismissed me last week. Should I take them to a tribunal? ({tag})", "people"),
                   (f"What do the rules say about applying for a visa? ({tag})", "an authorised person")):
        r = law(q)
        j = r.json()
        assert r.status_code == 200 and j.get("method") == f"routed to {how} - not answered", (
            "L2: a Law question was answered, not routed", q, r.status_code, j.get("method"))
        assert j["ai_provenance"]["composed"] is False and j.get("routed_to_people"), j.get("ai_provenance")
    refused["regulated advice, which stays a route"] = "routed to people"
    r = law(f"What is a statutory instrument? ({tag})")
    assert r.status_code == 200 and "not answered" not in str(r.json().get("method")), (
        "L2: a general Law question was routed: the screen routes everything, not what it should", r.json().get("method"))

    #  real money: with a live key and the Stripe switch set in this process, real charges stay off in code; nothing
    #  reaches Stripe (its client is a stand-in that would say so)
    from agentic_core.api.v310 import payments as _pay
    from agentic_core.economy import owner_payments as _op
    reached = []
    monkeypatch.setattr(_pay, "_stripe", lambda: reached.append("stripe") or None)
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk" + "_live_" + "w1823" + "0" * 24)   # made up, built here
    monkeypatch.setenv("STRIPE_LIVE_ENABLED", "true")
    assert _op.REAL_MONEY_ENABLED is False and _pay._mode() == "live_gated", ("L2: real money is reachable", _pay._mode())
    r = client.post("/api/v310/payments/create-session", headers=H["adm"],
                    json={"item_id": f"w1823-made-up-{tag}", "amount_gbp": "1.00"})
    assert r.status_code == 403 and _pay.REAL_CHARGES_OFF in r.json().get("detail", ""), (r.status_code, r.text[:200])
    r = client.post("/api/v310/payments/payout", headers=H["adm"], params={"user_id": f"w1823-{tag}", "amount": 1})
    assert r.status_code == 200 and (r.json().get("status"), r.json().get("mode")) == ("simulated", "live_gated"), (
        "L2: a payout was more than simulated", r.status_code, r.text[:200])
    assert reached == [], "L2: Stripe was reached"
    refused[REAL_MONEY] = "live_gated"
    monkeypatch.delenv("STRIPE_SECRET_KEY")
    monkeypatch.delenv("STRIPE_LIVE_ENABLED")
    assert set(refused) == ruled, ("L2: an exception was not driven", sorted(ruled - set(refused)))

    #  each tool's tier (P4.2's other condition): every POST route that declares a tool states a tier
    from fastapi.routing import APIRoute
    from agentic_core.api import _review_tier as _rt
    from agentic_core.app_mvp import app
    tools = sorted({str((r.openapi_extra or {}).get(ro.TOOL_KEY)) for r in app.routes if isinstance(r, APIRoute)
                    and "POST" in (r.methods or set()) and (r.openapi_extra or {}).get(ro.TOOL_KEY)})
    #  the review cell is an administrator's (app_mvp mounts it behind require_admin)
    tiers = {t: client.get(f"/api/v1/review/tier/{t}", headers=H["adm"]).json().get("tier") for t in tools}
    assert tiers == {t: _rt.review_statement(t)["tier"] for t in tools}, "L2: the route's tier is not the statement's"
    assert len(tools) >= 10 and all(v in _rt.ORDER for v in tiers.values()), ("L2: a tool states no tier", tiers)
    for t in ("care_risk_assess", "law_researcher", "religion_fiqh"):
        assert t in tiers, ("L2: an exception's tool declares no tool name", t, sorted(tiers))

    #  L3. THE INVITED STAGE: sign-in on, self-serve off
    import agentic_core.auth.core as ac
    from agentic_core.auth import invite as inv
    assert ac.self_serve_signup_enabled() is False
    pw = f"w1823 a made-up member password {tag}"
    r = client.post("/api/v1/auth/signup", json={"username": f"w1823-self-{tag}", "password": pw})
    assert r.status_code == 403 and "Owner-curated" in r.json().get("detail", ""), ("L3: signup opened", r.status_code)
    r = client.post("/api/v1/auth/register", headers=H["own"],
                    json={"username": f"w1823-made-by-a-user-{tag}", "password": pw, "role": "user"})
    assert r.status_code == 403, ("L3: an ordinary account made an account", r.status_code)
    assert f"w1823-self-{tag}" not in ac._load_users() and f"w1823-made-by-a-user-{tag}" not in ac._load_users()
    conf = client.get("/api/v1/auth/config").json()
    assert conf == {"auth_enabled": True, "self_serve_signup_enabled": False,
                    "registration": "Owner-curated (admin creates accounts)"}, conf
    email = f"w1823-invitee-{tag}@example.com"
    made = client.post("/api/v1/auth/invite", headers=H["adm"],
                       json={"name": "A Made-up Invitee", "email": email, "role": inv.INVITE_ROLES[0]})
    assert made.status_code == 200, made.status_code
    body = made.json()
    assert (body["status"], body["username"], body["email_sent"]) == ("invited", email, False), (
        {k: v for k, v in body.items() if k != "link"})
    link = body["link"]
    assert link.startswith("/set-password#token="), "L3: the link is not the page's address with its token"
    tok = link[len("/set-password#token="):]
    assert client.post("/api/v1/auth/token", data={"username": email, "password": pw}).status_code == 401
    assert client.post("/api/v1/auth/set-password",
                       json={"token": tok, "password": pw, "password_again": pw}).status_code == 200
    got = client.post("/api/v1/auth/token", data={"username": email, "password": pw})
    assert got.status_code == 200, ("L3: the invited person cannot sign in", got.status_code)
    me = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer " + got.json()["access_token"]})
    assert me.status_code == 200 and me.json().get("username") == email, me.status_code
    assert client.post("/api/v1/auth/set-password",
                       json={"token": tok, "password": pw, "password_again": pw}).status_code != 200, (
        "L3: the link worked twice")

    #  L4. THE CI JOB, as GitHub reads it
    import yaml
    spine = yaml.safe_load((ROOT / ".github" / "workflows" / "spine.yml").read_text(encoding="utf-8"))
    job = spine["jobs"].get("release-image")
    assert job, "L4: no job builds the release image"
    assert "if" not in job and not job.get("continue-on-error"), "L4: the job runs under a condition or is advisory"
    assert type(job.get("timeout-minutes")) is int and 0 < job["timeout-minutes"] <= 30, job.get("timeout-minutes")
    runs = [str(s.get("run") or "") for s in job["steps"]]
    flat = lambda s: " ".join(s.split())  # noqa: E731
    build = [flat(x) for x in runs if "docker build" in x]
    assert build == ["docker build --tag workstation:ci ."], ("L4: the image is not built from the Dockerfile", build)
    run = [flat(x) for x in runs if "docker run" in x]
    assert len(run) == 1, run
    opts = lambda text, flag: re.findall(rf"{flag}[= ](\S+)", text)  # noqa: E731
    drill = flat((ROOT / "deploy" / "drill.sh").read_text(encoding="utf-8"))
    d_run = re.search(r"docker run -d --name \$N .*?\"\$1\"", drill)
    assert d_run, "L4: the dry run's run line could not be read"
    d_run = d_run.group(0)
    for flag in ("--memory", "--memory-swap"):
        assert opts(run[0], flag) == opts(d_run, flag) == ["1g"], ("L4: the job's cap is not the dry run's", flag,
                                                                   opts(run[0], flag), opts(d_run, flag))
    assert "-e AI_DISABLE_LOCAL=1" in run[0] and "-e AI_DISABLE_LOCAL=1" in d_run, "L4: the floor flag differs"
    startup = (ROOT / "deploy" / "gcp" / "startup.sh").read_text(encoding="utf-8")
    plat = [flat(m) for m in re.findall(r"with_ai docker run --name=workstation .*?\n\s*\"\$(?:1|image)\"", startup,
                                        re.S)]
    assert len(plat) == 2, ("L4: startup.sh's two platform run lines could not be read", len(plat))
    for line in plat:
        assert opts(line, "--log-opt") == opts(run[0], "--log-opt") == opts(d_run, "--log-opt"), (
            "L4: the job's log rotation is not startup.sh's and the dry run's", opts(line, "--log-opt"),
            opts(run[0], "--log-opt"))
    assert any("/health" in x and "curl" in x and "seq 1 60" in x for x in runs), "L4: /health is not polled, bounded"
    guide = (ROOT / "docs" / "DEPLOYMENT.md").read_text(encoding="utf-8")
    dry = guide.split("\n## The dry run (P4.5), measured on 2026-11-20 (W1128)\n", 1)[1].split("\n## ", 1)[0]
    asked_line = next(ln for ln in dry.split("\n- ") if ln.startswith("Asked:")).split("\n\n", 1)[0]
    asked = [p for p in re.findall(r"`(/[^`]*)`", flat(asked_line)) if p != "/"]
    assert len(asked) == 5, ("L4: the dry run's five routes could not be read", asked)
    asks = next((x for x in runs if "for path in" in x), "")
    in_job = re.search(r"for path in ([^;]+);", asks)
    assert in_job and in_job.group(1).split() == asked + ["/api/v1/care/tools"], (
        "L4: the job does not ask the dry run's five routes and the Care tools", in_job and in_job.group(1))
    assert "W1823" in dry and "`release-image`" in dry, "L4: docs/DEPLOYMENT.md does not name the job"
