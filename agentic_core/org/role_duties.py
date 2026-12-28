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
configure, an administrator's) files each due duty on the beat. Even then it decides nothing and accepts nothing: an
organisation's commission is moved on its owner's decision alone (W2013), so the filed assignment waits for its owner to
open it, by hand, or by the STANDING ORDER they gave in person for these duties (G145, agentic_core/org/
standing_order.py: typed back, dated, withdrawable, none by default); and its draft waits for the person the catalogue
names to accept or return it.

WHO REVIEWS in an organisation with no person in the named seat (G145): the catalogue names a review seat; where no
person holds it, the organisation's owner reviews (P18.8's scale ladder, L1 Owner-only: the owner holds every person's
seat), and the duty says for which seat (review_for). Never the seat that worked, never an AI.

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
ON_SAID = ("on: the beat files each due duty as an assignment; a person opens each, by hand or by the standing order the "
           "organisation's owner gave in person, and only the named person accepts it")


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


def reviewer(duty: Dict[str, Any], sid: str, kinds) -> tuple:
    """(the seat that reviews this duty here now, the named seat it stands in for or None): the catalogue's named seat
    when a person holds it, else the organisation's owner; (None, None) when no person can."""
    named = str(duty.get("review_seat") or "")
    if named and named != sid and kinds.get(named) == "person":
        return named, None
    if named and named != "owner" and kinds.get("owner") == "person":
        return "owner", named
    return None, None


def _from_duty(a: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    f = a.get("from_duty")
    return f if isinstance(f, dict) else None


def shared_reads() -> Dict[str, Any]:
    """G135 (review 2) - what every duty of every scope reads the same in one run, read ONCE: the catalogue, the
    census's ids and the job queue folded (role_run.refusal's `shared`)."""
    from agentic_core.api import swarm as _swarm
    from agentic_core.organism import jobs as J
    return {"catalogue": _swarm.catalogue(), "census": _swarm._census_ids(), "jobs": J.fold(J.read_rows())}


def _sent_back(a: Dict[str, Any]) -> bool:
    """G145 (P18.6 clause 2) - a duty of an EARLIER period whose draft a person sent back: its run is spent (one run an
    assignment), so it no longer holds the role's next period, whose run reads the lesson kept from it."""
    f, checks = _from_duty(a) or {}, a.get("checks") or []
    return a.get("state") == "open" and isinstance(a.get("run"), dict) and bool(checks) \
        and checks[-1].get("met") is False and f.get("period") != period(str(f.get("every")))


def _spent(a: Dict[str, Any], jobs: Any) -> bool:
    """G164 review 2 - a duty of an EARLIER period whose one run ended with nothing delivered (refused because its order was
    withdrawn, failed, or abandoned after a crash): it stays open with its reason and is never run again, and it no
    longer holds the role's next period. A job the store no longer keeps ended long ago; a store not read frees nothing."""
    f, run = _from_duty(a) or {}, a.get("run")
    if a.get("state") != "open" or not isinstance(run, dict) or not run.get("job_id") \
            or f.get("period") == period(str(f.get("every"))):
        return False
    folded = jobs()
    return folded is not None and (folded.get(run["job_id"]) or {}).get("state") not in ("queued", "leased")


def _jobs_once(shared: Dict[str, Any]) -> Any:
    """The job queue folded, read at most once and only when asked for; None when it could not be read."""
    got: List[Any] = [shared["jobs"]] if shared.get("jobs") is not None else []

    def read() -> Any:
        if not got:
            from agentic_core.organism import jobs as J
            try:
                got.append(J.fold(J.read_rows()))
            except Exception:                           # noqa: BLE001 - not read: nothing is freed
                got.append(None)
        return got[0]
    return read


def due(vsb: Dict[str, Any], here, rows: Optional[List[Dict[str, Any]]] = None,
        only: Optional[str] = None, shared: Optional[Dict[str, Any]] = None,
        kinds: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """Every recurring duty of the catalogue read for this entity now: due, filed, waiting (with why) or not active.
    G135: the states and the seats' holders read once for every duty; `only` reads one duty's seat alone.
    G135 (review 2): `shared` (shared_reads()) and `kinds` (assignments.seat_kinds) may be handed in, read once."""
    from agentic_core.api import swarm as _swarm
    from agentic_core.org import assignments as A
    from agentic_core.org import role_run, role_terms
    vid = str(vsb.get("vsb_id") or "")
    rows = A.read_all(vid) if rows is None else rows
    cadence = role_terms.now(vid)["cadence"]            # G145 - a duty's period as its owner decided it, else the record's
    states = role_run.role_states(vsb)
    kinds = A.seat_kinds(vid, here) if kinds is None else kinds
    shared = {**(shared or {}), "states": states}
    jobs = _jobs_once(shared)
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
                   and a.get("state") in ("open", "delivered") and not _sent_back(a) and not _spent(a, jobs)]
        for d in duties:
            d = {**d, "every": cadence.get(d["key"], d["every"])}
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
            elif reviewer(d, sid, kinds)[0] is None:
                row.update(state="waiting", why=(f"the review seat the catalogue names ({d['review_seat']}) is not "
                                                 "held by a person now, so no one could accept the draft"))
            else:
                row["review_seat"], stands_for = reviewer(d, sid, kinds)
                if stands_for:
                    row["review_for"] = stands_for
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
                                **({"review_for": row["review_for"]} if row.get("review_for") else {}),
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
    """The kind's due(): some scope has a duty due now, one filed that its owner's standing order opens, or a standing
    IVVA finding that is no role's work yet (G145); the catalogue, census, queue and IVVA's runs read once."""
    shared = shared_reads()
    return any(_waits_on_order(vid, shared) or _finding_waits(vid, shared) for vid in _fixed_order()) or any(rows for _v, rows in _each_due(shared))


def unopened(rows: List[Dict[str, Any]], order: Optional[Dict[str, Any]], shared: Dict[str, Any]) -> List[Dict[str, Any]]:
    """G145 - the scope's filed duties of the period now that nobody opened and its live standing order covers."""
    from agentic_core.org import standing_order
    if order is None:
        return []
    now_terms = shared.setdefault("terms", standing_order.terms(shared.get("catalogue")))
    return [a for a in rows if a.get("state") == "open" and not a.get("run") and a.get("holder") == "ai"
            and _from_duty(a) and _from_duty(a).get("period") == period(str(_from_duty(a).get("every")))
            and standing_order.covers(order, _from_duty(a), now_terms)]


def _waits_on_order(vid: str, shared: Dict[str, Any]) -> bool:
    from agentic_core.auth import entity_service as es
    from agentic_core.org import assignments as A
    from agentic_core.org import role_run, standing_order
    try:
        order = standing_order.live(vid)
        if order is None or es.live(vid) is None:
            return False
        waiting = unopened(A.read_all(vid), order, shared)
        if not waiting:
            return False
        v, here = _scope(vid)                           # one a seat's bounds refuse now is not due on every beat
        now = {**shared, "states": role_run.role_states(v)}
        return any(role_run.refusal(v, str(a.get("responsible_seat")), DUTY_ACT, list(_from_duty(a).get("uses") or []),
                                    DUTY_BUDGET, shared=now) is None for a in waiting)
    except Exception:                                   # noqa: BLE001 - a scope not read has nothing to open here
        return False


def _ivva_runs(shared: Dict[str, Any]) -> List[Dict[str, Any]]:
    """IVVA's runs, read once per beat (read only; nothing here reaches IVVA)."""
    if "ivva_runs" not in shared:
        from agentic_core.ivva import agency
        shared["ivva_runs"] = agency.runs()
    return shared["ivva_runs"]


def _file_findings(vid: str, here, kinds, shared: Dict[str, Any]) -> int:
    """G145 (P18.4 clause 6) - the scope's standing IVVA findings filed to the roles that own them."""
    from agentic_core.org import assignments as A
    from agentic_core.org import ivva_findings as IF
    runs = _ivva_runs(shared)
    return IF.file_by_switch(vid, here, A.read_all(vid), kinds, runs, BY_SWITCH) if IF.findings(vid, runs) else 0


def _finding_waits(vid: str, shared: Dict[str, Any]) -> bool:
    from agentic_core.org import assignments as A
    from agentic_core.org import ivva_findings as IF
    try:
        runs = _ivva_runs(shared)
        if not IF.findings(vid, runs):
            return False
        waiting = IF.unfiled(vid, A.read_all(vid), runs)
        if not waiting:
            return False
        _v, here = _scope(vid)
        kinds = A.seat_kinds(vid, here)
        return kinds.get("owner") == "person" and any(IF.owning_seat(f, kinds) for f in waiting)
    except Exception:                                   # noqa: BLE001 - not read: nothing to file here
        return False


def _open_scope(v: Dict[str, Any], kinds, shared: Dict[str, Any]) -> Dict[str, Any]:
    """G145 - one scope's filed duties opened on its owner's standing order, when one stands (none by default)."""
    from agentic_core.org import assignments as A
    from agentic_core.org import role_run, standing_order
    vid = str(v.get("vsb_id") or "")
    if standing_order.live(vid) is None:
        return {}
    got = role_run.open_on_order(v, A.read_all(vid), kinds,
                                 {**shared, "states": role_run.role_states(v)})
    return {k: x for k, x in got.items() if x}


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
                                        **({"review_for": r["review_for"]} if r.get("review_for") else {}),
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
    loop's stop read before each. It opens a duty only on the standing order its scope's owner gave in person
    (agentic_core/org/standing_order.py; none by default), decides nothing and accepts nothing.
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
    filed = opened = 0
    not_reached: List[str] = []
    for n, vid in enumerate(order):
        if observations._stopped():
            raise J.JobStopped(observations.STOPPED)
        if check is not None:
            check()
        if _clock() - started >= budget_seconds:             # at its share, not past it: a coarse clock (Windows) may not have moved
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
                got.update(_open_scope(v, kinds, shared))
                n_ivva = _file_findings(vid, here, kinds, shared)
                if n_ivva:
                    got["ivva_findings"] = n_ivva
        except Exception as e:                          # noqa: BLE001 - a scope not read files nothing; said
            out[vid] = {"unread": type(e).__name__}
            continue
        if got:
            out[vid] = {"filed": len(got.get("filed") or []),
                        **({"opened": len(got["opened"])} if got.get("opened") else {}),
                        **({"ivva_findings": got["ivva_findings"]} if got.get("ivva_findings") else {}),
                        **{k: got[k] for k in ("not_filed", "not_opened") if got.get(k)}}
            filed += len(got.get("filed") or [])
            opened += len(got.get("opened") or [])
    if not_reached:
        _log.warning("role duties: %d scope(s) not reached this run (first next run): %s", len(not_reached),
                     ", ".join(not_reached))
    said = {"resume_at": not_reached[0] if not_reached else None, "not_reached": not_reached,
            "filed_count": filed, "opened": opened, "accepted": 0,
            "seconds": round(_clock() - started, 1), "filed": out}
    return json.dumps(said)[:4000]


def switch_said() -> Dict[str, Any]:
    try:
        from agentic_core.organism.heartbeat import heartbeat
        on = bool(heartbeat.job_switch(SWITCH))
    except Exception:                                   # noqa: BLE001 - not read: said as off (fail closed)
        on = False
    return {"switch": SWITCH, "on": on, "said": ON_SAID if on else OFF_SAID, "set_by": "the Owner only"}
