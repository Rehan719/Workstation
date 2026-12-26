"""THE BUNDLE, FOR AN ENTITY AND FOR A PERSON (W3119, merged round G37 BM-18; P16.21). Exit is here too (W3120, BM-19's
exit; P16.22): a bundle, then an appended "exited" state, every record kept.

ONE FORMAT (integration I8 of rounds v2). A bundle is A08's snapshot format (agentic_core/ops/snapshots.py FORMAT, the
contract StoreSnapshot), as one zip: MANIFEST.json (checked by the same contract: id, version, format, taken_at, files,
omitted, chains, verification, provenance, said) and the files it lists under files/, each row {path, stores, bytes,
sha256, records} exactly as a snapshot's. The rows are the bundle's PARTITIONS, files/bundle/<name>.jsonl, in this
order: authority (mandate versions, never a credential or a key), sources (each upload's verdict and inspections, never
its name as stated), data (per object type), organisation (the entity's records), processes, mappings (the identity
crosswalk), security (the access grant log's and the grants' ids), assurance (the fidelity summary, counts only) and
recovery (the snapshot it was read from). The manifest's own "bundle" section adds the scope, the snapshot read, the
partition order, this installation's id, the manifest's digest (RFC 8785 canonical JSON, sha256), this installation's
local signature over it and, where a mandate's secret key fits, that mandate's seal. "Checksums show integrity, not
truth" is stated (STATEMENT). There is no second bundle format.

WHAT IS NEVER IN A BUNDLE: a credential, a key, a token or a password (a secret-shaped string anywhere refuses the
whole bundle: SECRET_SHAPES, the crosswalk's hash and token shapes and the privacy screen's credential shapes, and the
install's and the mandates' own key bytes; a field named like a credential is left out and listed as an omission); a
customer's upload as received (A08 never copies one); another customer's or another business's records (a row naming
another customer business, or for a person's bundle another account, is left out and listed); an erased data subject
(the export reads only a snapshot taken at its start, after every erasure journalled so far, and a resume after a later
erasure is refused; the erased rows are listed as omissions "erased on <date> under the retention register", never
exported). EVERY OMISSION CARRIES ITS REASON: an omission without one is refused (omit(), check_manifest()).

READ FROM A FROZEN SOURCE, STREAMED, RESUMABLE (clause 3). export() first takes A08's snapshot and verifies it (the one
call: snapshots.take, snapshots.verify) and records its id in the manifest; every partition is read from that snapshot,
never from the live stores, in a fixed order, streamed line by line into the bundle's working folder with a checkpoint
(partition, count, byte offset, omissions so far); a resume after a kill truncates the open partition to its checkpoint
and goes on, so it makes the same partition digests as a run that was never killed. The manifest is written last.

A PERSON'S OWN BUNDLE (clause 4) walks THE RETENTION REGISTER: every file of the snapshot (each named by a register
entry: retention.entry_for, the register the erasure drill walks), JSON, JSON lines and SQLite alike, keeping every row
that holds the person's account id or account name as a value, or a file named by either, which are the keys the
erasure itself matches by: so the access right reaches everything erasure reaches.

WHO. A person only (never a model, a loop principal, the biobus or an MCP client): an entity's bundle by its owner (by
account id), or by an administrator under a CURRENT access grant on a customer business (owner_ids.admin_reach, logged
to the customer); a person's bundle by that person only; an exit by the entity's owner only. NOTHING CONNECTS OUTWARD:
the bundle is handed to the person who asked (api/migrations.py) and held under data/migration_bundles/ only until it
is fetched; it is never copied into a snapshot, and every erasure (an account's or a data subject's) removes every
bundle held there (rows of the one erasure journal's table), so no bundle outlives an erasure on the server. NO PATH
HERE DELETES AN ENTITY. Nothing here calls a model or sets a switch."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import pathlib
import re
import secrets
import shutil
import sqlite3
import uuid
import zipfile
from typing import Any, Dict, Iterable, Iterator, List, Optional, Tuple

from agentic_core.migration import mandate as M

KIND = "bundle/1"
PARTITIONS = ("authority", "sources", "data", "organisation", "processes", "mappings", "security", "assurance",
              "recovery")
#  partitions whose rows are records of a store ({store, key, record}): a restore writes them back into that store;
#  the others are derived summaries, restored as they came (migration/restore.py)
STORE_PARTITIONS = ("authority", "data", "organisation", "mappings")
STATEMENT = "checksums show integrity, not truth"
FOLDER = "migration_bundles"
KEY_BYTES = 32
BUNDLE_ID = re.compile(r"^bnd-[0-9a-f]{16}\Z")
CHECKPOINT_EVERY = 50
FILE_READ_MAX = 64 * 1024 * 1024
SQLITE_ROWS_MAX = 200_000
WALK_DEPTH = 12
ERASED_SAID = "erased on {date} under the retention register: never exported"
CREDENTIAL_FIELD_SAID = "a field named like a credential (a password, a token, a key or a secret): never exported"
OTHER_BUSINESS_SAID = "a record naming another customer business: never in this bundle"
OTHER_PERSON_SAID = "a record naming another person's account: never in a person's own bundle"
#  G44a: a person's own bundle never walks an organisation's stores: a segment of a channel holds other people's words
ORGANISATION_SAID = ("an organisation's own records, which hold other people's words: the business's bundle carries them, "
                     "and a person takes their own words from the channels' own export")
#  G44a review 1: the business's bundle goes to its owner, or to an administrator under a grant, and neither reads a
#  channel, a meeting, a draft or a note they are not in (org/comms.py, "WHO READS A CHANNEL")
PRIVATE_SAID = ("words or marks only the people in them may read (a private channel, a meeting, a draft, a mentoring pair, "
                "a person's own progress or notices): never in a business's bundle; they stay on this installation, and "
                "each person takes their own words from the channels' own export")
NOT_EXPORTED_DIRS = ("migration_bundle",)
#  register stores a bundle never walks for rows: appended-only ledgers no restore puts back (ops/snapshots.py
#  NEVER_RESTORED), each read on its own path (security) or not at all
NEVER_WALKED = ("erasure_journal.jsonl", "names_history.json", "access_grant_log.jsonl", "mcp/grants.json",
                "mcp/grants.ends.jsonl",
                "migration_customer_import_release.json", "ops_support_consents.json", "ops_entity_actions.json")


class Refused(ValueError):
    def __init__(self, why: str, status: int = 422):
        super().__init__(why)
        self.status = status


def _now() -> str:
    from agentic_core.ops import contracts as C
    return C.now_iso()


def canonical(v: Any) -> str:
    from agentic_core.ops.approvals import canonical as _c
    return _c(v)


# ── this installation's signing key (never tracked, exported or snapshotted) ─────────────────────────────────────

def key_path() -> pathlib.Path:
    return M.root() / "keys" / "bundle_signing.key"


def install_key() -> bytes:
    """This installation's bundle signing key: 32 random bytes in data/migrations/keys/bundle_signing.key, made on
    first use, readable by the server's user only; never in a bundle, a snapshot (snapshots omit every *.key) or the
    repository. A bundle made by another installation does not carry this key's signature."""
    p = key_path()
    if p.is_file() and not p.is_symlink():
        b = p.read_bytes()
        if len(b) != KEY_BYTES:
            raise Refused("this installation's bundle key is not whole; no bundle is signed or restored", 409)
        return b
    if os.path.lexists(p):
        raise Refused("this installation's bundle key is not a plain file", 409)
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(str(p), os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    except FileExistsError:
        return install_key()
    try:
        os.write(fd, secrets.token_bytes(KEY_BYTES))
        os.fsync(fd)
    finally:
        os.close(fd)
    return install_key()


def installation_id() -> str:
    return hmac.new(install_key(), b"installation", hashlib.sha256).hexdigest()[:24]


def sign(digest: str) -> str:
    return hmac.new(install_key(), ("bundle|" + digest).encode("utf-8"), hashlib.sha256).hexdigest()


# ── the omissions (clause 2) ──────────────────────────────────────────────────────────────────────────────────────

def omit(omissions: Dict[str, Dict[str, Any]], what: str, why: str, n: int = 1) -> None:
    """One omission, with its reason; an omission without a reason is refused. Counted by (what, why)."""
    if not isinstance(why, str) or not why.strip():
        raise Refused("an omission without a reason is refused: every omission says why")
    if not isinstance(what, str) or not what.strip():
        raise Refused("an omission names what was left out")
    k = canonical([what, why])
    o = omissions.setdefault(k, {"path": what[:200], "why": why[:300], "count": 0})
    o["count"] += int(n)


def check_manifest(man: Any) -> Dict[str, Any]:
    """The manifest in A08's snapshot shape (contract StoreSnapshot), its format the snapshot's, the bundle section
    whole, every partition listed once in order, and every omission with its reason."""
    from agentic_core.ops import contracts as C
    from agentic_core.ops import snapshots as SN
    if not isinstance(man, dict):
        raise Refused("a bundle's manifest is one JSON object")
    probs = C.check("StoreSnapshot", man)
    if probs:
        raise Refused("the manifest is not in A08's snapshot shape: " + "; ".join(probs)[:200])
    if man.get("format") != SN.FORMAT:
        raise Refused("not A08's snapshot format: the one bundle format is the snapshot's")
    b = man.get("bundle")
    if not isinstance(b, dict) or b.get("kind") != KIND:
        raise Refused(f"the manifest's bundle section is not {KIND}")
    if b.get("partitions") != list(PARTITIONS):
        raise Refused("the partitions are listed once each, in the bundle's order")
    paths = [r.get("path") for r in man.get("files") or [] if isinstance(r, dict)]
    if paths != [f"bundle/{p}.jsonl" for p in PARTITIONS]:
        raise Refused("the manifest's files are the partitions, once each, in order")
    for o in man.get("omitted") or []:
        if not isinstance(o, dict) or not str(o.get("why") or "").strip() or not str(o.get("path") or "").strip():
            raise Refused("an omission without a reason is refused: every omission says why")
    if man.get("chains") != []:
        raise Refused("a bundle carries no audit chain")
    return man


def manifest_digest(man: Dict[str, Any]) -> str:
    """sha256 of the manifest's canonical JSON (RFC 8785), without its digest, signature and seals."""
    m = json.loads(json.dumps(man))
    b = m.get("bundle") or {}
    for k in ("manifest_digest", "signature", "mandate_seals"):
        b.pop(k, None)
    return hashlib.sha256(canonical(m).encode("utf-8")).hexdigest()


# ── secrets (clause 1) ────────────────────────────────────────────────────────────────────────────────────────────

def _shapes() -> List[Tuple[str, Any]]:
    from agentic_core import privacy_exposure as PX
    from agentic_core.migration import crosswalk as XW
    return [(w, rx) for w, rx in PX.CREDENTIAL_SHAPES] + [("a password hash, a token or a private key", rx)
                                                         for rx in XW.SECRET_SHAPES]


def secret_in(value: Any, keys: Iterable[bytes] = (), shapes: Optional[List[Tuple[str, Any]]] = None
              ) -> Optional[str]:
    """What secret a value holds anywhere (a credential's shape, or one of these keys' bytes in hex), or None."""
    shapes = _shapes() if shapes is None else shapes
    hexes = [k.hex() for k in keys]
    stack = [value]
    while stack:
        v = stack.pop()
        if isinstance(v, dict):
            stack.extend(v.keys())
            stack.extend(v.values())
        elif isinstance(v, list):
            stack.extend(v)
        elif isinstance(v, str):
            for what, rx in shapes:
                if rx.search(v):
                    return what
            if any(h in v.lower() for h in hexes):
                return "a key of this installation"
    return None


def _strip_credential_fields(rec: Any, omissions: Dict[str, Dict[str, Any]], where: str) -> Any:
    from agentic_core.migration import crosswalk as XW
    if isinstance(rec, dict):
        out = {}
        for k, v in rec.items():
            if XW._secret_name(str(k)) and v not in (None, "", [], {}):
                omit(omissions, f"{where}: a field named {str(k)[:40]}", CREDENTIAL_FIELD_SAID)
                continue
            out[k] = _strip_credential_fields(v, omissions, where)
        return out
    if isinstance(rec, list):
        return [_strip_credential_fields(v, omissions, where) for v in rec]
    return rec


# ── reading a root laid out as the data root (a snapshot's files/, or a restore's fresh root) ─────────────────────

def _load(root: pathlib.Path, rel: str) -> Any:
    p = root.joinpath(*rel.split("/"))
    if not p.is_file() or p.is_symlink() or p.stat().st_size > FILE_READ_MAX:
        return None
    try:
        return json.loads(p.read_bytes().decode("utf-8"))
    except (OSError, ValueError):
        return None


def _lines(root: pathlib.Path, rel: str) -> List[Any]:
    p = root.joinpath(*rel.split("/"))
    if not p.is_file() or p.is_symlink() or p.stat().st_size > FILE_READ_MAX:
        return []
    out = []
    for ln in p.read_bytes().decode("utf-8", errors="replace").splitlines():
        try:
            out.append(json.loads(ln)) if ln.strip() else None
        except ValueError:
            continue
    return out


def _files(root: pathlib.Path) -> List[str]:
    """Every file under the root a retention register entry names (the register's walk), in path order: never a
    dot file, a link, a never-walked ledger, a bundle's own restored summaries or a file no entry names."""
    from agentic_core import retention
    reg = retention.load_register()
    out = []
    if not root.is_dir():
        return out
    for dirpath, dirs, files in os.walk(root):
        rel_dir = pathlib.Path(dirpath).relative_to(root)
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and not (rel_dir == pathlib.Path(".")
                                                                           and d in NOT_EXPORTED_DIRS + (FOLDER,)))
        for name in sorted(files):
            p = pathlib.Path(dirpath) / name
            rel = (rel_dir / name).as_posix()
            if name.startswith(".") or p.is_symlink() or rel in NEVER_WALKED or name.endswith(".key"):
                continue
            if retention.entry_for(rel, reg):
                out.append(rel)
    return out


def _holds(v: Any, needles: set, depth: int = 0) -> bool:
    if depth > WALK_DEPTH:
        return False
    if isinstance(v, str):
        return v in needles
    if isinstance(v, dict):
        return any(_holds(x, needles, depth + 1) for x in v.values())
    if isinstance(v, list):
        return any(_holds(x, needles, depth + 1) for x in v)
    return False


def _rows_holding(root: pathlib.Path, rel: str, needles: set) -> Iterator[Dict[str, Any]]:
    """Every row of one store that holds one of the needles as a value: the whole document (key None) when a field
    of its own holds it, or its path names it; else each top-level entry (its key) or item ("item", in order); for
    JSON lines each line ("line", in order); for SQLite each row (sqlite:<table>:<rowid>)."""
    p = root.joinpath(*rel.split("/"))
    named = any(part in needles or pathlib.PurePosixPath(part).stem in needles for part in rel.split("/"))
    if rel.endswith((".jsonl", ".log")):
        for d in _lines(root, rel):
            if named or _holds(d, needles):
                yield {"store": rel, "key": "line", "record": d}
        return
    if rel.endswith((".db", ".sqlite")):
        yield from _sqlite_rows(p, rel, needles, named)
        return
    if not rel.endswith(".json"):
        return
    d = _load(root, rel)
    if d is None:
        return
    if named or (isinstance(d, dict) and any(isinstance(v, str) and v in needles for v in d.values())):
        yield {"store": rel, "key": None, "record": d}
        return
    if isinstance(d, dict):
        for k in sorted(d, key=str):
            if _holds(d[k], needles) or k in needles:
                yield {"store": rel, "key": str(k), "record": d[k]}
    elif isinstance(d, list):
        for v in d:
            if _holds(v, needles):
                yield {"store": rel, "key": "item", "record": v}


_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}\Z")


def _sqlite_rows(p: pathlib.Path, rel: str, needles: set, named: bool) -> Iterator[Dict[str, Any]]:
    try:
        con = sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True)
    except sqlite3.Error:
        return
    try:
        tables = sorted(r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")
                        if _IDENT.match(str(r[0])) and not str(r[0]).startswith("sqlite_"))
        n = 0
        for t in tables:
            cur = con.execute(f'SELECT rowid, * FROM "{t}" ORDER BY rowid')
            cols = [c[0] for c in cur.description][1:]
            for row in cur:
                n += 1
                if n > SQLITE_ROWS_MAX:
                    return
                rec = {c: (v if not isinstance(v, bytes) else None) for c, v in zip(cols, row[1:])}
                if named or any(isinstance(v, str) and v in needles for v in rec.values()):
                    yield {"store": rel, "key": f"sqlite:{t}:{row[0]}", "record": rec}
    except sqlite3.Error:
        return
    finally:
        con.close()


def _mandates_of(root: pathlib.Path, vid: str) -> List[str]:
    out = []
    d = root / "migrations" / "mandates"
    if not d.is_dir():
        return out
    #  G44a: the mandate a new business was born under (its parent's: mandate.entity_of) is its mandate too. Only an
    #  existing target's was read, so the bundle of every business Genesis bore held no migration record at all
    born = {r.get("mandate_id") for r in _born_rows(root, vid) if r.get("born") == "parent"}
    for p in sorted(d.glob("*.json")):
        if not M.valid_id(p.stem):
            continue
        rec = _load(root, f"migrations/mandates/{p.name}")
        t = (((rec or {}).get("versions") or [{}])[-1].get("doc") or {}).get("entity_target") or {}
        if (t.get("kind") == "existing" and t.get("vsb_id") == vid) or p.stem in born:
            out.append(p.stem)
    return out


CUSTOMER_LIST = "migrations/customer_entities.json"


def _born_rows(root: pathlib.Path, vid: str) -> List[Dict[str, Any]]:
    """The customer list's rows of this entity in this root (mandate.note_born, _note_customer_entity)."""
    rows = _load(root, CUSTOMER_LIST)
    return [r for r in rows if isinstance(r, dict) and r.get("vsb_id") == vid] if isinstance(rows, list) else []


def _assimilated_of(root: pathlib.Path, mid: str, vid: str) -> Optional[Dict[str, Any]]:
    """The mandate's assimilation index, this entity's part only (a subsidiary's records are its own bundle's)."""
    d = _load(root, f"migrations/{mid}/assimilated.json")
    if not isinstance(d, dict):
        return None
    recs = {w: r for w, r in (d.get("records") or {}).items() if isinstance(r, dict) and r.get("vsb_id") == vid}
    return {**d, "records": recs,
            **{k: {a: w for a, w in (d.get(k) or {}).items() if w in recs} for k in ("persons", "channels",
                                                                                    "agreements")},
            **({"readers": [x for x in d["readers"] if x.get("vsb_id") == vid]} if "readers" in d else {})}


def _org_record(root: pathlib.Path, rel: str, vid: str, omissions: Dict[str, Dict[str, Any]]
                ) -> Optional[Dict[str, Any]]:
    """G44a review 1: one of this entity's organisation stores as its bundle may carry it, or None. Carried: what was
    imported (the business brought it), what every member reads (announcements, entity-wide knowledge), and the
    business's own work (assignments, challenges, pathways, counts, setpoints). Everything else, and a store this does
    not know, is left out and listed. The same rows filtered again are the same rows (the restore's round trip)."""
    doc = _load(root, rel)
    parts = rel.split("/")[2:]
    name = parts[0]
    if not isinstance(doc, dict):
        return None

    def some(rows: Any, keep: Any, what: str) -> List[Any]:
        rows = rows if isinstance(rows, list) else []
        out = [r for r in rows if isinstance(r, dict) and keep(r)]
        if len(out) != len(rows):
            omit(omissions, f"org: {what}", PRIVATE_SAID, len(rows) - len(out))
        return out

    def imported(r: Dict[str, Any]) -> bool:
        return r.get("imported") is True

    if parts == ["channels.json"]:
        return {**doc, "channels": some(doc.get("channels"), lambda c: imported(c) or c.get("kind") == "announcements",
                                        "a private channel")}
    if name == "messages" and len(parts) >= 3:
        chans = (_load(root, f"org/{vid}/channels.json") or {}).get("channels") or []
        c = next((x for x in chans if isinstance(x, dict) and x.get("channel_id") == parts[1]), {})
        every = c.get("kind") == "announcements"
        if not every and not imported(c):
            omit(omissions, "org: a private channel's messages, file by file", PRIVATE_SAID)
            return None
        if parts[2] == "head.json":                     # each reader's own markers are theirs alone
            return {**doc, "marks": {}}
        if parts[2] == "seg":
            rows = some(doc.get("messages"), lambda m: every or imported(m), "a member's message in a private channel")
            return {**doc, "messages": [{**m, "acks": []} if m.get("acks") else m for m in rows]}
        return doc if parts[2] == "ids" else None       # the day's repeat keys and the repairs' record: not carried
    if parts == ["meetings.json"]:
        return {**doc, "meetings": [{**m, "rsvp": {}, "joined": {}} for m in
                                    some(doc.get("meetings"), imported, "a meeting its organiser and invitees read")]}
    if parts == ["knowledge.json"]:
        return {**doc, "records": some(doc.get("records"), lambda r: imported(r) or (r.get("scope") or {}).get("kind")
                                       == "entity", "a knowledge record scoped to a channel"),
                "derived": some(doc.get("derived"), lambda r: False, "an answer the AI composed for one person")}
    if parts == ["pathways.json"]:
        if doc.get("progress"):
            omit(omissions, "org: a person's own progress on a pathway", PRIVATE_SAID, len(doc["progress"]))
        return {**doc, "progress": {}}
    if parts == ["challenges.json"]:
        return {**doc, "challenges": [{**c, "milestones": some(c.get("milestones"), lambda r: False,
                                                               "a member's own statement of a milestone")}
                                      for c in doc.get("challenges") or [] if isinstance(c, dict)]}
    if parts in (["assignments.json"], ["observations.json"], ["vital_setpoints.json"]):
        return doc
    omit(omissions, f"org: {name}", PRIVATE_SAID)
    return None


# ── the partitions ────────────────────────────────────────────────────────────────────────────────────────────────

def _erased_date(v: Dict[str, Any]) -> str:
    return str(((v or {}).get("tombstone") or {}).get("erased_at") or "a date not recorded")[:10]


def entity_partitions(root: pathlib.Path, vid: str, omissions: Dict[str, Dict[str, Any]],
                      meta: Dict[str, Any]) -> Dict[str, Iterator[Dict[str, Any]]]:
    """Each partition's rows for one entity, read from the root (a snapshot's files/, or a restored root)."""
    from agentic_core.auth import owner_ids
    from agentic_core.migration import staging as ST
    mids = _mandates_of(root, vid)

    def authority():
        for r in _born_rows(root, vid):
            yield {"store": CUSTOMER_LIST, "key": "item", "record": r}
        for mid in mids:
            rel = f"migrations/mandates/{mid}.json"
            if _load(root, rel) is not None:
                yield {"store": rel, "key": None, "record": _load(root, rel)}
            rel = f"migrations/{mid}/authority.json"
            if _load(root, rel) is not None:
                yield {"store": rel, "key": None, "record": _load(root, rel)}

    def sources():
        for mid in mids:
            idx = _load(root, f"migrations/{mid}/staging.json") or {}
            for iid in sorted(idx.get("items") or {}):
                it = idx["items"][iid] or {}
                yield {"mandate_id": mid, "item_id": iid, "zone": it.get("zone"), "verdict": it.get("verdict"),
                       "sha256": it.get("sha256"), "size": it.get("size"), "landed_at": it.get("landed_at"),
                       "erased": bool(it.get("erased")),
                       "objects": [{k: o.get(k) for k in ("inspected", "state", "records")}
                                   for o in it.get("objects") or []]}
            if idx.get("items"):
                omit(omissions, f"migrations/{mid}: each upload's name as stated and its objects' names",
                     "a file's or a sheet's name may name a person: never exported (the upload's id, verdict and "
                     "inspections are)", len(idx["items"]))
            for z in ST.ZONES:
                omit(omissions, f"migrations/{mid}/{z}", "a working zone of the migration, not the business's "
                                                        "records (the imported records are the data partition); an "
                                                        "upload as received is never copied (A08)")

    def data():
        for mid in mids:
            #  G44a: what this format does not carry yet is said, file by file (FU-3455), never left out unsaid
            for rel in ("finance/finance.json", "finance/reconcile.json", "blueprint.json", "equivalence.json",
                        "products.json", "execution.json"):
                if _load(root, f"migrations/{mid}/{rel}") is not None:
                    omit(omissions, f"migrations/{mid}/{rel}", "a record of the migration this bundle does not carry "
                                                               "yet: it stays on this installation, and its page shows "
                                                               "it to the representative")
            rel = f"migrations/{mid}/{ST.AFTER_VALIDATED}/records.json"
            d = _load(root, rel) or {}
            for k in sorted(d):
                v = d[k]
                if isinstance(v, dict) and v.get("erased"):
                    omit(omissions, f"{rel}: a data subject's record", ERASED_SAID.format(date=_erased_date(v)))
                    continue
                yield {"store": rel, "key": k, "record": v}

    def organisation():
        rel = f"vsb_entities/{vid}.json"
        if _load(root, rel) is not None:
            yield {"store": rel, "key": None, "record": _load(root, rel)}
        for f in _files(root):
            if f.startswith(("migrations/", "vsb_entities/")):
                continue
            if f.startswith("notifications/"):
                n = sum(1 for _ in _rows_holding(root, f, {vid}))
                if n:
                    omit(omissions, "notifications: a person's own notices", PRIVATE_SAID, n)
                continue
            if f.startswith("org/") and f.count("/") >= 2:  # an entity's own folder: this one's, as it may be read
                rec = _org_record(root, f, vid, omissions) if f.split("/")[1] == vid else None
                rows = [] if rec is None else [{"store": f, "key": None, "record": rec}]
            else:
                rows = _rows_holding(root, f, {vid})
            for row in rows:
                others = [v for v in owner_ids.named_entity_ids(row["record"]) if v != vid]
                if any(owner_ids.is_customer_entity(v) for v in others):
                    omit(omissions, f"{f}: a record", OTHER_BUSINESS_SAID)
                    continue
                yield row

    def processes():
        omit(omissions, "processes", "the blueprint's process graph is BM-10's (merged round G38): not built yet, so "
                                     "this partition is empty")
        return iter(())

    def mappings():
        for mid in mids:
            idx = _assimilated_of(root, mid, vid)
            if idx is not None:
                yield {"store": f"migrations/{mid}/assimilated.json", "key": None, "record": idx}
            rel = f"migrations/{mid}/crosswalk.json"
            d = _load(root, rel)
            if d is None:
                continue
            es = d.get("entries") or []
            erased_old = [e for e in es if e.get("rule") == "erased: a data subject"]
            gone = {e.get("supersedes") for e in erased_old}
            if any("seal" not in e and e.get("entry_id") in gone for e in es):
                omit(omissions, rel, "a crosswalk made before merged round G37 holds an erased subject's source id "
                                     "under its chain: never exported whole")
                continue
            n = sum(1 for e in es if "tombstone" in e)
            if n:
                omit(omissions, f"{rel}: a data subject's personal fields",
                     ERASED_SAID.format(date=_erased_date(next(e for e in es if "tombstone" in e))), n)
            yield {"store": rel, "key": None, "record": d}

    def security():
        for ln in _lines(root, "access_grant_log.jsonl"):
            if isinstance(ln, dict) and ln.get("entity") == vid:
                yield {"access": {k: ln.get(k) for k in ("at", "grant", "basis", "entity", "grantee", "kind", "op",
                                                         "outcome")}}
        g = _load(root, "mcp/grants.json")
        rows = g.get("grants") if isinstance(g, dict) else g
        for r in rows if isinstance(rows, list) else []:
            if isinstance(r, dict) and r.get("entity") == vid:
                yield {"grant": {k: r.get(k) for k in ("id", "kind", "basis", "entity", "account_id", "record_kinds",
                                                       "op", "purpose", "starts", "expires_at", "revoked_at",
                                                       "reviewed_at", "review_outcome")}}
        omit(omissions, "security: each grant's reason", "an administrator's own words: the grant's ids, basis, "
                                                         "kinds and dates are exported")

    def assurance():
        for mid in mids:
            d = _load(root, f"migrations/{mid}/fidelity.json") or {}
            for lid in sorted(d.get("ledgers") or {}):
                lg = d["ledgers"][lid] or {}
                yield {"mandate_id": mid, "ledger_id": lid, "source": lg.get("source"), "snapshot": lg.get("snapshot"),
                       "count": lg.get("count"), "source_set_digest": lg.get("source_set_digest"),
                       "dispositions": {k: (v or {}).get("count") for k, v in (lg.get("dispositions") or {}).items()},
                       "erased": len(lg.get("erased") or [])}
            if d.get("ledgers"):
                omit(omissions, f"migrations/{mid}/fidelity.json: the member digests", "keyed under the mandate's "
                     "secret key, which never leaves this installation: the counts and the set digest are exported")

    def recovery():
        yield {"snapshot": meta.get("snapshot"), "taken_at": meta.get("snapshot_taken_at"),
               "verified": meta.get("snapshot_verified"), "rpo": "not measured", "rto": "not measured"}
    meta["mandates"] = mids
    return {"authority": authority(), "sources": sources(), "data": data(), "organisation": organisation(),
            "processes": processes(), "mappings": mappings(), "security": security(), "assurance": assurance(),
            "recovery": recovery()}


def person_partitions(root: pathlib.Path, account_id: str, names: List[str], others: set,
                      omissions: Dict[str, Dict[str, Any]], meta: Dict[str, Any]) -> Dict[str, Iterator]:
    """A person's own bundle: every row of every register store holding the person's account id or name."""
    from agentic_core.auth import owner_ids
    needles = {account_id, *[n for n in names if n]}
    walked: List[str] = []
    omit(omissions, "org: an organisation's channels, messages, meetings and knowledge", ORGANISATION_SAID, 0)

    def rows(pred):
        for f in _files(root):
            if not pred(f):
                continue
            walked.append(f)
            for row in _rows_holding(root, f, needles):
                ents = owner_ids.named_entity_ids(row["record"])
                if any(owner_ids.is_customer_entity(v) and not _owned_in(root, v, account_id) for v in ents):
                    omit(omissions, f"{f}: a record", OTHER_BUSINESS_SAID)
                    continue
                if others and _holds(row["record"], others):
                    omit(omissions, f"{f}: a record", OTHER_PERSON_SAID)
                    continue
                yield row

    def security():
        for ln in _lines(root, "access_grant_log.jsonl"):
            if isinstance(ln, dict) and ln.get("grantee") == account_id:
                yield {"access": {k: ln.get(k) for k in ("at", "grant", "basis", "entity", "grantee", "kind", "op",
                                                         "outcome")}}

    def none(what, why):
        omit(omissions, what, why)
        return iter(())

    def recovery():
        yield {"snapshot": meta.get("snapshot"), "taken_at": meta.get("snapshot_taken_at"),
               "verified": meta.get("snapshot_verified"), "rpo": "not measured", "rto": "not measured",
               "register_walk": "every file of the snapshot a retention register entry names"}
    meta["walked"] = walked
    meta["mandates"] = []
    return {"authority": rows(lambda f: f.startswith("migrations/mandates/")),
            "sources": none("sources", "a person's own bundle has no migration source of its own"),
            "data": rows(lambda f: not f.startswith(("migrations/", "vsb_entities/", "org/"))),
            "organisation": rows(lambda f: f.startswith("vsb_entities/")),
            "processes": none("processes", "the blueprint's process graph is BM-10's (merged round G38): not built "
                                           "yet"),
            "mappings": none("mappings", "a person's own records carry no migration mapping"),
            "security": security(),
            "assurance": none("assurance", "the fidelity ledgers are a mandate's records, in its entity's bundle"),
            "recovery": recovery()}


def _accounts(account_id: str) -> Tuple[List[str], set]:
    """The person's account names and every other account's id, from the users store read WHOLE (owner_ids._users:
    a store that cannot be read whole refuses the bundle, never an empty answer that would match nothing)."""
    from agentic_core.auth import owner_ids
    try:
        users = owner_ids._users() or {}
    except owner_ids.Unread:
        raise Refused("the users store could not be read whole; no person's bundle is made", 503) from None
    mine = [n for n, a in users.items() if isinstance(a, dict) and a.get("user_id") == account_id]
    others = {str(a.get("user_id")) for a in users.values()
              if isinstance(a, dict) and a.get("user_id") and a.get("user_id") != account_id}
    return mine, others


def _owned_in(root: pathlib.Path, vid: str, account_id: str) -> bool:
    rec = _load(root, f"vsb_entities/{vid}.json")
    return isinstance(rec, dict) and rec.get("owner_account_id") == account_id


# ── who ───────────────────────────────────────────────────────────────────────────────────────────────────────────

def _person(by: Any) -> Dict[str, Any]:
    from agentic_core.auth import owner_ids
    from agentic_core.auth.core import auth_enabled
    from agentic_core.migration.spec import person_refusal
    why = person_refusal(by)
    if why:
        raise Refused(why, 403)
    return {"account_id": owner_ids.account_id_of(by) if auth_enabled() else None,
            "signin": "on" if auth_enabled() else "off"}


def _entity(vid: Any) -> Dict[str, Any]:
    from agentic_core.auth import owner_ids
    if not isinstance(vid, str) or not re.fullmatch(r"vsb-[0-9a-f]{10}", vid):
        raise Refused("no such entity", 404)
    p = owner_ids._store() / f"{vid}.json"
    if not p.is_file():
        raise Refused("no such entity", 404)
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise Refused("the entity's record could not be read whole", 503) from None


def authorise(scope: Dict[str, Any], by: Any) -> Dict[str, Any]:
    """Who may have this bundle: an entity's owner, or an administrator under a current grant on a customer business
    (read, logged to the customer); a person's own bundle, that person only. Anyone else meets "no such entity"."""
    from agentic_core.auth import owner_ids
    who = _person(by)
    if set(scope) == {"entity"}:
        ent = _entity(scope["entity"])
        if owner_ids.is_owner(by, ent):
            return {**who, "as": "owner"}
        vid = scope["entity"]
        if owner_ids.is_customer_entity(vid) and owner_ids.admin_reach(by, vid, "entity", "read"):
            return {**who, "as": "administrator under a current grant"}
        raise Refused("no such entity", 404)
    if set(scope) == {"person"}:
        if not who.get("account_id") or scope["person"] != who["account_id"]:
            raise Refused("a person's bundle is that person's own: no one else's", 404)
        return {**who, "as": "the person"}
    raise Refused("a bundle's scope is one entity or one person")


# ── the export ────────────────────────────────────────────────────────────────────────────────────────────────────

def folder() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path("migration_bundles"))


def _work(bid: str) -> pathlib.Path:
    if not BUNDLE_ID.match(str(bid)):
        raise Refused("no such bundle", 404)
    return folder() / f".{bid}.partial"


def _save_progress(work: pathlib.Path, prog: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    atomic_write_json(work / "progress.json", prog)


def erasure_ids(events: Tuple[str, ...] = ("erased", "subject_erased")) -> List[str]:
    """The ids of the erasure journal's lines of these events, now (read whole: a journal that cannot be read stops
    the bundle)."""
    from agentic_core.auth import erase_person as EP
    return sorted(str(e.get("id")) for e in EP.read_journal(strict=True) if e.get("event") in events)


def _erasure_since(known: List[str]) -> bool:
    """Whether an erasure (an account's or a data subject's) was journalled since these lines were the journal's."""
    return bool(set(erasure_ids()) - set(known or []))


def export(scope: Dict[str, Any], *, by: Any, resume: Optional[str] = None,
           _rows_hook: Any = None) -> Dict[str, Any]:
    """Make one bundle (an entity's or a person's), or resume one a kill stopped. Returns {bundle_id, path, manifest}.
    Refused, and the working folder removed: a secret-shaped string anywhere, a snapshot that does not verify, a
    resume after an erasure journalled since the snapshot was taken."""
    from agentic_core.auth import core
    from agentic_core.ops import contracts as C
    from agentic_core.ops import snapshots as SN
    who = authorise(scope, by)
    if "entity" in scope and resume is None:
        _refuse_if_exited(scope["entity"])                  # review 1 of G37: an exited business makes no new bundle
    folder().mkdir(parents=True, exist_ok=True)
    if resume is None:
        bid = "bnd-" + uuid.uuid4().hex[:16]
        work = _work(bid)
        #  second review of G37: the journal's lines are read BEFORE the snapshot is taken, so an erasure journalled
        #  while the snapshot is taken or verified (its rows perhaps caught half erased) is one "since" the snapshot
        known = erasure_ids()
        work.mkdir(parents=True)
        try:
            snap = SN.take(by=f"bundle {bid}")["snapshot"]
            v = SN.verify(snap, by=f"bundle {bid}")
        except SN.Refused as r:
            shutil.rmtree(work, ignore_errors=True)
            raise Refused(f"the snapshot a bundle reads from could not be taken: {r.detail}", r.status) from None
        if v.get("state") != "verified":
            shutil.rmtree(work, ignore_errors=True)
            raise Refused("the snapshot a bundle reads from did not verify; no bundle was made", 409)
        prog = {"bundle_id": bid, "scope": scope, "snapshot": snap, "snapshot_taken_at": SN.manifest(snap)["taken_at"],
                "erasures_known": known,
                "snapshot_verified": v["state"], "made_at": _now(), "made_by": who, "parts": {}}
        _save_progress(work, prog)
    else:
        bid = resume
        work = _work(bid)
        if not (work / "progress.json").is_file():
            raise Refused("no such bundle to resume", 404)
        prog = json.loads((work / "progress.json").read_text(encoding="utf-8"))
        if prog.get("scope") != scope:
            raise Refused("a resume carries on the same bundle's scope", 409)
        try:
            SN.manifest(prog["snapshot"])
        except SN.Refused:
            shutil.rmtree(work, ignore_errors=True)
            raise Refused("the snapshot this bundle read from is gone; make a new bundle", 410) from None
    try:
        if resume is not None and _erasure_since(prog.get("erasures_known") or []):
            raise Refused("an erasure was journalled after this bundle's snapshot was taken: its records could hold "
                          "an erased person; make a new bundle", 409)
        root = SN.folder() / prog["snapshot"] / "files"
        meta = {k: prog.get(k) for k in ("snapshot", "snapshot_taken_at", "snapshot_verified")}
        omissions: Dict[str, Dict[str, Any]] = {}       # made again on a resume: every row is read again, in order
        if "entity" in scope:
            parts = entity_partitions(root, scope["entity"], omissions, meta)
        else:
            mine, others = _accounts(scope["person"])
            parts = person_partitions(root, scope["person"], mine, others, omissions, meta)
        keys = [install_key()]
        for mid in meta.get("mandates") or []:
            kp = M.root() / "keys" / f"{mid}.key"
            if kp.is_file() and not kp.is_symlink():
                keys.append(kp.read_bytes())
        shapes = _shapes()
        for name in PARTITIONS:
            _stream(work, prog, name, parts[name], omissions, keys, shapes, _rows_hook)
        #  second review of G37: an erasure journalled while the partitions were read (not only before a resume)
        #  refuses the bundle, so no bundle made from a snapshot older than an erasure is ever finished
        if _erasure_since(prog.get("erasures_known") or []):
            raise Refused("an erasure was journalled while this bundle was made: its records could hold an erased "
                          "person; make a new bundle", 409)
        man = _manifest(work, prog, scope, meta, omissions, C, SN)
        out = folder() / f"{bid}.zip"
        _zip(work, out)
        shutil.rmtree(work, ignore_errors=True)
        return {"bundle_id": bid, "path": out, "manifest": man}
    except Refused as r:
        if r.status != 503:
            shutil.rmtree(work, ignore_errors=True)
        raise


def _stream(work, prog, name, rows, omissions, keys, shapes, hook) -> None:
    """One partition, streamed line by line, checkpointed every CHECKPOINT_EVERY rows (count and byte offset), so a
    resume truncates to the checkpoint and goes on making the same bytes. Every row is read again on a resume (the
    rows written before the checkpoint are read and skipped), so the omissions are counted again exactly."""
    st = prog["parts"].setdefault(name, {"done": False, "count": 0, "bytes": 0})
    if st["done"]:
        for row in rows:                                # read again: its omissions are counted again, exactly
            if isinstance(row, dict) and "record" in row:
                _strip_credential_fields(row["record"], omissions, row.get("store") or name)
        return
    p = work / "files" / "bundle" / f"{name}.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        p.write_bytes(b"")
    with open(p, "r+b") as f:
        f.truncate(st["bytes"])
        f.seek(st["bytes"])
        skip = st["count"]
        n = 0
        for row in rows:
            n += 1
            where = row.get("store") if isinstance(row, dict) and row.get("store") else name
            if isinstance(row, dict) and "record" in row:
                row = {**row, "record": _strip_credential_fields(row["record"], omissions, where)}
            if n <= skip:
                continue
            what = secret_in(row, keys, shapes)
            if what:
                raise Refused(f"a secret-shaped string ({what}) is in the {name} partition: the bundle is refused "
                              "whole and nothing was kept", 422)
            if hook is not None:
                hook(name, n)
            f.write((canonical(row) + "\n").encode("utf-8"))
            if n % CHECKPOINT_EVERY == 0:
                f.flush()
                os.fsync(f.fileno())
                st.update({"count": n, "bytes": f.tell()})
                _save_progress(work, prog)
        f.flush()
        os.fsync(f.fileno())
        st.update({"done": True, "count": n, "bytes": f.tell()})
    _save_progress(work, prog)


def _manifest(work, prog, scope, meta, omissions, C, SN) -> Dict[str, Any]:
    rows = []
    for name in PARTITIONS:
        p = work / "files" / "bundle" / f"{name}.jsonl"
        rows.append({"path": f"bundle/{name}.jsonl", "stores": [f"the bundle's {name} partition"],
                     "bytes": p.stat().st_size, "sha256": SN._sha(p), "records": SN._records(p)})
    who = prog["made_by"]
    man = {"id": C.new_id("StoreSnapshot"), "version": 1, "format": SN.FORMAT, "taken_at": prog["made_at"],
           "files": rows,
           "omitted": [{"path": o["path"], "why": o["why"], "count": o["count"]}
                       for _, o in sorted(omissions.items())] +
                      [{"path": "the stores A08 never copies", "why": "credentials, keys, the Owner's own records "
                        "and every customer's upload as received are never in a snapshot (agentic_core/ops/"
                        "snapshots.py), so never in a bundle", "count": 0}],
           "chains": [], "verification": None, "restorations": [],
           "provenance": C.provenance(who.get("account_id") or "the one person of this install",
                                      "agentic_core/migration/bundle.py"),
           "said": f"{STATEMENT}; read from snapshot {prog['snapshot']} ({SN.SAID})",
           "bundle": {"kind": KIND, "bundle_id": prog["bundle_id"], "scope": scope, "made_at": prog["made_at"],
                      "made_by": who.get("account_id"), "made_as": who.get("as"), "snapshot": prog["snapshot"],
                      "partitions": list(PARTITIONS), "mandates": list(meta.get("mandates") or []),
                      "installation": installation_id(), "statement": STATEMENT,
                      "accounts_erased_before": erasure_ids(("erased",)),
                      "erasures_before": erasure_ids(("subject_erased",)),
                      "register_walk": len(meta.get("walked") or []) if "person" in scope else None}}
    check_manifest(man)
    d = manifest_digest(man)
    seals = {}
    for mid in man["bundle"]["mandates"]:
        from agentic_core.migration import fidelity as FD
        try:
            seals[mid] = FD.keyed(mid, "bundle|" + d, create=False)
        except FD.Refused:
            continue
    man["bundle"].update({"manifest_digest": d, "signature": sign(d), "mandate_seals": seals})
    from agentic_core.config import atomic_write_json
    atomic_write_json(work / "MANIFEST.json", man)
    return man


def _zip(work: pathlib.Path, out: pathlib.Path) -> None:
    tmp = out.with_name(out.name + ".partial")
    with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.write(work / "MANIFEST.json", "MANIFEST.json")
        for name in PARTITIONS:
            z.write(work / "files" / "bundle" / f"{name}.jsonl", f"files/bundle/{name}.jsonl")
    os.replace(tmp, out)
    if os.name == "posix":
        os.chmod(out, 0o600)


def rows_of(scope: Dict[str, Any], root: pathlib.Path) -> Dict[str, List[Any]]:
    """Every partition's rows as a bundle of this scope would hold them, read from a root (the round trip's check,
    migration/restore.py). Derived partitions a restore keeps as they came are read from where it put them."""
    omissions: Dict[str, Dict[str, Any]] = {}
    kept = root / "migration_bundle"
    recovery = _lines(root, "migration_bundle/recovery.jsonl")
    meta = dict((recovery or [{}])[0]) if recovery else {}
    meta = {"snapshot": meta.get("snapshot"), "snapshot_taken_at": meta.get("taken_at"),
            "snapshot_verified": meta.get("verified")}
    if "entity" in scope:
        parts = entity_partitions(root, scope["entity"], omissions, meta)
    else:
        mine, others = _accounts(scope["person"])
        parts = person_partitions(root, scope["person"], mine, others, omissions, meta)
    out = {}
    for name in PARTITIONS:
        if name in STORE_PARTITIONS:
            out[name] = [json.loads(canonical(r)) for r in parts[name]]
        else:
            for _ in parts[name]:
                pass
            out[name] = _lines(root, f"migration_bundle/{name}.jsonl") if kept.is_dir() else []
    return out


# ── erasure: every bundle held on the server goes (rows of the one erasure journal's table) ──────────────────────

def _erase_all() -> int:
    n = 0
    base = folder()
    if not base.is_dir():
        return 0
    for p in sorted(base.iterdir()):
        if p.is_dir() and not p.is_symlink():
            n += sum(1 for x in p.rglob("*") if x.is_file())
            shutil.rmtree(p, ignore_errors=True)
        elif p.is_file() or p.is_symlink():
            p.unlink()
            n += 1
    return n


def erase_hook(mandate_id: str, source_refs: Optional[List[str]], who: Dict[str, Any], reason: str) -> int:
    """The journal's data-subject row "migrations/bundles": every bundle held on the server (made or part made) is
    removed, so none outlives a data subject's erasure; the person who asked for one makes it again."""
    return _erase_all()


def erase_account_hook(name: str, acct: Any) -> int:
    """The journal's account row "migration_bundles": every bundle held on the server is removed with any account's
    erasure (a person's own bundle, and an entity's, may hold their records)."""
    return _erase_all()


# ── exit (W3120, BM-19; P16.22): a bundle, then an appended "exited" state, every record kept ────────────────────

def _refuse_if_exited(vid: Any) -> None:
    """Review 1 of G37: "exited" blocks. An exited business (not since reopened under its mandate: mandate.reopen)
    takes no second exit and no new entity bundle (409)."""
    if M.exited(vid):
        raise Refused(M.EXITED, 409)


def exit_entity(vid: str, *, by: Any) -> Dict[str, Any]:
    """The entity's owner asks to leave: the bundle is made, then the entity gains an APPENDED state "exited" {at, by,
    bundle digest}; every record stays (decision 19). Personal data is erased only through retention.erase() and the
    journal, on the drill's path, never by the exit. No path here deletes an entity. Only the owner (by account id);
    never an administrator, a grant or a machine."""
    from agentic_core.auth import owner_ids
    from agentic_core.api import vsb as V
    who = _person(by)
    ent = _entity(vid)
    from agentic_core.auth.core import auth_enabled
    if auth_enabled() and not (owner_ids.bound(ent) and owner_ids.bound(ent) == who.get("account_id")):
        raise Refused("no such entity", 404)
    _refuse_if_exited(vid)                                  # review 1 of G37: a second exit is refused (409)
    made = export({"entity": vid}, by=by)
    from agentic_core.config import store_lock
    p = owner_ids._store() / f"{vid}.json"
    with store_lock(p):
        rec = _entity(vid)
        if M.lifecycle(rec) and M.lifecycle(rec).get("state") == "exited":
            pathlib.Path(made["path"]).unlink(missing_ok=True)   # two exits at once: the second appends nothing
            raise Refused(M.EXITED, 409)
        state = {"state": "exited", "at": _now(), "by": who.get("account_id") or "the one person of this install",
                 "bundle_digest": made["manifest"]["bundle"]["manifest_digest"], "bundle_id": made["bundle_id"]}
        rec.setdefault("lifecycle_states", []).append(state)
        V._save_vsb(rec)
    return {"bundle_id": made["bundle_id"], "path": made["path"], "manifest": made["manifest"], "state": state,
            "records": "kept: every record of the entity stays (decision 19); nothing is deleted"}
