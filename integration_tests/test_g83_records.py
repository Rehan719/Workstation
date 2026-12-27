"""G83 (wave 3; records, missing guards and Science). The legs G64's reviews found missing from two items' guards, each
driven through the code with a plant, never read from the source's text:

FU-3030 (P7.3, "no currency is converted"): the Owner's balance record is entered in one currency and the bound price
row is in another; an outside call is driven through the gateway and through spend_ledger.reserve: refused naming both
currencies, no ledger line written, the stand-in client never built, and the answer served on the native floor.

FU-3031 (P8.3, "no score"): every service row, its operations block and the services answer are read whole and carry
no score, rank, rating or weighted figure; a score planted in a copy of the census is refused by services() (so GET
/api/v1/ops/services answers 503 naming it, never the score) and by scripts/capability_census.py --check.

Every ledger, record, price table and census copy is made-up and in the test's own folder; the switch the stand-in
call needs is set by monkeypatch in this process only; nothing leaves the machine."""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client, _g181_ticked, _w2002_clients, _w2002_stand_in, _w2002_stream  # noqa: E402,F401


# ── FU-3030 (P7.3): no currency is converted ──────────────────────────────────────────────────────────────────────────
def test_g83_p73_a_balance_in_another_currency_than_the_price_row_is_refused_with_nothing_reserved(monkeypatch,
                                                                                                    tmp_path):
    """L1 the record in GBP, the price row in USD: reserve refuses naming both, and no ledger line is written; L2 the
    same through the gateway's stream: the stand-in client is never built, nothing is sent, the answer is the native
    floor's and its evidence carries the refusal and no reservation; L3 the record in the row's currency is admitted
    (the plant is the only difference), and a row planted in EUR against a USD record is refused the same way."""
    import sys as _sys
    from agentic_core.ai import spend_ledger as sl, data_class as dc
    from agentic_core.ai import gateway as _g
    for v in ("WS_PROVIDER_ORDER", "WS_EFFORT_RUNTIME_SMALL", "CLAUDE_MODEL", "DEFAULT_MODEL", "ANTHROPIC_API_KEY",
              "OPENAI_API_KEY"):
        monkeypatch.delenv(v, raising=False)
    U = "runtime_answer_for_a_person"

    def res():
        with dc.declared("person_entered"):
            return sl.reserve(None, U, "runtime_small", 100, 100)

    def ledger_lines():
        p = sl.ledger_path()
        return [x for x in p.read_text(encoding="utf-8").splitlines() if x.strip()] if p.exists() else []

    #  L1 - reserve itself
    _w2002_stand_in(monkeypatch, order=None, root=tmp_path / "gbp", currency="GBP")
    got = res()
    assert isinstance(got, sl.Refused), f"a GBP balance admitted a USD price row: {got}"
    assert "GBP" in str(got) and "USD" in str(got) and "converts" in str(got), str(got)
    assert ledger_lines() == [], "a refused reservation wrote a ledger line"
    assert sl.state()["reserved"] == 0

    #  L2 - through the gateway: the client is never built and nothing is sent
    built, seen = [], []
    _w2002_clients(monkeypatch, seen)
    #  CHANGED ON PURPOSE (the Owner's ruling of 27 December 2026, "Yes, tick each request", FU-3621): the person's tick is given,
    #  so what refuses this call is the money
    _g181_ticked(monkeypatch)
    for name in ("anthropic", "openai"):
        mod = _sys.modules[name]
        cls_name = "AsyncAnthropic" if name == "anthropic" else "AsyncOpenAI"
        real = getattr(mod, cls_name)

        def make(*a, _real=real, _n=name, **k):
            built.append(_n)
            return _real(*a, **k)
        setattr(mod, cls_name, make)
    monkeypatch.setenv("AI_ALLOW_" + "EXTERNAL", "true")     # the switch, in this test's process only
    monkeypatch.setenv("AI_DISABLE_LOCAL", "1")
    gw = _g.gateway
    monkeypatch.setattr(gw, "anthropic_key", "g83-placeholder-not-a-key")
    monkeypatch.setattr(gw, "openai_key", None)
    fin = _w2002_stream(gw)
    assert built == [] and seen == [], (built, seen)
    assert fin["served_by"] == "native", fin.get("served_by")
    oc = fin["outside_call"][0]
    assert oc["reservation_id"] is None and "GBP" in oc["skipped_because"] and "USD" in oc["skipped_because"], oc
    assert ledger_lines() == []

    #  L3 - the plant is the only difference: the same record in USD is admitted; a EUR row against USD is refused
    _w2002_stand_in(monkeypatch, order=None, root=tmp_path / "usd")
    ok = res()
    assert isinstance(ok, str) and not isinstance(ok, sl.Refused), ok
    assert len(ledger_lines()) == 1
    assert sl.release(ok, "g83: nothing was sent")["ok"]
    st = _w2002_stand_in(monkeypatch, order=None, root=tmp_path / "eur")
    t = json.loads(st["prices"].read_text(encoding="utf-8"))
    for row in t["versions"][0]["rows"]:
        row["currency"] = "EUR"
    t["versions"][0]["digest"] = sl.version_digest(t["versions"][0])
    st["prices"].write_text(json.dumps(t), encoding="utf-8")
    monkeypatch.setattr(sl, "VERSION_PINS", {"t1": t["versions"][0]["digest"]})
    assert sl.price_row("t1/runtime_small.anthropic")["row"]["currency"] == "EUR"
    eur = res()
    assert isinstance(eur, sl.Refused) and "EUR" in str(eur) and "USD" in str(eur), eur
    assert ledger_lines() == []


# ── FU-3031 (P8.3): no score ──────────────────────────────────────────────────────────────────────────────────────────
def _census_check(against: pathlib.Path):
    r = subprocess.run([sys.executable, "scripts/capability_census.py", "--check", "--against", str(against)],
                       cwd=ROOT, capture_output=True, text=True, timeout=300)
    return r.returncode, r.stdout + r.stderr


def test_g83_p83_no_service_row_block_or_answer_carries_a_score_and_a_planted_one_is_refused(client, monkeypatch,
                                                                                            tmp_path):
    """L1 the tracked census's service rows, their operations blocks and the services block, and the route's whole
    answer, carry no key naming a score, rank, rating or weight and no figure with a fraction; L2 a score planted in a
    copy of the census (on a row, in an operations block, as a weighted figure, and in the services block) is refused
    by services() naming where, and the route answers 503 with no score in it; L3 --check refuses the planted copy
    naming the score, before anything is generated."""
    from agentic_core.ops import inventory as inv
    cen = json.loads((ROOT / "docs" / "CAPABILITY_CENSUS.json").read_text(encoding="utf-8"))
    svc = [e for e in cen["capabilities"] if "operations" in e]
    assert svc, "the census holds no service rows"
    assert inv.census_score_fields(cen) == [], inv.census_score_fields(cen)[:5]
    r = client.get("/api/v1/ops/services")
    assert r.status_code == 200, r.text[:300]
    assert inv.score_fields(r.json()) == [], inv.score_fields(r.json())[:5]
    assert r.json()["count"] == len(svc)

    victim = svc[0]["id"]
    plants = {
        "a score on the row": lambda e, c: e.__setitem__("score", 7),
        "a rank in its operations block": lambda e, c: e["operations"].__setitem__("rank", 1),
        "a weighted figure in its operations block": lambda e, c: e["operations"].__setitem__("depends_on_basis", 0.73),
        "a rating in the services block": lambda e, c: c["services"].__setitem__("service_ratings", {victim: 4}),
    }
    for name, plant in plants.items():
        copy = json.loads(json.dumps(cen))
        row = next(e for e in copy["capabilities"] if e["id"] == victim)
        plant(row, copy)
        try:
            inv.services(copy)
            raise AssertionError(f"{name}: a census carrying it was answered")
        except inv.Refused as exc:
            assert "nothing here is a score" in str(exc), (name, str(exc))
        planted = tmp_path / f"g83_{name.replace(' ', '_')}.json"
        planted.write_text(json.dumps(copy, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        with monkeypatch.context() as m:
            m.setattr(inv, "read_census", lambda path=None, _p=planted: json.loads(_p.read_text(encoding="utf-8")))
            rr = client.get("/api/v1/ops/services")
        assert rr.status_code == 503 and "nothing here is a score" in rr.text, (name, rr.status_code, rr.text[:300])
        assert '"score": 7' not in rr.text and "0.73" not in rr.text, name

    #  L3 --check refuses the last planted copy by name (a rating in the services block)
    rc, said = _census_check(planted)
    assert rc == 1 and "nothing here is a score" in said and "service_ratings" in said, said[-600:]


# ── FU-3027 (P10.4): a model-made link reads 'automated' on the page ─────────────────────────────────────────────────
FIX3027 = ROOT / "apps" / "workstation-superapp" / "src" / "components" / "science" / "ScienceDiscover.g83.fixture.json"


def _normalised(answer):
    """The route's answer with what differs between runs (ids, instants, the made-up tag) put to fixed words."""
    import re as _re
    text = json.dumps(answer, sort_keys=True)
    seen = {}
    for rid in _re.findall(r'"((?:src|spn|clm|lnk|link|span|claim|source)-[0-9a-f]{6,})"', text):
        seen.setdefault(rid, f"{rid.split('-')[0]}-g83-{len(seen) + 1}")
    for rid, to in seen.items():
        text = text.replace(rid, to)
    text = _re.sub(r'"\d{4}-\d\d-\d\dT[0-9:.]+(?:Z|[+-]\d\d:\d\d)?"', '"2026-12-23T00:00:00Z"', text)
    return json.loads(text)


def test_g83_p104_the_claims_answer_the_page_draws_carries_who_made_each_link(client, monkeypatch, tmp_path):
    """FU-3027. The fixture the rendered test (ScienceDiscover.g83.test.tsx) draws is the claim route's own answer,
    captured here on a made-up claim with one link made by a person and one by a model (sign-in off, the single-user
    evidence file in this run's data root); the model's link carries made_by.kind "model", automated and its sentence,
    the person's none. G83_CAPTURE=1 writes it again."""
    import os
    from agentic_core.science import claims as cl
    from agentic_core.science import evidence as ev
    src = ev.add_source(None, None, {"title": "a made-up source g83", "rights": {"abstract_may_be_stored": True}},
                        "entered_by_person")
    span = ev.add_span(None, None, src["id"], {"kind": "abstract"}, "a made-up abstract g83", "entered_by_person")
    c = cl.add_claim(None, None, {"text": "a made-up finding g83", "kind": "finding", "origin": {"kind": "person"}})
    cl.add_link(None, None, {"claim_id": c["id"], "span_id": span["id"], "relation": "supports",
                             "made_by": {"kind": "person"}})
    cl.add_link(None, None, {"claim_id": c["id"], "span_id": span["id"], "relation": "partly_supports",
                             "made_by": {"kind": "model", "served_by": "a made-up model"}})
    r = client.get(f"/api/v1/science/claims/{c['id']}")
    assert r.status_code == 200, r.text[:300]
    raw = r.json()
    #  two links made in the same second come in either order (the store sorts by instant, then random id)
    raw["links"] = sorted(raw["links"], key=lambda x: x["made_by"]["kind"] != "person")
    got = _normalised(raw)
    links = got["links"]
    assert [x["made_by"]["kind"] for x in links] == ["person", "model"], links
    assert "automated" not in links[0] and links[1]["automated"] is True and "automated" in links[1]["automated_said"]
    if os.environ.get("G83_CAPTURE") == "1":
        FIX3027.write_text(json.dumps(got, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    held = json.loads(FIX3027.read_text(encoding="utf-8"))
    assert held == got, "the fixture is not the route's answer now: capture it again with G83_CAPTURE=1"


# ── FU-3028 (P5.14; the 2026-11-21 critic's A16): the method page's NOT ASSESSABLE currency ──────────────────────────
FIX_A16 = ROOT / "apps" / "workstation-superapp" / "src" / "pages" / "governance" / "DeliveryMethod.g83.fixture.json"


def test_g83_p514_a16_the_learning_answer_says_when_the_methods_currency_cannot_be_read(client, monkeypatch):
    """A16 (REMAINING_WORK_MEASURED P5.14, the critic of 2026-11-21): GET /api/v1/method/learning's currency when the
    history cannot be read (a shallow clone reads this way) is NOT_ASSESSABLE with its basis, and no figure; the
    fixture DeliveryMethod.g83.test.tsx draws is that block of the route's answer (G83_CAPTURE=1 writes it again); with
    the history read, the same route gives figures (the numeric case DeliveryMethod.test.tsx already renders)."""
    import os
    from agentic_core.api import method as md
    with monkeypatch.context() as m:
        m.setattr(md, "_git", lambda *a: None)
        r = client.get("/api/v1/method/learning")
    assert r.status_code == 200, r.text[:300]
    cur = r.json()["currency"]
    assert cur["state"] == md.NOT_ASSESSABLE and "rounds_since_the_method_last_learned" not in cur, cur
    assert "not the same as being current" in cur["basis"], cur
    if os.environ.get("G83_CAPTURE") == "1":
        FIX_A16.write_text(json.dumps({"currency_not_assessable": cur}, indent=1, ensure_ascii=False) + "\n",
                           encoding="utf-8")
    assert json.loads(FIX_A16.read_text(encoding="utf-8")) == {"currency_not_assessable": cur}


# ── FU-2994 (P4.5): the register's read served from its digest, one computation at a time ────────────────────────────
def test_g83_p45_the_registers_read_is_kept_for_its_digest_and_computed_once_per_digest(client, monkeypatch, tmp_path):
    """L1 the first read computes, the second is the kept copy (said in `read`, the same answer, the read not run
    again); L2 one changed byte in the register (the same path) is computed afresh; L3 a read older than
    READ_CACHE_SECONDS is computed afresh, and an answer saying the register is not available is never kept; L4 four
    callers at once while a read runs: one computation, four answers; L5 GET /api/v1/plan's counts ride the same."""
    import shutil
    import threading
    import time as _t
    from agentic_core import plan_followups as fu
    from agentic_core.api import living_plan as lp
    reg = tmp_path / "FOLLOWUPS.json"
    shutil.copyfile(fu.REGISTER, reg)
    monkeypatch.setattr(fu, "REGISTER", reg)
    monkeypatch.setattr(lp, "_READ_CACHE", {})
    monkeypatch.setattr(lp, "_READ_LOCKS", {})
    runs = []
    real = lp._followups_read

    def counted():
        runs.append(1)
        return real()
    monkeypatch.setattr(lp, "_followups_read", counted)

    #  L1
    a = client.get("/api/v1/plan/followups").json()
    b = client.get("/api/v1/plan/followups").json()
    assert len(runs) == 1, runs
    assert a["read"]["served_from"] == "computed now" and b["read"]["served_from"] == "the kept copy", b["read"]
    assert {k: v for k, v in a.items() if k != "read"} == {k: v for k, v in b.items() if k != "read"}
    assert a["read"]["computed_at"] == b["read"]["computed_at"] and a["available"] is True

    #  L2 one byte, same path
    raw = reg.read_bytes()
    reg.write_bytes(raw.replace(b'"about": "The follow-up register', b'"about": "the follow-up register', 1))
    assert reg.read_bytes() != raw
    c = client.get("/api/v1/plan/followups").json()
    assert len(runs) == 2 and c["read"]["served_from"] == "computed now" and c["read"]["digest"] != a["read"]["digest"]

    #  L3 too old; and not available is never kept
    monkeypatch.setattr(lp, "READ_CACHE_SECONDS", 0)
    client.get("/api/v1/plan/followups")
    assert len(runs) == 3
    monkeypatch.setattr(lp, "READ_CACHE_SECONDS", 600)
    reg.write_text("{ not json", encoding="utf-8")
    for _ in range(2):
        nj = client.get("/api/v1/plan/followups").json()
        assert nj["available"] is False and nj["read"]["served_from"] == "computed now", nj
    assert len(runs) == 5
    reg.write_bytes(raw)

    #  L4 four callers at once while the read runs: one computation
    started, release = threading.Event(), threading.Event()

    def slow():
        runs.append(1)
        started.set()
        release.wait(30)
        return {"available": True, "g83": "slow"}
    monkeypatch.setattr(lp, "_followups_read", slow)
    monkeypatch.setattr(lp, "_READ_CACHE", {})
    n0, got = len(runs), []
    ts = [threading.Thread(target=lambda: got.append(lp.get_followups())) for _ in range(4)]
    ts[0].start()
    assert started.wait(30)
    [t.start() for t in ts[1:]]
    _t.sleep(0.3)
    release.set()
    [t.join(30) for t in ts]
    assert len(runs) - n0 == 1 and len(got) == 4 and all(g["g83"] == "slow" for g in got), (len(runs) - n0, got)
    assert sorted(g["read"]["served_from"] for g in got) == ["computed now"] + ["the kept copy"] * 3

    #  L5 the plan's counts ride the same kept copy
    monkeypatch.setattr(lp, "_READ_CACHE", {})
    p1 = client.get("/api/v1/plan").json()["followups"]
    p2 = client.get("/api/v1/plan").json()["followups"]
    assert p1["read"]["served_from"] == "computed now" and p2["read"]["served_from"] == "the kept copy", p2


# ── FU-2820 (P10.25 clause 1): the GMP panel, held, for the administrator and the bound signatories only ─────────────
FIX2820 = ROOT / "apps" / "workstation-superapp" / "src" / "components" / "science" / "ScienceGmp.g83.fixture.json"


def _gmp_people(client, monkeypatch, tmp_path):
    """A made-up user store (sign-in turned on by monkeypatch only): an administrator "g83-adm", a QA account
    "g83-qa", another account "g83-other" and a reviewer's account "g83-rev". Returns sign_in."""
    import pytest
    from agentic_core.auth import core
    if not core._AUTH_DEPS_OK:
        pytest.skip("auth crypto deps not installed")
    store = tmp_path / "g83_users.json"
    monkeypatch.setattr(core, "_USER_STORE", store)
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    pw = "g83 a made-up password"
    roles = {"g83-adm": "admin", "g83-qa": "user", "g83-other": "user", "g83-rev": core.REVIEWER_ROLE}
    store.write_text(json.dumps({
        "admin": {"user_id": "g83-admin", "username": "admin", "role": "admin", "password_source": "owner-set",
                  "hashed_password": core._pwd_ctx.hash("g83 the admin's made-up password"),
                  "created_at": "2026-12-23T00:00:00Z", "api_keys": []},
        **{n: {"user_id": f"{n}-id", "username": n, "role": r, "hashed_password": core._pwd_ctx.hash(pw),
               "created_at": "2026-12-23T00:00:00Z", "api_keys": []} for n, r in roles.items()}}), encoding="utf-8")

    def sign_in(n):
        t = client.post("/api/v1/auth/token", data={"username": n, "password": pw})
        assert t.status_code == 200, (n, t.status_code, t.text[:200])
        return {"Authorization": f"Bearer {t.json()['access_token']}"}
    return sign_in


def test_g83_p1025_the_gmp_panel_reads_for_the_administrator_and_bound_signatories_and_nothing_for_another(
        client, monkeypatch, tmp_path):
    """L1 with sign-in on: the administrator reads the roster and every record (never a body); the account bound to
    the QA id meets the hold (423, its sentence) until it opens for them, then reads the roster and its own records
    and signs as its id through the existing sign route; another account, a reviewer's account, an AI tester's and a
    signed-out call read nothing: 404 with the bytes of a path that does not exist; L2 the hold is H69's row (built,
    sited at the route's check, found by its title HS-7); L3 no word of the panel, its route or its fixture says
    GMP-compliant, certified or QA-approved; L4 the fixture ScienceGmp.g83.test.tsx draws is these answers
    (G83_CAPTURE=1 writes it again)."""
    import os
    import re
    from agentic_core import holds
    from agentic_core.science import gmp_signoff as _gmp
    monkeypatch.setattr(_gmp, "_p", lambda name: tmp_path / f"g83_gmp_{name}.json")
    #  the store's one clock, fixed: the panel orders records by their submission second, then owner; on a real clock
    #  the two records below landed in one second (owner order) or, when a second ticked between them, in two (time
    #  order), so the fixture compared red on some runs. Fixed, the order is the owner tie-break every time.
    import time as _time
    import types as _types
    monkeypatch.setattr(_gmp, "time", _types.SimpleNamespace(strftime=_time.strftime,
                                                             gmtime=lambda *a: _time.gmtime(1797984000)))
    sign_in = _gmp_people(client, monkeypatch, tmp_path)
    monkeypatch.setenv("AUTH_ENABLED", "true")
    H = {n: sign_in(n) for n in ("g83-adm", "g83-qa", "g83-other", "g83-rev")}
    URL = "/api/v1/science/gmp/panel"
    nothing = client.get("/api/v1/science/g83-no-such-path", headers=H["g83-other"])
    assert nothing.status_code == 404

    #  before any signatory is engaged: the administrator reads an empty roster; nobody else reads anything
    first = client.get(URL, headers=H["g83-adm"])
    assert first.status_code == 200 and first.json()["engaged"] is False and first.json()["roster"] == [], first.text
    b = client.post("/api/v1/science/gmp/roster", headers=H["g83-adm"],
                    json={"signatory_id": "QA-G83", "name": "a made-up QA person", "role": "QA", "account": "g83-qa"})
    assert b.status_code == 200, b.text[:300]
    for who, rid in (("g83-qa", "BR-G83-1"), ("g83-other", "BR-G83-2")):
        r = client.post("/api/v1/science/gmp/records", headers=H[who],
                        json={"record_id": rid, "kind": "batch_record", "body": f"{rid} the made-up batch text"})
        assert r.status_code == 200, r.text[:300]

    #  L1 the administrator: the roster and every record, no body
    adm = client.get(URL, headers=H["g83-adm"])
    assert adm.status_code == 200, adm.text[:300]
    a = adm.json()
    assert [r["signatory_id"] for r in a["roster"]] == ["QA-G83"] and a["roster"][0]["account"] == "g83-qa"
    assert sorted(r["record_id"] for r in a["records"]) == ["BR-G83-1", "BR-G83-2"], a["records"]
    assert a["reader"] == {"administrator": True, "signs_as": []} and "the made-up batch text" not in adm.text
    #  ...the bound signatory: held until the hold opens for them
    held = client.get(URL, headers=H["g83-qa"])
    assert held.status_code == 423 and "held" in held.json()["detail"], held.text[:300]
    #  ...everyone else: nothing, as a path that does not exist
    for who in ("g83-other", "g83-rev"):
        r = client.get(URL, headers=H[who])
        assert (r.status_code, r.content) == (404, nothing.content), (who, r.status_code, r.text[:200])
    anon = client.get(URL)
    assert anon.status_code in (401, 404) and "QA-G83" not in anon.text and "BR-G83" not in anon.text, anon.text
    from agentic_core.auth import testers as _testers
    with monkeypatch.context() as m:
        m.setattr(_testers, "is_synthetic", lambda acct: isinstance(acct, dict) and acct.get("username") == "g83-qa")
        r = client.get(URL, headers=H["g83-qa"])
        assert (r.status_code, r.content) == (404, nothing.content), "an AI tester's account read the panel"
    #  ...the hold opened for the signatory (as the Owner's release would): its own records, and it signs as its id
    real_open = holds.is_open
    with monkeypatch.context() as m:
        m.setattr(holds, "is_open", lambda hid, user: True if hid == "H69" else real_open(hid, user))
        qa = client.get(URL, headers=H["g83-qa"])
        assert qa.status_code == 200, qa.text[:300]
        q = qa.json()
        assert [r["record_id"] for r in q["records"]] == ["BR-G83-1"] and q["reader"] == {
            "administrator": False, "signs_as": ["QA-G83"]}, q
        other_open = client.get(URL, headers=H["g83-other"])
        assert (other_open.status_code, other_open.content) == (404, nothing.content), "the hold opened it to another"
        s = client.post("/api/v1/science/gmp/records/BR-G83-1/sign", headers=H["g83-qa"],
                        json={"signatory_id": "QA-G83", "approve": True})
        assert s.status_code == 200 and s.json()["identity_verified"] == "bound", s.text[:300]
        q2 = client.get(URL, headers=H["g83-qa"]).json()
        assert q2["records"][0]["state"] == "signed" and q2["records"][0]["signed_by_account"] == "g83-qa", q2

    #  L2 the hold's row
    row = next(h for h in json.loads((ROOT / "docs" / "HOLDS_REGISTER.json").read_text(encoding="utf-8"))["holds"]
               if "HS-7" in h["what"])
    assert row["id"] == "H69" and row["built"] is True and row["site"]["file"] == "agentic_core/api/science.py"
    assert row["site"]["check"] in (ROOT / row["site"]["file"]).read_text(encoding="utf-8")

    #  L4 the fixture, then L3 its words
    def norm(x):
        t = json.dumps(x, sort_keys=True)
        return json.loads(re.sub(r'"\d{4}-\d\d-\d\dT[0-9:.]+Z"', '"2026-12-23T00:00:00Z"', t))
    got = norm({"administrator": a, "signatory": q, "signatory_signed": q2, "held": held.json(),
                "nothing": nothing.json()})
    if os.environ.get("G83_CAPTURE") == "1":
        FIX2820.write_text(json.dumps(got, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    assert json.loads(FIX2820.read_text(encoding="utf-8")) == got, "capture the fixture again with G83_CAPTURE=1"
    words = re.compile(r"(?i)GMP[- ]compliant|GMP[- ]certified|QA[- ]approved|certified|validated system")
    page = (ROOT / "apps" / "workstation-superapp" / "src" / "components" / "science" / "ScienceGmp.tsx")
    for text in (page.read_text(encoding="utf-8"), FIX2820.read_text(encoding="utf-8"), _gmp.PANEL_SAID):
        assert not words.search(text), words.search(text)


# ── FU-2231 (P7.2): the model aliases refused ─────────────────────────────────────────────────────────────────────────
def test_g83_p72_claude_model_and_default_model_name_no_model_and_the_boot_log_refuses_them(monkeypatch, caplog):
    """FU-2231 (the Owner's word of 23 Dec 2026: the Owner's machines set WS_MODEL_RUNTIME_SMALL). L1 with only
    CLAUDE_MODEL or DEFAULT_MODEL set, no provider is given a model, the setting asked is WS_MODEL_RUNTIME_SMALL and the
    pre-flight's presence read says not named; L2 the boot log's line for each set alias is a refusal, never its value;
    L3 WS_MODEL_RUNTIME_SMALL still names the model, whatever the former aliases say; L4 ALIASES is empty."""
    import logging
    from agentic_core.ai import model_roles as mr
    from agentic_core.config import Settings
    for v in ("WS_PROVIDER_ORDER", "WS_MODEL_RUNTIME_SMALL", "WS_MODEL_RUNTIME_SMALL_ANTHROPIC",
              "WS_MODEL_RUNTIME_SMALL_OPENAI", "CLAUDE_MODEL", "DEFAULT_MODEL"):
        monkeypatch.delenv(v, raising=False)
    stand = "-".join(("g83", "former", "alias", "stand", "in"))
    for var in ("CLAUDE_MODEL", "DEFAULT_MODEL"):
        monkeypatch.setenv(var, stand)
        for prov in ("anthropic", "openai"):
            r = mr.resolve("runtime_small", prov, [prov])
            assert r["model"] is None and r["setting"] == f"WS_MODEL_RUNTIME_SMALL_{prov.upper()}", (var, prov, r)
            a = mr.admit_provider("runtime_small", prov, [prov])
            assert a["send"] is False and mr.NO_MODEL in a["why"], (var, a)
        assert mr.named("runtime_small", "anthropic", ["anthropic"])["named"] is False
        assert Settings().default_model == "", var
        with caplog.at_level(logging.WARNING):
            caplog.clear()
            lines = mr.log_deprecated_aliases()
        assert lines == [f"{var} is refused: it names no model (read for one release as WS_MODEL_RUNTIME_SMALL until "
                         "G83); set WS_MODEL_RUNTIME_SMALL instead"], lines
        assert stand not in caplog.text and f"{var} is refused" in caplog.text
        monkeypatch.delenv(var)
    monkeypatch.setenv("CLAUDE_MODEL", stand)
    named = "-".join(("g83", "runtime", "stand", "in"))
    monkeypatch.setenv("WS_MODEL_RUNTIME_SMALL", named)
    assert mr.model_for("runtime_small", "anthropic", ["anthropic"]) == named
    assert mr.ALIASES == {} and set(mr.REFUSED_ALIASES["runtime_small"]) == {"CLAUDE_MODEL", "DEFAULT_MODEL"}
