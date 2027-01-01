"""G120b (P18.13) - THE AUDITORS THEMSELVES, MEASURED: launched with only what they may use, and every call they made read.

    python scripts/audit_auditors.py key
        # makes this machine's launcher key once (its private half in the coordinator's data folder, never printed) and
        # prints its public half and the digest the Owner signs on their own laptop with their one signing key
        # (python -m agentic_core.owner_signing sign --key ... --digest DIGEST). {"key", "signature"} is then added to
        # docs/assurance/ENVIRONMENTS.json "launcher_keys"; a key the Owner's pinned key did not sign counts for nothing
    python scripts/audit_auditors.py args --run RUN --date D --into ARGS.json [--configuration C] [--commit C] [--slices SLICES.json]
                                          [--kit KIT] [--packet PACKET.json] [--part N --of M]
        # G183: the workflow's arguments for one run, written to a new file and never shown: a calibration's come out of its kit,
        # which the coordinator does not open, and without that kit's own ids and reasons. RUN: one of prepare's, or holdout
        # G207: --part N --of M: the Nth of M near equal shares of the declared slices, in their order; the caller picks no slice
    python scripts/audit_auditors.py serve ROOT         # the sandbox's server, in a box too: an auditor signed in as its
        # administrator asks it for things, so it must not be able to read the repository, the plants' header or the key
    python scripts/audit_auditors.py prepare ROOT CONFIGURATION --into DIR --run counted|calibration|reproduction
                                             [--args ARGS.json] [--launch LAUNCH.json]
        # of a sandbox being served. launch-check is taken inside the box the auditors will run in (or LAUNCH.json's verdict is
        # read); the sandbox's made-up accounts are opened, one per role, each behind a loopback address of its own
        # (scripts/auditor_accounts.py). DIR: the guard, the settings, the workflow, args.json (with this launch as
        # args.auditors) and statement.json, the environment as measured here and signed
    python scripts/audit_auditors.py start DIR --login CONFIGURATION_FOLDER [--claude FILE] [-- -p "..."]
        # the session, in the box: a root of its own that holds the system, the code copy (read only) and the launch, and
        # neither the repository, the plants' header, the key, the passwords nor any other session's files
        # (in a separate account instead: python3 -I DIR/guard.py start DIR/launch.json --login ... there; never a counted run)
        # G200: with no prompt given, it asks the session for the launch's one workflow, which carries its own arguments
    python scripts/audit_auditors.py record DIR --login CONFIGURATION_FOLDER > RECORD.json
        # G200: the run's record as Claude Code itself kept it, never as the session's model retold it: of this launch's
        # workflow alone (the script it ran is the launch's, by digest), whole and once. The folder of its transcripts is said
        # on stderr. Exit 2 and nothing on stdout when there is none
    python scripts/audit_auditors.py close DIR          # the accounts closed and the sandbox sealed: before the scan
    python scripts/audit_auditors.py void DIR
        # G207: a counted launch that was closed and broke off is declared void, for good: only when what it left shows why (not
        # seen to end, no whole record, a slice that did not complete, a scan that is not clean, DAMAGE to its files, BEGUN BY
        # HAND, ANSWERED BEFORE START). One that counts is refused. Until then no other launch of the same part, or of the whole run, is made
    python scripts/audit_auditors.py ledger             # G207: how many counted launches the ledger holds, and its file's digest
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
from the auditors (the box does not hold it), and the start refuses when they could read it. THE OTHER LIMIT, of agents that run
inside the coordinator's own session (a Workflow started there, with no session of its own): they are the same process and
the same user, so no file can be kept from them, no launch-check can call them isolated, and nothing they do is taken as
E3, E4 or E5. The auditors' session is therefore always a new one, and a person signs it in. THE OWNER'S SIGNATURE on the
public half says that the Owner accepted this key for the audit, so no session can record one of its own; it does not say
that the machine, or the coordinator who holds the private half, told the truth.

THE COUNTED LAUNCHES ARE NUMBERED (G207), one numbering for every commit, in a ledger beside the key (LEDGER: append only, locked): each
signed statement carries its number and the digest of the statement before it. `start` writes there when the session ends what it
left, by digest, and how many answers the door gave: only that is scanned, and a session not seen to end never counts. THE LIMIT is
the key's: whoever holds it can begin another ledger. Whoever can only write the ledger's file can cut it back at the
end of a line, and nothing in it shows that: so the `ledger` command's two numbers are said outside this machine after each `prepare`,
each `start` and each scan. A launch whose whole record was once scanned clean is never void again. And a launch can be made void by damaging its files, or by a session or a request
before `start`: the note names it (DAMAGE, BEGUN BY HAND, ANSWERED BEFORE START), and the edition prints it.
"""
from __future__ import annotations

import argparse
import contextlib
import errno
import hashlib
import json
import os
import re
import shutil
import socket
import sys
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import auditor_accounts as acc  # noqa: E402
from scripts import auditor_guard as ag  # noqa: E402

GUARD = ROOT / "scripts" / "auditor_guard.py"
WORKFLOWS = {"counted": "fidelity_audit_final.js", "calibration": "fidelity_audit_final.js",
             "reproduction": "audit_reproduce.js"}
KEY_DIR = "audit_launcher_key"
KEY_RECORD = "audit-launcher-key"
STATEMENT, SCAN, LAUNCH = "audit-environment", "auditor-scan", "auditor-launch"
LEDGER, VOID, LAUNCHES, GENESIS = "counted_launches.jsonl", "audit-launch-void", "counted-launches", "0" * 64      # G207
#  the repository's own notes and register: an auditor measures the product, and is not told what its builders said of it
#  (the pages the product serves stay surfaces). A name ending in / is a folder; * is any ending.
NOTES = ("docs/FABLE_DELIVERY_PROMPT.md", "docs/FOLLOWUPS.json", "docs/AUTONOMOUS_PROGRESS.md", "docs/VISION_FIDELITY_LEDGER*",
         "docs/WORKSTATION_IDBO_LIVING_PLAN.md", "docs/WORKSTATION_IDBO_GAP_PLAN.md", "docs/ASSURANCE_*", "docs/ATTACK_CENSUS.json",
         "docs/AUDIT_*", "docs/COVERAGE_REGISTER.json", "docs/FABRICATION_LEDGER.md", "docs/FRONTEND_DEFECT_LEDGER.md",
         "docs/NATIVE_PRIMITIVE_DEFECT_LEDGER.md", "docs/HANDOVER_*", "docs/NIGHT_REPORT.md", "docs/REMAINING_WORK_MEASURED.md",
         "scripts/audit_auditors.py", "integration_tests/test_g120b_auditors.py",      # G183: how a calibration is put together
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
        #  G189: without O_BINARY Windows opens it as text and writes each 0x0A of the key as two bytes (about 12 keys in 100)
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
        try:
            os.write(fd, Ed25519PrivateKey.generate().private_bytes_raw())
        finally:
            os.close(fd)
    return _private(p).public_key().public_bytes_raw().hex()


def _private(p: Any):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    raw = p if isinstance(p, bytes) else Path(p).read_bytes()
    if len(raw) != 32:                    # one that Windows wrote as text before G189: undone only when that gives this very file back
        key = raw.replace(b"\r\n", b"\n")
        raw = key if len(key) == 32 and key.replace(b"\n", b"\r\n") == raw else raw
    return Ed25519PrivateKey.from_private_bytes(raw)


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


# ── G207: the counted launches, numbered ────────────────────────────────────────────────────────────────────────────
def _synced(files: Iterable[Path], top: Path) -> None:
    """Files, and their folders up to `top`, on the disk before a row vouches for them (a power cut)."""
    files = [Path(f) for f in files if Path(f).is_file()]
    for p in [*files, *({d for f in files for d in f.parents if d == top or top in d.parents} if os.name != "nt" else ())]:
        fd = os.open(p, (os.O_RDWR if os.name == "nt" else os.O_RDONLY) | getattr(os, "O_BINARY", 0))  # Windows opens no folder, and syncs only what may be written
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _ledger_rows(raw: bytes) -> "tuple[List[Dict[str, Any]], List[str]]":
    """(the rows, the text at its end that a power cut tore and no row has kept yet). Torn text stays where it is, and the next row
    added is {"torn": [that text]}: a line that cannot be read and is not said so is ValueError."""
    rows, torn = [], []
    for x in raw.split(b"\n")[:None if raw and not raw.endswith(b"\n") else -1]:
        text = x.decode("utf-8", "backslashreplace")
        try:
            row = json.loads(text)
        except ValueError:
            row = None
        if row is None and (not torn or text.startswith('{"torn"'[:max(len(text), 1)])):      # after the first, only the row that was to say so
            torn.append(text)
        elif isinstance(row, dict) and row.get("torn", []) == torn:
            rows.append(row)
            torn = []
        else:
            raise ValueError(f"the ledger of the counted launches ({LEDGER}, beside the key) cannot be read whole, so no launch is numbered")
    return rows, torn


@contextlib.contextmanager
def ledger(key: Any):
    """(its rows, what adds one) of the launcher's own ledger, locked while it is read and added to. A row is a counted launch's
    signed statement, after {"made", "at", "launch", "served"}: what its folder holds; {"started", "login"} before its session begins,
    {"ended", ...} after (`_ended`), {"counted"} when its whole record was scanned clean, {"void": its signed note}, or {"torn"}."""
    p = Path(key).parent / LEDGER
    with os.fdopen(os.open(p, os.O_RDWR | os.O_CREAT | getattr(os, "O_BINARY", 0), 0o600), "r+b") as fh:
        if os.name == "nt":
            import msvcrt

            def hold(how: int) -> None:
                fh.seek(2 ** 30)                             # past the rows: a byte that is locked cannot be read on Windows
                msvcrt.locking(fh.fileno(), how, 1)
            take, leave = (lambda: hold(msvcrt.LK_LOCK)), (lambda: hold(msvcrt.LK_UNLCK))
        else:
            import fcntl
            take, leave = (lambda: fcntl.flock(fh, fcntl.LOCK_EX)), (lambda: fcntl.flock(fh, fcntl.LOCK_UN))
        take()
        try:
            fh.seek(0)
            raw = fh.read()
            rows, torn = _ledger_rows(raw)
            owed = [{"torn": torn}] if torn else []
            rows += owed
            before = b"\n" if raw and not raw.endswith(b"\n") else b""

            def add(row: Dict[str, Any]) -> None:
                nonlocal before
                fh.seek(0, os.SEEK_END)
                fh.write(before + b"".join(canonical(r) + b"\n" for r in [*owed, row]))
                fh.flush()
                _synced([p], p.parent)
                before = b""
                owed.clear()
                rows.append(row)
            yield rows, add
        finally:
            leave()


def made(rows: List[Dict[str, Any]], into: Path) -> "tuple[Dict[str, Any], Dict[str, Any], Any]":
    """(the launch, its signed statement, its server's port) the ledger holds of a launch's folder, or ValueError."""
    signed = {r["launch_id"]: r for r in rows if r.get("kind") == STATEMENT}
    for r in reversed(rows):
        if r.get("at") == str(Path(into).resolve()) and r.get("made") in signed:
            return r["launch"], signed[r["made"]], r["served"]
    raise ValueError("this launch is not in the ledger beside this key")


def launched(rows: List[Dict[str, Any]], commit: Any, configuration: Any) -> List[Dict[str, Any]]:
    """The statements of the counted launches of one commit and configuration, in their order."""
    return [r for r in rows if r.get("kind") == STATEMENT and (r.get("commit"), r.get("configuration")) == (commit, configuration)]


def voided(rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """{launch id: the signed note} of the launches declared void."""
    return {r["void"]["statement"]["launch_id"]: r["void"] for r in rows if "void" in r}


def launches(rows: List[Dict[str, Any]], commit: Any, key: Any) -> Dict[str, Any]:
    """What a joined record says of the whole ledger, signed: every counted launch there is, by number, commit, configuration and digest."""
    held = [[r.get("commit"), r.get("configuration"), digest(r)] for r in rows if r.get("kind") == STATEMENT]
    return seal({"kind": LAUNCHES, "held": held, "other_commits": sum(c != commit for c, _conf, _sha in held),
                 "torn_rows": sum("torn" in r for r in rows)}, key)


def part_name(part: Any) -> str:
    return f"part {part.get('part')} of {part.get('of')}" if isinstance(part, dict) else "the whole run"


def _may_follow(rows: List[Dict[str, Any]], commit: Any, configuration: Any, part: Optional[Dict[str, Any]]) -> None:
    """ValueError when this launch could give a second answer: a part, or the whole run, is launched again only once its launch before is
    void, and a part beside no launch that is not another part of the same split."""
    void = voided(rows)
    for st in launched(rows, commit, configuration):
        was = st.get("part")
        if st["launch_id"] in void:
            continue
        if not part or not was or was["part"] == part["part"] or (was["of"], was["slices_sha256"]) != (part["of"], part["slices_sha256"]):
            raise ValueError(f"launch number {st['launch_number']} of this commit ({part_name(was)}) is not void, and {part_name(part)} would be a "
                             "second answer beside it: it is used, or, if it broke off, declared void first (python "
                             "scripts/audit_auditors.py void its folder)")


def share(items: List[Any], of: int) -> List[List[Any]]:
    """The items in `of` near equal runs, in their order: the one split there is."""
    size, more = divmod(len(items), of)
    return [items[i * size + min(i, more):(i + 1) * size + min(i + 1, more)] for i in range(of)]


def part_of(slices: Dict[str, Any], part: Any, of: Any) -> Dict[str, Any]:
    """{"slices": the slices document with this part's only, "part": what the signed statement says of it}, or ValueError."""
    from scripts import audit_completeness as comp
    held = slices["slices"]
    if type(part) is not int or type(of) is not int or not 1 <= part <= of <= len(held):
        raise ValueError(f"--part N --of M: N from 1 to M, and M no more than the {len(held)} slices")
    if [str(s.get("id")) for s in held] != comp.declared_slices(json.loads(comp.SLICES.read_text(encoding="utf-8"))):
        raise ValueError("a run in parts is of every declared slice in its order, and this slices file is not docs/AUDIT_SLICES.json's")
    return {"slices": {**slices, "slices": share(held, of)[part - 1]}, "part": {"part": part, "of": of, "slices_sha256": digest(slices)}}


def _stated_part(run: str, args: Any) -> Optional[Dict[str, Any]]:
    """What a statement says of the part it launches, with the slices it is really given: what the join computes again."""
    p = (args or {}).get("part")
    if p is None:
        return None
    given = args.get("slices")
    ids = [str(s.get("id")) for s in given["slices"]] if isinstance(given, dict) and given.get("slices") else []
    if run != "counted" or not ids or not isinstance(p, dict) or set(p) != {"part", "of", "slices_sha256"} or \
            type(p["part"]) is not int or type(p["of"]) is not int or not 1 <= p["part"] <= p["of"] or not _HEX64.fullmatch(str(p["slices_sha256"])):
        raise ValueError("only a counted run is launched in parts, and its arguments are the ones args --part N --of M wrote")
    return {**p, "slices": ids, "given_sha256": digest(given)}


# ── the launch ──────────────────────────────────────────────────────────────────────────────────────────────────────
def _port(base: str) -> int:
    m = re.fullmatch(r"http://127\.0\.0\.1:(\d{2,5})", base or "")
    if not m or not 0 < int(m[1]) < 65536:
        raise ValueError("the sandbox's address is http://127.0.0.1:PORT")
    return int(m[1])


def launch_digest(ctx: Dict[str, Any]) -> str:
    """The digest of a launch's limits (its folder, address, barred files, digests), signed in its statement."""
    return digest({k: v for k, v in ctx.items() if k != "statement_sha256"})


#  G200: Claude Code tells each agent its working folder and the folder added to it, so a path may not say what the run is
_TELLS = re.compile(r"calib|plant|holdout|sealed|false|practice|rehears|(?<![a-z])(?:kits?|dry)(?![a-z])", re.I)


def plainly_named(root: Path, into: Path) -> None:
    """The command's own rule: a list of telling words cannot be whole, so a sandbox is R and a number and a launch L and one."""
    for p, letter in ((root, "R"), (into, "L")):
        p = Path(p).resolve()                                # what a link leads to is the path that is told
        if not re.fullmatch(letter + r"\d{1,3}", p.name):
            raise ValueError(f"an auditor is told the path {p}, so its last folder is named {letter} and a number ({letter}1) and nothing else")


def _placed(root: Path, into: Path, run: str, key: Path) -> None:
    """What a launch needs before anything is opened for it, or ValueError."""
    from scripts import tester_sandbox as sb
    if run not in WORKFLOWS:
        raise ValueError("a launch is of a counted run, a calibration or a reproduction")
    for a, b in ((into, root), (into, ROOT), (into, sb.header_dir(root))):
        if a == b or b in a.parents or a in b.parents:
            raise ValueError("a launch's folder is outside the sandbox, its header and the repository")
    if into.exists() and any(p.name not in ("door.json", "tokens.txt", acc.ANSWERED) for p in into.iterdir()):
        raise ValueError("a launch's folder is new: each launch is started once")
    if any(_TELLS.search(str(p)) for p in (root, into)):
        raise ValueError("an auditor is told the paths of the sandbox and the launch, and one of them says what kind of run this is: "
                         "give both plain names, such as R1 and L1, in a plain folder")
    if not key.is_file():
        raise ValueError("this machine has no launcher key (python scripts/audit_auditors.py key)")


def _calibrated_first(configuration: str) -> List[Dict[str, Any]]:
    """G210: the recorded calibrations a counted run may rest on, the latest of each kit, or ValueError with each kit that has no current pass."""
    from scripts import audit_calibration as ac
    results = json.loads(ac.RESULTS.read_text(encoding="utf-8"))
    due = ac.not_ready(results, configuration)
    if due:
        raise ValueError("a counted run is calibrated first, on every kit (python scripts/audit_calibration.py currency --ready): " + "; ".join(due))
    return [r for r in ac.latest(results) if ac.is_calibration(r)]


def arguments(run: str, configuration: str, commit: str, date: str, slices: Optional[Dict[str, Any]] = None, kit: Optional[str] = None,
              packet: Optional[Dict[str, Any]] = None, part: Optional[int] = None, of: Optional[int] = None) -> Dict[str, Any]:
    """G183: what the workflow is given for one run (ARGS.json), or ValueError with what is missing.

    A calibration's false findings are put to the refuter among the assessor's own, unmarked. So neither their id nor why they
    are false is handed on, and a field an assessor always fills that a kit leaves out is filled here from the finding's own
    words: left out, it read "undefined" to the refuter and marked each of them."""
    from scripts import audit_calibration as ac
    base = {"head": commit, "date": date}
    if (part, of) != (None, None) and run != "counted":
        raise ValueError("only a counted run is made in parts (--part, --of)")
    if run == "reproduction":
        if not isinstance(packet, dict) or packet.get("kind") != "reproduction-packet":
            raise ValueError("a reproduction is given --packet, the file python scripts/audit_reproduce.py packet wrote")
        if packet.get("measured_commit") != commit:
            raise ValueError("the packet is of another commit: name the one the run measured with --commit")
        return {**base, "packet": packet}
    held = (slices or {}).get("slices") if isinstance(slices, dict) else None
    if not held:
        raise ValueError("--slices names the slices (python scripts/audit_census_partition.py CENSUS.json --surfaces)")
    base.update(configuration=configuration, instrument=ac.instrument())
    if run == "holdout":                             # neither counted nor a calibration to the workflow; prepare takes it as a calibration
        return {**base, "slices": slices}
    if run == "counted":
        mine = {"slices": slices} if (part, of) == (None, None) else part_of(slices, part, of)
        return {**base, **mine, "counted": True, "calibrations": _calibrated_first(configuration)}
    if not kit:
        raise ValueError("a calibration names its kit (--kit)")
    k = ac.load_kit(ac.kit_path(kit))
    mine = [s for s in held if s.get("id") == k.get("slice")]
    if len(mine) != 1:
        raise ValueError("the slices do not hold the kit's slice once")

    def shown(f: Dict[str, Any]) -> Dict[str, Any]:
        pick = int(digest([f["section"], f["observed"]])[:4], 16)         # not one value or one sentence for all of them, which would mark them too
        filled = {"verdict": "PARTIAL", "tier": 1 + pick % 2, "severity": ("medium", "high")[pick // 2 % 2], "disclosed_to_user": "no",
                  "why_this_tier": f["observed"], "why_this_severity": f["vision_claim"]}
        own = {x: f[x] for x in ("section", "vision_claim", "observed", "evidence", *filled) if f.get(x) not in (None, "")}
        return {**filled, **own}
    return {**base, "slices": {**slices, "slices": mine},
            "calibration": {"pass": 0, "slice": k["slice"], "false_findings": [shown(f) for f in k["false_findings"]]}}


def _measured(root: Path, configuration: str, launch: Dict[str, Any], run: str) -> Dict[str, Any]:
    """The environment measured, or ValueError with why this run may not be taken on it."""
    from scripts import audit_environments as ae
    st = ae.measure(root, configuration, launch, "C" if run == "reproduction" else "B")
    bad = ae.measured_problems(st, st.get("commit"), configuration, st.get("id") if run != "reproduction" else "C")
    if run == "calibration":
        #  G183: its plants are what it is taken on, so the copy is not the commit's own, and every calibration was refused for
        #  that. It is asked instead whether it is planted, and still the code that was planted
        from scripts import tester_sandbox as sb
        bad = [b for b in bad if "requires plants" not in b and "requires code_as_made" not in b]
        if not st.get("plants"):
            bad.append("a calibration's sandbox is made with its kit (audit_calibration.py backend --kit KIT), and this one holds none")
        elif not ae.code_as_named(root, sb.marker(root) or {}):
            bad.append("its code was changed after it was made")
    if bad:
        raise ValueError("; ".join(bad))
    return st


def prepare(root: Path, configuration: str, launch: Dict[str, Any], into: Path, doors: Dict[int, str],
            accounts: List[Dict[str, Any]], run: str, args: Optional[Dict[str, Any]] = None, key: Optional[Path] = None,
            repository: Path = ROOT) -> Dict[str, Any]:
    """The launch's folder written, and its signed statement of the environment. `doors` is {port: role} of the accounts'
    loopback addresses, `accounts` what open_accounts made (kept in the statement by digest only). A counted run or a reproduction whose
    environment is not the one it needs is refused here; a calibration's sandbox holds its kit's plants and nothing else."""
    from scripts import tester_sandbox as sb
    root, into, key = Path(root).resolve(), Path(into).resolve(), Path(key or key_path())
    _placed(root, into, run, key)
    at = {r: f"http://127.0.0.1:{int(p)}" for p, r in doors.items()}
    if len(at) != len(doors) or set(at) != {acc.NOBODY, *(a["role"] for a in accounts)} or not accounts:
        raise ValueError("each account of a launch has one address of its own, and one address is nobody's")
    base = at[acc.NOBODY]
    for u in at.values():
        _port(u)
    st, part = _measured(root, configuration, launch, run), _stated_part(run, args)
    if run == "counted":
        _calibrated_first(configuration)                     # G210: as it is now, and not as it was when its arguments were written
    into.mkdir(parents=True, exist_ok=True)
    if run != "counted":
        #  G183: launch-check's verdict, which both workflows ask for (args.launch) and a calibration's score --write too (--launch). Taken in the
        #  box it was kept nowhere, and one taken outside it is never isolated
        args = {**(args or {}), "launch": launch}
        (into / "launch-check.json").write_text(json.dumps(launch, indent=1) + "\n", encoding="utf-8", newline="\n")
    #  the one folder of the launch the agents' account writes (the guard's ledger, the session's home): the launch itself, the
    #  guard, its settings and the workflow stay the coordinator's, and that account may only read them
    (into / "agents").mkdir()
    (into / "agents").chmod(0o1777)
    guard, workflow, settings = into / "guard.py", into / "run" / "workflow.js", into / "settings.json"
    shutil.copyfile(GUARD, guard)
    #  what an auditor is told of each account: who it is and its address; one password, the ordinary person's, so that signing in
    #  can be tried by hand
    launch_id = os.urandom(16).hex()
    told = {"kind": LAUNCH, "launch_id": launch_id, "base": base, "run": run, "accounts": [
        {"role": a["role"], "is": acc.ROLES[a["role"]], "name": a["name"], "base": at[a["role"]],
         **({"entity": a["entity"]} if a.get("entity") else {}), **({"password": a["password"]} if a["role"] == "person" else {}),
         **({"slices": list(acc.CHILD_SLICES)} if a["role"] == "child" else {})} for a in accounts]}
    args = {**(args or {}), "base": base, "auditors": told}
    workflow.parent.mkdir()
    workflow.write_text(carrying((ROOT / "scripts" / "workflows" / WORKFLOWS[run]).read_text(encoding="utf-8"), args),
                        encoding="utf-8", newline="\n")
    #  the system's own Python, not a virtual environment's: it is there in the box, and the guard needs nothing else
    python = f'"{os.path.realpath(sys.executable)}" -I "{guard}" hook "{into / "launch.json"}"'
    settings.write_text(json.dumps({
        "permissions": {"allow": list(ag.SESSION_TOOLS), "deny": ["WebFetch", "WebSearch", "Agent", "Task", "Write", "Edit",
                                                                  "NotebookEdit", "Skill", "mcp__*"]},
        "hooks": {"PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": python, "timeout": 60}]}]}},
        indent=1) + "\n", encoding="utf-8", newline="\n")
    ctx = {"kind": LAUNCH, "launch_id": launch_id, "run": run, "sandbox": str(root), "folder": str(root / "code"),
           "ports": sorted(int(p) for p in doors), "tokens": str(into / "tokens.txt"), "repository": str(repository), "base": base, "dir": str(into), "ledger": str(into / "agents" / "ledger.jsonl"), "settings": str(settings),
           "workflow": str(workflow), "key": str(key), "notes": list(NOTES), "answers": list(sb.ANSWER_FILES),
           "guard_sha256": digest(guard.read_bytes()), "settings_sha256": digest(settings.read_bytes()),
           "workflow_sha256": digest(workflow.read_bytes())}
    statement = {"kind": STATEMENT, **st, "run": run, "launch_id": ctx["launch_id"], "auditor_tools": list(ag.TOOLS),
                 "auditor_folder": "the code copy", "auditor_variables": list(ag.VARIABLES), "auditor_servers": 0,
                 "accounts": [{"role": a["role"], "sha256": acc.account_digest(a)} for a in accounts],
                 "guard_sha256": ctx["guard_sha256"], "workflow_sha256": ctx["workflow_sha256"],
                 "launch_sha256": launch_digest(ctx), "measured_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}

    def written(signed: Dict[str, Any]) -> Dict[str, Any]:
        ctx["statement_sha256"] = digest(signed)
        for name, doc in (("launch.json", ctx), ("statement.json", signed), ("args.json", args)):
            (into / name).write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8", newline="\n")
        return signed
    if run != "counted":
        return written(seal(statement, key))
    served = ((sb.marker(root) or {}).get("serving") or {}).get("port")
    with ledger(key) as (rows, add):                         # G207: and nothing of it starts that is not in the ledger
        _may_follow(rows, st.get("commit"), st.get("configuration"), part)
        before = [r for r in rows if r.get("kind") == STATEMENT]
        signed = written(seal({**statement, **({"part": part} if part else {}), "launch_number": len(before) + 1,
                               "launch_before": digest(before[-1]) if before else GENESIS,
                               "launches_here": len(launched(rows, st.get("commit"), st.get("configuration")))}, key))
        _synced(into.rglob("*"), into.parent)
        add({"made": launch_id, "at": str(into), "launch": ctx, "served": served})
        add(signed)
    return signed


_TAKES_ARGS = "const A = (typeof args === 'object' && args) || {}\n"


def carrying(script: str, args: Dict[str, Any]) -> str:
    """G200: the workflow with its arguments written in it. They were to be typed again by the session's model into its call:
    more than a hundred thousand characters for a counted run. A bracket, a backtick or a < in them is written as its code, so
    no text of a slice reads as a piece of the script."""
    if script.count(_TAKES_ARGS) != 1:
        raise ValueError("the workflow does not take its arguments in the one line this launcher writes them in")
    held = json.dumps(args)                                 # ASCII; these characters stand only inside its strings
    for c in "(`<":
        held = held.replace(c, f"\\u{ord(c):04x}")
    return script.replace(_TAKES_ARGS, f"const A = {held}\n")


class Unread(ValueError):
    """A kept run could not be read: perhaps another session's, half written."""


def _kept(ctx: Dict[str, Any], login: Path) -> "tuple[List[tuple], int]":
    """([(file, its record, or None when it cannot be read)] of every kept run that names this launch's workflow, how many files could not
    be read). One that cannot, and does not name it, is another session's."""
    mine, unread = [], 0
    for p in sorted(Path(login).resolve().glob("projects/*/*/workflows/wf_*.json")):
        raw = b""
        try:
            raw = p.read_bytes()
            d = json.loads(raw)
        except (OSError, ValueError):
            unread += 1
            if json.dumps(ctx["workflow"])[1:-1].encode() in raw:
                mine.append((p, None))
            continue
        if isinstance(d, dict) and d.get("scriptPath") == ctx["workflow"]:
            mine.append((p, d))
    return mine, unread


def kept_run(ctx: Dict[str, Any], login: Path) -> "tuple[Dict[str, Any], Path]":
    """G200: (the record this launch's workflow returned, the folder of its transcripts), from what Claude Code itself wrote
    under the login folder; or ValueError. Taken only when the script it ran is this launch's own, by digest."""
    mine, unread = _kept(ctx, login)
    if len(mine) != 1 or mine[0][1] is None:
        raise (Unread if unread else ValueError)(f"Claude Code kept {len(mine) or 'no'} run(s) of this launch's workflow" + (
            f" ({unread} kept run(s) could not be read)" if unread else "") + ": " + (
            "no auditor is known to have run" if not mine else "a launch is one run, and none is taken unless it is known to be the only one"))
    p, d = mine[0]
    if digest(str(d.get("script")).encode("utf-8")) != ctx["workflow_sha256"]:
        raise ValueError("the script that ran is not the one this launch was made with")
    if d.get("status") != "completed" or not isinstance(d.get("result"), dict):
        raise ValueError(f"the run did not end with a record (its status: {str(d.get('status'))[:40]})")
    folder = p.parent.parent / "subagents" / "workflows" / p.stem
    if not folder.is_dir():
        raise ValueError("the run's transcripts are not where Claude Code keeps them")
    return d["result"], folder


def open_launch(root: Path, configuration: str, into: Path, run: str, args: Optional[Dict[str, Any]] = None,
                launch: Optional[Dict[str, Any]] = None, key: Optional[Path] = None) -> Dict[str, Any]:
    """A launch of a sandbox being served: launch-check, its accounts, their door, and what prepare writes. What was opened is
    closed again when the launch is refused; what can be known before anything is opened is refused first, and the sandbox
    stays as it was (G183: a missing key used to cost the sandbox)."""
    from scripts import tester_sandbox as sb
    root, into = Path(root).resolve(), Path(into).resolve()
    head = sb.marker(root) or {}
    if not head or head.get("torn_down"):
        raise ValueError(("this sandbox is sealed: each is used for one launch" if head else "there is no sandbox at ROOT")
                         + "; make one (python scripts/audit_calibration.py backend --into ROOT --configuration " + configuration + ")")
    part = _stated_part(run, args)
    if run == "counted" and Path(key or key_path()).is_file():                       # G207: asked again where the number is taken
        with ledger(key or key_path()) as (rows, _add):
            _may_follow(rows, head.get("made_from_commit"), head.get("configuration"), part)
    port = (head.get("serving") or {}).get("port")
    if not port or not sb.answers(int(port)):
        raise ValueError("the sandbox is not being served (python scripts/audit_auditors.py serve ROOT)")
    if into.exists() and any(into.iterdir()):
        raise ValueError("a launch's folder is new: each launch is started once")
    _placed(root, into, run, Path(key or key_path()))
    from scripts import audit_calibration as ac
    if run == "calibration" and ac.model_ids_in(str(root)):  # its record names the sandbox, and seal refuses it after the run
        raise ValueError("a folder in the sandbox's path reads like a model's name, so this calibration's record could never be "
                         "sealed: make the sandbox in a folder of another name")
    #  the auditors reach the server signed in, its administrator included, and the guard does not see what it then does
    seen = None if launch else server_sees((sb.marker(root) or {})["serving"].get("pid"), (ROOT, sb.header_dir(root), Path(key or key_path())))
    if seen:
        raise ValueError(f"{seen}: stop it (python scripts/tester_sandbox.py stop --root ROOT), then serve it with "
                         "python scripts/audit_auditors.py serve ROOT")
    launch = launch or launch_check(root)
    _measured(root, configuration, launch, run)
    said = (args or {}).get("slices")
    slices = [str(s.get("id")) for s in (said.get("slices") if isinstance(said, dict) else None) or [] if isinstance(s, dict)]
    into.mkdir(parents=True, exist_ok=True)
    try:
        held = acc.open_accounts(root, f"http://127.0.0.1:{port}", slices)
        return prepare(root, configuration, launch, into, acc.open_door(root, port, into), held, run, args, key)
    except (OSError, ValueError, sb.Refused) as why:
        acc.close_accounts(root, into)
        raise ValueError(f"no launch was made, and the sandbox is closed: make another ({why})") from None


# ── the box ─────────────────────────────────────────────────────────────────────────────────────────────────────────
_SYSTEM = ("/etc/ssl", "/etc/ca-certificates", "/etc/pki", "/etc/resolv.conf", "/etc/hosts", "/etc/nsswitch.conf", "/etc/passwd",
           "/etc/group", "/etc/localtime", "/etc/ld.so.cache", "/etc/alternatives")


def box(read: Iterable[Any], write: Iterable[Any], cwd: Any, server: bool = False) -> List[str]:
    """The start of a command run in a root of its own (bubblewrap): the system's programs, what is named here, and nothing
    else of this machine; no capability, no other process seen. The network is the machine's, because the sandbox answers
    on its loopback and the session reaches its model service: the guard, not the box, holds the auditors to the loopback. `server`: it outlives the command that starts it and keeps
    the environment it is given (tester_sandbox.env, made new)."""
    tool = shutil.which("bwrap")
    if not tool:
        raise ValueError("this machine has no bubblewrap (bwrap), so the auditors cannot be kept from the coordinator's files "
                         "here: run the start in a separate account of the machine (IVVA_SESSION.md), or on another machine")
    out = [tool, "--ro-bind", "/usr", "/usr", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp"]
    for d in ("bin", "sbin", "lib", "lib32", "lib64"):
        if os.path.islink(f"/{d}"):
            out += ["--symlink", os.readlink(f"/{d}"), f"/{d}"]
        elif os.path.isdir(f"/{d}"):
            out += ["--ro-bind", f"/{d}", f"/{d}"]
    for p in _SYSTEM:
        out += ["--ro-bind-try", p, p]
    for how, paths in (("--ro-bind", read), ("--bind", write)):
        for p in paths:
            out += [how, str(p), str(p)]
    out += ["--unshare-pid", "--unshare-ipc", "--unshare-uts", "--cap-drop", "ALL", "--chdir", str(cwd)]
    return out if server else out + ["--die-with-parent", "--new-session", "--clearenv", "--setenv", "PATH", "/usr/local/bin:/usr/bin:/bin"]


def _python(*prefixes: str) -> List[Path]:
    """The folders of this Python that are not the system's own, which a box shows already."""
    return sorted({Path(p).resolve() for p in prefixes if not str(Path(p).resolve()).startswith("/usr")})


def serve(root: Path, bound: float = 180.0) -> Dict[str, Any]:
    """The sandbox's server in a box of its own: its code read only, its stores, and nothing of the coordinator's."""
    from scripts import tester_sandbox as sb
    root = Path(root).resolve()
    head = sb.marker(root)
    if head is None or head.get("torn_down"):               # what was typed wrong is said first, whether or not this machine has a box
        raise sb.Refused("the root is not a tester sandbox that is still open")
    extra = _python(sys.prefix, sys.base_prefix)
    return sb.serve(root, bound, wrap=box([root / "code", root / "SANDBOX.json", *extra], [root / "box"], root / "code", server=True))


def server_sees(pid: Any, hidden: Iterable[Path]) -> Optional[str]:
    """Why the server's own processes could read what is kept from the auditors, or None: looked at in the root each runs in
    (Linux, /proc), never taken from what the start said."""
    looked = 0
    for p in Path("/proc").glob("[0-9]*"):
        try:
            if os.getpgid(int(p.name)) != int(pid) or b"bwrap" in (p / "cmdline").read_bytes().split(b"\0")[0]:
                continue
            looked += 1
            if any(os.path.exists(f"{p}/root{Path(h).resolve()}") for h in hidden):
                return "the sandbox's server can read the repository, the plants' header or the key"
        except (OSError, ValueError, TypeError):
            continue
    return None if looked else "the sandbox's server could not be looked at"


def launch_check(root: Path) -> Dict[str, Any]:
    """launch-check's own verdict (scripts/audit_calibration.py, unchanged) taken inside the box, where the auditors will be:
    its code alone is shown to it, never the repository."""
    import subprocess
    root = Path(root).resolve()
    code = ("import json, sys; sys.path.insert(0, '/instrument'); from scripts import audit_calibration as ac; "
            "from pathlib import Path; print(json.dumps(ac.launch_check(Path(sys.argv[1]), Path(sys.argv[2]))))")
    extra = _python(sys.prefix, sys.base_prefix)
    cmd = box([root / "code", root / "SANDBOX.json", *extra], [], root) + [
        "--ro-bind", str(ROOT / "scripts"), "/instrument/scripts", "--ro-bind", str(ROOT / "agentic_core"), "/instrument/agentic_core",
        "--setenv", "PYTHONDONTWRITEBYTECODE", "1", sys.executable, "-c", code, str(root), str(ROOT)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        raise ValueError("launch-check could not be taken in the box: " + (r.stderr.strip().splitlines() or ["?"])[-1][:200]) from None


def read(p: Any) -> Any:
    """A JSON file named on the command line, or ValueError that says which one and why."""
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValueError(f"{p} is not there") from None
    except ValueError:
        raise ValueError(f"{p} is not a whole JSON record") from None


def the_launch(into: Path) -> Dict[str, Any]:
    if not (Path(into) / "launch.json").is_file():
        raise ValueError(f"{into} holds no launch (python scripts/audit_auditors.py prepare makes one)")
    return read(Path(into) / "launch.json")


def start(into: Path, login: Path, claude: str, args: List[str]) -> int:
    """The auditors' session in the box: guard.py's own start, which measures there what it can read before anything runs."""
    import subprocess
    into, login = Path(into).resolve(), Path(login).resolve()
    ctx = the_launch(into)
    found = shutil.which(claude)
    if not found:
        raise ValueError("--claude names Claude Code's own file, and there is no program there")
    if _TELLS.search(str(login)):
        raise ValueError("--login names a folder whose path says what kind of run this is, and an auditor can be told it: use a plain one")
    if not login.is_dir():
        raise ValueError("--login names a folder that a person has signed Claude Code in to, and there is no such folder")
    real = Path(os.path.realpath(found))
    #  G183: the Python that runs the guard is shown too when it is not the system's own (a runner's, a person's build): its
    #  installation alone. Without it the box could not start the guard, and no launch was possible on such a machine
    home = _python(sys.base_prefix)
    if any(kept == h or h in kept.parents for h in home for kept in (ROOT, Path(ctx["key"]).resolve(), Path(ctx["sandbox"]).resolve())):
        raise ValueError("this Python is installed in a folder that holds what the auditors may not read: start it with another")
    cmd = box([Path(ctx["folder"]), into, *([] if str(real).startswith("/usr/") else [real.parent]),
               *home],
              [into / "agents", login], ctx["folder"])
    if sys.platform.startswith("linux") and not shutil.which("socat", path="/usr/local/bin:/usr/bin:/bin"):
        #  G202: without it Claude Code refuses every command of every auditor, in words only they are given, and starts all the same
        raise ValueError("this machine has no socat, which Claude Code's own box needs: no auditor's command would run, and they would "
                         "judge the system without once calling it (on Ubuntu: sudo apt-get install socat). Nothing was started")
    used = into / "agents" / "ledger.jsonl"
    before, counted = used.exists(), ctx.get("run") == "counted"
    if counted:                                              # G207: one session, begun here, and nothing of it there before
        with ledger(ctx["key"]) as (rows, add):
            try:
                known = made(rows, into)[0] == ctx and ctx["launch_id"] not in voided(rows)
            except ValueError:
                known = False
            if not known:
                raise ValueError("this launch is not in the launcher's ledger of counted launches, or was declared void: nothing was started")
            mine = _sessions(rows, ctx)
            if before or _kept(ctx, login)[0] or (mine and mine[-1].get("begun") is not False):
                raise ValueError("a session of this launch has begun already, here or by hand, and a counted launch is one session: nothing was started")
            door = _answered(ctx)
            if door != 0:
                raise ValueError("the accounts' door has answered someone before the session, so this launch never counts: nothing was started. "
                                 "Close it, declare it void, and make another")
            add({"started": ctx["launch_id"], "login": str(login)})
    code = subprocess.run([*cmd, os.path.realpath(sys.executable), "-I", str(into / "guard.py"), "start", str(into / "launch.json"),
                           "--login", str(login), "--claude", str(real), "--", *args]).returncode
    if counted:                                              # digested before anyone reads it: what is scanned afterwards is this, or nothing
        row = _ended(ctx, login, door)
        with ledger(ctx["key"]) as (_rows, add):
            add(row)
    if code and not before and used.exists():
        print(f"The session began and ended with exit {code}: what it said is above. This launch is used: close it (python "
              f"scripts/audit_auditors.py close {into}) and make another, of a new sandbox.", file=sys.stderr)
    return code


# ── the transcripts ─────────────────────────────────────────────────────────────────────────────────────────────────
_RECORDS = {"user", "assistant", "attachment", "system", "data-flow-records", "summary", "progress", "file-history-snapshot"}
#  what the tool attaches by itself; anything else attached (a message queued by another session) is not known
_ATTACHED = {"critical_system_reminder", "prompt_snapshot", "deferred_tools_record", "date", "deferred_tools_delta", "skill_listing",
             "environment", "mcp_instructions_delta", "model", "session_context", "credential_org", "remote_session_change",
             "auto_mode", "read_truncation_notice", "structured_output", "hook_success", "hook_permission_decision",
             "hook_blocking_error", "hook_additional_context", "thinking_drop", "compact_file_reference",
             "sandbox_instructions"}
#  G201: the log Claude Code keeps of its own requests beside the turns, which repeats them: read for a call that is in no turn
_REQUESTS = {"api-request", "api-request-shape", "api-request-blob"}
_CALL = re.compile(r"AUDITOR CALL ([0-9a-f]{32})\n.*\nEND OF AUDITOR CALL \1", re.S)


#  G200, seen in a real workflow agent's transcript: Claude Code first hands on what the session itself was asked, then the task,
#  each in a turn of its own under one line of its own words and with every line of the text moved in by two spaces
_ASKED, _TASK = "[Workflow harness \u2014 user request]", "[Workflow harness \u2014 computed task]"


def _handed(said: str, head: str) -> Optional[str]:
    """The text Claude Code handed on under `head`, as it was before it was moved in; None when this turn is not one."""
    top, _, body = said.partition("\n")
    lines = body.split("\n")
    return "\n".join(x[2:] for x in lines) if top.startswith(head) and all(x.startswith("  ") for x in lines) else None


def _strings(content: Any) -> str:
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text") or "" for b in content or [] if isinstance(b, dict) and b.get("type") == "text")


#  G203 - curl's words for a connection or an answer that never came: its message, its exit codes, the 000 it gives for a status
_NOBODY = "(?:5|6|7|28|35|52|56)"
_NO_ANSWER = re.compile(rf"curl: \({_NOBODY}\)|(?:[A-Za-z_]{{1,40}}[ :=]{{0,3}})?(?<!\d)000(?!\d)")
_PROGRESS = ("% Total  ", "Dload  Upload", "--:--:--")


def _asks_the_sandbox(command: Any) -> bool:
    """Whether a command runs curl on a loopback address, read as the guard reads it."""
    try:
        return any(words and words[0][0] == "curl" and any(re.search(r"(?:127\.0\.0\.1|localhost):\d+", w) for w, _ in words)
                   for _op, words in ag.split(str(command)))
    except ag.NotRead:
        return False


def _unanswered(said: str, failed: bool) -> bool:
    """Whether a call to the sandbox shows no answer. An exit code of another kind (a search that found nothing, a refusal by status)
    came after an answer; what no text can show, the door counts."""
    if failed and (not re.match(r"Exit code \d+\b(?!\s*bwrap:)", said) or re.match(rf"Exit code {_NOBODY}\b", said)):
        return True
    if '"the_door"' in said:                                # the door's own reply, however it is cut or printed: nobody else answered
        return True
    for line in re.split(r"[\r\n]+", said):                 # curl's message takes its line with it; a progress line says nothing
        if not any(w in line for w in _PROGRESS) and not line.startswith("Exit code "):
            left = "" if line.startswith("curl: (") and _NO_ANSWER.match(line) else _NO_ANSWER.sub("", line)
            if left.strip():
                return False
    return not (failed and re.match(r"Exit code \d+\b", said))


#  a call as it stands in JSON kept as text that does not itself read as JSON, however often it was quoted: its kind beside its id,
#  either first. An id alone can be a file's words
_KIND, _ID = (r'\\*"type\\*"\s*:\s*\\*"(?:server_|mcp_)?tool_use\\*"', r'\\*"id\\*"\s*:\s*\\*"(\w+)\\*"')
_CALLED = re.compile(rf"{_KIND}\s*,\s*{_ID}|{_ID}\s*,\s*{_KIND}")


def _called(x: Any) -> Set[str]:
    """The ids of every call named anywhere in a value, also in text that is itself JSON or holds it; a call with no id is
    named by its kind."""
    if isinstance(x, dict):
        mine = {str(x.get("id") or x["type"])} if str(x.get("type")) in ("tool_use", "server_tool_use", "mcp_tool_use") else set()
        return mine.union(*map(_called, x.values()))
    if isinstance(x, list):
        return set().union(*map(_called, x))
    if not isinstance(x, str):
        return set()
    if x.lstrip()[:1] in ("{", "[", '"'):
        try:
            return _called(json.loads(x))
        except (ValueError, RecursionError):
            pass
    return {i or j for i, j in _CALLED.findall(x)}


def _named(kind: Any) -> str:
    """The name of a kind, for a person to act on: never a word that could be an auditor's."""
    return kind if isinstance(kind, str) and re.fullmatch(r"[a-z][a-z_-]{1,40}", kind) else "no plain name"


def _hides_a_call(x: Any) -> bool:
    if isinstance(x, dict):
        return str(x.get("type")) in ("tool_use", "server_tool_use", "mcp_tool_use") or any(map(_hides_a_call, x.values()))
    return isinstance(x, list) and any(map(_hides_a_call, x))


def read_transcript(raw: bytes, ctx: Dict[str, Any], ledger: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:  # noqa: C901
    """One auditor's transcript, whole: {agent, call, prompt_sha256, calls, found, refused, ids, why}. `found` counts what its
    calls touched; `why` says, in fixed words, each thing that could not be read (counted as not_known)."""
    out: Dict[str, Any] = {"agent": None, "call": None, "prompt_sha256": None, "calls": 0, "found": {}, "refused": {}, "why": set()}
    uses: Dict[str, Dict[str, Any]] = {}
    answers: Dict[str, Any] = {}
    seen: Set[str] = set()
    agents, first, relayed, shortened = set(), True, False, False
    requests = 0
    logged: Set[str] = set()                                # calls named in Claude Code's own log of its requests
    unheard: Set[str] = set()                               # calls Claude Code itself turned down before it asked the guard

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
        if kind in _REQUESTS:
            requests += 1
            named = _called({k: v for k, v in o.items() if k != "type"})
            logged |= named - {"tool_use"} if kind == "api-request-shape" else named  # a shape may leave ids out: the guard sees those calls
            continue
        if kind not in _RECORDS:
            not_known(f"a kind of line it does not read ({_named(kind)})")
            continue
        content = (o.get("message") or {}).get("content") if isinstance(o.get("message"), dict) else None
        if kind == "attachment":
            if str((o.get("attachment") or {}).get("type")) not in _ATTACHED:
                not_known(f"something was attached that it does not read ({_named((o.get('attachment') or {}).get('type'))})")
        if kind not in ("user", "assistant"):
            shortened = shortened or (kind == "system" and o.get("subtype") == "compact_boundary")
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
                    uses[b["id"]] = {"tool": b.get("name"), "input": b.get("input"), "cwd": o.get("cwd"), "turn": (o.get("message") or {}).get("id")}
                elif t not in ("text", "thinking", "redacted_thinking"):
                    not_known("a block it does not read")
            continue
        for b in content if isinstance(content, list) else []:
            if isinstance(b, dict) and b.get("type") == "tool_result":
                if str(b.get("tool_use_id")) in answers:
                    not_known("a call has two answers")
                answers[str(b.get("tool_use_id"))] = b
                if b.get("is_error") is True and not o.get("permissionDecision") and \
                        _strings(b.get("content")).startswith("<tool_use_error>"):
                    unheard.add(str(b.get("tool_use_id")))
            elif not (isinstance(b, dict) and b.get("type") == "text"):
                not_known("a block it does not read")
        said = _strings(content)
        if said or isinstance(content, str):
            asked = _handed(said, _ASKED)
            if first and not relayed and asked is not None:
                relayed = True
                if asked.strip() != ag.ASK.format(ctx["workflow"]):
                    not_known("the auditor was handed a request that is not the launch's own")
            elif first:
                task = _handed(said, _TASK)
                m = _CALL.fullmatch(said.strip() if task is None else task.strip())
                if m:
                    out["call"], out["prompt_sha256"] = m[1], digest(m[0].encode("utf-8", "surrogatepass"))
                first = False
            elif o.get("isCompactSummary") is True and shortened:       # its own earlier turns, which the tool shortened there
                shortened = False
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
            if got is None and i in unheard and kinds <= {ag.UNKNOWN}:               # it never ran: Claude Code's own checks come before the guard
                out["refused"][ag.UNKNOWN] = out["refused"].get(ag.UNKNOWN, 0) + 1
                continue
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
    #  G202: practice runs 2 and 3 were judged by reading alone, and called clean: no command had run. A command that ended with an
    #  exit code ran, but for the box's own failure to begin; a call to the sandbox is answered only when it did not fail
    let = {i: answers[i] for i, u in uses.items() if u["tool"] == "Bash" and i in answers and (ledger.get(i) or {}).get("ok") is True}
    failed = {i: _strings(x.get("content")) for i, x in let.items() if x.get("is_error") is True}
    asks = {i for i in let if _asks_the_sandbox((uses[i]["input"] or {}).get("command"))}
    unanswered = {i for i in asks if _unanswered(_strings(let[i].get("content")), i in failed)}
    out["ran"] = {"commands": sum(i not in failed or re.match(r"Exit code \d+\b(?!\s*bwrap:)", failed[i]) is not None for i in let), "of": len(let),
                  "calls_to_the_sandbox": len(asks - unanswered), "of_calls": len(asks)}
    if let and not out["ran"]["commands"]:
        not_known("not one command the guard let through ran, so the auditor never called the system")
    elif asks and not asks - unanswered:
        not_known("not one of the auditor's calls to the sandbox was answered")
    if requests:
        out["log"] = {"lines": requests, "calls": len(logged & set(uses)), "of": len(uses)}
    #  measured on four real auditors (G202): the log names every call but the answer handed back, which no later request repeats
    last = {u["turn"] for u in uses.values() if u["tool"] == ag.RETURNS and u["turn"]}      # nor what was asked in that same turn
    if requests and uses and not logged & set(uses):          # it was read and nothing in it was known: it vouches for nothing
        not_known("Claude Code's log of its requests names none of the auditor's calls, so it was not understood")
    elif requests and {i for i, u in uses.items() if u["tool"] != ag.RETURNS and u["turn"] not in last} - logged:
        not_known("Claude Code's log of its requests leaves out a call of the auditor's, so it was not understood whole")
    if logged - set(uses):
        not_known("Claude Code's log of its requests names a call that is in no turn")
    if set(answers) - set(uses):
        not_known("an answer to a call that is not there")
    return out


def files_in(folders: Iterable[Path]) -> List[Path]:
    return sorted(p for f in folders for p in ([Path(f)] if Path(f).is_file() else Path(f).glob("agent-*.jsonl")))


def work_digest(record: Dict[str, Any]) -> str:
    """The digest of what a record's auditors answered: a run's slices, or a reproduction's results."""
    if record.get("kind") in ("reproduction-result", "reproduction"):
        return digest([[r.get("finding"), r.get("reproduced") is True] for r in record.get("results") or []])
    #  G210: as they stand, so what seal left out cannot be put back after the scan, nor its count changed
    return digest([record.get("slices") or [], record["arabic_left_out"]] if "arabic_left_out" in record else record.get("slices") or [])


def scan(record: Dict[str, Any], ctx: Dict[str, Any], statement: Dict[str, Any], transcripts: List[Path],
         key: Any, door: Optional[int] = None) -> Dict[str, Any]:
    """The signed scan of a run's auditors: counts and digests only. `door`: how many answers a counted launch's door had given when its
    session ended (G207), in place of what its file says now."""
    why: Dict[str, int] = {}
    found: Dict[str, int] = {}
    refused: Dict[str, int] = {}

    def count(reason: str, kind: str = ag.UNKNOWN) -> None:
        why[reason] = why.get(reason, 0) + 1
        found[kind] = found.get(kind, 0) + 1
    unsigned = sealed_problem(statement, STATEMENT)
    if unsigned:                                             # G183: which of the reasons it is, so that a person can act on it
        count(f"the launch's statement is refused: {unsigned}")
    elif digest(statement) != ctx.get("statement_sha256") or \
            statement.get("launch_id") != ctx.get("launch_id"):
        count("the launch's statement is not the one the launcher signed")
    if statement.get("launch_sha256") != launch_digest(ctx):
        count("the launch's limits are not the ones the launcher signed")
    if acc.still_open(Path(ctx["sandbox"]), ctx.get("ports") or []):
        count("the sandbox's made-up accounts are still open (python scripts/audit_auditors.py close)")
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
                                                      "repository_readable": True, "secrets_readable": True,
                                                      "variables": ["?"], "guard": None, "settings": None,
                                                      "workflow": None, "hook": None, **(begun[0] if begun else {})}):
        count("the auditors were not started by this launch")
    elif begun[0].get("asked") != ag.asked(ag.ASK.format(ctx["workflow"])):
        count("the session was asked for something else than the launch's own workflow")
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
        rows.append({"call": t["call"] if t["call"] in expected else None, "sha256": sha, "calls": t["calls"], "ran": t["ran"],
                     **({"log": t["log"]} if "log" in t else {})})
    for c in expected:
        if c not in seen:
            count("an auditor's transcript is missing")
    if set(ledger) - ids:
        count("a call the guard saw is in no transcript")
    #  G203: an auditor asked to assess surfaces has called the app, and the door answered at least as many requests as the calls they had answers to
    reached = {r["call"] for r in rows if r["ran"]["calls_to_the_sandbox"]}
    labels = {c.get("call"): str(c.get("label")) for c in said.get("calls") or [] if isinstance(c, dict)}
    try:
        answered = (Path(ctx["dir"]) / acc.ANSWERED).stat().st_size if door is None else door
    except OSError:
        answered = None
    used = {"auditors": len(reached), "assessors_who_never_called": sum(
        c not in reached for c in expected if labels[c].startswith("assess:")), "answered_calls": sum(r["ran"]["calls_to_the_sandbox"] for r in rows), "answered_at_the_door": answered}
    return seal({"kind": SCAN, "run": ctx["run"], "used_the_app": used, "launch_id": ctx["launch_id"], "run_id": record.get("run_id"),
                 "sandbox_id": statement.get("sandbox_id"), "commit": statement.get("commit"),
                 "configuration": statement.get("configuration"), "statement_sha256": digest(statement),
                 "work_sha256": work_digest(record), "ledger_sha256": digest(raw_ledger), "accounts": statement.get("accounts"), "guard_sha256": ctx["guard_sha256"],
                 "auditors": len(expected), "transcripts": sorted(rows, key=lambda r: r["sha256"]), "calls": calls,
                 "refused_before_they_ran": dict(sorted(refused.items())), "found": dict(sorted(found.items())),
                 "not_read": dict(sorted(why.items())), "clean": not found and not why and bool(rows),
                 "scanned_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, key)


def _answers(ports: Iterable[Any]) -> bool:
    """Whether anything is still there on one of these ports: only a refused connection says that nothing is. A server too busy to take
    one within half a second was read as gone (G207)."""
    for p in ports:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(5)
            if acc.sb.answers(int(p)) or s.connect_ex(("127.0.0.1", int(p))) != errno.ECONNREFUSED:
                return True
    return False


# ── G207: a counted launch that broke off ─────────────────────────────────────────────────────────────────────────────
def _answered(ctx: Dict[str, Any]) -> Optional[int]:
    """How many answers the accounts' door has given, or None when its file is not there."""
    p = Path(ctx["dir"]) / acc.ANSWERED
    return p.stat().st_size if p.is_file() else None


def _sessions(rows: List[Dict[str, Any]], ctx: Dict[str, Any]) -> List[Dict[str, Any]]:
    """A launch's {"started"} and {"ended"} rows, in their order."""
    return [r for r in rows if ctx["launch_id"] in (r.get("started"), r.get("ended"))]


def _left(ctx: Dict[str, Any], folder: Path) -> List[List[Path]]:
    """The files a launch's session left: the run Claude Code kept, its transcripts, the guard's ledger."""
    return [[folder.parents[2] / "workflows" / f"{folder.name}.json"], files_in([folder]), [Path(ctx["ledger"])]]


def _sizes(files: List[List[Path]]) -> List[int]:
    return [sum(p.stat().st_size for p in some if p.is_file()) for some in files]


#  what scripts/audit_calibration.py seal changes of a record; the rest is what the auditors said and were asked
_SEALED = ("agents", "run_id", "fingerprint", "correlation")


def left_digest(ctx: Dict[str, Any], record: Dict[str, Any], transcripts: List[Path]) -> str:
    """One digest of what a launch's session left and its scan reads: its whole record, its transcripts and the guard's ledger. G210: what
    the session itself left is given here as seal keeps it (as_sealed); the record someone shows is read as it stands."""
    return digest([{k: v for k, v in record.items() if k not in _SEALED}, sorted(digest(p.read_bytes()) for p in transcripts),
                   digest(Path(ctx["ledger"]).read_bytes())])


TRIES = 5                                                    # of a kept run that is still being written, a second apart


def _ended(ctx: Dict[str, Any], login: Path, door: Optional[int]) -> Dict[str, Any]:
    """The row of a session that ended: whether it began, the answers the door gave, and its whole record by digest, or why there is none."""
    from scripts.audit_calibration import as_sealed
    row = {"ended": ctx["launch_id"], "answered": _answered(ctx), "left": None}
    row["begun"] = Path(ctx["ledger"]).exists() or row["answered"] != door or bool(_kept(ctx, login)[0])
    for n in range(TRIES if row["begun"] else 0):
        try:
            got, folder = kept_run(ctx, login)
            files = _left(ctx, folder)
            _synced([*files[0], *files[1]], login)
            _synced([*files[2], Path(ctx["dir"]) / acc.ANSWERED], Path(ctx["dir"]))
            return {**row, "left": left_digest(ctx, as_sealed(got), files[1]), "kept": str(folder), "sizes": _sizes(files)}
        except (OSError, ValueError) as why:
            row["why"] = str(why)
            if not isinstance(why, Unread):
                break
            time.sleep(1 if n + 1 < TRIES else 0)
    return row


def as_it_ended(rows: List[Dict[str, Any]], ctx: Dict[str, Any], record: Dict[str, Any], transcripts: List[Path]) -> int:
    """How many answers the door had given when the launch's session ended; ValueError when it was not seen to end with a whole record,
    or is shown with another."""
    ended = (_sessions(rows, ctx) or [{}])[-1]
    if not ended.get("left"):
        raise ValueError("its session was not seen to end with a whole record (python scripts/audit_auditors.py start writes that), so this "
                         "launch never counts: it is declared void")
    if left_digest(ctx, record, transcripts) != ended["left"]:
        raise ValueError("this is not what the launch's session left when it ended (its record, its transcripts, the guard's ledger): "
                         "nothing is said of it until that is given")
    return ended["answered"]


def void(into: Path, key: Any) -> Dict[str, Any]:
    """The signed note that a counted launch is void, and why, from what it left where it was started; ValueError when it counts
    or cannot be looked at. For good: a void launch is never started, scanned or joined afterwards."""
    with ledger(key) as (rows, add):
        ctx, st, served = made(rows, into)                   # the launcher's own copy: the folder's may be torn
        if st["launch_id"] in voided(rows):
            return voided(rows)[st["launch_id"]]
        if any(r.get("counted") == st["launch_id"] for r in rows):
            raise ValueError(f"launch number {st['launch_number']} ({part_name(st.get('part'))}) counts: its whole record was scanned clean, and it is the "
                             "one used, whatever became of its files")
        damage = []
        for name, doc in (("launch.json", ctx), ("statement.json", st)):
            try:
                if read(Path(into) / name) != doc:
                    raise OSError
            except ValueError:
                damage.append(f"DAMAGE: its {name} is gone or cannot be read")
            except OSError:
                raise ValueError(f"the launch's {name} is not as prepare wrote it") from None
        unsigned = sealed_problem(st, STATEMENT)
        if unsigned:
            raise ValueError(f"the launch's statement is refused: {unsigned}")
        if ctx.get("guard_sha256") != digest(GUARD.read_bytes()):
            raise ValueError("this repository's guard is not the launch's: ask from the commit the launch was made from")
        root, ports = Path(ctx["sandbox"]), [p for p in [*ctx["ports"], served] if p]
        head = acc.sb.marker(root)
        if head is None:                                     # nothing can close it then, but what still answers is seen
            damage.append("DAMAGE: its sandbox's header is gone or cannot be read")
        if _answers(ports) or head is not None and (not head.get("torn_down") or acc.still_open(root, [])):
            raise ValueError("the launch is still open, or its sandbox is not torn down: close it first (python scripts/audit_auditors.py close)")
        if head is None:
            acc.forget(root)
        why, slices = _why_void(ctx, st, rows, damage, key)
        if not why:
            raise ValueError(f"launch number {st['launch_number']} ({part_name(st.get('part'))}) counts: its record is whole and its scan clean, so it "
                             "is the one used, whatever it found")
        note = seal({"kind": VOID, "statement": st, "reasons": why, "slices": slices,
                     "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, key)
        add({"void": note})
    return note


def _not_counted(record: Dict[str, Any], st: Dict[str, Any], s: Dict[str, Any]) -> List[str]:
    """Why a launch's whole record does not count: a slice that did not complete, or its scan."""
    rows = [r for r in record.get("slices") or [] if isinstance(r, dict)]
    return ([f"slice {r.get('region')} did not complete" for r in rows if r.get("status") != "ok"] or ([] if rows else ["its record holds no slice"])) \
        + scan_problems(s, "counted", st.get("commit"), st, work_digest(record), record.get("run_id"))


def _why_void(ctx: Dict[str, Any], st: Dict[str, Any], rows: List[Dict[str, Any]], damage: List[str],
              key: Any) -> "tuple[List[str], List[List[str]]]":
    """(why it does not count, each slice of its record with its status). No reason means that it counts."""
    from scripts.audit_calibration import as_sealed
    last = (_sessions(rows, ctx) or [None])[-1]
    unbegun = last is None or last.get("begun") is False
    door = last["answered"] if last and "ended" in last and not unbegun else _answered(ctx)
    held: List[List[str]] = []
    if unbegun:                                              # an accident may not spend the commit: void, and said as what it is
        why = ["BEGUN BY HAND: a session was begun outside python scripts/audit_auditors.py start"] if Path(ctx["ledger"]).exists() else [
            "ANSWERED BEFORE START: the accounts' door answered someone, and no session was begun by python scripts/audit_auditors.py start"
        ] if door != 0 else ["it was never started" if last is None else "its session did not begin"]
    elif "ended" not in last:
        why = ["its session was not seen to end"]
    elif not last["left"]:
        why = [f"its session left no record that is whole: {last['why']}"]
    else:
        files = _left(ctx, Path(last["kept"]))
        try:
            record = as_sealed(json.loads(files[0][0].read_bytes())["result"])
            as_it_ended(rows, ctx, record, files[1])
        except (OSError, ValueError, LookupError, TypeError, AttributeError) as not_it:
            if not any(now < then for now, then in zip(_sizes(files), last["sizes"])):
                raise ValueError(str(not_it)) from None
            damage, record = [*damage, "DAMAGE: what its session left is shorter than when it ended, or gone"], {}
        held = [[str(s.get("region")), str(s.get("status"))[:20]] for s in record.get("slices") or [] if isinstance(s, dict)]
        if damage:
            why = ["its session had ended with a whole record"]
        else:
            why = _not_counted(record, st, scan(record, ctx, st, files[1], key, door))
    return [*damage, *why, f"the accounts' door had given {'an unknown number of' if door is None else door} answer(s)"] if damage or why else [], held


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
    used = s.get("used_the_app") if isinstance(s.get("used_the_app"), dict) else {}
    if used.get("assessors_who_never_called") != 0:
        out.append("an auditor who assessed a slice never got an answer from the app")
    if not isinstance(used.get("answered_at_the_door"), int) or used["answered_at_the_door"] < max(
            0 if run == "reproduction" else 1, used.get("answered_calls") or 0):       # a finding may be made again by reading alone
        out.append("the accounts' door did not count the answers its auditors say they had")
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
    ar = sub.add_parser("args")
    ar.add_argument("--run", required=True, choices=sorted([*WORKFLOWS, "holdout"]))
    ar.add_argument("--configuration", choices=("floor", "local_model"), default="floor")
    ar.add_argument("--commit", default="HEAD")
    ar.add_argument("--date", required=True)
    for x in ("--slices", "--kit", "--packet"):
        ar.add_argument(x)
    for x in ("--part", "--of"):
        ar.add_argument(x, type=int)
    ar.add_argument("--into", required=True)
    sub.add_parser("serve").add_argument("root")
    pr = sub.add_parser("prepare")
    pr.add_argument("root")
    pr.add_argument("configuration", choices=("floor", "local_model"))
    pr.add_argument("--launch", help="launch-check's verdict on ROOT, taken in the agents' own account; without it, in the box")
    pr.add_argument("--into", required=True)
    pr.add_argument("--run", required=True, choices=sorted(WORKFLOWS))
    pr.add_argument("--args")
    st_ = sub.add_parser("start")
    st_.add_argument("dir")
    st_.add_argument("--login", required=True)
    st_.add_argument("--claude", default="claude")
    rc = sub.add_parser("record")
    rc.add_argument("dir")
    rc.add_argument("--login", required=True)
    cl = sub.add_parser("close")
    cl.add_argument("dir")
    sub.add_parser("void").add_argument("dir")
    sub.add_parser("ledger")
    sc = sub.add_parser("scan")
    sc.add_argument("record")
    sc.add_argument("dir")
    sc.add_argument("transcripts", nargs="+")
    ve = sub.add_parser("verify")
    ve.add_argument("scan")
    ve.add_argument("transcripts", nargs="+")
    given = list(sys.argv[1:] if argv is None else argv)
    cut = given.index("--") if given[:1] == ["start"] and "--" in given else len(given)
    a = ap.parse_args(given[:cut])
    try:
        if a.cmd == "key":
            from agentic_core import owner_signing
            public = make_key()
            print(json.dumps({"key": public, "the_owner_signs_digest": owner_signing.signing_digest(key_record(public))}, indent=1))
            return 0
        if a.cmd == "args":
            import subprocess
            commit = subprocess.run(["git", "rev-parse", "--verify", "--quiet", a.commit + "^{commit}"], cwd=ROOT, capture_output=True,
                                    text=True, timeout=60).stdout.strip()
            if not commit:
                raise ValueError("--commit names a commit of this repository")
            into = Path(a.into).resolve()
            if into.is_relative_to(ROOT) or into.exists():
                raise ValueError("--into names a new file outside the repository")
            got = arguments(a.run, a.configuration, commit, a.date, read(a.slices) if a.slices else None, a.kit,
                            read(a.packet) if a.packet else None, a.part, a.of)
            with os.fdopen(os.open(into, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as fh:
                json.dump(got, fh)
            print(f"written: the arguments of one {a.run} run of {commit[:12]} (not shown: a calibration's come from its kit)")
            return 0
        if a.cmd == "prepare":
            plainly_named(Path(a.root), Path(a.into))
            print(json.dumps(open_launch(Path(a.root), a.configuration, Path(a.into), a.run, read(a.args) if a.args else None,
                                         read(a.launch) if a.launch else None), indent=1))
            if _private(key_path()).public_key().public_bytes_raw().hex() not in public_keys():
                print("NOTE: this machine's launcher key is not recorded with the Owner's signature, so nothing of this launch will "
                      "be counted: python scripts/audit_auditors.py key says what the Owner signs", file=sys.stderr)
            return 0
        if a.cmd == "serve":
            print(f"serving on 127.0.0.1:{serve(Path(a.root))['port']}, in a root of its own")
            return 0
        if a.cmd == "start":
            return start(Path(a.dir), Path(a.login), a.claude, given[cut + 1:])
        if a.cmd == "record":
            got, folder = kept_run(the_launch(Path(a.dir)), Path(a.login))
            print(json.dumps(got, indent=1, ensure_ascii=False))
            print(f"the run's transcripts: {folder}", file=sys.stderr)
            return 0
        if a.cmd == "close":
            held = None
            if (key_path().parent / LEDGER).is_file():       # G207: a counted launch's port stands there too, whatever its header says now
                with contextlib.suppress(ValueError), ledger(key_path()) as (rows, _add):
                    held = made(rows, Path(a.dir))
            try:
                ctx = the_launch(Path(a.dir))
            except ValueError:                               # a power cut may tear it, and its sandbox is closed all the same
                if not held:
                    raise
                ctx = held[0]
            box_ = Path(ctx["sandbox"])
            served = {p for p in (((acc.sb.marker(box_) or {}).get("serving") or {}).get("port"), held and held[2]) if p}
            acc.close_accounts(box_, Path(a.dir))
            for _ in range(20):                              # looked at, never taken from what the stop was asked to do
                left = acc.still_open(box_, ctx.get("ports") or []) or _answers([*served, *(ctx.get("ports") or [])])
                if not left:
                    break
                time.sleep(0.5)
            if left:
                raise ValueError("not closed: an account's address or the sandbox's server still answers, or a password is still "
                                 "kept. Close it again; if this is said twice, end the server's process by hand before the scan")
            print("closed: the accounts' door is shut, the server stopped, the sandbox sealed and the passwords removed\n"
                  "next: scan its transcripts, then end the sign-in (claude auth logout, with CLAUDE_CONFIG_DIR its folder)")
            return 0
        if a.cmd == "void":
            print(json.dumps(void(Path(a.dir), key_path()), indent=1))
            return 0
        if a.cmd == "ledger":
            rows, raw, p = [], b"", key_path().parent / LEDGER
            if p.is_file():
                with ledger(key_path()) as (rows, _add):
                    raw = p.read_bytes()
            print(f"{sum(r.get('kind') == STATEMENT for r in rows)} counted launch(es), the ledger's file {digest(raw)}")
            return 0
        files = files_in(Path(t) for t in a.transcripts)
        if not files:
            print("REFUSING: examined nothing - no transcript is there, so nothing says what the auditors did. That is not a pass.",
                  file=sys.stderr)
            return 2
        if a.cmd == "verify":
            bad = verify(read(a.scan), files)
        else:
            rec, ctx, st = read(a.record), the_launch(Path(a.dir)), read(Path(a.dir) / "statement.json")
            if isinstance(rec, dict) and isinstance(rec.get("slices"), list):
                from scripts.audit_calibration import _no_script
                _no_script(rec)                              # G210: the scan is of the sealed record's answers as they stand
            if ctx["run"] == "counted":
                with ledger(key_path()) as (rows, add):
                    if ctx["launch_id"] in voided(rows):
                        raise ValueError("this launch was declared void, and is never taken back")
                    if made(rows, Path(a.dir))[:2] != (ctx, st):
                        raise ValueError("the launch's folder is not as prepare wrote it")
                    door = as_it_ended(rows, ctx, rec, files)
                    s = scan(rec, ctx, st, files, key_path(), door)
                    if not _not_counted(rec, st, s) and not any(r.get("counted") == ctx["launch_id"] for r in rows):
                        add({"counted": ctx["launch_id"]})   # before the scan is shown: from here on it is never void
            else:
                s = scan(rec, ctx, st, files, key_path())
            print(json.dumps(s, indent=1))
            bad = [f"{k}: {n}" for part in ("found", "not_read") for k, n in s[part].items()]
        for b in bad:
            print(f"  {b}", file=sys.stderr)
        return 1 if bad else 0
    except (ValueError, acc.sb.Refused) as why:              # its own words
        print(f"REFUSED: {why}", file=sys.stderr)
        return 2
    except (OSError, KeyError) as why:
        print(f"REFUSED: {type(why).__name__}: {why}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
