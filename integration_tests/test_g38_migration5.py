"""G38 (merged round: BM-10 W3111, BM-11 W3112 + FU-2259; P16.13, P16.14). Migration 5: Established Business Genesis
(the second pathway on the real eight stages, the blueprint whose digest binds its approvals, the restricted customer
entity born through the ONE birth writer) and assimilation through the organisation (people, channels, messages,
meetings, knowledge, agreements, assets and projects written through each store's own writer, with no pay into WST).

One guard per absorbed brief (test_w3111_ for P16.13, test_w3112_ for P16.14), each driving its ACCEPT clauses, a
route guard, and static guards over the modules the round wrote. Every record is made up here (made-up names and
example.com addresses); sign-in is turned on by monkeypatch in each test's own process; nothing leaves the machine."""
from __future__ import annotations

import ast
import asyncio
import datetime
import hashlib
import json
import pathlib
import shutil
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
G38_MODULES = ("migration/blueprint.py", "migration/assimilate.py")
#  the new-business journey, pinned: the digest of each function's own source text as it stood before G38 (the
#  journey's code paths and answers are byte-identical: BM-10 adds a pathway beside it and changes nothing of it).
#  CHANGED ON PURPOSE by G40 (SC15, W2327; P10.24): JourneyRequest gains evidence_id and evidence_vsb_id, and
#  genesis_journey reads the founder's own evidence for stage 3; the pins are G40's, and BM-10 still changes neither
NEW_BUSINESS_PINS = {
    "agentic_core/api/genesis.py": {
        "JourneyRequest": "bec1ed17afd3be45", "genesis_status": "96bd142ebb7f2012",
        "genesis_journey": "957f8fa94bbea31a", "EstablishRequest": "727e9a1b12246a20",
        "_save_claimed1736": "344c0d43b8a39485", "genesis_establish": "a3b8e501f1fa89c2",
        #  CHANGED ON PURPOSE (merged round G186, FU-9909, 2026-12-27): genesis_journey hands the bill's writer the journey's
        #  owner; its stages, guards and machinery are unchanged; was ac75acc051861eac
        #  CHANGED ON PURPOSE (merged round G165, W3516, 2026-12-26; pinned at G164's join): the bill of materials' prompt
        #  says what a figure may be (_FIGURES); the journey's stages and machinery are unchanged; was a0ae233ff1eda1af
        #  CHANGED ON PURPOSE (merged round G108c, P18.2 clause 1, W3470, 2026-12-25): genesis_journey's engines_used
        #  comment says the journey calls no BDP pipeline (BDP's eight stages are drafted at /establish from the record);
        #  a comment only - the journey's stages, guards and machinery are unchanged; was a93f11c4d4668ea9
        #  CHANGED ON PURPOSE (merged round G107 review, wave 4, 2026-12-25): a new entity's swarm template carries the
        #  centres it was born with and the catalogue's others latent (_entity_coe107); the journey's stages are unchanged
        #  CHANGED ON PURPOSE (merged round G31, AP-16 W3315, 2026-12-21): the establish stream answers through the one
        #  AG-UI adapter (agui_respond with the request); the journey's stages and machinery are unchanged
        #  CHANGED ON PURPOSE (merged round G62, FU-2089, landed 2026-12-23): both establish paths record the id they
        #  minted on the request (_g62_vsb_id), so an unsaved entity's roster entry is undone; the stages are unchanged
        #  CHANGED ON PURPOSE (merged round G109, P18.3, landed W3458, 2026-12-25): the establish stream's event says
        #  whether the entity's delivery swarm is composed for it by its organisation design or the fixed four
        #  (organisation_design_error); was 2438000522d225a4
        #  CHANGED ON PURPOSE (G171, W3506, 2026-12-26): both establish paths give the shipped repository's commit through
        #  vsb._commit_said, so one git refused is said as refused with no id; the stages are unchanged. The two were
        #  5f75475c6c6e59c0 and db74b5175ebc4edb
        #  CHANGED ON PURPOSE (G155, FU-3443, landed W3508, 2026-12-26): two of genesis_journey's prompts tell the model to
        #  write no figure the person did not state (figures_rule); its stages, guards and machinery are unchanged; was
        #  39a10a102233b0d2
        #  CHANGED ON PURPOSE (G165, FU-3443, landed W3516, 2026-12-26): a third prompt, the bill of materials', ends with the
        #  same rule on figures; its stages, guards and machinery are unchanged; was a0ae233ff1eda1af
        #  CHANGED ON PURPOSE (G193, FU-3781, W3545, 2026-12-27): the summary leaves a reversed sale and cost off the figures and
        #  says how many, and each sale says what reversed it (no figure is typed in it); its stages and what it reads
        #  are unchanged; journey_summary1825 was 11aa0d368000c6e3
        "genesis_establish_stream": "bf536b063df4ba50", "journey_summary1825": "b59a2af4a1376c62"},
    "agentic_core/api/vsb.py": {"_CONCEPT_TO_COMMERCIALISE_STAGES": "183a0fc842d14a4b"},
}
REAL_STAGES = ("intake", "research", "design", "build", "validate", "commercialise", "genome", "launch")


@pytest.fixture(autouse=True)
def _own_customer_list(monkeypatch, tmp_path):
    from agentic_core.migration import mandate as _m
    monkeypatch.setattr(_m, "customer_entities_path", lambda: tmp_path / "g38_customer_entities.json")


@pytest.fixture(autouse=True)
def _own_logs(monkeypatch, tmp_path):
    from agentic_core.auth import access_grants as AG
    from agentic_core.mcp import grants as G
    monkeypatch.setattr(G, "ledger_path", lambda: tmp_path / "g38_grants.json")
    monkeypatch.setattr(AG, "log_path", lambda: tmp_path / "g38_access_log.jsonl")


@pytest.fixture(autouse=True)
def _leave_no_migration_records():
    """What a test here made under data/migrations/ is taken out when it ends."""
    from agentic_core.migration import mandate as _m
    root = pathlib.Path(_m.root())
    before = {p for p in root.rglob("*")} if root.exists() else set()
    existed = root.exists()
    yield
    if not root.exists():
        return
    if not existed:
        shutil.rmtree(root, ignore_errors=True)
        return
    made = sorted((p for p in root.rglob("*") if p not in before), key=lambda p: len(p.parts), reverse=True)
    for p in made:
        if p.is_dir() and not p.is_symlink():
            shutil.rmtree(p, ignore_errors=True)
        elif p.exists() or p.is_symlink():
            p.unlink(missing_ok=True)


@pytest.fixture(scope="module")
def g38_client():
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


def _people(monkeypatch, tmp_path, tag, users=("rep", "a", "b"), admins=("adm",)):
    from agentic_core.auth import core
    if not core._AUTH_DEPS_OK:
        pytest.skip("auth crypto deps not installed")
    store = tmp_path / f"{tag}_users.json"
    monkeypatch.setattr(core, "_USER_STORE", store)
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    run = uuid.uuid4().hex[:6]
    pw = f"{tag} a made-up password {run}"
    full = {k: f"{tag}-{k}-{run}" for k in tuple(users) + tuple(admins)}
    ids = {k: str(uuid.uuid4()) for k in full}
    store.write_text(json.dumps({
        n: {"user_id": ids[k], "username": n, "role": "admin" if k in admins else "user",
            "hashed_password": core._pwd_ctx.hash(pw), "created_at": "2026-11-29T00:00:00Z", "api_keys": []}
        for k, n in full.items()}), encoding="utf-8")
    monkeypatch.setenv("AUTH_ENABLED", "true")
    who = {k: {"username": n, "user_id": ids[k], "role": "admin" if k in admins else "user"}
           for k, n in full.items()}
    return full, who, pw


def _in(days=0.0):
    t = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=days)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _doc(name="G38 made-up trading business", target=None):
    from agentic_core.migration import synthetic
    return {"entity_target": target or {"kind": "new", "name": name},
            "sources": [{"source_id": synthetic.make_source()["source_id"]}],
            "datasets": ["people", "comms", "records"], "operations": ["discover", "read", "stage", "import", "export"],
            "purposes": ["represent the business's own records on the platform"], "expires_at": _in(days=30),
            "basis_of_authority": "the business's sole director (as stated)"}


def _blueprint(mid, target="new", subsidiaries=(), mode="shadow"):
    from agentic_core.migration import mandate as M
    src = M.current(mid)["versions"][-1]["doc"]["sources"][0]["source_id"]
    t = {"kind": target, **({"subsidiaries": list(subsidiaries)} if subsidiaries else {})}
    return {"areas": ["people", "channels", "knowledge"], "sources": [src], "specs": ["identity"],
            "crosswalk_rules": ["derived from (mandate, ref)"], "authority_plan": [], "equivalence": [],
            "graph": {"stage": {"after": []}, "assimilate": {"after": ["stage"]}}, "rehearsal_plan": [],
            "rpo_rto": {"rpo_minutes": 60, "rto_minutes": 240}, "mode": mode, "target": t}


def _born(rep, **kw):
    """A mandate for a new business, its blueprint approved, and the restricted customer entity born."""
    from agentic_core.api import genesis as GN
    from agentic_core.migration import blueprint as BP, mandate as M
    mid = M.make(_doc(), by=rep)["mandate_id"]
    v = BP.propose(mid, _blueprint(mid, **kw), by=rep)
    BP.approve(mid, v["current"]["digest"], by=rep)
    out = GN.established_genesis(mid, rep)
    return mid, out


def _land(mid, by, name, header, rows):
    """A made-up CSV landed, normalised and validated; returns its validated references in file order."""
    from agentic_core.migration import spec as S, staging as ST
    before = {r["source_ref"] for r in ST.zone_records(mid, "validated")}
    text = ",".join(header) + "\n" + "".join(",".join(r) + "\n" for r in rows)
    item, p = ST.new_upload(mid)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text.encode("utf-8"))
    ST.land(mid, item, name, by=by)
    ST.normalise(mid, S.identity())
    ST.validate(mid, S.identity())
    got = [r for r in ST.zone_records(mid, "validated") if r["source_ref"] not in before]
    return [r["source_ref"] for r in sorted(got, key=lambda r: [int(x) for x in r["source_ref"].split(":")[1:]])]


def _bytes_under(folder, word):
    folder = pathlib.Path(folder)
    if not folder.exists():
        return []
    return [p for p in folder.rglob("*") if p.is_file() and word.encode("utf-8") in p.read_bytes()]


def _pins(path, names):
    src = (ROOT / path).read_bytes().decode("utf-8").replace("\r\n", "\n")
    out = {}
    for n in ast.parse(src).body:
        nm = getattr(n, "name", None) or next((getattr(t, "id", "") for t in getattr(n, "targets", [])), None)
        if nm in names:
            out[nm] = hashlib.sha256(ast.get_source_segment(src, n, padded=False).encode()).hexdigest()[:16]
    return out


def _birth_writers():
    """Every place in agentic_core/ (but the profile's own module) that enters assurance.entity.birth."""
    out = []
    for f in sorted((ROOT / "agentic_core").rglob("*.py")):
        rel = f.relative_to(ROOT).as_posix()
        if rel == "agentic_core/assurance/entity.py":
            continue
        tree = ast.parse(f.read_text(encoding="utf-8"))
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and (n.module or "").endswith("assurance.entity") and any(
                    a.name == "birth" for a in n.names):
                out.append(rel)
            if isinstance(n, ast.Attribute) and n.attr == "birth" and isinstance(n.value, ast.Name) \
                    and n.value.id in ("_ae", "entity", "_entity"):
                out.append(rel)
    return sorted(set(out))


# ══ W3111 (BM-10; P16.13) ═════════════════════════════════════════════════════════════════════════════════════════════

def test_w3111_established_genesis_maps_onto_the_real_stages_binds_approvals_and_bears_a_restricted_entity(
        monkeypatch, tmp_path):
    """W3111 (BM-10, P16.13). ACCEPT:
    L1 every BMAF stage of an established business maps onto one of the eight real stages or "after launch";
       commercialise and genome read "not applicable: an established business", never done;
    L2 a blueprint change voids its approvals: approved() answers none, an approval of the old digest is refused, and
       the pathway refuses to bear the entity until a person approves the current digest;
    L3 the entity is born restricted and a customer business through the ONE birth writer (genesis_hook.born; the census
       of birth writers is unchanged), its one profile carrying migration_profile at birth; an existing target is not
       born again, its profile gains the key on its write;
    L4 a parent with subsidiaries: each subsidiary its own entity with its own profile, born_of naming its parent,
       nothing of the parent's copied;
    L5 the new-business journey's code is byte-identical (each function's source pinned) and its stage table too;
    L6 discovery reads only the mandate's sources (an unnamed source is refused before anything is read);
    L7 only the representative acts: a machine is refused, another person meets the unknown id."""
    from agentic_core.api import genesis as GN, vsb as V
    from agentic_core.assurance import entity as AE
    from agentic_core.migration import blueprint as BP, mandate as M
    from fastapi import HTTPException
    _, who, _ = _people(monkeypatch, tmp_path, "w3111")
    rep = who["rep"]
    #  L1
    mapped = dict(V.ESTABLISHED_STAGES)
    assert set(mapped.values()) <= set(REAL_STAGES) | {V.AFTER_LAUNCH}, mapped
    assert not set(mapped.values()) & set(V.ESTABLISHED_NOT_APPLICABLE), "no stage maps onto commercialise or genome"
    st = GN.established_stages("shadow")
    assert st["not_applicable"] == {"commercialise": V.NOT_APPLICABLE_ESTABLISHED,
                                    "genome": V.NOT_APPLICABLE_ESTABLISHED}
    assert V.NOT_APPLICABLE_ESTABLISHED == "not applicable: an established business"
    assert all(r["capability_digest"] == st["stages"][0]["capability_digest"] for r in st["stages"])
    assert [r["stage"] for r in st["stages"] if r["state"] == "done"][-1] == "restricted entity"
    #  L2
    mid = M.make(_doc(), by=rep)["mandate_id"]
    v1 = BP.propose(mid, _blueprint(mid), by=rep)
    d1 = v1["current"]["digest"]
    BP.approve(mid, d1, by=rep)
    assert BP.approved(mid)["digest"] == d1
    changed = _blueprint(mid)
    changed["rpo_rto"] = {"rpo_minutes": 30, "rto_minutes": 240}
    v2 = BP.propose(mid, changed, by=rep)
    assert v2["current"]["digest"] != d1
    assert BP.approved(mid) is None, "a change voids every approval"
    assert [a["state"] for a in v2["approvals"]] == ["voided"]
    with pytest.raises(BP.Refused) as e:
        BP.approve(mid, d1, by=rep)
    assert e.value.status == 409
    with pytest.raises(HTTPException) as hx:
        GN.established_genesis(mid, rep)
    assert hx.value.status_code == 409 and not M.born_entities(mid)
    BP.approve(mid, v2["current"]["digest"], by=rep)
    #  L7 before the birth
    for bad in ({"username": "biobus", "user_id": "biobus", "role": "service"}, who["a"], who["adm"]):
        with pytest.raises(HTTPException) as hx:
            GN.established_genesis(mid, bad)
        assert hx.value.status_code in (403, 404)
    with pytest.raises(HTTPException) as hx:
        GN.established_genesis(mid, who["a"])
    with pytest.raises(HTTPException) as hu:
        GN.established_genesis(str(uuid.uuid4()), who["a"])
    assert (hx.value.status_code, hx.value.detail) == (hu.value.status_code, hu.value.detail) == (404, GN.ESTABLISHED_NOT_FOUND)
    with pytest.raises(BP.Refused) as e:
        BP.propose(mid, _blueprint(mid), by=who["a"])
    assert e.value.status == 404
    #  L3
    births = _birth_writers()
    assert births == ["agentic_core/org/genesis_hook.py"], births
    out = GN.established_genesis(mid, rep)
    [parent] = out["entities"]
    vid = parent["vsb_id"]
    ent = V._load_vsb(vid)
    assert ent["restricted"] is True and ent["customer_business"] is True and ent["stage"] == "build"
    assert ent["established"]["blueprint_digest"] == v2["current"]["digest"]
    h = AE.history(vid)
    assert len(h) == 1 and h[0]["written"].startswith("at birth: Established Business Genesis"), h
    mp = h[0]["migration_profile"]
    assert {k: mp[k] for k in AE.MIGRATION_PROFILE_KEYS} == {
        "mandate_id": mid, "mode": "shadow", "target_kind": "new", "restricted": True,
        "born_at": ent["established"]["born_at"]}
    assert h[0]["mcp_profile"]["outbound_rows"] == []
    assert M.entity_of(M.current(mid)) == vid and M.born_entities(mid)[0]["role"] == "parent"
    from agentic_core.auth import owner_ids
    assert owner_ids.is_customer_entity(vid)
    with pytest.raises(HTTPException) as hx:
        GN.established_genesis(mid, rep)
    assert hx.value.status_code == 409, "one mandate bears its entity once"
    #  a new-business entity's profile carries no migration_profile
    nb = f"vsb-{uuid.uuid4().hex[:10]}"
    from agentic_core.org.genesis_hook import born
    with born(nb):
        V._save_vsb({"vsb_id": nb, "name": "G38 made-up new business", "owner_id": who["b"]["username"],
                     "owner_account_id": who["b"]["user_id"], "stage": "intake", "status": "operating"})
    assert "migration_profile" not in AE.history(nb)[0] and AE.history(nb)[0]["written"] == "at birth: /establish"
    #  an existing target: not born again; restricted on its write, the key appended
    own = f"vsb-{uuid.uuid4().hex[:10]}"
    V._save_vsb({"vsb_id": own, "name": "G38 made-up existing business", "owner_id": rep["username"],
                 "owner_account_id": rep["user_id"], "stage": "launch", "status": "operating"})
    mid_e = M.make(_doc(target={"kind": "existing", "vsb_id": own}), by=rep)["mandate_id"]
    ve = BP.propose(mid_e, _blueprint(mid_e, target="existing"), by=rep)
    BP.approve(mid_e, ve["current"]["digest"], by=rep)
    oe = GN.established_genesis(mid_e, rep)
    assert oe["entities"] == [{"vsb_id": own, "role": "existing", "born": False}]
    he_ = AE.history(own)
    assert "migration_profile" in he_[-1] and "migration_profile" not in he_[0], he_
    assert V.is_restricted(own)
    #  review 2 of G38: made restricted ONCE - a second act would overwrite what activation is to restore
    with pytest.raises(HTTPException) as hx2:
        GN.established_genesis(mid_e, rep)
    assert hx2.value.status_code == 409
    assert V._load_vsb(own)["status_before_restriction"] == "operating"
    #  L4
    _, outp = _born(rep, target="parent_with_subsidiaries", subsidiaries=["G38 made-up north branch",
                                                                         "G38 made-up south branch"])
    par = outp["entities"][0]["vsb_id"]
    kids = [e["vsb_id"] for e in outp["entities"][1:]]
    assert len(kids) == 2
    pe = V._load_vsb(par)
    for k in kids:
        ke = V._load_vsb(k)
        assert ke["born_of"]["parent"] == par and ke["restricted"] is True
        assert AE.history(k)[0]["parent_vsb"] == par
        assert AE.history(k)[0]["migration_profile"]["mandate_id"] == pe["established"]["mandate_id"]
        assert ke["name"] != pe["name"] and ke["established"]["role"] == "subsidiary"
        assert not set(ke) - set(pe) - {"born_of"}, "a child holds nothing the parent's record does not hold by kind"
        assert AE.evidence(k) and all(x["of"] == k for x in AE.evidence(k))
    #  L5
    for path, want in NEW_BUSINESS_PINS.items():
        assert _pins(path, tuple(want)) == want, f"{path}: the new-business journey changed"
    assert [s[0] for s in V._CONCEPT_TO_COMMERCIALISE_STAGES] == list(REAL_STAGES)
    #  L6
    from agentic_core.migration import synthetic
    other = synthetic.make_source()["source_id"]
    with pytest.raises(BP.Refused) as e:
        BP.discover(mid, ["people"], [other], by=rep)
    assert e.value.status == 403
    d = BP.discover(mid, ["people", "channels"], by=rep)
    assert [a["area"] for a in d["areas"]] == ["people", "channels"]
    assert all(a["blind_spots"] for a in d["areas"]), "nothing landed yet: each area is a blind spot, never empty"
    bad = _blueprint(mid)
    bad["sources"] = [other]
    with pytest.raises(BP.Refused):
        BP.propose(mid, bad, by=rep)


def test_w3111_a_restricted_entity_refuses_every_outward_and_cascade_act_and_records_proposals(
        g38_client, monkeypatch, tmp_path):
    """W3111 (BM-10, P16.13 clause 2). A restricted entity refuses every outward act (a ship, a listing, a payment, a
    pay run, an outbound MCP call) and every cascade action (the shared mover guard every cascade, evolution and
    orchestration calls; the chief's instruction; tending), each after the caller's own owner check (another person
    meets the unknown id); a proposal is still recorded. Another entity's profile is answered as an unknown id."""
    from agentic_core.api import vsb as V
    from agentic_core.mcp import perimeter as P
    from fastapi import HTTPException
    client = g38_client
    full, who, pw = _people(monkeypatch, tmp_path, "w3111r")
    rep = who["rep"]
    _, out = _born(rep)
    vid = out["entities"][0]["vsb_id"]

    def sign_in(k):
        t = client.post("/api/v1/auth/token", data={"username": full[k], "password": pw})
        assert t.status_code == 200, (k, t.status_code, t.text[:200])
        return {"Authorization": f"Bearer {t.json()['access_token']}"}
    H = {k: sign_in(k) for k in ("rep", "a")}
    from agentic_core import holds
    monkeypatch.setattr(holds, "is_open", lambda *a, **k: True)      # H26 opened for this test's accounts only
    acts = [("post", f"/api/v1/vsb/{vid}/repo/ship", None), ("post", f"/api/v1/vsb/{vid}/repo/cascade", {}),
            ("post", f"/api/v1/vsb/{vid}/evolution/apply", None),
            ("post", f"/api/v1/vsb/{vid}/chief/instruct", {"instruction": "make a plan"}),
            ("post", f"/api/v1/vsb/{vid}/tending", {"auto_economy": True}),
            ("post", f"/api/v1/marketplace/listings/from-entity/{vid}", None),
            ("post", f"/api/v1/people/{vid}/pay-runs", {"lines": []}),
            ("post", f"/api/v1/people/{vid}/pay-runs/run-000000000000/release", None),
            ("post", "/api/v1/economy/transfer", {"from_vsb": vid, "to_vsb": vid, "amount": 1.0, "memo": "x"})]
    for method, url, body in acts:
        r = getattr(client, method)(url, headers=H["rep"], **({"json": body} if body is not None else {}))
        assert r.status_code == 409 and "restricted customer business" in r.text, (url, r.status_code, r.text[:300])
        r2 = getattr(client, method)(url, headers=H["a"], **({"json": body} if body is not None else {}))
        assert r2.status_code in (403, 404) and "restricted" not in r2.text, (url, r2.status_code, r2.text[:200])
    #  review 2 of G38: the payments and the bill that reach the transfer by another route (an invoice's settlement, a
    #  contract's settlement) and an invoice put before its payer are refused too, after the owner check
    from agentic_core.api import economy as E
    from agentic_core.economy import invoices as INV
    monkeypatch.setattr(INV, "get", lambda i: {"invoice_id": i, "issuer_vsb": vid, "payer_vsb": vid, "number": "g38",
                                               "total_wst": 1.0, "state": "approved"})
    monkeypatch.setattr(E, "_read_contracts", lambda: [{"id": "ctr-g38r2", "client_vsb": vid, "provider_vsb": vid,
                                                        "price_wst": 1.0}])
    for url in ("/api/v1/economy/invoices/inv-0123456789/settle", "/api/v1/economy/invoices/inv-0123456789/approve",
                "/api/v1/economy/contracts/ctr-g38r2/settle"):
        r = client.post(url, headers=H["rep"])
        assert r.status_code == 409 and "restricted customer business" in r.text, (url, r.status_code, r.text[:300])
        r2 = client.post(url, headers=H["a"])
        assert r2.status_code in (403, 404) and "restricted" not in r2.text, (url, r2.status_code, r2.text[:200])
    for mover in V.RESTRICTED_ACTS:
        with pytest.raises(HTTPException) as hx:
            V.refuse_restricted(V._load_vsb(vid), mover)
        assert hx.value.status_code == 409
    with pytest.raises(HTTPException):
        V._refuse_gated(V._load_vsb(vid), "swarm run")
    #  MCP outbound: an admitted row (by monkeypatch only) still refuses the restricted entity's call
    monkeypatch.setattr(P, "admission", lambda row_id: {"admitted": True, "row": {"id": "g38-ref", "tools": []}})
    with pytest.raises(P.Refused) as pe:
        P.call("g38-ref", "anything", {}, entity=vid)
    assert pe.value.step == "restricted"
    #  a proposal is still recorded: a proposal of mitosis is not an act on the world
    r = client.post(f"/api/v1/economy/living-vsbs/{vid}/propose-mitosis", headers=H["rep"], json={})
    assert "restricted customer business" not in r.text, r.text[:300]
    #  another entity's profile: the unknown id's answer
    ra = client.get(f"/api/v1/vsb/{vid}", headers=H["a"])
    ru = client.get(f"/api/v1/vsb/vsb-{uuid.uuid4().hex[:10]}", headers=H["a"])
    assert ra.status_code == ru.status_code == 404 and "migration_profile" not in ra.text
    rr = client.get(f"/api/v1/vsb/{vid}", headers=H["rep"])
    assert rr.status_code == 200 and "migration_profile" in rr.text


# ══ W3112 (BM-11; P16.14) ═════════════════════════════════════════════════════════════════════════════════════════════

def _org(monkeypatch, tmp_path, tag):
    from agentic_core.migration import mandate as M
    full, who, pw = _people(monkeypatch, tmp_path, tag)
    rep = who["rep"]
    mid, out = _born(rep)
    vid = out["entities"][0]["vsb_id"]
    run = uuid.uuid4().hex[:6]
    word = "".join(chr(97 + int(c, 16)) for c in run)          # a label holds letters only
    names = [f"Madeup{chr(65 + i)} Person{word}" for i in range(4)]
    ppl = _land(mid, rep, "people.csv", ["source_id", "label", "role_as_stated"],
                [[f"U{i}", names[i], "Manager" if i == 0 else "Clerk"] for i in range(4)])
    return {"mid": mid, "vid": vid, "rep": rep, "who": who, "full": full, "pw": pw, "names": names, "people": ppl,
            "run": run, "M": M}


def test_w3112_assimilation_refuses_credentials_and_pay_keeps_authorship_and_reruns_without_duplicates(
        monkeypatch, tmp_path):
    """W3112 (BM-11, P16.14). ACCEPT:
    L1 no password or credential is imported: a record carrying one is refused by its field, written nowhere;
    L2 no pay field reaches the people or seat writers from migration/ (a salary refused, by both writers) and no
       performance field; a static guard: nothing under migration/ calls a pay-run function;
    L3 an imported message keeps its author (the imported person through the crosswalk) and its original time and is
       marked imported; a channel's batch is ONE write of its document (FU-2259);
    L4 a kill mid-batch and a rerun leave zero duplicates (people and messages);
    L5 every write asked the authority register first (FU-2731): a stale fence refuses the record;
    L6 QEP content is never crossed: a religious record is refused;
    L7 an ACL'd knowledge item is invisible to a non-member and to a member it is not mapped to; an open one is read;
    L8 FU-2642: every imported project and person names its customer entity (owner_ids.customer_entity_of);
    L9 only the representative acts, with sign-in on, under an approval of the current blueprint."""
    from agentic_core.api import people as PE
    from agentic_core.auth import owner_ids
    from agentic_core.migration import assimilate as AS, authority as AU, blueprint as BP, crosswalk as XW
    from agentic_core.org import comms, knowledge, meetings
    o = _org(monkeypatch, tmp_path, "w3112")
    mid, vid, rep, names = o["mid"], o["vid"], o["rep"], o["names"]
    #  L9 first: nobody else acts
    for bad in ({"username": "biobus", "user_id": "biobus", "role": "service"}, o["who"]["a"], o["who"]["adm"]):
        with pytest.raises(AS.Refused) as e:
            AS.batch(mid, "person", o["people"], by=bad)
        assert e.value.status in (403, 404)
    monkeypatch.setenv("AUTH_ENABLED", "false")
    with pytest.raises(AS.Refused):
        AS.batch(mid, "person", o["people"], by=rep)
    #  with sign-in off the one person's own mandate, blueprint and entity: still no assimilation (no store keeps a
    #  person's record then)
    from agentic_core.api import genesis as GN
    from agentic_core.migration import mandate as M
    mid_off = M.make(_doc(), by=None)["mandate_id"]
    BP.approve(mid_off, BP.propose(mid_off, _blueprint(mid_off), by=None)["current"]["digest"], by=None)
    GN.established_genesis(mid_off, None)
    off_refs = _land(mid_off, None, "people.csv", ["source_id", "label", "role_as_stated"], [["U0", "Madeup Off", "x"]])
    with pytest.raises(AS.Refused) as e:
        AS.batch(mid_off, "person", off_refs, by=None)
    assert e.value.status == 409 and str(e.value) == AS.SIGNED_OUT
    monkeypatch.setenv("AUTH_ENABLED", "true")
    #  L4 a kill mid-batch, then the rerun
    with pytest.raises(AS.Killed):
        AS.batch(mid, "person", o["people"], by=rep, crash_after=2)
    assert len(PE.imported_people(vid)) == 2
    out = AS.batch(mid, "person", o["people"], by=rep)
    assert out["written"] == 4 and not out["refused"], out
    assert len(PE.imported_people(vid)) == 4, "zero duplicates"
    assert {p["label"] for p in PE.imported_people(vid)} == set(names)
    assert all(p["member"] is False and p["vsb_id"] == vid for p in PE.imported_people(vid))
    assert AS.batch(mid, "person", o["people"], by=rep)["written"] == 4 and len(PE.imported_people(vid)) == 4
    #  L1 and L2
    secret = _land(mid, rep, "accounts.csv", ["source_id", "label", "password"], [["U9", "Madeup Nine", "hunter2x"]])
    pay = _land(mid, rep, "staff.csv", ["source_id", "label", "salary"], [["U8", "Madeup Eight", "32000"]])
    perf = _land(mid, rep, "reviews.csv", ["source_id", "label", "performance_score"], [["U7", "Madeup Seven", "4"]])
    for refs, word in ((secret, "password"), (pay, "pay field"), (perf, "performance")):
        if not refs:                                    # the staging screens held it: it never reached validated
            assert word == "password", (word, "a pay or performance file is validated, then refused by its field")
            continue
        r = AS.batch(mid, "person", refs, by=rep)
        assert r["written"] == 0 and len(r["refused"]) == 1 and word in r["refused"][0]["why"], r
    for values in ({"label": "x", "password": "hunter2x"}, {"label": "x", "api_token": "t"},
                   {"label": "x", "note": "$2b$12$" + "a" * 53}):
        assert "never imported" in AS._refusal("person", values) and AS._refusal("channel", values)
    assert len(PE.imported_people(vid)) == 4
    assert "hunter2x" not in json.dumps(PE.imported_people(vid)) and "32000" not in json.dumps(PE.imported_people(vid))
    assert "pay field" in PE.migration_field_refusal({"label": "x", "hourlyRate": "12"})
    assert PE.migration_field_refusal({"label": "x", "hourlyRate": "12"}, "route") is None
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as hx:
        PE._fill_body({"kind": "person", "label": "Madeup", "salary": "1"}, caller="migration")
    assert "pay field" in str(hx.value.detail)
    _no_pay_run_from_migration()
    #  channels, then messages (L3)
    ch = _land(mid, rep, "channels.csv", ["source_id", "kind", "title", "members"],
               [["C1", "public", "general", "U0;U1"], ["C2", "private", "managers", "U0;U2"]])
    assert AS.batch(mid, "channel", ch, by=rep)["written"] == 2
    c1msgs = [["C1", f"U{i % 2}", f"made-up note {i} {o['run']}", f"2025-0{1 + i % 9}-1{i % 9}T09:0{i % 6}:00Z"]
              for i in range(6)]
    msgs = [["C2", "U2", f"a private made-up note {o['run']}", "2024-12-31T23:59:59Z"]] + c1msgs
    mr = _land(mid, rep, "messages.csv", ["channel", "author", "body", "at"], msgs)
    writes = []
    real = comms._write
    #  G71 (FU-2816), changed on purpose: a channel is segments now, and a batch is ONE COMMIT of its head (its segment
    #  and buckets are written first, a bounded few files whatever the channel's length); the commits are counted
    monkeypatch.setattr(comms, "_write", lambda p, d: (writes.append(p.parent.name) if p.name == "head.json" else None,
                                                       real(p, d))[1])
    with pytest.raises(AS.Killed):
        AS.batch(mid, "message", mr, by=rep, crash_after=6)     # C2's one written; C1's five pending are lost
    assert writes == [comms.imported_channel_id(AS._read(mid)['channels'][AS._key(mid, 'channel', 'C2')])]
    writes.clear()
    out = AS.batch(mid, "message", mr, by=rep)
    assert out["written"] == 7 and not out["refused"], out
    assert sorted(writes) == sorted(set(writes)) and len(writes) == 1, "C1's six messages: ONE commit (FU-2259)"
    c1 = comms.imported_channel_id(AS._read(mid)["channels"][AS._key(mid, "channel", "C1")])
    c2 = comms.imported_channel_id(AS._read(mid)["channels"][AS._key(mid, "channel", "C2")])
    got = comms.read_messages(vid, c1)["messages"]
    assert len(got) == 6, "zero duplicates after the kill and the rerun"
    person_ws = {p["label"]: p["ws_id"] for p in PE.imported_people(vid)}
    for m, src in zip(sorted(got, key=lambda m: m["seq"]), c1msgs):
        assert m["imported"] is True and m["author"] is None and m["author_kind"] == "imported"
        assert m["body"] == src[2] and m["at"] == src[3], "the original time is kept"
        assert m["author_ref"] == person_ws[names[int(src[1][1:])]] and m["author_label"] == names[int(src[1][1:])]
        assert m["source_ref"] in mr
    assert len(comms.read_messages(vid, c2)["messages"]) == 1
    chans = {c["channel_id"]: c for c in comms.read_channels(vid)}
    assert chans[c1]["kind"] == "announcements" and chans[c2]["kind"] == "group" and chans[c2]["members"] == []
    #  review 2 of G38: a source's messages interleaved across channels (an export in time order) are still ONE write
    #  per channel per batch (FU-2259), each channel's kept in the order given
    mix = _land(mid, rep, "messages2.csv", ["channel", "author", "body", "at"],
                [[("C1", "C2")[i % 2], "U0", f"made-up mixed note {i} {o['run']}", f"2025-02-0{1 + i}T10:00:00Z"]
                 for i in range(6)])
    writes.clear()
    assert AS.batch(mid, "message", mix, by=rep)["written"] == 6
    assert sorted(writes) == sorted({c1, c2}), ("one commit per channel per batch (FU-2259; G71 review 1)", writes)
    assert [m["body"].split()[3] for m in comms.read_messages(vid, c1)["messages"][-3:]] == ["0", "2", "4"]
    #  L5: every write asks the authority register (a stale fence refuses it, nothing written)
    projects = _land(mid, rep, "projects.csv", ["title", "description"], [["G38 made-up refit", "a made-up plan"]])
    real_admit = AU.admit_write
    monkeypatch.setattr(AU, "admit_write", lambda *a, **k: (_ for _ in ()).throw(AU.StaleFence("a stale fence", 409)))
    r = AS.batch(mid, "project", projects, by=rep)
    assert r["written"] == 0 and "stale" in r["refused"][0]["why"], r
    monkeypatch.setattr(AU, "admit_write", real_admit)
    with pytest.raises(AU.Refused):
        AU.admit_write(mid, "person", "workstation", AU.holder(mid, "person")["fence"], "ws-x")
    with pytest.raises(AU.StaleFence):
        AU.admit_write(mid, "person", "source", AU.holder(mid, "person")["fence"] + 1, "ws-x")
    assert any(w["object_type"] == "message" for w in AU._read(mid)["writes"])
    #  L8 (FU-2642)
    r = AS.batch(mid, "project", projects, by=rep)
    assert r["written"] == 1, r
    from agentic_core.projects import api as PJ
    proj = PJ._load(PJ.imported_project_id(AS._read(mid)["records"] and
                                           next(w for w, x in AS._read(mid)["records"].items()
                                                if x["object_type"] == "project")))
    assert proj.vsb_id == vid and proj.imported["mandate_id"] == mid
    assert owner_ids.customer_entity_of(json.loads(proj.model_dump_json()), "projects") == vid
    assert owner_ids.customer_entity_of(PE.imported_people(vid)[0], "people") == vid
    #  L6
    qep = _land(mid, rep, "kb_religious.csv", ["kind", "title", "body", "acl", "author", "at"],
                [["manual", "made-up", "Tafsir of Surah Al-Baqarah verse 255 for the halaqa", "everyone", "U0",
                  "2025-02-02T10:00:00Z"]])
    r = AS.batch(mid, "knowledge", qep, by=rep)
    assert r["written"] == 0 and "religious content" in r["refused"][0]["why"], r
    #  L7
    kb = _land(mid, rep, "knowledge.csv", ["kind", "title", "body", "acl", "author", "at"],
               [["policy", "G38 made-up leave policy", "made-up policy text", "everyone", "U0", "2025-02-02T10:00:00Z"],
                ["manual", "G38 made-up pay bands", "made-up private text", "U0;U1", "U1", "2025-03-03T10:00:00Z"]])
    assert AS.batch(mid, "knowledge", kb, by=rep)["written"] == 2
    recs = {r["title"]: r for r in knowledge._read(vid)["records"]}
    open_, closed = recs["G38 made-up leave policy"], recs["G38 made-up pay bands"]
    assert closed["scope"]["kind"] == "acl" and closed["scope"]["accounts"] == []
    assert len(closed["scope"]["imported_acl"]) == 2

    class _Here:
        ids = {rep["user_id"], o["who"]["a"]["user_id"]}
    assert knowledge.readable(open_, vid, rep["user_id"], _Here()) is True
    for me in (rep["user_id"], o["who"]["a"]["user_id"], o["who"]["b"]["user_id"]):
        assert knowledge.readable(closed, vid, me, _Here()) is False, "an ACL'd item: nobody but its mapped members"
    assert knowledge.readable(open_, vid, o["who"]["b"]["user_id"], _Here()) is False, "a non-member reads nothing"
    #  meetings, agreements, assets: through their own writers, imported
    mt = _land(mid, rep, "meetings.csv", ["title", "starts_at", "organiser", "attendees", "notes"],
               [["G38 made-up board review", "2025-04-04T10:00Z", "U0", "U1;U2", "made-up notes"]])
    assert AS.batch(mid, "meeting", mt, by=rep)["written"] == 1
    m = [x for x in meetings._read(vid)["meetings"] if x.get("imported")][0]
    assert m["starts_at"] == "2025-04-04T10:00Z" and m["organiser"] is None and len(m["imported_attendees"]) == 2
    ag = _land(mid, rep, "agreements.csv", ["source_id", "title", "text", "parties", "at"],
               [["A1", "G38 made-up lease", "made-up lease text", "U0;Madeup Landlord Ltd", "2023-01-01T00:00:00Z"]])
    assert AS.batch(mid, "agreement", ag, by=rep)["written"] == 1
    at = _land(mid, rep, "assets.csv", ["what", "kind", "agreement", "owned_by", "at"],
               [["a made-up van", "vehicle", "A1", "Madeup Landlord Ltd", "2023-02-02T00:00:00Z"]])
    assert AS.batch(mid, "asset", at, by=rep)["written"] == 1
    from agentic_core.api import agreements as AGR, assets as AST
    a1 = [x for x in AGR._read(AGR.AGREEMENTS) if x.get("imported") and x.get("mandate_id") == mid][0]
    s1 = [x for x in AST._read(AST.ASSETS) if x.get("imported") and x.get("mandate_id") == mid][0]
    assert a1["concerns_entity"] == vid and s1["agreement_id"] == a1["id"] and s1["concerns_entity"] == vid
    assert owner_ids.customer_entity_of(a1, "agreements.json") == vid
    #  the crosswalk holds an entry for every record assimilated; staging moved each past validated
    xw = {e["source_id"] for e in XW.entries(mid, checked=True)}
    assert set(o["people"]) | set(mr) | set(kb) <= xw
    #  no approval of the current blueprint: nothing assimilated
    cur = BP.current(mid)["doc"]
    cur["areas"] = cur["areas"] + ["assets"]
    BP.propose(mid, cur, by=rep)
    with pytest.raises(AS.Refused) as e:
        AS.batch(mid, "person", o["people"], by=rep)
    assert e.value.status == 409


def _no_pay_run_from_migration():
    """No module under agentic_core/migration/ reaches a pay-run function of api/people.py (by import or attribute),
    and none writes a seat."""
    from agentic_core.api import people as PE
    banned = set(PE.PAY_RUN_FUNCTIONS) | {"fill_seat", "fill_state", "leave_seat", "_move"}
    for f in sorted((ROOT / "agentic_core" / "migration").rglob("*.py")):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        aliases = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and n.module == "agentic_core.api.people":
                assert not {a.name for a in n.names} & banned, (f.name, [a.name for a in n.names])
            if isinstance(n, ast.ImportFrom) and n.module == "agentic_core.api":
                aliases |= {a.asname or a.name for a in n.names if a.name == "people"}
        for n in ast.walk(tree):
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in aliases:
                assert n.attr not in banned, (f.name, n.attr)


def test_w3112_erasure_reaches_every_assimilated_record_and_the_knowledge_index_through_the_one_journal(
        monkeypatch, tmp_path):
    """W3112 (BM-11, P16.14). One data subject's erasure (retention.erase_subject, the ONE journal) reaches every
    assimilated record that is theirs or names them: the person, the messages they wrote, the knowledge item they wrote
    and every derived answer resting on it (the R05 index), their membership of an imported channel and meeting; each
    record keeps its place with the tombstone; another person's records stay. A whole mandate's erasure keeps the
    business's assimilated records (decision 19)."""
    from agentic_core import retention as R
    from agentic_core.api import people as PE
    from agentic_core.auth import erase_person as EP
    from agentic_core.config import data_path
    from agentic_core.migration import assimilate as AS
    from agentic_core.org import comms, knowledge
    assert "migrations/assimilated" in EP.SUBJECT_HOOKS
    o = _org(monkeypatch, tmp_path, "w3112e")
    mid, vid, rep, names = o["mid"], o["vid"], o["rep"], o["names"]
    AS.batch(mid, "person", o["people"], by=rep)
    AS.batch(mid, "channel", _land(mid, rep, "channels.csv", ["source_id", "kind", "title", "members"],
                                   [["C1", "private", "made-up room", "U0;U1"]]), by=rep)
    body0 = f"made-up words of the first person {o['run']}"
    body1 = f"made-up words of the second person {o['run']}"
    AS.batch(mid, "message", _land(mid, rep, "messages.csv", ["channel", "author", "body", "at"],
                                   [["C1", "U0", body0, "2025-01-01T09:00:00Z"],
                                    ["C1", "U1", body1, "2025-01-01T09:01:00Z"]]), by=rep)
    kb = _land(mid, rep, "knowledge.csv", ["kind", "title", "body", "acl", "author", "at"],
               [["lesson", f"made-up lesson {o['run']}", f"made-up lesson body {o['run']}", "everyone", "U0",
                 "2025-02-02T10:00:00Z"]])
    AS.batch(mid, "knowledge", kb, by=rep)
    rid = knowledge.imported_record_id(next(w for w, x in AS._read(mid)["records"].items()
                                            if x["object_type"] == "knowledge"))
    with knowledge._lock(vid):
        doc = knowledge._read(vid)
        doc["derived"].append({"derived_id": "ka-" + uuid.uuid4().hex[:12], "asked_by": rep["user_id"],
                               "question": "made-up", "sentences": [{"text": "x"}],
                               "sources": [{"record_id": rid, "version": 1}], "revoked": False})
        knowledge._write(vid, doc)
    subject = {p["label"]: p["ws_id"] for p in PE.imported_people(vid)}[names[0]]
    org = pathlib.Path(data_path("org", vid))
    assert _bytes_under(org, body0) and _bytes_under(data_path("people"), names[0])
    out = R.erase_subject(mid, subject, by=rep)
    assert out["journal"].startswith("journalled"), out
    line = [e for e in EP.read_journal(strict=True) if e.get("event") == "subject_erased"][-1]
    assert line["counts"]["migrations/assimilated"] >= 4, line["counts"]
    for word in (body0, names[0], f"made-up lesson body {o['run']}"):
        assert _bytes_under(org, word) == [] and _bytes_under(data_path("people"), word) == [], word
    assert _bytes_under(org, body1) and _bytes_under(data_path("people"), names[1]), "another person's records stay"
    msgs = comms.read_messages(vid, comms.channel_ids_kept(vid)[0])["messages"]   # G71 (FU-2816): segments
    gone = [m for m in msgs if m.get("erased")]
    assert len(msgs) == 2 and len(gone) == 1 and gone[0]["tombstone"]["journal_id"] == line["id"]
    kdoc = knowledge._read(vid)
    assert kdoc["records"][0]["erased"] is True and kdoc["derived"][0]["revoked"] is True
    p0 = [p for p in PE.imported_people(vid) if p["ws_id"] == subject][0]
    assert p0["erased"] is True and p0["label"] is None and p0["tombstone"]["reason"] == R.SUBJECT_REASONS[0]
    #  the whole mandate's erasure keeps the business's assimilated records
    assert AS.erase_hook(mid, None, {"account_id": rep["user_id"]}, "made-up") == 0


def test_g38_routes_answer_the_representative_and_meet_anyone_else_as_an_unknown_id(g38_client, monkeypatch,
                                                                                    tmp_path):
    """The round's five routes: the representative proposes and approves the blueprint, bears the entity, assimilates
    and reads the three views; another person, and an administrator with no grant, meet the unknown id's 404 with the
    same body; no route deletes."""
    client = g38_client
    full, who, pw = _people(monkeypatch, tmp_path, "g38r")
    from agentic_core.migration import mandate as M

    def sign_in(k):
        t = client.post("/api/v1/auth/token", data={"username": full[k], "password": pw})
        assert t.status_code == 200, (k, t.status_code, t.text[:200])
        return {"Authorization": f"Bearer {t.json()['access_token']}"}
    H = {k: sign_in(k) for k in ("rep", "a", "adm")}
    mid = M.make(_doc(), by=who["rep"])["mandate_id"]
    unknown = str(uuid.uuid4())
    bp = _blueprint(mid)
    for k in ("a", "adm"):
        for m in (mid, unknown):
            r = client.post(f"/api/v1/migrations/{m}/blueprint", headers=H[k], json=bp)
            assert r.status_code == 404 and r.json()["detail"] == "No such mandate.", (k, r.text[:200])
    r = client.post(f"/api/v1/migrations/{mid}/blueprint", headers=H["rep"], json=bp)
    assert r.status_code == 200, r.text[:300]
    dig = r.json()["current"]["digest"]
    assert client.post(f"/api/v1/migrations/{mid}/blueprint/approve", headers=H["rep"],
                       json={"digest": "0" * 64}).status_code == 409
    assert client.post(f"/api/v1/migrations/{mid}/blueprint/approve", headers=H["a"],
                       json={"digest": dig}).status_code == 404
    assert client.post(f"/api/v1/migrations/{mid}/blueprint/approve", headers=H["rep"],
                       json={"digest": dig}).status_code == 200
    ra = client.post("/api/v1/genesis/established", headers=H["a"], json={"mandate_id": mid})
    ru = client.post("/api/v1/genesis/established", headers=H["a"], json={"mandate_id": unknown})
    assert ra.status_code == ru.status_code == 404 and ra.json() == ru.json()
    r = client.post("/api/v1/genesis/established", headers=H["rep"], json={"mandate_id": mid})
    assert r.status_code == 200 and r.json()["entities"][0]["role"] == "parent", r.text[:300]
    refs = _land(mid, who["rep"], "people.csv", ["source_id", "label", "role_as_stated"], [["U0", "Madeup Zero", "x"]])
    for k in ("a", "adm"):
        r = client.post(f"/api/v1/migrations/{mid}/assimilate", headers=H[k],
                        json={"object_type": "person", "source_refs": refs})
        assert r.status_code == 404, (k, r.text[:200])
        assert client.get(f"/api/v1/migrations/{mid}/views", headers=H[k]).status_code == 404
    r = client.post(f"/api/v1/migrations/{mid}/assimilate", headers=H["rep"],
                    json={"object_type": "person", "source_refs": refs})
    assert r.status_code == 200 and r.json()["written"] == 1, r.text[:300]
    v = client.get(f"/api/v1/migrations/{mid}/views", headers=H["rep"])
    assert v.status_code == 200 and set(("AS_IS", "VERIFIED_CURRENT", "PROPOSED_TO_BE")) <= set(v.json())
    assert v.json()["PROPOSED_TO_BE"]["state"].startswith("proposed")
    from agentic_core.app_mvp import app
    g38 = [(m, r.path) for r in app.routes for m in getattr(r, "methods", ()) or ()
           if r.path.startswith("/api/v1/migrations/{mandate_id}/") and r.path.endswith(
               ("blueprint", "approve", "assimilate", "views"))]
    assert sorted(g38) == sorted([("POST", "/api/v1/migrations/{mandate_id}/blueprint"),
                                  ("POST", "/api/v1/migrations/{mandate_id}/blueprint/approve"),
                                  ("POST", "/api/v1/migrations/{mandate_id}/assimilate"),
                                  ("GET", "/api/v1/migrations/{mandate_id}/views")]), g38
    assert not [r for r in app.routes if "DELETE" in (getattr(r, "methods", None) or ())
                and ("/migrations/" in r.path or r.path.startswith("/api/v1/genesis"))]


def test_g38_static_guards_no_model_no_write_beside_a_store_no_switch(monkeypatch):
    """Every module the round wrote: no gateway, orchestrator or native model import; no switch set; assimilate.py
    writes only through each store's own writer (the only file it writes itself is its own index under the mandate's
    folder); the batch runs declared as the customer_import class, so the gateway refuses any model call inside it."""
    from agentic_core.ai import data_class as DC
    from agentic_core.migration import assimilate as AS
    for rel in G38_MODULES:
        src = (ROOT / "agentic_core" / rel).read_text(encoding="utf-8")
        tree = ast.parse(src)
        for n in ast.walk(tree):
            names = ([a.name for a in n.names] if isinstance(n, ast.Import) else
                     [str(n.module or "")] + [a.name for a in n.names] if isinstance(n, ast.ImportFrom) else [])
            assert not any(("gateway" in x or "orchestrator" in x or "ai.native" in x) for x in names), (rel, names)
        for word in ("os.environ[", "setenv", "AUTH_ENABLED", "REAL_MONEY_ENABLED", "AI_ALLOW_" + "EXTERNAL",
                     "SELF_SERVE_SIGNUP", "SOLE_TRADER_PACK_ENABLED", "requests.", "httpx", "urllib", "socket",
                     ".unlink(", "rmtree", "os.remove"):
            assert word not in src, (rel, word)
    tree = ast.parse((ROOT / "agentic_core/migration/assimilate.py").read_text(encoding="utf-8"))
    writers = {"import_person", "import_channel", "append_batch", "import_meeting", "import_record",
               "import_agreement", "import_asset", "import_project", "tombstone_imported", "imported_people",
               "migration_field_refusal", "imported_channel_id", "OPEN_ACL"}
    stores = {"people", "comms", "meetings", "knowledge", "agreements", "assets", "projects"}
    for n in ast.walk(tree):
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in stores:
            assert n.attr in writers, f"assimilate.py reaches {n.value.id}.{n.attr}: a write beside the store's writer"
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "open":
            pytest.fail("assimilate.py opens a file itself")
        if isinstance(n, ast.Attribute) and n.attr in ("write_text", "write_bytes", "_write", "_mutate", "_save"):
            pytest.fail(f"assimilate.py writes beside a store's writer ({n.attr})")
    src = (ROOT / "agentic_core/migration/assimilate.py").read_text(encoding="utf-8")
    assert src.count("atomic_write_json(") == 1 and "atomic_write_json(_path(mandate_id), doc)" in src
    assert 'DC.declared("customer_import")' in src
    assert DC.customer_import_refusal(data_class="customer_import") == DC.CUSTOMER_IMPORT_REFUSED


# ══ review 1 of G38 ══════════════════════════════════════════════════════════════════════════════════════════════════

def _existing_entity_mandate(monkeypatch, tmp_path, tag):
    """The representative's own entity (with its domain), made a restricted customer business by the pathway."""
    from agentic_core.api import genesis as GN, vsb as V
    from agentic_core.auth import owner_ids as _oi
    from agentic_core.auth.core import entity_owner_stamp
    from agentic_core.migration import blueprint as BP, mandate as M
    full, who, pw = _people(monkeypatch, tmp_path, tag)
    rep = who["rep"]
    vid = f"vsb-{uuid.uuid4().hex[:10]}"
    V._save_vsb({"vsb_id": vid, "name": "G38 made-up own business", "domain": "retail", "status": "active",
                 "stage": "launch", **entity_owner_stamp(rep), "owner_account_id": _oi.account_id_of(rep)})
    mid = M.make(_doc(target={"kind": "existing", "vsb_id": vid}), by=rep)["mandate_id"]
    BP.approve(mid, BP.propose(mid, _blueprint(mid, target="existing"), by=rep)["current"]["digest"], by=rep)
    assert GN.established_genesis(mid, rep)["entities"] == [{"vsb_id": vid, "role": "existing", "born": False}]
    return full, who, pw, rep, vid, mid


def test_g38_review1_an_assimilated_record_never_reaches_a_model_after_the_batch(g38_client, monkeypatch, tmp_path):
    """Review 1 of G38: the customer_import class holds after the batch. An assimilated knowledge item (opened to
    everyone at its source), an imported message and an imported project are never handed to a model: the knowledge
    answer and the channel drafter are refused by the envelope before any call, and an imported project's run is
    refused (409) through the API before anything is composed. (Before the review each reached the gateway.)"""
    from agentic_core.ai import data_class as DC
    from agentic_core.migration import assimilate as AS
    from agentic_core.org import ai_participant, comms, envelope, knowledge
    from agentic_core.projects import api as PA
    full, who, pw, rep, vid, mid = _existing_entity_mandate(monkeypatch, tmp_path, "g38r1m")
    run = uuid.uuid4().hex[:6]
    word = f"zebracustomerfact{run}"
    assert AS.batch(mid, "person", _land(mid, rep, "people.csv", ["source_id", "label", "role_as_stated"],
                                         [["U0", "Madeup Zero", "Clerk"]]), by=rep)["written"] == 1
    assert AS.batch(mid, "knowledge", _land(mid, rep, "knowledge.csv", ["kind", "title", "body", "acl", "author", "at"],
                                            [["lesson", f"pricing lesson {word}", f"the pricing of {word} is high",
                                              "everyone", "U0", "2025-02-02T10:00:00Z"]]), by=rep)["written"] == 1
    assert AS.batch(mid, "channel", _land(mid, rep, "channels.csv", ["source_id", "kind", "title", "members"],
                                          [["C1", "public", "made-up room", "U0"]]), by=rep)["written"] == 1
    assert AS.batch(mid, "message", _land(mid, rep, "messages.csv", ["channel", "author", "body", "at"],
                                          [["C1", "U0", f"made-up words {word}", "2025-01-01T09:00:00Z"]]),
                    by=rep)["written"] == 1
    assert AS.batch(mid, "project", _land(mid, rep, "projects.csv", ["title", "description"],
                                          [[f"made-up project {run}", f"the plan {word}"]]), by=rep)["written"] == 1
    seen = []

    async def model(prompt, user_text=None):
        seen.append(prompt)
        return {"output": "made-up", "served_by": "a stand-in", "is_external": False}
    monkeypatch.setattr(envelope, "_gateway", model)

    class _Here:
        ids = {rep["user_id"]}

        def label(self, me):
            return "a member"
    with pytest.raises(knowledge.Refused) as e:
        asyncio.run(knowledge.answer(vid, rep["user_id"], _Here(), f"pricing {word}"))
    assert "customer's imported records" in e.value.detail, e.value.detail
    idx = AS._read(mid)["records"]
    ch = comms.imported_channel_id(next(w for w, x in idx.items() if x["object_type"] == "channel"))
    msg = comms.imported_message_id(next(w for w, x in idx.items() if x["object_type"] == "message"))
    channel = next(c for c in comms._read(comms._channels_path(vid), comms._new_channels)["channels"]
                   if c.get("channel_id") == ch)
    items = ai_participant._material(vid, channel, [msg])
    env = envelope.make(scope={"vsb_id": vid, "channel_id": ch}, sender={"kind": "person", "label": "a member"},
                        audience=["a member"], purpose="a draft", task="summarise",
                        provenance=[i for i, _ in items], classification=None, requested_action="draft")
    with pytest.raises(envelope.Refused) as e:
        asyncio.run(envelope.ask(vsb_id=vid, task="summarise", items=items, label="AI", env=env))
    assert "customer's imported records" in e.value.detail
    pid = PA.imported_project_id(next(w for w, x in idx.items() if x["object_type"] == "project"))

    async def stream(prompt, **kw):
        seen.append(prompt)
        yield {"token": "made-up"}
    monkeypatch.setattr(PA.gateway, "stream_meta", stream)
    t = g38_client.post("/api/v1/auth/token", data={"username": full["rep"], "password": pw})
    r = g38_client.post(f"/api/v1/projects/{pid}/run", headers={"Authorization": f"Bearer {t.json()['access_token']}"})
    assert r.status_code == 409 and r.json()["detail"] == DC.CUSTOMER_IMPORT_REFUSED, (r.status_code, r.text[:200])
    assert PA._load(pid).status != "running"
    assert not [p for p in seen if word in p], "an assimilated record reached a model"


def test_g38_review1_a_subsidiary_never_takes_the_parents_assimilated_records(monkeypatch, tmp_path):
    """Review 1 of G38: a parent and each subsidiary are entities of their own. A person and a channel assimilated into
    the parent never author, join or hold a record written into a subsidiary's stores: a message of the parent's
    channel aimed at the subsidiary is refused and nothing lands there; the same message into the parent is written."""
    from agentic_core.migration import assimilate as AS
    from agentic_core.org import comms
    full, who, pw = _people(monkeypatch, tmp_path, "g38r1s")
    rep = who["rep"]
    mid, out = _born(rep, target="parent_with_subsidiaries", subsidiaries=["G38 made-up subsidiary"])
    parent, sub = out["entities"][0]["vsb_id"], out["entities"][1]["vsb_id"]
    assert AS.batch(mid, "person", _land(mid, rep, "people.csv", ["source_id", "label", "role_as_stated"],
                                         [["U0", "Madeup Zero", "Clerk"]]), by=rep, vsb_id=parent)["written"] == 1
    assert AS.batch(mid, "channel", _land(mid, rep, "channels.csv", ["source_id", "kind", "title", "members"],
                                          [["C1", "private", "made-up room", "U0"]]), by=rep,
                    vsb_id=parent)["written"] == 1
    msgs = _land(mid, rep, "messages.csv", ["channel", "author", "body", "at"],
                 [["C1", "U0", "made-up words of the parent", "2025-01-01T09:00:00Z"]])
    r = AS.batch(mid, "message", msgs, by=rep, vsb_id=sub)
    assert r["written"] == 0 and len(r["refused"]) == 1, r
    assert not comms.channel_ids_kept(sub), "the parent's channel reached the subsidiary"   # G71 (FU-2816)
    mt = _land(mid, rep, "meetings.csv", ["title", "starts_at", "organiser", "attendees", "notes"],
               [["G38 made-up review", "2025-04-04T10:00Z", "U0", "U0", "made-up notes"]])
    assert AS.batch(mid, "meeting", mt, by=rep, vsb_id=sub)["written"] == 1
    from agentic_core.org import meetings
    m = [x for x in meetings._read(sub)["meetings"] if x.get("imported")][0]
    assert m["organiser_ref"] is None and m["imported_attendees"] == [], "the parent's person named in the subsidiary"
    assert AS.batch(mid, "message", msgs, by=rep, vsb_id=parent)["written"] == 1
