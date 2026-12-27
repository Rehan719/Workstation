"""EXPLANATIONS ON REQUEST (W1905; P6.3 clause 6): a learner asks for an explanation of a passage, and is shown one only
in the exact text a rostered scholar approved.

An explanation is written in English by a lesson's named author for one of the lesson's passages (store.py,
write_explanation) and put to the scholars at once at explanation:<lesson id>.<passage>:v<n>; a new text is a new
version, every decision on every version kept. No model writes one in this round.

A REQUEST (qep_explanation_requests/<learner key>.json, _dir) is the learner's own record: who asked (the file's owner),
the passage (surah:ayah) and when. It is kept only after the learner's opt-in to keeping their religious data (W1729:
409 before it, and after a withdrawal, nothing kept); a review account's request carries the review mark (W1950). The
learner sees "requested" until a scholar approves an explanation of that verse, then the approved text with the
scholar's name and date. An author sees which verses are asked about, as counts, never by whom. The learner's export
carries their requests, and their own delete and the account erasure remove them.
"""
from __future__ import annotations

import json
import secrets
import time
from typing import Any, Dict, List, Optional

from agentic_core.religious_domain.authored_lessons import store as _st

REQUESTS_DIR = "qep_explanation_requests"
MOST_REQUESTS = 100
ID_RE = __import__("re").compile(r"R-[0-9a-f]{12}")
REQUESTED = ("Requested: an explanation of this passage is shown here once a scholar on the roster approves one in "
             "its exact words. Nothing is written by a model.")
ANSWERED = "An explanation of this passage a scholar on the roster approved in its exact words."
NOT_FOUND = "No request of yours has this id."
FULL = (f"You have {MOST_REQUESTS} requests kept: delete your record or wait for answers before asking again. "
        "Nothing was kept.")


def _dir():
    from agentic_core.config import data_path
    d = data_path("qep_explanation_requests")            # REQUESTS_DIR (a literal: the retention walk reads it)
    d.mkdir(parents=True, exist_ok=True)
    return d


def key_for(name: str) -> str:
    """The learner's key for an account's name, as religious_domain/api.py _learner_key derives it with sign-in on."""
    from agentic_core.religious_domain.memorisation_extras import plans as _plans
    return _plans.key_for(name)


def path_for(key: str):
    return _dir() / f"{key}.json"


def _load(key: str) -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    return read_json_strict(path_for(key), {}, expect=dict) or {}


def mine(key: str) -> List[Dict[str, Any]]:
    d = _load(key)
    return [r for r in d.get("requests") or [] if isinstance(r, dict)]


def ask(key: str, user: Dict[str, Any], ref: str) -> Dict[str, Any]:
    """Keep one request (the route has checked the opt-in). A request of the same verse not yet answered is the one
    kept, not a second."""
    from agentic_core.auth import core as _core
    from agentic_core.config import atomic_write_json, store_lock
    verse = _st.verse_of(ref)
    p = path_for(key)
    with store_lock(p):
        d = _load(key)
        reqs = [r for r in d.get("requests") or [] if isinstance(r, dict)]
        same = next((r for r in reqs if r.get("passage") == verse and not answers(verse)), None)
        if same:
            return same
        if len(reqs) >= MOST_REQUESTS:
            raise _st.Refusal(409, FULL)
        doc = _core.review_mark({"owner_id": user["username"], "requests": reqs})
        r = {"id": "R-" + secrets.token_hex(6), "passage": verse,
             "asked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        if doc.get(_core.REVIEW_MARK):
            r[_core.REVIEW_MARK] = doc[_core.REVIEW_MARK]
        doc["requests"] = reqs + [r]
        atomic_write_json(p, doc)
    return r


def answers(verse: str) -> List[Dict[str, Any]]:
    """Every explanation of this verse a learner is shown, from every lesson."""
    out = []
    for rec in _st.every():
        out += _st.shown_explanations(rec, verse)
    return out


def view(r: Dict[str, Any]) -> Dict[str, Any]:
    found = answers(str(r.get("passage")))
    return {"id": r.get("id"), "passage": r.get("passage"), "asked_at": r.get("asked_at"),
            "state": "answered" if found else "requested", "said": ANSWERED if found else REQUESTED,
            "explanations": found}


def one(key: str, rid: str) -> Dict[str, Any]:
    r = next((x for x in mine(key) if x.get("id") == rid), None) if ID_RE.fullmatch(str(rid or "")) else None
    if r is None:
        raise _st.Refusal(404, NOT_FOUND)
    return view(r)


def requested_counts() -> List[Dict[str, Any]]:
    """For an author: the verses learners asked about and how many asked, never who (at most 5000 files read). Review 1
    (2026-12-04): a review account's requests (marked, W1950) are left out, as a review account's records are left out
    of every total (holds.py); they were counted as learners' before."""
    from agentic_core.auth import core as _core
    counts: Dict[str, int] = {}
    for p in sorted(_dir().glob("*.json"))[:5000]:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(d, dict) or d.get(_core.REVIEW_MARK):
            continue
        for v in {r.get("passage") for r in (d.get("requests") or []) if isinstance(r, dict)
                  and not r.get(_core.REVIEW_MARK)}:
            if isinstance(v, str):
                counts[v] = counts.get(v, 0) + 1
    return [{"passage": k, "learners": n} for k, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]


def waiting() -> tuple:
    """G155 (FU-3444) - for a named author, on the one list of what waits on a person: each verse learners asked about
    that no shown explanation answers yet, with how many learners asked and since when (never who), and how many request
    files could not be read. A review account's requests are left out, as in requested_counts."""
    from agentic_core.auth import core as _core
    asked: Dict[str, list] = {}
    unread = 0
    for p in sorted(_dir().glob("*.json"))[:5000]:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            reqs = d.get("requests") or []
            first: Dict[str, str] = {}
            for r in [] if d.get(_core.REVIEW_MARK) else reqs:
                if isinstance(r, dict) and not r.get(_core.REVIEW_MARK) and isinstance(r.get("passage"), str):
                    at = str(r.get("asked_at") or "")
                    first[r["passage"]] = min(first.get(r["passage"], at), at)
        except (OSError, ValueError, AttributeError, TypeError):
            unread += 1
            continue
        for v, at in first.items():
            asked.setdefault(v, []).append(at)
    return [{"passage": v, "learners": len(ats), "since": min(ats)} for v, ats in sorted(asked.items())
            if not answers(v)], unread


def export_of(key: str) -> Optional[List[Dict[str, Any]]]:
    """The learner's own requests, as kept (in their export); None when none is kept."""
    try:
        reqs = mine(key)
    except Exception:                       # noqa: BLE001 - a file not read whole is said, never a 500 of the export
        return [{"unreadable": True, "said": "your requests are kept but could not be read whole"}]
    return reqs or None


def delete_own(key: str) -> List[str]:
    """The learner's own delete: their requests file, removed."""
    from agentic_core.config import store_lock
    p = path_for(key)
    with store_lock(p):
        if p.exists():
            p.unlink()
            return ["explanation requests"]
    return []


def erase_person(name: str) -> int:
    """agentic_core.retention.erase's eraser: the person's requests file (by their learner key) and any file whose
    owner_id is their name. Returns how many files were removed; says nothing of the name."""
    from agentic_core.config import store_lock
    d = _dir()                          # the store's one writer names its place (the retention walk reads _dir)
    n = 0
    p = d / f"{key_for(name)}.json"
    with store_lock(p):
        if p.exists():
            p.unlink()
            n += 1
    for q in sorted(d.glob("*.json")):
        try:
            owner = json.loads(q.read_text(encoding="utf-8")).get("owner_id")
        except (OSError, ValueError, AttributeError):
            continue
        if owner == name:
            with store_lock(q):
                if q.exists():
                    q.unlink()
                    n += 1
    return n
