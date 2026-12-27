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
W1970 (F01): each phrase of Arabic words carrying marks, typed or built in code (chr(), String.fromCharCode, \\u
escapes), is put in one of three classes, by how it came to be in the file and never by what it says, since whether a
run is Quran text is a scholar's to say, not this scan's or any tester's or AI's:
  - A VERIFIED-DATASET QUOTE: its bytes are found, whole words, in a licensed dataset file in the tree, each such file
    pinned by its sha256 (DATASET_PINS). G187: outside that file such a quote is a finding, and so are five of a verse's
    words, or twenty of its letters, in a row with their marks left off or changed (bare_quote); fewer are not seen;
  - CHR()-BUILT TEST LETTERS: built from code points in a test file, of plain abjad letters and the ordinary vowel marks
    only (no Quranic annotation mark), as the rule for test Arabic says;
  - UNCLASSIFIED: anything else, HELD for a scholar's reading when docs/ARABIC_RUNS_HELD.json holds it for that path (by
    each phrase's sha256 and count, never its text), and otherwise NEW: a new unclassified run fails the scan.
A path on ALLOWED is said with why, and is not a finding. Skipped: node_modules, .git, virtual environments, caches,
and docs/fidelity_runs/ (never opened). Nothing is written, and nothing is fetched.

    python scripts/quran_content_scan.py        # ok, or each finding by path and kind; each held path flagged
"""
from __future__ import annotations

import functools
import hashlib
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
#  review 2 (W1970): a run is marked by ANY vowel, Quranic or annotation mark: the small high signs U+0610-061A,
#  fathatan to sukun and the marks after it to U+065F (maddah, hamza above and below), the superscript alif, the small
#  high signs U+06D6-06ED, and extended-A's Quranic marks U+08D3-08FF (but its end-of-ayah sign), over the letters of
#  the Arabic block, its supplement and extended-A. W1724's narrower set counted a run whose only marks were maddah or
#  hamza signs nowhere, so such runs were held for no one
#  W1957 (merge pass 2; W1956 review 1), changed on purpose 2026-12-05: Arabic Extended-B (U+0870-U+089F) is read as
#  letters too, and its Qur'anic annotation marks (U+0898-U+089F) as marks, as the religious gates' widened pattern reads
#  them (composed_text.ARABIC_SCRIPT_RANGES); the held list was re-rendered with them
_LETTERS = "\u0600-\u06ff\u0750-\u077f\u0870-\u08ff"
_MARKS = "\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0898-\u089f\u08d3-\u08e1\u08e3-\u08ff"
_ARABIC_MARKED = re.compile("[" + _LETTERS + "]+[" + _MARKS + "]+[" + _LETTERS + "]*")
#  W1970 (F01) - a phrase: Arabic words with only spaces between them; it is classified when one of its words is marked
_PHRASE = re.compile("[" + _LETTERS + "]+(?:[ \u00a0]+[" + _LETTERS + "]+)*")
_EDGE = "[" + _LETTERS + "]"
#  review 2 (W1970): a path is printed and written with each Arabic character of its name made "?" (shown), so a file
#  named in Arabic script prints nothing Arabic; such a name is a finding, and its runs are held nowhere
_NAME_ARABIC = re.compile("[\u0600-\u06ff\u0750-\u077f\u0870-\u08ff\ufb50-\ufdff\ufe70-\ufefe\U00010ec0-\U00010eff"
                          "\U0001ee00-\U0001eeff]")
SELF = "scripts/quran_content_scan.py"
#  the plain abjad letters (alif to ghayn, the 28 of the alphabet) and the ordinary vowel marks (fathatan to sukun):
#  test Arabic is made of these only, built from code points; a Quranic annotation mark is never a test letter
ABJAD = frozenset(map(chr, (0x627, 0x628, 0x62A, 0x62B, 0x62C, 0x62D, 0x62E, 0x62F, 0x630, 0x631, 0x632, 0x633, 0x634,
                            0x635, 0x636, 0x637, 0x638, 0x639, 0x63A, 0x641, 0x642, 0x643, 0x644, 0x645, 0x646, 0x647,
                            0x648, 0x64A)))
VOWELS = frozenset(map(chr, range(0x64B, 0x653)))
#  code points written in code: chr(0x628), chr(1576), \\u0628, \\u{628}, String.fromCharCode(0x628, ...), and a
#  "".join(chr(c) for c in (0x628, ...)) over a written tuple or list
CODE = (".py", ".ts", ".tsx", ".js", ".mjs", ".json")
_CP = r"(?:0[xX][0-9a-fA-F]+|\d+)"
_JOINED = re.compile(r"chr\(\s*(\w+)\s*\)\s+for\s+\1\s+in\s*[(\[]\s*(" + _CP + r"(?:\s*,\s*" + _CP + r")*)\s*,?\s*[)\]]")
_FROM = re.compile(r"String\.fromCharCode\(\s*(" + _CP + r"(?:\s*,\s*" + _CP + r")*)\s*\)")
_CHR = re.compile(r"\bchr\(\s*(" + _CP + r")\s*\)")
_ESC = re.compile(r"\\u\{([0-9a-fA-F]{1,6})\}|\\u([0-9a-fA-F]{4})|\\U([0-9a-fA-F]{8})")
#  review 1 (W1970): a letter by its name (\\N{...}), a numeric character reference (&#x628; or &#1576;) and a
#  map(chr, [...]) over a written list are read too, so a run written those ways is not unseen
_NAMED = re.compile(r"\\N\{([A-Z][A-Z0-9 -]*)\}")
_ENTITY = re.compile(r"&#[xX]([0-9a-fA-F]{1,6});|&#(\d{1,7});")
_MAPPED = re.compile(r"map\(\s*chr\s*,\s*[(\[]\s*(" + _CP + r"(?:\s*,\s*" + _CP + r")*)\s*,?\s*[)\]]\s*\)")
#  review 1 (W1970): every Arabic block (the supplement, extended-A with its Quranic marks, the presentation forms),
#  so a built run that touches a letter or mark outside the plain block is not taken for test letters
#  W1957 (merge pass 2): and Extended-B and the astral Arabic blocks, so a built run touching them is not test letters
_ANY_ARABIC = re.compile("[\u0600-\u06ff\u0750-\u077f\u0870-\u08ff\ufb50-\ufdff\ufe70-\ufefe\U00010e60-\U00010e7f"
                         "\U00010ec0-\U00010eff\U0001ec70-\U0001ecbf\U0001ed00-\U0001ed4f\U0001ee00-\U0001eeff]")
_WIDE = re.compile("[\u0600-\u06ff\u0750-\u077f\u0870-\u08ff\ufb50-\ufdff\ufe70-\ufefe]+(?:[ \u00a0]+"
                   "[\u0600-\u06ff\u0750-\u077f\u0870-\u08ff\ufb50-\ufdff\ufe70-\ufefe]+)*")
#  review 1 (W1970): glue is read between letters of every Arabic block, so a built mark outside the plain block
#  joins its run (and the run is then not plain letters) instead of cutting it in two
_GLUE = re.compile("(?<=[\u0600-\u06ff\u0750-\u077f\u0870-\u08ff\ufb50-\ufdff\ufe70-\ufefe])(?:\\s*[\"']?\\s*\\+\\s*[\"']?\\s*|[\"']\\s*[\"']|\\s*,\\s*)(?=[\u0600-\u06ff\u0750-\u077f\u0870-\u08ff\ufb50-\ufdff\ufe70-\ufefe])")
_GLUE_SPACE = re.compile("(?<=[\u0600-\u06ff\u0750-\u077f\u0870-\u08ff\ufb50-\ufdff\ufe70-\ufefe])\\s*[\"']?\\s*\\+\\s*[\"'] [\"']\\s*\\+\\s*[\"']?\\s*(?=[\u0600-\u06ff\u0750-\u077f\u0870-\u08ff\ufb50-\ufdff\ufe70-\ufefe])")
_TEST_FILE = re.compile(r"(?:^|/)(?:integration_tests|tests?)/|(?:^|/)test_[^/]*\.py$|_test\.py$|\.test\.[jt]sx?$")
HELD = "docs/ARABIC_RUNS_HELD.json"
HELD_FOR = ("a scholar's reading: whether the run is Quran text, a name or an interface word is a scholar's to say, "
            "not a scan's, a tester's or an AI's; the register row titled \"The Arabic runs the content scan holds "
            "unclassified wait for a scholar's reading\" carries it")
#  W1970 (F01) - the licensed dataset's files in the tree, each by its sha256, pinned when the dataset is entered with
#  its register row (DATASET_ROW). G187: the Owner's file is pinned. A run already held for a scholar's reading stays held
#  even where the file has the same letters and marks: one word found in the text is no quote of it, and which it is stays
#  a scholar's to say
DATASET_ROW = "tanzil-text-licence"
DATASET_PINS: Dict[str, str] = {"docs/quran/tanzil-uthmani-v1.1.txt": "7f30c647331a61100ebf24a80507dc0fcdd9f2df97f1312b5b2dfcb982a7f326"}
QUOTED_OUTSIDE = ("{n} run(s) of the pinned Quran text written outside its file: no scholar has confirmed it, so it is named by "
                  "its numbers and read from the file, never typed or copied")
BARE_QUOTED = ("words of the pinned Quran text without its marks, or with others, written outside its file: a verse is named by "
               "its numbers and read from the file, never typed or copied")
CLASSES = ("dataset", "dataset quote", "test letters", "held", "new")
#  paths that name the keys or the addresses and hold no saved answer, each with why
ALLOWED: Dict[str, str] = {
    "agentic_core/religious_domain/quran_foundation.py": "the reading module: it builds the content addresses and "
                                                         "reads the answer's keys for the request that asked",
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
    #  review 2 (W1970): tracked files and files not yet added that git does not ignore, so a run a round writes into a
    #  new file is seen in the round's own run (the chain runs the tests before anything is staged)
    r = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=root,
                       capture_output=True, timeout=120)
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


def _cp(x: str) -> str:
    n = int(x, 16) if x.lower().startswith("0x") else int(x)
    return chr(n) if 0 <= n <= 0x10FFFF else ""


def _named(m) -> str:
    import unicodedata
    try:
        return unicodedata.lookup(m.group(1))
    except KeyError:
        return m.group(0)


def entities(text: str) -> str:
    """Review 1 (W1970): numeric character references made into the letters they name (any file)."""
    return _ENTITY.sub(lambda m: _cp("0x" + m.group(1)) if m.group(1) else _cp(m.group(2)), text)


@functools.lru_cache(maxsize=4)          # a file's text is read twice, by classify and by bare_quote
def built(text: str, escapes: bool = True) -> str:
    """W1970 (F01) - the text with code points written in code made into the letters they build: a joined tuple of
    code points, String.fromCharCode, chr() and \\u escapes, then the glue between two built letters (a +, the quotes
    around it, a comma) taken away, and a + " " + between them made one space. Review 1 (W1970): with escapes=False
    only the code points passed to chr() or String.fromCharCode are made letters (an escape is how a JSON capture or
    a pasted string carries typed text, so it never makes test letters)."""
    t = _MAPPED.sub(lambda m: "".join(_cp(x) for x in re.split(r"\s*,\s*", m.group(1).strip())), text)
    t = _JOINED.sub(lambda m: "".join(_cp(x) for x in re.split(r"\s*,\s*", m.group(2).strip())), t)
    t = _FROM.sub(lambda m: "".join(_cp(x) for x in re.split(r"\s*,\s*", m.group(1).strip())), t)
    t = _CHR.sub(lambda m: _cp(m.group(1)), t)
    if escapes:
        t = _ESC.sub(lambda m: _cp("0x" + (m.group(1) or m.group(2) or m.group(3))), t)
        t = entities(_NAMED.sub(_named, t))
    for _ in range(3):
        t = _GLUE_SPACE.sub(" ", t)
        t = _GLUE.sub("", t)
    return t


def phrases(text: str) -> List[str]:
    """The phrases of Arabic words in the text of which at least one word carries a vowel or Quranic mark."""
    return [m.group(0) for m in _PHRASE.finditer(text) if _ARABIC_MARKED.search(m.group(0))]


def run_id(phrase: str) -> str:
    """A phrase's id in the held list: the sha256 of its UTF-8 bytes (its text is never written or printed)."""
    return hashlib.sha256(phrase.encode("utf-8")).hexdigest()


def bare_quote(rel: str, text: str, held: Dict[str, int]) -> bool:
    """G187 (the join) - whether a file holds five of a verse's words, or twenty of its letters, in a row, whatever its marks,
    typed or built in code: phrases() sees marked runs only, so a verse typed without marks was not seen. The comparison is
    the priced door's own (economy/not_for_sale.py). Phrases already held for a scholar are left out, each by its id."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from agentic_core.economy import not_for_sale as nfs
    whole, _unread = nfs._pinned_verses()
    if whole is None:
        return False
    code = rel.lower().endswith(CODE) and rel != SELF
    for body in {text, built(text) if code else (text if rel == SELF else entities(text))}:
        for piece in _PHRASE.sub(lambda m: "\x00" if run_id(m.group(0)) in held else m.group(0), body).split("\x00"):
            if not _ANY_ARABIC.search(piece):
                continue
            words = nfs._bare(piece)
            if nfs._in_whole(whole, {tuple(r) for r in nfs._runs(words, nfs.SOURCE_TEXT_WORDS)},
                             set(nfs._runs("".join(words), nfs.SOURCE_TEXT_LETTERS))):
                return True
    return False


def test_letters(phrase: str) -> bool:
    """Plain abjad letters and the ordinary vowel marks only (and spaces between words)."""
    return all(c in ABJAD or c in VOWELS or c in " \u00a0" for c in phrase)


def held_list(root: pathlib.Path) -> Dict[str, Dict[str, int]]:
    """The unclassified runs held for a scholar's reading, by path: each phrase's id and how many times it is there."""
    p = pathlib.Path(root) / HELD
    if not p.is_file():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    return {rel: dict(e.get("runs") or {}) for rel, e in (d.get("paths") or {}).items()}


def shown(rel: str) -> str:
    """Review 2 (W1970): a path as the scan prints or writes it, each Arabic character of its name made "?"."""
    return _NAME_ARABIC.sub("?", str(rel))


def held_document(res: Dict[str, object]) -> str:
    """docs/ARABIC_RUNS_HELD.json as a scan's result holds it: every unclassified run (held or new), by path, by id and
    count. Rendered, never hand-edited; a run is added only by a round that says why in its notes, for a scholar."""
    paths = {}
    for rel, ids in sorted(dict(res.get("arabic_unclassified") or {}).items()):
        paths[shown(rel)] = {"runs": dict(sorted(ids.items())), "count": sum(ids.values()),
                             "held_for": "a scholar's reading"}
    d = {"about": ("W1970 (F01): the Arabic runs with vowel or Quranic marks in tracked files that no rule classifies "
                   "as a verified-dataset quote or as chr()-built test letters, held for " + HELD_FOR + ". Each run is "
                   "its sha256 and count, never its text; scripts/quran_content_scan.py fails on a run not held here. "
                   "Nothing here says a run is or is not Quran text."),
         "paths": paths}
    return json.dumps(d, indent=1, ensure_ascii=False) + "\n"


def classify(rel: str, text: str, datasets: Dict[str, str], held: Dict[str, int]) -> Dict[str, Dict[str, int]]:
    """W1970 (F01) - each marked phrase in a file, typed or built in code, in its class: {class: {run id: count}}.
    By how the run came to be here, never by what it says."""
    typed = phrases(text)
    made: List[str] = []
    #  review 1 (W1970): test letters only from code points passed to chr() or String.fromCharCode, with every typed
    #  Arabic character taken out first (typed letters with built marks are not built), read across every Arabic
    #  block (a built run touching an extended or Quranic mark is not plain letters)
    pool: List[str] = []
    #  review 2 (W1970): the scan's own file is read as typed only (its patterns are written with escapes, which would
    #  build runs), never skipped, so a run typed into it is not unseen
    code = rel.lower().endswith(CODE) and rel != SELF
    if code:
        pool = [m.group(0) for m in _WIDE.finditer(built(_ANY_ARABIC.sub("\x00", text), escapes=False))]
    left = list(typed)
    for ph in phrases(built(text) if code else (text if rel == SELF else entities(text))):
        if ph in left:
            left.remove(ph)
        else:
            made.append(ph)
    out: Dict[str, Dict[str, int]] = {}
    room = dict(held)

    def put(cls: str, ph: str) -> None:
        rid = run_id(ph)
        out.setdefault(cls, {})
        out[cls][rid] = out[cls].get(rid, 0) + 1

    if rel in datasets:
        for ph in typed:
            put("dataset", ph)
        return out
    for ph, is_built in [(x, False) for x in typed] + [(x, True) for x in made]:
        if room.get(run_id(ph), 0) <= 0 and any(re.compile("(?<!" + _EDGE + ")" + re.escape(ph) + "(?!" + _EDGE + ")").search(d) for d in datasets.values()):
            put("dataset quote", ph)
        elif is_built and _TEST_FILE.search(rel) and test_letters(ph) and ph in pool:
            pool.remove(ph)
            put("test letters", ph)
        elif room.get(run_id(ph), 0) > 0:
            room[run_id(ph)] -= 1
            put("held", ph)
        else:
            put("new", ph)
    return out


def scan(root: Optional[pathlib.Path] = None, files: Optional[List[str]] = None, skip: Iterable[str] = SKIP,
         allowed: Optional[Dict[str, str]] = None, held: Optional[Dict[str, Dict[str, int]]] = None,
         dataset: Optional[Dict[str, str]] = None) -> Dict[str, object]:
    root = pathlib.Path(root or ROOT)
    allowed = ALLOWED if allowed is None else allowed
    #  W1970 (F01): the held list (the tree's, unless given) and the dataset's pinned files, read when their bytes match
    held = held_list(root) if held is None else held
    pins = DATASET_PINS if dataset is None else dataset
    datasets: Dict[str, str] = {}
    for rel, sha in pins.items():
        p = root / rel
        if p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == sha:
            datasets[rel] = p.read_bytes().decode("utf-8")
    classes: Dict[str, Dict[str, int]] = {}
    unclassified: Dict[str, Dict[str, int]] = {}
    new_runs: Dict[str, int] = {}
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
        if shown(rel) != rel:
            findings.append({"path": rel, "kind": "a file name in Arabic script (not printed)"})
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
            raw = p.read_bytes()
            #  review 2 (W1970): a UTF-16 file (by its byte-order mark) is read too, so a run saved so is not unseen
            text = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8")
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
        #  review 2 (W1970): every file is classified, the scan's own read as typed only (classify)
        got = classify(rel, text, datasets, held.get(rel) or {})
        if got:
            classes[rel] = {c: sum(got[c].values()) for c in CLASSES if c in got}
        left = {}
        for c in ("held", "new"):
            for rid, k in (got.get(c) or {}).items():
                left[rid] = left.get(rid, 0) + k
        if left:
            unclassified[rel] = left
        #  G187 review 1 - pinning the file made every quote of it pass in any file, a page's source included, where a
        #  visitor reads it. No scholar has confirmed the text, so a typed quote outside the pinned file is a finding
        if dataset is None and got.get("dataset quote"):
            findings.append({"path": rel, "kind": QUOTED_OUTSIDE.format(n=sum(got["dataset quote"].values()))})
        elif dataset is None and rel not in datasets and datasets and bare_quote(rel, text, held.get(rel) or {}):
            findings.append({"path": rel, "kind": BARE_QUOTED})
        if got.get("new"):
            new_runs[rel] = sum(got["new"].values())
        if not said:
            continue
        if rel in allowed:
            allowed_seen[rel] = allowed[rel]
            continue
        findings.append({"path": rel, "kind": "; ".join(said)})
    stale = sorted(rel for rel in held if rel not in unclassified)
    return {"examined": examined, "findings": findings, "allowed": allowed_seen, "arabic_marked_runs": arabic,
            "arabic_classes": classes, "arabic_unclassified": unclassified, "arabic_new": new_runs,
            "arabic_held_gone": stale}


def main(argv=None) -> int:
    res = scan()
    print(f"examined {res['examined']} file(s); {len(res['allowed'])} allowed path(s) name the keys or addresses")
    for rel, why in sorted(res["allowed"].items()):
        print(f"  allowed: {rel} - {why}")
    print(f"  Arabic-script runs with vowel or Quranic marks in {len(res['arabic_marked_runs'])} file(s) (counted, "
          f"not printed)")
    #  W1970 (F01): each class counted; each held path flagged for the scholar; a new unclassified run fails
    total = {c: sum(v.get(c, 0) for v in res["arabic_classes"].values()) for c in CLASSES}
    print("  marked phrases, typed or built in code, by class: " + "; ".join(f"{c} {total[c]}" for c in CLASSES)
          + " (classified by how they came to be in the file, never by what they say)")
    if not DATASET_PINS:
        print("  no licensed dataset is pinned in the tree, so no run is a verified-dataset quote")
    for rel in sorted(p for p, v in res["arabic_classes"].items() if v.get("held")):
        print(f"  HELD for a scholar's reading: {shown(rel)} - {res['arabic_classes'][rel]['held']} unclassified run(s)")
    for rel in res["arabic_held_gone"]:
        print(f"  held, no longer in the file: {shown(rel)} (the held list is re-rendered by the round that took it out)")
    bad = bool(res["findings"])
    for f in res["findings"]:
        print(f"  FOUND: {shown(f['path'])} - {f['kind']}")
    for rel, k in sorted(res["arabic_new"].items()):
        bad = True
        print(f"  FOUND: {shown(rel)} - {k} NEW unclassified Arabic run(s) with marks, held nowhere: build test Arabic from "
              f"plain abjad letters with chr(), name a verse by its numbers, or hold the run for a scholar ({HELD})")
    if bad:
        return 1
    print("ok: no saved answer, audio file, Mushaf font or image, or content address outside the allowed paths, and no "
          "new unclassified Arabic run")
    return 0


if __name__ == "__main__":
    sys.exit(main())
