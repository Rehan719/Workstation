"""G124 (P18.16, P13.18) - THE DOSSIER GENERATOR: THE OUTSIDE-REVIEW MINIMISER'S QUESTIONS AND PACKS, PREPARED ONLY.

    python scripts/dossier.py render                     # writes docs/assurance/REVIEW_REQUESTS.json and .md, and
                                                         # docs/assurance/outside_review/<pack>.md
    python scripts/dossier.py check                      # exit 1 when any of them is not what render writes, or carries
                                                         # an answer, a send, a claim, a name, a host or a pound figure
    python scripts/dossier.py pack PACK --commit SHA     # one pack bound to an exact clean commit: the sha256 of every
                                                         # file it cites, read at that commit
    python scripts/dossier.py states                     # each pack's and question's state, from the Owner's records
    python scripts/dossier.py next QUESTION              # what the Owner's recorded outcome moves, by which owner path
    python scripts/dossier.py send ...                   # REFUSED, always: the platform sends nothing

P13.18's generator, built once (the wave 4 replan: "build that; do not add a second"); the questions and the packs are
agentic_core/ivva/outside_review.py's (the Outside Review Preparer seat). It reads the registers and the renders only,
makes no network call and imports no writer: nothing leaves the machine. Only the Owner sends a pack, outside the
platform, once, after Phase 18 is built (decision 2), and only the Owner's own command records a state:

    python -m agentic_core.owner_records outside-review release --state sent --pack pack-solicitor \\
        --pack-digest SHA256 --attest the_owners_own_act=yes:YYYY-MM-DD \\
        --attest no_word_names_a_person=yes:YYYY-MM-DD

An input that cannot be read whole: exit 2, examined nothing, nothing written.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agentic_core.ivva import outside_review as O  # noqa: E402


def _commit():
    try:
        head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True,
                              timeout=20).stdout.strip()
        dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=no"],
                               capture_output=True, text=True, timeout=60).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return None, "git is not on this machine"
    return (head or None), dirty


def bound(pack_id: str, commit: str, root: Path = ROOT) -> dict:
    """One pack, bound to an exact commit: its questions in full and the sha256 of every file it cites."""
    doc = O.build(root)
    files = O.outputs(doc, root)
    p = next((x for x in doc["packs"] if x["id"] == pack_id), None)
    if p is None:
        raise ValueError(f"{pack_id} is not a prepared pack ({', '.join(x['id'] for x in doc['packs'])})")
    cited = []
    for rel in p["cites"]:
        path = root / rel
        cited.append({"file": rel, "sha256": hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file()
                      else None})
    by_id = {q["id"]: q for q in doc["questions"]}
    return {"heading": O.HEADING, "commit": commit, "pack": {k: v for k, v in p.items()},
            "pack_file": f"{O.PACKS_DIR}/{p['id']}.md", "questions": [by_id[q] for q in p["questions"]],
            "cites": cited, "rendered_current": all(
                (k.is_file() and k.read_text(encoding="utf-8") == v) for k, v in files.items()),
            "sends": "nothing: the Owner sends this outside the platform, once, after Phase 18 is built",
            "owner_command": ("python -m agentic_core.owner_records outside-review release --state sent --pack "
                              f"{p['id']} --pack-digest {p['digest']} --attest the_owners_own_act=yes:<today> "
                              "--attest no_word_names_a_person=yes:<today>")}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="the outside-review minimiser's dossier generator (G124, P13.18)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("render")
    sub.add_parser("check")
    pk = sub.add_parser("pack")
    pk.add_argument("pack")
    pk.add_argument("--commit", required=True)
    sub.add_parser("states")
    nx = sub.add_parser("next")
    nx.add_argument("question")
    sd = sub.add_parser("send")
    sd.add_argument("rest", nargs=argparse.REMAINDER)
    a = ap.parse_args(argv)
    if a.cmd == "send":
        print(O.SEND_REFUSED, file=sys.stderr)
        return 2
    try:
        if a.cmd in ("states", "next"):
            try:
                if a.cmd == "states":
                    print(json.dumps(O.states(), indent=1))
                else:
                    print(json.dumps(O.next_owner_path(a.question), indent=1))
            except ValueError as e:
                print(f"REFUSED - {e}", file=sys.stderr)
                return 2
            return 0
        if a.cmd == "pack":
            at, dirty = _commit()
            want = (a.commit or "").strip().lower()
            if not at or want != at or dirty:
                print("REFUSED - a pack is bound to an exact clean commit: check that commit out, with no tracked "
                      "file changed, and run this again", file=sys.stderr)
                return 2
            try:
                print(json.dumps(bound(a.pack, at), indent=1, ensure_ascii=False))
            except ValueError as e:
                print(f"REFUSED - {e}", file=sys.stderr)
                return 2
            return 0
        doc = O.build()
    except O.NotRead as e:
        print(f"REFUSED - {e}; examined nothing, so nothing was written", file=sys.stderr)
        return 2
    try:
        files = O.outputs(doc)
    except ValueError as e:
        print(f"REFUSED - {e}; nothing was written", file=sys.stderr)
        return 1
    folder = ROOT / O.PACKS_DIR
    if a.cmd == "render":
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("*.md"):
            if old not in files:
                old.unlink()
        for path, text in files.items():
            path.write_text(text, encoding="utf-8", newline="\n")
        print(f"rendered {len(files)} file(s): {len(doc['questions'])} question(s) in {len(doc['packs'])} pack(s)")
        return 0
    stale = [str(p.relative_to(ROOT)) for p, t in files.items()
             if not p.is_file() or p.read_text(encoding="utf-8") != t]
    stale += [str(p.relative_to(ROOT)) for p in folder.glob("*.md") if p not in files]
    for s in stale:
        print(f"{s} is not what scripts/dossier.py render writes")
    if stale:
        print(f"{len(stale)} problem(s)")
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
