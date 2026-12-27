"""THE OWNER'S STANDING ORDER FOR THEIR ORGANISATION'S DUTIES (G145, P18.4 clause 1; row FU-3154's clause 1).

G110b files each active role's due duty on the beat while the Owner's switch auto_role_duties is on, and a person opened
each by hand: one click a duty, so no role's duty reached "delivered" on its own cadence. Here the scope's owner - an
entity's own owner; an administrator for Workstation's own organisation - decides ONCE, in person, that this
organisation's standing duties may be opened as they are filed. It is the person's decision, never the beat's:

    GIVEN BY A PERSON at their own session (person_refusal: an issued key, a machine, a loop principal, a service
        identity, a job running as one and an AI tester's account are refused), typing the scope's id back, for at most
        MAX_DAYS days; none is given by default, and WITHDRAWN by the same person's act at any time.
    IT COVERS the standing duties of the catalogue AS THEY READ WHEN IT WAS GIVEN (terms: a digest per duty of what is
        done, what it delivers, its criterion, its capabilities and its review seat), within role_duties.DUTY_BUDGET:
        of the roles ACTIVE when it was given: the duty of a role made active since, and a duty added or reworded
        since, waits for a person until the owner gives the order again (G169), as does every other assignment (work a member assigns, a hub
        work-order, an IVVA finding).
    IT IS READ AGAIN every time: when the beat opens a duty, at the job's claim and just before the job runs - expired,
        withdrawn, or its giver no longer the owner, their access revoked or their account suspended, and nothing is
        opened or run on it. AND ONCE MORE BEFORE ANYTHING IS DELIVERED (role_run.order_refusal), with the switch.
    IT ACCEPTS NOTHING: a delivered draft waits for the named person's check (assignments.check), always.

Both of the Owner's switches still stand before it: auto_role_duties (nothing is filed or opened while it is off, and
work already opened on an order is not claimed: jobs.claim) and auto_entity_commission (nothing queued runs while it is
off); both ship OFF.

IT IS SEALED (review 1): a keyed digest, by the server's own secret, over the organisation, the giver, the dates, the state
and the terms. An order edited in its file (a later date, another duty, a withdrawn one made to stand), or copied to
another organisation, stands no longer (a withdrawn or replaced one loses its seal); nor does one dated past MAX_DAYS
from today, whatever its seal. A new secret ends every order.

THE WHOLE FILE PUT BACK (G164; FU-3074's one call, agentic_core/interop/witness.py whole()): each write raises the file's
revision by one, and a file of an earlier revision, of another content at the same one, or taken away, is not read: no
order stands on it, and giving or withdrawing one answers 503. While the platform runs this needs no setting; a file put
back while it was stopped is seen only with INTEROP_WITNESS_DIR on another disk (docs/DEPLOYMENT.md), and without it such
an order still ends on its date.

THE STORE: org/{vsb_id}/standing_order.json - the order now and those before it: its id, the giver's account id, when it
was given, until when, the terms, when it was withdrawn. The erasure's hook "org_g17" takes the account id out, and an
order whose giver is erased opens nothing.
"""
from __future__ import annotations

import contextlib
import datetime
import hashlib
import hmac
import json
import pathlib
import time
import uuid
from typing import Any, Dict, List, Optional

MAX_DAYS = 92
SEALED = ("order_id", "state", "by", "at", "until", "terms")
KEPT = 50
ERASED = "an erased account"
NOT_A_PERSON = ("A standing order is given and withdrawn by the organisation's owner, a person at their own session: "
                "never a machine, an issued key, a loop principal, a service identity or an AI tester's account. "
                "Nothing was written.")
NOT_OWNER = "Only the organisation's owner, a person, gives or withdraws its standing order. Nothing was written."
TYPED = "Type the organisation's id back to confirm: what was typed is not it. Nothing was written."
SAID_NONE = ("no standing order is given: each duty filed waits for the organisation's owner to open it by hand")
SAID_LIVE = ("the organisation's owner gave a standing order in person: the beat opens each standing duty it covers as "
             "it files it, until {until}; the duty of a role made active since, a duty reworded since, and all other work, waits for a person; nothing is "
             "accepted by it")


SAID_UNREAD = ("the standing order's record could not be read whole, or an older copy of it was put back, so no order "
               "stands: each duty filed waits for the organisation's owner to open it by hand")


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _today() -> datetime.date:
    return datetime.datetime.now(datetime.timezone.utc).date()


def _path(vsb_id: str) -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path("org", vsb_id, "standing_order.json"))


def _read(vsb_id: str) -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    from agentic_core.interop import witness
    path = _path(vsb_id)
    try:
        doc = witness.whole(path, lambda: read_json_strict(path, lambda: {"orders": []}, expect=dict))
    except witness.Broken as e:                         # an older copy put back, or its witness not read: never an order
        raise StoreUnavailable(path, str(e)) from None
    if not isinstance(doc.get("orders"), list):
        raise StoreUnavailable(path, "it holds no list of orders")
    return doc


def _write(vsb_id: str, doc: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    _path(vsb_id).parent.mkdir(parents=True, exist_ok=True)
    doc["revision"] = doc.get("revision", 0) + 1
    atomic_write_json(_path(vsb_id), doc)
    _read(vsb_id)                                       # the witness moves on with the write


NOT_CONFIRMED = ("the order was written and could not be confirmed, so it was taken back: no standing order is given. Give "
                 "it again once its record can be read")
NOT_TAKEN_BACK = ("the order was written, and could be neither confirmed nor taken back: nothing is opened on it now, and it "
                  "may stand once its record can be read. Read this page again then, and withdraw it if you do not want it")
NOT_WRITTEN = ("the record could not be written ({why}), so nothing was changed: {stands}")


def _changed(vsb_id: str, doc: Dict[str, Any], before: Optional[Dict[str, Any]]) -> None:
    """G164 review 2 - the write, and what is said when the disk refuses it: a full disk leaves the order as it was, and
    says which way that is."""
    try:
        _write(vsb_id, doc)
    except OSError as e:
        raise Refused(503, NOT_WRITTEN.format(why=type(e).__name__, stands=(
            f"the standing order given on {before.get('at')} still stands until {before.get('until')}" if before else
            "no standing order stands"))) from None


def _seal(vsb_id: str, o: Dict[str, Any]) -> str:
    """The keyed digest of an order as its giver gave it, for this organisation alone."""
    from agentic_core.auth import core
    said = json.dumps([str(vsb_id), *(o.get(k) for k in SEALED)], sort_keys=True)
    return hmac.new(b"g145-standing-order:" + core._JWT_SECRET.encode("utf-8"), said.encode("utf-8"),
                    hashlib.sha256).hexdigest()


def duty_digest(d: Dict[str, Any]) -> str:
    """The digest of a duty as its catalogue record reads: a reworded duty is another duty."""
    return hashlib.sha256(json.dumps([d.get("duty"), d.get("output"), d.get("acceptance"), list(d.get("uses") or []),
                                      d.get("review_seat")], sort_keys=True).encode()).hexdigest()


def terms(catalogue: Optional[List[Dict[str, Any]]] = None) -> Dict[str, str]:
    from agentic_core.org import design, role_duties
    return {d["key"]: duty_digest(d) for s in (catalogue or design.catalogue_now()) for d in role_duties.recurring(s)}


def terms_given(vsb_id: str) -> Dict[str, str]:
    """G169 - the terms an order is given on: the duties of the roles active NOW. A latent role's duty is not in them, so
    one the loop proposes and a person later makes active runs on no order given before."""
    from agentic_core.org import platform_org, role_run
    states = role_run.role_states(platform_org.scope_record(vsb_id))
    return {k: d for k, d in terms().items() if states.get(k.split("#")[0]) == role_run.ACTIVE}


def person_refusal(user: Any) -> Optional[str]:
    """Why this caller may not give or withdraw an order (never a person's own act), or None."""
    from agentic_core.auth import owner_ids, testers
    from agentic_core.org import design
    if owner_ids.person_refusal(user) or not testers.counts_as_decision(user) or design.is_machine(user):
        return NOT_A_PERSON
    return None


def give(vsb_id: str, me: str, here, user: Any, typed: Any, days: int) -> Dict[str, Any]:
    """The owner's act: one live order, replacing the one before (kept, withdrawn)."""
    from agentic_core.config import StoreUnavailable, store_lock
    if person_refusal(user):
        raise Refused(403, NOT_A_PERSON)
    if not me or me != here.owner_id:
        raise Refused(403, NOT_OWNER)
    if typed != vsb_id:
        raise Refused(422, TYPED)
    if type(days) is not int or not 1 <= days <= MAX_DAYS:
        raise Refused(422, f"A standing order stands for 1 to {MAX_DAYS} days. Nothing was written.")
    at = _now()
    order = {"order_id": f"so-{uuid.uuid4().hex[:12]}", "state": "given", "by": me, "at": at,
             "until": (_today() + datetime.timedelta(days=days)).isoformat(), "terms": terms_given(vsb_id), "withdrawn_at": None}
    order["seal"] = _seal(vsb_id, order)
    path = _path(vsb_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(path):
        doc, before = _read(vsb_id), live(vsb_id)
        for o in doc["orders"]:
            if o.get("state") == "given":
                o.update(state="replaced", withdrawn_at=at, seal=None)
        doc["orders"] = (doc["orders"] + [order])[-KEPT:]
        try:
            _changed(vsb_id, doc, before)
        except StoreUnavailable:                        # on the disk, and its witness not moved on: the giver is told none
            order.update(state="not confirmed", withdrawn_at=_now(), seal=None)     # was given, so none may stand later
            try:
                _write(vsb_id, doc)
            except StoreUnavailable:                    # on the disk, taken back: its witness still behind
                pass
            except OSError:
                raise Refused(503, NOT_TAKEN_BACK) from None
            raise Refused(503, NOT_CONFIRMED) from None
    return order


def withdraw(vsb_id: str, me: str, here, user: Any) -> Dict[str, Any]:
    from agentic_core.config import store_lock
    if person_refusal(user):
        raise Refused(403, NOT_A_PERSON)
    if not me or me != here.owner_id:
        raise Refused(403, NOT_OWNER)
    path = _path(vsb_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(path):
        doc, before = _read(vsb_id), live(vsb_id)
        o = next((x for x in doc["orders"] if x.get("state") == "given"), None)
        if o is None:
            raise Refused(409, "No standing order is given for this organisation. Nothing was written.")
        o.update(state="withdrawn", withdrawn_at=_now(), seal=None)
        _changed(vsb_id, doc, before)
    return o


def giver_refusal(vsb_id: str, giver: Any) -> Optional[str]:
    """Why the person who gave the order no longer gives one: read now, from the accounts and the entity's record."""
    from agentic_core.auth import core, owner_ids
    from agentic_core.org import membership, platform_org
    acct = owner_ids.account_by_id(str(giver or "")) if giver else None
    if vsb_id == platform_org.PLATFORM:
        return platform_org.opener_refusal(str(giver or ""))
    if acct is None:
        return "the person who gave the standing order has no account now"
    if core.auth_enabled() and core.access_revoked(acct):
        return "the access of the person who gave the standing order was revoked"
    if core.auth_enabled() and core.is_suspended(acct):  # review 1 of G164 - paused: they could not withdraw it either
        return "the account of the person who gave the standing order is suspended"
    if core.is_child_account(acct):
        return "the person who gave the standing order has a child's account now"
    if membership.members(vsb_id).owner_account != giver:
        return "the person who gave the standing order is not the organisation's owner now"
    return None


def live(vsb_id: str) -> Optional[Dict[str, Any]]:
    """The order that stands NOW, or None (none given, expired, withdrawn, its giver no longer the owner; a store that
    cannot be read gives none)."""
    try:
        if not _path(vsb_id).exists():
            return None
        o = next((x for x in _read(vsb_id)["orders"] if isinstance(x, dict) and x.get("state") == "given"), None)
        if o is None or not hmac.compare_digest(str(o.get("seal") or ""), _seal(vsb_id, o)):
            return None                                 # not as its giver gave it, or not this organisation's
        left = (datetime.date.fromisoformat(str(o.get("until"))) - _today()).days
        if not 0 <= left <= MAX_DAYS or giver_refusal(vsb_id, o.get("by")):
            return None
        return o
    except Exception:                                   # noqa: BLE001 - not read whole: nothing is opened (fail closed)
        return None


def covers(order: Optional[Dict[str, Any]], from_duty: Any, now_terms: Dict[str, str]) -> bool:
    """Whether the order covers this filed duty: the duty as its record reads now is the duty the person decided on."""
    key = from_duty.get("duty_key") if isinstance(from_duty, dict) else None
    want = ((order or {}).get("terms") or {}).get(key)
    return bool(want) and want == now_terms.get(key)


def run_refusal(vsb_id: str, run: Dict[str, Any], from_duty: Any) -> Optional[str]:
    """At the claim and before the run: why work opened on a standing order may not run now, or None. Work a person
    opened by hand names no order."""
    oid = run.get("standing_order")
    if not oid:
        return None
    o = live(vsb_id)
    if o is None or o.get("order_id") != oid:
        return "the standing order the work was opened on no longer stands (withdrawn, replaced or past its date)"
    if o.get("by") != run.get("opened_by") or not covers(o, from_duty, terms()):
        return "the standing order does not cover this duty as its record reads now"
    return None


@contextlib.contextmanager
def held(vsb_id: str):
    """Review 1 of G180 - the locks a standing order ends under, held together: its own (withdrawn, replaced) and the
    accounts' (its giver suspended, their access revoked). What is written on the order is read again and written inside."""
    from agentic_core.auth import core
    from agentic_core.config import store_lock
    path = _path(vsb_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(path), store_lock(core._USER_STORE):
        yield


def shown(vsb_id: str) -> Dict[str, Any]:
    o, none = live(vsb_id), SAID_NONE
    if o is None:
        try:
            _read(vsb_id)
        except Exception:                               # noqa: BLE001 - said as unread, never as "none given"
            none = SAID_UNREAD
    return {"standing": o is not None, "until": (o or {}).get("until"), "given_at": (o or {}).get("at"),
            "covers": len((o or {}).get("terms") or {}), "max_days": MAX_DAYS, "accepts": "nothing",
            "said": SAID_LIVE.format(until=o["until"]) if o else none}


def erase(account_id: str) -> int:
    """The erasure's step: the person's account id taken out of every order they gave (which then opens nothing).
    Review 1 of G164: a file its witness refuses (an older copy put back) no longer refuses every person's erasure. The
    id is taken out of that copy as it stands, its revision left as it was, so it is refused after as before."""
    from agentic_core.config import StoreUnavailable, atomic_write_json, read_json_strict, store_lock
    from agentic_core.org import comms
    if not account_id:
        return 0
    n = 0
    for ent in comms._entities_here():
        path = ent / "standing_order.json"
        if not path.exists():
            continue
        with store_lock(path):
            refused = False
            try:
                doc = _read(path.parent.name)
            except StoreUnavailable:
                refused, doc = True, read_json_strict(path, dict, expect=dict)      # not whole JSON: raised, as before
                if not isinstance(doc.get("orders"), list):
                    raise
            k = 0
            for o in doc["orders"]:
                if isinstance(o, dict) and o.get("by") == account_id:
                    o["by"] = ERASED
                    k += 1
            if k and refused:
                atomic_write_json(path, doc)            # never witnessed, never made current
            elif k:
                _write(path.parent.name, doc)
            n += k
    return n
