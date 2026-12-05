"""THE ATS MODE, ITS STOP AND ITS ONE WAY UP (W2101, P8.2).

MODES, lowest first:
  OFF      stopped: ATS starts nothing and an action under way stops at its next step.
  OBSERVE  the default: ATS sees, records and tells; it changes nothing and files nothing.
  PROPOSE  ATS may file a proposed change with the Change Control Agency; it applies nothing and decides nothing.
  ACT_LOW  ATS may apply a LOW change on its allowlist; anything else it may only propose.

THE RECORD is the platform's suspension record, data_path("organism_suspension.json"): {"scopes": {"ats": {...},
"loop": {...}}}, ONE record shared with the sibling's loop stop (P7.12, W2007): this round creates it with both scopes and
"loop" unused (W2007 adds its readers). It holds no person's data: a mode, who set it (an account name, "the machine's
command" or a change id), when and why.

READING IS STRICT AND FAILS CLOSED. No record reads OBSERVE (the default). A record that cannot be read whole, or whose
"ats" scope names no mode, reads OFF with the reason: a broken record never reads as permission.

STOP needs no approval and depends on nothing but this record: not the Change Control store, not the network, not a
model. It writes OFF with who, when and why, then appends to the UEG; an append that fails is reported and never undoes
or blocks the stop. A record that cannot be read whole already reads OFF, so the stop writes nothing over it (it is kept
byte for byte for the Owner to read) and says so.

RAISING: nothing here raises the mode from a route or a command. apply_change() is the one applier Change Control's
implement step calls for a change of type security_change titled "ATS mode -> X" (the arrow is U+2192) carrying
{"section": "ops", "key": "ats_mode", "value": X}; it re-checks the change (its type, title and value, a submitter that is
no ATS principal, the Board's ratification) and refuses one decided before the latest stop: a stop is undone only by a
change decided after it.

require(at_least) is what every ATS action calls before it starts and between its steps; run_guarded() is the test
double of such an action (W2110's runner calls require() itself).
"""
from __future__ import annotations

import datetime as _dt
from typing import Any, Callable, Dict, Iterable, List, Optional

from agentic_core.config import StoreUnavailable, atomic_write_json, data_path, read_json_strict, store_lock

MODES = ("OFF", "OBSERVE", "PROPOSE", "ACT_LOW")
DEFAULT_MODE = "OBSERVE"
SCOPE = "ats"
SCOPES = ("ats", "loop")
RECORD_NAME = "organism_suspension.json"
MODE_SENTENCES = {
    "OFF": ("ATS is stopped: it starts nothing, and an action under way stops at its next step. Only a change the Board "
            "ratified raises it again."),
    "OBSERVE": "ATS sees, records and tells; it changes nothing and files nothing. This is the default.",
    "PROPOSE": ("ATS may file a proposed change with the Change Control Agency; it applies nothing and decides "
                "nothing."),
    "ACT_LOW": "ATS may apply a LOW change on its allowlist; anything else it may only propose.",
}
RAISE_BASIS = ("No route or command raises the mode. A raise is a Change Control change of type security_change titled "
               "\"ATS mode → X\" carrying the mode, decided and ratified by the Board, and applied by Change "
               "Control's implement step; a change submitted by ATS itself is refused.")
STOP_BASIS = ("The stop needs no approval: it reads and writes only the suspension record, never Change Control, the "
              "network or a model.")
#  the change Change Control applies through apply_change()
CHANGE_SECTION, CHANGE_KEY, CHANGE_TYPE = "ops", "ats_mode", "security_change"
TITLE_PREFIX = "ATS mode → "
MACHINE = "the machine's command (python -m agentic_core.ops)"


class Suspended(RuntimeError):
    """An ATS action asked for a mode the record does not give: it does not start, or stops at this step."""

    def __init__(self, at_least: str, state: Dict[str, Any]):
        self.at_least = at_least
        self.state = state
        super().__init__(f"ATS needs {at_least} and the mode is {state.get('mode')}: "
                         f"{state.get('reason') or state.get('basis') or ''}".rstrip(": "))


class RefusedRaise(ValueError):
    """A change this applier will not apply: nothing was written. `status` is the answer Change Control gives."""

    def __init__(self, why: str, status: int = 409):
        self.status = status
        super().__init__(why)


def record_path():
    return data_path(RECORD_NAME)


def _now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _when(v) -> Optional[_dt.datetime]:
    if not isinstance(v, str) or not v:
        return None
    try:
        d = _dt.datetime.fromisoformat(v.replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=_dt.timezone.utc)


def rank(mode: str) -> int:
    return MODES.index(mode)


def _off(source: str, reason: str) -> Dict[str, Any]:
    return {"scope": SCOPE, "mode": "OFF", "set_by": None, "at": None, "reason": reason, "source": source,
            "sentence": MODE_SENTENCES["OFF"],
            "basis": f"read OFF, failing closed: {reason}"}


def read_mode() -> Dict[str, Any]:
    """The ATS mode as the record gives it: OBSERVE with no record (or no "ats" scope yet); OFF, with the reason, for a
    record that cannot be read whole or names no mode; otherwise what the record says."""
    p = record_path()
    try:
        d = read_json_strict(p, missing=lambda: None, expect=dict)
    except Exception as e:                      # noqa: BLE001 - every unreadable record reads OFF, with its reason
        return _off("unreadable", f"the suspension record could not be read whole ({e.__class__.__name__}: {e})")
    if d is None or (isinstance(d.get("scopes"), dict) and d["scopes"].get(SCOPE) is None):
        return {"scope": SCOPE, "mode": DEFAULT_MODE, "set_by": None, "at": None, "reason": None, "source": "default",
                "sentence": MODE_SENTENCES[DEFAULT_MODE],
                "basis": "no mode has been set, so ATS runs in the default mode, OBSERVE"}
    scopes = d.get("scopes")
    ats = scopes.get(SCOPE) if isinstance(scopes, dict) else None
    if not isinstance(ats, dict) or ats.get("mode") not in MODES:
        return _off("malformed", "the suspension record's ats scope names no mode this platform knows")
    m = ats["mode"]
    return {"scope": SCOPE, "mode": m, "set_by": ats.get("set_by"), "at": ats.get("at"), "reason": ats.get("reason"),
            "via": ats.get("via"), "source": "record", "sentence": MODE_SENTENCES[m],
            "basis": f"set to {m} by {ats.get('set_by')} at {ats.get('at')}"}


def require(at_least: str) -> Dict[str, Any]:
    """Every ATS action calls this before it starts and between its steps: the mode read now, or Suspended."""
    if at_least not in MODES:
        raise ValueError(f"{at_least!r} is not an ATS mode")
    state = read_mode()
    if rank(state["mode"]) < rank(at_least):
        raise Suspended(at_least, state)
    return state


def run_guarded(steps: Iterable[Callable[[], Any]], at_least: str) -> Dict[str, Any]:
    """The test double of an ATS action: require() before each step, so a stop that lands between two steps stops the
    second. Returns the steps run, and the reason it stopped when it did."""
    ran: List[Any] = []
    for step in steps:
        try:
            require(at_least)
        except Suspended as s:
            return {"ran": ran, "stopped": True, "stopped_basis": str(s), "mode": s.state.get("mode")}
        ran.append(step())
    return {"ran": ran, "stopped": False, "stopped_basis": None, "mode": read_mode()["mode"]}


def _fresh() -> Dict[str, Any]:
    return {"scopes": {"ats": None, "loop": {}},
            "about": ("The platform's suspension record (W2101, P8.2; shared with P7.12's loop stop): one scope per "
                      "stoppable actor. It holds no person's data.")}


def _write_scope(entry: Dict[str, Any], check: Optional[Callable[[Optional[Dict[str, Any]]], None]] = None
                 ) -> Dict[str, Any]:
    """Write the ats scope under the record's lock, keeping every other scope. Raises StoreUnavailable for a record that
    cannot be read whole (nothing is written over it). `check` sees the ats scope as it is, inside the lock."""
    p = record_path()
    with store_lock(p):
        d = read_json_strict(p, missing=_fresh, expect=dict)
        scopes = d.get("scopes")
        if not isinstance(scopes, dict):
            raise StoreUnavailable(p, "its scopes are not a mapping")
        prev = scopes.get(SCOPE) if isinstance(scopes.get(SCOPE), dict) else None
        if check is not None:
            check(prev)
        scopes.setdefault("loop", {})
        entry = {**entry, "previous": ({k: prev.get(k) for k in ("mode", "set_by", "at", "via")} if prev else None)}
        scopes[SCOPE] = entry
        atomic_write_json(p, d)
        return entry


def stop(by: str, reason: str = "", via: str = "route") -> Dict[str, Any]:
    """Set ATS to OFF now, with who, when and why. Needs no approval and reads nothing of Change Control. A record that
    cannot be read whole already reads OFF; it is kept byte for byte, and the answer says nothing was written."""
    reason = str(reason or "").strip()[:500] or "no reason was given"
    try:
        entry = _write_scope({"mode": "OFF", "set_by": str(by or "")[:200] or "not named", "at": _now_iso(),
                              "reason": reason, "via": via})
    except StoreUnavailable as e:
        return {"stopped": True, "written": False, "mode": "OFF", "set_by": by, "reason": reason,
                "basis": (f"the suspension record could not be read whole ({e.problem}), so ATS already reads OFF "
                          f"(failing closed); the record is kept byte for byte for the Owner to read, and nothing was "
                          f"written over it")}
    return {"stopped": True, "written": True, "mode": "OFF", "set_by": entry["set_by"], "at": entry["at"],
            "reason": entry["reason"], "via": via, "previous": entry["previous"],
            "basis": f"ATS is OFF. {STOP_BASIS}"}


async def log_stop(result: Dict[str, Any], actor: str, *, verified: bool = False) -> Dict[str, Any]:
    """Append the stop to the UEG, after it is written: a failed append is reported, never undoes the stop."""
    try:
        from agentic_core.ueg.registry import ueg_ledger
        entry = await ueg_ledger.log_event("ops.ats_stopped", {
            "scope": SCOPE, "mode": "OFF", "written": result.get("written"), "via": result.get("via"),
            "reason": result.get("reason"), "at": result.get("at")}, actor=actor,
            **({"actor_verified": True} if verified else {}))
        return {"recorded": True, "ledger_entry": entry, "basis": "the stop was appended to the ledger as ops.ats_stopped"}
    except Exception as e:                      # noqa: BLE001 - reported; the stop stands
        return {"recorded": False, "ledger_entry": None,
                "basis": (f"NOT RECORDED in the ledger ({e.__class__.__name__}: {e}); the stop stands, and this "
                          f"answer is its only record beside the suspension record")}


# -- the one way up: Change Control's implement step calls this ----------------------------------------------------

def is_ats_principal(name: Any) -> bool:
    """An ATS principal: "ats", or a name under "ats:" or "ops:ats" (the names W2110's runner files under)."""
    n = str(name or "").strip().lower()
    return n == "ats" or n.startswith(("ats:", "ops:ats"))


def is_mode_spec(spec: Any) -> bool:
    return isinstance(spec, dict) and (spec.get("section"), spec.get("key")) == (CHANGE_SECTION, CHANGE_KEY)


def check_submission(title: str, change_type: str, value: Any, submitted_by: Any, principal: Any) -> str:
    """At submit: the mode a change would set, or RefusedRaise (422, or 403 for an ATS principal)."""
    if is_ats_principal(principal) or is_ats_principal(submitted_by):
        raise RefusedRaise("ATS never files a change to its own mode: a change to the ATS mode submitted by an ATS "
                           "principal is refused", 403)
    if value not in MODES:
        raise RefusedRaise(f"the ATS mode must be one of {', '.join(MODES)}, not {value!r}", 422)
    if change_type != CHANGE_TYPE:
        raise RefusedRaise(f"a change to the ATS mode is of type {CHANGE_TYPE} (HIGH: the Board ratifies it), not "
                           f"{change_type!r}", 422)
    if str(title or "").strip() != f"{TITLE_PREFIX}{value}":
        raise RefusedRaise(f"a change to the ATS mode is titled \"{TITLE_PREFIX}{value}\", naming the mode it sets", 422)
    return value


def _decided_at(c: Dict[str, Any]) -> Optional[_dt.datetime]:
    br = c.get("board_ratification") if isinstance(c.get("board_ratification"), dict) else {}
    times = [t for t in (_when(c.get("reviewed_at")), _when(br.get("at"))) if t is not None]
    return max(times) if times else None


def apply_change(c: Dict[str, Any]) -> Dict[str, Any]:
    """Apply an approved, Board-ratified change to the ATS mode (Change Control's implement step, after its own checks).
    Re-checks the change itself, and refuses one decided before the latest stop."""
    spec = c.get("config_change") if isinstance(c.get("config_change"), dict) else {}
    if not is_mode_spec(spec):
        raise RefusedRaise("this change carries no ATS mode", 422)
    mode = check_submission(c.get("title"), c.get("change_type"), spec.get("value"), c.get("submitted_by"), None)
    br = c.get("board_ratification")
    if not (isinstance(br, dict) and br.get("decision") == "ratified"):
        raise RefusedRaise("a change to the ATS mode is applied only once the Board has ratified it")
    decided = _decided_at(c)
    cca_id = str(c.get("cca_id") or "")

    def _after_the_latest_stop(prev: Optional[Dict[str, Any]]) -> None:
        if not prev or prev.get("mode") != "OFF":
            return
        stopped = _when(prev.get("at"))
        #  a stop in the same second as the decision is read as after it (the change records seconds): fail closed
        if decided is None or stopped is None or stopped >= decided.replace(microsecond=0):
            raise RefusedRaise(
                f"ATS was stopped at {prev.get('at')} by {prev.get('set_by')}, after this change was decided "
                f"({c.get('reviewed_at')}); an older decision does not undo a stop. File a new change.")
    try:
        entry = _write_scope({"mode": mode, "set_by": f"cca:{cca_id}", "at": _now_iso(),
                              "reason": str(c.get("title") or "")[:200], "via": "change_control"},
                             check=_after_the_latest_stop)
    except StoreUnavailable as e:
        raise RefusedRaise(f"the suspension record could not be read whole ({e.problem}); ATS reads OFF and nothing "
                           f"was written over it", 503)
    return {"scope": SCOPE, "mode": entry["mode"], "set_by": entry["set_by"], "at": entry["at"],
            "previous": entry["previous"], "sentence": MODE_SENTENCES[entry["mode"]]}
