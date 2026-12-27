"""W1824 (merged round M45) - capture the state the one-tenant journey leaves, for the four pages W1825 renders in it
(usage, from inside the tree, on a fresh isolated data root:
  DATA_DIR=<fresh> WORKSTATION_DATA_DIR=<fresh> WORKSTATION_UEG_PATH=<fresh>/ueg.json PROJECTS_DIR=<fresh>/projects
  AI_DISABLE_LOCAL=1 GATEWAY_RPM=6000 python -m pytest scripts/round_tools/captures/w1824_capture.py -q
  -p no:cacheprovider --import-mode=importlib).
Run as a pytest module so sign-in is on only by monkeypatch, in this process: a made-up users store holds two made-up
founders and a made-up buyer, and the marketplace's sale hold is opened for these accounts only (as W1787's guard
does). One made-up entity (the default form, the science domain) is taken on the floor from a stated problem through
its establishment, a deliverable, the price before a cost (MIDWAY), the declared cost, the founder's acceptance of one
version, its sale through the marketplace's door (virtual WST), the shipped body, the export and a cycle (FINAL). Each
answer is kept as {status, body} (the pages' URLs as keys where a page reads several), as its route answered it:

GenesisJourney.summary.fixture.json   request; journey (POST /api/v1/genesis/journey, the one-call path); entity_types;
                                      price (GET /api/v1/genesis/price); summary_midway and summary_final (GET
                                      /api/v1/genesis/journey/{id}/summary, the founder); summary_other (the second
                                      founder's 404 for it)
Deliverables.journey.fixture.json     types, formats, list (GET /api/v1/deliverables), one (GET .../{id}), FINAL;
                                      price_midway and price_final (GET /api/v1/economy/price for it)
VSBCockpit.journey.fixture.json       vsb_id; answers: every GET the cockpit makes on opening the entity, FINAL
VSBEconomy.journey.fixture.json       vsb_id; answers: every GET the economy page makes for the entity after the sale;
                                      cycle: POST /api/v1/economy/cycle with the entity and its form, no figure stated
Nothing here is typed: each fixture is the routes' own answers, written whole."""
import json
import pathlib
import uuid

TREE = pathlib.Path(__file__).resolve().parents[3]
FE = TREE / "apps/workstation-superapp/src/pages"
OUT = {
    "summary": FE / "synthesis/GenesisJourney.summary.fixture.json",
    "deliverables": FE / "Deliverables.journey.fixture.json",
    "cockpit": FE / "enterprise/VSBCockpit.journey.fixture.json",
    "economy": FE / "enterprise/VSBEconomy.journey.fixture.json",
}


def _kept(r):
    try:
        body = r.json()
    except ValueError:
        body = None
    return {"status": r.status_code, "body": body}


def test_capture(monkeypatch, tmp_path):
    import asyncio
    from fastapi.testclient import TestClient
    from agentic_core.app_mvp import app
    from agentic_core import holds
    from agentic_core.api import deliverables as _dl
    from agentic_core.api import marketplace as _mk
    from agentic_core.auth import core
    from agentic_core.commercial.token_ledger import TokenLedger
    from agentic_core.organism import heartbeat as hb
    import hashlib
    store = tmp_path / "w1824cap_users.json"
    monkeypatch.setattr(core, "_USER_STORE", store)
    #  G146 (FU-3134) - in this capture's own process its made-up accounts stand for ones a gated route made
    monkeypatch.setattr(core, "core_gate_refusal", lambda **_k: "")
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    run = uuid.uuid4().hex[:6]
    pw = f"w1824cap a made-up password {run}"
    full = {k: f"w1824cap-{k}-{run}" for k in ("a", "b", "buyer")}
    store.write_text(json.dumps({n: {"user_id": f"{n}-id", "username": n, "role": "user",
                                     "hashed_password": core._pwd_ctx.hash(pw), "created_at": "2026-12-05T00:00:00Z",
                                     "api_keys": []} for n in full.values()}), encoding="utf-8")
    real_open = holds.is_open
    monkeypatch.setattr(holds, "is_open", lambda hid, u: (hid == _mk.HOLD_ID_1787 and isinstance(u, dict)
                                                          and u.get("username") in set(full.values())) or real_open(hid, u))
    with TestClient(app, raise_server_exceptions=True) as c:
        async def _stop():
            hb.heartbeat.stop()
            t = hb.heartbeat._task
            if t is not None and not t.done():
                t.cancel()
                await asyncio.wait({t})
        c.portal.call(_stop)
        monkeypatch.setenv("AUTH_ENABLED", "true")

        def sign_in(k):
            t = c.post("/api/v1/auth/token", data={"username": full[k], "password": pw})
            assert t.status_code == 200, t.text[:200]
            return {"Authorization": f"Bearer {t.json()['access_token']}"}
        A, B, Bu = sign_in("a"), sign_in("b"), sign_in("buyer")
        TokenLedger().initialize_user(full["buyer"])
        req = {"problem": "W1824 made up: a village repair cafe loses track of which spare parts it holds",
               "domain": "science", "establish": True, "name": "W1824 Repair Cafe", "floor_served_confirmed": True}
        j = c.post("/api/v1/genesis/journey", headers=A, json=req)
        assert j.status_code == 200, j.text[:300]
        jid, vid = j.json()["journey_id"], j.json()["established_vsb"]["vsb_id"]
        summary = {"request": req, "journey": j.json(), "entity_types": c.get("/api/v1/economy/entity-types").json(),
                   "price": c.get("/api/v1/genesis/price", headers=A).json()}
        d = c.post("/api/v1/deliverables/produce", headers=A, json={
            "type": "report", "title": "W1824 Parts guide", "vsb_id": vid, "domain": "science",
            "brief": "a made-up guide to the cafe's spare parts"})
        assert d.status_code == 200, d.text[:300]
        did = d.json()["id"]
        price_url = f"/api/v1/economy/price?vsb_id={vid}&deliverable_id={did}"
        #  MIDWAY: a deliverable, no cost declared, nothing accepted, sold or cycled
        summary["summary_midway"] = _kept(c.get(f"/api/v1/genesis/journey/{jid}/summary", headers=A))
        deliv = {"price_midway": _kept(c.get(price_url, headers=A))}
        assert c.post("/api/v1/economy/deliverable-cost", headers=A, json={
            "vsb_id": vid, "deliverable_id": did, "cost_wst": 60, "made_of": "two hours of made-up work"}).status_code == 200
        row = next(r for r in _dl._load() if r.get("id") == did)
        sha = hashlib.sha256(row["content"].encode("utf-8")).hexdigest()
        assert c.post(f"/api/v1/deliverables/{did}/accept", headers=A, json={"content_sha256": sha}).status_code == 200
        assert c.post(f"/api/v1/marketplace/listings/from-entity/{vid}", headers=A).status_code == 200
        lst = [x for x in c.get("/api/v1/marketplace/listings", headers=Bu).json() if x.get("source_deliverable_id") == did]
        sale = c.post(f"/api/v1/marketplace/listings/{lst[0]['id']}/purchase", headers=Bu, json={"quantity": 1})
        assert sale.status_code == 200, sale.text[:300]
        assert c.get(f"/api/v1/vsb/{vid}/repo/zip", headers=A).status_code == 200
        assert c.get(f"/api/v1/deliverables/{did}/export", headers=A, params={"format": "md"}).status_code == 200
        #  the economy page, opened on the entity after the sale (its default form, which the entity has)
        et = "waqf_ltd_hybrid"
        econ = {"vsb_id": vid, "answers": {}}
        for p in ["/api/v1/economy/entity-types", "/api/v1/economy/living-vsbs", f"/api/v1/economy/owner-payments?vsb_id={vid}",
                  f"/api/v1/economy/board-pack?vsb_id={vid}&entity_type={et}",
                  f"/api/v1/economy/waterfall?vsb_id={vid}&entity_type={et}",
                  f"/api/v1/economy/ventures/portfolio?vsb_id={vid}", f"/api/v1/economy/ventures/candidates?vsb_id={vid}&top=5",
                  f"/api/v1/economy/transfers/open?from_vsb={vid}", f"/api/v1/economy/transfers/intake-sources?vsb_id={vid}",
                  "/api/v1/economy/charity/directives", "/api/v1/economy/charity/candidates?top=12", "/api/v1/economy/contracts"]:
            econ["answers"][p] = _kept(c.get(p, headers=A))
        cy = c.post("/api/v1/economy/cycle", headers=A, json={"vsb_id": vid, "entity_type": et})
        assert cy.status_code == 200 and (cy.json().get("intake") or {}).get("events"), cy.text[:300]
        econ["cycle"] = _kept(cy)
        #  FINAL
        summary["summary_final"] = _kept(c.get(f"/api/v1/genesis/journey/{jid}/summary", headers=A))
        summary["summary_other"] = _kept(c.get(f"/api/v1/genesis/journey/{jid}/summary", headers=B))
        deliv.update(types=c.get("/api/v1/deliverables/types", headers=A).json(),
                     formats=c.get("/api/v1/deliverables/output-formats", headers=A).json(),
                     list=c.get("/api/v1/deliverables", headers=A).json(),
                     one=c.get(f"/api/v1/deliverables/{did}", headers=A).json(), price_final=_kept(c.get(price_url, headers=A)))
        cockpit = {"vsb_id": vid, "answers": {}}
        for p in ["/api/v1/vsb", "/api/v1/mgmt/standards", "/api/v1/bto/components", "/api/v1/deliverables/output-formats",
                  f"/api/v1/vsb/{vid}", f"/api/v1/business-plan?scope={vid}", f"/api/v1/economy/ledger/{vid}",
                  f"/api/v1/vsb/{vid}/repo", f"/api/v1/vsb/{vid}/repo/ship", "/api/v1/economy/living-vsbs",
                  f"/api/v1/deliverables?vsb_id={vid}"]:
            cockpit["answers"][p] = _kept(c.get(p, headers=A))
    for key, doc in (("summary", summary), ("deliverables", deliv), ("cockpit", cockpit), ("economy", econ)):
        OUT[key].write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    final = summary["summary_final"]["body"]
    print("final", final["figures"])
    print("midway", [(s["stage"], s["produced"]) for s in summary["summary_midway"]["body"]["stages"]])
