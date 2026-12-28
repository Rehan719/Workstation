"""WHOSE NO AN OLDER COPY WOULD UNDO (G188, FU-3551) - the stores in which a later record shuts what an earlier one opened: a
scholar's return of a pack, a guardian's or a learner's withdrawal of consent, a refused approval, an ended account, a revoked
key, an erased person. The Owner's own records are agentic_core/owner_stores.py's.

One list, one rule, on every way back in:

- A LOCAL SNAPSHOT (agentic_core/ops/snapshots.py): none of these is put back over the live one, nor is what that module's own
  tables name (NEVER_RESTORED and the rest). Every other JSON store is held against the live one first, by the rule a bundle's
  restore already has (agentic_core/migration/restore.py _ended_in): a copy holding in force what a person has since ended,
  withdrawn, refused or decided is refused.
- A BUNDLE (agentic_core/migration/restore.py): the stores of PLATFORM_ALONE are no person's to bring, so a row of one is
  refused; every other row is held against the live store there.
- A BACKUP ARCHIVE (scripts/backup_stores.py): where the live data folder it was made from is still there, the live copy of
  each of these goes into the restored folder and the archive's is put aside under another name. Where it is not, nothing can
  tell what was ended since: a store marked "closed" is put aside, because without it nothing is open; the rest are put back
  and said; and child mode is closed until each guardian is asked (child_accounts.close_child_mode), because a child's store
  with no withdrawal in it opens. So is it where the live folder is there but is itself older than the archive, or lacks or
  cannot read a store that says who may reach a child (CHILD_STORES).

A store added later whose words in the retention register speak of consent, withdrawal, revocation or an end is red until it
is judged here (integration_tests/test_g188_older_copies.py): in ROWS, or in LOOKED_AT with why the live comparison is enough."""
from __future__ import annotations

import fnmatch
import json
from collections import Counter
from typing import Any, Dict, Optional, Tuple

from agentic_core.owner_stores import as_on_disk

CLOSED, KEPT = "closed", "kept"
#  the store (its path under the data folder) -> (whose no it holds, what the store is without: CLOSED or KEPT)
ROWS: Dict[str, Tuple[str, str]] = {
    "scholar_pack_decisions.json": ("a scholar's return of a pack approved before", CLOSED),
    "scholar_review.json": ("a scholar's return of a text approved before", CLOSED),
    "scholar_roster.json": ("a scholar taken off the roster, who could decide again", KEPT),
    "scholar_roster_retired.json": ("the record of the scholars taken off the roster", KEPT),
    #  no withdrawal in it reads as a consent that stands, so it is never put aside: child mode is closed instead
    "child_consent.json": ("a guardian's withdrawal of consent, and each switch they turned off", KEPT),
    "child_facts.json": ("a guardian's limits on their child, and what was erased", KEPT),
    "child_codes.json": ("a child's one-time code already used", CLOSED),
    "qep_consent/*": ("a learner's withdrawal of the opt-in", CLOSED),
    "qep_count_permissions.json": ("a learner's or a teacher's withdrawal of leave to be counted", CLOSED),
    "qep_circle.json": ("a learner who left a circle, and a share they ended", KEPT),
    "qep_circle_recordings/*": ("a recording a learner stopped sharing", KEPT),
    "recitation_calibration_set.json": ("a reciter's consent, withdrawn", CLOSED),
    "recitation_calibration.json": ("figures made from a reciter's recording, deleted when they withdrew", CLOSED),
    "ask_scholar_ai_answers.json": ("a reviewer's verdict against an answer", KEPT),
    "people/platform_roster.json": ("a seat retired or held", KEPT),
    "qep_community.json": ("a post its author or a moderator removed", KEPT),
    "qep_moderation.json": ("a moderator whose turn ended, and each decision", KEPT),
    "qep_institutions.json": ("a member taken out of an institution", KEPT),
    "qep_teachers.json": ("a teacher taken off the record", KEPT),
    "teacher_vetting.json": ("a teacher's link to a child, ended", KEPT),
    "qep_translations.json": ("a reviewer taken off the roster, and a proposal declined", KEPT),
    "outside_signin.json": ("a link to an outside sign-in the person took away", KEPT),
    "qep_launch_nonces.json": ("a launch message already used", KEPT),
    "data_complaints.json": ("what a complaint said, removed when its person asked, and an answer put right", KEPT),
    "accessibility_reports.json": ("a report's words, removed when its person asked", KEPT),
    "record_returns.json": ("an offered record the person declined", KEPT),
    "care/holds.json": ("a care reviewer's decision on a held score", KEPT),
    "care/reviewers.json": ("a care reviewer taken off the list", KEPT),
    "change_control/*": ("a change refused or withdrawn, whose earlier state could be approved again", KEPT),
    "ops_approvals.json": ("a single-use approval already used, and a refusal", KEPT),
    "organism_suspension.json": ("a stop set on the platform", KEPT),
    "lab/STOP": ("a stop set on the lab", KEPT),
    "mcp/*": ("an outside tool suspended or revoked, and an approved call already made", KEPT),
    "interop/*": ("a peer's task refused, and a push or a payment already ended or used", KEPT),
}
#  the stores that say who may reach a child: where one of them cannot be held against a live copy, child mode is closed
CHILD_STORES = ("child_consent.json", "child_facts.json", "users.json", "teacher_vetting.json")
#  a file whose name begins so, beside the consent store, closes child mode to every child (child_accounts). A restore makes
#  it before it writes anything else and takes it away last, so a folder whose restore did not finish is closed if it is
#  served all the same
CHILD_CLOSED = "child_consent.older-copy"
CHILD_CLOSED_SAID = ("The consent records were put back from a backup, which may be older than a change your guardian made, so "
                     "child mode is closed until the Owner has asked them.")
ASK_COMMAND = "python -m agentic_core.auth.review_accounts"
#  only added to, so two copies are joined and neither loses a line; and a live store that is gone was lost, never ended
JOINED = ("erasure_journal.jsonl", "safeguarding_queue.jsonl")
LOST_NOT_ENDED = ("child_consent.json", "child_facts.json", *JOINED)
#  G193 (FU-3553) - the stores of ROWS in which every decision is a line added and none is ever taken out: where each keeps them. A
#  live copy that lacks one the archive holds is an older copy, or was cut, whatever day its file bears
ADDED_TO: Dict[str, Any] = {
    "scholar_pack_decisions.json": lambda d: d,
    "people/platform_roster.json": lambda d: d,
    "qep_consent/*": lambda d: d["entries"],
    "qep_moderation.json": lambda d: [{"id": x["id"]} for part in ("decisions", "appeals") for x in d.get(part) or []],
    "scholar_review.json": lambda d: [{"key": k, "state": h.get("state"), "at": h.get("reviewed_at")} for k, r in d.items()
                                      if isinstance(r, dict) for h in [*(r.get("history") or []), r] if h.get("reviewed_at")],
}
#  FU-3821 - the books of money: a copy may go back over a later entry only when a person was told how many it loses
BOOKS = ("sole_trader_pack/*", "economy/*", "economy_*", "economy_funding/*", "economy_obligations/*", "qep_trust/*",
         "capital_fund.json", "revenue_events.json", "people/pay_runs.json", "token_ledger_snapshot.json")
#  review 1 of FU-3821 - the books that hold the two sides of one act (a pay run and its postings, a transfer and what it queued, an
#  allocation): one of them from another day than the rest is two books that disagree
JOINT = ("economy/*", "economy_invoices.json", "economy_owner_payments.json", "economy_owner_accruals_pending.json",
         "economy_pending_transfers.json", "economy_ventures_portfolio.json", "qep_trust/ledger.json", "capital_fund.json",
         "revenue_events.json", "people/pay_runs.json", "token_ledger_snapshot.json")
#  a store of the platform's own, which no person's or business's bundle carries and none may bring
PLATFORM_ALONE = ("scholar_*.json", "child_*.json", "ops_approvals.json", "organism_suspension.json", "lab/STOP",
                  "outside_signin.json", "care/reviewers.json", "teacher_vetting.json", "data_complaints.json",
                  "accessibility_reports.json")
#  looked at: the words are there, and the comparison with the live store, or another guard, answers for it
LOOKED_AT: Dict[str, str] = {
    "people/seats.json": "a seat suspended, ended or given to another person since is read by the comparison (a snapshot must give "
                         "the seats back after a loss: FU-3821); an erased person's place, by the journal's replay",
    "agent_registry": "a retired agent keeps its row with retired_at, which the comparison with the live store reads",
    "computed:agentic_core/economy/obligations.py:_path": "a withdrawn entry keeps its row and its state, which the comparison "
                                                          "reads",
    "agents/acp_runs.json": "a run that is over: nothing opens on it",
    "admin_actions.jsonl": "a history of what was done: nothing opens on it",
    "second_factor.key": "a key: no snapshot copies it, and a backup's restore takes the live one",
    "ops_observations.json": "the machine's own readings: no person's word is in it",
    "ops_alerts.json": "the machine's own alerts: a closed one raised again is read again, and opens nothing",
    "computed:agentic_core/org/imported_people.py:_imported_path": "the word is of fields it refuses to hold",
    "ivva/returns": "each named by its own digest and never changed; what is taken of them is recorded elsewhere",
}


def _match(rel: str, pattern: str) -> bool:
    rel = rel.casefold()
    return fnmatch.fnmatchcase(rel, pattern.casefold())


def norm(rel: Any) -> str:
    """A path as a disk reads it (agentic_core/owner_stores.py as_on_disk: the steps, a stream, a trailing dot or space)."""
    return as_on_disk(rel)


def row(rel: Any) -> Optional[Tuple[str, str]]:
    """(whose no, what the store is without) for a store of ROWS, or None. A lock beside one holds nothing."""
    r = norm(rel)
    if r.casefold().endswith(".lock"):
        return None
    return next((v for k, v in ROWS.items() if _match(r, k)), None)


def said(rel: Any) -> Optional[str]:
    """Why a snapshot never puts this store back, in words, or None."""
    r = row(rel)
    return None if r is None else (f"this store holds {r[0]}: an older copy could undo it, so no restore of a snapshot puts it "
                                   "back; it is recovered only by the Owner's restore of the disk or of a backup")


def platform_alone(rel: Any) -> bool:
    return any(_match(norm(rel), p) for p in PLATFORM_ALONE)


def lacks(rel: Any, was: Any, now: Any) -> bool:
    """Whether NOW, a live copy of a store that is only added to, lacks a decision WAS holds. One that is empty, or whose shape is not
    the store's, lacks them all (review 1: it was taken for the newer copy, and the archive's decisions put aside); one that is not
    there or does not read (None) says nothing."""
    rows = next((f for k, f in ADDED_TO.items() if _match(norm(rel), k)), None)
    if rows is None or not was or now is None:
        return False

    def held(d):
        try:
            h = rows(d)
            return {json.dumps(r, sort_keys=True, default=str) for r in h} if isinstance(h, list) else set()
        except (AttributeError, KeyError, TypeError):
            return set()
    return not held(was) <= held(now)


def is_book(rel: Any) -> bool:
    return any(_match(norm(rel), p) for p in BOOKS)


def lost_by(was: Any, now: Any) -> int:
    """How many entries or fields of the store as it is now an older copy of it does not hold as they are: what putting the
    copy back would lose. A list's rows are told by their whole content, wherever they stand."""
    if isinstance(now, dict) and isinstance(was, dict):
        return sum(lost_by(was[k], v) if k in was else _size(v) for k, v in now.items())
    if isinstance(now, list) and isinstance(was, list):
        a, b = (Counter(json.dumps(r, sort_keys=True, default=str) for r in rows) for rows in (was, now))
        return sum((b - a).values())
    return 0 if was == now else 1


def is_joint(rel: Any) -> bool:
    """Whether the store is one of the books that share their entries. A lock beside one is none."""
    r = norm(rel)
    return not r.casefold().endswith((".lock", ".tmp")) and any(_match(r, p) for p in JOINT)


#  review 2 of FU-3821 - the refusal's way out, by book. Invoices alone have none of their own
_HELD = "; a person decides it at Change Control"
_BOOK = "(POST /api/v1/economy/{{entity}}/books/{}/{{entry}}/reverse)"
REVERSED_BY = {
    #  G193 (FU-3554) - agentic_core/economy/book_reversals.py
    "people/pay_runs.json": "a pay run needs no reversal of its own: each of its lines is a posting, reversed in the entity's own books "
                            "(POST /api/v1/economy/{entity}/postings/{posting}/reverse)" + _HELD,
    "revenue_events.json": "a wrong event is reversed " + _BOOK.format("event") + ", and a sale whole, by its receipt" + _HELD,
    "economy_owner_payments.json": "a wrong payout is reversed " + _BOOK.format("payout") + ", and a wrong share with its posting "
                                   + _BOOK.format("accrual") + _HELD,
    "economy_owner_accruals_pending.json": "a share that waits is accrued by the next cycle, and is then reversed with its posting "
                                           + _BOOK.format("accrual") + _HELD,
    "economy_ventures_portfolio.json": "a wrong return is reversed " + _BOOK.format("return") + _HELD,
    "token_ledger_snapshot.json": "a wrong sale is reversed whole, by its receipt " + _BOOK.format("sale") + _HELD,
    "qep_trust/ledger.json": "a wrong gift or spend is answered by a spend that names its posting (POST /api/v1/qep/trust/spends "
                             "with `reverses`), which the Owner approves; a wrong grant by a charge, and a wrong charge by a grant",
    "economy/*": "a wrong posting is reversed in the entity's own books (POST /api/v1/economy/{entity}/postings/{posting}/reverse), and a "
                 "transfer is answered by a transfer back; a person decides each at Change Control",
    "capital_fund.json": "a wrong allocation is reversed (POST /api/v1/fund/allocations/{allocation}/reverse); a person "
                         "decides it at Change Control",
    "economy_pending_transfers.json": "a wrong transfer is answered by a transfer back between the two entities; a person decides it "
                                      "at Change Control",
}
NO_REVERSAL = ("this book has no reversal of its own: what it posted in an entity's books can be reversed there, and what stands in this "
               "one is the Owner's to settle by hand")


def way_out(rel: Any) -> str:
    """What a person can do about a wrong entry in a joint book that is not put back; "" for any other store."""
    return next((w for p, w in REVERSED_BY.items() if _match(norm(rel), p)), NO_REVERSAL) if is_joint(rel) else ""


#  totals that only grow, each time money is paid out or taken into a cycle, and rows made only when money moved
_GROWS = ("paid_out", "consumed_total_wst", "recycled_total_wst", "cycle_contributions_total_wst")
_ROWS_OF_MONEY = ("postings", "allocations")


def _reversals(v: Any) -> set:
    return {r.get("id") for r in v if isinstance(r, dict) and r.get("reverses")} if isinstance(v, list) else set()


def moved_since(was: Any, now: Any) -> Optional[str]:
    """Review 1 of FU-3821 - whether money moved in a joint book after the copy was taken, so that the copy would hold it unspent, or
    count it a second time, while its other side stands in another book. None when nothing moved."""
    said = "money was paid, posted or allocated"
    if isinstance(now, dict):
        was = was if isinstance(was, dict) else {}
        if now.get("status") in ("releasing", "released") and was.get("status") != now["status"]:
            return "a pay run was released"
        #  the wallets: each charge and each credit moves this mark, and a refund lowers what was consumed again
        if isinstance(now.get("last_tx_hash"), str) and was.get("last_tx_hash") != now["last_tx_hash"]:
            return "a wallet was charged or credited"
        for k in _GROWS:
            if _number(now.get(k)) > _number(was.get(k)) + 0.004:
                return "money was paid out or taken into a cycle"
        for k in _ROWS_OF_MONEY:
            if isinstance(now.get(k), list) and _ids(now[k]) - _ids(was.get(k)):
                return said
        #  G193 (FU-3554) - a copy without a reversal would hold the wrong entry as if it stood, and let it be answered twice
        if any(_reversals(v) - _reversals(was.get(k)) for k, v in now.items()):
            return "an entry was reversed"
        return next((w for k, v in now.items() if isinstance(v, (dict, list)) for w in [moved_since(was.get(k), v)] if w), None)
    if isinstance(now, list):
        if _reversals(now) - _reversals(was):
            return "an entry was reversed"
        #  a recognised event waits until a cycle takes it; one that is taken may be dropped from the store later
        there = {r["id"]: r for r in now if isinstance(r, dict) and isinstance(r.get("id"), str)}
        for r in was if isinstance(was, list) else ():
            if isinstance(r, dict) and r.get("consumed") is False and there.get(r.get("id"), {}).get("consumed") is not False:
                return "a cycle took an entry that waited"
    return None


def _number(v: Any) -> float:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.0


def _ids(rows: Any) -> set:
    return {str(r.get("posting_id") or r.get("allocation_id") or r.get("id") or json.dumps(r, sort_keys=True, default=str))
            for r in (rows if isinstance(rows, list) else ()) if isinstance(r, dict)}


def held_again(was: Any, now: Any) -> Optional[str]:
    """Review 1 of FU-3821 - whether the copy of the seats (people/seats.json) gives a seat back to a person who does not hold it
    now: the holder is compared, not the length of the seat's past, which an erasure shortens."""
    for ent, seats in was.items() if isinstance(was, dict) and isinstance(now, dict) else ():
        for seat, a in seats.items() if isinstance(seats, dict) and isinstance(now.get(ent), dict) else ():
            b = now[ent].get(seat)
            if not (isinstance(a, dict) and isinstance(b, dict) and a.get("kind") == "person") or a.get("state") in ("ended", "suspended"):
                continue
            if b.get("state") in ("ended", "suspended") or any(a.get(k) != b.get(k) for k in ("account_id", "entered_at")):
                return "a person's place was ended or suspended"
    return None


def _size(v: Any) -> int:
    return max(1, len(v)) if isinstance(v, (list, dict)) else 1
