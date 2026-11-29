"""W1755 (P4.5; for the row "Nothing has measured the platform under the release machine's caps", which stays open until
the Owner's run) - MEASURE THE PLATFORM UNDER THE RELEASE MACHINE'S CAPS, AND CHANGE NOTHING.

    python scripts/release_caps_measure.py --base-url http://127.0.0.1:8000 --container workstation \\
        --out release_caps_<date>.json

Run by the Owner over SSH on the release machine (or against any running container). It drives a fixed list of the
platform's read routes, each a few times: the time per route; the container's memory after each request, read from
`docker stats` (the peak is the largest); and the point where it refuses work, by asking the heaviest of them with more
callers at once (1, 2, 4, 8, 16) until a request is refused (429 or 503), fails or times out. The AI gateway's pacing is
reported apart from a run's time: it is read from the gateway's own wait record where the script runs in the
platform's process, and said as not read where it does not (the record lives in the server's process, and no route
serves it).

IT CHANGES NOTHING: only GET routes are asked, nothing is posted, no setting is changed, no container is started,
stopped or restarted, and the one file written is the dated record named by --out. The Owner pastes that record into
the local session. No address, host or credential is written into the record.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import pathlib
import re
import statistics
import subprocess
import sys
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

#  the read routes asked: each answers without sign-in and writes nothing
ROUTES: Tuple[str, ...] = ("/health", "/api/v1/care/tools", "/api/v1/law/tools", "/api/v1/law/urgent",
                           "/api/v1/education/tools", "/api/v1/economy/entity-types", "/api/v1/native-ai/status")
CALLERS = (1, 2, 4, 8, 16)
REFUSED = (429, 503)
ROUNDS = 5
PACING_NOT_READ = ("not read: the gateway's wait record is kept in the server's own process, and no route serves it, "
                   "so a run over HTTP cannot read it")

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
        per_route.append({"route": path, "statuses": statuses, "seconds_min": min(times),
                          "seconds_median": round(statistics.median(times), 4), "seconds_max": max(times)})
    heaviest = max(per_route, key=lambda r: r["seconds_median"])["route"] if per_route else None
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


def _http_get(base: str) -> Get:
    import urllib.error
    import urllib.request

    def get(path: str) -> Tuple[Optional[int], float]:
        t0 = time.monotonic()
        try:
            with urllib.request.urlopen(base.rstrip("/") + path, timeout=30) as r:
                r.read()
                return r.status, time.monotonic() - t0
        except urllib.error.HTTPError as e:
            return e.code, time.monotonic() - t0
        except Exception:                                   # noqa: BLE001 - a failure, counted as one
            return None, time.monotonic() - t0
    return get


_MEM = re.compile(r"^\s*([0-9.]+)\s*([KMG]i?B)", re.I)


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
    a = ap.parse_args(argv)
    record = measure(_http_get(a.base_url), _docker_stats(a.container), None, rounds=a.rounds)
    print(f"wrote {write_record(record, pathlib.Path(a.out))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
