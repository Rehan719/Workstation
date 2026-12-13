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
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

#  the read routes asked: each writes nothing. With sign-in off each answers; with it on all but /health answer 401
#  (the script sends no credential and signs no one in), and the record lists those as not measured
ROUTES: Tuple[str, ...] = ("/health", "/api/v1/care/tools", "/api/v1/law/tools", "/api/v1/law/urgent",
                           "/api/v1/education/tools", "/api/v1/economy/entity-types", "/api/v1/native-ai/status")
CALLERS = (1, 2, 4, 8, 16)
REFUSED = (429, 503)
ROUNDS = 5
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
            today: Optional[str] = None) -> Dict[str, Any]:
    """The record of one run: each route's times, the memory peak, the refusal point and the pacing apart."""
    started = time.time()
    peaks: List[float] = []

    def _sample() -> None:
        m = stats()
        if isinstance(m, (int, float)):
            peaks.append(float(m))
    per_route = []
    for path in routes:
        times, statuses = [], []
        for _ in range(max(1, rounds)):
            status, seconds = get(path)
            times.append(round(seconds, 4))
            statuses.append(status)
            _sample()
        per_route.append({"route": path, "statuses": statuses, "answered": sum(1 for s in statuses if _answered(s)),
                          "seconds_min": min(times),
                          "seconds_median": round(statistics.median(times), 4), "seconds_max": max(times)})
    #  review 1 (M21): only a route that answered 2xx is measured. With sign-in on, six of these answer 401 at once (the
    #  script signs no one in), and a 401's time is not the route's; such a route is listed as not measured, never chosen
    #  as the heaviest
    answered = [r for r in per_route if r["answered"]]
    heaviest = max(answered, key=lambda r: r["seconds_median"])["route"] if answered else None
    refusal = {"route": heaviest, "callers_tried": [], "refused_at": None, "said": None}
    for n in callers if heaviest else ():
        with concurrent.futures.ThreadPoolExecutor(max_workers=n) as pool:
            got = list(pool.map(lambda _i: get(heaviest), range(n)))
        _sample()
        bad = [s for s, _t in got if s is None or s in REFUSED]
        refusal["callers_tried"].append({"callers": n, "statuses": [s for s, _t in got],
                                         "seconds_max": round(max(t for _s, t in got), 4)})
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
            with urllib.request.urlopen(req, timeout=30) as r:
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


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="measure the platform under the release machine's caps; change nothing")
    ap.add_argument("--base-url", required=True, help="the running platform, e.g. http://127.0.0.1:8000")
    ap.add_argument("--container", default="workstation", help="the container whose memory docker stats reads")
    ap.add_argument("--out", required=True, help="the dated record to write (.json); nothing else is written")
    ap.add_argument("--rounds", type=int, default=ROUNDS)
    ap.add_argument("--token-file", default=None,
                    help=f"a file outside this repository holding the Owner's sign-in token (or set {TOKEN_ENV})")
    a = ap.parse_args(argv)
    token = read_token(a.token_file)
    pacing = pacing_between(_http_pacing(a.base_url, token))
    record = measure(_http_get(a.base_url, token), _docker_stats(a.container), pacing, rounds=a.rounds)
    record["signed_in"] = token is not None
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
