"""ONE PAGE OF OFFICIAL GUIDANCE, WORD FOR WORD, FROM GOV.UK, ON REQUEST (plan item P5.20, clause 1; W1807).

Nothing here composes, summarises or explains, and no model is called. A page is fetched from GOV.UK's content API
when a person asks for it, and only a page that is a row of the register of sources (docs/SOURCES.json) is fetched:
any other path is refused, naming the rule. Its body's text parts are shown word for word, with the publisher, the
page's address, the address read, the date fetched, the date the publisher gives for its last public update and the
licence it is reused under, which is said from the licence's own row. Before anything is shown, each part is found,
character for character and in order, in the publisher's response read a second way (statute.strict, the one strict
check, W1722): the response's body with its mark-up removed. Any difference refuses the answer. A table is set aside
in both readings and the answer says so. Nothing is stored but a row saying what was read and when (legal/reads.py).
A person's question never reaches this module: only the page's path does.
"""
import json
import re
import time
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

from agentic_core.legal import reads as _reads
from agentic_core.legal import statute as _st

PUBLISHER = "GOV.UK"
SITE = "https://www.gov.uk"
CONTENT_API = "https://www.gov.uk/api/content"
_HOSTS = ("www.gov.uk",)
LICENCE_ROW = "gov-uk-content-reuse"
#  the kinds of register row that are a page of guidance (a row of another kind is not fetched here)
ROW_KINDS = ("official guidance", "public guidance", "regulator guidance", "a link to help from a person")
WHAT_THIS_IS = ("the publisher's text of one page of official guidance, word for word. It is not advice, not an "
                "explanation, and not a statement that it applies to anyone's situation")
REGISTER = Path(__file__).resolve().parents[2] / "docs" / "SOURCES.json"
PublisherRefused = _st.PublisherRefused


class NotARow(ValueError):
    """The path asked for is not a page of the register of sources."""


def _rows() -> List[Dict[str, Any]]:
    return json.loads(REGISTER.read_text(encoding="utf-8"))["rows"]


def registered_paths() -> Dict[str, str]:
    """Every GOV.UK page that is a current row of the register, by its path: the only pages fetched here."""
    out: Dict[str, str] = {}
    for r in _rows():
        page = str(r.get("page") or "")
        if r.get("status") == "current" and r.get("kind") in ROW_KINDS and page.startswith(SITE + "/"):
            path = page[len(SITE):].split("#")[0].split("?")[0].rstrip("/")
            if path and not path.startswith("/api/"):
                out.setdefault(path, r["id"])
    return out


def licence() -> Dict[str, Any]:
    """The licence the page is reused under, said from its own row of the register, never typed here."""
    row = next((r for r in _rows() if r.get("id") == LICENCE_ROW), None)
    if not row or row.get("status") != "current":
        raise PublisherRefused("the licence GOV.UK's pages are reused under has no current row in the register, so no "
                               "page is shown", None)
    return {"row": row["id"], "name": row["names"][-1], "says": row["licence_says"], "page": row["page"],
            "read_on": row["read_on"]}


def path_of(base_path: str) -> Tuple[str, str]:
    p = "/" + str(base_path or "").strip().strip("/")
    if not re.fullmatch(r"(/[a-z0-9][a-z0-9-]{0,99}){1,6}", p):
        raise NotARow("a page is named by its GOV.UK path, in lower-case words joined by hyphens (for example "
                      "/employment-tribunals)")
    rows = registered_paths()
    if p not in rows:
        raise NotARow(f"{p} is not a page of the register of sources (docs/SOURCES.json); only a GOV.UK page that is "
                      f"a row is fetched")
    return p, rows[p]


#  THE FIRST READING: the body's HTML, block by block (each heading, paragraph, list item and other block its own part)
_BLOCKS = {"p", "div", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "br", "blockquote", "dt", "dd", "dl",
           "section", "article", "hr", "pre", "figure", "figcaption", "details", "summary", "aside", "header",
           "footer", "nav", "address", "main", "tr", "td", "th", "thead", "tbody", "caption"}
_HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}


class _Body(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: List[Dict[str, str]] = []
        self.buf: List[str] = []
        self.kind = "paragraph"
        self.skip = 0                     # inside a table, a script or a style
        self.tables = 0

    def _flush(self) -> None:
        text = " ".join("".join(self.buf).split())
        if text:
            self.parts.append({"kind": self.kind, "text": text})
        self.buf = []

    def handle_starttag(self, tag, attrs):
        if tag in ("table", "script", "style"):
            self.tables += tag == "table"
            if not self.skip:
                self._flush()
            self.skip += 1
            return
        if self.skip:
            return
        if tag in _BLOCKS:
            self._flush()
            self.kind = "heading" if tag in _HEADINGS else ("item" if tag == "li" else "paragraph")

    def handle_startendtag(self, tag, attrs):
        if not self.skip and tag in _BLOCKS:
            self._flush()

    def handle_endtag(self, tag):
        if tag in ("table", "script", "style"):
            self.skip = max(0, self.skip - 1)
            return
        if not self.skip and tag in _BLOCKS:
            self._flush()
            self.kind = "paragraph"

    def handle_data(self, data):
        if not self.skip:
            self.buf.append(data)


def body_parts(html_text: str) -> Tuple[List[Dict[str, str]], int]:
    b = _Body()
    b.feed(str(html_text or ""))
    b.close()
    b._flush()
    return b.parts, b.tables


#  THE SECOND READING: the same response decoded again and its body's mark-up taken away by statute.plain
_SECOND_BLOCKS = tuple(sorted(_BLOCKS | {"table"}))
_SET_ASIDE = re.compile(r"<(table|script|style)\b.*?</\1\s*>", re.S | re.I)


def _chosen(d: Dict[str, Any], asked: str) -> List[Tuple[Optional[str], str]]:
    """The page's body as (part title, body html) pairs: a page's body, a guide's every part, or the one part a
    guide's own path names."""
    det = d.get("details") or {}
    got = str(d.get("base_path") or "")
    parts = det.get("parts")
    if got == asked:
        if isinstance(parts, list) and parts:
            return [(str(x.get("title") or ""), str(x.get("body") or "")) for x in parts]
        if isinstance(det.get("body"), str):
            return [(None, det["body"])]
        raise PublisherRefused("the publisher's answer for this page has no body to show", 200)
    if isinstance(parts, list) and asked.startswith(got + "/"):
        slug = asked[len(got) + 1:]
        one = [x for x in parts if str(x.get("slug") or "") == slug]
        if len(one) == 1:
            return [(str(one[0].get("title") or ""), str(one[0].get("body") or ""))]
    raise PublisherRefused("the publisher answered with another page than the one asked for", 200)


async def page(base_path: str) -> Dict[str, Any]:
    """Fetch one registered page now: one request, to GOV.UK's own host, on a person's action."""
    path, row = path_of(base_path)
    lic = licence()
    asked = f"{CONTENT_API}{path}"
    try:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True,
                                     headers={"User-Agent": "Workstation (one page on a person's request)"}) as c:
            r = await c.get(asked)
    except httpx.HTTPError as e:
        raise PublisherRefused(f"the publisher could not be reached ({type(e).__name__})") from None
    if r.url.host not in _HOSTS:                        # a redirect must stay on the publisher's own host
        raise PublisherRefused("the request was sent somewhere other than the publisher", r.status_code)
    if r.status_code == 404:
        raise PublisherRefused("the publisher has no such page", 404)
    if r.status_code != 200:
        raise PublisherRefused("the publisher did not return the page", r.status_code)
    try:
        first = r.json()
        second = json.loads(r.text)
    except ValueError:
        raise PublisherRefused("the publisher's answer could not be read as a page", 200) from None
    shown: List[Dict[str, str]] = []
    tables = 0
    for title, body in _chosen(first, path):
        if title:
            shown.append({"kind": "heading", "text": " ".join(title.split())})
        got, t = body_parts(body)
        shown.extend(got)
        tables += t
    if not shown:
        raise PublisherRefused("the publisher returned a page with no words in it", 200)
    #  the strict check: every part, in order, in the publisher's words read the second way, and nothing left over
    words = " ".join(" ".join(x for x in ((title or ""), _st.plain(_SET_ASIDE.sub(" ", body), _SECOND_BLOCKS)) if x)
                     for title, body in _chosen(second, path))
    check = _st.strict([p["text"] for p in shown], " ".join(words.split()))
    if not check["matches"]:
        raise PublisherRefused("the text about to be shown is not the publisher's text read a second time ("
                               + check["first_difference"] + "), so none of it is shown", 200)
    _reads.record("guidance", f"{SITE}{path}")
    return {
        "title": str(first.get("title") or "") or None,
        "parts": shown,
        "publisher": PUBLISHER,
        "address": f"{SITE}{path}",
        "read_at": asked,
        "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "publisher_updated": first.get("public_updated_at"),
        "licence": lic,
        "register_row": row,
        "fidelity": {"checked": True, "matches": True, "basis": (
            "an automated check by this platform: each part shown was found character for character, in order, in "
            "the publisher's answer to this request read a second time (its body with the mark-up taken away), with "
            "nothing of it left out" + ("; a table is set aside in both readings" if tables else "")
            + ", and matches. It checks the copy, not the guidance")},
        **({"not_shown": f"this page contains {tables} table(s), which this page does not show; read it at the "
                         f"publisher"} if tables else {}),
        "stored": False, "kept": _reads.SAID, "composed": False, "what_this_is": WHAT_THIS_IS,
    }
