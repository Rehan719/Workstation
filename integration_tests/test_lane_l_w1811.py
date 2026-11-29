"""LANE-L W1811 (P5.18 clause 6) - equipment arrangements: recorded as the document states them, the accounting
treatment handed to the entity's money item and never inferred.

Built in lane L (the Owner's local session) beside the cloud's rounds; the cloud moves this guard into the spine at
integration. Its own copy of the spine's `client` fixture is here, so this file runs alone:
    python -m pytest integration_tests/test_lane_l_w1811.py -q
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


def _keys(o):
    if isinstance(o, dict):
        for k, v in o.items():
            yield k
            yield from _keys(v)
    elif isinstance(o, list):
        for v in o:
            yield from _keys(v)


STAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")


def test_w1811_an_equipment_arrangement_is_recorded_as_stated_and_its_accounting_is_handed_on_never_inferred(client, monkeypatch):
    """W1811 (P5.18 clause 6), driven through the routes on made-up parties.
    L0 with sign-in off an arrangement is refused with the agreements' own reason, and nothing is kept.
    L1 a made-up hire-purchase arrangement: each term with its words, its clause, who and when; a term with no clause
       is refused; the supplier's label "lease" is kept as a label while the kind stated is hire-purchase; nothing is
       inferred: every word of the arrangement is the person's or the route's own; no treatment field but the hand-off.
    L2 linked to an asset record: the arrangement names the asset and the asset's record names the arrangement; the
       asset's six facts are unchanged; an asset record of another person is refused.
    L3 the hand-off reads "not inferred" with the regime as stated and the review's row as the register holds it, the
       same whatever the label; a planted treatment is refused; a change is made from the hash; a second person reads
       nothing.
    W  the agreements panel draws the equipment panel beside the premises panel, the asset's page names the
       arrangement, and the panel's fixture is the routes' own answers on made-up parties."""
    import uuid
    from datetime import datetime, timedelta, timezone
    import agentic_core.auth.core as _ac
    import agentic_core.api.agreements as _ag
    tag = uuid.uuid4().hex[:8]
    yday = (datetime.now(timezone.utc).date() - timedelta(days=1)).isoformat()

    def row_of(aid):
        p = _ag._path(_ag.AGREEMENTS)
        return next((x for x in json.loads(p.read_text(encoding="utf-8")) if x.get("id") == aid), None) if p.exists() else None

    #  L0. sign-in off: refused with the agreements' own reason
    monkeypatch.setenv("AUTH_ENABLED", "false")
    off = client.post("/api/v1/agreements/agr-anything/equipment", json={"kind": {"as_stated": "hire", "clause": "1"}})
    assert off.status_code == 403 and off.json()["detail"] == _ag.NOT_KEPT, (off.status_code, off.text[:300])
    assert client.put("/api/v1/agreements/agr-anything/equipment/eqa-x", json={"from_hash": "x"}).status_code == 403

    #  signed in: a first person and a second
    monkeypatch.setenv("AUTH_ENABLED", "true")
    who = {k: f"w1811-{k}-{tag}" for k in ("one", "two")}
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

    def party(body, h=one):
        r = client.post("/api/v1/agreements/parties", headers=h, json=body)
        assert r.status_code == 200, r.text[:300]
        return r.json()["party"]["id"]

    def made_up(h, n):
        sup = party({"kind": "registered_body", "name": f"W1811 Made-up Equipment Supplier Ltd {n} {tag}",
                     "registered_on": "a made-up register (W1811)", "registered_number": f"W1811-{n}-{tag}",
                     "read_from": "the made-up register's page for it (W1811)", "read_on": yday}, h)
        cus = party({"kind": "person", "name": f"Di W1811-Madeup {n} {tag}",
                     "read_from": "the made-up draft's signature block (W1811)", "read_on": yday}, h)
        r = client.post("/api/v1/agreements", headers=h, json={
            "title": f"W1811 made-up equipment agreement {n} {tag}", "text": f"A made-up hire-purchase text ({tag}).",
            "parties": [{"party_id": sup, "role": "supplier"}, {"party_id": cus, "role": "customer"}]})
        assert r.status_code == 200, r.text[:300]
        return r.json(), sup, cus
    a, sup, cus = made_up(one, "one")
    aid = a["id"]
    assert a["equipment"] == {"arrangements": [], "names": _ag.EQUIPMENT_NAMES, "basis": _ag.EQUIPMENT_BASIS,
                              "said": _ag.EQUIPMENT_NONE}, a["equipment"]
    #  an asset record held under it, for the link
    ast = client.post("/api/v1/assets", headers=one, json={"what": f"a made-up laboratory instrument ({tag})",
                                                           "kind": "laboratory_instrument", "owned_by": sup,
                                                           "possessed_by": cus, "agreement_id": aid})
    assert ast.status_code == 200, ast.text[:300]
    asset_id = ast.json()["id"]
    facts_before = client.get(f"/api/v1/assets/{asset_id}", headers=one).json()["facts"]

    def equip(body, h=one, on=None, eid=None):
        url = f"/api/v1/agreements/{on or aid}/equipment" + (f"/{eid}" if eid else "")
        return (client.put if eid else client.post)(url, headers=h, json=body)

    #  L1. each term with its words, its clause, who and when; the label kept as a label
    given = {"kind": {"as_stated": "hire-purchase", "clause": "clause 1"},
             "owns": {"as_stated": "the supplier, until the last instalment is paid", "clause": "clause 7.1"},
             "possesses": {"as_stated": "the customer, from delivery", "clause": "clause 4"},
             "maintains": {"as_stated": "the customer, at its own cost", "clause": "clause 8"},
             "insures": {"as_stated": "the customer, for its full replacement value", "clause": "clause 9"},
             "returned": {"as_stated": f"the instrument and its manuals ({tag})", "clause": "clause 12.2"},
             "returned_when": {"as_stated": "within 14 days of termination", "clause": "clause 12.1"}}
    label = {"as_stated": "lease", "clause": "the cover page"}
    regime = "FRS 102, as the entity's own accounts are prepared (made-up)"
    refused = [
        ({"kind": {"as_stated": "hire"}}, "The clause for purchase, hire, lease, hire-purchase or a service subscription is needed"),
        ({"owns": {"as_stated": "the supplier", "clause": " "}}, "The clause for who owns it is needed"),
        ({"kind": {"as_stated": "finance lease", "clause": "1"}}, "is none of them"),
        ({"rent": {"as_stated": "made-up", "clause": "3"}}, "'rent' is not part of it"),
        ({"owns": "the supplier"}, "('clause') only"),
        ({**given, "supplier_label": {"as_stated": "lease"}}, "The clause for the supplier's label is needed"),
        ({**given, "accounting_treatment": "finance lease"}, _ag.TREATMENT_NOT_ENTERED),
        ({**given, "treatment": "operating lease"}, _ag.TREATMENT_NOT_ENTERED),
        ({}, "No term was given"),
        ({**given, "from_hash": "sha256:x"}, "a change to one is sent with PUT"),
        ({**given, "asset_id": "ast-nothing"}, "'ast-nothing' is not one"),
    ]
    for body, words in refused:
        r = equip(body)
        assert r.status_code == 400 and words in r.json()["detail"], (body, r.status_code, r.text[:300])
    assert "equipment" not in (row_of(aid) or {}), "a refused arrangement was kept"
    r = equip({**given, "supplier_label": label, "reporting_regime": regime, "asset_id": asset_id})
    assert r.status_code == 200, r.text[:300]
    whole = r.json()
    arrs = whole["equipment"]["arrangements"]
    assert len(arrs) == 1 and "said" not in whole["equipment"], whole["equipment"]
    e = arrs[0]
    assert e["id"].startswith("eqa-") and e["version"] == 1 and e["hash"].startswith("sha256:")
    assert list(e["terms"]) == list(_ag.EQUIPMENT_FIELDS) and e["not_entered"] == []
    for k, v in given.items():
        t = e["terms"][k]
        assert set(t) == {"as_stated", "clause", "entered_by", "entered_at"}, t
        assert (t["as_stated"], t["clause"], t["entered_by"]) == (v["as_stated"], v["clause"], who["one"]), t
        assert STAMP.fullmatch(t["entered_at"]), t
    assert e["terms"]["kind"]["as_stated"] == "hire-purchase", "the kind stated was replaced"
    assert {k: e["supplier_label"][k] for k in ("as_stated", "clause", "entered_by")} == (
        {**label, "entered_by": who["one"]}) and e["supplier_label"]["basis"] == _ag.SUPPLIER_LABEL_BASIS
    #  no treatment field but the hand-off's
    assert [k for k in _keys(whole) if "treatment" in k.lower()] == ["accounting_treatment"], list(_keys(whole))
    #  every word of the arrangement (the register's rows apart) is the person's or the route's own
    hand = e["hand_off"]
    own = ({v for t in given.values() for v in t.values()} | set(label.values()) | {regime, who["one"], e["id"], e["hash"],
           asset_id, ast.json()["what"]}
           | set(_ag.EQUIPMENT_FIELDS) | {_ag.PREMISES_NOT_ENTERED, _ag.SUPPLIER_LABEL_BASIS, _ag.HAND_OFF,
                                          _ag.HAND_OFF_BASIS, _ag.HAND_OFF_LISTED_AS}
           | {"id", "version", "hash", "terms", "not_entered", "not_entered_said", "supplier_label", "asset", "hand_off",
              "entered_by", "entered_at", "history", "as_stated", "clause", "basis", "asset_id", "what",
              "accounting_treatment", "listed_as", "reporting_regime", "rows"})
    stray = [s for s in _strings({k: v for k, v in e.items() if k != "hand_off"}
                                 | {"hand_off": {k: v for k, v in hand.items() if k != "rows"}})
             if s not in own and not STAMP.fullmatch(s)]
    assert stray == [], ("the arrangement says something the person did not enter and the route does not say", stray)
    #  a term entered alone: nothing else appears
    b, _, _ = made_up(one, "two")
    alone = equip({"possesses": {"as_stated": "the customer", "clause": "clause 2"}}, on=b["id"])
    assert alone.status_code == 200, alone.text[:300]
    ea = alone.json()["equipment"]["arrangements"][0]
    assert list(ea["terms"]) == ["possesses"] and ea["not_entered"] == [k for k in _ag.EQUIPMENT_FIELDS if k != "possesses"]
    assert ea["supplier_label"] == {"said": _ag.NO_SUPPLIER_LABEL} and ea["asset"] == {"asset_id": None, "said": _ag.NO_ASSET}

    #  L2. both records name each other; the asset's six facts are unchanged
    assert e["asset"] == {"asset_id": asset_id, "what": ast.json()["what"]}, e["asset"]
    seen = client.get(f"/api/v1/assets/{asset_id}", headers=one).json()
    assert seen["arrangements"] == [{"agreement_id": aid, "agreement_title": a["title"], "arrangement_id": e["id"],
                                     "kind": "hire-purchase"}], seen["arrangements"]
    assert seen["facts"] == facts_before, "an asset's fact changed through the arrangement that names it"
    assert all(f["evidence"] == [] for f in seen["facts"]), "the arrangement's insurer was read as the asset's insurance"
    listed = next(x for x in client.get("/api/v1/assets", headers=one).json()["assets"] if x["id"] == asset_id)
    assert listed["arrangements"] == seen["arrangements"] and listed["facts"] == facts_before
    #  another person's asset is refused, as any unknown id is
    a2, s2, c2 = made_up(two, "three")
    ast2 = client.post("/api/v1/assets", headers=two, json={"what": "a made-up drone (W1811)", "kind": "drone",
                                                            "owned_by": s2, "possessed_by": c2, "agreement_id": a2["id"]})
    assert ast2.status_code == 200, ast2.text[:300]
    theirs = equip({"kind": {"as_stated": "hire", "clause": "1"}, "asset_id": ast2.json()["id"]}, on=b["id"])
    assert theirs.status_code == 400 and f"'{ast2.json()['id']}' is not one" in theirs.json()["detail"], theirs.text[:300]
    assert client.get(f"/api/v1/assets/{ast2.json()['id']}", headers=two).json()["arrangements"] == []

    #  L3. the hand-off: "not inferred", the regime as stated, the review's row as the register holds it
    reg = {x["id"]: x for x in json.loads((ROOT / "docs/SOURCES.json").read_text(encoding="utf-8"))["rows"]}
    assert hand["accounting_treatment"] == _ag.HAND_OFF == "not inferred: handed to the entity's money item (P5.9)"
    assert hand["listed_as"] == "declared, not assessed" and hand["basis"] == _ag.HAND_OFF_BASIS
    assert {k: hand["reporting_regime"][k] for k in ("as_stated", "entered_by")} == {"as_stated": regime,
                                                                                    "entered_by": who["one"]}
    assert [x["id"] for x in hand["rows"]] == ["frc-frs-102-periodic-review-2024"]
    frs = hand["rows"][0]
    assert frs["read_on"] == reg[frs["id"]]["read_on"] and frs["stands"] == reg[frs["id"]]["status"] and "status" not in frs
    assert ea["hand_off"]["reporting_regime"] == {"said": _ag.REGIME_NOT_STATED}
    #  the same hand-off whatever the label and the kind: nothing is read from either
    for lab, kind in (("finance lease", "lease"), ("rental", "hire"), ("subscription", "service subscription"),
                      ("lease", "purchase")):
        rr = equip({"kind": {"as_stated": kind, "clause": "1"}, "supplier_label": {"as_stated": lab, "clause": "cover"}},
                   on=b["id"])
        assert rr.status_code == 200, rr.text[:300]
        last = rr.json()["equipment"]["arrangements"][-1]
        assert {k: v for k, v in last["hand_off"].items() if k != "rows"} == {
            "accounting_treatment": _ag.HAND_OFF, "listed_as": _ag.HAND_OFF_LISTED_AS,
            "reporting_regime": {"said": _ag.REGIME_NOT_STATED}, "basis": _ag.HAND_OFF_BASIS}, (lab, last["hand_off"])
        assert last["terms"]["kind"]["as_stated"] == kind and last["supplier_label"]["as_stated"] == lab
    #  a change, from the hash
    eid, h1 = e["id"], e["hash"]
    stale = equip({"from_hash": "sha256:" + "0" * 64, "maintains": {"as_stated": "x", "clause": "8"}}, eid=eid)
    assert stale.status_code == 409 and "not the version this change was made from" in stale.json()["detail"]
    assert equip({"from_hash": h1, "maintains": given["maintains"]}, eid=eid).status_code == 400
    assert equip({"from_hash": h1, "accounting_treatment": "x"}, eid=eid).json()["detail"] == _ag.TREATMENT_NOT_ENTERED
    ch = equip({"from_hash": h1, "maintains": {"as_stated": "the supplier, on a service plan", "clause": "clause 8.2"}},
               eid=eid)
    assert ch.status_code == 200, ch.text[:300]
    e2 = ch.json()["equipment"]["arrangements"][0]
    assert e2["version"] == 2 and e2["hash"] != h1 and e2["terms"]["maintains"]["clause"] == "clause 8.2"
    assert {k: e2["terms"][k] for k in given if k != "maintains"} == {k: e["terms"][k] for k in given if k != "maintains"}
    assert [x["hash"] for x in e2["history"]] == [h1] and e2["asset"] == e["asset"] and e2["hand_off"] == hand
    assert equip({"from_hash": e2["hash"]}, eid="eqa-nothing").status_code == 404
    #  a second person: as for no agreement
    for body, eid2 in (({"kind": {"as_stated": "hire", "clause": "1"}}, None), ({"from_hash": e2["hash"]}, eid)):
        r2 = equip(body, h=two, eid=eid2)
        assert r2.status_code == 404 and r2.json()["detail"] == f"No agreement record {aid} was found.", r2.text[:300]

    #  W. the panel, its wiring, the asset's page and the fixture
    src = ROOT / "apps/workstation-superapp/src"
    agp = (src / "components/AgreementsPanel.tsx").read_text(encoding="utf-8")
    assert "import EquipmentPanel from './law/EquipmentPanel';" in agp and agp.count("<EquipmentPanel ") == 1
    assert agp.index("<PremisesPanel ") < agp.index("<EquipmentPanel "), "the equipment panel is not beside the premises"
    ep = (src / "components/law/EquipmentPanel.tsx").read_text(encoding="utf-8")
    assert set(re.findall(r"/api/v\d+/[\w/{}.-]*", ep)) == {"/api/v1/agreements", "/api/v1/assets"}, re.findall(
        r"/api/v\d+/[\w/{}.-]*", ep)
    assert "apiJson(" in ep and "fetch(" not in ep and "axios" not in ep
    for routes_own in ("{x.hand_off.basis}", "${x.hand_off.accounting_treatment}", "${x.supplier_label.basis}",
                       "{x.not_entered_said}", "{equipment.basis}", "{row.not_read}"):
        assert routes_own in ep, routes_own
    assert not re.search(r"(?i)finance lease|operating lease|right-of-use|capitalis|balance sheet", ep)
    asp = (src / "components/AssetsPanel.tsx").read_text(encoding="utf-8")
    assert "(open.arrangements ?? []).map(" in asp and 'data-testid="asset-arrangement"' in asp
    test = (src / "components/law/EquipmentPanel.test.tsx").read_text(encoding="utf-8")
    assert "import EquipmentPanel from './EquipmentPanel';" in test and "import AssetsPanel from '../AssetsPanel';" in test
    fx = json.loads((src / "components/law/EquipmentPanel.fixture.json").read_text(encoding="utf-8"))
    bodies = [v["body"] for v in fx.values() if isinstance(v, dict) and isinstance(v.get("body"), dict)
              and isinstance(v["body"].get("equipment"), dict)]
    assert len(bodies) >= 3, len(bodies)
    for bd in bodies:
        for x in bd["equipment"]["arrangements"]:
            assert x["hand_off"]["accounting_treatment"] == _ag.HAND_OFF, bd["id"]
        assert all("W1811" in p["party"]["name"] for p in bd["parties"]), "a party in the fixture is not made up"
