"""W2200 + W2201 (merged round R01) - the Python blinds. Each reverts one fix (or plants one defect), runs the guard it
belongs to in an isolated data dir, expects it RED with the expected leg's words in the output, and restores the tree
byte for byte (always, in a finally). Run from the repository root:

    python .lane/blinds_w2200.py            # every blind
    python .lane/blinds_w2200.py dot nerv   # some, by name

The coordinator strips .lane/ at integration.
"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
G2200 = "test_w2200_"
G2201 = "test_w2201_"


def _sub(rel, old, new):
    def apply():
        p = ROOT / rel
        s = p.read_text(encoding="utf-8")
        assert s.count(old) == 1, (rel, "the blind's anchor is not there once", old[:80])
        p.write_text(s.replace(old, new), encoding="utf-8")
    return apply


def _plant(rel, text):
    def apply():
        p = ROOT / rel
        assert not p.exists(), (rel, "exists already")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return apply


BLINDS = {
    #  W2200 L3 - send connections to everyone
    "connections": (G2200, ["agentic_core/app_mvp.py"], _sub(
        "agentic_core/app_mvp.py", 'if not (isinstance(account, dict) and account.get("role") == "admin"):',
        "if False:"), "was told how many sockets are open"),
    #  W2200 L3 - every account's projects to every listener
    "own-counts": (G2200, ["agentic_core/app_mvp.py"], _sub(
        "agentic_core/app_mvp.py", 'inner["totalProjects"], inner["activeAgents"] = total, running\n',
        'total, running = total, running\n'),
        "A's own projects"),
    #  W2200 L1 - bind engagement_score in agentic_core/api/people.py
    "engagement": (G2200, ["agentic_core/api/people.py"], _sub(
        "agentic_core/api/people.py", "from __future__ import annotations\n",
        "from __future__ import annotations\nengagement_score = 0\n"), "agentic_core/api/people.py"),
    #  W2200 L2 - the route census no longer refuses reads_by (a planted answer returning reads_by passes)
    "reads-by": (G2200, ["integration_tests/test_mvp_spine.py"], _sub(
        "integration_tests/test_mvp_spine.py",
        '_W2200_PERSON_METADATA = frozenset({"messages_sent_by", "reads_by", "reply_time",',
        '_W2200_PERSON_METADATA = frozenset({"messages_sent_by", "reply_time",'), "reads_by"),
    #  W2200 L5 - import religious_domain from agentic_core/org
    "qep-import": (G2200, ["agentic_core/org/x.py", "agentic_core/org"], _plant(
        "agentic_core/org/x.py", "import agentic_core.religious_domain\n"), "imports agentic_core.religious_domain"),
    #  W2200 L6 - a background loop in a P9 path
    "while-true": (G2200, ["agentic_core/notifications.py"], _plant(
        "agentic_core/notifications.py", "async def deliver():\n    while True:\n        pass\n"), "while True"),
    #  W2200 L4 - the relay sentence says a broadcast again
    "nervous": (G2200, ["agentic_core/organism/nervous.py"], _sub(
        "agentic_core/organism/nervous.py",
        "signals are kept in this process's memory and read by an administrator; nothing is broadcast",
        "WebSocket broadcast to connected clients"), "signals are kept in this process's memory"),
    #  W2200 L4 (source half; the rendered half is in blinds_w2200_vitest.py) - the dot drawn always
    "dot-source": (G2200, ["apps/workstation-superapp/src/components/layout/Header.tsx"], _sub(
        "apps/workstation-superapp/src/components/layout/Header.tsx",
        "{typeof unread === 'number' && unread > 0 && (", "{(true) && ("), "W2205's seam"),
    #  W2201 L2 - "this is compliant"
    "compliant": (G2201, ["docs/compliance/DPIA_ORGANISATION_DRAFT.md"], _sub(
        "docs/compliance/DPIA_ORGANISATION_DRAFT.md", "- Measures approved by: (left blank for the Owner).",
        "- Measures approved by: (left blank for the Owner). This is compliant."), "a compliance word"),
    #  W2201 L3 - a figure with no row
    "no-row": (G2201, ["docs/DEPLOYMENT.md"], _sub(
        "docs/DEPLOYMENT.md", "- Media: no media relay or media server is hosted",
        "- A relay would cost $0.12 per GB.\n- Media: no media relay or media server is hosted"), "A relay would cost"),
    #  W2201 L1 - a step dropped
    "step": (G2201, ["docs/compliance/DPIA_ORGANISATION_DRAFT.md"], _sub(
        "docs/compliance/DPIA_ORGANISATION_DRAFT.md", "\n## Step 3: consultation\n", "\n## Consultation\n"),
        "the ICO's steps are not all there in order"),
    #  W2201 L5 - a figure typed, not measured
    "typed-bytes": (G2201, ["docs/DEPLOYMENT.md"], _sub(
        "docs/DEPLOYMENT.md", "451 bytes a message to a signed-in listener", "300 bytes a message to a signed-in listener"),
        "the paragraph's measured bytes are not this run's"),
}


def run_guard(k):
    d = tempfile.mkdtemp(prefix="w2200_blind_")
    env = dict(os.environ, DATA_DIR=d, WORKSTATION_DATA_DIR=d, WORKSTATION_UEG_PATH=f"{d}/ueg.json",
               PROJECTS_DIR=f"{d}/projects", AI_DISABLE_LOCAL="1")
    try:
        r = subprocess.run([sys.executable, "-m", "pytest", "integration_tests/test_mvp_spine.py", "-q", "-p",
                            "no:warnings", "-k", k, "-x"], cwd=ROOT, env=env, capture_output=True, text=True,
                           timeout=900)
        return r.returncode, r.stdout + r.stderr
    finally:
        shutil.rmtree(d, ignore_errors=True)


def main(names):
    results = []
    for name in names or list(BLINDS):
        guard, files, apply, expect = BLINDS[name]
        saved = {f: (ROOT / f).read_bytes() for f in files if (ROOT / f).is_file()}
        made = [f for f in files if not (ROOT / f).exists()]
        try:
            apply()
            rc, out = run_guard(guard)
        finally:
            for f, b in saved.items():
                (ROOT / f).write_bytes(b)
            for f in sorted(made, key=len, reverse=True):
                p = ROOT / f
                if p.is_file():
                    p.unlink()
                elif p.is_dir():
                    shutil.rmtree(p)
        said = "\n".join(line for line in out.splitlines() if line.startswith("E "))
        red = rc != 0 and expect in said
        results.append((name, guard, "RED (as it should be)" if red else f"NOT RED rc={rc}"))
        print(f"{name:12} {guard:12} {results[-1][2]}", flush=True)
        if not red:
            print(out[-2500:])
    return 0 if all(r[2].startswith("RED") for r in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
