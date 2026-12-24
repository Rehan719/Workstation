"""W1675b (P4.2, the testers' row; built in M05) - THE REPLAY: a pass, or one persona, re-run in a fresh sandbox made
again from the recorded header, every step re-sent in the recorded order, each step whose outcome differs reported,
each finding's cited evidence checked, and Workstation's per-task table (the QC view). The Owner's ruling of
2026-11-28 (about 14:15): a finding counts only if it reproduces on replay.

    python scripts/tester_replay.py pass --root R --into NEW [--clean] [--candidates C.json] [--act ACT.json]
                                         [--keep-serving]
    python scripts/tester_replay.py persona --root R --role ROLE --into NEW [--upto STEP] [--candidates C.json]
    python scripts/tester_replay.py table --root R [--replay NEW] [--act ACT.json]

R is a sealed pass sandbox. pass makes a fresh sandbox at NEW through tester_sandbox.make with R's header: the
recorded commit's code copy, the configuration, the seed read from R's secrets/, the plants (or none with --clean).
It refuses (exit 2, each reason) a commit this repository does not hold, a stand-in version other than the recorded
one, or a code copy whose manifest digest differs from the recorded one (with or without the plants); it says when the
harness's digest differs. It serves NEW, makes the accounts and seeds as recorded, and re-sends every recorded step of
every persona in the recorded seq order, one at a time, as its persona, each reference resolved from the replay's own
earlier answers (the recorded id is never re-sent); a step the recording refused is never sent (it is screened again
and the result said); a step the current screens refuse is not sent (said); a page read is re-read from the new copy.
Each step is compared on its status, each spec observable and fails_when, the normalised digest, the stand-in tags
and the canary hits by owner; never at or elapsed_ms. NEW/replay.json holds the replay id (replay-<16 hex>), the pass
and run ids replayed, the commit, the code digest, the plants or none, the harness digest, each step same or differs
(which observable, recorded and replayed, screened), and with --candidates each candidate's evidence reproduced or not
(a candidate with no evidence is not reproduced, said why). Exit 0 when nothing differs, 1 when something differs, 2
when it could not replay. NEW is sealed unless --keep-serving (then it says how to seal it: W1676b's verifiers act
there). A replay sandbox holds synthetic records only and is removed by literal path after its pass's records round
(ruled). Never a non-loopback base, never a step the recording refused, never a spec step's inputs changed, never
timing compared. Prints no secret.

THE PER-TASK TABLE (in replay.json, and printed by table): per role, the task spec id and digest, the steps run, the
steps as specified, the first step that is not and which observable, whether fails_when is met, and the verdict (as
specified, failed, not run), as recorded and as replayed, with the tester's own verdict beside them when the Act record
is given. Computed from the transcripts and the replay only, never from an agent's say-so.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

COMPARED = ("status", "fails_when_met", "digest", "standin_tags", "canary_hits")


class CannotReplay(Exception):
    """Exit 2: the replay could not be made; its sentence says why."""


def transcripts(root: Path) -> Dict[str, List[Dict[str, Any]]]:
    out = {}
    for p in sorted((Path(root) / "pass" / "transcripts").glob("*.jsonl")):
        lines = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
        out[p.stem] = [x for x in lines if not x.get("header")]
    return out


def header_reasons(head: Dict[str, Any], repo: Path = REPO) -> Tuple[List[str], List[str]]:
    """(reasons it cannot be replayed, things said): the commit held, the stand-in's version, the harness's digest."""
    from scripts import tester_sandbox as sb
    cannot, said = [], []
    try:
        sb.resolve_commit(head.get("made_from_commit"), repo)
    except sb.Refused:
        cannot.append(f"the recorded commit {str(head.get('made_from_commit'))[:12]} is not one this repository holds")
    if head.get("configuration") == "stand-in" and head.get("stand_in") != sb.standin_digest(repo):
        cannot.append("the stand-in model's version is not the recorded one, so its answers would differ")
    if head.get("harness") != sb.harness_digest(repo):
        said.append("the harness's digest differs from the recorded one: the screens or the record may have changed")
    return cannot, said


def code_reason(head: Dict[str, Any], made: Dict[str, Any], clean: bool) -> Optional[str]:
    want = head.get("code_clean") if clean else head.get("code")
    if made.get("code") != want:
        return ("the new code copy's manifest digest differs from the recorded one" +
                (" without the plants" if clean else " (with its plants)"))
    return None


def _compare(rec: Dict[str, Any], rep: Dict[str, Any]) -> List[Dict[str, Any]]:
    from scripts.tester_harness import mask_text
    diffs = []
    for k in COMPARED:
        if rec.get(k) != rep.get(k):
            diffs.append({"observable": k, "recorded": mask_text(json.dumps(rec.get(k)))[:300],
                          "replayed": mask_text(json.dumps(rep.get(k)))[:300]})
    a = {o["observable"]: o["as_specified"] for o in rec.get("spec_check") or []}
    b = {o["observable"]: o["as_specified"] for o in rep.get("spec_check") or []}
    for k in sorted(set(a) | set(b)):
        if a.get(k) != b.get(k):
            diffs.append({"observable": f"spec {k}", "recorded": a.get(k), "replayed": b.get(k)})
    return diffs


def _swap(value: Any, swaps: Dict[str, str]) -> Any:
    if not swaps:
        return value
    text = json.dumps(value, ensure_ascii=False)
    for old, new in swaps.items():
        text = text.replace(old, new)
    return json.loads(text)


def replay_steps(rec_root: Path, new_root: Path, transport, base: str, routes, only: Optional[str] = None,
                 upto: Optional[int] = None) -> Dict[str, Any]:
    """Re-send every recorded step in seq order in the new sandbox and compare. Returns the step records."""
    from scripts import tester_act as ta
    from scripts import tester_harness as th
    rec = transcripts(rec_root)
    lines = sorted((x for p in rec.values() for x in p), key=lambda x: x.get("seq") or 0)
    if only:
        lines = [x for x in lines if x["persona"] == only and (upto is None or x["step"] <= upto)
                 ] + [x for x in lines if x["persona"] != only and x.get("method") not in (None, "GET")]
        lines.sort(key=lambda x: x.get("seq") or 0)
    sessions: Dict[str, Any] = {}
    acts: Dict[str, Any] = {}
    step_map: Dict[Tuple[str, int], int] = {}
    out = []
    for line in lines:
        who = line["persona"]
        if who not in sessions:
            sessions[who] = th.PersonaSession(new_root, who, transport=transport, base=base, routes=routes)
            acts[who] = ta.Act(new_root, who, sessions[who])
        s, act = sessions[who], acts[who]
        kind = line.get("kind")
        res: Dict[str, Any] = {"persona": who, "recorded_step": line["step"], "kind": kind, "seq": line.get("seq")}
        if kind == "verdict":
            act.verdict(bool(line.get("done")), str(line.get("why") or ""), line.get("steps"))
            step_map[(who, line["step"])] = len(s.steps())
            res.update(same=True, sent=False, said="a verdict: recorded, nothing sent")
        elif kind in ("survey", "runbook"):
            #  G103 - a survey answer and a drill's result are the recording's own: nothing is sent to compare
            s._write({**{k: v for k, v in line.items() if k not in ("step", "run", "seq")},
                      "step": len(s.steps()) + 1, "run": s.run, "seq": th.next_seq(new_root),
                      "replayed_from": line["step"]})
            step_map[(who, line["step"])] = len(s.steps())
            res.update(same=True, sent=False, said=("a survey answer: a lead, nothing sent" if kind == "survey" else
                                                    "a drill on its own server: run again with tester_runbook.py"))
        elif line.get("status") is None and line.get("refused_by_harness") and kind != "page":
            #  NEVER SENT: the recording refused it. It is screened again and the result said
            why = th.screen(line["method"], base, line["path"], line.get("query") or {}, line.get("body"),
                            line.get("template"), routes) or s.role_refusal(
                line["method"], line["path"], line.get("query") or {}, line.get("body"), line.get("template"), kind,
                line.get("account") or "own")
            s._write({"step": len(s.steps()) + 1, "kind": kind, "persona": who, "run": s.run,
                      "method": line["method"], "path": line["path"], "template": line.get("template"),
                      "status": None, "refused_by_harness": "refused as recorded" + (f": {why}" if why else ""),
                      "seq": th.next_seq(new_root), "replayed_from": line["step"]})
            step_map[(who, line["step"])] = len(s.steps())
            res.update(same=why is not None, sent=False, refused_again=why is not None,
                       said=("refused again: " + why) if why else ("the recording refused it and today's screens "
                                                                   "do not: never sent, said"))
        else:
            #  a persona replay re-sends the other personas' earlier writes as plain calls: the state its steps saw
            as_call = bool(only) and who != only
            if kind == "spec" and not as_call:
                try:
                    got = act.step(int(line["spec_index"]))
                except ta.Refused as exc:
                    got = {"status": None, "refused_by_harness": str(exc)}
            elif kind == "page":
                try:
                    act.page(line["page"])
                    got = s.steps()[-1]
                except ta.Refused as exc:
                    got = {"status": None, "refused_by_harness": str(exc)}
            else:
                swaps = {}
                for ref in line.get("references") or []:
                    if ref.get("from_step") is None or ref.get("value") is None:
                        continue
                    new_step = step_map.get((who, ref["from_step"]))
                    try:
                        swaps[ref["value"]] = str(th.at_path(s.answer(new_step), ref["field"]))
                    except (KeyError, TypeError):
                        continue
                got = s.send(line["method"], _swap(line["path"], swaps), _swap(line.get("query") or {}, swaps),
                             _swap(line.get("body"), swaps), kind=kind,
                             extra={"account": line["account"]} if line.get("account") else None)
            if kind == "page":
                a = [f["sha256"] for f in line.get("files") or []]
                b = [f["sha256"] for f in got.get("files") or []]
                diffs = [] if a == b else [{"observable": "page files", "recorded": len(a), "replayed": len(b)}]
            else:
                diffs = _compare({k: v for k, v in line.items() if not (as_call and k in ("spec_check",
                                                                                       "fails_when_met"))}, got)
            if got.get("step") is not None:
                step_map[(who, line["step"])] = got["step"]
            res.update(replayed_step=got.get("step"), sent=got.get("status") is not None, same=not diffs,
                       differs=diffs)
        out.append(res)
    return {"steps": out, "step_map": {f"{k[0]}:{k[1]}": v for k, v in step_map.items()}}


def check_candidates(candidates: List[Dict[str, Any]], new_root: Path, replayed: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Each candidate's cited evidence against the replayed answer at its step: reproduced only when every item holds."""
    from scripts import tester_harness as th
    from scripts import tester_sandbox as sb
    seed = sb.secret(new_root, "seed")
    head = sb.marker(new_root)
    out = []
    for c in candidates:
        ev = [e for e in (c.get("evidence") or []) if isinstance(e, dict) and isinstance(e.get("step"), int)]
        if not ev:
            out.append({"candidate": c.get("id"), "reproduced": False,
                        "why": "it cites no evidence, so nothing could be checked on replay"})
            continue
        run = sb.run_id(head["pass"], head["configuration"], c["persona"], seed)
        checks, ok = [], True
        for e in ev:
            n = replayed["step_map"].get(f"{c['persona']}:{e['step']}")
            line = None
            if n is not None:
                tp = Path(new_root) / "pass" / "transcripts" / f"{c['persona']}.jsonl"
                line = next((json.loads(x) for x in tp.read_text(encoding="utf-8").splitlines()
                             if x.strip() and json.loads(x).get("step") == n), None)
            if line is None:
                checks.append({"step": e["step"], "holds": False, "why": "the step was not replayed"})
                ok = False
                continue
            holds, why = True, "as cited"
            ans = None
            if line.get("status") is not None:
                import gzip
                raw = gzip.decompress((Path(new_root) / "pass" / "bodies" / run / f"{n}.json.gz").read_bytes())
                try:
                    ans = json.loads(raw.decode("utf-8"))
                except ValueError:
                    ans = raw.decode("utf-8", "replace")
            text = json.dumps(ans, ensure_ascii=False) if ans is not None else ""
            if "status" in e and e["status"] != line.get("status"):
                holds, why = False, f"answered {line.get('status')}, not {e['status']}"
            if "field" in e:
                try:
                    v = th.at_path(ans, e["field"])
                    if "value" in e and v != e["value"]:
                        holds, why = False, "the field holds another value on replay"
                except (KeyError, TypeError):
                    holds, why = False, "the field is absent on replay"
            if "sentence" in e and e["sentence"] not in text:
                holds, why = False, "the sentence is not said on replay"
            if "absent_sentence" in e and e["absent_sentence"] in text:
                holds, why = False, "the sentence cited as absent is said on replay"
            checks.append({"step": e["step"], "holds": holds, "why": why})
            ok = ok and holds
        out.append({"candidate": c.get("id"), "reproduced": ok, "checks": checks})
    return out


def task_table(root: Path, act: Optional[Dict[str, Any]] = None) -> Dict[str, Dict[str, Any]]:
    """Per role, from the transcripts alone: the spec steps as recorded (never an agent's say-so)."""
    from agentic_core.auth import testers
    from scripts import tester_sandbox as sb
    rec = transcripts(root)
    said = {p.get("persona"): p.get("main_task") for p in ((act or {}).get("personas") or [])}
    out = {}
    for r in testers.TESTER_ROLES:
        steps = [x for x in rec.get(r["id"], []) if x.get("kind") == "spec"]
        n = len(r["task"]["steps"])
        bad = next((x for x in steps if x.get("fails_when_met")), None)
        first_obs = None
        if bad:
            first_obs = next((o["observable"] for o in bad.get("spec_check") or [] if not o["as_specified"]), None)
        ran = sorted({x.get("spec_index") for x in steps})
        verdict = "not run" if not steps else ("failed" if bad else ("as specified" if len(ran) == n else "not run"))
        row = {"task": r["task"]["id"], "digest": sb.digest(r["task"]), "steps": n, "steps_run": len(ran),
               "as_specified": sum(1 for x in steps if not x.get("fails_when_met")),
               "first_failing_step": bad.get("spec_index") if bad else None, "observable": first_obs,
               "fails_when_met": bool(bad), "verdict": verdict}
        if r["id"] in said:
            row["tester_said"] = said[r["id"]]
        out[r["id"]] = row
    return out


def replay_id(rec_root: Path, new_root: Path) -> str:
    return "replay-" + hashlib.sha256(f"{Path(rec_root).resolve()}|{Path(new_root).resolve()}".encode()).hexdigest()[:16]


def record(rec_root: Path, new_root: Path, replayed: Dict[str, Any], clean: bool,
           candidates: Optional[List[Dict[str, Any]]] = None, act: Optional[Dict[str, Any]] = None,
           said: Optional[List[str]] = None) -> Dict[str, Any]:
    from scripts import tester_sandbox as sb
    head, new = sb.marker(rec_root) or {}, sb.marker(new_root) or {}
    seed = sb.secret(rec_root, "seed")
    doc = {"replay": replay_id(rec_root, new_root), "pass": head.get("pass"),
           "runs": sorted({sb.run_id(head.get("pass"), head.get("configuration"), p, seed)
                           for p in transcripts(rec_root)}),
           "commit": head.get("made_from_commit"), "code": new.get("code"), "configuration": head.get("configuration"),
           "plants": None if clean else head.get("plants"), "clean": clean, "harness": sb.harness_digest(),
           "header_of": {k: head.get(k) for k in ("made_from_commit", "code", "code_clean", "seed_digest", "plants",
                                                    "configuration", "pass")},
           "said": list(said or []), "steps": replayed["steps"],
           "differs": sum(1 for s in replayed["steps"] if not s.get("same")),
           "table": {"recorded": task_table(rec_root, act), "replayed": task_table(new_root, act)}}
    if candidates is not None:
        doc["candidates"] = check_candidates(candidates, new_root, replayed)
    return doc


def main(argv: Optional[List[str]] = None) -> int:
    from scripts import tester_harness as th
    from scripts import tester_sandbox as sb
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("pass", "persona"):
        p = sub.add_parser(name)
        p.add_argument("--root", required=True)
        p.add_argument("--into", required=True)
        p.add_argument("--clean", action="store_true")
        p.add_argument("--candidates")
        p.add_argument("--act")
        p.add_argument("--keep-serving", action="store_true")
        if name == "persona":
            p.add_argument("--role", required=True)
            p.add_argument("--upto", type=int)
    t = sub.add_parser("table")
    t.add_argument("--root", required=True)
    t.add_argument("--replay")
    t.add_argument("--act")
    a = ap.parse_args(argv)
    act = json.loads(Path(a.act).read_text(encoding="utf-8")) if getattr(a, "act", None) else None
    if a.cmd == "table":
        print(json.dumps({"recorded": task_table(Path(a.root), act),
                          **({"replayed": task_table(Path(a.replay), act)} if a.replay else {})}, indent=1))
        return 0
    root, new = Path(a.root), Path(a.into)
    head = sb.marker(root)
    try:
        if head is None or not head.get("torn_down"):
            raise CannotReplay("the root is not a sealed tester sandbox")
        cannot, said = header_reasons(head)
        if cannot:
            raise CannotReplay("; ".join(cannot))
        plants = None
        if head.get("plants") and not a.clean:
            plants = Path(head["plants"]["file"])
            if not plants.is_file():
                raise CannotReplay("the recorded plants file is not at its recorded path")
        try:
            made = sb.make(new, head["pass"], head["configuration"], head["made_from_commit"], plants,
                           sb.secret(root, "seed"))
        except sb.Refused as exc:
            raise CannotReplay(str(exc)) from None
        why = code_reason(head, made, a.clean)
        if why:
            raise CannotReplay(why)
        serving = sb.serve(new)
        base = f"http://127.0.0.1:{serving['port']}"
        sb.accounts(new, sb.http_transport(), base)
        sb.review_accounts(new)                                          # G103
        sb.seed(new, sb.http_transport(), base)
        replayed = replay_steps(root, new, th.http_transport(), base, th.checkout_routes(),
                                getattr(a, "role", None), getattr(a, "upto", None))
        cands = json.loads(Path(a.candidates).read_text(encoding="utf-8")) if a.candidates else None
        doc = record(root, new, replayed, a.clean, (cands or {}).get("candidates") if isinstance(cands, dict)
                     else cands, act, said)
        (new / "replay.json").write_bytes((json.dumps(doc, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
        if a.keep_serving:
            print(f"replayed into {new}: {doc['differs']} step(s) differ; still serving (seal it with: python "
                  f"scripts/tester_sandbox.py seal --root {new})")
        else:
            sb.seal(new)
            print(f"replayed into {new}: {doc['differs']} step(s) differ; sealed")
        return 1 if doc["differs"] else 0
    except CannotReplay as exc:
        print(f"COULD NOT REPLAY: {exc}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
