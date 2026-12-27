"""W2015 (N08, P7.15 clause 2; merged round G43) - THE OWNER'S PRE-FLIGHT BEFORE THE OUTSIDE MODEL IS USED: IT CHECKS,
PRINTS AND SETS NOTHING.

    python scripts/organism_preflight.py [--role development_principal|runtime_small] [--json]

Run by the Owner on the machine that will make the calls (the development worker for the first live run; the release
machine before the runtime role is used), after the runbook's steps in docs/DEPLOYMENT.md ("The Owner's activation
runbook"). It checks the LOCAL side, each check met or unmet with the reason, and then prints the steps only the
provider's Console shows, which it cannot check. Exit 0 when every check is met; exit 1 (REFUSED) with any check
unmet; exit 2 on a usage error.

WHAT IT NEVER DOES. It never sets a switch, a setting, a record or a file: it reads the environment, the Owner's
balance record, the money ledger (read only, its lock not taken, nothing recovered or repaired), the permitted-use and
provider-feature registers and the suspension record, and it proves the stop on a COPY of the suspension record in a
temporary folder outside the data root, removed after. It connects to nothing (no request is made to the provider or
anywhere else: "reachable" means this process can read the key). SECRETS: the provider's key is checked for presence
and shape (the provider's prefix and its character set) inside this process only, and only met or unmet is said: its
value, its length and any part of it are never printed, logged, stored or returned. It never reads CLOUD_DEV_AGENTS or
any other variable but those named in SETTINGS. A model's name is never printed either: a role's model is said as
named or not, with the setting that names it.

THE FIRST LIVE RUN (clause 3): agentic_core/sandbox/replay.py asks live_refusal() before a live replay. It is refused
while this pre-flight is red, while the Owner has set no maximum exposure, and, in this tree, always after that: the
live run is the Owner's act (P7.15 HELD), so no round wires a live client. After it, the Owner reconciles the ledger
against the Console (python -m agentic_core.ai.balance_record reconcile-window), and the difference is recorded
whatever it is.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
from typing import Any, Callable, Dict, List, Optional

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

HEADING = "the Owner's pre-flight (W2015, P7.15): it checks and sets nothing"
SWITCH = "AI_ALLOW_" + "EXTERNAL"
KEY_VAR = "ANTHROPIC_API_KEY"
PROVIDER = "anthropic"
#  the only environment variables this script reads (a census in the guard holds it to them)
SETTINGS = (SWITCH, KEY_VAR, "WS_PROVIDER_ORDER")
#  the provider's key shape: its prefix and character set, never a value (the prefix is built, so no tree census of
#  key-like text reads this line as a key)
_KEY_SHAPE = re.compile("^" + re.escape("sk-" + "ant-") + r"[A-Za-z0-9_\-]{32,256}$")
#  each role's use class in docs/PERMITTED_USE.json: the first live run is replay cases only (P7.15 clause 3)
USE_FOR_ROLE = {"development_principal": "replay_calibration", "runtime_small": "runtime_answer_for_a_person"}
#  G181 (FU-9752) - the register's rows to close before the role that answers people is used: the screen's figures put to the
#  Owner, and each page that shows an AI answer saying why a request stayed. The development role sends no person's words
CLOSED_FIRST = {"runtime_small": ("FU-9751", "FU-9755"), "development_principal": ()}
TERMS_MAX_AGE_DAYS_FROM = "docs/SOURCES.json review_days"
#  what only the provider's Console shows: printed, never checked (no API reads them, S/api_claims_verified.md 4a)
CONSOLE_ONLY = (
    "your account is eligible for the role you are giving it, and you hold the Console role that may create keys and "
    "set limits",
    "the organisation the key is made in is the one linked to this platform's records",
    "a workspace of its own for this purpose, with its own monthly spend limit set",
    "auto-reload is off, and the purchased balance is zero (you attested both in the balance record; the Console is "
    "where they are true)",
    "the key was made in that workspace, pasted only into the secret store, and its expiry noted for rotation",
    "after the first live run: the Console's spend figure for the run's window, typed into balance_record "
    "reconcile-window",
)
LIVE_HELD = ("the first live run is the Owner's act (P7.15 HELD): no round wires a live client, so a live replay is "
             "refused in this tree even with the pre-flight met and a maximum exposure set")
NO_EXPOSURE = ("no maximum exposure is set: the Owner sets the most the first live run may spend (--max-exposure, in "
               "the balance record's currency) before it may start")


def _check(cid: str, ok: bool, said: str) -> Dict[str, Any]:
    return {"id": cid, "ok": bool(ok), "said": said}


def _env(name: str) -> str:
    if name not in SETTINGS:                                   # the census: no other variable is read here
        raise KeyError(f"{name} is not a setting the pre-flight reads")
    return os.environ.get(name) or ""


def key_well_formed(value: str) -> bool:
    """True when the value has the provider's key shape. Only the answer leaves this function."""
    return bool(_KEY_SHAPE.match(value or ""))


def _settings(role: str) -> List[Dict[str, Any]]:
    from agentic_core.ai import model_roles
    out = []
    switch = _env(SWITCH).strip().lower()
    out.append(_check("settings.switch", switch == "true",
                      f"{SWITCH} is on on this machine" if switch == "true" else
                      f"{SWITCH} is not on here (the Owner turns it on at the redeploy; this pre-flight never does)"))
    raw = _env(KEY_VAR)
    out.append(_check("settings.key_present", bool(raw), f"{KEY_VAR} is set in this process (its value is not shown)"
                      if raw else f"{KEY_VAR} is not set in this process: the secret store has not given it"))
    out.append(_check("settings.key_well_formed", key_well_formed(raw),
                      "the key has the provider's key shape (its value is not shown)" if key_well_formed(raw) else
                      "the key is missing or does not have the provider's key shape (no part of it is shown)"))
    raw = None                                                 # the value is not kept past these two answers
    order = model_roles.provider_order()
    out.append(_check("settings.provider_order", order["ok"] and PROVIDER in order["order"],
                      f"the provider order: {order['why']}"))
    nm = model_roles.named(role, PROVIDER)
    out.append(_check("settings.model_named", nm["named"],
                      f"the {role} role's model is {nm['why']}" + (" (a former alias, refused since G83)"
                                                                     if nm["deprecated_alias"] else "")))
    eff = model_roles.effort_for(role, PROVIDER)
    out.append(_check("settings.effort", eff["ok"], eff["why"]))
    return out


def _record(role: str, now: datetime.datetime) -> List[Dict[str, Any]]:
    from agentic_core.ai import model_roles
    from agentic_core.ai import spend_ledger as sl
    got = sl.read_record()
    out = [_check("record.whole", got["ok"], "the Owner's balance record is entered and reads whole" if got["ok"]
                  else got["why"])]
    if not got["ok"]:
        return out + [_check(c, False, "no balance record to read") for c in
                      ("record.fresh", "record.attestations", "record.ceiling", "record.expiry", "record.binding")]
    rec = got["record"]
    age = now - sl.instant(rec["entered_at"])
    fresh = age <= datetime.timedelta(days=rec["staleness_days"])
    out.append(_check("record.fresh", fresh, f"entered {age.days} day(s) ago; stale after {rec['staleness_days']}"))
    att = rec["purchased_balance_zero"] == "yes" and rec["auto_reload_off"] == "yes"
    out.append(_check("record.attestations", att, "attested: the purchased balance is zero and auto-reload is off"
                      if att else "the record does not attest both: the purchased balance zero and auto-reload off"))
    out.append(_check("record.ceiling", rec["ceiling"] > 0, "the period's ceiling is set" if rec["ceiling"] > 0 else
                      "the period's ceiling is 0, so nothing would be admitted: the Owner sets it"))
    try:
        exp_ok = datetime.date.fromisoformat(str(rec["expiry"])) >= now.date()
    except ValueError:
        exp_ok = False
    out.append(_check("record.expiry", exp_ok, "the balance's expiry is today or later" if exp_ok else
                      "the balance has expired, by the record"))
    keyed = [PROVIDER] if _env(KEY_VAR) else []
    model = model_roles.resolve(role, PROVIDER, keyed)["model"]
    b = (rec.get("bindings") or {}).get(f"{role}.{PROVIDER}")
    bound = bool(b and model and b.get("model") == model and sl.price_row(str(b.get("row")))["ok"])
    out.append(_check("record.binding", bound, f"the {role} role on {PROVIDER} is bound to an entered price row for the "
                      "model the setting names" if bound else f"the {role} role on {PROVIDER} has no binding to an "
                      "entered price row for the model the setting names (balance_record set --bind)"))
    return out


def _ledger() -> List[Dict[str, Any]]:
    """The money ledger read only: no lock taken, nothing recovered or repaired (a torn last line is said)."""
    from agentic_core.ai import spend_ledger as sl
    p = sl.ledger_path()
    if not p.exists():
        return [_check("ledger.readable", True, "no ledger yet: nothing has been reserved on this machine")]
    try:
        raw = p.read_bytes()
        if len(raw) > sl.LEDGER_CAP:
            return [_check("ledger.readable", False, "the ledger is larger than can be read whole")]
        text = raw.decode("utf-8")
        if text and not text.endswith("\n"):
            return [_check("ledger.readable", False, "the ledger's last line is torn: the Owner runs python -m "
                                                     "agentic_core.ai.spend_ledger repair (this pre-flight repairs "
                                                     "nothing)")]
        for ln in text.splitlines():
            if ln.strip():
                sl.strict_loads(ln)
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        return [_check("ledger.readable", False, f"the ledger could not be read whole ({exc.__class__.__name__})")]
    return [_check("ledger.readable", True, "the ledger reads whole")]


def _registers(role: str, today: datetime.date) -> List[Dict[str, Any]]:
    from agentic_core.ai import use_register as ur
    reg = ur.registers()
    out = [_check("registers.whole", reg["ok"], "the permitted-use and provider-feature registers read whole"
                  if reg["ok"] else reg["why"])]
    if not reg["ok"]:
        return out + [_check("registers.use_permitted", False, "not read"), _check("registers.current", False,
                                                                                    "not read")]
    use = USE_FOR_ROLE[role]
    row = reg["uses"]["rows"].get(use) or {}
    out.append(_check("registers.use_permitted", row.get("status") == "permitted" and row.get("type") == "model use",
                      f"the use {use} is registered {row.get('status') or 'nowhere'}"))
    days = int(json.loads((ROOT / "docs" / "SOURCES.json").read_text(encoding="utf-8"))["review_days"])
    dates = []
    for r in (row,):
        for term in r.get("terms") or []:
            if isinstance(term, dict) and term.get("read_on"):
                dates.append(str(term["read_on"]))
    oldest = min(dates) if dates else None
    cur = bool(oldest) and (today - datetime.date.fromisoformat(oldest)).days <= days
    out.append(_check("registers.current", cur, (f"the use's quoted terms were read on or after {oldest}, within "
                                                 f"{days} days ({TERMS_MAX_AGE_DAYS_FROM})") if cur else
                      f"the use's quoted terms are older than {days} days, or none is quoted: they are read again "
                      "through a round before the first live run"))
    return out


def _rows(role: str) -> List[Dict[str, Any]]:
    """Each row of CLOSED_FIRST for the role, met only when the register says it is done. One it does not hold is unmet."""
    if not CLOSED_FIRST[role]:
        return []
    items = json.loads((ROOT / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]
    rows = {r.get("id"): r for r in items}
    out = []
    for i in CLOSED_FIRST[role]:
        r = rows.get(i) or {}
        done = r.get("status") == "done"
        out.append(_check(f"rows.{i}", done, f"{i} is closed" if done else
                          f"{i} is still {r.get('status') or 'missing from the register'}: {r.get('title') or 'no title'}"))
    return out


#  G43 review 1: the use the stop is proved on (a development use, the loop's), and the child that proves it
PROOF_USE = "development_review"
_PROOF_CHILD = ("import sys\nsys.path.insert(0, sys.argv[1])\nfrom scripts import organism_preflight as p\n"
                "sys.stdout.write('proved' if p._prove_stop_on_copy() else 'not proved')\n")


def _prove_stop_on_copy() -> bool:
    """The stop proved on a COPY, in the process that calls this (the pre-flight runs it in a child process of its own,
    _stop): the record path pointed at a temporary folder outside the data root, the stop written there, and only when
    that copy is written and reads as refusing a development use is the ledger asked to admit one, so the ledger
    refuses at its first check, before its lock, a read or a write (G43 review 1: a copy that could not be written
    left the stop unproved and the ledger was asked anyway, and admitted a reservation in the real ledger). The path
    is put back whatever happens."""
    from agentic_core.ai import spend_ledger as sl
    from agentic_core.organism import loop_stop as ls
    real = ls.record_path
    try:
        with tempfile.TemporaryDirectory(prefix="w2015_stop_") as tmp:
            ls.record_path = lambda: pathlib.Path(tmp) / "organism_suspension.json"     # type: ignore[assignment]
            r = ls.stop("the pre-flight's proof on a copy", "pre-flight", via="command")
            if not (r.get("written") and ls.refuses_use(PROOF_USE)):
                return False
            ref = sl.reserve(None, PROOF_USE, "development_principal", 1, 1)
            return isinstance(ref, sl.Refused) and ls.LEDGER_REFUSAL in str(ref)
    except Exception:                                          # noqa: BLE001 - not proved is unmet
        return False
    finally:
        ls.record_path = real                                  # type: ignore[assignment]


def _stop_proved_in_a_child() -> bool:
    """G43 review 1: the proof runs in a child process, never in this one. Swapping the suspension record's path in a
    process that serves the Owner's stop (replay.live_refusal runs this pre-flight inside a loop_replay job, in the
    server's process) would, for that moment, send a stop the Owner makes to the copy, and it would be lost with it.
    The child prints only whether it proved it."""
    try:
        r = subprocess.run([sys.executable, "-I", "-c", _PROOF_CHILD, str(ROOT)], cwd=str(ROOT), capture_output=True,
                           text=True, timeout=180, shell=False)
    except (OSError, subprocess.SubprocessError):
        return False
    return r.returncode == 0 and r.stdout.strip() == "proved"


def _stop(role: str) -> List[Dict[str, Any]]:
    from agentic_core.organism import loop_stop as ls
    st = ls.read()
    readable = st.get("source") not in ("unreadable", "malformed", "replaced")
    out = [_check("stop.record", readable, "the suspension record reads whole" if readable else st["basis"])]
    if role == "development_principal":
        out.append(_check("stop.loop_running", not st["stopped"], "the loop is not stopped" if not st["stopped"] else
                          "the loop is stopped: a live replay is a loop use and is refused until the Owner resumes it"))
    #  the stop proved on a copy, in a child process (_prove_stop_on_copy): this process's suspension record path is
    #  never swapped, and the ledger is asked only once the copy's stop holds (review 2 found the same defect: two
    #  pre-flights at once could also have left the path on a removed copy, which reads "not stopped")
    proved = _stop_proved_in_a_child()
    out.append(_check("stop.works", proved, "the stop, written on a copy of the suspension record, refused a "
                      "development use in the ledger" if proved else "the stop could not be proved on a copy"))
    return out


def run(role: str = "development_principal", now: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    """Every check, met or unmet, and the Console-only steps. Reads only; returns no secret, no model name."""
    if role not in USE_FOR_ROLE:
        raise ValueError(f"the role is one of {', '.join(USE_FOR_ROLE)}")
    now = now or datetime.datetime.now(datetime.timezone.utc)
    checks: List[Dict[str, Any]] = []
    parts: List[Callable[[], List[Dict[str, Any]]]] = [
        lambda: _settings(role), lambda: _record(role, now), _ledger, lambda: _registers(role, now.date()),
        lambda: _rows(role), lambda: _stop(role)]
    for part in parts:
        try:
            checks += part()
        except Exception as exc:                               # noqa: BLE001 - a check that cannot run is unmet
            checks.append(_check("checks.ran", False, f"a check could not run ({exc.__class__.__name__})"))
    unmet = [c["id"] for c in checks if not c["ok"]]
    return {"heading": HEADING, "role": role, "use": USE_FOR_ROLE[role], "checks": checks, "unmet": unmet,
            "green": not unmet, "console_only": list(CONSOLE_ONLY),
            "said": ("every local check is met: the Console-only steps below are the Owner's to confirm" if not unmet
                     else f"REFUSED: {len(unmet)} check(s) unmet; nothing was set")}


def live_refusal(max_exposure: Optional[int] = None, role: str = "development_principal",
                 preflight: Optional[Callable[[], Dict[str, Any]]] = None) -> str:
    """Why the first live run may not start now (P7.15 clause 3). Never empty in this tree."""
    got = (preflight or (lambda: run(role)))()
    if not got.get("green"):
        return "the pre-flight is red (" + ", ".join(got.get("unmet") or ["not run"]) + "): a live run cannot start"
    if not (isinstance(max_exposure, int) and not isinstance(max_exposure, bool) and max_exposure > 0):
        return NO_EXPOSURE
    return LIVE_HELD


def _render(got: Dict[str, Any]) -> str:
    lines = [got["heading"], f"role: {got['role']} (use: {got['use']})", ""]
    for c in got["checks"]:
        lines.append(f"  [{'met' if c['ok'] else 'UNMET'}] {c['id']}: {c['said']}")
    lines += ["", "Only the provider's Console shows these; confirm each yourself (not checked here):"]
    lines += [f"  - {s}" for s in got["console_only"]]
    lines += ["", got["said"]]
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=HEADING)
    ap.add_argument("--role", default="development_principal", choices=sorted(USE_FOR_ROLE))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    got = run(a.role)
    print(json.dumps(got, indent=1, ensure_ascii=False) if a.json else _render(got))
    return 0 if got["green"] else 1


if __name__ == "__main__":
    sys.exit(main())
