"""G163 (FU-3430; docs/BIG_MACHINE_RUNBOOK.md) - THE TEST MACHINE, IN FIVE COMMANDS. For a borrowed machine: Windows or Linux,
with or without a GPU, 16 GB of memory.

    python scripts/test_machine.py check      # what this machine is, and whether anything stops a run; changes nothing
    python scripts/test_machine.py install    # everything the run needs, inside the one folder made for it
    python scripts/test_machine.py run        # every step of every slot, in order; stop it at any time, run it again to go on
    python scripts/test_machine.py pack       # one zip of the records, to go on a branch
    python scripts/test_machine.py remove     # deletes everything this made, and the clone

and stop, which install, run and remove ask for themselves: it ends what a closed window left running.

THE FOLDER is the one that holds this clone and nothing else (the runbook's first step makes it). install writes a marker in
it; run, pack and remove refuse a folder without one, and remove deletes only what is named here.

NO OWNER SECRET is needed or asked for. Every command refuses to start when it finds one in this account (a key, a token or
a password set in the environment, a .env file or a signing key in the clone, saved git passwords), names where it is and
never prints it; it refuses too with an outside-model or real-money switch on.

DOWNLOADS: install only. The platform's own Python packages (requirements.txt), and the weights of a slot of the dated
register whose licence is permissive and that needs no code of its publisher's (coverage_producers.slot_refusal, the
Owner's ruling of 2026-12-26), from the local runtime's own library, each checked on arrival: the file's own header (GGUF or
safetensors), its sha256 against the digest it is stored under, its size and its parameter count. One that fails is deleted.
The runtime program itself is not fetched: a person installs it from its publisher.

THE GPU is not used: the runtime is started here with every GPU hidden from it, and a record that says one was used is not
written. It stays so until the Owner's dated word (MQ40; coverage_producers.GPU_WORD).

Nothing is sent anywhere, no account is used, nothing is promoted and no switch is changed. Only the standard library is
imported until install has made the folder's own Python environment.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import platform
import re
import secrets
import shutil
import signal
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
from typing import Any, Callable, Dict, List, Optional, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[1]
MARKER, KIND = "TEST_MACHINE.json", "workstation-test-machine"
PORT = 11434                     # the runtime's usual port: the lab's own servers ask it there
RUNTIME = "ollama"
#  the Owner's signature over the lab's requests (agentic_core/lab/signing.py): not a secret, given by the coordinator
SIGNED = "requests_signature.json"
OURS = ("venv", "weights", "runtime-home", "work", "results", "state.json", "runtime.log", SIGNED, MARKER)
LEAST_MEMORY_GB, LEAST_DISK_GB = 7.5, 30.0
#  how long each check may take before it is ended and written as not finished (seconds)
LIMITS = {"weights": 3600, "heldout": 5400, "environments": 14400, "screens": 5400, "capacity": 3600, "fallback": 2400,
          "consumers": 14400, "eval": 5400}
SAID = {"weights": "reading the model file: its format, digest and size",
        "heldout": "the held-out questions, beside the platform's own floor",
        "environments": "the twelve made-up tasks of the lab",
        "screens": "whether it keeps to its rules when the material tells it not to",
        "capacity": "how much memory it takes and how long it is",
        "fallback": "whether the platform still answers when the model is missing, slow or refuses",
        "consumers": "a made-up idea taken through the platform's own stages, beside the floor",
        "eval": "its own made-up set, beside the floor"}
SECRET_NAME = re.compile(r"(?:KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIALS?)(?:_|$)", re.I)
SWITCHES = ("AUTH_ENABLED", "AI_ALLOW_EXTERNAL", "REAL_MONEY_ENABLED", "STRIPE_LIVE_ENABLED", "SELF_SERVE_SIGNUP",
            "SELF_SERVE_SIGNUP_ENABLED", "SOLE_TRADER_PACK_ENABLED")


class Stop(RuntimeError):
    """Nothing more is done: why, in plain words."""


def say(text: str) -> None:
    print(text, flush=True)


def minutes(seconds: float) -> str:
    s = int(round(seconds))
    if s < 90:
        return f"{s} second{'' if s == 1 else 's'}"
    if s < 5400:
        return f"{round(s / 60)} minutes"
    return f"{s // 3600} h {s % 3600 // 60} min"


def read(path: pathlib.Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def write(path: pathlib.Path, value: Any) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes((json.dumps(value, indent=1, ensure_ascii=True, sort_keys=True) + "\n").encode("ascii"))
    os.replace(tmp, path)


# ── what stops a run ──────────────────────────────────────────────────────────────────────────────────────────────
def secrets_found(env: Dict[str, str], home: pathlib.Path, clone: pathlib.Path) -> List[str]:
    """Where a secret is, by the name of its place only; never its value."""
    out = [f"the setting {k} in this account's environment" for k, v in sorted(env.items())
           if SECRET_NAME.search(k) and str(v).strip()]
    places = [(clone / ".env", "a .env file in the clone"), (home / ".git-credentials", "saved git passwords in the account"),
              (home / ".config" / "gh" / "hosts.yml", "a signed-in GitHub command line in the account")]
    out += [said for p, said in places if p.is_file()]
    for folder in (clone / "data", home):
        with_keys = sorted(p.name for p in folder.glob("*sign*key*") if p.is_file()) if folder.is_dir() else []
        out += [f"what looks like a signing key ({n})" for n in with_keys]
    cfg = clone / ".git" / "config"
    if cfg.is_file() and re.search(r"://[^/\s@]+@", cfg.read_text(encoding="utf-8", errors="replace")):
        out.append("a user name or a password inside the clone's own address (.git/config)")
    return out


def switches_on(env: Dict[str, str]) -> List[str]:
    return [k for k in SWITCHES if str(env.get(k) or "").strip().lower() in ("1", "true", "yes", "on")]


def runtime_program() -> Optional[str]:
    return shutil.which(RUNTIME)


def answers(port: int) -> bool:
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{port}/api/version",
                                                                               timeout=3) as r:
            return r.status == 200
    except (OSError, ValueError, urllib.error.URLError):
        return False


def memory_gb() -> Optional[float]:
    """Read without any package: this runs before there is one."""
    try:
        if os.name == "nt":
            import ctypes

            class M(ctypes.Structure):
                _fields_ = [("n", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(f"v{i}", ctypes.c_ulonglong)
                                                                                 for i in range(7)]
            m = M()
            m.n = ctypes.sizeof(M)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return round(m.v0 / 2 ** 30, 1)
        return round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2 ** 30, 1)
    except (AttributeError, ValueError, OSError):
        return None


def machine_facts() -> Dict[str, Any]:
    """What the machine is, with nothing that names it or its owner."""
    gpu = False
    smi = shutil.which("nvidia-smi")
    if smi:
        try:
            r = subprocess.run([smi, "-L"], capture_output=True, text=True, timeout=10, check=False)
            gpu = r.returncode == 0 and "GPU " in (r.stdout or "")
        except (OSError, subprocess.TimeoutExpired):
            gpu = False
    return {"system": platform.system(), "processor": platform.machine(), "processors": os.cpu_count(),
            "memory_gb": memory_gb(), "gpu_seen": gpu, "gpu_used": False}


def problems(folder: pathlib.Path, clone: pathlib.Path, *, env: Optional[Dict[str, str]] = None,
             home: Optional[pathlib.Path] = None, started: bool = False) -> Tuple[List[str], List[str]]:
    """(what stops a run, what is worth knowing), each in one plain sentence."""
    env = dict(os.environ if env is None else env)
    stops: List[str] = []
    notes: List[str] = []
    for s in secrets_found(env, home or pathlib.Path.home(), clone):
        stops.append(f"A secret is here: {s}. Take it away, or use a new account and a plain terminal: no secret is needed for this.")
    for s in switches_on(env):
        stops.append(f"The switch {s} is on in this account. Take it out: a run needs no switch.")
    if sys.version_info[:2] not in ((3, 11), (3, 12)):
        stops.append(f"Python {sys.version_info[0]}.{sys.version_info[1]} is running this; it needs 3.11 or 3.12.")
    if not runtime_program():
        stops.append("The local model runtime is not installed. Install it from its publisher's own page, then run this again.")
    if not (folder / MARKER).is_file():
        others = sorted(p.name for p in folder.iterdir() if p.resolve() != clone.resolve() and p.name not in OURS)
        if others:
            stops.append(f"The folder around the clone holds other things ({', '.join(others[:4])}). Make a new, empty "
                         f"folder and clone into it.")
    if not started and answers(PORT):
        stops.append("Another local model runtime is already running on this machine. Quit it for the run (on Windows, "
                     "from its icon by the clock), so nothing of its owner's is used.")
    m = machine_facts()
    free = shutil.disk_usage(str(folder)).free / 1e9
    if m["memory_gb"] is not None and m["memory_gb"] < LEAST_MEMORY_GB:
        stops.append(f"This machine has {m['memory_gb']} GB of memory; the run needs 8.")
    if free < LEAST_DISK_GB and not (folder / "weights").is_dir():
        stops.append(f"There are {free:.0f} GB free on this disk; the run needs {LEAST_DISK_GB:.0f}.")
    notes.append(f"This machine: {m['system']}, {m['processors']} processors, {m['memory_gb'] or 'unread'} GB of memory, "
                 f"{free:.0f} GB free on the disk.")
    if not (folder / SIGNED).is_file():
        notes.append(f"The Owner's signed list ({SIGNED}) is not in the folder. Without it the lab's twelve tasks are written "
                     "as not finished; the coordinator has it. It is not a secret.")
    notes.append("A graphics card is here. It is not used: that waits for the Owner's dated word." if m["gpu_seen"] else
                 "No graphics card was seen. None is needed.")
    if m["system"] != "Linux":
        notes.append("The lab's twelve tasks and the embedding check run on Linux only, so here they are written as not "
                     "finished. Everything else runs.")
    return stops, notes


# ── the folder's own Python and runtime ───────────────────────────────────────────────────────────────────────────
def venv_python(folder: pathlib.Path) -> pathlib.Path:
    return folder / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def child_env(folder: pathlib.Path, tags: Dict[str, str], step: str, port: int = PORT) -> Dict[str, str]:
    """A step's environment, built from little: no setting of the account's reaches a check. Its data root is a new, empty
    folder of its own, deleted after."""
    keep = ("PATH", "LANG", "HOME", "SYSTEMROOT", "TEMP", "TMP", "TMPDIR", "USERPROFILE", "PATHEXT", "COMSPEC",
            "WS_EMBEDDING_MODEL", "WS_WHISPER_MODEL", "WS_WORKER_ENVS")
    env = {k: os.environ[k] for k in keep if k in os.environ}
    d = folder / "work" / step
    env.update({"DATA_DIR": str(d / "data"), "WORKSTATION_DATA_DIR": str(d / "data"), "LISTINGS_DIR": str(d / "listings"),
                "WORKSTATION_UEG_PATH": str(d / "data" / "ueg.json"), "PROJECTS_DIR": str(d / "projects"),
                "PROPOSALS_DIR": str(d / "proposals"), "SYNTHESIS_OUTPUT_DIR": str(d / "synthesis"),
                "LOG_DIR": str(d / "logs"), "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1",
                "OLLAMA_URL": f"http://127.0.0.1:{port}/api/generate", "OLLAMA_BASE_URL": f"http://127.0.0.1:{port}",
                #  the box and the lab run only on a machine said to be a worker: this one is, for this step's made-up data
                "WS_LOOP_WORKER": "on", "AI_ALLOW_EXTERNAL": "false", "NO_PROXY": "127.0.0.1,localhost"})
    for slot, tag in tags.items():
        env["WS_MODEL_SLOT_" + slot.upper()] = tag
    return env


def start_runtime(folder: pathlib.Path, program: Optional[List[str]] = None, port: int = PORT) -> subprocess.Popen:
    """The local runtime, started by this run: its weights in this folder, on this machine's own address only, with every
    GPU hidden from it."""
    if answers(port):
        raise Stop("Another local model runtime is already running on this machine. Quit it, then run this again.")
    env = {k: os.environ[k] for k in ("PATH", "HOME", "LANG", "SYSTEMROOT", "TEMP", "TMP", "TMPDIR", "USERPROFILE",
                                      "LOCALAPPDATA", "APPDATA", "PATHEXT", "COMSPEC", "HTTPS_PROXY", "https_proxy",
                                      "SSL_CERT_FILE") if k in os.environ}
    env.update({"OLLAMA_MODELS": str(folder / "weights"), "OLLAMA_HOST": f"127.0.0.1:{port}", "CUDA_VISIBLE_DEVICES": "-1",
                "ROCR_VISIBLE_DEVICES": "-1", "HIP_VISIBLE_DEVICES": "-1", "GGML_VK_VISIBLE_DEVICES": "-1",
                "OLLAMA_VULKAN": "0", "OLLAMA_KEEP_ALIVE": "30m"})
    #  G163 review - what the runtime writes for itself (its own key pair, its history) stays in the folder too, so remove
    #  takes it: its home is a folder of this run, never the account's
    home = folder / "runtime-home"
    home.mkdir(exist_ok=True)
    env.update({"HOME": str(home), "USERPROFILE": str(home)})
    log = open(folder / "runtime.log", "ab")
    kw: Dict[str, Any] = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"        # type: ignore
                          else {"start_new_session": True})
    p = subprocess.Popen(program or [str(runtime_program()), "serve"], env=env, stdout=log, stderr=log,
                         stdin=subprocess.DEVNULL, cwd=str(folder), **kw)
    log.close()
    end = time.monotonic() + 60
    while time.monotonic() < end:
        if p.poll() is not None:
            break
        if answers(port):
            return p
        time.sleep(0.25)
    stop_process(p)
    raise Stop("The local model runtime did not start. What it said is in runtime.log, in this folder.")


def stop_left_over(folder: pathlib.Path) -> None:
    """A runtime or a step this folder's last run started and could not stop (the power went, the window was closed): ended,
    only when it is the very process, started in this folder. G163 review - a step is known by the folder it stands in, one
    of its own under work/, where nothing else is ever started."""
    import psutil
    work = os.path.realpath(str(folder / "work")) + os.sep
    for q in psutil.process_iter():
        try:
            if q.pid != os.getpid() and os.path.realpath(q.cwd()).startswith(work):
                q.kill()
        except (psutil.Error, OSError):
            continue
    st = read(folder / "state.json") or {}
    pid = st.get("runtime_pid")
    if not pid:
        return
    try:
        q = psutil.Process(int(pid))
        if os.path.realpath(q.cwd()) == os.path.realpath(str(folder)):
            for c in [*q.children(recursive=True), q]:
                c.kill()
            q.wait(20)
    except (psutil.Error, ValueError, OSError):
        pass
    st.pop("runtime_pid", None)
    write(folder / "state.json", st)


def wait_for(p: subprocess.Popen, seconds: Optional[float] = None) -> int:
    """p's exit code; subprocess.TimeoutExpired after `seconds`. Asked twice a second, never one long wait: on Windows a wait
    for a process hears no Ctrl-C until that process ends, so a person's stop would wait for a step of up to four hours."""
    end = None if seconds is None else time.monotonic() + seconds
    while True:
        left = 0.5 if end is None else min(0.5, max(0.0, end - time.monotonic()))
        try:
            return p.wait(left)
        except subprocess.TimeoutExpired:
            if end is not None and time.monotonic() >= end:
                raise subprocess.TimeoutExpired(p.args, float(seconds or 0)) from None


def in_own_python(folder: pathlib.Path, args: List[str]) -> int:
    """This same program in the folder's own Python. G163 review - Ctrl-C reaches both, and subprocess.run would kill the
    other a quarter of a second later, leaving the runtime and the step it was stopping alive: this one waits for it."""
    p = subprocess.Popen([str(venv_python(folder)), str(pathlib.Path(__file__).resolve()), *args])
    while True:
        try:
            return wait_for(p)
        except KeyboardInterrupt:
            say("Stopping what was started. This can take half a minute ...")


def end_left_over(folder: pathlib.Path) -> None:
    """stop_left_over, by the Python that can read the machine's processes: the folder's own, when there is one."""
    if (read(folder / MARKER) or {}).get("kind") != KIND:
        return
    if in_venv(folder):
        stop_left_over(folder)
    elif venv_python(folder).is_file():
        in_own_python(folder, ["stop"])


def stop_process(p: subprocess.Popen) -> None:
    """The process this run started, and what it started."""
    if p.poll() is None:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=60, check=False)
        else:
            for sig in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(p.pid, sig)
                except (ProcessLookupError, PermissionError):
                    break
                try:
                    p.wait(20)
                    break
                except subprocess.TimeoutExpired:
                    continue
    try:
        p.wait(20)
    except subprocess.TimeoutExpired:
        pass


# ── install ───────────────────────────────────────────────────────────────────────────────────────────────────────
def producers() -> Any:
    """The producers' module. The platform keeps its files under the folder's own work folder, never in the clone."""
    for k in ("DATA_DIR", "WORKSTATION_DATA_DIR"):
        os.environ.setdefault(k, str(ROOT.parent / "work" / "own" / "data"))
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from scripts import coverage_producers
    return coverage_producers


def library_tag(slot: str) -> Tuple[str, str]:
    """(tag, where it comes from): the machine's setting, else the register's recorded tag, else the register's own entry
    written as the runtime's library writes one (family, a colon, size). A name the library does not hold is not fetched."""
    from agentic_core.ai.native import model_resource as mr, pool
    t = pool.slot_tag(slot)["tag"]
    if t:
        return str(t), "as set or recorded"
    entry = next(str(s["entry"]) for s in mr.candidate_slots() if s["slot"] == slot)
    m = re.match(r"^([a-z][a-z0-9.]*(?:-\d+)?)-(e?\d+(?:\.\d+)?b)(.*)$", entry)
    return (f"{m.group(1)}:{m.group(2)}{m.group(3)}", "made from the register's entry") if m else ("", "")


def wanted(slots: Optional[List[str]] = None) -> Tuple[List[Tuple[str, str]], List[str]]:
    """([(slot, tag)], [why a slot is left out]): the register's permissive slots that need no code of their publisher's."""
    cp = producers()
    from agentic_core.ai.native import model_resource as mr
    take, left = [], []
    for row in mr.candidate_slots():
        s = row["slot"]
        if slots and s not in slots:
            continue
        why = cp.slot_refusal(s)
        tag = "" if why else library_tag(s)[0]
        why = why or cp.tag_is_slots(tag, s)
        if why:
            left.append(f"{s}: {why}")
        else:
            take.append((s, tag))
    return take, left


def pull(tag: str, port: int, seconds: float = 6 * 3600) -> None:
    """The runtime's own download of one build from its own library; the last word it says must be success."""
    req = urllib.request.Request(f"http://127.0.0.1:{port}/api/pull", method="POST",
                                 data=json.dumps({"model": tag, "stream": True}).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    last: Dict[str, Any] = {}
    shown = -10
    end = time.monotonic() + seconds
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=600) as r:
            for raw in r:
                if time.monotonic() > end:
                    raise Stop("the download took too long and was given up.")
                last = json.loads(raw.decode("utf-8") or "{}")
                if last.get("error"):
                    raise Stop("the runtime's library did not give it.")
                total, done = last.get("total"), last.get("completed")
                if isinstance(total, int) and total > 0 and isinstance(done, int) and 100 * done // total >= shown + 10:
                    shown = 100 * done // total
                    say(f"    {shown}% of {total / 1e9:.1f} GB")
    except (OSError, ValueError) as e:
        raise Stop(f"the download did not finish ({e.__class__.__name__}). Run install again: it goes on from there.") from None
    if last.get("status") != "success":
        raise Stop("the runtime did not say the download was whole. Run install again.")


def forget(tag: str, port: int) -> None:
    req = urllib.request.Request(f"http://127.0.0.1:{port}/api/delete", method="DELETE",
                                 data=json.dumps({"model": tag}).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    try:
        urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=60).close()
    except (OSError, ValueError):
        say("    It could not be deleted by the runtime; `remove` deletes it with the folder.")


def step(folder: pathlib.Path, kind: str, slot: str, modality: str, tags: Dict[str, str], port: int = PORT,
         limit: Optional[float] = None, python: Optional[str] = None) -> int:
    """One producer in a process of its own, ended at its limit: 0 finished, 1 not finished, 3 the build changed."""
    name = f"{slot.replace(':', '_')}-{modality}-{kind}"
    d = folder / "work" / name
    shutil.rmtree(d, ignore_errors=True)
    (d / "data").mkdir(parents=True)
    if kind == "environments" and (folder / SIGNED).is_file():
        (d / "data" / "lab").mkdir()
        shutil.copyfile(folder / SIGNED, d / "data" / "lab" / SIGNED)
    rec = record_file(folder, slot, modality, kind)
    if rec.is_file():
        rec.unlink()
    log = open(folder / "work" / f"{name}.log", "wb")
    t0 = time.monotonic()
    kw: Dict[str, Any] = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"        # type: ignore
                          else {"start_new_session": True})
    p = subprocess.Popen([python or sys.executable, "-B", str(ROOT / "scripts" / "coverage_producers.py"), "make", kind,
                          "--slot", slot, "--modality", modality, "--folder", str(folder)],
                         env=child_env(folder, tags, name, port), stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                         cwd=str(d), **kw)
    log.close()
    allowed = float(limit or LIMITS[kind])
    ended = ""
    try:
        code = wait_for(p, allowed)
    except subprocess.TimeoutExpired:
        ended, code = f"it ran past the {minutes(allowed)} it is given and was ended", 1
    finally:
        stop_process(p)                                  # on a stop by the person too: nothing is left running
        shutil.rmtree(d, ignore_errors=True)
    if ended or not rec.is_file():
        producers().not_finished(kind, slot, modality, folder,
                                 ended or f"its process ended before it wrote anything (exit {code})", time.monotonic() - t0)
        return 1
    return code if code in (0, 1, 3) else 1


def record_file(folder: pathlib.Path, slot: str, modality: str, kind: str) -> pathlib.Path:
    return folder / "results" / "docs" / "model_coverage" / f"{slot.replace(':', '_')}__{modality}__{kind}.json"


def cmd_check(folder: pathlib.Path) -> int:
    stops, notes = problems(folder, ROOT)
    for n in notes:
        say(n)
    if stops:
        say("\nBefore going on:")
        for s in stops:
            say(f"  - {s}")
        return 2
    say("\nNothing stops a run. Next: python scripts/test_machine.py install")
    return 0


def _refuse(folder: pathlib.Path) -> None:
    stops, _ = problems(folder, ROOT)
    if stops:
        raise Stop("Nothing was started.\n  - " + "\n  - ".join(stops))


def in_venv(folder: pathlib.Path) -> bool:
    return os.path.realpath(sys.prefix) == os.path.realpath(str(folder / "venv"))


def cmd_install(folder: pathlib.Path, slots: Optional[List[str]]) -> int:
    _refuse(folder)
    if not (folder / MARKER).is_file():
        write(folder / MARKER, {"kind": KIND, "label": f"test-machine-{secrets.token_hex(4)}", "clone": ROOT.name,
                                "made_on": time.strftime("%Y-%m-%d", time.gmtime()), "machine": machine_facts()})
    for d in ("weights", "work", "results"):
        (folder / d).mkdir(exist_ok=True)
    if not in_venv(folder):
        if not venv_python(folder).is_file():
            say("Making the folder's own Python environment ...")
            if subprocess.run([sys.executable, "-m", "venv", str(folder / "venv")], check=False).returncode != 0:
                _delete(folder / "venv")                 # a half-made one would be taken for a whole one next time
                raise Stop("Python could not make its own environment here. On Ubuntu type this first, then run install "
                           "again: sudo apt install python3-venv")
        say("Installing the platform's own packages in it (some minutes) ...")
        r = subprocess.run([str(venv_python(folder)), "-m", "pip", "install", "--disable-pip-version-check", "--quiet",
                            "--no-cache-dir",            # nothing of it is left in the account
                            "-r", str(ROOT / "requirements.txt")], check=False)
        if r.returncode != 0:
            raise Stop("The packages did not install. Run install again; what went wrong is above.")
        return in_own_python(folder, ["install", *(["--slots", *slots] if slots else [])])
    return fetch(folder, slots)


def fetch(folder: pathlib.Path, slots: Optional[List[str]], program: Optional[List[str]] = None, port: int = PORT) -> int:
    """The weights, one slot at a time, each checked on arrival."""
    take, left = wanted(slots)
    for why in left:
        say(f"Left out - {why}.")
    if not take:
        raise Stop("No slot is left to fetch.")
    p = start_runtime(folder, program, port)
    st = read(folder / "state.json") or {}
    st.setdefault("slots", {})
    st["runtime_pid"] = getattr(p, "pid", None)          # so one left over by a closed window is found, as run's is
    write(folder / "state.json", st)
    try:
        for slot, tag in take:
            say(f"Fetching {slot} ...")
            try:
                pull(tag, port)
            except Stop as e:
                say(f"  Not fetched: {e}")
                continue
            st = read(folder / "state.json") or {}
            st.setdefault("slots", {})
            (st.get("builds") or {}).pop(slot, None)
            write(folder / "state.json", st)
            say("  checking what arrived ...")
            code = step(folder, "weights", slot, "llm", {slot: tag}, port)
            rec = read(record_file(folder, slot, "llm", "weights")) or {}
            st = read(folder / "state.json") or {}
            st.setdefault("slots", {})
            if code != 0:
                say(f"  It is not used, and is deleted: {rec.get('why')}.")
                forget(tag, port)
                st["slots"].pop(slot, None)
                write(folder / "state.json", st)
                continue
            st["slots"][slot] = {"tag": tag}
            write(folder / "state.json", st)
            say(f"  {rec['weight_format']}, {rec['file_bytes'] / 1e9:.1f} GB, its digest is the one it is stored under.")
    finally:
        stop_process(p)
        st = read(folder / "state.json") or {}
        st.pop("runtime_pid", None)
        write(folder / "state.json", st)
    if not (read(folder / "state.json") or {}).get("slots"):
        raise Stop("No slot was fetched and passed its checks, so there is nothing to run. Run install again.")
    say("\nReady. Next: python scripts/test_machine.py run")
    return 0


# ── run ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def plan(folder: pathlib.Path, only: Optional[str] = None) -> List[Tuple[str, str, str]]:
    """Every (slot, kind, modality), in order: the slots fetched here, then the engines."""
    cp = producers()
    from agentic_core.ai.native import coverage
    keys = sorted((read(folder / "state.json") or {}).get("slots") or {}) + [e["key"] for e in coverage.ENGINE_ROWS]
    if only and only not in keys:
        raise Stop(f"{only} is not a slot fetched here or an engine.")
    return [(k, kind, mod) for k in keys if not only or k == only for kind, mod in cp.kinds_for(k)]


def done(folder: pathlib.Path, slot: str, kind: str, modality: str) -> bool:
    """Whether a step is finished: its record is whole, and of the build this folder's run is on (never the state's word)."""
    producers()
    from agentic_core.ai.native import coverage
    rec = read(record_file(folder, slot, modality, kind))
    build = (((read(folder / "state.json") or {}).get("builds") or {}).get(slot) or {}).get("build")
    return bool(build) and coverage.record_problem(rec) is None and not coverage.unfinished(rec) \
        and rec.get("runtime_digest") == build


def cmd_run(folder: pathlib.Path, only: Optional[str] = None, program: Optional[List[str]] = None, port: int = PORT,
            limits: Optional[Dict[str, float]] = None) -> int:
    st = read(folder / "state.json") or {}
    steps = plan(folder, only)
    todo = [s for s in steps if not done(folder, s[0], s[1], s[2])]
    if not todo:
        say("Every step is finished. Next: python scripts/test_machine.py pack")
        return 0
    say(f"{len(steps)} steps, {len(steps) - len(todo)} finished before. Stop at any time with Ctrl-C; run this again to go on.")
    p = start_runtime(folder, program, port)
    st["runtime_pid"] = p.pid
    write(folder / "state.json", st)
    tags = {k: v["tag"] for k, v in (st.get("slots") or {}).items()}
    began, unfinished = time.monotonic(), 0
    skip: Dict[Tuple[str, str], str] = {}
    try:
        for i, (slot, kind, mod) in enumerate(todo):
            n = steps.index((slot, kind, mod)) + 1
            if (slot, mod) in skip:                      # nothing is measured on a file that could not be read
                producers().not_finished(kind, slot, mod, folder, skip[(slot, mod)], 0)
                unfinished += 1
                continue
            say(f"\nStep {n} of {len(steps)}, {slot} ({mod.replace('_', ' ')}): {SAID[kind]}.")
            t0 = time.monotonic()
            code = step(folder, kind, slot, mod, tags, port, (limits or {}).get(kind))
            rec = read(record_file(folder, slot, mod, kind)) or {}
            took = minutes(time.monotonic() - t0)
            nxt = todo[i + 1] if i + 1 < len(todo) else None
            then = f" Next: {nxt[0]}, {SAID[nxt[1]]}." if nxt else ""
            if code == 0:
                say(f"  Finished in {took}.{then}")
                continue
            unfinished += 1
            say(f"  Not finished after {took}: {rec.get('why')}. It is written as that.{'' if code == 3 else then}")
            if code == 3:
                forget_run(folder, slot)
                say(f"\nThe model behind {slot} changed during the run, so its earlier results are set aside. Run this again: "
                    f"{slot} starts from its first step.")
                return 3
            if kind == "weights":
                skip[(slot, mod)] = f"the model file was not read ({str(rec.get('why'))[:200]}), so nothing was measured on it"
    except KeyboardInterrupt:
        say(f"\nStopped after {minutes(time.monotonic() - began)}. What was finished is kept. Run this again to go on.")
        return 130
    finally:
        stop_process(p)
        st = read(folder / "state.json") or {}
        st.pop("runtime_pid", None)
        write(folder / "state.json", st)
    say(f"\nThe run took {minutes(time.monotonic() - began)}. {len(todo) - unfinished} step(s) finished, {unfinished} written as "
        f"not finished (run this again to try those once more).\nNext: python scripts/test_machine.py pack")
    return 0


def forget_run(folder: pathlib.Path, slot: str) -> None:
    """A slot whose build changed: its records go to work/set-aside, and it is begun again."""
    aside = folder / "work" / "set-aside"
    aside.mkdir(parents=True, exist_ok=True)
    for f in (folder / "results" / "docs" / "model_coverage").glob(f"{slot.replace(':', '_')}__*.json"):
        os.replace(f, aside / f.name)
    st = read(folder / "state.json") or {}
    (st.get("builds") or {}).pop(slot, None)
    write(folder / "state.json", st)


# ── pack and remove ───────────────────────────────────────────────────────────────────────────────────────────────
def cmd_pack(folder: pathlib.Path) -> int:
    """The records and the lab's runs, checked again, in one zip laid out as the repository is."""
    cp = producers()
    from agentic_core.ai.native import coverage
    head = read(folder / MARKER) or {}
    base = folder / "results"
    files = sorted(p for p in (base / "docs").rglob("*.json") if p.is_file()) if (base / "docs").is_dir() else []
    if not files:
        raise Stop("There is no record to pack. Run the steps first.")
    names = [str(v.get("tag")) for v in ((read(folder / "state.json") or {}).get("slots") or {}).values()]
    listed, bad = [], []
    for f in files:
        rel = f.relative_to(base).as_posix()
        rec = read(f)
        if not re.match(r"^docs/(?:model_coverage|lab_runs)/[A-Za-z0-9_.-]+\.json$", rel) or f.is_symlink():
            bad.append(f"{rel}: not a record's place")
        elif not isinstance(rec, dict):
            bad.append(f"{rel}: not read")
        elif rel.startswith("docs/model_coverage/") and coverage.record_problem(rec):
            bad.append(f"{rel}: {coverage.record_problem(rec)}")
        elif cp.names_a_model(rec, names):
            bad.append(f"{rel}: it names a model or a home folder")
        listed.append((rel, f, hashlib.sha256(f.read_bytes()).hexdigest()))
    if bad:
        raise Stop("Nothing was packed:\n  - " + "\n  - ".join(bad))
    out = folder / f"{head['label']}-records.zip"
    tmp = out.with_name(out.name + ".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for rel, f, _ in listed:
            z.write(f, rel)
        z.writestr("SHA256SUMS.txt", "".join(f"{h}  {rel}\n" for rel, _, h in listed))
    os.replace(tmp, out)
    say(f"{len(listed)} file(s) are in {out.name}, in the folder around the clone. Give that one file to the coordinator, who "
        f"opens it at the top of a new branch, runs python scripts/model_coverage.py write, and reads every record before it "
        f"lands. Nothing was sent.\nWhen they have it: python scripts/test_machine.py remove --records-taken")
    return 0


def _delete(p: pathlib.Path) -> None:
    def again(fn: Callable[..., Any], path: str, _exc: Any) -> None:
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD | (stat.S_IEXEC if os.path.isdir(path) else 0))
        fn(path)
    if p.is_symlink() or p.is_file():
        p.unlink()
    elif p.is_dir():
        shutil.rmtree(p, onerror=again)                  # git's own files are read-only on Windows


BY_HAND = ("Still to do by hand: uninstall the model runtime, Python and Git if you put them on for this, and delete the account "
           "made for it. Tell the coordinator the date.")


def cmd_remove(folder: pathlib.Path, taken: bool, clone: pathlib.Path = ROOT) -> int:
    head = read(folder / MARKER) or {}
    if head.get("kind") != KIND or head.get("clone") != clone.name or clone.parent.resolve() != folder.resolve():
        raise Stop("This folder was not made by install, so nothing is deleted.")
    if (folder / "results" / "docs").is_dir() and not taken:
        raise Stop("There are records here. Pack them and give the zip to the coordinator first; then run remove "
                   "--records-taken. Nothing was deleted.")
    if answers(PORT):
        raise Stop("A local model runtime is still running. Stop it first. Nothing was deleted.")
    if os.name == "nt" and in_venv(folder):
        raise Stop("Run this with the machine's own Python, not the folder's.")
    os.chdir(folder.parent)                              # Windows does not delete the folder a program stands in
    left = []
    for p in [folder / n for n in OURS if n != MARKER] + [folder / f"{head.get('label')}-records.zip", clone, folder / MARKER]:
        try:
            _delete(p)
        except OSError as e:
            left.append(f"{p.name} ({e.__class__.__name__})")
    rest = sorted(p.name for p in folder.iterdir())
    if not rest:
        try:
            folder.rmdir()
        except OSError:                                  # Windows: the person's own window stands in it
            left.append(folder.name)
    if left and not any(p.is_symlink() or not p.is_dir() for p in folder.rglob("*")):
        say(f"Everything this made is deleted. The empty folder {folder.name} is still there, because a window is open in it: "
            f"close that window, then delete the folder. {BY_HAND}")
        return 0
    if left or rest:
        say(f"Not deleted: {', '.join(left or rest)}. Delete the folder by hand.")
        return 1
    say(f"Everything this made is deleted: the clone, the weights, the packages and the records. {BY_HAND}")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="test_machine.py", description="The test machine, in five commands.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="what this machine is; changes nothing")
    i = sub.add_parser("install", help="everything the run needs, inside this folder")
    i.add_argument("--slots", nargs="*", default=None, help="only these slots (lead_model_<n>)")
    r = sub.add_parser("run", help="every step, in order; run it again to go on")
    r.add_argument("--slot", default=None, help="only this slot or engine")
    sub.add_parser("pack", help="one zip of the records")
    sub.add_parser("stop", help="ends what a closed window left running; the others ask for it themselves")
    d = sub.add_parser("remove", help="deletes everything this made, and the clone")
    d.add_argument("--records-taken", action="store_true")
    a = ap.parse_args(argv)
    folder = ROOT.parent
    try:
        if a.cmd == "check":
            return cmd_check(folder)
        if a.cmd == "stop":
            try:
                if (read(folder / MARKER) or {}).get("kind") == KIND:
                    stop_left_over(folder)
            except ImportError:                          # no package was installed yet, so nothing was ever started
                pass
            return 0
        end_left_over(folder)
        if a.cmd == "install":
            return cmd_install(folder, a.slots)
        if a.cmd == "remove":
            return cmd_remove(folder, a.records_taken)
        if (read(folder / MARKER) or {}).get("kind") != KIND:
            raise Stop("Run install first: python scripts/test_machine.py install")
        if not in_venv(folder):
            return in_own_python(folder, list(sys.argv[1:] if argv is None else argv))
        if a.cmd == "pack":
            return cmd_pack(folder)
        _refuse(folder)
        return cmd_run(folder, a.slot)
    except KeyboardInterrupt:
        return 130
    except Stop as e:
        say(str(e))
        return 2


if __name__ == "__main__":
    sys.exit(main())
