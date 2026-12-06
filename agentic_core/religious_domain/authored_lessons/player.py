"""THE LESSON PLAYER (W1906; vision item P6.3 clause 3; element V15): what a learner is played of one lesson, in order.

A learner is played a lesson only in the version a scholar on the roster approved (store.shown, W1905's gate: the
review store's approval of this exact text, entered at /decide on the text shown, by a scholar still rostered for the
track in the same spell), and only while its track is open (tracks.py). A review account (hold H09) is also played the
latest version put to the scholars and not yet approved, banded "draft, not approved by a scholar" with the review band;
a draft the author has not put to the scholars is the author's own and is played to no one.

THE PARTS, in order, each with a text equivalent (its words for a text part; for the passage, its number and the named
rendering; for audio, what is heard; for video, its captions or why there is none):
1. the objective;
2. each passage, by number only (surah:ayah, or surah:ayah:from-to for a word range): the page draws its Arabic from the
   verified source text by that number (GET /api/v1/qep/ayah/{surah}/{ayah}, W1725's credited text) and the named
   rendering beside it (GET /api/v1/qep/translation/{surah}/{ayah}, the 1930 rendering, row pickthall-translation);
   nothing here holds, composes or voices Arabic;
3. the tradition named;
4. the lesson, in English (the author's body);
5. the worked example (English) or the reference audio: audio is offered only where the register row the lesson names
   for it is held current and its permits name audio, fetched for each request from the publisher (W1774's player) and
   never cached or kept here; a row that does not permit it is refused, said, and nothing is offered. Review 1
   (2026-12-04) - probed: the row a lesson named was only a label: the audio itself is fetched by W1774's one player
   through GET /api/v1/qep/recitation/audio, under the reference publisher's row (religious_domain/api.py reference_audio_row), so a
   lesson naming any other row that mentioned audio was offered audio, and still was with the publisher's own row taken
   out of the register's current rows. Audio is now offered only where the row the lesson names IS the row the audio
   is fetched under, held current, and its permits name audio;
6. the activity (what the learner does), or that none is set;
7. video: only with a register row held current whose permits name a video with captions; otherwise "no licensed
   video". No row in the tree permits one, and no video is hosted or played here.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from agentic_core.religious_domain.authored_lessons import store as _st
from agentic_core.religious_domain.authored_lessons import tracks as _tr

NO_VIDEO = "no licensed video"
NO_EXAMPLE = "no worked example or reference audio is set for this lesson"
NO_ACTIVITY = "no activity is set for this lesson: read it through, then say you finished it"
AUDIO_REFUSED = ("Reference audio is not offered for this lesson: the register row it names is not the row the "
                 "reference recitation is fetched under, is not held current, or its permits do not name audio. "
                 "Nothing is fetched or played.")
AUDIO_SAID = ("Reference recitation, fetched from the publisher for each request and played from its own address; "
              "nothing of it is kept or cached here (its row permits keeping audio only where a learner asks to keep it "
              "on their own device, which this player does not offer)")
TRACK_SHUT = "This lesson's track is not open, so it is not played: "
NOT_PLAYED = "No lesson a scholar approved has this id."
RENDERING = "the 1930 rendering of the meanings (row pickthall-translation), fetched for each request, never composed"


def _row(rid: Any) -> Optional[Dict[str, Any]]:
    from agentic_core.religious_domain import passages as _ps
    r = (_ps.register_rows() or {}).get(str(rid or ""))
    return r if isinstance(r, dict) else None


def _permits(row: Optional[Dict[str, Any]], *words: str) -> bool:
    """Whether a row is held current and one entry of its permits names every one of these words."""
    if not isinstance(row, dict) or row.get("status") != "current" or not isinstance(row.get("permits"), list):
        return False
    return any(isinstance(p, str) and all(w in f" {p.casefold()} " for w in words) for p in row["permits"])


def audio_row() -> str:
    """Review 1 - the register row the reference recitation is fetched under (W1774's player, GET
    /api/v1/qep/recitation/audio): the only row whose permits can let a lesson offer it."""
    from agentic_core.religious_domain import api as _q
    return _q.reference_audio_row()


def audio_permitted(audio: Any) -> bool:
    return (isinstance(audio, dict) and audio.get("register_row") == audio_row()
            and _permits(_row(audio.get("register_row")), " audio"))


def video_permitted(video: Any) -> bool:
    return isinstance(video, dict) and _permits(_row(video.get("register_row")), " video", "caption")


def _passage_part(ref: str) -> Dict[str, Any]:
    bits = ref.split(":")
    s, a = int(bits[0]), int(bits[1])
    words = bits[2] if len(bits) > 2 else None
    where = f"Surah {s}, ayah {a}" + (f", words {words.replace('-', ' to ')}" if words else "")
    return {"part": "passage", "ref": ref, "verse": f"{s}:{a}", "words": words,
            "source": f"/api/v1/qep/ayah/{s}/{a}", "rendering": f"/api/v1/qep/translation/{s}/{a}",
            "text_equivalent": (f"{where}. The Arabic is drawn from the verified source text by its number, never "
                                f"typed or composed; beside it, {RENDERING}.")}


def parts(v: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The version's parts in the player's order, each with its text equivalent."""
    out: List[Dict[str, Any]] = [{"part": "objective", "text": v.get("objective"), "text_equivalent": v.get("objective")}]
    out += [_passage_part(p) for p in (v.get("passages") or [])]
    out.append({"part": "tradition", "text": v.get("tradition"), "text_equivalent": v.get("tradition")})
    out.append({"part": "lesson", "text": v.get("body"), "text_equivalent": v.get("body")})
    audio = v.get("audio")
    if v.get("example"):
        out.append({"part": "example", "text": v["example"], "text_equivalent": v["example"]})
    if isinstance(audio, dict):
        if audio_permitted(audio):
            ref = str(audio.get("passage"))
            out.append({"part": "audio", "permitted": True, "verse": _st.verse_of(ref), "row": audio.get("register_row"),
                        "said": AUDIO_SAID, "cached": False,
                        "text_equivalent": (f"A human reference recitation of Surah {ref.split(':')[0]}, ayah "
                                            f"{ref.split(':')[1]}: its words are the passage above, and its meaning "
                                            f"the rendering beside it.")})
        else:
            out.append({"part": "audio", "permitted": False, "refused": AUDIO_REFUSED, "text_equivalent": AUDIO_REFUSED})
    if not v.get("example") and not isinstance(audio, dict):
        out.append({"part": "example", "text": None, "said": NO_EXAMPLE, "text_equivalent": NO_EXAMPLE})
    act = v.get("activity")
    out.append({"part": "activity", "text": act or None, **({} if act else {"said": NO_ACTIVITY}),
                "text_equivalent": act or NO_ACTIVITY})
    video = v.get("video")
    if isinstance(video, dict) and video_permitted(video):
        said = (f"a video licensed by register row {video.get('register_row')}, with captions; no video is hosted or "
                f"played here: the row's page says where it is shown")
        out.append({"part": "video", "licensed": True, "row": video.get("register_row"), "said": said,
                    "text_equivalent": said})
    else:
        out.append({"part": "video", "licensed": False, "said": NO_VIDEO, "text_equivalent": NO_VIDEO})
    return out


def _latest_put(rec: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    subs = [v for v in rec.get("versions", []) if v.get("state") == _st.IN_REVIEW]
    return subs[-1] if subs else None


def played(rec: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """What a learner is played: the approved version's parts on an open track, or None."""
    v, said, newer = _st.shown(rec)
    if v is None or not _tr.is_open(v.get("track")):
        return None
    full = next((x for x in rec.get("versions", []) if x.get("version") == v["version"]), v)
    out = {"id": rec["id"], "version": v["version"], "track": v.get("track"), "track_name": _tr.name_of(v.get("track")),
           "approved": said, "parts": parts(full),
           "author": _st.FORMER_AUTHOR if rec.get("author") is None else _st.NAMED_AUTHOR}
    if newer:
        out["newer"] = _st.NEWER_IN_REVIEW
    return out


def draft(rec: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """HOLD H09 - a review account's reviewer view: the latest version put to the scholars that is not the one played,
    banded; never a draft the author has not put to the scholars, never the author's account."""
    from agentic_core import holds as _holds
    last = _latest_put(rec)
    now = played(rec)
    if last is None or (now is not None and now["version"] == last["version"]):
        return None
    return {"id": rec["id"], "version": last["version"], "track": last.get("track"),
            "track_name": _tr.name_of(last.get("track")), "parts": parts(last), "marked": _st.DRAFT_MARK,
            "band": _holds.delivered_line("H09"), "author": _st.FORMER_AUTHOR if rec.get("author") is None else _st.NAMED_AUTHOR,
            "track_state": _tr.state(last["track"])["said"] if last.get("track") in _tr.TRACK_IDS else None}


def course(track_id: str) -> List[Dict[str, Any]]:
    """A track's course: its lessons a learner is played, in the order their authors made them (then by id)."""
    recs = sorted(_st.every(), key=lambda r: (str(r.get("created_at") or ""), r["id"]))
    out = []
    for rec in recs:
        p = played(rec)
        if p and p["track"] == track_id:
            out.append(p)
    return out
