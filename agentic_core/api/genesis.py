"""
Genesis API — the unified Sovereign Journey orchestrator.

Materialises the Workstation IDBO vision as ONE progressive, intelligently-
autonomous workflow. It takes a user's raw problem and drives it through all
three phases — Conceptualisation → Design & Development → Enterprise
Commercialisation — composing the six-engine cognitive cascade, the MJM meta-
assessment, the design and business engines, and the v16-Omega constitutional
gate into a single end-to-end journey whose deliverable is the user's *own* VSB
(Virtual Sovereign Business) blueprint.

  GET  /api/v1/genesis/status    — orchestrator status + the engines it composes
  POST /api/v1/genesis/journey   — run the full Concept → Commercialisation cascade
"""
from __future__ import annotations

import uuid as _uuid        # P3.1 — the journey mints its own id; the only other alias was function-local
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Request
from agentic_core.api import _client_left as _cl2708     # W2708 - a journey stops when the person who asked has gone
from agentic_core import facts as _facts1830     # W1830 (G14; P5.10 clause 3) - one source per fact
from agentic_core.api._ai_provenance import no_reply_evidence as _no_reply_evidence   # W710
from agentic_core.api._ai_provenance import reply_evidence as _reply_evidence   # W698: the level travels with the record
from pydantic import BaseModel
from pydantic import StrictBool      # W1261 - the education tick arrives as JSON true; nothing else counts as one

from agentic_core.ai.gateway import gateway
from agentic_core.ai import data_class as _dc1242       # W1242 - the class of what the journey sends, declared
from agentic_core.auth.core import entity_owner_stamp, get_current_user, request_owner_id
from agentic_core.economy.entities import NO_COMPANY_FORMED   # W1757 (M19) - said where a form is chosen or shown
from agentic_core.api.intelligence import _ai_cognitive_prime_meta, _ai_mjm_lifecycle_meta, _usable, _selected_lenses
from agentic_core.gaas.v5 import UnifiedConstitutionalInterceptorV16Omega, UEGLogger
from agentic_core.api.vsb import _public_prose, _gate_block_reason, _gates_blocking, _LIFECYCLE_STAGE_IDS
from agentic_core.api.vsb import _operating_means
from agentic_core.api import develop_artefact as _develop
from agentic_core.taxonomy import (PRODUCT_LABELS, REALM_LABELS, normalise_product,
                                   normalise_realm, realm_directive)
from agentic_core.ai.figures_rule import SAID_TO_THE_MODEL as _FIGURES   # G155 (FU-3443): no invented figure
from agentic_core.taxonomy import is_realm as _is_realm
from agentic_core.vbs.quality import assure_delivery

router = APIRouter(prefix="/api/v1/genesis", tags=["genesis-journey"])


#  W1242 (OWNER RULING 2026-11-22) - WHAT A JOURNEY'S CALLS CARRY, DECLARED, AND WHAT STAYS ON THE PLATFORM.
#  With the Owner's external switch on and no in-house model reachable, a call is sent to an external provider only
#  when it declares a class that may leave (ai/data_class.py). A journey sends the founder's own business text with
#  the platform's prompts composed around it, which is person_entered. Three domains are kept in whatever the text
#  says, and so is a problem the religious subject screen flags (a screen that can flag, never clear): they declare
#  nothing, so their calls never go out, and the answer says why.
#  W1508 - the table is the one per-domain rule's view (ai/data_class.kept_in_domains), for a journey that carries the
#  person's own tick: religion and care, with the names a record may also carry for them (religious, health), kept in
#  whatever the text says; education is left to the tick (W1261, below)
_KEPT_IN_DOMAINS = _dc1242.kept_in_domains(confirmable=True)
#  W1261 (THE OWNER'S RULING 4 OF 2026-11-27, the Owner writing in chat "I want to go with your recommendations") -
#  EDUCATION LEAVES ONLY ON THE PERSON'S CONFIRMATION. Until that ruling education was the third domain kept in above
#  ("education material may carry children's data, which is not sent outside the platform"). Now an education journey
#  declares person_entered only when the person ticks, for that journey, the confirmation that the learners are adults
#  and no child's details were entered, and the religious-content screen flags nothing in it
#  (data_class.education_class); otherwise it declares nothing, stays on the platform and says why and how to tick it.
#  Religion and care are unchanged: kept in, whatever is ticked.
#  W1697 (FU-1996; the Owner's ruling 4 of 2026-11-27, and the Owner's decision 7 of 2026-11-28, which keeps the
#  external switch off until that row is fixed) - OUTSIDE THE KEPT DOMAINS, THE REST OF THE ONE RULE. A journey or an
#  establishment read only the table above and the religious-content screen, so a care matter or a child named in a
#  science or enterprise journey ("a fatigue study for night nurses", "a booklet for a Year 6 class") was declared
#  person_entered and could leave with the switch on. The safer reading is taken (the coordinator's call): a domain kept
#  by its own words, a child or a children's stage of education, and care or health material named in what a journey
#  sends, or in what an establishment carries beside its problem, keep it on the platform, and its answer says why
#  (data_class.why_kept: the one rule decides). An education journey reads the same through education_class.


def journey_data_class(domain: Any, problem: Any, adult_learners_confirmed: Any = False) -> Dict[str, Any]:
    """W1242 - the class a journey's calls declare, or None (nothing declared, so nothing leaves), and why.
    W1261 - an education journey reads the person's tick for this journey (JSON true only).
    W1697 (FU-1996) - outside the kept domains the rest of the one rule is read after the religious-content screen
    (data_class.why_kept): the domain by its own words, then a child or a children's stage of education, or care or
    health material, named in the problem or the domain's words."""
    d = str(domain or "").strip().lower()
    if d == "education":                 # W1261 - the Owner's ruling 4 of 2026-11-27
        return _dc1242.education_class(adult_learners_confirmed, problem, what="this journey")
    if d in _KEPT_IN_DOMAINS:
        return {"data_class": None, "may_leave": False,
                "basis": f"nothing is declared, so no call of this journey leaves the platform: its domain is {d}, "
                         f"and {_KEPT_IN_DOMAINS[d]}"}
    #  W1242c - the screen for an external call (subject_screen.screen_religious_content, its list's sources beside
    #  it): the name of God, scripture, practice and Arabic-script text, whatever the domain. It refuses nothing.
    #  The curriculum screen W1242 read here does not hold the name of God, so the Owner's own attempt of 2026-11-22
    #  was kept in only by its domain.
    from agentic_core.religious_domain.subject_screen import screen_religious_content
    _scr = screen_religious_content(problem)
    if _scr.get("flagged"):
        return {"data_class": None, "may_leave": False,
                "basis": ("nothing is declared, so no call of this journey leaves the platform: the problem "
                          + str(_scr.get("names")) + ", and religious content is not sent outside the platform")}
    #  W1697 (FU-1996) - and the rest of the one rule: a domain kept by its own words ("elderly care", "adult
    #  education"), a child or a children's stage of education, or care or health material, named in the problem or the
    #  domain's words, which the journey's prompts carry; the journey declares nothing and its answer says why
    _kept1697 = _dc1242.why_kept(d, problem, to_a_model=True)
    if _kept1697:
        return {"data_class": None, "may_leave": False,
                "basis": ("nothing is declared, so no call of this journey leaves the platform: "
                          + ("" if _kept1697["by"] == "domain" else "what the journey sends ")
                          + _kept1697["names"] + ", and " + _kept1697["why"])}
    return {"data_class": "person_entered", "may_leave": True,
            "basis": ("declared person_entered: the journey sends the founder's own business text with the "
                      "platform's own prompts composed around it. An external provider is sent it only with the "
                      "Owner's external-AI switch on, a provider's key set and no in-house model reachable, inside "
                      "the hourly cap on external calls. The religious-content screen did not flag the problem, "
                      "which is not a finding that it holds nothing religious: a screen can flag, never clear")}


def _declares_journey_class(fn):
    """W1242 - the route's calls run inside the class its request declares (journey_data_class)."""
    import functools

    @functools.wraps(fn)
    async def _inner(*args, **kwargs):
        req = kwargs.get("req", args[0] if args else None)
        #  W1261 - declared EXACTLY: a kept journey declares nothing even inside an outer caller's class
        with _dc1242.declared_exactly(journey_data_class(getattr(req, "domain", None), getattr(req, "problem", None),
                                                         getattr(req, "adult_learners_confirmed", False))["data_class"]):
            #  W1242c - and nothing is declared over an establishment whose request carries, beside its problem, what
            #  the religious-content screen flags (_CARRIED_TEXTS1242C); the mark is undone as the route returns
            _tok1242c = _dc1242._DECLARED.set(None) if _carried_flagged1242c(req) else None
            #  G40 review 1 - the route may keep its calls in once it has read the founder's evidence
            #  (_evidence_kept2327); that mark, like the class above, ends as the route returns
            _tok2327 = _dc1242._KEPT_HERE.set(_dc1242._KEPT_HERE.get())
            try:
                return await fn(*args, **kwargs)
            finally:
                _dc1242._KEPT_HERE.reset(_tok2327)
                if _tok1242c is not None:
                    _dc1242._DECLARED.reset(_tok1242c)
    return _inner


async def _within_class(agen, data_class):
    """W1242 - the establish stream's body runs after its route has returned, so its calls are declared where it
    runs. A close from another context never held the mark, so its reset is skipped there."""
    _tok = _dc1242._DECLARED.set(data_class) if data_class else None
    try:
        async for _x in agen:
            yield _x
    finally:
        if _tok is not None:
            try:
                _dc1242._DECLARED.reset(_tok)
            except ValueError:
                pass


#  W1242c - WHAT AN ESTABLISHMENT CARRIES BESIDE ITS PROBLEM. journey_data_class reads the domain and the problem. An
#  establish request also carries the founder's name, the concept, design and commercialisation, the research, the
#  operations and the chosen candidate; the establishment's own calls and the shipped body's prompts send them (the
#  website's carry the concept, vsb.generate_vsb_website), and a caller may have written any of them. When the
#  religious-content screen flags one, nothing is declared for the establishment's calls, on the blocking path and the
#  stream, and the establishment's no-model notice says why.
_CARRIED_TEXTS1242C = ("name", "concept", "design", "commercialisation", "research", "operations",
                       "selected_candidate")
#  W1508 (the gap found on 2026-11-27) - THE STAGE VERIFICATIONS ARE CARRIED TOO. A caller may supply them (W304); with no
#  journey record named they are the caller's own writing, stored on the entity as its journey's record, which the
#  entity's later calls carry, and the screen did not read them. They are read like the texts above: keys and values,
#  a framework id passed over only as a key; once the platform's own record is applied they are its record's.
_CARRIED_TEXTS1242C = _CARRIED_TEXTS1242C + ("stage_verifications",)


def _framework_ids1242c() -> frozenset:
    """W1242c - the section 11 screen's own framework ids (compliance._FRAMEWORKS), the platform's names for its
    checks; a record keys its verdicts by them."""
    try:
        from agentic_core.api.compliance import _FRAMEWORKS
        return frozenset(str(f.get("id")) for f in _FRAMEWORKS if isinstance(f, dict))
    except Exception:                              # no list read: no key is passed over
        return frozenset()


def _carried_words1242c(value: Any) -> list:
    """W1242c (its pin fix of 2026-11-27, and its review) - the words a carried field holds: a text as it is, and a
    record's keys and values. The chosen candidate is a record, and the platform's own record of a journey keys its
    section 11 screen's verdicts by framework id ("sharia_halal"); read whole, that id was taken for religious
    content, so every two-step establishment that named its journey was kept in. Only those ids are passed over, and
    only as keys: any other key is read, because a caller may have written it, and a value is always read."""
    if isinstance(value, dict):
        _ids = _framework_ids1242c()
        return [w for k, v in value.items()
                for w in (([] if str(k) in _ids else [str(k)]) + _carried_words1242c(v))]
    if isinstance(value, (list, tuple)):
        return [w for v in value for w in _carried_words1242c(v)]
    return [] if value is None or value == "" or isinstance(value, bool) else [value]


def _carried_flagged1242c(req: Any) -> Any:
    """W1242c - the screen's record when it flags what an establish request carries beside its problem, else None.
    Only an establish request is read: a journey's own calls send none of these texts. A flagged reading is kept on
    the request (2026-11-27): the route reads it before its calls, and then puts a pending stub in place of each body
    field a floor served (_resolve_body_fields), so a later reading, the notice's, would no longer see what was sent.
    A reading that flags nothing is not kept: a later one may see the journey's own record (_apply_journey_record)."""
    if not isinstance(req, EstablishRequest):
        return None
    if req.__dict__.get("_w1242c_carried"):
        return req.__dict__["_w1242c_carried"]
    scr = _carried_screened1242c(req)
    if scr:
        req.__dict__["_w1242c_carried"] = scr
    return scr


def _record_candidate1242c(req: Any) -> Any:
    """W1242c (its review of 2026-11-27) - the candidate the platform's own record of the named journey gives, as
    _apply_journey_record picks it, read without changing the request. The blocking route declares its calls before
    that record replaces the caller's candidate, so the screen reads the record's too; once the record is applied the
    request's own candidate is the record's, and nothing more is read here."""
    if req.__dict__.get("_w668_evidence_source"):
        return None
    rec = _journey_for1736(req)          # W1736 - another person's journey is read as none
    if not isinstance(rec, dict):
        return None
    cands = [c for c in (rec.get("candidates") or []) if isinstance(c, dict)]
    want = (req.selected_candidate or {}).get("id") if isinstance(req.selected_candidate, dict) else None
    return next((c for c in cands if want is not None and c.get("id") == want), cands[0] if cands else None)


def _carried_screened1242c(req: Any) -> Any:
    """W1242c - the screen's reading of what the request carries beside its problem, once (_carried_flagged1242c):
    its own texts, and the candidate the record of the journey it names gives (_record_candidate1242c)."""
    texts = [t for f in _CARRIED_TEXTS1242C for t in _carried_words1242c(getattr(req, f, None))]
    texts += _carried_words1242c(_record_candidate1242c(req))
    if not texts:
        return None
    from agentic_core.religious_domain.subject_screen import screen_religious_content
    scr = screen_religious_content(*texts)
    if scr.get("flagged"):
        return scr
    #  W1261 (the Owner's ruling 4 of 2026-11-27) - children's education stays on the platform whatever is ticked: an
    #  education establishment's other texts are read for a children's stage of education as its problem is
    #  (data_class.children_stage_named); a screen that can flag, never clear
    if str(getattr(req, "domain", "") or "").strip().lower() == "education":
        _stage1261 = _dc1242.children_stage_named(*texts)
        if _stage1261:
            return {"flagged": True, "names": f"names a children's stage of education ({_stage1261})",
                    "why": "children's education stays on the platform, whether or not the box is ticked"}
    #  W1697 (FU-1996) - and the rest of the one rule, in every domain (a kept domain declares nothing already): a child
    #  or a children's stage of education, or care or health material, named in what the request carries beside its
    #  problem keeps the establishment on the platform, and its notice says why (data_class.why_kept, with no domain:
    #  the journey's class reads the domain and the problem)
    _kept1697 = _dc1242.why_kept(None, *texts, to_a_model=True)
    if _kept1697:
        return {"flagged": True, "names": _kept1697["names"], "why": _kept1697["why"], "by": _kept1697["by"]}
    return None


def _establish_class1242c(cls: Dict[str, Any], req: Any) -> Dict[str, Any]:
    """W1242c - the class an establishment's calls declare: the journey's (its domain and problem), or nothing when
    the screen flags what else the request carries."""
    scr = _carried_flagged1242c(req) if cls.get("data_class") else None
    if not scr:
        return cls
    return {"data_class": None, "may_leave": False,
            "basis": ("nothing is declared, so no call of this establishment leaves the platform: what the request "
                      "carries beside its problem " + str(scr.get("names")) + ", and "
                      #  W1261 - the screen's own reason: religious content, or a children's stage of education
                      + str(scr.get("why") or "religious content is not sent outside the platform"))}


def _kept_in_stream1242c(stream_fn, req: Any):
    """W1242c - the establish stream's body, with nothing declared over it when the screen flags what the request
    carries beside its problem. It runs inside _within_class, which puts the journey's class in force where the
    stream runs; this mark is set inside that one and undone before it."""
    async def _kept():
        _tok = _dc1242._DECLARED.set(None) if _carried_flagged1242c(req) else None
        try:
            async for _x in stream_fn():
                yield _x
        finally:
            if _tok is not None:
                try:
                    _dc1242._DECLARED.reset(_tok)
                except ValueError:                 # a close from another context never held the mark
                    pass
            _unregistered_unsaved2089(req)         # G62 (FU-2089) - the stream's roster entry, undone if unsaved
    return _kept


def _unregistered_unsaved2089(req: Any) -> None:
    """G62 (FU-2089, P5.1) - AN ESTABLISHMENT THAT DOES NOT SAVE ITS ENTITY LEAVES NOTHING ON THE LIVING ROSTER.
    Both establish paths register the newborn on the living roster (inside enrich_vsb_entity on the stream, directly on
    the blocking path) before the plan seeding, the delivery swarm and the status derivation, and save the entity after
    them. A raise between the two (or a claim lost at the save, W1736's 409) left a roster entry naming an id with no
    entity, which the heartbeat then tended; W1736 releases the claim, so the retry made another under a new id and
    the roster held both. Each path records the id it minted on the request (_g62_vsb_id); when the establishment ends,
    however it ends, an id whose entity was not saved is taken off the roster (living_vsbs.deregister: it removes the
    roster row only, and there is no entity to delete). An id whose entity was saved is left exactly as it is. Never
    raises: a roster that cannot be written keeps the row, as before, and the heartbeat's own screen reads it."""
    vsb_id = getattr(req, "__dict__", {}).get("_g62_vsb_id") if req is not None else None
    if not vsb_id or _entity_saved1736(vsb_id):
        return
    try:
        from agentic_core.economy import living_vsbs as _lv2089
        if _lv2089.is_registered(vsb_id):
            _lv2089.deregister(vsb_id)
    except Exception:                        # noqa: BLE001 - see the docstring
        pass


def _journey_profile_kept1682(user: Any) -> Any:
    """W1682 (its second review) - why no call of a journey may leave for the saved profile of the person it runs for
    (data_class.profile_kept_in over the preamble the gateway reads for them), or None. The journey's stages name their
    owner, so the gateway reads that person's profile for each; the cognitive lenses and the MJM assessment are asked
    through intelligence._staged_query, which names none, so under sign-in they read no profile and left while the
    stages were kept, and the journey's answer said that nothing of it had. They are asked under this mark too."""
    from agentic_core.ai.user_context import load_preamble
    return _dc1242.profile_kept_in(load_preamble(user.get("username") if isinstance(user, dict) else None))


def _profile_class1682(cls: Dict[str, Any], provenance: Any) -> Dict[str, Any]:
    """W1682 - (FU-1941) THE JOURNEY'S CLASS AS ITS CALLS WERE SENT. The gateway keeps every call made with a saved
    profile the one rule flags on the platform, whatever the journey declared (data_class.profile_kept_in, kept_here),
    and the journey's stages record why (ai_provenance's profile_kept_in). So the journey's answer says that nothing of
    it left, and why, naming no word of the profile; otherwise its class is the one it declared. W1682's second
    review: only when no call of it left (ai_provenance's any_external), since that is what the answer then says."""
    why = provenance.get("profile_kept_in") if isinstance(provenance, dict) else None
    if not why or provenance.get("any_external") or not isinstance(cls, dict) or cls.get("data_class") is None:
        return cls
    return {**cls, "data_class": None, "may_leave": False, "basis": str(why)}


def _no_model_notice(provenance: Dict[str, Any], established_vsb: Any, cls: Dict[str, Any]) -> Any:
    """W1242 - WHAT THE JOURNEY SAYS WHEN NO MODEL ANSWERED ANY CALL, in plain words: that the steps wrote nothing,
    what was saved, and how a model is added. None when any call was answered by a model (or none was served)."""
    import os as _os
    sb = (provenance or {}).get("served_by") or {}
    #  W1242c - on the two-step establish the provenance is the caller's when no journey record is named, and a caller
    #  may name its one server as a string ("native"), as vbs.quality.floor_served reads it; any other shape names none
    sb = {sb: 1} if isinstance(sb, str) else (sb if isinstance(sb, dict) else {})
    if [k for k, n in sb.items() if n and k != "native"] or not sb.get("native"):
        return None
    from agentic_core.ai.native import model_resource as _mr
    _local = bool(_mr.ollama_up())
    _ext = bool(_mr.external_allowed()) and bool(_os.getenv("ANTHROPIC_API_KEY") or _os.getenv("OPENAI_API_KEY"))
    _kept = not cls.get("data_class")
    #  W2708 (an adviser demo's laptop dry run) - the local model was there but did not answer in time (a call to it
    #  ran out of time, or its runtime was too busy to list its models): "no AI model is connected" would be false
    _slow = bool((provenance or {}).get(LOCAL_SLOW2708))
    if _slow:
        said = ("The local AI model on this computer did not answer in time (it is busy or slow here), so the built-in "
                "fallback wrote these steps.")
    elif _local:
        said = ("A local AI model is running on this server, but it answered none of this journey's calls, so these "
                "steps could not write anything.")
    elif _ext and _kept:
        said = ("No AI model can be used for this journey: no local model is running, and this journey's content is "
                "not sent to the external model set up on this server. So these steps could not write anything.")
    elif _ext:
        said = ("An external AI model is set up on this server, but it answered none of this journey's calls, so "
                "these steps could not write anything.")
    else:
        said = "No AI model is connected, so these steps could not write anything."
    said += " What each step shows below is a fallback that repeats your own words under its headings."
    ev = established_vsb if isinstance(established_vsb, dict) else None
    if ev and not ev.get("error") and ev.get("vsb_id"):
        _pending = any(bool(v) for v in (ev.get("body_pending") or {}).values())
        saved = (f"What was saved: your own words, in the entity {ev['vsb_id']}, which is registered"
                 + (" with its body pending: the sections a model would write wait for one." if _pending else "."))
    elif ev and ev.get("error"):
        saved = (f"What was saved: no entity was registered ({str(ev.get('error'))[:200]}), so your words are not "
                 "kept as an enterprise.")
    else:
        saved = ("What was saved: no entity was registered, because establishing one was not asked for, so your words "
                 "are not kept as an enterprise. Establishing an entity from this journey registers one that keeps "
                 "them.")
    if _kept:
        how = ("Adding a model is the Owner's decision. A local model run on this server would be used for this "
               "journey. An external model would not: " + str(cls.get("basis") or "") + ".")
    else:
        how = ("Adding a model is the Owner's decision. A local model run on this server is used first whenever one "
               "is up. With the Owner's external-AI switch on and a provider's key set, this journey uses that "
               "provider when no local model is running, inside the hourly cap on external calls.")
    return {"said": said, "saved": saved, "how": how, "all_calls_floor_served": int(sb.get("native") or 0),
            "local_model_up": _local, "external_model_ready": _ext, "external_ai": cls}


#  W1504 (R9-07, the retest's finding 2) - A SECOND, EXPLICIT CONFIRMATION BEFORE AN ENTITY IS ESTABLISHED FROM A JOURNEY
#  NO MODEL WROTE. When every call of a journey was served by the floor, its stages are the fallback's frames around the
#  founder's own words (W1242b), and an entity established from it keeps only those words with its body pending. The
#  establishment is then made only on a second confirmation, floor_served_confirmed (JSON true only, never stored):
#  POST /establish and its stream refuse without it (409) when the platform's own record of the journey the request
#  names (W668) shows every call floor-served, and the one-call journey registers nothing without it and says why. A
#  request that names no journey the platform holds is the caller's own writing (W668): its provenance is the caller's
#  statement, and it is not asked.
FLOOR_UNCONFIRMED1504 = "floor_served_unconfirmed"


def _floor_count1504(provenance: Any) -> int:
    """W1504 - how many calls the floor served, when it served every call of the journey (what the no-model notice says
    as all_calls_floor_served), else 0. served_by is read as _no_model_notice reads it: a count map, or one server
    named as a string."""
    sb = provenance.get("served_by") if isinstance(provenance, dict) else None
    sb = {sb: 1} if isinstance(sb, str) else (sb if isinstance(sb, dict) else {})
    by_a_model = [k for k, n in sb.items() if k != "native" and n]
    try:
        floor = int(sb.get("native") or 0)
    except (TypeError, ValueError):
        return 0
    return floor if floor > 0 and not by_a_model else 0


def _floor_refusal1504(n: int) -> Dict[str, Any]:
    """W1504 - what an establishment that was not confirmed is answered, in plain words first."""
    return {"error": FLOOR_UNCONFIRMED1504,
            "message": (f"Not established: no AI model wrote any of this journey. All {n} of its calls were answered by "
                        "the fallback, which repeats your own words under its headings, so an entity established from "
                        "it keeps only your own words, and the sections a model would write wait for one. To establish "
                        "it anyway, confirm that this is what you want and ask again."),
            "all_calls_floor_served": n, "confirm_with": "floor_served_confirmed"}


def _refuse_unconfirmed_floor1504(req: Any) -> None:
    """W1504 - the two-step establishment of a journey whose every call the floor served, without the second
    confirmation, is refused here, before anything is written. Read from the platform's own record of that journey
    (W668), after _apply_journey_record has found it."""
    if getattr(req, "floor_served_confirmed", False) is True:
        return
    if (req.__dict__.get("_w668_evidence_source") or {}).get("source") != "journey_record":
        return
    n = _floor_count1504((_journey_for1736(req) or {}).get("ai_provenance"))   # W1736 - this caller's record only
    if n:
        raise HTTPException(status_code=409, detail=_floor_refusal1504(n))


def _score_candidate(text: str, sections: List[str]) -> Dict[str, float]:
    """§4.5 — score a candidate solution on REAL MEASURED proxies (honest, never fabricated): section
    coverage, specificity (detail density), and structure. Returns 0–1 sub-scores + a weighted composite."""
    t = text or ""
    low = t.lower()
    coverage = round(sum(1 for s in sections if s.lower() in low) / max(1, len(sections)), 3)
    specificity = round(min(1.0, len(t.strip()) / 2800.0), 3)              # detail density (range to discriminate)
    structure = round(min(1.0, t.count("##") / max(1, len(sections))), 3)  # uses the requested structure
    score = round(0.30 * coverage + 0.50 * specificity + 0.20 * structure, 3)
    return {"coverage": coverage, "specificity": specificity, "structure": structure, "score": score}


# §4.5 (W419) — the five criteria the spec names for candidate selection, and their honest status.
# TWO are measurable today from one deterministic call (screen_compliance: regex rules + engines,
# ~0.15 ms warm, zero model calls). THREE are not measurable at selection time and are DECLARED
# rather than proxied — inventing a proxy for them is the exact failure §4.5 already committed.
_CAND_MEASURED = {
    "compliance": "screen_compliance frameworks sharia_halal · uk_legal · regulatory",
    "safety": "screen_compliance frameworks ehs · ethical · sharia_halal",
}
_CAND_UNMEASURED = {
    "effectiveness": "needs outcome data that does not exist at selection time",
    "efficiency": "no in-house instrument",
    "commercial viability": "no in-house instrument",
}
_VERDICT_SCORE = {"pass": 1.0, "review": 0.5, "fail": 0.0}
# IMPORTED from agentic_core.vbs.quality so §10 and §4.5 cannot drift apart — it had been the same
# tuple written twice in two files, which is how two surfaces come to disagree (W475).
from agentic_core.vbs.quality import SAFETY_FRAMEWORKS as _SAFETY_FRAMEWORKS


def _screen_candidate(text: str) -> Dict[str, Any]:
    """§4.5 + §11 — run the deterministic compliance screen over ONE candidate and reduce it to the
    two criteria the spec names that are genuinely measurable here. Never raises: a screen fault
    leaves both criteria unmeasured and says so, rather than silently scoring the candidate 0 (which
    would disqualify a good candidate for an infrastructure hiccup)."""
    try:
        from agentic_core.api.compliance import screen_compliance
        s = screen_compliance(text or "")
    except Exception as exc:  # noqa: BLE001 — a screen fault must not decide a ranking
        #  FU-463 — SHAPE-COMPLETE. This path carried five keys and the normal one seven, so a caller
        #  reading `overall` or `compliance_covered` got undefined exactly when the screen had faulted —
        #  the moment it most needs to know. `*_covered` is None rather than [] on purpose: [] asserts
        #  "no framework covered this subject", and a screen that raised did not establish that.
        #  `verdicts` stays {} rather than becoming None because existing readers iterate it; `screen_error`
        #  being non-None is what tells a reader the rest of this reading is unknown.
        return {"screen_error": str(exc), "verdicts": {}, "overall": None,
                "compliance": None, "compliance_covered": None,
                "safety": None, "safety_covered": None, "disqualified": False}
    verdicts = {v.get("framework"): v.get("status") for v in (s.get("verdicts") or [])}
    # W455 — a row that says 'review — no engine covers this area' (coverage 'none') is not a finding
    # against the candidate; it is the screen saying it could not read this subject. It neither
    # scores nor penalises. A review WITH coverage (a matched trigger) still counts.
    # W483 — 'covered' is the screen's OWN rule (coverage 'engine' and a status that can carry a
    # verdict). It used to be "coverage != 'none'", which counted a keyword screen that matched
    # nothing as having read the subject and scored it 1.0.
    from agentic_core.api.compliance import assessed as _assessed
    _covered = {v.get("framework") for v in (s.get("verdicts") or []) if _assessed(v)}
    comp = [_VERDICT_SCORE.get(v, 0.5) for f, v in verdicts.items() if f not in _SAFETY_FRAMEWORKS and f in _covered]
    safe = [_VERDICT_SCORE.get(verdicts[f], 0.5) for f in _SAFETY_FRAMEWORKS if f in verdicts and f in _covered]
    return {
        #  FU-463 — present and None on the path that did NOT fault, so the key set does not change with
        #  the branch. A reader checks `screen_error` first and the rest of the reading is then meaningful.
        "screen_error": None,
        "verdicts": verdicts,
        "overall": s.get("overall"),
        # W455 (refuter F5) — the score names WHICH frameworks read the subject; a 1.0 built on one
        # keyword screen is not the same claim as a 1.0 across three, and the reader can see that
        "compliance": round(sum(comp) / len(comp), 3) if comp else None,
        "compliance_covered": sorted(f for f in verdicts if f not in _SAFETY_FRAMEWORKS and f in _covered),
        "safety": round(sum(safe) / len(safe), 3) if safe else None,
        "safety_covered": sorted(f for f in _SAFETY_FRAMEWORKS if f in verdicts and f in _covered),
        # VETO: a candidate the §11 screen fails cannot be selected, whatever its prose scores.
        "disqualified": s.get("overall") == "fail",
    }


def _ev2327_block(got: Dict[str, Any]) -> str:
    from agentic_core.science import genesis_reads as _gr2327
    return _gr2327.prompt_block(got)


def research_basis(served_by: Any) -> str:
    """W2300 (SC01, P10.1 cl 5) - what Genesis's stage 3 (Innovate & Research) is, by who served it. The stage asks for
    the "best and latest" approaches; nothing is retrieved for it and no date bounds what it may draw on, so its
    "latest" is the composer's own word. A failed call composed nothing, and says so."""
    sb = str(served_by or "").strip()
    if sb == "failed":
        return ("not composed: the stage's call failed, so nothing was retrieved or written for it; no evidence "
                "cutoff applies")
    from agentic_core.api._ai_provenance import is_floor_served as _floor2300
    if _floor2300(sb):
        return (f"composed by the native floor ({sb or 'native'}), not by a model, with no retrieval; no evidence "
                f"cutoff; 'latest' is a heading the stage asks for, not a date anything was checked against")
    return (f"composed by {sb} with no retrieval; no evidence cutoff; 'latest' is the model's own word, not a date "
            f"anything was checked against")


def _verify_stage(text: str, sections: List[str], floor_served: bool = False) -> Dict[str, Any]:
    """§5 — verify/validate a single journey stage on REAL MEASURED proxies (section coverage · specificity ·
    structure). Honest: a measured quality check, never fabricated. `verified` = composite score ≥ 0.5 AND at
    least two-thirds of the stage's expected sections present.

    §10 (W436, v10 item 1c) — a FLOOR-SERVED stage returns `verified: None`, not True. The v10
    assessment proved these instruments cannot fail on floor output: engine.py:153 builds the reply
    out of the caller's OWN requested headings, and this function then measures coverage as the
    fraction of those same headings present (always 1.0) and structure as count('##')/len(sections)
    (always ≥1.0) — with both at 1.0 the composite floor is 0.50, exactly the `verified` threshold.
    Only a gateway exception could flip it false. Reporting `verified: true` on a check that cannot
    fail is a certification nothing earned. The proxy scores are still returned — they are real
    measurements of the text — but they are not evidence of quality, and the record says so.
    """
    m = _score_candidate(text or "", sections)
    present = sum(1 for s in sections if s.lower() in (text or "").lower())
    m["sections_present"] = f"{present}/{len(sections)}"
    #  W800 (FU-981, ledger v17 R2[1]) - SAID AS A FLAG, so a page can follow it without reading the basis text
    m["floor_served"] = bool(floor_served)
    if floor_served:
        m["verified"] = None
        m["basis"] = ("not assessable — floor-served: the deterministic floor emits the requested "
                      "headings, so the coverage/structure proxies cannot fail by construction")
    else:
        m["verified"] = bool(m["score"] >= 0.5 and present * 3 >= len(sections) * 2)
        m["basis"] = "coverage/specificity/structure proxies over model-served text"
    return m

# Shares the same UEG audit log as the constitutional engine, so journeys are
# recorded in the one tamper-evident governance trail.
_UEG = UEGLogger()
_GOV = UnifiedConstitutionalInterceptorV16Omega("genesis-node", _UEG)


class JourneyRequest(BaseModel):
    problem: str
    domain: str = "enterprise"
    realm: str = "enterprise"   # canonical: agentic_core.taxonomy.REALMS (§17.1, W311)
    #  R4 (Owner ruling 2026-10-05b) — §17.1's THIRD AXIS reaches the journey. The grid is 4 Realms × 6
    #  Domains × 4 Products and the Products axis had no code realisation at all: no constant, nothing
    #  feeding Genesis. The 96-cell picker is deferred by the same ruling; what is built is the axis
    #  itself, so a journey RECORDS which product shape was asked for instead of the dimension being
    #  absent. Canonical: agentic_core.taxonomy.PRODUCTS.
    product: str = "reactor"
    establish: bool = False     # §4→§5 — culminate the journey by ESTABLISHING the living VSB IDBO enterprise
    name: str = ""              # optional name for the established VSB
    review_gates: list = []     # W452 — Mode 3 gates set AT BIRTH (stage ids); a gated stage holds the birth-ship
    entity_type: str = "waqf_ltd_hybrid"   # legal/economic form when establishing
    # §4 (W302) — the one continuous workflow ships the newborn's WHOLE living body at birth
    ship_output: bool = True
    #  W1261 - the person's confirmation, for THIS journey, that the learners are adults and no child's details were
    #  entered (components/AdultLearnersConfirm.tsx); read only for the education domain, and never stored
    adult_learners_confirmed: StrictBool = False
    #  W1504 - the person's second confirmation that an entity is to be established from THIS journey although no model
    #  wrote any of it; read only when every call was served by the floor, and never stored
    floor_served_confirmed: StrictBool = False
    #  W2327 (SC15, P10.24 cl 1; G40) - ONE enquiry (enq-) or dossier (dos-) id of the founder's own, read for stage 3
    #  in ONE scope: evidence_vsb_id names one of the founder's entities, or none for their own records. Never a run.
    evidence_id: str = ""
    evidence_vsb_id: str | None = None


NO_EVIDENCE_RECORD = "no enquiry or dossier of that id"


def _evidence2327(req, user) -> Dict[str, Any] | None:
    """W2327 (SC15, P10.24 cl 1) - the founder's own enquiry or dossier, read before anything is composed: its verified
    list, cited sentences and evidence cutoff (agentic_core/science/genesis_reads.py: one scope, never the library,
    never another person's or entity's, screened first). None without an id; 404 (one answer) for an id this caller
    cannot reach; 422 for a run or another record; 503 while the hazard screen is not configured."""
    eid = str(getattr(req, "evidence_id", "") or "").strip()
    scope = getattr(req, "evidence_vsb_id", None) or None
    if not eid and scope is None:
        return None
    from agentic_core.auth import core as _c2327, owner_ids as _o2327
    from agentic_core.science import evidence as _ev2327, genesis_reads as _gr2327, hazard as _hz2327
    owner = None
    if _c2327.auth_enabled():
        owner = _o2327.account_id_of(user if isinstance(user, dict) else None)
        if not owner:
            raise HTTPException(status_code=401, detail="sign in to give Genesis your own evidence")
    try:
        if not eid:                   # a scope alone: another's entity is the unknown id's 404 first, then refused
            _ev2327.check_scope(owner, scope)
            raise _gr2327.Refused("a scope names where an evidence_id is read: give the enquiry or dossier id too")
        return _gr2327.read(owner, scope, eid)
    except _ev2327.Unknown:
        raise HTTPException(status_code=404, detail=NO_EVIDENCE_RECORD) from None
    except (_gr2327.Refused, _ev2327.Refused, ValueError) as exc:
        said = str(exc)
        if said == _hz2327.NOT_CONFIGURED:
            raise HTTPException(status_code=503, detail=said) from None
        raise HTTPException(status_code=422, detail=said) from None


def _evidence_kept2327(got: Dict[str, Any]) -> str | None:
    """G40 review 1 - WHAT THE FOUNDER'S EVIDENCE CARRIES, READ BY THE ONE RULE. Stage 3's prompt carries the evidence's
    words (its question or title, the references' titles and levels, the cited sentences), so the rule reads them as it
    reads the problem (data_class.why_kept), with the domain of the entity whose scope they were read in: care or
    health material, a child, religious content, or a kept entity domain keeps the journey's calls on the platform.
    An entity that cannot be read, or a rule that cannot run, keeps them too. None when the rule lets them go."""
    head = "nothing is declared, so no call of this journey leaves the platform: the evidence it carries "
    try:
        from agentic_core.science import genesis_reads as _gr
        texts = _gr._texts(got)
        dom = ""
        if got.get("scope"):
            from agentic_core.api.vsb import _load_vsb as _lv2327
            ent = _lv2327(str(got["scope"]))
            if not isinstance(ent, dict):
                return head + "was read in an entity that could not be read now, and what is not read is not sent"
            dom = str(ent.get("domain") or "")
        k = _dc1242.why_kept(dom, *texts, to_a_model=True)
    except Exception as exc:                                       # noqa: BLE001 - the rule not read keeps it in
        return head + f"could not be read by the one rule ({type(exc).__name__}), and what is not read is not sent"
    if not k:
        return None
    return head + ("was read in an entity whose " + k["names"].removeprefix("its ") if k["by"] == "domain"
                   else k["names"]) + ", and " + k["why"]


def _evidence_class2327(cls: Dict[str, Any], kept: str | None) -> Dict[str, Any]:
    """G40 review 1 - the journey's class as its calls were sent, once its evidence kept them on the platform."""
    if not kept or not isinstance(cls, dict) or cls.get("data_class") is None:
        return cls
    return {**cls, "data_class": None, "may_leave": False, "basis": kept}


async def _q_meta(prompt: str, agent: str, user_text: str | None = None) -> tuple:
    """W506 (P2.2) - the PROVENANCE form. `query` returns bare text, so every caller of this helper
    dropped which resource served it. P2.2 requires that no bare text-only gateway call remains in
    agentic_core/api. `augment=False` is STATED rather than inherited: a repo-wide guard requires it at
    every call site, because W489 found 29 callers that had inherited recall and prepended another
    request's content as analysis of their own subject.
    """
    try:
        # W332 — journey copy persists and ships, so it carries no cross-request recall
        r = await gateway.query_meta(prompt, agent=agent, augment=False, user_text=user_text)   # W651 (FU-675)
        return r.get("output", ""), r.get("served_by"), bool(r.get("is_external"))
    except Exception as e:
        return f"[AI unavailable: {e}]", None, False


async def _q(prompt: str, agent: str, user_text: str | None = None) -> str:
    """Text only, never raises. Delegates to `_q_meta`."""
    try:
        return (await _q_meta(prompt, agent, user_text=user_text))[0]
    except Exception as e:
        return f"[{agent} unavailable: {e}]"


@router.get("/price")
async def genesis_price(non_distributing: bool = False):
    """What generating an entity costs, and what is charged now: nothing (OWNER RULING 2026-10-13). It states;
    it posts nothing and calls no payment provider. W1781: a refused price catalogue answers 503 with its reasons,
    never a defaulted price."""
    from agentic_core.economy import price_catalogue as _pc
    from agentic_core.economy.generation_price import statement
    try:
        return statement(non_distributing=non_distributing)
    except _pc.CatalogueRefused as e:
        raise HTTPException(status_code=503, detail=e.said())


#  W2708 - the journey's provenance says so when the local model was there but did not answer in time
LOCAL_SLOW2708 = "local_model_did_not_answer_in_time"


@router.get("/status")
async def genesis_status():
    return {
        #  W2708 - how many model calls that stop when the person who asked leaves are running now (the demo autopilot
        #  waits for 0 after it stops a live step)
        "model_calls_running": max(0, int(_cl2708.RUNNING["n"])),
        "model_calls_running_basis": _cl2708.BASIS,
        "orchestrator": "Sovereign Journey (Genesis)",
        "phases": ["Conceptualisation", "Design & Development", "Enterprise Commercialisation"],
        "composes": [
            # W479 — what the journey calls: the lenses and MJM are one gateway prompt each; its design and
            # commercialisation are its own gateway stages (it never calls the DDPIE or BDP pipelines).
            "cognitive lenses (one prompt headed by 6: Inkashaf/Samajh/Soch/Aqal/Hoshiyari/Iman)",
            "MJM (one prompt: Mushahida/Jaiza/Muaina)",
            "journey stages (concept, research, candidates, design, operations, commercialisation)",
            "gaas.v5 constitutional gate", "VSB blueprint",
        ],
        "deliverable": "The user's own VSB IDBO — Concept → Commercialisation",
        "governance": _GOV.circuit_breaker.state(),
    }


def _bar_attestations(candidates: List[Dict[str, Any]], stage_5: Dict[str, Any], winner: Dict[str, Any],
                      realm: str, domain: str, stage_verifications: Dict[str, Any],
                      stages_verified: int, chosen: "set | None" = None) -> "tuple[Dict[str, str], Dict[str, str]]":
    """§10 (W419 → W449, ledger 3.11) — the journey's bar attestations, DERIVED from this run, and the
    criteria it DECLINES to attest, each with the reason. Returns (evidence, withheld).

    W419 made each attestation name its real output. It still attested "modelled" and "ranked"
    unconditionally and "simulated" on length alone — so a run whose three candidates were
    byte-identical and whose ranking was a tie resolved by list order sealed "modelled · simulated ·
    ranked: met" into the QMS record while its own basis text said "NOT by evidence". A ranking
    that carried no information is not a ranking; three copies of one text are not three
    candidates; identical twin outputs are not a simulation of alternatives. Each is now WITHHELD
    with its reason rather than attested. Unit-testable both ways (W419-style)."""
    import hashlib as _hl
    ev: Dict[str, str] = {}
    wh: Dict[str, str] = {}
    n = len(candidates)
    _tied = bool((stage_5.get("tie") or {}).get("detected"))
    _distinct = int(stage_5.get("candidates_distinct") or (n if n else 0))
    #  W617 (FU-479, M2 v8 R1.6) — CATEGORISED IS ATTESTED ONLY FROM A CHOICE. Both axes default to
    #  'enterprise', so a journey nobody categorised attested "categorised: met" from the request's own
    #  defaults, and the record called the platform reading its defaults "caller evidence". `chosen` is the
    #  set of fields the caller actually sent; a default is withheld with that reason.
    _chosen = {"realm", "domain"} if chosen is None else set(chosen)
    _defaulted = [ax for ax in ("realm", "domain") if ax not in _chosen]
    if "realm" in _chosen and not _is_realm(realm):
        #  W655 (R5.0) - a value outside the four realms categorises nothing, whoever sent it
        wh["categorised"] = (f"the realm sent ('{str(realm)[:40]}') is not one of the four realms, so nothing "
                             f"was categorised and the run used the default")
    elif _defaulted:
        wh["categorised"] = (f"the {' and '.join(_defaulted)} {'were' if len(_defaulted) > 1 else 'was'} not "
                             f"chosen - the request's default ('enterprise') was used, and a default is not a "
                             f"categorisation anyone made")
    else:
        ev["categorised"] = f"realm '{realm}' × domain '{domain}' categorisation, both chosen by the caller"
    if n > 1 and _distinct > 1:
        ev["modelled"] = (f"stage 5 modelled {n} candidates ({_distinct} distinct); form scores "
                          + " · ".join(f"{c['id']}={c.get('modelled_score')}" for c in candidates))
    elif n > 1:
        wh["modelled"] = (f"candidates_distinct={_distinct} of {n} — one text modelled {n} times is "
                          f"not {n} candidates modelled")
    else:
        wh["modelled"] = "a single candidate is not a comparison"
    _sim_lengths = [len(c.get("simulation") or "") for c in candidates]
    _sim_digests = {_hl.md5((c.get("simulation") or "").encode("utf-8")).hexdigest() for c in candidates}
    _short = sum(1 for l in _sim_lengths if l < 200)
    if candidates and _short == 0 and (len(_sim_digests) > 1 or n == 1):
        ev["simulated"] = (
            f"digital-twin forward-simulation returned {min(_sim_lengths)}-{max(_sim_lengths)} chars "
            f"per candidate ({len(_sim_digests)} distinct outputs); twin scores "
            + " · ".join(f"{c['id']}={c.get('simulation_score')}" for c in candidates))
    elif candidates and _short:
        wh["simulated"] = f"twin output below 200 chars for {_short} of {n} candidates"
    elif candidates:
        wh["simulated"] = (f"the twin returned one identical output for all {n} candidates — "
                           f"nothing was simulated apart")
    if n > 1 and _distinct > 1 and not _tied:
        ev["ranked"] = stage_5.get("selection_basis") or "ranked on measured evidence"
        ev["optimised"] = (
            f"selected {winner['id']} at {winner['score']} over "
            + " · ".join(f"{c['id']}={c['score']}" for c in candidates if c["id"] != winner["id"])
            + f" ({winner.get('score_basis')})")
    else:
        _why = (stage_5.get("selection_basis") if _tied else
                f"candidates_distinct={_distinct} — identical candidates cannot be ranked" if n > 1 else
                "a single candidate is not ranked")
        wh["ranked"] = str(_why)[:200]
        wh["optimised"] = "selection did not discriminate — " + str(_why)[:160]
    if stage_verifications and stages_verified == len(stage_verifications):
        ev["tested"] = (f"all {stages_verified}/{len(stage_verifications)} stages verified: "
                        + " · ".join(f"{k}={v['sections_present']}" for k, v in stage_verifications.items()))
        ev["validated"] = ("every stage validated against its declared section structure: "
                           + " · ".join(f"{k}={v['score']}" for k, v in stage_verifications.items()))
    return ev, wh


def _ship_refused(exc: "HTTPException") -> dict:
    """W650 (FU-687, Owner ruling 2026-10-10) - what establishment reports when its birth ship is REFUSED.

    The entity is registered and screened before it ships. When that first screen fails, the ship refuses
    (409, compliance_fail_hold). It was caught by a generic handler that kept the first 160 characters of the
    exception's repr; the founder is told plainly instead: not shipped, why, and which frameworks failed."""
    d = exc.detail if isinstance(getattr(exc, "detail", None), dict) else {}
    if d.get("error") == "compliance_fail_hold":
        return {"shipped": False, "refused": "compliance hold",
                "failed_frameworks": list(d.get("failed_frameworks") or []),
                "reason": str(d.get("note") or "the entity's latest §11 screen is 'fail', so its body is not shipped")}
    return {"shipped": False, "error": str(getattr(exc, "detail", exc))[:160]}


def _deliverable_line(entity: dict) -> str:
    """W631 (FU-552) - what establishment produced, from the entity's DERIVED status, not a fixed claim that a
    'Living Enterprise ... generated, governed' exists while the status reads 'registered - not operating'."""
    st = str(entity.get("status") or "status not derived")
    if st == "operating":
        return "VSB IDBO entity established and operating — persisted"
    return f"VSB IDBO entity registered and persisted — {st}; it is not yet a living, operating enterprise"


def _problem_detail(problem: str, limit: int = 3000) -> str:
    """W627 (FU-519) - the part of a problem after its first line, blank lines folded, for a DOCUMENT block."""
    lines = (problem or "").strip().splitlines()
    rest = [l.rstrip() for l in lines[1:] if l.strip()]
    return "\n".join(rest)[:limit]


def _screen1744(req) -> None:
    """W1744 (M18; FU-1906 part b) - the journey's and an establishment's own words, read before anything is composed
    or stored: the problem, the name, the domain and the realm (not the stages a journey composed)."""
    from agentic_core.legal import specialist as _sp1744
    _sp1744.refuse_at_door("this journey", "genesis", ("the problem", getattr(req, "problem", "")),
                           ("the name", getattr(req, "name", "")), ("the domain", getattr(req, "domain", "")),
                           ("the realm", getattr(req, "realm", "")))


@router.post("/journey")
@_declares_journey_class                  # W1242 - its calls carry the class the request declares
@_cl2708.stops_when_left                  # W2708 - the person who asked has gone: an empty 499, nothing more is asked
async def genesis_journey(req: JourneyRequest, request: Request = None,
                          user: dict | None = Depends(get_current_user)):
    """Run the full intelligently-autonomous Concept → Commercialisation cascade.

    W2708 (an adviser demo's laptop dry run: a live journey ran past 600 s after the person had moved on, and kept the
    server and the model busy) - every model call of the journey goes through _client_left.while_connected: when the
    request's connection closes, the call it is waiting on is cancelled and no next stage starts."""
    from agentic_core.ai.native import model_resource as _mr2708
    import time as _time2708
    _t0_2708 = _time2708.monotonic()
    #  W1744 (M18; FU-1906 part b) - THE SCREEN AT THIS DOOR, before anything is composed or stored
    _screen1744(req)
    #  W2327 (SC15, P10.24 cl 1) - the founder's own evidence for stage 3, read (and refused) before anything is composed
    _ev2327 = _evidence2327(req, user)
    #  G40 review 1 - and read by the one rule: evidence it keeps keeps every call of this journey on the platform (the
    #  decorator undoes both marks as the route returns)
    _kept2327 = _evidence_kept2327(_ev2327) if _ev2327 else None
    if _kept2327:
        _dc1242._DECLARED.set(None)
        _dc1242._KEPT_HERE.set(_kept2327)

    # In-house-first AI with provenance: the synthesis stages record which OWNED resource
    # served them (this local _q shadows the module helper for the journey's stages).
    provenance: Dict[str, Any] = {"posture": "in-house-first", "served_by": {}, "any_external": False, **_reply_evidence()}

    # §17.1 (W427) — REALM REACHES THE PROMPT. Until now `req.realm` was validated, stored on the
    # entity, echoed in the response and named in an evidence string — and appeared in NONE of the
    # eight stage prompts, so a scholar and a commercial operator received identical output. This
    # closure is the single seam every stage passes through, so prefixing here reaches all of them.
    # Imperative directive, never a persona: engine.py:90 takes the FIRST "You are/As a" match, so a
    # persona sentence prepended here would REPLACE the caller's own role (verified: it rewrites
    # "IDBO Conceptualisation engine" to "scholarly reviewer").
    # §4 (W434) — THE PROBLEM TRAVELS WITH EVERY STAGE, not just the first. Each stage was chained
    # only the PREVIOUS stage's text, truncated: stage 7 receives `Design: {design[:800]}` and
    # nothing else, so the user's actual subject was never restated after phase 1. Measured after
    # the scrub fix alone, operations still carried ZERO terms from the user's problem — scrubbing
    # stopped the engine's banner becoming the subject, but nothing put the real subject back.
    # Stated as a labelled field so the owned floor reads it as one (engine.py:81).
    _realm_prefix = (f"{realm_directive(req.realm)}\n"
                     f"Realm: {REALM_LABELS.get(normalise_realm(req.realm), 'Enterprise')}\n"
                     f"Problem: {(req.problem or '').strip()[:400]}\n"
                     #  W627 (FU-519) - everything after the problem's first line (an attached survey, the
                     #  Offering-1 bridge) rode only inside a 400-character cut and the floor reads one line
                     #  of a field, so no stage carried any of it. It travels as a DOCUMENT block, blank
                     #  lines folded so the block reads as one.
                     + (f"DOCUMENT:\n{_detail}\n" if (_detail := _problem_detail(req.problem)) else "")
                     + "\n")

    #  P3.1 — the journey's own id. The §4.6 artefact is stored under it, so a reader can fetch the
    #  bill of materials this journey produced; an artefact nobody can look up does not satisfy
    #  "the artefact EXISTS in a store".
    journey_id = f"jny-{_uuid.uuid4().hex[:12]}"

    async def _q(prompt: str, agent: str) -> str:  # noqa: F811 — local, provenance-aware
        try:
            # W332 — journey stages persist into the entity/plan and can ship: no cross-request recall
            # §17.5 invariant 1 (W343, FU-276) — the caller's identity reaches the memory layer, or what they asked for is stored where even they cannot recall it.
            _owner_id = user.get("username") if isinstance(user, dict) else None
            res = await _cl2708.while_connected(request, gateway.query_meta(   # W2708 - stops when the person has gone
                _realm_prefix + prompt, agent=agent, augment=False, owner_id=_owner_id,
                user_text=(req.problem or None)))   # W640 - the person's own words
            sb = res.get("served_by", "native")
            if sb == "native" and _mr2708.local_slow_since(_t0_2708):   # W2708 - there, but not in time
                provenance[LOCAL_SLOW2708] = True
            provenance["served_by"][sb] = provenance["served_by"].get(sb, 0) + 1
            # §5 × §10 (W436, v10 item 1c) — WHO served each stage is recorded BY AGENT, because the
            # verification step needs it: a floor-served stage cannot be honestly "verified" (the
            # floor emits the caller's own requested headings, so the coverage/structure proxies
            # cannot fail by construction). Aggregate counts cannot answer "was THIS stage floor-
            # served"; this map can.
            provenance.setdefault("served_by_agent", {})[agent] = sb
            provenance["any_external"] = provenance["any_external"] or bool(res.get("is_external"))
            #  W1682 - (FU-1941) the saved profile the one rule flagged kept this stage's call on the platform: the
            #  journey's ai_provenance says why, as the gateway's answer did, naming no word of the profile
            if res.get("profile_kept_in"):
                provenance["profile_kept_in"] = res["profile_kept_in"]
            # §4 (W434) — SCRUB BEFORE CHAINING. The owned floor prepends its provenance banner to
            # every completion (engine.py:163), and engine.py:81 `_field` takes the first line after
            # a label as that field's subject. Each stage is interpolated into the next as
            # "Concept: …" / "Design: …", so the banner became the SUBJECT of everything downstream:
            # measured on a live journey, stages 2, 4 and 5 contained ZERO terms from the user's own
            # problem while stage 1 contained 68. A beekeeper asking about varroa mites received a
            # Design, Operations and Commercialisation plan about Workstation's own engine — and
            # GenesisJourney.tsx:198-204 builds the EXPORTED document out of exactly these strings.
            #
            # `_public_prose` already existed for this defect (W376 found it on the app path, "by
            # opening a generated app and LOOKING at it: every automated check passed, because the
            # files served 200 with real bytes"). It was simply never applied here. Scrubbing at the
            # single point every stage passes through fixes the chaining, the response and the
            # export together. Provenance is not lost: it is reported in `ai_provenance`/`served_by`,
            # which is where a machine-readable claim belongs rather than inside shipped prose.
            return _public_prose(res.get("output", ""))
        except Exception as e:
            # W479 (refutation 3/4) — counted, and recorded per agent, so a journey whose calls failed is never
            # recorded as served and a failed stage is never read as floor- or model-served
            provenance["failed_calls"] = provenance.get("failed_calls", 0) + 1
            provenance.setdefault("served_by_agent", {})[agent] = "failed"
            return f"[{agent} unavailable: {e}]"

    # ── Phase 1 — Conceptualisation (understand → analyse → optimal concept) ──
    try:
        # W434 — these two bypass the local `_q` closure (they are shared helpers in
        # api/intelligence.py), so they get neither the realm/problem prefix nor the scrub. They are
        # stored in phase_1_conceptualisation and therefore SHIP, so the banner reached the response
        # through them even after every _q stage was clean. Scrub at the point they are captured.
        # W479 (FU-121 refutation 2) — the _meta forms: both calls are COUNTED in ai_provenance like every
        # _q stage (they were missing from it), and a failed call's text never feeds the concept prompt.
        #  W1682 (its second review) - (FU-1941) this call names no owner, so under sign-in the gateway reads no profile
        #  for it: it is asked under the mark of the profile of the person the journey runs for, as its stages are
        with _dc1242.kept_here(_journey_profile_kept1682(user)):
            cognitive, _p_cog = await _cl2708.while_connected(request, _ai_cognitive_prime_meta(req.problem, req.domain))
        cognitive = _public_prose(cognitive)
    except Exception as e:
        cognitive, _p_cog = f"[Cognitive lenses did not run — {e}]", {**_no_reply_evidence(), "served_by": None, "is_external": False, "failed": True}
    try:
        with _dc1242.kept_here(_journey_profile_kept1682(user)):     # W1682 (its second review) - and this one
            mjm, _p_mjm = await _cl2708.while_connected(request, _ai_mjm_lifecycle_meta(req.problem, req.domain,
                                                                                         _usable(cognitive, _p_cog)))
        mjm = _public_prose(mjm)
    except Exception as e:
        mjm, _p_mjm = f"[MJM assessment did not run — {e}]", {**_no_reply_evidence(), "served_by": None, "is_external": False, "failed": True}
    # (refutation 4 — the invariant) `served_by` counts EVERY served call (what served this journey, shown on its
    # page); `body_served_by` (built at the end, from served_by_agent) holds only the servers of the text a gate
    # certifies. The gates read the body map, so no call outside the body (lens, MJM, candidates, twin) can make
    # floor-served body text assessable.
    for _agent, _pv in (("cognitive_cascade_ai", _p_cog), ("mjm_orchestrator_ai", _p_mjm)):
        provenance.setdefault("served_by_agent", {})[_agent] = (
            "failed" if _pv.get("failed") else (_pv.get("served_by") or "native"))
        provenance["any_external"] = provenance["any_external"] or bool(_pv.get("is_external"))
        if _pv.get("failed"):
            provenance["failed_calls"] = provenance.get("failed_calls", 0) + 1
        else:
            _s = _pv.get("served_by") or "native"
            provenance["served_by"][_s] = provenance["served_by"].get(_s, 0) + 1
    _cog_in = _usable(cognitive, _p_cog) or "(none: the lens call did not run)"
    _mjm_in = _usable(mjm, _p_mjm) or "(none: the MJM call did not run)"
    concept = await _q(
        "You are the IDBO Conceptualisation engine. Using the analysis below, define the optimal "
        "solution concept that clears or mitigates the problem.\n\n"
        f"Problem: {req.problem}\nDomain: {req.domain}\n"
        f"Cognitive cascade: {_cog_in[:800]}\nMJM assessment: {_mjm_in[:500]}\n\n"
        + "\n".join(f"## {_s}" for _s in _facts1830.CONCEPT_SECTIONS),    # W1830 (G14): one source per fact
        "genesis_concept",
    )

    # ── Stage 3 — Innovate & Research (§4.3): discover the best, latest and most effective approaches and
    #    innovative options across science · technology · business · operations · law · the domain. ──
    research = await _q(
        "You are the IDBO Innovate & Research engine. For the concept below, discover the BEST, LATEST and "
        "most effective approaches and innovative options — drawing across science, technology, business, "
        "operations, law/compliance, and the domain.\n\n"
        f"Concept: {concept[:700]}\nDomain: {req.domain}\n\n"
        #  W2327 (SC15, P10.24 cl 1) - the founder's own cited sentences and references, with their cutoff
        + (f"{_ev2327_block(_ev2327)}\n\n" if _ev2327 else "")
        + "## Best & Latest Approaches (science · technology · business · operations · law)\n"
        "## Innovative Options\n## Recommended Direction",
        "genesis_research",
    )

    # ── Stage 5 — Model · Simulate · Optimise · Rank (§4.5): generate DISTINCT candidate solution
    #    approaches (informed by the research), MODEL each, score on OWNED evidence criteria (real measured
    #    proxies — coverage · specificity · structure; never fabricated), and select the BEST to carry forward. ──
    _cand_sections = ["Approach", "Key Steps", "Effectiveness", "Risks & Mitigations"]
    _cand_specs = [
        ("pragmatic",  "the fastest, lowest-risk, most pragmatic approach"),
        ("innovative", "the most innovative, best-in-class, highest-impact approach"),
        ("lean",       "the leanest, most cost-effective, resource-minimal approach"),
    ]
    candidates: List[Dict[str, Any]] = []
    for cid, framing in _cand_specs:
        ctext = await _q(
            f"You are the IDBO Solution Architect. Propose {framing} to realise this concept — be specific "
            f"and concrete, drawing on the research.\n\nConcept: {concept[:600]}\nResearch: {research[:600]}\n"
            f"Domain: {req.domain}\n\n"
            "## Approach\n## Key Steps\n## Effectiveness\n## Risks & Mitigations", f"genesis_candidate_{cid}")
        candidates.append({"id": cid, "framing": framing, "approach": ctext, **_score_candidate(ctext, _cand_sections)})

    # §4.5 (W434) — ARE THE THREE ALTERNATIVES ACTUALLY DIFFERENT? Measured on live journeys: all
    # three candidates came back BYTE-IDENTICAL (same md5, difflib ratio 1.000, same score), because
    # the differentiator sits in prose — "Propose {framing} …" — and the owned floor composes its
    # answer from the labelled fields and the requested headings, which are identical across the
    # three calls. Tested before writing this: moving the framing into a labelled field does NOT
    # help — 1 of 3 distinct either way. The floor cannot act on an adjective.
    #
    # So this is not fixable by better prompting here, and ranking three copies of one text as
    # "alternatives" would be the §4.5 defect in its purest form. Detect it and say so; the UI can
    # then show one answer instead of three ranked cards implying a comparison that never happened.
    import hashlib as _hl
    _digests = [_hl.md5((c["approach"] or "").encode("utf-8")).hexdigest() for c in candidates]
    _distinct = len(set(_digests))
    for c, _d in zip(candidates, _digests):
        c["approach_digest"] = _d[:10]

    # §4.5 (W305) — "modelled, SIMULATED": each candidate is forward-simulated through the owned
    # MODEL-FREE digital-twin pattern (system = the concept; scenario = the candidate's approach),
    # and a simulation-derived score joins the ranking with DECLARED weights (60% modelled-text
    # evidence · 40% simulated evidence) — text proxies no longer carry selection alone. Honest:
    # the sim score measures the simulation narrative's substance on the same real proxies
    # (coverage of the canonical twin sections) — never fabricated telemetry.
    _twin_sections = ["State Trajectory", "Emergent Behaviour", "Stress / Failure Points",
                      "Recommended Setpoints"]
    for c in candidates:
        sim = await _q(
            f"You are a digital-twin simulator. System under twin: {concept[:300]} (domain {req.domain}). "
            f"Forward-simulate this candidate approach as the operating scenario: {c['approach'][:500]}\n"
            "## State Trajectory (t0→tN)\n## Emergent Behaviour\n## Stress / Failure Points\n"
            "## Recommended Setpoints", f"genesis_twin_{c['id']}")
        _sim_m = _score_candidate(sim, _twin_sections)
        c["simulation"] = sim[:1200]
        c["simulation_score"] = _sim_m["score"]
        c["modelled_score"] = c["score"]
        # FORM score — coverage · specificity · structure, over both the candidate and its twin.
        # Renamed from "score" deliberately: it measures how the text is SHAPED, not whether the
        # solution is good, and calling it "score" is what let it stand in for evidence for so long.
        c["form_score"] = round(0.6 * c["modelled_score"] + 0.4 * _sim_m["score"], 3)
        # §4.5 (W419) — REAL criteria enter the ranking here. Until now the composite was form only,
        # and form SATURATES: specificity = min(1, len/2800), so any candidate past ~2800 characters
        # carrying the prompt's own headings scores exactly 1.000. All candidates then tied and the
        # stable sort handed the win to whichever _cand_specs named first — always "pragmatic".
        c.update({"screen": _screen_candidate(c["approach"])})

    for c in candidates:
        s = c["screen"]
        if s.get("compliance") is None:
            # W483 (refutation) — rank on form, and say WHICH of the two reasons applies. The old
            # text said "the §11 screen did not run", which became false the moment a screen that
            # RAN but could not assess became the ordinary case: every framework here is a keyword
            # screen, and a keyword screen cannot clear a subject, so it contributes no score.
            c["score"] = c["form_score"]
            c["score_basis"] = ("form only — the §11 screen could not run for this candidate: "
                                + str(s["screen_error"])[:120]) if s.get("screen_error") else (
                "form only — the §11 screen ran and could assess nothing: every framework it has is "
                "a keyword screen, and a keyword screen can refuse a subject but cannot clear one, "
                "so neither compliance nor safety contributes a score")
        else:
            c["score"] = round(0.40 * c["form_score"] + 0.35 * s["compliance"] + 0.25 * s["safety"], 3)
            c["score_basis"] = (f"0.40 form {c['form_score']} · 0.35 compliance {s['compliance']} "
                                f"· 0.25 safety {s['safety']}")

    # VETO before ranking: a candidate the §11 screen FAILS cannot win, whatever its prose scores.
    # §4.5 (W503, FU-240) — THE TIEBREAK IS A DECLARED KEY, not stable-sort luck. Form saturates
    # (specificity = min(1, len/2800)), so candidates past ~2800 characters all score exactly 1.000 and
    # tie; the winner was then whichever `_cand_specs` happened to name first. That is an accident, and an
    # accident cannot be argued with. The sort key below carries the framing order as an explicit third
    # element and the payload names the rule, so the outcome is a stated decision rather than a by-product.
    # (The identifier is deliberately not repeated in this comment: a guard that requires a token can be
    # satisfied by a comment mentioning it, which is how blind F01 walked past this round's first guard.)
    # The outcome is unchanged on purpose: the same candidate wins, no longer by coincidence.
    _declared_order = {c["id"]: i for i, c in enumerate(candidates)}
    candidates.sort(key=lambda c: (not c["screen"].get("disqualified", False), c["score"],
                                   -_declared_order[c["id"]]), reverse=True)
    for i, c in enumerate(candidates, 1):
        c["rank"] = i
    _eligible = [c for c in candidates if not c["screen"].get("disqualified", False)]
    _vetoed = [c["id"] for c in candidates if c["screen"].get("disqualified", False)]
    # §4.5 (W485, ledger v5 R1.3) — `(_eligible or candidates)[0]` meant that when EVERY candidate was
    # vetoed, a vetoed one still won: the journey carried it into Design and Commercialisation, reported
    # status 'complete', and the page put a 'selected' chip on it beside the sentence naming all three as
    # vetoed. A veto that the next stage ignores is not a veto. When nothing is eligible the journey
    # STOPS here: no body is composed, nothing is established, and the status says why.
    _blocked = not _eligible
    winner = (_eligible or candidates)[0]

    # Ties are DETECTED and DISCLOSED. Previously an exact tie was resolved silently by list
    # position and the payload reported the winner as "selected on evidence" regardless.
    _top = [c["id"] for c in _eligible if c["score"] == winner["score"]]
    _tied = len(_top) > 1
    #  W797 (FU-980, ledger v17 R1[2]) - ONE TEXT RETURNED FOR EVERY CANDIDATE IS NOT RANKED. The page already
    #  shows one answer in place of three ranked cards when the candidates are not alternatives, but the payload
    #  still numbered them 1, 2, 3, gave each the same composite score, and EVIDENCE.md printed that rank and
    #  score for the one carried forward. A rank is a comparison, and nothing was compared. The figures are
    #  computed as before (the tie and the veto read them) and withdrawn once stage 5 is assembled.
    _not_alternatives = len(candidates) > 1 and _distinct <= 1

    # W613 (FU-475, M1 v8 R1.0) — WHAT WAS MEASURED IS COMPUTED FROM THIS RUN. `criteria_measured` was the
    # constant _CAND_MEASURED and `honesty` a fixed sentence saying compliance and safety "are measured here",
    # so a run whose screens assessed nothing printed that claim beside weights {compliance: None, safety: None}
    # and a method saying both "contributed NOTHING". The screens RAN in that case; they measured nothing, and
    # a criterion is measured only when it contributed a figure.
    _screen_scored = any(c["screen"].get("compliance") is not None for c in candidates)
    _measured_now = dict(_CAND_MEASURED) if _screen_scored else {}
    _unmeasured_now = dict(_CAND_UNMEASURED)
    if not _screen_scored:
        _unmeasured_now.update({k: ("the §11 screen ran (" + v + ") and could assess nothing - a keyword "
                                    "screen can refuse a subject but cannot clear one, so it contributed no "
                                    "figure") for k, v in _CAND_MEASURED.items()})
    #  W630 (FU-550) - the twin stage is SAID to have run only when a model served it. On the floor its text is
    #  the keyword frame under twin headings, and "FORWARD-SIMULATED through the owned digital-twin pattern"
    #  was a claim about a simulation that did not happen; its score is not simulated evidence either.
    _sba5 = provenance.get("served_by_agent", {}) or {}
    _twin_floor = all(_sba5.get(f"genesis_twin_{c['id']}", "native") in ("native", "failed") for c in candidates)
    if _twin_floor:
        for c in candidates:
            #  W635 (FU-574) - and the figures go: a 'simulation_score' for a simulation that did not run is a
            #  number asserting one. The form score that ranked them stays, under its own name.
            c["simulation_score"] = None
            c["modelled_score"] = None
            c["simulation_score_basis"] = ("NOT SIMULATED EVIDENCE - the twin stage was floor-served, so no "
                                           "simulation or modelled score exists; the form score is the only figure")
    stage_5 = {
        # W483 (refutation) — the method now declares the weights that were APPLIED, not the ones
        # the design hoped for. Declaring "0.35 compliance · 0.25 safety" while every candidate
        # scored on form alone is the defect this round exists to remove.
        #  W655 (ledger v15 R1.2) - "candidates modelled" opened this line when one text came back for all
        "method": ((((f"one text was returned for all {len(candidates)} candidates, so nothing was modelled; "
                     if _distinct <= 1 else "candidates modelled; ")
                    + "forward-simulation NOT run: the twin stage was floor-served, so its "
                    "text is a structured frame and not a simulation. They were ") if _twin_floor else
                    "candidates modelled + FORWARD-SIMULATED through the owned digital-twin pattern, then ")
                   + "screened by the deterministic §11 screen. Weights APPLIED to this run: "
                   + ("0.40 form · 0.35 compliance · 0.25 safety"
                      if any(c["screen"].get("compliance") is not None for c in candidates)
                      else "1.00 form — compliance and safety contributed NOTHING because no §11 "
                           "framework could assess these candidates (they are keyword screens, and a "
                           "keyword screen can refuse but not clear). Form saturates, so a tie here "
                           "is expected and is disclosed below rather than resolved silently")
                   + ". A candidate the screen FAILS is vetoed and cannot be selected. "
                   + ("Real measured proxies, never fabricated." if _screen_scored else
                      "The only figure in the ranking is FORM, a shape proxy - nothing fabricated, and "
                      "nothing about solution quality measured.")),
        "weights_applied": ({"form": 0.40, "compliance": 0.35, "safety": 0.25}
                            if any(c["screen"].get("compliance") is not None for c in candidates)
                            else {"form": 1.0, "compliance": None, "safety": None}),
        "candidates": candidates,
        # W485 — nothing is 'selected' when every candidate was vetoed.
        "selected": (None if _blocked else winner["id"]),
        "vetoed": _vetoed,
        "blocked_by_screen": _blocked,
        "blocked_reason": ("every candidate was vetoed by the §11 screen ("
                           + ", ".join(_vetoed) + "), so no approach was selected and the journey "
                           "stops here. Nothing was designed, commercialised or established."
                           if _blocked else None),
        "tie": {"detected": _tied, "tied_candidates": _top,
                # W503 (FU-240) — the RULE, named, and why it is not merit
                "resolved_by": ("the declared tiebreak: the first candidate in the fixed framing order "
                                "(the order `_cand_specs` declares them in) — NOT evidence" if _tied else None),
                "tiebreak_rule": ("first in the declared framing order" if _tied else None),
                "tiebreak_is_merit": (False if _tied else None),
                "tiebreak_why": ("nothing separates these candidates on evidence: form saturates at 1.000 "
                                 "past ~2800 characters and no §11 framework can assess them, so a rule "
                                 "had to be chosen. It is stated rather than left to list order so that it "
                                 "can be disagreed with — it is not a finding about the candidates."
                                 if _tied else None)},
        # §4.5 (W434) — the candidates must actually BE alternatives before a ranking of them means
        # anything. Measured live: all three came back byte-identical. Ranking three copies of one
        # text and reporting a winner is this defect class in its purest form, so the payload says
        # plainly when no comparison was possible.
        "candidates_distinct": _distinct,
        "candidates_are_alternatives": _distinct > 1,
        "comparison_note": (None if _distinct > 1 else
                            "All " + str(len(candidates)) + " candidates returned IDENTICAL text: "
                            "no comparison was possible, so no candidate carries a rank or a score. "
                            "The owned floor composes from the concept and the requested headings; "
                            "the framing that was meant to differentiate them ('pragmatic' / "
                            "'innovative' / 'lean') is prose it cannot act on. Show one answer, not "
                            "three ranked cards."),
        "criteria_measured": _measured_now,
        "criteria_not_measured": _unmeasured_now,
        "honesty": (("Two of the five criteria §4.5 names are measured here (compliance, safety); "
                     "three are NOT measured at selection time and are named in criteria_not_measured. ")
                    if _screen_scored else
                    ("NONE of the five criteria §4.5 names was measured in this run: the §11 screen ran on "
                     "every candidate and could assess nothing, so compliance and safety contributed no "
                     "figure, and the other three are not measurable at selection time. All five are named "
                     "in criteria_not_measured. "))
                   + ("FORM is a shape proxy, not solution quality — it saturates at 1.000 for any "
                      "candidate past ~2800 characters."),
        "selection_basis": (
            ("NOTHING SELECTED — every candidate was vetoed for §11 failure: " + ", ".join(_vetoed))
            if _blocked else
            #  W797 - identical candidates were not ranked, so this does not open with a tie at a score
            (f"NOT RANKED — all {len(candidates)} candidates returned identical text, so nothing was compared "
             f"and no rank or score is given; {winner['id']} is carried forward as the first in the declared "
             f"framing order, NOT by evidence. Its form score, a shape proxy of that one text, is "
             f"{winner.get('form_score')}"
             + (f"; vetoed for §11 failure: {', '.join(_vetoed)}" if _vetoed else ""))
            if _not_alternatives else
            (((f"TIE at {winner['score']} across {len(_top)} candidates ({', '.join(_top)}) — resolved "
               f"by list order, NOT by evidence. ") if _tied else "")
             + f"selected {winner['id']} on {winner['score_basis']}"
             + (f"; vetoed for §11 failure: {', '.join(_vetoed)}" if _vetoed else ""))),
    }
    if _not_alternatives:
        for c in candidates:
            c["rank"] = None
            c["score"] = None
            c["not_ranked_basis"] = (f"NOT RANKED - all {len(candidates)} candidates returned identical text, so "
                                     f"there was nothing to compare; form_score is the one figure, a shape "
                                     f"proxy of that text")

    # W485 (ledger v5 R1.3) — THE VETO STOPS THE JOURNEY. With no eligible candidate there is nothing
    # to design, nothing to commercialise and nothing to establish; composing a body from a vetoed
    # approach and reporting 'complete' is the claim this round removes. Each body field says why it is
    # empty, so a reader is never left to infer it from an absence.
    _blocked_body = ("not composed — every candidate was vetoed by the §11 screen ("
                     + ", ".join(_vetoed) + "), so no approach was selected to design from")

    # ── Phase 2 — Design & Development (the SELECTED best candidate → buildable solution) ──
    design = _blocked_body if _blocked else await _q(
        "You are the IDBO Design & Development engine. Turn the SELECTED best approach into a buildable design.\n\n"
        f"Concept: {concept[:600]}\nSelected approach ({winner['id']} — {winner['framing']}): {winner['approach'][:700]}\n"
        f"Domain: {req.domain}\n\n"
        "## Solution Architecture\n## Core Components\n## Technology & Delivery Plan\n## MVP Scope",
        "genesis_design",
    )

    # ── §4.6 DEVELOP (P3.1) — between design and operational intelligence, producing a BUILDABLE,
    #    CHECKABLE artefact rather than more prose. A costed bill of materials is asked for because its
    #    correctness is arithmetic: the line items either sum to the stated total or they do not. The item
    #    permits three artefacts; there is no factory/forge package in this repository and a runnable
    #    prototype spec has nothing here to run it, so this is the one that can be checked at all.
    develop = _blocked_body if _blocked else await _q(
        "You are the IDBO Develop engine (\u00a74.6). Turn the design into a BUILDABLE artefact: a "
        "bill of materials for the solution as designed.\n\n"
        f"Design: {design[:800]}\nDomain: {req.domain}\n\n"
        "Give ONE LINE PER COMPONENT in the form `item | quantity x unit cost | line total`, then a single "
        "`Total: <sum>` line, then your assumptions. Use real components for this domain. A unit cost is one "
        "the person stated; where none is stated write `not stated` for the unit cost and the line total, and "
        "`Total: not stated`. Do not state a total that does not match the lines.\n\n"
        "## Bill of Materials\n## Total\n## Assumptions\n\n" + _FIGURES,
        "genesis_develop",
    )
    # ── Stage 7 — Enhance via Operational Intelligence (§4.7): make the designed solution not just
    #    innovative but DELIVERABLE, COMPLIANT and OPERABLE — operations delivery + compliance
    #    (legal · regulatory · EHS · Sharia/halal · ethical) + operational excellence. ──
    operations = _blocked_body if _blocked else await _q(
        "You are the IDBO Operational Intelligence engine. Make the designed solution not just innovative but "
        "DELIVERABLE, COMPLIANT and OPERABLE.\n\n"
        f"Design: {design[:800]}\nDomain: {req.domain}\n\n"
        "## Operations Delivery (how it runs day-to-day)\n"
        "## Compliance (legal · regulatory · EHS · Sharia/halal · ethical)\n"
        "## Operational Excellence (quality · efficiency · continual improvement)",
        "genesis_operations",
    )

    # ── Phase 3 — Enterprise Commercialisation (+ the user's VSB blueprint) ──
    commercial = _blocked_body if _blocked else await _q(
        "You are the IDBO Commercialisation engine. Define how to take this to market and the living "
        "VSB (Virtual Sovereign Business) — a specialised IDBO — that will run it.\n\n"
        f"Concept: {concept[:500]}\nDesign: {design[:500]}\nOperational intelligence: {operations[:500]}\n"
        f"Domain: {req.domain}\n\n"
        "## Go-To-Market Strategy\n## Revenue Model\n"
        "## VSB Blueprint (AI CEO + C-Suite → CoE → BTO; living BMS/QMS/DCS/EMS)\n## First 90 Days\n\n" + _FIGURES,
        "genesis_commercial",
    )

    # ── W506 (P2.8(1)) — the stages this CONCEPT calls for ────────────────────────────────
    #
    # The journey ran six FIXED stages, so a concept never changed the work done on it - while the keyword
    # rules that decide exactly this already existed in the swarm planner and were unreachable from here.
    # Derived from the problem AND the concept: the problem is the user's own words and the concept is what
    # the platform made of them, so taking only one would miss a risk the other names.
    from agentic_core.ai.native.orchestrator import derived_branches as _derived_branches
    #  W654 (FU-653) - THE PLATFORM'S OWN REALM NOTE IS NOT THE PERSON'S TEXT, AND IT SELECTS NOTHING. Every
    #  stage prompt opens with the realm's register sentence and "Realm: <label>"; the floor echoes them into
    #  the concept; and the 'implementation' rule matches the substring 'develop' - so choosing the Developing
    #  realm added a stage to the journey and the page said the person's text had called for it. The realm
    #  note is removed from the CONCEPT before matching. The problem is the person's own words and is matched
    #  whole: a person who writes "develop" still gets the stage.
    _realm_label654 = REALM_LABELS.get(normalise_realm(req.realm), "Enterprise")
    _concept654 = (concept or "").replace(realm_directive(req.realm), " ")
    #  Base-fix for W1731 (landed in W1730's commit; 2026-11-29, test_w657): the floor's lead now says "_Realm chosen:
    #  <label>._", so that form is removed too; the italic's "_" is a word character, so no \b before "Realm"
    _concept654 = __import__("re").sub(r"(?i)(?<![A-Za-z])Realm( chosen)?:\s*" + __import__("re").escape(_realm_label654) + r"\b", " ", _concept654)
    _concept654 = __import__("re").sub(r"(?i)\b" + __import__("re").escape(_realm_label654) + r"\s+realm\b", " ", _concept654)
    _derived = [d for d in _derived_branches(f"{req.problem} {_concept654}")
                if d["id"] in _DERIVED_STAGE_SPECS]
    derived_stages: Dict[str, Any] = {}
    for _d in _derived:
        _spec = _DERIVED_STAGE_SPECS[_d["id"]]
        _body = _blocked_body if _blocked else await _q(
            _spec["prompt"] + f"\n\nConcept: {concept[:600]}\nDesign: {design[:500]}\nDomain: {req.domain}",
            _spec["agent"])
        derived_stages[_d["id"]] = {"body": _body, "role": _d["role"], "matched": _d["matched"],
                                    "basis": _d["basis"], "agent": _spec["agent"],
                                    "sections": _spec["sections"]}

    # ── Constitutional governance attestation (logged to the UEG) ──
    async def _attest() -> str:
        return "Sovereign Journey synthesised under v16-Omega constitutional supervision."
    gov = await _GOV.intercept({"intent": "genesis_journey", "domain": req.domain}, _attest)

    # ── §5 — verify/validate EACH stage (real measured proxies: coverage · specificity · structure), so the
    #    whole cascade is verified, tested and validated stage-by-stage, not only at the final QMS gate. ──
    # W436 — a stage is assessable only if a real model served it (see _verify_stage's docstring).
    _sba = provenance.get("served_by_agent", {})
    def _floor(agent: str) -> bool:
        # W479 — a stage whose call failed is not assessable either (its text is the failure message)
        return _sba.get(agent, "native") in ("native", "failed")

    # W485 (refutation) — A STAGE THAT WAS NEVER CALLED IS NOT "SERVED BY THE FLOOR". On a blocked
    # journey design/operations/commercialisation hold a sentence saying why they are empty; running the
    # verification proxies over that sentence and reporting it as floor-served with proxy scores is the
    # platform describing work it did not do. They are reported as not run.
    _NOT_RUN = {"verified": None, "checks": "none", "ran": False,
                "basis": ("not run — the journey was blocked by the §11 screen before this stage, so "
                          "there is nothing to verify")}

    #  P3.1 — THE §4.6 ARTEFACT IS PARSED, STORED AND CHECKED. Its pass/fail is the bill's OWN arithmetic,
    #  so a model-served bill whose numbers disagree records a FAIL rather than an absence — which is
    #  clause (3)'s point and the reason this cannot reuse `_verify_stage`'s heading proxies, whose own
    #  docstring records that they cannot fail on floor output.
    #  It sits HERE, after `_floor` is defined, and not beside the Develop call above: the first draft put
    #  it there and the stage raised UnboundLocalError on `_floor` at request time, which the guard caught.
    _develop_artefact, _develop_verified = _develop.record(
        journey_id, develop, floor_served=bool(_blocked) or _floor("genesis_develop"),
        owner_id=entity_owner_stamp(user if isinstance(user, dict) else None, "")["owner_id"])      # G186 step 4

    stage_verifications = {
        "concept": _verify_stage(concept, list(_facts1830.CONCEPT_SECTIONS), floor_served=_floor("genesis_concept")),   # W1830
        "research": _verify_stage(research, ["Best & Latest Approaches", "Innovative Options", "Recommended Direction"], floor_served=_floor("genesis_research")),
        "design": (dict(_NOT_RUN) if _blocked else _verify_stage(design, ["Solution Architecture", "Core Components", "Technology & Delivery Plan", "MVP Scope"], floor_served=_floor("genesis_design"))),
        #  P3.1 — §4.6 DEVELOP sits between design and operations HERE, not only in prose,
        #  so every figure that counts stages sees it. Its verdict is the artefact's own
        #  arithmetic rather than a heading proxy, so it can fail on substance.
        "develop": _develop_verified,
        "operations": (dict(_NOT_RUN) if _blocked else _verify_stage(operations, ["Operations Delivery", "Compliance", "Operational Excellence"], floor_served=_floor("genesis_operations"))),
        "commercialisation": (dict(_NOT_RUN) if _blocked else _verify_stage(commercial, ["Go-To-Market Strategy", "Revenue Model", "VSB Blueprint", "First 90 Days"], floor_served=_floor("genesis_commercial"))),
    }
    # W506 (P2.8(1)) — a derived stage is verified on the SAME proxies as a fixed one, against the sections
    # its own spec declares. Verifying only the fixed six would have made the derived work invisible to every
    # figure that counts stages.
    for _sid, _s in derived_stages.items():
        stage_verifications[_sid] = (dict(_NOT_RUN) if _blocked else
                                     _verify_stage(_s["body"], _s["sections"],
                                                   floor_served=_floor(_s["agent"])))
        stage_verifications[_sid]["derived_from"] = _s["basis"]
    stages_verified = sum(1 for v in stage_verifications.values() if v["verified"])
    stages_assessable = sum(1 for v in stage_verifications.values() if v["verified"] is not None)
    _record_journey(journey_id, stage_5, stage_verifications, provenance,   # W668 - what establish reads
                    owner_id=entity_owner_stamp(user if isinstance(user, dict) else None, "")["owner_id"])   # W1736

    # ── Continual operational delivery within the LIVING QMS: the journey's buildable + go-to-market
    # delivery is gated by the OWNED QMS, held to the §10 Solution-Quality Bar, recorded within the §8
    # biomimetic organism — the same capability the cascade + deliverables deliver through.
    # §10 (W307) — the journey attests ONLY the bar criteria its own real process earned this run
    # (each basis names the actual step); the gate records them per-criterion, never as a bare list.
    # §10 (W419) — every attestation below is DERIVED from this run and names its real output.
    # Two of these were previously constant sentences ("stage 5 forward-simulated each candidate
    # through the owned digital-twin pattern" / "best-of-candidates selection on combined
    # modelled+simulated evidence") that would have been written identically had the twin returned a
    # single empty line. An attestation that cannot be false is not evidence. The gate now records
    # these as ATTESTED rather than measured, and they must at minimum be true of THIS run.
    # W449 (ledger 3.11) — attestations derived from the run, and the ones the run DECLINES with reasons
    # (a tie, identical candidates, identical twin outputs) — extracted so both directions are testable.
    # W485 (refutation) — NOTHING IS ATTESTED ABOUT A JOURNEY THAT DID NOT RUN. `_bar_attestations`
    # takes `winner`, which on a blocked run is still the top-scoring VETOED candidate, and wrote
    # "optimised: selected c1 at 0.71 over …" and a `ranked` basis into the DCMS-sealed quality record
    # — on the same run whose `selected` is None and whose basis reads "NOTHING SELECTED". A criterion
    # recorded met whose own basis says nothing was selected is the defect class this round removes.
    if _blocked:
        _bar_evidence, _bar_withheld = {}, {
            k: ("the journey was blocked by the §11 screen — every candidate was vetoed, so nothing "
                "was selected, designed or commercialised and no criterion is attested")
            for k in ("specifically designed", "modelled", "simulated", "optimised", "categorised",
                      "ranked", "innovative", "effective", "efficient", "commercially viable",
                      "verified", "tested", "validated", "best-in-class")}
    else:
        _bar_evidence, _bar_withheld = _bar_attestations(candidates, stage_5, winner, req.realm, req.domain,
                                                         stage_verifications, stages_verified,
                                                         chosen=set(getattr(req, "model_fields_set", set()) or set()))
    # W449 (ledger 1.1) — the gate learns who served the design + commercialisation it measures.
    _gate_servers = [s for s in (_sba.get("genesis_design"), _sba.get("genesis_commercial")) if s]
    quality_assurance = await assure_delivery(
        f"{design}\n{commercial}",
        ["Solution Architecture", "Core Components", "Technology & Delivery Plan", "MVP Scope",
         "Go-To-Market Strategy", "Revenue Model", "VSB Blueprint", "First 90 Days"],
        label="genesis", evidence=_bar_evidence, withheld=_bar_withheld,
        # W485 (refutation) — the QMS gate measured the two "not composed" sentences and FAILED them,
        # recording a real quality defect against a journey that correctly produced nothing. A gate
        # has nothing to measure on a blocked run, and is told so through the served_by seam.
        served_by=("native" if _blocked else (_gate_servers or None)))

    # ── §4→§5 SEAM — optionally culminate the journey by ESTABLISHING the living VSB IDBO enterprise, so a
    #    plainly-described challenge flows in ONE continuous workflow all the way to a living enterprise that
    #    then operates/improves/evolves autonomously (led by the Chief). Additive + best-effort.
    established_vsb = None
    # W485 — a blocked journey establishes NOTHING. A living enterprise built from an approach the
    # §11 screen vetoed is the veto being ignored one surface further on.
    if req.establish and _blocked:
        established_vsb = {"error": "not established — every candidate was vetoed by the §11 screen ("
                                    + ", ".join(_vetoed) + "); no approach was selected to establish",
                           "blocked_by_screen": True}
    elif req.establish and req.floor_served_confirmed is not True and _floor_count1504(provenance):
        #  W1504 - every call of this journey was served by the floor: nothing is registered without the second
        #  confirmation, and the answer says why (the page asks it, then establishes in a second step)
        established_vsb = {"error": ("not established: no AI model wrote any of this journey, and establishing an "
                                     "entity from it needs a second confirmation"),
                           "needs_confirmation": FLOOR_UNCONFIRMED1504,
                           **{k: v for k, v in _floor_refusal1504(_floor_count1504(provenance)).items() if k != "error"}}
    elif req.establish:
        try:
            established_vsb = await genesis_establish(EstablishRequest(
                floor_served_confirmed=req.floor_served_confirmed,   # W1504 - the journey's own second confirmation
                problem=req.problem, domain=req.domain, realm=req.realm, name=req.name,
                #  W643 (FU-631, ledger v14 R2) - THE PRODUCT IS PASSED ONLY WHEN THE CALLER CHOSE ONE. The
                #  journey recorded "chosen by the caller" and then built this request without the product,
                #  so the entity, its genome and its repository recorded "the default - no product was
                #  chosen" about the same call. Passing it only when it was set keeps `model_fields_set`
                #  on the inner request true to what the person did - one fact, read once.
                **({"product": req.product}
                   if "product" in (getattr(req, "model_fields_set", None) or set()) else {}),
                concept=concept, design=design, commercialisation=commercial,
                entity_type=req.entity_type, ship_output=req.ship_output,
                research=research, operations=operations,
                # W449 — the tie / identical-candidates facts travel WITH the selected candidate so the
                # shipped EVIDENCE.md can say what the page already says (ledger 3.11, R2.5).
                selected_candidate=({**(stage_5 or {}).get("candidates", [{}])[0],
                                     "tie": (stage_5 or {}).get("tie"),
                                     "candidates_distinct": (stage_5 or {}).get("candidates_distinct"),
                                     "selection_basis": (stage_5 or {}).get("selection_basis")}
                                    if (stage_5 or {}).get("candidates") else {}),
                stage_verifications=stage_verifications,
                journey_id=journey_id,       # W668 - the one-call path names its own journey
                adult_learners_confirmed=req.adult_learners_confirmed,   # W1261 - the journey's own confirmation
                ai_provenance={**provenance, "body_served_by": body_served_by(provenance)},    # W449 — the entity knows who served its body (F2)
                review_gates=list(req.review_gates or [])),   # W452 — gates set at birth
                user=user if isinstance(user, dict) else None)   # W302+W304 - the whole journey flows
        except Exception as e:
            established_vsb = {"error": f"establishment deferred: {e}"}

    return {
        "problem": req.problem,
        "domain": req.domain,
        "realm": req.realm,
        #  W655 (ledger v15 R5.0) - the realm the RUN used, beside the one sent. A value outside the four was
        #  recorded as given while every prompt was built with the default.
        "realm_used": normalise_realm(req.realm),
        "realm_recognised": _is_realm(req.realm),
        #  R4 — the product axis is recorded, not inferred; an unknown value falls to the default
        #  rather than being stored as given, so a reader never sees a product this platform has not
        #  declared (taxonomy.PRODUCTS is the canon).
        "product": normalise_product(getattr(req, "product", "reactor")),
        "product_label": PRODUCT_LABELS.get(normalise_product(getattr(req, "product", "reactor"))),
        #  W619 (FU-502, M2 v8 R5.3) — whether anyone CHOSE the product. Every journey recorded 'reactor', the
        #  model default, and no surface could send another value, so the record read as a choice nobody made.
        #  W655 (R5.0) - a value that is not a product was replaced by the default and still stamped as chosen
        "product_source": (("chosen by the caller"
                            if normalise_product(getattr(req, "product", "reactor")) == str(getattr(req, "product", "")).strip().lower()
                            else f"the default - the value sent ('{str(getattr(req, 'product', ''))[:40]}') is not one of the products")
                           if "product" in (getattr(req, "model_fields_set", None) or set())
                           else "the default - no product was chosen"),
        "phase_1_conceptualisation": {"cognitive_cascade": cognitive, "mjm_assessment": mjm, "concept": concept},
        "stage_3_innovate_research": research,     # §4.3 — best/latest approaches across science·tech·business·ops·law
        #  W2300 (SC01, P10.1 cl 5) - what stage 3 is: composed with no retrieval and no evidence cutoff, its "latest"
        #  the model's own word (the journey page shows it beside the stage). SC15 adds a dossier input.
        "research_basis": (_ev2327["said"] if _ev2327 else
                           research_basis((provenance.get("served_by_agent") or {}).get("genesis_research"))),
        #  W2327 (SC15, P10.24 cl 1) - with an enquiry or dossier id: the verified list and the cited sentences with the
        #  evidence cutoff, shown beside the stage; without one, None and P10.1's label above stands
        "research_evidence": _ev2327,
        "stage_5_model_simulate_rank": stage_5,   # §4.5 — candidate solutions modelled + evidence-ranked → best selected
        "phase_2_design_development": design,
        #  P3.1 — §4.6 DEVELOP, as its own field. `phase_2_design_development` is NAMED for development but
        #  carries only the design body, and three readers already depend on it (GenesisJourney's card, its
        #  export and its summary), so it is left exactly as it was: a field's meaning belongs to its
        #  readers, and the remedy for a field that under-delivers is to ADD one beside it.
        "stage_6_develop": develop,
        "stage_7_operational_intelligence": operations,   # §4.7 — deliverable · compliant · operable
        "phase_3_commercialisation": commercial,
        # W494 (FU-130) — the streaming establish path already said the gate screens the intent and
        # not the content; the journey verdict did not, so the same verdict meant different things on
        # two surfaces. One shared wording now, from gaas.v5.
        "governance": _intent_gate_result(gov.status, gov.checkpoint_id, gov.node),
        # W506 (P2.8(1)) — the stages THIS concept called for, each saying which keywords derived it. An
        # empty map means the concept matched none of the rules, which is a fact about the concept and not a
        # journey that skipped work.
        "derived_stages": {k: {kk: vv for kk, vv in v.items() if kk != "body"}
                           for k, v in derived_stages.items()},
        "derived_stage_bodies": {k: v["body"] for k, v in derived_stages.items()},
        "derived_stages_basis": ("the extra stages are selected from the problem and the concept by the same "
                                 "keyword rules the swarm planner uses (ai/native/orchestrator."
                                 "DERIVED_BRANCH_RULES); an empty map means none matched"),
        "stage_verifications": stage_verifications,       # §5 — each stage verified/tested/validated (measured)
        # W436 (v10 item 1) — the denominator is what was ASSESSABLE, not what exists. "5/5" on a
        # fully floor-served run certified checks that cannot fail by construction; "0/0 assessable"
        # with the floor-served count beside it is the honest reading, and the note says why.
        "stages_verified": f"{stages_verified}/{stages_assessable}",
        "stages_floor_served": len(stage_verifications) - stages_assessable,
        "stages_note": (None if stages_assessable == len(stage_verifications) else
                        f"{len(stage_verifications) - stages_assessable} of "
                        f"{len(stage_verifications)} stages were served by the deterministic floor "
                        "and are not assessable — the verification proxies cannot fail on floor "
                        "output, so no verdict is claimed for them"),
        #  P3.1 — the journey's own id, so the §4.6 artefact stored under it can actually be fetched.
        #  Clause (2) is met by the artefact EXISTING in a store, and an artefact under an id the caller
        #  is never told is one nobody can look up.
        "journey_id": journey_id,
        "develop_artefact": _develop_artefact,
        "quality_assurance": quality_assurance,
        "ai_provenance": {**provenance, "body_served_by": body_served_by(provenance)},
        # W479 (FU-121 refutation 2) — what RAN, never a literal: the lens names when the lens call ran,
        # MJM when its call ran, the gaas.v5 gate (it ran above). DDPIE was listed and never called; the journey calls no BDP
        # pipeline either - BDP's eight stages are drafted at /establish from the record (G108c), never by a model.
        "engines_used": ([n.split(" (")[0].title() for (_e, n, _qq) in _selected_lenses(None)] if not _p_cog.get("failed") else [])
                        + (["MJM"] if not _p_mjm.get("failed") else []) + ["gaas.v5"],
        #  W707 - WHAT THOSE NAMES ARE. The solve route says it beside its own list; the journey showed bare
        #  chips, which read as engines that had each analysed the challenge - on the floor, none had.
        "engines_used_basis": engines_used_basis(body_served_by(provenance)),
        "established_vsb": established_vsb,   # §4→§5 — the living VSB enterprise, when establish=True
        # W485 (refutation) — a blocked journey has no deliverable, and saying it delivered
        # "Concept → Commercialisation" is the completion claim in its plainest form.
        "deliverable": ("No deliverable — the §11 screen vetoed every candidate, so the journey "
                        "stopped after Stage 5 and nothing was designed or commercialised" if _blocked else
                        #  W623 (FU-534, M1 v9 R5.1) — THE DELIVERABLE NAMES WHAT EXISTS. This said "The user's own VSB
                        #  IDBO" whether or not anything was established, and the page headed it "Sovereign Journey
                        #  Complete". Without establishment the journey leaves a RECORD, not an enterprise; and when
                        #  every agent was floor-served its stages are frames, which the sentence now says too.
                        #  W644 (FU-629, ledger v14 R2) - THE TOP LINE SAYS WHAT THE NESTED RECORD SAYS. This
                        #  read "established living enterprise" in the same response whose established entity
                        #  said "it is not yet a living, operating enterprise". The entity's own derived line
                        #  (_deliverable_line, built from its status) is quoted instead of a second sentence.
                        (("The user's own VSB IDBO — Concept → Commercialisation → "
                          + str((established_vsb or {}).get("deliverable")
                                or "an entity was registered; its status line was not returned")
                          if (established_vsb and not (isinstance(established_vsb, dict) and established_vsb.get("error")))
                          else "A journey record, Concept → Commercialisation — NO enterprise was established")
                         + (" — frames only: every stage was served by the deterministic floor, so no stage was "
                            "composed by a model" if (_sba and all(str(v) == "native" for v in _sba.values())) else ""))),
        "enterprise_established": bool(established_vsb and not (isinstance(established_vsb, dict) and established_vsb.get("error"))),
        #  W644 (FU-629) - `enterprise_established` means an entity was REGISTERED and keeps that meaning for
        #  its readers. Whether it is OPERATING is a different fact and gets its own field, read from the
        #  entity's derived status; None when nothing was established.
        "enterprise_operating": ((str((established_vsb or {}).get("status")) == "operating")
                                 if (established_vsb and not (isinstance(established_vsb, dict)
                                                              and established_vsb.get("error"))) else None),
        #  W655 (ledger v15 R5.1) - THE BASIS FOLLOWS THE VALUE. It was one literal, so a journey that
        #  established nothing still said a record "was created and persisted".
        "enterprise_established_basis": (
            ("an entity record was created and persisted; `enterprise_operating` "
             "says whether it is operating, from its derived status")
            if (established_vsb and not (isinstance(established_vsb, dict) and established_vsb.get("error"))) else
            #  W1504 - an establishment held for the second confirmation was not attempted, and is not said as failed
            ("NO entity record was created: establishing one waits for the second confirmation, because no AI model "
             "wrote any of this journey - see `established_vsb`"
             if isinstance(established_vsb, dict) and established_vsb.get("needs_confirmation") else
             "NO entity record was created: establishing one was attempted and failed - see `established_vsb`"
             if established_vsb else
             "NO entity record was created: this journey did not establish an enterprise")),
        #  W1242 (OWNER RULING 2026-11-22) - what the journey's calls declared, and why; and, when no model answered
        #  any of them, the plain notice the page shows first
        #  W1682 - (FU-1941) the class as the calls were sent: a saved profile the one rule flagged kept them all here
        #  G40 review 1 - and the founder's evidence the one rule keeps kept them all here too
        "external_ai": _evidence_class2327(_profile_class1682(journey_data_class(req.domain, req.problem,
                                                                                req.adult_learners_confirmed),
                                                              provenance), _kept2327),
        "no_model": _no_model_notice(provenance, established_vsb, _evidence_class2327(_profile_class1682(
            journey_data_class(req.domain, req.problem, req.adult_learners_confirmed), provenance), _kept2327)),
        # W485 — a journey whose every candidate was vetoed did not complete.
        "status": ("blocked_by_screen" if _blocked else "complete"),
        **({"blocked_by_screen": {
            "vetoed": _vetoed,
            "note": ("every candidate was vetoed by the §11 screen, so no approach was selected. "
                     "Nothing was designed, commercialised or established, and no body text below "
                     "is a solution — each says why it is empty."),
        }} if _blocked else {}),
    }


class EstablishRequest(BaseModel):
    #  P3.26 clause (1) — the lineage a caller may state. "" means NO PARENT, never a null that reads as
    #  an answer; an id that does not resolve is REFUSED at the route below, before any enrichment.
    parent_vsb: str = ""
    problem: str
    domain: str = "enterprise"
    realm: str = "enterprise"
    product: str = "reactor"    # R4 — §17.1's Products axis; canonical: agentic_core.taxonomy.PRODUCTS
    name: str = ""
    concept: str = ""
    design: str = ""
    commercialisation: str = ""
    owner_id: str = "default"
    entity_type: str = "waqf_ltd_hybrid"   # legal/economic form: sole|ltd|plc|trust|waqf|multinational|nonprofit|charity|waqf_ltd_hybrid
    ship_output: bool = True   # §4 (W302) — auto-ship the §13 living body at birth
    # §4 (W304) — the FULL journey record survives establishment (defaults empty for the
    # standalone /establish path; honest stubs render when absent — never invented content).
    research: str = ""
    operations: str = ""
    selected_candidate: dict = {}
    stage_verifications: dict = {}
    #  W668 - the journey this establishment follows. With it, the candidate, the tie and the stage
    #  verifications are read from the platform's own record and the request's copies are ignored.
    journey_id: str = ""
    # W449 (refuter F2) — the journey's provenance (served_by count map, per-agent servers) is STORED
    # on the entity so the repo / webapp / mobile gates know who wrote the concept they measure.
    # Empty for the standalone /establish path: origin unknown → the gate runs as before.
    ai_provenance: dict = {}
    # W452 (P1.4) — Mode 3 human review gates configured at establishment (stage ids from the
    # lifecycle); a gated stage is PENDING at birth, and a pending gate holds the birth-ship.
    review_gates: list = []
    #  W1261 - the confirmation the journey this establishes was sent with (education only; never stored)
    adult_learners_confirmed: StrictBool = False
    #  W1504 - the second confirmation, for an establishment of a journey whose every call the floor served (the
    #  platform's own record of it says so); without it that establishment is refused (409). Never stored
    floor_served_confirmed: StrictBool = False


def _attach_delivery_swarm(entity: dict, vsb_id: str, name: str, problem: str,
                           domain: str, concept: str = "") -> None:
    """Give the VSB its own delivery swarm, COMPOSED FOR IT from its own record by the organisation designer (G109,
    P18.3; FU-3145, agentic_core/org/design.py): its AI CEO, a stage per active officer, its active centres and its
    Build-to-Order, each instruction read from the entity's recorded concept ("not stated" where it is silent). Birth
    writes the design on the entity (organisation_design) and derives its swarm_config from it (FU-3144). Until G109
    every VSB was given a copy of the platform's fixed four stages (W627, FU-532); an entity whose design cannot be
    made is still given those, and says so (organisation_design_error). The delivery org (Chief → AI CEO → C-Suite →
    CoE → BTO) is a runnable, owned Resource-Fabric resource. Shared by the blocking /establish and the SSE
    /establish/stream. Best-effort (never blocks establishment)."""
    try:
        from agentic_core.api import resource_fabric as rf
        stages = [dict(s) for s in rf.PLATFORM_DELIVERY_STAGES]     # W670 (R4.5) - the fallback, one definition
        composed = False
        try:
            from agentic_core.org import design as _design109
            stages = [dict(s) for s in _design109.at_birth(entity, name)["stages"]]
            composed = True
        except Exception as _e109:                       # noqa: BLE001 - said on the entity, never silent
            entity["organisation_design_error"] = (f"{type(_e109).__name__}: the organisation designer could not "
                                                   "read this record, so the platform's fixed four stages were "
                                                   "given")[:200]
        #  G108a (P18.2; FU-3162) - the business development path for this concept, as drafts read from its own
        #  record (agentic_core/org/bd.py): each step's lead seat and its state in the design; no commission is
        #  opened and nothing is sent. Said on the entity if it cannot be read, never silent.
        try:
            from agentic_core.org import bd as _bd108
            entity["business_development"] = _bd108.genesis_path(entity)
        except Exception as _e108:                       # noqa: BLE001 - said on the entity, never silent
            entity["business_development"] = {"error": f"{type(_e108).__name__}: the path was not drafted"[:200]}
        #  G108c (P18.2 clause 1; FU-3189) - the Business Development Plan: BDP's eight stages (the bdp engine's own
        #  stage table), each a draft read from this record ("not stated" where it is silent; no model is called, so
        #  nothing is invented), kept on the entity and read back by its owner through the BD routes. No commission is
        #  opened and no one is contacted. Said on the entity if it cannot be read, never silent.
        try:
            entity["business_development_plan"] = _bd108.genesis_bdp(entity)
        except Exception as _e108c:                      # noqa: BLE001 - said on the entity, never silent
            entity["business_development_plan"] = {"error": f"{type(_e108c).__name__}: the plan was not drafted"[:200]}
        # W492 (FU-188) - this tier list named the Chief as a trained twin model, which does not
        # exist; the Board's own wording is used everywhere now.
        org_tiers = ["Chief (the Owner's standing charter; no twin model is trained)", "AI CEO", "C-Suite", "Centre of Excellence",
                     "Build-to-Order"]
        cascade = rf.register_swarm(
            name=f"{name} — delivery swarm",
            context=(f"VSB: {name}\nMission: {problem}\nDomain: {domain}\n"
                     f"Concept: {(concept or problem)[:600]}"),
            usage_area="delivery", vsb_id=vsb_id, org=org_tiers,
            owner_id=entity.get("owner_id"),   # §14 (W324) — the cascade belongs to the entity's owner
            stages=stages,
        )
        entity["native_swarm"] = {
            "cascade_id": cascade["id"], "name": cascade["name"], "org": org_tiers,
            "stages": [s["role"] for s in cascade["stages"]],
            "run": "/api/v1/resources/swarm/run", "posture": "in-house-first",
            #  G109 (FU-3145) - whether the stages were composed for this entity, and by what
            "composed_by": "the organisation designer (agentic_core/org/design.py), from this entity's record"
                           if composed else None,
        }
    except Exception:
        pass


_NAME_STOP = {"the", "and", "for", "with", "that", "this", "from", "your", "have", "will", "our",
              "are", "but", "not", "can", "cannot", "keep", "lose", "every", "each", "into", "onto",
              "afford", "need", "needs", "want", "wants", "there", "their", "they", "them", "when",
              "what", "who", "how", "why", "all", "any", "some", "very", "just", "than", "then",
              "because", "while", "about", "over", "under", "more", "most", "less", "much", "many"}


def _slug_name(problem: str) -> str:
    """W450 (P1.2, ledger 1.2) — the floor's fallback name used to be `VSB — {problem[:40]}`: a
    hard cut mid-sentence with a trailing space, shipped as the enterprise's BRAND on every page,
    manifest, README and board pack. A neutral slug from the founder's own salient words, whole
    words only, no prefix, no trailing space — and marked pending so the founder is asked to name
    the enterprise before its body ships."""
    import re as _re
    # letters only (no promoted contractions), whole words only (a word longer than the slug can
    # hold is skipped, never cut — the refuter reproduced a 40-char mid-word cut on one long word)
    words = [w for w in _re.findall(r"[A-Za-z]{3,}", problem or "")
             if w.lower() not in _NAME_STOP and len(w) <= 24]
    pick = words[:3] or ["Venture"]
    slug = " ".join(w[:1].upper() + w[1:] for w in pick)
    while len(slug) > 40 and " " in slug:
        slug = slug.rsplit(" ", 1)[0]
    return slug.strip() or "Venture"


async def _derive_name(problem: str, domain: str, requested: str = "") -> tuple:
    """The VSB's name AND where it came from: ("founder" — given by the user; "model" — a model
    proposed it; "slug" — the floor could not, so a neutral slug from the founder's words stands
    in, PENDING the founder's own choice). The native engine's provenance marker / markdown
    headings / scaffold lines are filtered so an auto-named VSB never inherits them.
    Shared by the blocking /establish and the SSE /establish/stream."""
    name = (requested or "").strip()
    if name:
        return name, "founder"
    derived = await _q(
        "Propose ONE concise, brandable business name (2-4 words, no quotes, no preamble, no "
        f"markdown) for a venture that solves: {problem}\nDomain: {domain}\nReturn ONLY the name.",
        "genesis_vsb_name", user_text=(problem or None),
    )
    cand = ""
    for line in (derived or "").splitlines():
        s = line.strip().strip('"').strip("*").strip()
        low = s.lower()
        if (not s or s.startswith(("_[", "#", "-", ">")) or ":" in s
                or "native structured engine" in low or len(s.split()) > 6):
            continue
        cand = s[:60]
        break
    if cand:
        return cand, "model"
    return _slug_name(problem), "slug"


# W450 (P1.2, ledger 1.2 / R2.0 R2.1) — the body a floor journey ships. The floor composes each
# stage out of the requested headings, engine names and the problem's own bigrams; that text was
# stored as the enterprise's concept / design / commercialisation and printed on its public pages,
# BUSINESS_PLAN.md, the app data, the genome and the Cockpit Plan tab as if the enterprise had
# composed it. Now a field the floor served is REPLACED at establishment by an honest pending
# state — the founder's verbatim problem statement is always shipped; the scaffold never is. A
# field with no provenance (the standalone /establish path) is the caller's own writing and ships
# as given; a model-served field ships as given.
_PENDING_BODY = ("content pending the owned model — this enterprise has not yet composed its own {what}")
#  W593 (FU-423, corrected) — A FIELD NOBODY PROVIDED IS NOT A FIELD AWAITING THE OWNED MODEL. The first
#  pass gave both the sentence above, which says the floor composed something and a real model is awaited.
#  "Not provided at establishment" is the statement that is TRUE of an absent field, and it was already
#  here before this round narrowed it away.
_ABSENT_BODY = ("Not provided at establishment — no {what} was supplied and none has been composed since")
# W479 (FU-121 refutation 4) — the journey text the page saves as a deliverable (concept, research, design,
# operations, commercialisation). A gate certifying that text reads the servers of THESE agents only.
JOURNEY_BODY_AGENTS = ("genesis_concept", "genesis_research", "genesis_design", "genesis_operations", "genesis_commercial")


def engines_used_basis(served: dict) -> str:
    """What the journey's engine names are, and whether anything analysed anything on this run."""
    head = ("the lens names are headings named in ONE prompt, MJM is one further call, and gaas.v5 is the gate "
            "that screened the request - not one call per name. ")
    names = sorted(str(k) for k in (served or {}))
    if not names:
        return head + "No body stage of this journey was served, so the names say what was attempted."
    if all(n in ("native", "deterministic-floor") for n in names):
        return head + ("Every stage of this journey was served by the deterministic floor, so the names say what "
                       "was attempted: no engine analysed the challenge.")
    return head + "Served by: " + ", ".join(f"{k} ({served[k]} stage(s))" for k in names) + "."


def body_served_by(prov: dict, agents: tuple = JOURNEY_BODY_AGENTS) -> dict:
    """{server: count} over the body agents that were served (failed and absent agents contribute nothing)."""
    sba = (prov or {}).get("served_by_agent") or {}
    out: dict = {}
    for a in agents:
        s = sba.get(a)
        if s and s != "failed":
            out[s] = out.get(s, 0) + 1
    return out



# W506 (P2.8(1)) - how the journey renders a DERIVED branch as a stage. The keyword rules live in
# ai/native/orchestrator (shared with the swarm tree, so the two cannot drift); what belongs here is the
# stage's own prompt and the section structure `_verify_stage` measures it against, which is properly
# different from a swarm node's task.
_DERIVED_STAGE_SPECS = {
    "risk": {
        "agent": "genesis_risk",
        "sections": ["Risks", "Compliance & Assurance", "Mitigations"],
        "prompt": ("You are the IDBO Risk & Assurance engine. Assess THIS solution's risks and what assurance "
                   "it needs.\n\n## Risks\n## Compliance & Assurance\n## Mitigations"),
    },
    "economics": {
        "agent": "genesis_economics",
        "sections": ["Costs", "Value", "Economic Viability"],
        "prompt": ("You are the IDBO Economics engine. Say what this solution spends on, the value it creates and "
                   "what would have to be true for it to pay its way.\n\n## Costs\n## Value\n## Economic Viability\n\n"
                   + _FIGURES),
    },
    "implementation": {
        "agent": "genesis_implementation",
        "sections": ["Milestones", "Sequence", "Dependencies"],
        "prompt": ("You are the IDBO Delivery Planner. Produce a concrete, sequenced plan to implement this "
                   "solution.\n\n## Milestones\n## Sequence\n## Dependencies"),
    },
}

_BODY_AGENTS = (("concept", "genesis_concept", "concept"),
                ("design", "genesis_design", "design"),
                ("commercialisation", "genesis_commercial", "commercialisation"),
                ("operations", "genesis_operations", "operational intelligence"))


# W494 (FU-130) — this wording now lives in gaas.v5 so every intent-gate emitter shares it: the
# journey, both establish paths, the org cascade, the forge pipeline and the transformation
# orchestration all returned the same verdict while only this path said what it covered.
from agentic_core.gaas.v5 import (INTENT_GATE_SCOPE as _INTENT_GATE_SCOPE,
                                  intent_gate_result as _intent_gate_result)
_ESTABLISH_GATE_SCOPE = _INTENT_GATE_SCOPE
#  W735 (FU-853) - the door, stated on the record of every entity this journey establishes
_ESTABLISHED_THROUGH_GENESIS = ("established by the Genesis journey (POST /api/v1/genesis/establish or its streaming "
                                "door), which keeps a journey record, evidence and review gates before the entity exists")


def _capacity_at_birth() -> dict:
    """FU-1116 (W839) - the derived carrying capacity at this establishment, read and recorded, never enforced."""
    try:
        from agentic_core.molecular.work_budget import birth_reading
        return birth_reading()
    except Exception as exc:                        # noqa: BLE001 - a birth is not lost to the reading; said
        return {"consulted": False, "enforced": False,
                "basis": f"the carrying capacity could not be read at this birth ({type(exc).__name__})"}


async def _establish_gate_cleared3201(domain: str, what: str = "establishment"):
    """W3201 (review; the attestation-only gates) - the establish gate REFUSES. It used to be called and its verdict only
    recorded: a blocked, halted or flagged verdict, or a gate that raised, still established the enterprise. Only
    `allowed` goes on; a raised gate is 503 and any other verdict 403 (409 for a flagged output), before anything
    is stored. The gate still screens only the intent and domain (see `_establish_gate`), never the content."""
    async def _attest() -> str:
        return "VSB establishment attested under v16-Omega constitutional supervision."
    try:
        gov = await _GOV.intercept({"intent": "genesis_establish", "domain": domain}, _attest)
    except Exception as e:
        raise HTTPException(status_code=503, detail={
            "status": "refused", "gate_status": "gate_unavailable",
            "reason": f"the constitutional gate could not be reached ({type(e).__name__}), so this {what} did not run",
            "note": "Nothing was established or stored; try again once the gate answers."}) from None
    st = str(getattr(gov, "status", "") or "")
    if st != "allowed":
        raise HTTPException(status_code=409 if st == "partial" else 403, detail={
            "status": "refused", "gate_status": st or "no_verdict",
            "reason": (f"the constitutional gate answered '{st or 'no verdict'}'"
                       + (f": {gov.reason}" if getattr(gov, "reason", None) else "")),
            "note": f"Nothing was established or stored: a {what} the gate did not allow does not run."})
    return gov


def _establish_gate(gov) -> dict:
    """W460 — what the establish gate actually checked. It screens the constant intent string and the
    domain, never the enterprise's content, so it cannot attest constitutional alignment: that stays
    None (not assessed) whatever the gate returned, and the record carries the gate's real status and
    its scope. (It used to store gov.status == 'allowed' — true for every enterprise, and false only
    when the breaker was open, i.e. when nothing was evaluated at all.)"""
    # W494 — the inner verdict now comes from the ONE shared shape every intent-gate emitter uses, so
    # this record carries `screened` and `content_screened: False` in machine-readable form beside the
    # prose scope, and cannot drift from the other four emitters' wording.
    return {"constitutional_alignment": None,
            "constitutional_gate": _intent_gate_result(gov.status, gov.checkpoint_id)}


def _birth_gates(req: "EstablishRequest") -> dict:
    """W452 — the Mode 3 gate record at birth: validated stage ids, no decisions yet (pending)."""
    from fastapi import HTTPException as _HTTPExc
    stages = [str(s) for s in (req.review_gates or [])]
    bad = [s for s in stages if s not in _LIFECYCLE_STAGE_IDS]
    if bad:
        raise _HTTPExc(status_code=400, detail=f"unknown review-gate stage(s): {bad}; lifecycle stages are {_LIFECYCLE_STAGE_IDS}")
    return {"stages": stages, "decisions": {}}


#  W668 (ledger v16 R2.0, R2.1) - THE JOURNEY'S OWN RECORD OF WHAT IT MEASURED. The journey returned an id and
#  kept nothing: establish took the candidate, the stage verifications and the tie from the request, so the
#  page's two-step button lost the tie (it lives on the stage, not the candidate) and shipped "evidence-ranked"
#  over three identical candidates, and a caller could post a simulation score nobody ran and have it sealed
#  as simulated evidence. The record is what establish reads when it is given the journey's id.
_JOURNEY_ID_RE = __import__("re").compile(r"^jny-[0-9a-f]{12}$")


def _journey_store():
    from agentic_core.config import data_path
    p = data_path("genesis_journeys")
    p.mkdir(parents=True, exist_ok=True)
    return p


def _record_journey(journey_id: str, stage_5: Any, stage_verifications: Any, provenance: Any,
                    owner_id: str | None = None) -> None:
    """Never raises: a journey is not lost to a record that could not be written - and then establish finds
    no record and labels the evidence as the caller's, which is the true statement in that case.

    W1736 (merged round M19, FU-1869) - the record names its owner, stamped as an entity's is (entity_owner_stamp):
    the signed-in person with sign-in on, the configured single-user owner with it off."""
    try:
        from agentic_core.config import atomic_write_json
        from agentic_core import made_files
        if made_files.asker_ended():               # G186 step 4 - erased while the journey ran: it is not written back
            return
        s5 = stage_5 if isinstance(stage_5, dict) else {}
        atomic_write_json(_journey_store() / f"{journey_id}.json", {
            "journey_id": journey_id,
            "owner_id": owner_id,                  # W1736 - whose journey it is; read by _journey_visible1736
            **__import__("agentic_core.auth.owner_ids", fromlist=["binding"]).binding(owner_id),   # W2707 - its id
            "recorded_at": __import__("time").strftime("%Y-%m-%dT%H:%M:%SZ", __import__("time").gmtime()),
            "candidates": [c for c in (s5.get("candidates") or []) if isinstance(c, dict)],
            "tie": s5.get("tie"), "candidates_distinct": s5.get("candidates_distinct"),
            "selection_basis": s5.get("selection_basis"),
            "stage_verifications": stage_verifications if isinstance(stage_verifications, dict) else {},
            "ai_provenance": provenance if isinstance(provenance, dict) else {}})
    except Exception:                           # noqa: BLE001 - see the docstring: absence is then stated
        pass


def _read_journey(journey_id: str):
    import json as _json
    if not isinstance(journey_id, str) or not _JOURNEY_ID_RE.match(journey_id):
        return None
    try:
        return _json.loads((_journey_store() / f"{journey_id}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


#  W1736 (merged round M19; FU-1869, P5.1; it carries V44's W1217, "C6", with its refutation's fixes) - ONE JOURNEY
#  ESTABLISHES ONE ENTITY. Both establish doors minted a fresh id on every call and nothing marked the journey used, so
#  the same journey record established twice made two entities, and the page's own fallback did it whenever the stream
#  was cut after the entity was saved (its complete frame comes last). Now:
#    - the journey's record names its owner, and another person's journey is read as one with no record (W1075's
#      rule); a record from before this round names none and reads as the single-user owner's (W753's rule);
#    - one claim, taken under the journey file's store_lock before any id is minted, by /establish (and so the one-call
#      path, POST /journey with establish true, which calls it) and by /establish/stream at request time, outside its
#      generator, so a repeat is a real 409 before the stream starts (W452 F1). A journey already established answers
#      409 naming its entity, its message first (W597); one being established answers 409 "being established";
#    - the mark (established_vsb) is written as soon as the entity is saved, before the stream's later frames, so a
#      stream cut after the save leaves the mark; and a claim whose entity is saved but unmarked is read as established;
#    - a claim whose establishment raised before the entity was saved is released, so a retry succeeds; and a claim
#      whose entity is not saved within JOURNEY_CLAIM_BOUND_S (a stream the client left before it began, whose
#      generator never ran) is released by the next establish (the refutation's stale-claim rule): no journey is
#      blocked for good. An establish that names no journey is unchanged. Nothing is deleted or merged: duplicates
#      made before this round are left as they are, and no birth is refused on capacity (the ruling of 2026-11-19).
JOURNEY_CLAIM_BOUND_S = 900


def _journey_visible1736(rec: dict, user: Any) -> bool:
    """W1736 - may this caller read this journey record? user_can_access over its owner: with sign-in off, yes; with
    it on, the owner and an administrator. A record that names no owner is the single-user owner's (W753)."""
    from agentic_core.auth.core import user_can_access
    from agentic_core.config import single_user_owner
    if user is not None and not isinstance(user, dict):
        user = None
    #  W2707 - by the account id the record is bound to (auth/owner_ids.py); one not yet bound by the migration's rule,
    #  a record naming no owner read as the single-user owner's, as before
    from agentic_core.auth import owner_ids as _oi2707
    if not rec.get("owner_id") and not _oi2707.is_bound(rec):
        rec = {**rec, "owner_id": single_user_owner()["owner_id"]}
    return _oi2707.may_reach(user, rec, "owner_id",
                             _journey_store() / f"{rec.get('journey_id')}.json" if rec.get("journey_id") else None)


def _journey_for1736(req: Any):
    """W1736 - the record of the journey a request names, as its caller may read it: None when it names none, or
    another person's (one answer for both)."""
    rec = _read_journey(getattr(req, "journey_id", "") or "")
    if not isinstance(rec, dict):
        return None
    return rec if _journey_visible1736(rec, req.__dict__.get("_w1736_caller")) else None


def _entity_saved1736(vsb_id: str) -> bool:
    try:
        from agentic_core.api.vsb import _load_vsb
        return bool(_load_vsb(str(vsb_id)))
    except Exception:                       # noqa: BLE001 - an unreadable id is no saved entity
        return False


def already_established_detail(journey_id: str, vsb_id: str) -> dict:
    """W1736 - the 409 for a journey that already established an entity: its message first (W597)."""
    return {"message": f"This journey already established {vsb_id}; nothing new was made.",
            "vsb_id": vsb_id, "journey_id": journey_id, "already_established": True,
            "open": f"/vsb-cockpit?vsb={vsb_id}"}


def _claim_journey(req: Any, user: Any) -> dict | None:
    """W1736 - claim the journey a request names before an entity id is minted, under the journey file's lock.
    Returns {journey_id, vsb_id} (the id the establishment is to use), or None when the request names no journey
    record this caller may read (unchanged: such an establish claims nothing). Raises 409 for a journey already
    established, or being established within the bound."""
    import json as _json
    import time as _t
    from agentic_core.config import atomic_write_json, store_lock
    jid = getattr(req, "journey_id", "") or ""
    if not isinstance(jid, str) or not _JOURNEY_ID_RE.match(jid):
        return None
    path = _journey_store() / f"{jid}.json"
    with store_lock(path):
        try:
            rec = _json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if not isinstance(rec, dict) or not _journey_visible1736(rec, user):
            return None                                     # W1075 - another person's journey names nothing here
        done = rec.get("established_vsb")
        cl = rec.get("establishing") if isinstance(rec.get("establishing"), dict) else None
        if not done and cl and cl.get("vsb_id") and _entity_saved1736(cl["vsb_id"]):
            #  saved and not marked (the mark could not be written): it is established, and now marked
            done = str(cl["vsb_id"])
            rec.update({"established_vsb": done, "established_at": _t.strftime("%Y-%m-%dT%H:%M:%SZ", _t.gmtime())})
            rec.pop("establishing", None)
            atomic_write_json(path, rec)
        if done:
            raise HTTPException(status_code=409, detail=already_established_detail(jid, str(done)))
        try:
            since = float((cl or {}).get("since") or 0)
        except (TypeError, ValueError):
            since = 0.0
        if cl and cl.get("vsb_id") and _t.time() - since < JOURNEY_CLAIM_BOUND_S:
            raise HTTPException(status_code=409, detail={
                "message": (f"This journey is being established as {cl['vsb_id']}, and that entity is not saved yet; "
                            f"nothing new was made. Try again once it is saved, or after "
                            f"{JOURNEY_CLAIM_BOUND_S // 60} minutes if it never is."),
                "vsb_id": str(cl["vsb_id"]), "journey_id": jid, "already_established": False,
                "being_established": True})
        vsb_id = f"vsb-{_uuid.uuid4().hex[:10]}"
        rec["establishing"] = {"vsb_id": vsb_id, "since": _t.time()}
        try:
            atomic_write_json(path, rec)
        except OSError as e:
            raise HTTPException(status_code=503, detail=(
                f"This journey's record could not be written ({e.__class__.__name__}), so it was not claimed and "
                f"nothing was established: try again.")) from e
    return {"journey_id": jid, "vsb_id": vsb_id}


def _mark_established1736(claim: dict | None) -> None:
    """W1736 - the journey names its entity, written as soon as the entity is saved. Never raises: an entity saved is
    not lost to a mark not written, and the next claim reads a saved, unmarked claim as established."""
    if not claim:
        return
    import json as _json
    import time as _t
    try:
        from agentic_core.config import atomic_write_json, store_lock
        path = _journey_store() / f"{claim['journey_id']}.json"
        with store_lock(path):
            rec = _json.loads(path.read_text(encoding="utf-8"))
            if isinstance(rec, dict) and not rec.get("established_vsb"):
                rec.update({"established_vsb": claim["vsb_id"],
                            "established_at": _t.strftime("%Y-%m-%dT%H:%M:%SZ", _t.gmtime())})
                rec.pop("establishing", None)
                atomic_write_json(path, rec)
    except Exception:                       # noqa: BLE001 - see the docstring
        pass

def _save_claimed1736(vsb_mod: Any, entity: dict, claim: dict | None) -> dict | None:
    """W1736 (review 1) - the entity is saved only while this establishment still holds its journey's claim, checked
    and marked under the journey file's lock, so a claim released by the bound (a slow but live establishment) and
    taken by another cannot make a second entity: whichever saves first is the journey's entity, and the other is
    refused. Returns None once saved (and marked), else the 409 detail naming the journey's entity. An establishment
    that names no journey saves as before. A mark that could not be written leaves a saved, unmarked claim, which the
    next claim reads as established."""
    #  V07 (W2810, P13.11) - THE BIRTH: the entity's profile is appended by this write (vsb._save_vsb, the one writer;
    #  agentic_core/assurance/entity.py on_write), marked here as the birth. R10's genesis_hook moves this one line
    from agentic_core.org.genesis_hook import born as _birth2810
    if not claim:
        with _birth2810(entity.get("vsb_id")):
            vsb_mod._save_vsb(entity)
        return None
    import json as _json
    import time as _t
    from agentic_core.config import atomic_write_json, store_lock
    path = _journey_store() / f"{claim['journey_id']}.json"
    with store_lock(path):
        try:
            rec = _json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            rec = None
        rec = rec if isinstance(rec, dict) else {}
        done = rec.get("established_vsb")
        cl = rec.get("establishing") if isinstance(rec.get("establishing"), dict) else {}
        if done and str(done) != claim["vsb_id"]:
            return already_established_detail(claim["journey_id"], str(done))
        if not done and cl.get("vsb_id") != claim["vsb_id"]:
            other = str(cl.get("vsb_id") or "")
            return {"message": (f"This journey's claim passed to {other or 'another establishment'} after "
                                f"{JOURNEY_CLAIM_BOUND_S // 60} minutes, so {claim['vsb_id']} was not saved; nothing "
                                f"new was made."),
                    "vsb_id": other or None, "journey_id": claim["journey_id"], "already_established": False,
                    "being_established": bool(other)}
        with _birth2810(entity.get("vsb_id")):
            vsb_mod._save_vsb(entity)
        if not done:
            try:
                rec.update({"established_vsb": claim["vsb_id"],
                            "established_at": _t.strftime("%Y-%m-%dT%H:%M:%SZ", _t.gmtime())})
                rec.pop("establishing", None)
                atomic_write_json(path, rec)
            except Exception:               # noqa: BLE001 - the entity is saved; the next claim reads it as established
                pass
    return None


def _release_claim1736(claim: dict | None) -> None:
    """W1736 - after an establishment, its claim is let go unless its entity was saved: a raise before the save
    leaves the journey free for a retry. Never raises."""
    if not claim:
        return
    import json as _json
    try:
        from agentic_core.config import atomic_write_json, store_lock
        path = _journey_store() / f"{claim['journey_id']}.json"
        with store_lock(path):
            rec = _json.loads(path.read_text(encoding="utf-8"))
            cl = rec.get("establishing") if isinstance(rec, dict) else None
            if (isinstance(cl, dict) and cl.get("vsb_id") == claim["vsb_id"] and not rec.get("established_vsb")
                    and not _entity_saved1736(claim["vsb_id"])):
                rec.pop("establishing", None)
                atomic_write_json(path, rec)
    except Exception:                       # noqa: BLE001 - a claim not released is released by the bound
        pass
    if _entity_saved1736(claim["vsb_id"]):
        _mark_established1736(claim)


def _claims_journey1736(fn):
    """W1736 - /establish (and the one-call path, which calls it) takes the journey's claim before its body runs and
    lets it go after, unless its entity was saved. The caller is kept on the request for the journey's readers."""
    import functools

    @functools.wraps(fn)
    async def _inner(*args, **kwargs):
        req = kwargs.get("req", args[0] if args else None)
        user = kwargs.get("user", args[1] if len(args) > 1 else None)
        user = user if isinstance(user, dict) else None
        claim = None
        if req is not None:
            req.__dict__["_w1736_caller"] = user
            claim = _claim_journey(req, user)
            req.__dict__["_w1736_claim"] = claim
        try:
            return await fn(*args, **kwargs)
        finally:
            _unregistered_unsaved2089(req)   # G62 (FU-2089) - the roster entry of an entity not saved, undone
            _release_claim1736(claim)
    return _inner


def _released_after1736(stream_fn, claim: dict | None):
    """W1736 - the establish stream's body, its claim let go when the stream ends unless its entity was saved. A
    stream whose body never runs (the client left before it began) leaves the claim to the bound."""
    if not claim:
        return stream_fn

    async def _released():
        try:
            async for _x in stream_fn():
                yield _x
        finally:
            _release_claim1736(claim)
    return _released


def _apply_journey_record(req: "EstablishRequest") -> dict:
    """Replace the request's evidence with the journey's own record when there is one; say which it was.

    Returns the evidence source, stored on the entity and printed in its EVIDENCE.md. Idempotent."""
    if req.__dict__.get("_w668_evidence_source"):
        return req.__dict__["_w668_evidence_source"]
    rec = _journey_for1736(req)          # W1736 - another person's journey is answered as a journey with no record
    if rec:
        cands = rec.get("candidates") or []
        want = (req.selected_candidate or {}).get("id") if isinstance(req.selected_candidate, dict) else None
        pick = next((c for c in cands if want is not None and c.get("id") == want), cands[0] if cands else {})
        req.selected_candidate = ({**pick, "tie": rec.get("tie"),
                                   "candidates_distinct": rec.get("candidates_distinct"),
                                   "selection_basis": rec.get("selection_basis")} if pick else {})
        req.stage_verifications = rec.get("stage_verifications") or {}
        if rec.get("ai_provenance"):
            req.ai_provenance = {**rec["ai_provenance"], "body_served_by": body_served_by(rec["ai_provenance"])}
        src = {"source": "journey_record", "journey_id": rec.get("journey_id"),
               "basis": (f"read from this platform's own record of journey {rec.get('journey_id')} - not from "
                         f"the establish request")}
    elif (req.selected_candidate or req.stage_verifications):
        src = {"source": "caller", "journey_id": (getattr(req, "journey_id", "") or None),
               "basis": ("supplied in the establish request; this platform holds no journey record for it and "
                         "measured none of it")}
    else:
        src = {"source": "none", "journey_id": None, "basis": "no candidate or stage evidence was supplied"}
    req.__dict__["_w668_evidence_source"] = src
    return src


def _resolve_body_fields(req: "EstablishRequest") -> tuple:
    """Replace floor-served body fields on `req`; return ({field: floor-pending?}, {field: absent?}).

    TWO MAPS, because they are two facts with different readers. `body_pending` means the floor composed
    this section and a real model is awaited - `_derived_status` turns any true value into the entity
    status "body pending", so widening it to cover absence would have made every entity body-pending
    forever (no establish path provides §4.7 operations) and taken FU-425's operating count back to a
    structural zero in the round that fixed it. `body_absent` means nobody ever provided the section.
    `_derived_stage` reads both; everything else keeps the meaning it already had.
    """
    from agentic_core.vbs.quality import floor_served
    prov = req.ai_provenance or {}
    sba = prov.get("served_by_agent") or {}
    all_floor = (not sba) and floor_served(prov.get("served_by"))
    pending: dict = {}
    absent: dict = {}
    for field, agent, what in _BODY_AGENTS:
        text = getattr(req, field, "") or ""
        #  W593 (FU-423, M1 R2.1) — AN EMPTY FIELD IS PENDING TOO. `is_floor` requires text to EXIST, so a
        #  section the founder left empty was recorded `False` — "not awaiting the owned model" — and
        #  `_derived_stage` then found no gap and reported "every §4 section on this entity is composed"
        #  for an entity with no concept, design or commercialisation. The stage derivation is correct
        #  given an accurate map; the map was wrong, so the fix belongs here and every sentence downstream
        #  becomes true without being touched. The two conditions stay SEPARATE because `is_floor` answers
        #  a different question for its own callers: text that exists and was composed by the floor.
        _empty = not text.strip()
        is_floor = (not _empty) and (sba.get(agent) == "native" if sba else all_floor)
        pending[field] = is_floor
        absent[field] = _empty
        if is_floor:
            setattr(req, field, _PENDING_BODY.format(what=what))
        #  AN ABSENT FIELD IS LEFT EMPTY. The first pass wrote a placeholder into it, and every
        #  downstream reader then saw content where there was none: a fourth §4.7 objective was seeded,
        #  the board pack called an entity with no concept "blueprint"-sourced and dropped "no concept
        #  recorded yet", and OPERATIONS.md stopped saying it was not provided. The text belongs to the
        #  RENDERERS, which already have a true sentence for an empty field; the resolver records the
        #  fact and writes nothing.
    return pending, absent


def _seed_plan_from_journey(vsb_id: str, name: str, req: "EstablishRequest", entity: dict) -> None:
    """§4×§5 (W315) — ONE plan-seeding core for BOTH establish paths. The SSE path (the UI's
    primary) previously birthed entities whose Chief-owned Business Plan opened with an EMPTY
    concept and no §4.7 operations objective, because this logic lived only inline in the
    blocking path. Best-effort: a plan fault never loses an establishment."""
    try:
        from agentic_core.api import business_plan as bp_mod
        import time as _time
        import uuid as _uuid
        plan = bp_mod._load(vsb_id)
        plan["owner"] = req.owner_id
        #  W2704 (an adviser demo) - each text is cut where a sentence ends, never at a count of characters: the
        #  seeded plan's opening read "...no rea." and "A demo exam"
        from agentic_core.api.vsb import cut_whole as _whole, ended as _ended
        plan["executive_summary"] = (
            #  W656 (ledger v15 R2.4) - what establishment DID. "living" and "self-running" were written into
            #  every plan whatever the entity's derived status turned out to be.
            _ended(f"{name} is a VSB IDBO established to solve: {_whole(req.problem, 200)}")
            + (f" Go-to-market & operating model: {_ended(_whole(req.commercialisation, 280))}" if req.commercialisation else "")
        ).strip()[:1200]
        plan["concept"] = (req.concept or f"Optimal solution concept for: {_whole(req.problem, 160)}").strip()[:1200]
        plan["vision"] = f"A {req.entity_type} VSB IDBO to commercialise this solution beneficently."
        plan["mission"] = f"Deliver: {_whole(req.problem, 160)}"
        plan["strategy"] = _facts1830.PLAN_STRATEGY                      # W1830 (G14): one source per fact
        # W450 (P1.2) — who wrote the opening, and which fields are still pending the owned model
        # W505 (FU-158, S1.24 + S3.13) — WHAT WROTE EACH FIELD. Every field above is a code template filled
        # from the establish request: an f-string with the problem statement dropped into it. Neither the Chief
        # nor a model composed any of it, yet both pages head the block "Chief's Opening" and read
        # `served_by`, which describes the ENTITY's serving resource and is null on this path. So the badge
        # said nothing while the heading claimed authorship. `served_by` keeps its meaning for its existing
        # readers; the per-field truth is ADDED beside it.
        _templated = ["executive_summary", "vision", "mission", "strategy"]
        # §4 (W574, M1 R3.0) — A PENDING PLACEHOLDER IS NOT THE OWNER'S WORDS. This tested only
        # whether the concept was BLANK, so the platform's own pending-body text ("content pending
        # the owned model — this enterprise has not yet composed its own concept") passed through
        # establish and was stamped `owner_supplied`, and the opening then told the reader in so many
        # words that the concept was the Owner's. A sentence no person wrote, published under a named
        # person — and that attribution is the only thing holding up the heading "Chief's Opening".
        # `_is_unset` is the repo's existing test for exactly this: empty OR the pending marker.
        from agentic_core.api.business_plan import _is_unset as _concept_unset
        #  BLANK and PENDING-MARKER are both "not the Owner's words", but they are not the same fact
        #  and the sentence below says which: a blank concept was filled from the establish template,
        #  while a pending marker is the platform's own placeholder passed straight through.
        _concept_is_placeholder = bool((req.concept or "").strip()) and _concept_unset(req.concept)
        if _concept_unset(req.concept):
            _templated.append("concept")
        plan["provenance"] = {**_reply_evidence(), 
            "served_by": (entity.get("ai_provenance") or {}).get("served_by") or None,
            "body_pending": [k for k, v in (entity.get("body_pending") or {}).items() if v],
            "name_source": entity.get("name_source"),
            "field_sources": {f: ("establish_template" if f in _templated else "owner_supplied")
                              for f in ("executive_summary", "concept", "vision", "mission", "strategy")},
            "templated_fields": _templated,
            "opening_written_by": (
                "code templates filled from the establish request — not the Chief, and not a model. "
                + ("The concept is the Owner's own words. " if "concept" not in _templated else "")
                + ("The concept field holds the platform's own pending-body text, which is not the "
                   "Owner's words and was composed by nobody. " if _concept_is_placeholder else "")
                + "Edit any field to replace it with your own; a model or the Chief has composed nothing here."),
        }
        plan.setdefault("objectives", [])
        if not plan["objectives"]:
            for _title in _facts1830.SEEDED_OBJECTIVES:                       # W1830 (G14)
                plan["objectives"].append({
                    "id": f"obj-{_uuid.uuid4().hex[:8]}", "title": _title, "kpi": "", "timeline": "",
                    "owner_role": "AI CEO", "progress_pct": 0, "status": "planned", "reviews": [],
                    "draft": True, "source": bp_mod.SEEDED_DRAFT_SOURCE,      # W695: a draft does not gate
                    "created_at": _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime()),
                })
        # §4 (W304) — the journey's operational intelligence seeds a REAL plan objective (only
        # when genuinely provided — never an invented one, never a duplicate).
        if req.operations.strip() and not any(
                o.get("source") == "genesis_journey.operations" for o in plan["objectives"]):
            plan["objectives"].append({
                "id": f"obj-{_uuid.uuid4().hex[:8]}",
                "title": "Operationalise per the journey's §4.7 operational intelligence",
                "kpi": "operational readiness delivered", "timeline": "next review",
                "owner_role": "Business Transformation Office", "progress_pct": 0,
                "status": "planned", "reviews": [],
                "source": "genesis_journey.operations",
                "created_at": _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime()),
            })
        bp_mod._save(plan)
        entity["business_plan_scope"] = vsb_id
    except Exception:
        pass


def _refuse_vetoed_candidate(req: "EstablishRequest") -> None:
    """W485 (refutation) — THE VETO MUST HOLD AT THE WRITER THAT CREATES THE ENTERPRISE.

    The round stopped the one-call journey (`journey(establish=True)`), and left the two-step path
    untouched: the page POSTs /genesis/establish (or its /stream twin) with
    `selected_candidate = candidates[0]`, and when EVERY candidate is vetoed that IS the vetoed one
    (the sort puts disqualified last, so with all disqualified the first is simply top-scoring). A
    living VSB was created from it, registered on the roster, shipped, and its EVIDENCE.md presented
    the vetoed approach as "Selected Candidate (§4.5 evidence-ranked)". The page showed the veto, the
    payload said blocked, and the one control that creates the enterprise ignored both.

    A screen whose refusal the next writer ignores is not a screen. Both paths refuse here.
    """
    cand = req.selected_candidate or {}
    if not isinstance(cand, dict):
        return
    screen = cand.get("screen") if isinstance(cand.get("screen"), dict) else {}
    if screen.get("disqualified") or cand.get("blocked_by_screen"):
        raise HTTPException(status_code=409, detail={
            "error": "blocked_by_screen",
            "candidate": cand.get("id"),
            "note": ("the selected approach was VETOED by the §11 screen, so no enterprise is "
                     "established from it. Re-run the journey with a subject the screen does not "
                     "refuse, or select an eligible candidate."),
            "verdicts": {k: v for k, v in (screen.get("verdicts") or {}).items()},
        })


@router.post("/establish")
@_declares_journey_class                  # W1242 - its calls carry the class the request declares
@_claims_journey1736                      # W1736 - one journey establishes one entity
async def genesis_establish(req: EstablishRequest, user: dict | None = Depends(get_current_user)):
    """
    Instantiate a living VSB IDBO entity from a Genesis journey blueprint — the
    headline deliverable: Workstation *generates* the user's own Enterprise IDBO.
    The entity is persisted into the shared VSB store, so it appears in /api/v1/vsb
    and its dashboard, with its DNA encoded into the epigenetic genome registry.
    """
    #  P3.26 clause (1) — AN UNRESOLVABLE PARENT IS REFUSED HERE, and here is the only place it can be.
    #  NOT in register(): enrich_vsb_entity calls it inside `except Exception: pass` because enrichment must
    #  never block generation, so a refusal raised there is SWALLOWED and the entity created parentless in
    #  silence - this item's own defect wearing a fix's costume. The detail carries `message` first because a
    #  dict detail reaching a page as a React child throws (W597).
    #  W1744 (M18; FU-1906 part b) - THE SCREEN AT THIS DOOR, before anything is composed or stored
    _screen1744(req)
    from agentic_core.economy.living_vsbs import resolve_parent as _rp, PARENT_UNRESOLVED as _PU
    _lin_chk = _rp(getattr(req, "parent_vsb", "") or "")
    #  W1075 - another person's entity as the parent is answered as a parent that does not exist
    from agentic_core.api.vsb import names_anothers_entity as _nae1075
    if _lin_chk["state"] != _PU and _nae1075(getattr(req, "parent_vsb", "") or "", user):
        from agentic_core.economy.living_vsbs import parent_unresolved as _pun1075
        _lin_chk = _pun1075(str(getattr(req, "parent_vsb", "") or "").strip())
    if _lin_chk["state"] == _PU:
        raise HTTPException(status_code=409, detail={
            "message": (f"Not established: the stated parent {getattr(req, 'parent_vsb', '')!r} is not on "
                        f"the living roster, so this entity would claim a parent that never existed."),
            "stated_parent": getattr(req, "parent_vsb", ""),
            "basis": _lin_chk["basis"],
        })
    # §17.5 user isolation — with auth enabled, the established VSB's owner is ALWAYS the
    # authenticated user (server-side stamp). W753 (FU-1048) - with it off, a request that names no owner (the
    # Genesis page names none, and the model's default is the old label) is stamped with the configured
    # single-user owner, never the label.
    _own753 = entity_owner_stamp(user, req.owner_id)
    req.owner_id = _own753["owner_id"]
    _apply_journey_record(req)         # W668 - the platform's record first, so the veto reads the real candidate
    _refuse_vetoed_candidate(req)      # W485 — a vetoed approach establishes nothing
    _refuse_unconfirmed_floor1504(req)   # W1504 - a journey no model wrote is established only on a second confirmation
    import uuid as _uuid
    import time as _time
    from agentic_core.api import vsb as vsb_mod

    #  W1736 - the id the journey's claim minted, when the request names a journey; a fresh one when it names none
    vsb_id = (req.__dict__.get("_w1736_claim") or {}).get("vsb_id") or f"vsb-{_uuid.uuid4().hex[:10]}"
    req.__dict__["_g62_vsb_id"] = vsb_id     # G62 (FU-2089) - its roster entry is undone if the entity is not saved
    birth_gates = _birth_gates(req)                    # W452 — Mode 3 gates at birth (validated first)
    body_pending, body_absent = _resolve_body_fields(req)   # W450 — floor scaffold never becomes the body
    name, name_source = await _derive_name(req.problem, req.domain, req.name)

    gov = await _establish_gate_cleared3201(req.domain)    # W3201 (review) - a gate that does not allow refuses

    genome_spec = {
        "vsb_id": vsb_id,
        "origin": "genesis_journey",
        "problem": req.problem,
        "domain": req.domain,
        "realm": req.realm,
        #  W655 (ledger v15 R5.0) - the realm the RUN used, beside the one sent. A value outside the four was
        #  recorded as given while every prompt was built with the default.
        "realm_used": normalise_realm(req.realm),
        "realm_recognised": _is_realm(req.realm),
        #  R4 — the product axis is recorded, not inferred; an unknown value falls to the default
        #  rather than being stored as given, so a reader never sees a product this platform has not
        #  declared (taxonomy.PRODUCTS is the canon).
        "product": normalise_product(getattr(req, "product", "reactor")),
        "product_label": PRODUCT_LABELS.get(normalise_product(getattr(req, "product", "reactor"))),
        #  W619 (FU-502, M2 v8 R5.3) — whether anyone CHOSE the product. Every journey recorded 'reactor', the
        #  model default, and no surface could send another value, so the record read as a choice nobody made.
        #  W655 (R5.0) - a value that is not a product was replaced by the default and still stamped as chosen
        "product_source": (("chosen by the caller"
                            if normalise_product(getattr(req, "product", "reactor")) == str(getattr(req, "product", "")).strip().lower()
                            else f"the default - the value sent ('{str(getattr(req, 'product', ''))[:40]}') is not one of the products")
                           if "product" in (getattr(req, "model_fields_set", None) or set())
                           else "the default - no product was chosen"),
        "concept": req.concept[:1000],
        "design": req.design[:1000],
        "commercialisation": req.commercialisation[:1000],
        **_establish_gate(gov),
    }
    try:
        vsb_mod._genome_registry.store_epigenetic_pattern(pattern_id=vsb_id, data=genome_spec, layer=1)
    except Exception:
        pass

    entity = {
        "vsb_id": vsb_id,
        "name": name,
        "challenge": req.problem,
        "domain": req.domain,
        "realm": req.realm,
        #  W655 (ledger v15 R5.0) - the realm the RUN used, beside the one sent. A value outside the four was
        #  recorded as given while every prompt was built with the default.
        "realm_used": normalise_realm(req.realm),
        "realm_recognised": _is_realm(req.realm),
        #  R4 — the product axis is recorded, not inferred; an unknown value falls to the default
        #  rather than being stored as given, so a reader never sees a product this platform has not
        #  declared (taxonomy.PRODUCTS is the canon).
        "product": normalise_product(getattr(req, "product", "reactor")),
        "product_label": PRODUCT_LABELS.get(normalise_product(getattr(req, "product", "reactor"))),
        #  W619 (FU-502, M2 v8 R5.3) — whether anyone CHOSE the product. Every journey recorded 'reactor', the
        #  model default, and no surface could send another value, so the record read as a choice nobody made.
        #  W655 (R5.0) - a value that is not a product was replaced by the default and still stamped as chosen
        "product_source": (("chosen by the caller"
                            if normalise_product(getattr(req, "product", "reactor")) == str(getattr(req, "product", "")).strip().lower()
                            else f"the default - the value sent ('{str(getattr(req, 'product', ''))[:40]}') is not one of the products")
                           if "product" in (getattr(req, "model_fields_set", None) or set())
                           else "the default - no product was chosen"),
        "scope": "commercialise",
        "owner_id": req.owner_id,
        "owner_stamped": True, "owner_stamp_basis": _own753["owner_stamp_basis"],   # W753 (FU-1048)
        # §4.8 (W496, FU-100) - derived below from the gates, the body-pending map and whether
        # anything actually tends the entity; a literal here was a claim about a state nobody checked
        "status": "pending derivation",
        # §4 (W573, M1 R2.1) - AND SO IS THE STAGE, which that round left behind one line below the
        # status it fixed. "commercialise" was written here on every entity at birth and printed by
        # three readers beside a status of "body pending". `scope` above is the ambition and stays.
        "stage": "pending derivation",
        "genome_spec": genome_spec,
        "epigenetic_traits": {"domain": req.domain, "origin": "genesis"},
        "generation": 0,
        #  W735 (FU-853) - WHICH DOOR MADE THIS ENTITY, on its own record, as the spawn route has written since W672
        "established_through": "genesis_journey",
        "established_through_basis": _ESTABLISHED_THROUGH_GENESIS,
        "ceo_specification": (req.commercialisation or req.concept)[:2000], "ceo_specification_source": "founder_input",   # W670 (R3.0)
        "swarm_config": {
            "CEO": f"AI CEO — {name}",
            "CFO": _facts1830.C_SUITE_REMITS["CFO"],                          # W1830 (G14): one source per fact
            "CTO": _facts1830.C_SUITE_REMITS["CTO"],
            "CMO": "Go-to-market and demand generation",
            "CLO": _facts1830.C_SUITE_REMITS["CLO"],
            #  G107 review - the centres it was born with, and the catalogue's others LATENT (swarm.entity_coe_template)
            **_entity_coe107(_facts1830.COE_UNITS),
        },
        "genesis_blueprint": {
            "concept": req.concept,
            "design": req.design,
            "commercialisation": req.commercialisation,
        },
        # §4 (W304) — the FULL journey record survives establishment (untruncated; empty for
        # the standalone path — honest stubs render in the repo, never invented content).
        "genesis_journey": {
            "research": req.research,
            "operations": req.operations,
            "selected_candidate": req.selected_candidate,
            "stage_verifications": req.stage_verifications,
            "evidence_source": _apply_journey_record(req),      # W668 - whose figures these are
        },
        "ai_provenance": dict(req.ai_provenance or {}),   # W449 — who served the body (F2)
        "review_gates": birth_gates,                        # W452 — Mode 3 gates, set at birth
        # W450 (P1.2) — the name's source (founder / model / slug) and which body fields are
        # pending the owned model; a slug name is PENDING the founder's choice.
        "name_source": name_source, "name_pending": name_source == "slug",
        "body_pending": body_pending, "body_absent": body_absent,
        "ship_requested": bool(req.ship_output),
        "governance": _intent_gate_result(gov.status, gov.checkpoint_id),
        "created_at": _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime()),
    }
    # Every generated VSB IDBO entity gets its own Board of Directors, chaired by a
    # Chief that is the digital twin of THIS VSB's owner (governs the AI CEO arms-length).
    try:
        from agentic_core.api import board as board_mod
        #  P3.11 clause (4) — THE DOMAIN REACHES THE COMPOSITION. `domain` was added to board_for_owner
        #  with an empty default so no existing caller changed, and the consequence was that NO caller
        #  passed one: A.8's eight-attribute executive board was composed for nobody, including the
        #  Religion-domain entity it was written for. A composition no caller requests is not a
        #  composition, however correct the function is.
        entity["board"] = board_mod.board_for_owner(req.owner_id, f"Commercialise: {req.problem[:120]}",
                                                   domain=getattr(req, "domain", "") or "")
    except Exception:
        pass
    # Initialise the VSB's living economic metabolism in its selected legal/economic form.
    try:
        from agentic_core.economy.metabolism import EconomicMetabolism
        _metab = EconomicMetabolism(vsb_id, req.entity_type, req.owner_id)
        entity["economy"] = {
            "entity_type": req.entity_type,
            "entity_name": _metab.template["name"],
            "waterfall": _metab.waterfall,
            "capital_preserved": _metab.template["capital_preserved"],
            "currency": "WST (virtual)",
        }
    except Exception:
        pass
    # §4 — register the established VSB as a LIVING entity the organism autonomously tends (the heartbeat
    # will continually run its virtual economy cycles), so it "operates, improves and evolves forever".
    try:
        from agentic_core.economy.living_vsbs import register as _register_living
        #  P3.26 clause (1) — THE PARENT IS PASSED HERE TOO. This call is the fifth creation path and
        #  the only one that does not go through enrich_vsb_entity, so adding the field and the
        #  refusal without this line left the lineage unrecorded on the very route the guard drives.
        #  Caught by driving HTTP: register()'s own unit behaviour was already correct.
        _register_living(vsb_id, name, req.entity_type, req.domain, req.owner_id,
                        parent_vsb=getattr(req, 'parent_vsb', '') or '')
        # W475 (ledger v4 R2.0) — the present tense is earned only when the heartbeat's economy lever is ON; it is
        # off by default, so only the birth cycle ran and the founder was told the organism was tending the VSB.
        from agentic_core.economy.living_vsbs import living_statement
        entity["living"] = living_statement()
    except Exception as _exc:
        # W472 (refutation) — a refused registration is SAID on the entity, never silently dropped
        entity["living"] = {"registered": False, "reason": f"{_exc.__class__.__name__}: {str(_exc)[:160]}",
                            "note": _facts1830.NOT_ON_ROSTER_NOTE}             # W1830 (G14)
    # W315 — the ONE shared plan-seeding core (both establish paths call it)
    _seed_plan_from_journey(vsb_id, name, req, entity)
    _attach_delivery_swarm(entity, vsb_id, name, req.problem, req.domain, req.concept)
    # §4.8 (W496, FU-100) - the status is decided from the facts, after the facets attach
    _st, _st_basis = vsb_mod._derived_status(entity)
    entity["status"] = _st
    entity["status_basis"] = _st_basis
    # §4 (W573, M1 R2.1) - and the stage, from the same facts and in the same place
    _sg, _sg_basis = vsb_mod._derived_stage(entity)
    entity["stage"] = _sg
    entity["stage_basis"] = _sg_basis
    #  W1736 - saved only while this establishment holds the journey's claim, and marked with it (review 1)
    _lost1736 = _save_claimed1736(vsb_mod, entity, req.__dict__.get("_w1736_claim"))
    if _lost1736:
        raise HTTPException(status_code=409, detail=_lost1736)

    try:
        from agentic_core.organism.biobus import biobus
        biobus.fire_signal("motor", "genesis.establish", f"VSB established: {vsb_id} — {name}", 0.9)
    except Exception:
        pass

    # §3×§8×§12 (W309) — BIRTH IS ALIVE: the newborn's first §11 screen + first governed economy
    # cycle run AT establishment (the same paths the heartbeat rotates), so the entity enters the
    # organism's living loops immediately instead of waiting inert for its first rotation. Runs
    # BEFORE the birth ship so the shipped body reflects the entity WITH its first vitals.
    birth_vitals: Dict[str, Any] = {}
    birth_vitals["capacity_at_birth"] = _capacity_at_birth()      # FU-1116 (W839) - consulted, never enforced
    try:
        from agentic_core.organism.heartbeat import screen_living_vsb
        birth_vitals["first_screen"] = screen_living_vsb(vsb_id)
    except Exception as exc:
        birth_vitals["first_screen"] = {"error": str(exc)[:160]}
    #  W663 (FU-690) - the status was derived above, BEFORE this screen existed. Derived again now, so an
    #  entity born from a subject the screen fails says it is held, in its record and in this answer.
    try:
        vsb_mod._save_vsb(vsb_mod._rederive(entity))
    except Exception:                              # noqa: BLE001 - the birth is not lost to a re-derive
        pass
    try:
        from agentic_core.economy.living_vsbs import operate_vsb
        birth_vitals["first_cycle"] = operate_vsb(vsb_id, source="establishment")   # W656 (R2.5)
    except Exception as exc:
        birth_vitals["first_cycle"] = {"error": str(exc)[:160]}

    # §4 (W302) — the ONE continuous workflow ships the newborn's WHOLE §13 living body at birth
    # (repo + website + webapp + mobile + board pack in one act via the existing ship machinery) —
    # previously the entity was born body-less until five manual clicks. Best-effort: a ship
    # failure NEVER blocks establishment; the outcome is recorded honestly either way.
    initial_ship = None
    if req.ship_output and name_source == "slug":
        # W450 (P1.2) — a slug is not a brand: the founder names the enterprise, then it ships
        # (POST /api/v1/vsb/{id}/name ships the requested body). Nothing is published under a
        # name nobody chose.
        initial_ship = {"shipped": False, "deferred": "name pending",
                        "reason": "the founder names the enterprise before its body ships — "
                                  f"POST /api/v1/vsb/{vsb_id}/name"}
    elif req.ship_output and _gates_blocking(entity):
        # W452 (P1.4) — a Mode 3 gate set at birth holds the birth-ship until a human approves it
        _g = _gates_blocking(entity)[0]
        initial_ship = {"shipped": False, "deferred": "review gate", "gate": _g["stage"],
                        "status": _g["status"], "blocks_progress": True,
                        "reason": _gate_block_reason(entity)}
    elif req.ship_output:
        try:
            from agentic_core.api.vsb import _commit_said, ship_vsb_repo
            _s = await ship_vsb_repo(vsb_id, user=user if isinstance(user, dict) else None)
            # W471 — only the surfaces that shipped are listed as shipped; a refused or deferred one is named
            _surf = _s.get("surfaces") or {}
            initial_ship = {"shipped": True, "coherent_whole": _s.get("coherent_whole"),
                            "surfaces": sorted(k for k, v in _surf.items()
                                               if not (isinstance(v, dict) and ("error" in v or "deferred" in v))),
                            "refused": {k: (v.get("error") or v.get("deferred")) for k, v in _surf.items()
                                        if isinstance(v, dict) and ("error" in v or "deferred" in v)},
                            **_commit_said(_s.get("version_control"))}
        except HTTPException as _he:
            initial_ship = _ship_refused(_he)       # W650 (FU-687) - a refusal is stated, not truncated
        except Exception as exc:
            initial_ship = {"shipped": False, "error": str(exc)[:160]}

    return {
        "vsb_id": vsb_id,
        "living": entity.get("living"),          # W472 (refutation) — registered, or refused and why
        "name": name,
        "name_source": name_source, "name_pending": name_source == "slug",   # W450
        "body_pending": body_pending, "body_absent": body_absent,              # W450
        # §4.8 (W496, FU-100) - the entity's own derived status and the facts behind it, not a literal
        "status": entity.get("status"),
        "status_basis": entity.get("status_basis"),
        "operating_means": _operating_means(entity),     # W699 - what the word means, or None when it is not said
        "dashboard": f"/api/v1/vsb/{vsb_id}",
        "governance": entity["governance"],
        "initial_ship": initial_ship,   # §4 (W302) — the body shipped at birth (or honestly not)
        "birth_vitals": birth_vitals,   # §3×§8×§12 (W309) — first screen + first cycle at birth
        "deliverable": _deliverable_line(entity),   # W631 (FU-552)
        "no_company_formed": NO_COMPANY_FORMED,     # W1757 (M19) - the form chosen is a template: no company is formed
        #  W1242c - the two-step path says it too: when no model answered any call of the journey this entity was
        #  established from (the platform's own record of it when the request names one), the plain notice, naming the
        #  entity that now keeps the founder's words
        "no_model": _no_model_notice(req.ai_provenance or {}, {"vsb_id": vsb_id, "body_pending": body_pending},
                                     _establish_class1242c(journey_data_class(req.domain, req.problem, req.adult_learners_confirmed), req)),
    }


@router.post("/establish/stream")
async def genesis_establish_stream(req: EstablishRequest, request: Request,
                                   user: dict | None = Depends(get_current_user)):
    """SSE-streamed establishment — users WATCH the VSB being born: naming → constitutional
    attestation → genome encoding → Board + Chief → living economy → living-entity registration →
    business plan → delivery swarm → operational. Every event reflects a REAL completed step (the
    same machinery as the blocking /establish; nothing is narrated that did not happen)."""
    from agentic_core.interop.agui.adapter import respond as agui_respond   # W3315 (AP-16, G31): the one adapter call
    import json as _json
    import uuid as _uuid
    import time as _time

    #  W1744 (M18; FU-1906 part b) - THE SCREEN AT THIS DOOR, before anything is composed or stored
    _screen1744(req)
    _own753 = entity_owner_stamp(user, req.owner_id)   # §17.5 + W753 (FU-1048) — server-side owner stamp
    req.owner_id = _own753["owner_id"]
    req.__dict__["_w1736_caller"] = user if isinstance(user, dict) else None   # W1736 - whose journey it may read
    _apply_journey_record(req)         # W668 - the platform's record first (both paths)
    _refuse_vetoed_candidate(req)      # W485 — a vetoed approach establishes nothing (both paths)
    _refuse_unconfirmed_floor1504(req)   # W1504 - refused before the stream starts, so the page reads a real 409
    # W452 (refuter F1) — a bad gate id must be a REAL 400: raised inside the generator it arrived
    # after the 200 headers as an empty stream the page read as success.
    birth_gates = _birth_gates(req)
    #  W3201 (review) - the establish gate is judged HERE, before the claim and outside the generator, so a gate that
    #  does not allow is a real 403/503 (inside the stream it was only an event, and the entity was born anyway)
    gov = await _establish_gate_cleared3201(req.domain)
    #  W1736 - the journey is claimed HERE, at request time and outside the generator, so a repeat is a real 409
    _claim1736 = _claim_journey(req, req.__dict__.get("_w1736_caller"))

    def _event(stage: str, label: str, content: str, data: dict | None = None) -> str:
        payload: Dict[str, Any] = {"stage": stage, "label": label, "content": content}
        if data:
            payload["data"] = data
        return f"data: {_json.dumps(payload)}\n\n"

    async def _stream():
        from agentic_core.api import vsb as vsb_mod
        vsb_id = (_claim1736 or {}).get("vsb_id") or f"vsb-{_uuid.uuid4().hex[:10]}"   # W1736 - the claimed id
        req.__dict__["_g62_vsb_id"] = vsb_id     # G62 (FU-2089) - its roster entry is undone if the entity is not saved
        yield _event("init", "Establishment Initiated",
                     f"Generating a living Enterprise IDBO for: {req.problem[:120]}", {"vsb_id": vsb_id})

        # 1 — naming (AI-derived when blank; scaffold lines filtered; W450: a floor slug is PENDING)
        body_pending, body_absent = _resolve_body_fields(req)   # W450 — floor scaffold never becomes the body
        name, name_source = await _derive_name(req.problem, req.domain, req.name)
        yield _event("named", ("Named" if name_source != "slug" else "Name Pending"),
                     (f"The enterprise is named: {name}" if name_source != "slug" else
                      f"No name could be composed on the floor — working slug: {name}; the founder names it"),
                     {"name": name, "name_source": name_source, "name_pending": name_source == "slug"})

        # 2 — constitutional attestation (gaas.v5): judged at request time, before the stream began (W3201)
        yield _event("governance", f"Intent gate: {gov.status}",
                     f"gaas.v5 screened the establish intent and domain — not the enterprise's content — and returned {gov.status}",
                     {"status": gov.status, "checkpoint": gov.checkpoint_id, "scope": _ESTABLISH_GATE_SCOPE})

        # 3 — genome encoding (epigenetic registry)
        genome_spec = {
            "vsb_id": vsb_id, "origin": "genesis_journey", "problem": req.problem,
            "domain": req.domain, "realm": req.realm, "concept": req.concept[:1000],
            "design": req.design[:1000], "commercialisation": req.commercialisation[:1000],
            **_establish_gate(gov),
        }
        try:
            vsb_mod._genome_registry.store_epigenetic_pattern(pattern_id=vsb_id, data=genome_spec, layer=1)
            #  W638 (FU-595) — names WHICH record: the Anatomy genome lab lists a different one.
            #  W1158 - the registry holds layer 1 in this process's memory only, and nothing reads it
            yield _event("genome", "Genome Encoded",
                         "A genome spec was written to this entity. The epigenetic registry holds it in layer 1, in "
                         "this process's memory only: a restart clears layer 1, and nothing reads it. "
                         "It is a separate record from the trait-vector genomes in the organism's Genome lab.")
        except Exception as e:
            yield _event("genome", "Genome Encoding Skipped", f"registry unavailable: {str(e)[:80]}")

        # 4 — the entity, then the §3.3 living-organisation facets (each event reflects what attached)
        entity = {
            "vsb_id": vsb_id, "name": name, "challenge": req.problem, "domain": req.domain,
            "realm": req.realm, "scope": "commercialise", "owner_id": req.owner_id,
            "owner_stamped": True, "owner_stamp_basis": _own753["owner_stamp_basis"],   # W753 (FU-1048)
            # §4.8 (W496, FU-100) - derived after the facets attach (see below); §4 (W573, M1 R2.1)
            # the stage is derived there too, and was a literal on this path as well
            "status": "pending derivation", "stage": "pending derivation", "genome_spec": genome_spec,
            "epigenetic_traits": {"domain": req.domain, "origin": "genesis"}, "generation": 0,
            #  W735 (FU-853) - which door made this entity, on its own record (the streaming establish door too)
            "established_through": "genesis_journey", "established_through_basis": _ESTABLISHED_THROUGH_GENESIS,
            "ceo_specification": (req.commercialisation or req.concept)[:2000], "ceo_specification_source": "founder_input",   # W670 (R3.0)
            "genesis_blueprint": {"concept": req.concept, "design": req.design,
                                  "commercialisation": req.commercialisation},
            # §4 (W304) — the full journey record survives on the SSE path too
            "genesis_journey": {"research": req.research, "operations": req.operations,
                                "selected_candidate": req.selected_candidate,
                                "stage_verifications": req.stage_verifications,
                                "evidence_source": _apply_journey_record(req)},
            "ai_provenance": dict(req.ai_provenance or {}),   # W449 — parity with the blocking path (F2)
            "review_gates": birth_gates,                        # W452 — parity with the blocking path
            "name_source": name_source, "name_pending": name_source == "slug",   # W450
            "body_pending": body_pending, "body_absent": body_absent,
            "ship_requested": bool(req.ship_output),
            "governance": _intent_gate_result(gov.status, gov.checkpoint_id),
            "created_at": _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime()),
        }
        vsb_mod.enrich_vsb_entity(entity, owner_id=req.owner_id, problem=req.problem,
                                  domain=req.domain, entity_type=req.entity_type,
                                  parent_vsb=getattr(req, 'parent_vsb', '') or '',
                                  first_screen=False)     # W647 - this path runs its own, with the birth vitals
        # §4×§5 (W315) — SSE path plan PARITY: the same seeding core as the blocking path, so the
        # Chief's living Business Plan opens with the journey's concept + the §4.7 ops objective.
        _seed_plan_from_journey(vsb_id, name, req, entity)
        if entity.get("board"):
            yield _event("board", "Board + Chief Seated",
                         "Board of Directors chaired by the Chief — the Owner's standing charter, "
                         "arms-length; no twin model is trained.",
                         {"directors": len((entity["board"] or {}).get("directors", []) or [])})
        if entity.get("economy"):
            #  W1757 (M19) - the event that names the form says, in the server's one sentence, that no company is formed
            yield _event("economy", "Living Economy Initialised",
                         f"{entity['economy'].get('entity_name')} — virtual WST only (real rails gated). {NO_COMPANY_FORMED}",
                         {"entity_type": entity["economy"].get("entity_type"), "no_company_formed": NO_COMPANY_FORMED})
        if entity.get("living"):
            yield _event("living", "Registered as a Living Entity",
                         (entity.get("living") or {}).get("autonomous_operation")
                         or (entity.get("living") or {}).get("note") or "registered on the living roster")
        if entity.get("business_plan_scope"):
            yield _event("plan", "Business Plan Seeded",
                         "A living business plan (Chief/Board-owned) opens with the founder's idea.")

        # 5 — the bespoke in-house delivery swarm
        _attach_delivery_swarm(entity, vsb_id, name, req.problem, req.domain, req.concept)
        if entity.get("native_swarm"):
            #  W707 - the event says what the stages are. G109 (FU-3145): composed for this entity by the
            #  organisation designer from its own record; the platform's fixed four only when no design was made
            _composed109 = bool(entity["native_swarm"].get("composed_by"))
            yield _event("swarm", ("Delivery Swarm Registered (composed for this entity)" if _composed109 else
                                   "Delivery Swarm Registered (the platform's fixed stages)"),
                         ("Chief → AI CEO → C-Suite → CoE → Build-to-Order, runnable on the owned fabric. " +
                          (f"Its {len(entity['native_swarm'].get('stages') or [])} stages were composed for this "
                           "entity from its own record by the organisation designer (no model), which also "
                           "proposed which roles are active, latent or pooled; a person activates a role."
                           if _composed109 else
                           "These are the platform's fixed delivery stages, the same for every entity - nothing was "
                           "designed for this entity at this step.")),
                         {"cascade_id": entity["native_swarm"].get("cascade_id"), "swarm_is_template": not _composed109,
                          "design_digest": (entity.get("organisation_design") or {}).get("digest")})

        # 6 — persist, with the status derived from the facts (W496, FU-100)
        _st, _st_basis = vsb_mod._derived_status(entity)
        entity["status"] = _st
        entity["status_basis"] = _st_basis
        # §4 (W573, M1 R2.1) - the stage is derived on this path too; a fix applied to one of two
        # establish paths is how the literal survived W496 in the first place
        _sg, _sg_basis = vsb_mod._derived_stage(entity)
        entity["stage"] = _sg
        entity["stage_basis"] = _sg_basis
        #  W1736 - saved only while this stream holds the journey's claim, and marked with it, before the later frames,
        #  so a stream cut after the save leaves the mark (review 1); a claim lost ends the stream with no complete
        #  frame, and the page's fallback is then answered with the journey's entity
        _lost1736 = _save_claimed1736(vsb_mod, entity, _claim1736)
        if _lost1736:
            yield _event("refused", "Not Established", _lost1736["message"], _lost1736)
            return
        try:
            from agentic_core.organism.biobus import biobus
            biobus.fire_signal("motor", "genesis.establish", f"VSB established: {vsb_id} — {name}", 0.9)
        except Exception:
            pass
        # 6b — §3×§8×§12 (W309): BIRTH IS ALIVE — first §11 screen + first governed economy cycle
        # at establishment (watchable; runs before the ship so the body reflects the vitals)
        birth_vitals: Dict[str, Any] = {}
        birth_vitals["capacity_at_birth"] = _capacity_at_birth()  # FU-1116 (W839) - consulted, never enforced
        try:
            from agentic_core.organism.heartbeat import screen_living_vsb
            birth_vitals["first_screen"] = screen_living_vsb(vsb_id)
            _fs = birth_vitals["first_screen"] or {}
            yield _event("vitals", "First Compliance Screen",
                         f"§11 verdict: {_fs.get('overall', '?')}", _fs)
        except Exception as exc:
            birth_vitals["first_screen"] = {"error": str(exc)[:160]}
        #  W663 (FU-690) - derived again now that the first screen exists (the streamed path, like the other)
        try:
            vsb_mod._save_vsb(vsb_mod._rederive(entity))
        except Exception:                          # noqa: BLE001
            pass
        try:
            from agentic_core.economy.living_vsbs import operate_vsb
            birth_vitals["first_cycle"] = operate_vsb(vsb_id, source="establishment")   # W656 (R2.5)
            _fc = birth_vitals["first_cycle"] or {}
            # W503 (FU-063) — THIS ANNOUNCED "cycle ran" FOR A VISIT THAT ONLY RAISED. The raised
            # return is `{vsb_id, error, ...}` and carried no `cycle_ran` key, so `None is not False` was
            # True and the founder watching their enterprise be born was told its first cycle ran. The
            # producer now names one of four outcomes and this reads it; an unrecognised value is
            # reported as unrecognised rather than defaulting to the good news.
            _oc = _fc.get("outcome")
            # W627 (FU-521) - governance arrives as a plain verdict string ('passed') as well as a dict;
            # reading it only as a dict raised here and the except below overwrote the REAL cycle result
            _gov = _fc.get("governance")
            _gov_status = _gov.get("status") if isinstance(_gov, dict) else _gov
            _why = str(_fc.get("held") or _gov_status or _fc.get("error") or "not recorded")
            yield _event("vitals", "First Economy Cycle",
                         ("cycle ran" if _oc == "ran" else
                          f"held: {_why}" if _oc == "held" else
                          f"no cycle ran — {_why} could not be used (about the platform, not this "
                          f"enterprise)" if _oc == "refused" else
                          f"the first cycle failed: {_why}" if _oc == "raised" else
                          f"the first cycle's outcome was not reported ({_why})"), _fc)
        except Exception as exc:
            #  a failure AFTER the cycle returned is a failure to REPORT it, not of the cycle: keep the result
            if isinstance(birth_vitals.get("first_cycle"), dict) and "outcome" in birth_vitals["first_cycle"]:
                birth_vitals["first_cycle"]["report_error"] = str(exc)[:160]
            else:
                birth_vitals["first_cycle"] = {"error": str(exc)[:160]}

        # 7 — §4 (W302): the newborn's WHOLE §13 living body ships at birth (watchable, honest)
        initial_ship = None
        if req.ship_output and name_source == "slug":
            initial_ship = {"shipped": False, "deferred": "name pending",
                            "reason": "the founder names the enterprise before its body ships — "
                                      f"POST /api/v1/vsb/{vsb_id}/name"}
            yield _event("ship", "Ship Deferred", "name pending — the founder names the enterprise, then it ships",
                         initial_ship)
        elif req.ship_output and _gates_blocking(entity):
            _g = _gates_blocking(entity)[0]
            initial_ship = {"shipped": False, "deferred": "review gate", "gate": _g["stage"],
                            "status": _g["status"], "blocks_progress": True,
                            "reason": _gate_block_reason(entity)}
            yield _event("ship", "Ship Held by a Review Gate",
                         f"Mode 3: the {_g['stage']} gate is {_g['status']} — a human approves it, then it ships",
                         initial_ship)
        elif req.ship_output:
            try:
                from agentic_core.api.vsb import _commit_said, ship_vsb_repo
                _s = await ship_vsb_repo(vsb_id, user=user if isinstance(user, dict) else None)
                for _sname, _sinfo in sorted((_s.get("surfaces") or {}).items()):
                    yield _event("ship", f"Shipped: {_sname}",
                                 ("surface generated" if "error" not in _sinfo
                                  else f"surface failed: {_sinfo['error'][:80]}"),
                                 {"surface": _sname, **{k: v for k, v in _sinfo.items() if k != 'error'}})
                initial_ship = {"shipped": True, "coherent_whole": _s.get("coherent_whole"),
                                **_commit_said(_s.get("version_control"))}
            except HTTPException as _he:
                initial_ship = _ship_refused(_he)   # W650 (FU-687)
                yield _event("ship", "Ship Refused", str(initial_ship.get("reason") or "")[:200], initial_ship)
            except Exception as exc:
                initial_ship = {"shipped": False, "error": str(exc)[:160]}
                yield _event("ship", "Ship Deferred", f"body not shipped: {str(exc)[:80]}")

        # §4.8 (W496, FU-100) - the label and the status both come from the entity's derived state:
        # "Operational ... is alive" was printed over entities with four body sections pending, a
        # failed first compliance screen and Self-run off.
        yield _event("complete", ("Operating" if entity.get("status") == "operating"
                                  else f"Established - {entity.get('status')}"),
                     f"{name} is registered. {entity.get('status_basis') or ''}".strip(), {
            "vsb_id": vsb_id, "name": name, "status": entity.get("status"),
            "status_basis": entity.get("status_basis"),
            "operating_means": _operating_means(entity),     # W699 - the streamed answer says it too
            "name_source": name_source, "name_pending": name_source == "slug",   # W450
            "body_pending": body_pending, "body_absent": body_absent,
            "dashboard": f"/api/v1/vsb/{vsb_id}",
            "initial_ship": initial_ship,
            "birth_vitals": birth_vitals,
            # parity with the blocking path — the UI badge must reflect the REAL gate outcome
            "governance": entity["governance"],
            "deliverable": _deliverable_line(entity),   # W631 (FU-552)
            "no_company_formed": NO_COMPANY_FORMED,     # W1757 (M19) - the streamed answer says it too
            #  W1242c - the streamed answer carries the same notice as the blocking one
            "no_model": _no_model_notice(req.ai_provenance or {}, {"vsb_id": vsb_id, "body_pending": body_pending},
                                         _establish_class1242c(journey_data_class(req.domain, req.problem, req.adult_learners_confirmed), req)),
        })

    #  W1242c - and nothing is declared over its body when the screen flags what the request carries beside its problem
    _stream = _released_after1736(_stream, _claim1736)   # W1736 - the claim let go at the end unless its entity was saved
    _stream = _kept_in_stream1242c(_stream, req)
    #  W1242 - the stream's calls carry the class its request declares, declared where the stream runs
    #  W3315 (AP-16, G31) - answered through the one adapter: the pages' form is the frames as written, each with its id;
    #  the Genesis page asks for AG-UI (lib/agui.ts), so its run is kept in the founder's own run log and resumes
    return agui_respond(request, _within_class(_stream(), journey_data_class(req.domain, req.problem, req.adult_learners_confirmed)["data_class"]),
                        route="/api/v1/genesis/establish/stream", user=user)


#  W1825 (merged round M45; P5.1's ACCEPT, the summary) - THE ONE-TENANT JOURNEY'S SUMMARY, STAGE BY STAGE. What each
#  stage produced and what served it, or "produced nothing" with the reason, each read on this request from the store
#  the stage wrote to: the journey's record, the entity store, the deliverables store (and each deliverable's accepted
#  versions), the declared costs (the price recomputed by the ruled arithmetic), the revenue events and the
#  marketplace's receipts, the repository manifest, and the entity's ledger. Every figure is computed here, on read;
#  nothing in the answer is stored, and reading it writes nothing. The journey's owner only: another person's journey
#  is answered exactly as one that does not exist (W324's rule).
NOTHING1825 = "produced nothing"
#  review 2 of M45 - what an acceptance means and does not mean, said where the summary counts one
ACCEPTANCE_SAID1825 = ("Accepting records that the founder took this version as delivered; it is not a sale, a payment "
                       "or a reviewer's pass, it earns nothing, and it does not yet gate a sale (whether a sale must "
                       "wait for it is the Owner's open question 1)")
SUMMARY_BASIS1825 = ("every figure here is computed on this read from the store each stage names; nothing in this "
                     "answer is stored or typed, and reading it writes nothing. Virtual WST; no real money moved.")


def _served_said1825(sb: Any) -> str:
    """What served a stage, said: the floor named as the floor; a map of servers with each one's count."""
    if isinstance(sb, dict):
        parts = [f"{_served_said1825(k)} x{v}" for k, v in sorted(sb.items()) if k]
        return "; ".join(parts) or "nothing served it"
    if not sb:
        return "nothing served it"
    if sb in ("native", "template"):
        return f"the deterministic floor ({sb})"
    if sb == "failed":
        return "a call that failed (failed)"
    return f"a model ({sb})"


def _evidence1825(produced: bool, served_by: Any) -> Dict[str, Any]:
    """The level a stage's record states (W698/W710: every block naming what served carries one): the level of the
    output a resource gave where one served it, and none where nothing did (a person, the arithmetic, no output)."""
    return _reply_evidence(served_by) if produced and served_by else _no_reply_evidence()


def _stage1825(sid: str, title: str, store: str, produced: bool, what: str, served_by: Any = None,
               figures: Dict[str, Any] | None = None, said: str | None = None) -> Dict[str, Any]:
    """One stage. `served_by` is the AI server token(s) a stage's record names (the floor said as the floor); a stage
    no AI served (a person's acceptance, the arithmetic, the marketplace, the cycle) names what served it in `said`."""
    return {"stage": sid, "title": title, "produced": bool(produced),
            "what": what if produced else (what if what.startswith(NOTHING1825) else f"{NOTHING1825}: {what}"),
            "served_by": served_by if produced else None,
            "served_by_said": ((said or _served_said1825(served_by)) if produced else None),
            "store": store, "figures": figures or {}, **_evidence1825(produced, served_by)}


def journey_summary1825(rec: Dict[str, Any], user: Any) -> Dict[str, Any]:
    """The summary of one journey record, every figure read now from the stores (see the block's comment)."""
    import time as _t
    from agentic_core.auth.core import user_can_access
    from agentic_core.config import data_path, read_json_strict
    u = user if isinstance(user, dict) else None
    jid = str(rec.get("journey_id") or "")
    stages: List[Dict[str, Any]] = []

    #  1. the journey's own record
    sv = rec.get("stage_verifications") if isinstance(rec.get("stage_verifications"), dict) else {}
    n_st = len(sv)
    assessable = sum(1 for v in sv.values() if isinstance(v, dict) and v.get("verified") is not None)
    verified = sum(1 for v in sv.values() if isinstance(v, dict) and v.get("verified"))
    floor_n = n_st - assessable
    jsb = ((rec.get("ai_provenance") or {}).get("served_by") or {}) if isinstance(rec.get("ai_provenance"), dict) else {}
    stages.append(_stage1825(
        "journey", "The journey's stages", "genesis_journeys (the journey's record)", n_st > 0,
        (f"{n_st} stages composed: {verified} verified of {assessable} assessable, and {floor_n} served by the "
         f"deterministic floor, which no verification can assess" if n_st else
         "the journey's record holds no stage"), jsb,
        {"stages": n_st, "stages_verified": verified, "stages_assessable": assessable, "stages_floor_served": floor_n}))

    #  2. the entity it established
    vid = str(rec.get("established_vsb") or "")
    ent = None
    if vid:
        try:
            from agentic_core.api.vsb import _load_vsb
            ent = _load_vsb(vid)
        except Exception:                       # noqa: BLE001 - an unreadable record is no entity, said below
            ent = None
        from agentic_core.auth import owner_ids as _oi2703     # W2703 - an entity's owner is its account id
        if isinstance(ent, dict) and not _oi2703.may(u, ent):
            ent = None
    form = None
    if isinstance(ent, dict):
        try:
            from agentic_core.economy import living_vsbs as _lv1825
            form = ((_lv1825._load() or {}).get(vid) or {}).get("entity_type")
        except Exception:                       # noqa: BLE001 - the form is then said as not read
            form = None
    _ent_sb = ((((ent or {}).get("ai_provenance") or {}).get("body_served_by")
                or ((ent or {}).get("ai_provenance") or {}).get("served_by")) if isinstance(ent, dict) else None)
    stages.append(_stage1825(
        "entity", "The entity it established", "the entity store (vsb records) and the living roster",
        isinstance(ent, dict),
        (f"the entity {ent.get('name')} ({vid}), its form {form or 'not read from the roster'}"
         if isinstance(ent, dict) else
         ("this journey established no entity" if not vid else
          f"the entity {vid} is not in the entity store, or this account may not read it")),
        _ent_sb, {"vsb_id": vid or None, "form": form}))

    #  3. its deliverables, and 4. the version a person accepted
    rows: List[Dict[str, Any]] = []
    if isinstance(ent, dict):
        from agentic_core.api import deliverables as _dl1825
        rows = [d for d in _dl1825._load() if d.get("vsb_id") == vid and __import__("agentic_core.auth.owner_ids", fromlist=["may_reach"]).may_reach(
            u, d, "owner_id", _dl1825._STORE)]                                         # W2707 - by the account id
    items = [{"id": d.get("id"), "title": d.get("title"), "versions": len(d.get("versions") or []),
              "served_by": (d.get("ai_provenance") or {}).get("served_by"),
              **_evidence1825(True, (d.get("ai_provenance") or {}).get("served_by"))} for d in rows]
    stages.append(_stage1825(
        "deliverable", "Its deliverables", "the deliverables store", bool(rows),
        ("; ".join(f"{i['title']} ({i['versions']} version{'s' if i['versions'] != 1 else ''})" for i in items)
         if rows else ("no deliverable has been produced for this entity" if isinstance(ent, dict)
                       else "there is no entity to produce a deliverable for")),
        ({i["id"]: i["served_by"] for i in items} if len(items) > 1 else (items[0]["served_by"] if items else None)),
        {"deliverables": len(rows), "items": items}))
    accepted = []
    if rows:
        from agentic_core.api.deliverables import version_sha256 as _vs1825
        for d in rows:
            now = _vs1825(d)
            #  review 1 of M45 - the founder's acceptance only: one recorded under sign-in counts when the deliverable's
            #  owner made it (an administrator's is not the founder's); one made with sign-in off is the single user's
            acc = next((a for a in (d.get("acceptances") or []) if isinstance(a, dict)
                        and a.get("version_sha256") == now
                        and (not a.get("accepted_by_verified") or a.get("accepted_by") == d.get("owner_id"))), None)
            if acc:
                accepted.append({"deliverable_id": d.get("id"), "title": d.get("title"),
                                 "version_number": acc.get("version_number"), "version_sha256": now,
                                 "at": acc.get("at"), "accepted_by_verified": bool(acc.get("accepted_by_verified"))})
    stages.append(_stage1825(
        "acceptance", "The version the founder accepted", "the deliverables store (each one's acceptances)",
        bool(accepted),
        ("; ".join(f"version {a['version_number']} of {a['title']} accepted at {a['at']}"
                   + ("" if a["accepted_by_verified"] else ", by the operator of this single-user deployment")
                   for a in accepted) + f". {ACCEPTANCE_SAID1825}" if accepted else
         "no version of this entity's deliverables has been accepted as delivered"),
        None, {"accepted": len(accepted), "items": accepted},
        said="the founder's own acceptance: a person, not a model"))

    #  5. the price, recomputed now by the ruled arithmetic from the declared cost
    prices = []
    for d in rows:
        from agentic_core.economy.not_for_sale import named_exclusion as _nx1825
        ex = _nx1825(d)
        if ex:
            prices.append({"deliverable_id": d.get("id"), "title": d.get("title"), "price_wst": None,
                           "not_for_sale": ex.get("id"), "why": f"not for sale: {ex.get('what')} ({ex.get('ruling')})"})
            continue
        try:
            from agentic_core.api.pricing import price_of as _po1825
            p = _po1825(vid, str(d.get("id")))
        except Exception as e:                  # noqa: BLE001 - said, never a figure
            prices.append({"deliverable_id": d.get("id"), "title": d.get("title"), "price_wst": None,
                           "why": f"the price could not be computed ({type(e).__name__})"})
            continue
        ar = p.get("arithmetic") or {}
        prices.append({"deliverable_id": d.get("id"), "title": d.get("title"), "price_wst": p.get("price_wst"),
                       "arithmetic": {k: ar.get(k) for k in ("cost_wst", "reserve_rate", "platform_margin",
                                                               "reserve_wst", "distributable_profit_wst", "ruling")},
                       "terms": (p.get("terms") or {}).get("version"),
                       "why": None if p.get("price_wst") is not None else
                       "; ".join(str(m.get("says")) for m in (p.get("missing") or []) if isinstance(m, dict))})
    priced = [x for x in prices if x["price_wst"] is not None]
    stages.append(_stage1825(
        "price", "Its price", "the declared costs (deliverable_costs.json), recomputed by the ruled arithmetic",
        bool(priced),
        ("; ".join(f"{x['title']}: {x['price_wst']} WST (virtual), from the declared cost "
                   f"{x['arithmetic']['cost_wst']} WST "
                   f"/ (1 - {x['arithmetic']['reserve_rate']} - {x['arithmetic']['platform_margin']})" for x in priced)
         if priced else ("; ".join(f"{x['title']}: {x['why']}" for x in prices) if prices
                         else "there is no deliverable to price")),
        None, {"priced": len(priced), "items": prices},
        said=(f"the ruled arithmetic, recomputed on this read: {priced[0]['arithmetic'].get('ruling')}" if priced else None)))

    #  6. the sale, through the marketplace's door (the revenue events and the receipts they name)
    sales, cost_posted = [], 0.0
    #  review 1 of M45 - the sales and the books are read only for an entity this caller may read (as the deliverables
    #  are): a journey record naming an entity the caller cannot read reports none of that entity's money
    if isinstance(ent, dict):
        from agentic_core.economy import revenue as _rv1825
        evs = [e for e in _rv1825._read_rows() if e.get("vsb_id") == vid]
        gone = _rv1825.answered(evs)             # G193 (W3545) - what a reversal answered is not on the books
        for e in evs:
            if e.get("source") == "marketplace_sale_cost" and e.get("id") not in gone:
                cost_posted += float(e.get("amount_wst") or 0.0)
        for e in evs:
            if e.get("source") != "marketplace_sale":
                continue
            rid = str(e.get("ref") or "")
            receipt = None
            if rid and all(ch.isalnum() or ch in "-_" for ch in rid):
                try:
                    receipt = read_json_strict(data_path("marketplace/receipts") / f"{rid}.json", dict, expect=dict)
                except Exception:               # noqa: BLE001 - a receipt that cannot be read is said
                    receipt = None
            sales.append({"receipt_id": rid or None, "revenue_wst": float(e.get("amount_wst") or 0.0),
                          "consumed_by_a_cycle": bool(e.get("consumed")), "reversed_by": gone.get(e.get("id")),
                          "receipt_read": isinstance(receipt, dict) and bool(receipt),
                          "currency": (receipt or {}).get("currency"),
                          "real_money": (receipt or {}).get("real_money")})
    revenue_wst = round(sum(s["revenue_wst"] for s in sales if not s["reversed_by"]), 2)
    undone = sum(1 for s in sales if s["reversed_by"])
    stages.append(_stage1825(
        "sale", "Its sale", "the revenue events (economy/revenue) and the marketplace's receipts", bool(sales),
        (f"{len(sales)} sale(s) through the marketplace, simulated in virtual WST between accounts on this platform "
         f"(no real money moved and no real buyer paid): {revenue_wst} WST of virtual revenue, each naming its "
         f"receipt: " + ", ".join(str(s["receipt_id"]) for s in sales)
         + (f"; {undone} of them reversed since, and not in that figure" if undone else "") if sales else
         ("no sale of this entity's deliverables is recorded" if isinstance(ent, dict)
          else "there is no entity whose sales this account may read")),
        None, {"sales": len(sales), "revenue_wst": revenue_wst, "cost_posted_wst": round(cost_posted, 2), "items": sales},
        said="the marketplace's door, in virtual WST"))

    #  7. the shipped body (the repository manifest and the files on disk)
    shipped, ship_why, manifest = [], "", {}
    if isinstance(ent, dict):
        try:
            from agentic_core.api.vsb import _repo_declared_files
            manifest, root = _repo_declared_files(vid)
            shipped = [str(x) for x in (manifest.get("tree") or []) if (root / str(x)).is_file()]
            declared = len(manifest.get("tree") or [])
        except HTTPException as e:
            ship_why, declared = str(e.detail), 0
    else:
        ship_why, declared = "there is no entity to ship", 0
    stages.append(_stage1825(
        "shipped", "Its shipped body", "the repository manifest and the files on disk", bool(shipped),
        (f"{len(shipped)} of {declared} declared files on disk, version {manifest.get('version')}" if shipped
         else (ship_why or (f"the manifest declares {declared} file(s) and none of them is on disk" if declared
                            else "the manifest declares no file"))),
        _ent_sb, {"files_shipped": len(shipped), "files_declared": declared, "version": manifest.get("version") if shipped else None}))

    #  8. the export: rendered from the deliverables store on each request, storing nothing; what it carries
    stages.append(_stage1825(
        "export", "Its export", "the deliverables store (an export is rendered from it on each request and stores nothing)",
        bool(rows),
        ("; ".join(f"{i['title']} exports with its provenance: {_served_said1825(i['served_by'])}" for i in items)
         if rows else "there is no deliverable to export"),
        ({i["id"]: i["served_by"] for i in items} if len(items) > 1 else (items[0]["served_by"] if items else None)),
        {"exportable": len(rows)}))

    #  9. the cycles: the entity's ledger, and the sale's events a cycle consumed
    #  (read through the ledger's own strict read: a file that is not there is new books, one that cannot be read whole
    #  is said, never counted as no cycle)
    cycles, intake, unread = 0, 0.0, None
    books = {}
    if isinstance(ent, dict):
        from agentic_core.economy.ledger import VirtualLedger as _VL1825
        led = _VL1825(vid)
        unread = led.load_error
        books = {} if unread else led._data
        for p in (books.get("postings") or []) if isinstance(books, dict) else []:
            if isinstance(p, dict) and p.get("source") == "cycle_intake":
                cycles += 1
                intake += float(p.get("amount") or 0.0)
    consumed = sum(1 for s in sales if s["consumed_by_a_cycle"])
    stages.append(_stage1825(
        "cycle", "Its economic cycles", "the entity's ledger (economy ledger postings)", cycles > 0,
        (f"{cycles} cycle(s) posted to the books, {round(intake, 2)} WST (virtual) taken in; {consumed} of "
         f"{len(sales)} sale(s) "
         f"consumed by a cycle" if cycles else (f"the entity's books could not be read, so its cycles are not known: {unread}"
                                                 if unread else ("no cycle has posted to this entity's books"
                                                                 if isinstance(ent, dict) else
                                                                 "there is no entity whose books this account may read"))),
        None, said="the governed cycle (deterministic arithmetic)", figures={"cycles": cycles, "intake_wst": round(intake, 2), "sales_consumed": consumed, "sales_pending": len(sales) - consumed}))

    produced = [s for s in stages if s["produced"]]
    return {
        "journey_id": jid, "vsb_id": vid or None, "stages": stages,
        "figures": {"stages_produced": len(produced), "stages_empty": len(stages) - len(produced),
                    "stages_verified": verified, "stages_floor_served": floor_n,
                    "price_wst": priced[0]["price_wst"] if priced else None,
                    "files_shipped": len(shipped), "sales": len(sales), "revenue_wst": revenue_wst, "cycles": cycles},
        "basis": SUMMARY_BASIS1825,
        "computed_at": _t.strftime("%Y-%m-%dT%H:%M:%SZ", _t.gmtime()),
    }


@router.get("/journey/{journey_id}/summary")
async def genesis_journey_summary(journey_id: str, user: dict | None = Depends(get_current_user)):
    """W1825 - one journey's summary, stage by stage, every figure computed on this read from the stores (its owner;
    another person's journey and an unknown id answer the same 404)."""
    u = user if isinstance(user, dict) else None
    rec = _read_journey(journey_id)
    if not isinstance(rec, dict) or not _journey_visible1736(rec, u):
        raise HTTPException(status_code=404, detail=f"No journey {str(journey_id)[:40]} was found.")
    return journey_summary1825(rec, u)


# ══ BM-10 (W3111, merged round G38; P16.13) - ESTABLISHED BUSINESS GENESIS: THE SECOND PATHWAY ══════════════════════
#  POST /api/v1/genesis/established {mandate_id}. The new-business journey above is untouched (its code paths and its
#  answers are byte-identical: test_g38_migration5.py pins them). This pathway asks no model and composes nothing: it
#  maps the BMAF stages of an established business onto the eight real lifecycle stages (api/vsb.py
#  ESTABLISHED_STAGES), records commercialise and genome NOT APPLICABLE, and - once a person approved the blueprint's
#  CURRENT digest (migration/blueprint.py) - bears the restricted customer entity through the ONE birth writer
#  (org/genesis_hook.born around the entity store's one writer, vsb._save_vsb), its one profile carrying
#  migration_profile (assurance/entity.py). A parent with subsidiaries (or a group) bears each subsidiary as its own
#  child entity: its own profile, born_of naming its parent, nothing of the parent's copied. An existing target (the
#  representative's own entity) is not born again: it is made a restricted customer business, the key appended to its
#  profile on that write. Only the mandate's current representative, a person, acts; anyone else meets the unknown id.
ESTABLISHED_THROUGH = "established_business_genesis"
ESTABLISHED_BASIS = ("Established Business Genesis (BM-10): an existing business represented on the platform under its "
                     "representative's mandate; a digital representation only, not a company, a transfer of title, a "
                     "novation or a change of directors")
ESTABLISHED_NOT_FOUND = "No such mandate."
ESTABLISHED_DONE_UPTO = "restricted entity"
_STAGE_IO = {
    "identity": (["the mandate's legal identity as stated"], ["the mandate's current version"], "observed"),
    "authority": (["the mandate's basis of authority as stated"], ["the representative bound by account id"],
                  "observed"),
    "discovery": (["the mandate's own sources"], ["per area: inspected, found, blind spots"], "observed"),
    "digital shadow": (["the mandate's staging zones"], ["the shadow (as is)"], "derived"),
    "appraisal": (["the equivalence matrix"], ["a person's disposition per function"], "derived"),
    "blueprint": (["the blueprint's fields"], ["the blueprint's digest, approved by a person"], "human-confirmed"),
    "restricted entity": (["the approved blueprint"], ["the restricted customer entity"], "observed"),
}


class EstablishedRequest(BaseModel):
    mandate_id: str


def established_stages(mode: str, upto: str = ESTABLISHED_DONE_UPTO) -> Dict[str, Any]:
    """Every BMAF stage of an established business as a record {stage, maps_to, state, inputs, outputs, evidence_state,
    capability_digest}, and the real stages that have no counterpart, recorded not applicable (never done)."""
    from agentic_core import capability_scope as _cs
    from agentic_core.api import vsb as _V
    dig = _cs.capability_digest()
    rows, reached = [], True
    for name, maps in _V.ESTABLISHED_STAGES:
        ins, outs, ev = _STAGE_IO.get(name, ([], [], "unknown"))
        rows.append({"stage": name, "maps_to": maps, "state": "done" if reached else "planned",
                     "inputs": ins, "outputs": outs, "evidence_state": ev if reached else "unknown",
                     "capability_digest": dig})
        if name == upto:
            reached = False
    return {"pathway": "established", "mode": mode, "stages": rows,
            "not_applicable": {s: _V.NOT_APPLICABLE_ESTABLISHED for s in _V.ESTABLISHED_NOT_APPLICABLE}}


def _established_entity(vid: str, name: str, user: Any, mandate_id: str, bp: Dict[str, Any], role: str,
                        parent: Any = None) -> Dict[str, Any]:
    from agentic_core.api import vsb as _V
    from agentic_core.auth import owner_ids as _oi
    from agentic_core.auth.core import auth_enabled
    from agentic_core.migration import SENTENCE
    import time as _t
    at = _t.strftime("%Y-%m-%dT%H:%M:%SZ", _t.gmtime())
    stamp = entity_owner_stamp(user if isinstance(user, dict) else None)
    ent = {"vsb_id": vid, "name": name[:120], **stamp,
           **({"owner_account_id": _oi.account_id_of(user)} if auth_enabled() and isinstance(user, dict) else {}),
           "customer_business": True, "restricted": True,
           "status": "restricted: a customer business before its activation", "stage": "build",
           "established_through": ESTABLISHED_THROUGH, "established_through_basis": ESTABLISHED_BASIS,
           "generation": 0 if parent is None else 1,
           "established": {"pathway": "established", "mandate_id": mandate_id, "mode": bp["doc"]["mode"],
                           "target_kind": bp["doc"]["target"]["kind"], "restricted": True, "born_at": at,
                           "role": role, "blueprint_digest": bp["digest"],
                           "stage_map": established_stages(bp["doc"]["mode"])},
           "restricted_said": _V.RESTRICTED_SAID, "sentence": SENTENCE, "created_at": at}
    if parent is not None:
        ent["born_of"] = {"parent": parent, "via": "Established Business Genesis: a subsidiary, its own entity"}
    return ent


def established_genesis(mandate_id: Any, user: Any) -> Dict[str, Any]:
    """The pathway's act. Raises HTTPException: 404 for anyone but the mandate's current representative (and an unknown
    id), 403 for a machine, 409 with no approval of the blueprint's CURRENT digest, an exited business, or an entity
    already born under this mandate."""
    from agentic_core.api import vsb as _V
    from agentic_core.migration import blueprint as BP, mandate as M
    from agentic_core.migration.spec import person_refusal
    from agentic_core.org.genesis_hook import born
    u = user if isinstance(user, dict) else None
    if not M.valid_id(mandate_id):
        raise HTTPException(status_code=404, detail=ESTABLISHED_NOT_FOUND)
    try:
        rec = M.current(mandate_id)
    except M.VersionRewritten:
        rec = None
    if rec is None or not M.is_representative(u, rec):
        raise HTTPException(status_code=404, detail=ESTABLISHED_NOT_FOUND)
    why = person_refusal(u)
    if why:
        raise HTTPException(status_code=403, detail=why)
    chk = M.check(mandate_id, "import")
    if not chk["allowed"]:
        raise HTTPException(status_code=409, detail=f"the mandate does not allow this now: {chk['why']}")
    ok = BP.approved(mandate_id)
    bp = BP.current(mandate_id)
    if ok is None or bp is None or ok.get("digest") != bp["digest"]:
        raise HTTPException(status_code=409, detail=(
            "no person's approval of the blueprint's current digest is in force (a change voids every approval): the "
            "restricted entity is not made"))
    if M.born_entities(mandate_id):
        raise HTTPException(status_code=409, detail={"message": "the entity was born under this mandate already",
                                                     "vsb_ids": [b["vsb_id"] for b in M.born_entities(mandate_id)]})
    target = (rec["versions"][-1]["doc"].get("entity_target") or {})
    made: List[Dict[str, Any]] = []
    if target.get("kind") == "existing":
        vid = target["vsb_id"]
        ent = _V._load_vsb(vid)
        if not isinstance(ent, dict):
            raise HTTPException(status_code=404, detail=ESTABLISHED_NOT_FOUND)
        #  review 2 of G38: an existing business is made restricted ONCE. A second act (this mandate's again, or
        #  another mandate's) would overwrite status_before_restriction with the restricted status and rewrite the
        #  established block, losing what activation (FU-2814) is to restore
        if ent.get("restricted") is True or isinstance(ent.get("established"), dict):
            raise HTTPException(status_code=409, detail={
                "message": "the business is a restricted customer business already: it is made restricted once",
                "vsb_ids": [vid]})
        new = _established_entity(vid, str(ent.get("name") or vid), u, mandate_id, bp, "existing")
        for k in ("customer_business", "restricted", "established", "restricted_said"):
            ent[k] = new[k]
        ent["status_before_restriction"] = ent.get("status")
        ent["status"] = new["status"]
        _V._save_vsb(ent)                         # not a birth: the profile gains migration_profile on this write
        made.append({"vsb_id": vid, "role": "existing", "born": False})
    else:
        vid = f"vsb-{_uuid.uuid4().hex[:10]}"
        ent = _established_entity(vid, str(target.get("name") or "an established business"), u, mandate_id, bp,
                                  "parent")
        with born(vid):
            _V._save_vsb(ent)
        M.note_born(mandate_id, vid, "parent")
        made.append({"vsb_id": vid, "role": "parent", "born": True})
        for sub in bp["doc"]["target"].get("subsidiaries") or []:
            cid = f"vsb-{_uuid.uuid4().hex[:10]}"
            child = _established_entity(cid, sub, u, mandate_id, bp, "subsidiary", parent=vid)
            with born(cid):
                _V._save_vsb(child)
            M.note_born(mandate_id, cid, "subsidiary")
            made.append({"vsb_id": cid, "role": "subsidiary", "born": True, "parent": vid})
    from agentic_core.migration import SENTENCE
    return {"api": "genesis/established/1", "mandate_id": mandate_id, "entities": made,
            "stages": established_stages(bp["doc"]["mode"]), "blueprint_digest": bp["digest"],
            "restricted": _V.RESTRICTED_SAID, "sentence": SENTENCE}


@router.post("/established")
async def genesis_established(req: EstablishedRequest, user: dict | None = Depends(get_current_user)):
    """BM-10 (W3111, P16.13): Established Business Genesis under a mandate, by its representative (a person), once a
    person approved the blueprint's current digest. Another person's mandate and an unknown id answer the same 404."""
    return established_genesis(req.mandate_id, user)


class ActivateRequest(BaseModel):
    mandate_id: str
    vsb_id: str
    approval_id: str


@router.post("/established/activate")
async def genesis_established_activate(req: ActivateRequest, user: dict | None = Depends(get_current_user)):
    """G60 (FU-2814; P16.25): a restricted customer business activated by a person's migration.activate (HIGH,
    ratified by the Board) under a current mandate and an approval of the blueprint's current digest, after the
    Owner's customer-import release (P16.26); migration/execute.py activate. Another person's mandate and an unknown
    id answer the same 404."""
    from agentic_core.migration import execute as _X
    try:
        return _X.activate(req.mandate_id, req.vsb_id, req.approval_id, by=user if isinstance(user, dict) else None)
    except _X.Refused as e:
        if e.status == 404:
            raise HTTPException(status_code=404, detail=ESTABLISHED_NOT_FOUND) from None
        raise HTTPException(status_code=e.status, detail=str(e)) from None


def _entity_coe107(units) -> dict:
    """G107 review: a new entity's centres - the active ones its template gave it, the catalogue's others latent."""
    from agentic_core.api.swarm import entity_coe_template
    return entity_coe_template(units)
