"""LANE-L W1755 (P4.5, P5.1) - each machine reads the settings its documents say: the Owner's own install, set up as
README and setup.ps1 say, is not read as a production deployment while every deployment still is; the hardening brief
and the deploy guide state each limit and switch as the code has them; and a script measures the release machine's caps.

Built in lane L (the Owner's local session) beside the cloud's rounds; the cloud moves this guard into the spine at
integration. Its own copy of the spine's `client` fixture is here, so this file runs alone:
    python -m pytest integration_tests/test_lane_l_w1755.py -q
"""
import asyncio
import os
import pathlib
import re
import shutil
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("AI_DISABLE_LOCAL", "1")
ROOT = pathlib.Path(__file__).resolve().parents[1]


def _refuse_an_unisolated_run(env=os.environ):
    """As the spine's (W748): never against the repository's own data/."""
    real = os.path.normcase(os.path.realpath(ROOT / "data"))
    roots = [env.get("DATA_DIR") or "", env.get("WORKSTATION_DATA_DIR") or ""]
    if not all(roots) or any(os.path.normcase(os.path.realpath(r)) == real for r in roots):
        raise RuntimeError("DATA_DIR or WORKSTATION_DATA_DIR is not set, or names the repository's own data/: run this "
                           "file with integration_tests/conftest.py loaded.")


_refuse_an_unisolated_run()


@pytest.fixture(scope="module")
def client():
    """The spine's fixture (W748): the startup heartbeat loop is stopped, and none is left running."""
    from agentic_core.app_mvp import app
    with TestClient(app, raise_server_exceptions=True) as c:
        from agentic_core.organism import heartbeat as hb

        async def _stop():
            hb.heartbeat.stop()
            t = hb.heartbeat._task
            if t is not None and not t.done():
                t.cancel()
                await asyncio.wait({t})
        c.portal.call(_stop)
        yield c
        import gc
        alive = [id(o) for o in gc.get_objects() if type(o).__name__ == "OrganismHeartbeat"
                 and callable(getattr(getattr(o, "_task", None), "done", None)) and not o._task.done()]
        assert not alive, "a test started the heartbeat loop again and left it running"


#  what the brief names, and the readers a non-platform variable may have
REQUIRED = ("AUTH_ENABLED", "SELF_SERVE_SIGNUP_ENABLED", "WORKSTATION_WORK_BUDGET", "AI_ALLOW_EXTERNAL",
            "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "CORS_ORIGINS", "WORKSTATION_PAGE_ORIGINS", "WORKSTATION_SERVED_HOSTS",
            "ENVIRONMENT", "GATEWAY_RPM")


def _env_step(script: str) -> str:
    """setup.ps1's step that makes the .env: from its `if (!(Test-Path ".env")) {` to the line that closes it."""
    lines = script.splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.strip() == 'if (!(Test-Path ".env")) {')
    end = next(i for i in range(start + 1, len(lines)) if lines[i] == "}")
    return "\n".join(lines[start:end + 1])


def _dotenv(text: str) -> dict:
    out = {}
    for ln in text.splitlines():
        m = re.match(r"^([A-Z_][A-Z0-9_]*)=(.*)$", ln)
        if m:
            out[m.group(1)] = m.group(2).split("#", 1)[0].strip()
    return out


def _code_reads(name: str) -> bool:
    pat = re.compile(r"[\"']" + re.escape(name) + r"[\"']")
    return any(pat.search(f.read_text(encoding="utf-8", errors="replace"))
               for f in (ROOT / "agentic_core").rglob("*.py") if "__pycache__" not in f.parts)


def test_w1755_each_machine_reads_the_settings_its_documents_say_and_the_own_install_is_not_read_as_production(
        client, monkeypatch, tmp_path):
    """W1755 (lane L). Held:
    L1 setup.ps1's .env step, run under PowerShell where it is installed (otherwise its text, read and applied), makes
       .env from .env.example with ENVIRONMENT=development and every other line as the example's, and leaves an .env
       that exists unchanged; on_a_production_machine() with that .env's value answers False;
    L2 every deployment the tree configures (the Dockerfile, both compose files, render.yaml) gives production, and
       startup.sh sets no ENVIRONMENT of its own, so its image's production stands; each answers True;
    L3 every variable the deploy guide's release-machine list names is read by the platform's code, every --env
       startup.sh passes is named there, the brief's switches and limits are all there, the Care reviewer's context
       figure is the code's; the hardening brief does not call the work budget a live limit; .env.example keeps
       production and says what each value means;
    L4 the caps script, driven against the suite's client with a stand-in for docker stats and the gateway's own wait
       record, writes a record with each route's times, the peak, the refusal point and the pacing apart, and writes
       nothing else; it asks GET routes only and runs no command but docker stats."""
    from agentic_core.api import sole_trader as st

    #  L1 - the own install's .env
    script = (ROOT / "setup.ps1").read_text(encoding="ascii")
    step = _env_step(script)
    example = (ROOT / ".env.example").read_bytes()
    work = tmp_path / "setup"
    work.mkdir()
    (work / ".env.example").write_bytes(example)
    shell = shutil.which("pwsh") or shutil.which("powershell")
    if shell:
        (work / "step.ps1").write_text(step, encoding="ascii")
        r = subprocess.run([shell, "-NoProfile", "-NonInteractive", "-File", str(work / "step.ps1")], cwd=work,
                           capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, (r.stdout[-300:], r.stderr[-300:])
        made = (work / ".env").read_text(encoding="utf-8")
        how = "pwsh"
    else:
        m = re.search(r"\[regex\]::Replace\(\$example, '([^']+)', '([^']+)'\)", step)
        assert m, "the step's replacement could not be read"
        made = re.sub(m.group(1).replace("(?m)", ""), m.group(2), example.decode("utf-8"), flags=re.M)
        how = "text"
    assert _dotenv(made)["ENVIRONMENT"] == "development", (how, _dotenv(made).get("ENVIRONMENT"))
    ex_lines, made_lines = example.decode("utf-8").splitlines(), made.splitlines()
    assert len(ex_lines) == len(made_lines) and [a for a, b in zip(ex_lines, made_lines) if a != b] == [
        "ENVIRONMENT=production"], "the .env differs from the example beyond its ENVIRONMENT line"
    assert not made.startswith("﻿"), "the .env was written with a byte-order mark"
    if shell:
        (work / ".env").write_text("ENVIRONMENT=kept-as-it-was\n", encoding="utf-8")
        subprocess.run([shell, "-NoProfile", "-NonInteractive", "-File", str(work / "step.ps1")], cwd=work,
                       capture_output=True, text=True, timeout=120)
        assert (work / ".env").read_text(encoding="utf-8") == "ENVIRONMENT=kept-as-it-was\n", "an existing .env changed"
    monkeypatch.setenv("ENVIRONMENT", _dotenv(made)["ENVIRONMENT"])
    assert st.on_a_production_machine() is False

    #  L2 - every deployment the tree configures is production
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"^\s*ENVIRONMENT=production\b", dockerfile, re.M), "the image is not production"
    given = {"Dockerfile": "production"}
    for f in ("docker-compose.yml", "docker-compose.prod.yml"):
        m = re.search(r"ENVIRONMENT=(\w+)", (ROOT / f).read_text(encoding="utf-8"))
        assert m, f
        given[f] = m.group(1)
    import yaml
    render = yaml.safe_load((ROOT / "render.yaml").read_text(encoding="utf-8"))
    envs = [e for s in render.get("services", []) for e in s.get("envVars", []) if e.get("key") == "ENVIRONMENT"]
    assert envs, "render.yaml names no ENVIRONMENT"
    given["render.yaml"] = str(envs[0].get("value"))
    startup = (ROOT / "deploy" / "gcp" / "startup.sh").read_text(encoding="utf-8")
    assert "--env=ENVIRONMENT" not in startup, "startup.sh sets ENVIRONMENT over its image's"
    for f, v in given.items():
        monkeypatch.setenv("ENVIRONMENT", v)
        assert st.on_a_production_machine() is True, (f, v)

    #  L3 - the documents as the code has them
    guide = (ROOT / "docs" / "DEPLOYMENT.md").read_text(encoding="utf-8")
    section = guide.split("## The release machine's settings, as the code reads them (W1755)", 1)[1].split("\n## ", 1)[0]
    named = []
    for ln in section.splitlines():
        if ln.startswith("- `"):
            named += re.findall(r"`([A-Z][A-Z0-9_]+)`", ln.split(":", 1)[0])
    assert named and len(named) == len(set(named)), named
    unread = [n for n in named if not _code_reads(n)]
    assert unread == [], ("the guide names a setting no code reads", unread)
    passed = set(re.findall(r"--env=([A-Z][A-Z0-9_]+)=", startup))
    if '--env="$AI_KEY_VAR"' in startup:
        passed |= set(re.findall(r"AI_KEY_VAR=([A-Z][A-Z0-9_]+)", startup))
    assert passed and passed <= set(named), ("startup.sh passes a setting the guide does not name",
                                             sorted(passed - set(named)))
    assert set(REQUIRED) <= set(named), ("the guide leaves out", sorted(set(REQUIRED) - set(named)))
    #  the reviewer runs' context: the guide types no figure (the Owner's word, 2026-11-29: each moves with its set) and
    #  points to where the run prints it; the refusal it points to is driven, and it prints the figure and the setting
    from agentic_core.api import _review_calibration as cal
    from agentic_core.api import care_reviewer as cr
    from agentic_core.api import review_cell as rc
    longest = cr.longest_prompt(cal.load_set("care"))
    needs = longest["needs"]
    assert isinstance(needs, int) and needs > 1000, longest
    typed = re.findall(r"\d[\d,]*\s+tokens|\b\d{1,3}(?:,\d{3})+\b", section)
    assert typed == [], ("the guide types a context figure", typed)
    for figure in (str(needs), f"{needs:,}", f"{int(round(needs, -2)):,}", f"{int(round(needs, -3)):,}"):
        assert figure not in section, ("the guide types the Care figure", figure)
    for pointer in ("OLLAMA_CONTEXT_LENGTH", "`_context_refusal`", "`agentic_core/api/review_cell.py`",
                    "`runtime_context`", "`needs`", "`longest_prompt`", "`agentic_core/api/care_reviewer.py`",
                    "at least as long as the figure that run states", "This guide types no figure"):
        assert pointer in section, ("the guide does not point to where the figure is printed", pointer)
    said = rc._context_refusal({"model": "m", "context_length": needs - 1}, longest)
    assert f"at least {needs} tokens" in said and "OLLAMA_CONTEXT_LENGTH" in said, said
    kept = (ROOT / "agentic_core" / "api" / "review_cell.py").read_text(encoding="utf-8")
    assert kept.count('"needs": longest["needs"]') >= 2, "a run's record no longer keeps the figure it needed"
    brief = (ROOT / "docs" / "business" / "PRODUCTION_HARDENING_BRIEF.md").read_text(encoding="utf-8")
    limits = next(ln for ln in brief.splitlines() if "The app limits itself in" in ln)
    live = limits.split("[observed]", 1)[0]
    assert "work budget" not in live, "the hardening brief lists the work budget as a live limit"
    assert "off unless `WORKSTATION_WORK_BUDGET` is set" in limits, limits
    env_example = example.decode("utf-8")
    assert re.search(r"^ENVIRONMENT=production$", env_example, re.M)
    assert "production for a server, development for the Owner's own machine" in env_example
    assert env_example.count("# The review runs (W1755):") == 1, "the example does not say what the review runs need"
    review_note = env_example.split("# The review runs (W1755):", 1)[1].split("says where the figure is printed.", 1)[0]
    assert "OLLAMA_CONTEXT_LENGTH" in review_note and "docs/DEPLOYMENT.md" in review_note, review_note[:300]
    assert re.findall(r"\d[\d,]*\s+tokens|\b\d{1,3}(?:,\d{3})+\b", review_note) == [], "the example types a figure"
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    run_locally = readme.split("## Run locally", 1)[1].split("\n## ", 1)[0]
    assert "`ENVIRONMENT=development`" in run_locally and "setup.ps1" in run_locally

    #  L4 - the caps script against the suite's client, with stand-ins; nothing else written
    sys.path.insert(0, str(ROOT / "scripts"))
    import release_caps_measure as rcm
    import time as _time
    samples = iter([180.0 + i for i in range(1000)])

    def get(path):
        t0 = _time.monotonic()
        r = client.get(path)
        return r.status_code, _time.monotonic() - t0
    from agentic_core.ai.gateway import gateway as _gw
    pacing = (lambda: _gw._rate_limiter.stats()) if hasattr(_gw, "_rate_limiter") else None
    out_dir = tmp_path / "caps"
    out_dir.mkdir()
    record = rcm.measure(get, lambda: next(samples), pacing, rounds=2, callers=(1, 2), today="2026-11-29")
    path = rcm.write_record(record, out_dir / "release_caps_2026-11-29.json")
    assert sorted(p.name for p in out_dir.iterdir()) == ["release_caps_2026-11-29.json"], "the script wrote another file"
    assert [r["route"] for r in record["routes"]] == list(rcm.ROUTES)
    for r in record["routes"]:
        assert r["statuses"] == [200, 200] and r["seconds_min"] <= r["seconds_median"] <= r["seconds_max"], r
    assert record["memory_peak_mib"] == 180.0 + len(rcm.ROUTES) * 2 + 2 - 1, record["memory_peak_mib"]
    assert record["refusal"]["said"] and record["refusal"]["route"] in rcm.ROUTES
    assert [c["callers"] for c in record["refusal"]["callers_tried"]] == [1, 2]
    if pacing:
        assert set(record["gateway_pacing"]) >= {"calls", "waited", "slept_s"} and record["gateway_pacing_said"] is None
        assert "not part of a route's time" in record["pacing_apart"]
    assert path.read_text(encoding="utf-8").startswith("{")
    no_pace = rcm.measure(get, lambda: None, None, routes=("/health",), rounds=1, callers=(1,), today="2026-11-29")
    assert no_pace["gateway_pacing_said"] == rcm.PACING_NOT_READ and no_pace["memory_peak_mib"] is None
    src = (ROOT / "scripts" / "release_caps_measure.py").read_text(encoding="utf-8")
    calls = re.findall(r"subprocess\.run\(\[([^\]]*)\]", src)
    assert calls and all(c.replace(" ", "").startswith('"docker","stats"') for c in calls), calls
    assert not re.search(r"\.post\(|\.put\(|\.delete\(|method=|data=", src), "the script sends more than a GET"
    assert src.count(".write_bytes(") == 1 and "write_text(" not in src and not re.search(r"(?<![\w.])open\(", src), (
        "a second writer")
