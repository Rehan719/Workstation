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
#  a store of the platform's own, which no person's or business's bundle carries and none may bring
#  FU-9906 - the books of money: a copy may go back over a later entry only when a person was told how many it loses
BOOKS = ("sole_trader_pack/*", "economy/*", "economy_*", "economy_funding/*", "economy_obligations/*", "qep_trust/*",
         "capital_fund.json", "revenue_events.json", "people/pay_runs.json")
PLATFORM_ALONE = ("scholar_*.json", "child_*.json", "ops_approvals.json", "organism_suspension.json", "lab/STOP",
                  "outside_signin.json", "care/reviewers.json", "teacher_vetting.json")
#  looked at: the words are there, and the comparison with the live store, or another guard, answers for it
LOOKED_AT: Dict[str, str] = {
    "people/seats.json": "a seat suspended, ended or given to another person since is read by the comparison (a snapshot must give "
                         "the seats back after a loss: FU-9906); an erased person's place, by the journal's replay",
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


def _size(v: Any) -> int:
    return max(1, len(v)) if isinstance(v, (list, dict)) else 1
