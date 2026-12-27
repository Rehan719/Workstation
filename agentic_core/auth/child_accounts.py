"""THE CHILD'S EXPERIENCE AND THE GUARDIAN'S CONSENT RECORD (W1958, P6.19 clauses 1-5; W1958 and W1959 built as one
round; the Owner's rulings of 28 Nov 2026 ~20:45 and ~21:50 UK). Children are made-up children only while child
accounts are held (H24): a child review account is made by the Owner's command on the machine, under an adult review
account as its guardian (W1950), and this module is what that child and that guardian meet.

THE CONSENT RECORD (one per child): who consented (the guardian's account), what for (the child's account and each AI
feature by name, and whether the child's recordings may be kept), when, how it was verified (a VerificationMethod: the
one built is the Owner's command attesting a made-up guardian, the Owner's question 56; the public method is chosen
with the solicitor), and when it was withdrawn. The guardian switches each AI feature off (or on again) for the child at
any time, and switches keeping recordings on or off (off by default). WITHDRAWAL stops use and erases: the child's
access ends at once (core.guardian_refusal asks withdrawn(), so sign-in, every request and is_open refuse), and the
child's own records are erased (its switches, its practice record); what remains is the withdrawal itself (who, when).
A "tell someone" message the child sent is a safeguarding record and is kept for the safeguarding lead.

THE AI FEATURES: recitation scoring (H21, rounds W1951-W1953) and AI Ask-a-Scholar (H22, rounds W1954-W1955). Each is
named to the guardian at sign-up (what it does, that it is AI-generated and not checked by a teacher or scholar before
the child sees it, how it is calibrated, and that it can be switched off), and labelled to the child in a child's
words. A round not landed in this tree says plainly that it is coming: nothing is answered, and no stand-in result is
ever shown. A feature round fills its seam (SEAMS) when it lands: W1953 (merged round G53) filled recitation scoring's,
and its status (SEAM_STATUS) says plainly, to the child and the guardian, when it cannot act on this machine yet.

CHILD MODE: answers keep to age-appropriate learning topics; a question about the child's own case is refused with
"ask your teacher or your parent or guardian"; no ranking, streaks or nudges; a recording is scored on this platform's
own machine (never sent out) and not kept unless the guardian switched keeping on; high privacy by default. Contact: a
child account reaches only its own screens (core.child_may_call), so no adult it does not know can reach it; no
messaging is built for a child. "Tell someone" is on every child page and goes to the safeguarding lead's queue; the lead is
the Owner (the Owner's ruling of 2026-12-12, W3402), who reads it on the Safeguarding page (G162), and the child's page
shows the urgent routes.
"""
from __future__ import annotations

import datetime as _dt
import json
import os as _os
import pathlib
import re
from typing import Protocol

from agentic_core.auth.account_origin import NAME_THE_OWNERS_ACCOUNT

CONSENT_NAME = "child_consent.json"
QUEUE_NAME = "safeguarding_queue.jsonl"
TELL_MOST = 2000                       # a "tell someone" message is kept whole up to this many characters
PAGE_MOST = 120

#  ── THE AI FEATURES, as the guardian is told of them at sign-up and the child is shown them ───────────────────────
FEATURES = (
    {"id": "recitation_scoring", "hold": "H21", "rounds": "W1951-W1953", "name": "Recitation scoring",
     "child_name": "Check my reading",
     "does": ("Your child records themselves reading aloud, and a computer program on this platform's own machine "
              "marks where the reading may differ from the text in a few stated rules; the rules it cannot judge are "
              "said as not assessed. The recording is never sent to another company."),
     "ai": ("It is AI-generated: a computer program makes each mark, and a teacher or scholar does not check a mark "
            "before your child sees it."),
     #  (basefix 2026-11-29) the Owner's ruling of about 21:40 on 28 November: calibration runs autonomously against
     #  trusted sources, and the agreement measured is shown
     "calibrated": ("A rule is marked only where the program has been calibrated on its own against trusted sources "
                    "and agrees with them closely enough; the rounds that build it (W1951-W1953) measure that "
                    "agreement for each rule, it is shown beside the rule's marks, and every other rule says not "
                    "assessed."),
     "child_does": "Read out loud and a computer gives you some tips.",
     "child_label": ("A computer made these tips, not a teacher. Computers can get things wrong. Your teacher knows "
                     "best.")},
    {"id": "ask_a_scholar", "hold": "H22", "rounds": "W1954-W1955", "name": "AI Ask-a-Scholar",
     "child_name": "Ask a question",
     "does": ("Your child types a question about what they are learning, and a computer program drafts a short answer "
              "only from sources a scholar has approved, naming each source. A question about your child's own life "
              "or own case is not answered: your child is told to ask their teacher or their parent or guardian."),
     "ai": ("It is AI-generated: a computer program writes each answer, and a teacher or scholar does not check an "
            "answer before your child sees it."),
     #  (basefix 2026-11-29) the same ruling of about 21:40: calibrated on its own against trusted sources, shown
     "calibrated": ("It is calibrated on its own against trusted sources before it is offered, and the rounds that "
                    "build it (W1954-W1955) measure how often it agrees, which is shown beside its answers; it answers "
                    "only on age-appropriate learning topics."),
     "child_does": "Ask about what you are learning and a computer helps you.",
     "child_label": ("A computer wrote this answer, not a teacher or a scholar. Computers can get things wrong. Check "
                     "with your teacher.")},
)
FEATURE_IDS = tuple(f["id"] for f in FEATURES)
#  A feature round fills its own seam when it lands (a function taking the child's account and what it was given). An
#  empty seam is "coming": nothing is scored or answered, and nothing stands in for it.
SEAMS: dict = {}
#  W1953 (merged round G53) - a filled seam also says, through its status, whether it can act on this machine now
#  ({"ready", "child_said", "guardian_said"}): built but not ready is said plainly to the child and the guardian
SEAM_STATUS: dict = {}
#  the module that fills each seam, imported on first ask (so the seam is filled whichever module the app loaded first)
SEAM_MODULES = {"recitation_scoring": "agentic_core.religious_domain.recitation_scoring",
                #  G54 (W1955, P6.17 clause 6) - the child's form of AI Ask-a-Scholar
                "ask_a_scholar": "agentic_core.religious_domain.ask_scholar"}
#  G158 (FU-2938; P6.16 clause 5) - the words of the child's recorder, sent only while the child's form is ready on this
#  machine (the acoustic model installed and a rule calibrated against qualified teachers' marks); until then the answer
#  carries none, so the page draws no recorder and asks for no microphone
RECORDER_CHILD = {
    "grown_up": "My grown-up is here with me now.",
    "first": "Do this with your grown-up. When they are next to you, tick the box.",
    "chapter": "Chapter number", "verse": "Verse number",
    "said": ("Your voice stays on this device until you press Send. Then this platform's own computer listens to it "
             "once. It is not sent to any other company."),
    "send": "Send my reading", "sending": "Sending...",
    "failed": "It did not work this time. Tell your grown-up."}
COMING_CHILD = "This is coming soon. It is not ready yet, so nothing happens when you use it today."
COMING_GUARDIAN = ("Coming: the round that builds it ({rounds}) has not landed, so it does nothing for your child yet; "
                   "your choice below is kept and used once it lands.")
SWITCHED_OFF_CHILD = "Your grown-up has switched this off for you."
PERSONAL = ("That sounds like a question about you and your own life. Please ask your teacher or your parent or "
            "guardian. They know you and can help.")
ASK_WORDS = "ask your teacher or your parent or guardian"
#  first-person words: a child's question carrying one is about the child's own case, and goes to a person. Review 1
#  (2026-11-29): "we", "us", "our", "home" and the wider family too ("we fight at home" was answered as a learning
#  question); over-sending a child to a person is the safe side.
_PERSONAL = re.compile(r"\b(i|i'm|im|i've|ive|i'd|me|my|mine|myself|we|we're|us|our|ours|ourselves|home|mum|mom|"
                       r"mummy|mommy|dad|daddy|parent|parents|stepmum|stepdad|nan|nana|gran|granny|grandma|grandad|"
                       r"grandpa|uncle|aunt|auntie|cousin|brother|sister|family)\b", re.IGNORECASE)
LEARNING_TOPICS = ("the letters and their sounds", "reading aloud and its rules", "memorising a short passage",
                   "the meanings of words being learnt", "manners and good character as taught in class")
KEEP_OFF = ("Recordings are not kept: each is read on this platform's own machine and then thrown away (the "
            "default).")
#  W1958 review 2 (2026-11-29) - keeping is a choice for when scoring lands: until then nothing is scored or kept, on
#  or off, and the guardian is told so (it said "each is scored" and, switched on, "a recording is kept")
KEEP_NOW = ("Coming: scoring (W1951-W1953) has not landed, so no recording is scored or kept today, whichever you "
            "choose; your choice below is kept and used once it lands.")
KEEP_ON = ("The guardian switched keeping on: a recording is kept on this platform's own machine only, never shared, "
           "and erased if consent is withdrawn or keeping is switched off.")
#  W1953 (merged round G53) built scoring for a child and kept nothing; G77 (FU-2937) builds keeping: with the
#  guardian's switch on, a recording that was scored is kept in the child's own record on this machine (never its tips);
#  with it off nothing is kept; switching it off or withdrawing consent erases what was kept
KEEP_BUILT = ("Built: a recording is scored on this platform's own machine. With keeping off (the default) it is thrown "
              "away and nothing of it is kept. With keeping on, a recording that was scored is kept on this machine "
              "only, in your child's own record (never its tips, never shared), and you see which verses were "
              "recorded on your page; switching keeping off or withdrawing consent erases every recording kept.")

#  ── "TELL SOMEONE" AND THE SAFEGUARDING LEAD ─────────────────────────────────────────────────────────────────────
#  W3402 (FU-2076) - the Owner's ruling of 2026-12-12 ("go with your recommendations"; E3 of 11 Dec): the Owner is the
#  named safeguarding lead, for the review and preview stage (made-up children only). Named by role, never by a personal
#  name. The queue is the lead's to read (the Safeguarding page, GET /api/v1/child-mode/safeguarding), so a child's
#  "tell someone" message reaches the Owner. The lead's training is after build complete (FU-2076, open).
SAFEGUARDING_LEAD = "the Owner"
TELL_SOMEONE = ("If something online or offline has upset you or made you feel unsafe, you can tell someone here. "
                "Only the grown-up who keeps children safe here can read it. We cannot say when they will.")
#  THE OWNER'S RULING of 27 December 2026 (FU-3740). Asked "When a child's worry or complaint is about the safeguarding lead, may
#  another administrator read it instead?", the Owner answered "No, lead only". So the child is told before writing, beside every
#  box the lead reads and not behind a press. Childline's cost and hours are not said: its page has not been read (FU-3520).
ABOUT_THE_READER = ("Is it about the grown-up who keeps children safe here? Then do not write it in this box. Tell another "
                    "grown-up you trust, or contact Childline on 0800 1111. If you are in danger, call 999. You can tell us "
                    "about anything else here.")
#  the same, for a grown-up (the guardian's page and the open page for a complaint about data)
FROM_A_CHILD = ("When a child writes to us from their own page (Tell someone, a complaint, or what is hard to use), only the "
                "safeguarding lead reads it, and nobody else here. That is so even when it is about the lead. So the child is told, "
                "before writing, not to write about the lead there, but to tell another grown-up they trust or contact Childline "
                "on 0800 1111, and to call 999 if they are in danger. While no lead is known, nobody here can read it, and the "
                "child is told that too.")
#  THE CHILD IS TOLD WHAT IS TRUE NOW (G162's review, the coordinator's direction of 2026-12-26). While no account is known
#  as the lead's nobody can read a message (may_read_queue), so nothing a child reads says that anybody can: it says first to
#  tell a grown-up they trust, then the ways above, then that the words are kept. Read again each time the words are shown,
#  and once more after a message is kept, so a lead gone in between leaves no promise standing. Child mode is in English only.
TELL_NOBODY = "Tell a grown-up you trust now. Nobody here can read what you write in this box yet."
KEPT_NOBODY = "If you write here, your words are kept, but nobody here can read them yet."
URGENT = ("If you are in danger right now, call 999, or tell a grown-up near you.",
          "If you're under 19, you can contact Childline, by phone on 0800 1111 or online.",   # docs/SOURCES.json, nidirect-urgent-care-pages, childline
          "You can always talk to your teacher or your parent or guardian.")
TOLD = ("Thank you for telling us. Your message is kept, and the grown-up who keeps children safe here can read it. We "
        "cannot say when they will. You did the right thing.")
TOLD_NOBODY = ("Tell a grown-up you trust now. Your message is kept, but nobody here can read it yet. You did the right "
               "thing.")
KEPT_ONLY = "Your message is kept. You did the right thing."      # beside words the page could not ask about again
MAY_NOT_BE_KEPT = "Tell a grown-up you trust now. Your message may not have been kept."
#  the five children's tools (M07, W1813), in a child's words; each is done with a grown-up, as its screen says
TOOL_PAGES = {"memorisation-practice": ("/children/memorisation-practice", "Practise remembering, with your grown-up"),
              "own-past-challenge": ("/children/own-past-challenge", "Beat your own last week, with your grown-up"),
              "teaching-aids": ("/children/teaching-aids", "Lesson sheets, for your teacher"),
              "private-reflection": ("/children/private-reflection", "Think and write, with your grown-up"),
              "self-check-in": ("/children/self-check-in", "How am I today? With your grown-up")}
NO_RANKING = ("No ranking, no streaks and no reminders to come back: what a child does here is compared with nobody "
              "and counted for no one.")
PRIVACY = ("High privacy by default: no profile, no photo, no birth date, no location, nothing shared, and nothing "
           "about the child used to choose what is shown.")


class VerificationMethod(Protocol):
    """How a guardian's consent is verified. The public method is chosen with the solicitor (the Owner's question 56);
    the one built is OwnerCommandAttests."""
    id: str
    said: str

    def refuses(self, child_acct: dict, guardian_acct: dict | None) -> str | None: ...


class OwnerCommandAttests:
    id = "owner-command-attests-made-up-guardian"
    said = ("the Owner's command on the machine attests the guardian of a made-up child under review; no real child's "
            "or real guardian's consent is taken here")

    def refuses(self, child_acct, guardian_acct):
        from agentic_core.auth import core, review_accounts as ra
        c = child_acct.get("child") if isinstance(child_acct, dict) else None
        why = ra._refuse_a_real_child(c)
        if why:
            return why
        if c["consent"]["how"] != ra.CONSENT_HOW:
            return "the consent was not attested by the Owner's command"
        if core.guardian_refusal(child_acct, core._get_user_strict):
            return "the child's guardian is not an active adult review account"
        if not isinstance(guardian_acct, dict) or guardian_acct.get("user_id") != c["guardian_id"]:
            return "the consent is not this guardian's"
        return None


METHODS = {OwnerCommandAttests.id: OwnerCommandAttests()}


class NotChildMode(Exception):
    """Raised with the sentence a route answers; the route chooses the status."""


def _now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _dir() -> pathlib.Path:
    from agentic_core.auth import core
    return pathlib.Path(core._USER_STORE).parent      # beside the users store, as the review-accounts log is


def consent_path() -> pathlib.Path:
    return _dir() / CONSENT_NAME


def queue_path() -> pathlib.Path:
    return _dir() / QUEUE_NAME


def _read() -> dict:
    """The consent store read whole; one that cannot be read raises (every reader fails closed)."""
    p = consent_path()
    if not p.exists():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(d, dict):
        raise ValueError("the consent store is not a JSON object")
    return d


def _write(d: dict) -> None:
    from agentic_core.config import atomic_write_json
    consent_path().parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(consent_path(), d)


#  FU-3551 - CHILD MODE CLOSED BECAUSE THE CONSENT RECORDS MAY BE OLDER THAN WHAT A GUARDIAN SAID SINCE. A store that lacks a
#  withdrawal reads as a consent that stands, so after a restore with nothing to hold it against, no child is let in until
#  that child's own guardian has been asked. The closing is kept IN the consent store (review 2 of G188: a file beside it was
#  lost by the next restore, opened every child at once when it was taken away, and on Windows took a hidden ".txt"), with
#  each child whose guardian was asked since. A file beside the store whose name begins OLDER_COPY closes every child too: it
#  is what a restore makes when the store cannot be written, and what a person may make by hand
from agentic_core.older_copies import ASK_COMMAND, CHILD_CLOSED as OLDER_COPY, CHILD_CLOSED_SAID as OLDER_COPY_SAID  # noqa: E402

CLOSED_KEY = "older_copy"
CONSENT_UNREAD = "The guardian's consent for this child account could not be read, so child mode is closed to it."
CONSENT_ROW = "consent_row"             # on a child's account: its row in the consent store was written (begin)


def _closing_files(folder=None) -> list:
    """The files beside the consent store that close child mode, by the start of their name (Windows may add an end to it)."""
    d = pathlib.Path(folder or _dir())
    return [d / n for n in (_os.listdir(d) if d.is_dir() else []) if n.casefold().startswith(OLDER_COPY)]


def consent_may_be_older(child_id=None) -> bool:
    """Whether child mode is closed to this child (or, with none named, to any) until its guardian has been asked. What
    cannot be read answers yes."""
    try:
        if _closing_files():
            return True
        d = _read()
    except (OSError, ValueError):
        return True
    if CLOSED_KEY not in d:
        return False
    c = d[CLOSED_KEY]
    asked = c.get("asked") if isinstance(c, dict) else None
    row = asked.get(child_id) if isinstance(asked, dict) and isinstance(child_id, str) else None
    return not (isinstance(row, dict) and row.get("said") == "yes")


def close_child_mode(folder=None, why: str = "a restore") -> bool:
    """Child mode closed to every child of the data folder until each guardian is asked again, whoever was asked before.
    Whether the consent store itself says so (else the file beside it does)."""
    from agentic_core.config import atomic_write_json, store_lock
    d = pathlib.Path(folder or _dir())
    p = d / CONSENT_NAME
    d.mkdir(parents=True, exist_ok=True)
    try:
        with store_lock(p):
            held = _read_store(p)
            held[CLOSED_KEY] = {"at": _now(), "why": str(why)[:200], "asked": {}}
            atomic_write_json(p, held)
        return True
    except (OSError, ValueError):                       # a store that is not whole is closed already; the file says why
        (d / OLDER_COPY).write_bytes(OLDER_COPY_SAID.encode("utf-8"))
        return False


def close_after_a_disk_restore(since: str) -> None:
    """The whole disk was put back older than an erasure journalled at SINCE (erase_person.replay): it is older than what a
    guardian said since, too. Closed once for it, not again at each start after the guardians were asked."""
    from agentic_core.auth import core
    try:
        c = _read().get(CLOSED_KEY)
    except (OSError, ValueError):                       # closed already, to every child
        return
    if any(core.is_child_account(a) for a in core._load_users_strict().values()) \
            and not (isinstance(c, dict) and str(c.get("at") or "") >= str(since)):
        close_child_mode(why="the disk was put back from an older copy")


def both_said(one: dict, other: dict) -> dict:
    """Two copies of the consent store as one that loses nobody's no: a withdrawal in either stands, each switch is the one
    set last, and child mode closed in ONE stays closed (OTHER's closing is asked by whoever joins them)."""
    def later(a, b):
        a, b = (x if isinstance(x, dict) else {} for x in (a, b))
        return b if str(b.get("at") or "") > str(a.get("at") or "") else a
    out = {}
    for k in [*one, *(k for k in other if k not in one)]:
        a, b = one.get(k), other.get(k)
        if k == CLOSED_KEY or not (isinstance(a, dict) and isinstance(b, dict)):
            out[k] = a if a is not None else b
        elif a.get("withdrawn_at") or b.get("withdrawn_at"):
            out[k] = a if a.get("withdrawn_at") else b
        else:
            out[k] = {**b, **a}
            fa, fb = (x.get("features") if isinstance(x.get("features"), dict) else {} for x in (a, b))
            if fa or fb:
                out[k]["features"] = {f: later(fa.get(f), fb.get(f)) for f in {**fb, **fa}}
            if a.get("keep_recordings") or b.get("keep_recordings"):
                out[k]["keep_recordings"] = later(a.get("keep_recordings"), b.get("keep_recordings"))
    return out


def begin(acct: dict) -> None:
    """The child's own row, written as its account is made (review 2 of G188): from then on a store without the row says the
    record was lost, never that the consent stands. Child mode closed by a restore is open to a child made since, whose
    guardian has just been asked."""
    from agentic_core.config import store_lock
    c = acct["child"]
    consent_path().parent.mkdir(parents=True, exist_ok=True)
    with store_lock(consent_path()):
        d = _read()
        d[acct["user_id"]] = {"given_at": c["consent"]["at"], "guardian_id": c["guardian_id"]}
        if isinstance(d.get(CLOSED_KEY), dict) and isinstance(d[CLOSED_KEY].get("asked"), dict):
            d[CLOSED_KEY]["asked"][acct["user_id"]] = {"said": "yes", "at": _now()}
        _write(d)


def _row_lost(child_id: str) -> bool:
    """A child whose account says its consent row was written, asked when the store has none."""
    from agentic_core.auth import core
    return any(isinstance(a, dict) and a.get("user_id") == child_id and a.get(CONSENT_ROW)
               for a in core._load_users_strict().values())


def consent_refusal(child_id) -> str | None:
    """Why this child's consent does not stand, in a sentence, or None. A store that cannot be read, a row that was lost and
    a store that may be older than what the guardian said are each a no: a child's access never rests on a record that was
    not read."""
    from agentic_core.auth import core
    if not isinstance(child_id, str) or not child_id:
        return CONSENT_UNREAD
    try:
        d = _read()
        if child_id in d and not isinstance(d[child_id], dict):
            return CONSENT_UNREAD
        if (d.get(child_id) or {}).get("withdrawn_at"):
            return core.CHILD_CONSENT_WITHDRAWN
        if consent_may_be_older(child_id):
            return OLDER_COPY_SAID
        return CONSENT_UNREAD if child_id not in d and _row_lost(child_id) else None
    except Exception:                                   # noqa: BLE001 - whatever stopped the read, it is not a yes
        return CONSENT_UNREAD


#  G193 (FU-3782) - A CHILD WHOSE RECORD CANNOT BE READ: one damaged file closes child mode to that child alone. What the record holds
#  is not known, so nothing of the child is shown or acted on; telling someone, the ways to get help and what a child
#  may say about the platform (G194) still answer, for this child too. The guardian's consent, its switches and its withdrawal stand in another store and stay in the guardian's hands.
RECORD_SHUT_CHILD = ("Your page cannot be opened just now. You did nothing wrong. Ask your grown-up to help. You can still tell someone. "
                     "If you are in danger right now, call 999.")
RECORD_SHUT = ("A record kept for {n} cannot be read, so child mode is not opened for this child and nothing of theirs is shown or "
               "changed. Ask the administrator of this platform to mend the children's records. To get help, call 999 if somebody is in "
               "danger; every other way to get help on this platform still answers.")


def record_unread(acct) -> bool:
    """Whether the practice record of this child, or of its guardian (who notes the child's practice there), cannot be read whole."""
    from agentic_core.api import qep_children as _qc
    c = acct.get("child") if isinstance(acct.get("child"), dict) else {}
    return any(_qc.unread(n) for n in (acct.get("username"), c.get("guardian")) if isinstance(n, str) and n)


def _record_read_or_refused(acct) -> None:
    if record_unread(acct):
        c = acct.get("child") if isinstance(acct.get("child"), dict) else {}
        raise NotChildMode(RECORD_SHUT.format(n=c.get("display_name") or "this child"))


def withdrawn(child_id) -> bool:
    """Whether this child's consent does not stand: the guardian withdrew it, or it cannot be known (consent_refusal)."""
    return consent_refusal(child_id) is not None


def _hold_row(f: dict) -> dict:
    from agentic_core import holds
    return holds.row(f["hold"])


def _seam(fid: str):
    """The feature's seam, its module imported on first ask (W1953); None while its round has not landed."""
    if SEAMS.get(fid) is None and fid in SEAM_MODULES:
        import importlib
        try:
            importlib.import_module(SEAM_MODULES[fid])
        except ImportError:                     # not in this tree: the feature stays coming
            return None
    return SEAMS.get(fid)


def _coming(f: dict) -> bool:
    return not _hold_row(f).get("built") or _seam(f["id"]) is None


def _status(f: dict) -> dict:
    """W1953 - a built feature's status on this machine now; a seam that says nothing is not ready."""
    fn = SEAM_STATUS.get(f["id"])
    st = fn() if callable(fn) else None
    if not isinstance(st, dict):
        return {"ready": False, "child_said": COMING_CHILD, "guardian_said": COMING_GUARDIAN.format(rounds=f["rounds"])}
    return st


def record_of(child_acct: dict) -> dict:
    """The child's consent record: from the child's own record (who, when, how) and the guardian's switches."""
    c = child_acct["child"]
    mine = _read().get(child_acct["user_id"]) or {}
    sw = mine.get("features") if isinstance(mine.get("features"), dict) else {}
    keep = mine.get("keep_recordings") if isinstance(mine.get("keep_recordings"), dict) else {}
    return {"child": child_acct["username"], "display_name": c["display_name"], "age_band": c["age_band"],
            "who": c["guardian"], "when": c["consent"]["at"], "how_verified": OwnerCommandAttests.said,
            "method": OwnerCommandAttests.id,
            "what_for": (["a made-up child's review account (child mode)"]
                         + [f"{f['name']} (AI-generated)" for f in FEATURES]
                         + ["keeping the child's recordings (off unless switched on)"]),
            "features": {f["id"]: {"name": f["name"], "on": (sw.get(f["id"]) or {}).get("on", True) is True,
                                   "changed_at": (sw.get(f["id"]) or {}).get("at")} for f in FEATURES},
            "keep_recordings": {"on": keep.get("on") is True, "changed_at": keep.get("at")},
            "withdrawn_at": mine.get("withdrawn_at")}


def signup_notice(child_acct: dict) -> list:
    """What the guardian is told at sign-up, feature by feature, and shown on the adult account after."""
    rec = record_of(child_acct)
    out = []
    for f in FEATURES:
        out.append({"feature": f["id"], "name": f["name"], "does": f["does"], "ai": f["ai"],
                    "calibrated": f["calibrated"], "child_sees": f["child_label"],
                    "switch": "You can switch this off for your child at any time, and on again.",
                    "now": (COMING_GUARDIAN.format(rounds=f["rounds"]) if _coming(f) else _status(f)["guardian_said"]),
                    "on": rec["features"][f["id"]]["on"]})
    out.append({"feature": "keep_recordings", "name": "Keeping recordings",
                "does": KEEP_ON if rec["keep_recordings"]["on"] else KEEP_OFF, "on": rec["keep_recordings"]["on"],
                "now": KEEP_NOW if _coming(FEATURES[0]) else KEEP_BUILT,
                "switch": "Off unless you switch it on; you can switch it off again at any time."})
    return out


def signup_text(child_acct: dict) -> str:
    """The notice as the Owner's command prints it when it makes the child (the guardian is told at sign-up)."""
    lines = ["What the guardian is told (it is also shown on the guardian's account):"]
    for n in signup_notice(child_acct):
        lines.append(f"- {n['name']}: {n['does']}")
        for k in ("ai", "calibrated", "now"):
            if n.get(k):
                lines.append(f"    {n[k]}")
        lines.append(f"    {n['switch']}")
    lines.append(f"- {NO_RANKING}")
    lines.append(f"- {PRIVACY}")
    return "\n".join(lines)


def _account(name: str):
    from agentic_core.auth import core
    acct = core._get_user_strict(name) if isinstance(name, str) and name else None
    return acct if isinstance(acct, dict) else None


def child_of(user) -> dict:
    """The signed-in child review account, or NotChildMode: a review account (read from the users store) in child
    mode, a made-up child's, its consent not withdrawn, while H24 opens for it."""
    from agentic_core import holds
    from agentic_core.auth import core
    from agentic_core import preview as _pv3400
    if _pv3400.is_preview_person(user):
        #  W3400 (P6.21) - the Owner's local preview, child view: the preview's made-up child only (never an account,
        #  never a real name, age or school), while its consent is not withdrawn in the preview's own store
        acct = _pv3400.PEOPLE["child"] if user.get(_pv3400.MARK) == "child" else None
        if not _pv3400.made_up_child(acct):
            raise NotChildMode("Child mode in preview is the made-up child's view: switch the preview to it.")
        if withdrawn(acct["user_id"]):
            raise NotChildMode("The guardian withdrew consent for this child account, so child mode is closed to it.")
        if not holds.is_open("H24", user):
            raise NotChildMode("Child accounts are held from the public (H24).")
        return {**acct, "child": dict(acct["child"])}
    if not isinstance(user, dict) or not core.review_account_kind(user):
        raise NotChildMode("Child mode is only for a made-up child's review account while child accounts are held.")
    acct = _account(user.get("username"))
    if not acct or acct.get("review_mode") != "child" or acct.get("user_id") != user.get("user_id"):
        raise NotChildMode("Child mode is only for a made-up child's review account while child accounts are held.")
    if OwnerCommandAttests().refuses(acct, _account(acct["child"].get("guardian"))):
        raise NotChildMode("This child account has no verified guardian's consent, so child mode is closed to it.")
    if withdrawn(acct["user_id"]):
        raise NotChildMode("The guardian withdrew consent for this child account, so child mode is closed to it.")
    if not holds.is_open("H24", user):
        raise NotChildMode("Child accounts are held from the public (H24).")
    return acct


def children_of(user, closed: bool = False) -> list:
    """The adult review account's own children (from what /me says of its guardian notices); with `closed`, those too that
    wait for the Owner to ask this guardian again."""
    from agentic_core.auth import core
    from agentic_core import preview as _pv3400
    if _pv3400.is_preview_person(user) and user.get(_pv3400.MARK) == "owner":
        #  W3400 (P6.21) - the Owner's local preview: the Owner is the made-up child's guardian; the page shows it only
        return [{**_pv3400.PEOPLE["child"], "child": dict(_pv3400.PEOPLE["child"]["child"])}]
    said = core.review_said(user) if isinstance(user, dict) else None
    if not said or said.get("mode") != "adult":
        raise NotChildMode("The guardian's page is for an adult review account that is a made-up child's guardian.")
    kids = []
    for n in said.get("guardian_notices") or []:
        acct = _account(n.get("child"))
        if acct and (not OwnerCommandAttests().refuses(acct, _account(user.get("username"))) or closed and waits_for(acct)):
            kids.append(acct)
    return kids


def waits_for(acct: dict) -> bool:
    """Closed only until the guardian has been asked again: that guardian may still withdraw."""
    from agentic_core.auth import core
    return core.guardian_access_refusal(acct) is None and consent_refusal(acct["user_id"]) == OLDER_COPY_SAID


def _guardians_child(user, child_name: str, closed: bool = False) -> dict:
    for acct in children_of(user, closed):
        if acct["username"] == child_name:
            return acct
    raise NotChildMode("That is not a child of this guardian's account.")


def _change(user, child_name: str, how) -> dict:
    from agentic_core.config import store_lock
    acct = _guardians_child(user, child_name)
    consent_path().parent.mkdir(parents=True, exist_ok=True)
    with store_lock(consent_path()):
        d = _read()
        mine = d.setdefault(acct["user_id"], {})
        if mine.get("withdrawn_at"):
            raise NotChildMode("Consent for this child was withdrawn; nothing can be switched.")
        how(mine)
        mine["guardian_id"] = user.get("user_id")
        _write(d)
    return record_of(acct)


def set_feature(user, child_name: str, feature: str, on: bool) -> dict:
    if feature not in FEATURE_IDS:
        raise NotChildMode(f"The AI features are {', '.join(FEATURE_IDS)}.")
    return _change(user, child_name, lambda m: m.setdefault("features", {}).__setitem__(
        feature, {"on": on is True, "at": _now()}))


def set_keep(user, child_name: str, on: bool) -> dict:
    """The guardian's switch for keeping recordings. G77 (FU-2937): switching it off erases every recording kept."""
    rec = _change(user, child_name, lambda m: m.__setitem__("keep_recordings", {"on": on is True, "at": _now()}))
    if on is not True:
        acct = _guardians_child(user, child_name)
        rec = {**rec, "recordings_erased": erase_recordings(acct["user_id"])}
    return rec


def withdraw(user, child_name: str) -> dict:
    """Withdrawal stops use and erases: the child's switches and its practice record are erased, and the child's
    access ends (core.guardian_refusal). What remains is who withdrew and when."""
    return _withdraw(_guardians_child(user, child_name, closed=True), user.get("username"))


def _withdraw(acct: dict, by) -> dict:
    from agentic_core.config import store_lock
    erased = []
    with store_lock(consent_path()):
        d = _read()
        d[acct["user_id"]] = {"withdrawn_at": _now(), "withdrawn_by": by,
                              "what": "the guardian withdrew consent; the child's records were erased"}
        _write(d)
    erased.append("the guardian's switches for this child")
    if _erase_practice(acct["username"]):
        erased.append("the child's practice record")
    #  G47 (W1920, FU-2838) - the child's facts (sittings, portions noted, limits, theme) and any code issued for it
    if erase_hook(acct["username"], {"user_id": acct["user_id"]}):
        erased.append("the child's facts, limits and theme, any recordings kept, and any code issued for it")
    #  G186 (FU-3516): the guardian's own file may hold them: none made or part made outlives the withdrawal
    from agentic_core.migration import bundle as _b186
    fetched = ""
    try:
        if _b186.erase_account_hook(acct["username"], acct):
            erased.append("every bundle held on the server until fetched")
    except _b186.StillOpen:                     # its own request ends it: one being packed is refused at its end, one sent is removed
        fetched = "; a bundle that was being packed or fetched at this moment, until its request ends"
    return {"child": acct["username"], "withdrawn_at": d[acct["user_id"]]["withdrawn_at"], "erased": erased,
            "kept": ("the withdrawal itself (who and when); any message the child sent with tell someone, a "
                     "safeguarding record kept for the safeguarding lead"
                     + ("" if can_be_read() else "; no lead is known yet, so nobody here can read it") + fetched)}


def _erase_practice(name: str) -> int:
    from agentic_core.api import qep_children as _qc
    p = pathlib.Path(_qc._record_path(name))
    if not p.exists():
        return 0
    p.unlink()
    return 1


def erase_withdrawn_again() -> int:
    """After a restore (erase_person.replay, in full): what a withdrawal erased of a child is erased again, since an older
    copy holds it. The withdrawal itself is kept. How many things were erased."""
    from agentic_core.auth import core
    try:
        rows, n = _read(), 0
    except (OSError, ValueError):                       # child mode is closed, and an administrator is told (closed_said)
        return 0
    for name, a in core._load_users_strict().items():
        row = rows.get(a.get("user_id")) if core.is_child_account(a) else None
        if isinstance(row, dict) and row.get("withdrawn_at"):
            n += _erase_practice(name) + erase_hook(name, a)
    return n


#  ── OPENED AGAIN, ONE GUARDIAN AT A TIME (review 2 of G188) - the Owner's command (review_accounts guardian-said) ─────
def waiting_to_be_asked() -> list:
    """The children closed because it cannot be known what their guardian last said: [(the child's account, why asking the
    guardian cannot open it, or None)]. A consent store or users store that cannot be read raises."""
    from agentic_core.auth import core
    users, rows, out = core._load_users_strict(), _read(), []
    for a in sorted((a for a in users.values() if core.is_child_account(a)), key=lambda a: str(a.get("username"))):
        row = rows.get(a.get("user_id"))
        if core.access_revoked(a) or (isinstance(row, dict) and row.get("withdrawn_at")):
            continue
        if consent_may_be_older(a.get("user_id")) or (row is None and a.get(CONSENT_ROW)):
            out.append((a, core.guardian_access_refusal(a, users.get)))
    return out


def guardian_said(child_name: str, said: str, by: str) -> dict:
    """What the guardian answered when the Owner asked. "no": the withdrawal, as the guardian makes it. "yes": child mode is
    open to this one child, with every switch off until the guardian sets it, since an older copy may hold one on that they
    turned off, and with every teacher's link to the child ended, since one may have been ended since."""
    from agentic_core.auth import teacher_vetting as _tv
    from agentic_core.config import store_lock
    acct, why = {a.get("username"): (a, w) for a, w in waiting_to_be_asked()}.get(child_name, (None, None))
    if acct is None:
        raise NotChildMode("That is not a child whose guardian has to be asked.")
    if said == "no":
        return _withdraw(acct, by)
    if said != "yes":
        raise NotChildMode("The answer is yes or no.")
    if why:
        raise NotChildMode(why)
    try:
        ended = _tv.unlink_child(acct["user_id"])
    except _tv.Refusal as exc:
        raise NotChildMode(f"{exc.detail}, so the child stays closed.") from None
    erase_recordings(acct["user_id"])
    now = _now()
    with store_lock(consent_path()):
        d = _read()
        closed = CLOSED_KEY in d or bool(_closing_files())
        d[acct["user_id"]] = {"given_at": acct["child"]["consent"]["at"], "guardian_id": acct["child"]["guardian_id"],
                              "asked_again_at": now, "features": {f: {"on": False, "at": now} for f in FEATURE_IDS},
                              "keep_recordings": {"on": False, "at": now}}
        if closed:                                      # the others stay closed; a row lost alone closed this child alone
            c = d.get(CLOSED_KEY)
            if not (isinstance(c, dict) and isinstance(c.get("asked"), dict)):
                c = {"at": now, "why": "a file beside the store closed child mode", "asked": {}}
            d[CLOSED_KEY] = {**c, "asked": {**c["asked"], acct["user_id"]: {"said": "yes", "at": now}}}
        _write(d)
    for p in _closing_files():                          # what the file said is in the store now
        p.unlink()
    return {"child": child_name, "teacher_links_ended": ended}


CLOSED_SAID = ("Child mode is closed to {n}. The consent records came from a backup, or were lost, so a guardian may have said no "
               "since. Ask each guardian. Then, on the computer that runs the platform, open a terminal in the platform's folder "
               "and run: " + ASK_COMMAND + " ask-guardians. It lists each child and says what to type next.")
CLOSED_UNREAD = ("Child mode is closed because the consent records cannot be read. On the computer that runs the platform, the "
                 "file " + CONSENT_NAME + ", beside the accounts' file, is damaged. Restore the latest backup, then ask each "
                 "guardian: " + ASK_COMMAND + " ask-guardians.")


def closed_said() -> str:
    """To an administrator: that child mode is closed, why, and what to do about it, in plain words; "" when it is not."""
    from agentic_core.auth import core
    try:
        users = core._load_users_strict()
        if not any(core.is_child_account(a) for a in users.values()):
            return ""
        n = len(waiting_to_be_asked())
    except Exception:                                   # noqa: BLE001 - said, never taken for open
        return CLOSED_UNREAD
    return CLOSED_SAID.format(n=f"{n} child account{'' if n == 1 else 's'}") if n else ""


def _feature_now(acct: dict, f: dict) -> dict:
    rec = record_of(acct)
    on = rec["features"][f["id"]]["on"]
    coming = _coming(f)
    st = _status(f) if on and not coming else {"ready": False, "child_said": ""}
    out = {"id": f["id"], "name": f["child_name"], "does": f["child_does"], "label": f["child_label"],
           "on": on, "coming": coming, "ready": bool(st["ready"]),
           "said": SWITCHED_OFF_CHILD if not on else (COMING_CHILD if coming else st["child_said"])}
    if out["ready"] and f["id"] == FEATURE_IDS[0]:      # G158 (FU-2938) - never while it is off, coming or not ready
        out["recorder"] = dict(RECORDER_CHILD)
    return out


def can_be_read() -> bool:
    """Whether anybody can read a child's message now. With sign-in off the one person is the Owner, who can. Whatever cannot
    be read about the accounts answers no (lead_known)."""
    from agentic_core.auth import core
    return SAFEGUARDING_LEAD is not None and (not core.auth_enabled() or lead_known())


def tell_someone_said() -> dict:
    """What a child reads beside "tell someone", as it stands at this moment."""
    known = can_be_read()
    return {"said": TELL_SOMEONE if known else TELL_NOBODY, "lead_named": known,
            "lead_said": "" if known else KEPT_NOBODY, "about_reader": ABOUT_THE_READER, "urgent": list(URGENT), "sent_said": TOLD if known else TOLD_NOBODY,
            "kept_only": KEPT_ONLY, "may_not_be_kept": MAY_NOT_BE_KEPT}


def _ways_said() -> dict:
    from agentic_core.auth import child_ways
    return child_ways.said(can_be_read())


def home(acct: dict) -> dict:
    """What the child's own screen shows."""
    from agentic_core import holds
    from agentic_core.religious_domain import approval_pack as ap, moderation
    c = acct["child"]
    if record_unread(acct):                    # G193 - help, tell someone and G194's ways, and nothing else
        return {"display_name": c["display_name"], "age_band": c["age_band"], "band": holds.BAND, "hello": RECORD_SHUT_CHILD,
                "tools": [], "learning": [], "ways": _ways_said(),
                "tell_someone": {**tell_someone_said(), "saw_here": moderation.child_reads_first(acct)},
                "no_ranking": NO_RANKING, "privacy": PRIVACY, "theme": child_theme(acct)}
    return {"display_name": c["display_name"], "age_band": c["age_band"], "band": holds.BAND,
            "hello": f"Hello, {c['display_name']}! What would you like to do?",
            "tools": [{"id": t["id"], "path": TOOL_PAGES[t["id"]][0], "name": TOOL_PAGES[t["id"]][1]}
                      for t in ap.CHILDREN_TOOLS if t["id"] in TOOL_PAGES],
            "learning": [_feature_now(acct, f) for f in FEATURES],
            "ways": _ways_said(),                       # G194 - the two things a child may say about the platform itself
            "tell_someone": {**tell_someone_said(), "saw_here": moderation.child_reads_first(acct)},
            "no_ranking": NO_RANKING, "privacy": PRIVACY,
            "theme": child_theme(acct)}        # G47 (W1920) - the theme the guardian chose; the child cannot change it


def _feature(fid: str) -> dict:
    return next(f for f in FEATURES if f["id"] == fid)


def ask(acct: dict, question: str) -> dict:
    """AI Ask-a-Scholar in child mode. Nothing the child typed is kept."""
    f = _feature(FEATURE_IDS[1])
    now = _feature_now(acct, f)
    if not now["on"]:
        return {"answered": False, "said": SWITCHED_OFF_CHILD}
    if _PERSONAL.search(question or ""):
        return {"answered": False, "said": PERSONAL}
    if now["coming"]:
        return {"answered": False, "said": COMING_CHILD, "label": f["child_label"]}
    return _seam(f["id"])(acct, question)               # G54 (W1955) - the child's form, asked after the switch


def recording(acct: dict, body: bytes, verse=None):
    """Recitation scoring in child mode: scored on this platform's own machine. Nothing is kept unless the guardian
    switched keeping on; while scoring is coming nothing is scored and nothing is kept either. W1953: the seam is the
    child's form (recitation_scoring.child_score), a coroutine the route awaits; it keeps nothing in this version."""
    size = len(body)
    f = _feature(FEATURE_IDS[0])
    now = _feature_now(acct, f)
    keep = record_of(acct)["keep_recordings"]["on"]
    if not now["on"]:
        return {"scored": False, "kept": False, "said": SWITCHED_OFF_CHILD}
    if now["coming"]:
        return {"scored": False, "kept": False, "said": COMING_CHILD, "label": f["child_label"],
                "basis": (f"{size} bytes were read and thrown away: scoring is coming (W1951-W1953), so nothing was "
                          f"scored and nothing was kept; keeping is {'on' if keep else 'off'} for this child")}
    out = _seam(f["id"])(acct, body, verse)             # W1953 - the child's form, asked after the switch
    if not keep:
        return out                                      # keeping off: nothing of the recording is kept
    return _then_keep(acct, body, out)                  # G77 (FU-2937) - keeping on: a scored recording is kept


def tell(acct: dict, text: str, page: str) -> dict:
    """A child's "tell someone" message, to the safeguarding lead's queue (kept whole up to TELL_MOST)."""
    text = (text or "").strip()
    if not text:
        raise NotChildMode("Write a few words first, then press send.")
    line = {"at": _now(), "child": acct["username"], "display_name": acct["child"]["display_name"],
            "page": (page or "")[:PAGE_MOST], "text": text[:TELL_MOST], "to": "the safeguarding lead",
            "lead_named": can_be_read(), "id": f"sg-{_secrets.token_hex(8)}"}
    _append(line)
    now = tell_someone_said()                           # asked again once it is kept: what stood before may not stand now
    return {"sent": True, "said": now["sent_said"], "tell_someone": now,
            "lead_named": now["lead_named"], "lead_said": now["lead_said"], "urgent": now["urgent"]}


#  review 1 of G194 - WHAT A CHILD WRITES IN THE OTHER BOXES OF CHILD MODE MAY BE A CONCERN OF HARM (auth/child_ways.py). No
#  machine reads it to decide: each one is put before the lead here, the concern's way, the moment it is kept. The words stay
#  where they are kept (so that taking them out there takes them out), and who wrote it is not known here either.
WROTE = ("A child wrote to us in child mode. Read it now, for danger first. Its number is {number}. You can find it {where}. Which "
         "child wrote it was not kept.")
WHERE_COMPLAINT = "in the Feedback inbox, under the complaints about data"
WHERE_HARD = "with the accessibility reports"


def a_child_wrote(number: str, where: str) -> None:
    _append({"at": _now(), "child": "not kept", "display_name": "A child; which one was not kept", "page": "",
             "text": WROTE.format(number=number, where=where), "to": "the safeguarding lead", "lead_named": can_be_read(),
             "id": f"sg-{_secrets.token_hex(8)}"})


def _append(line: dict) -> None:
    """One line added to the queue, whole. Nothing in the queue is ever changed or taken out."""
    from agentic_core.config import store_lock
    p = queue_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        _add(p, line)


def _add(p: pathlib.Path, line: dict) -> None:          # under the queue's lock
    whole, size = True, p.stat().st_size if p.exists() else 0
    if size:
        with open(p, "rb") as fh:                       # a line cut short before (a full disk) never takes this one with it
            fh.seek(-1, 2)
            whole = fh.read(1) == b"\n"
    try:
        with open(p, "a", encoding="utf-8", errors="replace") as fh:
            fh.write(("" if whole else "\n") + json.dumps(line, ensure_ascii=False) + "\n")
            fh.flush()
            _os.fsync(fh.fileno())                      # on the disk before a word is shown (security review of G162)
    except OSError:                                     # G162 - half a line left by a full disk would close the whole queue
        with open(p, "r+b") as fh:
            fh.truncate(size)
        raise


#  G155 (FU-3444) - who the one waiting list tells that a concern waits. The queue's route asks for an administrator
#  (require_admin); the list asks more: the lead is the Owner (SAFEGUARDING_LEAD), so of the administrators only the
#  Owner's own account (core.is_owners_own_name: the configured owner's name, or the Owner's dated record by account id)
def is_the_lead(user) -> bool:
    """Whether this caller is the safeguarding lead's own account: an administrator's account that is the Owner's own.
    With sign-in off there is one person, the Owner."""
    from agentic_core.auth import core
    if not core.auth_enabled():
        from agentic_core import preview
        return not preview.is_preview_person(user)      # review 1 - never as one of the preview's made-up people
    return (isinstance(user, dict) and user.get("role") == "admin" and bool(user.get("user_id"))
            and SAFEGUARDING_LEAD == "the Owner" and core.is_owners_own_name(user.get("username"), user["user_id"]))


def lead_known() -> bool:
    """Whether any account that stands on this platform is the lead's, by the same rule. A users store that cannot be
    read answers no: the caller then says the lead is not known, never that nothing waits."""
    from agentic_core.auth import core
    try:
        return any(is_the_lead(a) and not core.access_revoked(a) and not core.is_suspended(a)
                   for a in core._load_users_strict().values() if isinstance(a, dict))
    except Exception:                                   # noqa: BLE001 - not known
        return False


#  G155 review 1 (FU-3471) - A CONCERN MARKED DEALT WITH. The lead's act is one more line of the queue, beside the concern
#  and never in place of it: which concern, what was done in the lead's own words, when, and by which account. It can be
#  opened again, with a reason, by another line. A concern is waiting while its last act is not "dealt with". Nothing here
#  deletes: the queue is only ever added to.
#  G162 (FU-3475) - AN OPENING IS RECORDED. A concern's words are shown one concern at a time, by open_concern(), which adds
#  a line saying which concern, when and by which account BEFORE it hands the words on; one that cannot be recorded is not
#  shown. The list says when each was sent and what stands, and no word of any.
DEALT_WITH, REOPENED, OPENED = "dealt with", "opened again", "read"
NOTE_MOST = 2000
TYPED = DEALT_WITH                      # what the lead types, beside the note, so that the act is meant
LEAD_ONLY = ("Only the safeguarding lead, signed in as themselves, can do this: never a key, a job, an AI or another "
             "account. Nothing was changed.")
QUEUE_LEAD_ONLY = ("The safeguarding queue is read by the safeguarding lead, signed in as themselves: never by a key, a "
                   "job, an AI or another account.")
NO_CONCERN = "No concern in the queue has that id, so nothing was changed."
NOTE_WANTED = "Write what was done, in a sentence or more. It is kept with the concern. Nothing was changed."
WHY_WANTED = "Write why it is opened again. It is kept with the concern. Nothing was changed."
NOTE_LONG = f"The note is longer than {NOTE_MOST} characters, so it was not kept. Shorten it. Nothing was changed."
TYPE_IT = f'Type the words "{TYPED}" to say you mean it. Nothing was changed.'
NOT_RECORDED = ("This opening could not be written down, so the concern was not shown: every opening is recorded. If it says "
                "so again, whoever runs the machine makes room on its disk, or opens the file safeguarding_queue.jsonl beside "
                "the accounts' store: every message sent is in it.")
QUEUE_BROKEN = ("The safeguarding queue could not be read, so a concern may be waiting that is not shown here. Nothing was "
                "changed. Whoever runs the machine opens its file, safeguarding_queue.jsonl beside the accounts' store: every "
                "message sent is in it.")
#  what the Safeguarding page says of the platform itself, and of its order
CANNOT = ("This platform does not call or message anyone for you: not the police, not a council, not a parent. It does not "
          "read a concern to decide how serious it is, and it reminds you only on its own pages. A person has to act.")
ORDER = ("A concern nobody has read yet comes first, then the one that has waited longest. No machine reads the words to "
         "decide which is more urgent, so read each one.")
NAME_A_LEAD = (
    "No safeguarding lead is known on this platform, so nobody can mark a concern dealt with.",
    "The lead is the Owner. The platform has to be told which account is the Owner's own.",
    "The person who runs the machine does this there, not on this page. Either they set WORKSTATION_OWNER_ID to the user "
    "name of the Owner's administrator account and start the platform again, or the Owner runs: "
    + NAME_THE_OWNERS_ACCOUNT,
    "The account must be an administrator's and must be able to sign in. Then sign in as that account and open the "
    "Safeguarding page.",
    "Until then nobody can read a concern here, an administrator included. If you think a child may be in danger, do not wait "
    "for this: use the help above.")
LEAD_MISSING = ("No safeguarding lead is known, so nobody can read a child's concern here or mark it dealt with. The Safeguarding "
                "page says how to name one.")
#  security review of G162 - told on every page: that one waits, and nothing of it
WAITS = "A safeguarding concern is waiting."
MAY_WAIT = "The safeguarding queue could not be read whole, so a concern may be waiting that is not shown."
NONE_WAITS = "No concern is waiting now."


def unread_said(n: int) -> str:
    """What is said of the lines that cannot be read: first, and never passed over (FU-3478)."""
    return (("One concern could not be read." if n == 1 else f"{n} concerns could not be read.") + " What it says, or what was "
            "done about it, is not shown here. Whoever runs the machine opens the file safeguarding_queue.jsonl beside the "
            "accounts' store: every message sent is in it. The other concerns are shown as usual.")


class NotTheLead(NotChildMode):
    pass


class NoConcern(NotChildMode):
    pass


class NotNow(NotChildMode):
    pass


class NoteWanted(NotChildMode):
    pass


class NotRecorded(NotChildMode):
    pass


def _a_person(user) -> bool:
    from agentic_core.auth import owner_ids
    from agentic_core.org.meetings import is_ai
    return owner_ids.person_refusal(user) is None and not is_ai(user)


def may_read_queue(user) -> bool:
    """The lead alone, at their own session (security review of G162, FU-3479). While no account is known as the lead's
    nobody reads a concern: an administrator is told that one waits and how to name the lead (may_be_told). The Owner may
    loosen this; until the Owner says so, nothing else does."""
    return _a_person(user) and is_the_lead(user)


def may_be_told(user) -> bool:
    """An administrator at their own session while no lead is known: told that a concern waits, never a word of one."""
    from agentic_core.auth import core
    return (core.auth_enabled() and isinstance(user, dict) and user.get("role") == "admin" and _a_person(user)
            and not is_the_lead(user) and not lead_known())


def waits_said() -> str:
    """That a concern waits, or may, and for how long the one sent first has, in words that say nothing else; "" when none does."""
    try:
        rows, unread = read_queue()
    except OSError:
        return MAY_WAIT
    sent = [c.get("at") for c in rows if c["waiting"]]
    if sent:
        return f"{WAITS} {waited_said(sent)}"
    return MAY_WAIT if unread else ""


def waited_said(sent: list) -> str:
    """FU-3477 - how long, from the times the concerns were sent: the longest. A time that cannot be read is never a short one."""
    from agentic_core.api import _waiting_people as _wp
    times = [_wp._when(s) for s in sent]
    if None in times:
        return "How long it has waited is not known."
    return f"It has been {_wp.waited(min(times).isoformat())}."


def _line(raw: str):
    """One line of the queue as a record; None when it is not one."""
    try:
        row = json.loads(raw)
    except (ValueError, RecursionError):
        return None
    if not isinstance(row, dict):
        return None
    if "act" in row:
        good = row["act"] in (DEALT_WITH, REOPENED, OPENED) and all(isinstance(row.get(k), str) for k in ("of", "at", "by")) \
            and isinstance(row.get("note", ""), str)
    else:
        good = isinstance(row.get("text"), str) and all(
            row.get(k) is None or isinstance(row[k], str) for k in ("at", "id", "child", "display_name", "page"))
    return row if good else None


def _concerns(data: bytes) -> tuple:
    """(the queue's concerns in the order sent, each with its id, the lead's acts on it and whether it waits; how many could
    not be read). A line that is not a record never hides another and is never passed over: it is counted, and said
    (FU-3478). An act on a concern that is not there counts that concern once."""
    out, by, seen, lost, acts, missing = [], {}, {}, 0, 0, set()
    #  split at the line's end alone: a child's words may hold another of the characters splitlines breaks at (U+2028)
    for line in (x for x in data.split(b"\n") if x.strip()):
        try:
            raw = line.decode("utf-8")
            row = _line(raw)
        except UnicodeDecodeError:
            row = None
        if row is None:
            if b'"act"' not in line:
                lost += 1
                continue
            acts += 1                                   # which act is not known, so the concern it names waits
            of = re.search(rb'"of": ?"([^"]{1,80})"', line)
            c = by.get(of.group(1).decode("utf-8", "replace")) if of else None
            if c:
                c["waiting"] = True
            continue
        if "act" in row:
            if row["of"] not in by:
                missing.add(row["of"])
                continue
            c = by[row["of"]]
            if row["act"] == OPENED:
                c["openings"].append({k: row.get(k) for k in ("at", "by")})
                continue
            c["acts"].append({k: row.get(k) for k in ("act", "at", "by", "note")})
            c["waiting"] = row["act"] != DEALT_WITH
            continue
        cid = row.get("id")
        if not cid or cid in by:                        # sent before ids were kept: its own words name it, never shown
            d = _hashlib.sha256(raw.strip().encode("utf-8")).hexdigest()[:16]
            seen[d] = seen.get(d, 0) + 1
            cid = f"sg-{d}-{seen[d]}"
        #  its place among the concerns sent, one that cannot be read included, so that a number stays its own
        by[cid] = {**row, "id": cid, "number": len(out) + lost + 1, "acts": [], "openings": [], "waiting": True}
        out.append(by[cid])
    return out, max(lost, len(missing)) + acts


def read_queue() -> tuple:
    """(the concerns that can be read, how many cannot)."""
    p = queue_path()
    return _concerns(p.read_bytes()) if p.exists() else ([], 0)


def queue() -> list:
    return read_queue()[0]


def _me(user) -> str:
    from agentic_core.auth import core
    return user["user_id"] if core.auth_enabled() else SAFEGUARDING_LEAD


def _head(c: dict, me: str, words: bool = False) -> dict:
    """A concern as it is handed on, its place in the queue its only name. Its words, who sent it and the
    lead's notes only when it is being opened. Who acted or read is "you" or an account id, never a name."""
    def who(by) -> str:
        return "you" if by == me else f"another account ({by})"
    read = c["openings"]
    out = {"id": c["id"], "number": c["number"], "at": c.get("at"), "waiting": c["waiting"], "read": len(read),
           "last_read": read[-1]["at"] if read else None,
           "acts": [{"act": a["act"], "at": a["at"], "by": who(a["by"]), **({"note": a["note"]} if words else {})}
                    for a in c["acts"]]}
    if words:
        out.update(text=c.get("text"), child=c.get("display_name"), child_account=c.get("child"), page=c.get("page"),
                   openings=[{"at": o["at"], "by": who(o["by"])} for o in read])
    return out


def listed(user) -> tuple:
    """The queue without a word of any concern: what waits first (what nobody has read, then the oldest), then what was
    dealt with, the latest first; and how many could not be read."""
    me = _me(user)
    got, unread = read_queue()
    rows = [_head(c, me) for c in got]
    done = [r for r in rows if not r["waiting"]]
    return (sorted((r for r in rows if r["waiting"]), key=lambda r: (r["read"] > 0, str(r["at"] or ""), r["number"]))
            + sorted(done, key=lambda r: str(r["acts"][-1]["at"] or ""), reverse=True)), unread


def open_concern(user, concern_id: str) -> dict:
    """One concern with its words, to whoever may read the queue, once this opening is on the record."""
    from agentic_core.config import store_lock
    if not may_read_queue(user):
        raise NotTheLead(QUEUE_LEAD_ONLY)
    if not queue_path().exists():
        raise NoConcern(NO_CONCERN)
    with store_lock(queue_path()):
        c = next((x for x in queue() if x["id"] == concern_id), None)
        if c is None:
            raise NoConcern(NO_CONCERN)
        line = {"act": OPENED, "of": concern_id, "at": _now(), "by": _me(user)}
        try:
            _add(queue_path(), line)
        except OSError:
            raise NotRecorded(NOT_RECORDED) from None
        c["openings"].append({"at": line["at"], "by": line["by"]})
        return _head(c, _me(user), words=True)


def help_for_a_child() -> list:
    """Where to turn for a child in danger, by place: from the lines the platform already holds and dates (agentic_core/
    api/care.py, which reads its register of sources). A place it holds nothing for is said."""
    from agentic_core.api import care
    return [{"place": "Anywhere in the United Kingdom", "said": care.RISK_URGENT},
            {"place": "England", "said": care.childrens_route()[:1].upper() + care.childrens_route()[1:] + "."},
            {"place": "Northern Ireland", "said": care.NI_CHILD_AT_RISK},
            {"place": "Wales and Scotland", "said": ("This platform holds no page for a child at risk there. Ask the local "
                                                     "council for the area, or call 999 if anyone is in immediate danger.")},
            {"place": "Outside the United Kingdom", "said": ("This platform holds no help for other countries. Use that "
                                                             "country's own emergency number and child-protection service.")}]


def said_to_an_admin(user):
    """For an administrator at their own session, on every page: that they are the lead, and that a concern waits when one
    does (FU-3477); or that no lead is known, and whether one waits. No word of any. None for anyone else, another
    administrator included while a lead is known."""
    from agentic_core.auth import core
    if not core.auth_enabled() or not isinstance(user, dict) or user.get("role") != "admin" or not _a_person(user):
        return None
    if is_the_lead(user):
        said = f"{waits_said()} {closed_said()}".strip()
        return {"lead": True, **({"said": said} if said else {})}
    return {"lead": False, "said": " ".join(s for s in (waits_said(), closed_said(), LEAD_MISSING) if s)} \
        if may_be_told(user) else None


def mark(user, concern_id: str, act: str, note: str, typed: str = "") -> dict:
    """The lead's act on one concern: dealt with (what was done, and the act typed out), or opened again (why). The
    answer says what stands now and carries no word of the concern: only an opening shows those."""
    from agentic_core.config import store_lock
    if not (_a_person(user) and is_the_lead(user)):
        raise NotTheLead(LEAD_ONLY)
    note = (note or "").strip()
    if not any(c.isalnum() for c in note):
        raise NoteWanted(NOTE_WANTED if act == DEALT_WITH else WHY_WANTED)
    if len(note) > NOTE_MOST:
        raise NoteWanted(NOTE_LONG)
    if act == DEALT_WITH and " ".join(str(typed or "").split()).casefold() != TYPED:
        raise NoteWanted(TYPE_IT)
    if not queue_path().exists():
        raise NoConcern(NO_CONCERN)
    with store_lock(queue_path()):
        c = next((x for x in queue() if x["id"] == concern_id), None)
        if c is None:
            raise NoConcern(NO_CONCERN)
        if c["waiting"] is (act == REOPENED):
            raise NotNow("This concern is " + ("still waiting" if c["waiting"] else "marked dealt with already")
                         + ", so nothing was changed.")
        _add(queue_path(), {"act": act, "of": concern_id, "at": _now(), "by": _me(user), "note": note})
        return next(_head(x, _me(user)) for x in queue() if x["id"] == concern_id)


def guardian_page(user) -> dict:
    kids = children_of(user)
    return {"children": [{**record_of(a), "notice": signup_notice(a)} for a in kids],
            "headings": headings(), "no_ranking": NO_RANKING, "privacy": PRIVACY, "from_a_child": FROM_A_CHILD}


def headings() -> list:
    p = pathlib.Path(__file__).resolve().parents[2] / "docs" / "CHILDRENS_CODE_HEADINGS.json"
    return json.loads(p.read_text(encoding="utf-8"))["headings"]


#  ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  G47 (merged round "The guardian and the child"): W1920 (P6.10 clause 2) and FU-2838 (P6.19 clause 1), held under
#  H17 (the guardian link and parental insights) and H24 (child accounts), made-up children only.
#
#  THE CHILD'S SIGN-IN (FU-2838). A child never signs in with a password of its own: the Owner's command makes a child
#  with none (review_accounts.make), the password route refuses every child account (core.login: CHILD_SIGNS_IN_SAID)
#  and so does an issued key. A child signs in only (a) through its guardian's device session: the guardian, signed in
#  on this device with its own session (never a key), hands the device to the child (POST
#  /api/v1/child-mode/guardian/{child}/hand-over), or (b) with a one-time code its guardian issued (POST
#  /api/v1/child-mode/guardian/{child}/code), which the child types at the one route for it (POST
#  /api/v1/auth/child-code, core.child_code_sign_in). A code is single-use (taken from the store at its first use,
#  whatever then follows), short-lived (CODE_MINUTES), bound to that child's account id, kept only as its digest,
#  issued only by that child's own guardian, and rate-limited (CODES_PER_HOUR issued per guardian; core counts failed
#  uses per address). Each sign-in is a SITTING (the sign-in chain's id, its start and its last request): a child's
#  token whose chain is not a sitting started here is refused at every request, so no other way in works.
#
#  THE GUARDIAN'S VIEW (W1920). For its own children only (children_of: the guardian's account by name and id), and
#  never as a score, a rank or a comparison: the child's facts (the portions practised, as the guardian notes them
#  with the child, and the time spent, each sitting's minutes by day), the session limits (minutes a sitting and,
#  if set, minutes a day: past either, the child's requests are refused with TIME_UP until the guardian hands over
#  again or issues a new code, and on a new day), the theme of child mode (light by default, or dark; the child cannot
#  change it), and an in-app digest of the last DIGEST_DAYS days in sentences of facts. Nothing is emailed or pushed.
#  Withdrawal erases the facts and any code with the rest (withdraw), and an erasure of the child's or the guardian's
#  account takes them out (erase_hook, a row of erase_person.HOOKS).
#  ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
import hashlib as _hashlib
import secrets as _secrets
import time as _time

FACTS_NAME = "child_facts.json"
CODES_NAME = "child_codes.json"
GUARDIAN_HOLD = "H17"
CODE_MINUTES = 10                       # a code lasts this long
CODES_PER_HOUR = 5                      # codes one guardian may issue in an hour
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"     # no 0/O, 1/I/L: a child reads it out without mistakes
CODE_LENGTH = 10
SITTING_MINUTES = (10, 15, 20, 30, 45, 60)
SITTING_DEFAULT = 30
DAILY_MINUTES = (None, 30, 45, 60, 90, 120)
THEMES = ("light", "dark")
THEME_DEFAULT = "light"
DIGEST_DAYS = 7
PORTIONS_KEPT = 500                     # the guardian's notes of portions kept for a child, the newest
SITTINGS_KEPT = 200
CHILD_SIGNS_IN_SAID = ("A child signs in only through its guardian's device session or a one-time code its guardian "
                       "issues, never with a password or a key of its own.")
NOT_A_SITTING = ("This sign-in did not start through the guardian's device session or the guardian's one-time code, so "
                 "it is refused. Ask your grown-up to sign you in.")
TIME_UP = "Your time for now is up. Your grown-up can sign you in again later."
DAY_UP = "Your time for today is up. You can come back tomorrow with your grown-up."
CODE_REFUSED = "That code does not work. Ask your grown-up for a new one."
CODE_SAID = ("A one-time code for {name}: it works once, for this child only, for {minutes} minutes. The child types it "
             "at Sign in with a code from your grown-up. No one else can use it after that.")
HAND_OVER_SAID = ("This device is now signed in as {name}, the child, for one sitting of at most {minutes} minutes. "
                  "Your own sign-in on this device has ended here: sign in again when you take the device back.")
DEVICE_SESSION_ONLY = ("A hand-over is made from the guardian's own sign-in on this device, never with a key, so nothing "
                       "was handed over.")
CODE_SESSION_ONLY = ("A one-time code is issued from the guardian's own sign-in, never with a key, so nothing was "
                     "issued.")
TOO_MANY_CODES = ("You have issued {n} codes in the last hour, the most allowed: wait a little and try again. Nothing "
                  "was issued.")
NOT_A_SCORE = ("These are facts of what happened, not a score, a grade or a judgement of your child, and they are "
               "compared with nobody.")
NOTHING_SENT = "Shown here only, in the app: nothing is emailed, pushed or sent anywhere."
NOT_HELD_OPEN = "The guardian's view is held from the public (H17): it opens only for the Owner's review accounts."


def facts_path() -> pathlib.Path:
    return _dir() / FACTS_NAME


def codes_path() -> pathlib.Path:
    return _dir() / CODES_NAME


def _read_store(p: pathlib.Path) -> dict:
    """A store beside the users store read whole; one that cannot be read raises (its readers fail closed)."""
    if not p.exists():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(d, dict):
        raise ValueError(f"{p.name} is not a JSON object")
    return d


def _write_store(p: pathlib.Path, d: dict) -> None:
    from agentic_core.config import atomic_write_json
    p.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(p, d)


def _mutate(p: pathlib.Path, how):
    from agentic_core.config import store_lock
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        d = _read_store(p)
        out = how(d)
        _write_store(p, d)
    return out


def _digest(code: str) -> str:
    return _hashlib.sha256(("g47-child-code:" + code).encode("utf-8")).hexdigest()


def _day(iso: str) -> str:
    return str(iso or "")[:10]


def _secs(iso: str) -> float:
    return _dt.datetime.fromisoformat(str(iso).replace("Z", "+00:00")).timestamp()


def _guardian_open(user) -> None:
    """H17, asked for the guardian before anything of a child is shown or changed: for a review account the row opens
    (is_open); for the public only once the children's gate is open (H01's conditions: sign-in, the approved pack,
    the Owner's children-release record) AND the Owner's current release manifest names H17 itself (W2808 review 2:
    each children's hold named on its own), which nothing in this tree records."""
    from agentic_core import holds
    if holds.is_open("H17", user):
        return
    from agentic_core.religious_domain import approval_pack as ap
    g = ap.children_tools_open(user if isinstance(user, dict) else None)
    if g.get("open") and not g.get("review_account") and holds.manifest_allows("H17"):
        return
    raise NotChildMode(NOT_HELD_OPEN)


def _own_child(user, child_name: str) -> dict:
    """The guardian's own child (by name, under the guardian's account name AND id), with H17 open for the guardian
    and the child's consent standing; anything else is refused with one sentence, whoever's child it is."""
    _guardian_open(user)
    acct = _guardians_child(user, child_name)
    if withdrawn(acct["user_id"]):
        raise NotChildMode("Consent for this child was withdrawn; nothing can be done for it.")
    _record_read_or_refused(acct)
    return acct


def _facts_of(d: dict, child_id: str) -> dict:
    f = d.get(child_id)
    return f if isinstance(f, dict) else {}


def limits_of(child_id: str, d: dict | None = None) -> dict:
    f = _facts_of(_read_store(facts_path()) if d is None else d, child_id)
    lim = f.get("limits") if isinstance(f.get("limits"), dict) else {}
    s = lim.get("sitting_minutes")
    day = lim.get("daily_minutes")
    return {"sitting_minutes": s if s in SITTING_MINUTES else SITTING_DEFAULT,
            "daily_minutes": day if day in DAILY_MINUTES else None, "changed_at": lim.get("at")}


def theme_of(child_id: str, d: dict | None = None) -> str:
    f = _facts_of(_read_store(facts_path()) if d is None else d, child_id)
    t = (f.get("theme") or {}).get("theme") if isinstance(f.get("theme"), dict) else None
    return t if t in THEMES else THEME_DEFAULT


#  ── THE CHILD'S SIGN-IN: the code, the hand-over and the sitting ─────────────────────────────────────────────────
def issue_code(user, child_name: str) -> dict:
    """The guardian issues a one-time code for its own child: single-use, CODE_MINUTES long, bound to the child's
    account id, kept as its digest only, at most CODES_PER_HOUR an hour for one guardian."""
    from agentic_core.auth import owner_ids
    acct = _own_child(user, child_name)
    if owner_ids.request_via_key():
        #  review 1: a code is a sign-in as the child, as a hand-over is; a key refused at the hand-over minted a code
        #  and signed in as the child with it (driven), so a code too is issued only from the guardian's own session
        raise NotChildMode(CODE_SESSION_ONLY)
    code = "".join(_secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
    now = _time.time()
    gid = user.get("user_id")

    def run(d):
        codes = d.setdefault("codes", {})
        for k in [k for k, v in codes.items() if not isinstance(v, dict) or v.get("exp", 0) <= now]:
            codes.pop(k)                                 # a code past its time is gone: it was never used
        issued = d.setdefault("issued", {})
        mine = [t for t in issued.get(gid, []) if isinstance(t, (int, float)) and now - t < 3600]
        if len(mine) >= CODES_PER_HOUR:
            raise NotChildMode(TOO_MANY_CODES.format(n=len(mine)))
        for k in [k for k, v in codes.items() if v.get("child_id") == acct["user_id"]]:
            codes.pop(k)                                 # one live code for a child: a new one retires the last
        codes[_digest(code)] = {"child_id": acct["user_id"], "child": acct["username"], "guardian_id": gid,
                                "issued_at": _now(), "exp": now + CODE_MINUTES * 60}
        issued[gid] = mine + [now]
    _mutate(codes_path(), run)
    return {"child": acct["username"], "code": code, "minutes": CODE_MINUTES,
            "expires_at": _dt.datetime.fromtimestamp(now + CODE_MINUTES * 60, _dt.timezone.utc).replace(
                microsecond=0).isoformat().replace("+00:00", "Z"),
            "said": CODE_SAID.format(name=acct["child"]["display_name"], minutes=CODE_MINUTES)}


def take_code(code: str) -> dict:
    """The child's code, taken from the store at its first use (single-use whatever follows): the child's account,
    checked again as at every request (its guardian, its consent, its hold), or NotChildMode with CODE_REFUSED."""
    code = "".join(str(code or "").split()).upper()
    if len(code) != CODE_LENGTH or any(c not in CODE_ALPHABET for c in code):
        raise NotChildMode(CODE_REFUSED)
    key, now = _digest(code), _time.time()

    def run(d):
        return (d.get("codes") or {}).pop(key, None)
    rec = _mutate(codes_path(), run) if codes_path().exists() else None
    if not isinstance(rec, dict) or rec.get("exp", 0) <= now:
        raise NotChildMode(CODE_REFUSED)
    acct = _account(rec.get("child"))
    if not acct or acct.get("user_id") != rec.get("child_id") or acct.get("review_mode") != "child":
        raise NotChildMode(CODE_REFUSED)
    if (acct.get("child") or {}).get("guardian_id") != rec.get("guardian_id"):
        raise NotChildMode(CODE_REFUSED)               # the guardian who issued it is no longer this child's
    child_of_account(acct)
    return acct


def child_of_account(acct: dict) -> dict:
    """The checks child_of makes of a signed-in child, made of a child's account before it is signed in."""
    from agentic_core import holds
    from agentic_core.auth import core
    why = core.guardian_refusal(acct)
    if why:
        raise NotChildMode(why)
    if OwnerCommandAttests().refuses(acct, _account(acct["child"].get("guardian"))):
        raise NotChildMode("This child account has no verified guardian's consent, so it cannot be signed in.")
    if not holds.is_open("H24", acct):
        raise NotChildMode("Child accounts are held from the public (H24).")
    _record_read_or_refused(acct)
    return acct


def hand_over(user, child_name: str) -> dict:
    """The guardian's device session hands the device to its own child: refused for a key (a person's session only)."""
    from agentic_core.auth import owner_ids
    acct = _own_child(user, child_name)
    if owner_ids.request_via_key():
        raise NotChildMode(DEVICE_SESSION_ONLY)
    return child_of_account(acct)


def start_sitting(acct: dict, chain: str, via: str) -> None:
    """A child's sign-in begins a sitting (core.child_pair calls this once its chain is written)."""
    now = _now()

    def run(d):
        f = d.setdefault(acct["user_id"], {})
        s = f.setdefault("sittings", {})
        s[chain] = {"start": now, "last": now, "via": via, "day": _day(now)}
        while len(s) > SITTINGS_KEPT:
            s.pop(min(s, key=lambda k: s[k].get("start", "")))
    _mutate(facts_path(), run)


def _minutes(s: dict) -> int:
    try:
        return max(0, int((_secs(s["last"]) - _secs(s["start"])) // 60))
    except (KeyError, TypeError, ValueError):
        return 0


def sitting_refusal(user, chain, path: str = "") -> str | None:
    """Asked of every request a child's token makes (core.get_current_user): NOT_A_SITTING for a chain no guardian
    path started; TIME_UP past the sitting's minutes and DAY_UP past the day's (but /me and ending its sign-ins still
    answer, so the page can say so). A request within the limits notes the sitting's last moment. A store that cannot
    be read refuses (fail closed)."""
    from agentic_core.auth import core
    try:
        d = _read_store(facts_path())
    except (OSError, ValueError):
        return "The child's sittings could not be read, so nothing is shown."
    f = _facts_of(d, user.get("user_id"))
    s = (f.get("sittings") or {}).get(chain) if isinstance(chain, str) else None
    if not isinstance(s, dict):
        return NOT_A_SITTING
    lim = limits_of(user.get("user_id"), d)
    now_iso = _now()
    own = str(path) in {p for _m, p in core.CHILD_MODE_CALLS}     # /me and ending its sign-ins answer past the time
    if _secs(now_iso) - _secs(s["start"]) >= lim["sitting_minutes"] * 60:
        return None if own else TIME_UP
    today = _day(now_iso)
    spent = sum(_minutes(x) for k, x in (f.get("sittings") or {}).items() if isinstance(x, dict)
                and x.get("day") == today and k != chain) + int((_secs(now_iso) - _secs(s["start"])) // 60)
    if lim["daily_minutes"] is not None and spent >= lim["daily_minutes"]:
        return None if own else DAY_UP
    if s.get("last") != now_iso:
        def run(d2):
            s2 = ((d2.get(user.get("user_id")) or {}).get("sittings") or {}).get(chain)
            if isinstance(s2, dict):
                s2["last"] = now_iso
        try:
            _mutate(facts_path(), run)
        except Exception:                               # noqa: BLE001 - a moment not noted refuses nothing
            pass
    return None


#  ── THE GUARDIAN'S VIEW: facts, limits, theme and the digest ─────────────────────────────────────────────────────
class NotKeptWithoutOptIn(NotChildMode):
    """G47 review 1: a portion is religious data, kept only after the guardian's own opt-in (the route answers 409)."""


PORTIONS_WHAT = "the portions you note for this child"


def _portions_after_opt_in(user) -> None:
    """G47 review 1 (W1729's rule, religious_domain/consent.py): which portion a child practised, and on which day, is
    religious data. It is kept here under the guardian's account, so it waits for the guardian's own opt-in, as the
    children's challenge does (api/qep_children.py children_challenge_practised); a record that cannot be read whole
    is no opt-in. With sign-in off (the Owner's local preview) nothing about a person is kept, so nothing is asked."""
    from agentic_core.auth.core import auth_enabled
    if not auth_enabled():
        return
    from agentic_core.religious_domain import consent as _rc
    key = _rc.key_of(user) if isinstance(user, dict) else None
    ok, why = _rc.stands(key, user) if key else (False, "your account's record cannot be read")
    if not ok:
        raise NotKeptWithoutOptIn(_rc.refusal(PORTIONS_WHAT, why))


def note_portion(user, child_name: str, surah: int, from_ayah: int, to_ayah: int) -> dict:
    """The guardian notes a portion its child practised today (with the guardian): a fact, never a mark."""
    acct = _own_child(user, child_name)
    if not (isinstance(surah, int) and 1 <= surah <= 114 and isinstance(from_ayah, int) and isinstance(to_ayah, int)
            and 1 <= from_ayah <= to_ayah <= 286):
        raise NotChildMode("A portion is a surah (1 to 114) and its first and last verse, the last not before the first.")
    _portions_after_opt_in(user)
    at = _now()

    def run(d):
        f = d.setdefault(acct["user_id"], {})
        ps = f.setdefault("portions", [])
        ps.append({"surah": surah, "from_ayah": from_ayah, "to_ayah": to_ayah, "on": _day(at), "at": at})
        del ps[:-PORTIONS_KEPT]
    _mutate(facts_path(), run)
    return view(user, child_name)


def set_limits(user, child_name: str, sitting_minutes: int, daily_minutes) -> dict:
    acct = _own_child(user, child_name)
    if sitting_minutes not in SITTING_MINUTES or daily_minutes not in DAILY_MINUTES:
        raise NotChildMode(f"A sitting is one of {', '.join(map(str, SITTING_MINUTES))} minutes, and a day none or one "
                           f"of {', '.join(str(x) for x in DAILY_MINUTES if x)} minutes.")

    def run(d):
        d.setdefault(acct["user_id"], {})["limits"] = {"sitting_minutes": sitting_minutes,
                                                       "daily_minutes": daily_minutes, "at": _now()}
    _mutate(facts_path(), run)
    return view(user, child_name)


def set_theme(user, child_name: str, theme: str) -> dict:
    acct = _own_child(user, child_name)
    if theme not in THEMES:
        raise NotChildMode(f"Child mode's theme is one of {', '.join(THEMES)}.")

    def run(d):
        d.setdefault(acct["user_id"], {})["theme"] = {"theme": theme, "at": _now()}
    _mutate(facts_path(), run)
    return view(user, child_name)


def _days(f: dict, today: _dt.date) -> list:
    """Each of the last DIGEST_DAYS days: the minutes of the child's sittings and the portions noted, as facts."""
    out = []
    for i in range(DIGEST_DAYS - 1, -1, -1):
        day = (today - _dt.timedelta(days=i)).isoformat()
        sits = [x for x in (f.get("sittings") or {}).values() if isinstance(x, dict) and x.get("day") == day]
        ps = [p for p in (f.get("portions") or []) if isinstance(p, dict) and p.get("on") == day]
        kept = [r for r in (f.get("recordings") or []) if isinstance(r, dict) and r.get("on") == day]
        out.append({"day": day, "sittings": len(sits), "minutes": sum(_minutes(x) for x in sits),
                    "portions": [{"surah": p["surah"], "from_ayah": p["from_ayah"], "to_ayah": p["to_ayah"]}
                                 for p in ps],
                    #  G77 (FU-2877) - the child's own practice kept under the guardian's switch: which verse, a fact
                    "recorded": [{"verse": r.get("verse")} for r in kept]})
    return out


def _digest_lines(name: str, days: list) -> list:
    active = [d for d in days if d["sittings"]]
    minutes = sum(d["minutes"] for d in days)
    portions = [p for d in days for p in d["portions"]]
    lines = [f"In the {DIGEST_DAYS} days to {days[-1]['day']}, {name} signed in on {len(active)} day(s), "
             f"for {minutes} minute(s) in all."]
    if portions:
        lines.append(f"You noted {len(portions)} portion(s) practised: " + "; ".join(
            f"surah {p['surah']}, verses {p['from_ayah']} to {p['to_ayah']}" for p in portions) + ".")
    else:
        lines.append("You noted no portion practised in these days.")
    recorded = [r["verse"] for d in days for r in d.get("recorded") or []]
    if recorded:                                        # G77 (FU-2877) - facts of what was recorded, never a mark
        lines.append(f"{name} recorded {len(recorded)} reading(s) kept with your keeping switched on: verse(s) "
                     + ", ".join(recorded) + ".")
    return lines


def view(user, child_name: str) -> dict:
    """The guardian's view of its own child: the facts, the limits, the theme and the digest. No score."""
    acct = _own_child(user, child_name)
    d = _read_store(facts_path())
    f = _facts_of(d, acct["user_id"])
    days = _days(f, _dt.datetime.now(_dt.timezone.utc).date())
    return {"child": acct["username"], "display_name": acct["child"]["display_name"], "days": days,
            "limits": limits_of(acct["user_id"], d), "theme": theme_of(acct["user_id"], d),
            "choices": {"sitting_minutes": list(SITTING_MINUTES), "daily_minutes": list(DAILY_MINUTES),
                        "themes": list(THEMES)},
            "digest": _digest_lines(acct["child"]["display_name"], days),
            "not_a_score": NOT_A_SCORE, "sent": NOTHING_SENT, "band": GUARDIAN_HOLD}


KEPT_NEVER_IN_A_FILE = ("Recordings your child chose to keep are never in this file, without saying whether there are any: they "
                        "were promised to the child alone.")


def file_view(user, child_name: str) -> dict:
    """The guardian's view as a file the guardian takes away holds it (FU-3822, G186 step 3): the same facts, and of kept
    recordings only that they are never here, in the same words whether or not there are any."""
    v = view(user, child_name)
    days = [{k: x for k, x in d.items() if k != "recorded"} for d in v["days"]]
    return {**v, "days": days, "digest": _digest_lines(v["display_name"], days), "recordings": KEPT_NEVER_IN_A_FILE}


def digest(user) -> dict:
    """The in-app digest: one entry per child of this guardian's, the last DIGEST_DAYS days as facts. Never sent."""
    _guardian_open(user)
    out = []
    for acct in children_of(user):
        if withdrawn(acct["user_id"]):
            continue
        if record_unread(acct):                         # G193 - said for this child; the others are shown
            out.append({"child": acct["username"], "display_name": acct["child"]["display_name"],
                        "lines": [RECORD_SHUT.format(n=acct["child"]["display_name"])]})
            continue
        v = view(user, acct["username"])
        out.append({"child": v["child"], "display_name": v["display_name"], "lines": v["digest"]})
    return {"children": out, "not_a_score": NOT_A_SCORE, "sent": NOTHING_SENT}


def child_theme(acct: dict) -> str:
    try:
        return theme_of(acct["user_id"])
    except (OSError, ValueError):
        return THEME_DEFAULT


def erase_hook(name, acct) -> int:
    """The erasure hook table's row (agentic_core/auth/erase_person.py HOOKS): the person's child facts (as a child)
    and every code issued for them or by them (as a guardian) taken out."""
    uid = acct.get("user_id") if isinstance(acct, dict) else None
    if not isinstance(uid, str) or not uid:
        return 0
    n = 0
    if facts_path().exists():
        n += _mutate(facts_path(), lambda d: 1 if d.pop(uid, None) is not None else 0)
    n += erase_recordings(uid)                          # G77 (FU-2937) - the child's kept recordings, the folder whole
    if codes_path().exists():
        def run(d):
            codes = d.get("codes") or {}
            gone = [k for k, v in codes.items() if isinstance(v, dict) and uid in (v.get("child_id"),
                                                                                    v.get("guardian_id"))]
            for k in gone:
                codes.pop(k)
            (d.get("issued") or {}).pop(uid, None)
            return len(gone)
        n += _mutate(codes_path(), run)
    return n


#  ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  G77 (FU-2937, P6.16 clause 5; FU-2877, P6.10 clause 2) - KEEPING A CHILD'S RECORDINGS, ONLY WITH THE GUARDIAN'S
#  SWITCH ON. Privacy first: the switch is off by default and nothing is kept while it is off. With it on, a recording
#  the child's form scored is kept on this machine only, in the child's own record: the audio in the child's own folder
#  (child_recordings/ beside the users store, named by a digest of the child's account id, never the id), and in the
#  child's facts the verse, the day and the file's name; never its tips, never a mark. At most RECORDINGS_KEPT are kept;
#  past that a recording is not kept and the child is told so (nothing kept is replaced). Switching keeping off,
#  withdrawing consent, or erasing the child's account erases them all (erase_recordings, from set_keep, withdraw and
#  erase_hook). The guardian's view reads them (FU-2877): which verse was recorded on which day, beside the portions
#  the guardian noted, never as a score.
#  ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
RECORDINGS_DIR = "child_recordings"
RECORDINGS_KEPT = 10
KEPT_CHILD = "Your recording was kept on this platform's own computer, because your grown-up said yes. Only for you."
FULL_CHILD = ("Your recording was not kept: the most recordings are already kept. Your grown-up can switch keeping off "
              "and on again to start afresh.")
_NOT_KEPT_TAIL = "Your recording was not kept."


def recordings_root() -> pathlib.Path:
    return _dir() / RECORDINGS_DIR


def _recordings_of(child_id: str) -> pathlib.Path:
    return recordings_root() / ("c-" + _hashlib.sha256(("g77-child:" + child_id).encode("utf-8")).hexdigest()[:24])


async def _then_keep(acct: dict, body: bytes, out):
    """Awaits the child's form, then keeps the recording if it was scored (keeping is on: recording() asked)."""
    import inspect
    if inspect.isawaitable(out):
        out = await out
    if not isinstance(out, dict) or out.get("scored") is not True:
        return out
    uid = acct["user_id"]
    at = _now()
    folder = _recordings_of(uid)
    name = f"{at.replace(':', '').replace('-', '')}-{_secrets.token_hex(4)}.wav"

    def run(d):
        if (record_of(acct)["keep_recordings"]["on"] is not True) or withdrawn(uid) or not _still_signed_in(acct):
            return None                                 # switched off, withdrawn or erased meanwhile: nothing is kept
        rs = d.setdefault(uid, {}).setdefault("recordings", [])
        if len(rs) >= RECORDINGS_KEPT:
            return False
        _write_new(folder / name, bytes(body))
        rs.append({"verse": out.get("verse"), "on": _day(at), "at": at, "file": name, "bytes": len(body)})
        return True
    kept = _mutate(facts_path(), run)
    said = out.get("said") or ""
    if kept is True:
        return {**out, "kept": True, "kept_said": KEPT_CHILD,
                "said": said.replace(_NOT_KEPT_TAIL, KEPT_CHILD) if said else said}
    if kept is False:
        return {**out, "kept": False, "kept_said": FULL_CHILD}
    return out


def _still_signed_in(acct: dict) -> bool:
    """Review 1 of G77: the child's account read again, whole, as the recording is kept: still there under its own id,
    its access not revoked and its guardian's consent standing. The erasure ends the account's access BEFORE it erases
    (retention._end_access) while the consent store, a safeguarding record, keeps the guardian's switch, so a take
    scored while the account was erased is never kept after the erasure. A store not read whole keeps nothing."""
    from agentic_core.auth import core
    try:
        now = core._get_user_strict(acct.get("username"))
        return (isinstance(now, dict) and now.get("user_id") == acct.get("user_id") and not core.access_revoked(now)
                and core.guardian_refusal(now) is None)
    except Exception:                                   # noqa: BLE001 - an account not read keeps nothing
        return False


def _write_new(p: pathlib.Path, data: bytes) -> None:
    """A recording's file written whole (W1517): a temporary file in the same folder, flushed and fsynced, then put in
    place; a failure removes the temporary file."""
    import os
    import tempfile
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), prefix=f".{p.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, str(p))
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def erase_recordings(child_id) -> int:
    """Every recording kept for this child erased: the folder whole and the facts' list. Returns how many files."""
    import shutil
    if not isinstance(child_id, str) or not child_id:
        return 0
    from agentic_core.config import store_lock
    folder = _recordings_of(child_id)
    #  review 1 of G77: the audio goes FIRST, under the facts store's lock (the one a recording is kept under), so a
    #  facts store that cannot be read whole never leaves a child's recordings behind a switch that reads off
    facts_path().parent.mkdir(parents=True, exist_ok=True)
    with store_lock(facts_path()):
        n = len([x for x in folder.iterdir() if x.is_file()]) if folder.is_dir() else 0
        if folder.is_dir():
            shutil.rmtree(folder)
    if facts_path().exists():
        def run(d):
            f = d.get(child_id)
            if isinstance(f, dict):
                f.pop("recordings", None)
        _mutate(facts_path(), run)
    return n
