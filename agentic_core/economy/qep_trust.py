"""QEP'S OWN BOOKS, KEPT AS A TRUST (merged round G56: W1921, P6.11 clauses 1-7; FU-2831; holds H18, H20, H25).

The Owner's rulings of 2026-11-29, in the Owner's words: "I want QEP P6.11 Donations and stewardship, in virtual WST to
be separate to to Workstation ie QEP must act as a trust that has its separate accounting open and transparent"
(about 05:00 UTC) and "QEP must be its own entity treat it as a trust separate to and nested in Workstation with its own
accounting" (about 13:10 UTC).

1. ONE TRUST ENTITY, HOSTED BY THE WORKSTATION (TRUST_ID). It is not a Workstation entity (no record in the entity
   store, no waterfall, no owner share) and it keeps ITS OWN LEDGER (ledger_path(): data_path("qep_trust",
   "ledger.json")), which is never the Workstation's books (agentic_core/economy/ledger.py, one file a VSB) nor the
   shared Capital Fund (agentic_core/api/capital_fund.py). Nothing is posted between them: this ledger takes only its
   own chart (CHART: held, given, spent, granted and charged, each by purpose) and its own sources (SOURCES), and the
   Workstation's ledger refuses a posting sourced from here or made for TRUST_ID (ledger.posting_refusal; G56). The
   Capital Fund takes nothing from QEP and allocates nothing to it (capital_fund.NEVER_JOINS_THE_FUND). A movement
   between the trust and the Workstation is only an approved, purpose-named grant or charge (the ruling of 13:10):
   merged round G70 (FU-2921) builds both in agentic_core/economy/qep_movements.py, the one module that names both
   books (this module still imports neither the Workstation's ledger nor the fund). Here a movement is only proposed
   and listed (MOVEMENTS); its two postings, each naming the other's, are made by a person's approval there.
2. EACH GIFT IS BOOKED TO A PURPOSE AND SPENT ON THAT PURPOSE ALONE. The purposes are the two channels the existing
   routes give through (PURPOSES: Zakat-designated funds, Sponsor-a-Student). A gift posts Dr held:<purpose> /
   Cr given:<purpose>. A spend posts Dr spent:<purpose> / Cr held:<purpose>: the one posting function (_post) refuses a
   posting whose two sides name different purposes, an account outside the chart, a source outside SOURCES, and a
   draw that would take a purpose's held money below zero.
3. A PERSON APPROVES EACH SPEND; NO MACHINE SPENDS. A spend is proposed (nothing moves), then approved by a person
   (the administrator signed in, or the Owner with sign-in off; a loop principal, a machine name or an API key is
   refused) and only then booked. Nothing in the tree calls approve_spend but its route.
4. OPEN AND TRANSPARENT BOOKS, NAMING NO ONE. published() is generated from this ledger and nothing else is typed into
   it: for each CLOSED month (never the current one, so a figure once published never changes), income and spending by
   purpose. A cell is shown only when MIN_COUNT different givers (for income) or MIN_COUNT spends (for spending) stand
   behind it; when a cell is withheld, further cells are withheld with it until what is withheld together also stands
   on MIN_COUNT, so no withheld figure can be worked out by taking the shown ones from a total, and the totals are the
   sums of the cells shown. No donor, giver, learner, account or free text reaches it; a gift's donor reference is not
   kept. A person's own statement (mine()) shows only their own gifts.
5. GOVERNANCE RECORDS LABELLED PROPOSED (H20): the Waqf Endowment Board, the Not-for-Profit Trust, the eight executive
   divisions, the Board of Trustees, the Sharia Supervisory Council, the steering committees and the collaboration
   tiers, each "proposed, not established" until the Owner's dated record says otherwise (record_dated, the Owner's
   command alone). No body or division names a person.
6. VIRTUAL WST ONLY; X13'S REAL-MONEY RAIL BUILT AND HELD (H25). real_money_gift() reads REAL_MONEY_ENABLED (False in
   the tree, never set by a round) and H25's release (never given), and in every case refuses before anything is read,
   kept or posted: no payment provider is connected and nothing connects outward. It never posts to this ledger.
8. MERGED ROUND G70 (P6.11; FU-2919, FU-2920, FU-2923): a contributor's expression of interest BY INVITATION
   (invite(), the Owner's command alone; the invited adult's words kept for the Owner only, erasable by them, held
   under H20); a new gift through P3.23's channel to an entity of QEP's form is REDIRECTED here (give(redirected_from)),
   booked to the channel's purpose and never posted in that entity's Workstation books; and MEASURED IMPACT figures
   (impact(): learners active and courses completed, each closed month, aggregate only, a figure shown only on
   MIN_COUNT learners, never naming one).
7. NO STATUS IS CLAIMED. QEP's trust is how this platform keeps QEP's books apart; it holds no legal registration and
   claims none: forming a legal trust or charity is the Owner's act, after the solicitor (W1921 B4). CLAIM_WORDS is the
   census of the words a claim would use; no text here, no page and no export uses them.

The store is read whole and written whole by replace under its lock (W1517). A giver's account id is a row of the one
erasure journal's table (erase_hook): it is taken out, and the money stays in the books.
"""
from __future__ import annotations

import datetime
import math
import re
import time
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict

from agentic_core.auth.core import get_current_user
from agentic_core.config import StoreUnavailable, atomic_write_json, data_path, read_json_strict, store_lock

TRUST_ID = "qep-trust"
HOLD_GIVING = "H18"
HOLD_GOVERNANCE = "H20"
HOLD_REAL_MONEY = "H25"
CURRENCY = "WST"
MIN_COUNT = 5
AMOUNT_MOST = 1_000_000.0
GIFTS_MOST = 20_000
SPENDS_MOST = 2_000
WHAT_FOR_MOST = 300

PURPOSES = {
    "zakat": {"label": "Zakat-designated funds",
              "said": ("held for the purposes Zakat may be given to; whether a gift discharges anyone's Zakat is a "
                       "religious ruling this platform does not make: ask your own scholar")},
    "sponsor_a_student": {"label": "Sponsor-a-Student",
                          "said": ("held for learners' places; no learner is named or matched to a gift, and the "
                                   "platform is free at the point of use")},
}
#  the channel of the existing routes (POST /api/v1/qep/contribute/<channel>) -> the purpose its gift is booked to
CHANNEL_PURPOSE = {"zakat": "zakat", "sponsor_a_student": "sponsor_a_student"}
#  G70 (FU-2921): granted (a grant from the Workstation, received) and charged (a charge paid to the Workstation, a spend
#  of the purpose), each posted only by a person's approval in agentic_core/economy/qep_movements.py
KINDS = {"held": "asset", "given": "income", "spent": "expense", "granted": "income", "charged": "expense"}
CHART = {f"{k}:{p}": t for p in PURPOSES for k, t in KINDS.items()}
SOURCES = ("trust_gift", "trust_spend", "trust_grant", "trust_charge", "trust_reversal")
MOVEMENT_KINDS = ("grant", "charge")
MOVEMENTS_MOST = 2_000
MOVEMENT_STATES = ("proposed", "approved", "declined")
MOVEMENT_FIELDS = ("movement_id", "kind", "purpose", "amount_wst", "what_for", "state", "proposed_at", "decided_at",
                   "trust_posting_id", "host_posting_id")
#  G70 (FU-2919): a contributor's expression of interest, by invitation only (H20)
INTEREST_WORDS_MOST = 1_000
INVITES_MOST = 500
INTEREST_SAID = ("You were invited by the Owner to say whether you would like to contribute to QEP. What you write is "
                 "kept for the Owner only, is no application and no appointment, and you can erase it at any time. "
                 "QEP's governance bodies are proposed, not established.")
NOT_INVITED = "No invitation of that id is held for this account. Nothing was read or kept."
INTEREST_ADULTS = "An expression of interest is an adult's own: a child's account is never invited. Nothing was kept."
SPEND_STATES = ("proposed", "approved", "declined")

SAID = ("QEP keeps its own books as a trust, hosted by the Workstation: its own ledger, never the Workstation's books "
        "or the shared Capital Fund. Each gift is booked to its purpose and spent on that purpose alone, a person "
        "approving each spend. Virtual WST only: no real money is taken, held or paid.")
NO_STATUS = ("QEP's trust is how this platform keeps QEP's books apart. It holds no legal registration and claims none: "
             "forming a legal trust or charity is the Owner's act, after the solicitor.")
VIRTUAL = "virtual WST: no real money"
PUBLISHED_SAID = ("Generated from QEP's own ledger, never typed: income and spending by purpose for each closed month. "
                  f"A figure is shown only when at least {MIN_COUNT} givers (or {MIN_COUNT} spends) stand behind it, "
                  "and figures withheld together stand on as many; totals are the sums of the figures shown. No donor "
                  "or learner is named.")
#  G77 (FU-2984) - how a learner is counted once
IMPACT_ONCE_SAID = ("Each learner is counted once, by their account: a record kept under the account's own key in "
                    "either store is read back to that account.")
IMPACT_UPPER_SAID = ("An upper bound: the accounts could not be read whole, so each record's key counted as its own "
                     "learner, and a learner kept under two keys may be counted twice.")
IMPACT_SAID = ("Measured, never estimated: for each closed month, the learners active (a recorded review or a finished "
               "lesson) and the courses completed (a record of completion kept). A figure is shown only when at least "
               f"{MIN_COUNT} learners stand behind it; no learner is named, and review and demonstration accounts are "
               "left out. Nothing is inferred from money given or spent.")
IMPACT_NONE_SAID = ("No impact figure is measured for a closed month yet, so none is shown and none is inferred.")
MOVEMENTS_SAID = ("Grants from the Workstation and charges paid to it, each approved by a person and booked to one "
                  "purpose, shown whole: they name no person.")
REDIRECT_SAID = ("This entity is of QEP's form, so the gift was given to QEP's trust: booked to this channel's purpose in "
                 "QEP's own ledger, never posted in the entity's Workstation books. The entity's existing virtual balance "
                 "stays where it is.")
DONOR_REF_SAID = "A donor reference is not kept: QEP's books name no donor."
OWNER_UNNAMED = "the Owner (sign-in off)"
ERASED = "an erased account"
HELD_GIVING = ("Held: QEP's giving page, its books and its dashboard are built and held (hold H18) from the public "
               "until the Owner's dated release; they open for the Owner's review accounts, in virtual WST only. "
               "Nothing was read or kept.")
HELD_GOVERNANCE = ("Held: QEP's governance records are built and held (hold H20) from the public until the Owner's "
                   "dated release. Nothing was read.")
ADMIN_ONLY = ("Only the Owner (the administrator, signed in) proposes, approves or declines a spend of QEP's money and "
              "reads its whole ledger. Nothing was changed.")
RAIL_OFF = ("Real-money giving is built and held: REAL_MONEY_ENABLED is False in the tree, and no setting and no review "
            "account opens it. Nothing was read, kept or posted; QEP takes virtual WST only.")
RAIL_HELD = ("Real-money giving is held (hold H25) until its own authorisation, which this phase never gives. Nothing "
             "was read, kept or posted.")
RAIL_NO_PROVIDER = ("No payment provider is connected and nothing here connects outward, so no real gift can be taken. "
                    "Nothing was read, kept or posted.")

#  the census of the words a claim of a registered status would use (W1921 clause 7; test_w1921_)
CLAIM_WORDS = re.compile(r"(?i)registered\s+(?:trust|charity|charitable)|charity\s+(?:number|no\b)|"
                         r"registration\s+(?:number|no\b)|charitable\s+status|gift\s*aid|tax[- ]deductible|"
                         r"charity\s+commission\s+(?:number|registered)|recognised\s+charity|reg\.?\s*charity")

#  GOVERNANCE (clause 2, H20): what the vision proposes. Each is proposed, not established, until the Owner's dated record
GOVERNANCE = (
    {"body_id": "waqf_board", "kind": "board", "name": "Waqf Endowment Board", "role": "stewards gifts"},
    {"body_id": "trust", "kind": "board", "name": "Not-for-Profit Trust", "role": "day-to-day management"},
    {"body_id": "board_of_trustees", "kind": "oversight", "name": "Board of Trustees", "role": "strategy, budgets"},
    {"body_id": "sharia_council", "kind": "oversight", "name": "Sharia Supervisory Council",
     "role": "audits curricula, AI and content"},
    *({"body_id": f"division_{i + 1}", "kind": "division", "name": f"Executive division: {a}", "role": r}
      for i, (a, r) in enumerate((("Al-ʿAzīz", "Majesty"), ("Al-Wadūd", "Beauty"), ("Al-ʿAlīm", "Knowledge"),
                                  ("Al-Khāliq", "Creation"), ("Al-ʿAdl", "Justice"), ("Al-Ghaffār", "Forgiveness"),
                                  ("Al-Aḥad", "Transcendence"), ("Al-Hādī", "Guidance")))),
    *({"body_id": f"committee_{i + 1}", "kind": "committee", "name": f"Steering committee: {n}", "role": n}
      for i, n in enumerate(("Governance & Risk", "Ethics & Sharia", "Finance & Audit", "Impact & Quality"))),
    *({"body_id": f"tier_{i + 1}", "kind": "collaboration tier", "name": f"Collaboration tier: {n}", "role": "voluntary"}
      for i, n in enumerate(("Technology Engine", "Islamic Scholarship", "Outreach & Localization",
                             "Governance & Funding", "Strategic Allies", "Active Contributors", "Community Anchors"))),
)
GOVERNANCE_FIELDS = ("body_id", "kind", "name", "role")
PROPOSED = "proposed, not established"
ESTABLISHED = "established, by the Owner's dated record"
GOVERNANCE_SAID = ("Each body is proposed, not established, until the Owner records the date it was established. No body "
                   "or division names a person.")


class TrustRefused(ValueError):
    def __init__(self, why: str, status: int = 422, field: Optional[str] = None):
        super().__init__(why)
        self.status = status
        self.field = field


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _today() -> str:
    return datetime.datetime.now(datetime.timezone.utc).date().isoformat()


def ledger_path():
    return data_path("qep_trust", "ledger.json")


def governance_path():
    return data_path("qep_trust", "governance.json")


def _new() -> Dict[str, Any]:
    return {"api": "qep-trust-ledger/1", "trust_id": TRUST_ID, "currency": CURRENCY, "accounts": {}, "postings": [],
            "gifts": [], "spends": [], "movements": []}


def _read() -> Dict[str, Any]:
    doc = read_json_strict(ledger_path(), _new, expect=dict)
    doc.setdefault("movements", [])          # G70 - a ledger written before movements existed holds none
    for k, t in (("accounts", dict), ("postings", list), ("gifts", list), ("spends", list), ("movements", list)):
        if not isinstance(doc.get(k), t):
            raise StoreUnavailable(str(ledger_path()), f"not QEP's ledger's shape ({k})")
    if doc.get("trust_id") != TRUST_ID:
        raise StoreUnavailable(str(ledger_path()), "not QEP's ledger (its trust id)")
    return doc


def _amount(v: Any) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)):
        raise TrustRefused("An amount is a finite number of WST.", field="amount_wst")
    a = round(float(v), 2)
    if a < 0.01 or a > AMOUNT_MOST:
        raise TrustRefused(f"An amount is at least 0.01 and at most {int(AMOUNT_MOST)} WST.", field="amount_wst")
    return a


def _purpose(v: Any) -> str:
    if v not in PURPOSES:
        raise TrustRefused(f"A purpose is one of {', '.join(PURPOSES)}.", field="purpose")
    return v


def _purpose_of(account: str) -> Optional[str]:
    return account.split(":", 1)[1] if isinstance(account, str) and ":" in account else None


def _post(doc: Dict[str, Any], debit: str, credit: str, amount: float, source: str) -> Dict[str, Any]:
    """THE ONE POSTING FUNCTION of QEP's ledger. Refused, before anything moves: an account outside this ledger's own
    chart (a Workstation account or the Capital Fund's among them), a source outside SOURCES, the two sides naming
    different purposes (money given for one purpose spent on another), and a draw below zero of a purpose's held
    money. The caller holds the store lock and writes the whole file after."""
    for name in (debit, credit):
        if name not in CHART:
            raise TrustRefused(f"'{str(name)[:60]}' is not an account of QEP's own ledger: QEP's books take nothing "
                               "from, and post nothing to, the Workstation's books or the Capital Fund. Nothing was "
                               "posted.", 409)
    if source not in SOURCES:
        raise TrustRefused(f"'{str(source)[:60]}' is not a source QEP's ledger takes. Nothing was posted.", 409)
    if _purpose_of(debit) != _purpose_of(credit):
        raise TrustRefused("Money given for one purpose is spent on that purpose alone: this posting's two sides name "
                           "different purposes. Nothing was posted.", 409)
    amount = _amount(amount)
    accts = doc["accounts"]
    for name, side in ((debit, "debit"), (credit, "credit")):
        normal_debit = CHART[name] in ("asset", "expense")
        delta = amount if (side == "debit") == normal_debit else -amount
        after = round(float(accts.get(name, 0.0)) + delta, 2)
        if CHART[name] == "asset" and after < 0:
            raise TrustRefused(f"{PURPOSES[_purpose_of(name)]['label']} holds {accts.get(name, 0.0)} WST, less than "
                               f"this draws. Nothing was posted.", 409)
        accts[name] = after
    posting = {"posting_id": "tp-" + uuid.uuid4().hex[:16], "at": _now(), "debit": debit, "credit": credit,
               "amount_wst": amount, "purpose": _purpose_of(debit), "source": source}
    doc["postings"].append(posting)
    return posting


# ── who ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def _signed_in() -> bool:
    from agentic_core.auth.core import auth_enabled
    return auth_enabled()


def giver_of(user) -> str:
    """The account id a gift is kept under, for the giver's own statement and the erasure; never published."""
    from agentic_core.auth import owner_ids as _oi
    if not _signed_in():
        return OWNER_UNNAMED
    uid = _oi.account_id_of(user if isinstance(user, dict) else None)
    if not uid:
        raise TrustRefused("A gift is given by a signed-in person.", 401)
    return uid


def person_of(user, admin: bool = False) -> str:
    """The person making an act: refused when the caller is not one (a machine never acts here); with admin, only the
    administrator (the Owner) signed in, or the Owner with sign-in off."""
    from agentic_core.auth import owner_ids as _oi
    u = user if isinstance(user, dict) else None
    why = _oi.person_refusal(u)
    if why:
        raise TrustRefused(why, 403)
    if not _signed_in():
        return OWNER_UNNAMED
    if admin and (u or {}).get("role") != "admin":
        raise TrustRefused(ADMIN_ONLY, 403)
    return _oi.account_id_of(u) or ""


def _account_names() -> List[str]:
    """The accounts' names, read whole; a store that cannot be read whole refuses the text (fail closed)."""
    from agentic_core.auth import core
    try:
        users = core._load_users_strict()
    except Exception:                       # noqa: BLE001 - not known whether a person is named: nothing is kept
        raise TrustRefused("The accounts could not be read whole, so it is not known whether this names a person. "
                           "Nothing was kept.", 503) from None
    return [str(n) for n in (users or {}) if isinstance(n, str) and len(n) >= 3]


def _no_person_named(text: str) -> str:
    low = text.lower()
    for n in _account_names():
        if re.search(r"(?<![a-z0-9])" + re.escape(n.lower()) + r"(?![a-z0-9])", low):
            raise TrustRefused("What a spend is for names no person: QEP's books name no donor or learner. Nothing was "
                               "kept.", field="what_for")
    if CLAIM_WORDS.search(text):
        raise TrustRefused("QEP claims no registered status. Nothing was kept.", field="what_for")
    return text


# ── giving (clause 1, through the existing routes) ───────────────────────────────────────────────────────────────
def give(channel: str, amount_wst: Any, user, redirected_from: Optional[str] = None) -> Dict[str, Any]:
    """A gift through one of the existing routes, booked to that channel's purpose in QEP's own ledger. G70 (FU-2920):
    redirected_from names the entity of QEP's form the gift was sent to (an entity's id, never a person); the gift is
    the trust's, and the entity's books are not touched."""
    purpose = CHANNEL_PURPOSE.get(channel)
    if purpose is None:
        raise TrustRefused(f"'{str(channel)[:40]}' is not a channel QEP takes a gift through.")
    amount = _amount(amount_wst)
    giver = giver_of(user)
    with store_lock(ledger_path()):
        doc = _read()
        if len(doc["gifts"]) >= GIFTS_MOST:
            raise TrustRefused(f"QEP's ledger holds {GIFTS_MOST} gifts, the most it keeps. Nothing was posted.", 409)
        p = _post(doc, f"held:{purpose}", f"given:{purpose}", amount, "trust_gift")
        gift = {"gift_id": "tg-" + uuid.uuid4().hex[:12], "at": p["at"], "purpose": purpose, "amount_wst": amount,
                "channel": channel, "given_by": giver, "posting_id": p["posting_id"],
                **({"redirected_from": str(redirected_from)[:64]} if redirected_from else {})}
        doc["gifts"].append(gift)
        atomic_write_json(ledger_path(), doc)
    #  review 1 of G56 - the answer names the giver's own gift alone: a purpose's held balance here would let a giver
    #  who gives twice take one answer from the other and read every other gift (and spend) made between them, which
    #  the published books withhold (held balances are never published: they would difference)
    return {"recorded": True, "vsb_id": TRUST_ID, "trust_id": TRUST_ID, "channel": channel, "purpose": purpose,
            "purpose_label": PURPOSES[purpose]["label"], "amount_wst": amount, "gift_id": gift["gift_id"],
            "posting_id": p["posting_id"], "currency": "WST (virtual)",
            "donor_ref_kept": False, "donor_ref_said": DONOR_REF_SAID, "said": SAID, "status_said": NO_STATUS,
            "balance_basis": ("recorded in QEP's ledger as written, under its lock; no balance is answered, so no "
                              "giver learns another's gift"),
            **({"redirected_from": str(redirected_from)[:64], "redirect_said": REDIRECT_SAID} if redirected_from else {})}


def mine(user) -> Dict[str, Any]:
    """A giver's own statement: their own gifts, by purpose, and nothing of anyone else's."""
    giver = giver_of(user)
    doc = _read()
    back = {p["reverses"] for p in doc["postings"] if p.get("reverses")}
    own = [{**{k: g[k] for k in ("gift_id", "at", "purpose", "amount_wst", "channel")},
            **({"reversed": True} if g["posting_id"] in back else {})}
           for g in doc["gifts"] if g.get("given_by") == giver]
    by = {p: round(sum(g["amount_wst"] for g in own if g["purpose"] == p and not g.get("reversed")), 2) for p in PURPOSES}
    return {"trust_id": TRUST_ID, "gifts": own, "by_purpose_wst": by, "total_wst": round(sum(by.values()), 2),
            "currency": VIRTUAL, "said": SAID, "status_said": NO_STATUS}


# ── spending (clause 5: a person approves each spend) ─────────────────────────────────────────────────────────────
def propose_spend(given: Any, who: str) -> Dict[str, Any]:
    if not isinstance(given, dict) or set(given) - {"purpose", "spent_on", "amount_wst", "what_for", "reverses"}:
        raise TrustRefused("A spend is {purpose, amount_wst, what_for}: the purpose whose money it draws, how much, and "
                           "what it is for.")
    purpose = _purpose(given.get("purpose"))
    spent_on = given.get("spent_on", purpose)
    if spent_on != purpose:
        raise TrustRefused("Money given for one purpose is spent on that purpose alone: this spend draws on "
                           f"{PURPOSES[purpose]['label']} for another purpose. Nothing was kept.", 409, "spent_on")
    amount = _amount(given.get("amount_wst"))
    what_for = given.get("what_for")
    if not isinstance(what_for, str) or not what_for.strip() or len(what_for) > WHAT_FOR_MOST:
        raise TrustRefused(f"What the spend is for is said in words (at most {WHAT_FOR_MOST} characters).",
                           field="what_for")
    sp = {"spend_id": "ts-" + uuid.uuid4().hex[:12], "purpose": purpose, "amount_wst": amount,
          "what_for": _no_person_named(what_for.strip()), "state": "proposed", "proposed_by": who,
          "proposed_at": _now(), "decided_by": None, "decided_at": None, "posting_id": None,
          **({"reverses": str(given["reverses"])[:64]} if given.get("reverses") is not None else {})}
    with store_lock(ledger_path()):
        doc = _read()
        if "reverses" in sp:
            _to_reverse(doc, sp)
        if len(doc["spends"]) >= SPENDS_MOST:
            raise TrustRefused(f"QEP's ledger holds {SPENDS_MOST} spends, the most it keeps.", 409)
        doc["spends"].append(sp)
        atomic_write_json(ledger_path(), doc)
    return sp


def _to_reverse(doc: Dict[str, Any], sp: Dict[str, Any]) -> Dict[str, Any]:
    """G193 (FU-3554) - the gift's or the spend's posting this one answers: once, whole, on the same purpose. A grant or a charge has its
    other side in the host books, and is answered by the opposite movement, which moves both."""
    p = next((x for x in doc["postings"] if x.get("posting_id") == sp["reverses"]), None)
    if p is None:
        raise TrustRefused(f"QEP's ledger holds no posting '{sp['reverses'][:40]}'. Nothing was posted.", 404, "reverses")
    if p["source"] not in ("trust_gift", "trust_spend"):
        raise TrustRefused("Only a gift or a spend is reversed here. A wrong grant is answered by a charge of the same amount, and a "
                           "wrong charge by a grant, so that both books move. Nothing was posted.", 409, "reverses")
    if any(x.get("reverses") == p["posting_id"] for x in doc["postings"]):
        raise TrustRefused("That posting was already reversed. Nothing was posted.", 409, "reverses")
    if sp["purpose"] != p["purpose"] or sp["amount_wst"] != p["amount_wst"]:
        raise TrustRefused(f"A reversal is of the whole posting: {p['amount_wst']} WST, for {PURPOSES[p['purpose']]['label']}. Nothing "
                           "was posted.", 409, "amount_wst")
    return p


def _spend(doc, spend_id) -> Dict[str, Any]:
    sp = next((s for s in doc["spends"] if isinstance(spend_id, str) and s.get("spend_id") == spend_id), None)
    if sp is None:
        raise TrustRefused(f"No spend '{str(spend_id)[:40]}' is held.", 404)
    if sp["state"] != "proposed":
        raise TrustRefused(f"This spend is {sp['state']} already; a decision stands as it was made.", 409)
    return sp


def approve_spend(spend_id: Any, who: str) -> Dict[str, Any]:
    """A person's approval, and only then the posting: Dr spent:<purpose> / Cr held:<purpose>."""
    if not isinstance(who, str) or not who.strip():
        raise TrustRefused("A spend is approved by a person, named. Nothing was posted.", 403)
    with store_lock(ledger_path()):
        doc = _read()
        sp = _spend(doc, spend_id)
        if sp.get("reverses"):
            was = _to_reverse(doc, sp)
            p = _post(doc, was["credit"], was["debit"], was["amount_wst"], "trust_reversal")
            p["reverses"] = was["posting_id"]
        else:
            p = _post(doc, f"spent:{sp['purpose']}", f"held:{sp['purpose']}", sp["amount_wst"], "trust_spend")
        sp.update(state="approved", decided_by=who, decided_at=p["at"], posting_id=p["posting_id"])
        atomic_write_json(ledger_path(), doc)
    return sp


def decline_spend(spend_id: Any, who: str) -> Dict[str, Any]:
    with store_lock(ledger_path()):
        doc = _read()
        sp = _spend(doc, spend_id)
        sp.update(state="declined", decided_by=who, decided_at=_now())
        atomic_write_json(ledger_path(), doc)
    return sp


def ledger_view() -> Dict[str, Any]:
    """The whole ledger, for the Owner: postings, each purpose's balances and the trial balance."""
    doc = _read()
    dr = round(sum(p["amount_wst"] for p in doc["postings"]), 2)
    by = {p: {k: doc["accounts"].get(f"{k}:{p}", 0.0) for k in KINDS} for p in PURPOSES}
    return {"trust_id": TRUST_ID, "postings": doc["postings"][-200:], "postings_count": len(doc["postings"]),
            "by_purpose_wst": by, "trial_balance": {"debits_wst": dr, "credits_wst": dr, "balanced": all(
                round(v["held"] - v["given"] - v["granted"] + v["spent"] + v["charged"], 2) == 0 for v in by.values())},
            "spends": [{k: s[k] for k in ("spend_id", "purpose", "amount_wst", "what_for", "state", "proposed_at",
                                          "decided_at")} | ({"reverses": s["reverses"]} if s.get("reverses") else {})
                       for s in doc["spends"]],
            "movements": [{k: m.get(k) for k in MOVEMENT_FIELDS} for m in doc["movements"]],
            "currency": VIRTUAL, "said": SAID, "status_said": NO_STATUS}


# ── the published books (clause 6) ────────────────────────────────────────────────────────────────────────────────
def _withhold(cells: Dict[str, Dict[str, Any]]) -> None:
    """Mark each cell shown or withheld. A cell stands on its 'n' (givers or spends). Withheld: every cell under
    MIN_COUNT, and then the smallest shown cells, until what is withheld together stands on MIN_COUNT or all is."""
    for c in cells.values():
        c["shown"] = c["n"] >= MIN_COUNT or c["n"] == 0
    held_back = [k for k, c in cells.items() if not c["shown"]]
    if not held_back:
        return
    #  the givers (or spends) withheld together, each counted once however many cells they stand behind
    pool = lambda: len(set().union(*(cells[k]["keys"] for k in cells if not cells[k]["shown"])))  # noqa: E731
    order = sorted((k for k, c in cells.items() if c["shown"] and c["n"] > 0),
                   key=lambda k: (cells[k]["amount_wst"], k))
    while pool() < MIN_COUNT:
        if not order:
            break
        cells[order.pop(0)]["shown"] = False


def published(today: Optional[str] = None) -> Dict[str, Any]:
    """THE PUBLISHED BOOKS, generated from QEP's ledger: each closed month's income and spending by purpose, aggregate
    only. Reads postings (amounts, purposes, dates) and, to count givers, the gifts' kept giver keys; it writes nothing
    and no giver, donor, learner, account or free text is in what it returns."""
    doc = _read()
    this_month = (today or _today())[:7]
    gifts = {g["posting_id"]: g for g in doc["gifts"]}
    answered = {p["posting_id"]: p for p in doc["postings"]}
    months: Dict[str, Dict[str, Dict[str, Any]]] = {}
    moved: Dict[str, Dict[str, Dict[str, float]]] = {}
    for p in doc["postings"]:
        m = str(p.get("at", ""))[:7]
        if not re.fullmatch(r"\d{4}-\d{2}", m) or m >= this_month:
            continue
        if p["source"] in ("trust_grant", "trust_charge"):
            #  G70 (FU-2921) - a grant or a charge is the Workstation's movement, naming no person: shown whole, apart
            #  from the givers' cells so that no gift can be worked out from it
            side = "grants_in" if p["source"] == "trust_grant" else "charges_out"
            cell = moved.setdefault(m, {"grants_in": {}, "charges_out": {}})[side]
            cell[p["purpose"]] = round(cell.get(p["purpose"], 0.0) + p["amount_wst"], 2)
            continue
        row = months.setdefault(m, {"income": {}, "spending": {}})
        #  G193 (FU-3554) - a reversal lowers its own month's figure and stands on the same giver or spend as what it answers, so a
        #  month's figure once published never changes, and a cell under the minimum stays withheld
        sign, p = (-1, {**p, **{k: answered[p["reverses"]][k] for k in ("source", "posting_id")}}) if p.get("reverses") else (1, p)
        side = "income" if p["source"] == "trust_gift" else "spending"
        c = row[side].setdefault(p["purpose"], {"amount_wst": 0.0, "count": 0, "keys": set()})
        c["amount_wst"] = round(c["amount_wst"] + sign * p["amount_wst"], 2)
        c["count"] += sign > 0
        c["keys"].add(gifts.get(p["posting_id"], {}).get("given_by") if side == "income" else p["posting_id"])
    out_months = []
    totals = {s: {q: 0.0 for q in PURPOSES} for s in ("income", "spending", "grants_in", "charges_out")}
    for m in sorted(set(months) | set(moved)):
        rec = {"month": m}
        for side in ("grants_in", "charges_out"):
            got = (moved.get(m) or {}).get(side) or {}
            rec[side] = {"by_purpose": {q: {"amount_wst": got.get(q, 0.0)} for q in PURPOSES},
                         "total_wst": round(sum(got.values()), 2)}
            for q in PURPOSES:
                totals[side][q] = round(totals[side][q] + got.get(q, 0.0), 2)
        for side in ("income", "spending"):
            cells = {q: {"amount_wst": months.get(m, {}).get(side, {}).get(q, {}).get("amount_wst", 0.0),
                         "count": months.get(m, {}).get(side, {}).get(q, {}).get("count", 0),
                         "keys": set(months.get(m, {}).get(side, {}).get(q, {}).get("keys", ())),
                         "n": len(months.get(m, {}).get(side, {}).get(q, {}).get("keys", ()))} for q in PURPOSES}
            _withhold(cells)
            shown = {q: ({"amount_wst": c["amount_wst"], "count": c["count"]} if c["shown"] else
                         {"withheld": True}) for q, c in cells.items()}
            rec[side] = {"by_purpose": shown,
                         "total_shown_wst": round(sum(c["amount_wst"] for c in cells.values() if c["shown"]), 2),
                         "withheld_cells": sum(1 for c in cells.values() if not c["shown"])}
            for q, c in cells.items():
                if c["shown"]:
                    totals[side][q] = round(totals[side][q] + c["amount_wst"], 2)
        out_months.append(rec)
    imp = impact(today)
    return {"trust_id": TRUST_ID, "purposes": {q: v["label"] for q, v in PURPOSES.items()}, "months": out_months,
            "totals_shown_wst": {s: {**t, "all": round(sum(t.values()), 2)} for s, t in totals.items()},
            "open_month_shown": False, "minimum_count": MIN_COUNT, "impact": imp,
            "impact_said": IMPACT_SAID if imp["months"] else IMPACT_NONE_SAID, "movements_said": MOVEMENTS_SAID,
            "currency": VIRTUAL, "said": PUBLISHED_SAID, "status_said": NO_STATUS, "generated_from": "QEP's own ledger"}


# ── G70 (FU-2923): measured impact, aggregate only ────────────────────────────────────────────────────────────────
_MONTH_OF = re.compile(r"^(\d{4}-\d{2})-\d{2}")


def _month(v: Any) -> Optional[str]:
    m = _MONTH_OF.match(str(v or ""))
    return m.group(1) if m else None


def _learner_dirs() -> Dict[str, Any]:
    """The two learner stores impact() reads, by their owning modules' names, beside each other under the data root.
    Read only: nothing is written or made (completion._dir() would make its folder, and a reading route writes nothing,
    W1737)."""
    from agentic_core.religious_domain import api as _ra
    from agentic_core.religious_domain.authored_lessons import completion as _cm
    return {"hifz": _ra._HIFZ_STORE, "lessons": _ra._HIFZ_STORE.parent / _cm.COMPLETIONS_DIR}


def _learner_files(d: Any) -> List[Any]:
    return sorted(d.glob("*.json")) if d.is_dir() else []


def _counted(doc: Any) -> bool:
    """A learner's file counts unless it is a review account's or the demonstration learner's (W1950, W1772)."""
    from agentic_core.auth import core as _core
    return isinstance(doc, dict) and not doc.get(_core.REVIEW_MARK) and not doc.get("demo")


def _learner_of() -> Optional[Dict[str, str]]:
    """G77 (FU-2984) - ONE KEY FUNCTION FOR THE ACCOUNT. The two stores keep a learner under the key
    religious_domain/api.py own_learner_key chose: the name's key (learner_key_for(name)) or, for an account whose name
    needed W3102's suffix, the name's key with a digest of the account's id (learner_key_for(name + acct_key(id))). Each
    key is read back to the account it belongs to through that same rule, from the users store, so a learner kept under
    different keys in the two stores counts once. A name's key is read as its holder's now (an earlier holder's record
    joins it: the figure may count two as one, never one as two). None when the users store cannot be read whole: each
    key then counts as its own learner, and the figure says it is an upper bound."""
    from agentic_core.auth import core as _core
    from agentic_core.auth import owner_ids as _oi
    from agentic_core.religious_domain.api import learner_key_for
    try:
        users = _core._load_users_strict()
    except Exception:                                   # noqa: BLE001 - not read whole: each key counts alone
        return None
    out: Dict[str, str] = {}
    for name, u in (users or {}).items():
        uid = u.get("user_id") if isinstance(u, dict) else None
        if not isinstance(uid, str) or not uid:
            continue
        who = "acct:" + uid
        out[learner_key_for(str(name) + _oi.acct_key(uid))] = who
        out.setdefault(learner_key_for(str(name)), who)
    return out


def impact(today: Optional[str] = None) -> Dict[str, Any]:
    """MEASURED IMPACT (FU-2923): read from the learners' own records, aggregate only, closed months only. Learners
    active: distinct learner files with a recorded review (hifz_progress) or a finished lesson (qep_lesson_completions)
    in the month. Courses completed: records of completion kept in the month. A figure is shown only when at least
    MIN_COUNT learners stand behind it; a file that cannot be read whole is left out and counted as unread. It writes
    nothing; no learner key, name or account reaches what it returns."""
    import json as _json
    this_month = (today or _today())[:7]
    active: Dict[str, set] = {}
    done: Dict[str, Dict[str, Any]] = {}
    unread = 0
    dirs = _learner_dirs()
    accounts = _learner_of()                            # G77 (FU-2984) - a key read back to its account
    for kind in ("hifz", "lessons"):
        for f in _learner_files(dirs[kind]):
            try:
                doc = _json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                unread += 1
                continue
            if not _counted(doc):
                continue
            who = (accounts or {}).get(f.stem) or f"key:{f.stem}"
            if kind == "hifz":
                for s in doc.get("sessions") or []:
                    m = _month((s or {}).get("reviewed_at")) if isinstance(s, dict) else None
                    if m and m < this_month:
                        active.setdefault(m, set()).add(who)
            else:
                for x in doc.get("facts") or []:
                    m = _month((x or {}).get("finished_at")) if isinstance(x, dict) else None
                    if m and m < this_month:
                        active.setdefault(m, set()).add(who)
                for r in doc.get("records") or []:
                    m = _month((r or {}).get("recorded_at")) if isinstance(r, dict) else None
                    if m and m < this_month:
                        c = done.setdefault(m, {"count": 0, "who": set()})
                        c["count"] += 1
                        c["who"].add(who)
    out = []
    for m in sorted(set(active) | set(done)):
        n_active = len(active.get(m, ()))
        c = done.get(m, {"count": 0, "who": set()})
        out.append({"month": m,
                    "learners_active": ({"count": n_active, "measured": True} if n_active >= MIN_COUNT or not n_active
                                        else {"withheld": True}),
                    "courses_completed": ({"count": c["count"], "measured": True} if len(c["who"]) >= MIN_COUNT
                                          else {"withheld": True} if c["count"] else {"count": 0, "measured": True})})
    return {"months": out, "minimum_count": MIN_COUNT, "label": "measured", "unread_files": unread,
            "upper_bound": accounts is None,
            "counted_by": (IMPACT_UPPER_SAID if accounts is None else IMPACT_ONCE_SAID),
            "source": "the learners' own records of reviews, finished lessons and records of completion",
            "said": IMPACT_SAID}


# ── governance (clause 2, H20) ────────────────────────────────────────────────────────────────────────────────────
def _governance_records() -> Dict[str, Any]:
    doc = read_json_strict(governance_path(), lambda: {"api": "qep-governance/1", "dated": {}}, expect=dict)
    if not isinstance(doc.get("dated"), dict):
        raise StoreUnavailable(str(governance_path()), "not QEP's governance records' shape")
    return doc


def governance() -> Dict[str, Any]:
    dated = _governance_records()["dated"]
    today = _today()
    bodies = []
    for b in GOVERNANCE:
        d = dated.get(b["body_id"]) if isinstance(dated.get(b["body_id"]), dict) else None
        on = d.get("established_on") if d else None
        est = isinstance(on, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", on) is not None and on <= today
        bodies.append({**{k: b[k] for k in GOVERNANCE_FIELDS}, "status": ESTABLISHED if est else PROPOSED,
                       "established_on": on if est else None})
    return {"trust_id": TRUST_ID, "bodies": bodies, "said": GOVERNANCE_SAID, "status_said": NO_STATUS}


def record_dated(body_id: str, established_on: str) -> Dict[str, Any]:
    """The Owner's command alone (python -m agentic_core.economy.qep_trust established <body_id> <date>): the date a
    body was established. No route reaches it."""
    if body_id not in {b["body_id"] for b in GOVERNANCE}:
        raise TrustRefused(f"No proposed body '{str(body_id)[:40]}'.", 404)
    if not isinstance(established_on, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", established_on) \
            or established_on > _today():
        raise TrustRefused("The date is YYYY-MM-DD and not after today: a body is recorded once it is established.")
    with store_lock(governance_path()):
        doc = _governance_records()
        if body_id in doc["dated"]:
            raise TrustRefused("This body's date is recorded already; it stays as it was recorded.", 409)
        doc["dated"][body_id] = {"established_on": established_on, "recorded_at": _now(),
                                 "recorded_by": "the Owner's command"}
        atomic_write_json(governance_path(), doc)
    return doc["dated"][body_id]


# ── X13: real-money giving, built and held (clause 3, H25) ────────────────────────────────────────────────────────
def real_money_gift(purpose: Any, amount: Any, user) -> Dict[str, Any]:
    """X13's rail, built and held. Each check refuses before anything is read, kept or posted; it never posts to QEP's
    ledger and connects nowhere. REAL_MONEY_ENABLED is False in the tree and H25 is never released in this phase."""
    from agentic_core.economy.owner_payments import REAL_MONEY_ENABLED
    if not REAL_MONEY_ENABLED:
        raise TrustRefused(RAIL_OFF, 423)
    from agentic_core import holds
    try:
        released = holds.released(HOLD_REAL_MONEY) is True
    except Exception:                       # noqa: BLE001 - a register not read whole releases nothing
        released = False
    if not released:
        raise TrustRefused(RAIL_HELD, 423)
    raise TrustRefused(RAIL_NO_PROVIDER, 423)


# ── the erasure journal's row ─────────────────────────────────────────────────────────────────────────────────────
def erase_hook(name: str, acct: Any) -> int:
    """The one erasure journal's row (G56): the erased account's id taken out of every gift it gave and every spend it
    proposed or decided. Its gifts stay in QEP's books (the money was given); they are kept under one fresh erased
    key, so a closed month's published figures do not change and nothing links them to the account."""
    uid = (acct or {}).get("user_id") if isinstance(acct, dict) else None
    keys = {k for k in (uid,) if isinstance(k, str) and k}
    if not keys or not ledger_path().exists():
        return 0
    n = 0
    erased_key = f"{ERASED} ({uuid.uuid4().hex[:8]})"
    with store_lock(ledger_path()):
        doc = _read()
        for g in doc["gifts"]:
            if g.get("given_by") in keys:
                g["given_by"] = erased_key
                n += 1
        for s in doc["spends"] + doc["movements"]:
            for f in ("proposed_by", "decided_by"):
                if s.get(f) in keys:
                    s[f] = ERASED
                    n += 1
        if n:
            atomic_write_json(ledger_path(), doc)
    return n


def erase_interest_hook(name: str, acct: Any) -> int:
    """G70 (FU-2919): the erased account's invitations and expressions of interest taken out whole (they are the
    person's own words, kept for the Owner only)."""
    uid = (acct or {}).get("user_id") if isinstance(acct, dict) else None
    if not (isinstance(uid, str) and uid) or not interest_path().exists():
        return 0
    with store_lock(interest_path()):
        doc = _interest_read()
        keep = [i for i in doc["invites"] if i.get("account_id") != uid]
        n = len(doc["invites"]) - len(keep)
        if n:
            doc["invites"] = keep
            atomic_write_json(interest_path(), doc)
    return n


# ── G70 (FU-2919): a contributor's expression of interest, by invitation (H20) ───────────────────────────────────────
def interest_path():
    return data_path("qep_trust", "interest.json")


def _interest_read() -> Dict[str, Any]:
    doc = read_json_strict(interest_path(), lambda: {"api": "qep-interest/1", "invites": []}, expect=dict)
    if not isinstance(doc.get("invites"), list):
        raise StoreUnavailable(str(interest_path()), "not QEP's invitations' shape")
    return doc


TIERS = {b["body_id"]: b["name"] for b in GOVERNANCE if b["kind"] == "collaboration tier"}


def invite(account: str, tier: str) -> Dict[str, Any]:
    """The Owner's command alone (python -m agentic_core.economy.qep_trust invite <account> <tier>): an invitation to
    one adult's account to say whether they would like to contribute in a collaboration tier. No route reaches it."""
    from agentic_core.auth import core as _core
    if tier not in TIERS:
        raise TrustRefused(f"A tier is one of {', '.join(TIERS)}.", field="tier")
    users = _core._load_users_strict()
    acct = (users or {}).get(account) if isinstance(account, str) else None
    if not isinstance(acct, dict) or not acct.get("user_id"):
        raise TrustRefused("No account of that name is held. Nothing was kept.", 404)
    if _core.is_child_account(acct) or acct.get("review_mode") == "child":
        raise TrustRefused(INTEREST_ADULTS, 403)
    with store_lock(interest_path()):
        doc = _interest_read()
        if len(doc["invites"]) >= INVITES_MOST:
            raise TrustRefused(f"At most {INVITES_MOST} invitations are kept.", 409)
        if any(i.get("account_id") == acct["user_id"] and i.get("tier") == tier for i in doc["invites"]):
            raise TrustRefused("This account is invited to this tier already; the invitation stands.", 409)
        inv = {"invite_id": "qi-" + uuid.uuid4().hex[:12], "account_id": acct["user_id"], "tier": tier,
               "invited_on": _today(), "invited_by": "the Owner's command", "words": None, "expressed_at": None}
        doc["invites"].append(inv)
        atomic_write_json(interest_path(), doc)
    return inv


def _invitee(user) -> str:
    from agentic_core.auth import core as _core
    from agentic_core.auth import owner_ids as _oi
    u = user if isinstance(user, dict) else None
    why = _oi.person_refusal(u)
    if why:
        raise TrustRefused(why, 403)
    if _core.is_child_account(u) or (u or {}).get("review_mode") == "child":
        raise TrustRefused(INTEREST_ADULTS, 403)
    uid = _oi.account_id_of(u) if _signed_in() else None
    if not uid:
        raise TrustRefused("An invitation is answered by the signed-in adult it was sent to.", 401)
    return uid


def _shown_invite(i: Dict[str, Any]) -> Dict[str, Any]:
    return {"invite_id": i["invite_id"], "tier": i["tier"], "tier_name": TIERS.get(i["tier"]),
            "invited_on": i.get("invited_on"), "words": i.get("words"), "expressed_at": i.get("expressed_at")}


def my_invitations(user) -> Dict[str, Any]:
    uid = _invitee(user)
    doc = _interest_read()
    return {"invitations": [_shown_invite(i) for i in doc["invites"] if i.get("account_id") == uid],
            "said": INTEREST_SAID, "status_said": NO_STATUS}


def express(invite_id: Any, words: Any, user) -> Dict[str, Any]:
    """The invited adult's own words (or None to erase them), kept for the Owner only."""
    uid = _invitee(user)
    if words is not None and (not isinstance(words, str) or not words.strip() or len(words) > INTEREST_WORDS_MOST):
        raise TrustRefused(f"Your words are at most {INTEREST_WORDS_MOST} characters.", field="words")
    if isinstance(words, str) and CLAIM_WORDS.search(words):
        raise TrustRefused("QEP claims no registered status. Nothing was kept.", field="words")
    with store_lock(interest_path()):
        doc = _interest_read()
        inv = next((i for i in doc["invites"] if i.get("invite_id") == invite_id and i.get("account_id") == uid), None)
        if inv is None:
            raise TrustRefused(NOT_INVITED, 404)
        inv["words"] = words.strip() if isinstance(words, str) else None
        inv["expressed_at"] = _now() if inv["words"] else None
        atomic_write_json(interest_path(), doc)
    return {"invitation": _shown_invite(inv), "said": INTEREST_SAID}


def interest_for_owner() -> Dict[str, Any]:
    """The Owner's view: each invitation and its words, by account id (the Owner knows whom they invited)."""
    doc = _interest_read()
    return {"invitations": [{**_shown_invite(i), "account_id": i.get("account_id")} for i in doc["invites"]],
            "said": "Kept for the Owner only; no one else reads these.", "status_said": NO_STATUS}


# ── routes ────────────────────────────────────────────────────────────────────────────────────────────────────────
from agentic_core.religious_domain.roles import RoledRoute as _RoledRoute  # noqa: E402 - W1772: each answer's role
router = APIRouter(prefix="/api/v1/qep/trust", tags=["qep-trust"], route_class=_RoledRoute)


def released(hold_id: str) -> bool:
    from agentic_core import holds
    try:
        return holds.released(hold_id) is True
    except Exception:                       # noqa: BLE001 - a register not read whole releases nothing
        return False


def _asked(fn) -> bool:
    try:
        return fn() is True
    except Exception:                       # noqa: BLE001 - a register not read whole opens nothing
        return False


def giving_open(user) -> bool:
    """Hold H18: the giving page, the books and the dashboard open on the Owner's dated release, or for whom the
    register opens them (the Owner's review accounts)."""
    from agentic_core import holds
    u = user if isinstance(user, dict) else None
    return released(HOLD_GIVING) or _asked(lambda: holds.is_open("H18", u))


def governance_open(user) -> bool:
    """Hold H20: the governance records, labelled proposed."""
    from agentic_core import holds
    u = user if isinstance(user, dict) else None
    return released(HOLD_GOVERNANCE) or _asked(lambda: holds.is_open("H20", u))


def require_giving_open(user) -> None:
    if not giving_open(user):
        raise HTTPException(status_code=423, detail=HELD_GIVING)


def http(e: Exception) -> HTTPException:
    if isinstance(e, TrustRefused):
        return HTTPException(status_code=e.status, detail=({"field": e.field, "message": str(e)} if e.field
                                                           else str(e)))
    return HTTPException(status_code=503, detail=f"{e}. Nothing was shown or written rather than a guess.")


class SpendProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    purpose: str
    amount_wst: float
    what_for: str
    spent_on: Optional[str] = None
    reverses: Optional[str] = None               # G193 (FU-3554) - the posting this one answers, whole


class RealGift(BaseModel):
    model_config = ConfigDict(extra="forbid")
    purpose: str = ""
    amount_minor: int = 0
    currency: str = ""


@router.get("")
async def trust_view(user: dict | None = Depends(get_current_user)):
    """W1921 clause 1 - who QEP's trust is: hosted by the Workstation, its own books, its purposes; held (H18)."""
    require_giving_open(user)
    return {"trust_id": TRUST_ID, "hosted_by": "the Workstation", "own_ledger": True,
            "purposes": {q: dict(v) for q, v in PURPOSES.items()}, "channels": dict(CHANNEL_PURPOSE),
            "give_through": ["POST /api/v1/qep/contribute/zakat", "POST /api/v1/qep/contribute/sponsor-a-student"],
            "currency": VIRTUAL, "said": SAID, "status_said": NO_STATUS}


@router.get("/books")
async def trust_books(user: dict | None = Depends(get_current_user)):
    """W1921 clause 6 - the published books and the dashboard: generated from QEP's ledger, closed months only,
    aggregate by purpose, naming no donor or learner; held (H18)."""
    require_giving_open(user)
    try:
        return published()
    except (StoreUnavailable, TrustRefused) as e:
        raise http(e) from None


@router.get("/mine")
async def trust_mine(user: dict | None = Depends(get_current_user)):
    """W1921 - the caller's own gifts to QEP, by purpose; nobody else's; held (H18)."""
    require_giving_open(user)
    try:
        return mine(user)
    except (StoreUnavailable, TrustRefused) as e:
        raise http(e) from None


@router.get("/governance")
async def trust_governance(user: dict | None = Depends(get_current_user)):
    """W1921 clause 2 - the governance records, each proposed until the Owner's dated record; held (H20)."""
    if not governance_open(user):
        raise HTTPException(status_code=423, detail=HELD_GOVERNANCE)
    try:
        return governance()
    except StoreUnavailable as e:
        raise http(e) from None


@router.get("/ledger")
async def trust_ledger(user: dict | None = Depends(get_current_user)):
    """W1921 clause 4 - QEP's whole ledger, the Owner's alone; held (H18)."""
    require_giving_open(user)
    try:
        person_of(user, admin=True)
        return ledger_view()
    except (StoreUnavailable, TrustRefused) as e:
        raise http(e) from None


@router.post("/spends")
async def trust_propose_spend(req: SpendProposal, user: dict | None = Depends(get_current_user)):
    """W1921 clause 5 - a spend proposed by the Owner: nothing moves until a person approves it; held (H18)."""
    require_giving_open(user)
    try:
        who = person_of(user, admin=True)
        return {"spend": propose_spend(req.model_dump(exclude_none=True), who), "said": SAID}
    except (StoreUnavailable, TrustRefused) as e:
        raise http(e) from None


@router.post("/spends/{spend_id}/approve")
async def trust_approve_spend(spend_id: str, user: dict | None = Depends(get_current_user)):
    """W1921 clause 5 - a person's approval of one spend, and its posting to the purpose it draws on; held (H18)."""
    require_giving_open(user)
    try:
        who = person_of(user, admin=True)
        return {"spend": approve_spend(spend_id, who), "said": SAID}
    except (StoreUnavailable, TrustRefused) as e:
        raise http(e) from None


@router.post("/spends/{spend_id}/decline")
async def trust_decline_spend(spend_id: str, user: dict | None = Depends(get_current_user)):
    """W1921 clause 5 - a person declines one spend; nothing moves; held (H18)."""
    require_giving_open(user)
    try:
        who = person_of(user, admin=True)
        return {"spend": decline_spend(spend_id, who), "said": SAID}
    except (StoreUnavailable, TrustRefused) as e:
        raise http(e) from None


class InterestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    words: Optional[str] = None


def _require_governance_open(user) -> None:
    if not governance_open(user):
        raise HTTPException(status_code=423, detail=HELD_GOVERNANCE)


@router.get("/interest")
async def trust_interest_mine(user: dict | None = Depends(get_current_user)):
    """G70 (FU-2919) - the caller's own invitations to express interest, and their own words; held (H20)."""
    _require_governance_open(user)
    try:
        return my_invitations(user)
    except (StoreUnavailable, TrustRefused) as e:
        raise http(e) from None


@router.post("/interest/{invite_id}")
async def trust_interest_express(invite_id: str, req: InterestIn, user: dict | None = Depends(get_current_user)):
    """G70 (FU-2919) - the invited adult's words, kept for the Owner only; words null erases them; held (H20)."""
    _require_governance_open(user)
    try:
        return express(invite_id, req.words, user)
    except (StoreUnavailable, TrustRefused) as e:
        raise http(e) from None


@router.get("/interest/all")
async def trust_interest_owner(user: dict | None = Depends(get_current_user)):
    """G70 (FU-2919) - every invitation and its words, the Owner's alone; held (H20)."""
    _require_governance_open(user)
    try:
        person_of(user, admin=True)
        return interest_for_owner()
    except (StoreUnavailable, TrustRefused) as e:
        raise http(e) from None


@router.post("/real-gift")
async def trust_real_gift(req: RealGift, user: dict | None = Depends(get_current_user)):
    """W1921 clause 3 (X13) - real-money giving, built and held behind REAL_MONEY_ENABLED (H25): always refused 423
    in this tree, before anything is read, kept or posted."""
    try:
        return real_money_gift(req.purpose, req.amount_minor, user)
    except TrustRefused as e:
        raise http(e) from None


def main(argv=None) -> int:
    import sys
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) == 3 and args[0] == "invite":
        try:
            inv = invite(args[1], args[2])
        except (TrustRefused, StoreUnavailable) as e:
            print(f"refused: {e}")
            return 1
        print(f"invited: {args[1]} to {TIERS[inv['tier']]} ({inv['invite_id']})")
        return 0
    if len(args) != 3 or args[0] != "established":
        print("usage: python -m agentic_core.economy.qep_trust established <body_id> <YYYY-MM-DD>\n"
              "       python -m agentic_core.economy.qep_trust invite <account> <tier_id>")
        return 2
    try:
        rec = record_dated(args[1], args[2])
    except (TrustRefused, StoreUnavailable) as e:
        print(f"refused: {e}")
        return 1
    print(f"recorded: {args[1]} established on {rec['established_on']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
