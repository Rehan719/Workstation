"""AN ADULT'S PRIVATE WRITING, AND THE ONE PRIVATE STORE OF THEIR REFLECTION AND WORSHIP RECORDS (W1912; P6.6 clause 3;
FU-1935, the Owner's ruling of 22 Nov 2026: "an adult's writing is stored only after sign-in, private to them, and
exportable and deletable"; decision 19).

THE STORE: one file per account, data_path(STORE)/<a digest of the account's id>.json, holding that adult's own
records in three parts: WRITING (their private writing, each optionally answering an approved prompt by its id), FITRAH
(their own words on an aspect of the Fitrah aid, fitrah.py) and DEEDS (their deeds log, worship/deeds.py). It is read
and written only under store_lock, read whole (read_json_strict: a file that cannot be read whole is never answered as
empty and never written over) and replaced whole (atomic_write_json).

PRIVATE: every route reads and writes the CALLER's own file only, found by the signed-in account's id; no route takes
another account, so no administrator, teacher or model reads it, and no AI path reads this store. Nothing in it is
counted, scored, ranked, compared, summarised or watched: an answer lists the adult's own entries as they wrote them.
KEPT ONLY AFTER SIGN-IN: with sign-in off there is no account whose writing it would be, so nothing is kept (SIGN_IN);
and only once the learner's religious-data opt-in stands (W1729, religious_domain/api.py _kept_only_after_opt_in).
A review account's file carries the review mark (W1950).
EXPORTABLE: GET /api/v1/qep/reflection/mine/export answers the whole file as the adult's own record.
DELETABLE: one entry by its id, or everything (DELETE /api/v1/qep/reflection/mine: the file removed).
ERASED WITH THE ACCOUNT: the one erasure journal's hook row "reflection_private" (agentic_core/auth/erase_person.py
HOOKS -> erase_hook below) removes the file whole; a restore replays the journal before serving.
"""
from __future__ import annotations

import hashlib
import re
import time
import uuid
from typing import Any, Dict, List

from fastapi import HTTPException

STORE = "reflection_private"
FORMAT = "qep-reflection-private"
PARTS = ("writing", "fitrah", "deeds")
MOST_TEXT = 4_000                    # characters of one piece of private writing
MOST_ENTRIES = 2_000                 # entries of one part of one adult's file
MOST_BYTES = 24_000                  # one request's body
SIGN_IN = ("Your private writing is kept only after sign-in: with sign-in off there is no account whose writing it "
           "would be, so nothing was kept.")
BAD_WRITING = (f"Nothing was kept: private writing is sent as text (1 to {MOST_TEXT} characters of your own words) and, "
               "if it answers a prompt, prompt_id (an approved prompt's id); no other field is taken.")
NO_ENTRY = "No entry of yours has this id."
UNREADABLE = ("Your private records could not be read whole, so nothing was changed; they are kept as they are until "
              "they can be read.")
FULL = f"Nothing was kept: this part of your private records holds {MOST_ENTRIES} entries, its most."
PRIVATE = ("your own private writing: kept only after sign-in, read only by your own account (no administrator, teacher "
           "or model reads it), never scored, counted, compared or summarised; export it or delete it at any time")
EXPORT_SAID = ("your own reflection and worship records as you wrote them: your private writing, your words on the "
               "Fitrah aid's aspects and your deeds log. Nothing in them is a score.")
NO_MODEL_READS = "no model reads or writes your private writing"
DELETED_ALL = "Every private record of yours (writing, the Fitrah aid's words and the deeds log) was deleted."
NOTHING_TO_DELETE = "You had no private records here, so nothing was deleted."
_ID = re.compile(r"^[wfd]-[0-9a-f]{16}\Z")


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def new_id(part: str) -> str:
    return f"{part[0]}-{uuid.uuid4().hex[:16]}"


def is_entry_id(x: Any) -> bool:
    return isinstance(x, str) and bool(_ID.match(x))


def _dir():
    from agentic_core.config import data_path
    d = data_path("reflection_private")              # STORE
    d.mkdir(parents=True, exist_ok=True)
    return d


def _lock():
    """The store's ONE lock (store_lock keeps its lock file for good): one for the folder, never one per adult, so no
    file named after an adult's account outlives their erasure."""
    return _dir() / "store"


def path_for(account_id: str):
    """The adult's own file, named by a digest of the account's id (never the name)."""
    return _dir() / (hashlib.sha256(str(account_id).encode("utf-8")).hexdigest()[:32] + ".json")


def owner(user: Any) -> Dict[str, str]:
    """The signed-in adult whose records these are ({account_id, learner_key}), or the refusal: kept only after sign-in
    (409, SIGN_IN). The Owner's local preview's made-up adult is kept in the preview's own store (W3400)."""
    from agentic_core import preview as _pv3400
    from agentic_core.auth import core as _core
    from agentic_core.religious_domain.immersive.palace import key_for
    u = user if isinstance(user, dict) else None
    signed = u is not None and _core.auth_enabled() and u.get("username") and u.get("user_id")
    if not signed and not (u is not None and _pv3400.is_preview_person(u) and u.get("user_id")):
        raise HTTPException(status_code=409, detail=SIGN_IN)
    return {"account_id": str(u["user_id"]), "learner_key": key_for(str(u.get("username") or u["user_id"]))}


def opted_in(who: Dict[str, str], user: Any, what: str) -> None:
    """W1729 - kept only once the learner's religious-data opt-in stands (409 with the consent's sentence)."""
    from agentic_core.religious_domain import api as _q
    _q._kept_only_after_opt_in(who["learner_key"], user, what)


def _fresh(account_id: str, user: Any = None) -> Dict[str, Any]:
    from agentic_core.auth import core as _core
    doc: Dict[str, Any] = {"format": FORMAT, "account_id": account_id, "made_at": now(),
                           "writing": [], "fitrah": [], "deeds": []}
    kind = _core.review_account_kind(user) if isinstance(user, dict) else None
    if kind:
        doc[_core.REVIEW_MARK] = kind               # W1950 - a review account's records carry its mark
    return doc


def _whole(doc: Any, account_id: str) -> bool:
    return (isinstance(doc, dict) and doc.get("account_id") == account_id
            and all(isinstance(doc.get(p), list) for p in PARTS))


def read_own(account_id: str) -> Dict[str, Any]:
    """The adult's own file (a new one, unsaved, when there is none), or 503 when it cannot be read whole."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    p = path_for(account_id)
    try:
        doc = read_json_strict(p, lambda: _fresh(account_id), expect=dict)
    except StoreUnavailable:
        raise HTTPException(status_code=503, detail=UNREADABLE)
    if not _whole(doc, account_id):
        raise HTTPException(status_code=503, detail=UNREADABLE)
    return doc


def change_own(account_id: str, user: Any, change) -> Any:
    """Read the adult's file whole under its lock, apply change(doc) (which returns what to answer, or raises), and
    replace the file whole."""
    from agentic_core.config import StoreUnavailable, atomic_write_json, read_json_strict, store_lock
    p = path_for(account_id)
    with store_lock(_lock()):
        try:
            doc = read_json_strict(p, lambda: _fresh(account_id, user), expect=dict)
        except StoreUnavailable:
            raise HTTPException(status_code=503, detail=UNREADABLE)
        if not _whole(doc, account_id):
            raise HTTPException(status_code=503, detail=UNREADABLE)
        out = change(doc)
        atomic_write_json(p, doc)
    return out


def add(account_id: str, user: Any, part: str, entry: Dict[str, Any]) -> Dict[str, Any]:
    def _add(doc):
        if len(doc[part]) >= MOST_ENTRIES:
            raise HTTPException(status_code=409, detail=FULL)
        doc[part].append(entry)
        return entry
    return change_own(account_id, user, _add)


def remove(account_id: str, user: Any, part: str, entry_id: str, confirm: Any = None) -> None:
    """Delete one of the adult's own entries by its id; an id that is not theirs is answered as none (404). G58
    (FU-2703): it cannot be undone, so ENTRY_WORDS are typed back, asked only once the entry is known to be theirs."""
    from agentic_core.api._irreversible import ENTRY_WORDS, typed_back
    if not is_entry_id(entry_id):
        raise HTTPException(status_code=404, detail=NO_ENTRY)
    p = path_for(account_id)
    if not p.exists():
        raise HTTPException(status_code=404, detail=NO_ENTRY)

    def _rm(doc):
        kept = [e for e in doc[part] if not (isinstance(e, dict) and e.get("entry_id") == entry_id)]
        if len(kept) == len(doc[part]):
            raise HTTPException(status_code=404, detail=NO_ENTRY)
        typed_back(confirm, ENTRY_WORDS, f"'{ENTRY_WORDS}'")
        doc[part] = kept
    change_own(account_id, user, _rm)


def remove_all(account_id: str) -> int:
    """Every private record of the adult removed (the file whole). Returns 1 when a file was removed, else 0."""
    from agentic_core.config import store_lock
    p = path_for(account_id)
    with store_lock(_lock()):
        if not p.exists():
            return 0
        p.unlink()
    return 1


# ── private writing ─────────────────────────────────────────────────────────────────────────────────────────────────

def read_writing(doc: Any) -> Dict[str, str]:
    """A piece of private writing's body read closed: text, and prompt_id when it answers an approved prompt."""
    from agentic_core.religious_domain.reflection import prompts as _prompts
    if not isinstance(doc, dict) or not set(doc) <= {"text", "prompt_id"} or "text" not in doc:
        raise HTTPException(status_code=422, detail=BAD_WRITING)
    text, pid = doc["text"], doc.get("prompt_id")
    if not isinstance(text, str) or not text.strip() or len(text) > MOST_TEXT:
        raise HTTPException(status_code=422, detail=BAD_WRITING)
    if pid is not None and (not isinstance(pid, str) or pid not in _prompts.approved_ids()):
        raise HTTPException(status_code=422, detail=_prompts.NOT_A_PROMPT)
    return {"text": text, "prompt_id": pid}


def writing_answer(doc: Dict[str, Any]) -> Dict[str, Any]:
    entries = sorted((e for e in doc["writing"] if isinstance(e, dict)), key=lambda e: str(e.get("written_at")),
                     reverse=True)
    return {"writing": entries, "private": PRIVATE, "model": NO_MODEL_READS}


def export_of(doc: Dict[str, Any]) -> Dict[str, Any]:
    return {"format": FORMAT, "exported_at": now(), "said": EXPORT_SAID,
            **{p: [e for e in doc[p] if isinstance(e, dict)] for p in PARTS}}


# ── the one erasure journal's row (agentic_core/auth/erase_person.py HOOKS "reflection_private") ────────────────────

def erase_hook(name: str, acct: Any) -> int:
    """The erased account's private reflection and worship records removed whole (they are theirs alone): its file,
    found by its account id. Returns how many files were removed."""
    uid = (acct or {}).get("user_id") if isinstance(acct, dict) else None
    if not isinstance(uid, str) or not uid:
        return 0
    return remove_all(uid)


def replay_self_delete(name: str, account_id: str, at: str, scope: str = "") -> int:
    """G58 (FU-2859) - the one erasure journal's self-service row "reflection_private": every entry of the account's
    file written at or before AT (the delete's instant) taken out again, and the file removed when none is left. A
    file that cannot be read whole raises (the replay stops and holds). Returns how many entries (or the file) it
    took out."""
    from agentic_core.config import StoreUnavailable, atomic_write_json, read_json_strict, store_lock
    p = path_for(account_id)
    if not p.exists():
        return 0
    with store_lock(_lock()):
        if not p.exists():
            return 0
        doc = read_json_strict(p, None, expect=dict)
        if not _whole(doc, account_id):
            raise StoreUnavailable(str(p), "not this account's whole file")
        n = 0
        for part in PARTS:
            keep = [e for e in doc[part] if not (isinstance(e, dict) and str(e.get("written_at") or "") <= at)]
            n += len(doc[part]) - len(keep)
            doc[part] = keep
        if not any(doc[part] for part in PARTS):
            p.unlink()
            return max(n, 1)
        if n:
            atomic_write_json(p, doc)
    return n


def files_of(account_id: str) -> List[str]:
    """The files the store holds for an account (for the erasure's guard): the one file, or none."""
    p = path_for(account_id)
    return [p.name] if p.exists() else []


def entry(part: str, **fields: Any) -> Dict[str, Any]:
    return {"entry_id": new_id(part), "written_at": now(), **fields}


def own_entries(doc: Dict[str, Any], part: str) -> List[Dict[str, Any]]:
    return [e for e in doc.get(part) or [] if isinstance(e, dict)]
