"""ONE NOTIFICATION CENTRE FOR THE WHOLE PLATFORM (W2205, merged round R04; P9.5 clauses 1-5; W1904's clause 3).

Served by agentic_core/api/notifications.py (/api/v1/notifications). Built and held: the hold "the notification
centre" of docs/HOLDS_REGISTER.json opens its routes for the Owner's review accounts (and, from W2702, the
administrator signed in); with sign-in off nothing is kept for a person, so nothing is stored or answered.

KINDS, ONE REGISTRY. Every kind of notice is a row: its template (a FACT with {fields}, never a nudge), the modules
allowed to emit it (emit() reads the calling module itself, never an argument), who it may go to (AUDIENCES), whether
it asks for an acknowledgement, and its default, which is always OFF: nothing reaches a person until they switch that
kind on. register() refuses a template the census refuses (TEMPLATE_CENSUS, W1904 A2's list and the ruling of
2026-10-12: no streak, no "don't lose", no "keep it up", no hurry or last chance, no "miss", no "!", no days in a row, no
rank, no comparison, nothing worded as something to protect). Other rounds register their own kinds with one call each
(W1904's QEP kinds, ATS's "operations alert"): the registry is this module's, the kinds are theirs.

emit(account_id, kind, facts, link) stores a notice only when: the kind is registered and the calling module is one of
its emitters; the account is a users-store account that is not a child's (a child receives none, ever: W1904 A5), not
revoked, and in the kind's audience (an administrator-only kind to an administrator only); the person switched the
kind on; and the facts carry no body (NO_BODY_KEYS, short strings only: ids, titles the reader may already read,
times; never a message's words, a private record or an incident's content). Anything else stores nothing.

STATES, NEVER MORE THAN HAPPENED (the in-app channel): generated -> stored (written to the person's own file);
delivered only when the person's own client fetched it (GET /api/v1/notifications); read when the person said so;
acknowledged where the kind asks. A notice stored and not fetched reads "stored", never "delivered". A notice made in
the person's quiet period is "held" until its end (held_until); a digest kind collects ("collected") and is gathered
into one notice, "Your digest for {date}: n items", at the person's first read after their digest time (no loop), or,
with the Owner's switch auto_notifications_digest on, by N04's durable job notifications.digest at that time, the read
path then only reading (FU-2278, merged round G59; seam 19).

CHANNELS: Channel {name, enabled(settings) -> bool, send(notice) -> DeliveryRecord}. The in-app channel is the only one
registered here and it is always on. A channel that is not enabled by the Owner's setting refuses with CHANNEL_OFF and
send() is never called, so it opens no socket. No e-mail, push, SMS, webhook or service-worker listener exists or is
reached from here (ATS registers its synthetic sink, which sends nowhere).

THE STORE: one JSON document per account, notifications/{account_id}.json (_path), read whole (an unreadable file is
refused, nothing written) and written whole under its lock: {"notices": [...], "prefs": {...}}. A person reads only
their own file; another person's notice id is simply not in it (the route answers as for an id that names nothing),
and an administrator reads only their own. Erasure (agentic_core/retention.py) empties the person's file. No log line
carries a fact's value: the one log line names the kind and the state.
"""
from __future__ import annotations

import logging
import pathlib
import re
import sys
import time
import uuid
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Protocol, Tuple

_log = logging.getLogger("agentic_core.notifications")

HOLD_ID = "H45"
HOLD_WHAT = "the notification centre"
DEFAULT = "off"
AUDIENCES = ("the person", "administrator", "operators")   # W2104 (merged round A03): ATS's operations alert
STATES = ("generated", "stored", "held", "collected", "delivered", "read", "acknowledged", "in_digest")
SHOWN_STATES = ("stored", "delivered", "read", "acknowledged")
FACT_CAP = 160                     # a fact's string is a title or an id, never a body
FACTS_CAP = 12
LINK_CAP = 300
NOTICES_CAP = 2000                 # the oldest read notices beyond this are not kept (the file stays bounded)
DIGEST_ITEMS_CAP = 50
NO_BODY_KEYS = ("body", "text", "message", "content", "note", "notes", "minutes", "description", "words",
                "incident", "detail", "record")
CHANNEL_OFF = "this channel is off (the Owner's setting)"
NOT_ASKED = "this kind of notice does not ask for an acknowledgement; nothing was written"
#  review 2 (R04) - no state is skipped: read and acknowledged follow the person's own fetch (delivered)
NOT_DELIVERED = "this notice has not reached you yet: your own fetch of your notices delivers it; nothing was written"
DIGEST_KIND = "digest"
DIGEST_TEMPLATE = "Your digest for {date}: {n} items"
CHANNELS_SETTING = "WORKSTATION_NOTIFY_CHANNELS"       # the Owner's setting: channel names switched on beyond in-app

#  THE TEMPLATE CENSUS (W1904 A2's list; the ruling of 2026-10-12, nothing worded as something to protect): a template
#  matching any of these is refused at registration
TEMPLATE_CENSUS = (
    (r"streak", "a streak"),
    (r"don'?t\s+lose|do not lose", "\"don't lose\""),
    (r"keep\s+it\s+up", "\"keep it up\""),
    (r"\bhurry\b", "hurry"),
    (r"last\s+chance", "\"last chance\""),
    (r"\bmiss(ed|ing|es)?\b", "\"miss\""),
    (r"!", "an exclamation mark"),
    (r"days?\s+in\s+a\s+row", "days in a row"),
    (r"\brank(ed|ing)?\b|\btop\s+\d+|\bleaderboard\b", "a rank"),
    (r"\bthan\s+(others|everyone|most|your)\b|\bcompared\b|\bahead\s+of\b|\bbehind\b|\bbeat\b", "a comparison"),
    (r"\bprotect\b|\bkeep\s+your\b|\bdon'?t\s+break\b|\bsave\s+your\b", "something to protect"),
    (r"\bnow\b|\btoday\s+only\b|\bexpir", "urgency"),
    (r"[\u2600-\u27bf\U0001f300-\U0001faff]", "a pictograph"),
)
#  review 1 (R04) - THE CENSUS READS THE TEXT AS A PERSON SEES IT: compatibility forms folded (NFKC: a full-width or
#  small "!" is "!"), invisible format characters taken out (a zero-width space inside "streak"), the other exclamation
#  marks read as "!", and every run of spaces as one; the census then reads the template, its label, and every fact's
#  words at emit, so neither a fact nor a formatting trick carries what a template may not say
_BANGS = "\u00a1\u01c3\u203c\u2049\u2755\u2757\ufe57\uff01"
_FIELD = re.compile(r"\{([a-z_][a-z0-9_]{0,40})\}")
_ACCOUNT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,119}$")
_PLAIN_ID = re.compile(r"^[0-9a-f][0-9a-f-]{7,63}$")
_NOTICE = re.compile(r"^nt-[0-9a-f]{12}$")
_HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class Refused(Exception):
    """A refusal said as it is: (status, detail). Nothing was written when it is raised."""

    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


class NotYours(Refused):
    """A notice id not in the caller's own file: answered exactly as an id that names nothing."""

    def __init__(self):
        super().__init__(404, "")


def _as_read(text: Any) -> str:
    """The words as a person reads them (review 1, R04): NFKC folded, format characters out, exclamation marks as "!",
    spaces as one."""
    import unicodedata
    t = unicodedata.normalize("NFKC", str(text or ""))
    t = "".join("!" if ch in _BANGS else ch for ch in t if unicodedata.category(ch) != "Cf")
    return re.sub(r"\s+", " ", t)


def census_of(template: str) -> List[str]:
    """What the template census finds in a template, a label or a fact's words, as a person reads them (empty: it
    passes)."""
    t = _as_read(template)
    return [why for pat, why in TEMPLATE_CENSUS if re.search(pat, t, re.I)]


#  merged round G58 (FU-2711; P9.5; the Owner's ruling of 2026-12-12 on FU-2641) - ONE KIND IS ALWAYS ON: a customer's
#  emergency-access notice (customer_access_alert, emitted by agentic_core/auth/access_grants.py when an administrator
#  opens emergency read access to the customer's business). It is stored whatever the person's switch, a request to
#  switch it off is refused (422, nothing written), and the preferences show it on and fixed. It is the one exception
#  to the ruling of 2026-10-12: every other kind stays off until the person switches it on.
ALWAYS_ON = ("customer_access_alert",)
ALWAYS_ON_DEFAULT = "on, fixed"
ALWAYS_ON_REFUSED = ("{label} is always on and cannot be turned off (the Owner's ruling of 2026-12-12): an "
                     "administrator's emergency access to your business is always told to you. Nothing was written.")


def kind_record(template: str, emitters: Iterable[str], audience: str = "the person", asks_ack: bool = False,
                label: str = "", always_on: bool = False) -> Dict[str, Any]:
    """A kind's row, checked: a template that passes the census and names its fields, emitters named, an audience
    known, its default off."""
    found = census_of(template) + census_of(label)
    if found:
        raise ValueError(f"the template is refused by the census ({', '.join(found)}): a notice says a fact, never a "
                         "nudge, a guilt, an urgency or a comparison")
    if not isinstance(template, str) or not template.strip() or len(template) > 200:
        raise ValueError("a template is a sentence of at most 200 characters")
    if re.search(r"[{}]", _FIELD.sub("", template)):
        raise ValueError("a template's fields are plain names in braces ({title}): no format, conversion or attribute")
    em = tuple(sorted({str(e) for e in emitters if isinstance(e, str) and e}))
    if not em:
        raise ValueError("a kind names the modules allowed to emit it")
    if audience not in AUDIENCES:
        raise ValueError(f"audience must be one of {', '.join(AUDIENCES)}")
    return {"template": template, "fields": sorted(set(_FIELD.findall(template))), "emitters": em,
            "audience": audience, "asks_ack": bool(asks_ack),
            "default": ALWAYS_ON_DEFAULT if always_on else DEFAULT, "always_on": bool(always_on),
            "label": label or template.split("{")[0].strip() or template}


def _builtin() -> Dict[str, Dict[str, Any]]:
    """THE ORGANISATION'S KINDS (P9.5 clause 2), each with its emitters named. A kind whose emitter is not built yet
    (assignments, W2208) is registered so its switch exists; nothing emits it until that round."""
    org = "agentic_core.org"
    return {
        "assigned_to_your_seat": kind_record("Assigned to your seat in {entity}: {title}", (f"{org}.assignments",),
                                             label="Assigned to your seat"),
        "approval_waiting": kind_record("Waiting for your approval in {entity}: {title} ({ref})",
                                        (f"{org}.meetings", "agentic_core.api.change_control"),
                                        asks_ack=True, label="Waiting for your approval"),
        "meeting_scheduled": kind_record("Meeting scheduled in {entity}: {title}, starting {starts_at}",
                                         (f"{org}.meetings",), label="Meeting scheduled"),
        "meeting_changed": kind_record("Meeting changed in {entity}: {title} ({change})", (f"{org}.meetings",),
                                       label="Meeting changed"),
        "announcement_posted": kind_record("Announcement posted in {entity}, channel {channel}",
                                           (f"{org}.comms", "agentic_core.api.comms"), label="Announcement posted"),
        #  G164 (FU-3068; the Owner's ruling of 26 Dec 2026) - told to the others in the channel, never to anyone else
        "channel_repaired": kind_record("A channel's record was repaired in {entity}: {channel}",
                                        ("agentic_core.api.comms",), label="Channel repaired"),
        "decision_recorded": kind_record("Decision filed from a meeting in {entity}: {title}, change record {ref}",
                                         (f"{org}.meetings",), label="Decision filed"),
        "seat_state_changed": kind_record("Your seat in {entity} is {state}", ("agentic_core.api.people",),
                                          label="Seat state changed"),
        "mention": kind_record("Mentioned in {entity}, channel {channel}", (f"{org}.comms", "agentic_core.api.comms"),
                               label="Mentioned"),
        #  G58 (FU-2711) - registered here, always on (its emitter registered it on first use before)
        "customer_access_alert": kind_record(
            "Emergency read access to {entity} was opened by an administrator until {until} (grant {grant})",
            ("agentic_core.auth.access_grants",), label="Emergency access to your business",
            always_on=True),
    }


KINDS: Dict[str, Dict[str, Any]] = _builtin()


def register(kind_id: str, template: str, emitters: Iterable[str], audience: str = "the person",
             asks_ack: bool = False, label: str = "") -> Dict[str, Any]:
    """One call per kind (W1904's QEP kinds, ATS's operations alert). A template the census refuses, a kind id
    already registered, or an id not of lower-case words is refused (ValueError); nothing is registered then."""
    if not isinstance(kind_id, str) or not re.match(r"^[a-z][a-z0-9_]{1,47}$", kind_id) or kind_id == DIGEST_KIND:
        raise ValueError("a kind id is lower-case words joined by _")
    if kind_id in KINDS:
        raise ValueError(f"the kind {kind_id} is registered already")
    row = kind_record(template, emitters, audience, asks_ack, label)
    KINDS[kind_id] = row
    return row


# ── the store ───────────────────────────────────────────────────────────────────────────────────────────────────────

def _clock() -> float:
    """Now (the guard moves it)."""
    return time.time()


def _iso(t: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def _epoch(at: Any) -> float:
    import calendar
    try:
        return float(calendar.timegm(time.strptime(str(at), "%Y-%m-%dT%H:%M:%SZ")))
    except (TypeError, ValueError):
        return 0.0


def _path(account_id: str) -> pathlib.Path:
    """The person's own notices file, notifications/{account_id}.json for an account id of lower-case hex and hyphens
    (the users store's ids); any other id (a name-keyed account's "name:...") by a digest of the whole id,
    notifications/k-{sha256}.json. Review 1 (R04): two ids never share a file - ':' read as '_' made "name:a_b" and
    "name:a:b" one file, and a case-blind disk (Windows) made "name:Ann" and "name:ann" one."""
    import hashlib
    from agentic_core.config import data_path
    if not isinstance(account_id, str) or not _ACCOUNT.match(account_id):
        raise Refused(422, "an account id of letters, digits and . _ : - only")
    name = account_id if _PLAIN_ID.match(account_id) else \
        "k-" + hashlib.sha256(account_id.encode("utf-8")).hexdigest()[:40]
    return pathlib.Path(data_path("notifications", f"{name}.json"))


def _new() -> Dict[str, Any]:
    return {"notices": [], "prefs": {}}


def _read(account_id: str) -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        doc = read_json_strict(_path(account_id), _new, expect=dict)
    except StoreUnavailable as e:
        raise Refused(503, f"{e}. Nothing was written.") from None
    if not isinstance(doc.get("notices"), list) or not isinstance(doc.get("prefs"), dict):
        raise Refused(503, "the notices file could not be read whole. Nothing was written.")
    return doc


def _write(account_id: str, doc: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    path = _path(account_id)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(path, doc)
    except Exception as e:                              # noqa: BLE001 - said, never silent
        raise Refused(503, f"the notices file could not be written ({type(e).__name__}); nothing was changed.") \
            from None


def _lock(account_id: str):
    from agentic_core.config import store_lock
    return store_lock(_path(account_id))


# ── preferences (each person's own) ─────────────────────────────────────────────────────────────────────────────────

def preferences_of(doc_prefs: Dict[str, Any]) -> Dict[str, Any]:
    """The person's preferences as shown: every kind with its switch (off unless they switched it on)."""
    kinds = doc_prefs.get("kinds") if isinstance(doc_prefs.get("kinds"), dict) else {}
    quiet = doc_prefs.get("quiet") if isinstance(doc_prefs.get("quiet"), dict) else None
    digest = doc_prefs.get("digest") if isinstance(doc_prefs.get("digest"), dict) else None
    return {"kinds": {k: {"on": kinds.get(k) is True or r.get("always_on") is True, "label": r["label"],
                          "template": r["template"], "asks_ack": r["asks_ack"], "default": r["default"],
                          "fixed": r.get("always_on") is True}          # G58 (FU-2711) - always on, fixed
                      for k, r in sorted(KINDS.items())},
            "quiet": quiet, "digest": digest or {"on": False, "time": None, "kinds": []}}


def _zone(name: str):
    from zoneinfo import ZoneInfo
    try:
        return ZoneInfo(str(name))
    except Exception:                                   # noqa: BLE001 - an unknown zone is refused where it is set
        raise Refused(422, f"the time zone '{str(name)[:60]}' is not known on this machine; nothing was written") \
            from None


def check_preferences(p: Dict[str, Any]) -> Dict[str, Any]:
    """A preferences change, checked whole: kinds known, times HH:MM, a zone known. Refused (422) otherwise."""
    out: Dict[str, Any] = {}
    if "kinds" in p:
        kinds = p["kinds"]
        if not isinstance(kinds, dict) or any(k not in KINDS or not isinstance(v, bool) for k, v in kinds.items()):
            raise Refused(422, "kinds: each a registered kind switched true or false; nothing was written")
        for k, v in kinds.items():                      # G58 (FU-2711) - an always-on kind is never switched off
            if v is False and KINDS[k].get("always_on"):
                raise Refused(422, ALWAYS_ON_REFUSED.format(label=KINDS[k]["label"]))
        out["kinds"] = dict(kinds)
    if "quiet" in p:
        q = p["quiet"]
        if q is not None:
            if (not isinstance(q, dict) or set(q) != {"from", "to", "timezone"} or not _HHMM.match(str(q["from"]))
                    or not _HHMM.match(str(q["to"])) or q["from"] == q["to"]):
                raise Refused(422, "quiet: {from, to, timezone}, two different times HH:MM; nothing was written")
            _zone(q["timezone"])
            q = {"from": q["from"], "to": q["to"], "timezone": str(q["timezone"])}
        out["quiet"] = q
    if "digest" in p:
        d = p["digest"]
        if (not isinstance(d, dict) or set(d) - {"on", "time", "kinds", "timezone"} or not isinstance(d.get("on"), bool)
                or (d.get("on") and not _HHMM.match(str(d.get("time"))))
                or not isinstance(d.get("kinds", []), list) or any(k not in KINDS for k in d.get("kinds", []))):
            raise Refused(422, "digest: {on, time HH:MM, kinds, timezone}; nothing was written")
        if d.get("timezone"):
            _zone(d["timezone"])
        out["digest"] = {"on": d["on"], "time": d.get("time"), "kinds": sorted(set(d.get("kinds", []))),
                         "timezone": str(d.get("timezone") or "UTC")}
    return out


def set_preferences(account_id: str, change: Dict[str, Any]) -> Dict[str, Any]:
    """The person's own preferences changed (merged per key); the kinds' switches merged per kind."""
    checked = check_preferences(change)
    with _lock(account_id):
        doc = _read(account_id)
        prefs = doc["prefs"]
        if "kinds" in checked:
            prefs["kinds"] = {**(prefs.get("kinds") if isinstance(prefs.get("kinds"), dict) else {}),
                              **checked["kinds"]}
        for k in ("quiet", "digest"):
            if k in checked:
                prefs[k] = checked[k]
        _write(account_id, doc)
    return preferences_of(prefs)


def get_preferences(account_id: str) -> Dict[str, Any]:
    return preferences_of(_read(account_id)["prefs"])


# ── quiet periods and the digest ────────────────────────────────────────────────────────────────────────────────────

def _local(t: float, zone_name: str):
    import datetime as _dt
    return _dt.datetime.fromtimestamp(t, tz=_zone(zone_name))


def quiet_until(prefs: Dict[str, Any], t: float) -> Optional[float]:
    """When the person's quiet period that holds the moment t ends (epoch), or None when t is not in one."""
    q = prefs.get("quiet") if isinstance(prefs.get("quiet"), dict) else None
    if not q:
        return None
    import datetime as _dt
    now = _local(t, q["timezone"])
    fh, fm = map(int, q["from"].split(":"))
    th, tm = map(int, q["to"].split(":"))
    mins, f, to = now.hour * 60 + now.minute, fh * 60 + fm, th * 60 + tm
    inside = (f <= mins < to) if f < to else (mins >= f or mins < to)
    if not inside:
        return None
    end = now.replace(hour=th, minute=tm, second=0, microsecond=0)
    if end <= now:
        end = end + _dt.timedelta(days=1)
    return end.timestamp()


def _digest_moment(prefs: Dict[str, Any], t: float) -> Optional[Tuple[float, str]]:
    """(today's digest moment, its date) in the person's zone, once it has passed; else None."""
    d = prefs.get("digest") if isinstance(prefs.get("digest"), dict) else None
    if not d or not d.get("on") or not d.get("time"):
        return None
    now = _local(t, d.get("timezone") or "UTC")
    hh, mm = map(int, d["time"].split(":"))
    moment = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if now < moment:
        return None
    return moment.timestamp(), moment.strftime("%Y-%m-%d")


# ── emitting ────────────────────────────────────────────────────────────────────────────────────────────────────────

def _check_facts(kind: str, facts: Dict[str, Any]) -> Dict[str, Any]:
    """Facts are ids, titles and times: short values, no body. A body planted in the facts is refused (422)."""
    if not isinstance(facts, dict) or len(facts) > FACTS_CAP:
        raise Refused(422, f"facts are at most {FACTS_CAP} named values; nothing was stored")
    out = {}
    for k, v in facts.items():
        key = str(k).lower()
        if key in NO_BODY_KEYS or any(key.endswith("_" + w) or key.startswith(w + "_") for w in NO_BODY_KEYS):
            raise Refused(422, f"a notice carries no body: the fact '{str(k)[:40]}' is a body's name; nothing was "
                               "stored")
        if not (v is None or isinstance(v, (bool, int, float)) or (isinstance(v, str) and len(v) <= FACT_CAP
                                                                    and "\n" not in v)):
            raise Refused(422, f"a fact is an id, a title or a time of at most {FACT_CAP} characters on one line: "
                               f"'{str(k)[:40]}' is not; nothing was stored")
        found = census_of(v) if isinstance(v, str) else []
        if found:
            raise Refused(422, f"the fact '{str(k)[:40]}' is worded as a notice never is ({', '.join(found)}): a "
                               "notice says a fact, never a nudge; nothing was stored")
        out[str(k)] = v
    missing = [f for f in KINDS[kind]["fields"] if f not in out]
    if missing:
        raise Refused(422, f"the kind {kind} names {', '.join(missing)}; nothing was stored")
    return out


def _recipient(account_id: str, audience: str) -> Optional[Dict[str, Any]]:
    """The users-store account a notice may go to, or None: never a child's, a revoked or suspended account, an AI
    tester's made-up account, or (an administrator-only kind) anyone but an administrator."""
    from agentic_core.auth import core, owner_ids
    acct = owner_ids.account_by_id(account_id)
    if not isinstance(acct, dict):
        return None
    if core.is_child_account(acct) or core.access_revoked(acct) or core.is_suspended(acct):
        return None
    try:
        if core.guardian_refusal(acct, core._get_user):
            return None
        from agentic_core.auth import testers
        if testers.is_synthetic(acct):
            return None
    except Exception:                                   # noqa: BLE001 - a check that cannot be made stores nothing
        return None
    if audience == "administrator" and acct.get("role") != "admin":
        return None
    #  W2104 (merged round A03, P8.5) - "operators": the administrator, or the Owner's adult owner-review account (made
    #  by the Owner's command; ATS's operations alert reaches it marked as review); a reviewer's account, any other
    #  account and a child's (refused above) receive none
    if audience == "operators" and acct.get("role") != "admin":
        from agentic_core.auth import review_accounts as _ra2104
        if not (_ra2104.is_review_account(acct) and acct.get("account_kind") == _ra2104.OWNER_KIND
                and acct.get("review_mode") == _ra2104.ADULT):
            return None
    return acct


def emit(account_id: str, kind: str, facts: Dict[str, Any], link: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Store one notice for the person, if every rule allows it (see the module's words); None when nothing was
    stored. The emitter is the calling module, read here (an unregistered module is refused: ValueError)."""
    emitter = sys._getframe(1).f_globals.get("__name__", "")
    row = KINDS.get(kind)
    if row is None:
        raise ValueError(f"the kind {kind!r} is not registered")
    if emitter not in row["emitters"]:
        raise ValueError(f"the module {emitter!r} is not an emitter of {kind}")
    from agentic_core.auth.core import auth_enabled
    if not auth_enabled() or not isinstance(account_id, str) or not account_id:
        return None                                     # sign-in off: no person's notices are kept
    if link is not None and (not isinstance(link, str) or len(link) > LINK_CAP or not link.startswith("/")):
        raise Refused(422, "a link is a page address on this platform; nothing was stored")
    clean = _check_facts(kind, facts)
    if _recipient(account_id, row["audience"]) is None:
        return None
    now = _clock()
    with _lock(account_id):
        doc = _read(account_id)
        prefs = doc["prefs"]
        if (prefs.get("kinds") or {}).get(kind) is not True and not row.get("always_on"):
            return None                                 # off until the person switches it on (G58: but ALWAYS_ON)
        n = {"notice_id": f"nt-{uuid.uuid4().hex[:12]}", "account": account_id, "kind": kind, "facts": clean,
             "link": link, "generated_at": _iso(now), "state": "generated", "channel": "in_app"}
        record = _deliver(n, prefs, now)
        if record.state == "refused":
            return None
        doc["notices"].append(n)
        _trim(doc)
        _write(account_id, doc)
    _log.info("notifications: %s notice %s", kind, n["state"])
    return dict(n)


def _trim(doc: Dict[str, Any]) -> None:
    extra = len(doc["notices"]) - NOTICES_CAP
    if extra > 0:
        gone = [x for x in doc["notices"] if x.get("state") in ("read", "acknowledged", "in_digest")][:extra]
        ids = {x["notice_id"] for x in gone}
        doc["notices"] = [x for x in doc["notices"] if x["notice_id"] not in ids]


# ── the channel interface ───────────────────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class DeliveryRecord:
    """What a channel did with a notice: its state, and the sentence when it refused."""
    channel: str
    state: str
    said: str = ""


class Channel(Protocol):
    name: str

    def enabled(self, settings: Dict[str, Any]) -> bool: ...

    def send(self, notice: Dict[str, Any]) -> DeliveryRecord: ...


class InAppChannel:
    """The in-app channel: always on; a notice it is handed is stored in the person's own file (the caller writes
    it), so its state is "stored" - or "held" in a quiet period, "collected" for the digest. Never "delivered" here:
    only the person's own fetch delivers."""
    name = "in_app"

    def enabled(self, settings: Dict[str, Any]) -> bool:
        return True

    def send(self, notice: Dict[str, Any]) -> DeliveryRecord:
        notice["state"] = notice.get("state") if notice.get("state") in ("held", "collected") else "stored"
        return DeliveryRecord(self.name, notice["state"])


CHANNELS: Dict[str, Any] = {"in_app": InAppChannel()}


def register_channel(channel: Any) -> None:
    """A channel (ATS's synthetic sink) is registered by name; in_app is never replaced."""
    name = getattr(channel, "name", None)
    if not isinstance(name, str) or not name or name in CHANNELS:
        raise ValueError("a channel has a name not registered already")
    for attr in ("enabled", "send"):
        if not callable(getattr(channel, attr, None)):
            raise ValueError(f"a channel has {attr}()")
    CHANNELS[name] = channel


def channel_settings() -> Dict[str, Any]:
    """The Owner's setting: the channel names switched on beyond in-app (none unless the Owner names them)."""
    import os
    raw = os.environ.get(CHANNELS_SETTING, "")
    return {"on": sorted({x.strip() for x in raw.split(",") if x.strip()})}


def send_through(channel_name: str, notice: Dict[str, Any]) -> DeliveryRecord:
    """Hand a notice to a registered channel. One not enabled by the Owner's setting is refused with CHANNEL_OFF and
    its send() is never called (nothing is opened)."""
    ch = CHANNELS.get(channel_name)
    if ch is None:
        return DeliveryRecord(str(channel_name)[:40], "refused", "no channel of that name is registered")
    if not ch.enabled(channel_settings()):
        return DeliveryRecord(ch.name, "refused", CHANNEL_OFF)
    return ch.send(notice)


def _deliver(n: Dict[str, Any], prefs: Dict[str, Any], now: float) -> DeliveryRecord:
    """generated -> held (a quiet period), collected (a digest kind) or stored, through the in-app channel."""
    until = quiet_until(prefs, now)
    d = prefs.get("digest") if isinstance(prefs.get("digest"), dict) else {}
    if d.get("on") and n["kind"] in (d.get("kinds") or []):
        n["state"] = "collected"
    elif until is not None:
        n["state"], n["held_until"] = "held", _iso(until)
    return send_through("in_app", n)


# ── reading (the person's own only) ─────────────────────────────────────────────────────────────────────────────────

def text_of(n: Dict[str, Any]) -> str:
    """The notice's sentence: its kind's template with its facts (a kind no longer registered says only its kind)."""
    if n.get("kind") == DIGEST_KIND:
        f = n.get("facts") or {}
        return DIGEST_TEMPLATE.format(date=f.get("date"), n=f.get("n"))
    row = KINDS.get(n.get("kind"))
    if row is None:
        return f"A notice of a kind no longer registered ({str(n.get('kind'))[:40]})"
    try:
        return row["template"].format(**(n.get("facts") or {}))
    except (KeyError, IndexError, ValueError):
        return row["label"]


def _settle(doc: Dict[str, Any], now: float) -> bool:
    """Release held notices whose quiet period ended, and gather collected ones into a digest once the person's digest
    time has passed. True when the document changed."""
    changed = False
    for n in doc["notices"]:
        if n.get("state") == "held" and _epoch(n.get("held_until")) <= now:
            n["state"], n["released_at"] = "stored", _iso(now)
            changed = True
    #  review 2 (R04): a notice collected for a digest the person has since switched off (or a kind taken out of it)
    #  is never stranded: it is stored as any other, for their own fetch to deliver
    dg = doc["prefs"].get("digest") if isinstance(doc["prefs"].get("digest"), dict) else {}
    for n in doc["notices"]:
        if n.get("state") == "collected" and not (dg.get("on") and n.get("kind") in (dg.get("kinds") or [])):
            n["state"], n["released_at"] = "stored", _iso(now)
            changed = True
    moment = _digest_moment(doc["prefs"], now)
    if moment is not None:
        at, date = moment
        due = [n for n in doc["notices"] if n.get("state") == "collected" and _epoch(n.get("generated_at")) <= at]
        if due:
            did = f"nt-{uuid.uuid4().hex[:12]}"
            items = [{"text": text_of(n), "link": n.get("link"), "kind": n.get("kind")} for n in due][:DIGEST_ITEMS_CAP]
            doc["notices"].append({"notice_id": did, "account": doc["notices"][0].get("account"), "kind": DIGEST_KIND,
                                   "facts": {"date": date, "n": len(due)}, "items": items, "link": None,
                                   "generated_at": _iso(now), "state": "stored", "channel": "in_app"})
            for n in due:
                n["state"], n["digest"] = "in_digest", did
            changed = True
    return changed


def shown(n: Dict[str, Any]) -> Dict[str, Any]:
    out = {"notice_id": n["notice_id"], "kind": n["kind"], "text": text_of(n), "facts": n.get("facts") or {},
           "link": n.get("link"), "generated_at": n.get("generated_at"), "state": n.get("state"),
           "asks_ack": bool((KINDS.get(n["kind"]) or {}).get("asks_ack"))}
    if n.get("kind") == DIGEST_KIND:
        out["items"] = n.get("items") or []
    for k in ("read_at", "acknowledged_at", "delivered_at"):
        if n.get(k):
            out[k] = n[k]
    return out


#  FU-2278 (merged round G59; P9.5 clause 4, seam 19) - THE DIGEST BY A JOB. N04's durable jobs carry the job kind
#  notifications.digest (agentic_core/organism/jobs.py; its switch DIGEST_SWITCH the Owner's, off by default): with it on,
#  the job gathers every person's collected notices at their digest time, and releases each quiet period's held ones at
#  its end (gather_all, below), so a person who does not open the platform has their digest made that day; the read
#  path then ONLY READS (fetch and count_unread settle nothing). With the switch off it is as it was: the person's first
#  read after their time gathers it (no loop, no background task).
DIGEST_SWITCH = "auto_notifications_digest"


def job_gathers() -> bool:
    """Whether the digest job's switch is on (the heartbeat's reading of it); then the read path only reads."""
    try:
        from agentic_core.organism.heartbeat import heartbeat
        return bool(heartbeat.job_switch(DIGEST_SWITCH))
    except Exception:                                   # noqa: BLE001 - not known to be on: the read path gathers
        return False


def _files() -> List[pathlib.Path]:
    folder = pathlib.Path(_path("a0")).parent             # the folder every person's file is in
    return sorted(folder.glob("*.json")) if folder.is_dir() else []


def gather_due() -> bool:
    """Whether any person's file has a quiet period's notices to release or a digest to gather now (read only)."""
    from agentic_core.config import read_json_strict
    now = _clock()
    for p in _files():
        try:
            doc = read_json_strict(p, _new, expect=dict)
        except Exception:                               # noqa: BLE001 - an unreadable file is left for its reader
            continue
        notices = doc.get("notices") if isinstance(doc.get("notices"), list) else []
        if any(n.get("state") == "held" and _epoch(n.get("held_until")) <= now for n in notices):
            return True
        moment = _digest_moment(doc.get("prefs") or {}, now)
        if moment and any(n.get("state") == "collected" and _epoch(n.get("generated_at")) <= moment[0]
                          for n in notices):
            return True
    return False


def gather_all() -> Dict[str, Any]:
    """The job's one pass: each person's file settled under its own lock (held notices released at their quiet
    period's end, collected ones gathered into the digest at their time). Counts only; nothing is read out."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    now = _clock()
    out = {"files": 0, "changed": 0, "unreadable": 0}
    for p in _files():
        out["files"] += 1
        try:
            with store_lock(p):
                doc = read_json_strict(p, _new, expect=dict)
                if not isinstance(doc.get("notices"), list) or not isinstance(doc.get("prefs"), dict):
                    out["unreadable"] += 1
                    continue
                if _settle(doc, now):
                    atomic_write_json(p, doc)
                    out["changed"] += 1
        except Exception:                               # noqa: BLE001 - said in the count, never read as empty
            out["unreadable"] += 1
    return out


def fetch(account_id: str) -> List[Dict[str, Any]]:
    """The person's own client fetches: the notices that are shown (newest first); each "stored" one becomes
    "delivered" now, since this is the fetch that hands it over."""
    now = _clock()
    with _lock(account_id):
        doc = _read(account_id)
        changed = False if job_gathers() else _settle(doc, now)       # FU-2278: the job gathers; the read reads
        out = []
        for n in doc["notices"]:
            if n.get("state") not in SHOWN_STATES:
                continue
            if n["state"] == "stored":
                n["state"], n["delivered_at"] = "delivered", _iso(now)
                changed = True
            out.append(shown(n))
        if changed:
            _write(account_id, doc)
    return list(reversed(out))


def count_unread(account_id: str) -> int:
    """How many of the person's own notices are shown and not read (no state is moved by counting, except a quiet
    period's or a digest's release, which is due)."""
    now = _clock()
    with _lock(account_id):
        doc = _read(account_id)
        if not job_gathers() and _settle(doc, now):                   # FU-2278: the job gathers; the read reads
            _write(account_id, doc)
    return sum(1 for n in doc["notices"] if n.get("state") in ("stored", "delivered"))


def state_of(account_id: str, notice_id: str) -> Optional[str]:
    """A notice's state as stored (the guard reads it; nothing is moved)."""
    n = next((x for x in _read(account_id)["notices"] if x.get("notice_id") == notice_id), None)
    return n.get("state") if n else None


def _act(account_id: str, notice_id: str, act) -> Dict[str, Any]:
    if not isinstance(notice_id, str) or not _NOTICE.match(notice_id):
        raise NotYours()
    with _lock(account_id):
        doc = _read(account_id)
        n = next((x for x in doc["notices"] if x.get("notice_id") == notice_id
                  and x.get("state") in SHOWN_STATES), None)
        if n is None:
            raise NotYours()
        act(n)
        _write(account_id, doc)
    return shown(n)


def mark_read(account_id: str, notice_id: str) -> Dict[str, Any]:
    def act(n):
        if n["state"] == "stored":
            raise Refused(409, NOT_DELIVERED)
        if n["state"] == "delivered":
            n["state"], n["read_at"] = "read", _iso(_clock())
    return _act(account_id, notice_id, act)


def acknowledge(account_id: str, notice_id: str) -> Dict[str, Any]:
    def act(n):
        if not (KINDS.get(n["kind"]) or {}).get("asks_ack"):
            raise Refused(409, NOT_ASKED)
        if n["state"] == "stored":
            raise Refused(409, NOT_DELIVERED)
        if n["state"] == "acknowledged":
            return                                      # once: the first acknowledgement's time is kept
        n["state"], n["acknowledged_at"] = "acknowledged", _iso(_clock())
        n.setdefault("read_at", n["acknowledged_at"])
    return _act(account_id, notice_id, act)


# ── the erasure (agentic_core/retention.py calls it) ───────────────────────────────────────────────────────────────

def erase(account_id: Optional[str]) -> int:
    """The person's notices and preferences taken out (their file emptied, kept as an empty document): how many
    records were taken."""
    from agentic_core.config import StoreUnavailable
    if not account_id:
        return 0
    try:
        path = _path(account_id)
    except Refused:
        return 0
    if not path.exists():
        return 0
    with _lock(account_id):
        try:
            doc = _read(account_id)
        except Refused as e:
            raise StoreUnavailable(path, e.detail) from None
        n = len(doc["notices"]) + (1 if doc["prefs"] else 0)
        _write(account_id, _new())
    return n
