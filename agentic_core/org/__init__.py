"""AN ORGANISATION'S OWN RECORDS (P9; merged round R02 first: W2202, W2203).

membership.py - members(vsb_id): the one membership every organisational record is scoped by, read from the entity's
own record and its seats at every call (W2202). view.py - the entity's organisation view: its seats, what each AI seat
can run as the capability census says, open assignments by seat and vacancies, every figure with where it came from
(W2203). Nothing here starts a background task, scores or watches a person, or reaches the religious domain (W2200's
censuses hold this package).
"""


def erase_hook(name, acct) -> int:
    """G17 (W2206, W2208, W2209, W2213, W2214) - THE ERASURE'S ONE HOOK for the organisation's records this round adds,
    a row of the one hook table (agentic_core/auth/erase_person.py HOOKS, row "org_g17"; integration I7): the AI roles
    and drafts, the assignments, the knowledge records and their derived answers, and a meeting's recordings, turns and
    summaries (with "a participant" in adopted minutes, MQ21, and the live rooms of this process). Each store is read
    whole first; one that cannot be read stops the erasure (retention.Refused), said. Nothing is deleted."""
    from agentic_core.config import StoreUnavailable
    from agentic_core.org import ai_participant, assignments, knowledge, meeting_store
    aid = (acct or {}).get("user_id") if isinstance(acct, dict) else None
    if not isinstance(aid, str) or not aid:
        return 0
    n = 0
    try:
        for mod in (ai_participant, assignments, knowledge, meeting_store):
            n += int(mod.erase(aid) or 0)
    except StoreUnavailable as e:
        from agentic_core.retention import Refused as _R
        raise _R(f"an organisation store could not be read whole ({str(e)[:160]})") from None
    return n
