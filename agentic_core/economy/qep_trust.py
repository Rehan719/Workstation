"""QEP'S OWN BOOKS, KEPT AS A TRUST (merged round G56: W1921, P6.11 clauses 1-7; FU-2831; holds H18, H20, H25).

The Owner's rulings of 2026-11-29, in the Owner's words: "I want QEP P6.11 Donations and stewardship, in virtual WST to
be separate to to Workstation ie QEP must act as a trust that has its separate accounting open and transparent"
(about 05:00 UTC) and "QEP must be its own entity treat it as a trust separate to and nested in Workstation with its own
accounting" (about 13:10 UTC).

1. ONE TRUST ENTITY, HOSTED BY THE WORKSTATION (TRUST_ID). It is not a Workstation entity (no record in the entity
   store, no waterfall, no owner share) and it keeps ITS OWN LEDGER (ledger_path(): data_path("qep_trust",
   "ledger.json")), which is never the Workstation's books (agentic_core/economy/ledger.py, one file a VSB) nor the
   shared Capital Fund (agentic_core/api/capital_fund.py). Nothing is posted between them: this ledger takes only its
   own chart (CHART: held, given and spent, each by purpose) and its own sources (SOURCES), and the Workstation's
   ledger refuses a posting sourced from here or made for TRUST_ID (ledger.posting_refusal; G56). The Capital Fund
   takes nothing from QEP and allocates nothing to it (capital_fund.NEVER_JOINS_THE_FUND). A movement between the
   trust and the Workstation would be an approved, purpose-named grant or charge (the ruling of 13:10); none is built
   in this round, so none can be made.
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
KINDS = {"held": "asset", "given": "income", "spent": "expense"}
CHART = {f"{k}:{p}": t for p in PURPOSES for k, t in KINDS.items()}
SOURCES = ("trust_gift", "trust_spend")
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
IMPACT_SAID = ("No impact figure is recorded for QEP yet, so none is shown and none is inferred: an impact figure is "
               "published here only once it is measured.")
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
            "gifts": [], "spends": []}


def _read() -> Dict[str, Any]:
    doc = read_json_strict(ledger_path(), _new, expect=dict)
    for k, t in (("accounts", dict), ("postings", list), ("gifts", list), ("spends", list)):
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
def give(channel: str, amount_wst: Any, user) -> Dict[str, Any]:
    """A gift through one of the existing routes, booked to that channel's purpose in QEP's own ledger."""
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
                "channel": channel, "given_by": giver, "posting_id": p["posting_id"]}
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
                              "giver learns another's gift")}


def mine(user) -> Dict[str, Any]:
    """A giver's own statement: their own gifts, by purpose, and nothing of anyone else's."""
    giver = giver_of(user)
    doc = _read()
    own = [{k: g[k] for k in ("gift_id", "at", "purpose", "amount_wst", "channel")}
           for g in doc["gifts"] if g.get("given_by") == giver]
    by = {p: round(sum(g["amount_wst"] for g in own if g["purpose"] == p), 2) for p in PURPOSES}
    return {"trust_id": TRUST_ID, "gifts": own, "by_purpose_wst": by, "total_wst": round(sum(by.values()), 2),
            "currency": VIRTUAL, "said": SAID, "status_said": NO_STATUS}


# ── spending (clause 5: a person approves each spend) ─────────────────────────────────────────────────────────────
def propose_spend(given: Any, who: str) -> Dict[str, Any]:
    if not isinstance(given, dict) or set(given) - {"purpose", "spent_on", "amount_wst", "what_for"}:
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
          "proposed_at": _now(), "decided_by": None, "decided_at": None, "posting_id": None}
    with store_lock(ledger_path()):
        doc = _read()
        if len(doc["spends"]) >= SPENDS_MOST:
            raise TrustRefused(f"QEP's ledger holds {SPENDS_MOST} spends, the most it keeps.", 409)
        doc["spends"].append(sp)
        atomic_write_json(ledger_path(), doc)
    return sp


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
                round(v["held"] - v["given"] + v["spent"], 2) == 0 for v in by.values())},
            "spends": [{k: s[k] for k in ("spend_id", "purpose", "amount_wst", "what_for", "state", "proposed_at",
                                          "decided_at")} for s in doc["spends"]],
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
    months: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for p in doc["postings"]:
        m = str(p.get("at", ""))[:7]
        if not re.fullmatch(r"\d{4}-\d{2}", m) or m >= this_month:
            continue
        row = months.setdefault(m, {"income": {}, "spending": {}})
        side = "income" if p["source"] == "trust_gift" else "spending"
        c = row[side].setdefault(p["purpose"], {"amount_wst": 0.0, "count": 0, "keys": set()})
        c["amount_wst"] = round(c["amount_wst"] + p["amount_wst"], 2)
        c["count"] += 1
        c["keys"].add(gifts.get(p["posting_id"], {}).get("given_by") if side == "income" else p["posting_id"])
    out_months = []
    totals = {"income": {q: 0.0 for q in PURPOSES}, "spending": {q: 0.0 for q in PURPOSES}}
    for m in sorted(months):
        rec = {"month": m}
        for side in ("income", "spending"):
            cells = {q: {"amount_wst": months[m][side].get(q, {}).get("amount_wst", 0.0),
                         "count": months[m][side].get(q, {}).get("count", 0),
                         "keys": set(months[m][side].get(q, {}).get("keys", ())),
                         "n": len(months[m][side].get(q, {}).get("keys", ()))} for q in PURPOSES}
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
    return {"trust_id": TRUST_ID, "purposes": {q: v["label"] for q, v in PURPOSES.items()}, "months": out_months,
            "totals_shown_wst": {s: {**t, "all": round(sum(t.values()), 2)} for s, t in totals.items()},
            "open_month_shown": False, "minimum_count": MIN_COUNT, "impact": None, "impact_said": IMPACT_SAID,
            "currency": VIRTUAL, "said": PUBLISHED_SAID, "status_said": NO_STATUS, "generated_from": "QEP's own ledger"}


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
        for s in doc["spends"]:
            for f in ("proposed_by", "decided_by"):
                if s.get(f) in keys:
                    s[f] = ERASED
                    n += 1
        if n:
            atomic_write_json(ledger_path(), doc)
    return n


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
    if len(args) != 3 or args[0] != "established":
        print("usage: python -m agentic_core.economy.qep_trust established <body_id> <YYYY-MM-DD>")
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
