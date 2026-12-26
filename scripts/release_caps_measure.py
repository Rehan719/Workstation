"""W1755 (P4.5; for the row "Nothing has measured the platform under the release machine's caps", which stays open until
the Owner's run) - MEASURE THE PLATFORM UNDER THE RELEASE MACHINE'S CAPS, AND CHANGE NOTHING.

    python scripts/release_caps_measure.py --base-url http://127.0.0.1:8000 --container workstation \\
        --out release_caps_<date>.json

Run by the Owner over SSH on the release machine (or against any running container). It drives a fixed list of the
platform's read routes, each a few times: the time per route; the container's memory after each request, read from
`docker stats` (the peak is the largest); and the point where it refuses work, by asking the heaviest of them with more
callers at once (1, 2, 4, 8, 16) until a request is refused (429 or 503), fails or times out. The AI gateway's pacing is
reported apart from a run's time: it is read from the gateway's own wait record, over HTTP from the administrator's
read route GET /api/v1/organism/gateway-pacing (W2015, FU-2132) before and after the run, and the record keeps the
difference (what the run cost in pacing) apart from every route's time; where that route does not answer 2xx (an older
server, or sign-in on with no token) it is said as not read.

IT CHANGES NOTHING: only GET routes are asked, nothing is posted, no setting is changed, no container is started,
stopped or restarted, and the one file written is the dated record named by --out. The Owner pastes that record into
the local session. No address, host or credential is written into the record.

SIGNED IN (review 2 of M21): with sign-in on, every route but /health answers 401 to a caller with no credential. The
Owner may give the script a sign-in token of their own, never typed on the command line: in the environment variable
RELEASE_CAPS_TOKEN, or in a file named by --token-file that lies outside this repository. It is sent only as the
Authorization header of these GET requests, on no redirect, and is never printed or written: the record says only
whether the run was signed in.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import pathlib
import re
import statistics
import subprocess
import sys
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

#  the read routes asked: each writes nothing. With sign-in off each answers; with it on all but /health answer 401
#  (the script sends no credential and signs no one in), and the record lists those as not measured
#  G63b (FU-1861, 2026-12-22): the dry run's two plan reads added (W1128 asked them; docs/DEPLOYMENT.md): the first capped
#  run found every route above answering in hundredths of a second, so none was the platform's heaviest read; the
#  register's whole read (/api/v1/plan/followups, several MB) is the heaviest; at the e2-micro's quarter of a CPU
#  it took about 72 s (FU-2994)
ROUTES: Tuple[str, ...] = ("/health", "/api/v1/care/tools", "/api/v1/law/tools", "/api/v1/law/urgent",
                           "/api/v1/education/tools", "/api/v1/economy/entity-types", "/api/v1/native-ai/status",
                           "/api/v1/plan", "/api/v1/plan/followups")
CALLERS = (1, 2, 4, 8, 16)
REFUSED = (429, 503)
ROUNDS = 5
WATCH_S = 0.05
PACING_NOT_READ = ("not read: the gateway's wait record is kept in the server's own process, and its read route "
                   "(GET /api/v1/organism/gateway-pacing, an administrator's) did not answer 2xx")
PACING_ROUTE = "/api/v1/organism/gateway-pacing"          # W2015 (FU-2132): the administrator's read route
PACING_FIGURES = ("calls", "waited", "slept_s", "in_limiter_s")

NOT_MEASURED = ("a route that answered no 2xx (with sign-in on, 401: the script signs no one in) is not measured: its "
                "times are not the route's, and it is never the heaviest")


def _answered(status: Optional[int]) -> bool:
    return isinstance(status, int) and 200 <= status < 300


Get = Callable[[str], Tuple[Optional[int], float]]          # path -> (status or None on failure, seconds)
Stats = Callable[[], Optional[float]]                        # -> the container's memory in MiB, or None


def measure(get: Get, stats: Stats, pacing: Optional[Callable[[], Dict[str, Any]]] = None,
            routes: Tuple[str, ...] = ROUTES, rounds: int = ROUNDS, callers: Tuple[int, ...] = CALLERS,
            today: Optional[str] = None, watch: bool = False) -> Dict[str, Any]:
    """The record of one run: each route's times, the memory peak, the refusal point and the pacing apart. G151
    (FU-1861): WATCH reads the memory every WATCH_S while each route is asked, not only after it, so each route carries
    its own peak (for a control group only: `docker stats` is too slow to read during a request)."""
    started = time.time()
    peaks: List[float] = []

    def _sample() -> None:
        m = stats()
        if isinstance(m, (int, float)):
            peaks.append(float(m))

    def _watched() -> Callable[[], Optional[float]]:
        """The memory read every WATCH_S from now until the callable given back is called: it answers the most read."""
        first, stop = len(peaks), threading.Event()

        def _loop() -> None:
            while not stop.wait(WATCH_S):
                _sample()
        t = threading.Thread(target=_loop, daemon=True)
        t.start()

        def done() -> Optional[float]:
            stop.set()
            t.join()
            return max(peaks[first:]) if peaks[first:] else None
        return done
    per_route = []
    for path in routes:
        times, statuses = [], []
        done = _watched() if watch else None
        for _ in range(max(1, rounds)):
            status, seconds = get(path)
            times.append(round(seconds, 4))
            statuses.append(status)
            _sample()
        per_route.append({"route": path, "statuses": statuses, "answered": sum(1 for s in statuses if _answered(s)),
                          "seconds_min": min(times),
                          "seconds_median": round(statistics.median(times), 4), "seconds_max": max(times)})
        if done:
            per_route[-1]["memory_peak_mib"] = done()
    #  review 1 (M21): only a route that answered 2xx is measured. With sign-in on, six of these answer 401 at once (the
    #  script signs no one in), and a 401's time is not the route's; such a route is listed as not measured, never chosen
    #  as the heaviest
    answered = [r for r in per_route if r["answered"]]
    heaviest = max(answered, key=lambda r: r["seconds_median"])["route"] if answered else None
    refusal = {"route": heaviest, "callers_tried": [], "refused_at": None, "said": None}
    for n in callers if heaviest else ():
        done = _watched() if watch else None
        with concurrent.futures.ThreadPoolExecutor(max_workers=n) as pool:
            got = list(pool.map(lambda _i: get(heaviest), range(n)))
        _sample()
        bad = [s for s, _t in got if s is None or s in REFUSED]
        refusal["callers_tried"].append({"callers": n, "statuses": [s for s, _t in got],
                                         "seconds_max": round(max(t for _s, t in got), 4)})
        if done:
            refusal["callers_tried"][-1]["memory_peak_mib"] = done()
        if bad:
            refusal["refused_at"] = n
            refusal["said"] = f"refused or failed with {n} callers at once ({len(bad)} of {n})"
            break
    if refusal["refused_at"] is None and heaviest:
        refusal["said"] = f"not refused with up to {max(callers)} callers at once"
    run_s = round(time.time() - started, 3)
    try:
        pace = pacing() if pacing else None
    except Exception as e:                                  # noqa: BLE001 - said, never read as no pacing
        pace = None
        pacing_said = f"not read ({type(e).__name__})"
    else:
        pacing_said = None if pace is not None else PACING_NOT_READ
    return {"measured_on": today or time.strftime("%Y-%m-%d", time.gmtime()),
            "what": "the platform's read routes under the release machine's caps (W1755); nothing was changed",
            "routes": per_route,
            "not_measured": [{"route": r["route"], "statuses": r["statuses"]} for r in per_route if not r["answered"]],
            "not_measured_said": NOT_MEASURED,
            "memory_peak_mib": max(peaks) if peaks else None,
            "memory_said": None if peaks else "the container's memory could not be read",
            "refusal": refusal,
            "run_seconds": run_s,
            "gateway_pacing": pace, "gateway_pacing_said": pacing_said,
            "pacing_apart": ("the gateway's sleep is its own figure, not part of a route's time above"
                             if pace is not None else "the gateway's sleep is not in this record")}


def write_record(record: Dict[str, Any], out: pathlib.Path) -> pathlib.Path:
    """The one file this script writes: the dated record, at the path given."""
    out = pathlib.Path(out)
    if out.suffix != ".json":
        raise SystemExit("the record is a .json file")
    out.write_bytes((json.dumps(record, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    return out


TOKEN_ENV = "RELEASE_CAPS_TOKEN"
_REPO = pathlib.Path(__file__).resolve().parents[1]


def read_token(token_file: Optional[str], environ: Optional[Dict[str, str]] = None) -> Optional[str]:
    """Review 2 of M21 - the Owner's sign-in token, from a file outside the repository or the environment; never from
    the command line, never printed. A file inside the repository is refused (it could be committed)."""
    env = environ if environ is not None else os.environ
    if token_file:
        f = pathlib.Path(token_file).expanduser().resolve()
        if f == _REPO or _REPO in f.parents:
            raise SystemExit("the token file is inside the repository, where it could be committed: keep it outside")
        try:
            tok = f.read_text(encoding="utf-8").strip()
        except OSError:
            raise SystemExit("the token file could not be read") from None
    else:
        tok = (env.get(TOKEN_ENV) or "").strip()
    if tok and (len(tok) > 8192 or any(c.isspace() or not c.isprintable() for c in tok)):
        raise SystemExit("the token is not one line of printable characters")
    return tok or None


REQUEST_TIMEOUT = [30.0]       # G63b: --timeout sets it (seconds a request may take before it counts as failed)


def _http_get(base: str, token: Optional[str] = None) -> Get:
    import urllib.error
    import urllib.request

    def get(path: str) -> Tuple[Optional[int], float]:
        t0 = time.monotonic()
        req = urllib.request.Request(base.rstrip("/") + path)            # a GET: no body is ever given
        if token:
            #  unredirected: a redirect to another address is never sent the token
            req.add_unredirected_header("Authorization", "Bearer " + token)
        try:
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT[0]) as r:
                r.read()
                return r.status, time.monotonic() - t0
        except urllib.error.HTTPError as e:
            return e.code, time.monotonic() - t0
        except Exception:                                   # noqa: BLE001 - a failure, counted as one
            return None, time.monotonic() - t0
    return get


_MEM = re.compile(r"^\s*([0-9.]+)\s*([KMG]i?B)", re.I)


def _http_pacing(base: str, token: Optional[str] = None) -> Callable[[], Optional[Dict[str, Any]]]:
    """W2015 (FU-2132) - the gateway's wait record read over HTTP from its administrator's read route: the figures,
    or None when the route does not answer 2xx with them (said as not read, never as no pacing)."""
    import urllib.error
    import urllib.request

    def read() -> Optional[Dict[str, Any]]:
        req = urllib.request.Request(base.rstrip("/") + PACING_ROUTE)
        if token:
            req.add_unredirected_header("Authorization", "Bearer " + token)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                body = json.loads(r.read().decode("utf-8"))
        except Exception:                                   # noqa: BLE001 - not read
            return None
        pace = body.get("pacing") if isinstance(body, dict) else None
        if not isinstance(pace, dict) or not all(isinstance(pace.get(k), (int, float)) for k in PACING_FIGURES):
            return None
        return pace
    return read


def pacing_between(read: Callable[[], Optional[Dict[str, Any]]]) -> Callable[[], Optional[Dict[str, Any]]]:
    """W2015 (FU-2132) - read the wait record before the run; the callable measure() asks after it gives what the run
    cost in pacing (after less before, each figure), with the limit; None when either reading was not read."""
    before = read()

    def after() -> Optional[Dict[str, Any]]:
        now = read()
        if before is None or now is None:
            return None
        return {"rpm": now.get("rpm"), "read_from": PACING_ROUTE, "during_the_run": {
            k: round(now[k] - before[k], 3) for k in PACING_FIGURES}}
    return after


SETTLE_TRIES = 40


def settled_then(get: Get, after: Callable[[], Optional[Dict[str, Any]]], tries: int = SETTLE_TRIES,
                 needed: Callable[[], bool] = lambda: True) -> Callable[[], Optional[Dict[str, Any]]]:
    """G63b (FU-1861) - a request the script stopped waiting for is still worked by the server (its one worker does not
    stop a read its caller left), so the wait record read straight after a refused step met that backlog and timed out
    (the first capped run said the pacing not read for that reason). Before the closing read, /health is asked until it
    answers 2xx (at most `tries` times, each within the request timeout), and only when `needed()` says a request was
    left (failed or timed out) during the run; the record's figures are cumulative, so reading them later changes
    nothing in them."""
    def read() -> Optional[Dict[str, Any]]:
        for _ in range(max(1, tries) if needed() else 0):
            status, _s = get("/health")
            if _answered(status):
                break
        return after()
    return read


def _docker_stats(container: str) -> Stats:
    factor = {"kib": 1 / 1024, "kb": 1 / 1024, "mib": 1.0, "mb": 1.0, "gib": 1024.0, "gb": 1024.0}

    def stats() -> Optional[float]:
        try:
            out = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", container],
                                 capture_output=True, text=True, timeout=20).stdout
        except Exception:                                   # noqa: BLE001 - not read, said in the record
            return None
        m = _MEM.match(out or "")
        return round(float(m.group(1)) * factor[m.group(2).lower()], 1) if m else None
    return stats


#  G63b (FU-1861, 2026-12-22) - THE CAPS READ FROM A CONTROL GROUP, for a run with no Docker daemon: the platform's
#  process (uvicorn and every child) is started inside a memory control group and a CPU control group that hold the
#  release machine's caps, and the script reads the memory, its peak and the caps themselves from those groups (cgroup
#  v1 or v2, whichever the kernel mounts). The caps are READ, never typed: what the record says is what the kernel held.
#  The groups are made and the process put in them by whoever runs the drill (the commands are in docs/DEPLOYMENT.md);
#  this script still starts, stops and writes nothing but its record.
_UNLIMITED = 1 << 60


def _read_int(path: pathlib.Path) -> Optional[int]:
    try:
        raw = path.read_text(encoding="ascii").split()
    except (OSError, UnicodeDecodeError):
        return None
    if not raw:
        return None
    if raw[0] == "max":
        return None
    try:
        return int(raw[0])
    except ValueError:
        return None


def _cgroup_stats(mem_dir: str) -> Stats:
    """The control group's memory now, in MiB (v2 memory.current, v1 memory.usage_in_bytes), or None unread."""
    d = pathlib.Path(mem_dir)

    def stats() -> Optional[float]:
        for name in ("memory.current", "memory.usage_in_bytes"):
            v = _read_int(d / name)
            if v is not None:
                return round(v / 1048576, 1)
        return None
    return stats


def cgroup_caps(mem_dir: Optional[str], cpu_dir: Optional[str]) -> Dict[str, Any]:
    """What the kernel held the process to, read from its groups: the memory limit (MiB, None = no limit), the
    memory-and-swap limit, the CPU share as a fraction of one CPU (quota / period; None = no CPU cap), and the peak the
    group's memory reached over the whole run, boot included (v2 memory.peak, v1 memory.max_usage_in_bytes)."""
    caps: Dict[str, Any] = {"read_from": "the process's control groups", "cgroup_version": None,
                            "memory_limit_mib": None, "memory_and_swap_limit_mib": None, "cpu_share": None,
                            "memory_peak_whole_run_mib": None, "oom_kills": None}
    if mem_dir:
        d = pathlib.Path(mem_dir)
        v2 = (d / "memory.max").exists()
        caps["cgroup_version"] = 2 if v2 else 1

        def mib(name: str) -> Optional[float]:
            v = _read_int(d / name)
            return None if v is None or v >= _UNLIMITED else round(v / 1048576, 1)
        caps["memory_limit_mib"] = mib("memory.max" if v2 else "memory.limit_in_bytes")
        caps["memory_and_swap_limit_mib"] = (None if v2 else mib("memory.memsw.limit_in_bytes"))
        if v2:                                              # G151: v2 caps swap apart (0 = none beyond the memory)
            caps["memory_swap_limit_mib"] = mib("memory.swap.max")
        caps["memory_peak_whole_run_mib"] = mib("memory.peak" if v2 else "memory.max_usage_in_bytes")
        try:
            ev = (d / ("memory.events" if v2 else "memory.oom_control")).read_text(encoding="ascii")
            m = re.search(r"^oom_kill (\d+)$", ev, re.M)
            caps["oom_kills"] = int(m.group(1)) if m else None
        except OSError:
            pass
    if cpu_dir:
        c = pathlib.Path(cpu_dir)
        if (c / "cpu.max").exists():
            try:
                quota, period = (c / "cpu.max").read_text(encoding="ascii").split()[:2]
                caps["cpu_share"] = None if quota == "max" else round(int(quota) / int(period), 4)
            except (OSError, ValueError):
                pass
        else:
            quota, period = _read_int(c / "cpu.cfs_quota_us"), _read_int(c / "cpu.cfs_period_us")
            if quota is not None and quota > 0 and period:
                caps["cpu_share"] = round(quota / period, 4)
    return caps


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="measure the platform under the release machine's caps; change nothing")
    ap.add_argument("--base-url", required=True, help="the running platform, e.g. http://127.0.0.1:8000")
    ap.add_argument("--container", default="workstation", help="the container whose memory docker stats reads")
    ap.add_argument("--out", required=True, help="the dated record to write (.json); nothing else is written")
    ap.add_argument("--rounds", type=int, default=ROUNDS)
    ap.add_argument("--callers-most", type=int, default=max(CALLERS),
                    help="G151: the ramp doubles from 1 caller to this many, or to the first refusal (default 16)")
    ap.add_argument("--timeout", type=float, default=30.0,
                    help="G63b: seconds a request may take before it is counted as failed (default 30)")
    ap.add_argument("--cgroup", default=None,
                    help="G63b: the memory control group the platform runs in (read instead of docker stats)")
    ap.add_argument("--cpu-cgroup", default=None, help="G63b: the CPU control group the platform runs in (its cap read)")
    ap.add_argument("--token-file", default=None,
                    help=f"a file outside this repository holding the Owner's sign-in token (or set {TOKEN_ENV})")
    a = ap.parse_args(argv)
    token = read_token(a.token_file)
    REQUEST_TIMEOUT[0] = a.timeout
    plain = _http_get(a.base_url, token)
    left: List[str] = []

    def get(path: str) -> Tuple[Optional[int], float]:
        status, seconds = plain(path)
        if status is None:
            left.append(path)                  # a request given up on: the server may still be working it
        return status, seconds
    pacing = settled_then(get, pacing_between(_http_pacing(a.base_url, token)), needed=lambda: bool(left))
    stats = _cgroup_stats(a.cgroup) if a.cgroup else _docker_stats(a.container)
    ramp = tuple(2 ** i for i in range(11) if 2 ** i <= max(1, a.callers_most))
    record = measure(get, stats, pacing, rounds=a.rounds, callers=ramp, watch=bool(a.cgroup))
    record["signed_in"] = token is not None
    record["request_timeout_s"] = a.timeout
    if a.cgroup or a.cpu_cgroup:
        record["caps"] = cgroup_caps(a.cgroup, a.cpu_cgroup)
    #  integration (M21, test_w749): a run where no route answered examined nothing - a wrong address or a server not
    #  running - and is refused, with nothing written, never recorded as a measurement of the platform. Review 1 (M21):
    #  an answer that is not 2xx (another server's 404s) is not an answer from the platform either
    if not any(r["answered"] for r in record["routes"]):
        print(f"examined nothing: no route answered 2xx at {a.base_url}, so nothing was measured and no record was written")
        return 2
    print(f"wrote {write_record(record, pathlib.Path(a.out))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
