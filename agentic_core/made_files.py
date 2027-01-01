"""G186 step 4 (FU-3824; P16.21, P4.2) - WHOSE EACH DOCUMENT THE PLATFORM WROTE FOR A PERSON IS, KNOWN WHERE IT IS WRITTEN.

A project's output and the studio's are plain files (synthesis_outputs/<id>.txt, .md, .json, .html): nothing in one says whose
it is, a project's list of its outputs went with the project, and the studio's list was this process's memory. So a person's
erasure left the text, and their own file could not carry it. Now:
  - made_files/<id>.json, one record beside each such file, written BEFORE the file (record()): its owner, bound to the
    account's id as every record is (auth/owner_ids.py), its project when it has one, and the accounts whose uploads it was
    composed from when they are not its owner's;
  - a stage proposal and a journey's bill of materials carry their owner in their own record (projects/api.py,
    api/develop_artefact.py);
  - adopt(): what an earlier version wrote takes the owner of the project or the journey that still names it. That is read
    from their record, never guessed. It runs at the platform's start, before an erasure and before a bundle.
THE PAGE'S RULE: a project, and all that is made in it, is its owner's by account id (owner_ids.may_reach). A give-back moves
these records with the project (owner_ids.STORES). A journey that established a business is that business's founding record,
and its bill with it: kept (decision 19), and in the business's bundle.

WHAT EARLIER ERASURES LEFT BEHIND (left_behind()): a document, a proposal or a bill whose project or journey is gone and that
names nobody. Whose it was can no longer be told, so an administrator alone reaches it, the erasure's report counts it, and
nothing deletes it by itself. The Owner deletes them all, on the machine:
    python -m agentic_core.made_files                          counts them, by kind, and changes nothing
    python -m agentic_core.made_files --delete-left-behind     asks for the count to be typed back, then deletes them
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
from typing import Any, Dict, List, Optional

FOLDER = "made_files"
_ID = re.compile(r"^[0-9a-f][0-9a-f-]{7,63}\Z")
KINDS = {"documents": "documents the platform wrote, of a project that is gone or of the studio, with nobody's name on them",
         "proposals": "proposals to move a project that is gone, with nobody's name on them",
         "bills": "bills of materials of a journey that is gone, with nobody's name on them"}
LEFT_SAID = ("whose each was can no longer be told, so this erasure does not reach them and one may hold this person's words. "
             "Only an administrator reaches them, nothing deletes them by itself, and the Owner can: python -m "
             "agentic_core.made_files --delete-left-behind")


class Unread(Exception):
    """A record that says whose a file is could not be read whole: nothing is decided about any file."""


class Ended(Exception):
    """The account that asked has ended while its document was being written: nothing of it is kept."""


def asker_ended() -> bool:
    """Whether the account whose request this runs in has ended since it asked (words_owner's own reading)."""
    from agentic_core.ai import words_owner
    return words_owner.of().basis == words_owner.ENDED


def named_has_ended(name: object) -> bool:
    """Whether NAME is the person whose request this runs in, and their account has ended since: a tally that counts work under
    its owner's name counts it without one then (their erasure took the name out, and this would bring it back)."""
    from agentic_core.api._ai_provenance import request_user
    return bool(name) and str(name) == request_user() and asker_ended()


def refuse_ended() -> None:
    """Called by each writer of what a long run made: a run begun before its asker's erasure writes nothing after it."""
    if asker_ended():
        raise Ended("the account that asked has ended, so nothing was kept")


def lock():
    """Held while whose each document is, is read and written: an erasure, a give-back and the Owner's deletion each wait
    for an adoption that began before them, so none is written back behind them."""
    from agentic_core.config import store_lock
    return store_lock(_folder())


def _folder() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path("made_files"))


def _path(output_id: str) -> pathlib.Path:
    if not _ID.match(str(output_id or "")):
        raise ValueError("no such document")
    return _folder() / f"{output_id}.json"


def record(output_id: str, name: str, owner_id: Optional[str], binding: Dict[str, Any], *, kind: str,
           project_id: Optional[str] = None, title: str = "", from_accounts: Any = (), made_at: Optional[str] = None) -> None:
    """Whose the file about to be written is. Raises when it cannot be kept: no document is written without it."""
    refuse_ended()
    _record(output_id, name, owner_id, binding, kind=kind, project_id=project_id, title=title, from_accounts=from_accounts,
            made_at=made_at)


def _record(output_id: str, name: str, owner_id: Optional[str], binding: Dict[str, Any], *, kind: str,
            project_id: Optional[str] = None, title: str = "", from_accounts: Any = (), made_at: Optional[str] = None) -> None:
    from agentic_core.config import atomic_write_json
    from agentic_core.ops.contracts import now_iso
    p = _path(output_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(p, {"id": output_id, "kind": kind, "file": name, "title": str(title or "")[:200], "made_at": made_at or now_iso(),
                          "project_id": project_id, "owner_id": owner_id, **binding,
                          **({"from_accounts": sorted(set(from_accounts))} if from_accounts else {})})


def read(output_id: str) -> Optional[Dict[str, Any]]:
    from agentic_core.config import read_text_steady
    try:
        rec = json.loads(read_text_steady(_path(output_id)))
    except (OSError, ValueError):
        return None
    return rec if isinstance(rec, dict) else None


def folders() -> List[pathlib.Path]:
    """Where the two writers keep their files (a project's folder can be moved by its variable)."""
    from agentic_core.projects import api as pa
    from agentic_core.synthesis import api as sa
    return list(dict.fromkeys(pathlib.Path(x) for x in (pa._OUTPUTS_DIR, sa.synthesis_manager.output_dir)))


def files_of(output_id: str) -> List[pathlib.Path]:
    return [p for d in folders() if d.is_dir() for p in sorted(d.glob(f"{output_id}.*")) if p.is_file()] if _ID.match(
        str(output_id or "")) else []


def _records(where: pathlib.Path) -> Dict[str, Dict[str, Any]]:
    from agentic_core.config import read_text_steady
    out = {}
    for p in sorted(where.glob("*.json")) if where.is_dir() else ():
        try:
            rec = json.loads(read_text_steady(p))
        except FileNotFoundError:
            continue
        except (OSError, ValueError):
            raise Unread(f"a record of {where.name} could not be read whole") from None
        if not isinstance(rec, dict):
            raise Unread(f"a record of {where.name} could not be read whole")
        out[p.stem] = rec
    return out


def _stores() -> tuple:
    from agentic_core.api import develop_artefact as da, genesis
    from agentic_core.projects import api as pa
    return pathlib.Path(pa._STORE), pathlib.Path(pa._PROPOSALS_DIR), pathlib.Path(genesis._journey_store()), pathlib.Path(da._store())


def _named(rec: Dict[str, Any]) -> bool:
    return bool(rec.get("owner_id") or rec.get("owner_account_id"))


def _keys(parent: Dict[str, Any], path: pathlib.Path, store: str) -> Dict[str, Any]:
    """The owner a project's or a journey's record names, with its binding (a record not bound yet by the same rule)."""
    from agentic_core.auth import owner_ids as oi
    from agentic_core.config import single_user_owner
    name = parent.get("owner_id") or (single_user_owner()["owner_id"] if store in oi.UNNAMED_IS_THE_SINGLE_USER_OWNERS else None)
    if oi.is_bound(parent):
        return {"owner_id": name, **oi.carried_keys(parent)}
    uid, why = oi._bind_rec(parent, "owner_id", path, store)
    return {"owner_id": name, oi.ENTITY_ACCOUNT: uid, oi.ENTITY_BASIS: why, oi.ENTITY_BOUND_AT: oi._stamp()}


def adopt() -> int:
    """Each file and record of an earlier version given the owner its project or its journey names. Returns how many were
    written; Unread (and nothing more is written) when one of those records cannot be read whole."""
    from agentic_core.auth import owner_ids as oi
    try:
        with lock():
            return oi._walk(_adopt)
    except oi.Unread:
        raise Unread("the users store or the names' history could not be read whole") from None


def _named_by(projects: Dict[str, Dict[str, Any]]) -> Dict[str, List[str]]:
    """{a document's id: the projects whose list names it}."""
    out: Dict[str, List[str]] = {}
    for pid, rec in projects.items():
        for o in rec.get("outputs") or ():
            if isinstance(o, dict) and o.get("output_id"):
                out.setdefault(str(o["output_id"]), []).append(pid)
    return out


def _adopt() -> int:
    from agentic_core.auth import owner_ids as oi
    from agentic_core.config import atomic_write_json, read_text_steady, store_lock
    projects_at, proposals_at, journeys_at, bills_at = _stores()
    projects, journeys, have, n = _records(projects_at), _records(journeys_at), _records(_folder()), 0
    named = _named_by(projects)
    for pid, rec in projects.items():
        for o in rec.get("outputs") or ():
            oid = str(o.get("output_id") or "") if isinstance(o, dict) else ""
            if oid in have and (_named(have[oid]) or not _named(rec)) or not files_of(oid):
                continue
            keys = _keys(rec, projects_at / f"{pid}.json", "projects")
            if any(_keys(projects[x], projects_at / f"{x}.json", "projects").get(oi.ENTITY_ACCOUNT) != keys.get(oi.ENTITY_ACCOUNT)
                   for x in named[oid]):
                continue                                  # two people's projects name it: nobody is guessed
            _record(oid, files_of(oid)[0].name, None, keys, kind="project",
                   project_id=pid, title=str(rec.get("title") or ""), made_at=oi._iso(o.get("created_at")))
            n += 1

    def take(where: pathlib.Path, stem: str, keys: Dict[str, Any]) -> int:
        p = where / f"{stem}.json"
        if not keys or "established_vsb" not in keys and not _named(keys):     # its project names nobody either
            return 0
        with store_lock(p):
            try:
                rec = json.loads(read_text_steady(p))         # as it stands now, under its lock
            except FileNotFoundError:
                return 0
            except (OSError, ValueError):                 # passed over, it would stay nobody's, and an erasure would miss it unsaid
                raise Unread(f"a record of {where.name} could not be read whole") from None
            if all(rec.get(k) == v for k, v in keys.items()):
                return 0
            atomic_write_json(p, {**rec, **keys})
        return 1
    for stem, rec in _records(proposals_at).items():
        pid = str(rec.get("project_id") or "")
        if not _named(rec) and pid in projects:
            n += take(proposals_at, stem, _keys(projects[pid], projects_at / f"{pid}.json", "projects"))
    for stem, rec in _records(bills_at).items():
        j = journeys.get(stem)
        if j is None:
            continue
        keys = {} if _named(rec) else _keys(j, journeys_at / f"{stem}.json", "genesis_journeys")
        if j.get("established_vsb") and rec.get("established_vsb") != j["established_vsb"]:
            keys["established_vsb"] = j["established_vsb"]
        n += take(bills_at, stem, keys)
    return n


def left_behind() -> Dict[str, List[pathlib.Path]]:
    """{kind: its files} of what names nobody and whose project or journey is gone. Unread when that cannot be told."""
    adopt()
    projects_at, proposals_at, journeys_at, bills_at = _stores()
    #  the files are listed BEFORE the records are read: each record is written before its file, so one made meanwhile is
    #  never met without it
    files = [p for d in folders() if d.is_dir() for p in sorted(d.iterdir()) if p.is_file() and _ID.match(p.stem)]
    proposals, bills = _records(proposals_at), _records(bills_at)
    projects, journeys, have = _records(projects_at), _records(journeys_at), _records(_folder())
    named = _named_by(projects)

    def gone(rec: Optional[Dict[str, Any]]) -> bool:
        return rec is None or not _named(rec) and str(rec.get("project_id") or "") not in projects
    return {"documents": [p for p in files if gone(have.get(p.stem)) and p.stem not in named],
            "proposals": [proposals_at / f"{s}.json" for s, r in proposals.items() if gone(r)],
            "bills": [bills_at / f"{s}.json" for s, r in bills.items() if not _named(r) and s not in journeys]}


def left_said() -> str:
    """What the erasure's report says of them ("" when there is none)."""
    got = {k: len(v) for k, v in left_behind().items() if v}
    return ("; ".join(f"{n} {KINDS[k]}" for k, n in got.items()) + ": " + LEFT_SAID) if got else ""


def delete_left_behind(counted: Dict[str, List[pathlib.Path]]) -> Dict[str, int]:
    """Those the Owner counted, deleted, when they are still exactly what is left behind; Unread, and nothing deleted, when
    they are not. The Owner's act (main): no route and no sweep calls it."""
    with lock():
        now = left_behind()
        if now != counted:
            raise Unread("what is left behind changed while the count was typed; count again")
        for kind, paths in now.items():
            for p in paths:
                p.unlink(missing_ok=True)
                if kind == "documents":
                    _path(p.stem).unlink(missing_ok=True)
    return {k: len(v) for k, v in now.items()}


def erase_texts(owned, account_id: Optional[str]) -> int:
    """retention.erase: the text of each document that is the person's, and of one composed for somebody else from a file
    this person sent (its record stays that asker's, and says the text went)."""
    with lock():                                          # after any adoption that began before it
        return _erase_texts(owned, account_id)


def _erase_texts(owned, account_id: Optional[str]) -> int:
    from agentic_core.config import atomic_write_json
    n = 0
    for oid, rec in _records(_folder()).items():
        used = bool(account_id) and account_id in (rec.get("from_accounts") or ())
        if not owned(rec, _path(oid)) and not used:
            continue
        for p in files_of(oid):
            p.unlink()
            n += 1
        if not owned(rec, _path(oid)):
            rec = {**rec, "title": "", "text": "erased with the person whose file it was composed from",
                   "from_accounts": [a for a in rec["from_accounts"] if a != account_id]}
            atomic_write_json(_path(oid), rec)
    return n


def main(argv: Optional[List[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args not in ([], ["--delete-left-behind"]):
        print("usage: python -m agentic_core.made_files [--delete-left-behind]", file=sys.stderr)
        return 2
    try:
        got = left_behind()
        n = sum(map(len, got.values()))
        for k, v in got.items():
            print(f"  {len(v)} {KINDS[k]}")
        if not args or not n:
            print("  nothing was changed")
            return 0
        try:
            typed = input(f"Deleting these {n} cannot be undone; a snapshot taken before keeps its own copy until it is "
                          f"pruned. Type {n} to delete them: ")
        except (EOFError, KeyboardInterrupt):
            typed = ""
        if typed.strip() != str(n):
            print("  not deleted: the count was not typed back")
            return 1
        print("  deleted: " + ", ".join(f"{v} {k}" for k, v in delete_left_behind(got).items()))
        return 0
    except (Unread, OSError) as exc:
        print(f"  refused: {exc if isinstance(exc, Unread) else type(exc).__name__}. Nothing more was changed", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
