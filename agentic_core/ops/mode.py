"""THE ATS MODE, ITS STOP AND ITS ONE WAY UP (W2101, P8.2).

MODES, lowest first:
  OFF      stopped: ATS starts nothing and an action under way stops at its next step.
  OBSERVE  the default: ATS sees, records and tells; it changes nothing and files nothing.
  PROPOSE  ATS may file a proposed change with the Change Control Agency; it applies nothing and decides nothing.
  ACT_LOW  ATS may apply a LOW change on its allowlist; anything else it may only propose.

THE RECORD is the platform's suspension record, data_path("organism_suspension.json"): {"scopes": {"ats": {...},
"loop": {...}}}, ONE record shared with the sibling's loop stop (P7.12, W2007): this round creates it with both scopes and
"loop" unused (W2007 adds its readers). It holds a mode, who set it ("the machine's command", a change id, or the account
name of the administrator who stopped it from the route: the one item of a person's data it keeps, as Change Control keeps
who decided), when and why.

READING IS STRICT AND FAILS CLOSED. No record reads OBSERVE (the default). A record that cannot be read whole, or whose
"ats" scope names no mode, reads OFF with the reason: a broken record never reads as permission.

STOP needs no approval and depends on nothing but this record: not the Change Control store, not the network, not a
model. It writes OFF with who, when and why, then appends to the UEG; an append that fails is reported and never undoes
or blocks the stop. A record whose bytes are not a record already reads OFF, but only while it stays so: repaired or
removed, it reads what it then says (removed, OBSERVE). So the stop keeps those bytes beside it, byte for byte, as
organism_suspension.json.unreadable-<time> for the Owner to read, and writes a fresh record saying OFF (review 2 of
A01); if it cannot keep them it writes nothing over them and says the stop lasts only while they stay unreadable. A
record the operating system would not hand over, or a write that did not land, is NOT a stop (review 1 of A01): the
record still says what it said, and reads it again once it can be read, so the answer says NOT STOPPED and the route
answers 503 (the command exits 1).

RAISING: nothing here raises the mode from a route or a command. apply_change() is the one applier Change Control's
implement step calls for a change of type security_change titled "ATS mode -> X" (the arrow is U+2192) carrying
{"section": "ops", "key": "ats_mode", "value": X}; it re-checks the change (its type, title and value, a submitter that is
no ATS principal, the Board's ratification) and refuses one decided before the latest stop: a stop is undone only by a
change decided after it. The latest stop's time is carried on the record (last_stop_at) through every later write, so a
change decided before a stop stays refused after another change has raised the mode past OFF (review 2 of A01).

require(at_least) is what every ATS action calls before it starts and between its steps; run_guarded() is the test
double of such an action (W2110's runner calls require() itself).
"""
from __future__ import annotations

import datetime as _dt
import os as _os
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
    #  review 1 of A01 - what each mode ALLOWS, never what ATS is doing: no ATS action runs today (ACTIONS_BASIS)
    "OBSERVE": "ATS may see, record and tell; it may change nothing and file nothing. This is the default.",
    "PROPOSE": ("ATS may file a proposed change with the Change Control Agency; it applies nothing and decides "
                "nothing."),
    "ACT_LOW": "ATS may apply a LOW change on its allowlist; anything else it may only propose.",
}
RAISE_BASIS = ("No route or command raises the mode. A raise is a Change Control change of type security_change titled "
               "\"ATS mode → X\" carrying the mode, decided and ratified by the Board, and applied by Change "
               "Control's implement step; a change submitted by ATS itself is refused.")
#  G59 (W2110): the allowlist of typed recovery actions is built (agentic_core/ops/actions.py TYPED, run only by
#  agentic_core/ops/run.py through W2111's gate), and nothing in the product starts one yet (FU-2941)
ACTIONS_BASIS = ("No ATS action runs today: the allowlist of typed recovery actions is built (W2110), each run only "
                 "under a person's standing approval, and nothing on this platform starts one yet. Each action calls "
                 "require() before it starts and between its steps.")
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
            "via": ats.get("via"), "last_stop_at": _latest_stop(ats), "source": "record", "sentence": MODE_SENTENCES[m],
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
                      "stoppable actor. Of a person it keeps only the account name of an administrator who set a "
                      "scope from the route (set_by).")}


def _latest_stop(prev: Optional[Dict[str, Any]]) -> Optional[str]:
    """review 2 of A01 - when ATS was last set OFF, as the ats scope carries it: its own time when it is OFF, else the
    time carried forward from the last OFF (None when it has never been stopped)."""
    if not isinstance(prev, dict):
        return None
    if prev.get("mode") == "OFF":
        return prev.get("at") if isinstance(prev.get("at"), str) else None
    v = prev.get("last_stop_at")
    return v if isinstance(v, str) else None


def _keep_unreadable(p, problem: str) -> Dict[str, Any]:
    """review 2 of A01 - a record whose bytes are not a record, kept beside it byte for byte (never over a file already
    there), and a fresh record to write in its place. Raises OSError when they cannot be kept: then nothing is written."""
    raw = p.read_bytes()
    aside = p.with_name(f"{p.name}.unreadable-{_dt.datetime.now(_dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')}")
    with open(aside, "xb") as f:
        f.write(raw)
        f.flush()
        _os.fsync(f.fileno())
    if aside.read_bytes() != raw:
        raise OSError(f"{aside.name} does not hold the record's bytes")
    d = _fresh()
    d["replaced_unreadable"] = {"kept_as": aside.name, "problem": str(problem)[:200], "at": _now_iso()}
    return d


def _write_scope(entry: Dict[str, Any], check: Optional[Callable[[Optional[Dict[str, Any]]], None]] = None,
                 keep_unreadable: bool = False) -> Dict[str, Any]:
    """Write the ats scope under the record's lock, keeping every other scope. Raises StoreUnavailable for a record that
    cannot be read whole (nothing is written over it), unless `keep_unreadable` (the stop's): then a record whose bytes
    are not a record is kept beside it and a fresh one written. `check` sees the ats scope as it is, inside the lock."""
    p = record_path()
    with store_lock(p):
        kept = None
        try:
            d = read_json_strict(p, missing=_fresh, expect=dict)
            if not isinstance(d.get("scopes"), dict):
                raise StoreUnavailable(p, "its scopes are not a mapping")
        except StoreUnavailable as e:
            if not keep_unreadable or isinstance(e.__cause__, OSError):
                raise
            try:
                d = _keep_unreadable(p, e.problem)
            except OSError as k:                 # not kept: nothing is written over it, and the stop says so
                raise StoreUnavailable(p, f"{e.problem}; its bytes could not be kept beside it "
                                          f"({k.__class__.__name__})") from None
            kept = d["replaced_unreadable"]
        scopes = d["scopes"]
        prev = scopes.get(SCOPE) if isinstance(scopes.get(SCOPE), dict) else None
        if check is not None:
            check(prev)
        scopes.setdefault("loop", {})
        entry = {**entry, "previous": ({k: prev.get(k) for k in ("mode", "set_by", "at", "via")} if prev else None),
                 "last_stop_at": entry.get("at") if entry.get("mode") == "OFF" else _latest_stop(prev)}
        scopes[SCOPE] = entry
        atomic_write_json(p, d)
        return {**entry, **({"kept_unreadable": kept} if kept else {})}


def stop(by: str, reason: str = "", via: str = "route") -> Dict[str, Any]:
    """Set ATS to OFF now, with who, when and why. Needs no approval and reads nothing of Change Control. A record that
    cannot be read whole already reads OFF; it is kept byte for byte, and the answer says nothing was written."""
    reason = str(reason or "").strip()[:500] or "no reason was given"
    try:
        entry = _write_scope({"mode": "OFF", "set_by": str(by or "")[:200] or "not named", "at": _now_iso(),
                              "reason": reason, "via": via}, keep_unreadable=True)
    except StoreUnavailable as e:          # (a record that could not be read AND whose bytes could not be kept)
        #  review 1 of A01 - ONLY A RECORD WHOSE BYTES ARE NOT A RECORD READS OFF FOR GOOD. One the operating system
        #  would not hand over (a lasting sharing violation, a permission refused) reads OFF only while it stays so,
        #  then again what it says: that is not a stop, and the answer must not say it is
        if isinstance(e.__cause__, OSError):
            return _not_stopped(by, reason, f"the operating system would not hand the suspension record over "
                                            f"({e.problem})")
        return {"stopped": True, "written": False, "mode": "OFF", "set_by": by, "reason": reason,
                "basis": (f"the suspension record could not be read whole ({e.problem}), so ATS reads OFF (failing "
                          f"closed); its bytes could not be kept beside it, so nothing was written over them. This "
                          f"stop lasts only while the record stays unreadable: repaired or removed, it reads what it "
                          f"then says (removed, OBSERVE), so run the stop again once it is repaired")}
    except (OSError, TimeoutError) as e:          # review 1 of A01 - the lock not taken, or the write did not land
        return _not_stopped(by, reason, f"the suspension record could not be written ({e.__class__.__name__}: "
                                        f"{str(e)[:120]})")
    kept = entry.get("kept_unreadable")
    return {"stopped": True, "written": True, "mode": "OFF", "set_by": entry["set_by"], "at": entry["at"],
            "reason": entry["reason"], "via": via, "previous": entry["previous"],
            **({"kept_unreadable": kept} if kept else {}),
            "basis": f"ATS is OFF. {STOP_BASIS}" + (
                f" The record could not be read whole ({kept['problem']}): its bytes are kept beside it as "
                f"{kept['kept_as']} for the Owner to read, and a fresh record says OFF." if kept else "")}


def _not_stopped(by: str, reason: str, why: str) -> Dict[str, Any]:
    """review 1 of A01 - a stop that did not land, said so: nothing was written, and the mode is what the record says."""
    return {"stopped": False, "written": False, "mode": None, "set_by": by, "reason": reason,
            "basis": (f"NOT STOPPED: {why}. Nothing was written, so once the record can be read ATS runs in the mode "
                      f"it says. Run the stop again (POST /api/v1/ops/ats/stop, or python -m agentic_core.ops stop on "
                      f"the machine).")}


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
        #  review 2 of A01 - THE LATEST STOP, WHATEVER THE MODE IS NOW: it was read only while the mode was OFF, so a
        #  change decided before a stop applied once a later change had raised the mode past OFF (stop; a change to
        #  OBSERVE decided after it; then an older ACT_LOW change implemented over it)
        if not prev:
            return
        at = _latest_stop(prev)
        if at is None and prev.get("mode") != "OFF":
            return
        stopped = _when(at)
        #  a stop in the same second as the decision is read as after it (the change records seconds): fail closed
        if decided is None or stopped is None or stopped >= decided.replace(microsecond=0):
            raise RefusedRaise(
                f"ATS was stopped at {at}, after this change was decided ({c.get('reviewed_at')}); an older "
                f"decision does not undo a stop. File a new change.")
    try:
        entry = _write_scope({"mode": mode, "set_by": f"cca:{cca_id}", "at": _now_iso(),
                              "reason": str(c.get("title") or "")[:200], "via": "change_control"},
                             check=_after_the_latest_stop)
    except StoreUnavailable as e:
        raise RefusedRaise(f"the suspension record could not be read whole ({e.problem}); ATS reads OFF and nothing "
                           f"was written over it", 503)
    return {"scope": SCOPE, "mode": entry["mode"], "set_by": entry["set_by"], "at": entry["at"],
            "previous": entry["previous"], "sentence": MODE_SENTENCES[entry["mode"]]}
