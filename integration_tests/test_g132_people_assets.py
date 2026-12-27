"""G132 (P18.20, "people and things, optional"; the Owner's decision 8 of 24 Dec 2026: "a person's seat may state one
word from a fixed list for the kind of engagement, and nothing else about the person").

One guard per ACCEPT clause of P18.20, and the round's own: (1) a word outside the fixed list is refused; (2) any other
field about the person is refused, and the person's record gains exactly one field; (3) an AI seat with an engagement
word is refused, and an AI is never shown or counted as employed (zero employees by default); (4) a cost line entered by
a machine is refused; (5) no tax, payroll or statutory figure is produced; and an entity's physical assets are optional,
entity-isolated, virtual only and kept as the entity's records. Sign-in is turned on by monkeypatch in each test's own
process (the switches are never written); made-up people, entities and stores in each test's own folder; nothing leaves
the machine and no entity is deleted."""
from __future__ import annotations

import asyncio
import json
import pathlib
import sys
import uuid

import pytest
from fastapi import HTTPException

ROOT = pathlib.Path(__file__).resolve().parents[1]
NN = {"names_no_person": True}     # G146: the person entering a text states that it names no person
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import _m11_people, client  # noqa: E402,F401

#  the stored keys of a person's fill before G132 (W1800, W2202 and the review mark): the record gains one field
BEFORE_G132 = {"kind", "label", "account_id", "entered_by", "entered_at", "owner_id", "verified", "review_account",
               "state", "history", "past"}
PERSON_FIELDS_REFUSED = ("email", "phone", "salary", "pay_wst", "contract", "start_date", "date_of_birth", "address",
                         "national_insurance", "hours", "title", "notes")
STATUTORY = ("tax", "paye", "payroll", "national_insurance", "pension", "vat", "allowance", "statutory", "gross", "net_")


def _world(client, monkeypatch, tmp_path, tag):
    from agentic_core.api import assets as _as
    N, H, ea, eb, ec, paths = _m11_people(client, monkeypatch, tmp_path, tag)
    store = tmp_path / "entity_assets.json"
    monkeypatch.setattr(_as, "_entity_store", lambda: store)
    return {"N": N, "H": H, "ea": ea, "eb": eb, "ec": ec, "paths": paths, "store": store}


def _done(W):
    for p in W["paths"][2:]:
        pathlib.Path(p).unlink(missing_ok=True)


def _put(client, W, sid, body, h="ann", v=None):
    return client.put(f"/api/v1/people/{v or W['ea']}/seats/{sid}/fill", headers=W["H"][h], json=body)


def _service_account(monkeypatch):
    """A made-up service identity in this test's own users store: an account no person signs in to."""
    from agentic_core.auth import core
    users = core._load_users()
    sid = str(uuid.uuid4())
    users["g132-service-identity"] = {"username": "g132-service-identity", "user_id": sid, "role": "user",
                                      "service_identity": True}
    core._save_users(users)
    return sid


def _keys(x):
    if isinstance(x, dict):
        return set(x) | {k for v in x.values() for k in _keys(v)}
    if isinstance(x, list):
        return {k for v in x for k in _keys(v)}
    return set()


# ── ACCEPT (1) and (2): one word from the fixed list, and nothing else about the person ─────────────────────────────
def test_g132_a_seat_states_one_engagement_word_from_the_fixed_list_and_nothing_else_about_the_person(
        client, monkeypatch, tmp_path):
    """L1 the list is the item's four words; each is kept and shown to the owner; a word outside it (another word, a
       capitalised one, a phrase, a number) is refused 422 by its value and the store's bytes are unchanged;
    L2 any other field about the person (contact, pay, contract, dates, personal data) is refused 422 by its name;
    L3 the person's stored record gains exactly one field over its keys before G132: engagement;
    L4 another account reading the seats (a member) sees the label and state only, never the word."""
    from agentic_core.api import people as _pp
    W = _world(client, monkeypatch, tmp_path, "g132a")
    seats_p = W["paths"][0]
    try:
        assert _pp.ENGAGEMENTS == ("employee", "contractor", "adviser", "volunteer"), _pp.ENGAGEMENTS
        assert _pp.FILL_FIELDS == ("kind", "label", "account_id", "engagement"), _pp.FILL_FIELDS
        for word in _pp.ENGAGEMENTS:
            r = _put(client, W, "dir_finance", {"kind": "person", "label": "Made-up Person", "engagement": word,
                                                "account_id": W["N"]["bo_id"]})
            assert r.status_code == 200, (word, r.text[:300])
            assert r.json()["fill"]["engagement"] == word, r.json()
        for bad in ("Employee", "staff", "worker", "employee contractor", "freelancer", "intern", 3, ["employee"],
                    "employee "):
            raw = seats_p.read_bytes()
            r = _put(client, W, "cascade_cto", {"kind": "person", "label": "Made-up", "engagement": bad})
            assert r.status_code == 422 and "'engagement'" in r.json()["detail"], (bad, r.status_code, r.text[:200])
            assert seats_p.read_bytes() == raw, bad
        #  L2
        for field in PERSON_FIELDS_REFUSED:
            raw = seats_p.read_bytes()
            r = _put(client, W, "cascade_cto", {"kind": "person", "label": "Made-up", "engagement": "employee",
                                                field: "made-up"})
            assert r.status_code == 422 and f"'{field}'" in r.json()["detail"], (field, r.status_code)
            assert seats_p.read_bytes() == raw, field
        #  L3
        kept = json.loads(seats_p.read_text(encoding="utf-8"))[W["ea"]]["dir_finance"]
        assert set(kept) - BEFORE_G132 == {"engagement"} and kept["engagement"] == "volunteer", sorted(kept)
        for p in kept.get("past") or []:
            assert set(p) - BEFORE_G132 <= {"engagement"}, sorted(p)
        #  L4
        bo = client.get(f"/api/v1/people/{W['ea']}/seats", headers=W["H"]["bo"])
        assert bo.status_code == 200, bo.text[:200]
        mine = next(s for s in bo.json()["seats"] if s["seat_id"] == "dir_finance")["fill"]
        assert mine["engagement"] == "volunteer", mine       # the holder sees their own
        _put(client, W, "dir_finance", {"kind": "person", "label": "Made-up Other", "engagement": "employee"})
        _put(client, W, "cascade_cto", {"kind": "person", "label": "Made-up Holder", "engagement": "adviser",
                                        "account_id": W["N"]["bo_id"]})
        bo = client.get(f"/api/v1/people/{W['ea']}/seats", headers=W["H"]["bo"]).json()
        other = next(s for s in bo["seats"] if s["seat_id"] == "dir_finance")["fill"]
        assert other["label"] == "Made-up Other" and other["engagement"] is None, other
    finally:
        _done(W)


# ── ACCEPT (3): an AI seat never carries an engagement word; zero employees by default ──────────────────────────────
def test_g132_an_ai_seat_with_an_engagement_word_is_refused_and_an_ai_is_never_counted_as_employed(
        client, monkeypatch, tmp_path):
    """L1 an entity with no person in any seat counts 0 employees: every seat a platform resource or vacant, and no
       platform resource's fill carries an engagement word;
    L2 an engagement word with no person in the seat (kind none) is refused 422 with the sentence, nothing written;
    L3 an engagement word for an account that is a service identity is refused 422, nothing written;
    L4 a person stated employee counts 1; a contractor counts none; ending the fill counts 0 again."""
    from agentic_core.api import people as _pp
    W = _world(client, monkeypatch, tmp_path, "g132b")
    seats_p = W["paths"][0]
    seats = f"/api/v1/people/{W['ea']}/seats"
    try:
        a = client.get(seats, headers=W["H"]["ann"]).json()
        assert tuple(a) == _pp.SEATS_ANSWER_KEYS and a["employees"] == 0, sorted(a)
        assert all(s["fill"]["kind"] in ("platform_resource", "none") for s in a["seats"]), a["seats"]
        assert all("engagement" not in s["fill"] for s in a["seats"]), "an AI's fill carries an engagement word"
        assert "employ" not in _pp.PLATFORM_RESOURCE, _pp.PLATFORM_RESOURCE
        b = client.get(f"/api/v1/people/{W['eb']}/seats", headers=W["H"]["ann"]).json()
        assert b["employees"] == 0 and b["vacant"] == 8, (b["employees"], b["vacant"])
        before = seats_p.read_bytes() if seats_p.exists() else None
        for word in _pp.ENGAGEMENTS:
            r = _put(client, W, "cascade_cfo", {"kind": "none", "engagement": word})
            assert (r.status_code, r.json()) == (422, {"detail": _pp.AI_NEVER_EMPLOYED}), (word, r.text[:200])
        sid = _service_account(monkeypatch)
        r = _put(client, W, "cascade_cfo", {"kind": "person", "label": "Made-up", "account_id": sid,
                                            "engagement": "employee"})
        assert (r.status_code, r.json()) == (422, {"detail": _pp.AI_NEVER_EMPLOYED}), r.text[:200]
        assert (seats_p.read_bytes() if seats_p.exists() else None) == before, "an AI seat's word was written"
        assert _put(client, W, "dir_finance", {"kind": "person", "label": "Made-up One",
                                               "engagement": "employee"}).status_code == 200
        assert _put(client, W, "dir_strategy", {"kind": "person", "label": "Made-up Two",
                                                "engagement": "contractor"}).status_code == 200
        assert client.get(seats, headers=W["H"]["ann"]).json()["employees"] == 1
        assert _put(client, W, "dir_finance", {"kind": "none"}).status_code == 200
        assert client.get(seats, headers=W["H"]["ann"]).json()["employees"] == 0
    finally:
        _done(W)


# ── ACCEPT (4): a cost line entered by a machine is refused ──────────────────────────────────────────────────────────
def test_g132_a_cost_line_entered_by_a_machine_is_refused_and_writes_nothing(client, monkeypatch, tmp_path):
    """L1 the owner's cost line (a lease, depreciation) is kept as entered, in virtual WST;
    L2 the same call from a service identity, or a loop principal, is refused 403 before anything is read or
       written, for every write (an asset, a record); the store's bytes are unchanged;
    L3 a body naming who entered it (entered_by) is refused by its name: nothing claims to be a person's entry."""
    from agentic_core.api import assets as _as
    from agentic_core.auth import loop_principals as lp
    W = _world(client, monkeypatch, tmp_path, "g132c")
    base = f"/api/v1/assets/entities/{W['ea']}"
    try:
        a = client.post(base, headers=W["H"]["ann"], json={**NN, "what": "a made-up lathe", "kind": "machinery",
                                                            "held": "leased"})
        assert a.status_code == 200, a.text[:300]
        aid = a.json()["asset_id"]
        for kind, amt in (("lease", 120.5), ("depreciation", 40)):
            r = client.post(f"{base}/{aid}/records", headers=W["H"]["ann"],
                            json={"kind": kind, "on": "2026-12-01", "amount_wst": amt})
            assert r.status_code == 200, r.text[:300]
        rec = r.json()["records"][-1]
        assert (rec["amount_wst"], rec["currency"], rec["virtual"], rec["entered_by"]) == (
            40.0, "WST (virtual)", True, "owner"), rec
        raw = W["store"].read_bytes()
        machines = ({"username": "g132-svc", "user_id": str(uuid.uuid4()), "role": "user", "service_identity": True},
                    {"username": lp.NAMES[lp.ROLES[0]], "user_id": uuid.uuid4().hex, "role": lp.LOOP_ROLE,
                     "account_kind": lp.ACCOUNT_KIND, "made_by": lp.COMMAND, "loop_role": lp.ROLES[0]})
        for m in machines:
            for call in (lambda: _as.add_entity_asset_record(W["ea"], aid, {"kind": "lease", "on": "2026-12-02",
                                                                            "amount_wst": 1}, m),
                         lambda: _as.add_entity_asset(W["ea"], {**NN, "what": "a made-up van", "kind": "vehicles",
                                                                "held": "owned"}, m)):
                with pytest.raises(HTTPException) as e:
                    asyncio.run(call())
                assert (e.value.status_code, e.value.detail) == (403, _as.MACHINE_REFUSED), e.value.detail
        assert W["store"].read_bytes() == raw, "a machine's cost line was written"
        r = client.post(f"{base}/{aid}/records", headers=W["H"]["ann"],
                        json={"kind": "lease", "on": "2026-12-03", "amount_wst": 1, "entered_by": "a person"})
        assert r.status_code == 422 and "'entered_by'" in r.json()["detail"], r.text[:200]
        assert W["store"].read_bytes() == raw
    finally:
        _done(W)


# ── ACCEPT (5): no tax, payroll or statutory figure is produced ──────────────────────────────────────────────────────
def test_g132_no_tax_payroll_or_statutory_figure_is_produced_for_a_word_or_an_asset(client, monkeypatch, tmp_path):
    """L1 the assets' answers are closed sets of keys, none of them a tax, payroll or statutory figure, and nothing is
       summed: a figure is echoed exactly as entered, or "not stated";
    L2 a figure on a record that is not a cost line (safety, insurance, utilisation) is refused: it is noted only;
    L3 a person stated employee is paid nothing by it: the pay runs' answer carries no new key, and no line, total or
       statutory figure appears for the word;
    L4 the entity-asset code imports no ledger, economy or payment module, and REAL_MONEY_ENABLED stays off."""
    import ast
    from agentic_core.api import assets as _as
    from agentic_core.api import people as _pp
    W = _world(client, monkeypatch, tmp_path, "g132d")
    base = f"/api/v1/assets/entities/{W['ea']}"
    try:
        aid = client.post(base, headers=W["H"]["ann"], json={**NN, "what": "made-up office space", "kind": "offices",
                                                              "held": "leased"}).json()["asset_id"]
        for body in ({"kind": "lease", "on": "2026-11-01", "amount_wst": 100},
                     {"kind": "depreciation", "on": "2026-11-30", "amount_wst": 33.33},
                     {"kind": "maintenance", "on": "2026-12-01"},
                     {"kind": "insurance", "on": "2026-12-01", **NN, "note": "cover noted by the owner"}):
            assert client.post(f"{base}/{aid}/records", headers=W["H"]["ann"], json=body).status_code == 200, body
        got = client.get(base, headers=W["H"]["ann"]).json()
        assert tuple(got) == _as.ENTITY_ANSWER_KEYS and got["real_money"] is False, sorted(got)
        a = got["assets"][0]
        assert tuple(a) == _as.ENTITY_ASSET_KEYS, sorted(a)
        assert all(tuple(r) == _as.RECORD_KEYS for r in a["records"]), a["records"]
        assert [r["amount_wst"] for r in a["records"]] == [100.0, 33.33, _as.NOT_STATED, _as.NOT_STATED], a["records"]
        flat = {k.lower() for k in _keys(got)}
        assert not {k for k in flat if any(w in k for w in STATUTORY + ("total", "sum", "book_value"))}, flat
        for kind in ("safety", "insurance", "utilisation"):
            r = client.post(f"{base}/{aid}/records", headers=W["H"]["ann"],
                            json={"kind": kind, "on": "2026-12-02", "amount_wst": 5})
            assert r.status_code == 422, (kind, r.status_code)
        #  L3
        assert _put(client, W, "dir_finance", {"kind": "person", "label": "Made-up Employee",
                                               "engagement": "employee"}).status_code == 200
        runs = client.get(f"/api/v1/people/{W['ea']}/pay-runs", headers=W["H"]["ann"])
        assert runs.status_code == 200 and tuple(runs.json()) == _pp.RUNS_ANSWER_KEYS, runs.text[:300]
        assert _pp.RUN_KEYS == ("run_id", "vsb_id", "lines", "total_wst", "currency", "status", "cca_id",
                                "composed_by", "composed_at", "postings", "released_at", "note", "real_money_moved")
        assert all(tuple(p["fill"]) == _pp.FILL_KEYS["person"] for p in runs.json()["payable_seats"])
        assert not {k for k in _pp.FILL_KEYS["person"] if any(w in k for w in STATUTORY)}
        #  L4
        src = (ROOT / "agentic_core/api/assets.py").read_text(encoding="utf-8")
        part = src[src.index("# ══ G132"):]
        mods = {n.module or "" for n in ast.walk(ast.parse(part)) if isinstance(n, ast.ImportFrom)}
        mods |= {a.name for n in ast.walk(ast.parse(part)) if isinstance(n, ast.Import) for a in n.names}
        assert not {m for m in mods if any(w in m for w in ("ledger", "economy", "payment", "rail", "stripe"))}, mods
        from agentic_core import config
        assert not getattr(config, "REAL_MONEY_ENABLED", False)
    finally:
        _done(W)


# ── the assets: optional, of fixed kinds, entity-isolated, kept with the entity ─────────────────────────────────────
def test_g132_an_entitys_physical_assets_are_optional_isolated_and_held_as_the_entitys_records(
        client, monkeypatch, tmp_path):
    """L1 an established entity has no asset and needs none: the list is empty, needed False, the store unwritten;
    L2 the kinds, how held and the record kinds are the fixed lists; a word outside each is refused, so is a body
       field outside the allow-list and a contact detail in the text;
    L3 entity-isolated: another person's entity is 404 as an id naming none, for reads and writes; one entity's list
       holds none of another's; a record naming an asset of another entity is 404; the store is keyed by entity;
    L4 a disposal marks the asset disposed, keeps it, and refuses any further record (409); nothing is removed;
    L5 the records name no person: entered by "owner", no account id, label or name in the store."""
    from agentic_core.api import assets as _as
    W = _world(client, monkeypatch, tmp_path, "g132e")
    A, B = f"/api/v1/assets/entities/{W['ea']}", f"/api/v1/assets/entities/{W['eb']}"
    try:
        got = client.get(A, headers=W["H"]["ann"])
        assert got.status_code == 200 and (got.json()["assets"], got.json()["listed"], got.json()["needed"]) == (
            [], 0, False), got.text[:300]
        assert _as.NONE_NEEDED in got.json()["said"] and not W["store"].exists()
        assert len(_as.ENTITY_KINDS) == 10 and _as.HELD_AS == ("owned", "leased", "supplied"), _as.ENTITY_KINDS
        assert set(_as.RECORD_KINDS) >= {"acquisition", "maintenance", "utilisation", "depreciation", "safety",
                                         "insurance", "disposal"}
        for kind in _as.ENTITY_KINDS:
            for held in _as.HELD_AS:
                r = client.post(A, headers=W["H"]["ann"], json={**NN, "what": f"made-up {kind}", "kind": kind, "held": held})
                assert r.status_code == 200, (kind, held, r.text[:200])
        n = len(json.loads(W["store"].read_text(encoding="utf-8"))[W["ea"]])
        for body in ({**NN, "what": "x", "kind": "spaceship", "held": "owned"}, {**NN, "what": "x", "kind": "computers",
                     "held": "borrowed"}, {**NN, "what": "x", "kind": "computers", "held": "owned", "value": 3},
                     {**NN, "what": "call 07700 900123", "kind": "computers", "held": "owned"},
                     {**NN, "what": "a.person@example.com", "kind": "computers", "held": "owned"}, {**NN, "what": "",
                     "kind": "computers", "held": "owned"}):
            r = client.post(A, headers=W["H"]["ann"], json=body)
            assert r.status_code == 422, (body, r.status_code)
        #  L3
        mine = client.post(B, headers=W["H"]["ann"], json={**NN, "what": "made-up stock", "kind": "inventory",
                                                            "held": "supplied"}).json()["asset_id"]
        other_ent = f"/api/v1/assets/entities/{W['ec']}"
        for resp in (client.get(other_ent, headers=W["H"]["ann"]),
                     client.post(other_ent, headers=W["H"]["ann"], json={**NN, "what": "made-up", "kind": "vehicles",
                                                                         "held": "owned"}),
                     client.get(A, headers=W["H"]["bo"])):
            assert resp.status_code in (404, 423), (resp.status_code, resp.text[:200])
            if resp.status_code == 404:
                assert "No entity" in resp.json()["detail"], resp.text[:200]
        a_ids = {x["asset_id"] for x in client.get(A, headers=W["H"]["ann"]).json()["assets"]}
        b_ids = {x["asset_id"] for x in client.get(B, headers=W["H"]["ann"]).json()["assets"]}
        assert b_ids == {mine} and not a_ids & b_ids and len(a_ids) == n, (len(a_ids), b_ids)
        r = client.post(f"{A}/{mine}/records", headers=W["H"]["ann"], json={"kind": "maintenance", "on": "2026-12-01"})
        assert r.status_code == 404, r.text[:200]
        doc = json.loads(W["store"].read_text(encoding="utf-8"))
        assert set(doc) == {W["ea"], W["eb"]} and W["ec"] not in doc, set(doc)
        #  L4
        aid = sorted(a_ids)[0]
        assert client.post(f"{A}/{aid}/records", headers=W["H"]["ann"],
                           json={"kind": "disposal", "on": "2026-12-10", **NN, "note": "sold for scrap"}).status_code == 200
        r = client.post(f"{A}/{aid}/records", headers=W["H"]["ann"], json={"kind": "maintenance", "on": "2026-12-11"})
        assert r.status_code == 409, r.text[:200]
        again = next(x for x in client.get(A, headers=W["H"]["ann"]).json()["assets"] if x["asset_id"] == aid)
        assert again["state"] == "disposed" and len(again["records"]) == 1, again
        #  L5
        text = W["store"].read_text(encoding="utf-8")
        for who in (W["N"]["ann"], W["N"]["ann_id"], W["N"]["bo"], W["N"]["bo_id"]):
            assert who not in text, "an asset record names a person"
    finally:
        _done(W)


def test_g132_the_assets_routes_are_in_the_census_and_reached_through_the_entitys_own_check():
    """The three routes are declared once, each through _entity_owner (the seats' own reach and H26), every write
    also refusing a machine first."""
    import inspect
    from agentic_core.api import assets as _as
    paths = {(m, r.path) for r in _as.router.routes for m in getattr(r, "methods", ())}
    for want in (("GET", "/api/v1/assets/entities/{vsb_id}"), ("POST", "/api/v1/assets/entities/{vsb_id}"),
                 ("POST", "/api/v1/assets/entities/{vsb_id}/{asset_id}/records")):
        assert want in paths, want
    for fn, write in ((_as.entity_assets, False), (_as.add_entity_asset, True), (_as.add_entity_asset_record, True)):
        src = inspect.getsource(fn)
        assert f"_entity_owner(vsb_id, user, write={write})" in src, fn.__name__
    src = inspect.getsource(_as._entity_owner)
    assert src.index("_machine(u)") < src.index("_people._entity("), "a machine is refused before the entity is read"


def test_g132_review2_the_register_claims_no_erasure_of_an_entitys_assets_that_nothing_performs():
    """G132 review 2: no route erases an entity or its records (decision 19), so the retention register's row for
    entity_assets.json must not say the assets are erased with the entity, and FU-3140 says that part is not built."""
    import re
    rows = [r for r in json.loads((ROOT / "docs/RETENTION_REGISTER.json").read_text(encoding="utf-8"))["stores"]
            if r.get("store") == "entity_assets.json"]
    assert len(rows) == 1
    erases = [p for p in (ROOT / "agentic_core").rglob("*.py")
              if re.search(r"@router\.delete\(\s*[\"'][^\"']*(vsb|entit)", p.read_text(encoding="utf-8"))
              #  CHANGED ON PURPOSE (G172, 2026-12-26): G149's waiting census names the store in a table and opens none
              #  (test_g149_the_waiting_census_opens_no_store_), so it erases nothing; a delete route in it is still read
              or "entity_assets" in p.read_text(encoding="utf-8") and p.name != "assets.py"
              and p.relative_to(ROOT).as_posix() != "agentic_core/api/_waiting_census.py"]
    #  G183: G159's bundle READS the store, by its two tables of what a business's file holds and a person's does not: the
    #  assets go to the business's own owner and stay as they were (driven: test_g183_the_stores_left_out_are_read_by_no_bundle_).
    #  It erases none: its name anywhere else there, or a delete route in it, is an eraser again
    from bundle_left_out import BUNDLE, beside_the_table
    erases = [p for p in erases if p.relative_to(ROOT).as_posix() != BUNDLE or beside_the_table("entity_assets", carried=True)
              or "@router.delete(" in p.read_text(encoding="utf-8")]
    assert not erases, erases
    assert "erased with the entity" not in rows[0]["kept"], rows[0]["kept"]
    assert "not built" in rows[0]["kept"]
    fu = [r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]
          if r.get("id") == "FU-3140"]
    assert len(fu) == 1 and "Not built: erasing them with the entity" in fu[0]["why"]


# ══ G132's landing (W3457; review 1's residual): an asset's free text holds no person's data ═════════════════════════
def test_g132_landing_an_assets_free_text_is_screened_for_personal_data(client, monkeypatch, tmp_path):
    """The asset's "what" and a record's "note" go through the platform's one privacy screen (contribute.personal_shapes):
    a UK postcode's and a National Insurance number's shape, and a name on the Owner's private-marker list, are refused
    422 (the shape named, never the text) and nothing is written; an email and a phone number stay refused as before;
    a plain description is kept. A person's name on no list has no screen yet (FU-3160, open)."""
    markers = tmp_path / "markers.txt"
    markers.write_text("Zarqa Madeupname\n", encoding="utf-8")
    monkeypatch.setenv("WORKSTATION_PRIVATE_MARKERS", str(markers))
    W = _world(client, monkeypatch, tmp_path, "g132p")
    A = f"/api/v1/assets/entities/{W['ea']}"
    try:
        ok = client.post(A, headers=W["H"]["ann"], json={**NN, "what": "made-up laptop", "kind": "computers", "held": "owned"})
        assert ok.status_code == 200, ok.text[:200]
        aid = ok.json()["asset_id"]
        before = W["store"].read_text(encoding="utf-8")
        for text in ("kept at SW1A 1AA", "issued to QQ 12 34 56 C", "the laptop Zarqa Madeupname uses",
                     "a.person@realmail.co.uk", "ring 07700 900123"):
            r = client.post(A, headers=W["H"]["ann"], json={**NN, "what": text, "kind": "computers", "held": "owned"})
            assert r.status_code == 422, (text, r.status_code, r.text[:200])
            assert text not in r.text, "the refusal echoes the text"
            r = client.post(f"{A}/{aid}/records", headers=W["H"]["ann"],
                            json={"kind": "maintenance", "on": "2026-12-01", **NN, "note": text})
            assert r.status_code == 422, (text, r.status_code, r.text[:200])
        assert W["store"].read_text(encoding="utf-8") == before, "a refused text was written"
        r = client.post(f"{A}/{aid}/records", headers=W["H"]["ann"],
                        json={"kind": "maintenance", "on": "2026-12-01", **NN, "note": "screen replaced"})
        assert r.status_code == 200, r.text[:200]
    finally:
        _done(W)
