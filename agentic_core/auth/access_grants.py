"""THE ADMINISTRATOR'S ACCESS GRANT FOR A CUSTOMER BUSINESS'S RECORDS (W3104, merged round G08 with BM-03's grant path;
P16.33; the Owner's ruling of 6 Dec 2026, about 23:00, OD-B4: built, superseding the 28 November ruling against a
grants system FOR CUSTOMER-BUSINESS ENTITIES ONLY).

A platform administrator who is not a customer entity's owner (or a member holding a seat in it) reaches none of its
records (auth/owner_ids.admin_reach). The only way in is a grant, and every grant is a PERSON'S ACT:

  customer_consent  the administrator ASKS (request()); the entity's OWNER, by account id, at their own signed-in
                    session, CONSENTS or declines (consent()). Up to CONSENT_MOST_DAYS (7) days, from the consent.
                    Read, or read and write, as the customer consents. The grantee never consents to their own grant.
  break_glass       an EMERGENCY a person invokes (break_glass()): READ ONLY, at most BREAK_GLASS_MOST_HOURS (4)
                    hours, the customer ALERTED at once (the alert is kept on the grant and shown in the customer's
                    own view; a notice is also stored in their notification centre when they switched its kind on),
                    and RATIFIED OR REFUSED AFTERWARDS BY THE BOARD on the Board's own path (review 1 of G08: POST
                    /api/v1/board/ratifications/access/{id}, beside Change Control's ratifications, by its rules as
                    W3000 and W2111 left them: an administrator who is a person, on the Owner's direction, never a
                    loop principal or any machine, and never the grantee; ratify()). A refusal ends the access at
                    once. Not ratified within BOARD_DUE_HOURS (72) of its opening it is OVERDUE: so shown to the
                    customer in their view, and to the Owner on the Board's queue and the one list of what waits.
                    With no other Board person the grant stays "not ratified" and is shown so to the customer.

NO MACHINE PATH. Every act here refuses anything but a signed-in person (owner_ids.person_refusal: never a model, a loop
principal, the biobus, an MCP client or an issued key), and refuses with sign-in off (one person owns every entity, so
no grant is made). Nothing here creates, widens or extends a grant for anyone: there is no amend; a grant's basis,
entity, grantee, kinds, operation, starts and expiry, once set, are never changed (the ledger write checks it); a new
grant is a new request and a new consent. W2111's kind customer.access_grant is named in ops/approvals.py's register and
refused there: Change Control is decided by administrators, the grantees' own role, so the customer's consent is
recorded here, on the grant, by the customer's own account.

THE ONE GRANT LEDGER (integration I6, G03): each grant is a record of kind KIND in agentic_core/mcp/grants.py's ledger,
data_path("mcp", "grants.json"); no second grant store. The grantee is its account_id (so the erasure's step there
covers it). Never deleted: revoking, declining or an erasure marks a record.

EVERY ACCESS IS LOGGED AND SHOWN TO THE CUSTOMER. reach() is called by owner_ids.admin_reach on EVERY read and write of
a customer entity's record by a non-owner administrator; it reads the ledger NOW (never cached), so a grant past its
expiry, or revoked, reaches nothing from the next call on. An access it allows is appended to
data_path("access_grant_log.jsonl") (ids only: the instant, the grant, the entity, the grantee's account id, the kind,
the operation and the outcome; never a record's content), once per request and grant and kind; a line that cannot be
written allows nothing. A DENIED attempt by an administrator who holds any grant on the entity (one expired, revoked,
declined, not yet consented, read only, or of another kind) is logged too, with outcome "denied" (review 1 of G08). The
log is APPEND ONLY and HASH CHAINED: each line carries the sha256 of the line before it ("prev"), so a line removed,
changed or reordered is seen by log_check(), and the customer's view says whether the chain is whole; no snapshot
restore puts an older copy back (ops/snapshots.py). The customer's own view (view()) lists the entity's grants, their
alerts and Board state, and every log line."""
from __future__ import annotations

import datetime
import hashlib
import json
import re
import secrets
from typing import Any, Dict, List, Optional

KIND = "customer_access"
BASES = ("customer_consent", "break_glass")
OPS = ("read", "write")
PURPOSES = ("the customer's support request", "an incident on the platform", "the customer's data protection request",
            "a legal obligation of the platform")
RECORD_KINDS = ("entity", "record", "migration_mandate")
CONSENT_MOST_DAYS = 7
BREAK_GLASS_MOST_HOURS = 4
GRANT_ID = re.compile(r"^access-[0-9a-f]{16}\Z")
REASON_MOST = 200
NOTICE_KIND = "customer_access_alert"
NOTICE_TEMPLATE = "Emergency read access to {entity} was opened by an administrator until {until} (grant {grant})"
NOT_REVIEWED = "not ratified by the Board yet"
NO_OTHER_BOARD = "not ratified: there is no other Board person to ratify it"
#  review 1 of G08 - the Board ratifies an emergency access within this many hours of its opening, or it is OVERDUE
#  (shown so to the customer and to the Owner). The Owner may set another window (FU-2641's row asks it with the notice)
BOARD_DUE_HOURS = 72
OVERDUE = "OVERDUE: the Board has not ratified this emergency access by {due}"
DECISIONS = {"ratify": "ratified", "refuse": "refused"}
GENESIS = "0" * 64
#  once set, these fields of a grant never change (no machine path widens or extends a grant)
FIXED = ("id", "kind", "basis", "entity", "account_id", "record_kinds", "op", "purpose", "reason", "requested_at",
         "hours", "review_due_at")
#  FU-2643 (the Owner's ruling of 2026-12-13, verbatim "go wth recommendation") - ON AN ACCOUNT'S ERASURE THE ACCESS
#  LOG KEEPS ITS ACCOUNT ID AS A PSEUDONYMOUS ID and the chain is NOT re-sealed, so the log stays tamper-evident and still
#  shows who accessed what. A line holds LINE_FIELDS only: ids, the instant, the kind, the operation and the outcome;
#  never a name, an email, an IP, words the person typed (the grant's reason stays on the ledger) or a record's content.
#  The grantee is the platform's own opaque account id (a random uuid4, auth/core.py), never a username: an account with
#  no id of its own (a hand-made store's, keyed by its name, owner_ids.NAME_KEYED) asks for no grant and no line is
#  written for it; a name-keyed grantee on a line written before this rule is WITHHELD wherever a line is shown
#  (shown_line), and the erasure's journal line says so, the line itself left as it is.
LINE_FIELDS = ("at", "grant", "basis", "entity", "grantee", "kind", "op", "outcome", "prev")
NOT_OPAQUE = ("refused: an account with no account id of its own (keyed by its name) asks for and uses no grant, so "
              "no name is ever written to the access log")
WITHHELD = "withheld: not an opaque account id"
RULING_2026_12_13 = ("the access grant log (access_grant_log.jsonl) keeps this account's id as a pseudonymous id and "
                     "its hash chain is not re-sealed, by the Owner's ruling of 2026-12-13 (FU-2643); the account "
                     "record that linked the id to a person is erased")


def opaque_id(uid: Any) -> bool:
    """The account's own id as the users store holds it (made a random uuid4 by auth/core.py), never an id keyed by the
    account's name (owner_ids.NAME_KEYED) and never an email."""
    from agentic_core.auth import owner_ids
    return (isinstance(uid, str) and bool(uid.strip()) and not uid.startswith(owner_ids.NAME_KEYED) and "@" not in uid
            and not any(c.isspace() for c in uid))


SET_ONCE = ("starts", "expires_at", "consented_at", "consented_by", "declined_at", "alerted_at", "reviewed_at",
            "reviewed_by", "review_outcome", "review_on_owner_direction", "revoked_at", "revoked_by")


class Refused(ValueError):
    def __init__(self, why: str, status: int = 403):
        super().__init__(why)
        self.status = status


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)


def _stamp(t: datetime.datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(s: Any) -> Optional[datetime.datetime]:
    try:
        return datetime.datetime.strptime(str(s), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        return None


def log_path():
    from agentic_core.config import data_path
    return data_path("access_grant_log.jsonl")


# ── the ledger (I6) ───────────────────────────────────────────────────────────────────────────────────────────────

def _rows() -> List[Dict[str, Any]]:
    from agentic_core.mcp import grants as G
    return G.read()


def grants_of(entity: Optional[str] = None) -> List[Dict[str, Any]]:
    return [r for r in _rows() if r.get("kind") == KIND and (entity is None or r.get("entity") == entity)]


def _change(grant_id: str, fn) -> Dict[str, Any]:
    """Change one grant under the ledger's lock: fn(rec) edits it; FIXED fields may never change and SET_ONCE fields
    only from null; every other record is kept byte for byte."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    from agentic_core.mcp import grants as G
    p = G.ledger_path()
    with store_lock(p):
        rows = read_json_strict(p, list, expect=list)
        hit = [r for r in rows if isinstance(r, dict) and r.get("kind") == KIND and r.get("id") == grant_id]
        if len(hit) != 1:
            raise Refused("no such grant", 404)
        rec = hit[0]
        before = json.loads(json.dumps(rec))
        fn(rec)
        for k in FIXED:
            if rec.get(k) != before.get(k):
                raise Refused("a grant's terms are never changed; a new grant is a new request", 409)
        for k in SET_ONCE:
            if before.get(k) is not None and rec.get(k) != before.get(k):
                raise Refused("a grant's recorded acts are never changed", 409)
        if set(rec) - set(before) - set(SET_ONCE):
            raise Refused("a grant gains no field but its recorded acts", 409)
        atomic_write_json(p, rows)
    return dict(rec)


def _append(rec: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    from agentic_core.mcp import grants as G
    p = G.ledger_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        rows = read_json_strict(p, list, expect=list)
        rows.append(rec)
        atomic_write_json(p, rows)


# ── who may act ───────────────────────────────────────────────────────────────────────────────────────────────────

def _person(user: Any) -> str:
    """The caller's account id when a signed-in person may make this act, else Refused."""
    from agentic_core.auth import owner_ids
    from agentic_core.auth.core import auth_enabled
    if not auth_enabled():
        raise Refused("refused: with sign-in off there is one person, who owns every entity; no grant is made", 409)
    why = owner_ids.person_refusal(user)
    if why:
        raise Refused(why, 403)
    return owner_ids.account_id_of(user)


def _admin(user: Any) -> str:
    uid = _person(user)
    if not opaque_id(uid):
        raise Refused(NOT_OPAQUE, 409)
    if not (isinstance(user, dict) and user.get("role") == "admin"):
        raise Refused("refused: only a platform administrator asks for a grant", 403)
    return uid


def _customer_entity(vsb_id: Any) -> Dict[str, Any]:
    from agentic_core.assurance.entity import valid_id
    from agentic_core.auth import owner_ids
    from agentic_core.org.membership import entity_record
    if not valid_id(vsb_id) or not owner_ids.is_customer_entity(vsb_id):
        raise Refused("no such customer entity", 404)
    ent = entity_record(vsb_id)
    if ent is None:
        raise Refused("no such customer entity", 404)
    return ent


def _owns(user: Any, ent: Dict[str, Any]) -> bool:
    from agentic_core.auth import owner_ids
    return owner_ids.is_owner(user, ent)


def _reason(text: Any) -> str:
    """A screened reason: one line, at most REASON_MOST characters, and no e-mail address, telephone number or web
    address (a reason names why, never a person's details)."""
    s = " ".join(str(text or "").split())
    if not s or len(s) > REASON_MOST:
        raise Refused(f"a reason is one line of 1 to {REASON_MOST} characters", 422)
    if re.search(r"[\w.+-]+@[\w-]+\.[\w.]+|https?://|\+?\d[\d ()-]{8,}\d", s):
        raise Refused("a reason names why, never an address, a number or a link", 422)
    return s


def _kinds(kinds: Any) -> List[str]:
    if not (isinstance(kinds, list) and kinds and all(k in RECORD_KINDS for k in kinds)):
        raise Refused(f"record kinds are some of {', '.join(RECORD_KINDS)}", 422)
    return sorted(set(kinds))


def _purpose(p: Any) -> str:
    if p not in PURPOSES:
        raise Refused("the purpose is one of the fixed list", 422)
    return p


# ── the acts ──────────────────────────────────────────────────────────────────────────────────────────────────────

def request(user: Any, entity: Any, record_kinds: Any, op: Any, purpose: Any, reason: Any, days: Any) -> Dict:
    """An administrator ASKS the customer for access (basis customer_consent). Nothing is reachable until the
    entity's owner consents."""
    uid = _admin(user)
    ent = _customer_entity(entity)
    if _owns(user, ent):
        raise Refused("the entity's owner needs no grant", 409)
    if op not in OPS:
        raise Refused("the operation is read or write", 422)
    if isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= CONSENT_MOST_DAYS:
        raise Refused(f"a consented grant lasts 1 to {CONSENT_MOST_DAYS} days", 422)
    rec = {"id": "access-" + secrets.token_hex(8), "kind": KIND, "basis": "customer_consent", "entity": entity,
           "account_id": uid, "record_kinds": _kinds(record_kinds), "op": op, "purpose": _purpose(purpose),
           "reason": _reason(reason), "requested_at": _stamp(_now()), "hours": days * 24,
           "starts": None, "expires_at": None, "consented_at": None, "consented_by": None, "declined_at": None,
           "revoked_at": None, "revoked_by": None}
    _append(rec)
    return rec


def consent(user: Any, grant_id: Any, yes: bool) -> Dict[str, Any]:
    """The entity's OWNER consents (yes) or declines: their own act, by account id. The grant runs from now for the
    hours asked (at most 7 days)."""
    uid = _person(user)
    if not isinstance(grant_id, str) or not GRANT_ID.match(grant_id):
        raise Refused("no such grant", 404)
    g = next((r for r in grants_of() if r.get("id") == grant_id), None)
    if g is None or g.get("basis") != "customer_consent":
        raise Refused("no such grant", 404)
    ent = _customer_entity(g.get("entity"))
    if not _owns(user, ent):
        raise Refused("no such grant", 404)                  # another person's grant is answered as none
    if g.get("account_id") == uid:
        raise Refused("refused: a grantee never consents to their own grant", 403)
    if g.get("consented_at") or g.get("declined_at") or g.get("revoked_at"):
        raise Refused("this request was answered already", 409)
    now = _now()
    hours = int(g.get("hours") or 0)
    if not 1 <= hours <= CONSENT_MOST_DAYS * 24:
        raise Refused("the grant's length is out of bounds", 409)

    def fn(r):
        if yes is True:
            r["consented_at"], r["consented_by"] = _stamp(now), uid
            r["starts"], r["expires_at"] = _stamp(now), _stamp(now + datetime.timedelta(hours=hours))
        else:
            r["declined_at"] = _stamp(now)
    return _change(grant_id, fn)


def _other_board(grantee: Optional[str]) -> bool:
    """Whether a Board person other than the grantee exists: another administrator's account that is a person."""
    from agentic_core.auth import loop_principals, owner_ids
    try:
        users = owner_ids._users()
    except owner_ids.Unread:
        return False
    for name, a in users.items():
        if (isinstance(a, dict) and a.get("role") == "admin" and not loop_principals.is_loop_principal(a)
                and not a.get("revoked_at") and owner_ids.key_of(a, name) != grantee):
            return True
    return False


def break_glass(user: Any, entity: Any, record_kinds: Any, purpose: Any, reason: Any, hours: Any) -> Dict[str, Any]:
    """An EMERGENCY a person invokes: read only, at most 4 hours, the customer alerted now, the Board's review after."""
    uid = _admin(user)
    ent = _customer_entity(entity)
    if _owns(user, ent):
        raise Refused("the entity's owner needs no grant", 409)
    if isinstance(hours, bool) or not isinstance(hours, int) or not 1 <= hours <= BREAK_GLASS_MOST_HOURS:
        raise Refused(f"an emergency grant lasts 1 to {BREAK_GLASS_MOST_HOURS} hours", 422)
    now = _now()
    rec = {"id": "access-" + secrets.token_hex(8), "kind": KIND, "basis": "break_glass", "entity": entity,
           "account_id": uid, "record_kinds": _kinds(record_kinds), "op": "read", "purpose": _purpose(purpose),
           "reason": _reason(reason), "requested_at": _stamp(now), "hours": hours,
           "starts": _stamp(now), "expires_at": _stamp(now + datetime.timedelta(hours=hours)),
           "alerted_at": _stamp(now), "review_due_at": _stamp(now + datetime.timedelta(hours=BOARD_DUE_HOURS)),
           "reviewed_at": None, "reviewed_by": None, "review_outcome": None, "review_on_owner_direction": None,
           "revoked_at": None, "revoked_by": None}
    _append(rec)
    _alert(ent, rec)
    return rec


def _alert(ent: Dict[str, Any], rec: Dict[str, Any]) -> None:
    """The customer is alerted: the alert is the grant's own alerted_at, shown in their view; a notice is stored too in
    their notification centre, always (G58, FU-2711: the kind is always on and cannot be turned off, the Owner's ruling
    of 2026-12-12; notifications.ALWAYS_ON registers it)."""
    from agentic_core import notifications as nt
    from agentic_core.auth import owner_ids
    try:
        if NOTICE_KIND not in nt.KINDS:
            nt.register(NOTICE_KIND, NOTICE_TEMPLATE, (__name__,), audience="the person",
                        label="Emergency access to your business")
        owner = owner_ids.bound(ent)
        if owner:
            nt.emit(owner, NOTICE_KIND, {"entity": rec["entity"], "until": rec["expires_at"], "grant": rec["id"]},
                    link="/access-grants")
    except Exception:                                    # noqa: BLE001 - the grant's own alert stands either way
        pass


def ratify(user: Any, grant_id: Any, decision: Any, on_owner_direction: Any = False) -> Dict[str, Any]:
    """THE BOARD RATIFIES OR REFUSES AN EMERGENCY ACCESS (review 1 of G08; the Owner's ruling: "a Board review"). Called
    only from the Board's own route (api/board.py, whose router refuses a loop principal and anyone not an
    administrator), by its rules as W3000 and W2111 left them: a person's act (never a model, a loop principal, the
    biobus, an MCP client or an issued key), on the Owner's direction (on_owner_direction: true, as every Board
    ratification), and never by the grantee, whatever the number of administrators (with no other Board person the
    grant stays unratified, and shows so). A refusal ends the access now (revoked by the Board). Recorded once."""
    uid = _admin(user)
    if not isinstance(grant_id, str) or not GRANT_ID.match(grant_id):
        raise Refused("no such grant", 404)
    g = next((r for r in grants_of() if r.get("id") == grant_id), None)
    if g is None or g.get("basis") != "break_glass":
        raise Refused("no such grant", 404)
    if decision not in DECISIONS:
        raise Refused("decision must be 'ratify' or 'refuse'", 422)
    if on_owner_direction is not True:
        raise Refused("A ratification is the Owner's decision, recorded by the Board: resend with "
                      "on_owner_direction: true.", 403)
    if g.get("account_id") == uid:
        raise Refused("refused: the grantee never reviews or ratifies their own emergency access", 403)
    if g.get("reviewed_at"):
        raise Refused("the Board has decided this emergency access already", 409)
    now = _stamp(_now())

    def fn(r):
        r["reviewed_at"], r["reviewed_by"], r["review_outcome"] = now, uid, DECISIONS[decision]
        r["review_on_owner_direction"] = True
        if decision == "refuse" and not r.get("revoked_at"):
            r["revoked_at"], r["revoked_by"] = now, uid
    return _change(grant_id, fn)


def board_queue(user: Any = None) -> List[Dict[str, Any]]:
    """The emergency accesses waiting for the Board's ratification, oldest first, each with its due instant and whether
    it is overdue. Ids, instants and states only (never the reason). `user` given: whether that person may decide it
    (never its grantee)."""
    from agentic_core.auth import owner_ids
    me = owner_ids.account_id_of(user) if isinstance(user, dict) else None
    out = []
    for g in grants_of():
        if g.get("basis") != "break_glass" or g.get("reviewed_at"):
            continue
        out.append({"grant_id": g.get("id"), "entity": g.get("entity"), "grantee": g.get("account_id"),
                    "opened_at": g.get("starts"), "expires_at": g.get("expires_at"),
                    "review_due_at": due_at(g), "overdue": overdue(g), "review": review_state(g),
                    "yours_to_decide": bool(me) and me != g.get("account_id")})
    return sorted(out, key=lambda x: str(x.get("opened_at") or ""))


def due_at(g: Dict[str, Any]) -> Optional[str]:
    """When the Board's ratification of an emergency access falls due: its recorded due instant, never later than
    BOARD_DUE_HOURS after it opened (a record edited by hand to a later one is read at the bound)."""
    if g.get("basis") != "break_glass":
        return None
    st = _parse(g.get("starts")) or _parse(g.get("requested_at"))
    if st is None:
        return None
    bound = st + datetime.timedelta(hours=BOARD_DUE_HOURS)
    rec = _parse(g.get("review_due_at"))
    return _stamp(min(rec, bound) if rec is not None else bound)


def overdue(g: Dict[str, Any], now: Optional[datetime.datetime] = None) -> bool:
    if g.get("basis") != "break_glass" or g.get("reviewed_at"):
        return False
    d = _parse(due_at(g))
    return d is not None and (now or _now()) >= d


def revoke(user: Any, grant_id: Any) -> Dict[str, Any]:
    """The entity's owner, or the grantee, ends a grant now (it only narrows)."""
    uid = _person(user)
    if not isinstance(grant_id, str) or not GRANT_ID.match(grant_id):
        raise Refused("no such grant", 404)
    g = next((r for r in grants_of() if r.get("id") == grant_id), None)
    if g is None:
        raise Refused("no such grant", 404)
    ent = _customer_entity(g.get("entity"))
    if not (_owns(user, ent) or g.get("account_id") == uid):
        raise Refused("no such grant", 404)
    if g.get("revoked_at"):
        return g

    def fn(r):
        r["revoked_at"], r["revoked_by"] = _stamp(_now()), uid
    return _change(grant_id, fn)


# ── at every access ───────────────────────────────────────────────────────────────────────────────────────────────

def current(g: Dict[str, Any], now: Optional[datetime.datetime] = None) -> bool:
    """Whether a grant reaches anything NOW: consented (or a break-glass), not declined or revoked, started and not
    past its expiry, and never longer than its basis allows."""
    now = now or _now()
    if g.get("kind") != KIND or g.get("revoked_at") or g.get("declined_at"):
        return False
    if g.get("basis") == "customer_consent" and not g.get("consented_at"):
        return False
    st, exp = _parse(g.get("starts")), _parse(g.get("expires_at"))
    if st is None or exp is None:
        return False
    most = (datetime.timedelta(days=CONSENT_MOST_DAYS) if g.get("basis") == "customer_consent"
            else datetime.timedelta(hours=BREAK_GLASS_MOST_HOURS) if g.get("basis") == "break_glass" else None)
    if most is None or exp - st > most:
        return False
    return st <= now < exp


def reach(user: Any, vsb_id: str, kind: str, op: str, log_denied: bool = True) -> bool:
    """owner_ids.admin_reach's last step: whether a CURRENT grant lets this administrator make this access now. Read
    from the ledger at this call; a break-glass grant reaches a read only; the access is logged (one line, ids only)
    before True is answered, and a line that cannot be written allows nothing."""
    from agentic_core.auth import owner_ids
    from agentic_core.auth.core import auth_enabled
    if not auth_enabled() or owner_ids.person_refusal(user):
        return False
    uid = owner_ids.account_id_of(user)
    try:
        rows = grants_of(vsb_id)
    except Exception:                                    # noqa: BLE001 - a ledger not read whole grants nothing
        return False
    now = _now()
    held = [g for g in rows if g.get("account_id") == uid]
    for g in held:
        if not current(g, now):
            continue
        if kind not in (g.get("record_kinds") or []) and "record" not in (g.get("record_kinds") or []):
            continue
        if op != "read" and (g.get("basis") == "break_glass" or g.get("op") != "write"):
            continue
        try:
            _log(g, vsb_id, uid, kind, op)
        except Exception:                                # noqa: BLE001 - no unlogged access
            return False
        return True
    #  review 1 of G08 - A DENIED ATTEMPT IS LOGGED TOO, when this administrator holds any grant on the entity (one
    #  expired, revoked, declined, not consented yet, read only or of another kind): the customer sees an attempt made
    #  under a grant that no longer, or never, allowed it. The refusal stands whether or not the line is written.
    #  review 2 of G08 - a listing leaving a row out (log_denied False) made no attempt on that record
    if held and log_denied:
        g = max(held, key=lambda r: str(r.get("requested_at") or ""))
        try:
            _log(g, vsb_id, uid, kind, op, "denied")
        except Exception:                                # noqa: BLE001 - the refusal stands either way
            pass
    return False


def _line_digest(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _last_digest(p) -> str:
    """The sha256 of the log's last line (GENESIS for an empty or absent log)."""
    if not p.exists() or p.stat().st_size == 0:
        return GENESIS
    with open(p, "rb") as f:
        f.seek(0, 2)
        end = f.tell()
        back = min(end, 65536)
        f.seek(end - back)
        tail = f.read().decode("utf-8", errors="replace").rstrip("\r\n").split("\n")[-1].rstrip("\r")
    return _line_digest(tail)


def _log(g: Dict[str, Any], vsb_id: str, uid: str, kind: str, op: str, outcome: str = "allowed") -> None:
    from agentic_core.auth import owner_ids
    from agentic_core.config import store_lock
    if not opaque_id(uid):                               # FU-2643 - no name on a line: an access unlogged is refused
        raise ValueError(NOT_OPAQUE)
    key = (g["id"], vsb_id, kind, op, outcome)
    seen = owner_ids.request_logged()
    if key in seen:
        return
    p = log_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        line = {"at": _stamp(_now()), "grant": g["id"], "basis": g.get("basis"), "entity": vsb_id, "grantee": uid,
                "kind": kind, "op": op, "outcome": outcome, "prev": _last_digest(p)}
        #  newline="\n" (the fix of PR 479's Windows CI): text mode wrote CRLF on Windows, and the next line's "prev"
        #  hashed the line with its CR while log_check hashes it without, so a whole log read as broken
        with open(p, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(line, sort_keys=True) + "\n")
            f.flush()
    seen.add(key)


def log_check() -> Dict[str, Any]:
    """Whether the access log is whole: every line parses and carries the sha256 of the line before it. A line
    removed, changed, inserted or reordered breaks the chain at that line."""
    p = log_path()
    if not p.exists():
        return {"whole": True, "lines": 0, "broken_at": None}
    prev, n = GENESIS, 0
    for n, raw in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1):
        try:
            d = json.loads(raw)
        except ValueError:
            d = None
        if not isinstance(d, dict) or d.get("prev") != prev:
            return {"whole": False, "lines": n, "broken_at": n}
        prev = _line_digest(raw)
    return {"whole": True, "lines": n, "broken_at": None}


def log_lines(entity: Optional[str] = None) -> List[Dict[str, Any]]:
    p = log_path()
    if not p.exists():
        return []
    out = []
    for raw in p.read_text(encoding="utf-8").splitlines():
        try:
            d = json.loads(raw)
        except ValueError:
            continue
        if isinstance(d, dict) and (entity is None or d.get("entity") == entity):
            out.append(d)
    return out


def shown_line(d: Dict[str, Any]) -> Dict[str, Any]:
    """FU-2643 - a log line as shown: its LINE_FIELDS only (no other field a hand-edited line might carry), and a
    grantee that is not an opaque account id (a name-keyed id of a hand-made store, written before the rule above)
    WITHHELD, so an erased person's name is never shown; the line on disk is not changed (the chain is not re-sealed)."""
    out = {k: d.get(k) for k in LINE_FIELDS if k in d}
    if "grantee" in out and not opaque_id(out["grantee"]):
        out["grantee"] = WITHHELD
    return out


def lines_naming(key: Any) -> Dict[str, int]:
    """FU-2643 - the erasure's look at the log (read only; nothing is written): how many lines carry this account's
    key, kept as a pseudonymous id when it is opaque (the Owner's ruling of 2026-12-13) or withheld when shown when it
    is keyed by the name (a line written before the rule)."""
    out = {"pseudonymous": 0, "withheld": 0}
    if not isinstance(key, str) or not key:
        return out
    for d in log_lines():
        if d.get("grantee") == key:
            out["pseudonymous" if opaque_id(key) else "withheld"] += 1
    return out


def review_state(g: Dict[str, Any]) -> Optional[str]:
    if g.get("basis") != "break_glass":
        return None
    if g.get("reviewed_at"):
        return f"{g.get('review_outcome')} by the Board"
    said = NOT_REVIEWED if _other_board(g.get("account_id")) else NO_OTHER_BOARD
    if overdue(g):
        return OVERDUE.format(due=due_at(g)) + f" ({said})"
    return said


def shown(g: Dict[str, Any]) -> Dict[str, Any]:
    out = {k: g.get(k) for k in ("id", "basis", "entity", "record_kinds", "op", "purpose", "reason", "requested_at",
                                 "starts", "expires_at", "consented_at", "declined_at", "alerted_at", "revoked_at",
                                 "reviewed_at", "review_outcome")}
    out["current"] = current(g)
    out["review"] = review_state(g)
    out["review_due_at"] = due_at(g)
    out["review_overdue"] = overdue(g)
    return out


def view(user: Any, entity: Any) -> Dict[str, Any]:
    """THE CUSTOMER'S OWN VIEW: the entity's grants (alerts, review state) and every access logged, for its owner."""
    _person(user)
    ent = _customer_entity(entity)
    if not _owns(user, ent):
        raise Refused("no such customer entity", 404)
    from agentic_core.migration import OPERATOR_SENTENCE
    grants = [shown(g) for g in grants_of(entity)]
    return {"entity": entity, "grants": grants, "accesses": [shown_line(d) for d in log_lines(entity)],
            "log": log_check(),
            "overdue": [x["id"] for x in grants if x.get("review_overdue")], "said": OPERATOR_SENTENCE}


def mine(user: Any) -> Dict[str, Any]:
    """An administrator's own grants and requests, and the emergency accesses waiting for the Board's ratification
    (decided on the Board's route, GET and POST /api/v1/board/ratifications)."""
    uid = _admin(user)
    rows = grants_of()
    return {"mine": [shown(g) for g in rows if g.get("account_id") == uid],
            "to_review": [x for x in board_queue(user) if x["yours_to_decide"]],
            "where": "the Board's ratifications: POST /api/v1/board/ratifications/access/{grant_id}"}
