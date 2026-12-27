"""G193 (W3538, FU-3552) - A PERSON'S DELETE OF ONE THING OF THEIR OWN SURVIVES A RESTORE.

A delete of everything has been a line of the erasure journal since G58; a delete of ONE thing was written nowhere, so an older
copy of its store (a snapshot, a backup, the disk) brought it back unsaid. Now each is one "self_deleted" line whose store is
"one_thing": which kind of thing, its id and the account; never a word of it. The id is random and given once, so nothing
made since can bear it, and the replay takes out exactly that thing, whenever a copy brings it back.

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


def replay(lines: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The lines whose thing a restored copy holds again, each taken out. One pass for each kind: a start reads each store once,
    however many deletes the journal holds. A store that cannot be read raises: the replay stops and holds."""
    by: Dict[str, List[Tuple[Dict[str, Any], str]]] = {}
    for e in lines:
        kind, _, thing = str(e.get("part") or "").partition(":")
        if kind not in KINDS or not thing:
            raise ValueError("a journalled delete names no kind of thing this version knows")
        by.setdefault(kind, []).append((e, thing))
    out = []
    for kind, rows in by.items():
        out += [e for e, _thing in KINDS[kind][1](rows)]
    return out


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
        memory.forget(r["owner_id"], (r["agent"],), prompt=r["question"], keep_if=lambda x: not kept._entry_mine(x, who))
        if log.delete_rows(r["owner_id"], (r["agent"],), rowid=thing):
            done.append((e, thing))
    return done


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


def _child_parts(rows):
    """One numbered child's practice, the feedback for them, or the children's circle, of an adult's own record (FU-3640). The file is
    named by a digest, so each is asked for the ids."""
    from agentic_core.api import qep_children as q
    from agentic_core.config import store_lock
    folder, want, done = q._record_path("x").parent, {t: e for e, t in rows}, []
    for p in sorted(folder.glob("*.json")) if folder.is_dir() else []:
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


def _files(where: Callable[[str], Any]):
    def out(rows):
        done = []
        for e, thing in rows:
            p = where(thing) if thing.isalnum() else None
            if p is not None and p.is_file():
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
                getattr(library, which)(owner, evidence.ANY, thing)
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
