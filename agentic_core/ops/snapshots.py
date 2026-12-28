"""STORES ARE SNAPSHOTTED, EVERY SNAPSHOT VERIFIED BY A RESTORE INTO AN ISOLATED COPY; ERASURE SURVIVES A RESTORE
(W2114, P8.13; merged round G06, absorbing A08). THE ONE SNAPSHOT FORMAT (integration I8 of rounds v2): BM-18's bundle
and BM-19's restore input (G37) are built on this format, never a second one.

A LOCAL SNAPSHOT IS NOT A BACKUP. It sits on the same disk as the stores it copies: it protects against a store
corrupted or written wrong, not against losing the disk. The Owner's daily disk snapshot does that (docs/DEPLOYMENT.md
step 5); the live disk restore stays the Owner's (FU-1288). Every answer says so (SAID).

TAKE (take(); the job kind ops.snapshot once a UK day, its switch the Owner's, off until set): every file under the data
root that a retention register entry names (agentic_core/retention.entry_for), and the two audit chains (the native AI
log and the constitutional ledger, with their tail anchors), copied into data_path("ops_snapshots", <id>), with the
format's MANIFEST.json: per file its path under the data root, its register entry, its bytes, its sha256 and its record
count; the files it did NOT copy, each with why (never a credential: a key, a secret, a password or token file is
omitted and the live one is kept by a restore, and so are the stores that hold credentials under another name,
CREDENTIAL_STORES (review 1); never the Owner's own records, the K_local model-tag key, a link, or the Owner's local
preview, whose store is never snapshotted at all (NEVER_COPIED, owner_stores, review 2); never a temporary file, a lock
or a sandbox; never a customer's upload as received, the migration quarantine and raw zones' files, which no
restore puts back (CUSTOMER_UPLOAD_SAID); never a file no register entry names); the chains; who took it. Refused,
with nothing written, when the data volume's free space after the copy would fall below the readiness probe's floor
(agentic_core/ops/probes.py floors). The folder and its files are made readable by the server's user only.

KEPT 7 DAYS (remove_old(); the Owner's ruling MQ10 of 4 Dec 2026): a snapshot older than KEEP_DAYS is removed at the
server's start and on the heartbeat, whether or not a new one is taken and whatever the switch of the daily one says; so
with the daily one off none is left after 7 days, and listing() says so. At most KEEP (OPS_SNAPSHOTS_KEEP, 7) are held: over that,
one that a later one of the same UK day follows goes first, so a busy day never takes the week's. A CLOCK SET WRONG does
not take them all at once: when more than CLOCK_GAP has passed since the last look, or the clock went back, nothing is
removed for its age until the clock has gone on for HOLD (LOOK, the record beside the snapshots); a snapshot dated after now, or before a
look that did not see it, counts from when it was first seen. One being verified, restored from or read by a bundle
(in_use()) is left for the next look. Each removal is a row of ops_observations.json (ids and counts, no person). WHAT A
RESTORE KEPT BESIDE A STORE is no snapshot and is not held to the 7 days: it is the only copy of what was replaced, so nothing
here removes it; a person reads it and deletes it (docs/DEPLOYMENT.md step 9).

VERIFY (verify()): the snapshot restored into a temporary isolated root outside the data root: every file's sha256
re-read against the manifest, every JSON store read whole by the strict reader, every JSON-lines store line by line,
every SQLite file's integrity check, every record count compared with the source's, and each chain verified
(verify_chain); the result recorded on the manifest (verified, or failed naming the file and why) and the isolated root
deleted (success, failure and an exception alike).

RESTORE ONE STORE (file_restore() then restore_store()): a typed action of agentic_core/ops/approvals.py,
"snapshot.restore_store", an EXACT kind filed as config_major (MEDIUM): each restore needs its own Change Control
record that a person approved (only a person approves, W3000), for this snapshot, this file and its sha256, single use,
within 24 hours, executed by someone other than the approver, in a mode at or above PROPOSE. Without such a record it
refuses and changes nothing. It restores only from a VERIFIED snapshot; the live file is kept beside it
("<name>.before-restore-<UTC>"), never deleted; then the erasure journal is replayed IN FULL (agentic_core/auth/
erase_person.py replay: every journalled erasure whose account or records the restored store brought back), and the
restore is recorded on the manifest. THE ORDER (review 1): the journal's "restore begun" line first (no line, no
restore), then the swap, then the full replay that closes the line; a crash between the swap and the replay leaves the
line open and the server's start replays in full before it serves. While the server runs, the swap and the replay are
seconds apart; review 2: the HOLD (erase_person.hold) is made before the swap and taken away only by a replay that
finished whole, so nothing is served between them, nor after a replay that stopped (a journal line that is not whole, an
erasure that stopped) until the Owner repairs it. The erasure journal, the names' history and the MCP grant ledger
(review 2: an older copy would bring back a revoked grant) are never restored
(NEVER_RESTORED), nor are the Owner's own records, which a snapshot made before W3528 may still hold
(agentic_core/owner_stores.py), nor a store whose later record is somebody's no (agentic_core/older_copies.py: a returned
approval, a withdrawn consent); every other JSON store is held against the live one first; the stores that hold credentials (CREDENTIAL_STORES: the users store, the second factor's) are never
copied at all.

NOTHING IN THE SNAPSHOT FOLDER IS SERVED: no route reads a file of it; GET /api/v1/ops/snapshots lists each snapshot's
id, time, counts, bytes and verification, never a path or a byte of a store.
"""
from __future__ import annotations

import contextlib
import fnmatch
import hashlib
import json
import os
import pathlib
import re
import shutil
import sqlite3
import tempfile
import time
from typing import Any, Dict, List, Optional, Tuple

from agentic_core import older_copies, owner_stores
from agentic_core.ops import contracts as C

FOLDER = "ops_snapshots"
MANIFEST = "MANIFEST.json"
FORMAT = "workstation-store-snapshot/1"
KEEP_SETTING = "OPS_SNAPSHOTS_KEEP"
KEEP_DEFAULT = 7
KEEP_DAYS = 7                                       # the Owner's ruling MQ10 of 4 Dec 2026: no setting moves it
_HOUR = 3600 * 10 ** 9
_DAY = 24 * _HOUR
LOOK = "LAST_LOOK.json"
CLOCK_GAP = 3 * _DAY
HOLD = _DAY
LOOK_EVERY_SECONDS = 3600
NONE_LEFT = (f"no local snapshot is on this disk (each is removed {KEEP_DAYS} days after it was taken, and a new one is taken only while the "
             "daily one is switched on, or by the command): a store that is damaged now is recovered from a backup alone "
             "(docs/DEPLOYMENT.md steps 5 and 9)")
VERIFY_PREFIX = "ws-ats-verify-"
SAID = ("a local snapshot on the same disk: it protects against a store corrupted or written wrong, not against losing "
        "the disk; it is not a backup (the Owner's daily disk snapshot is, docs/DEPLOYMENT.md step 5; the live disk "
        "restore stays the Owner's, FU-1288)")
ACTION = "snapshot.restore_store"
#  never copied: a credential, a temporary file, a lock, a sandbox, the snapshots themselves
CREDENTIAL = re.compile(r"(\.key$|\.pem$|secret|token|password|credential|(^|\.)env($|\.)|jwt)", re.IGNORECASE)
#  review 2 of FU-3821 - and the one store that only sounds like one: the wallets (each account's virtual credits and the sales not yet
#  closed). "token" in its name kept it out of every snapshot, as a credential; it holds a public key per wallet and no secret
NO_CREDENTIAL = ("token_ledger_snapshot.json",)
SKIP_DIRS = (FOLDER, "ops_sandbox", "sandbox", "__pycache__")
#  G186 review 2 - folders whose files are named by an account's name, never by what they hold: an account called
#  "secretary" or "passwordless" had its own records taken for a credential, so no snapshot and no bundle held them
NAMED_AFTER_PEOPLE = ("user_workspace", "hifz_progress", "qep_gamification", "qep_consent", "qep_plan_imports",
                      "qep_lesson_completions", "qep_explanation_requests")
#  W2114 review 1 - stores that HOLD credentials, though their names do not say so: never copied (the users store keeps
#  each account's password hash and API key hashes; the second factor's store each secret, encrypted, and the recovery
#  codes' hashes). An older copy would also bring back a revoked key, an ended sign-in or a changed password, so who may
#  sign in is put back only by the Owner's restore of the disk (FU-1288)
CREDENTIAL_STORES = {
    "users.json": "the users store holds credentials (each account's password hash and API key hashes): never copied; "
                  "who may sign in is put back only by the Owner's restore of the disk",
    "second_factor.json": "the second factor's store holds credentials (each secret, encrypted, and the recovery codes' "
                          "hashes): never copied; it is put back only by the Owner's restore of the disk",
}
#  review 2 of G06 - never copied either, each with why: the Owner's own records (written only by the Owner's command,
#  owner_records.py, kept by the Owner's user at 0600; an older copy put back would undo a withdrawal), the K_local
#  model-tag key and the plain model ids beside it (scripts/audit_calibration.py TAG_KEY, SIDECAR_DIR), and the Owner's
#  local preview store's markers (W3400: the preview's made-up people are never the platform's data)
#  G124: the outside-review states (owner_outside_review_states.json) are the Owner's records too; G136a: and the
#  record of the Owner's own accounts (owner_own_accounts.json, FU-3135)
#  W3528: which those are is agentic_core/owner_stores.py's to say, a list the Owner's command itself is held to. A pattern of
#  five words stood here, and two stores written since (the instruments' clearances, the held science sources) were copied
NEVER_COPIED = {
    "audit_model_tag.key": "the K_local model-tag key (audit_calibration.py): a key, never copied",
    "audit_model_ids": "the plain model ids beside the K_local key (audit_calibration.py): never copied",
    "PREVIEW_STORE.json": "the Owner's local preview store's marker (W3400): the preview is never snapshotted",
    "preview_people.json": "the Owner's local preview's made-up people (W3400): the preview is never snapshotted",
    #  G37 (W3119): a bundle is made FROM a snapshot and held only until it is fetched; a copy would outlive the
    #  erasure that removes every held bundle (agentic_core/migration/bundle.py)
    "migration_bundles": "the bundles held until fetched (G37): made from a snapshot, never copied into one; every "
                         "erasure removes them",
    #  G167 review 2 - a child's kept recordings (child_accounts.RECORDINGS_DIR; FU-2937)
    "child_recordings": "a child's kept recordings: kept in the child's own folder only and erased at once when the "
                        "guardian switches keeping off; a copy here would outlive that erasure",
    #  FU-3821 review 2 - two stores no row of the register names, each found from the source
    "capability_sidecar": "the plain model ids beside the K_local key (agentic_core/model_tag.py): never copied",
    "migration_bundle": "what a bundle's restore kept beside the stores: never copied; whoever the bundle was made for "
                        "holds it",
}
#  FU-3821 review 2 - a folder the walk does not enter was passed over in silence. Each is in the manifest now, with why
SKIP_SAID = {
    FOLDER: "the snapshots themselves",
    "ops_sandbox": "the synthetic sink of ATS's alerts: made-up deliveries, sent nowhere, no person's data",
    "sandbox": "a sandbox's working folder: what one run was given and answered, its result kept by the job store",
    "__pycache__": "compiled code: no store",
}
#  the data folder's own folders in which an Owner's command set records aside
SET_ASIDE = {
    "_pruned_*": "records an Owner's command took out of the stores and set aside (scripts/quarantine_test_entities.py, "
                 "quarantine_test_double_rows.py): never copied, for they are in no store",
    "quarantine": "stores an Owner's command took out and set aside (scripts/purge_memory_contamination.py): never copied, "
                  "for they are in no store",
}
#  no reason: a store that is written has a row in the register (FU-3821; integration_tests/test_g188_stores_copied.py)
NOT_NAMED = "no retention register entry names it"
OWNER_RECORDS_SAID = owner_stores.SAID
#  ... and stores a restore of one store never puts back, though a snapshot copies them
NEVER_RESTORED = {
    "mcp/grants.json": "the grant ledger decides which MCP host may read: an older copy would bring back a grant "
                       "revoked since, so no restore puts it back (review 2 of G06)",
    #  G94: the peers' durable revocations (agentic_core/interop/revocations.py)
    "interop/peer_revocations.jsonl": "the record of revoked peers and keys is appended to only: an older copy would "
                                      "bring back a peer revoked since, so no restore puts it back",
    #  G99 (FU-3056): every other end, stop and held state of the ledger (agentic_core/interop/ledger_ends.py)
    "mcp/grants.ends.jsonl": "the record of ended grants, delegations and agreements, of stops and of suspended peers "
                             "is appended to only: an older copy would bring one back, so no restore puts it back",
    "erasure_journal.jsonl": "the erasure journal is appended to only: an older copy would forget the erasures "
                             "journalled since, so no restore puts it back",
    "names_history.json": "the names' history decides which removed name is refused to anyone else: an older copy would "
                          "free a removed name, so no restore puts it back",
    #  review 1 of G08 (P16.33, P16.26)
    "access_grant_log.jsonl": "the log of administrators' accesses to customer businesses' records is appended to only "
                              "and shown to each customer: an older copy would forget the accesses logged since, so no "
                              "restore puts it back",
    "migration_customer_import_release.json": "the Owner's customer-import release (P16.26): an older copy would undo a "
                                              "later withdrawal, so no restore puts it back",
    #  G18 (W2117, W2116; P8.15) - an entity owner's consents and standing approvals
    "ops_support_consents.json": "an entity owner's consents for the platform to read one incident, and the log of "
                                 "every read under them: an older copy would bring back a consent withdrawn since and "
                                 "forget the reads logged since, so no restore puts it back",
    "ops_entity_actions.json": "an entity owner's standing approvals for its actions and its fix offers: an older copy "
                               "would bring back an approval withdrawn since, so no restore puts it back",
    #  security review of G162: the queue also holds who read each concern and when
    "safeguarding_queue.jsonl": "the safeguarding queue is appended to only: an older copy would lose the concerns children "
                                "sent since and forget who read each and when, so no restore puts it back",
    **CREDENTIAL_STORES,
}
#  G99 review 1 (FU-3008, FU-3065) and its fix run (the admissions) - what was given, spent and admitted under a delegation
#  is read from these three, so none is put back over the live one. Apart from NEVER_RESTORED: a customer's own bundle
#  restored into a FRESH root (migration/restore.py) may name a row of theirs in the job store
NEVER_RESTORED_COUNTS = {
    "jobs/jobs.jsonl": "the job store counts the work units given to each delegation: an older copy would give them "
                       "again and queue a finished job once more, so no restore puts it back",
    "spend/ledger.jsonl": "the spend ledger counts every call held or spent: an older copy would forget money spent and "
                          "give a delegation its budget again, so no restore puts it back",
    #  interop/admit.py STORE: delegation.consume takes the same key again as a replay, so only this row stops a second job
    "interop/admissions.json": "the admissions store holds which request was already admitted: an older copy would "
                               "forget one, and a single-use delegation could be asked again with the same key and its "
                               "act run twice, so no restore puts it back",
    #  G44a review 1: a kept AP2 mandate is spent by its charge's row here, and an order by its session's
    "interop/commerce/records.json": "the commerce records hold which signed mandate was charged and which checkout was "
                                     "paid: an older copy would forget one and let it be charged again, so no restore "
                                     "puts it back",
}
#  G44a review 1 - every store of an organisation (org/<entity>/) and each person's notices, copied since the register's
#  paths are matched: an older copy would undo what a person ended since, and no journal replays it
NEVER_RESTORED_PEOPLE = ("an organisation's own stores (org/) and a person's notices (notifications/): an older copy would "
                         "put back a member taken out of a channel, an AI role removed, a consent, a shared note or a "
                         "record withdrawn, and a message its author removed, so no restore puts one back; they are "
                         "recovered only by the Owner's restore of the disk")
#  review 1 of G08 (P16.1, P16.4) - every store under migrations/ (the mandates, appended only; the list of customer
#  entities, appended only; the upload tickets, used once): an older copy would undo a revocation, forget that an entity
#  is a customer's (and so hand its records back to every administrator) or make a used ticket usable again
NEVER_RESTORED_MIGRATIONS = ("the migration stores (migrations/: mandates and the customer entities' list, appended "
                             "only, and the upload tickets, used once): an older copy would undo a revocation or hand a "
                             "customer business's records back to every administrator, so no restore puts one back")
#  r12b review of W2114's verify fix - a customer's upload as received (the quarantine and raw zones' files) is never
#  copied: no restore puts anything under migrations/ back (NEVER_RESTORED_MIGRATIONS), so a copy could never be
#  restored; it would only outlive the subject's erasure (staging.erase_subject erases the live upload whole, and
#  nothing erases a snapshot's copy until it ages out) and multiply the largest files on the disk by the snapshots kept.
#  An upload is recovered only by the Owner's restore of the disk (FU-1288), and the erasure journal's replay erases
#  again any upload of an erased subject that such a restore brings back (FU-2712)
CUSTOMER_UPLOAD_SAID = ("a customer's upload as received (the migration quarantine and raw zones' files): never "
                        "copied; no restore puts migrations/ back, so a copy would only outlive a data subject's "
                        "erasure; it is recovered only by the Owner's restore of the disk, after which the erasure "
                        "journal's replay erases again any upload of an erased subject")
_SNAP_ID = re.compile(r"^snp-[0-9a-f]{12}$")


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def _register_action() -> None:
    from agentic_core.ops import approvals
    if ACTION not in approvals.ACTIONS:
        approvals.register_action(ACTION, bound="exact", filed_as="config_major",
                                  rollback="the store as it stood, kept beside it, is put back",
                                  what="restore one live store from a verified local snapshot")


_register_action()


# ── where things are ───────────────────────────────────────────────────────────────────────────────────────────────

def _root() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(os.path.abspath(str(data_path())))


def folder() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path(FOLDER))


def _chains() -> List[Tuple[str, pathlib.Path]]:
    from agentic_core.gaas.v5.ueg import _default_ueg_path
    from agentic_core.ueg.registry import ueg_ledger
    return [("native", pathlib.Path(str(ueg_ledger.log_path))), ("gaas", pathlib.Path(_default_ueg_path()))]


def keep_n() -> Tuple[int, str]:
    raw = (os.environ.get(KEEP_SETTING) or "").strip()
    if raw.isdigit() and 1 <= int(raw) <= 60:
        return int(raw), f"the server's setting {KEEP_SETTING}"
    return KEEP_DEFAULT, f"the recommended {KEEP_DEFAULT}: at most that many are held, each for {KEEP_DAYS} days at the longest"


def _sha(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _records(p: pathlib.Path) -> Optional[int]:
    """A store's record count as the source reads it: a JSON list's items or object's keys, a JSON-lines file's lines,
    a SQLite file's rows; None for other files."""
    try:
        if p.suffix == ".json":
            from agentic_core.config import read_json_strict
            d = read_json_strict(p, None)
            return len(d) if isinstance(d, (list, dict)) else 1
        if p.suffix in (".jsonl", ".log"):
            with open(p, "rb") as f:
                return sum(1 for ln in f if ln.strip())
        if p.suffix in (".db", ".sqlite"):
            con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
            try:
                tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
                return sum(con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for t in tables)
            finally:
                con.close()
    except Exception:                                   # noqa: BLE001 - a store that cannot be counted is said so
        return None
    return None


def _customer_upload(rel: str) -> bool:
    """A customer's uploaded file as received (G16, W3105/W3106): data/migrations/<mandate_id>/<quarantine|raw>/
    <files|spill>/..., the quarantine and raw zones' kept bytes (and the counted copies of nested archive members while
    they are screened), never a store the platform writes. A file named .json there is whatever the customer sent (it
    may be invalid JSON, and is held so)."""
    parts = pathlib.PurePosixPath(str(rel).replace("\\", "/")).parts
    return (len(parts) >= 5 and parts[0] == "migrations" and parts[2] in ("quarantine", "raw")
            and parts[3] in ("files", "spill"))


def passing(name: str) -> bool:
    """Whether a file is no store: a temporary file, a lock, or what a restore left beside one (its own, or a backup's)."""
    return name.startswith(".") or name.endswith((".tmp", ".lock")) or ".before-restore-" in name or ".from-backup-" in name \
        or name.casefold().startswith(older_copies.CHILD_CLOSED)


def not_entered(rel: str) -> Optional[str]:
    """Why the walk does not enter a folder (its path under the data folder), or None: one rule for a snapshot and for the
    look the test suite ends with."""
    name = pathlib.PurePosixPath(rel).name
    if name in NEVER_COPIED:
        return NEVER_COPIED[name]
    if name in SKIP_DIRS:
        return SKIP_SAID[name]
    if name.startswith("."):
        return "a hidden folder: work in progress, no store"
    return next((why for p, why in SET_ASIDE.items() if fnmatch.fnmatchcase(rel, p)), None)


def outlive_an_erasure() -> Dict[str, int]:
    """What on this disk may hold a person past their erasure, in counts: the local snapshots, the older copies a restore
    kept beside a store, and the folders an Owner's command set aside. No erasure reaches the first two; it takes the person's
    rows out of the JSON files and the logs of the third (person_rows.erase_set_aside), and "unread" counts the files there of another kind."""
    root = _root()
    beside = 0
    for _, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d != FOLDER]
        beside += sum(1 for f in files if ".before-restore-" in f or ".from-backup-" in f)
    folders = [d for d in root.iterdir() if d.is_dir() and any(fnmatch.fnmatchcase(d.name, p) for p in SET_ASIDE)] \
        if root.is_dir() else []
    unread = sum(1 for d in folders for f in d.rglob("*") if f.is_file() and f.suffix not in (".json", ".lock")
                 and f.name != "interactions.db")
    return {"snapshots": len(_ids()), "beside": beside, "aside": len(folders), "unread": unread}


def _owners():
    """The names of the Owner's stores (W3528). One that cannot be told stops a snapshot and a restore, and says so."""
    try:
        return owner_stores.names()
    except Exception as exc:                            # noqa: BLE001 - whatever stopped it, nothing goes on without the list
        raise Refused(503, "refused: where the Owner's own records are kept could not be told whole (agentic_core/"
                           f"owner_stores.py: {type(exc).__name__}), so an older copy of one could be taken or put back; "
                           "nothing was written") from exc


def _candidates() -> Tuple[List[Tuple[pathlib.Path, str, List[str]]], List[Dict[str, str]]]:
    """(the files to copy with their path under the root and register entries, the files omitted with why)."""
    from agentic_core import retention
    reg = retention.load_register()
    root = _root()
    chains = {str(p.resolve()) for _, p in _chains() if p.is_file()}
    take, omitted = [], []
    owners = _owners()
    for dirpath, dirs, files in os.walk(root):
        rel_dir = pathlib.Path(dirpath).relative_to(root)
        out = {d: why for d in dirs for why in [not_entered((rel_dir / d).as_posix())] if why}
        omitted += [{"path": (rel_dir / d).as_posix() + "/", "why": out[d]} for d in sorted(out)]
        dirs[:] = sorted(d for d in dirs if d not in out)
        for name in sorted(files):
            p = pathlib.Path(dirpath) / name
            rel = (rel_dir / name).as_posix()
            if p.is_symlink():
                omitted.append({"path": rel, "why": "a link: never followed, never copied (review 2 of G06)"})
                continue
            if name in NEVER_COPIED:
                omitted.append({"path": rel, "why": NEVER_COPIED[name]})
                continue
            if owner_stores.is_one(rel, owners):
                omitted.append({"path": rel, "why": OWNER_RECORDS_SAID})
                continue
            if str(p.resolve()) in chains or str(p.resolve()).endswith(".anchor") and \
                    str(p.resolve())[:-7] in chains:
                continue
            if passing(name):
                omitted.append({"path": rel, "why": "a temporary file, a lock, or what a restore kept beside a store (an older "
                                                    "copy, or its mark that child mode is closed)"})
                continue
            if _customer_upload(rel):
                omitted.append({"path": rel, "why": CUSTOMER_UPLOAD_SAID})
                continue
            if rel in CREDENTIAL_STORES:
                omitted.append({"path": rel, "why": CREDENTIAL_STORES[rel]})
                continue
            if CREDENTIAL.search(name) and rel not in NO_CREDENTIAL and not (
                    rel_dir.as_posix() in NAMED_AFTER_PEOPLE and name.endswith(".json")):
                omitted.append({"path": rel, "why": "a credential (a key, a secret, a token or password file): never "
                                                    "copied; a restore keeps the live one"})
                continue
            entries = retention.entry_for(rel, reg)
            if not entries:
                omitted.append({"path": rel, "why": NOT_NAMED})
                continue
            take.append((p, rel, entries))
    return take, omitted


# ── take ───────────────────────────────────────────────────────────────────────────────────────────────────────────

def _preview_refusal() -> str:
    """Review 2 of G06 - the Owner's local preview (W3400) is never snapshotted: not while preview is on in this
    process, and not when the data root is a preview store's (its marker beside it)."""
    try:
        from agentic_core import preview as _pv
        if _pv.active():
            return "the Owner's local preview is on in this process, and the preview is never snapshotted"
        from agentic_core.preview import seed as _seed
        root = _root()
        if _seed.is_preview_store(root) or _seed.is_preview_store(root.parent):
            return "the data root is the Owner's local preview store, which is never snapshotted"
    except Exception:                                   # noqa: BLE001 - cannot be told: refused (fail closed)
        return "whether the data root is the Owner's local preview store could not be told"
    return ""


def _owner_only(p, mode: int) -> None:
    """PR 479 (Windows CI) - a snapshot's folder 0700 and its files 0600, where the mode bits say who may read them
    (POSIX). On Windows os.chmod sets only the read-only bit and says nothing of who may read, so nothing is asked of it
    there (a Windows ACL check is FU-2474's)."""
    if os.name == "posix":
        os.chmod(p, mode)


def _copy(src: pathlib.Path, dst: pathlib.Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.suffix in (".db", ".sqlite"):
        a, b = sqlite3.connect(f"file:{src}?mode=ro", uri=True), sqlite3.connect(str(dst))
        try:
            a.backup(b)                                 # a consistent copy of a live SQLite file
        finally:
            a.close()
            b.close()
    else:
        was = src.stat().st_mtime_ns                # G159: the file's own time, which a business's bundle hands on
        shutil.copyfile(src, dst)
        os.utime(dst, ns=(was, was))
    _owner_only(dst, 0o600)


def take(by: str = "ats (ops.snapshot)", synthetic: bool = False) -> Dict[str, Any]:
    """One snapshot of the register's stores and the two chains; refused at low headroom (nothing written)."""
    from agentic_core.ops import probes
    why_not = _preview_refusal()
    if why_not:
        raise Refused(409, f"refused: {why_not}; nothing was written")
    files, omitted = _candidates()
    chains = [(k, p) for k, p in _chains() if p.is_file()]
    need = sum(p.stat().st_size for p, _, _ in files) + sum(p.stat().st_size for _, p in chains)
    u = shutil.disk_usage(str(_root()))
    f = probes.floors()
    after = u.free - need
    pct = 100.0 * after / u.total if u.total else 0.0
    if after < f["volume_unhealthy_free_bytes"] or pct < f["volume_unhealthy_percent"]:
        raise Refused(507, f"refused: the copy ({need} bytes) would leave {after} bytes ({round(pct, 2)} in a hundred) "
                           f"free, under the data volume's floor ({int(f['volume_unhealthy_free_bytes'])} bytes or "
                           f"{f['volume_unhealthy_percent']} in a hundred); nothing was written")
    sid = C.new_id("StoreSnapshot")
    base = folder()
    base.mkdir(parents=True, exist_ok=True)
    _owner_only(base, 0o700)
    tmp = base / f".{sid}.making"
    tmp.mkdir()
    try:
        rows = []
        for p, rel, entries in files:
            dst = tmp / "files" / rel
            _copy(p, dst)
            rows.append({"path": rel, "stores": entries, "bytes": dst.stat().st_size, "sha256": _sha(dst),
                         "records": _records(dst)})
        chain_rows = []
        for kind, p in chains:
            dst = tmp / "chains" / kind / p.name
            _copy(p, dst)
            anchor = pathlib.Path(str(p) + ".anchor")
            if anchor.exists():
                _copy(anchor, pathlib.Path(str(dst) + ".anchor"))
            chain_rows.append({"chain": kind, "name": p.name, "bytes": dst.stat().st_size, "sha256": _sha(dst),
                               "records": _records(dst) if kind == "native" else _gaas_count(dst)})
        man = {"id": sid, "version": 1, "format": FORMAT, "taken_at": C.now_iso(), "taken_at_ns": time.time_ns(),
               "files": rows,
               "omitted": omitted, "chains": chain_rows, "verification": None, "restorations": [],
               "provenance": C.provenance(by, "agentic_core/ops/snapshots.py", synthetic=synthetic), "said": SAID}
        probs = C.check("StoreSnapshot", man)
        if probs:
            raise Refused(500, "the manifest is not in its shape: " + "; ".join(probs))
        from agentic_core.config import atomic_write_json
        atomic_write_json(tmp / MANIFEST, man)
        _owner_only(tmp / MANIFEST, 0o600)
        os.replace(tmp, base / sid)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    removed = _keep(sid)
    return {"snapshot": sid, "files": len(rows), "omitted": len(omitted), "chains": len(chain_rows), "bytes": need,
            "removed_older": removed, "said": SAID}


def _gaas_count(p: pathlib.Path) -> Optional[int]:
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return len(d.get("nodes") or []) if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def _ids() -> List[str]:
    base = folder()
    if not base.is_dir():
        return []
    rows = []
    for d in base.iterdir():
        if d.is_dir() and _SNAP_ID.match(d.name) and (d / MANIFEST).exists():
            rows.append((_taken_ns(d.name), d.name))
    return [i for _, i in sorted(rows)]


def _now_ns() -> int:
    return time.time_ns()


def _taken_ns(sid: str) -> int:
    """When the snapshot was taken, by its manifest; by its file's own time where the manifest is not read whole (one such
    stopped every listing and every removal)."""
    try:
        at = manifest(sid).get("taken_at_ns")
        if isinstance(at, int) and not isinstance(at, bool) and at > 0:
            return at
    except Refused:
        pass
    try:
        return (folder() / sid / MANIFEST).stat().st_mtime_ns
    except OSError:
        return 0


@contextlib.contextmanager
def in_use(sid: str):
    """The snapshot held while it is verified, restored from or read whole, in this process and in any other, so that no removal
    takes it away under the reader. Refused when it is gone, or held by another for too long."""
    from agentic_core.config import store_lock
    if not isinstance(sid, str) or not _SNAP_ID.match(sid) or not (folder() / sid).is_dir():
        raise Refused(404, "no such snapshot")
    lock = store_lock(folder() / sid)
    try:
        lock.__enter__()
    except TimeoutError:
        raise Refused(409, "refused: the snapshot is being verified, restored from or read by another; nothing was changed") from None
    try:
        if not (folder() / sid).is_dir():
            raise Refused(404, "no such snapshot: it was removed (each is kept "
                               f"{KEEP_DAYS} days); nothing was changed")
        yield
    finally:
        lock.__exit__(None, None, None)


def _take_away(sid: str) -> bool:
    """One snapshot removed: out of its place in one step, then deleted, so that a removal cut short leaves no half of one under its
    name. False when it is in use, or could not be moved."""
    from agentic_core.config import store_lock
    base = folder()
    try:
        with store_lock(base / sid, timeout=0.05):
            os.replace(base / sid, base / f".{sid}.going")
            shutil.rmtree(base / f".{sid}.going", ignore_errors=True)
            try:
                (base / f"{sid}.lock").unlink()         # a waiter that still has it open finds no snapshot and refuses
            except OSError:
                pass
    except (TimeoutError, OSError):
        return False
    return True


def _look(now: int, ids: List[str]) -> Dict[str, Any]:
    """What this look knows of time: {"looked_ns", "held_since_ns" (None: ages are believed), "born": {id: when it was taken},
    "ahead": {id: when one dated after now was first seen so}}. Neither of two clocks is known to be the right one, so a date is
    never written over: one ahead of the clock counts from "ahead", and by its own date again once the clock has reached it."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        was = read_json_strict(folder() / LOOK, {}, expect=dict)
    except StoreUnavailable:
        was = {}
    def ns(v):
        return v if isinstance(v, int) and not isinstance(v, bool) and v > 0 else None
    last, held = ns(was.get("looked_ns")), ns(was.get("held_since_ns"))
    seen, was_ahead = (was.get(k) if isinstance(was.get(k), dict) else {} for k in ("born", "ahead"))
    born, ahead = {}, {}
    for i in ids:
        at = ns(seen.get(i))
        if at is None:
            at = _taken_ns(i)
            if last is not None and at < last:          # that look would have seen it: its date is wrong
                at = now
        born[i] = at
        if at > now:
            ahead[i] = min(ns(was_ahead.get(i)) or now, now)
    before = last if last is not None else max((at for at in map(_taken_ns, ids) if at <= now), default=None)
    if held is not None and 0 <= now - held <= (KEEP_DAYS + 1) * _DAY:
        held = held if now - held < HOLD else None
    elif held is not None or before is None or not 0 <= now - before <= CLOCK_GAP:
        held = now
    return {"looked_ns": now, "held_since_ns": held, "born": born, "ahead": ahead}


def _remove(just: Optional[str] = None, via: str = "") -> Dict[str, Any]:
    from agentic_core.config import atomic_write_json, store_lock
    from agentic_core.ops import alerts, observations
    base = folder()
    if not base.is_dir():
        return {"removed": [], "held": False}
    with store_lock(base / LOOK):
        now, ids = _now_ns(), _ids()
        look = _look(now, ids)
        born, held = {**look["born"], **look["ahead"]}, look["held_since_ns"] is not None
        ids.sort(key=lambda i: (i == just, born[i], i))
        old = [] if held else [i for i in ids if i != just and now - born[i] > KEEP_DAYS * _DAY]
        left = [i for i in ids if i not in old]
        over = max(0, len(left) - keep_n()[0])
        day = [alerts.uk_day(born[i] / 1e9) for i in left]
        first = [i for k, i in enumerate(left) if day[k] in day[k + 1:]]        # a later one of the same day follows it
        many = [i for i in first + [i for i in left if i not in first] if i != just][:over]
        gone = [i for i in old + many if _take_away(i)]
        waits = [i for i in old + many if i not in gone]
        for d in base.iterdir():                        # what a killed taking, or a removal cut short, left: no whole snapshot
            half = d.name.startswith(".snp-") and d.name.endswith(".making") or _SNAP_ID.match(d.name) and not (d / MANIFEST).exists()
            try:
                if d.is_dir() and (d.name.startswith(".snp-") and d.name.endswith(".going")
                                   or half and not held and now - d.stat().st_mtime_ns > _DAY):
                    shutil.rmtree(d, ignore_errors=True)
            except OSError:
                continue
        for k in ("born", "ahead"):
            look[k] = {i: at for i, at in look[k].items() if i not in gone}
        atomic_write_json(base / LOOK, look)
        _owner_only(base / LOOK, 0o600)
    if gone:
        observations.record("snapshots_removed", {"via": via, "snapshots": gone, "past_their_days": len([i for i in gone if i in old]),
                                                  "over_the_count": len([i for i in gone if i in many]), "left": len(ids) - len(gone)})
    return {"removed": gone, "held": held, "in_use": waits}


def _keep(just: Optional[str] = None) -> List[str]:
    return _remove(just, "a new one was taken")["removed"]


def remove_old(via: str) -> Dict[str, Any]:
    """MQ10 - each snapshot older than KEEP_DAYS removed. Called at the server's start and on the heartbeat; it asks no switch and no
    mode, for it is a rule of how long a person's records are kept and no act of ATS's. Never raises: what stopped it is said."""
    try:
        return _remove(None, via)
    except Exception as exc:                            # noqa: BLE001 - said, never raised
        return {"removed": [], "held": None, "why": f"{type(exc).__name__}: the old snapshots were not looked at"}


def remove_old_on_beat() -> Optional[Dict[str, Any]]:
    """remove_old(), once in LOOK_EVERY_SECONDS by the last look's own record; None when it is not yet time."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        last = read_json_strict(folder() / LOOK, {}, expect=dict).get("looked_ns")
    except StoreUnavailable:
        last = None
    if isinstance(last, int) and 0 <= _now_ns() - last < LOOK_EVERY_SECONDS * 10 ** 9:
        return None
    return remove_old("the heartbeat")


def manifest(sid: str) -> Dict[str, Any]:
    if not isinstance(sid, str) or not _SNAP_ID.match(sid):
        raise Refused(404, "no such snapshot")
    p = folder() / sid / MANIFEST
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        m = read_json_strict(p, None, expect=dict)
    except StoreUnavailable as e:
        raise Refused(503, f"the snapshot's manifest could not be read whole ({e.problem})") from None
    if m is None:
        raise Refused(404, "no such snapshot")
    return m


def _save_manifest(sid: str, m: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json, store_lock
    p = folder() / sid / MANIFEST
    with store_lock(p):
        atomic_write_json(p, m)
    _owner_only(p, 0o600)


# ── verify ─────────────────────────────────────────────────────────────────────────────────────────────────────────

def _check_file(p: pathlib.Path, row: Dict[str, Any]) -> Optional[str]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    if not p.exists():
        return "missing from the snapshot"
    if _sha(p) != row["sha256"]:
        return "its bytes are not the bytes the snapshot recorded (sha256 differs)"
    if _customer_upload(row.get("path", "")):
        return None                                     # a snapshot taken before uploads were omitted: bytes only
    if p.suffix == ".json":
        try:
            read_json_strict(p, None)
        except StoreUnavailable as e:
            return f"not read whole by the strict reader ({e.problem})"
    elif p.suffix == ".jsonl":
        for i, ln in enumerate(p.read_bytes().splitlines()):
            if ln.strip():
                try:
                    json.loads(ln)
                except ValueError:
                    return f"line {i + 1} is not JSON"
    elif p.suffix in (".db", ".sqlite"):
        con = sqlite3.connect(str(p))
        try:
            ok = con.execute("PRAGMA integrity_check").fetchone()[0]
        finally:
            con.close()
        if ok != "ok":
            return f"the SQLite integrity check says {str(ok)[:80]}"
    if row.get("records") is not None and _records(p) != row["records"]:
        return f"its record count {_records(p)} is not the source's {row['records']}"
    return None


def _verify_chain(kind: str, p: pathlib.Path) -> Optional[str]:
    if kind == "native":
        from agentic_core.ueg.logger import VSBUEGLogger
        d = VSBUEGLogger.__new__(VSBUEGLogger)
        d.log_path = str(p)
        v = d.verify_chain_detail()
    else:
        from agentic_core.gaas.v5.ueg import UEGLogger
        v = UEGLogger(str(p)).verify_chain()
    return None if v.get("valid") else f"verify_chain says it is not valid ({str(v.get('reason') or '')[:80]})"


def verify(sid: str, by: str = "ats (ops.snapshot)") -> Dict[str, Any]:
    """Restore the snapshot into a temporary isolated root and check it whole; the result is recorded on the manifest
    and the isolated root deleted, whatever happens."""
    with in_use(sid):
        return _verify(sid, by)


def _verify(sid: str, by: str) -> Dict[str, Any]:
    m = manifest(sid)
    src = folder() / sid
    iso = pathlib.Path(tempfile.mkdtemp(prefix=VERIFY_PREFIX))
    result: Dict[str, Any] = {"state": "failed", "store": None, "why": None}
    try:
        shutil.copytree(src / "files", iso / "files") if (src / "files").exists() else (iso / "files").mkdir()
        if (src / "chains").exists():
            shutil.copytree(src / "chains", iso / "chains")
        for row in m["files"]:
            why = _check_file(iso / "files" / row["path"], row)
            if why:
                result.update({"store": row["path"], "why": why})
                break
        else:
            for row in m["chains"]:
                p = iso / "chains" / row["chain"] / row["name"]
                why = (None if p.exists() and _sha(p) == row["sha256"] else "missing or its bytes differ") or \
                    _verify_chain(row["chain"], p)
                if why:
                    result.update({"store": f"chain {row['chain']}", "why": why})
                    break
            else:
                result.update({"state": "verified", "why": None})
    except Exception as exc:                            # noqa: BLE001 - a verification that raised has failed
        result.update({"state": "failed", "why": f"the verification raised {type(exc).__name__}"})
    finally:
        shutil.rmtree(iso, ignore_errors=True)
        result["isolated_root_removed"] = not iso.exists()
    result.update({"at": C.now_iso(), "by": str(by)[:120], "files": len(m["files"]), "chains": len(m["chains"])})
    m["verification"] = result
    _save_manifest(sid, m)
    return {"snapshot": sid, **result}


# ── restore one store (a MEDIUM action: a person's approval each time) ─────────────────────────────────────────────

def _target(rel: str) -> str:
    return "store:" + re.sub(r"[^A-Za-z0-9_.:-]", "_", rel.replace("/", ":"))[:110]


def _restorable(rel: str) -> None:
    """W2114 review 1 - the erasure journal, the names' history and the stores of credentials are never restored; W3528 -
    nor are the Owner's records, though an older snapshot holds them. Review 1 of G188 - the name is asked as the disk will
    hold it: "NAME/." of a changed manifest, a stream, or a link or a Windows short name (which resolve() spells out) to a
    live store is that store."""
    owners = _owners()
    root = _root().resolve()
    try:
        live = root.joinpath(*rel.replace("\\", "/").split("/")).resolve()
    except (OSError, ValueError, RuntimeError):         # a NUL, a link to itself
        raise Refused(409, "refused: that is not a store's name; nothing was changed") from None
    asked = [owner_stores.as_on_disk(rel)] + ([live.relative_to(root).as_posix()] if root in live.parents else [])
    for name in dict.fromkeys(asked):
        _refuse_never(name, owners)


_NEVER_AS_NAMED = {k.casefold(): why for k, why in {**NEVER_RESTORED, **NEVER_RESTORED_COUNTS}.items()}


def _refuse_never(rel: str, owners) -> None:
    if owner_stores.is_one(rel, owners):
        raise Refused(409, f"refused: {OWNER_RECORDS_SAID}; nothing was changed")
    rel = rel.casefold()
    if rel in _NEVER_AS_NAMED:
        raise Refused(409, f"refused: {_NEVER_AS_NAMED[rel]}; nothing was changed")
    if rel.split("/", 1)[0] == "migrations":
        raise Refused(409, f"refused: {NEVER_RESTORED_MIGRATIONS}; nothing was changed")
    if rel.split("/", 1)[0] in ("org", "notifications"):
        raise Refused(409, f"refused: {NEVER_RESTORED_PEOPLE}; nothing was changed")
    if older_copies.said(rel):
        raise Refused(409, f"refused: {older_copies.said(rel)}; nothing was changed")


def never_put_back(rel: str) -> bool:
    """Whether an older copy of this store is never put over the live one (what _restorable refuses)."""
    try:
        _restorable(rel)
    except Refused:
        return True
    return False


def _nothing_ended(rel: str, copy: pathlib.Path) -> None:
    """FU-3551 - a store on no list, held against the live one by the rule a bundle's restore has: a copy that holds in force
    what a person ended, withdrew, refused or decided since is refused. A live store that is not there or cannot be read whole
    is what a restore is for: then nothing can tell, and the person who approves decides (file_restore says so)."""
    live = _root() / owner_stores.as_on_disk(rel)
    why = ended_since(copy, live) or _moved_since(rel, copy, live)
    if why:
        out = older_copies.way_out(rel)
        raise Refused(409, f"refused: {why} after this snapshot was taken, and restoring the store would undo that; nothing was "
                           "changed" + (f". The way out: {out}" if out else ""))


def lost_since(copy: pathlib.Path, live: pathlib.Path) -> Optional[int]:
    """How many entries or fields of the live store the copy does not hold; None when that cannot be told: the live store is
    not there, not read whole or emptied, or is no JSON store."""
    return _differ(copy, live)[0]


def _differ(copy: pathlib.Path, live: pathlib.Path) -> Tuple[Optional[int], Optional[int]]:
    """(what the live store holds and the copy does not, what the copy holds and the live store does not any more)."""
    if live.suffix != ".json" or not live.is_file():
        return None, None
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        was, now = read_json_strict(copy, None), read_json_strict(live, None)
    except StoreUnavailable:
        return None, None
    if was and not now:                                 # an emptied store says nothing of what was in it
        return None, None
    return older_copies.lost_by(was, now), older_copies.lost_by(now, was)


def _lost_said(rel: str, n: Optional[int], taken: Any, back: Optional[int] = None, others: Any = ()) -> str:
    said = (f"how much was added or changed in the live store since the copy of {taken} cannot be told, for it is not there, is "
            "empty or cannot be read: every such entry is lost, and whatever was taken out of it or ended in it since stands again"
            ) if n is None else (
        f"{n} entries or fields of the live store were added or changed since the copy of {taken}, and are lost by this"
        + (f"; {back} that it does not hold now, or holds otherwise, come back" if back else ""))
    if others:
        said += (f". MONEY: {len(others)} other books that share entries with this one have changed since the copy and are not put "
                 f"back ({', '.join(others[:6])}{', and more' if len(others) > 6 else ''}), so they and this one can disagree, and "
                 "money already spent or counted there can be spent or counted again from this one: compare them before either is used")
    return said


def _others_moved(m: Dict[str, Any], rel: str) -> List[str]:
    """Review 1 of FU-3821 - the other books that hold the other side of this one's entries and are not as they were when the snapshot
    was taken: changed, gone, or begun since."""
    if not older_copies.is_joint(rel):
        return []
    here, root = older_copies.norm(rel).casefold(), _root()
    then = {r["path"]: r["sha256"] for r in m.get("files") or [] if older_copies.is_joint(r["path"])}
    now = {p.relative_to(root).as_posix() for at in (root, root / "economy", root / "people", root / "qep_trust") if at.is_dir()
           for p in at.iterdir() if p.is_file() and not passing(p.name) and older_copies.is_joint(p.relative_to(root).as_posix())}
    return [r for r in sorted(now | set(then)) if r.casefold() != here
            and (r not in then or not (root / r).is_file() or _sha(root / r) != then[r])]


def ended_since(copy: pathlib.Path, live: pathlib.Path) -> Optional[str]:
    if live.suffix != ".json" or not live.is_file() or not copy.is_file():
        return None
    from agentic_core.config import StoreUnavailable, read_json_strict
    from agentic_core.migration.restore import _ended_in
    try:
        #  "status" too: a pay run held in the copy and released or rejected since is not held again (FU-3821)
        was, now = read_json_strict(copy, None), read_json_strict(live, None)
        return _ended_in(was, now, waits=("state", "status")) or (older_copies.held_again(was, now) if live.name == "seats.json" else None)
    except StoreUnavailable:
        return None


def _moved_since(rel: str, copy: pathlib.Path, live: pathlib.Path) -> Optional[str]:
    """Review 1 of FU-3821 - a joint book whose live copy reads whole and says money moved since is not put back, as the spend ledger is
    not (NEVER_RESTORED_COUNTS): the copy would hold the money again. One that is gone or damaged is what a restore is for."""
    if not older_copies.is_joint(rel) or not live.is_file() or not copy.is_file():
        return None
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        now = read_json_strict(live, None)
        return older_copies.moved_since(read_json_strict(copy, None), now) if now else None        # an emptied one is a lost one
    except StoreUnavailable:
        return None


def _restore_args(m: Dict[str, Any], rel: str) -> Dict[str, Any]:
    _restorable(rel)
    if not (m.get("verification") or {}).get("state") == "verified":
        raise Refused(409, "a store is restored only from a verified snapshot; this one is not verified (verify it "
                           "first); nothing was changed")
    row = next((r for r in m["files"] if r["path"] == rel), None)
    if row is None:
        raise Refused(404, "the snapshot holds no such store; nothing was changed")
    _nothing_ended(rel, folder() / m["id"] / "files" / rel)
    args = {"snapshot": m["id"], "path": rel, "sha256": row["sha256"]}
    if older_copies.is_book(rel):
        #  FU-3821 - money: how many later entries are lost is a part of what the person approves, so a book that took one
        #  more since is not restored under that approval
        args["entries_lost"], args["entries_back"] = _differ(folder() / m["id"] / "files" / rel, _root() / older_copies.norm(rel))
    return args


async def file_restore(sid: str, rel: str, principal: Optional[str], hours: int = 24) -> Dict[str, Any]:
    """File the Change Control record a restore of one store needs (an exact, single-use approval for this snapshot,
    this file and its sha256). It is a request: nothing is restored until a person approves it."""
    from agentic_core.ops import approvals
    with in_use(sid):
        m = manifest(sid)
        args = _restore_args(m, rel)
        lost, back = _differ(folder() / m["id"] / "files" / rel, _root() / older_copies.norm(rel))
        others = _others_moved(m, rel)
    env, _ = approvals.machine_environment()
    exp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(approvals._clock() + min(24, max(1, hours)) * 3600 - 60))
    payload = approvals.payload_for(ACTION, [_target(rel)], environment=env, expires_at=exp, args=args)
    return await approvals.file_approval(payload, principal,
                                         rationale="W2114: restore one store from a verified local snapshot. "
                                                   + _lost_said(rel, lost, m.get("taken_at"), back, others)
                                                   + "; if the live store cannot be read, what a person ended in it since "
                                                     "cannot be told")


async def restore_store(sid: str, rel: str, approval_id: Optional[str], executor: Any) -> Dict[str, Any]:
    """Restore one live store from a verified snapshot under its own approved Change Control record, keep the live
    file beside it, then replay the erasure journal before serving. Refused (nothing changed) without the record."""
    from agentic_core.ops import approvals
    if not approval_id:
        raise Refused(403, "refused: restoring a store is a MEDIUM action; it needs its own Change Control record a "
                           "person approved (file_restore files the request). Nothing was changed")
    with in_use(sid):
        args = _restore_args(manifest(sid), rel)
    if not approvals._executor_keys(executor):
        #  review 1 - the executor is never the approver, decided by account id (W3101): an executor whose account id
        #  cannot be found (a name no account holds, a users store not read whole) cannot be told apart from the approver
        raise Refused(403, "refused: the executor names no account the users store holds, so it cannot be told apart "
                           "from the approver; nothing was changed")
    env, _ = approvals.machine_environment()
    targets = [_target(rel)]
    dig = approvals.execution_digest(ACTION, targets, args, env)

    done: Dict[str, Any] = {}

    def perform() -> Dict[str, Any]:
        try:
            with in_use(sid):
                return _do_restore(sid, rel, args["sha256"], approval_id, args.get("entries_lost", _ANY),
                                   args.get("entries_back", _ANY), done)
        except Refused as r:
            done["refused"] = r
            raise
    try:
        out = await approvals.execute(ACTION, targets, args, approval_id=approval_id, digest_=dig, executor=executor,
                                      perform=perform)
    except approvals.Refused as r:
        raise Refused(r.status, f"refused: {r.reason}; nothing was changed") from None
    if not out.get("ok"):
        if "refused" in done:
            raise Refused(done["refused"].status, f"{done['refused'].detail}. The approval is used up: file the restore again")
        raise Refused(500, f"the restore failed ({out.get('error')}); " + (
            "the store WAS put back" + (f", the live one is kept beside it as {done['kept']}" if done.get("kept") else "")
            + ", but what follows did not finish: start the server again before anything is used, so that the erasures are "
              "replayed first" if done.get("swapped") else "nothing was changed: the live store is as it was"))
    return out["result"]


_ANY = object()


def _as_approved(lost: Optional[int], approved: Any) -> None:
    if approved is not _ANY and lost != approved:
        raise Refused(409, "refused: this book of money took an entry, or lost one, after its restore was approved, and the "
                           "approval names how many; file the restore again. Nothing was changed")


def _keep_beside(live: pathlib.Path, kept: pathlib.Path) -> None:
    """Review 1 of FU-3821 - the live file under a second name, before the copy takes its first one in one step. It was moved away, and
    a crash then left no store at all, which a book of money reads as a new, empty one."""
    try:
        os.link(live, kept)
    except OSError:                                     # a disk with no second names
        part = kept.with_name(f".{kept.name}.tmp")
        shutil.copy2(live, part)
        os.replace(part, kept)


def _do_restore(sid: str, rel: str, sha: str, approval_id: str, approved_loss: Any = _ANY, approved_back: Any = _ANY,
                done: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    from agentic_core.auth import erase_person
    from agentic_core.config import store_lock
    src = folder() / sid / "files" / rel
    if not src.exists() or _sha(src) != sha:
        raise RuntimeError("the snapshot's copy is not the one approved")
    live = _root() / rel
    if pathlib.Path(_root()).resolve() not in live.resolve().parents:
        raise RuntimeError("the path leaves the data root")
    _restorable(rel)
    _nothing_ended(rel, src)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    kept = None
    #  W2114 review 1 - THE ORDER: (1) the journal's "restore begun" line, fsynced, before the live file is touched (it
    #  cannot be written: nothing is restored); (2) the swap, the live file kept beside it; (3) a FULL replay, which closes
    #  the line. A crash between (2) and (3) leaves the line open, and the server's start replays in full before serving.
    lost, back = _differ(src, live)
    _as_approved(lost, approved_loss)
    _as_approved(back, approved_back)
    others = _others_moved(manifest(sid), rel)
    done = {} if done is None else done
    erase_person.restore_begun(f"snapshot {sid}")
    with store_lock(live):
        #  read again under the lock: an entry, or a person's no, may have come in between
        _nothing_ended(rel, src)
        lost, back = _differ(src, live)
        _as_approved(lost, approved_loss)
        _as_approved(back, approved_back)
        live.parent.mkdir(parents=True, exist_ok=True)
        tmp = live.with_name(f".{live.name}.restoring")
        shutil.copyfile(src, tmp)
        if _sha(tmp) != sha:
            tmp.unlink()
            raise RuntimeError("the snapshot's copy was not read whole")
        with open(tmp, "rb+") as f:
            os.fsync(f.fileno())
        if live.exists():
            kept, n = live.with_name(f"{live.name}.before-restore-{stamp}"), 1
            while kept.exists():                        # a second restore in the same second
                n += 1
                kept = live.with_name(f"{live.name}.before-restore-{stamp}-{n}")
            _keep_beside(live, kept)
        os.replace(tmp, live)
        done.update(swapped=True, kept=kept.name if kept else None)
    replay = erase_person.replay(via="snapshot restore", full=True)
    m = manifest(sid)
    rec = {"path_sha256": hashlib.sha256(rel.encode()).hexdigest()[:16], "at": C.now_iso(), "approval": approval_id,
           "kept_beside": kept.name if kept else None, "journal_replayed": replay.get("replayed"),
           "journal_said": replay.get("said") or replay.get("stopped"), "entries_lost": lost,
           "entries_back": back, "other_books_changed": len(others)}
    m.setdefault("restorations", []).append(rec)
    _save_manifest(sid, m)
    return {"restored": True, "snapshot": sid, "kept_beside": rec["kept_beside"], "replay": replay,
            "entries_lost": lost, "entries_back": back, "said": _lost_said(rel, lost, m.get("taken_at"), back, others)}


# ── reading ────────────────────────────────────────────────────────────────────────────────────────────────────────

def listing() -> Dict[str, Any]:
    """Each snapshot's id, time, counts, bytes and verification, and when it goes; never a path or a byte of a store. Reads only."""
    rows = []
    look = _look(_now_ns(), _ids()) if folder().is_dir() else {"born": {}, "ahead": {}, "held_since_ns": None}

    def utc(ns):
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ns / 1e9))
    for sid in reversed(_ids()):
        try:
            m = manifest(sid)
        except Refused as r:
            rows.append({"id": sid, "said": r.detail})
            continue
        v = m.get("verification") or {}
        rows.append({"id": sid, "taken_at": m.get("taken_at"), "files": len(m.get("files") or []),
                     "omitted": len(m.get("omitted") or []), "chains": len(m.get("chains") or []),
                     "bytes": sum(r.get("bytes", 0) for r in m.get("files") or []),
                     "verification": {"state": v.get("state", "not verified"), "at": v.get("at")},
                     "goes_after": utc({**look["born"], **look["ahead"]}.get(sid, _now_ns()) + KEEP_DAYS * _DAY),
                     "restorations": len(m.get("restorations") or []),
                     "made_up": bool((m.get("provenance") or {}).get("made_up"))})
    n, basis = keep_n()
    out = {"snapshots": rows, "keep": n, "keep_days": KEEP_DAYS, "keep_basis": basis, "said": SAID, "format": FORMAT,
           "kept_said": f"each is removed {KEEP_DAYS} days after it was taken, at the server's start or within about an hour while its "
                        "heartbeat runs, whether or not a new one is taken; while the server is off nothing removes one"}
    if not rows:
        out["none_said"] = NONE_LEFT
    elif look["held_since_ns"] is not None:
        out["clock_said"] = ("the clock moved by more than 3 days since the snapshots were last looked at, or went back (the server "
                             "was off, or its clock was set): none is removed for its age for a day. If the clock is wrong, set it right")
    return out


# ── the daily job (ops.snapshot) ───────────────────────────────────────────────────────────────────────────────────

def due() -> bool:
    """Once a UK day: no snapshot taken yet this UK day."""
    from agentic_core.ops import alerts
    today = alerts.uk_day(_now_ns() / 1e9)
    #  any of them, not the last by date: one dated after now would be the last on every beat, and a new one taken on each
    return not any(alerts.uk_day(_taken_ns(sid) / 1e9) == today for sid in _ids())


def run_due() -> str:
    from agentic_core.ops import mode
    try:
        mode.require("OBSERVE")
    except mode.Suspended as s:
        return f"not taken: {s}"
    try:
        got = take()
    except Refused as r:
        return r.detail
    v = verify(got["snapshot"])
    return f"{got['snapshot']}: {got['files']} files, {v['state']}"
