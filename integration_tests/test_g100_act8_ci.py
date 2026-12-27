"""G100 (FU-2845, FU-2962; the Owner's word of 23 Dec 2026, "act 8 in CI ok"): act 8's live run as a GitHub Actions
workflow started by hand, .github/workflows/act8_live.yml, with the two services' release compose files in
.github/act8/ and the job's driver scripts/act8_ci.py.

Guards (test_g100_workflow_, test_g100_compose_, test_g100_driver_):
W1 STARTED BY HAND ONLY: the one trigger is workflow_dispatch (no input), the token reads the code only, one job with
   a time limit and no condition;
W2 LOOPBACK ONLY: every published port in either compose file is bound to 127.0.0.1; no host network; the workflow
   publishes no port itself and starts no container but through the two files; the repository's ports check runs
   before each start; containers are kept from reaching beyond the runner before anything starts;
W3 NO SECRET: no repository secret, token or variable is named; every password is made in the job, masked before it
   is written, kept in the runner's private temporary folder and removed at the end; nothing prints it;
W4 NO ARTIFACT: the job uses only checkout and setup-python; it uploads, caches and posts nothing; it prints no
   container's log;
W5 PINNED: every image is the release's own, pinned by digest, and the job pulls none other;
W6 TORN DOWN: each service is removed (containers, volumes and images) in a step that always runs;
C  the compose files hold no password and no default for one, and no restart policy that outlives the job;
D  the driver: connects only to 127.0.0.1 with no proxy and no redirect; makes the credential as act 8's hands do,
   masks it at once and never says it; sets the switch and credential only in its children's environment; says only
   the loader's and the live test's lines.
Each W and C guard is also driven against a planted defect (the refusal is named). NOTHING CONNECTS OUTWARD: the
services are stand-ins on 127.0.0.1; every key and password is made up per run."""
from __future__ import annotations

import http.server
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import threading
import uuid

import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

WF = ROOT / ".github/workflows/act8_live.yml"
COMPOSE = {"twenty": ROOT / ".github/act8/twenty.compose.yml", "erpnext": ROOT / ".github/act8/erpnext.compose.yml"}
#  CHANGED ON PURPOSE (batch L landing, 2026-12-26): the actions by their full commit and every Python install by hash, as
#  heavy_tools_live.yml has them; the two files are test_g102_'s (it holds the floor's equal to the backend job's filter)
USES_OK = {"actions/checkout@11d5960a326750d5838078e36cf38b85af677262",
           "actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065"}
PIP_OK = {"pip install --quiet --require-hashes --no-deps --only-binary :all: -r .github/heavy/%s.requirements.txt" % n
          for n in ("floor", "pytest")}
LOOP = ("127.0.0.1", "::1")
#  the release images act 8 names, by repository and tag (twenty/v2.74.0's compose file; frappe_docker v5.0.0+f16)
RELEASE_IMAGES = {"twenty": {"twentycrm/twenty:v2.74.0", "postgres:16", "redis:8"},
                  "erpnext": {"frappe/erpnext:v16.63.0", "mariadb:11.8", "redis:6.2-alpine"}}
PINNED = re.compile(r"^(?P<ref>[a-z0-9][a-z0-9._/-]*:[A-Za-z0-9._-]+)@sha256:[0-9a-f]{64}$")


@pytest.fixture(autouse=True)
def _off(monkeypatch):
    from agentic_core.adapters import service as SV
    for n in SV.switches() + SV.credentials() + ("G39_LIVE_SERVICE", "G39_LIVE_PORT", "G39_LIVE_RECORD",
                                                 "G39_LIVE_RELEASE", "GITHUB_STEP_SUMMARY", "GITHUB_ACTIONS"):
        monkeypatch.delenv(n, raising=False)
    for n in [k for k in os.environ if k.startswith("ACT8_")]:
        monkeypatch.delenv(n, raising=False)


def _trig(doc):
    return doc[True] if True in doc else doc.get("on")


def _runs(doc):
    return [(s.get("name") or s.get("uses"), str(s.get("run") or "")) for s in doc["jobs"]["act8-live"]["steps"]]


# ── the refusals, as functions of the files' text, so each is driven against a planted defect too ──────────────

def workflow_refusals(text: str) -> list:
    out = []
    doc = yaml.safe_load(text)
    on = _trig(doc)
    #  W1
    if not isinstance(on, dict) or set(on) != {"workflow_dispatch"} or on["workflow_dispatch"]:
        out.append("W1 a trigger other than workflow_dispatch, or an input")
    if doc.get("permissions") != {"contents": "read"}:
        out.append("W1 the token is not read-only")
    jobs = doc.get("jobs") or {}
    if set(jobs) != {"act8-live"}:
        out.append("W1 the jobs are not the one act8-live")
        return out
    job = jobs["act8-live"]
    if "if" in job or type(job.get("timeout-minutes")) is not int or job.get("runs-on") != "ubuntu-latest":
        out.append("W1 the job runs under a condition, without a limit or not on ubuntu-latest")
    if set(job) - {"name", "runs-on", "timeout-minutes", "steps"} or "env" in doc:
        out.append("W3 an environment or key beyond the job's own (an env block can carry a secret)")
    steps = job.get("steps") or []
    runs = [str(s.get("run") or "") for s in steps]
    allrun = "\n".join(runs)
    #  W3
    if re.search(r"\$\{\{[^}]*\b(secrets|vars)\b", text) or re.search(r"github\.token|GITHUB_TOKEN|ACTIONS_RUNTIME",
                                                                        text):
        out.append("W3 a repository secret, variable or token is named")
    for s in steps:
        if "env" in s and any("${{" in str(v) for v in (s.get("env") or {}).values()):
            out.append("W3 a step's environment reads an expression")
    if re.search(r"(?m)^\s*set -[a-z]*x|\bprintenv\b|^\s*env\s*$|\bcat\b[^\n]*run\.env|docker (compose[^\n]* )?logs\b",
                 allrun):
        out.append("W3/W4 a step prints its environment, the passwords' file or a container's log")
    pw = next((r for r in runs if "openssl rand" in r), "")
    made = re.findall(r"\b(ACT8_[A-Z_]+)\b", pw.split("do", 1)[0]) if pw else []
    need = set()
    for p in COMPOSE.values():
        need |= set(re.findall(r"\$\{(ACT8_[A-Z_]+):\?", p.read_text(encoding="utf-8")))
    if set(made) != need:
        out.append("W3 the passwords made are not exactly those the compose files require")
    if not pw or pw.find("::add-mask::") < 0 or pw.find("::add-mask::") > pw.find(">> \"$RUNNER_TEMP/act8/run.env\""):
        out.append("W3 a password is written before it is masked")
    if "umask 077" not in pw or "$RUNNER_TEMP/act8/run.env" not in pw or re.search(r"echo \"\$v\"|echo \$v\b", pw):
        out.append("W3 the passwords' file is not private, or a password is printed")
    if "$GITHUB_ENV" in allrun or "$GITHUB_OUTPUT" in allrun:
        out.append("W3 a value is handed to later steps through the runner's files")
    #  W4
    uses = {str(s["uses"]) for s in steps if "uses" in s}
    if uses - USES_OK:
        out.append("W4 an action beyond checkout and setup-python (an upload, a cache or a post)")
    if {ln.strip() for r in runs for ln in r.splitlines() if re.search(r"\bpip\b", ln)} != PIP_OK:
        out.append("W4 a Python install that is not the hash-pinned floor and pytest")
    if any(s.get("with") != {"persist-credentials": False} for s in steps
           if str(s.get("uses", "")).startswith("actions/checkout@")):
        out.append("W4 the checkout keeps the job's token on the runner")
    if re.search(r"upload-artifact|actions/cache|\bcurl\b|\bwget\b|\bgh\b |\bnc\b|docker (login|push)", allrun):
        out.append("W4 a step uploads, posts or reaches out")
    #  W2 and W5
    if re.search(r"docker (run|create|container run)|--publish|\s-p \d|(?<![\d.])0\.0\.0\.0(?![\d/])|--network[ =]host", allrun):
        out.append("W2 a container is started or a port published outside the two compose files")
    starts = [i for i, r in enumerate(runs) if re.search(r"docker compose [^\n]*\b(up|pull)\b", r)]
    egress = [i for i, r in enumerate(runs) if "DOCKER-USER" in r and "REJECT" in r]
    if not starts or not egress or egress[0] > starts[0]:
        out.append("W2 containers may reach beyond the runner when the first service starts")
    #  review 1 of G100: a later start whose condition outlives a failed step (!cancelled(), always()) must still need
    #  the egress block to have taken; and the block itself may not be let fail
    eg = steps[egress[0]] if egress else {}
    if eg.get("continue-on-error") or not eg.get("id"):
        out.append("W2 the egress block may fail and the services still start (no id, or continue-on-error)")
    for i in starts:
        cond = str(steps[i].get("if") or "").replace(" ", "")
        if cond and f"steps.{eg.get('id')}.outcome=='success'" not in cond:
            out.append("W2 a service starts under a condition that does not need the egress block to have taken")
    for i in starts:
        r = runs[i]
        for m in re.finditer(r"docker compose -f (\S+)[^\n]*\b(up|pull)\b", r):
            before = r[:m.start()]
            if "service_load.py ports" not in before or "[ \"$rc\" -eq 0 ] || exit 1" not in before:
                out.append("W2 a service starts before the repository's ports check passed")
            if m.group(1) not in {p.relative_to(ROOT).as_posix() for p in COMPOSE.values()}:
                out.append("W5 a compose file other than the two pinned ones")
    #  W6
    for svc, p in COMPOSE.items():
        rel = p.relative_to(ROOT).as_posix()
        down = [s for s in steps if f"-f {rel}" in str(s.get("run") or "") and "down --volumes --rmi all" in
                str(s.get("run") or "")]
        if len(down) != 1 or str(down[0].get("if") or "").replace(" ", "") != "${{always()}}":
            out.append(f"W6 {svc} is not removed, volumes and images, in a step that always runs")
    last = steps[-1] if steps else {}
    if "run.env" not in str(last.get("run") or "") or str(last.get("if") or "").replace(" ", "") != "${{always()}}":
        out.append("W6 the passwords' file is not removed last in a step that always runs")
    return out


def compose_refusals(service: str, text: str) -> list:
    out = []
    doc = yaml.safe_load(text)
    svcs = doc.get("services") or {}
    images = set()
    for name, sv in svcs.items():
        img = str(sv.get("image") or "")
        m = PINNED.match(img)
        if not m:
            out.append(f"W5 {name}: the image is not pinned by digest")
        else:
            images.add(m.group("ref"))
        if "build" in sv:
            out.append(f"W5 {name}: built here, not the release's image")
        if str(sv.get("network_mode") or "") == "host":
            out.append(f"W2 {name}: the host's network")
        for port in sv.get("ports") or []:
            ip = str(port.get("host_ip") if isinstance(port, dict) else str(port).rsplit(":", 2)[0])
            if isinstance(port, dict):
                ip = str(port.get("host_ip") or "")
            elif str(port).count(":") != 2:
                ip = ""
            if ip not in LOOP:
                out.append(f"W2 {name}: a port published beyond the loopback address")
        if str(sv.get("restart") or "no") not in ("no", '"no"'):
            out.append(f"C {name}: a restart policy that outlives the job")
        envs = sv.get("environment") or {}
        envs = envs if isinstance(envs, dict) else dict(str(e).split("=", 1) for e in envs if "=" in str(e))
        for k, v in envs.items():
            if re.search(r"PASSWORD|SECRET|ENCRYPTION_KEY|_KEY$|TOKEN", k) or re.search(r"://[^:/]+:[^@]+@", str(v)):
                if not re.search(r"\$\{ACT8_[A-Z_]+:\?[^}]*\}", str(v)):
                    out.append(f"C {name}: {k} holds a value or a default, not the job's password")
        cmd = json.dumps(sv.get("command") or "")
        if re.search(r"--(admin|db-root)-password=(?!(\\)?\"?\$\$ACT8_)", cmd):
            out.append(f"C {name}: a password typed into a command")
    #  review 1 of G100: each digest is recorded with the tag it was read for and where it was read
    for sv in svcs.values():
        m = re.fullmatch(r"(?P<ref>[^@]+)@(?P<dig>sha256:[0-9a-f]{64})", str(sv.get("image") or ""))
        if m:
            repo, tag = m.group("ref").rsplit(":", 1)
            where = f"hub.docker.com/v2/repositories/{repo if '/' in repo else 'library/' + repo}/tags/{tag}"
            if not re.search(rf"(?m)^#\s+{re.escape(m.group('ref'))} {m.group('dig')} \({re.escape(where)}\b", text):
                out.append(f"W5 {m.group('ref')}: the digest is not recorded with its tag and where it was read")
    if images != RELEASE_IMAGES[service]:
        out.append(f"W5 the images are not the release's ({sorted(images)})")
    if re.search(r"\$\{[A-Z_]+:-", text):
        out.append("C a variable with a default")
    return out


# ── W: the workflow ─────────────────────────────────────────────────────────────────────────────────────────────

def test_g100_workflow_is_started_by_hand_loopback_only_secret_free_artifact_free_pinned_and_torn_down():
    text = WF.read_text(encoding="utf-8")
    assert workflow_refusals(text) == [], workflow_refusals(text)
    doc = yaml.safe_load(text)
    names = [n for n, _ in _runs(doc)]
    #  the order of act 8: Twenty is started, driven and removed before ERPNext starts
    order = ["Twenty - ports check and start", "Twenty - removal (act 8 step 12)", "ERPNext - ports check and start",
             "ERPNext - removal (act 8 step 24)", "Remove this run's passwords"]
    assert [names.index(n) for n in order] == sorted(names.index(n) for n in order), names
    runs = dict(_runs(doc))
    assert runs["Twenty - workspace, API key, load and live test (act 8 steps 6 to 10)"].strip() == \
        "python scripts/act8_ci.py twenty"
    assert "python scripts/act8_ci.py erpnext" in runs["ERPNext - setup wizard, API key, load and live test (act 8 "
                                                       "steps 18 to 22)"]
    #  the runner's disk and memory are said, with a warning when short of act 8's figures (FU-2962)
    first = runs["Free disk space and say the runner's disk and memory"]
    assert "GITHUB_STEP_SUMMARY" in first and "-lt 25" in first and "-lt 8" in first
    #  the floor the backend job installs, by the lock's hashes (test_g102_ holds the file equal to that job's filter)
    assert set(runs["Install dependencies (the floor, as the backend job installs it)"].split("\n")) - {""} == PIP_OK


@pytest.mark.parametrize("plant, refusal", [
    (lambda t: t.replace("on:\n  workflow_dispatch:\n", "on:\n  workflow_dispatch:\n  push:\n    branches: [ main ]\n"),
     "W1 a trigger"),
    (lambda t: t.replace("on:\n  workflow_dispatch:\n", "on:\n  pull_request:\n  workflow_dispatch:\n"), "W1 a trigger"),
    (lambda t: t.replace("permissions:\n  contents: read", "permissions:\n  contents: write"), "W1 the token"),
    (lambda t: t.replace("        run: python scripts/act8_ci.py twenty",
                         "        run: python scripts/act8_ci.py twenty\n        env:\n          K: ${{ secrets.TWENTY }}"),
     "W3 a repository secret"),
    (lambda t: t.replace("            echo \"::add-mask::$v\"\n", ""), "W3 a password is written before it is masked"),
    (lambda t: t.replace("            echo \"::add-mask::$v\"\n", "            echo \"$v\"\n            echo \"::add-mask::$v\"\n"),
     "W3 the passwords' file is not private, or a password is printed"),
    (lambda t: t.replace("ACT8_ERP_DB_ROOT_PASSWORD; do", "; do"), "W3 the passwords made are not exactly"),
    (lambda t: t.replace("      - name: Remove this run's passwords",
                         "      - uses: actions/upload-artifact@v4\n        with:\n          name: x\n          path: x\n"
                         "      - name: Remove this run's passwords"), "W4 an action beyond"),
    (lambda t: t.replace("          python scripts/act8_ci.py erpnext", "          python scripts/act8_ci.py erpnext\n"
                         "          docker compose -f .github/act8/erpnext.compose.yml logs backend"), "W3/W4"),
    (lambda t: t.replace("echo \"containers: no route", "docker run -d -p 3000:3000 x\n          echo \"containers: no route"),
     "W2 a container is started"),
    (lambda t: re.sub(r"checkout@[0-9a-f]{40}", "checkout@v4", t), "W4 an action beyond"),
    (lambda t: t.replace("persist-credentials: false", "persist-credentials: true"), "W4 the checkout keeps"),
    (lambda t: re.sub(r"pip install [^\n]*pytest\.requirements\.txt", "pip install pytest", t), "W4 a Python install"),
    (lambda t: t.replace("-j REJECT", "-j ACCEPT"), "W2 containers may reach"),
    (lambda t: t.replace("steps.egress.outcome == 'success'", "true"), "W2 a service starts under a condition"),
    (lambda t: t.replace("        id: egress\n", "        id: egress\n        continue-on-error: true\n"),
     "W2 the egress block may fail"),
    (lambda t: t.replace("[ \"$rc\" -eq 0 ] || exit 1", "true", 1), "W2 a service starts before"),
    (lambda t: t.replace("      - name: Twenty - removal (act 8 step 12)\n        if: ${{ always() }}",
                         "      - name: Twenty - removal (act 8 step 12)"), "W6 twenty"),
])
def test_g100_workflow_refusals_name_each_planted_defect(plant, refusal):
    text = WF.read_text(encoding="utf-8")
    bad = plant(text)
    assert bad != text, "the plant did not apply"
    got = workflow_refusals(bad)
    assert any(r.startswith(refusal) for r in got), (refusal, got)


# ── C: the two compose files ────────────────────────────────────────────────────────────────────────────────────

def test_g100_compose_files_are_the_releases_pinned_loopback_only_and_hold_no_password():
    for svc, p in COMPOSE.items():
        text = p.read_text(encoding="utf-8")
        assert compose_refusals(svc, text) == [], (svc, compose_refusals(svc, text))
        doc = yaml.safe_load(text)
        assert doc["name"] == f"act8-{svc}"
        published = [(n, port) for n, sv in doc["services"].items() for port in sv.get("ports") or []]
        assert published == [("server", "127.0.0.1:3000:3000")] if svc == "twenty" else \
            published == [("frontend", "127.0.0.1:8080:8080")], published
    #  the repository's own ports check (act 8 step 4) reads the same from the resolved form
    from agentic_core.adapters import service_load as L
    resolved = {"services": {"server": {"ports": [{"host_ip": "127.0.0.1", "target": 3000, "published": "3000"}]}}}
    assert L.ports_refusal(resolved) == []
    #  nothing of either service is a product build file (test_w3016_'s L1 reads those by path)
    for p in COMPOSE.values():
        rel = p.relative_to(ROOT).as_posix()
        assert not re.match(r"(Dockerfile|docker-compose|deploy/|requirements|locks/|render\.yaml)", rel), rel


@pytest.mark.parametrize("svc, plant, refusal", [
    ("twenty", lambda t: t.replace('"127.0.0.1:3000:3000"', '"3000:3000"'), "W2 server: a port published"),
    ("twenty", lambda t: t.replace('"127.0.0.1:3000:3000"', '"0.0.0.0:3000:3000"'), "W2 server: a port published"),
    ("twenty", lambda t: t.replace("#    postgres:16 sha256:", "#    postgres:16 was "), "W5 postgres:16: the digest is not"),
    ("erpnext", lambda t: t.replace("tags/11.8,", "tags/latest,"), "W5 mariadb:11.8: the digest is not"),
    ("erpnext", lambda t: t.replace('"127.0.0.1:8080:8080"', '"8080:8080"'), "W2 frontend: a port published"),
    ("twenty", lambda t: t.replace("image: postgres:16@sha256:", "image: postgres:16#", 1), "W5 db: the image is not "),
    ("erpnext", lambda t: re.sub(r"(image: mariadb:11\.8)@sha256:[0-9a-f]{64}", r"\1", t), "W5 db: the image is not"),
    ("twenty", lambda t: t.replace("${ACT8_TWENTY_PG_PASSWORD:?made in the job}", "postgres", 1), "C "),
    ("erpnext", lambda t: t.replace('--admin-password="$$ACT8_ADMIN_PASSWORD"', "--admin-password=admin"),
     "C create-site: a password typed"),
    ("erpnext", lambda t: t.replace("${ACT8_ERP_DB_ROOT_PASSWORD:?made in the job}", "${ACT8_ERP_DB_ROOT_PASSWORD:-admin}",
                                    1), "C "),
    ("twenty", lambda t: t.replace('restart: "no"', "restart: always", 1), "C server: a restart policy"),
])
def test_g100_compose_refusals_name_each_planted_defect(svc, plant, refusal):
    text = COMPOSE[svc].read_text(encoding="utf-8")
    bad = plant(text)
    assert bad != text, "the plant did not apply"
    got = compose_refusals(svc, bad)
    assert any(r.startswith(refusal) for r in got), (refusal, got)


# ── D: the driver ───────────────────────────────────────────────────────────────────────────────────────────────

class _Stand(http.server.BaseHTTPRequestHandler):
    """A stand-in for both services' credential steps on 127.0.0.1: Twenty's /metadata and /rest, and ERPNext's
    /api/method. It answers as the release's source reads (from memory where a run has not shown it) and records
    every request's path and Authorization header."""
    seen: list = []
    key = ""
    demo = {}

    def log_message(self, *a):
        pass

    def _send(self, status, body):
        raw = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n).decode("utf-8")) if n else {}

    def do_GET(self):
        self.seen.append(("GET", self.path, self.headers.get("Authorization")))
        if self.path.startswith("/rest/"):
            kind = self.path.split("/")[2].split("?")[0]
            rows = [{"id": i} for i in self.demo.get(kind, [])][:60]
            return self._send(200, {"data": {kind: rows}})
        if self.path == "/api/method/ping":
            return self._send(200, {"message": "pong"})
        self._send(404, {})

    def do_DELETE(self):
        self.seen.append(("DELETE", self.path, self.headers.get("Authorization")))
        _, _, kind, rid = self.path.split("/")
        self.demo[kind].remove(rid)
        self._send(200, {"data": {"id": rid}})

    def do_POST(self):
        body = self._body()
        self.seen.append(("POST", self.path, self.headers.get("Authorization")))
        if self.path == "/metadata":
            q = body["query"]
            tok = f"made-up-token-{uuid.uuid4().hex}"
            if "signUp(" in q:
                return self._send(200, {"data": {"signUp": {"tokens": {"accessOrWorkspaceAgnosticToken": {"token": tok}}}}})
            if "signUpInNewWorkspace" in q:
                assert body["variables"]["input"]["displayName"].endswith("(made up)")
                return self._send(200, {"data": {"signUpInNewWorkspace": {"loginToken": {"token": tok},
                                                                          "workspace": {"id": str(uuid.uuid4())}}}})
            if "getAuthTokensFromLoginToken" in q:
                assert body["variables"]["origin"].startswith("http://127.0.0.1:")
                return self._send(200, {"data": {"getAuthTokensFromLoginToken": {"tokens": {
                    "accessOrWorkspaceAgnosticToken": {"token": tok}}}}})
            if "activateWorkspace" in q:
                return self._send(200, {"data": {"activateWorkspace": {"id": str(uuid.uuid4())}}})
            if "getApiKeyRoles" in q:
                return self._send(200, {"data": {"getApiKeyRoles": [{"id": "r-admin", "label": "Admin"},
                                                                     {"id": "r-member", "label": "Member"}]}})
            if "createApiKey" in q:
                assert body["variables"]["input"]["roleId"] == "r-admin"
                return self._send(200, {"data": {"createApiKey": {"id": str(uuid.uuid4())}}})
            if "generateApiKeyToken" in q:
                return self._send(200, {"data": {"generateApiKeyToken": {"token": self.key}}})
            return self._send(200, {"errors": [{"message": "a value made-up-secret", "extensions": {"code": "NOPE"}}]})
        if self.path == "/api/method/login":
            return self._send(200, {"message": "Logged In"})
        if self.path.endswith("setup_wizard.setup_complete"):
            a = body["args"]
            assert a["company_name"] == "Fixtureby Foods Ltd (made up)" and a["email"].endswith("@example.com")
            return self._send(200, {"message": {"status": "ok"}})
        if self.path.endswith("user.generate_keys"):
            k, s = self.key.split(":")
            return self._send(200, {"message": {"api_key": k, "api_secret": s}})
        self._send(404, {})


def _stand(key, demo=None):
    h = type("H", (_Stand,), {"seen": [], "key": key, "demo": {k: list(v) for k, v in (demo or {}).items()}})
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, h, srv.server_address[1]


def test_g100_driver_makes_the_credential_masks_it_at_once_and_never_says_it(monkeypatch):
    import act8_ci as A
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    key = "made-up-key-" + uuid.uuid4().hex + uuid.uuid4().hex
    demo = {"opportunities": [str(uuid.uuid4()) for _ in range(6)], "people": [str(uuid.uuid4()) for _ in range(5)],
            "companies": [str(uuid.uuid4()) for _ in range(5)]}
    srv, h, port = _stand(key, demo)
    try:
        out = io.StringIO()
        run = A.Run("twenty", port, out)
        got = A.twenty_credential(run)
        from agentic_core.adapters import service as SV
        assert got == key and SV.CREDENTIAL_FORMS[SV.SERVICES["twenty"].credential_form][0].fullmatch(got)
        gone = A.twenty_clear_demo(run, got)
        assert gone == {"opportunities": 6, "people": 5, "companies": 5} and all(not v for v in h.demo.values())
        text = out.getvalue()
        masks = [ln for ln in text.splitlines() if ln.startswith("::add-mask::")]
        said = [ln for ln in text.splitlines() if not ln.startswith("::add-mask::")]
        assert f"::add-mask::{key}" in masks and len(masks) == len(run.made) >= 5
        assert not any(m in ln for m in run.made for ln in said), said
        assert said == run.said and all(ln.startswith("twenty: ") for ln in said)
        #  the key is sent only to the loopback stand-in, as a bearer key, and only after it was made
        assert {a for m, p, a in h.seen if p.startswith("/rest/")} == {f"Bearer {key}"}
        #  a step refused: the step and the codes are said, never the answer's message
        h.seen.clear()
        out2 = io.StringIO()
        run2 = A.Run("twenty", port, out2)
        with pytest.raises(A.Stop) as e:
            A._gql(run2, "a step", "query { other }", {})
        assert "a step" in str(e.value) and "NOPE" in str(e.value) and "made-up-secret" not in str(e.value)
    finally:
        srv.shutdown()
        srv.server_close()


def test_g100_driver_completes_the_erp_wizard_with_made_up_details_and_masks_the_key_and_secret(monkeypatch):
    import act8_ci as A
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    k, s = uuid.uuid4().hex[:15], uuid.uuid4().hex[:15]
    srv, h, port = _stand(f"{k}:{s}")
    try:
        out = io.StringIO()
        run = A.Run("erpnext", port, out)
        pw = "made-up-admin-" + uuid.uuid4().hex
        tok = A.erpnext_credential(run, pw)
        assert tok == f"{k}:{s}"
        from agentic_core.adapters import service as SV
        assert SV.CREDENTIAL_FORMS[SV.SERVICES["erpnext"].credential_form][0].fullmatch(tok)
        text = out.getvalue()
        for v in (pw, k, s, tok):
            assert f"::add-mask::{v}" in text
        said = [ln for ln in text.splitlines() if not ln.startswith("::add-mask::")]
        assert not any(v in ln for v in (pw, k, s) for ln in said), said
        assert [p for m, p, a in h.seen if m == "POST"] == [
            "/api/method/login", "/api/method/frappe.desk.page.setup_wizard.setup_wizard.setup_complete",
            "/api/method/login", "/api/method/frappe.core.doctype.user.user.generate_keys"]
        with pytest.raises(A.Stop):
            A.erpnext_credential(A.Run("erpnext", port, io.StringIO()), "")
    finally:
        srv.shutdown()
        srv.server_close()


def test_g100_driver_says_only_the_repositorys_lines_and_sets_the_switch_only_in_its_children(monkeypatch, tmp_path):
    import act8_ci as A
    from agentic_core.adapters import service as SV
    key = "made-up-key-" + uuid.uuid4().hex
    monkeypatch.setenv("ACT8_ERP_ADMIN_PASSWORD", "made-up-" + uuid.uuid4().hex)
    monkeypatch.setenv("G39_LIVE_RECORD", "on")
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    calls = []

    def fake(cmd, **kw):
        env = kw["env"]
        calls.append((cmd, env))
        if "pytest" in cmd:
            body = ("twenty: differs\nGET /rest/people: status recorded [200], live [200]\n"
                    "  GET /rest/people: status recorded [200], live [200]\n    only live: data.people[].position (int)\n"
                    f"    kinds differ: data.people[].name recorded str, live null\n    only live: {key}, a value\n"
                    "  a line of another form: 7\n"
                    f"twenty: Only live, under data.people[]: position\nsomething else {key}\ntwenty: {key}\n"
                    "F\n1 failed in 3.21s\n")
            return subprocess.CompletedProcess(cmd, 1, body, "")
        return subprocess.CompletedProcess(cmd, 0, f"twenty: {'empty' if 'check' in cmd else 'loaded; 9 record(s)'}\n"
                                                  f"a stray line {key}\n", "")
    monkeypatch.setattr(A.subprocess, "run", fake)
    out = io.StringIO()
    run = A.Run("twenty", 3000, out)
    run.keep(key)
    assert A.repo_steps(run, key) == 1
    A.summary(run, 1)
    tw = SV.SERVICES["twenty"]
    for cmd, env in calls:
        assert env[tw.switch] == "true" and env[tw.credential_env] == key and env["G39_LIVE_SERVICE"] == "twenty"
        assert env["G39_LIVE_PORT"] == "3000" and "G39_LIVE_RECORD" not in env
        assert not [k for k in env if k.startswith("ACT8_")], "a job password reached a child"
    assert os.environ.get(tw.switch) is None and os.environ.get(tw.credential_env) is None
    assert [c[0][1:3] for c in calls[:2]] == [["scripts/service_load.py", "check"], ["scripts/service_load.py", "load"]]
    assert "--tb=no" in calls[2][0] and "live_owner" in calls[2][0]
    said = run.said
    assert said == ["twenty: empty", "twenty: loaded; 9 record(s)", "twenty: differs",
                    #  G151: the report's own lines are said (names and kinds), any other indented line is not
                    "twenty: GET /rest/people: status recorded [200], live [200]",
                    "twenty: only live: data.people[].position (int)",
                    "twenty: kinds differ: data.people[].name recorded str, live null",
                    "twenty: Only live, under data.people[]: position",
                    "twenty: (a line was withheld: it held something this run made)", "1 failed in 3.21s"], said
    assert not any(key in ln for ln in out.getvalue().splitlines())
    assert key not in summary.read_text(encoding="utf-8") and "Act 8 in CI: twenty" in summary.read_text("utf-8")


def test_g100_driver_connects_only_to_the_loopback_literal_with_no_proxy_and_no_redirect():
    import act8_ci as A
    src = (ROOT / "scripts/act8_ci.py").read_text(encoding="utf-8")
    assert A.HOST == "127.0.0.1" and A.PORTS == {"twenty": 3000, "erpnext": 8080}
    hosts = set(re.findall(r"https?://([^/\s\"'{]+)", src))
    assert hosts <= {"127.0.0.1:"}, hosts
    assert set(re.findall(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", src)) == {"127.0.0.1"}
    assert "ProxyHandler({})" in src and "class _NoRedirect" in src
    assert not re.search(r"\bimport (requests|httpx|socket)\b", src)
    op = A._opener()
    assert not any(isinstance(x, A.urllib.request.ProxyHandler) and x.proxies for x in op.handlers)
    #  the made-up details only: every address at a domain reserved for examples (ERPNext v16 refuses .invalid: the
    #  first live run, 26 Dec 2026); the company and workspace say "(made up)"
    assert re.findall(r"[\w.]+@[\w.]+", src) == ["ardelo.mockridge@example.invalid",
                                                 "corvane.synthwick@example.com"]
    assert A.TWENTY_WORKSPACE.endswith("(made up)") and A.ERP_WIZARD["company_name"].endswith("(made up)")
    #  the switch and credential are never typed: named through the service register only
    assert not re.search(r"SERVICE_(TWENTY|ERPNEXT)", src)
    #  the act's words name the workflow and its dispatch, and the rows stay open until a green run is read
    sit = (ROOT / "docs/OWNER_SITTINGS.md").read_text(encoding="utf-8")
    assert ".github/workflows/act8_live.yml" in sit and "gh workflow run act8_live.yml" in sit
    rows = {r["id"]: r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    for rid in ("FU-2845", "FU-2955", "FU-2956", "FU-2957", "FU-2962"):
        #  CHANGED ON PURPOSE (G151, W3491): the runs were made and are kept (test_g151_records_ holds each row to its own)
        assert (rows[rid]["status"], rows[rid].get("closed_by")) in (("open", None), ("done", "W3491")), rid
        assert "G100" in rows[rid]["note"], rid


def test_g151_driver_shows_the_missing_and_the_wrong_credential_refused_and_fails_when_either_is_not(monkeypatch):
    """FU-2957: before anything is loaded, the live test is run with no credential (its refusal names the variable) and
    with a wrong one (the service's status); a run in which either was not refused so is not a green run."""
    import act8_ci as A
    from agentic_core.adapters import service as SV
    tw = SV.SERVICES["twenty"]
    key = "made-up-key-" + uuid.uuid4().hex
    answers = {}

    def fake(env):
        cred = env.get(tw.credential_env)
        assert cred != key, "the real credential was used where a refusal is looked for"
        return subprocess.CompletedProcess([], *answers["none" if cred is None else "wrong"], "")
    monkeypatch.setattr(A, "live_test", fake)
    missing = f"twenty: the run stopped: {SV.REFUSE_NO_CREDENTIAL.format(env=tw.credential_env)}\n"
    good = {"none": (1, missing), "wrong": (1, "twenty: the run stopped: the service answered 401\n")}
    answers.update(good)
    run = A.Run("twenty", 3000, io.StringIO())
    run.keep(key)
    assert A.refusal_steps(run, key) == 0
    assert run.said[0].startswith(f"twenty: with no credential: {tw.credential_env} is not set") and \
        run.said[1] == "twenty: with a wrong credential: the service answered 401", run.said
    for k, bad in (("none", (0, "1 passed\n")), ("wrong", (0, "twenty: read whole\n")),
                   ("wrong", (1, "twenty: the run stopped: the service answered 500\n")),
                   ("none", (1, "twenty: the run stopped: the service answered 401\n"))):
        answers.update(good)
        answers[k] = bad
        run = A.Run("twenty", 3000, io.StringIO())
        assert A.refusal_steps(run, key) == 1 and "not refused as expected" in "\n".join(run.said), (k, run.said)
    #  each wrong credential is in the service's own form, so it reaches the service and is refused there
    for name, wrong in A.WRONG.items():
        assert SV.CREDENTIAL_FORMS[SV.SERVICES[name].credential_form][0].fullmatch(wrong), name
