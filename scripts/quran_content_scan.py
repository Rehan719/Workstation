"""W1724 (FU-1908, P5.17) - DOES THE REPOSITORY HOLD ANY OF THE QURAN FOUNDATION'S CONTENT?

The foundation's developer terms (docs/SOURCES.json, row quran-foundation-developer-terms, read whole by the Owner on
2026-11-22) forbid redistributing the content, a public repository included. This scan reads every file it is given
(by default every tracked file, `git ls-files`) and reports, by path only - it never prints what a file holds:
  - SAVED ANSWERS: a JSON file shaped like an answer of the foundation's APIs (a verse with verse_key and its words
    or text_uthmani, recitation audio with audio_file or audio_files and timestamps or segments, chapter recitations,
    a translation or tafsir answer with a resource id, reflections, a chapter's metadata), and any other file that
    carries those keys as a saved answer would;
  - CONTENT ADDRESSES: an address on a host the register's row names, or the older public API's content path;
  - AUDIO, FONTS AND PAGE IMAGES: an audio file, or a Mushaf font or page image by its name;
  - ARABIC-SCRIPT RUNS: runs of Arabic letters carrying vowel or Quranic marks, counted by path (reported, not judged:
    which of them is scripture is a reader's to say).
A path on ALLOWED is said with why, and is not a finding. Skipped: node_modules, .git, virtual environments, caches,
and docs/fidelity_runs/ (never opened). Nothing is written, and nothing is fetched.

    python scripts/quran_content_scan.py        # ok, or each finding by path and kind
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys
from typing import Dict, Iterable, List, Optional

ROOT = pathlib.Path(__file__).resolve().parents[1]
ROW = "quran-foundation-developer-terms"
SKIP = ("node_modules/", ".git/", ".venv/", "venv/", "__pycache__/", ".pytest_cache/", ".mypy_cache/",
        "docs/fidelity_runs/")
#  the shapes of a saved answer: each a set of keys that, found together in one object, is an answer of the
#  foundation's APIs (a key alone, such as a surah's Arabic name, is not: the platform's own answers carry some)
SHAPES = (
    ("a verse with its words", {"verse_key", "words"}),
    ("a verse with its page and juz", {"verse_key", "juz_number"}),
    ("a verse's Uthmani text", {"text_uthmani"}),
    ("recitation audio", {"audio_file"}),
    ("recitation audio", {"audio_files"}),
    ("chapter recitations", {"chapter_recitations"}),
    ("word or verse timings", {"verse_key", "timestamps"}),
    ("word or verse timings", {"verse_key", "segments"}),
    ("a translation or tafsir with its resource id", {"resource_id", "text"}),
    ("a chapter's metadata", {"name_arabic", "name_complex"}),
    ("a chapter's metadata", {"name_arabic", "bismillah_pre"}),
    ("reflections on a verse", {"reflections", "verse_key"}),
)
KEYS = tuple(sorted({k for _n, ks in SHAPES for k in ks}))
_KEYED = re.compile(r'"(' + "|".join(KEYS) + r')"\s*:')
AUDIO = (".mp3", ".ogg", ".opus", ".m4a", ".wav", ".flac", ".aac")
FONTS = (".ttf", ".otf", ".woff", ".woff2")
IMAGES = (".png", ".jpg", ".jpeg", ".webp", ".svg")
_MUSHAF = re.compile(r"mushaf|uthmani|madina|kfgqpc|hafs|quran|surah|ayah|juz", re.I)
OLDER_API = "api.quran.com/api/v4"
#  written with escapes, so this file holds no Arabic letter or mark of its own
_ARABIC_MARKED = re.compile("[\u0600-\u06ff]+[\u064b-\u0652\u0670\u06d6-\u06ed]+[\u0600-\u06ff\u064b-\u0652]*")
#  paths that name the keys or the addresses and hold no saved answer, each with why
ALLOWED: Dict[str, str] = {
    "agentic_core/religious_domain/quran_foundation.py": "the reading module: it builds the content addresses and "
                                                         "reads the answer's keys for the request that asked",
    "agentic_core/orchestration/symbiosis/connectors.py": "the dormant connector (the older public API), which no "
                                                          "route reaches (test_w1698's reactor pin; a low row)",
    "integration_tests/test_mvp_spine.py": "the suite: W704's and W717's made-up stand-ins for a stubbed network, and "
                                           "this scan's own planted shapes, none of them the foundation's content",
    "docs/SOURCES.json": "the register of sources: the row names its hosts, as the register's contract requires",
    "scripts/quran_content_scan.py": "this scan: the keys and the address it looks for",
    "_archive/docs/archive/CLAUDE_CODE_PROMPT.md": "an archived prompt naming the older API's address in prose",
    "_archive/docs/archive/WORKSTATION_TRANSFORMATION_PLAN.md": "an archived plan naming the API's address and a key "
                                                                "in prose",
}


def hosts() -> List[str]:
    rows = json.loads((ROOT / "docs" / "SOURCES.json").read_text(encoding="utf-8"))["rows"]
    return list(next(r for r in rows if r.get("id") == ROW).get("hosts") or [])


def tracked(root: pathlib.Path) -> List[str]:
    r = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, timeout=120)
    if r.returncode == 0 and r.stdout:
        return [p for p in r.stdout.decode("utf-8", "replace").split("\0") if p]
    return [str(p.relative_to(root)).replace("\\", "/") for p in root.rglob("*") if p.is_file()]


def _skipped(rel: str, skip: Iterable[str]) -> bool:
    return any(rel.startswith(s) or ("/" + s) in ("/" + rel) for s in skip)


def _shapes(keys: set) -> List[str]:
    return sorted({name for name, ks in SHAPES if ks <= keys})


def _saved_answer(text: str) -> Optional[str]:
    """The shapes of a saved answer the text holds: each object of a JSON file, or, for any other file, the keys a
    saved answer carries written as a JSON object's keys anywhere in it."""
    try:
        d = json.loads(text)
    except ValueError:
        d = None
    found: set = set()
    if d is not None:
        def walk(x) -> None:
            if isinstance(x, dict):
                found.update(_shapes(set(x)))
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x[:200]:
                    walk(v)
        walk(d)
    else:
        found.update(_shapes(set(_KEYED.findall(text))))
    return ("a saved answer's shape: " + ", ".join(sorted(found))) if found else None


def scan(root: Optional[pathlib.Path] = None, files: Optional[List[str]] = None, skip: Iterable[str] = SKIP,
         allowed: Optional[Dict[str, str]] = None) -> Dict[str, object]:
    root = pathlib.Path(root or ROOT)
    allowed = ALLOWED if allowed is None else allowed
    addr = [h for h in hosts()] + [OLDER_API]
    findings: List[Dict[str, str]] = []
    allowed_seen: Dict[str, str] = {}
    arabic: Dict[str, int] = {}
    paths = files if files is not None else tracked(root)
    examined = 0
    for rel in paths:
        if _skipped(rel, skip):
            continue
        p = root / rel
        if not p.is_file():
            continue
        examined += 1
        low = rel.lower()
        name = low.rsplit("/", 1)[-1]
        if low.endswith(AUDIO):
            findings.append({"path": rel, "kind": "audio file"})
            continue
        if low.endswith(FONTS + IMAGES) and _MUSHAF.search(name):
            findings.append({"path": rel, "kind": "a Mushaf font or page image, by its name"})
            continue
        try:
            if p.stat().st_size > 20_000_000:
                continue
            text = p.read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        said = []
        shape = _saved_answer(text) if (low.endswith(".json") or _KEYED.search(text)) else None
        if shape:
            said.append(shape)
        if any(h in text for h in addr):
            said.append("a content address")
        n = len(_ARABIC_MARKED.findall(text))
        if n:
            arabic[rel] = n
        if not said:
            continue
        if rel in allowed:
            allowed_seen[rel] = allowed[rel]
            continue
        findings.append({"path": rel, "kind": "; ".join(said)})
    return {"examined": examined, "findings": findings, "allowed": allowed_seen, "arabic_marked_runs": arabic}


def main(argv=None) -> int:
    res = scan()
    print(f"examined {res['examined']} file(s); {len(res['allowed'])} allowed path(s) name the keys or addresses")
    for rel, why in sorted(res["allowed"].items()):
        print(f"  allowed: {rel} - {why}")
    print(f"  Arabic-script runs with vowel or Quranic marks in {len(res['arabic_marked_runs'])} file(s) (counted, "
          f"not printed)")
    if res["findings"]:
        for f in res["findings"]:
            print(f"  FOUND: {f['path']} - {f['kind']}")
        return 1
    print("ok: no saved answer, audio file, Mushaf font or image, or content address outside the allowed paths")
    return 0


if __name__ == "__main__":
    sys.exit(main())
