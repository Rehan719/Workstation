"""The Quran Foundation content API - the READING side only (W704, on the Owner's word of 2026-10-13).

What this is: a reference recitation's audio address and its word timings, fetched from the publisher AT THE
TIME OF USE, with credentials that stay on the server. What it is not: a store, a copy, or anything that
listens to a person - nothing here records, scores or corrects a recitation (A.9.1).

THE PUBLISHER'S CONDITIONS, as the Owner read its developer terms whole on 2026-11-22 (docs/SOURCES.json, row
`quran-foundation-developer-terms`; W1724 rewrote this list from that row, in place of the reading of 2026-10-12),
and how each is kept here:
  - the content is never used to train, fine-tune, evaluate or develop an AI model, with no exception
                                                        -> the answer goes to the caller and nowhere else: no
                                                           gateway or model call, no memory, no log, no
                                                           calibration or evaluation set reads it (test_w1724)
  - retrieval-augmented generation is permitted only with what it shows inside the app
                                                        -> nothing here feeds a model at all, so none is done
  - nothing cached or kept longer than one week, except Content Sync re-synced every 7 days, fonts and Mushaf
    images, and audio a user asks to keep on their own device
                                                        -> NOTHING is stored: no file is written by this module
  - no redistribution or sale of the content, a public repository included
                                                        -> every answer is fetched for the request that asked, and
                                                           the repository holds no saved answer (test_w1724's scan)
  - credentials held on a server only                   -> the secret is read from the environment at the call,
                                                           is never returned, logged or put in an error
  - production only after the publisher's approval      -> the environment defaults to pre-production
  - (the Owner's ruling of 2026-11-22) consent and privacy first: production only after the Owner signs off the
    platform's own Privacy Policy and Terms as publisher
                                                        -> W1729: environment() answers production only when the
                                                           setting asks for it AND the Owner's dated sign-off record
                                                           exists (religious_domain/consent.py, hold H08 for the
                                                           Owner's review accounts after their own opt-in)

WHAT IS NOT YET ESTABLISHED: the two content paths below are taken from the publisher's reference pages and
have not been called from this machine with real credentials. If the publisher answers otherwise, the route
says what it answered; it never substitutes another source for it.
"""
from __future__ import annotations

import contextvars
import os
import time
from typing import Any, Dict, Optional

import httpx

SOURCE_ROW = "quran-foundation-developer-terms"
_ENVIRONMENTS = {
    "prelive": {"token": "https://prelive-oauth2.quran.foundation/oauth2/token",
                "content": "https://apis-prelive.quran.foundation"},
    "production": {"token": "https://oauth2.quran.foundation/oauth2/token",
                   "content": "https://apis.quran.foundation"},
}
DEFAULT_ENVIRONMENT = "prelive"
_CHAPTER_AUDIO = "/content/api/v4/chapter_recitations/{reciter_id}/{chapter}"
_CHAPTER_RECITERS = "/content/api/v4/resources/chapter_reciters"
_VERSE_WORDS = "/content/api/v4/verses/by_key/{verse_key}"          # W1774 - the publisher's words, to compare only
_EARLY_S = 120          # a token is replaced this long before the publisher's stated expiry
#  G62b (FU-2990, P4.1) - THE HOST THE PUBLISHER'S CHAPTER RECITATIONS ARE SERVED FROM, pinned here once. The audio
#  address chapter_audio returns is loaded by the person's browser (not by this server), so the SPA's policy
#  (agentic_core/spa_csp.py) admits media from these hosts only, in place of any https: host. Taken from the
#  publisher's reference answers for chapter_recitations, like the content paths above, and not called from this
#  machine (see WHAT IS NOT YET ESTABLISHED): if the publisher answers with another host, the browser refuses to play
#  it, and this tuple is the one place to change. Bare host names (no scheme, no path); nothing here is fetched.
AUDIO_HOSTS = ("download.quranicaudio.com",)
CREDIT = "Audio and word timings from the Quran Foundation (quran.foundation), fetched for this request and not stored."

#  the access token only, in this process's memory: never on disk, never in an answer
_token: Dict[str, Any] = {"value": None, "expires_at": 0.0, "environment": None}


class NotConfigured(Exception):
    """No credentials are set, so the publisher is not asked."""


class PublisherRefused(Exception):
    """The publisher answered with something other than the content. Carries its status, never a secret."""
    def __init__(self, what: str, status: Optional[int] = None):
        super().__init__(what)
        self.status = status


#  W1729 (M14, FU-1930) - the signed-in person a listening route is answering, set by the route for its own call only,
#  so the reading functions keep their arguments; with no one set (sign-in off, or a call from code) it is None
CALLER: "contextvars.ContextVar[Any]" = contextvars.ContextVar("quran_foundation_caller", default=None)


def requested_environment() -> str:
    """What this server's setting asks for (QURAN_FOUNDATION_ENV), before the Owner's order is applied."""
    env = (os.getenv("QURAN_FOUNDATION_ENV") or DEFAULT_ENVIRONMENT).strip().lower()
    return env if env in _ENVIRONMENTS else DEFAULT_ENVIRONMENT


def environment_said(user: Any = None) -> tuple:
    """(environment, why). W1729 (FU-1930; the Owner's ruling of 2026-11-22: consent and privacy first, production
    after): production only when the setting asks for it AND the Owner's dated sign-off of the platform's Privacy
    Policy and Terms of Use exists; for one of the Owner's review accounts (hold H08), after that account's own opt-in.
    Otherwise the publisher's test service, and the reason is said."""
    env = requested_environment()
    if env != "production":
        return env, ("pre-production: the publisher's test service. Production needs the publisher's approval, the "
                     "Owner's setting and the Owner's dated sign-off of the platform's Privacy Policy and Terms")
    from agentic_core.religious_domain import consent as _consent
    ok, why = _consent.signed_off()
    if ok:
        return "production", f"production: set by the Owner, after the Owner's sign-off of the Privacy Policy and Terms ({why})"
    who = user if user is not None else CALLER.get()
    key = _consent.key_of(who)
    if key and _consent.review_opens(who) and _consent.stands(key, who)[0]:
        return "production", ("production, for one of the Owner's review accounts after its own opt-in (hold H08: not "
                              "released to the public); everyone else is served by the publisher's test service until "
                              "the Owner signs off the Privacy Policy and Terms")
    return DEFAULT_ENVIRONMENT, ("pre-production: this server's setting asks for production, but the Owner has not "
                                 "signed off the platform's own Privacy Policy and Terms of Use as publisher ("
                                 + why + "), and the Owner ruled consent and privacy first, production after (2026-11-22), "
                                 "so the publisher's test service is used")


def environment(user: Any = None) -> str:
    return environment_said(user)[0]


def _credentials() -> tuple:
    return ((os.getenv("QURAN_FOUNDATION_CLIENT_ID") or "").strip(),
            (os.getenv("QURAN_FOUNDATION_CLIENT_SECRET") or "").strip())


def configured() -> bool:
    cid, secret = _credentials()
    return bool(cid and secret)


def status() -> Dict[str, Any]:
    """What a person may know about this source. No credential, and no part of one, is in it."""
    env, env_why = environment_said()
    return {
        "source": "Quran Foundation content API",
        "configured": configured(),
        "configured_basis": ("both credentials are set in this server's environment" if configured() else
                             "one or both credentials are not set in this server's environment, so the "
                             "publisher is not asked and no recitation audio is served from it"),
        "environment": env,
        "environment_basis": env_why,                                          # W1729 - why, in its words
        "environment_requested": requested_environment(),                       # W1729
        "stored": False,
        "stored_basis": "nothing fetched from this source is written to disk; each answer is fetched for its request",
        "conditions_row": SOURCE_ROW,
        "credit": CREDIT,
        "called_from_this_machine": bool(_token["value"]),
        "listens_to_a_person": False,
    }


async def _access_token(client: httpx.AsyncClient) -> str:
    env = environment()
    if _token["value"] and _token["environment"] == env and time.time() < _token["expires_at"]:
        return _token["value"]
    cid, secret = _credentials()
    if not (cid and secret):
        raise NotConfigured("the Quran Foundation credentials are not set in this server's environment")
    try:
        resp = await client.post(_ENVIRONMENTS[env]["token"], auth=(cid, secret),
                                 data={"grant_type": "client_credentials", "scope": "content"})
    except httpx.HTTPError as e:
        raise PublisherRefused(f"the publisher's sign-in service could not be reached ({type(e).__name__})") from None
    if resp.status_code != 200:
        raise PublisherRefused("the publisher's sign-in service did not issue a token", resp.status_code)
    body = _body(resp, "sign-in")                    # review 2 of M24 - a reply that is not JSON refuses (502), never a 500
    value = body.get("access_token")
    if not value:
        raise PublisherRefused("the publisher's sign-in service answered without a token", resp.status_code)
    _token.update(value=value, environment=env,
                  expires_at=time.time() + max(0, int(body.get("expires_in") or 0) - _EARLY_S))
    return value


async def _get(path: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    env = environment()
    async with httpx.AsyncClient(timeout=15.0) as client:
        token = await _access_token(client)
        cid, _ = _credentials()
        try:
            resp = await client.get(_ENVIRONMENTS[env]["content"] + path, params=params or {},
                                    headers={"x-auth-token": token, "x-client-id": cid})
        except httpx.HTTPError as e:
            raise PublisherRefused(f"the publisher's content service could not be reached ({type(e).__name__})") from None
    if resp.status_code == 401:
        _token.update(value=None, expires_at=0.0)        # a refused token is not offered again
    if resp.status_code != 200:
        raise PublisherRefused("the publisher's content service did not return the content", resp.status_code)
    return _body(resp, "content")


def _body(resp, service: str) -> Dict[str, Any]:
    """Review 2 of M24 (2026-11-29) - probed: a publisher's reply that was not JSON raised out of the audio route as a
    500. A reply that is not a JSON object is the publisher's refusal (the routes answer 502 with a sentence); what it
    said is neither returned nor logged."""
    try:
        body = resp.json()
    except ValueError:
        body = None
    if not isinstance(body, dict):
        raise PublisherRefused(f"the publisher's {service} service answered in a form this platform does not read")
    return body


async def chapter_audio(chapter: int, reciter_id: int) -> Dict[str, Any]:
    """One chapter's reference recitation: where its audio is, and each verse's and word's timing in it."""
    body = await _get(_CHAPTER_AUDIO.format(reciter_id=int(reciter_id), chapter=int(chapter)), {"segments": "true"})
    audio = body.get("audio_file") if isinstance(body, dict) else None
    if not isinstance(audio, dict) or not audio.get("audio_url"):
        raise PublisherRefused("the publisher answered without an audio file for this chapter and reciter", 200)
    verses = [{"verse_key": t.get("verse_key"), "from_ms": t.get("timestamp_from"), "to_ms": t.get("timestamp_to"),
               "words": [{"word": s[0], "from_ms": s[1], "to_ms": s[2]}
                         for s in (t.get("segments") or []) if isinstance(s, list) and len(s) >= 3]}
              for t in (audio.get("timestamps") or []) if isinstance(t, dict)]
    return {"chapter": int(chapter), "reciter_id": int(reciter_id), "audio_url": audio["audio_url"],
            "format": audio.get("format"), "verses": verses, "verses_timed": len(verses),
            "words_timed": sum(len(v["words"]) for v in verses)}


async def chapter_reciters() -> Dict[str, Any]:
    """The reciters the publisher offers whole-chapter audio for. Names are the publisher's own."""
    body = await _get(_CHAPTER_RECITERS)
    rows = body.get("reciters") if isinstance(body, dict) else None
    #  W1774 (FU-1925) - the riwayah as the publisher states it (its "qirat"), or None, said "not declared" by the page:
    #  never filled in from anywhere else
    return {"reciters": [{"id": r.get("id"), "name": r.get("name"), "riwayah": _stated_riwayah(r)}
                         for r in (rows or []) if isinstance(r, dict)],
            "riwayah_basis": ("each reciter's riwayah as the publisher states it, or not declared where it states none; "
                              "nothing is filled in")}


def _stated_riwayah(r: Dict[str, Any]) -> Optional[str]:
    q = r.get("qirat")
    name = q.get("name") if isinstance(q, dict) else q
    return name.strip() if isinstance(name, str) and name.strip() else None


async def verse_words(verse_key: str) -> list:
    """W1774 (FU-1925) - the publisher's own words of one verse, in order, so its word timings can be checked against
    the text shown (religious_domain/api.py _timings_said). Compared in the request that asks and never returned,
    stored or logged. Like the two paths above, taken from the publisher's reference pages and not yet called with
    real credentials."""
    body = await _get(_VERSE_WORDS.format(verse_key=verse_key), {"words": "true", "word_fields": "text_uthmani"})
    verse = body.get("verse") if isinstance(body, dict) else None
    words = verse.get("words") if isinstance(verse, dict) else None
    if not isinstance(words, list):
        raise PublisherRefused("the publisher answered without the words of this verse", 200)
    return [str(w.get("text_uthmani") or w.get("text") or "") for w in words
            if isinstance(w, dict) and w.get("char_type_name", "word") == "word"]
