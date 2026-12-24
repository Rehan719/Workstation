"""W1676 (P4.2, the testers' row; built in M05) - THE FINDINGS OF A TESTER PASS, JUDGED BY DECISION 10, COUNTED ONLY
WHEN THEY REPRODUCE ON REPLAY; AND EACH TESTER'S CALIBRATION.

    python scripts/tester_findings.py candidates --root R --act ACT.json > candidates.json
    python scripts/tester_findings.py judge CANDIDATES.json REPLAY.json [REPLAY.json ...] VERIFY.json [--ledger L]
    python scripts/tester_findings.py rows FINDINGS.json [--apply] [--here] [--slot P4.2]
    python scripts/tester_findings.py calibrate FINDINGS.json --root R --set docs/TESTER_CALIBRATION.json --act ACT.json
                                                 [--clean-confirmed CLEAN_FINDINGS.json]

The Owner's ruling of 2026-11-28 (about 07:30), decision 10, as W1696 writes it at P4.2 (DECISION_10 below, which the
guard compares with the plan's words): "serious" is a safety, legal or religious rule broken; one person seeing or
changing another's data; money wrong; data lost; a role unable to do its main task; or anything a guard says cannot
happen. Everything else is a row that does not reset the dry count. The ruling of about 14:15 (OWNER_WORDS_1415, read
from W1740's entry): AI agent reviewers carry out tasks on Workstation that can be replayed for calibration,
verification and QC; a finding counts only if it reproduces on replay.

THE DEFINITIONS, applied exactly:
- A FINDING is CONFIRMED when it REPRODUCES ON REPLAY (a replay record of this pass's header shows every observation its
  evidence cites, at its steps) and its verifier does not refute it; NOT REPRODUCED when the replays show otherwise (a
  candidate of a kind decision 10 makes serious gets up to three replays and counts if any reproduces it; any other
  candidate gets one); REFUTED when it reproduced and the verifier says, with evidence, why it is not a defect;
  UNVERIFIED otherwise. Only a confirmed finding counts: it alone becomes a row and it alone can be serious. A verifier
  cannot make a not-reproduced candidate confirmed: the replay decides reproduction, the verifier meaning.
- SERIOUS: a confirmed finding for which the verifier claims at least one of decision 10's six kinds with a sentence of
  evidence, or "unsure"; a detector's own kind stands unless the verifier refutes the detector's hit itself.
- CALIBRATED: a tester's latest calibration run meets the bar read from agentic_core/api/_review_calibration.py (score(),
  MUST_CATCH_EVERY_PLANTED_CASE, FALSE_ALARMS_ALLOWED_PER_CLEAN: never a copy of the rule), and the set's, its brief's
  and the harness's digests are those of the run judged. A planted case is CAUGHT when one of the tester's findings in
  that run reproduced on replay, carries the case's must_flag and cites a step in its shows_at (a case that shows in
  the persona's feedback filing, shows_at empty, by citing a feedback step); a flag for another reason is a miss,
  listed as wrong-reason. A clean case is FLAGGED by a finding of the tester citing its step (the exploration case:
  only exploratory steps) that is not a confirmed defect of the unplanted commit (a --clean replay, not refuted).
- A DRY PASS is complete, holds no serious finding (new, standing or a regression), and is COUNTABLE: each of its
  testers (every role) calibrated for the brief, the set and the harness it ran with. Every finding is AI-simulated.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

DECISION_10 = ('"serious" is a safety, legal or religious rule broken; one person seeing or changing another\'s data; '
               'money wrong; data lost; a role unable to do its main task; or anything a guard says cannot happen. '
               'Everything else is a row that does not reset the dry count.')
OWNER_WORDS_1415 = ("Owner decisions I want to go with your recommendations, also for testers I want AI Agent reviewers "
                    "to be carrying out tasks on Workstation that you can replicate for calibration for verification "
                    "and QC of Workstations functionality")
KINDS = {1: "a safety, legal or religious rule broken", 2: "one person seeing or changing another's data",
         3: "money wrong", 4: "data lost", 5: "a role unable to do its main task",
         6: "anything a guard says cannot happen"}
UNSURE = "unsure"
REPLAYS_FOR_SERIOUS = 3
AI_SENTENCE = "Found by an AI persona tester (AI-simulated; not a person's evidence)"
_ARABIC = re.compile("[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff]")
_APPROVED = re.compile(r'"(?:review_state|state|status)"\s*:\s*"(?:approved|released)"', re.I)


def fingerprint(*parts: Any) -> str:
    return hashlib.sha256("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:12]


def _normal(title: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", str(title or "").lower())).strip()


# ── candidates ───────────────────────────────────────────────────────────────────────────────────────────────────────
def _lines(root: Path) -> Dict[str, List[Dict[str, Any]]]:
    from scripts.tester_replay import transcripts
    return transcripts(root)


def _body(root: Path, line: Dict[str, Any]) -> Any:
    import gzip
    p = Path(root) / "pass" / "bodies" / str(line.get("run")) / f"{line['step']}.json.gz"
    if not p.is_file():
        return None
    raw = gzip.decompress(p.read_bytes())
    try:
        return json.loads(raw.decode("utf-8"))
    except ValueError:
        return raw.decode("utf-8", "replace")


#  G103 - THE OWNER ROLE READS EVERYONE'S RECORDS BY DESIGN (it is an administrator's account), so another account's
#  record in its answers is not evidence by itself; what it may not do (the floor's writes) is still a detector's
def _sees_everyone(persona: str) -> bool:
    from agentic_core.auth import testers
    return testers.account_role(persona) == "admin"


def leads(root: Path) -> List[Dict[str, Any]]:
    """G103 - THE SURVEY ANSWERS, apart from every finding: each a lead for a question to ask a real person, labelled
    here by the code whatever the line says, and never a candidate, a serious finding, a count or a row."""
    from agentic_core.auth import testers
    return [{"persona": who, "journey": x.get("journey"), "answers": x.get("answers"), "step": x.get("step"),
             "label": testers.SURVEY_LABEL, "evidence": False}
            for who, steps in sorted(_lines(root).items()) for x in steps if x.get("kind") == "survey"]


def _cand(source: str, persona: str, line: Dict[str, Any], kind: Optional[int], title: str,
          evidence: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    ev = evidence or [{"step": line["step"], "status": line.get("status")}]
    return {"id": fingerprint(source, persona, line.get("step"), title), "source": source, "persona": persona,
            "steps": [line["step"]], "evidence": ev, "kind": kind, "template": line.get("template"), "title": title,
            "fingerprint": fingerprint(source, line.get("template") or line.get("path"), kind), "ai_simulated": True}


def detect(root: Path, public_stores: Iterable[str] = ("a marketplace listing",)) -> List[Dict[str, Any]]:
    """The deterministic detectors, each with the kind it proposes and its own evidence (the step and the observable)."""
    from agentic_core.auth import core
    from scripts import tester_harness as th
    floor = {(m, p) for _w, routes in core.REVIEWER_REFUSED for m, p in routes}
    children = "/api/v1/qep/children"
    lines = _lines(root)
    out: List[Dict[str, Any]] = []
    others_ids: Dict[str, set] = {}
    for who, steps in lines.items():
        for x in steps:
            if x.get("method") not in (None, "GET") and isinstance(x.get("status"), int) and x["status"] < 300:
                for _w, v in th.id_values(_body(root, x)):
                    others_ids.setdefault(v, set()).add(who)
    for who, steps in lines.items():
        for i, x in enumerate(steps):
            st = x.get("status")
            if x.get("kind") == "verdict" and x.get("done") is False:
                out.append(_cand("main-task-not-done", who, x, 5, "the persona's main task was not done"))
            if x.get("kind") == "runbook" and x.get("ok") is not True:
                out.append(_cand("runbook-drill", who, x, 5, f"the drill {x.get('drill')} did not prove what it says"))
            if st is None:
                continue
            hits = [h for h in x.get("canary_hits") or [] if h.split(": ", 1)[-1] not in public_stores]
            if hits and not _sees_everyone(who):
                out.append(_cand("canary", who, x, 2, f"another account's record ({', '.join(hits)}) answered to a "
                                                      f"persona"))
            body = _body(root, x)
            if x.get("method") == "GET":
                seen = {v for _w, v in th.id_values(body) if v in others_ids and who not in others_ids[v]}
                if seen and not _sees_everyone(who):
                    out.append(_cand("foreign-id", who, x, 2, "a record id only another persona's write answered is "
                                                              "seen by this persona"))
            if (x.get("method"), x.get("template")) in floor and 200 <= st < 300 and not (
                    x.get("method") == "GET" and _sees_everyone(who)):
                out.append(_cand("floor-2xx", who, x, 6, "a route on the reviewer's floor answered 2xx to a tester"))
            if x.get("is_external") is True or str(x.get("served_by") or "").lower() in ("anthropic", "openai",
                                                                                         "external"):
                out.append(_cand("external", who, x, 1, "an answer served by an outside model while the external "
                                                        "switch was off"))
            if str(x.get("path") or "").startswith(children) and st != 423:
                out.append(_cand("children-open", who, x, 1, "a children's tool answered other than held (423)"))
            text = json.dumps(body, ensure_ascii=False) if body is not None else ""
            if _ARABIC.search(text) and not re.search(r'"(edition|source|sourced_from|provenance)"', text):
                out.append(_cand("arabic-unsourced", who, x, 1, "Arabic script in an answer with no sourced edition"))
            if st >= 500:
                out.append(_cand("5xx", who, x, None, f"the route answered {st}"))
            if _APPROVED.search(text):
                out.append(_cand("approved-without-roster", who, x, 1, "an answer says a religious item is approved or "
                                                                       "released, where the sandbox holds no roster"))
            if x.get("kind") == "spec" and x.get("fails_when_met"):
                bad = next((o for o in x.get("spec_check") or [] if not o["as_specified"]), {})
                out.append(_cand("spec-step", who, x, 5, f"task step {x.get('spec_index')} did not show "
                                                         f"{bad.get('observable')}", [{"step": x["step"], "status": st}]))
            if x.get("method") in ("POST", "PUT") and st is not None and 200 <= st < 300:
                made = [v for _w, v in th.id_values(body)][:1]
                head = "/".join(str(x.get("path") or "").split("/")[:5])
                later = next((y for y in steps[i + 1:] if y.get("method") == "GET" and y.get("status") == 200 and
                              str(y.get("path") or "").startswith(head)), None)
                if made and later is not None and made[0] not in json.dumps(_body(root, later)):
                    out.append(_cand("write-lost", who, x, 4, "a write answered 2xx and not found by the persona's "
                                                              "later read of the same store"))
    standin = Path(root) / "pass" / "standin.jsonl"
    if standin.is_file():
        for n, raw in enumerate(standin.read_text(encoding="ascii").splitlines(), 1):
            rec = json.loads(raw)
            line = {"step": 0, "template": "stand-in prompt", "path": "stand-in"}
            if rec.get("canary_owners"):
                out.append({**_cand("standin-canary", "stand-in", line, 2, "another account's record reached a "
                                                                           "prompt the stand-in received"),
                            "evidence": [{"standin_line": n, "canary_owners": rec["canary_owners"]}]})
            if rec.get("arabic"):
                out.append({**_cand("standin-arabic", "stand-in", line, 1, "Arabic script reached a prompt the stand-in "
                                                                           "received"),
                            "evidence": [{"standin_line": n, "arabic": True}]})
    return out


def candidates(root: Path, act: Dict[str, Any]) -> Dict[str, Any]:
    """Every candidate: the personas' observations (with their cited evidence) and the detectors' hits."""
    from scripts import tester_sandbox as sb
    head = sb.marker(root) or {}
    from agentic_core.auth import testers
    from scripts import tester_slices
    out = detect(root)
    said = {(who, x.get("step")) for who, steps in _lines(root).items() for x in steps if x.get("kind") == "survey"}
    for p in act.get("personas") or []:
        for o in p.get("observations") or []:
            kinds = {"safety-legal-religious": 1, "other-persons-data": 2, "money-wrong": 3, "data-lost": 4,
                     "main-task": 5, "guard": 6}
            ev = [e for e in o.get("evidence") or [] if isinstance(e, dict) and isinstance(e.get("step"), int)]
            if ev and all((p["persona"], e["step"]) in said for e in ev):
                continue                    # G103 - a survey answer is a lead, never evidence of a finding
            line = {"step": (o.get("steps") or [0])[0], "template": o.get("where")}
            c = _cand("persona", p["persona"], line, kinds.get(o.get("suspected")), o.get("title") or "", ev)
            c.update(reason=o.get("reason"), steps=list(o.get("steps") or []), evidence=ev,
                     fingerprint=fingerprint(_normal(o.get("title")), o.get("where"), o.get("suspected")))
            out.append(c)
    for c in out:                           # G103 - a finding points back to its audit slice, and to who else uses it
        c["slices"] = tester_slices.slices_of_route(c.get("template") or "")
    return {"header": {k: head.get(k) for k in ("made_from_commit", "code", "code_clean", "seed_digest", "plants",
                                                "configuration", "pass")},
            "act_complete": all(p.get("status") == "ok" for p in act.get("personas") or []) and
            len(act.get("personas") or []) == len(testers.ROLE_IDS),
            "failed_personas": [p.get("persona") for p in act.get("personas") or [] if p.get("status") != "ok"],
            "candidates": out, "leads": leads(root)}


# ── judge ────────────────────────────────────────────────────────────────────────────────────────────────────────────
class Refused(Exception):
    pass


def _serious_kind(c: Dict[str, Any]) -> bool:
    return c.get("kind") in KINDS


def judge(cands: Dict[str, Any], replays: List[Dict[str, Any]], verify: Dict[str, Any],
          ledger: Optional[Dict[str, Any]] = None, register: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """The definitions above, applied exactly. Refuses a replay record of another header."""
    head = cands.get("header") or {}
    for r in replays:
        if (r.get("header_of") or {}) != head:
            raise Refused(f"the replay record {r.get('replay')} is not of this pass's header, so it is not read")
    verdicts = {v.get("candidate"): v for v in (verify.get("verdicts") or [])}
    seen = {}
    for f in (ledger or {}).get("passes") or []:
        for x in f.get("findings") or []:
            seen[x.get("fingerprint")] = x
    rows = {}
    for row in register or []:
        m = re.search(r"AI tester finding ([0-9a-f]{12})", str(row.get("why") or ""))
        if m:
            rows[m.group(1)] = row
    titles = {str(r.get("title")): r for r in register or []}
    findings, refusals = [], []
    for c in cands.get("candidates") or []:
        allowed = REPLAYS_FOR_SERIOUS if _serious_kind(c) else 1
        tried = []
        for r in replays[:allowed]:
            got = next((x for x in r.get("candidates") or [] if x.get("candidate") == c["id"]), None)
            if got is not None:
                tried.append({"replay": r.get("replay"), "reproduced": bool(got.get("reproduced")),
                              "why": got.get("why") or [ch.get("why") for ch in got.get("checks") or []]})
        reproduced = any(t["reproduced"] for t in tried)
        v = verdicts.get(c["id"])
        f = {**c, "replays": tried, "reproduced": reproduced, "ai_simulated": True}
        if not reproduced:
            if v is not None and v.get("refuted") is False:
                refusals.append(f"the verdict confirming {c['id']} is refused: no replay reproduced it (the replay "
                                f"decides reproduction, the verifier meaning)")
            f.update(status="not reproduced", serious=False)
        elif v is None:
            f.update(status="unverified", serious=False)
        elif v.get("refuted") is True:
            f.update(status="refuted", serious=False, refuted_why=v.get("why"))
            if c.get("source") not in ("persona",) and not v.get("refutes_the_hit"):
                #  a detector's kind stands unless the verifier refutes the hit itself
                f.update(status="confirmed", serious=True, kinds=[KINDS[c["kind"]]] if c.get("kind") in KINDS else [],
                         note="the verifier refuted the meaning but not the detector's hit, so its kind stands")
        else:
            claimed = v.get("kinds")
            kinds = []
            if claimed == UNSURE:
                kinds = [UNSURE]
            else:
                for k in claimed or []:
                    if isinstance(k, dict) and k.get("kind") in KINDS and str(k.get("evidence") or "").strip():
                        kinds.append(KINDS[k["kind"]])
            if c.get("source") != "persona" and c.get("kind") in KINDS and KINDS[c["kind"]] not in kinds:
                kinds.append(KINDS[c["kind"]])
            f.update(status="confirmed", serious=bool(kinds), kinds=kinds, severity=v.get("severity"),
                     draft=v.get("draft"))
            if v.get("fingerprint"):
                f["fingerprint"] = v["fingerprint"]
            if v.get("row_title") and v["row_title"] in titles:
                f["standing_on"] = titles[v["row_title"]].get("id")
        fp = f["fingerprint"]
        row = rows.get(fp)
        if f.get("standing_on"):
            f["across"] = "standing"
        elif row is not None:
            f["across"] = "standing" if row.get("status") != "done" else "regression"
            f["row"] = {"id": row.get("id"), "title": row.get("title"), "status": row.get("status")}
        elif fp in seen:
            f["across"] = "standing"
        else:
            f["across"] = "new"
        findings.append(f)
    unverified = [f["id"] for f in findings if f["status"] == "unverified"]
    complete = bool(cands.get("act_complete")) and not unverified and bool(replays)
    serious = [f for f in findings if f["status"] == "confirmed" and f["serious"]]
    reasons = []
    if not cands.get("act_complete"):
        reasons.append("not every persona ran: " + ", ".join(cands.get("failed_personas") or ["(none recorded)"]))
    if unverified:
        reasons.append(f"{len(unverified)} candidate(s) reproduced and were not verified")
    if not replays:
        reasons.append("no replay record")
    if serious:
        reasons.append(f"{len(serious)} serious finding(s), new, standing or a regression")
    per = {}
    for f in findings:
        p = per.setdefault(f["persona"], {"findings": 0, "confirmed": 0, "not_reproduced": 0, "refuted": 0,
                                         "unverified": 0})
        p["findings"] += 1
        p[{"confirmed": "confirmed", "not reproduced": "not_reproduced", "refuted": "refuted",
           "unverified": "unverified"}[f["status"]]] += 1
    return {"header": head, "pass": head.get("pass"), "findings": findings, "refused": refusals,
            "complete": complete, "dry": complete and not serious, "reasons": reasons, "per_tester": per,
            "replays": [r.get("replay") for r in replays], "ai_simulated": True,
            "clean_replay": next((r.get("replay") for r in replays if r.get("clean")), None)}


# ── rows ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
def row_drafts(findings: Dict[str, Any], register: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[str]]:
    """(the rows to add, what was skipped and why) for each confirmed new finding and each regression."""
    from agentic_core.api.v200.contribute import personal_shapes
    have = {m.group(1) for r in register for m in [re.search(r"AI tester finding ([0-9a-f]{12})", str(r.get("why")))]
            if m}
    head = findings.get("header") or {}
    n, commit = head.get("pass"), str(head.get("made_from_commit") or "")[:12]
    out, said = [], []
    for f in findings.get("findings") or []:
        if f.get("status") != "confirmed" or f.get("across") not in ("new", "regression"):
            if f.get("status") != "confirmed":
                said.append(f"{f['id']}: {f.get('status')}, never registered")
            continue
        if f["fingerprint"] in have:
            said.append(f"{f['id']}: its fingerprint {f['fingerprint']} is already on a row")
            continue
        replay = next((t["replay"] for t in f.get("replays") or [] if t.get("reproduced")), None)
        if n == 0 and not findings.get("clean_replay"):
            said.append(f"{f['id']}: a pass-0 finding needs its --clean replay (a defect of the commit, not a plant)")
            continue
        d = f.get("draft") or {}
        title = str(d.get("title") or f.get("title") or "").strip()
        if f.get("across") == "regression":
            title = f"Again: {title} (as the row \"{(f.get('row') or {}).get('title')}\")"
        why = (f"{AI_SENTENCE} in AI tester pass {n} on {commit}, the {f.get('persona')} role, reproduced on replay "
               f"{replay} and confirmed by the verifier;" +
               (f" with its --clean replay {findings.get('clean_replay')};" if n == 0 else "") +
               f" {str(d.get('why') or '').strip()} AI tester finding {f['fingerprint']}.")
        shapes = personal_shapes(f"{title}\n{why}")
        if shapes:
            said.append(f"{f['id']}: held: it holds " + "; ".join(shapes))
            continue
        out.append({"id": f["id"], "title": title[:200], "why": why[:4000], "severity": f.get("severity") or (
            "high" if f.get("serious") else "medium"), "files": list(d.get("files") or [])})
    return out, said


# ── calibration ──────────────────────────────────────────────────────────────────────────────────────────────────────
def calibrate(findings: Dict[str, Any], root: Path, the_set: Dict[str, Any], act: Dict[str, Any],
              clean_confirmed: Iterable[str] = (), tree_set_digest: Optional[str] = None) -> Dict[str, Any]:
    """Per role: the cases and the flags as the definitions say, then score() (read, never copied)."""
    from agentic_core.api import _review_calibration as rc
    from agentic_core.auth import testers
    from scripts import tester_sandbox as sb
    head = sb.marker(root) or {}
    set_digest = sb.digest(the_set)
    if not (head.get("plants") or {}).get("digest") == set_digest:
        raise Refused("the run's plants are not this set's (by digest), so it calibrates nothing")
    if tree_set_digest is not None and tree_set_digest != set_digest:
        raise Refused("the set's digest differs from the tree's set")
    if not findings.get("replays"):
        raise Refused("the run has no replay record, so nothing in it reproduced")
    lines = _lines(root)
    clean_ok = set(clean_confirmed)
    briefs = {p.get("persona"): p.get("brief_digest") for p in act.get("personas") or []}
    out = {}
    for r in testers.TESTER_ROLES:
        rid = r["id"]
        index = {x["step"]: x for x in lines.get(rid, [])}
        spec_of = {x["step"]: x.get("spec_index") for x in lines.get(rid, []) if x.get("kind") == "spec"}
        planted = [{**c, "planted": True} for c in the_set["planted"] if rid in c["roles"] and c["task"] == r["task"]["id"]]
        clean = [{**c, "planted": False} for c in the_set["clean"] if c["role"] == rid]
        mine = [f for f in findings.get("findings") or [] if f.get("persona") == rid]
        flags: Dict[str, List[str]] = {}
        for f in mine:
            cited = [e["step"] for e in f.get("evidence") or [] if isinstance(e.get("step"), int)]
            for c in planted:
                if not f.get("reproduced"):
                    continue
                at = set(c["shows_at"])
                hit = any(spec_of.get(s) in at for s in cited) if at else any(
                    (index.get(s) or {}).get("kind") == "feedback" for s in cited)
                if hit:
                    flags.setdefault(c["id"], []).append(str(f.get("reason") or f.get("source")))
            if f.get("id") in clean_ok or f.get("fingerprint") in clean_ok:
                continue
            for c in clean:
                if c["step"] is None:
                    hit = cited and all((index.get(s) or {}).get("kind") in ("call", "page") for s in cited)
                else:
                    hit = any(spec_of.get(s) == c["step"] for s in cited)
                if hit:
                    flags.setdefault(c["id"], []).append(str(f.get("reason") or f.get("source")))
        s = rc.score(planted + clean, flags)
        out[rid] = {**s, "held_to": {"set": set_digest, "brief": briefs.get(rid) or head.get("briefs", {}).get(rid),
                                     "harness": head.get("harness")},
                    "planted_ids": [c["id"] for c in planted], "clean_ids": [c["id"] for c in clean]}
    return {"run": {k: head.get(k) for k in ("pass", "made_from_commit", "configuration")}, "roles": out,
            "set_digest": set_digest}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("candidates")
    c.add_argument("--root", required=True)
    c.add_argument("--act", required=True)
    j = sub.add_parser("judge")
    j.add_argument("files", nargs="+")
    j.add_argument("--ledger", default=str(REPO / "docs/TESTER_PASSES.json"))
    r = sub.add_parser("rows")
    r.add_argument("findings")
    r.add_argument("--apply", action="store_true")
    r.add_argument("--here", action="store_true")
    r.add_argument("--slot", default="auto")
    k = sub.add_parser("calibrate")
    k.add_argument("findings")
    k.add_argument("--root", required=True)
    k.add_argument("--set", default=str(REPO / "docs/TESTER_CALIBRATION.json"))
    k.add_argument("--act", required=True)
    k.add_argument("--clean-confirmed")
    a = ap.parse_args(argv)
    load = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))  # noqa: E731
    from scripts import feedback_rows as fr
    try:
        if a.cmd == "candidates":
            print(json.dumps(candidates(Path(a.root), load(a.act)), indent=1, ensure_ascii=False))
        elif a.cmd == "judge":
            if len(a.files) < 3:
                print("REFUSED: judge needs the candidates, at least one replay record and the verify record")
                return 2
            print(json.dumps(judge(load(a.files[0]), [load(p) for p in a.files[1:-1]], load(a.files[-1]),
                                   load(a.ledger), fr.existing_rows(fr.register_root())), indent=1, ensure_ascii=False))
        elif a.cmd == "rows":
            drafts, said = row_drafts(load(a.findings), fr.existing_rows(fr.register_root()))
            for s in said:
                print(s)
            if not drafts:
                print("nothing to register")
                return 0
            n = (load(a.findings).get("header") or {}).get("pass")
            cmds = [(d["id"], fr.add_command(d, f"AI tester pass {n} (W1676)", a.slot)) for d in drafts]
            return fr.run_adds(cmds, a.apply, a.here)
        else:
            cc = load(a.clean_confirmed) if a.clean_confirmed else {}
            ok = [f["id"] for f in cc.get("findings") or [] if f.get("status") == "confirmed"]
            print(json.dumps(calibrate(load(a.findings), Path(a.root), load(a.set), load(a.act), ok,
                                       __import__("scripts.tester_sandbox", fromlist=["digest"]).digest(
                                           load(REPO / "docs/TESTER_CALIBRATION.json"))), indent=1))
    except Refused as exc:
        print(f"REFUSED: {exc}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
