"""WHERE THE OWNER'S RECORDS ARE KEPT (W3528) - one list of the stores agentic_core/owner_records.py writes, for whatever
copies or restores stores.

The latest record decides: a release opens a gate, and a later withdrawal shuts it. So an older copy put back would undo a
withdrawal, and only the Owner may do that. No copy brings one back:

- a local snapshot never copies one, and names it as left out; a restore refuses one that an older snapshot still holds
  (agentic_core/ops/snapshots.py);
- a bundle restored never writes one (agentic_core/migration/restore.py);
- a backup archive keeps them, for the Owner, and its restore puts each aside under another name (scripts/backup_stores.py).

BY RULE, NOT BY A NAME'S SHAPE. Each kind the Owner's command writes is here with where its reader keeps it, and no store is
named here: the reader's own name for it is asked each time. The command refuses to release a kind that is not here
(owner_records.record), so no store of the Owner's is written that a copy could bring back. This module writes nothing, reads
no record, and does not import the command."""
from __future__ import annotations

import pathlib
from typing import Any, Callable, Dict, FrozenSet, Optional


def _children():
    from agentic_core.religious_domain import approval_pack as ap
    return ap._release_path


def _customer_import():
    from agentic_core.migration import mandate as m
    return m.release_path


def _wording():
    from agentic_core.religious_domain import consent as c
    return lambda: c._path(c.APPROVAL_STORE)


def _signoff():
    from agentic_core.religious_domain import consent as c
    return lambda: c._path(c.SIGNOFF_STORE)


def _manifest():
    from agentic_core import holds as H
    return H.manifest_path


def _document():
    from agentic_core import holds as H
    return H.document_path


def _clearance():
    from agentic_core.science import instruments as I
    return I.clearance_path


def _held():
    from agentic_core.science.providers import held as hp
    return hp.store_path


def _outside_review():
    from agentic_core.ivva import outside_review as OR
    return OR.store_path


def _own_accounts():
    from agentic_core.auth import owner_accounts as OA
    return OA.store_path


#  kind -> its reader's own function for the path. Each import is written out, so what this module can reach is plain to read
PATHS: Dict[str, Callable[[], Callable[[], Any]]] = {
    "children-release": _children,
    "customer-import-release": _customer_import,
    "qep-optin-wording": _wording,
    "qep-privacy-terms-signoff": _signoff,
    "release-manifest": _manifest,
    "external-document": _document,
    "instrument-clearance": _clearance,
    "science-held-source": _held,
    "outside-review": _outside_review,
    "owner-own-accounts": _own_accounts,
}
SAID = ("the Owner's own records (agentic_core/owner_records.py: written only by the Owner's command, kept by the Owner's "
        "user): never copied and never put back; an older copy would undo a later withdrawal")


def path_of(kind: str) -> pathlib.Path:
    """Where the records of this kind are kept, as their reader says it now. KeyError for a kind that is not here."""
    return pathlib.Path(PATHS[kind]()())


def names() -> FrozenSet[str]:
    """The file name of every store of the Owner's records. It raises when one cannot be told: a caller that copies or
    restores then stops, and never goes on without it."""
    return frozenset(path_of(k).name.casefold() for k in PATHS)


def on_disk(part: Any) -> str:
    """One part of a path as a disk may hold it: a drive, a stream (NAME::$DATA is NAME itself on a Windows disk) and a
    trailing dot or space are dropped; "" for a part that names nothing of its own."""
    p = str(part)
    return (p[2:] if len(p) > 1 and p[1] == ":" and p[0].isalpha() else p).split(":", 1)[0].rstrip(" .")


def as_on_disk(rel: Any) -> str:
    """The path a written name comes to: each part by on_disk, a part that names nothing left out ("NAME/." is NAME), and a
    step up taken. What a restore refuses by name is asked of this, never of the name as written (review 1 of G188)."""
    out: list = []
    for raw in str(rel).replace("\\", "/").split("/"):
        if raw.rstrip(" ") == "..":
            del out[-1:]
        elif on_disk(raw):
            out.append(on_disk(raw))
    return "/".join(out)


def is_one(rel: Any, known: Optional[FrozenSet[str]] = None) -> bool:
    """Whether a path names a store of the Owner's records, wherever it lies, a copy kept beside one (its name with more
    after it, or a temporary file of it), or a file in a folder of that name. Upper and lower case are one, as on a Windows
    disk, and the path is read as the disk will (as_on_disk)."""
    known = names() if known is None else known
    parts = [p.casefold().lstrip(".") for p in as_on_disk(rel).split("/")]
    return any(p == n or p.startswith(n + ".") for p in parts for n in known)
