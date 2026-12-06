"""THE HOLDS REGISTER, read by every hold (W1950, P6.20; the Owner's ruling of 28 Nov 2026 ~22:20 UK).

Every feature built and held from the public is a row of docs/HOLDS_REGISTER.json (H01-H25): what it holds, the round
that built it, the site that holds it, what releases it to the public, and whether it opens for the Owner's review
accounts. is_open(hold_id, user) is the one check a held site asks beside its own public conditions: True only for a
signed-in account the Owner's command made (agentic_core/auth/review_accounts.py; its kind "owner-review" or
"reviewer", read from the users store, never from the request), for a row that says it opens for review accounts, and
only once the use is counted (once per account, hold and day). For every other account, and with sign-in off, it is
False, so each hold answers exactly as before. A row whose opens_for_review_accounts is false (H10, sign-in with an
outside identity provider, comes before any account is known; H25, real money, is a tree switch) never opens here.
Review 2 - H10 and H25 never open whatever the register file says (NEVER_OPENS: it can be edited by hand on the
machine), and a register that cannot be read whole opens nothing (the gate answers 423, as for everyone else).

is_open opens a HOLD only. It is never asked by an approval step: a scholar's approval, a teacher's review of a score,
a qualified person's review of a clinical score, a person's approval of a payment record and the Owner's dated
releases are each decided where they are, by whom they are, as before; a review account sees what is held behind
them, marked as such, and its records are marked and left out of totals (core.review_mark, core.is_review_record).
"""
from __future__ import annotations

import json
import os
import pathlib
import time

REGISTER = pathlib.Path(__file__).resolve().parents[1] / "docs" / "HOLDS_REGISTER.json"
BAND = "Review access: not released to the public"
#  review 2 - never opened here, whatever the register file says (it can be edited by hand on the machine): sign-in with
#  an outside identity provider comes before any account is known, and real money is a tree switch
NEVER_OPENS = ("H10", "H25")
HELD_TEXT = "built, held from the public, ON for review-access accounts"
#  W2702 (the Owner's rulings of 5 Dec 2026: "no religious features should be held back until they're reviewed, instead
#  they should be delivered and added to a list of items for scholar to review before product is released to public";
#  "I want a finished complete product which can reviewed and demonstrated before its released to public") - DELIVERED
#  FOR REVIEW. A built row (NEVER_OPENS apart) now also opens for the administrator signed in (the Owner), and with
#  sign-in off on a machine that is not a production deployment (ENVIRONMENT production or prod: there it opens nothing,
#  fail closed). A row marked "delivery": "religious" (DELIVERY_RELIGIOUS; set by its `what`) opens for every signed-in
#  account on this install while self-serve sign-up is off (the Owner and the review accounts), never for a child's
#  account, and never for a row whose `what` or site names children, a recording, live sessions, real money or an outside
#  identity (STAYS_HELD_WORDS: such a row stays held whatever the register says). Nothing opens to the public: a hold is
#  released only with the Owner's dated release AND every item of the two lists signed off (release_gate): the scholar
#  review list (docs/SCHOLAR_REVIEW_LIST.json, each religious delivery) and the list before public release
#  (docs/BEFORE_PUBLIC_RELEASE.json, every other hold's public condition). A review account's use is counted as before.
DELIVERY_RELIGIOUS = "religious"
DELIVERED_TEXT = ("built, delivered for review: ON for every signed-in account on this install while sign-up is closed, "
                  "and with sign-in off on a machine that is not production; a scholar reviews it before public release")
DELIVERED_RELIGIOUS = "Delivered for review: a scholar reviews this before it is released to the public."
DELIVERED = "Delivered for review: not yet released to the public."
SCHOLAR_LIST = REGISTER.parent / "SCHOLAR_REVIEW_LIST.json"
RELEASE_LIST = REGISTER.parent / "BEFORE_PUBLIC_RELEASE.json"
AWAITING_SCHOLAR = "awaiting scholar"
AWAITING = "open"
SIGNED_OFF = "signed off"
STAYS_HELD_WORDS = ("child", "recording", "live session", "real money", "outside identity", "guardian")
PRODUCTION = ("production", "prod")
#  review 1 (W2702) - the only ENVIRONMENT words that name a machine that is NOT a production deployment. Any other value
#  (staging, live, prd, a typo, or set but blank) is read as production with sign-in off: it opens nothing (fail closed).
#  Unset is development, as agentic_core/config.py reads it (the Owner's own machine, the tests).
NOT_PRODUCTION = ("development", "dev", "local", "test", "testing")
GATE_REFUSED = ("Public release is refused: {n} item(s) of the lists before public release are not signed off, and "
                "{m} hold(s) have no item on either list.")
GATE_UNREAD = "Public release is refused: the holds register or a list before public release could not be read whole."
GATE_CLEAR = "Every item of the lists before public release is signed off; each hold still waits for the Owner's dated release."
GATE_BASIS = ("agentic_core/holds.py release_gate over docs/SCHOLAR_REVIEW_LIST.json, docs/BEFORE_PUBLIC_RELEASE.json and "
              "docs/HOLDS_REGISTER.json, read whole; a hold is released only with its released_on and nothing open here")


def on_production() -> bool:
    """W2702 - a production deployment (read at each call): sign-in off opens nothing. Review 1: ENVIRONMENT production
    or prod in any case or spacing, and any value but the development words (NOT_PRODUCTION), is production; unset is not."""
    raw = os.getenv("ENVIRONMENT")
    if raw is None:
        return False
    env = raw.strip().lower()
    return env in PRODUCTION or env not in NOT_PRODUCTION


def stays_held(r) -> bool:
    """Review 1 (W2702) - a row for or about children, a recording, live sessions, real money, an outside identity or a
    guardian (its `what`), or asked at a children's site: it opens for the Owner's review accounts only, as before W2702
    (never for the administrator by role, never with sign-in off, never as a religious delivery). A row not read as a
    dict stays held."""
    if not isinstance(r, dict):
        return True
    what = str(r.get("what") or "").lower()
    site = r.get("site") if isinstance(r.get("site"), dict) else {}
    where = f"{site.get('file') or ''} {site.get('asked_by') or ''}".lower()
    return any(w in what for w in STAYS_HELD_WORDS) or "children" in where


def religious_delivery(r) -> bool:
    """W2702 - whether a row is delivered for review as religious content: marked so, and naming no child, recording,
    live session, real money or outside identity in its `what` and no children's site (those stay held)."""
    if not isinstance(r, dict) or r.get("delivery") != DELIVERY_RELIGIOUS:
        return False
    return not stays_held(r)


#  W2702 review 1 (the coordinator's note) - a religious delivery whose site decides only for a signed-in account (the
#  AI's Qur'an quoting gate, found by its site's file): with sign-in off no account is signed in, so its floor applies
SIGNED_IN_ONLY_SITES = ("agentic_core/ai/quran_arabic_gate.py",)
DELIVERED_TEXT_SIGNED_IN = ("built, delivered for review: ON for every signed-in account on this install while sign-up is "
                            "closed; with sign-in off no account is signed in, so the Arabic floor applies (no Qur'an "
                            "Arabic is quoted by reference); a scholar reviews it before public release")


def held_text_for(r) -> str:
    """W2702 - the register's held_text a row carries: DELIVERED_TEXT for a religious delivery (DELIVERED_TEXT_SIGNED_IN
    where its site decides for a signed-in account only), else HELD_TEXT."""
    if not religious_delivery(r):
        return HELD_TEXT
    site = r.get("site") if isinstance(r.get("site"), dict) else {}
    return DELIVERED_TEXT_SIGNED_IN if site.get("file") in SIGNED_IN_ONLY_SITES else DELIVERED_TEXT


def delivered_line(hold_id: str) -> str:
    """W2702 - the one plain line a delivered feature's page says (the scholar's wording for a religious delivery)."""
    try:
        return DELIVERED_RELIGIOUS if religious_delivery(row(hold_id)) else DELIVERED
    except Exception:                       # noqa: BLE001 - the plain line, never a claim the register did not make
        return DELIVERED


#  W2702 (FU-2267 folded in) - THE INSTALL'S SIGN-IN-OFF IDENTITY. A delivered site that keeps a record (tracks and
#  completion, lessons and explanation requests, the memory palace, memorisation extras, device features, recitation
#  scoring, the personal challenge, the appearance switch) asks for a person. With sign-in off on a machine that is not
#  a production deployment, that person is the install's own owner - the owner a record carries while sign-in is off
#  (agentic_core.config.single_user_owner: WORKSTATION_OWNER_ID, else the role word) - marked SIGN_IN_OFF, never a
#  made-up person. With sign-in on it is the signed-in account (or nobody); on production with sign-in off, nobody.
SIGN_IN_OFF = "sign_in_off"


def install_person(user):
    """W2702 - the person a delivered site keeps its record under (see SIGN_IN_OFF's words)."""
    if isinstance(user, dict):
        return user
    from agentic_core.auth import core
    if core.auth_enabled() or on_production():
        return None
    from agentic_core.config import single_user_owner
    oid = str(single_user_owner()["owner_id"])
    return {"username": oid, "user_id": oid, "role": "user", SIGN_IN_OFF: True}


def _signed_in_account(user):
    """W2702 - the users store's account for a signed-in caller (name and id matching, not revoked, not suspended, its
    guardian's access not ended, not a child's, not an AI tester's), or None. Sign-in off: None."""
    from agentic_core.auth import core
    if not isinstance(user, dict) or not core.auth_enabled():
        return None
    name, uid = user.get("username"), user.get("user_id")
    if not isinstance(name, str) or not name or not isinstance(uid, str) or not uid:
        return None
    acct = core._get_user(name)
    if not isinstance(acct, dict) or acct.get("user_id") != uid or core.access_revoked(acct) or core.is_suspended(acct):
        return None
    if core.guardian_refusal(acct, core._get_user) or core.is_child_account(user) or core.is_child_account(acct):
        return None
    from agentic_core.auth import testers
    if testers.is_synthetic(acct):          # an AI tester's made-up account sees nothing held
        return None
    return acct


def _items(path) -> list:
    d = json.loads(path.read_text(encoding="utf-8"))
    items = d["items"]
    if not isinstance(items, list) or not all(isinstance(i, dict) and isinstance(i.get("what"), str)
                                              and isinstance(i.get("status"), str) for i in items):
        raise ValueError(f"{path.name} is not a list of items")
    return items


def release_gate() -> dict:
    """W2702 - the lists before public release and whether public release is refused: refused while any item is not
    signed off, while a hold has no item on either list, and whenever a list or the register cannot be read whole."""
    out = {"scholar_review": [], "before_public_release": [], "open": None, "not_listed": [], "refused": True,
           "said": GATE_UNREAD, "basis": GATE_BASIS}
    try:
        table, scholar, other = rows(), _items(SCHOLAR_LIST), _items(RELEASE_LIST)
    except Exception:                       # noqa: BLE001 - a list not read whole refuses public release
        return out
    listed = {i["what"] for i in scholar + other}
    #  review 2 - a religious delivery is listed only on the scholar review list (moved by hand to the other list, it
    #  is not listed: the scholar's review cannot be skipped by editing a file)
    on_scholar = {i["what"] for i in scholar}
    missing = sorted(str(r.get("what")) for r in table.values() if isinstance(r, dict) and (
        r.get("what") not in listed or (religious_delivery(r) and r.get("what") not in on_scholar)))
    still = [i for i in scholar + other if i["status"] != SIGNED_OFF]
    refused = bool(still or missing)
    out.update(scholar_review=scholar, before_public_release=other, open=len(still), not_listed=missing,
               refused=refused, said=GATE_REFUSED.format(n=len(still), m=len(missing)) if refused else GATE_CLEAR)
    return out




def rows() -> dict:
    """The register's rows by id. A register that cannot be read whole raises: no hold is ever opened from it."""
    d = json.loads(REGISTER.read_text(encoding="utf-8"))
    return {r["id"]: r for r in d["holds"]}


def row(hold_id: str) -> dict:
    """One row; a hold id the register does not hold raises KeyError (a site naming no row is a defect)."""
    return rows()[hold_id]


def released(hold_id: str) -> bool:
    """Whether the Owner's dated release of this hold to the public is in its row (none is, in this tree)."""
    on = row(hold_id).get("released_on")
    if not (isinstance(on, str) and len(on) == 10 and on <= time.strftime("%Y-%m-%d", time.gmtime())):
        return False
    #  W2702 - and nothing open on the lists before public release (the scholar's review of every religious item, every
    #  other hold's public condition); a list not read whole releases nothing
    return release_gate()["refused"] is False


def review_opened() -> list:
    """The built rows a review account sees opened, for the log."""
    try:
        return sorted(k for k, r in rows().items() if r.get("built") and r.get("opens_for_review_accounts"))
    except Exception:                       # noqa: BLE001 - the log line says the register was not read
        return ["the holds register could not be read"]


def is_open(hold_id: str, user) -> bool:
    """Whether this hold opens for this account: a review account (counted), and from W2702 the administrator signed
    in, sign-in off on a machine that is not production, and a religious delivery for the install's signed-in accounts
    (see the module's words and DELIVERY_RELIGIOUS's)."""
    try:
        table = rows()
    except Exception:                       # noqa: BLE001 - review 2: a register not read whole opens nothing (423)
        return False
    r = table[hold_id]                      # a hold id the register does not hold raises KeyError: a site's defect
    if hold_id in NEVER_OPENS or not isinstance(r, dict) or r.get("opens_for_review_accounts") is not True:
        return False
    from agentic_core.auth import core
    if not core.auth_enabled():
        #  W2702 - sign-in off (the Owner's own machine): a built hold opens, never on a production deployment
        #  review 1: a row about children, a recording or live sessions (stays_held) opens for review accounts only
        return (r.get("built") is True and not stays_held(r) and not on_production()
                and not core.is_child_account(user))
    kind = core.review_account_kind(user)
    if kind is None:
        #  W2702 - the administrator (the Owner) sees every built hold; any other signed-in account of this install a
        #  religious delivery only, and only while self-serve sign-up is off (never the public)
        acct = _signed_in_account(user)
        if acct is None or r.get("built") is not True:
            return False
        if acct.get("role") == "admin":
            return not stays_held(r)        # review 1: children, recordings, live sessions: review accounts only
        #  review 1: an account made by self-serve sign-up (marked so at signup) is the public's, whenever it was made
        return (religious_delivery(r) and not core.self_serve_signup_enabled()
                and acct.get(core.SELF_SERVE_MARK) is not True)
    try:
        from agentic_core.auth import review_accounts
        review_accounts.record_use(user, hold_id, kind)
    except Exception:                       # noqa: BLE001 - a use that cannot be counted opens nothing
        return False
    return True
