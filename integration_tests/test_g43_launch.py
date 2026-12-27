"""G43 (merged round: N08 W2015 with FU-2132, V12 W2809 with W2818's register and release rows, V13 W2823 and W2814,
V08a W2820a and W2821a's record-makers and the Owner briefing; integration I20, one activation and release list) -
launch readiness: the activation runbook and its pre-flight, the regulatory register and its release rows, the
instruments' self-check and the staleness table, and the audit's record-makers. One guard per absorbed brief
(test_w<id>_). Nothing here switches anything on, releases a hold, reads a real secret, connects outward or writes
outside a temporary folder: the five switches are monkeypatched only, and every record is written in this test's own
temporary data root."""
from __future__ import annotations

import ast
import datetime
import hashlib
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import uuid
from contextlib import redirect_stdout

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import assurance_stale as st  # noqa: E402
from scripts import audit_calibration as ac  # noqa: E402
from scripts import audit_gates as ag  # noqa: E402
from scripts import organism_preflight as pf  # noqa: E402
from scripts import owner_briefing as ob  # noqa: E402
from scripts import regulatory_register as rr  # noqa: E402

SWITCH = "AI_ALLOW_" + "EXTERNAL"
FIVE = ("AUTH_ENABLED", "SELF_SERVE_SIGNUP", SWITCH, "REAL_MONEY_ENABLED", "SOLE_TRADER_PACK_ENABLED")
NOW = datetime.datetime(2026, 12, 13, 12, 0, tzinfo=datetime.timezone.utc)
NETWORK = {"socket", "urllib", "http", "httpx", "requests", "aiohttp", "ftplib", "smtplib", "websockets"}


def _j(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _tree_digest(folder: pathlib.Path) -> dict:
    return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*")) if p.is_file()}


def _imports(path: pathlib.Path) -> set:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module:
            out.add(n.module.split(".")[0])
    return out


@pytest.fixture
def data_root(tmp_path, monkeypatch):
    import dataclasses
    from agentic_core import config as _config
    d = tmp_path / "data"
    d.mkdir()
    monkeypatch.setenv("DATA_DIR", str(d))
    monkeypatch.setenv("WORKSTATION_DATA_DIR", str(d))
    #  data_path reads settings.data_dir (read at import): this test's own data root, so every record and the
    #  suspension record are written here and the pre-flight's "sets nothing" is measured on the root it reads
    monkeypatch.setattr(_config, "settings", dataclasses.replace(_config.settings, data_dir=str(d)))
    for k in FIVE + ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "WS_PROVIDER_ORDER", "WS_MODEL_DEVELOPMENT_PRINCIPAL",
                     "WS_MODEL_RUNTIME_SMALL", "CLAUDE_MODEL", "DEFAULT_MODEL", "WS_EFFORT_DEVELOPMENT_PRINCIPAL"):
        monkeypatch.delenv(k, raising=False)
    return d


def _green(monkeypatch, d):
    """A made-up machine on which every local check is met: the switch on and a made-up key, in this process only."""
    from agentic_core.ai import balance_record as br
    from agentic_core.ai import spend_ledger as sl
    key = "sk-" + "ant-" + "madeup" + uuid.uuid4().hex + uuid.uuid4().hex
    model = "made-up-model-" + uuid.uuid4().hex[:8]
    monkeypatch.setenv(SWITCH, "true")
    monkeypatch.setenv("ANTHROPIC_API_KEY", key)
    monkeypatch.setenv("WS_MODEL_DEVELOPMENT_PRINCIPAL", model)
    rec = {"amount": br.micro("200"), "currency": "USD", "expiry": "2027-01-17", "cycle_start_day": 17,
           "purchased_balance_zero": "yes", "auto_reload_off": "yes", "ceiling": br.micro("5"), "staleness_days": 7,
           "workspace_limit": {"amount": br.micro("20"), "currency": "GBP", "window": "calendar month"},
           "bindings": {"development_principal.anthropic": {"model": model,
                                                            "row": "p1/development_principal.anthropic"}},
           "entered_at": sl.iso(NOW - datetime.timedelta(days=1)), "attested_by": "the Owner, from the provider's Console"}
    assert sl.price_row("p1/development_principal.anthropic")["ok"]
    br.write_record(rec)
    return key, model, rec


# ── W2015 (N08, P7.15) and FU-2132 ─────────────────────────────────────────────────────────────────────────────────
def test_w2015_the_runbook_names_the_owners_steps_in_order_and_switches_nothing():
    """P7.15 clause 1: docs/DEPLOYMENT.md's runbook gives the eight steps in order (eligibility and role, the linked
    organisation, a workspace per purpose with its spend limit, auto-reload off and purchased balance zero, the key in
    the secret store, the role's model setting, the balance record, the ceiling), then the pre-flight, the first live
    run's refusals and the reconciliation; it sets no switch, names no model, host or address, and the one list is
    named."""
    dep = (ROOT / "docs" / "DEPLOYMENT.md").read_text(encoding="utf-8")
    sec = dep.split("## The Owner's activation runbook (W2015, P7.15)", 1)[1].split("\n## ", 1)[0]
    steps = re.findall(r"(?m)^(\d)\. (.+)$", sec)
    assert [n for n, _ in steps] == [str(i) for i in range(1, 9)], steps
    words = ("Eligibility and role", "The linked organisation", "A workspace of its own per purpose",
             "Auto-reload off and the purchased balance zero", "The key in the secret store",
             "The role's model setting", "The balance record entered", "The ceiling set")
    assert [s.startswith(w) for (_, s), w in zip(steps, words)] == [True] * 8, steps
    for w in ("scripts/organism_preflight.py", "REFUSED", "sets nothing", "--max-exposure", "reconcile-window",
              "whatever it is", "docs/BEFORE_PUBLIC_RELEASE.json", "/api/v1/organism/gateway-pacing"):
        assert w in sec, w
    assert not re.search(r"(?i)\b(?:" + "|".join(FIVE) + r")\s*=\s*(?:true|1|on)\b", sec), "the runbook sets a switch"
    assert not re.search(r"https?://|\b\d{1,3}(?:\.\d{1,3}){3}\b|\b[a-z0-9-]+\.(?:com|org|net|io|ai|uk)\b", sec)
    assert not re.search(r"(?i)\b(?:claude|gpt|opus|sonnet|haiku)[-\w.]*\d", sec), "the runbook names a model"


def test_w2015_the_preflight_refuses_with_any_check_unmet_and_sets_nothing(data_root, monkeypatch):
    """P7.15 clause 2 and ACCEPT 1: with nothing set up every check that needs the Owner is unmet, it exits 1 and sets
    nothing (the data root and the environment are as they were); with each local step done (made-up, in this
    process) every check is met; each step undone again is named; it reads no variable but its own three, imports no
    network library, and the stop is proved on a copy outside the data root."""
    env0 = dict(os.environ)
    before = _tree_digest(data_root)
    got = pf.run("development_principal", now=NOW)
    assert got["green"] is False and {"settings.switch", "settings.key_present", "settings.key_well_formed",
                                       "settings.model_named", "record.whole", "record.binding"} <= set(got["unmet"])
    assert {"stop.works", "stop.record", "ledger.readable", "registers.whole", "registers.use_permitted",
            "registers.current"}.isdisjoint(got["unmet"]), got["unmet"]
    out = io.StringIO()
    with redirect_stdout(out):
        assert pf.main([]) == 1
    assert "REFUSED" in out.getvalue() and all(s in out.getvalue() for s in pf.CONSOLE_ONLY)
    assert _tree_digest(data_root) == before and dict(os.environ) == env0, "the pre-flight set something"
    # every local step done (made-up figures, this process only)
    key, model, rec = _green(monkeypatch, data_root)
    assert (data_root / "spend" / "balance_record.json").exists(), "the made-up record is not in this test's root"
    before = _tree_digest(data_root)
    got = pf.run("development_principal", now=NOW)
    assert got["green"] is True and got["unmet"] == [], [c for c in got["checks"] if not c["ok"]]
    assert _tree_digest(data_root) == before, "the green pre-flight wrote into the data root"
    assert not (data_root / "organism_suspension.json").exists()
    from agentic_core.ops import mode as _mode
    from agentic_core.organism import loop_stop as _ls
    assert _ls.record_path() == _mode.record_path() == data_root / _mode.RECORD_NAME, "the stop's copy was left in place"
    #  review 2: the stop is proved in a process of its own, never by rebinding the record's path in this one (the live
    #  refusal runs the pre-flight inside the server's replay job, where a stop the Owner makes meanwhile must reach the
    #  real record): with this process's stop refusing to run, the proof still holds
    def _no_stop_here(*_a, **_k):
        raise AssertionError("the pre-flight wrote a stop in the calling process")
    _real_stop = _ls.stop
    monkeypatch.setattr(_ls, "stop", _no_stop_here)
    assert "stop.works" not in pf.run("development_principal", now=NOW)["unmet"], "the stop's proof ran in this process"
    monkeypatch.setattr(_ls, "stop", _real_stop)
    # each undone is named
    from agentic_core.ai import balance_record as br
    for k, v, cid in (("purchased_balance_zero", "no", "record.attestations"), ("ceiling", 0, "record.ceiling"),
                      ("expiry", "2026-12-01", "record.expiry"),
                      ("bindings", {}, "record.binding")):
        br.write_record({**rec, k: v})
        assert cid in pf.run("development_principal", now=NOW)["unmet"], cid
    br.write_record(rec)
    assert "record.fresh" in pf.run("development_principal", now=NOW + datetime.timedelta(days=30))["unmet"]
    assert "registers.current" in pf.run("development_principal", now=NOW + datetime.timedelta(days=400))["unmet"]
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-key " + key[-20:])
    assert "settings.key_well_formed" in pf.run("development_principal", now=NOW)["unmet"]
    monkeypatch.setenv("ANTHROPIC_API_KEY", key)
    monkeypatch.setenv(SWITCH, "false")
    assert pf.run("development_principal", now=NOW)["unmet"] == ["settings.switch"]
    monkeypatch.setenv(SWITCH, "true")
    from agentic_core.organism import loop_stop as ls
    ls.stop("a made-up stop for the guard", "guard", via="command")
    assert pf.run("development_principal", now=NOW)["unmet"] == ["stop.loop_running"]
    # the census: its own three variables only, read through one function; no network import; nothing set
    src = (ROOT / "scripts" / "organism_preflight.py").read_text(encoding="utf-8")
    assert src.count("os.environ") == 1 and "os.environ.get(name)" in src and "getenv" not in src
    assert not re.search(r"[\"']CLOUD_DEV_AGENTS[\"']", src) and not re.search(r"os\.environ\[[^\]]+\]\s*=|setenv|putenv", src)
    assert not (_imports(ROOT / "scripts" / "organism_preflight.py") & NETWORK)
    with pytest.raises(KeyError):
        pf._env("CLOUD_DEV_AGENTS")


def test_w2015_the_preflight_never_prints_stores_or_returns_a_secret_or_a_model(data_root, monkeypatch):
    """Review (secrets in pre-flight): the key is reported by presence and shape only; neither it, any 12 characters of
    it, nor the planted CLOUD_DEV_AGENTS value reaches the output, the returned record or the data root; the model's
    name is never printed."""
    key, model, _rec = _green(monkeypatch, data_root)
    agents = "cloud-dev-agents-planted-" + uuid.uuid4().hex
    monkeypatch.setenv("CLOUD_DEV_AGENTS", agents)
    for argv in ([], ["--json"], ["--role", "runtime_small"], ["--role", "runtime_small", "--json"]):
        out = io.StringIO()
        with redirect_stdout(out):
            pf.main(argv)
        said = out.getvalue()
        assert agents not in said and model not in said, argv
        assert not any(key[i:i + 12] in said for i in range(len(key) - 11)), ("a part of the key was printed", argv)
    rec = json.dumps(pf.run("development_principal", now=NOW))
    assert not any(key[i:i + 12] in rec for i in range(len(key) - 11)) and model not in rec and agents not in rec
    stored = "".join(p.read_text(encoding="utf-8", errors="replace") for p in data_root.rglob("*") if p.is_file())
    assert key not in stored and agents not in stored


def _copy_unwritable(monkeypatch):
    """The stop's copy cannot be written (a full or unwritable temporary folder), in this process only."""
    from agentic_core import config as _c
    real = _c.atomic_write_json

    def refuse(path, *a, **k):
        if "w2015_stop_" in str(path):
            raise OSError("a made-up unwritable copy")
        return real(path, *a, **k)
    monkeypatch.setattr(_c, "atomic_write_json", refuse)


def test_w2015_r1_the_stop_proof_never_reserves_in_the_real_ledger_when_its_copy_is_not_written(data_root, monkeypatch):
    """G43 review 1: with the copy of the suspension record not written, the stop is unproved and the ledger is never
    asked; before the fix the ledger was asked anyway and, for a use the register permits under the declared class,
    admitted a reservation in the real money ledger (the pre-flight that "sets nothing" wrote a reservation)."""
    from agentic_core.ai import data_class as dc
    _green(monkeypatch, data_root)
    _copy_unwritable(monkeypatch)
    before = _tree_digest(data_root)
    with dc.declared_exactly("repository_text"):
        got = pf.run("development_principal", now=NOW)
        assert _tree_digest(data_root) == before, "the pre-flight wrote into the data root (a reservation in the ledger)"
        assert got["green"] is True, got["unmet"]      # the proof runs in a child, where the copy is written
        assert pf._prove_stop_on_copy() is False       # in this process, where the copy is not written: unproved
    assert _tree_digest(data_root) == before, "the unproved stop asked the real ledger, and it admitted a reservation"


def test_w2015_r1_the_stop_proof_never_swaps_the_suspension_record_in_the_callers_process(data_root, monkeypatch):
    """G43 review 1: replay.live_refusal runs the pre-flight inside a loop_replay job, in the server's process, where the
    Owner's stop is served. Before the fix the proof swapped loop_stop.record_path in that process, so a stop the Owner
    made at that moment went to the copy and was lost with it. Every use of the stop or the ledger in this process now
    sees the one suspension record, and the stop is still proved (in a child process)."""
    from agentic_core.ai import spend_ledger as sl
    from agentic_core.organism import loop_stop as ls
    _green(monkeypatch, data_root)
    real_path, seen = ls.record_path, []

    def watch(fn):
        def inner(*a, **k):
            seen.append(ls.record_path is real_path)
            return fn(*a, **k)
        return inner
    monkeypatch.setattr(ls, "stop", watch(ls.stop))
    monkeypatch.setattr(ls, "refuses_use", watch(ls.refuses_use))
    monkeypatch.setattr(sl, "reserve", watch(sl.reserve))
    got = pf.run("development_principal", now=NOW)
    assert all(seen), "the suspension record's path was swapped in the caller's process"
    assert got["green"] is True and "stop.works" not in got["unmet"]
    assert ls.record_path is real_path


def test_w2015_the_live_run_cannot_start_while_red_and_the_reconciliation_records_any_difference(data_root, monkeypatch):
    """P7.15 clause 3's refusals and ACCEPT 2-3: a live replay is refused while the pre-flight is red (naming the unmet
    checks), without the Owner's maximum exposure, and in this tree always after that (the live run is the Owner's
    act); no live client is wired; the reconciliation against the Console's figure records its difference whatever it
    is (positive, zero), and refuses only a figure that is not a whole number or an empty window."""
    from agentic_core.ai import spend_ledger as sl
    from agentic_core.ai import transcript_client as tc
    from agentic_core.sandbox import replay
    said = replay.live_refusal()
    assert said.startswith(tc.LIVE_REFUSED) and "the pre-flight is red" in said and "settings.switch" in said
    green = lambda: {"green": True, "unmet": []}   # noqa: E731
    assert pf.live_refusal(None, preflight=green) == pf.NO_EXPOSURE
    assert pf.live_refusal(0, preflight=green) == pf.NO_EXPOSURE
    assert pf.live_refusal(5_000_000, preflight=green) == pf.LIVE_HELD
    with pytest.raises(tc.Refused):
        tc.live({})
    src = (ROOT / "agentic_core" / "sandbox" / "replay.py").read_text(encoding="utf-8")
    assert src.count('if role == "live":') == 3 and src.count("raise Refused(live_refusal(") == 3
    start, end = NOW - datetime.timedelta(hours=2), NOW
    a = sl.reconcile_window(1_250_000, start, end, "the first live run")
    b = sl.reconcile_window(0, start, end)
    assert a["ok"] and b["ok"] and a["difference"] == 1_250_000 and b["difference"] == 0
    assert sl.reconcile_window(-1.5, start, end)["ok"] is False and sl.reconcile_window(1, end, start)["ok"] is False
    rows = [json.loads(x) for x in sl.reconciliations_path().read_text(encoding="utf-8").splitlines()]
    assert [r["difference"] for r in rows] == [1_250_000, 0] and all(r["kind"] == "window-reconciliation" for r in rows)
    from agentic_core.ai import balance_record as br
    out = io.StringIO()
    with redirect_stdout(out):
        assert br.main(["reconcile-window", "1.5", "--from", "2026-12-13T10:00:00Z", "--to", "2026-12-13T12:00:00Z",
                        "--from-console"]) == 0
    assert json.loads(out.getvalue())["difference"] == 1_500_000
    with pytest.raises(SystemExit):
        br.main(["reconcile-window", "1", "--from", "2026-12-13T10:00:00Z", "--to", "2026-12-13T12:00:00Z"])


def test_fu2132_the_gateways_wait_record_is_an_administrators_read_and_the_caps_run_reads_it_over_http(
        data_root, monkeypatch):
    """FU-2132 ACCEPT: GET /api/v1/organism/gateway-pacing serves the gateway's wait record (the router mounted behind
    require_admin); scripts/release_caps_measure.py reads it over HTTP before and after a run and keeps what the run
    cost in pacing apart from every route's time; a route that does not answer is said as not read."""
    from fastapi.testclient import TestClient
    from agentic_core.ai import gateway
    from agentic_core.app_mvp import app
    client = TestClient(app)
    r = client.get("/api/v1/organism/gateway-pacing")
    assert r.status_code == 200 and set(r.json()["pacing"]) >= {"rpm", "calls", "waited", "slept_s", "in_limiter_s"}
    assert r.json()["said"] == gateway.PACING_SAID
    app_src = (ROOT / "agentic_core" / "app_mvp.py").read_text(encoding="utf-8")
    assert "app.include_router(spend_ledger_api.router, dependencies=[_Depends(_require_admin)])" in app_src
    sys.path.insert(0, str(ROOT / "scripts"))
    import release_caps_measure as rcm
    import urllib.request

    class _Answer:
        def __init__(self, resp):
            self._r = resp

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return self._r.content

    asked = []

    def urlopen(req, timeout=30):
        asked.append(req.full_url)
        return _Answer(client.get("/" + req.full_url.split("://", 1)[1].split("/", 1)[1]))
    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    read = rcm._http_pacing("http://the-platform")
    first = read()
    assert first is not None and set(first) >= set(rcm.PACING_FIGURES)
    after = rcm.pacing_between(read)
    rec = rcm.measure(lambda p: (200, 0.001), lambda: None, after, routes=("/health",), rounds=1, callers=(1,),
                      today="2026-12-13")
    assert rec["gateway_pacing"]["read_from"] == rcm.PACING_ROUTE and rec["gateway_pacing_said"] is None
    assert set(rec["gateway_pacing"]["during_the_run"]) == set(rcm.PACING_FIGURES)
    assert "not part of a route's time" in rec["pacing_apart"] and asked[-1].endswith(rcm.PACING_ROUTE)

    def refused(req, timeout=30):
        raise OSError("refused")
    monkeypatch.setattr(urllib.request, "urlopen", refused)
    none = rcm.measure(lambda p: (200, 0.001), lambda: None, rcm.pacing_between(rcm._http_pacing("http://x")),
                       routes=("/health",), rounds=1, callers=(1,), today="2026-12-13")
    assert none["gateway_pacing"] is None and none["gateway_pacing_said"] == rcm.PACING_NOT_READ


def test_w2015_i20_one_activation_and_release_list_every_item_open_and_no_second_list():
    """Integration I20: the activation items, the regulatory items and the supply-chain items are rows of the one list
    docs/BEFORE_PUBLIC_RELEASE.json; every item is open (no round signs one off); the about names the manifest as an
    additional refusal, never a second list; no other activation or release list file exists; release_gate refuses."""
    from agentic_core import holds as H
    bpr = _j("docs/BEFORE_PUBLIC_RELEASE.json")
    kinds = {i.get("kind") for i in bpr["items"]}
    assert kinds == {None, "supply_chain", "regulatory", "activation"}, kinds
    assert all(i["status"] == "open" for i in bpr["items"]), "an item is signed off by a round"
    acts = [i for i in bpr["items"] if i.get("kind") == "activation"]
    assert len(acts) == 2 and all("the Owner's dated record" in i["condition"] for i in acts)
    assert "ONE ACTIVATION AND RELEASE LIST" in bpr["about"] and "never a second list" in bpr["about"]
    assert not [p.name for p in (ROOT / "docs").rglob("*.json") if re.search(r"(?i)activation|launch_list", p.name)]
    gate = H.release_gate()
    assert gate["refused"] is True and {i.get("kind") for i in gate["before_public_release"]} >= {
        "regulatory", "activation"}


# ── W2809 (V12, P13.16) and W2818's release rows ───────────────────────────────────────────────────────────────────
def test_w2809_no_row_is_not_required_from_absence_each_kind_has_a_row_and_unresolved_rows_keep_their_items(tmp_path):
    """P13.16 ACCEPT 1-3: the register checks clean; a row "not required" (as a status or in its words), resolved
    without the Owner's dated record or without a dated primary source, claiming compliance, or naming an unknown
    source is refused; removing the row of any required kind (each money kind, Care's medical purpose, children's
    online safety, data protection, Law's reserved activities) is found; an unresolved row's item missing or signed
    off is found; items are only ever added."""
    doc, src, bpr = _j("docs/REGULATORY_APPLICABILITY.json"), _j("docs/SOURCES.json"), _j("docs/BEFORE_PUBLIC_RELEASE.json")
    assert rr.problems(doc, src, bpr) == []
    assert all(r["status"] == "unresolved" for r in doc["rows"]), "a round resolved a row"
    assert rr.main(["--check"]) == 0

    def with_row(i, **kw):
        d = json.loads(json.dumps(doc))
        d["rows"][i].update(kw)
        return d
    assert any("never 'not required'" in p for p in rr.problems(with_row(0, status="not required"), src, bpr))
    assert any("'not required'" in p for p in rr.problems(with_row(0, note="this is not required here"), src, bpr))
    assert any("'not required'" in p for p in rr.problems(with_row(0, note="Not applicable to us"), src, bpr))
    resolved = with_row(6, status="resolved-by-professional")
    assert any("without the Owner's dated record" in p for p in rr.problems(resolved, src, bpr))
    rec = {"kind": "a solicitor's written answer", "digest": "a" * 64, "on": "2026-12-20"}
    ok = with_row(6, status="resolved-by-professional", owner_record=rec)
    assert rr.problems(ok, src, bpr) == [], "a dated source and the Owner's record resolve a row"
    #  CHANGED ON PURPOSE (merged round G76, landed 2026-12-23): row 2 (the data protection fee) now has a dated source
    #  from the Owner's read of 22 Dec, so the undated plant is row 7 (simulated WST), whose source is still unread
    #  CHANGED ON PURPOSE (Owner's reading sitting, 2026-12-26): every row now names a dated source, so the undated
    #  plant is row 7 with its sources taken away
    undated = with_row(7, status="not-identified", owner_record=rec, sources=[])
    assert any("without a dated primary source" in p for p in rr.problems(undated, src, bpr))
    assert any("claims compliance" in p for p in rr.problems(with_row(0, note="the platform is compliant"), src, bpr))
    assert any("not a row of docs/SOURCES.json" in p for p in rr.problems(with_row(0, sources=["no-such"]), src, bpr))
    assert set(rr.REQUIRED_COVERS) >= {f"money:{k}" for k in ("simulated-wst", "subscription", "marketplace", "custody",
                                                              "investment", "tokenisation", "swf")} | {
        "care:medical-purpose", "children:online-safety", "data-protection", "law:reserved-activities"}
    for cover in rr.REQUIRED_COVERS:
        cut = {**doc, "rows": [r for r in doc["rows"] if cover not in r["covers"]]}
        assert f"no row covers {cover}" in rr.problems(cut, src, None), cover
    gone = {**bpr, "items": [i for i in bpr["items"] if i["what"] != doc["rows"][0]["release_item"]]}
    assert any("its item is not in" in p for p in rr.problems(doc, src, gone))
    signed = {**bpr, "items": [dict(i, status="signed off") if i["what"] == doc["rows"][0]["release_item"] else i
                               for i in bpr["items"]]}
    assert any("not an open regulatory item" in p for p in rr.problems(doc, src, signed))
    # narrowing only
    p = tmp_path / "bpr.json"
    keep = {"what": "an unrelated item", "status": "signed off"}
    p.write_text(json.dumps({**bpr, "items": [i for i in bpr["items"] if i.get("kind") != "regulatory"] + [keep]}),
                 encoding="utf-8")
    assert rr.add_items(doc, p) == len(doc["rows"]) and rr.add_items(doc, p) == 0
    again = json.loads(p.read_text(encoding="utf-8"))
    assert keep in again["items"] and rr.problems(doc, src, again) == []
    # information, not advice; claims nothing; names no person or host
    assert "not advice" in doc["about"] and "claims nothing" in doc["about"]
    assert not re.search(r"https?://|@", json.dumps(doc["rows"]))


def test_w2809_release_rows_for_children_money_and_religion_stay_gated_by_their_lists_and_the_owners_record():
    """The review (release rows for children, money and religion): no hold is released; every child, money and
    religious-delivery hold stays refused by release_gate, by its list and by the Owner's dated record (none in the
    tree); each such hold also waits on the new regulatory items (an item naming no hold holds every hold), and no
    regulatory or activation item can release anything: removing them all leaves every hold exactly as gated."""
    from agentic_core import holds as H
    reg = H.rows()
    child_money_religion = [h for h, r in reg.items() if H.stays_held(r) or H.religious_delivery(r)
                            or "money" in r["what"].lower() or "wst" in r["what"].lower()]
    assert len(child_money_religion) >= 20
    assert all(H.released(h) is False for h in reg) and not any(r.get("released_on") for r in reg.values())
    refusals = ag.hold_release_refusals(child_money_religion)
    #  CHANGED ON PURPOSE (G123, P18.14 clause 3): a row that does not touch every hold has its item scoped to its
    #  holds; only the every-hold rows' items still name no hold (the scoped items' refusals are each hold's own, below)
    for r in _j("docs/REGULATORY_APPLICABILITY.json")["rows"]:
        w = rr.release_item(r)["what"]
        assert (f"an item that names no hold is not signed off: {w}" in refusals) is r["every"], w
    for h in child_money_religion:
        assert any(x.startswith(h) for x in refusals), h
    sch = _j("docs/SCHOLAR_REVIEW_LIST.json")
    assert all(i["status"] == "awaiting scholar" for i in sch["items"])


# ── W2823 (V13, P13.23) ────────────────────────────────────────────────────────────────────────────────────────────
def test_w2823_each_meta_plant_is_caught_by_its_own_guard_in_a_copy_never_in_the_tree(tmp_path):
    """P13.23 ACCEPT 1-2: selfcheck makes every meta-plant (P13.23's four: an empty slice accepted, gate B fed a log
    missing a claimed route, a fingerprint mismatch accepted, a holdout file in the sandbox; and gate B's and the
    answer files' patched forms) in a copy outside the repository, and each is caught by its own guard with its
    control holding; a meta-plant that breaks nothing is reported missed; a copy inside the repository is refused; the
    tree is unchanged and no patched line is in any tracked file."""
    before = {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in ac.SELFCHECK_FILES}
    got = ac.selfcheck(into=tmp_path / "sc")
    assert got["ok"] is True, [p for p in got["plants"] if not p["caught"]]
    ids = [p["id"] for p in got["plants"]]
    assert {"completeness-accepts-an-empty-slice", "gate-b-fed-a-log-missing-a-claimed-route",
            "fingerprint-mismatch-accepted", "a-holdout-file-inside-the-sandbox"} <= set(ids) and len(ids) == 6
    assert all(p["control_holds"] for p in got["plants"])
    assert before == {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in ac.SELFCHECK_FILES}
    with pytest.raises(ValueError):
        ac.selfcheck(into=ROOT / "data" / "w2823_copy")
    tracked = subprocess.run(["git", "ls-files", "scripts", "agentic_core"], cwd=ROOT, capture_output=True,
                             text=True, timeout=60).stdout.split()
    texts = {f: (ROOT / f).read_text(encoding="utf-8", errors="replace") for f in tracked if f.endswith(".py")}
    for p in ac.META_PLANTS:
        if p["kind"] != "patch":
            continue
        find = "".join(p["find"])
        assert texts[p["file"]].count(find) == 1, p["id"]
        assert [f for f, t in texts.items() if find in t] == [p["file"]], p["id"]
        assert not [f for f, t in texts.items() if "".join(p["replace"]) in t], p["id"]
    harmless = dict(ac.META_PLANTS[0], id="a-plant-that-breaks-nothing", replace=("            if _exercised(r) ",
                                                                                  "== 0 :"))
    miss = ac.selfcheck(plants=[harmless], into=tmp_path / "sc2")
    assert miss["ok"] is False and miss["plants"][0]["caught"] is False and "MISSED" in miss["plants"][0]["said"]
    gone = dict(ac.META_PLANTS[0], find=("no such ", "line"))
    with pytest.raises(ValueError):
        ac.selfcheck(plants=[gone], into=tmp_path / "sc3")


# ── W2814 (V13, P13.14) ────────────────────────────────────────────────────────────────────────────────────────────
def _synthetic_run(commit):
    return {"measured_commit": commit, "end_marker": "x", "configurations": {
        "floor": {"ran": True, "run_id": "r1", "slices": [{"region": "entities", "status": "ok"}]},
        "local_model": {"ran": False, "why_not": "the local model is not installed on this made-up machine"}}}


def test_w2814_a_changed_file_makes_its_slices_stale_and_a_stale_entry_fails_gate_d(tmp_path, monkeypatch):
    """P13.14 ACCEPT 1-2: the table maps a changed product file to its slices (a slice's router module or page folder,
    a rule, else every slice; a test or plan file none); a mark is appended to a hash chain (a changed mark breaks
    it); gate D refuses a configuration whose run measured the marked commit, naming the slice and the file, and is
    unchanged for another commit; `mark` reads a real diff; there is no scheduled job."""
    sl = _j("docs/AUDIT_SLICES.json")
    for s in sl["slices"]:
        for m in s["modules"]:
            f = m.replace(".", "/") + ".py"
            if (ROOT / f).exists():
                got = st.slices_for(f)
                assert got == st.EVERY or s["id"] in got, (f, got)
    assert st.slices_for("agentic_core/api/vsb.py") == ["entities"]
    assert st.slices_for("apps/workstation-superapp/src/components/NoSuch.tsx") == st.EVERY
    assert st.slices_for("agentic_core/holds.py") == st.EVERY
    assert st.slices_for("integration_tests/test_g43_launch.py") == [] == st.slices_for("docs/FOLLOWUPS.json")
    assert st.slices_for("apps/workstation-superapp/src/pages/children/X.tsx") == ["quran-children-and-scholar"]
    assert st.check(st.load()) == [] and st.load()["marks"] == [], "a stale mark is in the tree before the audit"
    doc = {"marks": []}
    c1, c2 = "1" * 40, "2" * 40
    st.append(doc, c1, c2, "agentic_core/api/vsb.py", ["entities"], "G43", "2026-12-13")
    st.append(doc, c1, c2, "agentic_core/holds.py", st.EVERY, "G43", "2026-12-13")
    assert st.check(doc) == []
    bad = json.loads(json.dumps(doc))
    bad["marks"][0]["file"] = "agentic_core/api/law.py"
    assert any("chain is broken" in p for p in st.check(bad))
    said = st.stale_refusals(c1, ["entities", "law"], doc)
    assert len(said) == 2 and "slice entities" in said[0] and "agentic_core/api/vsb.py" in said[0]
    assert st.stale_refusals(c2, ["entities"], doc) == []
    assert "not whole" in st.stale_refusals(c1, ["entities"], bad)[0]
    census = {"slices": [{"id": "entities", "routes": [], "pages": []}]}
    marked = ag.gates(_synthetic_run(c1), census, {}, [], {"items": []}, stale_marks=doc)
    clean = ag.gates(_synthetic_run(c1), census, {}, [], {"items": []}, stale_marks={"marks": []})
    d1, d0 = marked["configurations"]["floor"]["D"], clean["configurations"]["floor"]["D"]
    assert d1["state"] == ag.NOT_QUALIFIED and any("is stale" in r for r in d1["reasons"])
    assert not any("is stale" in r for r in d0["reasons"])
    # `mark` on a real diff, into a temporary marks file
    marks = tmp_path / "STALE_MARKS.json"
    marks.write_text(json.dumps({"about": "t", "marks": []}), encoding="utf-8")
    monkeypatch.setattr(st, "MARKS", marks)
    out = io.StringIO()
    with redirect_stdout(out):
        assert st.main(["mark", "--base", "HEAD~1", "--head", "HEAD", "--by", "G43"]) == 0
        assert st.main(["mark", "--base", "HEAD~1", "--by", "someone"]) == 2
    assert st.check(json.loads(marks.read_text(encoding="utf-8"))) == []
    src = (ROOT / "scripts" / "assurance_stale.py").read_text(encoding="utf-8")
    assert not re.search(r"(?i)\bcron|schedule\(|while True", src)
    wf = "".join(p.read_text(encoding="utf-8") for p in (ROOT / ".github").rglob("*.yml"))
    assert "assurance_stale" not in wf, "a scheduled job runs the staleness marks"


# ── W2820a, W2821a (V08a): the record-makers and the Owner briefing ────────────────────────────────────────────────
def _computed():
    return {"heading": ag.HEADING, "measured_commit": "1" * 40, "configurations": {
        "floor": {"A": {"state": "pass", "reasons": []},
                  "B": {"state": "pass", "reasons": [], "observed": {"GET /api/v1/x": "E3: in the run's own request log"}},
                  "C": {"state": "pass", "reasons": []}, "D": {"state": "qualified", "reasons": []}},
        "local_model": {"D": {"state": ag.NOT_QUALIFIED, "reasons": ["not qualified (not run: made up)"]}}},
        "E": {"state": "fail", "reasons": ["no current release manifest of the Owner's names a configuration"]}}


def test_w2820a_the_report_writes_a_new_file_and_refuses_a_state_beyond_its_class(tmp_path):
    """P13.20 and P13.21 on a synthetic record: report writes gates A-E per configuration, the coverage matrix, the
    harm slices' two-assessor estimate and the completion states with their minimum classes to a NEW file; a state
    written reached below its class, commercial release without the Owner's record or with the register unresolved,
    or FU-1990 written otherwise than conditional, is refused with nothing written; it never writes over a file or a
    ledger edition, and the pinned editions stay byte-identical."""
    census = {"slices": [{"id": "entities", "routes": ["GET /api/v1/x", "GET /api/v1/y"], "pages": []}]}
    run = {"configurations": {"floor": {"slices": [{"region": "economy", "findings_a": [{"reason": "typed-figure",
                                                                                         "text": "GET /api/v1/a"}],
                                                    "findings_b": [{"reason": "typed-figure", "text": "GET /api/v1/a"}]}]}}}
    out = ag.report(_computed(), census, run, {}, tmp_path / "q.md")
    text = out.read_text(encoding="utf-8")
    for w in (ag.REPORT_HEADING, "floor gate D: qualified", "gate E: fail", "| entities | 2 | 1 observed | not run |",
              "floor:economy", ag.FU_1990, "autonomous verification: not reached; minimum: E5"):
        assert w in text, w
    with pytest.raises(ValueError):
        ag.report(_computed(), census, run, {}, out)
    for name in ("VISION_FIDELITY_LEDGER.md", "VISION_FIDELITY_LEDGER_v18.md"):
        with pytest.raises(ValueError):
            ag.report(_computed(), census, run, {}, tmp_path / name)
    with pytest.raises(ValueError):
        ag.report(_computed(), census, run, {}, ROOT / "docs" / "VISION_FIDELITY_LEDGER_v16.md")
    reached = lambda c, **kw: {"reached": True, "evidence_class": c, "evidence": "docs/x.json", **kw}  # noqa: E731
    for name, minimum in ag.COMPLETION_STATES.items():
        if minimum == "E0":
            continue
        below = ag.CLASS_ORDER[ag.CLASS_ORDER.index(minimum) - 1]
        assert any(name in p for p in ag.state_refusals({name: reached(below)})), name
        assert ag.state_refusals({name: reached(minimum)}) == [], name
        p = tmp_path / f"{name}.md"
        with pytest.raises(ValueError):
            ag.report(_computed(), census, run, {name: reached(below)}, p)
        assert not p.exists()
    assert any("without the Owner's release record" in p for p in ag.state_refusals(
        {"commercial_release": reached("E7")}, {"rows": []}))
    assert any("unresolved" in p for p in ag.state_refusals(
        {"commercial_release": reached("E7", owner_release_record="b" * 64)}))
    assert ag.state_refusals({"commercial_release": reached("E7", owner_release_record="b" * 64)},
                             {"rows": [{"id": "x", "status": "resolved-by-professional"}]}) == []
    assert ag.state_refusals({"fu_1990": "unconditional"}) and ag.state_refusals({"fu_1990": "conditional"}) == []
    assert ag.state_refusals({"made_up_state": reached("E7")})
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "ledger_blobs.py")], cwd=ROOT, capture_output=True,
                       text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr


def test_w2821a_the_briefing_is_plain_names_no_organisation_and_no_figure_without_its_source(tmp_path):
    """P13.15 ACCEPT 1 and the briefing template's rules: rendered from the registers it has no problem; a figure with
    no dated source or Owner's record is never written (an entry without one says to be quoted, its figure dropped); a
    planted figure, organisation or compliance claim in the template is found; it imports no network library; it
    writes only a new file; the register's professionals name a role, never an organisation."""
    text = ob.build("2026-12-13")
    assert ob.problems(text) == []
    assert ob.AI_COST in text and "to be quoted" in text and "another model's unsourced estimate" in text
    tmpl = ob.TEMPLATE.read_text(encoding="utf-8")
    assert not ob.FIGURE.search(tmpl) and not ob.ORGANISATION.search(tmpl) and not ob.CLAIM.search(tmpl)
    costs = ob._read(ob.COSTS)
    costs["entries"].append({"what": "a made-up quote", "figure": "£999"})
    costs["entries"].append({"what": "a made-up dated one", "figure": "£12", "source": {"kind": "owner record",
                                                                                       "on": "not a day"}})
    lines = ob.cost_lines(costs, _j("docs/SOURCES.json"))
    assert not any("£999" in ln or "£12" in ln for ln in lines) and sum("to be quoted" in ln for ln in lines) >= 3
    for plant, why in (("It costs £99 a month.", "a figure"), ("Ask Ofcom.", "an organisation"),
                       ("Write to Smith Solicitors.", "an organisation"), ("The product is compliant.", "claims")):
        assert any(why in p for p in ob.problems(text + "\n" + plant + "\n")), plant
    assert not (_imports(ROOT / "scripts" / "owner_briefing.py") & NETWORK)
    assert not (_imports(ROOT / "scripts" / "regulatory_register.py") & NETWORK)
    assert not (_imports(ROOT / "scripts" / "assurance_stale.py") & NETWORK)
    out = tmp_path / "briefing.md"
    with redirect_stdout(io.StringIO()):
        assert ob.main(["render", "--out", str(out), "--date", "2026-12-13"]) == 0
        assert ob.main(["render", "--out", str(out), "--date", "2026-12-13"]) == 2
    assert out.read_text(encoding="utf-8") == text
    for r in _j("docs/REGULATORY_APPLICABILITY.json")["rows"]:
        assert not ob.ORGANISATION.search(r["professional"]), r["id"]


def test_w2015_fu2624_a_replay_places_the_helpers_its_landed_guard_added_and_only_those(tmp_path):
    """FU-2624 (riding W2015: the first live run is replay cases only): a landed guard that calls a helper its own round
    added is placed with that helper (and the helpers it calls), before it; a helper the commit before the fix already
    holds is not placed again; a case whose spine has no such guard reads as not readable."""
    from agentic_core.sandbox import replay
    repo = tmp_path / "r"
    (repo / "integration_tests").mkdir(parents=True)

    def commit(text, msg):
        (repo / "integration_tests" / "test_mvp_spine.py").write_text(text, encoding="utf-8")
        subprocess.run(["git", "add", "-A"], cwd=repo, check=True, capture_output=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=", "commit", "-qm", msg], cwd=repo,
                       check=True, capture_output=True)
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True, capture_output=True)
    old = "def _held_before():\n    return 1\n"
    before = commit(old, "before")
    fixed = (old + "\n\ndef _inner_added():\n    return 2\n\n\ndef _added_by_the_fix():\n    return _inner_added()\n\n\n"
             "def _never_called():\n    return 3\n\n\n"
             "def test_w9999_the_guard():\n    assert _added_by_the_fix() + _held_before() == 3\n")
    fix = commit(fixed, "fix")
    case = {"guard": {"prefix": "test_w9999_", "fix_commit": fix}, "commit_before_fix": before}
    got = replay.guard_source(case, tree=repo)
    assert got is not None and got.index("def _inner_added") < got.index("def _added_by_the_fix") < got.index(
        "def test_w9999_the_guard")
    assert "def _held_before" not in got and "def _never_called" not in got
    assert replay.guard_source({"guard": {"prefix": "test_w8888_", "fix_commit": fix}, "commit_before_fix": before},
                               tree=repo) is None
