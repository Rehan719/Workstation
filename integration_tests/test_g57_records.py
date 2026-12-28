"""G57 (merged round "Phase 6 records": Q01 = W1960 and W1928, P6.14 clauses 3-4; FU-2482, P6.21; rows FU-2834 and
FU-2482). The round's guards (test_g57_):
  * the regulation (agentic_core/regulation.py) behind WORKSTATION_REGULATION, off: off changes no money cycle; on,
    the circadian map and the water cycle's stated setpoint (in the unit its binding measures) add to the reserve,
    each step recorded, capped; the rows re-measured; the switch registered and never another switch set;
  * the checklist page as the preview's index: every hold of holds.preview_view() with a link to see it in preview,
    the review checklist pages of P6.16-P6.20, read only (released() and the lists unchanged), answered only while
    preview runs;
  * the demo autopilot's preview walk: it drives only a server answering as the preview and reports the holds shown
    per page;
  * the P6 records rendered from docs/P6_RECORDS.json: fresh, every item, every cited guard found, X1-X20 once, the
    holds register re-rendered.
Every person is made up; no switch of the five is set; nothing is approved, released or deleted; nothing connects
outward."""
from __future__ import annotations

import html
import importlib.util
import json
import pathlib
import re
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client, _w3400_client, _w3400_laptop, _W3400_LISTS  # noqa: E402,F401

EXTERNAL = "AI_ALLOW_" + "EXTERNAL"
FIVE = ("AUTH_ENABLED", "SELF_SERVE_SIGNUP", EXTERNAL, "REAL_MONEY_ENABLED", "SOLE_TRADER_PACK_ENABLED")
SW = "WORKSTATION_REGULATION"


def _autopilot():
    spec = importlib.util.spec_from_file_location("g57_autopilot", ROOT / "scripts" / "demo_autopilot.py")
    ap = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ap)
    return ap


def _renderer():
    spec = importlib.util.spec_from_file_location("g57_render", ROOT / "scripts" / "render_vision_carried.py")
    rv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rv)
    return rv


def _cycle(vsb_id, reserve_rate=0.2):
    from agentic_core.economy.metabolism import EconomicMetabolism
    return EconomicMetabolism(vsb_id, "waqf_ltd_hybrid", owner="g57-made-up-owner").run_cycle(
        1000.0, 100.0, reserve_rate=reserve_rate)


# ── the regulation (P6.14 clause 3) ─────────────────────────────────────────────────────────────────────────────────
def test_g57_regulation_off_changes_no_money_cycle_and_only_the_word_true_turns_it_on(client, monkeypatch):
    from agentic_core import regulation
    from agentic_core.organism import biobus
    monkeypatch.setattr(biobus, "_circadian_cycle", lambda: "MAINTENANCE_REST")
    for v in (None, "", "1", "yes", "on", "false", "TRUE "):
        if v is None:
            monkeypatch.delenv(SW, raising=False)
        else:
            monkeypatch.setenv(SW, v)
        assert regulation.enabled() is (v is not None and v.strip().lower() == "true"), v
    for v in (None, "1", "on"):
        if v is None:
            monkeypatch.delenv(SW, raising=False)
        else:
            monkeypatch.setenv(SW, v)
        out = _cycle(f"vsb-g57-off-{uuid.uuid4().hex[:10]}", 0.2)
        reg = out["regulation"]
        assert out["reserve_rate_applied"] == 0.2 and reg["on"] is False and reg["applied"] == [], reg
        assert reg["rate_in"] == reg["rate_out"] == 0.2 and "off" in reg["said"]
        assert out["homeostasis_reserves"] == round(1000.0 * 0.2, 2), out["homeostasis_reserves"]
    rate, rec = regulation.reserve("vsb-g57-any", 0.37)
    assert rate == 0.37 and rec["applied"] == []


def test_g57_regulation_on_adds_the_circadian_phase_and_the_enforced_water_setpoint(client, monkeypatch):
    from agentic_core import regulation
    from agentic_core.biomimicry.cycles import bindings
    from agentic_core.organism import biobus
    monkeypatch.setenv(SW, "true")
    monkeypatch.delenv("WORKSTATION_WORK_BUDGET", raising=False)
    monkeypatch.setattr(biobus, "_circadian_cycle", lambda: "MAINTENANCE_REST")
    #  a new entity: no waterfall pots yet, so its liquidity (0 virtual WST) is below the stated setpoint
    out = _cycle(f"vsb-g57-on-{uuid.uuid4().hex[:10]}", 0.2)
    reg = out["regulation"]
    steps = {s["step"]: s for s in reg["applied"]}
    assert steps["circadian"]["phase"] == "MAINTENANCE_REST" and steps["circadian"]["add"] == 0.05, steps
    assert steps["setpoint:water"]["add"] == 0.05 and "virtual WST" in steps["setpoint:water"]["from"], steps
    assert steps["energy"]["add"] == 0.0 and "WORKSTATION_WORK_BUDGET" in steps["energy"]["from"]
    assert out["reserve_rate_applied"] == 0.3 == reg["rate_out"] and reg["rate_in"] == 0.2
    assert out["homeostasis_reserves"] == 300.0, out["homeostasis_reserves"]
    #  the cap: never above the economy's own conserving cap
    rate, rec = regulation.reserve("vsb-g57-on-b", 0.58)
    assert rate == regulation.RESERVE_CAP == 0.6 and rec["capped"] is True
    #  the peak phase adds nothing; liquidity above the setpoint is not enforced
    monkeypatch.setattr(biobus, "_circadian_cycle", lambda: "ACTIVE_FOCUS")
    real = bindings.read_all
    monkeypatch.setattr(bindings, "read_all", lambda vsb_id=None: {
        **real(vsb_id), "water": {"assessable": True, "value": 5000.0, "unit": "virtual WST", "subject": "liquidity",
                                  "measured_from": "made up by this test", "basis": "made up by this test"}})
    rate, rec = regulation.reserve("vsb-g57-on-c", 0.2)
    assert rate == 0.2 and [s["add"] for s in rec["applied"]] == [0.0, 0.0], rec
    #  this module turns on no other switch, and the five are never named as set
    src = (ROOT / "agentic_core" / "regulation.py").read_text(encoding="utf-8")
    for sw in FIVE + ("WORKSTATION_WORK_BUDGET",):
        for setter in (f'environ["{sw}"]', f'setenv("{sw}"', f'putenv("{sw}"', f'pop("{sw}"'):
            assert setter not in src, setter
    assert "environ[" not in src and "setdefault(" not in src


def test_g57_setpoints_are_compared_in_their_own_unit_and_the_cycles_surface_carries_them(client, monkeypatch, tmp_path):
    from agentic_core import regulation
    monkeypatch.setenv(SW, "true")
    sp = f"vsb-g57-sp-{uuid.uuid4().hex[:10]}"
    rows = {r["cycle"]: r for r in regulation.cycle_setpoints(sp)}
    assert set(rows) == {"water", "carbon", "nitrogen", "oxygen", "phosphorus", "sulfur"}
    w = rows["water"]
    assert w["stated"] and w["enforced"] and w["unit"] == w["measured_unit"] == "virtual WST" and w["below"] is True
    assert all(not r["enforced"] and not r["stated"] for k, r in rows.items() if k != "water"), rows
    #  a setpoint stated in another unit is never enforced (the cycles' surface's own comparability rule)
    bad = tmp_path / "sp.json"
    bad.write_text(json.dumps({"setpoints": {"water": {"unit": "degrees", "setpoint": 75.0, "tolerance": 0.05,
                                                       "reserve_step": 0.05}}}), encoding="utf-8")
    monkeypatch.setattr(regulation, "SETPOINTS", bad)
    w = {r["cycle"]: r for r in regulation.cycle_setpoints(sp)}["water"]
    assert w["enforced"] is False and "degrees" in w["said"], w
    #  a file not read whole states none
    bad.write_text("{not json", encoding="utf-8")
    assert not any(r["stated"] for r in regulation.cycle_setpoints(sp))
    rate, rec = regulation.reserve(sp, 0.2)
    assert not any(s["step"].startswith("setpoint") for s in rec["applied"])
    monkeypatch.undo()
    #  GET /api/v1/cycles carries the setpoints and the switch; the cycle rows are unchanged (no deviation invented)
    monkeypatch.delenv(SW, raising=False)
    body = client.get("/api/v1/cycles", params={"vsb_id": sp}).json()
    assert body["regulation"]["switch"] == SW and body["regulation"]["on"] is False
    water = {r["cycle"]: r for r in body["regulation"]["setpoints"]}["water"]
    assert water["stated"] and water["enforced"] is False and "not enforced" in water["said"]
    assert all("deviation" not in r for r in body["cycles"]), "a cycle row gained a deviation"


def test_g57_the_regulation_rows_are_re_measured_and_the_switch_is_registered(client, monkeypatch):
    from agentic_core import regulation
    monkeypatch.delenv(SW, raising=False)
    monkeypatch.delenv("WORKSTATION_WORK_BUDGET", raising=False)
    m = regulation.measure("vsb-g57-m")
    rows = {r["id"]: r for r in m["rows"]}
    assert set(rows) == {"energy", "circadian_metabolism", "cycle_setpoints"} and m["switch"]["on"] is False
    assert all(r["closed"] is True for r in rows.values()), rows
    assert not any(r["acting_now"] for r in rows.values()), rows
    assert rows["energy"]["measured"]["atp_can_fall"] is False      # the simulator still cannot fall, and says so
    assert rows["circadian_metabolism"]["measured"]["metabolism_reads_it"] is True
    monkeypatch.setenv(SW, "true")
    monkeypatch.setenv("WORKSTATION_WORK_BUDGET", "true")
    rows = {r["id"]: r for r in regulation.measure("vsb-g57-m")["rows"]}
    assert all(r["acting_now"] for r in rows.values()), rows
    dep = (ROOT / "docs" / "DEPLOYMENT.md").read_text(encoding="utf-8")
    assert f"| `{SW}` | off (unset) |" in dep and f"- `{SW}`: left unset" in dep
    pp = json.loads((ROOT / "docs" / "PROTECTED_PATHS.json").read_text(encoding="utf-8"))
    assert SW in {s["name"] for s in pp["settings"]}
    assert {"agentic_core/regulation.py", "docs/REGULATION_SETPOINTS.json", "docs/P6_RECORDS.json"} <= {
        p["glob"] for p in pp["paths"]}
    for f in ("startup.sh", "render.yaml", "docker-compose.yml", "Dockerfile", ".env.example"):
        p = ROOT / f
        if p.is_file():
            assert SW not in p.read_text(encoding="utf-8", errors="ignore"), f


# ── the checklist page: the preview's index (FU-2482; P6.14 clause 4) ───────────────────────────────────────────────
def test_g57_the_checklist_page_lists_every_hold_with_a_link_to_see_it_and_releases_nothing(client, monkeypatch,
                                                                                           tmp_path):
    from agentic_core import holds
    from agentic_core import preview as pv
    from agentic_core.preview import checklist
    guard = _w3400_laptop(monkeypatch, tmp_path)
    raw = {p: (ROOT / p).read_bytes() for p in _W3400_LISTS}
    rel = {k: holds.released(k) for k in holds.rows()}
    gate = holds.release_gate()
    src = checklist.source()
    reg = [r["id"] for r in json.loads((ROOT / "docs" / "HOLDS_REGISTER.json").read_text(encoding="utf-8"))["holds"]]
    assert sorted(src["holds"]) == sorted(reg), "the checklist has no entry for a hold, or one for no hold"
    routes = set(re.findall(r'path="(/[^"]*)"', (ROOT / "apps/workstation-superapp/src/App.tsx").read_text(
        encoding="utf-8")))
    for k, c in src["holds"].items():
        assert c["view"] in pv.VIEWS and c["try"], k
        assert c["page"] is None or c["page"] in routes, (k, c["page"])
    for k in checklist.FEATURES:
        f = src["features"][k]
        assert f["steps"] and set(f["holds"]) <= set(reg), k
        for s in f["steps"]:
            assert s["view"] in pv.VIEWS and s["try"] and s["data"] and s["expect"], (k, s)
            assert s["page"] is None or s["page"] in routes | {checklist.INDEX_PAGE}, (k, s["page"])
    c = _w3400_client()
    #  outside preview, none of it is answered by the checklist
    assert pv.active() is False
    assert c.get(checklist.JSON).status_code == 404
    assert "preview-checklist-holds" not in c.get(checklist.INDEX_PAGE).text
    try:
        guard.activate("owner", env={}, dotenv={})
        idx = holds.preview_view()
        page = c.get(checklist.INDEX_PAGE)
        assert page.status_code == 200 and page.headers["content-type"].startswith("text/html"), page.text[:300]
        assert page.headers["x-workstation-preview"] == "owner" and page.headers["cache-control"] == "no-store"
        assert '<meta name="workstation-preview" content="on">' in page.text and html.escape(pv.BAND) in page.text
        assert "prefers-color-scheme: dark" in page.text and "--bg:#f8fafc" in page.text
        for r in idx["rows"]:
            assert f'href="{checklist.SEE}{r["id"]}"' in page.text, r["id"]
        for k in checklist.FEATURES:
            assert f'href="{checklist.FEATURE_PAGE}{k}"' in page.text, k
        js = c.get(checklist.JSON).json()
        assert [r["id"] for r in js["rows"]] == [r["id"] for r in idx["rows"]]
        assert all(r["link"] == checklist.SEE + r["id"] for r in js["rows"])
        by = {r["id"]: r for r in js["rows"]}
        assert by["H10"]["shown_in_preview"] is False and by["H25"]["shown_in_preview"] is False
        assert by["H10"]["page"] is None and by["H25"]["page"] is None
        assert all(r["public_waits_for"] for r in js["rows"] if r["shown_in_preview"])
        #  a link to see it: the view set by this answer, then the hold's page
        see = c.get(checklist.SEE + "H21", follow_redirects=False)
        assert see.status_code == 303 and see.headers["location"] == "/qep", see.text
        assert "ws_preview_view=adult" in see.headers["set-cookie"] and "HttpOnly" in see.headers["set-cookie"]
        kid = c.get(checklist.SEE + "H24", follow_redirects=False)
        assert kid.status_code == 303 and "ws_preview_view=child" in kid.headers["set-cookie"]
        for k, said in (("H10", "never opens"), ("H25", "never opens"), ("H04", "not built yet"),
                        ("H63", "no page")):      #  G81, ON PURPOSE: H22 was built by G54 and has its page now
            p = c.get(checklist.SEE + k, follow_redirects=False)
            assert p.status_code == 200 and said in p.text.lower(), (k, p.text[:400])
        assert c.get(checklist.SEE + "H999", follow_redirects=False).status_code == 404
        assert c.get(checklist.SEE + "../x", follow_redirects=False).status_code != 303
        for k in checklist.FEATURES:
            f = c.get(checklist.FEATURE_PAGE + k)
            assert f.status_code == 200 and "preview-feature-steps" in f.text, k
            for st in src["features"][k]["steps"]:
                for part in ("try", "data", "expect"):
                    assert html.escape(st[part]) in f.text, (k, part)
        assert c.get(checklist.FEATURE_PAGE + "P6.15").status_code == 404
        assert "NOT BUILT" in json.dumps(src["features"]["P6.17"]).upper() or "not built" in c.get(
            checklist.FEATURE_PAGE + "P6.17").text
        #  the public view: every hold closed in the status; the checklist still lists every hold as the register says
        c.cookies.clear()
        c.cookies.set("ws_preview_view", "public")
        assert c.get("/api/v1/preview/status").json()["held_shown"] == []
        assert c.get("/api/v1/preview/status").json()["checklist"] == checklist.INDEX_PAGE
        #  a write to the checklist is no route: nothing is changed by it
        assert c.post(checklist.INDEX_PAGE, json={}).status_code != 200
        #  a hold the register does not show in preview is never opened as a page, whatever its checklist entry names
        real_pv = holds.preview_view
        monkeypatch.setattr(holds, "preview_view", lambda: {**real_pv(), "rows": [
            {**r, "shown_in_preview": False, "why_not": "held by this test"} if r["id"] == "H21" else r
            for r in real_pv()["rows"]]})
        assert checklist.see("H21").get("go") is None and b"held by this test" in checklist.see("H21")["page"]
        assert {r["id"]: r for r in checklist.rows()["rows"]}["H21"]["page"] is None
        monkeypatch.setattr(holds, "preview_view", real_pv)
    finally:
        guard.deactivate()
    assert {p: (ROOT / p).read_bytes() for p in _W3400_LISTS} == raw
    assert {k: holds.released(k) for k in holds.rows()} == rel and holds.release_gate() == gate


# ── the autopilot's preview walk ───────────────────────────────────────────────────────────────────────────────────
def test_g57_the_preview_walk_drives_only_the_preview_and_reports_the_holds_shown_per_page(client, monkeypatch,
                                                                                          tmp_path):
    ap = _autopilot()
    from agentic_core.preview import checklist
    #  the gate: this machine only, never the Owner's app or the demo's port, and only a server answering as preview
    assert "not this machine" in ap.preview_refusal("made-up.invalid", 8050, get=lambda p: (200, '{"preview": true}'))
    assert ap.preview_refusal("127.0.0.1", 8020, get=lambda p: (200, '{"preview": true}'))
    assert ap.preview_refusal("127.0.0.1", ap.PORT, get=lambda p: (200, '{"preview": true}'))
    assert "not the Owner's local preview" in ap.preview_refusal("127.0.0.1", 8050, get=lambda p: (404, ""))
    assert "not the Owner's local preview" in ap.preview_refusal("127.0.0.1", 8050,
                                                                 get=lambda p: (200, '{"preview": false}'))

    def down(p):
        raise OSError("refused")
    assert "nothing answers" in ap.preview_refusal("127.0.0.1", 8050, get=down)
    asked = []
    assert ap.preview_refusal("127.0.0.1", 8050, get=lambda p: asked.append(p) or (200, '{"preview": true}')) == ""
    assert asked == [ap.PREVIEW_STATUS]
    #  the plan: pages of this server only, each page and view once, from the shown rows that name a page
    plan = ap.preview_walk_plan({"rows": [
        {"id": "H1", "shown_in_preview": True, "page": "/qep", "view": "adult"},
        {"id": "H2", "shown_in_preview": True, "page": "/qep", "view": "adult"},
        {"id": "H3", "shown_in_preview": False, "page": "/qep", "view": "adult"},
        {"id": "H4", "shown_in_preview": True, "page": "http://example.invalid/x", "view": "owner"},
        {"id": "H5", "shown_in_preview": True, "page": None, "view": "owner"},
        {"id": "H6", "shown_in_preview": True, "page": "/", "view": "child"}]})
    assert plan == [{"page": "/qep", "view": "adult", "holds": ["H1", "H2"]},
                    {"page": "/", "view": "child", "holds": ["H6"]}], plan
    #  the walk, on the real preview door (the app wrapped, preview on, made-up people)
    guard = _w3400_laptop(monkeypatch, tmp_path)
    c = _w3400_client()
    try:
        guard.activate("owner", env={}, dotenv={})
        real = ap.preview_walk_plan(c.get(checklist.JSON).json())
        assert {s["page"] for s in real} >= {"/qep", "/"} and len({(s["page"], s["view"]) for s in real}) == len(real)

        def set_view(v):
            assert c.post("/api/v1/preview/view", json={"as": v}).status_code == 200

        def open_page(path):
            return c.get(path).status_code < 500

        def read_status():
            return c.get("/api/v1/preview/status").json()
        reports = ap.preview_walk(real, set_view, open_page, read_status)
        by = {(r["page"], r["view"]): r for r in reports}
        assert "H21" in by[("/qep", "adult")]["shown"] and "H24" in by[("/", "child")]["shown"], by
        assert all(set(r["shown"]) | set(r["not_shown"]) == set(s["holds"]) for r, s in zip(reports, real))
        lines = ap.preview_walk_lines(reports)
        assert any(line.startswith("/qep as adult: opened; holds shown: ") and "H21" in line for line in lines)
        assert lines[-1].startswith(f"preview walk: {len(real)} pages")
        #  a view the preview did not take: nothing counted as shown
        wrong = ap.preview_walk([{"page": "/qep", "view": "adult", "holds": ["H21"]}], lambda v: None,
                                lambda p: True, lambda: {"view": "public", "held_shown": [{"id": "H21"}]})
        assert wrong[0]["shown"] == [] and wrong[0]["not_shown"] == ["H21"] and "not 'adult'" in wrong[0]["said"]
        #  a page that does not open: nothing shown on it
        shut = ap.preview_walk([{"page": "/qep", "view": "adult", "holds": ["H21"]}], lambda v: None,
                               lambda p: False, lambda: {"view": "adult", "held_shown": [{"id": "H21"}]})
        assert shut[0]["opened"] is False and shut[0]["shown"] == []
    finally:
        guard.deactivate()
    src = (ROOT / "scripts" / "demo_autopilot.py").read_text(encoding="utf-8")
    body = src[src.index("def preview_main"):src.index("def main(")]
    assert "preview_refusal(HOST, port)" in body and body.index("preview_refusal(") < body.index("sync_playwright")
    assert "urllib.parse.urlsplit(req.url).path not in allowed" in body and "if not same_origin(req.url, base):" in body
    for word in ("fill(", "type(", "password", "/auth"):
        assert word not in body, word


# ── the records (P6.14 clause 4) ───────────────────────────────────────────────────────────────────────────────────
def test_g57_the_p6_records_are_rendered_fresh_and_cite_every_guard(tmp_path, monkeypatch):
    rv = _renderer()
    assert rv.main(["--check"]) == 0, "a P6 rendering is stale: run python scripts/render_vision_carried.py"
    f = rv.facts()
    assert sorted(f["items"], key=rv._num) == [f"P6.{i}" for i in range(1, 22)]
    for k, v in f["items"].items():
        assert v["missing_guards"] == [], (k, v["missing_guards"])
        assert v["guards"] or v["state"].upper().startswith("NOT BUILT"), k
    #  CHANGED ON PURPOSE (merged round G158 and its review 2, 2026-12-26): P6.17 is built and held (H22) and still not
    #  COMPLETE: clause 5's calibration waits for the Owner's labelled set, a row its record names (clause_rows)
    assert f["items"]["P6.17"]["complete"] is False and "built and held (H22" in f["items"]["P6.17"]["state"]
    #  CHANGED ON PURPOSE (merged round G194): review 1's residual, a question no word list reads (FU-3469), is built and closed
    assert f["items"]["P6.17"]["open_rows"] == ["FU-2996"]
    assert {"test_g54_", "test_g158_"} <= set(f["items"]["P6.17"]["guards"])
    #  CHANGED ON PURPOSE (merged round G187): P6.18 is complete: the Owner's text file is in the tree, pinned and quoted
    assert sorted(k for k, v in f["items"].items() if not v["complete"]) == ["P6.16", "P6.17", "P6.9"]
    assert "test_g57_" in f["items"]["P6.14"]["guards"] and "test_g57_" in f["items"]["P6.21"]["guards"]
    #  CHANGED ON PURPOSE (G143): P6.20's text also cites the guards of its other clauses, and its record is COMPLETE
    #  since the Owner re-worded the clause on the administrator's acts (2026-12-26)
    assert {"test_w1950_", "test_w2702_"} <= set(f["items"]["P6.20"]["guards"]) and f["items"]["P6.20"]["complete"] is True
    #  an item with an open row is never COMPLETE
    assert all(not v["complete"] for v in f["items"].values() if v["open_rows"])
    xs = [x["id"] for x in f["rec"]["forbidden_forms"]]
    assert xs == [f"X{i}" for i in range(1, 21)]
    fable = (ROOT / "docs" / "FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8")
    assert fable.count(rv.F_BEGIN) == 1 and fable.index(rv.F_END) < fable.index(rv.F_ANCHOR)
    block = fable[fable.index(rv.F_BEGIN):fable.index(rv.F_END)]
    for i in range(1, 22):
        assert f"      P6.{i} " in block, i
    for x in xs:
        assert f"      {x} " in block, x
    assert all(len(line) <= 120 for line in block.split("\n")[1:])
    md = (ROOT / "docs" / "HOLDS_REGISTER.md").read_text(encoding="utf-8")
    for h in f["reg"]:
        assert f"| {h['id']} |" in md, h["id"]
    vis = (ROOT / "docs" / "WORKSTATION_IDBO_WHOLE_VISION.md").read_bytes()
    assert vis.count(rv.M_BEGIN.encode()) == 1 and b"\r\n" in vis and b"\n" not in vis.replace(b"\r\n", b"")
    qep = (ROOT / "docs" / "QURAN_EDUCATION_PLATFORM_VISION.md").read_text(encoding="utf-8")
    assert qep.count(rv.M_BEGIN) == 1 and qep.index("### Where each part is carried") < qep.index(rv.M_BEGIN) \
        < qep.index("### Decided by the Owner, 2026-11-22")
    #  a stale rendering is caught (a copy of the records with one state changed; nothing in the tree is written)
    rec = json.loads(rv.RECORDS.read_text(encoding="utf-8"))
    rec["items"]["P6.3"]["state"] = "changed by the test"
    alt = tmp_path / "P6_RECORDS.json"
    alt.write_text(json.dumps(rec), encoding="utf-8")
    monkeypatch.setattr(rv, "RECORDS", alt)
    written = []
    monkeypatch.setattr(pathlib.Path, "write_bytes", lambda self, b: written.append(self))
    assert rv.main(["--check"]) == 1 and written == []


def test_g57_landing_the_see_link_follows_only_a_path_on_this_site():
    """FU-2968 (G57 review): SEE redirects only to a same-site path; any other target is never followed."""
    from agentic_core.preview import checklist as C
    for good in ("/genesis", "/law?x=1", "/a/b#c"):
        assert C._same_site(good), good
    for bad in ("//evil.example", "/\\evil.example", "https://evil.example", "/x\\y", "javascript:alert(1)",
                "/a b", "", None, "relative", "/a\nb", "/p:q"):
        assert not C._same_site(bad), bad
