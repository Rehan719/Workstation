"""W2003 (P7.3; merged round N02, 2026-12-05) - THE OWNER'S ATTESTED BALANCE RECORD: an Owner command, run on the
machine as revoke_access is. No HTTP route writes it, and no role may.

No API reads the provider's balance or its expiry (S/api_claims_verified.md 4a: the Console's Billing page only), and
the provider's cost report lags and is counted before credits (4b), so admission (spend_ledger.reserve) rests on what the
Owner reads in the Console and attests here:

  python -m agentic_core.ai.balance_record set --amount 200 --currency USD --expiry 2027-01-17 --cycle-start-day 17 \\
      --purchased-balance-zero yes --auto-reload-off yes --ceiling 5 [--staleness-days 7] \\
      [--workspace-limit 20 --workspace-limit-currency GBP] --bind development_principal=p1/development_principal.anthropic
  python -m agentic_core.ai.balance_record show
  python -m agentic_core.ai.balance_record clear
  python -m agentic_core.ai.balance_record reconcile <reservation id> <amount> --from-console
  python -m agentic_core.ai.balance_record reconcile-window <amount> --from 2027-01-04T10:00:00Z \\
      --to 2027-01-04T12:00:00Z --from-console [--note TEXT]

Amounts are given in the currency's units with at most six places (ASCII digits only) and kept as integers of
micro-units; nothing is a float and nothing converts a currency. --ceiling is the most the platform may spend in one
billing cycle (default 0: nothing is admitted until the Owner sets it). The attestations: the purchased balance is
zero (auto-reload watches the purchased balance only, 3h) and auto-reload is off. The workspace spend limit is recorded
as set at the provider ("calendar month": spend caps reset on the first of the month, credits on the billing cycle,
3i). --bind ROLE=VERSION/ROW binds the role's model on the row's provider, as the Owner's setting names it in this shell
(or ROLE=VERSION/ROW@MODEL), to a price row: a changed model with no bound row admits nothing. entered_at is the UTC instant of the command; the
record goes stale after --staleness-days (default 7) and then admits nothing until it is entered again.

W2015 (N08, P7.15 clause 3): after the first live run, reconcile-window records the ledger's figures over the run's
window against the figure the Owner reads in the Console, and the difference, whatever it is
(data/spend/reconciliations.jsonl, appended); it admits and refuses nothing differently."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional

from agentic_core.ai import spend_ledger as _sl

_AMOUNT = re.compile(r"\A([0-9]{1,12})(?:\.([0-9]{1,6}))?\Z")


def micro(text: str) -> int:
    """'200' -> 200000000; '0.20' -> 200000. ASCII digits only, at most six places; anything else refused."""
    m = _AMOUNT.match(str(text))
    if not m or not str(text).isascii():
        raise ValueError(f"{text!r} is not an amount: ASCII digits, at most six places after a point")
    return int(m.group(1)) * _sl.MICRO + int((m.group(2) or "").ljust(6, "0"))


def _bindings(items: List[str]) -> Dict[str, Dict[str, str]]:
    from agentic_core.ai import model_roles
    out: Dict[str, Dict[str, str]] = {}
    for it in items:
        key, _, rest = it.partition("=")
        ref, _, model = rest.partition("@")
        role, _, named = key.partition(".")
        if role not in model_roles.ROLES or (named and named not in model_roles.PROVIDERS) or "/" not in ref:
            raise ValueError(f"--bind {it!r}: ROLE[.PROVIDER]=VERSION/ROW, with a role this platform names")
        provider = named or ref.split("/", 1)[1].rsplit(".", 1)[-1]
        if provider not in model_roles.PROVIDERS:
            raise ValueError(f"--bind {it!r}: the row names no provider this platform names")
        model = model or model_roles.model_for(role, provider, [provider]) or ""
        if not model:
            raise ValueError(f"--bind {it!r}: no model is named for {role} in this shell's settings, and none was "
                             "given after @")
        pr = _sl.price_row(ref)
        if not pr["ok"]:
            raise ValueError(f"--bind {it!r}: {pr['why']}")
        #  review 2 - a row priced for another role or provider would be written and then refuse every call: said here
        if pr["row"].get("role") != role or pr["row"].get("provider") != provider:
            raise ValueError(f"--bind {it!r}: the row {ref} prices {pr['row'].get('role')} on "
                             f"{pr['row'].get('provider')}, not {role} on {provider}")
        out[f"{role}.{provider}"] = {"model": model, "row": ref}
    return out


def write_record(rec: Dict[str, Any]) -> None:
    faults = _sl.record_faults(rec)
    if faults:
        raise ValueError("the record is not written: " + "; ".join(faults))
    p = _sl.record_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, indent=1, sort_keys=True, ensure_ascii=True) + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, p)


def build(a: argparse.Namespace, now: Optional[Any] = None) -> Dict[str, Any]:
    rec: Dict[str, Any] = {
        "amount": micro(a.amount), "currency": a.currency, "expiry": a.expiry, "cycle_start_day": a.cycle_start_day,
        "purchased_balance_zero": a.purchased_balance_zero, "auto_reload_off": a.auto_reload_off,
        "ceiling": micro(a.ceiling), "staleness_days": a.staleness_days,
        "workspace_limit": (None if a.workspace_limit is None else
                            {"amount": micro(a.workspace_limit), "currency": a.workspace_limit_currency,
                             "window": "calendar month"}),
        "bindings": _bindings(a.bind or []),
        "entered_at": _sl.iso(_sl.instant(now or _sl.utc_now())),
        "attested_by": "the Owner, from the provider's Console",
    }
    for k in ("ci_minutes", "weekly_allowance"):          # W2007 - optional, kept only when typed
        v = getattr(a, k, None)
        if v is not None:
            rec[k] = str(v).strip()
    return rec


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m agentic_core.ai.balance_record")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("set")
    s.add_argument("--amount", required=True)
    s.add_argument("--currency", required=True)
    s.add_argument("--expiry", required=True)
    s.add_argument("--cycle-start-day", type=int, required=True)
    s.add_argument("--purchased-balance-zero", choices=_sl.YES_NO, required=True)
    s.add_argument("--auto-reload-off", choices=_sl.YES_NO, required=True)
    s.add_argument("--ceiling", default="0")
    s.add_argument("--staleness-days", type=int, default=7)
    s.add_argument("--workspace-limit")
    s.add_argument("--workspace-limit-currency")
    s.add_argument("--bind", action="append")
    #  W2007 (P7.12) - two figures no API gives, entered by the Owner as they read them, shown on the loop's panel as
    #  "entered by the Owner on <date>": the CI minutes left, and the session's weekly allowance
    s.add_argument("--ci-minutes")
    s.add_argument("--weekly-allowance")
    sub.add_parser("show")
    sub.add_parser("clear")
    r = sub.add_parser("reconcile")
    r.add_argument("reservation")
    r.add_argument("amount")
    r.add_argument("--from-console", action="store_true", required=True)
    rw = sub.add_parser("reconcile-window")
    rw.add_argument("amount")
    rw.add_argument("--from", dest="start", required=True)
    rw.add_argument("--to", dest="end", required=True)
    rw.add_argument("--from-console", action="store_true", required=True)
    rw.add_argument("--note", default="")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "set":
            if a.workspace_limit is not None and not a.workspace_limit_currency:
                raise ValueError("--workspace-limit needs --workspace-limit-currency")
            rec = build(a)
            write_record(rec)
            print(f"recorded, as the Owner attested it: the balance {rec['amount']} and the period's ceiling "
                  f"{rec['ceiling']}, in micro-units of {rec['currency']} (1 {rec['currency']} = {_sl.MICRO}); entered "
                  f"{rec['entered_at']}, stale after {rec['staleness_days']} day(s); no card or account detail is "
                  "kept")
        elif a.cmd == "show":
            got = _sl.read_record()
            print(json.dumps(got.get("record") or {"why": got["why"]}, indent=1, sort_keys=True))
        elif a.cmd == "clear":
            p = _sl.record_path()
            if p.exists():
                p.unlink()
            print("cleared: with no record, nothing is admitted")
        elif a.cmd == "reconcile":
            out = _sl.reconcile(a.reservation, micro(a.amount), "console")
            print(json.dumps(out, sort_keys=True))
            return 0 if out["ok"] else 1
        elif a.cmd == "reconcile-window":
            try:
                start, end = _sl.instant(a.start), _sl.instant(a.end)
            except (ValueError, TypeError):
                raise ValueError("--from and --to are UTC instants (YYYY-MM-DDTHH:MM:SSZ)") from None
            out = _sl.reconcile_window(micro(a.amount), start, end, a.note)
            print(json.dumps(out, sort_keys=True))
            return 0 if out["ok"] else 1
    except ValueError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
