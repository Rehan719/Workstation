"""TRANSCRIBING A TEACHING SESSION'S MADE-UP RECORDINGS, HELD UNTIL THE RECORDING POLICY'S DATED RECORD (G158; P6.8
clause 3, X16; FU-2895; hold H15). Not a route module: teaching_sessions.transcribe asks it, after the circle's gate, H15
and the session's own people.

P6.8's ACCEPT: "no transcription runs without the policy's dated record or outside a review account". So, in this order,
before any engine is asked:
1. A REVIEW ACCOUNT ONLY (core.review_account_kind), and never a child's: whatever H15 comes to open, nobody else gets a
   machine's words here;
2. THE POLICY'S DATED RECORD (docs/RECORDING_POLICY.json, the Owner's to enter): approved on a day that has come, naming
   the policy's own file under docs/ by the SHA-256 it was approved at, and the one engine the Owner ruled on, with the
   day of that ruling. Today every field is null: HELD ("held: no recording policy is approved"), as before;
3. A KNOWN ENGINE ON THIS MACHINE (ENGINES): the platform's local transcriber (agentic_core/describe/media.py: run in
   the namespace box with no network, used only where its own coverage gate passes it). Not installed or not finished: said so,
   nothing kept. Nothing is downloaded or installed here and no outside service is reached.
WHAT IS HEARD: only the session's MADE-UP recordings (made by the Owner's command: a synthetic signal's descriptor),
rendered to sound here in memory. No microphone, upload or live session's audio reaches this module, and no recitation
(a recitation is heard by a machine only inside P6.16's pipeline). WHAT IS KEPT: each answer as one more made-up
transcript of the session, labelled MACHINE_LABEL; a machine's Arabic script is withheld, never kept or shown.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import io
import json
import math
import pathlib
import re
import struct
import wave
from typing import Any, Callable, Dict, List, Optional

ROOT = pathlib.Path(__file__).resolve().parents[2]
POLICY_FILE = ROOT / "docs" / "RECORDING_POLICY.json"
FIELDS = ("approved_on", "policy", "policy_sha256", "engine", "engine_ruled_on")
RATE = 16_000
MOST_SECONDS = 30
MOST_WORDS = 2_000
MACHINE_LABEL = "machine transcription of a made-up recording, not checked by a person"
NOT_REVIEW = "Held: a machine transcribes made-up recordings for the Owner's review accounts only. Nothing was transcribed."
NOT_ENTERED = "the recording policy's record is not entered"
NOT_WHOLE = "the recording policy's record is not whole, or a date in it has not come"
CHANGED = "the recording policy's file is not the one approved"
NO_ENGINE = "the engine the record names is not one this platform runs"
NONE_TO_HEAR = "There is no made-up recording in this session, so there was nothing to transcribe."
NOTHING_SAID = "Nothing was transcribed: {why}"
ARABIC_WITHHELD = "[Arabic script withheld: a machine never writes it here]"
DONE = "{n} made-up recording(s) transcribed on this machine. No real recording was heard, and nothing left the machine."
_POLICY_PATH = re.compile(r"docs/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+\.(?:md|txt)")


def _local(audio: bytes) -> Dict[str, Any]:
    from agentic_core.describe import media as _media
    got = _media.transcribe(audio)
    return {"text": got.get("text"), "said": got.get("said")}


#  the engine's name in the policy's record -> what runs it, on this machine
ENGINES: Dict[str, Callable[[bytes], Dict[str, Any]]] = {"whisper.cpp": _local}


def _come(v: Any) -> bool:
    try:
        return isinstance(v, str) and _dt.date.fromisoformat(v) <= _dt.date.today()
    except ValueError:
        return False


def policy_state(path: Optional[pathlib.Path] = None, root: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """{"approved": bool, "engine", "why"}: approved only on a whole, dated record whose policy file is the one approved."""
    no = {"approved": False, "engine": None}
    try:
        doc = json.loads(pathlib.Path(path or POLICY_FILE).read_text(encoding="utf-8"))
        given = {f: doc[f] for f in FIELDS}
    except (OSError, ValueError, KeyError, TypeError):
        return {**no, "why": NOT_WHOLE}
    if all(v is None for v in given.values()):
        return {**no, "why": NOT_ENTERED}
    if not (_come(given["approved_on"]) and _come(given["engine_ruled_on"]) and isinstance(given["engine"], str)
            and isinstance(given["policy"], str) and _POLICY_PATH.fullmatch(given["policy"])):
        return {**no, "why": NOT_WHOLE}
    try:
        raw = (pathlib.Path(root or ROOT) / given["policy"]).read_bytes()
    except OSError:
        return {**no, "why": CHANGED}
    if not raw.strip() or hashlib.sha256(raw).hexdigest() != given["policy_sha256"]:
        return {**no, "why": CHANGED}
    if given["engine"] not in ENGINES:
        return {**no, "why": NO_ENGINE}
    return {"approved": True, "engine": given["engine"], "why": f"the recording policy approved on {given['approved_on']}"}


def signal(descriptor: Any) -> Optional[bytes]:
    """A made-up recording's sound: the plain tone its descriptor states, as 16 kHz mono WAV bytes; None otherwise."""
    d = descriptor if isinstance(descriptor, dict) else {}
    hz, seconds = d.get("hz"), d.get("seconds")
    if d.get("wave") != "sine" or type(hz) is not int or type(seconds) is not int or not (
            20 <= hz <= RATE // 2 and 1 <= seconds <= MOST_SECONDS):
        return None
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(8000 * math.sin(2 * math.pi * hz * i / RATE)))
                               for i in range(RATE * seconds)))
    return out.getvalue()


def _words(text: Any) -> str:
    from agentic_core.ai import quran_arabic_gate as _qag
    s = " ".join(str(text or "").split())[:MOST_WORDS]
    return ARABIC_WITHHELD if any(_qag.is_arabic(c) for c in _qag.readable(s)) else s


def refusal(user: Any) -> Optional[str]:
    """Why nothing is transcribed for this account now (None: the policy, the engine and the account all allow it)."""
    from agentic_core.auth import core as _core
    from agentic_core.religious_domain import teaching_sessions as _ts
    if not policy_state()["approved"]:
        return _ts.CAPTURE_SAID                 # as every account was answered before any of this
    if _core.review_account_kind(user) is None or _core.is_child_account(user):
        return NOT_REVIEW
    return None


def run(items: List[Dict[str, Any]]) -> Dict[str, Any]:
    """{"made": [{"participant", "text"}], "said"}: each made-up recording heard by the engine ruled on. All or none."""
    engine = ENGINES[policy_state()["engine"]]
    heard = [(i, signal(i.get("descriptor"))) for i in items if i.get("kind") == "recording" and i.get("synthetic") is True]
    heard = [(i, wav) for i, wav in heard if wav is not None]
    if not heard:
        return {"made": [], "said": NONE_TO_HEAR}
    made = []
    for i, wav in heard:
        got = engine(wav)
        if not isinstance(got.get("text"), str):
            return {"made": [], "said": NOTHING_SAID.format(why=got.get("said") or "the engine gave no answer")}
        made.append({"participant": i.get("participant"), "text": _words(got["text"])})
    return {"made": made, "said": DONE.format(n=len(made))}
