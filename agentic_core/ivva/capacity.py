"""IVVA'S CAPACITY CHECK: THE CAPPED RUN, RE-MEASURED AS AN IVVA CHECK (G127, P18.17 clause 4; FU-2994, FU-3131).

    python -m agentic_core.ivva.capacity --out docs/capacity_<date>.json     # the Owner's (or a round's) direct run
    (or as the IVVA check "capacity": POST /api/v1/ivva/start {"kind": "check", "check": "capacity"}, then the worker)

It REUSES THE CAPPED-RUN INSTRUMENT (scripts/release_caps_measure.py, the one that wrote docs/release_caps_2026-12-22.json):
its route list (the light reads, GET /api/v1/plan and GET /api/v1/plan/followups), its five asks of each, its ramp of
callers at once (1, 2, 4, 8, 16) on the heaviest read, its memory and caps read from the control groups, and its
pacing read. What this module adds is the drill around it, which the 22 December run did by hand:
- THE CAPS HELD: a memory group of 1 GiB with no swap beyond it and a CPU group of 0.25 of one CPU (25,000 of every
  100,000 microseconds), the release machine's limits as docs/DEPLOYMENT.md states them (THE CAPPED RUN: the e2-micro's
  sustained share). Made by this run and removed after it. Where no control group can be made (not Linux, not root, no
  cgroup mount), NOTHING IS MEASURED and the check says so: a figure taken without the caps is never offered as one
  taken under them;
- A SERVER OF ITS OWN: the tree's own uvicorn on the loopback literal 127.0.0.1 at a free port, in a fresh temporary
  data root (the floor only: AI_DISABLE_LOCAL=1, sign-in off and every one of the Owner's switches off, whatever this
  process or a .env holds; nothing outward), started inside the
  groups and stopped at the end; the repository is read, never written; the data root is removed;
- THE FIRST READ, TOGETHER (FU-3131): before anything else asks it, four callers at once on the register's read and
  then on the plan's read of a server just started, each caller's seconds and /health's answers meanwhile: the slow
  first read reported as measured, never hidden behind the kept copy's figure;
- THE OWNER'S BOUND ON THE FIRST READ (FU-3434, 26 December 2026): read from the Owner's recorded word (owner_bound), never
  typed in this module, and judged by the slowest caller of the first read; with no recorded word nothing is judged met;
- ONE MADE-UP ENTITY GENERATED END TO END (G153, FU-3435): a fresh server in the same groups is asked to run an entity's
  journey, establish it and write its website, web app, phone app and repository, each step's seconds, the memory's peak and anything refused
  kept (generate_entity); then the four writes at once, to see what is refused. No model: the floor writes it;
- IVVA'S OWN JOBS MEASURED (G153; --jobs only, job_figures): each kind's real work, driven through the one queue in a child
  process inside the same groups and a temporary data root; its slowest run is what the kind's time limit is set from
  (agentic_core/ivva/job_limits.py);
- THE BOUNDS STATED, AND READ AGAINST THE FIGURES (FU-2994's ACCEPT: "the register's read on the release machine's share
  answers within a stated bound ... measured again by the capped run"): BOUNDS below. The verdict says which hold. It
  decides nothing: a row is closed by its landing, on a person's word.

THE FIGURES ARE THIS MACHINE'S, NEVER THE RELEASE MACHINE'S. Every record says `machine: THIS_MACHINE` and the release
machine's own run stays the Owner's (the production brief's part 7); label_problems() refuses a record that claims
otherwise, and the guard reads every record this module writes and every capacity record kept in docs/.

Run only by the Owner's command on a development machine (agentic_core/ivva/worker.py imports it; no module the server
reaches does): it starts a process and makes control groups, which a route never does.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple

from agentic_core.ivva import checks as C
from agentic_core.ivva import job_limits as JL

ROOT = C.ROOT
INSTRUMENT = "scripts/release_caps_measure.py"

#  the release machine's limits, as docs/DEPLOYMENT.md states them (THE CAPPED RUN, 2026-12-22)
CAP_MEMORY_BYTES = 1 << 30
CAP_CPU_QUOTA_US, CAP_CPU_PERIOD_US = 25000, 100000
CAPS_SAID = ("held to the release machine's limits as docs/DEPLOYMENT.md states them (THE CAPPED RUN): 1 GiB of memory "
             "with no swap beyond it, and 0.25 of one CPU (the e2-micro's sustained share), by the kernel's control "
             "groups; the caps in this record are read back from the groups, never typed")
THIS_MACHINE = ("this machine: the machine this run was on, never the release machine. The release machine may burst "
                "above its sustained share and this one may be shared with other work, so a time here is this "
                "machine's under the caps, not the release machine's measure; the release machine's own run stays "
                "the Owner's")
RELEASE_MACHINE = "not measured here: the release machine's own run is the Owner's (the production brief's part 7)"

REGISTER, PLAN = "/api/v1/plan/followups", "/api/v1/plan"
FIRST_READ_ROUTES = (REGISTER, PLAN)
FIRST_READ_CALLERS = 4
REQUEST_TIMEOUT_S = 120.0
BOOT_SECONDS = 240                       # the server answers /health within this, under the caps, or nothing is measured
DEADLINE_S = JL.seconds("ivva.check") - 60   # the whole run, inside ivva.check's own limit (job_limits.py)

#  THE STATED BOUNDS (FU-2994's ACCEPT asks "a stated bound" and names none; the release machine's caps imply none, Caddy
#  holding no response timeout). These are G127's own, read against this machine's figures: they do not judge the row,
#  whose bound is a person's: the Owner's recorded word (owner_bound); with none, nothing is judged met (ACCEPT_UNJUDGED)
BOUNDS: Dict[str, Dict[str, Any]] = {
    "kept_copy": {"seconds": 2.0, "says": "the register's read once computed (the kept copy) answers in a median of "
                                          "at most 2 s under the caps"},
    "together": {"callers": 16, "seconds": 10.0, "says": "up to 16 callers at once on the register's read: none refused "
                                                         "or failed, the slowest within 10 s"},
    "one_computation": {"factor": 2.0, "says": "four callers at once on a server just started share one computation: "
                                               "the slowest of the four within twice the fastest"},
    "four_within_twice_one": {"factor": 2.0, "says": "P18.17 clause 4: four callers at once on the first read of a "
                                                     "server just started answer within twice the time of one caller "
                                                     "alone on the first read of a server started again"},
    "first_read": {"seconds": REQUEST_TIMEOUT_S, "says": "the first read of a server just started answers every one of "
                                                         "four callers before the instrument's request timeout (120 s): "
                                                         "no caller gives up and leaves the worker busy (the 22 December "
                                                         "defect). Its tighter bound is FU-3131's"},
}


ACCEPT_UNJUDGED = ("every bound G127 stated held on this machine under the caps (the kept copy, 16 callers at once, the "
                   "first read's one computation, four callers within twice the time of one, and its answer before "
                   "the instrument's 120 s timeout). FU-2994's ACCEPT asks for \"a stated bound\" and names none, and "
                   "the release machine's caps imply none, so these bounds are G127's own and do not judge the row: "
                   "its ACCEPT is not judged met here. FU-2994 stays open with FU-3131 until a person states the "
                   "register read's bound (the first read's own time read against it), or the Owner rules as its ACCEPT names")


#  THE OWNER'S BOUND (FU-3434; the review of G147, 2026-12-26). The bound the first read is judged by is a person's, and it is
#  read from that person's recorded word, never typed here: the latest entry of the register's owner_words about P18.17
#  that states one. A record carries the word it was judged by; one taken before any word was recorded carries none and
#  judges nothing, as before
BOUND_ITEM = "P18.17"
BOUND_SAID = re.compile(r"\bset the bound at (\d+(?:\.\d+)?) seconds?\b", re.I)


def owner_bound(register: Optional[pathlib.Path] = None) -> Optional[Dict[str, Any]]:
    """The Owner's recorded bound on the register's first read {seconds, said, date, recorded_by}; None when no word
    states one, or the register cannot be read."""
    try:
        words = json.loads((register or ROOT / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8")).get("owner_words")
    except (OSError, ValueError, AttributeError):
        return None
    got = []
    for w in words if isinstance(words, list) else []:
        if not isinstance(w, dict) or w.get("item") != BOUND_ITEM or not str(w.get("date") or "").strip():
            continue
        m = BOUND_SAID.search(str(w.get("said") or ""))
        if m and float(m.group(1)) > 0:
            got.append({"seconds": float(m.group(1)), "said": w["said"], "date": str(w["date"]),
                        "recorded_by": w.get("recorded_by")})
    return max(enumerate(got), key=lambda e: (e[1]["date"], e[0]))[1] if got else None


def _load() -> Optional[List[float]]:
    """The machine's own load averages (1, 5, 15 minutes): what else it was doing, beside the figures. None where the
    system keeps none (Windows has no os.getloadavg at all) or will not say: never a zero, and said in the record."""
    try:
        return [round(x, 2) for x in os.getloadavg()]
    except (AttributeError, OSError):
        return None


def machine_load(before: Optional[List[float]], after: Optional[List[float]]) -> Dict[str, Any]:
    """The record's machine_load: the figures, or that they are not measurable on this system."""
    said = ("this machine's load averages (1, 5, 15 minutes) before and after the run; the run itself is in the second"
            if before is not None and after is not None else
            f"not measurable on this system ({sys.platform}): it gave no load averages, so what else this machine was doing "
            f"is not known; a missing figure is null, never a zero")
    return {"said": said, "cpus": os.cpu_count(), "before": before, "after": after}


def _instrument():
    """The capped-run instrument itself, through the one loader of a script by path (api/registers._script, W1251)."""
    from agentic_core.api import registers as _reg
    try:
        return _reg._script("release_caps_measure")
    except _reg.NotHeld as e:
        raise C.NotRun(f"{e}, so the check did not run")


# ── the caps ─────────────────────────────────────────────────────────────────────────────────────────────────────
def _write(path: pathlib.Path, value: str) -> None:
    path.write_text(value, encoding="ascii")


def hold_groups(base: str = "/sys/fs/cgroup") -> Tuple[str, str, Callable[[], None]]:
    """Make the memory group and the CPU group holding the release machine's caps: (memory dir, cpu dir, remove). Raises
    NotRun, saying why, where none can be made."""
    b = pathlib.Path(base)
    name = "ivva-capacity-" + uuid.uuid4().hex[:8]
    made: List[pathlib.Path] = []

    def remove() -> None:
        for d in reversed(made):
            try:
                d.rmdir()
            except OSError:
                pass
    try:
        if not sys.platform.startswith("linux"):
            raise OSError("not Linux")
        if (b / "cgroup.controllers").is_file():                      # v2: one group holds both
            g = b / name
            g.mkdir()
            made.append(g)
            _write(g / "memory.max", str(CAP_MEMORY_BYTES))
            if (g / "memory.swap.max").exists():
                _write(g / "memory.swap.max", "0")
            _write(g / "cpu.max", f"{CAP_CPU_QUOTA_US} {CAP_CPU_PERIOD_US}")
            return str(g), str(g), remove
        mem, cpu = b / "memory" / name, b / "cpu" / name                # v1: one group each
        mem.mkdir()
        made.append(mem)
        cpu.mkdir()
        made.append(cpu)
        _write(mem / "memory.limit_in_bytes", str(CAP_MEMORY_BYTES))
        if (mem / "memory.memsw.limit_in_bytes").exists():
            _write(mem / "memory.memsw.limit_in_bytes", str(CAP_MEMORY_BYTES))
        _write(cpu / "cpu.cfs_period_us", str(CAP_CPU_PERIOD_US))
        _write(cpu / "cpu.cfs_quota_us", str(CAP_CPU_QUOTA_US))
        return str(mem), str(cpu), remove
    except OSError as e:
        remove()
        raise C.NotRun(f"no control group could be made on this machine ({type(e).__name__}: {str(e)[:80]}), so the "
                       f"release machine's caps could not be held and nothing was measured: a figure taken without "
                       f"them is never offered as one taken under them")


def caps_held(caps: Dict[str, Any]) -> bool:
    """The caps read back from the groups are the release machine's: 1 GiB, a quarter of one CPU."""
    mem = caps.get("memory_limit_mib")
    cpu = caps.get("cpu_share")
    return isinstance(mem, (int, float)) and abs(mem - CAP_MEMORY_BYTES / 1048576) < 1 and \
        isinstance(cpu, (int, float)) and abs(cpu - CAP_CPU_QUOTA_US / CAP_CPU_PERIOD_US) < 1e-6


# ── the server of its own ────────────────────────────────────────────────────────────────────────────────────────
def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def server_env(data: pathlib.Path) -> Dict[str, str]:
    """The server's environment: this one's, with a fresh data root, the floor only, and nothing of an IVVA run's or a
    token's carried in. Every one of the Owner's switches (sandbox/contain.SWITCHES: the outside-model switch, real
    money, sign-in, every outward lane) is set off here, so neither the Owner's shell nor a .env (load_dotenv never
    overrides a value already set) turns the measured server outward."""
    env = {k: v for k, v in os.environ.items()
           if k not in ("WORKSTATION_IVVA_RUN", "RELEASE_CAPS_TOKEN") and not k.startswith("PYTEST")}
    for k in ("DATA_DIR", "WORKSTATION_DATA_DIR"):
        env[k] = str(data)
    env.update(WORKSTATION_UEG_PATH=str(data / "ueg.json"), LISTINGS_DIR=str(data / "l"),
               PROJECTS_DIR=str(data / "pj"), AI_DISABLE_LOCAL="1", PYTHONDONTWRITEBYTECODE="1")
    from agentic_core.sandbox import contain as _contain
    for k in _contain.SWITCHES:
        env[k] = "false"
    return env


def _into(mem_dir: str, cpu_dir: str) -> Callable[[], None]:
    procs = [pathlib.Path(mem_dir) / "cgroup.procs"] + ([pathlib.Path(cpu_dir) / "cgroup.procs"]
                                                        if cpu_dir != mem_dir else [])

    def into_groups() -> None:                                         # in the child, before what it runs starts
        for p in procs:
            p.write_text(str(os.getpid()), encoding="ascii")
    return into_groups


def start_server(data: pathlib.Path, mem_dir: str, cpu_dir: str, port: int) -> subprocess.Popen:
    return subprocess.Popen([sys.executable, "-m", "uvicorn", "agentic_core.app_mvp:app", "--host", "127.0.0.1",
                             "--port", str(port), "--log-level", "warning"], cwd=str(ROOT), env=server_env(data),
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, preexec_fn=_into(mem_dir, cpu_dir))


def _stop(proc: subprocess.Popen) -> None:
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=30)


def _answering(proc: subprocess.Popen, get) -> float:
    """Seconds until the server just started answers /health, under the caps; NotRun past BOOT_SECONDS."""
    boot = time.monotonic()
    while True:
        status, _s = get("/health")
        if isinstance(status, int) and 200 <= status < 300:
            return round(time.monotonic() - boot, 3)
        if proc.poll() is not None or time.monotonic() - boot > BOOT_SECONDS:
            raise C.NotRun(f"the server did not answer /health within {BOOT_SECONDS} s under the caps "
                           f"({'it exited ' + str(proc.returncode) if proc.poll() is not None else 'still starting'})"
                           f", so nothing was measured")
        time.sleep(1.0)


def first_read_together(get, route: str, callers: int = FIRST_READ_CALLERS) -> Dict[str, Any]:
    """FU-3131: `callers` at once on a read no one has asked yet, and /health asked meanwhile."""
    done = threading.Event()
    health: List[Tuple[Optional[int], float]] = []

    def meanwhile() -> None:
        while not done.is_set():
            health.append(get("/health"))
            done.wait(0.5)
    t = threading.Thread(target=meanwhile, daemon=True)
    t.start()
    with concurrent.futures.ThreadPoolExecutor(max_workers=callers) as pool:
        got = list(pool.map(lambda _i: get(route), range(callers)))
    done.set()
    t.join(timeout=REQUEST_TIMEOUT_S)
    ok = [s for s, _t in health if isinstance(s, int) and 200 <= s < 300]
    hs = sorted(round(s, 4) for _st, s in health) or [None]
    return {"route": route, "callers": callers, "statuses": [s for s, _t in got],
            "seconds": [round(s, 4) for _s, s in got],
            "health_meanwhile": {"asked": len(health), "answered": len(ok), "seconds_max": hs[-1],
                                 "seconds_median": hs[len(hs) // 2]}}


# ── one entity generated end to end (G153, FU-3435) ─────────────────────────────────────────────────────────────────
MADE_UP = {"name": "Made Up Bakery", "problem": "Families in our made-up town cannot get fresh bread before work. A small made-up "
           "bakery sells them sourdough bread and cakes, ordered the day before. It follows food hygiene regulation.",
           "domain": "enterprise", "ship_output": False}
#  G153 review - the journey writes the entity's stages (concept to commercialisation); the drill hands it an idea, no text
JOURNEY = {k: MADE_UP[k] for k in ("problem", "domain")}
#  the field of the entity's establishment -> where the journey's answer holds that stage's text, as its page carries them
CARRIED = {"concept": ("phase_1_conceptualisation", "concept"), "research": ("stage_3_innovate_research",),
           "design": ("phase_2_design_development",), "operations": ("stage_7_operational_intelligence",),
           "commercialisation": ("phase_3_commercialisation",)}
ARCHETYPE = {"archetype": "catalogue_orders"}       # confirmed by the made-up entity's owner, as its app's page asks
WRITES = ("website", "webapp", "mobile", "repo")
MODEL_WOULD = ("with a model, the journey's stages and the website's words are asked of it, one answer after another, each "
               "allowed up to 180 s by the platform: the seconds would be minutes, and a model on this machine needs memory "
               "of its own beyond these caps. Neither is in this figure")
STEP_TIMEOUT_S = 600.0                   # a step past this is kept as not finished, never as a time


def _poster(base: str) -> Callable[..., Tuple[Optional[int], float, Any]]:
    """One POST to this run's own loopback server, by the tester sandbox's loopback-only transport."""
    from agentic_core.api import registers as _reg
    send = _reg._script("tester_sandbox").http_transport(timeout=STEP_TIMEOUT_S, cap=8 * 1024 * 1024)

    def post(path: str, body: Any = None) -> Tuple[Optional[int], float, Any]:
        t0 = time.monotonic()
        try:
            status, _h, raw = send("POST", base + path, {"Content-Type": "application/json"},
                                   json.dumps(body or {}).encode("utf-8"))
        except Exception as e:                                  # noqa: BLE001 - no answer: kept as one, said
            return None, time.monotonic() - t0, f"no answer ({type(e).__name__})"
        took = time.monotonic() - t0
        try:
            return status, took, json.loads(raw.decode("utf-8"))
        except ValueError:
            return status, took, None
    return post


def _text(body: Any, path: Tuple[str, ...]) -> str:
    for k in path:
        body = body.get(k) if isinstance(body, dict) else None
    return body if isinstance(body, str) and body.strip() else ""


def generate_entity(post, get, stats) -> Dict[str, Any]:
    """One made-up entity's journey run (its stages written), the entity established from it, its app's archetype confirmed, and its website, web app, phone app and repository written, one after another, /health
    asked meanwhile; then the four writes at once. FINISHED only when every step answered 2xx."""
    done = threading.Event()
    seen: Dict[str, List[Any]] = {"memory": [], "health": []}

    def meanwhile() -> None:
        while not done.is_set():
            m = stats()
            if isinstance(m, (int, float)):
                seen["memory"].append(float(m))
            seen["health"].append(get("/health"))
            done.wait(0.5)
    t = threading.Thread(target=meanwhile, daemon=True)
    t.start()

    def ok(status: Any) -> bool:
        return isinstance(status, int) and 200 <= status < 300

    def row(step: str, status: Any, took: float, body: Any) -> Dict[str, Any]:
        return {"step": step, "status": status, "seconds": round(took, 3),
                **({} if ok(status) else {"refused": json.dumps(body, ensure_ascii=False)[:300]})}
    steps, together, vid = [], [], None
    try:
        status, took, body = post("/api/v1/genesis/journey", JOURNEY)
        steps.append(row("journey", status, took, body))
        if ok(status) and isinstance(body, dict):
            stages = {k: _text(body, at) for k, at in CARRIED.items()}
            missing = sorted(k for k, v in stages.items() if not v)
            if missing:
                steps[-1].update(status=None, refused=f"answered with no text for: {', '.join(missing)}")
            else:
                status, took, body = post("/api/v1/genesis/establish", {**MADE_UP, **stages, "floor_served_confirmed": True,
                                          "journey_id": body.get("journey_id") or "",
                                          "ai_provenance": body.get("ai_provenance") or {}})
                steps.append(row("establish", status, took, body))
                vid = body.get("vsb_id") if ok(status) and isinstance(body, dict) else None
        if vid:
            steps.append(row("app-archetype", *post(f"/api/v1/vsb/{vid}/app-archetype", ARCHETYPE)))
        for w in WRITES if vid else ():
            got = post(f"/api/v1/vsb/{vid}/{w}")
            steps.append(row(w, *got))
            kit = (((got[2] or {}).get("manifest") or got[2] or {}) if isinstance(got[2], dict) else {}).get("kit")
            if w in ("webapp", "mobile") and ok(got[0]):
                steps[-1]["kit"] = kit.get("kit") if isinstance(kit, dict) else kit
                if not steps[-1]["kit"]:
                    steps[-1].update(status=None, refused="written without its archetype's kit")
        if vid:
            with concurrent.futures.ThreadPoolExecutor(max_workers=len(WRITES)) as pool:
                got = list(pool.map(lambda w: post(f"/api/v1/vsb/{vid}/{w}"), WRITES))
            together = [row(w, *g) for w, g in zip(WRITES, got)]
    finally:
        done.set()
        t.join(timeout=REQUEST_TIMEOUT_S)
    answered = [s for st, s in seen["health"] if ok(st)]
    return {"entity": "one made-up entity in this run's own temporary data root, removed with it", "vsb_id": vid,
            "model": "none: the native floor wrote it (AI_DISABLE_LOCAL=1)", "model_said": MODEL_WOULD, "steps": steps,
            "finished": len(steps) == 3 + len(WRITES) and all(ok(s["status"]) for s in steps),
            "seconds": round(sum(s["seconds"] for s in steps), 3),
            "writes_at_once": together,
            "refused": [f"{s['step']}{where}: {s['status']} {s['refused']}" for where, rows in
                        (("", steps), (" (four at once)", together)) for s in rows if not ok(s["status"])],
            "memory_seen_mib": max(seen["memory"]) if seen["memory"] else None,
            "health_meanwhile": {"asked": len(seen["health"]), "answered": len(answered),
                                 "seconds_max": round(max(answered), 4) if answered else None}}


def generation_findings(gen: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """An entity that could not be generated end to end under the caps is one finding."""
    if not gen or gen.get("finished") is True:
        return []
    return [{"title": "capacity under the release machine's caps, on this machine: a made-up entity was not generated "
                      "end to end", "detail": ("; ".join(gen.get("refused") or []) or "no step answered")[:600]
             + " (this machine, never the release machine)"}]


# ── IVVA's own jobs, measured (G153, FU-3435) ──────────────────────────────────────────────────────────────────────
#  the states of a run whose work was done; any other sets no limit. NOTHING_YET (batch P landing): a check that ran whole
#  and refused because there is nothing of its kind to read yet (G120's: no passing calibration is recorded); its time is
#  that refusal's, and it is measured again once there is one
NOTHING_YET = "examined nothing"
WORKED = ("ran", "prepared", "ingested", "done", NOTHING_YET)
JOB_TIMEOUT_S = 1800.0                   # a job's work past this is kept as not finished
REVERIFY_COPY = "the read-only copy a re-verification makes"


def job_works(vsb_id: Optional[str]) -> List[Tuple[str, str]]:
    """(kind, work) for every IVVA job kind: each whole-repository check but this one (its figure is this run's own time),
    one slice's check, the copy a re-verification adds, a request with the largest packet, an ingest, each check of the
    generated entity, the cadence."""
    from agentic_core.ivva import entity_ivva as E
    out = [("ivva.check", c) for c in C.CHECKS if c != "capacity"] + [("ivva.check", REVERIFY_COPY)]
    out += [("ivva.request", "a packet of the most files a request may carry"), ("ivva.ingest", "one sealed record")]
    out += [("ivva.entity_check", c) for c in E.ENTITY_CHECKS] if vsb_id else []
    return out + [("ivva.cadence", "every registered check filed")]


def _start_work(kind: str, work: str, vsb_id: Optional[str]) -> None:
    """Queue one job of the kind as its own start does, in this child's temporary stores."""
    import hashlib
    from agentic_core.auth import entity_service as es
    from agentic_core.ivva import agency as A
    from agentic_core.ivva import entity_ivva as E
    from agentic_core.ivva import requests as R
    from agentic_core.ivva import triggers as T
    from agentic_core.ivva import worker as W
    from agentic_core.organism import jobs
    if es.live(es.PLATFORM, es.IVVA_KIND) is None:
        acct, why = es.make(es.PLATFORM, es.IVVA_KIND)
        if acct is None:
            raise RuntimeError(str(why))
    head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    if kind == "ivva.check":
        body: Dict[str, Any] = {"kind": "check", "check": work}
        if C.CHECKS[work].get("slice"):
            body["slice"] = json.loads((ROOT / "docs" / "AUDIT_SLICES.json").read_text(encoding="utf-8"))["slices"][0]["id"]
        A.start(None, body)
    elif kind == "ivva.request":
        files = sorted((ROOT / "agentic_core").rglob("*.py"), key=lambda p: -p.stat().st_size)
        packet = [f for f in (p.relative_to(ROOT).as_posix() for p in files) if not R.packet_problems([f])]
        A.start(None, {"kind": "request", "request": {"kind": "assess", "commit": head, "slices": ["ivva"],
                                                      "packet": packet[:R.PACKET_CAP]}})
    elif kind == "ivva.ingest":
        #  a guard's record: since G120 a reproduction's or a calibration's is taken only as the evidence index would take
        #  it, pointing at a real record, and none is made up here
        raw = json.dumps({"record_kind": "guard", "class": "E2", "commit": head,
                          "made_up": "x" * 200000}).encode("utf-8")
        digest = hashlib.sha256(raw).hexdigest()
        W.returns_dir().mkdir(parents=True, exist_ok=True)
        (W.returns_dir() / f"{digest}.json").write_bytes(raw)
        A.start(None, {"kind": "ingest", "digest": digest})
    elif kind == "ivva.entity_check":
        if es.live(vsb_id, es.IVVA_KIND) is None:
            acct, why = es.make(vsb_id, es.IVVA_KIND, "a made-up owner")
            if acct is None:
                raise RuntimeError(str(why))
        E.start(str(vsb_id), None, {"check": work})
    else:
        T._switch = lambda name: True            # this child's own process and temporary stores only: no switch is set
        jobs.enqueue("ivva.cadence")


def drive_job(kind: str, work: str, vsb_id: Optional[str] = None) -> Dict[str, Any]:
    """One job of the kind claimed from the queue and run by its own runner, its own limit lifted to JOB_TIMEOUT_S so that
    what is measured is the work and not the limit: {seconds, state, said}. Called only in a child (main --drive)."""
    import asyncio
    from agentic_core.ivva import agency as A
    from agentic_core.ivva import worker as W                         # registers the runners
    from agentic_core.organism import jobs
    if work == REVERIFY_COPY:
        head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        t0 = time.monotonic()
        with W.pinned(head):
            pass
        return {"seconds": round(time.monotonic() - t0, 3), "state": "ran", "said": "made and removed"}
    #  in this child's own process only, before the job is queued: its lease is as long as its limit
    lifted = jobs.JOB_KINDS[kind]["limits"] = {**jobs.JOB_KINDS[kind]["limits"], "seconds": int(JOB_TIMEOUT_S)}
    _start_work(kind, work, vsb_id)
    j = jobs.claim((kind,), switch_on=lambda s: True)
    if j is None:
        return {"seconds": None, "state": "not claimed", "said": str([x.get("reason") for x in
                                                                       jobs.fold(jobs.read_rows()).values()])[:300]}
    if j["limits"]["seconds"] != lifted["seconds"]:
        raise RuntimeError("the job kept its own limit, so its work would not be what was measured")
    t0 = time.monotonic()
    out = asyncio.run(jobs.run(j)) or {}
    took = round(time.monotonic() - t0, 3)
    run = A.run_of((j.get("payload") or {}).get("run")) or {}
    end = jobs.fold(jobs.read_rows())[j["id"]]
    state = run.get("state") or end.get("state")
    said = str(run.get("said") or end.get("reason") or out.get("result") or "")
    if state == "not run" and "REFUSING: " + NOTHING_YET in said:
        state = NOTHING_YET
    return {"seconds": took, "state": state, "job": end.get("state"), "said": said[:200]}


def _reset_peak(mem_dir: str) -> bool:
    """The group's memory peak set back to what it holds now (cgroup v1), so a part's own peak is read; False where the
    kernel does not let it be (then the peak is the whole run's, said)."""
    try:
        _write(pathlib.Path(mem_dir) / "memory.max_usage_in_bytes", "0")
        return True
    except OSError:
        return False


def job_figures(data: pathlib.Path, vsb_id: Optional[str], mem_dir: str, cpu_dir: str, rcm: Any,
                say: Callable[[str], None] = lambda s: None) -> List[Dict[str, Any]]:
    """Each work of job_works() in a child of its own inside the groups, against the run's temporary data root and copies
    of the register it may file into: its seconds, its peak memory, whether it finished."""
    rows = data / "rows"
    (rows / "docs").mkdir(parents=True)
    for f in ("FOLLOWUPS.json", "FABLE_DELIVERY_PROMPT.md", "WORKSTATION_IDBO_LIVING_PLAN.md"):
        shutil.copyfile(ROOT / "docs" / f, rows / "docs" / f)
    out = []
    for kind, work in job_works(vsb_id):
        _reset_peak(mem_dir)
        before = rcm.cgroup_caps(mem_dir, cpu_dir).get("oom_kills") or 0
        #  a development worker, for this child alone: the entity's repository tests run in the box there, nowhere else
        env = {**server_env(data), "WORKSTATION_FOLLOWUPS_ROOT": str(rows), "WS_LOOP_WORKER": "on"}
        try:
            got = subprocess.run([sys.executable, "-m", __spec__.name, "--drive", kind, work,
                                  str(vsb_id or "")], cwd=str(ROOT), env=env, capture_output=True, text=True,
                                 timeout=JOB_TIMEOUT_S + 300, preexec_fn=_into(mem_dir, cpu_dir))
            line = next((x for x in reversed(got.stdout.splitlines()) if x.startswith('{"drive"')), None)
            one = json.loads(line)["drive"] if line else {
                "seconds": None, "state": "not finished", "said": f"the child exited {got.returncode}: "
                                                                  f"{got.stderr.strip()[-160:]}"}
        except subprocess.TimeoutExpired:
            one = {"seconds": None, "state": "not finished", "said": f"not finished in {JOB_TIMEOUT_S:g} seconds"}
        caps = rcm.cgroup_caps(mem_dir, cpu_dir)
        out.append({"kind": kind, "work": work, **one, "memory_peak_mib": caps.get("memory_peak_whole_run_mib"),
                    "oom_kills": (caps.get("oom_kills") or 0) - before})
        say(json.dumps(out[-1]))
    return out


def slowest_of(rec: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """kind -> {seconds, of}: what each kind's limit is set from, read from a record's own figures. A check may be a
    re-verification, so its slowest is the slowest check with the copy added, or this capacity run whole. A kind with a
    work that did not finish has no figure: a limit is never set from it."""
    out: Dict[str, Dict[str, Any]] = {}
    rows = rec.get("jobs") or []
    for kind in sorted({r["kind"] for r in rows}):
        mine = [r for r in rows if r["kind"] == kind]
        if any(not isinstance(r.get("seconds"), (int, float)) or r.get("state") not in WORKED for r in mine):
            continue
        copy = next((r["seconds"] for r in mine if r["work"] == REVERIFY_COPY), 0.0)
        top = max((r for r in mine if r["work"] != REVERIFY_COPY), key=lambda r: r["seconds"])
        out[kind] = {"seconds": round(top["seconds"] + copy, 1),
                     "of": top["work"] + (f", with {REVERIFY_COPY}" if copy else "")}
    whole = rec.get("whole_run_seconds")
    if "ivva.check" in out and isinstance(whole, (int, float)) and whole > out["ivva.check"]["seconds"]:
        out["ivva.check"] = {"seconds": round(whole, 1), "of": "capacity (this run itself)"}
    return out


# ── the verdict ──────────────────────────────────────────────────────────────────────────────────────────────────
def verdict(rec: Dict[str, Any]) -> Dict[str, Any]:
    """Each stated bound read against the record's figures: held, not held (with the figure), or not measured."""
    out: Dict[str, Any] = {}
    reg = next((r for r in rec.get("routes") or [] if r.get("route") == REGISTER), None)
    if reg and reg.get("answered") == len(reg.get("statuses") or []) and reg.get("answered"):
        out["kept_copy"] = {"held": reg["seconds_median"] <= BOUNDS["kept_copy"]["seconds"],
                            "figure": reg["seconds_median"]}
    else:
        out["kept_copy"] = {"held": None, "figure": None, "said": "the register's read did not answer every ask"}
    ref = rec.get("refusal") or {}
    steps = [s for s in ref.get("callers_tried") or [] if s.get("callers", 0) <= BOUNDS["together"]["callers"]]
    if ref.get("route") == REGISTER and steps and steps[-1].get("callers") == BOUNDS["together"]["callers"]:
        worst = max(s["seconds_max"] for s in steps)
        out["together"] = {"held": ref.get("refused_at") is None and worst <= BOUNDS["together"]["seconds"],
                           "figure": worst, "refused_at": ref.get("refused_at")}
    else:
        out["together"] = {"held": False if ref.get("refused_at") else None, "figure": None,
                           "refused_at": ref.get("refused_at"),
                           "said": "the ramp did not reach 16 callers on the register's read"}
    first = next((f for f in rec.get("first_read_together") or [] if f.get("route") == REGISTER), None)
    if first and first.get("seconds"):
        ok = all(isinstance(s, int) and 200 <= s < 300 for s in first["statuses"])
        lo, hi = min(first["seconds"]), max(first["seconds"])
        out["one_computation"] = {"held": ok and hi <= BOUNDS["one_computation"]["factor"] * max(lo, 0.001),
                                  "figure": [lo, hi]}
        out["first_read"] = {"held": ok and hi < BOUNDS["first_read"]["seconds"], "figure": hi,
                             "fu3131": "open: its tighter bound is FU-3131's; this figure is reported, not hidden"}
        one = next((f for f in rec.get("first_read_alone") or [] if f.get("route") == REGISTER), None)
        if one and one.get("seconds") and all(isinstance(s, int) and 200 <= s < 300 for s in one["statuses"]):
            out["four_within_twice_one"] = {"held": ok and hi <= BOUNDS["four_within_twice_one"]["factor"] *
                                            one["seconds"][0], "figure": {"four": hi, "one": one["seconds"][0]}}
        else:
            out["four_within_twice_one"] = {"held": None, "figure": None, "said": "one caller alone not measured"}
    else:
        out["one_computation"] = out["first_read"] = out["four_within_twice_one"] = {
            "held": None, "figure": None, "said": "not measured"}
    word = rec.get("owner_bound")
    if isinstance(word, dict):
        return _judged(rec, out, word)
    held = all(v.get("held") is True for v in out.values())
    out["fu2994_accept"] = {
        #  never True with no person's word recorded: the bounds are G127's own, not the row's (ACCEPT_UNJUDGED); False where one of them did not hold
        "met": None if held else False, "bounds_held": held,
        "says": (ACCEPT_UNJUDGED if held else
                 "FU-2994's ACCEPT is not met by this run: " + ", ".join(k for k, v in out.items() if v.get("held")
                                                                        is not True) + " did not hold or was not "
                 "measured; the row stays open"),
        "decides": "nothing: IVVA records the figures; a person closes a row at its landing"}
    return out


def _judged(rec: Dict[str, Any], out: Dict[str, Any], word: Dict[str, Any]) -> Dict[str, Any]:
    """The verdict of a record that carries the Owner's bound: every caller of the register's first read, the four
    together and the one alone, answered within it. An unanswered or unmeasured read never meets it."""
    asked = [f for key in ("first_read_together", "first_read_alone") for f in rec.get(key) or []
             if f.get("route") == REGISTER and f.get("seconds")]
    ok = len(asked) == 2 and all(isinstance(s, int) and 200 <= s < 300 for f in asked for s in f["statuses"])
    worst = max((s for f in asked for s in f["seconds"]), default=None)
    out["owner_first_read"] = {"held": None if len(asked) != 2 else ok and worst <= word["seconds"], "figure": worst,
                               "seconds": word["seconds"], "said": word["said"], "date": word["date"]}
    if "fu3131" in out["first_read"]:
        out["first_read"]["fu3131"] = "judged by the Owner's bound: owner_first_read"
    held = all(v.get("held") is True for v in out.values())
    out["fu2994_accept"] = {
        "met": held, "bounds_held": held,
        "says": (f"the register's first read answered every caller within the Owner's bound of {word['seconds']:g} s "
                 f"({word['date']}), and every other stated bound held, on this machine under the caps"
                 if held else "FU-2994's ACCEPT is not met by this run: " +
                 ", ".join(k for k, v in out.items() if v.get("held") is not True) +
                 " did not hold or was not measured; the row stays open"),
        "decides": "nothing: IVVA records the figures; a person closes a row at its landing"}
    return out


def label_problems(rec: Dict[str, Any]) -> List[str]:
    """A capacity record claims no figure as the release machine's: its machine is THIS machine, said as never the
    release machine, and the release machine is said not measured."""
    out = []
    m = str(rec.get("machine") or "")
    if not m.startswith("this machine") or "never the release machine" not in m:
        out.append("a capacity record names its machine as this machine, never the release machine")
    if rec.get("release_machine") != RELEASE_MACHINE:
        out.append("a capacity record says the release machine was not measured: its run is the Owner's")
    for k in ("measured_on_release_machine", "release_machine_figures"):
        if k in rec:
            out.append(f"a capacity record carries {k}: no figure here is the release machine's")
    return out


def findings_of(v: Dict[str, Any]) -> List[Dict[str, Any]]:
    """A stated bound measured and not held is one finding. FU-3131's first read inside the timeout is reported in the
    record, not filed again (its row is open)."""
    out = []
    if v.get("owner_first_read", {}).get("held") is False:
        w = v["owner_first_read"]
        out.append({"title": "capacity under the release machine's caps, on this machine: the Owner's bound on the "
                             "register's first read did not hold",
                    "detail": f"the bound is {w['seconds']:g} s (the Owner, {w['date']}); measured {w['figure']} (this "
                              f"machine, never the release machine)"})
    for k in ("kept_copy", "together", "one_computation", "four_within_twice_one", "first_read"):
        if v.get(k, {}).get("held") is False:
            out.append({"title": f"capacity under the release machine's caps, on this machine: the bound "
                                 f"'{k}' did not hold", "detail": f"{BOUNDS[k]['says']}; measured {v[k].get('figure')} "
                                                                 f"(this machine, never the release machine)"})
    return out


# ── one run ──────────────────────────────────────────────────────────────────────────────────────────────────────
def measure(today: Optional[str] = None, commit: Optional[str] = None, jobs: bool = False,
            say: Callable[[str], None] = lambda s: None) -> Dict[str, Any]:
    """One capped run: the caps held, a server of its own, the first reads together, the instrument's run, the verdict.
    Raises NotRun, saying why, when the caps cannot be held or the server does not answer."""
    rcm = _instrument()
    rcm.REQUEST_TIMEOUT[0] = REQUEST_TIMEOUT_S
    started, load = time.monotonic(), _load()
    mem_dir, cpu_dir, remove = hold_groups()
    data = pathlib.Path(tempfile.mkdtemp(prefix="ivva-capacity-"))
    proc, job_rows, whole = None, None, None
    try:
        caps = rcm.cgroup_caps(mem_dir, cpu_dir)
        if not caps_held(caps):
            raise C.NotRun(f"the groups did not hold the release machine's caps (read back: memory "
                           f"{caps.get('memory_limit_mib')} MiB, CPU {caps.get('cpu_share')}), so nothing was measured")
        port = _free_port()
        base = f"http://127.0.0.1:{port}"
        get = rcm._http_get(base)
        proc = start_server(data, mem_dir, cpu_dir, port)
        boot_s = _answering(proc, get)
        first = [first_read_together(get, r) for r in FIRST_READ_ROUTES]
        pacing = rcm.pacing_between(rcm._http_pacing(base))
        rec = rcm.measure(get, rcm._cgroup_stats(mem_dir), pacing, today=today)
        #  P18.17 clause 4 ("four callers within twice the time of one"): the server started again in the same groups,
        #  and ONE caller alone on each first read, so the four together are read against one alone, both cold
        _stop(proc)
        proc = start_server(data, mem_dir, cpu_dir, port)
        _answering(proc, get)
        alone = [first_read_together(get, r, callers=1) for r in FIRST_READ_ROUTES]
        #  G153 (FU-3435) - one made-up entity generated end to end on a server just started in the same groups
        _stop(proc)
        proc = start_server(data, mem_dir, cpu_dir, port)
        _answering(proc, get)
        reads = rcm.cgroup_caps(mem_dir, cpu_dir)
        apart = _reset_peak(mem_dir)
        gen = generate_entity(_poster(base), get, rcm._cgroup_stats(mem_dir))
        caps = rcm.cgroup_caps(mem_dir, cpu_dir)
        gen["memory_peak_mib"] = caps.get("memory_peak_whole_run_mib")
        gen["memory_peak_said"] = ("the generation's own, the server's start left out" if apart else
                                   "the whole run's: this kernel does not let the peak be read apart")
        gen["oom_kills"] = caps.get("oom_kills")
        if apart and isinstance(reads.get("memory_peak_whole_run_mib"), (int, float)):
            caps["memory_peak_whole_run_mib"] = max(reads["memory_peak_whole_run_mib"],
                                                    caps.get("memory_peak_whole_run_mib") or 0)
        _stop(proc)
        whole = round(time.monotonic() - started, 3)
        if jobs:
            job_rows = job_figures(data, gen.get("vsb_id"), mem_dir, cpu_dir, rcm, say)
    finally:
        if proc is not None:
            _stop(proc)
        remove()
        shutil.rmtree(data, ignore_errors=True)
    rec.update({"what": "the platform's read routes under the release machine's caps, re-measured as IVVA's capacity "
                        "check (G127, the capped-run instrument reused); nothing was changed",
                "machine": THIS_MACHINE, "release_machine": RELEASE_MACHINE, "held_said": CAPS_SAID, "caps": caps,
                "commit": commit, "boot_seconds": boot_s, "first_read_together": first,
                "first_read_alone": alone, "generation": gen,
                "request_timeout_s": REQUEST_TIMEOUT_S, "bounds": {k: v["says"] for k, v in BOUNDS.items()},
                "whole_run_seconds": whole, "signed_in": False,
                "machine_load": machine_load(load, _load())})
    if job_rows is not None:
        rec["jobs"] = job_rows
        rec["jobs_said"] = ("each IVVA job kind's own work, one at a time, in a child inside the same groups: the seconds of "
                            "the job, not of the child's start. What a check found here is the drill's, not the "
                            "tree's: it reads and files into a copy holding only the register and the two plans, so one "
                            "that finds rows there also times the filing, up to a run's cap. agentic_core/ivva/job_limits.py sets each kind's limit "
                            "from the slowest")
        rec["job_limits_from"] = slowest_of(rec)
    word = owner_bound()
    if word is not None:
        rec["owner_bound"] = word
    if rec["whole_run_seconds"] > DEADLINE_S:
        rec["deadline_said"] = f"the run took past {DEADLINE_S} s, the IVVA job's own bound less its margin"
    rec["verdict"] = verdict(rec)
    bad = label_problems(rec)
    if bad:                                          # never written or returned as a measure
        raise C.NotRun("; ".join(bad))
    return rec


def capacity_check(root: pathlib.Path, at: Optional[str] = None) -> Dict[str, Any]:
    """The IVVA check "capacity" (worker.READS, which passes the commit the run measures): the run, its findings (a
    stated bound not held), and the figures kept on the run's record (no other file is written)."""
    rec = measure(commit=at)
    keep = {k: rec[k] for k in ("measured_on", "machine", "release_machine", "commit", "boot_seconds", "caps",
                                "memory_peak_mib", "first_read_together", "first_read_alone", "generation", "refusal",
                                "verdict", "machine_load")}
    keep["routes"] = [{k: r[k] for k in ("route", "answered", "seconds_median", "seconds_max")} for r in rec["routes"]]
    return {"findings": findings_of(rec["verdict"]) + generation_findings(rec["generation"]), "measured": keep}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="IVVA's capacity check, run directly: the capped run re-measured")
    ap.add_argument("--out", help="the dated record to write (a .json path)")
    ap.add_argument("--jobs", action="store_true", help="measure IVVA's own jobs too (G153): many minutes under the caps")
    ap.add_argument("--drive", nargs=3, metavar=("KIND", "WORK", "ENTITY"), help=argparse.SUPPRESS)   # job_figures' child
    a = ap.parse_args(argv)
    if a.drive:
        root = pathlib.Path(os.environ.get("DATA_DIR") or ".")
        if not root.name.startswith("ivva-capacity-") or not os.environ.get("WORKSTATION_FOLLOWUPS_ROOT"):
            print("a job's work is driven only by the capacity check, in its own temporary stores")
            return 2
        print(json.dumps({"drive": drive_job(a.drive[0], a.drive[1], a.drive[2] or None)}))
        return 0
    if not a.out:
        ap.error("--out names the dated record to write")
    head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=20)
    at = head.stdout.strip() if head.returncode == 0 else None
    dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=no"],
                           capture_output=True, text=True, timeout=60).stdout.strip()
    how = "tracked files changed since the commit: the measure is of the working tree on it" if dirty else "as committed"
    try:
        rec = measure(commit=at, jobs=a.jobs, say=lambda s: print(s, flush=True))
    except C.NotRun as e:
        print(f"not measured: {e}")
        return 1
    rec["worktree"] = how
    out = pathlib.Path(a.out)
    if out.suffix != ".json":
        print("the record is written as .json")
        return 2
    out.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(rec["verdict"]["fu2994_accept"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
