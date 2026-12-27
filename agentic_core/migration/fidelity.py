"""THE DATA FIDELITY LEDGER (W3109, merged round G24 BM-08; P16.11): EXACTLY ONE DISPOSITION PER RECORD, COUNTED BY
IDENTITY, UNDER A PER-MANDATE KEY.

THE PER-MANDATE KEY. Each mandate has one secret key, K_mandate: 32 random bytes in
data/migrations/keys/<mandate_id>.key (made on first use, readable by the server's user only, never tracked, never
exported, never copied into a snapshot: agentic_core/ops/snapshots.py omits every *.key). Every digest this module and the crosswalk keep is
HMAC-SHA256(K_mandate, ...): a record's source reference, a match key's value (FU-2714: crosswalk._key). Without the key
no digest can be recomputed from the mandate's id or a guessed value. ERASING THE WHOLE MANDATE REMOVES ITS KEY
(clause 3): the ledger's counts and digests stay, no longer linkable to anything, and the customer entity is kept
(decision 19). A key once erased is never made again for that mandate. One data subject's erasure does NOT touch the
key (that would cut every other subject's linkage): it is BM-17's (P16.11a, merged round G37).

THE LEDGER. Per (mandate, source, snapshot) one ledger {ledger_id, source, snapshot, count, source_set_digest,
dispositions: {d: {count, members: [digest, ...]}}, ...}, the dispositions DISPOSITIONS:
  operational, historical, federated, quarantined, approved_exclusion, failed, unresolved.
ACCOUNTING BY IDENTITY SETS: the source set is the set of the snapshot's source references (a reference read twice is
one identity, never two rows); every identity has EXACTLY ONE disposition: one with two or none is refused (clause 1),
and so is a disposition naming an identity the source set does not hold. The source set is the disjoint union of the
dispositions, so the counts reconcile exactly (clause 2: check() re-proves it at every read). approved_exclusion needs a
PERSON's approval of migration.exclude (MEDIUM), bound to the ledger's source, snapshot and the excluded members'
digest, read through approvals.authorise, the approver still the mandate's representative.

THE RECONCILIATION REPORT (reconcile): counts by identity, the sums of declared numeric fields (exact decimals: a binary
float is refused), digests; a check that read only some records says "sampled n of N", never "complete".

THE LINEAGE RECORD (LINEAGE_FIELDS; integration I15 of rounds v2: ONE lineage record type, which OS-08a's lineage
records (G29) reuse): PROV-shaped JSON {entity, activity, agent, used, wasGeneratedBy} per batch, ids and keyed digests
only ("PROV-shaped, unverified against the recommendation": the W3C text was not reachable when it was designed).
OpenLineage is only an export, after launch.

A LEDGER NAMES NO PERSONAL CONTENT: members are keyed digests, the sums are totals, and a source reference is never
kept. Ledgers are the mandate's records (data/migrations/<mandate_id>/fidelity.json), reached as a customer entity's
records are (crosswalk.reach: the representative, or an administrator under a current grant). Nothing here calls a
model, sets a switch, reaches the network or deletes anything but the key a whole mandate's erasure removes."""
from __future__ import annotations

import datetime
import hashlib
import hmac
import os
import pathlib
import secrets
import uuid
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, Iterable, List, Optional

from agentic_core.migration import mandate as M

API = "fidelity/1"
DISPOSITIONS = ("operational", "historical", "federated", "quarantined", "approved_exclusion", "failed", "unresolved")
EXCLUDE_KIND = "migration.exclude"
KEY_BYTES = 32
SAMPLED = "sampled {n} of {total}"
LINEAGE_NOTE = "PROV-shaped, unverified against the recommendation"
#  THE ONE LINEAGE RECORD TYPE (I15): its fields, in this order; OS-08a (G29) writes the same record
LINEAGE_FIELDS = ("type", "note", "entity", "activity", "agent", "used", "wasGeneratedBy")
LINEAGE_TYPE = "workstation-lineage/1"


class Refused(ValueError):
    def __init__(self, why: str, status: int = 422):
        super().__init__(why)
        self.status = status


class KeyErased(Refused):
    """The mandate's key was removed with the whole mandate's erasure: no digest can be recomputed."""


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ── the per-mandate key ───────────────────────────────────────────────────────────────────────────────────────────

def key_path(mandate_id: Any) -> pathlib.Path:
    """data/migrations/keys/<mandate_id>.key; the id checked before the join."""
    if not M.valid_id(mandate_id):
        raise Refused("not a mandate id", 404)
    return M.root() / "keys" / f"{mandate_id}.key"


def _path(mandate_id: str) -> pathlib.Path:
    return M.zone_path(mandate_id, "fidelity.json")


def _new() -> Dict[str, Any]:
    return {"api": API, "key": {"made_at": None, "erased_at": None}, "ledgers": {}, "exclusions_used": [],
            "lineage": []}


def _read(mandate_id: str) -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    return read_json_strict(_path(mandate_id), _new, expect=dict)


def _write(mandate_id: str, doc: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    p = _path(mandate_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(p, doc)


def _lock(mandate_id: str):
    from agentic_core.config import store_lock
    return store_lock(_path(mandate_id))


def key(mandate_id: str, *, create: bool = False) -> bytes:
    """The mandate's secret key. Made on first use when create is true (never again once a whole mandate's erasure
    removed it: KeyErased); never returned for a mandate that does not exist."""
    p = key_path(mandate_id)
    if p.is_file() and not p.is_symlink():
        b = p.read_bytes()
        if len(b) == KEY_BYTES:
            return b
        raise Refused("the mandate's key is not whole; no digest is made with it", 409)
    if M.current(mandate_id) is None:
        raise Refused("no such mandate", 404)
    with _lock(mandate_id):
        doc = _read(mandate_id)
        if doc["key"].get("erased_at"):
            raise KeyErased("the mandate's key was removed with its whole erasure: no digest can be recomputed", 410)
        if not create:
            raise Refused("the mandate has no key yet", 409)
        if p.is_file() and not p.is_symlink():
            return p.read_bytes()
        p.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(p), os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
        try:
            b = secrets.token_bytes(KEY_BYTES)
            os.write(fd, b)
            os.fsync(fd)
        finally:
            os.close(fd)
        doc["key"]["made_at"] = _now()
        _write(mandate_id, doc)
        return b


def keyed(mandate_id: str, text: str, *, create: bool = True) -> str:
    """HMAC-SHA256 under the mandate's key, hex. The one keyed digest of every module under migration/.
    A KNOWN LIMIT, ACCEPTED (FU-2746): a digest or seal of a short customer id can be brute-forced by whoever holds
    the server's key; that holder already holds the data, so these digests are never anonymisation against them."""
    return hmac.new(key(mandate_id, create=create), str(text).encode("utf-8"), hashlib.sha256).hexdigest()


def member(mandate_id: str, source_ref: str) -> str:
    """A record's digest: HMAC-SHA256(K_mandate, source_ref). Never the reference, never a value of the record."""
    return keyed(mandate_id, "member|" + str(source_ref))


def _set_digest(digests: Iterable[str]) -> str:
    return hashlib.sha256("\n".join(sorted(digests)).encode("utf-8")).hexdigest()


# ── the ledger ────────────────────────────────────────────────────────────────────────────────────────────────────

def _person(by: Any) -> Dict[str, Any]:
    from agentic_core.auth import owner_ids
    from agentic_core.auth.core import auth_enabled
    from agentic_core.migration.spec import person_refusal
    why = person_refusal(by)
    if why:
        raise Refused(why, 403)
    return {"account_id": owner_ids.account_id_of(by) if auth_enabled() else None,
            "signin": "on" if auth_enabled() else "off"}


def _identities(source_refs: Any) -> List[str]:
    if not isinstance(source_refs, (list, tuple, set, frozenset)):
        raise Refused("the source set is a list of source references")
    out = []
    for r in source_refs:
        if not isinstance(r, str) or not r:
            raise Refused("each source reference is a non-empty text")
        out.append(r)
    return sorted(set(out))                             # BY IDENTITY: a reference read twice is one record


def exclusion_args(mandate_id: str, source: str, snapshot: str, excluded: Iterable[str]) -> Dict[str, Any]:
    """What a person's migration.exclude approval is bound to: the ledger's source and snapshot and the digest of
    the excluded members (never their references)."""
    ds = [member(mandate_id, r) for r in sorted(set(excluded))]
    return {"ledger": f"{source}|{snapshot}", "members_digest": _set_digest(ds), "count": len(ds)}


def _exclusion_refusal(mandate_id: str, args: Dict[str, Any], approval_id: Any, used: List[str]) -> Optional[str]:
    from agentic_core.migration import execute as X
    from agentic_core.ops import approvals as A
    if not isinstance(approval_id, str) or not approval_id:
        return "an approved exclusion needs a person's approval of migration.exclude"
    if approval_id in used:
        return "this approval was used for an exclusion already; an approval is one exclusion's"
    env = A.machine_environment()[0]
    ex = {"action_id": EXCLUDE_KIND, "targets": [mandate_id], "args": args, "approval_id": approval_id,
          "digest": A.execution_digest(EXCLUDE_KIND, [mandate_id], args, env), "executor": dict(X.RUNNER)}
    try:
        ok = A.authorise(ex)
    except A.Refused as r:
        return f"the exclusion's approval does not hold ({r.code}): {r.reason}"[:300]
    return X._standing(M.current(mandate_id), ok["approver"], ok.get("ratifier"))


def account(mandate_id: str, source: str, snapshot: str, source_refs: Any, dispositions: Any, *, by: Any,
            approval_id: Optional[str] = None) -> Dict[str, Any]:
    """One snapshot's ledger: every identity of the source set given exactly one disposition. dispositions:
    {disposition: [source_ref, ...]}. Refused: an identity with two dispositions or none, an identity the source set
    does not hold, an unknown disposition, an approved exclusion without a person's approval bound to it."""
    if not M.valid_id(mandate_id):
        raise Refused("no such mandate", 404)
    rec = M.current(mandate_id)
    if rec is None or not M.is_representative(by, rec):
        raise Refused("no such mandate", 404)
    who = _person(by)
    if not (isinstance(source, str) and source and isinstance(snapshot, str) and snapshot):
        raise Refused("a ledger names its source and its snapshot")
    ids = _identities(source_refs)
    if not isinstance(dispositions, dict) or set(dispositions) - set(DISPOSITIONS):
        raise Refused(f"dispositions are some of {', '.join(DISPOSITIONS)}")
    seen: Dict[str, str] = {}
    for d in DISPOSITIONS:
        for r in sorted(set(dispositions.get(d) or [])):
            if r in seen:
                raise Refused("a record has two dispositions; each record has exactly one")
            seen[r] = d
    held = set(ids)
    if set(seen) - held:
        raise Refused("a disposition names a record the snapshot's source set does not hold")
    if held - set(seen):
        raise Refused(f"{len(held - set(seen))} record(s) of the source set have no disposition; each has exactly one")
    excluded = [r for r, d in seen.items() if d == "approved_exclusion"]
    doc = _read(mandate_id)
    ledger_args = exclusion_args(mandate_id, source, snapshot, excluded) if excluded else None
    if excluded:
        why = _exclusion_refusal(mandate_id, ledger_args, approval_id,
                                 list(doc.get("exclusions_used") or []))
        if why:
            raise Refused(why, 403)
    parts = {d: sorted(member(mandate_id, r) for r, x in seen.items() if x == d) for d in DISPOSITIONS}
    all_digests = [member(mandate_id, r) for r in ids]
    ledger = {"ledger_id": "fl-" + uuid.uuid4().hex[:16], "source": source[:120], "snapshot": snapshot[:120],
              "count": len(ids), "source_set_digest": _set_digest(all_digests),
              "dispositions": {d: {"count": len(parts[d]), "members": parts[d]} for d in DISPOSITIONS},
              "made_at": _now(), "by": who, "approval_id": approval_id if excluded else None,
              "accounting": "by identity: a source reference read twice is one record", "erased": []}
    check(ledger)
    from agentic_core.migration import execute as X
    with X.held(mandate_id), _lock(mandate_id):
        doc = _read(mandate_id)
        if doc["key"].get("erased_at"):
            raise KeyErased("the mandate's key was removed with its whole erasure", 410)
        #  review 2 of G24: the approval's single use is read again under the lock (two accounts racing one
        #  approval: only the first is kept)
        if excluded and approval_id in (doc.get("exclusions_used") or []):
            raise Refused("this approval was used for an exclusion already; an approval is one exclusion's", 403)
        if excluded:                                    # review 1 of G180 - and the person who gave it, read again here
            why = _exclusion_refusal(mandate_id, ledger_args, approval_id, [])
            if why:
                raise Refused(why, 403)
        doc["ledgers"][ledger["ledger_id"]] = ledger
        if excluded:
            doc.setdefault("exclusions_used", []).append(approval_id)
        _write(mandate_id, doc)
    return ledger


def check(ledger: Dict[str, Any]) -> Dict[str, Any]:
    """The counts reconcile exactly: the dispositions are disjoint and their union is the source set, member for
    member (the source set's digest re-made from the parts), and each part's count is its members' number."""
    parts = ledger.get("dispositions") or {}
    if set(parts) != set(DISPOSITIONS):
        raise Refused("a ledger holds every disposition, each with its count and members")
    union: List[str] = []
    for d in DISPOSITIONS:
        ms = parts[d].get("members") or []
        if parts[d].get("count") != len(ms) or len(set(ms)) != len(ms):
            raise Refused(f"the {d} part's count is not its members' number")
        union.extend(ms)
    if len(union) != len(set(union)):
        raise Refused("two dispositions hold the same record: the parts are not disjoint")
    if len(union) != ledger.get("count") or _set_digest(union) != ledger.get("source_set_digest"):
        raise Refused("the dispositions do not add up to the source set exactly")
    return ledger


def ledgers(mandate_id: str, user: Any) -> List[Dict[str, Any]]:
    from agentic_core.migration import crosswalk as XW
    XW.reach(mandate_id, user, "read", kind="migration_fidelity")
    return [check(dict(v)) for v in _read(mandate_id)["ledgers"].values()]


def unaccounted(mandate_id: str, made: List[Dict[str, Any]]) -> int:
    """How many records the mandate's staging holds that no ledger of MADE names: a source nobody accounted for is
    counted, never passed over because another source's ledger reconciles. An erased record is not one."""
    from agentic_core.migration import staging as ST
    held = [r for r, x in ST._read(mandate_id)["records"].items() if not x.get("erased")]
    if not held:
        return 0
    named = {m for lg in made for d in (lg.get("dispositions") or {}).values() for m in d.get("members") or []}
    k = key(mandate_id, create=False)
    return sum(1 for r in held if hmac.new(k, f"member|{r}".encode("utf-8"), hashlib.sha256).hexdigest() not in named)


def _decimal(v: Any, field: str) -> Decimal:
    if isinstance(v, float):
        raise Refused(f"{field}: a binary float is refused; a sum is made of exact decimals")
    if isinstance(v, bool):
        raise Refused(f"{field}: a true or false is not a number")
    try:
        d = Decimal(str(v).strip()) if not isinstance(v, (int, Decimal)) else Decimal(v)
    except (InvalidOperation, ValueError):
        raise Refused(f"{field}: not an exact number") from None
    if not d.is_finite():
        raise Refused(f"{field}: not a finite number")
    return d


def reconcile(mandate_id: str, source_rows: List[Dict[str, Any]], target_rows: List[Dict[str, Any]],
              numeric_fields: Iterable[str], *, sample: Optional[int] = None) -> Dict[str, Any]:
    """Source against target, by identity: counts, the sums of the declared numeric fields (exact), the digests of
    the identities missing on either side, and, for a check of values that read only some records, "sampled n of N"
    (never "complete"). Rows: {source_ref, values}."""
    fields = [str(f) for f in numeric_fields]

    def side(rows: List[Dict[str, Any]]):
        by: Dict[str, Dict[str, Any]] = {}
        for r in rows:
            ref = r.get("source_ref") if isinstance(r, dict) else None
            if not isinstance(ref, str) or not ref:
                raise Refused("each row names its source reference")
            by[ref] = r.get("values") or {}
        sums = {f: sum((_decimal(v.get(f, 0) or 0, f) for v in by.values()), Decimal(0)) for f in fields}
        return by, sums
    src, ssum = side(source_rows)
    dst, dsum = side(target_rows)
    missing = sorted(member(mandate_id, r) for r in set(src) - set(dst))
    extra = sorted(member(mandate_id, r) for r in set(dst) - set(src))
    both = sorted(set(src) & set(dst))
    n = len(both) if sample is None else max(0, min(int(sample), len(both)))
    differ = [member(mandate_id, r) for r in both[:n] if any(_decimal(src[r].get(f, 0) or 0, f)
                                                             != _decimal(dst[r].get(f, 0) or 0, f) for f in fields)]
    return {"counts": {"source": len(src), "target": len(dst), "by": "identity"},
            "sums": {f: {"source": str(ssum[f]), "target": str(dsum[f]), "equal": ssum[f] == dsum[f]} for f in fields},
            "missing": missing, "extra": extra, "values_differ": differ,
            "values_checked": SAMPLED.format(n=n, total=len(both)),
            "reconciled": not missing and not extra and not differ and all(ssum[f] == dsum[f] for f in fields)}


# ── the lineage record (I15: the ONE type) ────────────────────────────────────────────────────────────────────────

def lineage_record(entity: Dict[str, Any], activity: Dict[str, Any], agent: Dict[str, Any], used: List[str],
                   generated: List[str]) -> Dict[str, Any]:
    """One lineage record of the one type: ids and digests only. OS-08a (G29) makes its records with this."""
    rec = {"type": LINEAGE_TYPE, "note": LINEAGE_NOTE, "entity": dict(entity), "activity": dict(activity),
           "agent": dict(agent), "used": list(used), "wasGeneratedBy": list(generated)}
    return check_lineage(rec)


def check_lineage(rec: Any) -> Dict[str, Any]:
    if not isinstance(rec, dict) or tuple(rec) != LINEAGE_FIELDS or rec.get("type") != LINEAGE_TYPE:
        raise Refused(f"a lineage record has exactly the fields {', '.join(LINEAGE_FIELDS)}, in that order")
    if not all(isinstance(x, str) for x in rec["used"] + rec["wasGeneratedBy"]):
        raise Refused("a lineage record's used and wasGeneratedBy are ids or digests")
    return rec


def lineage(mandate_id: str, ledger_id: str, user: Any) -> Dict[str, Any]:
    """The PROV-shaped lineage of one ledger's batch: the snapshot used, the ledger generated, the person who
    accounted it (by account id), and the members by keyed digest only."""
    from agentic_core.migration import crosswalk as XW
    XW.reach(mandate_id, user, "read", kind="migration_fidelity")
    lg = _read(mandate_id)["ledgers"].get(ledger_id)
    if not isinstance(lg, dict):
        raise Refused("no such ledger", 404)
    check(lg)
    return lineage_record(
        {"id": lg["ledger_id"], "kind": "fidelity ledger", "source_set_digest": lg["source_set_digest"]},
        {"id": f"account:{lg['ledger_id']}", "kind": "migration accounting", "at": lg["made_at"]},
        {"id": str((lg.get("by") or {}).get("account_id") or "the one person of this install"), "kind": "person"},
        [f"snapshot:{lg['source']}|{lg['snapshot']}"],
        [f"ledger:{lg['ledger_id']}"])


# ── erasure (a row of the one erasure journal's table) ────────────────────────────────────────────────────────────

def erase_hook(mandate_id: str, source_refs: Optional[List[str]], who: Dict[str, Any], reason: str) -> int:
    """The journal's data-subject row "migrations/fidelity" (agentic_core/auth/erase_person.py SUBJECT_HOOKS).
    source_refs None (the whole mandate): the key is removed, so no digest can be recomputed; the ledgers' counts and
    digests are kept, no longer linkable, and the entity is kept (decision 19). One subject (a list): the key is
    never touched (it would cut every other subject's linkage): the subject's member digests join the mandate's
    ERASED SET (merged round G37, BM-17: erase_subject_digests). Run again by the replay after a restore, it removes a
    key the restore brought back, or adds digests the restore took out, and counts only that."""
    if not M.valid_id(mandate_id):
        return 0
    if source_refs is not None:
        return erase_subject_digests(mandate_id, source_refs, who, reason)
    p = key_path(mandate_id)
    n = 0
    if not M.zone_path(mandate_id).is_dir():             # a mandate's folder that is gone is never made again
        if os.path.lexists(p):
            p.unlink()
            n = 1
        return n
    with _lock(mandate_id):
        if os.path.lexists(p):
            p.unlink()
            n = 1
        doc = _read(mandate_id)
        if not doc["key"].get("erased_at"):             # the marker: a key is never made again for this mandate
            doc["key"]["erased_at"] = _now()
            doc["key"]["erased_by"] = dict(who or {})
            doc["key"]["why"] = str(reason or "")[:200]
            _write(mandate_id, doc)
    return n


def erase_subject_digests(mandate_id: str, source_refs: List[str], who: Dict[str, Any], reason: str) -> int:
    """Merged round G37 (BM-17, P16.32): ONE data subject's erasure in the ledgers. The key is kept (every other
    subject's digests stay recomputable); the subject's member digests (keyed, never a reference or a value) join the
    mandate's erased set {members, lines: [{erased_at, journal_id, reason, by, count}]} and each ledger's own "erased"
    list where it holds them. No count, member or disposition changes, so every ledger still balances (check()).
    Minimised evidence: digests, when, the journal line, why and who acted (an account id), never a name, an email or a
    source value. Counts only the digests it added (a replay that finds them there adds none)."""
    if not source_refs or not _path(mandate_id).exists():
        return 0
    try:
        k = key(mandate_id, create=False)
    except Refused:                                     # no key (none made yet, or the whole mandate erased): nothing
        return 0
    ds = sorted({hmac.new(k, ("member|" + str(r)).encode("utf-8"), hashlib.sha256).hexdigest()
                 for r in source_refs if isinstance(r, str)})
    with _lock(mandate_id):
        doc = _read(mandate_id)
        er = doc.setdefault("erased_set", {"members": [], "lines": []})
        have = set(er.get("members") or [])
        new = [d for d in ds if d not in have]
        changed = False
        for lg in doc["ledgers"].values():
            held = {m for part in (lg.get("dispositions") or {}).values() for m in part.get("members") or []}
            mine = sorted(set(lg.get("erased") or []) | (set(ds) & held))
            if mine != sorted(lg.get("erased") or []):
                lg["erased"] = mine
                changed = True
        if not new:
            if changed:
                _write(mandate_id, doc)
            return 0
        er["members"] = sorted(have | set(new))
        er["lines"].append({"erased_at": _now(), "journal_id": (who or {}).get("journal_id"),
                            "reason": str(reason or "")[:200], "count": len(new),
                            "by": (who or {}).get("account_id") or (who or {}).get("rule")
                            or ("the one person of this install" if (who or {}).get("signin") == "off" else None)})
        _write(mandate_id, doc)
    return len(new)


def erased_members(mandate_id: str) -> List[str]:
    """The mandate's erased set's member digests (G37)."""
    return list((_read(mandate_id).get("erased_set") or {}).get("members") or [])
