"""G46 (merged round "Identity: the teacher role and institutions, an outside sign-in held, launch from an institution's
platform held": W1901 (P6.1 clauses 3-4), P6.1 clause 2 (W1900's unbuilt half) and W1922 (P6.12); rows FU-2821 and
FU-2832). One guard per absorbed brief (test_w1901_, test_w1900_g46_ for clause 2, test_w1922_) and the round's own
(test_g46_). Sign-in on in this process only (monkeypatch), made-up accounts and stores in each test's own folder. The
outside identity provider and the learning platform are stand-ins in this process (an httpx transport; loopback
literals only): nothing connects outward, no switch is set outside monkeypatch, nothing is approved, released or
deleted."""
from __future__ import annotations

import ast
import base64
import hashlib
import json
import pathlib
import re
import sys
import time
import urllib.parse
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import _w1729_owner_record, client  # noqa: E402,F401

EXTERNAL = "AI_ALLOW_" + "EXTERNAL"
FIVE = ("AUTH_ENABLED", "SELF_SERVE_SIGNUP", EXTERNAL, "REAL_MONEY_ENABLED", "SOLE_TRADER_PACK_ENABLED")
PW = "g46 a made-up password"
LOOP = "https://127.0.0.1:9"                      # the stand-ins' address: a loopback literal, never reached


# ── the made-up people ────────────────────────────────────────────────────────────────────────────────────────────
def _world(client, monkeypatch, tmp_path, tag, review=(), plain=(), child=(), admin=False):
    """This test's own users store, review-use count, circle, consent, teachers', institutions', outside sign-in and
    launch stores; sign-in on (this process only). review: the Owner's review accounts (adult); plain: ordinary
    adults; child: a made-up child's review account. Returns {name: headers}."""
    from agentic_core.auth import core, review_accounts as ra, second_factor as sf
    from agentic_core.religious_domain import circle as ci, consent as co, institutions as ins, teachers as te
    from agentic_core.auth import outside_signin as osi
    from agentic_core.integrations import lti_launch as lti
    store = tmp_path / "users.json"
    monkeypatch.setattr(core, "_USER_STORE", store)
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    monkeypatch.setattr(ra, "uses_path", lambda: tmp_path / "review_uses.json")
    monkeypatch.setattr(ci, "_path", lambda: tmp_path / "qep_circle.json")
    monkeypatch.setattr(ci, "_recordings_dir", lambda: tmp_path / "qep_circle_recordings")
    monkeypatch.setattr(co, "_path", lambda name: tmp_path / name)
    monkeypatch.setattr(te, "_path", lambda: tmp_path / "qep_teachers.json")
    monkeypatch.setattr(ins, "_path", lambda: tmp_path / "qep_institutions.json")
    monkeypatch.setattr(osi, "_path", lambda: tmp_path / "outside_signin.json")
    monkeypatch.setattr(lti, "_path", lambda: tmp_path / "qep_launch_nonces.json")
    monkeypatch.setattr(sf, "required", lambda u: False)      # the console's reads without enrolling a factor here
    for s in FIVE[1:]:
        monkeypatch.delenv(s, raising=False)
    monkeypatch.delenv("OUTSIDE_SIGNIN_ENABLED", raising=False)
    monkeypatch.delenv("QEP_LAUNCH_ENABLED", raising=False)
    monkeypatch.setenv("AUTH_ENABLED", "true")
    h = core._pwd_ctx.hash(PW)
    users = {}
    for n in review:
        users[n] = {"username": n, "user_id": f"id-{n}", "role": "user", "hashed_password": h, "api_keys": [],
                    "created_at": "2026-12-13T00:00:00Z", "account_kind": "owner-review",
                    "review_made_by": core.REVIEW_MADE_BY, "review_mode": "adult"}
    for n in plain:
        users[n] = {"username": n, "user_id": f"id-{n}", "role": "user", "hashed_password": h, "api_keys": [],
                    "created_at": "2026-12-13T00:00:00Z"}
    for n in child:
        users[n] = {"username": n, "user_id": f"id-{n}", "role": "user", "hashed_password": h, "api_keys": [],
                    "created_at": "2026-12-13T00:00:00Z", "account_kind": "owner-review",
                    "review_made_by": core.REVIEW_MADE_BY, "review_mode": "child"}
    if admin:
        users["admin"] = {"username": "admin", "user_id": f"g46-admin-{tag}", "role": "admin", "hashed_password": h,
                          "password_source": "owner-set", "api_keys": [], "created_at": "2026-12-13T00:00:00Z"}
    store.write_text(json.dumps(users), encoding="utf-8")
    H = {}
    for n in users:
        if n in child:
            continue
        r = client.post("/api/v1/auth/token", data={"username": n, "password": PW})
        assert r.status_code == 200, (n, r.text[:300])
        H[n] = {"Authorization": f"Bearer {r.json()['access_token']}"}
    return H


def _opt_in(client, H):
    h = client.get("/api/v1/qep/consent", headers=H).json()["wording_hash"]
    r = client.post("/api/v1/qep/consent/opt-in", json={"wording_hash": h}, headers=H)
    assert r.status_code == 200, r.text[:300]


def _bytes(p):
    return p.read_bytes() if p.exists() else None


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1901 (P6.1 clause 3) - THE TEACHER ROLE
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def _teacher_world(client, monkeypatch, tmp_path):
    from agentic_core.religious_domain import circle as ci
    tag = uuid.uuid4().hex[:6]
    E, A, B, X, L, P = (f"g46{x}{tag}" for x in ("e", "a", "b", "x", "l", "p"))
    H = _world(client, monkeypatch, tmp_path, tag, review=(E, A, B, X, L), plain=(P,), admin=True)
    _w1729_owner_record("qep-optin-wording")
    for x in (A, B, L):
        _opt_in(client, H[x])
    assert ci.main(["name-educator", E, "--confirm", E]) == 0
    assert client.post("/api/v1/qep/circle", headers=H[E]).status_code == 200
    for x in (A, B):
        assert client.post("/api/v1/qep/circle/learners", json={"account": x}, headers=H[E]).status_code == 200
    return ci, (E, A, B, X, L, P), H


def test_w1901_a_teacher_is_onboarded_by_the_owners_command_and_sees_only_their_own_circles(client, monkeypatch,
                                                                                         tmp_path):
    """W1901 (P6.1 clause 3). T1 the onboarding is the Owner's command alone (no route reaches onboard; a name not
    typed again, a learner, an account that is not the named educator and a second record are refused, nothing
    written); the record says who named the teacher and on what basis; T2 the teacher's view is the teacher's own
    circles: a circle planted in the store for another educator (with its own learner) is never shown, and its id is
    answered as an id that names nothing; a learner, the public and a child are refused; T3 the second educator is
    held (H11) with what opens it, the cap untouched; T4 the administrator's console reads the record; a user does
    not; T5 the erasure takes the record."""
    from fastapi.routing import APIRoute
    from agentic_core.app_mvp import app as _app
    from agentic_core.religious_domain import teachers as te

    ci, (E, A, B, X, L, P), H = _teacher_world(client, monkeypatch, tmp_path)

    #  T1. THE OWNER'S COMMAND ALONE
    src = (ROOT / "agentic_core/religious_domain/teachers.py").read_text(encoding="utf-8")
    assert re.findall(r"\bonboard\(", src) == ["onboard(", "onboard("] and "rec = onboard(a.account" in src
    for p in (ROOT / "agentic_core").rglob("*.py"):
        if p.name != "teachers.py":
            assert "teachers.onboard" not in p.read_text(encoding="utf-8", errors="replace"), p
    assert not [r.path for r in _app.routes if isinstance(r, APIRoute) and "/qep" in r.path and "onboard" in r.path]
    assert client.get("/api/v1/qep/teacher", headers=H[E]).status_code == 404, "a teacher before onboarding"
    assert te.main(["onboard", E, "--named-by", "the Owner", "--basis", "made up", "--confirm", E + "x"]) == 1
    assert not te._path().exists()
    for who in (A, X):
        assert te.main(["onboard", who, "--named-by", "the Owner", "--basis", "made up", "--confirm", who]) == 1
    assert not te._path().exists(), "T1: a learner or an account not named the educator was onboarded"
    with pytest.raises(te.Refusal) as no:
        te.onboard(E, "the Owner", "   ")
    assert no.value.status == 422
    basis = "a made-up basis: the Owner heard them teach a made-up circle"
    assert te.main(["onboard", E, "--named-by", "the Owner", "--basis", basis, "--confirm", E]) == 0
    rec = json.loads(te._path().read_text(encoding="utf-8"))["onboarding"]
    assert [(r["account"], r["named_by"], r["basis"], r["recorded_by"]) for r in rec] == [
        (E, "the Owner", basis, te.COMMAND)] and re.fullmatch(r"\d{4}-\d{2}-\d{2}", rec[0]["recorded_on"])
    before = te._path().read_bytes()
    assert te.main(["onboard", E, "--named-by", "someone else", "--basis", "again", "--confirm", E]) == 1
    assert te._path().read_bytes() == before, "T1: a second record, or the first changed"

    #  T2. THE TEACHER'S OWN CIRCLES ONLY
    mine = client.get("/api/v1/qep/teacher", headers=H[E])
    assert mine.status_code == 200, mine.text[:300]
    j = mine.json()
    assert j["as"] == "teacher" and j["onboarding"]["named_by"] == "the Owner" and j["onboarding"]["basis"] == basis
    assert j["content_role"] == "platform"
    assert len(j["circles"]) == 1 and sorted(j["circles"][0]["learners"]) == sorted([A, B])
    own = j["circles"][0]["circle_id"]
    #  another educator's circle, with its own learner, planted in the store (as test_w1777_ L4 plants one)
    d = json.loads(ci._path().read_text(encoding="utf-8"))
    d["educators"].append({"account": X, "account_id": f"id-{X}", "named_on": "2026-12-13", "named_by": ci.COMMAND})
    other = "c-" + "0" * 15 + "1"
    d["circles"].append({"id": other, "educator": X, "educator_id": f"id-{X}", "made_on": "2026-12-13",
                         "learners": [{"account": L, "account_id": f"id-{L}", "added_on": "2026-12-13"}]})
    ci._path().write_text(json.dumps(d), encoding="utf-8")
    j2 = client.get("/api/v1/qep/teacher", headers=H[E])
    assert j2.status_code == 200 and L not in j2.text and other not in j2.text, "T2: another circle's learner shown"
    one = client.get(f"/api/v1/qep/teacher/circles/{own}", headers=H[E])
    assert one.status_code == 200 and sorted(one.json()["circle"]["learners"]) == sorted([A, B]), one.text[:300]
    assert one.json()["content_roles"] == {"facts": "learner_record", "instruction": "educator_words"}
    theirs = client.get(f"/api/v1/qep/teacher/circles/{other}", headers=H[E])
    none_ = client.get("/api/v1/qep/teacher/circles/c-000000000000dead", headers=H[E])
    assert (theirs.status_code, theirs.json()) == (none_.status_code, none_.json()) == (404, {"detail": te.NOT_FOUND})
    assert L not in theirs.text
    #  X is named in the planted store but never onboarded: not a teacher, so reads no circle, its own included
    assert client.get(f"/api/v1/qep/teacher/circles/{other}", headers=H[X]).status_code == 404
    for who in (A, B, L):
        r = client.get("/api/v1/qep/teacher", headers=H[who])
        assert r.status_code == 404 and r.json()["detail"] == te.NOT_A_TEACHER, (who, r.text[:200])
        assert client.get(f"/api/v1/qep/teacher/circles/{own}", headers=H[who]).status_code == 404
    pub = client.get("/api/v1/qep/teacher", headers=H[P])
    assert pub.status_code == 423 and pub.json()["detail"] == ci.HELD

    #  T3. THE SECOND EDUCATOR, HELD
    from agentic_core import holds
    se = j["second_educator"]
    assert se["held"] is True and se["hold"] == "H11" and se["cap"] == 1
    assert se["opens_when"] == holds.row("H11")["opens_to_the_public_when"]
    assert se["said"] in (te.SECOND_HELD, te.SECOND_REVIEW)
    held_store = ci._path().read_bytes()
    assert ci.main(["name-educator", B, "--confirm", B]) == 1 and ci._path().read_bytes() == held_store, "T3: cap"
    csrc = (ROOT / "agentic_core/religious_domain/circle.py").read_text(encoding="utf-8")
    assert csrc.count("EDUCATOR_CAP = 1 ") == 1 and csrc.count("CIRCLE_CAP = 1 ") == 1

    #  T4. THE CONSOLE READS THE RECORD; NO ONE ELSE
    con = client.get("/api/v1/qep/admin/identity", headers=H["admin"])
    assert con.status_code == 200, con.text[:300]
    assert [t["account"] for t in con.json()["teachers"]] == [E] and con.json()["teachers"][0]["basis"] == basis
    assert client.get("/api/v1/qep/admin/identity", headers=H[A]).status_code == 403

    #  T5. THE ERASURE
    from agentic_core.auth import erase_person as _ep
    mod, fn = _ep.HOOKS["qep_teachers.json"][2].split(":")
    assert getattr(__import__(mod, fromlist=["x"]), fn)(E, None) == 1
    assert json.loads(te._path().read_text(encoding="utf-8"))["onboarding"] == []


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1901 (P6.1 clause 4) - AN INSTITUTION AS ITS OWN SPACE
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def _two_institutions(client, monkeypatch, tmp_path):
    from agentic_core.religious_domain import institutions as ins
    tag = uuid.uuid4().hex[:6]
    M, N, Q, R, P = (f"g46{x}{tag}" for x in ("m", "n", "q", "r", "p"))
    K = f"g46k{tag}"
    H = _world(client, monkeypatch, tmp_path, tag, review=(M, N, Q, R), plain=(P,), child=(K,))
    assert ins.main(["make", "A made-up institution", "--admin", M, "--confirm", M, "--made-up"]) == 0
    assert ins.main(["make", "A second made-up institution", "--admin", N, "--confirm", N, "--made-up"]) == 0
    d = json.loads(ins._path().read_text(encoding="utf-8"))
    i1, i2 = (i["id"] for i in d["institutions"])
    return ins, (M, N, Q, R, P, K), (i1, i2), H


def test_w1901_an_institution_is_its_own_adults_only_space_and_another_institution_reads_none_of_it(client, monkeypatch,
                                                                                                tmp_path):
    """W1901 (P6.1 clause 4). I1 an institution is made by the Owner's command only (no route makes one); it is
    adults-only and free; I2 its administrator adds an adult member; a child's account, a reviewer's and an unknown
    name are refused; I3 a second institution's administrator, a member of neither and the public read nothing of the
    first: the same 404 as an id that names nothing, the same for adding and attaching, the store's bytes unchanged;
    a member who is not the administrator adds no one; I4 a circle is attached only when its educator is a member; I5
    the erasure keeps the institution (never deleted), its administrator shown as erased."""
    from fastapi.routing import APIRoute
    from agentic_core.app_mvp import app as _app
    ins, (M, N, Q, R, P, K), (i1, i2), H = _two_institutions(client, monkeypatch, tmp_path)

    #  I1. THE OWNER'S COMMAND; ADULTS ONLY AND FREE
    src = (ROOT / "agentic_core/religious_domain/institutions.py").read_text(encoding="utf-8")
    assert re.findall(r"\bmake\(", src) == ["make(", "make("] and "inst = make(a.name" in src
    for r in _app.routes:
        if isinstance(r, APIRoute) and "/institutions" in r.path:
            assert r.path.startswith("/api/v1/qep/institutions") and "POST" not in r.methods or r.path.endswith(
                ("/members", "/circles")), r.path
            assert "DELETE" not in r.methods and "PUT" not in r.methods, ("I5: a route removes or rewrites", r.path)
    d = json.loads(ins._path().read_text(encoding="utf-8"))
    assert all(i["adults_only"] is True and i["free"] is True and i["made_by"] == ins.COMMAND and i["made_up"]
               for i in d["institutions"])
    assert ins.main(["make", "a child's", "--admin", K, "--confirm", K]) == 1, "I1: a child administers"
    #  an id is random hex, which can spell "fee": the ids' values are left out, every field's name and other value read
    paid = lambda x: re.search(r"price|fee|amount|subscription|wst", re.sub(r'"(?:in|id)-[0-9a-z]+"', '"id"', json.dumps(x)), re.I)  # noqa: E731
    assert not paid(d), "I1: not free"
    assert not paid({"id": "in-8b1aa649444a4fee"}) and paid({"id": "in-8b1a", "fee": 1}) and paid({"id": "in-8b1a", "note": "a fee"})

    #  I2. MEMBERS: ADULTS ONLY
    ok = client.post(f"/api/v1/qep/institutions/{i1}/members", json={"account": Q}, headers=H[M])
    assert ok.status_code == 200 and ok.json()["added"]["account"] == Q, ok.text[:300]
    for bad in (K, f"g46-nobody-{uuid.uuid4().hex[:4]}"):
        r = client.post(f"/api/v1/qep/institutions/{i1}/members", json={"account": bad}, headers=H[M])
        assert r.status_code == 404 and r.json()["detail"] == ins.NO_SUCH_ACCOUNT, (bad, r.text[:200])
    pub_add = client.post(f"/api/v1/qep/institutions/{i1}/members", json={"account": P}, headers=H[M])
    assert pub_add.status_code == 409 and pub_add.json()["detail"] == ins.MEMBER_HELD
    again = client.post(f"/api/v1/qep/institutions/{i1}/members", json={"account": Q}, headers=H[M])
    assert again.status_code == 409

    #  I3. ISOLATION BETWEEN INSTITUTIONS
    before = ins._path().read_bytes()
    for who in (N, R):
        a = client.get(f"/api/v1/qep/institutions/{i1}", headers=H[who])
        z = client.get("/api/v1/qep/institutions/in-00000000deadbeef", headers=H[who])
        assert (a.status_code, a.json()) == (z.status_code, z.json()) == (404, {"detail": ins.NOT_FOUND}), who
        assert M not in a.text and Q not in a.text
        a = client.post(f"/api/v1/qep/institutions/{i1}/members", json={"account": R}, headers=H[who])
        z = client.post("/api/v1/qep/institutions/in-00000000deadbeef/members", json={"account": R}, headers=H[who])
        assert (a.status_code, a.json()) == (z.status_code, z.json()) == (404, {"detail": ins.NOT_FOUND}), who
        a = client.post(f"/api/v1/qep/institutions/{i1}/circles", json={"circle_id": "c-x"}, headers=H[who])
        assert a.status_code == 404 and a.json()["detail"] == ins.NOT_FOUND
        lst = client.get("/api/v1/qep/institutions", headers=H[who])
        assert lst.status_code == 200 and i1 not in lst.text, who
    assert ins._path().read_bytes() == before, "I3: a second person's call wrote"
    mem = client.post(f"/api/v1/qep/institutions/{i1}/members", json={"account": R}, headers=H[Q])
    assert mem.status_code == 403 and mem.json()["detail"] == ins.NOT_ADMIN
    seen = client.get(f"/api/v1/qep/institutions/{i1}", headers=H[Q])
    assert seen.status_code == 200 and seen.json()["institution"]["as"] == "member"
    assert seen.json()["institution"]["adults_only"] is True and seen.json()["content_role"] == "platform"
    assert [x["institution_id"] for x in client.get("/api/v1/qep/institutions", headers=H[N]).json()[
        "institutions"]] == [i2]
    pub = client.get(f"/api/v1/qep/institutions/{i1}", headers=H[P])
    assert pub.status_code == 423 and pub.json()["detail"] == ins.HELD

    #  I4. CIRCLES: A MEMBER'S ONLY
    from agentic_core.religious_domain import circle as ci
    d = {k: [] for k in ci.PARTS}
    d["educators"] = [{"account": Q, "account_id": f"id-{Q}", "named_on": "2026-12-13", "named_by": ci.COMMAND}]
    d["circles"] = [{"id": "c-000000000000aaaa", "educator": Q, "educator_id": f"id-{Q}", "made_on": "2026-12-13",
                     "learners": []},
                    {"id": "c-000000000000bbbb", "educator": R, "educator_id": f"id-{R}", "made_on": "2026-12-13",
                     "learners": []}]
    ci._path().write_text(json.dumps(d), encoding="utf-8")
    no = client.post(f"/api/v1/qep/institutions/{i1}/circles", json={"circle_id": "c-000000000000bbbb"}, headers=H[M])
    assert no.status_code == 404 and no.json()["detail"] == ins.NO_CIRCLE
    yes = client.post(f"/api/v1/qep/institutions/{i1}/circles", json={"circle_id": "c-000000000000aaaa"}, headers=H[M])
    assert yes.status_code == 200, yes.text[:300]

    #  I5. NOTHING DELETED
    assert ins.erase_person(Q) == 1 and ins.erase_person(M) == 1
    d = json.loads(ins._path().read_text(encoding="utf-8"))
    one = next(i for i in d["institutions"] if i["id"] == i1)
    assert one["administrator"] == ins.ERASED and one["members"] == [] and one["circles"] and len(d["institutions"]) == 2


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  P6.1 CLAUSE 2 (W1900's unbuilt half) - OUTSIDE SIGN-IN, HELD (H10), WITH A STAND-IN PROVIDER IN THIS PROCESS
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def _rsa():
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    priv = k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                           serialization.NoEncryption()).decode()
    pub = k.public_key().public_bytes(serialization.Encoding.PEM,
                                      serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    return priv, pub


class _StandInProvider:
    """The outside identity provider, stood in at the sender's httpx transport (nothing is reached). It records every
    request it is sent, and answers a code it issued with an id token signed by its own key."""

    ISS = LOOP + "/issuer"
    CLIENT = "g46-made-up-client"

    def __init__(self):
        self.priv, self.pub = _rsa()
        self.codes = {}
        self.sent = []
        self.override = None
        self.redirect = False

    def authorize(self, url, sub, extra=None):
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        code = uuid.uuid4().hex
        self.codes[code] = {"sub": sub, "nonce": q["nonce"], "challenge": q["code_challenge"], **(extra or {})}
        return q, code

    def id_token(self, claims, alg="RS256", key=None):
        from jose import jwt
        return jwt.encode(claims, key or self.priv, algorithm=alg)

    def handler(self, request):
        import httpx
        form = dict(urllib.parse.parse_qsl(request.content.decode()))
        self.sent.append({"url": str(request.url), "form": form, "headers": dict(request.headers)})
        if self.redirect:
            return httpx.Response(302, headers={"location": LOOP + "/elsewhere"})
        c = self.codes.pop(form.get("code"), None)
        v = form.get("code_verifier", "")
        if c is None or base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest()).decode().rstrip("=") != \
                c["challenge"]:
            return httpx.Response(400, json={"error": "invalid_grant"})
        now = int(time.time())
        claims = {"iss": self.ISS, "aud": self.CLIENT, "sub": c["sub"], "nonce": c["nonce"], "iat": now,
                  "exp": now + 300, "email": c.get("email", "acct" + chr(64) + "example.invalid"),
                  "email_verified": True, "name": "g46 a made-up name"}
        claims.update(c.get("claims") or {})
        tok = self.override(claims) if self.override else self.id_token(claims)
        return httpx.Response(200, json={"id_token": tok, "token_type": "Bearer", "access_token": "x"})


def _open_outside(monkeypatch, tmp_path, stand):
    import httpx
    from agentic_core import holds
    from agentic_core.auth import outside_signin as osi
    key = tmp_path / "provider_key.pem"
    key.write_text(stand.pub, encoding="utf-8")
    for k, v in {"OIDC_ISSUER": stand.ISS, "OIDC_CLIENT_ID": stand.CLIENT, "OIDC_CLIENT_SECRET": "g46-made-up-secret",
                 "OIDC_AUTHORIZE_URL": LOOP + "/authorize", "OIDC_TOKEN_URL": LOOP + "/token",
                 "OIDC_REDIRECT_URI": LOOP + "/api/v1/auth/outside/callback",
                 "OIDC_PROVIDER_KEY_FILE": str(key)}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setenv(osi.SWITCH, "true")
    real = holds.released
    monkeypatch.setattr(holds, "released", lambda hid: True if hid == "H10" else real(hid))
    monkeypatch.setattr(osi, "sender", lambda: osi.Sender(httpx.MockTransport(stand.handler), loopback_for_tests=True))
    return osi


def _cb(client, osi, code, state, headers=None, bind=True):
    cookies = None if bind else {}
    if not bind:
        client.cookies.clear()
    return client.get("/api/v1/auth/outside/callback", params={"code": code, "state": state}, headers=headers or {},
                      cookies=cookies)


def test_w1900_g46_outside_sign_in_is_held_twice_and_shown_only_in_this_process_with_a_stand_in_provider(
        client, monkeypatch, tmp_path):
    """P6.1 clause 2 (H10). O1 held: with the switch off, a provider configured or not, every route but the status
    answers 423 (HELD, saying what opens it) and nothing is kept; the switch on without the Owner's release is held;
    H10 never opens for a review account; O2 shown here with the stand-in: an adult links by their own signed-in act,
    then signs in; the provider is sent exactly the authorisation and token fields and nothing of the account; O3
    replay: a used state, a state from another browser, a token with another nonce and a used nonce are refused; O4
    an open redirect is refused at the start; O5 linking by email alone: an unlinked subject whose email claim matches
    an account's email signs no one in; O6 adults only; O7 the token is verified (another key, HS256, another audience
    or issuer, an expired token refused); O8 the sender: no loopback but through the tests' parameter, no redirect
    followed, its own fields only."""
    import httpx
    from agentic_core import holds
    from agentic_core.auth import outside_signin as osi
    tag = uuid.uuid4().hex[:6]
    A, B, C, Rv = (f"g46o{x}{tag}" for x in ("a", "b", "c", "r"))
    K = f"g46ok{tag}"
    H = _world(client, monkeypatch, tmp_path, tag, review=(Rv,), plain=(A, B, C), child=(K,), admin=True)

    #  O1. HELD
    st = client.get("/api/v1/auth/outside/status").json()
    assert st["held"] is True and st["switch_on"] is False and st["opens_for_review_accounts"] is False
    assert st["opens_when"] == holds.row("H10")["opens_to_the_public_when"]
    for m, p, h in (("GET", "/api/v1/auth/outside/start", {}), ("POST", "/api/v1/auth/outside/link", H[A]),
                    ("GET", "/api/v1/auth/outside/callback", {}), ("POST", "/api/v1/auth/outside/unlink", H[A])):
        r = client.request(m, p, headers=h, json={} if m == "POST" and p.endswith("link") else None)
        assert r.status_code == 423 and r.json()["detail"] == osi.HELD, (p, r.status_code, r.text[:200])
    assert not osi._path().exists(), "O1: a held route kept something"
    stand = _StandInProvider()
    key = tmp_path / "k.pem"
    key.write_text(stand.pub, encoding="utf-8")
    monkeypatch.setenv(osi.SWITCH, "true")
    for k in osi.SETTINGS:
        monkeypatch.setenv(k, str(key) if k.endswith("KEY_FILE") else LOOP + "/x")
    assert client.get("/api/v1/auth/outside/start").status_code == 423, "O1: the switch alone opened it"
    review_user = {"username": Rv, "user_id": f"id-{Rv}"}
    assert holds.is_open("H10", review_user) is False and "H10" in holds.NEVER_OPENS
    assert client.get("/api/v1/auth/outside/start", headers=H[Rv]).status_code == 423
    monkeypatch.delenv(osi.SWITCH)

    #  O2. SHOWN WITH THE STAND-IN: LINK, THEN SIGN IN
    osi = _open_outside(monkeypatch, tmp_path, stand)
    sub_a = f"g46-subject-{tag}-a"
    r = client.post("/api/v1/auth/outside/link", json={"return_to": "/settings"}, headers=H[A])
    assert r.status_code == 200, r.text[:300]
    q, code = stand.authorize(r.json()["authorize_url"], sub_a)
    assert tuple(q) == osi.AUTHORIZE_FIELDS and q["scope"] == "openid" and q["client_id"] == stand.CLIENT
    assert A not in r.json()["authorize_url"] and f"id-{A}" not in r.json()["authorize_url"]
    linked = _cb(client, osi, code, q["state"], H[A])
    assert linked.status_code == 200 and linked.json()["linked"] is True, linked.text[:300]
    sent = stand.sent[-1]
    assert sorted(sent["form"]) == sorted(osi.TOKEN_FIELDS) and sent["url"] == LOOP + "/token"
    assert not any(A in v or f"id-{A}" in v for v in json.dumps(stand.sent).split('"')), "O2: the account was sent"
    r = client.get("/api/v1/auth/outside/start", params={"return_to": "/qep"})
    q, code = stand.authorize(r.json()["authorize_url"], sub_a)
    signed = _cb(client, osi, code, q["state"])
    assert signed.status_code == 200 and signed.json()["return_to"] == "/qep", signed.text[:300]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {signed.json()['access_token']}"})
    assert me.status_code == 200 and me.json().get("username") == A, me.text[:200]
    store = osi._path().read_text(encoding="utf-8")
    assert sub_a not in store and "example.invalid" not in store and "made-up name" not in store

    #  O3. REPLAY
    n_sent = len(stand.sent)
    again = _cb(client, osi, code, q["state"])
    assert again.status_code == 400 and again.json()["detail"] == osi.BAD_STATE and len(stand.sent) == n_sent
    r = client.get("/api/v1/auth/outside/start")
    q, code = stand.authorize(r.json()["authorize_url"], sub_a)
    other_browser = _cb(client, osi, code, q["state"], bind=False)
    assert other_browser.status_code == 400 and len(stand.sent) == n_sent, "O3: a state from another browser"
    r = client.get("/api/v1/auth/outside/start")
    q, code = stand.authorize(r.json()["authorize_url"], sub_a, {"claims": {"nonce": "g46-another-nonce"}})
    wrong = _cb(client, osi, code, q["state"])
    assert wrong.status_code == 401 and wrong.json()["detail"] == osi.BAD_TOKEN
    osi._use_nonce("g46-a-made-up-nonce", time.time() + 60)
    with pytest.raises(osi.Refusal) as rep:
        osi._use_nonce("g46-a-made-up-nonce", time.time() + 60)
    assert rep.value.status == 409 and rep.value.detail == osi.REPLAYED
    assert client.get("/api/v1/auth/outside/callback", params={"code": "x", "state": "g46-never-issued"}
                      ).status_code == 400

    #  O4. NO OPEN REDIRECT
    for bad in ("//elsewhere.invalid/x", "https://elsewhere.invalid/", "/\\elsewhere", "/../x", "javascript:x", "x"):
        r = client.get("/api/v1/auth/outside/start", params={"return_to": bad})
        assert r.status_code == 422 and r.json()["detail"] == osi.BAD_RETURN, (bad, r.status_code)

    #  O5. NEVER BY EMAIL ALONE
    from agentic_core.auth import core
    users = core._load_users()
    users[B]["email"] = "acct" + chr(64) + "example.invalid"
    core._save_users(users)
    r = client.get("/api/v1/auth/outside/start")
    q, code = stand.authorize(r.json()["authorize_url"], f"g46-subject-{tag}-b")
    by_mail = _cb(client, osi, code, q["state"])
    assert by_mail.status_code == 404 and by_mail.json()["detail"] == osi.NOT_LINKED and "access_token" not in \
        by_mail.text
    src = (ROOT / "agentic_core/auth/outside_signin.py").read_text(encoding="utf-8")
    assert '"email"' not in src and "'email'" not in src, "O5: the module reads an email claim"

    #  O6. ADULTS ONLY
    for who in ("admin",):
        r = client.post("/api/v1/auth/outside/link", json={}, headers=H[who])
        assert r.status_code == 403 and r.json()["detail"] == osi.NOT_ADULT
    assert osi._adult_refusal(core._load_users()[K]) == osi.NOT_ADULT, "O6: a child's account"
    r = client.post("/api/v1/auth/outside/link", json={}, headers=H[C])
    q, code = stand.authorize(r.json()["authorize_url"], f"g46-subject-{tag}-c")
    hijack = _cb(client, osi, code, q["state"], H[B])
    assert hijack.status_code == 403 and hijack.json()["detail"] == osi.LINK_SAME, "O6: a link finished by another"

    #  O7. THE TOKEN VERIFIED
    priv2, _ = _rsa()
    for bad in (lambda c: stand.id_token(c, key=priv2), lambda c: stand.id_token(c, alg="HS256", key="g46-secret"),
                lambda c: stand.id_token({**c, "aud": "g46-another-client"}),
                lambda c: stand.id_token({**c, "iss": LOOP + "/another"}),
                lambda c: stand.id_token({**c, "exp": int(time.time()) - 10, "iat": int(time.time()) - 400})):
        stand.override = bad
        r = client.get("/api/v1/auth/outside/start")
        q, code = stand.authorize(r.json()["authorize_url"], sub_a)
        v = _cb(client, osi, code, q["state"])
        assert v.status_code == 401 and "access_token" not in v.text, v.text[:200]
    stand.override = None

    #  O8. THE SENDER
    p = osi.provider()
    form = {k: "x" for k in osi.TOKEN_FIELDS}
    with pytest.raises(osi.Refusal):
        osi.Sender(httpx.MockTransport(stand.handler)).token(p, form)                 # loopback without the parameter
    with pytest.raises(osi.Refusal):
        osi.Sender(httpx.MockTransport(stand.handler), loopback_for_tests=True).token(p, {**form, "name": A})
    stand.redirect = True
    with pytest.raises(osi.Refusal):
        osi.Sender(httpx.MockTransport(stand.handler), loopback_for_tests=True).token(p, form)
    stand.redirect = False
    plain = osi.Provider(p.issuer, p.client_id, p.client_secret, p.authorize_url, "http://elsewhere.invalid/token",
                         p.redirect_uri, p.key_pem)
    with pytest.raises(osi.Refusal):
        osi.Sender(httpx.MockTransport(stand.handler)).token(plain, form)
    #  the switch off again, the release and the provider standing: held
    monkeypatch.delenv(osi.SWITCH)
    r = client.get("/api/v1/auth/outside/start")
    assert r.status_code == 423 and r.json()["detail"] == osi.HELD, "O1: the switch is not read"
    tree = ast.parse(src)
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "attr", "") in (
        "Client", "AsyncClient", "urlopen", "create_connection", "request", "get", "post", "stream")
        and getattr(getattr(n.func, "value", None), "id", "") in ("httpx", "urllib", "socket", "requests", "client")]
    assert len(calls) == 2, ("O8: the one sender is the one outbound call", [ast.dump(c)[:80] for c in calls])
    assert "loopback_for_tests" in src and "getenv" not in src[src.index("class Sender"):src.index("def sender()")]


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1922 (P6.12) - LAUNCH FROM AN INSTITUTION'S LEARNING PLATFORM, HELD (H19)
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def _launch_token(priv, iss, aud, dep, nonce=None, **extra):
    from jose import jwt
    now = int(time.time())
    ns = LOOP + "/lti/claim/"
    claims = {"iss": iss, "aud": aud, "sub": "g46-platform-user", "nonce": nonce or uuid.uuid4().hex, "iat": now,
              "exp": now + 300, ns + "deployment_id": dep, ns + "message_type": "LtiResourceLinkRequest",
              ns + "version": "1.3.0", "name": "g46 a made-up learner name",
              "email": "learner" + chr(64) + "example.invalid", ns + "roles": ["Learner"]}
    claims.update(extra)
    return jwt.encode(claims, priv, algorithm="RS256")


def test_w1922_a_launch_is_verified_launch_only_held_off_and_never_replayed(client, monkeypatch, tmp_path):
    """W1922 (P6.12; H19). L1 off: with the switch off every launch is refused, before anything is read; L2 held: the
    switch on, the public is answered 423; L3 a review account with a made-up institution launches: the answer is
    where they land, launch only, nothing sent back and nothing of the message's person kept or answered; L4 the same
    message again is refused (replay); L5 no institution registration, another key, HS256, an expired message,
    another deployment and another message type are refused; L6 a child is refused; L7 no outbound call: the module
    imports nothing that reaches out, and a launch with every outbound door broken still answers."""
    import socket
    import httpx
    from agentic_core.integrations import lti_launch as lti
    ins, (M, N, Q, R, P, K), (i1, i2), H = _two_institutions(client, monkeypatch, tmp_path)
    priv, pub = _rsa()
    pem = tmp_path / "platform.pem"
    pem.write_text(pub, encoding="utf-8")
    iss, aud, dep = LOOP + "/platform", "g46-made-up-tool", "g46-deployment-1"
    assert ins.main(["launch-key", i1, "--issuer", iss, "--client-id", aud, "--deployment-id", dep,
                     "--key-file", str(pem)]) == 0
    tok = _launch_token(priv, iss, aud, dep)

    #  L1. OFF
    r = client.post("/api/v1/qep/launch", data={"id_token": tok}, headers=H[M])
    assert r.status_code == 403 and r.json()["detail"] == lti.OFF
    assert not lti._path().exists()
    monkeypatch.setenv(lti.SWITCH, "true")
    #  L2. HELD FOR THE PUBLIC AND WITH NO ONE SIGNED IN
    for h in (H[P], {}):
        r = client.post("/api/v1/qep/launch", data={"id_token": tok}, headers=h)
        assert r.status_code == 423 and r.json()["detail"] == lti.HELD, r.text[:200]
    assert not lti._path().exists()
    #  L3. A REVIEW ACCOUNT, A MADE-UP INSTITUTION
    ok = client.post("/api/v1/qep/launch", data={"id_token": tok}, headers=H[M])
    assert ok.status_code == 200, ok.text[:300]
    j = ok.json()
    assert j["launched"] and j["launch_only"] and j["sent_back"] == "nothing" and j["institution"]["institution_id"] \
        == i1 and j["institution"]["made_up"] is True and j["content_role"] == "platform"
    for canary in ("made-up learner name", "example.invalid", "g46-platform-user", "Learner"):
        assert canary not in ok.text and canary not in lti._path().read_text(encoding="utf-8"), canary
    #  L3b. (G46 review 2) A REAL INSTITUTION IS HELD FOR A REVIEW ACCOUNT TOO: H19 opens for review with a made-up
    #  institution only, until the Owner's dated release
    assert ins.main(["make", "A real institution", "--admin", N, "--confirm", N]) == 0
    real = next(i["id"] for i in ins._read()["institutions"] if i["made_up"] is False)
    iss3, aud3 = LOOP + "/real-platform", "g46-real-tool"
    assert ins.main(["launch-key", real, "--issuer", iss3, "--client-id", aud3, "--deployment-id", dep,
                     "--key-file", str(pem)]) == 0
    before = lti._path().read_text(encoding="utf-8")
    r = client.post("/api/v1/qep/launch", data={"id_token": _launch_token(priv, iss3, aud3, dep)}, headers=H[M])
    assert r.status_code == 423 and r.json()["detail"] == lti.HELD, r.text[:200]
    assert lti._path().read_text(encoding="utf-8") == before, "L3b: a held launch kept a nonce"
    #  L4. REPLAY
    again = client.post("/api/v1/qep/launch", data={"id_token": tok}, headers=H[M])
    assert again.status_code == 409 and again.json()["detail"] == lti.REPLAYED
    #  L5. VERIFIED
    priv2, _ = _rsa()
    ns = LOOP + "/lti/claim/"
    for bad, want in ((_launch_token(priv, LOOP + "/another-platform", aud, dep), 404),
                      (_launch_token(priv2, iss, aud, dep), 401),
                      (__import__("jose").jwt.encode({"iss": iss, "aud": aud, "nonce": "n", "iat": int(time.time()),
                                                      "exp": int(time.time()) + 60}, "g46-k", algorithm="HS256"), 401),
                      (_launch_token(priv, iss, aud, dep, iat=int(time.time()) - 900, exp=int(time.time()) - 600), 401),
                      (_launch_token(priv, iss, aud, "g46-another-deployment"), 401),
                      (_launch_token(priv, iss, aud, dep, **{ns + "message_type": "LtiDeepLinkingRequest"}), 401)):
        r = client.post("/api/v1/qep/launch", data={"id_token": bad}, headers=H[M])
        assert r.status_code == want, (want, r.status_code, r.text[:200])
        if want == 404:
            assert r.json()["detail"] == lti.NO_INSTITUTION
    #  L6. A CHILD
    with pytest.raises(lti.Refusal) as ch:
        lti.launch(_launch_token(priv, iss, aud, dep), {"username": K, "user_id": f"id-{K}", "review_mode": "child"})
    assert ch.value.status in (403, 423)
    #  L7. NO OUTBOUND CALL
    src = (ROOT / "agentic_core/integrations/lti_launch.py").read_text(encoding="utf-8")
    mods = {a.name for n in ast.walk(ast.parse(src)) if isinstance(n, (ast.Import, ast.ImportFrom))
            for a in getattr(n, "names", [])} | {n.module for n in ast.walk(ast.parse(src))
                                                 if isinstance(n, ast.ImportFrom) and n.module}
    assert not mods & {"httpx", "requests", "urllib.request", "socket", "aiohttp", "http.client", "smtplib"}, mods

    def _no(*a, **k):
        raise AssertionError("an outbound call during a launch")
    monkeypatch.setattr(socket, "create_connection", _no)
    monkeypatch.setattr(socket.socket, "connect", _no)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", _no)
    r = client.post("/api/v1/qep/launch", data={"id_token": _launch_token(priv, iss, aud, dep)}, headers=H[M])
    assert r.status_code == 200, r.text[:200]
    assert "lti-ags" not in src and "nrps" not in src.lower() and "lineitem" not in src.lower(), "L7: a passback"


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  G46 - THE REGISTERS AND THE SWITCHES
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_g46_review1_a_held_launch_opens_a_made_up_institution_only_and_a_multi_audience_token_needs_its_azp(
        client, monkeypatch, tmp_path):
    """G46 review 1. R1 (H19) before the Owner's release a review account's launch opens a made-up institution only:
    a launch whose registration names a real institution is answered held (423), nothing kept; R2 (H10) an id token
    for several audiences without this client as its authorised party signs no one in."""
    from agentic_core.integrations import lti_launch as lti
    ins, (M, N, Q, R, P, K), (i1, i2), H = _two_institutions(client, monkeypatch, tmp_path)
    assert ins.main(["make", "A real institution, made up here", "--admin", Q, "--confirm", Q]) == 0
    i3 = json.loads(ins._path().read_text(encoding="utf-8"))["institutions"][-1]["id"]
    priv, pub = _rsa()
    pem = tmp_path / "platform.pem"
    pem.write_text(pub, encoding="utf-8")
    iss, aud, dep = LOOP + "/platform-r1", "g46-made-up-tool-r1", "g46-deployment-r1"
    assert ins.main(["launch-key", i3, "--issuer", iss, "--client-id", aud, "--deployment-id", dep,
                     "--key-file", str(pem)]) == 0
    monkeypatch.setenv(lti.SWITCH, "true")
    for h in (H[M], H[Q]):
        r = client.post("/api/v1/qep/launch", data={"id_token": _launch_token(priv, iss, aud, dep)}, headers=h)
        assert r.status_code == 423 and r.json()["detail"] == lti.HELD, ("R1: a real institution launched", r.text[:200])
    assert not lti._path().exists(), "R1: a held launch kept a nonce"

    from agentic_core.auth import outside_signin as osi
    tag = uuid.uuid4().hex[:6]
    A = f"g46r{tag}"
    H2 = _world(client, monkeypatch, tmp_path, tag, plain=(A,))
    stand = _StandInProvider()
    osi = _open_outside(monkeypatch, tmp_path, stand)
    sub = f"g46-subject-{tag}-r"
    r = client.post("/api/v1/auth/outside/link", json={}, headers=H2[A])
    q, code = stand.authorize(r.json()["authorize_url"], sub)
    assert _cb(client, osi, code, q["state"], H2[A]).status_code == 200
    for extra, want in (({"aud": [stand.CLIENT, "g46-another-client"]}, 401),
                        ({"aud": [stand.CLIENT, "g46-another-client"], "azp": stand.CLIENT}, 200)):
        r = client.get("/api/v1/auth/outside/start")
        q, code = stand.authorize(r.json()["authorize_url"], sub, {"claims": extra})
        v = _cb(client, osi, code, q["state"])
        assert v.status_code == want, ("R2", extra, v.text[:200])
        assert ("access_token" in v.text) is (want == 200)


def test_g46_the_holds_switches_and_registers_say_what_was_built_and_what_stays_held(client):
    """R1 H10, H11, H19 sited and H55 added (each site asks is_open for its own id; H10 never opens for review); R2
    the two switches off by default, named in DEPLOYMENT.md, among contain.SWITCHES and protected; set nowhere in the
    tree; R3 each new store in the retention register with its eraser; R4 the route census classes every new record-id
    route; R5 the five switches are untouched by the round's files."""
    from agentic_core import holds, retention
    from agentic_core import route_inventory as ri
    from agentic_core.sandbox import contain
    reg = holds.rows()
    sites = {"H10": "agentic_core/auth/outside_signin.py", "H11": "agentic_core/religious_domain/teachers.py",
             "H19": "agentic_core/integrations/lti_launch.py", "H55": "agentic_core/religious_domain/institutions.py"}
    for hid, f in sites.items():
        r = reg[hid]
        assert r["site"]["file"] == f and r["site"]["check"] in (ROOT / f).read_text(encoding="utf-8"), hid
        assert f'is_open("{hid}", ' in (ROOT / f).read_text(encoding="utf-8") and r["released_on"] is None, hid
    #  CHANGED ON PURPOSE (2026-12-19, merged round G49, W1909; P6.5 clause 2): H11's more circles are built (circle.py
    #  more_circles asks it too), held and on for review accounts only; a second educator is still named by no one
    assert reg["H10"]["built"] and reg["H19"]["built"] and reg["H55"]["built"] and reg["H11"]["built"] is True
    assert reg["H10"]["opens_for_review_accounts"] is False and holds.stays_held(reg["H10"])
    dep = (ROOT / "docs/DEPLOYMENT.md").read_text(encoding="utf-8")
    pp = json.loads((ROOT / "docs/PROTECTED_PATHS.json").read_text(encoding="utf-8"))
    for s in ("OUTSIDE_SIGNIN_ENABLED", "QEP_LAUNCH_ENABLED"):
        assert f"| `{s}` | off (unset) |" in dep and s in contain.SWITCHES and s in {x["name"] for x in pp["settings"]}
        for p in list(ROOT.glob("*.env*")) + list((ROOT / "deploy").rglob("*")) + [ROOT / "docker-compose.yml",
                                                                                  ROOT / "Dockerfile"]:
            if p.is_file():
                assert f"{s}=true" not in p.read_text(encoding="utf-8", errors="replace").replace(" ", ""), (s, p)
    rr = {r["store"]: r for r in json.loads((ROOT / "docs/RETENTION_REGISTER.json").read_text(encoding="utf-8"))[
        "stores"]}
    for s in ("qep_teachers.json", "qep_institutions.json", "outside_signin.json", "qep_launch_nonces.json"):
        assert s in rr, s
    from agentic_core.auth import erase_person as _ep
    for s in ("qep_teachers.json", "qep_institutions.json", "outside_signin.json"):
        assert s in _ep.HOOKS and "HOOKS" in rr[s]["erasure"]["method"], s
    census = {(r["method"], r["path"]): r for r in ri.id_census(client.app)}
    for k in (("GET", "/api/v1/qep/teacher/circles/{circle_id}"), ("GET", "/api/v1/qep/institutions/{institution_id}"),
              ("POST", "/api/v1/qep/institutions/{institution_id}/members"),
              ("POST", "/api/v1/qep/institutions/{institution_id}/circles")):
        assert census[k]["class"] == ri.DRIVEN, k
    for f in sites.values():
        t = (ROOT / f).read_text(encoding="utf-8")
        for s in FIVE:
            assert not re.search(rf"(setenv|environ\[)\W*{s}", t), (f, s)
