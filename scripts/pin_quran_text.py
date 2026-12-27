"""G158 (P6.18, FU-2164; the Owner's ruling E6 of 11 Dec 2026) - PUT THE CHOSEN QUR'AN TEXT FILE IN THE TREE AND PIN IT.

    python scripts/pin_quran_text.py --check FILE    say whether FILE is the file the Owner chose, and (G167) what it
                                                     has and lacks when it is not; writes nothing
    python scripts/pin_quran_text.py FILE            copy its exact bytes to PLACE and enter its pin in both places

The Owner chose one file on 4 December 2026 (Tanzil, Uthmani, v1.1) and recorded its SHA-256 (CHOSEN_SHA256). This takes
that file and no other: any other bytes (another edition, a copy whose line endings or encoding changed) are refused, exit
2, nothing written. It then checks the file reads as the Arabic gate reads it (SURAH|AYAH|TEXT, 6,236 verses, its notice
kept), writes the same bytes to PLACE (.gitattributes keeps git from changing them), and enters the one digest in the
licence row's dataset_pins (docs/SOURCES.json) and in DATASET_PINS (scripts/quran_content_scan.py), which the gate's
guard holds equal. It fetches nothing, changes no letter, prints no verse, approves nothing and releases nothing: holds
H23 and H34 stand, and a scholar still confirms the edition.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import sys
from typing import Dict, List, Optional, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHOSEN_SHA256 = "7f30c647331a61100ebf24a80507dc0fcdd9f2df97f1312b5b2dfcb982a7f326"
CHOSEN_BYTES = 1_396_684                         # as the Owner's record of 4 December 2026 gives it
VERSES = 6_236
PLACE = "docs/quran/tanzil-uthmani-v1.1.txt"
ROW = "tanzil-text-licence"
SCAN = "scripts/quran_content_scan.py"
NO_PINS = "DATASET_PINS: Dict[str, str] = {}\n"
NOT_CHOSEN = "refused: these are not the bytes of the file the Owner chose (its SHA-256 differs); nothing was written"
NOT_SHAPED = "refused: the file does not read as one verse a line with every verse once; nothing was written"
NO_NOTICE = "refused: the file does not carry its publisher's notice; nothing was written"
PINNED = "refused: a dataset is already pinned; nothing was written"


class Refused(Exception):
    pass


def _gate():
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from agentic_core.ai import quran_arabic_gate
    return quran_arabic_gate


def verify(raw: bytes, chosen: str = CHOSEN_SHA256, verses: int = VERSES) -> str:
    """The file's SHA-256 when it is the chosen file, whole, with its notice; Refused otherwise."""
    sha = hashlib.sha256(raw).hexdigest()
    if sha != chosen:
        raise Refused(NOT_CHOSEN)
    try:
        lines = [x.rstrip("\r") for x in raw.decode("utf-8").split("\n")]
    except UnicodeDecodeError:
        raise Refused(NOT_SHAPED) from None
    keys = [tuple(x.split("|", 2)[:2]) for x in lines if x and not x.startswith("#")]
    if len(keys) != verses or len(set(keys)) != verses:
        raise Refused(NOT_SHAPED)
    if not any(x.startswith("#") and "Tanzil" in x for x in lines):
        raise Refused(NO_NOTICE)
    return sha


def seen(raw: bytes) -> List[str]:
    """G167 - what a file has, in counts only (never a verse), so a refused one can be told from the chosen one."""
    try:
        lines = [x.rstrip("\r") for x in raw.decode("utf-8").split("\n")]
    except UnicodeDecodeError:
        return [f"size: {len(raw)} bytes (the chosen file: {CHOSEN_BYTES})", "it is not UTF-8 text"]
    body = [x for x in lines if x and not x.startswith("#")]
    keys = {tuple(x.split("|", 2)[:2]) for x in body if re.fullmatch(r"[0-9]+\|[0-9]+\|.+", x)}
    ends = "Windows (CRLF)" if raw.count(b"\r\n") == raw.count(b"\n") > 0 else "plain (LF)" if b"\r" not in raw else "mixed"
    return [f"size: {len(raw)} bytes (the chosen file: {CHOSEN_BYTES})",
            f"lines written SURAH|AYAH|TEXT: {len(keys)} different verses in {len(body)} lines (the chosen file: {VERSES})",
            f"line ends: {ends} (the chosen file: plain, LF)",
            "the publisher's notice: " + ("present" if any(x.startswith("#") and "Tanzil" in x for x in lines) else "missing")]


def place(raw: bytes, root: Optional[pathlib.Path] = None, chosen: str = CHOSEN_SHA256,
          verses: int = VERSES) -> Tuple[str, str]:
    """(where, sha256) once the file is in the tree, pinned in both places and read back by the gate."""
    root = pathlib.Path(root or ROOT)
    sha = verify(raw, chosen, verses)
    src, scan = root / "docs" / "SOURCES.json", root / SCAN
    had_src, had_scan = src.read_bytes(), scan.read_bytes()
    #  G167 review 1 - a Windows checkout gives the two registers CRLF line ends: read either, write back the same
    ends = {p: b"\r\n" if b"\r\n" in had else b"\n" for p, had in ((src, had_src), (scan, had_scan))}
    text = had_scan.decode("utf-8").replace("\r\n", "\n")
    doc = json.loads(had_src.decode("utf-8"))
    row = next(r for r in doc["rows"] if r.get("id") == ROW)
    if row.get("dataset_pins") != {} or text.count(NO_PINS) != 1:
        raise Refused(PINNED)
    to = root / PLACE
    if to.exists():
        raise Refused(PINNED)
    row["dataset_pins"] = {PLACE: sha}
    new_src = json.dumps(doc, ensure_ascii=False, indent=1) + ("\n" if had_src.endswith(b"\n") else "")
    pins: Dict[str, str] = {PLACE: sha}
    to.parent.mkdir(parents=True, exist_ok=True)
    try:
        to.write_bytes(raw)
        src.write_bytes(new_src.encode("utf-8").replace(b"\n", ends[src]))
        new_scan = text.replace(NO_PINS, f"DATASET_PINS: Dict[str, str] = {json.dumps(pins)}\n")
        scan.write_bytes(new_scan.encode("utf-8").replace(b"\n", ends[scan]))
        got = _gate().dataset(root=root)
        if got is None or len(got) != verses:
            raise Refused(NOT_SHAPED)
    except BaseException:
        src.write_bytes(had_src)                        # all or nothing: the tree is as it was
        scan.write_bytes(had_scan)
        to.unlink(missing_ok=True)
        raise
    return PLACE, sha


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    only = argv[:1] == ["--check"]
    if len(argv) != (2 if only else 1) or argv[-1].startswith("-"):
        print("usage: python scripts/pin_quran_text.py [--check] FILE")
        return 2
    try:
        raw = pathlib.Path(argv[-1]).read_bytes()
        if only:
            verify(raw)
            print("this is the file the Owner chose, whole; nothing was written")
            return 0
        where, sha = place(raw)
    except (OSError, Refused) as e:
        print(e if isinstance(e, Refused) else "refused: the file could not be read; nothing was written")
        if str(e) == NOT_CHOSEN:
            print("\n".join("  " + x for x in seen(raw)))
        return 2
    print(f"written unchanged to {where} and pinned ({sha}). Now run the gate's guard, test_w1956_, and the content scan.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
