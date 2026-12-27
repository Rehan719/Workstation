"""G47 (merged round "The guardian and the child": W1920 (P6.10 clause 2), FU-2838 (P6.19 clause 1) and W1903 (P6.2
clauses 4 and 6); rows FU-2830, FU-2838 and FU-2822's clauses 4 and 6). One guard per absorbed item (test_w1920_,
test_fu2838_, test_w1903_) and the round's own (test_g47_). Sign-in on in this process only (monkeypatch), made-up
accounts and made-up children only, every store in each test's own folder. Nothing connects outward, no switch is set
outside monkeypatch, nothing is approved, released or deleted."""
from __future__ import annotations

import ast
import datetime as dt
import json
import pathlib
import re
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import _g47_child_signs_in, _w1950_stores, client  # noqa: E402,F401

EXTERNAL = "AI_ALLOW_" + "EXTERNAL"
FIVE = ("AUTH_ENABLED", "SELF_SERVE_SIGNUP", EXTERNAL, "REAL_MONEY_ENABLED", "SOLE_TRADER_PACK_ENABLED")
H = "/api/v1/child-mode"
CODE = "/api/v1/auth/child-code"


# ── the made-up people: two guardians (adult review accounts), a child of each, a plain user, the administrator ──────
def _family(client, monkeypatch, tmp_path):
    from agentic_core.auth import core, review_accounts as ra
    if not core._AUTH_DEPS_OK:
        pytest.skip("auth crypto deps not installed")
    tag = uuid.uuid4().hex[:6]
    pw, N = _w1950_stores(client, monkeypatch, tmp_path, tag)
    data = tmp_path / "g47-data"
    data.mkdir()
    monkeypatch.setenv("DATA_DIR", str(data))
    monkeypatch.setenv("WORKSTATION_DATA_DIR", str(data))
    monkeypatch.setattr(ra, "log_path", lambda: tmp_path / "g47_review_log.jsonl")
    monkeypatch.setattr(ra, "uses_path", lambda: tmp_path / "g47_review_uses.json")

    def made(name, **kw):
        acct, why = ra.make(name, hashed=core._pwd_ctx.hash(pw), **kw)
        assert why is None and acct, (name, why)
        return acct
    g1 = made(f"g47-g1-{tag}", mode=ra.ADULT)
    g2 = made(f"g47-g2-{tag}", mode=ra.ADULT)
    c1 = made(f"g47-c1-{tag}", mode=ra.CHILD, guardian=g1["username"])
    c2 = made(f"g47-c2-{tag}", mode=ra.CHILD, guardian=g2["username"])
    N.update(g1=g1["username"], g2=g2["username"], c1=c1["username"], c2=c2["username"])
    hd = {}
    for k in ("adm", "user", "g1", "g2"):
        t = client.post("/api/v1/auth/token", data={"username": N[k], "password": pw})
        assert t.status_code == 200, (k, t.text[:200])
        hd[k] = {"Authorization": f"Bearer {t.json()['access_token']}"}
    return pw, N, hd, {"g1": g1, "g2": g2, "c1": c1, "c2": c2}


def _bearer(r):
    assert r.status_code == 200 and "access_token" in r.json(), (r.status_code, r.text[:300])
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _plant_sitting(ca, child_id, minutes_ago_start, minutes_ago_last, day=None):
    """A sitting of the child's planted in its facts store, as start_sitting writes one (the clock moved back)."""
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    iso = lambda m: (now - dt.timedelta(minutes=m)).isoformat().replace("+00:00", "Z")  # noqa: E731
    d = json.loads(ca.facts_path().read_text(encoding="utf-8"))
    chain = f"g47-planted-{uuid.uuid4().hex[:6]}"
    d[child_id]["sittings"][chain] = {"start": iso(minutes_ago_start), "last": iso(minutes_ago_last), "via": "code",
                                      "day": day or now.date().isoformat()}
    ca.facts_path().write_text(json.dumps(d), encoding="utf-8")
    return chain


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  FU-2838 (P6.19 clause 1) - A CHILD SIGNS IN ONLY THROUGH ITS GUARDIAN
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_fu2838_a_child_signs_in_only_through_its_guardians_device_session_or_its_one_time_code(client, monkeypatch,
                                                                                               tmp_path):
    """S1 no password of its own: the command makes a child with none, the password route refuses a child account
    even with a password planted on it, and an issued key of a child's is refused; S2 a code is issued only by that
    child's own guardian (another guardian, a plain user, the administrator and the child itself are refused), is
    single-use, short-lived (a code past its time is refused), bound to that child (the token it gives is the child's;
    a code bound to another child's id is refused), kept only as its digest, and rate-limited (issuing past
    CODES_PER_HOUR refused; failed uses counted per address); S3 the guardian's device session hands the device to its
    own child, never with a key; S4 a child's token whose chain is not a sitting started by those paths is refused;
    S5 with sign-in off there is no child sign-in (404)."""
    from agentic_core.auth import child_accounts as ca, core, review_accounts as ra
    pw, N, hd, A = _family(client, monkeypatch, tmp_path)
    users = core._load_users()

    #  S1 - no password of its own
    assert users[N["c1"]]["hashed_password"] is None and users[N["c1"]]["password_source"] == ra.CHILD_NO_PASSWORD
    r = client.post("/api/v1/auth/token", data={"username": N["c1"], "password": pw})
    assert r.status_code == 401, r.text[:200]
    users[N["c1"]]["hashed_password"] = core._pwd_ctx.hash(pw)          # planted: a password the command never sets
    core._save_users(users)
    r = client.post("/api/v1/auth/token", data={"username": N["c1"], "password": pw})
    assert (r.status_code, r.json()["detail"]) == (403, core.CHILD_SIGNS_IN_SAID), r.text[:200]
    users[N["c1"]]["hashed_password"] = None
    key = f"{core.API_KEY_MARK}{uuid.uuid4().hex}{uuid.uuid4().hex[:16]}"
    users[N["c1"]]["api_keys"] = [{"key_id": "g47k", "key_prefix": key[:core.API_KEY_PREFIX_LEN],
                                   "hashed_key": core._pwd_ctx.hash(key), "created_at": "2026-12-15T09:00:00Z"}]
    core._save_users(users)
    r = client.get(f"{H}/home", headers={"Authorization": f"Bearer {key}"})
    assert (r.status_code, r.json()["detail"]) == (403, core.CHILD_SIGNS_IN_SAID), r.text[:200]
    from agentic_core.auth import set_password as spw
    monkeypatch.setattr(spw, "_account", lambda store, name: (core._load_users(), core._load_users()[name], None))
    monkeypatch.setattr("getpass.getpass", lambda prompt="": pw)
    assert spw.main([N["c1"]]) == 1 and core._load_users()[N["c1"]]["hashed_password"] is None

    #  S2 - the code: issued only by the child's own guardian
    for who in ("g2", "user", "adm"):
        r = client.post(f"{H}/guardian/{N['c1']}/code", headers=hd[who])
        assert r.status_code == 403 and "code" not in r.json(), (who, r.text[:200])
    issued = client.post(f"{H}/guardian/{N['c1']}/code", headers=hd["g1"])
    assert issued.status_code == 200, issued.text[:300]
    code = issued.json()["code"]
    assert len(code) == ca.CODE_LENGTH and issued.json()["minutes"] == ca.CODE_MINUTES <= 15
    held = ca.codes_path().read_text(encoding="utf-8")
    assert code not in held and ca._digest(code) in held                 # kept only as its digest
    child = _bearer(client.post(CODE, json={"code": code.lower()}))     # typed in any case
    me = client.get("/api/v1/auth/me", headers=child).json()
    assert me["username"] == N["c1"] and me["review_account"]["mode"] == "child", me
    assert client.get(f"{H}/home", headers=child).status_code == 200
    r = client.post(CODE, json={"code": code})                          # single-use
    assert (r.status_code, r.json()["detail"]) == (403, ca.CODE_REFUSED), r.text[:200]
    #     the child cannot issue a code for itself
    assert client.post(f"{H}/guardian/{N['c1']}/code", headers=child).status_code == 403
    #     short-lived: a code past its time is refused
    code = client.post(f"{H}/guardian/{N['c1']}/code", headers=hd["g1"]).json()["code"]
    d = json.loads(ca.codes_path().read_text(encoding="utf-8"))
    d["codes"][ca._digest(code)]["exp"] = 1.0
    ca.codes_path().write_text(json.dumps(d), encoding="utf-8")
    assert client.post(CODE, json={"code": code}).status_code == 403
    #     bound: a code whose record names another child's id (a planted swap) is refused, and so is the swapped name
    code = client.post(f"{H}/guardian/{N['c1']}/code", headers=hd["g1"]).json()["code"]
    d = json.loads(ca.codes_path().read_text(encoding="utf-8"))
    d["codes"][ca._digest(code)]["child_id"] = A["c2"]["user_id"]
    ca.codes_path().write_text(json.dumps(d), encoding="utf-8")
    assert client.post(CODE, json={"code": code}).status_code == 403
    code = client.post(f"{H}/guardian/{N['c1']}/code", headers=hd["g1"]).json()["code"]
    d = json.loads(ca.codes_path().read_text(encoding="utf-8"))
    d["codes"][ca._digest(code)].update(child=N["c2"], child_id=A["c2"]["user_id"])
    ca.codes_path().write_text(json.dumps(d), encoding="utf-8")
    assert client.post(CODE, json={"code": code}).status_code == 403    # issued by g1, and c2 is g2's child
    #     rate-limited: the guardian has issued CODES_PER_HOUR in this hour; one more is refused
    r = client.post(f"{H}/guardian/{N['c1']}/code", headers=hd["g1"])
    assert r.status_code == 200, r.text[:200]
    r = client.post(f"{H}/guardian/{N['c1']}/code", headers=hd["g1"])
    assert r.status_code == 403 and "code" not in r.json() and "most allowed" in r.json()["detail"], r.text[:200]
    #     failed uses counted per address
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    for _ in range(core.CHILD_CODE_FAILS_PER_ADDRESS):
        assert client.post(CODE, json={"code": "A" * ca.CODE_LENGTH}).status_code == 403
    r = client.post(CODE, json={"code": "B" * ca.CODE_LENGTH})
    assert r.status_code == 429 and "Retry-After" in r.headers, r.text[:200]
    monkeypatch.setattr(core, "_ATTEMPTS", {})

    #  S3 - the guardian's device session
    for who in ("g2", "user", "adm"):
        assert client.post(f"{H}/guardian/{N['c1']}/hand-over", headers=hd[who]).status_code == 403, who
    gkey = f"{core.API_KEY_MARK}{uuid.uuid4().hex}{uuid.uuid4().hex[:16]}"
    users = core._load_users()
    users[N["g1"]]["api_keys"] = [{"key_id": "g47g", "key_prefix": gkey[:core.API_KEY_PREFIX_LEN],
                                   "hashed_key": core._pwd_ctx.hash(gkey), "created_at": "2026-12-15T09:00:00Z"}]
    core._save_users(users)
    r = client.post(f"{H}/guardian/{N['c1']}/hand-over", headers={"Authorization": f"Bearer {gkey}"})
    assert (r.status_code, r.json()["detail"]) == (403, ca.DEVICE_SESSION_ONLY), r.text[:200]
    #     review 1: nor a code with the guardian's key (a key refused at the hand-over minted a code and signed in as
    #     the child with it); the hour's count cleared first, so only the key can refuse it
    d = json.loads(ca.codes_path().read_text(encoding="utf-8"))
    d["issued"] = {}
    ca.codes_path().write_text(json.dumps(d), encoding="utf-8")
    r = client.post(f"{H}/guardian/{N['c1']}/code", headers={"Authorization": f"Bearer {gkey}"})
    assert (r.status_code, r.json()["detail"]) == (403, ca.CODE_SESSION_ONLY) and "code" not in r.json(), r.text[:200]
    r = client.post(f"{H}/guardian/{N['c1']}/hand-over", headers=hd["g1"])
    child2 = _bearer(r)
    assert "said" in r.json() and client.get("/api/v1/auth/me", headers=child2).json()["username"] == N["c1"]
    vias = sorted(s["via"] for s in json.loads(ca.facts_path().read_text(encoding="utf-8"))[A["c1"]["user_id"]][
        "sittings"].values())
    assert vias == ["code", "device"], vias

    #  S4 - a child's token not begun as a sitting is refused at every request
    with core._users_mutation():
        users = core._load_users_strict()
        chain, jti = core._start_chain(users[N["c1"]])
        core._save_users(users)
    stray = {"Authorization": f"Bearer {core._pair(users[N['c1']], chain, jti).access_token}"}
    for path in (f"{H}/home", "/api/v1/auth/me"):
        r = client.get(path, headers=stray)
        assert (r.status_code, r.json()["detail"]) == (401, ca.NOT_A_SITTING), (path, r.text[:200])

    #  S5 - sign-in off: no child sign-in
    with monkeypatch.context() as m:
        m.setenv("AUTH_ENABLED", "false")
        assert client.post(CODE, json={"code": "A" * ca.CODE_LENGTH}).status_code == 404
        assert client.post(f"{H}/guardian/{N['c1']}/code").status_code == 404


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1920 (P6.10 clause 2) - THE GUARDIAN'S VIEW, LIMITS, THEME AND DIGEST, HELD (H17)
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_w1920_the_guardian_sees_only_its_own_childs_facts_sets_limits_and_theme_and_reads_a_digest_never_a_score(
        client, monkeypatch, tmp_path):
    """V1 the view answers the child's own guardian only: another guardian (its own child's view still answers), a
    plain user, the administrator and the child are refused, the same sentence for a child that is no one's; V2 the
    facts: portions noted by the guardian and the time of each sitting, by day; nothing is a score, a rank, a grade or
    a comparison; V3 limits: past a sitting's minutes the child's requests answer TIME_UP (its /me still answers), and
    past the day's minutes DAY_UP; V4 theme: the guardian's choice reaches child mode's home and the child cannot set it;
    V5 the digest: facts in sentences, in the app only; V6 withdrawal erases the facts; V7 H17 asked: closed, nothing
    answers; sign-in off, 404."""
    from agentic_core import holds
    from agentic_core.auth import child_accounts as ca, core
    pw, N, hd, A = _family(client, monkeypatch, tmp_path)
    kid = _bearer(_g47_child_signs_in(client, hd["g1"], N["g1"], N["c1"]))
    kid2 = _bearer(_g47_child_signs_in(client, hd["g2"], N["g2"], N["c2"]))
    V = f"{H}/guardian/{N['c1']}/view"

    #  V1 - the child's own guardian only
    r = client.get(V, headers=hd["g1"])
    assert r.status_code == 200, r.text[:300]
    refused = {client.get(V, headers=hd[w]).text for w in ("g2",)} | {
        client.get(f"{H}/guardian/g47-no-such-child/view", headers=hd["g2"]).text}
    assert len(refused) == 1, refused                                   # another's child reads as no one's
    for who in ("user", "adm"):
        assert client.get(V, headers=hd[who]).status_code == 403, who
    assert client.get(V, headers=kid).status_code == 403
    assert client.get(V, headers=kid2).status_code == 403
    assert client.get(f"{H}/guardian/{N['c2']}/view", headers=hd["g2"]).status_code == 200
    for path, body in ((f"{H}/guardian/{N['c1']}/portions", {"surah": 1, "from_ayah": 1, "to_ayah": 7}),
                       (f"{H}/guardian/{N['c1']}/limits", {"sitting_minutes": 10}),
                       (f"{H}/guardian/{N['c1']}/theme", {"theme": "dark"})):
        for who in ("g2", "user", "adm"):
            assert client.post(path, headers=hd[who], json=body).status_code == 403, (path, who)
        assert client.post(path, headers=kid, json=body).status_code == 403, path

    #  V2 - the facts, never a score
    #     review 1: a portion is religious data (religious_domain/consent.py), kept under the guardian's account only
    #     after the guardian's own opt-in, as the children's challenge keeps one; before it nothing is kept (409)
    from agentic_core.religious_domain import consent as rc
    r = client.post(f"{H}/guardian/{N['c1']}/portions", headers=hd["g1"], json={"surah": 112, "from_ayah": 1,
                                                                                  "to_ayah": 4})
    assert r.status_code == 409 and "religious data" in r.json()["detail"], r.text[:300]
    assert not ca.facts_path().exists() or "portions" not in json.loads(ca.facts_path().read_text(
        encoding="utf-8")).get(A["c1"]["user_id"], {})
    assert client.post("/api/v1/qep/consent/opt-in", headers=hd["g1"],
                       json={"wording_hash": rc.wording_hash()}).status_code == 200
    r = client.post(f"{H}/guardian/{N['c1']}/portions", headers=hd["g1"], json={"surah": 112, "from_ayah": 1,
                                                                                  "to_ayah": 4})
    assert r.status_code == 200, r.text[:300]
    assert client.post(f"{H}/guardian/{N['c1']}/portions", headers=hd["g1"],
                       json={"surah": 115, "from_ayah": 1, "to_ayah": 2}).status_code == 403
    _plant_sitting(ca, A["c1"]["user_id"], 25, 5)                       # an earlier sitting today of 20 minutes
    v = client.get(V, headers=hd["g1"]).json()
    today = v["days"][-1]
    assert len(v["days"]) == ca.DIGEST_DAYS and today["portions"] == [{"surah": 112, "from_ayah": 1, "to_ayah": 4}]
    assert today["sittings"] == 2 and today["minutes"] >= 20, today
    scanned = json.dumps({k: x for k, x in v.items() if k != "not_a_score"}).lower()
    assert not re.search(r"score|rank|grade|percent|%|points|streak|badge|better|worse|average|compared|behind|ahead",
                         scanned), scanned
    assert v["not_a_score"] == ca.NOT_A_SCORE and v["sent"] == ca.NOTHING_SENT
    assert client.get(f"{H}/guardian/{N['c2']}/view", headers=hd["g2"]).json()["days"][-1]["portions"] == []

    #  V3 - limits
    assert v["limits"] == {"sitting_minutes": ca.SITTING_DEFAULT, "daily_minutes": None, "changed_at": None}
    assert client.post(f"{H}/guardian/{N['c1']}/limits", headers=hd["g1"],
                       json={"sitting_minutes": 7}).status_code == 403
    r = client.post(f"{H}/guardian/{N['c1']}/limits", headers=hd["g1"], json={"sitting_minutes": 10})
    assert r.status_code == 200 and r.json()["limits"]["sitting_minutes"] == 10, r.text[:200]
    d = json.loads(ca.facts_path().read_text(encoding="utf-8"))
    #     the child's live sitting moved back 11 minutes: its time is up
    live = [k for k, s in d[A["c1"]["user_id"]]["sittings"].items() if not k.startswith("g47-planted")]
    for k in live:
        t0 = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=11)
        d[A["c1"]["user_id"]]["sittings"][k]["start"] = t0.replace(microsecond=0).isoformat().replace("+00:00", "Z")
    ca.facts_path().write_text(json.dumps(d), encoding="utf-8")
    r = client.get(f"{H}/home", headers=kid)
    assert (r.status_code, r.json()["detail"]) == (403, ca.TIME_UP), r.text[:200]
    assert client.get(f"{qroute()}", headers=kid).status_code == 403
    assert client.get("/api/v1/auth/me", headers=kid).status_code == 200
    #     a new sitting by the guardian's hand-over; a day's limit of 30 minutes, the planted 20 and 11 spent today
    kid = _bearer(client.post(f"{H}/guardian/{N['c1']}/hand-over", headers=hd["g1"]))
    assert client.get(f"{H}/home", headers=kid).status_code == 200
    assert client.post(f"{H}/guardian/{N['c1']}/limits", headers=hd["g1"],
                       json={"sitting_minutes": 60, "daily_minutes": 30}).status_code == 200
    r = client.get(f"{H}/home", headers=kid)
    assert (r.status_code, r.json()["detail"]) == (403, ca.DAY_UP), r.text[:200]
    assert client.post(f"{H}/guardian/{N['c1']}/limits", headers=hd["g1"],
                       json={"sitting_minutes": 60, "daily_minutes": None}).status_code == 200

    #  V4 - the theme
    assert client.get(f"{H}/home", headers=kid).json()["theme"] == "light"
    assert client.post(f"{H}/guardian/{N['c1']}/theme", headers=hd["g1"], json={"theme": "neon"}).status_code == 403
    assert client.post(f"{H}/guardian/{N['c1']}/theme", headers=hd["g1"], json={"theme": "dark"}).status_code == 200
    assert client.get(f"{H}/home", headers=kid).json()["theme"] == "dark"
    assert client.get(f"{H}/home", headers=kid2).json()["theme"] == "light"

    #  V5 - the digest
    dg = client.get(f"{H}/guardian/digest", headers=hd["g1"])
    assert dg.status_code == 200, dg.text[:300]
    assert [c["child"] for c in dg.json()["children"]] == [N["c1"]]
    text = " ".join(dg.json()["children"][0]["lines"])
    assert "surah 112, verses 1 to 4" in text and "minute" in text and dg.json()["sent"] == ca.NOTHING_SENT
    assert not re.search(r"score|rank|grade|well done|great|keep it up|streak|%", text.lower()), text
    assert client.get(f"{H}/guardian/digest", headers=hd["g2"]).json()["children"][0]["child"] == N["c2"]
    assert client.get(f"{H}/guardian/digest", headers=kid).status_code == 403
    src = (ROOT / "agentic_core/auth/child_accounts.py").read_text(encoding="utf-8")
    assert not re.search(r"smtplib|send_mail|sendmail|webpush|push_notification|requests\.|httpx|urllib\.request",
                         src), "the digest is in the app only"

    #  V6 - withdrawal erases the facts
    disp = A["c1"]["child"]["display_name"]
    assert client.post(f"{H}/guardian/{N['c1']}/withdraw", headers=hd["g1"], json={"display_name": disp}).json()[
        "erased"][-1].startswith("the child's facts")
    assert A["c1"]["user_id"] not in json.loads(ca.facts_path().read_text(encoding="utf-8"))
    assert client.get(V, headers=hd["g1"]).status_code == 403

    #  V7 - the hold, asked; sign-in off
    real = holds.is_open
    monkeypatch.setattr(holds, "is_open", lambda hid, u: False if hid == "H17" else real(hid, u))
    r = client.get(f"{H}/guardian/{N['c2']}/view", headers=hd["g2"])
    assert (r.status_code, r.json()["detail"]) == (403, ca.NOT_HELD_OPEN), r.text[:200]
    assert client.post(f"{H}/guardian/{N['c2']}/code", headers=hd["g2"]).status_code == 403
    monkeypatch.setattr(holds, "is_open", real)
    with monkeypatch.context() as m:
        m.setenv("AUTH_ENABLED", "false")
        assert client.get(f"{H}/guardian/digest").status_code == 404
    assert core.child_may_call("GET", f"{H}/guardian/digest")       # a child is refused by the guardian's own check


def qroute() -> str:
    from agentic_core.religious_domain import approval_pack as ap
    return f"{ap.CHILDREN_PREFIX}/check-in/questions"


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1903 (P6.2 clauses 4 and 6) - SETTINGS BY A STATED BAND (H57), THE OFFLINE SHELL AND BACKGROUND SYNC
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_w1903_settings_come_only_from_what_an_adult_stated_and_the_device_keeps_only_assets_its_row_allows(
        client, monkeypatch, tmp_path):
    """P1 the options are fixed lists, adult bands only; adapt() maps the four stated fields to the five settings, each
    with its basis, the same answers always giving the same settings; P2 NO INFERRED STATE (X6): adapt reads only its
    keyword arguments and the module's constants, the module imports nothing that reads a store, an activity, a device
    or a clock, and the route takes only the four fields (anything else 422) and keeps nothing; P3 held (H57): a
    review account opens it (and the administrator, by W2702's rule), a plain user is refused, a child is refused by
    child mode; P4 the
    offline shell keeps only editions whose register row allows device storage (public/sw.js's list equals the
    server's), never a translation, and the device features answer names them and the background sync."""
    from agentic_core import holds
    from agentic_core.api import stated_settings as st
    from agentic_core.religious_domain import api as qapi
    pw, N, hd, A = _family(client, monkeypatch, tmp_path)
    kid = _bearer(_g47_child_signs_in(client, hd["g1"], N["g1"], N["c1"]))
    S = "/api/v1/settings/stated"

    #  P1
    o = client.get(f"{S}/options", headers=hd["g1"])
    assert o.status_code == 200, o.text[:300]
    assert o.json()["options"]["age_band"] == ["18-24", "25-39", "40-59", "60 and over"]
    assert all(int(b[:2]) >= 18 for b in o.json()["options"]["age_band"])
    body = {"age_band": "60 and over", "role": "learner", "skill": "new to this", "preference": "step by step"}
    a = client.post(f"{S}/adapt", headers=hd["g1"], json=body)
    assert a.status_code == 200 and a.json()["kept"] is False, a.text[:300]
    got = {k: v["value"] for k, v in a.json()["settings"].items()}
    #  changed on purpose (G143, P6.2 clause 4): layout is worked out again, and the shell reads it (G62 had taken it out)
    assert got == {"theme": "high contrast", "density": "large", "pacing": "unhurried",
                   "layout": "simple", "navigation": "guided"}, got
    assert all(v["from"].startswith("your ") for v in a.json()["settings"].values())
    other = {"age_band": "25-39", "role": "teacher", "skill": "confident", "preference": "reading"}
    got = {k: v["value"] for k, v in client.post(f"{S}/adapt", headers=hd["g1"], json=other).json()["settings"].items()}
    assert got == {"theme": "light", "density": "standard", "pacing": "standard",
                   "layout": "standard", "navigation": "open"}, got
    for k in st.SETTINGS:
        assert all(st.adapt(**dict(zip(st.OPTIONS, combo)))[k]["value"] in st.SETTINGS[k]
                   for combo in [(a_, r_, s_, p_) for a_ in st.OPTIONS["age_band"] for r_ in st.OPTIONS["role"]
                                 for s_ in st.OPTIONS["skill"] for p_ in st.OPTIONS["preference"]])
    assert client.post(f"{S}/adapt", headers=hd["g1"], json=dict(body, age_band="13-17")).status_code == 422

    #  P2 - no inferred state (X6)
    for extra in ({"mood": "tired"}, {"history": ["x"]}, {"device": "phone"}, {"inferred_skill": "new to this"}):
        assert client.post(f"{S}/adapt", headers=hd["g1"], json={**body, **extra}).status_code == 422, extra
    tree = ast.parse((ROOT / "agentic_core/api/stated_settings.py").read_text(encoding="utf-8"))
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "adapt")
    assert [a_.arg for a_ in fn.args.kwonlyargs] == ["age_band", "role", "skill", "preference"] and not fn.args.args
    names = {n.id for stmt in fn.body for n in ast.walk(stmt) if isinstance(n, ast.Name)}
    allowed = {"age_band", "role", "skill", "preference", "OPTIONS", "LEARNER", "ValueError", "later", "new", "out",
               "k", "v", "why", "isinstance"}
    assert names <= allowed, names - allowed
    assert not [n for n in ast.walk(fn) if isinstance(n, (ast.Import, ast.ImportFrom, ast.Await))]
    mods = {n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | {
        a_.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a_ in n.names}
    assert mods <= {"__future__", "fastapi", "pydantic", "agentic_core.auth.core", "agentic_core"}, mods
    import io
    import tokenize
    code = " ".join(t.string for t in tokenize.generate_tokens(io.StringIO(
        (ROOT / "agentic_core/api/stated_settings.py").read_text(encoding="utf-8")).readline)
        if t.type not in (tokenize.STRING, tokenize.COMMENT))           # the code alone, never its sentences
    assert not re.search(r"open\(|write_text|data_path|atomic_write|time\.|datetime|request\.|history|activity|"
                         r"sentiment|emotion|infer\w*\(", code), "a setting reads an inferred state"

    #  P3 - held (H57)
    r = client.post(f"{S}/adapt", headers=hd["user"], json=body)
    assert (r.status_code, r.json()["detail"]) == (403, st.HELD), r.text[:200]
    #  the administrator (the Owner) sees every built hold that is not about children (W2702's rule, holds.is_open)
    assert client.post(f"{S}/adapt", headers=hd["adm"], json=body).status_code == 200
    r = client.post(f"{S}/adapt", headers=kid, json=body)
    assert r.status_code == 403, r.text[:200]
    real = holds.is_open
    monkeypatch.setattr(holds, "is_open", lambda hid, u: False if hid == "H57" else real(hid, u))
    assert client.get(f"{S}/options", headers=hd["g1"]).status_code == 403
    monkeypatch.setattr(holds, "is_open", real)

    #  P4 - the offline shell and background sync
    allowed_ed = qapi.device_storable_editions()
    sw = (ROOT / "apps/workstation-superapp/public/sw.js").read_text(encoding="utf-8")
    listed = re.findall(r"'([^']+)'", re.search(r"const TEXT_EDITIONS = \[([^\]]*)\]", sw).group(1))
    assert sorted(listed) == sorted(allowed_ed) and allowed_ed, (listed, allowed_ed)
    assert "en.pickthall" not in allowed_ed                             # a translation's row does not allow it
    rows = {r_["id"]: dict(r_) for r_ in json.loads((ROOT / "docs/SOURCES.json").read_text(encoding="utf-8"))["rows"]}
    rows["tanzil-text-licence"]["permits"] = [p_ for p_ in rows["tanzil-text-licence"]["permits"]
                                              if p_ != qapi.DEVICE_STORAGE_PERMIT]
    assert qapi.device_storable_editions(register=rows) == []          # the row withdrawn: nothing on the device
    rows["tanzil-text-licence"] = dict(rows["tanzil-text-licence"], status="superseded",
                                       permits=[qapi.DEVICE_STORAGE_PERMIT])
    assert qapi.device_storable_editions(register=rows) == []
    dev = client.get("/api/v1/qep/device-features", headers=hd["g1"]).json()
    assert dev["open"] is True and dev["offline_assets"] == allowed_ed and dev["sync_said"] == qapi.SYNC_SAID
    pack = (ROOT / "apps/workstation-superapp/src/lib/offlinePack.ts").read_text(encoding="utf-8")
    assert "export function syncOwnRecordWhenOnline" in pack and "'online'" in pack
    assert not re.search(r"method:\s*'(POST|PUT|PATCH|DELETE)'|sendBeacon|SyncManager", pack), \
        "background sync sends nothing from the device"


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  G47 - THE HOLDS, THE CENSUSES AND THE REGISTERS
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_g47_holds_censuses_and_registers_say_what_was_built_and_what_stays_held(client):
    """R1 H17 built and sited in child_accounts.py (its site asks is_open("H17", ...)), held, made-up children only;
    H57 added for settings by a stated band, its site asking is_open("H57", ...); R2 every new route is in the
    children's census: under /api/v1/child-mode/ (the guardian's) or the one code route of auth, each refusing with
    sign-in off; R3 the new stores are in the retention register, the facts with their eraser in erase_person.HOOKS;
    R4 the round's files set none of the five switches, connect nowhere and name no model."""
    from agentic_core import holds
    from fastapi.routing import APIRoute
    from agentic_core.app_mvp import app
    from agentic_core.auth import erase_person as ep
    reg = holds.rows()
    for hid, f in (("H17", "agentic_core/auth/child_accounts.py"), ("H57", "agentic_core/api/stated_settings.py")):
        r = reg[hid]
        t = (ROOT / f).read_text(encoding="utf-8")
        assert r["built"] is True and r["site"]["file"] == f and r["site"]["check"] in t, hid
        assert f'is_open("{hid}", ' in t and r["released_on"] is None and r["opens_for_review_accounts"], hid
    assert holds.stays_held(reg["H17"]) and "made-up children only" in reg["H17"]["review_note"]
    new = {("GET", f"{H}/guardian/digest"), ("GET", f"{H}/guardian/{{child}}/view"),
           ("POST", f"{H}/guardian/{{child}}/portions"), ("POST", f"{H}/guardian/{{child}}/limits"),
           ("POST", f"{H}/guardian/{{child}}/theme"), ("POST", f"{H}/guardian/{{child}}/code"),
           ("POST", f"{H}/guardian/{{child}}/hand-over"), ("POST", CODE),
           ("GET", "/api/v1/settings/stated/options"), ("POST", "/api/v1/settings/stated/adapt")}
    mounted = {(m, r.path) for r in app.routes if isinstance(r, APIRoute) for m in r.methods}
    assert new <= mounted, new - mounted
    named_child = {(m, p) for m, p in new if "child" in p}
    assert all(p.startswith(H + "/") or p == CODE for _m, p in named_child)
    pub = json.loads((ROOT / "docs/PUBLIC_ROUTES.json").read_text(encoding="utf-8"))["routes"]
    assert any(r["method"] == "POST" and r["path"] == CODE for r in pub)
    rr = {r["store"]: r for r in json.loads((ROOT / "docs/RETENTION_REGISTER.json").read_text(encoding="utf-8"))[
        "stores"]}
    for s in ("child_facts.json", "child_codes.json"):
        assert s in rr, s
    assert "child_facts.json" in ep.HOOKS and ep.HOOKS["child_facts.json"][2].endswith("child_accounts:erase_hook")
    for f in ("agentic_core/auth/child_accounts.py", "agentic_core/api/child_mode.py",
              "agentic_core/api/stated_settings.py"):
        t = (ROOT / f).read_text(encoding="utf-8")
        for s in FIVE:
            assert not re.search(rf"(setenv|environ\[)\W*{s}", t), (f, s)
        assert not re.search(r"\bhttpx\b|requests\.|urllib\.request|socket\.|claude-|gpt-", t), f
