"""STAGING ZONES AND QUARANTINE (W3106, merged round G16 BM-05; P16.7).

data/migrations/<mandate_id>/ holds four zones, in this order (ZONES):
  quarantine  every upload lands here first, its bytes as received, screened (screens.py);
  raw         the records a reader read from a file that passed the screens or that a person released;
  normalised  the records the mapping spec (spec.py) mapped, under the spec's id, version and digest;
  validated   the records that passed the spec's validation rules.
Then the mandate's destination (execute.py writes only a validated record; BM-10 and BM-11 add the restricted entity
and the organisation's stores).

A RECORD NEVER SKIPS A ZONE (clause 1). move() is the one way forward: a record moves only to the zone after its own,
by a recorded rule {zone, rule, spec_digest, at, by}; every advance (screens passed, a release, a spec, the rules) goes
through it, and execute.upsert refuses a record that is not validated.

A QUARANTINED ITEM REACHES NORMALISED ONLY WITH A PERSON'S RELEASE (clause 2). An upload the screens held stays in
quarantine until release(): a person's Change Control approval of the exact kind migration.release (MEDIUM), bound to
the item's id and its sha256, read through approvals.authorise (never a model's marker, a rule, the biobus, a loop
principal or an MCP client), and the approver still the mandate's representative at the release. An upload that passed
a limit is never released. The release moves it to raw; normalised is the zone after raw.

THE ZONES ARE THE MANDATE'S RECORDS (not entity records under decision 19), reached only as a customer entity's
records are (P16.4: the representative, or an administrator under a current grant; api/migrations.py). Each zone has a
retention row (docs/RETENTION_REGISTER.json, the migrations store's zones). They are ERASED (clause 3) with the mandate
(erase_mandate: no file is left in any zone) or one data subject at a time (erase_subject: the subject's records
replaced by a tombstone in every zone, and every upload that held one of them erased whole). The erasure record keeps
counts and ids, never content. Both run as rows of the one erasure journal's table (FU-2712: erase_person.SUBJECT_HOOKS)
and are journalled, so the replay erases again whatever a restore brings back. Nothing else here deletes anything; no
entity is ever deleted.

Nothing here calls a model, sets a switch or reaches the network."""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import pathlib
import shutil
import uuid
from typing import Any, Dict, Iterable, List, Optional, Tuple

from agentic_core.migration import contract as C
from agentic_core.migration import mandate as M
from agentic_core.migration import screens as SC

ZONES = ("quarantine", "raw", "normalised", "validated")
AFTER_VALIDATED = "imported"
UPLOAD_ID = "up-"
RELEASE_KIND = "migration.release"
NAME_MOST = 200


class Refused(ValueError):
    def __init__(self, why: str, status: int = 422):
        super().__init__(why)
        self.status = status


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _index_path(mandate_id: str) -> pathlib.Path:
    return M.zone_path(mandate_id, "staging.json")


def _zone_store(mandate_id: str, zone: str) -> pathlib.Path:
    if zone not in ZONES + (AFTER_VALIDATED,):
        raise Refused("not a zone")
    return M.zone_path(mandate_id, zone, "records.json")


def _new() -> Dict[str, Any]:
    return {"api": "staging/1", "items": {}, "records": {}, "moves": [], "erasures": [], "exceptions": []}


def _read(mandate_id: str) -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    return read_json_strict(_index_path(mandate_id), _new, expect=dict)


def _write(mandate_id: str, doc: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    p = _index_path(mandate_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(p, doc)


def _lock(mandate_id: str):
    from agentic_core.config import store_lock
    return store_lock(_index_path(mandate_id))


def _zone_read(mandate_id: str, zone: str) -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    return read_json_strict(_zone_store(mandate_id, zone), dict, expect=dict)


def _zone_write(mandate_id: str, zone: str, d: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    p = _zone_store(mandate_id, zone)
    p.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(p, d)


def _allowed(mandate_id: str, op: str) -> None:
    chk = M.check(mandate_id, op)
    if not chk["allowed"]:
        #  review 1 of G37: an exited business is a conflict with its state (409), not a missing permission
        raise Refused(f"the mandate does not allow this now: {chk['why']}", 409 if chk.get("exited") else 403)


def _sha256(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(SC.CHUNK)
            if not b:
                return h.hexdigest()
            h.update(b)


def _person_of(by: Any) -> Dict[str, Any]:
    from agentic_core.auth import owner_ids
    from agentic_core.auth.core import auth_enabled
    if isinstance(by, dict) and by.get("rule"):        # a recorded rule, never a person's decision
        return {"rule": str(by["rule"])[:80]}
    from agentic_core.migration.spec import person_refusal
    why = person_refusal(by)
    if why:
        raise Refused(why, 403)
    return {"account_id": owner_ids.account_id_of(by) if auth_enabled() else None,
            "signin": "on" if auth_enabled() else "off"}


# ── the one way forward ──────────────────────────────────────────────────────────────────────────────────────────

def zone_of(mandate_id: str, source_ref: str) -> Optional[str]:
    r = _read(mandate_id)["records"].get(source_ref)
    return r.get("zone") if isinstance(r, dict) else None


def _move(doc: Dict[str, Any], ref: str, to: str, rule: Dict[str, Any]) -> None:
    """One record forward by one zone, under a recorded rule. Anything else is refused (clause 1)."""
    rec = doc["records"].get(ref)
    have = rec.get("zone") if isinstance(rec, dict) else None
    order = ZONES + (AFTER_VALIDATED,)
    if to not in order:
        raise Refused("not a zone")
    want_from = order[order.index(to) - 1] if order.index(to) > 0 else None
    if have != want_from:
        raise Refused(f"a record never skips a zone: {to} follows {want_from}, and this record is in {have or 'none'}")
    if rec.get("erased"):
        raise Refused("an erased record moves nowhere")
    rec["zone"] = to
    rec.setdefault("history", []).append({"zone": to, **rule, "at": _now()})


def move(mandate_id: str, source_ref: str, to: str, rule: Dict[str, Any]) -> None:
    """The public form of the one way forward (each zone's own function calls _move under the lock)."""
    if not isinstance(rule, dict) or not rule.get("rule"):
        raise Refused("a move names its recorded rule")
    with _lock(mandate_id):
        doc = _read(mandate_id)
        _move(doc, source_ref, to, rule)
        _write(mandate_id, doc)


# ── quarantine: landing an upload ─────────────────────────────────────────────────────────────────────────────────

def new_upload(mandate_id: str) -> Tuple[str, pathlib.Path]:
    """A fresh upload id and the quarantine path its bytes are written to (a name the platform makes; the uploaded
    name is never a path). The disk pre-flight runs first."""
    _allowed(mandate_id, "stage")
    item = UPLOAD_ID + uuid.uuid4().hex[:16]
    q = M.zone_path(mandate_id, "quarantine", "files")
    why = SC.disk_preflight(q)
    if why:
        raise Refused(why, 507)
    return item, q / f"{item}.upload"


def land_lines(mandate_id: str, name: str, rows: Iterable[Dict[str, Any]], *, by: Any) -> Dict[str, Any]:
    """G195 (FU-3530): records already read, written as one .jsonl upload and landed; nothing is left behind if it cannot be."""
    item_id, path = new_upload(mandate_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        return land(mandate_id, item_id, name, by=by)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def land(mandate_id: str, item_id: str, name: Any, *, by: Any) -> Dict[str, Any]:
    """Screen an upload already written to quarantine, record it there, and, when the screens passed it, move it to
    raw by the rule "screens passed" (its records read by their reader). A held upload stays in quarantine."""
    _allowed(mandate_id, "stage")
    who = _person_of(by)
    if not isinstance(item_id, str) or not item_id.startswith(UPLOAD_ID) or len(item_id) != 19:
        raise Refused("not an upload id", 404)
    stated = str(name or "")[:NAME_MOST]
    ext = SC.ext_of(stated)
    src = M.zone_path(mandate_id, "quarantine", "files", f"{item_id}.upload")
    if not src.is_file():
        raise Refused("no such upload", 404)
    path = M.zone_path(mandate_id, "quarantine", "files", f"{item_id}{ext if ext.isascii() and len(ext) <= 8 else ''}")
    os.replace(src, path)
    spill = M.zone_path(mandate_id, "quarantine", "spill", item_id)
    v = SC.screen_file(path, stated, spill=spill)
    item = {"item_id": item_id, "name_as_stated": stated, "ext": ext, "file": path.name, "size": path.stat().st_size,
            "sha256": _sha256(path), "landed_at": _now(), "landed_by": who, "zone": "quarantine",
            "verdict": v["verdict"], "reasons": list(v["reasons"]), "limit": v["limit"], "counted": v["counted"],
            "written": v["written"], "held_max": v["held_max"], "said": C.NO_ANTIVIRUS, "release": None,
            "objects": [], "erased": None}
    with _lock(mandate_id):
        doc = _read(mandate_id)
        doc["items"][item_id] = item
        doc["moves"].append({"item": item_id, "zone": "quarantine", "rule": "landed", "at": _now(), "by": who})
        _write(mandate_id, doc)
    if v["verdict"] == "pass":
        _to_raw(mandate_id, item_id, {"rule": "screens passed", "screens": "screens.py " + C.NO_ANTIVIRUS})
    return item_view(mandate_id, item_id)


def _to_raw(mandate_id: str, item_id: str, rule: Dict[str, Any]) -> None:
    """quarantine -> raw for one item: its file moved to the raw zone, every object read by its reader, each record
    entered in quarantine and moved to raw under the rule (so even a record's first step is a recorded move)."""
    from agentic_core.migration.sources import files as F
    with _lock(mandate_id):
        doc = _read(mandate_id)
        it = doc["items"][item_id]
        if it["zone"] != "quarantine":
            raise Refused("this upload is not in quarantine")
        src = M.zone_path(mandate_id, "quarantine", "files", it["file"])
        #  G16 review 1: the bytes that go on are the bytes screened and, for a release, approved (its args carry
        #  this sha256): a file changed in quarantine after it landed is refused, never read
        if not src.is_file() or _sha256(src) != it.get("sha256"):
            raise Refused("this upload's bytes are not the bytes that landed and were screened (sha256)", 409)
        dst_dir = M.zone_path(mandate_id, "raw", "files", item_id)
        dst_dir.mkdir(parents=True, exist_ok=True)
        dst = dst_dir / it["file"]
        os.replace(src, dst)
        it["zone"] = "raw"
        doc["moves"].append({"item": item_id, "zone": "raw", **rule, "at": _now()})
        _write(mandate_id, doc)
    files: List[Tuple[pathlib.Path, str]] = []
    if it["ext"] == ".zip":
        try:
            for m in F.unpack(dst, dst_dir / "members"):
                files.append((dst_dir / "members" / m["file"], f"{it['name_as_stated']}!{m['member']}"))
        except F.LimitPassed as e:
            insp = C.Inspection(it["name_as_stated"], False, f"{e.why} (limit: {e.limit})", limit=e.limit)
            _record_objects(mandate_id, item_id, [insp], [], rule)
            return
    else:
        files.append((dst, it["name_as_stated"]))
    inspections: List[Dict[str, Any]] = []
    rows: List[Dict[str, Any]] = []
    for k, (p, nm) in enumerate(files):
        if SC.ext_of(nm) in SC.SQLITE_KINDS and it["ext"] in SC.SQLITE_KINDS:
            #  G24 (BM-14, W3115 in part): a SQLite upload is read by the SQLite source, read only, as untrusted
            from agentic_core.migration.sources import sql as SQ
            insp_s, recs_s = SQ.read_upload(p, nm, f"{item_id}:{k}")
            rel = str(p.relative_to(M.zone_path(mandate_id))).replace("\\", "/")
            for i_ in insp_s:
                i_["file"] = rel
            for r in recs_s:
                r["file"] = rel
            inspections.extend(insp_s)
            rows.extend(recs_s)
            continue
        for obj, sheet, why, lim in F.objects_of(p, nm):
            if why:
                inspections.append(C.Inspection(obj, False, why, **({"limit": lim} if lim else {})))
                continue
            ref0 = f"{item_id}:{k}" + (f":{sheet[:60]}" if sheet else "")
            insp, recs = F.read_object(p, nm, obj, sheet, ref0)
            insp["file"] = str(p.relative_to(M.zone_path(mandate_id)))
            inspections.append(insp)
            for r in recs:
                r["file"] = insp["file"]
            rows.extend(recs)
    _record_objects(mandate_id, item_id, inspections, rows, rule)


def _record_objects(mandate_id: str, item_id: str, inspections: List[Dict[str, Any]], rows: List[Dict[str, Any]],
                    rule: Dict[str, Any]) -> None:
    C.check_report(inspections)
    with _lock(mandate_id):
        doc = _read(mandate_id)
        raw = _zone_read(mandate_id, "raw")
        for r in rows:
            ref = r["source_ref"]
            doc["records"][ref] = {"zone": "quarantine", "item": item_id, "object": r["object"],
                                   "history": [{"zone": "quarantine", "rule": "landed", "at": _now()}]}
            _move(doc, ref, "raw", rule)
            raw[ref] = r
        doc["items"][item_id]["objects"] = [dict(i) for i in inspections]
        _zone_write(mandate_id, "raw", raw)
        _write(mandate_id, doc)


# ── a person's release ────────────────────────────────────────────────────────────────────────────────────────────

def release_args(mandate_id: str, item_id: str) -> Dict[str, Any]:
    it = _read(mandate_id)["items"].get(item_id)
    if not isinstance(it, dict):
        raise Refused("no such upload", 404)
    return {"item_id": item_id, "sha256": it["sha256"]}


def release(mandate_id: str, item_id: str, approval_id: str) -> Dict[str, Any]:
    """A held upload to raw on a PERSON's approval of migration.release (MEDIUM) bound to this item and its sha256,
    read now through approvals.authorise, the approver still the mandate's representative. Refused: no approval, a
    model's or a rule's decision, another item's or another file's approval, an upload that passed a limit."""
    from agentic_core.migration import execute as X
    from agentic_core.ops import approvals as A
    _allowed(mandate_id, "stage")
    doc = _read(mandate_id)
    it = doc["items"].get(item_id)
    if not isinstance(it, dict):
        raise Refused("no such upload", 404)
    if it["zone"] != "quarantine" or it.get("erased"):
        raise Refused("only an upload held in quarantine is released")
    if it["verdict"] == "refused":
        raise Refused("an upload that passed a limit is never released: a release does not undo a limit")
    if any(isinstance(r, dict) and r.get("approval_id") == approval_id for r in doc.get("releases_used") or []):
        raise Refused("this approval was used for a release already; an approval is one release's")
    args = release_args(mandate_id, item_id)
    env = A.machine_environment()[0]
    ex = {"action_id": RELEASE_KIND, "targets": [mandate_id], "args": args, "approval_id": approval_id,
          "digest": A.execution_digest(RELEASE_KIND, [mandate_id], args, env), "executor": dict(X.RUNNER)}
    try:
        ok = A.authorise(ex)
    except A.Refused as r:
        raise Refused(f"the release's approval does not hold ({r.code}): {r.reason}"[:300], 403) from None
    why = X._standing(M.current(mandate_id), ok["approver"], ok.get("ratifier"))
    if why:
        raise Refused(why, 403)
    who = {"approval_id": approval_id, "approver": ok["approver"].get("user_id"), "at": _now()}
    with X.held(mandate_id), _lock(mandate_id):         # review 1 of G180 - read again where the release is written
        _allowed(mandate_id, "stage")
        why = X._standing(M.current(mandate_id), ok["approver"], ok.get("ratifier"))
        if why:
            raise Refused(why, 403)
        doc = _read(mandate_id)
        if any(isinstance(r, dict) and r.get("approval_id") == approval_id for r in doc.get("releases_used") or []):
            raise Refused("this approval was used for a release already; an approval is one release's")
        doc["items"][item_id]["release"] = who
        doc.setdefault("releases_used", []).append({"approval_id": approval_id, "item": item_id})
        _write(mandate_id, doc)
    _to_raw(mandate_id, item_id, {"rule": "released by a person", "kind": RELEASE_KIND, "approval_id": approval_id})
    return item_view(mandate_id, item_id)


# ── normalised and validated ─────────────────────────────────────────────────────────────────────────────────────

CHARSET_GUESSED = ("its text was read under a guessed charset ({charset}): a person confirms the file's charset "
                   "before it goes further")


def normalise(mandate_id: str, spec_doc: Dict[str, Any], *, object_name: Optional[str] = None) -> Dict[str, Any]:
    """raw -> normalised for every raw record (of one object, when named) the spec maps; a record a line cannot map
    stays in raw with the reason (an exception for a person). Merged round G89 (FU-2970): so does a record its reader
    read under a GUESSED charset (sources/files.py charset_guess): its accented letters may have changed, so it is
    never counted operational unseen; the reason names the guess, never a value. The rule recorded: the spec's id, version and digest."""
    from agentic_core.migration import crosswalk as XW, spec as S
    _allowed(mandate_id, "stage")
    S.check(spec_doc)
    rule = {"rule": "spec", "spec_id": spec_doc["spec_id"], "version": spec_doc["version"],
            "spec_digest": spec_doc["digest"]}
    moved, held = 0, 0
    with _lock(mandate_id):
        doc = _read(mandate_id)
        raw = _zone_read(mandate_id, "raw")
        out = _zone_read(mandate_id, "normalised")
        for ref, rec in doc["records"].items():
            if rec.get("zone") != "raw" or rec.get("erased") or (object_name and rec.get("object") != object_name):
                continue
            guess = (raw.get(ref) or {}).get("charset_guess")
            if guess:                                   # G89 (FU-2970): text read under a guessed charset
                held += 1
                doc["exceptions"].append({"source_ref": ref, "zone": "raw", "why": CHARSET_GUESSED.format(
                    charset=str(guess)[:40]), "at": _now(), "for": "a person"})
                continue
            try:
                mapped = S.apply(spec_doc, (raw.get(ref) or {}).get("values") or {})
            except S.LineFailed as e:
                held += 1
                doc["exceptions"].append({"source_ref": ref, "zone": "raw", "why": str(e)[:200], "at": _now(),
                                          "for": "a person"})
                continue
            secret = XW.secret_refusal(mapped["values"])
            if secret:                                  # BM-06: no password, hash or token goes further
                held += 1
                doc["exceptions"].append({"source_ref": ref, "zone": "raw", "why": secret[:200], "at": _now(),
                                          "for": "a person"})
                continue
            _move(doc, ref, "normalised", rule)
            out[ref] = {"source_ref": ref, "values": mapped["values"], "meta": mapped["meta"]}
            moved += 1
        _zone_write(mandate_id, "normalised", out)
        _write(mandate_id, doc)
    return {"moved": moved, "held": held, "rule": rule}


CHARSET_HELD = CHARSET_GUESSED.split("(", 1)[0]


def state_charset(mandate_id: str, item_id: str, charset: str, *, by: Any) -> Dict[str, Any]:
    """G99 (FU-3041; W3446) - A PERSON, the mandate's representative, states the charset of an upload whose text was read
    under a guess: its file is read again from the raw zone (the bytes that landed: the same sha256) under it, and the
    records the guess held are replaced, each by its own source reference, still in raw, with the rule recorded (the
    charset and who stated it). They go no further by this: a spec and its rules take them on as any raw record.
    Refused, with nothing changed: a rule, a machine or another person; a charset outside the fixed list, or one the
    file's bytes are not text in; a reading that gives other records; an upload with no record held for its charset. A
    record already past raw, or erased, is never touched; a file that states its own charset is not read as another."""
    from agentic_core.migration.spec import person_refusal
    from agentic_core.migration.sources import files as F
    rec = M.current(mandate_id) if M.valid_id(mandate_id) else None
    if rec is None or not M.is_representative(by, rec):
        raise Refused("no such mandate", 404)
    why = person_refusal(by)
    if why:
        raise Refused(why, 403)
    _allowed(mandate_id, "stage")
    who = _person_of(by)
    if charset not in F.CHARSETS:
        raise Refused(f"a charset is one of: {', '.join(F.CHARSETS)}")
    rule = {"rule": "charset stated by a person", "charset": charset, "by": who}
    with _lock(mandate_id):
        doc = _read(mandate_id)
        it = doc["items"].get(item_id) if isinstance(item_id, str) else None
        if not isinstance(it, dict) or it.get("erased") or it.get("zone") != "raw":
            raise Refused("no such upload in the raw zone", 404)
        whole = M.zone_path(mandate_id, "raw", "files", item_id) / it["file"]
        if not whole.is_file() or _sha256(whole) != it.get("sha256"):
            raise Refused("this upload's bytes are not the bytes that landed and were screened (sha256)", 409)
        raw = _zone_read(mandate_id, "raw")
        #  the records still in raw that a guess (or an earlier statement) was read for, by the file each came from
        held: Dict[str, Dict[str, Dict[str, Any]]] = {}
        for ref, r in doc["records"].items():
            row = raw.get(ref) or {}
            if r.get("item") == item_id and r.get("zone") == "raw" and not r.get("erased") \
                    and (row.get("charset_guess") or row.get("charset_stated")):
                held.setdefault(str(row.get("file")), {})[ref] = row
        if not held:
            raise Refused("no record of this upload waits for its charset", 409)
        read: Dict[str, Dict[str, Any]] = {}
        for rel, rows in held.items():
            p = M.zone_path(mandate_id, *pathlib.PurePosixPath(rel.replace("\\", "/")).parts)
            if not p.is_file() or not F.decodes(p, charset):
                raise Refused(f"the file's bytes are not text in {charset}, so nothing was changed", 422)
            first = next(iter(rows))
            with F.stated_charset(charset):
                insp, recs = F.read_object(p, p.name, rows[first]["object"], None, first.rsplit(":", 1)[0])
            if insp["inspected"] is not True or {r["source_ref"] for r in recs} != set(rows):
                raise Refused(f"read as {charset} the file gives other records than the ones held, so nothing was "
                              "changed: upload it again", 409)
            for r in recs:
                read[r["source_ref"]] = {**r, "file": rows[r["source_ref"]]["file"], "charset_stated": charset}
        for ref, r in read.items():
            raw[ref] = r
            doc["records"][ref].setdefault("history", []).append({"zone": "raw", **rule, "at": _now()})
        #  the guess's exceptions are answered: moved aside with who answered them, never dropped
        answered = [e for e in doc["exceptions"] if e.get("source_ref") in read
                    and str(e.get("why") or "").startswith(CHARSET_HELD)]
        doc["exceptions"] = [e for e in doc["exceptions"] if e not in answered]
        doc.setdefault("answered", []).extend({"source_ref": e["source_ref"], "at": _now(), **rule} for e in answered)
        doc["moves"].append({"item": item_id, "zone": "raw", **rule, "records": len(read), "at": _now()})
        _zone_write(mandate_id, "raw", raw)
        _write(mandate_id, doc)
    return {"item_id": item_id, "charset": charset, "records": len(read), "exceptions_answered": len(answered),
            "zone": "raw"}


def charset_waiting(mandate_id: str) -> Dict[str, int]:
    """{item id: its records held in raw under a guessed charset} (counts only)."""
    doc, raw = _read(mandate_id), _zone_read(mandate_id, "raw")
    out: Dict[str, int] = {}
    for ref, r in doc["records"].items():
        if r.get("zone") == "raw" and not r.get("erased") and (raw.get(ref) or {}).get("charset_guess"):
            out[str(r.get("item"))] = out.get(str(r.get("item")), 0) + 1
    return out


def validate(mandate_id: str, spec_doc: Dict[str, Any], *, object_name: Optional[str] = None) -> Dict[str, Any]:
    """normalised -> validated for every record (of one object, when named: merged round G39, so a named product's
    export is validated by its own spec only) that passes the spec's rules; a failing record stays normalised with
    its failures (an exception for a person)."""
    from agentic_core.migration import spec as S
    _allowed(mandate_id, "stage")
    S.check(spec_doc)
    rule = {"rule": "validation", "spec_id": spec_doc["spec_id"], "version": spec_doc["version"],
            "spec_digest": spec_doc["digest"]}
    with _lock(mandate_id):
        doc = _read(mandate_id)
        nor = _zone_read(mandate_id, "normalised")
        val = _zone_read(mandate_id, "validated")
        refs = [r for r, rec in doc["records"].items() if rec.get("zone") == "normalised" and not rec.get("erased")
                and (not object_name or rec.get("object") == object_name)]
        fails = S.validate(spec_doc, [(nor.get(r) or {}).get("values") or {} for r in refs])
        moved = 0
        for ref, why in zip(refs, fails):
            if why:
                doc["exceptions"].append({"source_ref": ref, "zone": "normalised", "why": "; ".join(why)[:200],
                                          "at": _now(), "for": "a person"})
                continue
            _move(doc, ref, "validated", rule)
            val[ref] = nor[ref]
            moved += 1
        _zone_write(mandate_id, "validated", val)
        _write(mandate_id, doc)
    return {"moved": moved, "held": len(refs) - moved, "rule": rule}


def require_validated(mandate_id: str, source_ref: str) -> Dict[str, Any]:
    """The validated record a destination write may take, or Refused: a record that is not validated never reaches
    the destination (no zone is skipped)."""
    z = zone_of(mandate_id, source_ref)
    if z not in ("validated", AFTER_VALIDATED):
        raise Refused(f"a record never skips a zone: this record is in {z or 'no zone'}, not validated")
    return (_zone_read(mandate_id, "validated").get(source_ref) or {})


def mark_imported(mandate_id: str, source_ref: str, rule: Dict[str, Any]) -> None:
    with _lock(mandate_id):
        doc = _read(mandate_id)
        if (doc["records"].get(source_ref) or {}).get("zone") == "validated":
            _move(doc, source_ref, AFTER_VALIDATED, rule)
            _write(mandate_id, doc)


# ── erasure ───────────────────────────────────────────────────────────────────────────────────────────────────────

def _erase_tree(p: pathlib.Path) -> int:
    n = 0
    if p.is_dir():
        n = sum(1 for x in p.rglob("*") if x.is_file())
        shutil.rmtree(p)
    elif p.is_file():
        p.unlink()
        n = 1
    return n


def erase_mandate(mandate_id: str, *, by: Any, reason: str) -> Dict[str, Any]:
    """Every zone of the mandate erased: no file is left in quarantine, raw, normalised, validated or the destination
    stand-in. The index keeps ids and counts (no name as stated, no content) and the erasure's record. Only the
    mandate's representative. FU-2712 (G16's own, P16.32): the erasure goes through the one erasure journal's
    data-subject rows (agentic_core/auth/erase_person.py SUBJECT_HOOKS) and is journalled, so a restore that brings
    the zones back is erased again by the replay before anything is served."""
    rec = M.current(mandate_id)
    if rec is None or not M.is_representative(by, rec):
        raise Refused("no such mandate", 404)
    from agentic_core.auth import erase_person as EP
    EP.erase_subject(mandate_id, None, _person_of(by), reason)
    return _read(mandate_id)["erasures"][-1]


def erase_subject(mandate_id: str, source_refs: List[str], *, by: Any, reason: str) -> Dict[str, Any]:
    """One data subject's records, named by their source references: each replaced by a tombstone in every zone, and
    every upload that held one of them erased whole (an uploaded file cannot be cut; its other records stay in their
    zones). FU-2712 (G16's own, P16.32): through the one erasure journal's data-subject rows (erase_person.py
    SUBJECT_HOOKS: these zones and the identity crosswalk), journalled, so a restore never brings the subject back."""
    rec = M.current(mandate_id)
    if rec is None or not M.is_representative(by, rec):
        raise Refused("no such mandate", 404)
    from agentic_core.auth import erase_person as EP
    refs = [r for r in source_refs if isinstance(r, str)] if isinstance(source_refs, (list, tuple)) else []
    done = EP.erase_subject(mandate_id, refs, _person_of(by), reason)
    out = dict(_read(mandate_id)["erasures"][-1])
    out["crosswalk"] = next((d["removed"] for d in done["hooks"] if d["store"] == "migrations/crosswalk"), 0)
    out["journal"] = done["journal"]
    return out


def erase_hook(mandate_id: str, source_refs: Optional[List[str]], who: Dict[str, Any], reason: str) -> int:
    """The journal's data-subject row "migrations/staging" (erase_person.SUBJECT_HOOKS): source_refs None is the whole
    mandate's zones, else one subject's records. Run again (the journal's replay after a restore) it erases what the
    restore brought back and counts only that; nothing already erased is counted twice. G159: with them, what a step
    of the graph was given of theirs (execute.erase_steps)."""
    from agentic_core.migration import execute as X
    steps = X.erase_steps(mandate_id, source_refs, who, reason) if M.valid_id(mandate_id) else 0      # G159
    if source_refs is None:
        return steps + _erase_mandate(mandate_id, who, reason)
    return steps + _erase_subject(mandate_id, list(source_refs), who, reason)


def _erase_mandate(mandate_id: str, who: Dict[str, Any], reason: str) -> int:
    with _lock(mandate_id):
        doc = _read(mandate_id)
        files = 0
        for z in ZONES + (AFTER_VALIDATED,):
            files += _erase_tree(M.zone_path(mandate_id, z))
        named = 0
        for it in doc["items"].values():
            named += int(it.get("name_as_stated") != "(erased)")
            it["name_as_stated"] = "(erased)"
            it["objects"] = [{"object": "(erased)", "inspected": o.get("inspected"), "state": o.get("state")}
                             for o in it.get("objects") or []]
            it["erased"] = {"at": _now(), "scope": "mandate"}
        records = 0
        for r in doc["records"].values():
            records += int(not r.get("erased"))
            r["erased"] = True
            r["object"] = "(erased)"
        doc["exceptions"] = [{"source_ref": e.get("source_ref"), "why": "(erased)"} for e in doc["exceptions"]]
        if files or records or named or not who.get("rule"):    # a replay that found nothing again records nothing
            doc["erasures"].append({"scope": "mandate", "at": _now(), "by": who, "files": files,
                                    "records": len(doc["records"]), "reason": str(reason or "")[:200]})
            _write(mandate_id, doc)
    return files + records + named


TOMBSTONE_KEYS = ("erased_at", "journal_id", "reason")


def tombstone(who: Dict[str, Any], reason: str) -> Dict[str, Any]:
    """Merged round G37 (BM-17, P16.32): what replaces an erased subject's personal fields, the row kept: when, the
    erasure journal's line that erased it, and why (never a name, an email or a source value)."""
    return {"erased_at": _now(), "journal_id": (who or {}).get("journal_id"), "reason": str(reason or "")[:200]}


def is_tombstone(v: Any, ref: Optional[str] = None) -> bool:
    """A zone record that is the erased marker and nothing else: {source_ref, erased, tombstone?}."""
    return (isinstance(v, dict) and v.get("erased") is True and set(v) <= {"source_ref", "erased", "tombstone"}
            and (ref is None or v.get("source_ref") == ref)
            and set(v.get("tombstone") or {}) <= set(TOMBSTONE_KEYS))


def tombstone_rows(d: Dict[str, Any], refs: List[str], tomb: Dict[str, Any]) -> int:
    """One zone's records (keyed by source reference, or by ws id carrying source_ref): each of the subject's a
    tombstone, the key kept. Pure: the replay of a bundle's restore (migration/restore.py) runs it on rows in hand."""
    n = 0
    for ref in refs:
        if ref in d and not is_tombstone(d[ref], ref):
            d[ref] = {"source_ref": ref, "erased": True, "tombstone": dict(tomb)}
            n += 1
    #  G16 review 1: the destination stand-in (execute.upsert) keys a record by its ws id, not its source reference,
    #  so the subject's imported record is found by the source reference it carries
    for k, v in list(d.items()):
        if k not in refs and isinstance(v, dict) and v.get("source_ref") in refs and not is_tombstone(v):
            d[k] = {"source_ref": v["source_ref"], "erased": True, "tombstone": dict(tomb)}
            n += 1
    return n


def _erase_subject(mandate_id: str, refs: List[str], who: Dict[str, Any], reason: str) -> int:
    tomb = tombstone(who, reason)
    with _lock(mandate_id):
        doc = _read(mandate_id)
        items = set()
        n = 0
        for ref in refs:
            r = doc["records"].get(ref)
            if not isinstance(r, dict):
                continue
            items.add(r.get("item"))
            n += int(not r.get("erased") or r.get("object") != "(erased)")
            r["erased"] = True
            r["object"] = "(erased)"
            r.setdefault("tombstone", dict(tomb))
        zoned = 0
        for z in ZONES + (AFTER_VALIDATED,):
            d = _zone_read(mandate_id, z)
            hit = tombstone_rows(d, refs, tomb)
            if hit:
                zoned += hit
                _zone_write(mandate_id, z, d)
        files = 0
        for item_id in sorted(i for i in items if i):
            it = doc["items"].get(item_id) or {}
            files += _erase_tree(M.zone_path(mandate_id, "raw", "files", item_id))
            files += _erase_tree(M.zone_path(mandate_id, "quarantine", "files", it.get("file") or "none"))
            zoned += int(it.get("name_as_stated") != "(erased)")
            it["name_as_stated"] = "(erased)"
            #  G16 review 1: an object's name carries the name as stated (and a sheet's or a member's), so it goes too
            it["objects"] = [{"object": "(erased)", "inspected": o.get("inspected"), "state": o.get("state")}
                             for o in it.get("objects") or []]
            it["erased"] = {"at": _now(), "scope": "subject", "why": "it held an erased subject's record"}
        exc = 0
        kept = []
        for e in doc["exceptions"]:
            if e.get("source_ref") in refs and e != {"source_ref": e["source_ref"], "why": "(erased)"}:
                e = {"source_ref": e["source_ref"], "why": "(erased)"}
                exc += 1
            kept.append(e)
        doc["exceptions"] = kept
        removed = n + zoned + files + exc
        if removed or not who.get("rule"):          # a replay that found nothing to erase again records nothing
            doc["erasures"].append({"scope": "subject", "at": _now(), "by": who, "records": n, "files": files,
                                    "reason": str(reason or "")[:200]})
            _write(mandate_id, doc)
    return removed


# ── reads ─────────────────────────────────────────────────────────────────────────────────────────────────────────

def item_view(mandate_id: str, item_id: str) -> Dict[str, Any]:
    it = dict(_read(mandate_id)["items"].get(item_id) or {})
    it.pop("landed_by", None)
    return it


def raw_files(mandate_id: str) -> List[Dict[str, Any]]:
    return [dict(it) for it in _read(mandate_id)["items"].values() if it.get("zone") == "raw" and not it.get("erased")]


def inspections(mandate_id: str) -> List[Dict[str, Any]]:
    """Every object of every upload: a held or refused upload is one object, not inspected, with the screen's
    reasons; an upload in raw gives each object's own inspection."""
    out: List[Dict[str, Any]] = []
    for it in _read(mandate_id)["items"].values():
        if it.get("erased"):
            out.append(C.Inspection(it["item_id"], False, "erased"))
        elif it.get("zone") == "quarantine":
            out.append(C.Inspection(it.get("name_as_stated") or it["item_id"], False,
                                    f"held in quarantine ({it.get('verdict')}): "
                                    + "; ".join(SC.reasons_text(it))[:240], item=it["item_id"]))
        else:
            for o in it.get("objects") or []:
                out.append(C.Inspection(o.get("object"), o.get("inspected"), o.get("reason") or "read",
                                        o.get("records") if o.get("inspected") is True else None, item=it["item_id"]))
    return C.check_report(out)


def zone_records(mandate_id: str, zone: str) -> List[Dict[str, Any]]:
    doc = _read(mandate_id)
    d = _zone_read(mandate_id, zone)
    return [v for k, v in d.items() if (doc["records"].get(k) or {}).get("zone") == zone and not v.get("erased")]


def file_of_ref(mandate_id: str, source_ref: str) -> Tuple[pathlib.Path, int]:
    doc = _read(mandate_id)
    r = doc["records"].get(source_ref)
    raw = _zone_read(mandate_id, "raw").get(source_ref) if isinstance(r, dict) else None
    if not isinstance(raw, dict) or not raw.get("file") or r.get("erased"):
        raise Refused("no such record", 404)
    p = M.zone_path(mandate_id, *pathlib.PurePosixPath(str(raw["file"]).replace("\\", "/")).parts)
    try:
        message = int(str(source_ref).rsplit(":", 1)[-1])
    except ValueError:
        message = 1
    return p, message


def summary(mandate_id: str) -> Dict[str, Any]:
    """Counts per zone, each upload's verdict and its objects' inspections, the exceptions waiting for a person and
    the erasures: ids, states and counts (the names as stated are the representative's own)."""
    doc = _read(mandate_id)
    zones = {z: 0 for z in ZONES + (AFTER_VALIDATED,)}
    for r in doc["records"].values():
        if not r.get("erased") and r.get("zone") in zones:
            zones[r["zone"]] += 1
    items = []
    for it in doc["items"].values():
        items.append({k: it.get(k) for k in ("item_id", "name_as_stated", "zone", "verdict", "reasons", "limit",
                                             "size", "sha256", "landed_at", "release", "erased")}
                     | {"objects": [{k: o.get(k) for k in ("object", "inspected", "state", "reason", "records")}
                                    for o in it.get("objects") or []]})
    return {"api": "staging/1", "zones": zones, "items": items, "exceptions": len(doc["exceptions"]),
            "erasures": doc["erasures"], "said": C.NO_ANTIVIRUS}
