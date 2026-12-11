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

W2808 (V06, P13.8) adds two kinds the public release reads (agentic_core/holds.py: the definitions, the stores and the
reader are there; this command writes what that reader reads). "external-document" records an outside professional's
report, certificate or registration that the Owner holds: its kind, its issuer as stated, the sha256 digest of the file
kept on the Owner's machine (the file never leaves it and its path is not kept), issued and expiry. "release-manifest"
records the commit, configuration fingerprints, hold ids, audience (the public), jurisdictions, integrations, data
classes and the outside documents by digest with the holds relying on each, written by the Owner as a JSON file and
fingerprinted by holds.manifest_hash. A manifest is an ADDITIONAL refusal only: a hold is released to the public only
with its dated release, every item of the two lists signed off, AND a current manifest naming it with its documents
current; a manifest never releases what those hold. A withdrawal names the fingerprint:

    sudo docker exec -it workstation python -m agentic_core.owner_records external-document release \\
        --file /path/on/the/machine/report.pdf --doc-kind penetration-test --issuer "as the document states it" \\
        --issued 2027-02-01 --expiry 2028-01-31 --attest document_read_whole=yes:2027-02-02
    sudo docker exec -it workstation python -m agentic_core.owner_records release-manifest release \\
        --manifest /path/on/the/machine/manifest.json --attest manifest_read_whole=yes:2027-02-03
    sudo docker exec -it workstation python -m agentic_core.owner_records release-manifest withdraw --fingerprint HASH

W2808 review 2 - the provenance of these two kinds, as strong as the strongest the Owner's commands already have and
needing no outside service: the fingerprint is refused unless it is typed at a terminal (a person typing, not piped
in by another program, as rendering_fetch.typed_at_a_terminal takes the Owner's word), the store is written only where
its folder and file belong to the command's uid (as set_password and remove_account refuse another user's users
store), and holds.store_kept_by_the_owners_user reads a store only when it is a regular file owned by the reader's uid
and writable by no group or other user (the writer leaves it 0600). A record's `by` is a name, not a proof: a process
running as the platform's own user could still write the store; an Owner's signature by a key kept off the machine is
FU-2453.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import sys
import time
from typing import Any, Callable, Dict, List, Optional

from agentic_core.holds import OWNER_BY as BY    # W2808 - the one writer's name, which the release's reader checks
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


def _typed_at_a_terminal() -> bool:
    """W2808 review 2 - whether the fingerprint is answered at a terminal (a person typing), not piped in by another
    program: the rule rendering_fetch.typed_at_a_terminal applies to the Owner's word."""
    try:
        return bool(sys.stdin is not None and sys.stdin.isatty())
    except (AttributeError, ValueError, OSError):
        return False


def _kept_by_this_user(p: Any) -> None:
    """W2808 review 2 - the folder of a store of the Owner's release records, and the store when it exists, belong to
    the command's uid (as set_password refuses another user's users store, W1198); the reader asks the same of the
    store (holds.store_kept_by_the_owners_user). POSIX only: on Windows st_uid says nothing (a Windows ACL check is
    FU-2474's)."""
    import os
    if os.name != "posix":
        return
    for q in (p.parent, p):
        try:
            uid = os.lstat(q).st_uid
        except FileNotFoundError:
            continue
        except OSError as why:
            raise Refused(f"{q.name} could not be looked at ({type(why).__name__})") from None
        if uid != os.geteuid():
            raise Refused(f"{q.name} belongs to uid {uid}, not to the command's uid {os.geteuid()}: run it as the "
                          f"platform's user, as docker exec does by default")


def _withdrawn_subject(H: Any, records: Callable[[], List[Dict[str, Any]]], fp: str, given: Dict[str, Any],
                       what: str) -> Dict[str, Any]:
    """W2808 - a withdrawal names the fingerprint of a record whose latest is a release, and nothing else."""
    if set(given) != {fp} or not isinstance(given[fp], str):
        raise Refused(f"a withdrawal of a {what} names its fingerprint (--fingerprint) and nothing else")
    latest = H._latest(records(), fp)
    if given[fp] not in latest or latest[given[fp]].get("action") != "release":
        raise Refused(f"no {what} {given[fp]} is recorded and not withdrawn")
    return {fp: given[fp]}


def _manifest_subject(action: str, given: Dict[str, Any]) -> Dict[str, Any]:
    """W2808 - a release manifest: its fields checked whole, every hold one the register holds, every document it
    relies on recorded and current today; its fingerprint holds.manifest_hash."""
    from agentic_core import holds as H
    try:
        if action == "withdraw":
            return _withdrawn_subject(H, H.manifest_records, "manifest_hash", given, "release manifest")
        fields = H.manifest_fields(given)
        H.manifest_records()                                  # a store not read whole: nothing is added to it
        unknown = sorted(set(fields["holds"]) - set(H.rows()))
        if unknown:
            raise Refused(f"the holds register holds no {', '.join(unknown)}")
        docs, today = H._latest(H.document_records(), "digest"), time.strftime("%Y-%m-%d", time.gmtime())
        stale = [d["digest"] for d in fields["documents"] if not H.document_current(docs.get(d["digest"]), today)]
        if stale:
            raise Refused(f"the manifest relies on documents not recorded and current today: {', '.join(stale)}")
    except ValueError as why:
        raise Refused(str(why)) from None
    return {"manifest_hash": H.manifest_hash(fields), **fields}


def _document_subject(action: str, given: Dict[str, Any]) -> Dict[str, Any]:
    """W2808 - an outside document: its fields checked whole, not yet expired and issued by today."""
    from agentic_core import holds as H
    try:
        if action == "withdraw":
            return _withdrawn_subject(H, H.document_records, "digest", given, "document")
        fields = H.document_fields(given)
        H.document_records()                                  # a store not read whole: nothing is added to it
    except ValueError as why:
        raise Refused(str(why)) from None
    today = time.strftime("%Y-%m-%d", time.gmtime())
    if not fields["issued"] <= today <= fields["expiry"]:
        raise Refused(f"the document is not current today ({today}): issued {fields['issued']}, expiry "
                      f"{fields['expiry']}")
    return fields


def _manifest_kind() -> Dict[str, Any]:
    """W2808 (V06, P13.8) - the Owner's release manifest (see the module's words): an additional refusal only."""
    from agentic_core import holds as H
    return {"path": H.manifest_path, "record_kind": H.MANIFEST_KIND, "attestations": dict(H.MANIFEST_ATTESTATIONS),
            "fingerprint": "manifest_hash", "fields": _manifest_subject}


def _document_kind() -> Dict[str, Any]:
    """W2808 (V06, P13.8) - an outside document the Owner holds, by the digest of its file."""
    from agentic_core import holds as H
    return {"path": H.document_path, "record_kind": H.DOCUMENT_KIND, "attestations": dict(H.DOCUMENT_ATTESTATIONS),
            "fingerprint": "digest", "fields": _document_subject}


KINDS: Dict[str, Callable[[], Dict[str, Any]]] = {
    "children-release": _children_kind,
    "qep-optin-wording": _wording_kind,               # W1729
    "qep-privacy-terms-signoff": _signoff_kind,       # W1729
    "release-manifest": _manifest_kind,               # W2808
    "external-document": _document_kind,              # W2808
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
           confirmed: Optional[Dict[str, Any]] = None, fields: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Append one record of `kind`: a release with every attestation, or a withdrawal. Raises Refused, writing
    nothing, when it is not a record the gate would read as the Owner's, or, given `confirmed` (the subject the
    Owner was shown and confirmed by typing its fingerprint again), when the subject is not that one now. W2808: a
    kind whose subject the Owner states (release-manifest, external-document) takes it as `fields`; no other does."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    if kind not in KINDS:
        raise Refused(f"{kind!r} is not a kind of record this command writes ({', '.join(KINDS)})")
    if action not in ACTIONS:
        raise Refused(f"the action is release or withdraw, not {action!r}")
    k = KINDS[kind]()
    if ("fields" in k) != (fields is not None):
        raise Refused(f"a {kind} record " + ("states its subject" if "fields" in k else "states no subject of its own"))
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    subject = k["fields"](action, dict(fields)) if "fields" in k else k["subject"](action)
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
    if "fields" in k:                                   # W2808 review 2 - the store kept by the platform's user only
        _kept_by_this_user(p)
    with store_lock(p):
        if "fields" in k and p.exists():
            from agentic_core import holds as _H
            try:
                _H.store_kept_by_the_owners_user(p)
            except (OSError, ValueError) as why:
                raise Refused(f"the store is not one the release reads ({why}), so nothing is added to it") from None
        rows = read_json_strict(p, list, expect=list) if p.exists() else []
        rows.append(rec)
        atomic_write_json(p, rows)                      # a temporary file made 0600, put in place whole
    return rec


def _what(k: Dict[str, Any]) -> str:
    """W1729 - what a kind's fingerprint is the fingerprint of, in the command's words."""
    return {"wording_hash": "wording", "subject": "subject", "manifest_hash": "manifest",
            "digest": "document"}.get(k.get("fingerprint", "pack_hash"), "pack")


def _parse_attest(items: List[str]) -> Dict[str, Dict[str, str]]:
    out = {}
    for item in items or []:
        key, _, rest = item.partition("=")
        answer, _, on = rest.partition(":")
        if not key or key in out:
            raise Refused(f"--attest {item!r} is KEY=yes:YYYY-MM-DD, once for each condition")
        out[key] = {"answer": answer, "on": on}
    return out


def _stated(args: Any, k: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """W2808 - the subject the Owner states on the command line for a kind that takes one; refused for any other."""
    named = {n: getattr(args, n) for n in ("manifest", "file", "doc_kind", "issuer", "issued", "expiry", "fingerprint")
             if getattr(args, n) is not None}
    if "fields" not in k:
        if named:
            raise Refused(f"{args.kind} states no subject of its own (--{', --'.join(sorted(named))})")
        return None
    fp = k["fingerprint"]
    if args.action == "withdraw":
        if set(named) != {"fingerprint"}:
            raise Refused("a withdrawal names --fingerprint and nothing else")
        return {fp: args.fingerprint.strip()}
    if fp == "manifest_hash":
        if set(named) != {"manifest"}:
            raise Refused("a release manifest is given as --manifest FILE and nothing else")
        try:
            with open(args.manifest, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError) as why:
            raise Refused(f"the manifest file could not be read whole as JSON ({type(why).__name__})") from None
        if not isinstance(data, dict):
            raise Refused("the manifest file is one JSON object")
        return data
    if set(named) != {"file", "doc_kind", "issuer", "issued", "expiry"}:
        raise Refused("an outside document is given as --file, --doc-kind, --issuer, --issued and --expiry")
    digest = hashlib.sha256()
    try:
        with open(args.file, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                digest.update(chunk)
    except OSError as why:
        raise Refused(f"the document's file could not be read ({type(why).__name__})") from None
    return {"doc_kind": args.doc_kind, "issuer": args.issuer, "digest": digest.hexdigest(), "issued": args.issued,
            "expiry": args.expiry}


def main(argv: Optional[List[str]] = None) -> int:
    ap_ = argparse.ArgumentParser(prog="python -m agentic_core.owner_records",
                                  description="The Owner's dated records, written on the machine only.")
    ap_.add_argument("kind", choices=sorted(KINDS))
    ap_.add_argument("action", choices=("show",) + ACTIONS)
    ap_.add_argument("--attest", action="append", default=[], metavar="KEY=yes:YYYY-MM-DD")
    #  W2808 - what the Owner states for a release-manifest or an external-document (no other kind takes these)
    ap_.add_argument("--manifest", metavar="FILE", help="release-manifest release: the manifest's JSON file")
    ap_.add_argument("--file", metavar="FILE", help="external-document release: the file, read for its digest only")
    ap_.add_argument("--doc-kind")
    ap_.add_argument("--issuer")
    ap_.add_argument("--issued", metavar="YYYY-MM-DD")
    ap_.add_argument("--expiry", metavar="YYYY-MM-DD")
    ap_.add_argument("--fingerprint", help="release-manifest or external-document withdraw: the record's fingerprint")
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
        stated = _stated(args, k)                               # W2808 - None for a kind that states no subject
        subject = k["fields"](args.action, dict(stated)) if stated is not None else k["subject"](args.action)
        before = len(read(args.kind))
        if stated is not None:                                  # W2808 - the Owner reads what is recorded, whole
            print(json.dumps(subject, indent=2, sort_keys=True))
            if not _typed_at_a_terminal():                      # W2808 review 2 - typed by a person, never piped
                raise Refused("the fingerprint is typed again at a terminal by the Owner, not piped in by another "
                              "program")
        try:
            fp = k.get("fingerprint", "pack_hash")              # W1729 - each kind's own fingerprint
            typed = input(f"{args.action} {args.kind} for {_what(k)} {subject[fp]}"
                          + (f" (approved {subject['approval_at']})" if subject.get("approval_at") else "")
                          + (f". Type the {_what(k)}'s fingerprint again to go on: " if stated is not None
                             else ". Type the pack's fingerprint again to go on: "))
        except (EOFError, KeyboardInterrupt):
            print("Refused, and nothing was written: the fingerprint was not typed again.")
            return 2
        if typed.strip() != subject[fp]:
            raise Refused(f"the fingerprint typed again is not the {_what(k)}'s")
        try:
            rec = record(args.kind, args.action, given or None, confirmed=subject, fields=stated)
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
