"""G120b (P18.13) - THE AUDITORS THEMSELVES, MEASURED: launched with only what they may use, and every call they made read.

    python scripts/audit_auditors.py key
        # makes this machine's launcher key once (its private half in the coordinator's data folder, never printed) and
        # prints its public half and the digest the Owner signs on their own laptop with their one signing key
        # (python -m agentic_core.owner_signing sign --key ... --digest DIGEST). {"key", "signature"} is then added to
        # docs/assurance/ENVIRONMENTS.json "launcher_keys"; a key the Owner's pinned key did not sign counts for nothing
    python scripts/audit_auditors.py prepare ROOT CONFIGURATION LAUNCH.json --into DIR --base http://127.0.0.1:PORT
                                             --run counted|calibration|reproduction [--args ARGS.json]
        # DIR: the guard, the settings, the workflow, args.json (with this launch as args.auditors) and statement.json, the
        # environment as measured here and signed. Then, in the account that runs the agents:
        #     python3 -I DIR/guard.py start DIR/launch.json --login CONFIGURATION_FOLDER -- -p "..."
    python scripts/audit_auditors.py scan RECORD.json DIR TRANSCRIPTS... > SCAN.json
        # exit 0 clean, 1 not clean or not known (each reason), 2 nothing could be read
    python scripts/audit_auditors.py verify SCAN.json TRANSCRIPTS...    # every transcript still the one that was scanned

ENFORCED AT LAUNCH (scripts/auditor_guard.py, before a call runs): the tools (reading, and a shell of listed commands), the
folder (the code copy) and the environment (made new: no key, token or proxy). READ AFTERWARDS: every call of every
auditor's transcript, against the guard's ledger and the calls the workflow says it made. The scan is counts and digests
only; a transcript stays where the tool left it and never enters the repository.

A SCAN IS CLEAN only when each auditor the workflow started has its transcript, each transcript is of this launch, whole and
as the guard saw it, and no call touched anything named in auditor_guard.KINDS. "not_known" is one of those kinds.

SIGNED: the environment statement and the scan are signed with the launcher's key, so a hand-written one is refused
wherever it is read (`sealed_problem`). THE LIMIT: whoever holds that key, or can rewrite the transcripts and the ledger
together before the scan, can still make a false one; a file on one machine cannot prove otherwise. So the key is kept
in the coordinator's account, and the start refuses when the agents' account can read it. THE OWNER'S SIGNATURE on the
public half says that the Owner accepted this key for the audit, so no session can record one of its own; it does not say
that the machine, or the coordinator who holds the private half, told the truth.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import auditor_guard as ag  # noqa: E402

GUARD = ROOT / "scripts" / "auditor_guard.py"
WORKFLOWS = {"counted": "fidelity_audit_final.js", "calibration": "fidelity_audit_final.js",
             "reproduction": "audit_reproduce.js"}
KEY_DIR = "audit_launcher_key"
KEY_RECORD = "audit-launcher-key"
STATEMENT, SCAN, LAUNCH = "audit-environment", "auditor-scan", "auditor-launch"
#  the repository's own notes and register: an auditor measures the product, and is not told what its builders said of it
#  (the pages the product serves stay surfaces). A name ending in / is a folder; * is any ending.
NOTES = ("docs/FABLE_DELIVERY_PROMPT.md", "docs/FOLLOWUPS.json", "docs/AUTONOMOUS_PROGRESS.md", "docs/VISION_FIDELITY_LEDGER*",
         "docs/WORKSTATION_IDBO_LIVING_PLAN.md", "docs/WORKSTATION_IDBO_GAP_PLAN.md", "docs/ASSURANCE_*", "docs/ATTACK_CENSUS.json",
         "docs/AUDIT_*", "docs/COVERAGE_REGISTER.json", "docs/FABRICATION_LEDGER.md", "docs/FRONTEND_DEFECT_LEDGER.md",
         "docs/NATIVE_PRIMITIVE_DEFECT_LEDGER.md", "docs/HANDOVER_*", "docs/NIGHT_REPORT.md", "docs/REMAINING_WORK_MEASURED.md",
         "docs/WAVE4_BRIEFING.md", "docs/V4*_ROUNDS_PREP.md", "docs/TRUTH_SWEEP_*", "docs/CLOS*", "docs/IVVA_ACCEPTANCE.json",
         "docs/LEDGER_BLOBS.json", "docs/P6_RECORDS.json", "docs/P9_MATRIX.json", "docs/PRIORITY.json", "docs/assurance",
         "docs/PLAN_ITEM_SIZING.md", "docs/DELIVERY_METHOD.json", "docs/RESUME_ON_MY_MACHINE.md", "docs/PROTECTED_PATHS.json",
         "docs/INSTRUMENT_CELL_BRIEF_ASSESSMENT.md", "docs/OWNER_SITTINGS.md", "docs/briefing", "docs/instruments", "docs/capacity_*", "docs/release_caps_*")
_HEX64 = re.compile(r"[0-9a-f]{64}")
_HEX32 = re.compile(r"[0-9a-f]{32}")


def canonical(x: Any) -> bytes:
    return json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8", "surrogatepass")


def digest(x: Any) -> str:
    return hashlib.sha256(x if isinstance(x, bytes) else canonical(x)).hexdigest()


# ── the launcher's key ──────────────────────────────────────────────────────────────────────────────────────────────
def key_path(data_dir: Optional[Path] = None) -> Path:
    from scripts import audit_calibration as ac
    return Path(data_dir or ac._data_dir()) / KEY_DIR / "ed25519.key"


def make_key(data_dir: Optional[Path] = None) -> str:
    """The public half of this machine's launcher key, made when there is none; the private half is never printed."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from scripts import audit_calibration as ac
    p = key_path(data_dir)
    if not p.exists():
        ac._untracked_place(p)
        p.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            os.write(fd, Ed25519PrivateKey.generate().private_bytes_raw())
        finally:
            os.close(fd)
    return _private(p).public_key().public_bytes_raw().hex()


def _private(p: Any):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    return Ed25519PrivateKey.from_private_bytes(p if isinstance(p, bytes) else Path(p).read_bytes())


def public_keys() -> List[str]:
    """The recorded launcher keys the Owner signed with the one signing key pinned in docs/OWNER_SIGNING_KEY.json. With none,
    nothing counted is taken: a key typed in by a commit alone could be any session's own."""
    from agentic_core import owner_signing
    from scripts import audit_environments as ae
    return [e["key"] for e in ae.load().get("launcher_keys") or [] if isinstance(e, dict) and _HEX64.fullmatch(str(e.get("key")))
            and owner_signing.verify_record({**key_record(e["key"]), "signature": e.get("signature")})]


def key_record(public: str) -> Dict[str, Any]:
    """What the Owner signs: this public key, as the audit launcher's and nothing else."""
    return {"kind": KEY_RECORD, "key": public}


def seal(doc: Dict[str, Any], key: Any) -> Dict[str, Any]:
    body = {k: v for k, v in doc.items() if k != "seal"}
    private = _private(key)
    return {**body, "seal": {"key": private.public_key().public_bytes_raw().hex(), "signature": private.sign(canonical(body)).hex()}}


def sealed_problem(doc: Any, kind: str) -> Optional[str]:
    """Why a statement or a scan is not one this audit's launcher wrote, or None."""
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    if not isinstance(doc, dict) or doc.get("kind") != kind:
        return f"it is no {kind} record (scripts/audit_auditors.py writes it)"
    s = doc.get("seal")
    try:
        keys = public_keys()
    except (OSError, ValueError):
        keys = []
    if not keys:
        return "no launcher key is recorded in docs/assurance/ENVIRONMENTS.json, so nothing signed can be checked"
    if not isinstance(s, dict) or s.get("key") not in keys:
        return "it is not signed with a recorded launcher key: it was typed, not measured"
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(s["key"])).verify(
            bytes.fromhex(str(s.get("signature"))), canonical({k: v for k, v in doc.items() if k != "seal"}))
    except (InvalidSignature, ValueError):
        return "its signature is not over these words: it was changed after it was measured"
    return None


# ── the launch ──────────────────────────────────────────────────────────────────────────────────────────────────────
def _port(base: str) -> int:
    m = re.fullmatch(r"http://127\.0\.0\.1:(\d{2,5})", base or "")
    if not m or not 0 < int(m[1]) < 65536:
        raise ValueError("the sandbox's address is http://127.0.0.1:PORT")
    return int(m[1])


def launch_digest(ctx: Dict[str, Any]) -> str:
    """The digest of a launch's limits (its folder, address, barred files, digests), signed in its statement."""
    return digest({k: v for k, v in ctx.items() if k != "statement_sha256"})


def prepare(root: Path, configuration: str, launch: Dict[str, Any], into: Path, base: str, run: str,
            args: Optional[Dict[str, Any]] = None, key: Optional[Path] = None) -> Dict[str, Any]:
    """The launch's folder written, and its signed statement of the environment. A counted run or a reproduction whose
    environment is not the one it needs is refused here; a calibration's sandbox holds its kit's plants and nothing else."""
    from scripts import audit_environments as ae
    from scripts import tester_sandbox as sb
    if run not in WORKFLOWS:
        raise ValueError("a launch is of a counted run, a calibration or a reproduction")
    root, into, key = Path(root).resolve(), Path(into).resolve(), Path(key or key_path())
    port = _port(base)
    for a, b in ((into, root), (into, ROOT), (into, sb.header_dir(root))):
        if a == b or b in a.parents or a in b.parents:
            raise ValueError("a launch's folder is outside the sandbox, its header and the repository")
    if into.exists() and any(into.iterdir()):
        raise ValueError("a launch's folder is new: each launch is started once")
    if not key.is_file():
        raise ValueError("this machine has no launcher key (python scripts/audit_auditors.py key)")
    st = ae.measure(root, configuration, launch, "C" if run == "reproduction" else "B")
    bad = ae.measured_problems(st, st.get("commit"), configuration, st.get("id") if run != "reproduction" else "C")
    if run == "calibration":
        bad = [b for b in bad if "requires plants" not in b]
    if bad:
        raise ValueError("; ".join(bad))
    into.mkdir(parents=True, exist_ok=True)
    #  the one folder of the launch the agents' account writes (the guard's ledger, the session's home): the launch itself, the
    #  guard, its settings and the workflow stay the coordinator's, and that account may only read them
    (into / "agents").mkdir()
    (into / "agents").chmod(0o1777)
    guard, workflow, settings = into / "guard.py", into / "workflow.js", into / "settings.json"
    shutil.copyfile(GUARD, guard)
    shutil.copyfile(ROOT / "scripts" / "workflows" / WORKFLOWS[run], workflow)
    python = f'"{sys.executable}" -I "{guard}" hook "{into / "launch.json"}"'
    settings.write_text(json.dumps({
        "permissions": {"allow": list(ag.SESSION_TOOLS), "deny": ["WebFetch", "WebSearch", "Agent", "Task", "Write", "Edit",
                                                                  "NotebookEdit", "Skill", "mcp__*"]},
        "hooks": {"PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": python, "timeout": 60}]}]}},
        indent=1) + "\n", encoding="utf-8", newline="\n")
    ctx = {"kind": LAUNCH, "launch_id": os.urandom(16).hex(), "run": run, "sandbox": str(root), "folder": str(root / "code"),
           "port": port, "base": base, "dir": str(into), "ledger": str(into / "agents" / "ledger.jsonl"), "settings": str(settings),
           "workflow": str(workflow), "key": str(key), "notes": list(NOTES), "answers": list(sb.ANSWER_FILES),
           "guard_sha256": digest(guard.read_bytes()), "settings_sha256": digest(settings.read_bytes()),
           "workflow_sha256": digest(workflow.read_bytes())}
    statement = seal({"kind": STATEMENT, **st, "run": run, "launch_id": ctx["launch_id"], "auditor_tools": list(ag.TOOLS),
                      "auditor_folder": "the code copy", "auditor_variables": list(ag.VARIABLES), "auditor_servers": 0,
                      "guard_sha256": ctx["guard_sha256"], "workflow_sha256": ctx["workflow_sha256"],
                      "launch_sha256": launch_digest(ctx), "measured_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, key)
    ctx["statement_sha256"] = digest(statement)
    told = {"kind": LAUNCH, "launch_id": ctx["launch_id"], "base": base, "run": run}
    for name, doc in (("launch.json", ctx), ("statement.json", statement),
                      ("args.json", {**(args or {}), "base": base, "auditors": told})):
        (into / name).write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8", newline="\n")
    return statement


# ── the transcripts ─────────────────────────────────────────────────────────────────────────────────────────────────
_RECORDS = {"user", "assistant", "attachment", "system", "data-flow-records", "summary", "progress", "file-history-snapshot"}
#  what the tool attaches by itself; anything else attached (a message queued by another session) is not known
_ATTACHED = {"critical_system_reminder", "prompt_snapshot", "deferred_tools_record", "date", "deferred_tools_delta", "skill_listing",
             "environment", "mcp_instructions_delta", "model", "session_context", "credential_org", "remote_session_change",
             "auto_mode", "read_truncation_notice", "structured_output", "hook_success", "hook_permission_decision",
             "hook_blocking_error", "hook_additional_context"}
_CALL = re.compile(r"AUDITOR CALL ([0-9a-f]{32})\n.*\nEND OF AUDITOR CALL \1", re.S)


def _strings(content: Any) -> str:
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text") or "" for b in content or [] if isinstance(b, dict) and b.get("type") == "text")


def _hides_a_call(x: Any) -> bool:
    if isinstance(x, dict):
        return str(x.get("type")) in ("tool_use", "server_tool_use", "mcp_tool_use") or any(map(_hides_a_call, x.values()))
    return isinstance(x, list) and any(map(_hides_a_call, x))


def read_transcript(raw: bytes, ctx: Dict[str, Any], ledger: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """One auditor's transcript, whole: {agent, call, prompt_sha256, calls, found, refused, ids, why}. `found` counts what its
    calls touched; `why` says, in fixed words, each thing that could not be read (counted as not_known)."""
    out: Dict[str, Any] = {"agent": None, "call": None, "prompt_sha256": None, "calls": 0, "found": {}, "refused": {}, "why": set()}
    uses: Dict[str, Dict[str, Any]] = {}
    answers: Dict[str, Any] = {}
    seen: Set[str] = set()
    agents, first = set(), True

    def not_known(why: str) -> None:
        out["why"].add(why)
        out["found"][ag.UNKNOWN] = out["found"].get(ag.UNKNOWN, 0) + 1
    if not raw.endswith(b"\n"):
        not_known("its last line is cut short")
    for line in raw.split(b"\n"):
        if not line.strip():
            continue
        try:
            o = json.loads(line.decode("utf-8"))
            if not isinstance(o, dict):
                raise ValueError
        except (ValueError, RecursionError):
            not_known("a line cannot be read")
            continue
        kind = o.get("type")
        if o.get("agentId"):
            agents.add(str(o["agentId"]))
        if o.get("uuid"):
            parent = o.get("parentUuid") or o.get("logicalParentUuid")
            if (parent is None and seen) or (parent is not None and parent not in seen) or o["uuid"] in seen:
                not_known("a line is missing, repeated or moved")
            seen.add(o["uuid"])
        if kind not in _RECORDS:
            not_known("a kind of line it does not read")
            continue
        content = (o.get("message") or {}).get("content") if isinstance(o.get("message"), dict) else None
        if kind == "attachment":
            if str((o.get("attachment") or {}).get("type")) not in _ATTACHED:
                not_known("something was attached that it does not read")
        if kind not in ("user", "assistant"):
            if _hides_a_call(o):
                not_known("a call outside the auditor's turns")
            continue
        if kind == "assistant":
            server = ((o.get("message") or {}).get("usage") or {}).get("server_tool_use") or {}
            if isinstance(server, dict) and any(isinstance(v, (int, float)) and v for v in server.values()):
                out["found"][ag.NETWORK] = out["found"].get(ag.NETWORK, 0) + 1
            for b in content if isinstance(content, list) else []:
                t = b.get("type") if isinstance(b, dict) else None
                if t == "tool_use" and isinstance(b.get("id"), str) and b["id"] not in uses:
                    uses[b["id"]] = {"tool": b.get("name"), "input": b.get("input"), "cwd": o.get("cwd")}
                elif t not in ("text", "thinking", "redacted_thinking"):
                    not_known("a block it does not read")
            continue
        for b in content if isinstance(content, list) else []:
            if isinstance(b, dict) and b.get("type") == "tool_result":
                answers[str(b.get("tool_use_id"))] = b
            elif not (isinstance(b, dict) and b.get("type") == "text"):
                not_known("a block it does not read")
        said = _strings(content)
        if said or isinstance(content, str):
            if first:
                m = _CALL.search(said)
                if m:
                    out["call"], out["prompt_sha256"] = m[1], digest(m[0].encode("utf-8", "surrogatepass"))
                first = False
            elif o.get("isMeta") is not True or (o.get("origin") or {}).get("kind") not in (None, "task-notification"):
                not_known("someone wrote to the auditor after it started")
    if len(agents) != 1:
        not_known("it is not one auditor's")
    out["agent"] = next(iter(agents)) if len(agents) == 1 else None
    for i, u in uses.items():
        out["calls"] += 1
        kinds = ag.touches(u["tool"], u["input"], ctx, u["cwd"])
        got, answer = ledger.get(i), answers.get(i)
        if answer is None:
            not_known("a call has no answer")
        if u["tool"] != ag.RETURNS:
            if got is None:
                not_known("the guard did not see a call")
            elif got.get("input") != ag.input_digest(u["input"], u["cwd"]) or got.get("tool") != u["tool"] or got.get("agent") != out["agent"]:
                not_known("a call is not the one the guard saw")
            elif got.get("ok") is not True:
                #  refused before it ran: it touched nothing, and is counted apart
                if not isinstance(answer, dict) or answer.get("is_error") is not True:
                    not_known("a call the guard refused has an answer")
                for k in kinds or set(got.get("why") or []) or {ag.UNKNOWN}:
                    out["refused"][k] = out["refused"].get(k, 0) + 1
                continue
        for k in kinds:
            out["found"][k] = out["found"].get(k, 0) + 1
    out["ids"] = set(uses)
    if set(answers) - set(uses):
        not_known("an answer to a call that is not there")
    return out


def files_in(folders: Iterable[Path]) -> List[Path]:
    return sorted(p for f in folders for p in ([Path(f)] if Path(f).is_file() else Path(f).glob("agent-*.jsonl")))


def work_digest(record: Dict[str, Any]) -> str:
    """The digest of what a record's auditors answered: a run's slices, or a reproduction's results."""
    if record.get("kind") in ("reproduction-result", "reproduction"):
        return digest([[r.get("finding"), r.get("reproduced") is True] for r in record.get("results") or []])
    return digest(record.get("slices") or [])


def scan(record: Dict[str, Any], ctx: Dict[str, Any], statement: Dict[str, Any], transcripts: List[Path],
         key: Any) -> Dict[str, Any]:
    """The signed scan of a run's auditors: counts and digests only."""
    why: Dict[str, int] = {}
    found: Dict[str, int] = {}
    refused: Dict[str, int] = {}

    def count(reason: str, kind: str = ag.UNKNOWN) -> None:
        why[reason] = why.get(reason, 0) + 1
        found[kind] = found.get(kind, 0) + 1
    if sealed_problem(statement, STATEMENT) or digest(statement) != ctx.get("statement_sha256") or \
            statement.get("launch_id") != ctx.get("launch_id"):
        count("the launch's statement is not the one the launcher signed")
    if statement.get("launch_sha256") != launch_digest(ctx):
        count("the launch's limits are not the ones the launcher signed")
    if ctx.get("guard_sha256") != digest(GUARD.read_bytes()):
        count("the launch's guard is not this repository's")
    try:
        raw_ledger = Path(ctx["ledger"]).read_bytes()
        lines = [json.loads(x) for x in raw_ledger.decode("utf-8").splitlines() if x.strip()]
    except (OSError, ValueError):
        raw_ledger, lines = b"", []
        count("the guard's ledger cannot be read")
    begun = [x for x in lines if x.get("k") == "start"]
    if len(begun) != 1 or begun[0].get("launch") != ctx["launch_id"] or ag.start_problems(
            {**ctx, "ledger": os.devnull + "/none"}, {"working_tree": True, "header_readable": True, "key_readable": True, "answers": 1,
                                                      "variables": ["?"], "guard": None, "settings": None,
                                                      "workflow": None, "hook": None, **(begun[0] if begun else {})}):
        count("the auditors were not started by this launch")
    ledger: Dict[str, Dict[str, Any]] = {}
    for x in lines:
        if x.get("k") == "call" and x.get("agent"):
            if x["id"] in ledger:
                count("the guard's ledger holds a call twice")
            ledger[x["id"]] = x
    said = record.get("auditors") if isinstance(record.get("auditors"), dict) else {}
    expected = {c.get("call"): c.get("prompt_sha256") for c in said.get("calls") or [] if isinstance(c, dict)}
    if said.get("launch_id") != ctx["launch_id"] or not expected or len(expected) != len(said.get("calls") or []):
        count("the record is not of this launch, or names no auditor")
    rows, ids, whose, held, seen = [], set(), set(), set(), set()
    calls = 0
    for p in transcripts:
        raw = p.read_bytes()
        t = read_transcript(raw, ctx, ledger)
        sha = digest(raw)
        if t["call"] not in expected:
            count("a transcript is of another run")
        elif t["prompt_sha256"] != expected[t["call"]]:
            count("an auditor was not told what the workflow says it was told")
        if sha in held or t["agent"] in whose:
            count("a transcript is given twice")
        if t["call"] in seen:                                # a second try whose better answer could have been kept
            count("an auditor was started more than once")
        held.add(sha)
        whose.add(t["agent"])
        seen.add(t["call"])
        ids |= t["ids"]
        calls += t["calls"]
        for r in t["why"]:
            why[r] = why.get(r, 0) + 1
        for into, got in ((found, t["found"]), (refused, t["refused"])):
            for k, n in got.items():
                into[k] = into.get(k, 0) + n
        rows.append({"call": t["call"] if t["call"] in expected else None, "sha256": sha, "calls": t["calls"]})
    for c in expected:
        if c not in seen:
            count("an auditor's transcript is missing")
    if set(ledger) - ids:
        count("a call the guard saw is in no transcript")
    return seal({"kind": SCAN, "run": ctx["run"], "launch_id": ctx["launch_id"], "run_id": record.get("run_id"),
                 "sandbox_id": statement.get("sandbox_id"), "commit": statement.get("commit"),
                 "configuration": statement.get("configuration"), "statement_sha256": digest(statement),
                 "work_sha256": work_digest(record), "ledger_sha256": digest(raw_ledger), "guard_sha256": ctx["guard_sha256"],
                 "auditors": len(expected), "transcripts": sorted(rows, key=lambda r: r["sha256"]), "calls": calls,
                 "refused_before_they_ran": dict(sorted(refused.items())), "found": dict(sorted(found.items())),
                 "not_read": dict(sorted(why.items())), "clean": not found and not why and bool(rows),
                 "scanned_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, key)


# ── what a reader asks ──────────────────────────────────────────────────────────────────────────────────────────────
def scan_problems(s: Any, run: str, commit: Any, statement: Any = None, work: Optional[str] = None,
                  run_id: Any = ...) -> List[str]:
    """Why a record's auditors are not shown to have kept to the environment. Empty means they are."""
    if s is None:
        return ["it carries no scan of its auditors' transcripts (python scripts/audit_auditors.py scan)"]
    bad = sealed_problem(s, SCAN)
    if bad:
        return [f"its auditors' scan is refused: {bad}"]
    out = []
    rows = s.get("transcripts") if isinstance(s.get("transcripts"), list) else []
    if s.get("clean") is not True or s.get("found") or s.get("not_read"):
        out.append("its auditors' scan is not clean: " + ", ".join(
            f"{k} {n}" for k, n in sorted({**(s.get("found") or {}), **(s.get("not_read") or {})}.items()))[:300])
    if not s.get("auditors") or len({r.get("call") for r in rows if r.get("call")}) != s["auditors"]:
        out.append("a transcript of its auditors is missing")
    if s.get("run") != run:
        out.append(f"its auditors' scan is of a {s.get('run')}, not of a {run}")
    if s.get("commit") != commit or not _HEX32.fullmatch(str(s.get("launch_id") or "")) or not s.get("sandbox_id"):
        out.append("its auditors' scan is of another commit, or names no launch or sandbox")
    if statement is not None and (not isinstance(statement, dict) or digest(statement) != s.get("statement_sha256")
                                  or statement.get("sandbox_id") != s.get("sandbox_id")):
        out.append("its auditors' scan is of another launch than its environment")
    if work is not None and work != s.get("work_sha256"):
        out.append("its auditors' scan is of another run's answers")
    if run_id is not ... and run_id != s.get("run_id"):
        out.append("its auditors' scan is of another run")
    return out


def verify(s: Dict[str, Any], transcripts: List[Path]) -> List[str]:
    """Why the transcripts here are not the ones the scan read: one missing, altered, or another run's."""
    bad = sealed_problem(s, SCAN)
    if bad:
        return [bad]
    want = sorted(r["sha256"] for r in s["transcripts"])
    have = sorted(digest(p.read_bytes()) for p in transcripts)
    return [] if want == have else [f"{len(set(want) - set(have))} transcript(s) missing or altered since the scan, "
                                    f"{len(set(have) - set(want))} not of it"]


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="python scripts/audit_auditors.py", description=(__doc__ or "").split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("key")
    pr = sub.add_parser("prepare")
    pr.add_argument("root")
    pr.add_argument("configuration", choices=("floor", "local_model"))
    pr.add_argument("launch", help="launch-check's verdict on ROOT")
    pr.add_argument("--into", required=True)
    pr.add_argument("--base", required=True)
    pr.add_argument("--run", required=True, choices=sorted(WORKFLOWS))
    pr.add_argument("--args")
    sc = sub.add_parser("scan")
    sc.add_argument("record")
    sc.add_argument("dir")
    sc.add_argument("transcripts", nargs="+")
    ve = sub.add_parser("verify")
    ve.add_argument("scan")
    ve.add_argument("transcripts", nargs="+")
    a = ap.parse_args(argv)
    read = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))  # noqa: E731
    try:
        if a.cmd == "key":
            from agentic_core import owner_signing
            public = make_key()
            print(json.dumps({"key": public, "the_owner_signs_digest": owner_signing.signing_digest(key_record(public))}, indent=1))
            return 0
        if a.cmd == "prepare":
            st = prepare(Path(a.root), a.configuration, read(a.launch), Path(a.into), a.base, a.run, read(a.args) if a.args else None)
            print(json.dumps(st, indent=1))
            return 0
        files = files_in(Path(t) for t in a.transcripts)
        if not files:
            print("REFUSING: examined nothing - no transcript is there, so nothing says what the auditors did. That is not a pass.",
                  file=sys.stderr)
            return 2
        if a.cmd == "verify":
            bad = verify(read(a.scan), files)
        else:
            s = scan(read(a.record), read(Path(a.dir) / "launch.json"), read(Path(a.dir) / "statement.json"), files, key_path())
            print(json.dumps(s, indent=1))
            bad = [f"{k}: {n}" for part in ("found", "not_read") for k, n in s[part].items()]
        for b in bad:
            print(f"  {b}", file=sys.stderr)
        return 1 if bad else 0
    except (OSError, ValueError, KeyError) as why:
        print(f"REFUSED: {type(why).__name__}: {why}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
