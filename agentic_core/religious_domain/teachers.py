"""THE TEACHER ROLE (G46: W1901, P6.1 clause 3; FU-2821). Not a route module: agentic_core/api/qep_identity.py asks it.

P6.1 CLAUSE 3, as written: "a teacher role scoped to the teacher's own circles, onboarding recording who named the
teacher and on what basis; a second educator held (H11) until the first stage's review (decision 18)".

1. WHO IS A TEACHER. The circle's educator (religious_domain/circle.py: named only by the Owner's command, capped at one)
   whose ONBOARDING RECORD this module keeps. The record is written by the Owner's command on the machine alone:

       python -m agentic_core.religious_domain.teachers onboard ACCOUNT --named-by WHO --basis WHY --confirm ACCOUNT

   It says who named the teacher (in the Owner's words) and on what basis (in the Owner's words), the day, and that the
   Owner's command wrote it. No route, page, reviewer, tester or AI account writes one; an account that is not the
   circle's named educator, a child's, a reviewer's or a tester's is refused; a second record for one account is
   refused (the first is kept as written: nothing here edits or removes one, but the erasure of the person).
2. WHAT A TEACHER SEES: the teacher's own circles only (a circle whose educator is the caller, by name and account id),
   their learners whose religious-data opt-in stands, and the facts of what the teacher assigned them. Another
   circle's id is answered as an id that names no circle (404, the same words), whoever holds it.
3. THE SECOND EDUCATOR IS HELD (hold H11). The circle's cap of one educator is the Owner's ruling of 2026-11-22
   (decision 18) and nothing here lifts it: a second educator is named by no one. second_educator() answers "held"
   with what opens it, in its register row's words; for one of the Owner's review accounts (holds.is_open) it shows the
   held state as a review account sees it. Both answers name no one and change nothing.

Everything here sits inside the teaching circle's hold (H28): the route asks circle.caller first, so the public is
answered 423 before anything is read, and a child's account is never a teacher or shown as one.

ONE STORE: STORE under the data root, read whole (an unreadable store is refused with 503) and written whole by replace
under its lock (config.store_lock, config.atomic_write_json; W1517). Its retention entry is docs/RETENTION_REGISTER.json.
"""
from __future__ import annotations

import argparse
import re
import time
import unicodedata
from typing import Any, Dict, List, Optional

STORE = "qep_teachers.json"
COMMAND = "python -m agentic_core.religious_domain.teachers"
SECOND_HOLD = "H11"
WHO_CAP = 200
BASIS_CAP = 500

NOT_A_TEACHER = ("This account is not a teacher on this platform: a teacher is the circle's educator whom the Owner "
                 "named and onboarded by the Owner's own command. Nothing was read.")
NOT_FOUND = "No circle of that id is yours to teach, so nothing was read."
NOT_THE_EDUCATOR = ("Only the circle's named educator is onboarded as a teacher: name the educator first (the circle's "
                    "own command). Nothing was written.")
ALREADY = "This teacher's onboarding is already recorded; the record is kept as written. Nothing was written."
SECOND_HELD = ("A second educator is held (hold H11): the first stage is capped at one educator and one circle until "
               "it has been reviewed (the Owner's ruling of 2026-11-22, decision 18). No one names a second educator "
               "here, and nothing was changed.")
SECOND_REVIEW = ("Shown for review: a second educator is built as held (hold H11). The cap of one educator stands "
                 "until the first stage's review; this answer names no one and changes nothing.")
SCOPE = ("your own circles only: their learners whose opt-in stands and the facts of what you assigned them; nothing "
         "of any other circle, learner or institution")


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
    return {"onboarding": []}


def _read() -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        d = read_json_strict(_path(), _empty, expect=dict)
    except StoreUnavailable:
        raise Refusal(503, "the teachers' store could not be read whole; nothing was read or written") from None
    if set(d) != {"onboarding"} or not isinstance(d["onboarding"], list) or not all(
            isinstance(x, dict) for x in d["onboarding"]):
        raise Refusal(503, "the teachers' store could not be read whole; nothing was read or written")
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


def _words(text: Any, cap: int, what: str) -> str:
    """The Owner's own words, one line: control characters refused, at most cap characters."""
    t = " ".join(unicodedata.normalize("NFKC", str(text or "")).split())
    if not t or len(t) > cap or re.search(r"[\x00-\x1f\x7f]", t):
        raise Refusal(422, f"{what} is the Owner's own words, 1 to {cap} characters on one line")
    return t


def _same(entry: Dict[str, Any], user: dict) -> bool:
    return (entry.get("account") == user.get("username") and bool(entry.get("account_id"))
            and str(entry.get("account_id")) == str(user.get("user_id") or ""))


# ── 1. the Owner's command: the only writer of an onboarding record ──────────────────────────────────────────────
def onboard(account: str, named_by: str, basis: str) -> Dict[str, Any]:
    """Record who named ACCOUNT the teacher and on what basis. Called by main() alone: no route reaches it."""
    from agentic_core.auth import core as _core
    from agentic_core.religious_domain import circle as _ci
    who = _words(named_by, WHO_CAP, "who named the teacher")
    why = _words(basis, BASIS_CAP, "the basis")
    acct = _core._load_users_strict().get(str(account or ""))
    if not isinstance(acct, dict) or not acct.get("user_id") or _core.access_revoked(acct):
        raise Refusal(404, "the users store holds no account of that name whose access stands; nothing was written")
    no = _ci._adult(acct) or _ci._a_tester(acct)
    if no:
        raise Refusal(403, no)
    if not _ci._educator(_ci._read(), acct):     # G49 review 1 (FU-2141) - a naming that stands, not one ended
        raise Refusal(409, NOT_THE_EDUCATOR)

    def run(d):
        if any(_same(x, acct) for x in d["onboarding"]):
            raise Refusal(409, ALREADY)
        rec = {"account": acct["username"], "account_id": acct["user_id"], "named_by": who, "basis": why,
               "recorded_on": _today(), "recorded_by": COMMAND}
        d["onboarding"].append(rec)
        return rec
    return _change(run)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog=COMMAND, description="The Owner's command: record a teacher's onboarding.")
    sub = ap.add_subparsers(dest="what", required=True)
    o = sub.add_parser("onboard", help="record who named ACCOUNT (the circle's educator) the teacher, and on what basis")
    o.add_argument("account")
    o.add_argument("--named-by", required=True, help="who named the teacher, in the Owner's words")
    o.add_argument("--basis", required=True, help="on what basis, in the Owner's words")
    o.add_argument("--confirm", required=True, help="the account's name typed again")
    sub.add_parser("show", help="each teacher's onboarding record")
    a = ap.parse_args(argv)
    try:
        if a.what == "show":
            rows = _read()["onboarding"]
            print("\n".join(f"{r['account']}: named by {r['named_by']} on {r['recorded_on']}; basis: {r['basis']}"
                            for r in rows) or "no teacher is onboarded")
            return 0
        if a.confirm != a.account:
            print("the name typed again does not match, so nothing was written")
            return 1
        rec = onboard(a.account, a.named_by, a.basis)
    except Refusal as r:
        print(f"not recorded: {r.detail}")
        return 1
    print(f"{rec['account']} is onboarded as the circle's teacher from {rec['recorded_on']}")
    return 0


# ── 2. what a teacher sees ────────────────────────────────────────────────────────────────────────────────────────
def record_of(user: dict) -> Optional[Dict[str, Any]]:
    """The caller's onboarding record, if the caller is still the circle's named educator; else None."""
    from agentic_core.religious_domain import circle as _ci
    if not isinstance(user, dict) or not user.get("username"):
        return None
    rec = next((x for x in _read()["onboarding"] if _same(x, user)), None)
    if rec is None or not _ci._educator(_ci._read(), user):    # G49 review 1 (FU-2141) - an ended naming is none
        return None
    return rec


def _own_circles(user: dict) -> List[Dict[str, Any]]:
    from agentic_core.religious_domain import circle as _ci
    #  G49 review 1 (FU-2141) - the educator's own OPEN circles while their naming stands (a closed circle is none)
    return _ci.circles_of_educator(_ci._read(), user)


def _circle_shown(c: Dict[str, Any], with_facts: bool) -> Dict[str, Any]:
    from agentic_core.religious_domain import circle as _ci
    names = [x["account"] for x in c.get("learners", []) if _ci._not_withdrawn(x["account"])]
    out = {"circle_id": c["id"], "made_on": c.get("made_on"), "learners": names}
    if with_facts:
        out["facts"] = [_ci._facts(a) for a in _ci._read()["assignments"] if a.get("circle") == c["id"]
                        and a.get("learner") in names]
        out["facts_basis"] = _ci.FACTS_BASIS
    return out


def view(user: dict) -> Dict[str, Any]:
    """The teacher's own onboarding record and own circles, and the second educator's held state."""
    rec = record_of(user)
    if rec is None:
        raise Refusal(404, NOT_A_TEACHER)
    return {"as": "teacher",
            "onboarding": {k: rec[k] for k in ("named_by", "basis", "recorded_on", "recorded_by")},
            "circles": [_circle_shown(c, False) for c in _own_circles(user)],
            "second_educator": second_educator(user), "basis": SCOPE}


def circle_of(user: dict, circle_id: str) -> Dict[str, Any]:
    """One of the teacher's own circles; any other id (another's, or none) is the same 404."""
    if record_of(user) is None:
        raise Refusal(404, NOT_FOUND)
    c = next((c for c in _own_circles(user) if c.get("id") == str(circle_id)), None)
    if c is None:
        raise Refusal(404, NOT_FOUND)
    shown = _circle_shown(c, True)
    facts, said = shown.pop("facts"), shown.pop("facts_basis")
    return {"as": "teacher", "circle": shown, "facts": facts, "facts_basis": said, "basis": SCOPE}


# ── 3. the second educator, held (H11) ────────────────────────────────────────────────────────────────────────────
def second_educator(user) -> Dict[str, Any]:
    """The held state of a second educator, in its register row's words. Names no one; changes nothing."""
    from agentic_core import holds
    try:
        row = holds.row(SECOND_HOLD)
    except Exception:                       # noqa: BLE001 - a register not read whole: held, said so
        row = {}
    shown = holds.is_open("H11", user) if isinstance(user, dict) else False
    return {"held": True, "hold": SECOND_HOLD, "opens_when": row.get("opens_to_the_public_when"),
            "said": SECOND_REVIEW if shown else SECOND_HELD, "cap": 1}


# ── the erasure (agentic_core/retention.py) ───────────────────────────────────────────────────────────────────────
def erase_hook(name, acct) -> int:
    """The erasure hook table's row (agentic_core/auth/erase_person.py HOOKS): erase_person by the account's name."""
    return erase_person(str(name or ""))


def erase_person(name: str) -> int:
    """The person's onboarding record taken out (the Owner's words about them go with them). Never an entity."""
    if not _path().exists():
        return 0

    def run(d):
        before = len(d["onboarding"])
        d["onboarding"] = [x for x in d["onboarding"] if x.get("account") != name]
        return before - len(d["onboarding"])
    return _change(run)


def admin_list() -> List[Dict[str, Any]]:
    """Every onboarding record, for the administrator's console (agentic_core/api/qep_admin.py)."""
    return [dict(x) for x in _read()["onboarding"]]


if __name__ == "__main__":
    raise SystemExit(main())
