"""THE CHILDREN'S TOOLS - built, and held behind one gate (P5.21 clauses 3 and 4; W943).

OWNER RULINGS 2026-10-12 and 2026-10-14: the children's Education and Quran tools are built and HELD. Nothing
reaches a child until sign-in is on AND a scholar on the roster has approved the CURRENT approval pack
(agentic_core/religious_domain/approval_pack.py). Every children's tool route is on this router, under the one
prefix approval_pack.CHILDREN_PREFIX, and the router itself asks the gate before any handler runs: a route added
here cannot skip it. A held tool answers 423 with the gate's own sentence, which says why it is held.

Each tool is described in approval_pack.CHILDREN_TOOLS in the change that builds it, with the routes it serves.
The census in test_w943 lists the routes mounted under the prefix and fails on one the pack does not describe,
on a described one that is not mounted, and on one that does not answer HELD with the gate's sentence while
sign-in is off.

TOOL 1 - MEMORISATION PRACTICE, RUN BY A PARENT OR TEACHER. The adult chooses a verse. The child sees its first
word, fetched from the named edition, and says the rest from memory to the adult; the adult may show the next
word, or the whole verse. It is the adult tool's arithmetic over the FETCHED text (memorization/practice.py):
nothing is composed, nothing listens, nothing is marked, and nothing is recorded. The wording on the screen is
served from the tool's entry in the pack, so the screen says what the scholar approved and nothing else.
"""
from __future__ import annotations

import datetime as _dt
import hashlib as _hashlib
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from agentic_core.auth.core import get_current_user
from agentic_core.config import StoreUnavailable, atomic_write_json, data_path, read_json_strict, store_lock
from agentic_core.religious_domain import api as _qep
from agentic_core.religious_domain import approval_pack as _ap
from agentic_core.religious_domain.memorization import practice as _practice


def _held(user: dict | None = Depends(get_current_user)) -> None:
    """THE GATE, asked before every handler on this router. Held: 423, with the gate's own sentence. W1950 - the
    signed-in person is passed (app_mvp already requires one for this router; with sign-in off it is None), so the gate
    opens for the Owner's review accounts (H01) and for no one else."""
    gate = _ap.children_tools_open(user) if isinstance(user, dict) else _ap.children_tools_open()
    if not gate["open"]:
        raise HTTPException(status_code=423, detail=gate["basis"])


from agentic_core.religious_domain.roles import RoledRoute as _RoledRoute   # W1772 (M14, FU-1927) - each answer's role
router = APIRouter(prefix=_ap.CHILDREN_PREFIX, tags=["qep-children"], dependencies=[Depends(_held)],
                   route_class=_RoledRoute)

MEMORISATION = "memorisation-practice"
_EDITION = "quran-uthmani"           # the edition the adult practice routes fetch, named on every answer


def _said(tool: dict) -> dict:
    """W1813 - what each tool's screen draws beside its wording: who runs it, its steps and where any Arabic comes
    from, from the tool's own entry in the pack, never a second copy."""
    return {"run_by": tool["run_by"], "steps": list(tool["steps"]), "arabic_from": _ap.arabic_from(tool)}


def _screen(tool_id: str) -> dict:
    """What the adult's screen shows beside the verse: the tool's own entry in the pack, never a second copy."""
    tool = next(t for t in _ap.CHILDREN_TOOLS if t["id"] == tool_id)
    return {"tool": tool["id"], "name": tool["name"], "wording": list(tool["wording"]), **_said(tool)}


_NOTHING_KEPT = ("nothing about the child, the verse or how the practice went is recorded; the child is not "
                 "signed in and is not named")


@router.get("/memorisation/{surah_number}/{ayah_number}")
async def children_memorisation(surah_number: int, ayah_number: int, shown_words: int = 1, reveal: bool = False):
    """The verse's first word(s), as fetched from the named edition; the whole verse only when the adult asks."""
    fetched = await _qep._practice_text(surah_number, ayah_number)
    out = {"ref": f"{surah_number}:{ayah_number}", **_practice.hidden_view(fetched, shown_words),
           "revealed": bool(reveal), **_qep._corpus_provenance(_EDITION), "screen": _screen(MEMORISATION),
           "judged": False, "judged_basis": "nothing the child says is received, listened to or assessed",
           "kept": False, "kept_basis": _NOTHING_KEPT}
    if reveal:
        out["text"] = fetched
    return out


@router.get("/memorisation/{surah_number}/{ayah_number}/next")
async def children_memorisation_next(surah_number: int, ayah_number: int, after_words: int = 0):
    """The one word after the first `after_words` words, for when the child pauses and the adult shows it."""
    fetched = await _qep._practice_text(surah_number, ayah_number)
    return {"ref": f"{surah_number}:{ayah_number}", **_practice.next_word(fetched, after_words),
            **_qep._corpus_provenance(_EDITION), "screen": _screen(MEMORISATION),
            "judged": False, "judged_basis": "a position in the verse as fetched; nothing was listened to",
            "kept": False, "kept_basis": _NOTHING_KEPT}


# ── TOOL 2 - A CHALLENGE AGAINST THE CHILD'S OWN PAST (W944) ─────────────────────────────────────────────────────
#  R4: a challenge is only against the child's own past - no ranking, no award, no streak. R6: the adult runs it; the
#  child does not sign in and is never named: a child is one of the signed-in adult's numbered children, 1 to 9. R7:
#  what is kept is which portions were practised and on which day, for the adult running the tool. The weekly counts
#  are worked out from those days on every read, and never kept as a measure of the child.
CHALLENGE = "own-past-challenge"
_CHILDREN = range(1, 10)
_EARLIER_WEEKS = 8


def _today() -> _dt.date:
    return _dt.datetime.now(_dt.timezone.utc).date()


def _adult(user) -> str:
    """The signed-in parent or teacher whose record this is. No children's tool is run without one."""
    if not (isinstance(user, dict) and user.get("username")):
        raise HTTPException(status_code=401, detail="A children's tool is run by a signed-in parent or teacher.")
    return str(user["username"])


def _child(child: int) -> str:
    if child not in _CHILDREN:
        raise HTTPException(status_code=422, detail=("A child is one of your numbered children, 1 to 9. A child is "
                                                     "never named here."))
    return str(child)


def _record_path(adult: str):
    #  the file is named by a digest of the adult's account, so no name of anyone is in a path
    return data_path("children_practice", _hashlib.sha256(adult.encode("utf-8")).hexdigest()[:32] + ".json")


def _load(path) -> dict:
    """The record whole, or StoreUnavailable. G193 (FU-3782) - a record whose parts are not in their shape is not whole either, so
    every reader refuses the same file."""
    rec = read_json_strict(path, {"children": {}}, expect=dict)
    parts = [rec.get(k) or {} for k in ("children", "feedback", "ids", "circle")]
    if not all(isinstance(x, dict) for x in parts) or not all(isinstance(v or [], list) for x in parts[:2] for v in x.values()):
        raise StoreUnavailable(path, "a part of it is not in the shape of its store")
    return rec


def unread(adult: str) -> bool:
    """G193 (FU-3782) - whether the record kept under this account's name cannot be read whole now (none is no trouble)."""
    try:
        _load(_record_path(adult))
        return False
    except Exception:                                   # noqa: BLE001 - whatever stopped the read, it was not read
        return True


def _keep(path, rec: dict) -> None:
    """G81 (FU-2926) - every write of a children's record: a record begun now says when it began (began_at), so the
    replay of the adult's own delete after a restore never takes a record begun after that delete."""
    if not path.exists():
        rec["began_at"] = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    atomic_write_json(path, rec)


def _name_part(rec: dict, part: str, slot: str) -> None:
    """G193 (FU-3640) - one numbered child's practice, or your feedback for them, is given a random id when its first line is kept, so
    its removal can be journalled by that id and a restored copy of it is taken out again. One begun before the ids has none."""
    if not (rec.get(part) or {}).get(slot):
        rec.setdefault("ids", {})[f"{part}:{slot}"] = _ci._new_id("cp")


def _journalled(thing, user) -> dict:
    from agentic_core.auth import one_delete
    return {"journal": one_delete.journal("child_part", thing, user)} if thing else {}


class PractisedRequest(BaseModel):
    model_config = {"extra": "forbid"}
    surah_number: int
    from_ayah: int
    to_ayah: int


def _view(slot: str, children: dict) -> dict:
    """This week's count of portions practised, beside the child's own earlier weeks, and the screen's sentences:
    the pack's own templates with these counts in them."""
    days = children.get(slot) or []
    today = _today()
    monday = today - _dt.timedelta(days=today.weekday())
    per_week: dict = {}
    for e in days:
        d = _dt.date.fromisoformat(e["on"])
        start = d - _dt.timedelta(days=d.weekday())
        per_week[start] = per_week.get(start, 0) + 1
    this_week = per_week.get(monday, 0)
    earlier = [{"week_starting": (monday - _dt.timedelta(weeks=i)).isoformat(),
                "portions": per_week.get(monday - _dt.timedelta(weeks=i), 0)} for i in range(1, _EARLIER_WEEKS + 1)]
    tool = next(t for t in _ap.CHILDREN_TOOLS if t["id"] == CHALLENGE)
    counts = {"this_week": this_week, "last_week": earlier[0]["portions"]}
    return {"child": int(slot), "this_week": this_week, "earlier_weeks": earlier,
            "screen": {"tool": tool["id"], "name": tool["name"], "wording": list(tool["wording"]),
                       "sentences": [w.format(**counts) for w in tool["wording"]], **_said(tool)},
            "practised": days,
            "compared_with": "this child's own earlier weeks, and nobody else",
            "kept_basis": ("which portion was practised and on which day, for you and this numbered child only; the "
                           "weekly counts are worked out from those days when read, and are not kept"),
            "judged": False, "judged_basis": "the adult says a portion was practised; nothing here assesses it"}


CHILD_NOT_KEPT = ("Nothing was kept: noting practice is for a parent or teacher on their own account, after their "
                  "opt-in; a child's opt-in is given with its guardian's consent, and child mode does not offer one.")


@router.post("/challenge/{child}/practised")
async def children_challenge_practised(child: int, req: PractisedRequest,
                                       user: dict | None = Depends(get_current_user)):
    """The adult notes that the child practised a portion today: a surah, its first verse and its last."""
    adult, slot = _adult(user), _child(child)
    _qep._check_ref(req.surah_number, req.from_ayah)
    _qep._check_ref(req.surah_number, req.to_ayah)
    if req.to_ayah < req.from_ayah:
        raise HTTPException(status_code=422, detail="A portion runs from its first verse to its last; the last is "
                                                    "before the first here.")
    #  W1729 (merged round M14, FU-1930; review 1, 2026-11-29) - which portion a child memorised, and on which day, is
    #  religious data kept under the signed-in account, so it waits for that account's opt-in like every other keeping
    #  route of the Quran platform. A child account never keeps here: a child's opt-in is given with its guardian's
    #  consent, and child mode offers it no opt-in route.
    from agentic_core.auth import core as _ac1729
    if isinstance(user, dict) and _ac1729.is_child_account(user):
        raise HTTPException(status_code=409, detail=CHILD_NOT_KEPT)
    _qep._kept_only_after_opt_in(_qep._learner_key(adult, user), user, "the portions you note for this child")
    path = _record_path(adult)
    path.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(path):
        rec = _load(path)
        _name_part(rec, "children", slot)
        rec.setdefault("children", {}).setdefault(slot, []).append(
            {"surah": req.surah_number, "from_ayah": req.from_ayah, "to_ayah": req.to_ayah, "on": _today().isoformat()})
        _keep(path, rec)
    return _view(slot, rec["children"])


@router.get("/challenge/{child}")
async def children_challenge(child: int, user: dict | None = Depends(get_current_user)):
    """The challenge: this week beside the child's own earlier weeks."""
    adult, slot = _adult(user), _child(child)
    return _view(slot, _load(_record_path(adult)).get("children") or {})


@router.delete("/challenge/{child}")
async def children_challenge_remove(child: int, user: dict | None = Depends(get_current_user)):
    """The adult removes this child's record. Nothing of it is kept afterwards."""
    adult, slot = _adult(user), _child(child)
    path = _record_path(adult)
    removed, thing = 0, None
    if path.exists():
        with store_lock(path):
            rec = _load(path)
            thing = (rec.get("ids") or {}).pop(f"children:{slot}", None)
            removed = len((rec.get("children") or {}).pop(slot, None) or [])
            _keep(path, rec)
    return {"child": int(slot), "removed": removed,
            "basis": (f"removed the {removed} portion(s) noted for this child; nothing of them is kept" if removed else
                      "there was nothing noted for this child to remove"), **_journalled(thing, user)}


# ── TOOL 3 - TEACHING AIDS FOR A TEACHER (W945) ──────────────────────────────────────────────────────────────────
#  A sheet of one portion for a lesson: each verse as fetched from the named edition, or, for recall practice, only
#  each verse's first word. R1: every verse is fetched, never written, with the edition named; a verse that cannot be
#  fetched is named as missing and nothing is put in its place. Nothing about the teacher's class or any child is
#  recorded.
TEACHING = "teaching-aids"
_SHEET_MOST_VERSES = 40


@router.get("/teaching/sheet/{surah_number}")
async def children_teaching_sheet(surah_number: int, from_ayah: int, to_ayah: int, first_words: bool = False,
                                  user: dict | None = Depends(get_current_user)):
    """A teacher's sheet of verses from_ayah..to_ayah of one surah, whole or first words only."""
    _adult(user)
    _qep._check_ref(surah_number, from_ayah)
    _qep._check_ref(surah_number, to_ayah)
    if to_ayah < from_ayah:
        raise HTTPException(status_code=422, detail="A portion runs from its first verse to its last; the last is "
                                                    "before the first here.")
    if to_ayah - from_ayah + 1 > _SHEET_MOST_VERSES:
        raise HTTPException(status_code=422, detail=(f"A sheet holds at most {_SHEET_MOST_VERSES} verses, each "
                                                     "fetched from the named edition; choose a shorter portion."))
    if _qep._from_file(_EDITION) and _qep._pinned.held():               # G184 - a sheet of a text not shown is no sheet
        raise _qep._not_here(_qep.TextNotHere(_qep._pinned.HELD))
    verses, missing = [], []
    for ayah in range(from_ayah, to_ayah + 1):
        fetched = await _qep.fetch_ayah_arabic(surah_number, ayah)
        ref = f"{surah_number}:{ayah}"
        if not fetched:
            missing.append(ref)
        elif first_words:
            view = _practice.hidden_view(fetched, 1)
            verses.append({"ref": ref, "shown": view["shown"], "hidden_words": view["hidden_words"]})
        else:
            verses.append({"ref": ref, "text": fetched})
    tool = next(t for t in _ap.CHILDREN_TOOLS if t["id"] == TEACHING)
    fill = {"surah": surah_number, "from_ayah": from_ayah, "to_ayah": to_ayah}
    return {"surah": surah_number, "from_ayah": from_ayah, "to_ayah": to_ayah, "first_words": bool(first_words),
            "verses": verses, "missing": missing, "complete": not missing, **_qep._corpus_provenance(_EDITION),
            "screen": {"tool": tool["id"], "name": tool["name"], "wording": list(tool["wording"]),
                       "sentences": [w.format(**fill) for w in tool["wording"]], **_said(tool)},
            "kept": False, "kept_basis": "nothing about the teacher's class or any child is recorded"}


# ── TOOL 4 - PRIVATE WRITTEN REFLECTION ON SCHOLAR-APPROVED PROMPTS (W946) ───────────────────────────────────────
#  A prompt is shown only when a scholar on the roster approved its exact text in the review store (R5); a scholar
#  retired since keeps the decisions they recorded (W796). A person
#  proposes each prompt (POST /api/v1/scholar-review/reflection-prompts); this platform composes none. What the child
#  writes stays on the device: no route takes a reflection, so none is received, read, judged or kept, and nothing
#  gives a verdict on anyone's spiritual state.
REFLECTION = "private-reflection"


@router.get("/reflection/prompts")
async def children_reflection_prompts(user: dict | None = Depends(get_current_user)):
    """The reflection prompts a scholar has approved, each in its exact approved text, with who approved it."""
    _adult(user)
    from agentic_core.api import scholar_review as _sr
    recs = _sr._load(_sr._review_path())
    approved = sorted((r for k, r in recs.items() if str(k).startswith(_sr.REFLECTION_PREFIX)
                       and r.get("state") == _sr.APPROVED and r.get("reviewer_id")
                       and r.get("seen_hash") == r.get("body_hash")      # G81 (FU-2154): the approval saw this text
                       and r.get("body_hash") == _sr.body_hash(r.get("body") or "")),
                      key=lambda r: str(r.get("reviewed_at") or ""))
    tool = next(t for t in _ap.CHILDREN_TOOLS if t["id"] == REFLECTION)
    waiting = sum(1 for k, r in recs.items() if str(k).startswith(_sr.REFLECTION_PREFIX)
                  and r.get("state") != _sr.APPROVED)
    return {"prompts": [{"content_key": r["content_key"], "text": r["body"], "approved_by": r["reviewer_id"],
                         "approved_at": r["reviewed_at"]} for r in approved],
            "not_shown": waiting,
            "not_shown_basis": "prompts no scholar has approved are not shown, and nothing is put in their place",
            "screen": {"tool": tool["id"], "name": tool["name"], "wording": list(tool["wording"]), **_said(tool)},
            "received": False,
            "received_basis": ("what the child writes stays on this device: no route here takes a reflection, so "
                               "none is sent, read, judged or kept")}


# ── TOOL 5 - CHECK-INS THE CHILD ANSWERS (W947) ──────────────────────────────────────────────────────────────────
#  The questions and their answers are the tool's entry in the pack, approved word for word with it. The child answers
#  on the screen or skips: no route here takes an answer, so nothing the child chooses is sent or kept, and nothing is
#  worked out about the child from anything.
CHECK_IN = "self-check-in"


@router.get("/check-in/questions")
async def children_check_in_questions(user: dict | None = Depends(get_current_user)):
    """The check-in's questions, each with the answers to choose from, from the tool's entry in the pack."""
    _adult(user)
    tool = next(t for t in _ap.CHILDREN_TOOLS if t["id"] == CHECK_IN)
    return {"questions": [{"id": q["id"], "question": q["question"], "answers": list(q["answers"])}
                          for q in tool["questions"]],
            "screen": {"tool": tool["id"], "name": tool["name"], "wording": list(tool["wording"]), **_said(tool)},
            "received": False,
            "received_basis": ("the child's answers stay on the screen: no route here takes one, so none is sent or "
                               "kept"),
            "inferred": False,
            "inferred_basis": "nothing about the child is worked out from anything; only what the child chooses is shown"}



# ── M36 (W1814 and W1815, merged round 1814) - EACH HELD TWICE: THE GATE ABOVE, AND ITS OWN ROW OF THE HOLDS REGISTER ─
#  The router's gate (_held) asks the pack's gate first, so nothing below runs while it is closed. Where the gate is
#  open only for one of the Owner's review accounts (approval_pack.children_tools_open's review_account), the tool's own
#  row must open too: H02 the tajwid companion, H03 the circle's shared total (docs/HOLDS_REGISTER.json). Once the gate
#  opens to the public (the scholar's approval of the current pack and the Owner's dated release), the gate decides.
import unicodedata as _ud1814                                    # noqa: E402

from agentic_core import holds as _holds                          # noqa: E402
from agentic_core.religious_domain import circle as _ci          # noqa: E402 - W1777's circle: its record's shape, its rules

_HELD_1814 = ("HELD: {what} is built and held from the public; it opens for the Owner's review accounts, and this "
              "account does not open it.")


def _gate(user) -> dict:
    return _ap.children_tools_open(user) if isinstance(user, dict) else _ap.children_tools_open()


def _own_hold(user, hold_id: str, what: str, row_opens) -> None:
    """W1814/W1815 - a children's tool's own row asked beside the gate: for a review account, the row opens for it
    (is_open); W2808 review 2 - for the public (the gate open by the pack's approval and the Owner's children-release
    record, which names H01), the Owner's current release manifest names THIS row with its documents current
    (holds.manifest_allows): each children's hold is named in the manifest on its own, H01 naming none of the others.
    An additional refusal only: nothing opens here that the gate holds."""
    g = _gate(user)
    if g.get("review_account"):
        if not row_opens():
            raise HTTPException(status_code=423, detail=_HELD_1814.format(what=what))
    elif g.get("open") and not _holds.manifest_allows(hold_id):
        raise HTTPException(status_code=423, detail=_ap.MANIFEST_HELD_FOR.format(what=what, hold=hold_id))


def _companion_held(user: dict | None = Depends(get_current_user)) -> None:
    """W1814 - hold H02 asked beside the gate (W2808 review 2: and the manifest naming H02, for the public)."""
    _own_hold(user, "H02", "the tajwid companion", lambda: _holds.is_open("H02", user))


def _circle_held(user: dict | None = Depends(get_current_user)) -> None:
    """W1815 - hold H03 asked beside the gate (W2808 review 2: and the manifest naming H03, for the public)."""
    _own_hold(user, "H03", "the circle's shared total", lambda: _holds.is_open("H03", user))


def _no_arabic(text: str, said: str) -> None:
    """Arabic script is refused, as typed and after NFKC folding (W1777's review 2): a verse is fetched, never typed."""
    if text and (_ci._ARABIC.search(text) or _ci._ARABIC.search(_ud1814.normalize("NFKC", text))):
        raise HTTPException(status_code=422, detail=said)


def _may_keep(user, adult: str, what: str) -> None:
    """What the M36 tools keep is kept for the signed-in adult only: never for a child's account, never in an AI
    tester's or a tester's words (W1777's rule), and only after the adult's religious-data opt-in (W1729)."""
    from agentic_core.auth import core as _ac1814
    if isinstance(user, dict) and _ac1814.is_child_account(user):
        raise HTTPException(status_code=409, detail=CHILD_NOT_KEPT)
    why = _ci._a_tester(user) if isinstance(user, dict) else None
    if why:
        raise HTTPException(status_code=403, detail=why)
    _qep._kept_only_after_opt_in(_qep._learner_key(adult, user), user, what)


def _tool(tool_id: str) -> dict:
    return next(t for t in _ap.CHILDREN_TOOLS if t["id"] == tool_id)


# ── TOOL 6 - A CIRCLE'S SHARED TOTAL FOR NUMBERED CHILDREN (W1815, merged round M36) ─────────────────────────────
#  R4: a circle sees only its shared total. A signed-in teacher keeps one children's circle in W1777's circle record's
#  shape (an id, the day it was made, its members each with the day added), its members numbered children (1 to 9) in
#  place of accounts: no name, no account, no age. The teacher notes a portion one of the circle's children practised;
#  the child's number is asked only to check that the child is in the circle and is NOT kept with the portion, so no
#  store and no answer can carry one child's count, a rank, a name or a comparison of children. A circle has at least
#  CIRCLE_FEWEST children, so its total is never one or two children's own count. The total is this week's portions
#  for the circle beside its own earlier weeks, worked out when read.
CIRCLE_TOTAL = "circle-total"
CIRCLE_FEWEST = 3
NO_CHILDREN_CIRCLE = "You keep no children's circle yet, so there is no total to show."
CIRCLE_ALREADY = ("You already keep a children's circle (one a teacher, as W1777's circle is capped); remove it first to "
                  "make another.")
CIRCLE_SIZE = (f"A children's circle is at least {CIRCLE_FEWEST} of your numbered children, each 1 to 9 and each once: a "
               f"smaller circle's total would be one child's own count. A child is never named here.")
NOT_IN_CIRCLE = "That numbered child is not in your children's circle, so nothing was noted."
CIRCLE_KEPT = ("Which portions were noted for the circle and on which day, for you only (children_practice/ in the data "
               "folder, named by a digest of your account). Which child practised a portion is not kept, so no child's "
               "own count exists to show; the weekly totals are worked out when read, and are not kept.")


class ChildrenCircleRequest(BaseModel):
    model_config = {"extra": "forbid"}
    children: list[int]


class CirclePortionRequest(BaseModel):
    model_config = {"extra": "forbid"}
    child: int
    surah_number: int
    from_ayah: int
    to_ayah: int


def _week_counts(days: list) -> tuple:
    today = _today()
    monday = today - _dt.timedelta(days=today.weekday())
    per_week: dict = {}
    for d in days:
        day = _dt.date.fromisoformat(d)
        start = day - _dt.timedelta(days=day.weekday())
        per_week[start] = per_week.get(start, 0) + 1
    earlier = [{"week_starting": (monday - _dt.timedelta(weeks=i)).isoformat(),
                "portions": per_week.get(monday - _dt.timedelta(weeks=i), 0)} for i in range(1, _EARLIER_WEEKS + 1)]
    return per_week.get(monday, 0), earlier


def _circle_view(circle: dict) -> dict:
    """The circle's shared total: this week's portions beside the circle's earlier weeks, and nothing of any child."""
    this_week, earlier = _week_counts([p["on"] for p in circle.get("portions") or []])
    tool = _tool(CIRCLE_TOTAL)
    fill = {"this_week": this_week, "last_week": earlier[0]["portions"], "size": len(circle.get("members") or [])}
    return {"circle": {"id": circle["id"], "made_on": circle["made_on"], "size": fill["size"]},
            "this_week": this_week, "earlier_weeks": earlier,
            "screen": {"tool": tool["id"], "name": tool["name"], "wording": list(tool["wording"]),
                       "sentences": [w.format(**fill) for w in tool["wording"]], **_said(tool)},
            "compared_with": "the circle's own earlier weeks; never one child, and never one child with another",
            "kept_basis": CIRCLE_KEPT,
            "judged": False, "judged_basis": "the teacher says a portion was practised; nothing here assesses it"}


def _circle_of(rec: dict) -> dict:
    c = rec.get("circle")
    if not isinstance(c, dict):
        raise HTTPException(status_code=404, detail=NO_CHILDREN_CIRCLE)
    return c


@router.post("/circle", dependencies=[Depends(_circle_held)])
async def children_circle_make(req: ChildrenCircleRequest, user: dict | None = Depends(get_current_user)):
    """The teacher makes their one children's circle of numbered children (at least CIRCLE_FEWEST, each once)."""
    adult = _adult(user if isinstance(user, dict) else None)
    nums = list(req.children)
    if len(nums) < CIRCLE_FEWEST or len(set(nums)) != len(nums) or any(n not in _CHILDREN for n in nums):
        raise HTTPException(status_code=422, detail=CIRCLE_SIZE)
    _may_keep(user, adult, "the children's circle you keep")
    path = _record_path(adult)
    path.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(path):
        rec = _load(path)
        if isinstance(rec.get("circle"), dict):
            raise HTTPException(status_code=409, detail=CIRCLE_ALREADY)
        day = _today().isoformat()
        rec["circle"] = {"id": _ci._new_id("cc"), "made_on": day,
                         "members": [{"number": n, "added_on": day} for n in sorted(nums)], "portions": []}
        _keep(path, rec)
    return _circle_view(rec["circle"])


@router.post("/circle/portions", dependencies=[Depends(_circle_held)])
async def children_circle_portion(req: CirclePortionRequest, user: dict | None = Depends(get_current_user)):
    """The teacher notes a portion one of the circle's numbered children practised today: kept for the circle only."""
    adult = _adult(user if isinstance(user, dict) else None)
    _qep._check_ref(req.surah_number, req.from_ayah)
    _qep._check_ref(req.surah_number, req.to_ayah)
    if req.to_ayah < req.from_ayah:
        raise HTTPException(status_code=422, detail="A portion runs from its first verse to its last; the last is "
                                                    "before the first here.")
    _may_keep(user, adult, "the portions you note for your children's circle")
    path = _record_path(adult)
    with store_lock(path):
        rec = _load(path)
        circle = _circle_of(rec)
        if req.child not in {m["number"] for m in circle.get("members") or []}:
            raise HTTPException(status_code=422, detail=NOT_IN_CIRCLE)
        #  the child's number is not kept: the portion is the circle's
        circle.setdefault("portions", []).append({"surah": req.surah_number, "from_ayah": req.from_ayah,
                                                  "to_ayah": req.to_ayah, "on": _today().isoformat()})
        _keep(path, rec)
    return _circle_view(circle)


@router.get("/circle/total", dependencies=[Depends(_circle_held)])
async def children_circle_total(user: dict | None = Depends(get_current_user)):
    """The circle's shared total: this week beside its earlier weeks."""
    adult = _adult(user if isinstance(user, dict) else None)
    return _circle_view(_circle_of(_load(_record_path(adult))))


@router.delete("/circle", dependencies=[Depends(_circle_held)])
async def children_circle_remove(user: dict | None = Depends(get_current_user)):
    """The teacher removes the children's circle and every portion noted for it. Nothing of it is kept afterwards."""
    adult = _adult(user if isinstance(user, dict) else None)
    path = _record_path(adult)
    if not path.exists():
        raise HTTPException(status_code=404, detail=NO_CHILDREN_CIRCLE)
    with store_lock(path):
        rec = _load(path)
        _circle_of(rec)
        gone = rec.pop("circle")
        removed = len(gone.get("portions") or [])
        _keep(path, rec)
    return {"removed": removed, "basis": (f"removed the children's circle and the {removed} portion(s) noted for it; "
                                          "nothing of them is kept"), **_journalled(gone.get("id"), user)}


# ── TOOL 7 - THE TAJWID COMPANION (W1814, merged round M36; P5.21 clause 4, ruled in reformed on 2026-10-14) ─────────
#  THE RULES are persons' texts proposed into the review store (POST /api/v1/scholar-review/tajwid-rules, as W946's
#  prompts are): the platform composes none and types no Arabic. A rule is shown only while a roster scholar's approval
#  covers its exact text (its body hash), and the text shown is the one approved: its name, its words, its transmission
#  (Hafs from Asim, the item's one reading) and its example's address are all inside the approved text, so an edit to
#  any of them is a new text awaiting a new approval. THE EXAMPLE of each rule is said as not available, with nothing in
#  its place, until a row of the register of sources (docs/SOURCES.json) whose terms are current names this use in its
#  permits_uses; none does (the recordings request is unanswered), and even then only the example's address
#  is named: no audio is served or played here, and never a synthesised voice. RECORD AND LISTEN happens on the device
#  (the page's hear-yourself recorder, W1775): no route here takes a recording, and nothing listens, scores, marks or
#  corrects. THE TEACHER'S FEEDBACK is words a signed-in teacher types, kept under the numbered child in the teacher's
#  own children's record and read by that teacher only; never a score.
COMPANION = "tajwid-companion"
EXAMPLE_USE = "children-tajwid-example"         # what a register row's permits_uses must name for an example's address
EXAMPLE_NOT_AVAILABLE = "not available: no recitation source's terms permit this use yet"
FEEDBACK_MOST_CHARS = 1000
FEEDBACK_PER_CHILD = 20
FEEDBACK_NO_ARABIC = ("Write your feedback in words without Arabic script: every verse is shown from its named source, "
                      "never typed, so nothing was kept.")
FEEDBACK_NO_SCORE = ("A teacher's feedback is words, never a score, a mark out of a number or a percentage, so nothing "
                     "was kept.")
FEEDBACK_FULL = (f"This numbered child already has {FEEDBACK_PER_CHILD} pieces of your feedback; remove them to write "
                 f"more. Nothing was kept.")
FEEDBACK_KEPT = ("Your written feedback is kept for you and this numbered child only, in your own children's record "
                 "(children_practice/ in the data folder, named by a digest of your account), until you remove it. "
                 "Nobody else reads it. It is never a score, and nothing about how the child recited is kept (R7: "
                 "nothing is kept as a measure of the child). Write no name, age or school: the child is your "
                 "numbered child only (R6).")
NO_SUCH_RULE = "No rule a scholar has approved has that key, so nothing was kept."
import re as _re1814                                              # noqa: E402

#  review 1 of M36 (2026-11-30) - probed: "seven out of ten", "70\uff05" (a full-width percent), "8\u204410" (a fraction
#  slash), "80 per cent" and "rated 4 stars" were each kept as feedback. The text is now NFKC-folded before it is read
#  (a full-width form reads as its plain one), a number may be written as a word, and a rating's shape is refused too.
#  "mark" stays allowed (decision 10: tajwid talk needs it; no answer's key carries it)
_NUM1814 = (r"(?:\d+(?:\.\d+)?|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|"
            r"thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred)")
_SCORE_SHAPE = _re1814.compile(
    rf"\b{_NUM1814}\s*(?:[/\u2044\u2215]|out\s+of)\s*{_NUM1814}\b|\b{_NUM1814}\s*(?:%|per\s*cent\b)"
    rf"|\b(?:score|grade|rated|rating)|\b{_NUM1814}\s+stars?\b", _re1814.I)


#  review 2 of M36 (2026-11-30) - probed: a count of mistakes ("you made 3 mistakes", "two errors"), a rank ("ranked
#  first", "1st place", "top of the class"), a mark as a score ("full marks"), a letter grade ("A+"), stars as glyphs,
#  an award ("a gold star", "a trophy"), a streak ("five days in a row") and a comparison with another child ("better
#  than child 2", "the best in the circle") were each kept as feedback, against R2 and R4 and the brief ("no answer
#  carries a score, mark, rank or count of mistakes"). Each shape is refused now. Still allowed on purpose: "mark"
#  alone (decision 10), "ten points" (tajwid's points of articulation), "4 of 5" (a verse's place), and the child's
#  own past ("better than last week": R4 allows a child's own past)
_MEASURE_SHAPE = _re1814.compile(
    rf"\b{_NUM1814}\s+(?:\w+\s+)?(?:mistakes?|errors?|slips?|faults?)\b|\b(?:mistakes?|errors?)\s*[:=]\s*{_NUM1814}\b"
    rf"|\brank(?:ed|ing|s)?\b|\b(?:\d+\s*(?:st|nd|rd|th)|first|second|third|last)\s+place\b(?!\s+(?:of|to|for|where))"
    rf"|\btop\s+of\s+(?:the|our|your|their|my)\b|\bbest\s+in\s+(?:the|our|your|this|my)\s+(?:circle|class|group)\b"
    rf"|\bthan\s+(?:child|number|no\.?|#)\s*{_NUM1814}\b|\b(?:full|top|high|low|bonus|extra)\s+marks?\b|\b{_NUM1814}\s+marks?\b"
    rf"|\bgold\s+stars?\b|\b(?:troph(?:y|ies)|medals?|badges?|prizes?|awards?)\b|\bstreaks?\b"
    rf"|\b(?:days|weeks|times|sessions)\s+in\s+a\s+row\b|[\u2605\u2606\u2b50\u272a-\u2730\U0001f31f\U0001f3c5-\U0001f3c6\U0001f947-\U0001f949]",
    _re1814.I)
_LETTER_GRADE = _re1814.compile(r"(?<![\w+*-])[A-F][+*-](?![\w+*-])")


def _score_shaped(text: str) -> bool:
    folded = _ud1814.normalize("NFKC", text)
    return any(rx.search(s) for rx in (_SCORE_SHAPE, _MEASURE_SHAPE, _LETTER_GRADE) for s in (text, folded))


#  review 2 of M36 - R6: no child's name, age or school is recorded. A teacher's free words could carry them; an age
#  ("aged 7", "a 6 year old"), a school ("... Primary School", "academy") or a school year ("Year 3") is refused. A
#  name cannot be told from other words, so the screen and the kept sentence say to write none (FEEDBACK_KEPT)
FEEDBACK_NO_CHILD = ("Feedback names nothing of the child: no name, age, school or school year (R6: no child's name, "
                     "age or school is recorded), so nothing was kept.")
_CHILD_FACT = _re1814.compile(
    rf"\baged?\s+{_NUM1814}\b|\b{_NUM1814}[\s-]*(?:years?|yrs?)[\s-]*old\b|\b(?:school|academy)\b"
    rf"|\byear\s+{_NUM1814}\b", _re1814.I)


def _names_the_child(text: str) -> bool:
    return bool(_CHILD_FACT.search(text) or _CHILD_FACT.search(_ud1814.normalize("NFKC", text)))


class CompanionFeedbackRequest(BaseModel):
    model_config = {"extra": "forbid"}
    text: str
    rule: str | None = None


def example_said(example) -> dict:
    """A rule's example as it may be said: its address, only where a current register row names this use; otherwise
    not available, with the reason and nothing else."""
    from agentic_core.religious_domain import passages as _pa
    if isinstance(example, dict):
        row = (_pa.register_rows() or {}).get(str(example.get("register_row") or ""))
        if (isinstance(row, dict) and row.get("status") == "current"
                and EXAMPLE_USE in (row.get("permits_uses") or [])):
            return {"available": True, "register_row": str(example["register_row"]),
                    "address": str(example.get("address") or "")}
    return {"available": False, "said": EXAMPLE_NOT_AVAILABLE}


def approved_rules() -> tuple:
    """(the rules a roster scholar approved, each in its exact approved text, oldest approval first; how many are not
    shown). A rule is shown only when its record is approved, by a reviewer, its body hash is its body's, and its body
    is the text its fields make (so what is shown is what was approved). Review 1 of M36: and only when the decision
    was entered at /decide (scholar_review.TAJWID_FOOTINGS), never one recorded by decide() called from code."""
    from agentic_core.api import scholar_review as _sr
    recs = _sr._load(_sr._review_path())
    shown, waiting = [], 0
    for k, r in recs.items():
        if not str(k).startswith(_sr.TAJWID_PREFIX):
            continue
        fields = _sr.tajwid_fields(r)
        if (r.get("state") == _sr.APPROVED and r.get("reviewer_id") and fields
                and r.get("attestation") in _sr.TAJWID_FOOTINGS          # review 1: only /decide's footings
                and r.get("seen_hash") == r.get("body_hash")             # review 2: the approval saw this text
                and r.get("body_hash") == _sr.body_hash(r.get("body") or "")
                and r.get("body") == _sr.tajwid_rule_body(fields["name"], fields["text"], fields.get("example"))):
            shown.append({"content_key": r["content_key"], "name": fields["name"], "text": fields["text"],
                          "transmission": _sr.TAJWID_TRANSMISSION, "approved_by": r["reviewer_id"],
                          "approved_at": r["reviewed_at"], "example": example_said(fields.get("example"))})
        else:
            waiting += 1
    return sorted(shown, key=lambda x: str(x["approved_at"] or "")), waiting


def _companion_view(slot: str, rec: dict) -> dict:
    rules, waiting = approved_rules()
    tool = _tool(COMPANION)
    return {"child": int(slot), "rules": rules, "not_shown": waiting,
            "not_shown_basis": ("a rule no scholar on the roster has approved in its exact text is not shown, and "
                                "nothing is put in its place"),
            "feedback": list((rec.get("feedback") or {}).get(slot) or []), "feedback_basis": FEEDBACK_KEPT,
            "recorder_said": tool["wording"][1],
            "screen": {"tool": tool["id"], "name": tool["name"], "wording": list(tool["wording"]), **_said(tool)},
            "received": False,
            "received_basis": ("no route here takes a recording: what is recorded stays on this device and is gone when "
                               "it is discarded or the page is closed"),
            "judged": False, "judged_basis": "nothing here listens to, assesses or corrects a recitation"}


@router.get("/companion/{child}", dependencies=[Depends(_companion_held)])
async def children_companion(child: int, user: dict | None = Depends(get_current_user)):
    """The companion: the approved rules, each with its example as it may be said, and your feedback for this child."""
    adult, slot = _adult(user if isinstance(user, dict) else None), _child(child)
    return _companion_view(slot, _load(_record_path(adult)))


@router.post("/companion/{child}/feedback", dependencies=[Depends(_companion_held)])
async def children_companion_feedback(child: int, req: CompanionFeedbackRequest,
                                      user: dict | None = Depends(get_current_user)):
    """A signed-in teacher's written feedback for one of their numbered children, kept for that teacher only."""
    adult, slot = _adult(user if isinstance(user, dict) else None), _child(child)
    text = " ".join(str(req.text).split())
    if not text or len(text) > FEEDBACK_MOST_CHARS:
        raise HTTPException(status_code=422, detail=(f"Feedback is written by the teacher, 1 to {FEEDBACK_MOST_CHARS} "
                                                     f"characters; nothing was kept."))
    _no_arabic(text, FEEDBACK_NO_ARABIC)
    if _score_shaped(text):
        raise HTTPException(status_code=422, detail=FEEDBACK_NO_SCORE)
    if _names_the_child(text):
        raise HTTPException(status_code=422, detail=FEEDBACK_NO_CHILD)       # review 2 of M36 (R6)
    if req.rule is not None and req.rule not in {r["content_key"] for r in approved_rules()[0]}:
        raise HTTPException(status_code=422, detail=NO_SUCH_RULE)
    _may_keep(user, adult, "the feedback you write for this child")
    path = _record_path(adult)
    path.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(path):
        rec = _load(path)
        _name_part(rec, "feedback", slot)
        mine = rec.setdefault("feedback", {}).setdefault(slot, [])
        if len(mine) >= FEEDBACK_PER_CHILD:
            raise HTTPException(status_code=409, detail=FEEDBACK_FULL)
        mine.append({"text": text, "rule": req.rule, "on": _today().isoformat()})
        _keep(path, rec)
    return _companion_view(slot, rec)


@router.delete("/companion/{child}/feedback", dependencies=[Depends(_companion_held)])
async def children_companion_feedback_remove(child: int, user: dict | None = Depends(get_current_user),
                                            confirm: Optional[str] = None):
    """The teacher removes their feedback for this child. Nothing of it is kept afterwards. G58 (FU-2703): it cannot
    be undone, so it waits for FEEDBACK_WORDS typed back (the caller's own record: _adult is the caller)."""
    from agentic_core.api._irreversible import FEEDBACK_WORDS, typed_back
    adult, slot = _adult(user if isinstance(user, dict) else None), _child(child)
    typed_back(confirm, FEEDBACK_WORDS, f"'{FEEDBACK_WORDS}'")
    path = _record_path(adult)
    removed, thing = 0, None
    if path.exists():
        with store_lock(path):
            rec = _load(path)
            thing = (rec.get("ids") or {}).pop(f"feedback:{slot}", None)
            removed = len((rec.get("feedback") or {}).pop(slot, None) or [])
            _keep(path, rec)
    return {"child": int(slot), "removed": removed,
            "basis": (f"removed the {removed} piece(s) of feedback for this child; nothing of them is kept" if removed
                      else "there was no feedback for this child to remove"), **_journalled(thing, user)}


def export_of(user) -> dict:
    """Review 1 of M36 (2026-11-30) - the signed-in adult's own children's record whole, for their export (GET
    /api/v1/qep/learner/{uid}/export): each numbered child's practice, the teacher's written feedback, the children's
    circle and the portions noted for it. Read whatever the gate says now: what was kept is the adult's."""
    from agentic_core.config import StoreUnavailable as _SU1814
    if not (isinstance(user, dict) and user.get("username")):
        return {"record": None, "basis": "no one is signed in, so no children's record is anyone's"}
    path = _record_path(str(user["username"]))
    if not path.exists():
        return {"record": None, "basis": "you keep no children's record"}
    try:
        return {"record": _load(path), "basis": ("the whole children's record you keep: your numbered children's "
                                                  "practice, your written feedback, your children's circle")}
    except _SU1814:
        return {"record": None, "unreadable": True,
                "basis": "your children's record cannot be read whole now, so it is not handed out in part"}


def delete_own(user) -> list:
    """Review 2 of M36 (2026-11-30) - the learner's own delete (DELETE /api/v1/qep/learner/{uid}) removes the children's
    record the signed-in adult keeps, as their export carries it (probed: the export carried it, and the delete left
    it, though withdrawing the opt-in points the adult to that delete). Says what it removed; nothing of anyone else's."""
    if not (isinstance(user, dict) and user.get("username")):
        return []
    path = _record_path(str(user["username"]))
    if not path.exists():
        return []
    with store_lock(path):
        if not path.exists():
            return []
        path.unlink()
    return ["children's record (your numbered children's practice, your written feedback, your children's circle)"]


def replay_self_delete(user: dict, at: str) -> int:
    """G81 (FU-2926) - the adult's own delete run again after a restore: a children's record begun at or before AT (or
    one that does not say when it began, kept before this rule) goes; one begun since stays. A record that cannot be
    read raises (the replay stops)."""
    path = _record_path(str(user["username"]))
    if not path.exists() or str(_load(path).get("began_at") or "") > at:
        return 0
    return len(delete_own(user))
