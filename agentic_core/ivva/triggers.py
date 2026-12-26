"""IVVA'S TRIGGERS: ON A CHANGE, ON A FIX, AND ON A CADENCE - EACH ONLY FILES A CHECK (G119b, P18.12 part 2; FU-3204..6302).

The Owner's decision 5 of 24 Dec 2026: IVVA may run on a schedule, with its switch OFF until the Owner turns it on;
the on-change and on-fix triggers come first. So:

  on_change  a landed commit that touches a slice IVVA has checked FILES one slice check for that slice, at the landed
             commit (the Owner's landing command: python -m agentic_core.ivva.<the worker> triggers --since <old HEAD>);
  on_fix     a row IVVA found that the owning role closed as fixed FILES its re-verification: the finding's own check run
             again against the commit that fixed it (the same command reads the rows the landing closed);
  cadence    behind its OWN switch auto_ivva_cadence as well (both OFF): the beat enqueues one ivva.cadence job when due
             (no cadence filed within IVVA_CADENCE days, 7 by default), and its runner, in the Owner's worker, FILES each
             registered whole-repository check as a run.

A TRIGGER ONLY FILES. It writes a run record (started_by {"kind": "trigger", ...}) and queues its ONE ivva.check job on
the one queue; it never runs a check, files a row, prepares a request or starts a session. WITH auto_ivva OFF NOTHING
FILES ITSELF (file() refuses before anything is written, and says so), and a triggered run found queued when the switch
is off again is refused at its claim (agency.job_refusal reads armed() again). A trigger never files a request or an
ingest: a verification session is only ever a request a person starts (decision 7).

This module is read by the server (the status, the beat's due()): it runs no script and no git.
"""
from __future__ import annotations

import datetime
import os
import re
import uuid
from typing import Any, Dict, List, Optional, Tuple

TRIGGERS = ("on_change", "on_fix", "cadence")
CADENCE_SWITCH = "auto_ivva_cadence"
CADENCE_KIND = "ivva.cadence"
CADENCE_ENV = "IVVA_CADENCE"               # whole days between cadences (the Owner's setting); 7 by default
CADENCE_DEFAULT_DAYS = 7
#  12 since the batch K landing (2026-12-26): G138's model_coverage is the cadence's eleventh check, and at 10 it was
#  dropped with nothing said; G120's calibration_currency is its twelfth
FILE_CAP = 12                              # at most this many runs one trigger files at once; the rest are said
ROW = re.compile(r"FU-\d{1,6}")
KEY = re.compile(r"[0-9a-f]{16}")

OFF = ("auto_ivva is off, so no trigger files anything (the Owner's switch, decision 5); nothing was filed")
CADENCE_OFF = ("the cadence is off (auto_ivva_cadence, the Owner's switch, decision 5), so nothing is filed on a "
               "schedule")


def cadence_days() -> int:
    try:
        n = int(str(os.environ.get(CADENCE_ENV) or CADENCE_DEFAULT_DAYS).strip())
    except ValueError:
        return CADENCE_DEFAULT_DAYS
    return n if 1 <= n <= 366 else CADENCE_DEFAULT_DAYS


def _switch(name: str) -> bool:
    try:
        from agentic_core.organism.heartbeat import heartbeat
        return bool(heartbeat.job_switch(name))
    except Exception:                                   # noqa: BLE001 - a switch that cannot be read is off
        return False


def armed(trigger: str) -> Tuple[bool, Optional[str]]:
    """(whether this trigger may file now, and why not): auto_ivva on; the cadence also needs its own switch."""
    if trigger not in TRIGGERS:
        return False, f"{str(trigger)[:40]!r} is not one of IVVA's triggers ({', '.join(TRIGGERS)})"
    from agentic_core.ivva import agency as A
    if not _switch(A.SWITCH):
        return False, OFF
    if trigger == "cadence" and not _switch(CADENCE_SWITCH):
        return False, CADENCE_OFF
    return True, None


def _queued_same(rows: List[Dict[str, Any]], check: str, scope: Dict[str, Any]) -> Optional[str]:
    """A triggered run of the same check and scope whose job still waits on the queue (one refused at its claim, its
    switch off, does not wait: it is filed again)."""
    mine = [r for r in rows if r.get("kind") == "check" and r.get("check") == check and r.get("state") == "queued"
            and (r.get("started_by") or {}).get("kind") == "trigger" and r.get("scope") == scope]
    if not mine:
        return None
    from agentic_core.organism import jobs
    waiting = jobs.fold(jobs.read_rows())
    for r in mine:
        if (waiting.get(r.get("job")) or {}).get("state") in ("queued", "leased"):
            return r.get("id")
    return None


def file(trigger: str, check: str, scope: Optional[Dict[str, Any]] = None,
         cause: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """One triggered run FILED (its record, then its one ivva.check job), or nothing with why. Never runs anything.
    scope: {"slice": id} for a slice check, {"reverify": {...}} for a re-verification, {} for a whole check."""
    from agentic_core.auth import entity_service as es
    from agentic_core.ivva import agency as A, checks as C
    ok, why = armed(trigger)
    if not ok:
        return {"filed": None, "said": why}
    if not C.registered(check):
        return {"filed": None, "said": f"{str(check)[:60]!r} is not a registered IVVA check; nothing was filed"}
    scope = dict(scope or {})
    why = scope_problem(check, scope)
    if why:
        return {"filed": None, "said": why}
    acct = es.live(es.PLATFORM, es.IVVA_KIND)
    if acct is None:
        return {"filed": None, "said": A.NO_IDENTITY}
    same = _queued_same(A.runs(), check, scope)
    if same:
        return {"filed": None, "said": f"the same check is already queued ({same}); nothing new was filed", "run": same}
    rec: Dict[str, Any] = {"id": "ivva-run-" + uuid.uuid4().hex[:12], "kind": "check", "check": check,
                           "scope": scope, **({"slice": scope["slice"]} if "slice" in scope else {}),
                           **({"reverify": scope["reverify"]} if "reverify" in scope else {}),
                           "started_by": {"kind": "trigger", "trigger": trigger, "armed_by": A.SWITCH
                                          + (" and " + CADENCE_SWITCH if trigger == "cadence" else ""),
                                          "account": "a trigger (no person)"},
                           "cause": {k: v for k, v in (cause or {}).items() if isinstance(v, (str, int, list))},
                           "started_at": A._now(), "state": "queued", "job": None}
    A._write(lambda rows: rows.append(rec))
    from agentic_core.organism import jobs
    job = jobs.enqueue("ivva.check", payload={"as": acct["user_id"], "scope": es.PLATFORM, "run": rec["id"],
                                              "started_by": "trigger:" + trigger})
    A._update(rec["id"], job=job["id"])
    return {"filed": rec["id"], "job": job["id"], "said": f"filed by the {trigger} trigger; it runs as the ivva "
                                                           f"identity, read-only, when the Owner's worker claims it"}


def scope_problem(check: str, scope: Dict[str, Any]) -> Optional[str]:
    from agentic_core.ivva import checks as C
    spec = C.CHECKS.get(check) or {}
    if set(scope) - {"slice", "reverify"}:
        return "a check's scope names a slice or a re-verification only"
    if spec.get("slice") and not (isinstance(scope.get("slice"), str) and C.SLICE.fullmatch(scope["slice"])):
        return f"the check {check} is of one slice: it names the slice"
    if not spec.get("slice") and "slice" in scope:
        return f"the check {check} is not of one slice"
    rv = scope.get("reverify")
    if rv is not None:
        from agentic_core.ivva.evidence import COMMIT
        if not isinstance(rv, dict) or not ROW.fullmatch(str(rv.get("row") or "")) or \
                not KEY.fullmatch(str(rv.get("key") or "")) or not COMMIT.fullmatch(str(rv.get("fixed_at") or "")):
            return ("a re-verification names the row (FU-n), the finding's key (16 hexadecimal characters) and the "
                    "exact commit that fixed it (40 hexadecimal characters)")
    return None


def finding_of(r: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The finding a row of IVVA's stands for: {key, check[, slice]}, or None. A row a failed re-verification filed
    stands for the ORIGINAL finding (its key and slice, carried in the row), so closing it is re-verified against what
    was still found, never against the re-verification's own title, which no check reports (G119b review 1)."""
    from agentic_core.ivva import checks as C
    why = str(r.get("why") or "")
    m = re.search(r"ivva-key:([0-9a-f]{16})", why)
    c = re.match(r"^IVVA check (\S+)", str(r.get("source") or ""))
    if not (m and c and C.registered(c.group(1))):
        return None
    orig = re.search(r"ivva-reverifies:([0-9a-f]{16})", why)
    out = {"key": (orig or m).group(1), "check": c.group(1)}
    if (C.CHECKS[c.group(1)] or {}).get("slice"):
        one = (re.search(r"ivva-reverifies-slice:([a-z0-9_-]{1,60})", why) if orig else None) or \
            re.search(r": slice ([a-z0-9_-]{1,60}):", str(r.get("title") or ""))
        if not one:
            return None
        out["slice"] = one.group(1)
    return out


def reverify_problem(check: str, rv: Dict[str, Any]) -> Optional[str]:
    """G119b review 1 - a person's re-verification names a row of IVVA's register that stands for exactly this check's
    finding (its key): one naming any other row, or a key no row carries, would record a pass that verifies nothing,
    which an owning role could cite to close a row."""
    import json
    import pathlib
    from agentic_core.ivva import checks as C
    p = pathlib.Path(os.environ.get("WORKSTATION_FOLLOWUPS_ROOT") or C.ROOT) / "docs" / "FOLLOWUPS.json"
    try:
        items = json.loads(p.read_text(encoding="utf-8")).get("items") or []
    except (OSError, ValueError, AttributeError):
        return "the register could not be read whole, so the row a re-verification names is not checked"
    row = next((r for r in items if isinstance(r, dict) and r.get("id") == rv.get("row")), None)
    got = finding_of(row) if row else None
    if not got or got["key"] != rv.get("key") or got["check"] != check:
        return (f"{str(rv.get('row'))[:12]} is not a row IVVA found by {str(check)[:60]} with that finding's key, so "
                f"there is nothing of it to re-verify")
    return None


def refusal(run: Dict[str, Any], job: Dict[str, Any]) -> Optional[str]:
    """Why a triggered run may not run now (at its claim and before it runs), or None."""
    sb = run.get("started_by") or {}
    if sb.get("kind") != "trigger" or sb.get("trigger") not in TRIGGERS:
        return "refused: no person or trigger of IVVA's started this run (a job a machine queued runs nothing)"
    if run.get("kind") != "check" or job.get("kind") != "ivva.check":
        return ("refused: a trigger files checks only; a request for a verification session is a person's, never "
                "IVVA's (decision 7)")
    if (job.get("payload") or {}).get("started_by") != "trigger:" + sb["trigger"] or \
            run.get("job") not in (None, job.get("id")):
        return "refused: the job is not the one its trigger filed"
    ok, why = armed(sb["trigger"])
    return None if ok else "refused: " + str(why)


# ── the cadence ────────────────────────────────────────────────────────────────────────────────────────────────
def _parse(at: Any) -> Optional[datetime.datetime]:
    try:
        return datetime.datetime.strptime(str(at), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        return None


def last_cadence() -> Optional[str]:
    from agentic_core.ivva import agency as A
    ats = [r.get("started_at") for r in A.runs() if (r.get("started_by") or {}).get("trigger") == "cadence"]
    ats = [a for a in ats if _parse(a)]
    return max(ats) if ats else None


def cadence_due(now: Optional[datetime.datetime] = None) -> bool:
    """The beat's due() for ivva.cadence: both switches on, and no cadence filed within IVVA_CADENCE days."""
    if not armed("cadence")[0]:
        return False
    last = _parse(last_cadence()) if last_cadence() else None
    now = now or datetime.datetime.now(datetime.timezone.utc)
    return last is None or (now - last) >= datetime.timedelta(days=cadence_days())


def cadence_checks() -> List[str]:
    from agentic_core.ivva import checks as C
    #  G153 - the supply-chain checks run on a lock's change (worker.on_landing), so the cadence leaves them out
    return [k for k, v in C.CHECKS.items() if not v.get("slice") and not v.get("run") and not v.get("on_lock_change")]


def cadence() -> Dict[str, Any]:
    """The cadence's one piece of work: each registered whole-repository check FILED as a run. Nothing else."""
    ok, why = armed("cadence")
    if not ok:
        return {"filed": [], "said": why}
    every = cadence_checks()
    got = [file("cadence", c, {}, {"every_days": cadence_days()}) for c in every[:FILE_CAP]]
    left = every[FILE_CAP:]
    return {"filed": [g["filed"] for g in got if g.get("filed")],
            "said": ("; ".join(sorted({g["said"] for g in got})) or "no check is registered")
            + (f"; beyond the cap of {FILE_CAP}, not filed: {', '.join(left)}" if left else "")}


def cadence_job_refusal(job: Dict[str, Any]) -> Optional[str]:
    if job.get("kind") != CADENCE_KIND:
        return "refused: not IVVA's cadence"
    ok, why = armed("cadence")
    return None if ok else "refused: " + str(why)


def state() -> Dict[str, Any]:
    """The triggers as the status shows them (read-only)."""
    out = {}
    for t in TRIGGERS:
        ok, why = armed(t)
        out[t] = {"armed": ok, **({"said": why} if why else {})}
    out["cadence"].update({"every_days": cadence_days(), "last": last_cadence(), "switch": CADENCE_SWITCH})
    return out
