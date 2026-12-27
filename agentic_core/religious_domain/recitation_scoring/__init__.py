"""RECITATION SCORING, PART 1 (W1951; P6.16 clauses 1-2; the Owner's ruling of 28 Nov 2026 ~20:45 UK, "carefully
calibrated validated verified not excluded", which reverses X1 in this form only). Mounted by one line of
religious_domain/api.py under /api/v1/qep/recitation-scoring.

WHAT IT DOES. A learner who recorded themselves reciting the verse under review (W1775's recorder, kept in the tab's
memory until they choose to send it) sends that one take; on this machine it is aligned to the verse's sounds derived
by rule from the verified text the platform cached (phonemes.py), and one detector per rule of the stated scope
(scope.json: words omitted, added or substituted; madd natural, connected, separated, necessary; ghunnah where
required; qalqalah on its letters when sakin) says each finding by rule, word number, time span and confidence. Only a
rule the calibration report calibrates is shown, to anyone (G167 review 2): today none is, so every rule is said as not
assessed. Everything else is said as not assessed in version 1, on every result. The take and the
findings are never kept, logged or sent anywhere: nothing of them is written, so there is nothing to consent to
keeping, export or erase. W1953 (merged round G53): every result and the scope answer carry the one label
(label.py); a teacher's review is optional, a later spot-check, never a gate; the child's form fills child mode's seam
(child_score); score_verse is the one scorer, called here and by the adult practice competitions (circle_extras).
Review 1: the one write a call makes is W1950's, not this module's: holds.is_open counts a review account's use of the hold (per account, hold
and day: a count and the first and last time), holding no audio, no finding and no verse.

HOLDS. Held from the public under the hold whose id is HOLD (docs/HOLDS_REGISTER.json, "recitation scores", found by
its what): it opens for one of the Owner's review accounts only (agentic_core/holds.py is_open, the account signed in,
read by the server), never for a child's account (a child's scoring waits on the calibration, the teacher's review and
the guardian's own switch in child mode) and, with sign-in off, for no one. Every closed answer is one sentence, the
same for everyone it is closed to. A grant opens the hold, never an approval: no tester, AI or review account approves,
marks or releases anything here, and nothing here approves anything.

WHAT WAITS ON OTHERS. The acoustic model (the Owner names an open-licensed one, run here: question 54; until then
every take is answered "not assessed", 503); the teachers' marked calibration set (W1952: until it is supplied no rule
is calibrated and every confidence is the measure's own); a teacher's review of every finding before a learner relies
on it (W1953 made it an optional spot-check, never a gate); a scholar's reading of the scope's wording (question 53); the solicitor and the Owner's release.

NEVER: a rank, a comparison between learners, a total across learners, one overall mark or a public figure; a finding
outside the scope; audio sent to an outside service (no route here reaches the network: the verse text is read from
the platform's cache only); a synthesised verse; the reference-audio publisher's recordings as a reference or test
data (fixtures.py builds made-up signals only); Arabic in an answer (a word is named by its number).
"""
from __future__ import annotations

import asyncio
import base64
import binascii
import json
import re

from fastapi import APIRouter, Depends, HTTPException, Request

from agentic_core.auth.core import get_current_user
from agentic_core.religious_domain import roles as _roles
from agentic_core.religious_domain.recitation_scoring import audio as _audio
from agentic_core.religious_domain.recitation_scoring import calibration as _calibration
from agentic_core.religious_domain.recitation_scoring import label as _label
from agentic_core.religious_domain.recitation_scoring import model as _model
from agentic_core.religious_domain.recitation_scoring import phonemes as _phonemes
from agentic_core.religious_domain.recitation_scoring import pipeline as _pipeline
from agentic_core.religious_domain.recitation_scoring import scope as _scope

#  the hold's id: the row of docs/HOLDS_REGISTER.json whose what is HOLD_WHAT, written here by w1951_apply.py and the
#  row marked built by w1951_part2_apply.py, each found by the row's what, never typed by hand
HOLD = "H21"
HOLD_WHAT = "recitation scores"
HELD = ("Recitation scoring is built and held from the public until the Owner releases it: it is on for the Owner's "
        "review accounts only, and never for a child's account in this version.")
OPENS_WHEN = ("the teachers' calibration set supplied and each rule's agreement with them met, a teacher's review of "
              "every finding before a learner relies on it, a scholar's reading of the scope's wording, the acoustic "
              "model named, the solicitor, and the Owner's dated release")
HEAR_SAID = ("Your recording stays in this browser tab until you choose to send it for scoring: then that one take goes "
             "to this platform's own machine, is scored there in memory and is not kept. Nothing else is sent.")
MOST_BODY = 6_000_000                 # bytes of the request: a two-minute take at 16 kHz, base64, with room
TAKE_FIELD = "take_wav_base64"
_ASKS = [Depends(get_current_user)]
router = APIRouter(prefix="/recitation-scoring", tags=["qep"], route_class=_roles.RoledRoute)


def _opened(user) -> bool:
    """The hold's decision for the account signed in: a review account's, never a child's, never with sign-in off."""
    from agentic_core import holds as _holds
    from agentic_core.auth import core as _core
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    if who is None or isinstance(who.get("child"), dict) or who.get("review_mode") == "child" \
            or _core.is_child_account(who):
        return False
    return _holds.is_open("H21", who)


def _held(user) -> None:
    if not _opened(user):
        #  F05 review: a hold answers 423 with its sentence, as every hold does; a child's account keeps its 403
        from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
        who = _person2702(user)
        from agentic_core.auth import core as _core
        child = who is not None and (isinstance(who.get("child"), dict) or who.get("review_mode") == "child"
                                     or _core.is_child_account(who))
        if child:
            raise HTTPException(status_code=403, detail=HELD)
        raise HTTPException(status_code=423, detail=HELD)


def _q():
    from agentic_core.religious_domain import api as q
    return q


@router.get("/scope", dependencies=_ASKS)
async def recitation_scoring_scope(user: dict | None = Depends(get_current_user)):
    """The hold's answer for the account signed in; open, the stated scope and what each part waits on."""
    from agentic_core import holds as _holds
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    opened = _opened(who)
    said = {"hold": HOLD, "open": bool(opened), "said": _holds.delivered_line(HOLD) if opened else HELD, "opens_when": OPENS_WHEN,
            "basis": (f"the holds register's row {HOLD}, decided for the account signed in by the server")}
    if opened:
        model_said = await asyncio.to_thread(_model.said)     # G167 review 2 - the first hash of the weights takes seconds
        said.update(scope=_scope.summary(), model=model_said, calibrated=False, calibration=_calibration.summary(),
                    calibration_said=_pipeline.CALIBRATION_SAID, teacher_said=_pipeline.TEACHER_SAID,
                    kept=False, kept_said=_pipeline.KEPT_SAID, human_recitation_said=_pipeline.HUMAN_SAID,
                    hear_yourself_said=HEAR_SAID, most_seconds=_audio.MOST_SECONDS,
                    #  W1953 - the one label, on the scope answer as on every result; G167 review 2 - of the rules shown today
                    ai_label=_label.block([r for r in _scope.RULES if _calibration.is_calibrated(r)]))
    return said


async def _verse_text(s: int, a: int) -> str:
    """The verse as the platform's text routes cached it, from this machine only (never fetched here)."""
    q = _q()
    q._check_ref(s, a)
    if q._from_file(q.PRACTICE_EDITION):                    # G184 - the pinned file, read on this machine; nothing is asked for
        held = q._pinned.verses()
        if held is None and q._pinned.held():
            raise HTTPException(status_code=423, detail=f"{q._pinned.HELD} Nothing was scored and nothing was kept.")
        if held is None:
            raise HTTPException(status_code=409, detail=(
                f"The text of {s}:{a} is not here: {q._pinned.NOT_SERVED}. Nothing was scored and nothing was kept."))
        text, _note = await q.normalise_ayah_text(held[(s, a)], s, a)
        return text
    cached = q._cache_read(f"ayah_{s}_{a}_quran-uthmani")
    inner = cached.get("data") if isinstance(cached, dict) else None
    inner = inner.get("data") if isinstance(inner, dict) else None
    raw = inner.get("text") if isinstance(inner, dict) else None
    if not isinstance(raw, str) or not raw.strip():
        raise HTTPException(status_code=409, detail=(
            f"The text of {s}:{a} is not on this machine yet: open the verse in the studio first, so its sourced text "
            "is fetched and cached. Nothing was scored and nothing was kept."))
    if q.basmala_is_prepended(s, a) and not q._cache_read("ayah_quran-uthmani_1_1_basmala_ref"):
        raise HTTPException(status_code=409, detail=(
            f"The boundary of {s}:{a} with the Basmala cannot be checked on this machine yet, so its sounds are not "
            "derived. Nothing was scored and nothing was kept."))
    text, _note = await q.normalise_ayah_text(raw, s, a)
    return text


async def _take(request: Request):
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > MOST_BODY:
            raise HTTPException(status_code=413, detail=(f"Nothing was scored: a take is at most "
                                                         f"{_audio.MOST_SECONDS:g} seconds."))
    try:
        doc = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise HTTPException(status_code=422, detail="Nothing was scored: the request is not JSON text.")
    if not isinstance(doc, dict) or set(doc) != {TAKE_FIELD} or not isinstance(doc[TAKE_FIELD], str):
        raise HTTPException(status_code=422, detail=("Nothing was scored: the request holds one take, as base64 WAV, "
                                                     "and nothing else."))
    try:
        raw = base64.b64decode(doc[TAKE_FIELD], validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(status_code=422, detail="Nothing was scored: the take is not base64 text.")
    try:
        return _audio.read_wav(raw)
    except _audio.NotATake as e:
        raise HTTPException(status_code=422, detail=f"Nothing was scored: {e}.")


@router.post("/score/{surah_number}/{ayah_number}", dependencies=_ASKS)
async def recitation_scoring_score(surah_number: str, ayah_number: str, request: Request,
                                   user: dict | None = Depends(get_current_user)):
    """One take of the verse, scored on this machine against the stated scope; nothing kept. The verse's numbers are
    read as text and parsed only after the hold is asked (review 2): a closed account gets the held sentence whatever
    it names, and nothing it sent (other digits, a direction mark) is said back."""
    from agentic_core import holds as _holds
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    _held(who)
    if not all(re.fullmatch(r"[0-9]{1,3}", str(x)) for x in (surah_number, ayah_number)):
        raise HTTPException(status_code=422, detail=("Nothing was scored: a verse is named by its surah and ayah "
                                                     "numbers, in the digits 0 to 9."))
    s, a = int(surah_number), int(ayah_number)
    out = await score_verse(s, a, request)
    #  G81 - the findings sealed to this account, for the learner to keep for their teacher if they choose;
    #  nothing is kept by making it (circle_extras/spot_checks.py)
    from agentic_core.religious_domain.circle_extras import spot_checks as _sc2936
    return {"hold": HOLD, "band": _holds.delivered_line(HOLD), **out,
            "for_your_teacher": _sc2936.for_the_teacher(out, who)}


async def score_verse(s: int, a: int, request: Request) -> dict:
    """W1953 (merged round G53) - one take of verse s:a scored on this machine, nothing kept: the one scorer the
    route above and the adult practice competitions' route (circle_extras) call, each after its own gates. Every
    result carries the one label (label.py)."""
    text = await _verse_text(s, a)
    try:
        passage = _phonemes.derive(text, from_dataset=True)
    except _phonemes.NotReadable as e:
        raise HTTPException(status_code=422, detail=f"Nothing was scored: {e}.")
    m, why = await asyncio.to_thread(_model.load)
    if m is None:
        raise HTTPException(status_code=503, detail=why)
    samples = await _take(request)
    try:
        #  G167 - off the event loop: a model's process can take minutes, and the other requests go on meanwhile
        result = await asyncio.to_thread(_pipeline.run, passage, samples, m)
    except ValueError as e:
        if isinstance(e, _scope.OutOfScope):
            raise
        raise HTTPException(status_code=422, detail=f"Nothing was scored: {e}.")
    finally:
        del samples
    q = _q()
    #  G167 review 2 - only what a learner may be shown, whoever asked: a rule that is not calibrated is "not assessed"
    return {"verse": f"{s}:{a}", **_pipeline.learner_view(result),
            "passage_basis": ("the verse's sounds were derived by this version's rules from the sourced text the "
                              "platform cached (" + q.PRACTICE_EDITION + "); a word is named by its number in the "
                              "verse, the text split on spaces as the page shows it"),
            "model_row": _model.ROW}


#  ── W1953 (P6.16 clause 5; merged round G53) - THE CHILD'S FORM, filling child mode's seam ─────────────────────────
#  Child mode (auth/child_accounts.recording) asks the child's own consent, the guardian's switch for this feature and
#  H24 first, on every request; then this: the form's status first (no model installed, or no rule calibrated: the
#  child is told so in a child's words and nothing more is read), then the verse the child names (s:a, digits only)
#  from this machine's cache, then the take, scored as an adult's and shown through pipeline.child_view (calibrated
#  rules only, a child's words, the label in a child's words). Nothing is kept.
CHILD_VERSE_SAID = "Choose the verse you read first, then send your recording again. Nothing was kept."
CHILD_TAKE_SAID = "That recording could not be read. Try recording again. Nothing was kept."


async def child_score(acct: dict, body: bytes, verse) -> dict:
    st = await asyncio.to_thread(_pipeline.child_status)
    if not st["ready"]:
        return {"scored": False, "kept": False, "said": st["child_said"], "label": _label.CHILD_LABEL,
                "ai_label": _label.block(child=True)}
    if not isinstance(verse, str) or not re.fullmatch(r"[0-9]{1,3}:[0-9]{1,3}", verse):
        return {"scored": False, "kept": False, "said": CHILD_VERSE_SAID, "label": _label.CHILD_LABEL,
                "ai_label": _label.block(child=True)}
    s, a = (int(x) for x in verse.split(":"))
    text = await _verse_text(s, a)
    try:
        passage = _phonemes.derive(text, from_dataset=True)
        samples = _audio.read_wav(body)
    except (_phonemes.NotReadable, _audio.NotATake):
        return {"scored": False, "kept": False, "said": CHILD_TAKE_SAID, "label": _label.CHILD_LABEL,
                "ai_label": _label.block(child=True)}
    m, _why = await asyncio.to_thread(_model.load)
    if m is None:     # G167 review 2 - the model went away, or its files changed, after the status above was read
        return {"scored": False, "kept": False, "said": _pipeline.CHILD_NOT_READY, "label": _label.CHILD_LABEL,
                "ai_label": _label.block(child=True)}
    try:
        result = await asyncio.to_thread(_pipeline.run, passage, samples, m)     # G167 - as score_verse
    except ValueError as e:     # review 1 (G53) - a take the pipeline cannot read (shorter than the verse's sounds) is
        if isinstance(e, _scope.OutOfScope):    # said in a child's words, as the adult's route says it (422), never a
            raise                               # server error and a failure record for a child's request
        return {"scored": False, "kept": False, "said": CHILD_TAKE_SAID, "label": _label.CHILD_LABEL,
                "ai_label": _label.block(child=True)}
    finally:
        del samples
    return {"scored": True, "kept": False, "verse": f"{s}:{a}", **_pipeline.child_view(result)}


def _fill_the_childs_seam() -> None:
    from agentic_core.auth import child_accounts as _ca
    _ca.SEAMS["recitation_scoring"] = child_score
    _ca.SEAM_STATUS["recitation_scoring"] = _pipeline.child_status


_fill_the_childs_seam()
