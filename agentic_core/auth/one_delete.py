"""G193 (W3538, FU-3552) - A PERSON'S DELETE OF ONE THING OF THEIR OWN SURVIVES A RESTORE.

A delete of everything has been a line of the erasure journal since G58; a delete of ONE thing was written nowhere, so an older
copy of its store (a snapshot, a backup, the disk) brought it back unsaid. Now each is one "self_deleted" line whose store is
"one_thing": which kind of thing, its id and the account; never a word of it. The id is random and given once, so nothing
made since can bear it, and the replay takes out exactly that thing, whenever a copy brings it back. One id is not: a project a
migration brings over has the same id each time it is brought, so one made after the delete is kept (_made_since).

KINDS is the table: how each kind is taken out again. ANSWERS says for every DELETE route the platform mounts whether it is
journalled here, journalled elsewhere, or why it is not; a route added without an answer is red (test_g193_records.py)."""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Tuple

STORE = "one_thing"
MOST = 160


def journal(kind: str, thing: Any, user: Any = None, user_id: Any = None) -> str:
    """One line for one delete, and the words the route answers with. With sign-in off there is no account, and the thing's own id
    stands in its place, as a complaint's reference does."""
    from agentic_core.auth import erase_person as EP
    if kind not in KINDS:
        raise ValueError(f"no such kind of thing: {kind}")
    u = user if isinstance(user, dict) else {}
    uid = str(user_id or u.get("user_id") or thing)
    return EP.journal_self_deleted(STORE, str(u.get("username") or uid), uid, f"{kind}:{thing}")


def replay(lines: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """(the lines whose thing a restored copy holds again, each taken out; the files that stay shut). One pass for each file: a start
    reads each once, however many deletes the journal holds. Review 2 of G193: a file nobody can read shows nobody the thing either, so
    it is named and stays shut and the rest is served (_shut). Any other failure raises: the replay stops and holds, for the thing
    could still be shown."""
    by: Dict[str, List[Tuple[Dict[str, Any], str]]] = {}
    for e in lines:
        kind, _, thing = str(e.get("part") or "").partition(":")
        if kind not in KINDS or not thing:
            raise ValueError("a journalled delete names no kind of thing this version knows")
        by.setdefault(kind, []).append((e, thing))
    out, shut = [], []
    for kind, rows in by.items():
        for p in MANY[kind]() if kind in MANY else ():       # FU-3782 - each file by itself: one that is shut keeps nobody else's shut
            try:
                out += [e for e, _thing in KINDS[kind][1](rows, [p])]
            except Exception as exc:                 # noqa: BLE001 - raised again unless this one file is shut to all
                row = shut_row(kind, p, exc)
                if row is None:
                    raise
                shut.append(row)
        if kind in MANY:
            continue
        files: Dict[Any, List[Tuple[Dict[str, Any], str]]] = {}
        for r in rows:
            files.setdefault(FILE[kind](r[0]) if kind in FILE else None, []).append(r)
        for p, mine in files.items():
            try:
                out += [e for e, _thing in KINDS[kind][1](mine)]
            except Exception as exc:                 # noqa: BLE001 - looked at, and raised again unless the file itself is shut to all
                row = shut_row(kind, p, exc) if p is not None else None
                if row is None:
                    raise
                shut.append(row)
    return out, shut


def shut_row(kind: str, p: Any, exc: Exception, what: str = "") -> Any:
    """The file P as the list of shut files names it, or None when it is not proven shut to every reader (_shut)."""
    why = _shut(kind, p, exc)
    return None if why is None else {"kind": kind, "what": what or KINDS[kind][0], "file": str(p), "why": why, "seen": seen(p)}


class StaysShut(Exception):
    """FU-3782 - a delete of everything took out DONE records and met files that stay shut (their rows)."""
    def __init__(self, rows: List[Dict[str, Any]], done: int):
        super().__init__("a file stays shut")
        self.rows, self.done = rows, done


def seen(p) -> Any:
    """What tells that a shut file has changed since (None: it is not there, or cannot be opened)."""
    from agentic_core.config import file_identity
    try:
        return list(file_identity(p))
    except OSError:
        return None


def _shut(kind: str, p: Any, exc: Exception) -> Any:
    """Why the file P is shut to every reader, or None when that is not proven: one that is only locked for now, whose disk fails, or
    that a tolerant reader would still show (TOLERANT), is not."""
    import json
    import sqlite3
    if isinstance(exc, OSError):
        return None
    try:
        with open(p, "rb") as f:
            raw = f.read() if kind != "kept" else f.read(16)
    except OSError:
        return None
    if kind == "kept":                               # the interaction log: each of its readers checks it whole first
        if raw != b"SQLite format 3\x00":
            return "it is not a database"
        try:
            c = sqlite3.connect(str(p), timeout=5)
            try:
                got = c.execute("PRAGMA quick_check").fetchone()
            finally:
                c.close()
        except sqlite3.OperationalError:             # locked, or the disk
            return None
        except sqlite3.DatabaseError:
            return "it is damaged"
        return None if got and got[0] == "ok" else "it is damaged"
    for enc in ("utf-8", "latin-1") if kind in TOLERANT else ("utf-8",):
        try:
            json.loads(raw.decode(enc))
            break
        except (ValueError, RecursionError):
            continue
    else:
        return "it is cut short or damaged"
    refused = getattr(exc, "status_code", None) or getattr(exc, "status", None) or type(exc).__name__
    if kind in TOLERANT or refused not in (503, "StoreUnavailable") or \
            any(w in f"{exc} {getattr(exc, 'detail', '')}" for w in ("locked", "Error")):
        return None
    return "it is not in the shape of its store"     # every reader of these asks for the shape first


# ── the kinds ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def _kept(rows):
    """The log's rows still there under these kept ids, and the recall entries made from each. An id is a row's for good; one of a log
    older than the ids (W1745) was given new ones when it opened, and is not found."""
    from agentic_core.ai import logger as log
    from agentic_core.ai.memory import memory
    from agentic_core.api import kept
    there, done = log.which_named([t for _e, t in rows]), []
    for e, thing in rows:
        r = log.row_named(thing) if thing in there else None
        if r is None or not r["owner_id"]:
            continue
        who = {"username": r["owner_id"], "user_id": e["user_id"]}
        _recall_read_whole(memory)
        memory.forget(r["owner_id"], (r["agent"],), prompt=r["question"], keep_if=lambda x: not kept._entry_mine(x, who))
        if log.delete_rows(r["owner_id"], (r["agent"],), rowid=thing):
            done.append((e, thing))
    return done


def _recall_read_whole(memory) -> None:
    """The recall store mends itself from what reads of it at the next AI call (ai/memory.py _load). It does so here first, so what it
    saves of a damaged file is looked at too, and one small file does not hold the platform."""
    import json
    import os
    from agentic_core.config import store_lock
    with store_lock(memory.storage_path):
        if os.path.exists(memory.storage_path):
            try:
                with open(memory.storage_path, encoding="utf-8") as f:
                    json.load(f)
            except ValueError:
                memory._load()


def _reflection(rows):
    from agentic_core.config import StoreUnavailable, atomic_write_json, read_json_strict, store_lock
    from agentic_core.religious_domain.reflection import writing as w
    done = []
    for uid in {e["user_id"] for e, _t in rows}:
        mine, p = [r for r in rows if r[0]["user_id"] == uid], w.path_for(uid)
        if not p.exists():
            continue
        with store_lock(w._lock()):
            doc = read_json_strict(p, None, expect=dict)
            if not w._whole(doc, uid):
                raise StoreUnavailable(str(p), "not this account's whole file")
            had = {str(x.get("entry_id")) for part in w.PARTS for x in doc[part] if isinstance(x, dict)}
            gone = [r for r in mine if r[1] in had]
            if gone:
                ids = {t for _e, t in gone}
                for part in w.PARTS:
                    doc[part] = [x for x in doc[part] if not (isinstance(x, dict) and x.get("entry_id") in ids)]
                atomic_write_json(p, doc)
            done += gone
    return done


def _circle(rows):
    """A learner's own note, a note pinned for them, a share they ended (a recording's bytes with it), a result they took back,
    and a challenge they stopped."""
    from agentic_core.religious_domain import circle as c
    parts = ("notes", "word_notes", "shares", "spot_checks", "challenges")

    def held(d):
        return {str(x.get("id")): x for part in parts for x in d.get(part) or [] if isinstance(x, dict)}
    if not c._path().exists() or not any(t in held(c._read()) for _e, t in rows):
        return []

    def run(d):
        had = held(d)
        gone = [r for r in rows if r[1] in had]
        ids = {t for _e, t in gone}
        for x in d.get("shares") or []:
            if isinstance(x, dict) and x.get("id") in ids:
                c._drop_bytes(x)
        for part in parts:
            if part in d:
                d[part] = [x for x in d[part] if not (isinstance(x, dict) and x.get("id") in ids)]
        return gone
    return c._change(run)


def _child_files():
    from agentic_core.api import qep_children as q
    folder = q._record_path("x").parent
    return sorted(folder.glob("*.json")) if folder.is_dir() else []


def _child_parts(rows, files=None):
    """One numbered child's practice, the feedback for them, or the children's circle, of an adult's own record (FU-3640). The file is
    named by a digest, so each is asked for the ids."""
    from agentic_core.api import qep_children as q
    from agentic_core.config import store_lock
    want, done = {t: e for e, t in rows}, []
    for p in _child_files() if files is None else files:
        with store_lock(p):
            rec = q._load(p)
            ids = rec.get("ids") or {}
            here = {k: t for k, t in ids.items() if t in want}
            for k in here:
                part, _, slot = k.partition(":")
                (rec.get(part) or {}).pop(slot, None)
                ids.pop(k)
            gone = list(here.values())
            if (rec.get("circle") or {}).get("id") in want:
                gone.append(rec.pop("circle")["id"])
            if gone:
                q._keep(p, rec)
        done += [(want[t], t) for t in gone]
    return done


def _palace_places(rows):
    from agentic_core.config import store_lock
    from agentic_core.religious_domain.immersive import palace
    want, done = {t: e for e, t in rows}, []
    if not palace._path().exists():
        return done
    with store_lock(palace._path()):
        d = palace._load()
        for rec in d["palaces"].values():
            places = rec.get("placements") or {}
            for k in [k for k, x in places.items() if isinstance(x, dict) and x.get("id") in want]:
                t = places.pop(k)["id"]
                done.append((want[t], t))
        if done:
            palace._save(d)
    return done


def _week_entries(rows):
    from agentic_core.api import wellbeing as w
    if not w._store_path().exists():
        return []
    with w._lock():
        d = w._read()
        had = {e.get("id") for e in d["entries"] if isinstance(e, dict)}
        gone = [r for r in rows if r[1] in had]
        if gone:
            ids = {t for _e, t in gone}
            d["entries"] = [e for e in d["entries"] if not (isinstance(e, dict) and e.get("id") in ids)]
            w._write(d)
    return gone


def _week_shares(rows):
    """A share taken away, or given to another account instead: the entry stays, and that share of it is taken away again. One made to
    the same account after the line says so by its own time."""
    from agentic_core.api import wellbeing as w
    if not w._store_path().exists():
        return []
    done = []
    with w._lock():
        d = w._read()
        for e, thing in rows:
            eid, _, to = thing.partition(":")
            for x in d["entries"]:
                if isinstance(x, dict) and x.get("id") == eid and x.get("shared_with") and \
                        str(x.get("shared_with_id") or "") == to and str(x.get("shared_at") or "") <= str(e["at"]):
                    w.end_share(x)
                    done.append((e, thing))
        if done:
            w._write(d)
    return done


def _made_since(p, at: str) -> bool:
    """Whether the project now there was made after the delete at AT (whose time is a whole second: one made in it is taken as before)."""
    import calendar
    import json
    import time
    try:
        made = json.loads(p.read_text(encoding="utf-8")).get("created_at")
    except (OSError, ValueError, AttributeError):
        return False
    return isinstance(made, (int, float)) and made >= calendar.timegm(time.strptime(at, "%Y-%m-%dT%H:%M:%SZ")) + 1


def _files(where: Callable[[str], Any]):
    def out(rows):
        done = []
        for e, thing in rows:
            p = where(thing) if thing.isalnum() else None
            if p is not None and p.is_file() and not (where is _project and _made_since(p, str(e["at"]))):
                p.unlink()
                done.append((e, thing))
        return done
    return out


def _project(thing):
    from agentic_core.projects import api
    return api._path(thing)


def _listing(thing):
    from agentic_core.api import marketplace
    p = marketplace._listing_path(thing)
    #  one sold in the copy is kept: a receipt never points at a listing that is gone (W444)
    return p if p.is_file() and not (marketplace._read_doc(p) or {}).get("sales_count") else None


def _uploads(rows):
    from agentic_core.ingestion import api
    m, done = api.ingestion_manager, []
    on_disk = m._load_registry()
    for e, thing in rows:
        row = next((x for x in on_disk if x.get("file_id") == thing), None)
        if row is not None:
            p = api.stored_path(row)
            if p is not None and p.exists():
                p.unlink()
            done.append((e, thing))
    if done:
        ids = {t for _e, t in done}
        m.registry = [x for x in on_disk if x.get("file_id") not in ids]
        m._save_registry()
    return done


def _science(which: str):
    def out(rows):
        from agentic_core.science import evidence, library
        done = []
        for e, thing in rows:
            owner = None if e["user_id"] == thing else e["user_id"]
            try:
                getattr(library, which)(owner, evidence.ANY, thing, again=True)
            except evidence.Unknown:
                continue
            done.append((e, thing))
        return done
    return out


def _listed(lock: str, read: str, write: str):
    def out(rows):
        from agentic_core.api import resource_fabric as rf
        with getattr(rf, lock)():
            now = getattr(rf, read)()
            had = {x.get("id") for x in now}
            gone = [r for r in rows if r[1] in had]
            if gone:
                ids = {t for _e, t in gone}
                getattr(rf, write)([x for x in now if x.get("id") not in ids])
        return gone
    return out


KINDS: Dict[str, Tuple[str, Callable]] = {
    "kept": ("one kept question with its answer, and the recall entries made from it", _kept),
    "reflection": ("one entry of an adult's private writing, Fitrah words or deeds", _reflection),
    "circle": ("one pinned note, share, kept result or challenge of a learner's", _circle),
    "child_part": ("one numbered child's practice or feedback, or the children's circle, of an adult's own record", _child_parts),
    "palace_place": ("one place of a person's memory palace", _palace_places),
    "week_entry": ("one entry of a person's own week", _week_entries),
    "week_share": ("the share of one entry of a person's own week", _week_shares),
    "project": ("one project", _files(_project)),
    "listing": ("one listing of the marketplace, never sold", _files(_listing)),
    "upload": ("one uploaded file and its row", _uploads),
    "science_source": ("one source of a person's Science library, with its spans, documents and notes", _science("delete_source")),
    "science_collection": ("one collection of a person's Science library", _science("delete_collection")),
    "design": ("one saved design", _listed("_compositions_lock", "_compositions_for_write", "_save_compositions")),
    "cascade": ("one saved cascade", _listed("_swarm_lock", "_swarms_or_503", "_save_swarms")),
}


def _own_writing(e):
    from agentic_core.religious_domain.reflection import writing
    return writing.path_for(e["user_id"])


def _own_science(e):
    from agentic_core.science import evidence
    return evidence._path(evidence.owner_key(None if str(e.get("part")).partition(":")[2] == e["user_id"] else e["user_id"]))


def _of(module: str, name: str):
    def out(_e):
        import importlib
        import pathlib
        x = getattr(importlib.import_module(module), name)
        return pathlib.Path(x() if callable(x) else x)
    return out


def _log_file(_e):
    import pathlib
    from agentic_core.ai import logger
    return pathlib.Path(logger.interaction_logger.db_path)


def _upload_rows(_e):
    from agentic_core.ingestion import api
    return api.ingestion_manager.registry_path


#  the one file that holds a kind's things, whole: what cannot be read of it, nobody can. A project and a listing are a file each,
#  taken out unread
FILE: Dict[str, Callable] = {
    "kept": _log_file, "reflection": _own_writing, "circle": _of("agentic_core.religious_domain.circle", "_path"),
    "week_entry": _of("agentic_core.api.wellbeing", "_store_path"), "week_share": _of("agentic_core.api.wellbeing", "_store_path"),
    "palace_place": _of("agentic_core.religious_domain.immersive.palace", "_path"),
    "upload": _upload_rows, "science_source": _own_science, "science_collection": _own_science,
    "design": _of("agentic_core.api.resource_fabric", "_STORE"), "cascade": _of("agentic_core.api.resource_fabric", "_SWARM_STORE")}
#  FU-3782 - a kind whose things are in many files, one for each person: each is looked through by itself
MANY: Dict[str, Callable] = {"child_part": _child_files}
#  its kinds have a reader that takes what the strict one refuses, so only a file that is no JSON at all is shut to it
TOLERANT = ("design",)

#  every DELETE route: "one:<kind>" journalled here, "all: ..." a delete of everything with its own row of the journal, or why none
ANSWERS: Dict[str, str] = {
    "/api/v1/kept/{page}/{rowid}": "one:kept",
    "/api/v1/law/kept/{rowid}": "one:kept",
    "/api/v1/kept/{page}": "all: kept",
    "/api/v1/law/kept": "all: kept",
    "/api/v1/user/workspace": "all: user_workspace",
    "/api/v1/user/profile": "all: user_workspace",
    "/api/v1/qep/learner/{uid}": "all: qep_learner",
    "/api/v1/qep/reflection/mine": "all: reflection_private",
    "/api/v1/qep/reflection/writing/{entry_id}": "one:reflection",
    "/api/v1/qep/reflection/fitrah/{entry_id}": "one:reflection",
    "/api/v1/qep/worship/deeds/{entry_id}": "one:reflection",
    "/api/v1/qep/notes/{note_id}": "one:circle",
    "/api/v1/qep/circle/word-notes/{word_note_id}": "one:circle",
    "/api/v1/qep/circle/shares/{share_id}": "one:circle",
    "/api/v1/qep/circle/kept-results/{kept_id}": "one:circle",
    "/api/v1/wellbeing/entries/{entry_id}": "one:week_entry",
    "/api/v1/wellbeing/entries/{entry_id}/share": "one:week_share",
    "/api/v1/projects/{project_id}": "one:project",
    "/api/v1/marketplace/listings/{listing_id}": "one:listing",
    "/api/v1/ingest/{file_id}": "one:upload",
    "/api/v1/science/library/sources/{source_id}": "one:science_source",
    "/api/v1/science/library/collections/{collection_id}": "one:science_collection",
    "/api/v1/resources/compositions/{cid}": "one:design",
    "/api/v1/resources/swarm/{sid}": "one:cascade",
    "/api/v1/avatar/session/{session_id}": "it is kept in memory only: no copy of it is ever taken",
    "/api/v1/auth/api-key/{key_id}": "a revoked key keeps its row, and no restore of a snapshot puts the accounts back; a backup's takes "
                                     "the live accounts",
    "/api/v1/hub/agents/{agent_id}": "a retired registration keeps its row, which every restore holds against the copy "
                                     "(agentic_core/older_copies.py)",
    "/api/v1/qep/circle/events/{event_id}/entry": "no snapshot puts the circle's store back, and a backup's restore takes the live one "
                                                  "(agentic_core/older_copies.py)",
    #  FU-3640 - each has an id since G193; one kept before that has none (a challenge and a children's circle always had)
    "/api/v1/qep/challenge": "one:circle",
    "/api/v1/qep/children/challenge/{child}": "one:child_part",
    "/api/v1/qep/children/circle": "one:child_part",
    "/api/v1/qep/children/companion/{child}/feedback": "one:child_part",
    "/api/v1/qep/immersive/palace/{palace_id}/loci/{locus_id}": "one:palace_place",
}
