"""G136c (a wave-4 closing round; the Cockpit and the Organisation tab). Rows FU-3129 (P18.5: the Cockpit's one control
for the owner's make act - components/enterprise/ServiceIdentityPanel.tsx files exactly G111's make route, typed back,
and only a person at their own session gets past the server), FU-3141 (P18.20: SeatsPanel offers and draws the one
engagement word from G132's fixed list, as the server names it, with the server's employees count; EntityAssetsPanel
lists an entity's assets and records from the server's answer) and FU-3217 (P18.7's remainder: (a) Workstation's roster
change applied from the role's page by the Owner through the ratified Change Control record and the existing writer;
(b) IVVA's runs on the tree's IVVA node, read only; the service identities drawn in G111's words).

Every write from the pages is a person's own act in their own session through the existing routes: an issued key (an
administrator's included, G114 review 1), a machine, a loop principal and a service identity are refused and nothing is
written. A child's account reaches none of it. Made-up records only, in this test's own data root; sign-in is set by
monkeypatch in this process only. Nothing connects outward, decides, releases a hold or deletes an entity; no switch is
flipped."""
from __future__ import annotations

import json
import pathlib
import re
import secrets
import sys
import uuid

ROOT = pathlib.Path(__file__).resolve().parents[1]
NN = {"names_no_person": True}     # G146: the person entering a text states that it names no person
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401
from test_g17_org import _done, _got, _world  # noqa: E402

SRC = ROOT / "apps/workstation-superapp/src"
PANEL = "components/enterprise/ServiceIdentityPanel.tsx"
ASSETS = "components/enterprise/EntityAssetsPanel.tsx"
SEATS = "components/enterprise/SeatsPanel.tsx"
ACTS = "components/org/RoleActs.tsx"
TREE = "components/org/OrganisationTree.tsx"
VIEW = "components/org/OrganisationView.tsx"
#  what a person's fill may draw: its kind, the server's sentence, the display label and account id W1800 keeps, who
#  entered it and when, its state and facts (W2202), and the one engagement word (G132) - nothing else about a person
FILL_DRAWN = {"kind", "said", "label", "account_id", "entered_by", "entered_at", "state", "history", "engagement"}


def _src(rel):
    return (SRC / rel).read_text(encoding="utf-8")


def _issued_key(username):
    """A key held by a job or a script, put on an account's record (as test_g114 does): never a person."""
    from agentic_core.auth import core
    raw = f"{core.API_KEY_MARK}{secrets.token_hex(24)}"
    users = core._load_users()
    users[username].setdefault("api_keys", []).append({
        "key_id": uuid.uuid4().hex[:8], "key_prefix": raw[:core.API_KEY_PREFIX_LEN],
        "hashed_key": core._pwd_ctx.hash(raw), "created_at": "2026-12-25T00:00:00Z"})
    core._save_users(users)
    return {"Authorization": f"Bearer {raw}"}


def _child(monkeypatch, who_id):
    from agentic_core.auth import core as _core
    monkeypatch.setattr(_core, "is_child_account", lambda u: isinstance(u, dict) and u.get("user_id") == who_id)


def _contrast(rels):
    sys.path.insert(0, str(ROOT / "scripts"))
    import appearance_census
    import contrast_census as cc
    tokens = appearance_census.load_tokens(ROOT)
    by_path = {f["path"]: f for f in appearance_census.measure(ROOT, tokens=tokens, pinned=False)["files"]}
    measured = 0
    for theme in cc.THEMES:
        pal = cc.Palette(tokens, theme)
        for rel in rels:
            f = by_path.get("apps/workstation-superapp/src/" + rel)
            assert f is not None, rel
            for fg, bg, large, _n in f.get("pairs") or []:
                measured += 1
                assert pal.on(fg, bg) >= cc.FLOORS["large_text" if large else "text"], (theme, rel, fg, bg)
    assert measured > 0


def _named_and_keyboard(rel):
    s = _src(rel)
    assert not re.search(r"<(div|span|li|p|section|article|aside|ul|tr|td|th|h[1-6])\b[^<]*?\bonClick", s), rel
    assert "aria-label" in s or "aria-labelledby" in s, rel
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|-\[#", s), rel


# ══ FU-3129: the Cockpit's one control for the owner's make act ══════════════════════════════════════════════════
def test_g136c_fu3129_the_cockpits_make_control_is_g111s_route_typed_back_and_a_key_or_machine_is_refused(
        client, monkeypatch, tmp_path):
    from agentic_core.auth import core, entity_service as es
    W = _world(client, monkeypatch, tmp_path, "g136ca")
    H, N, ea = W["H"], W["N"], W["ea"]
    try:
        url = f"/api/v1/org/{ea}/service-identity"
        #  the panel's state read: the view route, as the owner reads it - no identity yet
        rows = _got(client.get(f"/api/v1/org/{ea}/view", headers=H["ann"]))["service_identities"]
        assert not [r for r in rows if r.get("kind") in es.KINDS], rows
        users_before = json.dumps(core._load_users_strict(), sort_keys=True)
        #  the blinds: the owner's own issued key, the administrator's issued key, a job running as a service identity
        for h in (_issued_key(N["ann"]), _issued_key("admin")):
            users_before = json.dumps(core._load_users_strict(), sort_keys=True)
            r = client.post(url, headers=h, json={"kind": "entity", "typed": ea})
            assert r.status_code in (403, 404) and es.live(ea) is None, (r.status_code, r.text[:200])
            assert json.dumps(core._load_users_strict(), sort_keys=True) == users_before
        monkeypatch.setattr("agentic_core.auth.loop_principals.acting", lambda: {"role": "made-up"})
        r = client.post(url, headers=H["ann"], json={"kind": "entity", "typed": ea})
        assert r.status_code == 403 and es.live(ea) is None, r.text[:200]
        monkeypatch.setattr("agentic_core.auth.loop_principals.acting", lambda: None)
        #  not typed back: refused, nothing made; another person: as for no entity
        assert client.post(url, headers=H["ann"], json={"kind": "entity", "typed": ea + "x"}).status_code == 422
        assert client.post(url, headers=H["r"], json={"kind": "entity", "typed": ea}).status_code == 404
        assert es.live(ea) is None
        #  the owner, a person at their own session, through the panel's exact body: made, and the view says it
        made = _got(client.post(url, headers=H["ann"], json={"kind": "entity", "typed": ea}))
        assert made["service_identity"]["said"] == "service identity: entity" and es.live(ea) is not None
        rows = _got(client.get(f"/api/v1/org/{ea}/view", headers=H["ann"]))["service_identities"]
        assert {"said": "service identity: entity", "kind": es.ENTITY_KIND, "revoked": False} .items() <= next(
            r for r in rows if r.get("kind") == es.ENTITY_KIND).items(), rows
        assert client.post(url, headers=H["ann"], json={"kind": "entity", "typed": ea}).status_code == 409
        #  a child's account reaches none of it
        _child(monkeypatch, N["ann_id"])
        r = client.post(url, headers=H["ann"], json={"kind": "ivva", "typed": ea})
        assert (r.status_code, r.json().get("detail")) == (403, core.CHILD_MODE_ONLY), r.text[:200]
    finally:
        _done(W)
    #  the page: its one write is the make route with the kind and the id typed back; no revoke; it reads the view
    s = _src(PANEL)
    writes = re.findall(r"apiJson[^(]*\(\s*([^,]+),\s*\{\s*method:\s*'(POST|PUT|PATCH|DELETE)'", s)
    assert writes == [("`/api/v1/org/${encodeURIComponent(vsbId)}/service-identity`", "POST")], writes
    assert "method: 'POST', body: { kind, typed } }" in s and "/revoke" not in s
    assert "    if (typed !== vsbId || busy) return;\n" in s and "disabled={typed !== vsbId || busy" in s
    assert "`/api/v1/org/${encodeURIComponent(vsbId)}/view`" in s
    cockpit = _src("pages/enterprise/VSBCockpit.tsx")
    assert "<ServiceIdentityPanel vsbId={selected} />" in cockpit
    _named_and_keyboard(PANEL)
    assert (SRC / PANEL.replace(".tsx", ".test.tsx")).is_file()
    _contrast([PANEL])


# ══ FU-3141: the engagement word on a seat, and an entity's assets ═══════════════════════════════════════════════
def test_g136c_fu3141_a_seat_draws_only_the_one_word_of_the_servers_list_and_the_assets_are_the_servers(
        client, monkeypatch, tmp_path):
    from agentic_core.api import assets as _as
    from agentic_core.api import people as _pp
    W = _world(client, monkeypatch, tmp_path, "g136cb")
    H, ea = W["H"], W["ea"]
    monkeypatch.setattr(_as, "_entity_store", lambda: tmp_path / "entity_assets.json")
    try:
        a = _got(client.get(f"/api/v1/people/{ea}/seats", headers=H["ann"]))
        assert tuple(a) == _pp.SEATS_ANSWER_KEYS and a["engagements"] == list(_pp.ENGAGEMENTS), sorted(a)
        before = a["employees"]
        #  the panel's body with the word chosen; "not stated" sends none
        _got(client.put(f"/api/v1/people/{ea}/seats/cascade_cfo/fill", headers=H["ann"],
                        json={"kind": "person", "label": "Made-up Person", "engagement": "employee"}))
        a = _got(client.get(f"/api/v1/people/{ea}/seats", headers=H["ann"]))
        assert a["employees"] == before + 1
        assert next(s for s in a["seats"] if s["seat_id"] == "cascade_cfo")["fill"]["engagement"] == "employee"
        #  the assets the panel lists: the server's answer, its sentences
        _got(client.post(f"/api/v1/assets/entities/{ea}", headers=H["ann"],
                         json={**NN, "what": "a made-up oven", "kind": "equipment", "held": "owned"}))
        got = _got(client.get(f"/api/v1/assets/entities/{ea}", headers=H["ann"]))
        assert tuple(got) == _as.ENTITY_ANSWER_KEYS and got["said"] == [_as.NONE_NEEDED, _as.VIRTUAL_ONLY,
                                                                         _as.ASSET_NOTED, _as.NAMES_SAID]
        assert client.get(f"/api/v1/assets/entities/{ea}", headers=H["r"]).status_code == 404
        _child(monkeypatch, W["N"]["ann_id"])
        assert client.get(f"/api/v1/assets/entities/{ea}", headers=H["ann"]).status_code == 403
    finally:
        _done(W)
    s = _src(SEATS)
    #  a person's fill draws only these fields: a second word about a person is red here
    drawn = set(re.findall(r"\bs\.fill\.([a-z_]+)", s)) | set(re.findall(r"\bp\.([a-z_]+)", s))
    assert drawn and drawn <= FILL_DRAWN, sorted(drawn - FILL_DRAWN)
    #  ...and the fill is never read whole, spread, cast or indexed around that list
    assert not re.search(r"\bs\.fill(?!\.[a-z_]+)|\bas any\b|\bfill\[", s), "the fill is read around its fields"
    #  the word drawn and offered only through the server's own list; not stated is the default and sends none
    assert "words.includes(w) ? w : null" in s and "{engagementWord(s.fill.engagement, seats.engagements)}" in s
    assert re.search(r"<option value=\"\">not stated</option>\s*\{\(seats\.engagements \?\? \[\]\)\.map", s)
    assert "...(engagementWord(engagement, seats.engagements) ? { engagement } : {})" in s
    assert not any(w in s for w in ("'employee'", "'contractor'", "'adviser'", "'volunteer'"))
    assert "Employees: {seats.employees}" in s
    a_src = _src(ASSETS)
    assert not re.search(r"method:\s*'(POST|PUT|PATCH|DELETE)'", a_src)
    assert "`/api/v1/assets/entities/${encodeURIComponent(vsbId)}`" in a_src and "answer.said.map" in a_src
    assert "<EntityAssetsPanel vsbId={selected} />" in _src("pages/enterprise/VSBCockpit.tsx")
    for rel in (ASSETS, SEATS):
        assert (SRC / rel.replace(".tsx", ".test.tsx")).is_file()
    _named_and_keyboard(ASSETS)
    _contrast([ASSETS, SEATS])


# ══ FU-3217 (a): Workstation's roster change applied from the page, by the Owner, with the ratified record ═════════
def _roster_record(names, ratified=True, status="approved"):
    from agentic_core.api import change_control as cca
    cid = "CCA-" + uuid.uuid4().hex[:8].upper()
    c = {"cca_id": cid, "title": "made-up roster change", "change_type": "platform_roster", "impact_tier": "HIGH",
         "status": status, "description": "made-up", "affected_systems": list(names), "submitted_by": "made-up"}
    if ratified:
        c["board_ratification"] = {"decision": "ratified", "by": "the Board on the Owner's direction"}
    cca._save_change(c)
    return cid


def test_g136c_fu3217a_the_owner_applies_a_ratified_roster_record_from_the_page_and_no_machine_or_key_does(
        client, monkeypatch, tmp_path):
    from agentic_core.api import people
    from agentic_core.auth import core
    from agentic_core.org import hierarchy
    W = _world(client, monkeypatch, tmp_path, "g136cc")
    H, N = W["H"], W["N"]
    path = tmp_path / "platform_roster.json"
    monkeypatch.setattr(people, "_platform_roster_path", lambda: path)
    seat = "coe_design"
    url = f"/api/v1/org/platform/roster/{seat}"
    body = {"op": "retire", "typed": seat}

    def state():
        t = _got(client.get("/api/v1/org/platform/tree", headers=H["adm"]))
        return next(n["state"] for lv in t["levels"] for n in lv["nodes"] if n["seat_id"] == seat)
    try:
        ok = _roster_record([f"platform_roster:{seat}:retire"])
        assert state() != "retired"
        #  the role's page names the route it applies by
        role = _got(client.get(f"/api/v1/org/platform/roles/{seat}", headers=H["adm"]))
        assert role["acts"][0]["applied_by"] == hierarchy.APPLY_PLATFORM_SAID
        assert "POST /api/v1/org/platform/roster/{seat_id}" in hierarchy.APPLY_PLATFORM_SAID
        #  not an administrator: as for Workstation's tree (404); nothing written
        for who in ("ann", "r", "q"):
            assert client.post(url, headers=H[who], json={**body, "cca_id": ok}).status_code == 404, who
        #  the blinds: an administrator's issued key, a loop principal acting, a service identity - refused 403
        r = client.post(url, headers=_issued_key("admin"), json={**body, "cca_id": ok})
        assert r.status_code == 403 and "person" in r.json()["detail"], r.text[:200]
        monkeypatch.setattr("agentic_core.auth.loop_principals.acting", lambda: {"role": "made-up"})
        r = client.post(url, headers=H["adm"], json={**body, "cca_id": ok})
        assert r.status_code == 403, r.text[:200]
        monkeypatch.setattr("agentic_core.auth.loop_principals.acting", lambda: None)
        users = core._load_users()
        users["admin"]["account_kind"] = "entity_service"
        core._save_users(users)
        r = client.post(url, headers=H["adm"], json={**body, "cca_id": ok})
        assert r.status_code in (401, 403), r.text[:200]
        users = core._load_users()
        users["admin"].pop("account_kind")
        core._save_users(users)
        assert not path.exists() and state() != "retired"
        #  not typed back; a record not ratified; a record naming another change; an unknown op - nothing written
        assert client.post(url, headers=H["adm"], json={**body, "typed": "coe_desig", "cca_id": ok}).status_code == 422
        for cid in (_roster_record([f"platform_roster:{seat}:retire"], ratified=False),
                    _roster_record([f"platform_roster:{seat}:retire"], status="submitted"),
                    _roster_record([f"platform_roster:coe_data:retire"]), "CCA-NOSUCH01"):
            r = client.post(url, headers=H["adm"], json={**body, "cca_id": cid})
            assert r.status_code == 409 and "Nothing was written" in r.text, (cid, r.text[:200])
        assert client.post(url, headers=H["adm"], json={**body, "op": "activate", "cca_id": ok}).status_code == 422
        assert not path.exists()
        #  the Owner, a person at their own session, with the ratified record: applied once, and the tree reads it
        got = _got(client.post(url, headers=H["adm"], json={**body, "cca_id": ok}))
        assert got["applied"]["cca_id"] == ok and got["applied"]["by"] == "the Owner, a person at their own session"
        assert state() == "retired"
        assert client.post(url, headers=H["adm"], json={**body, "cca_id": ok}).status_code == 409
        assert not re.search(r"admin|ann|@", json.dumps(json.loads(path.read_text(encoding="utf-8"))))
        #  a child's account reaches none of it
        _child(monkeypatch, N["adm_id"])
        r = client.post(url, headers=H["adm"], json={**body, "cca_id": ok})
        assert (r.status_code, r.json().get("detail")) == (403, core.CHILD_MODE_ONLY), r.text[:200]
    finally:
        _done(W)
    acts = _src(ACTS)
    assert "`/api/v1/org/platform/roster/${encodeURIComponent(seatId)}`" in acts
    assert "op: act.act, cca_id: record.trim(), typed, ...(act.held_with ? { holder: holder.trim() } : {}) } });" in acts
    assert "    if (!act || typed !== seatId || !record.trim()) return;\n" in acts


# ══ FU-3217 (b) and the service identities: IVVA's runs on the tree, read only; identities in G111's words ════════
def test_g136c_fu3217b_the_trees_ivva_node_reads_ivvas_runs_read_only_and_the_identities_are_g111s_words(
        client, monkeypatch, tmp_path):
    from agentic_core.ivva import agency
    from agentic_core.org import hierarchy
    W = _world(client, monkeypatch, tmp_path, "g136cd")
    H, ea = W["H"], W["ea"]
    run = {"id": "run-made-up", "kind": "check", "check": "made_up_check", "state": "done", "commit": "0" * 40,
           "finished_at": "2026-12-25T00:00:00Z", "said": "made-up: nothing found", "findings": [{"row": "FU-9001"}]}
    monkeypatch.setattr(agency, "runs", lambda: [run])
    try:
        bb = _got(client.get("/api/v1/org/platform/tree", headers=H["adm"]))["beside_the_board"]
        iv = bb["ivva_runs"]
        assert tuple(iv) == hierarchy.IVVA_RUNS_KEYS, tuple(iv)
        assert iv["read_from"].startswith("GET /api/v1/ivva/status") and iv["read_only"] is True and not iv["directs"]
        assert iv["runs"] == [{"check": "made_up_check", "state": "done", "finished_at": "2026-12-25T00:00:00Z",
                               "said": "made-up: nothing found"}]
        assert iv["rows_filed"] == ["FU-9001"] and iv["readiness_reports"][0]["read_from"].endswith("(G122)")
        assert bb["runs"] == hierarchy.IVVA_RUNS_SAID and "G119" in bb["runs"]
        e = _got(client.get(f"/api/v1/org/{ea}/tree", headers=H["ann"]))["beside_the_board"]["ivva_runs"]
        assert e["read_from"] == "this entity's own IVVA (G130)" and e["read_only"] is True and e["runs"] == []
        #  a read that fails is said, never guessed
        monkeypatch.setattr(agency, "status", lambda: 1 / 0)
        bad = hierarchy.ivva_runs(hierarchy.PLATFORM, None)
        assert bad["runs"] == [] and "could not be read (ZeroDivisionError)" in bad["said"]
    finally:
        _done(W)
    tree = _src(TREE)
    assert "bb.ivva_runs.runs.map" in tree and 'data-testid="tree-ivva-run-list"' in tree
    block = tree[tree.index('data-testid="tree-ivva-run-list"'):tree.index("</aside>")]
    assert not re.search(r"<(button|input|select|textarea|a)\b|onClick|apiJson", block), "a control on IVVA's runs"
    view = _src(VIEW)
    assert "<li key={i}>{p.said}{p.revoked ? ' (revoked)' : ''}</li>" in view and "p.role" not in view
    _contrast([TREE, VIEW, ACTS])


# ══ G136c review 1: an AI tester's account, or a decision one made, applies no roster change (G103) ════════════════
def test_g136c_review1_an_ai_testers_account_or_its_ratification_applies_no_roster_change(client, monkeypatch, tmp_path):
    from agentic_core.api import change_control as cca
    from agentic_core.api import people
    from agentic_core.auth import core, testers
    W = _world(client, monkeypatch, tmp_path, "g136cr")
    H = W["H"]
    path = tmp_path / "platform_roster.json"
    monkeypatch.setattr(people, "_platform_roster_path", lambda: path)
    seat = "coe_design"
    url = f"/api/v1/org/platform/roster/{seat}"
    mark = testers.decision_mark({testers.TESTER_ROLE_FIELD: testers.OWNER_ROLE})
    try:
        #  a ratification (or an approval) an AI tester's account made is no decision: refused, nothing written
        for where in ("record", "board_ratification"):
            tid = _roster_record([f"platform_roster:{seat}:retire"])
            c = cca._load_change(tid)
            (c if where == "record" else c["board_ratification"]).update(mark)
            cca._save_change(c)
            r = client.post(url, headers=H["adm"], json={"op": "retire", "typed": seat, "cca_id": tid})
            assert r.status_code == 409 and "AI tester" in r.text, (where, r.text[:200])
        assert not path.exists()
        #  an AI tester's made-up account with the administrator's role, even with a good record: refused 403
        ok = _roster_record([f"platform_roster:{seat}:retire"])
        users = core._load_users()
        users["admin"][testers.SYNTHETIC] = True
        core._save_users(users)
        r = client.post(url, headers=H["adm"], json={"op": "retire", "typed": seat, "cca_id": ok})
        assert r.status_code in (401, 403), r.text[:200]
        users = core._load_users()
        users["admin"].pop(testers.SYNTHETIC)
        core._save_users(users)
        assert not path.exists()
        assert _got(client.post(url, headers=H["adm"], json={"op": "retire", "typed": seat, "cca_id": ok}))["applied"]
    finally:
        _done(W)
