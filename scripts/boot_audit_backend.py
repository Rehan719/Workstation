"""Boot the backend a MILESTONE M1/M2 fidelity audit measures: a FRESH store and the CI AI posture.

Started through .claude/launch.json ("Backend M1 Audit"), never from a shell — a dev server goes through the
preview mechanism so the session can see it, stop it, and read its log. The environment is set HERE rather than
in .env because .env holds live secrets, and because load_dotenv() does not override already-set variables,
which would make the precedence between the two unreadable.

AI_DISABLE_LOCAL=1 is NOT the shipped default. It mirrors CI, and it is the posture that makes floor-disclosure
assessable: with the flag unset and Ollama reachable, the gateway serves from the local model and an assessor
cannot tell a disclosed floor from a served answer. fidelity_audit_v7.js says so in its own header.

THE STORE IS SCRATCH ON PURPOSE. An audit against an empty platform is exactly where fabrication shows — a
surface with no data either says so or invents something. A finding of the form "there are no entities" is
about the STORE, not the platform, and a refuter should correct it.

THE PORT MUST BE FREE BEFORE THIS STARTS. During W629 an audit agent started its own backend on :8031 and a
second boot exited silently, so the audit measured the wrong process. The launcher refuses rather than
silently losing: if the port answers already, it says so and exits non-zero. Confirm the booted commit through
/api/v1/health or any route only HEAD carries before spending twelve agents on it.

THE LOCAL MODEL'S CONFIGURATION (W1791, built in M20; P5.22, the final audit in both configurations, ruled
2026-11-06). On the Owner's machine, through the Owner's local session:
    python scripts/boot_audit_backend.py --configuration local_model
boots the same scratch store with the local model as the gateway's default: AI_DISABLE_LOCAL is left unset, and the
local runtime's address and model name are the Owner's own OLLAMA settings, read from the environment (OLLAMA_URL or
OLLAMA_BASE_URL, and OLLAMA_MODEL); no model name is typed here, and a runtime that is not on loopback is refused.
Once it answers, it asks one answer of POST /api/v1/avatar/chat and checks it was served by the local runtime
(served_by "ollama" or "ollama:<the name the runtime answered with>"); if the floor served it, the backend is stopped
and the reason said, because a local_model run measured on the floor would be mislabelled. It prints the base URL,
the commit and the served model, then the workflow runs with configuration local_model. Without --configuration, or
with --configuration floor, it boots as before.
"""
import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import threading
import time

PORT = int(os.environ.get("M1_PORT", "8031"))
#  W785 - the default store is the machine's temp directory, not a path written for one machine (on Linux the old
#  default, a Windows drive path, made a folder named after that whole path inside the working directory)
STORE = pathlib.Path(os.environ.get("M1_STORE", str(pathlib.Path(tempfile.gettempdir()) / "m1_audit")))
CONFIGURATIONS = ("floor", "local_model")
LOCAL_SERVERS = ("ollama",)
ROOT = str(pathlib.Path(__file__).resolve().parents[1])


def _port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def configuration_of(argv) -> str:
    """The configuration named on the command line (floor by default); anything else is refused."""
    argv = list(argv or [])
    if "--configuration" not in argv:
        return "floor"
    i = argv.index("--configuration")
    name = argv[i + 1] if i + 1 < len(argv) else ""
    if name not in CONFIGURATIONS:
        raise SystemExit(f"REFUSED: --configuration is one of {', '.join(CONFIGURATIONS)}")
    return name


def posture(configuration: str, environ) -> dict:
    """W1791 - what the environment must say for the configuration: the floor sets AI_DISABLE_LOCAL=1; the local
    model leaves it unset and reads the Owner's own OLLAMA settings, refusing when they are missing or off loopback.
    Returns the variables to set (an empty value means unset)."""
    if configuration == "floor":
        return {"AI_DISABLE_LOCAL": "1"}
    url = environ.get("OLLAMA_URL") or environ.get("OLLAMA_BASE_URL") or ""
    if not environ.get("OLLAMA_MODEL"):
        raise SystemExit("REFUSED: the local model's configuration reads the Owner's OLLAMA_MODEL from the environment, "
                         "and it is not set (no model name is typed here)")
    if not url:
        raise SystemExit("REFUSED: the local model's configuration reads the local runtime's address (OLLAMA_URL or "
                         "OLLAMA_BASE_URL) from the environment, and neither is set")
    #  review 1 of M20: each address the code reads (the gateway OLLAMA_URL, the config OLLAMA_BASE_URL) is checked by
    #  its host, so "http://localhost:1@elsewhere" or a loopback OLLAMA_URL beside an outside OLLAMA_BASE_URL is refused
    import urllib.parse
    for name in ("OLLAMA_URL", "OLLAMA_BASE_URL"):
        got = environ.get(name)
        if not got:
            continue
        try:
            u = urllib.parse.urlsplit(got)
            host, port = u.hostname, u.port
        except ValueError:
            host, port, u = None, None, None
        if u is None or u.scheme != "http" or "@" in u.netloc or host not in ("127.0.0.1", "localhost") or not port:
            raise SystemExit("REFUSED: the local runtime is reached on loopback only, on the Owner's own machine "
                             f"({name} is not an http address on 127.0.0.1 or localhost with a port)")
    #  and no outside provider is reached: the external accelerants are left off for this boot
    return {"AI_DISABLE_LOCAL": "", "AI_ALLOW_EXTERNAL": ""}


def served_check(transport, base: str, environ=None) -> dict:
    """One answer asked of the booted backend, and whether the local runtime served it (read from served_by). The
    model is the one served_by names, or for the bare runtime name its default, as the Owner's OLLAMA_MODEL names it
    (read from the environment, never typed)."""
    environ = os.environ if environ is None else environ
    import json
    status, raw = transport("POST", f"{base}/api/v1/avatar/chat",
                            json.dumps({"message": "Which configuration answers this?", "context": "ceo"}).encode())
    try:
        body = json.loads(raw.decode("utf-8")) if status == 200 else {}
    except ValueError:
        body = {}
    sb = str(body.get("served_by") or "")
    local = sb.split(":", 1)[0] in LOCAL_SERVERS and body.get("is_external") is not True
    return {"status": status, "served_by": sb or None, "served_by_local_model": local,
            "model": ((sb.split(":", 1)[1].strip() or None) if ":" in sb else
                      (environ.get("OLLAMA_MODEL") or None)) if local else None,
            "model_basis": ("named by the answer's served_by" if local and ":" in sb else
                            "the runtime's default, as OLLAMA_MODEL names it in this environment" if local else
                            "no local model served it"),
            "basis": ("served by the local runtime, as the answer's served_by says" if local else
                      f"not served by the local runtime (served_by {sb or 'absent'}): this backend is not the "
                      "local model's configuration")}


def commit_of(root: str = ROOT) -> str:
    r = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, timeout=60)
    dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=root, capture_output=True,
                           text=True, timeout=60).stdout.strip()
    return r.stdout.strip() + (" (with uncommitted changes: not a measurement of that commit)" if dirty else "")


def _http(method: str, url: str, body: bytes):
    import urllib.error
    import urllib.request
    req = urllib.request.Request(url, data=body, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return r.status, r.read(256 * 1024)
    except urllib.error.HTTPError as e:
        return e.code, e.read(256 * 1024)


def _after_boot(base: str, configuration: str) -> None:
    import signal
    for _ in range(240):
        if _port_in_use(PORT):
            break
        time.sleep(0.5)
    said = served_check(_http, base) if configuration == "local_model" else None
    print(f"audit backend: {base} · commit {commit_of()} · configuration {configuration}"
          + (f" · {said['basis']}" + (f" ({said['model']})" if said and said.get("model") else "") if said else ""),
          flush=True)
    if said is not None and not said["served_by_local_model"]:
        print("REFUSED: the local model did not serve the check's answer, so the backend is stopped", flush=True)
        os.kill(os.getpid(), signal.SIGINT)


def boot(argv) -> None:
    configuration = configuration_of(argv)
    if _port_in_use(PORT):
        print(f"REFUSED: something already answers on :{PORT}. A second boot would exit silently and the audit "
              f"would measure the wrong process (W629). Stop it first, or set M1_PORT.", file=sys.stderr)
        raise SystemExit(2)
    wanted = posture(configuration, os.environ)

    for sub in ("data", "projects", "proposals", "synth", "listings"):
        (STORE / sub).mkdir(parents=True, exist_ok=True)

    os.environ["WORKSTATION_AUDIT_BACKEND"] = "1"       # W676: an audit agent is never handed the Owner's matter folder
    os.environ["LEGAL_BUNDLE_DIR"] = str(STORE / "legal_bundle_of_no_one")
    os.environ.update({
        "DATA_DIR": str(STORE / "data"),
        "WORKSTATION_DATA_DIR": str(STORE / "data"),
        "WORKSTATION_UEG_PATH": str(STORE / "data" / "ueg.json"),
        "PROJECTS_DIR": str(STORE / "projects"),
        "PROPOSALS_DIR": str(STORE / "proposals"),
        "SYNTHESIS_OUTPUT_DIR": str(STORE / "synth"),
        "LISTINGS_DIR": str(STORE / "listings"),
        "PYTHONIOENCODING": "utf-8",
    })
    for k, v in wanted.items():                         # W1791 - the configuration's posture
        if v:
            os.environ[k] = v
        else:
            os.environ.pop(k, None)

    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)

    import uvicorn  # noqa: E402 — imported AFTER the env is set, so module-level config reads it

    print(f"audit backend: store {STORE} · port {PORT} · configuration {configuration}"
          + (" · AI_DISABLE_LOCAL=1" if configuration == "floor" else " · the local model as the gateway's default"),
          flush=True)
    threading.Thread(target=_after_boot, args=(f"http://127.0.0.1:{PORT}", configuration), daemon=True).start()
    #  no --reload: a reloader forks a second process that re-reads the store, and the audit must see ONE
    uvicorn.run("agentic_core.app_mvp:app", host="127.0.0.1", port=PORT, reload=False, log_level="warning")


if __name__ == "__main__":
    boot(sys.argv[1:])
