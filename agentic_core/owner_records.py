"""THE OWNER'S RECORDS - dated records only the Owner writes, by a command on the machine (W1728, P5.21).

The children's tools open only on three conditions (agentic_core/religious_domain/approval_pack.py,
children_tools_open): sign-in on, the current approval pack approved by a scholar on the roster, and a dated release
record of the Owner's that names that pack and that approval. This module is the one writer of that record. It is run
by the Owner on the machine that holds the data, over SSH or inside the platform's container, as account recovery and
revoke_access are (the Owner's ruling of 2026-11-27):

    sudo docker exec -it workstation python -m agentic_core.owner_records children-release show
    sudo docker exec -it workstation python -m agentic_core.owner_records children-release release \\
        --attest safeguarding_lead_named=yes:2026-12-01 --attest childrens_code_read_and_registered=yes:2026-12-01 \\
        --attest learner_headings_built=yes:2026-12-01 --attest independent_safeguarding_review_done=yes:2026-12-01
    sudo docker exec -it workstation python -m agentic_core.owner_records children-release withdraw

No route, page, tester, reviewer or AI account writes a record: nothing under agentic_core imports this module (the
gate only reads the store), and no HTTP route reaches it. A release carries the Owner's own yes or no to each of the
other conditions, each dated, and nothing else: no name, address or other personal detail (a field this module does
not write is refused by the gate). A release is refused, and nothing written, unless the current pack is approved and
the answer to every condition is yes. A withdrawal is a later record of its own: the latest record for a pack decides.
The command shows what it is about to release and asks for the pack's fingerprint to be typed again; a mismatch is
refused, and so is a write when the pack or its approval moved after the fingerprint was typed. Records are
appended and never edited.

ONE WRITER FOR THE OWNER'S RECORDS. KINDS names each kind of record: where its store is, the attestations it carries
and what it binds to. W1729 (merged round M14, FU-1930) adds two kinds, each with its own fingerprint, written by the
same command: qep-optin-wording (the Owner's approval of the Quran platform's religious-data opt-in wording, bound to
the wording's fingerprint) and qep-privacy-terms-signoff (the Owner's sign-off, as publisher, of the platform's own
Privacy Policy and Terms of Use, which the production listening service waits for):

    sudo docker exec -it workstation python -m agentic_core.owner_records qep-optin-wording release \\
        --attest wording_read_whole=yes:2027-01-25 --attest solicitor_advice_taken=yes:2027-01-25
"""
from __future__ import annotations

import argparse
import datetime as _dt
import sys
import time
from typing import Any, Callable, Dict, List, Optional

BY = "the Owner's command on the machine (owner_records)"
ACTIONS = ("release", "withdraw")


class Refused(Exception):
    """A record that is not written, and why."""


def _children_subject(action: str) -> Dict[str, Any]:
    """What a children's release binds to: the current pack's fingerprint and the approval it holds now."""
    from agentic_core.religious_domain import approval_pack as ap
    st = ap.assemble()
    if action == "withdraw":
        return {"pack_hash": st["pack_hash"]}
    if st["state"] != "approved":
        raise Refused(f"the current pack ({st['pack_hash']}) is {st['state'].replace('_', ' ')}, not approved, so it "
                      f"cannot be released: {st['basis']}")
    return {"pack_hash": st["pack_hash"], "approval_at": st["decision"]["at"]}


def _children_kind() -> Dict[str, Any]:
    from agentic_core.religious_domain import approval_pack as ap
    #  the store's path is the gate's own (approval_pack._release_path), so the writer writes where the gate reads
    return {"path": ap._release_path, "record_kind": ap.RELEASE_KIND, "attestations": dict(ap.RELEASE_ATTESTATIONS),
            "subject": _children_subject}


def _wording_kind() -> Dict[str, Any]:
    """W1729 (M14, FU-1930) - the Owner's approval of the Quran platform's religious-data opt-in wording: it binds to
    the fingerprint of the words as they stand (religious_domain/consent.py reads the store; this writes it)."""
    from agentic_core.religious_domain import consent as c
    return {"path": lambda: c._path(c.APPROVAL_STORE), "record_kind": c.APPROVAL_KIND,
            "attestations": dict(c.APPROVAL_ATTESTATIONS), "fingerprint": "wording_hash",
            "subject": lambda action: {"wording_hash": c.wording_hash()}}


def _signoff_kind() -> Dict[str, Any]:
    """W1729 (M14, FU-1930) - the Owner's sign-off, as publisher, of the platform's own Privacy Policy and Terms of
    Use: the condition the reading module asks before it uses the publisher's production service."""
    from agentic_core.religious_domain import consent as c
    return {"path": lambda: c._path(c.SIGNOFF_STORE), "record_kind": c.SIGNOFF_KIND,
            "attestations": dict(c.SIGNOFF_ATTESTATIONS), "fingerprint": "subject",
            "subject": lambda action: {"subject": c.SIGNOFF_SUBJECT}}


KINDS: Dict[str, Callable[[], Dict[str, Any]]] = {
    "children-release": _children_kind,
    "qep-optin-wording": _wording_kind,               # W1729
    "qep-privacy-terms-signoff": _signoff_kind,       # W1729
}


def _day(value: Any) -> Optional[str]:
    s = str(value or "")
    try:
        return s if len(s) == 10 and _dt.date.fromisoformat(s).isoformat() == s else None
    except ValueError:
        return None


def _attestations(spec: Dict[str, str], given: Dict[str, Any], today: str) -> Dict[str, Dict[str, str]]:
    """Every condition answered yes, each with the day the Owner says it held: anything else is refused."""
    if set(given) != set(spec):
        missing, extra = sorted(set(spec) - set(given)), sorted(set(given) - set(spec))
        raise Refused("a release attests each condition and nothing else"
                      + (f"; not attested: {', '.join(missing)}" if missing else "")
                      + (f"; not a condition: {', '.join(extra)}" if extra else ""))
    out = {}
    for key in spec:
        a = given[key]
        answer = str((a or {}).get("answer") if isinstance(a, dict) else "").strip().lower()
        on = _day(a.get("on")) if isinstance(a, dict) else None
        if answer not in ("yes", "no") or not on:
            raise Refused(f"{key} is attested as yes or no with the day it held (YYYY-MM-DD)")
        if on > today:
            raise Refused(f"{key} is dated {on}, after today ({today})")
        if answer != "yes":
            raise Refused(f"{key} is answered no ({spec[key]}), so nothing is released")
        out[key] = {"answer": "yes", "on": on}
    return out


def read(kind: str) -> List[Dict[str, Any]]:
    from agentic_core.config import read_json_strict
    k = KINDS[kind]()
    p = k["path"]()
    return [r for r in (read_json_strict(p, list, expect=list) if p.exists() else []) if isinstance(r, dict)]


def record(kind: str, action: str, attestations: Optional[Dict[str, Any]] = None,
           confirmed: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Append one record of `kind`: a release with every attestation, or a withdrawal. Raises Refused, writing
    nothing, when it is not a record the gate would read as the Owner's, or, given `confirmed` (the subject the
    Owner was shown and confirmed by typing its fingerprint again), when the subject is not that one now."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    if kind not in KINDS:
        raise Refused(f"{kind!r} is not a kind of record this command writes ({', '.join(KINDS)})")
    if action not in ACTIONS:
        raise Refused(f"the action is release or withdraw, not {action!r}")
    k = KINDS[kind]()
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    subject = k["subject"](action)
    if confirmed is not None and subject != confirmed:
        raise Refused(f"the {_what(k)} changed after its fingerprint was typed again (it is "
                      f"{subject[k.get('fingerprint', 'pack_hash')]} now"
                      + (f", approved {subject.get('approval_at') or 'not'}" if "approval_at" in subject or
                         "approval_at" in confirmed else "") + "): show it again and confirm what it is now")
    rec: Dict[str, Any] = {"kind": k["record_kind"], "action": action, **subject, "at": now}
    if action == "release":
        rec["attestations"] = _attestations(k["attestations"], dict(attestations or {}), now[:10])
    elif attestations:
        raise Refused("a withdrawal carries no attestations")
    rec["by"] = BY
    p = k["path"]()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        rows = read_json_strict(p, list, expect=list) if p.exists() else []
        rows.append(rec)
        atomic_write_json(p, rows)
    return rec


def _what(k: Dict[str, Any]) -> str:
    """W1729 - what a kind's fingerprint is the fingerprint of, in the command's words."""
    return {"wording_hash": "wording", "subject": "subject"}.get(k.get("fingerprint", "pack_hash"), "pack")


def _parse_attest(items: List[str]) -> Dict[str, Dict[str, str]]:
    out = {}
    for item in items or []:
        key, _, rest = item.partition("=")
        answer, _, on = rest.partition(":")
        if not key or key in out:
            raise Refused(f"--attest {item!r} is KEY=yes:YYYY-MM-DD, once for each condition")
        out[key] = {"answer": answer, "on": on}
    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap_ = argparse.ArgumentParser(prog="python -m agentic_core.owner_records",
                                  description="The Owner's dated records, written on the machine only.")
    ap_.add_argument("kind", choices=sorted(KINDS))
    ap_.add_argument("action", choices=("show",) + ACTIONS)
    ap_.add_argument("--attest", action="append", default=[], metavar="KEY=yes:YYYY-MM-DD")
    args = ap_.parse_args(argv)
    from agentic_core.config import StoreUnavailable
    try:
        k = KINDS[args.kind]()
        if args.action == "show":
            for key, said in k["attestations"].items():
                print(f"  {key}: {said}")
            fp = k.get("fingerprint", "pack_hash")              # W1729 - each kind's own fingerprint
            for r in read(args.kind):
                print(f"{r.get('at')} {r.get('action')} {_what(k)} {r.get(fp)}")
            return 0
        given = _parse_attest(args.attest)
        subject = k["subject"](args.action)
        before = len(read(args.kind))
        try:
            fp = k.get("fingerprint", "pack_hash")              # W1729 - each kind's own fingerprint
            typed = input(f"{args.action} {args.kind} for {_what(k)} {subject[fp]}"
                          + (f" (approved {subject['approval_at']})" if subject.get("approval_at") else "")
                          + ". Type the pack's fingerprint again to go on: ")
        except (EOFError, KeyboardInterrupt):
            print("Refused, and nothing was written: the fingerprint was not typed again.")
            return 2
        if typed.strip() != subject[fp]:
            raise Refused(f"the fingerprint typed again is not the {_what(k)}'s")
        try:
            rec = record(args.kind, args.action, given or None, confirmed=subject)
        except KeyboardInterrupt:
            #  review 2 - stopped while the record was being written: the store is replaced whole or not at all, so
            #  it is read again and the Owner is told which, never told "nothing was written" when it was
            try:
                written = len(read(args.kind)) > before
            except StoreUnavailable:
                written = None
            print("Stopped while writing: " + ("the record WAS written (show lists it; withdraw undoes a release)."
                                               if written else "nothing was written." if written is False else
                                               "the store cannot be read now, so show it to see what was written."))
            return 130
    except StoreUnavailable as e:
        print(f"Refused, and nothing was written: the Owner's records cannot be read whole ({e.problem}); nothing is "
              f"read from or added to a store that cannot be read.")
        return 2
    except Refused as why:
        print(f"Refused, and nothing was written: {why}.")
        return 2
    print(f"Written: {rec['action']} of {_what(k)} {rec[fp]} at {rec['at']}, by {BY}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
