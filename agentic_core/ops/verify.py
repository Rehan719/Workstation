"""A FIX IS VERIFIED BY SOMEONE OTHER THAN WHO PROPOSED OR RAN IT (W2112, P8.11 clauses 1-2; merged round G18, absorbing
A07).

A VerificationResult (contracts.VerificationResult) is written per execution and per incident closure, and per fix an
entity applied (W2117, P8.15 clause 4). It is a PERSON's record: a different person verifies. The proposer and the
executor of what is verified never verify it (by account id: an executor's own "verified" is refused), and no model, no
loop principal, no machine name, no MCP client and no issued key verifies at all (owner_ids.person_refusal and the
machine names below). With sign-in off every route's act is the one administrator's ("the administrator (sign-in is
off)"), so an incident that person moved to executing cannot be verified by them: verification by another needs a
second person, which the Owner's review accounts give with sign-in on.

THE CHECKS, each PASS, FAIL or NOT_ASSESSED with its evidence refs (a probe's id and state, a record's id):
  action_ran         the action ran (its execution record)
  right_target       on the right target
  condition_absent   the failure condition is absent (the probe that detected it re-read)
  function_works     the function works (the service's health contract)
  no_regression      no regression (the other probes on the blast radius)
  security_intact    isolation and the audit chains intact
  persistent         still absent after N beats
  evidence_supports  the evidence supports closure
A check the verifier does not state is NOT_ASSESSED, never PASS. CRITICAL names the checks a closure cannot leave
NOT_ASSESSED. The OUTCOME is PASS when no check FAILs and no critical check is NOT_ASSESSED; FAIL when any check
FAILs; otherwise NOT_ESTABLISHED. An incident moves to resolved only after a closure verification of PASS made since
it last entered verifying (agentic_core/ops/incidents.py transition), so a closure with a NOT_ASSESSED critical check
stays open.

A USER'S TICKET is untouched: it closes as resolved only by the user's own confirmation (P3.18;
agentic_core/support/tickets.py confirm), whatever ATS verified. Nothing here writes a ticket.

THE STORE is data_path("ops_verifications.json"): {"results": [...]}, read whole and strictly (Refused 503 when it
cannot be), written atomically under its lock, the newest RESULTS_CAP kept. A result holds check names, words from
RESULTS, evidence refs, ids and the verifier's account id; no name, no ticket's words.
"""
from __future__ import annotations

import pathlib
from typing import Any, Dict, Iterable, List, Optional, Tuple

from agentic_core.ops import contracts as C

STORE_NAME = "ops_verifications.json"
CHECKS = ("action_ran", "right_target", "condition_absent", "function_works", "no_regression", "security_intact",
          "persistent", "evidence_supports")
CRITICAL = ("action_ran", "right_target", "condition_absent", "function_works", "security_intact")
RESULTS = ("PASS", "FAIL", "NOT_ASSESSED")
OUTCOMES = ("PASS", "FAIL", "NOT_ESTABLISHED")
SUBJECTS = ("execution", "closure", "entity_fix", "rollback")      # G59 (FU-2719): a typed action's rollback
RESULTS_CAP = 5000
SIGNED_OFF = "the administrator (sign-in is off)"
ERASED = "an erased account"
NO_AI = ("refused: a verification is a person's act; a model, a loop principal, a machine, an MCP client or an issued "
         "key never verifies. Nothing was written")
NOT_ANOTHER = ("refused: {who} {did} what is verified; a different person verifies (an executor's own \"verified\" is "
               "never taken). Nothing was written")
NOT_PASSED = ("resolved needs a closure verification of PASS by another person since the incident entered verifying "
              "(no check FAILed, no critical check NOT_ASSESSED); {why}. Nothing was written")
MACHINE_NAMES = ("biobus", "cca", "cca_ai", "cca_ai_model_marker", "system", "single-user-mode", "ops.approvals",
                 "mcp", "mcp_client", "loop", "model", "ai", "ats")


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def store_path() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path(STORE_NAME))


def _read() -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        doc = read_json_strict(store_path(), lambda: {"results": []}, expect=dict)
    except StoreUnavailable as e:
        raise Refused(503, f"the verifications store could not be read whole ({e.problem}); nothing was written") \
            from None
    if not isinstance(doc.get("results"), list):
        raise Refused(503, "the verifications store's results is not a list; nothing was written")
    return doc


def results() -> List[Dict[str, Any]]:
    return list(_read()["results"])


# ── who verifies ───────────────────────────────────────────────────────────────────────────────────────────────────

def actor(user: Any) -> str:
    """The id an act is recorded under (as the ops routes record it): the account's id; with sign-in off, said so."""
    from agentic_core.auth.core import auth_enabled
    if not auth_enabled():
        return SIGNED_OFF
    from agentic_core.auth import owner_ids
    return str((owner_ids.account_id_of(user) if isinstance(user, dict) else None) or "an account with no id")


def person_refusal(user: Any) -> Optional[str]:
    """None when this caller is a person who may verify; else the refusal. A loop principal, a machine's name, a
    non-person account kind, a model's marker or an issued key is refused whether sign-in is on or off."""
    from agentic_core.auth import loop_principals, owner_ids
    if isinstance(user, dict):
        name = str(user.get("username") or user.get("name") or "").lower()
        if (loop_principals.is_loop_principal(user) or user.get("role") == loop_principals.LOOP_ROLE
                or name in MACHINE_NAMES or user.get("account_kind") in owner_ids.NOT_PERSON_KINDS
                or user.get("model") or user.get("person") is False):
            return NO_AI
    elif user is not None:
        return NO_AI
    if loop_principals.acting() is not None:
        return NO_AI
    return NO_AI if owner_ids.person_refusal(user) else None


def _moved_by(inc: Dict[str, Any], states: Iterable[str]) -> set:
    want = set(states)
    return {str(t.get("by")) for t in inc.get("transitions") or [] if t.get("to") in want and t.get("by")}


def excluded(inc: Dict[str, Any]) -> Dict[str, set]:
    """Who may not verify this incident: its proposer(s) and its executor(s), by the id each move recorded."""
    ex = _moved_by(inc, ("executing",))
    acted = (inc.get("facts") or {}).get("acted")
    if isinstance(acted, dict) and acted.get("by"):
        ex.add(str(acted["by"]))
    return {"proposed": _moved_by(inc, ("proposed",)), "executed": ex}


# ── the result ─────────────────────────────────────────────────────────────────────────────────────────────────────

def outcome(checks: Dict[str, Dict[str, Any]]) -> Tuple[str, str]:
    if any(c["result"] == "FAIL" for c in checks.values()):
        failed = [k for k, c in checks.items() if c["result"] == "FAIL"]
        return "FAIL", "failed: " + ", ".join(failed)
    open_ = [k for k in CRITICAL if checks[k]["result"] == "NOT_ASSESSED"]
    if open_:
        return "NOT_ESTABLISHED", "a critical check is not assessed: " + ", ".join(open_)
    return "PASS", "no check failed and every critical check was assessed"


def _checks(given: Any) -> Dict[str, Dict[str, Any]]:
    if given is None:
        given = {}
    if not isinstance(given, dict):
        raise Refused(422, "checks are {name: {result, evidence}}; nothing was written")
    unknown = [k for k in given if k not in CHECKS]
    if unknown:
        raise Refused(422, f"{', '.join(map(str, unknown))[:80]} is not a check ({', '.join(CHECKS)}); nothing was "
                           "written")
    out: Dict[str, Dict[str, Any]] = {}
    for k in CHECKS:
        v = given.get(k)
        if v is None:
            out[k] = {"result": "NOT_ASSESSED", "evidence": [], "said": "not stated by the verifier"}
            continue
        res = v.get("result") if isinstance(v, dict) else v
        if res not in RESULTS:
            raise Refused(422, f"{k}'s result is one of {', '.join(RESULTS)}; nothing was written")
        ev = [str(e)[:120] for e in ((v.get("evidence") if isinstance(v, dict) else None) or [])
              if isinstance(e, str)][:10]
        if res != "NOT_ASSESSED" and not ev:
            raise Refused(422, f"{k} is {res} with no evidence ref; a check names what it read. Nothing was written")
        out[k] = {"result": res, "evidence": ev}
    return out


def record(subject: str, subject_id: str, checks: Any, user: Any, *, not_by: Optional[Dict[str, set]] = None,
           vsb_id: Optional[str] = None, made_up: bool = False, at: Optional[float] = None) -> Dict[str, Any]:
    """Write one VerificationResult for (subject, subject_id). not_by names who may not verify it ({"proposed": ids,
    "executed": ids}). Refused (nothing written) for a verifier who is not a person or who proposed or ran it."""
    if subject not in SUBJECTS:
        raise Refused(422, f"a verification's subject is one of {', '.join(SUBJECTS)}; nothing was written")
    why = person_refusal(user)
    if why:
        raise Refused(403, why)
    who = actor(user)
    for did, ids in (not_by or {}).items():
        if who in ids:
            raise Refused(403, NOT_ANOTHER.format(who="this account" if who != SIGNED_OFF else SIGNED_OFF,
                                                  did={"proposed": "proposed", "executed": "ran",
                                                       "applied": "applied"}.get(did, did)))
    ch = _checks(checks)
    word, said = outcome(ch)
    from agentic_core.config import atomic_write_json, store_lock
    import time
    t = time.time() if at is None else at
    rec = {"id": C.new_id("VerificationResult"), "version": 1, "subject": subject, "subject_id": str(subject_id)[:60],
           "vsb_id": (str(vsb_id)[:80] if vsb_id else None), "checks": ch, "outcome": word, "said": said,
           "critical": list(CRITICAL), "verifier": who, "at": C.now_iso(t),
           "provenance": C.provenance(who, "agentic_core/ops/verify.py", C.now_iso(t), made_up),
           "made_up": bool(made_up)}
    probs = C.check("VerificationResult", rec)
    if probs:
        raise Refused(500, "a verification is not in its shape (" + "; ".join(probs[:3]) + "); nothing was written")
    with store_lock(store_path()):
        doc = _read()
        doc["results"] = (doc["results"] + [rec])[-RESULTS_CAP:]
        atomic_write_json(store_path(), doc)
    return rec


def verify_incident(incident_id: str, kind: str, checks: Any, user: Any) -> Dict[str, Any]:
    """An execution's or a closure's verification of one incident (kind "execution" | "closure")."""
    from agentic_core.ops import incidents
    if kind not in ("execution", "closure"):
        raise Refused(422, "an incident's verification is of its execution or its closure; nothing was written")
    inc = incidents.get(incident_id)
    if inc is None:
        raise Refused(404, f"no incident {str(incident_id)[:40]}")
    if kind == "execution" and not (inc.get("facts") or {}).get("acted"):
        raise Refused(409, "nothing ran on this incident (no acted fact); there is no execution to verify. Nothing "
                           "was written")
    if kind == "closure" and inc["state"] != "verifying":
        raise Refused(409, f"a closure is verified while the incident is verifying (it is {inc['state']}); nothing "
                           "was written")
    return record(kind, inc["id"], checks, user, not_by=excluded(inc), vsb_id=inc.get("vsb_id"),
                  made_up=bool(inc.get("made_up")))


def closure_passes(inc: Dict[str, Any]) -> Tuple[bool, str]:
    """Whether a closure verification of PASS, by someone who neither proposed nor ran it, was written for this
    incident since it last entered verifying."""
    since = next((t.get("at") for t in reversed(inc.get("transitions") or []) if t.get("to") == "verifying"), None)
    if since is None:
        return False, "the incident never entered verifying"
    mine = [r for r in results() if r.get("subject") == "closure" and r.get("subject_id") == inc.get("id")
            and str(r.get("at")) >= str(since)]
    if not mine:
        return False, "no closure verification was written since it entered verifying"
    last = mine[-1]
    bad = excluded(inc)
    if last["verifier"] in bad["proposed"] | bad["executed"]:
        return False, "the latest closure verification is by the proposer or the executor"
    if last["outcome"] != "PASS":
        return False, f"the latest closure verification reads {last['outcome']} ({last['said']})"
    return True, f"verification {last['id']} reads PASS"


def latest_for(subject: str, subject_id: str) -> Optional[Dict[str, Any]]:
    return next((r for r in reversed(results()) if r.get("subject") == subject and r.get("subject_id") == subject_id),
                None)


def erase(account_id: Optional[str]) -> int:
    """The verifier's account id taken out ("an erased account"); every result is kept."""
    if not account_id or not store_path().exists():
        return 0
    from agentic_core.config import atomic_write_json, store_lock
    n = 0
    with store_lock(store_path()):
        doc = _read()
        for r in doc["results"]:
            if r.get("verifier") == account_id:
                r["verifier"] = ERASED
                n += 1
            if (r.get("provenance") or {}).get("by") == account_id:
                r["provenance"]["by"] = ERASED
        if n:
            atomic_write_json(store_path(), doc)
    return n


def erase_hook(name: str, acct: Any) -> int:
    try:
        return erase((acct or {}).get("user_id"))
    except Refused as exc:
        from agentic_core.retention import Refused as _R
        raise _R(exc.detail) from None
