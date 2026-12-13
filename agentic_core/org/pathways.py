"""PATHWAYS INSIDE AN ENTITY: AN ORDERED LIST OF ITS KNOWLEDGE RECORDS (AND RESEARCH LIBRARY ITEMS BY ID); COMPLETION IS
A FACT THE PERSON HOLDS AND SHARES WITH THE ENTITY'S OWNER ONLY BY THEIR OWN ACT (W2210, merged round G28 (R06); P9.10
clause 4; the Owner's ruling MQ18 of 4 Dec 2026: training and pathway progress belong to the person, shared with an
employer only by their act, until the solicitor answers).

Served by agentic_core/api/org.py (/api/v1/org/{vsb_id}/pathways...) behind the organisation's channels' gate
(agentic_core/api/comms.py _gate: sign-in off 423, a child's account 403, a caller who is not a member of the entity
now answered exactly as for an id that names nothing, the hold H44).

    pathway   {pathway_id, title, steps [{kind: knowledge|library, id}] in order, created_by}: every member reads it;
              a knowledge step is shown only where the reader may open that record now ("a step you cannot open").
    progress  the person's own: which steps THEY say they completed (W1777's pattern: a fact the person holds), kept
              per account. Read by the person; by the entity's owner ONLY while the person shares it with the owner,
              by their own act (share / unshare: taken back at once); by nobody else - another member, an
              administrator, another entity - answered as for an id that names nothing (404). No certificate, no
              accreditation claim, no score, no ranking, no reminder.

THE STORE: org/{vsb_id}/pathways.json (_path), read whole and written whole under its lock: {"pathways": [...],
"progress": {account_id: {pathway_id: {"done": [step index...], "shared_with_owner": bool}}}}. Its retention entry is
docs/RETENTION_REGISTER.json's; the erasure is the hook table's row "org_g28": the person's progress taken out whole
(it is theirs alone) and their account id taken out of the pathways they made; nothing else is deleted.
"""
from __future__ import annotations

import logging
import pathlib
import re
import time
import uuid
from typing import Any, Dict, List

_log = logging.getLogger("agentic_core.org.pathways")

STEP_KINDS = ("knowledge", "library")
TITLE_CAP = 120
STEPS_CAP = 50
NOT_A_CERTIFICATE = ("Completion is a fact you hold about yourself: no certificate, no accreditation and no score. It "
                     "is shown to the entity's owner only while you share it, by your own act.")
STEP_CLOSED = "a step you cannot open"
LIBRARY = "a Research Library item, by its id (opened in the library)"
_ID = re.compile(r"^pw-[0-9a-f]{12}$")


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


class NotYours(Refused):
    def __init__(self):
        super().__init__(404, "")


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _path(vsb_id: str) -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path("org", vsb_id, "pathways.json"))


def _new() -> Dict[str, Any]:
    return {"pathways": [], "progress": {}}


def _read(vsb_id: str) -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        doc = read_json_strict(_path(vsb_id), _new, expect=dict)
    except StoreUnavailable as e:
        raise Refused(503, f"{e}. Nothing was written.") from None
    if not isinstance(doc.get("pathways"), list) or not isinstance(doc.get("progress"), dict):
        raise Refused(503, "pathways.json could not be read whole. Nothing was written.")
    return doc


def _write(vsb_id: str, doc: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    try:
        _path(vsb_id).parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(_path(vsb_id), doc)
    except Exception as e:                              # noqa: BLE001 - said, never silent
        raise Refused(503, f"pathways.json could not be written ({type(e).__name__}); nothing was changed.") from None


def _lock(vsb_id: str):
    from agentic_core.config import store_lock
    return store_lock(_path(vsb_id))


def _step_shown(i: int, s: Dict[str, Any], vsb_id: str, me: str, here) -> Dict[str, Any]:
    if s.get("kind") == "knowledge":
        from agentic_core.org import knowledge
        try:
            r = knowledge.find(vsb_id, str(s.get("id")), me, here)
            return {"step": i, "kind": "knowledge", "id": s.get("id"), "opens": True, "title": r.get("title")}
        except Exception:                               # noqa: BLE001 - any refusal reads as a step that does not open
            return {"step": i, "kind": "knowledge", "id": None, "opens": False, "title": STEP_CLOSED}
    return {"step": i, "kind": "library", "id": s.get("id"), "opens": True, "title": LIBRARY}


def _find(doc: Dict[str, Any], pathway_id: str) -> Dict[str, Any]:
    if not isinstance(pathway_id, str) or not _ID.match(pathway_id):
        raise NotYours()
    p = next((x for x in doc["pathways"] if isinstance(x, dict) and x.get("pathway_id") == pathway_id), None)
    if p is None:
        raise NotYours()
    return p


def _mine(doc: Dict[str, Any], me: str, pathway_id: str) -> Dict[str, Any]:
    row = (doc["progress"].get(me) or {}).get(pathway_id)
    return row if isinstance(row, dict) else {"done": [], "shared_with_owner": False}


def shown(p: Dict[str, Any], doc: Dict[str, Any], vsb_id: str, me: str, here) -> Dict[str, Any]:
    mine = _mine(doc, me, p["pathway_id"])
    return {"pathway_id": p["pathway_id"], "title": p.get("title"), "made_by": here.label(p.get("created_by")),
            "steps": [_step_shown(i, s, vsb_id, me, here) for i, s in enumerate(p.get("steps") or [])],
            "yours": {"done": sorted(int(x) for x in mine.get("done") or []),
                      "shared_with_owner": bool(mine.get("shared_with_owner"))},
            "is": NOT_A_CERTIFICATE}


def all_of(vsb_id: str, me: str, here) -> List[Dict[str, Any]]:
    if me not in here.ids:
        raise NotYours()
    doc = _read(vsb_id)
    return [shown(p, doc, vsb_id, me, here) for p in doc["pathways"] if isinstance(p, dict)]


def create(vsb_id: str, me: str, here, title: str, steps: List[Dict[str, Any]]) -> Dict[str, Any]:
    if me not in here.ids:
        raise NotYours()
    title = " ".join(str(title or "").split())
    if not title or len(title) > TITLE_CAP:
        raise Refused(422, f"a title is 1 to {TITLE_CAP} characters; nothing was written")
    if not steps or len(steps) > STEPS_CAP:
        raise Refused(422, f"a pathway has 1 to {STEPS_CAP} steps; nothing was written")
    out = []
    for s in steps:
        if not isinstance(s, dict) or set(s) != {"kind", "id"} or s.get("kind") not in STEP_KINDS \
                or not isinstance(s.get("id"), str) or not (0 < len(s["id"]) <= 120):
            raise Refused(422, f"a step is {{kind, id}} with kind one of {', '.join(STEP_KINDS)}; nothing was written")
        if s["kind"] == "knowledge":
            from agentic_core.org import knowledge
            try:
                knowledge.find(vsb_id, s["id"], me, here)
            except knowledge.Refused:
                raise Refused(422, "A knowledge step names a record of this entity you may open; that id names none. "
                                   "Nothing was written.") from None
        out.append({"kind": s["kind"], "id": s["id"]})
    p = {"pathway_id": f"pw-{uuid.uuid4().hex[:12]}", "title": title, "steps": out, "created_by": me,
         "created_at": _now()}
    with _lock(vsb_id):
        doc = _read(vsb_id)
        doc["pathways"].append(p)
        _write(vsb_id, doc)
    _log.info("org pathways: made %s/%s", vsb_id, p["pathway_id"])
    return shown(p, doc, vsb_id, me, here)


def _own(vsb_id: str, pathway_id: str, me: str, here, fn) -> Dict[str, Any]:
    if me not in here.ids:
        raise NotYours()
    with _lock(vsb_id):
        doc = _read(vsb_id)
        p = _find(doc, pathway_id)
        row = doc["progress"].setdefault(me, {}).setdefault(pathway_id, {"done": [], "shared_with_owner": False})
        fn(p, row)
        _write(vsb_id, doc)
    return shown(p, doc, vsb_id, me, here)


def complete(vsb_id: str, pathway_id: str, me: str, here, step: int) -> Dict[str, Any]:
    """The person says they completed a step: a fact they hold (the step's index), never a score."""
    def go(p, row):
        if not isinstance(step, int) or not (0 <= step < len(p.get("steps") or [])):
            raise Refused(422, "step is the index of one of this pathway's steps; nothing was written")
        if step not in row["done"]:
            row["done"].append(step)
    return _own(vsb_id, pathway_id, me, here, go)


def share(vsb_id: str, pathway_id: str, me: str, here, on: bool) -> Dict[str, Any]:
    """The person's own act: their progress shown to the entity's owner (on), or taken back at once (off)."""
    def go(p, row):
        row["shared_with_owner"] = bool(on)
        row["shared_at" if on else "unshared_at"] = _now()
    return _own(vsb_id, pathway_id, me, here, go)


def progress(vsb_id: str, pathway_id: str, me: str, here) -> Dict[str, Any]:
    """The caller's own progress; or, to the entity's owner, the progress of each person who shares it now (by their
    seat's label). Anyone else: as for an id that names nothing."""
    if me not in here.ids:
        raise NotYours()
    doc = _read(vsb_id)
    p = _find(doc, pathway_id)
    out = {"pathway_id": pathway_id, "steps": len(p.get("steps") or []), "is": NOT_A_CERTIFICATE,
           "yours": shown(p, doc, vsb_id, me, here)["yours"]}
    if me == here.owner_id:
        out["shared_with_you"] = sorted(
            ({"label": here.label(a), "done": sorted(int(x) for x in (rows.get(pathway_id) or {}).get("done") or [])}
             for a, rows in doc["progress"].items()
             if a != me and a in here.ids and isinstance(rows, dict)
             and (rows.get(pathway_id) or {}).get("shared_with_owner") is True), key=lambda r: r["label"])
    return out


def erase(account_id: str) -> int:
    from agentic_core.config import StoreUnavailable
    from agentic_core.org import comms
    if not account_id:
        return 0
    n = 0
    for ent in comms._entities_here():
        vid = ent.name
        if not _path(vid).exists():
            continue
        with _lock(vid):
            try:
                doc = _read(vid)
            except Refused as e:
                raise StoreUnavailable(_path(vid), e.detail) from None
            k = 0
            if account_id in doc["progress"]:
                doc["progress"].pop(account_id)        # the person's own facts, theirs alone: taken out whole
                k += 1
            for p in doc["pathways"]:
                if isinstance(p, dict) and p.get("created_by") == account_id:
                    p["created_by"] = None
                    k += 1
            if k:
                _write(vid, doc)
            n += k
    return n
