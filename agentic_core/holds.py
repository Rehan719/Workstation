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
import pathlib
import time

REGISTER = pathlib.Path(__file__).resolve().parents[1] / "docs" / "HOLDS_REGISTER.json"
BAND = "Review access: not released to the public"
#  review 2 - never opened here, whatever the register file says (it can be edited by hand on the machine): sign-in with
#  an outside identity provider comes before any account is known, and real money is a tree switch
NEVER_OPENS = ("H10", "H25")
HELD_TEXT = "built, held from the public, ON for review-access accounts"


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
    return isinstance(on, str) and len(on) == 10 and on <= time.strftime("%Y-%m-%d", time.gmtime())


def review_opened() -> list:
    """The built rows a review account sees opened, for the log."""
    try:
        return sorted(k for k, r in rows().items() if r.get("built") and r.get("opens_for_review_accounts"))
    except Exception:                       # noqa: BLE001 - the log line says the register was not read
        return ["the holds register could not be read"]


def is_open(hold_id: str, user) -> bool:
    """Whether this hold opens for this signed-in account as a review account: see the module's words."""
    try:
        table = rows()
    except Exception:                       # noqa: BLE001 - review 2: a register not read whole opens nothing (423)
        return False
    r = table[hold_id]                      # a hold id the register does not hold raises KeyError: a site's defect
    if hold_id in NEVER_OPENS or not isinstance(r, dict) or r.get("opens_for_review_accounts") is not True:
        return False
    from agentic_core.auth import core
    kind = core.review_account_kind(user)
    if kind is None:
        return False
    try:
        from agentic_core.auth import review_accounts
        review_accounts.record_use(user, hold_id, kind)
    except Exception:                       # noqa: BLE001 - a use that cannot be counted opens nothing
        return False
    return True
