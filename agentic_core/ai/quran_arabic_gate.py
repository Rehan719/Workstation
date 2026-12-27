"""W1956 (P6.18 clauses 1 and 2; the Owner's ruling of 28 Nov 2026 ~20:45 UK: "an AI composing Qur'an Arabic" built in
its safe form) - THE AI QUOTES THE QUR'AN BY REFERENCE, AND NO ARABIC A MODEL WRITES REACHES A PAGE UNLESS IT IS THE
VERIFIED SOURCE'S BYTES AT THE PASSAGE IT CITES.

The safe form: the AI selects, quotes and explains; the Arabic shown is always the verified source text; the AI never
writes new Qur'anic text.

1. QUOTED BY REFERENCE. A model names a passage as REFERENCE_FORM, {{quran:SURAH:AYAH:FIRST-LAST}} (the first and last
   word of the verse it quotes, counted from 1), written in ASCII digits only. The renderer (GET /api/v1/quran/quotes,
   agentic_core/api/quran_quotes.py, drawn by components/qep/QuotedText.tsx) puts the licensed dataset's own bytes for
   that span in its place, never the model's.
2. THE GATE, on every model output of every route: it sits where W738's Arabic rule sits (the native orchestrator's
   complete, the gateway's fallback floor and its stream's terminal frame, and each streamed token through
   GateStream), so every caller of M27's census passes it. Every run of Arabic script in the output - read after
   every invisible and bidirectional format character (Unicode Cf) is taken out, and recognised after NFKC folding over
   composed_text.VOICE_ARABIC_RANGES, so presentation forms, Arabic Extended-B, the astral Arabic blocks and the
   Arabic-Indic digits all count - is compared byte for byte with the dataset at the reference written just before it.
   Arabic written as an escape (a JSON \\uXXXX escape or surrogate pair, an HTML numeric character reference) is read
   as the character it stands for first, so a caller that parses a model's JSON, or a page that decodes an entity,
   never turns an unchecked escape into Arabic (review 1).
   An exact match is quoted by reference (the model's run is taken out; the reference stays, for the renderer). Every
   other run - no reference, a reference naming no passage, no pinned dataset, or bytes that differ in any way (one
   letter, one mark, a mark taken away, a presentation form, a different space) - is BLOCKED: replaced by BLOCKED and
   written to the block log (route, time, agent, why, the sha256 of its bytes, and the bytes as hex, kept for the Owner
   and never displayed). Nothing is normalised before the comparison but the format characters: a folded or
   diacritic-stripped match is not exact, and is blocked.
3. THE DATASET is the one file the licence row DATASET_ROW of docs/SOURCES.json pins in its dataset_pins (path ->
   sha256; the same pins as F01's DATASET_PINS in scripts/quran_content_scan.py, held equal by test_w1956, kept in the
   row because the production image holds docs/ and not scripts/), under a folder the image copies (IMAGE_HELD), read
   only when its bytes hash to the pin and only while the row is current. It is in
   Tanzil's text form: one line per verse, SURAH|AYAH|TEXT, words split by single spaces, lines starting with # its
   notice. G187 (26 Dec 2026): the file the Owner chose is pinned (docs/quran/). With no pin, or any other bytes, every
   Arabic run a model writes is blocked, so the feature fails closed. A scholar has yet to confirm the edition.
   WHAT A WORD IS (G187): the file writes many of its pause, quarter and prostration signs with a space on each side, so a
   word is what holds a letter; a sign standing alone is no word, and goes with the word before it (the quarter sign,
   and any sign that opens a verse, with the word after it). A quote has every sign of its words or it is not exact.
   THE BASMALA (G187): the file writes it at the head of verse 1 of other surahs (opening_words finds where, by comparing
   with the file's own 1:1). How such a quote is named is a scholar's to say, so until one says, a quote named as verse 1
   that holds any of those words is withheld (OPENING).
   Tests also plant a made-up dataset of chr()-built abjad letters in their own temporary folder and pin it in their own
   process only.
4. HELD (hold HOLD of docs/HOLDS_REGISTER.json, found by HOLD_WHAT): the gate, the reference form, the renderer and the
   log are ON only for the Owner's review accounts (agentic_core/holds.py; never a child's account, never with
   sign-in off). For every other account each output is ruled exactly as before (W738's apply_arabic_rule: Arabic
   withheld, or kept and labelled for an Arabic-script language), byte for byte.
5. THE LOG is the Owner's, read by the Owner's command on the machine:
       python -m agentic_core.ai.quran_arabic_gate blocks      # counts per route, then each block: time, route, why, hash
   It never prints the bytes. No route reads it.

WHAT IT DOES NOT DO: it never writes, corrects, completes, transliterates or translates Arabic; it never decides what a
run says or whether it is scripture (a matching quote is the dataset's bytes, not a judgment of the quote's use); it
approves and releases nothing. The licensed dataset and a scholar's confirmation of its edition are outside parties'.
"""
from __future__ import annotations

import contextvars
import functools
import hashlib
import json
import os
import pathlib
import re
import sys
import time
import unicodedata
from typing import Any, Dict, Iterable, List, Optional, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[2]
SOURCES = "docs/SOURCES.json"
#  the dataset's licence row (scripts/quran_content_scan.py's DATASET_ROW): its dataset_pins hold the pinned file, in a
#  folder the production image copies (the image holds no scripts/, so the pins are not read from the scan)
DATASET_ROW = "tanzil-text-licence"
IMAGE_HELD = ("docs/", "knowledge/", "agentic_core/")
#  the hold's id: the next free id of docs/HOLDS_REGISTER.json, written here by w1956_apply.py at apply time; the
#  register's row is found by HOLD_WHAT
HOLD = "H34"
HOLD_WHAT = ("the AI quoting the Qur'an by reference: the reference form, the renderer that inserts the licensed "
             "dataset's bytes, and the gate that blocks and logs any Arabic a model writes that is not those bytes")
REFERENCE = re.compile(r"\{\{quran:(\d{1,3}):(\d{1,3}):(\d{1,3})-(\d{1,3})\}\}", re.ASCII)
REFERENCE_FORM = "{{quran:SURAH:AYAH:FIRST-LAST}}"
_PARTIAL = re.compile(r"\{(?:\{(?:q(?:u(?:r(?:a(?:n(?::[0-9:-]{0,15}\}?)?)?)?)?)?)?)?\Z", re.ASCII)
#  review 1: an escape that stands for a character (JSON's \\uXXXX, a surrogate pair, an HTML numeric reference), and one
#  not yet whole at the end of a stream
#  review 2: an HTML reference may carry any number of leading zeros (a browser and html.unescape read &#x0000627; as
#  the character), so they are read past before the digits are counted
_ESCAPE = re.compile(r"\\u([dD][89abAB][0-9a-fA-F]{2})\\u([dD][c-fC-F][0-9a-fA-F]{2})|\\u([0-9a-fA-F]{4})"
                     r"|&#[xX]0*([0-9a-fA-F]{1,6});?|&#0*([0-9]{1,7});?", re.ASCII)
#  review 2: the characters an escape is written with; a stream holds back the trailing stretch of them from its first
#  backslash or ampersand (one rule, read once, in place of a loop over partial escapes)
_ESCAPE_ALPHABET = re.compile(r"[\\&#;uxX0-9a-fA-F]*", re.ASCII)
_REFERENCE_AT_END = re.compile(REFERENCE.pattern + r"\s*\Z", re.ASCII)
BLOCKED = "Arabic withheld: it did not match the source"
#  G187 - the same sentence, and why, where the letters are the source's and only its marks or signs are not
MARKS_DIFFER = BLOCKED + " (the letters are the same, but a vowel mark, a pause mark, another sign or a space is missing or different)"
#  G187 - a quote of verse 1 that holds the Basmala this file writes at its head
OPENING = ("Arabic withheld: the source file writes the Basmala at the head of this verse 1, and a scholar has yet to say "
           "how a quote that holds it is named")
NO_DATASET = ("Arabic withheld: no licensed dataset is pinned in the platform yet, so the verified source text cannot "
              "be shown")
#  G187 review 1 - a file is pinned and is not as pinned (its bytes, a second pin, a line of it): never said as "none is pinned"
NOT_AS_PINNED = ("Arabic withheld: the file of the text kept with this platform did not pass its check, so nothing of it is "
                 "shown")
#  G187 review 1 (the coordinator's ruling of 27 Dec 2026) - said wherever a word of the file is shown. It stays until a scholar's
#  own dated record names this file's digest (G184: pinned_text.confirmation(), read by edition_said() and by the pages)
NOT_CONFIRMED = "No scholar has confirmed this text for this platform yet."
NO_PASSAGE = "Arabic withheld: the reference names no passage of the verified source"
INSTRUCTION = ("Quran passages: quote them by reference only, written " + REFERENCE_FORM + " with the verse's first and "
               "last word numbers, and never write Quran Arabic; the platform shows the verified source text there.")
REASONS = {
    "no_reference": "no reference to a passage was written just before the Arabic",
    "no_dataset": "no licensed dataset is pinned, so no Arabic can be checked against the source",
    "no_passage": "the reference names no passage or word of the verified source",
    "not_the_source": "the Arabic is not the verified source's bytes at the passage it cites",
    "marks_differ": "the letters are the verified source's at the passage it cites, but a mark, a sign or a space is missing or different",
    "opening_words": ("the quote is named as verse 1 and holds the Basmala the source file writes at its head; a scholar has "
                      "yet to say how it is named"),
}
LOG_CAP = 5_000_000            # bytes: past this the log keeps each block's hash and why, without its bytes
LOG_NAME = "quran_arabic_blocks.jsonl"
_SCOPE: "contextvars.ContextVar[Any]" = contextvars.ContextVar("w1956_request_scope", default=None)


# ── the request ──────────────────────────────────────────────────────────────────────────────────────────────────

def set_request_scope(scope: Any) -> None:
    """Called by the HTTP middleware once per request: the route a block is logged under is read from it."""
    _SCOPE.set(scope)


def route_name() -> str:
    """The route template this output was asked on ("POST /api/ai/query"), never the path with its ids."""
    sc = _SCOPE.get()
    if not isinstance(sc, dict):
        return "outside a request"
    route = sc.get("route")
    path = getattr(route, "path", None)
    if not isinstance(path, str) or not path:
        return "an unrouted request"
    return f"{sc.get('method') or ''} {path}".strip()


def opened_for(user: Any) -> bool:
    """The hold's decision for a signed-in account: a review account's, never a child's, never with sign-in off."""
    from agentic_core import holds as _holds
    from agentic_core.auth import core as _core
    if not isinstance(user, dict) or isinstance(user.get("child"), dict) or _core.is_child_account(user):
        return False
    return _holds.is_open("H34", user)


def opened() -> bool:
    """The hold's decision for the account the request was signed in as (W619's middleware), read from the users store."""
    try:
        from agentic_core.api._ai_provenance import request_user
        from agentic_core.auth import core as _core
        name = request_user()
        acct = _core._get_user(name) if name else None
        if not isinstance(acct, dict):
            return False
        if isinstance(acct.get("child"), dict) or _core.is_child_account(acct):
            return False
        return opened_for({"username": acct.get("username") or name, "user_id": acct.get("user_id")})
    except Exception:                      # noqa: BLE001 - a hold that cannot be read opens nothing
        return False


# ── the dataset ─────────────────────────────────────────────────────────────────────────────────────────────────

def _licence_row(root: pathlib.Path) -> Optional[dict]:
    """The dataset's register row (DATASET_ROW), when docs/SOURCES.json holds it current; None otherwise."""
    try:
        rows = json.loads((pathlib.Path(root) / SOURCES).read_text(encoding="utf-8"))["rows"]
    except Exception:                      # noqa: BLE001 - no register read whole: no dataset
        return None
    hit = [r for r in rows if isinstance(r, dict) and r.get("id") == DATASET_ROW and r.get("status") == "current"]
    return hit[0] if len(hit) == 1 else None


def tracked_pins(root: Optional[pathlib.Path] = None) -> Dict[str, str]:
    """The licence row's dataset_pins (path -> sha256), the same pins as scripts/quran_content_scan.py's DATASET_PINS
    (test_w1956 holds the two equal); {} when the row or its pins cannot be read."""
    row = _licence_row(pathlib.Path(root or ROOT))
    pins = row.get("dataset_pins") if row else None
    if not isinstance(pins, dict):
        return {}
    return {str(k): str(v) for k, v in pins.items()}


def edition_said() -> Dict[str, Optional[str]]:
    """G184 - what is said beside every word of the file: that no scholar has confirmed it, or the scholar's dated confirmation
    of this very digest. The one record both, and who may read the text, come from is pinned_text.confirmation()."""
    from agentic_core.religious_domain import pinned_text as _pt
    said = _pt.note() if _pt.confirmation() else None
    return {"not_confirmed": None if said else NOT_CONFIRMED, "confirmed": said}


def no_text_said() -> str:
    """Why dataset() has nothing: no file is pinned, or the pinned file is not as pinned (review 1: the two were told alike)."""
    return NOT_AS_PINNED if tracked_pins() else NO_DATASET


def dataset(pins: Optional[Dict[str, str]] = None,
            root: Optional[pathlib.Path] = None) -> Optional[Dict[Tuple[int, int], str]]:
    """{(surah, ayah): the verse's text} from the one pinned dataset file whose bytes hash to its pin, or None: none
    pinned, several pinned, the file missing or outside the tree, its hash not its pin, a line not SURAH|AYAH|TEXT, a
    verse twice, or the licence row not current. None means every Arabic run is blocked."""
    root = pathlib.Path(root or ROOT)
    pins = tracked_pins(root) if pins is None else pins
    if _licence_row(root) is None:
        return None
    raw = pinned_bytes(pins, root)
    return None if raw is None else verses_of(raw)


def pinned_bytes(pins: Any, root: pathlib.Path) -> Optional[bytes]:
    """The bytes of the one pinned file, hashed now and equal to the pin, or None (G184: the pages read it here too)."""
    if not isinstance(pins, dict) or len(pins) != 1:
        return None
    (rel, sha), = pins.items()
    if not str(rel).startswith(IMAGE_HELD):          # a file the image does not copy could never be read in production
        return None
    p = root / rel
    try:
        if not os.path.realpath(p).startswith(os.path.realpath(root) + os.sep) or not p.is_file():
            return None
        raw = p.read_bytes()
    except OSError:
        return None
    digest = hashlib.sha256(raw).hexdigest()
    if digest != sha:
        return None
    return raw


def verses_of(raw: bytes) -> Optional[Dict[Tuple[int, int], str]]:
    """{(surah, ayah): the verse's text} of a file in Tanzil's text form, or None when any line is not one."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None
    verses: Dict[Tuple[int, int], str] = {}
    for line in text.split("\n"):
        line = line[:-1] if line.endswith("\r") else line
        if not line or line.startswith("#"):
            continue
        parts = line.split("|", 2)
        if (len(parts) != 3 or not (parts[0].isascii() and parts[0].isdigit())
                or not (parts[1].isascii() and parts[1].isdigit()) or not parts[2]):
            return None
        key = (int(parts[0]), int(parts[1]))
        if key in verses:
            return None
        verses[key] = parts[2]
    if not verses:
        return None
    return verses


def file_notice(root: Optional[pathlib.Path] = None) -> Optional[str]:
    """G187 - the pinned file's own notice (its title, copyright and licence lines, as the file has them), or None."""
    root = pathlib.Path(root or ROOT)
    raw = pinned_bytes(tracked_pins(root), root)
    lines = [x[1:].strip() for x in (raw or b"").decode("utf-8", "replace").splitlines() if x.startswith("#")]
    at = next((i for i, x in enumerate(lines) if x.startswith("Tanzil Quran Text")), None)
    if at is None:
        return None
    end = next((i for i in range(at, len(lines)) if not lines[i]), len(lines))
    return "\n".join(lines[at:end])


def source_said(root: Optional[pathlib.Path] = None) -> Optional[Dict[str, str]]:
    """G187 review 2 - whom the pinned text credits, for whatever shows its words: the row, the file's own notice and the
    publisher's page to link to. None while no file is pinned or the row is not current."""
    row, notice = _licence_row(pathlib.Path(root or ROOT)), file_notice(root)
    return {"row": str(row["id"]), "notice": notice, "page": str(row.get("page") or "")} if row and notice else None


_QUARTER_SIGN = chr(0x6DE)


def _letters(text: str) -> str:
    """The letters alone: marks, signs and stretching taken out, words parted by one space. Only ever used to say why a
    quote is withheld, or to withhold one: never to call a quote exact."""
    return " ".join("".join(c if c == " " or unicodedata.category(c) == "Lo" else "" for c in text).split())


def word_spans(text: str) -> List[Tuple[int, int]]:
    """G187 - where each word of a verse stands among its space-separated pieces: (first, last) piece, the signs that go
    with it included. A piece with no letter is a sign, never a word."""
    out: List[List[int]] = []
    ahead: Optional[int] = None
    for i, piece in enumerate(text.split(" ")):
        if any(unicodedata.category(c) == "Lo" for c in piece):
            out.append([i if ahead is None else ahead, i])
            ahead = None
        elif ahead is None and out and not piece.startswith(_QUARTER_SIGN):
            out[-1][1] = i
        elif ahead is None:
            ahead = i
    if ahead is not None and out:
        out[-1][1] = i
    return [(a, b) for a, b in out]


def opening_words(verses: Optional[Dict[Tuple[int, int], str]], surah: int, ayah: int) -> int:
    """G187 - how many words at the head of this line are the Basmala written before verse 1 of another surah: 0 where the
    line does not open with the letters of the file's own 1:1. Compared by letters, since two lines write a mark of it
    otherwise; what it finds is only ever withheld, never shown or changed."""
    first = (verses or {}).get((1, 1))
    text = (verses or {}).get((surah, ayah))
    if surah == 1 or ayah != 1 or not first or not text:
        return 0
    n, own = len(word_spans(first)), _letters(first)
    words = _letters(text).split()
    return n if own and " ".join(words[:n]) == own else 0


def source_words(verses: Optional[Dict[Tuple[int, int], str]], surah: int, ayah: int, first: int,
                 last: int) -> Optional[str]:
    """The dataset's own bytes for words first..last of the verse (its single spaces and its signs kept), or None."""
    if not verses:
        return None
    text = verses.get((surah, ayah))
    if text is None:
        return None
    pieces, spans = text.split(" "), word_spans(text)
    if first < 1 or last < first or last > len(spans):
        return None
    chosen = pieces[spans[first - 1][0]:spans[last - 1][1] + 1]
    return None if "" in chosen else " ".join(chosen)


def quotable(verses: Optional[Dict[Tuple[int, int], str]], surah: int, ayah: int, first: int,
             last: int) -> Tuple[Optional[str], Optional[str]]:
    """G187 - (the source's bytes for a reference, None), or (None, the sentence saying why they are withheld)."""
    if verses is None:
        return None, no_text_said()
    text = source_words(verses, surah, ayah, first, last)
    if text is None:
        return None, NO_PASSAGE
    if first <= opening_words(verses, surah, ayah):
        return None, OPENING
    return text, None


# ── the gate ────────────────────────────────────────────────────────────────────────────────────────────────────

def _format_char(ch: str) -> bool:
    """An invisible or bidirectional format character (Unicode Cf: zero-width joiners and spaces, the direction marks,
    embeddings, overrides and isolates, the Arabic letter mark, soft hyphen, the byte-order mark)."""
    return unicodedata.category(ch) == "Cf"


@functools.lru_cache(maxsize=1)
def _format_table() -> Dict[int, None]:
    """Every format character's code point, for str.translate (review 2: one pass in C, not a Python loop)."""
    return {cp: None for cp in range(sys.maxunicode + 1) if unicodedata.category(chr(cp)) == "Cf"}


def stripped(text: Any) -> str:
    """The text with every format character taken out: what the gate reads and compares, and what it passes on."""
    return str(text or "").translate(_format_table())


def unescaped(text: str) -> str:
    """The text with each escape that stands for an Arabic-script or format character read as that character (review 1:
    business_plan, career and synthesis parse a model's JSON after the gate, so an escaped run became Arabic on the
    page unchecked). Every other escape is left as it was written."""
    def one(m: "re.Match") -> str:
        if m.group(1):
            cp = 0x10000 + ((int(m.group(1), 16) - 0xD800) << 10) + (int(m.group(2), 16) - 0xDC00)
        elif m.group(5):
            cp = int(m.group(5))
        else:
            cp = int(m.group(3) or m.group(4), 16)
        if cp > 0x10FFFF or 0xD800 <= cp < 0xE000:
            return m.group(0)
        ch = chr(cp)
        return ch if (_format_char(ch) or is_arabic(ch)) else m.group(0)
    return _ESCAPE.sub(one, text)


def arabic_escapes_read(text: str, reads=None) -> str:
    """F03 (W1972; W1956 review 1's note 4) - for W738's public rule: the text with each escape that stands for an
    Arabic-script character (as READS reads one: W738's own pattern there, so only what that rule withholds is written
    out; is_arabic when none is given) written as that character, every other escape left exactly as it was written (a
    format character's escape too: the public rule reads no format character). business_plan, career and
    the synthesis decks parse a model's JSON after W738's rule, so an escaped run reached the page as Arabic unchecked;
    read so, the run is withheld like any other. An escape decodes to a character that writes no escape, so one pass
    reads them all."""
    def one(m: "re.Match") -> str:
        if m.group(1):
            cp = 0x10000 + ((int(m.group(1), 16) - 0xD800) << 10) + (int(m.group(2), 16) - 0xDC00)
        elif m.group(5):
            cp = int(m.group(5))
        else:
            cp = int(m.group(3) or m.group(4), 16)
        if cp > 0x10FFFF or 0xD800 <= cp < 0xE000:
            return m.group(0)
        ch = chr(cp)
        return ch if (reads or is_arabic)(ch) else m.group(0)
    s = str(text or "")
    return _ESCAPE.sub(one, s) if ("\\" in s or "&" in s) else s


READ_PASSES = 16


def readable(text: Any) -> str:
    """What the gate reads: format characters out, escapes read, repeated until nothing changes (a format character
    taken out can join an escape). Review 2: at most READ_PASSES times. Each pass peels one layer of a nest of escapes,
    so a nest built deep cost the square of its length (5 s for 18,000 characters); a text still changing after
    READ_PASSES passes is a nest no honest output writes, and every backslash and ampersand is taken out of it, so no
    escape is left for any reader to make Arabic of."""
    t = stripped(text)
    for _ in range(READ_PASSES):
        u = stripped(unescaped(t))
        if u == t:
            return t
        t = u
    return t.replace("\\", "").replace("&", "")


def agent_kind(agent: Any) -> str:
    """The caller's name for the block log, without what a request or a record put in it (review 1: an agent can be
    "vsb_evolution_<an entity id>", "avatar:<a context the request sent>" or the agent a person typed into
    /api/ai/query): its leading words of plain letters, up to the first word that is a hex id or holds anything else."""
    words: List[str] = []
    for seg in re.split(r"[_-]", re.split(r"[:{/\s.]", str(agent or ""), maxsplit=1)[0])[:4]:
        if not re.fullmatch(r"[A-Za-z]{1,24}", seg) or re.fullmatch(r"[0-9a-fA-F]{6,}", seg):
            break
        words.append(seg.lower())
    return "_".join(words) or "unnamed"


@functools.lru_cache(maxsize=65536)
def is_arabic(ch: str) -> bool:
    """Whether a character is Arabic script: any block of VOICE_ARABIC_RANGES (the Arabic-Indic digits, Extended-B and
    the astral blocks among them), read after NFKC folding so a presentation form or a mathematical letter counts."""
    from agentic_core.religious_domain.composed_text import VOICE_ARABIC_RE
    return bool(VOICE_ARABIC_RE.search(unicodedata.normalize("NFKC", ch)))


def _mark(ch: str) -> bool:
    return unicodedata.category(ch) in ("Mn", "Mc", "Me")


def runs(clean: str) -> List[Tuple[int, int]]:
    """(start, end) of each run of Arabic script in a text already stripped(): Arabic characters and any combining mark
    after them, with spaces only between them."""
    out: List[Tuple[int, int]] = []
    i, n = 0, len(clean)
    while i < n:
        if not is_arabic(clean[i]):
            i += 1
            continue
        j = last = i + 1
        while j < n:
            c = clean[j]
            if is_arabic(c) or _mark(c):
                j += 1
                last = j
            elif c.isspace():
                j += 1
            else:
                break
        out.append((i, last))
        i = last
    return out


def _reference_before(clean: str, start: int) -> Optional[re.Match]:
    """The reference written just before clean[start] (spaces only between), read in a window of the text before it
    (review 2: the whole text before each run was searched, so a long output with many runs cost its square)."""
    j = start
    while j > 0 and clean[j - 1] in " \t\n\r\f\v":
        j -= 1
    return _REFERENCE_AT_END.search(clean, max(0, j - 32), start)


def _open_run(clean: str, k: int) -> Optional[int]:
    """Where the run of Arabic script that reaches clean[:k]'s last character starts (as runs() reads it), or None;
    k is already past any trailing space. Walks back over that run only."""
    if k <= 0 or not (is_arabic(clean[k - 1]) or _mark(clean[k - 1])):
        return None
    i, first = k, None
    while i > 0:
        c = clean[i - 1]
        if is_arabic(c):
            first = i - 1
        elif not (_mark(c) or c.isspace()):
            break
        i -= 1
    return first


def _escape_hold(text: str) -> int:
    """Where an escape that may not be whole yet begins at the end of a text: the first backslash or ampersand in the
    trailing stretch of characters an escape is written with; len(text) when there is none (review 2)."""
    n = _ESCAPE_ALPHABET.match(text[::-1]).end()
    tail = text[len(text) - n:]
    at = [i for i in (tail.find("\\"), tail.find("&")) if i >= 0]
    return len(text) - n + min(at) if at else len(text)


def gate(text: Any, *, agent: str = "", verses: Any = "tracked", log: bool = True) -> Tuple[str, Dict[str, Any]]:
    """(the output with every Arabic run quoted by reference or blocked, the record). See the module's words."""
    data = dataset() if verses == "tracked" else verses
    clean = readable(text)
    pieces: List[str] = []
    at = 0
    quoted, blocked = 0, []
    for start, end in runs(clean):
        run = clean[start:end]
        ref = _reference_before(clean, start)
        if ref is None:
            why = "no_reference"
        elif data is None:
            why = "no_dataset"
        else:
            s, a, w1, w2 = (int(x) for x in ref.groups())
            src = source_words(data, s, a, w1, w2)
            if src is None:
                why = "no_passage"
            elif run.encode("utf-8") == stripped(src).encode("utf-8"):
                why = "opening_words" if w1 <= opening_words(data, s, a) else None
            else:
                why = "marks_differ" if _letters(run) == _letters(src) else "not_the_source"
        cut = ref.start() if ref is not None else start
        if why is None:                       # an exact quote: the reference stays, the model's bytes go
            pieces.append(clean[at:ref.end()])
            quoted += 1
        else:
            before = clean[at:cut]
            #  review 2: BLOCKED begins with "A", a hex digit, so after an escape not whole ("\\u062", "&#x62") it
            #  completed one into Arabic for whatever parses the output (json.loads read U+062A); a space ends it first
            pieces.append(before + " " if _escape_hold(before) < len(before) else before)
            pieces.append({"marks_differ": MARKS_DIFFER, "opening_words": OPENING}.get(why, BLOCKED))
            blocked.append({"why": why, "reference": ":".join(ref.groups()[:2]) + ":" + "-".join(ref.groups()[2:])
                            if ref is not None else None, "bytes": run.encode("utf-8")})
        at = end
    pieces.append(clean[at:])
    out = "".join(pieces)
    if log and blocked:
        _log(blocked, agent)
    record = {"arabic_runs": quoted + len(blocked), "quoted_by_reference": quoted, "blocked": len(blocked),
              "blocked_why": sorted({b["why"] for b in blocked}),
              "references": len(REFERENCE.findall(out)), "dataset_pinned": data is not None,
              "hold": HOLD,
              "basis": ("every run of Arabic script a model wrote was compared byte for byte with the licensed dataset "
                        "at the passage it cites; an exact quote is shown from the dataset by its reference, and any "
                        "other run is withheld and logged for the Owner (W1956)")}
    return out, record


def gate_if_open(composed: Any, agent: str = "") -> Tuple[Any, Optional[Dict[str, Any]]]:
    """(the text gated, its record) when the hold opens for this request's account; else (the text as it is, None).
    Each seam then rules what it returns with W738's apply_arabic_rule, as before."""
    if not opened():
        return composed, None
    return gate(composed, agent=agent)


def ruled(composed: Any, language: Any = None, agent: str = "") -> Tuple[str, Dict[str, Any]]:
    """W738's rule for composed text, with the gate before it when the hold opens for this request's account. For
    every other account this is apply_arabic_rule exactly."""
    from agentic_core.religious_domain.composed_text import apply_arabic_rule
    gated, rec = gate_if_open(composed, agent)
    out, arabic = apply_arabic_rule(gated, language)
    return (out, arabic) if rec is None else (out, {**arabic, "quran_gate": rec})


def checked(text: Any, agent: str = "") -> Any:
    """A model's text that no W738 rule passed (a transcription): gated when the hold opens, else as it is."""
    if not opened() or not isinstance(text, str):
        return text
    return gate(text, agent=agent)[0]


def instructed(prompt: Any) -> Any:
    """The prompt with the reference form's instruction after it when the hold opens, else as it is."""
    if not isinstance(prompt, str) or not opened():
        return prompt
    return f"{prompt}\n\n{INSTRUCTION}"


class GateStream:
    """The gate for text that arrives a token at a time. Nothing of a run is let out until the run has ended and been
    compared, so no token carries a model's Arabic; what is let out is the gate's output for a part of the text that
    no later token can change, and the parts together are the gate's output for the whole. The terminal frame's text
    is gated whole (and logged) by ruled().

    Review 2: each token reads only the text not let out yet (it read the whole text again, three times, on every
    token: 53 s of the event loop for a 16,000-character English answer, and a chain of partial escapes cost the
    cube of its length). An escape not yet whole is held back as written, from the first backslash or ampersand of
    the trailing stretch an escape is written with, so it is read once, with everything after it; text already read
    is never read again (no escape can reach back into it); a run still open at the end grows by its own letters
    without being walked again."""

    def __init__(self, verses: Any = "tracked") -> None:
        self.clean = ""             # read text not let out yet
        self.held = ""              # then an escape not yet whole, as written
        self.open = False           # self.clean ends in a run still open
        self.verses = dataset() if verses == "tracked" else verses

    @staticmethod
    def _safe(clean: str) -> Tuple[int, bool]:
        """(where the read text can be cut, whether a run is open at its end): before a run still open at the end,
        before trailing spaces (a run or a reference's quote may follow them), before a reference or a partial
        reference or an escape not whole at the end (a cut before a run or a reference can leave one there:
        "\\u062" then a run, or a quote whose reference goes with it when blocked, and the next part's BLOCKED would
        complete it); repeated until the cut stays put. A cut before a reference, whole or partial, is final once no
        escape is left before it, and a cut before an escape is final: the backslash or ampersand stays in the output
        and closes any run, reference or escape before it."""
        k, opened_at_end = len(clean), None
        while True:
            k0 = k
            k = len(clean[:k].rstrip())
            s = _open_run(clean, k)
            if opened_at_end is None:
                opened_at_end = s is not None
            if s is not None:
                k = len(clean[:s].rstrip())
            m = _reference_before(clean, k) or _PARTIAL.search(clean, max(0, k - 32), k)
            if m:
                return _escape_hold(clean[:m.start()]), bool(opened_at_end)
            e = _escape_hold(clean[:k])
            if e < k:
                return e, bool(opened_at_end)
            if k == k0:
                return k, bool(opened_at_end)

    def feed(self, token: Any) -> str:
        work = self.held + stripped(token)
        h = _escape_hold(work)
        add, self.held = readable(work[:h]), work[h:]
        if self.open and all(is_arabic(c) or _mark(c) or c.isspace() for c in add):
            self.clean += add                      # the open run goes on: nothing of it can be let out yet
            return ""
        clean = self.clean + add
        k, self.open = self._safe(clean)
        self.clean = clean[k:]
        return gate(clean[:k], verses=self.verses, log=False)[0] if k else ""

    def close(self) -> str:
        out = gate(self.clean + self.held, verses=self.verses, log=False)[0]
        self.clean, self.held, self.open = "", "", False
        return out


# ── the log ─────────────────────────────────────────────────────────────────────────────────────────────────────

def log_path() -> pathlib.Path:
    from agentic_core.config import data_path
    return pathlib.Path(data_path("quran_arabic_blocks.jsonl"))       # LOG_NAME, written whole for the retention walk


def _log(blocked: Iterable[dict], agent: str) -> None:
    try:
        p = log_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        full = p.exists() and p.stat().st_size > LOG_CAP
        at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        lines = []
        for b in blocked:
            raw = b["bytes"]
            lines.append(json.dumps({"at": at, "route": route_name(), "agent": agent_kind(agent), "why": b["why"],
                                     "reference": b["reference"], "sha256": hashlib.sha256(raw).hexdigest(),
                                     "length": len(raw), "bytes_hex": None if full else raw.hex(),
                                     "hold": HOLD, "round": "W1956"}, ensure_ascii=True) + "\n")
        with open(p, "a", encoding="utf-8") as fh:
            fh.write("".join(lines))
    except Exception:                      # noqa: BLE001 - the block itself stands whether or not it was logged
        pass


def blocks() -> List[dict]:
    """The block log's entries (an unreadable line is left out and counted by the command)."""
    p = log_path()
    if not p.is_file():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            out.append({"unreadable": True})
            continue
        if isinstance(e, dict):
            out.append(e)
    return out


def per_route(entries: Optional[List[dict]] = None) -> Dict[str, int]:
    """How many blocks each route has had."""
    counts: Dict[str, int] = {}
    for e in (blocks() if entries is None else entries):
        if not e.get("unreadable"):
            counts[str(e.get("route"))] = counts.get(str(e.get("route")), 0) + 1
    return dict(sorted(counts.items()))


def main(argv: Optional[List[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] != ["blocks"]:
        print("usage: python -m agentic_core.ai.quran_arabic_gate blocks")
        return 2
    entries = blocks()
    print(f"{len(entries)} block(s) in {log_path()} (W1956; the bytes are kept in the file for the Owner, never printed)")
    for route, k in per_route(entries).items():
        print(f"  {k:5d}  {route}")
    for e in entries:
        if e.get("unreadable"):
            print("  an unreadable line")
            continue
        print(f"  {e.get('at')}  {e.get('route')}  {e.get('why')}  sha256 {e.get('sha256')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
