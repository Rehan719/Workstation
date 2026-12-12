"""W2010 (P7.10 clause 2; merged round G07, absorbing N06) - THE LOOP'S REVIEWER: the attack list for the candidate's
weight, each attack DRIVEN on the candidate and the verifier's result, or said NOT DRIVEN with its reason.

review(...) reads agentic_core/sandbox/reviewer_attacks.json (the always list and the weight's own), and drives each
attack that has a driver:
  blind_left_green       the verifier's blinds check: each vacuous or unmatched blind named;
  guard_reads_one_field  the guard's source parsed (never run): the fields its assertions read; one field or none is a
                         finding (a fault in any other field passes);
  store_without_erasure  each store the candidate adds (data_path("...")) that neither the retention register nor the
                         candidate's own edits of the register, the erasure's hook table or retention.py name;
  found_low_row_tier     each row the package registers without its tier, and each low one without its batch.
An attack with no driver is NOT DRIVEN, with the reason the list gives; it is never read as passed.

IT IS RUN BY A DIFFERENT PRINCIPAL: the reviewer's account is never the builder's or the verifier's. review 1 (G07):
each principal given (an account id or the loop's account name, loop-reviewer and its kind) is resolved against the
users store's loop principals (agentic_core/auth/loop_principals.py, W2005) and compared BY ACCOUNT ID; one that
resolves to a loop account of another role is refused as the reviewer. Where the loop's accounts are not made on this
machine (a worker without the users store) the comparison is of the names given, and the review says so in
principal_basis, never "by account id". Its findings and its "recommend" are a RECOMMENDATION on the record: it decides nothing, and it counts as NONE of the
chain's reviews - the package still says how many session reviews it needs (two for children, care, isolation, money
and religious release; one otherwise) and the Owner decides (P7.10, CONSOLIDATED 4 Dec)."""
from __future__ import annotations

import ast
import json
import pathlib
import re
from typing import Any, Dict, List, Optional

HERE = pathlib.Path(__file__).resolve().parent
ATTACKS = HERE / "reviewer_attacks.json"
ROOT = HERE.parents[1]
DRIVEN, NOT_DRIVEN = "driven", "not driven"
STORE = re.compile(r"""data_path\(\s*["']([^"']+)["']""")
REGISTER_FILES = ("docs/RETENTION_REGISTER.json", "agentic_core/auth/erase_person.py", "agentic_core/retention.py")


class Refused(ValueError):
    """A review the reviewer will not make (the same principal as the builder or the verifier, an unknown weight)."""


def attack_list() -> Dict[str, Any]:
    """The list read whole; a list with an attack named in a weight but not defined is refused."""
    d = json.loads(ATTACKS.read_text(encoding="utf-8"))
    for w, ids in list(d["weights"].items()) + [("always", d["always"])]:
        for a in ids:
            if a not in d["attacks"]:
                raise Refused(f"the attack list names {a} under {w} and does not define it")
    for a, v in d["attacks"].items():
        if not v.get("driver") and not str(v.get("not_driven_because") or "").strip():
            raise Refused(f"the attack {a} has no driver and says no reason it is not driven")
    return d


def for_weight(weight: str, d: Optional[Dict[str, Any]] = None) -> List[str]:
    d = d or attack_list()
    if weight not in d["weights"]:
        raise Refused(f"no attack list for the weight {weight!r}")
    seen: List[str] = []
    for a in list(d["always"]) + list(d["weights"][weight]):
        if a not in seen:
            seen.append(a)
    return seen


def reviews_needed(weight: str, d: Optional[Dict[str, Any]] = None) -> int:
    d = d or attack_list()
    return 2 if weight in d["two_reviews"] else 1


# ── the drivers ──────────────────────────────────────────────────────────────────────────────────────────────────
def _blind_left_green(ctx: Dict[str, Any]) -> Optional[List[str]]:
    v = ctx.get("verification")
    if not isinstance(v, dict):
        return None
    row = next((r for r in v.get("checks") or [] if r.get("check") == "blinds_all_red"), None)
    if row is None or row.get("state") == "not assessed":
        return None
    if row.get("state") == "met":
        return []
    return [p.strip() for p in str(row.get("basis") or "").split(";") if p.strip()] or ["the blinds were not all red"]


def guard_fields(source: str) -> Dict[str, List[str]]:
    """Per test function in the source: the fields its assertions read (subscript keys and attribute names of what is
    asserted on, never a module's), parsed, never run."""
    out: Dict[str, List[str]] = {}
    for fn in ast.parse(source).body:
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) or not fn.name.startswith("test_"):
            continue
        fields: set = set()
        for node in ast.walk(fn):
            if not isinstance(node, ast.Assert):
                continue
            for sub in ast.walk(node.test):
                if isinstance(sub, ast.Subscript) and isinstance(sub.slice, ast.Constant) and \
                        isinstance(sub.slice.value, (str, int)):
                    fields.add(str(sub.slice.value))
                elif isinstance(sub, ast.Attribute) and not isinstance(sub.ctx, ast.Store):
                    if not (isinstance(sub.value, ast.Name) and sub.value.id[:1].isupper()):
                        fields.add(sub.attr)
                elif isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute) and sub.func.attr == "get" and \
                        sub.args and isinstance(sub.args[0], ast.Constant):
                    fields.add(str(sub.args[0].value))
        out[fn.name] = sorted(fields)
    return out


def _guard_reads_one_field(ctx: Dict[str, Any]) -> Optional[List[str]]:
    src = ctx.get("guard_source")
    if not isinstance(src, str):
        return None
    try:
        got = guard_fields(src)
    except SyntaxError:
        return ["the guard's source is not Python"]
    if not got:
        return ["the guard's source defines no test function"]
    return [f"{name} reads {('one field: ' + f[0]) if f else 'no field'} of what it asserts on"
            for name, f in got.items() if len(f) <= 1]


def _added(candidate: Any) -> Dict[str, str]:
    """What the candidate adds, per file."""
    out: Dict[str, str] = {}
    if not isinstance(candidate, dict):
        return out
    if candidate.get("format") == "edits":
        for e in candidate.get("edits") or []:
            if isinstance(e, dict):
                out[str(e.get("file"))] = out.get(str(e.get("file")), "") + "\n" + str(e.get("replacement") or "")
    else:
        cur = None
        for ln in str(candidate.get("diff") or "").split("\n"):
            if ln.startswith("+++ "):
                cur = ln[4:].strip()
                cur = cur[2:] if cur.startswith("b/") else cur
            elif ln.startswith("+") and cur:
                out[cur] = out.get(cur, "") + "\n" + ln[1:]
    return out


def _store_without_erasure(ctx: Dict[str, Any]) -> Optional[List[str]]:
    added = _added(ctx.get("candidate"))
    stores = sorted({m for f, t in added.items() if f not in REGISTER_FILES for m in STORE.findall(t)})
    if not stores:
        return []
    root = pathlib.Path(ctx.get("root") or ROOT)
    try:
        reg = (root / "docs/RETENTION_REGISTER.json").read_text(encoding="utf-8")
    except OSError:
        reg = ""
    named = reg + "".join(added.get(f, "") for f in REGISTER_FILES)
    return [f"the store {s} the candidate adds is named by neither the retention register nor the erasure's hook table"
            for s in stores if f'"{s}"' not in named and f"'{s}'" not in named]


def _found_low_row_tier(ctx: Dict[str, Any]) -> Optional[List[str]]:
    out = []
    for r in ctx.get("rows") or []:
        if not isinstance(r, dict):
            continue
        if r.get("tier") not in (1, 2, 3):
            out.append(f"the row {r.get('title', '?')[:80]!r} carries no tier")
        elif r.get("severity") == "low" and not r.get("owner_gated") and not r.get("batched_into"):
            out.append(f"the low row {r.get('title', '?')[:80]!r} rides no round (no batch)")
    return out


DRIVERS = {"blind_left_green": _blind_left_green, "guard_reads_one_field": _guard_reads_one_field,
           "store_without_erasure": _store_without_erasure, "found_low_row_tier": _found_low_row_tier}


def _loop_accounts() -> List[Any]:
    """The users store's loop principals as (name, account), read whole (W1710's strict read): empty only where the
    store does not exist or holds none. A store that exists and cannot be read whole is refused, never taken for one
    with no loop accounts: that would compare the review's principals by the names given, not by account id, so
    the separation of reviewer, builder and verifier fails closed."""
    from fastapi import HTTPException
    from agentic_core.auth import core, loop_principals as lp
    try:
        users = core._load_users_strict()
    except HTTPException:
        raise Refused("the users store could not be read whole, so the loop's accounts could not be read: a review's "
                      "principals are not compared by the names given in their place") from None
    return [(n, a) for n, a in users.items() if lp.is_loop_principal(a)]


def _resolve(given: Optional[str], accounts: Optional[List[Any]] = None) -> Optional[Dict[str, str]]:
    """review 1 (G07) - the loop principal an id or account name names: {account_id, loop_role}, or None where the users
    store holds no loop account by that id or name."""
    if not isinstance(given, str) or not given:
        return None
    for name, acct in (_loop_accounts() if accounts is None else accounts):
        if given in (str(acct.get("user_id")), name, acct.get("username")):
            return {"account_id": str(acct["user_id"]), "loop_role": str(acct["loop_role"])}
    return None


def review(*, weight: str, candidate: Any, verification: Optional[Dict[str, Any]], guard_source: Optional[str],
           reviewer_id: str, builder_id: Optional[str], verifier_id: Optional[str],
           rows: Optional[List[Dict[str, Any]]] = None, root: Any = None) -> Dict[str, Any]:
    """The review of one candidate (see the module). Refused when the reviewer is the builder or the verifier."""
    if not isinstance(reviewer_id, str) or not reviewer_id.strip():
        raise Refused("the review names no reviewer principal")
    #  review 1 (G07): one comparison, of account ids where the loop's accounts resolve (the names given otherwise)
    made = _loop_accounts()
    res = {k: _resolve(v, made) for k, v in (("reviewer", reviewer_id), ("builder", builder_id),
                                             ("verifier", verifier_id))}
    #  review 2 (G07): where the loop's accounts ARE made on this machine, every principal is one of them, so the
    #  separation is always of account ids: a name or id that resolves to none (an unknown builder, a person's or an
    #  outside account given as the reviewer) is refused, never compared as a name beside an account id
    unresolved = [k for k, r in res.items() if r is None]
    if made and unresolved:
        raise Refused(f"the loop's accounts are made on this machine and the {', '.join(unresolved)} named is none of "
                      "them: a review's principals are compared by account id")
    if res["reviewer"] and res["reviewer"]["loop_role"] != "reviewer":
        raise Refused(f"the reviewer named is the loop's {res['reviewer']['loop_role']}, not its reviewer: a review is "
                      "made by a different principal")
    acct = {k: (r["account_id"] if r else v) for k, (r, v) in
            {"reviewer": (res["reviewer"], reviewer_id), "builder": (res["builder"], builder_id),
             "verifier": (res["verifier"], verifier_id)}.items()}
    if acct["reviewer"] in {acct["builder"], acct["verifier"]}:
        raise Refused("the reviewer is the account that built or verified this candidate (by account id): a review "
                      "is made by a different principal")
    basis = ("by account id (the loop's accounts, W2005)" if all(res.values()) else
             "by the names given: the loop's accounts are not all made on this machine, so the separation is of the "
             "names, not of account ids")
    d = attack_list()
    ctx = {"candidate": candidate, "verification": verification, "guard_source": guard_source, "rows": rows or [],
           "root": root}
    attacks, findings = [], []
    for aid in for_weight(weight, d):
        a = d["attacks"][aid]
        drv = DRIVERS.get(a.get("driver") or "")
        if drv is None:
            attacks.append({"id": aid, "what": a["what"], "state": NOT_DRIVEN, "reason": a["not_driven_because"]})
            continue
        found = drv(ctx)
        if found is None:
            attacks.append({"id": aid, "what": a["what"], "state": NOT_DRIVEN,
                            "reason": "what it reads is not here (no verifier result, guard or candidate)"})
            continue
        attacks.append({"id": aid, "what": a["what"], "state": DRIVEN, "found": found})
        findings += [f"{aid}: {f}" for f in found]
    return {"principal": acct["reviewer"], "principal_basis": basis, "weight": weight, "list_version": d["version"], "attacks": attacks,
            "findings": findings, "recommendation": "do_not_recommend" if findings else "recommend",
            "reviews_needed": reviews_needed(weight, d), "counts_as_review": False,
            "decides": ("nothing: a recommendation on the record; the chain's session reviews and the Owner's "
                        "decision are still needed")}
