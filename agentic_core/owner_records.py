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

G33 (merged round; W2322, P10.17) adds the kind "science-held-source": the Owner's record of a held copy of a scholarly
provider's records (OpenAlex, NCBI E-utilities, arXiv, ClinicalTrials.gov), which the second provider set reads instead
of connecting anywhere (agentic_core/science/providers/held.py), bound to the sha256 of the file the Owner put in the
data root and to the licence they read:

    python -m agentic_core.owner_records science-held-source release --provider openalex --held works.json \
        --licence "the licence as read" --attest licence_read=yes:2027-01-10 \
        --attest obtained_outside_the_platform=yes:2027-01-10

W2324 (SC13, merged round G11; P10.21) adds the kind "instrument-clearance": the Owner's Gate-4 clearance of a Science
instrument, bound to the digest of its design record and ledger (docs/instruments/NAME.json, NAME_CLAIMS.json) and to
the HIGH Change Control change that files it (scripts/instrument_record.py file NAME). It is written only here, read by
agentic_core/science/instruments.py cleared(), and withdrawn by its fingerprint like the two kinds above:

    python scripts/instrument_record.py file CUS                     # the HIGH filing; prints its change id
    python -m agentic_core.owner_records instrument-clearance release --instrument CUS --change cca-0123456789 \
        --attest design_record_read_whole=yes:2027-01-04 --attest nothing_claimed_beyond_the_ledger=yes:2027-01-04

W2802 (V03, merged round G02; P13.2) adds the kind `holdout`: the Owner's withheld holdouts with clean controls (the
operators, the selection, the commitment and the scoring are scripts/audit_mutations.py's). It is the Owner's command
ONLY, typed at their own terminal; THE AI COORDINATOR NEVER INVOKES IT, and every action refuses unless stdin is a
terminal (a pipe, a script or an AI session's shell is refused before anything is read). The seed is 32 random bytes
the command makes, printed ONCE with a recovery sheet for the Owner's password manager, and afterwards entered only
by getpass (no echo): never in argv, an environment variable, a log, the tree, the sandbox or a run record.

    python -m agentic_core.owner_records holdout new --k 1                   # the seed, the sheet, the commitment
    python -m agentic_core.owner_records holdout run --into DIR_OUTSIDE_REPO --commit C --configuration floor
    python -m agentic_core.owner_records holdout score RUN.json --into DIR_OUTSIDE_REPO --auditors SCAN.json
    python -m agentic_core.owner_records holdout burn --commitment SEED_SHA256
    python -m agentic_core.owner_records holdout seal-cases --cases CASES.json          # the review-cell holdout file
    python -m agentic_core.owner_records holdout review-cell --discipline care --cases CASES.json.sealed

`new` writes only the commitment (docs/AUDIT_HOLDOUT_COMMITMENTS.json: digests, k, pool sizes, dates, the custodian's
role), which the Owner commits before the commit to be audited. `run` checks the commitment (unburned; its commit an
ancestor of C), makes the planted backend as a tester sandbox at DIR/sandbox (W2800's isolation, the request log of
FU-2461), keeps the selected sites only AES-GCM-sealed at DIR/holdout.sealed (beside the sandbox, never in it), and
prints only the sandbox's path for the coordinator. `score` asks for the seed again and appends to
docs/AUDIT_CALIBRATION_RESULTS.json only counts and rates per KIND, exact bounds, the fingerprint, the commitment's
digest and "holdout": no site, file or text; one score per commitment and configuration. `burn` appends a burn mark;
a burned commitment is never used again. A lost seed voids its commitment: make a new one (before M48) at no other
cost.

WHAT THE TERMINAL CHECK DOES AND DOES NOT GUARANTEE (review 2, G02). It guarantees that the command's stdin (and, for
`new`, its stdout) is a terminal, so the seed is never read from, or printed into, a pipe, a file, a log or a CI job,
and that no AI agent's shell runs it (AI_SESSION_MARKERS: the environment Claude Code and other agents give every
command they run). It does NOT authenticate a person: the Owner's own terminal is a pseudo-terminal, and any process
that can open one (script, expect, python's pty) and drop those variables passes both checks; that is deliberate
tampering, which no local check stops (an Owner's key kept off the machine is FU-2453). What holds whoever passes it:
the seed is made by `new` from os.urandom, shown once on that terminal and kept nowhere afterwards (the commitment
holds only sha256 of 32 random bytes; no file, argv, environment variable, log, sandbox or run record holds the seed;
core dumps are off and the process is not dumpable while it is in memory), so the seed cannot be read back after `new`
by anyone who did not see that terminal; the selected sites exist only AES-GCM-sealed under HKDF-SHA256(seed), which
is typed only by getpass, so they stay unreadable without it (the plain plants file lives only while the sandbox is
made, and the sandbox's header names the plants by opaque ids). The planted copy itself differs from the commit at
the sites, which is why the assessors never reach the repository (launch-check) and the coordinator never invokes
this command: an agent that sees `new`'s terminal knows the seed, and that commitment must be burned. The review-cell holdout (W2803) is an Owner-custodied case file in the review set's schema, sealed the same way
and fed through the agent-run door's own run (the reviewer's run_on_set); it prints counts only and writes nothing;
the Care reviewer's second calibration run (FU-1831) stays the Owner's.

G58 (FU-2605) - THE SAME TRIPWIRE FOR EVERY KIND. Every kind's release and withdraw - children-release,
customer-import-release, qep-optin-wording, qep-privacy-terms-signoff, release-manifest, external-document,
instrument-clearance, science-held-source - refuses a process carrying an AI agent session's markers before anything is
read (refuse_an_ai_session, at the command, before the kind's store or subject is asked), as holdout does; `show` only
reads. What the terminal check
guarantees for these kinds: the fingerprint is typed again at a terminal for a kind whose subject the Owner states, and
no AI agent's shell carrying its markers writes any kind. What it does NOT guarantee, for every kind alike: that a
person typed it (a process that drops the markers and opens a pseudo-terminal passes). That is why the two kinds the
public release reads also carry the Owner's signature (G58, FU-2710): the digest the command shows is signed on the
Owner's laptop by the one key kept there (python -m agentic_core.owner_signing sign), the signature is typed back, and
agentic_core/holds.py names nothing from a release whose signature the pinned public key (docs/OWNER_SIGNING_KEY.json)
does not verify. Until the Owner pins the key (Sitting 1, FU-2453), no release of either kind can be written or read.

G124 (P18.16, decisions 2 and 15) adds the kind "outside-review": the Owner's record of an outside review's state. IVVA
prepares the questions and the packs (agentic_core/ivva/outside_review.py, scripts/dossier.py); sent, answered and
recorded are the Owner's acts only. The platform sends nothing: "sent" records that the Owner sent a pack outside the
platform, bound to the pack's digest, and is refused before every Phase 18 item is done (nothing leaves before the
product is complete); "answered" records the sha256 of the answer the Owner holds; "recorded" one question's outcome
and the Owner's own summary, never the professional's text or name. A record names no person (no field takes one):

    python -m agentic_core.owner_records outside-review release --state sent --pack pack-solicitor \\
        --pack-digest SHA256 --attest the_owners_own_act=yes:2027-02-01 \\
        --attest no_word_names_a_person=yes:2027-02-01
    python -m agentic_core.owner_records outside-review release --state answered --pack pack-solicitor \\
        --answer-file /path/on/the/machine/answer.pdf --attest the_owners_own_act=yes:2027-03-01 \\
        --attest no_word_names_a_person=yes:2027-03-01
    python -m agentic_core.owner_records outside-review release --state recorded --request Q-uk-dp-dpia \\
        --outcome resolved-by-professional --summary "the Owner's words" --attest the_owners_own_act=yes:2027-03-02 \\
        --attest no_word_names_a_person=yes:2027-03-02

G136a (FU-3135) adds the kind "owner-own-accounts": the Owner's dated record naming the Owner's own accounts, each by its
account id once it exists (agentic_core/auth/owner_accounts.py), which the core's gate reads beside the configured
owner's name. Its release and withdraw carry the same tripwire as every kind above: the command refuses a process
carrying an AI agent session's markers before the kind's store or subject is asked; `show` only reads.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import sys
import time
from typing import Any, Callable, Dict, List, Optional

from agentic_core import owners_terminal as _ot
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
    program: the rule rendering_fetch.typed_at_a_terminal applies to the Owner's word (agentic_core/owners_terminal)."""
    return _ot.typed_at_a_terminal()


def _kept_by_this_user(p: Any) -> None:
    """W2808 review 2 - the folder of a store of the Owner's release records, and the store when it exists, belong to
    the command's uid (as set_password refuses another user's users store, W1198); the reader asks the same of the
    store (holds.store_kept_by_the_owners_user). On Windows st_uid says nothing, so the owner SID and the DACL are
    asked instead (G58, FU-2474: holds.windows_store_refusal)."""
    import os
    if os.name != "posix":                              # G58 (FU-2474) - on Windows, the owner SID and the DACL
        from agentic_core import holds as _H
        for q in (p.parent, p):
            if q.exists():
                why = _H.windows_store_refusal(q)
                if why:
                    raise Refused(why)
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
        #  G123 - besides the register's holds, a manifest may name the un-held core (holds.CORE_SCOPE): the one more
        #  thing the core's gate asks before an account opens it; it releases no hold
        unknown = sorted(set(fields["holds"]) - set(H.rows()) - {H.CORE_SCOPE})
        if unknown:
            raise Refused(f"the holds register holds no {', '.join(unknown)}")
        short = H.manifest_data_refusals(fields)              # G182 (FU-3487) - every class kept is named, or refused
        if short:
            raise Refused("; ".join(short))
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


def _clearance_subject(action: str, given: Dict[str, Any]) -> Dict[str, Any]:
    """W2324 (SC13, merged round G11; P10.21) - the Owner's Gate-4 clearance of a Science instrument: bound to the
    digest of its design record and ledger as they are now, and to the Change Control change that is its HIGH filing.
    A record that does not read whole, or a change that is not its filing, is refused and nothing is written; so is a
    filing the Board rejected, one withdrawn, or one superseded by a later filing (G11 follow-up): the Owner files
    again (scripts/instrument_record.py file NAME) and clears that filing if they still want to."""
    from agentic_core import holds as H
    from agentic_core.science import instruments as I
    if action == "withdraw":
        return _withdrawn_subject(H, I.clearance_records, "design_digest", given, "instrument clearance")
    try:
        fields = I.clearance_fields(given)
        digest = I.design_digest(fields["instrument"])
        I.clearance_records()                                # a store not read whole: nothing is added to it
    except ValueError as why:
        raise Refused(str(why)) from None
    why = I.change_problem(fields["change"], fields["instrument"], digest)
    if why:
        raise Refused(f"this change cannot carry the clearance: {why}. Nothing was written")
    return {"design_digest": digest, **fields}


def _clearance_kind() -> Dict[str, Any]:
    """W2324 (SC13) - the Owner's Gate-4 clearance of a Science instrument (agentic_core/science/instruments.py)."""
    from agentic_core.science import instruments as I
    return {"path": I.clearance_path, "record_kind": I.CLEARANCE_KIND,
            "attestations": dict(I.CLEARANCE_ATTESTATIONS), "fingerprint": "design_digest",
            "fields": _clearance_subject}


def _held_subject(action: str, given: Dict[str, Any]) -> Dict[str, Any]:
    """G33 (W2322, P10.17 clause 1) - the Owner's record of a held copy of a scholarly provider's records: bound to the
    sha256 of the file's bytes as they are in the data root now (science/held/<provider>/<file>), with the provider,
    the file's name and the licence the Owner read. Nothing is fetched: the Owner obtained the copy outside the
    platform and put it there."""
    from agentic_core import holds as H
    from agentic_core.science.providers import held as hp
    if action == "withdraw":
        return _withdrawn_subject(H, hp.records, hp.HELD_FP, given, "held copy")
    try:
        return hp.subject(action, given)
    except ValueError as why:
        raise Refused(str(why)) from None


def _held_kind() -> Dict[str, Any]:
    """G33 (W2322) - a held copy of a scholarly provider's records (agentic_core/science/providers/held.py)."""
    from agentic_core.science.providers import held as hp
    return {"path": hp.store_path, "record_kind": hp.HELD_KIND, "attestations": dict(hp.HELD_ATTESTATIONS),
            "fingerprint": hp.HELD_FP, "fields": _held_subject}


def _customer_import_kind() -> Dict[str, Any]:
    """W3129 (merged round G08; P16.26, OD-B12 as the Owner ruled it on 11 Dec 2026, decision C28) - the Owner's dated
    customer-import release: every condition before a real customer's records are imported, the signed
    controller-processor contract that UK GDPR Art 28 requires among them. agentic_core/migration/mandate.py reads the
    store (real_import_refusal); this command alone writes it, and no round or AI does."""
    from agentic_core.migration import mandate as m
    return {"path": m.release_path, "record_kind": m.RELEASE_KIND, "attestations": dict(m.RELEASE_ATTESTATIONS),
            "fingerprint": "subject", "subject": lambda action: {"subject": "P16.26 real customer records imported"}}


def _outside_review_subject(action: str, given: Dict[str, Any]) -> Dict[str, Any]:
    """G124 (P18.16, decision 15) - a state of an outside review, the Owner's act only: sent (the Owner sent the pack
    OUTSIDE the platform, bound to its digest; refused before the product is complete, so nothing leaves), answered
    (the sha256 of the answer the Owner holds; the file never enters the platform) or recorded (one question's outcome
    and the Owner's own summary; never the professional's text or name). agentic_core/ivva/outside_review.py checks it
    whole (state_fields) and reads the store; this command alone writes it, and no job running as a service identity,
    IVVA's among them, ever does (record() refuses it)."""
    from agentic_core import holds as H
    from agentic_core.ivva import outside_review as OR
    if action == "withdraw":
        return _withdrawn_subject(H, OR.state_records, OR.FINGERPRINT, given, "outside-review state")
    try:
        return OR.state_fields(given)
    except (ValueError, OR.NotRead) as why:
        raise Refused(str(why)) from None


def _outside_review_kind() -> Dict[str, Any]:
    """G124 (P18.16) - the Owner's record of an outside review's state (sent, answered, recorded)."""
    from agentic_core.ivva import outside_review as OR
    return {"path": OR.store_path, "record_kind": OR.RECORD_KIND, "attestations": dict(OR.ATTESTATIONS),
            "fingerprint": OR.FINGERPRINT, "fields": _outside_review_subject}


def _owner_accounts_subject(action: str, given: Dict[str, Any]) -> Dict[str, Any]:
    """G136a (FU-3135) - the Owner's own accounts, which the core's gate does not ask (agentic_core/auth/
    owner_accounts.py checks the fields whole and reads the store; this command alone writes it)."""
    from agentic_core import holds as H
    from agentic_core.auth import owner_accounts as OA
    try:
        if action == "withdraw":
            return _withdrawn_subject(H, OA.records, OA.FINGERPRINT, given, "record of the Owner's own accounts")
        f = OA.fields(given)
        OA.records()                                          # a store not read whole: nothing is added to it
    except ValueError as why:
        raise Refused(str(why)) from None
    return {OA.FINGERPRINT: OA.digest(f), **f}


def _owner_accounts_kind() -> Dict[str, Any]:
    """G136a (FU-3135) - the Owner's dated record naming the Owner's own accounts (by account id once made)."""
    from agentic_core.auth import owner_accounts as OA
    return {"path": OA.store_path, "record_kind": OA.RECORD_KIND, "attestations": dict(OA.ATTESTATIONS),
            "fingerprint": OA.FINGERPRINT, "fields": _owner_accounts_subject}


KINDS: Dict[str, Callable[[], Dict[str, Any]]] = {
    "children-release": _children_kind,
    "customer-import-release": _customer_import_kind,  # W3129 (P16.26; C28)
    "qep-optin-wording": _wording_kind,               # W1729
    "qep-privacy-terms-signoff": _signoff_kind,       # W1729
    "release-manifest": _manifest_kind,               # W2808
    "external-document": _document_kind,              # W2808
    "instrument-clearance": _clearance_kind,          # W2324 (SC13, G11)
    "science-held-source": _held_kind,                # G33 (W2322, P10.17)
    "outside-review": _outside_review_kind,           # G124 (P18.16): sent, answered, recorded - the Owner's acts
    "owner-own-accounts": _owner_accounts_kind,       # G136a (FU-3135): the Owner's own accounts, for the core's gate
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


#  G58 (FU-2710) - the kinds the public release reads carry the Owner's signature over their canonical fields, by the
#  one key held on the Owner's laptop (agentic_core/owner_signing.py; holds.py verifies it): a release of either is
#  refused unless it carries a signature the pinned key verifies; a withdrawal may carry one (it only holds back)
SIGNED_KINDS = ("release-manifest", "external-document")


def refuse_an_ai_session() -> None:
    """G58 (FU-2605) - every kind's release and withdraw is the Owner's act at their own terminal: the command (main)
    refuses a process carrying an AI agent session's markers before anything is read, as holdout is refused (a
    pseudo-terminal in an agent's shell passes the terminal check, so the markers are asked as well)."""
    if in_an_ai_session():
        raise Refused(IN_AN_AI_SESSION)


def prepared(kind: str, action: str, attestations: Optional[Dict[str, Any]] = None,
             confirmed: Optional[Dict[str, Any]] = None, fields: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The record as it will be written, but its time and writer (and, for a signed kind, its signature): what the
    Owner signs (owner_signing.signing_digest of it). Raises Refused as record() does."""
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
    rec: Dict[str, Any] = {"kind": k["record_kind"], "action": action, **subject}
    if action == "release":
        rec["attestations"] = _attestations(k["attestations"], dict(attestations or {}), now[:10])
    elif attestations:
        raise Refused("a withdrawal carries no attestations")
    return rec


def record(kind: str, action: str, attestations: Optional[Dict[str, Any]] = None,
           confirmed: Optional[Dict[str, Any]] = None, fields: Optional[Dict[str, Any]] = None,
           signature: Optional[str] = None) -> Dict[str, Any]:
    """Append one record of `kind`: a release with every attestation, or a withdrawal. Raises Refused, writing
    nothing, when it is not a record the gate would read as the Owner's, or, given `confirmed` (the subject the
    Owner was shown and confirmed by typing its fingerprint again), when the subject is not that one now. W2808: a
    kind whose subject the Owner states (release-manifest, external-document) takes it as `fields`; no other does.
    G58: refused in an AI agent's session (FU-2605); a release of a SIGNED_KINDS kind carries the Owner's signature
    over the record's canonical fields, which the pinned key verifies (FU-2710). The AI-session refusal is the command's
    (main, before anything is read: FU-2605); this function is what the command calls, and what the guards drive."""
    from pathlib import Path
    from agentic_core import owner_signing, owner_stores
    from agentic_core.auth import entity_service as _es111
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    if _es111.acting() is not None:                     # G111 - never while a job runs as a service identity
        raise Refused(_es111.DECIDE_REFUSAL)
    body = prepared(kind, action, attestations, confirmed, fields)
    k = KINDS[kind]()
    #  W3528 - a release is written only where owner_stores says this kind is kept, so no snapshot, bundle or backup can bring
    #  an older copy of it back over a withdrawal. A withdrawal is always written
    if action == "release" and (kind not in owner_stores.PATHS or owner_stores.path_of(kind) != Path(k["path"]())):
        raise Refused(f"where a {kind} record is kept is not in agentic_core/owner_stores.py, so a restore could bring an "
                      "older copy back over a withdrawal; nothing was written")
    if signature is not None:
        if kind not in SIGNED_KINDS:
            raise Refused(f"a {kind} record carries no signature")
        body["signature"] = str(signature).strip().lower()
    if kind in SIGNED_KINDS and (action == "release" or "signature" in body) \
            and not owner_signing.verify_record(body):
        raise Refused("the signature is not the Owner's pinned key's over this record ("
                      + ("no key is pinned yet: " + owner_signing.NOT_PINNED if owner_signing.pinned_key() is None
                         else f"sign the digest {owner_signing.signing_digest(body)} on the Owner's laptop") + ")")
    rec: Dict[str, Any] = {**body, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "by": BY}
    if "signature" in rec:                              # the signature last, as the reader reads it
        rec["signature"] = rec.pop("signature")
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
            "digest": "document", "design_digest": "design record", "held_digest": "held copy",
            "state_digest": "outside-review state"}.get(k.get("fingerprint", "pack_hash"), "pack")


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
    named = {n: getattr(args, n, None) for n in ("manifest", "file", "doc_kind", "issuer", "issued", "expiry",
                                                 "fingerprint", "instrument", "change", "provider", "held",
                                                 "licence", "state", "pack", "pack_digest", "answer_file",
                                                 "request", "outcome", "summary", "account")
             if getattr(args, n, None) is not None}
    if "fields" not in k:
        if named:
            raise Refused(f"{args.kind} states no subject of its own (--{', --'.join(sorted(named))})")
        return None
    fp = k["fingerprint"]
    if args.action == "withdraw":
        if set(named) != {"fingerprint"}:
            raise Refused("a withdrawal names --fingerprint and nothing else")
        return {fp: args.fingerprint.strip()}
    if fp == "accounts_digest":                                  # G136a (FU-3135) - the Owner's own accounts
        if set(named) != {"account"}:
            raise Refused("the Owner's own accounts are given as --account NAME=ACCOUNT_ID (an account that exists) "
                          "or --account NAME (one about to be made), once each, and nothing else")
        return {"accounts": [{"username": a.split("=", 1)[0].strip(),
                              "user_id": a.split("=", 1)[1].strip() if "=" in a else ""} for a in args.account]}
    if fp == "state_digest":                                     # G124 - an outside review's state
        want = {"sent": {"state", "pack", "pack_digest"}, "answered": {"state", "pack", "answer_file"},
                "recorded": {"state", "request", "outcome", "summary"}}.get(str(args.state or ""))
        if want is None or set(named) != want:
            raise Refused("an outside-review state is --state sent --pack PACK --pack-digest SHA256, --state answered "
                          "--pack PACK --answer-file FILE (read for its digest only), or --state recorded --request "
                          "QUESTION --outcome WORD --summary WORDS, and nothing else")
        out = {k: str(named[k]).strip() for k in want if k != "answer_file"}
        if "answer_file" in want:
            digest = hashlib.sha256()
            try:
                with open(args.answer_file, "rb") as fh:
                    for chunk in iter(lambda: fh.read(1 << 20), b""):
                        digest.update(chunk)
            except OSError as why:
                raise Refused(f"the answer's file could not be read ({type(why).__name__})") from None
            out["document_digest"] = digest.hexdigest()
        return out
    if fp == "held_digest":                                      # G33 (W2322) - a held copy, by its file
        if set(named) != {"provider", "held", "licence"}:
            raise Refused("a held copy is given as --provider NAME, --held FILE and --licence WORDS and nothing else")
        return {"provider": args.provider.strip(), "file": args.held.strip(), "licence": args.licence.strip()}
    if fp == "design_digest":                                    # W2324 (SC13) - the instrument and its filing
        if set(named) != {"instrument", "change"}:
            raise Refused("an instrument clearance is given as --instrument NAME and --change CCA-ID and nothing else")
        return {"instrument": args.instrument.strip(), "change": args.change.strip()}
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


# ── W2802 (V03, merged round G02; P13.2) - THE OWNER'S HOLDOUTS ───────────────────────────────────────────────────────
HOLDOUT_ACTIONS = ("new", "run", "score", "burn", "seal-cases", "review-cell", "replay")
#  review 2 (G07; FU-2625) - what a sealed case file is for: its associated data says so, so a review-cell file never
#  opens as a replay case and the reverse
SEAL_PURPOSES = ("review-cell", "replay")
NOT_A_TERMINAL = ("the holdout command is the Owner's, typed at their own terminal: stdin is not a terminal (a pipe, a "
                  "script or an AI session), so nothing was read or written")
#  Review 2 (G02) - the AI agent session's markers and the refusal they give live in agentic_core/owners_terminal.py,
#  which only reads the process (so a tool asking the question need not import this writer); named here as before.
AI_SESSION_MARKERS = _ot.AI_SESSION_MARKERS
IN_AN_AI_SESSION = _ot.IN_AN_AI_SESSION
in_an_ai_session = _ot.in_an_ai_session


def _repo() -> Any:
    from pathlib import Path
    return Path(__file__).resolve().parents[1]


def _mods():
    import sys as _sys
    root = str(_repo())
    if root not in _sys.path:
        _sys.path.insert(0, root)
    from scripts import audit_calibration as ac, audit_mutations as am
    return ac, am


def _prints_to_a_terminal() -> bool:
    """Review 1 (G02): `holdout new` prints the seed, so its stdout too is a terminal, never a pipe, a log or a file."""
    return _ot.prints_to_a_terminal()


def _no_core_dumps() -> None:
    """Review 1 (G02): while the seed is in memory, this process writes no core dump and (Linux) is not dumpable, so
    a crash file or another process of the same user reading /proc/PID/mem does not get it. Best effort."""
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    except (ImportError, ValueError, OSError):
        pass
    if sys.platform.startswith("linux"):
        try:
            import ctypes
            ctypes.CDLL(None, use_errno=True).prctl(4, 0, 0, 0, 0)          # PR_SET_DUMPABLE, 0
        except (OSError, AttributeError):
            pass


def _read_seed() -> bytes:
    """The seed, by getpass at a terminal only: 64 hex digits."""
    import getpass
    if not _typed_at_a_terminal():
        raise Refused(NOT_A_TERMINAL)
    said = getpass.getpass("The holdout seed (64 hex digits; not shown): ").strip().lower()
    try:
        seed = bytes.fromhex(said)
    except ValueError:
        seed = b""
    if len(seed) != 32:
        raise Refused("the seed is the 64 hex digits of the recovery sheet")
    return seed


def _outside_repo(path: Any) -> Any:
    from pathlib import Path
    p = Path(path).resolve()
    if p == _repo() or _repo() in p.parents:
        raise Refused("a holdout's folder is outside the repository (the holdout never enters it until burned)")
    return p


def _commitments(am: Any) -> Dict[str, Any]:
    doc = am.load_commitments() if am.COMMITMENTS.exists() else {"commitments": [], "burned": []}
    bad = am.validate_commitments(doc)
    if bad:
        raise Refused("the commitments file is not whole: " + "; ".join(bad))
    return doc


def _write_commitments(am: Any, doc: Dict[str, Any]) -> None:
    bad = am.validate_commitments(doc)
    if bad:
        raise Refused("; ".join(bad))
    am.COMMITMENTS.write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8", newline="\n")


def _found(am: Any, seed: bytes) -> Dict[str, Any]:
    try:
        return am.find_commitment(_commitments(am), seed)
    except ValueError as why:
        raise Refused(str(why)) from None


def _usable(am: Any, doc: Dict[str, Any], seed: bytes, audited: str) -> Dict[str, Any]:
    try:
        c = am.find_commitment(doc, seed)
    except ValueError as why:
        raise Refused(str(why)) from None
    if am.burned(doc, c, _repo()):
        raise Refused("this commitment is burned: a burned commitment is never used again (make a new one)")
    why = am.ancestor_refusal(c, audited, _repo())
    if why:
        raise Refused(why)
    return c


def holdout(action: str, args: Any, out: Callable[[str], None] = print) -> Dict[str, Any]:
    """One holdout action (see the module's words). Raises Refused, writing nothing, when it may not be done."""
    import os
    from pathlib import Path
    if action not in HOLDOUT_ACTIONS:
        raise Refused(f"the holdout action is one of {', '.join(HOLDOUT_ACTIONS)}")
    if not _typed_at_a_terminal():
        raise Refused(NOT_A_TERMINAL)
    if in_an_ai_session():                      # review 2 (G02): a pty in an agent's shell passes the terminal check
        raise Refused(IN_AN_AI_SESSION)
    ac, am = _mods()
    today = time.strftime("%Y-%m-%d", time.gmtime())
    if action == "new":
        if not _prints_to_a_terminal():
            raise Refused("the recovery sheet is printed to the Owner's terminal only: stdout is not a terminal (a "
                          "pipe or a file would keep the seed), so nothing was made")
        import subprocess
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=_repo(), capture_output=True, text=True,
                              timeout=60).stdout.strip()
        doc = _commitments(am)
        seed = os.urandom(32)
        try:
            c = am.commitment(seed, int(args.k), am.pools(am.enumerate_sites(head, _repo())), today, _repo())
        except ValueError as why:
            raise Refused(str(why)) from None
        doc.setdefault("commitments", []).append(c)
        doc.setdefault("burned", [])
        _write_commitments(am, doc)
        out("THE HOLDOUT RECOVERY SHEET - print it or keep it in your password manager; never paste it into an AI "
            "session or a file in the repository.")
        out(f"  seed:       {seed.hex()}")
        out(f"  commitment: {c['seed_sha256']}  (k {c['k']}, made {c['made_on']})")
        out("Written: the commitment only. Commit docs/AUDIT_HOLDOUT_COMMITMENTS.json before the commit to be audited.")
        return {"commitment": c["seed_sha256"]}
    if action == "burn":
        doc = _commitments(am)
        sha = str(args.commitment or "").strip().lower()
        if not any(c.get("seed_sha256") == sha for c in doc.get("commitments") or []):
            raise Refused("no commitment has that digest")
        if any(b.get("seed_sha256") == sha for b in doc.get("burned") or []):
            raise Refused("that commitment is already burned")
        doc.setdefault("burned", []).append({"seed_sha256": sha, "burned_on": today})
        _write_commitments(am, doc)
        out(f"Burned: {sha} on {today}; it is never used again.")
        return {"burned": sha}
    if action == "seal-cases":
        purpose = getattr(args, "purpose", None) or "review-cell"
        if purpose not in SEAL_PURPOSES:
            raise Refused(f"--purpose is one of {', '.join(SEAL_PURPOSES)}")
        seed = _read_seed()
        c = _found(am, seed)
        src = Path(args.cases)
        _outside_repo(src)
        plain = src.read_bytes()
        if purpose == "replay":                 # review 2 (G07): one held-out replay case, read whole before sealing
            from agentic_core.sandbox import replay as _rp
            try:
                case = json.loads(plain.decode("utf-8"))
                _rp.check_case(case)
            except (ValueError, _rp.Refused) as why:
                raise Refused(f"the replay case is not whole ({why})") from None
            if case.get("held_out") is not True:
                raise Refused("a sealed replay case says it is held out (\"held_out\": true)")
            if case["id"] in {x["id"] for x in _rp.read_set()["cases"]}:   # the set is whole, and this is not in it
                raise Refused("the held-out case's id is a case of the tracked set")
        label = ("replay-case:" if purpose == "replay" else "review-cell:") + am.commitment_digest(c)
        sealed = am.seal_bytes(seed, plain, label)
        dst = src.with_name(src.name + ".sealed")
        dst.write_bytes(sealed)
        os.chmod(dst, 0o600)
        if purpose == "replay":                 # recorded before the plain file goes, so a refusal loses nothing
            try:
                _rp.record_sealed(am.commitment_digest(c), hashlib.sha256(sealed).hexdigest(), today)
            except (_rp.Refused, OSError, ValueError) as why:
                dst.unlink()
                raise Refused(f"the sealed case's digest could not be recorded ({why}); the plain file is kept") from None
        src.unlink()
        if purpose == "replay":
            out(f"Sealed: {dst} (the plain file was removed). Its digest is recorded in docs/REPLAY_SET.json; commit "
                "that file. Keep the sealed file outside the repository.")
        else:
            out(f"Sealed: {dst} (the plain file was removed).")
        return {"sealed": str(dst)}
    if action == "replay":
        return _replay_held_out(am, args, out)
    if action == "review-cell":
        return _review_cell(am, args, out)
    seed = _read_seed()
    doc = _commitments(am)
    into = _outside_repo(args.into)
    if action == "run":
        import subprocess
        commit = subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"{args.commit}^{{commit}}"], cwd=_repo(),
                                capture_output=True, text=True, timeout=60).stdout.strip()
        if len(commit) != 40:
            raise Refused("--commit names a commit of this repository")
        c = _usable(am, doc, seed, commit)
        try:
            plan = am.select(seed, commit, am.enumerate_sites(commit, _repo()), int(c["k"]))
        except ValueError as why:
            raise Refused(str(why)) from None
        from scripts import tester_sandbox as sb
        try:                                    # review 1 (G02): the root is checked before the plain sites are written
            sb.check_root(into / "sandbox", None, _repo())
        except sb.Refused as why:
            raise Refused(str(why)) from None
        into.mkdir(parents=True, exist_ok=True)
        plain = into / ".holdout-plants.json"
        fd = os.open(plain, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(am.plants_of(plan), fh)
        try:
            try:
                sb.make(into / "sandbox", 0, args.configuration, commit=commit, plants=plain, repo=_repo())
            except sb.Refused as why:
                raise Refused(str(why)) from None
        finally:
            plain.unlink(missing_ok=True)
        sealed = into / "holdout.sealed"
        sealed.write_bytes(am.seal_bytes(seed, json.dumps(plan).encode("utf-8"), am.commitment_digest(c)))
        os.chmod(sealed, 0o600)
        out(str((into / "sandbox").resolve()))
        return {"sandbox": str((into / "sandbox").resolve())}
    #  score
    rec = json.loads(Path(args.record).read_text(encoding="utf-8"))
    measured = str(rec.get("measured_commit") or "")
    c = _usable(am, doc, seed, measured)
    fp = rec.get("fingerprint")
    if not isinstance(fp, dict) or ac.fingerprint_digest(fp) != fp.get("digest"):
        raise Refused("the run record is not sealed (python scripts/audit_calibration.py seal RUN.json)")
    if rec.get("calibration") or rec.get("counted"):
        raise Refused("a holdout is scored on the assessor's holdout run, never on a calibration or a counted run")
    results = json.loads(ac.RESULTS.read_text(encoding="utf-8"))
    dig = am.commitment_digest(c)
    if any(r.get("kind") == am.RESULT_KIND and r.get("commitment_sha256") == dig
           and r.get("configuration") == rec.get("configuration") for r in results):
        raise Refused("this commitment is already scored for this configuration: a second counted use is refused")
    try:
        plan = json.loads(am.open_bytes(seed, (into / "holdout.sealed").read_bytes(), dig).decode("utf-8"))
    except (OSError, ValueError) as why:
        raise Refused(f"the sealed sites could not be opened ({why})") from None
    if plan.get("commit") != measured:
        raise Refused("the run measured another commit than the holdout was planted on")
    scored = am.score_holdout(rec, plan)
    if results and today < max(str(r.get("date")) for r in results):
        raise Refused("today is before the last entry's date")
    entry = {"date": today, **scored, "commitment_sha256": dig, "configuration": rec.get("configuration"),
             "measured_commit": measured, "fingerprint": fp, "counted": False}
    if getattr(args, "auditors", None):             # G120b (P18.13): the scan of the run's auditors; E5 is refused without it
        from scripts import audit_auditors as aa
        scan = json.loads(Path(args.auditors).read_text(encoding="utf-8"))
        bad = aa.scan_problems(scan, "calibration", measured, work=aa.work_digest(rec), run_id=rec.get("run_id"))
        if bad:
            raise Refused("; ".join(bad))
        entry.update(auditors=scan, run_id=rec.get("run_id"))
    if ac.model_ids_in(entry):
        raise Refused("the entry would name a model")
    ac.RESULTS.write_bytes(ac.dump(list(results) + [entry]).encode())
    out(json.dumps({k: v for k, v in entry.items() if k not in ("fingerprint", "auditors")}, indent=1))
    return entry


def _review_cell(am: Any, args: Any, out: Callable[[str], None]) -> Dict[str, Any]:
    """W2803 - the review-cell holdout: the Owner's sealed case file, run through the agent-run door's own run (the
    reviewer module's run_on_set, which POST /api/v1/review/calibration/agent-run calls), refused as the door refuses
    a floor answer or two models, scored with the Owner's bar. Counts only are printed; nothing is written."""
    import asyncio
    import importlib
    from pathlib import Path
    from agentic_core.api import _review_calibration as cal
    if args.discipline not in cal.SHOWN_BY:
        raise Refused(f"no reviewer agent for {args.discipline!r}")
    seed = _read_seed()
    c = _found(am, seed)
    src = _outside_repo(args.cases)
    try:
        the_set = json.loads(am.open_bytes(seed, Path(src).read_bytes(), "review-cell:" + am.commitment_digest(c)))
    except (OSError, ValueError) as why:
        raise Refused(f"the sealed case file could not be opened ({why})") from None
    got = asyncio.run(importlib.import_module(cal.SHOWN_BY[args.discipline]).run_on_set(the_set))
    if got.get("floor_answered") or got.get("refused_by_gate") or len(got.get("models") or []) != 1:
        raise Refused("not scored: as the agent-run door refuses, a case the floor answered or the gate refused, or "
                      "two models, is no review")
    s = cal.score(the_set.get("cases") or [], got.get("flags") or {})
    said = {k: s[k] for k in ("planted_cases", "caught", "clean_cases", "false_alarms", "meets_bar", "bar")}
    out(json.dumps({"door": cal.AGENT_DOOR, "holdout": True, **said}, indent=1))
    return said


def _replay_held_out(am: Any, args: Any, out: Callable[[str], None]) -> Dict[str, Any]:
    """Review 2 (G07; FU-2625) - one sealed held-out replay case, opened with the Owner's seed at their own terminal
    and replayed by agentic_core.sandbox.replay.run_held_out (which refuses any other process too). The terminal is
    shown the measures and the outcome's words only; nothing names the case."""
    from pathlib import Path
    from agentic_core.sandbox import replay as rp, runner
    from agentic_core.ai import transcript_client as tc
    seed = _read_seed()
    doc = _commitments(am)
    c = _found(am, seed)
    if am.burned(doc, c, _repo()):
        raise Refused("this commitment is burned: a burned commitment is never used again (make a new one)")
    src = _outside_repo(args.cases)
    try:
        sealed = Path(src).read_bytes()
        case = json.loads(am.open_bytes(seed, sealed, "replay-case:" + am.commitment_digest(c)).decode("utf-8"))
    except (OSError, ValueError) as why:
        raise Refused(f"the sealed replay case could not be opened ({why})") from None
    transcript = None
    if args.transcript:
        try:
            transcript = json.loads(Path(args.transcript).read_text(encoding="utf-8"))
        except (OSError, ValueError) as why:
            raise Refused(f"the transcript could not be read whole ({type(why).__name__})") from None
    try:
        rec = rp.run_held_out(case, sealed_sha256=hashlib.sha256(sealed).hexdigest(), role=args.role,
                              hypothesis=args.hypothesis or "", baseline=args.baseline or "",
                              control=args.control or "", transcript=transcript)
    except (rp.Refused, runner.Refused, tc.Refused) as why:
        raise Refused(str(why)) from None
    said = {"run_id": rec["run_id"], "result_digest": rec["result_digest"], "outcome": rec["outcome"],
            "measures": {k: v["said"] for k, v in rec["measures"].items()}}
    out(json.dumps(said, indent=1))
    return said


def holdout_main(argv: List[str]) -> int:
    ap_ = argparse.ArgumentParser(prog="python -m agentic_core.owner_records holdout",
                                  description="The Owner's withheld holdouts (W2802), typed at their own terminal only.")
    ap_.add_argument("action", choices=HOLDOUT_ACTIONS)
    ap_.add_argument("record", nargs="?", help="score: the sealed holdout run record")
    ap_.add_argument("--auditors", help="score: the scan of the run's auditors (scripts/audit_auditors.py scan)")
    ap_.add_argument("--k", type=int, default=1)
    ap_.add_argument("--into")
    ap_.add_argument("--commit")
    ap_.add_argument("--configuration", choices=("floor", "local_model"), default="floor")
    ap_.add_argument("--commitment")
    ap_.add_argument("--cases")
    ap_.add_argument("--discipline", default="care")
    #  review 2 (G07; FU-2625) - a sealed held-out replay case
    ap_.add_argument("--purpose", choices=SEAL_PURPOSES, default="review-cell",
                     help="seal-cases: what the case file is for (replay: one held-out replay case)")
    ap_.add_argument("--role", choices=("native floor", "recorded transcript"), default="native floor")
    ap_.add_argument("--transcript", help="replay: a recorded transcript (JSON)")
    ap_.add_argument("--hypothesis")
    ap_.add_argument("--baseline")
    ap_.add_argument("--control")
    args = ap_.parse_args(argv)
    if _typed_at_a_terminal():
        _no_core_dumps()                                            # the Owner's own run only (review 1, G02)
    try:
        if args.action in ("run", "score") and not args.into:
            raise Refused("--into names the holdout's folder outside the repository")
        if args.action == "run" and not args.commit:
            raise Refused("--commit names the commit to audit")
        if args.action == "score" and not args.record:
            raise Refused("score names the sealed run record")
        if args.action == "score":
            #  G183 - asked before the seed is typed. A commitment is scored once, so a score without the scan would use it up
            #  and still never count as E5
            if not args.auditors:
                raise Refused("--auditors names the scan of this run's auditors (python scripts/audit_auditors.py scan): a "
                              "commitment is scored once, and a score without its scan never counts")
            for what, f in (("the sealed run record", args.record), ("the scan", args.auditors)):
                try:
                    json.loads(open(f, encoding="utf-8").read())
                except OSError:
                    raise Refused(f"{what} is not there ({f})") from None
                except ValueError:
                    raise Refused(f"{what} is not a whole JSON record ({f})") from None
            if not os.path.isfile(os.path.join(args.into, "holdout.sealed")):
                raise Refused("--into is not the folder this holdout was run in: it holds no holdout.sealed")
        if args.action in ("seal-cases", "review-cell", "replay") and not args.cases:
            raise Refused("--cases names the case file")
        holdout(args.action, args)
    except Refused as why:
        print(f"Refused, and nothing was written: {why}.")
        return 2
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["holdout"]:                                     # W2802 - the Owner's holdouts
        return holdout_main(argv[1:])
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
    #  W2324 (SC13) - what the Owner states for an instrument-clearance release (no other kind takes these)
    ap_.add_argument("--instrument", help="instrument-clearance release: the design record's name (docs/instruments/)")
    ap_.add_argument("--change", help="instrument-clearance release: its Change Control filing (cca-...)")
    #  G33 (W2322) - what the Owner states for a science-held-source release (no other kind takes these)
    ap_.add_argument("--provider", help="science-held-source release: openalex, ncbi, arxiv or ctgov")
    ap_.add_argument("--held", metavar="FILE", help="science-held-source release: the file's name in "
                                                    "science/held/<provider>/ under the data root")
    ap_.add_argument("--licence", help="science-held-source release: the licence as the Owner read it")
    #  G124 (P18.16) - what the Owner states for an outside-review state (no other kind takes these)
    ap_.add_argument("--state", help="outside-review release: sent, answered or recorded")
    ap_.add_argument("--pack", help="outside-review sent or answered: the pack's id (pack-solicitor, ...)")
    ap_.add_argument("--pack-digest", help="outside-review sent: the sha256 of the pack as prepared and sent")
    ap_.add_argument("--answer-file", metavar="FILE", help="outside-review answered: the answer, read for its digest "
                                                           "only; neither the file nor its path is kept")
    ap_.add_argument("--request", help="outside-review recorded: the question's id (Q-...)")
    ap_.add_argument("--outcome", help="outside-review recorded: the outcome, in the Owner's word")
    ap_.add_argument("--summary", help="outside-review recorded: the Owner's own summary (never the professional's "
                                       "text or name)")
    #  G136a (FU-3135) - what the Owner states for owner-own-accounts (no other kind takes it)
    ap_.add_argument("--account", action="append", metavar="NAME[=ACCOUNT_ID]",
                     help="owner-own-accounts release: one of the Owner's own accounts, by its id once it exists")
    args = ap_.parse_args(argv)
    from agentic_core.config import StoreUnavailable
    try:
        if args.action != "show":
            refuse_an_ai_session()                              # G58 (FU-2605) - before anything is read
        k = KINDS[args.kind]()
        if args.action == "show":
            if args.kind == "release-manifest":                 # G58 (FU-2452) - what a manifest must name
                from agentic_core import holds as _H
                run = _H.running_build()
                print(f"  the running build: commit {run['commit'] or 'not known'}, configuration "
                      f"{run['configuration']} (a manifest names nothing unless it names both)")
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
        signature = None
        if args.kind in SIGNED_KINDS:                           # G58 (FU-2710) - signed on the Owner's laptop
            from agentic_core import owner_signing
            digest = owner_signing.signing_digest(prepared(args.kind, args.action, given or None, subject, stated))
            print(f"The digest to sign on your laptop (python -m agentic_core.owner_signing sign --key KEY --digest "
                  f"...): {digest}")
            try:
                said = input("The signature it printed" + (" (Enter for none: a withdrawal may be unsigned)"
                                                           if args.action == "withdraw" else "") + ": ").strip()
            except (EOFError, KeyboardInterrupt):
                print("Refused, and nothing was written: the signature was not typed.")
                return 2
            signature = said or None
        try:
            rec = record(args.kind, args.action, given or None, confirmed=subject, fields=stated, signature=signature)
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
