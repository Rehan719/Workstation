"""W2314 (merged round G25, SC08; P10.15 clause 1) - BIBTEX AND RIS, READ AND WRITTEN BY A SMALL PARSER WRITTEN HERE.

No network and no outside library: a person's BibTeX or RIS text is read into ENTRIES, each keeping every field it
carried, in its order, exactly as given (an unknown field is kept as given, never dropped), and written back from the
same entries, so a round trip keeps every field. MAPPED fields (title, authors, venue, publisher, year and month, DOI,
PMID, PMCID, arXiv id) are read into an evidence-store source record (as_source); the rest stay on the entry.

The text is untrusted: its size, its number of entries and fields, each value's length and a value's brace depth are
bounded (LIMITS), and anything past a bound is refused with its reason, never cut silently. Nothing here runs,
expands or fetches anything a field names (a @string macro is kept as given and never substituted; a URL is a string).

An ENTRY: {format: "bibtex" | "ris", type, key (BibTeX's citation key; RIS: None), fields: [[name, value], ...]}.
BibTeX field names are folded to lower case (BibTeX ignores their case); RIS tags are kept as given (two capitals or a
capital and a digit). A @comment, @preamble or @string block is kept in `extras` whole, as given."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

MAX_CHARS = 2_000_000
MAX_ENTRIES = 5_000
MAX_FIELDS = 200
MAX_VALUE = 100_000
MAX_DEPTH = 32
LIMITS = {"characters": MAX_CHARS, "entries": MAX_ENTRIES, "fields_per_entry": MAX_FIELDS,
          "characters_per_value": MAX_VALUE, "brace_depth": MAX_DEPTH}
SPECIAL = ("comment", "preamble", "string")
_TYPE = re.compile(r"@\s*([A-Za-z][A-Za-z0-9_-]{0,40})\s*([{(])")
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_:.+-]{0,60}")
_KEY = re.compile(r"[^\s,{}()\"#%'=~\\]{1,200}")
_RIS_LINE = re.compile(r"^([A-Z][A-Z0-9])  - ?(.*)$")
_YEAR = re.compile(r"(\d{4})")
_MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov",
                                       "dec"), start=1)}


class Refused(ValueError):
    """Text that is not read: the reason names the bound or the place."""


def _bounded(text: Any) -> str:
    if not isinstance(text, str):
        raise Refused("the text is a string of BibTeX or RIS")
    if len(text) > MAX_CHARS:
        raise Refused(f"the text is longer than {MAX_CHARS:,} characters, so it was not read")
    if "\x00" in text:
        raise Refused("the text carries a NUL character, so it was not read")
    return text.replace("\r\n", "\n").replace("\r", "\n")


# ── BibTeX ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def _braced(s: str, i: int) -> Tuple[str, int]:
    """The text inside the braces opening at s[i] ('{'), and the index after the closing one."""
    depth, j = 0, i
    while j < len(s):
        c = s[j]
        if c == "\\" and j + 1 < len(s):
            j += 2
            continue
        if c == "{":
            depth += 1
            if depth > MAX_DEPTH:
                raise Refused(f"a value nests braces deeper than {MAX_DEPTH}, so the text was not read")
        elif c == "}":
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
        j += 1
    raise Refused("a brace is not closed, so the text was not read")


def _quoted(s: str, i: int) -> Tuple[str, int]:
    """The text inside the quotes opening at s[i] ('"'), braces balanced inside, and the index after the close."""
    depth, j = 0, i + 1
    while j < len(s):
        c = s[j]
        if c == "\\" and j + 1 < len(s):
            j += 2
            continue
        if c == "{":
            depth += 1
            if depth > MAX_DEPTH:
                raise Refused(f"a value nests braces deeper than {MAX_DEPTH}, so the text was not read")
        elif c == "}":
            depth -= 1
        elif c == '"' and depth == 0:
            return s[i + 1:j], j + 1
        j += 1
    raise Refused("a quoted value is not closed, so the text was not read")


def _value(s: str, i: int) -> Tuple[str, int]:
    """One field value: {..}, ".." or a bare word or number, joined by # (kept as given, never expanded)."""
    parts: List[str] = []
    while True:
        while i < len(s) and s[i] in " \t\n":
            i += 1
        if i >= len(s):
            raise Refused("a field has no value, so the text was not read")
        if s[i] == "{":
            v, i = _braced(s, i)
            parts.append("{" + v + "}")
        elif s[i] == '"':
            v, i = _quoted(s, i)
            parts.append('"' + v + '"')
        else:
            m = re.match(r"[A-Za-z0-9_:.+-]+", s[i:])
            if not m:
                raise Refused(f"a field's value at character {i} is not braced, quoted or a word")
            parts.append(m.group(0))
            i += len(m.group(0))
        while i < len(s) and s[i] in " \t\n":
            i += 1
        if i < len(s) and s[i] == "#":
            i += 1
            continue
        break
    raw = " # ".join(parts)
    if len(raw) > MAX_VALUE:
        raise Refused(f"a value is longer than {MAX_VALUE:,} characters, so the text was not read")
    return raw, i


def unwrap(raw: str) -> str:
    """A field's value as a reader means it: one pair of outer braces or quotes taken off (a joined value stays)."""
    if " # " in raw:
        return raw
    if len(raw) >= 2 and ((raw[0] == "{" and raw[-1] == "}") or (raw[0] == '"' and raw[-1] == '"')):
        return raw[1:-1]
    return raw


def parse_bibtex(text: Any) -> Dict[str, Any]:
    """{entries: [ENTRY], extras: [{kind, body}]}: every entry with every field, in order, as given."""
    s = _bounded(text)
    entries: List[Dict[str, Any]] = []
    extras: List[Dict[str, Any]] = []
    i = 0
    while True:
        m = _TYPE.search(s, i)
        if not m:
            break
        kind = m.group(1).lower()
        opener = m.group(2)
        start = m.end() - 1
        if kind in SPECIAL:
            if opener == "{":
                body, i = _braced(s, start)
            else:
                end = s.find(")", start)
                if end < 0:
                    raise Refused("a parenthesis is not closed, so the text was not read")
                body, i = s[start + 1:end], end + 1
            extras.append({"kind": kind, "body": body})
            continue
        if opener != "{":
            raise Refused(f"the entry @{kind} at character {m.start()} opens with '(': write it with braces")
        body, i = _braced(s, start)
        entries.append(_entry(kind, body))
        if len(entries) > MAX_ENTRIES:
            raise Refused(f"the text holds more than {MAX_ENTRIES:,} entries, so it was not read")
    return {"entries": entries, "extras": extras}


def _entry(kind: str, body: str) -> Dict[str, Any]:
    j = 0
    while j < len(body) and body[j] in " \t\n":
        j += 1
    km = _KEY.match(body, j)
    if not km:
        raise Refused(f"an @{kind} entry has no citation key")
    key = km.group(0)
    j = km.end()
    while j < len(body) and body[j] in " \t\n":
        j += 1
    fields: List[List[str]] = []
    if j < len(body) and body[j] == ",":
        j += 1
    while True:
        while j < len(body) and body[j] in " \t\n,":
            j += 1
        if j >= len(body):
            break
        nm = _NAME.match(body, j)
        if not nm:
            raise Refused(f"the entry {key} has a field name that is not a word at character {j}")
        name = nm.group(0).lower()
        j = nm.end()
        while j < len(body) and body[j] in " \t\n":
            j += 1
        if j >= len(body) or body[j] != "=":
            raise Refused(f"the field {name} of the entry {key} has no '='")
        raw, j = _value(body, j + 1)
        fields.append([name, raw])
        if len(fields) > MAX_FIELDS:
            raise Refused(f"the entry {key} has more than {MAX_FIELDS} fields, so the text was not read")
    return {"format": "bibtex", "type": kind, "key": key, "fields": fields}


def _bib_value(v: str) -> str:
    """A value to write: kept as given when it is already braced, quoted or joined; else braced (an unbalanced brace
    escaped, so the file reads back whole)."""
    v = str(v)
    try:
        _raw, end = _value(v, 0)
        if end == len(v):                                # a whole value as read (braced, quoted, a word or joined)
            return v
    except Refused:
        pass
    return braced(v)


def braced(v: str) -> str:
    """A plain value braced to write (an unbalanced brace escaped, so the file reads back whole)."""
    v = str(v)
    depth, ok = 0, True
    for c in v:
        depth += c == "{"
        depth -= c == "}"
        ok = ok and depth >= 0
    if not ok or depth != 0:
        v = v.replace("{", "\\{").replace("}", "\\}")
    return "{" + v + "}"


def write_bibtex(entries: List[Dict[str, Any]], comments: Optional[List[str]] = None) -> str:
    """BibTeX text from ENTRIES: each field written in its order, its value as given (so a read gives it back)."""
    out = []
    for c in comments or []:
        out.append("@comment{" + str(c).replace("{", "(").replace("}", ")") + "}\n")
    for e in entries:
        lines = [f"@{e.get('type') or 'misc'}{{{e.get('key') or 'entry'},"]
        for name, value in e.get("fields") or []:
            lines.append(f"  {name} = {_bib_value(value)},")
        lines.append("}\n")
        out.append("\n".join(lines))
    return "\n".join(out)


# ── RIS ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def parse_ris(text: Any) -> Dict[str, Any]:
    """{entries: [ENTRY]}: TY opens an entry, ER closes it; every tag kept, in order, as given (a repeated tag too)."""
    s = _bounded(text)
    entries: List[Dict[str, Any]] = []
    cur: Optional[Dict[str, Any]] = None
    for n, line in enumerate(s.split("\n"), start=1):
        if not line.strip():
            continue
        m = _RIS_LINE.match(line.rstrip())
        if not m:
            if cur is not None and cur["fields"]:          # a wrapped line continues the tag before it
                cur["fields"][-1][1] += " " + line.strip()
                if len(cur["fields"][-1][1]) > MAX_VALUE:
                    raise Refused(f"a value is longer than {MAX_VALUE:,} characters, so the text was not read")
                continue
            raise Refused(f"line {n} is not a RIS line (TAG  - value)")
        tag, value = m.group(1), m.group(2)
        if tag == "TY":
            if cur is not None:
                raise Refused(f"line {n}: a TY opens an entry before the one before it ended (ER)")
            cur = {"format": "ris", "type": value.strip(), "key": None, "fields": []}
            continue
        if cur is None:
            raise Refused(f"line {n}: a tag outside an entry (each entry opens with TY)")
        if tag == "ER":
            entries.append(cur)
            cur = None
            if len(entries) > MAX_ENTRIES:
                raise Refused(f"the text holds more than {MAX_ENTRIES:,} entries, so it was not read")
            continue
        if len(value) > MAX_VALUE:
            raise Refused(f"a value is longer than {MAX_VALUE:,} characters, so the text was not read")
        cur["fields"].append([tag, value])
        if len(cur["fields"]) > MAX_FIELDS:
            raise Refused(f"an entry has more than {MAX_FIELDS} tags, so the text was not read")
    if cur is not None:
        raise Refused("the last entry has no ER line")
    return {"entries": entries}


def write_ris(entries: List[Dict[str, Any]], note: Optional[str] = None) -> str:
    """RIS text from ENTRIES (each tag in its order, as given); NOTE, when given, is an N1 line of every entry."""
    out = []
    for e in entries:
        out.append(f"TY  - {e.get('type') or 'GEN'}")
        for tag, value in e.get("fields") or []:
            out.append(f"{tag}  - {str(value).replace(chr(10), ' ')}")
        if note:
            out.append(f"N1  - {note}")
        out.append("ER  - ")
        out.append("")
    return "\n".join(out)


# ── the mapping to and from an evidence-store source record ─────────────────────────────────────────────────────────
BIB_MAP = {"title": "title", "journal": "venue", "booktitle": "venue", "publisher": "publisher", "doi": "doi",
           "pmid": "pmid", "pmcid": "pmcid", "eprint": "arxiv", "language": "language"}
RIS_MAP = {"TI": "title", "T1": "title", "JO": "venue", "JF": "venue", "T2": "venue", "PB": "publisher", "DO": "doi",
           "LA": "language"}


def _strip_braces(v: str) -> str:
    return re.sub(r"\s+", " ", unwrap(v).replace("{", "").replace("}", "")).strip()


def fields_of(entry: Dict[str, Any]) -> Dict[str, Any]:
    """The mapped fields of an entry: {title, venue, publisher, language, doi, pmid, pmcid, arxiv, authors, year,
    month}; a field the entry does not carry is absent."""
    out: Dict[str, Any] = {}
    authors: List[str] = []
    if entry.get("format") == "bibtex":
        for name, raw in entry.get("fields") or []:
            v = _strip_braces(raw)
            if name in BIB_MAP and v and BIB_MAP[name] not in out:
                out[BIB_MAP[name]] = v
            elif name == "author" and v:
                authors += [a.strip() for a in re.split(r"\s+and\s+", v) if a.strip()]
            elif name == "year" and v:
                y = _YEAR.search(v)
                if y:
                    out["year"] = y.group(1)
            elif name == "month" and v:
                mo = _MONTHS.get(v.strip().lower()[:3]) or (int(v) if v.isdigit() and 1 <= int(v) <= 12 else None)
                if mo:
                    out["month"] = f"{mo:02d}"
            elif name == "archiveprefix" and v.lower() != "arxiv":
                out.pop("arxiv", None)
    else:
        for tag, v in entry.get("fields") or []:
            v = str(v).strip()
            if tag in RIS_MAP and v and RIS_MAP[tag] not in out:
                out[RIS_MAP[tag]] = v
            elif tag in ("AU", "A1") and v:
                authors.append(v)
            elif tag in ("PY", "Y1", "DA") and v and "year" not in out:
                y = _YEAR.search(v)
                if y:
                    out["year"] = y.group(1)
            elif tag == "AN" and v.isdigit() and "pmid" not in out:
                out["pmid"] = v
    if authors:
        out["authors"] = authors
    return out


def as_source(entry: Dict[str, Any], doi_ok) -> Dict[str, Any]:
    """An evidence-store source record (evidence.add_source, origin entered_by_person) from an entry's mapped fields.
    DOI_OK(doi) answers the normalised DOI or raises: a DOI that is not one is left off the record, and said."""
    f = fields_of(entry)
    ids: Dict[str, Any] = {}
    said: List[str] = []
    if f.get("doi"):
        try:
            ids["doi"] = doi_ok(f["doi"])
        except ValueError:
            said.append(f"the DOI {f['doi'][:80]!r} is not a DOI, so it is kept on the entry only")
    if f.get("pmid") and f["pmid"].isdigit():
        ids["pmid"] = f["pmid"]
    if f.get("pmcid") and re.fullmatch(r"(?i)pmc\d+", f["pmcid"]):
        ids["pmcid"] = f["pmcid"].upper()
    if f.get("arxiv"):
        ids["arxiv"] = f["arxiv"]
    rec: Dict[str, Any] = {"ids": ids}
    for k in ("title", "venue", "publisher", "language"):
        if f.get(k):
            rec[k] = f[k]
    if f.get("authors"):
        rec["authors"] = list(f["authors"])
    if f.get("year"):
        rec["dates"] = {"published_print": f["year"] + (f"-{f['month']}" if f.get("month") else "")}
    return {"record": rec, "said": said}


def entry_from_source(src: Dict[str, Any], key: str, fmt: str = "bibtex") -> Dict[str, Any]:
    """An entry written from a source record that came with none (entered by DOI or PMID, or from an upload)."""
    def val(k):
        v = src.get(k)
        return v.get("value") if isinstance(v, dict) else None
    ids = src.get("ids") or {}
    dates = src.get("dates") or {}
    year = None
    for kind in ("published_print", "published_online", "posted"):
        d = dates.get(kind)
        if isinstance(d, dict) and isinstance(d.get("value"), str):
            year = d["value"][:4]
            break
    authors = val("authors")
    names = [a if isinstance(a, str) else str((a or {}).get("name") or (a or {}).get("family") or "")
             for a in (authors if isinstance(authors, list) else [])]
    names = [n for n in names if n]
    if fmt == "bibtex":
        fields = []
        if names:
            fields.append(["author", braced(" and ".join(names))])
        for name, v in (("title", val("title")), ("journal", val("venue")), ("publisher", val("publisher")),
                        ("year", year), ("doi", ids.get("doi")), ("pmid", ids.get("pmid")),
                        ("pmcid", ids.get("pmcid")), ("eprint", ids.get("arxiv"))):
            if v:
                fields.append([name, braced(str(v))])
        return {"format": "bibtex", "type": "article", "key": key, "fields": fields}
    fields = [["AU", n] for n in names]
    for tag, v in (("TI", val("title")), ("JO", val("venue")), ("PB", val("publisher")), ("PY", year),
                   ("DO", ids.get("doi")), ("AN", ids.get("pmid"))):
        if v:
            fields.append([tag, str(v)])
    return {"format": "ris", "type": "JOUR", "key": None, "fields": fields}


def convert(entry: Dict[str, Any], fmt: str, key: str) -> Dict[str, Any]:
    """An entry in the other format (BibTeX to RIS or back) from its mapped fields; an entry already in FMT is kept
    whole, so its own round trip keeps every field."""
    if entry.get("format") == fmt:
        return entry
    f = fields_of(entry)
    src = {"ids": {k: f.get(k) for k in ("doi", "pmid", "pmcid", "arxiv") if f.get(k)},
           "title": {"value": f.get("title")} if f.get("title") else None,
           "venue": {"value": f.get("venue")} if f.get("venue") else None,
           "publisher": {"value": f.get("publisher")} if f.get("publisher") else None,
           "authors": {"value": f.get("authors")} if f.get("authors") else None,
           "dates": {"published_print": {"value": f["year"]}} if f.get("year") else {}}
    return entry_from_source(src, entry.get("key") or key, fmt)
