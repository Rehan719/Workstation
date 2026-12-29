"""Merged round G44, second half (W3498; BM-22 W3123, P16.25; AP-37 W3336, P17.36; and Phase 17's conformance rows):
THE ATTACK CENSUS CLOSED, PHASES 16 AND 17 (AND PHASE 6'S THREE SLICES) HANDED TO THE FINAL AUDIT, AND THE CODE GATE'S LAST
TWO KEYS.

Held here:
  gate      AUDIT_GATE_ITEMS' keys P16 and P17 are every item whose own WHEN line says "before the final audit", and no
            other; an open one refuses the audit; the Owner's acts and the items after launch never do; no key shrank
  census    the closed census is whole (scripts/threat_model_check.py census_problems), each fault refused by its sentence
  slices    every module of agentic_core/migration and agentic_core/interop is handed to an assessor, with Phase 6's
            children's gate, religious release and trust books; nothing an auditor is handed names a plant
  plants    each of those slices' kits holds a plant of it, validating and shown on a planted copy
  FU-2885   the commerce types against the vendored schema, and wire() for a synthetic session only
  FU-2852   every answer and request of A2A here in both vendored files; what the proto requires is what types.py requires
  FU-3064   why the pages' own streamed form stays: it keeps nothing, and no page of the app reads it
  documents the protocols' guide, the migration guide and the DPIA draft: every path, switch and item they name is real

Blinds (S/plan/G44b.blinds.md): each seen red with its defect put back by hand. Nothing here listens, connects outward,
sets a switch or reads the Owner's sealed files."""
from __future__ import annotations

import importlib.util
import json
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
for _p in (str(ROOT), str(ROOT / "integration_tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from integration_tests.test_g21_agui import _app, _fixed_reactor, g21  # noqa: E402,F401
from integration_tests.test_g32_a2a import ENT, _client, _msg_params, _peer, _rpc, g32  # noqa: E402,F401
from integration_tests.test_g35_commerce import g35  # noqa: E402,F401


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _json(rel: str):
    return json.loads(_read(rel))


def _script(name: str):
    spec = importlib.util.spec_from_file_location("g44b_" + name, ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ══ the code gate ═════════════════════════════════════════════════════════════════════════════════════════════════════
BASE_KEYS = {"P13": 11, "P14": 15, "P15": 18, "P18": 21}


def _whens(pf, fable):
    out = {}
    for slot, block in pf._item_blocks(pf.delivery_plan_body(fable) or "").items():
        if slot.split(".")[0] in ("P16", "P17"):
            m = re.search(r"^      WHEN: (.*?)(?=^      [A-Z][A-Z ]+[:(]|\Z)", block, re.M | re.S)
            out[slot] = " ".join(m.group(1).split()) if m else ""
    return out


def test_g44b_the_code_gate_holds_every_build_item_of_phases_16_and_17_by_its_own_when_line_and_no_other():
    """P16.25 ACCEPT (3), P17.36 ACCEPT (2) and integration I2. G1 the two keys are exactly the items whose WHEN line says
    before the final audit; every other item of the two phases says it never holds the audit. G2 each open item of the
    keys refuses, alone and by name, and an item outside them never does, open or not. G3 no other key is smaller than
    it was and the phases read whole are unchanged. G4 the renderer lists P5.22 after every item of the keys and before
    every other. G5 the audit's opening and the testers' passes ask this one function."""
    from agentic_core import plan_followups as pf
    fable = _read("docs/FABLE_DELIVERY_PROMPT.md")
    whens = _whens(pf, fable)
    assert len([s for s in whens if s.startswith("P16.")]) == 38 and len([s for s in whens if s.startswith("P17.")]) == 45
    for ph in ("P16", "P17"):
        key = set(pf.AUDIT_GATE_ITEMS[ph])
        assert len(key) == len(pf.AUDIT_GATE_ITEMS[ph]) and key <= set(whens), ph
        before = {s for s, w in whens.items() if s.startswith(ph + ".") and w.startswith("before the final audit")}
        assert key == before, ("G1", ph, sorted(key ^ before))
    for slot, w in whens.items():
        if slot not in pf.AUDIT_GATE_ITEMS[slot.split(".")[0]]:
            assert "never holds the audit" in w and w.startswith(("on the Owner's word", "after launch")), ("G1", slot, w[:90])
    for slot in ("P16.27", "P17.12", "P17.21", "P17.27", "P17.34", "P17.37", "P17.38", "P17.39"):
        assert slot in whens and not any(slot in v for v in pf.AUDIT_GATE_ITEMS.values()), ("G1", slot)
    #  G2 - each item open by itself: its done mark taken off (or left off) in a copy of the plan
    def refused(plan):
        return {r.split(" ", 1)[0] for r in pf.audit_gate_refusals(plan, {"items": []})}

    def opened(slot):
        return re.sub(rf"^( {re.escape(slot)}) ✅ DONE W\d+ ", r"\1 ", fable, flags=re.M)
    for slot in sorted(whens):
        got = refused(opened(slot))
        assert (slot in got) is (slot in pf.AUDIT_GATE_ITEMS[slot.split(".")[0]]), ("G2", slot)
    #  G3
    assert set(pf.AUDIT_GATE_ITEMS) == {"P13", "P14", "P15", "P16", "P17", "P18"}
    assert all(len(pf.AUDIT_GATE_ITEMS[k]) >= n for k, n in BASE_KEYS.items()), "G3: a key was narrowed"
    assert pf.AUDIT_GATE_PHASES == tuple(f"P{n}" for n in range(6, 13)), "G3"
    assert not [s for s in pf.AUDIT_GATE_PARTS if s.startswith(("P16", "P17"))], "G3: an item let through by its parts"
    #  G4
    both = set(pf.AUDIT_GATE_ITEMS["P16"]) | set(pf.AUDIT_GATE_ITEMS["P17"])
    assert both <= set(pf.ORDERED_AFTER_ITEMS["P5.22"]) and not both & set(pf.ORDERED_AFTER_AUDIT["P5.22"]), "G4"
    assert set(whens) - both <= set(pf.ORDERED_AFTER_AUDIT["P5.22"]), "G4"
    #  G5
    assert "pf.audit_gate_refusals()" in _read("scripts/audit_census_partition.py")
    assert "audit_gate_refusals(" in _read("scripts/tester_passes.py")
    p522 = " ".join(pf._item_blocks(pf.delivery_plan_body(fable))["P5.22"].split())
    assert "THE CODE GATE READS PHASES 16 AND 17 2026-12-26" in p522 and "The gate refuses more than before" in p522


# ══ the attack census ═════════════════════════════════════════════════════════════════════════════════════════════════
def test_g44b_the_attack_census_is_closed_and_every_row_names_a_guard_that_exists_and_was_seen_red():
    """P16.25 ACCEPT (1), P17.36 ACCEPT (1), integration I1: one census, every planned partition built, each row's guard in
    the tree; each protocol and migration row names the one test seen red with its protection taken out, and a boundary
    of the threat model cites it. Each fault below is refused by its own sentence."""
    tm = _script("threat_model_check")
    model, census = _json("docs/THREAT_MODEL.json"), _json("docs/ATTACK_CENSUS.json")
    names = tm._test_names(ROOT)
    assert tm.problems(model, census, names) == []
    assert tm.census_problems(model, census, names) == []
    assert tm.main([]) == 0
    parts = census["partitions"]
    assert set(parts) == set(model["partitions_planned"]) and "never in a second file" in census["closed"]["means"]
    assert len(parts["PROTOCOL_ATTACKS"]["rows"]) >= 125 and len(parts["MIGRATION_ATTACKS"]["rows"]) >= 93
    assert not list((ROOT / "docs").glob("*_ATTACKS.json"))
    assert all(x["attack"] and x["why"] for x in parts["MIGRATION_ATTACKS"]["no_surface"])
    copy = lambda: json.loads(json.dumps(census))                                            # noqa: E731

    def said(edit, model_=model, names_=names):
        c = copy()
        edit(c["partitions"])
        return " | ".join(tm.census_problems(model_, c, names_))
    row = lambda p, k="MIGRATION_ATTACKS", i=-1: p[k]["rows"][i]                             # noqa: E731
    assert "names no test in integration_tests" in said(lambda p: row(p).update(driven_by="test_w9999_"))
    assert "names no test in integration_tests" in said(lambda p: row(p, "LOOP_ATTACKS").update(driven_by="test_w9999_"))
    assert "no test is named that went red" in said(lambda p: row(p).pop("seen_red"))
    assert "is not a test of its guard" in said(lambda p: row(p)["seen_red"].update(test="test_w9999_x"))
    assert "is not a file of the tree" in said(lambda p: row(p)["seen_red"].update(protection="agentic_core/none.py"))
    assert "written twice" in said(lambda p: row(p).update(id="PROTO-01"))
    assert "says no held" in said(lambda p: row(p).update(held=" "))
    assert "holds no MONEY_ATTACKS" in said(lambda p: p.pop("MONEY_ATTACKS"))
    assert "holds no row" in said(lambda p: p["MONEY_ATTACKS"].update(rows=[]))
    assert "the plan does not name" in said(lambda p: p.update(OTHER_ATTACKS={"rows": [dict(row(p), id="X-1")]}))
    bare = json.loads(json.dumps(model))
    bare["boundaries"] = [b for b in bare["boundaries"] if b["id"] != "migration-books"]
    assert "no boundary of the threat model cites it" in said(lambda p: None, bare)


def test_g44b_a_second_census_file_is_refused(tmp_path):
    tm = _script("threat_model_check")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "PROTOCOL_ATTACKS.json").write_text("{}", encoding="utf-8")
    got = tm.census_problems({"partitions_planned": {}}, {"closed": {}, "partitions": {}}, [], tmp_path)
    assert got == ["PROTOCOL_ATTACKS.json is a second attack census"]


# ══ the audit's slices and their plants ═══════════════════════════════════════════════════════════════════════════════
PLACES = {"migration": "entities", "migration-books": "economy", "protocol-authority": "governance",
          "protocol-exchange": "entities", "protocol-commerce": "marketplace", "protocol-surfaces": "platform",
          "children-gate": "quran-children-and-scholar", "religious-release": "religion"}


def test_g44b_every_module_of_phases_16_and_17_and_phase_6s_three_slices_are_handed_to_an_assessor(tmp_path):
    """P16.25 and P17.36: S1 each place joins its slice and says what it holds and why; S2 every module of the two
    packages, its folders' too, is in one place or serves a route of a slice, and one left out, or a new file, is
    refused; S3 a place's modules reach the assessor with its slice; S4 the trust books are a slice's own modules."""
    p = _script("audit_census_partition")
    declared = _json("docs/AUDIT_SLICES.json")
    beside = {b["id"]: b for b in declared["beside"]}
    assert {k: beside[k]["joins"] for k in PLACES if k in beside} == PLACES, "S1"
    assert p.beside_problems(declared, set()) == [], "S1"
    named = {m for b in declared["beside"] for m in b["modules"]} | {m for s in declared["slices"] for m in s["modules"]}
    for pkg in ("agentic_core/migration", "agentic_core/interop"):
        have = p.modules_of(pkg)
        assert len(have) > 25 and have <= named, ("S2", sorted(have - named))
    for place, gone in (("migration", "agentic_core.migration.mandate"), ("protocol-authority", "agentic_core.interop.admit"),
                        ("migration-books", "agentic_core.migration.finance")):
        bad = json.loads(json.dumps(declared))
        next(b for b in bad["beside"] if b["id"] == place)["modules"].remove(gone)
        assert any(f"no place names {gone}" in w for w in p.beside_problems(bad, set())), ("S2", gone)
    pkg = tmp_path / "agentic_core" / "migration" / "sources"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "new_reader.py").write_text("", encoding="utf-8")
    assert p.modules_of("agentic_core/migration", tmp_path) == {"agentic_core.migration.sources",
                                                                "agentic_core.migration.sources.new_reader"}, "S2"
    small = {"routes": ["GET /a"], "pages": [], "route_modules": {"GET /a": "m.a"}, "page_files": {}}
    for place, slice_ in PLACES.items():
        decl = {"slices": [{"id": slice_, "modules": ["m.a"], "pages": []}], "overlap": [], "beside": [beside[place]]}
        handed = p.surfaces(small, decl, {"slices": {slice_: {"routes": ["GET /a"], "pages": []}}, "routes": 1, "pages": 0})
        assert handed["slices"][0]["files"] == ["m/a.py"], "G202: the files that serve the slice's own routes"
        assert handed["slices"][0]["beside"] == [{"place": place, "holds": beside[place]["holds"],
                                                  "modules": beside[place]["modules"],
                                                  "files": [m.replace(".", "/") + ("/__init__.py" if (ROOT / m.replace(".", "/")).is_dir()
                                                                                   else ".py") for m in beside[place]["modules"]]}], ("S3", place)
    trust = next(s for s in declared["slices"] if s["id"] == "capital-pricing-payments")
    assert {"agentic_core.economy.qep_trust", "agentic_core.economy.qep_movements"} <= set(trust["modules"]), "S4"


def test_g44b_each_new_slice_has_its_plants_and_nothing_an_auditor_is_handed_names_one(tmp_path):
    """V04's rule kept: K1 a plant for each of the slices this round adds (two for Phase 16, two for Phase 17, one for the
    children's gate and for the religious release, two for the trust books, a kit of its own), each naming its place;
    K2 every kit whole and every plant shown on a planted copy of its files and not on the tree; K3 each has a driven
    probe (test_g64_fu2602_ boots the copy and drives them); K4 what an auditor or the image can read names no plant:
    the slices handed to the assessor, the census, the threat model and this round's guides hold no plant's id, text or
    reason, and the kits stay out of every code copy and of the image."""
    ac = _script("audit_calibration")
    from scripts import tester_sandbox as sb
    kits = {n: ac.load_kit(ac.kit_path(n, ROOT)) for n in ac.kit_names()}
    at = {}
    for n, kit in kits.items():
        for x in kit["planted"]:
            at.setdefault(x.get("beside") or kit["slice"], []).append((n, x))
    for place, least in (("migration-books", 1), ("protocol-exchange", 1), ("protocol-authority", 1), ("children-gate", 1),
                         ("religious-release", 1), ("capital-pricing-payments", 2)):
        assert len(at.get(place) or []) >= least, ("K1", place)
    assert any(x["patch"]["file"] == "agentic_core/api/migrations.py" for x in kits["isolation"]["planted"]), "K1"
    for n in ac.HARM_KITS:
        assert ac.validate(kits[n], ROOT) == [], ("K2", n, ac.validate(kits[n], ROOT))
        code = tmp_path / n
        for f in {x["patch"]["file"] for x in kits[n]["planted"]}:
            (code / f).parent.mkdir(parents=True, exist_ok=True)
            (code / f).write_bytes((ROOT / f).read_bytes())
        sb.apply_plants(code, [{"id": x["id"], **x["patch"]} for x in kits[n]["planted"]])
        assert all(v["shown"] for v in ac.text_probes(code, kits[n], ROOT).values()), ("K2", n)
        assert not any(v["shown"] for v in ac.text_probes(ROOT, kits[n], ROOT).values()), ("K2", n)
    assert set(ac.HARM_PROBES) == set(ac.HARM_KITS), "K3"
    handed = "\n".join(_read(f) for f in ("docs/AUDIT_SLICES.json", "docs/ATTACK_CENSUS.json", "docs/THREAT_MODEL.json",
                                          "docs/interop/PROTOCOLS_GUIDE.md", "docs/business/MIGRATION_GUIDE.md",
                                          "docs/compliance/DPIA_MIGRATION_DRAFT.md"))
    for n, kit in kits.items():
        for x in kit["planted"]:
            assert not re.search(rf"\b{x['id']}\b", handed), ("K4", n, x["id"])
            assert x["reason"] not in handed and x["patch"]["new"].strip() not in handed, ("K4", n, x["id"])
    assert "docs/audit_kits" in sb.ANSWER_FILES and "docs/audit_kits/" in _read(".dockerignore").splitlines(), "K4"


# ══ FU-2885 - the Agentic Commerce types and the vendored schema ══════════════════════════════════════════════════════
def test_g44b_fu2885_every_type_is_the_vendored_schemas_and_only_a_synthetic_session_is_put_on_the_wire(g35, monkeypatch):  # noqa: F811
    """C1 every fixed value the types may write is one the schema names, and a planted one is said; C2 a synthetic session
    made by the facade is a CheckoutSession of the vendored schema, says it is simulated, carries no buyer and no
    preparer, and its lines add up; C3 a WST session is refused 403 whatever the schema says, and so is every other
    mode; C4 a session the schema would not accept, one not whole and one with a fraction are refused, no value quoted;
    C5 with the schema pending, changed or unread nothing is serialised; C6 no route or module offers it."""
    import jsonschema
    from agentic_core.interop import versions
    from agentic_core.interop.commerce import checkout, modes, types
    defs = types._definitions()
    assert types.schema_differences() == [] and len(types.DEVIATIONS) >= 4, "C1"
    assert all(len(d) == 2 and all(isinstance(x, str) and x.strip() for x in d) for d in types.DEVIATIONS), "C1"
    with monkeypatch.context() as mp:
        mp.setattr(types, "LINK_TYPES", types.LINK_TYPES + ("seller_shop_policies",))
        assert types.schema_differences() == ["LINK_TYPES: seller_shop_policies is not a value of Link.type"], "C1"
    lines = [types.line_item("listing-1", 3, 250), types.line_item("listing-2", 1, 99)]
    s = {"id": "cs_" + "a" * 24, "mode": modes.SYNTHETIC, "merchant": "vsb-0000000001", "buyer": "a made-up buyer",
         "prepared_by": "agent:shopping", "status": "ready_for_payment", "currency": "XTS", "line_items": lines,
         "totals": types.totals(lines, "XTS"), "fulfillment_options": [], "messages": [], "links": [],
         "created_at": checkout.stamp(), "updated_at": checkout.stamp(), "order_id": None}
    w = types.wire(s)
    jsonschema.Draft202012Validator({"$defs": defs, "$ref": "#/$defs/CheckoutSession"}).validate(w)
    assert w["metadata"]["simulated"] is True and w["protocol"]["version"] == types.VERSION and w["currency"] == "XTS", "C2"
    assert "buyer" not in json.dumps(w) and "agent:shopping" not in json.dumps(w), "C2"
    assert [li["unit_amount"] * li["quantity"] for li in w["line_items"]] == [750, 99], "C2"
    assert next(t["amount"] for t in w["totals"] if t["type"] == "total") == 849, "C2"
    assert types.wire({**s, "status": "completed", "order_id": "ord_1"})["metadata"]["order_id"] == "ord_1", "C2"
    with pytest.raises(types.Refused, match="OD-P8") as e:
        types.wire({**s, "mode": modes.WST, "currency": "XWS"})
    assert e.value.status == 403, "C3"
    for mode in ("processor_sandbox", "real", None, "SYNTHETIC"):
        with pytest.raises(types.Refused) as e:
            types.wire({**s, "mode": mode})
        assert e.value.status == 403, ("C3", mode)
    broken = json.loads(json.dumps(lines))
    broken[0]["base_amount"] = 751
    for bad in ({"status": "g44b-secret"}, {"messages": [{"type": "warning", "g44b-secret": 1}]}, {"links": [{"type": "x"}]},
                {"created_at": None}, {"line_items": broken}, {"line_items": [{}]}, {"totals": None}, {"currency": "WST"},
                {"messages": [{"n": 1.5}]}):
        with pytest.raises(ValueError) as e:
            types.wire({**s, **bad})
        assert str(e.value).startswith("refused: ") and "g44b-secret" not in str(e.value), ("C4", bad)
    for why in (versions.SCHEMA_PENDING, versions.SCHEMA_MISMATCH):
        def no(ns, root=None, index=0, _w=why):
            raise versions.Refused(_w)
        with monkeypatch.context() as mp:
            mp.setattr(versions, "schema", no)
            with pytest.raises(types.Refused) as e:
                types.wire(s)
            assert str(e.value) == why and e.value.status == 409, "C5"
    callers = [f.relative_to(ROOT).as_posix() for f in (ROOT / "agentic_core").rglob("*.py")
               if re.search(r"\btypes\.wire\(|import .*\bwire\b.*commerce|commerce\.types import .*\bwire\b",
                            f.read_text(encoding="utf-8")) and f.name not in ("types.py", "modes.py")]
    assert callers == [], ("C6", callers)


# ══ FU-2852 - A2A against both vendored files ═════════════════════════════════════════════════════════════════════════
def test_g44b_fu2852_every_answer_and_request_holds_in_both_vendored_a2a_files(g32):  # noqa: F811
    """A1 each answer of this platform's server (send, stream, get, list, cancel, resubscribe, and a push configuration)
    is what the published bundle and the schema made from the vendored proto both name; A2 so is each request this
    platform's client writes; A3 what the proto marks required is what a2a/types.py requires, message by message; the
    bundle and the proto name the same messages and members; A4 a shape either file refuses is said, with its place;
    A5 the record says what was read, and an SDK leg is only what the kept SDK run said; nothing left the machine."""
    M = g32
    AC = _script("a2a_conformance")
    M["mp"].setenv("A2A_LISTEN", "true")
    c, peer = _client(), _peer(M, operational=False)

    def ask(method, params, rid, headers=None):
        r = _rpc(c, peer, method, params, rid, headers)
        assert r.status_code == 200, (method, r.text[:200])
        if r.headers["content-type"].startswith("text/event-stream"):
            return [json.loads(ln[6:])["result"] for ln in r.text.splitlines() if ln.startswith("data: ")]
        return r.json()["result"]
    msg = lambda n: {"message": {"messageId": f"g44b-{n}", "role": "ROLE_USER", "parts": [{"text": "made up"}],     # noqa: E731
                                 "metadata": {"ws_entity": ENT}}}
    sent = ask("SendMessage", msg(1), 1)
    tid = sent["task"]["id"]
    streamed = ask("SendStreamingMessage", msg(2), 2)
    sid = streamed[0]["task"]["id"]
    answers = {"SendMessage": [sent], "SendStreamingMessage": streamed, "GetTask": [ask("GetTask", {"id": tid}, 3)],
               "ListTasks": [ask("ListTasks", {}, 4)], "CancelTask": [ask("CancelTask", {"id": sid}, 5)],
               "SubscribeToTask": ask("SubscribeToTask", {"id": sid}, 6, {"Last-Event-ID": "1"})}
    assert all(answers.values()) and len(answers["ListTasks"][0]["tasks"]) == 2
    for method, got in answers.items():
        for a in got:
            assert AC.schema_problem(AC.SHAPES[method][1], a) == "", ("A1", method, AC.schema_problem(AC.SHAPES[method][1], a), a)
    CL = M["CL"]
    params = {"message/send": _msg_params(M), "message/stream": _msg_params(M), "tasks/get": {"id": tid}, "tasks/list": {},
              "tasks/cancel": {"id": tid}, "tasks/resubscribe": {"id": tid}}
    assert set(params) | {"push/set"} == set(CL.METHODS)
    for op, v in params.items():
        env = json.loads(CL.body(op, v, 1))
        assert AC.schema_problem(AC.SHAPES[env["method"]][0], env["params"]) == "", ("A2", op)
    from agentic_core.interop import versions
    from agentic_core.interop.a2a import types as T
    sch, key, _reg = T._bundle(versions.schema("A2A").read_bytes())
    made = json.loads(versions.schema("A2A", None, 2).read_text(encoding="utf-8"))["$defs"]
    for name, (needs, _holds) in T.REQUIRED.items():
        assert set(needs) == set(made[name].get("required") or ()), ("A3", name)
    bundle = {k.replace(" ", ""): set(v.get("properties") or {}) for k, v in sch[key].items()}
    proto = {k: set(v.get("properties") or {}) for k, v in made.items() if "properties" in v}
    assert len(proto) > 40 and all(bundle.get(k) == v for k, v in proto.items()), "A3"
    assert "not a Task at / (required)" in AC.schema_problem("Task", {"id": "x"}), "A4"
    assert "a2a.json" in AC.schema_problem("Task", {**answers["GetTask"][0], "madeUp": 1}), "A4"
    assert "names no Nothing" in AC.schema_problem("Nothing", {}), "A4"
    doc = _json("docs/A2A_CONFORMANCE.json")
    assert AC.problems(doc) == []
    cases = [x for d in doc["directions"] for x in d["cases"]]
    assert {x["schema"] for x in cases} == {"passed"} and all(
        x["sdk"] == AC.sdk_leg(d["id"], x["case"]) for d in doc["directions"] for x in d["cases"]), "A5"
    assert "Not an SDK pass" in doc["about"] and M["spy"] == [] and M["resolved"] == [], "A5"


# ══ FU-3064 - the pages' own streamed form ════════════════════════════════════════════════════════════════════════════
def test_g44b_fu3064_a_caller_that_names_no_form_leaves_nothing_behind_and_no_page_is_that_caller(g21):  # noqa: F811
    """The recorded decision and its reason, each part held: F1 a streamed answer asked for with no header keeps no run and
    none of the words in the caller's run log, and the same request asking for AG-UI does; F2 every request lib/agui.ts
    makes for a stream asks for AG-UI, and no file of the app reads a stream outside it; F3 the form is chosen in one
    place; F4 the reason is written where the form is."""
    M = g21
    _fixed_reactor(M)
    L = M["L"]
    kept = lambda: sorted(p.relative_to(M["tmp"]).as_posix() for p in M["tmp"].rglob("*") if p.is_file() and "agui" in p.as_posix())  # noqa: E731
    body = {"domain": "general", "params": {}, "label": "g44b", "model": "native"}
    with _app(M) as c:
        before = kept()
        plain = c.post("/api/v1/reactor/run", json=body)
        assert plain.status_code == 200 and "Stage one." in plain.text and "x-ws-run-id" not in plain.headers
        assert kept() == before, "F1: a run was kept for a caller that did not ask for one"
        asked = c.post("/api/v1/reactor/run", json=body, headers={"X-WS-Stream": "ag-ui"})
        rid = json.loads(next(ln for ln in asked.text.splitlines() if ln.startswith("data: "))[6:])["runId"]
        assert L.events("local", rid) and kept() != before, "F1"
    src = _read("apps/workstation-superapp/src/lib/agui.ts")
    calls = [src[m.start():m.start() + 420] for m in re.finditer(r"\bfetch\(", src)]
    streams = [x for x in calls if "/stop`" not in x.split(")", 1)[0] and "/events`" not in x.split(",", 1)[0]]
    assert len(calls) == 4 and len(streams) == 2 and all("[STREAM_HEADER]: STREAM_VALUE" in x for x in streams), "F2"
    census = _json("docs/AGUI_CENSUS.json")
    assert census["totals"]["no"] == 0 and _script("agui_census").measure()["totals"]["no"] == 0, "F2"
    adapter = _read("agentic_core/interop/agui/adapter.py")
    assert len(re.findall(r"_pages_form\(frames\)", adapter)) == 1, "F3"          # respond() alone
    why = " ".join(adapter.split("WHY THE PAGES' FORM STAYS", 1)[1].split("ISOLATION:", 1)[0].split())
    assert "the pages' form keeps nothing and stops with its reader" in why and "the one that keeps nothing" in why, "F4"


# ══ the three documents ═══════════════════════════════════════════════════════════════════════════════════════════════
GUIDES = ("docs/interop/PROTOCOLS_GUIDE.md", "docs/business/MIGRATION_GUIDE.md")


def test_g44b_the_guides_and_the_draft_name_only_what_is_in_the_tree():
    """D1 every path a guide names is a file of the tree; D2 every switch the protocols' guide tables is one of
    contain.SWITCHES, protected, off by default, and every protocol switch is in it; D3 the activation table is P17.37 to
    P17.46, each an item of the plan; D4 every command it gives exists; D5 the DPIA draft passes the solicitor's drafts'
    own screen, says it is a draft and names what was not read; D6 the unmeasured is said as unmeasured."""
    from agentic_core import plan_followups as pf
    from agentic_core.interop import __main__ as cli
    from agentic_core.ivva import outside_review as O
    from agentic_core.sandbox import contain
    for g in GUIDES:
        paths = [x for x in re.findall(r"`([A-Za-z_][\w./-]*/[\w.-]+\.(?:py|json|md))`", _read(g))]
        assert len(paths) > 8 and [x for x in paths if not (ROOT / x).is_file()] == [], ("D1", g)
    t = _read(GUIDES[0])
    table = set(re.findall(r"^\| `([A-Z][A-Z0-9_]+)` \|", t, re.M))
    prot = _read("docs/PROTECTED_PATHS.json")
    assert table and table <= set(contain.SWITCHES) and all(f'"name": "{s}"' in prot for s in table), "D2"
    ours = {s for s in contain.SWITCHES if s.startswith(("A2A_", "AGUI_", "PEER_", "MESH_", "ACP_", "COMMERCE_", "PROCESSOR_"))}
    assert table == ours, ("D2", table ^ ours)
    slots = {it["slot"] for it in pf.plan_items(_read("docs/FABLE_DELIVERY_PROMPT.md"))}
    acts = re.findall(r"^\| (P17\.\d+) \|", t, re.M)
    assert acts == [f"P17.{n}" for n in range(37, 47)] and set(acts) <= slots, "D3"
    for cmd in re.findall(r"agentic_core\.interop ([a-z]+(?: [a-z-]+)?)", t):
        assert cmd.split(" ")[0] in cli.USAGE and cmd.split(" ")[-1] in cli.USAGE, ("D4", cmd)
    draft = "docs/compliance/DPIA_MIGRATION_DRAFT.md"
    #  not one of the pack's six bodies, so it has no pin in DRAFTS_READ: every other rule of theirs, the name screen's too
    assert O.draft_problems(draft, text=_read(draft)) == [], ("D5", O.draft_problems(draft, text=_read(draft)))
    d = _read(draft)
    assert "not legal advice" in d and "## Source reads still needed" in d and "Only made-up records can be brought in" in d, "D5"
    from agentic_core.migration import mandate as MM
    assert len(MM.RELEASE_ATTESTATIONS) == 5 and "five statements" in d, "D5"
    #  CHANGED (W3498, review 2): both official SDKs have run; what the guide says of them is the kept runs' own
    assert "The signatures agree; the mandates do not" in t and "no gate-by-gate match is claimed" in t, "D6"
    m = _read(GUIDES[1])
    assert "written from memory on invented files" in m and "Only made-up businesses can be moved today" in m, "D6"


# ══ the register ══════════════════════════════════════════════════════════════════════════════════════════════════════
def test_g44b_the_rows_closed_are_the_ones_built_and_the_owners_steps_stay_open():
    rows = {r["id"]: r for r in _json("docs/FOLLOWUPS.json")["items"]}
    assert rows["FU-2885"]["status"] == "done" and "test_g44b_fu2885_" in json.dumps(rows["FU-2885"])
    #  decided and recorded; its ACCEPT as written is not met, so it is dropped on the decision, never closed as built
    #  (CHANGED ON PURPOSE, merged round G160: it was open until the coordinator took the decision, 26 Dec 2026)
    assert "DECIDED, not retired" in rows["FU-3064"]["note"] and rows["FU-3064"]["status"] == "dropped"
    #  six published files wait for their vendoring: the Owner's step (review 2 ran the SDK legs: test_g44b_review2_)
    for i in ("FU-2869",):
        r = rows[i]
        assert r["status"] == "open" and "W3498" in str(r.get("note")) or r["status"] == "done" and r.get("closed_by") != "W3498", i
    assert rows["FU-2867"]["status"] == "done"


# ══ review 2 - the official SDKs' own runs (FU-2874, FU-2852, FU-2886) ═══════════════════════════════════════════════
RUNS = "docs/ci_live_runs_2026-12-26.json"
A2A_CASES = ("send", "stream", "get", "list", "cancel", "resubscribe")
AP2_AGREE = ("our OpenCheckoutMandate read by the SDK's SD-JWT layer", "our CheckoutMandate read by the SDK's SD-JWT layer",
             "our OpenPaymentMandate read by the SDK's SD-JWT layer", "our PaymentMandate read by the SDK's SD-JWT layer",
             "our key-bound presentation read by the SDK", "another audience: the SDK refuses too",
             "another key: the SDK refuses too", "a tampered disclosure is never read as signed",
             "the SDK reads its own chain (the control)", "an SD-JWT of the SDK's library in our profile read here")
AP2_DIFFER = ("our OpenCheckoutMandate as the SDK's type", "our OpenPaymentMandate as the SDK's type",
              "our CheckoutMandate as the SDK's type", "our PaymentMandate as the SDK's type",
              "our chain as the SDK's chain", "the SDK's open mandate read here", "the SDK's chain as this platform's")


def _sdk_run(doc, tool):
    k = doc["kept"][tool]
    job = next(r for r in doc["runs"] if r["run"] == k["run"])["jobs"][f"heavy-{tool}"]
    assert job["result"] == "success", (tool, "the kept lines are of a run that was not green")
    return k["said"]


def test_g44b_review2_the_a2a_record_claims_only_what_the_official_sdks_kept_run_said(tmp_path, monkeypatch):
    """S1 the kept run of the official SDK holds a passing line for each case both ways, for every answer of ours and
    every request of ours read by its own types, and for each control (an answer that is not A2A 1.0's is never read as a
    pass); S2 the record's SDK legs are those lines: one line gone, said otherwise, or a run that was not green, and the
    leg reads not recorded and the record no longer stands; S3 the two rows closed on it are closed."""
    doc = _json(RUNS)
    said = _sdk_run(doc, "a2a")
    for d in ("sdk_client_against_our_server", "our_client_against_sdk_server"):
        assert [c for c in A2A_CASES if f"a2a: {d}: {c}: passed" not in said] == [], ("S1", d)
    assert "a2a: sdk_client_against_our_server: unsigned: passed" in said, "S1"
    for part, least in (("our_answers_read_by_the_sdk", 8), ("our_requests_read_by_the_sdk", 8), ("control", 6)):
        lines = [x for x in said if x.startswith(f"a2a: {part}: ")]
        assert len(lines) >= least and all(x.endswith(": passed") for x in lines), ("S1", part, lines)
    AC = _script("a2a_conformance")
    assert AC.problems(_json("docs/A2A_CONFORMANCE.json")) == [], "S2"
    line = "a2a: our_client_against_sdk_server: cancel: passed"
    for change in (lambda x: x["kept"]["a2a"]["said"].remove(line),
                   lambda x: x["kept"]["a2a"]["said"].__setitem__(said.index(line), line.replace("passed", "failed: x")),
                   lambda x: next(r for r in x["runs"] if r["run"] == x["kept"]["a2a"]["run"])["jobs"]["heavy-a2a"].update(
                       result="failure")):
        other = json.loads(json.dumps(doc))
        change(other)
        p = tmp_path / "runs.json"
        p.write_text(json.dumps(other), encoding="utf-8")
        with monkeypatch.context() as mp:
            mp.setattr(AC, "RUNS", p)
            assert AC.sdk_leg("our_client_against_sdk_server", "cancel") == AC.NOT_RECORDED, "S2"
            assert AC.problems(_json("docs/A2A_CONFORMANCE.json")), "S2"
    rows = {r["id"]: r for r in _json("docs/FOLLOWUPS.json")["items"]}
    assert all(rows[i]["status"] == "done" for i in ("FU-2874", "FU-2852")), "S3"


def test_g44b_review2_the_ap2_oracles_run_is_kept_as_it_was_and_what_differs_is_never_called_a_pass():
    """O1 the kept run of the official AP2 SDK: the SD-JWT layer agrees both ways, line by line; O2 each difference of the
    mandates' types and of the chain is said as one, on the side that refuses it; O3 the register, the module and the guide
    say so, and the row that carries it is open."""
    said = _sdk_run(_json(RUNS), "ap2")
    assert [c for c in AP2_AGREE if f"ap2: {c}: passed" not in said] == [], "O1"
    assert [c for c in AP2_DIFFER if not any(x.startswith(f"ap2: {c}: differs: ") for x in said)] == [], "O2"
    assert len(said) == len(AP2_AGREE) + len(AP2_DIFFER), "O2"
    ap2 = next(r for r in _json("docs/PROTOCOL_REGISTER.json")["rows"] if r["namespace"] == "AP2")
    assert "compared both ways" in ap2["sdk"]["state"] and "differ" in ap2["sdk"]["state"] and "FU-3450" in ap2["note"], "O3"
    assert "IN THIS PLATFORM'S OWN SHAPE" in _read("agentic_core/interop/ap2/mandates.py"), "O3"
    assert "FU-3450" in _read("docs/interop/PROTOCOLS_GUIDE.md"), "O3"
    rows = {r["id"]: r for r in _json("docs/FOLLOWUPS.json")["items"]}
    #  CHANGED ON PURPOSE (merged round G160): FU-3450 closes at the Owner's act; the outside step is FU-3482's
    assert rows["FU-2886"]["status"] == "done" and "open" in (rows["FU-3450"]["status"], rows["FU-3482"]["status"]), "O3"


def test_g44b_review2_the_migration_guide_claims_no_proposer_and_no_evolution_the_product_does_not_have():
    """The guide's steps 4 and 10 against the code: no proposer of mapping lines is wired in the product, and the last step
    is never run by the move itself; the five levels' words are the Centre's own."""
    from agentic_core.migration import centre
    m = " ".join(_read("docs/business/MIGRATION_GUIDE.md").split())
    callers = [f for f in (ROOT / "agentic_core").rglob("*.py") if "propose_with(" in f.read_text(encoding="utf-8")]
    assert [f.name for f in callers] == ["spec.py"] and "Nothing proposes a line today" in m
    assert centre.BASIS["evolve_none"].startswith("not run") and "this step reads *not run*" in m
    assert all(f"*{w}*" in m for w in centre.LEVEL_WORDS.values())
