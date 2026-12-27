"""
QEP Intelligence API — explainability, translation, and cross-domain adaptation.

Backs the QEP frontier pages that previously had no backend. Distinct paths under
the existing /api/v1/qep prefix (no collision with hifz/tajweed/gamification):

  Explainability (XAI)
    GET  /api/v1/qep/xai/explanations        — feature-attributed rationale for SM-2 scheduling
    POST /api/v1/qep/recommendation/update   — retune the recommendation model weights

  Translation
    GET  /api/v1/qep/translation/status      — pipeline health + supported languages
    POST /api/v1/qep/translation/translate   — AI translation of educational content

  Cross-Domain Adaptation
    GET  /api/v1/qep/adaptation/registry     — registry of adapted plugins/patterns
    POST /api/v1/qep/adaptation/execute      — adapt a pattern into a new domain

  Compliance
    GET  /api/v1/qep/compliance/audit        — governance/compliance audit summary
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from agentic_core.config import data_path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query

from agentic_core.auth.core import get_current_user
from pydantic import BaseModel, Field

from agentic_core.ai.gateway import gateway

from agentic_core.religious_domain.roles import RoledRoute as _RoledRoute   # W1772 (M14, FU-1927) - each answer's role
router = APIRouter(prefix="/api/v1/qep", tags=["qep-intelligence"], route_class=_RoledRoute)

_STORE = data_path("qep_intel")
_STORE.mkdir(parents=True, exist_ok=True)
_REGISTRY = _STORE / "adaptation_registry.json"
_MODEL = _STORE / "recommendation_model.json"

#  W692 - Arabic is NOT listed: every Arabic request is refused by ruling, so listing it said the opposite
_SUPPORTED_LANGUAGES = ["English", "Urdu", "Turkish", "Indonesian", "French", "Malay", "Bengali"]

# W409 — these two seeds carried fidelity 0.94 and 0.89, and the compliance audit graded adaptation
# fidelity against them. Both numbers were literals, so the control could only ever pass: the audit
# was marking its own homework with answers it had written itself. The patterns are real examples
# and are kept; the invented scores are not, so fidelity is null until something measures it.
_DEFAULT_ADAPTATIONS = [
    {"id": "ADP-hifz-science", "pattern": "SM-2 spaced repetition", "from": "religion",
     "to": "science", "status": "pattern_seed", "fidelity": None},
    #  W635 (FU-576) - there is NO phonetic capability (A.9.1); the Religion pattern that exists is written recall
    {"id": "ADP-tajweed-care", "pattern": "written-recall comparison", "from": "religion",
     "to": "care", "status": "pattern_seed", "fidelity": None},
]


def _migrate_registry(registry: list) -> list:
    """W439 refuter catch (HIGH): the LIVE store still held the W409 code-literal fidelities
    (0.94/0.89, status 'active') — and the audit relabelled them "model-self-declared", a wording
    false about its own data. Any legacy entry that predates provenance (no served_by) cannot
    prove where its figure came from: the figure is nulled with the reason, and legacy 'active'
    statuses become what they are. Self-correcting on every read, in every deployment."""
    for a in registry:
        if "served_by" not in a:
            if isinstance(a.get("fidelity"), (int, float)):
                a["fidelity"] = None
                a["fidelity_note"] = ("legacy figure removed (W439) — it predates provenance "
                                      "tracking and traces to a W409 code literal, not a model")
            if a.get("status") == "active":
                a["status"] = "pattern_seed"
    return registry


def _load(path: Path, default: Any) -> Any:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return default
    return default


from agentic_core.config import store_lock


def _save(path: Path, data: Any) -> None:
    from agentic_core.config import atomic_write_json
    atomic_write_json(path, data)   # W439: store convention — no torn reads


# ── Explainability (XAI) ──────────────────────────────────────────────────────

_DEFAULT_WEIGHTS = {"ease_weight": 0.4, "interval_weight": 0.35, "quality_weight": 0.25}


def parse_weights(value) -> dict | None:
    """'ease,interval,quality' -> the three weights, or None when the value is not three numbers in 0..1 that
    sum to about one. A change record can carry any string, so the READER decides what it will use."""
    try:
        parts = [float(x) for x in str(value).split(",")]
    except (TypeError, ValueError):
        return None
    if len(parts) != 3 or any(not 0.0 <= x <= 1.0 for x in parts) or abs(sum(parts) - 1.0) >= 0.05:
        return None
    return {"ease_weight": parts[0], "interval_weight": parts[1], "quality_weight": parts[2]}


def shared_weights() -> dict:
    """The shared weights AS GOVERNED, with where they came from. A stored value this reader cannot use is
    not used: the defaults stand and the answer says so."""
    try:
        from agentic_core.organism.reconfiguration import _load_config
        stored = ((_load_config().get("qep_recommendation") or {}).get("weights"))
    except Exception:                       # noqa: BLE001 - the setting could not be read; the defaults stand, said
        stored = None
    parsed = parse_weights(stored) if stored is not None else None
    if parsed:
        return {**parsed, "weights_source": "the governed setting qep_recommendation.weights",
                "weights_basis": "changed only through a change record (review, approval, implementation)"}
    return {**_DEFAULT_WEIGHTS, "weights_source": "the defaults",
            "weights_basis": ("the governed setting could not be read, or holds a value that is not three numbers "
                              "in 0..1 summing to about one, so it is not used" if stored is not None else
                              "no governed value is stored")}


class RecommendationUpdate(BaseModel):
    ease_weight: float = Field(default=0.4, ge=0.0, le=1.0)
    interval_weight: float = Field(default=0.35, ge=0.0, le=1.0)
    quality_weight: float = Field(default=0.25, ge=0.0, le=1.0)


@router.get("/xai/explanations")
async def xai_explanations(ease_factor: float = Query(default=2.5, ge=1.3, le=3.0),
                           interval_days: int = Query(default=6, ge=0, le=3650),
                           repetition: int = Query(default=3, ge=0, le=1000),
                           last_quality: int = Query(default=4, ge=0, le=5)):
    """
    Feature-attributed explanation of *why* the SM-2 engine scheduled a hifz
    review as it did. Real XAI over the actual scheduling inputs QEP uses.
    """
    model = shared_weights()
    # W439 — the "why the engine scheduled it" answer must come from THE ENGINE: the old
    # next_interval_days here was a parallel approximation (interval x ease) that disagreed with
    # the real SM-2 (which updates the efactor first and branches on repetition count) while
    # presenting itself as the engine's rationale.
    from agentic_core.religious_domain.memorization.engine import MemorizationEngine
    real_interval, real_efactor = MemorizationEngine().calculate_next_review(
        quality=last_quality, repetitions=repetition,
        previous_interval=interval_days, previous_efactor=ease_factor)
    decision = "advance" if last_quality >= 3 else "reset"
    # W489 (sweep S13.8, C3) — A RATIONALE IS ABOUT THE VALUE IT SITS BESIDE, OR IT IS NOT A RATIONALE.
    # Every rationale here was a FIXED STRING emitted whatever the inputs were. The ease_factor row was
    # not merely generic but false at the boundary the engine cares about: at the SM-2 floor of 1.3 —
    # a learner who keeps failing this recall — the row still read "the learner retains this ayah well".
    # It also asserted something about a specific ayah this endpoint is never told the identity of, and
    # about retention it never measures. The repetition row claimed compounding at repetition 0, where
    # the engine returns a flat interval of 1. Each rationale is now a function of its own value, and
    # says only what the engine's own branches say.
    # (refutation) The first cut branched on each feature ALONE, which contradicted the engine in two
    # places. (a) quality < 3 forces `repetitions = 0; interval = 1` BEFORE the repetition branch is
    # reached, so a failing recall was told "the engine schedules a flat 6 days" beside a body whose
    # next_interval_days was 1. (b) The ease text claimed the floor "adds no growth": the compounding
    # branch is `ceil(previous_interval * new_efactor)` with new_efactor >= 1.3, so the floor still
    # grows the interval by at least 30% — and at repetitions 0 or 1 the ease does not touch it at all.
    # A rationale must describe the branch the engine ACTUALLY took for these inputs.
    _floor = 1.3            # MemorizationEngine.min_efactor — the SM-2 floor
    _reset = last_quality < 3          # the engine's first branch: it overrides everything below
    _compounds = (not _reset) and repetition >= 2
    if _reset:
        _ease_why = (f"this recall failed (quality {last_quality} < 3), so the engine reset the schedule "
                     f"to 1 day and the ease factor did not affect the interval at all. Ease moved to "
                     f"{round(real_efactor, 3)}"
                     + (f" — it is at the SM-2 floor ({_floor}) and cannot fall further." if real_efactor <= _floor
                        else " for the next review."))
    elif not _compounds:
        _ease_why = (f"at {repetition} prior repetition(s) the engine schedules a flat "
                     f"{1 if repetition == 0 else 6} days, so ease does not affect this interval. "
                     f"It moved to {round(real_efactor, 3)} and will apply once compounding starts.")
    elif ease_factor <= _floor:
        _ease_why = (f"ease is at the SM-2 floor ({_floor}); it cannot fall further, and the interval "
                     f"still grows by that factor (the engine multiplies the previous interval by it). "
                     f"It stays at {round(real_efactor, 3)}. Nothing here measures retention of any "
                     f"particular ayah.")
    elif ease_factor < 2.5:
        _ease_why = (f"ease is below the 2.5 starting value, so the interval grows more slowly than for "
                     f"a new item. The engine moved it to {round(real_efactor, 3)}.")
    else:
        _ease_why = (f"ease is at or above the 2.5 starting value, so the interval grows faster. The "
                     f"engine moved it to {round(real_efactor, 3)}.")
    if _reset:
        _rep_why = (f"the {repetition} prior repetition(s) were discarded: a quality below 3 resets the "
                    f"count to zero, so no compounding applies.")
    elif repetition <= 0:
        _rep_why = "no repetition recorded yet: the engine schedules a flat 1 day, with no compounding."
    elif repetition == 1:
        _rep_why = "one repetition: the engine schedules a flat 6 days; compounding starts after this."
    else:
        _rep_why = f"from the second repetition the interval compounds by ease ({repetition} recorded)."
    #  ledger v17 R1.2 - the interval row was the one rationale left as a fixed string: "the prior interval ...
    #  anchors the next spacing step" under RESET -> 1 day, where the engine discarded it. It branches as its
    #  neighbours do, and `_used` says per input whether the engine's branch read it at all.
    if _reset:
        _int_why = (f"the prior interval of {interval_days} day(s) was discarded: a quality below 3 resets the "
                    f"schedule to 1 day whatever the interval was.")
    elif not _compounds:
        _int_why = (f"at {repetition} prior repetition(s) the engine schedules a flat "
                    f"{1 if repetition == 0 else 6} days, so the prior interval of {interval_days} day(s) is "
                    f"not used.")
    elif interval_days <= 0:
        _int_why = "no prior interval to anchor the next step."
    else:
        _int_why = f"the prior interval of {interval_days} day(s) anchors the next spacing step."
    _used = {"ease_factor": _compounds, "interval_days": _compounds,
             "repetition": not _reset, "last_quality": True}
    contributions = [
        {"feature": "ease_factor", "value": ease_factor,
         "contribution": round(model["ease_weight"] * (ease_factor / 2.5), 3),
         "rationale": _ease_why},
        {"feature": "interval_days", "value": interval_days,
         "contribution": round(model["interval_weight"] * (interval_days / 6), 3),
         "rationale": _int_why},
        {"feature": "repetition", "value": repetition,
         "contribution": round(0.1 * repetition, 3),
         "rationale": _rep_why},
        {"feature": "last_quality", "value": last_quality,
         "contribution": round(model["quality_weight"] * (last_quality / 5), 3),
         "rationale": (f"recall quality {last_quality} is below 3, so the engine RESETS the schedule."
                       if last_quality < 3 else
                       f"recall quality {last_quality} is 3 or above, so the engine ADVANCES the schedule.")},
    ]
    #  R1.2 - an input the engine's branch did not read carries no display weight: the figure that was shown
    #  is kept under its own name, and `used_by_engine` is what the page prints from.
    for _c in contributions:
        _c["used_by_engine"] = bool(_used[_c["feature"]])
        if not _c["used_by_engine"]:
            _c["display_weight_if_used"] = _c["contribution"]
            _c["contribution"] = 0.0
    return {
        "decision": decision,
        "next_interval_days": real_interval,
        "new_efactor": round(real_efactor, 3),
        "interval_basis": "computed by the REAL MemorizationEngine (SM-2), not an approximation",
        "explanations": contributions,
        "explanations_basis": ("display-weight attribution over the scheduling inputs — an aid to "
                               "reading the decision, not the engine's internal arithmetic; the "
                               "repetition entry uses a fixed display constant of 0.1 that is not "
                               "part of the tunable model weights"),
        "model_weights": model,
        "method": "real SM-2 next-review + display-weight feature attribution",
    }


@router.post("/recommendation/update")
async def recommendation_update(req: RecommendationUpdate,
                                user: dict | None = Depends(get_current_user)):
    """Retune the recommendation model weights (persisted). W439: the compliance audit's own
    check requires the weights to sum to ~1.0 — accepting weights that fail it would let this
    route silently break the contract the audit grades."""
    total = req.ease_weight + req.interval_weight + req.quality_weight
    if abs(total - 1.0) >= 0.05:
        from fastapi import HTTPException
        raise HTTPException(status_code=422,
                            detail=f"weights must sum to ~1.0 (got {round(total, 3)}) — the "
                                   f"compliance audit grades exactly this")
    #  W687 (OWNER RULING 2026-10-12) - THIS ROUTE PROPOSES AND APPLIES NOTHING. The weights are shared by every
    #  learner, so one caller may not change them: a change record is filed carrying the proposed value, and
    #  the weights change only when that record is approved and implemented.
    proposed = f"{req.ease_weight},{req.interval_weight},{req.quality_weight}"
    from agentic_core.api.change_control import ConfigChangeSpec, SubmitChangeRequest, submit_change
    try:
        from agentic_core.api.change_control import _actor
        who = _actor(user, "qep_recommendation")
    except Exception:                       # noqa: BLE001 - the submitter's name could not be resolved; said as such
        who = "qep_recommendation"
    cca = await submit_change(SubmitChangeRequest(
        title="Quran platform: shared recommendation weights",
        change_type="config_major",
        description=(f"Proposed shared display weights (ease, interval, quality): {proposed}. They are shared by "
                     f"every learner. Current: {shared_weights()}."),
        rationale="A setting shared by every learner changes only through a change record (Owner ruling 2026-10-12).",
        affected_systems=["qep_intelligence"],
        submitted_by=who,
        config_change=ConfigChangeSpec(section="qep_recommendation", key="weights", value=proposed),
    ), principal=who)
    return {"status": "proposed, not applied", "applied": False, "proposed_weights": proposed,
            "cca_id": cca.get("cca_id"), "change_status": cca.get("status"),
            "model_weights": shared_weights(),
            "basis": ("the weights in use are unchanged. They change when this change record is approved and "
                      "implemented, and not before")}


# ── Translation ───────────────────────────────────────────────────────────────

_SACRED_REFUSAL = ("translation of Arabic / Qur'anic text is NOT OFFERED, by ruling (A.9.3): it refuses rather "
                   "than approximates, whatever model is available. Translations of the Qur'an come only from "
                   "licensed, sourced editions (A.12.1). One is served, fetched and never composed: a named "
                   "translator's rendering of the meanings, at GET /api/v1/qep/translation/{surah}/{ayah} (the "
                   "editions and the basis each was chosen on: GET /api/v1/qep/translation/editions). "
                   "AI-composed religious text is withheld until a named scholar approves it (A.12.3).")


#  W692 - SACRED TEXT IN ANOTHER LANGUAGE IS STILL SACRED TEXT. An ayah quoted in English, or text that names the
#  Qur'an, a surah, an ayah or a hadith, was passed to the model because only Arabic script was looked for. This
#  list may only REFUSE - it never clears anything: text it does not match still goes through the scholar gate.
import re as _re_w692
from agentic_core.api._ai_provenance import (reply_evidence as _reply_evidence)   # W727
from agentic_core.api._ai_provenance import call_evidence as _call_evidence   # W727
_NAMES_SCRIPTURE_RE = _re_w692.compile(
    r"\b(qur['’`]?an|koran|surah|surat|sura|ayah|ayat|aya|hadith|hadeeth|ahadith|sunnah|sahih|bukhari|"
    r"tirmidhi|tafsir|tafseer|the prophet said|allah says|allah said)\b", _re_w692.IGNORECASE)
_CITES_A_VERSE_RE = _re_w692.compile(r"\(\s*\d{1,3}\s*:\s*\d{1,3}\s*\)")


def _is_sacred_source(req: "TranslateRequest") -> bool:
    #  W659 - one definition of "Arabic script" for the platform (it was typed here and again where composed text
    #  is screened)
    from agentic_core.religious_domain.composed_text import ARABIC_SCRIPT_RE
    text = req.text or ""
    return (str(req.source_language or "").strip().lower() in ("arabic", "ar", "quranic arabic", "classical arabic")
            or bool(ARABIC_SCRIPT_RE.search(text))
            or bool(_NAMES_SCRIPTURE_RE.search(text)) or bool(_CITES_A_VERSE_RE.search(text)))


class TranslateRequest(BaseModel):
    text: str
    target_language: str = "English"
    source_language: str | None = None   # W633 (FU-560): undeclared, so non-Arabic text is not refused as Arabic
    preserve_tajweed: bool = True


@router.get("/translation/status")
async def translation_status():
    """W439 — every field here was a constant: pipeline "online" (probed nothing), an engine
    string describing a routing order that no longer exists (the gateway is in-house-first:
    owned local model → native floor; external is opt-in), and tajweed_preservation True as a
    capability claim nothing checks. The status is now computed: translation is AVAILABLE only
    when a model resource exists, because the deterministic floor cannot translate."""
    try:
        from agentic_core.ai.native.model_resource import local_models, external_allowed
        models = local_models()
        ext = external_allowed()
    except Exception:
        models, ext = [], False
    available = bool(models) or ext
    return {
        "translation_available": available,
        "availability_basis": (f"{len(models)} local model(s) discovered"
                               + (" + external accelerants enabled" if ext else "")
                               if available else
                               "no model resource is available — the deterministic native floor "
                               "cannot translate, so /translate refuses rather than fabricating"),
        "supported_languages": _SUPPORTED_LANGUAGES,
        "sacred_text": _SACRED_REFUSAL,      # W631 (FU-546) - said before anyone clicks, not only at refusal
        "engine": "in-house-first gateway (owned local model; external accelerants opt-in via AI_ALLOW_EXTERNAL)",
        "tajweed_note": ("no tajwid or recitation note is asked of a model: tajwid is not composed here and "
                         "recitation is never assessed (A.9.1). The request's preserve_tajweed field is accepted "
                         "and has no effect"),
        "review_note": ("a model's translation of teaching text is composed religious content: it is withheld "
                        "until a named scholar approves it, never shown with a caveat (A.12.3)"),
    }


from agentic_core.ai import data_class as _dc1754   # W1754 (M27) - NEEDS_NO_CLASS

@router.post("/translation/translate")
@_dc1754.needs_no_class          # W1754 (M27; W1508's row) - listed, with why
async def translation_translate(req: TranslateRequest,
                                user: dict | None = Depends(get_current_user)):
    #  W1975 (F05) - the reserved screen at this door, on the person's words, before anything is composed
    from agentic_core.legal import specialist as _sp1975
    _sp1975.refuse_at_door("this translation", "qep", ("the text", req.text), ("the language it is from", req.source_language), ("the language it is to", req.target_language))
    #  W631 (FU-546) - A.9.3 / A.12.1 / A.12.3: translating SACRED TEXT is not a feature waiting on a model. Arabic
    #  source text is refused unconditionally, with or without a model; translations of the Qur'an come only from
    #  licensed, sourced editions. Only non-Arabic educational text reaches the model-gated path below.
    if _is_sacred_source(req):
        from fastapi import HTTPException
        #  W795 - WHY it was refused is said when the script decided it. Urdu, Persian and other languages written in
        #  Arabic script are refused too: the script alone cannot tell teaching text from Qur'anic Arabic, and the
        #  refusal did not say so, so a person who declared Urdu read a refusal of "Arabic / Qur'anic text".
        _declared = str(req.source_language or "").strip().lower()
        _by_script = _declared not in ("", "arabic", "ar", "quranic arabic", "classical arabic")
        raise HTTPException(status_code=422, detail=_SACRED_REFUSAL + (
            f" This text was refused for its Arabic script although '{req.source_language}' was declared: text in that "
            f"script (Urdu and Persian included) is refused, because the script alone cannot tell teaching text from "
            f"Qur'anic Arabic." if _by_script else ""))
    prompt = (
        f"Translate the following from {req.source_language or 'the language it is written in'} to {req.target_language}. "   # W795 - not 'from None'
        "Preserve meaning and scholarly register"
        #  W692 - no tajwid or recitation note is asked for: not composed, not assessed (A.9.1)
        + f".\n\nText:\n{req.text}\n\nReturn only the translation."
    )
    # W439 — a translation must come from a MODEL. The deterministic native floor composes
    # structured output from the prompt itself; on faith content, presenting that scaffold as a
    # "translation" with status "translated" would be fabrication of the worst kind.
    # Refuter catch, round 2: the first version called the gateway BEFORE refusing, so the floor
    # scaffold was already written to the interaction log and AI memory by the time the 503 fired.
    # Availability is now checked FIRST — a refusal has no side effects at all.
    try:
        from agentic_core.ai.native.model_resource import local_models, external_allowed
        _available = bool(local_models()) or external_allowed()
    except Exception:
        _available = False
    if not _available:
        from fastapi import HTTPException
        raise HTTPException(status_code=503, detail=(
            "no model resource is available to translate — the deterministic native floor cannot "
            "translate and its output will not be presented as a translation. (Arabic / Qur'anic text is "
            "refused whatever model is available - this path is for non-Arabic educational text only.)"))
    # §17.5 invariant 1 (W343, FU-276) — the caller's identity reaches the memory layer, or what they asked for is stored where even they cannot recall it.
    _owner_id = user.get("username") if isinstance(user, dict) else None
    meta = await gateway.query_meta(prompt, agent="qep_translator", augment=False, owner_id=_owner_id,
                                    user_text=(req.text or None))   # W651 (FU-675)
    served_by = meta.get("served_by", "native")
    if served_by == "native":
        from fastapi import HTTPException
        raise HTTPException(status_code=503, detail=(
            "the model resource failed to serve and the deterministic floor answered instead — "
            "its output will not be presented as a translation."))
    #  W692 (A.12.3) - A MODEL'S TRANSLATION OF TEACHING TEXT IS COMPOSED RELIGIOUS CONTENT. It was returned with
    #  a caveat; a disclaimer is not a review. It passes the same gate the lessons do: shown only when a named
    #  scholar has approved THIS text, and otherwise withheld with the reason. submit_if_new, never submit - a
    #  later request for the same text must not reset an approval.
    from agentic_core.api import scholar_review as _sr
    _composed = meta.get("output") or ""
    _key = "qep_translation:" + _sr.body_hash(f"{req.target_language}|{req.text}")
    _sr.submit_if_new(_key, "qep/translation/translate", _composed, served_by=served_by,   # W796
                      reference=f"{req.source_language or 'language not stated'} to {req.target_language}")
    _published, _state, _why = _sr.published_body(_key, _composed)
    return {**_reply_evidence(served_by), 
        "source_language": req.source_language,
        "target_language": req.target_language,
        "original": req.text,
        "translation": _published,
        "served_by": served_by,
        "is_external": bool(meta.get("is_external")),
        "status": "translated" if _published is not None else "withheld",
        "review_state": _state,
        "scholar_reviewed": _state == "approved",
        "withheld_note": None if _published is not None else _why,
        "label": ("a model's translation, approved by a named scholar" if _published is not None else
                  "a model composed a translation and it is NOT shown: it awaits a named scholar's review"),
    }


# ── Cross-Domain Adaptation ───────────────────────────────────────────────────

class AdaptationRequest(BaseModel):
    pattern: str
    source_domain: str = "religion"
    target_domain: str = "science"


@router.get("/adaptation/registry")
async def adaptation_registry(user: dict | None = Depends(get_current_user)):
    #  W1712 (FU-1905) - a read writes nothing: the seeded and migrated registry is answered from memory (the store is
    #  written whole by atomic_write_json, so it is read without the lock, which would leave its lock file); the
    #  registry's own write (POST /adaptation/execute) saves the migrated form
    import copy
    registry = _load(_REGISTRY, None)
    if not isinstance(registry, list):
        registry = copy.deepcopy(_DEFAULT_ADAPTATIONS)
    registry = _registry_for(_migrate_registry(registry), user if isinstance(user, dict) else None)
    return {"adaptations": registry, "count": len(registry)}


def _registry_for(registry: list, user: dict | None) -> list:
    """G186 (FU-3517), review 1 - the platform's own seeded patterns for everyone; what a person typed as a pattern for that
    person and an administrator (it was listed to every person). One kept before, with no name on it, is an administrator's:
    whose it is is not guessed. With sign-in off, as before. The account's id is never answered."""
    from agentic_core.auth import owner_ids as _oi186
    seeded = {a["id"] for a in _DEFAULT_ADAPTATIONS}
    return [{k: v for k, v in a.items() if k not in _oi186.KEYS and k != "owner_id"} for a in registry
            if isinstance(a, dict) and (a.get("id") in seeded or _oi186.may_reach(user, a))]


def _parse_fidelity(blueprint: str):
    """Pull the model's own "Expected Fidelity" figure out of its reply, or return None.

    Took three attempts, each caught by testing rather than reasoning:
      1. allowing a bare 0 or 1 matched the "0" inside the prompt's own range hint "(0-1)" and
         returned 0.0 for a reply that said 0.72 — a worse lie than the constant it replaced;
      2. requiring a decimal then failed on that same reply, because the digits inside "(0-1)"
         break any non-digit gap between the word and the number.
    Parenthetical hints are therefore removed before matching, and only a decimal counts.
    """
    import re as _re
    if not isinstance(blueprint, str):
        return None
    cleaned = _re.sub(r"\([^)]*\)", " ", blueprint)
    m = _re.search(r"fidelity\D{0,40}(0?\.\d+|1\.0+)", cleaned, _re.I)
    if not m:
        return None
    try:
        val = float(m.group(1))
    except ValueError:
        return None
    return val if 0.0 <= val <= 1.0 else None

from agentic_core.ai import data_class as _dc1754   # W1754 (M27) - NEEDS_NO_CLASS

@router.post("/adaptation/execute")
@_dc1754.needs_no_class          # W1754 (M27; W1508's row) - listed, with why
async def adaptation_execute(req: AdaptationRequest,
                             user: dict | None = Depends(get_current_user)):
    """Adapt a learning pattern from one domain into another via the AI gateway."""
    #  W1975 (F05) - the reserved screen at this door, on the person's words, before anything is composed
    from agentic_core.legal import specialist as _sp1975
    _sp1975.refuse_at_door("this adaptation", "qep", ("the pattern", req.pattern), ("the source domain", req.source_domain), ("the target domain", req.target_domain))
    prompt = (
        f"You are the QEP Cross-Domain Adaptation engine. Adapt the pedagogical pattern "
        f"'{req.pattern}' from the '{req.source_domain}' domain into the '{req.target_domain}' "
        "domain.\n\n"
        #  W642 (FU-621) - the route KNOWS the domain it is adapting into and never told the floor, which then
        #  printed that none was declared over a request that named two
        f"Domain: {req.target_domain}\n\n"
        "## Adapted Mechanism\n## Key Adjustments\n## Expected Fidelity (0-1)"
    )
    _owner_id = user.get("username") if isinstance(user, dict) else None
    # W439 audit catch: gateway.query dropped served_by (a floor scaffold was indistinguishable
    # from a model blueprint), the entry claimed status "active" and the response "executed" when
    # nothing was adapted, activated, or installed anywhere.
    try:
        # §17.5 invariant 1 (W343, FU-276) — the caller's identity reaches the memory layer, or what they asked for is stored where even they cannot recall it.
        _owner_id = user.get("username") if isinstance(user, dict) else None
        _meta = await gateway.query_meta(prompt, agent="qep_adapter", augment=False, owner_id=_owner_id,
                                         user_text=(req.pattern or None))   # W640 - the pattern typed
        blueprint = _meta.get("output") or ""
        _served_by = _meta.get("served_by", "native")
        #  W645 (FU-621, ledger v14 R1) - A FLOOR FRAME IS NOT A BLUEPRINT. The status read
        #  "blueprint_generated" whatever had served, and the registry filed a three-heading frame as a
        #  generated blueprint. The frame is still returned and recorded - under the word for what it is.
        _bp_status = "frame_only" if (_served_by or "native") == "native" else "blueprint_generated"
    except Exception as e:
        blueprint = f"[adaptation blueprint unavailable: {e}]"
        _served_by, _bp_status = None, "error"

    with store_lock(_REGISTRY):
        registry = _migrate_registry(_load(_REGISTRY, list(_DEFAULT_ADAPTATIONS)))
        entry = {
        "id": f"ADP-{uuid.uuid4().hex[:8]}",
        "pattern": req.pattern,
        "from": req.source_domain,
        "to": req.target_domain,
        "status": _bp_status,
        #  W727 - status "error" is the path where the call raised: asked and not answered
        **_call_evidence(_served_by, failed=(_bp_status == "error")),
        "served_by": _served_by,
        # W409 — this was the literal 0.9. The prompt above explicitly asks the model for
        # "## Expected Fidelity (0-1)", and the reply was stored only as free text in `blueprint`
        # while the number was thrown away and replaced by a constant. The model was asked for the
        # exact value that was then invented over the top of it. The reply is now parsed, and when
        # it carries no usable figure the fidelity is null rather than a flattering default.
        "fidelity": _parse_fidelity(blueprint),
        "ts": time.time(),
        }
        from agentic_core.auth import owner_ids as _oi186       # G186 review 1 - whose pattern it is (_registry_for)
        registry.append({**entry, **({"owner_id": _owner_id, **_oi186.binding(_owner_id, user)} if _owner_id else {})})
        _save(_REGISTRY, registry)
    return {"adaptation": entry, "blueprint": blueprint, "status": _bp_status,
            "status_note": (("the native floor served this: a structured frame was recorded, NOT a blueprint — "
                             "no adaptation was designed; nothing was installed or activated anywhere")
                            if _bp_status == "frame_only" else
                            ("a blueprint was generated and recorded — nothing was installed or "
                             "activated anywhere; 'executed'/'active' were the old overclaims"))}


# ── Compliance ────────────────────────────────────────────────────────────────

@router.get("/compliance/audit")
async def compliance_audit():
    """Compliance summary derived from checks that can actually fail.

    W409 - this returned "compliant": True as a LITERAL that no branch could change, with two of its
    four controls hardcoded to "pass" ("Explainability (XAI) available", "Translation
    tajweed-preservation") without testing anything. A third graded adaptation fidelity against the
    constant 0.9 that the same module stamped on every adaptation, so it could only ever pass. Only
    the weight-normalisation check was real. An audit that cannot fail is not an audit, and it
    carried an audited_at timestamp and a count to make it look like one.

    The two untestable controls now report not_checked, and the verdict is computed from the
    results: any failure makes it false, and unchecked controls make it null rather than true.
    """
    registry = _migrate_registry(_load(_REGISTRY, list(_DEFAULT_ADAPTATIONS)))
    model = shared_weights()

    # only figures with provenance count — a legacy number nobody declared grades nothing
    # W444 — 'model-self-declared' must be true of the figure's source: floor-served ('native')
    # and error-path (None) entries carry no model self-assessment and grade nothing.
    graded = [a.get("fidelity") for a in registry
              if isinstance(a.get("fidelity"), (int, float))
              and a.get("served_by") not in (None, "native")]
    weights_ok = abs(sum(v for k, v in model.items() if k.endswith("_weight")) - 1.0) < 0.05

    checks = [
        {"control": "Explainability (XAI) available", "status": "not_checked",
         "reason": "No explainability check exists to run; a pass was previously asserted."},
        {"control": "Translation tajweed-preservation", "status": "not_checked",
         "reason": "No tajweed-preservation check exists to run; a pass was previously asserted."},
        {"control": "Adaptation fidelity (model self-declared) >= 0.85",
         # W439 audit catch: the graded figure is the model's OWN "Expected Fidelity" reply —
         # self-assessment, not measurement; it can satisfy the threshold but never PASS the audit
         "status": ("self_declared" if graded and all(f >= 0.85 for f in graded)
                    else "review" if graded else "not_checked"),
         "reason": (f"{len(graded)} of {len(registry)} adaptation(s) carry a model-self-declared "
                    f"expected fidelity (not independently measured)."
                    if registry else "No adaptations recorded.")},
        {"control": "Recommendation weights normalised",
         "status": "pass" if weights_ok else "review"},
    ]
    statuses = {c["status"] for c in checks}
    compliant = (False if "review" in statuses
                 else None if ("not_checked" in statuses or "self_declared" in statuses) else True)
    return {
        "compliant": compliant,
        "checks": checks,
        "audited_at": time.time(),
        "adaptations_audited": len(registry),
        "note": ("compliant is null when a control could not be checked. It is never asserted "
                 "true on the strength of controls that do not run."),
    }
