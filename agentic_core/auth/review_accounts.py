"""The Owner's review accounts, made on the machine that holds the users store (W1950, P6.20).

THE OWNER'S RULING of 28 Nov 2026 ~22:20 UK: no per-account grant system. Three accounts the Owner signs in with, so
that each kind of user's view is seen as that user would see it: (1) the existing administrator account, which this
command never touches; (2) an adult learner account; (3) a child learner account, a made-up child under 13, with the
Owner's adult account as its guardian and the guardian's consent recorded. Reviewers later get accounts of the same
kinds by the same command (--reviewer), revoked in one step. Every built feature held from the public is ON for these
accounts, and for no other (agentic_core/holds.py reads docs/HOLDS_REGISTER.json); nothing is public, and no switch or
tree default changes. Run over SSH on the machine, inside the platform's container, as revoke_access is:

    sudo docker exec -it workstation python -m agentic_core.auth.review_accounts make-adult NAME
    sudo docker exec -it workstation python -m agentic_core.auth.review_accounts make-child NAME --guardian ADULT
    sudo docker exec -it workstation python -m agentic_core.auth.review_accounts list
    sudo docker exec -it workstation python -m agentic_core.auth.review_accounts revoke-all

make-adult takes --reviewer for a reviewer's adult account (role reviewer, so W1672's refusals hold: it never approves
anything), with --days N (1 to 90; 30 when not given) and --scope AREA, once per area (every area when not given): G58
(FU-2666, the Owner's decision C18) - an outside reviewer's access expires and is scoped (auth/core.py
reviewer_access_refusal), and a made-up child under a reviewer carries its guardian's access; make-child takes --age-band (one of AGE_BANDS) and makes the child of the guardian's kind; a child has no password
(G47, FU-2838: it signs in only through its guardian's device session or a one-time code its guardian issues). An
adult's password is read twice without being shown (getpass, at least set_password.MIN_LENGTH characters); a password on the command line
is refused, and none is ever printed, logged or written anywhere but as its hash in the users store. The name is asked
for again before anything is written (and the guardian's too, for make-child; the words revoke-all, for revoke-all).

THE CHECKS, before anything is written: the store is read strictly BEFORE agentic_core.auth.core is imported, and
refused as remove_account refuses it (W1198: not there, not read whole, holding no admin account, another user's);
under the store's own lock it is read whole again. A name is refused when blank, starting with '-', not of NAME_SHAPE,
the admin's, held by an account in any case, reserved (core._reserved_name_refusal) or removed (the names' history,
W1711). A guardian must be an adult review account this command made, not revoked.

MADE-UP CHILDREN ONLY (H24): a child account carries exactly CHILD_FIELDS: synthetic true, a display name from the
fixed invented list CHILD_DISPLAY_NAMES, an age band under 13, the guardian's name and id and the guardian's consent
(who, when, how). No birth date, no photo, no real detail is taken: the command asks for none, and a child record
with any other field, or not marked synthetic while H24 has no dated release, is refused (_refuse_a_real_child).

THE RECORD (append-only, beside the users store): every account made and every revoke-all is a line of LOG_NAME
(who, when, what, by this command, which holds were open for review accounts then); every use of a hold by a review
account is counted once per account, hold and day in USES_NAME (agentic_core/holds.py writes it). The log is never
rewritten: a name it holds stays a review account's, so its records stay marked after a revoke or a removal.
Review 1 - an account's line is written before the store is: when the store write then fails (an OSError, ctrl-C), a
"not-made" line for that account id follows, so its name is not held as a review account's (else whoever is later
given the name would have their records left out of totals). A line cut off by a crash (no line end) was never
finished, so no account followed it: read_log passes over it and log_event cuts it off before the next line.
Review 2 - a kill -9 between the line and the store write leaves a "made" line and no "not-made" one: logged_names
counts a "made" line only for an account id the users store holds or the names' history says was removed. A child's
access lasts only while its guardian is an active adult review account (core.guardian_refusal: at sign-in, at every
request and in is_open), so revoking the guardian alone ends the child's access too. The child's own view (its
screens) is still to come (W1958-W1959): /me and the band say so.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import sys
import time
import uuid

ADMIN = "admin"
COMMAND = "review_accounts"                    # the account's review_made_by: only this command writes it
BY = "the Owner's command on the machine (review_accounts)"
OWNER_KIND = "owner-review"
REVIEWER_KIND = "reviewer"
KINDS = (OWNER_KIND, REVIEWER_KIND)            # approval_pack.REVIEW_ACCOUNT_KINDS, core.REVIEW_ACCOUNT_KINDS
ADULT, CHILD = "adult", "child"
NAME_SHAPE = re.compile(r"[a-z0-9][a-z0-9._-]{2,63}")
LOG_NAME = "review_accounts_log.jsonl"
USES_NAME = "review_access_uses.json"
AGE_BANDS = ("6-7", "8-10", "11-12")           # every band is under 13
CHILD_DISPLAY_NAMES = ("Made-up Child One", "Made-up Child Two", "Made-up Child Three", "Made-up Child Four",
                       "Made-up Child Five", "Made-up Child Six")
CHILD_FIELDS = frozenset({"synthetic", "display_name", "age_band", "under_13", "guardian", "guardian_id", "consent"})
CONSENT_FIELDS = frozenset({"by", "guardian_id", "at", "how"})
CONSENT_HOW = ("attested at the Owner's command on the machine for a made-up child under review (the Owner's "
               "question 56); no real child's consent is taken here")
REVOKE_ALL_WORDS = "revoke-all"
CHILD_NO_PASSWORD = "none: a child signs in through its guardian's device session or the guardian's one-time code (G47)"
USAGE = ("usage: python -m agentic_core.auth.review_accounts make-adult NAME [--reviewer [--days N] [--scope AREA]...] "
         "| make-child NAME --guardian "
         "ADULT [--age-band " + "|".join(AGE_BANDS) + "] | list | ask-guardians | guardian-said CHILD yes|no | close-child-mode "
         "| revoke-all (passwords are asked for, twice, and "
         "never taken from the command line)")


class _Said(str):
    """A reason that already says nothing was changed: _refuse prints it as it is."""


def _refuse(why: str) -> int:
    said = why if isinstance(why, _Said) else f"{why}, so nothing was changed"
    print(f"refused: {said}", file=sys.stderr)
    return 1


def _stamp() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _store():
    from agentic_core.config import data_path
    return data_path("users.json")


def log_path() -> pathlib.Path:
    """The append-only review-accounts log, beside the users store."""
    return pathlib.Path(_store()).with_name(LOG_NAME)


def uses_path() -> pathlib.Path:
    return pathlib.Path(_store()).with_name(USES_NAME)


def _whole(store):
    """The store read whole, or None and why not: as remove_account._removable refuses a store (W1198), with no account
    asked for."""
    from agentic_core.auth.remove_account import _owner
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        users = read_json_strict(store, None, dict)
    except StoreUnavailable as exc:
        return None, f"the users store could not be read whole ({exc.problem})"
    if users is None:
        return None, "there is no users store on the data disk"
    owner = _owner(store) if os.name == "posix" else None
    if owner is not None and owner != os.geteuid():
        return None, _Said(f"the users store belongs to uid {owner}, not to the command's uid {os.geteuid()}, so "
                           "nothing was changed: run it as the platform's user, as docker exec does by default")
    if not isinstance(users.get(ADMIN), dict):
        return None, _Said("the users store holds no admin account, so it is not the platform's, and nothing was "
                           "changed: restore the data disk (step 9)")
    return users, None


def is_review_account(acct) -> bool:
    """Whether a stored account is one this command made: its kind, its maker and its mode, read from the store."""
    return (isinstance(acct, dict) and acct.get("account_kind") in KINDS and acct.get("review_made_by") == COMMAND
            and acct.get("review_mode") in (ADULT, CHILD))


def _name_refusal(users: dict, name: str):
    if not isinstance(name, str) or not name.strip() or name.startswith("-"):
        return "the name is blank or starts with '-'"
    if not NAME_SHAPE.fullmatch(name):
        return f"{name!r} is not a name this command makes (3 to 64 of a-z, 0-9, '.', '_' and '-', from a letter or digit)"
    if name == ADMIN:
        return "the admin account is never made or changed here: it is the account the Owner already signs in with"
    if any(str(k).casefold() == name.casefold() for k in users):
        return f"an account already holds the name {name!r}"
    from agentic_core.auth import core
    why = core._reserved_name_refusal(name, admin_register=False)   # W2702 review 1: the sign-in-off owner's name too
    return why.rstrip(".").removesuffix(". Nothing was created") if why else None


def _refuse_a_real_child(child) -> str | None:
    """H24 - only a made-up child: exactly CHILD_FIELDS, marked synthetic, a band under 13, a name from the invented
    list, the consent's own fields. While H24 has no dated release of the Owner's, nothing else is a child account."""
    from agentic_core import holds
    if not isinstance(child, dict) or set(child) != CHILD_FIELDS:
        return "a child account carries exactly the made-up child's fields (no birth date, photo or real detail)"
    if child.get("synthetic") is not True and not holds.released("H24"):
        return "a child account must be a made-up child's (synthetic) while child accounts are held (H24)"
    if child.get("age_band") not in AGE_BANDS or child.get("under_13") is not True:
        return f"a child's age band is one of {', '.join(AGE_BANDS)}"
    if child.get("display_name") not in CHILD_DISPLAY_NAMES:
        return "a child's display name comes from the fixed invented list"
    c = child.get("consent")
    if not isinstance(c, dict) or set(c) != CONSENT_FIELDS or c.get("by") != child.get("guardian"):
        return "a child account carries its guardian's consent record"
    return None


def _guardian(users: dict, name: str):
    g = users.get(name)
    if not is_review_account(g) or g.get("review_mode") != ADULT:
        return None, f"{name!r} is not an adult review account this command made, so it cannot be a child's guardian"
    from agentic_core.auth import core
    if core.access_revoked(g):
        return None, f"{name!r}'s access was revoked, so it cannot be a child's guardian"
    return g, None


def _child_record(users: dict, guardian: dict, band: str) -> dict:
    taken = {(u.get("child") or {}).get("display_name") for u in users.values() if isinstance(u, dict)}
    shown = next((n for n in CHILD_DISPLAY_NAMES if n not in taken), CHILD_DISPLAY_NAMES[0])
    at = _stamp()
    return {"synthetic": True, "display_name": shown, "age_band": band, "under_13": True,
            "guardian": guardian["username"], "guardian_id": guardian["user_id"],
            "consent": {"by": guardian["username"], "guardian_id": guardian["user_id"], "at": at, "how": CONSENT_HOW}}


def log_event(entry: dict) -> None:
    """One line appended to the review-accounts log, under its own lock, flushed to disk. Raises when it cannot be
    written: an account is not made, nor accounts revoked, without its line."""
    from agentic_core import holds
    from agentic_core.config import store_lock
    line = {"at": _stamp(), "by": BY, **entry, "holds_open_for_review_accounts": holds.review_opened()}
    p = log_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        _cut_an_unfinished_line(p)
        with open(p, "a", encoding="utf-8") as f:
            f.write(json.dumps(line, ensure_ascii=False, sort_keys=True) + "\n")
            f.flush()
            os.fsync(f.fileno())


def _cut_an_unfinished_line(p) -> None:
    """Review 1 - a last line with no line end was cut off by a crash while it was written: the account it was for was
    never made (its store write comes after), so it is cut off here, under the log's lock, before a line is appended."""
    if not p.exists() or p.stat().st_size == 0:
        return
    with open(p, "rb+") as f:
        data = f.read()
        if not data.endswith(b"\n"):
            f.truncate(data.rfind(b"\n") + 1)
            f.flush()
            os.fsync(f.fileno())


def read_log() -> list:
    """The log's lines, oldest first ([] when there is none). A line that is not a JSON object raises ValueError: the
    log is never read as shorter than it is. A last line with no line end was never finished (a crash cut it off, so
    no account followed it) and is passed over."""
    p = log_path()
    if not p.exists():
        return []
    out = []
    lines = p.read_text(encoding="utf-8").split("\n")
    lines.pop()                                   # "" after the last line end, or a line never finished
    for n, ln in enumerate(lines, 1):
        if ln.strip():
            rec = json.loads(ln)
            if not isinstance(rec, dict):
                raise ValueError(f"line {n} of the review-accounts log is not a record")
            out.append(rec)
    return out


def logged_names() -> set:
    """Every name and account id the log says this command made: a review account's for good. Review 2 - a "made" line
    counts only when its account id is one the users store holds, or one the names' history says was removed (W1711),
    so a line left by a kill -9 between the line and the store write (no "not-made" line could follow it) holds no
    name. Raises ValueError when the users store cannot be read whole (503 at the feedback list, never a short total)."""
    log = read_log()
    if not any(rec.get("event") == "made" for rec in log):
        return set()
    real = _ids_ever_held()
    not_made = {str(rec.get("account_id") or "") for rec in log if rec.get("event") == "not-made"}
    held = set()
    for rec in log:
        aid = str(rec.get("account_id") or "")
        if rec.get("event") == "made" and aid not in not_made and aid in real:
            held |= {str(rec.get("account") or ""), aid}
    return held - {""}


def _ids_ever_held() -> set:
    """Review 2 - the account ids the users store holds (read whole) and those the names' history says were removed."""
    from agentic_core.auth import core, names
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        users = read_json_strict(core._USER_STORE, {}, dict)
    except StoreUnavailable as exc:
        raise ValueError("the users store could not be read whole") from exc
    ids = {str(a.get("user_id")) for a in users.values() if isinstance(a, dict) and a.get("user_id")}
    removed = (names.read() or {}).get("removed", {})
    return ids | {str(r.get("user_id")) for r in removed.values() if isinstance(r, dict) and r.get("user_id")}


def _not_made(name: str, account_id: str) -> None:
    """Review 1 - after a store write that raised: when the store does not hold the account, a "not-made" line, so the
    name is not held as a review account's. Best effort: it never hides the store write's own failure."""
    try:
        from agentic_core.auth import core
        from agentic_core.config import read_json_strict
        held = read_json_strict(core._USER_STORE, {}, dict).get(name)
        if not (isinstance(held, dict) and held.get("user_id") == account_id):
            log_event({"event": "not-made", "account": name, "account_id": account_id})
    except Exception:                       # noqa: BLE001 - the store write's failure is the one reported
        pass


def record_use(user: dict, hold_id: str, kind: str) -> None:
    """A use of a hold by a review account, counted once per account, hold and day (agentic_core/holds.py calls it).
    Raises when it cannot be counted: the hold then stays closed."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    day = time.strftime("%Y-%m-%d", time.gmtime())
    p = uses_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    key = f"{day}|{user.get('user_id')}|{hold_id}"
    with store_lock(p):
        uses = read_json_strict(p, {}, dict)
        row = uses.get(key) if isinstance(uses.get(key), dict) else {
            "day": day, "account": user.get("username"), "account_id": user.get("user_id"), "kind": kind,
            "hold": hold_id, "count": 0, "first_at": _stamp(), "by": "agentic_core.holds.is_open"}
        row["count"] = int(row.get("count") or 0) + 1
        row["last_at"] = _stamp()
        uses[key] = row
        atomic_write_json(p, uses)


def make(name: str, *, mode: str, kind: str = OWNER_KIND, guardian: str | None = None, band: str = "8-10",
         hashed: str, days: int | None = None, scope: list | None = None):
    """Make one review account under the store's lock: the store read whole again, every check made, then one write
    and its log line. Returns (the account, None) or (None, why) with nothing written."""
    from fastapi import HTTPException
    from agentic_core.auth import core
    if kind == REVIEWER_KIND and mode == ADULT:            # G58 (FU-2666) - checked before anything is written
        try:
            core.reviewer_access_record(days, scope)
        except ValueError as exc:
            return None, str(exc)
    try:
        with core._users_mutation():
            users, why = _whole(core._USER_STORE)
            if why:
                return None, why
            why = _name_refusal(users, name)
            if why:
                return None, why
            child = None
            if mode == CHILD:
                g, why = _guardian(users, guardian or "")
                if why:
                    return None, why
                kind = g["account_kind"]
                if band not in AGE_BANDS:
                    return None, f"the age band is one of {', '.join(AGE_BANDS)}"
                child = _child_record(users, g, band)
                why = _refuse_a_real_child(child)
                if why:
                    return None, why
            if kind not in KINDS:
                return None, f"the kind is one of {', '.join(KINDS)}"
            #  G47 (FU-2838, P6.19 clause 1) - a child has no password of its own: it signs in only through its
            #  guardian's device session or a one-time code its guardian issues (child_accounts; core.login refuses it)
            pw = ({"hashed_password": None, "password_source": CHILD_NO_PASSWORD} if mode == CHILD else
                  {"hashed_password": hashed, "password_source": "owner-set", "password_set_at": _stamp()})
            acct = {"user_id": str(uuid.uuid4()), "username": name,
                    "role": core.REVIEWER_ROLE if kind == REVIEWER_KIND else "user", **pw,
                    "created_at": _stamp(), "api_keys": [], "account_kind": kind, "review_made_by": COMMAND,
                    "review_mode": mode}
            if kind == REVIEWER_KIND:            # G58 (FU-2666) - an outside reviewer's access expires and is scoped
                if mode == CHILD:                # a made-up child under a reviewer carries its guardian's access
                    acct[core.REVIEWER_ACCESS] = dict(g.get(core.REVIEWER_ACCESS) or {})
                else:
                    acct[core.REVIEWER_ACCESS] = core.reviewer_access_record(days, scope, by=BY)
            if child is not None:
                acct["child"] = child
                from agentic_core.auth import child_accounts as _ca188       # G188 - the consent's own row, before the account
                _ca188.begin(acct)
                acct[_ca188.CONSENT_ROW] = True
            log_event({"event": "made", "account": name, "account_id": acct["user_id"], "kind": kind, "mode": mode,
                       **({"guardian": child["guardian"], "consent_at": child["consent"]["at"]} if child else {})})
            users[name] = acct
            try:
                core._save_users(users)
            except BaseException:           # an OSError, or ctrl-C: the line just written is for no account
                _not_made(name, acct["user_id"])
                raise
            if acct["role"] == core.REVIEWER_ROLE:
                from agentic_core.auth import names as _names
                _names.record_reviewer(name, acct["user_id"], users)     # W1711 - a reviewer's records stay one's
    except HTTPException as exc:
        return None, f"the users store stayed locked by another writer ({exc.detail})"
    except (OSError, ValueError) as exc:
        return None, f"the users store or the review-accounts log could not be written ({exc.__class__.__name__})"
    return acct, None


def revoke_all():
    """Every review account this command made revoked in ONE write of the users store (core.revoke_access: no sign-in,
    every token and key refused from its next request), and one log line. Returns (names revoked, None) or (None,
    why). The administrator is never one of them; accounts and records are kept."""
    from fastapi import HTTPException
    from agentic_core.auth import core
    try:
        with core._users_mutation():
            users, why = _whole(core._USER_STORE)
            if why:
                return None, why
            live = [n for n, a in users.items() if n != ADMIN and is_review_account(a) and not core.access_revoked(a)
                    and a.get("role") != ADMIN]
            for n in live:
                core.revoke_access(users[n], BY)
            log_event({"event": "revoked-all", "accounts": live})
            if live:
                core._save_users(users)
    except HTTPException as exc:
        return None, f"the users store stayed locked by another writer ({exc.detail})"
    except (OSError, ValueError) as exc:
        return None, f"the users store or the review-accounts log could not be written ({exc.__class__.__name__})"
    return live, None


def listing(users: dict) -> list[str]:
    from agentic_core.auth import core
    out = []
    for n, a in sorted(users.items()):
        if not is_review_account(a):
            continue
        c = a.get("child") or {}
        extra = (f", child {c.get('display_name')} (age band {c.get('age_band')}), guardian {c.get('guardian')}, "
                 f"consent recorded {(c.get('consent') or {}).get('at', '-')}" if a.get("review_mode") == CHILD else "")
        why = core.guardian_refusal(a, users.get)                                                    # review 2
        ended = ("" if not why else ", ACCESS ENDED WITH ITS GUARDIAN'S" if why == core.CHILD_ACCESS_ENDED
                 else ", CONSENT WITHDRAWN" if why == core.CHILD_CONSENT_WITHDRAWN
                 else ", CLOSED UNTIL ITS GUARDIAN IS ASKED (run ask-guardians)")                     # G188
        out.append(f"{n}: kind {a.get('account_kind')}, {a.get('review_mode')} account, role {a.get('role')}, made "
                   f"{a.get('created_at', '-')}{extra}{ended}{', ACCESS REVOKED' if core.access_revoked(a) else ''}")
    return out


def _password(name: str):
    import getpass
    from agentic_core.auth.set_password import MIN_LENGTH
    try:                                    # review 1 - ctrl-C at a prompt is a refusal, not a traceback
        first = getpass.getpass(f"New password for {name}: ")
        if len(first) < MIN_LENGTH:
            return None, f"the password is shorter than {MIN_LENGTH} characters"
        if getpass.getpass("The same password again: ") != first:
            return None, "the two passwords differ"
    except (EOFError, KeyboardInterrupt):
        return None, "the password was not typed"
    return first, None


def _ask(prompt: str, want: str):
    try:
        typed = input(prompt)
    except (EOFError, KeyboardInterrupt):
        return "the confirmation was not typed"
    return None if typed == want else "what was typed again is not the same"


#  G188 (FU-3551) - after a restore it may not be known whether a guardian has said no since: child mode is closed, and the
#  Owner asks each guardian and records each answer here, one child at a time
ASKING = ("ask-guardians", "guardian-said", "close-child-mode")
NOTHING_TO_ASK = "No guardian has to be asked: child mode is not closed to any child's account for that reason."


def _asking(cmd: str, rest: list) -> int:
    if len(rest) != (2 if cmd == "guardian-said" else 0) or (cmd == "guardian-said" and rest[1] not in ("yes", "no")):
        print(USAGE, file=sys.stderr)
        return 2
    _users, why = _whole(_store())
    if why:
        return _refuse(why)
    from fastapi import HTTPException
    from agentic_core.auth import child_accounts as ca
    run = ca.ASK_COMMAND
    try:
        if cmd == "close-child-mode":
            log_event({"event": "child-mode-closed"})
            ca.close_child_mode(why="the Owner's command")
            print(f"Child mode is closed to every child's account until its guardian is asked. Next, run: {run} ask-guardians")
            return 0
        rows = ca.waiting_to_be_asked()
        if cmd == "ask-guardians":
            print(f"{len(rows)} guardian(s) to ask. Ask each one yourself: do you still agree to this child's account?" if rows
                  else NOTHING_TO_ASK)
            for a, stop in rows:
                n = a["username"]
                print(f"- the child's account {n}, whose guardian is {(a.get('child') or {}).get('guardian')}.")
                print(f"    If they say no, or you cannot reach them and want it ended, type: {run} guardian-said {n} no")
                print(f"    If they say yes, type: {run} guardian-said {n} yes" if not stop else
                      "    It cannot be opened again: the guardian's own account has ended.")
            return 0
        name, said = rest
        acct = {a["username"]: a for a, _w in rows}.get(name)
        if acct is None:
            return _refuse(f"{name!r} is not a child whose guardian has to be asked")
        guardian = str((acct.get("child") or {}).get("guardian"))
        why = _ask(f"The guardian said {said} for {name}. Type the child's account name again: ", name) or \
            _ask("Type the guardian's account name, to say it was that guardian who answered: ", guardian)
        if why:
            return _refuse(why)
        log_event({"event": "guardian-asked", "account": name, "account_id": acct["user_id"], "said": said})
        ca.guardian_said(name, said, BY)
        if said == "no":
            print(f"Recorded: the consent for {name} is withdrawn. Its access has ended and its records are erased.")
        else:
            print(f"Recorded: child mode is open to {name} again, and to no other child. Every learning feature and the keeping "
                  "of recordings are switched off, and no teacher is linked to the child. Tell the guardian to sign in, to "
                  "switch on what they want and to look at the time limits. Link a teacher again only if the guardian agrees.")
        left = len(ca.waiting_to_be_asked())
        print(f"{left} guardian(s) still to ask." if left else "Every guardian has been asked.")
        return 0
    except ca.NotChildMode as exc:
        return _refuse(_Said(exc))
    except HTTPException as exc:
        return _refuse(str(exc.detail))
    except (OSError, ValueError) as exc:
        return _refuse(f"the consent records could not be read or written ({type(exc).__name__}). Restore them from the latest "
                       "backup first")


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] in ASKING:                      # G188
        return _asking(args[0], args[1:])
    if not args or args[0] not in ("make-adult", "make-child", "list", REVOKE_ALL_WORDS):
        print(USAGE, file=sys.stderr)
        return 2
    cmd, rest = args[0], args[1:]
    opts = {"--reviewer": False, "--guardian": None, "--age-band": "8-10", "--days": None, "--scope": []}
    named = []
    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--reviewer" and cmd == "make-adult":
            opts[a] = True
        elif a in ("--guardian", "--age-band") and cmd == "make-child" and i + 1 < len(rest):
            opts[a] = rest[i + 1]
            i += 1
        elif a in ("--days", "--scope") and cmd == "make-adult" and i + 1 < len(rest):   # G58 (FU-2666)
            if a == "--scope":
                opts[a].append(rest[i + 1])
            else:
                opts[a] = rest[i + 1]
            i += 1
        elif a.startswith("-"):
            print(USAGE, file=sys.stderr)
            return 2
        else:
            named.append(a)
        i += 1
    days = None
    if opts["--days"] is not None:
        try:
            days = int(opts["--days"])
        except ValueError:
            days = -1
    if (cmd in ("list", REVOKE_ALL_WORDS) and named) or (cmd.startswith("make-") and len(named) != 1) or (
            cmd == "make-child" and not opts["--guardian"]) or (
            (opts["--days"] is not None or opts["--scope"]) and not opts["--reviewer"]):
        print(USAGE, file=sys.stderr)
        return 2
    #  the store, read strictly, before core is imported: its import would make the first account from a tolerant read
    store = _store()
    users, why = _whole(store)
    if why:
        return _refuse(why)
    from fastapi import HTTPException
    try:
        from agentic_core.auth import core          # its import takes the store's lock to make the first account
    except HTTPException as exc:
        return _refuse(f"the users store stayed locked by another writer ({exc.detail})")
    if pathlib.Path(core._USER_STORE).resolve() != pathlib.Path(store).resolve():
        return _refuse("the platform's users store is not the one that was read")
    if cmd == "list":
        rows = listing(users)
        print("\n".join(rows) if rows else "No review account is held: the admin account is the Owner's own.")
        return 0
    if cmd == REVOKE_ALL_WORDS:
        live = [r for r in listing(users) if not r.endswith("ACCESS REVOKED")]
        print(f"{len(live)} review account(s) with access: " + ("; ".join(live) or "none"))
        why = _ask(f"Type {REVOKE_ALL_WORDS} to revoke every review account's access in one step: ", REVOKE_ALL_WORDS)
        if why:
            return _refuse(why)
        done, why = revoke_all()
        if why:
            return _refuse(why)
        print(f"Revoked {len(done)} review account(s) in one write: none can sign in, and every sign-in token and "
              f"API key each held is refused from its next request. The accounts and their records are kept, marked "
              f"as review accounts'; the admin account is not touched.")
        return 0
    name = named[0]
    if not core._AUTH_DEPS_OK:
        return _refuse(f"the password hasher is not installed ({core._AUTH_DEPS_ERR})")
    why = _name_refusal(users, name)
    mode = CHILD if cmd == "make-child" else ADULT
    if not why and mode == CHILD:
        why = _guardian(users, opts["--guardian"])[1] or (
            None if opts["--age-band"] in AGE_BANDS else f"the age band is one of {', '.join(AGE_BANDS)}")
    if why:
        return _refuse(why)
    kind = REVIEWER_KIND if opts["--reviewer"] else OWNER_KIND
    said = (f"a made-up child's account (age band {opts['--age-band']}) under the guardian {opts['--guardian']}"
            if mode == CHILD else f"an adult learner's review account of kind {kind}")
    why = _ask(f"{name}: {said}. Type its name again to make it: ", name)
    if not why and mode == CHILD:           # review 1 - the child's name and its guardian's, each typed again
        why = _ask(f"Type the guardian's name again ({name}'s guardian): ", opts["--guardian"])
    if why:
        return _refuse(why)
    if mode == CHILD:                       # G47 (FU-2838) - no password is asked for a child: it has none
        hashed = None
    else:
        password, why = _password(name)
        if why:
            return _refuse(why)
        hashed = core._pwd_ctx.hash(password)
    acct, why = make(name, mode=mode, kind=kind, guardian=opts["--guardian"], band=opts["--age-band"],
                     hashed=hashed, days=days, scope=opts["--scope"] or None)
    if why:
        return _refuse(why)
    of_kind = f", of kind {acct['account_kind']}" if mode == CHILD else ""
    stored = ("It has no password: it signs in only through its guardian's device session or a one-time code its "
              "guardian issues." if mode == CHILD else "Only its password's hash is stored.")
    print(f"Made {name}: {said}{of_kind}. {stored} Every feature built "
          f"and held from the public is on for it, as that kind of user would see it; nothing is released, and its "
          f"records are marked and left out of totals. Revoke every review account with: python -m "
          f"agentic_core.auth.review_accounts revoke-all")
    if mode == CHILD:                       # W1958 - the guardian is told at sign-up what each feature does
        from agentic_core.auth import child_accounts as _ca1958
        print(_ca1958.signup_text(acct))
    return 0


if __name__ == "__main__":
    sys.exit(main())
