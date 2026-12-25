"""THE IVVA AGENCY'S RECORD, ITS STATUS, A PERSON'S START, AND ITS JOBS (G119a, P18.12 clauses 1-3; FU-3199, FU-3200).

THE RECORD (record()) is read from G107's ONE catalogue (agentic_core/api/swarm.py catalogue(): the seat of tier ivva and
its eleven seats of tier ivva_seat), never a second registry: its reporting line (independent_assurance: the Owner and
the Board), its sponsor (dir_governance), what it may do (find, register, hold, prepare) and never does (approve,
release, sign, decide, close), and its identity: the platform's G111 ivva service identity (agentic_core/auth/
entity_service.py, role ivva, read-only grants), whose state is said and whose account id is never shown.

A RUN IS STARTED BY A PERSON (start()): the Owner (an administrator, a person at their own session; never a machine, a
loop principal, an issued key, a service identity or a job running as one) starts a check, a request or an ingest; a
start that says it is on another's behalf names the Owner or the Board, or it is refused 403: THE AI CEO, and every seat
under it, CANNOT INSTRUCT IVVA (decision 6). The start writes the run's record (who started it, when, what) and enqueues
ONE job of kind ivva.check, ivva.request or ivva.ingest on the one queue (agentic_core/organism/jobs.py) carrying the
platform ivva identity's account id ("as"), the run's id and the starting person's account id. Nothing schedules,
feeds or triggers an IVVA job in this round (G119b adds triggers behind the same switch).

THE SWITCH auto_ivva is the Owner's and ships OFF: while it is off nothing is claimed, the person's start waits queued,
and the status says so (FU-3087 ACCEPT 1).

EVERY IVVA JOB is read again at its claim and before it runs (job_refusal()): it must name a run a person started, that
person must still be a person whose access stands, and its identity must be the platform's ivva identity, live. A job
enqueued by a machine (no run record, or a record no person started) is refused and runs nothing. It runs AS the ivva
identity (entity_service.running_as): every deciding writer refuses what it would decide (G111's refusals: Change
Control and the Board, approvals and the console, a person's act, the Owner's records, a scholar's decision, a
VerificationResult; and here the QMS's closers, the row writer's close, drop and reopen, and dependency acceptance).

THE STORE data_path("ivva", "runs.json"): ids, check names, commits, digests, row and QMS ids, instants, and the starting
person's account id (an id only; erased with the person: erase()). No name, text a person typed, or secret.
"""
from __future__ import annotations

import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

from agentic_core.ivva import checks as C
from agentic_core.ivva import evidence as F
from agentic_core.ivva import requests as R

SWITCH = "auto_ivva"
KIND_OF = {"check": "ivva.check", "request": "ivva.request", "ingest": "ivva.ingest"}
IVVA_KINDS = tuple(KIND_OF.values())
ALL_KINDS = IVVA_KINDS + ("ivva.cadence",      # G119b - the cadence's own job, which only files checks
                          "ivva.entity_check")   # G130 - an entity's own check (agentic_core/ivva/entity_ivva.py)
REPORTS_TO = ("owner", "board")
MAY = ("find", "register", "hold", "prepare")
NEVER = ("approve", "release", "sign", "decide", "close")
RUNS_CAP = 500
SINGLE_USER = "the Owner (sign-in off)"
ERASED = "an erased account"

CEO_REFUSAL = ("Refused: IVVA reports to the Owner and the Board at arm's length (decision 6 of 24 Dec 2026). The AI "
               "CEO, and every seat under it, cannot instruct, re-scope or silence it. Nothing was started.")
PERSON_REFUSAL = ("Refused: an IVVA run is started by a person, the Owner, at their own session - never by a machine, "
                  "a loop principal, an issued key, a service identity or a job running as one. Nothing was started.")
OWNER_ONLY = "Refused: the Owner (an administrator) starts an IVVA run. Nothing was started."
NO_IDENTITY = ("the platform's ivva identity is not made or not live, so IVVA runs nothing: the Owner makes it on the "
               "machine (python -m agentic_core.auth.entity_service make platform --ivva). Nothing was started.")
OFF_SAID = ("auto_ivva is off: nothing is claimed, and a person's start waits queued until the Owner turns the switch "
            "on (the administrator's heartbeat configure)")


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# ── the store ──────────────────────────────────────────────────────────────────────────────────────────────────
def store_path():
    from agentic_core.config import data_path
    return data_path("ivva", "runs.json")


def _read() -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    doc = read_json_strict(store_path(), {"runs": []}, expect=dict)
    if not isinstance(doc.get("runs"), list):
        doc["runs"] = []
    return doc


def runs() -> List[Dict[str, Any]]:
    return [r for r in _read()["runs"] if isinstance(r, dict)]


def run_of(run_id: Any) -> Optional[Dict[str, Any]]:
    return next((r for r in runs() if r.get("id") == run_id), None)


def _write(change) -> Any:
    from agentic_core.config import atomic_write_json, store_lock
    p = store_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        doc = _read()
        out = change(doc["runs"])
        doc["runs"] = doc["runs"][-RUNS_CAP:]
        for r in doc["runs"]:
            _model_lines(r)
        atomic_write_json(p, doc)
    return out


def _model_lines(r: Any) -> None:
    """G136b (FU-3211) - every run, and the request, re-verification, ingest and findings it carries, says which kind
    of model served it: none, fixed rules (evidence.MODEL_NONE); a line already there is kept as written."""
    if not isinstance(r, dict):
        return
    r.setdefault(F.MODEL_KEY, F.MODEL_NONE)
    for k in ("request", "reverified", "ingested"):
        if isinstance(r.get(k), dict):
            r[k].setdefault(F.MODEL_KEY, F.MODEL_NONE)
    for f in r.get("findings") or []:
        if isinstance(f, dict):
            f.setdefault(F.MODEL_KEY, F.MODEL_NONE)


def _update(run_id: str, **fields) -> None:
    def ch(rows):
        for r in rows:
            if r.get("id") == run_id:
                r.update(fields)
    _write(ch)


def erase(account_id: Optional[str]) -> int:
    """A person's erasure: their account id on the runs they started says "an erased account"; the runs are kept."""
    if not account_id or not store_path().exists():
        return 0
    n = [0]

    def ch(rows):
        for r in rows:
            sb = r.get("started_by") or {}
            if sb.get("account") == account_id:
                sb["account"] = ERASED
                n[0] += 1
            for act in r.get("acts") or []:          # G130 - an entity owner's acts on its review requests
                by = act.get("by") if isinstance(act, dict) else None
                if isinstance(by, dict) and by.get("account") == account_id:
                    by["account"] = ERASED
                    n[0] += 1
    _write(ch)
    return n[0]


def erase_hook(name: str, acct: Any) -> int:
    """The erasure's row (erase_person.HOOKS["ivva/runs.json"])."""
    return erase((acct or {}).get("user_id") if isinstance(acct, dict) else None)


# ── the record ─────────────────────────────────────────────────────────────────────────────────────────────────
def identity() -> Dict[str, Any]:
    from agentic_core.auth import core, entity_service as es
    try:
        _n, acct = es.find(core._load_users_strict(), es.PLATFORM, es.IVVA_KIND)
    except Exception:                                   # noqa: BLE001 - a store not read whole is said, never guessed
        return {"scope": es.PLATFORM, "made": None, "live": False, "said": "the users store could not be read whole"}
    return {"scope": es.PLATFORM, "role": "ivva", "made": acct is not None,
            "live": bool(acct is not None and not es.access_revoked(acct)), "grants": list(es.IVVA_GRANTS),
            "grants_are": "read only", "writes": "nothing of the organisation's stores: its own runs only, its rows "
                                                "through the one row writer, its QMS records",
            "made_by": "the Owner's command on the machine (python -m agentic_core.auth.entity_service make "
                       "platform --ivva)"}


def record() -> Dict[str, Any]:
    """The agency in the Living Organisation, read from the one catalogue."""
    from agentic_core.api import swarm
    cat = swarm.catalogue()
    agency = next((s for s in cat if s.get("tier") == "ivva"), None)
    seats = [s for s in cat if s.get("tier") == "ivva_seat"]
    pick = ("seat_id", "title", "remit", "parent", "reporting_line", "sponsor", "state", "may", "segregated_from",
            "p13_items")
    return {"agency": {k: (agency or {}).get(k) for k in pick if k in (agency or {})},
            "reporting_line": swarm.IVVA_REPORTING_LINE, "reports_to": list(REPORTS_TO), "sponsor": swarm.IVVA_SPONSOR,
            "receives_as_information": ["the Chief", "the AI CEO"],
            "instructed_by": "the Owner and the Board only; the AI CEO and every seat under it cannot instruct, "
                             "re-scope or silence it (decision 6)",
            "may": list(MAY), "never": list(NEVER),
            "seats": [{k: s.get(k) for k in pick if k in s} for s in seats], "seat_count": len(seats),
            "identity": identity(), "job_kinds": list(IVVA_KINDS), "switch": SWITCH,
            "started_by": "a person, the Owner (POST /api/v1/ivva/start); or one of IVVA's triggers (on a change, on "
                          "a fix, on a cadence: G119b), each only FILING a check, and only while the Owner's switch "
                          "auto_ivva is on (the cadence also auto_ivva_cadence); a request for a verification "
                          "session only ever by a person",
            "checks": C.listing(), "source": "agentic_core/api/swarm.py catalogue() (G107), never a second registry"}


def switch_on() -> bool:
    try:
        from agentic_core.organism.heartbeat import heartbeat
        return bool(heartbeat.job_switch(SWITCH))
    except Exception:                                   # noqa: BLE001 - a switch that cannot be read is off
        return False


def status() -> Dict[str, Any]:
    """Read-only: the switch, the queue, the last run of each check, open requests, rows filed. It changes nothing."""
    from agentic_core.organism import jobs
    try:
        js = [j for j in jobs.fold(jobs.read_rows()).values() if j.get("kind") in IVVA_KINDS]
        queue: Dict[str, int] = {}
        for j in js:
            queue[j["state"]] = queue.get(j["state"], 0) + 1
        queue_said = None
    except Exception as e:                              # noqa: BLE001 - said, never a guess
        queue, queue_said = {}, f"the queue could not be read whole ({e.__class__.__name__})"
    rs = runs()
    last: Dict[str, Any] = {}
    for r in rs:
        if r.get("kind") == "check":
            last[r.get("check")] = {k: r.get(k) for k in ("id", "state", "commit", "finished_at", "said")}
    on = switch_on()
    return {"switch": {"name": SWITCH, "on": on, "said": None if on else OFF_SAID},
            "queue": queue, **({"queue_said": queue_said} if queue_said else {}),
            "last_runs_by_check": last,
            "open_requests": [{k: r.get(k) for k in ("id", "state", "request")} for r in rs
                              if r.get("kind") == "request" and r.get("state") in ("queued", "prepared")],
            "rows_filed": sorted({f["row"] for r in rs for f in (r.get("findings") or []) if f.get("row")}),
            **_g119b_status(rs),
            "readiness_reports": [], "identity": identity(),
            "verified": F.NOT_INDEPENDENT + ": no IVVA outcome here is E4 or above",
            "directing_acts": [], "directing_acts_said": "nothing here directs IVVA; a status read changes nothing"}


# ── a person's start ───────────────────────────────────────────────────────────────────────────────────────────
def _starter(user: Any) -> Dict[str, Any]:
    from agentic_core.auth import entity_service as es, loop_principals, owner_ids
    from agentic_core.auth.core import auth_enabled
    if es.refusal(user) or loop_principals.acting() is not None or owner_ids.person_refusal(user):
        raise Refused(403, PERSON_REFUSAL)
    if not auth_enabled():
        return {"kind": "person", "account": SINGLE_USER}
    if not isinstance(user, dict) or user.get("role") != "admin":
        raise Refused(403, OWNER_ONLY)
    uid = owner_ids.account_id_of(user)
    if not uid:
        raise Refused(403, PERSON_REFUSAL)
    return {"kind": "person", "account": uid}


def start(user: Any, body: Dict[str, Any]) -> Dict[str, Any]:
    """A person's start of one IVVA run: its record written, then its one job queued. Raises Refused."""
    body = body if isinstance(body, dict) else {}
    for k in ("on_behalf_of", "instructed_by"):
        if k in body and body[k] not in REPORTS_TO:
            raise Refused(403, CEO_REFUSAL)
    who = _starter(user)
    kind = body.get("kind")
    if kind not in KIND_OF:
        raise Refused(422, f"an IVVA run's kind is one of {', '.join(KIND_OF)}. Nothing was started.")
    rec: Dict[str, Any] = {"id": "ivva-run-" + uuid.uuid4().hex[:12], "kind": kind, "started_by": who,
                           "started_at": _now(), "state": "queued", "job": None}
    if kind == "check":
        if not C.registered(body.get("check")):
            raise Refused(422, f"{str(body.get('check'))[:60]!r} is not a registered IVVA check "
                               f"({', '.join(C.CHECKS)}). Nothing was started.")
        rec["check"] = body["check"]
        #  G119b - a check of one slice names it; a person may ask for a finding's re-verification against its fix
        from agentic_core.ivva import triggers as T
        scope = {k: body[k] for k in ("slice", "reverify") if k in body}
        why = T.scope_problem(body["check"], scope) or (T.reverify_problem(body["check"], scope["reverify"])
                                                         if "reverify" in scope else None)
        if why:
            raise Refused(422, f"{why}. Nothing was started.")
        if scope:
            rec.update(scope, scope=scope)
    elif kind == "request":
        try:
            rec["request"] = R.validate(body.get("request") or {})
        except R.RequestRefused as e:
            raise Refused(422, f"{e} Nothing was started.")
    else:
        d = body.get("digest")
        if not isinstance(d, str) or not R.DIGEST.fullmatch(d):
            raise Refused(422, "an ingest names a sealed record's sha256 digest. Nothing was started.")
        rec["digest"] = d
    from agentic_core.auth import entity_service as es
    acct = es.live(es.PLATFORM, es.IVVA_KIND)
    if acct is None:
        raise Refused(409, NO_IDENTITY)
    _write(lambda rows: rows.append(rec))
    from agentic_core.organism import jobs
    payload = {"as": acct["user_id"], "scope": es.PLATFORM, "run": rec["id"], "started_by": who["account"][:120]}
    job = jobs.enqueue(KIND_OF[kind], payload=payload)
    _update(rec["id"], job=job["id"])
    on = switch_on()
    return {"run": {**rec, "job": job["id"]}, "job": {"id": job["id"], "kind": job["kind"], "state": job["state"]},
            "switch": {"name": SWITCH, "on": on},
            "said": ("queued on the one queue; it runs as the ivva identity, read-only" if on else
                     "queued on the one queue; " + OFF_SAID)}


# ── the job, read again at its claim and before it runs ────────────────────────────────────────────────────────
def job_refusal(job: Dict[str, Any]) -> Tuple[Optional[str], Optional[dict]]:
    """(why, None) when this IVVA job may not run; else (None, the platform's ivva account to run as)."""
    from agentic_core.auth import core, entity_service as es
    p = job.get("payload") if isinstance(job, dict) else None
    if isinstance(job, dict) and job.get("kind") == "ivva.entity_check":   # G130 - an entity's own, as its own identity
        from agentic_core.ivva import entity_ivva as _e130
        return _e130.job_refusal(job)
    if isinstance(job, dict) and job.get("kind") == "ivva.cadence":        # G119b - the cadence: both switches on
        from agentic_core.ivva import triggers as T
        why = T.cadence_job_refusal(job)
        return (why, None) if why else _ivva_identity((es.live(es.PLATFORM, es.IVVA_KIND) or {}).get("user_id")
                                                      or "no live ivva identity")
    if not isinstance(p, dict) or not p.get("as") or not p.get("run") or not p.get("started_by") \
            or p.get("scope") != es.PLATFORM:
        return "refused: an IVVA job carries its run, the person who started it and the ivva identity; it runs nothing", None
    run = run_of(p["run"])
    sb = (run or {}).get("started_by") or {}
    if run is not None and sb.get("kind") == "trigger":                    # G119b - filed by a trigger, armed now
        from agentic_core.ivva import triggers as T
        why = T.refusal(run, job)
        return (why, None) if why else _ivva_identity(p["as"])
    if run is None or KIND_OF.get(run.get("kind")) != job.get("kind") or sb.get("kind") != "person" \
            or sb.get("account") != p["started_by"] or run.get("job") not in (None, job.get("id")):
        return "refused: no person started this IVVA run (a job a machine queued runs nothing)", None
    try:
        users = core._load_users_strict()
    except Exception:                                   # noqa: BLE001 - not read whole: nothing runs
        return "refused: the users store could not be read whole, so the run's identity is not checked", None
    if sb["account"] == SINGLE_USER:
        if core.auth_enabled():
            return ("refused: the run was started with sign-in off and sign-in is on now; the Owner starts it "
                    "again"), None
    else:
        person = next((a for a in users.values() if isinstance(a, dict) and a.get("user_id") == sb["account"]), None)
        if person is None or not es.is_person(person) or core.access_revoked(person) or person.get("role") != "admin":
            return "refused: the person who started this run is no longer the Owner with access; it runs nothing", None
    return _ivva_identity(p["as"], users)


def _ivva_identity(as_id: str, users: Optional[dict] = None) -> Tuple[Optional[str], Optional[dict]]:
    """(None, the platform's ivva account) when the job's identity is it, live."""
    from agentic_core.auth import core, entity_service as es
    if users is None:
        try:
            users = core._load_users_strict()
        except Exception:                               # noqa: BLE001 - not read whole: nothing runs
            return "refused: the users store could not be read whole, so the run's identity is not checked", None
    acct = next((a for a in users.values() if isinstance(a, dict) and a.get("user_id") == as_id), None)
    if acct is None or not es.is_ivva(acct) or acct.get("vsb_id") != es.PLATFORM:
        return "refused: the job's identity is not the platform's ivva identity; it runs nothing", None
    if es.access_revoked(acct):
        return "refused: the platform's ivva identity was revoked; it runs nothing", None
    return None, acct


# ── G119b: what the status adds (read-only) ────────────────────────────────────────────────────────────────────
def _g119b_status(rs: List[Dict[str, Any]]) -> Dict[str, Any]:
    from agentic_core.ivva import triggers as T
    stale = sorted({r.get("slice") for r in rs if r.get("slice") and r.get("state") == "queued"
                    and (r.get("started_by") or {}).get("trigger") == "on_change"})
    rev = [{"run": r.get("id"), "row": (r.get("reverify") or {}).get("row"),
            "fixed_at": (r.get("reverify") or {}).get("fixed_at"), "state": r.get("state"),
            "result": (r.get("reverified") or {}).get("result")} for r in rs if r.get("reverify")]
    sessions = [{"run": r.get("id"), "state": r.get("state"),
                 "session_started": bool(r.get("session_started")),
                 "started_by": "the Owner" if r.get("session_started") else "not started: the Owner starts it"}
                for r in rs if r.get("kind") == "request" and r.get("state") in ("prepared", "session started")]
    return {"stale_slices": stale,
            "stale_slices_said": ("slices a landed change touched, their checks filed and not yet run" if stale else
                                  "no slice IVVA has checked was touched by a landing since its check"),
            "triggers": T.state(), "reverifications": rev, "session_requests": sessions,
            "closes": "nothing: the owning role closes a row, citing IVVA's re-verification"}
