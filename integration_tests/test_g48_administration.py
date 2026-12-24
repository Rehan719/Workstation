"""G48 (merged round "Administration: human moderation with the flag-only assist, role-scoped analytics, the Bahasa
dictionary and translator workflow": W1902 + X11 (P6.2 clause 2), W1910 (P6.5 clauses 4-5), W1904 (P6.2 clause 5);
rows FU-2822 (clauses 2, 5) and FU-2825 (clauses 4-5)). One guard per absorbed brief (test_w1902_, test_x11_,
test_w1910_, test_w1904_) and the round's own (test_g48_). Sign-in on in this process only (monkeypatch), made-up
accounts and stores in each test's own folder. The local model is a stand-in in this process: nothing connects
outward, no switch is set outside monkeypatch, nothing is approved, released or deleted."""
from __future__ import annotations

import ast
import asyncio
import json
import pathlib
import re
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import _w1729_owner_record, client  # noqa: E402,F401

EXTERNAL = "AI_ALLOW_" + "EXTERNAL"
FIVE = ("AUTH_ENABLED", "SELF_SERVE_SIGNUP", EXTERNAL, "REAL_MONEY_ENABLED", "SOLE_TRADER_PACK_ENABLED")
PW = "g48 a made-up password"
NEW_FILES = ("agentic_core/religious_domain/moderation.py", "agentic_core/religious_domain/moderation_assist.py",
             "agentic_core/religious_domain/counts.py", "agentic_core/religious_domain/translations.py",
             "agentic_core/api/qep_moderation.py", "scripts/locale_coverage.py")


# ── the made-up people ────────────────────────────────────────────────────────────────────────────────────────────
def _world(client, monkeypatch, tmp_path, review=(), plain=(), child=(), admin=False):
    """This test's own users store and every store the round reads or writes; sign-in on (this process only).
    review: the Owner's adult review accounts; plain: ordinary adults; child: made-up child review accounts (not signed
    in). Returns {name: headers}."""
    from agentic_core.auth import core, review_accounts as ra, second_factor as sf
    from agentic_core.religious_domain import circle as ci, consent as co, institutions as ins, teachers as te
    from agentic_core.religious_domain import counts as cn, moderation as mo, translations as tr
    from agentic_core.religious_domain import api as q
    store = tmp_path / "users.json"
    monkeypatch.setattr(core, "_USER_STORE", store)
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    monkeypatch.setattr(ra, "uses_path", lambda: tmp_path / "review_uses.json")
    monkeypatch.setattr(ci, "_path", lambda: tmp_path / "qep_circle.json")
    monkeypatch.setattr(ci, "_recordings_dir", lambda: tmp_path / "qep_circle_recordings")
    monkeypatch.setattr(co, "_path", lambda name: tmp_path / name)
    monkeypatch.setattr(te, "_path", lambda: tmp_path / "qep_teachers.json")
    monkeypatch.setattr(ins, "_path", lambda: tmp_path / "qep_institutions.json")
    monkeypatch.setattr(mo, "_path", lambda: tmp_path / "qep_moderation.json")
    monkeypatch.setattr(tr, "_path", lambda: tmp_path / "qep_translations.json")
    monkeypatch.setattr(cn, "_path", lambda: tmp_path / "qep_count_permissions.json")
    monkeypatch.setattr(q, "_HIFZ_STORE", tmp_path / "hifz")
    monkeypatch.setattr(sf, "required", lambda u: False)
    for s in FIVE[1:]:
        monkeypatch.delenv(s, raising=False)
    monkeypatch.setenv("AUTH_ENABLED", "true")
    h = core._pwd_ctx.hash(PW)
    users = {}
    for n in review:
        users[n] = {"username": n, "user_id": f"id-{n}", "role": "user", "hashed_password": h, "api_keys": [],
                    "created_at": "2026-12-15T00:00:00Z", "account_kind": "owner-review",
                    "review_made_by": core.REVIEW_MADE_BY, "review_mode": "adult"}
    for n in plain:
        users[n] = {"username": n, "user_id": f"id-{n}", "role": "user", "hashed_password": h, "api_keys": [],
                    "created_at": "2026-12-15T00:00:00Z"}
    for n in child:
        users[n] = {"username": n, "user_id": f"id-{n}", "role": "user", "hashed_password": h, "api_keys": [],
                    "created_at": "2026-12-15T00:00:00Z", "account_kind": "owner-review",
                    "review_made_by": core.REVIEW_MADE_BY, "review_mode": "child"}
    if admin:
        users["admin"] = {"username": "admin", "user_id": f"g48-admin-{uuid.uuid4().hex[:6]}", "role": "admin",
                          "hashed_password": h, "password_source": "owner-set", "api_keys": [],
                          "created_at": "2026-12-15T00:00:00Z"}
    store.write_text(json.dumps(users), encoding="utf-8")
    H = {}
    for n in users:
        if n in child:
            continue
        r = client.post("/api/v1/auth/token", data={"username": n, "password": PW})
        assert r.status_code == 200, (n, r.text[:300])
        H[n] = {"Authorization": f"Bearer {r.json()['access_token']}"}
    return users, H


def _src(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def _imports(rel):
    out = []
    for n in ast.walk(ast.parse(_src(rel))):
        if isinstance(n, ast.Import):
            out += [x.name for x in n.names]
        elif isinstance(n, ast.ImportFrom):
            out += [f"{n.module}.{x.name}" for x in n.names]
    return out


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1902 (P6.2 clause 2) - HUMAN MODERATION
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_w1902_moderation_is_a_named_persons_decision_with_an_appeal_to_another_and_a_takedown_that_keeps(
        client, monkeypatch, tmp_path):
    """W1902 (P6.2 clause 2). M1 the roster is the Owner's command alone, and while access is review-only only the
    Owner's accounts are rostered (a plain adult, a child and a mistyped name are refused, nothing written); M2 the
    report control is held from the public (423) and refuses a child's account on the adults' route; a report is given
    at once to a NAMED moderator; M3 a decision without a rostered moderator's name is refused (403, store unchanged),
    a decision is recorded under the moderator's name and id; an account is never taken down here; M4 a takedown marks
    the thing taken down and keeps it; the appeal goes to a DIFFERENT moderator, the decider is refused it, an
    overturn lifts the takedown (kept, with who and when); one appeal only; with only the decider rostered an appeal
    waits, said so; M5 a child tells someone through child mode's route: a case for a person only; M6 the console
    reads the roster; M8 (review 2) a moderator whose turn ends leaves no case or appeal given to them: it goes to
    another, or waits, said so; M7 the erasure keeps every decision."""
    from agentic_core.auth import core
    from agentic_core.religious_domain import moderation as mo
    tag = uuid.uuid4().hex[:6]
    R, S, M2, P, C = (f"g48{x}{tag}" for x in ("r", "s", "m", "p", "c"))
    users, H = _world(client, monkeypatch, tmp_path, review=(R, S, M2), plain=(P,), child=(C,), admin=True)

    #  M1. THE ROSTER, THE OWNER'S COMMAND ALONE
    assert re.findall(r"\broster_add\(", _src("agentic_core/religious_domain/moderation.py")) == [
        "roster_add(", "roster_add("]
    for p in (ROOT / "agentic_core").rglob("*.py"):
        if p.name != "moderation.py":
            assert "roster_add" not in p.read_text(encoding="utf-8", errors="replace"), p
    assert mo.main(["roster-add", "admin", "--confirm", "admin-x"]) == 1
    for who in (P, C):
        assert mo.main(["roster-add", who, "--confirm", who]) == 1
    assert not mo._path().exists(), "M1: a plain adult or a child was rostered"
    with pytest.raises(mo.Refusal) as no:
        mo.roster_add(P)
    assert no.value.detail == mo.ONLY_OWNER
    assert mo.main(["roster-add", "admin", "--confirm", "admin"]) == 0

    #  M2. THE REPORT CONTROL
    pub = client.post("/api/v1/qep/moderation/reports", json={"kind": "account", "ref": S, "reason": "spam"},
                      headers=H[P])
    assert pub.status_code == 423 and pub.json()["detail"] == mo.HELD
    assert not any(c for c in json.loads(mo._path().read_text(encoding="utf-8"))["cases"])
    bad = client.post("/api/v1/qep/moderation/reports", json={"kind": "account", "ref": S, "reason": "made-up"},
                      headers=H[R])
    assert bad.status_code == 422
    r1 = client.post("/api/v1/qep/moderation/reports", json={"kind": "account", "ref": S, "reason": "harassment",
                                                             "words": "g48 made-up words"}, headers=H[R])
    assert r1.status_code == 200, r1.text[:300]
    case1 = r1.json()["reported"]
    assert case1["assigned_to"] == "admin" and case1["opened_by"] == "person" and r1.json()["content_role"] == "platform"

    #  M3. A DECISION ONLY UNDER A ROSTERED MODERATOR'S NAME
    before = mo._path().read_bytes()
    for who in (R, S, M2, P):
        d = client.post(f"/api/v1/qep/moderation/cases/{case1['id']}/decision",
                        json={"outcome": "no_action", "words": "g48 not a moderator"}, headers=H[who])
        assert d.status_code in (403, 423), (who, d.text[:200])
    assert mo._path().read_bytes() == before, "M3: a decision was written without a rostered moderator's name"
    assert client.get("/api/v1/qep/moderation/queue", headers=H[R]).json()["detail"] == mo.NOT_A_MODERATOR
    q = client.get("/api/v1/qep/moderation/queue", headers=H["admin"]).json()
    assert [c["id"] for c in q["cases"]] == [case1["id"]] and q["cases"][0]["words"] == "g48 made-up words"
    td = client.post(f"/api/v1/qep/moderation/cases/{case1['id']}/decision",
                     json={"outcome": "takedown", "words": "g48 reasons"}, headers=H["admin"])
    assert td.status_code == 409 and td.json()["detail"] == mo.NO_TAKEDOWN
    ok = client.post(f"/api/v1/qep/moderation/cases/{case1['id']}/decision",
                     json={"outcome": "no_action", "words": "g48 the moderator's reasons"}, headers=H["admin"])
    assert ok.status_code == 200, ok.text[:300]
    dec1 = ok.json()["decision"]
    stored = json.loads(mo._path().read_text(encoding="utf-8"))["decisions"]
    assert [(x["by"], x["by_id"], x["outcome"]) for x in stored] == [
        ("admin", users["admin"]["user_id"], "no_action")]

    #  M4. A TAKEDOWN THAT KEEPS, AND THE APPEAL TO ANOTHER PERSON
    #  one appeal with only the decider rostered: it waits, said so
    w = client.post(f"/api/v1/qep/moderation/decisions/{dec1['id']}/appeal", json={"words": "g48 appeal"},
                    headers=H[S])
    assert w.status_code == 200 and w.json()["appeal"]["status"] == "waiting" and w.json()["waits"] == mo.WAITS_SECOND
    again = client.post(f"/api/v1/qep/moderation/decisions/{dec1['id']}/appeal", json={"words": "g48 again"},
                        headers=H[R])
    assert again.status_code == 409
    assert client.post(f"/api/v1/qep/moderation/decisions/{dec1['id']}/appeal", json={"words": "x"},
                       headers=H[M2]).status_code in (404, 409)
    monkeypatch.setitem(mo.KINDS, "g48post", {"says": "a made-up post", "takedown": True, "subject": lambda ref: S})
    r2 = client.post("/api/v1/qep/moderation/reports", json={"kind": "g48post", "ref": "post-1", "reason": "spam"},
                     headers=H[R])
    case2 = r2.json()["reported"]
    assert case2["assigned_to"] == "admin"
    assert mo.main(["roster-add", M2, "--confirm", M2]) == 0
    assert json.loads(mo._path().read_text(encoding="utf-8"))["appeals"][0]["assigned_to"] == M2, \
        "M4: a waiting appeal was not given to the new, different moderator"
    other = client.post(f"/api/v1/qep/moderation/cases/{case2['id']}/decision",
                        json={"outcome": "takedown", "words": "g48 not mine"}, headers=H[M2])
    assert other.status_code == 404 and other.json()["detail"] == mo.NOT_YOURS, "M3: a case decided by another moderator"
    d2 = client.post(f"/api/v1/qep/moderation/cases/{case2['id']}/decision",
                     json={"outcome": "takedown", "words": "g48 taken down"}, headers=H["admin"])
    assert d2.status_code == 200, d2.text[:300]
    assert mo.is_taken_down("g48post", "post-1")
    ap = client.post(f"/api/v1/qep/moderation/decisions/{d2.json()['decision']['id']}/appeal",
                     json={"words": "g48 please look again"}, headers=H[S])
    assert ap.status_code == 200 and ap.json()["appeal"]["assigned_to"] == M2, ap.text[:300]
    aid = ap.json()["appeal"]["id"]
    same = client.post(f"/api/v1/qep/moderation/appeals/{aid}/decision",
                       json={"outcome": "overturned", "words": "g48 mine"}, headers=H["admin"])
    assert same.status_code == 403 and same.json()["detail"] == mo.SAME_MODERATOR
    ov = client.post(f"/api/v1/qep/moderation/appeals/{aid}/decision",
                     json={"outcome": "overturned", "words": "g48 overturned"}, headers=H[M2])
    assert ov.status_code == 200 and ov.json()["takedown_lifted"] is True, ov.text[:300]
    assert not mo.is_taken_down("g48post", "post-1")
    t = json.loads(mo._path().read_text(encoding="utf-8"))["takedowns"]
    assert len(t) == 1 and t[0]["lifted_by"] == M2 and t[0]["by"] == "admin", "M4: a takedown was not kept"
    mine = client.get("/api/v1/qep/moderation/reports/mine", headers=H[S]).json()["cases"]
    assert {c["as"] for c in mine} == {"subject"} and len(mine) == 2

    #  M5. A CHILD TELLS SOMEONE: A PERSON READS IT
    assert core.child_may_call("POST", "/api/v1/child-mode/moderation/tell-someone")
    assert not core.child_may_call("POST", "/api/v1/qep/moderation/reports")
    assert client.post("/api/v1/child-mode/moderation/tell-someone", json={"words": "x"},
                       headers=H[R]).status_code == 403
    with pytest.raises(mo.Refusal) as adult:
        mo.child_caller(users[R])
    assert adult.value.status == 403
    #  a made-up child here has no guardian, so the hold does not open for it (core.guardian_refusal): its report is
    #  made as the route makes it once the gate has let it through
    told = mo.report_by_child(users[C], "g48 a made-up child's words")
    assert told["told"] is True
    cc = next(c for c in json.loads(mo._path().read_text(encoding="utf-8"))["cases"] if c["id"] == told["case"])
    assert cc["child"] is True and cc["kind"] == mo.CHILD_KIND and cc["assigned_to"] in ("admin", M2)
    assert mo.open_flag(mo.CHILD_KIND, "child mode", "other", "MA-1") is None, "M5: a child's kind flagged"

    #  M6. THE CONSOLE READS THE ROSTER; NO ONE ELSE
    con = client.get("/api/v1/qep/admin/moderation", headers=H["admin"])
    assert con.status_code == 200 and {m["account"] for m in con.json()["moderation"]["moderators"]} == {"admin", M2}
    assert "g48 made-up words" not in con.text and con.json()["you_moderate"] is True
    assert client.get("/api/v1/qep/admin/moderation", headers=H[R]).status_code == 403

    #  M8 (G48 review 2). A MODERATOR'S TURN ENDED: THEIR OPEN CASE AND APPEAL GO TO ANOTHER, OR WAIT, SAID SO
    r3 = client.post("/api/v1/qep/moderation/reports", json={"kind": "account", "ref": S, "reason": "spam"},
                     headers=H[R])
    X = r3.json()["reported"]["assigned_to"]
    Y = ({"admin", M2} - {X}).pop()
    d3 = client.post(f"/api/v1/qep/moderation/cases/{r3.json()['reported']['id']}/decision",
                     json={"outcome": "no_action", "words": "g48 m8"}, headers=H[X])
    assert d3.status_code == 200, d3.text[:300]
    a3 = client.post(f"/api/v1/qep/moderation/decisions/{d3.json()['decision']['id']}/appeal",
                     json={"words": "g48 m8 appeal"}, headers=H[S])
    assert a3.json()["appeal"]["assigned_to"] == Y
    assert mo.main(["roster-end", Y, "--confirm", Y]) == 0
    a3s = next(a for a in json.loads(mo._path().read_text(encoding="utf-8"))["appeals"]
               if a["id"] == a3.json()["appeal"]["id"])
    assert a3s["status"] == "waiting" and a3s["assigned_to"] is None, \
        "M8: an appeal stayed given to a moderator whose turn ended (the decider is the only one left)"
    r4 = client.post("/api/v1/qep/moderation/reports", json={"kind": "account", "ref": S, "reason": "spam"},
                     headers=H[R]).json()["reported"]
    assert r4["assigned_to"] == X
    assert mo.main(["roster-end", X, "--confirm", X]) == 0
    c4 = next(c for c in json.loads(mo._path().read_text(encoding="utf-8"))["cases"] if c["id"] == r4["id"])
    assert c4["assigned_to"] is None, "M8: a case stayed given to a moderator whose turn ended, and no one could decide it"
    assert mo.main(["roster-add", Y, "--confirm", Y]) == 0
    d4 = client.post(f"/api/v1/qep/moderation/cases/{r4['id']}/decision",
                     json={"outcome": "no_action", "words": "g48 m8 given again"}, headers=H[Y])
    assert d4.status_code == 200, d4.text[:300]
    assert mo.main(["roster-add", X, "--confirm", X]) == 0

    #  M7. THE ERASURE KEEPS EVERY ACT
    from agentic_core.auth import erase_person as _ep
    assert "qep_moderation.json" in _ep.HOOKS
    n = mo.erase_person(S)
    after = json.loads(mo._path().read_text(encoding="utf-8"))
    assert n >= 1 and S not in json.dumps(after) and len(after["decisions"]) == 4 and len(after["takedowns"]) == 1


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  X11 - THE FLAG-ONLY ASSIST
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_x11_the_assist_only_flags_into_a_named_queue_on_the_local_model_and_never_reads_a_child(
        client, monkeypatch, tmp_path):
    """X11 (P6.2 clause 2's flag-only assist). A1 the census: moderation.py calls no model; the assist calls the
    gateway once, in consider, inside data_class.by_rule (kept on the platform), and reaches moderation through
    open_flag and its constants alone (never decide, appeal or a takedown); MODEL_CALLS names that one call; A2 a flag
    from the local model adds a case to a NAMED moderator's queue, decided by no one and taking nothing down; A3 an
    answer from the floor, an outside provider or not exactly a flag flags nothing; with no local model the gateway is
    not asked; A4 a child's words, child mode's kind and a public author's words are never given to a model."""
    from agentic_core.ai import data_class as _dc
    from agentic_core.ai import gateway as gw
    from agentic_core.religious_domain import moderation as mo, moderation_assist as ma
    tag = uuid.uuid4().hex[:6]
    A, P, C = (f"g48{x}{tag}" for x in ("a", "p", "c"))
    users, H = _world(client, monkeypatch, tmp_path, review=(A,), plain=(P,), child=(C,), admin=True)
    assert mo.main(["roster-add", "admin", "--confirm", "admin"]) == 0

    #  A1. THE CENSUS
    msrc = _src("agentic_core/religious_domain/moderation.py")
    assert "gateway" not in msrc and "agentic_core.ai" not in msrc
    asrc = _src("agentic_core/religious_domain/moderation_assist.py")
    tree = ast.parse(asrc)
    calls = [(fn.name, n) for fn in ast.walk(tree) if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef))
             for n in ast.walk(fn) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
             and isinstance(n.func.value, ast.Name) and n.func.value.id == "gateway"]
    assert [(f, c.func.attr) for f, c in calls] == [("consider", "query_meta")], calls
    assert [r["id"] for r in ma.MODEL_CALLS] == ["MA-1"] and ma.MODEL_CALLS[0]["function"] == "consider"
    used = set(re.findall(r"_mo\.(\w+)", asrc))
    assert used <= {"open_flag", "KINDS", "REASONS", "CHILD_KIND"}, used
    assert "by_rule([\"religion\"]" in asrc
    for p in (ROOT / "agentic_core").rglob("*.py"):
        t = p.read_text(encoding="utf-8", errors="replace")
        #  CHANGED ON PURPOSE (2026-12-19, merged round G51, FU-2889): the board's post writer is the assist's one caller
        if p.name not in ("moderation.py", "moderation_assist.py"):
            assert "moderation_assist" not in t or "consider" not in t or p.name == "qep_moderation.py" or (
                p.as_posix().endswith("religious_domain/community/boards.py")), p

    seen = []
    answer = {"output": "FLAG: spam", "served_by": "local-model", "is_external": False}

    async def stand_in(prompt, **kw):
        seen.append({"prompt": prompt, "kept": _dc._KEPT_HERE.get(), "kw": kw})
        return dict(answer)
    monkeypatch.setattr(gw.gateway, "query_meta", stand_in)
    monkeypatch.setattr(gw, "in_house_reachable", lambda: True)

    #  A2. A FLAG, INTO A NAMED QUEUE
    out = asyncio.run(ma.consider("account", "g48-thing", "g48 made-up words", users[A]))
    assert out["flagged"] is True and out["assigned_to"] == "admin", out
    assert seen and seen[0]["kept"] and seen[0]["kw"]["keep_text"] is False and seen[0]["kw"]["recall"] is False
    d = json.loads(mo._path().read_text(encoding="utf-8"))
    assert [(c["opened_by"], c["reporter"], c["reason"], c["status"]) for c in d["cases"]] == [
        ("assist", mo.ASSIST, "spam", "open")]
    assert d["decisions"] == [] and d["takedowns"] == [] and d["cases"][0]["flag"]["call"] == "MA-1"
    assert "g48 made-up words" not in json.dumps(d), "A2: the words were kept"
    q = client.get("/api/v1/qep/moderation/queue", headers=H["admin"]).json()
    assert q["cases"][0]["opened_by"] == "assist"

    #  A3. NOTHING BUT THE LOCAL MODEL'S EXACT FLAG FLAGS
    for a in ({"output": "FLAG: spam", "served_by": "native", "is_external": False},
              {"output": "FLAG: spam", "served_by": "outside", "is_external": True},
              {"output": "FLAG: spam and hide it", "served_by": "local-model", "is_external": False},
              {"output": "FLAG: delete", "served_by": "local-model", "is_external": False}):
        answer.clear()
        answer.update(a)
        assert asyncio.run(ma.consider("account", "g48-x", "words", users[A]))["flagged"] is False, a
    assert len(json.loads(mo._path().read_text(encoding="utf-8"))["cases"]) == 1
    seen.clear()
    monkeypatch.setattr(gw, "in_house_reachable", lambda: False)
    assert asyncio.run(ma.consider("account", "g48-x", "words", users[A]))["said"] == ma.NO_LOCAL and seen == []
    monkeypatch.setattr(gw, "in_house_reachable", lambda: True)

    #  A4. NEVER A CHILD; HELD FROM THE PUBLIC
    for kind, author in (("account", users[C]), (mo.CHILD_KIND, users[A]), ("account", None)):
        assert asyncio.run(ma.consider(kind, "g48-y", "words", author))["said"] == ma.CHILD_NEVER
    assert asyncio.run(ma.consider("account", "g48-y", "words", users[P]))["said"] == ma.HELD
    assert seen == [], "A4: a model was asked about a child's or a public author's words"


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1910 (P6.5 clauses 4-5) - ROLE-SCOPED COUNTS
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def _counts_world(client, monkeypatch, tmp_path, n_learners=7):
    from agentic_core.religious_domain import circle as ci, counts as cn, teachers as te
    from agentic_core.religious_domain import api as q
    tag = uuid.uuid4().hex[:6]
    E, X = f"g48e{tag}", f"g48x{tag}"
    L = [f"g48l{i}{tag}" for i in range(n_learners)]
    K, V = f"g48k{tag}", f"g48v{tag}"                   # a child and a review account, both with permission planted
    users, H = _world(client, monkeypatch, tmp_path, review=(E, X, V), plain=tuple(L), child=(K,), admin=True)
    #  G101 (FU-2893, rule 7): each reading here is a week of its own, so these guards measure the counts' rules as
    #  computed; the weekly snapshot itself is held by test_g101_
    weeks = iter(range(10 ** 6))
    monkeypatch.setattr(cn, "_week", lambda: f"week-{next(weeks)}")
    _w1729_owner_record("qep-optin-wording")
    assert ci.main(["name-educator", E, "--confirm", E]) == 0
    assert client.post("/api/v1/qep/circle", headers=H[E]).status_code == 200
    assert te.main(["onboard", E, "--named-by", "the Owner", "--basis", "made up", "--confirm", E]) == 0
    d = json.loads(ci._path().read_text(encoding="utf-8"))
    c = d["circles"][0]
    for who in L + [K, V]:
        c["learners"].append({"account": who, "account_id": f"id-{who}", "added_on": "2026-12-15"})
        d["assignments"].append({"id": f"a-{who}", "circle": c["id"], "learner": who, "learner_id": f"id-{who}",
                                 "passage": "quran/2:255", "instruction": None, "assigned_on": "2026-12-15",
                                 "opened_on": "2026-12-15", "done_on": "2026-12-16"})
    ci._path().write_text(json.dumps(d), encoding="utf-8")
    monkeypatch.setattr(ci, "_not_withdrawn", lambda name: True)
    (tmp_path / "hifz").mkdir(exist_ok=True)
    for i, who in enumerate(L + [K, V]):
        cards = {"2:255": {}} if i < 6 or who in (K, V) else {}
        if i < 4:
            cards["1:1"] = {}
        q._save_hifz(q.own_learner_key(users[who]), {"uid": who, "sessions": [], "cards": cards})
    for who in L[:6] + [K, V]:
        cn._change(lambda dd, w=who: dd["given"].append({"account": w, "account_id": f"id-{w}", "on": "2026-12-15"}))
    return cn, c["id"], (E, X, L, K, V), users, H


def test_w1910_counts_are_of_people_who_gave_permission_never_below_the_minimum_never_a_child_and_never_differenced(
        client, monkeypatch, tmp_path):
    """W1910 (P6.5 clauses 4-5). C1 the teacher's own circle: people who gave permission only (the child and the review
    account, permission planted, never counted; the learner without permission in no count), rounded down to the
    step; its common returns and trouble spots list only what at least the minimum group shares (1:1, shared by four,
    is not listed); C2 below the minimum every count says "too few to show"; C3 another's circle and a learner are
    answered as none, the public held; C4 groups that nest are never shown when their difference is a few: an
    institution holding the circle and two more counted members shows neither count; C5 the administrator's counts;
    a user is refused; C6 a learner gives and withdraws their own permission; nothing in counts.py reaches a model."""
    cn, cid, (E, X, L, K, V), users, H = _counts_world(client, monkeypatch, tmp_path)

    #  C1
    r = client.get(f"/api/qep/analytics/circle/{cid}", headers=H[E])
    assert r.status_code == 200, r.text[:300]
    j = r.json()
    assert j["people_counted"] == {"shown": True, "count": 5, "said": "at least 5"}, j["people_counted"]
    #  G48 review 1: every counted learner shares 2:255 (and 1:1 is shared by four), so neither is listed: one shared by
    #  all says it of each learner (the listing itself is held by test_g48r1_)
    assert j["common_returns"] == [] and j["trouble_spots"] == [], (j["common_returns"], j["trouble_spots"])
    for who in L + [K, V, E]:
        assert who not in r.text, ("C1: a person named", who)
    assert set(cn.countable()) == {f"id-{w}" for w in L[:6]}, "C1: a child, a review account or a learner without " \
                                                               "permission was counted"

    #  C2
    for who in L[:2]:
        cn.withdraw_permission(users[who])
    j2 = client.get(f"/api/qep/analytics/circle/{cid}", headers=H[E]).json()
    assert j2["people_counted"]["said"] == cn.TOO_FEW and j2["common_returns"] == [] and j2["trouble_spots"] == []
    for who in L[:2]:
        cn.give_permission(users[who])

    #  C3
    none_ = client.get("/api/qep/analytics/circle/c-000000000000dead", headers=H[E])
    assert none_.status_code == 404 and none_.json()["detail"] == cn.NOT_FOUND
    assert client.get(f"/api/qep/analytics/circle/{cid}", headers=H[X]).status_code == 404
    assert client.get(f"/api/qep/analytics/circle/{cid}", headers=H[L[0]]).status_code in (404, 423)

    #  C4 - an institution holding the circle and two more counted members (L[6] given permission, plus one more)
    from agentic_core.religious_domain import institutions as ins
    assert ins.main(["make", "A made-up institution", "--admin", X, "--confirm", X, "--made-up"]) == 0
    dd = json.loads(ins._path().read_text(encoding="utf-8"))
    i = dd["institutions"][0]
    extra = f"g48z{uuid.uuid4().hex[:4]}"
    us = json.loads((tmp_path / "users.json").read_text(encoding="utf-8"))
    us[extra] = {**us[L[0]], "username": extra, "user_id": f"id-{extra}"}
    (tmp_path / "users.json").write_text(json.dumps(us), encoding="utf-8")
    i["members"] += [{"account": w, "account_id": f"id-{w}", "added_on": "2026-12-15"} for w in (L[6], extra)]
    i["circles"].append({"circle_id": cid, "attached_on": "2026-12-15"})
    ins._path().write_text(json.dumps(dd), encoding="utf-8")
    for w in (L[6], extra):
        cn._change(lambda d, w=w: d["given"].append({"account": w, "account_id": f"id-{w}", "on": "2026-12-15"}))
    #  G48 landing: the circle is in the institution's counts only with its teacher's consent (held by test_g48l_)
    assert client.post("/api/qep/analytics/permission", json={"counted": True, "circle_id": cid},
                       headers=H[E]).status_code == 200
    ic = client.get(f"/api/qep/analytics/institution/{i['id']}", headers=H[X])
    assert ic.status_code == 200, ic.text[:300]
    assert ic.json()["people_counted"]["said"] == cn.TOO_FEW, "C4: an institution count differs from its circle's by 2"
    assert client.get(f"/api/qep/analytics/circle/{cid}", headers=H[E]).json()["people_counted"]["said"] == cn.TOO_FEW
    assert client.get(f"/api/qep/analytics/institution/{i['id']}", headers=H[E]).status_code == 404

    #  C5
    pc = client.get("/api/v1/qep/admin/counts", headers=H["admin"])
    assert pc.status_code == 200 and pc.json()["counts"]["min_group"] == cn.MIN_GROUP, pc.text[:300]
    assert pc.json()["counts"]["people_counted"]["count"] in (None, 5)
    assert client.get("/api/v1/qep/admin/counts", headers=H[E]).status_code == 403

    #  C6
    me = client.post("/api/qep/analytics/permission", json={"counted": False}, headers=H[E])
    assert me.status_code == 200 and me.json()["counted"] is False
    assert client.get("/api/qep/analytics/permission", headers=H[E]).json()["counted"] is False
    with pytest.raises(cn.Refusal):
        cn.give_permission(users[K])
    assert not [m for m in _imports("agentic_core/religious_domain/counts.py") if m.startswith("agentic_core.ai")
                or "gateway" in m or "train" in m or "eval" in m], "C6: counts reach a model"
    csrc = _src("agentic_core/religious_domain/counts.py")
    writers = [f.name for f in ast.walk(ast.parse(csrc)) if isinstance(f, ast.FunctionDef)
               and any(isinstance(n, ast.Call) and getattr(n.func, "id", None) == "_change" for n in ast.walk(f))]
    #  G101 (FU-2893, rule 7): the week's snapshot is the one count kept, written by _weekly alone
    assert sorted(writers) == ["_weekly", "erase_person", "give_circle_consent", "give_permission",
                               "withdraw_circle_consent", "withdraw_permission"], ("C6: a count kept", writers)


def test_g48l_a_suspended_account_is_never_counted_and_a_circle_counts_in_an_institution_only_with_its_teachers_consent(
        client, monkeypatch, tmp_path):
    """G48 landing. S1 a suspended account is in no count, exactly as a review account or the demo learner (two of the six
    counted learners suspended: the circle says "too few to show"); lifting the suspension counts them again. S2 a
    circle attached to an institution (the institution's administrator's act, G46) is in none of that institution's
    counts until the circle's onboarded teacher consents; the institution's administrator cannot consent for the
    teacher (404, nothing written); the teacher's withdrawal takes the circle out again."""
    cn, cid, (E, X, L, K, V), users, H = _counts_world(client, monkeypatch, tmp_path)
    upath = tmp_path / "users.json"

    def suspend(names, on):
        us = json.loads(upath.read_text(encoding="utf-8"))
        for n in names:
            if on:
                us[n].update({"suspended": True, "suspended_by": "admin", "suspended_at": "2026-12-19T00:00:00Z"})
            else:
                for k in ("suspended", "suspended_by", "suspended_at"):
                    us[n].pop(k, None)
        upath.write_text(json.dumps(us), encoding="utf-8")

    #  S1
    url = f"/api/qep/analytics/circle/{cid}"
    assert client.get(url, headers=H[E]).json()["people_counted"]["shown"] is True
    suspend(L[:2], True)
    assert not {f"id-{w}" for w in L[:2]} & set(cn.countable()), "S1: a suspended account was counted"
    assert client.get(url, headers=H[E]).json()["people_counted"]["said"] == cn.TOO_FEW, "S1: suspended counted"
    suspend(L[:2], False)
    assert {f"id-{w}" for w in L[:6]} == set(cn.countable())

    #  S2 - an institution whose only people are the circle's six counted learners
    from agentic_core.religious_domain import institutions as ins
    assert ins.main(["make", "A made-up institution", "--admin", X, "--confirm", X, "--made-up"]) == 0
    dd = json.loads(ins._path().read_text(encoding="utf-8"))
    i = dd["institutions"][0]
    i["circles"].append({"circle_id": cid, "attached_on": "2026-12-15"})
    ins._path().write_text(json.dumps(dd), encoding="utf-8")
    iurl = f"/api/qep/analytics/institution/{i['id']}"
    assert client.get(iurl, headers=H[X]).json()["people_counted"]["said"] == cn.TOO_FEW, \
        "S2: a circle counted under an institution without its teacher's consent"
    pc = client.get("/api/v1/qep/admin/counts", headers=H["admin"]).json()["counts"]
    assert pc["people_in_an_institution"]["said"] == cn.TOO_FEW, pc
    before = cn._path().read_bytes()
    r = client.post("/api/qep/analytics/permission", json={"counted": True, "circle_id": cid}, headers=H[X])
    assert r.status_code == 404 and cn._path().read_bytes() == before, "S2: another consented for the teacher"
    r = client.post("/api/qep/analytics/permission", json={"counted": True, "circle_id": cid}, headers=H[E])
    assert r.status_code == 200 and r.json()["in_institution_counts"] is True, r.text[:300]
    assert client.get(iurl, headers=H[X]).json()["people_counted"] == {"shown": True, "count": 5, "said": "at least 5"}
    assert client.get(url, headers=H[E]).json()["people_counted"]["shown"] is True
    r = client.post("/api/qep/analytics/permission", json={"counted": False, "circle_id": cid}, headers=H[E])
    assert r.status_code == 200 and r.json()["in_institution_counts"] is False
    assert client.get(iurl, headers=H[X]).json()["people_counted"]["said"] == cn.TOO_FEW
    for w in L:
        assert w not in client.get(iurl, headers=H[X]).text


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1904 (P6.2 clause 5) - THE BAHASA DICTIONARY AND THE TRANSLATOR WORKFLOW
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_w1904_people_translate_a_named_person_reviews_no_sacred_text_enters_and_coverage_is_stated(
        client, monkeypatch, tmp_path):
    """W1904 (P6.2 clause 5). T1 a translator and a reviewer are named by the Owner's command alone, only the Owner's
    accounts while held, never one person both; T2 a translator proposes; text in Arabic script, a verse marker and a
    sacred key are refused (X10); a translator does not review; the named reviewer approves under their name; a return
    needs a note; T3 the dictionary exports for the Owner to commit; T4 coverage is stated for each locale and the
    register is what the dictionaries give; the Bahasa file holds no Arabic script; T5 no model is in the workflow;
    the public is held."""
    from agentic_core.religious_domain import translations as tr
    tag = uuid.uuid4().hex[:6]
    T, V, P = (f"g48{x}{tag}" for x in ("t", "v", "p"))
    users, H = _world(client, monkeypatch, tmp_path, review=(T, V), plain=(P,), admin=True)

    #  T1
    assert tr.main(["name-translator", P, "--locale", "ms", "--confirm", P]) == 1
    assert tr.main(["name-translator", T, "--locale", "xx", "--confirm", T]) == 1
    assert not tr._path().exists()
    assert tr.main(["name-translator", T, "--locale", "ms", "--confirm", T]) == 0
    assert tr.main(["name-reviewer", T, "--locale", "ms", "--confirm", T]) == 1
    assert tr.main(["name-reviewer", V, "--locale", "ms", "--confirm", V]) == 0

    #  T2
    url = "/api/v1/qep/translations/ms/proposals"
    for body in ({"key": "home.welcome", "text": "\u0645\u0631\u062d\u0628\u0627"},
                 {"key": "home.welcome", "text": "{{quran:1:1:1-4}}"},
                 {"key": "quran.verse", "text": "Selamat"}):
        r = client.post(url, json=body, headers=H[T])
        assert r.status_code == 422 and r.json()["detail"] == tr.SACRED, (body, r.text[:200])
    assert client.post(url, json={"key": "no.such.key", "text": "x"}, headers=H[T]).status_code == 404
    assert client.post(url, json={"key": "home.welcome", "text": "Selamat datang"}, headers=H[V]).status_code == 403
    p = client.post(url, json={"key": "home.welcome", "text": "Selamat datang"}, headers=H[T])
    assert p.status_code == 200 and p.json()["proposal"]["status"] == "proposed", p.text[:300]
    pid = p.json()["proposal"]["id"]
    rv = f"/api/v1/qep/translations/ms/proposals/{pid}/review"
    assert client.post(rv, json={"decision": "approve"}, headers=H[T]).status_code == 403
    assert client.post(rv, json={"decision": "approve"}, headers=H["admin"]).status_code == 403, "T2: not the reviewer"
    assert client.post(rv, json={"decision": "return"}, headers=H[V]).status_code == 422
    ok = client.post(rv, json={"decision": "approve"}, headers=H[V])
    assert ok.status_code == 200 and ok.json()["proposal"]["reviewed_by"] == V, ok.text[:300]
    assert tr.dictionary("ms") == {"home.welcome": "Selamat datang"}
    work = client.get("/api/v1/qep/translations/ms/work", headers=H[V]).json()
    assert work["as"] == "reviewer" and any(s["key"] == "home.welcome" and s["approved"] for s in work["strings"])
    assert not any(tr.is_sacred(s["key"], s["english"]) for s in work["strings"])

    #  T3
    out = tmp_path / "ms.json"
    assert tr.main(["export", "--locale", "ms", "--out", str(out)]) == 0
    assert json.loads(out.read_text(encoding="utf-8")) == {"home.welcome": "Selamat datang"}

    #  T4
    cov = client.get("/api/v1/qep/translations", headers=H[T])
    assert cov.status_code == 200, cov.text[:300]
    ms = next(x for x in cov.json()["locales"] if x["locale"] == "ms")
    assert ms["approved_here"] == 1 and ms["keys"] == json.loads(
        _src("apps/workstation-superapp/src/locales/ms.json")).__len__() and "%" not in str(ms["percent"])
    assert {x["locale"] for x in cov.json()["locales"]} >= {"ar", "es", "fr", "ms", "ur"}
    import subprocess
    chk = subprocess.run([sys.executable, str(ROOT / "scripts/locale_coverage.py"), "--check"], capture_output=True,
                         text=True)
    assert chk.returncode == 0, chk.stdout + chk.stderr
    assert not tr._ARABIC.search(_src("apps/workstation-superapp/src/locales/ms.json"))
    i18n = _src("apps/workstation-superapp/src/lib/i18n.tsx")
    assert "import msStrings from '../locales/ms.json'" in i18n and "Object.keys(ms).length ? { ms }" in i18n

    #  T5
    for f in ("agentic_core/religious_domain/translations.py", "scripts/locale_coverage.py"):
        assert not [m for m in _imports(f) if m.startswith("agentic_core.ai") or "gateway" in m
                    or "translat" in m or "llm" in m], f
        assert "query_meta" not in _src(f) and ".query(" not in _src(f), f
    assert client.get("/api/v1/qep/translations", headers=H[P]).status_code == 423
    roster = _src("docs/translation_roster.json")
    for n in (T, V, "@", '"admin"'):
        assert n not in roster, n


def test_g48r1_a_count_never_says_something_of_each_learner_and_no_sacred_text_enters_by_a_look_alike(
        client, monkeypatch, tmp_path):
    """G48 review 1. R1 (homogeneity) a circle of exactly five learners, every one counted: the teacher knows the five
    names, so a trouble spot "at least 5" said 2:255 was in each named learner's review cards; a passage or ayah is
    listed only when at least the minimum group shares it AND at least the minimum group does not. R2 with eleven
    counted, 2:255 (six share it, five do not) is listed and 1:1 (four) is not, nor an assignment all marked done;
    one withdrawal (four then do not) takes 2:255 out. R3 a proposal carrying Arabic script or a verse marker in disguise - an
    HTML or JSON escape, a Siyaq numeral, a marker split by a format character, in another case or spaced - is refused
    (X10)."""
    #  R1
    cn, cid, (E, X, L, K, V), users, H = _counts_world(client, monkeypatch, tmp_path, n_learners=5)
    j = client.get(f"/api/qep/analytics/circle/{cid}", headers=H[E]).json()
    assert j["people_counted"]["shown"] is True, j
    assert j["trouble_spots"] == [] and j["common_returns"] == [], ("R1: said of every named learner", j)

    #  R2
    monkeypatch.undo()
    (tmp_path / "r2").mkdir()
    cn, cid, (E, X, L, K, V), users, H = _counts_world(client, monkeypatch, tmp_path / "r2", n_learners=12)
    for w in L[6:11]:
        cn._change(lambda d, w=w: d["given"].append({"account": w, "account_id": f"id-{w}", "on": "2026-12-15"}))
    j = client.get(f"/api/qep/analytics/circle/{cid}", headers=H[E]).json()
    assert j["people_counted"]["count"] == 10, j["people_counted"]
    assert [x["ref"] for x in j["trouble_spots"]] == ["2:255"], j["trouble_spots"]
    assert j["common_returns"] == [], "R2: an assignment every learner marked done is said of each"
    cn.withdraw_permission(users[L[10]])
    j = client.get(f"/api/qep/analytics/circle/{cid}", headers=H[E]).json()
    assert j["people_counted"]["shown"] is True and j["trouble_spots"] == [], ("R2: all but four share it", j)

    #  R3
    from agentic_core.religious_domain import translations as tr
    for text in ("&#1576;&#1587;&#1605;", "&#x628;", "\\u0628\\u0633\\u0645", "Selamat " + chr(0x1EC71),
                 "{{Quran:1:1:1-4}}", "{{qu\u200bran:1:1:1-4}}", "{{ quran :1:1:1-4}}", "\u200f\u0628"):
        assert tr.is_sacred("home.welcome", text), ("R3: taken", text)
    assert not tr.is_sacred("home.welcome", "Selamat datang")
    tag = uuid.uuid4().hex[:6]
    T = f"g48t{tag}"
    monkeypatch.undo()
    (tmp_path / "r3").mkdir()
    users, H = _world(client, monkeypatch, tmp_path / "r3", review=(T,), admin=True)
    assert tr.main(["name-translator", T, "--locale", "ms", "--confirm", T]) == 0
    r = client.post("/api/v1/qep/translations/ms/proposals", json={"key": "home.welcome", "text": "&#1576;&#1587;"},
                    headers=H[T])
    assert r.status_code == 422 and r.json()["detail"] == tr.SACRED, r.text[:300]


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  G48 - THE HOLDS AND THE REGISTERS
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_g48_the_holds_and_registers_say_what_was_built_and_what_stays_held(client):
    """R1 H58, H59 and H60 added, built and sited (each site asks is_open for its own id), none released; R2 each new
    store in the retention register with its eraser; R3 the route census classes every new record-id route; R4 the
    round's files set none of the five switches and connect nowhere; R5 every new route says its content role."""
    from agentic_core import holds
    from agentic_core import route_inventory as ri
    from agentic_core.religious_domain import roles
    reg = holds.rows()
    sites = {"H58": "agentic_core/religious_domain/moderation.py",
             "H59": "agentic_core/religious_domain/moderation_assist.py",
             "H60": "agentic_core/religious_domain/translations.py"}
    for hid, f in sites.items():
        r = reg[hid]
        assert r["built"] is True and r["released_on"] is None and r["opens_for_review_accounts"] is True, hid
        assert r["site"]["file"] == f and r["site"]["check"] in _src(f) and f'is_open("{hid}", ' in _src(f), hid
    rr = {r["store"]: r for r in json.loads(_src("docs/RETENTION_REGISTER.json"))["stores"]}
    from agentic_core.auth import erase_person as _ep
    for s in ("qep_moderation.json", "qep_translations.json", "qep_count_permissions.json"):
        assert s in rr and s in _ep.HOOKS and "HOOKS" in rr[s]["erasure"]["method"], s
    census = {(r["method"], r["path"]): r for r in ri.id_census(client.app)}
    for k in (("POST", "/api/v1/qep/moderation/cases/{case_id}/decision"),
              ("POST", "/api/v1/qep/moderation/decisions/{decision_id}/appeal"),
              ("POST", "/api/v1/qep/moderation/appeals/{appeal_id}/decision"),
              ("POST", "/api/v1/qep/translations/{locale}/proposals/{proposal_id}/review"),
              ("GET", "/api/qep/analytics/circle/{circle_id}"),
              ("GET", "/api/qep/analytics/institution/{institution_id}")):
        assert census[k]["class"] == ri.DRIVEN, k
    for f in NEW_FILES:
        t = _src(f)
        for s in FIVE:
            assert not re.search(rf"(setenv|environ\[)\W*{s}", t), (f, s)
        for bad in ("httpx", "requests.", "urllib.request", "socket."):
            assert bad not in t, (f, bad)
    from fastapi.routing import APIRoute
    for r in client.app.routes:
        if isinstance(r, APIRoute) and r.path.startswith(("/api/v1/qep/", "/api/qep/")) and any(
                x in r.path for x in ("/moderation", "/translations", "/admin/counts", "/analytics/")):
            m = sorted(r.methods)[0]
            assert roles.role_of(m, r.path), (m, r.path)
