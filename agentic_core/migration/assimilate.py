"""ASSIMILATION THROUGH THE ORGANISATION (W3112, BM-11; merged round G38; P16.14; FU-2259, FU-2642, FU-2731): AN
ESTABLISHED BUSINESS'S PEOPLE, CHANNELS, MESSAGES, MEETINGS, KNOWLEDGE, AGREEMENTS, ASSETS AND PROJECTS, WRITTEN THROUGH
EACH STORE'S OWN WRITER, UNDER A MANDATE, BY A PERSON WITH AUTHORITY, WITH NO PAY INTO WST.

WHO ACTS. batch() is a PERSON's act: the mandate's current representative (never a model, a loop principal, the
biobus, an MCP client or an issued key: spec.person_refusal); anyone else meets the unknown mandate. It runs only while
the mandate allows "import" now (mandate.check: not revoked, expired, rewritten or exited), a person's approval of the
blueprint's CURRENT digest is in force (blueprint.approved: a change voids it), and the target is a restricted
customer entity born (or made restricted) under this mandate (api/genesis.py's established pathway). No machine
decides, cuts over or assigns: nothing here appoints anyone to a seat, names a channel's members, maps an ACL to an
account or moves authority (the authority register's cutover stays a person's HIGH act).

SIGN-IN ON ONLY. Every organisation store keeps no person's record with sign-in off (their own rule: R02's seats, H44's
channels, the agreements' NOT_KEPT), so assimilation is refused then (409).

EACH WRITE. For each source reference, in order:
  1. the record must be VALIDATED (staging.require_validated: a record never skips a zone); its values are the
     validated values, never others;
  2. REFUSED BY FIELD, the record written nowhere and listed with the reason (never its value): a password, hash, token
     or credential (crosswalk.secret_refusal), for a person also a PAY field (salary, pay, rate, wage and their
     spellings) or a PERFORMANCE field (org/imported_people.migration_field_refusal); RELIGIOUS CONTENT (the
     religious-content screen flags it: QEP content is never crossed into a business entity), and nothing is imported into
     a religious-domain entity at all;
  3. the record's Workstation id is the crosswalk's derived id (execute.ws_id: the mandate and the source reference),
     so a rerun writes the SAME id: an upsert. A kill mid-batch and a rerun leave zero duplicates;
  4. FU-2731: the authority register is asked first (authority.admit_write with the object type and the fence the
     writer read: a stale fence and the side not holding authority are refused: no last-write-wins);
  5. the store's OWN writer writes it (people.import_person, comms.import_channel / append_batch, meetings.import_meeting,
     knowledge.import_record, agreements.import_agreement, assets.import_asset, projects.import_project), each record
     carrying its entity field (FU-2642: owner_ids.customer_entity_of resolves it), imported: true and its source
     reference; nothing is written beside a store;
  6. the crosswalk entry (crosswalk.record, chained, append only) and the staging zone after validated.
  An imported message keeps its author (the imported person's Workstation id through the crosswalk, and their label)
  and its original time. Messages are appended channel by channel in ONE write each (comms.append_batch: FU-2259).

NO MODEL. The whole batch runs declared as the customer_import class (ai/data_class.declared): the gateway refuses
any model call made inside it. This module imports neither the gateway nor the orchestrator (test_g08's guard).

THREE VIEWS (views): AS_IS (the source as staged and imported), VERIFIED_CURRENT (assimilated records whose crosswalk
evidence is source-confirmed or human-confirmed) and PROPOSED_TO_BE (the blueprint, held: proposed until a person's
activation).

ERASURE (erase_hook, a row of the ONE journal's data-subject table, erase_person.SUBJECT_HOOKS
"migrations/assimilated"): one data subject's references reach every assimilated record that is theirs or names them
(as a person, a message's author, a channel's or meeting's member, an ACL entry, an agreement's party), each record
kept in its place with its personal fields given the tombstone {erased_at, journal_id, reason}, and every derived
knowledge answer resting on one revoked (the R05 index). A whole mandate's erasure keeps the assimilated records: they
are the customer business's records (decision 19); the mandate's own zones go as G16 erases them.

The index: data/migrations/<mandate_id>/assimilated.json {records: {ws_id: {object_type, vsb_id, source_ref}},
persons: {keyed digest of a source person id: ws_id}, channels: {keyed digest: ws_id}, agreements: {keyed digest:
ws_id}}: ids and keyed digests only, never a value. Nothing here sets a switch, reaches the network or deletes."""
from __future__ import annotations

import datetime
from typing import Any, Callable, Dict, List, Optional

from agentic_core.migration import mandate as M

API = "assimilate/1"
OBJECT_TYPES = ("person", "channel", "message", "meeting", "knowledge", "agreement", "asset", "project")
VIEWS = ("AS_IS", "VERIFIED_CURRENT", "PROPOSED_TO_BE")
VERIFIED_STATES = ("source-confirmed", "human-confirmed")
SIDE = "source"                 # an import copies the source's record while the source holds authority (shadow)
LIST_SEP = ";"
BATCH_MOST = 10000
MESSAGES_PER_WRITE = 2000         # one channel's messages per write of its document (FU-2259)
SIGNED_OUT = ("assimilation is refused with sign-in off: the organisation's stores keep no person's record then (their "
              "own rule); nothing was written")
QEP_REFUSED = ("religious content is never crossed into a business entity (the religious-content screen flagged this "
               "record); nothing was written")
QEP_ENTITY = ("nothing of a business migration is imported into a religious-domain entity; nothing was written")


class Refused(ValueError):
    def __init__(self, msg: str, status: int = 422):
        super().__init__(msg)
        self.status = status


class Killed(KeyboardInterrupt):
    """The test's stand-in for a process killed mid-batch."""


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ── the index ────────────────────────────────────────────────────────────────────────────────────────────────────

def _path(mandate_id: str):
    return M.zone_path(mandate_id, "assimilated.json")


def _new() -> Dict[str, Any]:
    return {"api": API, "records": {}, "persons": {}, "channels": {}, "agreements": {}}


def _read(mandate_id: str) -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    return read_json_strict(_path(mandate_id), _new, expect=dict)


def _lock(mandate_id: str):
    from agentic_core.config import store_lock
    p = _path(mandate_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    return store_lock(p)


def _note(mandate_id: str, change: Callable[[Dict[str, Any]], None]) -> None:
    from agentic_core.config import atomic_write_json
    with _lock(mandate_id):
        doc = _read(mandate_id)
        change(doc)
        atomic_write_json(_path(mandate_id), doc)


def _key(mandate_id: str, kind: str, source_id: Any) -> str:
    from agentic_core.migration import fidelity as FD
    return FD.keyed(mandate_id, f"{kind}|{str(source_id).strip()}")


def _list(v: Any) -> List[str]:
    return [x.strip() for x in str(v or "").split(LIST_SEP) if x.strip()]


# ── who, and into what ───────────────────────────────────────────────────────────────────────────────────────────

def _target(mandate_id: Any, by: Any, vsb_id: Any) -> Dict[str, Any]:
    from agentic_core.api import vsb as V
    from agentic_core.auth.core import auth_enabled
    from agentic_core.migration import blueprint as BP
    try:
        got = BP._person(mandate_id, by)
    except BP.Refused as e:
        raise Refused(str(e), e.status) from None
    rec = got["rec"]
    if not auth_enabled():
        raise Refused(SIGNED_OUT, 409)
    chk = M.check(mandate_id, "import")
    if not chk["allowed"]:
        raise Refused(f"the mandate does not allow an import now: {chk['why']}", 409)
    ok, cur = BP.approved(mandate_id), BP.current(mandate_id)
    if ok is None or cur is None or ok.get("digest") != cur["digest"]:
        raise Refused("no person's approval of the blueprint's current digest is in force: nothing is assimilated",
                      409)
    mine = [b["vsb_id"] for b in M.born_entities(mandate_id)] or ([M.entity_of(rec)] if M.entity_of(rec) else [])
    vid = vsb_id or (mine[0] if mine else None)
    if vid not in mine:
        raise Refused("no such entity", 404)
    ent = V._load_vsb(vid)
    if not V.is_restricted(ent) or not isinstance(ent, dict) or ent.get("customer_business") is not True:
        raise Refused("assimilation writes into the restricted customer entity born under this mandate only", 409)
    from agentic_core.ai import data_class as DC
    if DC.entity_domain(vid) in ("religion", "religious"):
        raise Refused(QEP_ENTITY, 409)
    return {"rec": rec, "vsb_id": vid, "entity": ent, "who": got["who"]}


def _refusal(object_type: str, values: Dict[str, Any]) -> Optional[str]:
    from agentic_core.org import imported_people as people
    from agentic_core.migration import crosswalk as XW
    why = XW.secret_refusal(values)
    if why:
        return why
    if object_type == "person":
        why = people.migration_field_refusal(values, "migration")
        if why:
            return why
    from agentic_core.religious_domain.subject_screen import screen_religious_content
    texts = [str(v) for v in values.values() if isinstance(v, str)]
    try:
        flagged = bool(screen_religious_content(*texts).get("flagged")) if texts else False
    except Exception:                                   # noqa: BLE001 - a screen that cannot run refuses the record
        flagged = True
    return QEP_REFUSED if flagged else None


# ── the writes ───────────────────────────────────────────────────────────────────────────────────────────────────

def _admit(mandate_id: str, object_type: str, wid: str, by: Any) -> None:
    """FU-2731 - the authority register asked before the write: the fence read, then admit_write with it."""
    from agentic_core.migration import authority as AU
    try:
        fence = AU.holder(mandate_id, object_type)["fence"]
    except AU.Refused:
        AU.register(mandate_id, object_type, "source", by=by)
        fence = AU.holder(mandate_id, object_type)["fence"]
    AU.admit_write(mandate_id, object_type, SIDE, fence, wid)


def _after(mandate_id: str, object_type: str, vid: str, ref: str, wid: str, extra: Optional[Dict[str, Any]] = None
           ) -> None:
    from agentic_core.migration import crosswalk as XW, execute as X, staging as ST
    XW.record(mandate_id, X.CROSSWALK_SOURCE, X.CROSSWALK_TYPE, ref, wid, "assimilated: derived from (mandate, ref)")
    ST.mark_imported(mandate_id, ref, {"rule": f"assimilated as {object_type}", "ws_id": wid})

    def change(doc: Dict[str, Any]) -> None:
        doc["records"][wid] = {"object_type": object_type, "vsb_id": vid, "source_ref": ref, "at": _now()}
        for k, v in (extra or {}).items():
            doc[k].update(v)
    _note(mandate_id, change)


def _mapped(mandate_id: str, kind: str, source_id: Any, vid: str) -> Optional[str]:
    """Review 1 of G38: the Workstation id this mandate assimilated for a source id (a person, a channel or an
    agreement) INTO THIS ENTITY only. A parent and each subsidiary are entities of their own: a record assimilated into
    one is never named by (never authors, joins or holds) a record written into another's stores."""
    if not str(source_id or "").strip():
        return None
    doc = _read(mandate_id)
    w = doc[kind + "s"].get(_key(mandate_id, kind, source_id))
    if not (isinstance(w, str) and w.startswith("ws-")):
        return None
    return w if (doc["records"].get(w) or {}).get("vsb_id") == vid else None


def _person_ws(mandate_id: str, source_id: Any, vid: str) -> Optional[str]:
    return _mapped(mandate_id, "person", source_id, vid)


def _label_of(vid: str, wid: Optional[str]) -> str:
    from agentic_core.org import imported_people as people
    for p in people.imported_people(vid):
        if p.get("ws_id") == wid:
            return p.get("label") or "an imported person"
    return "an imported person"


def _write_one(t: Dict[str, Any], mandate_id: str, object_type: str, ref: str, wid: str, v: Dict[str, Any],
               user: Any) -> Dict[str, Any]:
    """One record (not a message) through its store's own writer; returns the index additions."""
    vid = t["vsb_id"]
    if object_type == "person":
        from agentic_core.org import imported_people as people
        people.import_person(vid, wid, {k: v[k] for k in ("label", "role_as_stated") if k in v}, caller="migration",
                             mandate_id=mandate_id, source_ref=ref)
        sid = v.get("source_id")
        return {"persons": {_key(mandate_id, "person", sid): wid}} if str(sid or "").strip() else {}
    if object_type == "channel":
        from agentic_core.org import comms
        members = [w for w in (_person_ws(mandate_id, s, vid) for s in _list(v.get("members"))) if w]
        comms.import_channel(vid, wid, v.get("kind"), v.get("title"), members, mandate_id=mandate_id,
                             source_ref=ref, at=v.get("at"))
        sid = v.get("source_id")
        return {"channels": {_key(mandate_id, "channel", sid): wid}} if str(sid or "").strip() else {}
    if object_type == "meeting":
        from agentic_core.org import meetings
        meetings.import_meeting(vid, wid, v.get("title"), v.get("starts_at"),
                                _person_ws(mandate_id, v.get("organiser"), vid),
                                [w for w in (_person_ws(mandate_id, s, vid) for s in _list(v.get("attendees"))) if w],
                                v.get("notes"), mandate_id=mandate_id, source_ref=ref)
        return {}
    if object_type == "knowledge":
        from agentic_core.org import knowledge
        acl = _list(v.get("acl"))
        mapped = [a if a.lower() in knowledge.OPEN_ACL else (_person_ws(mandate_id, a, vid) or "unmapped") for a in acl]
        author = _person_ws(mandate_id, v.get("author"), vid)
        knowledge.import_record(vid, wid, v.get("kind"), v.get("title"), v.get("body"), mapped, author_ref=author,
                                author_label=_label_of(vid, author), at=str(v.get("at") or _now()),
                                mandate_id=mandate_id, source_ref=ref)
        return {}
    if object_type == "agreement":
        from agentic_core.api import agreements
        parties = [(_person_ws(mandate_id, p, vid) or p) for p in _list(v.get("parties"))]
        agreements.import_agreement(user, vid, wid, v.get("title"), v.get("text"), parties,
                                    at=str(v.get("at") or _now()), mandate_id=mandate_id, source_ref=ref)
        sid = v.get("source_id")
        return {"agreements": {_key(mandate_id, "agreement", sid): wid}} if str(sid or "").strip() else {}
    if object_type == "asset":
        from agentic_core.api import assets
        ag = _mapped(mandate_id, "agreement", v.get("agreement"), vid)
        assets.import_asset(user, vid, wid, v.get("what"), v.get("kind"), ag, v.get("owned_by"),
                            at=str(v.get("at") or _now()), mandate_id=mandate_id, source_ref=ref)
        return {}
    if object_type == "project":
        from agentic_core.projects import api as projects
        projects.import_project(user, vid, wid, str(v.get("title") or ""), str(v.get("description") or ""),
                                mandate_id=mandate_id, source_ref=ref)
        return {}
    raise Refused(f"an object type is one of {', '.join(OBJECT_TYPES)}")


def _flush_messages(t: Dict[str, Any], mandate_id: str, channel_ws: str, rows: List[Dict[str, Any]], by: Any
                    ) -> int:
    """One channel's pending messages: the authority asked for each, ONE write of the channel (FU-2259), then the
    crosswalk entries."""
    from agentic_core.org import comms
    if not rows:
        return 0
    for r in rows:
        _admit(mandate_id, "message", r["ws_id"], by)
    comms.append_batch(t["vsb_id"], comms.imported_channel_id(channel_ws), rows)
    for r in rows:
        _after(mandate_id, "message", t["vsb_id"], r["source_ref"], r["ws_id"])
    return len(rows)


def _by_channel(mandate_id: str, source_refs: List[str]) -> List[str]:
    """Review 2 of G38 (FU-2259): a source's messages arrive interleaved across channels (an export in time order), so
    they are taken channel by channel - each channel's in the order given, the channels in the order each first appears
    - and a batch is ONE write per channel, not one per run of a channel's messages. A record not validated keeps its
    place among the unnamed channel's (it is refused in the loop, as before)."""
    from agentic_core.migration import staging as ST
    first: Dict[str, int] = {}
    keyed = []
    for i, ref in enumerate(source_refs):
        try:
            v = ST.require_validated(mandate_id, ref).get("values")
            ch = str(v.get("channel") or "").strip() if isinstance(v, dict) else ""
        except ST.Refused:
            ch = ""
        first.setdefault(ch, i)
        keyed.append((first[ch], i, ref))
    return [r for _, _, r in sorted(keyed)]


def batch(mandate_id: str, object_type: str, source_refs: Any, *, by: Any, vsb_id: Optional[str] = None,
          crash_after: Optional[int] = None) -> Dict[str, Any]:
    """Assimilate these validated records of one object type into the restricted customer entity. Returns counts, the
    refused records (reference and reason, never a value) and the writes made. `crash_after` stops the batch after that
    many records, as a kill would (the rerun upserts by the crosswalk)."""
    from agentic_core.ai import data_class as DC
    from agentic_core.migration import blueprint as BP, execute as X, staging as ST
    if object_type not in OBJECT_TYPES:
        raise Refused(f"an object type is one of {', '.join(OBJECT_TYPES)}")
    if not isinstance(source_refs, list) or not all(isinstance(r, str) for r in source_refs) \
            or len(source_refs) > BATCH_MOST:
        raise Refused(f"source_refs is a list of at most {BATCH_MOST} staging references")
    t = _target(mandate_id, by, vsb_id)
    if object_type == "message":
        source_refs = _by_channel(mandate_id, source_refs)
    written, refused = 0, []
    ended: Optional[str] = None                         # review 1 of G180 - why nothing more is written, once so

    def _ended() -> Optional[str]:
        """Read again where each record is written (X.held): the mandate, and the person it is written for."""
        rec, chk = M.current(mandate_id), M.check(mandate_id, "import")
        if not chk["allowed"]:
            return f"the mandate does not allow an import now: {chk['why']}"
        from agentic_core.auth import core, owner_ids
        me = owner_ids.account_by_id(owner_ids.account_id_of(by))
        if not M.is_representative(by, rec) or not isinstance(me, dict) or me.get("revoked_at") \
                or core.is_suspended(me) or core.access_revoked(me):
            return "the person this is written for no longer holds the mandate, or an account in standing"
        if BP.approved(mandate_id) is None:             # G193 (FU-3580) - it was read once, at the import's start
            return "no person's approval of the blueprint is in force now"
        return None
    cur: Dict[str, Any] = {"channel": None, "rows": []}     # the channel whose messages are pending, and them

    def flush() -> int:
        nonlocal ended
        n = 0
        if cur["channel"]:
            with X.held(mandate_id), BP._lock(mandate_id):
                ended = ended or _ended()
                if ended:
                    refused.extend({"source_ref": r["source_ref"], "why": ended} for r in cur["rows"])
                else:
                    n = _flush_messages(t, mandate_id, cur["channel"], cur["rows"], by)
        cur["channel"], cur["rows"] = None, []
        return n
    with DC.declared("customer_import"):
        for i, ref in enumerate(source_refs):
            if crash_after is not None and i >= crash_after:
                raise Killed("the process was killed mid-batch")     # what is pending (not yet written) is lost
            if ended:
                refused.append({"source_ref": ref, "why": ended})
                continue
            try:
                held = ST.require_validated(mandate_id, ref)
            except ST.Refused as e:
                refused.append({"source_ref": ref, "why": str(e)})
                continue
            v = held.get("values") if isinstance(held.get("values"), dict) else {}
            why = _refusal(object_type, v)
            if why:
                refused.append({"source_ref": ref, "why": why})
                continue
            wid = X.ws_id(mandate_id, ref)
            if object_type == "message":
                ch = _mapped(mandate_id, "channel", v.get("channel"), t["vsb_id"])
                author = _person_ws(mandate_id, v.get("author"), t["vsb_id"])
                if not ch or not author:
                    refused.append({"source_ref": ref, "why": ("a message keeps its author and its channel: import "
                                                               "the person and the channel into this entity first")})
                    continue
                if cur["channel"] not in (None, ch) or len(cur["rows"]) >= MESSAGES_PER_WRITE:
                    written += flush()                 # one write per channel per batch (FU-2259)
                cur["channel"] = ch
                cur["rows"].append({"ws_id": wid, "author_ref": author, "author_label": _label_of(t["vsb_id"], author),
                                    "body": v.get("body"), "at": v.get("at"), "source_ref": ref,
                                    "mandate_id": mandate_id})
                continue
            try:
                with X.held(mandate_id), BP._lock(mandate_id):
                    ended = _ended()
                    if ended:
                        refused.append({"source_ref": ref, "why": ended})
                        continue
                    _admit(mandate_id, object_type, wid, by)
                    extra = _write_one(t, mandate_id, object_type, ref, wid, v, by)
            except Exception as e:                      # noqa: BLE001 - one record's refusal, said by its reason
                said = getattr(e, "detail", None) or str(e)
                refused.append({"source_ref": ref, "why": said[:300] if isinstance(said, str) else type(e).__name__})
                continue
            _after(mandate_id, object_type, t["vsb_id"], ref, wid, extra)
            written += 1
        written += flush()
    from agentic_core.migration import SENTENCE
    return {"api": API, "mandate_id": mandate_id, "vsb_id": t["vsb_id"], "object_type": object_type,
            "asked": len(source_refs), "written": written, "refused": refused, "sentence": SENTENCE}


# ── the three views ──────────────────────────────────────────────────────────────────────────────────────────────

def views(mandate_id: str, user: Any, most: int = 200) -> Dict[str, Any]:
    """AS_IS, VERIFIED_CURRENT and PROPOSED_TO_BE, to the representative (or an administrator under a current grant:
    crosswalk.reach). Counts with each; at most `most` rows of each."""
    from agentic_core.migration import blueprint as BP, crosswalk as XW, execute as X, staging as ST
    XW.reach(mandate_id, user, "read", "migration_assimilation")
    as_is = [{"source_ref": r.get("source_ref"), "values": r.get("values")}
             for r in ST.zone_records(mandate_id, "validated") if isinstance(r, dict) and not r.get("erased")]
    idx = _read(mandate_id)["records"]
    ev = {e.get("ws_id"): e.get("evidence_state") for e in XW.entries(mandate_id, checked=True)
          if e.get("source") == X.CROSSWALK_SOURCE}
    verified = [{"ws_id": w, **r, "evidence_state": ev.get(w)} for w, r in sorted(idx.items())
                if ev.get(w) in VERIFIED_STATES]
    cur = BP.current(mandate_id)
    ok = BP.approved(mandate_id)
    proposed = {"blueprint": cur["doc"] if cur else None, "digest": cur["digest"] if cur else None,
                "approval": "in force" if ok else "none in force",
                "state": "proposed: held until a person's activation; nothing of it is applied by this view"}
    return {"api": API, "mandate_id": mandate_id,
            "AS_IS": {"count": len(as_is), "rows": as_is[:most],
                      "basis": "the source as staged and validated (the mandate's own zones)"},
            "VERIFIED_CURRENT": {"count": len(verified), "rows": verified[:most],
                                 "basis": "assimilated records whose crosswalk evidence is source-confirmed or "
                                          "human-confirmed; a derived entry is not verified"},
            "PROPOSED_TO_BE": proposed,
            "assimilated": {"count": len(idx)}}


# ── erasure: a row of the ONE journal ──────────────────────────────────────────────────────────────────────────────

def erase_hook(mandate_id: str, source_refs: Optional[List[str]], who: Dict[str, Any], reason: str) -> int:
    """The journal's data-subject row "migrations/assimilated" (erase_person.SUBJECT_HOOKS). One subject (source_refs
    given): every assimilated record that is theirs or names them keeps its place, its personal fields the tombstone;
    every derived answer on one revoked. A whole mandate (None): the assimilated records are the business's, kept
    (decision 19): 0."""
    if source_refs is None or not M.valid_id(mandate_id) or not _path(mandate_id).exists():
        return 0
    from agentic_core.migration import staging as ST
    refs = set(source_refs)
    idx = _read(mandate_id)
    subj = sorted(w for w, r in idx["records"].items() if r.get("source_ref") in refs)
    if not subj:
        return 0
    tomb = ST.tombstone(who, reason)
    n = 0
    from agentic_core.api import agreements
    from agentic_core.org import imported_people as people
    from agentic_core.org import comms, knowledge, meetings
    for vid in sorted({r.get("vsb_id") for r in idx["records"].values() if r.get("vsb_id")}):
        n += people.tombstone_imported(vid, subj, tomb)
        n += comms.tombstone_imported(vid, subj, tomb)
        n += meetings.tombstone_imported(vid, subj, tomb)
        n += knowledge.tombstone_imported(vid, subj, tomb)
    n += agreements.tombstone_imported(subj, tomb)
    gone = set(subj)

    def change(doc: Dict[str, Any]) -> None:
        for k in ("persons", "channels", "agreements"):
            for key, w in list(doc[k].items()):
                if w in gone:
                    doc[k][key] = "(erased)"
        from agentic_core.migration import readers as RD
        RD.blank_lines(doc, ws_ids=gone)                # G44a (FU-2815): the accounts a person mapped them to
    _note(mandate_id, change)
    return n
