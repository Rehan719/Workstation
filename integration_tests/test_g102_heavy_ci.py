"""G102 (FU-2977, FU-2763, FU-2978, FU-2979; the Owner's ruling of 23 Dec 2026, decision sheet A2 and A3, "all as
recommended"): the three heavy services and the three add-on tools run in the automatic test system with made-up
records, each in its own environment, as act 8 runs in CI (G100): .github/workflows/heavy_tools_live.yml, its files in
.github/heavy/, and its driver scripts/heavy_ci.py.

Guards (test_g102_workflow_, test_g102_compose_, test_g102_requirements_, test_g102_service_, test_g102_driver_,
test_g102_adapter_, test_g102_rows_):
H1 STARTED BY HAND ONLY: the one trigger is workflow_dispatch (no input); the token reads the code only; the jobs are
   the six, each on ubuntu-latest with a time limit and no condition; every other workflow is one of the three the
   repository runs on its own (spine, documentation, release image) or one of the two started by hand and guarded
   (act 8's, G100; this one): a new trigger anywhere is refused;
H2 LOOPBACK ONLY: every published port in either compose file is bound to 127.0.0.1; no host network; no container is
   started or port published but through the two files; the repository's ports check runs before each start;
   containers are kept from reaching beyond the runner before anything starts; PM4Py's small service binds the
   loopback literal only; the driver connects to 127.0.0.1 only;
H3 NO SECRET: no repository secret, token or variable is named; no step's environment reads an expression; the two
   passwords are made in the job, masked before they are written, kept in the runner's private folder and removed
   last; nothing prints them, the environment or a container's log;
H4 NO RECORD LEAVES: the job uses only checkout and setup-python; it uploads, caches and posts nothing; the one fetch
   (Docling's layout files) is a plain GET of a commit-pinned path held to its sha256; a container's output reaches
   only the driver (piped) or nothing;
H5 PINNED: every image is its project's own, pinned by digest with its tag and where it was read; every Python
   install is the backend job's floor or a hash-pinned set from .github/heavy/ (--require-hashes --no-deps
   --only-binary :all:), each line pinned by version and hash; the product's lock files are G91's frozen bytes;
H6 TORN DOWN: each service is removed (containers, volumes and images) and each environment deleted in a step that
   always runs; the passwords' files are removed last;
D  the driver says only its own lines (names, counts, yes or no), never a record's value; the switch is named through
   the kit, never typed; a worker whose lock is not pinned stops it (exit 2);
A  the lineage library's adapter (FU-2978) is on both allow-lists and named by its lock, which stays pending; DuckDB's
   adapter tries the three refusals (FU-2979); each adapter is driven with the real library when one is placed
   (G102_WORKER_ENVS, a folder of <lib>/site), and skipped otherwise.
Each H refusal is also driven against a planted defect (the refusal is named). NOTHING CONNECTS OUTWARD: the services
are stand-ins on 127.0.0.1; every record is made up."""
from __future__ import annotations

import dataclasses
import http.server
import importlib.util
import io
import json
import os
import pathlib
import re
import sys
import threading

import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

WF = ROOT / ".github/workflows/heavy_tools_live.yml"
HEAVY = ROOT / ".github/heavy"
COMPOSE = {"tika": HEAVY / "tika.compose.yml", "cdc": HEAVY / "cdc.compose.yml"}
REQUIREMENTS = {n: HEAVY / f"{n}.requirements.txt" for n in ("docling", "duckdb", "floor", "openlineage", "pm4py",
                                                              "pytest")}
SERVICE_PY = HEAVY / "pm4py_service.py"
LAYOUT = HEAVY / "docling.layout.sha256"
JOBS = {"heavy-tika", "heavy-cdc", "heavy-pm4py", "heavy-docling", "heavy-openlineage", "heavy-duckdb", "heavy-caps",
        "heavy-agents"}
#  CHANGED ON PURPOSE by G157 (2026-12-26, FU-2950): the eighth job drives the pinned coding agents. Its fetches are these
#  alone: each pin's own release file from its maker's release page at the pin's version, held to the pin's sha256
AGENT_REPOS = {"opencode": "anomalyco/opencode", "gemini_cli": "google-gemini/gemini-cli", "codex_cli": "openai/codex"}


def _agent_fetches() -> dict:
    pins = json.loads((ROOT / "locks/worker/agents.json").read_text(encoding="utf-8"))["agents"]
    return {f'curl -fsSL --proto \'=https\' -o "$d/{pins[n]["release_file"]}" "https://github.com/{repo}/releases/download/'
            f'{pins[n]["version"]}/{pins[n]["release_file"]}"': pins[n] for n, repo in AGENT_REPOS.items()}
#  G151 (FU-1861): the release image under the release machine's caps, the one job that builds and starts an image; its
#  docker lines are exactly these (the run's flags are release_image.yml's own with the processor's share added)
CAPS_JOB = "heavy-caps"
CAPS_RUN = ("docker run --detach --name workstation-ci --publish=127.0.0.1:8000:8000 --log-opt max-size=10m --log-opt "
            "max-file=3 --memory=1g --memory-swap=1g --cpus=0.25 -e AI_DISABLE_LOCAL=1 -e GATEWAY_RPM=6000 "
            "-e \"FORWARDED_ALLOW_IPS=*\" "
            "workstation:ci > /dev/null")
#  CHANGED ON PURPOSE by G195 (2026-12-27; FU-3436, FU-3473): the server believes the front's word for who is asking, and a
#  second container of the same image, held the same, starts from the job's own caps_server.py once the first is removed
CAPS_AGAIN = ("docker rm --force workstation-ci > /dev/null && " + CAPS_RUN.replace("workstation:ci > /dev/null", (
    "-v \"$PWD/.github/heavy/caps_server.py:/caps_server.py:ro\" workstation:ci python /caps_server.py > /dev/null")))
CAPS_DOCKER = {"docker build --quiet --tag workstation:ci .", CAPS_RUN, CAPS_AGAIN,
               "docker rm --force workstation-ci > /dev/null 2>&1 || true",
               "docker image rm --force workstation:ci > /dev/null 2>&1 || true"}
#  G151 (FU-2977): the one line that hands the broker's own consumer to the change log's reader (nothing printed)
READER_LINE = ("setsid nohup sh -c 'docker compose -f .github/heavy/cdc.compose.yml --env-file \"$RUNNER_TEMP/heavy/run.env\" "
               "exec -T kafka /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server 127.0.0.1:9092 --include "
               "\"workstation[.]public[.](customers|orders)\" --from-beginning --property print.partition=true --property "
               "print.offset=true 2> /dev/null | python .github/heavy/changes_service.py' > /dev/null 2>&1 < /dev/null &")
#  G44b (review 2; FU-2874, FU-2886): two official protocol SDKs, each an oracle in its own environment, its source the
#  project's own repository at one commit (the only git fetches in the file), run where only the loopback exists
SDK_JOBS = {"heavy-a2a": ("a2a", "a2aproject/a2a-python", "30c76b0d25a1f49bdc548466ebcc42ab9f740c11", "test_sdk_a2a_live.py"),
            "heavy-ap2": ("ap2", "google-agentic-commerce/AP2", "b4587ac1d055888a73b4b21750973cffba961793",
                          "test_sdk_ap2_live.py")}
JOBS |= set(SDK_JOBS)
REQUIREMENTS.update({lib: HEAVY / f"{lib}.requirements.txt" for lib, _r, _c, _t in SDK_JOBS.values()})


def _sdk_git(jn: str) -> list:
    if jn not in SDK_JOBS:
        return []
    lib, repo, commit, _t = SDK_JOBS[jn]
    src = f'"$RUNNER_TEMP/heavy/{lib}-src"'
    return [f"git init --quiet {src}", f"git -C {src} fetch --quiet --depth 1 https://github.com/{repo} {commit}",
            f"git -C {src} checkout --quiet --detach {commit}"]


DOCKER_JOBS = {"heavy-tika": "tika", "heavy-cdc": "cdc"}
WORKER_JOBS = {"heavy-docling": "docling", "heavy-openlineage": "openlineage", "heavy-duckdb": "duckdb"}
#  REVIEW G102r1: the two actions pinned by their full commit (a tag moves); the checkout keeps no token on the runner
#  (persist-credentials: false), so no library or service the jobs run can read one from .git/config
CHECKOUT = "actions/checkout@11d5960a326750d5838078e36cf38b85af677262"        # v4 (v4.4.0), git ls-remote 24 Dec 2026
SETUP_PYTHON = "actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065"  # v5 (v5.6.0), git ls-remote 24 Dec 2026
USES_OK = {CHECKOUT, SETUP_PYTHON}
#  REVIEW G102r1: the only expressions the file may hold (the github context holds the job's token: no other read)
EXPRESSIONS_OK = {"github.workflow", "github.ref", "github.event_name == 'pull_request'", "always()", "!cancelled()",
                  "!cancelled() && steps.egress.outcome == 'success'"}
LOOP = ("127.0.0.1", "::1")
#  the projects' own images, by repository and tag
IMAGES = {"tika": {"apache/tika:4.3.0"},
          "cdc": {"postgres:16", "apache/kafka:3.9.2", "debezium/connect:3.0.0.Final"}}
PINNED = re.compile(r"^(?P<ref>[a-z0-9][a-z0-9._/-]*:[A-Za-z0-9._-]+)@sha256:[0-9a-f]{64}$")
FLOOR = "grep -v -E '^(torch|torchsde|triton|nvidia-[a-z0-9-]+|cuda-[a-z0-9-]+)==' requirements.txt"
#  REVIEW G102r1: the floor is installed hash-pinned too (.github/heavy/floor.requirements.txt, FLOOR's set with the
#  hashes poetry.lock holds for each version; floor_requirements_text() makes it and the R guard holds the two equal)
FLOOR_INSTALL = ("pip install --quiet --require-hashes --no-deps --only-binary :all: "
                 "-r .github/heavy/floor.requirements.txt")
HASHED = re.compile(r"pip install (?:--quiet )?(?:--target \"\$site\" )?--require-hashes --no-deps --only-binary :all: "
                    r"-r \.github/heavy/([a-z0-9]+)\.requirements\.txt$")
LAYOUT_URL = re.compile(r"^https://huggingface\.co/docling-project/docling-layout-heron/resolve/[0-9a-f]{40}/\$f$")
#  the base three, which run on their own triggers under W1678's rules; every other workflow is one started by hand
BASE_WORKFLOWS = {"spine.yml", "documentation_sync.yml", "release_image.yml"}
HAND_STARTED = {"act8_live.yml": "test_g100_act8_ci.py", "heavy_tools_live.yml": "test_g102_heavy_ci.py"}


@pytest.fixture(autouse=True)
def _off(monkeypatch):
    from agentic_core.adapters import service as SV
    for n in SV.switches() + SV.credentials() + ("GITHUB_STEP_SUMMARY", "GITHUB_ACTIONS", "WS_WORKER_ENVS"):
        monkeypatch.delenv(n, raising=False)


def _trig(doc):
    return doc[True] if True in doc else doc.get("on")


# ── the refusals, as functions of the files' text, so each is driven against a planted defect too ──────────────

def _need_vars() -> set:
    need = set()
    for p in COMPOSE.values():
        need |= set(re.findall(r"\$\{(HEAVY_[A-Z_]+):\?", p.read_text(encoding="utf-8")))
    return need


def _pip_refusals(job: str, run: str) -> list:
    out = []
    for ln in run.splitlines():
        s = ln.strip()
        if not re.search(r"\bpip[0-9.]*\b[^\n]*\binstall\b", s):
            continue
        m = HASHED.search(s)
        if m and m.group(1) in REQUIREMENTS and re.fullmatch(
                r"(?:\"\$RUNNER_TEMP/heavy/(?:pm4py|a2a|ap2)-env/bin/python\" -m )?pip install .*", s):
            continue
        out.append(f"H5 {job}: a Python install that is neither the floor nor a hash-pinned set from .github/heavy/")
    return out


def workflow_refusals(text: str) -> list:
    out = []
    doc = yaml.safe_load(text)
    on = _trig(doc)
    #  H1
    if not isinstance(on, dict) or set(on) != {"workflow_dispatch"} or on["workflow_dispatch"]:
        out.append("H1 a trigger other than workflow_dispatch, or an input")
    if doc.get("permissions") != {"contents": "read"}:
        out.append("H1 the token is not read-only")
    if "env" in doc or "defaults" in doc:
        out.append("H3 an environment or default beyond the jobs' own (an env block can carry a secret)")
    jobs = doc.get("jobs") or {}
    if set(jobs) != JOBS:
        out.append("H1 the jobs are not the eight")
        return out
    #  H3 (the whole file)
    if re.search(r"\$\{\{[^}]*\b(secrets|vars)\b", text) or re.search(r"github\.token|GITHUB_TOKEN|ACTIONS_RUNTIME",
                                                                        text):
        out.append("H3 a repository secret, variable or token is named")
    for e in re.findall(r"\$\{\{\s*(.*?)\s*\}\}", text):
        if e not in EXPRESSIONS_OK:
            out.append(f"H3 an expression beyond the file's own few (the github context holds the token): {e[:40]}")
    for jn, job in jobs.items():
        if "if" in job or type(job.get("timeout-minutes")) is not int or job.get("runs-on") != "ubuntu-latest":
            out.append(f"H1 {jn}: the job runs under a condition, without a limit or not on ubuntu-latest")
        if set(job) - {"name", "runs-on", "timeout-minutes", "steps"}:
            out.append(f"H3 {jn}: a key beyond the job's own (an env, a service container or a matrix)")
        steps = job.get("steps") or []
        runs = [str(s.get("run") or "") for s in steps]
        allrun = "\n".join(runs)
        for s in steps:
            if "env" in s and any("${{" in str(v) for v in (s.get("env") or {}).values()):
                out.append(f"H3 {jn}: a step's environment reads an expression")
        if re.search(r"(?m)^\s*set -[a-z]*x|\bprintenv\b|^\s*env\s*$|\bcat\b[^\n]*(run\.env|\.properties)|"
                     r"docker (compose[^\n]* )?logs\b", allrun):
            out.append(f"H3/H4 {jn}: a step prints its environment, a passwords' file or a container's log")
        if "$GITHUB_ENV" in allrun or "$GITHUB_OUTPUT" in allrun:
            out.append(f"H3 {jn}: a value is handed to later steps through the runner's files")
        #  H4
        uses = {str(s["uses"]) for s in steps if "uses" in s}
        if uses - USES_OK:
            out.append(f"H4 {jn}: an action beyond checkout and setup-python (an upload, a cache or a post), or one "
                       f"not pinned by its full commit")
        for s in steps:
            w = s.get("with") or {}
            if s.get("uses") == CHECKOUT and w != {"persist-credentials": False}:
                out.append(f"H3 {jn}: the checkout keeps the job's token on the runner (persist-credentials)")
            if s.get("uses") == SETUP_PYTHON and w != {"python-version": "3.12"}:
                out.append(f"H5 {jn}: setup-python with a setting beyond its version")
            if any(re.match(r"(PIP|UV)_", str(k)) for k in (s.get("env") or {})):
                out.append(f"H5 {jn}: a step's environment steers the Python installer (an index or a source)")
        if re.search(r"\b(PIP|UV)_[A-Z_]+=|--(extra-)?index-url|--find-links|\bpip[0-9.]* config\b|"
                     r"\bpip[0-9.]* [^\n]*\s-[if]\s", allrun):
            out.append(f"H5 {jn}: the Python installer is pointed at an index or a source beyond PyPI's pinned files")
        if re.search(r"\bpython[0-9.]* -c\b|\bnode -e\b|\bperl -e\b|\bnc\b|/dev/tcp/", allrun):
            out.append(f"H4 {jn}: a step runs inline code (a fetch the guard cannot read)")
        for ln in allrun.splitlines():
            if jn == CAPS_JOB and ln.strip() in CAPS_DOCKER or jn == "heavy-cdc" and ln.strip() == READER_LINE:
                continue
            if re.search(r"\bdocker\b", ln) and not re.match(
                    r"\s*docker compose -f \.github/heavy/(tika|cdc)\.compose\.yml ", ln):
                out.append(f"H5 {jn}: a docker command beyond the job's pinned compose file (a pull or a build)")
            if ln.strip() in _sdk_git(jn):
                continue
            if re.search(r"\bgit\b", ln) and not re.fullmatch(r"\s*git checkout -- locks/worker/[a-z]+\.txt\s*", ln):
                out.append(f"H6 {jn}: a git command beyond putting the runner's lock back (nothing is written back)")
            if "GITHUB_STEP_SUMMARY" in ln and not (jn == "heavy-docling" and re.fullmatch(
                    r'\s*echo "docling: disk free \$\{free_gb\} GB; memory \$\{mem_gb\} GB" \| tee -a '
                    r'"\$GITHUB_STEP_SUMMARY"\s*', ln)):
                out.append(f"H4 {jn}: a step writes the summary (only the driver says its lines there)")
            if ".github/heavy/cdc/" in ln:
                out.append(f"H4 {jn}: a step reads the made-up records' files (only the database's container does)")
        if re.search(r"upload-artifact|actions/cache|\bwget\b|\bgh\b |\bnc\b|docker (login|push)|\bscp\b|\brsync\b",
                     allrun):
            out.append(f"H4 {jn}: a step uploads, posts or reaches out")
        for r in runs:
            for ln in r.splitlines():
                if not re.search(r"\bcurl\b", ln):
                    continue
                if jn == "heavy-agents" and ln.strip() in _agent_fetches() and re.search(
                        r'\(cd "\$d" && sha256sum --check --strict --quiet "\$GITHUB_WORKSPACE/\.github/heavy/agents\.sha256"\)',
                        r[r.index(ln):]):
                    continue
                m = re.fullmatch(r"\s*curl -fsSL --proto '=https' -o \"\$d/\$f\" \"(?P<url>[^\"]+)\"\s*", ln)
                if not m or not LAYOUT_URL.match(m.group("url")) or "sha256sum --check --strict" not in r or \
                        jn != "heavy-docling":
                    out.append(f"H4 {jn}: a fetch that is not the commit-pinned GET of the layout files, checked")
            for ln in r.splitlines():
                if jn == "heavy-cdc" and ln.strip() == READER_LINE:
                    continue
                if re.search(r"docker compose [^\n]*\bexec\b", ln) and not re.search(
                        r"(> /dev/null|\| python scripts/heavy_ci\.py cdc-topic \"\$t\" \|\| true)\s*$", ln):
                    out.append(f"H4 {jn}: a container's output reaches the log (neither the driver nor nothing)")
        #  H5
        for r in runs:
            out += _pip_refusals(jn, r)
        if re.search(r"--upgrade|pip install [a-z]", allrun.replace("pip install --", "")):
            out.append(f"H5 {jn}: an unpinned install (an upgrade, or a package named bare)")
        #  H2 and H5: the containers
        held = allrun if jn != CAPS_JOB else "\n".join(ln for ln in allrun.splitlines() if ln.strip() not in (CAPS_RUN, CAPS_AGAIN))
        if re.search(r"docker (run|create|container run)|--publish|\s-p \d|(?<![\d.])0\.0\.0\.0(?![\d/])|"
                     r"--network[ =]host", held):
            out.append(f"H2 {jn}: a container is started or a port published outside the compose files")
        starts = [i for i, r in enumerate(runs) if re.search(r"docker compose [^\n]*\b(up|pull)\b", r)]
        if jn in DOCKER_JOBS:
            egress = [i for i, r in enumerate(runs) if "DOCKER-USER" in r and "REJECT" in r]
            if not starts or not egress or egress[0] > starts[0]:
                out.append(f"H2 {jn}: containers may reach beyond the runner when the service starts")
            eg = steps[egress[0]] if egress else {}
            if eg.get("continue-on-error") or not eg.get("id"):
                out.append(f"H2 {jn}: the egress block may fail and the service still start")
            for i in starts:
                cond = str(steps[i].get("if") or "").replace(" ", "")
                if cond and f"steps.{eg.get('id')}.outcome=='success'" not in cond:
                    out.append(f"H2 {jn}: a service starts under a condition that does not need the egress block")
            rel = COMPOSE[DOCKER_JOBS[jn]].relative_to(ROOT).as_posix()
            for i in starts:
                r = runs[i]
                for m in re.finditer(r"docker compose -f (\S+)[^\n]*\b(up|pull)\b", r):
                    before = r[:m.start()]
                    if "service_load.py ports" not in before or "[ \"$rc\" -eq 0 ] || exit 1" not in before:
                        out.append(f"H2 {jn}: a service starts before the repository's ports check passed")
                    if m.group(1) != rel:
                        out.append(f"H5 {jn}: a compose file other than its pinned one")
            down = [s for s in steps if f"-f {rel}" in str(s.get("run") or "") and "down --volumes --rmi all" in
                    str(s.get("run") or "")]
            if len(down) != 1 or str(down[0].get("if") or "").replace(" ", "") != "${{always()}}":
                out.append(f"H6 {jn}: the service is not removed, volumes and images, in a step that always runs")
        elif starts:
            out.append(f"H2 {jn}: a container started in a job that runs none")
        if jn == CAPS_JOB:                              # G151: held to the caps, after the egress block, measured, removed
            at = [next((i for i, r in enumerate(runs) if w in r), -1) for w in
                  ("docker build ", "DOCKER-USER", CAPS_RUN, "python3 scripts/heavy_ci.py caps", CAPS_AGAIN,
                   "python3 scripts/heavy_ci.py caps-together", "docker image rm --force")]
            if -1 in at or at != sorted(at) or any("if" in s or s.get("continue-on-error") for s in steps[:-1]):
                out.append(f"H2 {jn}: not built, kept in, started under the caps, measured and removed, in that order")
        if jn in SDK_JOBS:                              # G44b: pinned, then run with the loopback alone, nothing skipped
            lib, _r, _c, test = SDK_JOBS[jn]
            want = [f"-r .github/heavy/{lib}.requirements.txt", *_sdk_git(jn),
                    f"bash .github/heavy/no_network.sh python -m pytest -q -s --tb=short -p no:cacheprovider .github/heavy/{test}"]
            lines = [ln.strip() for ln in allrun.splitlines()]
            at = [next((i for i, ln in enumerate(lines) if ln.endswith(w)), -1) for w in want]
            if -1 in at or at != sorted(at) or sum("pytest -q" in ln for ln in lines) != 1 or any(
                    "if" in s or s.get("continue-on-error") for s in steps[:-1]):
                out.append(f"H2 {jn}: not its pinned SDK, at its commit, then run with the loopback alone")
        last = steps[-1] if steps else {}
        if str(last.get("if") or "").replace(" ", "") != "${{always()}}" or \
                'rm -rf "$RUNNER_TEMP/heavy"' not in str(last.get("run") or ""):
            out.append(f"H6 {jn}: its environment is not deleted last in a step that always runs")
        if jn in WORKER_JOBS and f"git checkout -- locks/worker/{WORKER_JOBS[jn]}.txt" not in str(last.get("run") or ""):
            out.append(f"H6 {jn}: the lock written on the runner is not put back as committed")
        if jn == "heavy-pm4py":
            start = next((r for r in runs if "pm4py_service.py" in r), "")
            if not re.search(r'"\$RUNNER_TEMP/heavy/pm4py-env/bin/python" \.github/heavy/pm4py_service\.py '
                             r'> /dev/null 2>&1 &', start) or re.search(r"pm4py_service\.py \S*\d", start):
                out.append("H2 heavy-pm4py: the service is not started by its own environment's interpreter, "
                           "silent, on its own loopback port")
            if "kill" not in str(last.get("run") or ""):
                out.append("H6 heavy-pm4py: the service is not stopped in a step that always runs")
    #  H3: the cdc job's passwords
    cdc = jobs["heavy-cdc"]
    steps = cdc.get("steps") or []
    runs = [str(s.get("run") or "") for s in steps]
    pw = next((r for r in runs if "openssl rand" in r), "")
    made = re.findall(r"\b(HEAVY_[A-Z_]+)\b", pw.split("do", 1)[0]) if pw else []
    if set(made) | {"HEAVY_PRIVATE"} != _need_vars() or "HEAVY_PRIVATE=$RUNNER_TEMP/heavy/private" not in pw:
        out.append("H3 the passwords made are not exactly those the compose files require")
    if not pw or pw.find("::add-mask::") < 0 or pw.find("::add-mask::") > pw.find(">> \"$RUNNER_TEMP/heavy/run.env\""):
        out.append("H3 a password is written before it is masked")
    if "umask 077" not in pw or re.search(r"echo \"\$v\"|echo \$v\b", pw):
        out.append("H3 the passwords' files are not private, or a password is printed")
    for jn in set(jobs) - {"heavy-cdc"}:
        if any("openssl rand" in str(s.get("run") or "") for s in jobs[jn].get("steps") or []):
            out.append(f"H3 {jn}: a password made in a job that needs none")
    last = steps[-1] if steps else {}
    if "run.env" not in str(last.get("run") or "") or "reference.properties" not in str(last.get("run") or ""):
        out.append("H6 the passwords' files are not removed last in a step that always runs")
    return out


def test_g157_the_agents_checksums_are_the_pins_own():
    want = {f'{p["release_sha256"]}  {p["release_file"]}' for p in _agent_fetches().values()}
    assert set((HEAVY / "agents.sha256").read_text(encoding="utf-8").split("\n")) - {""} == want
    text = WF.read_text(encoding="utf-8")
    for a, b in (("v2.6.7/opencode", "v2.6.8/opencode"), ('(cd "$d" && sha256sum --check --strict --quiet "$GITHUB_W',
                                                          '(cd "$d" && echo "$GITHUB_W')):
        assert a in text and any("H4 heavy-agents: a fetch" in w for w in workflow_refusals(text.replace(a, b))), a
    assert not workflow_refusals(text)


def compose_refusals(service: str, text: str) -> list:
    out = []
    doc = yaml.safe_load(text)
    svcs = doc.get("services") or {}
    images = set()
    for name, sv in svcs.items():
        img = str(sv.get("image") or "")
        m = PINNED.match(img)
        if not m:
            out.append(f"H5 {name}: the image is not pinned by digest")
        else:
            images.add(m.group("ref"))
        if "build" in sv:
            out.append(f"H5 {name}: built here, not the project's image")
        if "networks" in sv:
            out.append(f"H2 {name}: a network beyond the file's own default (a host or an outside one)")
        mode = str(sv.get("network_mode") or "")
        if mode and not (mode.startswith("service:") and mode[8:] in svcs):
            out.append(f"H2 {name}: a network beyond the file's own namespace ({mode.split(':')[0]})")
        for port in sv.get("ports") or []:
            if isinstance(port, dict):
                ip = str(port.get("host_ip") or "")
            else:
                ip = str(port).rsplit(":", 2)[0] if str(port).count(":") == 2 else ""
            if ip not in LOOP:
                out.append(f"H2 {name}: a port published beyond the loopback address")
        if str(sv.get("restart") or "no") not in ("no", '"no"'):
            out.append(f"C {name}: a restart policy that outlives the job")
        if sv.get("privileged") or sv.get("cap_add") or sv.get("pid") == "host":
            out.append(f"H2 {name}: a privilege beyond a plain container")
        envs = sv.get("environment") or {}
        envs = envs if isinstance(envs, dict) else dict(str(e).split("=", 1) for e in envs if "=" in str(e))
        for k, v in envs.items():
            if re.search(r"PASSWORD|SECRET|_KEY$|TOKEN", k) or re.search(r"://[^:/]+:[^@]+@", str(v)):
                if not re.fullmatch(r"\$\{HEAVY_[A-Z_]+:\?[^}]*\}", str(v)):
                    out.append(f"C {name}: {k} holds a value or a default, not the job's password")
        for v in sv.get("volumes") or []:
            src = str(v.get("source") if isinstance(v, dict) else v)
            if not (src.startswith("./cdc/") or src.startswith("${HEAVY_PRIVATE:?made in the job}/")):
                out.append(f"H4 {name}: a volume beyond the file's own made-up files and the job's private folder")
            if not str(v).endswith(":ro"):
                out.append(f"H4 {name}: a volume mounted writable")
    for sv in svcs.values():
        m = re.fullmatch(r"(?P<ref>[^@]+)@(?P<dig>sha256:[0-9a-f]{64})", str(sv.get("image") or ""))
        if m:
            repo, tag = m.group("ref").rsplit(":", 1)
            where = f"hub.docker.com/v2/repositories/{repo if '/' in repo else 'library/' + repo}/tags/{tag}"
            if not re.search(rf"(?m)^#\s+{re.escape(m.group('ref'))} {m.group('dig')} \({re.escape(where)}\b", text):
                out.append(f"H5 {m.group('ref')}: the digest is not recorded with its tag and where it was read")
    if "networks" in doc:
        out.append("H2 a network declared beyond the file's own default (a host or an outside one)")
    if images != IMAGES[service]:
        out.append(f"H5 the images are not the projects' ({sorted(images)})")
    if re.search(r"\$\{[A-Z_]+:-", text):
        out.append("C a variable with a default")
    return out


def requirements_refusals(text: str) -> list:
    """Every requirement pinned by version and by at least one sha256, and nothing else (no index, no link, no
    option but --hash, no editable or local path)."""
    out = []
    body = [ln for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    reqs = re.split(r"\n(?=\S)", "\n".join(body))
    if not body:
        out.append("H5 no requirement")
    for r in reqs:
        head = r.split("\n", 1)[0]
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*==[0-9][0-9A-Za-z.+!-]* \\", head):
            out.append(f"H5 a requirement not pinned by version alone: {head[:60]}")
            continue
        hashes = re.findall(r"(?m)^    --hash=sha256:([0-9a-f]{64})(?: \\)?$", r)
        rest = [ln for ln in r.split("\n")[1:] if not re.fullmatch(r"    --hash=sha256:[0-9a-f]{64}( \\)?", ln)]
        if not hashes or rest:
            out.append(f"H5 {head.split('==')[0]}: not pinned by its hashes alone")
    return out


def service_refusals(text: str) -> list:
    """PM4Py's small service: the loopback literal only, the kit's port, nothing logged, nothing written, no network
    module beyond its own listener."""
    out = []
    if not re.search(r'(?m)^HOST = "127\.0\.0\.1"$', text) or len(re.findall(r"ThreadingHTTPServer\(", text)) != 1 or \
            "ThreadingHTTPServer((HOST, port), Handler)" not in text:
        out.append("H2 the service binds beyond the loopback literal")
    if not re.search(r"(?m)^PORT = 8099$", text):
        out.append("H2 the service is not on the kit's port")
    if re.search(r"\b(open|write_text|write_bytes|to_csv|to_parquet|savefig)\(", text):
        out.append("H4 the service writes a file")
    if re.search(r"(?m)^\s*(import|from)\s+(socket|urllib|requests|httpx|ssl|ftplib|smtplib)\b", text):
        out.append("H2 the service reaches beyond its own listener")
    if not re.search(r"def log_message\(self, \*a\):\s+#[^\n]*\n\s+pass", text):
        out.append("H4 the service logs its requests")
    return out


# ── H: the workflow ─────────────────────────────────────────────────────────────────────────────────────────────

def test_g102_workflow_is_started_by_hand_loopback_only_secret_free_record_free_pinned_and_torn_down():
    text = WF.read_text(encoding="utf-8")
    assert workflow_refusals(text) == [], workflow_refusals(text)
    doc = yaml.safe_load(text)
    runs = {j: "\n".join(str(s.get("run") or "") for s in job["steps"]) for j, job in doc["jobs"].items()}
    #  each job runs the driver on its own tool, and the floor the backend job installs (test_w1972_'s filter)
    for jn, tool in {**DOCKER_JOBS, "heavy-pm4py": "pm4py", **WORKER_JOBS}.items():
        assert f"python scripts/heavy_ci.py {tool}" in runs[jn], jn
        assert FLOOR_INSTALL in runs[jn] and "requirements-floor.txt" not in runs[jn], jn
    assert FLOOR in (ROOT / ".github/workflows/spine.yml").read_text(encoding="utf-8")
    #  each tool in its own environment: a worker's site under its own folder, its lock written there (--site)
    for jn, lib in WORKER_JOBS.items():
        assert f'site="$RUNNER_TEMP/heavy/envs/{lib}/site"' in runs[jn] and f"-r .github/heavy/{lib}.requirements.txt" \
            in runs[jn], jn
        assert f"python scripts/worker_lock.py write {lib} " in runs[jn] and '--site "$site"' in runs[jn], jn
        assert f"--adapter agentic_core/lab/workers/{lib}_worker.py" in runs[jn], jn
        assert 'export WS_WORKER_ENVS="$RUNNER_TEMP/heavy/envs"' in runs[jn], jn
    #  Docling's lock as test_w3015_ reads it: the four packages, the same modules as the committed lock
    from agentic_core.lab import ext_runner as X
    mods = X.lock("docling")["modules"]
    assert f"--modules {','.join(mods)}" in runs["heavy-docling"]
    assert "--packages " + ",".join(m.replace("_", "-") for m in mods) in runs["heavy-docling"]
    #  the cdc job's order: the connector made, the made-up changes, the module, the change log, removal, passwords
    names = [s.get("name") or s.get("uses") for s in doc["jobs"]["heavy-cdc"]["steps"]]
    order = ["Change capture - ports check and start", "Change capture - the connector (validated, made, running)",
             "Change capture - the made-up changes", "Change capture - the change-capture module against it",
             "Change capture - the change log as Kafka holds it (counts and field names)",
             "Change capture - removal", "Remove this run's passwords"]
    assert [names.index(n) for n in order] == sorted(names.index(n) for n in order), names


#  REVIEW G102r1: the tika driver's step, where a planted line is added
TIKA_RUN = "        run: python scripts/heavy_ci.py tika\n"


def _tika(line: str):
    return lambda t: t.replace(TIKA_RUN, "        run: |\n          python scripts/heavy_ci.py tika\n"
                                         "          " + line + "\n")


@pytest.mark.parametrize("plant, refusal", [
    (lambda t: t.replace("on:\n  workflow_dispatch:\n", "on:\n  workflow_dispatch:\n  push:\n    branches: [ main ]\n"),
     "H1 a trigger"),
    (lambda t: t.replace("on:\n  workflow_dispatch:\n", "on:\n  schedule:\n    - cron: '0 3 * * 0'\n  workflow_dispatch:\n"),
     "H1 a trigger"),
    #  G151: the release image started without its caps, reachable beyond the loopback, or before the egress block; the
    #  change log's reader printing what it reads
    (lambda t: t.replace(" --cpus=0.25", ""), "H2 heavy-caps"),
    (lambda t: t.replace("--memory=1g --memory-swap=1g --cpus", "--memory=2g --memory-swap=2g --cpus"), "H2 heavy-caps"),
    (lambda t: t.replace("--publish=127.0.0.1:8000:8000", "--publish=8000:8000"), "H2 heavy-caps"),
    (lambda t: t.replace("run: python3 scripts/heavy_ci.py caps\n", "run: echo no\n"), "H2 heavy-caps: not built"),
    (lambda t: t.replace("run: python3 scripts/heavy_ci.py caps-together", "run: echo no"), "H2 heavy-caps: not built"),
    (lambda t: t.replace("caps_server.py:/caps_server.py:ro", "caps_server.py:/caps_server.py"), "H2 heavy-caps"),
    (lambda t: t.replace("changes_service.py' > /dev/null 2>&1", "changes_service.py'"), "H4 heavy-cdc"),
    (lambda t: t.replace("on:\n  workflow_dispatch:\n", "on:\n  workflow_dispatch:\n    inputs:\n      x:\n        type: string\n"),
     "H1 a trigger"),
    (lambda t: t.replace("permissions:\n  contents: read", "permissions:\n  contents: write"), "H1 the token"),
    (lambda t: t.replace("  heavy-duckdb:\n    name:", "  heavy-duckdb:\n    if: ${{ false }}\n    name:"),
     "H1 heavy-duckdb: the job runs under a condition"),
    (lambda t: t.replace("        run: python scripts/heavy_ci.py tika",
                         "        run: python scripts/heavy_ci.py tika\n        env:\n          K: ${{ secrets.TIKA }}"),
     "H3 a repository secret"),
    (lambda t: t.replace("            echo \"::add-mask::$v\"\n", ""), "H3 a password is written before it is masked"),
    (lambda t: t.replace("            echo \"::add-mask::$v\"\n", "            echo \"$v\"\n            echo \"::add-mask::$v\"\n"),
     "H3 the passwords' files are not private, or a password is printed"),
    (lambda t: t.replace("for k in HEAVY_PG_PASSWORD HEAVY_REF_PASSWORD; do", "for k in HEAVY_PG_PASSWORD; do"),
     "H3 the passwords made are not exactly"),
    (lambda t: t.replace("        run: python scripts/heavy_ci.py cdc\n",
                         "        run: |\n          python scripts/heavy_ci.py cdc\n          cat \"$RUNNER_TEMP/heavy/private/reference.properties\"\n"),
     "H3/H4 heavy-cdc"),
    (lambda t: t.replace("        run: python scripts/heavy_ci.py tika\n",
                         "        run: |\n          python scripts/heavy_ci.py tika\n          docker compose -f .github/heavy/tika.compose.yml logs tika\n"),
     "H3/H4 heavy-tika"),
    (lambda t: t.replace("      - name: Tika - removal",
                         "      - uses: actions/upload-artifact@v4\n        with:\n          name: x\n          path: x\n"
                         "      - name: Tika - removal"), "H4 heavy-tika: an action beyond"),
    (lambda t: t.replace("          python scripts/heavy_ci.py duckdb\n",
                         "          python scripts/heavy_ci.py duckdb\n          curl -X POST -d @x https://example.invalid/\n"),
     "H4 heavy-duckdb: a fetch"),
    (lambda t: t.replace("resolve/8f39ad3c0b4c58e9c2d2c84a38465abf757272d8/$f", "resolve/main/$f"),
     "H4 heavy-docling: a fetch"),
    (lambda t: t.replace(' -f /changes.sql > /dev/null', ' -f /changes.sql'), "H4 heavy-cdc: a container's output"),
    (lambda t: t.replace("echo \"containers: no route", "docker run -d -p 9998:9998 x\n          echo \"containers: no route", 1),
     "H2 heavy-tika: a container is started"),
    (lambda t: t.replace("-j REJECT", "-j ACCEPT"), "H2 heavy-tika: containers may reach"),
    (lambda t: t.replace("steps.egress.outcome == 'success'", "true"), "H2 heavy-cdc: a service starts under a condition"),
    (lambda t: t.replace("        id: egress\n", "        id: egress\n        continue-on-error: true\n", 1),
     "H2 heavy-tika: the egress block may fail"),
    (lambda t: t.replace("[ \"$rc\" -eq 0 ] || exit 1", "true", 1), "H2 heavy-tika: a service starts before"),
    (lambda t: t.replace(".github/heavy/pm4py_service.py > /dev/null 2>&1 &", ".github/heavy/pm4py_service.py 0 &"),
     "H2 heavy-pm4py"),
    (lambda t: t.replace("-r .github/heavy/duckdb.requirements.txt", "duckdb"), "H5 heavy-duckdb"),
    (lambda t: t.replace("--require-hashes --no-deps --only-binary :all: -r .github/heavy/pm4py.requirements.txt",
                         "-r .github/heavy/pm4py.requirements.txt"), "H5 heavy-pm4py"),
    (lambda t: t.replace("          " + FLOOR_INSTALL + "\n", "          " + FLOOR_INSTALL + "\n          pip install pytest\n",
                         1), "H5 heavy-tika"),
    (lambda t: t.replace("      - name: Tika - removal\n        if: ${{ always() }}", "      - name: Tika - removal"),
     "H6 heavy-tika"),
    (lambda t: t.replace("          git checkout -- locks/worker/duckdb.txt\n", ""), "H6 heavy-duckdb: the lock"),
    (lambda t: t.replace('          kill "$(cat "$RUNNER_TEMP/heavy/pm4py.pid" 2>/dev/null)" 2>/dev/null || true\n', ""),
     "H6 heavy-pm4py"),
    #  REVIEW G102r1: each found green before the review, red after
    (lambda t: t.replace(CHECKOUT, "actions/checkout@v4", 1), "H4 heavy-tika: an action beyond"),
    (lambda t: t.replace(SETUP_PYTHON, "actions/setup-python@v5", 1), "H4 heavy-tika: an action beyond"),
    (lambda t: t.replace("        with:\n          persist-credentials: false\n", "", 1),
     "H3 heavy-tika: the checkout keeps"),
    (lambda t: t.replace(FLOOR_INSTALL, FLOOR + " > requirements-floor.txt\n          pip install --no-deps -r "
                         "requirements-floor.txt", 1), "H5 heavy-tika: a Python install"),
    (_tika("pip3 install requests"), "H5 heavy-tika: a Python install"),
    (_tika("echo ${{ github['token'] }}"), "H3 an expression beyond"),
    (_tika("echo '${{ toJSON(github) }}' > /dev/null"),
     "H3 an expression beyond"),
    (_tika("docker pull alpine:latest"), "H5 heavy-tika: a docker command"),
    (_tika("docker build -t x ."), "H5 heavy-tika: a docker command"),
    (_tika("export PIP_EXTRA_INDEX_URL=https://example.invalid/simple"),
     "H5 heavy-tika: the Python installer"),
    (lambda t: t.replace(TIKA_RUN, TIKA_RUN + "        env:\n          PIP_INDEX_URL: https://example.invalid/simple\n"),
     "H5 heavy-tika: a step's environment steers"),
    (_tika("pip config set global.index-url https://example.invalid/s"),
     "H5 heavy-tika: the Python installer"),
    (_tika("python -c \"import urllib.request as u; u.urlopen('https://example.invalid/')\""),
     "H4 heavy-tika: a step runs inline code"),
    (_tika("cat .github/heavy/cdc/changes.sql"),
     "H4 heavy-tika: a step reads the made-up"),
    (_tika("ls >> \"$GITHUB_STEP_SUMMARY\""),
     "H4 heavy-tika: a step writes the summary"),
    (_tika("git push origin HEAD:main"), "H6 heavy-tika: a git command"),
    (_tika("git commit -am x"), "H6 heavy-tika: a git command"),
])
def test_g102_workflow_refusals_name_each_planted_defect(plant, refusal):
    text = WF.read_text(encoding="utf-8")
    bad = plant(text)
    assert bad != text, "the plant did not apply"
    got = workflow_refusals(bad)
    assert any(r.startswith(refusal) for r in got), (refusal, got)


def test_g102_every_workflow_beyond_the_base_three_is_started_by_hand_and_guarded():
    """H1 across the folder: a new workflow (or a new trigger on one started by hand) is refused here, so nothing of
    G100's or G102's runs on a push, a pull request or a schedule."""
    wfs = {p.name: p for p in (ROOT / ".github/workflows").glob("*.y*ml")}
    assert set(wfs) == BASE_WORKFLOWS | set(HAND_STARTED), sorted(wfs)
    for name, guard in HAND_STARTED.items():
        doc = yaml.safe_load(wfs[name].read_text(encoding="utf-8"))
        assert set(_trig(doc)) == {"workflow_dispatch"} and not _trig(doc)["workflow_dispatch"], name
        assert doc.get("permissions") == {"contents": "read"}, name
        assert (ROOT / "integration_tests" / guard).is_file(), guard
        assert not re.search(r"\$\{\{[^}]*\b(secrets|vars)\b", wfs[name].read_text(encoding="utf-8")), name


# ── C: the two compose files ────────────────────────────────────────────────────────────────────────────────────

def test_g102_compose_files_are_the_projects_pinned_loopback_only_and_hold_no_password():
    for svc, p in COMPOSE.items():
        text = p.read_text(encoding="utf-8")
        assert compose_refusals(svc, text) == [], (svc, compose_refusals(svc, text))
        doc = yaml.safe_load(text)
        assert doc["name"] == f"heavy-{svc}"
        published = [(n, port) for n, sv in doc["services"].items() for port in sv.get("ports") or []]
        from agentic_core.adapters import service as SV
        port = SV.HEAVY_SERVICES[svc].port
        #  CHANGED ON PURPOSE (G151): Kafka Connect is published on 8183, as the kit's 8083 is the change log's reader
        front = 8183 if svc == "cdc" else port
        assert published == [("tika" if svc == "tika" else "postgres", f"127.0.0.1:{front}:{port}")], published
        rel = p.relative_to(ROOT).as_posix()
        assert not re.match(r"(Dockerfile|docker-compose|deploy/|requirements|locks/|render\.yaml)", rel), rel
    #  the change-capture file: one namespace, so every host the connector names is the loopback literal
    cdc = yaml.safe_load(COMPOSE["cdc"].read_text(encoding="utf-8"))["services"]
    assert cdc["kafka"]["network_mode"] == cdc["connect"]["network_mode"] == "service:postgres"
    from agentic_core.migration import cdc as CDC
    cfg = json.loads((HEAVY / "cdc/connector.json").read_text(encoding="utf-8"))
    assert CDC.config_refusal(cfg) is None and cfg["database.hostname"] == "127.0.0.1"
    assert cfg["database.password"].startswith("${file:/run/secrets/reference.properties:")
    assert cdc["connect"]["environment"]["BOOTSTRAP_SERVERS"] == "127.0.0.1:9092"


@pytest.mark.parametrize("svc, plant, refusal", [
    ("tika", lambda t: t.replace('"127.0.0.1:9998:9998"', '"9998:9998"'), "H2 tika: a port published"),
    ("cdc", lambda t: t.replace('"127.0.0.1:8183:8083"', '"0.0.0.0:8083:8083"'), "H2 postgres: a port published"),
    ("cdc", lambda t: t.replace('network_mode: "service:postgres"', "network_mode: host", 1), "H2 kafka: a network"),
    ("tika", lambda t: t.replace("tags/4.3.0,", "tags/latest,"), "H5 apache/tika:4.3.0: the digest is not"),
    #  REVIEW G102r1: a host network by a networks key (found green before the review)
    ("cdc", lambda t: t + "networks:\n  default:\n    name: host\n    external: true\n", "H2 a network declared"),
    ("tika", lambda t: t.replace('    restart: "no"', '    networks: [outside]\n    restart: "no"'),
     "H2 tika: a network beyond"),
    ("cdc", lambda t: re.sub(r"(image: apache/kafka:3\.9\.2)@sha256:[0-9a-f]{64}", r"\1", t), "H5 kafka: the image"),
    ("cdc", lambda t: t.replace("${HEAVY_PG_PASSWORD:?made in the job}", "postgres"), "C postgres: POSTGRES_PASSWORD"),
    ("cdc", lambda t: t.replace("${HEAVY_REF_PASSWORD:?made in the job}", "${HEAVY_REF_PASSWORD:-x}"), "C "),
    ("tika", lambda t: t.replace('restart: "no"', "restart: always"), "C tika: a restart policy"),
    ("cdc", lambda t: t.replace("./cdc/changes.sql:/changes.sql:ro", "/var/run/docker.sock:/var/run/docker.sock"),
     "H4 postgres: a volume"),
])
def test_g102_compose_refusals_name_each_planted_defect(svc, plant, refusal):
    text = COMPOSE[svc].read_text(encoding="utf-8")
    bad = plant(text)
    assert bad != text, "the plant did not apply"
    got = compose_refusals(svc, bad)
    assert any(r.startswith(refusal) for r in got), (refusal, got)


def floor_requirements_text() -> str:
    """REVIEW G102r1: the backend job's floor (requirements.txt through FLOOR's filter, its markers read for a CPython
    3.12 Linux x86_64 runner), each package pinned by every sha256 poetry.lock holds for that version."""
    import tomllib
    from packaging.markers import Marker
    env = {"python_version": "3.12", "python_full_version": "3.12.0", "platform_system": "Linux",
           "sys_platform": "linux", "platform_python_implementation": "CPython", "implementation_name": "cpython",
           "platform_machine": "x86_64", "os_name": "posix", "platform_release": "", "platform_version": "",
           "implementation_version": "3.12.0", "extra": ""}
    drop = re.compile(FLOOR.split("'")[1])
    norm = lambda n: re.sub(r"[-_.]+", "-", n).lower()  # noqa: E731
    lock = tomllib.loads((ROOT / "poetry.lock").read_text(encoding="utf-8"))
    files = {(norm(p["name"]), p["version"]): p.get("files") or [] for p in lock["package"]}
    out = ["#  G102, review 1 (2026-12-24): the backend job's floor for .github/workflows/heavy_tools_live.yml ONLY, "
           "installed",
           "#  with pip --require-hashes --no-deps --only-binary :all:. requirements.txt through the backend job's filter",
           "#  (test_w1972_'s), its markers read for CPython 3.12 on Linux x86_64, each package pinned by every sha256",
           "#  poetry.lock holds for that version. Made by test_g102_heavy_ci.floor_requirements_text(), which the R guard",
           "#  holds this file equal to: the product's lock stays frozen and is only read."]
    for raw in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        ln = raw.strip()
        m = re.fullmatch(r"([A-Za-z0-9][A-Za-z0-9._-]*)==([^\s;]+)\s*(?:;\s*(.*))?", ln)
        if not m or drop.match(ln) or (m.group(3) and not Marker(m.group(3)).evaluate(env)):
            continue
        hashes = sorted({f["hash"].split(":", 1)[1] for f in files[(norm(m.group(1)), m.group(2))]
                         if f["hash"].startswith("sha256:")})
        assert hashes, m.group(1)
        out.append(f"{m.group(1)}=={m.group(2)} \\")
        out += [f"    --hash=sha256:{h} \\" for h in hashes[:-1]] + [f"    --hash=sha256:{hashes[-1]}"]
    return "\n".join(out) + "\n"


def test_g102_review1_the_floor_is_hash_pinned_from_the_frozen_lock():
    """REVIEW G102r1: the floor each job installs is FLOOR's set exactly, each by the lock's hashes (no unhashed pip)."""
    assert REQUIREMENTS["floor"].read_text(encoding="utf-8") == floor_requirements_text()
    body = REQUIREMENTS["floor"].read_text(encoding="utf-8")
    names = set(re.findall(r"(?m)^([A-Za-z0-9][A-Za-z0-9._-]*)==", body))
    assert len(names) >= 80 and not {"torch", "triton", "torchsde"} & names, len(names)


# ── R: the requirement files and the layout files; the product's lock frozen ─────────────────────────────────────

def test_g102_requirements_pin_every_package_by_version_and_hash_and_the_products_lock_is_frozen():
    pins = {}
    for name, p in REQUIREMENTS.items():
        text = p.read_text(encoding="utf-8")
        assert requirements_refusals(text) == [], (name, requirements_refusals(text))
        pins[name] = dict(re.findall(r"(?m)^([A-Za-z0-9][A-Za-z0-9._-]*)==(\S+) \\$", text))
        rel = p.relative_to(ROOT).as_posix()
        assert not re.match(r"(requirements|locks/|poetry|pyproject)", rel), rel
    #  the versions the round names (the adapters are written against them; Docling's are the Owner's Sitting 1 pins)
    assert pins["duckdb"] == {"duckdb": "2.0.1"}
    assert pins["openlineage"]["openlineage-python"] == "1.56.0"
    assert pins["pm4py"]["pm4py"] == "2.7.23.18"
    from agentic_core.lab import ext_runner as X
    owner = {r.split("==")[0]: r.split("==")[1].split(" ;")[0] for r in X.lock("docling")["requirements"]}
    assert owner and all(pins["docling"].get(k) == v for k, v in owner.items()), (owner, pins["docling"])
    #  pytest as the product's dev group pins it, beside the floor's packaging
    floor = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    assert pins["pytest"]["pytest"] == "8.4.2" and f"packaging=={pins['pytest']['packaging']} " in floor
    #  the layout files: three, each by its sha256, under the model's folder name
    rows = [ln.split() for ln in LAYOUT.read_text(encoding="utf-8").splitlines() if ln and not ln.startswith("#")]
    assert [r[1] for r in rows] == [f"docling-project--docling-layout-heron/{f}" for f in
                                    ("config.json", "preprocessor_config.json", "model.safetensors")]
    assert all(re.fullmatch(r"[0-9a-f]{64}", r[0]) for r in rows)
    #  THE PRODUCT'S LOCK STAYS FROZEN (G91's bytes), and no CI-only package reaches it or a committed worker lock
    from test_g60_heavy_tools import _lock_unchanged
    assert _lock_unchanged() == []
    for f in ("poetry.lock", "requirements.txt", "pyproject.toml"):
        text = (ROOT / f).read_text(encoding="utf-8").lower()
        for pkg in ("pm4py", "openlineage-python", "duckdb", "docling"):
            assert not re.search(rf"(?m)^(name = \"|){re.escape(pkg)}(\"|==| =)", text), (f, pkg)
    for lib in ("duckdb", "openlineage"):
        assert X.lock(lib)["status"] == "pending", lib
    #  every file the workflow reads is tracked (CI sees only tracked files; the tree's .gitignore drops *.txt)
    import subprocess
    tracked = set(subprocess.run(["git", "ls-files", "-z", ".github/heavy"], cwd=str(ROOT), capture_output=True,
                                 timeout=120).stdout.decode("utf-8").split("\0"))
    wf = WF.read_text(encoding="utf-8")
    named = set(re.findall(r"\.github/heavy/[A-Za-z0-9_./-]+\.(?:txt|yml|py|sha256)", wf))
    assert named and named <= tracked, sorted(named - tracked)
    assert {f"cdc/{n}" for n in ("init.sh", "changes.sql", "connector.json")} <= {t[len(".github/heavy/"):] for t in
                                                                                tracked}


@pytest.mark.parametrize("plant, refusal", [
    (lambda t: t.replace("duckdb==2.0.1 \\", "duckdb>=2.0 \\"), "H5 a requirement not pinned"),
    (lambda t: re.sub(r"(?m)^    --hash=sha256:[0-9a-f]{64}$", "", t), "H5 duckdb: not pinned by its hashes"),
    (lambda t: t + "--index-url https://example.invalid/simple\n", "H5 a requirement not pinned"),
    (lambda t: t + "git+https://example.invalid/duckdb.git\n", "H5 a requirement not pinned"),
])
def test_g102_requirements_refusals_name_each_planted_defect(plant, refusal):
    text = REQUIREMENTS["duckdb"].read_text(encoding="utf-8")
    bad = plant(text)
    assert bad != text
    got = requirements_refusals(bad)
    assert any(r.startswith(refusal) for r in got), (refusal, got)


# ── PM4Py's small service ───────────────────────────────────────────────────────────────────────────────────────

def _service_module():
    spec = importlib.util.spec_from_file_location("g102_pm4py_service", str(SERVICE_PY))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_g102_service_is_loopback_only_answers_the_kits_endpoints_and_is_the_one_file_naming_the_library():
    text = SERVICE_PY.read_text(encoding="utf-8")
    assert service_refusals(text) == [], service_refusals(text)
    for bad, refusal in ((text.replace('HOST = "127.0.0.1"', 'HOST = "0.0.0.0"'), "H2 the service binds"),
                         (text.replace("PORT = 8099", "PORT = 80"), "H2 the service is not on the kit's port"),
                         (text.replace("    def log_message(self, *a):                      # nothing is logged: no "
                                       "request line, no value\n        pass\n", ""), "H4 the service logs"),
                         (text.replace("import json\n", "import json\nimport socket\n"), "H2 the service reaches")):
        assert bad != text and any(r.startswith(refusal) for r in service_refusals(bad)), refusal
    from agentic_core.adapters import service as SV
    mod = _service_module()
    assert mod.HOST == "127.0.0.1" and mod.PORT == SV.HEAVY_SERVICES["pm4py"].port
    #  the module imports PM4Py only inside its functions (loading it here never needs the library)
    assert "pm4py" not in sys.modules
    #  the one tracked file beyond the fixtures that imports the library is this one (test_w3126_'s L1 admits it)
    import subprocess
    tracked = subprocess.run(["git", "ls-files", "-z"], cwd=str(ROOT), capture_output=True, timeout=120).stdout
    files = [f for f in tracked.decode("utf-8", "replace").split("\0") if f.endswith(".py")]
    rx = re.compile(r"^\s*(?:import\s+pm4py|from\s+pm4py\b)", re.M)
    importing = [f for f in files if not f.startswith("integration_tests/fixtures/")
                 and rx.search((ROOT / f).read_text(encoding="utf-8", errors="replace"))]
    assert importing in ([], [".github/heavy/pm4py_service.py"]), importing


# ── D: the driver ───────────────────────────────────────────────────────────────────────────────────────────────

MADE_UP_VALUES = ("Bexima", "Dummerfield", "Corvane", "Synthwick", "example.org", "example.net", "Delivery note 0042",
                  "Samplewood", "Mockridge", "Sampleford", "Mockbury", "three made-up crates")


class _Stand(http.server.BaseHTTPRequestHandler):
    """A stand-in for a heavy service on 127.0.0.1: it answers from the service's recording (the kit's shapes), or as
    the test sets (ANSWERS: (method, path) -> (status, body, content type)). Every request's method and path kept."""
    seen: list = []
    answers: dict = {}

    def log_message(self, *a):
        pass

    def _reply(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n) if n else b""
        path = self.path.split("?")[0]
        self.seen.append((self.command, path, len(body)))
        status, ans, ctype = self.answers.get((self.command, path), (404, {"error": "no"}, "application/json"))
        raw = ans if isinstance(ans, bytes) else json.dumps(ans).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    do_GET = do_PUT = do_POST = _reply


def _stand(answers):
    h = type("H", (_Stand,), {"seen": [], "answers": answers})
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, h, srv.server_address[1]


def _on_port(monkeypatch, name, port):
    """The kit's service moved to the stand-in's port for this test (the dataclass is frozen: replaced, then put
    back by monkeypatch); its switch recorded first so the driver's own setting is undone when the test ends."""
    from agentic_core.adapters import service as SV
    svc = SV.HEAVY_SERVICES[name]
    monkeypatch.setitem(SV.HEAVY_SERVICES, name, dataclasses.replace(svc, port=port))
    monkeypatch.setenv(svc.switch, "false")


def _recorded(name):
    from agentic_core.adapters import recorded as R, service as SV
    return R.load(ROOT / SV.HEAVY_SERVICES[name].recording)


def _said_clean(text, tool):
    lines = [ln for ln in text.splitlines() if ln]
    assert lines and all(ln.startswith(f"{tool}: ") for ln in lines), lines
    for v in MADE_UP_VALUES:
        assert v not in text, (v, text)
    return lines


def test_g102_driver_pm4py_reads_the_graph_and_says_names_and_counts_only(monkeypatch):
    import heavy_ci as H
    rec = _recorded("pm4py")
    answers = {(e["method"], e["path"]): (e["status"], e["body"], "application/json") for e in rec["exchanges"]}
    srv, h, port = _stand(answers)
    try:
        _on_port(monkeypatch, "pm4py", port)
        out = io.StringIO()
        code = H.pm4py(H.Run("pm4py", out))
        lines = _said_clean(out.getvalue(), "pm4py")
        assert code == 0, lines
        assert "pm4py: read whole" in lines and any("the graph equals the recorded one: yes" in ln for ln in lines)
        assert ("POST", "/discover", h.seen[-1][2]) in h.seen and all(p in ("/health", "/discover") for _, p, _ in h.seen)
        #  a graph one edge different: said as differs, never the edge's activities' values beyond the kit's names
        bad = json.loads(json.dumps(answers[("POST", "/discover")]))
        bad[1]["edges"] = bad[1]["edges"][:-1]
        h.answers[("POST", "/discover")] = bad
        out2 = io.StringIO()
        assert H.pm4py(H.Run("pm4py", out2)) == 1
        assert any("the graph equals the recorded one: no" in ln for ln in out2.getvalue().splitlines())
    finally:
        srv.shutdown()
        srv.server_close()


def test_g102_driver_tika_sends_only_screened_made_up_pdfs_and_says_counts_not_text(monkeypatch):
    import heavy_ci as H
    rec = _recorded("tika")
    text = [e for e in rec["exchanges"] if e["path"] == "/rmeta/text"][0]["body"]
    answers = {("GET", "/version"): (200, b"Apache Tika (made-up stand-in)", "text/plain"),
               ("PUT", "/rmeta/text"): (200, [dict(text[0], **{"tk:content": text[0]["tk:content"] +
                                                                " Page two of the same made-up order."})],
                                        "application/json")}
    srv, h, port = _stand(answers)
    try:
        _on_port(monkeypatch, "tika", port)
        out = io.StringIO()
        code = H.tika(H.Run("tika", out))
        lines = _said_clean(out.getvalue(), "tika")
        #  G151 (the first live run): /version answers one line of plain text, asked for as such; the text is read from the
        #  release's own field, whose names the run says; the shapes are the recording's
        assert code == 0 and "tika: GET /version: answered one line of plain text" in lines, lines
        assert "tika: a field of the answer: tk:content (str)" in lines and "tika: read whole" in lines, lines
        assert sum("the made-up words read back: yes" in ln for ln in lines) == 2, lines
        #  a warm-up parse and the two screened PDFs: three PUTs of exactly the made-up PDFs' bytes
        pdfs = H.made_up_pdfs()
        puts = [n for m, p, n in h.seen if m == "PUT"]
        assert puts == [len(pdfs[0][1]), len(pdfs[0][1]), len(pdfs[1][1])], puts
        assert {p for _, p, _ in h.seen} <= {"/version", "/rmeta/text"}
    finally:
        srv.shutdown()
        srv.server_close()


def test_g102_driver_cdc_checks_the_connector_first_and_says_a_missing_change_log_as_a_difference(monkeypatch):
    import heavy_ci as H
    rec = _recorded("cdc")
    answers = {(e["method"], e["path"]): (e["status"], e["body"], "application/json") for e in rec["exchanges"]
               if e["path"] != "/changes"}
    srv, h, port = _stand(answers)
    try:
        _on_port(monkeypatch, "cdc", port)
        out = io.StringIO()
        code = H.cdc(H.Run("cdc", out))
        lines = _said_clean(out.getvalue(), "cdc")
        assert code == 1 and any("the connector's configuration checked: loopback host" in ln for ln in lines)
        assert any(ln.startswith("cdc: customers: refused (the service answered 404)") for ln in lines), lines
        assert "cdc: differs" in lines
        #  the connector's configuration is read before any change, and nothing is ever written to the connector set
        paths = [p for _, p, _ in h.seen]
        #  (G151: the driver first waits for the change log's reader to answer at all, on its root)
        assert paths[0] == "/" and paths[1].endswith("/config") and all(m == "GET" for m, _, _ in h.seen)
        #  a configuration with a password in clear stops the run before any change is read (its value never said)
        h.answers = {k: v for k, v in answers.items()}
        cfg_key = ("GET", "/connectors/workstation-reference/config")
        h.answers[cfg_key] = (200, dict(answers[cfg_key][1], **{"database.password": "a-made-up-secret-g102"}),
                              "application/json")
        h.seen.clear()
        out2 = io.StringIO()
        assert H.cdc(H.Run("cdc", out2)) == 1
        assert "a-made-up-secret-g102" not in out2.getvalue() and "in clear" in out2.getvalue()
        assert not [p for _, p, _ in h.seen if p == "/changes"]
    finally:
        srv.shutdown()
        srv.server_close()


def test_g102_driver_cdc_topic_says_counts_and_field_names_never_a_value():
    import heavy_ci as H
    after = {"id": 7001, "first_name": "Bexima", "last_name": "Dummerfield", "email": "bexima.dummerfield@example.org",
             "company_name": "Mockridge Cycles Ltd (made up)", "town": "Sampleford"}
    msgs = [json.dumps({"schema": {"type": "struct"}, "payload": {"before": None, "after": after, "op": op,
                                                                  "source": {"db": "workstation_reference"},
                                                                  "ts_ms": 1}}) for op in ("r", "c", "u")]
    msgs += [json.dumps({"schema": {}, "payload": {"before": after, "after": None, "op": "d", "source": {}, "ts_ms": 2}}),
             "null", "not json at all"]
    out = io.StringIO()
    assert H.cdc_topic(H.Run("cdc-topic", out), "customers", io.StringIO("\n".join(msgs))) == 0
    lines = _said_clean(out.getvalue(), "cdc")
    assert "4 message(s) (ops c 1, d 1, r 1, u 1), 1 tombstone(s), 1 not JSON" in lines[0], lines
    assert "after.first_name" in lines[1] and "source" in lines[1] and "workstation_reference" not in out.getvalue()
    with pytest.raises(H.Stop):
        H.cdc_topic(H.Run("cdc-topic", io.StringIO()), "customers; drop", io.StringIO(""))


def test_g102_driver_stops_on_a_worker_not_pinned_writes_its_summary_and_connects_to_the_loopback_only(
        monkeypatch, tmp_path, request):
    import heavy_ci as H
    #  PR 499: the driver's main() points DATA_DIR and its siblings at its own fresh root (in os.environ, as a CI
    #  step must); run in a test worker, that would leave the worker on a store not its own. The whole environment
    #  is put back when this test ends (test_xdist_iso caught it)
    _env = dict(os.environ)
    request.addfinalizer(lambda: (os.environ.clear(), os.environ.update(_env)))
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    for lib in ("duckdb", "openlineage"):
        out = io.StringIO()
        monkeypatch.setattr(sys, "stdout", out)
        code = H.main([lib])
        monkeypatch.undo()
        monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
        assert code == 2 and f"{lib}: STOPPED - locks/worker/{lib}.txt is pending" in out.getvalue(), out.getvalue()
    text = summary.read_text(encoding="utf-8")
    assert "### Heavy tools in CI: duckdb (a step was refused)" in text and "openlineage: STOPPED" in text
    assert H.main(["nothing"]) == 2 and H.main(["cdc-topic"]) == 2
    #  the driver's own source: the loopback literal only, no proxy, no redirect, no switch typed, no credential read
    src = (ROOT / "scripts/heavy_ci.py").read_text(encoding="utf-8")
    hosts = set(re.findall(r"http://([^/\"'{}\s]+)", src)) | set(re.findall(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", src))
    assert hosts == {"127.0.0.1"} and 'HOST = "127.0.0.1"' in src and "{HOST}" in src, hosts
    assert "ProxyHandler({})" in src and "class _NoRedirect" in src
    assert not re.search(r"\b(SERVICE|WORKER)_(CDC|TIKA|PM4PY|OPENLINEAGE|DUCKDB)\b", src)
    assert not re.search(r"PASSWORD|run\.env|reference\.properties", src)
    assert not re.search(r"\bimport (requests|httpx|socket)\b", src)


# ── A: the adapters ─────────────────────────────────────────────────────────────────────────────────────────────

def test_g102_adapter_the_lineage_librarys_is_allowed_named_by_its_pending_lock_and_imports_nothing_at_load():
    import ast
    from agentic_core.lab import ext_runner as X
    rel = "agentic_core/lab/workers/openlineage_worker.py"
    assert rel in X.ADAPTERS
    child = (ROOT / "agentic_core/lab/_ext_child.py").read_text(encoding="utf-8")
    assert f'"{rel}")' in child or f'"{rel}",' in child
    head = X.lock("openlineage")
    assert head["adapter"] == rel and head["status"] == "pending" and "openlineage" in X.refused_modules()
    for name in ("openlineage_worker.py", "duckdb_worker.py"):
        tree = ast.parse((ROOT / "agentic_core/lab/workers" / name).read_text(encoding="utf-8"))
        top = {a.name.split(".")[0] for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))
               for a in n.names} | {n.module.split(".")[0] for n in tree.body if isinstance(n, ast.ImportFrom)
                                    and n.module}
        assert top <= {"os", "re", "json", "sys", "importlib"}, (name, top)
    #  the answers carry names, classes and counts only: no message of an error, no value of an event
    src = (ROOT / rel).read_text(encoding="utf-8")
    assert '"error": e.__class__.__name__' in src and "str(e)" not in src
    dsrc = (ROOT / "agentic_core/lab/workers/duckdb_worker.py").read_text(encoding="utf-8")
    assert '"error": e.__class__.__name__' in dsrc and "str(e)" not in dsrc
    #  the lead stays a lead: evaluate() is still refused before anything is started (no promotion here)
    from agentic_core.migration import lineage_export as LE
    with pytest.raises(LE.Refused, match="WORKER_OPENLINEAGE is off"):
        LE.evaluate([])


def test_g102_adapter_duckdb_tries_the_three_refusals_and_the_lineage_adapter_reads_events_stepwise():
    """The adapters' own logic, driven with stand-in libraries in this process (the real ones run in CI and in the
    legs below): DuckDB's refusals op runs exactly the three tries on the locked connection; the lineage adapter
    reports the step a refusal came at and the paths the serialisation adds, by name."""
    spec = importlib.util.spec_from_file_location("g102_duck", str(ROOT / "agentic_core/lab/workers/duckdb_worker.py"))
    D = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(D)
    ran = []

    class Con:
        def execute(self, stmt, *a):
            ran.append(stmt)
            if stmt in [t for _, t in D.TRIES]:
                raise RuntimeError("a made-up refusal holding a value 7001")
            return self

        def fetchall(self):
            return []

        def close(self):
            pass

    fake = type(sys)("duckdb")
    fake.connect = lambda *_: Con()
    fake.__version__ = "0.0.0-stand-in"
    sys.modules["duckdb"] = fake
    try:
        got = D.handle({"op": "refusals"})
    finally:
        sys.modules.pop("duckdb", None)
    assert ran[:4] == list(D.LOCKED) and ran[4:] == [t for _, t in D.TRIES]
    assert got["tries"] == {k: {"refused": True, "error": "RuntimeError"} for k, _ in D.TRIES}
    assert "7001" not in json.dumps(got)
    with pytest.raises(ValueError):
        D.handle({"op": "anything"})
    spec = importlib.util.spec_from_file_location("g102_ol", str(ROOT / "agentic_core/lab/workers/openlineage_worker.py"))
    O = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(O)
    assert O._paths({"a": {"b": [{"c": 1}]}}) == {"a", "a.b", "a.b[].c"}
    with pytest.raises(ValueError):
        O.handle({"op": "evaluate", "events": []})


def _real_envs(lib):
    base = os.environ.get("G102_WORKER_ENVS") or ""
    site = pathlib.Path(base) / lib / "site" if base else None
    if not site or not site.is_dir():
        pytest.skip(f"no real {lib} environment placed (G102_WORKER_ENVS/{lib}/site): the CI job runs it")
    return pathlib.Path(base)


def _pinned_lock(tmp_path, lib, packages, envs):
    import worker_lock as W
    folder = tmp_path / "locks"
    folder.mkdir(exist_ok=True)
    adapter = f"agentic_core/lab/workers/{lib}_worker.py"
    (folder / f"{lib}.txt").write_text(W.render(lib, [lib], packages, "G102 guard", adapter,
                                                str(envs / lib / "site")), encoding="utf-8")
    return folder


def test_g102_adapter_lineage_with_the_real_library_when_placed(monkeypatch, tmp_path):
    envs = _real_envs("openlineage")
    from agentic_core.lab import ext_runner as X
    from agentic_core.migration import lineage_export as LE  # noqa: F401
    import heavy_ci as H
    folder = _pinned_lock(tmp_path, "openlineage", ["openlineage-python"], envs)
    monkeypatch.setenv("WS_WORKER_ENVS", str(envs))
    events = H._made_up_events()
    got = X.run("openlineage", {"op": "evaluate", "events": events + [dict(events[0], eventTime="yesterday")]},
                folder=folder, seconds=120)
    assert got["outcome"] == "answered", got
    res = got["result"]
    assert res["valid"] == len(events) and res["results"][-1]["valid"] is False
    assert "schemaURL" in res["results"][0]["added_by_library"] and not res["results"][0]["left_out_by_library"]


def test_g102_adapter_duckdb_with_the_real_library_when_placed(monkeypatch, tmp_path):
    """FU-2979's run, with the real library: on Linux under the sandbox block DuckDB 2.0.1 does not start, because its
    own import loads ctypes (duckdb/_sources/arrow.py), which the block refuses (FU-3071). This leg holds that state as
    found; when a person's ruling lets a worker environment load it, the leg is turned to the answer's columns."""
    envs = _real_envs("duckdb")
    from agentic_core.lab import ext_runner as X
    import heavy_ci as H
    folder = _pinned_lock(tmp_path, "duckdb", ["duckdb"], envs)
    monkeypatch.setenv("WS_WORKER_ENVS", str(envs))
    got = X.run("duckdb", {"op": "profile", "file": "staged.csv", "kind": "csv"}, folder=folder, seconds=120,
                inputs={"staged.csv": H.MADE_UP_CSV})
    if got["outcome"] == "answered":
        assert [c["column"] for c in got["result"]["columns"]] == H.MADE_UP_COLUMNS
        tries = X.run("duckdb", {"op": "refusals"}, folder=folder, seconds=120)["result"]["tries"]
        assert all(t["refused"] for t in tries.values()), tries
    else:
        assert "native code through ctypes" in str(got["why"]), got


# ── the rows ────────────────────────────────────────────────────────────────────────────────────────────────────

def test_g102_rows_close_only_on_a_green_run_kept_and_the_dispatch_is_written_down():
    rows = {r["id"]: r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    for rid in ("FU-2977", "FU-2763", "FU-2978", "FU-2979"):
        #  CHANGED ON PURPOSE (G151, W3491): the runs were made and are kept (test_g151_records_ holds each row to its own)
        assert (rows[rid]["status"], rows[rid].get("closed_by")) in (("open", None), ("done", "W3491")), rid
        assert "G102" in rows[rid]["note"], rid
        assert "gh workflow run heavy_tools_live.yml" in rows[rid]["note"], rid
    dep = (ROOT / "docs/DEPLOYMENT.md").read_text(encoding="utf-8")
    assert "heavy_tools_live.yml" in dep and "gh workflow run heavy_tools_live.yml --ref main" in dep


@pytest.mark.parametrize("a, b, refusal", [
    ("fetch --quiet --depth 1 https://github.com/google-agentic-commerce/AP2 b4587ac1d055888a73b4b21750973cffba961793",
     "fetch --quiet --depth 1 https://github.com/google-agentic-commerce/AP2 main", "H6 heavy-ap2: a git command"),
    ("bash .github/heavy/no_network.sh python -m pytest -q -s --tb=short -p no:cacheprovider .github/heavy/test_sdk_a2a_live.py",
     "python -m pytest -q -s --tb=short -p no:cacheprovider .github/heavy/test_sdk_a2a_live.py", "H2 heavy-a2a: not its"),
    ("-r .github/heavy/ap2.requirements.txt", "ap2", "H5 heavy-ap2: a Python install")])
def test_g44b_review2_an_sdk_job_unpinned_or_with_a_network_is_refused(a, b, refusal):
    text = WF.read_text(encoding="utf-8")
    assert a in text and any(w.startswith(refusal) for w in workflow_refusals(text.replace(a, b))), refusal


def test_g44b_review2_the_sdks_run_where_only_the_loopback_exists_and_nothing_of_the_product_imports_them():
    """The one wrapper makes a network namespace, checks that the loopback is alone in it and gives the command back its
    own account; the harness never reaches the product's code, and the SDKs' versions are the register's own pins."""
    sh = (HEAVY / "no_network.sh").read_text(encoding="utf-8")
    assert "set -euo pipefail" in sh and re.search(r'(?m)^exec sudo -n env "\$\{held\[@\]\}" unshare --net -- bash -c', sh)
    assert '[ "$(ip -o link | wc -l)" -eq 1 ] ||' in sh and "exit 1" in sh and 'setpriv --reuid="$SUDO_UID"' in sh
    assert "TOKEN" not in sh and "SECRET" not in sh and "GITHUB" not in sh
    reg = {r["namespace"]: r for r in json.loads((ROOT / "docs/PROTOCOL_REGISTER.json").read_text(encoding="utf-8"))["rows"]}
    pin = next(ln for ln in (ROOT / "locks/worker/a2a.txt").read_text(encoding="utf-8").splitlines() if ln.startswith("a2a-sdk=="))
    assert pin.split(" ")[0] + " \\" in REQUIREMENTS["a2a"].read_text(encoding="utf-8")
    assert SDK_JOBS["heavy-ap2"][2] in json.dumps(reg["AP2"]["sdk"]["packages"])
    assert not re.search(r"(?m)^ap2==", REQUIREMENTS["ap2"].read_text(encoding="utf-8")), "the package index's ap2 is refused"
    names = ("a2a_sdk_client", "ap2_sdk_child", "test_sdk_a2a_live", "test_sdk_ap2_live")
    for f in (ROOT / "agentic_core").rglob("*.py"):
        t = f.read_text(encoding="utf-8", errors="replace")
        assert not any(n in t for n in names), f
