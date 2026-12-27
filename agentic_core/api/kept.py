"""W1745 and W1758 (merged round M18; P4.2) - WHAT IS KEPT OF A PERSON'S QUESTIONS, SEEN AND DELETED BY THEM.

With sign-in on, every domain tool's call is written with its owner to the interaction log (agentic_core/ai/logger.py:
the whole prompt with the person's words, and the answer) and, for every page but Law, to the recall store
(agentic_core/ai/memory.py: "User: <prompt>", or "User: <prompt> | AI: <answer>"). Here a signed-in person reads their
own rows for one page's tools, whole, with how many recall entries were made from each, and deletes one row and its
entries, or all of them. The owner and the tool are matched exactly (never a part of a name), each store is read whole
first and an unreadable one refuses everything (503, naming the store), and the log's rows go under PRAGMA
secure_delete=ON and then VACUUM (logger.delete_rows), so nothing of them stays in the file's free pages.

The Law page has its own routes (GET/DELETE /api/v1/law/kept, /law/kept/{rowid}: W1745); this router serves the other
five domain pages, one table naming each page's tools (W1758). Both answer through listed() and deleted() below.
Another person's row, and an id that names no row, are answered with the same 404. With sign-in off nothing typed into
a form is kept with its words (W952), so there is nothing to show; with sign-in on and nobody signed in the sign-in
layer answers 401.

Not here: a learner's QEP practice on the Religion page, which is kept under the religious-data opt-in (W1729) and
listed there; a Care review record; the copies My Work keeps; saved projects and deliverables; claims; the ledgers.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException

from agentic_core.auth.core import get_current_user

router = APIRouter(prefix="/api/v1/kept", tags=["kept"])

#  each page and the tools whose calls it makes, by the agent name the gateway logs (each domain router's ai_text calls)
PAGES: Dict[str, Dict[str, Any]] = {
    "law": {"label": "the Law page", "tools": {
        "law_analyst": "the contract analyser", "law_researcher": "the legal research form",
        "law_generator": "the draft form"}},
    "care": {"label": "the Care page", "tools": {
        "care_planner": "the care plan form", "care_handover": "the handover form",
        "care_safeguarding": "the safeguarding form"}},
    "education": {"label": "the Education page", "tools": {
        "education_lesson_plan": "the lesson plan form", "education_assessment": "the assessment form",
        "education_curriculum": "the curriculum form", "education_feedback": "the marking feedback form"}},
    "science": {"label": "the Science page", "tools": {
        "science_hypothesis": "the hypothesis form", "science_experiment": "the experiment design form",
        "science_literature": "the literature review form", "science_synthesiser": "the research synthesis form"}},
    "employment": {"label": "the Employment page", "tools": {
        "employment_cv": "the CV form", "employment_cover_letter": "the cover letter form",
        "employment_application": "the application form", "employment_interview": "the interview preparation form",
        "employment_career_path": "the career path form", "employment_salary": "the salary negotiation form",
        "career_generator": "the Application Studio", "career_job_search": "the job search",
        "career_classifier": "the Application Studio's upload sorter"}},
    "religion": {"label": "the Religion page", "tools": {
        "religion_fiqh": "the fiqh research form", "religion_hadith": "the hadith study form",
        "religion_halal": "the halal pre-assessment form", "religion_interfaith": "the interfaith dialogue form",
        "religion_tafsir": "the study notes form, which has asked no model since 27 December 2026"}},
}
THIS_ROUTER = ("care", "education", "science", "employment", "religion")

OFF_SAID = ("Sign-in is off, so nothing typed into a form on {label} is kept with its words, and there is nothing to "
            "show or delete.")
NOT_FOUND = "No kept question of yours on {label} has that id, so nothing was deleted."
QUESTION_BASIS = ("Each question is kept as the whole prompt the tool sent (its instructions with your words and "
                  "anything you pasted), and each answer as it was given.")
RELIGION_NOTE = ("A learner's Quran practice is not listed here: it is kept under the religious-data opt-in, and is "
                 "seen and withdrawn there. A verse is not repeated here, and an answer is shown here only where a named "
                 "scholar has approved that exact text: what a model composed and the form withheld is withheld here too.")


def not_touched() -> str:
    """What a delete here does not touch, said beside every answer (W1717's sentence for an external provider)."""
    from agentic_core.retention import EXTERNAL_BEYOND_REACH
    return ("This does not touch: the copies My Work keeps of an answer (cleared from My Work), saved projects and "
            "deliverables, claims (which keep a fingerprint of an answer only), and the daily snapshots of the data "
            "disk, kept 14 days (docs/DEPLOYMENT.md, step 5). Whether any of these questions was sent to an external "
            "provider is not recorded in the log. " + EXTERNAL_BEYOND_REACH)


def _page(page: str) -> Dict[str, Any]:
    p = PAGES.get(str(page))
    if p is None:
        raise HTTPException(status_code=404, detail=f"No page '{str(page)[:40]}' keeps questions here.")
    return p


def _owner(user: Optional[dict]) -> Optional[str]:
    """The signed-in person's name, or None with sign-in off. With sign-in on and no person, 401 (the sign-in layer
    answers first; this is the second line)."""
    from agentic_core.auth.core import auth_enabled
    if not auth_enabled():
        return None
    name = str(user.get("username") or "") if isinstance(user, dict) else ""
    if not name:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return name


def _read(owner: str, tools) -> tuple:
    """Both stores read whole for this person and these tools, or 503 naming the store, with nothing deleted."""
    from agentic_core.ai import logger as _log
    from agentic_core.ai.memory import memory as _mem
    from agentic_core.config import StoreUnavailable
    try:
        rows = _log.rows_for(owner, tools)
    except _log.LogUnreadable as exc:
        raise HTTPException(status_code=503, detail=f"{exc}; nothing was listed or deleted") from None
    try:
        entries = _mem.entries_for(owner, tools)
    except StoreUnavailable as exc:
        raise HTTPException(status_code=503, detail=(f"the AI memory store could not be read whole ({exc.problem}); "
                                                     "nothing was listed or deleted")) from None
    return rows, entries


#  W3102 review 1 - WHOSE ROW IT IS, BY THE ACCOUNT ID. The interaction log and the recall store keep a row under its
#  owner's NAME only (owner_id; no account id is kept beside it), and this page read and deleted every row under the
#  caller's name: an account given a name removed before the names' history was kept (W1711), or a name reused later,
#  read the earlier person's Care, Religion and Law questions and answers whole and deleted them. A row is now the
#  caller's only by the migration's rule over its name and the time the log stamped on it (owner_ids.is_mine,
#  STATED_ONLY: a row whose time cannot be read is no one's), never the bare name; an earlier person's rows are
#  neither listed nor deleted (they are kept, answered to no one; the erasure takes them by the name, as before).
#  While the users store or the names' history cannot be read whole: no row is anyone's (fail closed).
def _theirs(rows: list, owner: str, user: Optional[dict]) -> list:
    """The log's rows under OWNER that are the signed-in caller's own (see the words above)."""
    from agentic_core.auth import owner_ids as _oi
    from agentic_core.ai import logger as _log

    def own(back: Dict[str, str]) -> list:
        return [r for r in rows if _oi.is_mine(user, {"owner_id": owner, "created_at": r.get("when"),
                                                      **({_oi.ENTITY_ACCOUNT: back[r["id"]]} if r.get("id") in back
                                                         else {})}, "owner_id", _oi.STATED_ONLY)]
    mine = own({})
    if len(mine) == len(rows):
        return mine
    #  G82 (FU-2925) - a row returned to an account (auth/record_returns.py) is that account's, by its id alone
    try:
        back = _log.returned_ids(owner)
    except _log.LogUnreadable as exc:
        raise HTTPException(status_code=503, detail=f"{exc}; nothing was listed or deleted") from None
    return own(back) if back else mine


#  G82 (FU-2925) - THE KEPT QUESTIONS' ROW OF THE RETURN (auth/record_returns.py RETURNABLE): a question's row of the log
#  that is no one's is bound to the account it is returned to, with the recall entries made from that same question that
#  are no one's too. The question's words are never in the answer: only its tool and its stated time are shown.
def returnable(kept_id: str) -> Optional[Dict[str, Any]]:
    from agentic_core.ai import logger as _log
    from agentic_core.auth import owner_ids as _oi
    try:
        r = _log.row_named(kept_id)
    except _log.LogUnreadable as exc:
        raise HTTPException(status_code=503, detail=f"{exc}; nothing was changed") from None
    if r is None or not any(r["agent"] in p["tools"] for p in PAGES.values()):
        return None
    out = {**r, "created_at": r["when"]}
    uid = out.pop("account_id")
    return {**out, _oi.ENTITY_ACCOUNT: uid} if uid else out


def returned_to(row: Dict[str, Any], uid: str) -> None:
    from agentic_core.ai import logger as _log
    from agentic_core.ai.memory import memory as _mem
    from agentic_core.auth import owner_ids as _oi, record_returns as _rr
    from agentic_core.config import StoreUnavailable
    binding = {_oi.ENTITY_ACCOUNT: uid, _oi.ENTITY_BASIS: _rr.RETURNED, _oi.ENTITY_BOUND_AT: _oi._stamp()}
    st = {"owner": "owner_id"}
    try:        # the recall entries first: read strictly, so a store that cannot be read whole changes neither
        _mem.bind_entries(row["owner_id"], (row["agent"],), row["question"], binding,
                          only_if=lambda e: _rr.no_ones(_entry_view(e), st))
    except StoreUnavailable as exc:
        raise HTTPException(status_code=503, detail=f"the AI memory store could not be read whole ({exc.problem}); "
                                                    "nothing was changed") from None
    if _log.return_row(row["id"], row["owner_id"], uid) != 1:
        raise HTTPException(status_code=409, detail=_rr.NOT_NO_ONES)


#  G58 (FU-2425) - A RECALL ENTRY IS THE CALLER'S BY THE SAME RULE. An entry carries its writer's account id (stamped at
#  add_memory) and the time it was made; one made before that is read by the rule over its owner name and made_at
#  (STATED_ONLY: one that states no time is no one's). The pages count and forget only the caller's own; an earlier
#  holder's entry under the same name, made from the same question, is neither counted nor forgotten (it is kept,
#  answered to no one; the erasure takes it by the name, as before).
def _entry_view(entry: Dict[str, Any]) -> Dict[str, Any]:
    from agentic_core.auth import owner_ids as _oi
    md = entry.get("metadata") if isinstance(entry.get("metadata"), dict) else {}
    view = {"owner_id": md.get("owner_id"), "made_at": md.get("made_at")}
    if _oi.ENTITY_ACCOUNT in md:
        view.update({k: md.get(k) for k in _oi.KEYS})
    return view


def _entry_mine(entry: Dict[str, Any], user: Optional[dict]) -> bool:
    from agentic_core.auth import owner_ids as _oi
    return _oi.is_mine(user, _entry_view(entry), "owner_id", _oi.STATED_ONLY)


def _made_from(entry: Dict[str, Any], prompt: str) -> bool:
    text = str(entry.get("text") or "")
    return text == f"User: {prompt}" or text.startswith(f"User: {prompt} | AI: ")


def listed(page: str, user: Optional[dict]) -> Dict[str, Any]:
    """The person's own rows for the page's tools, whole, oldest first, each with how many recall entries go with it."""
    p = _page(page)
    owner = _owner(user if isinstance(user, dict) else None)
    base = {"page": page, "page_label": p["label"], "not_touched": not_touched(),
            **({"religion_note": RELIGION_NOTE} if page == "religion" else {})}
    if owner is None:
        return {**base, "signed_in": False, "rows": [], "count": 0, "said": OFF_SAID.format(label=p["label"])}
    rows, entries = _read(owner, tuple(p["tools"]))
    mine = _theirs(rows, owner, user)                # W3102 review 1 - by the account id, never the bare name
    entries = [e for e in entries if _entry_mine(e, user)]      # G58 (FU-2425) - the caller's own entries only
    if len(mine) != len(rows):                       # recall entries made from the caller's own rows only
        entries = [e for e in entries if any(_made_from(e, r["question"]) for r in mine)]
    rows = mine
    count = {r["id"]: sum(1 for e in entries if _made_from(e, r["question"])) for r in rows}
    if page == "religion":                           # G184 review 1 - the form's own withholding holds here too
        from agentic_core.api.religion import kept_for_reading
        rows = [{**r, **dict(zip(("question", "answer"), kept_for_reading(r["agent"], r["question"], r["answer"])))}
                for r in rows]
    out = [{**r, "form": p["tools"].get(r["agent"], r["agent"]),
            "recall_entries": count[r["id"]]} for r in rows]
    return {**base, "signed_in": True, "rows": out, "count": len(out), "question_basis": QUESTION_BASIS,
            "recall_entries_total": len(entries),
            "said": (f"{len(out)} of your questions on {p['label']} are kept, with {len(entries)} recall entries made "
                     f"from them. Each can be deleted here, one at a time or all.")}


def deleted(page: str, user: Optional[dict], rowid: Optional[str], confirm: Optional[str] = None) -> Dict[str, Any]:
    """One of the person's own rows and the recall entries made from it (rowid), or all of them (None). G58 (FU-2703):
    neither is undone, so QUESTION_WORDS (one) or QUESTIONS_WORDS (all) are typed back, asked once the caller is known
    to reach the row (another person's row, and an id that names none, are 404 first)."""
    from agentic_core.api._irreversible import QUESTION_WORDS, QUESTIONS_WORDS, typed_back
    from agentic_core.ai import logger as _log
    from agentic_core.ai.memory import memory as _mem
    p = _page(page)
    owner = _owner(user if isinstance(user, dict) else None)
    if owner is None:
        return {"page": page, "signed_in": False, "deleted_rows": 0, "deleted_recall_entries": 0,
                "said": OFF_SAID.format(label=p["label"]), "not_touched": not_touched()}
    tools = tuple(p["tools"])
    every, _entries = _read(owner, tools)
    rows = _theirs(every, owner, user)               # W3102 review 1 - by the account id, never the bare name
    journal = None
    if rowid is not None:
        row = next((r for r in rows if r["id"] == str(rowid)), None)
        if row is None:            # another person's row and an id that names none: the same answer
            raise HTTPException(status_code=404, detail=NOT_FOUND.format(label=p["label"]))
        typed_back(confirm, QUESTION_WORDS, f"'{QUESTION_WORDS}'")
        n_mem = _mem.forget(owner, tools, prompt=row["question"], keep_if=lambda e: not _entry_mine(e, user))
        n_log = _log.delete_rows(owner, tools, rowid=row["id"])
        from agentic_core.auth import one_delete                  # G193 (FU-3552) - by the row's id, no word of it
        journal = one_delete.journal("kept", row["id"], user)
        said = (f"That question and its answer were deleted from the interaction log, with {n_mem} recall entries "
                f"made from it.")
    elif len(rows) == len(every):
        typed_back(confirm, QUESTIONS_WORDS, f"'{QUESTIONS_WORDS}'")
        n_mem = _mem.forget(owner, tools, keep_if=lambda e: not _entry_mine(e, user))      # G58 (FU-2425)
        n_log = _log.delete_rows(owner, tools)
    else:                                            # W3102 review 1 - an earlier person's rows under the name: kept
        typed_back(confirm, QUESTIONS_WORDS, f"'{QUESTIONS_WORDS}'")
        n_mem = sum(_mem.forget(owner, tools, prompt=r["question"], keep_if=lambda e: not _entry_mine(e, user))
                    for r in rows)
        n_log = sum(_log.delete_rows(owner, tools, rowid=r["id"]) for r in rows)
    if rowid is None:
        said = (f"{n_log} of your questions on {p['label']} and their answers were deleted from the interaction log, "
                f"with {n_mem} recall entries made from them.")
        #  G58 (FU-2859) - a delete of everything on the page is journalled: a restore replays it before serving
        from agentic_core.auth import erase_person as _ep2859
        journal = _ep2859.journal_self_deleted("kept", owner, str((user or {}).get("user_id") or ""), page)
    return {"page": page, "signed_in": True, "deleted_rows": n_log, "deleted_recall_entries": n_mem,
            "said": said + " The log's deleted rows were overwritten and the file rebuilt, so nothing of them stays "
                           "in it.", "not_touched": not_touched(), **({"journal": journal} if journal else {})}


def _at_or_before(when, at: str) -> bool:
    """A log row's time (the log's local ISO time) at or before the journal's UTC instant; unreadable: False."""
    import calendar
    import datetime
    import time as _t
    try:
        row = datetime.datetime.fromisoformat(str(when)).timestamp()
        return row <= calendar.timegm(_t.strptime(at, "%Y-%m-%dT%H:%M:%SZ")) + 1
    except (ValueError, TypeError, OverflowError):
        return False


def replay_self_delete(name: str, user_id: str, at: str, scope: str = "") -> int:
    """G58 (FU-2859) - the one erasure journal's self-service row "kept": the account's rows on the page SCOPE that it
    wrote at or before AT (the account-id rule over each row's time), and the recall entries made from them, taken
    out again. Returns how many rows. A store that cannot be read raises (the replay stops and holds)."""
    from agentic_core.ai import logger as _log
    from agentic_core.ai.memory import memory as _mem
    p = PAGES.get(str(scope))
    if p is None:
        return 0
    tools = tuple(p["tools"])
    who = {"username": name, "user_id": user_id}
    rows = [r for r in _log.rows_for(name, tools) if _at_or_before(r.get("when"), at)]
    rows = _theirs(rows, name, who)
    n = 0
    for r in rows:
        _mem.forget(name, tools, prompt=r["question"], keep_if=lambda e: not _entry_mine(e, who))
        n += _log.delete_rows(name, tools, rowid=r["id"])
    return n


def _this_router(page: str) -> str:
    if page not in THIS_ROUTER:      # the Law page's own routes are /api/v1/law/kept
        raise HTTPException(status_code=404, detail=f"No page '{str(page)[:40]}' keeps questions here.")
    return page


@router.get("/{page}")
async def kept_list(page: str, user: dict | None = Depends(get_current_user)):
    """W1758 - the signed-in person's own rows for one domain page's tools."""
    return listed(_this_router(page), user if isinstance(user, dict) else None)


@router.delete("/{page}/{rowid}")
async def kept_forget_one(page: str, rowid: str, user: dict | None = Depends(get_current_user),
                          confirm: Optional[str] = None):
    """W1758 - one of the person's own rows on that page and its recall entries; another's, or none, 404 alike."""
    return deleted(_this_router(page), user if isinstance(user, dict) else None, rowid, confirm)


@router.delete("/{page}")
async def kept_forget_all(page: str, user: dict | None = Depends(get_current_user), confirm: Optional[str] = None):
    """W1758 - all of the person's own rows on that page and their recall entries; the other pages' are kept."""
    return deleted(_this_router(page), user if isinstance(user, dict) else None, None, confirm)
