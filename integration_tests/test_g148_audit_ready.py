"""G148 (merged round, 2026-12-26): audit readiness, the rows that waited on something outside.

P15.14 (FU-2950): the coding agents' setting names are the pinned releases' own, an agent whose settings are not known
at its pin's version starts nothing, and the box, not a setting, is what stops traffic. P12.10 (FU-3017): the first CI
runs' install-step times. P14.14 (FU-2946): the next protocol revision, not published, read again at the protocol's own
repository. P13.16 (FU-2754): sources read whole only, and nothing entered from a host that refused.

No agent is installed or run and every switch stays off: the one real box runs a made-up probe written here."""
from __future__ import annotations

import dataclasses
import json
import os
import pathlib
import re
import socket
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
FIX = ROOT / "integration_tests" / "fixtures" / "interop" / "acp"
ON = "2026-12-26"
#  names the kit once gave from memory that no pinned release reads (or, the last, not for its own address)
INVENTED = ("OPENCODE_BASE_URL", "CODEX_DISABLE_TELEMETRY", "OPENHANDS_TELEMETRY_DISABLED", "LITELLM_TELEMETRY",
            "OPENAI_BASE_URL")
READ = ("codex_cli", "gemini_cli", "opencode", "openhands")


def _doc(rel):
    return json.loads((ROOT / "docs" / rel).read_text(encoding="utf-8"))


def _fus():
    return {r["id"]: r for r in _doc("FOLLOWUPS.json")["items"]}


@pytest.fixture
def worker(monkeypatch, tmp_path):
    from agentic_core.ops import mode
    monkeypatch.setattr(mode, "record_path", lambda: tmp_path / mode.RECORD_NAME)
    monkeypatch.setenv("WS_LOOP_WORKER", "on")
    monkeypatch.setenv("WS_MACHINE_ROLE", "worker")
    for s in ("WS_CONTAINED", "WS_SANDBOX_BLOCK"):
        monkeypatch.delenv(s, raising=False)
    return tmp_path


# ═══ P15.14 ═══════════════════════════════════════════════════════════════════════════════════════════════════════
def test_g148_p15_14_each_agents_settings_are_its_pinned_releases_own_and_none_is_an_invented_name():
    """L1 every record names the pin's own version and a full commit; Grok Build, with no release to read, has none;
    L2 no name the releases do not have is given, in a name or inside an inline value;
    L3 what each release needs, by the names read in it: the address the stub's, usage reports off, updates off;
    L4 none is handed a key, and none is sent anywhere but the stub."""
    from agentic_core.adapters.agents import kit
    from agentic_core.sandbox import contain
    pins = kit.read_pins()
    assert sorted(n for n, a in kit.AGENTS.items() if a.settings) == list(READ)
    assert kit.AGENTS["grok_build"].settings is None and pins["grok_build"]["status"] == "pending"
    port = 18089
    stub = kit.stub_endpoint(port)
    cfg = {n: kit.stub_config(kit.AGENTS[n], port) for n in kit.AGENTS}
    for n in READ:
        r = kit.AGENTS[n].settings
        assert r.version == pins[n]["version"], n
        assert re.search(r"commit [0-9a-f]{40}; read 2026-12-26$", r.source), n
        assert set(r.needs) == set(kit.NEEDS), n
        assert kit.settings_refusal(kit.AGENTS[n], pins) is None, n
        assert kit.config_refusal(kit.AGENTS[n], cfg[n], port) is None, n
        assert not [k for k in r.env if contain.forbidden_name(k)], n
    for n, c in cfg.items():
        said = json.dumps(c)
        assert not [x for x in INVENTED if re.search(rf"\b{x}\b", said)], (n, said)
    inline = json.loads(cfg["opencode"]["OPENCODE_CONFIG_CONTENT"])
    assert inline["providers"]["ws-stub"]["settings"]["baseURL"] == stub + "/v1"
    assert inline["model"] == "ws-stub/ws-stub" and inline["update"] == "disable" and inline["share"] == "disabled"
    assert cfg["opencode"]["OPENCODE_DISABLE_AUTOUPDATE"] == cfg["opencode"]["OPENCODE_DISABLE_MODELS_FETCH"] == "1"
    assert cfg["gemini_cli"]["GOOGLE_GEMINI_BASE_URL"] == stub
    assert cfg["gemini_cli"]["file"] == {
        "general": {"enableAutoUpdate": False, "enableAutoUpdateNotification": False},
        "privacy": {"usageStatisticsEnabled": False}, "telemetry": {"enabled": False}}
    x = cfg["codex_cli"]["command"]
    assert x["openai_base_url"] == x["model_providers.ws-stub.base_url"] == stub + "/v1"
    assert x["chatgpt_base_url"] == stub and x["model_provider"] == "ws-stub"
    assert x["analytics.enabled"] is x["feedback.enabled"] is x["check_for_update_on_startup"] is False
    assert {x[f"otel.{k}"] for k in ("exporter", "trace_exporter", "metrics_exporter")} == {"none"}
    assert cfg["openhands"]["LLM_BASE_URL"] == stub + "/v1" and cfg["openhands"]["DO_NOT_TRACK"] == "1"
    #  each of them is refused when it says anything else
    for n, bad in (("codex_cli", {"command": dict(x, **{"analytics.enabled": True})}),
                   ("codex_cli", {"command": dict(x, **{"feedback.enabled": True})}),
                   ("codex_cli", {"command": dict(x, **{"otel.metrics_exporter": "statsig"})}),
                   ("codex_cli", {"command": dict(x, chatgpt_base_url="https://provider.invalid")}),
                   ("gemini_cli", {"file": {"privacy": {"usageStatisticsEnabled": True}}}),
                   ("opencode", {"OPENCODE_CONFIG_CONTENT": json.dumps({"telemetry": {"enabled": True}})}),
                   ("opencode", {"OTEL_EXPORTER_OTLP_ENDPOINT": stub}),
                   ("openhands", {"X_TELEMETRY_DISABLED": "0"}),
                   #  G148 review: the off switch itself turned off, or given a word the release does not read as yes
                   ("openhands", {"DO_NOT_TRACK": "0"}), ("openhands", {"DO_NOT_TRACK": "maybe"}),
                   ("openhands", {"X_TELEMETRY_DISABLED": "maybe"}),
                   #  and an update of itself turned back on
                   ("opencode", {"OPENCODE_DISABLE_AUTOUPDATE": "0"}),
                   ("opencode", {"OPENCODE_CONFIG_CONTENT": json.dumps({"update": "auto"})}),
                   ("gemini_cli", {"file": {"general": {"enableAutoUpdate": True}}}),
                   ("codex_cli", {"command": dict(x, check_for_update_on_startup=True)})):
        assert kit.config_refusal(kit.AGENTS[n], dict(cfg[n], **bad), port), (n, bad)


def test_g148_p15_14_an_agent_whose_settings_are_not_known_at_its_pinned_version_starts_nothing(worker, monkeypatch):
    """Every other condition met: a pin moved to another version, a pin naming none, a need not known, a need named and
    not given, and no record at all, are each the refusal said, at the start and before any folder is made."""
    from agentic_core.adapters.agents import kit
    from agentic_core.sandbox import contain
    monkeypatch.setattr(kit.namespace, "availability", lambda: {"available": True, "why": "made up", "bwrap": "bwrap"})
    started = []
    monkeypatch.setattr(contain, "spawn_pipes", lambda *a, **k: started.append(a))
    monkeypatch.setattr(contain, "run_argv", lambda *a, **k: started.append(a))
    monkeypatch.setenv("AGENT_OPENCODE", "true")
    prog = worker / "opencode"
    prog.write_bytes(b"made up\n")
    a = kit.AGENTS["opencode"]
    pin = {"status": "pinned", "version": "v2.6.7", "program_sha256": kit.sha256_file(prog)}

    def why(agent=a, **change):
        return kit.start_refusal(agent, program=prog, pins={"opencode": dict(pin, **change)})
    assert why() is None
    for change in ({"version": "v2.6.8"}, {"version": None}):
        assert "is not known; nothing was started" in why(**change), change
    r = a.settings
    for need in kit.NEEDS:
        for met in (None, (), "", " ", ["address"]):
            bad = dataclasses.replace(a, settings=dataclasses.replace(r, needs=dict(r.needs, **{need: met})))
            assert f"the setting for its {need} is not known" in why(bad), (need, met)
        bad = dataclasses.replace(a, settings=dataclasses.replace(r, needs=dict(r.needs, **{need: ("NO_SUCH",)})))
        assert f"its {need} (NO_SUCH) is not given" in why(bad), need
    assert "not known at any pinned release" in why(dataclasses.replace(a, settings=None))
    assert "not known at any pinned release" in kit.settings_refusal(kit.AGENTS["grok_build"])
    with pytest.raises(kit.Refused, match="is not known"):
        kit.open_acp(a, [str(prog), "acp"], program=prog, copy=worker, work=worker, kit_folder=worker / "k",
                     recording=FIX / "stub_recording.json", pins={"opencode": dict(pin, version="v9")})
    assert started == [] and not (worker / "k").exists()


def test_g148_p15_14_settings_given_on_a_command_line_or_in_a_file_reach_the_agent(tmp_path):
    """Codex CLI's keys go right after its program, one flag each; an argument that would set them again is refused.
    Gemini CLI's file is written into the kit folder and named by the one environment name its release reads."""
    from agentic_core.adapters.agents import kit
    prog = tmp_path / "codex"
    prog.write_bytes(b"made up\n")
    a = kit.AGENTS["codex_cli"]
    got = kit.with_settings(a, [str(prog), "exec", "a question"], prog, 18089)
    keys = kit.stub_config(a, 18089)["command"]
    n = 2 * len(keys)
    assert got[0] == str(prog) and got[1 + n:] == ["exec", "a question"] and set(got[1:1 + n:2]) == {"-c"}
    given = dict(x.split("=", 1) for x in got[2:2 + n:2])
    assert {k: json.loads(v) for k, v in given.items()} == keys
    for over in (["-c", "analytics.enabled=true"], ["-canalytics.enabled=true"], ["--config", "x=1"], ["--config=x=1"]):
        with pytest.raises(kit.Refused, match="over the kit's"):
            kit.with_settings(a, [str(prog), "exec", *over], prog)
    with pytest.raises(kit.Refused, match="does not start"):
        kit.with_settings(a, ["/bin/true"], prog)
    g = kit.AGENTS["gemini_cli"]
    cfg = kit.stub_config(g, 18089)
    env = kit.launch_env(g, cfg, {"folder": str(tmp_path)})
    path = pathlib.Path(env["GEMINI_CLI_SYSTEM_SETTINGS_PATH"])
    assert path.parent == pathlib.Path(os.path.realpath(tmp_path))
    assert json.loads(path.read_text(encoding="utf-8")) == cfg["file"]
    assert "file" not in env and "command" not in env and all(isinstance(v, str) for v in env.values())


PROBE = '''import json, os, socket, sys
def reach(port):
    s = socket.socket(); s.settimeout(3)
    try:
        s.connect(("127.0.0.1", port)); return True
    except OSError:
        return False
    finally:
        s.close()
print("PROBE " + json.dumps({
    "interfaces": sorted(n for _i, n in socket.if_nameindex()),
    "routes": len(open("/proc/net/route").read().splitlines()) - 1,
    "stub": reach(int(os.environ["WS_STUB_PORT"])), "host": reach(int(sys.argv[1]))}))
'''


def test_g148_p15_14_the_box_and_not_a_setting_is_what_stops_traffic(worker, monkeypatch):
    """L1 whatever an agent's settings say, the box it is started in has its own network namespace and never shares the
    host's; L2 IN A REAL BOX (where bubblewrap is present): a program that reads no setting and tries to get out finds
    a loopback interface alone, no route, and no way to a port open on the host's own loopback, while the stub answers."""
    from agentic_core.adapters.agents import kit
    from agentic_core.sandbox import namespace as NS
    assert "--unshare-all" in NS.FLAGS and "--share-net" not in NS.FLAGS
    copy, work, prog = worker / "tree", worker / "env", worker / "prog"
    for d in (copy, work, prog):
        d.mkdir()
    p = prog / "probe.py"
    p.write_text(PROBE, encoding="utf-8")
    deaf = kit.ReleaseSettings(version="made up", source="this test", env={},
                               needs={k: "a made-up program that reads no setting" for k in kit.NEEDS})
    a = kit.Agent("fixture_deaf", "the made-up deaf agent", "cli", "made up", "G148", False, settings=deaf)
    monkeypatch.setenv(a.switch, "true")
    pins = {a.name: {"status": "pinned", "version": "made up", "program_sha256": kit.sha256_file(p)}}
    if not (NS._linux() and NS.bwrap_path() and NS.availability()["available"]):
        pytest.skip("not evaluable here: bubblewrap is absent (the Owner's decision C20: the development machine only)")
    #  the host's open port is a server's own (the spine's one helper: it chooses its port and names it, FU-1802)
    from integration_tests.test_g27_agents import _serving_helper
    with _serving_helper()([sys.executable, "-u", "-m", "http.server", "0", "--bind", "127.0.0.1"],
                           r"Serving HTTP on 127\.0\.0\.1 port (\d+)", cwd=str(prog), timeout=60) as srv:
        port = srv.port
        assert port, srv.output()
        with socket.create_connection(("127.0.0.1", port), 3):
            pass                                                     # the host's port is open: only the box closes it
        r = kit.run_cli(a, [sys.executable, str(p), str(port)], program=p, copy=copy, work=work,
                        recording=FIX / "stub_recording.json", kit_folder=worker / "kit", pins=pins, timeout=60)
    line = [ln for ln in r["stdout"].splitlines() if ln.startswith("PROBE ")]
    assert line, r
    assert json.loads(line[0][6:]) == {"interfaces": ["lo"], "routes": 0, "stub": True, "host": False}


# ═══ P12.10, P14.14, P13.16 ═══════════════════════════════════════════════════════════════════════════════════════
def test_g148_p12_10_the_first_runs_install_step_times_are_recorded_and_what_is_missing_is_a_row():
    acc = (ROOT / "docs/ACCELERATION_OPTIONS.md").read_text(encoding="utf-8")
    sec2 = acc[acc.index("## 2."):acc.index("## 3.")]
    assert "**not recorded in the tree**" not in sec2 and ON in " ".join(sec2.split())
    rows = [[c.strip() for c in ln.strip("|").split("|")] for ln in sec2.splitlines() if re.match(r"\| \d{11}", ln)]
    assert len(rows) == 7 and all(re.fullmatch(r"\d+ s", c) for r in rows for c in r[3:5]), rows
    assert rows[0][0].endswith("before the change") and rows[1][:1] == ["47436035020, the first finished after it"]
    assert rows[1][3:] == ["44 s", "60 s", "134 s"] and "not a measured saving" in " ".join(sec2.split())
    fus = _fus()
    assert fus["FU-3017"]["status"] == "done"
    #  clause (1) is not whole while the input's own list is not here, and a row on the item says so
    #  CHANGED ON PURPOSE (G164, the Owner's ruling of 2026-12-26): no further list is asked for
    assert "the Owner's ruling of 26 December 2026" in " ".join(acc.split()) and fus["FU-3432"]["status"] == "done"
    if "the input's list is not in the tree" in acc:
        assert [r for r in fus.values() if r["slot"] == "P12.10" and r["status"] == "open"
                and "the input named" in r["title"]]


def test_g148_p14_14_the_next_revision_read_again_at_the_protocols_own_repository_is_not_published():
    m = next(r for r in _doc("PROTOCOL_REGISTER.json")["rows"] if r["namespace"] == "MCP")
    w = m["revision_watch"]
    again = w["read_again"][-1]
    assert again["state"] == w["state"] == "not published" and again["on"] == ON > w["checked_on"]
    assert re.search(r"commit [0-9a-f]{40}", again["by"]) and "2026-07-28" in again["said"] and again["not_read"]
    assert m["pinned_version"] == "2026-07-28"
    e = _doc("MCP_REGISTRY_ENTRY.json")
    assert e["sent"] is False and e["schema_read"]["required"] == ["name", "description", "version"]
    assert e["schema_read"]["not_read"] and not re.search(r"https?://", json.dumps(e))
    src = {r["id"]: r for r in _doc("SOURCES.json")["rows"]}
    assert src[e["schema_read"]["sources_row"]]["read_on"] == ON
    fus = _fus()
    assert fus["FU-2946"]["status"] == "done" and fus["FU-2982"]["status"] == "open"


def test_g148_p13_16_only_pages_read_whole_are_entered_and_a_refused_host_leaves_its_rows_open():
    src = {r["id"]: r for r in _doc("SOURCES.json")["rows"]}
    reg = {r["id"]: r for r in _doc("REGULATORY_APPLICABILITY.json")["rows"]}
    named = {"uk-care-intended-purpose": ("mhra-software-ai-as-medical-device", "mhra-samd-intended-purpose"),
             "uk-money-marketplace": ("fca-commercial-agent-exclusion",)}
    for rid, ids in named.items():
        assert set(ids) <= set(reg[rid]["sources"]) and reg[rid]["status"] == "unresolved", rid
        assert "is not decided here" in reg[rid]["note"], rid
        for i in ids:
            s = src[i]
            assert s["read_on"] == ON and "read whole" in s["read_by"] and s["page_title"] and s["page_date"], i
            assert "is a professional's answer" in s["says"] and s["not_read"], i
            if i.startswith("mhra-"):
                assert "Open Government Licence v3.0" in s["licence_named"] and "Open Government Licence" in s["notice"]
            else:
                assert "no word of it is copied" in s["licence_named"] and '"' not in s["says"], i
    #  legislation.gov.uk refused this round: nothing of it is entered as read by G148
    assert not [i for i, s in src.items() if "legislation.gov.uk" in str(s.get("page")) and "G148" in s["read_by"]]
    fus = _fus()
    for f in ("FU-2754", "FU-3137"):
        if fus[f]["status"] == "open":
            assert "HOST REFUSED: legislation.gov.uk" in fus[f]["note"], f
    sub = next(r for r in fus.values() if r["title"].startswith("The UK subscription-contract rules are reported"))
    if sub["status"] == "open":
        assert "NOT VERIFIED" in sub["why"] and "with no conclusion" in sub["why"]
        assert reg["uk-money-subscription"]["sources"] == []
