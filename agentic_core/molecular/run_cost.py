"""W2501 (O01, P12.2; merged round G09) - WHAT A FABRIC RUN COST IN THIS MACHINE'S TERMS, AND WHOSE RUN IT WAS.

A composition run and a swarm run each measure themselves with a Meter: process CPU time over the run (cpu_seconds),
the process's peak resident memory where the operating system reports it (peak_rss_mb, else "not measured" with the
reason) and the GPU fields, which read "not measured: no device" when tiers.py's probe finds none, never 0.

WHOSE RUN (clause 2, FU-2139, FU-2168): run_for(owner_id, vsb_id) names the run's chain for everything inside it,
server-side, from the signed-in principal and the design's own record (never a request body). The orchestrator's tree
and cascade read chain() and pass it to homeostasis.assess, and the entity is marked for the fair-use ceiling
(economy.usage.entity_work). A nested run keeps the OUTER run's chain: a run inside a run is the outer run's work and
is booked once, to it. A run that names no owner is booked to the platform total alone, and its record says
"owner not named" (work_budget._book never guesses an owner).

Nothing here sets a switch or the work-budget throttle; the throttle stays off in the tree."""
from __future__ import annotations

import contextlib
import contextvars
import sys
import time
from typing import Any, Dict, Iterator, Optional, Tuple

OWNER_NOT_NAMED = "owner not named"
BOOKED_TO_PLATFORM = "the platform's total alone: the run named no owner, and an owner is never guessed"
CPU_BASIS = ("process CPU time (time.process_time) over the run: every thread of this server process is counted, so "
             "work another request did at the same time is inside the figure")
RSS_BASIS = ("the process's peak resident memory as the operating system reports it at the run's end "
             "(resource.getrusage ru_maxrss): the high-water mark of the whole server process, not of this run alone")
NO_DEVICE = "not measured: no device"

_CHAIN: contextvars.ContextVar = contextvars.ContextVar("g09_run_chain", default=None)


def chain() -> Tuple[Optional[str], Optional[str]]:
    """(owner_id, vsb_id) of the run this call is inside, or (None, None)."""
    c = _CHAIN.get()
    return (c["owner_id"], c["vsb_id"]) if isinstance(c, dict) else (None, None)


@contextlib.contextmanager
def run_for(owner_id: Any, vsb_id: Any = None) -> Iterator[Dict[str, Any]]:
    """Name the run's chain for everything inside. A nested run keeps the outer chain (booked once, to the outer)."""
    outer = _CHAIN.get()
    if isinstance(outer, dict):
        yield dict(outer, nested=True)
        return
    own = {"owner_id": (str(owner_id) if owner_id else None), "vsb_id": (str(vsb_id) if vsb_id else None)}
    tok = _CHAIN.set(own)
    try:
        from agentic_core.economy import usage as _usage
        with _usage.entity_work(own["vsb_id"]):
            yield dict(own, nested=False)
    finally:
        _CHAIN.reset(tok)


def _peak_rss() -> Tuple[Optional[float], str]:
    try:
        import resource                                     # POSIX only
    except ImportError:
        return None, "not measured: this system has no resource module (Windows), so the peak is not reported"
    try:
        kb = float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    except (OSError, ValueError) as e:
        return None, f"not measured: getrusage answered {e.__class__.__name__}"
    mb = kb / (1024.0 * 1024.0) if sys.platform == "darwin" else kb / 1024.0    # bytes on macOS, KiB elsewhere
    return round(mb, 1), RSS_BASIS


def gpu_fields(probe: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The GPU fields of a run's cost: never 0. tiers.machine() is read for the device."""
    if probe is None:
        try:
            from agentic_core.ai.native import tiers
            probe = tiers.machine()
        except Exception as e:                              # noqa: BLE001 - said, never substituted
            probe = {"cuda": None, "cuda_basis": f"the probe raised {e.__class__.__name__}"}
    cuda = probe.get("cuda")
    if cuda is True:
        said = ("not measured: a device is visible, and no run of the fabric places work on it, so nothing here "
                "measures it")
    elif cuda is None:
        said = NO_DEVICE + f" was confirmed ({probe.get('cuda_basis')})"
    else:
        said = NO_DEVICE
    return {"gpu_seconds": said, "gpu_memory_mb": said, "gpu_basis": str(probe.get("cuda_basis") or "")}


class Meter:
    """Start at the run's start; cost() at its end, once. A second cost() answers the first figure again, so a run
    booked twice (an interrupted run's end and its finish) is booked once."""

    def __init__(self, owner_id: Any = None, vsb_id: Any = None) -> None:
        self.owner_id = str(owner_id) if owner_id else None
        self.vsb_id = str(vsb_id) if vsb_id else None
        self._cpu0 = time.process_time()
        self._wall0 = time.perf_counter()
        self._cost: Optional[Dict[str, Any]] = None

    def cost(self, probe: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if self._cost is not None:
            return dict(self._cost, booked_once=True)
        rss, rss_basis = _peak_rss()
        c: Dict[str, Any] = {
            "cpu_seconds": round(max(0.0, time.process_time() - self._cpu0), 4), "cpu_basis": CPU_BASIS,
            "peak_rss_mb": rss if rss is not None else rss_basis, "peak_rss_basis": rss_basis,
            "wall_seconds": round(time.perf_counter() - self._wall0, 4),
            **gpu_fields(probe),
            "owner_id": self.owner_id, "vsb_id": self.vsb_id,
            "owner_said": self.owner_id or OWNER_NOT_NAMED,
            "booked_to": ("its owner" + (" and its entity" if self.vsb_id else "")) if self.owner_id
            else BOOKED_TO_PLATFORM,
        }
        self._cost = c
        return dict(c, booked_once=False)
