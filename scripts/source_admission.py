"""G66 (the Owner's laptop sitting of 2026-12-20; FU-2884) - THE OWNER RECORDS, AT THEIR OWN TERMINAL, THE DATED
DECISION THAT ADMITS (OR WITHDRAWS) A SOURCE OF THE SOURCE-FETCH LANE in docs/PERMITTED_USE.json, the one place
agentic_core/science/egress.py decided() reads it from. Until this round no command wrote it, and the Owner used a
helper outside the repository.

    python scripts/source_admission.py show retrieval_sunnah_hisn
    python scripts/source_admission.py admit retrieval_sunnah_hisn
    python scripts/source_admission.py withdraw retrieval_sunnah_hisn

G93 (W3425, FU-2297; the Owner's decision of 23 Dec 2026): a source of the SCHOLARLY lane is taken too, by the same rules
(`admit retrieval_crossref`, `admit retrieval_europe_pmc`): the same terminal, the same typing back, the same dated
fields, nothing fetched. A scholarly service with no operating row in docs/SCHOLARLY_PROVIDERS.json is still refused.

THE OWNER'S COMMAND ONLY; THE AI COORDINATOR NEVER INVOKES IT. Modelled on the Owner's commands that take the Owner's
word at a terminal (agentic_core/owners_terminal.py, owner_records, rendering_fetch): admit and withdraw refuse a process
carrying an AI agent session's markers before anything is read, refuse unless stdin is a terminal (a person typing, never
a pipe or a script), show the row, and ask the Owner to type the source's name (its PERMITTED_USE row id) again; a
mismatch writes nothing. Only a row of the type "retrieval, not a model" whose operating row in
docs/SCHOLARLY_PROVIDERS.json is in the source-fetch lane or the scholarly lane is taken. It writes ONLY the admission fields of that one row:
`admission` (true to admit, false to withdraw) and `admission_decision` {"by": "the Owner", "on": today}; nothing else
in the file changes, and it never reads or writes a key (the key stays in the machine's environment). The file is
checked whole by the register's own check (agentic_core/ai/use_register.py check_uses) before it is written, and is
written whole, under store_lock, by the whole-file replace writer (config.atomic_write_json, W1517), in the file's own
convention on Windows and POSIX alike (G67: indent 1, LF line ends, one final newline), so the only change git shows is
the admission fields. Admission alone
sends nothing: the gate also needs SOURCE_FETCH=true for the run, the key, the terms row current and the day's caps.
A decision written on a machine is a change to a tracked file: it is committed through a round (or restored as shipped,
`git checkout docs/PERMITTED_USE.json`, when the Owner keeps it for one sitting only).
"""
from __future__ import annotations

import datetime
import pathlib
import sys
from typing import Any, Dict, List, Optional

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

RETRIEVAL = "retrieval, not a model"
BY = "the Owner"
NOT_TYPED = ("refused, and nothing was written: the source's name is typed again at a terminal by the Owner, not piped in "
             "by another program")
MISMATCH = "refused, and nothing was written: the name typed again is not the source's"
NOT_A_SOURCE = ("refused, and nothing was written: {provider!r} is not a source of the source-fetch lane or of the scholarly "
                "lane (a row of the type 'retrieval, not a model' in docs/PERMITTED_USE.json with one operating row in "
                "docs/SCHOLARLY_PROVIDERS.json)")
#  G93 (FU-2297): what still stands between an admission and anything being sent, said by lane
SENDS_NOTHING = {
    "source_fetch": "Nothing is sent until SOURCE_FETCH=true is set for a run.",
    "scholarly": ("Nothing is sent until the Owner switches SCHOLARLY_RETRIEVAL on for the machine, the source's terms row "
                  "permits it and the hold on scholarly retrieval is released."),
}


class Refused(Exception):
    """Nothing was written; the message says why."""


def _path(path: Optional[pathlib.Path] = None) -> pathlib.Path:
    from agentic_core.ai import use_register
    return pathlib.Path(path) if path is not None else use_register.PERMITTED_USE


def _source_row(doc: Any, provider: str) -> Dict[str, Any]:
    """The one PERMITTED_USE row of a source of the source-fetch lane or (G93) the scholarly lane, or Refused."""
    rows = [r for r in (doc.get("rows") if isinstance(doc, dict) else None) or []
            if isinstance(r, dict) and r.get("id") == provider]
    if len(rows) != 1 or rows[0].get("type") != RETRIEVAL or _lane(provider) is None:
        raise Refused(NOT_A_SOURCE.format(provider=provider))
    return rows[0]


def _lane(provider: Any) -> Optional[str]:
    """The source's lane, read from its operating row; None when it has none or names a lane this command does not
    know (egress.lane_of reads any unknown lane as the scholarly one: not here)."""
    from agentic_core.science import egress
    op = egress.operating_rows().get(provider) if isinstance(provider, str) else None
    if not isinstance(op, dict) or op.get("lane", egress.SCHOLARLY_LANE) not in SENDS_NOTHING:
        return None
    return egress.lane_of(op)


def state(provider: str, path: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """What the row says now: its id, what it is for, its admission and the decision recorded (no key: none is here)."""
    from agentic_core.config import read_json_strict
    row = _source_row(read_json_strict(_path(path), None, expect=dict), provider)
    return {"id": row["id"], "what": row.get("what"), "admission": row.get("admission"),
            "admission_decision": row.get("admission_decision")}


def record(provider: str, admit: bool, typed_back: str, path: Optional[pathlib.Path] = None,
           today: Optional[datetime.date] = None) -> Dict[str, Any]:
    """Write the Owner's dated decision on one source: admission `admit`, admission_decision {by the Owner, on today}.
    Raises Refused, writing nothing, when the name typed again is not the source's, when the row is not a source of the
    source-fetch lane, or when the file would not read whole and well formed afterwards. The caller (main) has refused
    an AI session and a stdin that is not a terminal before this is reached."""
    from agentic_core.ai import use_register
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    if not isinstance(admit, bool):
        raise Refused("refused, and nothing was written: the decision is to admit or to withdraw")
    if str(typed_back or "").strip() != provider:
        raise Refused(MISMATCH)
    p = _path(path)
    on = (today or datetime.date.today()).isoformat()
    with store_lock(p):
        if p.exists() or p.is_symlink():                            # review 1: a link, or a file another user owns
            from agentic_core import holds                          # or may write, is not the register (POSIX uid and
            try:                                                    # mode; Windows owner SID and DACL, as owner_records)
                holds.store_kept_by_the_owners_user(p)
            except (OSError, ValueError) as why:
                raise Refused(f"refused, and nothing was written: the register is not one this command writes "
                              f"({why})") from None
        doc = read_json_strict(p, None, expect=dict)
        if doc is None:
            raise Refused("refused, and nothing was written: the register is not there")
        row = _source_row(doc, provider)
        row["admission"] = admit                                    # the admission fields only
        row["admission_decision"] = {"by": BY, "on": on}
        try:
            use_register.check_uses(doc)                            # the file read whole and well formed after
        except (ValueError, TypeError, AttributeError) as why:      # Malformed is a ValueError
            raise Refused(f"refused, and nothing was written: the register would not read well formed ({why})") \
                from None
        #  G67 (the Owner's laptop sitting of 2026-12-20): written in the file's own convention, byte for byte (indent
        #  1, LF on Windows too, one final newline), so the only change is the admission fields
        atomic_write_json(p, doc, indent=1, newline="\n", final_newline=True)   # replaced whole, never half-written
    return {"id": provider, "admission": admit, "admission_decision": {"by": BY, "on": on}}


def main(argv: Optional[List[str]] = None) -> int:
    import argparse
    from agentic_core import owners_terminal as ot
    from agentic_core.config import StoreUnavailable
    ap = argparse.ArgumentParser(prog="source_admission", description="the Owner's dated decision admitting (or "
                                 "withdrawing) a source of the source-fetch lane, in docs/PERMITTED_USE.json")
    ap.add_argument("action", choices=("show", "admit", "withdraw"))
    ap.add_argument("provider", help="the source's PERMITTED_USE row id (e.g. retrieval_sunnah_hisn)")
    args = ap.parse_args(argv)
    try:
        if args.action != "show":
            if ot.in_an_ai_session():                               # before anything is read (as owner_records)
                print(f"Refused, and nothing was written: {ot.IN_AN_AI_SESSION}.")
                return 2
            if not ot.typed_at_a_terminal():
                print(NOT_TYPED[0].upper() + NOT_TYPED[1:] + ".")
                return 2
        now = state(args.provider)
        dec = now["admission_decision"] or {}
        print(f"{now['id']}: {now['what']}")
        print(f"  admission: {now['admission']}" + (f" (the decision of {dec.get('by')}, on {dec.get('on')})"
                                                     if isinstance(dec, dict) and dec else ""))
        if args.action == "show":
            return 0
        admit = args.action == "admit"
        try:
            typed = input(f"{'Admit' if admit else 'Withdraw'} {args.provider}, today, as the Owner's decision. Type "
                          f"the source's name again to go on: ")
        except (EOFError, KeyboardInterrupt):
            print("Refused, and nothing was written: the name was not typed again.")
            return 2
        rec = record(args.provider, admit, typed)
    except Refused as why:
        print(str(why)[0].upper() + str(why)[1:] + ".")
        return 2
    except (StoreUnavailable, OSError, ValueError) as e:
        print(f"Refused, and nothing was written: the registers cannot be read whole "
              f"({e.__class__.__name__}).")
        return 2
    print(f"Written: {rec['id']} admission {str(rec['admission']).lower()}, the decision of {BY} on "
          f"{rec['admission_decision']['on']}. {SENDS_NOTHING[_lane(rec['id'])]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
