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


def due(vsb: Dict[str, Any], here, rows: Optional[List[Dict[str, Any]]] = None,
        only: Optional[str] = None) -> List[Dict[str, Any]]:
    """Every recurring duty of the catalogue read for this entity now: due, filed, waiting (with why) or not active.
    G135: the states and the seats' holders read once for every duty; `only` reads one duty's seat alone."""
    from agentic_core.api import swarm as _swarm
    from agentic_core.org import assignments as A
    from agentic_core.org import role_run
    vid = str(vsb.get("vsb_id") or "")
    rows = A.read_all(vid) if rows is None else rows
    states = role_run.role_states(vsb)
    kinds = A.seat_kinds(vid, here)
    out = []
    for seat in _swarm.catalogue():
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
                why = role_run.refusal(vsb, sid, DUTY_ACT, row["uses"], DUTY_BUDGET)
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


def _each_due():
    from agentic_core.api import vsb as _vsb
    from agentic_core.org import comms
    for vid in _entities():
        try:
            v = _vsb._load_vsb(vid)
            if not isinstance(v, dict):
                continue
            here = comms.Here(vid)
            if not here.owner_id:
                continue
            yield v, here, [r for r in due(v, here) if r["state"] == "due"]
        except Exception as e:                          # noqa: BLE001 - an entity not read files nothing; said
            yield {"vsb_id": vid, "_unread": type(e).__name__}, None, []
    #  G135 (FU-3253) - Workstation's own organisation, on its own records: its owner is its administrators (persons)
    #  for the switch's filing; with none, nothing of Workstation's is filed
    from agentic_core.org import platform_org
    try:
        here = platform_org.switch_here()
        if here.owner_id:
            v = platform_org.record()
            yield v, here, [r for r in due(v, here) if r["state"] == "due"]
    except Exception as e:                              # noqa: BLE001 - not read: files nothing; said
        yield {"vsb_id": platform_org.PLATFORM, "_unread": type(e).__name__}, None, []


def any_due() -> bool:
    """The kind's due(): some entity has a duty due now."""
    return any(rows for _v, _h, rows in _each_due())


def scheduled(check: Any = None) -> str:
    """The job's one run (only while the Owner's switch is on): each entity's due duties filed as assignments, the
    loop's stop read before each. It opens, authorises and accepts nothing."""
    from agentic_core.org import observations
    out: Dict[str, Any] = {}
    for v, here, rows in _each_due():
        vid = str(v.get("vsb_id"))
        if v.get("_unread"):
            out[vid] = {"unread": v["_unread"]}
            continue
        for r in rows:
            if observations._stopped():
                from agentic_core.organism import jobs
                raise jobs.JobStopped(observations.STOPPED)
            if check is not None:
                check()
            try:
                a = file(v, r["duty_key"], BY_SWITCH, here, by_switch=True)
                out.setdefault(vid, {}).setdefault("filed", []).append(a["assignment_id"])
            except Exception as e:                      # noqa: BLE001 - a duty not filed is said, never skipped
                out.setdefault(vid, {}).setdefault("not_filed", []).append(f"{r['duty_key']}: {type(e).__name__}")
    return json.dumps({"filed": out, "opened": 0, "accepted": 0}, sort_keys=True)[:2000]


def switch_said() -> Dict[str, Any]:
    try:
        from agentic_core.organism.heartbeat import heartbeat
        on = bool(heartbeat.job_switch(SWITCH))
    except Exception:                                   # noqa: BLE001 - not read: said as off (fail closed)
        on = False
    return {"switch": SWITCH, "on": on, "said": ON_SAID if on else OFF_SAID, "set_by": "the Owner only"}
