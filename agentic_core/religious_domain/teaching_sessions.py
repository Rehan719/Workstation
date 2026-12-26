"""LIVE TEACHING ON THE SHARED LIVE CORE, HELD (merged round G52: W1916, P6.8 clauses 1 and 3; W1917, P6.8 clause 2;
row FU-2828). Not a route module: agentic_core/api/qep_teaching.py asks it.

P6.8, as written: "(1) a self-hosted or approved-environment session service: 1:1 and group sessions led by a named
teacher, in-session chat and scheduling; (2) screen share, a whiteboard, shared materials, breakout rooms and captions
typed by people; (3) a recording and transcription store, and by the default of about 22:40 X16's live transcription,
both held (H15) for a recording policy; on for review with made-up recordings only". ACCEPT: "every session surface
answers 'held' with what opens it ...; no media or chat leaves the approved environment (a census of hosts); no
transcription runs without the policy's dated record or outside a review account."

1. THE GATE, IN THIS ORDER, before anything is read: the teaching circle's gate (circle.caller: sign-in off 423, a
   CHILD'S ACCOUNT 403 - the circle is for adults only, so no child is ever in a teaching session - a reviewer's 403,
   and hold H28), then the live sessions' hold: holds.is_open("H15", u). H15 opens for the Owner's review accounts only
   and stays held for everyone else (it carries the stays-held words), answered 423 with HELD, which says what opens it.
2. A SESSION IS LED BY A NAMED TEACHER: the circle's educator whom the Owner named and onboarded (teachers.record_of,
   G46) schedules it for learners of their OWN circle only, as one_to_one (one learner) or group (2 to GROUP_CAP
   learners); a learner reads only the sessions they are in, and anyone else is answered as for an id that names no
   session (404, the same words). It is joined only while its teacher is still the circle's onboarded teacher and each
   learner still in that circle with their opt-in standing; a learner joins only once the teacher is in the room. A
   session is cancelled, never deleted.
3. THE ROOM is the live core's (agentic_core/live/rooms.py): browser to browser, host candidates only, no relay, no
   ICE server, the mesh cap, the children's safeguard (passed the caller's child flag, so even a planted child account
   past the gate is refused), and ONE SCOPE: the session's circle and that circle's institution (G46), so a room or a
   breakout never mixes circles or institutions. The teacher leads: a new whiteboard page, shared materials and
   breakouts are the teacher's.
4. TYPED WORDS (G52 review 2: FU-2897, the Owner's standing ruling "go with the recommendation"): chat lines,
   captions (typed by people: an AI's seat types nothing) and whiteboard text are the typist's own words and MAY be in
   Arabic; each carries its author's role ("the teacher", "a learner") and "not verified" (live/captions.label) and is
   never presented as Qur'an text. A verse shown in a session comes only from its verified source, by its passage id
   (a shared material, below); no AI composes or alters Arabic. A session's TITLE, listed with no such label, keeps
   circle.NO_ARABIC's rule (text_check).
   SHARED MATERIALS are references inside the session's own scope only: a passage id (shown from the named source by
   the page) or an assignment of the session's own circle; anything else is answered as none.
5. RECORDINGS AND TRANSCRIPTS (clause 3), HELD: capture and transcription - X16's live transcription among them -
   answer 423 CAPTURE_SAID to EVERY account, review accounts included, until a recording policy's dated record and the
   Owner's release: no engine is called, no audio is taken, and no transcript of anyone is made. The store
   (RECORDS) is filled only by the Owner's command on the machine with MADE-UP items (seed: a made-up signal's
   descriptor and made-up English turns, each marked synthetic); `import` of a real recording is always refused.
   Nothing here imports or calls a model. G158 (FU-2895): once the recording policy's dated record is entered and names
   an engine, that engine transcribes the MADE-UP recordings for review accounts only, on this machine, each answer kept
   as one more made-up item labelled a machine's (teaching_transcript.py, which holds the rules); today none is, and
   every account is answered as before. Its retention is the register's row
   (docs/RETENTION_REGISTER.json); the erasure is the one journal's hook rows (agentic_core/auth/erase_person.py HOOKS).

STORES: STORE and RECORDS under the data root, read whole (an unreadable store is refused with 503) and written whole
by replace under each one's lock (config.store_lock, config.atomic_write_json; W1517).
"""
from __future__ import annotations

import argparse
import re
import time
import unicodedata
import uuid
from typing import Any, Dict, List, Optional

STORE = "qep_teaching_sessions.json"
RECORDS = "qep_teaching_records.json"
COMMAND = "python -m agentic_core.religious_domain.teaching_sessions"
HOLD = "H15"
DOMAIN = "qep-teaching"
KINDS = ("one_to_one", "group")
STATES = ("scheduled", "cancelled")
TITLE_CAP = 120
MINUTES = (15, 180)
_WHEN = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}Z$")
_PASSAGE = re.compile(r"^(\d{1,3}):(\d{1,3})$")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")

HELD = ("Held: live teaching sessions and their recording and transcription store are built and held from the public "
        "until the first stage's review of the teaching circle (P5.17 clause 4), a recording policy and the Owner's "
        "media relay, then the Owner's dated release. They are open only to the Owner's review accounts (hold H15), "
        "and this account is not one of them. Nothing was read or written.")
CAPTURE_HELD = "held: no recording policy is approved"
EXPIRY = {"policy": "the retention register's row: not decided: the Owner's"}
CAPTURE_SAID = (CAPTURE_HELD + ". Recording, transcription and live transcription are held for every account, review "
                "accounts included, until a recording policy's dated record and the Owner's release: nothing was "
                "recorded, transcribed or sent to a model. The records shown are made up.")
IMPORT_REFUSED = "a real recording is never imported: the teaching records hold made-up items only"
NOT_FOUND = "No teaching session of that id is yours, so nothing was read or changed."
NOT_A_TEACHER = ("Only the circle's teacher (the educator the Owner named and onboarded) schedules a session or leads "
                 "one. Nothing was changed.")
NOT_IN_CIRCLE = ("A session's learners are learners of the teacher's own circle whose opt-in stands; {who} is not. "
                 "Nothing was scheduled.")
BAD_SHAPE = ("A one_to_one session has exactly one learner; a group session 2 to {cap}. Nothing was scheduled.")
BAD_WHEN = "A session starts at a day and time written YYYY-MM-DDTHH:MMZ, for 15 to 180 minutes. Nothing was scheduled."
BAD_TITLE = f"A session's title is 1 to {TITLE_CAP} characters on one line. Nothing was scheduled."
CANCELLED = "This session was cancelled, so it is not joined. Nothing was joined."
NOT_VETTED = ("This session's teacher is no longer the circle's onboarded teacher, so it is not joined: a learner meets "
              "only the teacher the Owner named. Nothing was joined.")
LEFT_CIRCLE = ("You are no longer a learner of this session's circle with your opt-in standing, so it is not joined. "
               "Nothing was joined.")
TEACHER_FIRST = "The session opens when its teacher joins; try again once they are in. Nothing was joined."
NOT_MATERIAL = ("A shared material is a passage id (surah:ayah, shown from its named source) or an assignment of this "
                "session's own circle; that is neither. Nothing was shared.")
SAID = ("Led by the circle's named teacher; browser to browser on the platform's own network (host candidates only, "
        "no relay); chat and captions are typed by people; nothing is recorded or transcribed.")


class Refusal(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


# ── 1. the gate ───────────────────────────────────────────────────────────────────────────────────────────────────
def caller(user) -> dict:
    """The circle's gate (sign-in, an adult, H28), then the live sessions' hold H15; a Refusal before anything else."""
    from agentic_core import holds
    from agentic_core.religious_domain import circle as _ci
    try:
        u = _ci.caller(user if isinstance(user, dict) else None)
    except _ci.Refusal as r:
        raise Refusal(r.status, r.detail) from None
    if not holds.is_open("H15", u):
        raise Refusal(423, HELD)
    return u


def held_state(user: dict) -> Dict[str, Any]:
    """What the session surfaces say: held, and what opens them, in H15's own register row."""
    from agentic_core import holds
    try:
        row = holds.row(HOLD)
    except Exception:                       # noqa: BLE001 - a register not read whole: held, said so
        row = {}
    return {"hold": HOLD, "held": True, "opens_when": row.get("opens_to_the_public_when"),
            "recording": CAPTURE_SAID, "said": SAID}


def text_check(text: str) -> Optional[str]:
    """A session's title: no Arabic script (circle.NO_ARABIC; a title is listed with no typed-by label)."""
    from agentic_core.religious_domain import circle as _ci
    if text and (_ci._ARABIC.search(text) or _ci._ARABIC.search(unicodedata.normalize("NFKC", text))):
        return _ci.NO_ARABIC
    return None


# ── the stores ────────────────────────────────────────────────────────────────────────────────────────────────────
def _path():
    from agentic_core.config import data_path
    return data_path(STORE)


def _records_path():
    from agentic_core.config import data_path
    return data_path(RECORDS)


def _read_whole(p, part: str) -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        d = read_json_strict(p, lambda: {part: []}, expect=dict)
    except StoreUnavailable:
        raise Refusal(503, "the teaching sessions' store could not be read whole; nothing was read or written") from None
    if set(d) != {part} or not isinstance(d[part], list) or not all(isinstance(x, dict) for x in d[part]):
        raise Refusal(503, "the teaching sessions' store could not be read whole; nothing was read or written")
    return d


def _read() -> Dict[str, Any]:
    return _read_whole(_path(), "sessions")


def _read_records() -> Dict[str, Any]:
    return _read_whole(_records_path(), "items")


def _change(p, part: str, fn):
    from agentic_core.config import atomic_write_json, store_lock
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        d = _read_whole(p, part)
        out = fn(d)
        atomic_write_json(p, d)
    return out


def _today_time() -> str:
    return time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime())


def _as_user(name: Optional[str], uid: Optional[str]) -> dict:
    return {"username": name, "user_id": uid}


# ── 2. scheduling, by the named teacher ───────────────────────────────────────────────────────────────────────────
def _teacher_circle(user: dict) -> Dict[str, Any]:
    from agentic_core.religious_domain import teachers as _te
    if _te.record_of(user) is None:
        raise Refusal(403, NOT_A_TEACHER)
    own = _te._own_circles(user)
    if not own:
        raise Refusal(403, NOT_A_TEACHER)
    return own[0]


def _institution_of(circle_id: str) -> Optional[str]:
    from agentic_core.religious_domain import institutions as _in
    try:
        d = _in._read()
    except Exception:                       # noqa: BLE001 - a store not read whole: no institution is assumed
        raise Refusal(503, "the institutions' store could not be read whole; nothing was joined") from None
    ids = sorted(i["id"] for i in d.get("institutions", []) if any(
        c.get("circle_id") == circle_id for c in i.get("circles", [])))
    return "+".join(ids) or None


def _learners_now(circle: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    from agentic_core.religious_domain import circle as _ci
    return {x["account"]: x for x in circle.get("learners", []) if _ci._not_withdrawn(x["account"])}


def schedule(user: dict, kind: str, learners: List[str], starts_at: str, minutes: int, title: str) -> Dict[str, Any]:
    c = _teacher_circle(user)
    if kind not in KINDS:
        raise Refusal(422, BAD_SHAPE.format(cap=GROUP_CAP))
    names = [str(x) for x in (learners or [])]
    if len(names) != len(set(names)) or (kind == "one_to_one" and len(names) != 1) or (
            kind == "group" and not 2 <= len(names) <= GROUP_CAP):
        raise Refusal(422, BAD_SHAPE.format(cap=GROUP_CAP))
    if not isinstance(starts_at, str) or not _WHEN.match(starts_at) or isinstance(minutes, bool) or not isinstance(
            minutes, int) or not MINUTES[0] <= minutes <= MINUTES[1]:
        raise Refusal(422, BAD_WHEN)
    t = " ".join(unicodedata.normalize("NFKC", str(title or "")).split())
    if not t or len(t) > TITLE_CAP or _CONTROL.search(t):
        raise Refusal(422, BAD_TITLE)
    why = text_check(t)
    if why:
        raise Refusal(422, why)
    now = _learners_now(c)
    for n in names:
        if n not in now:
            raise Refusal(409, NOT_IN_CIRCLE.format(who="one of them"))
    s = {"id": f"ts-{uuid.uuid4().hex[:12]}", "circle_id": c["id"], "kind": kind, "title": t,
         "teacher": user["username"], "teacher_id": user["user_id"],
         "learners": [{"account": n, "account_id": now[n]["account_id"]} for n in names],
         "starts_at": starts_at, "minutes": minutes, "state": "scheduled", "scheduled_at": _today_time()}
    _change(_path(), "sessions", lambda d: d["sessions"].append(s))
    return shown(s, user)


def _role(s: Dict[str, Any], user: dict) -> Optional[str]:
    uid = str(user.get("user_id") or "")
    if s.get("teacher") == user.get("username") and uid and str(s.get("teacher_id")) == uid:
        return "teacher"
    if any(x.get("account") == user.get("username") and uid and str(x.get("account_id")) == uid
           for x in s.get("learners", [])):
        return "learner"
    return None


def typed_by(s: Dict[str, Any], user: dict) -> str:
    """The role a typed line or whiteboard text is labelled with (FU-2897): never an account's name."""
    return {"teacher": "the teacher", "learner": "a learner"}.get(_role(s, user) or "", "a participant")


def shown(s: Dict[str, Any], user: dict) -> Dict[str, Any]:
    seat = _role(s, user)
    out = {k: s.get(k) for k in ("id", "kind", "title", "starts_at", "minutes", "state", "circle_id")}
    out["you"] = seat
    out["teacher"] = s.get("teacher") or "an erased account"
    out["learners"] = len(s.get("learners", []))
    if seat == "teacher":
        out["learner_accounts"] = [x["account"] for x in s.get("learners", [])]
    return out


def mine(user: dict) -> Dict[str, Any]:
    rows = [shown(s, user) for s in _read()["sessions"] if _role(s, user)]
    return {"sessions": rows, "held": held_state(user)}


def find(user: dict, sid: str) -> Dict[str, Any]:
    s = next((s for s in _read()["sessions"] if s.get("id") == str(sid)), None)
    if s is None or _role(s, user) is None:
        raise Refusal(404, NOT_FOUND)
    return s


def read(user: dict, sid: str) -> Dict[str, Any]:
    return {"session": shown(find(user, sid), user), "held": held_state(user)}


def cancel(user: dict, sid: str) -> Dict[str, Any]:
    s0 = find(user, sid)
    if _role(s0, user) != "teacher":
        raise Refusal(403, NOT_A_TEACHER)

    def run(d):
        s = next(x for x in d["sessions"] if x.get("id") == s0["id"])
        s["state"] = "cancelled"
        return s
    return shown(_change(_path(), "sessions", run), user)


# ── 3. the room ───────────────────────────────────────────────────────────────────────────────────────────────────
def key(sid: str):
    return (DOMAIN, str(sid))


def scope(s: Dict[str, Any]) -> str:
    return f"circle:{s['circle_id']}|institution:{_institution_of(s['circle_id']) or 'none'}"


def _may_join(s: Dict[str, Any], user: dict) -> str:
    """The caller's role once every rule of joining holds now; a Refusal otherwise."""
    from agentic_core.live import rooms
    seat = _standing(s, user)
    if seat == "learner" and rooms.peer_of(key(s["id"]), str(s.get("teacher_id"))) is None:
        raise Refusal(409, TEACHER_FIRST)
    return seat


def _standing(s: Dict[str, Any], user: dict) -> str:
    """Review 1 (G52): the rules of joining that must hold for as long as the caller stays in the room, asked on EVERY
    in-room call (room_of), not only at the join: the session still scheduled, its teacher still the circle's onboarded
    teacher, a learner still in the circle with their opt-in standing. (Only at the join: they were asked once, so a
    teacher no longer onboarded went on leading - a new page, materials, breakouts - and a cancelled session's room, or
    a learner who had left the circle, went on chatting and signalling.)"""
    from agentic_core.religious_domain import circle as _ci
    from agentic_core.religious_domain import teachers as _te
    seat = _role(s, user)
    if seat is None:
        raise Refusal(404, NOT_FOUND)
    if s.get("state") != "scheduled":
        raise Refusal(409, CANCELLED)
    teacher = _as_user(s.get("teacher"), s.get("teacher_id"))
    if not s.get("teacher") or _te.record_of(teacher) is None or not any(
            c.get("id") == s["circle_id"] for c in _te._own_circles(teacher)):
        raise Refusal(409, NOT_VETTED)
    if seat == "learner":
        c = next((c for c in _ci._read()["circles"] if c.get("id") == s["circle_id"]), {})
        x = _learners_now(c).get(user.get("username"))
        if x is None or str(x.get("account_id")) != str(user.get("user_id")):
            raise Refusal(409, LEFT_CIRCLE)
    return seat


def join(user: dict, sid: str) -> Dict[str, Any]:
    from agentic_core.auth import core as _core
    from agentic_core.live import rooms
    s = find(user, sid)
    seat = _may_join(s, user)
    out = rooms.join(key(s["id"]), str(user["user_id"]), kind="person",
                     child=bool(_core.is_child_account(user)), scope=scope(s))
    return {**out, "you": seat, "audio_first": True, "video": "optional: the person turns it on", "said": SAID}


def room_of(user: dict, sid: str, breakout_room: bool = False, standing: bool = True):
    """(the live core's key, the caller's account id, whether the caller leads) for a session the caller is in.
    standing=False only to LEAVE: leaving is never refused because the caller's standing has ended."""
    from agentic_core.live import breakout
    s = find(user, sid)
    if standing:
        _standing(s, user)
    k = key(s["id"])
    if breakout_room:
        from agentic_core.live import rooms
        bk = breakout.assigned(k, str(user["user_id"]))
        if bk is None:
            raise rooms.Refused(404, breakout.NOT_PUT)
        k = bk
    return k, str(user["user_id"]), _role(s, user) == "teacher", s


def material(user: dict, sid: str, body: Dict[str, Any]) -> Dict[str, Any]:
    """A reference inside the session's own scope, resolved for the whiteboard's materials list (the teacher's)."""
    from agentic_core.religious_domain import circle as _ci
    s = find(user, sid)
    if _role(s, user) != "teacher":
        raise Refusal(403, NOT_A_TEACHER)
    kind, ref = (body or {}).get("kind"), str((body or {}).get("ref") or "")
    if kind == "passage":
        m = _PASSAGE.match(ref)
        if m and 1 <= int(m.group(1)) <= 114 and 1 <= int(m.group(2)) <= 286:
            a, b = int(m.group(1)), int(m.group(2))
            return {"kind": "passage", "ref": f"{a}:{b}", "shown_from": f"/api/v1/qep/ayah/{a}/{b}",
                    "label": "shown from its named source"}
    if kind == "assignment":
        a = next((a for a in _ci._read()["assignments"] if a.get("id") == ref
                  and a.get("circle") == s["circle_id"]), None)
        if a:
            return {"kind": "assignment", "ref": a["id"], "passage": a.get("passage"),
                    "label": "an assignment of this session's circle"}
    raise Refusal(404, NOT_MATERIAL)


# ── 5. recordings and transcripts, held; made up only ─────────────────────────────────────────────────────────────
def capture(user: dict, sid: str) -> Dict[str, Any]:
    find(user, sid)
    raise Refusal(423, CAPTURE_SAID)


def transcribe(user: dict, sid: str) -> Dict[str, Any]:
    """X16: held for every account, and no engine asked, until the recording policy's dated record; then the session's
    made-up recordings only, for a review account only (teaching_transcript). A live session's sound is never taken."""
    from agentic_core.religious_domain import teaching_transcript as _tt
    s = find(user, sid)
    why = _tt.refusal(user)
    if why:
        raise Refusal(423, why)
    got = _tt.run([i for i in _read_records()["items"] if i.get("session_id") == s["id"]])
    new = [{"item_id": f"tr-{uuid.uuid4().hex[:12]}", "session_id": s["id"], "kind": "transcript",
            "participant": m["participant"], "synthetic": True, "label": _tt.MACHINE_LABEL, "descriptor": None,
            "text": m["text"], "expiry": dict(EXPIRY)} for m in got["made"]]
    if new:                                      # a machine's earlier words for the session are replaced, never piled up
        def put(d):
            d["items"] = [i for i in d["items"] if not (i.get("session_id") == s["id"]
                                                        and i.get("label") == _tt.MACHINE_LABEL)] + new
        _change(_records_path(), "items", put)
    return {**records(user, sid), "transcribed": len(new), "said": got["said"]}


def _label(s: Dict[str, Any], uid: str) -> str:
    if str(s.get("teacher_id")) == uid:
        return "the teacher"
    ids = [str(x.get("account_id")) for x in s.get("learners", [])]
    return f"learner {ids.index(uid) + 1}" if uid in ids else "a participant"


def records(user: dict, sid: str) -> Dict[str, Any]:
    s = find(user, sid)
    uid = str(user.get("user_id"))
    items = [i for i in _read_records()["items"] if i.get("session_id") == s["id"]]
    return {"items": [{**{k: i.get(k) for k in ("item_id", "kind", "synthetic", "label", "text", "descriptor",
                                                    "expiry")},
                       "participant_label": _label(s, str(i.get("participant"))),
                       "yours": str(i.get("participant")) == uid} for i in items],
            "recording": CAPTURE_SAID}


def seed(sid: str) -> int:
    """The Owner's command: MADE-UP items for one session (a made-up signal per participant and a made-up turn each)."""
    s = next((s for s in _read()["sessions"] if s.get("id") == str(sid)), None)
    if s is None:
        raise Refusal(404, NOT_FOUND)
    people = [str(s.get("teacher_id"))] + [str(x["account_id"]) for x in s.get("learners", [])]
    expiry = dict(EXPIRY)
    new = []
    for n, p in enumerate(people, 1):
        new.append({"item_id": f"tr-{uuid.uuid4().hex[:12]}", "session_id": s["id"], "kind": "recording",
                    "participant": p, "synthetic": True, "label": "made-up recording (a synthetic signal)",
                    "descriptor": {"wave": "sine", "hz": 220 * n, "seconds": 5}, "text": None, "expiry": expiry})
        new.append({"item_id": f"tr-{uuid.uuid4().hex[:12]}", "session_id": s["id"], "kind": "transcript",
                    "participant": p, "synthetic": True, "label": "made-up transcript (no machine transcribed it)",
                    "descriptor": None, "text": f"Made-up turn {n}.", "expiry": expiry})
    _change(_records_path(), "items", lambda d: d["items"].extend(new))
    return len(new)


def import_recording(path: Any) -> None:
    raise Refusal(403, IMPORT_REFUSED)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog=COMMAND, description="The Owner's command: made-up teaching records only.")
    sub = ap.add_subparsers(dest="what", required=True)
    sd = sub.add_parser("seed", help="made-up recording and transcript items for one session (synthetic only)")
    sd.add_argument("session_id")
    im = sub.add_parser("import", help="always refused: a real recording is never imported")
    im.add_argument("path")
    a = ap.parse_args(argv)
    try:
        if a.what == "import":
            import_recording(a.path)
        n = seed(a.session_id)
    except Refusal as r:
        print(f"not done: {r.detail}")
        return 1
    print(f"{n} made-up item(s) kept for {a.session_id}")
    return 0


# ── the erasure (agentic_core/retention.py, the one journal's hook rows) ──────────────────────────────────────────
def erase_hook(name, acct) -> int:
    """erase_person.HOOKS row for STORE: the person taken out of every session's learners; a session they taught is
    kept (never deleted), cancelled if still scheduled, its teacher shown as "an erased account"; and the person taken
    out of every open room of this process (their lines and drawings with them)."""
    from agentic_core.live import rooms
    uid = str((acct or {}).get("user_id") or "")
    n = rooms.forget(uid) if uid else 0
    if not _path().exists():
        return n

    def run(d):
        k = 0
        for s in d["sessions"]:
            before = len(s.get("learners", []))
            s["learners"] = [x for x in s.get("learners", []) if x.get("account") != name
                             and not (uid and str(x.get("account_id")) == uid)]
            k += before - len(s["learners"])
            if s.get("teacher") == name or (uid and str(s.get("teacher_id")) == uid):
                s["teacher"], s["teacher_id"] = None, None
                if s.get("state") == "scheduled":
                    s["state"] = "cancelled"
                k += 1
        return k
    return n + _change(_path(), "sessions", run)


def erase_records_hook(name, acct) -> int:
    """erase_person.HOOKS row for RECORDS: every made-up item of the person taken out."""
    uid = str((acct or {}).get("user_id") or "")
    if not uid or not _records_path().exists():
        return 0

    def run(d):
        before = len(d["items"])
        d["items"] = [i for i in d["items"] if str(i.get("participant")) != uid]
        return before - len(d["items"])
    return _change(_records_path(), "items", run)


def _group_cap() -> int:
    from agentic_core.live import rooms
    return rooms.MESH_CAP - 1


GROUP_CAP = _group_cap()


if __name__ == "__main__":
    raise SystemExit(main())
