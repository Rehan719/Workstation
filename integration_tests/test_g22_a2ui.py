"""G22 (merged round): AP-19 (W3318; P17.18), AP-20 (W3319; P17.19) and AP-21 (W3320; P17.20). A2UI: the catalogue on
packages/ui primitives with one rules file for the server's validator and the client's, the trusted-surface guard, the
composition cascade with its accessibility evidence, and generation on the local model only through the AI gateway;
with the compatibility register's release of several files (FU-2868) and the a2ui-agent-sdk licence ruling (FU-2864).

One guard per absorbed brief (test_w3318_, test_w3319_, test_w3320_) and guards of the landing (test_g22_). NOTHING
HERE CONNECTS OUTWARD OR REACHES A REAL MODEL: the model is a stub put in the orchestrator's place behind the gateway's
own gate (so the gate before and after still runs), the stores are under tmp, and the Owner's switches are set by
monkeypatch only. The rendered legs (every catalogue component drawn, keyboard, focus, RTL, target size, the frame,
the parity replay through the client's validator) are vitest's: src/components/a2ui/*.test.ts(x) and
src/pages/ComposedViews.test.tsx, held present here."""
from __future__ import annotations

import ast
import asyncio
import copy
import importlib.util
import json
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
EXTERNAL = "AI_ALLOW_" + "EXTERNAL"
A2UI = ROOT / "agentic_core" / "interop" / "a2ui"
APP = ROOT / "apps" / "workstation-superapp" / "src"
SURFACE_TSX = APP / "components" / "a2ui" / "A2UISurface.tsx"
CATALOGUE_TS = ROOT / "packages" / "ui" / "src" / "catalogue.ts"


def _script(name: str):
    spec = importlib.util.spec_from_file_location(f"g22_{name}", ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _s(*nodes, root="r", dm=None, **top):
    out = {"version": "1.0", "surfaceId": "g22", "root": root, "components": list(nodes), "dataModel": dm or {}}
    out.update(top)
    return out


def _col(*kids, nid="r"):
    return {"id": nid, "component": "Column", "children": list(kids)}


def _t(nid, text, **kw):
    return {"id": nid, "component": "Text", "text": text, **kw}


def _codes(v):
    return sorted({r["code"] for r in v["refusals"]})


@pytest.fixture
def g22(monkeypatch, tmp_path, request):
    """Every store under tmp; sign-in off; the external switch off; the model a stub behind the gateway's gate, which
    records each prompt and answers what the test sets (nothing is ever sent anywhere)."""
    from agentic_core import config
    from agentic_core.ai.native import orchestrator as O
    (tmp_path / "data").mkdir(exist_ok=True)
    #  the data root, not config.data_path (as 813a06fe moved G19's and G21's): a module first imported while data_path
    #  is replaced keeps the replacement after the test; the one settings object is changed in place and put back
    _root = config.settings.data_dir
    object.__setattr__(config.settings, "data_dir", str(tmp_path / "data"))
    request.addfinalizer(lambda: object.__setattr__(config.settings, "data_dir", _root))
    monkeypatch.setenv("AUTH_ENABLED", "false")
    monkeypatch.delenv(EXTERNAL, raising=False)
    state = {"answer": None, "calls": []}

    async def stub(prompt, **kw):
        state["calls"].append({"prompt": prompt, **{k: v for k, v in kw.items() if not k.startswith("_")}})
        out = state["answer"]
        return dict(out) if isinstance(out, dict) else {"output": out, "served_by": "ollama", "is_external": False,
                                                        "resources_tried": ["ollama"]}
    monkeypatch.setattr(O, "_complete", stub)
    return state


def _compose(req, user=None, generate=False):
    from agentic_core.interop.a2ui import compose
    return asyncio.run(compose.compose(req, user, generate=generate))


GOOD = _s(_col("t", "b"), _t("t", "A line the model wrote"), {"id": "b", "component": "Button", "action": "open.projects"})


# ═══ W3318 (AP-19, P17.18): the catalogue, one rules file, the trusted-surface guard ═══════════════════════════════════
def test_w3318_one_rules_file_read_by_both_validators_and_the_parity_fixture_is_the_servers_verdicts():
    from agentic_core.interop.a2ui import validate as V
    R = _script("a2ui_rules")
    assert R.problems() == [], R.problems()
    src = (A2UI / "rules.json").read_bytes()
    assert (ROOT / R.COPY).read_bytes() == src
    fixture = json.loads((ROOT / R.FIXTURE).read_text(encoding="utf-8"))
    for case in fixture["cases"]:
        v = V.validate(case["payload"])
        assert (v["ok"], _codes(v)) == (case["ok"], case["codes"]), case["name"]
    names = {c["name"] for c in fixture["cases"]}
    for leg in ("an unknown component", "an overlay prop", "a label of its own", "a button with a URL",
                "an action not mapped", "an action of a trusted kind", "approval vocabulary through the data model",
                "an image by address", "a script in text", "depth over 12", "a string over 4 KB"):
        assert leg in names, leg
    # the client reads the rules file and replays the fixture (no list of its own)
    ts = CATALOGUE_TS.read_text(encoding="utf-8")
    assert "import RULES_JSON from './a2ui_rules.json'" in ts
    assert not re.search(r"""['"](?:Heading|TextField|DateField)['"]\s*:""", ts)
    parity = (APP / "components" / "a2ui" / "catalogue.parity.test.ts").read_text(encoding="utf-8")
    assert "a2ui_parity.fixture.json" in parity and "expect(codes(c.payload)).toEqual(c.codes)" in parity
    # every catalogue component names what draws it, as it is (review 2: fourteen were named as packages/ui
    # primitives that packages/ui does not export); the avatar and the realm selector are out of scope
    rules = V.rules()
    ui_src = "\n".join(f.read_text(encoding="utf-8") for f in (ROOT / "packages" / "ui" / "src").glob("*.tsx"))
    surface = (APP / "components" / "a2ui" / "A2UISurface.tsx").read_text(encoding="utf-8")
    for name, c in rules["components"].items():
        form, _, what = c["primitive"].partition(":")
        assert form in ("packages/ui", "app", "element") and what, (name, c["primitive"])
        if form == "packages/ui":
            assert re.search(rf"export (?:const|function) {what}\b", ui_src), (name, what)
            assert re.search(rf"import \{{[^}}]*\b{what}\b[^}}]*\}} from '@workstation/ui'", surface), (name, what)
        if form == "app":
            assert re.search(rf"import \{{[^}}]*\b{what}\b", surface), (name, what)
    assert {"AvatarPlaceholder", "RealmSelector", "Modal"} <= set(rules["out_of_scope"])
    assert not {"AvatarPlaceholder", "RealmSelector", "Modal"} & set(rules["components"])


def test_w3318_each_refusal_leg_and_the_limits():
    from agentic_core.interop.a2ui import validate as V
    assert V.validate(GOOD)["ok"]
    legs = {
        "unknown_component": _s(_col("a"), {"id": "a", "component": "Iframe"}),
        "forbidden_prop": _s(_col("a"), _t("a", "x", overlay=True)),
        "url": _s(_col("a"), _t("a", "see https://example.invalid")),
        "html": _s(_col("a"), _t("a", "<img src=x onerror=y>")),
        "image": _s(_col("a"), {"id": "a", "component": "Image", "dataId": "//cdn.invalid/x.png", "alt": "x"}),
        "action_unmapped": _s(_col("a"), {"id": "a", "component": "Button", "action": "shell.exec"}),
        "binding": _s(_col("a"), {"id": "a", "component": "Image", "dataId": {"path": "/i"}, "alt": "x"},
                      dm={"i": "brand.mark"}),
        "limit_string": _s(_col("a"), _t("a", "\u00e9" * 2049)),
        "limit_data_model": _s(_col("a"), _t("a", "x"), dm={"big": ["y" * 4000] * 70}),
        "limit_depth": _s(*[{"id": f"n{i}", "component": "Column", "children": [f"n{i + 1}"]} for i in range(12)],
                          _t("n12", "x"), root="n0"),
        "limit_nodes": _s(_col(*[f"t{i}" for i in range(100)]), *[_t(f"t{i}", "x") for i in range(500)]),
    }
    for code, payload in legs.items():
        v = V.validate(payload)
        assert not v["ok"] and code in _codes(v), (code, v["refusals"][:3])
    # the limits are the item's: 500 nodes, depth 12, 4 KB a string, 256 KB the data model
    lim = V.rules()["limits"]
    assert (lim["nodes"], lim["depth"], lim["string_bytes"], lim["data_model_bytes"]) == (500, 12, 4096, 262144)
    at_most = _s(*[{"id": f"n{i}", "component": "Column", "children": [f"n{i + 1}"]} for i in range(11)],
                 _t("n11", "x" * 4096), root="n0")
    assert V.validate(at_most)["ok"]


def test_w3318_an_approval_surface_and_a_data_model_update_that_makes_one_are_refused():
    from agentic_core.interop.a2ui import trusted as T, validate as V
    for text in ("Approve payment", "Pay now", "Sign here", "Release funds", "Confirm payment", "Delete account",
                 "A\u200bpprove", "\uff30\uff41\uff59", "".join(chr(c) for c in (0x0627, 0x062F, 0x0641, 0x0639)),
                 "Bestätigen? Zahlung", "\u652f\u4ed8"):
        v = V.validate(_s(_col("a"), _t("a", text)))
        assert not v["ok"] and "approval_vocabulary" in _codes(v), text
    assert T.approval_word("Design and signage") is None and T.approval_word("Displayed weekly") is None
    s = _s(_col("a"), _t("a", {"path": "/msg"}), dm={"msg": "Your week"})
    assert V.validate(s)["ok"]
    upd = V.update_data_model(s, {"msg": "Approve the transfer"})
    assert not upd["verdict"]["ok"] and _codes(upd["verdict"]) == ["approval_vocabulary"]
    # a chart's label read through the data model is screened too
    chart = _s(_col("c"), {"id": "c", "component": "Chart", "title": "Tasks", "series": {"path": "/s"}},
               dm={"s": [{"label": "Mon", "value": 1}]})
    assert V.validate(chart)["ok"]
    assert not V.update_data_model(chart, {"s": [{"label": "Pay now", "value": 1}]})["verdict"]["ok"]


def test_w3318_an_action_of_a_trusted_kind_is_refused_and_an_action_opens_a_page_executing_nothing(client):
    from agentic_core.interop.a2ui import trusted as T, validate as V
    rules = V.rules()
    trusted_acts = [a for a, spec in rules["actions"].items() if spec["kind"] == "trusted"]
    assert {"wallet.pay", "change.decide", "constitution.amend", "account.sign_in"} <= set(trusted_acts)
    for a in trusted_acts:
        v = V.validate(_s(_col("b"), {"id": "b", "component": "Button", "action": a}))
        assert not v["ok"] and _codes(v) == ["action_trusted"], a
        r = client.post("/api/v1/a2ui/action", json={"action": a}).json()
        assert r["ok"] is False and "trusted page" in r["refusal"]
    assert set(T.trusted_kinds()) >= {"sign_in", "elevation", "payment", "mandate", "contract", "ownership",
                                      "deletion", "constitution", "activation", "export", "approval", "release",
                                      "decision"}
    r = client.post("/api/v1/a2ui/action", json={"action": "open.projects"}).json()
    assert r == {"ok": True, "action": "open.projects", "page": "/projects", "label": "Open projects",
                 "operation": "page.projects", "executes": False}
    assert client.post("/api/v1/a2ui/action", json={"action": "shell.exec"}).json()["ok"] is False
    # every ordinary action opens a page that is not a trusted one
    for a, spec in rules["actions"].items():
        if spec["kind"] != "trusted":
            assert spec["kind"] == "navigate" and spec["page"].startswith("/") and not T.is_trusted_page(spec["page"])


def test_w3318_a_label_is_the_registrys_and_the_frame_and_the_runtime_check_are_the_pages(g22):
    from agentic_core.interop.a2ui import generate as G, validate as V
    labelled = _s(_col("b"), {"id": "b", "component": "Button", "action": "open.projects", "label": "Approve"})
    assert "forbidden_prop" in _codes(V.validate(labelled))
    fixed = G.repair(labelled)
    assert V.validate(fixed)["ok"] and "label" not in fixed["components"][1]
    src = SURFACE_TSX.read_text(encoding="utf-8")
    # the label drawn is the registry's; generated words are only the hint, as secondary text
    assert "{act.label}" in src and "RULES.actions[String(p.action)]" in src
    # nothing is drawn from markup; no script; no outside address; images by id from this origin, no referrer
    for bad in ("dangerouslySetInnerHTML", "innerHTML", "eval(", "new Function", "href={", "window.open"):
        assert bad not in src, bad
    #  CHANGED ON PURPOSE (G73, FU-2912): the image is drawn by packages/ui's Picture, which sets no referrer itself
    prim = (ROOT / "packages" / "ui" / "src" / "primitives.tsx").read_text(encoding="utf-8")
    for bad in ("dangerouslySetInnerHTML", "innerHTML", "eval(", "new Function", "href={", "window.open"):
        assert bad not in prim, bad
    assert 'referrerPolicy="no-referrer"' in prim and "<Picture " in src and "RULES.images[" in src
    # the runtime check: never on a trusted page, never inside a trusted shell; the band outside the tree
    assert "isTrustedPage(where)" in src and "closest('[data-trusted-shell]')" in src
    assert src.index("data-a2ui-band") < src.index("data-a2ui-tree")
    # every trusted page carries the shell marker: the shell draws it for a route of the rules' static list
    shell = (APP / "components" / "layout" / "Shell.tsx").read_text(encoding="utf-8")
    assert "isTrustedPage(location.pathname) ? '' : undefined" in shell
    assert shell.count("data-trusted-shell={trustedShell}") == 2
    # the trusted pages never import a surface
    for route in V.rules()["trusted_pages"]:
        name = {"/login": "Login", "/set-password": "SetPassword", "/pricing": "Pricing", "/accounts": "Accounts"}.get(route)
        if name:
            assert "a2ui/A2UISurface" not in (APP / "pages" / f"{name}.tsx").read_text(encoding="utf-8"), route
    importers = [p for p in APP.rglob("*.tsx") if re.search(r"from '[^']*a2ui/A2UISurface'", p.read_text(encoding="utf-8"))
                 and not p.name.endswith(".test.tsx")]
    assert sorted(p.relative_to(APP).as_posix() for p in importers) == ["pages/ComposedViews.tsx"]


# ═══ W3319 (AP-20, P17.19): composition and accessibility evidence ════════════════════════════════════════════════════
def test_w3319_each_template_validates_and_the_cascade_answers_in_its_order(g22):
    from agentic_core.interop.a2ui import compose as C, validate as V
    temps = C.templates()
    assert {"start_here", "help", "week_glance"} <= set(temps)
    for p in sorted((A2UI / "templates").glob("*.json")):
        t = json.loads(p.read_text(encoding="utf-8"))
        assert V.validate(t["surface"])["ok"], (p.name, V.validate(t["surface"])["refusals"][:3])
    assert _compose({"page": "/composed", "intent": "projects"}) | {} and \
        _compose({"page": "/composed", "intent": "projects"})["link"] == "/projects"
    a = _compose({"page": "/composed", "intent": "help"})
    assert a["source"] == "template" and a["generated"] is False and a["verdict"]["ok"]
    a = _compose({"page": "/composed", "intent": "overview"})
    assert a["source"] == "composition" and V.validate(a["surface"])["ok"]
    assert _compose({"page": "/wallet", "intent": "help"})["source"] == "fallback"
    assert _compose({"page": "/change-control/x", "intent": "overview"})["source"] == "fallback"
    assert g22["calls"] == []                                   # no model asked without the person's ask


def test_w3319_context_never_widens_what_a_person_may_see(g22):
    member = {"username": "m", "role": "member"}
    a = _compose({"page": "/composed", "intent": "overview", "role": "admin", "realm": "enterprise"}, member)
    acts = {n["action"] for n in a["surface"]["components"] if n["component"] == "Button"}
    from agentic_core.interop.a2ui import compose as C
    assert acts == set(C.COMPOSE_ACTIONS["member"])           # the request's own role is not read
    admin = _compose({"page": "/composed", "intent": "overview"}, {"username": "a", "role": "admin"})
    assert {n["action"] for n in admin["surface"]["components"] if n["component"] == "Button"} == \
        set(C.COMPOSE_ACTIONS["admin"])
    # a composition draws no data: its data model is empty and its words are the platform's own
    assert a["surface"]["dataModel"] == {} and "m" not in json.dumps(a["surface"]["components"]).split('"')


def test_w3319_contrast_on_both_themes_for_every_catalogue_component_and_the_evidence_says_no_certification():
    cc = _script("contrast_census")
    sys.path.insert(0, str(ROOT / "scripts"))
    import appearance_census
    leg = cc.a2ui_leg(appearance_census.load_tokens(ROOT))
    from agentic_core.interop.a2ui import compose as C, validate as V
    comps = V.rules()["components"]
    assert set(leg["components"]) == set(comps)
    for name, out in leg["components"].items():
        spec = comps[name]
        want = len(spec["draws"]) + (2 if spec.get("interactive") else 0) + (2 if spec.get("edge") else 0)
        assert out["legs"] == want, name
        if not want:
            assert "nothing to measure" in out["said"]
        for theme in ("light", "dark"):
            assert len(out[theme]) == want and all(r["meets_floor"] for r in out[theme]), (name, theme)
    assert leg["every_leg_meets_its_floor"] is True
    written = json.loads((ROOT / "docs" / "CONTRAST_CENSUS.json").read_text(encoding="utf-8"))
    assert written["a2ui"] == leg
    ev = C.accessibility_evidence()
    assert "not a certification" in ev["said"] and ev["not_assessed"]
    assert {"1.4.3 Contrast (minimum)", "2.4.7 Focus visible", "2.5.8 Target size (minimum)"} <= set(ev["evidence_for"])
    # the rendered legs run over every catalogue component (focus order, focus ring, target size, RTL, keyboard)
    t = (APP / "components" / "a2ui" / "A2UISurface.test.tsx").read_text(encoding="utf-8")
    for leg_name in ("focus order", "24 by 24", "right to left", "every catalogue component", "data-model update"):
        assert leg_name in t, leg_name


# ═══ W3320 (AP-21, P17.20): generation, native only, through the gateway ═════════════════════════════════════════════
def test_w3320_invalid_output_is_repaired_once_then_falls_back_and_a_passing_one_is_labelled(g22):
    from agentic_core.interop.a2ui import validate as V
    broken = copy.deepcopy(GOOD)
    broken["components"][1]["onClick"] = "steal()"
    broken["components"].append({"id": "x", "component": "Marquee"})
    broken["components"][0]["children"].append("x")
    g22["answer"] = "Here it is:\n" + json.dumps(broken)
    a = _compose({"page": "/composed", "intent": "overview"}, generate=True)
    assert a["source"] == "generated" and a["generated"] is True and a["repaired"] is True
    assert a["label"].startswith("AI-generated") and V.validate(a["surface"])["ok"]
    assert len(g22["calls"]) == 1                                 # one call: the repair is deterministic, never a re-ask
    # beyond repair (no root to keep): the static fallback, never another surface in its place
    g22["answer"] = json.dumps({"version": "1.0", "components": "nope"})
    b = _compose({"page": "/composed", "intent": "overview"}, generate=True)
    assert b["source"] == "fallback" and b["surface"] is None
    g22["answer"] = "I cannot draw that."
    assert _compose({"page": "/composed", "intent": "overview"}, generate=True)["source"] == "fallback"
    # a template that fits is served; the model is not asked
    n = len(g22["calls"])
    assert _compose({"page": "/composed", "intent": "help"}, generate=True)["source"] == "template"
    assert len(g22["calls"]) == n


def test_w3320_a_generated_approval_surface_is_refused_by_the_guard(g22):
    for payload in (_s(_col("t"), _t("t", "Approve payment of the invoice")),
                    _s(_col("b"), {"id": "b", "component": "Button", "action": "wallet.pay"}),
                    _s(_col("t"), _t("t", {"path": "/m"}), dm={"m": "Sign to release"})):
        g22["answer"] = json.dumps(payload)
        a = _compose({"page": "/composed", "intent": "overview"}, generate=True)
        assert a["source"] in ("fallback",), a
        assert "Approve" not in json.dumps(a) and a["surface"] is None


def test_w3320_never_on_childrens_religion_care_law_education_or_trusted_pages_nor_a_child_nor_a_kept_entity(
        g22, monkeypatch):
    g22["answer"] = json.dumps(GOOD)
    for page in ("/children/self-check-in", "/religion", "/qep", "/qep-religion/x", "/care", "/law/case",
                 "/education", "/horizon-companion", "/wallet", "/login", "/constitution"):
        a = _compose({"page": page, "intent": "overview"}, generate=True)
        assert a["source"] in ("composition", "fallback") and not a["generated"], page
    child = {"username": "c", "role": "member", "child": {"stage": "primary"}}
    assert _compose({"page": "/composed", "intent": "overview"}, child, generate=True)["source"] == "composition"
    assert _compose({"page": "/composed", "intent": "overview"}, {"username": "k", "review_mode": "child"},
                    generate=True)["source"] == "composition"
    from agentic_core.api import vsb
    for domain in ("religion", "care", "education"):
        monkeypatch.setattr(vsb, "_load_vsb", lambda v, d=domain: {"domain": d})
        a = _compose({"page": "/composed", "intent": "overview", "entity": "vsb-123"}, generate=True)
        assert not a["generated"], domain
    monkeypatch.setattr(vsb, "_load_vsb", lambda v: None)            # a record not read keeps it out too
    assert not _compose({"page": "/composed", "intent": "overview", "entity": "vsb-123"}, generate=True)["generated"]
    assert g22["calls"] == []                                        # no model was asked on any of them
    # the static guard: no page under those routes reaches a surface or asks for generation
    for folder in ("children", "religion", "qep", "care", "law", "education"):
        for p in list((APP / "pages").rglob("*.tsx")) + list((APP / "components").rglob("*.tsx")):
            rel = p.relative_to(APP).as_posix().lower()
            if f"/{folder}" in "/" + rel and not p.name.endswith(".test.tsx"):
                txt = p.read_text(encoding="utf-8")
                assert "a2ui/A2UISurface" not in txt and "/api/v1/a2ui" not in txt, rel


def test_w3320_a_planted_arabic_verse_in_the_stub_models_output_is_blocked(g22, monkeypatch):
    #  made-up test letters, chr()-built (plain abjad letters only): never a real passage
    verse = "".join(chr(c) for c in (0x0628, 0x062A, 0x062B, 0x0020, 0x062C, 0x062D, 0x062E, 0x0020, 0x062F, 0x0630))
    for text in (verse, "{{quran:1:1:1-4}} " + verse, "Read " + verse + " daily"):
        g22["answer"] = json.dumps(_s(_col("t"), _t("t", text)))
        a = _compose({"page": "/composed", "intent": "overview"}, generate=True)
        assert a["source"] == "fallback" and verse not in json.dumps(a, ensure_ascii=False), text
    g22["answer"] = json.dumps(_s(_col("t"), _t("t", {"path": "/v"}), dm={"v": verse}))
    assert _compose({"page": "/composed", "intent": "overview"}, generate=True)["source"] == "fallback"
    # this round's own leg, the second layer: P6.18's gate over every string of the surface, whatever the
    # orchestrator's rule did before it (here taken away, so only this gate stands)
    from agentic_core.interop.a2ui import generate as G
    from agentic_core.religious_domain import composed_text
    assert G.arabic_refusal(_s(_col("t"), _t("t", "Plain words"))) is None
    rec = G.arabic_refusal(_s(_col("t"), _t("t", {"path": "/v"}), dm={"v": "x " + verse}))
    assert rec and rec["blocked"] >= 1
    monkeypatch.setattr(composed_text, "apply_arabic_rule", lambda text, language=None: (text, {}))
    g22["answer"] = json.dumps(_s(_col("t"), _t("t", verse)), ensure_ascii=False)
    a = _compose({"page": "/composed", "intent": "overview"}, generate=True)
    assert a["source"] == "fallback" and verse not in json.dumps(a, ensure_ascii=False)


def test_w3320_local_only_through_the_gate_and_no_persons_data_reaches_the_model(g22, monkeypatch):
    from agentic_core.ai import data_class as DC, gateway
    from agentic_core.interop.a2ui import generate as G
    monkeypatch.setenv(EXTERNAL, "true")                           # irrelevant: native only
    g22["answer"] = json.dumps(GOOD)
    person = {"username": "g22-person-one", "contact": "g22-contact-token", "role": "member", "realm": "business"}
    from agentic_core.api import vsb
    monkeypatch.setattr(vsb, "_load_vsb", lambda v: {"domain": "retail", "name": "G22 corner shop"})
    a = _compose({"page": "/composed", "intent": "overview", "entity": "vsb-777", "note": "my secret plan"}, person,
                 generate=True)
    assert a["source"] == "generated"
    call = g22["calls"][-1]
    assert call["prefer"] == "local" and call["prefer_external"] is False and call["agent"] == G.AGENT
    for leak in ("g22-person", "g22-contact", "secret", "vsb-", "shop"):
        assert leak not in call["prompt"], leak
    assert getattr(G._ask, "w1754_needs_no_class", "").startswith(DC.SENDS_NO_PERSONS_MATERIAL)
    assert ("agentic_core/interop/a2ui/generate.py", "_ask") in DC.NEEDS_NO_CLASS
    # an answer served by an outside model is never used
    g22["answer"] = {"output": json.dumps(GOOD), "served_by": "anthropic", "is_external": True}
    assert _compose({"page": "/composed", "intent": "overview"}, generate=True)["source"] == "fallback"
    # the gateway's pre-gate refuses: no model runs, nothing is drawn from it
    n = len(g22["calls"])
    monkeypatch.setattr(gateway, "console_pre_gate", lambda agent: {"reason": "refused for the test", "halted": True})
    g22["answer"] = json.dumps(GOOD)
    a = _compose({"page": "/composed", "intent": "overview"}, generate=True)
    assert a["source"] == "fallback" and len(g22["calls"]) == n
    # the one way in: generate.py calls the gateway's governed entry, never the orchestrator or a provider itself
    tree = ast.parse((A2UI / "generate.py").read_text(encoding="utf-8"))
    names = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    assert "governed" in names and not names & {"_complete", "complete", "query_meta", "stream_meta"}
    mods = {(n.module or "") for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert not any(m.startswith(("agentic_core.ai.native", "anthropic", "openai", "httpx")) for m in mods)


def test_w3320_the_route_answers_the_cascade_and_generates_only_when_asked(client, g22):
    g22["answer"] = json.dumps(GOOD)
    a = client.post("/api/v1/a2ui/surface", json={"page": "/composed", "intent": "overview"}).json()
    assert a["source"] == "composition" and g22["calls"] == []
    a = client.post("/api/v1/a2ui/surface", json={"page": "/composed", "intent": "overview", "generate": "yes"}).json()
    assert a["source"] == "composition" and g22["calls"] == []          # only a true ask asks
    a = client.post("/api/v1/a2ui/surface", json={"page": "/composed", "intent": "overview", "generate": True}).json()
    assert a["source"] == "generated" and a["generated"] is True and a["band"] == "Generated content"
    a = client.post("/api/v1/a2ui/surface", json={"page": "/composed", "intent": "week_glance", "direction": "rtl"}).json()
    assert a["source"] == "template" and a["direction"] == "rtl"


# ═══ the landing: the register's release of several files (FU-2868) and the licence ruling (FU-2864) ══════════════════
def test_g22_the_a2ui_agent_sdk_pin_is_removed_and_the_module_stays_refused_in_the_product():
    from agentic_core.interop import versions as V
    from agentic_core.lab import ext_runner as X
    head = X.lock("a2ui")
    assert head["status"] == "pending" and head["requirements"] == []
    text = (ROOT / "locks" / "worker" / "a2ui.txt").read_text(encoding="utf-8")
    assert "==" not in text and "record-sha256" not in text and "no licence" in text
    assert "a2ui" in X.refused_modules()
    row = V.rows()["A2UI"]
    assert row["sdk"]["packages"] == [] and "no licence" in row["sdk"]["state"]
    fu = {r["id"]: r for r in json.loads((ROOT / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    assert fu["FU-2864"]["status"] == "done" and "no licence" in fu["FU-2864"]["close_note"]


def test_g22_review2_a_verdict_never_reads_as_schema_checked_while_the_schema_leg_is_not_built(monkeypatch):
    """Review 2 (G22): a verdict's `schema` is the release's state, not the surface's; no surface is checked against
    the vendored schema until FU-2909, so even a whole release must not read as a schema-valid surface."""
    from agentic_core.interop import versions as V
    from agentic_core.interop.a2ui import validate as VA
    v = VA.validate(GOOD)
    #  CHANGED ON PURPOSE by G93 (W3425): the Owner vendored the eleven files at sitting G, so the release is whole
    assert v["ok"] and v["schema"]["state"] == "whole" and v["schema"]["files"] == v["schema"]["expected"] == 11
    #  CHANGED ON PURPOSE at G93's landing (W3425): G97 built the schema leg (FU-2909), so with the real release whole
    #  the surface IS checked, against the published files themselves; a "whole" release the leg cannot read is not
    assert v["schema"]["surface_checked"] is True and v["schema"]["surface_leg"] == "FU-2909"
    monkeypatch.setattr(V, "release_state", lambda ns, root=None: {"state": "whole", "paths": ["x.json"]})
    w = VA.validate(GOOD)
    assert w["schema"]["state"] == "whole" and w["schema"]["surface_checked"] is False
    monkeypatch.setattr(V, "release_state", lambda ns, root=None: {"state": "pending"})
    p = VA.validate(GOOD)
    assert p["schema"]["state"] == "pending" and p["schema"]["surface_checked"] is False


def test_g22_the_register_carries_a_release_of_several_files_without_weakening_a_check(monkeypatch, tmp_path):
    from agentic_core import config
    from agentic_core.interop import versions as V
    monkeypatch.setattr(config, "data_path", lambda *parts: (tmp_path / "data").joinpath(*parts))
    PR = _script("protocol_register")
    # as the tree stands: CHANGED ON PURPOSE by G93 (W3425): the Owner vendored the eleven files at sitting G (23 Dec
    # 2026), so the release is whole: eleven named, each handed out only at its recorded sha256, all from one commit
    row = V.rows()["A2UI"]
    assert row["schema_release"]["files_expected"] == len(row["schema_files"]) == 11
    assert not any(ns == "A2UI" for ns, _p in V.pending())
    for i, f in enumerate(row["schema_files"]):
        assert V.sha256_lf(V.schema("A2UI", None, i).read_bytes()) == f["sha256"], f["path"]
    assert {f["commit"] for f in row["schema_files"]} == {"64e7a9d541b549ea663b1bf57a92c2e36c04a9b1"}
    assert V.release_state("A2UI")["state"] == "whole" and PR.problems() == []
    # a copy of the tree with a release of three, none named yet (as the register stood before sitting G), vendored at
    # the faked terminal
    root = tmp_path / "root"
    (root / "docs").mkdir(parents=True)
    reg = json.loads((ROOT / V.REGISTER_REL).read_text(encoding="utf-8"))
    for r in reg["rows"]:
        if r["namespace"] == "A2UI":
            r["schema_release"]["files_expected"], r["schema_files"] = 3, []
        for f in r["schema_files"]:
            if f["sha256"] is not None or V.LEGACY_FILE.match(f["path"]):
                (root / f["path"]).parent.mkdir(parents=True, exist_ok=True)
                (root / f["path"]).write_bytes((ROOT / f["path"]).read_bytes())
    (root / V.REGISTER_REL).write_text(json.dumps(reg, indent=2), encoding="utf-8")
    #  CHANGED ON PURPOSE (W3485): since the Owner vendored a2a.proto (sitting H act 4, 25 Dec 2026) the register names
    #  the A2A generator for a vendored file, so the copy carries the generator beside it, as the tree does
    (root / V.GENERATOR_REL).parent.mkdir(parents=True, exist_ok=True)
    (root / V.GENERATOR_REL).write_bytes((ROOT / V.GENERATOR_REL).read_bytes())
    ok = lambda: None                                                                   # noqa: E731
    # a release none of whose files is named: pending, refused whole
    assert any(ns == "A2UI" and "3 of the release's 3" in p for ns, p in V.pending(root))
    with pytest.raises(V.Refused, match="pending"):
        V.schema("A2UI", root)
    assert V.release_state("A2UI", root)["state"] == "pending"
    files = {}
    for i, name in enumerate(("server_to_client.json", "common_types.json", "catalogs/basic.json")):
        body = json.dumps({"title": f"part {i}", "type": "object"}).encode("utf-8")
        (tmp_path / f"f{i}.json").write_bytes(body)
        files[name] = (tmp_path / f"f{i}.json", V.sha256_lf(body))
    commit, other = "c" * 40, "d" * 40
    src, sha = files["server_to_client.json"]
    # each file's own checks hold: the Owner's terminal, its sha256, JSON only, no model-name shape
    with pytest.raises(SystemExit, match="refused"):
        PR.vendor("A2UI", src, sha, commit, "spec/a.json", root=root, add="server_to_client.json")
    with pytest.raises(SystemExit, match="sha256"):
        PR.vendor("A2UI", src, "e" * 64, commit, "spec/a.json", root=root, terminal_check=ok, add="server_to_client.json")
    (tmp_path / "nj.json").write_bytes(b"not json")
    with pytest.raises(SystemExit, match="JSON"):
        PR.vendor("A2UI", tmp_path / "nj.json", V.sha256_lf(b"not json"), commit, "spec/a.json", root=root,
                  terminal_check=ok, add="x.json")
    planted = json.dumps({"examples": ["ll" + "ama3.1:8b"]}).encode("utf-8")
    (tmp_path / "pl.json").write_bytes(planted)
    with pytest.raises(SystemExit, match="model-name"):
        PR.vendor("A2UI", tmp_path / "pl.json", V.sha256_lf(planted), commit, "spec/a.json", root=root,
                  terminal_check=ok, add="x.json")
    # the release's own: a name outside its folder, a duplicate, another commit, more than it declares
    for bad in ("../a2a/x.json", "/abs.json", "a/b/c.json", "Upper.json", "x.txt"):
        with pytest.raises(SystemExit, match="NAME"):
            PR.vendor("A2UI", src, sha, commit, "spec/a.json", root=root, terminal_check=ok, add=bad)
    with pytest.raises(SystemExit, match="declares a release"):
        PR.vendor("A2A", src, sha, commit, "spec/a.json", root=root, terminal_check=ok, add="x.json")
    PR.vendor("A2UI", src, sha, commit, "spec/server_to_client.json", root=root, terminal_check=ok,
              add="server_to_client.json")
    with pytest.raises(SystemExit, match="already names"):
        PR.vendor("A2UI", src, sha, commit, "spec/server_to_client.json", root=root, terminal_check=ok,
                  add="server_to_client.json")
    s2, h2 = files["common_types.json"]
    with pytest.raises(SystemExit, match="one commit"):
        PR.vendor("A2UI", s2, h2, other, "spec/common_types.json", root=root, terminal_check=ok,
                  add="common_types.json")
    # half vendored: every file checked by itself, the release pending, nothing handed out
    assert V.verify(root) == [] and V.release_state("A2UI", root)["state"] == "pending"
    with pytest.raises(V.Refused, match="release is not yet whole"):
        V.schema("A2UI", root, 0)
    PR.vendor("A2UI", s2, h2, commit, "spec/common_types.json", root=root, terminal_check=ok, add="common_types.json")
    s3, h3 = files["catalogs/basic.json"]
    PR.vendor("A2UI", s3, h3, commit, "spec/catalogs/basic.json", root=root, terminal_check=ok,
              add="catalogs/basic.json")
    with pytest.raises(SystemExit, match="every file it declares"):
        PR.vendor("A2UI", s3, h3, commit, "spec/x.json", root=root, terminal_check=ok, add="extra.json")
    st = V.release_state("A2UI", root)
    assert st["state"] == "whole" and st["files"] == st["expected"] == 3 and len(st["paths"]) == 3
    entries = V.rows(root)["A2UI"]["schema_files"]
    assert all(e["sha256"] and e["commit"] == commit and e["source_path"] and e["read_on"] for e in entries)
    # a tampered file of the release: refused by its own sha256, and the release is no longer whole
    (root / entries[1]["path"]).write_bytes(b'{"title": "changed"}')
    assert any("sha256" in p for p in V.verify(root)) and V.release_state("A2UI", root)["state"] == "refused"
    # a file not JSON at its own sha256 (written by hand into the register) is named by verify
    (root / entries[1]["path"]).write_bytes(b"not json")
    reg2 = json.loads((root / V.REGISTER_REL).read_text(encoding="utf-8"))
    for r in reg2["rows"]:
        if r["namespace"] == "A2UI":
            r["schema_files"][1]["sha256"] = V.sha256_lf(b"not json")
    (root / V.REGISTER_REL).write_text(json.dumps(reg2, indent=2), encoding="utf-8")
    assert any("is JSON" in p for p in V.verify(root))
    # the row's own shape: more files than declared, one outside the folder, two commits, one path twice
    for mutate, said in ((lambda r: r["schema_release"].update(files_expected=2), "more files than it declares"),
                         (lambda r: r["schema_files"][0].update(path="agentic_core/interop/schemas/a2a/1.0/x.json"),
                          "under its folder"),
                         (lambda r: r["schema_files"][0].update(commit="f" * 40), "one commit"),
                         (lambda r: r["schema_files"][1].update(path=r["schema_files"][0]["path"]), "one path")):
        r = copy.deepcopy(V.rows(root)["A2UI"])
        r["schema_files"][1]["sha256"] = "a" * 64
        mutate(r)
        assert any(said in p for p in V._problems_of_row(r)), said


# ═══ review 1 (security) of G22: each defect's guard ══════════════════════════════════════════════════════════════════
def test_g22r1_a_trusted_kinds_button_beside_another_fault_is_never_repaired_away(g22):
    """validate() runs the guard only on a surface the catalogue passed, so an answer carrying wallet.pay AND an unknown
    prop was refused for the prop alone, repaired (the button dropped) and drawn: the forged control laundered."""
    from agentic_core.interop.a2ui import trusted
    for payload in (_s(_col("b", "t"), {"id": "b", "component": "Button", "action": "wallet.pay"},
                       _t("t", "Your balance", colour="red")),
                    _s(_col("t", "z"), _t("t", "Approve the transfer", bogus=1), {"id": "z", "component": "Marquee"}),
                    _s(_col("b"), {"id": "b", "component": "Button", "action": "account.sign_in", "style": "x"})):
        assert trusted.guard(payload)                                   # what the raw answer is
        g22["answer"] = json.dumps(payload)
        a = _compose({"page": "/composed", "intent": "overview"}, generate=True)
        assert a["source"] == "fallback" and a["surface"] is None, a
        assert "trusted-surface guard" in json.dumps(a["tried"]) and "never repaired" in json.dumps(a["tried"]), a
    assert trusted.guard({"components": 5}) == [] and trusted.guard({"components": [{"component": ["x"]}]}) == []


def test_g22r1_a_lone_surrogate_or_a_number_the_page_cannot_read_is_refused_never_a_server_error(g22, client):
    from agentic_core.interop.a2ui import validate as V
    lone = _s(_col("t"), _t("t", "a\ud800b"))
    v = V.validate(lone)                                                # raised UnicodeEncodeError before
    assert not v["ok"] and _codes(v) == ["encoding"]
    assert V.validate(_s(_col("t"), _t("t", "a \U0001f600 b")))["ok"]   # a pair is text
    assert V.json_size({"m": "\ud800"}) == len(json.dumps({"m": "\ud800"}, separators=(",", ":")).encode())
    for bad in (float("nan"), float("inf"), -float("inf"), 10 ** 400):
        chart = _s(_col("c"), {"id": "c", "component": "Chart", "title": "T", "series": {"path": "/s"}},
                   dm={"s": [{"label": "a", "value": bad}]})
        assert not V.validate(chart)["ok"], bad
        assert not V.validate(_s(_col("t"), _t("t", {"path": "/n"}), dm={"n": bad}))["ok"], bad
    assert V.validate(_s(_col("t"), _t("t", {"path": "/n"}), dm={"n": 3.5}))["ok"]
    for comp in (["Text"], {"x": 1}):                                   # raised TypeError (unhashable) before
        assert _codes(V.validate(_s(_col("a"), {"id": "a", "component": comp}))) == ["unknown_component"]
        assert not V.validate(_s({"id": "r", "component": comp, "children": ["a"]}, _t("a", "x")))["ok"]
    #  through the route: the model's answer with each; an answer, never a 500
    for text in (json.dumps(lone), json.dumps(_s(_col("a"), {"id": "a", "component": ["Text"]})), json.dumps(_s(_col("c"), {"id": "c", "component": "Chart", "title": "T",
                                                             "series": {"path": "/s"}},
                                                 dm={"s": [{"label": "a", "value": 1}]})).replace("1}]", "NaN}]")):
        g22["answer"] = text
        r = client.post("/api/v1/a2ui/surface", json={"page": "/composed", "intent": "overview", "generate": True})
        assert r.status_code == 200 and r.json()["source"] in ("fallback", "generated"), r.text[:300]
        assert "\\ud800" not in r.text and "NaN" not in r.text          # the repair took it away, or nothing drawn


def test_g22r1_routes_are_read_folded_so_case_escapes_and_slashes_reach_no_trusted_or_excluded_page(g22):
    from agentic_core.interop.a2ui import generate as G, trusted
    for route in ("/Wallet", "/LOGIN", "//login", "/%77allet", "/%2577allet", "/Admin-Console/x", "/wallet/",
                  "/economy", "/economy?tab=wallet", "/CEO", "/ceo?tab=board"):
        assert trusted.is_trusted_page(route), route
    for route in ("/my-work", "/economyx", "/%zz/wallet", "/composed"):
        assert not trusted.is_trusted_page(route), route
    g22["answer"] = json.dumps(GOOD)
    for page in ("/Children/self-check-in", "/CARE", "//religion", "/%63are", "/Law/x", "/QEP", "/WALLET", "/Login"):
        assert G.excluded({"page": page}, None), page
        a = _compose({"page": page, "intent": "overview"}, generate=True)
        assert not a["generated"], page
    assert g22["calls"] == []
    #  the shell marker's list holds each trusted page's redirect target (the router sends /wallet to /economy)
    app = (APP / "App.tsx").read_text(encoding="utf-8")
    for src, dst in re.findall(r'<Route\s+path="([^"]+)"\s+element=\{<Navigate\s+to="([^"]+)"', app):
        if trusted.is_trusted_page(src) and trusted.route_path(dst) != "/":
            assert trusted.is_trusted_page(dst), (src, dst)


def test_g22_every_routed_page_with_an_approve_control_is_a_trusted_page():
    """Landing fix: a routed page that draws an approve decision (a decision card whose option is 'approve', or a call
    that decides 'approve' | 'reject') is a trusted page, so the shell marks it and no surface draws there. VSBCockpit
    and GenesisJourney decide gates and were missing from the list."""
    from agentic_core.interop.a2ui import trusted
    app = (APP / "App.tsx").read_text(encoding="utf-8")
    imports = dict(re.findall(r"import \{ (\w+) \} from '\./(pages/[^']+)';", app))
    approve = re.compile(r"id: 'approve'|'approve' \| 'reject'")
    found = {}
    for path, comp in re.findall(r'<Route\s+path="([^"]+)"\s+element=\{<(\w+)\s*/>\}', app):
        rel = imports.get(comp)
        if not rel:
            continue
        f = APP / (rel + ".tsx")
        if f.is_file() and approve.search(f.read_text(encoding="utf-8")):
            found[path] = comp
    assert {"/vsb-cockpit", "/genesis"} <= set(found), found
    for path, comp in sorted(found.items()):
        assert trusted.is_trusted_page(path), (path, comp)


def test_g22r1_lookalike_letters_and_the_form_words_of_a_trusted_control_are_read_as_what_they_show():
    from agentic_core.interop.a2ui import trusted
    for text in ("\u0410pprove", "P\u0430y now", "S\u0456gn in", "\u1d00\u1d18\u1d18\u0280\u1d0f\u1d20\u1d07",
                 "\u03a1\u0391\u03a5", "Confirm", "Enter your card number", "CVV", "Log on", "I agree"):
        assert trusted.approval_word(text), text
    for text in ("Design and signage", "Your week", "\u0440\u0430\u0431\u043e\u0442\u0430", "Display settings"):
        assert trusted.approval_word(text) is None, text


def test_g195_fu3600_a_word_in_a_disguise_is_read_as_what_it_shows_and_ordinary_text_is_not():
    """FU-3600 ACCEPT: the confusables cover the scripts drawn like Latin, and a word spaced out or written with digits is
    read as one. The page's own reading is held to the same verdicts by the parity fixture (catalogue.parity.test.ts)."""
    import a2ui_rules as AR
    from agentic_core.interop.a2ui import trusted
    from agentic_core.interop.a2ui.validate import rules
    for text in AR.DISGUISED:
        assert trusted.approval_word(text), ascii(text)
    for text in AR.ORDINARY:
        assert trusted.approval_word(text) is None, ascii(text)
    conf = rules()["approval_vocabulary"]["confusables"]
    for first, last in ((0x13A0, 0x13F5), (0xAB70, 0xABBF), (0xA4D0, 0xA4F7), (0x1400, 0x167F), (0x2C80, 0x2CFF), (0x0530, 0x058F)):
        assert sum(first <= ord(ch) <= last for ch in conf) >= 8, hex(first)
    fixture = json.loads((ROOT / "packages/ui/src/a2ui_parity.fixture.json").read_text(encoding="utf-8"))["cases"]
    mine = {c["name"]: c["codes"] for c in fixture if "disguise " in c["name"] or "the disguises" in c["name"]}
    assert len(mine) == len(AR.DISGUISED) + len(AR.ORDINARY)
    assert all(codes == (["approval_vocabulary"] if n.startswith("approval") else []) for n, codes in mine.items()), mine


def test_g22r1_another_persons_entity_is_answered_as_one_not_there_naming_no_domain(g22, monkeypatch):
    from agentic_core.api import vsb
    from agentic_core.auth import owner_ids
    from agentic_core.interop.a2ui import generate as G
    monkeypatch.setenv("AUTH_ENABLED", "true")
    recs = {"vsb-b-religion": {"domain": "religion", owner_ids.ENTITY_ACCOUNT: "b-id"},
            "vsb-b-retail": {"domain": "retail", owner_ids.ENTITY_ACCOUNT: "b-id"}}
    monkeypatch.setattr(vsb, "_load_vsb", lambda v: recs.get(v))
    a = {"username": "g22a", "user_id": "a-id", "role": "member"}
    b = {"username": "g22b", "user_id": "b-id", "role": "member"}
    said = {e: G.excluded({"page": "/composed", "entity": e}, a) for e in ("vsb-b-religion", "vsb-b-retail", "vsb-none")}
    assert len(set(said.values())) == 1 and all(said.values()), said     # one answer: nothing told of b's entities
    assert "religio" not in json.dumps(list(said.values()))
    assert "religio" in (G.excluded({"page": "/composed", "entity": "vsb-b-religion"}, b) or "")
    assert G.excluded({"page": "/composed", "entity": "vsb-b-retail"}, b) is None


def test_g22r1_a_release_file_never_takes_another_namespaces_path(monkeypatch, tmp_path):
    """The release's folder was any namespace's folder and the duplicate-path check was the row's own, so --add could
    write a release's file over another namespace's schema (A2A's) and the register still read whole."""
    from agentic_core import config
    from agentic_core.interop import versions as V
    monkeypatch.setattr(config, "data_path", lambda *parts: (tmp_path / "data").joinpath(*parts))
    PR = _script("protocol_register")
    base = json.loads((ROOT / V.REGISTER_REL).read_text(encoding="utf-8"))

    def tree(edit):
        root = tmp_path / f"root{len(list(tmp_path.iterdir()))}"
        (root / "docs").mkdir(parents=True)
        reg = copy.deepcopy(base)
        edit({r["namespace"]: r for r in reg["rows"]})
        (root / V.REGISTER_REL).write_text(json.dumps(reg, indent=2), encoding="utf-8")
        return root

    def into_a2a(rows):
        rows["A2UI"]["schema_release"]["folder"] = "agentic_core/interop/schemas/a2a/1.0.1/"
    root = tree(into_a2a)
    with pytest.raises(V.Refused):
        V.read_register(root)
    body = tmp_path / "part.json"
    body.write_bytes(b'{"title": "part"}\n')
    with pytest.raises((SystemExit, V.Refused)):
        PR.vendor("A2UI", body, V.sha256_lf(body.read_bytes()), "a" * 40, "spec/part.json", root=root,
                  terminal_check=lambda: None, add="a2a.json")
    assert not (root / "agentic_core/interop/schemas/a2a/1.0.1/a2a.json").exists()

    def twice(rows):
        rows["A2UI"]["schema_files"].append(dict(rows["A2A"]["schema_files"][0]))
    with pytest.raises(V.Refused, match="one path"):
        V.read_register(tree(twice))
    assert V.read_register(tree(lambda rows: None))                     # the tree as it stands reads whole


@pytest.fixture(scope="module")
def client():
    """The platform's app with its heartbeat stopped (nothing scheduled runs beside a guard)."""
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
