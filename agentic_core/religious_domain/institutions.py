"""AN INSTITUTION AS ITS OWN SPACE (G46: W1901, P6.1 clause 4; FU-2821). Not a route module: agentic_core/api/
qep_identity.py asks it, and agentic_core/integrations/lti_launch.py reads an institution's launch registration.

P6.1 CLAUSE 4, as written: "an institution as its own space (its administrator, circles, members and records only),
adults-only and free". P6.12 adds a launch registration per institution (integrations/lti_launch.py, hold H19).

1. AN INSTITUTION IS MADE only by the Owner's command on the machine (no route, page, reviewer or AI account makes one):

       python -m agentic_core.religious_domain.institutions make NAME --admin ACCOUNT --confirm ACCOUNT [--made-up]

   Its administrator is an adult account whose access stands (never a child's, a reviewer's or a tester's). It is
   free: nothing here prices, bills or counts money. --made-up marks a made-up institution for the Owner's review.
2. ITS OWN SPACE. An institution holds its administrator, its members (adult accounts its administrator adds; never a
   child's account: no clause of P6.1 or P6.12 allows one), its circles (a circle the administrator attaches whose
   educator is one of its members) and its own record. A person who is neither its administrator nor its member is
   answered for its id exactly as for an id that names no institution (404, the same words), and learns nothing of
   who is in it; one institution's administrator reads and changes nothing of another's.
3. HELD (hold H55, docs/HOLDS_REGISTER.json): every route answers 423 before any read or write unless sign-in is on and
   either the Owner's dated release of H55 is in its row or the account signed in is one of the Owner's review accounts
   (holds.is_open). A child's account is refused 403 first.
4. NOTHING IS DELETED. No route removes an institution, a member or a circle. The erasure of a person takes them out of
   every member list; an erased administrator's institution is kept, its administrator shown as an erased account.
5. THE LAUNCH REGISTRATION (P6.12): the Owner's command records, per institution, the learning platform's issuer, the
   client id, the deployment id and the platform's public key (a PEM file the Owner holds; nothing is fetched). No route
   answers the key.

ONE STORE: STORE under the data root, read whole (an unreadable store is refused with 503) and written whole by replace
under its lock (W1517). Its retention entry is docs/RETENTION_REGISTER.json.
"""
from __future__ import annotations

import argparse
import pathlib
import re
import time
import unicodedata
import uuid
from typing import Any, Dict, List, Optional

STORE = "qep_institutions.json"
COMMAND = "python -m agentic_core.religious_domain.institutions"
HOLD_ID = "H55"
PARTS = ("institutions", "launch")
NAME_CAP = 120
ERASED = "an erased account"
ID_RE = re.compile(r"^in-[0-9a-f]{16}$")

HELD = ("Held: institutions (an institution's own adults-only space: its administrator, members and circles) are built "
        "and held from the public until the Owner's dated release. They are open only to the Owner's review accounts "
        "(hold H55), and this account is not one of them. Nothing was read or written.")
SIGNED_OUT = ("Sign-in is off, so there is no institution to show: an institution's space is kept only for signed-in "
              "people. Nothing was read or written.")
CHILD_NEVER = ("This is a child's account: an institution's space is for adults only, and a child's account is never "
               "added to one. Nothing was read or written.")
REVIEWER_NEVER = ("This is a reviewer's account: a reviewer reads only its own, so it is never in an institution. "
                  "Nothing was read or written.")
NOT_FOUND = "No institution of that id is yours, so nothing was read or changed."
NOT_ADMIN = ("Only this institution's administrator, named by the Owner's own command, does this; this account is not "
             "its administrator. Nothing was changed.")
NO_SUCH_ACCOUNT = "No adult account of that name can be added to the institution; nothing was changed."
MEMBER_HELD = ("That account cannot be added while institutions are held: they open only for the Owner's review "
               "accounts until the Owner's dated release (hold H55). Nothing was changed.")
ALREADY = "That account is already a member of this institution; nothing was changed."
NO_CIRCLE = ("No circle of that id is run by a member of this institution, so it was not attached; nothing was "
             "changed.")
ALREADY_CIRCLE = "That circle is already attached to this institution; nothing was changed."
SCOPE = ("this institution's own space only: its administrator, members and circles. Nothing of any other "
         "institution, and no child's account: an institution is adults-only and free")


class Refusal(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


# ── the gate (hold H55) ───────────────────────────────────────────────────────────────────────────────────────────
def _signed_in() -> bool:
    from agentic_core.auth.core import auth_enabled
    from agentic_core import preview as _pv3400
    return auth_enabled() or _pv3400.person() is not None


def _released() -> bool:
    from agentic_core import holds
    try:
        return holds.released(HOLD_ID)
    except Exception:                       # noqa: BLE001 - a register not read whole releases nothing
        return False


def _adult(user) -> Optional[str]:
    from agentic_core.auth import core as _core
    if _core.is_child_account(user):
        return CHILD_NEVER
    if _core.is_reviewer(user):
        return REVIEWER_NEVER
    return None


def opens(user) -> bool:
    """Sign-in on, a signed-in adult, and the Owner's dated release of H55 or one of the Owner's review accounts."""
    from agentic_core import holds
    u = user if isinstance(user, dict) else None
    return bool(_signed_in() and u and u.get("username") and u.get("user_id") and _adult(u) is None
                and (_released() or holds.is_open("H55", u)))


def caller(user) -> dict:
    u = user if isinstance(user, dict) else None
    if not _signed_in():
        raise Refusal(423, SIGNED_OUT)
    if isinstance(u, dict) and _adult(u):
        raise Refusal(403, _adult(u))
    if not opens(u):
        raise Refusal(423, HELD)
    return u


# ── the store ─────────────────────────────────────────────────────────────────────────────────────────────────────
def _today() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime())


def _path():
    from agentic_core.config import data_path
    return data_path(STORE)


def _empty() -> Dict[str, Any]:
    return {k: [] for k in PARTS}


def _read() -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        d = read_json_strict(_path(), _empty, expect=dict)
    except StoreUnavailable:
        raise Refusal(503, "the institutions' store could not be read whole; nothing was read or written") from None
    if set(d) != set(PARTS) or not all(isinstance(d[k], list) and all(isinstance(x, dict) for x in d[k])
                                       for k in PARTS):
        raise Refusal(503, "the institutions' store could not be read whole; nothing was read or written")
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


def _same(entry: Dict[str, Any], user: dict, name_key: str = "account", id_key: str = "account_id") -> bool:
    return (entry.get(name_key) == user.get("username") and bool(entry.get(id_key))
            and str(entry.get(id_key)) == str(user.get("user_id") or ""))


def _role_in(inst: Dict[str, Any], user: dict) -> Optional[str]:
    if _same(inst, user, "administrator", "administrator_id"):
        return "administrator"
    if any(_same(m, user) for m in inst.get("members", [])):
        return "member"
    return None


def _mine(d: Dict[str, Any], user: dict, iid: str) -> Dict[str, Any]:
    """The institution of that id if the caller is its administrator or member; any other id is the same 404."""
    inst = next((i for i in d["institutions"] if i.get("id") == str(iid)), None)
    if inst is None or _role_in(inst, user) is None:
        raise Refusal(404, NOT_FOUND)
    return inst


def _an_adult_account(account: str) -> dict:
    from agentic_core.auth import core as _core
    from agentic_core.religious_domain import circle as _ci
    acct = _core._load_users_strict().get(str(account or ""))
    if not isinstance(acct, dict) or not acct.get("user_id") or _core.access_revoked(acct) or _adult(acct) \
            or _ci._a_tester(acct):
        raise Refusal(404, NO_SUCH_ACCOUNT)
    return acct


# ── 1. the Owner's command ────────────────────────────────────────────────────────────────────────────────────────
def make(name: str, admin: str, made_up: bool = False) -> Dict[str, Any]:
    """An institution with ACCOUNT its administrator, dated today. Called by main() alone: no route reaches it."""
    n = " ".join(unicodedata.normalize("NFKC", str(name or "")).split())
    if not n or len(n) > NAME_CAP or re.search(r"[\x00-\x1f\x7f]", n):
        raise Refusal(422, f"an institution's name is 1 to {NAME_CAP} characters on one line")
    acct = _an_adult_account(admin)

    def run(d):
        inst = {"id": f"in-{uuid.uuid4().hex[:16]}", "name": n, "administrator": acct["username"],
                "administrator_id": acct["user_id"], "members": [], "circles": [], "made_on": _today(),
                "made_by": COMMAND, "made_up": bool(made_up), "adults_only": True, "free": True}
        d["institutions"].append(inst)
        return inst
    return _change(run)


def register_launch(iid: str, issuer: str, client_id: str, deployment_id: str, key_pem: str) -> Dict[str, Any]:
    """P6.12 - the institution's learning platform's launch registration (its public key: nothing is fetched)."""
    from agentic_core.integrations import lti_launch as _lti
    fields = {k: " ".join(str(v or "").split()) for k, v in (("issuer", issuer), ("client_id", client_id),
                                                             ("deployment_id", deployment_id))}
    if not all(0 < len(v) <= 200 for v in fields.values()):
        raise Refusal(422, "issuer, client id and deployment id are each 1 to 200 characters")
    _lti.public_key(key_pem)                # a key that does not load is refused before anything is written

    def run(d):
        if not any(i.get("id") == str(iid) for i in d["institutions"]):
            raise Refusal(404, "no institution of that id; nothing was written")
        if any(x.get("issuer") == fields["issuer"] and x.get("client_id") == fields["client_id"]
               and x.get("institution_id") != str(iid) for x in d["launch"]):
            raise Refusal(409, "that issuer and client id are registered for another institution; nothing was written")
        d["launch"] = [x for x in d["launch"] if x.get("institution_id") != str(iid)]
        rec = {"institution_id": str(iid), **fields, "public_key_pem": key_pem, "recorded_on": _today(),
               "recorded_by": COMMAND}
        d["launch"].append(rec)
        return rec
    return _change(run)


def launch_registration(issuer: str, client_id: str) -> Optional[Dict[str, Any]]:
    """The registration matching a launch's issuer and audience, with its institution; None when there is none."""
    d = _read()
    reg = next((x for x in d["launch"] if x.get("issuer") == issuer and x.get("client_id") == client_id), None)
    if reg is None:
        return None
    inst = next((i for i in d["institutions"] if i.get("id") == reg.get("institution_id")), None)
    return None if inst is None else {"registration": reg, "institution": inst}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog=COMMAND, description="The Owner's command: institutions, each its own space.")
    sub = ap.add_subparsers(dest="what", required=True)
    m = sub.add_parser("make", help="make an institution with ACCOUNT its administrator")
    m.add_argument("name")
    m.add_argument("--admin", required=True)
    m.add_argument("--confirm", required=True, help="the administrator's name typed again")
    m.add_argument("--made-up", action="store_true", help="a made-up institution, for the Owner's review")
    k = sub.add_parser("launch-key", help="record an institution's learning platform launch registration")
    k.add_argument("institution")
    k.add_argument("--issuer", required=True)
    k.add_argument("--client-id", required=True)
    k.add_argument("--deployment-id", required=True)
    k.add_argument("--key-file", required=True, help="the learning platform's public key, a PEM file")
    sub.add_parser("show", help="each institution: its name, administrator and counts")
    a = ap.parse_args(argv)
    try:
        if a.what == "show":
            d = _read()
            print("\n".join(f"{i['id']} {i['name']}: administrator {i['administrator']}, {len(i['members'])} "
                            f"member(s), {len(i['circles'])} circle(s)" for i in d["institutions"])
                  or "no institution is made")
            return 0
        if a.what == "make":
            if a.confirm != a.admin:
                print("the name typed again does not match, so nothing was written")
                return 1
            inst = make(a.name, a.admin, a.made_up)
            print(f"{inst['id']} made, its administrator {inst['administrator']} (adults only, free)")
            return 0
        pem = pathlib.Path(a.key_file).read_text(encoding="utf-8")
        reg = register_launch(a.institution, a.issuer, a.client_id, a.deployment_id, pem)
        print(f"launch registration recorded for {reg['institution_id']} on {reg['recorded_on']}")
        return 0
    except (Refusal, OSError, ValueError) as r:
        print(f"not done: {getattr(r, 'detail', None) or type(r).__name__}")
        return 1


# ── 2. the routes' work ───────────────────────────────────────────────────────────────────────────────────────────
def _shown(inst: Dict[str, Any], d: Dict[str, Any], role: str) -> Dict[str, Any]:
    return {"institution_id": inst["id"], "name": inst["name"], "as": role,
            "administrator": inst.get("administrator"), "made_on": inst.get("made_on"),
            "made_up": inst.get("made_up") is True, "adults_only": True, "free": True,
            "members": [{"account": m["account"], "added_on": m.get("added_on")} for m in inst.get("members", [])],
            "circles": [{"circle_id": c["circle_id"], "attached_on": c.get("attached_on")}
                        for c in inst.get("circles", [])],
            "launch_registered": any(x.get("institution_id") == inst["id"] for x in d["launch"])}


def mine(user: dict) -> Dict[str, Any]:
    d = _read()
    out = [{"institution_id": i["id"], "name": i["name"], "as": _role_in(i, user)} for i in d["institutions"]
           if _role_in(i, user)]
    return {"institutions": out, "basis": SCOPE}


def read(user: dict, iid: str) -> Dict[str, Any]:
    d = _read()
    inst = _mine(d, user, iid)
    return {"institution": _shown(inst, d, _role_in(inst, user)), "basis": SCOPE}


def add_member(user: dict, iid: str, account: str) -> Dict[str, Any]:
    _admin_of(user, iid)                    # the caller's own institution first: nothing of the account is read before
    target = _an_adult_account(account)
    if not opens(target):
        raise Refusal(409, MEMBER_HELD)

    def run(d):
        inst = _mine(d, user, iid)
        if _role_in(inst, user) != "administrator":
            raise Refusal(403, NOT_ADMIN)
        if _role_in(inst, target):
            raise Refusal(409, ALREADY)
        x = {"account": target["username"], "account_id": target["user_id"], "added_on": _today()}
        inst["members"].append(x)
        return {"account": x["account"], "added_on": x["added_on"]}
    return _change(run)


def _admin_of(user: dict, iid: str) -> Dict[str, Any]:
    inst = _mine(_read(), user, iid)
    if _role_in(inst, user) != "administrator":
        raise Refusal(403, NOT_ADMIN)
    return inst


def attach_circle(user: dict, iid: str, circle_id: str) -> Dict[str, Any]:
    from agentic_core.religious_domain import circle as _ci
    inst0 = _admin_of(user, iid)
    people = {(inst0["administrator"], str(inst0["administrator_id"]))} | {
        (m["account"], str(m["account_id"])) for m in inst0.get("members", [])}
    c = next((c for c in _ci._read()["circles"] if c.get("id") == str(circle_id)), None)
    if c is None or (c.get("educator"), str(c.get("educator_id"))) not in people:
        raise Refusal(404, NO_CIRCLE)

    def run(d):
        inst = _mine(d, user, iid)
        if _role_in(inst, user) != "administrator":
            raise Refusal(403, NOT_ADMIN)
        if any(x.get("circle_id") == c["id"] for x in inst["circles"]):
            raise Refusal(409, ALREADY_CIRCLE)
        x = {"circle_id": c["id"], "attached_on": _today()}
        inst["circles"].append(x)
        return x
    return _change(run)


def admin_list() -> List[Dict[str, Any]]:
    """Every institution's name, administrator and counts, for the administrator's console (no member names)."""
    return [{"institution_id": i["id"], "name": i["name"], "administrator": i.get("administrator"),
             "members": len(i.get("members", [])), "circles": len(i.get("circles", [])),
             "made_up": i.get("made_up") is True, "made_on": i.get("made_on")} for i in _read()["institutions"]]


# ── the erasure (agentic_core/retention.py) ───────────────────────────────────────────────────────────────────────
def erase_hook(name, acct) -> int:
    """The erasure hook table's row (agentic_core/auth/erase_person.py HOOKS): erase_person by the account's name."""
    return erase_person(str(name or ""))


def erase_person(name: str) -> int:
    """The person taken out of every member list; an institution they administer is kept (never deleted), its
    administrator shown as an erased account. Returns how many records changed."""
    if not _path().exists():
        return 0

    def run(d):
        n = 0
        for inst in d["institutions"]:
            before = len(inst.get("members", []))
            inst["members"] = [m for m in inst.get("members", []) if m.get("account") != name]
            n += before - len(inst["members"])
            if inst.get("administrator") == name:
                inst["administrator"], inst["administrator_id"] = ERASED, None
                n += 1
        return n
    return _change(run)


if __name__ == "__main__":
    raise SystemExit(main())
