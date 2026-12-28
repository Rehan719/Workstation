"""G155 (FU-3444) - THE NINETEEN KINDS OF RECORD THAT WAIT ON A PERSON AND THE ONE LIST DID NOT READ.

G149's census (agentic_core/api/_waiting_census.py) found them; agentic_core/api/waiting.py now reads each through a
function here. (An outside agent's task or paused run is decided on its Change Control record, which the list read
already.) Not a route module: it registers nothing and writes nothing.

WHO IS SHOWN WHAT. Each function asks the store's OWN module who may act, never a second rule made here, and shows the
person only what they may act on. A record another person acts on is not shown, not counted and not hinted at.
  * A SAFEGUARDING CONCERN comes first and is marked urgent. It is shown to the safeguarding lead only (child_accounts.
    is_the_lead: the Owner's own account, signed in as the administrator the queue's route asks for). Never to another
    administrator, an entity's owner, a member, a reviewer or a machine. The list says that one waits, how long it has
    waited and where to open it: never a child's name, the page they were on, or a word of what they wrote.
  * A MACHINE IS SHOWN NONE OF THESE (_a_person: owner_ids.person_refusal and meetings.is_ai): a loop principal, a service
    identity, an AI tester's account, an MCP client or an issued key, whoever's account it carries.
A STORE THAT CANNOT BE READ says so in its place ("could not be read") and the other stores still stand: _part."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from agentic_core.auth.core import auth_enabled

Got = Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]

READS = [
    "for the safeguarding lead only, each safeguarding concern waiting to be read, first and marked urgent: that one "
    "waits, how long it has waited and where to open it, and nothing of what it says or who sent it",
    "an administrator's request to reach your business's records, waiting for your consent; and a record offered back "
    "to you, waiting for your confirmation",
    "a clinical score held for you, its named reviewer",
    "on the Quran platform: a report or an appeal given to you as its moderator, an interface translation in a "
    "language you review, and a verse learners asked to have explained, for a named lesson author",
    "in your organisation: an assignment open on your seat, or delivered and waiting for your check; a challenge you "
    "judge; a request to mentor; a draft of a meeting's minutes you may adopt; a message or a notice that asks for your "
    "acknowledgement; and a draft the organisation's AI wrote for you, neither sent nor discarded",
    "an entry in the sole trader's books waiting for its category, and an invoice your entity drew up and nobody has "
    "approved",
    "your migration: an upload held for release, a mapping, a match or a record that needs your decision, and a step "
    "you approve as its representative",
    "a commission delivered, or held, until a person ends it: your entity's, or the platform's for an administrator",
    "the platform's open alerts and incidents, which wait on an administrator (an entity's own incident is not listed "
    "here)",
    "a barrier someone reported, or another format they asked for, on the accessibility page: it waits on an administrator",
    "an outside agent's task or paused run, on the Change Control record its decision is made on"]

WHERE = {
    "safeguarding": "the Safeguarding page",
    "access_request": "the access request (no page yet: POST /api/v1/access-grants/{grant_id}/consent answers it)",
    "care_hold": "the held score (no page yet: POST /api/v1/care/holds/{hold_id}/review releases or declines it)",
    "moderation": "the moderators' queue on the Quran platform",
    "moderators": "the Quran platform's administration (a moderator is named by the Owner's command on the machine)",
    "translation": "the translators' page of the Quran platform",
    "explanation": "the lesson authors' page of the Quran platform",
    "record_return": "the records offered back to you (no page yet: GET /api/v1/auth/record-returns)",
    "work": "your work, on the My Work page",
    "platform_work": "Workstation's own organisation, on the Living Organisation page",
    "notice": "your notifications",
    "sole_trader": "the sole trader's ledger",
    "invoice": "the invoices on the VSB Economy page",
    "migration": "your migration, on the Centre page",
    "commission": "the commission (GET /api/v1/organism/commissions)",
    "accessibility": "the reports at the end of the Accessibility page",
    "ops": "the platform's operations, on the Operational Excellence page"}

KIND_URGENT = "safeguarding"
PAGE = "/safeguarding"                  # the lead's page (G162): never a concern's id or a name in an address
UNREADABLE = "{what} could not be read ({why}), so {lost} may not be shown."
LEAD_NOT_KNOWN = ("No account on this platform is recorded as the Owner's own, so this list cannot tell which account is "
                  "the safeguarding lead's, and nobody can read a safeguarding concern, an administrator included. What to "
                  "do now: name the lead. The Safeguarding page says how, step by step.")
QUEUE_UNREAD = ("URGENT: the safeguarding queue could not be read, so a concern may be waiting that is not shown here. "
                "Open the Safeguarding page now; if it says the same, whoever runs the "
                "machine opens its file, safeguarding_queue.jsonl beside the accounts' store: every message sent is in it.")


# ── the shared parts ──────────────────────────────────────────────────────────────────────────────────────────────
def _a_person(user: Any) -> bool:
    """Whether a person is asking, at their own session (with sign-in off, the one person using this machine)."""
    from agentic_core.auth import owner_ids
    from agentic_core.org.meetings import is_ai
    return owner_ids.person_refusal(user) is None and not is_ai(user)


def _part(store: str, what: str, lost: str, read: Callable[[], List[Dict[str, Any]]]) -> Got:
    """One store read on its own: one that cannot be read is said in its place, never taken for none waiting."""
    try:
        return read(), []
    except Exception as e:                              # noqa: BLE001 - whatever stopped the read, it is said
        return [], [{"store": store, "said": UNREADABLE.format(what=what, why=type(e).__name__, lost=lost)}]


def _both(*parts: Got) -> Got:
    return [i for p in parts for i in p[0]], [u for p in parts for u in p[1]]


def _when(since: Any) -> Optional[datetime]:
    try:
        t = datetime.fromisoformat(str(since).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def waited(since: Any) -> str:
    """How long a record has waited, from its own time: minutes, hours, then days."""
    t = _when(since)
    if t is None:
        return "waiting since a time its record does not say"
    s = max(0, int((datetime.now(timezone.utc) - t).total_seconds()))
    n, unit = (s // 86400, "day") if s >= 86400 else (s // 3600, "hour") if s >= 3600 else (s // 60, "minute")
    return "waiting less than a minute" if n == 0 else f"waiting {n} {unit}{'' if n == 1 else 's'}"


def _item(source: str, kind: str, waiting_id: Any, what: str, on: Any, where: str, since: Any = "",
          ref: Any = None, **more: Any) -> Dict[str, Any]:
    return {"source": source, "kind": kind, "waiting_id": str(waiting_id), "what": what, "on": on, "ref": ref,
            "where": where, "since": str(since or ""), "said": waited(since), **more}


# ── 1. a safeguarding concern ─────────────────────────────────────────────────────────────────────────────────────
def _safeguarding(user: Any) -> Got:
    """Each concern in the queue, to the safeguarding lead only, until the lead marks it dealt with (FU-3471). Its position in the queue is its only name here."""
    from agentic_core.auth import child_accounts as ca
    if not _a_person(user) or not ca.is_the_lead(user):
        return [], []
    try:
        rows, unread = ca.read_queue()
        items = [_item("safeguarding", KIND_URGENT, f"safeguarding-{r['number']}", "a safeguarding concern to read now",
                       "the safeguarding queue", WHERE["safeguarding"], r.get("at"), urgent=True, page=PAGE)
                 for r in rows if r["waiting"]]
    except Exception:                                   # noqa: BLE001 - said, and said first; never an empty queue
        return [], [{"store": "safeguarding", "said": QUEUE_UNREAD, "urgent": True}]
    return items, [{"store": "safeguarding", "said": "URGENT: " + ca.unread_said(unread), "urgent": True}] if unread else []


def safeguarding_said(user: Any) -> Optional[str]:
    """To an administrator, when no account is known as the lead's: that nobody can read a concern, and whether one waits."""
    from agentic_core.auth import child_accounts as ca
    return f"{ca.waits_said()} {LEAD_NOT_KNOWN}".strip() if ca.may_be_told(user) else None


# ── 2. a person's own consents and confirmations ──────────────────────────────────────────────────────────────────
def _access_requests(user: Any) -> Got:
    """An administrator's request to reach a customer business's records, to that entity's owner (access_grants.consent's
    own rule: the owner by account id, never the one who asks)."""
    from agentic_core.auth import access_grants as AG, owner_ids
    if not auth_enabled() or not _a_person(user):
        return [], []

    def read():
        me, out = owner_ids.account_id_of(user), []
        for g in AG.grants_of():
            if g.get("basis") != "customer_consent" or g.get("consented_at") or g.get("declined_at") \
                    or g.get("revoked_at") or g.get("account_id") == me:
                continue
            try:
                ent = AG._customer_entity(g.get("entity"))
            except AG.Refused:                          # the entity is gone: nobody can consent
                continue
            if AG._owns(user, ent):
                out.append(_item("access_grant", "consent", g["id"], "your consent to an administrator's request to "
                                 "reach this business's records, or your refusal", ent.get("name") or g.get("entity"),
                                 WHERE["access_request"], g.get("requested_at"), ref=g["id"]))
        return out
    return _part("access requests", "The grant ledger", "a request waiting for your consent", read)


def _record_returns(user: Any) -> Got:
    """A record offered back to this account, waiting for its own confirmation (record_returns.mine)."""
    if not auth_enabled() or not _a_person(user):
        return [], []
    from agentic_core.auth import record_returns as RR
    return _part("record returns", "The offers of a record back", "one offered to you", lambda: [
        _item("record_return", "confirm", o["id"], f"your confirmation that this record is yours: {o['what']}",
              "a record offered back to you", WHERE["record_return"], o.get("offered_at"), ref=o["id"])
        for o in RR.mine(user)["offers"]])


# ── 3. the named reviewers ────────────────────────────────────────────────────────────────────────────────────────
def _care_holds(user: Any) -> Got:
    """A clinical score held for its named reviewer, while they could release it (care/hold.py review's own rule)."""
    from agentic_core.care import hold
    if not auth_enabled() or not _a_person(user) or not isinstance(user, dict):
        return [], []
    return _part("held clinical scores", "The held clinical scores", "one held for you to review", lambda: [
        _item("care", "review", r["hold_id"], "your review of a held clinical score: release it or decline it",
              "a held clinical score", WHERE["care_hold"], r.get("made_at"), ref=r["hold_id"])
        for r in hold._read_holds()
        if isinstance(r, dict) and r.get("state") == hold.HELD and hold.is_named_reviewer(r, user)
        and not hold._is_owner(r, user) and hold._may_review_now(user.get("username"), user)])


def _moderation(user: Any) -> Got:
    """The moderator's own queue (moderation.queue); and, to an administrator, that a case has no moderator at all."""
    from agentic_core.religious_domain import moderation as MO
    if not _a_person(user) or not MO.opens(user) or MO._never(user):
        return [], []

    def read():
        out = []
        if MO.moderator_of(user) is not None:
            q = MO.queue(user)
            out += [_item("moderation", "moderate", c["id"], "your decision on a report", "the Quran platform",
                          WHERE["moderation"], c.get("opened_on"), ref=c["id"]) for c in q["cases"]]
            out += [_item("moderation", "moderate", a["id"], "your decision on an appeal", "the Quran platform",
                          WHERE["moderation"], a.get("on"), ref=a["id"]) for a in q["appeals"]]
        n = MO.admin_summary()["waiting_unassigned"] if user.get("role") == "admin" else 0
        if n:
            out.append({**_item("moderation", "moderate", "no-moderator", "a moderator to be named",
                                "the Quran platform", WHERE["moderators"]),
                        "said": f"{n} report{'s wait' if n != 1 else ' waits'} with no moderator to read "
                                f"{'them' if n != 1 else 'it'}"})
        return out
    return _part("moderation", "The moderation store", "a report waiting for you", read)


def _translations(user: Any) -> Got:
    """A proposed interface translation, to a reviewer named for its language, never its own maker (translations.review)."""
    from agentic_core.religious_domain import translations as TR
    if not _a_person(user) or not TR.opens(user) or TR._never(user):
        return [], []

    def read():
        d = TR._read()
        return [_item("translation", "review", p["id"], "your review of an interface translation",
                      f"the interface in {p.get('locale')}", WHERE["translation"], p.get("on"), ref=p["id"])
                for p in d["proposals"] if p.get("status") == "proposed"
                and TR._named(d, "reviewers", p.get("locale"), user)
                and str(p.get("by_id")) != str(user.get("user_id"))]
    return _part("interface translations", "The translations' store", "one waiting for your review", read)


def _explanations(user: Any) -> Got:
    """A verse learners asked to have explained and nothing explains yet, to a named author: how many asked, never who."""
    from agentic_core.religious_domain.authored_lessons import explanations as EX, store as LS
    if not auth_enabled() or not _a_person(user) or not isinstance(user, dict) or LS.not_an_authors_kind(user):
        return [], []

    def read():
        entry = LS.authors().get(user.get("username"))
        if not isinstance(entry, dict) or not user.get("user_id") or entry.get("account_id") != user["user_id"]:
            return []
        rows, broken = EX.waiting()
        if broken:
            unread.append({"store": "explanation requests", "said": (
                f"{broken} learners' request file{'s' if broken != 1 else ''} could not be read, so a request waiting "
                f"for an explanation may not be shown.")})
        return [_item("explanation", "explain", r["passage"], "an explanation learners asked for",
                      f"verse {r['passage']}", WHERE["explanation"], r["since"],
                      ref=f"{r['learners']} learner{'s' if r['learners'] != 1 else ''} asked") for r in rows]
    unread: List[Dict[str, Any]] = []
    return _both(_part("explanation requests", "The learners' requests for an explanation", "one waiting", read),
                 ([], unread))


# ── 4. the organisation ───────────────────────────────────────────────────────────────────────────────────────────
def _in_entity(vid: str, title: str, me: str, here: Any) -> Got:
    from agentic_core.org import ai_participant, assignments, challenges, comms, meetings, mentoring

    def channels():
        return {c["channel_id"]: c for c in comms.read_channels(vid) if me in comms.readers(c, here)}

    def work():
        return _assignments_of(vid, title, me, here, WHERE["work"])

    def judging():
        return [_item("challenge", "judge", c["challenge_id"], "your judgement of this challenge, in words",
                      c.get("title") or title, WHERE["work"], c.get("created_at"), ref=title)
                for c in challenges._read(vid)["challenges"] if isinstance(c, dict) and c.get("state") == "open"
                and me in (c.get("judges") or []) and not any(isinstance(j, dict) and j.get("by") == me
                                                              for j in c.get("judgements") or [])]

    def mentor():
        return [_item("mentoring", "mentor", p["pair_id"], "your answer to a request to mentor", title, WHERE["work"],
                      p.get("mentee_at"))
                for p in mentoring._read(vid)["pairs"] if isinstance(p, dict) and p.get("state") == "asked"
                and p.get("mentor") == me and p.get("mentee") in here.ids]

    def minutes():
        return [_item("meeting", "adopt", m["meeting_id"], "the minutes to adopt, from a draft",
                      m.get("title") or title, WHERE["work"], m["drafts"][0].get("made_at"), ref=title)
                for m in meetings._read(vid)["meetings"] if me in meetings.readers(m, here) and m.get("drafts")
                and me in (m.get("organiser"), m.get("note_taker")) and not isinstance(m.get("minutes"), dict)
                and m.get("state") != "cancelled"]

    def messages():
        return [_item("message", "acknowledge", m["message_id"], "your acknowledgement of a message",
                      c.get("title") or c.get("kind"), WHERE["work"], m.get("at"), ref=title)
                for cid, c in channels().items() for m in comms.read_messages(vid, cid)["messages"]
                if isinstance(m, dict) and m.get("needs_ack") and not m.get("tombstone") and m.get("author") != me
                and not any(isinstance(a, dict) and a.get("account_id") == me for a in m.get("acks") or [])]

    def drafts():
        mine = channels()
        return [_item("ai_draft", "send", d["draft_id"], "a draft the organisation's AI wrote for you: send it or "
                      "discard it", mine[d["channel_id"]].get("title") or title, WHERE["work"], d.get("made_at"),
                      ref=title)
                for d in ai_participant._read(vid)["drafts"] if isinstance(d, dict) and d.get("asked_by") == me
                and d.get("channel_id") in mine and not d.get("sent_at") and not d.get("discarded_at")
                and not d.get("withheld")]
    return _both(*(_part(f"{store} of {title}", f"{what} of {title}", lost, read) for store, what, lost, read in (
        ("assignments", "The assignments", "one waiting on you", work),
        ("challenges", "The challenges", "one you judge", judging),
        ("mentoring", "The mentoring records", "a request to you", mentor),
        ("meetings", "The meetings", "a draft of minutes you may adopt", minutes),
        ("messages", "The messages", "one that asks for your acknowledgement", messages),
        ("AI drafts", "The AI's drafts", "one written for you", drafts))))


def _assignments_of(vid: str, title: str, me: str, here: Any, where: str) -> List[Dict[str, Any]]:
    from agentic_core.org import assignments
    out = []
    for a in assignments.mine(vid, me, here):
        if (a.get("state") == "open" and a.get("holder") == "person"
                and here.account_for_seat(a.get("responsible_seat") or "") == me):
            what = "an assignment for you to do and hand in"
        elif a.get("state") == "delivered" and assignments.check_refusal(a, me, here) is None:
            what = "your check of a delivered assignment"
        else:
            continue
        out.append(_item("assignment", "work", a["assignment_id"], what, str(a.get("objective") or title)[:120], where,
                         a.get("created_at") if a.get("state") == "open" else (a.get("output") or {}).get("at"),
                         ref=title, **({"due": a["due"]} if a.get("due") else {})))
    return out


def _organisation(user: Any, names: Dict[str, Any]) -> Got:
    """What waits on a member in each entity they are a member of now, each through its own module; and the platform's own
    organisation's assignments, to an administrator. Behind the organisation's hold, as its routes are."""
    from agentic_core import holds
    from agentic_core.auth import core
    from agentic_core.org import comms, platform_org
    if not auth_enabled() or not isinstance(user, dict) or not user.get("user_id") or not _a_person(user) \
            or core.is_child_account(user) or not holds.is_open("H44", user):
        return [], []
    me, parts = str(user["user_id"]), []
    try:
        accounts, root = core._load_users_strict(), comms._org_root()
    except Exception as e:                              # noqa: BLE001 - said, never taken for nobody waiting
        return [], [{"store": "organisation", "said": UNREADABLE.format(
            what="The accounts store", why=type(e).__name__, lost="what waits on you in your organisation")}]
    for vid in sorted(p.name for p in root.iterdir() if p.is_dir()) if root.is_dir() else []:
        if vid == platform_org.PLATFORM:
            continue
        try:
            here = comms.Here(vid, accounts)
        except comms.Refused:
            #  the members cannot be read: only someone who knows the entity already is told (comms.known_here)
            if comms.known_here(vid, user):
                parts.append(([], [{"store": f"members of {names.get(vid, vid)}", "said": (
                    f"The members of {names.get(vid, vid)} could not be read, so what waits on you there is not "
                    f"shown.")}]))
            continue
        if here.vsb is not None and me in here.ids:
            parts.append(_in_entity(vid, str(names.get(vid, vid)), me, here))
    if platform_org.person_refusal(user) is None:
        parts.append(_part("assignments of Workstation", "Workstation's own assignments", "one waiting on you",
                           lambda: _assignments_of(platform_org.PLATFORM, "Workstation", me, platform_org.Here(me),
                                                   WHERE["platform_work"])))
    return _both(*parts)


def _notices(user: Any) -> Got:
    """A notice in the person's own file whose kind asks for an acknowledgement they have not given."""
    from agentic_core import holds, notifications as nt
    from agentic_core.auth import core, owner_ids
    if not auth_enabled() or not isinstance(user, dict) or not _a_person(user) or core.is_child_account(user) \
            or not holds.is_open("H45", user):
        return [], []
    me = owner_ids.account_id_of(user)
    return _part("notifications", "Your notifications", "one that asks for your acknowledgement", lambda: [
        _item("notice", "acknowledge", n["notice_id"], "your acknowledgement of a notice", nt.text_of(n)[:160],
              WHERE["notice"], n.get("generated_at"))
        for n in nt._read(me)["notices"] if n.get("state") in ("stored", "delivered", "read")
        and (nt.KINDS.get(n.get("kind")) or {}).get("asks_ack")] if me else [])


# ── 5. the books ──────────────────────────────────────────────────────────────────────────────────────────────────
def _sole_trader(user: Any) -> Got:
    """The entries of the sole trader's ledger with no category yet, to the one the pack answers (its own gates)."""
    from fastapi import HTTPException

    from agentic_core.api import sole_trader as ST
    if not _a_person(user):
        return [], []
    try:
        ST.pack_gate(user)                              # served on this machine at all
    except HTTPException:
        return [], []
    if auth_enabled() and not (isinstance(user, dict) and user.get("role") == "admin"):   # pack_owner's rule
        return [], []

    def read():
        n = ST._view(ST._read())["counts"]["waiting"]
        return [{**_item("sole_trader", "categorise", "ledger", "a category for each entry that has none",
                         "the sole trader's ledger", WHERE["sole_trader"]),
                 "said": f"{n} entr{'ies wait' if n != 1 else 'y waits'}"}] if n else []
    return _part("sole trader's ledger", "The sole trader's ledger", "an entry waiting for its category", read)


def _invoices(user: Any, owners: Dict[str, Any], names: Dict[str, Any], theirs: Callable[[Any, Any], bool]) -> Got:
    """A draft invoice, to the owner of the entity that drew it up, who approves it."""
    from agentic_core.economy import invoices
    if not _a_person(user):
        return [], []
    return _part("invoices", "The invoices", "a draft waiting for your approval", lambda: [
        _item("invoice", "approval", i["invoice_id"], "your approval of this draft invoice, or a change to it",
              names.get(i["issuer_vsb"], i["issuer_vsb"]), WHERE["invoice"], i.get("raised_at"), ref=i["invoice_id"])
        for i in invoices._read()["invoices"].values()
        if i.get("state") == "draft" and i.get("issuer_vsb") in owners and theirs(user, owners[i["issuer_vsb"]])])


# ── 6. a migration ────────────────────────────────────────────────────────────────────────────────────────────────
def _migrations(user: Any) -> Got:
    """What a mandate's representative decides, for each mandate this person represents now (migration/centre.py mine)."""
    from agentic_core import holds
    from agentic_core.migration import centre as CC, crosswalk as XW, reconcile as RC, staging as ST
    if not auth_enabled() or not _a_person(user) or not holds.is_open("H66", user):
        return [], []

    def one(mid):
        def item(kind, wid, what, since=""):
            return _item("migration", kind, f"{mid}-{wid}", what, f"the migration {mid[:8]}", WHERE["migration"], since,
                         ref=wid)

        def uploads():
            doc = ST._read(mid)
            out = [item("release", i, "a held upload: release it on an approval, or leave it held", it.get("landed_at"))
                   for i, it in doc["items"].items() if it.get("zone") == "quarantine" and not it.get("erased")
                   and it.get("verdict") not in ("pass", "refused")]
            n = len(doc["exceptions"])
            return out + ([{**item("exception", "records", "the records the migration could not take further"),
                            "said": f"{n} record{'s wait' if n != 1 else ' waits'}"}] if n else [])
        return (("uploads", uploads),
                ("mapping", lambda: [item("exception", x["exception_id"], "which record this one is", x.get("at"))
                                     for x in XW.exceptions(mid, user) if x.get("state") == "open"]),
                ("reconciliation", lambda: [item("match", p["proposal_id"], "whether a proposed match is right",
                                                 p.get("made_at")) for p in RC.proposals(mid, user)
                                            if not p.get("final")]),
                ("approvals", lambda: [item("approval", a["id"], "your decision on a step of the migration")
                                       for a in CC.pending(mid, user) if a.get("yours")]))     # G164 - a cutover or going live too
    try:
        mids = [m["mandate_id"] for m in CC.mine(user)["mandates"] if m.get("state") != "revoked"]
    except Exception as e:                              # noqa: BLE001 - said, never taken for no mandate
        return [], [{"store": "migrations", "said": UNREADABLE.format(
            what="The migration mandates", why=type(e).__name__, lost="what waits on you as a representative")}]
    return _both(*(_part(f"{store} of the migration {mid[:8]}", f"The {store} of the migration {mid[:8]}",
                         "one waiting for you", read) for mid in mids for store, read in one(mid)))


# ── 7. the platform's own work ────────────────────────────────────────────────────────────────────────────────────
def _commissions(user: Any) -> Got:
    """A commission delivered, or held for a person: to whoever its own rules let end it (commissions.may_end)."""
    from agentic_core.api import commissions as CM
    if not _a_person(user):
        return [], []

    def read():
        out = []
        for c in CM.read_all()["commissions"].values():
            if not isinstance(c, dict) or c.get("state") not in ("delivered", CM.HELD) or not CM.may_end(c, user):
                continue
            last = next((h for h in reversed(c.get("history") or []) if isinstance(h, dict)
                         and h.get("to") == c["state"]), {})
            out.append(_item("commission", "end", c["id"], (
                "your decision on delivered work: say it is verified, or that it failed" if c["state"] == "delivered"
                else "your answer to the loop's proposal to end this work: accept it or decline it"),
                str((c.get("need") or {}).get("what") or c["id"])[:120], WHERE["commission"], last.get("at"),
                ref=c["id"]))
        return out
    return _part("commissions", "The commission store", "one waiting for you to end it", read)


def _accessibility(user: Any) -> Got:
    """G185 (FU-3514) - each barrier reported or format asked for and not yet answered, to an administrator. Its number is
    its only name here: the words, and any way to reply, are read on the page."""
    from agentic_core.api import accessibility as AX
    from agentic_core.auth import child_accounts as ca
    if not _a_person(user) or (auth_enabled() and not (isinstance(user, dict) and user.get("role") == "admin")):
        return [], []
    return _part("accessibility reports", "The accessibility reports", "a barrier someone reported", lambda: [
        _item("accessibility", "barrier", r["id"], "an answer to a barrier someone reported" if r.get("about") == AX.BARRIER
              else "an answer to someone who asked for another format", "the platform's pages", WHERE["accessibility"],
              r.get("left_at"), ref=r["id"]) for r in AX.kept_reports() if r.get("state") != AX.ANSWERED
        #  G194: a child's is the safeguarding lead's; while none is known an administrator is told that it waits
        and (not r.get("from_a_child") or ca.may_read_queue(user) or not ca.lead_known())])


def _operations(user: Any) -> Got:
    """The platform's open alerts nobody acknowledged and its open incidents, to an administrator the operations reads
    open for. An entity's incident is left out: reading one is its owner's consent, and each read is logged."""
    from agentic_core import holds
    from agentic_core.ops import alerts, federation, incidents
    if not _a_person(user) or (auth_enabled() and not (isinstance(user, dict) and user.get("role") == "admin"
                                                       and holds.is_open("H40", user))):
        return [], []
    now = datetime.now(timezone.utc)

    def quiet(a):
        t = _when(a["suppressed_until"]) if a.get("suppressed_until") else None
        return t is not None and t > now
    return _both(
        _part("alerts", "The platform's alerts", "one nobody has acknowledged", lambda: [
            _item("alert", "operate", a["id"], "an administrator's acknowledgement of an alert", a.get("title"),
                  WHERE["ops"], a.get("generated_at"), ref=a["id"])
            for a in alerts.read_doc()["alerts"] if alerts.is_open(a) and not a.get("acknowledged_at")
            and not a.get("synthetic_record") and not quiet(a)]),
        _part("incidents", "The platform's incidents", "an open one", lambda: [
            _item("incident", "operate", i["id"], f"a person's next step on an incident ({i['state'].replace('_', ' ')})",
                  i.get("service"), WHERE["ops"], i.get("state_since") or i.get("opened_at"), ref=i["id"])
            for i in federation.platform_only(incidents.read_doc()["incidents"])
            if i.get("state") in incidents.OPEN_STATES and not i.get("made_up")]))
