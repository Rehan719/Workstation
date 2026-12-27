"""Follow-up register CLI — see agentic_core/plan_followups.py for the rules.

  python scripts/followups.py add --title T --why W --source W462 [--slot P2.6|auto|OWNER] [--files a,b] [--severity high|medium|low] [--owner-gated]
                                              # no --slot (or auto): routed to the plan item that owns its area
  python scripts/followups.py list [--all]
  python scripts/followups.py close FU-007 --by W463
  python scripts/followups.py drop FU-007 --note "why it is not worth doing"
  python scripts/followups.py close FU-007 --by W463 --learned "derived: M-VERIF-02" | --learned "nothing new was learned"
  python scripts/followups.py reopen FU-007 --because "the final audit found it again (finding floor:R3.2)" --by W1819
  python scripts/followups.py batch FU-007 --round M15 --file a/b.py --by W1819   # a tier-3 row rides a round in its file
  python scripts/followups.py reslot FU-007 --slot P2.1|auto [--ungate]   # --ungate once the Owner has ruled
  python scripts/followups.py reslot FU-007 --gate                        # it waits on the Owner after all
  python scripts/followups.py routes          # which plan item owns which area (in precedence order)
  python scripts/followups.py route --slot P2.9 [--files a/,b.py] [--words "cannot be read,ueg"] [--note N] [--position 1]
  python scripts/followups.py route --slot P2.9 --remove
  python scripts/followups.py route --from P2.8 --slot P2.7       # hand a DONE item's area on: its routes become handed routes of P2.7
  python scripts/followups.py done P1.13 --by W470 [--reroute] [--hand-to P1.14]
                                              # mark an item ✅ DONE; move its open rows along the routes; hand its routes on
  python scripts/followups.py schedule        # PLAN NOW and the ordered schedule, as the plan will show them
  python scripts/followups.py render          # rewrite both generated blocks in both plan docs
  python scripts/followups.py check           # exit 1 on any problem (the suite's guards run the same check)

W469 — NEXT is retired: every row rides the plan item that owns its area (see agentic_core/plan_followups.py).

Every mutating command holds the register's lock, validates the change AND both docs, then writes the two docs
and the register last (each atomically), so the register and the plans move together. A file named on a row
must be in the working tree and tracked by git (git add a new file first). Owner-gated work is slotted OWNER.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import re
import sys
import time
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agentic_core import plan_followups as fu  # noqa: E402

LOCK_WAIT_S = float(os.environ.get("FOLLOWUPS_LOCK_WAIT_S") or 30)   # the guard shortens it


def _os_lock(fd: int) -> None:
    if os.name == "nt":
        import msvcrt
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _os_unlock(fd: int) -> None:
    try:
        if os.name == "nt":
            import msvcrt
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_UN)
    except OSError:
        pass


@contextmanager
def register_lock():
    """One writer at a time: parallel sessions recording follow-ups used to hand out the same id and lose rows.
    An OS lock on a byte of a persistent (gitignored) lock file — the OS releases it when the holder exits or
    is killed, so there is no stale lock to take over, nothing to delete, and no race over who deleted it."""
    lock = fu.REGISTER.with_name(fu.REGISTER.name + ".lock")
    fd = os.open(str(lock), os.O_CREAT | os.O_RDWR)
    deadline = time.time() + LOCK_WAIT_S
    try:
        while True:
            try:
                _os_lock(fd)
                break
            except OSError:
                if time.time() > deadline:
                    sys.exit(f"REFUSED — another followups.py is writing the register (waited {LOCK_WAIT_S}s)")
                time.sleep(0.05)
        try:
            yield
        finally:
            _os_unlock(fd)
    finally:
        os.close(fd)


def _one_line(value: str) -> str:
    return " ".join(value.split())


#  W1819 (P5.10 clause 8; the Owner, 2026-11-28 ~17:15: found low rows are BUILT, not carried into the audit) - THE
#  TRIAGE RULE. A tier-3 row is batched by file into a round that is already in that file, or dropped with its reason
#  when it is on no reached surface; it is never left to wait for a round of its own. `check` refuses an open tier-3
#  row that does neither, and `bundles` and `batches` print which applies to each. A row RIDES a round when another
#  open row that is not tier 3 and not waiting on the Owner names one of its files: the round that builds that row is
#  in the file. Otherwise it is BATCHED when `batch` recorded the round it rides and the file they share. The register
#  cannot see the rounds a plan schedules, so a batched round is the one its record names, never checked against the
#  plan; that limit is printed with every listing.
TRIAGE_ROUND = re.compile(r"W\d{3,}[a-z]?|M\d{2}|F\d{2}")
NO_REACHED_SURFACE = "on no reached surface"
TRIAGE_LIMIT = ("the register cannot see the rounds a plan schedules: a row sharing a file with open work that is not "
                "tier 3 is read as riding the round that builds that work, and a batched row's round is the one its "
                "record names, unchecked against the plan")


def _is_tier3(r) -> bool:
    return isinstance(r, dict) and r.get("tier") == 3


def triage(reg) -> list:
    """Each open tier-3 row (not waiting on the Owner) and which of the rule's three cases holds for it."""
    rows = [r for r in fu.raw_items(reg) if isinstance(r, dict)]
    live = [r for r in rows if r.get("status") == "open" and r.get("owner_gated") is not True]
    #  review 1 of M03: a round that has closed rows has landed; a row batched into it and still open was carried
    #  past it, not built (only a W### round is seen landing: a merged round closes its rows by a brief's number)
    landed = {str(r.get("closed_by")) for r in rows if r.get("status") == "done" and r.get("closed_by")}
    out = []
    for r in live:
        if not _is_tier3(r):
            continue
        files = [fu.normalise_path(f) for f in (r.get("files") or []) if isinstance(f, str)]
        riders = {}
        for o in live:
            if o is r or _is_tier3(o):
                continue
            for f in (o.get("files") or []):
                if isinstance(f, str) and fu.normalise_path(f) in files:
                    riders.setdefault(fu.normalise_path(f), []).append(str(o.get("id")))
        b = r.get("batched_into") if isinstance(r.get("batched_into"), dict) else None
        if riders:
            f0 = sorted(riders)[0]
            out.append({"id": r.get("id"), "state": "rides", "file": f0, "with": sorted(riders[f0])})
        elif b and TRIAGE_ROUND.fullmatch(str(b.get("round") or "")) and fu.normalise_path(str(b.get("file") or "")) in files                 and str(b.get("round")) not in landed:
            out.append({"id": r.get("id"), "state": "batched", "round": b["round"], "file": b["file"], "by": b.get("by")})
        else:
            out.append({"id": r.get("id"), "state": "unbatched", "files": files,
                        "batched_into": b})
    return out


def triage_problems(reg) -> list:
    return [(f"{t['id']}: an open tier-3 row rides no round in its files and is not dropped with its reason - batch it "
             f"(python scripts/followups.py batch {t['id']} --round <a round already in one of its files> --file <that "
             f"file> --by W###) or drop it with its reason ({NO_REACHED_SURFACE}); found low rows are built, never "
             f"carried past the audit (P5.10 clause 8, W1819)"
             + (" - its batch record names no round, a file the row does not name, or a round that has landed "
                "without building it" if t.get("batched_into") else ""))
            for t in triage(reg) if t["state"] == "unbatched"]


def render_triage(reg) -> str:
    ts = triage(reg)
    lines = [f"TRIAGE (P5.10 clause 8, W1819): {len(ts)} open tier-3 row(s). Each rides a round already in one of its "
             f"files, is batched into one by file, or is dropped with its reason ({NO_REACHED_SURFACE}); found low "
             f"rows are built, never carried past the audit."]
    for t in ts:
        if t["state"] == "rides":
            lines.append(f"  {t['id']:<8} rides     {t['file']} (with {', '.join(t['with'][:4])}"
                         + (f" +{len(t['with']) - 4} more" if len(t["with"]) > 4 else "") + ")")
        elif t["state"] == "batched":
            lines.append(f"  {t['id']:<8} batched   into {t['round']} by {t['file']} (recorded by {t.get('by')})")
        else:
            lines.append(f"  {t['id']:<8} UNBATCHED rides no round in its files: batch it or drop it with its reason")
    lines.append(f"  LIMIT: {TRIAGE_LIMIT}.")
    return "\n".join(lines)


#  W1795 (P5.14 clause 1) - THE FINISH STEP. A round records what it learned on the close of its rows: a lesson it
#  derived, named by id and held by the method, or that nothing new was learned. Only these two forms are written, so
#  GET /api/v1/method/learning can read them; anything else is refused before the register moves.
LEARNED_NOTHING = "nothing new was learned"
LEARNED_FORM = re.compile(r"derived: (M-[A-Z]+-\d+(?:, M-[A-Z]+-\d+)*)")


def _learned(text: str) -> str:
    t = _one_line(text)
    if t == LEARNED_NOTHING:
        return t
    m = LEARNED_FORM.fullmatch(t)
    if not m:
        sys.exit(f'REFUSED - --learned is "derived: M-xxx, M-yyy" (lessons the method holds) or "{LEARNED_NOTHING}", '
                 f"never other words: {t!r}")
    try:
        held = {str(x.get("id")) for x in json.loads((fu.ROOT / "docs" / "DELIVERY_METHOD.json").read_text(
            encoding="utf-8")).get("lessons", []) if isinstance(x, dict)}
    except (OSError, ValueError) as exc:
        sys.exit(f"REFUSED - the method (docs/DELIVERY_METHOD.json) could not be read ({exc.__class__.__name__}), so "
                 f"whether it holds the lessons named cannot be checked; nothing was changed")
    gone = [i for i in m.group(1).split(", ") if i not in held]
    if gone:
        sys.exit(f"REFUSED - the method holds no lesson {', '.join(gone)}: a round records a lesson it derived only once "
                 f"the method holds it")
    return t


#  W561 (FU-314) — THE KINDS A CLOSURE CAN BE. Measured W515: five rows closed in one round were of
#  three different kinds and the register recorded all five identically, so the Appraisal Cell's
#  retrospection could not tell a round that BUILT from a round that MEASURED, and both the item rate
#  and the row rate read a measurement close as if it were a build.
#
#  A CLOSED VOCABULARY, not free text, because a rate computed over prose is invisible to every
#  projection — the same reason `--by` refuses anything that is not a round id. The free text goes
#  beside it in --note, where it carries detail without becoming a category nobody can count.
CLOSE_KINDS = {
    "built": "the work this row asked for was done in this round, not found already done",
    "already_satisfied": "measured as satisfied by an earlier round; nothing was built for it here",
    "performed_not_assessable": "the work was performed and its answer is NOT ASSESSABLE, with a basis",
    "refuted": "the row's premise was measured and did not hold; nothing needed building",
}


def _find(reg, fid):
    matches = [r for r in fu.raw_items(reg) if isinstance(r, dict) and r.get("id") == fid]
    if len(matches) != 1:
        sys.exit(f"REFUSED — {len(matches)} rows have id {fid}; repair the register by hand first")
    return matches[0]


def _set_priority_parts(r, args):
    """W478 — the priority parts named on the command line; an unknown area is refused, never silently unmapped."""
    from agentic_core import plan_priority as pp
    if args.tier is not None:
        r["tier"] = args.tier
    if args.area.strip():
        cfg, _ = pp.load_config(fu.ROOT)
        ids = [a["id"] for a in cfg["areas"]]
        if args.area.strip() not in ids:
            sys.exit(f"REFUSED — {args.area.strip()!r} is not a priority area; one of: {', '.join(ids)}")
        r["area"] = args.area.strip()
    if args.reach is not None:
        r["reach"] = args.reach


def _texts():
    try:
        return fu.load(), fu.read_doc(fu.PROMPT), fu.read_doc(fu.LIVING)
    except ValueError as exc:
        sys.exit(f"REFUSED — the register or a plan doc cannot be read: {exc}")


def main() -> int:
    for stream in (sys.stdout, sys.stderr):       # the register is prose: '→', '≠', '✅' must never crash a pipe
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if os.environ.get("WORKSTATION_FOLLOWUPS_ROOT"):
        print(f"note: WORKSTATION_FOLLOWUPS_ROOT is set — working on {fu.ROOT}, not this repository", file=sys.stderr)
    ap = argparse.ArgumentParser(description="the follow-up register")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("--title", required=True)
    a.add_argument("--why", required=True)
    a.add_argument("--source", required=True, help="the round / refuter that found it, e.g. 'W460 refuter'")
    a.add_argument("--slot", default="auto", help="a plan item (P2.6), auto (route it; the default) or OWNER")
    a.add_argument("--files", default="")
    a.add_argument("--severity", default="medium", choices=fu.SEVERITIES)
    a.add_argument("--owner-gated", action="store_true")
    # W478 — the priority parts a finder knows (otherwise derived: see agentic_core/plan_priority.py)
    a.add_argument("--tier", type=int, choices=(1, 2, 3), help="1 a truth defect on a reached surface · 2 an invisible shortfall · 3 disclosed/unreached")
    a.add_argument("--area", default="", help="a priority area id from docs/PRIORITY.json (default: derived from the files)")
    a.add_argument("--reach", choices=("core", "secondary", "internal"), help="default: derived from the files")
    # W499 — a DELIBERATE placement is expressible through the tool. The plan's own guard exempts a row
    # carrying `slot_source` from agreeing with the routing heuristic, because a stated reason outranks a
    # filename match — but there was no flag for it, so W496's rulings were written into the JSON by hand
    # and this round filed two rows the guard then rejected. Say why, or accept where the router sends it.
    a.add_argument("--slot-source", default="", help="why THIS item, when the router would choose another "
                                                     "(an Owner ruling, or the row it riders). Required "
                                                     "reading for the plan's currency guard.")
    rp = sub.add_parser("reprioritise", help="set a row's priority parts (tier / area / reach)")
    rp.add_argument("id")
    rp.add_argument("--tier", type=int, choices=(1, 2, 3))
    rp.add_argument("--area", default="")
    rp.add_argument("--reach", choices=("core", "secondary", "internal"))
    rp.add_argument("--clear", action="append", default=[], choices=("tier", "area", "reach"),
                    help="remove a part set on the row, so it is derived again (repeatable)")
    pr = sub.add_parser("priority", help="the open rows ranked by priority, each score's parts shown")
    pr.add_argument("--item", default="", help="only the rows riding this plan item")
    pr.add_argument("--top", type=int, default=20)
    ls = sub.add_parser("list")
    ls.add_argument("--all", action="store_true")
    c = sub.add_parser("close")
    c.add_argument("id")
    c.add_argument("--by", required=True)
    #  W561 (FU-314) — WHY a row closed, which the register could not record at all. A round that closes
    #  six rows by MEASURING them already-satisfied is not the round that closes six by BUILDING, and
    #  retrospection read them identically.
    c.add_argument("--because", choices=sorted(CLOSE_KINDS),
                   help="why it closed: " + " | ".join(f"{k} ({v[:38]}…)" for k, v in
                                                       sorted(CLOSE_KINDS.items())))
    c.add_argument("--note", default="", help="free text beside --because; the detail the kind cannot carry")
    #  W561 (Owner ruling 2026-10-03) — P2.4's second leg: a closure that REMOVED a code artefact must
    #  carry the check that established reachability, or say it cannot be recovered. One of the two.
    c.add_argument("--check", default="",
                   help="the check that established reachability for an artefact this row REMOVED")
    c.add_argument("--unaudited", default="",
                   help="why that check cannot be recovered; the row is then marked unaudited BY NAME")
    #  W1795 (P5.14 clause 1) - the finish step: what the round learned, on the close note of its rows
    c.add_argument("--learned", default="", help=f'"derived: M-xxx, M-yyy" or "{LEARNED_NOTHING}"')
    #  W2805 (V05, merged round G02; P13.10) - an audit-found critical or high row closes only with a retest record
    #  (scripts/audit_gates.py retest_refusals): on a current fingerprint, the fix touching no instrument, the slice
    #  requalified, no residual risk accepted; and (review 2) recorded by the Owner's act at their own terminal, never
    #  from an AI agent's session: independence is not read from the record's names
    c.add_argument("--retest", default="", help="an audit-found critical/high row: the retest record (JSON)")
    d = sub.add_parser("drop")
    d.add_argument("id")
    d.add_argument("--note", required=True)
    #  W1819 (P5.10 clause 1) - a finding seen again reopens its closed row: the same id, its history kept
    rop = sub.add_parser("reopen", help="a closed row's finding came back: open it again, keeping its history")
    rop.add_argument("id")
    rop.add_argument("--because", required=True, help="what was seen again, and where")
    rop.add_argument("--by", required=True, help="the round that reopens it (W###)")
    rop.add_argument("--slot", default="", help="the open plan item it rides now, when its own item is done")
    #  W1819 (P5.10 clause 8) - the triage rule: a tier-3 row rides a round already in one of its files
    bat = sub.add_parser("batch", help="record the round a row rides by a file they share (the triage rule)")
    bat.add_argument("id")
    bat.add_argument("--round", dest="into", required=True, help="the round: W###, a merged round M## or a found-row round F##")
    bat.add_argument("--file", required=True, help="one of the row's files, which that round is in")
    bat.add_argument("--by", required=True, help="the round that records the batch (W###)")
    rs = sub.add_parser("reslot")
    rs.add_argument("id")
    rs.add_argument("--slot", help="a plan item, or auto to route it")
    rs.add_argument("--slot-source", default="", help="why THIS item (see `add --slot-source`)")
    g = rs.add_mutually_exclusive_group()
    g.add_argument("--ungate", action="store_true", help="the Owner has ruled: schedule it into --slot")
    g.add_argument("--gate", action="store_true", help="it waits on the Owner: slot OWNER")
    sub.add_parser("routes")
    ro = sub.add_parser("route")
    ro.add_argument("--slot", required=True)
    ro.add_argument("--files", default="", help="comma-separated file paths or directory prefixes ending in /")
    ro.add_argument("--words", default="", help="comma-separated whole words matched in a row's title (lower case)")
    ro.add_argument("--note", default="")
    ro.add_argument("--position", type=int, default=0, help="1-based precedence for a new route (default: last)")
    ro.add_argument("--remove", action="store_true")
    ro.add_argument("--handed", action="store_true", help="with --remove: also remove the routes handed to this item")
    ro.add_argument("--from", dest="from_slot", default="", help="hand every route of this DONE item to --slot (each becomes a handed route of it, in its own place)")
    dn = sub.add_parser("done")
    dn.add_argument("slot")
    dn.add_argument("--by", required=True)
    dn.add_argument("--reroute", action="store_true", help="move the item's open rows along the routes")
    dn.add_argument("--hand-to", dest="hand_to", default="", help="the open item the finished item's routes now send to")
    #  W582 — the third option, for the case the other two cannot express: an area with NO open owner.
    dn.add_argument("--retire-routes", dest="retire_routes", action="store_true",
                    help="retire the finished item's routes instead of handing them to one item - for areas "
                         "no open item claims; each retired area is printed")
    #  W1975 (F05, part B) - the Owner's dated word for an item that waits on an act of theirs (the final audit's gate
    #  reads it for P10.22, and, with their holds, for P6.9, P6.16 and P6.17 (G177): agentic_core/plan_followups.py
    #  audit_gate_refusals); recorded, never removed
    ow = sub.add_parser("owner-word", help="record the Owner's dated word about an item (the audit gate reads those for "
                        "P10.22, P6.9, P6.16 and P6.17)")
    ow.add_argument("item")
    ow.add_argument("--date", required=True)
    ow.add_argument("--said", required=True, help="the Owner's words, as the Owner gave them")
    ow.add_argument("--by", required=True)
    sub.add_parser("schedule")
    sub.add_parser("render")
    sub.add_parser("check")
    fc = sub.add_parser("forecast", help="the pace the plan is moving at, and what it projects")
    bd = sub.add_parser("bundles", help="which ROUND to run: the file-connected subsystem, cut by item")
    bd.add_argument("--top", type=int, default=6)
    sub.add_parser("satisfied", help="open rows a LATER round may already have satisfied - CANDIDATES "
                                    "to re-read, never automatic closes (FU-306)")
    bt = sub.add_parser("batches", help="which ROUND to run: the class one mechanism can close")
    bt.add_argument("--item", default=None, help="only rows riding this plan item")
    bt.add_argument("--top", type=int, default=5)
    fc.add_argument("--window", type=int, default=6, help="build rounds to measure the rate over")
    args = ap.parse_args()

    #  G119a (P18.12; FU-3202) - IVVA REGISTERS, IT NEVER CLOSES. The agency's runs call this writer with
    #  WORKSTATION_IVVA_RUN set (agentic_core/ivva/findings.py): under it every act but `add` and the read-only queries
    #  is refused - a close, a drop, a reopen, a reslot, a batch, a done - so IVVA sets no status but open and never
    #  closes its own finding or any row; and no one closes or drops a row in IVVA's name (--by IVVA ...). The owning
    #  role closes a finding; IVVA re-verifies on the fix's landing (G119b).
    _reads = ("check", "list", "schedule", "routes", "priority", "forecast", "batches", "bundles", "satisfied")
    if os.environ.get("WORKSTATION_IVVA_RUN") and args.cmd not in ("add",) + _reads:
        sys.exit(f"REFUSED - an IVVA run registers findings (add) and never {args.cmd}s a row: the owning role closes "
                 "a finding, and IVVA re-verifies it on the fix's landing (G119a, P18.12). Nothing was changed")
    if args.cmd in ("close", "drop", "reopen") and str(getattr(args, "by", "") or "").strip().upper().startswith("IVVA"):
        sys.exit(f"REFUSED - IVVA never {args.cmd}s a row, so no {args.cmd} is made in its name (--by "
                 f"{str(args.by)[:30]}); the owning role acts (G119a, P18.12). Nothing was changed")

    #  G145 (P18.4 clause 6) - THE ROLE THAT OWNS AN IVVA FINDING NEVER CLOSES IT: a finding's row is closed or dropped by
    #  the round that landed the remedy (IVVA's later run read), never in a role's name (agentic_core/org/ivva_findings.py)
    if args.cmd in ("close", "drop"):
        from agentic_core.org.ivva_findings import closing_refusal
        _why145 = closing_refusal(getattr(args, "by", None))
        if _why145:
            with register_lock():
                _reg145 = _texts()[0]
            if any(isinstance(r, dict) and r.get("id") == args.id and "ivva-key:" in str(r.get("why") or "")
                   for r in _reg145.get("items") or []):
                sys.exit(f"REFUSED - {_why145} (--by {str(args.by)[:30]})")

    # W519 (FU-255 rider) - "bundles" was MISSING from this tuple while its handler sits INSIDE the
    # block, so the handler was unreachable: the command printed nothing and fell through to the
    # mutating path, which RE-RENDERS both watched plan documents. A query that writes is a trap for
    # any round that runs it during a suite, and this one also had a dead branch.
    if args.cmd in ("check", "list", "schedule", "routes", "priority", "forecast", "batches", "bundles", "satisfied"):
        with register_lock():                      # never read the register and the docs from different moments
            reg, prompt, living = _texts()
        if args.cmd == "priority":
            s = fu.schedule(reg, prompt)
            pr_ = s["priority"]
            rows = [r for slot in s["schedule"] for r in slot["items"] if not args.item or r["slot"] == args.item]
            rows.sort(key=lambda r: -r["priority"]["score"])
            print(f"priority weights: {pr_['config']}; current gate: {pr_['gate_phase']}")
            for p_ in pr_["config_problems"]:
                print("PROBLEM", p_)
            for r in rows[: max(1, args.top)]:
                q = r["priority"]
                parts = " × ".join(f"{k} {v}" for k, v in q["parts"].items())
                print(f"{q['score']:6.1f}  {r['id']} {r['slot']:5} {r['title'][:90]}")
                print(f"        = 100 × {parts}")
                print("        " + " · ".join(f"{k}: {v}" for k, v in q["basis"].items()))
            comp = pr_["completion"]
            print("completion weighted by priority: " + " · ".join(
                f"{ph} {d['weighted_pct']}% ({d['rows_closed']}/{d['rows_closed'] + d['rows_open']} rows)"
                for ph, d in comp["by_phase"].items()) + f" · all {comp['overall_weighted_pct']}%")
            print("open items by total open priority (a suggestion beside the plan's order): " + " · ".join(pr_["suggested_order"]))
            return 1 if pr_["config_problems"] else 0
        if args.cmd == "satisfied":
            # FU-306 - the ALIAS, not a second implementation. The rule lives in the Appraisal Cell's
            # extrospection faculty and is reported here. Candidates only: whether a row is satisfied
            # is a READING of the code its files name, never a diff, so nothing is closed from this.
            from agentic_core.api.method import _rows_the_tree_moved_under
            _open = [r for r in reg["items"] if r.get("status") == "open"]
            _out = _rows_the_tree_moved_under(_open)
            _by = {r["id"]: r for r in reg["items"]}
            _c = _out.get("candidates") or []
            print(f"ROWS A LATER ROUND MAY ALREADY HAVE SATISFIED ({len(_c)} candidate(s) of "
                  f"{len(_open)} open) - RE-READ them; this closes nothing")
            for _x in _c:
                _r = _by.get(_x["id"], {})
                print(f"  {_x['id']:<8} {str(_r.get('slot')):<7} found W{_x.get('found_in_round')}"
                      f"  {str(_r.get('title'))[:66]}")
            print()
            print(_out.get("basis") or "")
            # W536 (FU-345) — WHAT THIS STEP COULD NOT CONSIDER, printed where the round reads it. The
            # payload carried these from W536 and this printer did not show them, which would have left the
            # whole point of the row — that a round-start step states its own width — true of the API and
            # false of the surface a round actually uses.
            _nc = _out.get("not_considered_row_count")
            _cw = _out.get("commits_no_round_could_be_read_from")
            if _nc is None and _cw is None:
                print("  NOT CONSIDERED: not computed (no history was read)")
            else:
                print(f"  NOT CONSIDERED: {_nc} open row(s) name no files, so this step cannot match them "
                      f"against any change; {_cw} of {_out.get('history_commits')} commit(s) read carry a "
                      f"subject no round could be read from.")
                for _rid in (_out.get("not_considered_rows") or [])[:20]:
                    print(f"     UNEXAMINED BY THIS STEP  {_rid}")
            #  W534 — this did `(_out.get("limits") or {}).items()` and CRASHED every round start, after
            #  printing its results, so the failure looked cosmetic while the command exited non-zero. Two
            #  things went wrong and the second is the general one. The caller invented a shape: every one of
            #  the ten producers in api/method.py emits `limits` as a PROSE SENTENCE, never a mapping. And
            #  `or {}` could not save it, because a non-empty string is truthy — that idiom defends against
            #  absence, never against the wrong TYPE. Both shapes are accepted here so a producer changing
            #  its convention cannot silently drop the limits off the report.
            _limits = _out.get("limits")
            if isinstance(_limits, dict):
                for _k, _v in _limits.items():
                    print(f"  LIMIT {_k}: {_v}")
            elif isinstance(_limits, (list, tuple)):
                for _v in _limits:
                    print(f"  LIMIT: {_v}")
            elif _limits:
                print(f"  LIMIT: {_limits}")
            else:
                print("  LIMIT: none stated by the check, which is not the same as none applying")
            return 0
        if args.cmd == "bundles":
            print(fu.render_bundles(reg, prompt, args.top))
            print(render_triage(reg))
            return 0
        if args.cmd == "batches":
            print(fu.render_batches(reg, prompt, args.item, args.top))
            print(render_triage(reg))
            return 0
        if args.cmd == "forecast":
            print(fu.render_forecast(reg, prompt))
            # The register cannot know how long a round TAKES — git can, so the wall-clock is a
            # DIFFERENT SUBJECT and is labelled as one, never blended into the row projection.
            # IT IS NOT A DIFFERENT COMPUTATION. This block walked git itself over FORTY commits with
            # its own filter (`0.2 <= g <= 48`, which keeps gaps shorter than any suite and gaps that
            # span the sleeping hours) and printed n=38 median 1.3h beside a figure the forecast
            # computed as n=88 median 1.74h over 400 commits with the filters stated and their reasons
            # given. Three computations of one quantity, all labelled "from git", all disagreeing — and
            # this was the one with a reader. It now READS the one instrument. W514 removed this same
            # defect at the constants layer and again at the function layer; this was the third.
            try:
                import importlib.util as _il
                import pathlib as _pl
                _sfp = _pl.Path(__file__).resolve().parent / "session_forecast.py"
                _spec = _il.spec_from_file_location("_sf_wall", _sfp)
                _sf = _il.module_from_spec(_spec)
                _spec.loader.exec_module(_sf)
                _d = _sf.round_durations()
                if _d.get("assessable"):
                    print(f"  WALL CLOCK (git, a different SUBJECT and the same instrument the forecast "
                          f"uses): {_d['n']} round(s), median {_d['median_h']} h, "
                          f"p25 {_d['p25_h']} h, p75 {_d['p75_h']} h, max {_d['max_h']} h.")
                    print(f"  WALL CLOCK FILTER: {_d['basis']}.")
                    _exc = _d.get("excluded") or {}
                    print("  WALL CLOCK EXCLUDED: "
                          + (", ".join(f"{k} {v}" for k, v in _exc.items()) if _exc
                             else "nothing was excluded, which is not the same as no filter applying")
                          + ".")
                else:
                    print(f"  WALL CLOCK: not assessable — {_d.get('why', 'the instrument said so')}.")
            except Exception as _e:
                print(f"  WALL CLOCK: not assessable — the round-duration instrument could not be read "
                      f"({str(_e)[:90]}). NO FIGURE IS SUBSTITUTED.")
            return 0
        if args.cmd == "check":
            problems = fu.check(reg, prompt, living) + triage_problems(reg)     # W1819: the triage rule
            for p in problems:
                print("PROBLEM", p)
            #  FU-671 - THE PASS LINE SAYS WHAT WAS EXAMINED AND HOW MUCH. It still BEGINS "ok". It cannot be
            #  reached having examined nothing: a plan with no item is itself a problem (plan_followups.check).
            #  An empty register is a true state, so it passes - and the line says "0 register row(s)".
            _n_rows, _n_items = len(fu.raw_items(reg)), len(fu.plan_items(prompt))
            print((f"ok - examined {_n_rows} register row(s) and {_n_items} plan item(s)"
                   if not problems else f"{len(problems)} problem(s)"))
            return 1 if problems else 0
        if args.cmd == "list":
            for r in fu.raw_items(reg):
                if not isinstance(r, dict):
                    continue
                if args.all or r.get("status") == "open":
                    gate = " OWNER-GATED" if r.get("owner_gated") is True else ""
                    print(f"{r.get('id')} {str(r.get('status')):7} {str(r.get('slot')):6} [{r.get('severity')}]{gate} {r.get('title')}")
            return 0
        if args.cmd == "routes":
            items = {i["slot"]: i for i in fu.plan_items(prompt)}
            for n, rt in enumerate(fu.raw_routes(reg), 1):
                if not isinstance(rt, dict):
                    print(f"{n}. (malformed)")
                    continue
                it = items.get(rt.get("slot"))
                state = "not a plan item" if it is None else (f"DONE {it['done_by']}" if it["done"] else "open")
                print(f"{n}. {rt.get('slot')} [{state}] files={rt.get('files', [])} words={rt.get('words', [])}"
                      + (f" — {rt['note']}" if rt.get("note") else ""))
            return 0
        print(fu.render_plan_now(reg, prompt))
        print()
        print(fu.render(reg, prompt))
        return 0

    with register_lock():
        reg, prompt, living = _texts()            # read INSIDE the lock — never a stale copy
        before = set(fu.check(copy.deepcopy(reg), prompt, living))
        if not isinstance(reg, dict) or not isinstance(reg.get("items"), list):
            sys.exit("REFUSED — the register must be an object with an items list")

        new_prompt_src = prompt                    # `done` edits the plan itself; every other command keeps it
        said = []
        if args.cmd == "add":
            nums = [fu.id_number(r.get("id")) for r in reg["items"] if isinstance(r, dict)]
            n = max([x for x in nums if x is not None] or [0]) + 1
            slot = args.slot.strip()
            title = _one_line(args.title)
            files = [fu.normalise_path(f) for f in args.files.split(",") if f.strip()]
            if slot.upper() in fu.RETIRED_SLOTS:
                sys.exit(f"REFUSED — slot {slot} is retired (W469): a row rides the plan item that owns its area "
                         "(leave --slot out to route it, or name the item)")
            if args.owner_gated and slot != "OWNER":
                if slot != "auto":                 # only a slot the caller named is worth a note
                    print(f"note: owner-gated work is slotted OWNER (not {slot})")
                slot = "OWNER"
            elif slot == "auto":
                routed = fu.route_row(reg, prompt, title, files, args.severity)
                if not routed["slot"]:
                    sys.exit(f"REFUSED — {routed['reason']}")
                slot = routed["slot"]
                said.append(f"routed to {slot} — {routed['by']}")
            if args.slot_source.strip() and args.slot.strip() == "auto":
                sys.exit("REFUSED — --slot-source says why THIS item was chosen, so name the item with "
                         "--slot; routing it defeats the point")
            reg["items"].append({
                "id": f"FU-{n:03d}", "title": title, "why": _one_line(args.why),
                "source": _one_line(args.source), "found": time.strftime("%Y-%m-%d"),
                "files": files,
                "severity": args.severity, "owner_gated": bool(args.owner_gated),
                "slot": slot, "status": "open", "closed_by": None, "note": "",
                **({"slot_source": _one_line(args.slot_source)} if args.slot_source.strip() else {}),
            })
            _set_priority_parts(reg["items"][-1], args)
            added_id = f"FU-{n:03d}"
        elif args.cmd == "reprioritise":
            r = _find(reg, args.id)
            if r.get("status") != "open":
                sys.exit(f"REFUSED — {args.id} is {r.get('status')}; only an open row is reprioritised")
            if args.tier is None and not args.area and args.reach is None and not args.clear:
                sys.exit("REFUSED — name what to set: --tier, --area, --reach and/or --clear tier|area|reach")
            given = {"tier": args.tier is not None, "area": bool(args.area.strip()), "reach": args.reach is not None}
            both = [p_ for p_ in args.clear if given.get(p_)]
            if both:                                  # (refutation 2) never a report of an action not taken
                sys.exit(f"REFUSED — {', '.join(both)}: --clear and a value for the same part; pass one or the other")
            if args.area and not args.area.strip():
                sys.exit("REFUSED — a blank --area names no area; use --clear area to remove one")
            #  W1819 (P5.10 clause 8; review 1 of M03) - a tier-3 row leaves the triage rule only by being built,
            #  batched or dropped with its reason: clearing its tier would carry it past the audit unseen. Raising it
            #  to tier 1 or 2 is allowed (it is then held harder, not less)
            if _is_tier3(r) and "tier" in args.clear:
                sys.exit(f"REFUSED - {args.id} is an open tier-3 row: its tier is not cleared (the triage rule, P5.10 "
                         f"clause 8, W1819); batch it into a round in its files, drop it with its reason "
                         f"({NO_REACHED_SURFACE}), or raise it with --tier 1 or 2")
            cleared = [p_ for p_ in args.clear if p_ in r]
            for p_ in cleared:                        # (refutation) a stale part can be removed, not only overwritten
                r.pop(p_, None)
            _set_priority_parts(r, args)
            said.append(f"{args.id} priority parts set" + (f"; cleared {', '.join(cleared)}" if cleared else "")
                        + (f"; not set, so nothing to clear: {', '.join(p_ for p_ in args.clear if p_ not in cleared)}"
                           if any(p_ not in cleared for p_ in args.clear) else ""))
        elif args.cmd == "close":
            # §planner (W496) - a `--by` the pace mechanism cannot attribute is refused at the door. The
            # register used to accept any string: a closure recorded as `W496a` or `round-496` was
            # written and then silently ignored by every rate, projection and batch figure, so the plan
            # would have under-reported its own progress with nothing saying so.
            from agentic_core.plan_followups import is_round_id as _is_round
            if not _is_round(args.by):
                sys.exit(f"REFUSED - --by {args.by!r} is not a round id the planner can read (W### or "
                         f"W###a). A closure recorded under it would be invisible to every rate, "
                         f"projection and batch figure.")
            r = _find(reg, args.id)
            if r.get("status") != "open":            # W473 (FU-067) — a closed row's round is history, never rewritten
                sys.exit(f"REFUSED — {args.id} is {r.get('status')} (closed by {r.get('closed_by') or 'a note'}); only an open row closes")
            #  W561 (Owner ruling 2026-10-03) — A CHECK AND AN UNAUDITED REASON ARE ALTERNATIVES, never
            #  both: recording how reachability was established AND that it cannot be recovered is a
            #  contradiction, and whichever a later reader believed would be a coin toss.
            if args.check and args.unaudited:
                sys.exit("REFUSED — --check and --unaudited are alternatives: a row either carries the "
                         "check that established reachability, or says why it cannot be recovered.")
            from scripts import audit_gates as _ag
            _rt, _rt_sha = None, None
            if args.retest:
                try:
                    _rt_raw = Path(args.retest).read_bytes()
                    _rt, _rt_sha = json.loads(_rt_raw.decode("utf-8")), hashlib.sha256(_rt_raw).hexdigest()
                except (OSError, ValueError) as _e:
                    sys.exit(f"REFUSED - the retest record could not be read whole ({type(_e).__name__})")
            _no = _ag.retest_refusals(r, _rt, args.by.strip())
            if _no:
                sys.exit("REFUSED - " + "; ".join(_no))
            if _rt is not None and _ag.audit_found(r):
                #  review 2 (G02): recorded_by, the date and the record's digest are written here, never read from
                #  the record; gate C reads a done serious row as disposed only with recorded_by == RETEST_BY
                r["retest"] = {"recorded_by": _ag.RETEST_BY, "recorded_on": time.strftime("%Y-%m-%d"),
                               "record_sha256": _rt_sha, "retested_by": _rt.get("retested_by"),
                               "fix_commits": [str(c) for c in _rt.get("fix_commits") or []],
                               "fingerprint": (_rt.get("fingerprint") or {}).get("digest"), "requalified": True}
            r["status"], r["closed_by"] = "done", args.by.strip()
            if args.because:
                r["because"] = args.because
                r["because_means"] = CLOSE_KINDS[args.because]
            if args.note:
                r["close_note"] = _one_line(args.note)
            if args.check:
                r["reachability_check"] = _one_line(args.check)
            if args.unaudited:
                #  NAMED, not silently absent. The ruling's words: every row whose check cannot be
                #  recovered is marked UNAUDITED BY NAME rather than passed over.
                r["reachability_unaudited"] = _one_line(args.unaudited)
            #  W1819 (P5.10 clause 2) - the day it closed: scripts/fix_rule_check.py holds the rows closed from now on
            r["closed_on"] = time.strftime("%Y-%m-%d")
            if args.learned.strip():
                r["learned"] = _learned(args.learned)
                r["close_note"] = (str(r.get("close_note") or "") + " " if r.get("close_note") else "") + \
                    f"Learned: {r['learned']}"
            said.append("closed" + (f" as {args.because}" if args.because else
                                    " with NO --because, so retrospection cannot tell what kind of "
                                    "closure this was"))
        elif args.cmd == "drop":
            r = _find(reg, args.id)
            if r.get("status") != "open":            # W473 (FU-067)
                sys.exit(f"REFUSED — {args.id} is {r.get('status')}; only an open row is dropped")
            if _is_tier3(r) and NO_REACHED_SURFACE not in _one_line(args.note).lower():
                sys.exit(f"REFUSED - {args.id} is a tier-3 row: it is dropped only with its reason, that it is "
                         f"{NO_REACHED_SURFACE} (say so in --note); otherwise batch it into a round in its files "
                         f"(P5.10 clause 8, W1819)")
            r["status"], r["note"] = "dropped", _one_line(args.note)
        elif args.cmd == "reopen":
            #  W1819 (P5.10 clause 1) - THE SAME ROW, never a new id: what closed it moves into its history
            from agentic_core.plan_followups import is_round_id as _is_round
            if not _is_round(args.by):
                sys.exit(f"REFUSED - --by {args.by!r} is not a round id (W### or W###a)")
            if not args.because.strip():
                sys.exit("REFUSED - --because says what was seen again and where; it is empty")
            r = _find(reg, args.id)
            if r.get("status") not in ("done", "dropped"):
                sys.exit(f"REFUSED - {args.id} is {r.get('status')}; only a closed row is reopened")
            was = {"on": time.strftime("%Y-%m-%d"), "by": args.by.strip(), "because": _one_line(args.because),
                   "was": r.get("status")}
            for k in ("closed_by", "closed_on", "because", "because_means", "close_note", "reachability_check",
                      "reachability_unaudited", "learned"):
                if r.get(k) not in (None, ""):
                    #  review 1 of M03: the old close's `because` is kept as closed_because, so the reopen's own
                    #  because (what was seen again, and where) is not overwritten by it
                    was["closed_because" if k == "because" else k] = r.get(k)
                if k != "closed_by":
                    r.pop(k, None)
            if r.get("status") == "dropped":
                was["note"] = r.get("note")
                r["note"] = ""
            r.setdefault("reopened", []).append(was)
            r["status"], r["closed_by"] = "open", None
            if args.slot.strip():
                r["slot"] = args.slot.strip()
            said.append(f"{args.id} reopened by {args.by.strip()} (was {was['was']}"
                        + (f", closed by {was['closed_by']}" if was.get("closed_by") else "") + "); its history is kept")
        elif args.cmd == "batch":
            from agentic_core.plan_followups import is_round_id as _is_round
            if not _is_round(args.by):
                sys.exit(f"REFUSED - --by {args.by!r} is not a round id (W### or W###a)")
            if not TRIAGE_ROUND.fullmatch(args.into.strip()):
                sys.exit(f"REFUSED - --round {args.into!r} is not a round: W###, a merged round M## or a found-row round F##")
            r = _find(reg, args.id)
            if r.get("status") != "open":
                sys.exit(f"REFUSED - {args.id} is {r.get('status')}; only an open row is batched")
            f = fu.normalise_path(args.file.strip())
            if f not in [fu.normalise_path(x) for x in (r.get("files") or []) if isinstance(x, str)]:
                sys.exit(f"REFUSED - {args.id} does not name {f}: a row is batched by a file it names")
            r["batched_into"] = {"round": args.into.strip(), "file": f, "by": args.by.strip(),
                                 "on": time.strftime("%Y-%m-%d")}
            said.append(f"{args.id} batched into {args.into.strip()} by {f}")
        elif args.cmd == "owner-word":
            import datetime as _dt
            from agentic_core.plan_followups import is_round_id as _is_round
            if not _is_round(args.by):
                sys.exit(f"REFUSED - --by {args.by!r} is not a round id (W### or W###a)")
            if not re.fullmatch(r"P\d+\.\d+", args.item.strip()):
                sys.exit(f"REFUSED - {args.item!r} is not a plan item (P#.#)")
            try:
                _dt.date.fromisoformat(args.date.strip())
            except ValueError:
                sys.exit(f"REFUSED - --date {args.date!r} is not a date (YYYY-MM-DD)")
            if not args.said.strip():
                sys.exit("REFUSED - --said holds no words: the Owner's word is recorded as the Owner gave it")
            reg.setdefault("owner_words", []).append({"item": args.item.strip(), "date": args.date.strip(),
                                                      "said": _one_line(args.said), "recorded_by": args.by.strip()})
            said.append(f"the Owner's word of {args.date.strip()} about {args.item.strip()} recorded")
        elif args.cmd == "reslot":
            r = _find(reg, args.id)
            if r.get("status") != "open":            # W473 (FU-067, refutation) — the same rule as close and drop
                sys.exit(f"REFUSED — {args.id} is {r.get('status')}; only an open row is re-slotted")
            if args.gate:
                if args.slot:                        # W473 (FU-068) — never silently ignored
                    sys.exit("REFUSED — --gate slots the row OWNER; do not pass --slot with it")
                r["owner_gated"], r["slot"] = True, "OWNER"
            else:
                if not args.slot:
                    sys.exit("REFUSED — reslot needs --slot (or --gate)")
                if r.get("owner_gated") is True and not args.ungate:
                    sys.exit(f"REFUSED — {args.id} is owner-gated; pass --ungate once the Owner has ruled")
                if args.ungate:
                    r["owner_gated"] = False
                slot = args.slot.strip()
                if slot.upper() in fu.RETIRED_SLOTS:
                    sys.exit(f"REFUSED — slot {slot} is retired (W469): use --slot auto or name the plan item")
                if slot == "auto":
                    routed = fu.route_row(reg, prompt, str(r.get("title") or ""), list(r.get("files") or []),
                                          str(r.get("severity") or ""))
                    if not routed["slot"]:
                        sys.exit(f"REFUSED — {args.id}: {routed['reason']}")
                    slot = routed["slot"]
                    said.append(f"{args.id} routed to {slot} — {routed['by']}")
                    if args.slot_source.strip():
                        sys.exit("REFUSED — --slot-source says why THIS item was chosen; do not pass it "
                                 "with --slot auto")
                r["slot"] = slot
                if args.slot_source.strip():
                    r["slot_source"] = _one_line(args.slot_source)
        elif args.cmd == "route":
            routes = reg.setdefault("routes", [])
            if not isinstance(routes, list):
                sys.exit("REFUSED — the register's routes are not a list; repair it by hand first")
            target = args.slot.strip()
            open_items = {i["slot"] for i in fu.plan_items(prompt) if not i["done"]}
            # (refutation 2) a flag this branch would not read is refused, never ignored — the FU-068 class
            given = {k for k, v in (("--files", args.files.strip()), ("--words", args.words.strip()),
                                    ("--note", args.note.strip()), ("--position", args.position),
                                    ("--from", args.from_slot.strip()), ("--handed", args.handed),
                                    ("--remove", args.remove)) if v}
            branch = "remove" if args.remove else ("from" if args.from_slot.strip() else "add")
            reads = {"remove": {"--remove", "--handed"}, "from": {"--from"},
                     "add": {"--files", "--words", "--note", "--position"}}[branch]
            stray = sorted(given - reads)
            if stray:
                sys.exit(f"REFUSED — {', '.join(stray)} means nothing with "
                         + {"remove": "--remove", "from": "--from", "add": "a route's matchers"}[branch]
                         + " (--handed goes with --remove; --from hands a DONE item's routes on and takes no matchers)")
            if args.remove:
                # (refutation) the item's OWN route goes; a route handed to it stays unless --handed says so
                kept = [rt for rt in routes if not (isinstance(rt, dict) and rt.get("slot") == target
                                                    and (args.handed or not rt.get("handed_from")))]
                if len(kept) == len(routes):
                    sys.exit(f"REFUSED — no route of {target}'s own sends rows to it"
                             + (" (routes handed to it exist: pass --handed to remove those too)"
                                if any(isinstance(rt, dict) and rt.get("slot") == target for rt in routes) else ""))
                routes[:] = kept
                said.append(f"removed the route(s) to {target}" + (" including the handed ones" if args.handed else ""))
            elif target not in open_items:
                sys.exit(f"REFUSED — {target} is not an open delivery-plan item; a route sends new rows only to one")
            elif args.from_slot.strip():
                src = args.from_slot.strip()
                if src == target:
                    sys.exit("REFUSED — --from and --slot name the same item")
                if src in open_items:                    # (refutation) an open item does not hand its area away
                    sys.exit(f"REFUSED — {src} is still open; an area is handed on when its item is done")
                try:
                    n = fu.merge_routes(reg, src, target)
                except ValueError as exc:
                    sys.exit(f"REFUSED — {exc}")
                if not n:
                    sys.exit(f"REFUSED — no route sends rows to {src}")
                said.append(f"{n} route(s) to {src} handed to {target} (each in its own place, marked handed_from)")
            else:
                new_route = {"slot": args.slot.strip(),
                             "files": [fu.normalise_path(f) for f in args.files.split(",") if f.strip()],
                             "words": [" ".join(w.split()).lower() for w in args.words.split(",") if w.strip()]}
                if args.note.strip():
                    new_route["note"] = _one_line(args.note)
                same = [i for i, rt in enumerate(routes) if isinstance(rt, dict) and rt.get("slot") == new_route["slot"]
                        and not rt.get("handed_from")]        # (refutation) only the item's OWN route is replaced
                if same:
                    routes[same[0]] = new_route
                    said.append(f"route {same[0] + 1} to {new_route['slot']} replaced")
                else:
                    at = len(routes) if args.position <= 0 else min(args.position - 1, len(routes))
                    routes.insert(at, new_route)
                    said.append(f"route to {new_route['slot']} added at position {at + 1}")
        elif args.cmd == "done":
            slot = args.slot.strip()
            by = args.by.strip()
            same = [i for i in fu.plan_items(prompt) if i["slot"] == slot and i["done"] and i["done_by"] == by]
            try:
                # done by THIS round already (a done whose other writes did not land): finish it, do not refuse it
                new_prompt_src = prompt if same else fu.mark_done(prompt, slot, by)
            except ValueError as exc:
                sys.exit(f"REFUSED — {exc}")
            open_after = {i["slot"] for i in fu.plan_items(new_prompt_src) if not i["done"]}
            riders = [r for r in fu.raw_items(reg) if isinstance(r, dict) and r.get("status") == "open"
                      and r.get("slot") == slot and r.get("owner_gated") is not True]
            if riders and not args.reroute:       # unfinished work is named first
                sys.exit(f"REFUSED — {len(riders)} open row(s) ride {slot}: "
                         + ", ".join(str(r.get("id")) for r in riders)
                         + " — close each one it did, or pass --reroute to move the rest along the routes")
            hand = args.hand_to.strip()
            if hand and hand not in open_after:   # checked whenever it is given, never silently ignored
                sys.exit(f"REFUSED — --hand-to {hand} is not an open delivery-plan item")
            routes = fu.raw_routes(reg)
            to_finished = [rt for rt in routes if isinstance(rt, dict) and rt.get("slot") == slot]
            if to_finished and not hand and not args.retire_routes:
                sys.exit(f"REFUSED — {len(to_finished)} route(s) still send new rows to {slot}: pass --hand-to "
                         "<the open item that owns that area now> (its routes become handed routes of that "
                         "item), or --retire-routes when no open item claims those areas")
            if to_finished and hand and args.retire_routes:
                sys.exit("REFUSED — --hand-to and --retire-routes say opposite things about the same routes: "
                         "an area is either taken by an open item or retired, never both")
            if to_finished and args.retire_routes:
                #  W582 — an area may only be retired when NO open item claims it. route_row already answers
                #  that question for a new row and already takes an `exclude` set, so the finishing item is
                #  left out of the candidates and its own routes are asked where they would go instead. A
                #  route with a real destination must be HANDED there, not retired: retiring one would
                #  silently orphan an area somebody still owns, which is worse than the sink this avoids.
                claimed = []
                for rt in to_finished:
                    _f = [str(x) for x in (rt.get("files") or [])]
                    _w = " ".join(str(x) for x in (rt.get("words") or []))
                    _ans = fu.route_row(reg, new_prompt_src, _w, _f, "medium", exclude={slot})
                    if _ans.get("slot"):
                        claimed.append(f"{_ans['slot']} claims [{', '.join(_f[:3])}] — {_ans.get('by')}")
                if claimed:
                    sys.exit("REFUSED — these areas are NOT ownerless, so retiring them would orphan work an "
                             "open item still claims; hand them on instead:\n  " + "\n  ".join(claimed))
                kept = [rt for rt in fu.raw_routes(reg) if not (isinstance(rt, dict) and rt.get("slot") == slot)]
                #  W587 — RECORDED, not merely printed. The first cut appended the sentence to `said` and
                #  removed the route, so after the round nothing in the register or either document said the
                #  area had been deliberately left ownerless. A consequence stated once in a terminal is not
                #  a consequence recorded: the next round reads the plan, not a scrollback.
                _retired = reg.setdefault("retired_areas", [])
                if not isinstance(_retired, list):
                    sys.exit("REFUSED — the register's retired_areas is not a list; repair it by hand first")
                for rt in to_finished:
                    _f = [str(x) for x in (rt.get("files") or [])]
                    _w = [str(x) for x in (rt.get("words") or [])]
                    said.append(f"route RETIRED with {slot}: [{', '.join(_f[:4])}"
                                + (f" +{len(_f) - 4} more" if len(_f) > 4 else "") + "]"
                                + " — no open item claims this area, so a new row in it is UNSCHEDULED and "
                                  "names its own slot rather than being assigned to an item that does not own it")
                    _retired.append({
                        "files": _f, "words": _w, "retired_with": slot, "retired_by": by,
                        "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                        "consequence": ("no open item claims this area, so a new row in it is UNSCHEDULED "
                                        "and names its own slot rather than being assigned to an item that "
                                        "does not own it"),
                    })
                reg["routes"] = kept
            if same and not to_finished and not riders:
                sys.exit(f"REFUSED — {slot} is already DONE {by}, with no rows riding it and no route to it: nothing left to do")
            if hand:
                try:
                    n = fu.merge_routes(reg, slot, hand)
                except ValueError as exc:
                    sys.exit(f"REFUSED — {exc}")
                said.append(f"{n} route(s) handed from {slot} to {hand}" if n else
                            f"note: no route sent rows to {slot}; --hand-to {hand} had nothing to hand")
            for r in riders:
                routed = fu.route_row(reg, new_prompt_src, str(r.get("title") or ""), list(r.get("files") or []),
                                      str(r.get("severity") or ""))
                if not routed["slot"]:
                    sys.exit(f"REFUSED — {r.get('id')} cannot be moved along the routes: re-slot it first "
                             f"(python scripts/followups.py reslot {r.get('id')} --slot P…) or add a route that owns it")
                said.append(f"{r.get('id')} moved from {slot} to {routed['slot']} — {routed['by']}")
                r["slot"] = routed["slot"]
            said.insert(0, f"{slot} already ✅ DONE {by} — finished what was left" if same else f"{slot} marked ✅ DONE {by}")

        # validate EVERYTHING before writing ANYTHING: both docs must splice, and the change must not ADD a
        # problem (one already there does not block the command that fixes it; lockstep is what render fixes)
        if not fu.plan_items(new_prompt_src):     # never render a plan it could not read, never write past it
            sys.exit("REFUSED — the delivery plan's <delivery_plan> section has no items this code can read; repair "
                     "it first (python scripts/followups.py check names the problem)")
        try:
            new_prompt = fu.splice_all(new_prompt_src, reg, new_prompt_src)
            new_living = fu.splice_all(living, reg, new_prompt_src)
        except ValueError as exc:
            sys.exit(f"REFUSED — {exc}; repair the doc's markers first")
        if args.cmd != "render":
            added = [p for p in fu.check(reg, new_prompt, new_living) if p not in before and p not in fu.LOCKSTEP]
            if added:
                for p in added:
                    print("REFUSED", p)
                return 1
        writes = [(fu.PROMPT, prompt.encode("utf-8"), new_prompt.encode("utf-8")),
                  (fu.LIVING, living.encode("utf-8"), new_living.encode("utf-8"))]
        if args.cmd not in ("render",):
            reg_write = (fu.REGISTER, fu.REGISTER.read_bytes(),
                         (json.dumps(reg, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
            if args.cmd == "done":
                # the register FIRST; whatever lands, running the same done again finishes it (a done item marked
                # by the same round is completed, not refused)
                writes.insert(0, reg_write)
            else:
                writes.append(reg_write)           # last: the register never moves unless both docs did
        try:
            fu.write_all(writes)
        except fu.PartialWrite as exc:
            if args.cmd == "done":
                sys.exit(f"REFUSED — {exc.cause}; these files carry the change and could not be put back: "
                         f"{', '.join(str(p) for p in exc.unrestored)} (every other file is as it was). Run the same "
                         "done command again once the files are free — it finishes whatever did not land")
            sys.exit(f"REFUSED — {exc.cause}; these files still carry the change and could not be put back: "
                     f"{', '.join(str(p) for p in exc.unrestored)} — run python scripts/followups.py render once "
                     "they are free (the register was not changed)")
        except OSError as exc:
            sys.exit(f"REFUSED — could not write {getattr(exc, 'filename', None) or 'a file'} ({exc.strerror or exc}); "
                     "nothing was changed (files already written were put back)")
        if args.cmd == "add":
            print(f"added {added_id}")
        for line in said:
            print(line)
    print("rendered into", fu.PROMPT.name, "and", fu.LIVING.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
