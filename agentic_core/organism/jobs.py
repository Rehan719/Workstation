"""DURABLE JOBS: the platform's ONE queue of scheduled work (W2006, P7.7; merged round N04 with W2007).

Every kind of scheduled work is registered here, in JOB_KINDS, with its own auto_* switch, its default limits, the
circadian phases it may run in, and whether it is the loop's or a recovery kind. No other module schedules work of its
own (the consolidation of 4 Dec 2026, section h): a later round adds a kind here and a runner, never a second loop. The
heartbeat (agentic_core/organism/heartbeat.py) is the only thing that claims, once a beat.

THE STORE is data/jobs/jobs.jsonl: append-only JSON lines, each row one event (enqueue, claim, renew, finish, fail,
expire, held, repair, roll), every line fsynced; a job's state is the fold of its rows, so the history IS the store and
no row in it is ever rewritten (a roll, below, moves it whole into a history file). One file lock beside it
(data/jobs/jobs.lock) is taken by every process for every
read-then-write (fcntl on POSIX, msvcrt on Windows: the lock W2003's ledger takes), and the operating system lets it go
when a holder dies, so a holder killed between its claim and its write leaves either the whole line or none. A last line
torn by a crash mid-write stops every claim (nothing is claimed from a store that cannot be read whole) until the
Owner's repair (python -m agentic_core.organism.jobs repair) moves it, byte for byte, into a dated file beside it.

THE STORE ROLLS (N04's review). A store past ROLL_AT (2 MB, about two and a half days of ops.observe's three rows a beat)
is rolled under the lock at the next enqueue or claim: its bytes are copied whole into a dated history file beside it
(jobs.history-<UTC>.jsonl, never read by the queue again, never deleted), and the store is replaced (a temporary file,
fsynced, then os.replace) by every row of each job still queued or leased, in their order, and a "roll" row naming the
history file - so each job's fold is what it was, and every read-then-write reads at most a few MB. A crash between the
copy and the replace leaves the store whole (the history file then repeats rows the next roll copies again). Past
STORE_CAP (32 MB: a roll that cannot keep up, as when the live jobs alone pass ROLL_AT) the store is not read, so NOTHING
is claimed or enqueued (fail closed), and the reason says so and names the Owner's command that rolls it by hand
(python -m agentic_core.organism.jobs roll, which reads past the cap).

A JOB: id, kind, commission_id (W2004's, or null), limits {seconds, tokens, tool_calls, retries (default 1), disk_mb,
reservation_id or null}, state queued | leased | done | failed | abandoned, lease {holder: {host, pid, pid_start},
expires_at: a UTC instant}, attempts (how many times it was claimed), result (a reference), reason.

claim(kinds, now): under the lock, the oldest queued job of those kinds whose switch is on, whose phase is now, which is
not the loop's while the Owner has stopped the loop (loop_stop.stopped(), read now), and whose disk_mb is free on the
data volume (shutil.disk_usage, less a floor of 1 GB), gets a lease of its seconds plus LEASE_MARGIN_SECONDS. A job
passed over for its disk or the stop is marked held with the reason (once per reason). Expired leases are dealt with
first: re-queued while the job's attempts are within its retries (default 1: re-queued once), then abandoned with the
reason. renew/finish/fail are the lease holder's only (host, pid and the attempt): a holder whose lease expired and was
re-queued finishes nothing. On start, sweep_dead_holders() expires at once every lease whose holder is a process of this
host that is no longer alive.

RUNNING (run()): a worker task per job, its seconds enforced by asyncio.wait_for; its tokens read at each checkpoint and
after it returns, from the work budget's record (agentic_core/molecular/work_budget.py: the tokens counted since the job
started, over the whole platform, so a figure is never under-read) or the runner's own count, whichever is larger; past
either, stopped and failed with which ("seconds", "tokens"). At each checkpoint the loop's stop is read again (never
cached for the job's life): a loop job then fails "stopped by the Owner". A kind with no runner registered fails "no
runner registered" and runs nothing.

The store holds the platform's own work: kinds, commission ids, limits, the holder's host name and process id, instants
and reasons; no person's data (docs/RETENTION_REGISTER.json says so).

    python -m agentic_core.organism.jobs show | repair | roll
"""
from __future__ import annotations

import asyncio
import datetime
import json
import os
import pathlib
import shutil
import socket
import threading
import uuid
import contextlib
from contextlib import contextmanager
from typing import Any, Callable, Dict, Iterable, Iterator, List, Optional, Tuple

from agentic_core.ai import persons_mark

ALL_PHASES = ("ACTIVE_FOCUS", "ACTIVE_REST", "MAINTENANCE_FOCUS", "MAINTENANCE_REST")
NIGHT = ("MAINTENANCE_FOCUS", "MAINTENANCE_REST")
STATES = ("queued", "leased", "done", "failed", "abandoned")
LIMIT_KEYS = ("seconds", "tokens", "tool_calls", "retries", "disk_mb", "reservation_id")
LEASE_MARGIN_SECONDS = 30
DISK_FLOOR_MB = 1024
STORE_CAP = 32 * 1024 * 1024          # a store larger than this is not read whole here, so nothing is claimed
ROLL_AT = 2 * 1024 * 1024             # N04's review: a store past this rolls (see the module's note)
PER_BEAT_SETTING = "WS_JOBS_PER_BEAT"
PER_BEAT_DEFAULT, PER_BEAT_MOST = 1, 8
ROWS = ("enqueue", "claim", "renew", "finish", "fail", "expire", "held", "repair", "roll", "cancel")
CANCELLED = "cancelled: "
NO_RUNNER = "no runner registered"
STOPPED = "stopped by the Owner"


def _ivva_s(kind: str) -> int:
    from agentic_core.ivva import job_limits
    return job_limits.seconds(kind)


def _limits(seconds: int, tokens: Optional[int], tool_calls: int, disk_mb: int) -> Dict[str, Any]:
    return {"seconds": seconds, "tokens": tokens, "tool_calls": tool_calls, "retries": 1, "disk_mb": disk_mb,
            "reservation_id": None}


def _kind(switch: str, what: str, limits: Dict[str, Any], phases: Tuple[str, ...] = NIGHT, loop: bool = False,
          recovery: bool = False, default_on: bool = False, periodic: bool = False,
          wait_on_beat: bool = False) -> Dict[str, Any]:
    return {"switch": switch, "what": what, "limits": limits, "phases": phases, "loop": loop, "recovery": recovery,
            "default_on": default_on, "periodic": periodic, "wait_on_beat": wait_on_beat}


#  THE REGISTRY. tokens None: the kind calls no model, so its tokens are not read (a figure of the whole platform's
#  budget would be some other work's). Every switch is OFF by default but ops.observe's (see its line).
JOB_KINDS: Dict[str, Dict[str, Any]] = {
    #  W2006 - the loop's four kinds; their runners arrive in N05-N06 (until then each fails "no runner registered")
    "loop_sandbox_build": _kind("auto_loop", "build a commission's change in the sandbox (N05)",
                                _limits(1800, 200000, 200, 2048), loop=True),
    "loop_verify": _kind("auto_loop", "run a commission's verification (N05-N06)", _limits(1200, 50000, 100, 1024),
                         loop=True),
    "loop_review": _kind("auto_loop", "review what a commission built (N06)", _limits(900, 100000, 50, 256),
                         loop=True),
    "loop_replay": _kind("auto_loop", "replay a made-up calibration set (N06)", _limits(1800, 200000, 0, 256),
                         loop=True),
    #  W2103 (A02) - the readiness observation, once a beat, moved here from its direct call on the beat. Cheap (no model,
    #  a 20 s cap of its own) and running on every beat since A02: ON by default so that landing this queue does not
    #  silently stop the observation readiness reads (W2006's decision 3, for the review and the Owner)
    "ops.observe": _kind("auto_ops_observe", "the readiness probes and the route window, written to "
                         "ops_observations.json (W2103)", _limits(25, None, 0, 1), phases=ALL_PHASES,
                         default_on=True, periodic=True, wait_on_beat=True),
    #  the consolidation of 4 Dec 2026 (section h): the kinds later rounds build, registered here OFF, with no runner
    #  W2105 (merged round A03, P8.6) - periodic, enqueued on a beat only when due (DUE below: the UK time past the set
    #  time, OPS_BRIEF_AT, 06:30 recommended, and no brief stored for that UK day), in any phase; it calls no model (its
    #  tokens are not read); its switch stays the Owner's, off until set
    "ops.morning_brief": _kind("auto_ops_morning_brief", "the Owner's daily brief (W2105)",
                               _limits(120, None, 0, 16), phases=ALL_PHASES, periodic=True),
    "science_compute": _kind("auto_science_compute", "a long science computation (W2318)",
                             _limits(3600, None, 0, 1024)),
    #  G33 (W2323, P10.17 cl 2) - periodic: enqueued on a beat only when a scheduled topic is due (DUE below,
    #  agentic_core/science/observatory.py due()); no model (tokens None); its switch the Owner's, off by default
    "science_observe": _kind("auto_science_observe", "a person's saved Observatory topic, run (W2323)",
                             _limits(600, None, 50, 64), periodic=True),
    #  FU-2717 (merged round G59; P9.13, P7.7) - periodic: enqueued on a beat once a UK day (DUE below); its runner reads
    #  observe() for each entity, stops with the loop's suspension record and files nothing (a proposal stays the
    #  owner's word); no model (tokens None); its switch the Owner's, off by default
    "organisation_observation": _kind("auto_organisation_observation", "the organisation's observation (W2215)",
                                      _limits(600, None, 0, 16), periodic=True),
    #  FU-2278 (merged round G59; P9.5 clause 4, seam 19) - periodic: each person's collected notices gathered into
    #  their digest at their time, and a quiet period's held notices released at its end (agentic_core/notifications.py
    #  gather_all), enqueued only when one is due; no model; its switch the Owner's, off by default
    "notifications.digest": _kind("auto_notifications_digest", "the people's notice digests gathered at their time "
                                  "(FU-2278)", _limits(120, None, 0, 4), phases=ALL_PHASES, periodic=True),
    #  FU-2623 (merged round G59; P7.14, P9.14) - an entity's commission's work: its need read over the entity's own
    #  records only and composed on the native floor (never an outside model, never code: not one of the loop's code
    #  kinds), the draft delivered to the commission; its switch the Owner's, off by default
    "entity.commission": _kind("auto_entity_commission", "an entity's commission, composed on the native floor over "
                               "its own records (FU-2623)", _limits(300, 20000, 0, 16), phases=ALL_PHASES),
    #  G110b (P18.4 part 2) - each active role's standing duties that are due, FILED as assignments of their entity on
    #  G110a's one path (agentic_core/org/role_duties.py); periodic, enqueued on a beat only when one is due; a person
    #  opens each, by hand or by a standing order their organisation's owner gave in person (G145: standing_order.py;
    #  none by default); it accepts nothing (the catalogue's review seat does); no model (tokens None);
    #  its switch the Owner's, OFF by default (decision 5: anything on a schedule is built off until the Owner turns it on)
    "org.role_duties": _kind("auto_role_duties", "each active role's due standing duties, filed as assignments for a "
                             "person to open (G110b)", _limits(300, None, 0, 16), phases=ALL_PHASES, periodic=True),
    #  G119a (P18.12; FU-3200) - IVVA, the arm's-length agency (agentic_core/ivva/): a check from its registry, a
    #  verification request prepared, and a sealed record taken back by its digest. Each is STARTED BY A PERSON (the
    #  Owner's POST /api/v1/ivva/start writes the run's record first): not periodic, no feeder, no DUE (G119b adds
    #  triggers behind the same switch); run by the Owner's command on a development machine, never by the beat. Each runs as the platform's ivva identity, read-only (IVVA_KINDS below); no
    #  model (tokens None); no retry (an expired lease abandons it); its switch the Owner's, OFF by default
    #  G153 (P18.17; FU-3435) - each IVVA kind's seconds come from its measured figure (agentic_core/ivva/job_limits.py, the
    #  one place, with its margin and its record), never typed here
    "ivva.check": _kind("auto_ivva", "an IVVA check a person started, read-only, its findings filed as rows (G119a)",
                        dict(_limits(_ivva_s("ivva.check"), None, 0, 64), retries=0), phases=ALL_PHASES),
    "ivva.request": _kind("auto_ivva", "an IVVA verification request a person started, prepared; it starts no "
                          "session (G119a)", dict(_limits(_ivva_s("ivva.request"), None, 0, 16), retries=0), phases=ALL_PHASES),
    "ivva.ingest": _kind("auto_ivva", "a sealed record taken back by its digest, for a run a person started (G119a)",
                         dict(_limits(_ivva_s("ivva.ingest"), None, 0, 16), retries=0), phases=ALL_PHASES),
    #  G119b (P18.12 part 2; FU-3206) - IVVA's CADENCE, the last of its triggers (decision 5: allowed, its switch OFF
    #  until the Owner turns it on): periodic, enqueued by the beat only when due (DUE below: auto_ivva AND
    #  auto_ivva_cadence on, and no cadence filed within IVVA_CADENCE days); never claimed by the beat (IVVA_KINDS); its
    #  runner, in the Owner's worker, only FILES the registered checks as runs (agentic_core/ivva/triggers.py)
    #  G130 (P18.18; FU-3232) - EACH ENTITY'S OWN IVVA (agentic_core/ivva/entity_ivva.py): one check of one entity,
    #  started by THAT entity's owner (or filed by a change while the entity's own switch, set by its owner in person, is
    #  on); runs as the entity's own ivva identity, read-only on its own records; under the Owner's auto_ivva, OFF; never
    #  claimed by the beat (IVVA_KINDS); no model (tokens None); no retry
    "ivva.entity_check": _kind("auto_ivva", "one check of one entity's own records, its owner's run, as its own ivva "
                               "identity (G130)", dict(_limits(_ivva_s("ivva.entity_check"), None, 0, 16), retries=0), phases=ALL_PHASES),
    "ivva.cadence": _kind("auto_ivva_cadence", "IVVA's cadence: files its registered checks as runs, nothing else "
                          "(G119b)", dict(_limits(_ivva_s("ivva.cadence"), None, 0, 16), retries=0), phases=ALL_PHASES, periodic=True),
    #  W2111 (merged round A06, P8.10) - the recovery lane: a recovery kind may use the reserve (admit() below); ATS's
    #  diagnosis (W2109) is registered here as ordinary work, refused the reserve. Both OFF, with no runner yet
    "ops.recover": _kind("auto_ops_recover", "a typed recovery action under a person's standing approval (W2111)",
                         _limits(300, None, 0, 16), phases=ALL_PHASES, recovery=True),
    "ops.diagnose": _kind("auto_ops_diagnose", "ATS's native diagnosis of an incident (W2109)",
                          _limits(600, 50000, 20, 16), phases=ALL_PHASES),
    #  W2114 (merged round G06, P8.13) - the daily local snapshot of the register's stores and the two chains, then its
    #  verification by a restore into an isolated copy; periodic, enqueued only when due (no snapshot yet this UK day);
    #  no model; its switch stays the Owner's, off until set (FU-2541)
    "ops.snapshot": _kind("auto_ops_snapshot", "the daily local snapshot of the stores, verified (W2114)",
                          _limits(1800, None, 0, 1024), phases=ALL_PHASES, periodic=True),
    #  W3103 (merged round G08, BM-02; P16.3) - one step of a customer's migration under its mandate: the runner reads
    #  the mandate, the person's approval and the approver's standing when it runs, never at enqueue
    #  (agentic_core/migration/execute.py); no model (tokens None); its switch the Owner's, off (P16.26's activation)
    "migration.step": _kind("auto_migration_step", "one step of a customer's migration, under its mandate (W3103)",
                            dict(_limits(900, None, 0, 256), retries=2), phases=ALL_PHASES),
    #  W2905 (MCP-A05, merged round G10; P14.7) - one outbound MCP call with side effects (S1-S3), its intent written
    #  first (agentic_core/mcp/perimeter.py); NO RETRY (retries 0: an expired lease abandons it, and the runner never
    #  dispatches an intent twice); no model (tokens None); its switch the Owner's, off: a person starts it
    "mcp_call": _kind("auto_mcp_call", "one outbound MCP call a person approved, dispatched at most once (W2905)",
                      dict(_limits(120, None, 1, 16), retries=0), phases=ALL_PHASES),
    #  W2913 (MCP-D01, merged round G23; P14.12) - one MCP task a PERSON started (agentic_core/mcp/tasks.py: its intent
    #  carries the person's start, or the runner refuses it); NO RETRY (retries 0; an outcome not known is never run
    #  again); no model (tokens None); its switch the Owner's, off
    "mcp_task": _kind("auto_mcp_task", "one MCP task a person started, dispatched at most once (W2913)",
                      dict(_limits(120, None, 1, 16), retries=0), phases=ALL_PHASES),
    #  W3304 (AP-05, merged round G19; P17.5) - the agent protocols' work, each admitted by agentic_core/interop/admit.py
    #  (the one admission order) and carrying its delegation id as its commission id. Every switch OFF. G86: a2a.task,
    #  agui.run and acp.turn have their runners (below); the others have none and fail "no runner registered". Attempts capped at 3 (retries 2); no exactly-once claim: a
    #  protocol's effects are keyed upserts. A revocation or a scoped stop cancels them (cancel(), below)
    "a2a.task": _kind("auto_a2a_task", "an A2A task a person's root delegation admits (W3307)",
                      dict(_limits(600, None, 20, 64), retries=2), phases=ALL_PHASES),
    "a2a.push": _kind("auto_a2a_push", "an A2A push notification to a loopback peer (W3309)",
                      dict(_limits(60, None, 1, 4), retries=2), phases=ALL_PHASES),
    "agui.run": _kind("auto_agui_run", "an AG-UI run (W3313)", dict(_limits(600, None, 20, 64), retries=2),
                      phases=ALL_PHASES),
    "acp.turn": _kind("auto_acp_turn", "an ACP session's turn (W3322)", dict(_limits(600, None, 20, 64), retries=2),
                      phases=ALL_PHASES),
    "commerce.op": _kind("auto_commerce_op", "an Agentic Commerce operation, synthetic money only (W3325)",
                         dict(_limits(120, None, 5, 16), retries=2), phases=ALL_PHASES),
    "ap2.flow": _kind("auto_ap2_flow", "an AP2 mandate flow on test trust roots (W3328)",
                      dict(_limits(120, None, 5, 16), retries=2), phases=ALL_PHASES),
}
#  W3304 - each protocol job kind's namespace in docs/PROTOCOL_REGISTER.json (the scoped stop reads it)
PROTOCOL_KINDS = {"a2a.task": "A2A", "a2a.push": "A2A", "agui.run": "AG_UI", "acp.turn": "ACP_CLIENT",
                  "commerce.op": "ACP_COMMERCE", "ap2.flow": "AP2"}
SWITCHES = tuple(sorted({k["switch"] for k in JOB_KINDS.values()}))
#  G111 (P18.5; FU-3125, FU-3126) - THE KINDS THAT RUN AS AN ENTITY'S SERVICE IDENTITY (agentic_core/auth/
#  entity_service.py): each job carries the identity's account id and its entity in its payload ("as", "vsb_id"); at its
#  claim and again before it runs, the identity is read from the users store whole and must be that entity's own and
#  live. A job without one, or naming another entity's, a person's or a revoked one, ends failed with the reason and
#  runs nothing (so a revocation stops the entity's jobs from their next claim). It runs as that identity (acting()):
#  every deciding writer refuses what it would decide.
IDENTITY_KINDS = ("entity.commission",)
#  G119a (P18.12) - THE KINDS THAT RUN AS THE PLATFORM'S IVVA IDENTITY, never claimed by the beat (on_beat below; the
#  Owner's command on a development machine runs them, and registers their runners): at the claim and before running,
#  agentic_core/ivva/agency.py job_refusal() reads the run's record (a person started it, and is still the Owner with
#  access) and the identity (the platform's ivva, live); a job a machine queued is ended with the reason and runs nothing
IVVA_KINDS = ("ivva.check", "ivva.request", "ivva.ingest", "ivva.cadence",      # G119b - and its cadence
              "ivva.entity_check")                                         # G130 - an entity's own
_LOCK = threading.Lock()                   # this process's own, inside the file lock every process takes


class JobStopped(Exception):
    """A running job stopped at a checkpoint: its reason is the failure's ("seconds", "tokens", "stopped by the
    Owner", "its lease is no longer held")."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


# ── where, when, who ─────────────────────────────────────────────────────────────────────────────────────────────
def jobs_dir() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path("jobs"))


def store_path() -> pathlib.Path:
    return jobs_dir().joinpath("jobs.jsonl")


def utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def iso(d: datetime.datetime) -> str:
    return d.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def instant(v: Any) -> datetime.datetime:
    """An instant WITH its offset, read as an instant in UTC (a clock read as text, or with no zone, is refused)."""
    if isinstance(v, datetime.datetime):
        d = v
    else:
        s = str(v)
        d = datetime.datetime.fromisoformat(s[:-1] + "+00:00" if s.endswith("Z") else s)
    if d.tzinfo is None:
        raise ValueError("an instant with no offset is not read")
    return d.astimezone(datetime.timezone.utc)


def this_holder() -> Dict[str, Any]:
    from agentic_core.ai.spend_ledger import _start_token
    pid = os.getpid()
    return {"host": socket.gethostname(), "pid": pid, "pid_start": _start_token(pid)}


def _same_holder(a: Any, b: Any) -> bool:
    return isinstance(a, dict) and isinstance(b, dict) and all(a.get(k) == b.get(k) for k in ("host", "pid",
                                                                                             "pid_start"))


def _alive(holder: Dict[str, Any]) -> bool:
    from agentic_core.ai.spend_ledger import _alive as _pid_alive
    return _pid_alive(holder.get("pid"), holder.get("pid_start"))


def per_beat() -> int:
    raw = os.environ.get(PER_BEAT_SETTING, "")
    try:
        n = int(raw) if raw.strip() else PER_BEAT_DEFAULT
    except ValueError:
        n = PER_BEAT_DEFAULT
    return max(0, min(PER_BEAT_MOST, n))


def free_mb() -> int:
    """What the data volume has free, in MB, less the floor of 1 GB (may be below 0)."""
    d = jobs_dir()
    d.mkdir(parents=True, exist_ok=True)
    return shutil.disk_usage(str(d)).free // (1024 * 1024) - DISK_FLOOR_MB


# ── the lock and the rows ────────────────────────────────────────────────────────────────────────────────────────
def _windows() -> bool:
    return os.name == "nt"


@contextmanager
def locked() -> Iterator[None]:
    """One file lock every process takes (this process's own lock inside it). Blocking; the OS releases it when its
    holder dies, so a killed holder never leaves it taken."""
    d = jobs_dir()
    d.mkdir(parents=True, exist_ok=True)
    with _LOCK:
        fd = os.open(str(d.joinpath("jobs.lock")), os.O_RDWR | os.O_CREAT, 0o600)
        try:
            if _windows():
                import msvcrt
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX)
            try:
                yield
            finally:
                if _windows():
                    import msvcrt
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def _pairs(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"the key {k!r} is given twice")
        out[k] = v
    return out


def _no_constant(name: str) -> Any:
    raise ValueError(f"{name} is not a number")


def read_rows(past_cap: bool = False) -> List[Dict[str, Any]]:
    """Every row, read whole and strictly. ValueError for a store this reader cannot read whole (a torn last line
    among them, or a store past the cap, unless the Owner's roll reads past it): then nothing is claimed."""
    p = store_path()
    cap = None if past_cap else STORE_CAP
    if not p.exists():
        return []
    if cap is not None and p.stat().st_size > cap:
        raise ValueError(f"the job store is larger than {cap // (1024 * 1024)} MB, so it is not read and nothing is "
                         "claimed or enqueued (failing closed): it rolls at 2 MB, so a roll could not keep up; the "
                         "Owner's python -m agentic_core.organism.jobs roll rolls it by hand")
    raw = p.read_bytes()
    if raw and not raw.endswith(b"\n"):
        raise ValueError("the job store's last line is torn (no newline): python -m agentic_core.organism.jobs repair")
    out = []
    for i, ln in enumerate(raw.decode("utf-8").split("\n")):
        if not ln.strip():
            continue
        row = json.loads(ln, object_pairs_hook=_pairs, parse_constant=_no_constant)
        if not isinstance(row, dict) or row.get("row") not in ROWS or not isinstance(row.get("job"), str):
            raise ValueError(f"line {i + 1} is not a job row")
        out.append(row)
    return out


def _append(row: Dict[str, Any]) -> None:
    fd = os.open(str(store_path()), os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_BINARY", 0), 0o600)
    try:
        os.write(fd, (json.dumps(row, sort_keys=True, ensure_ascii=True) + "\n").encode("utf-8"))
        os.fsync(fd)
    finally:
        os.close(fd)


#  G99 (FU-3008; W3446) - WHAT A ROLL MUST NOT FORGET: the tool calls given to the jobs a protocol delegation commissioned
#  (commission id "dlg-..."). The jobs' rows go to the history file; their units stay on the roll row, summed for each
#  delegation, so a delegation still live after a roll is never given its units again. A delegation stands at most 24
#  hours (interop/delegation.py MAX_HOURS), so a sum whose last job is older than GIVEN_KEEP belongs to an ended one.
GIVEN_KEEP = datetime.timedelta(hours=48)


def rolled_units(rows: List[Dict[str, Any]]) -> Dict[str, int]:
    """{delegation id: the tool calls given to its jobs that earlier rolls moved out}, from the roll rows held. A roll
    row carries what the rolls before it did, so only the last one is read. ValueError for one that is not whole."""
    last = next((r for r in reversed(rows) if r["row"] == "roll"), None)
    given = {} if last is None else last.get("given", {})
    if not isinstance(given, dict) or not all(
            isinstance(v, dict) and type(v.get("units")) is int and v["units"] >= 0 for v in given.values()):
        raise ValueError("a roll row's given units are not whole")
    return {k: v["units"] for k, v in given.items()}


def _given_after(rows: List[Dict[str, Any]], live: set, at: datetime.datetime) -> Dict[str, Dict[str, Any]]:
    """The roll row's `given`: the last roll's sums and those of the delegations' jobs this roll moves out."""
    rolled_units(rows)                                # a sum that is not whole rolls nothing
    last = next((r for r in reversed(rows) if r["row"] == "roll"), {})
    out = {k: dict(v) for k, v in last.get("given", {}).items()}
    for j in fold(rows).values():
        cid = j.get("commission_id")
        if j["id"] in live or not (isinstance(cid, str) and cid.startswith("dlg-")):
            continue
        was = out.get(cid) or {"units": 0, "last": ""}
        out[cid] = {"units": was["units"] + int((j.get("limits") or {}).get("tool_calls") or 0),
                    "last": max(str(was["last"]), str(j.get("enqueued_at") or ""))}
    return {k: v for k, v in out.items() if at - instant(v["last"]) <= GIVEN_KEEP}


def _roll_locked(rows: List[Dict[str, Any]], at: datetime.datetime, force: bool = False) -> List[Dict[str, Any]]:
    """Under the lock (N04's review): a store past ROLL_AT (or any, when forced) has its bytes copied whole into a
    dated history file beside it and is replaced by the rows of each job still queued or leased and a "roll" row.
    Not rolled when those rows alone would fill half of ROLL_AT (the cap then says so in time). Returns the rows the
    store now holds."""
    p = store_path()
    if not p.exists() or (not force and p.stat().st_size <= ROLL_AT):
        return rows
    live = {jid for jid, j in fold(rows).items() if j["state"] in ("queued", "leased")}
    kept = [r for r in rows if r["job"] in live]
    body = b"".join((json.dumps(r, sort_keys=True, ensure_ascii=True) + "\n").encode("utf-8") for r in kept)
    given = _given_after(rows, live, at)              # G99 (FU-3008) - the delegations' units, kept with the roll
    if not force and len(body) + len(json.dumps(given)) > ROLL_AT // 2:
        return rows
    raw = p.read_bytes()
    aside = p.with_name(f"jobs.history-{at.strftime('%Y%m%dT%H%M%S%fZ')}.jsonl")
    with open(aside, "xb") as fh:
        fh.write(raw)
        fh.flush()
        os.fsync(fh.fileno())
    row = {"row": "roll", "job": "-", "at": iso(at), "moved_to": aside.name, "bytes": len(raw), "rows": len(rows),
           "kept": len(kept), "given": given}
    tmp = p.with_name("jobs.jsonl.rolling")
    with open(tmp, "wb") as fh:
        fh.write(body + (json.dumps(row, sort_keys=True, ensure_ascii=True) + "\n").encode("utf-8"))
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, p)
    return kept + [row]


def roll(now: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    """The Owner's (python -m agentic_core.organism.jobs roll): the store rolled now, read past the cap. Nothing is
    deleted."""
    at = instant(now or utc_now())
    with locked():
        rows = read_rows(past_cap=True)
        after = _roll_locked(rows, at, force=True)
    return {"ok": True, "rows_before": len(rows), "rows_kept": len(after) - (1 if after and after[-1]["row"] == "roll"
                                                                             else 0),
            "moved_to": after[-1].get("moved_to") if after and after[-1]["row"] == "roll" else None}


def fold(rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Each job's state from its rows, in order. A row that does not follow from the state it meets changes nothing."""
    jobs: Dict[str, Dict[str, Any]] = {}
    for n, r in enumerate(rows):
        jid, kind = r["job"], r["row"]
        if kind == "enqueue":
            if jid not in jobs:
                jobs[jid] = {"id": jid, "kind": r.get("kind"), "commission_id": r.get("commission_id"),
                             "limits": r.get("limits") or {}, "state": "queued", "lease": None, "attempts": 0,
                             "result": None, "reason": None, "held": None, "enqueued_at": r.get("at"), "order": n,
                             "payload": r.get("payload")}
            continue
        j = jobs.get(jid)
        if j is None:
            continue
        if kind == "claim" and j["state"] == "queued":
            j.update(state="leased", attempts=r.get("attempt", j["attempts"] + 1), held=None,
                     lease={"holder": r.get("holder"), "expires_at": r.get("expires_at"), "claimed_at": r.get("at"),
                            "attempt": r.get("attempt")})
        elif kind == "renew" and j["state"] == "leased":
            j["lease"] = {**(j["lease"] or {}), "expires_at": r.get("expires_at")}
        elif kind in ("finish", "fail") and j["state"] == "leased":
            j.update(state="done" if kind == "finish" else "failed", result=r.get("result"), reason=r.get("reason"),
                     ended_at=r.get("at"), lease=None)
        elif kind == "expire" and j["state"] == "leased":
            j.update(state=r.get("to"), reason=r.get("reason"), lease=None,
                     **({"ended_at": r.get("at")} if r.get("to") == "abandoned" else {}))
        elif kind == "held" and j["state"] == "queued":
            j["held"] = r.get("reason")
        elif kind == "cancel" and j["state"] in ("queued", "leased"):
            #  W3304 - a revocation or a scoped stop: the job ends failed, whoever holds its lease (the holder's next
            #  renew or finish is refused: it no longer holds a lease)
            j.update(state="failed", reason=r.get("reason"), ended_at=r.get("at"), lease=None, held=None)
    return jobs


# ── the moves ────────────────────────────────────────────────────────────────────────────────────────────────────
PAYLOAD_CAP = 512


def _payload(payload: Any) -> Optional[Dict[str, Any]]:
    """G59 (FU-2540, FU-2471) - a job's payload: ids and typed values only (a string of at most 120 characters, a whole
    number, a truth value, or one level of them), at most PAYLOAD_CAP bytes as JSON. Nothing else is taken."""
    if payload is None:
        return None
    if not isinstance(payload, dict):
        raise ValueError("a job's payload is named values")

    def ok(v: Any, depth: int) -> bool:
        if v is None or type(v) in (bool, int):
            return True
        if isinstance(v, str):
            return len(v) <= 120
        if isinstance(v, dict) and depth == 0:
            return all(isinstance(k, str) and ok(x, 1) for k, x in v.items())
        return False
    if not all(isinstance(k, str) and len(k) <= 40 and ok(v, 0) for k, v in payload.items()):
        raise ValueError("a job's payload holds ids and typed values only")
    if len(json.dumps(payload, sort_keys=True)) > PAYLOAD_CAP:
        raise ValueError(f"a job's payload is at most {PAYLOAD_CAP} bytes")
    return dict(payload)


def enqueue(kind: str, commission_id: Optional[str] = None, limits: Optional[Dict[str, Any]] = None,
            now: Optional[datetime.datetime] = None, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """A job of a registered kind, queued. Its limits are the kind's, with any given here that are whole numbers; its
    payload (G59) ids and typed values only."""
    if kind not in JOB_KINDS:
        raise ValueError(f"{kind!r} is not a registered job kind")
    payload = _payload(payload)
    lim = dict(JOB_KINDS[kind]["limits"])
    for k, v in (limits or {}).items():
        if k not in LIMIT_KEYS:
            raise ValueError(f"{k!r} is not a job limit")
        if k == "reservation_id":
            lim[k] = None if v is None else str(v)[:80]
        elif k == "tokens" and v is None:
            lim[k] = None
        elif type(v) is int and v >= 0:
            lim[k] = v
        else:
            raise ValueError(f"the limit {k} is not a whole number")
    at = instant(now or utc_now())
    row = {"row": "enqueue", "job": "job-" + uuid.uuid4().hex[:16], "at": iso(at), "kind": kind,
           "commission_id": None if commission_id is None else str(commission_id)[:80], "limits": lim}
    if payload is not None:
        row["payload"] = payload
    with locked():
        _roll_locked(read_rows(), at)                 # a store that cannot be read whole takes no row
        _append(row)
    return fold([row])[row["job"]]


def enqueue_many(kind: str, items: List[Dict[str, Any]], within: Callable[[List[Dict[str, Any]]], List[Any]],
                 now: Optional[datetime.datetime] = None) -> List[Dict[str, Any]]:
    """G145 (P18.4 clause 1) - several jobs of one kind queued with ONE read of the store, and `within` called with them
    while the lock is still held, so no claim meets a job before the records that name it are written (role_run.
    open_on_order: a scope's duties opened in one pass). `within` returns, in order, None for a job kept or the reason
    it is not, and that job is ended there, never run; when it raises, every job of the batch is. It takes no job lock."""
    if kind not in JOB_KINDS:
        raise ValueError(f"{kind!r} is not a registered job kind")
    at = instant(now or utc_now())
    rows = []
    for it in items:
        lim = dict(JOB_KINDS[kind]["limits"])
        if type(it.get("tokens")) is int and it["tokens"] >= 0:
            lim["tokens"] = it["tokens"]
        rows.append({"row": "enqueue", "job": "job-" + uuid.uuid4().hex[:16], "at": iso(at), "kind": kind,
                     "commission_id": str(it["commission_id"])[:80], "limits": lim, "payload": _payload(it["payload"])})
    if not rows:
        return []
    with locked():
        _roll_locked(read_rows(), at)
        for r in rows:
            _append(r)
        folded = fold(rows)
        jobs = [folded[r["job"]] for r in rows]
        try:
            whys = list(within(jobs))
        except Exception as e:                          # noqa: BLE001 - said on each job; none of them runs
            for r in rows:
                _append({"row": "cancel", "job": r["job"], "at": iso(at),
                         "reason": f"refused: its records were not written ({type(e).__name__})"})
            raise
        for r, why in zip(rows, whys):
            if why:
                _append({"row": "cancel", "job": r["job"], "at": iso(at), "reason": f"refused: {why}"})
    return [j for j, why in zip(jobs, whys) if not why]


def _expire(j: Dict[str, Any], at: datetime.datetime, why: str) -> Dict[str, Any]:
    retries = j["limits"].get("retries", 1)
    retries = retries if type(retries) is int and retries >= 0 else 1
    again = j["attempts"] <= retries
    return {"row": "expire", "job": j["id"], "at": iso(at), "to": "queued" if again else "abandoned",
            "reason": (f"{why}; re-queued (attempt {j['attempts']} of {retries + 1})" if again else
                       f"{why}; abandoned after {j['attempts']} attempt(s), its retries ({retries}) spent")}


def _expire_due(rows: List[Dict[str, Any]], at: datetime.datetime) -> List[Dict[str, Any]]:
    made = []
    for j in fold(rows).values():
        if j["state"] == "leased" and instant((j["lease"] or {}).get("expires_at")) <= at:
            made.append(_expire(j, at, f"its lease expired at {(j['lease'] or {}).get('expires_at')} with no finish "
                                       f"(holder {json.dumps((j['lease'] or {}).get('holder'), sort_keys=True)})"))
    for r in made:
        _append(r)
        rows.append(r)
    return made


def expired_leases(now: Optional[datetime.datetime] = None) -> List[str]:
    """W2110 (P8.9, lock.release_expired's precondition and check) - the jobs whose lease is past its expiry, read now
    under the lock; a live lease is never among them."""
    at = instant(now or utc_now())
    with locked():
        return [j["id"] for j in fold(read_rows()).values()
                if j["state"] == "leased" and instant((j["lease"] or {}).get("expires_at")) <= at]


def release_expired(now: Optional[datetime.datetime] = None) -> List[str]:
    """W2110 (P8.9) - the typed action lock.release_expired: each lease past its expiry re-queued once, then abandoned,
    exactly as claim() does first (nothing else is released). Returns the job ids."""
    at = instant(now or utc_now())
    with locked():
        return [r["job"] for r in _expire_due(read_rows(), at)]


def sweep_dead_holders(now: Optional[datetime.datetime] = None) -> List[str]:
    """On start: every lease held by a process of THIS host that is no longer alive is expired at once (re-queued
    once, then abandoned), whatever its expiry says. Returns the job ids."""
    at = instant(now or utc_now())
    host = socket.gethostname()
    with locked():
        rows = read_rows()
        made = []
        for j in fold(rows).values():
            h = (j["lease"] or {}).get("holder") or {}
            if j["state"] == "leased" and h.get("host") == host and not _alive(h):
                made.append(_expire(j, at, f"its holder (process {h.get('pid')} on this host) is not alive at the "
                                           "start"))
        for r in made:
            _append(r)
    return [r["job"] for r in made]


def _switch_on(switch: str) -> bool:
    from agentic_core.organism.heartbeat import heartbeat
    return heartbeat.job_switch(switch)


def claim(kinds: Iterable[str], now: Optional[datetime.datetime] = None, *, phase: Optional[str] = None,
          switch_on: Optional[Callable[[str], bool]] = None,
          holder: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """The oldest claimable queued job of these kinds, leased to this holder, or None. Everything under the lock.
    switch_on(switch name) says whether a kind's switch is on (the heartbeat's, by default)."""
    want = [k for k in kinds if k in JOB_KINDS]
    if not want:
        return None
    on = switch_on or _switch_on
    who = holder or this_holder()
    with locked():
        at = instant(now or utc_now())
        rows = _roll_locked(read_rows(), at)
        _expire_due(rows, at)
        queued = sorted((j for j in fold(rows).values() if j["state"] == "queued" and j["kind"] in want),
                        key=lambda j: j["order"])
        stopped = None
        room = None
        admitted = None
        for j in queued:
            k = JOB_KINDS[j["kind"]]
            if not on(k["switch"]):
                continue                             # never claimed with its switch off; nothing written
            if (j.get("payload") or {}).get("standing_order") and not on("auto_role_duties"):
                continue                             # G145 review 1 - opened on a standing order: that switch holds it too
            if phase is not None and phase not in k["phases"]:
                continue
            if j["kind"] == "acp.turn":
                #  G149 (FU-3067) - a turn runs only where its prompt is held: left queued for that process, not claimed
                #  here to be refused with its person's single-use delegation spent
                from agentic_core.interop.acp_client import cascade as _c3067
                if _c3067.held_elsewhere(j, at):
                    continue
            if j["kind"] in IDENTITY_KINDS:
                from agentic_core.auth import entity_service as _es111
                refused, _acct111 = _es111.job_refusal(j)
                if refused:                          # G111 - ended at its claim, with the reason; never run
                    row = {"row": "cancel", "job": j["id"], "at": iso(at), "reason": refused}
                    _append(row)
                    rows.append(row)
                    continue
                #  G110a (P18.4; FU-3150) - a seat's run is admitted again at its claim: the role's state now (latent,
                #  or pooled beyond its bounds, runs nothing), its permission and its budget (agentic_core/org/
                #  role_run.py). Refused: ended with the reason, never run.
                from agentic_core.org import role_run as _rr110
                refused = _rr110.job_refusal(j)
                if refused:
                    row = {"row": "cancel", "job": j["id"], "at": iso(at), "reason": refused}
                    _append(row)
                    rows.append(row)
                    continue
            if j["kind"] in IVVA_KINDS:
                from agentic_core.ivva import agency as _iv119
                refused, _acct119 = _iv119.job_refusal(j)
                if refused:                          # G119a - ended at its claim, with the reason; never run
                    row = {"row": "cancel", "job": j["id"], "at": iso(at), "reason": refused}
                    _append(row)
                    rows.append(row)
                    continue
            why = None
            if k["loop"]:
                if stopped is None:
                    from agentic_core.organism import loop_stop
                    stopped = loop_stop.stopped()
                if stopped:
                    why = "held: the loop is stopped by the Owner"
            if why is None:
                #  W2111 - an ordinary job is held while the ordinary share of the work budget's window is spent, and a
                #  recovery job once the window is spent whole (review 1: admit()'s answer depends only on whether
                #  the kind is a recovery kind, so it is read once for each)
                if admitted is None:
                    admitted = {}
                rk = bool(k["recovery"])
                if rk not in admitted:
                    admitted[rk] = admit(j["kind"])
                if not admitted[rk]["admitted"]:
                    why = "held: " + str(admitted[rk]["reason"])
            if why is None:
                if room is None:
                    room = free_mb()
                need = j["limits"].get("disk_mb") or 0
                if need > room:
                    why = (f"held: it needs {need} MB of disk, more than the data volume has free above its floor "
                           f"of {DISK_FLOOR_MB} MB")
            if why is not None:
                #  recorded once per reason: the figure that varies (what was free) is said after it, never compared
                if not str(j["held"] or "").startswith(why):
                    said = why + (f" ({room} MB was free)" if room is not None and why.startswith("held: it needs")
                                  else "")
                    _append({"row": "held", "job": j["id"], "at": iso(at), "reason": said})
                continue
            secs = j["limits"].get("seconds") or 0
            row = {"row": "claim", "job": j["id"], "at": iso(at), "holder": who, "attempt": j["attempts"] + 1,
                   "expires_at": iso(at + datetime.timedelta(seconds=secs + LEASE_MARGIN_SECONDS))}
            _append(row)
            rows.append(row)
            return fold(rows)[j["id"]]
    return None


#  W2111 (merged round A06, P8.10) - THE RECOVERY RESERVE. A stated share of the work budget's window
#  (WS_RECOVERY_RESERVE_SHARE, recommended 0.10, at most 0.5) and ONE admission slot are held for kinds marked recovery.
#  admit(kind): with the budget off nothing is held (it gates nothing, as the Owner ruled), so every kind is admitted on
#  the ordinary lane; on, ordinary work (diagnosis, every kind not marked recovery, and any name not registered here) is
#  admitted while the window's spent share is below 1 - the reserve, and a recovery kind past that, through the
#  reserve, until the window is spent whole. A budget that cannot be read admits nothing. The reserve is a share of the
#  budget's own window, so a reserve unused returns at the window's end and nothing is lost. claim() reads the same
#  rule: an ordinary job is held while the ordinary share is spent, and a recovery job once the window is spent
#  whole. reserve_slot(): the one slot, held by the process that took it (a lock file beside the store naming its
#  holder; a holder no longer alive on this host is let go).
RESERVE_SETTING = "WS_RECOVERY_RESERVE_SHARE"
RESERVE_DEFAULT, RESERVE_MOST = 0.10, 0.5
SLOT_NAME = "recovery_slot.json"


class SlotTaken(Exception):
    """The reserve's one slot is held by another recovery run."""


def reserve_share() -> Tuple[float, str]:
    raw = (os.environ.get(RESERVE_SETTING) or "").strip()
    try:
        v = float(raw)
    except ValueError:
        v = -1.0
    if 0.0 < v <= RESERVE_MOST:
        return v, f"the server's setting {RESERVE_SETTING}"
    return RESERVE_DEFAULT, (f"the recommended {RESERVE_DEFAULT:g} (the setting {RESERVE_SETTING} is not set to a "
                             f"share above 0 and at most {RESERVE_MOST:g})")


def is_recovery(kind: Any) -> bool:
    return bool(isinstance(kind, str) and JOB_KINDS.get(kind, {}).get("recovery"))


def admit(kind: Any) -> Dict[str, Any]:
    """Whether work of this kind is admitted now, and on which lane: {admitted, lane ("ordinary" | "reserve" | None),
    reason, basis}."""
    from agentic_core.molecular import work_budget
    share, share_basis = reserve_share()
    try:
        g = work_budget.gate()
        incomplete = work_budget.state().get("store_incomplete") if g.get("enabled") else None
    except Exception as exc:                            # noqa: BLE001 - said, never read as room
        g, incomplete = {"enabled": True, "fraction_spent": None}, f"{exc.__class__.__name__}"
    if not g.get("enabled"):
        return {"admitted": True, "lane": "ordinary", "reason": None,
                "basis": "the work budget is off, so it holds nothing and the reserve holds nothing back"}
    frac = g.get("fraction_spent")
    if frac is None or incomplete:
        return {"admitted": False, "lane": None,
                "reason": f"the work budget could not be read ({incomplete or g.get('reason')})",
                "basis": "an unreadable budget is not an available one, so nothing is admitted"}
    frac = float(frac)
    chain = g.get("chain_fraction_spent")
    used = max(frac, float(chain)) if chain is not None else frac
    said = f"the reserve is {share:.0%} of the window ({share_basis}); {used:.0%} of the window is spent"
    if used < 1.0 - share:
        return {"admitted": True, "lane": "ordinary", "reason": None, "basis": said}
    if not is_recovery(kind):
        return {"admitted": False, "lane": None, "basis": said,
                "reason": (f"the ordinary share of the work budget's window is spent; what is left is the recovery "
                           f"reserve, which only a recovery kind may use ({kind!s:.60} is not one)")}
    if used >= 1.0:
        return {"admitted": False, "lane": None, "basis": said,
                "reason": "the work budget's window is spent whole, the recovery reserve with it"}
    return {"admitted": True, "lane": "reserve", "reason": None, "basis": said + "; admitted through the reserve"}


def _slot_path() -> pathlib.Path:
    return jobs_dir() / SLOT_NAME


@contextmanager
def reserve_slot(take: bool = True) -> Iterator[None]:
    """The reserve's one admission slot, held for the body (no-op when take is False)."""
    if not take:
        yield
        return
    p = _slot_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    me = this_holder()
    for _ in range(2):
        try:
            fd = os.open(str(p), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            try:
                held = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                held = None
            if isinstance(held, dict) and held.get("host") == me.get("host") and not _alive(held):
                try:
                    p.unlink()
                except FileNotFoundError:
                    pass
                continue
            raise SlotTaken("the recovery reserve's one slot is held by another recovery run") from None
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(me, f)
        break
    else:
        raise SlotTaken("the recovery reserve's one slot could not be taken")
    try:
        yield
    finally:
        try:
            p.unlink()
        except FileNotFoundError:
            pass


def reserve_reading() -> Dict[str, Any]:
    share, basis = reserve_share()
    return {"share": share, "share_basis": basis, "slots": 1, "slot_held": _slot_path().exists(),
            "recovery_kinds": sorted(k for k, v in JOB_KINDS.items() if v["recovery"]),
            "basis": ("held for kinds marked recovery only; diagnosis and every other kind are refused it; an unused "
                      "reserve returns at the work budget window's end")}


def _holder_move(job_id: str, holder: Dict[str, Any], attempt: Any, row: Dict[str, Any],
                 now: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    """renew, finish or fail: only the lease's own holder, on the attempt it claimed, while it is leased."""
    with locked():
        at = instant(now or utc_now())
        rows = read_rows()
        _expire_due(rows, at)
        j = fold(rows).get(job_id)
        if j is None:
            return {"ok": False, "why": "no job by that id"}
        lease = j["lease"] or {}
        if j["state"] != "leased" or not _same_holder(lease.get("holder"), holder) or lease.get("attempt") != attempt:
            return {"ok": False, "why": f"its lease is not this holder's (the job is {j['state']})", "job": j}
        row = {**row, "job": job_id, "at": iso(at)}
        if row["row"] == "renew":
            secs = j["limits"].get("seconds") or 0
            row["expires_at"] = iso(at + datetime.timedelta(seconds=secs + LEASE_MARGIN_SECONDS))
        _append(row)
        rows.append(row)
        return {"ok": True, "job": fold(rows)[job_id]}


def renew(job: Dict[str, Any], holder: Optional[Dict[str, Any]] = None, now=None) -> Dict[str, Any]:
    return _holder_move(job["id"], holder or this_holder(), (job.get("lease") or {}).get("attempt"),
                        {"row": "renew"}, now)


def finish(job: Dict[str, Any], result: Any = None, holder: Optional[Dict[str, Any]] = None, now=None) -> Dict[str, Any]:
    return _holder_move(job["id"], holder or this_holder(), (job.get("lease") or {}).get("attempt"),
                        {"row": "finish", "result": None if result is None else str(result)[:300]}, now)


def fail(job: Dict[str, Any], reason: str, holder: Optional[Dict[str, Any]] = None, now=None) -> Dict[str, Any]:
    return _holder_move(job["id"], holder or this_holder(), (job.get("lease") or {}).get("attempt"),
                        {"row": "fail", "reason": str(reason or "no reason given")[:300]}, now)


def cancel(job_ids: Iterable[str], reason: str, now: Optional[datetime.datetime] = None) -> List[str]:
    """W3304 (AP-05) - end these jobs at once, queued or leased (a revoked delegation or a scoped stop): one "cancel" row
    each, under the lock, the job then failed with CANCELLED + the reason. A job already ended is left as it is.
    Returns the ids cancelled."""
    want = {str(j) for j in job_ids}
    if not want:
        return []
    at = instant(now or utc_now())
    out: List[str] = []
    with locked():
        rows = read_rows()
        for j in fold(rows).values():
            if j["id"] in want and j["state"] in ("queued", "leased"):
                _append({"row": "cancel", "job": j["id"], "at": iso(at),
                         "reason": (CANCELLED + str(reason or "no reason given"))[:300]})
                out.append(j["id"])
    return out


def listing(limit: int = 200) -> Dict[str, Any]:
    """The jobs and their leases, newest first, with a count by state. ValueError for a store not read whole."""
    with locked():
        rows = read_rows()
    jobs = sorted(fold(rows).values(), key=lambda j: j["order"], reverse=True)
    counts = {s: 0 for s in STATES}
    for j in jobs:
        counts[j["state"]] = counts.get(j["state"], 0) + 1
    return {"jobs": [{k: v for k, v in j.items() if k != "order"} for j in jobs[:max(0, int(limit))]],
            "counts": counts, "rows": len(rows)}


def repair(now: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    """The Owner's: a last line torn by a crash is moved, byte for byte, into a dated file beside the store, the store
    is cut back to its last whole line, and the move is recorded as a row. Nothing is deleted."""
    at = instant(now or utc_now())
    with locked():
        p = store_path()
        raw = p.read_bytes() if p.exists() else b""
        if not raw or raw.endswith(b"\n"):
            return {"ok": True, "repaired": False, "why": "the last line is whole, so nothing to repair"}
        cut = raw.rfind(b"\n") + 1
        aside = p.with_name(f"jobs.torn-{at.strftime('%Y%m%dT%H%M%S%fZ')}.jsonl")
        with open(aside, "xb") as fh:
            fh.write(raw[cut:])
            fh.flush()
            os.fsync(fh.fileno())
        with open(p, "r+b") as fh:
            fh.truncate(cut)
            fh.flush()
            os.fsync(fh.fileno())
        _append({"row": "repair", "job": "-", "at": iso(at), "moved_to": aside.name, "bytes": len(raw) - cut})
    return {"ok": True, "repaired": True, "moved_to": aside.name}


# ── running ──────────────────────────────────────────────────────────────────────────────────────────────────────
def _budget_tokens() -> Optional[Tuple[Any, int]]:
    """The work budget's window and the tokens counted in it, or None when it cannot be read."""
    try:
        from agentic_core.config import read_json_strict
        from agentic_core.molecular import work_budget
        rec = read_json_strict(work_budget._store(), None, expect=dict) or {}
        t = rec.get("tokens_spent")
        return rec.get("window_started"), (int(t) if isinstance(t, int) else 0)
    except Exception:                               # noqa: BLE001 - an unread budget is said by the check below
        return None


class Checkpoint:
    """What a runner calls between its steps: the stop, the tokens and the lease, read NOW."""

    def __init__(self, job: Dict[str, Any], holder: Dict[str, Any]):
        self.job, self.holder = job, holder
        self.loop = bool(JOB_KINDS.get(job["kind"], {}).get("loop"))
        self.tokens_reported = 0
        self.tool_calls = 0
        self._seen = _budget_tokens()
        self._counted = 0

    def tokens_used(self) -> int:
        """The larger of the runner's own count and the work budget's tokens counted since the job started (the
        platform's, so it may over-read, never under-read what was seen). The budget starts a new window every few
        hours (molecular/work_budget.py): a new window's tokens are all counted, never read as a fall (N04's review)."""
        now = _budget_tokens()
        if now is not None and self._seen is not None:
            self._counted += max(0, now[1] - self._seen[1]) if now[0] == self._seen[0] else max(0, now[1])
        if now is not None:
            self._seen = now
        return max(int(self.tokens_reported), int(self._counted))

    def __call__(self, tokens: int = 0, tool_calls: int = 0) -> None:
        self.tokens_reported += max(0, int(tokens or 0))
        self.tool_calls += max(0, int(tool_calls or 0))
        if self.loop:
            from agentic_core.organism import loop_stop
            if loop_stop.stopped():
                raise JobStopped(STOPPED)
        lim = self.job["limits"]
        if lim.get("tokens") is not None and self.tokens_used() > lim["tokens"]:
            raise JobStopped("tokens")
        if lim.get("tool_calls") is not None and self.tool_calls > lim["tool_calls"]:
            raise JobStopped("tool_calls")
        if self.job.get("kind") in PROTOCOL_KINDS:
            #  W3303 (AP-04) - a protocol job's delegation chain and its stop read at EVERY checkpoint, never cached
            from agentic_core.interop import delegation as _d3303
            why = _d3303.job_refusal(self.job)
            if why:
                raise JobStopped(why)
        lease = self.job.get("lease") or {}
        left = instant(lease.get("expires_at")) - utc_now() if lease.get("expires_at") else None
        if left is not None and left.total_seconds() < LEASE_MARGIN_SECONDS:
            got = renew(self.job, self.holder)
            if not got["ok"]:
                raise JobStopped("its lease is no longer held")
            self.job = got["job"]


async def _observe(job: Dict[str, Any], check: Checkpoint) -> str:
    from agentic_core.ops import observations
    out = await observations.observe_on_beat()
    return f"ops_observations.json: {str((out or {}).get('written', 'written'))[:40]}"


async def _sandbox_build(job: Dict[str, Any], check: Checkpoint) -> str:
    #  W2008 (P7.8) - the loop's sandbox (agentic_core/sandbox/runner.py): refused off a worker and on the release
    #  machine; the job's kept specification is built in a temporary copy that is removed whatever happens
    from agentic_core.sandbox import runner as _sbx2008
    return await _sbx2008.run_job(job, check)


async def _loop_verify(job: Dict[str, Any], check: Checkpoint) -> str:
    #  W2010 (P7.10; merged round G07) - the round verifier (agentic_core/sandbox/verifier.py): the guard red on the base
    #  and green applied, every blind red and the register's checks, in two sandbox copies removed whatever happens
    from agentic_core.sandbox import verifier as _v2010
    return await _v2010.run_job(job, check)


async def _loop_replay(job: Dict[str, Any], check: Checkpoint) -> str:
    #  W2011 (P7.11; merged round G07) - a pre-registered replay of the landed defects (agentic_core/sandbox/replay.py)
    from agentic_core.sandbox import replay as _r2011
    return await _r2011.run_job(job, check)


#  the runners: a kind with none here fails "no runner registered" and runs nothing
async def _migration_step(job: Dict[str, Any], check: Checkpoint) -> str:
    #  W3103 (merged round G08, BM-02) - authority is read here, at execution (agentic_core/migration/execute.py)
    from agentic_core.migration import execute as _mx3103
    return await _mx3103.run_job(job, check)


async def _mcp_call(job: Dict[str, Any], check: Checkpoint) -> str:
    #  W2905 (merged round G10) - the intent is read, re-admitted and dispatched at most once (agentic_core/mcp/
    #  perimeter.py run_intent); its end is the intent's state, never a retry
    from agentic_core.mcp import perimeter as _mcp2905
    check()
    out = await asyncio.to_thread(_mcp2905.run_intent, job.get("commission_id"))
    return f"{out.get('id')}: {out.get('state')}"


async def _mcp_task(job: Dict[str, Any], check: Checkpoint) -> str:
    #  W2913 (merged round G23) - a task's intent: refused unless a person started it; dispatched at most once
    from agentic_core.mcp import tasks as _mcp2913
    check()
    out = await asyncio.to_thread(_mcp2913.run, job.get("commission_id"))
    return f"{out.get('id')}: {out.get('state')}"


RUNNERS: Dict[str, Callable[..., Any]] = {"ops.observe": _observe, "loop_sandbox_build": _sandbox_build,
                                          "loop_verify": _loop_verify, "loop_replay": _loop_replay,
                                          "migration.step": _migration_step, "mcp_call": _mcp_call,
                                          "mcp_task": _mcp_task}


async def _morning_brief(job: Dict[str, Any], check: Checkpoint) -> str:
    #  W2105 (merged round A03, P8.6) - the Owner's morning brief (agentic_core/ops/brief.py): written once a UK day
    #  after the set time, from records only, with its one notice; no model
    from agentic_core.ops import brief as _brief2105
    return await asyncio.to_thread(_brief2105.run_due)


def _brief_due() -> bool:
    from agentic_core.ops import brief as _brief2105
    return _brief2105.due()


RUNNERS["ops.morning_brief"] = _morning_brief


async def _snapshot(job: Dict[str, Any], check: Checkpoint) -> str:
    #  W2114 (merged round G06, P8.13) - the daily local snapshot (agentic_core/ops/snapshots.py), then its verification
    from agentic_core.ops import snapshots as _snp2114
    return await asyncio.to_thread(_snp2114.run_due)


def _snapshot_due() -> bool:
    from agentic_core.ops import snapshots as _snp2114
    return _snp2114.due()


async def _diagnose(job: Dict[str, Any], check: Checkpoint) -> str:
    #  W2109 (merged round G06, P8.8) - a native diagnosis of the incident the job names (agentic_core/ops/diagnosis.py)
    from agentic_core.ops import diagnosis as _dgn2109
    return await _dgn2109.run_job(job, check)


RUNNERS["ops.snapshot"] = _snapshot
RUNNERS["ops.diagnose"] = _diagnose


async def _science_compute(job: Dict[str, Any], check: Checkpoint) -> str:
    #  W2318 (merged round G15, P10.20 cl 3) - a queued long science computation (agentic_core/science/runs.py): run in
    #  its contained child under the long envelope; the job's stop or the run's cancellation ends the child
    from agentic_core.science import runs as _runs2318
    return await _runs2318.run_job(job, check)


RUNNERS["science_compute"] = _science_compute


async def _science_observe(job: Dict[str, Any], check: Checkpoint) -> str:
    #  G33 (W2323, P10.17 cl 2) - the due Observatory topics (agentic_core/science/observatory.py), each run once at the
    #  scheduled priority as its owner; the switch is read again before anything runs
    from agentic_core.science import observatory as _obs2323
    return await _obs2323.run_job(job, check)


def _observe_due() -> bool:
    from agentic_core.science import observatory as _obs2323
    return _obs2323.due()


RUNNERS["science_observe"] = _science_observe


async def _recover(job: Dict[str, Any], check: Checkpoint) -> str:
    #  W2110 (P8.9; merged round G59; FU-2471) - one typed recovery action the payload names, through the one runner
    #  (agentic_core/ops/run.py), which hands it to W2111's gate: nothing runs without a person's standing approval
    from agentic_core.ops import run as _run2110
    check()
    return await _run2110.run_job(job, check)


RUNNERS["ops.recover"] = _recover


async def _org_observation(job: Dict[str, Any], check: Checkpoint) -> str:
    #  FU-2717 (merged round G59; P9.13) - the AI CEO's observations, for each entity, on the job store's schedule
    from agentic_core.org import observations as _obs2215
    return await asyncio.to_thread(_obs2215.scheduled, check)


def _org_observation_due() -> bool:
    from agentic_core.org import observations as _obs2215
    return _obs2215.scheduled_due()


async def _digest(job: Dict[str, Any], check: Checkpoint) -> str:
    #  FU-2278 (merged round G59) - every person's digest gathered at their time (agentic_core/notifications.py)
    from agentic_core import notifications as _n2278
    out = await asyncio.to_thread(_n2278.gather_all)
    return f"{out['files']} file(s) read, {out['changed']} settled, {out['unreadable']} unreadable"


def _digest_due() -> bool:
    from agentic_core import notifications as _n2278
    return _n2278.gather_due()


async def _entity_commission(job: Dict[str, Any], check: Checkpoint) -> str:
    #  FU-2623 (merged round G59) - an entity's commission composed on the native floor over its own records only
    from agentic_core.api import commissions as _c2623
    check()
    from agentic_core.org import role_run as _rr110
    if _rr110.is_seat_job(job):
        #  G110a (FU-3151) - a seat's run: the same composition, its draft recorded on the assignment with provenance
        return await asyncio.to_thread(_rr110.run_job, job)
    return await asyncio.to_thread(_c2623.run_entity_job, job)


async def _role_duties(job: Dict[str, Any], check: Checkpoint) -> str:
    #  G110b (P18.4) - the due standing duties filed as assignments, only while auto_role_duties is on (its claim)
    from agentic_core.org import role_duties as _rd110
    return await asyncio.to_thread(_rd110.scheduled, check)


def _role_duties_due() -> bool:
    from agentic_core.org import role_duties as _rd110
    return _rd110.any_due()


#  G86 (FU-2851, FU-2881, FU-2999) - the agent protocols' runners: each finds its admitted act by the delegation its job
#  names, revalidates it through interop/admit.py before every side effect and keeps inside its chain's ceilings
async def _a2a_task(job: Dict[str, Any], check: Checkpoint) -> str:
    from agentic_core.interop.a2a import tasks as _t2851
    return await _t2851.run_job(job, check)


async def _agui_run(job: Dict[str, Any], check: Checkpoint) -> str:
    from agentic_core.interop.agui import remote as _r2881
    return await _r2881.run_job(job, check)


async def _acp_turn(job: Dict[str, Any], check: Checkpoint) -> str:
    from agentic_core.interop.acp_client import cascade as _c2999
    return await _c2999.run_job(job, check)


RUNNERS["a2a.task"] = _a2a_task
RUNNERS["agui.run"] = _agui_run
RUNNERS["acp.turn"] = _acp_turn
RUNNERS["organisation_observation"] = _org_observation
RUNNERS["notifications.digest"] = _digest
RUNNERS["entity.commission"] = _entity_commission
RUNNERS["org.role_duties"] = _role_duties
#  W2105 - a periodic kind named here is enqueued only when its due() says so (one that raises is not due)
DUE: Dict[str, Callable[[], bool]] = {"ops.morning_brief": _brief_due, "ops.snapshot": _snapshot_due,
                                      "science_observe": _observe_due,
                                      "organisation_observation": _org_observation_due,
                                      "notifications.digest": _digest_due,
                                      "org.role_duties": _role_duties_due,
                                      "ivva.cadence": lambda: __import__("agentic_core.ivva.triggers",
                                                                         fromlist=["cadence_due"]).cadence_due()}


#  FU-2540 (merged round G59; P8.8, P2.40) - A KIND THE BEAT FEEDS, with its switch on: each payload its feeder names
#  now that no job of the kind already carries (queued, leased or ended: once each) is enqueued, one job per payload.
#  ops.diagnose: one job per incident whose latest diagnosis reads "cause not established" with no native model asked
#  yet, the payload naming the incident's id (and the diagnosis it answers) only. Nothing is fed with the switch off.
def _diagnose_feed() -> List[Dict[str, Any]]:
    from agentic_core.ops import diagnosis as _dgn2540
    return _dgn2540.waiting_for_native()


#  G86 (FU-2851): with its switch on, the beat takes up each A2A task a person has decided (the peer need not ask); its
#  job is enqueued by the one admission order, with the delegation as its commission, so no payload is named here
def _a2a_feed() -> List[Dict[str, Any]]:
    from agentic_core.interop.a2a import tasks as _t2851
    return _t2851.feed()


FEEDERS: Dict[str, Callable[[], List[Dict[str, Any]]]] = {"ops.diagnose": _diagnose_feed, "a2a.task": _a2a_feed}


def _feed(kind: str, current: Dict[str, Dict[str, Any]], now: Optional[datetime.datetime]) -> List[str]:
    seen = [j.get("payload") for j in current.values() if j.get("kind") == kind]
    made = []
    for p in FEEDERS[kind]():
        if p in seen:
            continue
        made.append(enqueue(kind, now=now, payload=p)["id"])
        seen.append(p)
    return made


def _due(kind: str) -> bool:
    try:
        return bool(DUE[kind]()) if kind in DUE else True
    except Exception:                                 # noqa: BLE001 - a due() that cannot say is not due
        return False


async def run(job: Dict[str, Any], holder: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Run one leased job in this task: its seconds enforced, its tokens and the stop read at each checkpoint and after
    it returns; finished or failed with which limit, by its lease holder."""
    who = holder or this_holder()
    runner = RUNNERS.get(job["kind"])
    if runner is None:
        return fail(job, NO_RUNNER, who)
    check = Checkpoint(job, who)
    as_identity = None
    if job.get("kind") in IDENTITY_KINDS:
        from agentic_core.auth import entity_service as _es111
        refused, as_identity = _es111.job_refusal(job)          # G111 - read again, now, before anything runs
        if refused:
            return fail(job, refused, who)
        from agentic_core.org import role_run as _rr110
        refused = _rr110.job_refusal(job)                       # G110a - the seat's bounds, read again now
        if refused:
            return fail(job, refused, who)
    if job.get("kind") in IVVA_KINDS:
        from agentic_core.ivva import agency as _iv119
        refused, as_identity = _iv119.job_refusal(job)          # G119a - read again, now, before anything runs
        if refused:
            return fail(job, refused, who)
    try:
        #  G99 (FU-3065; W3446) - every outside call made inside a job a protocol delegation commissioned names it to the
        #  spend ledger, so it is held within that delegation's budget (none: refused), under the Owner's own ceilings
        from agentic_core.ai import spend_ledger as _sl3065
        from agentic_core.auth import entity_service as _es111
        from agentic_core.ai import words_owner as _wo186      # G186 (FU-3517) - a queued job is the platform's work
        with _wo186.platform_work(f"a queued job ({job['kind']})"), \
                _sl3065.commissioned(job.get("commission_id")), \
                (_es111.running_as(as_identity) if as_identity else contextlib.nullcontext()):
            result = await asyncio.wait_for(runner(job, check), timeout=job["limits"].get("seconds") or 0)
        check()                                       # the tokens and the stop once more, after it returned
    except JobStopped as s:
        return fail(check.job, s.reason, who)
    except (asyncio.TimeoutError, TimeoutError):
        return fail(check.job, "seconds", who)
    except asyncio.CancelledError:
        fail(check.job, "cancelled before it finished (the process is stopping)", who)
        raise
    except Exception as e:                            # noqa: BLE001 - a runner's failure is the job's, said
        return fail(check.job, f"its runner raised {e.__class__.__name__}: {str(e)[:160]}", who)
    return finish(check.job, result, who)


def _pending(rows_jobs: Dict[str, Dict[str, Any]], kind: str) -> bool:
    return any(j["kind"] == kind and j["state"] in ("queued", "leased") for j in rows_jobs.values())


async def on_beat(phase: str, switch_on: Callable[[str], bool], workers: Dict[str, Any],
                  now: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    """The heartbeat's one step: enqueue each periodic kind whose switch is on (one pending at a time); claim one job of
    a recovery kind first (its own slot, never behind a loop job), then up to per_beat() of the loop's kinds, then up
    to per_beat() of the others; start each in a worker task (kept in `workers` by job id); wait for the kinds that
    say so, up to their seconds. Never raises. PACED (N04's review): a loop or other kind's slot claims only while this
    process runs fewer than per_beat() workers of that slot's kinds, so a long job is not joined by another each beat."""
    out: Dict[str, Any] = {"enqueued": [], "claimed": [], "held_or_refused": None}
    try:
        with locked():
            current = fold(read_rows())
        for kind, k in JOB_KINDS.items():
            if k["periodic"] and switch_on(k["switch"]) and not _pending(current, kind) and _due(kind):
                out["enqueued"].append(enqueue(kind, now=now)["id"])
        for kind in FEEDERS:                          # FU-2540 - a fed kind, only with its switch on
            if switch_on(JOB_KINDS[kind]["switch"]):
                try:
                    out["enqueued"] += _feed(kind, current, now)
                except Exception as e:                # noqa: BLE001 - a feeder that cannot read feeds nothing; said
                    out.setdefault("fed_not", {})[kind] = f"{e.__class__.__name__}: {str(e)[:160]}"
        recovery = [k for k, v in JOB_KINDS.items() if v["recovery"]]
        loop = [k for k, v in JOB_KINDS.items() if v["loop"] and not v["recovery"]]
        #  G119a (P18.12) - the beat never claims an IVVA kind: the Owner's command on a development machine runs them
        #  (agentic_core/ivva/worker.py, which registers their runners), since a check runs the repository's scripts
        other = [k for k, v in JOB_KINDS.items() if not v["loop"] and not v["recovery"] and k not in IVVA_KINDS]
        slots = [(recovery, 1), (loop, per_beat()), (other, per_beat())]
        started = []
        for kinds, n in slots:
            running = sum(1 for jid, t in list(workers.items())
                          if not t.done() and (current.get(jid) or {}).get("kind") in kinds)
            for _ in range(n - running if kinds is not recovery else n):
                j = claim(kinds, now, phase=phase, switch_on=switch_on)
                if j is None:
                    break
                out["claimed"].append({"id": j["id"], "kind": j["kind"]})
                with persons_mark.not_carried(persons_mark.NO_REQUEST):     # FU-3771 - a job carries nobody's tick
                    t = asyncio.ensure_future(run(j))
                workers[j["id"]] = t
                t.add_done_callback(lambda _t, _id=j["id"]: workers.pop(_id, None))
                if JOB_KINDS[j["kind"]]["wait_on_beat"]:
                    started.append((t, j["limits"].get("seconds") or 0))
        for t, secs in started:
            await asyncio.wait({t}, timeout=secs + 5)
    except Exception as e:                            # noqa: BLE001 - recorded by the beat as a step that failed
        out["held_or_refused"] = f"{e.__class__.__name__}: {str(e)[:200]}"
    return out


def main(argv: Optional[List[str]] = None) -> int:
    import sys
    args = list(sys.argv[1:] if argv is None else argv)
    if args == ["show"]:
        print(json.dumps(listing(), indent=1, sort_keys=True))
        return 0
    if args == ["repair"]:
        print(json.dumps(repair(), indent=1, sort_keys=True))
        return 0
    if args == ["roll"]:
        print(json.dumps(roll(), indent=1, sort_keys=True))
        return 0
    print("usage: python -m agentic_core.organism.jobs show | repair | roll", file=sys.stderr)
    return 2


if __name__ == "__main__":
    import sys as _sys
    _sys.exit(main())
