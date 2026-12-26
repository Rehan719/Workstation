"""Act 8 in CI: the made-up credential, the made-up records and the live test, run on a GitHub runner (merged round
G100; FU-2845, FU-2962; the Owner's word of 23 Dec 2026, "act 8 in CI ok").

    python scripts/act8_ci.py twenty      # Twenty started by .github/act8/twenty.compose.yml, at 127.0.0.1:3000
    python scripts/act8_ci.py erpnext     # ERPNext started by .github/act8/erpnext.compose.yml, at 127.0.0.1:8080

Run only by .github/workflows/act8_live.yml, on a runner, after the service is up. It does what the Owner's hands do
in docs/OWNER_SITTINGS.md "Act 8, step by step", with no browser:
- Twenty (steps 6 and 7): signs up a made-up user (example.invalid) with a random password, makes the made-up
  workspace, makes one API key with a one-day expiry, and removes the workspace's demo records (opportunities, people
  and companies), as step 6 says;
- ERPNext (steps 18 and 19): signs in as Administrator with the password the job made, completes the setup wizard with
  step 18's made-up details (the user's password random), and generates the Administrator's API key and secret;
then, G151 (FU-2957), the live test once with no credential set and once with a made-up wrong one, each to be refused;
then, exactly as steps 8 to 10 (20 to 22): `scripts/service_load.py check` and `load`, and
`integration_tests/test_g39_products.py -k live_owner`, with the service's switch and credential set in those child
processes only. The switch and the credential are never in a committed file: they are named here through
agentic_core/adapters/service.py, and the credential lives only in this process and its children.

WHAT IT SAYS: only the lines the loader and the live test say for the service ("twenty: ...", "erpnext: ...":
endpoints, status codes, field names, kinds and counts; never a value), pytest's one result line, and its own lines
(steps and counts). Every line is dropped if it holds a credential or a password made here; each of those is also
given to the runner's mask (::add-mask::) the moment it exists. A refusal says the step and the service's error codes,
never its message. It connects only to 127.0.0.1, with no proxy and no redirect. Exit 0 read whole, 1 differs or the
live test failed, 2 a step was refused."""
from __future__ import annotations

import datetime
import http.cookiejar
import json
import os
import pathlib
import re
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

HOST = "127.0.0.1"
PORTS = {"twenty": 3000, "erpnext": 8080}
#  the made-up details of act 8 steps 6 and 18 (every address at example.invalid)
TWENTY_EMAIL = "ardelo.mockridge@example.invalid"
TWENTY_WORKSPACE = "Samplewood Joinery Ltd (made up)"
TWENTY_KEY_NAME = "g100-ci"
TWENTY_DEMO_KINDS = ("opportunities", "people", "companies")
ERP_WIZARD = {
    "language": "English", "country": "United Kingdom", "timezone": "Europe/London", "currency": "GBP",
    #  G151: a domain reserved for examples; the release refuses an address at .invalid (the first live run)
    "full_name": "Corvane Synthwick", "email": "corvane.synthwick@example.com",
    "company_name": "Fixtureby Foods Ltd (made up)", "company_abbr": "FFL", "chart_of_accounts": "Standard",
    #  the UK year that holds the load's posting dates (October 2026), whatever day the run is
    "fy_start_date": "2026-04-01", "fy_end_date": "2027-03-31", "setup_demo": 0, "enable_telemetry": 0,
}
#  G151 (FU-3045): the live test's report lines under its verdict, endpoint by endpoint (agentic_core/adapters/shapes.py
#  lines(): endpoints, status codes, field names and kinds; never a value); any other line is dropped as before
REPORT_LINE = re.compile(r"^(  (GET|POST) /[A-Za-z0-9_./ ]{1,80}: (same \(status \[[0-9, ]*\]\)|status recorded .{1,120})"
                         r"|    missing live: [A-Za-z0-9_$.\[\] ]{1,200}|    only live: [A-Za-z0-9_$.\[\] ]{1,200} \([a-z/ ]{1,60}\)"
                         r"|    kinds differ: [A-Za-z0-9_$.\[\] ]{1,200} recorded [a-z/]{1,60}, live [a-z/]{1,60})$")
RESULT_LINE = re.compile(r"^=*\s*\d+ (passed|failed|skipped|error|errors|deselected)\b.*$")


class Stop(Exception):
    """A step refused: the message names the step and codes only."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # noqa: D401 - a redirect is refused
        raise Stop("a redirect was answered; nothing follows a redirect")


def _opener(jar: Optional[http.cookiejar.CookieJar] = None) -> urllib.request.OpenerDirector:
    handlers: List[Any] = [urllib.request.ProxyHandler({}), _NoRedirect()]
    if jar is not None:
        handlers.append(urllib.request.HTTPCookieProcessor(jar))
    return urllib.request.build_opener(*handlers)


class Run:
    """One service's run: what it made (to mask and to withhold) and what it said."""

    def __init__(self, service: str, port: Optional[int] = None, out=None):
        if service not in PORTS:
            raise Stop(f"no such service: {service}")
        self.service, self.port = service, int(port or PORTS[service])
        self.made: List[str] = []
        self.said: List[str] = []
        self.out = out or sys.stdout

    def keep(self, value: str) -> str:
        """A credential, token or password made here: masked by the runner now, and withheld from every line."""
        value = str(value)
        if value and value not in self.made:
            self.made.append(value)
            if os.environ.get("GITHUB_ACTIONS") == "true":
                print(f"::add-mask::{value}", file=self.out, flush=True)
        return value

    def say(self, line: str) -> None:
        if any(m and m in line for m in self.made):
            line = f"{self.service}: (a line was withheld: it held something this run made)"
        self.said.append(line)
        print(line, file=self.out, flush=True)

    def request(self, method: str, path: str, body: Any = None, headers: Optional[Dict[str, str]] = None,
                opener: Optional[urllib.request.OpenerDirector] = None, timeout: int = 300) -> Tuple[int, Any]:
        """One request to the loopback literal; the status and the parsed answer (None if it is not JSON)."""
        url = f"http://{HOST}:{self.port}{path}"
        data = None if body is None else json.dumps(body).encode("utf-8")
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Accept", "application/json")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        for k, v in (headers or {}).items():
            req.add_unredirected_header(k, v)
        try:
            with (opener or _opener()).open(req, timeout=timeout) as r:
                status, raw = r.status, r.read()
        except urllib.error.HTTPError as e:
            status, raw = e.code, e.read()
        except (urllib.error.URLError, OSError) as e:
            raise Stop(f"{method} {path.split('?')[0]}: no answer ({type(e).__name__})") from None
        try:
            return status, json.loads(raw.decode("utf-8"))
        except ValueError:
            return status, None


# ── Twenty (act 8 steps 6 and 7) ─────────────────────────────────────────────────────────────────────────────────

def _codes(answer: Any) -> str:
    errs = (answer or {}).get("errors") if isinstance(answer, dict) else None
    codes = sorted({str(((e or {}).get("extensions") or {}).get("code") or "no code") for e in (errs or [])
                    if isinstance(e, dict)})
    return ", ".join(c for c in codes if re.fullmatch(r"[A-Z0-9_]{1,64}|no code", c)) or "none given"


def _gql(run: Run, step: str, query: str, variables: Dict[str, Any], token: Optional[str] = None) -> Dict[str, Any]:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    status, answer = run.request("POST", "/metadata", {"query": query, "variables": variables}, headers)
    data = answer.get("data") if isinstance(answer, dict) else None
    if status != 200 or not isinstance(data, dict) or answer.get("errors"):
        raise Stop(f"the credential step '{step}' was refused (status {status}; error codes: {_codes(answer)})")
    return data


def twenty_credential(run: Run) -> str:
    """Steps 6 and 7 without a browser: the made-up user, the made-up workspace and one API key (one day)."""
    password = run.keep(secrets.token_urlsafe(24))
    d = _gql(run, "sign up", "mutation($email: String!, $password: String!) { signUp(email: $email, password: "
             "$password) { tokens { accessOrWorkspaceAgnosticToken { token } } } }",
             {"email": TWENTY_EMAIL, "password": password})
    agnostic = run.keep(d["signUp"]["tokens"]["accessOrWorkspaceAgnosticToken"]["token"])
    d = _gql(run, "make the workspace", "mutation($input: SignUpInNewWorkspaceInput) { signUpInNewWorkspace(input: "
             "$input) { loginToken { token } workspace { id } } }", {"input": {"displayName": TWENTY_WORKSPACE}},
             agnostic)
    login = run.keep(d["signUpInNewWorkspace"]["loginToken"]["token"])
    d = _gql(run, "sign in to the workspace", "mutation($loginToken: String!, $origin: String!) { "
             "getAuthTokensFromLoginToken(loginToken: $loginToken, origin: $origin) { tokens { "
             "accessOrWorkspaceAgnosticToken { token } } } }",
             {"loginToken": login, "origin": f"http://{HOST}:{run.port}"})
    access = run.keep(d["getAuthTokensFromLoginToken"]["tokens"]["accessOrWorkspaceAgnosticToken"]["token"])
    _gql(run, "activate the workspace", "mutation { activateWorkspace(data: {}) { id } }", {}, access)
    roles = _gql(run, "read the key's roles", "query { getApiKeyRoles { id label } }", {}, access)["getApiKeyRoles"]
    admin = [r["id"] for r in roles or [] if isinstance(r, dict) and r.get("label") == "Admin"]
    if len(admin) != 1:
        raise Stop(f"the credential step 'read the key's roles' found {len(admin)} role(s) labelled Admin, not one")
    expires = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=1)).isoformat()
    d = _gql(run, "make the key", "mutation($input: CreateApiKeyInput!) { createApiKey(input: $input) { id } }",
             {"input": {"name": TWENTY_KEY_NAME, "expiresAt": expires, "roleId": admin[0]}}, access)
    d = _gql(run, "show the key", "mutation($apiKeyId: UUID!, $expiresAt: String!) { generateApiKeyToken(apiKeyId: "
             "$apiKeyId, expiresAt: $expiresAt) { token } }", {"apiKeyId": d["createApiKey"]["id"],
                                                                 "expiresAt": expires}, access)
    key = run.keep(d["generateApiKeyToken"]["token"])
    run.say(f"{run.service}: the made-up workspace and one API key were made in the job (masked; never printed)")
    return key


def twenty_clear_demo(run: Run, key: str) -> Dict[str, int]:
    """Step 6's demo records: every opportunity, person and company the new workspace holds is deleted, as the Owner
    deletes them in the release's screens, before the loader's check (which refuses a record the maker did not make).
    Counts only."""
    auth = {"Authorization": f"Bearer {key}"}
    gone: Dict[str, int] = {}
    for kind in TWENTY_DEMO_KINDS:
        gone[kind] = 0
        for _ in range(20):
            status, answer = run.request("GET", f"/rest/{kind}?limit=60", headers=auth)
            rows = (((answer or {}).get("data") or {}).get(kind)) if isinstance(answer, dict) else None
            if status != 200 or not isinstance(rows, list):
                raise Stop(f"reading the workspace's demo {kind} was refused (status {status})")
            if not rows:
                break
            for r in rows:
                rid = str((r or {}).get("id") or "")
                if not re.fullmatch(r"[0-9a-fA-F-]{36}", rid):
                    raise Stop(f"a demo record of {kind} had no id of the usual form")
                st, _ = run.request("DELETE", f"/rest/{kind}/{rid}", headers=auth)
                if st not in (200, 204):
                    raise Stop(f"removing a demo record of {kind} was refused (status {st})")
                gone[kind] += 1
        else:
            raise Stop(f"the workspace's demo {kind} did not run out")
    run.say(f"{run.service}: the workspace's demo records were removed (" +
            ", ".join(f"{k} {v}" for k, v in gone.items()) + ")")
    return gone


# ── ERPNext (act 8 steps 18 and 19) ──────────────────────────────────────────────────────────────────────────────

def _frappe(run: Run, step: str, opener, method: str, body: Dict[str, Any]) -> Any:
    status, answer = run.request("POST", f"/api/method/{method}", body, opener=opener, timeout=900)
    if status != 200 or not isinstance(answer, dict):
        exc = str((answer or {}).get("exc_type") or "none given") if isinstance(answer, dict) else "none given"
        exc = exc if re.fullmatch(r"[A-Za-z]{1,64}", exc) else "not sayable"
        raise Stop(f"the credential step '{step}' was refused (status {status}; error type: {exc})")
    return answer.get("message")


def erpnext_ready(run: Run, minutes: int = 20) -> None:
    end = time.monotonic() + minutes * 60
    while time.monotonic() < end:
        try:
            status, _ = run.request("GET", "/api/method/ping", timeout=30)
            if status == 200:
                return
        except Stop:
            pass
        time.sleep(10)
    raise Stop(f"the site did not answer within {minutes} minutes")


def erpnext_credential(run: Run, admin_password: str) -> str:
    """Steps 18 and 19 without a browser: the setup wizard with step 18's made-up details, then Generate Keys."""
    if not admin_password:
        raise Stop("the Administrator's password made in the job is not set (ACT8_ERP_ADMIN_PASSWORD)")
    run.keep(admin_password)
    erpnext_ready(run)
    jar = http.cookiejar.CookieJar()
    op = _opener(jar)
    _frappe(run, "sign in as Administrator", op, "login", {"usr": "Administrator", "pwd": admin_password})
    wizard = dict(ERP_WIZARD, password=run.keep(secrets.token_urlsafe(24)))
    _frappe(run, "complete the setup wizard", op, "frappe.desk.page.setup_wizard.setup_wizard.setup_complete",
            {"args": wizard})
    jar.clear()
    _frappe(run, "sign in again", op, "login", {"usr": "Administrator", "pwd": admin_password})
    got = _frappe(run, "generate the keys", op, "frappe.core.doctype.user.user.generate_keys",
                  {"user": "Administrator"})
    if not isinstance(got, dict) or not got.get("api_key") or not got.get("api_secret"):
        raise Stop("the credential step 'generate the keys' gave no key and secret")
    token = run.keep(f"{run.keep(got['api_key'])}:{run.keep(got['api_secret'])}")
    run.say(f"{run.service}: the setup wizard was completed with made-up details and the API key and secret were "
            "made in the job (masked; never printed)")
    return token


# ── the repository's own steps (act 8 steps 9 and 10; 21 and 22) ────────────────────────────────────────────────

def said_lines(run: Run, text: str) -> List[str]:
    """Of a child's output, only the lines it says for the service, its report's lines (said with the service's name in
    front) and pytest's result line."""
    keep = []
    for ln in (text or "").splitlines():
        ln = ln.rstrip()
        if ln.startswith(f"{run.service}: ") or RESULT_LINE.match(ln):
            keep.append(ln)
        elif REPORT_LINE.match(ln):
            keep.append(f"{run.service}: {ln.strip()}")
    return keep


def child_env(run: Run, credential: str) -> Dict[str, str]:
    from agentic_core.adapters import service as SV
    svc = SV.SERVICES[run.service]
    env = {k: v for k, v in os.environ.items() if not k.startswith("ACT8_")}
    for k in ("G39_LIVE_RECORD", "G39_LIVE_RELEASE"):
        env.pop(k, None)
    env[svc.switch] = "true"
    env[svc.credential_env] = credential
    env["G39_LIVE_SERVICE"] = run.service
    env["G39_LIVE_PORT"] = str(run.port)
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def live_test(env: Dict[str, str]) -> "subprocess.CompletedProcess[str]":
    return subprocess.run([sys.executable, "-m", "pytest", "integration_tests/test_g39_products.py", "-k", "live_owner",
                           "-s", "-q", "--tb=no", "-p", "no:cacheprovider", "--no-header", "-rN"], cwd=str(ROOT), env=env,
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)


#  a made-up wrong credential in each service's own form (it opens nothing)
WRONG = {"twenty": "made-up-wrong-key-" + "0" * 32, "erpnext": "madeupwrong0:madeupwrong0"}


def refusal_steps(run: Run, credential: str) -> int:
    """G151 (FU-2957): what the live test says with no credential (refused before anything is opened, naming the variable)
    and with a wrong one (the service's own status). 0 when both are refused as the row asks, 1 otherwise."""
    from agentic_core.adapters import service as SV
    svc = SV.SERVICES[run.service]
    code = 0
    env = child_env(run, credential)
    del env[svc.credential_env]
    for what, e, want in (("no credential", env, SV.REFUSE_NO_CREDENTIAL.format(env=svc.credential_env)),
                          ("a wrong credential", dict(env, **{svc.credential_env: WRONG[run.service]}),
                           "the service answered 40")):
        p = live_test(e)
        stopped = [ln for ln in p.stdout.splitlines() if ln.startswith(f"{run.service}: the run stopped: ")]
        said = stopped[0].split("the run stopped: ", 1)[1][:200] if len(stopped) == 1 else "not refused"
        held = p.returncode != 0 and said.startswith(want)
        run.say(f"{run.service}: with {what}: {said if held else 'not refused as expected'}")
        code = code or (0 if held else 1)
    return code


def repo_steps(run: Run, credential: str) -> int:
    env = child_env(run, credential)
    py = sys.executable
    port = ["--port", str(run.port)]
    for step in (["check"], ["load"]):
        p = subprocess.run([py, "scripts/service_load.py", *step, run.service, *port], cwd=str(ROOT), env=env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
        for ln in said_lines(run, p.stdout):
            run.say(ln)
        if p.returncode != 0:
            run.say(f"{run.service}: service_load.py {step[0]} ended with exit {p.returncode}; the run stops")
            return 2
    p = live_test(env)
    for ln in said_lines(run, p.stdout):
        run.say(ln)
    return 0 if p.returncode == 0 else 1


def summary(run: Run, code: int) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        return
    head = {0: "read whole", 1: "differs, or the live test failed", 2: "a step was refused"}[code]
    #  review 2 of G100: LF on every machine (test_w1189_: no text-mode write in scripts/ unless named there)
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(f"### Act 8 in CI: {run.service} ({head})\n\n```\n" + "\n".join(run.said) + "\n```\n\n")


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) != 1 or argv[0] not in PORTS:
        print("usage: python scripts/act8_ci.py twenty|erpnext")
        return 2
    run = Run(argv[0])
    try:
        if run.service == "twenty":
            cred = twenty_credential(run)
            twenty_clear_demo(run, cred)
        else:
            cred = erpnext_credential(run, os.environ.get("ACT8_ERP_ADMIN_PASSWORD", ""))
        refused = refusal_steps(run, cred)
        code = repo_steps(run, cred) or refused
    except Stop as e:
        run.say(f"{run.service}: STOPPED - {e}")
        code = 2
    summary(run, code)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
