"""THE VETTING RECORD BEFORE ANY TEACHER-TO-CHILD LINK (G49: FU-2075; P6.19 clause 5, the W1959 brief as the Owner
changed it on 28 Nov 2026). Beside agentic_core/auth/child_accounts.py, whose child accounts it guards.

THE RULE. A teacher is linked to a child's account (or a child's circle) only with a vetting record: the type of the
check, its date and its reference, AS THE OWNER ENTERS THEM, never the certificate (no file, image or scan is taken:
the record has no field for one). The vetting is a person's act: only the Owner's command on the machine records it,

    python -m agentic_core.auth.teacher_vetting record ACCOUNT --type TYPE --on YYYY-MM-DD --reference REF \\
        --confirm ACCOUNT

and no route, page, model, tester, reviewer or AI account writes one, decides one or infers one. The account must be an
adult's whose access stands (never a child's, a reviewer's, a tester's or an AI tester's); the date is a real day, not
in the future. A record is never edited: a later check is a further record, and the newest stands.

THE LINK. link_problem() is the one check every teacher-to-child link asks first: no vetting record of the teacher's
account (by name AND account id) is a refusal, NO_VETTING, and nothing is written. The link itself is made only by the
Owner's command too (link CHILD TEACHER --confirm CHILD), for a child's account whose guardian's consent stands, and is
held (hold LINK_HOLD; a row about children stays held: review accounts only):
it records who is linked to whom and on which vetting record. Ending a link is the same command's unlink.

THE GATE (G53's landing, FU-2908, on the Owner's ruling of 20 Dec "build them now"). reach_problem() is the one reader
of the link: every place a teacher (an educator, a judge) reaches one learner's account - the circle's roster, the
teacher's view of a learner's progress (facts, coursework, word notes, attestations), feedback to a learner, an
event's marks - asks it first, and a child's account is reached only on a link naming both accounts (name AND account
id) whose teacher's vetting record still stands, while the child's guardian's consent stands. Without one the answer is
the same as "not found". It is read at every request, never cached, so unlink takes effect at once. An adult learner's
account is answered as before. Children's rules are unchanged: no circle holds a child (circle._adult refuses a
child's account) and no message reaches one (core.child_may_call); the gate is the vetting record's, ahead of those.

ONE STORE: STORE under the data root, read whole (refused if not) and written whole by replace under its lock
(config.store_lock, config.atomic_write_json; W1517). Its retention entry is in docs/RETENTION_REGISTER.json and its
erasure is erase_person.HOOKS's row: a person's vetting records and every link naming them go with them.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import time
import unicodedata
from typing import Any, Callable, Dict, List, Optional, Tuple

STORE = "teacher_vetting.json"
COMMAND = "python -m agentic_core.auth.teacher_vetting"
LINK_HOLD = "H63"
LINK_HOLD_WHAT = "a teacher's link to a child's account, made only on a vetting record the Owner entered"
FIELD_CAP = 120
NO_VETTING = ("No vetting record of this teacher is kept: a teacher is linked to a child only once the Owner has "
              "recorded the vetting (its type, date and reference, never the certificate). Nothing was linked.")
NOT_AN_ADULT = ("A vetting record is kept only for an adult's account whose access stands: never a child's, a "
                "reviewer's, a tester's or an AI tester's. Nothing was written.")
NOT_A_CHILD = "That account is not a child's account whose guardian's consent stands. Nothing was linked."
LINK_HELD = ("Held: a teacher is linked only to a made-up child's review account until the Owner's dated release of "
             "hold H63 (a children's hold, named on its own in the Owner's release manifest). Nothing was linked.")
UNREAD = "the vetting store could not be read whole; nothing was read or written"


class Refusal(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def _today() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime())


def _path():
    from agentic_core.config import data_path
    return data_path(STORE)


def _empty() -> Dict[str, Any]:
    return {"vetting": [], "links": []}


def _read() -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        d = read_json_strict(_path(), _empty, expect=dict)
    except StoreUnavailable:
        raise Refusal(503, UNREAD) from None
    if not isinstance(d, dict) or set(d) != {"vetting", "links"} or not all(
            isinstance(d[k], list) and all(isinstance(x, dict) for x in d[k]) for k in d):
        raise Refusal(503, UNREAD)
    return d


def _change(fn: Callable[[Dict[str, Any]], Any]) -> Any:
    from agentic_core.config import atomic_write_json, store_lock
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        d = _read()
        out = fn(d)
        atomic_write_json(p, d)
    return out


def _words(v: Any) -> Optional[str]:
    if not isinstance(v, str):
        return None
    s = " ".join("".join(ch for ch in v if unicodedata.category(ch) not in ("Cc", "Cf")).split())
    return s if s and len(s) <= FIELD_CAP else None


def _adult(acct: Any) -> Optional[str]:
    from agentic_core.auth import core as _core
    from agentic_core.auth import testers as _testers
    if not isinstance(acct, dict) or not acct.get("user_id") or _core.access_revoked(acct):
        return NOT_AN_ADULT
    if _core.is_child_account(acct) or _core.is_reviewer(acct) or _testers.is_synthetic(acct) \
            or acct.get(_testers.TESTER_ROLE_FIELD) is not None or _testers.tester_role_of(acct):
        return NOT_AN_ADULT
    return None


def record(account: str, kind: str, on: str, reference: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """The Owner's entry of one vetting check. Called by main() alone: no route reaches it."""
    from agentic_core.auth import core as _core
    acct = _core._load_users_strict().get(str(account or ""))
    why = _adult(acct)
    if why:
        return None, why
    t, ref = _words(kind), _words(reference)
    try:
        day = _dt.date.fromisoformat(str(on or "")).isoformat()
    except ValueError:
        day = None
    if t is None or ref is None:
        return None, f"the type and the reference are words, at most {FIELD_CAP} characters; nothing was written"
    if day is None or day > _today():
        return None, "the date is the check's day (YYYY-MM-DD), not in the future; nothing was written"
    rec = {"account": acct["username"], "account_id": acct["user_id"], "type": t, "on": day, "reference": ref,
           "recorded_on": _today(), "recorded_by": COMMAND}

    def run(d):
        d["vetting"].append(rec)
        return rec
    try:
        return _change(run), None
    except Refusal as r:
        return None, r.detail


def vetting_of(teacher: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The newest vetting record of this account (by name AND account id), or None. A store not read whole raises."""
    mine = [v for v in _read()["vetting"] if v.get("account") == teacher.get("username")
            and str(v.get("account_id")) == str(teacher.get("user_id") or "")]
    return max(mine, key=lambda v: (str(v.get("on")), str(v.get("recorded_on")))) if mine else None


def link_problem(teacher: Any) -> Optional[str]:
    """The one check before any teacher-to-child link: why not (NO_VETTING, or the account is not an adult's), or None.
    A store not read whole is a refusal too."""
    why = _adult(teacher)
    if why:
        return why
    try:
        return None if vetting_of(teacher) else NO_VETTING
    except Refusal as r:
        return r.detail


NOT_LINKED = "not reached: no standing vetted link of this teacher to that child's account"


def reach_problem(teacher: Any, learner: Any, learner_id: Any = None, users: Optional[Dict[str, Any]] = None
                  ) -> Optional[str]:
    """FU-2908 - why TEACHER may not reach the account named LEARNER, or None. An account that is not a child's is
    answered None (as before). A child's account (or any account if the accounts or the vetting store cannot be read
    whole: fail closed) is reached only on a link naming both by name AND account id, the teacher's vetting record
    standing (link_problem) and the guardian's consent standing. Read at each call: an unlink takes effect at once."""
    from agentic_core.auth import core as _core
    try:
        accts = users if isinstance(users, dict) else _core._load_users_strict()
    except Exception:
        return NOT_LINKED
    c = accts.get(str(learner or "")) if isinstance(learner, str) else None
    if not isinstance(c, dict):
        return None                                 # no such account: answered as before (no record of it is shown)
    if learner_id is not None and str(c.get("user_id")) != str(learner_id):
        return None if not _core.is_child_account(c) else NOT_LINKED
    if not _core.is_child_account(c):
        return None
    if not isinstance(teacher, dict) or link_problem(teacher):
        return NOT_LINKED
    from agentic_core.auth import child_accounts as _ca
    if not c.get("user_id") or _ca.withdrawn(c.get("user_id")):
        return NOT_LINKED
    try:
        links = _read()["links"]
    except Refusal:
        return NOT_LINKED
    ok = any(x.get("child") == c.get("username") and str(x.get("child_id")) == str(c.get("user_id"))
             and x.get("teacher") == teacher.get("username") and str(x.get("teacher_id")) == str(teacher.get("user_id"))
             for x in links)
    return None if ok else NOT_LINKED


def link(child: str, teacher: str) -> Dict[str, Any]:
    """The Owner's command links TEACHER to CHILD's account: only on the teacher's vetting record (refused without it,
    nothing written) and only for a child's account whose guardian's consent stands. Held (LINK_HOLD)."""
    from agentic_core.auth import child_accounts as _ca
    from agentic_core.auth import core as _core
    users = _core._load_users_strict()
    t = users.get(str(teacher or ""))
    why = link_problem(t)
    if why:
        raise Refusal(409, why)
    c = users.get(str(child or ""))
    if not isinstance(c, dict) or not _core.is_child_account(c) or not c.get("user_id") \
            or _ca.withdrawn(c.get("user_id")):
        raise Refusal(404, NOT_A_CHILD)
    #  a children's hold (approval_pack.CHILDREN_HOLDS, W2808 review 2): a real child's account only on the Owner's
    #  dated release of H63 (which asks the release manifest naming it on its own); a made-up child's review account
    #  (the Owner's command made it) for review
    from agentic_core import holds as _holds
    if not _core._review_kind_of(c) and not _holds.released("H63"):
        raise Refusal(423, LINK_HELD)

    def run(d):
        v = vetting_of(t)                           # asked again under the lock
        if v is None:
            raise Refusal(409, NO_VETTING)
        if any(x.get("child_id") == c["user_id"] and x.get("teacher_id") == t["user_id"] for x in d["links"]):
            return next(x for x in d["links"] if x.get("child_id") == c["user_id"]
                        and x.get("teacher_id") == t["user_id"])
        x = {"child": c["username"], "child_id": c["user_id"], "teacher": t["username"], "teacher_id": t["user_id"],
             "vetting_on": v["on"], "vetting_recorded_on": v["recorded_on"], "linked_on": _today(),
             "linked_by": COMMAND}
        d["links"].append(x)
        return x
    return _change(run)


def unlink(child: str, teacher: str) -> int:
    def run(d):
        before = len(d["links"])
        d["links"] = [x for x in d["links"] if not (x.get("child") == child and x.get("teacher") == teacher)]
        return before - len(d["links"])
    return _change(run)


def unlink_child(child_id: str) -> int:
    """Every teacher's link to this child ended (G188: after a restore, one ended since the backup may stand again)."""
    if not _path().exists():
        return 0

    def run(d):
        before = len(d["links"])
        d["links"] = [x for x in d["links"] if str(x.get("child_id")) != str(child_id)]
        return before - len(d["links"])
    return _change(run)


def erase_hook(name, acct) -> int:
    """The erasure hook table's row (agentic_core/auth/erase_person.py HOOKS): erase_person by the account's name."""
    return erase_person(str(name or ""))


def erase_person(name: str) -> int:
    """The person's vetting records and every link naming them (as teacher or child) taken out."""
    if not _path().exists():
        return 0

    def run(d):
        n = len(d["vetting"]) + len(d["links"])
        d["vetting"] = [v for v in d["vetting"] if v.get("account") != name]
        d["links"] = [x for x in d["links"] if x.get("teacher") != name and x.get("child") != name]
        return n - len(d["vetting"]) - len(d["links"])
    return _change(run)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog=COMMAND, description="The Owner's command: a teacher's vetting record, and the "
                                                           "link to a child's account it allows (held).")
    sub = ap.add_subparsers(dest="what", required=True)
    r = sub.add_parser("record", help="record one vetting check of ACCOUNT, as the Owner enters it")
    r.add_argument("account")
    r.add_argument("--type", required=True, dest="kind")
    r.add_argument("--on", required=True)
    r.add_argument("--reference", required=True)
    r.add_argument("--confirm", required=True, help="the account's name typed again")
    for w in ("link", "unlink"):
        x = sub.add_parser(w)
        x.add_argument("child")
        x.add_argument("teacher")
        x.add_argument("--confirm", required=True, help="the child's account name typed again")
    a = ap.parse_args(argv)
    if a.confirm != (a.account if a.what == "record" else a.child):
        print("the name typed again does not match, so nothing was written")
        return 1
    if a.what == "record":
        rec, why = record(a.account, a.kind, a.on, a.reference)
        if rec is None:
            print(f"not recorded: {why}")
            return 1
        print(f"a vetting record of {rec['account']} ({rec['type']}, {rec['on']}) is kept")
        return 0
    try:
        if a.what == "unlink":
            print(f"{unlink(a.child, a.teacher)} link(s) ended")
            return 0
        x = link(a.child, a.teacher)
    except Refusal as e:
        print(f"not linked: {e.detail}")
        return 1
    print(f"{x['teacher']} is linked to {x['child']} on the vetting record of {x['vetting_on']} (held)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
