"""W1674 (P4.2, the testers' row) - REGISTER PEOPLE'S DRAFTED ROWS FROM THE FEEDBACK EXPORT, through
scripts/followups.py add, in a round's copy only.

    python scripts/feedback_rows.py EXPORT.json            # checks every draft and prints the add commands it would run
    python scripts/feedback_rows.py EXPORT.json --apply    # runs them: only with WORKSTATION_FOLLOWUPS_ROOT, or --here

EXPORT.json is what GET /api/v200/contribute/feedback/row-drafts answered (the administrator saves it). Each draft is
checked before anything is run: the export's shape; the provenance sentence the server opens every drafted why with
(built from the record); the privacy screen again (contribute.personal_shapes: the shape is named, never the text);
the severity; each file named is tracked in the register's root (or, in a scratch root that is not a git repository,
exists). A draft whose provenance or record says AI-simulated is REFUSED with the sentence the server refuses the
state with: an AI tester's finding becomes a row only through its tester pass's findings, once it reproduces on replay
(W1676; this is a safety net, the server already refuses the state). A draft whose title is already a row's is
skipped, with that row's id. Nothing is registered by default; with --apply each draft is registered once through
followups.py add (--slot auto, --source "feedback <id> (W1674 export of <date>)"). It refuses to write with no
WORKSTATION_FOLLOWUPS_ROOT unless --here is given, so a casual run never writes the repository's register. When the
export holds nothing to judge it refuses, and says so: an empty export is not a pass. A person's words are never
copied into a row by this script: the draft is the administrator's own.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import subprocess
import sys
from typing import Any, Dict, List, Optional, Tuple

REPO = pathlib.Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from agentic_core.api.v200 import contribute as _contrib  # noqa: E402

_PERSON = re.compile(r"^From feedback ([0-9a-f]{12}), left by a person invited in the (.+?) role\.$")
_AI = re.compile(r"^From feedback ([0-9a-f]{12}), left by an AI tester in the (.+?) role \(AI-simulated: not a "
                 r"person's evidence\)\.$")
NO_ROOT = ("REFUSED: --apply writes a register, and WORKSTATION_FOLLOWUPS_ROOT is not set: run it in a round's copy "
           "with that variable, or pass --here to write this repository's register on purpose. Nothing was written.")
NOTHING_TO_JUDGE = "REFUSED: the export holds no draft, so there is nothing to judge: an empty export is not a pass."


def register_root() -> pathlib.Path:
    held = os.environ.get("WORKSTATION_FOLLOWUPS_ROOT")
    return pathlib.Path(held).resolve() if held else REPO


def existing_titles(root: pathlib.Path) -> Dict[str, str]:
    rows = json.loads((root / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8")).get("items") or []
    return {str(r.get("title")): str(r.get("id")) for r in rows if isinstance(r, dict)}


def existing_rows(root: pathlib.Path) -> List[Dict[str, Any]]:
    return [r for r in json.loads((root / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8")).get("items") or []
            if isinstance(r, dict)]


def tracked(root: pathlib.Path, rel: str) -> bool:
    """Whether a file named on a row is the register root's: tracked, in a git repository; there, in a scratch root."""
    if not rel or rel.startswith("/") or ".." in rel.split("/"):
        return False
    if (root / ".git").exists():
        r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=root, capture_output=True, text=True)
        return r.returncode == 0
    return (root / rel).is_file()


def check_draft(entry: Any, root: pathlib.Path) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """(the draft to register, or None, and why not)."""
    if not isinstance(entry, dict) or not isinstance(entry.get("draft"), dict):
        return None, "not a draft of the export's shape"
    fid, d = str(entry.get("feedback_id") or ""), entry["draft"]
    prov = str(entry.get("provenance") or "")
    if entry.get("ai_simulated") is not False or _AI.match(prov) or "AI-simulated" in str(d.get("why") or ""):
        return None, _contrib.AI_ROW_REFUSED
    m = _PERSON.match(prov)
    if not m or m.group(1) != fid:
        return None, "its provenance is not the sentence the server builds from the record, so it is not registered"
    title, why = str(d.get("title") or "").strip(), str(d.get("why") or "").strip()
    if not title or not why.startswith(prov):
        return None, "its why does not open with its provenance sentence"
    if len(title) > _contrib.TITLE_MAX or len(why) > _contrib.WHY_MAX:
        return None, "its title or why is longer than the server keeps"
    if d.get("severity") not in _contrib.SEVERITIES:
        return None, "its severity is not one of " + ", ".join(_contrib.SEVERITIES)
    shapes = _contrib.personal_shapes(f"{title}\n{why}")
    if shapes:
        return None, "held: it holds " + "; ".join(shapes)
    files = [str(f) for f in (d.get("files") or [])]
    missing = [f for f in files if not tracked(root, f)]
    if missing:
        return None, f"it names {len(missing)} file(s) the register's root does not hold: {', '.join(missing)[:200]}"
    return {"feedback_id": fid, "title": title, "why": why, "severity": d["severity"], "files": files}, None


def add_command(draft: Dict[str, Any], source: str, slot: str = "auto") -> List[str]:
    cmd = [sys.executable, str(REPO / "scripts" / "followups.py"), "add", "--title", draft["title"], "--why",
           draft["why"], "--source", source, "--slot", slot, "--severity", draft["severity"]]
    if draft.get("files"):
        cmd += ["--files", ",".join(draft["files"])]
    return cmd


def run_adds(commands: List[Tuple[str, List[str]]], apply: bool, here: bool) -> int:
    """Print each command, or (--apply) run each: refused with no WORKSTATION_FOLLOWUPS_ROOT unless --here."""
    if apply and not os.environ.get("WORKSTATION_FOLLOWUPS_ROOT") and not here:
        print(NO_ROOT)
        return 2
    bad = 0
    for what, cmd in commands:
        if not apply:
            print(f"would run for {what}: followups.py add --title {cmd[cmd.index('--title') + 1]!r} ...")
            continue
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=180)
        print(f"{what}: " + ("registered" if r.returncode == 0 else "NOT registered: " + (r.stderr or r.stdout)[-300:]))
        bad += r.returncode != 0
    return 1 if bad else 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("export")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--here", action="store_true")
    ap.add_argument("--slot", default="auto", help="the plan item, when the register's router cannot route a draft")
    a = ap.parse_args(argv)
    doc = json.loads(pathlib.Path(a.export).read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or doc.get("export") != "w1674-row-drafts" or not isinstance(doc.get("drafts"), list):
        print("REFUSED: not an export of GET /api/v200/contribute/feedback/row-drafts. Nothing was written.")
        return 2
    if not doc["drafts"]:
        print(NOTHING_TO_JUDGE)
        return 2
    root = register_root()
    titles = existing_titles(root)
    date = str(doc.get("exported_at") or "an undated export")[:10]
    commands, refused = [], 0
    for entry in doc["drafts"]:
        draft, why_not = check_draft(entry, root)
        fid = str((entry or {}).get("feedback_id") if isinstance(entry, dict) else "?")
        if draft is None:
            print(f"feedback {fid}: refused: {why_not}")
            refused += 1
            continue
        if draft["title"] in titles:
            print(f"feedback {fid}: skipped: its title is already the row {titles[draft['title']]}'s")
            continue
        commands.append((f"feedback {fid}", add_command(draft, f"feedback {fid} (W1674 export of {date})", a.slot)))
    if not commands:
        print(f"nothing to register: {refused} refused, {len(doc['drafts']) - refused} already rows")
        return 1 if refused else 0
    code = run_adds(commands, a.apply, a.here)
    return code or (1 if refused else 0)


if __name__ == "__main__":
    sys.exit(main())
