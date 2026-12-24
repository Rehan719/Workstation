"""ROLE-SCOPED COUNTS (G48: W1910, P6.5 clauses 4-5; FU-2825). Not a route module: agentic_core/api/qep_analytics.py
asks it, and the administrator's console reads platform_counts through it.

P6.5 CLAUSES 4-5, as written: "(4) role-scoped analytics: admin, institution and circle counts with permission, a
minimum group size, the demo learner and review accounts' records excluded; (5) for a teacher, counts of common
returns and trouble spots among learners who gave permission, children excluded, nothing used to train or evaluate a
model". ACCEPT: "a count below the minimum group size answers 'too few to show'; a learner who did not give permission
is in no count; nothing ranks a learner platform-wide or regionally".

THE RULES, each held by a guard (test_g48_).
1. WITH PERMISSION. A learner is counted only after giving permission to be counted (give_permission, the learner's
   own act; withdrawn at any time, and then in no count from that moment). No one else gives it for them.
2. WHO IS NEVER COUNTED: a child's account, any review account the Owner's command made (the reviewer's and the
   Owner's own), the reserved demo learner, a tester's or an AI tester's account, an administrator, an account whose
   access was revoked, a suspended account (W1900; counted again only once the suspension is lifted). While access is review-only, every count therefore answers "too few to show".
   A change of who may be counted shows at the next weekly snapshot (rule 7), except a withdrawal or an erasure, which
   clears the week's snapshots at once.
3. A MINIMUM GROUP SIZE (MIN_GROUP). A count of fewer than MIN_GROUP people answers TOO_FEW, never a number; a count
   shown is rounded down to a multiple of STEP, so one person joining or leaving rarely moves it.
4. NO DIFFERENCING. The groups are fixed (the platform, an institution, a circle): no route takes a filter, a date range
   or a list of people, so no two questions select groups that differ by a few. Where groups nest (a circle in an
   institution, either in the platform), a count is shown only when what is left of the larger group outside the smaller
   one is none or at least MIN_GROUP; else both say TOO_FEW.
5. WHO SEES WHAT. The administrator sees the platform's counts (the console); an institution's administrator its own
   institution's; a circle's onboarded teacher their own circle's counts and its common returns and trouble spots.
   Another's institution or circle is answered as none.
   A CIRCLE IS IN AN INSTITUTION'S COUNTS ONLY WITH ITS TEACHER'S CONSENT (G48 landing): attaching a circle to an
   institution (G46) is the institution's administrator's act; the circle's learners enter that institution's counts
   (and the platform's "people in an institution") only once the circle's onboarded teacher consents
   (give_circle_consent, the teacher's own act for their own circle; withdrawn at any time).
6. NOTHING TRAINS OR EVALUATES A MODEL. Nothing here imports or calls a model or writes a training or evaluation set;
   the only counts kept are the week's snapshots (rule 7). Nothing ranks a learner: no count names anyone.
7. A DATED WEEKLY SNAPSHOT (FU-2893; the Owner's ruling of 23 Dec 2026: all as recommended, decision sheet A11). Rounding
   to a step limits, and does not prevent, differencing between two days. So each group's counts (the platform, an
   institution, a circle) are computed once a week, at the week's first reading (weeks start on Monday, UTC), kept as
   that week's snapshot and shown with the date it was taken until the week ends: reading on two days of one week
   cannot reveal one person joining. Older weeks' snapshots are dropped when a new one is kept. A withdrawal of
   permission, of a circle's consent, or an erasure clears the week's snapshots, so the person is in no count from
   that moment (rule 1); the next reading takes a fresh snapshot, dated that day. Who may read a group's counts is
   still checked at every reading. A snapshot holds rounded counts and listed references only, never a name or an id.
   A JOINING SHOWS FROM THE NEXT WEEK, whenever the snapshot is taken (G101 review 1): what was given, added, attached
   or done on or after the week's Monday (a permission, a circle's learner, an institution's member, a circle's
   attachment or its teacher's consent, an assignment marked done) is left out of that week's counts. Else anyone
   could clear the week's snapshots at will (a teacher withdrawing and giving again their own circle's consent, a
   learner their own permission) and the fresh snapshot would show that week's joinings. Undated changes (an account
   suspended or its suspension lifted, a review card) still show in a fresh snapshot.

ONE STORE: PERMISSIONS under the data root (who gave permission to be counted, and when; which teacher consented to
their circle being in an institution's counts, and when; the week's snapshots, rule 7), read whole and written whole
by replace under its lock (W1517). Its retention entry is docs/RETENTION_REGISTER.json; the erasure is HOOKS' row.
"""
from __future__ import annotations

import datetime
import time
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

PERMISSIONS = "qep_count_permissions.json"
MIN_GROUP = 5
STEP = 5
TOO_FEW = "too few to show"
NO_MODEL = ("nothing here trains or evaluates a model: each group's counts are computed once a week and kept only as "
            "that week's snapshot")
BASIS = (f"counts of people who gave permission to be counted, never fewer than {MIN_GROUP} (else '{TOO_FEW}'), "
         f"rounded down to a multiple of {STEP}; children, review accounts, the demo learner, testers, "
         f"administrators and suspended accounts are never counted; a circle is in an institution's counts only "
         f"with its teacher's consent; no count names or ranks anyone; " + NO_MODEL)
#  rule 7 (FU-2893, decision sheet A11): said beside every group's counts, with the snapshot's date
SNAPSHOT_SAID = ("a weekly snapshot, taken on {day} and shown until the week ends, so reading on two days cannot reveal "
                 "one person joining")
NOT_FOUND = "No group of that id is yours to count, so nothing was read."
GIVEN = ("You gave permission to be counted, with others, in your circle's and institution's counts (never fewer than "
         f"{MIN_GROUP} people, never by name), from the next weekly count. Withdraw it at any time.")
WITHDRAWN = "You are in no count from now. Nothing else was changed."
CIRCLE_GIVEN = ("Your circle's learners who gave permission are counted, with others, in the counts of the institutions "
                "it is attached to (never fewer than {MIN_GROUP} people, never by name). Withdraw it at any time."
                ).replace("{MIN_GROUP}", str(MIN_GROUP))
CIRCLE_WITHDRAWN = "Your circle is in no institution's counts from now. Nothing else was changed."


class Refusal(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


# ── the permission store ──────────────────────────────────────────────────────────────────────────────────────────
def _today() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime())


def _path():
    from agentic_core.config import data_path
    return data_path(PERMISSIONS)


def _read() -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        d = read_json_strict(_path(), lambda: {"given": [], "circles": []}, expect=dict)
    except StoreUnavailable:
        raise Refusal(503, "the counts' permission store could not be read whole; nothing was read or written") \
            from None
    d.setdefault("circles", [])
    d.setdefault("snapshots", [])                   # rule 7: absent in a store written before FU-2893
    if set(d) != {"given", "circles", "snapshots"} or not all(
            isinstance(d[k], list) and all(isinstance(x, dict) for x in d[k]) for k in ("given", "circles", "snapshots")):
        raise Refusal(503, "the counts' permission store could not be read whole; nothing was read or written")
    return d


def _change(fn):
    from agentic_core.config import atomic_write_json, store_lock
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        d = _read()
        out = fn(d)
        atomic_write_json(p, d)
    return out


def give_permission(user: dict) -> Dict[str, Any]:
    """The learner's own act: counted from the next weekly snapshot (rule 7). A child's account never gives it."""
    from agentic_core.auth import core as _core
    if _core.is_child_account(user):
        raise Refusal(403, "A child's account is never counted. Nothing was written.")

    def run(d):
        if not any(x.get("account_id") == str(user["user_id"]) for x in d["given"]):
            d["given"].append({"account": user["username"], "account_id": str(user["user_id"]), "on": _today()})
        return True
    _change(run)
    return {"counted": True, "said": GIVEN}


def withdraw_permission(user: dict) -> Dict[str, Any]:
    def run(d):
        d["given"] = [x for x in d["given"] if x.get("account_id") != str(user["user_id"])]
        d["snapshots"] = []                         # rule 7: in no count from this moment
        return True
    _change(run)
    return {"counted": False, "said": WITHDRAWN}


def give_circle_consent(user: dict, circle_id: str) -> Dict[str, Any]:
    """The circle's onboarded teacher's own act: their circle enters the counts of the institutions it is attached to.
    Anyone else, or another's circle, is the same 404 (nothing written)."""
    c = _teachers_circle(user, circle_id)

    def run(d):
        if not any(x.get("circle_id") == c["id"] for x in d["circles"]):
            d["circles"].append({"circle_id": c["id"], "account": user["username"], "account_id": str(user["user_id"]),
                                 "on": _today()})
        return True
    _change(run)
    return {"circle_id": c["id"], "in_institution_counts": True, "said": CIRCLE_GIVEN}


def withdraw_circle_consent(user: dict, circle_id: str) -> Dict[str, Any]:
    c = _teachers_circle(user, circle_id)

    def run(d):
        d["circles"] = [x for x in d["circles"] if x.get("circle_id") != c["id"]]
        d["snapshots"] = []                         # rule 7: in no institution's count from this moment
        return True
    _change(run)
    return {"circle_id": c["id"], "in_institution_counts": False, "said": CIRCLE_WITHDRAWN}


def _consented(circles: Dict[str, dict]) -> Set[str]:
    """The circles whose teacher (the circle's educator now) consented to institution counts."""
    out = set()
    for x in _read()["circles"]:
        if not _settled(x, "on"):                   # rule 7: a consent given this week counts from the next
            continue
        c = circles.get(x.get("circle_id"))
        if c and str(c.get("educator_id")) == str(x.get("account_id")) and c.get("educator") == x.get("account"):
            out.add(c["id"])
    return out


def my_permission(user: dict) -> Dict[str, Any]:
    on = any(x.get("account_id") == str(user.get("user_id")) for x in _read()["given"])
    return {"counted": on, "said": GIVEN if on else "You are in no count. Give permission if you wish to be counted.",
            "basis": BASIS}


# ── who may be counted ────────────────────────────────────────────────────────────────────────────────────────────
def _never(acct: Any) -> bool:
    from agentic_core.auth import core as _core, testers as _testers
    from agentic_core.religious_domain import api as _q
    if not isinstance(acct, dict) or not acct.get("user_id"):
        return True
    return bool(_core.is_child_account(acct) or _core.is_reviewer(acct) or _core._review_kind_of(acct)
                or acct.get("account_kind") or acct.get("role") == "admin" or _core.access_revoked(acct)
                or _core.is_suspended(acct)
                or _testers.is_synthetic(acct) or _testers.tester_role_of(acct)
                or acct.get(_testers.TESTER_ROLE_FIELD) is not None
                or _q._is_demo(acct.get("username")) or _q._is_demo(acct.get("user_id")))


def countable() -> Dict[str, dict]:
    """Every account that may be counted now: permission given, and none of the never-counted. By account id."""
    from agentic_core.auth import core as _core
    users = _core._load_users_strict()
    given = {x.get("account_id") for x in _read()["given"]}
    return {str(u["user_id"]): u for u in users.values() if isinstance(u, dict) and not _never(u)
            and str(u.get("user_id")) in given}


def _settled(x: Any, key: str) -> bool:
    """Rule 7: an entry dated on or after this week's Monday is a joining, shown from the next week's counts."""
    v = x.get(key) if isinstance(x, dict) else None
    return not (isinstance(v, str) and v) or v[:10] < _week()


def _ids(entries: Iterable[dict], who: Dict[str, dict], name_key: str = "account", id_key: str = "account_id"
         ) -> Set[str]:
    return {str(e.get(id_key)) for e in entries if str(e.get(id_key)) in who
            and who[str(e.get(id_key))].get("username") == e.get(name_key) and _settled(e, "added_on")}


def shown(n: int) -> Dict[str, Any]:
    if n < MIN_GROUP:
        return {"shown": False, "count": None, "said": TOO_FEW}
    return {"shown": True, "count": (n // STEP) * STEP, "said": f"at least {(n // STEP) * STEP}"}


def _apart(big: Set[str], smalls: Iterable[Set[str]]) -> bool:
    """Whether the larger group's count may be shown beside each smaller one inside it (rule 4)."""
    for s in smalls:
        rest = len(big - s)
        if 0 < rest < MIN_GROUP:
            return False
    return True


def _group(people: Set[str], nested_in: Iterable[Set[str]] = (), holds_inside: Iterable[Set[str]] = ()
           ) -> Dict[str, Any]:
    if not _apart(people, holds_inside) or any(0 < len(b - people) < MIN_GROUP for b in nested_in):
        return {"shown": False, "count": None, "said": TOO_FEW}
    return shown(len(people))


# ── the weekly snapshot (rule 7) ──────────────────────────────────────────────────────────────────────────────────
def _week() -> str:
    """The current week's Monday (UTC), the snapshot's key."""
    t = time.gmtime()
    d = datetime.date(t.tm_year, t.tm_mon, t.tm_mday)
    return (d - datetime.timedelta(days=d.weekday())).isoformat()


def _kept(d: Dict[str, Any], scope: str, week: str) -> Optional[dict]:
    return next((s for s in d["snapshots"] if s.get("scope") == scope and s.get("week") == week
                 and isinstance(s.get("counts"), dict) and isinstance(s.get("taken_on"), str)), None)


def _weekly(scope: str, compute) -> Dict[str, Any]:
    """A group's counts as this week's snapshot: the week's first reading computes and keeps them; every later reading
    that week is answered from the snapshot, with its date."""
    week = _week()
    snap = _kept(_read(), scope, week)
    if snap is None:
        counts = compute()

        def keep(d):
            hit = _kept(d, scope, week)         # another reading kept it first: that one stands
            if hit is not None:
                return hit
            d["snapshots"] = [s for s in d["snapshots"] if s.get("week") == week]
            new = {"scope": scope, "week": week, "taken_on": _today(), "counts": counts}
            d["snapshots"].append(new)
            return new
        snap = _change(keep)
    out = dict(snap["counts"])
    out.update({"as_of": snap["taken_on"], "snapshot": SNAPSHOT_SAID.format(day=snap["taken_on"])})
    out["basis"] = f"{out.get('basis') or BASIS}; {out['snapshot']}"
    return out


# ── the groups ────────────────────────────────────────────────────────────────────────────────────────────────────
def _circles() -> List[dict]:
    from agentic_core.religious_domain import circle as _ci
    return list(_ci._read()["circles"])


def _institutions() -> List[dict]:
    from agentic_core.religious_domain import institutions as _in
    return list(_in._read()["institutions"])


def _circle_people(c: dict, who: Dict[str, dict]) -> Set[str]:
    return _ids(c.get("learners", []), who)


def _inst_circles(i: dict, consented: Set[str]) -> Set[str]:
    """An institution's attached circles that are in its counts: those whose teacher consented."""
    return {x.get("circle_id") for x in i.get("circles", []) if x.get("circle_id") in consented
            and _settled(x, "attached_on")}


def _inst_people(i: dict, who: Dict[str, dict], circles: Dict[str, dict], consented: Set[str]) -> Set[str]:
    out = _ids(i.get("members", []), who)
    for cid in _inst_circles(i, consented):
        c = circles.get(cid)
        if c:
            out |= _circle_people(c, who)
    return out


def _done(circle_ids: Set[str], people: Set[str]) -> Set[Tuple[str, str]]:
    from agentic_core.religious_domain import circle as _ci
    return {(str(a.get("learner_id")), str(a.get("id"))) for a in _ci._read()["assignments"]
            if a.get("circle") in circle_ids and str(a.get("learner_id")) in people and a.get("done_on")
            and _settled(a, "done_on")}


def _layout():
    settled = {str(x.get("account_id")) for x in _read()["given"] if _settled(x, "on")}
    who = {k: v for k, v in countable().items() if k in settled}       # rule 7: given this week, counted from the next
    circles = {c["id"]: c for c in _circles()}
    insts = _institutions()
    cp = {cid: _circle_people(c, who) for cid, c in circles.items()}
    consented = _consented(circles)
    ip = {i["id"]: _inst_people(i, who, circles, consented) for i in insts}
    return who, circles, insts, cp, ip, consented


def platform_counts() -> Dict[str, Any]:
    """The administrator's counts: people counted, people in a circle, people in an institution, assignments done
    (this week's snapshot, rule 7)."""
    return _weekly("platform", _platform_counts)


def _platform_counts() -> Dict[str, Any]:
    who, circles, insts, cp, ip, _c = _layout()
    everyone = set(who)
    in_circles = set().union(*cp.values()) if cp else set()
    in_insts = set().union(*ip.values()) if ip else set()
    done_by = {p for p, _a in _done(set(circles), everyone)}
    return {"scope": "platform",
            "people_counted": _group(everyone, holds_inside=[*cp.values(), *ip.values()]),
            "people_in_a_circle": _group(in_circles, nested_in=[everyone], holds_inside=cp.values()),
            "people_in_an_institution": _group(in_insts, nested_in=[everyone], holds_inside=ip.values()),
            "people_with_an_assignment_done": _group(done_by & in_circles, nested_in=[everyone]),
            "circles": len(circles) if len(circles) >= MIN_GROUP else TOO_FEW,
            "institutions": len(insts) if len(insts) >= MIN_GROUP else TOO_FEW,
            "min_group": MIN_GROUP, "basis": BASIS}


def institution_counts(user: dict, iid: str) -> Dict[str, Any]:
    """An institution's administrator's counts of their own institution; any other id is the same 404."""
    from agentic_core.religious_domain import institutions as _in
    try:
        inst = _in._admin_of(user, iid)
    except _in.Refusal:
        raise Refusal(404, NOT_FOUND) from None
    return _weekly(f"institution:{inst['id']}", lambda: _institution_counts(inst))


def _institution_counts(inst: dict) -> Dict[str, Any]:
    who, circles, insts, cp, ip, consented = _layout()
    people = ip[inst["id"]]
    mine = {x for x in _inst_circles(inst, consented) if x in cp}
    inside = [cp[x] for x in mine]
    done_by = {p for p, _a in _done(mine, people)}
    return {"scope": "institution", "institution_id": inst["id"],
            "people_counted": _group(people, nested_in=[set(who)], holds_inside=inside),
            "people_with_an_assignment_done": _group(done_by, nested_in=[people]),
            "circles": len(mine) if len(mine) >= MIN_GROUP else TOO_FEW,
            "min_group": MIN_GROUP, "basis": BASIS}


def _teachers_circle(user: dict, circle_id: str) -> dict:
    from agentic_core.religious_domain import teachers as _te
    if _te.record_of(user) is None:
        raise Refusal(404, NOT_FOUND)
    c = next((c for c in _te._own_circles(user) if c.get("id") == str(circle_id)), None)
    if c is None:
        raise Refusal(404, NOT_FOUND)
    return c


def circle_counts(user: dict, circle_id: str) -> Dict[str, Any]:
    """The circle's onboarded teacher's counts of their own circle (clause 4), and its common returns and trouble
    spots among learners who gave permission, children excluded (clause 5). Another's circle is the same 404. This week's snapshot (rule 7)."""
    c = _teachers_circle(user, circle_id)
    return _weekly(f"circle:{c['id']}", lambda: _circle_counts(c))


def _circle_counts(c: dict) -> Dict[str, Any]:
    from agentic_core.religious_domain import api as _q, circle as _ci
    who, circles, insts, cp, ip, consented = _layout()
    people = cp[c["id"]]
    around = [ip[i["id"]] for i in insts if c["id"] in _inst_circles(i, consented)]
    head = _group(people, nested_in=[*around, set(who)])
    out: Dict[str, Any] = {"scope": "circle", "circle_id": c["id"], "people_counted": head,
                           "min_group": MIN_GROUP, "basis": BASIS}
    if not head["shown"]:
        out.update({"common_returns": [], "trouble_spots": [], "said": TOO_FEW})
        return out
    returns: Dict[str, Set[str]] = {}
    for a in _ci._read()["assignments"]:
        if a.get("circle") == c["id"] and str(a.get("learner_id")) in people and a.get("done_on") \
                and _settled(a, "done_on"):
            ref = _ci._ref(a.get("passage")) or str(a.get("passage"))
            returns.setdefault(ref, set()).add(str(a.get("learner_id")))
    spots: Dict[str, Set[str]] = {}
    for pid in people:
        acct = who[pid]
        try:
            cards = _q._load_hifz(_q.own_learner_key(acct)).get("cards") or {}
        except Exception:                   # noqa: BLE001 - a record not read is not counted
            continue
        for ref in cards:
            spots.setdefault(str(ref), set()).add(pid)

    #  G48 review 1 (homogeneity): a passage or ayah is listed only when at least MIN_GROUP counted learners share it
    #  AND at least MIN_GROUP counted learners do not. One shared by all, or by all but a few, says it of each named
    #  learner: in a circle of five whose count is shown, "2:255, at least 5" named every learner's review cards.
    def listed(d: Dict[str, Set[str]]) -> List[Dict[str, Any]]:
        return [{"ref": k, **shown(len(v))} for k, v in sorted(d.items())
                if len(v) >= MIN_GROUP and len(people - v) >= MIN_GROUP]
    out.update({"common_returns": listed(returns), "trouble_spots": listed(spots),
                "returns_are": "assignments learners marked done, by passage",
                "trouble_spots_are": "ayaat learners marked as trouble spots (their review cards), by reference",
                "said": f"only a passage or ayah at least {MIN_GROUP} learners share, and at least {MIN_GROUP} do not, is "
                        "listed; none is named"})
    return out


# ── the erasure (agentic_core/retention.py) ───────────────────────────────────────────────────────────────────────
def erase_hook(name, acct) -> int:
    """The erasure hook table's row (agentic_core/auth/erase_person.py HOOKS): erase_person by the account's name."""
    return erase_person(str(name or ""))


def erase_person(name: str) -> int:
    if not name or not _path().exists():
        return 0

    def run(d):
        before = len(d["given"]) + len(d["circles"])
        d["given"] = [x for x in d["given"] if x.get("account") != name]
        d["circles"] = [x for x in d["circles"] if x.get("account") != name]
        gone = before - len(d["given"]) - len(d["circles"])
        if gone:
            d["snapshots"] = []                     # rule 7: in no count from this moment
        return gone
    return _change(run)
