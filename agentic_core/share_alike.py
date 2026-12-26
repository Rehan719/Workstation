"""SHARE-ALIKE TEXT IS SHOWN ONLY WITH ITS CREDIT, AND KEPT APART (G150; FU-2961, P5.20). Not a route module.

A row of docs/SOURCES.json whose licence is share-alike (its `share_alike` entry names the publisher's text hosts)
permits showing the text only when it is credited by a link to the article and kept separate from this platform's own
words. No page or route shows such text today; this is the one door it goes through on the day one does:

- quoted(): the only way to make a block of it. No article link on the row's own host, no title, no licence, or a row
  that is not current or permits nothing: refused, and nothing is given to show.
- kept_apart(): an answer that carries a block is refused when any passage of the block's text also stands in the
  answer's other words (merged into the platform's own text).

scripts/sources_check.py (share_alike_problems) fails any backend or frontend source that names one of those hosts and
does not go through this module (or, on a page, components/ShareAlikeText.tsx, which draws nothing but a said refusal
when the credit is missing). Nothing here fetches anything."""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
from typing import Any, Dict, List
from urllib.parse import urlsplit

ROOT = pathlib.Path(__file__).resolve().parents[1]
KIND = "share_alike_text"
PASSAGE = 40                                #  characters in a row that make a passage of the block's text
APART = "Quoted text under its own licence, kept apart from this platform's words. Any change to it is shared alike."


class Uncredited(ValueError):
    """The text may not be shown: its credit, its licence or its place apart is missing."""


def _row(source: str) -> Dict[str, Any]:
    rows = json.loads((ROOT / "docs" / "SOURCES.json").read_text(encoding="utf-8"))["rows"]
    row = next((r for r in rows if r.get("id") == source), None)
    if not row or not row.get("share_alike") or row.get("status") != "current" or not row.get("permits"):
        raise Uncredited(f"{source!r} is not a current share-alike row of the sources register that permits showing text")
    return row


def quoted(source: str, text: Any, title: Any, link: Any) -> Dict[str, Any]:
    """The block to show, whole: the words with their digest, the article's title and
    link, and the licence. Refused without any of them."""
    row = _row(source)
    words, name = str(text or "").strip(), str(title or "").strip()
    u = urlsplit(str(link or "").strip())
    host = (u.hostname or "").lower()
    if not words or not name:
        raise Uncredited("share-alike text is shown only with its words and its article's title")
    if u.scheme != "https" or u.path in ("", "/") or not any(
            host == h or host.endswith("." + h) for h in row["share_alike"]["text_hosts"]):
        raise Uncredited("share-alike text is shown only with a link to the article itself, on its publisher's site")
    licence = str((row.get("licence_check") or {}).get("licence") or "").strip()
    if not licence:
        raise Uncredited("share-alike text is shown only with its licence named")
    return {"kind": KIND, "source": source, "text": words, "title": name, "link": u.geturl(), "licence": licence,
            "said": APART, "digest": hashlib.sha256(words.encode("utf-8")).hexdigest()}


def _plain(t: Any) -> str:
    """Letters and figures only, so markup or another spacing does not hide a passage."""
    return " ".join(re.sub(r"[\W_]+", " ", str(t)).split()).lower()


def _others(o: Any, out: List[str]) -> None:
    if isinstance(o, dict):
        if o.get("kind") == KIND:
            return
        for v in o.values():
            _others(v, out)
    elif isinstance(o, (list, tuple)):
        for v in o:
            _others(v, out)
    elif isinstance(o, str):
        out.append(_plain(o))


def _blocks(o: Any) -> List[Dict[str, Any]]:
    if isinstance(o, dict):
        return [o] if o.get("kind") == KIND else [b for v in o.values() for b in _blocks(v)]
    return [b for v in o for b in _blocks(v)] if isinstance(o, (list, tuple)) else []


def kept_apart(answer: Any) -> Any:
    """The answer, unchanged, when each block in it is credited and none of its words stand outside it; else refused."""
    rest: List[str] = []
    _others(answer, rest)
    rest.append(" ".join(rest))                 # and read on from one string to the next: a passage cut into short pieces
    for b in _blocks(answer):
        if quoted(b.get("source"), b.get("text"), b.get("title"), b.get("link")) != b:
            raise Uncredited("a block of share-alike text was changed after it was credited")
        words = _plain(b["text"])
        size = min(PASSAGE, len(words))
        for i in range(0, len(words) - size + 1):
            if any(words[i:i + size] in r for r in rest):
                raise Uncredited("share-alike text stands in the platform's own words, not in its own block")
    return answer
