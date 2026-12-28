"""RESTORE AND ROUND TRIP, WITH NO DELETE (W3120, merged round G37 BM-19; P16.22). Exit is migration/bundle.py's.

A BUNDLE IS UNTRUSTED INPUT until it is proved this installation's own. open_bundle() reads one with BM-04's limits
(migration/screens.py): the declared member count read before the archive is parsed, at most MEMBERS_MAX members,
only MANIFEST.json and the partitions' own names (files/bundle/<partition>.jsonl), never a member whose path steps up
(".."), is absolute, names a drive or holds a NUL, never a link or a folder, each member's declared size and its
compression ratio bounded before a byte is read, and its bytes counted as they are read (a member that holds more
than it declares is refused): no more than the cap plus one chunk is ever held or written. Nothing is extracted into
the data root: a temporary folder outside it, removed whatever happens.

THEN CHECKED WHOLE (check()): the manifest in A08's snapshot shape and format (bundle.check_manifest: the one format),
every omission with its reason, the manifest's digest made again, every partition's bytes, sha256 and record count
(A08's own check, snapshots._check_file), this installation's id and its local signature over the digest, and each
mandate's seal under that mandate's secret key. A TAMPERED BUNDLE IS REFUSED. A BUNDLE THIS INSTALL DID NOT SIGN (no
signature, another installation's, or a mandate whose key is gone with its erasure) IS NEVER RESTORED DIRECTLY
(clause 2): it is a foreign bundle, imported only as a source under a mandate, through BM-04's screens and BM-05's
quarantine (to_quarantine(): staging.new_upload and staging.land, the one way any customer file comes in).

RESTORE (restore()): this installation's own signed bundle, into a FRESH data root only (clause 1: an empty or new
folder outside the live data root; a folder that is not empty is refused, so nothing live is ever overwritten), into
the SAME customer business only (the entity named must be the bundle's), by a PERSON WITH AUTHORITY UNDER THE MANDATE
(the current representative of one of the bundle's mandates on this installation; for an entity with no mandate, its
owner; a person's own bundle, that person only; never an administrator by role, a model, a loop principal, the biobus
or an MCP client). Every store row is written back into its own store under its own path (store_lock, atomic writes,
utf-8), the derived partitions kept as they came; then THE ERASURE JOURNAL IS REPLAYED: every data subject's erasure
this installation journalled for the bundle's mandates runs on the rows before they are written (staging's and the
crosswalk's own tombstone functions), a bundle made before an account's erasure journalled since is refused (THE RULE,
FU-2745, P16.25: an account's erasure reaches some forty stores through hooks written for the live stores, and a second
form of each for rows in hand could miss one and bring an erased person back; so no such bundle is ever restored, and
the person who wants one makes a new bundle, which the erasure has already reached), and the
journal's lines for those mandates are written into the fresh root with the replay's HOLD beside them, so a server
started on that root replays them again before it serves anything (agentic_core/auth/erase_person.py). Last, the
round trip (clause 3): the partitions read back from the fresh root equal the bundle's on their canonical forms.

WHAT ENDED SINCE STAYS ENDED (G159, FU-3455). A bundle is a picture of one moment, and a restore of an old one could
bring back what a person ended after it: a revoked or changed mandate, an approval voided or spent, a cutover undone, a
decision changed, a member or a reader taken out, a record withdrawn, a message removed, an owner changed, a record a
person made deleted; and in a person's own bundle, whatever they ended, withdrew or deleted (_refuse_ended_person). _ended()
compares each such record of the bundle with the live installation's, and one that ended since refuses the whole bundle
before a byte is written, as the rule above does: the person makes a new one. A store the live installation does not
hold at all says nothing and refuses nothing (it may be what the restore is for). The platform's commerce records, which
say which signed mandate was charged, are never written back: left out, and said in the answer. A bundle made before
the format carried the mandate's own records (bundle/1) is restored as it is, and the answer says what it lacks.

NO PATH DELETES AN ENTITY (clause 4): nothing here removes a record; the temporary folder is the only thing removed.
Nothing here calls a model, sets a switch or reaches the network."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import pathlib
import re
import shutil
import sqlite3
import tempfile
import time
import uuid
import zipfile
import zlib
from typing import Any, Dict, List, Optional, Tuple

from agentic_core.migration import bundle as B
from agentic_core.migration import mandate as M

MEMBERS_MAX = len(B.PARTITIONS) + 1
BUNDLE_BYTES_MAX = 1_000_000_000
MANIFEST_MAX = 4 * 1024 * 1024
CHUNK = 64 * 1024
NOT_SIGNED = ("a bundle this installation did not sign is never restored directly: it is imported as a source under a "
              "mandate, through the screens and quarantine (to_quarantine)")


class Refused(ValueError):
    def __init__(self, why: str, status: int = 422):
        super().__init__(why)
        self.status = status


class NotSigned(Refused):
    """Not this installation's own signed bundle: only ever imported through the screens and quarantine."""


def _limits() -> Tuple[int, int]:
    from agentic_core.migration import screens as SC
    return SC.MIGRATION_UNCOMPRESSED_MAX, SC.ZIP_RATIO_MAX


def _member_refusal(info: zipfile.ZipInfo) -> Optional[str]:
    from agentic_core.migration import screens as SC
    why = SC.unsafe_name(info.filename)
    if why:
        return why
    if SC._is_symlink(info):
        return "an archive member that is a link"
    if info.is_dir():
        return "an archive member that is a folder"
    allowed = {"MANIFEST.json"} | {f"files/bundle/{p}.jsonl" for p in B.PARTITIONS}
    if info.filename not in allowed:
        return "an archive member that is not the manifest or one of the bundle's partitions"
    return None


def open_bundle(path: Any) -> Tuple[Dict[str, Any], pathlib.Path]:
    """Read a bundle with bounds into a temporary folder outside the data root. Returns (manifest, folder); the
    caller removes the folder (close()). Refused: anything outside the limits, before or while it is read."""
    from agentic_core.migration import screens as SC
    total_cap, ratio = _limits()
    p = pathlib.Path(str(path))
    if not p.is_file() or p.is_symlink():
        raise Refused("no such bundle file (a link is never followed)", 404)
    if p.stat().st_size > BUNDLE_BYTES_MAX:
        raise Refused("the bundle is larger than a bundle may be")
    with open(p, "rb") as f:
        if f.read(4) not in SC.ZIP_MAGIC:
            raise Refused("not a bundle: a bundle is one zip archive")
    declared = SC._eocd_entries(p)
    if declared is None or declared > MEMBERS_MAX:
        raise Refused(f"a bundle holds at most {MEMBERS_MAX} members (its directory, read before it is parsed, "
                      "declares more or cannot be read)")
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="ws-bundle-"))
    try:
        try:
            _extract(p, tmp, total_cap, ratio)
        except Refused:
            raise
        except (zipfile.BadZipFile, zlib.error, OSError, EOFError, RuntimeError, ValueError) as exc:
            raise Refused(f"the bundle cannot be read ({type(exc).__name__})") from None
        try:
            man = json.loads((tmp / "MANIFEST.json").read_bytes().decode("utf-8"))
        except (OSError, ValueError, RecursionError):
            raise Refused("the bundle's manifest cannot be read") from None
        return man, tmp
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise


def _extract(p: pathlib.Path, tmp: pathlib.Path, total_cap: int, ratio: int) -> None:
    with zipfile.ZipFile(p) as z:
        infos = z.infolist()
        if len(infos) > MEMBERS_MAX or len({i.filename for i in infos}) != len(infos):
            raise Refused("a bundle's members are its manifest and its partitions, each once")
        if sum(i.file_size for i in infos) > total_cap:
            raise Refused("the bundle declares more bytes than the decompression limit")
        for info in infos:
            why = _member_refusal(info)
            if why:
                raise Refused(f"{why}: the bundle is refused")
            cap = MANIFEST_MAX if info.filename == "MANIFEST.json" else total_cap
            if info.file_size > cap:
                raise Refused("an archive member declares more bytes than the limit")
            if info.file_size > CHUNK and info.file_size > ratio * max(1, info.compress_size):
                raise Refused(f"an archive member compresses more than {ratio} to 1: a bomb is refused")
            dst = tmp.joinpath(*info.filename.split("/"))
            dst.parent.mkdir(parents=True, exist_ok=True)
            n = 0
            with z.open(info) as src, open(dst, "wb") as out:
                while True:
                    chunk = src.read(CHUNK)
                    if not chunk:
                        break
                    n += len(chunk)
                    if n > info.file_size or n > cap:
                        raise Refused("an archive member holds more bytes than it declares: refused")
                    out.write(chunk)


def close(tmp: pathlib.Path) -> None:
    shutil.rmtree(tmp, ignore_errors=True)


def check(man: Dict[str, Any], tmp: pathlib.Path) -> Dict[str, Any]:
    """The manifest and every partition checked whole (A08's check per file), then this installation's signature
    and each mandate's seal. Tampered: Refused. Not this installation's: NotSigned."""
    from agentic_core.ops import snapshots as SN
    try:
        B.check_manifest(man)
    except B.Refused as r:
        raise Refused(str(r)) from None
    d = B.manifest_digest(man)
    b = man["bundle"]
    if b.get("manifest_digest") != d:
        raise Refused("the manifest is not the one its digest was made over: a tampered bundle is refused")
    for row in man["files"]:
        why = SN._check_file(tmp / "files" / row["path"], row)
        if why:
            raise Refused(f"{row['path']}: {why}: a tampered bundle is refused")
    sig = b.get("signature")
    if not isinstance(sig, str) or b.get("installation") != B.installation_id() \
            or not hmac.compare_digest(sig, B.sign(d)):
        raise NotSigned(NOT_SIGNED, 403)
    from agentic_core.migration import fidelity as FD
    for mid in b.get("mandates") or []:
        seal = (b.get("mandate_seals") or {}).get(mid)
        try:
            want = FD.keyed(mid, "bundle|" + d, create=False)
        except FD.Refused:
            raise NotSigned("a mandate of this bundle has no key here (it was erased whole, or is another "
                            "installation's): " + NOT_SIGNED, 403) from None
        if not isinstance(seal, str) or not hmac.compare_digest(seal, want):
            raise Refused("a mandate's seal does not hold: a tampered bundle is refused")
    return man


def _rows(tmp: pathlib.Path, name: str) -> List[Any]:
    out = []
    p = tmp / "files" / "bundle" / f"{name}.jsonl"
    if not p.is_file():                                 # an older bundle (check() held it to its own kind's partitions)
        return out
    #  a line feed alone ends a row (G159 review 3): a person's words may hold a character splitlines() ends a line at
    for ln in p.read_bytes().decode("utf-8").split("\n"):
        if ln.strip():
            out.append(json.loads(ln))
    return out


def _authority(man: Dict[str, Any], by: Any, entity: Optional[str]) -> Dict[str, Any]:
    from agentic_core.auth import owner_ids
    from agentic_core.auth.core import auth_enabled
    from agentic_core.migration.spec import person_refusal
    why = person_refusal(by)
    if why:
        raise Refused(why, 403)
    scope = man["bundle"]["scope"]
    uid = owner_ids.account_id_of(by) if auth_enabled() else None
    if "person" in scope:
        if auth_enabled() and scope["person"] != uid:
            raise Refused("a person's bundle is restored by that person only", 403)
        return {"account_id": uid}
    if entity != scope.get("entity"):
        raise Refused("a bundle is restored into the same customer business only: the entity named is not the "
                      "bundle's", 403)
    mids = man["bundle"].get("mandates") or []
    for mid in mids:
        try:
            rec = M.current(mid)
        except M.VersionRewritten:
            continue
        if rec is not None and M.is_representative(by, rec) and not M._revoked(rec):
            return {"account_id": uid, "mandate_id": mid}
    if mids:
        raise Refused("only a person with authority under the mandate (its current representative) restores its "
                      "business's bundle", 403)
    try:
        ent = B._entity(entity)
    except B.Refused:
        raise Refused("no such entity", 404) from None
    if not owner_ids.is_owner(by, ent):
        raise Refused("only the entity's owner restores a bundle of an entity with no mandate", 403)
    return {"account_id": uid}


def _fresh(into: Any) -> pathlib.Path:
    from agentic_core.config import data_path
    #  review 1 of G37: the paths compared as the disk resolves them (links followed), as well as spelled: a folder
    #  reached through a link (a parent that links into the live data root) is the live root's, and is refused
    asked = pathlib.Path(os.path.abspath(str(into)))
    t = pathlib.Path(os.path.realpath(str(into)))
    live = pathlib.Path(os.path.realpath(str(data_path())))
    spelled = pathlib.Path(os.path.abspath(str(data_path())))
    for a, b in ((t, live), (asked, spelled)):
        if a == b or b in a.parents or a in b.parents:
            raise Refused("a bundle is restored into a fresh data root, never the live one, inside it or around it",
                          409)
    if os.path.lexists(asked) and (asked.is_symlink() or not asked.is_dir() or any(asked.iterdir())):
        raise Refused("a restore into a folder that is not empty is refused: nothing is ever overwritten", 409)
    return t


def _journal_lines(mids: List[str]) -> List[Dict[str, Any]]:
    from agentic_core.auth import erase_person as EP
    return [e for e in EP.read_journal(strict=True)
            if e.get("event") == "subject_erased" and e.get("mandate_id") in mids]


def _refs_in(v: Any) -> set:
    """Every source reference a finance or a product record names (and a party's name in an ageing run)."""
    out, stack = set(), [v]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            for k, y in x.items():
                if k in ("source_ref", "statement_ref", "journal_ref", "ref") and isinstance(y, str):
                    out.add(y)
                elif k == "source_refs" and isinstance(y, list):
                    out |= {z for z in y if isinstance(z, str)}
                else:
                    stack.append(y)
        elif isinstance(x, list):
            stack.extend(x)
    return out


def _replay_rows(parts: Dict[str, List[Any]], lines: List[Dict[str, Any]]) -> int:
    """The journal's data-subject erasures, run on the bundle's rows before a byte is written (the same tombstone
    functions the live rows use): a subject erased since the bundle was made is never restored."""
    from agentic_core.auth import erase_person as EP
    from agentic_core.migration import crosswalk as XW, finance as FN, products as PR, reconcile as RC, staging as ST
    n = 0
    for e in lines:
        mid = e["mandate_id"]
        who = {"rule": "the erasure journal's replay", "journal_id": e.get("id")}
        why = "replayed at a bundle's restore"
        if e.get("extent") == "mandate":
            before = len(parts["data"])
            parts["data"] = [r for r in parts["data"] if not str(r.get("store", "")).startswith(f"migrations/{mid}/")]
            n += before - len(parts["data"])
            for name in B.RECORDS:                      # G159: none of the mandate's own records outlives it here
                kept = [r for r in parts[name] if not str(r.get("store", "")).startswith(f"migrations/{mid}/")]
                n += len(parts[name]) - len(kept)
                parts[name] = kept
            continue
        cands = set()
        for r in parts["mappings"]:
            if r.get("store") == f"migrations/{mid}/crosswalk.json":
                cands |= set(XW.source_ids(mid, r["record"]))
        for r in parts["data"]:
            if isinstance(r.get("record"), dict) and r["record"].get("source_ref"):
                cands.add(r["record"]["source_ref"])
        own = {r["store"].split("/", 2)[2]: r["record"] for name in B.RECORDS for r in parts[name]
               if str(r.get("store", "")).startswith(f"migrations/{mid}/")}
        cands |= _refs_in(own)
        refs = EP.subject_refs(e, sorted(cands))
        tomb = ST.tombstone(who, why)
        for r in parts["data"]:
            if str(r.get("store", "")).startswith(f"migrations/{mid}/"):
                d = {r["key"]: r["record"]}
                if ST.tombstone_rows(d, refs, tomb):
                    r["record"] = d[r["key"]]
                    n += 1
        for r in parts["mappings"]:
            if r.get("store") == f"migrations/{mid}/crosswalk.json":
                n += XW.tombstone_doc(mid, r["record"], refs, who, why)
        #  G159: the finance records and the product runs, by the functions the live stores' own erasure runs. The other
        #  three name no data subject (bundle.carry leaves a step's records out)
        if refs and "finance/finance.json" in own:
            n += FN.tombstone_doc(own["finance/finance.json"], refs, why)
        if refs and "finance/reconcile.json" in own:
            n += RC.tombstone_doc(own["finance/reconcile.json"], FN._theirs(refs), tomb)
        if refs and "products.json" in own:
            n += PR.tombstone_doc(own["products.json"], set(refs), tomb)
    #  an erased record is never restored: its tombstone is dropped, as an export drops it
    parts["data"] = [r for r in parts["data"] if not (isinstance(r.get("record"), dict) and r["record"].get("erased"))]
    return n


def _refuse_unreachable(b: Dict[str, Any], mids: List[str], parts: Dict[str, List[Any]],
                        lines: List[Dict[str, Any]], omitted: List[Any]) -> None:
    """G44a: THE RULE of FU-2745, for a data subject whose records are in the business's organisation stores (people,
    channels, messages, meetings, knowledge: migration/assimilate.py). Those stores' erasure runs on the live stores
    only, so a bundle made before the subject's erasure is refused, never restored with them in it; and so is one made
    before a bundle named the mandate its business was born under, which could not tell."""
    from agentic_core.auth import erase_person as EP
    vid = (b.get("scope") or {}).get("entity")
    if vid and not mids:
        rows = B._born_rows(pathlib.Path(M.root()).parent, vid)
        if any(r.get("born") == "parent" for r in rows):
            raise Refused("this bundle was made before a bundle named the mandate its business was born under, so whether "
                          "a person in it was erased since is not known: it is never restored; make a new bundle", 409)
    #  G159: a bundle whose reader could not take the mandate's crosswalk and index cannot tell who is in its
    #  organisation's stores, so any subject of that mandate erased since refuses it
    blind = {o.get("path") for o in omitted if isinstance(o, dict)}
    for e in lines:
        if f"migrations/{e.get('mandate_id')}: the mappings partition" in blind and str(e.get("id")) not in set(
                b.get("erasures_before") or []):
            raise Refused("a data subject was erased after this bundle was made, and it does not hold what would tell "
                          "whether they are in it: it is never restored; make a new bundle", 409)
    for r in parts["mappings"]:
        rel = str(r.get("store") or "")
        if not rel.endswith("/assimilated.json"):
            continue
        refs = {x.get("source_ref") for x in (r["record"].get("records") or {}).values() if isinstance(x, dict)}
        for e in lines:
            if e.get("extent") == "mandate" or e.get("mandate_id") != rel.split("/")[1] \
                    or str(e.get("id")) in set(b.get("erasures_before") or []):
                continue
            if EP.subject_refs(e, sorted(x for x in refs if x)):
                raise Refused("a data subject whose records are in the business's organisation stores was erased after "
                              "this bundle was made: it would bring them back, so it is never restored; make a new "
                              "bundle", 409)


def _by(rows: Any, key: str) -> Dict[Any, Dict[str, Any]]:
    return {r[key]: r for r in rows or [] if isinstance(r, dict) and r.get(key)}


def _gone(was: Any, now: Any) -> bool:
    """Whether an account named then is not named now."""
    return bool(set(was or []) - set(now or []))


def _ended(rel: str, was: Any, now: Any) -> Optional[str]:
    """What this record of a bundle held in force that the live installation's record of it says has ended since, or
    None. Both are the same store's own document."""
    if not isinstance(was, dict) or not isinstance(now, dict):
        return None
    name = rel.rsplit("/", 1)[-1]
    if rel.startswith("migrations/mandates/"):
        if len(now.get("versions") or []) > len(was.get("versions") or []) or (M._revoked(now) and not M._revoked(was)):
            return "a mandate was revoked or changed"
    elif rel.startswith("migrations/") and name == "authority.json":
        if len(now.get("cutovers") or []) > len(was.get("cutovers") or []) \
                or _gone(now.get("approvals_used"), was.get("approvals_used")):
            return "a function was moved or returned, and its approval spent"
    elif rel.startswith("migrations/") and name == "blueprint.json":
        from agentic_core.migration import blueprint as BP
        if _gone(BP.in_force(was), BP.in_force(now)):
            return "an approval of the blueprint was voided"
    elif rel.startswith("migrations/") and name == "equivalence.json":
        for f, r in (was.get("rows") or {}).items():
            live = (now.get("rows") or {}).get(f) or {}
            if [live.get(k) for k in _DECIDED] != [r.get(k) for k in _DECIDED]:
                return "a decision of the equivalence matrix was changed"
    elif rel.startswith("migrations/") and name == "execution.json":
        if _gone(now.get("approvals_used"), was.get("approvals_used")):
            return "an approval was spent by a step"
        for sid, s in (was.get("steps") or {}).items():
            live = (now.get("steps") or {}).get(sid) or {}
            if s.get("state") in _OPEN and live.get("state") not in _OPEN:
                return "a step was done, stopped or taken out of the plan"
    elif rel.startswith("vsb_entities/"):
        if was.get("owner_account_id") != now.get("owner_account_id"):
            return "the business's owner was changed"
        return _ended_in(was, now)
    elif rel.startswith("org/"):
        return _ended_org(rel, was, now)
    return None


#  G159 review - the words this tree's stores end a record with: a field of its own, or a state
_END_FIELD = re.compile(r"^(ended|retired|withdrawn|revoked|removed|voided|cancelled|terminated|closed|archived|deleted|"
                        r"delisted|erased|suspended|stopped|exited|dissolved|declined|rejected|refused|expired|settled|"
                        r"disposed|superseded)(_at|_on|_by)?$")
_END_STATE = re.compile(r"\b(ended|retired|withdrawn|revoked|removed|void|voided|cancelled|terminated|closed|archived|deleted|"
                        r"delisted|erased|suspended|stopped|exited|dissolved|inactive|declined|rejected|refused|expired|settled|"
                        r"disposed|superseded)\b")
_STATES = ("state", "status", "stage", "lifecycle")
#  G159 review 3 - the states a record waits in: one that has left it since was accepted, declined or decided
_PENDING = ("held", "pending", "proposed", "requested", "asked", "offered", "awaiting")


_WHEN = ("timestamp", "written_at", "created_at", "at", "made_at", "text")


def _known_as(r: Any) -> Optional[Tuple[str, Any]]:
    """The field a live row of a list is known by, and its value: its own "id", else its first field that names one of its
    own, else when it was made. Read of the LIVE row alone, whose fields are in its writer's order: a bundle's are sorted,
    so its first one is another (G159 review 3: an ended contract was not found again by it)."""
    if not isinstance(r, dict):
        return None
    k = "id" if r.get("id") else next((k for k, v in r.items() if k.endswith("_id") and isinstance(v, str) and k not in (
        "vsb_id", "owner_id", "creator_id", "owner_account_id", "account_id")), None) or next(
            (k for k in _WHEN if isinstance(r.get(k), str) and r[k]), None)
    return (k, r[k]) if k and isinstance(r[k], (str, int)) else None


class _Live:
    """A live list's rows, found again from a bundle's copy of one."""

    def __init__(self, rows: Any):
        self.by: Dict[str, Dict[Any, Any]] = {}
        self.whole = set()
        for r in rows or []:
            at = _known_as(r)
            if at:
                self.by.setdefault(at[0], {})[at[1]] = r
            else:
                self.whole.add(B.canonical(r))

    def of(self, was: Any) -> Any:
        """The live row this one was a copy of, or None: it is gone."""
        if isinstance(was, dict):
            for k, rows in self.by.items():
                if isinstance(was.get(k), (str, int)) and was[k] in rows:
                    return rows[was[k]]
        return was if B.canonical(was) in self.whole else None


def _the_same_but_for_others(was: Any, now: Any) -> bool:
    """G186: whether a live row is the one a person's bundle holds without its other people (bundle.py without_others): each
    value the same, or said there to be another's."""
    if was == B.LEFT_THERE:
        return True
    if isinstance(was, str) and any(x in was for x in (B.NOT_YOU, B.NOT_YOUR_BUSINESS, B.NOT_YOUR_WORDS, B.ASK_LEFT_OUT)):
        return isinstance(now, str)
    if isinstance(was, dict) and isinstance(now, dict):
        return all(_the_same_but_for_others(v, now[k]) or k == "agent" and v is None if k in now else any(
            x in k for x in (B.NOT_YOU, B.NOT_YOUR_BUSINESS)) for k, v in was.items())
    if isinstance(was, list) and isinstance(now, list):
        return len(was) == len(now) and all(map(_the_same_but_for_others, was, now))
    return B.canonical(was) == B.canonical(now)


def _ended_in(was: Any, now: Any, depth: int = 0, waits: Tuple[str, ...] = ("state",)) -> Optional[str]:
    """Whether a record of the business's own stores that the bundle holds in force carries a mark of its end in the live
    store: the same record, by its place or its id, down to the rows within a row. WAITS: the fields read for a record that
    waited for a decision and has it."""
    if depth > 6:
        return None
    if isinstance(was, dict) and isinstance(now, dict):
        if any(was.get(k) in _PENDING and now.get(k) not in (None, was.get(k)) for k in waits):
            return "a record that waited for a decision was decided"
        for k, v in now.items():
            if str(k).endswith("_ended") and isinstance(v, list) and len(v) > len(was.get(k) or []):
                return "an approval was ended"
            #  FU-3821 - a seat keeps the people who held it as its past: one more there ended since
            if k == "past" and isinstance(v, list) and len(v) > len(was.get(k) or []):
                return "a person's place was ended"
            if (_END_FIELD.match(str(k)) and v and not was.get(k)) or (
                    k in _STATES and isinstance(v, str) and v != was.get(k) and _END_STATE.search(v.lower())):
                return "a record of the business was ended or withdrawn"
        pairs = [(v, now.get(k)) for k, v in was.items()]
    elif isinstance(was, list) and isinstance(now, list):
        live = _Live(now)
        pairs = [(r, live.of(r)) for r in was if isinstance(r, dict)]
    else:
        return None
    return next((why for a, c in pairs for why in [_ended_in(a, c, depth + 1, waits)] if why), None)


_OPEN = ("planned", "queued", "running")
_DECIDED = ("disposition", "capability", "status", "at")
_JUDGED = ("authority.json", "blueprint.json", "equivalence.json", "execution.json")


#  G159 review 2 - lists a record leaves only by its end (living_vsbs.deregister; economy._trim_contracts drops a settled
#  contract alone): the list there and the record gone from it says it ended
_LEAVES = {"living_vsbs.json": "the business was taken off the roster of living businesses",
           "vsb_contracts.json": "a contract was settled, and dropped from the list,"}


def _ended_org(rel: str, was: Dict[str, Any], now: Dict[str, Any]) -> Optional[str]:
    parts = rel.split("/")[2:]
    if parts == ["channels.json"]:
        live = _by(now.get("channels"), "channel_id")
        for cid, c in _by(was.get("channels"), "channel_id").items():
            n = live.get(cid)
            if n is None or _gone(c.get("members"), n.get("members")) or _gone(c.get("posters"), n.get("posters")) \
                    or (n.get("archived_at") and not c.get("archived_at")):
                return "a member was taken out of a channel, or a channel was closed"
    elif parts[0] == "messages" and parts[2:3] == ["seg"]:
        live = _by(now.get("messages"), "message_id")
        for i, m in _by(was.get("messages"), "message_id").items():
            if not m.get("tombstone") and (i not in live or live[i].get("tombstone")):
                return "a message was removed"
    elif parts == ["meetings.json"]:
        live = _by(now.get("meetings"), "meeting_id")
        for i, m in _by(was.get("meetings"), "meeting_id").items():
            if i not in live or _gone(m.get("invitees"), live[i].get("invitees")):
                return "a reader was taken out of a meeting"
    elif parts == ["knowledge.json"]:
        live = _by(now.get("records"), "record_id")
        for i, r in _by(was.get("records"), "record_id").items():
            n = live.get(i)
            if r.get("state") == "active" and (n is None or n.get("state") != "active" or _gone(
                    (r.get("scope") or {}).get("accounts"), (n.get("scope") or {}).get("accounts"))):
                return "a knowledge record was withdrawn, or a reader was taken out of it"
    return None


UNREAD_LIVE = ("a live record of this business could not be read whole, so what ended since the bundle was made is not "
               "known: nothing is restored")
ENDED_SAID = ("{why} after this bundle was made: restoring it would bring back what a person ended, so it is never "
              "restored; make a new bundle")


def _refuse_ended(parts: Dict[str, List[Any]]) -> None:
    """G159: nothing a person ended after the bundle was made is brought back (see the module). A live store that is
    there and cannot be read whole refuses the bundle: what ended is then not known."""
    live_root = pathlib.Path(M.root()).parent
    held: Dict[str, Any] = {}
    for name in B.STORE_PARTITIONS:
        for r in parts[name]:
            rel = str(r.get("store") or "")
            if name == "organisation" and rel != B.COMMERCE and not rel.startswith(("vsb_entities/", "org/vsb-")) \
                    and B.entity_store(rel):
                if rel not in held:
                    held.clear()
                    held[rel] = B._load(live_root, rel)
                    if held[rel] is None and live_root.joinpath(*rel.split("/")).is_file():
                        raise Refused(UNREAD_LIVE, 503)
                    found = _Live(held[rel]) if isinstance(held[rel], list) else None
                live, key = held[rel], r.get("key")
                now = live if key is None else live.get(key) if isinstance(live, dict) else (
                    found.of(r.get("record")) if live else None)
                why = _ended_in(r.get("record"), now)
                if now is None and live is not None and rel in _LEAVES and "settled" != (
                        r["record"].get("status") if isinstance(r.get("record"), dict) else None):
                    why = _LEAVES[rel]
                elif now is None and B.entity_store(rel) == "made" and (live is not None or key is None):
                    why = DELETED                       # G159 review 3: a person deletes these on their own pages
                if why:
                    raise Refused(ENDED_SAID.format(why=why), 409)
                continue
            if not (rel.endswith(".json") and (rel.startswith(("migrations/mandates/", "vsb_entities/", "org/"))
                                               or (rel.startswith("migrations/") and rel.rsplit("/", 1)[-1] in _JUDGED))):
                continue
            if rel not in held:
                held.clear()                            # one live store in hand at a time: a finance store is large
                held[rel] = B._load(live_root, rel)
                if held[rel] is None and live_root.joinpath(*rel.split("/")).is_file():
                    raise Refused(UNREAD_LIVE, 503)
            why = _ended(rel, r.get("record"), held[rel])
            if why:
                raise Refused(ENDED_SAID.format(why=why), 409)


DELETED = "a record was deleted, or taken out of its list,"


def _opted_in(d: Any) -> bool:
    es = d.get("entries") if isinstance(d, dict) else None
    return bool(es) and isinstance(es[-1], dict) and es[-1].get("action") == "opt_in"


def _refuse_ended_person(b: Dict[str, Any], parts: Dict[str, List[Any]]) -> None:
    """G159 review 3 - THE SAME RULE FOR A PERSON'S OWN BUNDLE. What a person ended, withdrew or deleted since it was
    made, or another decided on it, stays so: a delete-everything of theirs the journal holds; and each record of the
    bundle compared with the live store's, read by the same rule that carried it. A record's own file that is gone, or a
    row gone from a store that is there, was deleted. A shared store that is not there at all says nothing."""
    from agentic_core.auth import erase_person as EP
    me = b["scope"]["person"]
    known, carried = b.get("self_deletes_before"), None
    for e in EP.read_journal(strict=True):
        if e.get("event") == "self_deleted" and e.get("user_id") == me and (
                str(e.get("id")) not in known if isinstance(known, list) else str(e.get("at")) >= str(b.get("made_at"))):
            if e.get("store") == "one_thing":       # G193 (FU-3552) - one thing deleted: only a bundle that carries it
                carried = carried or json.dumps(parts, default=str)
                if str(e.get("part")).split(":")[1] not in carried:
                    continue
            raise Refused(ENDED_SAID.format(why="you deleted records of your own"), 409)
    #  G186: a child's records in a guardian's file, once the child's own rules no longer give them to this person
    now = B.children_in(B.live_parts(me))
    if any(k not in now for k in B.children_in(parts.get("own_parts"))):
        raise Refused(ENDED_SAID.format(why=B.CHILD_ENDED_SAID), 409)
    root = pathlib.Path(M.root()).parent
    names, _others = B._accounts(me)
    keys = B._keys_of(me, [n for n in names if n])
    by_store: Dict[str, List[Dict[str, Any]]] = {}
    for r in parts["data"] + parts["organisation"]:
        by_store.setdefault(_safe_rel(r.get("store")), []).append(r)
    for rel, rows in by_store.items():
        p = root.joinpath(*rel.split("/"))
        if not p.is_file():
            if any(r.get("key") is None for r in rows):
                raise Refused(ENDED_SAID.format(why=DELETED), 409)
            continue
        if rel.endswith(".json") and B._load(root, rel) is None:
            raise Refused(UNREAD_LIVE.replace("this business", "yours"), 503)
        live = list(B.person_rows(root, rel, me, keys))
        ends = _ended if rel.startswith("vsb_entities/") else (lambda _rel, was, now: _ended_in(was, now))
        listed = _Live([x.get("record") for x in live if str(x.get("key")).startswith(("item", "sqlite:"))])
        keyed = {x.get("key"): x.get("record") for x in live}
        for r in rows:
            was, key = r.get("record"), r.get("key")
            if str(key).startswith(("item", "sqlite:")):
                now = listed.of(was) or next((x["record"] for x in live if _the_same_but_for_others(was, x.get("record"))
                                              or rel in B.ASKS and B.same_ask(was, x.get("record"))), None)
            else:
                now = keyed.get(key)
            if now is None:
                raise Refused(ENDED_SAID.format(why=DELETED), 409)
            if isinstance(was, list) and isinstance(now, list):         # one part of a document: its rows each
                there = _Live(now)
                if any(there.of(x) is None for x in was):
                    raise Refused(ENDED_SAID.format(why=DELETED), 409)
            why = "a consent was withdrawn" if _opted_in(was) and not _opted_in(now) else ends(rel, was, now)
            if why:
                raise Refused(ENDED_SAID.format(why=why), 409)


def _safe_rel(rel: Any) -> str:
    from agentic_core import older_copies, owner_stores
    from agentic_core.migration import screens as SC
    from agentic_core.ops import snapshots as SN
    if not isinstance(rel, str) or not rel or "\\" in rel or SC.unsafe_name(rel):
        raise Refused("a store row names a path that leaves the data root: refused")
    try:
        owners = owner_stores.names()
    except Exception as exc:                            # noqa: BLE001 - never on without the list
        raise Refused("where the Owner's own records are kept could not be told: refused", 503) from exc
    #  the name as the disk will hold it (review 1 of G188): "NAME/." is NAME
    named = owner_stores.as_on_disk(rel).casefold()
    if named in SN.NEVER_RESTORED or owner_stores.is_one(rel, owners) or older_copies.platform_alone(rel) \
            or SN.CREDENTIAL.search(named.rsplit("/", 1)[-1]) and named not in SN.NO_CREDENTIAL:
        raise Refused("a store row names a store no restore writes: refused")
    return rel


def _write_rows(into: pathlib.Path, rows: List[Dict[str, Any]]) -> int:
    from agentic_core.config import atomic_write_json, store_lock
    by_store: Dict[str, List[Dict[str, Any]]] = {}
    for r in rows:
        by_store.setdefault(_safe_rel(r.get("store")), []).append(r)
    n = 0
    for rel, rs in sorted(by_store.items()):
        p = into.joinpath(*rel.split("/"))
        if into.resolve() not in p.resolve().parents:
            raise Refused("a store row names a path that leaves the data root: refused")
        p.parent.mkdir(parents=True, exist_ok=True)
        with store_lock(p):
            if rel.endswith((".jsonl", ".log")):
                with open(p, "a", encoding="utf-8", newline="\n") as f:
                    for r in rs:                        # in the bundle's order, the store's own
                        f.write(json.dumps(r["record"], ensure_ascii=False, sort_keys=True) + "\n")
            elif rel.endswith((".db", ".sqlite")):
                _write_sqlite(p, rs)
            elif any(r.get("key") is None for r in rs):
                atomic_write_json(p, rs[0]["record"])
            elif all(r.get("key") == "item" for r in rs):
                atomic_write_json(p, [r["record"] for r in rs])  # in the bundle's order, the store's own
            else:
                atomic_write_json(p, {str(r["key"]): r["record"] for r in rs})
        n += len(rs)
    return n


def _set_times(into: pathlib.Path, recovery: List[Any]) -> None:
    """G159: each restored store given the time its file had, so a page that orders by it lists as it did. An older
    bundle holds none, and a time a disk refuses changes no byte of a store."""
    times = next((r["times"] for r in recovery if isinstance(r, dict) and isinstance(r.get("times"), dict)), {})
    for rel, t in times.items():
        p = into.joinpath(*_safe_rel(rel).split("/"))
        if isinstance(t, int) and not isinstance(t, bool) and p.is_file():
            try:
                os.utime(p, ns=(t * 1000, t * 1000))
            except (OSError, OverflowError):
                continue


def _write_sqlite(p: pathlib.Path, rows: List[Dict[str, Any]]) -> None:
    con = sqlite3.connect(str(p))
    try:
        for r in rows:
            _, table, rowid = str(r["key"]).split(":", 2)
            if not B._IDENT.match(table) or not all(B._IDENT.match(str(c)) for c in r["record"]):
                raise Refused("a SQLite row names a table or a column that is not a plain name: refused")
            cols = list(r["record"])
            con.execute(f'CREATE TABLE IF NOT EXISTS "{table}" ({", ".join(chr(34) + c + chr(34) for c in cols)})')
            con.execute(f'INSERT INTO "{table}" (rowid, {", ".join(chr(34) + c + chr(34) for c in cols)}) '
                        f'VALUES ({", ".join("?" for _ in range(len(cols) + 1))})',
                        [int(rowid)] + [r["record"][c] for c in cols])
        con.commit()
    finally:
        con.close()


def restore(path: Any, into: Any, *, by: Any, entity: Optional[str] = None) -> Dict[str, Any]:
    """This installation's own signed bundle into a fresh data root, by a person with authority under its mandate,
    into the same business only; the journal replayed; the round trip checked. Returns counts and the round trip."""
    from agentic_core.auth import erase_person as EP
    from agentic_core.config import atomic_write_json
    into_root = _fresh(into)
    _sweep(into_root)
    t = into_root.with_name(f".{into_root.name}.{uuid.uuid4().hex[:12]}.restoring")
    man, tmp = open_bundle(path)
    try:
        check(man, tmp)
        who = _authority(man, by, entity)
        #  review 1 of G37: an exited business takes no restore until a person with authority under its mandate
        #  reopens it (mandate.reopen)
        if "entity" in man["bundle"]["scope"] and M.exited(man["bundle"]["scope"]["entity"]):
            raise Refused(M.EXITED, 409)
        b = man["bundle"]
        was, now = b.get("accounts_erased_before"), B.erasure_ids(("erased",))
        #  a seal (G159 review 2), or an older bundle's list of the lines themselves
        if not (hmac.compare_digest(was, B.erased_seal(b.get("bundle_id"), now)) if isinstance(was, str) else
                isinstance(was, list) and not set(now) - set(was)):
            raise Refused("an account's erasure was journalled after this bundle was made: its records could bring an "
                          "erased person back, so it is never restored; make a new bundle", 409)
        parts = {name: _rows(tmp, name) for name in B.PARTITIONS}
        mids = list(b.get("mandates") or [])
        subj = _journal_lines(mids)
        _refuse_unreachable(b, mids, parts, subj, man.get("omitted") or [])
        _refuse_ended_person(b, parts) if "person" in b["scope"] else _refuse_ended(parts)
        left = 0                                        # G159: which signed mandate was charged is never put back
        for name in B.STORE_PARTITIONS:
            kept_rows = [r for r in parts[name] if r.get("store") != B.COMMERCE]
            left += len(parts[name]) - len(kept_rows)
            parts[name] = kept_rows
        #  G159 review: a bundle made before the business's own stores were named holds rows that are not its own
        vid, other = b["scope"].get("entity"), 0
        if vid:
            ent = next((r.get("record") for r in parts["organisation"] if r.get("store") == f"vsb_entities/{vid}.json"), None)
            own = [B.own_row(r, vid, ent) for r in parts["organisation"]]
            other = sum(x is None for x in own)
            parts["organisation"] = [x for x in own if x is not None]
        replayed = _replay_rows(parts, subj)
        t.mkdir(parents=True, exist_ok=True)
        written = _write_rows(t, [r for name in B.STORE_PARTITIONS for r in parts[name]])
        kept = t / "migration_bundle"
        kept.mkdir(parents=True, exist_ok=True)
        for name in b["partitions"]:
            if name in B.STORE_PARTITIONS:
                continue
            with open(kept / f"{name}.jsonl", "w", encoding="utf-8", newline="\n") as f:
                for r in parts[name]:
                    f.write(B.canonical(r) + "\n")
        #  the journal's lines for the bundle's mandates go with the fresh root, the HOLD beside them: a server started
        #  on it replays them before it serves anything, and only a replay that finished whole takes the hold away
        if subj:
            with open(t / EP.JOURNAL_NAME, "w", encoding="utf-8", newline="\n") as f:
                for e in subj:
                    f.write(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n")
            atomic_write_json(t / EP.HOLD_NAME, {"why": "a bundle was restored into this root and its erasure "
                                                        "journal's replay has not run here yet",
                                                 "at": B._now()})
        _set_times(t, parts["recovery"])
        back = B.rows_of(b["scope"], t)
        want = {n: [json.loads(B.canonical(r)) for r in parts[n]] for n in B.PARTITIONS}
        differ = [n for n in B.PARTITIONS if B.canonical(back[n]) != B.canonical(want[n])]
        _put_in_place(t, into_root)
        return {"restored_into": str(into_root), "bundle": b.get("bundle_id"), "scope": b["scope"], "rows": written,
                "replayed": replayed, "journal_lines": len(subj), "by": who,
                "lacks": B.lacks(man), "left_out": ([f"{B.COMMERCE}: {left} row(s): an older copy would forget which signed "
                                                     "mandate was charged, so none is put back"] if left else []) +
                (["rows of stores that are not the business's own, which a bundle carries no longer: none is put back"]
                 if other else []),
                "round_trip": "equal on canonical forms" if not differ else {"differ": differ},
                "said": "nothing live was touched: a fresh data root; point DATA_DIR at it to use it, and the server "
                        "replays the erasure journal there before it serves"}
    finally:
        close(tmp)
        shutil.rmtree(t, ignore_errors=True)            # nothing half restored is ever left (G159 review 2)


LEFT_FOR = 24 * 3600


def _sweep(into: pathlib.Path) -> None:
    """G159 review 3: what a killed restore left (its unfinished root beside the folder, the bundle it had opened) holds a
    business's or a person's records and nothing ever removed it. Only names this module makes, a day old."""
    _remove_old(into.parent, re.compile(r"\." + re.escape(into.name) + r"\.[0-9a-f]{12}\.restoring\Z"))
    sweep_opened()


def sweep_opened() -> int:
    """The bundles a killed restore had opened in the machine's temporary folder: also as a server starts (app_mvp.py), so
    that they do not wait there for another restore (G186). How many went; never raises."""
    return _remove_old(pathlib.Path(tempfile.gettempdir()), re.compile(r"ws-bundle-[a-z0-9_]{8}\Z"))


def _remove_old(base: pathlib.Path, made: "re.Pattern[str]") -> int:
    old, n = time.time() - LEFT_FOR, 0
    try:
        for p in base.iterdir():
            try:
                if made.match(p.name) and p.is_dir() and not p.is_symlink() and p.stat().st_mtime < old:
                    shutil.rmtree(p, ignore_errors=True)
                    n += 1
            except OSError:
                continue
    except OSError:                                         # no such folder, or not this process's to read
        pass
    return n


def _put_in_place(made: pathlib.Path, into: pathlib.Path) -> None:
    """The root, made whole beside the folder asked for, takes its name in one step: a restore a kill or a full disk stops
    leaves that folder as it was. A folder that filled meanwhile is never written over."""
    try:
        if into.is_dir():
            into.rmdir()                                # empty, or refused
        os.rename(made, into)
    except OSError:
        if into.is_dir() and not any(into.iterdir()):   # a mounted folder: it cannot be renamed over
            #  G159 review 3: never filled piece by piece (a kill left half a root there, and two at once mixed theirs)
            raise Refused("this folder cannot take the restored root in one step (a disk mounted there): nothing was "
                          "restored; name a new folder inside it", 409) from None
        if not into.exists():
            into.mkdir(parents=True, exist_ok=True)
        raise Refused("the folder a bundle is restored into was filled, or could not be written: nothing was restored",
                      409) from None


def to_quarantine(mandate_id: str, path: Any, *, by: Any) -> Dict[str, Any]:
    """A foreign bundle (or any bundle this installation did not sign) as a source under a mandate: copied, bounded,
    into the mandate's quarantine zone and screened like any customer file (staging.new_upload, staging.land: BM-04's
    screens, BM-05's quarantine). Only the mandate's representative."""
    from agentic_core.migration import staging as ST
    rec = M.current(mandate_id) if M.valid_id(mandate_id) else None
    if rec is None or not M.is_representative(by, rec):
        raise Refused("no such mandate", 404)
    p = pathlib.Path(str(path))
    if not p.is_file() or p.is_symlink():
        raise Refused("no such bundle file (a link is never followed)", 404)
    if p.stat().st_size > BUNDLE_BYTES_MAX:
        raise Refused("the bundle is larger than a bundle may be")
    try:
        item_id, dst = ST.new_upload(mandate_id)
    except ST.Refused as r:
        raise Refused(str(r), r.status) from None
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(p, dst)
    try:
        return ST.land(mandate_id, item_id, "a foreign bundle.zip", by=by)
    except ST.Refused as r:
        raise Refused(str(r), r.status) from None
