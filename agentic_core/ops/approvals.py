"""WHAT RUNS UNASKED: A STANDING APPROVAL BOUND TO EXACT VALUES, A RESERVED RECOVERY LANE AND RETRY CAPS (W2111, P8.10;
merged round A06).

Built on W3000's rule: only a person approves. A standing approval is a person's approval of exactly bounded values,
nothing wider; the executor is never the approver; no machine creates, decides or widens one.

TIERS (ACTIONS, registered here; W2110's runner and the rounds that call this module add none of their own):
  observation     runs in any mode at or above OBSERVE; no approval.
  low             runs only in ACT_LOW and only under a standing approval; with none it is PROPOSED (a Change Control
                  record filed in PROPOSE or ACT_LOW), never run.
  medium          a Change Control change is filed per execution and waits (PROPOSE or ACT_LOW); nothing is applied
                  here: Change Control's own implement step applies it after a person's decision.
  high            as medium, and the Board's ratification of a person's approval is needed (W464 as W3000 leaves it).
  owner_reserved  refused with the sentence naming the Owner's act (deployment, the cloud, disk size, external
                  channels, external AI, money, entity retirement); never a standing approval and no record filed.
  An action whose target is an outside service ("outside:<use id>", or every target of a kind declared outside) is
  owner_reserved ("external channels") until the Owner's PERMITTED_USE row admits it (use_register.mcp_admitted).
  An action whose rollback is "none: irreversible" is never run from here and never has a standing approval.

A STANDING APPROVAL is an ordinary Change Control record (agentic_core/api/change_control.py: no store of its own here),
filed by file_approval() and decided only by a person's explicit decision (an administrator's override, by_verified;
never auto_approved, auto_approved_immune_defence, a model's marker, the health rule, biobus or a loop principal).
  bound "bounds" (the default; LOW kinds): type config_minor (LOW). Its payload names {action_id, targets (an explicit
                  list, or {"filter": {"kind"|"owner": value}} over the services ATS watches, with the ids it matched
                  at filing written beside it as filter_matched: an execution's target is one of those AND still
                  matches, so the filter never grows with the inventory), environment ("local" |
                  "release", read from the machine's own marker as the loop's sandbox reads it, P7.8), bounds (each
                  argument's {"min","max"} | {"one_of": [...]} | {"equals": v}; an argument with no bound is refused),
                  expires_at (UTC, "YYYY-MM-DDTHH:MM:SSZ" only, at most 30 days after filing), single_use}.
  bound "exact" (mcp.call, capability.promote, capability.retire, item 9's and item 10's): filed as the kind's filed_as
                  (config_major, capability_add or capability_remove; default config_major), its tier the filed type's
                  (_TIER_MAP: MEDIUM, MEDIUM, HIGH), never the caller's. The payload carries the execution's digest and
                  its environment and no bounds (and, since G10, the exact args, so the person sees what they approve;
                  the digest binds the run); single_use is always true and expires_at at most 24 hours after filing.
                  A HIGH exact approval also needs the Board's ratification of that person's approval.
  The record's description holds the payload as canonical JSON and its digest; Change Control's own decision digest
  (W1763, decision_body_sha256) binds the body the person decided, so a record edited by hand after the decision is
  refused, and so is a payload whose stated digest is not its own.

THE DIGEST: sha256 (hex) of the RFC 8785 JSON Canonicalization Scheme (JCS) serialisation of JSON types only (object
with string keys sorted by their UTF-16 code units, array, string, finite number, true, false, null; no default=str,
no tuple, no other type: anything else is refused). Numbers are written as ECMAScript's Number.prototype.toString
writes them; an integer outside +-(2**53 - 1) is refused. An execution's digest is that of
{"action_id", "args", "environment", "targets"} as the execution names them; the run recomputes it and refuses a
difference.

AN EXECUTION carries {approval_id, digest}; execute() refuses when: no approved record (or not a person's decision,
or its body or payload changed); the action differs; the environment differs from this machine's; the expiry has
passed (by this machine's clock, never an instant the caller names); a single-use approval was used already (checked
and marked under one lock, and marked on the Change Control record too, compare-and-set under its own lock, so two
racing executions run one and this module's record read as new never makes a used approval unused);
a target or an argument is outside the bounds (an exact kind: any difference at all); the executor is the approver
(or the Board member who ratified it, who is never the approver); the action is irreversible or the Owner's. Only a
low kind with bounds is marked recovery (an observation, such as diagnosis, never takes the reserve).

RESERVE (agentic_core/organism/jobs.py admit()): a stated share of the work budget's window (WS_RECOVERY_RESERVE_SHARE,
recommended 0.10) and one admission slot are held for job kinds marked recovery; diagnosis and every other kind are
refused the reserve. An unused reserve returns at the window's end (the window is the budget's own).

CAPS: one execution per target at a time (a lock held in the record, its holder's process checked); a platform cap
of executions per hour (OPS_ACTIONS_HOURLY_CAP, recommended 6); a retry-storm breaker: the same action failing twice
in a row on one target opens a circuit for that pair (held in memory and in the record), raises the
remediation.failed event (the operators' inboxes, agentic_core/ops/alerts.py) and refuses until an administrator
closes it (POST /api/v1/ops/circuits/{circuit_id}/close).

W2111 ITEM 10 (P17.4, P17.25, P17.28; its own landing, merged round G10) - P17's exact kinds and the Owner's console:
  * MEDIUM kinds filed as config_major: protocol.delegate, protocol.peer_approve, agui.interrupt, a2a.input,
    acp.permission, commerce.checkout_wst. HIGH kinds filed as commerce_high: commerce.checkout (only a non-synthetic
    outside sale, which cannot exist before P17.42), commerce.refund, ap2.mandate.sign. commerce_high is a Change
    Control type of its own (HIGH, _TIER_MAP) with NO IMPLEMENT STEP: the approval is a record the P17 code reads, and
    Change Control's /implement refuses it (nothing is applied, run or paid from there). Their payloads are the P17
    rounds'; this module adds no store.
  * THE OWNER AT THE CONSOLE is the only decider while sign-in is off (with sign-in off no page decision is
    by_verified, so none counts here; FU-2472):
        python -m agentic_core.ops.approvals decide <cca_id>     (approve or reject)
        python -m agentic_core.ops.approvals ratify <cca_id>     (a HIGH record: the Board's ratification, as the Owner
                                                                  directs it, a second act at the console)
    Each refuses with sign-in on (a person then decides on Change Control's decision page, or from the inbox), inside a
    contained process (contain.contained: the scrubbed environment's mark, the sandbox block's settings) or a loop
    principal's request, inside an agent session or without stdin, stdout and stderr on one terminal (G03's check,
    agentic_core/mcp/grants.py terminal_refusal), and unless the record's payload digest is typed back. It shows the
    payload with every character outside printable ASCII escaped as a backslash, u and its hex digits (escaped()), so
    a look-alike or invisible character is seen. The record says CONSOLE_SAID: "decided at the console; who typed it is not verified by the
    application" (decision_source owner_console, by_verified false). A console decision counts only while sign-in is
    off, for a record this module filed, at the tier its filed type has.
  * claim_exact(): an exact kind's approval checked (authorise) and its single use taken, for a caller that runs the
    act itself (MCP's perimeter, W2905): no ATS mode, admission lane or ATS cap is read, since the act is not ATS's.

RECORDS: data_path("ops_approvals.json"): the uses of single-use approvals, the runs of the last hours, the failures
in a row and the circuits, the refusals with their reasons (the newest kept), and per UK day the reserve admissions and
the refusals the morning brief counts. It holds action ids, target ids, change ids, instants, reasons and the account
name of whoever executed or closed a circuit; no other person's data. It FAILS CLOSED (review 2): a record that cannot
be read whole, or that is missing after it existed (this process saw it, or a standing approval's record carries the
mark of a run under it), refuses every execution and is never re-created as new, so its uses, circuits and counts are
never reset by deleting it.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import math
import os
import re
import threading
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from agentic_core.config import StoreUnavailable, atomic_write_json, data_path, read_json_strict, store_lock

STORE_NAME = "ops_approvals.json"
TIERS = ("observation", "low", "medium", "high", "owner_reserved")
BOUND_KINDS = ("bounds", "exact")
FILED_AS = ("config_major", "capability_add", "capability_remove", "migration_step", "migration_consequential",
            "commerce_high")
CONSOLE = "the Owner at the console"
CONSOLE_SOURCE = "owner_console"
CONSOLE_SAID = "decided at the console; who typed it is not verified by the application"
CONSOLE_APPROVER_ID = "console:the-owner"
CONSOLE_BOARD_ID = "console:the-board-on-the-owners-direction"
STANDING_TYPE = "config_minor"
ENVIRONMENTS = ("local", "release")
IRREVERSIBLE = "none: irreversible"
MAX_DAYS = 30
EXACT_MAX_HOURS = 24
CAP_SETTING = "OPS_ACTIONS_HOURLY_CAP"
CAP_DEFAULT, CAP_MOST = 6, 60
FAILS_TO_OPEN = 2
KEEP_REFUSALS = 500
KEEP_RUN_SECONDS = 6 * 3600
DAYS_KEPT = 60
OUTSIDE_PREFIX = "outside:"
PAYLOAD_HEAD = "W2111 standing approval. Payload (RFC 8785 canonical JSON):"
DIGEST_HEAD = "Payload sha256:"
OWNER_ACTS = ("deployment", "the cloud", "disk size", "external channels", "external AI", "money",
              "entity retirement")
OWNER_SENTENCE = ("Refused: {action} is the Owner's act ({act}). Only the Owner's own explicit decision does it: no "
                  "standing approval covers it, ATS does not run it, and nothing was filed.")
REMEDIATION_EVENT = "remediation.failed"
_EXPIRY = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,119}$")
_LOCK = threading.Lock()                         # this process's own, inside the store's lock


class Refused(Exception):
    """An execution or a filing this module will not make: nothing ran and nothing was filed. `code` names the rule."""

    def __init__(self, code: str, reason: str, status: int = 409):
        self.code = code
        self.reason = reason
        self.status = status
        super().__init__(reason)


# ── the digest (RFC 8785) ──────────────────────────────────────────────────────────────────────────────────────────

def _number(v: Any) -> str:
    if isinstance(v, int):
        if abs(v) > 2 ** 53 - 1:
            raise TypeError(f"the integer {v} is outside what JSON numbers hold exactly (2**53 - 1)")
        return str(v)
    if not math.isfinite(v):
        raise TypeError("a number that is not finite is not JSON")
    if v == 0:
        return "0"
    #  ECMAScript Number::toString from the shortest round-trip digits (Python's repr gives the same digits)
    sign = "-" if v < 0 else ""
    m, _, e = repr(abs(v)).partition("e")
    exp = int(e) if e else 0
    ip, _, fp = m.partition(".")
    digits = (ip + fp).lstrip("0")
    point = len(ip) + exp - (len(ip + fp) - len((ip + fp).lstrip("0")))
    digits = digits.rstrip("0") or "0"
    k, n = len(digits), point
    if k <= n <= 21:
        out = digits + "0" * (n - k)
    elif 0 < n <= 21:
        out = digits[:n] + "." + digits[n:]
    elif -6 < n <= 0:
        out = "0." + "0" * (-n) + digits
    else:
        x = n - 1
        out = digits[0] + ("." + digits[1:] if k > 1 else "") + "e" + ("+" if x >= 0 else "-") + str(abs(x))
    return sign + out


def _string(s: str) -> str:
    if any(0xD800 <= ord(ch) <= 0xDFFF for ch in s):
        raise TypeError("a string with a lone surrogate is not JSON")
    return json.dumps(s, ensure_ascii=False)


def canonical(v: Any) -> str:
    """RFC 8785 (JCS) over JSON types only; anything else raises TypeError (never default=str)."""
    if v is None:
        return "null"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, (int, float)) and type(v) in (int, float):
        return _number(v)
    if type(v) is str:
        return _string(v)
    if type(v) is list:
        return "[" + ",".join(canonical(x) for x in v) + "]"
    if type(v) is dict:
        if not all(type(k) is str for k in v):
            raise TypeError("an object's keys are strings")
        keys = sorted(v, key=lambda k: k.encode("utf-16-be"))
        return "{" + ",".join(_string(k) + ":" + canonical(v[k]) for k in keys) + "}"
    raise TypeError(f"{type(v).__name__} is not a JSON type")


def digest(v: Any) -> str:
    return hashlib.sha256(canonical(v).encode("utf-8")).hexdigest()


def execution_digest(action_id: str, targets: List[str], args: Dict[str, Any], environment: str) -> str:
    return digest({"action_id": action_id, "args": args, "environment": environment, "targets": targets})


# ── the actions ────────────────────────────────────────────────────────────────────────────────────────────────────

def _tier_map() -> Dict[str, str]:
    from agentic_core.api import change_control as CC
    return dict(CC._TIER_MAP)


def make_action(action_id: str, *, tier: Optional[str] = None, rollback: str, recovery: bool = False,
                bound: str = "bounds", filed_as: Optional[str] = None, outside: bool = False,
                owner_act: Optional[str] = None, what: str = "") -> Dict[str, Any]:
    """One action kind, checked. An exact kind's tier is its filed type's, never the caller's."""
    if not isinstance(action_id, str) or not _ID.match(action_id):
        raise ValueError(f"{action_id!r} is not an action id")
    if bound not in BOUND_KINDS:
        raise ValueError(f"bound {bound!r} is not one of {BOUND_KINDS}")
    if bound == "exact":
        filed_as = filed_as or "config_major"
        if filed_as not in FILED_AS:
            raise ValueError(f"an exact kind is filed as one of {FILED_AS}, not {filed_as!r}")
        derived = _tier_map()[filed_as].lower()
        if tier is not None and tier != derived:
            raise ValueError(f"an exact kind's tier is its filed type's ({filed_as}: {derived}); the caller does not "
                             f"set it ({tier!r})")
        tier = derived
    elif filed_as is not None:
        raise ValueError("filed_as is declared only by an exact kind")
    if tier not in TIERS:
        raise ValueError(f"tier {tier!r} is not one of {TIERS}")
    if recovery and (tier != "low" or bound != "bounds"):
        #  W2111 review 1 - the reserve is for a typed recovery action under a person's standing approval: an
        #  observation (diagnosis reads) or a kind decided per execution never takes it by declaring itself recovery
        raise ValueError("only a low kind with bounds is a recovery kind (the reserve is never an observation's)")
    if tier == "owner_reserved" and owner_act not in OWNER_ACTS:
        raise ValueError(f"an owner_reserved kind names the Owner's act, one of {OWNER_ACTS}")
    if not isinstance(rollback, str) or not rollback.strip():
        raise ValueError("every action states its rollback (\"none: irreversible\" when it has none)")
    return {"action_id": action_id, "tier": tier, "rollback": rollback, "recovery": bool(recovery), "bound": bound,
            "filed_as": filed_as, "outside": bool(outside), "owner_act": owner_act, "what": what}


ACTIONS: Dict[str, Dict[str, Any]] = {}


def register_action(action_id: str, **kw: Any) -> Dict[str, Any]:
    a = make_action(action_id, **kw)
    ACTIONS[action_id] = a
    return a


register_action("probe.read", tier="observation", rollback="none needed: it reads and writes nothing",
                what="read a readiness probe")
register_action("heartbeat.restart", tier="low", recovery=True,
                rollback="none needed: the heartbeat is stopped and started again and keeps every store as it was",
                what="restart the heartbeat's loop")
register_action("lever.set", tier="medium",
                rollback="the lever's previous value is set back (Change Control keeps it as old_value)",
                what="set a governed lever through Change Control")
#  MANDATE 8 (W2905, MCP-A05) and MANDATE 9 (W3006, OSICAE OS-02a): the exact kinds; their payloads are the callers'
register_action("mcp.call", bound="exact", filed_as="config_major", outside=True,
                rollback="none needed: the call's own record says what it did; an outside effect is the server's",
                what="one MCP tool call, exactly as approved")
register_action("capability.promote", bound="exact", filed_as="capability_add",
                rollback="the incumbent is promoted back (W3006)", what="promote an evaluated capability")
register_action("capability.retire", bound="exact", filed_as="capability_remove",
                rollback="the retired capability is restored (retirement never deletes, W3006)",
                what="retire a capability")
#  W2111 ITEM 9 (merged round G08, with BM-02 W3103; P16.3) - THE MIGRATION KINDS, each exact (one step, bound to its
#  blueprint or batch digest; agentic_core/migration/execute.py reads the approval and the approver's standing again
#  when the step runs). HIGH: a person's approval, then the Board's ratification by another person (W3000). MEDIUM: a
#  person's approval. No standing approval covers any of them (exact: single use, at most 24 hours).
register_action("migration.activate", bound="exact", filed_as="migration_consequential",
                rollback="the activation is reverted by the authority register's reversion (BM-07); nothing is deleted",
                what="activate a customer's migrated function")
register_action("migration.cutover", bound="exact", filed_as="migration_consequential",
                rollback="authority returns to the source by reversion (BM-07); records made after cutover are kept",
                what="cut a customer's function over to the platform")
register_action("migration.remediate_sensitive", bound="exact", filed_as="migration_consequential",
                rollback="nothing is deleted and what was there before is kept, but a person's record once joined to another "
                         "is not taken apart again on this platform",
                what="remediate an identity, finance, legal, HR or regulated record in a migration")
register_action("migration.exclude", bound="exact", filed_as="migration_step",
                rollback="the exclusion is withdrawn; the record's disposition returns to unresolved",
                what="exclude a source record from a migration, with its reason")
register_action("migration.release", bound="exact", filed_as="migration_step",
                rollback="the released item is returned to quarantine",
                what="release a quarantined item to the next zone")
#  W2111 ITEM 10 (merged round G10; P17.4, P17.25, P17.28) - P17's exact kinds: MEDIUM filed as config_major, HIGH filed
#  as commerce_high (no implement step). Their payloads, and the code that reads each approval, are the P17 rounds'
for _k10, _w10 in (("protocol.delegate", "a delegation to an agent, for one exact act (P17.4)"),
                   ("protocol.peer_approve", "a peer approved for one exact exchange (P17.5)"),
                   ("agui.interrupt", "an AG-UI interrupt answered (P17.17)"),
                   ("a2a.input", "an A2A task's requested input given (P17.8)"),
                   ("acp.permission", "an ACP permission request answered (P17.22)"),
                   ("commerce.checkout_wst", "a checkout in the platform's own token completed (P17.25)")):
    register_action(_k10, bound="exact", filed_as="config_major",
                    rollback="none needed: the approval is a record the act reads; the act keeps its own record",
                    what=_w10)
for _k10, _w10 in (("commerce.checkout", "a non-synthetic outside sale completed (P17.25; none before P17.42)"),
                   ("commerce.refund", "a refund made (P17.27)"),
                   ("ap2.mandate.sign", "a person's open AP2 mandate signed (P17.28)")):
    register_action(_k10, bound="exact", filed_as="commerce_high",
                    rollback="none from here: commerce_high has no implement step; the act's own reversal is its own",
                    what=_w10)
#  W3104 (P16.33) - customer.access_grant is NAMED here and DECIDED ELSEWHERE: Change Control is decided by
#  administrators, the grantees' own role, so a customer's consent to an administrator's access is the entity owner's own
#  act on the grant ledger (agentic_core/auth/access_grants.py). Filing or executing it here is refused.
register_action("customer.access_grant", tier="medium",
                rollback="the grant is revoked (the customer, or the grantee, ends it at once)",
                what="an administrator's access to a customer business's records, consented by the customer")
DECIDED_ELSEWHERE = {
    "customer.access_grant": ("refused: a customer's consent to an administrator's access is decided only by the "
                              "entity's owner on the grant ledger (agentic_core/auth/access_grants.py), never in Change "
                              "Control, whose deciders are administrators; nothing was filed"),
}


def action(action_id: Any) -> Dict[str, Any]:
    a = ACTIONS.get(action_id) if isinstance(action_id, str) else None
    if a is None:
        raise Refused("unregistered", f"{str(action_id)[:80]!r} is not a registered action; nothing ran", 422)
    return a


def _owner_reserved(a: Dict[str, Any], targets: List[str]) -> Optional[str]:
    """The Owner's act this action is, or None."""
    if a["tier"] == "owner_reserved":
        return a["owner_act"]
    from agentic_core.ai import use_register
    for t in targets:
        use = t[len(OUTSIDE_PREFIX):] if t.startswith(OUTSIDE_PREFIX) else (t if a["outside"] else None)
        if use is not None:
            try:
                ok = use_register.mcp_admitted(use)
            except Exception:                           # noqa: BLE001 - a register that cannot be read admits nothing
                ok = False
            if not ok:
                return "external channels"
    return None


# ── the machine and the clock ──────────────────────────────────────────────────────────────────────────────────────

def machine_environment() -> Tuple[str, str]:
    """"release" or "local", read as the loop's sandbox reads the machine's own marker (P7.8): WS_MACHINE_ROLE, and
    with no role set a data root at the release machine's path."""
    from agentic_core.sandbox import runner
    role = (os.environ.get(runner.ROLE_SETTING) or "").strip().lower()
    if role == runner.RELEASE_ROLE:
        return "release", f"{runner.ROLE_SETTING}={runner.RELEASE_ROLE}"
    if not role:
        import pathlib
        from agentic_core import store_paths
        if pathlib.PurePosixPath(str(store_paths.DATA_DIR).replace("\\", "/")) == pathlib.PurePosixPath(
                runner.RELEASE_DATA_ROOT):
            return "release", f"no machine role is set and the data root is the release machine's"
    return "local", f"the machine role is {role or 'not set'} and the data root is not the release machine's"


def _clock() -> float:
    import time
    return time.time()


def _iso(t: float) -> str:
    return _dt.datetime.fromtimestamp(t, _dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(at: Any) -> Optional[float]:
    """A UTC instant written "YYYY-MM-DDTHH:MM:SSZ" (and nothing else: an offset or a local time is refused)."""
    if not isinstance(at, str) or not _EXPIRY.match(at):
        return None
    try:
        return _dt.datetime.strptime(at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=_dt.timezone.utc).timestamp()
    except ValueError:
        return None


def _record_instant(at: Any) -> Optional[float]:
    """An instant as Change Control writes it (UTC, Z)."""
    if not isinstance(at, str):
        return None
    try:
        d = _dt.datetime.fromisoformat(at.replace("Z", "+00:00"))
    except ValueError:
        return None
    return d.timestamp() if d.tzinfo else None


# ── the record ─────────────────────────────────────────────────────────────────────────────────────────────────────

def store_path():
    return data_path(STORE_NAME)


def _new() -> Dict[str, Any]:
    return {"uses": {}, "runs": [], "running": {}, "failures": {}, "circuits": {}, "refusals": [], "days": {},
            "about": ("ATS's standing-approval record (W2111, P8.10): uses of single-use approvals, recent runs, "
                      "failures in a row, circuits, refusals and per-day counts. Ids, instants and reasons only.")}


_KNOWN: Dict[str, bool] = {}                          # W2111 review 2: the store paths this process has seen exist
RUN_EVENT = "standing_approval_run"                     # a standing approval's first run, marked on its own record


def _traced(path: str) -> bool:
    """W2111 review 2 - whether this store EXISTED before: this process saw it, or a Change Control record carries the
    mark a run under a standing approval leaves (USED_EVENT or RUN_EVENT, naming this store's path). Read only when the
    store is missing (a fresh data root reads no record and has none)."""
    if _KNOWN.get(path):
        return True
    from agentic_core.api import change_control as CC
    try:
        for f in CC._CCA_STORE.glob("*.json"):
            c = CC._load_change(f.stem)
            if not isinstance(c, dict) or c.get("change_type") not in (STANDING_TYPE,) + FILED_AS:
                continue
            if any(isinstance(e, dict) and e.get("event") in (USED_EVENT, RUN_EVENT) and e.get("store") == path
                   for e in (c.get("audit_trail") or [])):
                _KNOWN[path] = True
                return True
    except Exception:                                   # noqa: BLE001 - not known is read as known: fail closed
        return True
    return False


def _read() -> Dict[str, Any]:
    """The record, read whole. W2111 review 2 - FAILS CLOSED: a record that cannot be read whole refuses everything
    (503), and so does a record that is MISSING after it existed (deleted, or its data root swapped): read as new it
    would reset the uses, the circuits, the failures in a row, the hourly count and the per-target locks, so nothing
    runs and nothing is written until it is restored. Only a store that never existed is new."""
    path = store_path()
    try:
        exists = path.exists()
        d = read_json_strict(path, _new, expect=dict)
    except StoreUnavailable as e:
        raise Refused("store_unreadable", f"the approvals record could not be read whole ({e.problem}); nothing "
                                          f"ran", 503) from None
    if exists or path.exists():
        _KNOWN[str(path)] = True
    elif _traced(str(path)):
        raise Refused("store_missing", "the approvals record is missing after it existed (its uses, circuits and "
                                       "counts would read as none); nothing ran. Restore it from a backup", 503)
    for k, v in _new().items():
        d.setdefault(k, v)
    return d


def _uk_day(t: float) -> str:
    from agentic_core.ops import alerts
    return alerts.uk_day(t)


def _count(d: Dict[str, Any], what: str, t: float) -> None:
    day = d["days"].setdefault(_uk_day(t), {"reserve_used": 0, "refused": 0})
    day[what] = int(day.get(what) or 0) + 1
    for old in sorted(d["days"])[:-DAYS_KEPT]:
        d["days"].pop(old, None)


def _refusal(code: str, reason: str, action_id: Any, approval_id: Any, targets: Any) -> None:
    """Every refusal is recorded with its reason (a record that cannot be written is said in the reason, never hides
    the refusal)."""
    t = _clock()
    try:
        with store_lock(store_path()), _LOCK:
            d = _read()
            d["refusals"].append({"at": _iso(t), "code": code, "reason": str(reason)[:400],
                                  "action_id": str(action_id)[:120] if action_id is not None else None,
                                  "approval_id": str(approval_id)[:80] if approval_id is not None else None,
                                  "targets": [str(x)[:120] for x in targets][:20] if isinstance(targets, list) else []})
            d["refusals"] = d["refusals"][-KEEP_REFUSALS:]
            _count(d, "refused", t)
            atomic_write_json(store_path(), d)
    except Exception:                                   # noqa: BLE001 - the refusal stands whether or not it was kept
        pass


def _refuse(code: str, reason: str, ex: Dict[str, Any], status: int = 409):
    _refusal(code, reason, ex.get("action_id"), ex.get("approval_id"), ex.get("targets"))
    raise Refused(code, reason, status)


# ── filing a standing approval (a person then decides it in Change Control) ────────────────────────────────────────

def _check_targets(targets: Any, exact: bool) -> Any:
    if isinstance(targets, list) and targets and all(isinstance(t, str) and _ID.match(t) for t in targets):
        if len(set(targets)) != len(targets):
            raise Refused("targets", "a target is named twice", 422)
        return targets
    if not exact and isinstance(targets, dict) and set(targets) == {"filter"} and isinstance(targets["filter"], dict) \
            and targets["filter"] and set(targets["filter"]) <= {"kind", "owner"} \
            and all(isinstance(v, str) and v for v in targets["filter"].values()):
        return targets
    raise Refused("targets", "targets are an explicit list of ids" + ("" if exact else
                  " or {\"filter\": {\"kind\" or \"owner\": value}} over the services ATS watches"), 422)


def _check_bounds(bounds: Any) -> Dict[str, Any]:
    if not isinstance(bounds, dict):
        raise Refused("bounds", "bounds are an object: each argument's {min, max}, {one_of} or {equals}", 422)
    for k, b in bounds.items():
        ok = isinstance(b, dict) and (
            (set(b) == {"min", "max"} and all(type(b[x]) in (int, float) for x in b) and b["min"] <= b["max"])
            or (set(b) == {"one_of"} and isinstance(b["one_of"], list) and b["one_of"])
            or set(b) == {"equals"})
        if not ok:
            raise Refused("bounds", f"the bound of {k!r} is not {{min, max}}, {{one_of: [...]}} or {{equals}}", 422)
    return bounds


def payload_for(action_id: str, targets: Any, *, environment: str, expires_at: str, single_use: bool = False,
                bounds: Optional[Dict[str, Any]] = None, args: Optional[Dict[str, Any]] = None,
                now: Optional[float] = None) -> Dict[str, Any]:
    """The payload of a standing approval, checked (Refused when it may not be one). An exact kind takes the args it
    will run with; a bounds kind takes their bounds."""
    a = action(action_id)
    if action_id in DECIDED_ELSEWHERE:
        raise Refused("decided_elsewhere", DECIDED_ELSEWHERE[action_id], 403)
    t = _clock() if now is None else now
    exact = a["bound"] == "exact"
    tl = targets if isinstance(targets, list) else []
    act = _owner_reserved(a, tl)
    if act:
        raise Refused("owner_reserved", OWNER_SENTENCE.format(action=action_id, act=act), 403)
    if a["rollback"].strip().lower() == IRREVERSIBLE:
        raise Refused("irreversible", f"{action_id} cannot be undone, so no standing approval covers it", 403)
    if a["tier"] == "observation":
        raise Refused("tier", f"{action_id} is an observation: it needs no approval", 422)
    if not exact and a["tier"] != "low":
        raise Refused("tier", f"{action_id} is {a['tier']}: a change is filed for each execution, and no standing "
                              f"approval covers it", 403)
    if environment not in ENVIRONMENTS:
        raise Refused("environment", f"the environment is one of {ENVIRONMENTS}", 422)
    exp = _parse(expires_at)
    if exp is None:
        raise Refused("expiry", "expires_at is a UTC instant written YYYY-MM-DDTHH:MM:SSZ", 422)
    most = EXACT_MAX_HOURS * 3600 if exact else MAX_DAYS * 86400
    if not t < exp <= t + most:
        raise Refused("expiry", f"expires_at is in the future and at most "
                                f"{'24 hours' if exact else '30 days'} away", 422)
    p: Dict[str, Any] = {"action_id": action_id, "targets": _check_targets(targets, exact),
                         "environment": environment, "expires_at": expires_at, "filed_at": _iso(t),
                         "bound": a["bound"]}
    if isinstance(p["targets"], dict):
        #  W2111 review 1 - A FILTER NEVER GROWS WITH THE INVENTORY: the services it matches when it is filed are
        #  written into the payload the person decides, and an execution's target must be one of them AND still match
        matched = _filter_matches(p["targets"]["filter"])
        if not matched:
            raise Refused("targets", "the filter matches no service ATS watches now; a standing approval names what "
                                     "it covers", 422)
        p["filter_matched"] = matched
    if exact:
        if bounds:
            raise Refused("bounds", f"{action_id} is an exact kind: it carries no bounds, only its exact arguments",
                          422)
        if not isinstance(args, dict):
            raise Refused("args", "an exact kind's approval names the arguments it will run with", 422)
        try:
            p["execution_digest"] = execution_digest(action_id, targets, args, environment)
        except TypeError as e:
            raise Refused("args", f"the arguments are not JSON ({e})", 422) from None
        p["single_use"] = True
        p["filed_as"] = a["filed_as"]
        #  W2905 (merged round G10; P14.6 ACCEPT 4) - the exact arguments the person approves are in the record they
        #  decide, so the decision view (console_view, escaped) shows them; the digest above is what binds the run
        p["args"] = args
    else:
        p["bounds"] = _check_bounds(bounds or {})
        p["single_use"] = bool(single_use)
    try:
        canonical(p)
    except TypeError as e:
        raise Refused("payload", f"the payload is not JSON ({e})", 422) from None
    return p


def description_of(payload: Dict[str, Any]) -> str:
    return f"{PAYLOAD_HEAD}\n{canonical(payload)}\n{DIGEST_HEAD} {digest(payload)}"


def payload_of(record: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], str]:
    """The payload a record's description holds, and why not when it holds none (or its digest is not its own)."""
    lines = str((record or {}).get("description") or "").split("\n")
    if len(lines) != 3 or lines[0] != PAYLOAD_HEAD or not lines[2].startswith(DIGEST_HEAD + " "):
        return None, "the record holds no standing-approval payload"
    try:
        p = json.loads(lines[1])
        c = canonical(p)
    except (ValueError, TypeError):
        return None, "the record's payload is not canonical JSON"
    if c != lines[1]:
        return None, "the record's payload is not in its canonical form"
    stated = lines[2][len(DIGEST_HEAD) + 1:]
    if not isinstance(p, dict) or stated != digest(p):
        return None, "the record's payload is not the payload its digest was taken of"
    return p, "read"


async def file_approval(payload: Dict[str, Any], principal: Optional[str], *, rationale: str = "") -> Dict[str, Any]:
    """File a standing approval with Change Control. It is a REQUEST: nothing runs on it until a person decides it
    there. A loop principal (or a request it is acting in) never files one, and nothing here decides it."""
    from agentic_core.api import change_control as CC
    from agentic_core.auth import loop_principals
    if loop_principals.acting() is not None:
        raise Refused("loop_principal", loop_principals.LOOP_REFUSAL, 403)
    from agentic_core.auth import entity_service as _es111
    if _es111.acting() is not None:                     # G111 - nor a job running as a service identity
        raise Refused("service_identity", _es111.DECIDE_REFUSAL, 403)
    a = action(payload.get("action_id"))
    from agentic_core.auth import owner_ids as _oi180
    from agentic_core.migration import execute as _mx180
    why180 = _mx180.cannot_be_agreed(a["action_id"], payload.get("targets"),
                                   _oi180.account_id_of({"username": principal}) if principal else None)
    if why180:                                          # review 1 of G180 - nobody could ever agree to it: said first
        raise Refused("nobody_to_confirm", f"not filed: {why180}. Nothing was changed.", 409)
    change_type = a["filed_as"] if a["bound"] == "exact" else STANDING_TYPE
    req = CC.SubmitChangeRequest(
        title=f"Standing approval: {a['action_id']}"[:200], change_type=change_type,
        description=description_of(payload),
        rationale=rationale or "W2111: a person's approval of exactly these values; nothing wider",
        affected_systems=["ops.approvals"], rollback_plan=a["rollback"], submitted_by="ops.approvals")
    out = await CC.submit_change(req, principal=principal)
    return {"cca_id": out.get("cca_id"), "status": out.get("status"), "change_type": change_type,
            "payload_sha256": digest(payload),
            "said": "filed: it is a request until a person approves it in Change Control"}


# ── whose decision it was ──────────────────────────────────────────────────────────────────────────────────────────

MACHINE_NAMES = ("biobus", "cca", "cca_ai", "cca_ai_model_marker", "system", "single-user-mode", "ops.approvals")


def _a_person(name: Any) -> Optional[Dict[str, Any]]:
    """The administrator account a checked name is, or None (a loop principal, a machine, or no account)."""
    if not isinstance(name, str) or not name or name in MACHINE_NAMES:
        return None
    from agentic_core.auth import core, loop_principals
    try:
        acct = core._get_user(name)
    except Exception:                                   # noqa: BLE001 - an account that cannot be read is nobody
        return None
    if not isinstance(acct, dict) or loop_principals.is_loop_principal(acct) or acct.get("role") != "admin":
        return None
    return acct


def _signin_on() -> bool:
    from agentic_core.auth.core import auth_enabled
    return bool(auth_enabled())


def _console_decision(c: Dict[str, Any]) -> Dict[str, Any]:
    """W2111 item 10 - the Owner's console decision, accepted only while sign-in is off and only as it was recorded."""
    if _signin_on():
        raise Refused("not_a_person", f"change {c.get('cca_id')} was decided at the console; with sign-in on only a "
                                      f"verified person's decision on Change Control's page counts")
    ev = [e for e in (c.get("audit_trail") or []) if isinstance(e, dict) and e.get("event") == "approved"]
    last = ev[-1] if ev else {}
    p, _why = payload_of(c)
    if not (c.get("decision") == "approved" and last.get("via") == CONSOLE_SOURCE
            and last.get("decided_by") == CONSOLE_SOURCE and last.get("by") == CONSOLE
            and last.get("by_verified") is False and p is not None and last.get("typed_digest") == digest(p)):
        raise Refused("not_a_person", f"change {c.get('cca_id')}'s console decision is not recorded as the console "
                                      f"records one (the payload's digest typed back)")
    return {"name": CONSOLE, "user_id": CONSOLE_APPROVER_ID}


def persons_decision(c: Dict[str, Any]) -> Dict[str, Any]:
    """The person who approved a record (their name and account id), or Refused: only an administrator's explicit,
    verified decision counts (W3000: no machine approves); with sign-in off, the Owner's console decision (item 10)."""
    from agentic_core.api import change_control as CC
    if c.get("status") != "approved":
        raise Refused("not_approved", f"change {c.get('cca_id')} is not approved (status {c.get('status')})")
    src = CC.approval_source(c)
    if src == CONSOLE_SOURCE:
        return _console_decision(c)
    if src == REPRESENTATIVE_SOURCE:
        return _representative_decision(c)
    if src != "admin_override" or c.get("decision") != "approved":
        raise Refused("not_a_person", f"change {c.get('cca_id')} was approved by {src} (decision "
                                      f"{c.get('decision')}), not by a person's explicit decision; only a person "
                                      f"approves")
    ev = [e for e in (c.get("audit_trail") or []) if isinstance(e, dict) and e.get("event") == "approved"]
    last = ev[-1] if ev else {}
    acct = _a_person(last.get("by"))
    if not (last.get("via") == "admin_override" and last.get("decided_by") == "admin_override"
            and last.get("by_verified") is True and acct is not None):
        raise Refused("not_a_person", f"change {c.get('cca_id')}'s approval was not decided by a verified person's "
                                      f"account (a loop principal, a machine or an unchecked name never decides)")
    return {"name": last["by"], "user_id": _account_key(acct, last["by"])}


REPRESENTATIVE_SOURCE = "mandate_representative"


def _representative_decision(c: Dict[str, Any]) -> Dict[str, Any]:
    """G87 (FU-2640) - a mandate's representative's own decision (api/change_control.representative_decision), accepted
    only for a MEDIUM migration kind filed as migration_step, or (G164, the Owner's "Both must agree") the customer's half
    of an execute.AGREED_KINDS act filed as migration_consequential (_ratified_by_a_person then asks the Board's), whose
    one target is that mandate, decided at a signed-in
    session by the account that is the mandate's CURRENT representative now (read again here), that account a person's
    (no loop principal, no machine name, not revoked). Anything else is not a person's decision here."""
    from agentic_core.api import change_control as CC
    from agentic_core.auth import loop_principals, owner_ids
    from agentic_core.migration import mandate as M
    cid = c.get("cca_id")
    p, _why = payload_of(c)
    ev = [e for e in (c.get("audit_trail") or []) if isinstance(e, dict) and e.get("event") == "approved"]
    last = ev[-1] if ev else {}
    if not (_signin_on() and c.get("decision") == "approved" and p is not None
            and c.get("change_type") == p.get("filed_as")
            and CC.representative_decides(p.get("action_id"), p.get("filed_as")) == CC.effective_tier(c)
            and isinstance(p.get("targets"), list)
            and len(p["targets"]) == 1 and last.get("via") == REPRESENTATIVE_SOURCE
            and last.get("decided_by") == REPRESENTATIVE_SOURCE and last.get("by_verified") is True
            and last.get("mandate_id") == p["targets"][0] and last.get("typed_digest") == digest(p)
            and isinstance(last.get("user_id"), str) and last.get("by") not in MACHINE_NAMES):
        raise Refused("not_a_person", f"change {cid} is not recorded as a representative's own decision of a MEDIUM "
                                      f"migration step, or of the customer's half of an act both must agree, of their "
                                      f"mandate, at a signed-in session")
    try:
        rec = M.current(p["targets"][0])
    except Exception:                                   # noqa: BLE001 - a mandate that cannot be read has no one
        rec = None
    rep = ((rec or {}).get("versions") or [{}])[-1].get("representative") or {}
    acct = owner_ids.account_by_id(last["user_id"])
    if not (rec is not None and M.lapsed(rec) is None and rep.get("account_id") == last["user_id"]
            and isinstance(acct, dict)
            and not loop_principals.is_loop_principal(acct) and not acct.get("revoked_at")):
        raise Refused("not_a_person", f"change {cid} was decided by an account that is not the mandate's current "
                                      f"representative in standing")
    return {"name": last["by"], "user_id": last["user_id"]}


def _ratified_by_a_person(c: Dict[str, Any]) -> Dict[str, Any]:
    from agentic_core.api import change_control as CC
    r = c.get("board_ratification") if isinstance(c.get("board_ratification"), dict) else {}
    if r.get("approval_decision_source") == CONSOLE_SOURCE or r.get("by") == CONSOLE:
        #  W2111 item 10 - the Board's ratification as the Owner directs it, a second console act, sign-in off only
        if not (not _signin_on() and r.get("decision") == "ratified" and r.get("by") == CONSOLE
                and r.get("via") == CONSOLE_SOURCE and r.get("approval_decision_source") == CONSOLE_SOURCE
                and r.get("body_sha256") == CC.body_digest(c)):
            raise Refused("not_ratified", f"change {c.get('cca_id')} is HIGH: its console ratification is not "
                                          f"recorded as the console records one, for this body, with sign-in off")
        return {"name": CONSOLE, "user_id": CONSOLE_BOARD_ID}
    acct = _a_person(r.get("by"))
    if not (r.get("decision") == "ratified" and r.get("by_verified") is True and acct is not None
            and r.get("approval_decision_source") in ("admin_override", REPRESENTATIVE_SOURCE)
            and r.get("approval_decision_source") == CC.approval_source(c)
            and r.get("body_sha256") == CC.body_digest(c)):
        raise Refused("not_ratified", f"change {c.get('cca_id')} is HIGH: the Board's ratification of a person's "
                                      f"approval, by a person, of this body, is needed and is not recorded")
    return {"name": r["by"], "user_id": _account_key(acct, r["by"])}


def _account_key(acct: Any, name: Any) -> Optional[str]:
    """The id an account is known by (auth/owner_ids.key_of: its user_id, or its name-keyed id when it carries none)."""
    from agentic_core.auth import owner_ids
    return owner_ids.key_of(acct, name)


def _executor_keys(who: Any) -> set:
    """Every account id an executor can be (W3101: decided by account id, never by a name compared by hand): the id it
    carries, and the id the users store holds now for the account name it carries. A name with no account is none."""
    from agentic_core.auth import owner_ids
    keys = set()
    if isinstance(who, dict):
        keys.add(owner_ids.account_id_of(who))
        if isinstance(who.get("sub"), str):
            keys.add(owner_ids.account_id_of({"username": who.get("sub")}))
        if isinstance(who.get("username"), str):
            keys.add(owner_ids.account_id_of({"username": who.get("username")}))
    elif isinstance(who, str):
        keys.add(owner_ids.account_id_of({"username": who}))
    keys.discard(None)
    return keys


def _same(who: Any, person: Dict[str, Any]) -> bool:
    """Whether the executor is this person's account (by account id; W2111 review 1: an executor carrying another id
    but the person's account name is the person too)."""
    pid = person.get("user_id")
    return bool(pid) and pid in _executor_keys(who)


# ── the checks ─────────────────────────────────────────────────────────────────────────────────────────────────────

def _in_bounds(v: Any, b: Dict[str, Any]) -> bool:
    if "equals" in b:
        return canonical(v) == canonical(b["equals"])
    if "one_of" in b:
        return any(canonical(v) == canonical(x) for x in b["one_of"])
    return type(v) in (int, float) and b["min"] <= v <= b["max"]


def _filter_matches(f: Dict[str, Any]) -> List[str]:
    from agentic_core.ops import inventory
    rows = inventory.services().get("services", [])
    return sorted(r["id"] for r in rows if all(r.get(k) == v for k, v in f.items()))


def _targets_covered(p: Dict[str, Any], targets: List[str]) -> bool:
    if isinstance(p.get("targets"), list):
        return set(targets) <= set(p["targets"])
    snap = p.get("filter_matched")
    if not (isinstance(snap, list) and snap):               # a filter with no snapshot covers nothing
        return False
    try:
        now = set(_filter_matches(p["targets"]["filter"]))
    except Exception:                                   # noqa: BLE001 - an inventory that cannot be read covers nothing
        return False
    return all(t in snap and t in now for t in targets)


def authorise(ex: Dict[str, Any]) -> Dict[str, Any]:
    """Every check of an execution against its approval, or Refused (recorded). Marks nothing. The instant is this
    machine's own clock (_clock), never the caller's (W2111 review 1: a caller's instant could run an expired approval
    or step outside the hourly cap)."""
    from agentic_core.api import change_control as CC
    t = _clock()
    a = action(ex.get("action_id"))
    if a["action_id"] in DECIDED_ELSEWHERE:
        _refuse("decided_elsewhere", DECIDED_ELSEWHERE[a["action_id"]], ex, 403)
    cid = ex.get("approval_id")
    c = CC._load_change(cid) if isinstance(cid, str) and CC._valid_cca_id(cid) else None
    if not isinstance(c, dict):
        _refuse("no_approval", f"no Change Control record {str(cid)[:80]!r} exists", ex)
    exact = a["bound"] == "exact"
    want_type = a["filed_as"] if exact else STANDING_TYPE
    if c.get("change_type") != want_type:
        _refuse("wrong_type", f"change {cid} is {c.get('change_type')}; {a['action_id']}'s approval is filed as "
                              f"{want_type}" + (" (a LOW record is never an exact kind's approval)" if exact else ""), ex)
    want_tier = _tier_map()[want_type]
    if CC.effective_tier(c) != want_tier:
        _refuse("wrong_tier", f"change {cid} is {CC.effective_tier(c)}, not {want_tier}", ex)
    try:
        approver = persons_decision(c)
        ratifier = _ratified_by_a_person(c) if want_tier == "HIGH" else None
        if ratifier is not None and ratifier.get("user_id") == approver.get("user_id"):
            raise Refused("not_ratified", f"change {cid} was ratified by the person who approved it; the Board "
                                          f"ratifies another person's approval")
    except Refused as r:
        _refuse(r.code, r.reason, ex)
    from agentic_core.migration import execute as _mx180
    if a["action_id"] in _mx180.FILED_APART and _signin_on() and (
            not c.get("owner_account_id") or c["owner_account_id"] == (ratifier or {}).get("user_id")
            or (c["owner_account_id"] == approver.get("user_id")
                and not _mx180.representative_may_ask((ex.get("targets") or [None])[0], approver.get("user_id")))):
        #  G180 (FU-3497): read again at the act; a record that does not say who filed it holds nothing. Review 1: the
        #  representative's own filing holds only where one person alone could confirm for the Board, and is not they
        _refuse("filer_decided", f"change {cid} was decided by the person who filed it, or does not say who did; "
                                 f"{_mx180.FILED_APART_SAID}", ex, 403)
    b = CC.body_binding(c)
    if b["same_body"] is not True:
        _refuse("body_changed", f"change {cid}'s body is not the body the person decided ({b['basis']})", ex)
    p, why = payload_of(c)
    if p is None:
        _refuse("payload", f"change {cid}: {why}", ex)
    if p.get("action_id") != a["action_id"] or p.get("bound") != a["bound"]:
        _refuse("other_action", f"change {cid} approves {p.get('action_id')}, not {a['action_id']}", ex)
    env, env_basis = machine_environment()
    if p.get("environment") != env:
        _refuse("environment", f"change {cid} approves the {p.get('environment')} machine; this is the {env} "
                               f"machine ({env_basis})", ex)
    exp, filed = _parse(p.get("expires_at")), _record_instant(c.get("submitted_at"))
    most = EXACT_MAX_HOURS * 3600 if exact else MAX_DAYS * 86400
    if exp is None or filed is None or exp > filed + most:
        _refuse("expiry", f"change {cid}'s expiry is not a UTC instant within "
                          f"{'24 hours' if exact else '30 days'} of its filing", ex)
    if t >= exp:
        _refuse("expired", f"change {cid} expired at {p.get('expires_at')}", ex)
    targets, args = ex.get("targets"), ex.get("args")
    if not (isinstance(targets, list) and targets and all(isinstance(x, str) for x in targets)
            and isinstance(args, dict)):
        _refuse("execution", "an execution names its targets (a list of ids) and its args (an object)", ex)
    try:
        mine = execution_digest(a["action_id"], targets, args, env)
    except TypeError as e:
        _refuse("execution", f"the execution is not JSON ({e})", ex)
    if ex.get("digest") != mine:
        _refuse("digest", "the execution's digest is not the digest of its own action, targets, arguments and "
                          "environment", ex)
    act = _owner_reserved(a, targets)
    if act:
        _refuse("owner_reserved", OWNER_SENTENCE.format(action=a["action_id"], act=act), ex, 403)
    if exact:
        if "bounds" in p or p.get("execution_digest") != mine:
            _refuse("not_exact", f"change {cid} approves one exact execution; this one differs from it", ex)
        if p.get("single_use") is not True:
            _refuse("not_exact", f"change {cid} is an exact kind's approval and is not single-use", ex)
    else:
        if not _targets_covered(p, targets):
            _refuse("targets", f"a target is outside change {cid}'s targets", ex)
        bounds = p.get("bounds") if isinstance(p.get("bounds"), dict) else {}
        for k, v in args.items():
            if k not in bounds or not _in_bounds(v, bounds[k]):
                _refuse("bounds", f"the argument {k!r} is outside change {cid}'s bounds", ex)
    who = ex.get("executor")
    if who is None or _same(who, approver) or (ratifier is not None and _same(who, ratifier)):
        _refuse("executor_is_approver", f"the executor is the person who approved change {cid} (or names no one); "
                                        f"the executor is never the approver", ex, 403)
    return {"record": c, "payload": p, "approver": approver, "ratifier": ratifier, "digest": mine,
            "environment": env}


def claim_exact(ex: Dict[str, Any]) -> Dict[str, Any]:
    """W2905 (MCP-A05) - an EXACT kind's approval checked (authorise: a person's decision, the exact digest, the
    environment, the expiry, the executor) and its single use taken (under this record's lock and on the change itself),
    for a caller that runs the act itself. Runs nothing. Refused raises (recorded)."""
    try:
        a = action(ex.get("action_id"))
    except Refused as r:
        _refuse(r.code, r.reason, ex, r.status)
    if a["bound"] != "exact":
        _refuse("not_exact", f"{a['action_id']} is not an exact kind; claim_exact takes only an exact kind's approval",
                ex, 422)
    ok = authorise(ex)
    t = _clock()
    aid = ex.get("approval_id")
    try:
        with store_lock(store_path()), _LOCK:
            d = _read()
            if aid in d["uses"]:
                raise Refused("used", f"change {aid} is single-use and was used at {d['uses'][aid].get('at')}")
            _mark_used_on_record(aid, t)
            d["uses"][aid] = {"at": _iso(t), "digest": ex.get("digest"), "executor": _who(ex.get("executor"))}
            atomic_write_json(store_path(), d)
    except Refused as r:
        _refuse(r.code, r.reason, ex, r.status)
    return ok


def end_unused(aid: str) -> None:
    """G194 (FU-3581) - an approval whose own person took their yes back can carry out nothing from now on: its single use is
    taken here, under the lock every act takes it under, and nothing is run. Who took it back is on the change's own record,
    and not here: no erasure reaches a name in this store (review 2). So the act or the taking back
    comes first, never both, and an older copy of the change that still says approved holds nothing. Refused once it is used."""
    with store_lock(store_path()), _LOCK:
        d = _read()
        was = d["uses"].get(aid)
        if was and not was.get("taken_back"):
            raise Refused("used", f"change {aid} was carried out at {was.get('at')}")
        d["uses"][aid] = {"at": _iso(_clock()), "digest": None, "executor": None, "taken_back": True}
        atomic_write_json(store_path(), d)


def refuse_used(ex: Dict[str, Any]) -> None:
    """G180 (W3530) - Refused where this approval's single use is taken already, in this module's record or on the change
    itself; reads only. For an act that writes FIRST, its own record naming the approval, and takes the use straight after
    (claim_exact): cut off or refused by a full disk before the write, the agreement is not used up."""
    from agentic_core.api import change_control as CC
    aid = ex.get("approval_id")
    trail = (CC._load_change(str(aid)) or {}).get("audit_trail") or []
    if aid in _read()["uses"] or any(isinstance(e, dict) and e.get("event") == USED_EVENT for e in trail):
        _refuse("used", f"change {aid} is single-use and was used", ex, 403)


def expiry_of(cca_id: Any) -> Optional[float]:
    """The instant an approval's payload expires (this record's own words), or None when it holds none."""
    from agentic_core.api import change_control as CC
    c = CC._load_change(cca_id) if isinstance(cca_id, str) and CC._valid_cca_id(cca_id) else None
    p, _why = payload_of(c or {})
    return _parse((p or {}).get("expires_at"))


# ── the Owner at the console (W2111 item 10) ───────────────────────────────────────────────────────────────────────

def escaped(text: Any) -> str:
    """Every character outside printable ASCII (a non-ASCII letter, an invisible format character, a look-alike, a
    control character) written as \\uXXXX (\\UXXXXXXXX past the BMP), so a person deciding sees exactly which code
    points are there."""
    out = []
    for ch in str(text):
        o = ord(ch)
        if 0x20 <= o < 0x7F and ch != "\\":
            out.append(ch)
        elif ch == "\\":
            out.append("\\\\")
        else:
            out.append(f"\\u{o:04x}" if o <= 0xFFFF else f"\\U{o:08x}")
    return "".join(out)


def console_refusal(env: Optional[Dict[str, str]] = None, isatty: Any = None, ttyname: Any = None) -> Optional[str]:
    """Why the console may not decide here, or None."""
    from agentic_core.auth import loop_principals
    from agentic_core.mcp import grants
    from agentic_core.sandbox import contain
    if _signin_on():
        return ("refused: sign-in is on, so a person decides on Change Control's decision page (or from the inbox), "
                "never at the console")
    if contain.contained(env):
        return "refused: a contained process never decides an approval"
    if loop_principals.acting() is not None:
        return "refused: a loop principal never decides an approval"
    from agentic_core.auth import entity_service as _es111
    if _es111.acting() is not None:                     # G111
        return "refused: a service identity never decides an approval"
    why = grants.terminal_refusal(env, isatty, ttyname)
    return why.replace("a grant is never made", "an approval is never decided").replace(
        "a grant is made", "an approval is decided") if why else None


def _console_record(cca_id: Any) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    from agentic_core.api import change_control as CC
    c = CC._load_change(cca_id) if isinstance(cca_id, str) and CC._valid_cca_id(cca_id) else None
    if not isinstance(c, dict):
        raise Refused("no_approval", f"no Change Control record {str(cca_id)[:80]!r} exists", 404)
    p, why = payload_of(c)
    if p is None:
        raise Refused("payload", f"change {cca_id}: {why}; the console decides only a record this module filed", 422)
    a = action(p.get("action_id"))
    if a["action_id"] in DECIDED_ELSEWHERE:
        raise Refused("decided_elsewhere", DECIDED_ELSEWHERE[a["action_id"]], 403)
    want = a["filed_as"] if a["bound"] == "exact" else STANDING_TYPE
    if c.get("change_type") != want or CC.effective_tier(c) != _tier_map()[want]:
        raise Refused("wrong_tier", f"change {cca_id} is {c.get('change_type')} at {CC.effective_tier(c)}; the console "
                                    f"decides {a['action_id']} only as {want} at {_tier_map()[want]}", 409)
    return c, p


def console_view(cca_id: str) -> str:
    """What the console shows before a decision: the record, its payload escaped, and the digest to type back."""
    c, p = _console_record(cca_id)
    return (f"Change {cca_id} ({c.get('change_type')}, {c.get('status')}): {escaped(c.get('title'))}\n"
            f"Payload (characters outside printable ASCII escaped):\n{escaped(canonical(p))}\n"
            f"Payload sha256: {digest(p)}")


def console_decide(cca_id: str, decision: str, typed: str, *, env: Optional[Dict[str, str]] = None,
                   isatty: Any = None, ttyname: Any = None) -> Dict[str, Any]:
    """The Owner's console decision (approve | reject) on a record this module filed, sign-in off only. Refused
    raises; nothing is written then."""
    from agentic_core.api import change_control as CC
    why = console_refusal(env, isatty, ttyname)
    if why:
        raise Refused("console", why, 403)
    if decision not in ("approve", "reject"):
        raise Refused("console", "the decision is approve or reject", 422)
    c, p = _console_record(cca_id)
    if typed != digest(p):
        raise Refused("console", "the payload's digest was not typed back; nothing was decided", 409)
    now = _iso(_clock())
    word = "approved" if decision == "approve" else "rejected"

    def mutate(fresh: Dict[str, Any]) -> None:
        if fresh.get("status") not in ("submitted", "under_review"):
            raise Refused("console", f"change {cca_id} is {fresh.get('status')}: only an undecided record is decided",
                          409)
        if CC.body_digest(fresh) != CC.body_digest(c):
            raise Refused("console", f"change {cca_id}'s body changed while it was shown; nothing was decided", 409)
        fresh["status"] = word
        fresh["decision"] = word
        fresh["decision_source"] = CONSOLE_SOURCE
        fresh["reviewed_at"] = now
        fresh["review_result"] = f"{CONSOLE}: {word}. {CONSOLE_SAID}."
        CC.stamp_decision_digest(fresh)
        fresh.setdefault("audit_trail", []).append(
            {"event": word, "ts": now, "by": CONSOLE, "by_verified": False, "via": CONSOLE_SOURCE,
             "decided_by": CONSOLE_SOURCE, "said": CONSOLE_SAID, "typed_digest": typed})
    try:
        out = CC._update_change(cca_id, mutate)
    except Refused:
        raise
    except Exception as e:                              # noqa: BLE001 - a record busy or unreadable decides nothing
        raise Refused("console", f"change {cca_id} could not be decided ({e.__class__.__name__}); nothing was "
                                 f"decided", 503) from None
    CC._log_decision_on(cca_id, {"type": f"cca.change_{word}", **CC._decision_fields(out),
                                 "decision_source": CONSOLE_SOURCE, "decided_by": CONSOLE_SOURCE,
                                 "via": CONSOLE_SOURCE, "by": CONSOLE, "by_verified": False, "decision": word})
    return {"cca_id": cca_id, "decision": word, "by": CONSOLE, "said": CONSOLE_SAID,
            "awaiting_board_ratification": CC.awaiting_board_ratification(out)}


def console_ratify(cca_id: str, typed: str, *, env: Optional[Dict[str, str]] = None, isatty: Any = None,
                   ttyname: Any = None) -> Dict[str, Any]:
    """A HIGH record the console approved: the Board's ratification as the Owner directs it, a second console act."""
    from agentic_core.api import change_control as CC
    why = console_refusal(env, isatty, ttyname)
    if why:
        raise Refused("console", why, 403)
    c, p = _console_record(cca_id)
    if CC.effective_tier(c) != "HIGH" or CC.approval_source(c) != CONSOLE_SOURCE or c.get("status") != "approved":
        raise Refused("console", f"change {cca_id} is not a HIGH record the console approved", 409)
    if typed != CC.body_digest(c):
        raise Refused("console", "the body's digest was not typed back; nothing was ratified", 409)
    now = _iso(_clock())

    def mutate(fresh: Dict[str, Any]) -> None:
        if fresh.get("status") != "approved" or isinstance(fresh.get("board_ratification"), dict):
            raise Refused("console", f"change {cca_id} is not awaiting a ratification", 409)
        CC.refuse_changed_body(fresh, "ratified")
        fresh["board_ratification"] = {"decision": "ratified", "at": now, "by": CONSOLE, "by_verified": False,
                                       "via": CONSOLE_SOURCE, "on_owner_direction": True, "said": CONSOLE_SAID,
                                       "approval_decision_source": CONSOLE_SOURCE,
                                       "body_sha256": CC.body_digest(fresh)}
        fresh.setdefault("audit_trail", []).append({"event": "board_ratified", "ts": now, "by": CONSOLE,
                                                    "by_verified": False, "via": CONSOLE_SOURCE,
                                                    "on_owner_direction": True, "said": CONSOLE_SAID})
    try:
        out = CC._update_change(cca_id, mutate)
    except Refused:
        raise
    except Exception as e:                              # noqa: BLE001
        raise Refused("console", f"change {cca_id} could not be ratified ({e.__class__.__name__})", 503) from None
    CC._log_decision_on(cca_id, {"type": "board.change_ratified", **CC._decision_fields(out),
                                 "approval_decision_source": CONSOLE_SOURCE, "by": CONSOLE, "by_verified": False,
                                 "on_owner_direction": True, "decision": "ratified"})
    return {"cca_id": cca_id, "decision": "ratified", "by": CONSOLE, "said": CONSOLE_SAID}


# ── caps ───────────────────────────────────────────────────────────────────────────────────────────────────────────

def hourly_cap() -> Tuple[int, str]:
    raw = (os.environ.get(CAP_SETTING) or "").strip()
    if raw.isdigit() and 1 <= int(raw) <= CAP_MOST:
        return int(raw), f"the server's setting {CAP_SETTING}"
    return CAP_DEFAULT, f"the recommended {CAP_DEFAULT} (the setting {CAP_SETTING} is not set to 1-{CAP_MOST})"


def circuit_id(action_id: str, target: str) -> str:
    return "c-" + hashlib.sha256(f"{action_id}|{target}".encode("utf-8")).hexdigest()[:16]


_OPEN: Dict[str, Dict[str, Any]] = {}                 # the circuits open in this process (the record holds them too)


def _holder_alive(h: Any) -> bool:
    from agentic_core.organism import jobs
    try:
        return isinstance(h, dict) and (h.get("host") != jobs.this_holder().get("host") or jobs._alive(h))
    except Exception:                                   # noqa: BLE001 - a holder that cannot be read still holds
        return True


def _claim(ex: Dict[str, Any], a: Dict[str, Any], single_use: bool, t: float) -> None:
    """Under one lock: the circuits, the per-target lock, the hourly cap and the single use, checked and taken."""
    from agentic_core.organism import jobs
    with store_lock(store_path()), _LOCK:
        d = _read()
        for tg in ex["targets"]:
            cid = circuit_id(a["action_id"], tg)
            if cid in _OPEN or (d["circuits"].get(cid) or {}).get("state") == "open":
                raise Refused("circuit_open", f"the circuit for {a['action_id']} on {tg} is open ({cid}): it failed "
                                              f"{FAILS_TO_OPEN} times in a row; an administrator closes it")
            h = d["running"].get(tg)
            if h is not None and _holder_alive(h.get("holder")):
                raise Refused("target_busy", f"another execution on {tg} is running ({h.get('action_id')} since "
                                             f"{h.get('at')}); one at a time")
        cap, cap_basis = hourly_cap()
        recent = [r for r in d["runs"] if (_record_instant(r.get("at")) or 0) > t - 3600]
        if len(recent) >= cap:
            raise Refused("hourly_cap", f"{len(recent)} executions ran in the last hour, the platform's cap of {cap} "
                                        f"({cap_basis})")
        aid = ex.get("approval_id")
        if single_use:
            if aid in d["uses"]:
                raise Refused("used", f"change {aid} is single-use and was used at {d['uses'][aid].get('at')}")
            _mark_used_on_record(aid, t)
            d["uses"][aid] = {"at": _iso(t), "digest": ex.get("digest"), "executor": _who(ex.get("executor"))}
        elif isinstance(aid, str) and aid:
            _mark_run_on_record(aid, t)                 # W2111 review 2 - the store's existence, traced
        for tg in ex["targets"]:
            d["running"][tg] = {"action_id": a["action_id"], "at": _iso(t), "holder": jobs.this_holder()}
        d["runs"] = [r for r in d["runs"] if (_record_instant(r.get("at")) or 0) > t - KEEP_RUN_SECONDS]
        d["runs"].append({"at": _iso(t), "action_id": a["action_id"], "targets": ex["targets"], "approval_id": aid})
        atomic_write_json(store_path(), d)


USED_EVENT = "standing_approval_used"


def _mark_used_on_record(aid: str, t: float) -> None:
    """W2111 review 1 - A SINGLE USE IS ALSO MARKED ON THE CHANGE ITSELF, compare-and-set under the record's own lock:
    this module's record read as new (deleted, or a fresh data root) never makes a used approval unused. The audit trail
    is not the decided body (W1763), so the mark changes no digest."""
    from agentic_core.api import change_control as CC

    def mark(c: Dict[str, Any]) -> None:
        trail = c.setdefault("audit_trail", [])
        if any(isinstance(e, dict) and e.get("event") == USED_EVENT for e in trail):
            raise Refused("used", f"change {aid} is single-use and its record says it was used")
        trail.append({"event": USED_EVENT, "ts": _iso(t), "by": "ops.approvals", "by_verified": False,
                      "store": str(store_path())})
    try:
        CC._update_change(aid, mark)
    except Refused:
        raise
    except Exception as e:                              # noqa: BLE001 - a use that cannot be marked does not run
        raise Refused("use_not_marked", f"change {aid}'s single use could not be marked on its record "
                              f"({e.__class__.__name__}); nothing ran") from None


def _mark_run_on_record(aid: str, t: float) -> None:
    """W2111 review 2 - a standing approval's FIRST run under this store is marked on its record (once: the trail does
    not grow per run), so a store deleted later is known to have existed (_read) even after a restart."""
    from agentic_core.api import change_control as CC
    where = str(store_path())
    seen = CC._load_change(aid)
    if isinstance(seen, dict) and any(isinstance(e, dict) and e.get("event") in (USED_EVENT, RUN_EVENT)
                                      and e.get("store") == where for e in (seen.get("audit_trail") or [])):
        return                                          # traced already: no write per run

    def mark(c: Dict[str, Any]) -> None:
        trail = c.setdefault("audit_trail", [])
        if not any(isinstance(e, dict) and e.get("event") in (USED_EVENT, RUN_EVENT) and e.get("store") == where
                   for e in trail):
            trail.append({"event": RUN_EVENT, "ts": _iso(t), "by": "ops.approvals", "by_verified": False,
                          "store": where})
    try:
        CC._update_change(aid, mark)
    except Exception as e:                              # noqa: BLE001 - a run whose trace cannot be written does not run
        raise Refused("use_not_marked", f"change {aid}'s run could not be marked on its record "
                              f"({e.__class__.__name__}); nothing ran") from None


def _who(x: Any) -> Optional[str]:
    if isinstance(x, dict):
        return str(x.get("username") or x.get("user_id") or "")[:80] or None
    return str(x)[:80] if x is not None else None


def _finish(a: Dict[str, Any], targets: List[str], ok: bool, lane: Optional[str], t: float) -> List[str]:
    """The run's end written: the per-target lock let go, failures counted, a circuit opened at the second failure
    in a row. Returns the circuits opened now."""
    opened: List[str] = []
    with store_lock(store_path()), _LOCK:
        d = _read()
        for tg in targets:
            d["running"].pop(tg, None)
            cid = circuit_id(a["action_id"], tg)
            if ok:
                d["failures"].pop(cid, None)
                continue
            n = int(d["failures"].get(cid) or 0) + 1
            d["failures"][cid] = n
            if n >= FAILS_TO_OPEN and (d["circuits"].get(cid) or {}).get("state") != "open":
                d["circuits"][cid] = {"state": "open", "action_id": a["action_id"], "target": tg, "opened_at": _iso(t),
                                      "failures": n, "closed_by": None, "closed_at": None}
                _OPEN[cid] = d["circuits"][cid]
                opened.append(cid)
        if lane == "reserve":
            _count(d, "reserve_used", t)
        atomic_write_json(store_path(), d)
    for cid in opened:
        try:
            from agentic_core.ops import alerts
            alerts.raise_event(REMEDIATION_EVENT, cid)
        except Exception:                               # noqa: BLE001 - the circuit is open whether or not it was told
            pass
    return opened


def close_circuit(cid: str, by: str) -> Dict[str, Any]:
    """An administrator closes an open circuit (the route is the administrator's); the failures start again at 0."""
    with store_lock(store_path()), _LOCK:
        d = _read()
        c = d["circuits"].get(cid)
        if not isinstance(c, dict):
            raise Refused("no_circuit", f"no circuit {str(cid)[:40]!r}", 404)
        if c.get("state") != "open":
            raise Refused("not_open", f"circuit {cid} is not open", 409)
        c.update(state="closed", closed_by=str(by)[:80], closed_at=_iso(_clock()))
        d["failures"].pop(cid, None)
        _OPEN.pop(cid, None)
        atomic_write_json(store_path(), d)
    return {"closed": cid, "circuit": c}


# ── running ────────────────────────────────────────────────────────────────────────────────────────────────────────

async def propose(ex: Dict[str, Any], why: str) -> Dict[str, Any]:
    """A change filed with Change Control for this execution: PROPOSE or ACT_LOW; nothing applied here."""
    from agentic_core.api import change_control as CC
    from agentic_core.ops import mode
    a = action(ex.get("action_id"))
    try:
        mode.require("PROPOSE")
    except mode.Suspended as s:
        _refuse("mode", f"{a['action_id']} would be proposed, and proposing needs PROPOSE: {s}", ex)
    args = ex.get("args") if isinstance(ex.get("args"), dict) else {}
    cc = None
    if a["action_id"] == "lever.set":
        cc = CC.ConfigChangeSpec(section=args.get("section"), key=args.get("key"), value=args.get("value"))
    ctype = a["filed_as"] or {"low": "config_minor", "medium": "config_major"}.get(a["tier"], "security_change")
    req = CC.SubmitChangeRequest(
        title=f"ATS proposes {a['action_id']} on {', '.join(ex.get('targets') or [])}"[:200], change_type=ctype,
        description=(f"W2111: ATS proposes one execution of {a['action_id']} ({a['what']}) on "
                     f"{', '.join(ex.get('targets') or [])}, arguments {canonical(args)}. {why}. Nothing is applied "
                     f"until a person decides it."),
        rationale="ATS (W2111): a change filed per execution", affected_systems=list(ex.get("targets") or [])[:20],
        rollback_plan=a["rollback"], submitted_by="ATS (ops.approvals)", config_change=cc)
    out = await CC.submit_change(req)
    return {"ran": False, "proposed": out.get("cca_id"), "status": out.get("status"), "said": why}


async def execute(action_id: str, targets: List[str], args: Optional[Dict[str, Any]] = None, *,
                  approval_id: Optional[str] = None, digest_: Optional[str] = None, executor: Any = None,
                  perform: Optional[Callable[[], Any]] = None) -> Dict[str, Any]:
    """One execution of a registered action: observation runs; low runs under a standing approval in ACT_LOW (or is
    proposed); medium and high are proposed per execution (an exact kind runs on its person's approval); the Owner's
    acts and irreversible actions are refused. Refused raises (and is recorded); a run returns what perform gave."""
    from agentic_core.ops import mode
    from agentic_core.organism import jobs
    args = {} if args is None else args
    ex = {"action_id": action_id, "targets": targets, "args": args, "approval_id": approval_id, "digest": digest_,
          "executor": executor}
    try:
        a = action(action_id)
    except Refused as r:
        _refuse(r.code, r.reason, ex, r.status)
    if not (isinstance(targets, list) and targets and all(isinstance(x, str) and _ID.match(x) for x in targets)):
        _refuse("execution", "an execution names one or more target ids", ex, 422)
    act = _owner_reserved(a, targets)
    if act:
        _refuse("owner_reserved", OWNER_SENTENCE.format(action=action_id, act=act), ex, 403)
    if a["rollback"].strip().lower() == IRREVERSIBLE:
        _refuse("irreversible", f"{action_id} cannot be undone; ATS does not run it", ex, 403)
    exact = a["bound"] == "exact"
    if a["tier"] == "observation":
        need = "OBSERVE"
    elif exact and approval_id:
        need = "PROPOSE"
    elif a["tier"] == "low" and approval_id:
        need = "ACT_LOW"
    else:
        return await propose(ex, ("no standing approval was named" if a["tier"] == "low" or exact else
                                  f"{a['tier']} actions are decided per execution"))
    try:
        mode.require(need)
    except mode.Suspended as s:
        _refuse("mode", str(s), ex)
    t = _clock()
    single = False
    if a["tier"] != "observation":
        ok = authorise(ex)
        single = ok["payload"].get("single_use") is True
    adm = jobs.admit("ops.recover" if a["recovery"] else "ops.act")
    if not adm["admitted"]:
        _refuse("admission", adm["reason"], ex, 429)
    lane = adm.get("lane")
    try:
        with jobs.reserve_slot(lane == "reserve"):
            try:
                _claim(ex, a, single, t)
            except Refused as r:
                _refuse(r.code, r.reason, ex, r.status)
            try:
                got = perform() if perform is not None else None
                if hasattr(got, "__await__"):
                    got = await got
            except Exception as e:                      # noqa: BLE001 - a failed action is counted, then said
                opened = _finish(a, targets, False, lane, t)
                return {"ran": True, "ok": False, "error": f"{e.__class__.__name__}: {str(e)[:200]}",
                        "circuits_opened": opened, "lane": lane}
    except jobs.SlotTaken as s:
        _refuse("reserve_slot", str(s), ex, 429)
    _finish(a, targets, True, lane, t)
    return {"ran": True, "ok": True, "result": got, "lane": lane}


# ── reading ────────────────────────────────────────────────────────────────────────────────────────────────────────

def listing() -> Dict[str, Any]:
    d = _read()
    cap, cap_basis = hourly_cap()
    env, env_basis = machine_environment()
    from agentic_core.organism import jobs
    return {"actions": [dict(v) for v in sorted(ACTIONS.values(), key=lambda x: x["action_id"])],
            "circuits": d["circuits"], "refusals": d["refusals"][-50:], "days": d["days"],
            "hourly_cap": cap, "hourly_cap_basis": cap_basis, "environment": env, "environment_basis": env_basis,
            "reserve": jobs.reserve_reading(),
            "basis": ("a standing approval is a Change Control record a person decided (W2111); this record holds its "
                      "uses, the runs, the circuits and the refusals")}


def day_record(day: str) -> Optional[Dict[str, Any]]:
    try:
        return _read()["days"].get(day)
    except Refused:
        return None


def main(argv: Optional[List[str]] = None) -> int:
    """python -m agentic_core.ops.approvals decide|ratify <cca_id> - the Owner at the console (W2111 item 10)."""
    import sys
    a = list(sys.argv[1:] if argv is None else argv)
    if len(a) != 2 or a[0] not in ("decide", "ratify"):
        sys.stderr.write("usage: python -m agentic_core.ops.approvals decide|ratify <cca_id>\n")
        return 2
    cmd, cid = a
    try:
        why = console_refusal()
        if why:
            raise Refused("console", why, 403)
        print(console_view(cid))
        if cmd == "decide":
            word = input("Decide: type approve or reject: ").strip()
            typed = input("Type the payload sha256 back: ").strip()
            print(console_decide(cid, word, typed))
        else:
            from agentic_core.api import change_control as CC
            c, _p = _console_record(cid)
            print(f"Body sha256: {CC.body_digest(c)}")
            typed = input("Type the body sha256 back to ratify: ").strip()
            print(console_ratify(cid, typed))
        return 0
    except Refused as r:
        sys.stderr.write(r.reason + "\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
