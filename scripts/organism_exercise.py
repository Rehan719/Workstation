"""W2012 (P7.13; merged round G07, absorbing N07) - THE FIRST WHOLE EXERCISE ON ONE OPEN ROW, AND A SECOND THAT
IMPROVES ONE OF ITS OWN INSTRUMENTS.

    python scripts/organism_exercise.py choose                    the row the stated rule picks, and why (reads only)
    python scripts/organism_exercise.py show <exercise id>        an exercise's record

THE RULE (P7.13 clause 1; MQ14: after a replay run): an OPEN row of the register, tier 3, not owner-gated, not batched
into a round (none is building it), not religious, children's, care or money (by its files and words), whose files are
all unprotected (the loop never writes a protected path), and that waits on nothing outside itself (G166, FU-3421:
waits_on reads the condition its ACCEPT opens with, "the round that first shows ...", "once ...", "when ...", "the Owner
..."; a row it names that is done is waited on no longer); the earliest found first, then the lowest number. Each row passed over
only because it waits is named with what it waits on. A replay
run must be on record first (data/jobs/loop_replays): without one the rule chooses nothing.

THE PATH, one recorded transition each, each with its evidence (data/jobs/loop_exercises/<id>.json):
  chosen -> commissioned (agentic_core/api/commissions.py: source register_row) -> specified (the Instrument Cell's
  criteria: the row's guard) -> proposed_to_change_control (a HIGH code change the loop's proposer files; THE OWNER
  DECIDES it: the exercise stops here, "awaiting the Owner's decision", until a person's approval is read by
  approvals.persons_decision - no machine approves) -> authorised -> built (the builder's call: the native floor, or a
  recorded transcript) -> sandboxed and verified (agentic_core/sandbox/verifier.py) -> reviewed (the loop's reviewer,
  a different principal) -> packaged (agentic_core/sandbox/package.py) -> AWAITING THE CHAIN: the chain lands the
  package with its own guard, blinds, session reviews and CI, its close note closes the row, a person accepts the
  commission verified, and the census and Living Plan figures are re-rendered by the chain's round. The product never
  lands anything; a step a person or the chain makes is recorded as waiting for them, never done by the script.
A step that cannot go on (the floor produces nothing, the sandbox refuses, a verdict unmet) is recorded as the
exercise's outcome with its reason - kept, never retried silently.

THE SECOND EXERCISE (P7.13 clause 2): one instrument the first used - the reviewer's attack list
(agentic_core/sandbox/reviewer_attacks.json) - improved through the same path. The list is a protected path (the loop
never edits its own instruments in the sandbox), so its candidate is refused by the sandbox and goes to the chain as a
CRITICAL change the Owner decides; its measure is taken before and after on the replay set (planted faults the reviewer
found / planted), both with denominators, and reported whichever way it moved.

The first real exercise on the chosen row needs the Owner's decision on its Change Control record and the chain's
landing: FU-2621 (owner-gated)."""
from __future__ import annotations

import datetime
import json
import pathlib
import re
import sys
import uuid
from typing import Any, Dict, List, Optional

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

KEPT = re.compile(r"relig|quran|islam|scholar|child|kids|pupil|care(?!er)|wellbeing|medical|clinical|money|payment|"
                  r"price|ledger|wallet|invoice|economy|token_ledger|wst\b|fee\b", re.I)
WAITING_OWNER = "awaiting the Owner's decision"
WAITING_CHAIN = "awaiting the chain"
WAITS_SAID = "it waits on what is not there yet: "
STEPS = ("chosen", "commissioned", "specified", "proposed_to_change_control", "authorised", "built", "verified",
         "reviewed", "packaged")


class Refused(ValueError):
    """An exercise the script will not run or advance, with the reason."""


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def exercises_dir() -> pathlib.Path:
    from agentic_core.organism import jobs
    return jobs.jobs_dir() / "loop_exercises"


#  G166 (FU-3421, P2.40) - what a row waits on is the condition its ACCEPT OPENS with, up to the first comma, semicolon or
#  stop. Only the opening is read: a row whose own work is to build a page ("ACCEPT: the page shows ...") waits on nothing,
#  whatever its reason says of the page there is not yet. A condition written later in an ACCEPT is not seen (said, not guessed)
WAITS = re.compile(r"^(?:(?:the|a|whichever) round (?:that |which )?(?:first )?\w+|once|when(?:ever)?|until|after|if|"
                   r"the owner(?:'s)?)\b[^,;.]*", re.I)


def waits_on(row: Dict[str, Any], register: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """What must be there before this row can be built, in the row's own words, or None. A condition that names rows of
    the register, every one of them done or dropped in it, is met; a page not yet built has no such row, so it stands."""
    said = re.split(r"\bACCEPT\b(?:\s*\(\w+\))?\s*:", " ".join(str(row.get("why") or "").split()), maxsplit=1)
    m = WAITS.match(said[1].strip()) if len(said) == 2 else None
    if m is None:
        return None
    named = set(re.findall(r"\bFU-\d+\b", m.group(0)))
    over = {r.get("id") for r in (register or {}).get("items") or [] if isinstance(r, dict)
            and r.get("status") in ("done", "dropped")}
    return None if named and named <= over else m.group(0).strip()[:200]


def eligible(row: Dict[str, Any], register: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """Why a row is not eligible under the rule, or None."""
    if not isinstance(row, dict) or row.get("status") != "open":
        return "not open"
    if row.get("tier") != 3:
        return "not tier 3"
    if row.get("owner_gated"):
        return "owner-gated"
    if row.get("batched_into"):
        return f"batched into {row['batched_into'].get('round')} (a round builds it)"
    words = " ".join([str(row.get("title") or ""), str(row.get("why") or "")] + [str(f) for f in row.get("files") or []])
    if KEPT.search(words):
        return "religious, children's, care or money (by its words or files)"
    files = [str(f) for f in row.get("files") or []]
    if not files:
        return "names no file"
    from agentic_core.api import change_control as cc
    named = cc.protected_named({"affected_systems": files})
    if named is None or named:
        return "a file it names is protected (or the register could not be read)"
    waits = waits_on(row, register)
    if waits:
        return WAITS_SAID + waits
    return None


def replay_on_record() -> Optional[str]:
    from agentic_core.sandbox import replay
    d = replay.runs_dir()
    runs = sorted(d.glob("rp-*.json")) if d.is_dir() else []
    return runs[-1].stem if runs else None


def choose(register: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The row the rule picks, or none with why (see the module)."""
    run = replay_on_record()
    if run is None:
        return {"row": None, "why": "no replay run is on record: the rule chooses only after one (MQ14)"}
    reg = register if register is not None else json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))
    rows = [r for r in reg.get("items") or [] if isinstance(r, dict)]
    why = {id(r): eligible(r, reg) for r in rows}
    ok = [r for r in rows if why[id(r)] is None]
    skipped = [{"row": r.get("id"), "why": why[id(r)]} for r in rows if str(why[id(r)] or "").startswith(WAITS_SAID)]
    ok.sort(key=lambda r: (str(r.get("found") or "9999"), int(re.sub(r"\D", "", str(r.get("id"))) or 0)))
    if not ok:
        return {"row": None, "why": "no open row meets the rule", "after_replay": run, "skipped": skipped}
    return {"row": ok[0], "why": "the earliest found open tier-3 row riding no round, outside the kept and money "
                                 "domains, its files unprotected, waiting on nothing outside itself",
            "after_replay": run, "eligible": len(ok), "skipped": skipped}


def _record(ex: Dict[str, Any]) -> None:
    d = exercises_dir()
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / f"{ex['id']}.json.tmp"
    tmp.write_bytes((json.dumps(ex, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    tmp.replace(d / f"{ex['id']}.json")


def _step(ex: Dict[str, Any], step: str, evidence: Dict[str, Any]) -> None:
    ex["transitions"].append({"step": step, "at": _now(), "evidence": evidence})
    ex["at"] = step
    _record(ex)


def _end(ex: Dict[str, Any], outcome: str, why: str) -> Dict[str, Any]:
    ex["outcome"] = {"state": outcome, "why": why}
    _record(ex)
    return ex


def start(row: Dict[str, Any], *, files: List[str], guard: Dict[str, Any], blinds_text: str, submit_change,
          proposer: str = "loop-proposer") -> Dict[str, Any]:
    """The exercise up to the Owner's decision: chosen, commissioned, specified, proposed to Change Control. submit_change
    files the HIGH change (the route's own call, as the loop's proposer) and answers its id. Stops awaiting the Owner."""
    from agentic_core.api import commissions as cm
    why = eligible(row)
    if why:
        raise Refused(f"{row.get('id')} is not eligible: {why}")
    ex = {"id": "ex-" + uuid.uuid4().hex[:12], "row": {"id": row["id"], "title": row.get("title")}, "files": files,
          "guard": guard, "blinds_text": blinds_text, "transitions": [], "at": None, "outcome": None,
          "lands": "never: the chain lands a package; the product records what it waits for"}
    _step(ex, "chosen", {"rule": "P7.13 clause 1 (scripts/organism_exercise.py)", "row": row["id"],
                         "after_replay": replay_on_record()})
    criteria = [{"kind": "guard", "node": guard["node"], "is": "passed"}]
    c = cm.propose(source_kind="register_row", source_ref={"row": row["id"]}, criteria=criteria,
                   need={"what": row.get("title"), "where": ", ".join(files), "evidence": row.get("why")},
                   by_principal=proposer)
    ex["commission_id"] = c["id"]
    _step(ex, "commissioned", {"commission_id": c["id"], "state": c["state"]})
    _step(ex, "specified", {"criteria": criteria, "guard": guard["node"]})
    cca = submit_change(title=f"Fix {row['id']}: {str(row.get('title'))[:80]}", files=files,
                        description=f"The loop's exercise on {row['id']} (commission {c['id']})")
    from agentic_core.config import store_lock
    with store_lock(cm._store()):
        d = cm.read_all()
        d["commissions"][c["id"]]["authority"]["cca_id"] = cca
        cm._write(d)
    ex["cca_id"] = cca
    _step(ex, "proposed_to_change_control", {"cca_id": cca, "waits": WAITING_OWNER})
    return _end(ex, WAITING_OWNER, f"Change Control record {cca} is decided by the Owner; no machine approves it")


def load(ex_id: str) -> Dict[str, Any]:
    if not re.fullmatch(r"ex-[0-9a-f]{12}", str(ex_id)):
        raise Refused("not an exercise id")
    return json.loads((exercises_dir() / f"{ex_id}.json").read_text(encoding="utf-8"))


def advance(ex_id: str, *, client, commit: str, user_for: Dict[str, Any], weight: str = "records",
            tree: Optional[pathlib.Path] = None, markers: Optional[List[str]] = None,
            role: str = "native floor") -> Dict[str, Any]:
    """After the Owner's decision: authorised (read by approvals.persons_decision: a person's approval, or the exercise
    keeps waiting), built (the client: the floor or a recorded transcript), verified, reviewed, packaged; then it waits
    for the chain. user_for names the loop principals' accounts that move the commission ({proposer, builder})."""
    import asyncio
    from agentic_core.ai import context_manifest, loop_prompt
    from agentic_core.api import change_control as cc
    from agentic_core.api import commissions as cm
    from agentic_core.ops import approvals
    from agentic_core.organism import jobs
    from agentic_core.sandbox import package, reviewer, runner, verifier
    ex = load(ex_id)
    if ex.get("outcome", {}).get("state") != WAITING_OWNER:
        raise Refused(f"the exercise is not waiting for the Owner ({(ex.get('outcome') or {}).get('state')})")
    rec = cc._load_change(ex["cca_id"]) or {}
    try:
        person = approvals.persons_decision(rec)
    except approvals.Refused as e:
        return _end(ex, WAITING_OWNER, f"still {WAITING_OWNER}: {e}")
    c = cm.transition(ex["commission_id"], "proposed", "authorised", {}, user_for["proposer"])
    _step(ex, "authorised", {"cca_id": ex["cca_id"], "decided_by": "a person (approvals.persons_decision)",
                             "tier": c["authority"]["effective_tier"], "person_account": person.get("user_id")})
    job = jobs.enqueue("loop_sandbox_build", commission_id=ex["commission_id"], limits={"disk_mb": 0})
    cm.transition(ex["commission_id"], "authorised", "in_progress", {"job_id": job["id"]}, user_for["builder"])
    commission = {"id": ex["commission_id"], "use_class": "development_build",
                  "scope": {"files": ex["files"], "tests": [ex["guard"]["prefix"]]}}
    try:
        got = asyncio.run(loop_prompt.send("builder", commission, [{"path": f} for f in ex["files"]], client,
                                           extra_material=[("the row's text", str(ex["row"]["title"]))],
                                           commit=commit, markers=markers))
    except loop_prompt.NotProduced as e:
        _step(ex, "built", {"role": role, "produced": False, "reason": str(e)[:300]})
        return _end(ex, "not produced", f"the builder's call on the {role} produced no candidate: {str(e)[:200]}")
    except context_manifest.Refused as e:
        _step(ex, "built", {"role": role, "produced": False, "reason": str(e)[:300]})
        return _end(ex, "refused", str(e)[:300])
    cand = {"format": "edits", "edits": got["answer"]["edits"]}
    _step(ex, "built", {"role": role, "produced": True, "manifest": got["manifest"].get("digest")})
    spec = {"commit": commit, "allow": ex["files"], "candidate": cand,
            "guard": {"node": ex["guard"]["node"], "prefix": ex["guard"]["prefix"], "source": ex["guard"]["source"]},
            "blinds": {"path": "blinds_" + ex["guard"]["prefix"][5:-1] + ".py", "text": ex["blinds_text"]}}
    try:
        v = verifier.verify(spec, job_id=ex["id"].replace("ex-", "exv-"), tree=tree)
    except (verifier.Refused, runner.Refused) as e:
        _step(ex, "verified", {"verdict": "refused", "reason": str(e)[:300]})
        return _end(ex, "refused", str(e)[:300])
    _step(ex, "verified", {"verdict": v["verdict"], "checks": {r["check"]: r["state"] for r in v["checks"]}})
    rv = reviewer.review(weight=weight, candidate=cand, verification=v, guard_source=ex["guard"]["source"],
                         reviewer_id="loop-reviewer", builder_id="loop-builder", verifier_id="loop-verifier",
                         rows=[{"id": ex["row"]["id"], "title": ex["row"]["title"], "tier": 3}])
    _step(ex, "reviewed", {"recommendation": rv["recommendation"], "findings": rv["findings"],
                           "reviews_needed": rv["reviews_needed"], "counts_as_review": False})
    m = package.build(commission=cm.read_all()["commissions"][ex["commission_id"]], candidate=cand,
                      guard_source=ex["guard"]["source"], guard_name=re.search(
                          r"^def (test_w\d+[a-z]?_\w+)\(", ex["guard"]["source"], re.M).group(1),
                      blinds_text=ex["blinds_text"], verification=v, review=rv,
                      rows=[{"id": ex["row"]["id"], "close": "closed by the chain's close note", "tier": 3}], root=tree)
    _step(ex, "packaged", {"number": f"W{m['number']}", "ready_for_the_chain": m["ready_for_the_chain"],
                           "landed": False})
    return _end(ex, WAITING_CHAIN, ("the chain lands the package (its guard, blinds, session reviews, CI and the "
                                    "Owner's merge), its close note closes the row, a person accepts the commission "
                                    "verified, and the census and Living Plan figures are re-rendered by that round"))


def second_order(*, role: str, transcript: Any, set_path: Any, proposed_list: Dict[str, Any], cases: List[str],
                 markers: Optional[List[str]] = None, tree: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """P7.13 clause 2: the reviewer's attack list improved through the same path. The candidate (the list) is a
    protected path, so the sandbox refuses it (said) and it goes to the chain as a CRITICAL change; the measure
    (planted faults the reviewer found / planted) is taken on the replay set with the list now (before) and the list
    proposed (after), both kept, reported whichever way it moved."""
    from agentic_core.api import change_control as cc
    from agentic_core.sandbox import replay, reviewer
    rel = "agentic_core/sandbox/reviewer_attacks.json"
    named = cc.protected_named({"affected_systems": [rel]})
    pre = {"hypothesis": "the proposed attack list finds more of the planted faults than the list now",
           "baseline": "the list now, on the same cases and the same recorded transcript",
           "control": "the same cases, transcript and loop files, only the attack list changed"}
    before = replay.run(role=role, transcript=transcript, set_path=set_path, cases=cases, markers=markers, tree=tree,
                        **pre)
    keep = reviewer.ATTACKS
    tmp = exercises_dir() / f"attacks-proposed-{uuid.uuid4().hex[:8]}.json"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text(json.dumps(proposed_list, indent=1), encoding="utf-8", newline="\n")
    try:
        reviewer.ATTACKS = tmp
        after = replay.run(role=role, transcript=transcript, set_path=set_path, cases=cases, markers=markers,
                           tree=tree, **pre)
    finally:
        reviewer.ATTACKS = keep
    b, a = before["measures"]["planted_faults_found"], after["measures"]["planted_faults_found"]
    moved = "up" if a["n"] * max(b["of"], 1) > b["n"] * max(a["of"], 1) else (
        "down" if a["n"] * max(b["of"], 1) < b["n"] * max(a["of"], 1) else "unchanged")
    return {"instrument": rel, "protected": bool(named), "sandbox": ("refused: a protected path (the loop never "
                                                                     "edits its own instruments in the sandbox)"
                                                                     if named else "not protected"),
            "goes_to": "the chain, as a CRITICAL change the Owner decides", "before": b, "after": a, "moved": moved,
            "before_run": before["run_id"], "after_run": after["run_id"]}


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["choose"]:
        got = choose()
        print(json.dumps({"row": (got["row"] or {}).get("id"), "why": got["why"],
                          "skipped": got.get("skipped") or []}, indent=1))
        return 0
    if argv[:1] == ["show"] and len(argv) == 2:
        try:
            print(json.dumps(load(argv[1]), indent=1, ensure_ascii=False))
        except (Refused, OSError, ValueError) as e:
            print(f"REFUSED - {e}")
            return 2
        return 0
    print(__doc__.split("\n\n")[1])
    return 2


if __name__ == "__main__":
    sys.exit(main())
