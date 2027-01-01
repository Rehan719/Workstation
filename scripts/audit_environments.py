"""G120 (P18.13 clause 1) - THE AUDIT'S THREE ENVIRONMENTS, MEASURED: A a working tree, B the tester sandbox a counted run is
taken on, C the reproducer's own fresh sandbox (docs/assurance/ENVIRONMENTS.json).

    python scripts/audit_environments.py measure ROOT CONFIGURATION LAUNCH.json [--as C] > environment.json
        LAUNCH.json is launch-check's verdict on ROOT (scripts/audit_calibration.py launch-check), taken in the account
        that runs the agents; this command runs in the coordinator's, which can read the sandbox's private header (what was
        planted), and an unread header is never environment B. Exit 0 when ROOT is that environment, 1 with each reason when it is not.

The statement is MEASURED from the folder: whether git answers for it (then it is A, whatever else it holds), its tester
sandbox header, its commit and configuration, the answer files and plants in its copy, launch-check's verdict on that same
folder, and the switches and keys its server is given. It holds no path (a tracked record names none): the sandbox is
named by a digest of its own header, so a reproduction in the run's own sandbox is seen.

G120b: what `measure` prints is for a person to read. The statement a record carries is the one the launcher signs
(scripts/audit_auditors.py prepare, from the same measurement), and `problems` refuses any other: a typed one is not it.

`problems` is the one rule every reader asks (audit_completeness.py for a counted run, evidence_index.py for E3 and E4):
an environment that is not stated, is A, or misses one field its entry requires is not that environment. It reads and
refuses; it runs no audit, starts no server and writes nothing.

G207: a configuration may be joined from parts, each a launch of its own (scripts/audit_completeness.py parts). `pieces` gives each
launch of a configuration as a configuration of its own, and every reader judges those; `parts_problems` is the one rule of the
join, asked when it is made and again wherever it is read.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

ENVIRONMENTS = ROOT / "docs" / "assurance" / "ENVIRONMENTS.json"
COUNTED_ON = "B"
REPRODUCED_ON = "C"
WORKTREE = "a repository's working tree"
SANDBOX = "tester sandbox"
#  a record's own words for where it was taken, read beside its statement: none may name a working tree
ROOT_FIELDS = ("root", "sandbox", "where", "environment_root", "launch_sandbox")
WORKTREE_WORDS = re.compile(r"(?i)worktree|(?:^|[/\\])wt_|(?:^|[/\\])\.git(?:$|[/\\])")
_COMMIT = re.compile(r"[0-9a-f]{40}")


def load(path: Path = ENVIRONMENTS) -> Dict[str, Any]:
    """The environments, or ValueError: a file that would count a run elsewhere than on B is not read."""
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    envs = doc.get("environments") if isinstance(doc, dict) else None
    if not isinstance(envs, dict) or sorted(envs) != ["A", "B", "C"]:
        raise ValueError("ENVIRONMENTS.json holds exactly the environments A, B and C")
    if doc.get("counted_on") != COUNTED_ON or doc.get("reproduced_on") != REPRODUCED_ON or \
            [k for k, v in sorted(envs.items()) if v.get("counted") is not False] != [COUNTED_ON]:
        raise ValueError("a counted record is taken on environment B only, and a reproduction on C")
    if not all(envs[k].get("requires") for k in (COUNTED_ON, REPRODUCED_ON)):
        raise ValueError("environments B and C each say what they require")
    return doc


def in_working_tree(root: Path) -> bool:
    """Whether the folder is a repository's working tree or inside one (.git is a folder in a clone, a file in a
    worktree)."""
    root = Path(root).resolve()
    return any((p / ".git").exists() for p in (root, root / "code", *root.parents))


def code_as_made(root: Path, said: Dict[str, Any]) -> bool:
    """G120 review 1 - whether the copy still is the code its header names, and the commit's with no plant in it."""
    return code_as_named(root, said) and said.get("code") == said.get("code_clean")


def code_as_named(root: Path, said: Dict[str, Any]) -> bool:
    """Whether the copy still is the code its header names, a calibration's plants in it or not: digested again here (byte
    caches aside, as launch-check leaves them), never the header's word."""
    from scripts import tester_sandbox as sb
    code = Path(root) / "code"
    now = hashlib.sha256("\n".join(sorted(
        f"{p.relative_to(code).as_posix()} {sb.file_digest(p)}" for p in code.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts)).encode("utf-8")).hexdigest()
    return now == said.get("code")


def _same_place(a: Any, b: Path) -> bool:
    return bool(a) and Path(str(a)).resolve() == Path(b).resolve()


def measure(root: Path, configuration: str, launch: Optional[Dict[str, Any]], environment: str = COUNTED_ON
            ) -> Dict[str, Any]:
    """The statement of the environment at root. Its id is A inside any working tree, else the one asked for."""
    from scripts import tester_sandbox as sb
    root = Path(root).resolve()
    if in_working_tree(root):
        return {"id": "A", "root_kind": WORKTREE, "configuration": configuration}
    said = sb.marker(root)
    if not said or said.get("kind") != sb.KIND:
        return {"id": None, "root_kind": "neither a working tree nor a tester sandbox", "configuration": configuration}
    verdict = ("not checked" if not isinstance(launch, dict) or launch.get("kind") != "w2800-launch-check"
               else "a verdict on another folder" if not _same_place(launch.get("sandbox"), root)
               else "isolated" if launch.get("isolated") is True else "not isolated")
    env = sb.env(root, str(said.get("configuration")))
    plants = said.get("plants")
    return {"id": environment, "root_kind": SANDBOX, "configuration": said.get("configuration"),
            "commit": said.get("made_from_commit"), "recipe": said.get("recipe"), "code": said.get("code"),
            "code_as_made": code_as_made(root, said), "answer_files": len(sb.answer_files_in(root / "code")),
            "plants": len((plants or {}).get("ids") or ["unnamed"]) if plants else 0, "launch": verdict,
            "sign_in": "on" if env.get("AUTH_ENABLED") == "true" else "off",
            "outside_model": "off" if env.get("AI_ALLOW_" + "EXTERNAL") == "false" else "on",
            "provider_keys": sum(1 for k, v in env.items() if k.endswith(("_API_KEY", "_SECRET_KEY")) and v),
            "sandbox_id": sandbox_id(said)}


def sandbox_id(said: Dict[str, Any]) -> str:
    """The digest a sandbox is named by, of its own header."""
    return hashlib.sha256(f"{said.get('seed_digest')}|{said.get('made_at')}".encode()).hexdigest()[:16]


def rooted_in_worktree(*records: Any) -> bool:
    """Whether a record's own words, or its statement, place it in a working tree."""
    for r in records:
        if not isinstance(r, dict):
            continue
        st = r.get("environment")
        if st == "A" or (isinstance(st, dict) and (st.get("id") == "A" or st.get("root_kind") == WORKTREE)):
            return True
        if any(WORKTREE_WORDS.search(str(x.get(k) or "")) for x in (r, st) if isinstance(x, dict)
               for k in ROOT_FIELDS):
            return True
    return False


def problems(statement: Any, commit: Any, configuration: Optional[str], environment: str = COUNTED_ON,
             doc: Optional[Dict[str, Any]] = None) -> List[str]:
    """Why a record with this statement was not taken on the environment named. Empty means it was. G120b: the statement is
    the launcher's own, signed, and says the limits its auditors were started with; a hand-written one is refused."""
    out = measured_problems(statement, commit, configuration, environment, doc)
    if not isinstance(statement, dict) or rooted_in_worktree({"environment": statement}):
        return out
    from scripts import audit_auditors as aa
    typed = aa.sealed_problem(statement, aa.STATEMENT)
    if typed:
        return out + [f"its environment statement is refused: {typed}"]
    doc = doc if doc is not None else load()
    return out + [f"its auditors were launched with {k} {statement.get(k)!r}, not {v!r}"
                  for k, v in (doc.get("auditors") or {"auditor_tools": None}).items() if statement.get(k) != v]


def measured_problems(statement: Any, commit: Any, configuration: Optional[str], environment: str = COUNTED_ON,
                      doc: Optional[Dict[str, Any]] = None) -> List[str]:
    """The measured fields alone: what the launcher asks before it signs, and what `measure` prints reasons from."""
    try:
        doc = doc if doc is not None else load()
    except (OSError, ValueError) as why:
        return [f"docs/assurance/ENVIRONMENTS.json could not be read whole, so no environment is accepted ({why})"]
    want = f"environment {environment}"
    if rooted_in_worktree({"environment": statement}):
        return [f"it is rooted in a working tree (environment A), not on {want}: it is not counted"]
    if not isinstance(statement, dict):
        return [f"it does not state the environment it was taken on (python scripts/audit_environments.py measure), "
                f"so it is not on {want}"]
    if statement.get("id") != environment:
        return [f"it was taken on environment {statement.get('id')!r}, not on {want}"]
    out = [f"{want} requires {k} {v!r}, and it says {statement.get(k)!r}"
           for k, v in doc["environments"][environment]["requires"].items()
           if statement.get(k) != v or type(statement.get(k)) is not type(v)]
    if not _COMMIT.fullmatch(str(commit or "")) or statement.get("commit") != commit:
        out.append(f"its sandbox was made from {str(statement.get('commit'))[:12]}, not from the measured commit "
                   f"{str(commit)[:12]}")
    if configuration is not None and statement.get("configuration") != configuration:
        out.append(f"its sandbox is of the {statement.get('configuration')} configuration, not {configuration}")
    if not re.fullmatch(r"[0-9a-f]{16}", str(statement.get("sandbox_id") or "")):
        out.append("its sandbox is not named by its header's digest")
    return out


#  G207 - what a part of a joined configuration says of itself; what is of one launch stands nowhere else in it
PART_FIELDS = {"run_id", "slices", "environment", "auditors"}
OF_PARTS = ("parts", "void", "launches")


def pieces(cfg: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Each launch of a configuration, as a configuration of its own: itself when it was run in one piece, else each part with
    its slices' results, run id, environment and scan. ValueError for any other shape."""
    if not any(k in cfg for k in OF_PARTS[:2]):              # a run in one piece may say what the ledger holds
        return [cfg]
    parts, rows = cfg.get("parts"), cfg.get("slices")
    if not isinstance(parts, list) or not parts or not isinstance(rows, list) or not isinstance(cfg.get("void"), list) or \
            not all(isinstance(n, dict) and isinstance(n.get("statement"), dict) for n in cfg["void"]) or \
            any(k in cfg for k in PART_FIELDS - {"slices"}) or \
            not all(isinstance(p, dict) and set(p) - {"arabic_left_out"} == PART_FIELDS and isinstance(p["slices"], list) and p["slices"] for p in parts):
        raise ValueError("it is neither a run in one piece nor one joined from parts (python scripts/audit_completeness.py parts)")
    ids = [i for p in parts for i in p["slices"]]
    if ids != [r.get("region") if isinstance(r, dict) else None for r in rows] or not all(isinstance(i, str) for i in ids) or \
            len(set(ids)) != len(ids):
        raise ValueError("its slices are not its parts' slices, each once and in their order")
    left = [p["arabic_left_out"] for p in parts if "arabic_left_out" in p]                     # G210: each part's own, and their sum
    if not all(type(n) is int and n > 0 for n in left) or cfg.get("arabic_left_out", 0) != sum(left) or cfg.get("arabic_left_out") is True:
        raise ValueError("how many quotations of Arabic script were left out is not its parts' together")
    shared, out, at = {k: v for k, v in cfg.items() if k not in (*OF_PARTS, "arabic_left_out")}, [], 0
    for p in parts:
        out.append({**shared, **p, "slices": rows[at:at + len(p["slices"])]})
        at += len(p["slices"])
    return out


def sandboxes(cfg: Dict[str, Any]) -> List[str]:
    """The digest of every sandbox a configuration's launches used, a void one's too."""
    held = [p.get("environment") for p in pieces(cfg)] + [n["statement"] for n in cfg.get("void") or []]
    return sorted({str(s["sandbox_id"]) for s in held if isinstance(s, dict) and s.get("sandbox_id")})


def launches_problems(said: Any, every: List[Dict[str, Any]], commit: Any, configuration: str) -> List[str]:
    """Why these statements are not every counted launch of the commit and configuration in the launcher's ledger, whose signed list of all
    its launches is `said`."""
    aa = _auditors()
    why = aa.sealed_problem(said, aa.LAUNCHES)
    if why:
        return [f"nothing signed says which counted launches the ledger holds ({why})"]
    held = said["held"]
    mine = [(n, sha) for n, (c, conf, sha) in enumerate(held, 1) if (c, conf) == (commit, configuration)]
    shown = sorted((s["launch_number"] if type(s.get("launch_number")) is int else 0, aa.digest(s)) for s in every)
    if shown != mine:
        return [f"a counted launch of this commit is missing: the numbers shown are {', '.join(str(n) for n, _sha in shown)}, and the ledger's "
                f"{', '.join(str(n) for n, _sha in mine) or 'none'}"]
    before = [aa.GENESIS, *(sha for _c, _conf, sha in held)]
    return [] if all(s.get("launch_before") == before[s["launch_number"] - 1] for s in every) else [
        "its launches are not one ledger's: one does not name the launch before it"]


def parts_problems(cfg: Dict[str, Any], commit: Any, configuration: str) -> List[str]:
    """Why a configuration in parts is not one whole run: its parts are one split (or the one launch of the whole run), each whole, and
    with the void launches they are every counted launch of its commit. (Each part's own environment and scan: run_problems.)"""
    aa, views = _auditors(), pieces(cfg)
    stated, notes = [v["environment"] for v in views], cfg["void"]
    bad = [f"a void launch: {why}" for n in notes for why in [aa.sealed_problem(n, aa.VOID) or aa.sealed_problem(
        n.get("statement"), aa.STATEMENT)] if why]
    bad += [f"a part: {why}" for why in (aa.sealed_problem(s, aa.STATEMENT) for s in stated) if why]
    if bad:
        return bad
    own = [s.get("part") for s in stated]
    if own == [None]:                                        # the whole run, after launches that are void: one part of one
        own = [{"part": 1, "of": 1, "slices": cfg["parts"][0]["slices"]}]
    if not all(isinstance(p, dict) and type(p.get("part")) is int and type(p.get("of")) is int for p in own):
        return ["a launch of the whole run is given as a part"]
    of = own[0]["of"]
    if len({(p["of"], p.get("slices_sha256")) for p in own}) != 1:
        bad.append("its parts are of different splits, or of different slices files")
    elif [p["part"] for p in own] != list(range(1, of + 1)):
        bad.append(f"it holds the parts {', '.join(str(p['part']) for p in own)}, not each of 1 to {of} once and in order")
    elif [p.get("slices") for p in own] != aa.share([i for p in cfg["parts"] for i in p["slices"]], of):
        bad.append("a part was not given the slices the split gives it")
    if any(p["slices"] != q.get("slices") for p, q in zip(cfg["parts"], own)):
        bad.append("a part's results are not of the slices it was launched with")
    bad += [f"{aa.part_name(p)} is not whole: slice {r.get('region')} did not complete" for v, p in zip(views, own)
            for r in v["slices"] if r.get("status") != "ok"]
    every = [*stated, *(n["statement"] for n in notes)]
    if any((s.get("run"), s.get("commit"), s.get("configuration")) != ("counted", commit, configuration) for s in every):
        bad.append("a launch of it is not a counted one of this commit and configuration")
    if not all(isinstance(n.get("reasons"), list) and n["reasons"] for n in notes):
        bad.append("a launch is left aside and nothing says why it is void")
    for what, held in (("sandbox", [s.get("sandbox_id") for s in every]), ("launch", [s.get("launch_id") for s in every]),
                       ("run id", [p["run_id"] for p in cfg["parts"]])):
        if len(set(map(str, held))) != len(held):
            bad.append(f"one {what} is used twice")
    return bad + launches_problems(cfg.get("launches"), every, commit, configuration)


def run_problems(run: Dict[str, Any]) -> List[str]:
    """Each counted configuration of a joined run record not taken on environment B, by name."""
    configs = run.get("configurations") if isinstance(run.get("configurations"), dict) else {}
    out: List[str] = []
    for name, cfg in sorted(configs.items()):
        if not isinstance(cfg, dict) or cfg.get("ran") is not True or \
                (cfg.get("counted") is not True and run.get("counted") is not True):
            continue
        if rooted_in_worktree(run, cfg):
            out.append(f"{name}: a counted record is refused: it is rooted in a working tree (environment A)")
            continue
        try:
            views = pieces(cfg)
        except ValueError as why:
            out.append(f"{name}: a counted record is refused: {why}")
            continue
        for n, v in enumerate(views, 1):                     # G207: each launch by its own statement and its own scan
            at = f"part {n}: " if "parts" in cfg else ""
            bad = ["it is rooted in a working tree (environment A)"] if rooted_in_worktree(v) else problems(
                v.get("environment"), run.get("measured_commit"), name) + _auditors().scan_problems(
                v.get("auditors"), "counted", run.get("measured_commit"), v.get("environment"), _auditors().work_digest(v), v.get("run_id"))
            if not at and isinstance(v.get("environment"), dict) and "part" in v["environment"]:
                bad.append(f"it is {_auditors().part_name(v['environment']['part'])} alone, shown as a whole run")
            if not at and isinstance(v.get("environment"), dict) and v["environment"].get("launches_here"):
                bad.append(f"{v['environment']['launches_here']} counted launch(es) of this commit were made before it: it is joined by python "
                           "scripts/audit_completeness.py parts, which shows each")
            if not at and ("launches" in cfg or isinstance(v.get("environment"), dict) and "launch_number" in v["environment"]):
                bad += launches_problems(cfg.get("launches"), [v["environment"]] if isinstance(v.get("environment"), dict) else [],
                                         run.get("measured_commit"), name)
            out += [f"{name}: a counted record is refused: {at}{p}" for p in bad]
        if "parts" in cfg:
            out += [f"{name}: a counted record is refused: {p}" for p in parts_problems(cfg, run.get("measured_commit"), name)]
    return out


def _auditors():
    from scripts import audit_auditors
    return audit_auditors


def reproduction_problems(rec: Dict[str, Any]) -> List[str]:
    """Why a reproduction record was not made on environment C, a sandbox of its own."""
    if rooted_in_worktree(rec):
        return ["it is rooted in a working tree (environment A)"]
    st = rec.get("environment")
    out = problems(st, rec.get("measured_commit"), None, REPRODUCED_ON)
    runs = rec.get("run_sandboxes")
    if not out and (not isinstance(runs, list) or not runs or st.get("sandbox_id") in runs):
        out.append("it was made in the run's own sandbox, or the run names none: the reproducer's sandbox is fresh")
    #  G120b - and the reproducer is an auditor: its own transcripts scanned, and clean
    return out + _auditors().scan_problems(rec.get("auditors"), "reproduction", rec.get("measured_commit"), st,
                                           _auditors().work_digest(rec))


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("action", choices=("measure",))
    ap.add_argument("root")
    ap.add_argument("configuration", choices=("floor", "local_model"))
    ap.add_argument("launch", help="launch-check's verdict on ROOT")
    ap.add_argument("--as", dest="environment", choices=(COUNTED_ON, REPRODUCED_ON), default=COUNTED_ON)
    a = ap.parse_args(argv)
    try:
        launch = json.loads(Path(a.launch).read_text(encoding="utf-8"))
        st = measure(Path(a.root), a.configuration, launch, a.environment)
    except Exception as why:                                 # noqa: BLE001 - said, never read as an environment
        print(f"REFUSING: the environment could not be measured ({type(why).__name__}: {why})", file=sys.stderr)
        return 2
    bad = measured_problems(st, st.get("commit"), a.configuration, a.environment)
    for b in bad:
        print(f"  {b}", file=sys.stderr)
    print(json.dumps(st, indent=1))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
