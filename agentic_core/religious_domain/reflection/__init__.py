"""REFLECTION AND WORSHIP FOR ADULTS (merged round G50: W1912, P6.6 clauses 3-4, with FU-1935's close; W1913, P6.6
clauses 5-6). Shared by religious_domain/reflection/ and religious_domain/worship/.

WHAT IS HERE, and the hold each sits behind (each row of docs/HOLDS_REGISTER.json is found by its `what`; a row at the
id whose `what` is not this one's opens nothing):
- reflection prompts on worship, character, deeds, rights and relationships (prompts.py) and an adult's private writing
  (writing.py): hold PROMPTS_HOLD;
- the Fitrah reflection aid (fitrah.py): hold FITRAH_HOLD (H13), the learner's own words on each aspect of a list a
  named scholar supplied and approved; never a score, a trait stored or a comparison (X7);
- prayer times calculated on the learner's device and the private deeds log (worship/prayer_times.py, worship/deeds.py):
  hold WORSHIP_HOLD;
- duas and ayat by a topic the learner chooses, from a licensed source (worship/duas.py): hold DUAS_HOLD;
- rights and relationships guidance as scholar-approved texts (worship/guidance.py): hold GUIDANCE_HOLD.

THE RULES EVERY PART KEEPS:
- NO MACHINE WRITES RELIGIOUS TEXT. No model is asked on any of these paths (test_g50's census: no module here imports
  a model path). A prompt, an aspect of the Fitrah aid, a guidance text and a topic's list of ayat are FIXED RECORDS a
  person enters from a named source, each shown only in the exact words a scholar on the roster approved at its version
  (agentic_core/api/scholar_review.published_body, the versioned key <kind>:<id>:v<n>); none is entered in this tree,
  so each list is empty and says so; while the roster is empty every one is withheld and says so (H09). A review
  account (H09 open) sees the drafts in a reviewer view, marked DRAFT_BAND. Qur'an Arabic is only the licensed
  dataset's bytes, quoted by reference through W1956's renderer (fails closed while no dataset is pinned, FU-2164);
  duas come only from a licensed source's register row (none: fails closed).
- AN ADULT'S OWN RECORDS ARE THEIRS ALONE (writing, the Fitrah aid's words, the deeds log): kept only after sign-in
  (FU-1935: the Owner's ruling of 22 Nov 2026) and once the learner's religious-data opt-in stands (W1729), in one
  private file per account (writing.py), read and changed only by that account's own requests: no route names another
  account, so no administrator, teacher or model reads them; exportable whole and deletable (one entry, or everything),
  and erased with the account through the one erasure journal's hook row (agentic_core/auth/erase_person.py HOOKS,
  "reflection_private"). Nothing in them is counted, scored, ranked, compared or watched.
- ADULTS ONLY: a child's account is refused (403, CHILD_NEVER) on every route; P6.6 names no child's form.
- NOTHING LEAVES THE MACHINE, and no location is read: prayer times are calculated on the learner's device from a named
  method and a place the learner types (lib/prayerTimes.ts); the server never receives the place.
- HELD: built, held from the public until the Owner's dated release under B1's per-hold rule; nothing here releases or
  opens a hold.
"""
from __future__ import annotations

import json
from typing import Any, Dict, Iterable, List, Optional, Tuple

from fastapi import HTTPException, Request

#  each hold's id is the register's next free id when the round was integrated; its row is found by its `what`
PROMPTS_HOLD = "H51"
PROMPTS_WHAT = "reflection prompts and an adult's private writing"
FITRAH_HOLD = "H13"
FITRAH_WHAT = "the Fitrah reflection aid"
WORSHIP_HOLD = "H52"
WORSHIP_WHAT = "prayer times calculated on the device and the private deeds log"
DUAS_HOLD = "H53"
DUAS_WHAT = "duas and ayat by a topic the learner chooses, from a licensed source"
GUIDANCE_HOLD = "H54"
GUIDANCE_WHAT = "rights and relationships guidance as scholar-approved texts"
HOLDS = {PROMPTS_HOLD: PROMPTS_WHAT, FITRAH_HOLD: FITRAH_WHAT, WORSHIP_HOLD: WORSHIP_WHAT, DUAS_HOLD: DUAS_WHAT,
         GUIDANCE_HOLD: GUIDANCE_WHAT}

CHILD_NEVER = ("This is a child's account: reflection, private writing, the Fitrah aid and the worship tools are for "
               "adult learners only. Nothing was read or kept.")
HELD = ("Held: {what} is built and held from the public until the Owner releases it. It is open only to the accounts "
        "the Owner's review allows, and this account is not one of them. Nothing was read or kept.")
DRAFT_BAND = "draft, not approved by a scholar"
NO_MODEL = "no model is asked: nothing here is composed, summarised, paraphrased, scored or ranked"


# ── the holds ───────────────────────────────────────────────────────────────────────────────────────────────────────

def child(u: Any) -> bool:
    from agentic_core.religious_domain import study_companion as _sc
    return _sc._child(u)


def _signed_adult(user: Any) -> Optional[dict]:
    from agentic_core.auth import core as _core
    u = user if isinstance(user, dict) else None
    if u is None or not _core.auth_enabled() or not u.get("username") or not u.get("user_id") or child(u):
        return None
    return u


def _sign_in_off(user: Any) -> bool:
    """W2702 - sign-in off (no account): holds.is_open decides (never on a production deployment)."""
    from agentic_core import preview as _pv3400
    from agentic_core.auth import core as _core
    if _pv3400.is_preview_person(user) and not child(user):
        return not _core.auth_enabled()
    return not isinstance(user, dict) and not _core.auth_enabled()


def opens(hold_id: str, user: Any) -> bool:
    """Whether this part opens for this account: the register's row at hold_id being this round's (its `what`), and the
    Owner's dated release of it or holds.is_open for the account. Never a child's. Fails closed on any register
    problem."""
    from agentic_core import holds as _holds
    if child(user if isinstance(user, dict) else None):
        return False
    u = _signed_adult(user)
    if u is None and not _sign_in_off(user):
        return False
    try:
        if _holds.row(hold_id).get("what") != HOLDS[hold_id]:
            return False
        if _holds.released(hold_id):
            return True
        if hold_id == "H51":
            return bool(_holds.is_open("H51", u))       # reflection prompts and private writing
        if hold_id == "H13":
            return bool(_holds.is_open("H13", u))       # the Fitrah reflection aid
        if hold_id == "H52":
            return bool(_holds.is_open("H52", u))       # prayer times and the deeds log
        if hold_id == "H53":
            return bool(_holds.is_open("H53", u))       # duas and ayat by topic
        if hold_id == "H54":
            return bool(_holds.is_open("H54", u))       # rights and relationships guidance
        return False
    except Exception:                       # noqa: BLE001 - a register not read whole, or no row: nothing opens
        return False


def learner(user: Any, hold_id: str) -> Optional[dict]:
    """The account the hold opens for (None with sign-in off), or the refusal: a child's account 403 (an age rule, not a
    hold), any other account the hold does not open for 423 with the hold's sentence."""
    who = user if isinstance(user, dict) else None
    if child(who):
        raise HTTPException(status_code=403, detail=CHILD_NEVER)
    if not opens(hold_id, who):
        raise HTTPException(status_code=423, detail=HELD.format(what=HOLDS[hold_id][0].upper() + HOLDS[hold_id][1:]))
    return who


def delivered(hold_id: str) -> str:
    from agentic_core import holds as _holds
    return _holds.delivered_line(hold_id)


def review_view(user: Any) -> bool:
    """Whether the drafts are shown in a reviewer view (H09: learner-facing prompts, duas and texts while no scholar is
    rostered), as the method tips decide it (W1908)."""
    from agentic_core import holds as _holds
    who = user if isinstance(user, dict) else None
    if child(who):
        return False
    try:
        return bool(_holds.is_open("H09", who))
    except Exception:                       # noqa: BLE001 - no reviewer view when the register is not read whole
        return False


# ── fixed records shown only as a scholar on the roster approved them ──────────────────────────────────────────────

def review_key(kind: str, rec: Dict[str, Any]) -> str:
    return f"{kind}:{rec.get('id')}:v{rec.get('version')}"


def approved(records: Iterable[Dict[str, Any]], kind: str, body_of, review: bool,
             named_scholar: bool = False) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], str]:
    """(shown, drafts, why) for a list of fixed records: each shown ONLY when the review gate returns its exact body at
    its versioned key (and, where named_scholar, the record names the scholar who supplied it); every other record is
    withheld, and a reviewer view sees it marked DRAFT_BAND with why. `why` is the gate's reason for the first record
    withheld (the roster being empty, most of all), or "" when none was."""
    from agentic_core.api import scholar_review as _sr
    shown: List[Dict[str, Any]] = []
    drafts: List[Dict[str, Any]] = []
    first_why = ""
    for rec in records:
        body = body_of(rec)
        key = review_key(kind, rec)
        if named_scholar and not str(rec.get("scholar") or "").strip():
            got, state, why = None, "withheld", "the record names no scholar who supplied it"
        else:
            got, state, why = _sr.published_body(key, body)
        if state == _sr.APPROVED and got == body:
            shown.append({**rec, "review_key": key, "approved": why})
            continue
        first_why = first_why or why
        if review:
            drafts.append({**rec, "review_key": key, "band": DRAFT_BAND, "withheld_because": why})
    return shown, drafts, first_why


def roster_said() -> Optional[str]:
    """The review gate's own sentence while no scholar is on the roster (H09), else None."""
    from agentic_core.api import scholar_review as _sr
    if _sr.roster_is_empty():
        got, _state, why = _sr.published_body("reflection:none:v0", "")
        return why
    return None


# ── a closed JSON body, read bounded ────────────────────────────────────────────────────────────────────────────────

async def body(request: Request, most: int, said: str) -> Any:
    """The JSON body read in chunks and refused past its bound before it is parsed; never said back."""
    raw = b""
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > most:
            raise HTTPException(status_code=413, detail=said)
    try:
        return json.loads(raw.decode("utf-8"), parse_constant=lambda c: None) if raw.strip() else None
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise HTTPException(status_code=422, detail=said)
