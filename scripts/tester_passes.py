"""W1676 (P4.2, the testers' row; built in M05) - THE PASSES' LEDGER (docs/TESTER_PASSES.json) AND THE OWNER'S PAGE
(docs/TESTER_PASS_REPORT.md, generated). It starts with no pass and no calibration, and nothing here runs a pass.

    python scripts/tester_passes.py begin --pass N [--cannot-be-dry]
    python scripts/tester_passes.py recalibrate --roles a,b
    python scripts/tester_passes.py record FINDINGS.json [--calibration CAL.json --sandbox R --launch LAUNCH.json] [--table REPLAY.json] [--date D]
    python scripts/tester_passes.py status
    python scripts/tester_passes.py report
    python scripts/tester_passes.py redeploy --commit C --date D --said "the Owner's words"     (W1676b)
    python scripts/tester_passes.py owner-go --date D --said "the Owner's words"                (W1676b)
    python scripts/tester_passes.py live-check --base URL --per-persona 10 --total 140         (W1676b)
    python scripts/tester_passes.py record-live COUNTED.json --root RUN --commit C --date D      (W1676b)

THE RUN SHEET (one pass; W1675 to W1676b build every step, and nothing runs before the Owner's order allows: the
build, the final audit (P5.22) and its arising items closed, then pass 0):
  begin --pass N -> tester_sandbox.py make (pass 0 and recalibrations: --calibration), serve, accounts, seed, personas
  -> the Act workflow (scripts/workflows/persona_pass.js) -> seal -> tester_findings.py candidates -> tester_replay.py
  pass (a fresh sandbox from the header; kept serving) -> the Verify workflow (W1676b; a serious-kind candidate not
  reproduced is replayed up to twice more) -> tester_findings.py judge -> for a calibration run, a --clean replay of
  its non-plant findings, then calibrate -> seal the replay sandbox -> a records round: tester_findings.py rows
  --apply --here, record, report. Replay sandboxes, and sealed sandboxes beyond the last two, are removed by literal
  path after their records round (ruled 2026-11-28: they hold synthetic records only).

W1975: begin and record (the command line) REFUSE first while any item of Phases 6 to 12 is open, excepted only
on the Owner's dated word: P10.22, and P6.9, P6.16 and P6.17 while their holds stand, said each time as open and not
passed (agentic_core/plan_followups.py audit_gate_refusals, audit_gate_carried).
begin REFUSES pass 0 or pass 1 while FU-1086 (the final audit's row) is open, or while an open row whose source names
the final audit (the marker "P5.22" with "final audit", which the audit's records round must use) is not owner-gated
(owner-gated ones are carried and listed); pass 1 until pass 0 is recorded complete; pass N > 1 while a serious finding
of an earlier pass has an open row; a number that is not the next; and for N >= 1 it names each tester not calibrated
for the current set, brief and harness digests and refuses unless --cannot-be-dry (the pass is then recorded not
countable). A pass is DRY when complete, holding no serious finding (new, standing or a regression), and countable.
TWO IN A ROW: the ledger's last two sandbox passes are both dry; a pass that is not dry sets the count back to 0. Pass 0
is never counted. The live pass's place (the switch, the redeploy, the Owner's go, the live check) is W1676b's
(built in M20: scripts/tester_live.py): redeploy and owner-go record the Owner's words in the ledger's live place, each
refused before two dry passes; live-check answers allowed with the live personas, or every reason it is refused.
The ledger starts with the place empty, and nothing here can turn the live pass on: only the ledger's state, written
by records rounds on the Owner's word, can.
W2800 (V01, P13.1): a calibration run is recorded only with its sandbox (--sandbox R), and only when that sandbox was
made by the isolating recipe: its header names every path of tester_sandbox.ANSWER_FILES as left out, and its code copy
holds none of them (the census). A sandbox made before W2800 held the tester set itself, the answer key.
W2800 review 2 (FU-2433): no calibration pass (pass 0, a recalibration) runs with the answer key readable. Its persona
agents run in a session, container or OS user whose filesystem holds the sandbox and an answer-free copy of the act
tool (python scripts/tester_act.py, run from a code copy of the commit, never from a checkout), with no repository
readable, no git answering and the header beside R (R.header) unreadable: python scripts/audit_calibration.py
launch-check --sandbox R --repo PATH, run in that account, says so. persona_pass.js refuses a calibration pass without
that verdict isolated (args.launch), and its prompts then name no commit; record --calibration takes the verdict
(--launch, on the same R), and one that is not isolated is recorded "assessor could read the pristine tree:
calibration NOT COUNTED", not complete, and calibrates no role.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

LEDGER = REPO / "docs" / "TESTER_PASSES.json"
REPORT = REPO / "docs" / "TESTER_PASS_REPORT.md"
AUDIT_ROW = "FU-1086"
AUDIT_MARK = ("P5.22", "final audit")
CONFIGURATIONS = ("floor", "stand-in", "local_model")
GENERATED = "<!-- Generated by scripts/tester_passes.py report from docs/TESTER_PASSES.json: never edit by hand. -->"
SAFEGUARDS = (
    "Every tester's feedback and finding is AI-simulated, and never a person's evidence.",
    "No child account exists on the live site; the child learner is tried in a sandbox alone, with no child's data.",
    "No tester or AI account approves or releases religious content.",
    "No tester composes the Qur'an's Arabic, and no recitation is scored.",
    "No entity is deleted, no money is moved, no setting is changed and no personal data is typed.",
    "A finding counts only if it reproduces on replay.",
)
WAITS = {
    "the outside reviewer's invitation": ("two dry passes in a row", "FU-1994 closed",
                                          "the ICO row closed (Pay the ICO data protection fee before the first "
                                          "outside user)", "FU-1990 itself"),
    "the real invitations": ("two dry passes in a row", "the live pass", "the go row (Say go for the first real "
                             "invitations to the eleven roles)"),
}


def empty() -> Dict[str, Any]:
    return {"version": 1, "about": ("The AI tester passes' ledger (W1676): the calibration runs (pass 0 and each "
                                    "recalibration), the sandbox passes, and a place for the live pass (W1676b). "
                                    "Written by scripts/tester_passes.py record only."),
            "calibrations": [], "passes": [], "live": None}


def dump(doc: Dict[str, Any]) -> str:
    return json.dumps(doc, indent=1, ensure_ascii=False) + "\n"


def load(path: Path = LEDGER) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8")) if Path(path).is_file() else empty()


class Refused(Exception):
    pass


def trailing_dry(doc: Dict[str, Any]) -> int:
    n = 0
    for p in doc.get("passes") or []:
        n = n + 1 if p.get("dry") and p.get("complete") and p.get("countable") else 0
    return n


def calibrated(doc: Dict[str, Any], digests: Dict[str, Dict[str, str]]) -> Dict[str, Optional[str]]:
    """Per role: the calibration run it is calibrated on (latest meeting the bar with today's digests), or None."""
    out: Dict[str, Optional[str]] = {}
    for role, want in digests.items():
        last = None
        for i, c in enumerate(doc.get("calibrations") or []):
            if c.get("not_counted"):            # W2800 review 2: a run with the key in reach calibrates no role
                continue
            r = (c.get("roles") or {}).get(role)
            if r is not None:
                last = (i, c, r)
        if last and last[2].get("meets_bar") and last[2].get("held_to") == want:
            out[role] = f"calibration {last[0]} ({last[1].get('date')})"
        else:
            out[role] = None
    return out


def begin(n: int, doc: Dict[str, Any], register: List[Dict[str, Any]], digests: Dict[str, Dict[str, str]],
          cannot_be_dry: bool = False) -> Dict[str, Any]:
    """Whether pass N may begin, and what it carries. Raises Refused with every reason."""
    passes = doc.get("passes") or []
    reasons, carried = [], []
    done0 = any(c.get("pass") == 0 and c.get("complete") for c in doc.get("calibrations") or [])
    last = max([p.get("pass", 0) for p in passes] + [0 if done0 else -1])
    if n != last + 1:
        reasons.append(f"pass {n} is not the next: the next is pass {last + 1}")
    by_id = {r.get("id"): r for r in register}
    if n in (0, 1):
        if (by_id.get(AUDIT_ROW) or {}).get("status") != "done":
            reasons.append(f"{AUDIT_ROW} (the final audit's row) is open: pass 0 and pass 1 wait for the audit")
        for r in register:
            src = str(r.get("source") or "")
            if r.get("status") != "done" and AUDIT_MARK[0] in src and AUDIT_MARK[1] in src.lower():
                if r.get("owner_gated"):
                    carried.append(f"{r.get('id')}: {r.get('title')} (owner-gated, carried)")
                else:
                    reasons.append(f"{r.get('id')} arose from the final audit and is open: {r.get('title')}")
    if n == 1 and not done0:
        reasons.append("pass 0, the calibration pass, is not recorded complete")
    if n > 1:
        for p in passes:
            for s in p.get("serious") or []:
                row = by_id.get(s.get("row_id")) if s.get("row_id") else next(
                    (r for r in register if r.get("title") == s.get("row_title")), None)
                if row is None or row.get("status") != "done":
                    reasons.append(f"a serious finding of pass {p.get('pass')} has an open row: {s.get('row_title')}")
    uncal = []
    if n >= 1:
        uncal = sorted(k for k, v in calibrated(doc, digests).items() if v is None)
        if uncal and not cannot_be_dry:
            reasons.append("not calibrated for the current set, brief and harness: " + ", ".join(uncal) +
                           " (pass --cannot-be-dry to run it as not countable)")
    if reasons:
        raise Refused("; ".join(reasons))
    return {"pass": n, "carried": carried, "uncalibrated": uncal, "countable": not uncal}


def commit_held(commit: str, repo: Path = REPO) -> bool:
    r = subprocess.run(["git", "cat-file", "-e", f"{commit}^{{commit}}"], cwd=repo, capture_output=True, timeout=60)
    return r.returncode == 0


def sandbox_refusals(root: Path) -> List[str]:
    """W2800 - why a calibration's sandbox does not count: not the isolating recipe, an answer file not left out by
    its header, or one in its code copy (the census of tester_sandbox.ANSWER_FILES)."""
    from scripts import tester_sandbox as sb
    head = sb.marker(Path(root))
    if head is None:
        return [f"{root} is not a tester sandbox"]
    out = []
    if head.get("recipe") != sb.RECIPE:
        out.append("the sandbox was not made by the recipe that leaves the answer files out (W2800)")
    left = sorted(set(sb.ANSWER_FILES) - set(head.get("answer_files_excluded") or []))
    if left:
        out.append("the sandbox's header does not leave out " + ", ".join(left))
    held = sb.answer_files_in(Path(root) / "code")
    if held:
        out.append("the sandbox's code copy holds the answer file(s) " + ", ".join(held))
    return out


def record(doc: Dict[str, Any], findings: Optional[Dict[str, Any]] = None, calibration: Optional[Dict[str, Any]] = None,
           date: str = "", table: Optional[Dict[str, Any]] = None, countable_roles: Optional[Dict[str, Any]] = None,
           repo: Path = REPO, register: Optional[List[Dict[str, Any]]] = None,
           sandbox: Optional[Path] = None, launch: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Append a pass (or with calibration, a calibration run); refuses a foreign commit, a backward date, a
    configuration not W1675's three, a number that is not the next. Never re-judges a recorded pass.
    Review 1 of M05 (2026-11-29): given the register (the command line always gives it), the ledger takes no pass and
    no first calibration that begin would refuse, so running the steps without begin records nothing: pass 0's first
    calibration and pass 1 wait for the final audit and its arising items, pass 1 for pass 0, pass N for the rows of
    earlier serious findings (an uncalibrated tester only makes the pass not countable, as begin's --cannot-be-dry)."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date or ""):
        raise Refused("a record is dated YYYY-MM-DD")
    dates = [x.get("date") for x in (doc.get("passes") or []) + (doc.get("calibrations") or []) if x.get("date")]
    if dates and date < max(dates):
        raise Refused(f"the date {date} is before the last record's ({max(dates)})")
    src = calibration if calibration is not None else findings
    head = (src or {}).get("run") or (src or {}).get("header") or {}
    commit = str(head.get("made_from_commit") or "")
    if not commit or not commit_held(commit, repo):
        raise Refused("the commit is not one this repository holds")
    if head.get("configuration") not in CONFIGURATIONS:
        raise Refused(f"the configuration is one of {', '.join(CONFIGURATIONS)}")
    first_calibration = calibration is not None and not any(c.get("complete") for c in doc.get("calibrations") or [])
    if register is not None and (calibration is None or first_calibration):
        n_at = head.get("pass")
        if not isinstance(n_at, int) or isinstance(n_at, bool):
            raise Refused("the record names no pass number")
        begin(n_at, doc, register, {}, cannot_be_dry=True)
    if calibration is not None and sandbox is not None:
        bad = sandbox_refusals(sandbox)
        if bad:
            raise Refused("the calibration's sandbox is not isolated: " + "; ".join(bad))
        from scripts import tester_sandbox as sb
        made = str((sb.marker(sandbox) or {}).get("made_from_commit") or "")
        if made != commit:
            raise Refused(f"the sandbox was made from {made[:12] or 'no commit'}, not the calibration's commit "
                          f"{commit[:12]}")
    isolation: Dict[str, Any] = {}
    if calibration is not None and launch is not None:
        #  W2800 review 2 (FU-2433): launch-check's verdict, taken in the agents' account on this run's sandbox
        from scripts import audit_calibration as ac
        if launch.get("kind") != ac.LAUNCH_KIND or not isinstance(launch.get("isolated"), bool):
            raise Refused("--launch is launch-check's verdict on the sandbox the calibration ran on")
        if sandbox is not None and Path(str(launch.get("sandbox") or "")).resolve() != Path(sandbox).resolve():
            raise Refused(f"the launch verdict is on {launch.get('sandbox')}, not on the calibration's sandbox {sandbox}")
        isolation = {"isolated": launch["isolated"]}
        if not launch["isolated"]:
            isolation["not_counted"] = ac.NOT_COUNTED
    if calibration is not None:
        doc.setdefault("calibrations", []).append({
            "date": date, "pass": head.get("pass"), "commit": commit, "configuration": head.get("configuration"),
            "complete": not isolation.get("not_counted"), **isolation, "set": calibration.get("set_digest"),
            "roles": {k: {x: v.get(x) for x in ("planted_cases", "caught", "catch_rate", "clean_cases", "false_alarms",
                                                "false_alarm_rate", "missed", "flagged_for_the_wrong_reason",
                                                "false_alarm_cases", "meets_bar", "bar", "basis", "held_to")}
                      for k, v in (calibration.get("roles") or {}).items()},
            "ai_simulated": True})
        return doc
    n = head.get("pass")
    last = max([p.get("pass", 0) for p in doc.get("passes") or []] + [0])
    if n != last + 1:
        raise Refused(f"pass {n} is not the next: the next is pass {last + 1}")
    serious = [f for f in findings.get("findings") or [] if f.get("status") == "confirmed" and f.get("serious")]
    roles = countable_roles or {}
    uncal = sorted(k for k, v in roles.items() if v is None)
    countable = bool(roles) and not uncal
    per = findings.get("per_tester") or {}
    doc.setdefault("passes", []).append({
        "pass": n, "date": date, "commit": commit, "configuration": head.get("configuration"),
        "complete": bool(findings.get("complete")), "dry": bool(findings.get("dry")) and countable,
        "countable": countable,
        "reasons": list(findings.get("reasons") or []) + ([f"not countable as dry: not calibrated: {', '.join(uncal)}"]
                                                         if uncal else []) + ([] if roles else
                                                                              ["not countable: no calibration given"]),
        "counts": {s: sum(1 for f in findings.get("findings") or [] if f.get("status") == s)
                   for s in ("confirmed", "not reproduced", "refuted", "unverified")},
        "serious": [{"fingerprint": f.get("fingerprint"), "title": f.get("title"), "kinds": f.get("kinds"),
                     "row_title": (f.get("draft") or {}).get("title") or f.get("title"),
                     "row_id": (f.get("row") or {}).get("id")} for f in serious],
        "findings": [{k: f.get(k) for k in ("id", "persona", "title", "status", "serious", "across", "fingerprint",
                                            "replays")} for f in findings.get("findings") or []],
        "replays": list(findings.get("replays") or []), "table": table or {},
        "testers": {k: {**v, "calibrated_on": roles.get(k)} for k, v in per.items()}, "ai_simulated": True})
    return doc


def status_said(doc: Dict[str, Any], digests: Dict[str, Dict[str, str]]) -> str:
    passes = doc.get("passes") or []
    cal = calibrated(doc, digests)
    n_cal = sum(1 for v in cal.values() if v)
    if not doc.get("calibrations"):
        nxt = ("the next step is pass 0, the calibration pass, which waits on the build, the final audit and its "
               "arising items")
    elif trailing_dry(doc) >= 2:
        nxt = "two dry passes in a row: the next step is the redeploy and the live pass (W1676b), on the Owner's go"
    else:
        nxt = f"the next step is pass {max([p.get('pass', 0) for p in passes] + [0]) + 1}"
    return (f"{len(passes)} sandbox pass(es) recorded, {trailing_dry(doc)} dry in a row; {n_cal} of {len(cal)} testers "
            f"calibrated; {nxt}.")


def _rate(r: Dict[str, Any]) -> str:
    return (f"caught {r.get('caught')} of {r.get('planted_cases')} planted case(s); {r.get('false_alarms')} false "
            f"alarm(s) in {r.get('clean_cases')} clean case(s); " + ("meets the bar" if r.get("meets_bar") else
                                                                     "below the bar"))


def report(doc: Dict[str, Any], digests: Dict[str, Dict[str, str]]) -> str:
    """docs/TESTER_PASS_REPORT.md, every figure from the ledger; regenerating is byte-identical."""
    L = [GENERATED, "", "# The AI tester passes", "", status_said(doc, digests), "",
         "Every figure here is AI-simulated: nothing a person said is counted with it.", "", "## Where the loop stands", ""]
    passes = doc.get("passes") or []
    if not passes and not doc.get("calibrations"):
        L += ["No pass has run. The first pass, pass 0 (the calibration pass), waits on the build, the final audit "
              "(P5.22) and its arising items.", ""]
    L += ["## The calibration", ""]
    cal = calibrated(doc, digests)
    latest: Dict[str, Dict[str, Any]] = {}
    for c in doc.get("calibrations") or []:
        if c.get("not_counted"):                # W2800 review 2: never shown as a tester's calibration
            continue
        for k, r in (c.get("roles") or {}).items():
            latest[k] = {**r, "date": c.get("date")}
    for role in digests:
        r = latest.get(role)
        if r is None:
            L.append(f"- {role}: UNCALIBRATED (no calibration run yet)")
        else:
            L.append(f"- {role}: {_rate(r)}, on the run of {r['date']}" + ("" if cal.get(role) else
                                                                           " - UNCALIBRATED: its digests changed since"))
    L += ["", "## The passes", ""]
    for p in passes:
        L += [f"### Pass {p['pass']} ({p['date']}, {p['commit'][:12]}, {p['configuration']})", "",
              f"- complete: {'yes' if p['complete'] else 'no'}; dry: {'yes' if p['dry'] else 'no'}; countable: "
              f"{'yes' if p['countable'] else 'no'}" + (f" ({'; '.join(p['reasons'])})" if p.get("reasons") else ""),
              f"- serious findings: {len(p.get('serious') or [])}" + "".join(
                  f"\n  - {s.get('row_title')}" for s in p.get("serious") or []),
              f"- other confirmed rows: {(p.get('counts') or {}).get('confirmed', 0) - len(p.get('serious') or [])}",
              "", "Each tester's findings, with its calibration beside them:", ""]
        for who, t in sorted((p.get("testers") or {}).items()):
            r = latest.get(who)
            L.append(f"- {who}: {t.get('findings')} finding(s), {t.get('confirmed')} confirmed, {t.get('not_reproduced')} "
                     f"not reproduced, {t.get('refuted')} refuted, {t.get('unverified')} unverified; calibration: " +
                     (_rate(r) if r else "UNCALIBRATED"))
        L += ["", "Each finding's replay result:", ""]
        for f in p.get("findings") or []:
            reps = f.get("replays") or []
            ok = next((x["replay"] for x in reps if x.get("reproduced")), None)
            L.append(f"- {f.get('title')} ({f.get('persona')}): " + (f"reproduced on replay {ok}" if ok else
                                                                      f"not reproduced on {len(reps)} replay(s)") +
                     f"; {f.get('status')}")
        L += ["", "Workstation's per-task table (from the transcripts and the replay, never an agent's say-so):", "",
              "| Role | As recorded | As replayed | The tester said |", "|---|---|---|---|"]
        rec, rep = (p.get("table") or {}).get("recorded") or {}, (p.get("table") or {}).get("replayed") or {}
        for role in digests:
            a, b = rec.get(role) or {}, rep.get(role) or {}

            def said(x):
                if not x:
                    return "not run"
                return x.get("verdict") if x.get("verdict") != "failed" else (
                    f"failed at step {x.get('first_failing_step')} ({x.get('observable')})")
            told = (a.get("tester_said") or {})
            L.append(f"| {role} | {said(a)} | {said(b)} | " + (("done" if told.get("done") else "not done") if told
                                                              else "-") + " |")
        L.append("")
    L += ["## What waits on the passes", ""]
    for what, needs in WAITS.items():
        L.append(f"- Before {what}: " + "; ".join(needs))
    from scripts import tester_live as tl          # W1676b (M20) - the switch condition by condition, the findings
    L += ["", "## The live pass", ""] + tl.report_lines(doc, None, digests) + [
          "## The standing safeguards", ""] + [f"- {s}" for s in SAFEGUARDS] + [""]
    return "\n".join(L)


def digests_now(repo: Path = REPO) -> Dict[str, Dict[str, str]]:
    from agentic_core.auth import testers
    from scripts import tester_sandbox as sb
    s = json.loads((repo / "docs/TESTER_CALIBRATION.json").read_text(encoding="utf-8"))
    return {r["id"]: {"set": sb.digest(s), "brief": sb.brief_digest(r, repo), "harness": sb.harness_digest(repo)}
            for r in testers.TESTER_ROLES}


def audit_gate(prompt_text: Optional[str] = None, register: Any = None) -> None:
    """W1975 (F05, part B): no pass begins and none is recorded while an item of Phases 6 to 12 is open (excepted
    only on the Owner's dated word: P10.22, and P6.9, P6.16 and P6.17 while their holds stand), by the rulings in P5.22's block (W1949, W2600): the passes
    follow the final audit, and the audit follows those phases. Raises Refused with every open item."""
    from agentic_core import plan_followups as pf
    reasons = pf.audit_gate_refusals(prompt_text, register)
    if reasons:
        raise Refused("the final audit's gate holds (every item of Phases 6 to 12 closes first): " + "; ".join(reasons))


def main(argv: Optional[List[str]] = None) -> int:
    from scripts import feedback_rows as fr
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--ledger", default=str(LEDGER))
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("begin")
    b.add_argument("--pass", dest="n", type=int, required=True)
    b.add_argument("--cannot-be-dry", action="store_true")
    rc = sub.add_parser("recalibrate")
    rc.add_argument("--roles", required=True)
    r = sub.add_parser("record")
    r.add_argument("findings")
    r.add_argument("--calibration")
    r.add_argument("--sandbox", help="the calibration run's sandbox root (W2800: checked for the answer files)")
    r.add_argument("--launch", help="launch-check's verdict (JSON) on that sandbox, from the agents' account (W2800)")
    r.add_argument("--table")
    r.add_argument("--date", required=True)
    sub.add_parser("status")
    sub.add_parser("report")
    rd = sub.add_parser("redeploy")
    rd.add_argument("--commit", required=True)
    rd.add_argument("--date", required=True)
    rd.add_argument("--said", required=True)
    og = sub.add_parser("owner-go")
    og.add_argument("--date", required=True)
    og.add_argument("--said", required=True)
    lc = sub.add_parser("live-check")
    lc.add_argument("--base", required=True)
    lc.add_argument("--per-persona", type=int)
    lc.add_argument("--total", type=int)
    rl = sub.add_parser("record-live")
    rl.add_argument("counted")
    rl.add_argument("--root", required=True)
    rl.add_argument("--commit", required=True)
    rl.add_argument("--date", required=True)
    a = ap.parse_args(argv)
    from scripts import tester_live as tl
    doc = load(Path(a.ledger))
    try:
        if a.cmd in ("begin", "record"):
            audit_gate()
            from agentic_core import plan_followups as pf
            for c in pf.audit_gate_carried():           # G177 - open and held off, never read as passed
                print(c["said"])
        if a.cmd == "begin":
            got = begin(a.n, doc, fr.existing_rows(fr.register_root()), digests_now(), a.cannot_be_dry)
            print(f"pass {a.n} may begin" + (f"; carried: {'; '.join(got['carried'])}" if got["carried"] else "") +
                  ("" if got["countable"] else f"; NOT COUNTABLE AS DRY: {', '.join(got['uncalibrated'])}"))
        elif a.cmd == "recalibrate":
            print(f"a recalibration of {a.roles}: make --calibration, those personas only, the replay, the Verify "
                  f"workflow, then tester_findings.py calibrate and record --calibration")
        elif a.cmd == "record":
            load_ = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))  # noqa: E731
            table = load_(a.table).get("table") if a.table else None
            if a.calibration:
                if not a.sandbox:
                    raise Refused("a calibration run is recorded with its sandbox (--sandbox R), which is checked for "
                                  "the answer files (W2800)")
                if not a.launch:
                    raise Refused("a calibration run is recorded with launch-check's verdict on its sandbox (--launch), "
                                  "taken in the account that ran the persona agents (W2800)")
                record(doc, calibration=load_(a.calibration), date=a.date, sandbox=Path(a.sandbox),
                       launch=load_(a.launch), register=fr.existing_rows(fr.register_root()))
            else:
                record(doc, load_(a.findings), date=a.date, table=table, countable_roles=calibrated(doc, digests_now()),
                       register=fr.existing_rows(fr.register_root()))
            Path(a.ledger).write_bytes(dump(doc).encode("utf-8"))
            print("recorded")
        elif a.cmd in ("redeploy", "owner-go"):
            if a.cmd == "redeploy":
                tl.record_redeploy(doc, a.commit, a.date, a.said)
            else:
                tl.record_owner_go(doc, a.date, a.said)
            Path(a.ledger).write_bytes(dump(doc).encode("utf-8"))
            print(f"recorded the {a.cmd}")
        elif a.cmd == "record-live":
            counted = json.loads(Path(a.counted).read_text(encoding="utf-8"))
            tl.record_live_pass(doc, a.date, a.commit, counted, tl.spent(Path(a.root)))
            Path(a.ledger).write_bytes(dump(doc).encode("utf-8"))
            print("recorded the live pass")
        elif a.cmd == "live-check":
            got = tl.live_allowed(doc, fr.existing_rows(fr.register_root()), digests_now(), a.base,
                                  {"per_persona": a.per_persona, "total": a.total})
            if not got["allowed"]:
                raise Refused("; ".join(got["reasons"]))
            print("the live pass is allowed, with " + ", ".join(got["personas"]))
        elif a.cmd == "status":
            print(status_said(doc, digests_now()))
        else:
            REPORT.write_bytes(report(doc, digests_now()).encode("utf-8"))
            print(f"rendered {REPORT.relative_to(REPO)}")
    except (Refused, tl.Refused) as exc:
        print(f"REFUSED: {exc}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
