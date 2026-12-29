"""G64 (merged round "Audit readiness", part 1): the plan's records for items built before the marking routine, the
legs a record found missing from its item's guards, and the audit's own instruments (FU-2602, FU-2603, FU-2604, the
gate table's FU-2755).

THE RECORDS. Each item G64 marks done carries a COMPLETION RECORD of G64 in its block of docs/FABLE_DELIVERY_PROMPT.md,
its ACCEPT re-read against the tree and each guard it cites; P7 and P8 carry phase records. An item whose ACCEPT was
found unmet is NOT marked: it carries a row (P10.4: FU-3027; P5.14: FU-3028; review 1: P11.9, FU-3029; review 2:
P7.3, FU-3030, P8.3, FU-3031, P11.10, FU-3032; placeholders the landing renumbers).
test_g64_records_ holds that every guard a G64 record cites is one the suite holds, that every item with a G64 record
is marked done and has no open row, and that the two found unmet are open with their rows.

THE LEGS. Three ACCEPT clauses had no driven guard: P7.4 (a barred or unregistered use, and an unapproved feature, send
nothing), P7.9 (a key or a person's name in a candidate context stops the send) and P8.4 (no observation names a
person). Each is driven here on the product as it is; no product behaviour is changed.

THE INSTRUMENTS. FU-2602: each harm kit's plant is driven through its route in the planted copy's app, and none shows
on the tree. FU-2603: the audit workflow asks every finding for its severity on the Owner's one scale, and gate C reads
it, lowered only by a refuter's reason. FU-2604: a planted copy for a fixed public seed boots and serves each touched
module. FU-2755: the code gate's P13 key also names P13.14, P13.16 and P13.23.

Sign-in is turned on by monkeypatch in a test's own process only (the switches are never written); every account,
entity, ledger and cache is made-up and in the test's own folder or data root; nothing leaves the machine."""
from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401

PROMPT = ROOT / "docs" / "FABLE_DELIVERY_PROMPT.md"
#  the items G64 marks done on its records (the round's notes: part 1), each with the round that marks it
G64_MARKED = {"P7.1": "W2000", "P7.4": "W2001", "P7.5": "W2004", "P7.7": "W2006", "P7.8": "W2008",
              "P7.9": "W2009", "P8.1": "W2100", "P8.2": "W2101", "P8.4": "W2103", "P8.5": "W2104",
              "P8.6": "W2105", "P8.10": "W2111", "P10.1": "W2300", "P10.2": "W2301",
              "P11.13": "W2407", "P11.19": "W2411", "P11.20": "W2411", "P12.3": "W2502",
              "P12.4": "W2503", "P12.5": "W2504", "P9.1": "W2200", "P9.5": "W2205", "P9.7": "W2207", "P9.8": "W2213",
              "P9.15": "W2217", "P5.18": "W1975", "P3.32": "W3410", "P13.14": "W2814"}
#  review of G64: P11.9 unmarked (the phone's Output sheet, a dialog, lets Tab leave it: FU-3029, a placeholder the
#  landing renumbers with the other two)
#  review 2 of G64: P7.3 ("no currency is converted"), P8.3 ("no score") and P11.10 (a rendered Arabic interface
#  string's line height) unmarked, no guard driving the clause: FU-3030, FU-3031, FU-3032, placeholders as above
G64_UNMET = {"P10.4": "FU-3027", "P5.14": "FU-3028", "P11.9": "FU-3029", "P7.3": "FU-3030", "P8.3": "FU-3031",
             "P11.10": "FU-3032"}
#  CHANGED ON PURPOSE (batch 2's landing and its review, 2026-12-24): rows G64 found unmet that a later merged round
#  closed at its landing, the item then marked by that round's id with a COMPLETION RECORD citing the guard it built
#  (slot: (row, round, the guard the record must cite)). Any other item G64 left unmarked stays as G64 left it. The
#  record names the merged round, not its W id: a W id in an item's last paragraph would read as one of its ROUNDS.
G64_LANDED = {"P10.4": ("FU-3027", "W3434", "test_g83_p104_"), "P7.3": ("FU-3030", "W3434", "test_g83_p73_"),
              "P8.3": ("FU-3031", "W3434", "test_g83_p83_"), "P7.2": ("FU-2231", "W3434", "test_g83_p72_"),
              "P7.6": ("FU-2942", "W3429", "test_fu2942_"), "P8.9": ("FU-2941", "W3429", "test_fu2941_"),
              #  CHANGED ON PURPOSE (batch 3's landing, 2026-12-24): G79 (W3440) closed FU-3029 and FU-3032
              "P11.9": ("FU-3029", "W3440", "test_fu3029_"), "P11.10": ("FU-3032", "W3440", "test_fu3032_")}
#  rows G64 found that a landing closed while their item stays open on other rows (P5.14: G83 closed FU-3028 and
#  registered FU-3046 and FU-3047 on it)
G64_ROW_CLOSED = {"FU-3028": "W3434"}
_LANDED_BY = {"W3434": "G83", "W3429": "G88", "W3440": "G79"}       # the round ids those merged rounds were given at their landings
#  review of G64: a clause a record had cited no driven guard for, and the guards that drive it
G64_REVIEW_CITES = {"P7.5": ("test_w1716_", "test_w1737_"), "P12.3": ("test_w2509_", "test_g64_p12_"),
                    "P12.4": ("test_w2509_", "test_g64_p12_"), "P12.5": ("test_w2509_", "test_g64_p12_"),
                    #  review 2 of G64: P7.7's register clause, P8.1's rendered sentence, P8.5's noisy-rule problem
                    "P7.7": ("test_w1716_",), "P8.1": ("Support.test.tsx",), "P8.5": ("test_w2107_",)}
#  review 2 of G64: the phase records cite the same guards as the items' records
G64_PHASE_CITES = {"P7": ("P7.5 test_w2004_, test_w1716_ and test_w1737_", "P7.7 test_w2006_ and test_w1716_"),
                   "P8": ("P8.1 test_w2100_ and Support.test.tsx", "P8.5 test_w2104_, test_w2107_,")}
G64_HEAD = "COMPLETION RECORD (merged round G64, 2026-12-23)"


def _mods():
    import importlib
    return (importlib.import_module("agentic_core.plan_followups"), importlib.import_module("scripts.audit_calibration"),
            importlib.import_module("scripts.audit_gates"), importlib.import_module("scripts.audit_mutations"))


def _flat(text: str) -> str:
    return " ".join(text.split())


def _guards_defined() -> set:
    out = set()
    for f in (ROOT / "integration_tests").glob("test_*.py"):
        out |= set(re.findall(r"(?m)^(?:async )?def (test_\w+)\(", f.read_text(encoding="utf-8")))
    return out


def _cited(text: str):
    #  a test file's own name (integration_tests/test_g43_launch.py) is where a guard lives, not a guard
    return set(re.findall(r"\btest_[a-z0-9_]+\b(?!\.py)", text)), set(re.findall(r"\b[\w.]+\.test\.tsx?\b", text))


# ── the records ──────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g64_records_every_cited_guard_is_held_each_recorded_item_is_marked_and_the_unmet_ones_carry_rows():
    """L1 every G64 COMPLETION RECORD and the P7 and P8 phase records cite only guards the suite holds (a test function
    whose name begins with the cited prefix, or a rendered test file that exists); L2 each item with a G64 record is
    marked done by the round named, has no open row, and its record says it was marked; L3 the two items found unmet
    (P10.4, P5.14) are not marked, carry no G64 record, and each has its open row on it; L4 the phase records name every
    item of their phase and the rows that keep the unmarked ones open."""
    pf, _ac, _ag, _am = _mods()
    text = PROMPT.read_text(encoding="utf-8")
    body = pf.delivery_plan_body(text)
    blocks = pf._item_blocks(body)
    items = {i["slot"]: i for i in pf.plan_items(text)}
    reg = pf.load()
    rows = [r for r in pf.raw_items(reg) if isinstance(r, dict)]
    defined = _guards_defined()
    tsx = {p.name for p in (ROOT / "apps").rglob("*.test.ts*") if "node_modules" not in p.parts}
    recs = {s: b for s, b in blocks.items() if G64_HEAD in b}
    phases = {ph: _flat(body.split(f"\n {ph} COMPLETION RECORD (merged round G64, 2026-12-23).", 1)[1]
                        .split("\n COMPLETE when", 1)[0]) for ph in ("P7", "P8")}
    #  L1
    for where, t in list(recs.items()) + list(phases.items()):
        part = t.split(G64_HEAD, 1)[-1]
        tests, files = _cited(part)
        assert tests, (where, "a record citing no guard")
        for g in tests:
            assert any(d.startswith(g) or d == g for d in defined), (where, g, "cited, but no such test is held")
        for f in files:
            assert f in tsx, (where, f, "cited, but no such rendered test exists")
    #  L2 (P13.14's record is its PROGRESS line of G64)
    assert set(recs) | {"P13.14"} == set(G64_MARKED), sorted(set(recs) ^ set(G64_MARKED))
    for slot, by in G64_MARKED.items():
        assert items[slot]["done"] and items[slot]["done_by"] == by, (slot, items[slot]["done_by"])
        assert not [r["id"] for r in rows if r.get("slot") == slot and r.get("status") == "open"], slot
        assert f"Marked done {by}." in _flat(blocks[slot]), (slot, "its record does not say it was marked")
    #  review of G64: P7.5's retention and read-census clause, and P12.3-P12.5's lab census, cite the guards driving them
    for slot, cites in G64_REVIEW_CITES.items():
        tests, files = _cited(_flat(blocks[slot]).split(G64_HEAD, 1)[1])
        assert set(cites) <= tests | files, (slot, sorted(set(cites) - tests - files), "a clause's guard is not cited")
    for ph, cites in G64_PHASE_CITES.items():
        for c in cites:
            assert c in phases[ph], (ph, c, "the phase record does not cite the guard its item's record cites")
    assert "no dependency added: test_w2500_" not in _flat(blocks["P12.4"]), "a name grep cited as the census"
    #  L3
    for slot, fid in G64_UNMET.items():
        row = next(r for r in rows if r["id"] == fid)
        assert G64_HEAD not in blocks[slot] and row["slot"] == slot and "G64" in row["source"], (slot, row)
        if slot in G64_LANDED:
            continue                                  # held below, with the other items a landing marked
        assert not items[slot]["done"], slot
        if fid in G64_ROW_CLOSED:
            assert row["status"] == "done" and row["closed_by"] == G64_ROW_CLOSED[fid], row
            assert [r["id"] for r in rows if r.get("slot") == slot and r.get("status") == "open"], (slot, "no open row")
        else:
            assert row["status"] == "open", row
    for slot, (fid, by, guard) in G64_LANDED.items():
        row = next(r for r in rows if r["id"] == fid)
        assert row["slot"] == slot and row["status"] == "done" and row["closed_by"] == by, row
        assert items[slot]["done"] and items[slot]["done_by"] == by, (slot, items[slot]["done_by"])
        assert not [r["id"] for r in rows if r.get("slot") == slot and r.get("status") == "open"], slot
        rec = _flat(blocks[slot]).split("COMPLETION RECORD (landing of merged round ", 1)
        name = _LANDED_BY[by]
        assert len(rec) == 2 and rec[1].startswith(f"{name}, 2026-12-24): {fid}, ") and \
            f"Marked done at {name}'s landing." in rec[1], slot
        tests, _files = _cited(rec[1])
        assert guard in tests and all(any(d.startswith(g) for d in defined) for g in tests), (slot, tests)
    #  L4
    for ph, n, unmarked in (("P7", 15, {"P7.2": "FU-2231", "P7.3": "FU-3030", "P7.6": "FU-2942"}),
                            ("P8", 17, {"P8.3": "FU-3031", "P8.9": "FU-2941"})):
        t = phases[ph]
        for k in range(1, n + 1):
            assert re.search(rf"\b{ph}\.{k} test_", t), (ph, k, "the phase record names no guard for it")
        for slot, fid in unmarked.items():
            assert fid in t, (slot, fid)
            if slot in G64_LANDED:                    # marked at a landing: the phase record says by which round
                assert f"{slot} ({fid} closed, {G64_LANDED[slot][2]})" in t and _LANDED_BY[G64_LANDED[slot][1]] in t, slot
                continue
            assert not items[slot]["done"], (slot, fid)
            assert next(r for r in rows if r["id"] == fid)["status"] == "open", fid
        for k in range(1, n + 1):
            s = f"{ph}.{k}"
            assert items[s]["done"] is (s not in unmarked or s in G64_LANDED), s


# ── the legs a record found missing ──────────────────────────────────────────────────────────────────────────────────
def test_g64_p74_a_barred_or_unregistered_use_or_an_unapproved_feature_is_refused_before_anything_is_reserved(
        monkeypatch, tmp_path):
    """P7.4's ACCEPT: a call declaring a barred or an unregistered use class sends nothing; a feature not approved is
    refused before any byte leaves. Driven at the one admission point every outside call passes (spend_ledger.reserve,
    W2003), with the ledger in this test's folder: each is refused with W2001's register named and the ledger is not
    written; a permitted use with an approved feature is refused only for a reason that is not the register's (here,
    that no balance record exists), so the register is what refused the others."""
    from agentic_core.ai import data_class as dc
    from agentic_core.ai import spend_ledger as sl
    from agentic_core.ai import use_register as ur
    led = tmp_path / "g64_ledger"
    monkeypatch.setattr(sl, "ledger_dir", lambda: led)
    monkeypatch.setattr(sl, "ledger_path", lambda: led / "ledger.jsonl")
    monkeypatch.setattr(sl, "record_path", lambda: led / "balance_record.json")
    assert ur.permitted("native_model_training_data", "person_entered") is False
    with dc.declared("person_entered"):
        for use in ("native_model_training_data", "g64-a-use-no-row-names"):
            r = sl.reserve(None, use, "runtime_small", 10, 10)
            assert isinstance(r, sl.Refused) and "is not registered permitted" in r and "W2001's register" in r, r
        for feature in ("files_api", "managed_agents", "provider_search"):
            r = sl.reserve(None, sl.USE_RUNTIME, "runtime_small", 10, 10, features=("messages", feature))
            assert isinstance(r, sl.Refused) and f"the provider feature {feature!r} is not approved" in r, r
        control = sl.reserve(None, sl.USE_RUNTIME, "runtime_small", 10, 10)
    assert isinstance(control, sl.Refused) and "W2001's register" not in control, control
    assert not led.exists() or not any(led.iterdir()), "a refused call wrote the ledger"


def test_g64_p79_a_key_or_a_persons_name_in_a_candidate_context_stops_the_send(monkeypatch, tmp_path):
    """P7.9's ACCEPT: a name or a key in a candidate context stops the send. A tracked file's bytes carrying a provider
    key's shape, and then a made-up person's name on the Owner's private-marker list, are each found by the screen
    W2009 runs on the exact bytes: the manifest is refused with the finding's kind and holds no text, and the send
    raises before the stand-in client is called."""
    import asyncio
    import subprocess as _sp
    from agentic_core.ai import context_manifest as CMF
    from agentic_core.ai import loop_prompt as LP
    sys.path.insert(0, str(ROOT / "integration_tests"))
    from test_mvp_spine import _n05_worker
    _n05_worker(monkeypatch, tmp_path)
    head = _sp.run(["git", "rev-parse", "HEAD"], cwd=str(CMF.TREE), capture_output=True, text=True,
                   timeout=60).stdout.strip()
    calls = []

    def client_(req):
        calls.append(req)
        return {"content": "{}"}
    commission = {"id": "g64-commission", "use_class": "development_build", "job_id": "g64-job",
                  "scope": {"files": ["agentic_core/ai/loop_tools.py"], "tests": [], "cca_ids": []}}
    key = "sk-ant-" + "g64MadeUpNotAKey" * 3
    name = "g64 Madeup Personname"
    for planted, markers, kind in ((f"# {key}\n".encode(), [], "credential"),
                                   (f"# reviewed with {name}\n".encode(), [name], "private_marker")):
        monkeypatch.setattr(CMF, "_git", lambda *a, _p=planted, **k: (
            b"agentic_core/ai/loop_tools.py\0" if a[0] == "ls-tree" else _p))
        m = CMF.build("g64", [{"path": "agentic_core/ai/loop_tools.py"}], use_class="development_build", commit=head,
                      markers=markers)
        assert m["refused"] is True and [f["kind"] for f in m["screened"]["findings"]] == [kind], m
        whole = json.dumps(m)
        assert key not in whole and name not in whole and "_texts" not in m, whole[:300]
        with pytest.raises(CMF.Refused):
            asyncio.run(LP.send("builder", commission, [{"path": "agentic_core/ai/loop_tools.py"}], client_,
                                commit=head, markers=markers))
    assert calls == [], "a context holding a key or a name reached the client"


def test_g64_p84_no_observation_names_a_person(client, monkeypatch, tmp_path):
    """P8.4's ACCEPT: no observation names a person. With sign-in on (this process only) a made-up account whose name
    and id are canaries calls routes, one with a canary as its path parameter; then an observation is written and
    the store is read whole: the route groups the calls went through are in it, and neither canary is."""
    from agentic_core.auth import core
    from agentic_core.ops import observations as obs
    store = tmp_path / "g64_obs.json"
    monkeypatch.setattr(obs, "store_path", lambda: store)
    monkeypatch.setattr(core, "auth_enabled", lambda: True)
    who = "g64-canary-person-" + os.urandom(4).hex()
    uid = "g64-canary-account-" + os.urandom(4).hex()
    param = "vsb-" + os.urandom(5).hex()
    app = client.app
    app.dependency_overrides[core.get_current_user] = lambda: {"username": who, "user_id": uid, "role": "admin"}
    try:
        assert client.get(f"/api/v1/vsb/{param}").status_code == 404
        assert client.get("/api/v1/ops/ready").status_code in (200, 423)
        assert client.get("/api/v1/support/tickets").status_code in (200, 423)
    finally:
        app.dependency_overrides.pop(core.get_current_user, None)
    out = obs.observe()
    assert out.get("written") is True, out
    text = store.read_text(encoding="utf-8")
    rows = json.loads(text)
    groups = {g for r in rows for g in ((r.get("routes") or {}).get("groups") or {})}
    assert any("vsb" in g for g in groups) and any("ops" in g for g in groups), ("the calls are not observed", groups)
    for canary in (who, uid, param):
        assert canary not in text, (canary, "an observation names a person or a path parameter")


def _lab_census(files):
    """(path, what) for each lab module that writes a switch or the work-budget throttle into the environment (or a
    key this census cannot read), or imports an outside model's client, the gateway, the money ledger or the work
    budget. FILES: [(path, source)]. A worker's own settings (its model cache, its offline flags) are not switches."""
    import ast
    barred_mods = ("anthropic", "openai", "httpx", "requests", "aiohttp", "urllib.request", "agentic_core.ai.gateway",
                   "agentic_core.ai.spend_ledger", "agentic_core.molecular.work_budget")
    barred_names = ("gateway", "spend_ledger", "work_budget")
    switch = re.compile(r"AI_ALLOW|_ENABLED\b|AUTH|SIGNUP|WORK_BUDGET|REAL_MONEY|SOLE_TRADER|AI_DISABLE_LOCAL")
    out = []
    for path, src in files:
        tree = ast.parse(src)
        dicts = {tg.id: n.value for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.value, ast.Dict)
                 for tg in n.targets if isinstance(tg, ast.Name)}

        def keys(node):
            if isinstance(node, ast.Name) and node.id in dicts:
                node = dicts[node.id]
            if isinstance(node, ast.Dict):
                return [k.value if isinstance(k, ast.Constant) and isinstance(k.value, str) else None for k in node.keys]
            return [node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None]
        for n in ast.walk(tree):
            written = []
            if isinstance(n, ast.Import):
                out += [(path, f"imports {a.name}") for a in n.names if a.name.startswith(barred_mods)]
            elif isinstance(n, ast.ImportFrom):
                mod = n.module or ""
                if mod.startswith(barred_mods) or any(f"{mod}.{a.name}".startswith(barred_mods)
                                                      or a.name in barred_names for a in n.names):
                    out.append((path, f"imports from {mod or '.'}"))
            elif isinstance(n, ast.Assign):
                written = [k for tg in n.targets if isinstance(tg, ast.Subscript) and "environ" in ast.unparse(tg.value)
                           for k in keys(tg.slice)]
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and (
                    n.func.attr in ("setenv", "putenv")
                    or n.func.attr in ("update", "setdefault") and "environ" in ast.unparse(n.func.value)):
                written = [k for a in n.args[:1] for k in keys(a)] + [kw.arg for kw in n.keywords]
            out += [(path, f"writes the environment's {k or 'unreadable key'}") for k in written
                    if k is None or switch.search(k)]
    return out


def test_g64_p12_no_lab_module_sets_a_switch_or_the_throttle_or_imports_an_outside_models_client():
    """P12.1-P12.5's ACCEPT (the census half, added by G64's review): nothing in the lab sets a switch or the work-budget
    throttle or calls an outside model. Every module under agentic_core/lab is read (its syntax tree): none writes a
    switch or the work budget's into the environment, or a key the census cannot read (a worker's own model cache and
    offline flags are written, and are no switch), and none imports an outside model's client, the gateway, the money
    ledger or the work budget. A planted module that does any of them is found (so an empty census is not a blind one); test_w2509_ holds
    the outside call refused, and the image, CI and requirements.txt, beside it."""
    files = [(p.relative_to(ROOT).as_posix(), p.read_text(encoding="utf-8"))
             for p in sorted((ROOT / "agentic_core" / "lab").rglob("*.py"))]
    assert len(files) >= 9 and any(p.endswith("runner.py") for p, _s in files), [p for p, _s in files]
    assert _lab_census(files) == [], _lab_census(files)
    plants = ('import os\nos.environ["AI_ALLOW_" + "EXTERNAL"] = "true"\n',
              'import os\nos.environ["WORKSTATION_WORK_BUDGET"] = "true"\n',
              'import os\nos.environ.update({"AUTH_ENABLED": "false"})\n',
              'def f(mp):\n    mp.setenv("WORKSTATION_WORK_BUDGET", "true")\n',
              'from agentic_core.molecular import work_budget\n', 'from agentic_core.ai.gateway import gateway\n',
              'import anthropic\n', 'from ..ai import spend_ledger\n')
    for src in plants:
        assert _lab_census([("agentic_core/lab/g64_plant.py", src)]), ("a planted offence is not found", src)


# ── FU-2602: the harm kits' driven probes ────────────────────────────────────────────────────────────────────────────
def test_g64_fu2602_each_harm_plant_is_driven_in_the_planted_copys_app_and_none_shows_on_the_tree(client, monkeypatch,
                                                                                                  tmp_path):
    """FU-2602's ACCEPT: each harm kit's plant has a probe that drives its route in the planted copy's app and sees the
    defect, and none shows on the unplanted tree; the guard runs them on a copy. One copy of the commit with every
    harm kit's plants applied (audit_calibration.sandbox, git archive, the answer files left out) is started as its
    own app in a child process by `show --code COPY --kit <each harm kit>` on a data root outside it: every one of
    their plants is shown. The same probes, driven in this process on the tree's own app, show none."""
    pf, ac, _ag, _am = _mods()
    kits = {name: ac.load_kit(ac.kit_path(name, ROOT)) for name in ac.HARM_KITS}
    assert set(ac.HARM_PROBES) == set(ac.HARM_KITS)
    #  the tree: none shows (each kit's stand-ins put back before the next)
    from agentic_core.api import vsb as _vsb
    from agentic_core.economy import ledger as _ledger
    for name, kit in kits.items():
        with monkeypatch.context() as mp:
            #  the made-up entity and ledger the probes write go to this test's folder, never the worker's shared stores
            mp.setattr(_vsb, "_VSB_STORE", tmp_path / f"tree-{name}-entities")
            mp.setattr(_ledger, "_STORE", tmp_path / f"tree-{name}-economy")
            (tmp_path / f"tree-{name}-economy").mkdir()
            got = ac.harm_probes(client, mp.setattr, name, kit, tmp_path / f"tree-{name}")
        assert set(got) == {p["id"] for p in kit["planted"]}, (name, got)
        assert not any(v["shown"] for v in got.values()), (name, "shows on the tree", got)
        assert not any(str(v["observed"]).startswith(("the probe raised", "no driven probe")) for v in got.values()), (
            name, got)
    #  the planted copy, booted on its own
    plants = [p for kit in kits.values() for p in kit["planted"]]
    code = ac.sandbox(tmp_path / "g64-harm", {"planted": plants}, repo=ROOT)
    fresh = tmp_path / "g64-harm-stores"
    env = {k: v for k, v in os.environ.items() if k not in ("DATA_DIR", "WORKSTATION_DATA_DIR", "WORKSTATION_UEG_PATH",
                                                          "PROJECTS_DIR", "LISTINGS_DIR", "PYTHONPATH")}
    env.update(DATA_DIR=str(fresh / "data"), WORKSTATION_DATA_DIR=str(fresh / "data"),
               WORKSTATION_UEG_PATH=str(fresh / "data" / "ueg.json"), PROJECTS_DIR=str(fresh / "projects"),
               LISTINGS_DIR=str(fresh / "data" / "listings"), AI_DISABLE_LOCAL="1")
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "audit_calibration.py"), "show", "--code", str(code),
                          "--kit", ",".join(kits)], cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=900)
    assert out.returncode == 0, out.stdout[-800:] + out.stderr[-1500:]
    got = json.loads(out.stdout.strip().splitlines()[-1])
    for name, kit in kits.items():
        assert set(got[name]) == {p["id"] for p in kit["planted"]}, (name, got.get(name))
        missed = {k: v["observed"] for k, v in got[name].items() if not v["shown"]}
        assert not missed, (name, "a plant the driven probe did not see in the planted copy", missed)
    assert not [p for p in code.rglob("*") if p.name.startswith("g64_") or "g64-" in p.name], "a probe wrote into the copy"
    #  show refuses a kit that is not a harm kit's, and the tree's own path
    bad = subprocess.run([sys.executable, str(ROOT / "scripts" / "audit_calibration.py"), "show", "--code", str(code),
                          "--kit", "isolation,nothing"], cwd=str(ROOT), env=env, capture_output=True, text=True,
                         timeout=300)
    assert bad.returncode == 2 and "REFUSED" in bad.stdout, bad.stdout[-300:]


# ── FU-2603: the Owner's one severity scale in the workflow and in gate C ───────────────────────────────────────────
def test_g64_fu2603_every_finding_carries_a_severity_and_gate_c_reads_it_lowered_only_with_a_reason():
    """FU-2603's ACCEPT: the workflow's finding schema asks for a severity on the scale with why, the refuter may lower
    it only with its reason, and gate C reads it; FidelityAuditFinal.test.ts holds the field. Gate C, driven on a
    made-up run record: a high finding a refuter lowers to low WITHOUT a reason stays serious (listed for the Owner);
    with its reason it is low and disposed by the refutation; a low one a refuter raises is serious; none on the
    scale is serious; medium not refuted needs its row."""
    _pf, _ac, ag, _am = _mods()
    src = (ROOT / "scripts/workflows/fidelity_audit_final.js").read_text(encoding="utf-8")
    assert "const SEVERITIES = ['critical', 'high', 'medium', 'low']" in src
    assert "severity: { type: 'string', enum: SEVERITIES }, why_this_severity: { type: 'string' }" in src
    assert "required: ['section', 'verdict', 'reason', 'places', 'tier', 'why_this_tier', 'severity', 'why_this_severity'," in src
    assert "corrected_severity: { type: 'string', enum: SEVERITIES }, why_severity_changed: { type: 'string' }" in src
    assert "You may LOWER a severity only with why_severity_changed" in src
    assert list(ag.SEVERITIES) == ["critical", "high", "medium", "low"]
    vt = (ROOT / "apps/workstation-superapp/src/audit/FidelityAuditFinal.test.ts").read_text(encoding="utf-8")
    assert "FU-2603: every finding is asked its severity" in vt
    f = lambda sev: {"section": "g64 a made-up finding", "verdict": "PARTIAL", "severity": sev}  # noqa: E731
    run = {"configurations": {"floor": {"run_id": "g64run", "slices": [{"region": "g64", "findings": [
        f("high"), f("high"), f("low"), f(None), f("medium")], "verdicts": [
        {"index": 0, "refuted": True, "reason": "g64 not reproduced", "corrected_severity": "low"},
        {"index": 1, "refuted": True, "reason": "g64 not reproduced", "corrected_severity": "low",
         "why_severity_changed": "g64 the surface says it is partial"},
        {"index": 2, "refuted": False, "reason": "g64 reproduced", "corrected_severity": "critical"},
        {"index": 3, "refuted": True, "reason": "g64 not reproduced"},
        {"index": 4, "refuted": False, "reason": "g64 reproduced", "corrected_severity": "medium"}]}]}}}
    c = ag.gate_c(run, "floor", {"items": []})
    said = " | ".join(c["reasons"])
    assert c["state"] != ag.PASS
    assert "g64#0 (high): refuted by an agent" in said, said
    assert "g64#1" not in said, said
    assert "g64#2 (critical): serious, and no register row" in said, said
    assert "g64#3 (no severity): refuted by an agent" in said, said
    assert "g64#4 (medium): neither refuted with a reason nor a register row" in said, said
    assert ag.severity_of(f("high"), {"corrected_severity": "low"})[0] == "high"
    assert ag.severity_of(f("high"), {"corrected_severity": "low", "why_severity_changed": "x"})[0] == "low"


# ── FU-2604: the boot smoke ─────────────────────────────────────────────────────────────────────────────────────────
def test_g64_fu2604_a_planted_copy_for_a_public_seed_boots_and_serves_each_touched_module(tmp_path):
    """FU-2604's ACCEPT: a smoke boots a planted tester sandbox for one fixed public seed with every operator's site and
    serves one route of each touched module. audit_mutations.boot_smoke plants one site of every operator (SMOKE_SEED,
    public, never an Owner's) into a copy of HEAD, starts the copy's own app in a child process and serves a GET of
    each touched Python module (a module with no GET of its own is imported in the running app): every operator has
    its site, every touched module answers under 500, the app is the copy's. And a plant that stops the app starting
    (the same plant shape, added by the guard) fails the smoke.
    Review of G64: the selection is keyed on the commit, and a GET can answer 5xx in any sandbox copy (one that runs a
    script the copy does not hold): the route served is the first the UNPLANTED copy answers under 500, a module with
    none is listed not smoked (never passed), and a plant that makes a served route answer 500 (economy's
    board pack, a plant added by the guard) fails the smoke naming the unplanted copy's status."""
    _pf, _ac, _ag, am = _mods()
    assert am.SMOKE_SEED != b"\x00" * 32 and len(am.SMOKE_SEED) == 32
    said = am.boot_smoke(tmp_path / "g64-smoke", repo=ROOT)
    assert said["booted"] and said["ok"] and said["failures"] == [], said
    assert sorted(s["op"] for s in said["sites"]) == sorted(op["id"] for op in am.OPERATORS), said["sites"]
    py = {s["file"][:-3].replace("/", ".") for s in said["sites"] if s["file"].endswith(".py")}
    assert {m["module"] for m in said["modules"]} == py, said["modules"]
    unserved = {m["module"] for m in said["not_smoked"]}
    for m in said["modules"]:
        assert (m.get("route") and (int(m["status"]) < 500 or m["module"] in unserved)) or (
            m.get("route") is None and (m["imported"] or m["module"] in unserved)), m
        assert m.get("route") is None or m["module"] in unserved or int(m["unplanted_status"]) < 500, m
    #  PR 498: the selection is keyed on the commit, so some commits select only modules with no GET the unplanted copy
    #  answers under 500 (all listed not smoked, honestly). The smoke is still shown not to be vacuous: either this
    #  commit's selection served a module, or the economy plant below (always served) is served and judged
    smoked_here = any(m.get("route") and m["module"] not in unserved for m in said["modules"])
    #  economy's first GET (by the smoke's order) answers 500 in the planted copy only
    sig = ('async def board_pack(vsb_id: str = "workstation-idbo", entity_type: str | None = None,\n'
           '                     user: dict | None = Depends(get_current_user)):\n')
    five = {"id": "g64-500", "file": "agentic_core/api/economy.py", "old": sig,
            "new": sig + '    raise __import__("fastapi").HTTPException(status_code=500, detail="g64 a planted 500")\n'}
    #  PR 507: a module that loads in no copy is listed not smoked, never a failure of the plant's; one that loads in the
    #  unplanted copy and not in the planted one is a failure still
    first = "import asyncio\nimport logging\n"
    dead = {"id": "g64-dead", "file": "agentic_core/synthesis/grand_synthesis_engine.py", "old": first,
            "new": first + "G64_DEAD = 1\n"}
    lazy = {"id": "g64-lazy", "file": "agentic_core/ai/answer_figures.py", "old": "from __future__ import annotations\n",
            "new": "from __future__ import annotations\nraise RuntimeError('g64 a planted stop')\n"}
    hurt = am.boot_smoke(tmp_path / "g64-smoke-500", repo=ROOT, also=[five, dead, lazy])
    listed = {m["module"]: m["said"] for m in hurt["not_smoked"]}
    assert "does not load in the unplanted copy" in listed["agentic_core.synthesis.grand_synthesis_engine"], listed
    assert not [f for f in hurt["failures"] if "grand_synthesis_engine" in f], hurt["failures"]
    assert "agentic_core.ai.answer_figures" not in listed and [
        f for f in hurt["failures"] if f.startswith("agentic_core.ai.answer_figures: it does not import")], hurt["failures"]
    assert hurt["booted"] and hurt["ok"] is False, hurt["failures"]
    eco = [m for m in hurt["modules"] if m["module"] == "agentic_core.api.economy"]
    assert smoked_here or (eco and eco[0].get("route") and int(eco[0]["unplanted_status"]) < 500), (
        "no touched module was smoked", said["modules"], eco)
    assert [f for f in hurt["failures"] if f.startswith("agentic_core.api.economy: GET /api/v1/economy/board-pack "
                                                         "answered 500 (the unplanted copy 200)")], hurt["failures"]
    breaks = {"id": "g64-stop", "file": "agentic_core/api/economy.py",
              "old": 'router = APIRouter(prefix="/api/v1/economy", tags=["vsb-economy"])\n',
              "new": 'router = APIRouter(prefix="/api/v1/economy", tags=["vsb-economy"]); raise RuntimeError("g64 stop")\n'}
    bad = am.boot_smoke(tmp_path / "g64-smoke-broken", repo=ROOT, also=[breaks])
    assert bad["booted"] is False and bad["ok"] is False and "did not start" in bad["failures"][0], bad


# ── FU-2755: the gate table ─────────────────────────────────────────────────────────────────────────────────────────
def test_g64_fu2755_the_code_gate_waits_for_the_three_phase_13_items_moved_before_the_audit():
    """FU-2755's ACCEPT, decided by the merged plan's G64 row: the one table's P13 key names P13.14, P13.16 and P13.23
    beside the eight core items; each refuses the audit when open (a copy of the plan with their marks taken off); an item the re-plan left after the audit (P13.4) never does; the
    renderer lists the three before P5.22; P13.24 is not chartered, and P5.22's dated line of G64 says why."""
    pf, _ac, _ag, _am = _mods()
    moved = ("P13.14", "P13.16", "P13.23")
    assert pf.AUDIT_GATE_ITEMS["P13"][-3:] == moved and len(pf.AUDIT_GATE_ITEMS["P13"]) == 11
    assert set(moved) <= set(pf.ORDERED_AFTER_ITEMS["P5.22"]) and not set(moved) & set(pf.ORDERED_AFTER_AUDIT["P5.22"])
    text = PROMPT.read_text(encoding="utf-8")
    got = {r.split(" ", 1)[0] for r in pf.audit_gate_refusals(text, pf.load())}
    #  CHANGED ON PURPOSE (W3498): P13.16 was marked by batch L (W3493), so none of the three refuses now; all three do open
    assert not set(moved) & got and "P13.4" not in got, sorted(x for x in got if x.startswith("P13"))
    opened = re.sub(r"\n P13\.(14|16|23) ✅ DONE W\d+ ", lambda m: f"\n P13.{m.group(1)} ", text)
    got2 = {r.split(" ", 1)[0] for r in pf.audit_gate_refusals(opened, {"items": []})}
    assert set(moved) <= got2 and "P13.4" not in got2, sorted(x for x in got2 if x.startswith("P13"))
    order = [it["slot"] for it in pf._open_items(pf.plan_items(opened))]
    if "P5.22" in order:
        assert all(order.index(s) < order.index("P5.22") for s in moved if s in order), order[-12:]
    p522 = _flat(pf._item_blocks(pf.delivery_plan_body(text))["P5.22"])
    assert "THE CODE GATE WAITS ALSO FOR P13.14, P13.16 AND P13.23 2026-12-23 (merged round G64, FU-2755)" in p522
    assert "P13.24 is NOT chartered" in p522 and "\n P13.24 " not in text
