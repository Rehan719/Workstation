"""LANE-L W1810 (P5.18 clause 5) - premises: an agreement record holds the right to occupy as the document states it.

Built in lane L (the Owner's local session) beside the cloud's rounds; the cloud moves this guard into the spine at
integration. Its own copy of the spine's `client` fixture is here, so this file runs alone:
    python -m pytest integration_tests/test_lane_l_w1810.py -q
"""
import json
import os
import pathlib
import re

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
        import asyncio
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


def _strings(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for k, v in o.items():
            yield k
            yield from _strings(v)
    elif isinstance(o, list):
        for v in o:
            yield from _strings(v)


STAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")
#  what would state a right for someone: none of it is said outside the rows of the register, which are the
#  publisher's text as read
A_RIGHT = re.compile(r"right to (?:renew|a new tenancy)|security of tenure|is protected|protected tenancy|"
                     r"contracted out|entitled to (?:renew|a new)|may apply to the court|statutory renewal", re.I)


def test_w1810_a_right_to_occupy_is_recorded_as_the_document_states_it_each_term_against_its_clause(client, monkeypatch):
    """W1810 (P5.18 clause 5), driven through the routes on made-up parties.
    L0 with sign-in off a premises record is refused with the agreements' own reason, and nothing is kept.
    L1 each term is kept with the words entered, the clause it was read from, who and when; a term with no clause is
       refused; the kind is a licence, a lease or "not stated", never decided here; nothing is inferred: no term the
       person did not enter appears (a term entered alone leaves the kind not entered), and every word of the record
       is the person's or the route's own sentence.
    L2 the statute's row is shown with its read date beside the review's row, as the register holds them, and the
       answer states no right for anyone.
    L3 an approval names the premises record's hash; a change to the premises ends it, with why, and so does a first
       premises record entered after an approval; a change made from an old hash is refused; a second person reads
       nothing and changes nothing, as for no agreement.
    W  the Law page's agreements panel draws the premises panel, which calls the agreement routes only, from a fixture
       of the routes' own answers on made-up parties."""
    import uuid
    from datetime import datetime, timedelta, timezone
    import agentic_core.auth.core as _ac
    import agentic_core.api.agreements as _ag
    tag = uuid.uuid4().hex[:8]
    yday = (datetime.now(timezone.utc).date() - timedelta(days=1)).isoformat()

    def stored():
        p = _ag._path(_ag.AGREEMENTS)
        return p.read_text(encoding="utf-8") if p.exists() else ""

    #  L0. sign-in off: refused with the agreements' own reason
    monkeypatch.setenv("AUTH_ENABLED", "false")
    typed = f"W1810 off {tag}"
    off = client.post("/api/v1/agreements/agr-anything/premises", json={"term": {"as_stated": typed, "clause": "1"}})
    assert off.status_code == 403 and off.json()["detail"] == _ag.NOT_KEPT, (off.status_code, off.text[:300])
    assert client.put("/api/v1/agreements/agr-anything/premises", json={
        "from_hash": "sha256:x", "term": {"as_stated": typed, "clause": "1"}}).status_code == 403
    assert typed not in stored()

    #  signed in: a first person and a second
    monkeypatch.setenv("AUTH_ENABLED", "true")
    who = {k: f"w1810-{k}-{tag}" for k in ("one", "two")}
    users = _ac._load_users()
    for name in who.values():
        users[name] = {"user_id": name, "username": name, "hashed_password": _ac._pwd_ctx.hash("pw12345678"),
                       "role": "user", "created_at": "2026-11-29T00:00:00Z", "api_keys": []}
    _ac._save_users(users)
    H = {}
    for k, name in who.items():
        tok = client.post("/api/v1/auth/token", data={"username": name, "password": "pw12345678"})
        assert tok.status_code == 200, tok.text[:200]
        H[k] = {"Authorization": "Bearer " + tok.json()["access_token"]}
    one, two = H["one"], H["two"]

    def party(body):
        r = client.post("/api/v1/agreements/parties", headers=one, json=body)
        assert r.status_code == 200, r.text[:300]
        return r.json()["party"]["id"]
    landlord = party({"kind": "registered_body", "name": f"W1810 Made-up Landlord Ltd {tag}",
                      "registered_on": "a made-up register (W1810)", "registered_number": f"W1810-{tag}",
                      "read_from": "the made-up register's page for it (W1810)", "read_on": yday})
    occupier = party({"kind": "person", "name": f"Bo W1810-Madeup {tag}",
                      "read_from": "the made-up draft's signature block (W1810)", "read_on": yday})

    def draft(title):
        r = client.post("/api/v1/agreements", headers=one, json={
            "title": title, "text": f"{title}: a made-up text of an occupation agreement ({tag}).",
            "parties": [{"party_id": landlord, "role": "grantor"}, {"party_id": occupier, "role": "occupier"}]})
        assert r.status_code == 200, r.text[:300]
        return r.json()
    a = draft(f"W1810 made-up premises {tag}")
    aid = a["id"]
    assert a["premises"] == {"recorded": False, "said": _ag.PREMISES_NONE, "names": _ag.PREMISES_NAMES}, a["premises"]

    def premises(body, h=one, method="post", on=None):
        return getattr(client, method)(f"/api/v1/agreements/{on or aid}/premises", headers=h, json=body)

    #  L1. each term with its words, its clause, who and when
    given = {"kind": {"as_stated": "lease", "clause": "clause 1.1"},
             "term": {"as_stated": f"five years from 1 March 2026 ({tag})", "clause": "clause 2"},
             "break": {"as_stated": "the occupier may end it on the third anniversary on six months' notice",
                       "clause": "clause 9"},
             "repair": {"as_stated": "the occupier keeps the inside in repair", "clause": "clause 5.2"},
             "insurance": {"as_stated": "the grantor insures the building", "clause": "clause 6"},
             "consent_for_use": {"as_stated": "use as offices only, other uses with the grantor's consent",
                                 "clause": "clause 4"}}
    refused = [
        ({"term": {"as_stated": "ten years"}}, "The clause the term was read from is needed"),
        ({"term": {"as_stated": "ten years", "clause": "  "}}, "The clause the term was read from is needed"),
        ({"kind": {"as_stated": "lease"}}, "The clause licence or lease was read from is needed"),
        ({"kind": {"as_stated": "a tenancy at will", "clause": "1"}}, "is none of them"),
        ({"rent": {"as_stated": "made-up rent", "clause": "3"}}, "'rent' is not part of it"),
        ({"term": "ten years"}, "is entered as the document states it ('as_stated') and the clause"),
        ({"term": {"as_stated": "ten years", "clause": "2", "means": "a lease"}}, "('clause') only"),
        ({}, "No term was given"),
        ({**given, "from_hash": "sha256:x"}, "a change to one is sent with PUT"),
    ]
    for body, words in refused:
        r = premises(body)
        assert r.status_code == 400 and words in r.json()["detail"], (body, r.status_code, r.text[:300])
    row = next(x for x in json.loads(stored()) if x.get("id") == aid)
    assert "premises" not in row and "premises_history" not in row, "a refused premises record was kept"
    r = premises(given)
    assert r.status_code == 200, r.text[:300]
    rec = r.json()["premises"]
    assert rec["recorded"] is True and rec["version"] == 1 and rec["hash"].startswith("sha256:")
    assert list(rec["terms"]) == [k for k in _ag.PREMISES_FIELDS if k in given], rec["terms"]
    for k, v in given.items():
        t = rec["terms"][k]
        assert set(t) == {"as_stated", "clause", "entered_by", "entered_at"}, t
        assert (t["as_stated"], t["clause"], t["entered_by"]) == (v["as_stated"], v["clause"], who["one"]), t
        assert STAMP.fullmatch(t["entered_at"]), t
    assert rec["not_entered"] == ["consent_for_alteration"] and rec["not_entered_said"] == _ag.PREMISES_NOT_ENTERED
    assert rec["basis"] == _ag.PREMISES_BASIS
    #  every word of the record (the review's and the statute's rows apart) is the person's or the route's own
    own = ({v for t in given.values() for v in t.values()} | {who["one"], rec["hash"], _ag.PREMISES_NOT_ENTERED,
           _ag.PREMISES_BASIS, _ag.NO_RENEWAL_RIGHT} | set(_ag.PREMISES_FIELDS) | set(_ag.PREMISES_NAMES.values())
           | {"recorded", "version", "hash", "terms", "not_entered", "not_entered_said", "names", "history", "basis",
              "renewal", "rows", "as_stated", "clause", "entered_by", "entered_at"})
    stray = [s for s in _strings({k: v for k, v in rec.items() if k != "renewal"} | {"renewal": {
        k: v for k, v in rec["renewal"].items() if k != "rows"}}) if s not in own and not STAMP.fullmatch(s)]
    assert stray == [], ("the premises record says something the person did not enter and the route does not say", stray)
    assert premises(given).status_code == 409, "a second premises record was entered over the first"
    #  a term entered alone: the kind is not inferred from it
    b = draft(f"W1810 made-up term only {tag}")
    alone = premises({"term": {"as_stated": "a term of ten years certain", "clause": "clause 3"}}, on=b["id"])
    assert alone.status_code == 200, alone.text[:300]
    p_alone = alone.json()["premises"]
    assert list(p_alone["terms"]) == ["term"] and "kind" in p_alone["not_entered"], (
        "a term the person did not enter appears: the kind was inferred from the term", p_alone["terms"])
    assert "lease" not in json.dumps(p_alone["terms"]), p_alone["terms"]
    #  "not stated" is a kind the document can have, entered against where it was looked for
    ns = premises({"kind": {"as_stated": "Not stated", "clause": "the whole document read"}}, on=draft(
        f"W1810 made-up not stated {tag}")["id"])
    assert ns.status_code == 200 and ns.json()["premises"]["terms"]["kind"]["as_stated"] == "not stated", ns.text[:300]

    #  L2. the statute's row beside the review's, as the register holds them; no right stated
    reg = {r["id"]: r for r in json.loads((ROOT / "docs/SOURCES.json").read_text(encoding="utf-8"))["rows"]}
    rows = rec["renewal"]["rows"]
    assert [x["id"] for x in rows] == list(_ag.RENEWAL_ROWS) == ["lta-1954-part-2", "lawcom-business-tenancies-renewal"]
    for x in rows:
        assert x["read_on"] == reg[x["id"]]["read_on"] and x["page"] == reg[x["id"]]["page"], x
        assert x["stands"] == reg[x["id"]]["status"] == "current" and x["recently_checked"] in (True, False), x
        assert "status" not in x, "a row is shown with a key an agreement answer never carries"
    statute = rows[0]
    assert statute["kind"] == "statute" and statute["page"].startswith("https://www.legislation.gov.uk/")
    assert any("1954 Part II" in n for n in statute["names"]) and "read by heading" in statute["not_read"]
    assert rows[1]["names"] and reg["lawcom-business-tenancies-renewal"]["kind"] == "law reform project"
    assert rec["renewal"]["basis"] == _ag.NO_RENEWAL_RIGHT and "states no renewal right" in _ag.NO_RENEWAL_RIGHT
    whole = r.json()
    said = [s for s in _strings({k: v for k, v in whole.items() if k != "premises"}
                                | {"premises": {k: v for k, v in rec.items() if k != "renewal"}}
                                | {"renewal": rec["renewal"]["basis"]})]
    assert not [s for s in said if A_RIGHT.search(s)], [s for s in said if A_RIGHT.search(s)]

    #  L3. an approval names the premises hash; a change to the premises ends it, with why
    h1 = rec["hash"]
    ap = client.post(f"/api/v1/agreements/{aid}/approve", headers=one, json={"hash": whole["current"]["hash"]})
    assert ap.status_code == 200, ap.text[:300]
    fact = ap.json()["facts"][2]
    assert fact["recorded"] is True and fact["premises_hash"] == h1, fact
    stale = premises({"from_hash": "sha256:" + "0" * 64, "repair": {"as_stated": "x", "clause": "5"}}, method="put")
    assert stale.status_code == 409 and "not the version this change was made from" in stale.json()["detail"]
    same = premises({"from_hash": h1, "repair": given["repair"]}, method="put")
    assert same.status_code == 400 and "as it stands" in same.json()["detail"], same.text[:300]
    assert premises({"repair": given["repair"]}, method="put").status_code == 409, "a change with no hash was kept"
    ch = premises({"from_hash": h1, "repair": {"as_stated": "the grantor keeps the structure in repair",
                                               "clause": "clause 5.1"}}, method="put")
    assert ch.status_code == 200, ch.text[:300]
    c = ch.json()
    p2 = c["premises"]
    assert p2["version"] == 2 and p2["hash"] != h1 and p2["terms"]["repair"]["clause"] == "clause 5.1"
    assert {k: p2["terms"][k] for k in given if k != "repair"} == {k: rec["terms"][k] for k in given if k != "repair"}
    assert [h["hash"] for h in p2["history"]] == [h1], p2["history"]
    assert c["facts"][2]["recorded"] is False, "a change to the premises left the approval of the earlier ones standing"
    ended = c["facts"][2]["ended_approvals"]
    assert len(ended) == 1 and "the premises record changed" in ended[0]["ended_because"] and (
        p2["hash"] in ended[0]["ended_because"] and h1 in ended[0]["ended_because"]), ended
    #  a first premises record entered after an approval ends it too
    d = draft(f"W1810 made-up approved first {tag}")
    assert client.post(f"/api/v1/agreements/{d['id']}/approve", headers=one,
                       json={"hash": d["current"]["hash"]}).status_code == 200
    late = premises({"term": {"as_stated": "a made-up term", "clause": "2"}}, on=d["id"]).json()
    assert late["facts"][2]["recorded"] is False and "a premises record was entered" in (
        late["facts"][2]["ended_approvals"][0]["ended_because"]), late["facts"][2]
    #  a second person: as for no agreement
    assert client.get(f"/api/v1/agreements/{aid}", headers=two).status_code == 404
    for method, body in (("post", {"term": {"as_stated": "w1810 two", "clause": "1"}}),
                         ("put", {"from_hash": p2["hash"], "term": {"as_stated": "w1810 two", "clause": "1"}})):
        r2 = premises(body, h=two, method=method)
        assert r2.status_code == 404 and r2.json()["detail"] == f"No agreement record {aid} was found.", r2.text[:300]
    assert tag not in json.dumps(client.get("/api/v1/agreements", headers=two).json())
    assert "w1810 two" not in stored()
    #  after its end nothing is added
    assert client.post(f"/api/v1/agreements/{b['id']}/ended", headers=one, json={"on": yday, "how": "made-up end"}
                       ).status_code == 200
    gone = premises({"from_hash": p_alone["hash"], "break": {"as_stated": "x", "clause": "9"}}, method="put",
                    on=b["id"])
    assert gone.status_code == 409 and "end is recorded" in gone.json()["detail"], gone.text[:300]

    #  W. the panel, its wiring and its fixture
    src = ROOT / "apps/workstation-superapp/src"
    agp = (src / "components/AgreementsPanel.tsx").read_text(encoding="utf-8")
    assert "import PremisesPanel from './law/PremisesPanel';" in agp and agp.count("<PremisesPanel ") == 1
    pp = (src / "components/law/PremisesPanel.tsx").read_text(encoding="utf-8")
    assert set(re.findall(r"/api/v\d+/[\w/{}.-]*", pp)) == {"/api/v1/agreements"}, re.findall(r"/api/v\d+/[\w/{}.-]*", pp)
    assert "apiJson(" in pp and "fetch(" not in pp and "axios" not in pp
    for routes_own in ("{premises.said}", "{premises.basis}", "{premises.not_entered_said}", "{premises.renewal.basis}",
                       "{row.not_read}"):
        assert routes_own in pp, routes_own
    test = (src / "components/law/PremisesPanel.test.tsx").read_text(encoding="utf-8")
    assert "import PremisesPanel from './PremisesPanel';" in test and "import AgreementsPanel from '../AgreementsPanel';" in test
    fx = json.loads((src / "components/law/PremisesPanel.fixture.json").read_text(encoding="utf-8"))
    bodies = [v["body"] for v in fx.values() if isinstance(v, dict) and isinstance(v.get("body"), dict)
              and isinstance(v["body"].get("premises"), dict)]
    assert len(bodies) >= 4, len(bodies)
    for bd in bodies:
        pr = bd["premises"]
        if pr["recorded"]:
            assert [x["id"] for x in pr["renewal"]["rows"]] == list(_ag.RENEWAL_ROWS) and (
                pr["renewal"]["basis"] == _ag.NO_RENEWAL_RIGHT), bd["id"]
            assert all(set(t) == {"as_stated", "clause", "entered_by", "entered_at"} for t in pr["terms"].values())
        assert all("W1810" in p["party"]["name"] for p in bd["parties"]), "a party in the fixture is not made up"
