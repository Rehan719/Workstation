"""IMPORTED PEOPLE (merged round G38, BM-11 W3112; split out for W3113).

The migration's writer of imported people (a display label and a role as stated, never a member, never verified) and
the label's shape the seats' writer shares. It holds no pay run and imports nothing of agentic_core.economy, so
agentic_core/migration/ reaches it without importing api/people.py, the module that composes and releases virtual
pay runs (W3113's static census: no migration module imports the people module or its pay run).
"""
from __future__ import annotations

import re
import time
import unicodedata
from typing import Any, Dict, List, Optional

#  review 1 - a full stop only ends a word ("J. Smith"), so no address or domain ("a.b.example.com") rides in a label
#  review 2 - a letter is a letter of any script (unicodedata's L categories, with the marks that follow one): the
#  ASCII-only pattern refused every name written in Arabic, Cyrillic, Greek, Devanagari or Chinese script, every accented
#  name (José, Zoë, Nguyễn) and O'Neill typed with a curly apostrophe. Digits of every script (Nd), symbols (@, ＠) and
#  invisible characters stay refused.
_LABEL_MAX = 80
_LABEL_JOINERS = (" ", "-", "'", "\u2019")
_ZW_JOINERS = ("\u200c", "\u200d")             # Persian and Indic scripts join or part letters with these


def _is_letter(ch: str) -> bool:
    return unicodedata.category(ch)[0] in ("L", "M")


def _label_ok(label: str) -> bool:
    """A display label: a letter first, then letters (any script, with their marks), spaces, hyphens, apostrophes,
    a zero-width joiner between two letters, and full stops that end a word; at most 80."""
    if not label or len(label) > _LABEL_MAX or unicodedata.category(label[0])[0] != "L":
        return False
    for i, ch in enumerate(label):
        nxt = label[i + 1] if i + 1 < len(label) else ""
        if _is_letter(ch) or ch in _LABEL_JOINERS:
            continue
        if ch in _ZW_JOINERS and _is_letter(label[i - 1]) and nxt and _is_letter(nxt):
            continue
        if ch == "." and _is_letter(label[i - 1]) and not (nxt and _is_letter(nxt)):
            continue
        return False
    return True


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


IMPORTED_FIELDS = ("label", "role_as_stated")
IMPORTED_STORE = ("people", "imported.json")
PAY_WORDS = ("salary", "salaries", "salaried", "pay", "paid", "payroll", "payrate", "payslip", "wage", "wages", "rate",
             "rates", "hourly", "remuneration", "compensation", "bonus", "bonuses", "stipend", "earnings", "overtime",
             "commission", "gross", "net")
PERFORMANCE_WORDS = ("performance", "rating", "ratings", "rated", "appraisal", "appraisals", "score", "scores",
                     "ranking", "rank", "kpi", "grade", "review", "reviews", "productivity")
ROLE_MOST = 80
PAY_REFUSED = ("a pay field is never imported into the people or seat writers ({name}): pay history arrives only as GBP "
               "finance records (BM-12), never as a virtual WST pay run; nothing was written")
PERFORMANCE_REFUSED = "no performance score or inference is imported ({name}); nothing was written"


def _field_words(name: str) -> List[str]:
    w = re.sub(r"([a-z])([A-Z])", r"\1_\2", str(name))
    parts = [x for x in re.split(r"[^a-z0-9]+", w.lower()) if x]
    return parts + [a + b for a, b in zip(parts, parts[1:])]


def migration_field_refusal(values: Any, caller: str = "migration") -> Optional[str]:
    """Why a record the caller migration/ hands the people or seat writers is refused (a pay, performance or credential
    field, at any depth), or None. Another caller is answered None here (its own allow-list holds)."""
    if caller != "migration":
        return None
    from agentic_core.migration.crosswalk import secret_refusal

    def walk(v: Any) -> Optional[str]:
        if isinstance(v, dict):
            for k, x in v.items():
                words = _field_words(str(k))
                if any(w in PAY_WORDS for w in words):
                    return PAY_REFUSED.format(name=str(k)[:40])
                if any(w in PERFORMANCE_WORDS for w in words):
                    return PERFORMANCE_REFUSED.format(name=str(k)[:40])
                why = walk(x)
                if why:
                    return why
        elif isinstance(v, list):
            for x in v:
                why = walk(x)
                if why:
                    return why
        return None
    why = walk(values)
    if why:
        return why
    sec = secret_refusal(values)
    return f"{sec}; nothing was written" if sec else None


def _imported_path():
    from agentic_core.config import data_path
    return data_path(*IMPORTED_STORE)


def import_person(vsb_id: str, ws_id: str, values: Dict[str, Any], *, caller: str, mandate_id: str,
                  source_ref: str) -> Dict[str, Any]:
    """Write one imported person (an upsert by ws_id). Raises ValueError naming the refused field."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    if caller != "migration":
        raise ValueError("this writer is the migration's: a person is added to an entity through its seats")
    why = migration_field_refusal(values, caller)
    if why:
        raise ValueError(why)
    extra = sorted(set(values) - set(IMPORTED_FIELDS))
    if extra:
        raise ValueError(f"Field '{str(extra[0])[:40]}' is not kept: an imported person is a display label and a role "
                         f"as stated; nothing was written")
    label = unicodedata.normalize("NFC", str(values.get("label") or "")).strip()
    if not _label_ok(label):
        raise ValueError("an imported person's label is a display label of letters (no contact detail, date or "
                         "reference number); nothing was written")
    role = " ".join(str(values.get("role_as_stated") or "").split())[:ROLE_MOST]
    path = _imported_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(path):
        data = read_json_strict(path, dict, expect=dict)
        held = (data.get(vsb_id) or {}).get(ws_id)
        rec = {"ws_id": ws_id, "vsb_id": vsb_id, "label": " ".join(label.split()), "role_as_stated": role or None,
               "imported": True, "source_ref": source_ref, "mandate_id": mandate_id,
               "imported_at": (held or {}).get("imported_at") or _now(),
               "member": False, "member_basis": ("an imported person holds no account, so is no member until a person "
                                                 "appoints an account to a seat"),
               "verified": False, "role_basis": "as stated by the source; never verified by the platform"}
        data.setdefault(vsb_id, {})[ws_id] = rec
        atomic_write_json(path, data)
    return rec


def imported_people(vsb_id: str) -> List[Dict[str, Any]]:
    from agentic_core.config import read_json_strict
    held = read_json_strict(_imported_path(), dict, expect=dict).get(vsb_id) or {}
    return [dict(v) for v in held.values() if isinstance(v, dict)]


def tombstone_imported(vsb_id: str, ws_ids: List[str], tomb: Dict[str, Any]) -> int:
    """One data subject's erasure (migration/assimilate.py's row of the one journal): the label and the role replaced by
    the tombstone; the record kept in its place."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    path = _imported_path()
    if not path.exists():
        return 0
    n = 0
    with store_lock(path):
        data = read_json_strict(path, dict, expect=dict)
        for w in ws_ids:
            r = (data.get(vsb_id) or {}).get(w)
            if isinstance(r, dict) and not r.get("erased"):
                r.update({"label": None, "role_as_stated": None, "erased": True, "tombstone": dict(tomb)})
                n += 1
        if n:
            atomic_write_json(path, data)
    return n

