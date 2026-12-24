"""THE CORPUS (P6.17 clause 1; W1954): only sources with a register row and a licence for this use, retrieved as spans.

A SOURCE KIND is used only while its register row (docs/SOURCES.json) is current and states a basis for the use
(permits, or a licence basis); the register is read at every request, and a row that is missing, not current, or
states no basis takes its kind out of the corpus (said, never silently). The kinds:
- "explanation": an explanation of a passage a scholar on the roster approved in its exact words (W1905), with the
  scholar's name and date. Its standing is the scholar's approval of that exact text (authored_lessons.store), read
  again at every request; a text in review, a draft and anything a model wrote are never a span.
- "rendering": the named 1930 rendering of the meanings (row pickthall-translation), only as this machine's cache holds
  it for a verse (religious_domain.api's cache): nothing is fetched here, and no text of it is composed.
- the verified Arabic dataset (row tanzil-text-licence, verbatim only) is never a span of words: a passage is named by
  reference, and W1956's renderer inserts the dataset's own bytes.
NEVER A SOURCE: a row with no stated licence for this use (QUL's data, EveryAyah's audio, a tafsir whose terms are
named but not read). REFUSED lists them with why.

Each span: {"id" (E1.., R1..), "kind", "row", "verse", "text", "credit"}. Retrieval is lexical and deterministic: the
spans sharing the most content words with the question, at most MOST_SPANS.
"""
from __future__ import annotations

import json
import pathlib
import re
from typing import Any, Dict, List, Optional

ROOT = pathlib.Path(__file__).resolve().parents[3]
SOURCES = "docs/SOURCES.json"
MOST_SPANS = 6
APPROVED_EXPLANATIONS = "scholar-approved-explanations"
KINDS = (
    {"kind": "explanation", "row": None, "standing": APPROVED_EXPLANATIONS,
     "said": ("explanations a scholar on the roster approved in their exact words (W1905), each with the scholar's "
              "name and date")},
    {"kind": "rendering", "row": "pickthall-translation",
     "said": "the named 1930 rendering of the meanings, as this machine's cache holds a verse (nothing is fetched here)"},
    {"kind": "arabic", "row": "tanzil-text-licence",
     "said": ("the verified Arabic text, by reference only: the renderer inserts the dataset's own bytes, verbatim; "
              "a model never writes it")},
)
REFUSED = (
    #  merged round G92 (FU-2981): the publisher's pages were read on 2026-12-23 and state no licence for any particular
    #  commentary; the row permits nothing and only the Owner admits a work (FU-1081), so a tafsir is still no source
    ("quran-foundation-tafsir-terms", "a tafsir is a source only with its licence row: the publisher's pages were read "
                                      "and state no licence for any commentary, and none is admitted"),
    ("tarteel-qul-data", "no terms for the data are stated: not to be used until written permission is held"),
    ("everyayah-audio", "no licence, terms or statement of source was found: not to be used"),
)
STOP = frozenset((
    "the", "and", "for", "are", "was", "were", "with", "that", "this", "these", "those", "from", "into", "onto", "upon",
    "its", "their", "them", "they", "you", "your", "our", "who", "whom", "whose", "which",
    "what", "when", "where", "why", "how", "has", "have", "had", "not", "but", "all", "any",
    "also", "than", "then", "there", "here", "about", "does", "did", "doing",
    "done", "been", "being", "such", "some", "one", "each", "very", "most", "more", "much", "many", "own",
    "same", "other", "out", "over", "under", "per", "via", "said", "says", "say", "tell", "explain", "means", "mean",
    "meaning", "passage", "verse", "ayah", "source", "sources", "according",
))
#  review 1 (G54): the modal words (can, may, must, should, shall, will, would, could) and "only" are not stop words: a
#  source's "may" drafted as "should" turns what is allowed into what is required, so a sentence's modal must be its
#  source's
_WORD = re.compile(r"[a-z]+(?:'[a-z]+)?")


def stem(w: str) -> str:
    w = w.lower().replace("\u2019", "'")
    if w.endswith("'s"):
        w = w[:-2]
    for suf in ("ies", "es", "s"):
        if len(w) > 4 and w.endswith(suf) and not w.endswith("ss"):
            return w[: -len(suf)] + ("y" if suf == "ies" else "")
    return w


def content_words(text: Any) -> List[str]:
    """The words a span must hold for a sentence to rest on it: lower-cased, light-stemmed, three letters or more, not
    a stop word."""
    out = []
    for w in _WORD.findall(str(text or "").lower().replace("\u2019", "'")):
        s = stem(w)
        if len(s) >= 3 and s not in STOP and w not in STOP:
            out.append(s)
    return out


def _sources(root: Optional[pathlib.Path] = None) -> Dict[str, dict]:
    try:
        doc = json.loads(((root or ROOT) / SOURCES).read_text(encoding="utf-8"))
        return {r["id"]: r for r in doc.get("rows", []) if isinstance(r, dict) and r.get("id")}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def row_usable(row: Optional[dict]) -> Optional[str]:
    """None when the row is current and states a basis for the use; else why not."""
    if not isinstance(row, dict):
        return "no register row"
    if row.get("status") != "current":
        return f"its register row is {row.get('status') or 'without a status'}, not current"
    if not (row.get("permits") or row.get("licence_basis")):
        return "its register row states no licence basis for this use"
    return None


def register(root: Optional[pathlib.Path] = None) -> List[Dict[str, Any]]:
    """The corpus by register row, as the page shows it: each kind, its row, whether it is used and why."""
    rows = _sources(root)
    out = []
    for k in KINDS:
        why = None if k["row"] is None else row_usable(rows.get(k["row"]))
        out.append({"kind": k["kind"], "row": k["row"] or k["standing"], "used": why is None,
                    "said": k["said"] if why is None else f"not used: {why}"})
    for rid, why in REFUSED:
        out.append({"kind": "refused", "row": rid, "used": False, "said": f"never a source: {why}"})
    return out


def used(kind: str, root: Optional[pathlib.Path] = None) -> bool:
    return any(r["kind"] == kind and r["used"] for r in register(root))


def _explanation_spans() -> List[Dict[str, Any]]:
    from agentic_core.religious_domain.authored_lessons import store as _st
    out = []
    for rec in _st.every():
        for x in _st.shown_explanations(rec):
            out.append({"kind": "explanation", "row": APPROVED_EXPLANATIONS, "verse": _st.verse_of(x["passage"]),
                        "text": str(x["body"]), "credit": str(x["approved"]),
                        "ref": f"{x['lesson']} {x['passage']} v{x['version']}"})
    return out


def rendering_text(s: int, a: int) -> Optional[str]:
    """The named rendering of one verse from this machine's cache only (never fetched here)."""
    from agentic_core.religious_domain import api as _q
    try:
        got = (((_q._cache_read(f"translation_{s}_{a}_en.pickthall") or {}).get("data") or {}).get("data") or {})
    except Exception:                       # noqa: BLE001 - a cache not read is no span
        return None
    t = got.get("text")
    return t.strip() if isinstance(t, str) and t.strip() else None


def _rendering_span(verse: str) -> Optional[Dict[str, Any]]:
    from agentic_core.religious_domain import api as _q
    s, a = (int(x) for x in verse.split(":"))
    t = rendering_text(s, a)
    if t is None:
        return None
    return {"kind": "rendering", "row": "pickthall-translation", "verse": verse, "text": t,
            "credit": _q._TRANSLATION_LABEL, "ref": f"{verse} en.pickthall"}


def verses_named(question: str) -> List[str]:
    """The verses a question names by its numbers (surah:ayah), real ones only, in order, once each."""
    from agentic_core.religious_domain.api import _AYAH_COUNTS
    out: List[str] = []
    for m in re.finditer(r"(?<![\d:])(\d{1,3}):(\d{1,3})(?![\d])", str(question or "")):
        s, a = int(m.group(1)), int(m.group(2))
        if 1 <= s <= 114 and 1 <= a <= _AYAH_COUNTS[s] and f"{s}:{a}" not in out:
            out.append(f"{s}:{a}")
    return out


def retrieve(question: str, root: Optional[pathlib.Path] = None) -> List[Dict[str, Any]]:
    """The spans for a question: the approved explanations and cached renderings sharing the most content words with
    it (a verse the question names counts as shared), at most MOST_SPANS, each given its id. Only kinds the register
    uses."""
    named = verses_named(question)
    q = set(content_words(question))
    pool: List[Dict[str, Any]] = []
    if used("explanation", root):
        pool += _explanation_spans()
    if used("rendering", root):
        verses = list(dict.fromkeys(named + [p["verse"] for p in pool]))
        pool += [sp for sp in (_rendering_span(v) for v in verses) if sp]
    scored = []
    for i, sp in enumerate(pool):
        score = len(q & set(content_words(sp["text"]))) + (5 if sp["verse"] in named else 0)
        if score > 0:
            scored.append((-score, i, sp))
    picked = [sp for _s, _i, sp in sorted(scored)[:MOST_SPANS]]
    n = {"explanation": 0, "rendering": 0}
    for sp in picked:
        n[sp["kind"]] += 1
        sp["id"] = ("E" if sp["kind"] == "explanation" else "R") + str(n[sp["kind"]])
    return picked
