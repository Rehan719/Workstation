"""G14 (merged round "Records and decisions": M43 W1796, W1797 + FU-2088, FU-2258; M46 W1798, W1832; M47 W1830, W1831;
D09 W2411, W2412) - the edit census, the acts that cannot be undone, the decision cards, one source per fact, and the
entity's design. One guard per absorbed brief (test_g14_w<id>_), FU-2088's beside W1796's. Nothing here flips a
switch (sign-in is set by monkeypatch, for the test process only), sends anything or connects outward; no AI approves,
decides or ratifies anything; no entity is deleted. The rendered legs run where the frontend's runner is installed."""
from __future__ import annotations

import asyncio
import importlib
import json
import pathlib
import re
import socket
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "apps/workstation-superapp/src"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
PLANT = "w1796_not_a_field"


def _read(rel: str) -> str:
    return (ROOT / rel).read_bytes().decode("utf-8").replace("\r\n", "\n")


def _code(rel: str) -> str:
    text = _read(rel)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return "\n".join(re.sub(r"(?<![:'\"`])//.*$", "", ln) for ln in text.splitlines())


def _vitest(rel: str, tmp_path, n: int):
    sys.path.insert(0, str(ROOT / "integration_tests"))
    from test_mvp_spine import _m02_vitest
    cases = _m02_vitest(ROOT, rel, "", tmp_path)
    if cases is not None:
        assert len(cases) == n and set(cases.values()) == {"passed"}, (rel, cases)
    return cases


@pytest.fixture(scope="module")
def g14_client():
    from fastapi.testclient import TestClient as _TC
    from agentic_core.app_mvp import app
    from agentic_core.organism import heartbeat as _hb
    with _TC(app, raise_server_exceptions=True) as c:
        async def _stop():
            _hb.heartbeat.stop()
            t = _hb.heartbeat._task
            if t is not None and not t.done():
                t.cancel()
                await asyncio.wait({t})
            w = [x for x in list(getattr(_hb.heartbeat, "_job_workers", {}).values()) if not x.done()]
            if w:
                await asyncio.wait(w, timeout=120)
        c.portal.call(_stop)
        yield c


def _people(client, monkeypatch, tmp_path, tag, users=("one", "two"), admins=("adm",)):
    """A made-up users store, sign-in on by monkeypatch for this test only."""
    from agentic_core.auth import core
    if not core._AUTH_DEPS_OK:
        pytest.skip("auth crypto deps not installed")
    store = tmp_path / f"{tag}_users.json"
    monkeypatch.setattr(core, "_USER_STORE", store)
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    run = uuid.uuid4().hex[:6]
    pw = f"{tag} a made-up password {run}"
    full = {k: f"{tag}-{k}-{run}" for k in tuple(users) + tuple(admins)}
    store.write_text(json.dumps({
        "admin": {"user_id": f"{tag}-admin-{run}", "username": "admin", "role": "admin", "password_source": "owner-set",
                  "hashed_password": core._pwd_ctx.hash(f"{tag} the admin's made-up password {run}"),
                  "created_at": "2026-12-12T00:00:00Z", "api_keys": []},
        **{n: {"user_id": f"{n}-id", "username": n, "role": "admin" if k in admins else "user",
               "hashed_password": core._pwd_ctx.hash(pw), "created_at": "2026-12-12T00:00:00Z", "api_keys": []}
           for k, n in full.items()}}), encoding="utf-8")
    monkeypatch.setenv("AUTH_ENABLED", "true")

    def sign_in(k):
        t = client.post("/api/v1/auth/token", data={"username": full[k], "password": pw})
        assert t.status_code == 200, (k, t.status_code, t.text[:200])
        return {"Authorization": f"Bearer {t.json()['access_token']}"}
    return full, sign_in


def _routes(methods):
    from fastapi.routing import APIRoute
    from agentic_core.app_mvp import app
    out = {}
    for r in app.routes:
        if isinstance(r, APIRoute):
            for m in r.methods & set(methods):
                out[f"{m} {r.path}"] = r
    return out


# ── W1796 (M43; P5.14 clause 5) and FU-2088 ─────────────────────────────────────────────────────────────────────────
def test_g14_w1796_every_edit_refuses_a_field_it_does_not_take(g14_client, tmp_path):
    """P5.14 clause 5: "an edit that names a field the record does not hold is refused and says which field". Held:
    L1 THE CENSUS IS THE MOUNTED EDITS: every mounted PATCH and PUT is a row of _strict_models.EDIT_ROUTES and every
       row is mounted; each row says how it refuses, whether it names the field (and why not), the guard, who entered
       it and when (a machine never edits a record without its edit in the census, saying who and when);
    L2 A MODEL ROW REFUSES BY ITS MODEL: the route's body model forbids extras, and a body carrying a planted field is
       refused naming it (the model driven, and the route driven where nothing is asked before the body);
    L3 A HANDLER ROW REFUSES IN ITS HANDLER: its validator, given the planted field, refuses, naming it where the row
       says it names it; a no_body row takes no body;
    L4 THE LISTING'S EDIT: a field a listing does not hold, and one an edit never changes (creator_id), are refused by
       name and nothing changes; a clean edit is kept with its time."""
    from fastapi import HTTPException
    from agentic_core.api._strict_models import EDIT_ROUTES
    client = g14_client
    mounted = _routes({"PATCH", "PUT"})
    assert set(mounted) == set(EDIT_ROUTES), ("the edit census is not the mounted edits",
                                              sorted(set(mounted) ^ set(EDIT_ROUTES)))
    for key, row in EDIT_ROUTES.items():
        assert row["refuses"] in ("model", "handler", "no_body") and row["by"] and re.fullmatch(r"\d{4}-\d\d-\d\d", row["on"])
        assert row["driven_by"] == "test_g14_w1796_every_edit_refuses_a_field_it_does_not_take", key
        assert row["named"] or row.get("why_not_named"), (key, "a refusal that does not name the field says why")
        r = mounted[key]
        bf = r.body_field
        model = getattr(getattr(bf, "field_info", None), "annotation", None) if bf is not None else None
        if row["refuses"] == "model":
            assert getattr(model, "model_config", {}).get("extra") == "forbid", (key, "its model drops a field")
            from pydantic import ValidationError
            with pytest.raises(ValidationError) as e:
                model.model_validate({PLANT: 1})
            assert PLANT in str(e.value) and "xtra" in str(e.value), key
        elif row["refuses"] == "no_body":
            assert bf is None, (key, "a no_body row takes a body")
        else:
            mod, fn = row["validator"].split(":")
            f = getattr(importlib.import_module(mod), fn)
            try:
                if fn == "_only":
                    from agentic_core.api.agreements import TextChange
                    f(TextChange(**{"text": "x", PLANT: 1}), "A change to the text")
                    said = None
                elif fn in ("_premises_terms", "_equipment_terms"):
                    from agentic_core.api import agreements as _ag
                    req = (_ag.PremisesRequest if fn == "_premises_terms" else _ag.EquipmentRequest)(**{PLANT: {"as_stated": "x", "clause": "1"}})
                    f(req)
                    said = None
                elif fn == "declare":
                    f("vsb-0000000000", {PLANT: "x"}, "w1796")
                    said = None
                elif fn == "read_fields":
                    fields, problems = f({PLANT: 1})
                    said = " ".join(problems)
                    assert fields is None or problems, key
                elif fn == "_placement":
                    f(json.dumps({"surah": 1, "ayah_from": 1, "ayah_to": 1, PLANT: 1}).encode())
                    said = None
                else:
                    f({PLANT: 1})
                    said = None
            except HTTPException as e:
                said = json.dumps(e.detail)
            except Exception as e:          # noqa: BLE001 - ProfileRefused and its kin
                said = f"{getattr(e, 'field', '')} {e}"
            assert said is not None, (key, "the planted field was not refused")
            if fn != "read_fields":
                assert (PLANT in said) == bool(row["named"]), (key, row["named"], said[:200])
            else:
                assert "field(s) a lesson does not have" in said and PLANT not in said, said
    #  L2 live: the routes this round made strict, driven with nothing asked before the body
    for method, path, body in (("PUT", "/api/v1/resources/compositions/w1796x", {"name": "n", PLANT: 1}),
                               ("PUT", "/api/v1/resources/swarm/w1796x", {"name": "n", PLANT: 1}),
                               ("PUT", "/api/v1/user/profile", {"about_you": "w1796", PLANT: 1}),
                               ("PUT", "/api/v1/user/workspace", {"history": [], PLANT: 1}),
                               ("PUT", "/api/v1/avatar/balance-objectives", {"objectives": [], PLANT: 1}),
                               ("PUT", "/api/v1/economy/protected-entities", {"entities": {}, PLANT: 1}),
                               ("PUT", "/api/v1/vsb/vsb-0000000000/design", {"accent": None, PLANT: 1}),
                               ("PATCH", "/api/v1/marketplace/listings/w1796x", {"name": "n", PLANT: 1})):
        got = client.request(method, path, json=body)
        assert got.status_code == 422 and PLANT in got.text, (method, path, got.status_code, got.text[:300])
    #  L4 the listing's edit
    made = client.post("/api/v1/marketplace/listings", json={"name": f"W1796 made-up {uuid.uuid4().hex[:6]}",
                                                               "description": "w1796", "price_wst": 1})
    assert made.status_code == 200, made.text[:300]
    lid = made.json()["id"]
    before = client.get(f"/api/v1/marketplace/listings/{lid}").json()
    for bad, named in (({"descrption": "typo"}, "descrption"), ({"creator_id": "someone"}, "creator_id"),
                       ({"name": "ok", "sales_count": 99}, "sales_count")):
        got = client.patch(f"/api/v1/marketplace/listings/{lid}", json=bad)
        assert got.status_code == 422 and named in got.json()["detail"] and "nothing was kept" in got.json()["detail"], got.text[:300]
    assert client.get(f"/api/v1/marketplace/listings/{lid}").json() == before, "a refused edit changed the listing"
    ok = client.patch(f"/api/v1/marketplace/listings/{lid}", json={"description": "w1796 an edit kept"})
    assert ok.status_code == 200 and ok.json()["description"] == "w1796 an edit kept" and ok.json()["updated_at"] > 0
    from test_mvp_spine import _typed_delete
    assert _typed_delete(client, f"/api/v1/marketplace/listings/{lid}").status_code == 200


def test_g14_fu2088_a_listing_read_by_another_person_does_not_name_its_maker(g14_client, monkeypatch, tmp_path):
    """FU-2088 (rides W1796): with sign-in on, a reader who is neither the listing's maker nor an administrator reads it
    without creator_id, and an author that is an account name is said as the seller's entity's name or 'the seller';
    the maker and an administrator read it whole. Held on the list, the read by id and the old products shape."""
    from agentic_core.api import marketplace as M
    client = g14_client
    full, sign_in = _people(client, monkeypatch, tmp_path, "g14m")
    H = {k: sign_in(k) for k in ("one", "two", "adm")}
    made = client.post("/api/v1/marketplace/listings", headers=H["one"], json={
        "name": f"FU2088 made-up {uuid.uuid4().hex[:6]}", "description": "fu2088", "author": full["one"], "price_wst": 2})
    assert made.status_code == 200, made.text[:300]
    lid = made.json()["id"]
    two = client.get(f"/api/v1/marketplace/listings/{lid}", headers=H["two"]).json()
    assert "creator_id" not in two and two["author"] == M.SELLER_SAID, two
    listed = [x for x in client.get("/api/v1/marketplace/listings", headers=H["two"]).json() if x.get("id") == lid]
    assert listed and "creator_id" not in listed[0] and full["one"] not in json.dumps(listed[0]), listed
    old = [x for x in client.get("/api/v230/marketplace/products", headers=H["two"]).json() if x.get("id") == lid]
    assert old and old[0]["author"] == M.SELLER_SAID, old
    for k in ("one", "adm"):
        whole = client.get(f"/api/v1/marketplace/listings/{lid}", headers=H[k]).json()
        assert whole["creator_id"] == full["one"] and whole["author"] == full["one"], (k, whole)
    from test_mvp_spine import _typed_delete
    assert _typed_delete(client, f"/api/v1/marketplace/listings/{lid}", headers=H["one"]).status_code == 200


# ── W1797 (M43; P5.14 clause 6) and FU-2258 ─────────────────────────────────────────────────────────────────────────
def test_g14_w1797_an_act_that_cannot_be_undone_waits_for_its_name_typed_back(g14_client, monkeypatch, tmp_path):
    """P5.14 clause 6: "an act that cannot be undone is not performed on a general yes". Held:
    L1 THE LIST: every mounted DELETE is in _irreversible.IRREVERSIBLE_ACTS or in NOT_YET_ASKED with its reason (the
       ones that cannot be undone there name their row); FU-2258's message removal is on the list;
    L2 EACH ROUTE ASKS: each row's parameter is a query parameter of its route; a design, a cascade, a listing, the
       profile and the history are refused (409) with nothing typed or the wrong words, and nothing changes; the right
       words do it; another person's record is not found before anything is asked (with sign-in on);
    L3 EACH PAGE ASKS: the page of each row asks through AskPerson, holds the act for the words typed back, and sends
       them (the census widened from window.confirm to every control that calls such a route)."""
    from agentic_core.api import _irreversible as I
    client = g14_client
    deletes = {k for k in _routes({"DELETE"})}
    listed = {k for k in I.IRREVERSIBLE_ACTS if k.startswith("DELETE ")} | set(I.NOT_YET_ASKED)
    assert deletes == listed, ("a DELETE is on neither list", sorted(deletes ^ listed))
    assert "POST /api/v1/org/{vsb_id}/channels/{channel_id}/messages/{message_id}/remove" in I.IRREVERSIBLE_ACTS
    assert all(("not yet asked" not in why) or I._ROW in why for why in I.NOT_YET_ASKED.values())
    every = _routes({"DELETE", "POST"})
    for key, row in I.IRREVERSIBLE_ACTS.items():
        r = every[key]
        body = getattr(getattr(r.body_field, "field_info", None), "annotation", None) if r.body_field is not None else None
        takes = {p.name for p in r.dependant.query_params} | set(getattr(body, "model_fields", {}) or {})
        assert row["param"] in takes, (key, row["param"])
        assert row["by"] and row["on"]
    #  L2 driven, sign-in off (the single person's own records)
    c = client.post("/api/v1/resources/compose", json={"name": f"W1797 made-up {uuid.uuid4().hex[:6]}",
                                                       "resource_ids": ["petri_dish"], "usage_area": "synthesis", "config": {}})
    assert c.status_code == 200, c.text[:300]
    cid, cname = c.json()["id"], c.json()["name"]
    s = client.post("/api/v1/resources/swarm/define", json={"name": f"W1797 cascade {uuid.uuid4().hex[:6]}", "context": "w1797",
                                                             "stages": [{"role": "analyst", "instruction": "Analyse."}]})
    assert s.status_code == 200, s.text[:300]
    sid, sname = s.json()["id"], s.json()["name"]
    li = client.post("/api/v1/marketplace/listings", json={"name": f"W1797 listing {uuid.uuid4().hex[:6]}", "price_wst": 1})
    lid, lname = li.json()["id"], li.json()["name"]
    for url, words, read in ((f"/api/v1/resources/compositions/{cid}", cname, f"/api/v1/resources/compositions/{cid}"),
                             (f"/api/v1/resources/swarm/{sid}", sname, f"/api/v1/resources/swarm/{sid}"),
                             (f"/api/v1/marketplace/listings/{lid}", lname, f"/api/v1/marketplace/listings/{lid}")):
        for bad in (None, {"confirm": ""}, {"confirm": words.lower()}, {"confirm": words + " "}):
            got = client.delete(url, params=bad)
            assert got.status_code == 409 and "typed back exactly" in got.json()["detail"], (url, bad, got.text[:200])
            assert client.get(read).status_code == 200, (url, "a refused act changed the record")
        assert client.delete(url, params={"confirm": words}).status_code == 200, url
        assert client.get(read).status_code == 404, url
    client.put("/api/v1/user/profile", json={"about_you": "w1797 made-up words"})
    for url, words in (("/api/v1/user/profile", I.PROFILE_WORDS), ("/api/v1/user/workspace", I.HISTORY_WORDS)):
        assert client.delete(url).status_code == 409 and client.delete(url, params={"confirm": "yes"}).status_code == 409
        assert client.delete(url, params={"confirm": words}).json()["cleared"] is True, url
    #  G14 review 1: a PUT of an empty history over a kept one is the same clearing, and asks the same words
    ws = "/api/v1/user/workspace"
    assert client.put(ws, json={"history": [{"id": "g14-r1", "output": "kept"}]}).status_code == 200
    for bad in (None, {"confirm": ""}, {"confirm": "yes"}, {"confirm": I.HISTORY_WORDS.upper()}):
        got = client.put(ws, params=bad, json={"history": []})
        assert got.status_code == 409 and "typed back exactly" in got.json()["detail"], (bad, got.text[:200])
        assert client.get(ws).json()["count"] == 1, (bad, "a refused PUT cleared the history")
    assert client.put(ws, params={"confirm": I.HISTORY_WORDS}, json={"history": []}).status_code == 200
    assert client.get(ws).json()["count"] == 0
    assert client.put(ws, json={"history": []}).status_code == 200      # nothing kept, so nothing to clear
    #  removing the LAST record is a single delete, not a clear: the push names it, and it stays removed after a reload
    assert client.put(ws, json={"history": [{"id": "g14-last", "output": "the one kept"}]}).status_code == 200
    assert client.put(ws, json={"history": [], "removed": ["g14-other"]}).status_code == 409   # not the record kept
    assert client.put(ws, json={"history": [], "removed": ["g14-last"]}).status_code == 200, "the last record's Remove was refused"
    assert client.get(ws).json()["history"] == [] and client.get(ws).json()["count"] == 0
    #  ...but a history of several is not emptied in one push without the words, whatever it names as removed
    three = [{"id": f"g14-three-{i}", "output": f"kept {i}"} for i in range(3)]
    assert client.put(ws, json={"history": three}).status_code == 200
    for removed in ([], [three[0]["id"]], [r["id"] for r in three]):
        got = client.put(ws, json={"history": [], "removed": removed})
        assert got.status_code == 409 and "typed back exactly" in got.json()["detail"], (removed, got.text[:200])
        assert client.get(ws).json()["count"] == 3, (removed, "a refused PUT cleared the history")
    assert client.put(ws, params={"confirm": I.HISTORY_WORDS}, json={"history": []}).status_code == 200
    #  another person's record is not found before anything is asked
    full, sign_in = _people(client, monkeypatch, tmp_path, "g14i")
    one, two = sign_in("one"), sign_in("two")
    c2 = client.post("/api/v1/resources/compose", headers=one, json={"name": "W1797 one's", "resource_ids": ["petri_dish"],
                                                                    "usage_area": "synthesis", "config": {}}).json()["id"]
    for params in (None, {"confirm": "W1797 one's"}):
        assert client.delete(f"/api/v1/resources/compositions/{c2}", params=params, headers=two).status_code == 404
    r = client.delete(f"/api/v1/qep/learner/{full['one']}", headers=one)
    assert r.status_code == 409 and I.RECORD_WORDS in r.json()["detail"], r.text[:300]
    assert client.delete(f"/api/v1/qep/learner/{full['one']}", headers=one,
                         params={"confirm": I.RECORD_WORDS}).status_code == 200
    assert client.delete(f"/api/v1/resources/compositions/{c2}", params={"confirm": "W1797 one's"}, headers=one).status_code == 200
    #  L3 each page asks, holds the act for the words and sends them
    for key, row in I.IRREVERSIBLE_ACTS.items():
        code = " ".join(_code("apps/workstation-superapp/src/" + row["page"]).split())
        if row.get("asks"):              # FU-2258: the census reads the page's own control
            held = row["asks"].split(": ", 1)[1]
            #  CHANGED ON PURPOSE (G144, FU-3068): a row may name its own page's sending call; the default is W2204's
            sends = row.get("sends", "act(m, 'remove', { confirm_seq: m.seq })")
            assert held in code and sends in code, (row["page"], held, sends)
            continue
        assert "<AskPerson " in code and "typeBack={{" in code, (row["page"], "does not ask through AskPerson")
        sends = (f"?{row['param']}=" in code or f"params: {{ {row['param']}:" in code or
                 f"{row['param']}: " in code)
        assert sends or row["page"] in ("pages/Settings.tsx",), (row["page"], "does not send what was typed")
    st = " ".join(_code("apps/workstation-superapp/src/lib/userProfile.ts").split()) + " ".join(
        _code("apps/workstation-superapp/src/lib/outputHistory.ts").split())
    assert st.count("?confirm=${encodeURIComponent(confirm)}") == 2
    assert "ask-type-back" in _read("apps/workstation-superapp/src/pages/synthesis/ResourceFabric.test.tsx")


# ── W1798 (M46; P5.14 clause 6, the decision cards; clauses 7 and 8) and FU-2581 ────────────────────────────────────
DECISION_PAGES = {
    "pages/governance/GovernanceHub.tsx": ("onChoose={id => void vote(p.id, id === 'approve')}", "vote("),
    "pages/enterprise/VSBCockpit.tsx": ("onChoose={id => void decideGate(String(g.stage), id === 'approve' ? 'approve' : 'reject')}", "decideGate("),
    "pages/synthesis/GenesisJourney.tsx": ("onChoose={id => void decideGate(stage.id, id === 'approve' ? 'approve' : 'reject')}", "decideGate("),
    "components/qep/ScholarReviewPanel.tsx": ("onChoose={id => void decide(it.content_key, id === 'approve', it.body_hash)}", "decide("),
    "components/qep/ChildrenApprovalPack.tsx": ("onChoose={id => void decide(id === 'approve' ? 'approve' : 'return')}", "decide("),
}


def test_g14_w1798_a_persons_decision_is_put_on_a_card_that_recommends_nothing_and_is_kept(g14_client, tmp_path):
    """P5.14 clause 6 (the decision cards), clause 7 (designed only) and clause 8, and FU-2581. Held:
    L1 THE ONE SHAPE: components/DecisionCard.tsx puts a decision through AskPerson as a decision, says nothing is
       recommended and why (no AI approves, decides or ratifies), and offers Not now, which records nothing;
    L2 EACH DECISION PAGE: the proposal vote, the review gates (Cockpit and Genesis journey), the scholar's decision and
       the children's pack each decide only from the card's answer: the act is called once, from onChoose;
    L3 A DECISION IS KEPT: two decisions on one gate are both kept (who and when, with the seal), the newest read as
       the gate's state, and the entity's assurance view lists both;
    L4 CLAUSE 7: docs/METHOD_FOR_A_PERSONS_PROJECT.md holds its four sections and no route or page serves it;
    L5 CLAUSE 8: no store or route keeps a measure of how a person works;
    L6 the rendered card (components/DecisionCard.test.tsx)."""
    client = g14_client
    dc = " ".join(_code("apps/workstation-superapp/src/components/DecisionCard.tsx").split())
    for held in ('kind="decision"', "noneRecommended={why ?? DECIDED_BY_A_PERSON}", "id === NOT_NOW ? onNotNow() : onChoose(id)",
                 "label: 'Not now'", "export const DECIDED_BY_A_PERSON ="):
        assert held in dc, held
    ap = " ".join(_code("apps/workstation-superapp/src/components/AskPerson.tsx").split())
    assert "{o.recommended && !noneRecommended &&" in ap and 'data-testid="ask-none-recommended"' in ap
    for rel, (chooses, act) in DECISION_PAGES.items():
        code = " ".join(_code("apps/workstation-superapp/src/" + rel).split())
        assert "<DecisionCard " in code and chooses in code, (rel, "the decision is not put on the card")
        calls = len(re.findall(r"(?<![A-Za-z_.])" + re.escape(act), code))
        assert calls == 1, (rel, "the act is called from somewhere other than the card", calls)
    #  L3 two decisions on one gate, both kept
    e = client.post("/api/v1/genesis/establish", json={"problem": "w1798 a made-up community bakery", "domain": "care",
                                                         "name": f"W1798 Bakery {uuid.uuid4().hex[:4]}", "concept": "c",
                                                         "design": "d", "commercialisation": "m", "ship_output": False})
    assert e.status_code == 200, e.text[:300]
    vid = e.json()["vsb_id"]
    assert client.post(f"/api/v1/vsb/{vid}/review-gates", json={"stages": ["design"]}).status_code == 200
    for d in ("reject", "approve"):
        r = client.post(f"/api/v1/vsb/{vid}/review-gates/design/decision", json={"decision": d, "note": "w1798"})
        assert r.status_code == 200, r.text[:300]
    from agentic_core.api.vsb import _load_vsb
    rg = _load_vsb(vid)["review_gates"]
    kept = rg["decision_history"]["design"]
    assert [x["decision"] for x in kept] == ["reject", "approve"] and all(x["decided_by"] and x["at"] and x["seal"] for x in kept)
    assert rg["decisions"]["design"]["decision"] == "approve"
    from agentic_core.assurance import entity as ae
    view = ae._review_gates_by_reference(_load_vsb(vid))
    assert [x["decision"] for x in view["every_decision"]] == ["reject", "approve"], view
    #  L4 clause 7, designed only
    doc = _read("docs/METHOD_FOR_A_PERSONS_PROJECT.md")
    assert "**DESIGNED ONLY.**" in doc and "**This waits for sign-in.**" in doc
    for h in ("## 1. What would be offered", "## 2. What it would keep about a person",
              "## 3. What it would never keep", "## 4. Before anything is built"):
        assert h in doc, h
    served = [p for p in (ROOT / "agentic_core").rglob("*.py") if "METHOD_FOR_A_PERSONS_PROJECT" in p.read_text(encoding="utf-8", errors="ignore")]
    served += [p for p in SRC.rglob("*.ts*") if "METHOD_FOR_A_PERSONS_PROJECT" in p.read_text(encoding="utf-8")]
    assert served == [], ("the design is served", served)
    #  L5 clause 8
    measure = re.compile(r"\b(typing_speed|keystroke\w*|dwell_time|time_on_page|time_to_decide|decision_time|"
                         r"recommendations_taken|recommendation_accept\w*|accepted_recommendations|messages_sent_count|"
                         r"session_duration|idle_time|clicks?_count|mouse_\w+)\b", re.I)
    found = [str(p.relative_to(ROOT)) for base in (ROOT / "agentic_core", SRC) for p in base.rglob("*")
             if p.suffix in (".py", ".ts", ".tsx") and ".test." not in p.name and measure.search(p.read_text(encoding="utf-8", errors="ignore"))]
    assert found == [], ("a measure of how a person works", found)
    _vitest("components/DecisionCard.test.tsx", tmp_path, 3)


def test_g14_w1798_review1_no_ai_decides_a_gate_or_a_vote_and_a_vote_says_who_and_when(g14_client, monkeypatch, tmp_path):
    """Review 1 of G14 (W1798, "no AI approves, decides or ratifies"). Probed before the fix: an AI tester's synthetic
    account approved its own entity's review gate (recorded as "the authenticated principal"), a loop principal did the
    same, and a proposal's vote kept neither who cast it nor when. Held:
    L1 an AI tester's account is refused (403) a gate decision and a vote, and nothing is recorded;
    L2 a loop principal is refused a gate decision and a vote at the handler, and nothing is recorded;
    L3 a person's vote is kept with who and when."""
    from agentic_core.api import vsb as V
    from agentic_core.projects import api as P
    from agentic_core.auth import core
    client = g14_client
    if not core._AUTH_DEPS_OK:
        pytest.skip("auth crypto deps not installed")
    store = tmp_path / "r1_users.json"
    monkeypatch.setattr(core, "_USER_STORE", store)
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    run = uuid.uuid4().hex[:6]
    pw = f"r1 a made-up password {run}"
    ai, person = f"r1-ai-{run}", f"r1-person-{run}"
    store.write_text(json.dumps({
        "admin": {"user_id": f"r1-admin-{run}", "username": "admin", "role": "admin", "created_at": "2026-12-12T00:00:00Z",
                  "hashed_password": core._pwd_ctx.hash(f"r1 the admin's made-up password {run}"), "api_keys": []},
        ai: {"user_id": f"{ai}-id", "username": ai, "role": "reviewer", "synthetic": True, "tester_role": "T01",
             "hashed_password": core._pwd_ctx.hash(pw), "created_at": "2026-12-12T00:00:00Z", "api_keys": []},
        person: {"user_id": f"{person}-id", "username": person, "role": "user", "hashed_password": core._pwd_ctx.hash(pw),
                 "created_at": "2026-12-12T00:00:00Z", "api_keys": []}}), encoding="utf-8")
    monkeypatch.setenv("AUTH_ENABLED", "true")

    def sign_in(n):
        t = client.post("/api/v1/auth/token", data={"username": n, "password": pw})
        assert t.status_code == 200, (n, t.status_code, t.text[:200])
        return {"Authorization": f"Bearer {t.json()['access_token']}"}
    H = {n: sign_in(n) for n in (ai, person)}
    loop = {"username": "loop-builder", "user_id": f"loop-{run}", "role": "loop_principal", "account_kind": "loop_principal",
            "loop_role": "builder", "made_by": "loop_principals"}
    #  L1 and L2 - the gate
    e = client.post("/api/v1/genesis/establish", headers=H[ai], json={
        "problem": "r1 a made-up community bakery", "domain": "care", "name": f"R1 Bakery {run}", "concept": "c",
        "design": "d", "commercialisation": "m", "ship_output": False})
    assert e.status_code == 200, e.text[:300]
    vid = e.json()["vsb_id"]
    assert client.post(f"/api/v1/vsb/{vid}/review-gates", headers=H[ai], json={"stages": ["design"]}).status_code == 200
    d = client.post(f"/api/v1/vsb/{vid}/review-gates/design/decision", headers=H[ai], json={"decision": "approve"})
    assert d.status_code == 403 and d.json()["detail"] == V.AI_NEVER_DECIDES_A_GATE, d.text[:300]
    monkeypatch.setattr(V, "_require_vsb_access", lambda v, u: V._load_vsb(v))
    with pytest.raises(Exception) as ex:
        client.portal.call(V.decide_review_gate, vid, "design", V.GateDecisionRequest(decision="approve"), loop)
    assert getattr(ex.value, "status_code", None) == 403, ex.value
    rg = V._load_vsb(vid)["review_gates"]
    assert not (rg.get("decisions") or {}).get("design") and not (rg.get("decision_history") or {}).get("design"), rg
    #  L1, L2 and L3 - the vote
    pr = client.post("/api/v1/projects/", headers=H[ai], json={"title": f"R1 project {run}", "description": "r1"})
    assert pr.status_code == 201, pr.text[:300]
    proj = pr.json()

    def proposal():
        p = P.Proposal(project_id=proj["id"], project_title=proj["title"], from_stage=proj["stage"],
                       to_stage=P.STAGE_ORDER[P.STAGE_ORDER.index(proj["stage"]) + 1])
        P._save_proposal(p)
        return p.id
    pid = proposal()
    v = client.post(f"/api/v1/projects/governance/proposals/{pid}/vote?approve=false", headers=H[ai])
    assert v.status_code == 403 and v.json()["detail"] == P.AI_NEVER_VOTES, v.text[:300]
    with monkeypatch.context() as m, pytest.raises(Exception) as ex:
        m.setattr(P._oi2707, "may_reach", lambda *a, **k: True)       # as if it reached the project: still refused
        client.portal.call(P.vote_proposal, pid, False, loop)
    assert getattr(ex.value, "status_code", None) == 403, ex.value
    kept = P._load_proposal(pid)
    assert kept.status == "pending" and kept.votes_against == 0 and kept.decided_by is None, kept
    monkeypatch.setenv("AUTH_ENABLED", "false")
    v = client.post(f"/api/v1/projects/governance/proposals/{pid}/vote?approve=false")
    assert v.status_code == 200 and v.json()["status"] == "rejected", v.text[:300]
    assert v.json()["decided_by"] and v.json()["decided_at"], v.json()


# ── W1830 and W1831 (M47; P5.10 clause 3) ───────────────────────────────────────────────────────────────────────────
def test_g14_w1830_each_fact_of_the_hotspot_has_one_source_every_surface_reads(tmp_path):
    """P5.10 clause 3: "in the two files most named across editions, each stated fact has one source that every surface
    reads". Held: the census over the tree finds nothing; a surface that types a fact again, a stale page copy and a
    fact with no census row are each a finding (planted on a copy); the two Python surfaces import the one source and
    the page reads its rendered copy."""
    import shutil
    import fact_census as fc
    out = fc.census()
    assert out["findings"] == [] and out["facts"] >= 6, out["findings"]
    assert all(out["readers"][n] for n in out["readers"]), out["readers"]
    #  planted, on a copy of the three surfaces and the page copy
    copy = tmp_path / "tree"
    for rel in json.loads(_read("docs/FACT_CENSUS.json"))["surfaces"] + [fc.PAGE_COPY.relative_to(ROOT).as_posix()]:
        (copy / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, copy / rel)
    declared = json.loads(_read("docs/FACT_CENSUS.json"))
    assert fc.census(copy, declared)["findings"] == []
    g = copy / "agentic_core/api/genesis.py"
    g.write_text(g.read_text(encoding="utf-8") + '\n_W1830 = "Legal and regulatory compliance"\n', encoding="utf-8")
    assert any("types C_SUITE_REMITS again" in f for f in fc.census(copy, declared)["findings"])
    shutil.copy2(ROOT / "agentic_core/api/genesis.py", g)
    page = copy / fc.PAGE_COPY.relative_to(ROOT)
    page.write_text(page.read_text(encoding="utf-8").replace("Launch to market", "Launch"), encoding="utf-8")
    assert any("facts.generated.ts is not" in f for f in fc.census(copy, declared)["findings"])
    shutil.copy2(fc.PAGE_COPY, page)
    less = dict(declared, facts=[r for r in declared["facts"] if r["fact"] != "COE_UNITS"])
    assert any("COE_UNITS is a fact" in f for f in fc.census(copy, less)["findings"])
    for rel in ("agentic_core/api/vsb.py", "agentic_core/api/genesis.py"):
        assert "from agentic_core import facts as _facts1830" in _read(rel), rel


def test_g14_w1831_the_genesis_page_heads_its_concept_from_the_one_source():
    """P5.10 clause 3's Genesis page: the concept's heading is the concept stage's own section, read from the rendered
    copy of agentic_core/facts.py, and the prompt and the verifier read the same three sections. The item itself is
    held until P5.22 (its record says so)."""
    import fact_census as fc
    from agentic_core import facts
    gj = _code("apps/workstation-superapp/src/pages/synthesis/GenesisJourney.tsx")
    assert "title={FACTS.CONCEPT_SECTIONS[1]}" in gj and "from '../../lib/facts.generated'" in gj
    assert "Optimal Solution Concept" not in gj
    assert _read(fc.PAGE_COPY.relative_to(ROOT).as_posix()) == fc.render_page()
    gen = _read("agentic_core/api/genesis.py")
    assert gen.count("_facts1830.CONCEPT_SECTIONS") == 2 and facts.CONCEPT_SECTIONS[1] == "Optimal Solution Concept"
    assert "PROGRESS W1830 and W1831 (merged round G14" in _read("docs/FABLE_DELIVERY_PROMPT.md")


# ── W2411 (D09; P11.19, P11.20) ─────────────────────────────────────────────────────────────────────────────────────
def test_g14_w2411_an_entity_inherits_the_tokens_with_its_own_bounded_accent(g14_client, tmp_path):
    """P11.19 and P11.20. Held:
    L1 ONE TOKEN SOURCE: agentic_core/design_tokens.py reads docs/DESIGN_TOKENS.json and renders one CSS block with both
       schemes; vsb.py's three palettes call it and type no colour; synthesis/api.py's two prompts name the tokens';
    L2 TWO MADE-UP ENTITIES: one with an accent that clears its floors (kept), one with an accent that fails (the
       platform's used, with the reason said, scheme by scheme); the generated website, web app and phone app carry both
       schemes and the entity's accent only where it was kept;
    L3 THE STATES ARE THE PLATFORM'S: every state class draws a system token, never the accent;
    L4 AN ESTABLISHED REPOSITORY CHANGES ONLY AT ITS NEXT GENERATION: a change of accent leaves the files written before
       it as they were, and the next generation writes the new one; the manifest records design_tokens_version;
    L5 THE ONE PROFILE: the reserved key design_tokens is filled (I9), and the edit is kept with who and when;
    L6 vsb.py stays CRLF; the rendered chip (components/EntityChip.test.tsx)."""
    from agentic_core import design_tokens as dt
    from agentic_core.api import vsb as V
    client = g14_client
    css, decided = dt.css_block()
    assert "@media (prefers-color-scheme: dark)" in css and css.count("--accent:") == 2 and dt.version() in css
    raw = (ROOT / "agentic_core/api/vsb.py").read_bytes()
    assert b"\r\n" in raw and raw.count(b"\n") == raw.count(b"\r\n"), "vsb.py is no longer CRLF"
    text = raw.decode("utf-8")
    assert not re.search(r"#[0-9a-fA-F]{6}\b", text), "vsb.py types a colour"
    syn = _read("agentic_core/synthesis/api.py")
    assert "#0b0f19" not in syn and "#64ffda" not in syn and syn.count("_dt2411.theme_line('dark')") == 2
    for cls, var in dt.STATE_CLASSES.items():
        assert f".{cls}{{color:var(--{var})}}" in css and var != "accent", cls
    kept_accent = {"light": "#1d4ed8", "dark": "#93c5fd"}
    danger = dt.resolve("danger", "dark", "text")
    ents = {}
    for tag, accent in (("kept", kept_accent), ("fails", "#ffff00")):
        e = client.post("/api/v1/genesis/establish", json={"problem": f"w2411 a made-up {tag} studio", "domain": "care",
                                                             "name": f"W2411 {tag} {uuid.uuid4().hex[:4]}", "concept": "c",
                                                             "design": "d", "commercialisation": "m", "ship_output": False})
        assert e.status_code == 200, e.text[:300]
        ents[tag] = e.json()["vsb_id"]
    first = client.post(f"/api/v1/vsb/{ents['kept']}/repo").json()
    root = pathlib.Path(first["repo_root"])
    assert first["design_tokens_version"] == dt.version()
    web = client.post(f"/api/v1/vsb/{ents['kept']}/website")
    assert web.status_code == 200, web.text[:300]
    before = (root / "web/styles.css").read_bytes() if (root / "web/styles.css").is_file() else None
    for tag, accent in (("kept", kept_accent), ("fails", "#ffff00")):
        r = client.put(f"/api/v1/vsb/{ents[tag]}/design", json={"accent": accent})
        assert r.status_code == 200, r.text[:300]
        a = r.json()["accent"]
        if tag == "kept":
            assert a["light"]["own"] and a["dark"]["own"] and a["light"]["accent"] == "#1d4ed8"
        else:
            assert not a["light"]["own"] and "under the 4.5:1 floor" in a["light"]["why"], a
            assert a["light"]["accent"] == dt.resolve("accent", "light", "text")
        assert r.json()["design"]["set_by"] and r.json()["design"]["set_at"]
    assert client.put(f"/api/v1/vsb/{ents['kept']}/design", json={"accent": "#123456", "colour": "x"}).status_code == 422
    if before is not None:
        assert (root / "web/styles.css").read_bytes() == before, "a change of accent rewrote an established repository"
    for tag in ents:
        files = {}
        ent = V._load_vsb(ents[tag])
        files.update(V._build_website_files(ent, {}))
        files.update(V._build_webapp_files(ent))
        files.update(V._build_mobile_files(ent))
        for k in ("web/styles.css", "webapp/styles.css", "mobile/styles.css"):
            assert "@media (prefers-color-scheme: dark)" in files[k] and not re.search(r"#[0-9a-fA-F]{6}", files[k].split("*/", 1)[1].split(":root", 1)[0]), k
            light, dark = files[k].split("@media (prefers-color-scheme: dark)", 1)
            assert ("--accent:#1d4ed8" in light) == (tag == "kept"), (tag, k)
            #  the failing accent: refused in the light scheme (3.7:1 there is under the floor), kept in the dark (it
            #  clears both dark surfaces): decided scheme by scheme, as the route said
            assert "#ffff00" not in light and (("--accent:#ffff00" in dark) == (tag == "fails")), (tag, k)
    regen = client.post(f"/api/v1/vsb/{ents['kept']}/website")
    assert regen.status_code == 200
    if (root / "web/styles.css").is_file():
        assert "--accent:#1d4ed8" in (root / "web/styles.css").read_text(encoding="utf-8")
    from agentic_core.assurance import entity as ae
    prof = ae.current(V._load_vsb(ents["kept"]))
    assert prof["design_tokens"]["version"] == dt.version() and prof["design_tokens"]["accent"]["light"]["own"] is True
    hist = ae.history(ents["kept"])
    assert "design_tokens" in hist[0] and hist[0]["design_tokens"]["accent"]["light"]["own"] is False, (
        "I9: the profile written at birth does not carry the reserved key design_tokens", hist[0].get("written"))
    assert "design_tokens_computed" not in prof and hist[-1]["design_tokens"] == prof["design_tokens"]
    chip = client.get(f"/api/v1/vsb/{ents['fails']}/design").json()
    assert chip["accent"]["dark"]["accent"] != danger or chip["accent"]["dark"]["own"] is False
    assert "never" not in chip["basis"] or "platform's own tokens" in chip["basis"]
    _vitest("components/EntityChip.test.tsx", tmp_path, 3)


# ── W2412 (D09; P11.21) ─────────────────────────────────────────────────────────────────────────────────────────────
def test_g14_w2412_the_design_system_is_written_down_once_and_assessed_inside_the_audit():
    """P11.21. Held: docs/DESIGN_SYSTEM.md has its seven sections, every file it names is in the tree, and it calls
    nothing compliant, certified or conformant; docs/AUDIT_SLICES.json carries the design rubric, dated, written before
    any finding and outside the partition (the slices unchanged); the AI tester passes carry six appearance tasks,
    never called a study of people; the Living Plan and FABLE carry P11's status, and no second roadmap exists."""
    doc = _read("docs/DESIGN_SYSTEM.md")
    for h in ("## 1. Principles", "## 2. The token source and how it is generated", "## 3. The component and state set",
              "## 4. Inheritance", "## 5. Limits", "## 6. How it is assessed", "## 7. Rollback"):
        assert h in doc, h
    assert not re.search(r"\b(compliant|certified|WCAG-conformant|conformant)\b", doc, re.I)
    assert "golden-ratio" in doc and "makes no usability claim" in doc and "could not be retrieved" in doc
    for rel in re.findall(r"\b((?:docs|scripts|agentic_core|components|lib|packages)/[\w./-]+\.(?:json|py|tsx|ts|md|mjs))", doc):
        cands = [ROOT / rel, SRC / rel, ROOT / "apps/workstation-superapp/src" / rel]
        assert any(p.is_file() for p in cands), ("the design system names a file not in the tree", rel)
    sl = json.loads(_read("docs/AUDIT_SLICES.json"))
    rub = {r["id"]: r for r in sl["rubrics"]}["design"]
    assert rub["dated"] == "2026-12-12" and len(rub["rubric"]) == 5 and "no score" not in rub["finding"] or "nothing is scored" in rub["finding"]
    for word in ("light", "dark", "375", "keyboard", "screen-reader"):
        assert any(word in line for line in rub["rubric"]), word
    assert all(s["id"] != "design" for s in sl["slices"]), "the design rubric is not a slice of the partition"
    from agentic_core.auth import testers
    assert len(testers.APPEARANCE_TASKS) == 6 and "not a study of people" in testers.APPEARANCE_TASKS_SAID
    assert not any(t["id"].startswith("appearance") for r in testers.TESTER_ROLES for t in [r["task"]])
    assert "human study" not in json.dumps(testers.APPEARANCE_TASKS)
    assert not (ROOT / "docs/DESIGN_ROADMAP.md").exists()
    assert "PROGRESS W2412 (merged round G14" in _read("docs/FABLE_DELIVERY_PROMPT.md")
    assert "P11.21" in _read("docs/WORKSTATION_IDBO_LIVING_PLAN.md")       # the generated status, one roadmap


# ── W1832 (M46; P3.32 and P5.19) ────────────────────────────────────────────────────────────────────────────────────
def test_g14_w1832_no_baseline_runs_on_the_heartbeat_and_no_asset_route_opens_a_socket(g14_client, monkeypatch, tmp_path):
    """P3.32 and P5.19. Held:
    L1 A BEAT WRITES NO BASELINE: the heartbeat's beat, driven, writes nothing to the baseline store and runs no case;
    L2 THE SOCKET TRAP: every asset route and both device routes, driven with sign-in off and on under a trap that
       refuses and records any outbound connection, open none; the device rows still say simulated;
    L3 THE NATIVE AI PAGE: the evaluation row (marker hits, control, probe set version, basis) is rendered from a
       lifecycle answer (pages/developers/NativeAI.p332.test.tsx);
    L4 THE ITEMS' RECORDS name this guard."""
    import agentic_core.api.native_ai as na
    from agentic_core.organism.heartbeat import heartbeat
    client = g14_client
    store = tmp_path / "w1832_baselines.json"
    monkeypatch.setattr(na, "_baseline_store", lambda *_a, **_k: store)
    ran = []
    real = na.orchestrator.complete

    async def _spy(*a, **k):
        ran.append(k.get("prefer"))
        return await real(*a, **k)
    monkeypatch.setattr(na.orchestrator, "complete", _spy)
    heartbeat.configure(auto_compliance=False, auto_economy=False)
    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(heartbeat.beat())
    finally:
        loop.close()
    assert not store.exists(), "a beat wrote a baseline"
    #  L2 the socket trap
    opened = []
    real_connect = socket.socket.connect

    def trap(self, address):
        host = address[0] if isinstance(address, tuple) else address
        if host not in ("127.0.0.1", "localhost", "::1", "testserver"):
            opened.append(address)
            raise OSError("w1832 socket trap: no outbound connection")
        return real_connect(self, address)
    real_connect_ex = socket.socket.connect_ex

    def trap_ex(self, address):
        host = address[0] if isinstance(address, tuple) else address
        if host not in ("127.0.0.1", "localhost", "::1", "testserver"):
            opened.append(address)
            return 111
        return real_connect_ex(self, address)
    monkeypatch.setattr(socket.socket, "connect", trap)
    monkeypatch.setattr(socket.socket, "connect_ex", trap_ex)
    calls = [("GET", "/api/v1/assets", None), ("GET", "/api/v1/assets/w1832x", None),
             ("POST", "/api/v1/assets", {"what": "W1832 made-up robot", "kind": "robot"}),
             ("POST", "/api/v1/assets/w1832x/evidence", {"fact": "insurance"}),
             ("POST", "/api/v1/assets/w1832x/use", {"where": "workplace"}),
             ("GET", "/api/v290/iot/devices", None), ("GET", "/api/v290/iot/telemetry/w1832x", None)]
    for method, path, body in calls:
        client.request(method, path, json=body)
    full, sign_in = _people(client, monkeypatch, tmp_path, "g14s")
    one = sign_in("one")
    for method, path, body in calls:
        client.request(method, path, json=body, headers=one)
    assert opened == [], ("an asset or device route opened a connection", opened)
    dev = client.get("/api/v290/iot/devices", headers=one)
    assert "simulated" in dev.text.lower() or dev.status_code != 200, dev.text[:300]
    _vitest("pages/developers/NativeAI.p332.test.tsx", tmp_path, 1)
    fable = _read("docs/FABLE_DELIVERY_PROMPT.md")
    assert fable.count("test_g14_w1832_no_baseline_runs_on_the_heartbeat_and_no_asset_route_opens_a_socket") >= 2
