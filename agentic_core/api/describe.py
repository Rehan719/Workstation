"""W1923 (merged round G55; P6.13 clauses 1-2) - THE DESCRIBE ROUTE AND THE AI CEO CHAT'S VOICE.

  GET  /api/v1/describe/engines  each medium's local engine and whether it is installed here, read now
  POST /api/v1/describe/file     one untrusted file (form field "file"): audio, video, a data file, a saved web page or an
                                 app or model artefact, read by a local engine or "received, not read" with the reason
                                 (agentic_core/describe/media.py); never executed, loaded, extracted or followed
  POST /api/v1/describe/web      {address}: a web page fetched by its address, OFF unless the machine's
                                 DESCRIBE_WEB_FETCH is exactly "true", through the one perimeter's HEAD, public
                                 addresses only, no redirect followed (agentic_core/describe/web.py)
  POST /api/v1/describe/voice    the AI CEO chat's voice, and the Chief's instruction fields' (merged round G71,
                                 FU-2918: components/LocalVoiceButton.tsx on the Board of Directors and the cockpit's
                                 Chief tab): one recording (form field "file") turned into words by
                                 the LOCAL transcriber only (whisper.cpp in the namespace box), or 503 saying it is not
                                 installed. Never an outside service. The recording is not kept: it lives in a
                                 temporary folder for the call and is removed in every case. Words in Arabic script
                                 are not entered (nothing Arabic is taken or given by voice).

Uploads at once (review 1 of G55): the file and voice routes share one small cap, UPLOADS_AT_ONCE; a request that
finds it full is refused with 429 before its body is read, so concurrent uploads cannot hold more than the cap's worth
of bytes and reader processes beyond the thread pool. The slot is given back in every case.

Every route is a signed-in person's (mounted with get_current_user). Nothing here is stored: each answer is the record
of what was read, handed back to the person who sent it; the page puts read text into the description only when the
person adds it. No model, inside or outside the platform, reads anything here.
"""
from __future__ import annotations

import asyncio
import threading
from contextlib import contextmanager
from typing import Any, Dict, Iterator

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/v1/describe", tags=["describe"])

VOICE_MOST = 25 * 1024 * 1024
NO_ARABIC_BY_VOICE = ("Nothing was entered: voice does not take Arabic, and the words heard hold Arabic "
                      "script. Type the words instead.")
VOICE_NOT_KEPT = "the recording was not kept: it was read in a temporary folder for this call and removed"

UPLOADS_AT_ONCE = 4
UPLOADS_FULL = ("Too many files are being read at once here; nothing of this one was read or kept. "
                "Try again in a moment.")
_uploads_lock = threading.Lock()
_uploads_busy = 0


@contextmanager
def upload_slot() -> Iterator[None]:
    """One of UPLOADS_AT_ONCE slots for a describe upload, or 429 at once when all are taken (never queued)."""
    global _uploads_busy
    with _uploads_lock:
        if _uploads_busy >= UPLOADS_AT_ONCE:
            raise HTTPException(status_code=429, detail=UPLOADS_FULL, headers={"Retry-After": "5"})
        _uploads_busy += 1
    try:
        yield
    finally:
        with _uploads_lock:
            _uploads_busy -= 1


def uploads_busy() -> int:
    return _uploads_busy


async def _one_file(request: Request, most: int) -> tuple:
    try:
        form = await request.form(max_files=1, max_fields=4)
    except Exception:                                    # noqa: BLE001 - a body that is not a form reads nothing
        raise HTTPException(status_code=422, detail="the request carries no file as a form file; nothing was read")
    f = form.get("file")
    try:
        if not hasattr(f, "read"):
            raise HTTPException(status_code=422, detail="the request carries no file as a form file; nothing was read")
        data = await f.read(most + 1)
        name = str(getattr(f, "filename", "") or "")
    finally:
        await form.close()
    if len(data) > most:
        raise HTTPException(status_code=413, detail=f"the file is larger than {most:,} bytes, so it was not read, "
                                                     "and nothing was kept")
    return data, name


@router.get("/engines")
async def describe_engines() -> Dict[str, Any]:
    from agentic_core.describe import media
    return {"media": list(media.MEDIA), "engines": media.engines()}


@router.post("/file", openapi_extra={"requestBody": {"content": {"multipart/form-data": {"schema": {
    "type": "object", "required": ["file"], "properties": {"file": {"type": "string", "format": "binary"}}}}}}})
async def describe_file(request: Request) -> Dict[str, Any]:
    from agentic_core.describe import media
    with upload_slot():
        data, name = await _one_file(request, media.MAX_BYTES)
        try:
            rec = await asyncio.to_thread(media.describe_bytes, data, name)
        except media.Refused as e:
            raise HTTPException(status_code=413 if e.code == "size" else 422, detail=f"nothing was read: {e.reason}")
    return {**rec, "kept": False}


class WebRequest(BaseModel):
    address: str = Field(..., min_length=1, max_length=2000)


@router.post("/web")
async def describe_web(req: WebRequest) -> Dict[str, Any]:
    from agentic_core.describe import web
    try:
        rec = await asyncio.to_thread(web.describe, req.address)
    except web.Refused as e:
        raise HTTPException(status_code=e.status, detail={"refused": True, "step": e.step, "why": e.why,
                                                         "nothing_sent": e.step in ("switch", "address")
                                                         or e.step.startswith("perimeter:")})
    return {**rec, "kept": False}


@router.post("/voice", openapi_extra={"requestBody": {"content": {"multipart/form-data": {"schema": {
    "type": "object", "required": ["file"], "properties": {"file": {"type": "string", "format": "binary"}}}}}}})
async def chief_voice(request: Request) -> Dict[str, Any]:
    from agentic_core.describe import media
    st = media.transcriber_state()
    if st["state"] != "installed":
        #  refused before the recording is read: nothing of it reaches the server's disk or memory past the cap layer
        raise HTTPException(status_code=503, detail=(f"Voice is not available here: {st['said']}. Nothing was sent "
                                                     "anywhere; type the instruction instead."))
    with upload_slot():
        data, _name = await _one_file(request, VOICE_MOST)
        sn = media.sniff(data, "")
        if sn.get("kind") != "wav":
            raise HTTPException(status_code=422, detail=("the local transcriber takes a WAV recording; this was not "
                                                         f"one, so nothing was heard ({VOICE_NOT_KEPT})"))
        got = await asyncio.to_thread(media.transcribe, data)
    if got["state"] != media.READ or not (got["text"] or "").strip():
        raise HTTPException(status_code=503, detail=f"No words were heard: {got['said']} ({VOICE_NOT_KEPT}).")
    from agentic_core.religious_domain.composed_text import holds_arabic_script
    if holds_arabic_script(got["text"]):
        raise HTTPException(status_code=422, detail=NO_ARABIC_BY_VOICE)
    return {"text": got["text"], "heard_by": got["said"], "kept": False, "recording": VOICE_NOT_KEPT,
            "sent_outside": False}
