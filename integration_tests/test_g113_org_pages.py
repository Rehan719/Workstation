"""G113 (P18.7, "The hierarchy seen and operated: the organisation tree, each role's duties and runs, the coverage view,
activation acts"). Rows FU-3213 (the tree: Owner -> Chief -> Board -> AI CEO -> C-suite -> centres -> BTO, each seat's
state said honestly; the IVVA agency beside the Board on its own line, read only - draft row 4195), FU-3214 (each role's page:
its duties, runs and drafts, outcomes and lessons, its holder by one engagement word only), FU-3215 (the coverage view:
G107's measured matrix as generated) and FU-3216 (the owner's acts start the existing Change Control path; the page
activates nothing; a machine is refused). The pages are the Cockpit's: LivingOrganisationHub's Organisation tab
(components/org/OrganisationTree.tsx, RoleDetail.tsx, CoverageMatrix.tsx, RoleActs.tsx), held here by their source and
by their vitest tests.

Made-up records only, in this test's own data root; sign-in is set by monkeypatch in this process only. Nothing
connects outward, decides, releases a hold, spends money or deletes an entity. No switch is flipped: the jobs' switch
is passed to claim() as a value, in this process only."""
from __future__ import annotations

import asyncio
import json
import pathlib
import re
import sys
import uuid

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401
from test_g17_org import _done, _got  # noqa: E402
from test_g110a_roles_run import ON, SEAT, _assign, _design, _open, _w  # noqa: E402

SRC = ROOT / "apps/workstation-superapp/src"
PAGES = ("components/org/OrganisationAtWork.tsx",         # G145 (FU-3255)
         "components/org/OrganisationTree.tsx", "components/org/RoleDetail.tsx", "components/org/CoverageMatrix.tsx",
         "components/org/RoleActs.tsx", "components/org/OrganisationHierarchy.tsx")
REASON = "made-up: the note leaves out the month's third figure"


def _tree(client, W, who, scope=None):
    return client.get(f"/api/v1/org/{scope or W['ea']}/tree", headers=W["H"][who])


def _role(client, W, who, seat, scope=None):
    return client.get(f"/api/v1/org/{scope or W['ea']}/roles/{seat}", headers=W["H"][who])


def _nodes(t):
    return [n for lv in t["levels"] for n in lv["nodes"]]


def _child(monkeypatch, who_id):
    from agentic_core.auth import core as _core
    monkeypatch.setattr(_core, "is_child_account", lambda u: isinstance(u, dict) and u.get("user_id") == who_id)


def _cca(vid, names, source="admin_override", status="approved"):
    from agentic_core.api import change_control as cca
    cid = "CCA-" + uuid.uuid4().hex[:8].upper()
    cca._save_change({"cca_id": cid, "title": "made-up role change", "change_type": "vsb_evolution",
                      "impact_tier": "MEDIUM", "status": status, "description": "made-up", "vsb_id": vid,
                      "affected_systems": [names], "submitted_by": "made-up",
                      **({"decision_source": source} if source else {})})
    return cid


# ══ FU-3213: the tree, in its order, each state honest, IVVA beside the Board; whose tree is whose ═══════════════
def test_g113_fu3213_the_tree_runs_owner_to_bto_with_ivva_beside_the_board_and_each_state_said_honestly(
        client, monkeypatch, tmp_path):
    from agentic_core.api import people, swarm
    from agentic_core.org import design, hierarchy
    W, _jobs = _w(client, monkeypatch, tmp_path, "g113a")
    ea, beta, N = W["ea"], W["beta"], W["N"]
    try:
        _design(ea)
        #  Workstation's own tree: the administrator's
        t = _got(_tree(client, W, "adm", "platform"))
        assert [lv["level"] for lv in t["levels"]] == [k for k, _ in hierarchy.LEVELS] == [
            "owner", "chief", "board", "ceo", "csuite", "coe", "bto"]
        seats = {s["seat_id"]: s for s in swarm.catalogue()}
        level_of = {n["seat_id"]: i for i, lv in enumerate(t["levels"]) for n in lv["nodes"]}
        for n in _nodes(t)[1:]:
            #  every seat hangs below its parent (a unit beside its centre or office, in its level)
            at = {"owner": 0, "board": 2}.get(n["parent"], level_of.get(n["parent"]))
            assert at is not None and at <= level_of[n["seat_id"]], n
            assert n["tier"] not in hierarchy.IVVA_TIERS and n["reporting_line"] != hierarchy.IVVA_LINE, n
        assert {n["seat_id"] for n in _nodes(t)} - {None} | {n["seat_id"] for n in t["beside_the_board"]["seats"]} \
            | {t["beside_the_board"]["agency"]["seat_id"]} == set(seats)
        #  IVVA beside the Board, on its own line to the Owner and the Board, read only, directing nothing
        bb = t["beside_the_board"]
        assert bb["agency"]["seat_id"] == "ivva" and bb["agency"]["reporting_line"] == "independent_assurance"
        assert bb["reports_to"] == ["owner", "board"] and bb["read_only"] is True and bb["directs"] is False
        assert len(bb["seats"]) == 11 and all(s["parent"] == "ivva" for s in bb["seats"])
        assert bb["runs"] == hierarchy.IVVA_RUNS_SAID and "G119" in bb["runs"]
        #  honest states: a seat held active or pooled that nothing engages is shown charter only, never active
        roster = {r["seat_id"]: r for r in people.platform_roster_seats()}
        for n in _nodes(t)[1:] + bb["seats"]:
            want = hierarchy.DEFAULT_STATE[seats[n["seat_id"]]["default_state"]]
            assert n["state"] == want and n["runs"] == roster[n["seat_id"]]["executes"], n
            if n["runs"] == "charter only" and n["state"] in ("active", "pooled"):
                assert n["shown"] == "charter only" and "charter only" in n["shown_because"], n
            else:
                assert n["shown"] == n["state"], n
        assert t["counts"]["charter only"] >= 1 and sum(t["counts"].values()) == 81
        #  the entity's tree: its owner's, its design's states, the seats outside its IVVA set left out with why
        e = _got(_tree(client, W, "ann"))
        rec = design.current(__import__("agentic_core.api.vsb", fromlist=["x"])._load_vsb(ea))
        got = {n["seat_id"]: n["state"] for n in _nodes(e)[1:] + e["beside_the_board"]["seats"]
               + [e["beside_the_board"]["agency"]]}
        assert got == {r["seat_id"]: r["state"] for r in rec["roles"]} and e["designed"] is True
        assert {x["seat_id"] for x in e["left_out"]} == {x["seat_id"] for x in rec["not_in_set"]}
        assert e["levels"][0]["nodes"][0]["said"] == "the entity's owner, a person"
        #  whose tree: another owner, the administrator who owns none of it, a member who is not its owner and an id
        #  naming nothing are answered alike (404); a person who is not an administrator gets no Workstation tree
        none = f"vsb-none-{uuid.uuid4().hex[:8]}"
        for who in ("r", "adm", "bo", "q"):
            r = _tree(client, W, who)
            assert r.status_code == 404 and r.text.replace(ea, "X") == _tree(client, W, who, none).text.replace(
                none, "X"), (who, r.status_code, r.text[:200])
        assert _tree(client, W, "r", beta).status_code == 200
        for who in ("ann", "bo", "r"):
            assert _tree(client, W, who, "platform").status_code == 404, who
        #  a child's account reaches none of the pages' reads
        _child(monkeypatch, N["ann_id"])
        from agentic_core.auth import core
        for url in (f"/api/v1/org/{ea}/tree", f"/api/v1/org/{ea}/roles/{SEAT}", "/api/v1/org/coverage"):
            r = client.get(url, headers=W["H"]["ann"])
            assert (r.status_code, r.json().get("detail")) == (403, core.CHILD_MODE_ONLY), (url, r.text[:200])
    finally:
        _done(W)


# ══ FU-3214: a role's page - duties, runs and drafts, outcomes and lessons, its holder by one word ═══════════════
def test_g113_fu3214_a_roles_page_shows_its_duties_runs_outcomes_lessons_and_holder_and_no_one_elses(
        client, monkeypatch, tmp_path):
    from agentic_core.api import people
    from agentic_core.org import hierarchy
    W, jobs = _w(client, monkeypatch, tmp_path, "g113b")
    ea, N, H = W["ea"], W["N"], W["H"]
    try:
        a = _assign(client, W, n="1")
        _got(_open(client, W, a["assignment_id"]))
        done = asyncio.run(jobs.run(jobs.claim(["entity.commission"], **ON)))
        assert done["ok"], done
        _got(client.post(f"/api/v1/org/{ea}/assignments/{a['assignment_id']}/check", headers=H["bo"],
                         json={"met": False, "note": REASON}))
        p = _got(_role(client, W, "ann", SEAT))
        assert p["seat_id"] == SEAT and p["record"]["remit"] and p["record"]["authority"]["decides"] is False
        assert set(p["human_reserved"]) >= {"pay", "sign", "approve a change"}
        run = next(x for x in p["runs"] if x["assignment_id"] == a["assignment_id"])
        assert run["draft"]["draft"] is True and run["run"]["job_state"] == "done" and run["checks"] == [
            {"met": False, "at": run["checks"][0]["at"]}]
        assert [o["kind"] for o in run["outcomes"]] == ["delivered", "returned"]
        assert {o["kind"] for o in p["outcomes"]} == {"delivered", "returned"}
        assert all(o["independent"] == "not independently verified" for o in p["outcomes"])
        assert [x["text"] for x in p["lessons"]] == [REASON]
        assert p["duties"]["rows"] and all(d["duty_key"] for d in p["duties"]["rows"])
        assert p["holder"]["kind"] == "ai" and p["read_only"] is False
        #  a person holds the seat: only their one engagement word, never a label, a name or an account id
        data = people._read(people._seats_path())
        data[ea]["dir_finance"]["engagement"] = "contractor"
        people._write(people._seats_path(), data)
        d = _got(_role(client, W, "ann", "dir_finance"))
        assert d["holder"] == {"kind": "person", "engagement": "contractor", "state": "appointed",
                               "said": "a person (contractor)"}
        blob = json.dumps([p, d])
        for x in (N["bo"], N["bo_id"], N["ann"], N["ann_id"], "Made-up BO", "Made-up Q", "served_by", "@"):
            assert x not in blob, x
        assert d["acts"] == [] and "Board" in d["acts_said"]
        #  an IVVA seat's page: read only, no act, its runs said honestly
        iv = _got(_role(client, W, "ann", "ivva_evidence_integrity"))
        assert iv["read_only"] is True and iv["acts"] == [] and iv["runs_basis"] == hierarchy.IVVA_RUNS_SAID
        #  a seat outside the entity's IVVA set, or no seat at all, is no role of this tree
        out = _got(_tree(client, W, "ann"))["left_out"]
        if out:
            assert _role(client, W, "ann", out[0]["seat_id"]).status_code == 404
        assert _role(client, W, "ann", "no_such_seat").status_code == 404
        #  isolation: another owner, an administrator, a member and an id naming nothing alike (404)
        none = f"vsb-none-{uuid.uuid4().hex[:8]}"
        for who in ("r", "adm", "bo", "q"):
            r = _role(client, W, who, SEAT)
            assert r.status_code == 404 and r.text.replace(ea, "X") == _role(client, W, who, SEAT, none).text.replace(
                none, "X"), (who, r.text[:200])
        #  Workstation's role page: the administrator's; its own runs and duties read as an entity's are (CHANGED ON
        #  PURPOSE, G145, FU-3255: it said none were kept); its acts, the three states beside retire, need the HIGH record
        w = _got(_role(client, W, "adm", "cascade_cfo", "platform"))
        assert w["runs"] == [] and "this seat's assignments in this organisation" in w["runs_basis"]
        assert [d["duty_key"] for d in w["duties"]["rows"]] == ["cascade_cfo#0"]
        assert [x["act"] for x in w["acts"]] == ["pooled", "latent", "retire"]
        assert w["acts"][0]["change_type"] == "platform_roster" and w["acts"][-1]["names"] == \
            "platform_roster:cascade_cfo:retire"
        assert _role(client, W, "ann", "cascade_cfo", "platform").status_code == 404
    finally:
        _done(W)


# ══ FU-3215: the coverage view is the generated matrix, read as it was generated ════════════════════════════════
def test_g113_fu3215_the_coverage_view_is_g107s_measured_matrix_as_generated(client, monkeypatch, tmp_path):
    from agentic_core.org import hierarchy
    W, _jobs = _w(client, monkeypatch, tmp_path, "g113c")
    try:
        c = _got(client.get("/api/v1/org/coverage", headers=W["H"]["ann"]))
        doc = json.loads((ROOT / hierarchy.COVERAGE_FILE).read_text(encoding="utf-8"))
        assert c["total"] == len(doc["functions"]) == 55 and c["summary"] == doc["summary"]
        assert [(f["n"], f["function"], f["now"]) for f in c["functions"]] == [
            (f["n"], f["function"], f["now"]) for f in doc["functions"]]
        assert set(c["filters"]["now"]) <= set(doc["codes"]) and "ivva" in c["filters"]["tier"]
        assert set(c["filters"]["state"]) <= {"active", "latent", "pooled", "not stated"}
        ivva = next(f for f in c["functions"] if f["function"] == "Independent verification and validation")
        assert ivva["tiers"] == ["ivva"] and ivva["state"] == "latent"
        #  the module reads the file: it renders nothing of its own
        src = (ROOT / "agentic_core/org/hierarchy.py").read_text(encoding="utf-8")
        assert "organisation_coverage" not in src.split("def coverage", 1)[1].split('"source"')[0]
    finally:
        _done(W)


# ══ FU-3216: the page starts the act; Change Control decides; only a person's record activates; machines refused ═
def test_g113_fu3216_the_page_only_starts_the_act_and_only_a_persons_record_activates_a_role(
        client, monkeypatch, tmp_path):
    from agentic_core.api import swarm
    from agentic_core.api import vsb as _vsb
    from agentic_core.org import design, role_run
    W, _jobs = _w(client, monkeypatch, tmp_path, "g113d")
    ea, H = W["ea"], W["H"]
    try:
        _design(ea)
        cat = {s["seat_id"]: s for s in swarm.catalogue()}
        rec = design.current(_vsb._load_vsb(ea))
        seat = next(r["seat_id"] for r in rec["roles"] if r["tier"] == "csuite" and r["state"] == "latent"
                    and role_run.executable(cat[r["seat_id"]]))
        p = _got(_role(client, W, "ann", seat))
        act = next(x for x in p["acts"] if x["act"] == "active")
        assert act["change_type"] == "vsb_evolution" and act["names"] == f"organisation_design:{seat}:active"
        assert "Change Control" in p["acts_said"] and "only starts" in p["acts_said"]
        #  the page's start: a Change Control request, as RoleActs.tsx files it - nothing is active yet
        r = _got(client.post("/api/v1/cca/submit", headers=H["ann"], json={
            "title": f"Make the role {seat} active", "change_type": act["change_type"], "vsb_id": ea,
            "description": "made-up: the owner asks for this role", "rationale": "made-up",
            "affected_systems": [act["names"]]}))
        cid = r["cca_id"]
        state = lambda: next(n["state"] for n in _nodes(_got(_tree(client, W, "ann"))) if n["seat_id"] == seat)  # noqa: E731
        assert state() == "latent"
        url = f"/api/v1/org/{ea}/design/roles/{seat}"
        body = {"typed": seat, "to": "active", "reason": "made-up: typed back on the page", "cca_id": cid}
        r = client.post(url, headers=H["ann"], json=body)
        assert r.status_code == 409 and ("not approved by a person" in r.text or "not by a person" in r.text), r.text
        #  an approval no person made activates nothing; a machine applying a person's record is refused
        mach = _cca(ea, act["names"], source="health_threshold_rule")
        assert client.post(url, headers=H["ann"], json={**body, "cca_id": mach}).status_code == 409
        ok = _cca(ea, act["names"])
        from agentic_core.auth import core
        users = core._load_users()
        users[W["N"]["ann"]]["service_identity"] = True
        core._save_users(users)
        r = client.post(url, headers=H["ann"], json={**body, "cca_id": ok})
        assert r.status_code == 403 and "never changes an organisation's design" in r.text, r.text[:300]
        users[W["N"]["ann"]].pop("service_identity")
        core._save_users(users)
        assert state() == "latent"
        #  the owner's own act with a person's approved record, through the existing route: active
        _got(client.post(url, headers=H["ann"], json={**body, "cca_id": ok}))
        assert state() == "active"
        #  the pages start nothing else: the only writes they make are the request and the design route
        src = {rel: (SRC / rel).read_text(encoding="utf-8") for rel in PAGES}
        writes = {m for s in src.values() for m in re.findall(r"method:\s*'(POST|PUT|PATCH|DELETE)'", s)}
        assert writes == {"POST"}
        acts = src["components/org/RoleActs.tsx"]
        assert "'/api/v1/cca/submit'" in acts and "/design/roles/" in acts
        #  CHANGED ON PURPOSE (G145, FU-3255): the organisation-at-work page writes only to the organisation's own acts
        #  (one caller, `${base}${path}`, its paths listed here), the request and the two applying routes
        work = src.pop("components/org/OrganisationAtWork.tsx")
        assert set(re.findall(r"void act\(['`](/[a-z-]+(?:/[a-z-]+)?)", work)) == {
            "/duties/standing-order", "/duties/file", "/assignments", "/duties/ivva-finding"}
        assert set(re.findall(r"`/assignments/\$\{a\.assignment_id\}/([a-z]+)`", work)) == {"run", "check"}
        rx = r"apiJson[^(]*\(\s*([^,]+),\s*\{\s*method:\s*'POST'"
        for x in re.findall(rx, work):
            assert x == "`${base}${path}`" or "cca/submit" in x or "design/roles" in x or "/platform/roster/" in x, x
        assert "const ready = typed === p.seat_id && !busy" in work and "disabled={busy || typed !== scope ||" in work
        assert not any(w in work for w in ("/implement", "/review", "/approve", "/ivva/"))
        posts = re.findall(rx, "".join(src.values()))
        #  CHANGED ON PURPOSE (G136c, FU-3217 (a)): the third is Workstation's roster record applied by the Owner
        assert len(posts) == 3 and all("cca/submit" in x or "design/roles" in x or "/platform/roster/" in x
                                       for x in posts), posts
        #  the seat's id typed back first: the button waits for it, and each act refuses to send without it
        assert "typed === seatId && !busy" in acts
        assert "    if (!act || typed !== seatId) return;\n" in acts
        assert "    if (!act || typed !== seatId || !record.trim()) return;\n" in acts
        assert not any(w in "".join(src.values()) for w in ("/implement", "/review", "/approve"))
        hier = (ROOT / "agentic_core/org/hierarchy.py").read_text(encoding="utf-8")
        assert not re.search(r"atomic_write|store_lock|_save_|\.write_text|submit_change", hier)
    finally:
        _done(W)


# ══ the pages: the Cockpit's tab, named and keyboard-reached, contrast at its floor in both themes ═══════════════
def test_g113_the_pages_are_the_cockpits_named_keyboard_reached_and_at_their_contrast_floor_in_both_themes():
    hub = (SRC / "pages/LivingOrganisationHub.tsx").read_text(encoding="utf-8")
    assert "{ id: 'organisation', name: 'Organisation', icon: Building2, El: OrganisationHierarchy }," in hub
    assert "import { OrganisationHierarchy } from '../components/org/OrganisationHierarchy';" in hub
    test = (SRC / "pages/LivingOrganisationHub.test.tsx").read_text(encoding="utf-8")
    assert "['organisation', 'Organisation']" in test
    for rel in PAGES:
        s = (SRC / rel).read_text(encoding="utf-8")
        assert (SRC / rel.replace(".tsx", ".test.tsx")).exists(), rel
        #  no clickable thing that is not a control; every control and region named
        assert not re.search(r"<(div|span|li|p|section|article|aside|ul|tr|td|th|h[1-6])\b[^<]*?\bonClick", s), rel
        assert "aria-label" in s or "aria-labelledby" in s, rel
        assert not re.search(r"#[0-9a-fA-F]{3,8}\b|-\[#", s), rel                       # semantic roles only
    tree = (SRC / "components/org/OrganisationTree.tsx").read_text(encoding="utf-8")
    assert 'role="tree"' not in tree and "<button" in tree and "beside the Board" in tree
    hier = (SRC / "components/org/OrganisationHierarchy.tsx").read_text(encoding="utf-8")
    assert "seesAdminPages(identity)" in hier and "'/api/v1/vsb'" in hier
    #  the contrast census reads every pair the pages draw, each at its floor in light and dark
    sys.path.insert(0, str(ROOT / "scripts"))
    import appearance_census
    import contrast_census as cc
    tokens = appearance_census.load_tokens(ROOT)
    census = appearance_census.measure(ROOT, tokens=tokens, pinned=False)
    by_path = {f["path"]: f for f in census["files"]}
    measured = 0
    for theme in cc.THEMES:
        pal = cc.Palette(tokens, theme)
        for rel in PAGES:
            f = by_path.get("apps/workstation-superapp/src/" + rel)
            assert f is not None, rel
            for fg, bg, large, _n in f.get("pairs") or []:
                floor = cc.FLOORS["large_text" if large else "text"]
                measured += 1
                assert pal.on(fg, bg) >= floor, (theme, rel, fg, bg, round(pal.on(fg, bg), 2))
    assert measured > 0
