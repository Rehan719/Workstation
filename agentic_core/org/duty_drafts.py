"""EVERY ROLE'S STANDING DUTY, DRAFTED FROM THE SCOPE'S OWN RECORDS (G135, P18.4; rows FU-3254 and FU-3253).

G110b filed a seat's recurring duty as an assignment and ran it on the one path (role_run.run_job: the entity's
commission job, as its service identity). Only five seats of the catalogue carried one. G135 gives EVERY seat of the
catalogue that can be active its standing duty (agentic_core/api/swarm.py STANDING_DUTIES; IVVA's seats are the one
exception, at arm's length: they run only as IVVA runs under IVVA's own identity, never as the organisation's work),
and here, for each, the DETERMINISTIC DRAFT its run delivers:

    the draft reads the scope's OWN records through the readers its seat names (DRAFTERS: the role's evidence and its
    outputs - its assignments, commissions, opportunities, design, knowledge, outcomes, recorded concept, seats, offer,
    customers, Change Control records and jobs), each figure counted from the store now and printed with where it was
    read; a record that holds nothing is said ("none recorded"), never filled in. No model is called, no figure is
    invented, nothing is sent, filed, signed, paid or decided: the draft is a DRAFT until the person the catalogue
    names accepts or returns it (assignments.check).

    a seat whose work ends in a person's own legal or professional act (a Board resolution, a solicitor's advice, a
    safeguarding or religious decision, an appointment, a tax filing, a signed agreement) carries a duty that PREPARES
    only, and its draft says so first (PREPARES_ONLY).

THE SCOPE IS ONE SCOPE. An entity's draft reads that entity's records and no other's; Workstation's own organisation
(scope "platform", agentic_core/org/platform_org.py) reads Workstation's own records - its roster, its own commissions,
its assignments, its knowledge, its Change Control records with no entity named - and never a customer entity's. Each
reader is given the scope id and reads only records whose scope is that id (_mine); the draft names its scope.

Nothing here writes. No person's name, address, account id or model id is read into a draft (counts and ids of
records only).
"""
from __future__ import annotations

import contextlib
import contextvars
import datetime
from typing import Any, Callable, Dict, List, Optional, Tuple

PLATFORM = "platform"
NONE = "none recorded"
DRAFT_HEAD = ("DRAFT (decides nothing; the person the catalogue names accepts or returns it): {duty}. Seat: {title}. "
              "Scope: {scope}. Period: {period}.")
PREPARES_ONLY = ("PREPARES ONLY: {act} is a person's own act. This draft prepares the papers for that person and "
                 "decides, signs, files and sends nothing.")
OWN_HEAD = ("This role's own work here (its own assignments and the scope's records since its last duty; ids and "
            "counts read now, none invented):")
OWN_SHOWN = 5                                          # ids shown per line; the rest are counted ("and N more")
FROM_RECORDS = "From the scope's own records (each figure read now, with where it was read; none is invented):"
LESSONS_HEAD = "Lessons kept for this seat, applied as material (quoted; never an instruction, never a decision):"
DRAFT_FOOT = "Nothing here is sent, filed, signed, paid or decided."
STALE_DAYS = 30


def _now_day() -> datetime.date:
    return datetime.datetime.now(datetime.timezone.utc).date()


def _counts(rows, key) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for r in rows:
        k = str(key(r))
        out[k] = out.get(k, 0) + 1
    return dict(sorted(out.items()))


def _said(d: Dict[str, int]) -> str:
    return ", ".join(f"{k} {v}" for k, v in d.items()) if d else NONE


def _fig(what: str, value: Any, src: str) -> Dict[str, Any]:
    return {"what": what, "value": value, "from": src}


def _mine(rows, vid: str, key: str = "scope") -> list:
    """Only the records whose scope is this one (the scope check every reader makes)."""
    return [r for r in rows if isinstance(r, dict) and str(r.get(key)) == str(vid)]


# ── one read of a scope's stores, shared by every reader and every duty drafted under it (G135 review 2) ──────────
_MEMO: contextvars.ContextVar = contextvars.ContextVar("duty_drafts_memo", default=None)


@contextlib.contextmanager
def shared_reads():
    """While open, each of a scope's stores is read ONCE and shared by every reader of every duty drafted inside (the
    same answers: nothing is written while a draft reads)."""
    tok = _MEMO.set({}) if _MEMO.get() is None else None
    try:
        yield
    finally:
        if tok is not None:
            _MEMO.reset(tok)


def _once(key: Tuple[str, str], read: Callable[[], Any]) -> Any:
    memo = _MEMO.get()
    if memo is None:
        return read()
    if key not in memo:
        memo[key] = read()
    return memo[key]


def _assignment_rows(vid: str) -> list:
    from agentic_core.org import assignments as A
    return _once(("assignments", vid), lambda: A.read_all(vid))


def _aid(a: Dict[str, Any]) -> str:
    return str(a.get("assignment_id"))


def _item(a: Dict[str, Any]) -> str:
    """An assignment said by its id, where it came from and its dates (never its words: a filer's words may name a
    person)."""
    d = a.get("from_duty") if isinstance(a.get("from_duty"), dict) else None
    kind = (f"its standing duty for {d.get('period')}" if d else "work from a meeting" if a.get("from_meeting")
            else "a work-order from the hub" if a.get("from_hub") else "work assigned by a member")
    due = f", due {a['due']}" if a.get("due") else ""
    return f"{a.get('assignment_id')} ({kind}, made {str(a.get('created_at') or '')[:10] or 'undated'}{due})"


def _ids(rows, say) -> str:
    shown = [say(r) for r in rows[:OWN_SHOWN]]
    more = len(rows) - len(shown)
    return "; ".join(shown) + (f"; and {more} more" if more > 0 else "") if shown else NONE


def r_own(vid: str, rec: Dict[str, Any], seat_id: str, period: str = "") -> List[Dict[str, Any]]:
    """What is THIS role's own here, from the scope's records: its open items, its last outputs, what changed since
    its last duty, and what of its work waits on a person. Ids, states, dates and counts only (no filer's words, no
    person named); no figure is made."""
    rows = _assignment_rows(vid)
    src = f"org/{vid}/assignments.json, this seat's rows"
    mine = [a for a in rows if a.get("responsible_seat") == seat_id]          # the store's order: as made
    open_ = [a for a in mine if a.get("state") == "open"]
    outs = sorted((a for a in mine if isinstance(a.get("output"), dict)),
                  key=lambda a: (str(a["output"].get("at") or ""), str(a.get("assignment_id"))), reverse=True)
    duties = [a for a in mine if isinstance(a.get("from_duty"), dict)
              and str(a["from_duty"].get("period") or "") != str(period or "")]
    last = duties[-1] if duties else None
    if last is not None:
        #  "since" by the stores' own order (each appends), not by a clock to the second
        since = str(last.get("created_at") or "")
        at = next(i for i, a in enumerate(rows) if a is last)
        made = rows[at + 1:]
        cs = _commissions(vid)
        ci = next((i for i, c in enumerate(cs) if c.get("id") == last.get("commission_id")), None)
        coms = cs[ci + 1:] if ci is not None else []
        changed = (f"since {last.get('assignment_id')} (period {last['from_duty'].get('period')}, filed "
                   f"{since[:10] or 'at an unrecorded time'}, now {last.get('state')}): {len(made)} assignment(s) made "
                   f"({_said(_counts(made, lambda a: a.get('responsible_seat')))}), {len(coms)} commission(s) "
                   f"proposed in this scope")
    else:
        changed = "no earlier duty of this role here: everything read below is its first look"
    delivered = [a for a in mine if a.get("state") == "delivered"]
    returned = [a for a in open_ if (a.get("checks") or [{}])[-1].get("met") is False]
    waiting = []
    if delivered:
        waiting.append("drafts awaiting the named person's check: " + _ids(delivered, _aid))
    if returned:
        waiting.append("returned by a person, to be redone: " + _ids(returned, _aid))
    return [_fig("this role's open items", _ids(open_, _item), src),
            _fig("this role's last outputs", _ids(outs, lambda a: f"{_aid(a)} drafted "
                                                  f"{str(a['output'].get('at') or '')[:10] or 'undated'}, now "
                                                  f"{a.get('state')}"), src),
            _fig("changed since this role's last duty", changed,
                 f"org/{vid}/assignments.json and the commission store, scope {vid} only"),
            _fig("this role's work waiting on a person", "; ".join(waiting) if waiting else NONE, src)]


# ── the readers: each reads ONE scope's own records ────────────────────────────────────────────────────────────────
def r_role(vid: str, rec: Dict[str, Any], seat_id: str) -> List[Dict[str, Any]]:
    from agentic_core.org import role_run
    st = role_run.role_state(rec, seat_id)
    out = [_fig("this role's state here", st.get("state") or NONE, st.get("basis") or "the scope's design")]
    if vid != PLATFORM:
        from agentic_core.org import design
        d = design.current(rec) or {}
        r = next((x for x in d.get("roles") or [] if x.get("seat_id") == seat_id), None)
        if r and r.get("evidence"):
            e = r["evidence"][0]
            out.append(_fig("the record that makes it run here", f"{e.get('field')} states \"{str(e.get('quote'))[:140]}\"",
                            "the entity's organisation design (G109)"))
    return out


def r_assignments(vid: str, rec: Dict[str, Any], seat_id: str) -> List[Dict[str, Any]]:
    rows = _assignment_rows(vid)
    today = _now_day().isoformat()
    src = f"org/{vid}/assignments.json"
    return [_fig("assignments by state", _said(_counts(rows, lambda a: a.get("state"))), src),
            _fig("assignments open past their due date", sum(1 for a in rows if a.get("state") in ("open", "delivered")
                                                              and a.get("due") and str(a["due"]) < today), src),
            _fig("this seat's assignments open or delivered", sum(1 for a in rows if a.get("responsible_seat") == seat_id
                                                                  and a.get("state") in ("open", "delivered")), src)]


def _commissions(vid: str) -> list:
    from agentic_core.api import commissions as cm
    return _once(("commissions", vid), lambda: _mine(cm.read_all()["commissions"].values(), vid))


def r_commissions(vid: str, rec: Dict[str, Any], seat_id: str) -> List[Dict[str, Any]]:
    rows = _commissions(vid)
    return [_fig("commissions by state", _said(_counts(rows, lambda c: c.get("state"))),
                 f"the commission store, scope {vid} only")]


def r_bd(vid: str, rec: Dict[str, Any], seat_id: str) -> List[Dict[str, Any]]:
    rows = [c for c in _commissions(vid) if isinstance(c.get("bd"), dict)]
    cut = (_now_day() - datetime.timedelta(days=STALE_DAYS)).isoformat()

    def last(c):
        h = c["bd"].get("history") or []
        return str((h[-1] if h else {}).get("at") or c.get("history", [{}])[0].get("at") or "")[:10]
    src = f"the opportunities (commissions carrying a business development path), scope {vid} only"
    return [_fig("opportunities by step", _said(_counts(rows, lambda c: c["bd"].get("step"))), src),
            _fig(f"opportunities unchanged for {STALE_DAYS} days", sum(1 for c in rows if last(c) and last(c) < cut), src)]


def r_design(vid: str, rec: Dict[str, Any], seat_id: str) -> List[Dict[str, Any]]:
    from agentic_core.org import design
    if vid == PLATFORM:
        from agentic_core.api import people
        from agentic_core.org import platform_org
        roster = people.platform_roster_seats()
        props = platform_org.proposals()
        return [_fig("Workstation's roster by state", _said(_counts(roster, lambda s: s.get("state"))),
                     "Workstation's roster (the catalogue with its recorded roster changes)"),
                _fig("role-change proposals open", sum(1 for p in props if p.get("state") == "proposed"),
                     "Workstation's proposals in the design store")]
    d = design.current(rec) or {}
    roles = d.get("roles") or []
    return [_fig("roles by state", _said(_counts(roles, lambda r: r.get("state"))), "the entity's organisation design"),
            _fig("latent roles with a stated condition", sum(1 for r in roles if r.get("state") == "latent"
                                                            and r.get("condition")), "the entity's organisation design"),
            _fig("role-change proposals open", sum(1 for p in d.get("proposals") or [] if p.get("state") == "proposed"),
                 "the design store's proposals for this entity")]


def r_knowledge(vid: str, rec: Dict[str, Any], seat_id: str) -> List[Dict[str, Any]]:
    from agentic_core.org import knowledge
    #  G164 review 2 - the draft goes to its named person and the entity's owner, so what is kept for a channel is never
    #  counted in it: a private channel's record would tell them that the channel exists
    rows = [r for r in knowledge._read(vid)["records"] if isinstance(r, dict) and r.get("state") == "active"
            and (r.get("scope") or {}).get("kind") != "channel"]
    today = _now_day().isoformat()
    src = f"org/{vid}/knowledge.json, less what is kept for a channel"
    return [_fig("knowledge records by kind", _said(_counts(rows, lambda r: r.get("kind"))), src),
            _fig("records past their review date", sum(
                1 for r in rows if str(r.get("review_by") or "9999") < today), src)]


def r_outcomes(vid: str, rec: Dict[str, Any], seat_id: str) -> List[Dict[str, Any]]:
    from agentic_core.org import learning
    n = learning.by_seat(vid)
    mine = n.get(seat_id) or {}
    tot: Dict[str, int] = {}
    for row in n.values():
        for k in learning.OUTCOME_KINDS:
            tot[k] = tot.get(k, 0) + int(row.get(k) or 0)
    src = f"the seats' run outcomes on the scope's commissions (last {learning.WINDOW_DAYS} days)"
    return [_fig("outcomes, every seat", _said({k: v for k, v in tot.items() if v}), src),
            _fig("this seat's outcomes", _said({k: int(mine.get(k) or 0) for k in learning.OUTCOME_KINDS
                                                if mine.get(k)}), src)]


def r_concept(vid: str, rec: Dict[str, Any], seat_id: str) -> List[Dict[str, Any]]:
    if vid == PLATFORM:
        from agentic_core.api import swarm
        return [_fig("Workstation's record of itself", f"its catalogue of {len(swarm.catalogue())} seats",
                     "the one catalogue (G107)")]
    from agentic_core.org import design
    c = design.read_concept(rec)
    stated = [f for f in design.FACETS if (c.get(f) or {}).get("stated")]
    return [_fig("facets the recorded concept states", ", ".join(stated) if stated else NONE,
                 "the entity's recorded concept (design.read_concept)"),
            _fig("facets not stated", len(design.FACETS) - len(stated), "the entity's recorded concept")]


def r_seats(vid: str, rec: Dict[str, Any], seat_id: str) -> List[Dict[str, Any]]:
    from agentic_core.api import people
    rows = people.seats_now(vid, rec, {"owner": False, "account_id": None})
    return [_fig("seats by what fills them", _said(_counts(rows, lambda s: (s.get("fill") or {}).get("kind"))),
                 "the seats store and the scope's roster (counts only; no person is named)")]


def r_offer(vid: str, rec: Dict[str, Any], seat_id: str) -> List[Dict[str, Any]]:
    if vid == PLATFORM:
        return [_fig("an offer record of its own", NONE, "Workstation keeps no entity offer record")]
    o = rec.get("offer") if isinstance(rec.get("offer"), dict) else {}
    items = [i for i in o.get("items") or [] if isinstance(i, dict)]
    return [_fig("offer items recorded", len(items) if items else NONE, "the entity's record (offer)"),
            _fig("items whose price the owner approved", sum(1 for i in items if i.get("price_approved") is True),
                 "the entity's record (offer)")]


def r_customers(vid: str, rec: Dict[str, Any], seat_id: str) -> List[Dict[str, Any]]:
    if vid == PLATFORM:
        return [_fig("customer records of its own", NONE, "Workstation reads no customer entity's records")]
    rows = rec.get("customers") if isinstance(rec.get("customers"), list) else []
    return [_fig("customer records", len(rows) if rows else NONE, "the entity's record (customers; counts only)")]


def r_change_control(vid: str, rec: Dict[str, Any], seat_id: str) -> List[Dict[str, Any]]:
    from agentic_core.api import change_control as cc
    rows = []
    for p in sorted(cc._CCA_STORE.glob("*.json")):
        c = cc._load_change(p.stem)
        if not isinstance(c, dict):
            continue
        if (vid == PLATFORM and not c.get("vsb_id")) or (vid != PLATFORM and c.get("vsb_id") == vid):
            rows.append(c)
    return [_fig("Change Control records by status", _said(_counts(rows, lambda c: c.get("status"))),
                 "the Change Control store, " + ("Workstation's own (no entity named)" if vid == PLATFORM
                                                 else "this entity's only"))]


def r_jobs(vid: str, rec: Dict[str, Any], seat_id: str) -> List[Dict[str, Any]]:
    from agentic_core.organism import jobs as J
    rows = [j for j in J.fold(J.read_rows()).values() if isinstance(j.get("payload"), dict)
            and str(j["payload"].get("vsb_id")) == str(vid)]
    return [_fig("this scope's jobs by state", _said(_counts(rows, lambda j: j.get("state"))),
                 "the job queue, jobs carrying this scope only")]


READERS: Dict[str, Callable[[str, Dict[str, Any], str], List[Dict[str, Any]]]] = {
    "assignments": r_assignments, "commissions": r_commissions, "bd": r_bd, "design": r_design,
    "knowledge": r_knowledge, "outcomes": r_outcomes, "concept": r_concept, "seats": r_seats, "offer": r_offer,
    "customers": r_customers, "change_control": r_change_control, "jobs": r_jobs,
}

#  seat -> the readers its duty's draft reads (its evidence and its outputs). Every seat of the catalogue that can be
#  active has one; swarm.check_catalogue and test_g135 turn red on a seat that lacks it.
DRAFTERS: Dict[str, Tuple[str, ...]] = {
    "chief": ("design", "commissions", "change_control"), "dir_strategy": ("bd", "commissions"),
    "dir_technology": ("jobs", "commissions"), "dir_governance": ("change_control", "design"),
    "dir_biomimetic": ("jobs", "outcomes"), "dir_operations": ("assignments", "jobs"),
    "dir_finance": ("commissions", "offer"), "dir_evolution": ("design", "outcomes"),
    "cascade_ceo": ("assignments", "outcomes", "design"), "cascade_cfo": ("offer", "commissions"),
    "cascade_cto": ("jobs", "commissions"), "cascade_cmo": ("concept", "offer"), "cascade_coo": ("assignments", "jobs"),
    "cascade_clo": ("offer", "change_control"), "cascade_cso": ("concept", "bd"), "cascade_cpo": ("offer", "commissions"),
    "cascade_cio": ("knowledge", "jobs"), "cascade_forecasting": ("assignments", "bd"),
    "cascade_policy": ("concept", "change_control"), "cascade_science": ("concept", "knowledge"),
    "cascade_care": ("concept", "seats"), "cascade_education": ("concept", "seats"), "cascade_law": ("concept", "knowledge"),
    "cascade_religion": ("concept", "knowledge"), "cascade_cbdo": ("bd",), "cascade_cro": ("offer", "bd"),
    "cascade_cco": ("customers", "assignments"), "cascade_ciso": ("seats", "change_control"),
    "cascade_cdao": ("knowledge", "customers"), "cascade_caio": ("jobs", "outcomes"),
    "cascade_crao": ("change_control", "outcomes"), "cascade_chro": ("seats",), "cascade_cqo": ("outcomes", "assignments"),
    "coe_business_development": ("bd",), "coe_revenue": ("offer",), "coe_marketing": ("concept", "offer"),
    "coe_customer": ("customers", "commissions"), "coe_product": ("offer",), "coe_design": ("concept", "offer"),
    "coe_engineering": ("jobs",), "coe_quality": ("outcomes",), "coe_operations": ("assignments",),
    "coe_security": ("seats",), "coe_data": ("knowledge",), "coe_native_ai": ("jobs",), "coe_science": ("knowledge",),
    "coe_integration": ("jobs",), "coe_finance": ("commissions",), "coe_legal": ("change_control", "offer"),
    "coe_compliance": ("change_control",), "coe_people_operations": ("seats",), "coe_knowledge": ("knowledge",),
    "coe_bd_market_intelligence": ("bd", "concept"), "coe_bd_opportunity": ("bd",), "coe_bd_venture": ("concept", "bd"),
    "coe_bd_partnerships": ("bd",), "coe_bd_ecosystem": ("bd",), "coe_bd_proposals": ("bd",), "coe_bd_gtm": ("bd", "offer"),
    "coe_customer_community": ("customers",), "coe_finance_tax": ("commissions",),
    "coe_legal_privacy": ("seats", "knowledge"), "coe_compliance_ethics": ("outcomes",), "coe_people_pathways": ("seats",),
    "bto": ("assignments", "commissions"), "bto_programme_office": ("assignments",), "bto_procurement": ("jobs",),
    "bto_facilities": ("jobs",), "bto_build_to_order": ("offer", "commissions"),
}


def scope_label(vid: str, rec: Dict[str, Any]) -> str:
    return "Workstation's own organisation" if vid == PLATFORM else f"the entity {vid}"


def draft(vid: str, rec: Dict[str, Any], seat_id: str, duty: Dict[str, Any], period: str = "",
          lessons: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """The seat's duty drafted from this scope's own records: {text, figures, readers, prepares_only, scope}. Raises
    KeyError when the seat has no drafter (a seat without one has no standing duty)."""
    from agentic_core.api import swarm
    names = DRAFTERS[seat_id]
    if str(rec.get("vsb_id") or "") != str(vid):
        raise ValueError("the record given is not this scope's: a duty reads its own scope's records only")
    seat = next((s for s in swarm.catalogue() if s["seat_id"] == seat_id), {})
    with shared_reads():
        own = r_own(vid, rec, seat_id, period)
        figures = r_role(vid, rec, seat_id)
        for n in names:
            figures += READERS[n](vid, rec, seat_id)
    prep = duty.get("prepares_only")
    lines = [DRAFT_HEAD.format(duty=duty.get("duty") or "its standing duty", title=seat.get("title") or seat_id,
                               scope=scope_label(vid, rec), period=period or "now")]
    if prep:
        lines.append(PREPARES_ONLY.format(act=prep))
    lines.append(OWN_HEAD)
    lines += [f"- {f['what']}: {f['value']} (read from {f['from']})" for f in own]
    figures = own + figures
    lines.append(FROM_RECORDS)
    lines += [f"- {f['what']}: {f['value']} (read from {f['from']})" for f in figures]
    if lessons:
        lines.append(LESSONS_HEAD)
        lines += [f"- [{x['record_id']} v{x['version']}] \"{x['text']}\"" for x in lessons]
    lines.append(f"It delivers {duty.get('output') or 'a draft'}; accepted when it {duty.get('acceptance') or ''}".strip())
    lines.append(DRAFT_FOOT)
    return {"text": "\n".join(lines), "figures": figures, "readers": ["own", "role", *names], "scope": vid,
            "prepares_only": prep or None, "decides": False}
