"""A MEETING'S RECORDINGS, TRANSCRIPTS AND AI SUMMARIES, HELD FOR A POLICY (W2214, merged round G17 (R08); P9.8 clauses
3-7; MQ15 and MQ21 of 4 Dec 2026).

Served by agentic_core/api/org.py (/api/v1/org/{vsb_id}/meetings/{meeting_id}/records...) behind the organisation's
channels' gate and the meeting's own readers (agentic_core/org/meetings.py find: its organiser and invitees; a board
meeting the Board's), then the live sessions' hold (H15).

CAPTURE IS HELD for every account: CAPTURE_HELD ("held: no recording policy is approved") answers every request to
record or to transcribe, until the Owner's dated release of the hold. THE STORE IS FILLED ONLY BY THE MACHINE'S COMMAND,
with SYNTHETIC SIGNALS, for review and tests:
    python -m agentic_core.org.meeting_store seed VSB_ID MEETING_ID     a synthetic track and turn per participant, and
                                                                         an AI summary derived from the turns
    python -m agentic_core.org.meeting_store import PATH                 REFUSED, always: a real recording is never
                                                                         imported (IMPORT_REFUSED)
An entity of the religion domain is refused (a recording of QEP material is never made).

    item     {item_id, meeting_id, kind recording|transcript|summary, participant (the account whose part it is; none
             for a summary), label (that participant's display label when it was made), synthetic (always true here),
             signal (a recording's synthetic descriptor) or text (a turn's words, "machine transcription"; a summary's,
             "AI summary"), source_ids (a summary's: the turns it quotes), consents {account: given|not given} (each
             participant's own, per item), expiry {policy "not decided: the Owner's", expires_at none}, removed}
    session  {session_id, meeting_id, connected, failed}: how a live session's pairs connected, as counts (clause 7)
TRANSCRIPTION, once released, needs every participant's opt-in for that meeting and runs on the platform's machine
(W1917's engine detection), labelled machine transcription: until then it is held with capture.
DELETION: any participant removes their own part (their tracks and turns): the item is kept, its content blanked
("removed by its participant"), and every summary derived from it is blanked with it.
ERASURE (the hook table's row "org_g17"): a person's tracks and turns, every derived item quoting them, their consents,
and in adopted minutes their display label becomes "a participant" (MQ21); the live core forgets them.

THE STORE: org/{vsb_id}/meeting_records.json (_path), read whole and written whole under its lock. Its retention entry
is docs/RETENTION_REGISTER.json's, its period "not decided: the Owner's".
"""
from __future__ import annotations

import logging
import pathlib
import re
import sys
import time
import uuid
from typing import Any, Dict, List, Optional

_log = logging.getLogger("agentic_core.org.meeting_store")

KINDS = ("recording", "transcript", "summary")
CONSENTS = ("given", "not given")
CAPTURE_HELD = "held: no recording policy is approved"
CAPTURE_SAID = (CAPTURE_HELD + ". Recording and transcription are held for every account until the Owner's dated "
                "release of the hold; the store holds synthetic signals only, made by the machine's command for review "
                "and tests. Nothing was recorded.")
EXPIRY = {"policy": "not decided: the Owner's", "expires_at": None}
IMPORT_REFUSED = ("refused: a real recording is never imported. This store is filled only with synthetic signals by the "
                  "machine's command (capture is held: no recording policy is approved). Nothing was read or written.")
QEP_REFUSED = "refused: a recording of the religion domain's material (QEP) is never made. Nothing was written."
REMOVED = "removed by its participant"
MACHINE_TRANSCRIPTION = "machine transcription (synthetic)"
AI_SUMMARY = "AI summary (synthetic): derived from the turns it names"
MADE_BY = "the machine's command (synthetic signals)"
NOT_YOUR_PART = "Only the participant whose part this is changes it. Nothing was written."
_ID = re.compile(r"^mr-[0-9a-f]{12}$")
_AUDIO_HEADS = (b"RIFF", b"OggS", b"ID3", b"fLaC", b"\x1aE\xdf\xa3", b"\xff\xfb", b"\xff\xf3", b"ftyp")


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


class NotYours(Refused):
    def __init__(self):
        super().__init__(404, "")


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _path(vsb_id: str) -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path("org", vsb_id, "meeting_records.json"))


def _new() -> Dict[str, Any]:
    return {"items": [], "sessions": []}


def _read(vsb_id: str) -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        doc = read_json_strict(_path(vsb_id), _new, expect=dict)
    except StoreUnavailable as e:
        raise Refused(503, f"{e}. Nothing was written.") from None
    if not isinstance(doc.get("items"), list) or not isinstance(doc.get("sessions"), list):
        raise Refused(503, "meeting_records.json could not be read whole. Nothing was written.")
    return doc


def _write(vsb_id: str, doc: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    try:
        _path(vsb_id).parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(_path(vsb_id), doc)
    except Exception as e:                              # noqa: BLE001 - said, never silent
        raise Refused(503, f"meeting_records.json could not be written ({type(e).__name__}); nothing was "
                           "changed.") from None


def _lock(vsb_id: str):
    from agentic_core.config import store_lock
    return store_lock(_path(vsb_id))


# ── held ────────────────────────────────────────────────────────────────────────────────────────────────────────────

def capture(*_a, **_k) -> None:
    """Every request to record or transcribe, for every account: held."""
    raise Refused(423, CAPTURE_SAID)


# ── what a reader is shown ──────────────────────────────────────────────────────────────────────────────────────────

def item_shown(it: Dict[str, Any], me: str, here) -> Dict[str, Any]:
    removed = it.get("removed") if isinstance(it.get("removed"), dict) else None
    return {"item_id": it["item_id"], "kind": it.get("kind"), "synthetic": bool(it.get("synthetic")),
            "participant_label": (here.label(it.get("participant")) if it.get("participant") else
                                  ("a participant" if it.get("kind") != "summary" else None)),
            "yours": bool(me and it.get("participant") == me),
            "signal": None if removed else it.get("signal"), "text": None if removed else it.get("text"),
            "label": it.get("label_text"), "source_ids": it.get("source_ids") or [],
            "your_consent": (it.get("consents") or {}).get(me), "expiry": it.get("expiry") or EXPIRY,
            "removed": REMOVED if removed else None, "made_by": it.get("made_by")}


def records(vsb_id: str, meeting_id: str, me: str, here) -> Dict[str, Any]:
    doc = _read(vsb_id)
    return {"meeting_id": meeting_id, "capture": CAPTURE_HELD, "expiry": EXPIRY,
            "items": [item_shown(it, me, here) for it in doc["items"]
                      if isinstance(it, dict) and it.get("meeting_id") == meeting_id],
            "sessions": [{"session_id": s.get("session_id"), "connected": s.get("connected"),
                          "failed": s.get("failed")} for s in doc["sessions"]
                         if isinstance(s, dict) and s.get("meeting_id") == meeting_id]}


# ── a participant's own acts ────────────────────────────────────────────────────────────────────────────────────────

def _own(vsb_id: str, meeting_id: str, item_id: str, me: str, act) -> Dict[str, Any]:
    if not isinstance(item_id, str) or not _ID.match(item_id):
        raise NotYours()
    with _lock(vsb_id):
        doc = _read(vsb_id)
        it = next((x for x in doc["items"] if isinstance(x, dict) and x.get("item_id") == item_id
                   and x.get("meeting_id") == meeting_id), None)
        if it is None:
            raise NotYours()
        act(doc, it)
        _write(vsb_id, doc)
    return it


def consent(vsb_id: str, meeting_id: str, item_id: str, me: str, state: str) -> Dict[str, Any]:
    """A participant's own consent on an item of their part (or a summary quoting it)."""
    if state not in CONSENTS:
        raise Refused(422, f"a consent is one of {', '.join(CONSENTS)}; nothing was written")

    def act(doc, it):
        if me not in (it.get("consents") or {}):
            raise Refused(403, NOT_YOUR_PART)
        it["consents"][me] = state
    return _own(vsb_id, meeting_id, item_id, me, act)


def remove_mine(vsb_id: str, meeting_id: str, item_id: str, me: str) -> Dict[str, Any]:
    """A participant removes their own part: its content blanked (kept as removed), and every summary derived from it
    blanked with it."""
    def act(doc, it):
        if it.get("participant") != me:
            raise Refused(403, NOT_YOUR_PART)
        if not it.get("removed"):
            it.update({"signal": None, "text": None, "removed": {"by_role": "participant", "at": _now()}})
        for d in doc["items"]:
            if isinstance(d, dict) and item_id in (d.get("source_ids") or []) and not d.get("removed"):
                d.update({"text": None, "removed": {"by_role": "participant", "at": _now()}})
    return _own(vsb_id, meeting_id, item_id, me, act)


def record_session(vsb_id: str, meeting_id: str, session_id: str, counts: Dict[str, int]) -> None:
    """A live session's connectivity, as counts (no person named), written when its room ends or a pair reports."""
    with _lock(vsb_id):
        doc = _read(vsb_id)
        row = next((s for s in doc["sessions"] if isinstance(s, dict) and s.get("session_id") == session_id), None)
        if row is None:
            row = {"session_id": session_id, "meeting_id": meeting_id}
            doc["sessions"].append(row)
        row.update({"connected": int(counts.get("connected") or 0), "failed": int(counts.get("failed") or 0)})
        _write(vsb_id, doc)


# ── the machine's command: synthetic signals only ───────────────────────────────────────────────────────────────────

def seed(vsb_id: str, meeting_id: str) -> Dict[str, Any]:
    """Fill the store for one meeting with synthetic signals: a track and a turn per participant, and an AI summary
    derived from the turns. Refused for an entity of the religion domain."""
    from agentic_core.ai import data_class as _dc
    from agentic_core.org import comms, meetings
    dom = _dc.entity_domain(vsb_id)
    if dom is None:
        raise Refused(404, "no entity of that id can be read; nothing was written")
    #  review 1 (G17) - the religion domain read as the one rule reads it: by its whole name or by its words
    #  ("religious studies", "Religion and faith"), not by four exact spellings
    _name = _dc._kept_name1508(_dc._domain_of1508(dom))
    if (dom or "").strip().lower() in ("religion", "religious", "quran", "qep") or (
            _name is not None and _dc.KEPT_IN_DOMAINS.get(_name) == "religious_content") or re.search(
            r"\b(quran|qur'an|qep)\b", str(dom or ""), re.I):
        raise Refused(409, QEP_REFUSED)
    m = next((x for x in meetings._read(vsb_id)["meetings"] if x.get("meeting_id") == meeting_id), None)
    if m is None:
        raise Refused(404, "no meeting of that id in that entity; nothing was written")
    here = comms.Here(vsb_id)
    people = [a for a in [m.get("organiser")] + list(m.get("invitees") or []) if a]
    items, turns = [], []
    for i, a in enumerate(dict.fromkeys(people)):
        lab = here.label(a)
        items.append({"item_id": f"mr-{uuid.uuid4().hex[:12]}", "meeting_id": meeting_id, "kind": "recording",
                      "participant": a, "label": lab, "synthetic": True,
                      "signal": {"kind": "sine", "hz": 220 + 20 * i, "seconds": 3, "made_up": True},
                      "text": None, "label_text": "synthetic signal", "source_ids": [],
                      "consents": {a: "not given"}, "expiry": dict(EXPIRY), "removed": None, "made_by": MADE_BY,
                      "made_at": _now()})
        t = {"item_id": f"mr-{uuid.uuid4().hex[:12]}", "meeting_id": meeting_id, "kind": "transcript",
             "participant": a, "label": lab, "synthetic": True, "signal": None,
             "text": f"Synthetic turn {i + 1}: {lab} said made-up words for review.", "label_text": MACHINE_TRANSCRIPTION,
             "source_ids": [], "consents": {a: "not given"}, "expiry": dict(EXPIRY), "removed": None,
             "made_by": MADE_BY, "made_at": _now()}
        items.append(t)
        turns.append(t)
    items.append({"item_id": f"mr-{uuid.uuid4().hex[:12]}", "meeting_id": meeting_id, "kind": "summary",
                  "participant": None, "label": None, "synthetic": True, "signal": None,
                  "text": " ".join(t["text"] for t in turns)[:4000], "label_text": AI_SUMMARY,
                  "source_ids": [t["item_id"] for t in turns],
                  "consents": {t["participant"]: "not given" for t in turns}, "expiry": dict(EXPIRY),
                  "removed": None, "made_by": MADE_BY, "made_at": _now()})
    with _lock(vsb_id):
        doc = _read(vsb_id)
        doc["items"].extend(items)
        _write(vsb_id, doc)
    return {"meeting_id": meeting_id, "items": len(items), "synthetic": True}


def import_recording(path: Any) -> None:
    """A real recording is never imported, whatever the file holds (its head is read only to say what it looked like)."""
    head = b""
    try:
        with open(str(path), "rb") as fh:
            head = fh.read(12)
    except OSError:
        pass
    looks = any(h in head for h in _AUDIO_HEADS)
    raise Refused(409, IMPORT_REFUSED + (" (the file's head is an audio or video container's)" if looks else ""))


# ── the erasure ─────────────────────────────────────────────────────────────────────────────────────────────────────

def erase(account_id: str) -> int:
    """A person's tracks and turns blanked, every derived item quoting them blanked, their consents taken out; their
    labels in adopted minutes become "a participant"; the live core forgets them."""
    from agentic_core.config import StoreUnavailable
    from agentic_core.live import rooms
    from agentic_core.org import comms, meetings
    if not account_id:
        return 0
    n = rooms.forget(account_id)
    for ent in comms._entities_here():
        path = ent / "meeting_records.json"
        if not path.exists():
            continue
        vid = ent.name
        labels: List[str] = []
        with _lock(vid):
            try:
                doc = _read(vid)
            except Refused as e:
                raise StoreUnavailable(path, e.detail) from None
            k = 0
            theirs = set()
            for it in doc["items"]:
                if isinstance(it, dict) and it.get("participant") == account_id:
                    if it.get("label"):
                        labels.append(str(it["label"]))
                    it.update({"participant": None, "label": None, "signal": None, "text": None, "erased": True})
                    theirs.add(it.get("item_id"))
                    k += 1
            for it in doc["items"]:
                if not isinstance(it, dict):
                    continue
                if theirs & set(it.get("source_ids") or []) and not it.get("erased"):
                    it.update({"text": None, "erased": True})
                    k += 1
                if account_id in (it.get("consents") or {}):
                    del it["consents"][account_id]
                    k += 1
            if k:
                _write(vid, doc)
            n += k
        if labels:
            n += meetings.redact_minutes(labels, [vid])
    return n


def main(argv: Optional[List[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    usage = ("usage: python -m agentic_core.org.meeting_store seed VSB_ID MEETING_ID (synthetic signals only) | "
             "import PATH (always refused)")
    try:
        if args[:1] == ["seed"] and len(args) == 3:
            print(seed(args[1], args[2]))
            return 0
        if args[:1] == ["import"] and len(args) == 2:
            import_recording(args[1])
    except Refused as e:
        print(e.detail, file=sys.stderr)
        return 1
    print(usage, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
