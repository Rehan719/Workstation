"""G186 step 5 (FU-9911) - WHAT OF A PERSON IS LEFT ANYWHERE ON THE DISK ONCE THEY ARE ERASED. Not a test module.

left(data, marks) reads every file under the data folder, and every file's name, for the person's account name, their account's
id and the words they typed (each made-up person's words carry a mark of their own). A file may still hold one of them only
where the retention register says so:
  "kept"      the store is not the person's alone, or the erasure does not reach it, with its reason: any mark may stand;
  "leaves"    an erasure reaches it and leaves something, with what and why: words may stand, and their name and their account's
              id only where the sentence says "with the owner's name" or "with the guardian's name".
A store set aside (quarantine/*, _pruned_*) is held to the rule of the store it came from. Whatever else is found is said by its
file, with the field and what stood there."""
from __future__ import annotations

import json
import pathlib
import re
from typing import Any, Dict, Iterable, List, Tuple

ASIDE = re.compile(r"(?:quarantine/[^/]+|_pruned_[^/]+(?:/files)?)/(.+)")
#  not stores: a snapshot and a finished bundle are older copies, which the erasure's report counts and says
OLDER = ("ops_snapshots/", "migration_bundles/", "migration_bundle/")


def _fields(v: Any, path: Tuple[str, ...], marks: List[str], out: List[Tuple[str, str]]) -> None:
    if isinstance(v, dict):
        for k, x in v.items():
            if any(m in str(k) for m in marks):
                out.append(("/".join(path) + "/<a key>", str(k)))
            _fields(x, path + (str(k),), marks, out)
    elif isinstance(v, list):
        for x in v:
            _fields(x, path + ("[]",), marks, out)
    elif isinstance(v, str) and any(m in v for m in marks):
        out.append(("/".join(path), v[:120]))


def _where(p: pathlib.Path, raw: bytes, marks: List[str]) -> List[Tuple[str, str]]:
    out: List[Tuple[str, str]] = []
    try:
        text = raw.decode("utf-8")
        for part in [text] if p.suffix == ".json" else [x for x in text.splitlines() if x.strip()]:
            _fields(json.loads(part), (), marks, out)
    except ValueError:                                  # not JSON, or not text: the bytes hold it
        out = []
    return out or [("<its bytes>", "")]


def left(data: pathlib.Path, name: str, uid: str, words: Iterable[str], register: Any = None) -> Dict[str, List[Tuple[str, str]]]:
    """{file: [(field, what stands there)]} of what no register entry accounts for; {} is the ACCEPT."""
    from agentic_core import retention as R
    register = register or R.load_register()
    by = {e["store"]: e for e in register["stores"]}
    who, words, bad = [name, uid], list(words), {}
    for p in sorted(data.rglob("*")):
        rel = p.relative_to(data).as_posix()
        if rel.startswith(OLDER) or not p.is_file():
            continue
        raw = p.read_bytes()
        held = [m for m in (*who, *words) if m.encode("utf-8") in raw]
        in_name = [m for m in who if m in rel]
        if not held and not in_name:
            continue
        aside = ASIDE.fullmatch(rel)
        at = aside.group(1) if aside else rel
        rows = [by[s] for s in R.entry_for(at, register)]
        if at == "ueg.json":                            # where a drive's own variable puts the chain
            rows = [by["root:WORKSTATION_UEG_PATH"]]
        if any(e.get("kept") for e in rows):
            continue
        said = " ".join(e.get("leaves") or "" for e in rows)
        stands = held if not said else [] if re.search("with the (owner|guardian)'s name", said) else [m for m in held if m in who]
        got = _where(p, raw, stands) if stands else []
        if in_name:
            got.append(("<the file's name>", rel))
        if got:
            bad[rel] = got
    return bad
