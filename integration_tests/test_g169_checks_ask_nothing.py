"""G169 review 1 - A CHECK READS WHAT THE TREE KEEPS AND NEVER ASKS OUTSIDE.

While round G169's builder ran eight of the register checks (scripts/), the machine's proxy refused nine connections to legal
sources. Run again with every connect and name lookup recorded and refused, no check made one: another program on the
machine had. This census keeps it so. Every script of scripts/ with a check mode is run here, each command below in its
own process, and any connect, send or name lookup it or a Python child of it tries, on this machine or off it, is recorded
and refused, and is red - swallowed or not. So is a child program that would ask for it (curl, npm, a git fetch). A
script with a check mode that is in neither list is red too. A refresh that asks outside is another command, a person's.

A1 every script with a check mode is run, or named with why it is not; A2 none asks; A3 the census sees one that does
(the blind: a planted check that swallows its refusal, one whose child asks, and one that starts curl)."""
from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
CHECK_MODE = re.compile(r"""add_argument\(\s*"--check"|add_parser\(\s*"check"|"--check" in |==? ?\[?"(?:--)?check"|"""
                        r"""choices=[\[(][^\])]*"check"|else "check\"""")

RUN = (
    "archive_classify.py --check", "assurance_graph.py --check", "assurance_stale.py --check", "audit_packets.py check",
    "admin_census.py --check",
    "a2a_conformance.py check", "build_tokens.py --check", "calibration_results.py check", "capability_census.py --check",
    "capability_census.py --check-supply", "capability_watch.py check", "check_import_integrity.py",
    "dependency_audit.py --check", "dossier.py check", "education_review_set.py --check", "evidence_index.py check",
    "fabric_contracts.py --check", "fact_census.py --check", "fix_rule_check.py", "followups.py check",
    "hold_readiness.py check", "instrument_record.py check", "ip_licence_pack.py --check", "law_review_set.py --check",
    "literal_outcomes.py", "locale_coverage.py --check", "make_practice_model.py --check",
    "mcp_conformance.py check", "model_coverage.py --check", "nidirect_steps.py check",
    "organisation_coverage.py --check", "own_sentences.py check", "owner_briefing.py --check", "page_guard_census.py --check",
    "privacy_check.py", "protocol_register.py check", "readme_figures.py --check", "recitation_calibration.py check",
    "regulatory_register.py --check", "render_app_icons.py --check", "render_vision_carried.py --check",
    "science_calibrate.py --check", "sources_check.py", "supply_chain_checks.py", "threat_model_check.py",
    "token_codemod.py --check", "touch_census.py --check", "unused_regulators_archive.py --check",
    "wave4_records.py check", "worker_lock.py check",
)
NOT_RUN = {
    "act8_ci.py": "makes and drives an outside product on a GitHub runner; not a check of the tree",
    "audit_returns.py": "checks an edition's record given to it by name; it has no check of the tree alone",
    "demo_backend.py": "checks a running demonstration on this machine",
    "pin_quran_text.py": "checks a file a person names, for the Owner's choice of text; it has no check of the tree alone",
    "selfcheck_diff.py": "its --check names one of its own checks of a person's uncommitted diff",
    "service_load.py": "checks a container service's files for the Owner before a load",
    "test_machine.py": "says what a borrowed test machine is, before a run on it; not a check of the tree",
    "tester_live.py": "checks a live tester run's folder, given by name",
}

HOOK = '''import json, os, subprocess, sys
_LOG = os.environ["G169_ASKED"]
_NET = ("socket.connect", "socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr", "socket.sendto",
        "socket.sendmsg")
_PROGRAMS = ("curl", "wget", "npm", "npx", "pip", "pip3", "gh", "ssh", "docker")
_GIT = ("fetch", "pull", "push", "clone", "ls-remote")


def _asks(event, args):
    if event == "subprocess.Popen":
        argv = args[1] if isinstance(args[1], (list, tuple)) else str(args[1]).split()
        argv = [os.fsdecode(a) if isinstance(a, (bytes, os.PathLike)) else str(a) for a in argv]
        name = os.path.basename(argv[0]).lower().rsplit(".", 1)[0] if argv else ""
        return " ".join(argv)[:200] if name in _PROGRAMS or (name == "git" and set(argv[1:4]) & set(_GIT)) else None
    if event not in _NET:
        return None
    if event == "socket.sendmsg" and args[1] is None:
        return None
    #  Windows makes a socketpair of two loopback sockets of this process (asyncio's own wake-up pipe)
    f = sys._getframe(2)
    if f.f_code.co_name in ("socketpair", "_fallback_socketpair") and f.f_code.co_filename.endswith("socket.py"):
        return None
    return repr(args[1:] if event in ("socket.connect", "socket.sendto", "socket.sendmsg") else args[:2])[:200]


def _hook(event, args):
    if event not in _NET and event != "subprocess.Popen":
        return
    what = _asks(event, args)
    if what is None:
        return
    at, f = [], sys._getframe(1)
    while f is not None:
        at.append(f.f_code.co_filename.replace(os.sep, "/").split("/", 1)[-1][-60:] + ":" + str(f.f_lineno))
        f = f.f_back
    with open(_LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"event": event, "what": what, "at": at[:12]}) + "\\n")
    raise ConnectionRefusedError("a check asks nothing outside the tree: " + event)


sys.addaudithook(_hook)
'''


def _run(argv, tmp_path):
    """The command run in its own process behind the hook: (its exit code, what it asked, its output)."""
    hook, data, log = tmp_path / "hook", tmp_path / "data", tmp_path / "asked.jsonl"
    for d in (hook, data):
        d.mkdir()
    (hook / "sitecustomize.py").write_text(HOOK, encoding="utf-8", newline="\n")
    log.write_text("", encoding="utf-8")
    env = {**os.environ, "PYTHONPATH": str(hook), "G169_ASKED": str(log), "PYTHONDONTWRITEBYTECODE": "1",
           "DATA_DIR": str(data), "WORKSTATION_DATA_DIR": str(data), "WORKSTATION_UEG_PATH": str(data / "ueg.json"),
           "LISTINGS_DIR": str(data / "l"), "PROJECTS_DIR": str(data / "pj"), "AI_DISABLE_LOCAL": "1"}
    r = subprocess.run([sys.executable, *argv], cwd=str(ROOT), env=env, stdin=subprocess.DEVNULL, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=900)
    return r.returncode, [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()], r.stdout + r.stderr


def _with_a_check_mode(folder):
    return {f.name for f in folder.glob("*.py") if f.name.endswith("_check.py") or f.name.startswith("check_")
            or CHECK_MODE.search(f.read_text(encoding="utf-8", errors="replace"))}


def test_g169_a1_every_script_with_a_check_mode_is_run_here_or_named_with_why(tmp_path):
    found, run = _with_a_check_mode(SCRIPTS), {c.split()[0] for c in RUN}
    assert len(found) > 30, "the census examined too little"
    assert not found - run - set(NOT_RUN), f"check scripts this census does not know: {sorted(found - run - set(NOT_RUN))}"
    assert not run & set(NOT_RUN) and all(len(why) > 30 for why in NOT_RUN.values())
    assert all((SCRIPTS / n).is_file() for n in run | set(NOT_RUN))
    (tmp_path / "new.py").write_text('ap.add_argument("--check", action="store_true")\n', encoding="utf-8")   # its blind
    assert _with_a_check_mode(tmp_path) == {"new.py"}


@pytest.mark.parametrize("command", RUN)
def test_g169_a2_a_check_asks_nothing_outside_the_tree(command, tmp_path):
    name, *rest = command.split()
    code, asked, out = _run([str(SCRIPTS / name), *rest], tmp_path)
    assert asked == [], (command, asked[:3])
    assert code in (0, 1), (command, code, out[-600:])          # it ran to its answer: its verdict is its own guard's


@pytest.mark.parametrize("body, event", [
    ("import urllib.request\ntry:\n    urllib.request.urlopen('http://a-made-up-host.invalid/act')\nexcept Exception:\n"
     "    pass\n", "socket."),
    ("import subprocess, sys\nsubprocess.run([sys.executable, '-c', 'import socket; socket.create_connection("
     "(\"192.0.2.1\", 443))'], capture_output=True)\n", "socket."),
    ("import subprocess\ntry:\n    subprocess.run(['curl', 'http://a-made-up-host.invalid/act'])\nexcept OSError:\n"
     "    pass\n", "subprocess.Popen"),
])
def test_g169_a3_the_census_sees_a_check_that_asks(body, event, tmp_path):
    planted = tmp_path / "planted_check.py"
    planted.write_text(body + "print('ok')\n", encoding="utf-8", newline="\n")
    code, asked, out = _run([str(planted)], tmp_path)
    assert code == 0 and "ok" in out and len(asked) >= 1 and asked[0]["event"].startswith(event), (code, asked, out[-300:])
