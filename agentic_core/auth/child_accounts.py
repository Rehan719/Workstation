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
words. Neither round has landed in this tree, so each says plainly that it is coming: nothing is scored and nothing is
answered here, and no stand-in result is ever shown. A feature round fills its seam (SEAMS) when it lands.

CHILD MODE: answers keep to age-appropriate learning topics; a question about the child's own case is refused with
"ask your teacher or your parent or guardian"; no ranking, streaks or nudges; a recording is scored on this platform's
own machine (never sent out) and not kept unless the guardian switched keeping on; high privacy by default. Contact: a
child account reaches only its own screens (core.child_may_call), so no adult it does not know can reach it; no
messaging is built for a child. "Tell someone" is on every child page and goes to the safeguarding lead's queue, which the
administrator's account reads; the lead is the Owner (the Owner's ruling of 2026-12-12, W3402), and the page shows the
urgent routes.
"""
from __future__ import annotations

import datetime as _dt
import json
import pathlib
import re
from typing import Protocol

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
           "and erased if consent is withdrawn.")

#  ── "TELL SOMEONE" AND THE SAFEGUARDING LEAD ─────────────────────────────────────────────────────────────────────
#  W3402 (FU-2076) - the Owner's ruling of 2026-12-12 ("go with your recommendations"; E3 of 11 Dec): the Owner is the
#  named safeguarding lead, for the review and preview stage (made-up children only). Named by role, never by a personal
#  name. The queue stays the administrator's to read (GET /api/v1/child-mode/safeguarding), the Owner's own account, so a
#  child's "tell someone" message still reaches the Owner. The lead's training is after build complete (FU-2076, open).
SAFEGUARDING_LEAD = "the Owner"
TELL_SOMEONE = ("If something online or offline has upset you or made you feel unsafe, you can tell someone here. "
                "A grown-up whose job is keeping children safe will read it.")
NO_LEAD_YET = ("No safeguarding lead is named yet, so a message here is kept for the platform's Owner to read and pass "
               "on. If you need help now, use one of the ways below.")
URGENT = ("If you are in danger right now, tell a grown-up near you, or call 999.",
          "Childline is free and there for children any time, by phone or online.",
          "You can always talk to your teacher or your parent or guardian.")
TOLD = ("Thank you for telling us. Your message has been kept safely for the grown-up who keeps children safe here. "
        "You did the right thing.")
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


def withdrawn(child_id) -> bool:
    """Whether the guardian withdrew this child's consent. A store that cannot be read counts as withdrawn: a child's
    access never rests on a record that was not read."""
    if not isinstance(child_id, str) or not child_id:
        return True
    try:
        return bool((_read().get(child_id) or {}).get("withdrawn_at"))
    except (OSError, ValueError):
        return True


def _hold_row(f: dict) -> dict:
    from agentic_core import holds
    return holds.row(f["hold"])


def _coming(f: dict) -> bool:
    return not _hold_row(f).get("built") or SEAMS.get(f["id"]) is None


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
                    "now": (COMING_GUARDIAN.format(rounds=f["rounds"]) if _coming(f) else "built"),
                    "on": rec["features"][f["id"]]["on"]})
    out.append({"feature": "keep_recordings", "name": "Keeping recordings",
                "does": KEEP_ON if rec["keep_recordings"]["on"] else KEEP_OFF, "on": rec["keep_recordings"]["on"],
                "now": KEEP_NOW if _coming(FEATURES[0]) else "built",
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


def children_of(user) -> list:
    """The adult review account's own children (from what /me says of its guardian notices)."""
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
        if acct and not OwnerCommandAttests().refuses(acct, _account(user.get("username"))):
            kids.append(acct)
    return kids


def _guardians_child(user, child_name: str) -> dict:
    for acct in children_of(user):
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
    return _change(user, child_name, lambda m: m.__setitem__("keep_recordings", {"on": on is True, "at": _now()}))


def withdraw(user, child_name: str) -> dict:
    """Withdrawal stops use and erases: the child's switches and its practice record are erased, and the child's
    access ends (core.guardian_refusal). What remains is who withdrew and when."""
    from agentic_core.config import store_lock
    acct = _guardians_child(user, child_name)
    erased = []
    with store_lock(consent_path()):
        d = _read()
        d[acct["user_id"]] = {"withdrawn_at": _now(), "withdrawn_by": user.get("username"),
                              "what": "the guardian withdrew consent; the child's records were erased"}
        _write(d)
    erased.append("the guardian's switches for this child")
    from agentic_core.api import qep_children as _qc
    p = pathlib.Path(_qc._record_path(acct["username"]))
    if p.exists():
        p.unlink()
        erased.append("the child's practice record")
    return {"child": acct["username"], "withdrawn_at": d[acct["user_id"]]["withdrawn_at"], "erased": erased,
            "kept": ("the withdrawal itself (who and when); any message the child sent with tell someone, a "
                     "safeguarding record kept for the safeguarding lead")}


def _feature_now(acct: dict, f: dict) -> dict:
    rec = record_of(acct)
    on = rec["features"][f["id"]]["on"]
    return {"id": f["id"], "name": f["child_name"], "does": f["child_does"], "label": f["child_label"],
            "on": on, "coming": _coming(f),
            "said": SWITCHED_OFF_CHILD if not on else (COMING_CHILD if _coming(f) else "")}


def tell_someone_said() -> dict:
    return {"said": TELL_SOMEONE, "lead_named": SAFEGUARDING_LEAD is not None,
            "lead_said": NO_LEAD_YET if SAFEGUARDING_LEAD is None else "", "urgent": list(URGENT)}


def home(acct: dict) -> dict:
    """What the child's own screen shows."""
    from agentic_core import holds
    from agentic_core.religious_domain import approval_pack as ap
    c = acct["child"]
    return {"display_name": c["display_name"], "age_band": c["age_band"], "band": holds.BAND,
            "hello": f"Hello, {c['display_name']}! What would you like to do?",
            "tools": [{"id": t["id"], "path": TOOL_PAGES[t["id"]][0], "name": TOOL_PAGES[t["id"]][1]}
                      for t in ap.CHILDREN_TOOLS if t["id"] in TOOL_PAGES],
            "learning": [_feature_now(acct, f) for f in FEATURES],
            "tell_someone": tell_someone_said(), "no_ranking": NO_RANKING, "privacy": PRIVACY}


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
    return SEAMS[f["id"]](acct, question)               # pragma: no cover - the feature's round fills it


def recording(acct: dict, size: int) -> dict:
    """Recitation scoring in child mode: scored on this platform's own machine. Nothing is kept unless the guardian
    switched keeping on; while scoring is coming nothing is scored and nothing is kept either."""
    f = _feature(FEATURE_IDS[0])
    now = _feature_now(acct, f)
    keep = record_of(acct)["keep_recordings"]["on"]
    if not now["on"]:
        return {"scored": False, "kept": False, "said": SWITCHED_OFF_CHILD}
    if now["coming"]:
        return {"scored": False, "kept": False, "said": COMING_CHILD, "label": f["child_label"],
                "basis": (f"{size} bytes were read and thrown away: scoring is coming (W1951-W1953), so nothing was "
                          f"scored and nothing was kept; keeping is {'on' if keep else 'off'} for this child")}
    return SEAMS[f["id"]](acct, size)                   # pragma: no cover - the feature's round fills it


def tell(acct: dict, text: str, page: str) -> dict:
    """A child's "tell someone" message, to the safeguarding lead's queue (kept whole up to TELL_MOST)."""
    text = (text or "").strip()
    if not text:
        raise NotChildMode("Write a few words first, then press send.")
    line = {"at": _now(), "child": acct["username"], "display_name": acct["child"]["display_name"],
            "page": (page or "")[:PAGE_MOST], "text": text[:TELL_MOST], "to": "the safeguarding lead",
            "lead_named": SAFEGUARDING_LEAD is not None}
    queue_path().parent.mkdir(parents=True, exist_ok=True)
    with open(queue_path(), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(line, ensure_ascii=False) + "\n")
    return {**tell_someone_said(), "sent": True, "said": TOLD}


def queue() -> list:
    p = queue_path()
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def guardian_page(user) -> dict:
    kids = children_of(user)
    return {"children": [{**record_of(a), "notice": signup_notice(a)} for a in kids],
            "headings": headings(), "no_ranking": NO_RANKING, "privacy": PRIVACY}


def headings() -> list:
    p = pathlib.Path(__file__).resolve().parents[2] / "docs" / "CHILDRENS_CODE_HEADINGS.json"
    return json.loads(p.read_text(encoding="utf-8"))["headings"]
