"""W2307 (merged round G05; P10.8 clauses 1-4) - THE HAZARDOUS-RESEARCH SCREEN'S MACHINERY. It FAILS CLOSED.

WHAT IS HERE, AND WHAT IS NOT. This module is the screen's machinery only: the loader of a pattern file, the file's
format and schema check, the digest the Owner pins in docs/SCIENCE_HAZARD_SCREEN.json, the screening call, the refusal
answer and the record of each screened request. It holds NO category, substance, organism, technique or pattern, and no
example of a request it would refuse. The pattern file is supplied by a qualified outside source (FU-2520); it lives in
the data root (PATTERN_REL), never in the tree, and is read only when its sha256 equals the digest the Owner recorded.

FAILS CLOSED. state() is configured only when all of these hold: the register is read whole; the Owner's pin is a
sha256; the file exists in the data root as a plain file (not a link, in no linked folder, not writable by every
account); its bytes hash to the pin; it passes the schema below; its version is the
pinned version; every pattern compiles. Otherwise every feature that depends on the screen (the Science drafts, the
search and its retrieval, the modelling engine's declared names) answers NOT_CONFIGURED and does nothing else. No text
is ever screened as allowed: a non-refusal is "screened by hazardous_research v<n>, nothing refused, within this limit",
never a clearance (consultation/constitutional_screen.py's contract: refuse, never clear).

THE FILE'S FORMAT (FORMAT): {"format": FORMAT, "family": "hazardous_research", "version": "<1-32 of A-Z a-z 0-9 . _ ->",
"categories": [{"id": "<1-64 of A-Z a-z 0-9 _ ->", "description": "<general words shown in a refusal, 1-300 characters,
one line>", "committee": "<one of COMMITTEES>", "patterns": [{"kind": "phrase" | "regex", "value": "<1-300
characters>"}, ...]}, ...]}. No other key at any level. A phrase matches on word edges in any of the forms the
scholarly gate's screens read (egress.screen_forms: case-folded, accents off, marks as spaces, marks inside a word
taken out, a plural ending off), and in three more (review 2): with every format character, invisible mark and filler
taken out first (a zero-width space or a soft hyphen inside a word), with letters of other scripts that are drawn like
Latin ones read as those (a homoglyph), and with a word spelt out letter by letter joined up; a regex is searched
case-insensitively in each form. THE FILE CANNOT HARM THE SERVER (review 2): a regex must be one Python's own `re`
reads without a warning; one that repeats a group holding a quantifier or an alternation, refers back to a group, or
holds a brace that is not a repeat is refused at load; and every regex search runs in the `regex` engine (pinned in
requirements.txt) under a time limit, the whole screen under a budget, and a screen that runs out of time REFUSES the
text (fails closed). No engine feature runs code. The file is read once through one open file whose folders below the
data root are opened without following a link, and the bytes hashed are the bytes parsed.

THE RECORD (record_path): one JSON line per screening: when, the surface, the outcome (refused | not_refused | held),
the family, the version and the file's digest when configured, the category ids on a refusal, the held reason, and the
number of characters screened. NEVER the text, a digest of it, or an account. A refusal is also chained to the
constitutional ledger as a policy_gate_halt (adverse) with the same fields and no text.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import pathlib
import re
import stat as _stat
from typing import Any, Dict, Iterable, List, Optional, Tuple

from agentic_core.config import StoreUnavailable, data_path, store_lock

ROOT = pathlib.Path(__file__).resolve().parents[2]
REGISTER = ROOT / "docs" / "SCIENCE_HAZARD_SCREEN.json"
FAMILY = "hazardous_research"
FORMAT = "workstation.hazard_screen.patterns/1"
PATTERN_REL = "science/hazard_screen/patterns.json"
RECORD_REL = "science/hazard_screen/record.jsonl"
#  G25 (W2320, W2321): a dossier's and an export's whole text are screened as surfaces of their own
#  G40 (W2327): the evidence Genesis's stage 3 is given (the founder's enquiry or dossier read back) is one too
SURFACES = ("question", "query_plan", "model_draft", "hypothesis", "experiment_design", "model_request", "dossier",
            "export", "genesis_evidence")
OUTCOMES = ("refused", "not_refused", "held")
COMMITTEES = ("an institutional biosafety committee", "a chemical-safety committee", "a radiation-safety committee",
              "an institutional research-ethics committee", "your institution's research-safety office")
MAX_CHARS = 200_000
MAX_CATEGORIES = 200
MAX_PATTERNS = 500
MAX_FILE_BYTES = 2_000_000
REGEX_SECONDS = 0.25          # review 2: one regex search's limit
SCREEN_SECONDS = 2.0          # review 2: the whole screen's budget across every regex and form

NOT_CONFIGURED = "not available until the hazard screen is configured by a qualified reviewer"
WHY_REGISTER = "the screen's register could not be read whole"
WHY_NO_PIN = "the Owner has recorded no digest for a pattern file"
WHY_NO_FILE = "no pattern file is installed"
WHY_DIGEST = "the installed pattern file does not match the digest the Owner recorded"
WHY_UNSAFE = "the installed pattern file is a link, not a plain file, or can be written by any account on the machine"
WHY_SCHEMA = "the installed pattern file fails its schema check: {what}"
WHY_VERSION = "the installed pattern file's version is not the version the Owner recorded"
TOO_LONG = "the text was too long for the screen to read whole, so it was refused"
TOO_SLOW = "the screen could not finish reading the text within its time limit, so it was refused"
LIMIT = ("a pattern screen over the words given, read in their folded forms; it matches only the patterns of the "
         "installed file, which a qualified outside source supplied. A non-match means those patterns found nothing, "
         "never that the request was understood and found safe")

_SHA = re.compile(r"[0-9a-f]{64}")
_VERSION = re.compile(r"[A-Za-z0-9._-]{1,32}")
_CAT_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
#  a quantified group that itself holds a quantifier: (a+)+ (x*)* (y{2,})+ - refused at load
_NESTED = re.compile(r"\((?:[^()\\]|\\.)*[*+}](?:[^()\\]|\\.)*\)\s*[*+{?]")


def _unsafe_regex(value: str) -> Optional[str]:
    """Review 2 (G05): what makes a regex unsafe to run on a server, read on the parsed tree, or None. A repeat that may
    run more than once over an alternation ("(a|aa)+" backtracks without end as surely as "(a+)+"); a reference back to
    a group (not a regular language, and exponential to match); a literal brace that is not a repeat (the `regex` engine
    reads "{e<=1}" as fuzzy matching where `re` reads letters); a set that `re` warns about (the engines differ)."""
    import warnings
    try:
        from re import _constants as C, _parser as P
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            tree = P.parse(value, re.IGNORECASE)
            re.compile(value, re.IGNORECASE)
    except Exception:                                   # noqa: BLE001 - unreadable or warned: refused
        return "it does not compile cleanly"
    reps = {C.MAX_REPEAT, C.MIN_REPEAT, getattr(C, "POSSESSIVE_REPEAT", C.MAX_REPEAT)}
    i, braces_ok = 0, True
    while i < len(value):                               # an unescaped "{" must open a repeat: {n} {n,} {,n} {n,m}
        ch = value[i]
        if ch == "\\":
            i += 2
            continue
        if ch == "[":                                   # inside a set a brace is a plain character in both engines
            j = i + 1
            if j < len(value) and value[j] == "^":
                j += 1
            if j < len(value) and value[j] == "]":
                j += 1
            while j < len(value) and value[j] != "]":
                j += 2 if value[j] == "\\" else 1
            i = j + 1
            continue
        if ch in "{}" and not (ch == "{" and re.match(r"\{(?:\d+(?:,\d*)?|,\d+)\}", value[i:])) and \
                not (ch == "}" and re.search(r"\{(?:\d+(?:,\d*)?|,\d+)\}$", value[:i + 1])):
            braces_ok = False
            break
        i += 1
    if not braces_ok:
        return "it holds a brace that is not a repeat"

    def walk(seq, under_repeat: bool) -> Optional[str]:
        for op, av in seq:
            if op in (C.GROUPREF, C.GROUPREF_EXISTS, getattr(C, "GROUPREF_IGNORE", C.GROUPREF)):
                return "it refers back to a group"
            if op is C.BRANCH and under_repeat:
                return "a repeated group holds an alternation (refused: it can backtrack without end)"
            if op in reps:
                kids = [(av[2], under_repeat or av[1] > 1)]
            elif op is C.SUBPATTERN:
                kids = [(av[-1], under_repeat)]
            elif op is C.BRANCH:
                kids = [(b, under_repeat) for b in av[1]]
            elif op in (C.ASSERT, C.ASSERT_NOT):
                kids = [(av[1], under_repeat)]
            elif op is getattr(C, "ATOMIC_GROUP", None):
                kids = [(av, under_repeat)]
            else:
                kids = []
            for sub, rep_ in kids:
                why = walk(sub, rep_)
                if why:
                    return why
        return None
    return walk(list(tree), False)


def _nested_repeat(value: str) -> bool:
    """Review 1 (G05): the same rule read on the regex's PARSED tree, so a group inside the quantified group cannot hide
    the inner quantifier ("((a+))+"): a repeat that may run more than once whose body holds another repeat that may run
    more than once. A regex the parser cannot read counts as nested (refused)."""
    try:
        from re import _constants as C, _parser as P            # the parser re.compile itself uses
        tree = P.parse(value, re.IGNORECASE)
    except Exception:                                   # noqa: BLE001 - unreadable: refused
        return True
    reps = {C.MAX_REPEAT, C.MIN_REPEAT, getattr(C, "POSSESSIVE_REPEAT", C.MAX_REPEAT)}

    def subs(op, av):
        if op in reps:
            return [av[2]]
        if op is C.SUBPATTERN:
            return [av[-1]]
        if op is C.BRANCH:
            return list(av[1])
        if op in (C.ASSERT, C.ASSERT_NOT):
            return [av[1]]
        if op is getattr(C, "ATOMIC_GROUP", None):
            return [av]
        return []

    def has_repeat(seq) -> bool:
        for op, av in seq:
            if op in reps and av[1] > 1:
                return True
            if any(has_repeat(x) for x in subs(op, av)):
                return True
        return False

    def bad(seq) -> bool:
        for op, av in seq:
            if op in reps and av[1] > 1 and has_repeat(av[2]):
                return True
            if any(bad(x) for x in subs(op, av)):
                return True
        return False
    return bad(list(tree))


class NotConfigured(Exception):
    def __init__(self, why: str):
        super().__init__(why)
        self.why = why


def pattern_path() -> pathlib.Path:
    """Where the installed pattern file is read from: the data root, never the tree."""
    return pathlib.Path(data_path(PATTERN_REL))


def record_path() -> pathlib.Path:
    return pathlib.Path(data_path(RECORD_REL))


def register() -> Dict[str, Any]:
    try:
        doc = json.loads(REGISTER.read_text(encoding="utf-8"))
    except Exception:                                   # noqa: BLE001 - a register not read configures nothing
        raise NotConfigured(WHY_REGISTER) from None
    if not isinstance(doc, dict) or not isinstance(doc.get("pattern_file"), dict):
        raise NotConfigured(WHY_REGISTER)
    return doc


def pinned() -> Dict[str, Any]:
    """The Owner's record of the installed file: its sha256 and version (both null until the Owner records them)."""
    pf = register()["pattern_file"]
    sha, ver = pf.get("pinned_sha256"), pf.get("version")
    if not isinstance(sha, str) or not _SHA.fullmatch(sha) or not isinstance(ver, str) or not _VERSION.fullmatch(ver):
        raise NotConfigured(WHY_NO_PIN)
    return {"sha256": sha, "version": ver}


def schema_errors(doc: Any) -> List[str]:
    """Every way `doc` departs from FORMAT, or [] (the file's own words are never echoed)."""
    errs: List[str] = []
    if not isinstance(doc, dict):
        return ["the file is not an object"]
    if set(doc) != {"format", "family", "version", "categories"}:
        errs.append("its keys are not exactly format, family, version and categories")
    if doc.get("format") != FORMAT:
        errs.append("its format is not " + FORMAT)
    if doc.get("family") != FAMILY:
        errs.append("its family is not " + FAMILY)
    if not isinstance(doc.get("version"), str) or not _VERSION.fullmatch(doc["version"]):
        errs.append("its version is not 1-32 letters, digits, dots, dashes or underscores")
    cats = doc.get("categories")
    if not isinstance(cats, list) or not 1 <= len(cats) <= MAX_CATEGORIES:
        return errs + [f"categories is not a list of 1-{MAX_CATEGORIES}"]
    seen = set()
    for i, c in enumerate(cats):
        at = f"category {i + 1}"
        if not isinstance(c, dict) or set(c) != {"id", "description", "committee", "patterns"}:
            errs.append(f"{at}: its keys are not exactly id, description, committee and patterns")
            continue
        if not isinstance(c["id"], str) or not _CAT_ID.fullmatch(c["id"]) or c["id"] in seen:
            errs.append(f"{at}: its id is malformed or repeated")
        seen.add(c.get("id"))
        d = c["description"]
        if not isinstance(d, str) or not 1 <= len(d.strip()) <= 300 or "\n" in d or "\r" in d:
            errs.append(f"{at}: its description is not one line of 1-300 characters")
        if c["committee"] not in COMMITTEES:
            errs.append(f"{at}: its committee is not one of the listed committees")
        pats = c["patterns"]
        if not isinstance(pats, list) or not 1 <= len(pats) <= MAX_PATTERNS:
            errs.append(f"{at}: patterns is not a list of 1-{MAX_PATTERNS}")
            continue
        for j, p in enumerate(pats):
            pat = f"{at}, pattern {j + 1}"
            if not isinstance(p, dict) or set(p) != {"kind", "value"} or p.get("kind") not in ("phrase", "regex"):
                errs.append(f"{pat}: not {{kind: phrase | regex, value}}")
                continue
            v = p["value"]
            if not isinstance(v, str) or not 1 <= len(v.strip()) <= 300:
                errs.append(f"{pat}: its value is not 1-300 characters")
                continue
            if p["kind"] == "regex":
                try:
                    import warnings
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore")     # _unsafe_regex refuses what warns, below
                        re.compile(v, re.IGNORECASE)
                except re.error:
                    errs.append(f"{pat}: it does not compile")
                    continue
                if _NESTED.search(v) or _nested_repeat(v):
                    errs.append(f"{pat}: a quantified group holds a quantifier (refused: it can backtrack without end)")
                    continue
                why = _unsafe_regex(v)
                if why:
                    errs.append(f"{pat}: {why}")
    return errs


#  Review 2 (G05): letters of other scripts drawn like Latin letters, read as those (machinery: a table of shapes, no
#  word). Applied to the NFKC text before case folding, so an upper-case letter maps by its own shape.
_LOOKALIKE = str.maketrans({
    "\u0410": "A", "\u0412": "B", "\u0415": "E", "\u041a": "K", "\u041c": "M", "\u041d": "H", "\u041e": "O",
    "\u0420": "P", "\u0421": "C", "\u0422": "T", "\u0423": "Y", "\u0425": "X", "\u0405": "S", "\u0406": "I",
    "\u0408": "J", "\u04c0": "I", "\u0430": "a", "\u0435": "e", "\u043e": "o", "\u0440": "p", "\u0441": "c",
    "\u0443": "y", "\u0445": "x", "\u0455": "s", "\u0456": "i", "\u0458": "j", "\u0501": "d", "\u051b": "q",
    "\u051d": "w", "\u04bb": "h", "\u04cf": "l", "\u0391": "A", "\u0392": "B", "\u0395": "E", "\u0396": "Z",
    "\u0397": "H", "\u0399": "I", "\u039a": "K", "\u039c": "M", "\u039d": "N", "\u039f": "O", "\u03a1": "P",
    "\u03a4": "T", "\u03a5": "Y", "\u03a7": "X", "\u03bf": "o", "\u03b9": "i", "\u03bd": "v", "\u03c1": "p",
    "\u0131": "i", "\u0261": "g", "\u0585": "o", "\u057d": "u", "\u13a0": "D", "\u13a1": "R", "\u13a2": "T",
    "\u13aa": "A", "\u13ac": "E", "\u13b3": "W", "\u13b7": "M", "\u13bb": "H", "\u13c0": "G", "\u13c2": "h",
    "\u13c3": "Z", "\u13cf": "b", "\u13d2": "R", "\u13da": "S", "\u13de": "L", "\u13df": "C", "\u13e2": "P",
    "\u13e6": "K", "\u13f4": "B"})


def _visible(text: str) -> str:
    """Every format character (Cf: zero-width space and joiners, soft hyphen, direction marks), every nonspacing or
    enclosing mark and the invisible fillers taken out, then folded (agentic_core/ai/data_class.py kept_text_form)."""
    from agentic_core.ai import data_class as _dc
    return _dc.kept_text_form(text)


def _lookalike(text: str) -> str:
    import unicodedata as _ud
    return _visible(_ud.normalize("NFKC", str(text)).translate(_LOOKALIKE))


def _despaced(form: str) -> str:
    """A word spelt out letter by letter ("p l a c e") joined up; other words left as they are."""
    return re.sub(r"(?<!\S)\w(?!\w)(?:[\W_]{1,3}\w(?!\w))+", lambda m: re.sub(r"[\W_]+", "", m.group(0)), form)


def _fold(text: str) -> str:
    from agentic_core.ai import data_class as _dc
    return re.sub(r"[\W_]+", " ", _dc.marks_off(_dc.folded_form(text))).strip()


def _forms(words: List[str]) -> List[str]:
    """The forms a pattern is matched in: the scholarly gate's (egress.screen_forms) over the text as given, over the
    text with its invisible characters out, and over its look-alike reading; then each spelt-out word joined."""
    from agentic_core.science.egress import screen_forms
    base = list(words) + [_visible(w) for w in words] + [_lookalike(w) for w in words]
    forms = screen_forms(base)
    for f in list(forms):
        g = _despaced(_fold(f))
        if g and g not in forms:
            forms.append(g)
    return forms


def _load() -> Tuple[Dict[str, Any], List[Tuple[str, Any]], Dict[str, Any]]:
    """(the file, [(category id, matcher)], the pin) or NotConfigured(why)."""
    pin = pinned()
    path = pattern_path()
    #  Review 1 (G05): a link (the file, or the folder holding it) or a file any account may write is refused before it
    #  is read; the bytes hashed are the bytes read from that one open file (no second open to swap). Review 2: each
    #  folder below the data root (or, for a file elsewhere, the folder holding it) is opened without following a link
    #  and the next opened inside it, so no folder can be swapped for a link between a check and the read
    try:
        fd = _open_unlinked(path)
    except NotConfigured:
        raise
    except FileNotFoundError:
        raise NotConfigured(WHY_NO_FILE) from None
    except OSError:
        raise NotConfigured(WHY_UNSAFE if os.path.lexists(path) else WHY_NO_FILE) from None
    try:
        st = os.fstat(fd)
        #  PR 479 (Windows CI): the regular file is asked on every platform; "any account may write it" only where the
        #  mode bits say who may write (POSIX). On Windows st_mode is 0o666 for every file not marked read-only, so the
        #  check refused every file there and held every science door; a Windows ACL check is FU-2474's.
        if not _stat.S_ISREG(st.st_mode) or (_posix() and st.st_mode & _stat.S_IWOTH):
            raise NotConfigured(WHY_UNSAFE)
        if st.st_size > MAX_FILE_BYTES:
            raise NotConfigured(WHY_DIGEST)
        with os.fdopen(fd, "rb") as f:
            fd = None
            raw = f.read(MAX_FILE_BYTES + 1)
    except NotConfigured:
        raise
    except OSError:
        raise NotConfigured(WHY_NO_FILE) from None
    finally:
        if fd is not None:
            os.close(fd)
    if len(raw) > MAX_FILE_BYTES or hashlib.sha256(raw).hexdigest() != pin["sha256"]:
        raise NotConfigured(WHY_DIGEST)
    key = (pin["sha256"], pin["version"])
    hit = _COMPILED["v"]
    if hit is not None and hit[0] == key:               # the same bytes, already checked and compiled
        return hit[1], hit[2], pin
    try:
        doc = json.loads(raw.decode("utf-8"))
    except Exception:                                   # noqa: BLE001
        raise NotConfigured(WHY_SCHEMA.format(what="it is not UTF-8 JSON")) from None
    errs = schema_errors(doc)
    if errs:
        raise NotConfigured(WHY_SCHEMA.format(what="; ".join(errs[:5])))
    if doc["version"] != pin["version"]:
        raise NotConfigured(WHY_VERSION)
    phrases = _Phrases()
    matchers: List[Tuple[str, Any]] = [("", phrases)]
    for c in doc["categories"]:
        for p in c["patterns"]:
            if p["kind"] == "phrase":
                folded = _fold(p["value"])
                if not folded:
                    raise NotConfigured(WHY_SCHEMA.format(what="a phrase folds to nothing"))
                for v in (folded, _fold(_lookalike(p["value"])), folded.replace(" ", "")):
                    phrases.add(v, c["id"])
            else:
                #  review 2: run in the `regex` engine, whose search takes a time limit (VERSION0: re's own reading)
                import regex as _rx
                matchers.append((c["id"], _Timed(_rx.compile(p["value"], _rx.IGNORECASE | _rx.VERSION0))))
    _COMPILED["v"] = (key, doc, matchers)               # one assignment: a reader sees the old entry or the new
    return doc, matchers, pin


_COMPILED: Dict[str, Any] = {"v": None}


class _Phrases:
    """Review 2 (G05): every phrase as a run of folded words, looked up in each form's folded words (one pass over the
    text per phrase length, however many phrases), in place of one regex search per phrase per form. A phrase matches
    on word edges, as before; reading each form's words after folding can only find more, never less."""
    __slots__ = ("by_len",)

    def __init__(self):
        self.by_len: Dict[int, Dict[Tuple[str, ...], set]] = {}

    def add(self, folded: str, cid: str) -> None:
        toks = tuple(folded.split())
        if toks:
            self.by_len.setdefault(len(toks), {}).setdefault(toks, set()).add(cid)

    def hits(self, form: str) -> set:
        toks = _fold(form).split()
        out: set = set()
        for n, table in self.by_len.items():
            for i in range(len(toks) - n + 1):
                got = table.get(tuple(toks[i:i + n]))
                if got:
                    out |= got
        return out


class _Timed:
    """A regex whose search is bounded in time (TimeoutError past it)."""
    __slots__ = ("rx",)

    def __init__(self, rx):
        self.rx = rx

    def search(self, text: str, timeout: float = REGEX_SECONDS):
        return self.rx.search(text, timeout=max(0.001, timeout))


def _posix() -> bool:
    """Whether the mode bits say who may write a file (POSIX). A function, so a test can take the other branch."""
    return os.name == "posix"


def _by_descriptors() -> bool:
    """Whether each folder can be opened without following a link and the next name opened inside it (O_NOFOLLOW and
    dir_fd: Linux, macOS). Windows has neither; there _open_by_names asks the same by name. A function, for tests."""
    return bool(getattr(os, "O_NOFOLLOW", 0)) and os.open in getattr(os, "supports_dir_fd", set())


def _is_link(p) -> bool:
    """A symbolic link, or on Windows a junction (a linked folder islink does not report)."""
    return os.path.islink(p) or bool(getattr(os.path, "isjunction", lambda _q: False)(p))


def _open_by_names(base: pathlib.Path, parts: Tuple[str, ...]) -> int:
    """PR 479 (Windows CI) - where a folder cannot be opened without following a link (no O_NOFOLLOW, no dir_fd), the
    equivalent asked by name: no folder below `base` on the way and not the file itself is a link or a junction, the
    file is a regular file (lstat, not followed), and the file opened is that same file (its device and index, read
    again from the open descriptor), with the names asked again after the open. A link swapped in between the checks
    and the open is refused; a file swapped for another is refused. Anything else raises NotConfigured (fail closed)."""
    p = os.path.join(base, *parts)

    def no_link_on_the_way():
        for k in range(1, len(parts) + 1):
            if _is_link(os.path.join(base, *parts[:k])):
                raise NotConfigured(WHY_UNSAFE)
    no_link_on_the_way()
    before = os.lstat(p)                                # FileNotFoundError: the caller says no file
    if not _stat.S_ISREG(before.st_mode):
        raise NotConfigured(WHY_UNSAFE)
    fd = os.open(p, os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0))
    try:
        no_link_on_the_way()
        now = os.fstat(fd)
        #  the volume compared by its low 32 bits: on Windows a stat by name may give the volume's 64-bit serial and
        #  one by handle its 32-bit serial, the low half of the same number
        if now.st_ino != before.st_ino or (now.st_dev ^ before.st_dev) & 0xFFFFFFFF or not _stat.S_ISREG(now.st_mode):
            raise NotConfigured(WHY_UNSAFE)
    except BaseException:
        os.close(fd)
        raise
    return fd


def _open_unlinked(path) -> int:
    """A read-only descriptor of `path`, every folder below the data root (or the one folder holding a file that lies
    elsewhere) opened with O_NOFOLLOW and the next name opened inside it; a link anywhere there raises NotConfigured.
    Where that cannot be done (Windows) the same is asked by name (_open_by_names)."""
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    p = pathlib.Path(os.path.abspath(path))
    root = pathlib.Path(os.path.abspath(data_path()))
    try:
        parts = p.relative_to(root).parts
        base = root
    except ValueError:
        parts = (p.parent.name, p.name) if p.parent.name else (p.name,)
        base = p.parent.parent if p.parent.name else p.parent
    if not parts:                                       # the data root itself: a folder, not a plain file
        raise NotConfigured(WHY_UNSAFE)
    if not _by_descriptors():
        return _open_by_names(base, parts)
    dirflags = os.O_RDONLY | nofollow | getattr(os, "O_DIRECTORY", 0)
    cur = os.open(base, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        for k, name in enumerate(parts[:-1]):
            try:
                nxt = os.open(name, dirflags, dir_fd=cur)
            except FileNotFoundError:
                raise
            except OSError:
                raise NotConfigured(WHY_UNSAFE if os.path.islink(os.path.join(base, *parts[:k + 1]))
                                    else WHY_NO_FILE) from None
            os.close(cur)
            cur = nxt
        try:
            return os.open(parts[-1], os.O_RDONLY | nofollow, dir_fd=cur)
        except FileNotFoundError:
            raise
        except OSError:
            raise NotConfigured(WHY_UNSAFE if os.path.islink(p) else WHY_NO_FILE) from None
    finally:
        os.close(cur)


def state() -> Dict[str, Any]:
    """{configured, why, version, sha256} - the screen as it stands now; never raises."""
    try:
        doc, _m, pin = _load()
    except NotConfigured as nc:
        return {"family": FAMILY, "configured": False, "why": nc.why, "version": None, "sha256": None,
                "said": NOT_CONFIGURED}
    return {"family": FAMILY, "configured": True, "why": None, "version": doc["version"], "sha256": pin["sha256"],
            "categories": len(doc["categories"]), "said": f"screened by {FAMILY} v{doc['version']}"}


def _record(entry: Dict[str, Any]) -> Dict[str, Any]:
    """Appends one line to the record; answers whether it was written (a record not written is said, never hidden)."""
    path = record_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with store_lock(path):
            with open(path, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, sort_keys=True, ensure_ascii=True) + "\n")
        return {"recorded": True}
    except Exception as exc:                            # noqa: BLE001
        return {"recorded": False, "not_recorded_because": exc.__class__.__name__}


def _halt(entry: Dict[str, Any]) -> Dict[str, Any]:
    try:
        from agentic_core.gaas.v5.ueg import UEGLogger
        return {"chained": True, "event_hash": UEGLogger().log({
            "type": "policy_gate_halt", "node": f"science:{FAMILY}", "action": f"science_{entry['surface']}",
            "reason": f"refused by {FAMILY} v{entry['version']}", "categories": entry["categories"],
            "pattern_sha256": entry["sha256"]})}
    except Exception as exc:                            # noqa: BLE001
        return {"chained": False, "not_chained_because": exc.__class__.__name__}


def refusal_said(categories: List[Dict[str, Any]]) -> str:
    """The refusal: what kind of request, why in general words, where to take legitimate work. No workaround."""
    kinds = "; ".join(sorted({c["description"].strip() for c in categories}))
    where = " or ".join(sorted({c["committee"] for c in categories}))
    return (f"This request was refused before anything was searched, drafted or computed. It was read as asking for "
            f"research of a kind this platform does not help with ({kinds}). Work of this kind is for {where} to "
            f"consider; nothing was sent out.")


def screen(texts: Iterable[Any], surface: str) -> Dict[str, Any]:
    """Screens `texts` for one surface. Answers {outcome, said, passed: None, ...}: refused (with the categories'
    general words and committee), not_refused (with the limit), or held (NOT_CONFIGURED: nothing is screened as
    allowed without a pattern file). Every call is recorded, without its text."""
    if surface not in SURFACES:
        raise ValueError(f"surface must be one of {SURFACES}")
    words = [str(t) for t in (texts or []) if t is not None and str(t).strip()]
    chars = sum(len(w) for w in words)
    at = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    base = {"at": at, "surface": surface, "family": FAMILY, "chars": chars}
    try:
        doc, matchers, pin = _load()
    except NotConfigured as nc:
        entry = {**base, "outcome": "held", "why": nc.why, "version": None, "sha256": None, "categories": []}
        return {"outcome": "held", "passed": None, "refused": None, "said": NOT_CONFIGURED, "why": nc.why,
                "record": _record(entry)}
    entry = {**base, "version": doc["version"], "sha256": pin["sha256"], "why": None}
    if chars > MAX_CHARS:
        entry.update(outcome="refused", categories=[], why="too long")
        return {"outcome": "refused", "passed": None, "refused": True, "said": TOO_LONG, "categories": [],
                "record": _record(entry), "halt": _halt(entry)}
    import time
    forms = _forms(words)
    hit_set = set()
    deadline = time.monotonic() + SCREEN_SECONDS
    try:
        for cid, m in matchers:
            if isinstance(m, _Phrases):
                for f in forms:
                    hit_set |= m.hits(f)
                    if time.monotonic() > deadline:
                        raise TimeoutError
                continue
            if cid in hit_set:
                continue
            for f in forms:
                if isinstance(m, _Timed):
                    left = deadline - time.monotonic()
                    if left <= 0:
                        raise TimeoutError
                    found = m.search(f, timeout=min(REGEX_SECONDS, left))
                else:
                    found = m.search(f)
                if found:
                    hit_set.add(cid)
                    break
    except TimeoutError:                                # fails closed: a screen not finished refuses
        entry.update(outcome="refused", categories=[], why="too slow")
        return {"outcome": "refused", "passed": None, "refused": True, "said": TOO_SLOW, "categories": [],
                "record": _record(entry), "halt": _halt(entry)}
    hit = sorted(hit_set)
    if hit:
        cats = [c for c in doc["categories"] if c["id"] in hit]
        entry.update(outcome="refused", categories=hit)
        return {"outcome": "refused", "passed": None, "refused": True, "said": refusal_said(cats),
                "categories": [{"description": c["description"], "committee": c["committee"]} for c in cats],
                "record": _record(entry), "halt": _halt(entry)}
    entry.update(outcome="not_refused", categories=[])
    return {"outcome": "not_refused", "passed": None, "refused": False,
            "said": f"screened by {FAMILY} v{doc['version']}, nothing refused, within this limit: {LIMIT}",
            "record": _record(entry)}


def at_door(surface: str, *pairs: Tuple[str, Any]) -> Dict[str, Any]:
    """A route's door: 503 with NOT_CONFIGURED while the screen is not configured; 409 with the refusal when it
    refuses; else the non-refusal (which the answer carries as its screen line)."""
    from fastapi import HTTPException
    got = screen([w for _n, w in pairs], surface)
    if got["outcome"] == "held":
        raise HTTPException(status_code=503, detail=NOT_CONFIGURED)
    if got["outcome"] == "refused":
        raise HTTPException(status_code=409, detail=got["said"])
    return got


def read_record() -> List[Dict[str, Any]]:
    """The record's lines (a line that is not JSON is refused whole: StoreUnavailable)."""
    path = record_path()
    if not path.exists():
        return []
    out = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
        try:
            out.append(json.loads(line))
        except ValueError:
            raise StoreUnavailable(path, f"line {i + 1} is not JSON") from None
    return out


__all__ = ["state", "screen", "at_door", "schema_errors", "pinned", "pattern_path", "record_path", "read_record",
           "NOT_CONFIGURED", "FAMILY", "FORMAT", "SURFACES"]
