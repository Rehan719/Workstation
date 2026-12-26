"""EACH ACTIVE ROLE'S STANDING DUTIES, FILED ON THE ONE PATH (G110b, P18.4 part 2; rows FU-3167.., placeholders).

No second scheduler and no second path. A seat's record in the one catalogue (agentic_core/api/swarm.py, G107) names its
RECURRING duties: what is done, its period (`every`: daily, weekly or monthly), what it delivers, its acceptance
criterion, the capability contracts it works through (`uses`) and the seat that reviews it (`review_seat`: a seat of
the catalogue, or "owner", the entity's owner, a person). Here a duty that is DUE for an entity becomes an ASSIGNMENT of
that entity through G110a's path (agentic_core/org/assignments.py create, its P7.5 commission proposed in the one
store), and nothing more: the work runs only when a person opens it (agentic_core/org/role_run.py open_work, the
entity's owner's click) as ONE job of the existing kind entity.commission.

DUE, read now, for each entity: the seat is ACTIVE for it (G109's design, else the catalogue's default: a latent or a
pooled role is never filed), the entity's seat is an AI's (a person who holds a seat does their own work), the seat's
bounds admit the duty (role_run.refusal: its permission, its capabilities, its budget), the review seat the catalogue
names is held by a person now and is not the seat that works, no assignment of this duty exists for this period, and
no earlier duty assignment of the seat is still open or delivered (one at a time per role). Anything else is said, with
why, and filed by nobody.

WHO FILES ONE: a person, by hand, at any time (the entity's owner: POST /api/v1/org/{vsb_id}/duties/file), whatever the
switch says. G135 (FU-3253): Workstation's own organisation (scope "platform", agentic_core/org/platform_org.py) is read
and filed the same way, its owner an administrator (a person); every role of the catalogue that can be active carries a
duty (FU-3254), drafted from the scope's own records (agentic_core/org/duty_drafts.py). BY ITSELF only while the Owner's switch auto_role_duties is on: the job kind org.role_duties
(agentic_core/organism/jobs.py, periodic, OFF by default, its switch set only by the Owner through the heartbeat's
configure, an administrator's) files each due duty on the beat. Even then it OPENS nothing, authorises nothing and
accepts nothing: an entity's commission is moved by its founder alone (W2013), so the filed assignment waits for a
person to open it, and its draft for the person the catalogue names to accept or return it.

ONE READ PER SCOPE (G135 review 2). With every role carrying a duty, a scope files ~20 at once; the job once re-read
due() for each filing (catalogue, states, holders, census and queue again each time) and, with 45 entities in the data
root, ran ~9 minutes against its 300 seconds. Now the run reads what every scope reads alike once (shared_reads), each
scope's due duties once (one due() per scope), and files them in one pass (assignments.create_duties: one write of
the commission store and one of the scope's assignments). It starts no new scope past RUN_SHARE of its seconds; the
scopes it did not reach are named in its record (not_reached; resume_at, the first) and come first in the next run.

Nothing here composes, calls a model, connects outward, spends or decides; no person's name, address or model id is
written (the filer is an account id, or the switch's name).
"""
from __future__ import annotations

import json
import logging
import time
from typing import Any, Dict, List, Optional

_log = logging.getLogger("agentic_core.org.role_duties")

SWITCH = "auto_role_duties"
JOB_KIND = "org.role_duties"
BY_SWITCH = "the Owner's switch auto_role_duties"
DUTY_BUDGET = 8000                                     # tokens a duty's run asks: within role_run.SEAT_BUDGET
DUTY_ACT = "draft"
RUN_SHARE = 0.5                                        # G135 (review 2): no new scope is started past this share of
                                                       # the job's seconds; the rest come first next run
NOT_OWNER = "Only the entity's owner, a person, files a standing duty by hand. Nothing was written."
MACHINE = "A machine, a loop principal or a service identity never files work by hand: a person does. Nothing was written."
NOT_DUE = "That duty is not due for this entity now ({why}). Nothing was written."
OFF_SAID = ("off (the Owner's switch auto_role_duties): no duty is filed by itself; a person files and opens each due "
            "duty by hand")
ON_SAID = ("on: the beat files each due duty as an assignment; it still opens nothing - a person opens each, and the "
           "named person accepts it")


def period(every: str, at: Optional[float] = None) -> str:
    t = time.gmtime(time.time() if at is None else at)
    if every == "daily":
        return time.strftime("%Y-%m-%d", t)
    if every == "weekly":
        y, w, _ = __import__("datetime").date(t.tm_year, t.tm_mon, t.tm_mday).isocalendar()
        return f"{y}-W{w:02d}"
    if every == "monthly":
        return time.strftime("%Y-%m", t)
    raise ValueError(f"a duty's period is daily, weekly or monthly, not {every!r}")


def recurring(seat: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The seat's recurring duties, each with its key (seat#index) and the review seat its record names."""
    out = []
    for i, d in enumerate(seat.get("duties") or []):
        if isinstance(d, dict) and d.get("every"):
            out.append({**d, "key": f"{seat['seat_id']}#{i}",
                        "review_seat": d.get("review_seat") or seat.get("review_seat")})
    return out


def review_seat_now(duty: Dict[str, Any]) -> Optional[str]:
    """The review seat the catalogue names now for a filed duty (its seat's record read again), or None."""
    from agentic_core.api import swarm as _swarm
    seat = next((x for x in _swarm.catalogue() if x.get("seat_id") == duty.get("seat_id")), None)
    d = next((x for x in recurring(seat or {"seat_id": ""}) if x["key"] == duty.get("duty_key")), None) if seat else None
    return d["review_seat"] if d else None


def _from_duty(a: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    f = a.get("from_duty")
    return f if isinstance(f, dict) else None


def shared_reads() -> Dict[str, Any]:
    """G135 (review 2) - what every duty of every scope reads the same in one run, read ONCE: the catalogue, the
    census's ids and the job queue folded (role_run.refusal's `shared`)."""
    from agentic_core.api import swarm as _swarm
    from agentic_core.organism import jobs as J
    return {"catalogue": _swarm.catalogue(), "census": _swarm._census_ids(), "jobs": J.fold(J.read_rows())}


def due(vsb: Dict[str, Any], here, rows: Optional[List[Dict[str, Any]]] = None,
        only: Optional[str] = None, shared: Optional[Dict[str, Any]] = None,
        kinds: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """Every recurring duty of the catalogue read for this entity now: due, filed, waiting (with why) or not active.
    G135: the states and the seats' holders read once for every duty; `only` reads one duty's seat alone.
    G135 (review 2): `shared` (shared_reads()) and `kinds` (assignments.seat_kinds) may be handed in, read once."""
    from agentic_core.api import swarm as _swarm
    from agentic_core.org import assignments as A
    from agentic_core.org import role_run
    vid = str(vsb.get("vsb_id") or "")
    rows = A.read_all(vid) if rows is None else rows
    states = role_run.role_states(vsb)
    kinds = A.seat_kinds(vid, here) if kinds is None else kinds
    shared = {**(shared or {}), "states": states}
    out = []
    for seat in (shared.get("catalogue") or _swarm.catalogue()):
        if only is not None and not only.startswith(seat["seat_id"] + "#"):
            continue
        duties = recurring(seat)
        if not duties:
            continue
        sid = seat["seat_id"]
        st = states.get(sid)
        holder = kinds.get(sid)
        pending = [a for a in rows if (_from_duty(a) or {}).get("seat_id") == sid
                   and a.get("state") in ("open", "delivered")]
        for d in duties:
            p = period(d["every"])
            row = {"seat_id": sid, "title": seat.get("title"), "duty_key": d["key"], "duty": d["duty"],
                   "every": d["every"], "period": p, "uses": list(d.get("uses") or []),
                   "review_seat": d["review_seat"], "output": d.get("output"), "acceptance": d.get("acceptance"),
                   "role_state": st}
            filed = next((a for a in rows if (_from_duty(a) or {}).get("duty_key") == d["key"]
                          and (_from_duty(a) or {}).get("period") == p), None)
            if filed is not None:
                row.update(state="filed", assignment_id=filed.get("assignment_id"), assignment_state=filed.get("state"))
            elif st != role_run.ACTIVE:
                row.update(state="not active", why=f"the role is {st or 'not a role of this entity'}: it runs nothing")
            elif holder != "ai":
                row.update(state="not an AI's", why="no AI holds this seat for the entity now (a person holding it "
                                                    "does their own work)")
            elif pending:
                row.update(state="waiting", why=(f"one at a time per role: {pending[0].get('assignment_id')} is still "
                                                 f"{pending[0].get('state')}"))
            elif d["review_seat"] == sid or kinds.get(str(d["review_seat"] or "")) != "person":
                row.update(state="waiting", why=(f"the review seat the catalogue names ({d['review_seat']}) is not "
                                                 "held by a person now, so no one could accept the draft"))
            else:
                why = role_run.refusal(vsb, sid, DUTY_ACT, row["uses"], DUTY_BUDGET, shared=shared)
                row.update(state="waiting", why=f"refused: {why}") if why else row.update(state="due")
            out.append(row)
    return out


def file(vsb: Dict[str, Any], duty_key: str, me: str, here, user: Any = None, *, by_switch: bool = False) -> Dict[str, Any]:
    """One due duty filed as an assignment of the entity (its commission proposed): by the entity's owner by hand, or
    by the switch's job. Opens nothing."""
    from agentic_core.auth import entity_service as es
    from agentic_core.org import assignments as A
    from agentic_core.org import design as _design
    if not by_switch:
        if _design.is_machine(user) or es.looks_like(user) or es.acting() is not None:
            raise A.Refused(403, MACHINE)
        if me != here.owner_id:
            raise A.Refused(403, NOT_OWNER)
    vid = str(vsb.get("vsb_id") or "")
    row = next((r for r in due(vsb, here, only=str(duty_key)) if r["duty_key"] == duty_key), None)
    if row is None or row["state"] != "due":
        raise A.Refused(409, NOT_DUE.format(why=(row or {}).get("why") or (row or {}).get("state")
                                            or "no recurring duty of the catalogue has that key"))
    a = A.create(vid, me if not by_switch else BY_SWITCH, here,
                 objective=f"{row['duty']} ({row['period']})", responsible_seat=row["seat_id"],
                 expected_output=row["output"], acceptance_criterion=row["acceptance"],
                 review_seat=row["review_seat"],
                 standing_duty={"seat_id": row["seat_id"], "duty_key": row["duty_key"], "period": row["period"],
                                "every": row["every"], "uses": row["uses"], "review_seat": row["review_seat"],
                                "filed_by": BY_SWITCH if by_switch else me})
    _log.info("role duties: filed %s for %s/%s", duty_key, vid, a["assignment_id"])
    return a


# ── the switch's job (org.role_duties; OFF by default) ─────────────────────────────────────────────────────────────
def _entities() -> List[str]:
    from agentic_core.org import observations
    return observations._entities()


def _fixed_order() -> List[str]:
    """Every scope the job reads, in its one fixed order: the entities' ids sorted, then Workstation's own."""
    from agentic_core.org import platform_org
    return [*_entities(), platform_org.PLATFORM]


def _order(resume_at: Optional[str] = None) -> List[str]:
    """THE order a run reads its scopes in - the one function scheduled() and every reader of the run's order use: the
    fixed order turned so that the resume scope comes first (fair: none waits behind the same ones twice). The resume
    scope is `resume_at` when given, else the one the last finished run's own record named first not reached
    (_last_resume). PR 501 CI fix: the run once applied the last run's record and this did not, so what the run said
    it had not reached could disagree with the order it actually took."""
    order = _fixed_order()
    after = resume_at if resume_at is not None else _last_resume()
    if after in order:
        i = order.index(after)
        order = order[i:] + order[:i]
    return order


def _clock() -> float:
    """The run's own clock for its share of the job's seconds (PR 501 CI fix: read here alone, so a test's clock for
    the run is not advanced by any other reader of time.monotonic in the process, a background thread's included)."""
    return time.monotonic()


def _scope(vid: str):
    """(the scope's record, its Here) for the switch's filing, or (None, why) when it files nothing."""
    from agentic_core.org import platform_org
    if vid == platform_org.PLATFORM:
        #  G135 (FU-3253) - Workstation's own organisation, on its own records: its owner is its administrators
        #  (persons) for the switch's filing; with none, nothing of Workstation's is filed
        here = platform_org.switch_here()
        return (platform_org.record(), here) if here.owner_id else (None, "no live administrator")
    from agentic_core.api import vsb as _vsb
    from agentic_core.org import comms
    v = _vsb._load_vsb(vid)
    if not isinstance(v, dict):
        return None, "no record"
    here = comms.Here(vid)
    return (v, here) if here.owner_id else (None, "no owner")


def _due_now(vid: str, shared: Dict[str, Any]):
    """One scope's due duties read ONCE: (record, here, its assignments, its seats' holders, the due rows)."""
    from agentic_core.org import assignments as A
    v, here = _scope(vid)
    if v is None:
        return None, here, [], None, []
    rows = A.read_all(str(v.get("vsb_id") or vid))
    kinds = A.seat_kinds(str(v.get("vsb_id") or vid), here)
    return v, here, rows, kinds, [r for r in due(v, here, rows=rows, shared=shared, kinds=kinds) if r["state"] == "due"]


def _each_due(shared: Optional[Dict[str, Any]] = None):
    from agentic_core.org import design as _design
    shared = shared if shared is not None else shared_reads()
    for vid in _fixed_order():                          # whether any is due: the order is not read here
        try:
            with _design.read_once(shared.get("catalogue")):     # the run's one catalogue; the scope's design once
                v, _here, _rows, _k, due_rows = _due_now(vid, shared)
        except Exception:                               # noqa: BLE001 - a scope not read has nothing due here
            due_rows = []
        yield vid, due_rows


def any_due() -> bool:
    """The kind's due(): some entity has a duty due now (the catalogue, census and queue read once)."""
    return any(rows for _v, rows in _each_due())


def _file_scope(v: Dict[str, Any], here, rows, kinds, due_rows) -> Dict[str, Any]:
    """One scope's due duties filed in ONE pass from the one due() read (one per seat: one at a time per role)."""
    from agentic_core.org import assignments as A
    vid = str(v.get("vsb_id") or "")
    seen, specs = set(), []
    for r in due_rows:
        if r["seat_id"] in seen:
            continue
        seen.add(r["seat_id"])
        specs.append({"objective": f"{r['duty']} ({r['period']})", "responsible_seat": r["seat_id"],
                      "expected_output": r["output"], "acceptance_criterion": r["acceptance"],
                      "review_seat": r["review_seat"],
                      "standing_duty": {"seat_id": r["seat_id"], "duty_key": r["duty_key"], "period": r["period"],
                                        "every": r["every"], "uses": r["uses"], "review_seat": r["review_seat"],
                                        "filed_by": BY_SWITCH}})
    got = A.create_duties(vid, BY_SWITCH, here, specs, kinds=kinds, rows=rows) if specs else []
    out: Dict[str, Any] = {}
    for spec, a in zip(specs, got):
        if isinstance(a, dict):
            out.setdefault("filed", []).append(a["assignment_id"])
            _log.info("role duties: filed %s for %s/%s", spec["standing_duty"]["duty_key"], vid, a["assignment_id"])
        else:                                           # a duty not filed is said, never skipped
            out.setdefault("not_filed", []).append(f"{spec['standing_duty']['duty_key']}: {type(a).__name__}")
    return out


def _last_resume() -> Optional[str]:
    """The scope the last finished run of this job did not reach first, read from that run's own record (the job
    queue's result), or None."""
    import re
    from agentic_core.organism import jobs as J
    try:
        done = [j for j in J.fold(J.read_rows()).values() if j.get("kind") == JOB_KIND and j.get("result")]
    except Exception:                                   # noqa: BLE001 - not read: the fixed order
        return None
    if not done:
        return None
    last = max(done, key=lambda j: (str(j.get("ended_at") or ""), int(j.get("order") or 0)))
    m = re.search(r'"resume_at": "([^"]+)"', str(last.get("result")))
    return m.group(1) if m else None


def scheduled(check: Any = None, budget_seconds: Optional[float] = None, resume_at: Optional[str] = None) -> str:
    """The job's one run (only while the Owner's switch is on): each scope's due duties filed as assignments, the
    loop's stop read before each. It opens, authorises and accepts nothing.
    G135 (review 2): each scope's duties are read ONCE (one due() per scope, never one per filing) and filed in one
    pass; what every scope reads alike (catalogue, census, queue) is read once per run. The run starts no new scope
    past RUN_SHARE of the job's seconds: the scopes it did not reach are NAMED in its record (not_reached, and
    resume_at, the first of them) and come FIRST in the next run - none is skipped in silence."""
    from agentic_core.org import design as _design
    from agentic_core.org import observations
    from agentic_core.organism import jobs as J
    if budget_seconds is None:
        budget_seconds = RUN_SHARE * float(J.JOB_KINDS[JOB_KIND]["limits"]["seconds"])
    started = _clock()
    order = _order(resume_at)
    shared = shared_reads()
    out: Dict[str, Any] = {}
    filed = 0
    not_reached: List[str] = []
    for n, vid in enumerate(order):
        if observations._stopped():
            raise J.JobStopped(observations.STOPPED)
        if check is not None:
            check()
        if _clock() - started > budget_seconds:
            not_reached = order[n:]
            break
        try:
            #  PR 501 CI fix: every reader of the scope (its Here, members, seats, role states) takes the run's one
            #  catalogue and reads the scope's design once (agentic_core/org/design.py read_once)
            with _design.read_once(shared.get("catalogue")):
                v, here, rows, kinds, due_rows = _due_now(vid, shared)
                if v is None:
                    continue
                got = _file_scope(v, here, rows, kinds, due_rows)
        except Exception as e:                          # noqa: BLE001 - a scope not read files nothing; said
            out[vid] = {"unread": type(e).__name__}
            continue
        if got:
            out[vid] = {"filed": len(got.get("filed") or []), **({"not_filed": got["not_filed"]}
                                                                  if got.get("not_filed") else {})}
            filed += len(got.get("filed") or [])
    if not_reached:
        _log.warning("role duties: %d scope(s) not reached this run (first next run): %s", len(not_reached),
                     ", ".join(not_reached))
    said = {"resume_at": not_reached[0] if not_reached else None, "not_reached": not_reached,
            "filed_count": filed, "opened": 0, "accepted": 0,
            "seconds": round(_clock() - started, 1), "filed": out}
    return json.dumps(said)[:4000]


def switch_said() -> Dict[str, Any]:
    try:
        from agentic_core.organism.heartbeat import heartbeat
        on = bool(heartbeat.job_switch(SWITCH))
    except Exception:                                   # noqa: BLE001 - not read: said as off (fail closed)
        on = False
    return {"switch": SWITCH, "on": on, "said": ON_SAID if on else OFF_SAID, "set_by": "the Owner only"}
